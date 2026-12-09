"""A régua da Noite da Arena (09/12/2026, o pedido do dono: "um evento de Arena por semana [...] pra que seja atrativo
todos colocarem seus principais na arena"). Lê o banco só para ler (`mode=ro`) e mede, sem mexer no jogo:

- **o uso de hoje:** quem lutou na Arena nos últimos dias, o ativo (o principal) ou um morador, e quantos ciclos;
- **a Noite simulada:** os ativos de hoje de cada conta (nível 5 ou mais), todos na Arena ao mesmo tempo, nos grupos que
  o jogo forma (até `petarena.MAX`, um por conta), por `--ciclos` ciclos da arena contínua de verdade (`petarena.brawl`
  com a volta, a areia que fecha e os pontos de `petarena.score`). Mostra os pontos de cada conta, a parte (os pontos
  sobre os do 1º do grupo, a régua do prêmio) e o que cada conta levaria em cada regra (`RULES`);
- **o custo:** as moedas que a defesa daria ao ativo nas horas da Noite (a média por hora dos últimos 7 dias, `pet_flow`),
  contra o prêmio. A Noite cai fora das janelas do chefão de evento, então ele não entra no custo.

O modelo: todas as contas se veem (as de hoje têm perfil público; a regra do jogo agrupa só quem se vê); a semente de
cada ciclo é fixa; a rede não aprende entre os ciclos; ninguém sai no meio. O lendário é um por Noite e aparece como a
chance de cada conta (o peso dos ciclos lutados, ou dos pontos).

    uv run python scripts/bichinho_arena_noite.py                 # data/cardline.db, 20 ciclos simulados
    uv run python scripts/bichinho_arena_noite.py --ciclos 40     # a Noite inteira (2 h), mais devagar
    uv run python scripts/bichinho_arena_noite.py --uso-dias 14
    uv run python scripts/bichinho_arena_noite.py --minimo --ciclos 6   # a soma dos pontos da Noite com 2, 3, ... contas
    uv run python scripts/bichinho_arena_noite.py --premio             # o prêmio de antes e o de agora, contra a defesa

`--minimo` (09/12/2026, a decisão do dono: "uma Noite cheia dá lendário, uma com 2 ou 3 contas não"): simula a Noite com as
contas mais fortes, as mais fracas e as do meio, em salas de 2 a todas, e mostra a soma dos pontos de uma Noite inteira (os
ciclos simulados levados aos 40) contra o `petnoite.LEGEND_MIN`. `--premio`: a tabela de antes (a parte só) e de agora (o
piso de `petnoite.FLOOR` vezes a defesa de 2 h da conta), por conta e no total da semana.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from cardline import pet, petarena, petgear, petlair, petnoite  # noqa: E402

FULL = int(petnoite.STAY // pet.ROUND_EVERY)  # os ciclos de uma Noite inteira

# As regras comparadas: o que a parte paga e quem leva o lendário. "hoje" é a Arena sem a Noite (só a liga).
RULES = {
    "A: placar + presença (a recomendada)": {"coins": True, "po": True, "legend": "ciclos", "egg": False},
    "B: A + o ovo da Reunião pela presença": {"coins": True, "po": True, "legend": "ciclos", "egg": True},
    "C: o lendário para o 1º do placar": {"coins": True, "po": True, "legend": "primeiro", "egg": False},
}


def usage(con: sqlite3.Connection, days: int) -> None:
    print(f"\n== O uso da Arena nos últimos {days} dias: quem lutou por cada conta, o ativo ou um morador")
    since = time.time() - days * 86400
    actives = {r["id"] for r in con.execute(f"SELECT id FROM pets WHERE {pet.LIVE}")}
    per: dict[int, Counter] = defaultdict(Counter)
    for r in con.execute("SELECT json_extract(log, '$.pets') AS pets FROM pet_battles WHERE at >= ? AND json_extract(log, '$.cycle') = 1",
                         (pet._iso(since),)):
        for uid, pid in (json.loads(r["pets"]) if r["pets"] else {}).items():
            per[int(uid)]["ativo" if pid in actives else "morador"] += 1
    total = sum(sum(c.values()) for c in per.values())
    print(f"   {total} lutas de conta em ciclos; contas que lutaram: {len(per)}")
    for uid in sorted(per):
        c = per[uid]
        print(f"   conta {uid:>3}: ativo {c['ativo']:>5}  morador {c['morador']:>5}")


def fighters(con: sqlite3.Connection, now: float) -> list[tuple]:
    out = []
    for r in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY user_id"):
        st = pet._open(r, now)
        if pet.level_of(st["xp"]) >= 5:
            out.append((r, st, petgear.worn(con, r["id"])))
    return out


def night(people: list[tuple], cycles: int, now: float) -> list[dict]:
    """Os grupos de até `petarena.MAX` (na ordem das contas, como o primeiro grupo livre do jogo) e os pontos de cada um."""
    groups = [people[i:i + petarena.MAX] for i in range(0, len(people), petarena.MAX)]
    if len(groups) > 1 and len(groups[-1]) < 2:  # o que sobrou sozinho não luta: entra no grupo de antes (o jogo o deixaria esperando)
        groups[-2].extend(groups.pop())
    out = []
    for gi, group in enumerate(groups):
        pts = [Counter() for _ in group]
        for k in range(cycles):
            fs = [petarena.fighter(r, json.loads(json.dumps(st)), items, now) for r, st, items in group]
            side = petarena.pacts(fs, 30_000 + 97 * gi + k, None)
            winners, replay = petarena.brawl(fs, side, now, 30_000 + 97 * gi + k, limit=pet.ROUND_FIGHT, last=True, hunt=False, respawn=pet.RESPAWN)
            for i, c in enumerate(petarena.score(replay, side, winners[0])):
                pts[i] += Counter({a: v for a, v in c.items() if a != "pontos"})
        for i, (r, st, _) in enumerate(group):
            total = sum(petarena.POINTS[a] * v for a, v in pts[i].items())
            out.append({"group": gi, "user": r["user_id"], "name": r["name"], "level": pet.level_of(st["xp"]), "pontos": total, "ciclos": cycles})
    top = max(o["pontos"] for o in out) or 1  # a parte é sobre o 1º da Noite inteira, como no jogo (`petnoite.standing`)
    for o in out:
        o["parte"] = o["pontos"] / top
    return out


def defense_hour(con: sqlite3.Connection, user_id: int) -> float:
    """As moedas que a defesa deu à conta por hora nos últimos 7 dias (`pet_flow`, a origem `defesa`). A Noite fica fora das
    janelas do chefão de evento (`petdefense.boss_at`), então o chefão não entra no custo."""
    r = con.execute("SELECT COALESCE(SUM(gain), 0) FROM pet_flow WHERE user_id = ? AND res = 'moedas' AND src = 'defesa'"
                    " AND day >= date('now', '-7 day')", (user_id,)).fetchone()
    return r[0] / (7 * 24)


def report(con: sqlite3.Connection, rows: list[dict], cycles: int, hours: float) -> None:
    print(f"\n== A Noite simulada: {cycles} ciclos por grupo (a Noite tem {FULL} ciclos em {hours:g} h)")
    print(f"   {'conta':>5} {'nome':<12} {'nív':>4} {'grp':>3} {'pts/c':>7} {'parte':>6}")
    for o in sorted(rows, key=lambda o: (o["group"], -o["pontos"])):
        print(f"   {o['user']:>5} {o['name']:<12} {o['level']:>4} {o['group']:>3} {o['pontos'] / o['ciclos']:>7.1f} {o['parte']:>6.0%}")
    total_c = sum(FULL for _ in rows)
    total_p = sum(o["pontos"] for o in rows) or 1
    for label, rule in RULES.items():
        print(f"\n   -- {label}")
        print(f"   {'conta':>5} {'moedas':>7} {'pó':>6} {'pedra':>5} {'ovo':>5} {'lendário':>8} | {'a defesa daria':>17}")
        for o in sorted(rows, key=lambda o: -o["parte"]):
            best = con.execute("SELECT MAX(best) FROM pet_defense WHERE user_id = ?", (o["user"],)).fetchone()[0] or 1
            prize = petnoite.prize(o["parte"], petlair.tier_at(best))
            if rule["legend"] == "ciclos":
                legend = FULL / total_c
            else:
                legend = 1.0 if o["parte"] == 1 and o["group"] == 0 else 0.0
            egg = 1.0 if rule["egg"] else 0.0
            cost = defense_hour(con, o["user"]) * hours
            print(f"   {o['user']:>5} {prize['coins']:>7} {prize['po']:>6} {prize['pedra']:>5} {egg:>5.0%} {legend:>8.0%} |"
                  f" {cost:>10.0f} moedas")
        _ = total_p


def minimum(con: sqlite3.Connection, people: list[tuple], cycles: int, now: float) -> None:
    """A soma dos pontos de uma Noite inteira com salas de n contas: as n mais fortes, as n mais fracas e n do meio."""
    ranked = sorted(people, key=lambda p: -pet.level_of(p[1]["xp"]))
    print(f"\n== O mínimo do lendário: a soma dos pontos de uma Noite inteira ({FULL} ciclos; {cycles} simulados por sala)")
    print(f"   petnoite.LEGEND_MIN = {petnoite.LEGEND_MIN}")
    print(f"   {'contas':>6} {'quais':<10} {'soma':>8}  {'ids'}")
    for n in range(2, len(ranked) + 1):
        picks = {"fortes": ranked[:n], "fracas": ranked[-n:], "meio": ranked[(len(ranked) - n) // 2:(len(ranked) - n) // 2 + n]}
        seen = set()
        for label, group in picks.items():
            ids = tuple(sorted(r["user_id"] for r, _, _ in group))
            if ids in seen:
                continue
            seen.add(ids)
            rows = night(group, cycles, now)
            total = sum(o["pontos"] for o in rows) * FULL / cycles
            mark = "lendário" if total >= petnoite.LEGEND_MIN else "normal"
            print(f"   {n:>6} {label:<10} {total:>8.0f}  {','.join(map(str, ids))}  -> {mark}")


def prizes(con: sqlite3.Connection, rows: list[dict], hours: float) -> None:
    """O prêmio de antes (só a parte) e o de agora (com o piso da defesa), por conta e no total da semana."""
    print(f"\n== O prêmio do baú: antes e agora (o piso: {petnoite.FLOOR:g} vez as {hours:g} h de defesa da conta)")
    print(f"   {'conta':>5} {'parte':>6} | {'defesa 2h':>9} | {'antes moedas':>12} {'pó':>5} | {'agora moedas':>12} {'pó':>5} | {'saldo antes':>11} {'agora':>7}")
    tot = Counter()
    for o in sorted(rows, key=lambda o: -o["parte"]):
        best = con.execute("SELECT MAX(best) FROM pet_defense WHERE user_id = ?", (o["user"],)).fetchone()[0] or 1
        grade = petlair.tier_at(best)
        cost = defense_hour(con, o["user"]) * hours
        old = petnoite.prize(o["parte"], grade)
        new = petnoite.prize(o["parte"], grade, cost)
        tot.update({"defesa": cost, "m0": old["coins"], "p0": old["po"], "m1": new["coins"], "p1": new["po"]})
        print(f"   {o['user']:>5} {o['parte']:>6.0%} | {cost:>9.0f} | {old['coins']:>12} {old['po']:>5} | {new['coins']:>12} {new['po']:>5} |"
              f" {old['coins'] - cost:>11.0f} {new['coins'] - cost:>7.0f}")
    print(f"   {'total':>5} {'':>6} | {tot['defesa']:>9.0f} | {tot['m0']:>12} {tot['p0']:>5} | {tot['m1']:>12} {tot['p1']:>5} |"
          f" {tot['m0'] - tot['defesa']:>11.0f} {tot['m1'] - tot['defesa']:>7.0f}")
    week = con.execute("SELECT COALESCE(SUM(CASE WHEN res = 'moedas' THEN gain END), 0), COALESCE(SUM(CASE WHEN res = 'po' THEN gain END), 0)"
                       " FROM pet_flow WHERE day >= date('now', '-7 day')").fetchone()
    print(f"   a semana de todas as contas (pet_flow): {week[0]:.0f} moedas e {week[1]:.0f} de pó; a Noite agora soma"
          f" {tot['m1'] / max(week[0], 1):.2%} das moedas e {tot['p1'] / max(week[1], 1):.2%} do pó (antes, {tot['m0'] / max(week[0], 1):.2%}"
          f" e {tot['p0'] / max(week[1], 1):.2%})")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("banco", nargs="?", default="data/cardline.db")
    ap.add_argument("--ciclos", type=int, default=20)
    ap.add_argument("--uso-dias", type=int, default=7)
    ap.add_argument("--minimo", action="store_true", help="a soma dos pontos da Noite com 2, 3, ... contas (o mínimo do lendário)")
    ap.add_argument("--premio", action="store_true", help="o prêmio de antes e o de agora, por conta e na semana")
    a = ap.parse_args()
    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    people = fighters(con, now)
    if a.minimo:
        minimum(con, people, a.ciclos, now)
        return
    rows = night(people, a.ciclos, now)
    if a.premio:
        prizes(con, rows, petnoite.STAY / 3600)
        return
    usage(con, a.uso_dias)
    report(con, rows, a.ciclos, petnoite.STAY / 3600)


if __name__ == "__main__":
    main()
