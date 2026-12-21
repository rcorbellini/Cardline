"""A defesa ao vivo (09/12/2026, o dono: "agora a única batalha que não é ao vivo é a defesa"): uma sala por lugar, igual
para todos, que luta no nível mais alto entre as contas dela que não estão no muro. Quando a sala passa, toda conta até
esse nível sobe um; quem está acima segura. Carregar o amigo continua ("o jogo é pra ser multiplayer com esse apelo de um
ajudar o outro"), e sozinho é a defesa de antes. A medida e as escolhas: docs/bichinho-defesa-sala.md."""

import json

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pet, petdefense, petlive
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas

T0 = 1_800_000_000.0  # na grade das rodadas (múltiplo de 100 s)
L = petdefense.LEVEL_TIME
WELL = dict(food=90.0, energy=100.0, joy=90.0, spoil=80.0, respect=80.0, health=100.0, sleep_until=0.0)


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.petgoals.picks", lambda user_id, now, travel=True: ([], []))
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)
    monkeypatch.setattr("cardline.petreunion.live", lambda *args: None)
    settings = Settings(root=tmp_path, admin_email="ana@teste.dev")
    con = db.connect(settings.db_path)
    ana = auth.upsert_user(con, "ana@teste.dev", "Ana Teste")
    bia = auth.upsert_user(con, "bia@teste.dev", "Bia Teste")
    for u in (ana, bia):
        auth.set_profile(con, u.id, public=True)
    return con, ana, bia


def patch_state(con, pet_id, **changes) -> None:
    state = json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (pet_id,)).fetchone()[0]) | changes
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state), pet_id))


def bring(con, user, name: str, place: str, level: int, at: float) -> int:
    """Um bichinho bem cuidado da conta, com a defesa do lugar no `level`, chegando lá em `at`."""
    pid = pet.hatch(con, user.id, None, name, now=at - 10)
    patch_state(con, pid, **WELL)
    with con:
        petdefense.store(con, petdefense.load(con, user.id, place, at) | {"level": level, "best": level - 1}, at)
    pet.act(con, user.id, "ir", place, now=at)
    return pid


def walk(con, user, pid, now):
    row = con.execute("SELECT * FROM pets WHERE id = ?", (pid,)).fetchone()
    state = pet._open(row, now)
    with con:
        d, _ = petdefense.advance(con, row, state, now)
        pet._save(con, row, state, now)
    return d


def rule(monkeypatch, passes):
    """A rodada passa ou não pela regra do teste (`passes(level, pets)`): a luta de verdade fica, o resultado é o da regra."""
    real = petdefense.simulate

    def simulate(place, level, fighters, *args, **kwargs):
        return real(place, level, fighters, *args, **kwargs) | {"passed": passes(level, {f["pet"] for f in fighters})}
    monkeypatch.setattr(petdefense, "simulate", simulate)


def test_the_room_fights_the_highest_level_that_is_not_walled_and_everyone_below_climbs(world, monkeypatch):
    """A Ana no nível 40 e a Bia no 10, no mesmo lugar, numa sala que passa até o 29. A primeira rodada é no 40 (a mais
    alta): a sala falha e a Ana fica no muro, e a Bia segura. A sala desce para o nível da Bia, que sobe um por rodada até
    o muro dela; a Ana, acima, segura. Com as duas no muro, a sala segura sem lutar, e a cena mostra a luta do muro mais
    alto."""
    con, ana, bia = world
    rule(monkeypatch, lambda level, pets: level < 30)
    a = bring(con, ana, "Aninha", "praca", 40, T0)
    b = bring(con, bia, "Bibi", "praca", 10, T0)
    first = walk(con, ana, a, T0 + L)
    assert first["level"] == 40 and first["state"]["fail"][0] == 40  # a primeira rodada foi a dela, e falhou
    assert walk(con, bia, b, T0 + L)["level"] == 10  # a Bia, abaixo, segurou
    da, db_ = walk(con, ana, a, T0 + 30 * L), walk(con, bia, b, T0 + 30 * L)
    assert da["level"] == 40 and db_["level"] == 30 and db_["best"] == 29 and db_["state"]["fail"][0] == 30
    rounds = con.execute("SELECT level, passed, held, users FROM pet_rounds WHERE place = 'praca' ORDER BY at").fetchall()
    levels = [r["level"] for r in rounds]
    low = levels.index(10)  # a sala tenta o 40 de novo quando muda (a Bia chegou, o humor da hora): cada vez, uma rodada
    assert 1 <= low <= 3 and set(levels[:low]) == {40} and levels[low:low + 2] == [10, 11]
    assert all(r["passed"] == 0 for r in rounds[:low]) and rounds[low]["passed"] == 1
    assert rounds[-1]["held"] == 1 and rounds[-1]["level"] is None and rounds[-1]["users"] == 2
    view = petdefense.view(con, ana, T0 + 30 * L + 10)["defense"]
    assert view["room"] == {"level": 40, "mine": 40, "walled": True, "accounts": 2} and view["replay"]["level"] == 40
    assert view["live"]["fight"] == "levas:praca"


def test_a_strong_friend_carries_the_weak_one_past_his_own_wall(world, monkeypatch):
    """Carregar o amigo: a Bia sozinha passa até o 19; com a Ana, forte, a sala passa até o 99. Na sala, a Bia sobe um por
    rodada junto e passa do muro dela, cada uma com o prêmio do próprio nível."""
    con, ana, bia = world
    strong = {}
    rule(monkeypatch, lambda level, pets: level < (100 if strong["a"] in pets else 20))
    strong["a"] = bring(con, ana, "Aninha", "bosque", 50, T0)
    b = bring(con, bia, "Bibi", "bosque", 15, T0)
    coins = pet._open(con.execute("SELECT * FROM pets WHERE id = ?", (b,)).fetchone(), T0)["coins"]
    db_ = walk(con, bia, b, T0 + 12 * L)
    # doze rodadas: a da chegada (a Bia entrou na sala já aberta; a conta dela entra na seguinte) e onze subindo junto, do 15
    # ao 25, além do muro dela (19)
    assert db_["level"] == 26 and db_["best"] == 25
    assert walk(con, ana, strong["a"], T0 + 12 * L)["level"] == 62
    assert pet._open(con.execute("SELECT * FROM pets WHERE id = ?", (b,)).fetchone(), T0 + 12 * L)["coins"] > coins
    helped = con.execute("SELECT SUM(levels) FROM pet_assists WHERE helper_user = ? AND owner_user = ?", (ana.id, bia.id)).fetchone()[0]
    assert helped and helped >= 10  # a Ana ajudou a Bia em cada nível (a moeda de quem ajuda)


def test_everyone_in_the_place_sees_the_same_round(world, monkeypatch):
    """Uma luta só por lugar: as duas contas veem a mesma rodada, na mesma ordem, com a mesma reprise; o placar de cada
    bichinho entra na linha da rodada."""
    con, ana, bia = world
    a = bring(con, ana, "Aninha", "pico", 5, T0)
    b = bring(con, bia, "Bibi", "pico", 3, T0)
    now = T0 + 3 * L + 40
    va, vb = petdefense.view(con, ana, now)["defense"], petdefense.view(con, bia, now)["defense"]
    assert va["live"]["fight"] == vb["live"]["fight"] == "levas:pico"
    assert va["replay_since"] == vb["replay_since"] and va["replay"]["tracks"] == vb["replay"]["tracks"]
    assert sorted(f["pet"] for f in va["team"]) == sorted(f["pet"] for f in vb["team"]) == sorted([a, b])
    assert va["room"]["level"] == vb["room"]["level"] and va["room"]["mine"] != vb["room"]["mine"]
    row = con.execute("SELECT * FROM pet_rounds WHERE place = 'pico' AND held = 0 ORDER BY at DESC").fetchone()
    data = json.loads(row["data"])
    assert set(data["pets"]) == {str(a), str(b)} and set(data["users"]) == {str(ana.id), str(bia.id)}
    assert all("stats" in p and "dps" in p for p in data["pets"].values()) and row["map"] == "sobrevivencia"


def test_the_hunt_records_the_wall_when_monsters_exceed_the_limit(world, tmp_path, monkeypatch):
    con, ana, _ = world
    place = "bosque"
    fighter = petdefense.fighter

    def durable(*args, **kwargs):
        return fighter(*args, **kwargs) | {"hp": 1e12, "dmg": 0, "splash": 0}

    monkeypatch.setattr(petdefense, "fighter", durable)
    a = bring(con, ana, "Aninha", place, 1, T0)
    now = T0 + L + 1
    d = walk(con, ana, a, now)
    assert d["level"] == 1 and d["best"] == 0
    assert d["state"]["fail_res"]["leaks"] == 12
    assert d["state"]["fail_res"]["lives"] == 1
    view = petdefense.view
    monkeypatch.setattr(petdefense, "view", lambda c, user, _now, *a: view(c, user, now, *a))
    token, _ = auth.new_token(con, ana.id, "Defesa", "bichinho", 30)
    settings = Settings(root=tmp_path, admin_email="ana@teste.dev")
    with TestClient(create_app(settings), headers={"Authorization": f"Bearer {token}"}) as client:
        response = client.get("/api/pet/defense")
    assert response.status_code == 200
    defense = response.json()["defense"]
    assert defense["wall"]["survivor_limit"] == defense["replay"]["survivor_limit"] == 6
    assert defense["wall"]["leaks"] == 12 and not defense["replay"]["passed"]


def test_arriving_at_an_empty_place_starts_the_round_now(world):
    """Quem chega num lugar vazio não espera a próxima rodada: a sala da rodada de agora se refaz com ele."""
    con, ana, _ = world
    a = bring(con, ana, "Aninha", "gruta", 1, T0 + 30)
    row = con.execute("SELECT room FROM pet_live WHERE fight = 'levas:gruta'").fetchone()
    assert [f["pet"] for f in json.loads(row["room"])["fighters"]] == [a]
    assert walk(con, ana, a, T0 + L + 1)["best"] >= 1  # a rodada em que ele chegou já contou


def test_a_boss_in_the_place_pauses_the_waves(world, monkeypatch):
    """O chefão ao vivo no lugar pausa as levas: a rodada das levas que cruza com ele não luta e não mexe no nível."""
    con, ana, _ = world
    a = bring(con, ana, "Aninha", "vulcao", 1, T0)
    monkeypatch.setattr(petlive, "at", lambda con, place, ts: {"key": "x"} if T0 + 2 * L <= ts < T0 + 5 * L else None)
    walk(con, ana, a, T0 + 2 * L)
    level = petdefense.load(con, ana.id, "vulcao")["level"]
    F = petlive.waves("vulcao")
    with con:
        petlive.ensure(con, F, T0 + 5 * L + 1)
    rooms = [json.loads(r["room"]) for r in con.execute("SELECT room FROM pet_live WHERE fight = 'levas:vulcao' AND t0 >= ? AND t0 < ?",
                                                        (T0 + 2 * L, T0 + 5 * L))]
    assert rooms and all(r.get("paused") for r in rooms)
    assert petdefense.load(con, ana.id, "vulcao")["level"] == level


def test_the_wall_holds_while_the_strengths_drift_a_little_each_round(world, monkeypatch):
    """O muro fica guardado para a mesma sala (os mesmos bichinhos), não para a força exata: a comida, a alegria e o humor
    mudam um pouco a cada minuto, e antes a sala tentava o muro de cima toda rodada (09/12/2026, visto no ar). Ele volta a
    ser tentado a cada `WALL_RETRY` rodadas, para o treino e o item novo valerem."""
    import itertools
    con, ana, bia = world
    rule(monkeypatch, lambda level, pets: level < 30)
    drift, real = itertools.count(), petdefense.signature
    monkeypatch.setattr(petdefense, "signature", lambda fighters: f"{real(fighters)}#{next(drift)}")  # cada rodada, outra força
    a = bring(con, ana, "Aninha", "praca", 40, T0)
    b = bring(con, bia, "Bibi", "praca", 10, T0)
    walk(con, ana, a, T0 + 2 * L)
    for k in range(3, 12):  # a conta é feita a cada rodada, como no ar (a tela, a varredura)
        walk(con, bia, b, T0 + k * L)
    levels = [r["level"] for r in con.execute("SELECT level FROM pet_rounds WHERE place = 'praca' ORDER BY at")]
    assert levels.count(40) <= 2 and walk(con, bia, b, T0 + 12 * L)["level"] >= 18
    retry = T0 + (2 + petdefense.WALL_RETRY) * L  # a mesma sala tenta o muro de novo depois de `WALL_RETRY` rodadas
    walk(con, bia, b, retry + L)
    later = [r["level"] for r in con.execute("SELECT level FROM pet_rounds WHERE place = 'praca' AND at > ? ORDER BY at", (T0 + 13 * L,))]
    assert 40 in later
