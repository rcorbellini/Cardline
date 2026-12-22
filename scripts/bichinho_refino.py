"""O refino com as pedras de proteção (05/12/2026): quanto custa levar um item do +A ao +B, com e sem a pedra contra a
volta (na falha do `petgear.REGRESS_FROM` em diante, tantas pedras quanto o + de destino) e com a da quebra (uma pedra na falha do +10 em diante).

Mede as tentativas, o pó e as pedras (a média e o p90), pela raridade, com a garantia da forja (`petgear.REFINE_LUCK`).
Com `--real`, lê as tentativas de verdade (`pet_forge`, desde 22/12/2026) e compara os acertos com a soma das chances.

    uv run python scripts/bichinho_refino.py [--de 5] [--ate 15] [--raridade lendario] [--vezes 20000]
    uv run python scripts/bichinho_refino.py --real [--banco data/cardline.db]
"""

from __future__ import annotations

import argparse
import random
import sqlite3
import statistics

from cardline import petgear


LIMIT = 20_000  # tentativas: sem a proteção, do +15 em diante a falha (90%) volta mais do que o acerto sobe, e quase nunca se chega


def run(rng: random.Random, start: int, end: int, rarity: str, back: bool) -> tuple[int, int, int, bool]:
    n, tries, po, stones = start, 0, 0, 0
    fails: dict[int, int] = {}  # por + de destino: ficam quando o item volta
    while n < end:
        if tries >= LIMIT:
            return tries, po, stones, False
        to = n + 1
        tries += 1
        po += petgear.PO_COST[rarity] * to
        if rng.random() < petgear.chance(to, fails.get(to, 0)):
            n, fails[to] = to, 0
            continue
        fails[to] = fails.get(to, 0) + 1
        if to >= petgear.REFINE_BREAK:
            stones += 1  # a pedra da quebra, sempre (sem ela o item parte metade das vezes)
        if back and to >= petgear.REGRESS_FROM:
            stones += to
        else:
            n = to - 2
    return tries, po, stones, True


def real(path: str) -> None:
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    rows = con.execute("SELECT goal, COUNT(*), SUM(result = 'certo'), SUM(chance), SUM(chance * (1 - chance)), SUM(stones), MAX(fails)"
                       " FROM pet_forge GROUP BY goal ORDER BY goal").fetchall()
    print("   +  tentativas  acertos  esperados  desvios  pedras  mais falhas seguidas")
    for goal, n, won, want, var, stones, worst in rows:
        z = f"{(won - want) / var ** .5:+.1f}" if var > 1e-9 else "-"  # além de 2 ou 3 desvios, o sorteio merece uma olhada
        print(f"{goal:4d}  {n:10d}  {won:7d}  {want:9.1f}  {z:>7}  {stones:6d}  {worst:6d}")
    if not rows:
        print("nenhuma tentativa gravada ainda")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--de", type=int, default=5)
    ap.add_argument("--ate", type=int, default=petgear.REFINE_MAX)
    ap.add_argument("--raridade", default="lendario", choices=list(petgear.PO_COST))
    ap.add_argument("--vezes", type=int, default=20000)
    ap.add_argument("--real", action="store_true", help="as tentativas gravadas no jogo, contra a chance")
    ap.add_argument("--banco", default="data/cardline.db")
    a = ap.parse_args()
    if a.real:
        return real(a.banco)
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
