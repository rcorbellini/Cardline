"""A régua da qualidade dos atributos do lendário e da assimilação (07/12/2026, o "Perfect Roll" do dono).

    uv run python scripts/bichinho_qualidade.py                 # as tabelas: o valor, o custo e o caminho até o perfeito
    uv run python scripts/bichinho_qualidade.py --por-dia 0.8   # lendários do mesmo tipo por dia (o farm com alvo)

O que mede, com as constantes de `cardline/petgear.py` (nada daqui muda regra):
1. o quanto cada qualidade vale na porcentagem do atributo, com e sem refino;
2. o custo da assimilação por qualidade de chegada, na principal e nas outras;
3. o caminho até a peça perfeita, por simulação (Monte Carlo): cada lendário do mesmo tipo que cai é um doador possível,
   com os atributos e as qualidades do sorteio de verdade (`petgear.roll_quality`, `petgear.stats_of`). Duas estratégias:
   "só 100" (assimila só quando o doador traz o 100) e "sempre" (assimila qualquer melhora, e paga de novo depois).

O modelo: o receptor é o primeiro lendário do tipo; o doador que não serve vira pó (fora da conta); o doador que serve dá
o atributo que mais sobe (a principal primeiro no empate). Fica de fora: trocar o receptor por um doador melhor (o
receptor costuma ter refino e nível), guardar doadores para depois e o custo de oportunidade do desmanche (50 de pó).
"""

from __future__ import annotations

import argparse
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import petgear  # noqa: E402


def drop(rng: random.Random, kind: str) -> dict:
    item = {"kind": kind, "rarity": "lendario", "seed": rng.randrange(2 ** 31)}
    return item | {"q": petgear.roll_quality(item), "stats": dict(petgear.stats_of(item))}


def chase(rng: random.Random, kind: str, only_top: bool, limit: int = 2000) -> dict:
    """Um caminho até a peça perfeita: quantos lendários do tipo caíram, quantos viraram doador e o que custou."""
    main = petgear.KINDS[kind]["stat"]
    target = drop(rng, kind)
    q = dict(target["q"])
    seen = used = 0
    cost = {"po": 0, "coins": 0, "crystals": 0}
    while any(v < petgear.QUALITY_TOP for v in q.values()) and seen < limit:
        d = drop(rng, kind)
        seen += 1
        gains = [(d["q"][s] - q[s], s == main, s) for s in q if s in d["q"] and d["q"][s] > q[s]
                 and (not only_top or d["q"][s] == petgear.QUALITY_TOP)]
        if not gains:
            continue
        _, _, stat = max(gains)
        q[stat] = d["q"][stat]
        used += 1
        for k, v in petgear.assimilate_cost(stat == main, q[stat]).items():
            cost[k] += v
    return {"seen": seen, "used": used, **cost}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--por-dia", type=float, default=0.8, help="lendários do tipo por dia (padrão 0,8: o farm com alvo de quem joga muito)")
    p.add_argument("--vezes", type=int, default=4000)
    a = p.parse_args()
    lend = petgear.PCT["lendario"]

    print("1. O valor de cada qualidade (a porcentagem do atributo; o refino multiplica por cima)")
    print(f"{'qualidade':>9} {'mult.':>6} {'principal':>10} {'outra':>7} {'principal +15':>14} {'principal +30':>14}")
    for q, k in petgear.QUALITY.items():
        r = lambda n: lend * k * (1 + petgear.REFINE_STAT * n) * 100  # noqa: E731
        print(f"{q:>9} {k:>6.2f} {lend * k * 100:>9.0f}% {lend * k * 50:>6.0f}% {r(15):>13.0f}% {r(30):>13.0f}%")

    print("\n2. O custo da assimilação pela qualidade de chegada")
    print(f"{'chegada':>8} {'atributo':>10} {'pó':>7} {'moedas':>10} {'cristais':>9}")
    for to in petgear.ASSIM_UNITS:
        for is_main in (True, False):
            c = petgear.assimilate_cost(is_main, to)
            print(f"{to:>8} {'principal' if is_main else 'outra':>10} {c['po']:>7,} {c['coins']:>10,} {c['crystals']:>9}".replace(",", "."))

    print(f"\n3. Até a peça perfeita ({a.vezes} caminhos por estratégia; {a.por_dia:g} lendário do tipo por dia)")
    print(f"{'estratégia':>10} {'caíram (mediana)':>17} {'p90':>5} {'doadores':>9} {'dias':>6} {'pó':>7} {'moedas':>11} {'cristais':>9}")
    rng = random.Random(7)
    for only_top, label in ((True, "só 100"), (False, "sempre")):
        runs = [chase(rng, rng.choice(list(petgear.KINDS)), only_top) for _ in range(a.vezes)]
        med = lambda k: statistics.median(r[k] for r in runs)  # noqa: E731
        p90 = sorted(r["seen"] for r in runs)[int(.9 * len(runs))]
        print(f"{label:>10} {med('seen'):>17.0f} {p90:>5} {med('used'):>9.0f} {med('seen') / a.por_dia:>6.0f} "
              f"{med('po'):>7,.0f} {med('coins'):>11,.0f} {med('crystals'):>9.0f}".replace(",", "."))
    roll = [petgear.roll_quality({"kind": "luvas", "rarity": "lendario", "seed": s}) for s in range(20000)]
    born = sum(all(v == petgear.QUALITY_TOP for v in q.values()) for q in roll) / len(roll)
    print(f"\nO perfeito que já nasce assim: {born:.2%} (1 em {1 / born:.0f})" if born else "\nNenhum nasceu perfeito.")


if __name__ == "__main__":
    main()
