"""O crítico com rendimento decrescente (o pedido do dono, 23/11/2026: docs/bichinho-sugestoes/critico-curva.md).

Hoje o crítico da arena e da defesa para num teto duro de 50% (`min(.5, crit)`). A proposta troca o teto por faixas no
crítico efetivo: cada ponto efetivo custa N pontos do bruto (`BANDS`). Este script mede, sem mexer no jogo:

- `uso`: o crítico bruto dos bichinhos de verdade (os ativos e os moradores, com os itens vestidos, os talentos e a
  destreza), na arena (`petarena.fighter`, contexto pvp) e na defesa (`petdefense.fighter`), e de onde ele vem. Também
  os outros tetos (a guarda, os espinhos, o ritmo, o alcance, o poder a cada tantos golpes): quem encosta em cada um.
  Lê o banco só para ler (`mode=ro`). O bichinho aparece pelo número, nunca pelo nome do dono.
- `curva`: o efetivo de cada bruto (as faixas do dono e as variantes) e o dano por segundo do golpe que ele vira.
- `ficha`: o que cada arquétipo do kit vira em cada regra (o crítico efetivo, o dano por segundo, a guarda, os espinhos,
  o poder a cada tantos golpes, o crítico do poder).
- `arena`: o triângulo dos arquétipos (os kits de `scripts/arena_balance.py`) em cada regra (`--regras`), no meio, no
  fim e no fim alto (`--cenas`), e com o crítico bruto dado a um lado (`--bruto golpe:300`). As regras somam peças com
  "+": `teto` ou `dono` (o crítico do golpe), `arc_10`/`arc_30` (o poder crita, com a curva dura desde o 1%),
  `tanque` (a guarda e os espinhos na mesma curva), `cada` (o piso do poder na mesma curva) e `pguard:X`/`parmor:X`
  (o quanto a guarda e a defesa seguram do poder).
- `reais`: os ativos de verdade (nível 30+), um contra o outro, com tudo o que vestem, em cada regra.
- `muro`: o muro e o covil de cada ativo com o teto e com a curva no crítico da defesa (`petdefense` tem o teto próprio).

    uv run python scripts/bichinho_critico.py uso curva
    uv run python scripts/bichinho_critico.py arena --lutas 160 --regras teto,dono,dono+arc_10,dono+pguard:.2+parmor:.6
    uv run python scripts/bichinho_critico.py arena --cenas fim,alto --bruto golpe:300,arcano:300
    uv run python scripts/bichinho_critico.py reais --lutas 200 --regras teto,dono,dono+arc_10
    uv run python scripts/bichinho_critico.py muro

Como as regras novas entram sem mexer no jogo: o teto da arena é `min(.5, x)` em três lugares (`strike`, `sheet`,
`spar_sheet`); o script troca o `min` do módulo por um que manda o `min(.5, x)` para a curva e deixa o resto igual. O
crítico do poder entra pelo `edge` (que o `fire` chama para cada um que o estouro pega); a guarda, os espinhos e o piso
do poder, abrindo o teto do módulo e pondo a curva (`soft`) no lutador.
"""

from __future__ import annotations

import argparse
import builtins
import json
import math
import random
import sqlite3
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from cardline import pet, petarena, petdefense, petgear, petpower  # noqa: E402

# as faixas: (até quanto de efetivo, em pontos; quanto bruto custa cada ponto dela)
BANDS = {
    "teto": None,  # o de hoje: min(50%, bruto)
    "dono": ((50, 1), (60, 10), (70, 30), (80, 50), (90, 70), (100, 100)),
    "dono_45": ((45, 1), (55, 10), (65, 30), (75, 50), (85, 70), (100, 100)),  # a mesma curva, a primeira dobra em 45
}
ARC_BANDS = {  # o crítico do poder: duro desde o 1% (o mesmo bruto do golpe)
    "arc_10": ((10, 10), (20, 30), (30, 50), (40, 70), (100, 100)),  # a curva do dono a partir da faixa dos 10
    "arc_30": ((10, 30), (20, 50), (30, 70), (100, 100)),  # a partir da faixa dos 30
}


def curve(raw: float, bands) -> float:
    """O efetivo (fração) de um bruto (fração), pelas faixas. Sem faixas, o teto duro de hoje."""
    if bands is None:
        return builtins.min(.5, raw)
    pts, left, low = 0.0, raw * 100, 0
    for top, cost in bands:
        span = (top - low) * cost
        if left <= span:
            return (pts + left / cost) / 100
        pts, left, low = top, left - span, top
    return pts / 100


def soft(x: float, knee: float, unit: float, costs: tuple) -> float:
    """A mesma curva em qualquer unidade: até `knee`, 1 para 1; depois, cada `unit` de efetivo custa `costs[i]` vezes
    mais bruto, faixa a faixa (a última faixa não acaba). É a função que a proposta reaproveita em todo teto."""
    if x <= knee:
        return x
    eff, left = knee, x - knee
    for i, c in enumerate(costs):
        span = unit * c
        if left <= span or i == len(costs) - 1:
            return eff + left / c
        eff, left = eff + unit, left - span
    return eff


# os tetos de cada arquétipo na mesma curva: (o joelho, o passo, os custos), nas unidades de cada um
TANK_GUARD = (getattr(petarena, "GUARD_MAX", .6) * 100, 5, (2, 4, 8, 16))  # a arena sem teto (30/11/2026) não tem GUARD_MAX  # a guarda, em pontos: o bruto já para em 60 (`petpower.CAPS`)
TANK_THORNS = (getattr(petarena, "THORNS_MAX", .6) * 100, 5, (2, 4, 8, 16))
EVERY_SOFT = (0, 1, (4, 8, 16, 32))  # golpes abaixo do piso de 4: o primeiro custa 4 golpes de bruto, o segundo 8...


# --- as regras de mentira, no lugar das de hoje (só neste processo) --------------------------------------------
RULE = {"bands": None, "arc": None, "tanque": False, "cada": False}


def _min(*a, **k):
    if len(a) == 2 and a[0] == .5 and not k:  # o teto do crítico da arena (strike, sheet, spar_sheet)
        return curve(a[1], RULE["bands"])
    return builtins.min(*a, **k)


_edge = petarena.edge


def _edge_arc(f: dict, g: dict) -> float:
    k = _edge(f, g)
    if RULE["arc"] and sys._getframe(1).f_code.co_name == "fire" and f["_rng"].random() < curve(f["crit"], ARC_BANDS[RULE["arc"]]):
        k *= petarena.CRIT_K + f["critdmg"]
    return k


_fighter = petarena.fighter
GUARD_MAX, THORNS_MAX, EVERY_MIN = (getattr(petarena, k, d) for k, d in (("GUARD_MAX", 9.0), ("THORNS_MAX", 9.0), ("EVERY_MIN", 1)))
POWER_GUARD, POWER_ARMOR = petarena.POWER_GUARD, petarena.POWER_ARMOR


def _fighter_rule(row, state, items, now, *a, **k):
    """O lutador com as regras de mentira: o crítico bruto a mais (`_crit_extra`), a curva do tanque e a do poder."""
    f = _fighter(row, state, items, now, *a, **k)
    f["crit"] += state.get("_crit_extra", 0.0)
    if RULE["tanque"]:  # o bruto chega aqui sem o teto (GUARD_MAX e THORNS_MAX abertos); a curva no lugar
        f["guard"] = soft(f["guard"] * 100, *TANK_GUARD) / 100
        f["thorns"] = soft(f["thorns"] * 100, *TANK_THORNS) / 100
    if RULE["cada"]:
        under = EVERY_MIN - f["every"]
        f["every"] = builtins.max(1, EVERY_MIN - int(soft(under, *EVERY_SOFT))) if under > 0 else f["every"]
    return f


def use(rule: str) -> None:
    """`rule`: as peças separadas por "+": `teto` ou `dono` (o crítico do golpe), `arc_10` ou `arc_30` (o poder crita),
    `tanque` (a guarda e os espinhos na curva), `cada` (o poder a cada tantos golpes na curva), e `pguard:X` e `parmor:X`
    (o quanto a guarda e a defesa seguram do poder: hoje .4 e .75)."""
    parts = rule.split("+")
    RULE.update(bands=BANDS.get(parts[0]), arc=next((p for p in parts if p in ARC_BANDS), None),
                tanque="tanque" in parts, cada="cada" in parts)
    petarena.GUARD_MAX, petarena.THORNS_MAX = (1.0, 1.0) if RULE["tanque"] else (GUARD_MAX, THORNS_MAX)
    petarena.EVERY_MIN = 1 if RULE["cada"] else EVERY_MIN
    knobs = dict(p.split(":") for p in parts if ":" in p)  # `pguard:.2` e `parmor:.6`: o quanto a guarda e a defesa seguram do poder
    petarena.POWER_GUARD = float(knobs.get("pguard", POWER_GUARD))
    petarena.POWER_ARMOR = float(knobs.get("parmor", POWER_ARMOR))
    petarena.min = _min
    petarena.edge = _edge_arc
    petarena.fighter = _fighter_rule


# --- o uso de verdade ------------------------------------------------------------------------------------------
def residents_dressed(con, now):
    """Os ativos e os moradores, cada um com o que veste."""
    out = []
    for r in con.execute("SELECT * FROM pets WHERE retired_at IS NULL ORDER BY user_id, id"):
        live = r["stash"] is None
        st = pet._open(r, now) if live else json.loads(r["state"])
        st.setdefault("element2", None)
        out.append(("ativo" if live else "morador", r, st, petgear.worn(con, r["id"])))
    return out


def cmd_uso(a) -> None:
    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    rows = []
    for kind, r, st, items in residents_dressed(con, now):
        f = petarena.fighter(r, st, items, now, "arena", "pvp")
        d = petdefense.fighter(r, st, items, now, True, "praca")
        k = petdefense.kit(r, st, items, now, "arena", "pvp")
        dex = k["stats"]["destreza"]
        star = petarena.STAR_CRIT if not petpower.basic(r["element"])["fx"] else 0.0
        drow = dex / 2500 + k["m"]["crit"]
        lvl = pet.level_of(st.get("xp", 0))
        rows.append(dict(kind=kind, id=r["id"], user=r["user_id"], lvl=lvl, items=len(items), lean=petpower.lean(k["talents"]),
                         raw=f["crit"], dex=dex, from_dex=dex / petarena.CRIT_D, from_mod=k["m"]["crit"], star=star,
                         def_raw=drow, def_eff=d["crit"], critdmg=f["critdmg"],
                         guard=k["m"]["guard"], thorns=k["m"]["thorns"], rate=f["rate"], reach=f["reach"], every=f["every"],
                         splash=f["splash"], dmg=f["dmg"], hp=f["hp_max"]))
    rows.sort(key=lambda x: -x["raw"])
    print(f"== o crítico bruto de quem joga ({len(rows)} bichinhos: {sum(r['kind'] == 'ativo' for r in rows)} ativos, "
          f"{sum(r['kind'] == 'morador' for r in rows)} moradores)")
    print(f"{'#':>5} {'tipo':8} {'nv':>4} {'it':>2} {'arquétipo':9} {'bruto':>7} {'destreza':>8} {'=dex':>6} {'=talento/item':>13} "
          f"{'teto':>5} {'dono':>5} {'defesa bruto':>12}")
    for x in rows:
        if a.todos or x["kind"] == "ativo" or x["raw"] > .3:
            print(f"{x['id']:>5} {x['kind']:8} {x['lvl']:>4} {x['items']:>2} {str(x['lean'] or '-'):9} {x['raw']:>7.0%} {x['dex']:>8} "
                  f"{x['from_dex']:>6.0%} {x['from_mod']:>13.0%} {curve(x['raw'], None):>5.0%} {curve(x['raw'], BANDS['dono']):>5.1%} "
                  f"{x['def_raw']:>12.0%}")
    for kind in ("ativo", "morador", None):
        sel = [x for x in rows if kind is None or x["kind"] == kind]
        if not sel:
            continue
        raws = sorted(x["raw"] for x in sel)
        print(f"  {kind or 'todos'}: {len(sel)} · mediana {statistics.median(raws):.0%} · maior {raws[-1]:.0%} · "
              + " · ".join(f"acima de {c:.0%}: {sum(r > c for r in raws)}" for c in (.5, 1.5, 4.5, 9.5)))
    act = [x for x in rows if x["kind"] == "ativo"]
    print(f"  na defesa (destreza/2500 + talentos e itens, teto 50%): acima de 50% {sum(x['def_raw'] > .5 for x in rows)} "
          f"(maior {max(x['def_raw'] for x in rows):.0%})")
    print("\n== os outros tetos de quem joga (os ativos): quantos passam de cada um, e o maior bruto")
    tops = [("guarda (GUARD_MAX)", "guard", petarena.GUARD_MAX, max), ("espinhos (THORNS_MAX)", "thorns", petarena.THORNS_MAX, max),
            ("ritmo (RATE_MAX)", "rate", getattr(petarena, "RATE_MAX", math.inf), max), ("alcance (REACH_MAX)", "reach", getattr(petarena, "REACH_MAX", math.inf), max)]
    for label, key, cap, _ in tops:
        print(f"  {label:24} teto {cap:<6} · passam {sum(x[key] > cap for x in act)}/{len(act)} · maior {max(x[key] for x in act):.2f}")
    print(f"  {'poder a cada (EVERY_MIN)':24} piso {petarena.EVERY_MIN:<6} · no piso {sum(x['every'] <= petarena.EVERY_MIN for x in act)}/{len(act)}"
          f" · menor {min(x['every'] for x in act)}")
    print("\n  os ativos, por arquétipo (bruto do crítico, ritmo, a cada, guarda, espinhos):")
    for x in act:
        print(f"   #{x['id']:<5} nv {x['lvl']:>4} {str(x['lean'] or '-'):8} crit {x['raw']:>5.0%} (critdmg +{x['critdmg']:.0%})"
              f" · ritmo {x['rate']:.2f} · a cada {x['every']} · guarda {x['guard']:.2f} · espinhos {x['thorns']:.2f}"
              f" · golpe {x['dmg']:.0f} · poder {x['splash']:.0f} · vida {x['hp']}")


# --- a curva -----------------------------------------------------------------------------------------------------
def cmd_curva(a) -> None:
    print("== o efetivo de cada bruto (o golpe)")
    raws = (.3, .5, .75, 1.0, 1.5, 2.0, 3.0, 4.5, 6.0, 9.5, 16.5, 26.5)
    print(f"{'bruto':>7} " + " ".join(f"{k:>8}" for k in BANDS) + "   " + " ".join(f"{k:>7}" for k in ARC_BANDS))
    for r in raws:
        print(f"{r:>7.0%} " + " ".join(f"{curve(r, b):>8.1%}" for b in BANDS.values()) + "   "
              + " ".join(f"{curve(r, b):>7.1%}" for b in ARC_BANDS.values()))
    print("\n== o dano por segundo do golpe que o crítico vira (vezes o sem crítico; crítico x2, e x2,5 com o Golpe letal)")
    for k in (2.0, 2.5, 3.3):
        print(f"  multiplicador {k}: " + " · ".join(f"{e:.0%} → {1 + e * (k - 1):.2f}" for e in (.5, .55, .6, .65, .7, .8)))


# --- a arena -----------------------------------------------------------------------------------------------------
def _job(job):
    rule, specs, k = job
    use(rule)
    import arena_balance
    _wrap_rng()
    return arena_balance.fight(specs, k)


_brawl = petarena.brawl


def _wrap_rng():
    """Cada lutador ganha o próprio sorteio para o crítico do poder (o da luta fica intacto)."""
    def brawl(fighters, *a, **k):
        for n, f in enumerate(fighters):
            f["_rng"] = random.Random(hash((n, a[1] if len(a) > 1 else 0)))
        return _brawl(fighters, *a, **k)
    petarena.brawl = brawl


def battery(pool, rule, specs, n):
    jobs = []
    for k in range(n):
        s = [dict(x, seed=x.get("seed", 1) * 1000 + k * 7 + i) for i, x in enumerate(specs)]
        if k % 2:
            s[0], s[1] = s[1], s[0]
        jobs.append((rule, s, k))
    out = list(pool.map(_job, jobs))
    return sum((1 if k % 2 else 0) in r["winners"] for k, r in enumerate(out)) / n, statistics.median(r["time"] for r in out)


def _patch_make():
    """`arena_balance.make` com `crit_extra`: um pedaço de crítico bruto a mais (a relíquia de mentira, só o crítico),
    para medir quem tem o bruto de 150% ou 300%."""
    import arena_balance
    real = arena_balance.make
    if getattr(real, "_crit", False):
        return

    def make(crit_extra: float = 0.0, **k):
        row, st, items = real(**k)
        st["_crit_extra"] = crit_extra
        return row, st, items
    make._crit = True
    arena_balance.make = make


SCENES = {  # o nome: (o nível, os itens), e o crítico bruto que se dá a um dos lados (o kit já traz o dele)
    "meio": ("meio: nível 60, sem itens", 60, None),
    "fim": ("fim: nível 90, itens 280 épicos", 90, (280, "epico")),
    "alto": ("fim alto: nível 200, itens 1000 lendários", 200, (1000, "lendario")),
}
PAIRS = (("golpe", "tanque"), ("tanque", "arcano"), ("arcano", "golpe"))


def cmd_arena(a) -> None:
    import arena_balance
    _patch_make()
    rules = a.regras.split(",")
    boosts = [None] + [x for x in a.bruto.split(",") if x]
    print(f"== o triângulo (quanto o primeiro vence; {a.lutas} lutas, metade com os papéis trocados; o ruído é de uns ±{50 / a.lutas ** .5:.0f} pontos)")
    with ProcessPoolExecutor(a.procs, initializer=_patch_make) as pool:
        for key in a.cenas.split(","):
            name, level, gear = SCENES[key]
            for boost in boosts:
                who, pct = (boost.split(":") if boost else (None, 0))
                print(f"-- {name}" + (f", o {who} com crítico bruto {pct}%" if boost else ""))
                for x, y in PAIRS:
                    def spec(b):
                        base = dict(level=level, **arena_balance.BUILD_KITS[b])
                        if gear:
                            base["gear"] = gear
                        if b == who:
                            f = petarena.fighter(*arena_balance.make(seed=1, **base), arena_balance.NOW)
                            base["crit_extra"] = builtins.max(0.0, int(pct) / 100 - f["crit"])
                        return base
                    cells = []
                    for rule in rules:
                        w, t = battery(pool, rule, [spec(x), spec(y)], a.lutas)
                        cells.append(f"{rule} {w:4.0%}")
                    print(f"  {x:>6} contra {y:<7} " + " · ".join(cells))


def cmd_ficha(a) -> None:
    """O que cada arquétipo do kit vira em cada regra: o crítico efetivo, o dano por segundo do golpe, a guarda, os espinhos
    e o poder a cada tantos golpes."""
    import arena_balance
    _patch_make()
    for key in a.cenas.split(","):
        name, level, gear = SCENES[key]
        print(f"-- {name}")
        for b in ("golpe", "tanque", "arcano"):
            base = dict(level=level, seed=1, **arena_balance.BUILD_KITS[b])
            if gear:
                base["gear"] = gear
            cells = []
            for rule in a.regras.split(","):
                use(rule)
                f = petarena.fighter(*arena_balance.make(**base), arena_balance.NOW)
                s = petarena.sheet(f)
                arc = curve(f["crit"], ARC_BANDS[RULE["arc"]]) if RULE["arc"] else 0.0
                cells.append(f"{rule}: crit {s['crit']:.0%} dps {s['dps']:.0f} guarda {f['guard']:.0%} espinhos {f['thorns']:.0%} cada {s['every']}"
                             + (f" poder crita {arc:.0%}" if arc else ""))
            print(f"  {b:6} bruto {f['crit']:.0%} · " + " | ".join(cells))


# --- o muro ------------------------------------------------------------------------------------------------------
def cmd_muro(a) -> None:
    import bichinho_muro
    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    rows = [r for r in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY id")] if not a.bichinho else \
        [con.execute("SELECT * FROM pets WHERE id = ?", (a.bichinho,)).fetchone()]
    print("== o muro da defesa: o teto de hoje (50%) e a curva do dono no crítico da defesa (destreza/2500 + talentos e itens)")
    for r in rows:
        st = pet._open(r, now)
        if pet.level_of(st["xp"]) < 30:
            continue
        place = st["place"] if st["place"] in petdefense.OF else "praca"
        items = petgear.worn(con, r["id"])
        f = bichinho_muro.fighter(r, st, items, now, place)
        k = petdefense.kit(r, st, items, now, place)
        raw = k["stats"]["destreza"] / 2500 + k["m"]["crit"]
        base = bichinho_muro.wall(place, f)
        g = dict(f, crit=round(curve(raw, BANDS["dono"]), 3))
        new = bichinho_muro.wall(place, g) if g["crit"] != f["crit"] else base
        print(f"  #{r['id']:<5} nível {pet.level_of(st['xp']):>4} · bruto {raw:5.0%} → {f['crit']:.0%} / {g['crit']:.1%} · muro {base} → {new} ({new - base:+d})")
        import bichinho_covil
        if place in petdefense.BOSSES:
            c = petdefense.fighter(r, dict(st, sleep_until=0.0), items, now, True, place, "pvm")
            k2 = petdefense.kit(r, st, items, now, place, "pvm")
            raw2 = k2["stats"]["destreza"] / 2500 + k2["m"]["crit"]
            d0 = bichinho_covil.round_dmg(place, c)
            d1 = bichinho_covil.round_dmg(place, dict(c, crit=round(curve(raw2, BANDS["dono"]), 3)))
            print(f"         covil (o chefão chamado de {place}): bruto {raw2:.0%} · dano por rodada {d1 / d0 - 1:+.1%}"
                  f" · grau {bichinho_covil.edge(place, d0)[0]} → {bichinho_covil.edge(place, d1)[0]}")


# --- os bichinhos de verdade, um contra o outro ----------------------------------------------------------------
REAL: dict = {}


def _real_init(banco: str) -> None:
    con = sqlite3.connect(f"file:{banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    for r in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE}"):
        st = pet._open(r, now)
        if pet.level_of(st["xp"]) >= 30:
            REAL[r["id"]] = (dict(r), st, [dict(i) for i in petgear.worn(con, r["id"])])
    REAL["now"] = now


def _real_job(job):
    rule, a, b, k = job
    use(rule)
    _wrap_rng()
    now = REAL["now"] + k * 3 * 3600
    fs = [petarena.fighter(*REAL[x], now) for x in (a, b)]
    side = petarena.pacts(fs, k, (0, 1))
    winners, _ = petarena.brawl(fs, side, now, k, petarena.TIME, last=True, hunt=True)
    return 0 in winners


def cmd_reais(a) -> None:
    _real_init(a.banco)
    ids = sorted(x for x in REAL if x != "now")
    rules = a.regras.split(",")
    print("== os ativos de verdade (nível 30+), um contra o outro, com tudo o que vestem: quanto o primeiro vence")
    for x in ids:
        f = petarena.fighter(*REAL[x], REAL["now"])
        print(f"  #{x}: {petpower.lean(f['talents']) or '-'} · crítico bruto {f['crit']:.0%} · dano por segundo do golpe {petarena.sheet(f)['dps']}"
              f" · poder {f['splash']:.0f} a cada {max(getattr(petarena, "EVERY_MIN", 1), f["every"])} · vida {f['hp_max']}")
    with ProcessPoolExecutor(a.procs, initializer=_real_init, initargs=(a.banco,)) as pool:
        for i, x in enumerate(ids):
            for y in ids[i + 1:]:
                cells = []
                for rule in rules:
                    jobs = [(rule, *((x, y) if k % 2 == 0 else (y, x)), k) for k in range(a.lutas)]
                    out = list(pool.map(_real_job, jobs))
                    w = sum(r if k % 2 == 0 else not r for k, r in enumerate(out)) / a.lutas
                    cells.append(f"{rule} {w:4.0%}")
                print(f"  #{x} contra #{y}: " + " · ".join(cells))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("partes", nargs="*", default=["uso", "curva"])
    p.add_argument("--banco", default="data/cardline.db")
    p.add_argument("--bichinho", type=int)
    p.add_argument("--lutas", type=int, default=60)
    p.add_argument("--procs", type=int, default=8)
    p.add_argument("--todos", action="store_true", help="no uso, lista todos os moradores (padrão: os ativos e quem passa de 30%%)")
    p.add_argument("--regras", default="teto,dono", help="na arena e nos reais: as regras, separadas por vírgula (teto, dono, dono+arc_10, dono+tanque, dono+cada...)")
    p.add_argument("--cenas", default="meio,fim,alto", help="na arena e na ficha: meio, fim, alto")
    p.add_argument("--bruto", default="", help="na arena: dar crítico bruto a um lado, como golpe:300,arcano:300")
    a = p.parse_args()
    for part in a.partes:
        {"uso": cmd_uso, "curva": cmd_curva, "arena": cmd_arena, "ficha": cmd_ficha, "muro": cmd_muro, "reais": cmd_reais}[part](a)
        print()


if __name__ == "__main__":
    main()
