"""A liga da arena, diária e sem divisões (23/11/2026, a sugestão #11 da caixa; era semanal, com divisões, desde 17/11).
O dono: "Como tá as recompensas da liga? Tem como colocar elas diária? Por hora não precisamos de divisão, mal temos
players." A análise está em docs/bichinho-sugestoes/11-arena.md.

- **Os pontos do dia:** quem desafia ganha `WIN` se vence (a revanche vencida, o dobro) e `LOSS` se perde (lutar conta);
  quem é desafiado ganha `HELD` se segura. A Arena soma os pontos dela (`pet.arena_points`). O dia vai da meia-noite à
  meia-noite.
- **O prêmio do dia** sai dos pontos: os dos desafios até o teto `CAP` (cinco vitórias), e os da Arena por fora do teto
  (24/11/2026, o dono: "a arena precisa ser melhor" que um posto do rancho). Cada ponto dos desafios vale `PER_POINT`, e
  cada um da Arena, `pet.ARENA_PAY` (um pouco mais). Chega na primeira
  vez que a pessoa abre o bichinho no dia seguinte (`settle`), uma vez por dia da conta, com uma linha no diário. O campeão
  da Arena do dia (`pet.arena_champions`) ganha ali o troféu da conta.
- **O dia cheio** (`FULL` pontos ou mais, com a Arena contando até `pet.ARENA_LEAGUE_MAX`) soma no contador da conta, que nunca zera nem pede dias seguidos: a cada
  `STONE_EVERY` dias cheios, uma pedra de proteção; a cada `NECTAR_EVERY`, um néctar dourado. A pedra e o néctar são raros
  e chegam inteiros.
- **Sem divisões:** a tabela entre quem se vê (as contas que a pessoa pode ver, como na Turma)
  mostra os pontos de hoje de cada um, e ninguém perde nada porque o amigo jogou mais.
- **A troca:** a liga semanal nunca pagou (ela pagaria a partir da semana de 23/11). A diária paga desde `START`, e quem
  guardava a semana no bichinho (`state["league"]`) não recebe a semana.
"""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta

from . import auth, feed, notify, pet, petchest, petgear

WIN, LOSS, HELD = 3, 1, 1
CAP = 15  # os pontos do dia que pagam
FULL = 10  # o dia cheio
PER_POINT = {"coins": 20, "po": 1}  # o prêmio de cada ponto
STONE_EVERY, NECTAR_EVERY = 3, 10  # os dias cheios para uma pedra e para um néctar
BACK = 7  # quantos dias para trás o prêmio ainda chega (quem ficou fora uma semana recebe a semana)
START = datetime.fromisoformat("2026-11-23T00:00:00-03:00").timestamp()  # o primeiro dia que paga (no horário de Brasília, o do servidor)
TABLE = 20  # quantos a tabela mostra
DAYS_KEY, PAID_KEY = "liga_dias", "liga_dia"  # na conta (`pet_mats`): os dias cheios e o último dia pago (o ordinal da data)


def bounds(now: float) -> tuple[float, float]:
    """O começo (meia-noite) e o fim do dia de agora."""
    start = datetime.combine(datetime.fromtimestamp(now).date(), datetime.min.time())
    return start.timestamp(), (start + timedelta(days=1)).timestamp()


def points(con: sqlite3.Connection, start: float, end: float, users: set[int] | None = None) -> dict[int, dict]:
    """Os pontos de cada conta entre `start` e `end` (as vitórias, as derrotas, as defesas seguradas e a Arena)."""
    a, b = pet._iso(start), pet._iso(end)
    out: dict[int, dict] = {}

    def acc(uid: int) -> dict:
        return out.setdefault(uid, {"points": 0, "duel": 0, "wins": 0, "losses": 0, "held": 0, "arena": 0, "arena_full": 0})

    for r in con.execute("SELECT a_user, b_user, winner, json_extract(log, '$.revenge') AS rev, json_extract(log, '$.paid') AS paid,"
                         " json_extract(log, '$.round') AS round FROM pet_battles WHERE at >= ? AND at < ?", (a, b)):
        if r["round"]:  # a Arena: conta em `arena_points`
            continue
        me = acc(r["a_user"])
        if r["winner"] == "a":
            me["duel"] += WIN * (2 if r["rev"] else 1)  # a revanche vencida vale o dobro (17/11/2026)
            me["wins"] += 1
        else:
            me["duel"] += LOSS
            me["losses"] += 1
            them = acc(r["b_user"])
            them["duel"] += HELD
            them["held"] += 1
    for uid, n in pet.arena_points(con, start, end).items():
        acc(uid).update(arena=n["pay"], arena_full=n["full"])
    for v in out.values():  # os pontos que pagam: os desafios até o teto, e a Arena inteira
        v["points"] = min(CAP, v["duel"]) + v["arena"]
    return {k: v for k, v in out.items() if users is None or k in users}


def prize(n: int, arena: int = 0, arena_full: int | None = None) -> dict:
    """O prêmio de um dia com `n` pontos dos desafios (até o teto) e `arena` da Arena (por fora do teto). O dia cheio conta
    a Arena só até `arena_full`."""
    n, arena = min(CAP, max(0, n)), max(0, arena)
    return {"coins": PER_POINT["coins"] * n + int(pet.ARENA_PAY["coins"] * arena), "po": PER_POINT["po"] * n + int(pet.ARENA_PAY["po"] * arena),
            "full": n + (min(arena, pet.ARENA_LEAGUE_MAX) if arena_full is None else arena_full) >= FULL}


def _mat(con: sqlite3.Connection, user_id: int, key: str) -> int:
    row = con.execute("SELECT n FROM pet_mats WHERE user_id = ? AND key = ?", (user_id, key)).fetchone()
    return row["n"] if row else 0


def _set_mat(con: sqlite3.Connection, user_id: int, key: str, n: int) -> None:
    con.execute("INSERT INTO pet_mats(user_id, key, n) VALUES (?, ?, ?) ON CONFLICT(user_id, key) DO UPDATE SET n = excluded.n",
                (user_id, key, n))


def full_days(con: sqlite3.Connection, user_id: int) -> int:
    return _mat(con, user_id, DAYS_KEY)


def view(con: sqlite3.Connection, viewer: auth.User, now: float) -> dict:
    """A liga para a página: os pontos de hoje de quem olha, o prêmio que eles valem, o dia cheio, o contador e a tabela de
    hoje entre quem se vê."""
    start, end = bounds(now)
    seen = feed.visible(con, viewer) | {viewer.id}
    pts = points(con, start, end, seen)
    mine = pts.get(viewer.id, {"points": 0, "duel": 0, "wins": 0, "losses": 0, "held": 0, "arena": 0, "arena_full": 0})
    people: dict = {}
    names = {r["user_id"]: r["name"] for r in con.execute(
        f"SELECT user_id, name FROM pets WHERE {pet.LIVE} AND user_id IN ({','.join('?' * len(pts))})", tuple(pts))} if pts else {}
    table = [{"owner": feed._person(con, uid, people), "pet": names.get(uid), "me": uid == viewer.id, **v}
             for uid, v in sorted(pts.items(), key=lambda kv: (-kv[1]["points"], -kv[1]["wins"], kv[0]))][:TABLE]
    days = full_days(con, viewer.id)
    return {"day": datetime.fromtimestamp(start).date().isoformat(), "ends": end, **mine, "cap": CAP, "full": FULL,
            "prize": prize(mine["duel"], mine["arena"], mine["arena_full"]), "count": min(CAP, mine["duel"]) + mine["arena_full"], "days": days, "stone_in": STONE_EVERY - days % STONE_EVERY,
            "nectar_in": NECTAR_EVERY - days % NECTAR_EVERY, "table": table,
            "rules": {"win": WIN, "loss": LOSS, "held": HELD, "arena": pet.ARENA_LEAGUE_MAX, "per_point": PER_POINT,
                      "stone_every": STONE_EVERY, "nectar_every": NECTAR_EVERY}}


def _who(con: sqlite3.Connection, uid: int, people: dict) -> str:
    p = feed._person(con, uid, people)
    return f"@{p['handle']}" if p.get("handle") else p.get("name") or "alguém"


def settle(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """O prêmio dos dias que passaram e ainda não pagaram (até `BACK` dias), uma vez por dia da conta, no bichinho vivo dela
    (as moedas no bolso dele, o pó, a pedra e o néctar na conta), com uma linha no diário."""
    uid = row["user_id"]
    today = datetime.fromtimestamp(now).date()
    first = max(date.fromordinal(_mat(con, uid, PAID_KEY) + 1) if _mat(con, uid, PAID_KEY) else date.min,
                datetime.fromtimestamp(START).date(), today - timedelta(days=BACK))
    if first >= today:
        return False
    state.pop("league", None)  # a semana guardada da liga de antes: a semanal nunca pagou, e não paga mais
    _set_mat(con, uid, PAID_KEY, (today - timedelta(days=1)).toordinal())
    coins = po = full = stones = nectar = 0
    trophies: list = []
    shown: list = []  # cada dia, para o prêmio na Arena (`petchest.league`)
    days = full_days(con, uid)
    d = first
    while d < today:
        s = datetime.combine(d, datetime.min.time()).timestamp()
        day = points(con, s, s + 86400, {uid}).get(uid, {})
        got = prize(day.get("duel", 0), day.get("arena", 0), day.get("arena_full", 0))
        coins, po = coins + got["coins"], po + got["po"]
        champ = pet.arena_champions(con, s, s + 86400).get(uid)
        if champ:  # o campeão da Arena do dia: o troféu da conta
            trophies.append((d, champ))
        if got["full"]:
            full += 1
            days += 1
            stones += days % STONE_EVERY == 0
            nectar += days % NECTAR_EVERY == 0
        if got["coins"] or champ:
            shown.append({"day": d.strftime("%d/%m"), "coins": got["coins"], "arena": day.get("arena", 0),
                          "duel": min(CAP, day.get("duel", 0)), "full": bool(got["full"])})
        d += timedelta(days=1)
    titles: list = []
    if trophies:
        total = pet.arena_trophies(con, uid) + len(trophies)
        _set_mat(con, uid, pet.TROPHY_KEY, total)
        people: dict = {}
        for d_, c in trophies:
            names = [_who(con, u, people) for u in c["beat"]]
            beat = pet._names(names)
            titles.append({"day": d_.strftime("%d/%m"), "pontos": c["pontos"], "beat": names})
            pet._event(con, row, "battle", f"A conta foi a campeã da Arena em {d_.strftime('%d/%m')}, com {c['pontos']} pontos, à frente de "
                                           f"{beat}: mais um troféu (são {total}). No dia seguinte, a defesa anda mais depressa, para"
                                           " {} e para quem defende junto.".format(row["name"]), now)
        last = titles[-1]  # o título é raro e chega de madrugada: o aviso no sino, para a pessoa saber que tem a taça para abrir
        notify.add(con, uid, "pet", f"Sua conta foi a campeã da Arena em {last['day']}, com {last['pontos']} pontos: a taça e o prêmio da liga"
                                    " estão na Arena, para abrir.", link="#/inicio/bichinho")
    if coins or titles:  # o prêmio fica na Arena até a pessoa abrir: o que entrou e por quê (o bolso já recebeu)
        petchest.league(con, uid, now, {"coins": coins, "mats": {k: v for k, v in (("po", po), ("pedra", stones), ("nectar", nectar)) if v},
                                        "days": shown, "trophies": titles, "streak": days if full else 0})
    if not coins:
        return True
    _set_mat(con, uid, DAYS_KEY, days)
    state["coins"] += coins
    petgear.flow(con, uid, "moedas", coins, "liga")
    petgear.give(con, uid, "po", po, "liga")
    if stones:
        petgear.give(con, uid, "pedra", stones, "liga")
    if nectar:
        petgear.give(con, uid, "nectar", nectar, "liga")
    parts = [f"{coins} moedas", f"{po} de pó de forja"] + ([f"{stones} pedra{'s' if stones > 1 else ''} de proteção"] if stones else []) \
        + ([f"{nectar} néctar{'es' if nectar > 1 else ''} dourado{'s' if nectar > 1 else ''}"] if nectar else [])
    full_text = f" {full} dia{'s' if full > 1 else ''} cheio{'s' if full > 1 else ''} (são {days} na conta)." if full else ""
    pet._event(con, row, "fight", f"A liga pagou o dia: {pet._names(parts)}.{full_text}", now)
    return True
