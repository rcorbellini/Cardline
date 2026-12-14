"""A medida do Berrante do rancho (o pedido do dono, 09/12/2026): os moradores da conta ajudando no chefão de evento.

Lê o banco só para ler (`mode=ro`). Para cada conta com moradores, compara o golpe de cada morador com o do ativo na luta
nivelada do evento (`petdefense.fighter` com `ctx="evento"`: o golpe vezes a cadência, sem os combos), e calcula os pontos
da conta numa rodada do chefão de evento com N bichinhos de outras contas no lugar, em três regras:

- `soma`: o morador soma no dano da conta, como mais um bichinho dela (a conta côncava é uma só, e ele entra no N);
- `parte`: o morador conta como uma parte própria, igual a um amigo chamado (a conta côncava dele, e ele entra no N);
- `fora`: a parte própria, mas fora do N da regra da multidão (não dilui a parte de ninguém).

O modelo: os outros bichinhos do lugar valem 1 (o golpe de um ativo igual ao da conta); os pontos são `free_points` (o
expoente da luta solta) vezes `crowd_k`; o morador dormindo não vem (a prévia mostraria isso). Ficam de fora os combos,
o poder, os momentos do chefão e o tanque.

    uv run python scripts/bichinho_berrante_rancho.py [--max 3] [--outros 0 3 6]
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cardline import pet, petdefense, petgear, petranch, petreunion  # noqa: E402

EXP = petdefense.FREE_EXPONENT


def strength(con, row, owner: bool, now: float) -> float:
    f = petreunion.brawler(row, pet._stored(row, now), petgear.worn(con, row["id"]), now, "vulcao", level=True)  # o nivelado do evento
    return petreunion.dps(f)


def points(me: float, res: list[float], others: int, rule: str) -> tuple[float, float]:
    """Os pontos da conta e os de cada outro bichinho, numa rodada, com os moradores `res` (relativos ao ativo)."""
    n = 1 + others + (0 if rule == "fora" else len(res))
    k = petdefense.crowd_k(n)
    if rule == "soma":
        mine = (me + sum(res)) ** EXP
    else:
        mine = me ** EXP + sum(r ** EXP for r in res if r > 0)
    return mine * k, k


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--max", type=int, default=3, help="quantos moradores o berrante leva (os mais fortes)")
    ap.add_argument("--outros", type=int, nargs="+", default=[0, 3, 6], help="quantos bichinhos de outras contas estão no lugar")
    ap.add_argument("--db", default="data/cardline.db")
    args = ap.parse_args()
    con = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    print(f"Moradores no chefão de evento (nivelado), até {args.max} por chamado. Força = golpe × cadência, relativa ao ativo.\n")
    for active in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY user_id").fetchall():
        rows = petranch.residents(con, active["user_id"])
        if not rows:
            continue
        me = strength(con, active, True, now)
        if me <= 0:
            continue
        rel = sorted((s for s in (strength(con, r, False, now) / me for r in rows) if s > 0), reverse=True)[:args.max]
        if not rel:
            print(f"conta {active['user_id']}: nenhum morador acordado\n")
            continue
        print(f"conta {active['user_id']}: moradores {', '.join(f'{r:.2f}' for r in rel)}")
        print("   outros | sozinho | soma: conta, cada outro, time | parte: conta, cada outro, time | fora: conta, cada outro, time")
        for others in args.outros:
            base, k0 = points(1.0, [], others, "soma")
            line = f"   {others:>6} | {base:7.2f} |"
            team0 = base + others * k0
            for rule in ("soma", "parte", "fora"):
                p, k = points(1.0, rel, others, rule)
                o = f"{(k / k0 - 1) * 100:+4.0f}%" if others else "    —"
                line += f" {(p / base - 1) * 100:+5.0f}%, {o}, {((p + others * k) / team0 - 1) * 100:+4.0f}% |"
            print(line)
        print()


if __name__ == "__main__":
    main()
