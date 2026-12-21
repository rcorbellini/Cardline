"""A régua equilibrada do bichinho (o pedido do dono de 15/12/2026, na revisão dos talentos, `docs/bichinho-talentos-v2.md`):
"cuidado ao olhar os números da arena atual, os personagens estão muito distantes em poder de cada um, precisa medir de forma
equilibrada, comparando cruzando build x elemento [...] de preferência lvl 400+ todos e com set lendário fechado do seu tipo".

Aqui ninguém é de verdade: cada **célula** é uma build (golpe, arcano, tanque) num elemento (os seis e o sem elemento), no
mesmo nível, com as mesmas forças treinadas (`arena_balance.BUILDS["equilibrado"]`), o bichinho lendário (as forças de cada
nível pela raridade, `pet.level_gain`), os talentos pela árvore (`arena_balance.tree_kit`, ou a árvore v2 com `--v2`) e as seis
peças lendárias de um conjunto do tipo dela (`petgear.SETS`, o `build` de cada conjunto), no nível da faixa, com a pedra do
elemento dele (`petgear.MATCH`). O conjunto de cada build é o que a parte `conjuntos` mede como o melhor do tipo (`SET`).

As partes:

- `conjuntos`: cada conjunto lendário do tipo de cada build contra as outras duas builds (sem conjunto), nos seis elementos;
- `matriz`: as 21 células contra as 21, um contra um (o desafio da arena, metade com os papéis trocados). Mostra o triângulo,
  o triângulo pela relação dos elementos (a favor, contra, neutro, o mesmo), a força de cada célula e as soberanas;
- `seis`: a arena de seis com seis células sorteadas a cada rodada (sem repetir), até sobrar um: a parte das vitórias de cada
  célula em vezes a esperada (1 ÷ 6);
- `muro`: o muro de cada célula sozinha, sem os degraus da defesa (os graus dos marcos e o protegido, que param todos no mesmo
  nível), em cada jeito de leva (`--levas`): sem jeito, blindado, esquivo, regenerando e imune (o protegido em toda leva);
- `chefoes`: o dano de cada célula no chefão de evento (nivelado: a única luta que já iguala as forças, `petfighter.leveled`),
  nos doze chefões, sozinha;
- `soberana`: o detector (o critério de aceite do dono, 15/12/2026: "o que não pode existir, uma combinação soberana, tanto na
  arena quanto na defesa quanto nos chefes"), sobre o JSON das outras partes (`--ler`).

As alavancas da rodada (o dono, 15/12/2026: "talvez vamos ter que mudar a quantidade de atributo que ganha por lvl, ainda mais em
lendário"): `--nivel-forca K` (o que cada nível dá nas forças, no lendário: `pet.MON_RARITIES["lendario"]["level"]` vezes K) e
`--item-forca K` (a porcentagem das forças que o item lendário soma: `petgear.PCT["lendario"]` vezes K). Como todos são
lendários, "só o lendário" e "todos" são a mesma régua aqui; a diferença aparece entre bichinhos de raridade diferente (a parte
`raridade`: a lendária contra a comum, a mesma build e o mesmo elemento).

    PYTHONPATH=. python scripts/bichinho_equilibrio.py conjuntos
    PYTHONPATH=. python scripts/bichinho_equilibrio.py matriz seis muro chefoes --niveis 400,600 --saida /tmp/eq.json
    PYTHONPATH=. python scripts/bichinho_equilibrio.py soberana --ler /tmp/eq.json
    PYTHONPATH=. python scripts/bichinho_equilibrio.py matriz --item-forca 0.5 --nivel-forca 0.5
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import random
import statistics
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import arena_balance as AB  # noqa: E402

from cardline import pet, petarena, petdefense, petgear, petpower, petskills, pettalents  # noqa: E402

BUILDS = ("golpe", "arcano", "tanque")
ELEMENTS = tuple(pet.WHEEL) + ("neutro",)
SIDES = (("tanque", "golpe"), ("golpe", "arcano"), ("arcano", "tanque"))
GEAR = {400: 1960, 600: 2940}  # o nível do item de cada faixa (o 400 da régua de sempre, `arena_balance.TREE_LEVELS`; o 600 na mesma razão)
GEAR_RATIO = 4.9  # as outras faixas (o 1, o 50, o 120, o 220, o 310...) na mesma razão: o item da faixa é 4,9 vezes o nível
LEVELS = (1, 50, 100, 120, 200, 220, 310, 400, 600)  # as faixas em que os nós existem (a habilidade no 50, as pedras no 120 e no 220,
# o tanque completo no 310, o golpe e o arcano no 400): o item A1 do checklist dos talentos v2
SET = {"golpe": "dunas", "arcano": "abismo", "tanque": "bosque"}  # o melhor do tipo, pela parte `conjuntos` (15/12/2026)
RARITY = "lendario"
SPREAD = 200_000
LEVAS = ("nenhum", "blindado", "esquivo", "regenera", "imune")
LEVER = {"nivel": 1.0, "item": 1.0}
OPTS: dict = {}  # o que vai para cada processo: as alavancas, a árvore v2, as habilidades


def gear_level(level: int) -> int:
    """O nível do item da faixa: o da tabela, ou `GEAR_RATIO` vezes o nível (nunca abaixo de 5)."""
    return GEAR.get(level) or max(5, round(GEAR_RATIO * level))


# --- o bichinho da régua ------------------------------------------------------------------------------------------------

def _install(opts: dict) -> None:
    """Em cada processo: as alavancas, a árvore e as habilidades, e o `make` da régua no lugar do da bateria."""
    OPTS.clear()
    OPTS.update(opts)
    LEVER.update(opts.get("lever", {}))
    petgear.PCT["lendario"] = .60 * LEVER["item"]
    if opts.get("v2"):
        petskills.enable()
    if opts.get("identidade"):  # `--identidade`: o V5, os talentos de identidade sem a potência reduzida da arena
        petskills.enable(("identidade",))
    for build, order in (opts.get("ordem") or {}).items():  # `--ordem BUILD=a,b,c`: a ordem do galho trocada (os híbridos, as variantes)
        petskills.ORDER[build] = tuple(order)
    petpower.V2.update(opts.get("ajuste", {}))
    for c in opts.get("candidatas", ()):  # `--candidata CHAVE[:A_QUE_SAI]`: uma candidata no cardápio (o Ferrão), só nesta rodada
        key, _, rep = c.partition(":")
        petskills.candidate(key, rep or None)
    for key, field, value in opts.get("mexe", ()):  # SKILL.CAMPO ou TALENTO.CAMPO, só nesta rodada
        if key in petskills.SKILLS:
            petskills.SKILLS[key][field] = value
        else:
            petpower.TALENTS[key]["mod"][field] = value
    AB.make = _make_patched


_AB_MAKE = AB.make


def _make_patched(seed: int, **kw):
    gearset, rarity, skill = kw.pop("gearset", None), kw.pop("rarity", RARITY), kw.pop("skill", None)
    row, st, items = _AB_MAKE(seed, **kw)
    level = kw.get("level", 30)
    lever = LEVER["nivel"] if rarity == "lendario" or not OPTS.get("so_lendario") else 1.0  # `--so-lendario`: só a lendária muda
    extra = round((max(1, level) - 1) * pet.LEVEL_GAIN * pet.MON_RARITIES[rarity]["level"] * lever) - level
    st["stats"] = {s: max(1, v + extra) for s, v in st["stats"].items()}
    st["rarity"] = rarity
    if skill:
        st["ability"] = skill
    el = kw.get("element")
    for it in items:
        if gearset:
            it["source"] = f"defesa:{gearset}"
        if el in petgear.GEMS:
            it["element"] = el
    return row, st, items


def kit(build: str, level: int, element: str) -> dict:
    if OPTS.get("v2"):
        return petskills.tree_kit(build, level, element)
    return AB.tree_kit(build, level, element=element)


def cell(build: str, element: str, level: int, gearset: str | None = "tipo", skill: str | None = None) -> dict:
    gs = SET[build] if gearset == "tipo" else gearset
    inherited = (OPTS.get("item_de") or {})  # `--item-de BUILD=NÍVEL`: os itens herdados (o sucessor com as peças do antecessor)
    item = inherited.get(build) or inherited.get("todas") or gear_level(level)
    spec = dict(level=level, gear=(item, "lendario"), gearset=gs, **kit(build, level, element))
    if skill:
        spec["skill"] = skill
    return spec


def unlocked(spec: dict, build: str) -> bool:
    """A habilidade da build destrava no kit: os pontos do galho (os graus, os nós e as pedras) chegam a `petskills.NEED`."""
    return pettalents.branch_spent({"talents": spec["talents"], "talent_tree": spec["talent_tree"]}, build) >= petskills.NEED


def cells(level: int, builds: tuple = BUILDS) -> list[tuple[str, dict]]:
    """As células da régua: build × elemento (× a habilidade, com as habilidades ligadas e destravadas: nos níveis sem a
    habilidade, as nove não se comparam, o item A1)."""
    out = []
    for b in builds:
        for e in ELEMENTS:
            base = cell(b, e, level)
            menu = petskills.menu(b) if OPTS.get("skills") and unlocked(base, b) else (None,)
            for s in menu:
                out.append((f"{b}/{e}" + (f"/{s}" if s else ""), dict(base, skill=s) if s else base))
    return out


# --- as lutas ------------------------------------------------------------------------------------------------------------

def _duel(args):
    specs, k = args
    return AB.fight(specs, k)["winners"]


def duels(pool, games: list[tuple[dict, dict, int]], n: int) -> list[float]:
    jobs = []
    for a, b, base in games:
        for k in range(n):
            s = [dict(a, seed=base + 7 * k), dict(b, seed=base + 7 * k + 1)]
            jobs.append(((s[::-1] if k % 2 else s), k))
    res = list(pool.map(_duel, jobs, chunksize=4))
    out = []
    for g in range(len(games)):
        w = [0, 0]
        for k in range(n):
            first = 1 if k % 2 else 0
            win = res[g * n + k]
            w[0] += first in win
            w[1] += (1 - first) in win
        out.append(w[0] / max(1, w[0] + w[1]))
    return out


def relation(ea: str, eb: str) -> str:
    if ea == eb:
        return "o mesmo"
    if "neutro" in (ea, eb):
        return "sem elemento"
    r = pet.edge(ea, eb)
    return "a favor" if r > 0 else "contra" if r < 0 else "neutro"


def part_conjuntos(pool, a, out) -> None:
    level = a.niveis[0]
    print(f"\n== os conjuntos lendários de cada build (nível {level}, itens {gear_level(level)}), contra as outras duas sem conjunto, nos seis elementos")
    res = {}
    for b in BUILDS:
        foes = [x for x in BUILDS if x != b]
        for place, spec in petgear.SETS.items():
            if spec["build"] != b:
                continue
            games = []
            for i, e in enumerate(pet.WHEEL):
                for f in foes:
                    games.append((cell(b, e, level, place), cell(f, e, level, None), 1000 * (i + 1) + hash(f) % 997))
            w = duels(pool, games, a.lutas)
            res[f"{b}/{place}"] = round(statistics.mean(w), 3)
            print(f"   {b:7} {place:9} {statistics.mean(w):5.0%}   (contra {foes[0]} {statistics.mean(w[0::2]):4.0%}, contra {foes[1]} {statistics.mean(w[1::2]):4.0%})")
    out["conjuntos"] = res


def part_matriz(pool, a, out) -> None:
    for level in a.niveis:
        t0 = time.time()
        cs = cells(level)
        names = [n for n, _ in cs]
        pairs = list(itertools.combinations(range(len(cs)), 2))
        if a.so_triangulo:  # só os pares do triângulo (uma build contra outra): o A1 em todas as faixas, mais barato
            pairs = [(i, j) for i, j in pairs if build_of(names[i]) != build_of(names[j])]
        if a.com:  # só os pares em que uma das duas é desta build (a variante que só mexe nela)
            pairs = [(i, j) for i, j in pairs if a.com in (build_of(names[i]), build_of(names[j]))]
        games = [(cs[i][1], cs[j][1], SPREAD * (p + 1) + level + SEED_STEP * a.semente) for p, (i, j) in enumerate(pairs)]
        win = {}
        for (i, j), x in zip(pairs, duels(pool, games, a.lutas)):
            win[names[i], names[j]], win[names[j], names[i]] = x, 1 - x
        out.setdefault("matriz", {})[str(level)] = {f"{x}>{y}": round(v, 3) for (x, y), v in win.items()}
        print(f"\n== a matriz um contra um, nível {level}: {len(cs)} células, {len(pairs)} pares, {a.lutas} lutas cada ({time.time() - t0:.0f} s)")
        report_matrix(names, win)


def build_of(name: str) -> str:
    return name.split("/")[0]


def element_of(name: str) -> str:
    return name.split("/")[1]


def skill_of(name: str) -> str:
    parts = name.split("/")
    return parts[2] if len(parts) > 2 else "-"


NEAR = .90  # o confronto quase certo (o item A8): a vitória de um lado acima disso


def report_matrix(names: list[str], win: dict) -> None:
    for x, y in SIDES:
        vals = [v for (p, q), v in win.items() if build_of(p) == x and build_of(q) == y]
        if not vals:
            continue
        se = statistics.stdev(vals) / math.sqrt(len(vals)) if len(vals) > 1 else 0.0
        by_skill = defaultdict(list)
        for (p, q), v in win.items():
            if build_of(p) == x and build_of(q) == y:
                by_skill[skill_of(p), skill_of(q)].append(v)
        near = sum(v >= NEAR or v <= 1 - NEAR for v in vals)
        print(f"   {x} > {y}: {statistics.mean(vals):4.1%} (±{1.96 * se:.1%}); os pares acima de {NEAR:.0%} para um lado: {near} de {len(vals)}")
        if len(by_skill) > 1:
            print("      por habilidade (de quem deve vencer × do outro): " + " · ".join(
                f"{a_}×{b_} {statistics.mean(v):.0%}" for (a_, b_), v in sorted(by_skill.items())))
        by = defaultdict(list)
        for (p, q), v in win.items():
            if build_of(p) == x and build_of(q) == y:
                by[relation(element_of(p), element_of(q))].append(v)
        rel = " · ".join(f"{k} {statistics.mean(v):.0%}" for k, v in sorted(by.items()))
        print(f"      pela relação dos elementos (de quem deve vencer): {rel}")
    for b in BUILDS:  # a mesma build, elemento contra elemento: o elemento a favor vira o par?
        by = defaultdict(list)
        for (p, q), v in win.items():
            if build_of(p) == b == build_of(q):
                by[relation(element_of(p), element_of(q))].append(v)
        if by:
            print(f"   {b} contra {b}: " + " · ".join(f"{k} {statistics.mean(v):.0%}" for k, v in sorted(by.items())))
    force = {n: statistics.mean([v for (p, q), v in win.items() if p == n] or [.5]) for n in names}
    top = sorted(force.items(), key=lambda kv: -kv[1])
    print("   as mais fortes (a vitória média contra todas): " + "; ".join(f"{n} {v:.0%}" for n, v in top[:6]))
    print("   as mais fracas: " + "; ".join(f"{n} {v:.0%}" for n, v in top[-4:]))
    s = sovereign_duel(names, win)
    print("   soberanas no um contra um: " + ("; ".join(s) or "nenhuma"))


# o critério da combinação soberana (o dono, 15/12/2026; seção 8 do documento). No um contra um: ninguém a vence (a vitória dela
# fica acima de `LOSS` contra todas), ou ela vence por `BIG` ou mais mais da metade das outras (a régua `dominantes` de 11/12)
LOSS, BIG = .45, .75
SIX_TOP = 2.0  # na arena de seis: vence o dobro (ou mais) das rodadas esperadas
WALL_TOP = .10  # nos chefões: tira mais de 10% acima da segunda
WALL_SHARE = .01  # no muro: passa 1% mais níveis que a segunda (uns 24 níveis no 2.400)


def sovereign_duel(names: list[str], win: dict) -> list[str]:
    out = []
    for n in names:
        row = {q: v for (p, q), v in win.items() if p == n}
        if all(v >= LOSS for v in row.values()):
            out.append(f"{n} (ninguém a vence; a pior {min(row.values()):.0%})")
        elif sum(v >= BIG for v in row.values()) > len(row) / 2:
            out.append(f"{n} (vence por 75%+ {sum(v >= BIG for v in row.values())} de {len(row)})")
    return out


SEED_STEP = 7_919  # `--semente N`: cada semente desloca as sementes de todos os bichinhos e das lutas (D2: várias sementes)


def _arena(args):
    """Uma rodada da arena de seis células: `seis` (até sobrar um, sem volta: a régua de 15/12) ou `ciclo` (a arena de verdade,
    a diária e a Noite: `pet.ROUND_FIGHT` segundos com volta em `pet.RESPAWN`, a areia que fecha e o placar de `petarena.score`).
    Devolve o que cada um fez: quem ficou por último, os pontos, os abates (de quem em quem), o dano dado e as habilidades."""
    picks, k, level, mode, seed0 = args
    now = AB.NOW + k * 3 * 3600
    fighters = [petarena.fighter(*AB.make(**dict(spec, seed=seed0 + 13 * k + i)), now) for i, (_, spec) in enumerate(picks)]
    side = petarena.pacts(fighters, k, None)
    if mode == "ciclo":
        winners, rp = petarena.brawl(fighters, side, now, k, limit=pet.ROUND_FIGHT, last=True, hunt=False, respawn=pet.RESPAWN)
        acts = petarena.score(rp, side, winners[0])
    else:
        winners, rp = petarena.brawl(fighters, side, now, k, petarena.TIME, last=True, hunt=False)
        acts = None
    n = len(picks)
    dealt = [0.0] * n
    hits: dict[int, list] = {}
    for sh in rp["shots"]:
        if sh[1] >= 0 and sh[1] != sh[2] and sh[3] > 0 and sh[4] not in (7, 10):
            dealt[sh[1]] += sh[3]
            hits.setdefault(sh[2], []).append(sh)
    kills = []  # [quem abateu, quem caiu]: o último que acertou antes da queda (a regra do placar)
    for t, down in rp["downs"]:
        got = [sh for sh in hits.get(down, []) if sh[0] <= t]
        if got:
            kills.append([got[-1][1], down])
    used = Counter(sk[1] for sk in rp.get("skills", ()))
    rec = {"n": [x for x, _ in picks], "w": winners[0], "d": [round(x) for x in dealt], "k": kills, "u": [used[i] for i in range(n)],
           "q": [sum(1 for d in rp["downs"] if d[1] == i) for i in range(n)]}
    if acts:
        rec["p"] = [a["pontos"] for a in acts]
        rec["a"] = [[a["abate"], a["ajuda"], a["time"], a["ultimo"]] for a in acts]
    return rec


def ratios(recs: list[dict], key: str) -> dict[str, list[float]]:
    """O valor de cada célula em cada rodada em que ela entrou, em vezes o esperado: `w` (ficou por último: 6 ou 0) ou `p` (os
    pontos dela ÷ a média da rodada)."""
    out: dict[str, list[float]] = defaultdict(list)
    for r in recs:
        if key == "w":
            for i, name in enumerate(r["n"]):
                out[name].append(len(r["n"]) * (i == r["w"]))
        else:
            mean = sum(r["p"]) / len(r["p"]) or 1.0
            for i, name in enumerate(r["n"]):
                out[name].append(r["p"][i] / mean)
    return out


def boot(recs: list[dict], key: str, group, reps: int = 400, seed: int = 1) -> dict[str, tuple[float, float, float]]:
    """O valor de cada grupo (a build, a habilidade) e o intervalo de 95% por reamostragem das rodadas (o item D2: a incerteza
    declarada). `group` diz de que grupo é cada célula."""
    def value(sample):
        acc: dict[str, list[float]] = defaultdict(list)
        for name, xs in ratios(sample, key).items():
            acc[group(name)].append(statistics.mean(xs))
        return {g: statistics.mean(v) for g, v in acc.items()}
    point = value(recs)
    rng = random.Random(seed)
    draws = [value([recs[rng.randrange(len(recs))] for _ in recs]) for _ in range(reps)]
    out = {}
    for g, v in point.items():
        xs = sorted(d.get(g, v) for d in draws)
        out[g] = (v, xs[int(.025 * reps)], xs[int(.975 * reps) - 1])
    return out


def cell_ci(xs: list[float]) -> tuple[float, float, float]:
    """A média de uma célula e o intervalo de 95% pela aproximação normal (a célula entra umas 6 ÷ 63 das rodadas)."""
    m = statistics.mean(xs)
    se = statistics.stdev(xs) / math.sqrt(len(xs)) if len(xs) > 1 else float("inf")
    return m, m - 1.96 * se, m + 1.96 * se


def _arena_part(pool, a, out, mode: str) -> None:
    """A arena de seis (`seis`) ou o ciclo de verdade (`ciclo`): as rodadas, o valor de cada build e de cada célula com o intervalo,
    e as que passam do dobro (com o intervalo que cruza o 2, a confirmar: o item D2)."""
    for level in a.niveis:
        cs = cells(level)
        rng = random.Random(level * 1000 + a.semente)
        seed0 = 900_000 + SEED_STEP * a.semente
        base = 100_000 * a.semente
        forced = [c for c in cs if c[0] in (a.forca or ())]
        jobs = []
        for k in range(a.rodadas):  # `--forca CÉLULA`: ela entra em toda rodada (a confirmação das que ficam na beira)
            pick = forced[:1] + rng.sample([c for c in cs if c not in forced[:1]], 6 - len(forced[:1]))
            jobs.append((pick, base + k, level, mode, seed0))
        recs = list(pool.map(_arena, jobs, chunksize=2))
        out.setdefault(mode + "_rodadas", {})[str(level)] = recs
        keys = ("w", "p") if mode == "ciclo" else ("w",)
        label = {"w": "fica por último", "p": "os pontos do placar"}
        print(f"\n== {'o ciclo de verdade (com volta, o placar)' if mode == 'ciclo' else 'a arena de seis (até sobrar um)'}, nível {level}: "
              f"{a.rodadas} rodadas de seis células sorteadas, semente {a.semente}; em vezes o esperado (1 = a média)")
        for key in keys:
            byb = boot(recs, key, build_of)
            share = {nm: cell_ci(xs) for nm, xs in ratios(recs, key).items()}
            out.setdefault(mode if key == "w" and mode == "seis" else f"{mode}_{key}", {})[str(level)] = {nm: round(v[0], 3) for nm, v in share.items()}
            print(f"   {label[key]}: " + " · ".join(f"{b} {v[0]:.2f} [{v[1]:.2f}-{v[2]:.2f}]" for b, v in sorted(byb.items(), key=lambda kv: BUILDS.index(kv[0]))))
            if any(len(nm.split("/")) > 2 for nm in share):
                bys = boot(recs, key, lambda nm: nm.split("/")[0] + "/" + (nm.split("/")[2] if len(nm.split("/")) > 2 else "-"))
                print("      por habilidade: " + " · ".join(f"{g} {v[0]:.2f} [{v[1]:.2f}-{v[2]:.2f}]" for g, v in sorted(bys.items())))
            top = sorted(share.items(), key=lambda kv: -kv[1][0])
            print("      as que mais rendem: " + "; ".join(f"{nm} {v[0]:.2f} [{v[1]:.2f}-{v[2]:.2f}]" for nm, v in top[:5]))
            print("      as que menos rendem: " + "; ".join(f"{nm} {v[0]:.2f}" for nm, v in top[-3:]))
            over = [(nm, v) for nm, v in top if v[0] >= SIX_TOP]
            edge = [(nm, v) for nm, v in top if v[0] < SIX_TOP <= v[2]]
            print(f"      acima do dobro: " + ("; ".join(f"{nm} {v[0]:.2f} [{v[1]:.2f}-{v[2]:.2f}]" for nm, v in over) or "nenhuma")
                  + f"; na beira (o intervalo cruza o 2): {len(edge)}")
        if mode == "ciclo":  # o valor de derrubar: de quem em quem saem os abates, e o dano dado por build
            km = Counter()
            for r in recs:
                for killer, down in r["k"]:
                    km[build_of(r["n"][killer]), build_of(r["n"][down])] += 1
            tot = sum(km.values()) or 1
            print("   os abates (quem derruba quem, a parte de todos): " + " · ".join(
                f"{x}→{y} {km[x, y] / tot:.0%}" for x in BUILDS for y in BUILDS if km[x, y]))
            parts = defaultdict(lambda: [0, 0, 0, 0])
            for r in recs:
                for i, nm in enumerate(r["n"]):
                    for j in range(4):
                        parts[build_of(nm)][j] += r["a"][i][j]
            seen = Counter(build_of(nm) for r in recs for nm in r["n"])
            print("   por rodada (abate · ajuda · time · último): " + " · ".join(
                f"{b} {' / '.join(f'{x / seen[b]:.2f}' for x in parts[b])}" for b in BUILDS if seen[b]))


def part_seis(pool, a, out) -> None:
    _arena_part(pool, a, out, "seis")


def part_ciclo(pool, a, out) -> None:
    _arena_part(pool, a, out, "ciclo")


def _levas(kind: str) -> None:
    """A defesa sem os degraus (os graus e o protegido) e com um jeito de leva só, em toda leva que pode ter jeito."""
    petdefense.GRADES = ()
    petdefense.PROTECTED = ((1, 2),) if kind == "imune" else ((10 ** 9, 2),)  # sem o protegido: um nível que ninguém alcança
    petdefense.MODS.clear()
    spec = {"blindado": {"label": "blindado", "from": 1, "armor": .2}, "esquivo": {"label": "esquivo", "from": 1, "dodge": .15},
            "regenera": {"label": "regenera", "from": 1}}.get(kind)
    if spec:
        petdefense.MODS[kind] = spec
    if kind == "regenera" and not getattr(petdefense, "_regen_patch", False):
        plain = petdefense._monster

        def regen(kind_, spec_, base, t, element, mod):
            m = plain(kind_, spec_, base, t, element, mod)
            if mod == "regenera":
                m["regen"] += .03
            return m
        petdefense._monster = regen
        petdefense._regen_patch = True


def _wall(args):
    name, spec, place, leva = args
    import bichinho_muro as MU
    _levas(leva)
    r, st, it = AB.make(**dict(spec, seed=7))
    f = MU.fighter(r, st, it, AB.NOW, place)
    return name, leva, MU.wall(place, f)


def part_muro(pool, a, out) -> None:
    for level in a.niveis:
        cs = cells(level)
        jobs = [(n, spec, a.lugar, leva) for n, spec in cs for leva in a.levas]
        got = {(n, leva): w for n, leva, w in pool.map(_wall, jobs, chunksize=1)}
        out.setdefault("muro", {})[str(level)] = {f"{n}|{leva}": w for (n, leva), w in got.items()}
        print(f"\n== o muro, nível {level}, {a.lugar}, sem os degraus (os graus e o protegido): por jeito de leva")
        print(f"   {'célula':22} " + " ".join(f"{x:>9}" for x in a.levas))
        for b in BUILDS:
            ns = [n for n, _ in cs if build_of(n) == b]
            print(f"   {b + ' (média)':22} " + " ".join(f"{math.exp(statistics.mean(math.log(got[n, x]) for n in ns)):9.0f}" for x in a.levas))
        for x in a.levas:
            best = sorted(((got[n, x], n) for n, _ in cs), reverse=True)
            print(f"   {x:9}: a melhor {best[0][1]} {best[0][0]}, a segunda {best[1][1]} {best[1][0]}, a pior {best[-1][1]} {best[-1][0]}")


def _boss(args):
    import bichinho_chefoes_habilidades as H
    from cardline import petreunion as R
    place, items, level, seeds = args
    out = {}
    for name, spec in items:
        r, st, it = AB.make(**dict(spec, seed=11))
        p = R.brawler(r, st, it, AB.NOW, place, True) | {"awake": True, "auto_k": 0}
        out[name] = H.run(place, "evento", [p], (0,), seeds)[0][0]
    return place, out


def part_chefoes(pool, a, out) -> None:
    from cardline import petreunion as R
    places = [x for x in petdefense.BOSSES if x in R.ROLE_OF]
    for level in a.niveis:
        cs = cells(level)
        res = dict(pool.map(_boss, [(x, cs, level, a.sementes) for x in places]))
        out.setdefault("chefoes", {})[str(level)] = res
        print(f"\n== os chefões de evento (nivelado), nível {level}: o dano de cada célula sozinha, em vezes a média das células")
        rel = {n: statistics.mean(res[x][n] / statistics.mean(res[x].values()) for x in places) for n, _ in cs}
        byb = {b: statistics.mean(v for n, v in rel.items() if build_of(n) == b) for b in BUILDS}
        print("   por build: " + " · ".join(f"{b} {v:.2f}" for b, v in byb.items()))
        for x in places:
            best = sorted(res[x].items(), key=lambda kv: -kv[1])
            mean = statistics.mean(res[x].values())
            print(f"   {x:9}: a melhor {best[0][0]} {best[0][1] / mean:.2f}, a segunda {best[1][0]} {best[1][1] / mean:.2f}, a pior {best[-1][0]} {best[-1][1] / mean:.2f}")
        top = sorted(rel.items(), key=lambda kv: -kv[1])
        print("   as que mais tiram na média dos doze: " + "; ".join(f"{n} {v:.2f}" for n, v in top[:5]))


def load(paths: str) -> dict:
    """Um ou mais JSON da régua (separados por vírgula), juntos: cada parte e cada nível do último que o traz."""
    data: dict = {}
    for path in paths.split(","):
        for key, val in json.loads(Path(path).read_text()).items():
            if isinstance(val, dict) and isinstance(data.get(key), dict):
                data[key].update(val)
            else:
                data[key] = val
    return data


def part_soberana(path: str) -> None:
    """O detector sobre o JSON gravado: onde cada combinação (a build e o elemento, com qualquer habilidade) lidera, e a soberana,
    a que lidera em dois campos ou mais (o um contra um, a arena de seis, o muro, os chefões)."""
    data = load(path)
    combo = lambda name: "/".join(name.split("/")[:2])  # noqa: E731 (a habilidade é escolha da build: a combinação é build/elemento)
    for level in sorted({*data.get("matriz", {}), *data.get("seis", {}), *data.get("ciclo_p", {}), *data.get("muro", {}), *data.get("chefoes", {})}, key=int):
        flags: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
        grid = data.get("matriz", {}).get(level)
        if grid:
            win = {tuple(k.split(">")): v for k, v in grid.items()}
            for s_ in sovereign_duel(sorted({p for p, _ in win}), win):
                flags[combo(s_.split(" (")[0])]["um contra um"].append(s_)
        for n, v in data.get("seis", {}).get(level, {}).items():
            if v >= SIX_TOP:
                flags[combo(n)]["arena de seis"].append(f"{n} {v:.2f}")
        for n, v in data.get("ciclo_p", {}).get(level, {}).items():  # a arena de verdade: o placar do ciclo (o dobro dos pontos da média)
            if v >= SIX_TOP:
                flags[combo(n)]["o placar da arena"].append(f"{n} {v:.2f}")
        wall = data.get("muro", {}).get(level, {})
        for leva in sorted({k.split("|")[1] for k in wall}):
            vals = sorted(((v, k.split("|")[0]) for k, v in wall.items() if k.endswith("|" + leva)), reverse=True)
            if len(vals) > 1 and vals[0][0] >= vals[1][0] * (1 + WALL_SHARE):
                flags[combo(vals[0][1])]["muro"].append(f"{leva} {vals[0][0]} contra {vals[1][0]}")
        boss = data.get("chefoes", {}).get(level, {})
        led = Counter()
        for x, row in boss.items():
            vals = sorted(row.items(), key=lambda kv: -kv[1])
            led[build_of(vals[0][0])] += 1
            if len(vals) > 1 and vals[0][1] >= vals[1][1] * (1 + WALL_TOP):
                flags[combo(vals[0][0])]["chefões"].append(f"{x} {vals[0][1] / vals[1][1]:.2f}× a segunda")
        print(f"\n== nível {level}: as soberanas (lideram em dois campos ou mais) e as que lideram um")
        if boss:
            print("   os chefões liderados por build: " + " · ".join(f"{b} {led[b]}" for b in BUILDS))
        for n, where in sorted(flags.items(), key=lambda kv: -len(kv[1])):
            mark = "SOBERANA" if len(where) >= 2 else "lidera"
            print(f"   {mark:8} {n}: " + "; ".join(f"{k} ({', '.join(v[:3])}{' ...' if len(v) > 3 else ''})" for k, v in where.items()))
        if not flags:
            print("   nenhuma")


# --- o detector com as categorias da revisão 2 (§5.4, o item D1) ------------------------------------------------------------
# Os limites abaixo são propostas declaradas (a revisão: "não se define uma faixa universal de viabilidade sem dados"): a régua
# mostra o número e o intervalo, e a categoria é o primeiro filtro, não o veredito.
UNVIABLE_DUEL = .50  # a build que não vence o lado do triângulo que deveria vencer
UNVIABLE_ARENA = .80  # a build com menos de 80% dos pontos da média no placar da arena (com o intervalo inteiro abaixo de 0,9)
UNVIABLE_LAST = .50  # a build que fica por último em menos da metade do esperado (a régua de 15/12; o 0,33 do golpe)
SKILL_GAP = .10  # a habilidade que vence as outras duas da build por 10 pontos ou mais, nos dois campos: a escolha obrigatória
NODE_TOLL = .30  # o nó cuja falta faz a variante vencer a gêmea em 30% ou menos: o nó obrigatório (com os outros bem acima)


def part_detector(path: str) -> None:
    """As categorias da revisão 2 sobre os JSON da régua: a soberania (a de sempre), o domínio local com o intervalo (confirmado ou
    na beira), a inviabilidade (a build e a habilidade sistematicamente abaixo no papel dela) e a escolha obrigatória (a habilidade
    que manda nos dois campos, o nó que não se troca). A regressão entre gerações é a régua C (outra sessão)."""
    part_soberana(path)
    data = load(path)
    levels = sorted({*data.get("matriz", {}), *data.get("ciclo_p", {}), *data.get("seis", {}), *data.get("variantes", {})}, key=int)
    for level in levels:
        print(f"\n== nível {level}: as categorias da revisão 2")
        grid = {tuple(k.split(">")): v for k, v in data.get("matriz", {}).get(level, {}).items()}
        recs = data.get("ciclo_rodadas", {}).get(level)
        last = data.get("seis_rodadas", {}).get(level)
        # os confrontos quase certos (o A8): de quem deve vencer, acima de `NEAR`, por par de habilidades e pela relação do elemento
        for x, y in SIDES:
            rows = [(p_, q, v) for (p_, q), v in grid.items() if build_of(p_) == x and build_of(q) == y]
            if not rows:
                continue
            near = [(p_, q, v) for p_, q, v in rows if v >= NEAR]
            by_sk, by_rel = Counter(), Counter()
            all_sk, all_rel = Counter(), Counter()
            for p_, q, v in rows:
                all_sk[skill_of(p_), skill_of(q)] += 1
                all_rel[relation(element_of(p_), element_of(q))] += 1
            for p_, q, v in near:
                by_sk[skill_of(p_), skill_of(q)] += 1
                by_rel[relation(element_of(p_), element_of(q))] += 1
            upset = sum(v <= 1 - NEAR for _, _, v in rows)
            print(f"   quase certos {x} > {y}: {len(near)} de {len(rows)} a favor de quem deve vencer, {upset} ao contrário; "
                  "pela relação: " + " · ".join(f"{k} {by_rel[k] / all_rel[k]:.0%}" for k in sorted(all_rel)) + "; os pares de habilidade com mais: "
                  + " · ".join(f"{a_}×{b_} {n / all_sk[a_, b_]:.0%}" for (a_, b_), n in by_sk.most_common(3)))
        # o domínio local, com o intervalo: no placar e no último em pé, a célula acima do dobro, confirmada ou na beira
        for label, rr, key in (("o placar da arena", recs, "p"), ("o último em pé (sem volta)", last, "w")):
            if not rr:
                continue
            share = {nm: cell_ci(xs) for nm, xs in ratios(rr, key).items()}
            sure = [f"{nm} {v[0]:.2f} [{v[1]:.2f}-{v[2]:.2f}]" for nm, v in share.items() if v[1] >= SIX_TOP]
            edge = [f"{nm} {v[0]:.2f} [{v[1]:.2f}-{v[2]:.2f}]" for nm, v in share.items() if v[0] < SIX_TOP <= v[2] or v[1] < SIX_TOP <= v[0]]
            print(f"   domínio local em {label}: confirmadas {len(sure)}" + (f" ({'; '.join(sure[:4])})" if sure else "")
                  + f"; na beira (o intervalo cruza o 2) {len(edge)}" + (f" ({'; '.join(sorted(edge)[:4])}{' ...' if len(edge) > 4 else ''})" if edge else ""))
        # a inviabilidade da build: o lado do triângulo que ela devia vencer, o placar e o último em pé
        for b in BUILDS:
            notes = []
            fav = [v for (p_, q), v in grid.items() if build_of(p_) == b and build_of(q) == BEATS[b]]
            if fav and statistics.mean(fav) < UNVIABLE_DUEL:
                notes.append(f"vence {BEATS[b]} só em {statistics.mean(fav):.0%}")
            if recs:
                v = boot(recs, "p", build_of).get(b)
                if v and v[0] < UNVIABLE_ARENA and v[2] < .9:
                    notes.append(f"o placar {v[0]:.2f} [{v[1]:.2f}-{v[2]:.2f}]")
            if last:
                v = boot(last, "w", build_of).get(b)
                if v and v[0] < UNVIABLE_LAST:
                    notes.append(f"o último em pé {v[0]:.2f} [{v[1]:.2f}-{v[2]:.2f}]")
            print(f"   inviabilidade da build {b}: " + ("; ".join(notes) if notes else "não"))
        # a habilidade: a inviável (bem abaixo das outras da build) e a obrigatória (bem acima das duas, nos dois campos)
        for b in BUILDS:
            skills = sorted({skill_of(p_) for p_, _ in grid if build_of(p_) == b} - {"-"})
            if len(skills) < 2:
                continue
            duel = {sk: statistics.mean(v for (p_, q), v in grid.items() if build_of(p_) == b and skill_of(p_) == sk) for sk in skills}
            arena = {}
            if recs:
                bys = boot(recs, "p", lambda nm: skill_of(nm) if build_of(nm) == b else "_")
                arena = {sk: bys[sk][0] for sk in skills if sk in bys}
            line = " · ".join(f"{sk} {duel[sk]:.0%}" + (f"/{arena[sk]:.2f}" if sk in arena else "") for sk in skills)
            verdict = []
            for sk in skills:
                others = [x for x in skills if x != sk]
                if all(duel[sk] - duel[x] >= SKILL_GAP for x in others) and (not arena or all(arena.get(sk, 0) - arena.get(x, 0) >= SKILL_GAP for x in others)):
                    verdict.append(f"{sk} OBRIGATÓRIA")
                if all(duel[x] - duel[sk] >= SKILL_GAP for x in others) and (not arena or all(arena.get(x, 0) - arena.get(sk, 0) >= SKILL_GAP for x in others)):
                    verdict.append(f"{sk} inviável")
            print(f"   as habilidades do {b} (a vitória contra todas no um contra um / o placar): {line}" + (f" → {'; '.join(verdict)}" if verdict else ""))
        # o nó obrigatório: a ablação (a variante sem o nó, com o orçamento mantido, contra a gêmea)
        for b, rows in (data.get("variantes", {}).get(level) or {}).items():
            abl = {n: r for n, r in rows.items() if n.startswith("sem ")}
            if not abl:
                continue
            med = statistics.median(r["contra_gemea"] for r in abl.values())
            toll = [f"{n[4:]} ({r['contra_gemea']:.0%})" for n, r in abl.items() if r["contra_gemea"] <= NODE_TOLL and med > NODE_TOLL + .1]
            worst = sorted(abl.items(), key=lambda kv: kv[1]["contra_gemea"])[:3]
            print(f"   os nós do {b} (a variante sem ele contra a gêmea; a mediana {med:.0%}): os que mais pesam "
                  + ", ".join(f"{n[4:]} {r['contra_gemea']:.0%} (ciclo {r['ciclo'][0] - r['ciclo'][1]:+.2f})" for n, r in worst)
                  + (f" → OBRIGATÓRIOS: {', '.join(toll)}" if toll else " → nenhum obrigatório"))


def part_raridade(pool, a, out) -> None:
    """A distância que a raridade do bichinho abre: a lendária contra a comum, a mesma build, o mesmo elemento e os mesmos
    itens (o dono, 15/12/2026: "talvez diminuir de todos ou apenas do lendário ajudaria"). Com `--nivel-forca`, o depois."""
    for level in a.niveis:
        print(f"\n== a raridade, nível {level}: a lendária contra a comum (as forças do nível ×{LEVER['nivel']} no lendário)")
        res = {}
        for b in BUILDS:
            games = [(cell(b, e, level) | {"rarity": "lendario"}, cell(b, e, level) | {"rarity": "comum"}, 5000 * (i + 1)) for i, e in enumerate(pet.WHEEL)]
            res[b] = statistics.mean(duels(pool, games, a.lutas))
            r, st, _ = _make_patched(1, **{k: v for k, v in (cell(b, "mare", level) | {"rarity": "lendario"}).items() if k != "rarity"} , rarity="lendario")
            r2, st2, _ = _make_patched(1, **{k: v for k, v in cell(b, "mare", level).items()}, rarity="comum")
            print(f"   {b:7} a lendária vence {res[b]:4.0%}   (a força treinada: {sum(st['stats'].values())} contra {sum(st2['stats'].values())})")
        out.setdefault("raridade", {})[str(level)] = res


# --- as variantes: a ablação (D3) e as alternativas de cada build (V1, V2) ----------------------------------------------------
# Cada variante é uma ordem do galho trocada (a mesma conta de `petskills.tree_kit`), medida de três jeitos, sempre pareada com a
# gêmea padrão (a mesma build, o mesmo elemento e a mesma habilidade): o duelo direto (a variante contra a gêmea), o triângulo (contra
# as outras builds, os dois lados) e o ciclo de verdade (a mesma rodada com a variante e com a gêmea no mesmo lugar).
# o que recebe os pontos que sobram (com a trava do grau III, cada talento de fora para no II: a lista segue)
FILL = {"golpe": ("vigor", "casca", "espinhos", "provocar"), "arcano": ("vigor", "casca", "espinhos", "provocar"),
        "tanque": ("eco_arcano", "firme", "letal", "fresta_arcana")}
LOSES_TO = {"golpe": "tanque", "arcano": "golpe", "tanque": "arcano"}  # a build que vence cada uma (o triângulo)
BEATS = {v: k for k, v in LOSES_TO.items()}


def variants(spec: str, build: str) -> dict[str, tuple]:
    """As variantes de uma rodada. `ablacao`: cada nó do galho sai, e os pontos dele vão para os de fora (`FILL`, o orçamento
    mantido); `NOME=a,b,c`: uma ordem dada."""
    base = tuple(petskills.ORDER[build])
    if spec == "ablacao":
        return {f"sem {x}": tuple(k for k in base if k != x) + FILL[build] for x in base}
    name, _, order = spec.partition("=")
    return {name: tuple(order.split(","))}


def _twin_six(args):
    """Uma rodada do ciclo com a variante num lugar e, na mesma semente, a gêmea padrão no mesmo lugar: os pontos de cada uma."""
    picks, slot, twin, k, level, seed0 = args
    a = _arena((picks, k, level, "ciclo", seed0))
    b = _arena((picks[:slot] + [twin] + picks[slot + 1:], k, level, "ciclo", seed0))
    ra = a["p"][slot] / (sum(a["p"]) / len(a["p"]) or 1.0)
    rb = b["p"][slot] / (sum(b["p"]) / len(b["p"]) or 1.0)
    return ra, rb


def part_variantes(pool, a, out) -> None:
    for level in a.niveis:
        base_cells = dict(cells(level))
        for build in a.builds:
            keep = tuple(petskills.ORDER[build])
            for spec in a.variante:
                for name, order in variants(spec, build).items():
                    petskills.ORDER[build] = order
                    try:
                        var = dict(cells(level, (build,)))
                    finally:
                        petskills.ORDER[build] = keep
                    twins = [(n, var[n], base_cells[n]) for n in var if n in base_cells]
                    if not twins:  # a variante tirou a habilidade (menos de 10 pontos no galho): compara com a gêmea sem ela
                        twins = [(n, var[n], base_cells[n + "/" + petskills.menu(build)[0]]) for n in var if n + "/" + petskills.menu(build)[0] in base_cells]
                    rng = random.Random(f"{level}:{build}:{name}")
                    direct = duels(pool, [(v, d, 4_000_000 + 97 * i + SEED_STEP * a.semente) for i, (_, v, d) in enumerate(twins)], a.lutas)
                    sides = {}
                    for other, label in ((BEATS[build], "vence"), (LOSES_TO[build], "perde")):
                        foes = [spec_ for n, spec_ in base_cells.items() if build_of(n) == other]
                        games = [(v, rng.choice(foes), 5_000_000 + 131 * i + SEED_STEP * a.semente) for i, (_, v, _) in enumerate(twins) for _ in range(3)]
                        base_games = [(d, f, s_) for (_, _, d), (_, f, s_) in zip([t for t in twins for _ in range(3)], games)]
                        x, y = duels(pool, games, max(2, a.lutas // 2)), duels(pool, base_games, max(2, a.lutas // 2))
                        sides[label] = (statistics.mean(x), statistics.mean(y))
                    jobs = []
                    pool_cells = list(base_cells.items())
                    for k in range(a.rodadas):
                        n_, v_, d_ = twins[k % len(twins)]
                        others = rng.sample([c for c in pool_cells if c[0] != n_], 5)
                        slot = rng.randrange(6)
                        picks = others[:slot] + [(n_, v_)] + others[slot:]
                        jobs.append((picks, slot, (n_, d_), 7_000_000 + k + 100_000 * a.semente, level, 950_000 + SEED_STEP * a.semente))
                    six = list(pool.map(_twin_six, jobs, chunksize=2))
                    diff = [x - y for x, y in six]
                    se = statistics.stdev(diff) / math.sqrt(len(diff)) if len(diff) > 1 else 0.0
                    row = {"contra_gemea": statistics.mean(direct), "vence": sides["vence"], "perde": sides["perde"],
                           "ciclo": (statistics.mean(x for x, _ in six), statistics.mean(y for _, y in six)), "ciclo_ic": 1.96 * se}
                    out.setdefault("variantes", {}).setdefault(str(level), {}).setdefault(build, {})[name] = row
                    print(f"   {level} {build:7} {name:24} contra a gêmea {row['contra_gemea']:4.0%} · contra {BEATS[build]} {sides['vence'][0]:4.0%} (a gêmea {sides['vence'][1]:4.0%})"
                          f" · contra {LOSES_TO[build]} {sides['perde'][0]:4.0%} (a gêmea {sides['perde'][1]:4.0%}) · ciclo {row['ciclo'][0]:.2f} (a gêmea {row['ciclo'][1]:.2f}, Δ {row['ciclo'][0] - row['ciclo'][1]:+.2f} ±{row['ciclo_ic']:.2f})",
                          flush=True)


PARTS = {"raridade": part_raridade, "conjuntos": part_conjuntos, "matriz": part_matriz, "seis": part_seis, "ciclo": part_ciclo,
         "muro": part_muro, "chefoes": part_chefoes, "variantes": part_variantes}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("parts", nargs="+", choices=list(PARTS) + ["soberana", "detector"])
    p.add_argument("--niveis", default="400")
    p.add_argument("--lutas", type=int, default=16, help="as lutas de cada par do um contra um")
    p.add_argument("--rodadas", type=int, default=600, help="as rodadas da arena de seis")
    p.add_argument("--sementes", type=int, default=2, help="as sementes de cada chefão")
    p.add_argument("--com", help="na matriz, só os pares com esta build")
    p.add_argument("--item-de", action="append", default=[], help="BUILD=NÍVEL (ou todas=NÍVEL): o item herdado, acima da faixa")
    p.add_argument("--so-triangulo", action="store_true", help="na matriz, só os pares de builds diferentes (o triângulo)")
    p.add_argument("--semente", type=int, default=0, help="desloca as sementes de todos (D2: rodar de novo com outra e comparar)")
    p.add_argument("--forca", action="append", help="na arena de seis e no ciclo, esta célula entra em toda rodada (a confirmação)")
    p.add_argument("--variante", action="append", default=[], help="nas variantes: `ablacao` ou NOME=a,b,c (a ordem do galho)")
    p.add_argument("--builds", default="golpe,arcano,tanque", help="nas variantes: as builds")
    p.add_argument("--ordem", action="append", default=[], help="BUILD=a,b,c: a ordem do galho trocada só nesta rodada (híbridos, variantes)")
    p.add_argument("--lugar", default="praca")
    p.add_argument("--levas", default=",".join(LEVAS))
    p.add_argument("--procs", type=int, default=14)
    p.add_argument("--v2", action="store_true", help="a árvore v2 (`petskills.TREE`)")
    p.add_argument("--habilidades", action="store_true", help="as habilidades (cada célula com cada uma do cardápio da build)")
    p.add_argument("--nivel-forca", type=float, default=1.0)
    p.add_argument("--item-forca", type=float, default=1.0)
    p.add_argument("--so-lendario", action="store_true", help="a `--nivel-forca` só no bichinho lendário (a comum fica)")
    p.add_argument("--ajuste", action="append", default=[], help="CHAVE=VALOR em `petpower.V2` (atirador_livre=1, resist=0.8...)")
    p.add_argument("--candidata", action="append", default=[], help="CHAVE[:A_QUE_SAI]: uma candidata no cardápio (o Ferrão), só nesta rodada")
    p.add_argument("--identidade", action="store_true", help="o V5: o Firme, o Canalizar e o Vigor sem a potência reduzida da arena")
    p.add_argument("--mexe", action="append", default=[], help="HABILIDADE.CAMPO=VALOR ou TALENTO.CAMPO=VALOR, só nesta rodada")
    p.add_argument("--saida")
    p.add_argument("--ler")
    a = p.parse_args()
    if "soberana" in a.parts:
        part_soberana(a.ler or a.saida)
        return
    if "detector" in a.parts:
        part_detector(a.ler or a.saida)
        return
    a.niveis = [int(x) for x in a.niveis.split(",")]
    a.levas = a.levas.split(",")
    a.builds = a.builds.split(",")
    mexe = []
    for item in a.mexe:
        key, _, rest = item.partition(".")
        field, _, value = rest.partition("=")
        mexe.append((key, field, float(value)))
    opts = {"lever": {"nivel": a.nivel_forca, "item": a.item_forca}, "v2": a.v2 or a.habilidades, "skills": a.habilidades,
            "ajuste": {k: float(v) for k, _, v in (x.partition("=") for x in a.ajuste)}, "mexe": mexe, "so_lendario": a.so_lendario,
            "ordem": {b: o.split(",") for b, _, o in (x.partition("=") for x in a.ordem)},
            "item_de": {b: int(n) for b, _, n in (x.partition("=") for x in a.item_de)}, "candidatas": a.candidata,
            "identidade": a.identidade}
    _install(opts)
    out = json.loads(Path(a.saida).read_text()) if a.saida and Path(a.saida).exists() else {}  # junta as partes de várias rodadas
    out.update(opts=opts, niveis=a.niveis)
    print(f"régua equilibrada: {'a árvore v2' if opts['v2'] else 'a árvore de hoje'}{' com as habilidades' if a.habilidades else ''}; "
          f"as forças do nível ×{a.nivel_forca}, as do item lendário ×{a.item_forca}; conjuntos {SET}")
    with ProcessPoolExecutor(a.procs, initializer=_install, initargs=(opts,)) as pool:
        for part in a.parts:
            PARTS[part](pool, a, out)
            if a.saida:  # a cada parte, para uma parte que falhe não levar as outras
                Path(a.saida).write_text(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
