"""O relógio, o chefão e os baús da Grande Ruptura no banco do jogo."""
import json
from datetime import datetime

import pytest

from cardline import db, pet, petagenda, petchest, petlive, petrupture, petrupture_live, petsessions
from test_petsessions import boss_admin, crowd, quiet_time, settings  # noqa: F401


def get(con, event):
    return con.execute("SELECT * FROM pet_ruptures WHERE id = ?", (event["id"],)).fetchone()


def setup_event(con, start, *, pace=False):
    with con:
        fronts = petrupture._draw(con, start, start + petrupture.STAY, 52)
        return petrupture._create(con, start, fronts, 52, pace=pace), fronts


def test_announcement_draws_five_and_keeps_the_same_frentes(tmp_path):
    con = db.connect(tmp_path / "db.sqlite")
    beginning = datetime(2027, 1, 6, 20, tzinfo=petrupture.TZ).timestamp()
    now = beginning - petrupture.TEASE + 1
    agenda = petagenda.view(con, now - 2)["rupture"]
    assert agenda["announced"] is None
    assert agenda["upcoming"] == {
        "starts_at": petrupture._iso(beginning), "ends_at": petrupture._iso(beginning + petrupture.STAY),
        "preview_at": petrupture._iso(beginning - petrupture.TEASE),
    }
    assert con.execute("SELECT COUNT(*) FROM pet_ruptures").fetchone()[0] == 0
    assert petagenda.view(con, now)["rupture"]["upcoming"] is None
    first = petrupture.view(con, None, now)["announced"]
    assert first and len({f["place"] for f in first["fronts"]}) == 5
    assert petrupture.view(con, None, now + 1)["announced"]["fronts"] == first["fronts"]
    with pytest.raises(petsessions.Invalid, match="Ruptura"):
        petsessions.create(con, boss_admin(con), "arena", "arena", beginning + 5, 40, 1, now)


def test_runtime_runs_five_fronts_in_order_and_pays_once(tmp_path, monkeypatch):
    con, start = db.connect(tmp_path / "db.sqlite"), quiet_time()
    event, fronts = setup_event(con, start, pace=True)
    users = [crowd(con, f["place"], [f"Ana{i}"], start - 1)[0][0] for i, f in enumerate(fronts)]
    ran = []

    def run(F, row, record=False):
        if F["kind"] == petrupture_live.BOSS:
            fighters = petlive._args(F, row)["pets"]
            return {"net": [1], "pets": [{"dealt": [42]} for _ in fighters]}
        a = petlive._args(F, row)
        ran.append((F["place"], row["idx"], a["corruption"]))
        return {"passed": True, "time": 21.0, "post_stats": [{"efetivo": 42} for _ in a["fighters"]]}

    monkeypatch.setattr(petlive, "_run", run)
    monkeypatch.setattr(petlive, "_fall", lambda F, row: row["t0"] + 50)
    monkeypatch.setattr(petlive, "free_points", lambda a, r, length: {
        f["user"]: a["hp_max"] for f in a["pets"]
    })
    levas_end = start + 21 + (petrupture.WAVES - 1) * (21 + petrupture.BREATH) + fronts[-1]["offset"]
    finished = levas_end + 50
    with con:
        petrupture_live.advance(con, levas_end)
    underway = petrupture.view(con, users[-1].id, levas_end)["active"]
    assert underway["waves"] == 75
    assert underway["last_front"] == underway["boss"]["place"] == fronts[-1]["place"]
    assert underway["order"] == [f["place"] for f in fronts[:-1]]
    assert underway["pulses"]
    assert any(len(changes) > 1 for _, _, changes in ran)
    assert any(changes[-1][1] >= petrupture.health_scale(20) for _, _, changes in ran)
    with con:
        petrupture_live.advance(con, finished)
    assert petrupture.settle_ready(con, finished) == len(users)
    assert petrupture.settle_ready(con, finished + 1) == 0
    owned = petrupture.view(con, users[-1].id, finished + 1)["last"]
    assert owned["won"] and owned["boss"]["down"] and owned["my"]["rank"] == 1
    assert owned["my"]["valid"] == 15 and owned["my"]["points"] == 18
    assert owned["my"]["sprite"] and owned["players"][0]["me"]
    assert all(p["rank"] == i for i, p in enumerate(owned["players"], 1))
    assert owned["my"]["prize"] == dict.fromkeys(pet.RARE_OF.values(), 10) | {
        fronts[-1]["rare"]: 30, "acai": 6, "remedio": 6,
    }
    assert owned["drawn"]["gear"]["rarity"] == "lendario"
    chest_id = owned["my"]["chest_id"]
    assert petchest.open_place(con, users[0].id, "praca", finished + 1, chest_id) == []
    chests = petchest.open_place(con, users[-1].id, "praca", finished + 1, chest_id)
    assert len(chests) == 1 and chests[0]["ruptura"]["rank"] == 1
    assert petchest.open_place(con, users[-1].id, "praca", finished + 2, chest_id) == []
    assert get(con, event)["finished_at"] == finished
    assert sum(petrupture.farm(con, users[-1].id, fronts[-1]["place"], finished + 1, 1, "defesa", "po")
               for _ in range(10)) == 11


def test_empty_front_and_real_wave_at_the_deadline(tmp_path):
    con, start = db.connect(tmp_path / "db.sqlite"), quiet_time()
    event, fronts = setup_event(con, start)
    user, _ = crowd(con, fronts[0]["place"], ["Ana"], start - 1)[0]
    with con:
        petrupture_live.advance(con, start + 300)
    state = petrupture.load(get(con, event))
    assert state["players"][str(user.id)]["valid"] == 3
    assert state["waves"][fronts[1]["place"]] == 0
    # A partida já correu três ciclos reais. Retire o defensor e deixe o relógio encerrar a edição.
    with con:
        con.execute("UPDATE pets SET place='rancho', state=json_set(state, '$.place', 'rancho')")
        petrupture_live.advance(con, start + petrupture.STAY)
    ended = get(con, event)
    assert ended["finished_at"] == start + petrupture.STAY and not ended["won"]
    state = petrupture.load(ended)
    assert state["drawn"] is None
    assert state["prizes"][str(user.id)] == {"remedio": 2}
    assert petrupture.effect(con, fronts[1]["place"], ended["finished_at"]) == -5
    assert petrupture.effect(con, fronts[1]["place"], ended["finished_at"] + petrupture.EFFECT_TIME) == 0


def test_migration_creates_rupture_tables(tmp_path):
    path = tmp_path / "db.sqlite"
    con = db.connect(path)
    with con:
        for table in ("pet_rupture_paid", "pet_rupture_farm", "pet_ruptures"):
            con.execute(f"DROP TABLE {table}")
        con.execute("PRAGMA user_version=94")
    con.close()
    con = db.connect(path)
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
    assert con.execute("SELECT COUNT(*) FROM pet_ruptures").fetchone()[0] == 0


def test_hold_requires_majority_and_keeps_the_common_deadline(tmp_path):
    con, start = db.connect(tmp_path / "db.sqlite"), quiet_time()
    event, fronts = setup_event(con, start)
    place = fronts[0]["place"]
    users = [user for user, _ in crowd(con, place, ["Ana", "Bia", "Caio"], start - 60)]
    state = petrupture.load(event)
    state["waves"][place] = 13
    with con:
        con.execute("UPDATE pet_ruptures SET state=? WHERE id=?", (json.dumps(state), event["id"]))
        petrupture_live.advance(con, start + 1)
        assert "1 de 2" in petrupture_live.hold(con, users[0].id, place, start + 2)
        assert "1 de 2" in petrupture_live.hold(con, users[0].id, place, start + 3)
        assert "mais um ciclo" in petrupture_live.hold(con, users[1].id, place, start + 4)
    row = get(con, event)
    assert row["ends_at"] == start + petrupture.STAY
    assert petrupture.load(row)["holds"][place] == 1


def test_agenda_and_hold_with_bearer_token(settings):
    from fastapi.testclient import TestClient

    from cardline import auth
    from cardline.server import create_app

    con = db.connect(settings.db_path)
    uid = boss_admin(con)
    token, _ = auth.new_token(con, uid, "Ruptura", "bichinho", 30)
    client = TestClient(create_app(settings))
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/pet/eventos", headers={"Authorization": "Bearer invalido"}).status_code == 401
    agenda = client.get("/api/pet/eventos", headers=headers)
    assert agenda.status_code == 200
    assert agenda.json()["rupture"].keys() == {"active", "announced", "last", "upcoming"}
    failed = client.post("/api/pet/ruptura/segurar", headers=headers, json={"place": "praia"})
    assert failed.status_code == 400 and "frente" in failed.json()["detail"]


def clock_result(F, row, record=False):
    fighters = petlive._args(F, row)["fighters"]
    return {"passed": True, "time": 21.0, "post_stats": [{"efetivo": 42} for _ in fighters]}


def test_new_front_wakes_on_arrival_and_releases_defender_when_fight_ends(tmp_path, monkeypatch):
    con, start = db.connect(tmp_path / "db.sqlite"), quiet_time()
    event, fronts = setup_event(con, start, pace=True)
    first, second = (f["place"] for f in fronts[:2])
    user, pid = crowd(con, first, ["Ana"], start - 1)[0]
    monkeypatch.setattr(petlive, "_run", clock_result)
    with con:
        petrupture_live.advance(con, start + 20)
        F = petrupture_live.at(con, second, start + 20)
        waiting = petrupture_live.current(con, F)
        assert json.loads(waiting["room"])["waiting"]
        assert petrupture.load(get(con, event))["waves"][first] == 0
        petrupture_live.advance(con, start + 21)
        assert petrupture.load(get(con, event))["players"][str(user.id)]["valid"] == 1
        row = con.execute("SELECT * FROM pets WHERE id = ?", (pid,)).fetchone()
        petlive.leave(con, row, first, start + 22)
        state = pet._stored(row, start + 22) | {"place": second}
        assert petlive.join(con, row, state, second, start + 22)
        con.execute("UPDATE pets SET state = ?, place = ? WHERE id = ?", (json.dumps(state), second, pid))
        F = petrupture_live.at(con, second, start + 22)
        resumed = petrupture_live.current(con, F)
        assert resumed["t0"] == start + 22 and resumed["idx"] == waiting["idx"]
        assert json.loads(resumed["room"])["fighters"][0]["user"] == user.id
        petrupture_live.advance(con, start + 43)
        sheet = petrupture.load(get(con, event))
        assert sheet["players"][str(user.id)]["places"] == {first: 1, second: 1}
        assert sheet["pace"][second] == start + 43 + petrupture.BREATH


def test_purification_changes_global_pressure_and_reinforces_the_last_front(tmp_path, monkeypatch):
    con, start = db.connect(tmp_path / "db.sqlite"), quiet_time()
    event, fronts = setup_event(con, start, pace=True)
    first, last = (f["place"] for f in fronts[:2])
    for i, place in enumerate((first, last)):
        crowd(con, place, [f"Def{i}"], start - 1)
    state = petrupture.load(event)
    state["cleared"] = {f["place"]: start - 1 for f in fronts[2:]}
    state["waves"][first] = 14
    monkeypatch.setattr(petlive, "_run", clock_result)
    with con:
        con.execute("UPDATE pet_ruptures SET state = ? WHERE id = ?", (json.dumps(state), event["id"]))
        petrupture_live.advance(con, start + 20)
        F = petrupture_live.at(con, last, start + 20)
        row = petrupture_live.current(con, F)
        assert json.loads(row["room"])["reinforcements"] == pytest.approx(.30)
        petrupture_live.advance(con, start + 21)
        updated = petrupture.load(get(con, event))
        assert petrupture.global_pressure(updated) == 1 + petrupture.PURIFY_PRESSURE
        F = petrupture_live.at(con, last, start + 21)
        pressure = petrupture_live._pressure(updated, F["front"])
        assert petlive._args(F, petrupture_live.current(con, F))["corruption"][-1] == (
            1.0, petrupture.health_scale(pressure) * petrupture.FINAL_HEALTH,
        )
        petrupture_live.advance(con, start + 44)
        F = petrupture_live.at(con, last, start + 44)
        room = json.loads(petrupture_live.current(con, F)["room"])
        assert room["reinforcements"] == .5 and room["reaction"] == F["front"]["reaction"]


def test_late_wave_can_finish_before_deadline_but_never_after(tmp_path, monkeypatch):
    con, start = db.connect(tmp_path / "db.sqlite"), quiet_time()
    event, fronts = setup_event(con, start, pace=True)
    place = fronts[0]["place"]
    end = event["ends_at"]
    crowd(con, place, ["Ana"], end - 90)
    state = petrupture.load(event)
    state["pace"][place] = end - 35
    monkeypatch.setattr(petlive, "_run", clock_result)
    with con:
        con.execute("UPDATE pet_ruptures SET state = ? WHERE id = ?", (json.dumps(state), event["id"]))
        petrupture_live.advance(con, end)
    closed = get(con, event)
    assert closed["finished_at"] == end
    assert petrupture.load(closed)["waves"][place] == 1
    rows = con.execute("SELECT closed, result FROM pet_live WHERE fight = ? ORDER BY idx", (f"ruptura:{event['id']}:{place}",)).fetchall()
    assert rows[0]["closed"] == end - 14 and json.loads(rows[0]["result"])["passed"]
    assert rows[1]["closed"] == end and rows[1]["result"] is None
