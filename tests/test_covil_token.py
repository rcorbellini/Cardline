"""O covil pelo token (08/12/2026): o programa lê os graus com o degrau de 10 níveis e a parte do prêmio do grau novo,
como a página."""

import json

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pet, petdefense, petlair, petreunion
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas  # aqui o login é o de verdade


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-12-04"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-12-04"))
    settings = Settings(root=tmp_path, admin_email="dono@teste.dev")
    con = db.connect(settings.db_path)
    user = auth.upsert_user(con, "amiga@teste.dev", "Amiga Souza")
    with TestClient(create_app(settings)) as client:
        yield client, con, user


def test_the_token_reads_the_lair_tiers_with_the_step_and_the_new_tier_part(world):
    client, con, user = world
    client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))
    made = client.post("/api/tokens", json={"name": "Meu agente"})
    client.cookies.clear()
    assert made.status_code == 201, made.text
    headers = {"Authorization": f"Bearer {made.json()['token']}"}
    pet.hatch(con, user.id, None, "Musgo")
    with con:
        con.execute("INSERT INTO pet_lairs(user_id, boss, best, week, won, day, tries) VALUES (?, 'reigosma', 12, NULL, '[]', NULL, 0)",
                    (user.id,))
    r = client.get("/api/pet/lair", headers=headers)
    assert r.status_code == 200, r.text
    body = r.json()
    lair = body.get("lair", body)
    assert lair["step"] == petlair.STEP == 10
    mine = next(b for b in lair["bosses"] if b["key"] == "reigosma")
    tiers = {t["tier"]: t for t in mine["tiers"]}
    assert mine["open"] == 13 and tiers[13]["part"] == petlair.NEW_PART and tiers[12]["part"] == petlair.REPEAT_PART
    assert tiers[13]["po"] > tiers[12]["po"]  # o grau novo paga mais que repetir o já vencido (20/12/2026)
    # o salto: os de 5 e de 10 graus, com a comida somada, e o limite em `jump`
    assert lair["jump"] == petlair.JUMP and [j["tier"] for j in mine["jumps"]] == [17, 22]
    assert mine["jumps"][0]["cost"]["grades"] == 5
    assert client.post("/api/pet/act", json={"action": "ir", "arg": "praca"}, headers=headers).status_code == 200
    far = client.post("/api/pet/lair", json={"place": "praca", "tier": 12 + petlair.JUMP + 1}, headers=headers)
    assert far.status_code >= 400 and "salto" in far.text


def test_the_token_can_complete_the_missing_rare_food_with_cake_on_a_jump(world, monkeypatch):
    client, con, user = world
    monkeypatch.setattr(petdefense, "boss_at", lambda _: None)
    monkeypatch.setattr(petreunion, "at", lambda _: None)
    token, _ = auth.new_token(con, user.id, "Meu agente", "bichinho", 30)
    headers = {"Authorization": f"Bearer {token}"}
    pid = pet.hatch(con, user.id, None, "Musgo")
    assert client.post("/api/pet/act", json={"action": "ir", "arg": "praca"}, headers=headers).status_code == 200
    c = petlair.path_cost("praca", 0, 5)
    bag = {c["common"]: c["n"], pet.RARE_OF["mare"]: c["rare_n"] - 3, "bolo": 3 * petlair.CAKE_PER_RARE}
    with con:
        con.execute("UPDATE pets SET state = json_set(state, '$.items', json(?)) WHERE id = ?", (json.dumps(bag), pid))
    assert client.get("/api/pet/lair", headers=headers).json()["cake"]["per_rare"] == petlair.CAKE_PER_RARE
    body = {"place": "praca", "tier": 5}
    assert client.post("/api/pet/lair", json=body, headers=headers).status_code == 429
    r = client.post("/api/pet/lair", json=body | {"use_cake": True}, headers=headers)
    assert r.status_code == 200, r.text
    assert r.json()["result"]["spent"] == bag
    assert r.json()["result"]["grades"] == 5
    after = json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (pid,)).fetchone()[0])
    assert all(after["items"][item] == 0 for item in bag)


@pytest.mark.parametrize(("common", "rares", "cakes", "use_cake", "paid"), [
    (1, 4, 3, True, {"biscoito": 1, "amora_noite": 4}),  # com as raras, o bolo fica guardado
    (1, 3, 2, True, {"biscoito": 1, "amora_noite": 3, "bolo": 2}),  # falta 1 rara: 2 bolos
    (1, 0, 9, True, {"biscoito": 1, "bolo": 8}),  # faltam as 4: 8 bolos, sem teto
    (1, 0, 7, True, None),  # bolo a menos não completa: nada sai
    (1, 3, 1, True, None),  # um bolo não vale uma rara
    (0, 3, 2, True, None),  # o bolo não cobre a comum
    (1, 3, 2, False, None),  # sem marcar, o bolo não entra
])
def test_cake_only_covers_the_missing_rare_food(common, rares, cakes, use_cake, paid):
    bag = {"biscoito": common, "amora_noite": rares, "bolo": cakes, "mel_trovao": 10}
    state = {"items": bag.copy()}
    cost = {"common": "biscoito", "n": 1, "rare": "amora_noite", "rare_n": 4}
    assert petlair._pay(state, cost, use_cake) == paid
    assert state["items"] == {key: n - (paid or {}).get(key, 0) for key, n in bag.items()}
