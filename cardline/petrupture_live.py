"""As cinco salas da Ruptura fecham pelo mesmo relógio, em ordem de término."""

from __future__ import annotations

import json
import math
from functools import lru_cache

from . import pet, petdefense, petfighter, petgear, petlive, petreunion, petrupture

WAVE = "ruptura"
BOSS = "ruptura_chefe"
KINDS = (WAVE, BOSS)
HOLD_LIMIT = 3
EPS = 1e-6


def fighter(con, F, row, state, now):
    if F["kind"] == BOSS:
        return petlive._member(con, F | {"kind": "chefao"}, row, state, now)
    state, items = petfighter.leveled(state, petgear.worn(con, row["id"]))
    return petdefense.fighter(row, state, items, now, False, F["place"])


def eligible(state, place, at):
    return not state.get("called") and petlive._in_waves(state, place, at)


def _fighters(con, F, at):
    place = F["place"]
    rows = con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} AND place = ? ORDER BY id", (place,)).fetchall()
    return [fighter(con, F, row, state, at) for row in rows if eligible(state := pet._open(row, at), place, at)]


def _spec(event, front, state, *, boss=False):
    place = front["place"]
    key = f"ruptura:{event['id']}:{place}"
    end = event["finished_at"] if event["finished_at"] is not None else event["ends_at"]
    if boss:
        return {"key": key + ":chefe", "kind": BOSS, "place": place, "start": state["boss"]["start"], "end": end,
                "event_id": event["id"], "state": state, "front": front,
                "boss": {"start": state["boss"]["start"], "power": 1}}
    if place in state["cleared"]:
        end = min(end, state["cleared"][place])
    if state["boss"] and state["boss"]["place"] == place:
        end = min(end, state["boss"]["start"])
    return {"key": key, "kind": WAVE, "place": place, "start": event["starts_at"] + front["offset"], "end": end,
            "event_id": event["id"], "state": state, "front": front}


def at(con, place, ts):
    events = con.execute("SELECT * FROM pet_ruptures WHERE starts_at <= ? AND ends_at > ?"
                         " AND (finished_at IS NULL OR finished_at > ?) ORDER BY starts_at DESC", (ts, ts, ts))
    for event in events:
        state = petrupture.load(event)
        front = next((front for front in state["fronts"] if front["place"] == place), None)
        if front is None:
            continue
        boss = state["boss"]
        F = _spec(event, front, state, boss=bool(boss and boss["place"] == place and ts >= boss["start"]))
        if F["start"] <= ts < F["end"]:
            return F
    return None


def overlap(con, place, t0, t1):
    """Pausa também a rodada normal que cruza uma borda da Ruptura."""
    return bool(con.execute(
        """SELECT 1 FROM pet_ruptures r, json_each(r.state, '$.fronts') f
           WHERE r.starts_at < ? AND r.ends_at > ?
             AND json_extract(f.value, '$.place') = ?
             AND r.starts_at + json_extract(f.value, '$.offset') < ?
             AND COALESCE(json_extract(r.state, '$.cleared.' || ?), r.finished_at, r.ends_at) > ? LIMIT 1""",
        (t1, t0, place, t1, place, t0)).fetchone())


def _pressure(state, front):
    return petrupture.global_pressure(state) + petrupture.PULSE * (front["source"] in state["cleared"])


def room(con, F, t0, extra=None):
    state, front = F["state"], F["front"]
    if F["kind"] == WAVE:
        pressure = _pressure(state, front)
        held = bool(state["waves"][F["place"]] == petrupture.WAVES - 1 and state["holds"].get(F["place"]))
        members = [] if held else _fighters(con, F, t0)
        if not held and extra and not any(m["pet"] == extra["pet"] for m in members):
            members.append(extra)
        last = bool(state.get("pace")) and petrupture.final_front(state, F["place"])
        return {"fighters": members, "level": front["level"], "users": {}, "sig": F["key"], "held": held,
                "waiting": bool(state.get("pace")) and not members and not held,
                "corruption": petrupture.front_health(state, F["place"], pressure),
                "reinforcements": petrupture.wave_reinforcements(state, F["place"]),
                "reaction": front["reaction"] if last or pressure >= front["threshold"] else None}
    boss = state["boss"]
    spec = petdefense.BOSSES[F["place"]]
    bro = {"k": 0, "place": F["place"], "key": spec["key"], "element": spec.get("element"),
           "role": petreunion.ROLE_OF[F["place"]], "hp": 1.0, "hp_max": 1.0, "alive": True}
    phase = min(3, 1 + int(3 * (1 - boss["hp"] / boss["hp_max"])))
    event = petreunion.solo_event(F["place"], {"keys": []}, phase, True) | {"rupture": True}
    members = _fighters(con, F, t0)
    return {"pets": members, "bros": [bro], "event": event, "crowd": len(members),
            "life": boss["hp"], "hp_max": boss["hp_max"]}


def current(con, F):
    return con.execute("SELECT * FROM pet_live WHERE fight = ? AND closed IS NULL ORDER BY idx DESC LIMIT 1",
                       (F["key"],)).fetchone()


def wake(con, F, row, now, fighter=None):
    """Quem chega a uma frente vazia começa a leva inteira, na hora da chegada."""
    fresh = room(con, F, now, extra=fighter)
    if not fresh["fighters"] and not fresh["held"]:
        return False
    changed = con.execute("UPDATE pet_live SET t0 = ?, room = ?, inputs = '[]' WHERE fight = ? AND idx = ?"
                          " AND closed IS NULL AND json_extract(room, '$.waiting')",
                          (now, json.dumps(fresh), F["key"], row["idx"])).rowcount
    if changed:
        petlive.bump(F["place"])
        petlive.bump(WAVE)
    return bool(changed)


@lru_cache(maxsize=48)
def _wave_result(place, key, row):
    return petlive._run({"place": place, "key": key, "kind": WAVE}, row)


def _open_wave(con, F, idx, at_):
    con.execute("INSERT OR IGNORE INTO pet_live(fight, idx, place, t0, length, room) VALUES (?, ?, ?, ?, ?, ?)",
                (F["key"], idx, F["place"], at_, petlive.L, json.dumps(room(con, F, at_))))


def _player(state, user):
    return state["players"].setdefault(str(user), {"valid": 0, "wins": 0, "boss": 0, "damage": 0.0,
                                                   "healing": 0.0, "protection": 0.0, "places": {}})


def _notify_pressure(con, event, state, at_):
    opened = con.execute("SELECT * FROM pet_live WHERE fight LIKE ? AND closed IS NULL AND t0 < ? AND t0 + length > ?"
                         " AND COALESCE(json_extract(room, '$.waiting'), 0) = 0",
                         (f"ruptura:{event['id']}:%", at_, at_)).fetchall()
    for row in opened:
        front = next(f for f in state["fronts"] if f["place"] == row["place"])
        pressure = _pressure(state, front)
        change = [round(at_ - row["t0"], 6), "corrupcao", petrupture.front_health(state, row["place"], pressure)]
        con.execute("UPDATE pet_live SET inputs = json_insert(inputs, '$[#]', json(?)) WHERE fight = ? AND idx = ?",
                    (json.dumps(change), row["fight"], row["idx"]))
        petlive.bump(row["place"])


def _close_waves(con, event, F, state, row, when):
    a = petlive._args(F, row)
    res = _wave_result(F["place"], F["key"], row) if state.get("pace") else petlive._run(F, row)
    place = F["place"]
    original = len(json.loads(row["room"])["fighters"])
    survivors = set(range(original)) - petlive.left_at(a).keys()
    full = [i for i in survivors if i < len(a["fighters"])]
    stats = res.get("post_stats") or []
    passed = bool(full and res.get("passed"))
    for i in full:
        if i >= len(stats):
            continue
        st = stats[i]
        damage = st.get("efetivo", 0)
        healing = st.get("cura", 0) + st.get("cura_aliados", 0)
        protection = st.get("protecao", 0)
        if not (damage or healing or protection or st.get("apoio") or st.get("escudo_quebrado")):
            continue
        member = a["fighters"][i]
        p = _player(state, member["user"])
        p.update(name=member.get("name"), element=member.get("element"), pet_id=member["pet"])
        p["valid"] += 1
        p["wins"] += passed
        p["damage"] += damage
        p["healing"] += healing
        p["protection"] += protection
        p["places"][place] = p["places"].get(place, 0) + 1
    state["next"][place] = row["idx"] + 1
    if state.get("pace"):
        state["pace"][place] = when + (0 if a.get("held") else petrupture.BREATH)
    if a.get("held"):
        state["holds"][place] -= 1
    if not passed:
        return {"passed": False, "held": bool(a.get("held"))}
    state["waves"][place] += 1
    finished = state["waves"][place] == petrupture.WAVES
    purified = finished and len(state["cleared"]) < len(state["fronts"]) - 1
    if purified:
        state["cleared"][place] = when
    elif finished:
        hp = petrupture.BOSS_HP[place]
        state["boss"] = {"place": place, "start": when, "hp": hp, "hp_max": hp}
    state["marks"].append([when, place, purified])
    return {"passed": True, "purified": purified}


def _close_boss(con, event, F, state, row, when):
    a, res = petlive._args(F, row), petlive._run(F, row)
    boss = state["boss"]
    points = petlive.free_points(a, res, row["length"])
    old = boss["hp"]
    boss["hp"] = max(0.0, old - sum(points.values()))
    # O apoio de antes da fronteira do terço conta junto com o da rodada que a atravessou.
    contributors = set(state.get("boss_members", ()))
    for fighter_, result in zip(a["pets"], res["pets"], strict=True):
        damage = sum(result["dealt"]) * res["net"][0]
        healing = result.get("healed", 0) + result.get("ally_healing", 0)
        protection = result.get("protection", 0)
        if damage > 0 or healing > 0 or protection > 0 or result.get("support", 0) > 0:
            user = fighter_["user"]
            p = _player(state, user)
            p.update(name=fighter_.get("name"), element=fighter_.get("element"), pet_id=fighter_["pet"])
            p["damage"] += damage
            p["healing"] += healing
            p["protection"] += protection
            contributors.add(user)
    old_thirds = math.floor(3 * (1 - old / boss["hp_max"]) + EPS)
    new_thirds = math.floor(3 * (1 - boss["hp"] / boss["hp_max"]) + EPS)
    if earned := new_thirds - old_thirds:
        for user in contributors:
            _player(state, user)["boss"] += earned
        contributors = set()
    state["boss_members"] = sorted(contributors)
    state["boss_next"] = row["idx"] + 1
    petlive.bump(WAVE)
    if boss["hp"] == 0:
        state["cleared"][F["place"]] = when
        petrupture.complete(con, event, state, when, True)
    return {"hp": boss["hp"], "ended": when}


def _edge(con, event, state, now):
    candidates = []
    for front in state["fronts"]:
        place = front["place"]
        if place in state["cleared"]:
            continue
        if boss := state["boss"]:
            if boss["place"] != place:
                continue
            idx = state.get("boss_next", 0)
            F = _spec(event, front, state, boss=True)
        else:
            if state["waves"][place] >= petrupture.WAVES:
                continue
            idx = state["next"][place]
            F = _spec(event, front, state)
        fast = F["kind"] == WAVE and bool(state.get("pace"))
        t0 = state["pace"][place] if fast else F["start"] + idx * petlive.L
        if t0 >= F["end"] or (not fast and F["kind"] == WAVE and t0 + petlive.L > F["end"] + EPS):
            continue
        row = petlive._get(con, F, idx)
        edge, action = t0, "open"
        if row:
            edge, action = row["t0"] + row["length"], "close"
            if fast:
                saved = json.loads(row["room"])
                if saved.get("waiting"):
                    if now >= F["end"] or not _fighters(con, F, now):
                        continue
                    edge, action = now, "wake"
                elif not saved.get("held"):
                    elapsed = _wave_result(place, F["key"], row).get("time", row["length"])
                    edge = row["t0"] + max(petlive.STEP, min(row["length"], elapsed))
                if edge > F["end"] + EPS:
                    continue
            elif F["kind"] == BOSS and (fall := petlive._fall(F, row)) is not None:
                edge = min(edge, fall)
        candidates.append((edge, 0 if action == "close" else 1, place, F, idx, row, action))
    return min(candidates, default=None, key=lambda e: e[:3])


def advance(con, now):
    """Abre as salas e fecha em ordem de hora, com uma única transação para a corrupção."""
    event = petrupture.pending(con, now)
    if event is None:
        return
    state = petrupture.load(event)
    next_edge = _edge(con, event, state, now)
    if now < event["ends_at"] and (next_edge is None or next_edge[0] > now):
        return
    # A agenda, o SSE e uma viagem podem chegar à mesma hora. Só o escritor fecha a leva.
    if not con.execute("UPDATE pet_ruptures SET state = state WHERE id = ? AND finished_at IS NULL", (event["id"],)).rowcount:
        return
    event = con.execute("SELECT * FROM pet_ruptures WHERE id = ?", (event["id"],)).fetchone()
    state = petrupture.load(event)
    while (edge := _edge(con, event, state, now)) and edge[0] <= now:
        when, _, place, F, idx, row, action = edge
        if action == "wake":
            wake(con, F, row, when)
            continue
        if action == "open":
            if F["kind"] == WAVE and state.get("pace"):
                _open_wave(con, F, idx, when)
            else:
                petlive._open(con, F, idx, when)
            if idx == 0:
                petlive.bump(WAVE)
            petlive.bump(place)
            continue
        if F["kind"] == WAVE:
            result = _close_waves(con, event, F, state, row, when)
        else:
            result = _close_boss(con, event, F, state, row, when)
        con.execute("UPDATE pet_live SET closed = ?, result = ? WHERE fight = ? AND idx = ?",
                    (when, json.dumps(result), F["key"], idx))
        petlive.bump(place)
        if F["kind"] == WAVE and result["passed"]:
            _notify_pressure(con, event, state, when)
            petlive.bump(WAVE)
        if state["boss"] and state["boss"]["hp"] == 0:
            for front in state["fronts"]:
                petlive.bump(front["place"])
            return
    if now >= event["ends_at"]:
        petrupture.complete(con, event, state, event["ends_at"], False)
        if state.get("pace"):
            con.execute("UPDATE pet_live SET closed = ? WHERE fight LIKE ? AND closed IS NULL",
                        (event["ends_at"], f"ruptura:{event['id']}:%"))
        petlive.bump(WAVE)
        for front in state["fronts"]:
            petlive.bump(front["place"])
    else:
        con.execute("UPDATE pet_ruptures SET state = ? WHERE id = ?", (json.dumps(state), event["id"]))


def hold(con, user_id, place, now):
    if not con.in_transaction:
        con.execute("BEGIN IMMEDIATE")
    advance(con, now)
    F = at(con, place, now)
    if not F or F["kind"] != WAVE:
        raise ValueError("Vá a uma frente da Grande Ruptura que esteja em defesa.")
    state = F["state"]
    if state["waves"][place] < petrupture.WAVES - 2:
        raise ValueError("Espere a frente vencer pelo menos 13 levas.")
    row = petlive.ensure(con, F, now)
    if state["waves"][place] == petrupture.WAVES - 1 and row and not any(json.loads(row["room"]).get(k) for k in ("held", "waiting")):
        raise ValueError("A última leva já começou.")
    present = {m["user"] for m in _fighters(con, F, now)}
    if user_id not in present:
        raise ValueError("Deixe o seu bichinho acordado nesta frente para poder segurar a leva.")
    history = state.setdefault("holds_used", {})
    used = history.get(place, 0)
    if used >= HOLD_LIMIT:
        raise ValueError("Esta frente já marcou os três ciclos de espera permitidos.")
    votes = state.setdefault("hold_votes", {})
    current = (set(votes.get(place, ())) & present) | {user_id}
    needed = len(present) // 2 + 1
    text = f"Voto registrado. {len(current)} de {needed} votos para segurar."
    if len(current) >= needed:
        state["holds"][place] = state["holds"].get(place, 0) + 1
        history[place] = used + 1
        current.clear()
        text = "A última leva desta frente vai esperar mais um ciclo."
    votes[place] = sorted(current)
    con.execute("UPDATE pet_ruptures SET state = ? WHERE id = ?", (json.dumps(state), F["event_id"]))
    petlive.bump(place)
    return text
