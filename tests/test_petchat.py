import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pet, petchat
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
    pet.derive(con, ana.id, None, None, "Faísca")
    pet.derive(con, bia.id, None, None, "Bibi")
    pet.derive(con, boss.id, None, None, "Bibi")
    bia_pet = pet.active(con, bia.id)["id"]
    path = "/api/pet-chat"

    with TestClient(create_app(settings)) as client:
        assert client.get(path).status_code == 401
        client.cookies.set(auth.COOKIE, auth.new_session(con, ana.id))
        suggestions = client.get(path + "/mentions", params={"q": "@bi"}).json()["mentions"]
        assert [ref["label"] for ref in suggestions] == ["@Bibi", "@Bibi"]
        assert len({ref["tag"] for ref in suggestions}) == 2 and all(ref["sprite"] for ref in suggestions)
        tag = next(ref["tag"] for ref in suggestions if ref["pet_id"] == bia_pet)
        assert client.get(path + "/mentions", params={"q": "@faí"}).json() == {"mentions": []}
        assert client.get(path + "/mentions", params={"q": "#praç"}).json()["mentions"][0]["tag"] == "#praca"
        assert client.get(path + "/mentions", params={"q": "!rai"}).json()["mentions"][0]["tag"] == "!rainha"
        assert client.post(path, json={"text": "   "}).status_code == 400
        assert client.post(path, json={"text": "x" * 281}).status_code == 422
        assert client.post(path, json={"text": f" {tag} #praca !rainha <oi> #inventado "}).status_code == 201
        message, = client.get(path).json()["messages"]
        assert message["author"] == "Faísca"
        assert message["text"] == f"{tag} #praca !rainha <oi> #inventado"
        assert set(message["mentions"]) == {tag, "#praca", "!rainha"}
        assert message["mine"] and message["can_delete"]
        assert message["speaker"]["sprite"] and "picture" not in message
        pet.rename(con, ana.id, "Chama")
        url = f"{path}/{message['id']}"

        client.cookies.set(auth.COOKIE, auth.new_session(con, bia.id))
        received = client.get(path).json()["messages"][0]
        assert not received["mine"] and not received["can_delete"]
        assert received["speaker"] == message["speaker"] and received["author"] == "Faísca"
        assert client.delete(url).status_code == 403
        auth.set_profile(con, bia.id, public=False)
        assert tag not in client.get(path).json()["messages"][0]["mentions"]

        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        assert client.delete(url).status_code == 200
        assert client.get(path).json()["messages"] == []


def test_chat_migrates_keeps_rate_limit_after_deletion_and_cascades(tmp_path):
    path = tmp_path / "antigo.db"
    with db.connect(path) as old:
        user = auth.upsert_user(old, "ana@teste.dev", "Ana Souza")
        old.execute("ALTER TABLE pet_chat DROP COLUMN speaker")
        old.execute("INSERT INTO pet_chat(user_id, text, created_at) VALUES (?, ?, 1)", (user.id, "Mensagem antiga"))
        old.execute("PRAGMA user_version = 83")
    with db.connect(path) as con:
        assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
        old_message, = petchat.recent(con, user.id, False)
        assert old_message["text"] == "Mensagem antiga" and old_message["speaker"] is None and old_message["author"] is None
        pet.derive(con, user.id, None, None, "Bibi")
        for n in range(petchat.BURST):
            message_id = petchat.send(con, user.id, f"Mensagem {n}")
        petchat.remove(con, message_id, user.id, False)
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
        assert client.post(path, headers=headers, json={"text": "Sem bichinho ainda."}).status_code == 400
        pet.derive(con, bot.id, None, None, "Bibi")
        posted = client.post(path, headers=headers, json={"text": f"Vamos para {tag}?"})
        assert posted.status_code == 201
        message_id = posted.json()["id"]
        message, = client.get(path, headers=headers).json()["messages"]
        assert message["id"] == message_id and message["can_delete"] and message["author"] == "Bibi"
        assert message["speaker"]["id"] == pet.active(con, bot.id)["id"]
        assert message["mentions"][tag]["label"] == "Praça"

        # Pelo token, até a conta administrativa age só nas próprias mensagens.
        received = client.get(path, headers=boss_headers).json()["messages"][0]
        assert not received["mine"] and not received["can_delete"]
        assert received["speaker"] == message["speaker"]
        assert client.delete(f"{path}/{message_id}", headers=boss_headers).status_code == 403
        assert client.delete(f"{path}/{message_id}", headers=headers).json() == {"deleted": True}
        assert client.get(path, headers=headers).json()["messages"] == []
