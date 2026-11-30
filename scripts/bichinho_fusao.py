"""Quantas fusões levam do comum ao lendário pela regra de agora (`petlegacy.fuse_up` e `fuse_back`).

Simula fusões seguidas com um parceiro comum +0: a média, o p10 e o p90 das fusões, os fragmentos, as fusões por degrau
de raridade e o "+" no fim.

    uv run python scripts/bichinho_fusao.py [--n 20000]
"""

import argparse
import random
import statistics as st

from cardline import petlegacy

ORDER = ["comum", "incomum", "raro", "epico", "lendario"]


def run(rng: random.Random) -> tuple[int, int, list[int], int]:
    rarity, plus, n, frags, steps, last = 0, 0, 0, 0, [], 0
    while rarity < 4 and n < 1000:
        frags += petlegacy.FUSE_K * (rarity + 1 + 1)
        n += 1
        plus = max(0, plus - 1) if rng.random() < petlegacy.fuse_back(plus) else plus + 1
        if rng.random() < petlegacy.fuse_up(ORDER[rarity], plus):
            rarity += 1
            steps.append(n - last)
            last = n
    return n, frags, steps, plus


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=20000)
    args = parser.parse_args()
    rng = random.Random(1)
    res = [run(rng) for _ in range(args.n)]
    ns = sorted(r[0] for r in res)
    print(f"fusões até o lendário: média {st.mean(ns):.1f}, p10 {ns[len(ns) // 10]}, p90 {ns[9 * len(ns) // 10]}")
    print(f"fragmentos: média {st.mean(r[1] for r in res):.0f}")
    print("fusões por degrau:", [round(st.mean(r[2][i] for r in res), 1) for i in range(4)])
    print(f'o "+" no fim: média {st.mean(r[3] for r in res):.1f}')


if __name__ == "__main__":
    main()
