"""A régua dos talentos: o quanto cada arquétipo continua sendo ele com o nível subindo.

Os talentos vêm a cada `petpower.TALENT_EVERY` níveis, de uma oferta de três (`petpower.offer`), e cada um sobe até o III.
Quando os da build acabam, a oferta só traz os das outras: com o nível alto, todo mundo tende a ter tudo. Esta régua
simula a oferta de verdade com quem escolhe sempre o melhor para a build dele e mede:

- `talentos`: quantos ele tem, quantos são da build, quantos vieram à força (a oferta não tinha nenhum da build) e
  quantos à força ainda pioram o que a build faz (um multiplicador abaixo de 1 no que ela usa: o `canalizar` no golpe);
- `distância`: o quanto os mods de dois arquétipos se separam (a soma do |log| das razões, ou da diferença nos que somam).
  Cai com o nível: é o "todo mundo fica igual";
- `arena` (com `--arena`): o triângulo dos arquétipos no nível 60 e no 240, com os talentos que a oferta daria (as
  escolhas únicas de cada um, as forças iguais, sem itens), pela bateria de `scripts/arena_balance.py`.

    uv run python scripts/bichinho_talentos.py                 # a convergência, de 30 em 30 níveis
    uv run python scripts/bichinho_talentos.py --arena --lutas 40
    uv run python scripts/bichinho_talentos.py --regra aprofundar --arena  # a regra candidata: a build passa do III
    uv run python scripts/bichinho_talentos.py --regra arvore --arena --niveis 60,120,240 --equipamento 1920

O modelo: as sementes variam (a média de 40), o elemento é a maré (o talento do elemento conta como arcano, como no jogo),
a pessoa escolhe pela ordem da build dela, e nada de refazer. Os itens, o treino e a personalidade ficam de fora.
"""

from __future__ import annotations

import argparse
import math
import statistics
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import petpower, pettalents  # noqa: E402

USES = {  # o que cada arquétipo usa: um talento à força que baixa um destes é a armadilha
    "golpe": ("dmg", "rate", "crit", "critdmg", "double", "bleed", "reach"),
    "arcano": ("splash", "every", "fx", "radius", "echo", "chain"),
    "tanque": ("hp", "guard", "thorns", "chill", "slow", "regen", "lives"),
}


def harmful(key: str, build: str) -> bool:
    spec = petpower.TALENTS[key]["mod"]
    return any(n in petpower.MULT and v < 1 and n in USES[build] for n, v in spec.items())


def score(key: str, build: str) -> float:
    """A ordem de quem escolhe pela build: a da build primeiro, depois o neutro, a armadilha por último."""
    t = petpower.TALENTS[key]
    if t.get("build") == build:
        return 3
    if harmful(key, build):
        return 0
    return 1


# --- a regra candidata "aprofundar" (25/11/2026): o talento da build para onde ele pende (`petpower.lean`) passa do III,
# cada nível rendendo menos (`DEEP_K`), e a oferta traz até dois da build; os das outras param no III, como hoje.
DEEP_K = .75  # o IV rende 0,4 · 0,75 = 0,30 do efeito, o V 0,225, o VI 0,17... (a soma de todos nunca passa de 3,6)
RULE = {"name": "hoje"}


def k_of(rank: int) -> float:
    return petpower.RANK_K[rank - 1] if rank <= 3 else petpower.RANK_K[-1] * DEEP_K ** (rank - 3)


def offer_deep(seed: int, element: str, level: int, learned: list[str], build: str) -> list[str]:
    import random  # noqa: PLC0415
    rng = random.Random(f"{seed}:talento:{level}")
    # no jogo seria `petpower.lean` (sem contar o do elemento); aqui, a build de quem escolhe. O do elemento para no III
    lean = build
    cap = lambda k: 99 if petpower.TALENTS[k].get("build") == lean and not petpower.TALENTS[k].get("element") else petpower.TALENT_RANKS  # noqa: E731
    open_ = lambda k: learned.count(k) < cap(k)  # noqa: E731
    mine = [k for k, t in petpower.TALENTS.items() if t.get("element") == element and open_(k)]
    own = [k for k, t in petpower.TALENTS.items() if not t.get("element") and not t.get("tree_only") and lean and t.get("build") == lean and open_(k)]
    rest = [k for k, t in petpower.TALENTS.items() if not t.get("element") and not t.get("tree_only") and k not in own and open_(k)]
    rng.shuffle(own)
    rng.shuffle(rest)
    pool = own[:2] + rest
    return ((mine[:1] + pool)[:3] if mine else pool[:3])


def mods_deep(talents: list[str]) -> dict:
    """`petpower.mods` com o nível além do III (a mesma conta, com `k_of`)."""
    rk = petpower.RANK_K
    seen = Counter(talents)
    try:
        petpower.RANK_K = tuple(k_of(r) for r in range(1, max([3, *seen.values()]) + 1))
        petpower.TALENT_RANKS = len(petpower.RANK_K)
        return petpower.mods(talents)
    finally:
        petpower.RANK_K, petpower.TALENT_RANKS = rk, 3


def grow(seed: int, build: str, level: int, element: str = "mare") -> tuple[list[str], Counter]:
    learned: list[str] = []
    tally: Counter = Counter()
    for n in range(petpower.TALENT_EVERY, level + 1, petpower.TALENT_EVERY):
        if RULE["name"] == "aprofundar":
            opts = offer_deep(seed, element, n, learned, build)
        else:
            opts = petpower.offer(seed, element, n, learned)
        if not opts:
            tally["vazio"] += 1  # nada a aprender: o nível vira força (`pet._settle`)
            continue
        pick = max(opts, key=lambda k: (score(k, build), -opts.index(k)))
        own = petpower.TALENTS[pick].get("build") == build
        tally["build" if own else "fora"] += 1
        if not own and not any(petpower.TALENTS[k].get("build") == build for k in opts):
            tally["forcado"] += 1
            tally["armadilha"] += harmful(pick, build)
        learned.append(pick)
    return learned, tally


def paths_of(build: str) -> list[str]:
    out = []
    for m in petpower.PATHS.values():
        opts = m["options"]
        out.append(next((k for k, s in opts.items() if s.get("build") == build), next(iter(opts))))
    return out


def vec(talents: list[str], paths: list[str]) -> dict:
    m = mods_deep(talents + paths) if RULE["name"] == "aprofundar" else petpower.mods(talents + paths)
    out = {}
    for name, v in m.items():
        if name in petpower.MULT:
            out[name] = math.log(max(v, 1e-6))
        else:
            out[name] = float(v)
    return out


def dist(a: dict, b: dict) -> float:
    return sum(abs(a[k] - b[k]) for k in a)


def convergence(levels: list[int], seeds: int) -> None:
    builds = list(petpower.BUILDS)
    print("== os talentos de quem escolhe pela build (a média de", seeds, "sementes; elemento maré)")
    print(f"{'nível':>5} {'build':>7} {'talentos':>8} {'da build':>8} {'fora':>5} {'à força':>7} {'armadilha':>9}")
    for L in levels:
        for b in builds:
            t = [grow(s, b, L)[1] for s in range(seeds)]
            mean = lambda k: statistics.mean(x[k] for x in t)  # noqa: E731
            print(f"{L:>5} {b:>7} {mean('build') + mean('fora'):>8.1f} {mean('build'):>8.1f} {mean('fora'):>5.1f}"
                  f" {mean('forcado'):>7.1f} {mean('armadilha'):>9.1f}")
    print()
    print("== a distância entre os arquétipos (os talentos e as escolhas únicas; 0 = iguais)")
    print(f"{'nível':>5} " + " ".join(f"{a[:3]}×{b[:3]:>8}" for i, a in enumerate(builds) for b in builds[i + 1:])
          + "   só talentos: " + " ".join(f"{a[:3]}×{b[:3]}" for i, a in enumerate(builds) for b in builds[i + 1:]))
    for L in levels:
        cells, only = [], []
        for i, a in enumerate(builds):
            for b in builds[i + 1:]:
                d, d0 = [], []
                for s in range(seeds):
                    ta, tb = grow(s, a, L)[0], grow(s, b, L)[0]
                    d.append(dist(vec(ta, paths_of(a)), vec(tb, paths_of(b))))
                    d0.append(dist(vec(ta, []), vec(tb, [])))
                cells.append(statistics.mean(d))
                only.append(statistics.mean(d0))
        print(f"{L:>5} " + " ".join(f"{c:>12.2f}" for c in cells) + "   " + " ".join(f"{c:>7.2f}" for c in only))


def _deep_init() -> None:
    """Nos processos da bateria, a regra "aprofundar": o nível além do III vale (`k_of`)."""
    petpower.RANK_K = tuple(k_of(r) for r in range(1, 40))
    petpower.TALENT_RANKS = 39


TREE_KITS = {
    "golpe": ("firme", "impacto", "sangria", "letal", "certeiro"),
    "tanque": ("espinhos", "guarda", "casca", "vigor", "aparo"),
    "arcano": ("vastidao", "concentrado", "brilho", "canalizar", "selo_arcano"),
}


def tree_kit(level: int, build: str, nature: str, hybrid: bool = False) -> dict:
    """Compra pela mesma regra da Ficha, com uma segunda trilha nos kits híbridos."""
    core, _, second, third, fourth = TREE_KITS[build]
    chosen = [core, second, third, fourth]
    if hybrid:
        other = "golpe" if build == "tanque" else "tanque"
        chosen.insert(1, TREE_KITS[other][2])
    chosen.extend(key for key, spec in petpower.TALENTS.items()
                  if spec["build"] == build and spec.get("element", nature) == nature and key not in chosen)
    variants = {row[0]: row[1] for row in TREE_KITS.values()}
    order = []
    for key in chosen:
        attr, _ = pettalents.ATTRIBUTES[petpower.TALENTS[key]["build"]][0]
        fifth = f"{key}:5:{variants[key]}" if key in variants else f"{key}:5"
        order.extend((("talent", f"{key}:1"), ("talent", f"{key}:2"), ("gate", f"{key}:1:{attr}"),
                      ("talent", f"{key}:3"), ("gate", f"{key}:2:{attr}"), ("talent", f"{key}:4"), ("talent", fifth),
                      ("gate", f"{key}:3:{attr}"), ("gate", f"{key}:4:{attr}"), ("mastery", key)))
    state = {"talents": [], "talent_tree": pettalents.new_tree()}
    for action, arg in order[:pettalents.earned(level)]:
        if action == "gate":
            pettalents.buy_gate(state, level, nature, arg)
        elif action == "mastery":
            pettalents.buy_mastery(state, level, nature, arg)
        else:
            pettalents.buy_talent(state, level, nature, arg)
    return state


def arena(lutas: int, procs: int, levels: tuple[int, ...], gear: tuple | None) -> None:
    import arena_balance as ab  # noqa: PLC0415
    builds = list(petpower.BUILDS)
    rule = RULE["name"]
    kits = {}
    for name in ("hoje", rule):
        RULE["name"] = name
        kits[name] = {L: {b: (tree_kit(L, b, "mare") if name == "arvore" else {"talents": tuple(grow(7, b, L)[0])})
                            | {"paths": tuple(paths_of(b))} for b in builds} for L in levels}
    RULE["name"] = rule
    init = _deep_init if rule == "aprofundar" else None
    with ProcessPoolExecutor(procs, initializer=init) as pool:
        for L in levels:
            kit = kits[rule][L]
            print(f"== {rule}: o triângulo no nível {L} ({'épicos ' + str(gear[0]) if gear else 'sem itens'})")
            for i, a in enumerate(builds):
                for b in builds[i + 1:]:
                    r = ab.battery(pool, [dict(level=L, gear=gear, **kit[a]), dict(level=L, gear=gear, **kit[b])], lutas)
                    print(f"   {a} contra {b}: {a} vence {r['win']:.0%}")
            if rule != "hoje":
                for b in builds:  # o mesmo arquétipo, a regra nova contra a de hoje: o quanto a força cresce
                    r = ab.battery(pool, [dict(level=L, gear=gear, **kit[b]), dict(level=L, gear=gear, **kits["hoje"][L][b])], lutas)
                    print(f"   {b} ({rule}) contra {b} (hoje): vence {r['win']:.0%}")
                    if rule == "arvore":
                        other = tree_kit(L, b, "mare", hybrid=True) | {"paths": kit[b]["paths"]}
                        r = ab.battery(pool, [dict(level=L, gear=gear, **kit[b]), dict(level=L, gear=gear, **other)], lutas)
                        print(f"   {b} puro contra híbrido: vence {r['win']:.0%}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--niveis", default="30,60,90,120,150,180,240,300")
    ap.add_argument("--sementes", type=int, default=40)
    ap.add_argument("--arena", action="store_true")
    ap.add_argument("--lutas", type=int, default=40)
    ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--regra", default="hoje", choices=("hoje", "aprofundar", "arvore"))
    ap.add_argument("--equipamento", type=int, help="nível dos seis itens épicos de cada ficha")
    a = ap.parse_args()
    RULE["name"] = a.regra
    levels = tuple(int(x) for x in a.niveis.split(","))
    if a.regra == "arvore":
        for level in levels:
            print(f"Nível {level}: {pettalents.earned(level)} ponto(s) entre talentos e atributos.")
    else:
        convergence(levels, a.sementes)
    if a.arena:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        arena(a.lutas, a.procs, levels if a.regra == "arvore" else (60, 120, 240), (a.equipamento, "epico") if a.equipamento else None)


if __name__ == "__main__":
    main()
