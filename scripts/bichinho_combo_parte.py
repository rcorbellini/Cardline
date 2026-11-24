"""A parte de cada um no chefão de evento (a sugestão #13 da caixa, docs/bichinho-sugestoes/13-combo-parte.md).

Hoje cada conta simula o time inteiro (o bichinho dela e até `HELPERS` das contas que ela vê no lugar) e grava no chefão o
dano do time todo: os golpes e os poderes de todo mundo (a `SOLO_K`) e cada combo inteiro. Duas contas lado a lado gravam
quase o mesmo dano, seja qual for a força de cada uma, e o chefão sente o time uma vez por conta.

Aqui se junta bichinhos de verdade em pares e trios, no mesmo lugar, contra o chefão do lugar (a fase 1, sem as mecânicas
da semana), e se mede numa rodada:

- **a parte de hoje:** o dano que cada conta grava (o do time) sobre a soma do que as contas gravam;
- **a parte justa:** o golpe e o poder que saíram do posto dele, mais a fatia dele em cada combo, pelo estouro de quem
  soltou junto (`splash`, a mesma soma que faz o combo);
- **o chefão:** o que ele perde por rodada hoje (o time vezes as contas) e com a parte justa (o time uma vez).

    uv run python scripts/bichinho_combo_parte.py                 # os pares e trios dos ativos de nível 30 para cima
    uv run python scripts/bichinho_combo_parte.py --lugar vulcao --nivel-min 60

Abre o banco só para ler (`mode=ro`). O bichinho aparece pelo número, nunca pelo nome do dono.
"""

from __future__ import annotations

import argparse
import copy
import itertools
import random
import sqlite3
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petdefense, petgear  # noqa: E402


def parts(place: str, team: list[dict]) -> tuple[list[float], float]:
    """O que saiu de cada posto numa rodada no chefão (já com a `SOLO_K` e a fraqueza dele), e o dano do time."""
    spec = petdefense.BOSSES[place]
    ev = {"skill": spec["skill"], "key": spec["key"], "phase": 1, "element": spec.get("element")}
    res = petdefense.simulate(place, 1, team, record=True, event=ev, siege=True)
    boss = {t["id"] for t in res["tracks"] if t["event"]}
    own = [0.0] * len(team)
    for s in res["shots"]:
        if s[2] in boss and s[4] != 5:
            own[s[1]] += s[3] * petdefense.SOLO_K
    for _, group, _, key, _, _, boom in res["combos_log"]:
        boom *= petdefense.weakness(spec.get("element"), key)
        total = sum(team[j]["splash"] for j in group) or 1.0
        for j in group:
            own[j] += boom * team[j]["splash"] / total
    whole = res["solo_dmg"] * petdefense.SOLO_K + sum(v * petdefense.weakness(spec.get("element"), k) for k, v in res["combo_by"].items())
    return own, whole


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--banco", default="data/cardline.db")
    ap.add_argument("--lugar", default="praca")
    ap.add_argument("--nivel-min", type=int, default=30)
    ap.add_argument("--max", type=int, default=10, help="os mais altos, para não explodir os pares")
    ap.add_argument("--trios", type=int, default=30, help="quantos trios sortear")
    a = ap.parse_args()
    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    pool = []
    for row in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE}").fetchall():
        state = pet._open(row, now)
        if state.get("dead") or row["place"] in (None, "rancho"):
            continue
        lvl = pet.level_of(state.get("xp", 0))
        if lvl < a.nivel_min:
            continue
        state = copy.deepcopy(state)
        state["sleep_until"] = 0.0
        state.pop("trip", None)
        f = petdefense.fighter(row, state, petgear.worn(con, row["id"]), now, True, a.lugar, "pvm")
        pool.append((row["id"], row["user_id"], lvl, f))
    print(f"{len(pool)} bichinhos de nível {a.nivel_min}+ no {petdefense.OF.get(a.lugar, a.lugar)}\n")
    pool.sort(key=lambda p: -p[2])
    pool = pool[:a.max]
    teams = list(itertools.combinations(pool, 2))
    trios = list(itertools.combinations(pool, 3))
    random.Random(13).shuffle(trios)
    teams += trios[:a.trios]
    head = f"{'time (nível)':<22} {'dano×ritmo':<22} {'parte hoje':<18} {'parte justa':<18} {'chefão hoje/justo':>17}"
    print(head)
    print("-" * len(head))
    gaps, ratios = [], defaultdict(list)
    for t in teams:
        if len({u for _, u, _, _ in t}) < len(t):
            continue
        team = []
        for k, (_, _, _, f) in enumerate(t):
            g = dict(f, owner=(k == 0))
            team.append(g)
        own, whole = parts(a.lugar, team)
        n = len(t)
        today = [1 / n] * n  # cada conta grava o time inteiro: a mesma parte
        fair_sum = sum(own) or 1.0
        fair = [o / fair_sum for o in own]
        power = [f["dmg"] * f["rate"] for *_, f in t]
        gaps.append(max(abs(x - y) for x, y in zip(today, fair)))
        ratios[n].append(n * whole / (fair_sum or 1.0))
        print(f"{' + '.join(f'#{i}({lv})' for i, _, lv, _ in t):<22} {' / '.join(f'{p:.0e}' for p in power):<22} "
              f"{' / '.join(f'{x:.0%}' for x in today):<18} {' / '.join(f'{x:.0%}' for x in fair):<18} {n * whole / fair_sum:>16.1f}x")
    if gaps:
        print(f"\no maior desvio entre a parte de hoje e a justa, na mediana dos times: {statistics.median(gaps):.0%}")
    for n, r in sorted(ratios.items()):
        print(f"com {n} contas, o chefão perde hoje {statistics.median(r):.1f}x o que perderia com a parte justa (a mediana)")


if __name__ == "__main__":
    main()
