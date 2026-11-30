"""Os tetos da arena: onde a progressão natural apaga a especialização, e o que cada regra proposta muda (`nova`, a
primeira, recusada pelo dono em 30/11/2026; `absoluta`, a segunda, com o contrato de identidade dele; `livre`, a terceira,
recusada porque amarrava o equilíbrio ao nível e a razões entre as forças; `poder`, a quarta: as forças como hoje, sem
teto, a escala pelo Poder dos itens e o equilíbrio nos talentos, `docs/bichinho-arena-tetos.md`, seção 12).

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
    uv run python scripts/arena_tetos.py arena --regras hoje,poder     # a arena de seis, quem cai volta

Os estágios (`STAGES`) usam a média das forças (com os itens) dos bichinhos da produção em 30/11/2026: uns 55 no nível
30, 300 no 90, 900 no 180 e 2.000 no 300. O especialista põe 2,5 vezes a média na força dele e 0,7 nas outras (o
tanque, 1,75 na vida e na defesa); o generalista, a média em todas: a mesma soma. Os itens entram só nas forças (o
poder do item na arena é pequeno de propósito, `petarena.GEAR_K`). Fica de fora: a rede aprendida de cada conta (as
sementes variam), o tempo do lugar e a árvore nova de talentos (a régua usa a de três graus).
"""

from __future__ import annotations

import argparse
import math
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import arena_balance as AB  # noqa: E402

from cardline import petarena, petdefense, petpower, pettalents  # noqa: E402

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
    """As regras em estudo, só na régua: reescreve o `petarena` em memória, com cada mudança ligada por um número do módulo
    (desligado, a luta é a de hoje). Nada muda no arquivo. Roda sobre o `petarena` da pasta de trabalho (o de 30/11/2026)."""
    src = Path(petarena.__file__).read_text()

    def swap(old: str, new: str, count: int = 1) -> None:
        nonlocal src
        assert src.count(old) == count, f"o petarena mudou: ajuste a régua ({old.strip()[:60]})"
        src = src.replace(old, new)

    # o golpe que mata de uma vez (a primeira proposta): o estouro acima de HIT_TOP da vida volta como garra
    old = next(line + "\n" for line in src.splitlines() if line.startswith("        dmg = max(1.0, dmg * (1 - "))
    swap(old, ("        dmg = max(1.0, dmg / (1 + guard)) if GUARD_DIV else " + old.split("= ", 1)[1]) if "(1 - guard)" in old else old)
    swap("        g[\"hp\"] = max(0.0, g[\"hp\"] - dmg)\n        if kind in (0, 1, 2, 6, 8)",
         "        if HIT_TOP and kind in (2, 5) and dmg > HIT_TOP * g['hp_max']:  # o estouro que passa do limite volta como garra\n"
         "            top = HIT_TOP * g['hp_max']\n"
         "            if kind == 2 and 0 <= i:\n"
         "                fighters[i]['charge'] = min(every(fighters[i]) - 1, fighters[i]['charge'] + int((dmg - top) / top * every(fighters[i])))\n"
         "            dmg = top\n"
         "        g[\"hp\"] = max(0.0, g[\"hp\"] - dmg)\n        if kind in (0, 1, 2, 6, 8)")
    # o efeito além do teto (a primeira proposta) e o retorno decrescente do controle (a livre: cada preso ou tonto repetido
    # dentro de DR_WIN segundos dura DR_K vezes o anterior, sem imunidade)
    swap('        if kind == "stun" and t < f["st"].get("calm", [0.0])[0]:\n            return\n        secs = min(CAPS.get(kind, CAP), secs)\n',
         '        ck = "calm" if kind == "stun" else "calm_" + kind\n'
         '        if (kind == "stun" or ((HIT_TOP or DR_K) and kind == "root")) and t < f["st"].get(ck, [0.0])[0]:\n'
         '            if not DR_K:\n'
         '                return\n'
         '            secs *= DR_K ** f["st"][ck][1]\n'
         '        top = CAPS.get(kind, CAP)\n'
         '        if (HIT_TOP or OVERFLOW) and secs > top:\n'
         '            over = (secs / top) ** FX_OVER\n'
         '            if kind == "burn":\n'
         '                value *= over\n'
         '            elif kind == "slow":\n'
         '                value = min(.7, value * over)\n'
         '            elif kind == "vuln":\n'
         '                value = min(.6, value * over)\n'
         '            elif kind == "crack":\n'
         '                value = max(.1, 1 - (1 - value) * over)\n'
         '            elif kind in ("root", "stun"):\n'
         '                mark(f, "slow", min(CAP, secs), TRIP)\n'
         '        secs = min(top, secs)\n')
    swap('        if kind == "stun":\n            f["st"]["calm"] = [until + STUN_GUARD, 0.0, -1]\n',
         '        if kind == "stun" or ((HIT_TOP or DR_K) and kind == "root"):\n'
         '            n = f["st"][ck][1] + 1 if DR_K and t < f["st"].get(ck, [0.0])[0] else 1\n'
         '            f["st"][ck] = [until + (DR_WIN if DR_K else STUN_GUARD), n, -1]\n')
    # a defesa relativa ao golpe que chega (o golpe grande fura mais) e a mira que não fura o poder
    swap("        return 100 / (100 + ARMOR * armor)\n",
         "        if REL_ARMOR:\n"
         "            hit = (by['splash'] * petpower.POWER_K if power else by['dmg']) if by else f['dmg']\n"
         "            a = ARMOR * armor\n"
         "            return 1 - a / (a + REL_ARMOR * max(1.0, hit))\n"
         "        return 100 / (100 + ARMOR * armor)\n")
    swap('aim = 1 - min(AIM_MAX, by["dex"] / AIM_D) if by else 1.0',
         'aim = (1 - (by["aim"] if "aim" in by else min(AIM_MAX, by["dex"] / AIM_D))) if by and not (REL_ARMOR and power) else 1.0')
    swap("* mitigate(g, True)\n", "* mitigate(g, True, f if REL_ARMOR else None)\n")
    # o acerto: pela razão (absoluta) ou pela curva logística da razão (livre), sem piso nem teto
    swap('min(.98, max(.5, HIT0 + (f["dex"] - g["vel"]) / HIT_D',
         'min(HIT_HI, max(HIT_LO, (f["dex"] / max(1.0, f["dex"] + HIT_RATIO * g["vel"])) if HIT_RATIO else '
         '(1 / (1 + math.exp(-(SIG0 + SIG_K * math.log(max(1.0, f["dex"]) / max(1.0, g["vel"])))))) if SIG_K else '
         'HIT0 + (HIT_LOG * math.log(max(1.0, f["dex"]) / max(1.0, g["vel"])) if HIT_LOG else (f["dex"] - g["vel"]) / HIT_D)')
    for old, new in (("min(.6, on(", "min(VULN_TOP, on("), ('min(.7, fx["slow"][1] * deep)', 'min(SLOW_TOP, fx["slow"][1] * deep)'),
                     ('max(.1, 1 - (1 - fx["crack"]', 'max(CRACK_TOP, 1 - (1 - fx["crack"]')):
        swap(old, new, src.count(old) or 1)
    # a lentidão que divide (livre: nunca para ninguém) e a aura sem teto
    swap('speed = me["speed"] * (1 - on(me, "slow")) * (1 - aura(i))',
         'speed = me["speed"] / (1 + on(me, "slow")) / (1 + aura(i)) if SLOW_DIV else me["speed"] * (1 - on(me, "slow")) * (1 - aura(i))')
    swap('(1 - on(f, "slow") / 2) * (1 - aura(i) / 2)',
         '((1 / (1 + on(f, "slow") / 2) / (1 + aura(i) / 2)) if SLOW_DIV else (1 - on(f, "slow") / 2) * (1 - aura(i) / 2))')
    swap("return min(.5, max((fighters[j]", "return min(AURA_TOP, max((fighters[j]")
    # bater: mais de um golpe no mesmo passo quando o ritmo passa do passo (livre), e a garra por golpe que cai com o ritmo
    swap('            f["cd"] = 1 / max(.2, min(RATE_MAX, rate))\n'
         '            f["charge"] += 1\n'
         '            if f["charge"] >= every(f) or (f["stance"] == "especial" and f["charge"] >= every(f) - 1):\n'
         '                power(i, j)\n'
         '            else:\n'
         '                strike(i, j)\n',
         '            step = 1 / max(MULTI and 1e-3 or .2, min(RATE_MAX, rate))\n'
         '            f["cd"] = f["cd"] + step if MULTI else step\n'
         '            many = 1\n'
         '            while MULTI and f["cd"] <= 0 and many < 60:\n'
         '                f["cd"] += step\n'
         '                many += 1\n'
         '            for _ in range(many):\n'
         '                if fighters[j]["hp"] <= 0 or f["hp"] <= 0:\n'
         '                    break\n'
         '                if GARRA_EXP:  # a garra por golpe cai com o ritmo acima do centro do nível (o veloz não vira o arcano)\n'
         '                    f["charge"] += min(1.0, (f["garra_ref"] * step) ** GARRA_EXP)\n'
         '                else:\n'
         '                    f["charge"] += min(1.0, (f.get("garra_ref") or GARRA_RATE) * step) if GARRA_RATE else 1\n'
         '                if f["charge"] >= every(f) or (f["stance"] == "especial" and f["charge"] >= every(f) - 1):\n'
         '                    power(i, j)\n'
         '                else:\n'
         '                    strike(i, j)\n')
    # a areia do tamanho da luta (a terceira direção): o maior alcance da luta cabe como o alcance mais longo de hoje
    # (`ZOOM`); o alcance e os passos de todos se medem nessa areia, e o número de cada um não muda
    swap("    W, H = FIELD\n    side = list(side)\n",
         "    W, H = FIELD\n    side = list(side)\n"
         "    if ZOOM:\n"
         "        zoom = max(1.0, max(f['reach'] for f in fighters) / ZOOM)\n"
         "        for f in fighters:\n"
         "            f['reach'], f['speed'] = f['reach'] / zoom, f['speed'] / zoom\n")
    exec(compile(src, petarena.__file__, "exec"), petarena.__dict__)
    petarena.FX_OVER, petarena.TRIP = FX_OVER, TRIP
    defaults()


def defaults() -> None:
    """Os números das regras em estudo no `petarena`, todos desligados (a luta de hoje)."""
    for name, value in {"VULN_TOP": .6, "SLOW_TOP": .7, "CRACK_TOP": .1, "HIT_HI": .98, "HIT_LO": .5, "AURA_TOP": .5, "REL_ARMOR": None,
                        "GARRA_RATE": None, "GARRA_EXP": None, "HIT_LOG": None, "HIT_TOP": None, "SIG_K": None, "SIG0": 0.0, "DR_K": None,
                        "DR_WIN": 4.0, "GUARD_DIV": False, "SLOW_DIV": False, "MULTI": False, "HIT_RATIO": None, "ZOOM": None, "OVERFLOW": False}.items():
        setattr(petarena, name, value)


# a arena de antes de 30/11/2026 (com os tetos): só nela as regras em estudo rodam (as reescritas do `_prototype` são do
# código de lá; para medir de novo, `git checkout b635bae`). Na de agora (a regra `poder` no jogo), só `hoje`, com números.
LEGACY = hasattr(petarena, "RATE_MAX")
if LEGACY:
    _prototype()
ORIG_FIGHTER, ORIG_KIT = petarena.fighter, petdefense.kit


def _kit_power(row, state, item, now, place, ctx=None, caps=True) -> dict:
    """O kit do bichinho de mentira na arena de agora: sem itens, ele leva o Poder típico do nível dele (`STAGE_POWER`,
    guardado em `state["poder"]` por `build`), porque a vida da arena cresce com o Poder."""
    k = ORIG_KIT(row, state, item, now, place, ctx, caps)
    if not item and state.get("poder") and place == petarena.ARENA:
        k["power"] = 10 ** (state["poder"] / 10)
    return k


if not LEGACY:
    petdefense.kit = _kit_power
ORIG_CAPS = {"RATE_MAX": petarena.RATE_MAX, "REACH_MAX": petarena.REACH_MAX, "EVERY_MIN": petarena.EVERY_MIN, "CAPS": dict(petarena.CAPS),
             "CAP": petarena.CAP, "STUN_GUARD": petarena.STUN_GUARD, "FX_DEEP": petarena.FX_DEEP, "GUARD_MAX": petarena.GUARD_MAX,
             "THORNS_MAX": petarena.THORNS_MAX, "AIM_MAX": petarena.AIM_MAX} if LEGACY else {}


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


REL_ARMOR, GARRA_RATE, HIT_LOG = 5.0, 1.0, .25  # a regra absoluta: a defesa contra 5 vezes o golpe, a garra de um golpe por segundo, o acerto pela razão
# a regra do dono (a segunda proposta, 30/11/2026): cada atributo que a areia limita (o ritmo, o alcance, os passos, a garra do
# poder, o crítico, a mira, a lentidão) é o centro do nível (a conta de hoje com a média das forças, que satura devagar) vezes
# o quanto a build puxa aquela força (a força ÷ a média das seis, `TILT`), vezes os talentos; o limite da areia vem só no fim,
# e o que passa dele vira golpe (o ritmo) ou crítico (o alcance). A força bruta (golpe, poder, vida) segue a absoluta.
CENTER = {"rate": ((1.5, 1), (2.0, 2), (2.5, 4)), "reach": ((24.0, 1), (28.0, 2), (30.0, 4)), "speed": ((12.0, 1), (14.0, 2), (16.0, 4)),
          "crit": ((.2, 1), (.28, 2), (.32, 4)), "slow": ((.12, 1), (.16, 2), (.2, 4))}
TILT = {"rate": .9, "reach": .6, "speed": .8, "crit": .7, "slow": .8, "cost": .8}
LIMIT = {"rate": 5.0, "reach": 55.0, "speed": 32.0}  # o limite da areia (o passo de 0,2 s, a largura de 100)
COST_FLOOR, COST_STEP, COST_TOP = 2.0, .8, 3.5  # a garra do poder: o centro cai com o nível até 3,5; a build e os talentos (0,8 por golpe a menos) até 2
GARRA_CENTER = 1.0  # 0: a garra por segundo fixa (`GARRA_RATE`); 1: cheia até o ritmo do centro do nível, só o ritmo acima dele enche menos
HP_K, REACH_TOP = 1.0, 55.0
POWER_FREQ = 0.0  # a regra livre: o poder perde força com a cadência (`(garra ÷ 6)^POWER_FREQ`)  # a vida da arena (a régua `ritmo`) e o alcance mais longo
REL_ARMOR, GARRA_RATE, HIT_LOG = 5.0, 1.0, .25  # a defesa contra 5 vezes o golpe, a garra de um golpe por segundo, o acerto pela razão


# a regra livre (o dono, 30/11/2026: "os tetos deveriam ser a exceção da exceção... o que não pode é todo mundo soltar a mesma
# quantidade de poder ou atacar na mesma velocidade/distância/força"): nada tem teto; o que cresce sem limite com o nível
# (o ritmo, a força, a vida) é absoluto, e o que a areia limita pela geometria (o alcance, os passos) ou pelo sentido (a
# chance, a fração) é pela razão entre as forças. As contas abaixo dão, no nível 30 equilibrado, os números de hoje.
LIVRE = {"reach": (16.5, .8), "speed": (8.8, .8), "crit": .11, "aim": .11, "slow": .087, "cost": (6.0, 1.0, 50.0), "step": .85,
         "garra": .7, "sig": (1.735, 1.5), "armor": 5.0, "dr": (.5, 4.0)}


def fighter_livre(row, state, items, now, place=petarena.ARENA, ctx=None) -> dict:
    """A regra livre: o ritmo pela velocidade absoluta (e a vida da arena cresce com o ritmo médio do nível, para a luta não
    encurtar com o nível); o alcance e os passos pela razão da força pela média das seis; a garra do poder pela inteligência
    sobre a média; a garra por golpe cai com o ritmo acima do médio; o crítico, a mira e a lentidão pela razão. Os talentos
    somam sem o teto de `petpower.CAPS`."""
    caps = petpower.CAPS
    petpower.CAPS = {}
    try:
        out = ORIG_FIGHTER(row, state, items, now, place, ctx)
        m = ORIG_KIT(row, state, items, now, place, ctx)["m"]
    finally:
        petpower.CAPS = caps
    A, L = petarena, LIVRE
    s = out["stats"]
    sig = sum(s.values()) / len(s) or 1.0
    r = lambda stat: max(1.0, s[stat]) / sig  # noqa: E731
    center = A.RATE0 * (1 + sig / A.RATE_V)
    rebase(out, out, s)
    out["hp_max"] = round(out["hp_max"] * center / (A.RATE0 * (1 + S0 / A.RATE_V)) * HP_K)
    out["garra_ref"] = center
    out["reach"] = L["reach"][0] * r("destreza") ** L["reach"][1] * m["reach"] ** A.REACH_SOFT
    out["speed"] = L["speed"][0] * r("velocidade") ** L["speed"][1]
    out["crit"] = A.CRIT0 + L["crit"] * r("destreza") + m["crit"] + (A.STAR_CRIT if not petpower.basic(out["element"])["fx"] else 0.0)
    out["aim"] = L["aim"] * r("destreza")
    base, gamma, k = L["cost"]
    out["every"] = base * ((sig + k) / (s["inteligencia"] + k)) ** gamma * L["step"] ** max(0, -m["every"])
    out["splash"] *= min(1.0, out["every"] / base) ** POWER_FREQ  # a contrapartida da cadência: o poder que sai mais vezes bate menos
    out["slow"] = L["slow"] * r("defesa") * m["slow"]
    out["guard"], out["thorns"] = m["guard"], m["thorns"]
    for key in ("echo", "lifesteal", "chill", "disrupt"):
        out[key] = m[key]
    return out


# a terceira direção (30/11/2026, o dono: "não gosto de amarrar o balanceio ao nível, já temos o poder dos itens [...] e
# ele já tem função de balanceio"; "você voltou a amarrar tudo em status e colocar tetos/% neles"): as forças fazem o que
# fazem hoje, absolutas e sem teto, e os talentos valem inteiros (o que a descrição diz, sem a potência `SOFT`); a escala
# da arena é o Poder dos itens (o número da Ficha), e não o nível; a areia cabe o maior alcance da luta; o poder custa
# garra pelos talentos (a inteligência deixa o poder mais forte, não mais frequente); o equilíbrio entre as builds vem das
# contrapartidas dos talentos, como a Fúria, o Arcano, o Firme e o Canalizar já têm.
POWER_HP = 15.0  # a vida da arena: cada ponto de Poder dá 1 ÷ POWER_HP a mais (15: +6,7% por ponto)
ARC_DISCOUNT = 2  # quem é da trilha do arcano paga tanto a menos de garra
FREQ_K = .85  # na arena, cada golpe que os talentos adiantam o poder (Foco, Arcano, Ampulheta, Oráculo) deixa o poder tanto
OVER_K = 1.1  # o poder a cada golpe que ainda sobra talento: cada golpe a menos vira tanto de força do poder
COST0 = 8  # a garra do poder sem talento nenhum (hoje, 6 na arena e 7 na defesa, menos a inteligência)
STAGE_POWER = {30: 35.0, 60: 90.0, 90: 180.0, 180: 520.0, 300: 1000.0, 330: 1200.0}  # o Poder dos bichinhos da produção em
# 30/11/2026 por nível (uns 135 no 75 e 930 no 278: o item passa do nível do bichinho, porque vem do muro)
HIT_K = .18  # o acerto: a destreza de quem bate contra a velocidade de quem desvia (iguais: 85%)
ZOOM_REACH = 45.0  # a areia: o maior alcance da luta vale o alcance mais longo de hoje
FULL_TALENTS = 0  # 1: os talentos inteiros; 0: o empilhamento de hoje (`SOFT`), que fica
CONTROL_CAP = 1  # a exceção: o preso e o tonto seguem com o tempo máximo de hoje, o que passa vira lentidão (`TRIP`)
OSIRIS = .77  # o Oráculo: o quanto do reforço de hoje (1,3) fica (,77: nada; ele só adianta o poder)
ARCANO_SWAP = 0.0  # o Arcano (escolha do 10): o poder bate tanto (no lugar do golpe 15% menor)
IMPETO_RATE = 0.0  # o Ímpeto: o ritmo por grau (hoje 1,15)
CONTRA_RATE = 1  # a contrapartida do ritmo (Ímpeto e Cadência): tanto de garra a mais no poder por grau
CONTRA_REACH = 0.0  # a contrapartida do alcance (Olho de águia): o ritmo cai tanto por grau
CONTRA_THORNS = 0.0  # a contrapartida dos espinhos: o golpe do tanque cai tanto por grau
CONTRA_ROOT = 0.0  # a contrapartida da raiz (Raiz funda): o golpe enrosca menos vezes
BUFF_FX = 1.0  # o reforço do controle (os talentos do elemento esticam o efeito tanto a mais)
ORIG_MODS = {k: dict(v["mod"]) for k, v in petpower.TALENTS.items()} | {k: dict(v[1]["mod"]) for k, v in petpower.PATH_OF.items()}


def _contra() -> None:
    """As contrapartidas em estudo nos talentos (só na régua): o original e, por cima, o que `CONTRA_*` pede."""
    for key, mod in ORIG_MODS.items():
        spec = petpower.TALENTS[key] if key in petpower.TALENTS else petpower.PATH_OF[key][1]
        spec["mod"] = dict(mod)
    for key in ("impeto", "cadencia"):
        spec = petpower.TALENTS.get(key) or petpower.PATH_OF[key][1]
        if CONTRA_RATE:
            spec["mod"]["every"] = spec["mod"].get("every", 0) + CONTRA_RATE
    if CONTRA_REACH:
        petpower.TALENTS["aguia"]["mod"]["rate"] = 1 - CONTRA_REACH
    if CONTRA_THORNS:
        petpower.TALENTS["espinhos"]["mod"]["dmg"] = 1 - CONTRA_THORNS
    if CONTRA_ROOT:
        petpower.TALENTS["raiz_funda"]["mod"]["basic_chance"] = .4 * (1 - CONTRA_ROOT)
    if OSIRIS != 1.0 or "splash" in petpower.PATH_OF["oraculo"][1]["mod"]:
        petpower.PATH_OF["oraculo"][1]["mod"]["splash"] = ORIG_MODS["oraculo"]["splash"] * OSIRIS
    if ARCANO_SWAP:  # o Arcano: a contrapartida passa do golpe (que o arcano quase não usa) para o poder
        petpower.PATH_OF["arcano"][1]["mod"] = {"every": -2, "splash": ARCANO_SWAP}
    if IMPETO_RATE:
        petpower.TALENTS["impeto"]["mod"]["rate"] = IMPETO_RATE
    if BUFF_FX != 1.0:
        for key, spec in petpower.TALENTS.items():
            if spec.get("element") and "fx" in spec["mod"]:
                spec["mod"]["fx"] = ORIG_MODS[key]["fx"] * BUFF_FX


def _contra_off() -> None:
    for key, mod in ORIG_MODS.items():
        spec = petpower.TALENTS[key] if key in petpower.TALENTS else petpower.PATH_OF[key][1]
        spec["mod"] = dict(mod)


def cost(state: dict, every: float, mood: float = 0.0) -> tuple[float, float]:
    """A garra do poder pelos talentos: `COST0`, menos `ARC_DISCOUNT` para quem é da trilha do arcano (a maioria dos
    talentos no arcano, `pettalents.lean`), mais o que os talentos e as escolhas mexem. Um poder por golpe é o mais que dá:
    o que passaria disso vira força do poder (`OVER_K` por golpe), e não se perde."""
    base = COST0 - (ARC_DISCOUNT if pettalents.lean(state) == "arcano" else 0)
    raw = base + every - mood
    return max(1.0, raw), max(0.0, 1.0 - raw)


def poder_of(k: dict, state: dict) -> float:
    """O Poder dos itens (o número da Ficha); o bichinho de mentira, sem itens, leva o Poder típico do nível dele."""
    if k["power"] > 1.0:
        return 10 * math.log10(k["power"])
    return STAGE_POWER.get(AB.pet.level_of(state["xp"]), 0.0)


def fighter_poder(row, state, items, now, place=petarena.ARENA, ctx=None) -> dict:
    """A terceira direção: as contas de hoje sem teto, os talentos inteiros, a vida pelo Poder e a garra pelos talentos."""
    caps = petpower.CAPS
    petpower.CAPS = {}
    try:
        out = ORIG_FIGHTER(row, state, items, now, place, ctx)
        k = ORIG_KIT(row, state, items, now, place, ctx)
    finally:
        petpower.CAPS = caps
    A, m = petarena, k["m"]
    if FULL_TALENTS:  # o talento faz o que a descrição diz (sem a potência `SOFT` do empilhamento)
        for key, soft in (("dmg", A.SOFT), ("splash", A.SOFT_POWER), ("rate", A.SOFT), ("hp_max", A.SOFT)):
            v = m["hp" if key == "hp_max" else key]
            out[key] *= v / v ** soft if v else 1.0
        out["reach"] *= m["reach"] / m["reach"] ** A.REACH_SOFT
    P = poder_of(k, state)
    if k["power"] <= 1.0:  # o golpe e o poder do item, como na arena de hoje (`GEAR_K` por potência de dez)
        out["dmg"] *= 1 + A.GEAR_K * P / 10
        out["splash"] *= 1 + A.GEAR_K * P / 10
    out["poder"] = P
    out["hp_max"] = round(out["hp_max"] * (1 + P / POWER_HP))
    out["every"], over = cost(state, m["every"])
    out["splash"] *= OVER_K ** over * FREQ_K ** max(0, -m["every"])  # a contrapartida de adiantar o poder: bate menos
    out["speed"] = A.SPEED0 + out["stats"]["velocidade"] / A.SPEED_V
    out["aim"] = 0.0  # a mira vira a defesa contra o tamanho do golpe (`REL_ARMOR`)
    out["slow"] = A.AURA0 * m["slow"]  # a lentidão em volta vem dos talentos (a defesa absoluta passaria de 100%)
    out["guard"], out["thorns"] = m["guard"], m["thorns"]
    for key in ("echo", "lifesteal", "chill", "disrupt"):
        out[key] = m[key]
    return out


def fighter_def(row, state, items, now, place=petarena.ARENA, ctx=None) -> dict:
    """A regra sem tetos (o dono, 30/11/2026: "tira os tetos tudo, deixa igual na defesa do mapa"): o ritmo, o alcance, o
    crítico, a cadência do poder e a lentidão saem das contas de `petdefense.fighter`, sem teto; os talentos multiplicam
    inteiros, como na defesa (sem a potência `SOFT`). A força bruta (o golpe, o poder, a vida) segue a da arena, porque a da
    defesa multiplica pelo poder dos itens (até 10¹³), que é a régua contra os monstrinhos."""
    out = ORIG_FIGHTER(row, state, items, now, place, ctx)
    k = ORIG_KIT(row, state, items, now, place, ctx)
    m, s, traits, will = k["m"], out["stats"], k["traits"], k["will"]
    A = petarena
    for key, soft in (("dmg", A.SOFT), ("splash", A.SOFT_POWER)):
        out[key] *= m[key] / m[key] ** soft if m[key] else 1.0
    out["hp_max"] = round(out["hp_max"] * m["hp"] / m["hp"] ** A.SOFT)
    out["rate"] = .8 * (1 + s["velocidade"] / 300) * (1 - .1 * traits["dorminhoco"] * will) * m["rate"]
    out["reach"] = (9 + s["destreza"] / 45) * m["reach"]
    out["crit"] = s["destreza"] / 2500 + m["crit"] + (A.STAR_CRIT if not petpower.basic(out["element"])["fx"] else 0.0)
    out["every"] = max(2, 7 - int(s["inteligencia"] // 150) + m["every"])
    out["slow"] = min(.5, s["defesa"] / 2000 * m["slow"])
    out["speed"] = A.SPEED0 + s["velocidade"] / A.SPEED_V
    out["guard"], out["thorns"] = m["guard"], m["thorns"]
    return out


def fighter_abs(row, state, items, now, place=petarena.ARENA, ctx=None) -> dict:
    """A regra do dono: o centro do nível vezes a puxada da build vezes os talentos, com o limite da areia no fim."""
    out = ORIG_FIGHTER(row, state, items, now, place, ctx)
    m = ORIG_KIT(row, state, items, now, place, ctx)["m"]
    s = out["stats"]
    sig = sum(s.values()) / len(s) or 1.0
    tilt = lambda stat, key: (max(1.0, s[stat]) / sig) ** TILT[key]  # noqa: E731
    A = petarena
    center = {"rate": band(A.RATE0 * (1 + sig / A.RATE_V), CENTER["rate"]), "reach": band(A.REACH0 + sig / A.REACH_D, CENTER["reach"]),
              "speed": band(A.SPEED0 + sig / A.SPEED_V, CENTER["speed"]), "crit": band(A.CRIT0 + sig / A.CRIT_D, CENTER["crit"]),
              "slow": band(A.AURA0 + sig / A.AURA_D, CENTER["slow"])}
    traits = 1 - .1 * AB.pet.personality(row["seed"], state)["dorminhoco"] * AB.pet.will(state)
    rate = center["rate"] * tilt("velocidade", "rate") * traits * m["rate"] ** A.SOFT
    out["rate"] = min(LIMIT["rate"], rate)
    out["dmg"] *= max(1.0, rate / LIMIT["rate"]) ** .5  # o ritmo além do passo da luta vira golpe mais forte
    reach = center["reach"] * tilt("destreza", "reach") * m["reach"] ** A.REACH_SOFT
    out["reach"] = min(LIMIT["reach"], reach)
    star = A.STAR_CRIT if not petpower.basic(out["element"])["fx"] else 0.0
    out["crit"] = center["crit"] * tilt("destreza", "crit") + m["crit"] + star + max(0.0, reach / LIMIT["reach"] - 1) * .2
    out["speed"] = min(LIMIT["speed"], center["speed"] * tilt("velocidade", "speed"))
    top = max(COST_TOP, A.EVERY0 - sig / A.EVERY_I)
    out["every"] = max(COST_FLOOR, top / tilt("inteligencia", "cost") * COST_STEP ** max(0, -m["every"]))
    out["slow"] = center["slow"] * tilt("defesa", "slow") * m["slow"]
    out["guard"] = band(m["guard"], GUARD_BANDS)
    out["thorns"] = band(m["thorns"], THORNS_BANDS)
    if BASE:
        rebase(out, out, s)
    out["hp_max"] = round(out["hp_max"] * HP_K)
    out["garra_ref"] = center["rate"] * GARRA_CENTER if GARRA_CENTER else None  # a garra cheia até o ritmo do centro do nível
    out["reach"] = min(out["reach"], REACH_TOP)
    return out


def rebase(out: dict, raw: dict, a: dict) -> None:
    """A base da vida, do golpe e do poder cresce com a escala dele: o número de golpes para derrubar fica o do nível 30."""
    k = max(1.0, sum(a.values()) / len(a) / S0)
    for key, base, part in (("hp_max", petarena.HP0, petarena.HP_VIDA * a["vida"] + petarena.HP_DEF * a["defesa"]),
                            ("dmg", petarena.DMG0, petarena.DMG_F * a["forca"]), ("splash", petarena.SPL0, petarena.SPL_I * a["inteligencia"])):
        out[key] = raw[key] / (base + part) * (base * k + part)


BASE = True
ORIG_NUM: dict[tuple[str, str], float] = {}


def use(rule: str) -> None:
    """Liga a regra no processo (os trabalhos rodam em outros processos): `hoje`, `jeito` (só a proporção e as faixas) ou
    `nova` (e a base da vida, do golpe e do poder na escala dele, a trava do golpe que mata de uma vez e o efeito que
    passa do teto). Depois de `=`, os números do `petarena` a testar: `nova+a=SPEED_V:18;HIT_TOP:.35`."""
    global BASE
    rule, _, tweak = rule.partition("=")
    if not LEGACY:  # a arena de agora: só `hoje`, com os números a testar (`hoje=POWER_HP:10`)
        if rule != "hoje":
            raise SystemExit("As regras em estudo rodam na arena de antes (git checkout b635bae); a de agora já é a regra `poder`.")
        for (mod, name), value in ORIG_NUM.items():
            setattr(sys.modules[mod], name, value)
        for pair in filter(None, tweak.split(";")):
            key, value = pair.split(":")
            ORIG_NUM.setdefault(("cardline.petarena", key), getattr(petarena, key))
            setattr(petarena, key, type(getattr(petarena, key))(float(value)))
        return
    defaults()
    BASE = rule.startswith("nova") or "+base" in rule
    for (mod, name), value in ORIG_NUM.items():
        setattr(sys.modules[mod], name, value)
    petarena.HIT_TOP = HIT_TOP if BASE else None
    absolute = rule.startswith("absoluta")
    petarena.REL_ARMOR, petarena.GARRA_RATE, petarena.HIT_LOG = (REL_ARMOR, GARRA_RATE, HIT_LOG) if absolute else (None, None, None)
    livre = rule.startswith("livre")
    poder = rule.startswith("poder")
    nocap = rule.startswith("defesa")
    petarena.CAPS, petarena.CAP = ({}, 1e9) if nocap else (dict(ORIG_CAPS["CAPS"]), ORIG_CAPS["CAP"])
    petarena.STUN_GUARD, petarena.FX_DEEP = (0.0, 0.0) if nocap else (ORIG_CAPS["STUN_GUARD"], ORIG_CAPS["FX_DEEP"])
    petarena.GUARD_MAX, petarena.THORNS_MAX, petarena.AIM_MAX = (1.0, 1.0, 1.0) if nocap else (ORIG_CAPS["GUARD_MAX"], ORIG_CAPS["THORNS_MAX"], ORIG_CAPS["AIM_MAX"])
    petarena.VULN_TOP, petarena.SLOW_TOP, petarena.CRACK_TOP, petarena.HIT_HI, petarena.HIT_LO = (9.0, .95, 0.0, 1.0, 0.0) if nocap else (.6, .7, .1, .98, .5)
    if livre:
        pass
    elif nocap:
        petarena.fighter = fighter_def
        petarena.RATE_MAX, petarena.REACH_MAX, petarena.EVERY_MIN, petarena.SPEED_MAX = 1e9, 1e9, 2, 1e9
    elif absolute:
        petarena.HIT_TOP = HIT_TOP
        petarena.fighter = fighter_abs
        petarena.RATE_MAX, petarena.REACH_MAX, petarena.EVERY_MIN = LIMIT["rate"], LIMIT["reach"], COST_FLOOR
    elif BASE or rule == "jeito":
        petarena.fighter = fighter_new
        petarena.RATE_MAX, petarena.REACH_MAX = RATE_BANDS[-1][0], REACH_BANDS[-1][0]
    else:
        petarena.fighter = ORIG_FIGHTER
        petarena.RATE_MAX, petarena.REACH_MAX = ORIG_CAPS["RATE_MAX"], ORIG_CAPS["REACH_MAX"]
    if not absolute and not nocap and not livre:
        petarena.EVERY_MIN = ORIG_CAPS["EVERY_MIN"]
    if livre:
        L = LIVRE
        petarena.fighter = fighter_livre
        petarena.CAPS, petarena.CAP, petarena.STUN_GUARD = {}, 1e9, 0.0
        petarena.GUARD_MAX = petarena.THORNS_MAX = petarena.AIM_MAX = 9.0
        petarena.RATE_MAX, petarena.REACH_MAX, petarena.EVERY_MIN = 1e9, 1e9, .25
        petarena.VULN_TOP, petarena.SLOW_TOP, petarena.CRACK_TOP, petarena.HIT_HI, petarena.HIT_LO, petarena.AURA_TOP = 9.0, 9.0, 0.0, 1.0, 0.0, 9.0
        petarena.REL_ARMOR, petarena.GARRA_EXP, petarena.SIG0, petarena.SIG_K = L["armor"], L["garra"], *L["sig"]
        petarena.DR_K, petarena.DR_WIN = L["dr"]
        petarena.GUARD_DIV = petarena.SLOW_DIV = petarena.MULTI = True
    if poder:
        petarena.fighter = fighter_poder
        petarena.CAPS, petarena.CAP, petarena.STUN_GUARD = {}, 1e9, 0.0
        petarena.GUARD_MAX = petarena.THORNS_MAX = petarena.AIM_MAX = 9.0
        petarena.RATE_MAX, petarena.REACH_MAX, petarena.EVERY_MIN, petarena.SPEED_MAX = 1e9, 1e9, 1, 1e9
        petarena.VULN_TOP, petarena.SLOW_TOP, petarena.CRACK_TOP, petarena.HIT_HI, petarena.HIT_LO, petarena.AURA_TOP = 9.0, .95, 0.0, 1.0, 0.0, .95
        petarena.REL_ARMOR, petarena.DR_K, petarena.DR_WIN = LIVRE["armor"], *LIVRE["dr"]
        petarena.MULTI = True
        if CONTROL_CAP:  # a exceção da exceção: ficar parado não é jogo (o pedido do começo: nada de controle permanente)
            petarena.CAPS, petarena.CAP, petarena.HIT_TOP, petarena.OVERFLOW = dict(ORIG_CAPS["CAPS"]), 1e9, None, True
    # os números a testar, por último (`nova+a=SPEED_V:18;HIT_TOP:.35`); o que existe no `petarena` muda lá, o resto aqui
    for pair in filter(None, tweak.split(";")):
        key, value = pair.split(":")
        for where in {petarena, sys.modules[__name__]}:
            if hasattr(where, key):
                ORIG_NUM.setdefault((where.__name__, key), getattr(where, key))
                setattr(where, key, type(getattr(where, key) or 0.0)(float(value)))
    petarena.HIT_RATIO, petarena.ZOOM = (HIT_K, ZOOM_REACH) if poder else (None, None)
    _contra() if poder else _contra_off()


def build(name: str, level: int, sigma: float, seed: int = 1, stat: str | None = "kit", talents=None, paths=None, element=None):
    """O bichinho de um jeito num estágio (no nível 30, as três primeiras escolhas e três talentos)."""
    kit = KITS[name]
    talents = kit["talents"] if talents is None else talents
    paths = kit["paths"] if paths is None else paths
    if level < 60:
        talents, paths = talents[:3], paths[:3]
    row, st, items = AB.make(seed, element or kit["element"], level, "equilibrado", tuple(paths), tuple(talents))
    st["stats"] = profile(kit["stat"] if stat == "kit" else stat, sigma)
    st["poder"] = STAGE_POWER.get(level, 0.0)  # o Poder típico do nível (a arena de agora o lê pelo kit, `_kit_power`)
    return row, st, items


def sheet(rule: str, args: tuple) -> dict:
    """A ficha da arena de um bichinho (sem lutar), na regra pedida, com o bruto do ritmo, do alcance e do poder."""
    use(rule)
    f = petarena.fighter(*args, AB.NOW)
    s = f["stats"] if rule.startswith(("hoje", "absoluta", "defesa", "livre", "poder")) else {k: v * min(1.0, S0 / (sum(f["stats"].values()) / 6)) for k, v in f["stats"].items()}
    raw_speed = petarena.SPEED0 + s["velocidade"] / petarena.SPEED_V
    top = lambda name, default: getattr(petarena, name, default)  # noqa: E731  (a arena de agora não tem teto)
    aim = f.get("aim", min(top("AIM_MAX", 0.0), f["dex"] / top("AIM_D", 1.0)))
    return {"rate": min(top("RATE_MAX", math.inf), f["rate"]), "rate_raw": f["rate"], "reach": min(top("REACH_MAX", math.inf), f["reach"]),
            "reach_raw": f["reach"], "speed": f["speed"], "speed_raw": raw_speed, "every": max(top("EVERY_MIN", 1), f["every"]),
            "every_raw": f["every"], "aim": aim, "aim_raw": aim,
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
        top = petarena.CAPS.get(kind, getattr(petarena, "CAP", math.inf))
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


ROYALE = ("golpe", "tanque", "arcano", "alcance", "veloz", "controle")


def royale(job) -> dict:
    """Um ciclo da arena contínua: seis, um de cada build, cada um de um elemento (o controle é da folha), todos contra
    todos; quem cai volta em 10 s. Devolve os pontos de cada build, quem ficou de campeão, o tempo, os poderes por minuto,
    os golpes por segundo e o tempo preso ou tonto de cada um."""
    rule, level, sigma, k = job
    use(rule)
    els = ("mare", "brasa", "folha", "raio", "sombra", "rocha")
    order = ROYALE[k % 6:] + ROYALE[:k % 6]
    fs = [petarena.fighter(*build(n, level, sigma, seed=5000 + k * 10 + i, element="folha" if n == "controle" else els[(i + k) % 6]), AB.NOW)
          for i, n in enumerate(order)]
    side = list(range(6))
    win, rp = petarena.brawl(fs, side, AB.NOW, k, petarena.TIME, last=True, hunt=False, respawn=10.0)
    pts = petarena.score(rp, side, win[0] if win else None)
    out = {}
    for i, n in enumerate(order):
        held, end = 0.0, 0.0  # o tempo preso ou tonto, sem contar duas vezes o que se sobrepõe
        for a_, b_ in sorted((m[0], min(m[1], rp["time"])) for m in rp["fx"] if m[3] == i and m[2] in ("root", "stun")):
            held += max(0.0, b_ - max(a_, end))
            end = max(end, b_)
        out[n] = {"pts": pts[i].get("pontos", sum(pts[i].values())), "champ": i in win, "pod": sum(p[1] == i for p in rp["powers"]) / rp["time"] * 60,
                  "hits": sum(s[1] == i for s in rp["shots"] if s[4] in (0, 1, 3, 8)) / rp["time"], "held": held / rp["time"],
                  "downs": sum(d[1] == i for d in rp["downs"])}
    return {"who": out, "time": rp["time"]}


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
                    pod = (f"{s['every']:.3g}" + (f"({s['every_raw']:.3g})" if s["every_raw"] < s["every"] else "")).ljust(13)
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
        if want("arena"):
            print("== a arena de verdade: seis, um de cada build, todos contra todos, quem cai volta em 10 s (60 ciclos de 60 s)")
            print("   a parte dos pontos de cada build · campeão · poderes por minuto · golpes por segundo · preso ou tonto")
            for level, sigma in (STAGES[1], STAGES[3]):
                for rule in rules:
                    res = list(pool.map(royale, [(rule, level, sigma, k) for k in range(max(n, 60))]))
                    mean = lambda name, key: statistics.mean(r["who"][name][key] for r in res)  # noqa: E731
                    tot = sum(mean(x, "pts") for x in ROYALE) or 1
                    print(f"   {rule.split('=')[0]:10} nível {level:3} · pontos " + " ".join(f"{x[:5]} {mean(x, 'pts') / tot:3.0%}" for x in ROYALE)
                          + " · campeão " + " ".join(f"{x[:3]} {mean(x, 'champ'):3.0%}" for x in ROYALE))
                    print(f"   {'':10} {'':9} · pod/min " + " ".join(f"{x[:5]} {mean(x, 'pod'):4.0f}" for x in ROYALE)
                          + " · golpes/s " + " ".join(f"{x[:3]} {mean(x, 'hits'):4.1f}" for x in ROYALE)
                          + " · preso " + " ".join(f"{x[:3]} {mean(x, 'held'):3.0%}" for x in ROYALE)
                          + " · quedas " + " ".join(f"{x[:3]} {mean(x, 'downs'):3.1f}" for x in ROYALE))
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
