"""A agenda dos eventos (`petagenda`, 10/12/2026): o que está acontecendo agora em todos os lugares e o que vem nos
próximos sete dias, com as sessões do painel do administrador marcadas como experimentais e quem chamou o covil e a
Trombeta. A rota pede a sessão ou o token, como o resto da API."""
import json

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pet, petagenda, petdefense, petlair, petreunion, petsessions
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas  # aqui o login é o de verdade
HOUR = 3600.0


def quiet_time() -> float:
    """O começo de um trecho de seis horas sem Reunião por perto (o chefão de evento chega uma hora depois)."""
    t = (int(1_800_000_000.0 // petdefense.BOSS_EVERY) + 1) * petdefense.BOSS_EVERY
    while petreunion.next_start(t - 7 * HOUR) < t + 7 * HOUR:
        t += petdefense.BOSS_EVERY
    return t + 60.0


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-12-10"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-12-10"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    settings = Settings(root=tmp_path, admin_email="dono@teste.dev")
    con = db.connect(settings.db_path)
    petsessions.clear()
    with TestClient(create_app(settings)) as client:
        yield client, con
    petsessions.clear()


def test_the_week_brings_the_event_bosses_the_reunion_and_the_arena_night(world):
    _, con = world
    now = quiet_time()
    v = petagenda.view(con, now)
    kinds = [x["kind"] for x in v["next"]]
    assert kinds.count("evento") >= 24  # um a cada seis horas, menos os da janela da Reunião
    assert kinds.count("reuniao") == 1 and kinds.count("arena") == 1
    first = v["next"][0]
    assert first["kind"] == "evento" and not first["live"] and not first["experimental"]
    assert first["place"] == petdefense.boss_at(now + petdefense.BOSS_DELAY)["place"]  # o mesmo do relógio do jogo
    assert all(x["starts_at"] < v["until"] for x in v["next"])
    rv = next(x for x in v["next"] if x["kind"] == "reuniao")
    assert len(rv["bosses"]) == 3 and rv["place"] == petreunion.host(petreunion.next_start(now))


def test_the_admin_session_comes_marked_experimental_with_the_power(world):
    _, con = world
    now = quiet_time()
    admin = auth.upsert_user(con, "dono@teste.dev", "Dono").id
    petsessions.create(con, admin, "evento", "vulcao", now + 2 * HOUR + 1800, 45, 1.5, now)
    v = petagenda.view(con, now)
    ses = next(x for x in v["next"] if x.get("experimental"))
    assert ses["kind"] == "evento" and ses["place"] == "vulcao" and ses["power"] == 1.5
    assert "experimental" in v["experimental_text"].lower()
    live = petagenda.view(con, now + 2 * HOUR + 1900)  # quando começa, vem em "agora", com a vida
    now_ev = next(x for x in live["now"] if x["kind"] == "evento")
    assert now_ev["experimental"] and now_ev["live"] and now_ev["bosses"][0]["hp_pct"] == 100


def test_a_lair_call_on_the_field_comes_now_with_the_tier_and_who_called(world):
    _, con = world
    now = quiet_time()
    user = auth.upsert_user(con, "amiga@teste.dev", "Amiga Souza")
    other = auth.upsert_user(con, "outro@teste.dev", "Outro Lima")
    pid = pet.hatch(con, user.id, None, "Musgo", now=now)
    with con:
        con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, owner, tier, t0, t1) VALUES (-7, 'pantano', 25, 100, ?, ?, ?, 359, ?, ?)",
                    (petdefense._iso(now - 600), petdefense._iso(now + 3000), user.id, now - 600, now + 3000))
        con.execute("INSERT INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos) VALUES (-7, ?, ?, 0, 0)", (user.id, pid))
        con.execute("UPDATE users SET public = 0 WHERE id = ?", (user.id,))  # o perfil público é o padrão
    mine = next(x for x in petagenda.view(con, now, user)["now"] if x["kind"] == "covil")
    assert mine["place"] == "pantano" and mine["tier"] == 359 and mine["bosses"][0]["hp_pct"] == 25
    assert mine["by"]["mine"] and mine["by"]["pet"] == "Musgo"
    theirs = next(x for x in petagenda.view(con, now, other)["now"] if x["kind"] == "covil")["by"]
    assert theirs["pet"] == "Musgo" and not theirs["mine"] and theirs["handle"] is None  # a conta dela é privada para o outro
    with con:
        con.execute("UPDATE users SET public = 1 WHERE id = ?", (user.id,))
    seen = next(x for x in petagenda.view(con, now, other)["now"] if x["kind"] == "covil")["by"]
    assert seen["handle"] == f"@{auth.get_user(con, user.id).handle}"
    with con:
        con.execute("UPDATE pet_bosses SET done = ? WHERE slot = -7", (now - 1,))
    assert not [x for x in petagenda.view(con, now)["now"] if x["kind"] == "covil"]  # quem caiu sai do campo


def test_the_route_asks_for_the_login_or_the_token(world):
    client, con = world
    assert client.get("/api/pet/eventos").status_code == 401  # nenhuma rota fica exposta sem entrar
    user = auth.upsert_user(con, "amiga@teste.dev", "Amiga Souza")
    client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))
    r = client.get("/api/pet/eventos")
    assert r.status_code == 200, r.text
    assert r.json()["next"] and "now" in r.json()
    client.cookies.clear()
    token, _ = auth.new_token(con, user.id, "Meu agente", "bichinho", 30)
    by_token = client.get("/api/pet/eventos", headers={"Authorization": f"Bearer {token}"})
    assert by_token.status_code == 200 and by_token.json()["next"]


def test_the_queen_session_comes_as_the_queen_and_experimental(world):
    _, con = world
    now = quiet_time()
    admin = auth.upsert_user(con, "dono@teste.dev", "Dono").id
    place = next(p for p in petlair.bosses() if p not in (petdefense.boss_at(now + HOUR) or {}).get("place", ""))
    petsessions.create(con, admin, "rainha", place, None, 60, 2.0, now)
    q = next(x for x in petagenda.view(con, now + 60)["now"] if x["kind"] == "rainha")
    assert q["experimental"] and q["power"] == 2.0 and q["place"] == place and pet.PLACES[place]["label"] == q["place_label"]


def test_the_challenger_horn_comes_as_its_own_kind_with_who_blew_it(world):
    _, con = world
    now = quiet_time() + 4 * HOUR  # depois do chefão de evento da agenda: a trombeta só toca fora dele
    user = auth.upsert_user(con, "amiga@teste.dev", "Amiga Souza")
    pet.hatch(con, user.id, None, "Musgo", now=now)
    place = petdefense.event_places()[0]
    petsessions.horn(con, user.id, place, now)
    v = petagenda.view(con, now + 60)
    horn = next(x for x in v["now"] if x["kind"] == "trombeta")
    assert horn["place"] == place and not horn["experimental"] and horn["by"]["pet"] == "Musgo"
    assert not [x for x in v["now"] if x["kind"] == "evento"]  # não aparece duas vezes
    assert json.dumps(v)  # a resposta sai em JSON
