"""A régua da Vocação (o Nascimento, `petbirth`): o valor de nascença de cada contexto em milhares de ovos, e as faixas das
estrelas (`petbirth.STAR_CUTS`) que dão 8% sem estrela, 17% com uma, 25% com duas, 25% com três, 17% com quatro e 8% com
cinco nos ovos comuns. Mostra também quantas estrelas os ovos de cada raridade costumam ter, e quantos nascem só de coleção
(uma estrela ou nenhuma na arena, na defesa, nos chefões e na expedição, e duas ou mais na coleção).

    uv run python scripts/bichinho_vocacao.py            # confere as faixas de hoje
    uv run python scripts/bichinho_vocacao.py --medir    # mede as faixas de novo (cole em petbirth.STAR_CUTS)
"""

from __future__ import annotations

import argparse
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cardline import pet, petbirth, petidentity  # noqa: E402

SHARES = (.08, .17, .25, .25, .17, .08)
FIGHT = petbirth.FIGHTS


def egg(seed: int, rarity: str) -> tuple[dict, dict]:
    rng = random.Random(seed)
    element = rng.choice(pet.WHEEL)
    rolled = petbirth.roll(seed, rarity, element)
    quirks = pet.roll_quirks(random.Random(f"{seed}:jeito"))
    shiny = rng.random() < pet.SHINY_RATE
    value = petbirth.scores(pet.aptitude(seed, rarity), petidentity.from_seed(seed)["base"], rarity, rolled["gifts"],
                            rolled["flaws"], shiny, quirks)
    return value, {c: petbirth.stars(c, v) for c, v in value.items()}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--ovos", type=int, default=4000)
    p.add_argument("--medir", action="store_true")
    a = p.parse_args()
    values = [egg(s, "comum")[0] for s in range(1, a.ovos + 1)]
    if a.medir:
        cuts = {}
        for c in [c for c in petbirth.CONTEXTS if c != "colecao"]:  # a coleção tem faixas fixas
            v = sorted(x[c] for x in values)
            acc, out = 0.0, []
            for share in SHARES[:-1]:
                acc += share
                out.append(round(v[int(acc * len(v))], 3))
            cuts[c] = tuple(out)
        print("STAR_CUTS = {")
        for c, cut in cuts.items():
            print(f'    "{c}": {cut},')
        print("}")
        return
    print(f"{'raridade':10} " + " ".join(f"{petbirth.CONTEXTS[c]:>10}" for c in petbirth.CONTEXTS) + "  só coleção")
    for rarity in pet.MON_RARITIES:
        eggs = [egg(s, rarity)[1] for s in range(1, a.ovos + 1)]
        mean = {c: statistics.fmean(e[c] for e in eggs) for c in petbirth.CONTEXTS}
        only = sum(all(e[c] <= 1 for c in FIGHT) and e["colecao"] >= 2 for e in eggs) / len(eggs)
        print(f"{rarity:10} " + " ".join(f"{mean[c]:10.1f}" for c in petbirth.CONTEXTS) + f"  {only:9.1%}")
    eggs = [egg(s, "comum")[1] for s in range(1, a.ovos + 1)]
    print("\nos comuns, a fração de cada estrela:")
    for c in petbirth.CONTEXTS:
        print(f"  {petbirth.CONTEXTS[c]:10} " + " ".join(f"{sum(e[c] == k for e in eggs) / len(eggs):5.0%}" for k in range(6)))


if __name__ == "__main__":
    main()
