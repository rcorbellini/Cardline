"""O pó de forja: quanto entra e quanto o elevar, o refino e o refazer tiram (a régua de 19/11/2026, quando o dono achou o
elevar barato: "após farmar algumas horas eu consigo atualizar todos os meus itens pro lvl mais alto e ainda sobra pó").

    uv run python scripts/bichinho_po.py                    # as regras de hoje
    uv run python scripts/bichinho_po.py --passo 10         # o elevar cobrando o PO_COST a cada 10 níveis ganhos

As torneiras (por semana): o covil (`petlair.prize`, a primeira vitória da semana de cada grau, em cada chefão) e o
desmanche dos itens que caem (`petgear.scrap_po`, pela chance de cada raridade). Os ralos: elevar as seis peças até o teto
(`petgear.elevate_info`), refinar uma peça até o +10 (com as falhas, sem a pedra) e o refazer dos talentos (`pet.respec_cost`).

O modelo: o bichinho do nível `--nivel`, as peças no nível `--item` (o teto é `petgear.CAP_K` × o nível), a raridade
`--raridade` nas seis. O covil conta todos os chefões até o grau `--grau`. Fica de fora: a liga, o rancho, os objetivos da
semana e o pó do baú cheio (somam pouco perto do covil), e o combustível (o item que vira combustível não vira pó).
"""

from __future__ import annotations

import argparse
import math
import random

from cardline import petgear, petlair


def elevate_po(rarity: str, gain: int, step: int | None, to: int = 0) -> int:
    """O pó de um elevar até o nível `to`: o da regra no código (`step` None) ou o PO_COST a cada `step` níveis ganhos
    (sem o peso do nível de chegada; é o que as regras antigas faziam)."""
    if step is None:
        return petgear.elevate_po(rarity, gain, to)
    if step == 100:  # a regra até 19/11/2026
        return petgear.PO_COST[rarity] * (1 + gain // 100)
    return petgear.PO_COST[rarity] * max(1, math.ceil(gain / step))


def refine_po(rarity: str, to: int, runs: int = 4000) -> float:
    """O pó médio para levar uma peça do +0 ao `to` (até o +10 a falha só volta; sem a pedra)."""
    rng, total = random.Random(7), 0
    for _ in range(runs):
        r, fails = 0, {}  # as falhas em cada +: a garantia da forja (petgear.chance)
        while r < to:
            n = r + 1
            total += petgear.PO_COST[rarity] * n
            won = rng.random() < petgear.chance(n, fails.get(n, 0))
            fails[n] = 0 if won else fails.get(n, 0) + 1
            r = n if won else n - 2
    return total / runs


def scrap_mean(luck: int) -> float:
    keys = petgear.ORDER[luck:] if luck else petgear.ORDER
    w = {k: petgear.RARITIES[k]["weight"] * (2 if luck and k != keys[0] else 1) for k in keys}
    return sum(w[k] * petgear.PO[k] for k in keys) / sum(w.values())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--nivel", type=int, default=129)
    ap.add_argument("--item", type=int, default=90, help="o nível das peças antes de elevar")
    ap.add_argument("--raridade", default="epico")
    ap.add_argument("--grau", type=int, default=5, help="o grau mais alto que vence em cada chefão do covil")
    ap.add_argument("--teto-dia", type=int, default=55, help="quanto o teto do item sobe por dia")
    ap.add_argument("--passo", type=int, nargs="*", default=[10], help="as réguas novas a comparar (níveis por PO_COST)")
    a = ap.parse_args()

    bosses = len(petlair.bosses())
    covil = bosses * sum(petlair.prize(t)["po"] for t in range(1, a.grau + 1))
    drops = bosses * a.grau * scrap_mean(1)
    print(f"== Torneiras por semana (covil até o grau {a.grau}, {bosses} chefões)")
    print(f"  o prêmio do covil       {covil:6.0f} pó")
    print(f"  o item do covil, desmontado {drops:4.0f} pó  (média de {scrap_mean(1):.1f} por item de chefão)")
    print(f"  item comum da defesa, desmontado: {scrap_mean(0):.1f} pó cada")
    week = covil + drops

    top = petgear.CAP_K * a.nivel
    print(f"\n== Ralos (bichinho do nível {a.nivel}, teto {top}, seis peças {a.raridade} no nível {a.item})")
    rules = [("antes (1 + ganho // 100)", 100), (f"a cada {petgear.ELEVATE_STEP}, sem o nível", petgear.ELEVATE_STEP), ("no código (com o nível)", None)] + [(f"a cada {s} níveis", s) for s in a.passo]
    print(f"  {'regra do elevar':26} {'alcançar o teto':>16} {'o dia (+' + str(a.teto_dia) + ')':>12} {'semanas de covil':>17}")
    for label, step in rules:
        catch = 6 * elevate_po(a.raridade, top - a.item, step, top)
        day = 6 * elevate_po(a.raridade, a.teto_dia, step, top)
        print(f"  {label:26} {catch:13} pó {day:9} pó {catch / week:14.2f}")
    print("\n  o salto de hoje (peça épica, 100 níveis): " + ", ".join(f"até o {t}: {petgear.elevate_po(a.raridade, 100, t)} pó" for t in (200, 500, 700, 1000, top)))
    print(f"\n  refinar uma peça {a.raridade} do +0 ao +5: {refine_po(a.raridade, 5):.0f} pó; ao +10: {refine_po(a.raridade, 10):.0f} pó")


if __name__ == "__main__":
    main()
