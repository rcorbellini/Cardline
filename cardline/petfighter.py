"""O lutador: o motor do jogador, um só para a defesa, a arena e os chefões (o motor único, `docs/bichinho-motor-unico.md`).

O dono (09/12/2026): "a engine do player, ou seja [...] como o player ataca, com que frequência ele ataca, como funciona seu
crítico, como o poder funciona, como os talentos e elemento dele funciona". Aqui o kit (`petdefense.kit`: as forças com o
equipamento, os talentos, as escolhas únicas, os efeitos dos itens, a condição e o tempo do lugar) vira os números da luta:
o golpe, o poder e de quantos em quantos golpes ele sai, o ritmo, o alcance, os passos, o crítico, a lentidão em volta, a
defesa, a guarda e a vida. As curvas moram aqui uma vez.

**O que muda de um motor para outro mora no perfil** (`Profile`, um por contexto: a defesa, a arena e os chefões, em `profiles`). Cada campo
do perfil que difere entre os três é uma diferença a convergir (a seção 6 do documento): convergir é igualar o número no
perfil, medir, e depois apagar o campo. O perfil é o mapa da dívida: quanto menos campo, mais um motor só.

**A ficha de cada campo** (`as_defense`, `as_arena`, `as_brawler`): o que a defesa, a arena e os chefões leem do lutador, com
os nomes e os arredondamentos de hoje. Os campos de luta (`petdefense.simulate`, `petarena.brawl`, `petreunion.fight`)
continuam os seus, porque o lugar, a areia e o chefão são campos diferentes.

**A etapa 1 (10/12/2026):** o lutador nasceu ao lado dos três motores de antes e os reproduziu com diferença zero.

**A troca (10 a 14/12/2026).** As três entradas (`petdefense.fighter`, `petarena.fighter`, `petreunion.brawler`) passaram
por uma troca com o motor de antes ao lado, conferindo campo a campo no jogo de verdade: quatro dias sem nenhuma ficha
diferente, as lutas refeitas iguais, e no dia 14/12 os motores de antes saíram (o dono: "quanto mais tempo ficar motor
divergente, mais chance de colocarem código espalhado"). **A regra:** o número do bichinho na luta (o golpe, o poder, a
garra, o ritmo, o alcance, o crítico, a lentidão, a defesa, a guarda, a vida) se calcula aqui, uma vez; os campos de luta
(`petdefense.simulate`, `petarena.brawl`, `petreunion.fight`) só leem a ficha. O que ainda muda de um contexto para outro
é campo do perfil, com nome.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from . import pet, petarena, petdefense, petlean, petpower, petskills, pettalents, petsupport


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
    crit_rule: str  # "faixas": as faixas já na ficha; "bruto": a ficha leva o bruto e as faixas entram na luta (a arena: o humor
    # mexe no crítico no meio da luta, e as faixas vêm depois dele)
    soft: tuple[float, float, float]  # a potência dos talentos que multiplicam: o golpe, o ritmo e a vida; o poder; o alcance (1: inteiros)
    hp: tuple[float, float]  # a vida: a base e o que vale cada ponto de vida
    lives_k: float  # cada vida a mais da casa (talentos, escolhas, itens) vale tanto de vida
    cond_hp: bool  # a condição (doente, faminto, triste) pesa na vida
    mood: bool  # o humor da hora entra na ficha (na defesa); nos outros, ele entra no meio da luta
    asleep: bool  # dormindo ou longe, golpe, poder e vida ficam zero (a torre que não defende)
    slow: str  # "faixas": a defesa ÷ `slow_d` vezes os talentos, nas faixas (`petpower.slow`); "aura": `petarena.AURA0` vezes os talentos
    slow_d: float


def profiles() -> dict[str, Profile]:
    """Os perfis de hoje, com as constantes de cada motor, lidas a cada chamada (o lutador não fixa número nenhum por conta
    própria, e a régua que muda uma constante vê a mudança na hora; montar os três custa uns 14 µs).
    A arena é a base (é o motor mais novo, sem teto e com o item em logaritmo); a defesa e os chefões dizem o que trocam."""
    a = petarena
    arena = Profile(
        name="arena", caps=False, item="log", dmg=(a.DMG0, a.DMG_F), splash=(a.SPL0, a.SPL_I), spell_scale=a.POWER_SCALE,
        freq_k=a.FREQ_K, rate=(a.RATE0, a.RATE_V), reach=(a.REACH0, a.REACH_D), screen="arena", speed=(a.SPEED0, a.SPEED_V),
        crit=(a.CRIT0, a.CRIT_D), star=a.STAR_CRIT, crit_rule="bruto", soft=(a.SOFT, a.SOFT_POWER, a.REACH_SOFT),
        hp=(a.HP0, a.HP_VIDA), lives_k=a.LIFE_K, cond_hp=False, mood=False, asleep=False, slow="aura", slow_d=0.0)
    d = petdefense
    # a defesa luta como a arena (o pacote 2a, 14/12/2026: os talentos sem teto, o ritmo, o crítico e o alcance; o muro medido
    # igual, `bichinho_muro.py --variantes regra:luta`). Fica o que é dela, com nome: o item inteiro (a decisão A do dono, 14/12:
    # "a defesa é onde o farm aparece inteiro", e o golpe, o poder e a vida na escala dele), a tela, o humor na ficha, a torre
    # que dorme, a condição na vida e a lentidão em volta
    defesa = replace(
        arena, name="defesa", item="inteiro", dmg=(6.0, .25), splash=(4.0, .3), spell_scale=0.0, freq_k=1.0,
        screen="defesa", crit_rule="faixas", hp=(d.SURV_HP0, d.SURV_VIDA), lives_k=0.0, cond_hp=True, mood=True, asleep=True,
        slow="faixas", slow_d=2000.0)
    # os chefões: o lutador da arena, com as faixas do crítico já na ficha (a luta dos chefões não tem o humor no meio). Até
    # 15/12/2026 o crítico era o bruto até 75% e a guarda ia até 0,6 (o pacote 1 do motor único, o dono: "Ok", 14/12/2026)
    chefoes = replace(arena, name="chefoes", crit_rule="faixas")
    # o covil (o pacote 3 do motor único, 14/12/2026): a regra dos chefões com o item inteiro. O grau é um nível de defesa, e o
    # bichinho entra com a força da escala do muro (a decisão A do dono: o item inteiro é onde o farm aparece); quem cresce com
    # o grau é o chefão (`petreunion.lair_ref`), como o Mythic+. Até 14/12 ele entrava nivelado, com a força medida pelo
    # lutador da defesa multiplicando o dano (`petreunion.force`)
    covil = replace(chefoes, name="covil", item="inteiro")
    return {p.name: p for p in (defesa, arena, chefoes, covil)}


def leveled(state: dict, items) -> tuple[dict, list]:
    """O nivelado do chefão de evento: as forças somam `petdefense.EVENT_STATS` na mesma proporção, e os itens ficam no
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
    arcane = pettalents.lean(state) == "arcano"
    every, over = petpower.garra(arcane, m["every"], round(md("power")))
    ahead = max(0.0, -m["every"])  # os golpes que os talentos adiantam o poder (o `freq_k` de cada um deixa o poder mais fraco)
    model = petskills.garra_model()  # o modelo da garra da v2 (o I12): 1, o poder sai pela garra; 2, a variante do teto de um poder
    if petpower.V2.get("foco_teto"):  # a variante de teste do I5 (o Foco apagado no 400): só pesa o adiantamento que adianta
        ahead = min(ahead, (petpower.GARRA_ARCANO if arcane else petpower.GARRA) - 1)  # de verdade; o que passa do teto vira força inteira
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
                                  * m["rate"] ** stack * m["haste"] * (1 + md("rate")))
    # a garra no ritmo do centro (`petpower.GARRA_CENTRO`): o ritmo com a velocidade na média das forças; cada golpe enche o
    # centro ÷ o próprio, e a sobra de quem já solta um poder por golpe vira força do poder (`floor`)
    c = petpower.centered(s)
    center, _ = petpower.cadence(p.rate[0] * (1 + c["velocidade"] / p.rate[1]) * petpower.focus_k(c) * (1 - .1 * traits["dorminhoco"] * will)
                                 * m["rate"] ** stack * m["haste"] * (1 + md("rate")))
    gain, floor = petpower.garra_gain(pace, center, every)
    if model:  # no modelo da v2, o que passa de um poder por golpe enche a garra (não vira força): o Foco enche mais depressa
        gain, over, floor = gain * over, 1.0, 1.0
    on = awake or not p.asleep
    dmg = ((p.dmg[0] + p.dmg[1] * (s["forca"] + m["def_dmg"] * s["defesa"])) * item * heart * (1 + .15 * traits["valente"] * will)
           * (1 + md("dmg")) * m["dmg"] ** stack * m["dmg_id"] * push)
    # o poder: o que passa de um por golpe vira força (`over`); cada golpe adiantado pelos talentos o deixa mais fraco (`freq_k`)
    splash = ((p.splash[0] + p.splash[1] * (s["inteligencia"] + m["vel_spell"] * s["velocidade"])) * item * scale ** p.spell_scale * heart
              * m["splash"] ** stack_spell * m["splash_id"] * over * p.freq_k ** ahead * push * floor)
    crit = p.crit[0] + s["destreza"] / p.crit[1] + m["crit"] + md("crit") + (p.star if not petpower.basic(first)["fx"] else 0.0)
    crit = petpower.crit(crit, 100 * m["crit_band"]) if p.crit_rule == "faixas" else crit
    splash_k = 1.0
    if m["caster"]:  # o Lançador (o protótipo): mais estouros, cada um menor (a conta sobe pouco: a pressa vale `CASTER_K`)
        if model:  # no modelo da v2, o Lançador acelera a garra, não o golpe (o golpe segue o mais rápido)
            gain *= 1 + m["caster"]
        else:
            pace *= 1 + m["caster"]
        splash_k = (1 + m["caster"]) ** -petpower.V2.get("caster_k", .4)
    if model == 2 and gain > every:  # o modelo 2: um poder por golpe, e o que passa disso vira força do poder (a regra de hoje)
        splash_k *= gain / every
        gain = float(every)
    slow = petpower.slow(s["defesa"] / p.slow_d * m["slow"] + md("slow")) if p.slow == "faixas" else petarena.AURA0 * m["slow"]
    hp = (p.hp[0] + p.hp[1] * s["vida"]) * (k["power"] if p.item == "inteiro" else scale) * (k["cond"] if p.cond_hp else 1.0) * m["hp"] ** stack * m["hp_id"] * (1 + p.lives_k * m["lives"])
    return {"profile": p.name, "row": row, "state": state, "items": items, "kit": k, "mind": mind, "traits": traits, "will": will,
            "awake": awake, "element": first, "element2": second, "rating": rating, "item": item,
            "dmg": dmg if on else 0.0, "splash": splash * splash_k if on else 0.0, "every": every, "rate": pace, "gain": gain,
            "reach": petpower.reach((p.reach[0] + petpower.focus(s, "destreza") / p.reach[1]) * m["reach"] ** stack_reach * m["far"] * (1 + md("reach")),
                                    p.screen, m["reach_band"]),
            "speed": p.speed[0] + petpower.focus(s, "velocidade") / p.speed[1], "crit": crit, "miss": md("miss"), "slow": slow,
            "hp": hp if on else 0.0, "armor": s["defesa"] + m["vel_armor"] * s["velocidade"],
            "guard": m["guard"]}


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
            "mood": f["mind"]["label"],
            "retarget_tries": max(0, petdefense.RETARGET_TRIES.get(f["mind"].get("top"), 2) + petlean.defense(state)["retarget"]),
            "spice": k["spice"], "double": m["double"], "fx_k": m["fx"], "chain_add": m["chain"],
            "basic_chance": m["basic_chance"], "talents": k["talents"], "bonds": k["bonds"], "hp": round(f["hp"], 3),
            "defense_stat": s["defesa"], "defense": f["armor"], "guard": f["guard"], "hp_k": m["hp"], "tree_sig": k["tree_sig"],
            **{key: m[key] for key in _MODS}, **{key: m[key] for key in petpower.COMBAT_MODS}, **_skill(f)}


def _skill(f: dict) -> dict:
    """A habilidade da v2 na ficha (o P1, a regra do motor único: a mesma conta para os três campos, `petskills.sheet`). Com a chave
    desligada, a ficha da defesa e a dos chefões não ganham campo nenhum (o jogo de hoje, byte a byte)."""
    if not petskills.ON:
        return {}
    return {"skill": petskills.sheet(f["state"], pettalents.lean(f["state"]), f["every"])}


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
            "guard": f["guard"], "lean": pettalents.lean(f["state"]),
            "skill": petskills.sheet(f["state"], pettalents.lean(f["state"]), f["every"]) if petskills.ON else None,
            **{key: m[key] for key in _MODS}, **{key: m[key] for key in petpower.COMBAT_MODS}}


def as_brawler(f: dict) -> dict:
    """O bichinho na luta solta dos chefões (`petreunion.brawler`): o kit da arena, e a personalidade decide a distância (o
    valente cola, o sensível fica na ponta do alcance)."""
    row, k, traits = f["row"], f["kit"], f["traits"]
    m = k["m"]
    lean = petlean.boss(f["state"])  # o jeito contra os chefões (`petlean.BOSS`): a distância e o sair do combo
    return {"pet": row["id"], "user": row["user_id"], "name": row["name"], "element": f["element"], "element2": f["element2"],
            "hp_max": float(round(f["hp"])), "dmg": f["dmg"], "splash": f["splash"], "rate": f["rate"], "reach": f["reach"], "speed": f["speed"],
            "armor": f["armor"], "dex": k["stats"]["destreza"], "crit": f["crit"], "critdmg": m["critdmg"], "pierce": m["pierce"], "every": f["every"],
            "guard": f["guard"], "thorns": m["thorns"], "regen": m["regen"], "lifesteal": m["lifesteal"], "spell_heal": m.get("spell_heal", 0.0),
            "taunt": m["taunt"], "echo": m["echo"], "bleed": m["bleed"], "double": m["double"], "disrupt": m["disrupt"],
            "pref": max(.35, min(.95, .8 - .4 * traits.get("valente", 0.0) + .15 * traits.get("sensivel", 0.0) + lean["pref"])),
            "brave": traits.get("valente", 0.0), "escape_k": lean["escape"], "wounded": lean["wounded"],
            "gain": f["gain"], **{key: m[key] for key in petsupport.MODS}, **_skill(f)}


def defense(row, state: dict, items, now: float, owner: bool, place: str, ctx: str | None = None) -> dict:
    """A torre da defesa pelo lutador (o `petdefense.fighter` de hoje). Até 14/12/2026 o contexto "evento" nivelava a torre
    para o cerco dos chefões; o nivelado é só o do chefão de evento na luta solta (`brawler`)."""
    return as_defense(fighter(row, state, items, now, place, "defesa", ctx), owner, place, ctx)


def arena(row, state: dict, items, now: float, place: str | None = None, ctx: str | None = None) -> dict:
    """O bichinho na arena pelo lutador (o `petarena.fighter` de hoje). Sem `place`, a Arena (lida na hora: quem importa a
    arena primeiro chega aqui antes dela terminar de carregar)."""
    return as_arena(fighter(row, state, items, now, place or petarena.ARENA, "arena", ctx))


def brawler(row, state: dict, items, now: float, place: str, level: bool = True, profile: str = "chefoes") -> dict:
    """O bichinho na luta dos chefões pelo lutador (o `petreunion.brawler` de hoje): nivelado no evento, de verdade na Reunião
    e na Rainha, e de verdade na escala do muro no covil (`profile` "covil")."""
    state, items = leveled(state, items) if level else (state, list(items or ()))
    return as_brawler(fighter(row, state, items, now, place, profile, "pvm"))


# --- o motor de cada luta gravada -------------------------------------------------------------------------------------------

def stage() -> str:
    """O motor que calculou a luta (o `motor` de cada rodada, luta de chefão e ciclo da arena gravados): "unico" desde
    14/12/2026. Antes: "antigo" (os três motores de antes) e, de 14/12 até a saída deles, as entradas já trocadas."""
    return "unico"
