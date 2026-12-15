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

from cardline import pet, petarena, petdefense, petgear, petpower, petskills  # noqa: E402

BUILDS = ("golpe", "arcano", "tanque")
ELEMENTS = tuple(pet.WHEEL) + ("neutro",)
SIDES = (("tanque", "golpe"), ("golpe", "arcano"), ("arcano", "tanque"))
GEAR = {400: 1960, 600: 2940}  # o nível do item de cada faixa (o 400 da régua de sempre, `arena_balance.TREE_LEVELS`; o 600 na mesma razão)
SET = {"golpe": "dunas", "arcano": "abismo", "tanque": "bosque"}  # o melhor do tipo, pela parte `conjuntos` (15/12/2026)
RARITY = "lendario"
SPREAD = 200_000
LEVAS = ("nenhum", "blindado", "esquivo", "regenera", "imune")
LEVER = {"nivel": 1.0, "item": 1.0}
OPTS: dict = {}  # o que vai para cada processo: as alavancas, a árvore v2, as habilidades


# --- o bichinho da régua ------------------------------------------------------------------------------------------------

def _install(opts: dict) -> None:
    """Em cada processo: as alavancas, a árvore e as habilidades, e o `make` da régua no lugar do da bateria."""
    OPTS.clear()
    OPTS.update(opts)
    LEVER.update(opts.get("lever", {}))
    petgear.PCT["lendario"] = .60 * LEVER["item"]
    if opts.get("v2"):
        petskills.enable()
    petpower.V2.update(opts.get("ajuste", {}))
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
        st["skill"] = skill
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
    spec = dict(level=level, gear=(GEAR[level], "lendario"), gearset=gs, **kit(build, level, element))
    if skill:
        spec["skill"] = skill
    return spec


def cells(level: int) -> list[tuple[str, dict]]:
    """As células da régua: build × elemento (× a habilidade, com as habilidades ligadas)."""
    out = []
    for b in BUILDS:
        menu = petskills.menu(b) if OPTS.get("skills") else (None,)
        for e in ELEMENTS:
            for s in menu:
                out.append((f"{b}/{e}" + (f"/{s}" if s else ""), cell(b, e, level, skill=s)))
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
    print(f"\n== os conjuntos lendários de cada build (nível {level}, itens {GEAR[level]}), contra as outras duas sem conjunto, nos seis elementos")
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
        games = [(cs[i][1], cs[j][1], SPREAD * (p + 1) + level) for p, (i, j) in enumerate(pairs)]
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


def report_matrix(names: list[str], win: dict) -> None:
    for x, y in SIDES:
        vals = [v for (p, q), v in win.items() if build_of(p) == x and build_of(q) == y]
        by = defaultdict(list)
        for (p, q), v in win.items():
            if build_of(p) == x and build_of(q) == y:
                by[relation(element_of(p), element_of(q))].append(v)
        rel = " · ".join(f"{k} {statistics.mean(v):.0%}" for k, v in sorted(by.items()))
        print(f"   {x} > {y}: {statistics.mean(vals):4.0%}   pela relação dos elementos (de quem deve vencer): {rel}")
    for b in BUILDS:  # a mesma build, elemento contra elemento: o elemento a favor vira o par?
        by = defaultdict(list)
        for (p, q), v in win.items():
            if build_of(p) == b == build_of(q):
                by[relation(element_of(p), element_of(q))].append(v)
        print(f"   {b} contra {b}: " + " · ".join(f"{k} {statistics.mean(v):.0%}" for k, v in sorted(by.items())))
    force = {n: statistics.mean(v for (p, q), v in win.items() if p == n) for n in names}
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


def _six(args):
    picks, k, level = args
    now = AB.NOW + k * 3 * 3600
    fighters = [petarena.fighter(*AB.make(**dict(spec, seed=900_000 + 13 * k + i)), now) for i, (_, spec) in enumerate(picks)]
    side = petarena.pacts(fighters, k, None)
    winners, rp = petarena.brawl(fighters, side, now, k, petarena.TIME, last=True, hunt=False)
    kills = Counter()
    return [n for n, _ in picks], [picks[w][0] for w in winners]


def part_seis(pool, a, out) -> None:
    for level in a.niveis:
        cs = cells(level)
        rng = random.Random(level)
        jobs = [(rng.sample(cs, 6), k, level) for k in range(a.rodadas)]
        seen, won = Counter(), Counter()
        for names, winners in pool.map(_six, jobs, chunksize=2):
            seen.update(names)
            won.update(winners)
        share = {n: (won[n] / seen[n]) * 6 if seen[n] else 0.0 for n, _ in cs}
        out.setdefault("seis", {})[str(level)] = {n: round(v, 3) for n, v in share.items()}
        byb = {b: statistics.mean(v for n, v in share.items() if build_of(n) == b) for b in BUILDS}
        print(f"\n== a arena de seis, nível {level}: {a.rodadas} rodadas de seis células sorteadas; a vitória em vezes a esperada (1 = 1/6)")
        print("   por build: " + " · ".join(f"{b} {v:.2f}" for b, v in byb.items()))
        top = sorted(share.items(), key=lambda kv: -kv[1])
        print("   as que mais vencem: " + "; ".join(f"{n} {v:.2f}" for n, v in top[:6]))
        print("   soberanas na arena de seis (o dobro do esperado ou mais): " + ("; ".join(f"{n} {v:.2f}" for n, v in top if v >= SIX_TOP) or "nenhuma"))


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


def part_soberana(path: str) -> None:
    """O detector sobre o JSON gravado: onde cada combinação (a build e o elemento, com qualquer habilidade) lidera, e a soberana,
    a que lidera em dois campos ou mais (o um contra um, a arena de seis, o muro, os chefões)."""
    data = json.loads(Path(path).read_text())
    combo = lambda name: "/".join(name.split("/")[:2])  # noqa: E731 (a habilidade é escolha da build: a combinação é build/elemento)
    for level in sorted({*data.get("matriz", {}), *data.get("seis", {}), *data.get("muro", {}), *data.get("chefoes", {})}, key=int):
        flags: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
        grid = data.get("matriz", {}).get(level)
        if grid:
            win = {tuple(k.split(">")): v for k, v in grid.items()}
            for s_ in sovereign_duel(sorted({p for p, _ in win}), win):
                flags[combo(s_.split(" (")[0])]["um contra um"].append(s_)
        for n, v in data.get("seis", {}).get(level, {}).items():
            if v >= SIX_TOP:
                flags[combo(n)]["arena de seis"].append(f"{n} {v:.2f}")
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


PARTS = {"raridade": part_raridade, "conjuntos": part_conjuntos, "matriz": part_matriz, "seis": part_seis, "muro": part_muro, "chefoes": part_chefoes}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("parts", nargs="+", choices=list(PARTS) + ["soberana"])
    p.add_argument("--niveis", default="400")
    p.add_argument("--lutas", type=int, default=16, help="as lutas de cada par do um contra um")
    p.add_argument("--rodadas", type=int, default=600, help="as rodadas da arena de seis")
    p.add_argument("--sementes", type=int, default=2, help="as sementes de cada chefão")
    p.add_argument("--lugar", default="praca")
    p.add_argument("--levas", default=",".join(LEVAS))
    p.add_argument("--procs", type=int, default=14)
    p.add_argument("--v2", action="store_true", help="a árvore v2 (`petskills.TREE`)")
    p.add_argument("--habilidades", action="store_true", help="as habilidades (cada célula com cada uma do cardápio da build)")
    p.add_argument("--nivel-forca", type=float, default=1.0)
    p.add_argument("--item-forca", type=float, default=1.0)
    p.add_argument("--so-lendario", action="store_true", help="a `--nivel-forca` só no bichinho lendário (a comum fica)")
    p.add_argument("--ajuste", action="append", default=[], help="CHAVE=VALOR em `petpower.V2` (atirador_livre=1, resist=0.8...)")
    p.add_argument("--mexe", action="append", default=[], help="HABILIDADE.CAMPO=VALOR ou TALENTO.CAMPO=VALOR, só nesta rodada")
    p.add_argument("--saida")
    p.add_argument("--ler")
    a = p.parse_args()
    if "soberana" in a.parts:
        part_soberana(a.ler or a.saida)
        return
    a.niveis = [int(x) for x in a.niveis.split(",")]
    a.levas = a.levas.split(",")
    mexe = []
    for item in a.mexe:
        key, _, rest = item.partition(".")
        field, _, value = rest.partition("=")
        mexe.append((key, field, float(value)))
    opts = {"lever": {"nivel": a.nivel_forca, "item": a.item_forca}, "v2": a.v2 or a.habilidades, "skills": a.habilidades,
            "ajuste": {k: float(v) for k, _, v in (x.partition("=") for x in a.ajuste)}, "mexe": mexe, "so_lendario": a.so_lendario}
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
