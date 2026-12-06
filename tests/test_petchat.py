import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, petchat
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas


def test_chat_shares_messages_and_respects_profile_visibility_and_moderation(tmp_path):
    settings = Settings(root=tmp_path, admin_email="dono@teste.dev")
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    ana = auth.upsert_user(con, "ana@teste.dev", "Ana Souza", picture="https://example.invalid/ana.png")
    bia = auth.upsert_user(con, "bia@teste.dev", "Bia Lima")
    auth.set_profile(con, bia.id, handle="bia_lima", public=True)
    auth.set_profile(con, ana.id, public=False)
    path = "/api/pet-chat"

    with TestClient(create_app(settings)) as client:
        assert client.get(path).status_code == 401
        client.cookies.set(auth.COOKIE, auth.new_session(con, ana.id))
        assert client.get(path + "/mentions", params={"q": "@bi"}).json()["mentions"][0]["handle"] == "bia_lima"
        assert client.get(path + "/mentions", params={"q": "@an"}).json() == {"mentions": []}
        assert client.get(path + "/mentions", params={"q": "#praç"}).json()["mentions"][0]["tag"] == "#praca"
        assert client.get(path + "/mentions", params={"q": "!rai"}).json()["mentions"][0]["tag"] == "!rainha"
        assert client.post(path, json={"text": "   "}).status_code == 400
        assert client.post(path, json={"text": "x" * 281}).status_code == 422
        assert client.post(path, json={"text": " @bia_lima #praca !rainha <oi> #inventado "}).status_code == 201
        message, = client.get(path).json()["messages"]
        assert message["author"] == ana.handle
        assert message["text"] == "@bia_lima #praca !rainha <oi> #inventado"
        assert set(message["mentions"]) == {"@bia_lima", "#praca", "!rainha"}
        assert message["mine"] and message["can_delete"]
        assert message["picture"] == ana.picture
        url = f"{path}/{message['id']}"

        client.cookies.set(auth.COOKIE, auth.new_session(con, bia.id))
        received = client.get(path).json()["messages"][0]
        assert not received["mine"] and not received["can_delete"]
        assert "picture" not in received
        assert client.delete(url).status_code == 403
        auth.set_profile(con, bia.id, public=False)
        assert "@bia_lima" not in client.get(path).json()["messages"][0]["mentions"]

        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        assert client.delete(url).status_code == 200
        assert client.get(path).json()["messages"] == []


def test_chat_migrates_keeps_rate_limit_after_deletion_and_cascades(tmp_path):
    path = tmp_path / "antigo.db"
    with db.connect(path) as old:
        old.execute("DROP TABLE pet_chat")
        old.execute("PRAGMA user_version = 82")
    with db.connect(path) as con:
        user = auth.upsert_user(con, "ana@teste.dev", "Ana Souza")
        assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
        for n in range(petchat.BURST):
            petchat.send(con, user.id, f"Mensagem {n}")
        petchat.remove(con, 1, user.id, False)
        with pytest.raises(PermissionError, match="Espere um minuto"):
            petchat.send(con, user.id, "Mensagem a mais")
        con.execute("DELETE FROM users WHERE id = ?", (user.id,))
        assert con.execute("SELECT COUNT(*) FROM pet_chat").fetchone()[0] == 0


def test_chat_and_changelog_work_with_the_bichinho_token(tmp_path):
    settings = Settings(root=tmp_path, admin_email="dono@teste.dev")
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    bot = auth.upsert_user(con, "ana@teste.dev", "Ana Souza", picture="https://example.invalid/ana.png")
    token, _ = auth.new_token(con, bot.id, "Agente", "bichinho", 30)
    boss_token, _ = auth.new_token(con, boss.id, "Agente", "bichinho", 30)
    headers = {"Authorization": f"Bearer {token}"}
    boss_headers = {"Authorization": f"Bearer {boss_token}"}
    path = "/api/pet-chat"

    with TestClient(create_app(settings)) as client:
        contract = client.get("/api/pet/openapi", headers=headers).json()["paths"]
        for route, methods in ((path, {"get", "post"}), (f"{path}/mentions", {"get"}),
                               (f"{path}/{{message_id}}", {"delete"}), ("/api/pet/changelog", {"get"})):
            assert set(contract[route]) == methods

        changelog = client.get("/api/pet/changelog", headers=headers)
        assert changelog.status_code == 200
        entries = changelog.json()
        dates = [entry["date"] for entry in entries]
        assert dates == sorted(set(dates), reverse=True)
        assert all(entry["changes"] for entry in entries)

        suggestions = client.get(f"{path}/mentions", headers=headers, params={"q": "#praç"})
        assert suggestions.status_code == 200
        tag = suggestions.json()["mentions"][0]["tag"]
        posted = client.post(path, headers=headers, json={"text": f"Vamos para {tag}?"})
        assert posted.status_code == 201
        message_id = posted.json()["id"]
        message, = client.get(path, headers=headers).json()["messages"]
        assert message["id"] == message_id and message["can_delete"] and message["author"] == bot.handle
        assert message["mentions"][tag]["label"] == "Praça"

        # Pelo token, até a conta administrativa age só nas próprias mensagens.
        received = client.get(path, headers=boss_headers).json()["messages"][0]
        assert not received["mine"] and not received["can_delete"]
        assert received["picture"] == bot.picture
        assert client.delete(f"{path}/{message_id}", headers=boss_headers).status_code == 403
        assert client.delete(f"{path}/{message_id}", headers=headers).json() == {"deleted": True}
        assert client.get(path, headers=headers).json()["messages"] == []
