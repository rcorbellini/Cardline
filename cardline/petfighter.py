"""O lutador: o motor do jogador, um só para a defesa, a arena e os chefões (o motor único, `docs/bichinho-motor-unico.md`).

O dono (09/12/2026): "a engine do player, ou seja [...] como o player ataca, com que frequência ele ataca, como funciona seu
crítico, como o poder funciona, como os talentos e elemento dele funciona". Aqui o kit (`petdefense.kit`: as forças com o
equipamento, os talentos, as escolhas únicas, os efeitos dos itens, a condição e o tempo do lugar) vira os números da luta:
o golpe, o poder e de quantos em quantos golpes ele sai, o ritmo, o alcance, os passos, o crítico, a lentidão em volta, a
defesa, a guarda e a vida. As curvas moram aqui uma vez.

**O que muda de um motor para outro mora no perfil** (`Profile`, um por motor: `DEFESA`, `ARENA` e `CHEFOES`). Cada campo
do perfil que difere entre os três é uma diferença a convergir (a seção 6 do documento): convergir é igualar o número no
perfil, medir, e depois apagar o campo. O perfil é o mapa da dívida: quanto menos campo, mais um motor só.

**A ficha de cada campo** (`as_defense`, `as_arena`, `as_brawler`): o que a defesa, a arena e os chefões leem do lutador, com
os nomes e os arredondamentos de hoje. Os campos de luta (`petdefense.simulate`, `petarena.brawl`, `petreunion.fight`)
continuam os seus, porque o lugar, a areia e o chefão são campos diferentes.

**A etapa 1 (10/12/2026):** o lutador nasce ao lado dos três de hoje (`petdefense.fighter`, `petarena.fighter` e
`petreunion.brawler`) e reproduz cada um com diferença zero, conferida campo a campo nos bichinhos do banco
(`scripts/bichinho_motores.py paralelo`) e nos testes.

**A etapa 2 (14/12/2026):** a arena, a defesa e os chefões respondem pelo lutador (`ON`), depois de quatro dias de paralelo
sem nenhuma ficha diferente e das lutas refeitas iguais (`scripts/bichinho_motores.py refaz`). O motor de hoje segue ao lado,
conferindo, e responde se o lutador falhar.

**A troca e o paralelo no jogo de verdade (10/12/2026, antes da etapa 2).** O dono: "antes de começar a pôr no novo motor,
mesmo que só pra testar, é importante ver se ele tem as métricas e conseguimos distinguir da forma atual". As três entradas
de hoje (`petdefense.fighter`, `petarena.fighter`, `petreunion.brawler`) passam por `route`: `ON` diz quais já usam o
lutador (a etapa 2 põe uma por commit), e o outro motor roda ao lado, quieto (sem contar a rede duas vezes), para conferir
campo a campo. Tudo vai para as métricas (`pet_stats`, área `motor`): quantas vezes cada motor respondeu, quantas fichas o
paralelo conferiu, quantas diferiram e em que campo, os erros e o tempo de cada um. Cada luta gravada leva o motor de agora
(`stage`). A leitura é `scripts/bichinho_painel.py --parte motor`.
"""

from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass, replace
from functools import cache

from . import pet, petarena, petdefense, petmetrics, petpower, pettalents, petsupport

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Profile:
    """O que um motor faz com o lutador. Cada campo que difere entre os perfis é uma decisão a convergir."""

    name: str
    caps: bool  # os talentos que somam param no teto (`petpower.CAPS`); sem teto, valem inteiros
    item: str  # "inteiro": o poder dos itens multiplica o golpe, o poder e a vida (cresce em exponencial com o nível do item);
    # "log": `GEAR_K` por potência de dez no golpe e no poder, e a vida pela escala do Poder dos itens (`petarena.power_scale`)
    dmg: tuple[float, float]  # o golpe: a base e o que vale cada ponto de força
    splash: tuple[float, float]  # o poder: a base e o que vale cada ponto de inteligência
    spell_scale: float  # o poder acompanha a escala do Poder dos itens elevada a tanto (só com o item em "log")
    freq_k: float  # cada golpe que os talentos adiantam o poder o deixa tanto mais fraco (1: nada)
    rate: tuple[float, float]  # o ritmo: a base, em golpes por segundo, e a velocidade que o dobra (pelo foco e pelas faixas)
    reach: tuple[float, float]  # o alcance: a base e a destreza que vale um ponto (pelo foco)
    screen: str  # as faixas do alcance (`petpower.REACH_BANDS`): o tamanho da tela
    speed: tuple[float, float]  # os passos por segundo: a base e a velocidade que vale um passo (pelo foco)
    crit: tuple[float, float]  # o crítico: a base e a destreza que vale um ponto
    star: float  # o crítico a mais de quem não tem elemento (o golpe que brilha)
    crit_rule: str  # "faixas": as faixas já na ficha; "bruto": a ficha leva o bruto e as faixas entram na luta; "teto": o bruto até `crit_top`
    crit_top: float
    soft: tuple[float, float, float]  # a potência dos talentos que multiplicam: o golpe, o ritmo e a vida; o poder; o alcance (1: inteiros)
    hp: tuple[float, float]  # a vida: a base e o que vale cada ponto de vida
    lives_k: float  # cada vida a mais da casa (talentos, escolhas, itens) vale tanto de vida
    cond_hp: bool  # a condição (doente, faminto, triste) pesa na vida
    mood: bool  # o humor da hora entra na ficha (na defesa); nos outros, ele entra no meio da luta
    asleep: bool  # dormindo ou longe, golpe, poder e vida ficam zero (a torre que não defende)
    slow: str  # "faixas": a defesa ÷ `slow_d` vezes os talentos, nas faixas (`petpower.slow`); "aura": `petarena.AURA0` vezes os talentos
    slow_d: float
    guard_top: float | None  # a guarda até tanto (None: sem teto)


@cache
def profiles() -> dict[str, Profile]:
    """Os perfis de hoje, com as constantes de cada motor (lidas na hora: o lutador não fixa número nenhum por conta própria).
    A arena é a base (é o motor mais novo, sem teto e com o item em logaritmo); a defesa e os chefões dizem o que trocam."""
    a = petarena
    arena = Profile(
        name="arena", caps=False, item="log", dmg=(a.DMG0, a.DMG_F), splash=(a.SPL0, a.SPL_I), spell_scale=a.POWER_SCALE,
        freq_k=a.FREQ_K, rate=(a.RATE0, a.RATE_V), reach=(a.REACH0, a.REACH_D), screen="arena", speed=(a.SPEED0, a.SPEED_V),
        crit=(a.CRIT0, a.CRIT_D), star=a.STAR_CRIT, crit_rule="bruto", crit_top=1.0, soft=(a.SOFT, a.SOFT_POWER, a.REACH_SOFT),
        hp=(a.HP0, a.HP_VIDA), lives_k=a.LIFE_K, cond_hp=False, mood=False, asleep=False, slow="aura", slow_d=0.0, guard_top=None)
    d = petdefense
    defesa = replace(
        arena, name="defesa", caps=True, item="inteiro", dmg=(6.0, .25), splash=(4.0, .3), spell_scale=0.0, freq_k=1.0,
        rate=(.8, 300.0), reach=(9.0, 45.0), screen="defesa", crit=(0.0, 2500.0), star=0.0, crit_rule="faixas", soft=(1.0, 1.0, 1.0),
        hp=(d.SURV_HP0, d.SURV_VIDA), lives_k=0.0, cond_hp=True, mood=True, asleep=True, slow="faixas", slow_d=2000.0)
    chefoes = replace(arena, name="chefoes", crit_rule="teto", crit_top=.75, guard_top=.6)
    return {p.name: p for p in (defesa, arena, chefoes)}


def leveled(state: dict, items) -> tuple[dict, list]:
    """O nivelado do evento e do covil: as forças somam `petdefense.EVENT_STATS` na mesma proporção, e os itens ficam no
    `EVENT_LEVEL`. O bichinho e as contas continuam os mesmos; só a entrada é nivelada (o Level Sync do FFXIV)."""
    stats = state["stats"]
    total = sum(stats.values()) or 1
    return (state | {"stats": {k: round(petdefense.EVENT_STATS * v / total) for k, v in stats.items()}},
            [dict(i, level=petdefense.EVENT_LEVEL) for i in (items or ())])


def fighter(row, state: dict, items, now: float, place: str, profile: str, ctx: str | None = None) -> dict:
    """O lutador no perfil `profile` ("defesa", "arena" ou "chefoes"): os números da luta, sem arredondar. `ctx` é o contexto
    do único dos itens (`pve`, `pvp`, `pvm`; None: pelo lugar)."""
    p = profiles()[profile]
    k = petdefense.kit(row, state, items, now, place, ctx, caps=p.caps)
    s, m, traits, will, awake = k["stats"], k["m"], k["traits"], k["will"], k["awake"]
    mind = pet.mind(row, state, now) if p.mood and awake else {"mods": {}, "label": None}  # o humor da rede vira jeito de lutar
    mood = mind["mods"]
    md = lambda key: mood.get(key, 0.0)  # noqa: E731
    first, second = pet.lead(row, state)  # o par que vale (com o Elixir do avesso, a afinidade na frente)
    # a garra do poder sai dos talentos e da trilha (`petpower.garra`): a inteligência deixa o poder mais forte, não mais frequente
    every, over = petpower.garra(pettalents.lean(state) == "arcano", m["every"], round(md("power")))
    if p.item == "log":
        rating = 10 * math.log10(max(1.0, k["power"]))  # o Poder dos itens, o número da Ficha (`petgear.rating`)
        item = 1 + petarena.GEAR_K * rating / 10
        scale = petarena.power_scale(rating)  # a escala da luta: a vida e uma fração do poder crescem com o Poder dos itens
    else:
        rating, item, scale = None, k["power"], 1.0
    heart = k["cond"] * k["home"]
    stack, stack_spell, stack_reach = p.soft
    # o ritmo pelo foco e pelas faixas (`petpower.focus_k` e `cadence`): a parte da velocidade nas forças, não o tamanho dela,
    # e um teto que ninguém alcança; o que as faixas tiram vira força no golpe e no poder (`push`)
    pace, push = petpower.cadence(p.rate[0] * (1 + s["velocidade"] / p.rate[1]) * petpower.focus_k(s) * (1 - .1 * traits["dorminhoco"] * will)
                                  * m["rate"] ** stack * (1 + md("rate")))
    # a garra no ritmo do centro (`petpower.GARRA_CENTRO`): o ritmo com a velocidade na média das forças; cada golpe enche o
    # centro ÷ o próprio, e a sobra de quem já solta um poder por golpe vira força do poder (`floor`)
    c = petpower.centered(s)
    center, _ = petpower.cadence(p.rate[0] * (1 + c["velocidade"] / p.rate[1]) * petpower.focus_k(c) * (1 - .1 * traits["dorminhoco"] * will)
                                 * m["rate"] ** stack * (1 + md("rate")))
    gain, floor = petpower.garra_gain(pace, center, every)
    on = awake or not p.asleep
    dmg = ((p.dmg[0] + p.dmg[1] * (s["forca"] + m["def_dmg"] * s["defesa"])) * item * heart * (1 + .15 * traits["valente"] * will)
           * (1 + md("dmg")) * m["dmg"] ** stack * push)
    # o poder: o que passa de um por golpe vira força (`over`); cada golpe adiantado pelos talentos o deixa mais fraco (`freq_k`)
    splash = ((p.splash[0] + p.splash[1] * (s["inteligencia"] + m["vel_spell"] * s["velocidade"])) * item * scale ** p.spell_scale * heart
              * m["splash"] ** stack_spell * over * p.freq_k ** max(0.0, -m["every"]) * push * floor)
    crit = p.crit[0] + s["destreza"] / p.crit[1] + m["crit"] + md("crit") + (p.star if not petpower.basic(first)["fx"] else 0.0)
    crit = petpower.crit(crit) if p.crit_rule == "faixas" else min(p.crit_top, crit) if p.crit_rule == "teto" else crit
    slow = petpower.slow(s["defesa"] / p.slow_d * m["slow"] + md("slow")) if p.slow == "faixas" else petarena.AURA0 * m["slow"]
    hp = (p.hp[0] + p.hp[1] * s["vida"]) * (k["power"] if p.item == "inteiro" else scale) * (k["cond"] if p.cond_hp else 1.0) * m["hp"] ** stack * (1 + p.lives_k * m["lives"])
    return {"profile": p.name, "row": row, "state": state, "items": items, "kit": k, "mind": mind, "traits": traits, "will": will,
            "awake": awake, "element": first, "element2": second, "rating": rating, "item": item,
            "dmg": dmg if on else 0.0, "splash": splash if on else 0.0, "every": every, "rate": pace, "gain": gain,
            "reach": petpower.reach((p.reach[0] + petpower.focus(s, "destreza") / p.reach[1]) * m["reach"] ** stack_reach * (1 + md("reach")), p.screen),
            "speed": p.speed[0] + petpower.focus(s, "velocidade") / p.speed[1], "crit": crit, "miss": md("miss"), "slow": slow,
            "hp": hp if on else 0.0, "armor": s["defesa"] + m["vel_armor"] * s["velocidade"],
            "guard": m["guard"] if p.guard_top is None else min(p.guard_top, m["guard"])}


# as fichas de cada campo: o que a defesa, a arena e os chefões leem hoje, com os nomes e os arredondamentos deles

_MODS = ("bleed", "radius", "echo", "critdmg", "disrupt", "thorns", "chill", "regen", "taunt", "lifesteal")


def as_defense(f: dict, owner: bool, place: str, ctx: str | None) -> dict:
    """A torre da defesa (`petdefense.fighter`): arredondada, com as vidas da casa, o passo da caça e o humor."""
    row, state, k = f["row"], f["state"], f["kit"]
    s, m = k["stats"], k["m"]
    return {"pet": row["id"], "user": row["user_id"], "name": row["name"], "element": f["element"], "element2": f["element2"],
            "awake": f["awake"], "owner": owner, "power": round(k["power"], 3), "cond": k["cond"],
            "hunt_pace": pet.rhythm(row, state, f["traits"])["pace"] if place in petdefense.SURVIVAL and ctx is None else 1.0,
            "dmg": round(f["dmg"], 3), "rate": round(f["rate"], 3), "gain": f["gain"], "reach": round(f["reach"], 2), "crit": round(f["crit"], 3),
            "every": f["every"], "miss": round(f["miss"], 3), "splash": round(f["splash"], 3), "slow": round(f["slow"], 3),
            "lives": min(petdefense.LIVES_MAX - petdefense.LIVES, int(s["vida"] // 60) + m["lives"]) if owner else 0,
            "mood": f["mind"]["label"], "retarget_tries": petdefense.RETARGET_TRIES.get(f["mind"].get("top"), 2),
            "spice": k["spice"], "double": m["double"], "fx_k": m["fx"], "chain_add": m["chain"],
            "basic_chance": m["basic_chance"], "talents": k["talents"], "bonds": k["bonds"], "hp": round(f["hp"], 3),
            "defense_stat": s["defesa"], "defense": f["armor"], "guard": f["guard"], "hp_k": m["hp"], "tree_sig": k["tree_sig"],
            **{key: m[key] for key in _MODS}, **{key: m[key] for key in petpower.COMBAT_MODS}}


def as_arena(f: dict) -> dict:
    """O bichinho na arena (`petarena.fighter`): o crítico bruto (as faixas entram na luta, com o humor), a vida inteira."""
    k = f["kit"]
    s, m = k["stats"], k["m"]
    return {"row": f["row"], "state": f["state"], "item": f["items"], "element": f["element"], "element2": f["element2"],
            "talents": k["talents"], "bonds": k["bonds"], "gear": round(f["item"], 3), "rating": round(f["rating"], 1),
            "spice": petarena.SPICE_EL.get(f["element2"], petarena.SPICE) if k["spice"] else 0.0,  # o tempero do arcano
            "hp_max": round(f["hp"]), "dmg": f["dmg"], "splash": f["splash"], "rate": f["rate"], "gain": f["gain"], "reach": f["reach"], "crit": f["crit"],
            "every": f["every"], "slow": f["slow"], "speed": f["speed"], "armor": f["armor"], "dex": s["destreza"], "stats": s,
            "vel": s["velocidade"], "double": m["double"], "fx_k": m["fx"], "chain_add": m["chain"], "basic_chance": m["basic_chance"],
            "guard": f["guard"], **{key: m[key] for key in _MODS}, **{key: m[key] for key in petpower.COMBAT_MODS}}


def as_brawler(f: dict) -> dict:
    """O bichinho na luta solta dos chefões (`petreunion.brawler`): o kit da arena, e a personalidade decide a distância (o
    valente cola, o sensível fica na ponta do alcance)."""
    row, k, traits = f["row"], f["kit"], f["traits"]
    m = k["m"]
    return {"pet": row["id"], "user": row["user_id"], "name": row["name"], "element": f["element"], "element2": f["element2"],
            "hp_max": float(round(f["hp"])), "dmg": f["dmg"], "splash": f["splash"], "rate": f["rate"], "reach": f["reach"], "speed": f["speed"],
            "armor": f["armor"], "dex": k["stats"]["destreza"], "crit": f["crit"], "critdmg": m["critdmg"], "every": f["every"],
            "guard": f["guard"], "thorns": m["thorns"], "regen": m["regen"], "lifesteal": m["lifesteal"], "spell_heal": m.get("spell_heal", 0.0),
            "taunt": m["taunt"], "echo": m["echo"], "bleed": m["bleed"], "double": m["double"], "disrupt": m["disrupt"],
            "pref": max(.35, min(.95, .8 - .4 * traits.get("valente", 0.0) + .15 * traits.get("sensivel", 0.0))), "brave": traits.get("valente", 0.0),
            "gain": f["gain"], **{key: m[key] for key in petsupport.MODS}}


def defense(row, state: dict, items, now: float, owner: bool, place: str, ctx: str | None = None) -> dict:
    """A torre da defesa pelo lutador (o `petdefense.fighter` de hoje). O "evento" é o nivelado, com o único dos chefões."""
    if ctx == "evento":
        state, items = leveled(state, items)
        ctx = "pvm"
    return as_defense(fighter(row, state, items, now, place, "defesa", ctx), owner, place, ctx)


def arena(row, state: dict, items, now: float, place: str | None = None, ctx: str | None = None) -> dict:
    """O bichinho na arena pelo lutador (o `petarena.fighter` de hoje). Sem `place`, a Arena (lida na hora: quem importa a
    arena primeiro chega aqui antes dela terminar de carregar)."""
    return as_arena(fighter(row, state, items, now, place or petarena.ARENA, "arena", ctx))


def brawler(row, state: dict, items, now: float, place: str, level: bool = True) -> dict:
    """O bichinho na luta dos chefões pelo lutador (o `petreunion.brawler` de hoje): nivelado no evento e no covil, de verdade
    na Reunião e na Rainha."""
    state, items = leveled(state, items) if level else (state, list(items or ()))
    return as_brawler(fighter(row, state, items, now, place, "chefoes", "pvm"))


# --- a troca e o paralelo (a etapa 2) -------------------------------------------------------------------------------------

ENTRIES = ("defesa", "arena", "chefoes")  # as três entradas de hoje: petdefense.fighter, petarena.fighter, petreunion.brawler
# As que já respondem pelo lutador (a etapa 2, 14/12/2026, uma por commit, depois de quatro dias de paralelo com zero fichas
# diferentes e zero erros, e das lutas refeitas iguais: `scripts/bichinho_motores.py refaz`). O motor de hoje segue ao lado,
# conferindo, e responde se o lutador falhar.
ON: frozenset[str] = frozenset(ENTRIES)  # as três: o motor único em tudo (`stage()` grava "unico" em cada luta)
SHADOW_SECS = 300.0  # o paralelo confere cada bichinho, em cada variação da entrada, no máximo uma vez a cada 5 min
TOL = 1e-12  # a diferença relativa que ainda é a mesma conta (a ordem das multiplicações muda o último algarismo)
_seen: dict[tuple, float] = {}


def stage() -> str:
    """O motor de agora, o que cada luta gravada leva (`motor`): "antigo" (os três de hoje), "unico" (o lutador em tudo) ou
    as entradas que já trocaram ("defesa+arena")."""
    if not ON:
        return "antigo"
    if ON >= set(ENTRIES):
        return "unico"
    return "+".join(e for e in ENTRIES if e in ON)


def same(a, b) -> bool:
    """O mesmo valor: igual, ou o mesmo número até `TOL` (relativo), entrando nos dicionários e nas listas."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, float) or isinstance(b, float):
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
            return a == b or abs(a - b) <= TOL * max(abs(a), abs(b)) or (math.isnan(a) and math.isnan(b))
        return False
    return a == b


def differ(old: dict, new: dict) -> list[str]:
    """Os campos que diferem entre a ficha do motor de hoje e a do lutador (os que faltam num dos dois também)."""
    return sorted((old.keys() ^ new.keys()) | {k for k in old.keys() & new.keys() if not same(old[k], new[k])})


def _copy(x):
    """Uma cópia do que a entrada recebe, para o paralelo não mexer no bichinho do jogo (a linha do banco não muda)."""
    if isinstance(x, dict):
        return {k: _copy(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_copy(v) for v in x]
    if isinstance(x, tuple):
        return tuple(_copy(v) for v in x)
    if isinstance(x, set):
        return {_copy(v) for v in x}
    return x  # os números, os textos e as linhas do banco (sqlite3.Row), que não mudam


def route(entry: str, old, new, variant: tuple, row, *args) -> dict:
    """Uma entrada de hoje (`entry`) pelo motor que responde agora (`ON`), com o outro ao lado, de vez em quando, conferindo.

    - responde o lutador (`new`) quando a entrada está em `ON`; senão, o motor de hoje (`old`). Se o lutador falhar, o de
      hoje responde, e o erro conta (`falha:<entrada>`): a troca nunca derruba a luta;
    - o paralelo: no máximo uma vez a cada `SHADOW_SECS` por bichinho e por variação (`variant`: o dono, o lugar, o
      contexto), o outro motor calcula a mesma ficha com uma cópia do que a entrada recebeu, dentro de
      `petmetrics.quiet` (a rede não conta duas vezes), e as duas são comparadas campo a campo. Um erro no paralelo só
      conta (`erro:<entrada>`), nunca chega ao jogo;
    - as métricas (área `motor`, por conta e dia): `usa:<entrada>:<motor>` (as respostas, com o tempo), `confere:<entrada>`
      (as fichas conferidas), `ms:<entrada>:<motor>` (o tempo de cada um na mesma ficha), `difere:<entrada>` e
      `campo:<entrada>:<campo>` (o que diferiu)."""
    mine = entry in ON
    user = row["user_id"]
    key = (entry, row["id"], variant)
    clock = time.monotonic()
    shadow = clock - _seen.get(key, -math.inf) >= SHADOW_SECS
    twin_args = _copy(args) if shadow else None  # antes da resposta: se ela mexer no que recebeu, o paralelo não vê
    t0 = time.perf_counter()
    if mine:
        try:
            out = new(row, *args)
        except Exception:
            log.exception("o lutador único falhou na entrada %s (o bichinho #%s); o motor de hoje respondeu", entry, row["id"])
            petmetrics.note(user, "motor", f"falha:{entry}")
            mine, shadow = False, False
            out = old(row, *args)
    else:
        out = old(row, *args)
    took = (time.perf_counter() - t0) * 1000
    petmetrics.note(user, "motor", f"usa:{entry}:{'unico' if mine else 'antigo'}", 1, took)
    if not shadow:
        return out
    _seen[key] = clock
    try:
        t1 = time.perf_counter()
        with petmetrics.quiet():
            twin = (old if mine else new)(row, *twin_args)
        other = (time.perf_counter() - t1) * 1000
        bad = differ(twin, out) if mine else differ(out, twin)
    except Exception:
        log.exception("o paralelo do motor único falhou na entrada %s (o bichinho #%s)", entry, row["id"])
        petmetrics.note(user, "motor", f"erro:{entry}")
        return out
    petmetrics.note(user, "motor", f"confere:{entry}")
    petmetrics.note(user, "motor", f"ms:{entry}:{'unico' if mine else 'antigo'}", 1, took)
    petmetrics.note(user, "motor", f"ms:{entry}:{'antigo' if mine else 'unico'}", 1, other)
    if bad:
        petmetrics.note(user, "motor", f"difere:{entry}")
        for name in bad:
            petmetrics.note(user, "motor", f"campo:{entry}:{name}")
    return out
