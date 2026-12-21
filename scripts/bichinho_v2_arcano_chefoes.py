"""O arcano da v2 contra os chefões (21/12/2026, a decisão do dono: "acertar o arcano da v2 contra chefão, sem mexer nos
chefões"; `docs/bichinho-talentos-v2-arcano-chefoes.md`).

Para cada chefão, no evento (a régua dos alvos, `scripts/bichinho_chefoes_habilidades.py`: as três builds do nível 60, cada
uma de elemento neutro), o dano de cada build sozinha, a razão golpe ÷ arcano e o trio, sem a v2 (`petskills.disable`) e com
ela, nas mesmas sementes. Com `--variante`, a v2 com uma alavanca mexida (várias, separadas por vírgula, medem cada uma):

- `fusao:X`: o poder do Canalizar com o Brilho dentro (`petskills.FUSED["canalizar"]["splash"]`, hoje 1,75);
- `perfil:X`: a potência do poder dos talentos no perfil dos chefões e do covil (`petfighter.Profile.soft`, o segundo número;
  na arena e hoje, `petarena.SOFT_POWER`, 0,65). Um protótipo, só nesta régua;
- `sem:PEÇA`: a v2 sem uma das peças (`petskills.PIECES`: as faixas, as fusões, as pedras, as habilidades...).

A parte `arvore` mede o mesmo com a árvore de verdade (`arena_balance.tree_kit` sem a v2, `petskills.tree_kit` com ela), nos
níveis de `--niveis`, no evento nivelado (`petfighter.leveled`: as forças e os itens nivelados, os talentos de verdade).

A parte `alvos` confere os alvos de cada chefão (`H.check`: o evento, a Reunião e a fúria; a terça, a manhã, a semana e a
Rainha ficam de fora) com os bichinhos da régua trocados pelos da árvore de verdade no nível de `--niveis` (o primeiro): a
mesma conferência, com o bichinho que o jogo de agora monta, em vez do kit de seis talentos da regra de antes (`BUILD_KITS`).

A parte `terca` refaz a terça de 08/12 (a Reunião de verdade, `H.take_terca`: as fichas guardadas, com o `gain` de hoje do
banco de produção, só para ler) e dá a `noite`, em % das rodadas de verdade, em cada variante (com `--hp`, a vida da Reunião,
`petreunion.HP_UNIT`, trocada).

A parte `k` dá o fator da v2 na faixa da dificuldade (`V2_K` dos alvos): o trio com a v2 ÷ sem ela, com `--sementes`.

    uv run python scripts/bichinho_v2_arcano_chefoes.py                         # os doze, sem e com a v2
    uv run python scripts/bichinho_v2_arcano_chefoes.py --variante perfil:.55,perfil:.5 --so dunas,pedreira
    uv run python scripts/bichinho_v2_arcano_chefoes.py arvore --niveis 120,220,400 --variante perfil:.5
    uv run python scripts/bichinho_v2_arcano_chefoes.py k --sementes 256
"""

from __future__ import annotations

import argparse
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cardline import pet  # noqa: E402,F401  (o pet primeiro: a ordem dos imports do jogo)
from cardline import petdefense as D  # noqa: E402
from cardline import petfighter, petskills, pettalents  # noqa: E402
from scripts import bichinho_chefoes_habilidades as H  # noqa: E402

FUSED0 = dict(petskills.FUSED["canalizar"])
PROFILES0 = petfighter.profiles


def _soft_profiles(power: float):
    """Os perfis de hoje com a potência do poder dos talentos trocada nos chefões (e no covil, que nasce deles): o protótipo
    da alavanca `perfil:X`, só nesta régua (o jogo não tem)."""
    from dataclasses import replace

    def profiles() -> dict:
        out = PROFILES0()
        for name in ("chefoes", "covil"):
            p = out[name]
            out[name] = replace(p, soft=(p.soft[0], power, p.soft[2]))
        return out
    return profiles


def setup(variant: str) -> None:
    """O jogo da variante neste processo: `antes` (sem a v2), `v2`, `fusao:X`, `perfil:X` ou `sem:PEÇA` (a v2 sem uma peça,
    `petskills.PIECES`)."""
    petskills.disable()
    petskills.FUSED["canalizar"] = dict(FUSED0)
    petfighter.profiles = PROFILES0
    if variant == "antes":
        return
    kind, _, value = variant.partition(":")
    if kind == "fusao":
        petskills.FUSED["canalizar"] = dict(FUSED0, splash=float(value))
    if kind == "perfil":
        petfighter.profiles = _soft_profiles(float(value))
    petskills.enable(tuple(p for p in petskills.PIECES if p != value) if kind == "sem" else petskills.PIECES)


def one(args: tuple[str, str, int, bool]) -> tuple[str, str, dict]:
    """Uma variante num chefão: o dano de cada build sozinha e o do trio no evento, na média das sementes."""
    variant, place, seeds, solo = args
    setup(variant)
    pets = H.pets_for(place)
    out = {}
    if solo:
        out["solo"] = [H.run(place, "evento", pets, (i,), seeds)[0][0] for i in range(3)]
    out["trio"] = sum(H.run(place, "evento", pets, (0, H.GOLPE, H.ARCANO), seeds)[0])
    return variant, place, out


def tree(args: tuple[str, str, int, int]) -> tuple[str, str, int, dict]:
    """Uma variante num chefão, com a árvore de verdade no nível `level`: o tanque, o golpe e o arcano sozinhos (nivelados)."""
    import arena_balance as AB
    from cardline import petreunion as R
    variant, place, level, seeds = args
    setup(variant)
    el = D.BOSSES[place].get("element")
    solo = []
    for n, b in enumerate(H.BUILDS):
        e = H.neutral(el, n)
        kit = petskills.tree_kit(b, level, e) if variant != "antes" else AB.tree_kit(b, level, element=e) | {"element": e}
        row, st, gear = AB.make(11 + n, level=level, build=H.TRAINING[b], gear=(round(4.9 * level), "lendario"), **kit)
        p = R.brawler(row, st, gear, AB.NOW, place) | {"awake": True, "auto_k": 0}
        solo.append(H.run(place, "evento", [p], (0,), seeds)[0][0])
    return variant, place, level, {"solo": solo}


def tree_pets(level: int):
    """O `pets_for` da régua com a árvore de verdade no nível `level` (o resto igual: o treino, os itens, o elemento neutro e o
    golpe que vence)."""
    import arena_balance as AB
    from cardline import petreunion as R

    def kit(b: str, e: str) -> dict:
        return petskills.tree_kit(b, level, e) if pettalents.v2() else AB.tree_kit(b, level, element=e) | {"element": e}

    def pets_for(place: str) -> list[dict]:
        el = D.BOSSES[place].get("element")
        out = []
        for n, b in enumerate(H.BUILDS):
            row, st, gear = AB.make(11 + n, level=level, build=H.TRAINING[b], gear=(30, "epico"), **kit(b, H.neutral(el, n)))
            out.append(R.brawler(row, st, gear, AB.NOW, place) | {"awake": True, "auto_k": 0})
        win = H.beater(el)
        if win:
            row, st, gear = AB.make(12, level=level, build=H.TRAINING["golpe"], gear=(30, "epico"), **kit("golpe", win))
            out.append(R.brawler(row, st, gear, AB.NOW, place) | {"awake": True, "auto_k": 0})
        H.POWER[place] = [p["rate"] * (p["dmg"] * (1 + p["crit"] * (1 + p["critdmg"])) + p["splash"] / p["every"]) for p in out]
        return out
    return pets_for


def alvos(args: tuple[str, str, int, int]) -> tuple[str, str, list]:
    """Os alvos de um chefão numa variante, com os bichinhos da árvore de verdade."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    variant, place, level, seeds = args
    setup(variant)
    H.pets_for = tree_pets(level)
    return variant, place, H.check(place, seeds, skip=("terca", "manha", "semana", "rainha"))


def terca(args: tuple[str, float | None]) -> tuple[str, float]:
    """A noite da terça de 08/12 refeita numa variante (cada uma no seu processo: as fichas refeitas ficam em cache)."""
    from cardline import petreunion as R
    variant, hp = args
    setup(variant)
    if hp:
        R.HP_UNIT = hp
    base = H.take_terca("praca")
    return variant, H.metrics_terca({"base": base})["noite"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("parte", nargs="?", default="razao", choices=("razao", "arvore", "alvos", "terca", "k"))
    ap.add_argument("--niveis", default="120,220,400")
    ap.add_argument("--hp", type=float, help="na terça: a vida da Reunião (`petreunion.HP_UNIT`)")
    ap.add_argument("--so", help="só estes lugares, separados por vírgula")
    ap.add_argument("--variante", default="", help="as variantes da v2 (fusao:X, perfil:X), separadas por vírgula")
    ap.add_argument("--sementes", type=int, default=16)
    a = ap.parse_args()
    places = a.so.split(",") if a.so else list(D.event_places())
    variants = ["antes", "v2"] + [v for v in a.variante.split(",") if v]
    if a.parte == "alvos":
        level = int(a.niveis.split(",")[0])
        jobs = [(v, p, level, a.sementes) for v in variants for p in places]
        with ProcessPoolExecutor() as ex:
            res = {(v, p): r for v, p, r in ex.map(alvos, jobs)}
        print(f"Os alvos com a árvore de verdade no nível {level} ({a.sementes} sementes; o evento, a Reunião e a fúria):\n")
        print("| Chefão | " + " | ".join(variants) + " |")
        print("|---|" + "---|" * len(variants))
        for p in places:
            print(f"| {D.BOSSES[p]['key']} | " + " | ".join(f"{sum(r[-1] for r in res[(v, p)])} de {len(res[(v, p)])}" for v in variants) + " |")
        print("\n" + " · ".join(f"{v}: {sum(r[-1] for p in places for r in res[(v, p)])} de {sum(len(res[(v, p)]) for p in places)}" for v in variants))
        for v in variants:
            for p in places:
                for text, ctx, metric, value, op, limit, ok in res[(v, p)]:
                    if not ok:
                        print(f"   {v} · {D.BOSSES[p]['key']}: {text} ({ctx}, `{metric}` {value:.2f}, {op} {limit:g})")
        return
    if a.parte == "terca":
        import multiprocessing
        with ProcessPoolExecutor(mp_context=multiprocessing.get_context("spawn")) as ex:
            for v, night in ex.map(terca, [(v, a.hp) for v in variants]):
                print(f"{v}: a noite {night:.1f}% (a trava do dono: 94% a 104%)")
        return
    if a.parte == "arvore":
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        levels = [int(x) for x in a.niveis.split(",")]
        jobs = [(v, p, lv, a.sementes) for v in variants for p in places for lv in levels]
        with ProcessPoolExecutor() as ex:
            res = {(v, p, lv): r for v, p, lv, r in ex.map(tree, jobs)}
        for lv in levels:
            print(f"\n== a árvore de verdade, nível {lv}, {a.sementes} sementes: a razão golpe ÷ arcano (e o arcano sozinho)\n")
            print("| Chefão | " + " | ".join(variants) + " |")
            print("|---|" + "---|" * len(variants))
            for p in places:
                print(f"| {D.BOSSES[p]['key']} | " + " | ".join(
                    f"{res[(v, p, lv)]['solo'][1] / res[(v, p, lv)]['solo'][2]:.2f} ({res[(v, p, lv)]['solo'][2]:.0f})" for v in variants) + " |")
            for v in variants[1:]:
                k = [res[(v, p, lv)]["solo"][2] / res[("antes", p, lv)]["solo"][2] for p in places]
                g = [res[(v, p, lv)]["solo"][1] / res[("antes", p, lv)]["solo"][1] for p in places]
                print(f"\n{v}: o arcano × {statistics.median(k):.3f} ({min(k):.3f} a {max(k):.3f}), o golpe × {statistics.median(g):.3f}")
        return
    solo = a.parte == "razao"
    jobs = [(v, p, a.sementes, solo) for v in variants for p in places]
    with ProcessPoolExecutor() as ex:
        res = {(v, p): r for v, p, r in ex.map(one, jobs)}
    if a.parte == "k":
        print("| Chefão | o trio sem a v2 | com a v2 | o fator (`V2_K`) |")
        print("|---|---|---|---|")
        for p in places:
            b, v = res[("antes", p)]["trio"], res[("v2", p)]["trio"]
            print(f"| {D.BOSSES[p]['key']} | {b:.0f} | {v:.0f} | {v / b:.3f} |")
        return
    print(f"O evento, {a.sementes} sementes: o tanque, o golpe e o arcano sozinhos, a razão golpe ÷ arcano e o trio.\n")
    head = " | ".join(f"{v}: razão · arcano · trio" for v in variants)
    print(f"| Chefão | {head} |")
    print("|---|" + "---|" * len(variants))
    for p in places:
        cells = []
        for v in variants:
            r = res[(v, p)]
            s = r["solo"]
            cells.append(f"{s[1] / s[2]:.2f} · {s[2]:.0f} · {r['trio']:.0f}")
        print(f"| {D.BOSSES[p]['key']} | " + " | ".join(cells) + " |")
    for v in variants[1:]:
        k = [res[(v, p)]["solo"][2] / res[("antes", p)]["solo"][2] for p in places]
        g = [res[(v, p)]["solo"][1] / res[("antes", p)]["solo"][1] for p in places]
        print(f"\n{v}: o arcano × {statistics.median(k):.3f} (a mediana; {min(k):.3f} a {max(k):.3f}), o golpe × {statistics.median(g):.3f}")


if __name__ == "__main__":
    main()
