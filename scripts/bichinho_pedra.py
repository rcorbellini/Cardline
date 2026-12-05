"""A pedra do lendário (05/12/2026): quanto custa chegar a um elemento escolhido, com a pedra sorteada.

Cada tentativa gasta `petgear.GEM_FOOD` da comida rara da pedra de agora, `GEM_CRYSTALS` cristais e as moedas do refino
+10; dá certo `REFINE_CHANCE[REFINE_BREAK]` das vezes, e a pedra nova sai entre as outras cinco. Sem a proteção, a falha
parte o item `BREAK` das vezes. Mede, com e sem a proteção: as tentativas até o elemento escolhido (a média, o p10 e o
p90), os cristais, as comidas, as pedras e a chance de partir antes.

    uv run python scripts/bichinho_pedra.py [--vezes 20000]
"""

from __future__ import annotations

import argparse
import random
import statistics

from cardline import petgear


def run(rng: random.Random, guard: bool) -> tuple[int, bool]:
    gems = list(petgear.GEMS)
    now, want = gems[0], gems[1]
    tries = 0
    while now != want:
        tries += 1
        if rng.random() < petgear.REFINE_CHANCE[petgear.REFINE_BREAK]:
            now = rng.choice([g for g in gems if g != now])
        elif not guard and rng.random() < petgear.BREAK:
            return tries, True
    return tries, False


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vezes", type=int, default=20000)
    a = ap.parse_args()
    rng = random.Random(1)
    coins = petgear.gem_info({"kind": "luvas", "rarity": "lendario", "element": "brasa", "effect": "punhos_magma"})["coins"]
    print(f"por tentativa: {petgear.GEM_FOOD} comidas raras, {petgear.GEM_CRYSTALS} cristais, {coins} moedas, "
          f"{petgear.GEM_GUARD} pedras com a proteção")
    for guard in (True, False):
        runs = [run(rng, guard) for _ in range(a.vezes)]
        ok = sorted(t for t, broke in runs if not broke)
        q = statistics.quantiles(ok, n=10)
        broke = sum(b for _, b in runs) / len(runs)
        mean = statistics.mean(ok)
        print(f"{'com' if guard else 'sem'} a proteção: tentativas até o elemento escolhido {mean:.1f} (p10 {q[0]:.0f}, p90 {q[-1]:.0f}); "
              f"{mean * petgear.GEM_CRYSTALS:.0f} cristais, {mean * petgear.GEM_FOOD:.0f} comidas, "
              f"{mean * petgear.GEM_GUARD if guard else 0:.0f} pedras; parte antes {broke:.0%}")


if __name__ == "__main__":
    main()
