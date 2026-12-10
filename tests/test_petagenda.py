"""A agenda dos eventos (`petagenda`, 10/12/2026): o que está acontecendo agora em todos os lugares e o que vem nos
próximos sete dias, com as sessões do painel do administrador marcadas como experimentais. A rota abre sem entrar."""
import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pet, petagenda, petdefense, petlair, petreunion, petsessions
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas  # aqui o login é o de verdade: a rota abre sem entrar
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


def test_a_lair_call_on_the_field_comes_now_with_the_tier_and_whose_it_is(world):
    _, con = world
    now = quiet_time()
    user = auth.upsert_user(con, "amiga@teste.dev", "Amiga Souza")
    with con:
        con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, owner, tier, t0, t1) VALUES (-7, 'pantano', 25, 100, ?, ?, ?, 359, ?, ?)",
                    (petdefense._iso(now - 600), petdefense._iso(now + 3000), user.id, now - 600, now + 3000))
    mine = next(x for x in petagenda.view(con, now, user.id)["now"] if x["kind"] == "covil")
    assert mine["place"] == "pantano" and mine["tier"] == 359 and mine["bosses"][0]["hp_pct"] == 25 and mine["mine"]
    assert not next(x for x in petagenda.view(con, now)["now"] if x["kind"] == "covil")["mine"]  # sem entrar, de ninguém
    with con:
        con.execute("UPDATE pet_bosses SET done = ? WHERE slot = -7", (now - 1,))
    assert not [x for x in petagenda.view(con, now)["now"] if x["kind"] == "covil"]  # quem caiu sai do campo


def test_the_route_opens_without_login_and_by_the_token(world):
    client, con = world
    r = client.get("/api/pet/eventos")
    assert r.status_code == 200, r.text
    assert r.json()["next"] and "now" in r.json()
    assert client.get("/api/pet").status_code == 401  # o resto continua fechado
    assert client.post("/api/pet/eventos").status_code in (401, 405)
    user = auth.upsert_user(con, "amiga@teste.dev", "Amiga Souza")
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
