"""As intenções entre levas da Praça. A oferta e o efeito pertencem à rodada da conta."""
from __future__ import annotations

import random
import sqlite3
from datetime import datetime

from . import auth, pet, petdefense, petreunion

LIMIT = 3
WINDOW = 24 * pet.HOUR
MARGIN = 2.0
SHORT = 12.0
# Cada dicionário é o ganho de um participante. Na oferta, primeiro quem dá, depois quem come.
GAINS = {
    "beber": ({"energy": 2},), "comer": ({"food": 2},), "examinar": ({"food": 1, "joy": 1},),
    "oferecer": ({"joy": 1}, {"food": 2}), "borboleta": ({"joy": 2},), "folha": ({"joy": 1},),
}
MIN_ACTION = {"beber": 1.0, "comer": 1.0, "examinar": 1.5, "oferecer": 2.0, "borboleta": 1.0, "folha": 1.25}
CAPTIONS = {
    "beber": "{a} bebeu água no chafariz da Praça.",
    "comer": "{a} colheu e comeu uma laranja na Praça.",
    "examinar": "{a} examinou uma laranja antes de provar a fruta.",
    "oferecer": "{a} ofereceu uma laranja a {b}, que comeu a fruta.",
    "borboleta": "{a} acompanhou o voo de uma borboleta entre os canteiros.",
    "folha": "{a} observou uma folha passar pelo posto.",
}


def _starts(since: float, replay: dict) -> float:
    """Inclui a queda do último monstrinho exatamente como a cena. Um replay de chefe não abre a pausa."""
    tracks = replay.get("tracks") or []
    if not tracks or replay.get("free") or any(m.get("event") for m in tracks):  # a Reunião solta (os caminhos em listas) também é de chefe
        return float("inf")
    end = replay["time"] + .5
    for track in tracks:
        fade = (1.2 if track.get("boss") else .6) if track.get("fate") == "caiu" else 0
        if track.get("end") is not None:
            end = max(end, track["end"] + fade)
    return since + end


def _ready(state: dict, now: float) -> bool:
    return state["place"] == "praca" and not state["dead"] and not state.get("trip") and not pet.asleep(state, now)


def _team_states(con: sqlite3.Connection, fighters: list[dict], now: float) -> dict:
    states = {}
    for f in fighters:
        if not f["awake"]:
            continue
        row = con.execute(f"SELECT * FROM pets WHERE id=? AND {pet.LIVE}", (f["pet"],)).fetchone()
        if row is None:
            continue
        state = pet._open(row, now)
        if _ready(state, now) and _has_room(con, row["id"], now):
            states[row["id"]] = (row, state)
    return states


def _has_room(con: sqlite3.Connection, pet_id: int, now: float) -> bool:
    # As três entradas mais recentes do próprio diário incluem as de quando ele visitou outra conta.
    rows = con.execute("SELECT at FROM pet_events WHERE pet_id=? AND kind='intencao' ORDER BY id DESC LIMIT ?",
                       (pet_id, LIMIT))
    return sum(datetime.fromisoformat(r[0]).timestamp() > now - WINDOW for r in rows) < LIMIT


def _changes(state: dict, gains: dict) -> dict:
    # A barra pode estar quase cheia. Um centésimo é a menor mudança que o retorno anuncia.
    return {key: change for key, points in gains.items()
            if (change := min(points, int(max(0, 100 - state[key]) * 100) / 100)) > 0}


def _weights(habits: dict, state: dict) -> dict:
    acts, traits = habits["acts"], habits["traits"]
    hungry, tired, sad = (max(0, 100 - state[k]) / 100 for k in ("food", "energy", "joy"))
    return {"beber": (.4 + acts.get("agua", 0)) * (.25 + tired),
            "comer": (.2 + acts.get("forragear", 0) + traits.get("guloso", 0)) * (.25 + hungry),
            "examinar": (.2 + acts.get("explorar", 0) + .5 * traits.get("curioso", 0)) * (.25 + max(sad, hungry)),
            "oferecer": .12 + traits.get("carinhoso", 0) + .4 * acts.get("social", 0),
            "borboleta": (.15 + acts.get("brincar", 0) + .6 * traits.get("curioso", 0)) * (.25 + sad),
            "folha": .3 + traits.get("sereno", 0) + traits.get("curioso", 0)}


def _pick(con, user_id, since, fighters, left, now):
    rng = random.Random(f"praca-intencao:{user_id}:{since}")
    if rng.random() >= 1 / 3 or left < MIN_ACTION["folha"]:
        return None
    states = _team_states(con, fighters, now)
    choices, weights = [], []
    for actor, (row, state) in states.items():
        for kind, weight in _weights(pet.habits(row, state, now), state).items():
            if (left < SHORT) != (kind == "folha") or not _changes(state, GAINS[kind][0]):
                continue
            partner = None
            if kind == "oferecer":
                others = [i for i, (_, s) in states.items() if i != actor and _changes(s, GAINS[kind][1])]
                if not others:
                    continue
                partner = rng.choice(others)
            choices.append({"round": since, "kind": kind, "actor": actor, "partner": partner})
            weights.append(weight)
    return rng.choices(choices, weights=weights)[0] if choices else None


def offer(con, user_id, d, fighters, replay, blocked, now):
    """Guarda inclusive o sorteio vazio. Um segundo GET só lê a marca da mesma rodada."""
    if d["place"] != "praca" or d["since"] is None:
        return None
    since = d["since"]
    saved = d["state"].get("intent") or {}
    if saved.get("round") != since or (blocked and saved.get("offer") and not saved.get("paid")):
        with con:
            con.execute("BEGIN IMMEDIATE")
            live = petdefense.load(con, user_id, "praca")
            if live["since"] != since:
                return None
            saved = live["state"].get("intent") or {}
            if saved.get("round") == since and blocked and saved.get("offer") and not saved.get("paid"):
                saved["offer"] = None
                petdefense.store(con, live, now)
            if saved.get("round") != since:
                start = max(now, _starts(since, replay))
                left = since + petdefense.LEVEL_TIME - MARGIN - start
                pick = None if blocked else _pick(con, user_id, since, fighters, left, now)
                saved = {"round": since, "offer": pick, "starts": start if pick else None}
                live["state"]["intent"] = saved
                petdefense.store(con, live, now)
    return None if blocked or saved.get("paid") else saved.get("offer")


def complete(con: sqlite3.Connection, user: auth.User, round_start: float, now: float) -> dict | None:
    """Paga uma vez a intenção oferecida. Os valores, o time e o relógio são os do servidor."""
    with con:
        con.execute("BEGIN IMMEDIATE")
        d = petdefense.load(con, user.id, "praca")
        saved = d["state"].get("intent") or {}
        action = saved.get("offer")
        if not action or saved.get("paid") or d["since"] != round_start or saved["round"] != round_start:
            return None
        kind = action["kind"]
        if not saved["starts"] + MIN_ACTION[kind] <= now <= round_start + petdefense.LEVEL_TIME - MARGIN:
            return None
        row = pet.active(con, user.id)
        state = pet._open(row, now) if row is not None else None
        if not state or not _ready(state, now):
            return None
        fighters = petdefense.team(con, row, state, now)
        if (petdefense.trophy(con, fighters, now) or petdefense.event_for(con, "praca", now)
                or petreunion.live(con, "praca", now)):
            saved["offer"] = None
            petdefense.store(con, d, now)
            return None
        replay = petdefense.simulate("praca", d["level"], fighters, record=True)
        if now < _starts(round_start, replay) + MIN_ACTION[kind]:
            return None
        states = _team_states(con, fighters, now)
        ids = [action["actor"]] if action["partner"] is None else [action["actor"], action["partner"]]
        if any(i not in states for i in ids):
            return None
        changes = [{"pet": i, "needs": _changes(states[i][1], gains)} for i, gains in zip(ids, GAINS[kind], strict=True)]
        if not all(c["needs"] for c in changes):
            return None
        text = CAPTIONS[kind].format(a=states[ids[0]][0]["name"], b=states[ids[-1]][0]["name"])
        bars = {"energy": "energia", "food": "saciedade", "joy": "alegria"}
        for change in changes:
            gains = " e ".join(f"{v:g} de {bars[k]}".replace(".", ",") for k, v in change["needs"].items())
            text += f" {states[change['pet']][0]['name']} recuperou {gains}."
        ref = f"praca:{user.id}:{round_start}"
        if con.execute("SELECT 1 FROM pet_events WHERE pet_id=? AND kind='intencao' AND ref=?", (ids[0], ref)).fetchone():
            return None
        for change in changes:
            item, st = states[change["pet"]]
            for key, points in change["needs"].items():
                st[key] = min(100, st[key] + points)
            pet._save(con, item, st, now)
            # O instante exato serve também ao limite das próximas 24 h.
            con.execute("INSERT INTO pet_events(pet_id,user_id,at,kind,ref,text,via) VALUES(?,?,?,'intencao',?,?,?)",
                        (item["id"], item["user_id"], datetime.fromtimestamp(now).astimezone().isoformat(), ref, text,
                         "api" if auth.api_action_by(item["user_id"]) else None))
        saved["paid"] = True
        petdefense.store(con, d, now)
    return {"text": text, "changes": changes}
