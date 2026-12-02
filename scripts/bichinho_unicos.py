"""A balança dos itens únicos (os lendários de `petunique`): quanto cada um pesa na defesa (o muro) e na arena (a vitória
contra o mesmo bichinho sem o efeito), para nenhum ficar acima dos outros. Não toca no banco.

    uv run python scripts/bichinho_unicos.py                        # tudo: a cobertura, o muro, o triângulo e o espelho
    uv run python scripts/bichinho_unicos.py --so arena --lutas 200   # só o espelho
    uv run python scripts/bichinho_unicos.py --so triangulo --cruzado # o triângulo (os novos nos três estilos)

O modelo: o arquétipo do único (`arena_balance.BUILD_KITS`: os seis talentos e as escolhas do nível 60), as mesmas forças
nos três estilos (com `--treino`, o treino de cada um, o extremo), seis itens épicos do nível 280 e, no lugar do tipo do
único, um lendário do nível 280 com o efeito. A base é o mesmo bichinho com o lendário sem efeito.
- o muro: no lugar do elemento (`bichinho_muro.wall`); anda em degraus por lugar, então leia a mudança grande com cuidado;
- o espelho: a vitória contra a base, do elemento do único, com a ressonância (50% é "não pesa");
- o triângulo: cada estilo, com e sem o único, contra os outros dois sem único, todos da Folha (sem a roda e a
  ressonância). É a régua da build que vira: um único não pode deixar um estilo vencendo tudo.
Fica de fora: o contexto dos chefões (`pvm`), os conjuntos e a relíquia. Os novos (`petunique.NEW`) aparecem marcados.
"""

from __future__ import annotations

import argparse
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from cardline import petgear, petunique  # noqa: E402
from cardline.petunique import NEW  # noqa: E402

import arena_balance as ab  # noqa: E402
import bichinho_muro as muro  # noqa: E402

HOME = {"brasa": "vulcao", "mare": "praia", "folha": "bosque", "raio": "pico", "sombra": "gruta", "rocha": "pedreira"}
LEVEL, GEAR = 60, (280, "epico")

TRAIN = dict.fromkeys(("tanque", "golpe", "arcano"), "equilibrado")  # as mesmas forças, como os arquétipos de arena_balance
TRAINED = {"tanque": "tanque", "golpe": "forte", "arcano": "sabio"}  # com --treino: o treino de cada estilo (arena_balance.BUILDS)


def _kit(key: str, style: str) -> dict:
    u = petunique.UNIQUES[key]
    return dict(element=u["element"], level=LEVEL, gear=GEAR, build=TRAIN[style], **ab.BUILD_KITS[style])


def _with(items: list, key: str, unique: str | None) -> list:
    u = petunique.UNIQUES[key]
    for it in items:
        if it["kind"] == u["kind"]:
            it.update(rarity="lendario", effect=unique or "nenhum", shape=u["shape"])
    return items


def _wall(job):
    """O muro do bichinho de estilo `style` com (`unique`) ou sem (None) o único `key`, no lugar do elemento."""
    key, style, unique = job
    row, st, items = ab.make(seed=7, **_kit(key, style))
    place = HOME[petunique.UNIQUES[key]["element"]]
    return muro.wall(place, muro.fighter(row, st, _with(items, key, unique), ab.NOW, place))


def _arena(job):
    """Uma luta do único contra a base (o mesmo bichinho sem o efeito); `k` troca a semente e quem desafia."""
    key, style, k = job
    real = ab.make

    def with_item(seed, unique=None, **kw):
        row, st, items = real(seed=seed, **kw)
        return row, st, _with(items, key, unique)

    ab.make = with_item
    try:
        base = _kit(key, style)
        a, b = dict(base, unique=key, seed=1000 + 2 * k), dict(base, seed=1001 + 2 * k)
        r = ab.fight([b, a] if k % 2 else [a, b], k)
        return (1 if k % 2 else 0) in r["winners"]
    finally:
        ab.make = real


def _cross(job):
    """Uma luta entre estilos: `a` (o estilo) com o único `ua` (ou nada) contra `b` sem único, os dois da Folha (sem a roda
    nem a ressonância). Devolve se `a` venceu."""
    style_a, ua, style_b, k = job
    real = ab.make

    def with_item(seed, unique=None, kind=None, **kw):
        row, st, items = real(seed=seed, **kw)
        for it in items:
            if it["kind"] == kind:
                it.update(rarity="lendario", effect=unique or "nenhum")
        return row, st, items

    ab.make = with_item
    try:
        kind = petunique.UNIQUES[ua]["kind"] if ua else "elmo"
        a = dict(element="folha", level=LEVEL, gear=GEAR, build=TRAIN[style_a], unique=ua, kind=kind, seed=2000 + 2 * k, **ab.BUILD_KITS[style_a])
        b = dict(element="folha", level=LEVEL, gear=GEAR, build=TRAIN[style_b], kind=kind, seed=2001 + 2 * k, **ab.BUILD_KITS[style_b])
        r = ab.fight([b, a] if k % 2 else [a, b], k)
        return (1 if k % 2 else 0) in r["winners"]
    finally:
        ab.make = real


def triangle(pool, n: int) -> None:
    """O triângulo dos estilos: cada estilo, sem único e com cada único (os de hoje no estilo dele; os novos em todos),
    contra os outros dois sem único. A estratégia que domina aparece como o estilo que passa a vencer os dois lados."""
    rows = [(s, None) for s in TRAIN] + [(u["build"], k) for k, u in petunique.UNIQUES.items() if k not in NEW]
    rows += [(s, k) for k in NEW for s in TRAIN]
    jobs = [(s, u, t, i) for s, u in rows for t in TRAIN if t != s for i in range(n)]
    got = list(pool.map(_cross, jobs))
    res: dict = {}
    for (s, u, t, _), w in zip(jobs, got):
        res.setdefault((s, u, t), []).append(w)
    print(f"\n== o triângulo (nível {LEVEL}, itens {GEAR[0]} {GEAR[1]}, todos da Folha; a vitória da linha contra o estilo sem único)")
    for s, u in rows:
        cells = "  ".join(f"contra {t}: {sum(res[(s, u, t)]) / n:4.0%}" for t in TRAIN if t != s)
        label = petunique.UNIQUES[u]["label"] if u else "(sem único)"
        print(f"  {s:<7} {label[:26]:<26} {cells}{'  novo' if u in NEW else ''}")


FAR_TALENTS = ("canalizar", "canalizar", "eco_arcano", "aguia", "foco", "brilho")  # o arcano de longe: o Olho de águia no lugar da Vastidão


def _far(job):
    """O arcano de longe (a ideia do dono, 02/12/2026): os talentos de alcance, a mira de longe da árvore e o Cachecol de
    Musgo, contra o estilo `foe` sem único. `far` liga os talentos de alcance; `item`, o Cachecol."""
    far, item, foe, k = job
    real = ab.make

    def with_item(seed, unique=None, kind=None, ranged=0.0, **kw):
        row, st, items = real(seed=seed, **kw)
        for it in items:
            if it["kind"] == "lenco":
                it.update(rarity="lendario", effect=unique or "nenhum")
        return row, st, items

    ab.make = with_item
    real_fighter = ab.petarena.fighter
    if far:  # e a Mira de longe da árvore (`far_strike`, a variação de 10% pela distância), no arcano
        ab.petarena.fighter = lambda row, *a, **kw: (lambda f: f | {"far_strike": f["far_strike"] + .1} if row["seed"] % 2 == 0 else f)(real_fighter(row, *a, **kw))
    try:
        talents = FAR_TALENTS if far else ab.BUILD_KITS["arcano"]["talents"]
        a = dict(element="folha", level=LEVEL, gear=GEAR, build=TRAIN["arcano"], unique="cachecol_musgo" if item else None, seed=3000 + 2 * k,
                 talents=talents, paths=ab.BUILD_KITS["arcano"]["paths"])
        b = dict(element="folha", level=LEVEL, gear=GEAR, build=TRAIN[foe], seed=3001 + 2 * k, **ab.BUILD_KITS[foe])
        r = ab.fight([b, a] if k % 2 else [a, b], k)
        return (1 if k % 2 else 0) in r["winners"]
    finally:
        ab.make = real
        ab.petarena.fighter = real_fighter


def _far_wall(job):
    """O muro do arcano (com ou sem os talentos de alcance e o Cachecol) no Bosque, o lugar da Folha."""
    far, item = job
    row, st, items = ab.make(seed=7, element="folha", level=LEVEL, gear=GEAR, build=TRAIN["arcano"],
                             talents=FAR_TALENTS if far else ab.BUILD_KITS["arcano"]["talents"], paths=ab.BUILD_KITS["arcano"]["paths"])
    for it in items:
        if it["kind"] == "lenco":
            it.update(rarity="lendario", effect="cachecol_musgo" if item else "nenhum")
    return muro.wall("bosque", muro.fighter(row, st, items, ab.NOW, "bosque"))


def far_case(pool, n: int) -> None:
    """O caso extremo do alcance: o arcano com e sem os talentos de alcance, com e sem o item, contra o tanque e o golpe."""
    rows = [(far, item) for far in (False, True) for item in (False, True)]
    jobs = [(far, item, foe, i) for far, item in rows for foe in ("tanque", "golpe") for i in range(n)]
    got = list(pool.map(_far, jobs))
    res: dict = {}
    for (far, item, foe, _), w in zip(jobs, got):
        res.setdefault((far, item, foe), []).append(w)
    print(f"\n== o arcano de longe (nível {LEVEL}, itens {GEAR[0]} {GEAR[1]}, todos da Folha; a vitória do arcano)")
    for far, item in rows:
        label = f"{'com' if far else 'sem'} os talentos de alcance, {'com' if item else 'sem'} o Cachecol"
        print(f"  {label:<48} " + "  ".join(f"contra {foe}: {sum(res[(far, item, foe)]) / n:4.0%}" for foe in ("tanque", "golpe")))
    walls = dict(zip(rows, pool.map(_far_wall, rows)))
    print("  o muro no Bosque: " + ", ".join(f"{'alcance' if far else 'kit'}{' + Cachecol' if item else ''} {walls[(far, item)]}" for far, item in rows))


def text(mod: dict) -> str:
    return petgear.mod_text(petunique.scale(mod, petunique.STRENGTH))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cruzado", action="store_true", help="mede os novos também nos outros dois estilos (a build que vira)")
    ap.add_argument("--treino", action="store_true", help="cada estilo com o treino dele (o extremo), em vez das mesmas forças")
    ap.add_argument("--lutas", type=int, default=60)
    ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--so", choices=("muro", "arena", "tabela", "triangulo", "longe"), default=None)
    args = ap.parse_args()
    if args.treino:
        TRAIN.update(TRAINED)
    rows = [(k, u["build"]) for k, u in petunique.UNIQUES.items()]
    if args.cruzado:
        rows += [(k, s) for k in NEW for s in TRAIN if s != petunique.UNIQUES[k]["build"]]
    if args.so in (None, "tabela"):
        print("== a cobertura: estilos por tipo e únicos por elemento e por estilo")
        for kind in petgear.KINDS:
            print(f"  {kind:<8} " + ", ".join(f"{petunique.UNIQUES[k]['build']}/{petunique.UNIQUES[k]['element']}/forma {petunique.UNIQUES[k]['shape']}"
                                              for k in petunique.of_kind(kind)))
        for field in ("element", "build"):
            count: dict[str, int] = {}
            for u in petunique.UNIQUES.values():
                count[u[field]] = count.get(u[field], 0) + 1
            print(f"  por {field}: {count}")
    walls, arena = {}, {}
    with ProcessPoolExecutor(args.procs) as pool:
        if args.so in (None, "muro"):
            jobs = sorted({(k, s, None) for k, s in rows}) + [(k, s, k) for k, s in rows]
            walls = dict(zip(jobs, pool.map(_wall, jobs)))
        if args.so in (None, "triangulo"):
            triangle(pool, args.lutas)
        if args.so in (None, "longe"):
            far_case(pool, args.lutas)
        if args.so in (None, "arena"):
            jobs = [(k, s, i) for k, s in rows for i in range(args.lutas)]
            got = list(pool.map(_arena, jobs))
            for k, s in rows:
                wins = [w for (kk, ss, _), w in zip(jobs, got) if (kk, ss) == (k, s)]
                arena[(k, s)] = sum(wins) / len(wins)
    print(f"\n== cada único (nível {LEVEL}, itens {GEAR[0]} {GEAR[1]}, o kit e o treino do estilo; muro no lugar do elemento; arena: a vitória contra a base)")
    print(f"{'único':<26} {'tipo':<8} {'estilo':<7} {'elem.':<7} {'no estilo':<9} {'muro':>12} {'Δ muro':>7} {'arena':>6}  novo")
    deltas, wins = [], []
    for k, s in rows:
        u = petunique.UNIQUES[k]
        cell, dtxt = "", ""
        if walls:
            base, got = walls[(k, s, None)], walls[(k, s, k)]
            d = (got - base) / base
            if s == u["build"]:
                deltas.append((k, d))
            cell, dtxt = f"{base:>5}→{got:<5}", f"{d:+.0%}"
        w = arena.get((k, s))
        if w is not None and s == u["build"]:
            wins.append((k, w))
        print(f"{u['label'][:26]:<26} {u['kind']:<8} {u['build']:<7} {u['element']:<7} {s:<9} {cell:>12} {dtxt:>7} "
              f"{(f'{w:.0%}' if w is not None else ''):>6}  {'sim' if k in NEW else ''}")
    for label, got in (("Δ muro", deltas), ("arena", wins)):
        if not got:
            continue
        old = [v for k, v in got if k not in NEW]
        new = [v for k, v in got if k in NEW]
        line = f"  {label} (no estilo dele): os de hoje, mediana {statistics.median(old):.0%} (de {min(old):.0%} a {max(old):.0%})"
        if new:
            line += f"; os novos, mediana {statistics.median(new):.0%} (de {min(new):.0%} a {max(new):.0%})"
        print(line)
    if args.so in (None, "tabela"):
        print("\n== os efeitos na força de lendário (×1,5 do que passa do neutro)")
        for k in petunique.UNIQUES:
            u = petunique.UNIQUES[k]
            ctx = " | ".join(f"{c}: {text(m)}" for c, m in u["ctx"].items())
            print(f"  {u['label']}: {text(u['mod'])} | {ctx} | ressonância: {text(u['res'])}")


if __name__ == "__main__":
    main()
