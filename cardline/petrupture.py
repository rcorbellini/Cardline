"""A agenda, o placar e o baú da Grande Ruptura. As rodadas avançam em petlive."""

from __future__ import annotations

import json
import math
import random
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from itertools import combinations

LABEL = "A Grande Ruptura"
KIND = "ruptura"
CHEST_PLACE = "praca"
LINK = "#/inicio/bichinho?aba=eventos"
TZ = timezone(timedelta(hours=-3))
STAY = 40 * 60
TEASE = 48 * 3600
WARN = 3600
WAVES = 15
ROUND = 100
PULSE = 20
PURIFY_PRESSURE = 8
FINAL_HEALTH = 2.4
BREATH = 3
PRESENCE = 3
EFFECT_TIME = 24 * 3600
BASE_HP = 1.15
PER_POINT = .005
REACTIONS = {
    "praia": (66, "horda", "Horda"),
    "bosque": (71, "regeneracao", "Regeneração"),
    "pedreira": (75, "escudos", "Escudos de quatro acertos"),
    "vulcao": (80, "rapidos", "Inimigos rápidos"),
    "pico": (84, "protegidos", "Inimigos protegidos"),
    "gruta": (78, "esquiva", "Esquiva"),
    "praca": (75, "longa", "Reforços tardios"),
}
REACTION_LABELS = {key: label for _, key, label in REACTIONS.values()}
BOSS_HP = {"praca": 17.5, "bosque": 24.2, "pico": 35.8, "gruta": 23.6, "vulcao": 31.6, "praia": 16.1, "pedreira": 25.2}
THRESHOLDS = (75, 78, 81, 84, 87)
REACTION_OFFSET = 20


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def load(event: sqlite3.Row) -> dict:
    return json.loads(event["state"])


def health_scale(corruption: int) -> float:
    return BASE_HP * (1 + PER_POINT * corruption)


def global_pressure(state: dict, through: float = math.inf) -> int:
    extra = PURIFY_PRESSURE if state.get("pace") else 0
    return sum(1 + extra * purified for at, _, purified in state["marks"] if at <= through)


def final_front(state: dict, place: str) -> bool:
    return len(state["cleared"]) == len(state["fronts"]) - 1 and place not in state["cleared"]


def front_health(state: dict, place: str, pressure: int) -> float:
    return health_scale(pressure) * (FINAL_HEALTH if state.get("pace") and final_front(state, place) else 1)


def wave_reinforcements(state: dict, place: str) -> float:
    if not state.get("pace"):
        return 0.0
    return .5 if final_front(state, place) else .1 * min(3, len(state["cleared"]))


def reinforce_roster(queue: list[dict], fraction: float) -> list[dict]:
    """Espalha os reforços pela fila e concentra as chegadas na última frente."""
    if fraction >= .5:
        queue = [m | {"t": round(m["t"] * .85, 2)} for m in queue]
    ordinary = [m for m in queue if not m.get("boss")]
    count = round(len(ordinary) * fraction)
    extras = [ordinary[i * len(ordinary) // count] for i in range(count)]
    return sorted(queue + [m | {"t": round(m["t"] + .12, 2)} for m in extras], key=lambda m: m["t"])


def corrupt_roster(queue: list[dict], reaction: str) -> list[dict]:
    """Muda a próxima leva quando a fenda local já chegou ao limiar."""
    if reaction == "horda":
        extra = [m | {"t": m["t"] + .2} for m in queue[::2] if not m.get("boss")]
        wave = sorted(queue + extra, key=lambda m: m["t"])
        extra = [m | {"t": m["t"] + .4} for m in wave[::2] if not m.get("boss")]
        return sorted(wave + extra, key=lambda m: m["t"])
    if reaction == "longa":
        extra = [m | {"t": min(85, m["t"] + 8)} for m in queue[::3] if not m.get("boss")]
        wave = sorted(queue + extra, key=lambda m: m["t"])
        extra = [m | {"t": min(85, m["t"] + 10)} for m in wave[1::3] if not m.get("boss")]
        return sorted(wave + extra, key=lambda m: m["t"])
    for i, m in enumerate(queue):
        if m.get("boss"):
            continue
        if reaction == "escudos":
            m["shield"] = max(m.get("shield", 0), 4)
        elif reaction == "regeneracao":
            m.update(regen=m["regen"] + .08, regen_break=True)
        elif reaction == "rapidos" and not m["fly"]:
            m.update(speed=m["speed"] * 2.34, rush=True)
        elif reaction == "protegidos" and i % 2 == 1:
            m["immune"] = m["element"]
        elif reaction == "esquiva":
            m["dodge"] = min(.5, m["dodge"] + .30)
    return queue


def _weekly(now: float) -> float:
    """O começo da primeira quarta às 20 h que ainda não acabou."""
    local = datetime.fromtimestamp(now, TZ)
    day = local.date() - timedelta(days=(local.weekday() - 2) % 7)
    start = datetime(day.year, day.month, day.day, 20, tzinfo=TZ).timestamp()
    return start if now < start + STAY else start + 7 * 86400


@contextmanager
def _write(con: sqlite3.Connection):
    """As verificações de horário e a reserva usam a mesma transação."""
    if con.in_transaction:
        yield
    else:
        with con:
            con.execute("BEGIN IMMEDIATE")
            yield


def _by_start(con: sqlite3.Connection, start: float) -> sqlite3.Row | None:
    return con.execute("SELECT * FROM pet_ruptures WHERE starts_at = ?", (start,)).fetchone()


def _by_session(con: sqlite3.Connection, session_id: int) -> sqlite3.Row | None:
    return con.execute("SELECT * FROM pet_ruptures WHERE session_id = ?", (session_id,)).fetchone()


def reserved(con: sqlite3.Connection, t0: float, t1: float, place: str | None = None,
             exclude_session: int | None = None) -> bool:
    """Se o período bate com uma Ruptura. No covil, só importam as cinco regiões."""
    rows = con.execute(
        "SELECT * FROM pet_ruptures WHERE starts_at < ? AND COALESCE(finished_at, ends_at) > ?"
        " AND (? IS NULL OR session_id IS NULL OR session_id != ?)", (t1, t0, exclude_session, exclude_session),
    ).fetchall()
    if any(place is None or any(f["place"] == place for f in load(e)["fronts"]) for e in rows):
        return True
    weekly = _weekly(t0)
    return weekly < t1 and _by_start(con, weekly) is None and (place is None or place in REACTIONS)


def _calendar_conflict(con: sqlite3.Connection, start: float, end: float) -> str | None:
    from . import petdefense, pethora, petnoite, petreunion

    if pethora.hours(start, end):
        return "A Hora dos Chefes cruza esse horário. Escolha outra hora."
    if con.execute("SELECT 1 FROM pet_sessions WHERE cancelled = 0 AND t0 < ? AND t1 > ? LIMIT 1",
                   (end, start)).fetchone():
        return "Já tem outra sessão nesse horário. Escolha outra hora."
    if petnoite.nights(start, end) or petreunion.next_start(start, full=True) < end:
        return "A Noite da Arena ou a Reunião dos Filhos cruza esse horário. Escolha outra hora."
    for slot in range(int(start // petdefense.BOSS_EVERY), int(end // petdefense.BOSS_EVERY) + 1):
        t0 = slot * petdefense.BOSS_EVERY + petdefense.BOSS_DELAY
        if t0 < end and t0 + petdefense.BOSS_STAY > start:
            boss = petdefense.boss_at(max(start, t0))
            if boss and not petdefense.fallen(con, boss):
                return "Tem chefão de evento nesse horário. Escolha uma janela entre dois chefões."
    return None


def upcoming(con: sqlite3.Connection, now: float) -> dict | None:
    """A data semanal antes da prévia, sem reservar a edição nem sortear os mapas."""
    start = _weekly(now)
    if start <= now:
        start = _weekly(start + STAY)
    if start - now <= TEASE or _calendar_conflict(con, start, start + STAY):
        return None
    return {"starts_at": _iso(start), "ends_at": _iso(start + STAY), "preview_at": _iso(start - TEASE)}


def _neighbors(con: sqlite3.Connection, start: float) -> set[frozenset[str]]:
    out = set()
    for op, ordering in (("<", "DESC"), (">", "ASC")):
        # Os operadores vêm das duas alternativas fixas acima.
        row = con.execute(f"SELECT state FROM pet_ruptures WHERE starts_at {op} ? ORDER BY starts_at {ordering} LIMIT 1",
                          (start,)).fetchone()
        if row:
            out.add(frozenset(f["place"] for f in load(row)["fronts"]))
    return out


def _draw(con: sqlite3.Connection, start: float, end: float, seed: int) -> list[dict]:
    from . import pet, petdefense

    blocked = {r[0] for r in con.execute(
        "SELECT DISTINCT place FROM pet_bosses WHERE t0 < ? AND t1 > ? AND (done IS NULL OR done > ?)",
        (end, start, start),
    )}
    pool = [p for p in REACTIONS if p not in blocked]
    forbidden = _neighbors(con, start)
    choices = [list(c) for c in combinations(pool, 5) if frozenset(c) not in forbidden]
    if not choices:
        return []
    rng = random.Random(seed)
    places = rng.choice(choices)
    rng.shuffle(places)
    ring = rng.sample(places, len(places))
    sources = dict(zip(ring, ring[-1:] + ring[:-1], strict=True))
    limits = rng.sample(THRESHOLDS, 5)
    neutral = random.Random(f"ruptura-rara:{seed}").choice(sorted(pet.RARE_OF.values()))
    return [{"place": p, "level": REACTIONS[p][0], "offset": 20 * i, "source": sources[p],
             "reaction": REACTIONS[p][1], "threshold": limits[i],
             "rare": pet.RARE_OF.get(petdefense.BOSSES[p].get("element"), neutral)} for i, p in enumerate(places)]


def _create(con: sqlite3.Connection, start: float, fronts: list[dict], seed: int,
            session_id: int | None = None, *, pace: bool = True) -> sqlite3.Row:
    if pace:
        fronts = [f | {"threshold": f["threshold"] + REACTION_OFFSET} for f in fronts]
    state = {"fronts": fronts, "waves": dict.fromkeys((f["place"] for f in fronts), 0), "cleared": {},
             "marks": [], "next": dict.fromkeys((f["place"] for f in fronts), 0), "boss": None, "players": {}, "holds": {}}
    if pace:
        state["pace"] = {f["place"]: start + f["offset"] for f in fronts}
    con.execute(
        "INSERT INTO pet_ruptures(starts_at, ends_at, session_id, seed, state) VALUES (?, ?, ?, ?, ?)",
        (start, start + STAY, session_id, seed, json.dumps(state)),
    )
    return _by_start(con, start)


def reserve(con: sqlite3.Connection, now: float) -> sqlite3.Row | None:
    """Materializa a data semanal quando ela entra na janela de anúncio."""
    start = _weekly(now)
    if start - now > TEASE:
        return None
    if (row := _by_start(con, start)) is not None:
        return row
    with _write(con):
        if (row := _by_start(con, start)) is not None:
            return row
        if _calendar_conflict(con, start, start + STAY):
            return None
        seed = secrets.randbits(63)
        fronts = _draw(con, start, start + STAY, seed)
        return _create(con, start, fronts, seed) if fronts else None


def schedule(con: sqlite3.Connection, start: float | None, now: float, user_id: int) -> dict:
    """Agenda a experiência de 40 min no painel dos chefões."""
    from . import petsessions

    start = now if start is None else start
    if not math.isfinite(start) or start < now - petsessions.PAST:
        raise petsessions.Invalid("Escolha um horário daqui para a frente ou deixe em branco para começar agora.")
    start = max(start, now)
    end = start + STAY
    with _write(con):
        if reserved(con, start, end):
            raise petsessions.Invalid("Já tem outra Grande Ruptura nesse horário. Escolha outra hora.")
        conflict = _calendar_conflict(con, start, end)
        if conflict:
            raise petsessions.Invalid(conflict)
        seed = secrets.randbits(63)
        fronts = _draw(con, start, end, seed)
        if not fronts:
            raise petsessions.Invalid("Os chamados em andamento não deixam cinco frentes diferentes disponíveis. Escolha outra hora.")
        cur = con.execute(
            "INSERT INTO pet_sessions(kind, place, t0, t1, power, created_by, created_at, queen)"
            " VALUES (?, ?, ?, ?, 1, ?, ?, 0)", (KIND, CHEST_PLACE, start, end, user_id, _iso(now)),
        )
        event = _create(con, start, fronts, seed, cur.lastrowid)
        session = con.execute("SELECT * FROM pet_sessions WHERE id = ?", (cur.lastrowid,)).fetchone()
        out = petsessions._row(session) | {"rupture_id": event["id"], "starts_at": _iso(start), "ends_at": _iso(end)}
    petsessions.refresh(con)
    return out


def pending(con: sqlite3.Connection, now: float) -> sqlite3.Row | None:
    return con.execute("SELECT * FROM pet_ruptures WHERE starts_at <= ? AND finished_at IS NULL ORDER BY starts_at LIMIT 1",
                       (now,)).fetchone()


def cancel(con: sqlite3.Connection, session_id: int, now: float) -> None:
    from . import petsessions

    with _write(con):
        event = _by_session(con, session_id)
        if event is None:
            raise LookupError("Essa sessão da Grande Ruptura não existe mais.")
        if event["finished_at"] is not None or now >= event["ends_at"]:
            raise petsessions.Invalid("Essa sessão já acabou.")
        if now < event["starts_at"]:
            con.execute("DELETE FROM pet_ruptures WHERE id = ?", (event["id"],))
            con.execute("UPDATE pet_sessions SET cancelled = 1 WHERE id = ?", (session_id,))
        else:
            from . import petlive
            state = load(event)
            complete(con, event, state, now, False)
            con.execute("UPDATE pet_live SET closed = ? WHERE fight LIKE ? AND closed IS NULL",
                        (now, f"ruptura:{event['id']}:%"))
            for front in state["fronts"]:
                petlive.bump(front["place"])
    petsessions.refresh(con)


def warn(con: sqlite3.Connection, now: float) -> int:
    """Uma vez por edição, avisa no sino. O envio de push usa a fila de avisos."""
    from . import notify, pet

    with _write(con):
        rows = con.execute("SELECT * FROM pet_ruptures WHERE starts_at > ? AND starts_at <= ?"
                           " AND finished_at IS NULL ORDER BY starts_at", (now, now + WARN)).fetchall()
        sent = 0
        for event in rows:
            state = load(event)
            if state.get("warned"):
                continue
            starts = datetime.fromtimestamp(event["starts_at"], TZ).strftime("%H:%M")
            for row in con.execute(f"SELECT DISTINCT user_id FROM pets WHERE {pet.LIVE}").fetchall():
                notify.add(con, row["user_id"], "pet", f"A Grande Ruptura começa às {starts}. Veja as cinco frentes no mapa.", link=LINK)
                sent += 1
            state["warned"] = True
            con.execute("UPDATE pet_ruptures SET state = ? WHERE id = ?", (json.dumps(state), event["id"]))
        return sent


def _rank(state: dict, seed: int) -> list[int]:
    players = [(int(uid), p) for uid, p in state["players"].items() if p.get("valid", 0) >= PRESENCE]
    rng = random.Random(f"ruptura-podio:{seed}")
    rng.shuffle(players)
    players.sort(key=lambda pair: (pair[1].get("wins", 0) + pair[1].get("boss", 0), pair[1].get("wins", 0)),
                 reverse=True)
    return [uid for uid, _ in players]


def _partial_rare(state: dict, player: dict) -> str:
    from . import pet

    fronts = {f["place"]: f["rare"] for f in state["fronts"]}
    available = {p: n for p, n in player.get("places", {}).items() if p in fronts and p != CHEST_PLACE}
    if available:
        return fronts[max(available, key=available.get)]
    return pet.RARE_OF.get(player.get("element")) or fronts.get(CHEST_PLACE) or next(iter(fronts.values()))


def _prize(state: dict, player: dict, rank: int, won: bool) -> dict:
    from . import pet

    if not won:
        prize = {"remedio": 2}
        if sum(state["waves"].values()) >= 45:
            prize[_partial_rare(state, player)] = 2
        return prize
    amount = 6 if rank == 1 else 4 if rank <= 3 else 2
    boss_place = state["boss"]["place"]
    last = next(f for f in state["fronts"] if f["place"] == boss_place)
    return {"remedio": amount, "acai": amount, **dict.fromkeys(pet.RARE_OF.values(), 10), last["rare"]: 30}


def complete(con: sqlite3.Connection, event: sqlite3.Row, state: dict, when: float, won: bool) -> None:
    """Congela o placar e o sorteio junto do último fechamento, na transação da luta."""
    from . import pet, petgear

    if event["finished_at"] is not None:
        return
    seed = event["seed"]
    ranking = [uid for uid in _rank(state, seed) if con.execute("SELECT 1 FROM users WHERE id = ?", (uid,)).fetchone()]
    state["ranking"] = ranking
    state["prizes"] = {str(uid): _prize(state, state["players"][str(uid)], index, won)
                       for index, uid in enumerate(ranking, 1)}
    state["drawn"] = drawn = random.Random(f"ruptura-sorteio:{seed}").choice(sorted(ranking)) if won and ranking else None
    if drawn is not None:
        best = con.execute("SELECT MAX(best) FROM pet_defense WHERE user_id = ?", (drawn,)).fetchone()[0] or 1
        row = pet.active(con, drawn)
        level = pet.level_of(pet._stored(row, when)["xp"]) if row else None
        top = petgear.cap(level, when) if level is not None else None
        item = petgear.make(random.Random(f"ruptura-item:{seed}"), best, 1, top=top)
        item["rarity"] = "lendario"
        state["gear"] = petgear.uniquify(item)
    con.execute("UPDATE pet_ruptures SET finished_at = ?, won = ?, state = ? WHERE id = ? AND finished_at IS NULL",
                (when, int(won), json.dumps(state), event["id"]))
    if event["session_id"] is not None:
        con.execute("UPDATE pet_sessions SET t1 = ? WHERE id = ?", (when, event["session_id"]))


def _effect(state: dict, won: bool, place: str) -> int:
    if won:
        return 10 if state.get("boss") and state["boss"]["place"] == place else 0
    return -5 if place in state["waves"] and place not in state["cleared"] else 0


def _effect_at(con: sqlite3.Connection, place: str, at: float) -> tuple[int | None, int]:
    """A porcentagem local na hora do rendimento, mesmo se ele for pago depois."""
    rows = con.execute("SELECT * FROM pet_ruptures WHERE finished_at <= ? AND finished_at > ? ORDER BY finished_at DESC",
                       (at, at - EFFECT_TIME))
    for event in rows:
        k = _effect(load(event), bool(event["won"]), place)
        if k:
            return event["id"], k
    return None, 0


def effect(con: sqlite3.Connection, place: str, at: float) -> int:
    return _effect_at(con, place, at)[1]


def farm(con: sqlite3.Connection, user_id: int, place: str, at: float, amount: int, source: str, resource: str) -> int:
    """Aplica o efeito local e guarda os centésimos para as parcelas pequenas da Defesa."""
    event, percent = _effect_at(con, place, at)
    if event is None or not amount:
        return amount
    args = (event, user_id, place, source, resource)
    row = con.execute("SELECT carry FROM pet_rupture_farm WHERE rupture_id = ? AND user_id = ? AND place = ?"
                      " AND source = ? AND resource = ?", args).fetchone()
    paid, carry = divmod(amount * (100 + percent) + (row["carry"] if row else 0), 100)
    con.execute("INSERT INTO pet_rupture_farm(rupture_id,user_id,place,source,resource,carry) VALUES (?,?,?,?,?,?)"
                " ON CONFLICT(rupture_id,user_id,place,source,resource) DO UPDATE SET carry = excluded.carry", (*args, carry))
    return paid


def _pay(con: sqlite3.Connection, event: sqlite3.Row, data: dict, uid: int, state: dict | None, now: float) -> bool:
    from . import notify, pet, petgear

    items = data["prizes"].get(str(uid))
    if not items or not con.execute(
        "INSERT OR IGNORE INTO pet_rupture_paid(rupture_id, user_id) VALUES (?, ?)", (event["id"], uid),
    ).rowcount:
        return False
    wallet = state if state is not None else {"coins": 0, "items": {}}
    held = wallet.setdefault("items", {})
    for key, amount in items.items():
        held[key] = held.get(key, 0) + amount
    payload = {"items": items, "ruptura": {"id": event["id"], "rank": data["ranking"].index(uid) + 1,
                                             "won": bool(event["won"])}}
    if uid == data.get("drawn"):
        gear = data["gear"]
        lost = []
        item_id = petgear.add(con, uid, gear, f"ruptura:lendario:{event['id']}", now, wallet, force=True, lost=lost)
        payload.update(gear=[item_id], dusted=lost)
        message = f"Seu baú da Grande Ruptura chegou à Praça, com o lendário do sorteio: {petgear.name(gear)}."
    else:
        message = "Seu baú da Grande Ruptura chegou à Praça."
    if state is None:
        pet.purse_stow(con, uid, wallet)
    cur = con.execute(
        "INSERT INTO pet_chests(user_id, place, kind, at, updated, data) VALUES (?, ?, ?, ?, ?, ?)",
        (uid, CHEST_PLACE, KIND, now, now, json.dumps(payload)),
    )
    con.execute("UPDATE pet_rupture_paid SET chest_id = ? WHERE rupture_id = ? AND user_id = ?",
                (cur.lastrowid, event["id"], uid))
    notify.add(con, uid, "pet", message, link=LINK)
    return True


def settle(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """Paga a conta ativa. O chamador grava o bichinho na mesma transação."""
    uid = row["user_id"]
    events = con.execute(
        "SELECT * FROM pet_ruptures r WHERE r.finished_at <= ?"
        " AND EXISTS (SELECT 1 FROM json_each(r.state, '$.prizes') j WHERE j.key = ?)"
        " AND NOT EXISTS (SELECT 1 FROM pet_rupture_paid p WHERE p.rupture_id = r.id AND p.user_id = ?)"
        " ORDER BY r.finished_at", (now, str(uid), uid),
    ).fetchall()
    paid = False
    for event in events:
        paid |= _pay(con, event, load(event), uid, state, now)
    return paid


def settle_missing(con: sqlite3.Connection, now: float) -> int:
    """Quem ficou sem ativo recebe os consumíveis no bolso guardado da conta."""
    from . import pet

    with _write(con):
        needed = con.execute(
            "SELECT r.*, u.id AS winner_id FROM pet_ruptures r, json_each(r.state, '$.prizes') j"
            " JOIN users u ON u.id = CAST(j.key AS INTEGER) WHERE r.finished_at <= ?"
            f" AND NOT EXISTS (SELECT 1 FROM pets WHERE user_id = u.id AND {pet.LIVE})"
            " AND NOT EXISTS (SELECT 1 FROM pet_rupture_paid p WHERE p.rupture_id = r.id AND p.user_id = u.id)"
            " ORDER BY r.finished_at", (now,),
        ).fetchall()
        return sum(_pay(con, event, load(event), event["winner_id"], None, now) for event in needed)


def settle_ready(con: sqlite3.Connection, now: float, user_id: int | None = None) -> int:
    """Entrega os baús que ainda faltam, em transação própria fora da leitura do bichinho."""
    from . import pet, petmetrics

    sql = ("SELECT r.*, u.id AS winner_id FROM pet_ruptures r JOIN json_each(r.state, '$.prizes') j"
           " JOIN users u ON u.id = CAST(j.key AS INTEGER) WHERE r.finished_at <= ?"
           " AND (? IS NULL OR u.id = ?) AND NOT EXISTS (SELECT 1 FROM pet_rupture_paid p"
           " WHERE p.rupture_id = r.id AND p.user_id = u.id) ORDER BY r.finished_at")
    args = (now, user_id, user_id)
    if not con.execute(sql, args).fetchone():
        return 0
    with _write(con), petmetrics.source(KIND):
        count = 0
        for event in con.execute(sql, args).fetchall():
            uid = event["winner_id"]
            row = pet.active(con, uid)
            state = pet._stored(row, now) if row else None
            if _pay(con, event, load(event), uid, state, now):
                if row is not None:
                    con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state), row["id"]))
                count += 1
        return count


def forget(con: sqlite3.Connection, uid: int) -> None:
    """Retira a conta das contribuições e das salas recentes, mantendo o desfecho coletivo."""
    key = str(uid)
    rows = con.execute("SELECT * FROM pet_ruptures WHERE json_type(state, ?) IS NOT NULL OR finished_at IS NULL",
                       (f"$.players.{key}",)).fetchall()
    for event in rows:
        state = load(event)
        state["players"].pop(key, None)
        state.get("prizes", {}).pop(key, None)
        state["ranking"] = [None if u == uid else u for u in state.get("ranking", [])]
        state["boss_members"] = [u for u in state.get("boss_members", []) if u != uid]
        (state.get("lineup") or {}).pop(key, None)
        for place, votes in state.get("hold_votes", {}).items():
            state["hold_votes"][place] = [u for u in votes if u != uid]
        if state.get("drawn") == uid:
            state.pop("gear", None)
            state["drawn"] = None
        con.execute("UPDATE pet_ruptures SET state = ? WHERE id = ?", (json.dumps(state), event["id"]))
    pets = {r["id"] for r in con.execute("SELECT id FROM pets WHERE user_id = ?", (uid,))}
    if pets:
        for row in con.execute("SELECT * FROM pet_live WHERE fight LIKE 'ruptura:%'").fetchall():
            room, inputs = json.loads(row["room"]), json.loads(row["inputs"])
            members = "pets" if "pets" in room else "fighters"
            keep = [member for member in room[members] if member["user"] != uid]
            moves = [e for e in inputs if not ((e[1] == "entra" and e[2]["user"] == uid)
                                                 or (e[1] == "sai" and e[2] in pets))]
            if len(keep) != len(room[members]) or len(moves) != len(inputs):
                room[members] = keep
                con.execute("UPDATE pet_live SET room = ?, inputs = ? WHERE fight = ? AND idx = ?",
                            (json.dumps(room), json.dumps(moves), row["fight"], row["idx"]))


# --- A escalação (20/12/2026, o dono: "escalo ele pra ir pico > vulcão > praça > praia e ele vai seguindo a ordem") --------
# Na prévia ou durante a edição, a conta monta a ordem das frentes (`state["lineup"][uid]`). Quando a edição começa, o jogo
# leva o ativo sozinho para o primeiro lugar da ordem que ainda não foi purificado. Quando a frente onde ele está é
# purificada, ele vai para o primeiro da ordem que ainda está aberto, mesmo que tenha sido mudado à mão para ela. O dono
# pode mudar o bichinho de lugar a qualquer momento: o jogo só o leva de novo quando a frente dele for purificada.
# Nada novo no jogo: a ida é a viagem de sempre (`pet._travel`), como a escalação da Noite da Arena (`petnoite.go`).
# A marca de cada conta:
#   {"order": [...], "at"}   a ordem e quando foi salva
#   + {"placed"}             quando o jogo cuidou da ida do começo (levou, ou ele já estava lá, ou o dono já tinha mudado)
#   + {"why"}                o que impede a ida agora (o jogo tenta de novo)
#   + {"last"}               a última ida feita pelo jogo: {"place", "at"}
#   + {"done"}               as frentes purificadas onde ele ficou, porque a ordem acabou


def _lineup_event(con: sqlite3.Connection, now: float) -> sqlite3.Row | None:
    """A edição que aceita a escalação agora: a que está acontecendo, ou a anunciada (48 h antes)."""
    return con.execute(
        "SELECT * FROM pet_ruptures WHERE starts_at - ? <= ? AND ends_at > ? AND finished_at IS NULL ORDER BY starts_at LIMIT 1",
        (TEASE, now, now),
    ).fetchone()


def _lineup_save(con: sqlite3.Connection, event_id: int, uid: int, mark: dict | None) -> None:
    """Grava só a marca da conta: a luta (`petrupture_live.advance`) grava o resto do estado na mesma transação."""
    path = f'$.lineup."{int(uid)}"'
    if mark is None:
        con.execute("UPDATE pet_ruptures SET state = json_remove(state, ?) WHERE id = ?", (path, event_id))
        return
    con.execute("UPDATE pet_ruptures SET state = json_set(state, '$.lineup', json(COALESCE(json_extract(state, '$.lineup'), '{}')))"
                " WHERE id = ?", (event_id,))
    con.execute("UPDATE pet_ruptures SET state = json_set(state, ?, json(?)) WHERE id = ?", (path, json.dumps(mark), event_id))


def _lineup_target(state: dict, mark: dict, pet_state: dict) -> str | None:
    """O primeiro lugar da ordem que ainda não foi purificado e que já abriu para ele."""
    from . import pet

    fronts = {f["place"] for f in state["fronts"]}
    return next((p for p in mark["order"] if p in fronts and p not in state["cleared"] and not pet.locked_for(pet_state, p)), None)


def _lineup_due(con: sqlite3.Connection, event: sqlite3.Row, state: dict, uid: int, mark: dict, now: float) -> bool:
    """Se o jogo tem algo a fazer pela conta agora, lido do estado guardado (sem andar o tempo do bichinho)."""
    from . import pet

    row = pet.active(con, uid)
    if row is None:
        return False
    stored = json.loads(row["state"])
    if stored.get("dead") and mark.get("placed"):
        return False
    if stored.get("trip") and stored["trip"].get("end", math.inf) > now:
        return mark.get("why") is None  # uma vez, para a escalação dizer por que ele ainda não foi
    if not mark.get("placed"):
        return True
    place = row["place"]
    cleared = state["cleared"].get(place)
    return (cleared is not None and place not in mark.get("done", ())
            and stored.get("stay", {}).get("at", 0) < cleared)


def drive(con: sqlite3.Connection, now: float, user_id: int | None = None) -> int:
    """Leva os escalados da edição em andamento: no começo, para o primeiro lugar aberto da ordem; quando a frente onde estão
    é purificada, para o próximo. Devolve quantos bichinhos foram levados."""
    event = con.execute("SELECT * FROM pet_ruptures WHERE starts_at <= ? AND ends_at > ? AND finished_at IS NULL"
                        " ORDER BY starts_at LIMIT 1", (now, now)).fetchone()
    if event is None:
        return 0
    state = load(event)
    marks = {int(uid): m for uid, m in (state.get("lineup") or {}).items() if user_id is None or int(uid) == user_id}
    if not any(_lineup_due(con, event, state, uid, m, now) for uid, m in marks.items()):
        return 0
    moved = 0
    with _write(con):
        if not con.execute("UPDATE pet_ruptures SET state = state WHERE id = ? AND finished_at IS NULL", (event["id"],)).rowcount:
            return 0
        event = con.execute("SELECT * FROM pet_ruptures WHERE id = ?", (event["id"],)).fetchone()
        state = load(event)
        for key, mark in (state.get("lineup") or {}).items():
            uid = int(key)
            if (user_id is None or uid == user_id) and _lineup_due(con, event, state, uid, mark, now):
                con.execute("SAVEPOINT lineup")
                try:
                    moved += _lineup_go(con, event, state, uid, mark, now)
                except (ValueError, LookupError) as e:  # a viagem recusou: fica o porquê, e o jogo tenta de novo depois
                    con.execute("ROLLBACK TO lineup")
                    _lineup_save(con, event["id"], uid, mark | {"why": str(e)})
                con.execute("RELEASE lineup")
    return moved


def _lineup_go(con: sqlite3.Connection, event: sqlite3.Row, state: dict, uid: int, mark: dict, now: float) -> int:
    from . import notify, pet, petnoite

    row = pet.active(con, uid)
    st = pet._open(row, now)
    start = not mark.get("placed")
    was = st["place"]
    if start and st.get("stay", {}).get("at", 0) > max(event["starts_at"], mark["at"]):  # o dono já mudou o lugar depois do começo: vale a dele
        mark.update(placed=now, why=None)
        _lineup_save(con, event["id"], uid, mark)
        return 0
    target = _lineup_target(state, mark, st)
    if target is None:
        fronts = {f["place"] for f in state["fronts"]}
        locked = [p for p in mark["order"] if p in fronts and p not in state["cleared"]]
        why = ("Os lugares que faltam na escalação ainda não abriram para o nível dele, então ele fica onde está." if locked
               else "Todos os lugares da escalação já foram purificados, então ele fica onde está.")
        mark.update(placed=mark.get("placed") or now, why=why)
        if not start:
            mark["done"] = [*mark.get("done", []), was]
        _lineup_save(con, event["id"], uid, mark)
        return 0
    if petnoite.holding(st, now):
        mark["why"] = petnoite.held_text(row["name"], st)
        _lineup_save(con, event["id"], uid, mark)
        return 0
    if target == was and not st["dead"] and not st.get("trip"):
        mark.update(placed=mark.get("placed") or now, why=None)
        _lineup_save(con, event["id"], uid, mark)
        return 0
    went = pet.go_alone(con, row, st, target, now)  # a ida sozinha de sempre, a mesma da Noite da Arena (acorda e viaja)
    if went["blocked"] == "dead":
        mark.update(placed=now, why=f"{row['name']} não pode mais lutar.")
        _lineup_save(con, event["id"], uid, mark)
        return 0
    if went["blocked"] == "trip":
        mark["why"] = f"{pet.away_text(row['name'], st['trip'])} Ele vai para {pet._to(target)} quando voltar."
        _lineup_save(con, event["id"], uid, mark)
        return 0
    woke = went["woke"]
    pet._save(con, row, st, now)
    first = mark["order"].index(target) == 0
    why = "o primeiro da sua escalação" if first else "o próximo da sua escalação que ainda não foi purificado"
    if start:
        text = f"{row['name']} {'acordou e ' if woke else ''}foi sozinho para {pet._to(target)} na {LABEL}: é {why}."
    else:
        text = (f"{pet._to(was).capitalize()} foi purificad{'a' if pet._to(was).startswith('a ') else 'o'}, e {row['name']} "
                f"{'acordou e ' if woke else ''}foi sozinho para {pet._to(target)}: é {why}.")
    pet._event(con, row, "fight", text, now)
    notify.add(con, uid, "pet", text, link=LINK)
    mark.update(placed=mark.get("placed") or now, why=None, last={"place": target, "at": now})
    _lineup_save(con, event["id"], uid, mark)
    return 1


def lineup(con: sqlite3.Connection, user_id: int, order: list[str], now: float) -> str:
    """Salva a escalação da conta para a edição anunciada ou em andamento (a ordem vazia tira a escalação). Durante a edição,
    quem ainda não foi levado vai na hora; quem já foi fica onde está, e a ordem nova vale para a próxima purificação."""
    from . import pet

    event = _lineup_event(con, now)
    if event is None:
        raise ValueError(f"A escalação da {LABEL} abre quando as cinco frentes aparecem no mapa, dois dias antes.")
    row = pet.active(con, user_id)
    if row is None:
        raise ValueError("Escale o seu bichinho ativo: a conta está sem nenhum agora.")
    order = [str(p) for p in order]
    fronts = {f["place"]: f for f in load(event)["fronts"]}
    if len(set(order)) != len(order):
        raise ValueError("Cada frente entra uma vez só na escalação.")
    if unknown := [p for p in order if p not in fronts]:
        label = pet.PLACES[unknown[0]]["label"] if unknown[0] in pet.PLACES else unknown[0]
        raise ValueError(f"{label} não é uma das cinco frentes desta edição.")
    with _write(con):
        event = con.execute("SELECT * FROM pet_ruptures WHERE id = ?", (event["id"],)).fetchone()
        if event["finished_at"] is not None:
            raise ValueError(f"Esta {LABEL} já acabou.")
        state = load(event)
        old = (state.get("lineup") or {}).get(str(user_id))
        if not order:
            if old is None:
                raise ValueError(f"Você não tem escalação nesta {LABEL}.")
            _lineup_save(con, event["id"], user_id, None)
            return f"Sua escalação saiu da {LABEL}. {row['name']} fica onde você deixar."
        mark = {"order": order, "at": now, "placed": (old or {}).get("placed"), "why": None}
        if old and old.get("last"):
            mark["last"] = old["last"]
        _lineup_save(con, event["id"], user_id, mark)
    names = " › ".join(pet.PLACES[p]["label"] for p in order)
    if event["starts_at"] > now:
        return (f"Escalação salva: {names}. Quando a {LABEL} começar, {row['name']} vai sozinho para o primeiro lugar que "
                "ainda não foi purificado. Quando a frente dele for purificada, ele vai para o próximo da ordem.")
    if drive(con, now, user_id):
        mark = (load(con.execute("SELECT * FROM pet_ruptures WHERE id = ?", (event["id"],)).fetchone()).get("lineup") or {})[str(user_id)]
        return f"Escalação salva: {names}. {row['name']} já foi para {pet._to(mark['last']['place'])}."
    if mark.get("placed"):
        return f"Escalação salva: {names}. {row['name']} fica onde está e segue a ordem nova quando a frente dele for purificada."
    mark = (load(con.execute("SELECT * FROM pet_ruptures WHERE id = ?", (event["id"],)).fetchone()).get("lineup") or {})[str(user_id)]
    return f"Escalação salva: {names}. {mark.get('why') or ''}".strip()


def _lineup_view(state: dict, user_id: int | None, can: bool) -> dict | None:
    from . import pet

    mark = (state.get("lineup") or {}).get(str(user_id)) if user_id is not None else None
    if mark is None:
        return {"open": can, "order": [], "labels": []} if user_id is not None else None
    fronts = {f["place"] for f in state["fronts"]}
    nxt = next((p for p in mark["order"] if p in fronts and p not in state["cleared"]), None)
    last = mark.get("last")
    return {"open": can, "order": mark["order"], "labels": [pet.PLACES[p]["label"] for p in mark["order"]],
            "saved_at": _iso(mark["at"]), "placed_at": _iso(mark["placed"]) if mark.get("placed") else None,
            "why": mark.get("why"), "next": nxt,
            "last": {"place": last["place"], "label": pet.PLACES[last["place"]]["label"], "at": _iso(last["at"])} if last else None}


def _labels(f: dict) -> dict:
    from . import pet, petdefense

    place = f["place"]
    boss = petdefense.BOSSES[place]
    label = boss["label"]
    adjective = "corrompida" if petdefense.boss_the(boss).startswith("a ") else "corrompido"
    return {"label": pet.PLACES[place]["label"], "boss_key": boss["key"], "boss_label": f"{label} {adjective}",
            "rare_label": pet.ITEMS[f["rare"]]["label"], "reaction_label": REACTION_LABELS[f["reaction"]]}


def _sheet(con: sqlite3.Connection, event: sqlite3.Row, state: dict, uid: int, viewer: int | None, seen: set[int]) -> dict:
    from . import feed, pet, petlive

    raw = state["players"].get(str(uid), {})
    valid, waves, boss = (raw.get(k, 0) for k in ("valid", "wins", "boss"))
    rank = state.get("ranking", [])
    pay = con.execute(
        "SELECT p.chest_id, c.opened FROM pet_rupture_paid p LEFT JOIN pet_chests c ON c.id = p.chest_id"
        " WHERE p.rupture_id = ? AND p.user_id = ?", (event["id"], uid),
    ).fetchone() if uid == viewer and event["finished_at"] is not None else None
    name = raw.get("name") or raw.get("pet_name")
    card = {}
    if uid == viewer or uid in seen:
        card = {"owner": feed._person(con, uid, {}), "pet": name}
        if name and event["finished_at"] is not None:
            row = (con.execute("SELECT * FROM pets WHERE id = ? AND user_id = ?", (raw["pet_id"], uid)).fetchone()
                   if raw.get("pet_id") else pet.active(con, uid))
            if row and (raw.get("pet_id") or row["name"] == name):
                if look := petlive.look(con, row["id"], event["finished_at"]):
                    card["sprite"] = look["sprite"]
    return {"rank": rank.index(uid) + 1 if uid in rank else None, "points": waves + boss, "valid": valid,
            "wins": waves, "boss": boss, "eligible": valid >= PRESENCE, "me": uid == viewer,
            "damage": round(raw.get("damage", 0), 1), "healing": round(raw.get("healing", 0), 1),
            "protection": round(raw.get("protection", 0), 1), "prize": state.get("prizes", {}).get(str(uid), {}),
            "paid": pay is not None, "chest_id": pay["chest_id"] if pay else None,
            "chest_opened": bool(pay and pay["opened"]),
            **card}


def _view(con: sqlite3.Connection, event: sqlite3.Row | None, user_id: int | None, seen: set[int], now: float) -> dict | None:
    if event is None:
        return None
    from . import petgear

    state = load(event)
    cleared = state["cleared"]
    ended = event["finished_at"]
    active = event["starts_at"] <= now and ended is None
    status = "finished" if ended is not None else "active" if active else "announced"
    targets = {f["source"]: f["place"] for f in state["fronts"]}
    fronts = []
    for f in state["fronts"]:
        place, source = f["place"], f["source"]
        wins = state["waves"][place]
        purifies = cleared.get(place)
        pulse_at = cleared.get(source, math.inf)
        pulsed = pulse_at < (math.inf if purifies is None else purifies)
        corruption = global_pressure(state, purifies if purifies is not None else math.inf) + (PULSE if pulsed else 0)
        reinforcements = bool(state.get("pace")) and final_front(state, place)
        waiting = None
        held = state["holds"].get(place, 0)
        holding = False
        defenders = 0
        if active and not purifies:
            key = f"ruptura:{event['id']}:{place}"
            current = con.execute(
                "SELECT room, inputs FROM pet_live WHERE fight IN (?, ?) AND closed IS NULL ORDER BY t0 DESC LIMIT 1",
                (key, key + ":chefe"),
            ).fetchone()
            if not current and place in state.get("pace", {}):
                waiting = "proxima"
            if current:
                room = json.loads(current["room"])
                holding = room.get("held", False)
                if room.get("waiting"):
                    waiting = "defensores"
                elif holding:
                    waiting = "segurando"
                members = {m["pet"] for m in room.get("fighters", room.get("pets", []))}
                for _, action, value in json.loads(current["inputs"]):
                    if action == "entra":
                        members.add(value["pet"])
                    elif action == "sai":
                        members.discard(value)
                defenders = len(members)
        can_hold = (active and purifies is None and (wins == WAVES - 2 or (wins == WAVES - 1 and holding))
                    and state.get("holds_used", {}).get(place, 0) < 3)
        fronts.append(f | _labels(f) | {"target": targets[place], "wins": wins, "total": WAVES,
            "corruption": corruption, "pulsed": pulsed, "reacting": reinforcements or corruption >= f["threshold"],
            "waiting": waiting, "reinforcements": reinforcements,
            "extra_enemies_pct": round(100 * wave_reinforcements(state, place)),
            "health_pct": round(100 * (front_health(state, place, corruption) / BASE_HP - 1)),
            "purified": purifies is not None, "purified_at": _iso(purifies) if purifies is not None else None,
            "held": held, "can_hold": can_hold, "defenders": defenders,
            "effect": _effect(state, bool(event["won"]), place) if ended is not None and now < ended + EFFECT_TIME else 0})
    boss = state.get("boss")
    if boss:
        f = next(f for f in fronts if f["place"] == boss["place"])
        hp, hp_max = boss["hp"], boss["hp_max"]
        boss = {"place": boss["place"], "key": f["boss_key"], "label": f["boss_label"], "starts_at": _iso(boss["start"]),
                "hp": hp, "hp_max": hp_max, "hp_pct": max(1, round(100 * hp / hp_max)) if hp > 0 and hp_max else 0, "down": hp <= 0}
    last_front = next((f["place"] for f in fronts if not f["purified"]), None) if len(cleared) == len(fronts) - 1 else None
    rank = state.get("ranking", [])
    scores = {}
    leaders = {}
    if ended is not None:
        scores = {int(uid): _sheet(con, event, state, int(uid), user_id, seen) for uid in state["players"]
                  if con.execute("SELECT 1 FROM users WHERE id = ?", (uid,)).fetchone()}
        for k in ("damage", "healing", "protection"):
            leaders[k] = sorted((p for p in scores.values() if p[k] > 0), key=lambda p: -p[k])[:5]
    podium = [scores[uid] for uid in rank[:3] if uid in scores]
    players = sorted(scores.values(), key=lambda p: (p["rank"] is None, p["rank"] or 0, -p["points"], -p["valid"]))
    mine = scores.get(user_id) or (_sheet(con, event, state, user_id, user_id, seen) if user_id is not None else None)
    drawn = scores.get(state.get("drawn"))
    if drawn:
        drawn = dict(drawn)
        gear = state["gear"]
        drawn["gear"] = {"name": petgear.name(gear), **{k: gear[k] for k in ("kind", "shape", "rarity", "level")}}
    pulses = [{"source": f["source"], "target": f["place"], "at": _iso(cleared[f["source"]]), "points": PULSE}
              for f in fronts if f["pulsed"]]
    return {"id": event["id"], "label": LABEL, "status": status, "starts_at": _iso(event["starts_at"]),
            "ends_at": _iso(event["ends_at"]), "finished_at": _iso(ended) if ended is not None else None,
            "effect_until": _iso(ended + EFFECT_TIME) if ended is not None else None,
            "seconds_left": max(0, math.ceil((event["starts_at"] if status == "announced" else event["ends_at"]) - now)) if ended is None else 0,
            "experimental": event["session_id"] is not None, "won": bool(event["won"]) if ended is not None else None,
            "corruption": global_pressure(state), "waves": sum(state["waves"].values()), "waves_total": WAVES * len(fronts),
            "fronts": fronts, "last_front": last_front, "boss": boss, "podium": podium, "drawn": drawn, "leaders": leaders,
            "my": mine, "players": players,
            "order": list(cleared), "pulses": sorted(pulses, key=lambda p: p["at"]), "participants": len(state["players"]),
            "minimum_presence": PRESENCE, "chest_place": CHEST_PLACE,
            "lineup": _lineup_view(state, user_id, status in ("announced", "active"))}


def view(con: sqlite3.Connection, user_id: int | None, now: float) -> dict:
    """O anúncio, a luta de agora e o último resultado para o mapa e as automações."""
    from . import auth, feed

    reserve(con, now)
    announced = con.execute(
        "SELECT * FROM pet_ruptures WHERE starts_at > ? AND starts_at <= ? AND finished_at IS NULL ORDER BY starts_at LIMIT 1",
        (now, now + TEASE),
    ).fetchone()
    active = con.execute(
        "SELECT * FROM pet_ruptures WHERE starts_at <= ? AND ends_at > ? AND finished_at IS NULL ORDER BY starts_at LIMIT 1",
        (now, now),
    ).fetchone()
    last = con.execute("SELECT * FROM pet_ruptures WHERE finished_at <= ? ORDER BY finished_at DESC LIMIT 1", (now,)).fetchone()
    user = auth.get_user(con, user_id) if user_id is not None else None
    seen = feed.visible(con, user) if user is not None else set()
    return {k: _view(con, event, user_id, seen, now) for k, event in (("announced", announced), ("active", active), ("last", last))}
