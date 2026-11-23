"""A liga semanal da arena (17/11/2026): cada semana (de segunda a domingo) as lutas valem pontos, e a tabela é entre quem
se vê (as contas que a pessoa pode ver, como na Turma).

- **Os pontos:** quem desafia ganha `WIN` se vence e `LOSS` se perde (lutar conta); quem é desafiado ganha `HELD` se
  segura. O limite de lutas do dia (`pet.BATTLES_DAY`) é o teto da semana.
- **A rodada da arena** (`pet.arena_round`, 19/11/2026): o primeiro título de campeão do dia vale `ROUND`; as outras
  rodadas do dia e quem não venceu não pontuam (a rodada sai sozinha a cada poucos minutos: valer mais viraria o farm da liga).
- **As divisões** (`DIVISIONS`) são por pontos, não por posição: ninguém perde a divisão porque o amigo jogou mais, e a
  tabela entre quem se vê não paga duas vezes a mesma luta.
- **O prêmio** da divisão da semana que passou chega na primeira vez que a pessoa abre o bichinho na semana seguinte
  (`settle`), uma vez só. As semanas antes de `START` não pagam (a liga não existia).
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta

from . import auth, feed, pet, petgear

WIN, LOSS, HELD, ROUND = 3, 1, 1, 1
DIVISIONS = (("diamante", "Diamante", 90), ("ouro", "Ouro", 60), ("prata", "Prata", 30), ("bronze", "Bronze", 10))
PRIZES = {"bronze": {"coins": 60}, "prata": {"coins": 150, "po": 20}, "ouro": {"coins": 300, "po": 50, "pedra": 1},
          "diamante": {"coins": 500, "po": 100, "pedra": 2, "nectar": 1}}  # o néctar (17/11/2026): uma das fontes raras dele
START = datetime(2026, 11, 23).timestamp()  # a primeira semana da liga (a mesma segunda da temporada 1)
TABLE = 20  # quantos a tabela mostra


def bounds(now: float) -> tuple[float, float]:
    """O começo (segunda, meia-noite) e o fim da semana de agora."""
    day = datetime.fromtimestamp(now).date()
    start = datetime.combine(day - timedelta(days=day.weekday()), datetime.min.time())
    return start.timestamp(), (start + timedelta(days=7)).timestamp()


def week(now: float) -> str:
    y, w, _ = datetime.fromtimestamp(now).isocalendar()
    return f"{y}-{w:02d}"


def division(points: int) -> tuple[str, str] | None:
    return next(((k, label) for k, label, need in DIVISIONS if points >= need), None)


def points(con: sqlite3.Connection, start: float, end: float, users: set[int] | None = None) -> dict[int, dict]:
    """Os pontos de cada conta entre `start` e `end` (as vitórias, as derrotas e as defesas seguradas)."""
    a, b = pet._iso(start), pet._iso(end)
    out: dict[int, dict] = {}
    for r in con.execute("SELECT a_user, b_user, winner, json_extract(log, '$.revenge') AS rev, json_extract(log, '$.paid') AS paid"
                         " FROM pet_battles WHERE at >= ? AND at < ?", (a, b)):
        me = out.setdefault(r["a_user"], {"points": 0, "wins": 0, "losses": 0, "held": 0, "rounds": 0})
        if r["winner"] == "r":  # a rodada: o campeão é o `a`, e só o primeiro título do dia paga
            if r["paid"]:
                me["points"] += ROUND
                me["rounds"] += 1
        elif r["winner"] == "a":
            me["points"] += WIN * (2 if r["rev"] else 1)  # a revanche vencida vale o dobro (17/11/2026)
            me["wins"] += 1
        else:
            me["points"] += LOSS
            me["losses"] += 1
            them = out.setdefault(r["b_user"], {"points": 0, "wins": 0, "losses": 0, "held": 0, "rounds": 0})
            them["points"] += HELD
            them["held"] += 1
    return {k: v for k, v in out.items() if users is None or k in users}


def prize_text(key: str) -> str:
    p = PRIZES[key]
    parts = [f"{p['coins']} moedas"] + ([f"{p['po']} de pó de forja"] if p.get("po") else []) \
        + ([f"{p['pedra']} pedra{'s' if p['pedra'] > 1 else ''} de proteção"] if p.get("pedra") else []) \
        + (["um néctar dourado"] if p.get("nectar") else [])
    return pet._names(parts)


def view(con: sqlite3.Connection, viewer: auth.User, now: float) -> dict:
    """A liga para a página: a semana, quanto falta, os pontos e a divisão de quem olha e a tabela entre quem se vê."""
    start, end = bounds(now)
    seen = feed.visible(con, viewer) | {viewer.id}
    pts = points(con, start, end, seen)
    mine = pts.get(viewer.id, {"points": 0, "wins": 0, "losses": 0, "held": 0, "rounds": 0})
    div = division(mine["points"])
    nxt = next(((label, need) for k, label, need in reversed(DIVISIONS) if need > mine["points"]), None)
    people: dict = {}
    names = {r["user_id"]: r["name"] for r in con.execute(
        f"SELECT user_id, name FROM pets WHERE {pet.LIVE} AND user_id IN ({','.join('?' * len(pts))})", tuple(pts))} if pts else {}
    table = [{"owner": feed._person(con, uid, people), "pet": names.get(uid), "me": uid == viewer.id, **v,
              "division": (division(v["points"]) or (None, None))[1]}
             for uid, v in sorted(pts.items(), key=lambda kv: (-kv[1]["points"], -kv[1]["wins"], kv[0]))][:TABLE]
    return {"week": week(now), "ends": end, "points": mine["points"], "wins": mine["wins"], "losses": mine["losses"], "held": mine["held"], "rounds": mine["rounds"],
            "division": div[1] if div else None, "next": {"label": nxt[0], "need": nxt[1] - mine["points"]} if nxt else None,
            "table": table, "rules": {"win": WIN, "loss": LOSS, "held": HELD, "round": ROUND},
            "divisions": [{"label": label, "need": need, "prize": prize_text(k)} for k, label, need in reversed(DIVISIONS)]}


def settle(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """O prêmio da divisão da semana que passou, uma vez só, no bichinho vivo da conta (com a linha no diário)."""
    start, _ = bounds(now)
    last = week(start - 3600)
    if state.get("league") == last:
        return False
    state["league"] = last
    prev_start, prev_end = bounds(start - 3600)
    if prev_start < START:
        return True
    mine = points(con, prev_start, prev_end, {row["user_id"]}).get(row["user_id"])
    div = division(mine["points"]) if mine else None
    if div:
        p = PRIZES[div[0]]
        state["coins"] += p["coins"]
        petgear.flow(con, row["user_id"], "moedas", p["coins"], "liga")
        if p.get("po"):
            petgear.give(con, row["user_id"], "po", p["po"], "liga")
        if p.get("pedra"):
            petgear.give(con, row["user_id"], "pedra", p["pedra"])
        if p.get("nectar"):
            petgear.give(con, row["user_id"], "nectar", p["nectar"])
        pet._event(con, row, "fight", f"A liga da semana fechou: {row['name']} ficou no {div[1]}, com {mine['points']} pontos. "
                                      f"Ganhou {prize_text(div[0])}.", now)
    return True
