"""Os chefões de cada bichinho: o maior grau do covil (`petlair`) que ele vence sozinho em cada chefão, pela luta de
verdade (`petlair.fight`), com as mecânicas desta semana e sem elas, ao lado do muro da defesa daquele lugar.

    uv run python scripts/bichinho_chefoes.py                      # os bichinhos ativos de nível 30 para cima
    uv run python scripts/bichinho_chefoes.py --bichinho 12 --lugares pico,vulcao

Abre o banco só para ler (`mode=ro`). O bichinho aparece pelo número, nunca pelo nome do dono. Ele luta acordado e
sozinho (os amigos no lugar ficam de fora), com os efeitos de chefão dos únicos (`ctx="pvm"`, como no covil).

Como ler: o grau T do covil é o chefão com a força do nível de defesa `petlair.LEVELS[T]`, com a vida fixa
(`petlair.tier_hp`). "0" quer dizer que nem o grau I sai. O muro do lugar vem de `scripts/bichinho_muro.py`.
"""

from __future__ import annotations

import argparse
import copy
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petdefense, petgear, petlair  # noqa: E402


def best_tier(place: str, f: dict, aff: dict) -> int:
    best = 0
    for tier in range(1, petlair.TIERS + 1):
        if not petlair.fight(place, tier, [copy.deepcopy(f)], aff)["won"]:
            break
        best = tier
    return best


def beyond(place: str, f: dict, aff: dict) -> int:
    """O maior nível de defesa equivalente de um chefão do covil que ele vence (de 50 em 50, até 5.000): a régua dos
    graus além do X."""
    old = petlair.LEVELS
    try:
        best = 0
        for lv in range(old[-1], 5001, 50):
            petlair.LEVELS = (*old, lv)
            if not petlair.fight(place, len(old), [copy.deepcopy(f)], aff)["won"]:
                break
            best = lv
        return best
    finally:
        petlair.LEVELS = old


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--banco", default="data/cardline.db")
    p.add_argument("--bichinho", type=int)
    p.add_argument("--lugares", default="praca,vulcao,pico,geleira,abismo")
    p.add_argument("--nivel-min", type=int, default=30)
    p.add_argument("--alem", action="store_true", help="além do X: o maior nível de defesa equivalente que ele vence (graus de 50 em 50)")
    a = p.parse_args()
    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    rows = ([con.execute("SELECT * FROM pets WHERE id = ?", (a.bichinho,)).fetchone()] if a.bichinho
            else con.execute(f"SELECT * FROM pets WHERE {pet.LIVE}").fetchall())
    places = a.lugares.split(",")
    week = petlair.affixes(now)
    calm = {"keys": [], "element": None} | {k: v for k, v in week.items() if k not in ("keys",)}
    calm["keys"] = []
    print(f"mecânicas da semana: {', '.join(petlair.AFFIXES[k]['label'] for k in week['keys'])}")
    print(f"{'bichinho':>9} {'nível':>5}  " + "  ".join(f"{p_:>16}" for p_ in places))
    for row in rows:
        state = pet._open(row, now)
        lvl = pet.level_of(state.get("xp", 0))
        if lvl < a.nivel_min and not a.bichinho:
            continue
        state = copy.deepcopy(state)
        state["sleep_until"] = 0.0
        state.pop("trip", None)
        items = petgear.worn(con, row["id"])
        cells = []
        for place in places:
            f = petdefense._essence(con, [petdefense.fighter(row, state, items, now, True, place, "pvm")], now)[0]
            cells.append(f"nível {beyond(place, f, week)}" if a.alem else f"{best_tier(place, f, week)} (sem mec. {best_tier(place, f, calm)})")
        print(f"{'#' + str(row['id']):>9} {lvl:>5}  " + "  ".join(f"{c:>16}" for c in cells))
    print("\nos graus equivalem aos níveis de defesa:", dict(zip(range(1, petlair.TIERS + 1), petlair.LEVELS[1:])))


if __name__ == "__main__":
    main()
