"""Estima a duração do chefe final da Grande Ruptura com o motor da luta solta.

    uv run python scripts/bichinho_ruptura_chefes.py --tamanhos 1 4 5 8 9

O banco abre só para ler. A saída mostra apenas tempos por mapa e tamanho da sala.
"""

from __future__ import annotations

import argparse
import math
import sqlite3
import sys
from copy import deepcopy
from pathlib import Path
from random import Random
from statistics import median

from bichinho_grande_ruptura import ROOT, WHEN

PILOT_HP = {"praca": 17.5, "bosque": 24.2, "pico": 35.8, "gruta": 23.6, "vulcao": 31.6, "praia": 16.1, "pedreira": 25.2}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--codigo", type=Path, default=ROOT, help="Pasta com o motor a medir.")
    parser.add_argument("--banco", type=Path, default=ROOT / "data/cardline.db")
    parser.add_argument("--tamanhos", nargs="+", type=int, default=[1, 4, 5, 8, 9],
                        help="Quantidades de bichinhos por sala.")
    parser.add_argument("--sem-furia", action="store_true", help="Mede a mesma vida sem a fúria extra da corrupção.")
    args = parser.parse_args()
    if min(args.tamanhos) < 1:
        parser.error("Informe tamanhos de sala a partir de 1.")
    sys.path.insert(0, str(args.codigo.resolve()))
    from cardline import pet, petdefense, petlive, petreunion

    length = petdefense.LEVEL_TIME
    rng = Random(22)

    def minutes(place, team, life, seed):
        spec = petdefense.BOSSES[place]
        boss = {"k": 0, "slot": 0, "place": place, "key": spec["key"], "label": spec["label"],
                "element": spec.get("element"), "role": petreunion.ROLE_OF[place],
                "hp": 1.0, "hp_max": 1.0, "alive": True, "power": 1.0}
        times = []
        for phase in (1, 2, 3):
            event = petreunion.solo_event(place, {"keys": []}, phase, not args.sem_furia)
            members = deepcopy(team)
            count = len(members)
            result = petreunion.fight(members, [0] * count, [True] * count, [boss.copy()],
                                      f"ruptura:{seed}", 1.0, length, event=event)
            room = {"pets": members, "crowd": count, "event": event, "hp_max": life}
            points = sum(petlive.free_points(room, result, length).values())
            times.append(life / 3 / points * length / 60 if points > 0 else math.inf)
        return sum(times)

    with sqlite3.connect(args.banco.resolve().as_uri() + "?mode=ro", uri=True) as con:
        con.row_factory = sqlite3.Row
        rows = con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY id").fetchall()
        for place, life in PILOT_HP.items():
            room = {"kind": "chefao", "place": place}
            sheets = []
            for row in rows:
                state = pet._open(row, WHEN)
                if state["dead"]:
                    continue
                state = dict(state, health=100, food=100, joy=100, place=place, sleep_until=0, trip=None, called=None)
                sheets.append(petlive._member(con, room, row, state, WHEN))
            summary = []
            for size in args.tamanhos:
                if size > len(sheets):
                    continue
                teams = [rng.sample(sheets, size) for _ in range(4)]
                time = median(minutes(place, team, life, trial) for trial, team in enumerate(teams))
                estimate = "sem dano em algum terço" if not math.isfinite(time) else f"{time:.1f} min"
                summary.append(f"{size} bichinhos: {estimate}")
            print(f"{pet.PLACES[place]['label']} | {life:.1f} pontos de vida | " + " | ".join(summary), flush=True)


if __name__ == "__main__":
    main()
