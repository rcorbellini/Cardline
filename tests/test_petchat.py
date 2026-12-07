import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pet, petchat, petgear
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
        old_message, = petchat.recent(con, user.id, False)["messages"]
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


def test_chat_item_mentions_share_the_current_piece_and_only_through_the_message(tmp_path):
    settings = Settings(root=tmp_path, admin_email="dono@teste.dev")
    con = db.connect(settings.db_path)
    ana = auth.upsert_user(con, "ana@teste.dev", "Ana Souza")
    bia = auth.upsert_user(con, "bia@teste.dev", "Bia Lima")
    auth.set_profile(con, ana.id, public=False)
    pet.derive(con, ana.id, None, None, "Bibi")
    pet.derive(con, bia.id, None, None, "Faísca")
    spec = {"kind": "luvas", "shape": 0, "rarity": "raro", "level": 40, "element": None, "seed": 6}
    with con:
        item_id = petgear.add(con, ana.id, spec, "defesa:pedreira:40", 1)
        other = petgear.add(con, bia.id, spec, "teste", 1)
        legacy = con.execute("INSERT INTO pet_chat(user_id, text, created_at) VALUES (?, ?, 1)",
                             (ana.id, f"%item-{item_id}")).lastrowid
    ana_token, _ = auth.new_token(con, ana.id, "Agente", "bichinho", 30)
    bia_token, _ = auth.new_token(con, bia.id, "Agente", "bichinho", 30)
    sender = {"Authorization": f"Bearer {ana_token}"}
    reader = {"Authorization": f"Bearer {bia_token}"}
    path = "/api/pet-chat"

    with TestClient(create_app(settings)) as client:
        tags = client.get(path + "/mentions", params={"q": "%"}, headers=sender).json()["mentions"]
        tag = next(t for t in tags if t["item_id"] == item_id)
        assert {t["item_id"] for t in tags} <= {row["id"] for row in petgear.items(con, ana.id)}
        assert tag["tag"] == f"%item-{item_id}" and tag["item"]["level"] == 40
        tags = client.get(path + "/mentions", params={"q": "%"}, headers=reader).json()["mentions"]
        assert other in {t["item_id"] for t in tags} <= {row["id"] for row in petgear.items(con, bia.id)}
        assert client.post(path, headers=sender, json={"text": f"%item-{other}"}).status_code == 400
        assert client.get(f"{path}/{legacy}/items/{item_id}", headers=reader).status_code == 404

        sent = client.post(path, headers=sender, json={"text": f"Olha {tag['tag']}"})
        message_id = sent.json()["id"]
        href = f"{path}/{message_id}/items/{item_id}"
        message = client.get(path, headers=reader).json()["messages"][-1]
        assert message["mentions"][tag["tag"]]["item_id"] == item_id
        assert "shared_items" not in message["speaker"] and "item" not in message["mentions"][tag["tag"]]
        assert client.get(href).status_code == 401
        assert client.get(f"{path}/{message_id}/items/{other}", headers=reader).status_code == 404
        item = client.get(href, headers=reader).json()
        assert item["level"] == 40 and not {"source", "pet_id", "next", "scrap"} & item.keys()
        with con:
            con.execute("UPDATE pet_gear SET refine = 3, level = 44 WHERE id = ?", (item_id,))
        item = client.get(href, headers=reader).json()
        assert item["level"] == 44 and item["refine"] == 3

        removed = client.post(path, headers=sender, json={"text": tag["tag"]}).json()["id"]
        assert client.delete(f"{path}/{removed}", headers=sender).status_code == 200
        assert client.get(f"{path}/{removed}/items/{item_id}", headers=reader).status_code == 404
        with con:
            con.execute("DELETE FROM pet_gear WHERE id = ?", (item_id,))
        assert client.get(href, headers=reader).status_code == 404
        assert tag["tag"] in client.get(path, headers=reader).json()["messages"][-1]["mentions"]


def test_chat_token_reads_little_without_portraits_and_only_what_is_new(tmp_path):
    settings = Settings(root=tmp_path, admin_email="dono@teste.dev")
    con = db.connect(settings.db_path)
    ana = auth.upsert_user(con, "ana@teste.dev", "Ana Souza")
    bia = auth.upsert_user(con, "bia@teste.dev", "Bia Lima")
    auth.set_profile(con, ana.id, public=False)
    pet.derive(con, ana.id, None, None, "Faísca")
    pet.derive(con, bia.id, None, None, "Bibi")
    faisca = pet.active(con, ana.id)["id"]
    token, _ = auth.new_token(con, ana.id, "Agente", "bichinho", 30)
    headers = {"Authorization": f"Bearer {token}"}
    path = "/api/pet-chat"
    # Mais mensagens que o padrão do token, escritas sem o limite por minuto.
    for n in range(petchat.TOKEN_HISTORY + 5):
        con.execute("INSERT INTO pet_chat(user_id, text, created_at, speaker) VALUES (?, ?, ?, ?)",
                    (bia.id, f"Mensagem {n}", n, '{"id": 1, "name": "Bibi", "sprite": {"modular": {}}}'))
    con.commit()

    with TestClient(create_app(settings)) as client:
        first = client.get(path, headers=headers).json()
        assert len(first["messages"]) == petchat.TOKEN_HISTORY and first["more"] and "removed" not in first
        assert first["messages"][-1]["text"] == f"Mensagem {petchat.TOKEN_HISTORY + 4}"
        assert first["messages"][0]["speaker"] == {"id": 1, "name": "Bibi"}
        assert first["last_id"] == first["messages"][-1]["id"]
        portraits = client.get(path, headers=headers, params={"sprite": 1, "limit": 2}).json()["messages"]
        assert len(portraits) == 2 and portraits[0]["speaker"]["sprite"] == {"modular": {}}

        # Nada novo: a resposta vem vazia e o cursor fica onde estava.
        cursor = first["last_id"]
        idle = client.get(path, headers=headers, params={"after": cursor}).json()
        assert idle == {"messages": [], "last_id": cursor, "more": False, "removed": []}

        # A conta de Bia menciona o bichinho de Ana (de perfil fechado) e apaga uma mensagem já lida.
        client.cookies.set(auth.COOKIE, auth.new_session(con, bia.id))
        client.post(path, json={"text": f"Oi @bicho-{faisca}, vem pra #praca"})
        client.post(path, json={"text": "Outra sem menção"})
        client.delete(f"{path}/{cursor}")
        page = client.get(path).json()
        assert len(page["messages"]) == petchat.TOKEN_HISTORY + 6 and not page["more"]
        assert page["messages"][-1]["speaker"]["sprite"] and not page["messages"][-1]["to_me"]
        client.cookies.clear()

        new = client.get(path, headers=headers, params={"after": cursor}).json()
        assert [m["text"] for m in new["messages"]] == [f"Oi @bicho-{faisca}, vem pra #praca", "Outra sem menção"]
        assert [m["to_me"] for m in new["messages"]] == [True, False]
        assert f"@bicho-{faisca}" not in new["messages"][0]["mentions"]  # o perfil fechado não se resolve para os outros
        assert new["removed"] == [cursor] and new["last_id"] == new["messages"][-1]["id"]
        assert client.get(path, headers=headers, params={"after": new["last_id"]}).json()["messages"] == []
        assert client.get(path, headers=headers, params={"limit": 0}).status_code == 422
