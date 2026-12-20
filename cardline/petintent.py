"""As intenções entre levas da Praça. A oferta e o efeito pertencem à rodada da conta.

Sem limite por dia: a cena sai em ~1 de cada 3 rodadas (até metade com o Xereta no time, `petlean.MAP`), e o ganho de
cada uma é pequeno. Com a Praça aberta 24 h, a
energia fica em ~20% da recuperação natural (menos de um guaraná por dia), e a saciedade e a alegria só caem mais
devagar, sem parar de cair (pedido do dono, 04/12/2026; números do `bichinho-design`)."""
from __future__ import annotations

import random
import sqlite3
from datetime import datetime

from . import auth, pet, petdefense, petlean, petreunion

MARGIN = 2.0
SHORT = 12.0
# Cada dicionário é o ganho de um participante. Na oferta, primeiro quem dá, depois quem come.
GAINS = {
    "beber": ({"energy": .25},), "comer": ({"food": .15},), "examinar": ({"food": .05, "joy": .05},),
    "oferecer": ({"joy": .05}, {"food": .15}), "borboleta": ({"joy": .1},), "folha": ({"joy": .05},),
}
BARS = {"energy": "energia", "food": "saciedade", "joy": "alegria"}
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
        if _ready(state, now):
            states[row["id"]] = (row, state)
    return states


def _changes(state: dict, gains: dict) -> dict:
    # A barra pode estar quase cheia. Um centésimo é a menor mudança que o retorno anuncia.
    return {key: change for key, points in gains.items()
            if (change := min(points, int(max(0, 100 - state[key]) * 100) / 100)) > 0}


def _weights(habits: dict, state: dict) -> dict:
    """A mesma base para todas: o hábito e a necessidade somam até +50%, então nenhuma passa de ~40% das cenas."""
    acts, traits = habits["acts"], habits["traits"]
    hungry, tired, sad = (max(0, 100 - state[k]) / 100 for k in ("food", "energy", "joy"))
    act = lambda key, top: min(acts.get(key, 0), top) / top  # noqa: E731
    trait = lambda key: min(traits.get(key, 0), 1)  # noqa: E731
    return {"beber": 1 + .5 * act("agua", 2.1) + .5 * tired,
            "comer": 1 + .25 * act("forragear", 1.8) + .25 * trait("guloso") + .5 * hungry,
            "examinar": 1 + .25 * act("explorar", 1.2) + .25 * trait("curioso") + .5 * max(sad, hungry)
                        + .5 * ("xereta" in petlean.sources(state)),  # o Xereta mete o focinho em tudo
            "oferecer": 1 + .5 * trait("carinhoso") + .5 * act("social", 2.1),
            "borboleta": 1 + .25 * act("brincar", 2.3) + .25 * trait("curioso") + .5 * sad,
            "folha": 1 + .5 * trait("sereno") + .5 * trait("curioso")}


CHANCE = 1 / 3  # a cena sai em ~1 de cada 3 rodadas
CHANCE_MAX = .5  # com o Xereta no time (`petlean.MAP`), até metade das rodadas


def _pick(con, user_id, since, fighters, left, now):
    rng = random.Random(f"praca-intencao:{user_id}:{since}")
    roll = rng.random()
    if roll >= CHANCE_MAX or left < MIN_ACTION["folha"]:
        return None
    states = _team_states(con, fighters, now)
    # o jeito (20/12/2026, o dono: "ele interage mais com o mapa"): o Xereta no time faz a cena sair mais vezes
    if roll >= min(CHANCE_MAX, CHANCE * max([petlean.roams(st) for _, st in states.values()] or [1.0])):
        return None
    choices, weights = [], []
    for actor, (row, state) in states.items():
        for kind, weight in _weights(pet.habits(row, state, now), state).items():
            # A cena sai mesmo com a barra cheia (o ganho fica no que couber): senão beber sobraria sozinho.
            if (left < SHORT) != (kind == "folha"):
                continue
            partner = None
            if kind == "oferecer":
                others = [i for i, _ in states.items() if i != actor]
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
        caption = CAPTIONS[kind].format(a=states[ids[0]][0]["name"], b=states[ids[-1]][0]["name"])
        text, short = caption, []
        for change in changes:
            if not change["needs"]:
                continue
            gains = [f"{v:g} de {BARS[k]}".replace(".", ",") for k, v in change["needs"].items()]
            name = states[change['pet']][0]['name']
            text += f" {name} recuperou {' e '.join(gains)}."
            short.append(("" if len(changes) == 1 else f"{name} ") + ", ".join(f"+{g}" for g in gains))
        ref = f"praca:{user.id}:{round_start}"
        if con.execute("SELECT 1 FROM pet_events WHERE pet_id=? AND kind='intencao' AND ref=?", (ids[0], ref)).fetchone():
            return None
        for change in changes:
            item, st = states[change["pet"]]
            for key, points in change["needs"].items():
                st[key] = min(100, st[key] + points)
            pet._save(con, item, st, now)
            # Uma entrada por ação e por participante, mesmo sem ganho (pedido do dono, 04/12/2026).
            con.execute("INSERT INTO pet_events(pet_id,user_id,at,kind,ref,text,via) VALUES(?,?,?,'intencao',?,?,?)",
                        (item["id"], item["user_id"], datetime.fromtimestamp(now).astimezone().isoformat(), ref, text,
                         "api" if auth.api_action_by(item["user_id"]) else None))
        saved["paid"] = True
        petdefense.store(con, d, now)
    # `say`: a fala da cena, com o ganho discreto; o diário guarda o texto inteiro.
    return {"text": text, "say": caption + (f" ({'; '.join(short)})" if short else ""), "changes": changes}
