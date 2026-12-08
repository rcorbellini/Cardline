"""O covil pelo token (08/12/2026): o programa lê os graus com o degrau de 10 níveis e a parte do prêmio do grau novo,
como a página."""

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pet, petlair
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
    assert mine["open"] == 13 and tiers[13]["part"] == petlair.NEW_PART and tiers[12]["part"] == 1.0
    assert tiers[13]["po"] < tiers[12]["po"] * 1.5  # o grau novo paga a parte dele, não um prêmio inteiro a mais
    # o salto: os de 5 e de 10 graus, com a comida somada, e o limite em `jump`
    assert lair["jump"] == petlair.JUMP and [j["tier"] for j in mine["jumps"]] == [17, 22]
    assert mine["jumps"][0]["cost"]["grades"] == 5
    assert client.post("/api/pet/act", json={"action": "ir", "arg": "praca"}, headers=headers).status_code == 200
    far = client.post("/api/pet/lair", json={"place": "praca", "tier": 12 + petlair.JUMP + 1}, headers=headers)
    assert far.status_code >= 400 and "salto" in far.text
