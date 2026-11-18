"""O que cai em cada lugar e se vale rodar pelos lugares: a régua do farm com alvo (`petgear.favored`, `petgear.FAVOR`) e
do combustível do elevar (`petgear.fuel`).

    uv run python scripts/bichinho_drops.py                       # as chances de hoje e o modelo do muro
    uv run python scripts/bichinho_drops.py --favor .5,.75,.85    # outras chances de o lugar puxar o tipo dele
    uv run python scripts/bichinho_drops.py --itens-dia 3.5 --teto-dia 55

Duas partes:
1. **O tipo que cai em cada lugar:** sorteia com o `petgear.make` de verdade (o mesmo `FAVOR` trocado na hora) e mostra a
   chance do tipo puxado e de cada um dos outros.
2. **O modelo do regime (depois da subida):** o bichinho já segura o muro, o item nasce no teto (`petgear.CAP_K` × o nível),
   e o teto sobe `--teto-dia` por dia. Cada lugar dá `--itens-dia` itens por dia (o saque no muro, `FARM_GEAR_CAP`). O
   item de cada lugar do corpo fica atrás do teto o tempo que leva para chegar um combustível novo daquele tipo
   (atraso = subida do teto ÷ itens novos por dia). O atraso vira níveis de muro pela conta do poder: o item mais forte
   pesa inteiro e os outros cinco, `poder ** LOADOUT_K`; o poder cresce `petgear.GROWTH` por nível e o monstrinho,
   `petdefense.GROWTH`.

O que fica de fora: a raridade (o épico de cada tipo é contado à parte, por semana de chefões), o refino, os conjuntos,
as forças (o item amplia o treino pela raridade, não pelo nível) e a subida até o muro, quando cai item de sobra.
"""

from __future__ import annotations

import argparse
import math
import random
from collections import Counter

from cardline import pet, petdefense, petgear


def kinds_at(place: str, favor: float, n: int = 20000) -> Counter:
    old = petgear.FAVOR
    petgear.FAVOR = favor
    try:
        rng = random.Random(7)
        fav = petgear.favored(pet.PLACES[place].get("element"))
        return Counter(petgear.make(rng, 100, 1, None, None, fav)["kind"] for _ in range(n))
    finally:
        petgear.FAVOR = old


def regime(favor: float, per_day: float, cap_day: float, fuel_any: bool, rotate: bool) -> tuple[float, float]:
    """O atraso médio (em níveis) dos cinco lugares do corpo que não são o mais forte e o custo disso em níveis de muro."""
    kinds = len(petgear.KINDS)
    hit = favor + (1 - favor) / kinds  # a chance do tipo puxado
    miss = (1 - favor) / kinds
    if fuel_any:  # qualquer item serve de combustível para qualquer lugar do corpo: o lugar não importa
        fresh = [per_day] * (kinds - 1)
    elif rotate:  # um sexto do tempo em cada lugar que puxa um tipo
        fresh = [per_day * (hit + (kinds - 1) * miss) / kinds] * (kinds - 1)
    else:  # parado no lugar do tipo mais forte
        fresh = [per_day * miss] * (kinds - 1)
    lag = [cap_day / f / 2 for f in fresh]  # o atraso médio: metade do intervalo entre dois combustíveis novos
    wall = sum(lag) * petgear.LOADOUT_K * math.log(petgear.GROWTH) / math.log(petdefense.GROWTH)
    return sum(lag) / len(lag), wall


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--favor", default=f"{petgear.FAVOR},.75,.85")
    ap.add_argument("--itens-dia", type=float, default=3.5, help="itens por dia segurando o muro num lugar")
    ap.add_argument("--teto-dia", type=float, default=55.0, help="o quanto o teto do item sobe por dia (5 × níveis do bichinho)")
    ap.add_argument("--chefoes-semana", type=float, default=140.0, help="itens de chefão numa semana de subida (para os épicos)")
    a = ap.parse_args()
    favors = [float(x) for x in a.favor.split(",")]

    print("== 1. O tipo que cai (o lugar puxa o tipo da força do elemento dele)")
    for f in favors:
        c = kinds_at("pico", f)
        n = sum(c.values())
        fav = petgear.favored("raio")
        others = [v / n for k, v in c.items() if k != fav]
        print(f"  FAVOR {f:.2f}: o puxado {c[fav] / n:5.1%}, cada outro {sum(others) / len(others):5.1%}"
              f"  (razão {c[fav] / n / (sum(others) / len(others)):.0f} para 1)")
    print("  sem elemento (Praça, Forte): cada tipo 16,7%")
    pulls = Counter(petgear.favored(pet.PLACES[p].get("element")) for p in petgear.SETS)
    print("  lugares com conjunto que puxam cada tipo:", dict(pulls))

    print(f"\n== 2. O regime: {a.itens_dia} itens por dia, o teto sobe {a.teto_dia:.0f} por dia")
    print(f"  {'regra':34} {'estratégia':10} {'atraso médio':>13} {'muro perdido':>13}")
    for f in favors:
        for fuel_any in (True, False):
            for rotate in (False, True):
                if fuel_any and rotate:
                    continue
                lag, wall = regime(f, a.itens_dia, a.teto_dia, fuel_any, rotate)
                rule = f"FAVOR {f:.2f}, combustível {'qualquer' if fuel_any else 'mesmo tipo'}"
                print(f"  {rule:34} {'qualquer' if fuel_any else 'roda' if rotate else 'parado':10} {lag:10.0f} nv {wall:10.0f} nv")

    print(f"\n== 3. Os épicos e lendários de cada tipo, em {a.chefoes_semana:.0f} itens de chefão (a sorte do chefão)")
    keys = list(petgear.ORDER[1:])
    w = [petgear.RARITIES[k]["weight"] * (2 if k != keys[0] else 1) for k in keys]
    top = sum(w[keys.index(k)] for k in ("epico", "lendario")) / sum(w)
    for f in favors:
        hit = f + (1 - f) / 6
        miss = (1 - f) / 6
        print(f"  FAVOR {f:.2f}: do tipo puxado {a.chefoes_semana * top * hit:4.1f}, de cada outro {a.chefoes_semana * top * miss:4.1f}")


if __name__ == "__main__":
    main()
