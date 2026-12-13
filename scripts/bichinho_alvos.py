"""Compara a escolha de alvo nas mesmas levas, com e sem a reação aos bloqueios da sugestão #54.

Informe os IDs dos bichinhos e um intervalo de níveis. A ficha é a atual, acordada na hora da execução.
O banco é aberto só para ler. Os bloqueios contam acertos em protegidos, inclusive os secundários do poder.

    uv run python scripts/bichinho_alvos.py dunas 1470 1476 ID [ID_OUTRO]
"""

from __future__ import annotations

import argparse
import sqlite3
import time
from collections import Counter
from pathlib import Path

from bichinho_muro import fighter
from cardline import pet, petdefense, petgear


def measure(place: str, levels: range, fighters: list[dict]) -> Counter:
    totals = Counter()
    for level in levels:
        result = petdefense.simulate(place, level, fighters, record=True, seed=f"regua-alvo:{place}:{level}:{len(fighters)}")
        totals.update(vitorias=int(result["passed"]), abates=result["kills"], restantes=result["leaks"],
                      combos=sum(result["combos"].values()))
        protected = {m["id"]: m["immune"] for m in result["tracks"] if m["immune"]}
        for shot in result["shots"]:
            _, post, target, _, kind, *detail = shot
            if kind == 10 and 0 <= post < len(fighters) and target in protected and protected[target] == fighters[post]["element"]:
                if detail[0] in (0, 1):
                    totals["golpes_bloqueados"] += 1
                elif detail[0] == 2:
                    totals["poderes_bloqueados"] += 1
    return totals


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("lugar", choices=petdefense.OF)
    parser.add_argument("primeiro", type=int)
    parser.add_argument("ultimo", type=int)
    parser.add_argument("bichinhos", type=int, nargs="+")
    parser.add_argument("--banco", type=Path, default=Path("data/cardline.db"))
    args = parser.parse_args()
    if args.primeiro < 1 or args.ultimo < args.primeiro:
        parser.error("Informe os níveis em ordem, começando de 1 ou mais.")
    now = time.time()
    fighters = []
    with sqlite3.connect(f"{args.banco.resolve().as_uri()}?mode=ro", uri=True) as con:
        con.row_factory = sqlite3.Row
        for pid in args.bichinhos:
            row = con.execute("SELECT * FROM pets WHERE id = ?", (pid,)).fetchone()
            if row is None:
                parser.error(f"Bichinho {pid} não encontrado.")
            card = fighter(row, pet._stored(row, now), petgear.worn(con, pid), now, args.lugar)
            fighters.append(dict(card, owner=not fighters, lives=card["lives"] if not fighters else 0))
    levels = range(args.primeiro, args.ultimo + 1)
    before = measure(args.lugar, levels, [dict(f, retarget_tries=0) for f in fighters])
    after = measure(args.lugar, levels, fighters)
    print(f"{args.lugar}, {len(levels)} rodadas, {len(fighters)} bichinho(s)")
    for key in ("vitorias", "abates", "restantes", "combos", "golpes_bloqueados", "poderes_bloqueados"):
        print(f"{key:<20} {before[key]:>8} → {after[key]}")


if __name__ == "__main__":
    main()
