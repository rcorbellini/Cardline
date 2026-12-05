"""A intenção que aparece no intervalo tem consequência real e pequena, paga uma vez por rodada, sem limite por dia."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Barrier
import json
import random
import sqlite3

import pytest

from cardline import auth, db, pet, petdefense, petintent, petreunion

T0 = 1764610000.0


@pytest.fixture
def square(tmp_path, monkeypatch):
    path = tmp_path / "praca.db"
    con = db.connect(path)
    users = [auth.upsert_user(con, f"praca{i}@example.invalid", name) for i, name in enumerate(("Caju", "Duda"))]
    ids = []
    for u, name in zip(users, ("Caju", "Duda")):
        pid = pet.hatch(con, u.id, None, name, now=T0 - 100)
        row = con.execute("SELECT state FROM pets WHERE id=?", (pid,)).fetchone()
        st = json.loads(row[0]) | {"food": 48, "energy": 62, "joy": 70}
        with con:
            con.execute("UPDATE pets SET state=? WHERE id=?", (json.dumps(st), pid))
        pet.act(con, u.id, "ir", "praca", now=T0)
        ids.append(pid)
    monkeypatch.setattr(petdefense, "event_for", lambda *a: None)
    monkeypatch.setattr(petreunion, "live", lambda *a: None)
    yield con, path, users, ids
    con.close()


def set_offer(square, kind, monkeypatch, owner=0):
    con, _, users, ids = square
    user = users[owner]

    def choose(conn, user_id, since, fighters, left, now):
        return {"kind": kind, "round": since, "actor": ids[owner], "partner": ids[1-owner] if kind == "oferecer" else None}
    monkeypatch.setattr(petintent, "_pick", choose)
    action = petdefense.view(con, user, T0 + 1)["defense"]["intent_offer"]
    saved = petdefense.load(con, user.id, "praca")["state"]["intent"]
    assert action == saved["offer"] and action["kind"] == kind
    return action["round"], saved["starts"] + 3


def journal(con, pid):
    return con.execute("SELECT text FROM pet_events WHERE pet_id=? AND kind='intencao' ORDER BY id", (pid,)).fetchall()


@pytest.mark.parametrize("kind", list(petintent.GAINS))
def test_each_gesture_changes_the_actual_needs_and_writes_each_diary(square, monkeypatch, kind):
    con, _, users, ids = square
    since, now = set_offer(square, kind, monkeypatch)
    before = {pid: pet._open(con.execute("SELECT * FROM pets WHERE id=?", (pid,)).fetchone(), now) for pid in ids}
    result = petintent.complete(con, users[0], since, now)
    assert result and users[0].name in result["text"] and "recuperou" in result["text"]
    assert "+0," in result["say"] and "recuperou" not in result["say"]
    beneficiaries = ids if kind == "oferecer" else ids[:1]
    assert [c["pet"] for c in result["changes"]] == beneficiaries
    for pid, gains, change in zip(beneficiaries, petintent.GAINS[kind], result["changes"], strict=True):
        st = json.loads(con.execute("SELECT state FROM pets WHERE id=?", (pid,)).fetchone()[0])
        assert change["needs"] == gains
        for key, value in gains.items():
            assert st[key] == pytest.approx(before[pid][key] + value)
        assert [row["text"] for row in journal(con, pid)] == [result["text"]]
    assert petintent.complete(con, users[0], since, now + 1) is None
    assert petdefense.view(con, users[0], now + 1)["defense"]["intent_offer"] is None


def test_round_rolls_once_including_an_empty_roll_and_after_the_trophy_leaves(square, monkeypatch):
    con, _, users, _ = square
    calls = []
    monkeypatch.setattr(petintent, "_pick", lambda *args: calls.append(1))
    assert petdefense.view(con, users[0], T0 + 1)["defense"]["intent_offer"] is None
    assert petdefense.view(con, users[0], T0 + 2)["defense"]["intent_offer"] is None
    assert calls == [1]

    # A conta que está ajudando traz o troféu ao intervalo já sorteado.
    since, now = set_offer(square, "comer", monkeypatch, owner=1)
    monkeypatch.setattr(pet, "arena_holders", lambda *args: {users[0].id})
    assert petdefense.view(con, users[1], T0 + 2)["defense"]["intent_offer"] is None
    monkeypatch.setattr(pet, "arena_holders", lambda *args: set())
    assert petintent.complete(con, users[1], since, now) is None
    assert petdefense.view(con, users[1], T0 + 3)["defense"]["intent_offer"] is None


@pytest.mark.parametrize("why", ["trofeu", "evento", "reuniao", "mudou", "sono", "aliado_saiu"])
def test_the_server_rechecks_the_team_and_needs_before_a_share(square, monkeypatch, why):
    con, _, users, ids = square
    since, now = set_offer(square, "oferecer", monkeypatch)
    if why == "trofeu":
        monkeypatch.setattr(pet, "arena_holders", lambda *args: {users[1].id})
    elif why == "evento":
        monkeypatch.setattr(petdefense, "event_for", lambda *args: {"slot": 9})
    elif why == "reuniao":
        monkeypatch.setattr(petreunion, "live", lambda *args: {"place": "praca"})
    elif why == "sono":
        monkeypatch.setattr(pet, "asleep", lambda state, ts: True)
    else:
        pid = ids[0] if why == "mudou" else ids[1]
        row = con.execute("SELECT * FROM pets WHERE id=?", (pid,)).fetchone()
        state = pet._open(row, now)
        state["place"] = "rancho"
        with con:
            pet._save(con, row, state, now)
    assert petintent.complete(con, users[0], since, now) is None
    assert not journal(con, ids[0]) and not journal(con, ids[1])


def test_round_clock_and_the_last_monster_including_boss_death(square, monkeypatch):
    con, _, users, _ = square
    since, now = set_offer(square, "comer", monkeypatch)
    assert petintent.complete(con, users[0], since, now - 3) is None
    assert petintent.complete(con, users[0], since + 1, now) is None
    assert petintent.complete(con, users[0], since, since + 98.01) is None
    monkeypatch.setattr(petdefense, "simulate", lambda *a, **kw:
                        {"time": 50, "tracks": [{"end": 60, "fate": "caiu", "boss": True}]})
    assert petintent.complete(con, users[0], since, since + 62) is None
    assert petintent.complete(con, users[0], since, since + 62.3)


def test_no_daily_limit_and_a_full_bar_still_plays_the_scene(square, monkeypatch):
    con, _, users, ids = square
    for i in range(5):  # cinco cenas de hoje no diário: a próxima ainda paga
        with con:
            con.execute("INSERT INTO pet_events(pet_id,user_id,at,kind,ref,text) VALUES(?,?,?,'intencao',?,?)",
                        (ids[1], users[1].id, datetime.fromtimestamp(T0 - 60 * i).astimezone().isoformat(), f"praca:outra:{i}", "Visita"))
    since, now = set_offer(square, "oferecer", monkeypatch)
    row = con.execute("SELECT * FROM pets WHERE id=?", (ids[0],)).fetchone()
    state = pet._open(row, now)
    state["joy"] = 100
    with con:
        pet._save(con, row, state, now)
    result = petintent.complete(con, users[0], since, now)
    assert [c["needs"] for c in result["changes"]] == [{}, {"food": .15}]
    assert result["say"].endswith("(Duda +0,15 de saciedade)")
    assert len(journal(con, ids[0])) == 1 and len(journal(con, ids[1])) == 6


def test_no_gesture_takes_over_and_energy_stays_far_below_natural_recovery():
    """Com qualquer hábito e necessidade, nenhuma ação passa de ~40%, e beber em 24 h não vale um guaraná (35)."""
    rng = random.Random(7)
    worst_share, worst_energy = 0.0, 0.0
    for _ in range(2000):
        habits = {"acts": {k: rng.uniform(0, 3) for k in ("agua", "forragear", "explorar", "social", "brincar")},
                  "traits": {k: rng.uniform(0, 1.5) for k in ("guloso", "curioso", "carinhoso", "sereno")}}
        state = {k: rng.uniform(0, 100) for k in ("food", "energy", "joy")}
        w = petintent._weights(habits, state)
        w.pop("folha")  # só nas pausas curtas
        total = sum(w.values())
        worst_share = max(worst_share, max(w.values()) / total)
        worst_energy = max(worst_energy, w["beber"] / total)
    assert worst_share < .4
    per_day = 24 * 36 / 3 * worst_energy * petintent.GAINS["beber"][0]["energy"]
    assert per_day < 35


def test_two_connections_cannot_pay_twice_and_fractions_stop_at_full(square, monkeypatch):
    con, path, users, ids = square
    since, now = set_offer(square, "beber", monkeypatch)
    row = con.execute("SELECT * FROM pets WHERE id=?", (ids[0],)).fetchone()
    state = pet._open(row, now)
    state["energy"] = 99.8
    with con:
        pet._save(con, row, state, now)
    gate = Barrier(2)

    def complete():
        c = sqlite3.connect(path, timeout=10)
        c.row_factory = sqlite3.Row
        try:
            gate.wait(timeout=5)
            return petintent.complete(c, users[0], since, now)
        finally:
            c.close()

    with ThreadPoolExecutor(2) as pool:
        calls = [pool.submit(complete) for _ in range(2)]
        results = [f.result() for f in calls]
    assert results.count(None) == 1
    payment = next(r for r in results if r is not None)
    assert "0,2 de energia" in payment["text"] and payment["changes"][0]["needs"] == {"energy": .2}
    assert len(journal(con, ids[0])) == 1


def test_autosave_reloads_if_another_connection_changed_the_pet(square, monkeypatch):
    con, path, users, ids = square
    since, now = set_offer(square, "beber", monkeypatch)
    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    try:
        stale = pet.active(con, users[0].id)
        assert petintent.complete(c, users[0], since, now)
        with con:
            assert pet._plaza_changed(con, stale)
        petdefense.view(con, users[0], now)
        pet.view(con, users[0].id, users[0], now)
        st = pet._open(pet.active(con, users[0].id), now)
        assert st["energy"] == pytest.approx(pet._open(stale, now)["energy"] + petintent.GAINS["beber"][0]["energy"])
        assert len(journal(con, ids[0])) == 1
    finally:
        c.close()


def test_server_roll_is_stable_and_short_intervals_only_offer_the_leaf(square):
    con, _, users, _ = square
    row = pet.active(con, users[0].id)
    st = pet._open(row, T0 + 2)
    fighters = petdefense.team(con, row, st, T0 + 2)

    def offer(i, seconds):
        return petintent._pick(con, users[0].id, T0 + i, fighters, seconds, T0 + 2)
    ordinary = [offer(i, 60) for i in range(24)]
    assert ordinary == [offer(i, 60) for i in range(24)]
    assert any(o is None for o in ordinary) and any(o is not None for o in ordinary)
    for i, action in enumerate(ordinary):
        if action:
            assert action["kind"] != "folha"
            assert offer(i, 5)["kind"] == "folha"
            assert offer(i, 1) is None



def test_first_view_in_the_interval_gives_time_for_the_gesture(square, monkeypatch):
    con, _, users, ids = square
    def choose(conn, user_id, since, fighters, left, now):
        return {"kind": "folha", "round": since, "actor": ids[0], "partner": None}
    monkeypatch.setattr(petintent, "_pick", choose)
    now = T0 + 92
    o = petdefense.view(con, users[0], now)["defense"]["intent_offer"]
    assert o is not None
    assert petintent.complete(con, users[0], o["round"], now) is None
    assert petintent.complete(con, users[0], o["round"], now + 1.25)
