"""Os tetos da arena: onde a progressão natural apaga a especialização, e o que a regra proposta muda.

A arena converte as forças absolutas (que crescem sem fim com o nível, o treino e os itens) em ritmo, alcance, passos,
a cada quantos golpes sai o poder, mira, crítico, esquiva, lentidão em volta e defesa, com coeficientes fixos e tetos
duros. No fim do jogo todo bichinho passa de todos os tetos, e o especialista fica igual ao generalista. Esta régua mede
isso e compara com a proposta (`--regra nova`, só aqui, sem mexer no jogo):

- **o jeito vem da proporção da build:** as forças que viram comportamento (o ritmo, o alcance, os passos, o poder, a
  mira, o crítico, a esquiva, a lentidão e a defesa contra o golpe) leem cada força na escala de um bichinho de
  referência (`S0`, a média das seis forças do nível 30 equilibrado), mantendo a proporção dele; a força bruta (o golpe,
  o poder e a vida) segue a absoluta, e o nível continua decidindo quem é mais forte;
- **os tetos duros viram faixas** (a curva do crítico, `petpower.CRIT_BANDS`): cada ponto a mais custa mais;
- **o poder abaixo do mínimo vira força do poder** (`EVERY_OVER` por golpe a menos).

    uv run python scripts/arena_tetos.py                     # tudo
    uv run python scripts/arena_tetos.py tetos marginal      # só a ficha (rápido, sem lutas)
    uv run python scripts/arena_tetos.py duelo triangulo nivel --lutas 60

Os estágios (`STAGES`) usam a média das forças (com os itens) dos bichinhos da produção em 30/11/2026: uns 55 no nível
30, 300 no 90, 900 no 180 e 2.000 no 300. O especialista põe 2,5 vezes a média na força dele e 0,7 nas outras (o
tanque, 1,75 na vida e na defesa); o generalista, a média em todas: a mesma soma. Os itens entram só nas forças (o
poder do item na arena é pequeno de propósito, `petarena.GEAR_K`). Fica de fora: a rede aprendida de cada conta (as
sementes variam), o tempo do lugar e a árvore nova de talentos (a régua usa a de três graus).
"""

from __future__ import annotations

import argparse
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import arena_balance as AB  # noqa: E402

from cardline import petarena, petdefense, petpower  # noqa: E402

STAGES = ((30, 55.0), (90, 300.0), (180, 900.0), (300, 2000.0))  # (nível, média das forças com os itens)
S0 = 55.0  # a escala de referência da regra nova: a média das forças do nível 30 equilibrado
EVERY_OVER = 1.1  # cada golpe a menos que o mínimo multiplica a força do poder por tanto (dentro da potência `SOFT_POWER`)
# as faixas: (até quanto, quanto bruto custa cada unidade dessa faixa); depois da última, não sobe mais
RATE_BANDS = ((2.0, 1), (2.5, 2), (3.0, 4), (3.5, 8))
REACH_BANDS = ((30.0, 1), (38.0, 2), (45.0, 4), (50.0, 8))
SPEED_BANDS = ((16.0, 1), (20.0, 2), (24.0, 4), (28.0, 8))
GUARD_BANDS = ((.25, 1), (.35, 2), (.45, 4))
THORNS_BANDS = ((.2, 1), (.3, 2), (.4, 4))
SLOW_BANDS = ((.25, 1), (.35, 2), (.45, 4), (.5, 8))

KITS = {  # o especialista de cada jeito: o elemento, a força, os talentos (seis, com o II e o III) e as seis escolhas únicas
    "geral": {"stat": None, "element": "mare", "talents": ("espinhos", "firme", "canalizar", "impeto", "aguia", "casca"),
              "paths": ("guarda", "cadencia", "cacador", "fenix", "sol", "oraculo")},
    "golpe": {"stat": "forca", "element": "mare", **AB.BUILD_KITS["golpe"]},
    "tanque": {"stat": "tanque", "element": "mare", **AB.BUILD_KITS["tanque"]},
    "arcano": {"stat": "inteligencia", "element": "mare", **AB.BUILD_KITS["arcano"]},
    "alcance": {"stat": "destreza", "element": "mare", "talents": ("aguia", "aguia", "aguia", "certeiro", "certeiro", "letal"),
                "paths": ("furia", "cadencia", "cacador", "fenix", "estrela", "dragao")},
    "veloz": {"stat": "velocidade", "element": "mare", "talents": ("impeto", "impeto", "impeto", "duplo", "duplo", "sangria"),
              "paths": ("furia", "cadencia", "cacador", "ampulheta", "sol", "dragao")},
    "controle": {"stat": "inteligencia", "element": "folha", "talents": ("raiz_funda", "raiz_funda", "raiz_funda", "foco", "vastidao", "eco_arcano"),
                 "paths": ("arcano", "eco", "vidente", "ampulheta", "lua", "oraculo")},
}
FX_OVER, TRIP = .5, .4  # a regra nova: o tempo além do teto do efeito vira força pela raiz; o preso e o tonto saem lentos (40%)
HIT_TOP = .45  # a regra nova: o poder e o combo tiram no máximo tanto da vida cheia de uma vez; o que passa volta como garra


def _prototype() -> None:
    """A trava do golpe que mata de uma vez, só na régua: reescreve o `petarena` em memória com o `hurt` limitado quando
    `HIT_TOP` do módulo está ligado (na regra de hoje, desligado). Nada muda no arquivo."""
    src = Path(petarena.__file__).read_text()
    old = next(line + "\n" for line in src.splitlines() if line.startswith("        dmg = max(1.0, dmg * (1 - "))  # a guarda no hurt
    new = old + (
        "        if HIT_TOP and kind in (2, 5) and dmg > HIT_TOP * g['hp_max']:  # o estouro que passa do limite volta como garra\n"
        "            top = HIT_TOP * g['hp_max']\n"
        "            if kind == 2 and 0 <= i:\n"
        "                fighters[i]['charge'] = min(every(fighters[i]) - 1, fighters[i]['charge'] + int((dmg - top) / top * every(fighters[i])))\n"
        "            dmg = top\n")
    assert src.count(old) == 1, "o hurt da arena mudou: ajuste a régua"
    src = src.replace(old, new)
    old = "        secs = min(CAPS.get(kind, CAP), secs)\n"
    new = (  # o tempo que passa do teto do efeito vira força do efeito; o preso e o tonto ficam lentos depois
        "        top = CAPS.get(kind, CAP)\n"
        "        if HIT_TOP and secs > top:\n"
        "            over = (secs / top) ** FX_OVER\n"
        "            if kind == 'burn':\n"
        "                value *= over\n"
        "            elif kind == 'slow':\n"
        "                value = min(.7, value * over)\n"
        "            elif kind == 'vuln':\n"
        "                value = min(.6, value * over)\n"
        "            elif kind == 'crack':\n"
        "                value = max(.1, 1 - (1 - value) * over)\n"
        "            elif kind in ('root', 'stun'):\n"
        "                mark(f, 'slow', min(CAP, secs), TRIP)\n"
        "        secs = min(top, secs)\n")
    assert src.count(old) == 1, "o mark da arena mudou: ajuste a régua"
    src = src.replace(old, new)
    old, new = 'if kind == "stun"', 'if (kind == "stun" or (HIT_TOP and kind == "root"))'  # o preso também ganha o instante sem poder ser preso de novo
    assert src.count(old) == 2, "o mark da arena mudou: ajuste a régua"
    exec(compile(src.replace(old, new), petarena.__file__, "exec"), petarena.__dict__)
    petarena.FX_OVER, petarena.TRIP = FX_OVER, TRIP
    petarena.HIT_TOP = None


_prototype()
ORIG_FIGHTER, ORIG_KIT = petarena.fighter, petdefense.kit
ORIG_CAPS = {"RATE_MAX": petarena.RATE_MAX, "REACH_MAX": petarena.REACH_MAX}


def band(raw: float, bands: tuple) -> float:
    """O valor que vale pelas faixas (como `petpower.crit`): até a primeira, um por um; depois, cada unidade custa mais."""
    pts, left, low = 0.0, max(0.0, raw), 0.0
    for top, cost in bands:
        span = (top - low) * cost
        if left <= span:
            return pts + left / cost
        pts, left, low = top, left - span, top
    return pts


def profile(kind: str | None, sigma: float) -> dict:
    """As seis forças de um bichinho com média `sigma`: o generalista, o especialista numa força ou o tanque."""
    if kind is None:
        return dict.fromkeys(AB.pet.STATS, sigma)
    if kind == "tanque":
        return {s: sigma * (1.75 if s in ("vida", "defesa") else .625) for s in AB.pet.STATS}
    return {s: sigma * (2.5 if s == kind else .7) for s in AB.pet.STATS}


def fighter_new(row, state, items, now, place=petarena.ARENA, ctx=None) -> dict:
    """A regra nova: o bruto (o golpe, o poder, a vida) pela força absoluta; o jeito pela proporção na escala `S0`; as faixas
    no lugar dos tetos; o poder abaixo do mínimo vira força do poder."""
    raw = ORIG_FIGHTER(row, state, items, now, place, ctx)

    def kit_eq(*a, **kw):
        k = ORIG_KIT(*a, **kw)
        s = k["stats"]
        sigma = sum(s.values()) / len(s) or 1.0
        f = min(1.0, S0 / sigma)
        return dict(k, stats={x: v * f for x, v in s.items()})

    petdefense.kit = kit_eq
    try:
        eq = ORIG_FIGHTER(row, state, items, now, place, ctx)
        m = kit_eq(row, state, items, now, place, ctx)["m"]
    finally:
        petdefense.kit = ORIG_KIT
    out = dict(eq, hp_max=raw["hp_max"], dmg=raw["dmg"], splash=raw["splash"], stats=raw["stats"])
    s, a = eq["stats"], raw["stats"]
    if BASE:  # a base da vida, do golpe e do poder cresce com a escala dele: o número de golpes para derrubar fica o do nível 30
        k = max(1.0, sum(a.values()) / len(a) / S0)
        for key, base, part in (("hp_max", petarena.HP0, petarena.HP_VIDA * a["vida"] + petarena.HP_DEF * a["defesa"]),
                                ("dmg", petarena.DMG0, petarena.DMG_F * a["forca"]), ("splash", petarena.SPL0, petarena.SPL_I * a["inteligencia"])):
            out[key] = raw[key] / (base + part) * (base * k + part)
    out["rate"] = band(eq["rate"], RATE_BANDS)
    out["reach"] = band(eq["reach"], REACH_BANDS)
    out["speed"] = band(petarena.SPEED0 + s["velocidade"] / petarena.SPEED_V, SPEED_BANDS)
    over = max(0, petarena.EVERY_MIN - eq["every"])
    out["every"] = max(petarena.EVERY_MIN, eq["every"])
    out["splash"] = out["splash"] * EVERY_OVER ** (over * petarena.SOFT_POWER)
    out["guard"] = band(m["guard"], GUARD_BANDS)
    out["thorns"] = band(m["thorns"], THORNS_BANDS)
    out["slow"] = band(eq["slow"], SLOW_BANDS)
    return out


BASE = True
ORIG_NUM: dict[str, float] = {}


def use(rule: str) -> None:
    """Liga a regra no processo (os trabalhos rodam em outros processos): `hoje`, `jeito` (só a proporção e as faixas) ou
    `nova` (e a base da vida, do golpe e do poder na escala dele, a trava do golpe que mata de uma vez e o efeito que
    passa do teto). Depois de `=`, os números do `petarena` a testar: `nova+a=SPEED_V:18;HIT_TOP:.35`."""
    global BASE
    rule, _, tweak = rule.partition("=")
    BASE = rule.startswith("nova")
    for name, value in ORIG_NUM.items():
        setattr(petarena if hasattr(petarena, name) else sys.modules[__name__], name, value)
    for pair in filter(None, tweak.split(";")):  # `--mexe`: os números a testar numa regra (`nova+a=SPEED_V:18;RATE_V:180`)
        key, value = pair.split(":")
        where = petarena if hasattr(petarena, key) else sys.modules[__name__]  # o número do jogo ou o da regra nova (S0, EVERY_OVER...)
        ORIG_NUM.setdefault(key, getattr(where, key))
        setattr(where, key, type(getattr(where, key))(float(value)))
    petarena.HIT_TOP = HIT_TOP if BASE else None
    if BASE or rule == "jeito":
        petarena.fighter = fighter_new
        petarena.RATE_MAX, petarena.REACH_MAX = RATE_BANDS[-1][0], REACH_BANDS[-1][0]
    else:
        petarena.fighter = ORIG_FIGHTER
        petarena.RATE_MAX, petarena.REACH_MAX = ORIG_CAPS["RATE_MAX"], ORIG_CAPS["REACH_MAX"]


def build(name: str, level: int, sigma: float, seed: int = 1, stat: str | None = "kit", talents=None, paths=None, element=None):
    """O bichinho de um jeito num estágio (no nível 30, as três primeiras escolhas e três talentos)."""
    kit = KITS[name]
    talents = kit["talents"] if talents is None else talents
    paths = kit["paths"] if paths is None else paths
    if level < 60:
        talents, paths = talents[:3], paths[:3]
    row, st, items = AB.make(seed, element or kit["element"], level, "equilibrado", tuple(paths), tuple(talents))
    st["stats"] = profile(kit["stat"] if stat == "kit" else stat, sigma)
    return row, st, items


def sheet(rule: str, args: tuple) -> dict:
    """A ficha da arena de um bichinho (sem lutar), na regra pedida, com o bruto do ritmo, do alcance e do poder."""
    use(rule)
    f = petarena.fighter(*args, AB.NOW)
    s = f["stats"] if rule == "hoje" else {k: v * min(1.0, S0 / (sum(f["stats"].values()) / 6)) for k, v in f["stats"].items()}
    raw_speed = petarena.SPEED0 + s["velocidade"] / petarena.SPEED_V
    return {"rate": min(petarena.RATE_MAX, f["rate"]), "rate_raw": f["rate"], "reach": min(petarena.REACH_MAX, f["reach"]), "reach_raw": f["reach"],
            "speed": f["speed"], "speed_raw": raw_speed, "every": max(petarena.EVERY_MIN, f["every"]), "every_raw": f["every"],
            "aim": min(petarena.AIM_MAX, f["dex"] / petarena.AIM_D), "aim_raw": f["dex"] / petarena.AIM_D,
            "crit": petpower.crit(f["crit"]), "guard": f["guard"], "thorns": f["thorns"], "slow": min(.5, f["slow"]), "slow_raw": f["slow"],
            "hp": f["hp_max"], "dmg": f["dmg"], "splash": f["splash"], "dex": f["dex"], "vel": f["vel"], "armor": f["armor"],
            "fx": effect(f, rule), **{k: f[k] for k in ("double", "bleed", "critdmg", "radius", "echo", "chill", "disrupt", "taunt")}}


def effect(f: dict, rule: str) -> float:
    """O efeito do poder do elemento contra um igual (o elemento neutro na roda), numa medida só: os segundos que valem
    (até o teto) vezes a força (o quanto o efeito pega, com os limites da arena); na regra nova, o tempo além do teto vira
    força, e o preso e o tonto saem lentos (`TRIP`) pelo resto."""
    total = 0.0
    k = petpower.POWER_LONG * f["fx_k"]
    deep = f["fx_k"] ** petarena.FX_DEEP
    for kind, v in petpower.power(f["element"])["fx"].items():
        if kind in ("push", "chain"):
            continue
        secs = (v[0] if isinstance(v, tuple) else v) * k * (petarena.STUN_K if kind == "stun" else 1.0)
        top = petarena.CAPS.get(kind, petarena.CAP)
        over = (secs / top) ** FX_OVER if rule != "hoje" and secs > top else 1.0
        power = {"burn": v[1] * deep * over if isinstance(v, tuple) else 0, "slow": min(.7, (v[1] if isinstance(v, tuple) else 0) * deep * over),
                 "vuln": min(.6, (v[1] if isinstance(v, tuple) else 0) * deep * over),
                 "crack": 1 - max(.1, 1 - (1 - (v[1] if isinstance(v, tuple) else 1)) * deep * over)}.get(kind, 1.0)
        total += min(top, secs) * power
        if kind in ("root", "stun") and rule != "hoje" and secs > top:
            total += (min(petarena.CAP, secs) - top) * TRIP
    return total


def duel(job) -> dict:
    """Uma luta de dois até sobrar um, na regra pedida: quem venceu, o tempo, e o que cada um fez (golpes por segundo de
    luta, acertos, críticos, poderes por minuto, a distância de cada golpe)."""
    rule, specs, k = job
    use(rule)
    now = AB.NOW + k * 3 * 3600
    fighters = [petarena.fighter(*build(**s, seed=1000 * (i + 1) + k), now) for i, s in enumerate(specs)]
    side = petarena.pacts(fighters, k, (0, 1))
    win, rp = petarena.brawl(fighters, side, now, k, petarena.TIME, last=True, hunt=True)
    out = {"win": win, "time": rp["time"], "who": []}
    for i in range(2):
        mine = [s for s in rp["shots"] if s[1] == i]
        hits = [s for s in mine if s[4] in (0, 1, 8) and s[3] > 0]
        tries = hits + [s for s in mine if s[4] == 3]
        alive = next((d[0] for d in rp["downs"] if d[1] == i), rp["time"]) or 1.0
        out["who"].append({"hits_s": len(tries) / alive, "hit": len(hits) / len(tries) if tries else 0.0,
                           "crit": sum(s[4] == 1 for s in hits) / len(hits) if hits else 0.0,
                           "power_min": sum(p[1] == i for p in rp["powers"]) / alive * 60,
                           "dmg": sum(s[3] for s in mine if s[3] > 0) / rp["hp_max"][1 - i]})
    return out


def battery(pool, rule: str, a: dict, b: dict, n: int) -> dict:
    """`n` lutas de `a` contra `b` (metade com quem desafia trocado). Devolve a vitória de `a` e as médias."""
    jobs = []
    for k in range(n):
        jobs.append((rule, [a, b] if k % 2 == 0 else [b, a], k))
    res = list(pool.map(duel, jobs))
    wins, me = 0, []
    for k, r in enumerate(res):
        mine = 0 if k % 2 == 0 else 1
        wins += mine in r["win"]
        me.append(r["who"][mine])
    return {"win": wins / n, "time": statistics.median(r["time"] for r in res),
            **{key: statistics.mean(x[key] for x in me) for key in me[0]}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("only", nargs="*")
    ap.add_argument("--lutas", type=int, default=40)
    ap.add_argument("--procs", type=int, default=16)
    ap.add_argument("--fim", action="store_true", help="o triângulo só no nível 300")
    ap.add_argument("--regras", default="hoje,nova", help="hoje, jeito (só a proporção e as faixas), nova (e a base na escala)")
    a = ap.parse_args()
    want = lambda name: not a.only or name in a.only  # noqa: E731
    n = a.lutas
    rules = tuple(a.regras.split(","))  # "nova+nome=K:V;K:V": a regra nova com números mexidos

    if want("tetos"):
        print("== a ficha de cada jeito em cada estágio: o que vale (e, entre parênteses, o bruto quando passa do teto)")
        print("   rit: golpes/s · alc: alcance · pas: passos/s · pod: o poder a cada N golpes · mir: a defesa que a mira fura ·")
        print("   cri: o crítico · gua/esp: a guarda e os espinhos · len: a lentidão em volta")
        for level, sigma in STAGES:
            for rule in rules:
                print(f"-- nível {level} (média {sigma:.0f}), regra {rule}")
                for name in KITS:
                    s = sheet(rule, build(name, level, sigma))
                    cut = lambda v, r, fmt: (fmt.format(v) + (f"({fmt.format(r)})" if r - v > 1e-6 else "")).ljust(13)  # noqa: E731
                    pod = (str(s["every"]) + (f"({s['every_raw']})" if s["every_raw"] < s["every"] else "")).ljust(13)
                    print(f"   {name:9} rit {cut(s['rate'], s['rate_raw'], '{:.2f}')} alc {cut(s['reach'], s['reach_raw'], '{:.0f}')}"
                          f" pas {cut(s['speed'], s['speed_raw'], '{:.0f}')} pod {pod}"
                          f" mir {cut(s['aim'], s['aim_raw'], '{:.2f}')} cri {s['crit']:.0%}  gua {s['guard']:.2f} esp {s['thorns']:.2f}"
                          f" len {cut(s['slow'], s['slow_raw'], '{:.2f}')}")

    if want("marginal"):
        print("== o benefício de cada talento (o II, contra o kit do jeito sem ele) e de cada escolha (contra o kit sem a do")
        print("   nível dela), na ficha da arena; NULO = não muda nada do que promete. efe: o efeito do poder do elemento")
        print("   (o tempo que vale vezes a força; o preso e o tonto contam a lentidão de depois, na regra nova)")
        keys = {"rate": "rit", "reach": "alc", "speed": "pas", "every": "pod", "crit": "cri", "guard": "gua", "thorns": "esp", "slow": "len",
                "dmg": "gol", "splash": "pdr", "hp": "vid", "fx": "efe", "double": "dup", "bleed": "san", "critdmg": "let",
                "radius": "rai", "echo": "eco", "chill": "gel", "disrupt": "que", "taunt": "pro", "aim": "mir"}
        flat = ("crit", "guard", "thorns", "slow", "every", "double", "bleed", "critdmg", "echo", "chill", "disrupt", "taunt", "aim")
        rows = []
        for t, spec in petpower.TALENTS.items():
            if spec.get("tree_only") or (spec.get("element") and spec["element"] not in ("folha", "mare")):
                continue
            who = next((n_ for n_, k in KITS.items() if t in k["talents"] and n_ != "geral"), "geral")
            if spec.get("element") == "folha":
                who = "controle"
            rest = tuple(x for x in KITS[who]["talents"] if x != t)
            rows.append((t, who, {"talents": rest}, {"talents": rest + (t, t)}))
        for lvl, m in petpower.PATHS.items():
            idx = lvl // 10 - 1
            for p in m["options"]:
                who = next((n_ for n_, k in KITS.items() if p in k["paths"] and n_ != "geral"), "geral")
                rest = tuple(KITS[who]["paths"][:idx]) + tuple(KITS[who]["paths"][idx + 1:])
                rows.append((p, who, {"paths": rest}, {"paths": rest + (p,)}))
        for level, sigma in (STAGES[0], STAGES[-1]):
            print(f"-- nível {level} (o kit cheio, média {sigma:.0f})")
            nulls = {r: 0 for r in rules}
            for name, who, base, more in rows:
                cells = []
                for rule in rules:
                    b, x = sheet(rule, build(who, 60, sigma, **base)), sheet(rule, build(who, 60, sigma, **more))
                    moved = [f"{lab} {x[key] - b[key]:+.2f}" if key in flat else f"{lab} {x[key] / b[key] - 1:+.0%}"
                             for key, lab in keys.items() if abs(x[key] - b[key]) > 1e-4 and (key in flat or b[key])]
                    nulls[rule] += not moved
                    cells.append(f"{rule.split('=')[0]}: " + (", ".join(moved) if moved else "NULO"))
                print(f"   {name:11} ({who:8}) " + " | ".join(c.ljust(56) for c in cells))
            print("   os nulos: " + " · ".join(f"{r.split('=')[0]} {v} de {len(rows)}" for r, v in nulls.items()))

    with ProcessPoolExecutor(a.procs) as pool:
        if want("duelo"):
            print("== o especialista contra o generalista, a mesma soma de forças e o mesmo número de talentos e escolhas")
            print("   (a vitória do especialista · o tempo · golpes por segundo · acerta · crítico · poderes por minuto)")
            for name in ("golpe", "tanque", "arcano", "alcance", "veloz", "controle"):
                for level, sigma in STAGES:
                    cells = []
                    for rule in rules:
                        r = battery(pool, rule, {"name": name, "level": level, "sigma": sigma}, {"name": "geral", "level": level, "sigma": sigma}, n)
                        cells.append(f"{rule.split('=')[0]} {r['win']:4.0%} {r['time']:4.1f}s {r['hits_s']:.2f}/s {r['hit']:3.0%} cri {r['crit']:3.0%} pod {r['power_min']:4.1f}")
                    print(f"   {name:8} nível {level:3} · " + " | ".join(cells))
            print("== só a força treinada (o mesmo kit do generalista): o treino ainda vale?")
            for stat in ("forca", "destreza", "velocidade", "inteligencia", "tanque"):
                for level, sigma in STAGES:
                    cells = []
                    for rule in rules:
                        r = battery(pool, rule, {"name": "geral", "level": level, "sigma": sigma, "stat": stat},
                                    {"name": "geral", "level": level, "sigma": sigma}, n)
                        cells.append(f"{rule.split('=')[0]} {r['win']:4.0%} {r['time']:4.1f}s {r['hits_s']:.2f}/s pod {r['power_min']:4.1f}")
                    print(f"   {stat:12} nível {level:3} · " + " | ".join(cells))
        if want("triangulo"):
            names = ("golpe", "tanque", "arcano", "alcance", "veloz", "controle")
            for level, sigma in ((STAGES[1], STAGES[3]) if not a.fim else (STAGES[3],)):
                for rule in rules:
                    print(f"== quem vence quem, nível {level}, regra {rule} (a linha vence a coluna; a média é contra os outros cinco)")
                    print("   " + " " * 9 + "".join(x[:7].rjust(8) for x in names) + "   média · tempo")
                    for x in names:
                        cells, wins, times = [], [], []
                        for y in names:
                            if x == y:
                                cells.append("—".rjust(8))
                                continue
                            r = battery(pool, rule, {"name": x, "level": level, "sigma": sigma}, {"name": y, "level": level, "sigma": sigma}, n)
                            cells.append(f"{r['win']:.0%}".rjust(8))
                            wins.append(r["win"])
                            times.append(r["time"])
                        print(f"   {x:9}" + "".join(cells) + f"   {statistics.mean(wins):4.0%} · {statistics.median(times):4.1f}s")
        if want("nivel"):
            print("== o nível ainda manda (sem liga nivelada): o mesmo jeito, um estágio acima contra um abaixo")
            for name in ("golpe", "tanque", "arcano", "geral"):
                for (lv1, s1), (lv0, s0) in ((STAGES[1], STAGES[0]), (STAGES[2], STAGES[1]), (STAGES[3], STAGES[2]), ((330, 2400.0), STAGES[3])):
                    cells = []
                    for rule in rules:
                        r = battery(pool, rule, {"name": name, "level": lv1, "sigma": s1}, {"name": name, "level": lv0, "sigma": s0}, n)
                        cells.append(f"{rule.split('=')[0]} {r['win']:4.0%} {r['time']:4.1f}s")
                    print(f"   {name:7} {lv1} ({s1:.0f}) contra {lv0} ({s0:.0f}) · " + " | ".join(cells))


if __name__ == "__main__":
    main()
