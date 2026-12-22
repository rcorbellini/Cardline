"""A régua da comida que molda (`petidentity.DIET`, 21/12/2026).

Para muitas sementes, cada dieta por N dias (três refeições por dia, uma noite por dia), em cada fase: o quanto o eixo da
comida andou, quantos bichinhos mudaram de palavra na ficha ("um pouco ousado" para "ousado"), e o efeito na luta pela
sonda do comportamento (`petbehavior.probe`, a parte de "avança" nas seis situações), contra o mesmo bichinho sem dieta.

    uv run python scripts/bichinho_dieta.py [--sementes 200] [--dias 7,14,30] [--sonda 40]

O modelo: só a comida, sem Momentos, sem luta e sem a criação (o mimo e o respeito). A sonda usa o temperamento da ficha
(os quatro eixos que a rede lê: Coragem, Laço, Curiosidade e Emoção); a Disciplina e o Orgulho agem pelo `petlean`, fora
da sonda.
"""

from __future__ import annotations

import argparse
import statistics

from cardline import pet, petbehavior, petidentity

FOOD = {"pimenta": "brasa", "fruta": "folha", "castanha": "rocha", "mel": "raio", "alga": "mare", "amora": "sombra"}


def diets(seed: int, element: str) -> dict[str, list[str]]:
    """As dietas de um bichinho: uma comida só (pimenta), a que ele mais adora, a que ele mais detesta e a mista."""
    likes = {f: pet.taste(seed, element, f) for f in FOOD}
    best, worst = max(likes, key=likes.get), min(likes, key=likes.get)
    return {"pimenta": ["pimenta"] * 3, "a que adora": [best] * 3, "a que detesta": [worst] * 3,
            "mista": list(FOOD)[:3] if seed % 2 else list(FOOD)[3:]}


def run(seed: int, element: str, meals: list[str], days: int, stage: str) -> dict:
    state = {"identity": petidentity.from_seed(seed)}
    for d in range(days):
        for f in meals:
            petidentity.eat(state, seed, FOOD[f], pet.taste(seed, element, f))
        petidentity.settle_diet(state, seed, d * 86400.0, stage)
    return state


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sementes", type=int, default=200)
    ap.add_argument("--dias", default="7,14,30")
    ap.add_argument("--sonda", type=int, default=40, help="quantas sementes passam pela sonda da luta (é lenta)")
    a = ap.parse_args()
    days = [int(x) for x in a.dias.split(",")]
    elements = [e for e in pet.ELEMENTS if e != "neutro"]
    print("| fase | dieta | dias | o eixo andou (média, p90) | mudou de palavra | avança: a mais que sem dieta (média, maior) |")
    print("|---|---|---:|---:|---:|---:|")
    for stage in ("filhote", "jovem", "adulto"):
        for name in ("pimenta", "a que adora", "a que detesta", "mista"):
            for n in days:
                moved, words, push = [], 0, []
                for i in range(a.sementes):
                    seed, element = 1000 + i, elements[i % len(elements)]
                    meals = diets(seed, element)[name]
                    born = {"identity": petidentity.from_seed(seed)}
                    st = run(seed, element, meals, n, stage)
                    before, after = petidentity.view(born, seed, stage)["axes"], petidentity.view(st, seed, stage)["axes"]
                    d = max((abs(x["value"] - y["value"]) for x, y in zip(before, after)), default=0.0)
                    moved.append(d)
                    words += any(x["word"] != y["word"] for x, y in zip(before, after))
                    if i < a.sonda and n == days[-1]:
                        p0 = petbehavior.probe(seed, petidentity.temper(born, seed), None, None)
                        p1 = petbehavior.probe(seed, petidentity.temper(st, seed), None, None)
                        push.append(petbehavior._share(p1, "ataca")[0] - petbehavior._share(p0, "ataca")[0])
                moved.sort()
                p90 = moved[int(.9 * len(moved)) - 1]
                fight = (f"{statistics.mean(push) * 100:+.1f} pts, {max(push, key=abs) * 100:+.1f}" if push else "")
                print(f"| {stage} | {name} | {n} | {statistics.mean(moved):.3f}, {p90:.3f} | {words / a.sementes:.0%} | {fight} |")


if __name__ == "__main__":
    main()
