"""Compara as levas especiais com a mesma rodada sem o desafio, sem abrir o banco.

    uv run python scripts/bichinho_desafios.py

Usa três builds sintéticas, três sementes, quatro tipos de mapa e os níveis perto de seus muros aproximados. A rodada
de controle conserva o nível e a semente. Vitórias, vidas e vazamentos mostram pressão, mas não provam sozinhos que
uma estratégia é melhor: níveis, elementos, equipamentos e amigos também mudam o resultado.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import petdefense  # noqa: E402
from scripts.arena_balance import BUILD_KITS, NOW, make  # noqa: E402

WALLS = {
    "golpe": {"praca": 256, "forte": 120, "bosque": 505, "abismo": 430},
    "arcano": {"praca": 560, "forte": 120, "bosque": 514, "abismo": 440},
    "tanque": {"praca": 502, "forte": 120, "bosque": 518, "abismo": 445},
}


def level_for(near: int, key: str) -> int:
    return min((n for n in range(100, max(200, near + 100), 10) if petdefense.special(n)["key"] == key),
               key=lambda n: abs(n - near))


def main() -> None:
    totals = defaultdict(lambda: [0, 0, 0, 0, 0, 0, 0, 0, 0])
    original = petdefense.special
    for build, training in (("golpe", "forte"), ("arcano", "sabio"), ("tanque", "tanque")):
        for place in ("praca", "forte", "bosque", "abismo"):
            for seed in (17, 18, 19):
                row, state, gear = make(seed, level=60, build=training, gear=(400, "epico"), **BUILD_KITS[build])
                fighter = petdefense.fighter(row, state, gear, NOW, True, place)
                for challenge in petdefense.SPECIALS:
                    key = challenge["key"]
                    level = level_for(WALLS[build][place], key)
                    try:
                        petdefense.special = lambda _: None
                        before = petdefense.simulate(place, level, [fighter])
                    finally:
                        petdefense.special = original
                    after = petdefense.simulate(place, level, [fighter])
                    values = totals[(key, place)]
                    values[0] += 1
                    values[1] += before["passed"]
                    values[2] += after["passed"]
                    values[3] += before["leaks"]
                    values[4] += after["leaks"]
                    values[5] += before["lives"]
                    values[6] += after["lives"]
                    values[7] += sum(b["fate"] == "caiu" for b in before["bosses"])
                    values[8] += sum(b["fate"] == "caiu" for b in after["bosses"])
    print("desafio / lugar · rodadas · vitórias · vazamentos · vidas restantes · chefões abatidos (antes → depois)")
    for (key, place), (n, before, after, leaks_before, leaks_after, lives_before, lives_after, boss_before, boss_after) in totals.items():
        print(f"{key:12} {place:7} {n:2}  {before:2} → {after:2}  {leaks_before:3} → {leaks_after:3}  {lives_before:3} → {lives_after:3}  {boss_before:2} → {boss_after:2}")


if __name__ == "__main__":
    main()
