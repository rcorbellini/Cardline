"""O refino com as pedras de proteção (05/12/2026): quanto custa levar um item do +A ao +B, com e sem a pedra contra a
volta (na falha do `petgear.REGRESS_FROM` em diante, tantas pedras quanto o + de destino) e com a da quebra (uma pedra na falha do +10 em diante).

Mede as tentativas, o pó e as pedras (a média e o p90), pela raridade.

    uv run python scripts/bichinho_refino.py [--de 5] [--ate 15] [--raridade lendario] [--vezes 20000]
"""

from __future__ import annotations

import argparse
import random
import statistics

from cardline import petgear


LIMIT = 20_000  # tentativas: sem a proteção, do +15 em diante a falha (90%) volta mais do que o acerto sobe, e quase nunca se chega


def run(rng: random.Random, start: int, end: int, rarity: str, back: bool) -> tuple[int, int, int, bool]:
    n, tries, po, stones = start, 0, 0, 0
    while n < end:
        if tries >= LIMIT:
            return tries, po, stones, False
        to = n + 1
        tries += 1
        po += petgear.PO_COST[rarity] * to
        if rng.random() < petgear.REFINE_CHANCE.get(to, 1.0):
            n = to
            continue
        if to >= petgear.REFINE_BREAK:
            stones += 1  # a pedra da quebra, sempre (sem ela o item parte metade das vezes)
        if back and to >= petgear.REGRESS_FROM:
            stones += to
        else:
            n = to - 2
    return tries, po, stones, True


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--de", type=int, default=5)
    ap.add_argument("--ate", type=int, default=petgear.REFINE_MAX)
    ap.add_argument("--raridade", default="lendario", choices=list(petgear.PO_COST))
    ap.add_argument("--vezes", type=int, default=20000)
    a = ap.parse_args()
    rng = random.Random(1)
    print(f"do +{a.de} ao +{a.ate}, {a.raridade}, com a pedra da quebra sempre")
    for back in (False, True):
        every = [run(rng, a.de, a.ate, a.raridade, back) for _ in range(a.vezes)]
        runs = [r for r in every if r[3]]
        if not runs:
            print(f"{'com' if back else 'sem'} a pedra contra a volta: ninguém chegou em {LIMIT:,} tentativas".replace(",", "."))
            continue
        cols = [f"chega {len(runs) / len(every):.0%}"]
        for i, label in enumerate(("tentativas", "pó", "pedras")):
            v = sorted(r[i] for r in runs)
            cols.append(f"{label} {statistics.mean(v):,.0f} (p90 {v[int(.9 * len(v))]:,})".replace(",", "."))
        print(f"{'com' if back else 'sem'} a pedra contra a volta: " + " · ".join(cols))


if __name__ == "__main__":
    main()
