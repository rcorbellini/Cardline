"""O equipamento do bichinho: seis lugares no corpo, um item de cada tipo, cada um com três desenhos, um material por
raridade e um nível. O baú é da conta: os itens ficam quando o bichinho morre ou se aposenta, e o próximo usa.

- **Os seis lugares** (16/11/2026; antes era um item por vez): a cabeça, os olhos, o pescoço, o peito, as mãos e os pés,
  um item de cada tipo. As forças somam as de todos. O poder (o que multiplica o golpe na defesa) pesa os seis tipos
  igual (`WEIGHT`, desde 04/12/2026): o Poder cresce quando todos sobem juntos, e não só o melhor. Vestir um item troca só
  o do mesmo tipo.
- **O efeito único** (`EFFECTS`): o épico e o lendário trazem um, sorteado pela semente do item, que muda o jeito de ele
  defender (bate mais forte, mais rápido, o poder sai antes, mais vidas na casa). É o que faz o item raro ser diferente, e
  não só um número maior.

- **O tipo** (`KINDS`) dá a força principal e o lugar no corpo (petart): o elmo na cabeça (defesa), os óculos nos olhos
  (inteligência), o lenço no pescoço (destreza), o amuleto no peito (vida), as luvas nas mãos (força) e as botas nos pés
  (velocidade). Cada tipo tem três desenhos (o gorro, o elmo e a coroa).
- **A raridade** (`RARITIES`): comum, incomum, raro, épico e lendário. Ela escolhe o material (couro, bronze, prata,
  cristal, ouro…), multiplica o poder e dá os bônus a mais, em outras forças.
- **O nível** vem de onde o item foi achado (o tamanho da pipeline, o nível da defesa) e sobe na forja, com moedas. O
  bônus nas forças cresce devagar com o nível; o poder (o que pesa na defesa dos lugares) cresce como os monstrinhos de
  lá, então o item achado num nível alto vale lá.
- **O elemento** (metade dos itens tem um) é a pedra do item: no bichinho do mesmo elemento, o poder sobe.

O nome sai das partes: "Coroa de ouro da Sombra", "Luvas de couro". As moedas são as do bichinho (`state.coins`).
"""

from __future__ import annotations

import json
import math
import random
import sqlite3
from datetime import datetime

from . import petunique

STATS = ("vida", "forca", "inteligencia", "destreza", "velocidade", "defesa")
STAT_LABELS = {"vida": "vida", "forca": "força", "inteligencia": "inteligência", "destreza": "destreza",
               "velocidade": "velocidade", "defesa": "defesa"}
KINDS = {  # o tipo: o nome, o lugar no corpo, a força principal e os três desenhos (na ordem do petart)
    "elmo": {"label": "Elmo", "part": "Cabeça", "stat": "defesa", "shapes": ("Gorro", "Elmo", "Coroa")},
    "oculos": {"label": "Óculos", "part": "Olhos", "stat": "inteligencia", "shapes": ("Óculos", "Viseira", "Monóculo")},
    "lenco": {"label": "Lenço", "part": "Pescoço", "stat": "destreza", "shapes": ("Lenço", "Cachecol", "Capa")},
    "amuleto": {"label": "Amuleto", "part": "Peito", "stat": "vida", "shapes": ("Colar", "Amuleto", "Medalha")},
    "luvas": {"label": "Luvas", "part": "Mãos", "stat": "forca", "shapes": ("Luvas", "Braçadeiras", "Manoplas")},
    "botas": {"label": "Botas", "part": "Pés", "stat": "velocidade", "shapes": ("Botas", "Sandálias", "Grevas")},
}
LOADOUT_K = .08  # a regra do poder até 04/12/2026: o mais forte inteiro e cada um dos outros a poder ** LOADOUT_K (`power_before`)
# o poder dos vestidos desde 04/12/2026 (o dono: "quero que todos tenham peso igual, pra que todos tenham que subir o lvl de
# cada item e não apenas de um"): cada um dos seis tipos multiplica por poder ** WEIGHT. Os seis no mesmo nível dão o mesmo
# poder da regra de antes, então o muro, os graus e a arena seguem calibrados. Na troca, os itens de quem já jogava subiram
# ao nível de equilíbrio, que deixa o Poder de cada um como estava (`equalize`); um lugar vazio pesa como um item sem poder
WEIGHT = (1 + LOADOUT_K * (len(KINDS) - 1)) / len(KINDS)
GIFT = "troca:pesos"  # a origem do comum que a troca pôs nos lugares vazios: ele não soma nas forças (`pct`)
# o efeito único do épico e do lendário: o nome, o que faz e o que muda na defesa (o mesmo vocabulário dos talentos,
# `petpower.mods`). O épico tira de um grupo, o lendário de outro, mais forte
EFFECTS = {
    "furia": {"label": "Fúria", "rarity": "epico", "text": "O golpe sai 12% mais forte.", "mod": {"dmg": 1.12}},
    "passo": {"label": "Passo leve", "rarity": "epico", "text": "Bate 10% mais rápido.", "mod": {"rate": 1.1}},
    "mira": {"label": "Mira", "rarity": "epico", "text": "Oito pontos a mais de crítico.", "mod": {"crit": .08}},
    "eco": {"label": "Eco", "rarity": "epico", "text": "O poder sai um golpe antes.", "mod": {"every": -1}},
    "persiste": {"label": "Persistência", "rarity": "epico", "text": "O efeito do elemento dura 40% mais.", "mod": {"fx": 1.4}},
    "braco": {"label": "Braço longo", "rarity": "epico", "text": "Alcança 15% mais longe.", "mod": {"reach": 1.15}},
    "dragao": {"label": "Coração de dragão", "rarity": "lendario", "text": "O golpe e o poder saem 25% mais fortes.",
               "mod": {"dmg": 1.25, "splash": 1.25}},
    "tormenta": {"label": "Olho da tormenta", "rarity": "lendario", "text": "Bate 20% mais rápido e o poder sai um golpe antes.",
                 "mod": {"rate": 1.2, "every": -1}},
    "muralha": {"label": "Muralha viva", "rarity": "lendario", "text": "Quatro vidas a mais no Primeiro Ovo, e a lentidão em volta dele dobra (na defesa, só no movimento; na arena, no movimento e no ataque).",
                "mod": {"lives": 4, "slow": 2.0}},
    "gemeo": {"label": "Golpe gêmeo", "rarity": "lendario", "text": "Um golpe em cada quatro sai dobrado, e dez pontos a mais de crítico.",
              "mod": {"double": .25, "crit": .1}},
    # os de 16/11/2026, um de cada arquétipo (o tanque, o golpe, o arcano): só os itens achados daí em diante (o efeito fica gravado)
    "espinho": {"label": "Espinhos", "rarity": "epico", "build": "tanque", "text": "Devolve 10% do dano que leva a quem bateu.", "mod": {"thorns": .1}},
    "geada": {"label": "Geada", "rarity": "epico", "build": "tanque", "text": "Quem bate nele anda 15% mais devagar e bate mais devagar, por um tempo.", "mod": {"chill": .15}},
    "couro": {"label": "Couro grosso", "rarity": "epico", "build": "tanque", "text": "Segura 6% do dano e dá 5% mais vida.", "mod": {"guard": .06, "hp": 1.05}},
    "corte": {"label": "Corte fundo", "rarity": "epico", "build": "golpe", "text": "O golpe comum sangra 15% dele em três segundos.", "mod": {"bleed": .15}},
    "afiado": {"label": "Fio afiado", "rarity": "epico", "build": "golpe", "text": "O crítico bate 30% a mais.", "mod": {"critdmg": .3}},
    "foco_arcano": {"label": "Foco arcano", "rarity": "epico", "build": "arcano", "text": "O poder sai 15% mais forte; o golpe, 10% mais fraco.",
                    "mod": {"splash": 1.15, "dmg": .9}},
    "ressoar": {"label": "Ressonância", "rarity": "epico", "build": "arcano", "text": "Um poder em cada oito se repete, com metade da força.", "mod": {"echo": .12}},
    "egide": {"label": "Égide", "rarity": "lendario", "build": "tanque", "text": "Segura 12% do dano e devolve 15% a quem bateu.", "mod": {"guard": .12, "thorns": .15}},
    "lamina": {"label": "Lâmina viva", "rarity": "lendario", "build": "golpe", "text": "O golpe comum sai 30% mais forte, sangra e quebra a concentração; o poder, 20% mais fraco.",
               "mod": {"dmg": 1.3, "splash": .8, "bleed": .2, "disrupt": .2}},
    "arcano_antigo": {"label": "Arcano antigo", "rarity": "lendario", "build": "arcano", "text": "O poder sai 40% mais forte e se repete um em cada cinco; o golpe, 15% mais fraco.",
                      "mod": {"splash": 1.4, "echo": .2, "dmg": .85}},
}
for _k in ("furia", "mira", "gemeo"):
    EFFECTS[_k]["build"] = "golpe"
for _k in ("eco", "persiste"):
    EFFECTS[_k]["build"] = "arcano"
EFFECTS["muralha"]["build"] = "tanque"
# os itens achados antes de 16/11/2026 tiram o efeito da semente nestas listas (como era): o efeito deles não muda
# as relíquias (16/11/2026): o sétimo lugar no corpo, só dos chefões (petlair). Cada chefão tem a dele, com o efeito da mecânica
# dele; sobe de estrela (1 a 5, `refine`) com os fragmentos do mesmo chefão. Não se vende, não se forja, não soma força
RELIC = "reliquia"
STARS_MAX, STAR_K = 5, .25
# os fragmentos da próxima estrela: tantos vezes as estrelas que ela já tem (300, 600, 900, 1.200: 3.000 de 1 a 5). Era 50 (500 ao
# todo): na primeira semana do covil a conta mais ativa pôs nove relíquias na 5ª estrela e guardou 1.245 fragmentos sem uso
# (o dono, 23/11/2026: "aumentar consideravelmente"). As estrelas de quem já tinha ficaram
STAR_FRAG = 300
RELICS = {
    "reigosma": {"label": "Geleia da Gosmatriz", "build": "tanque", "text": "15% mais vida, e as feridas fecham sozinhas.", "mod": {"hp": 1.15, "regen": .004}},
    "dragao": {"label": "Coração do Dragão", "build": "golpe", "text": "O golpe sangra 15% e o efeito do elemento dura 20% mais.", "mod": {"bleed": .15, "fx": 1.2}},
    "kraken": {"label": "Tentáculo do Kraken", "build": "tanque", "text": "Quem bate anda 20% mais devagar e bate mais devagar, e a lentidão em volta cresce 30% (na defesa, só no movimento; na arena, no movimento e no ataque).", "mod": {"chill": .2, "slow": 1.3}},
    "ent": {"label": "Raiz do Ent Ancião", "build": "tanque", "text": "As feridas fecham depressa, e ele segura 5% do dano.", "mod": {"regen": .006, "guard": .05}},
    "avetrovao": {"label": "Pena da Ave-trovão", "build": "golpe", "text": "Bate 12% mais rápido e o poder sai um golpe antes.", "mod": {"rate": 1.12, "every": -1}},
    "sombra": {"label": "Véu da Sombra Faminta", "build": "golpe", "text": "Seis pontos a mais de crítico, e o crítico bate 25% mais.", "mod": {"crit": .06, "critdmg": .25}},
    "saporei": {"label": "Língua do Sapo-rei", "build": "golpe", "text": "O golpe quebra a concentração (tira garra) uma vez em cinco e alcança 10% mais.",
                "mod": {"disrupt": .2, "reach": 1.1}},
    "mamute": {"label": "Presa do Mamute", "build": "tanque", "text": "20% mais vida, e segura 6% do dano.", "mod": {"hp": 1.2, "guard": .06}},
    "escorpiao": {"label": "Ferrão do Escorpião-rei", "build": "golpe", "text": "O golpe sangra 20% e o crítico bate 20% mais.", "mod": {"bleed": .2, "critdmg": .2}},
    "grifo": {"label": "Pluma do Grifo", "build": "arcano", "text": "O poder estoura 25% mais longe e 10% mais forte.", "mod": {"radius": 1.25, "splash": 1.1}},
    "devoradorrei": {"label": "Boca do Devorador", "build": "arcano", "text": "Cura 8% do dano que faz.", "mod": {"lifesteal": .08}},
    "golem": {"label": "Núcleo do Golem", "build": "tanque", "text": "Segura 10% do dano e devolve 12% a quem bateu.", "mod": {"guard": .1, "thorns": .12}},
    # as relíquias lendárias (23/11/2026, ideia do dono): as três partes da Rainha das Doze (`petreunion.offer`, a oferenda na Reunião), uma por
    # estilo, que só caem dela. Juntam os efeitos de duas relíquias do mesmo estilo (na 5ª estrela, um pouco acima das duas
    # de chefão); sobem de estrela com os fragmentos dela (`frag`), não com os de um chefão
    "escama": {"label": "Escama da Rainha das Doze", "build": "tanque", "frag": "rainha", "legend": True,
                "text": "25% mais vida, segura 8% do dano e devolve 10% a quem bateu.", "mod": {"hp": 1.25, "guard": .08, "thorns": .1}},
    "garra": {"label": "Garra da Rainha das Doze", "build": "golpe", "frag": "rainha", "legend": True,
               "text": "Oito pontos a mais de crítico, o crítico bate 30% mais e o golpe sangra 15%.", "mod": {"crit": .08, "critdmg": .3, "bleed": .15}},
    "olho": {"label": "Olho da Rainha das Doze", "build": "arcano", "frag": "rainha", "legend": True,
              "text": "O poder estoura 30% mais longe e 15% mais forte, e cura 5% do dano feito.", "mod": {"radius": 1.3, "splash": 1.15, "lifesteal": .05}},
}
LEGEND_RELICS = tuple(k for k, r in RELICS.items() if r.get("legend"))


def relic_frag(effect: str) -> str:
    """Os fragmentos que sobem a relíquia: os do chefão dela, ou os da Rainha das Doze nas lendárias."""
    return f"frag:{RELICS.get(effect, {}).get('frag', effect)}"
RELIC_COLORS = ["#3a1a52", "#9a58d6", "#f2c14e", "#fff1a6"]
# os conjuntos (16/11/2026): o item que cai na defesa ou no covil de um lugar é do conjunto dele; 2, 4 e 6 peças vestidas do
# mesmo lugar dão os bônus (somados), no estilo do lugar (o arquétipo em `build`). Vale para os itens de antes também
SETS = {
    "praca": {"label": "da Praça", "build": "golpe", "bonus": {2: {"dmg": 1.05, "splash": 1.05}, 4: {"rate": 1.08}, 6: {"hp": 1.1, "crit": .05}}},
    "vulcao": {"label": "do Vulcão", "build": "golpe", "bonus": {2: {"bleed": .1}, 4: {"dmg": 1.12}, 6: {"critdmg": .4}}},
    "praia": {"label": "da Praia", "build": "tanque", "bonus": {2: {"chill": .08}, 4: {"slow": 1.3}, 6: {"guard": .08, "hp": 1.1}}},
    "bosque": {"label": "do Bosque", "build": "tanque", "bonus": {2: {"regen": .001}, 4: {"hp": 1.08}, 6: {"thorns": .08, "regen": .002}}},
    "pico": {"label": "do Pico", "build": "golpe", "bonus": {2: {"rate": 1.06}, 4: {"crit": .05}, 6: {"double": .08}}},
    "gruta": {"label": "da Gruta", "build": "arcano", "bonus": {2: {"fx": 1.2}, 4: {"splash": 1.18}, 6: {"echo": .15, "splash": 1.1}}},
    "pedreira": {"label": "da Pedreira", "build": "tanque", "bonus": {2: {"guard": .04}, 4: {"thorns": .08}, 6: {"guard": .08, "hp": 1.12}}},
    "forte": {"label": "do Forte", "build": "tanque", "bonus": {2: {"lives": 2}, 4: {"guard": .05}, 6: {"taunt": 1, "hp": 1.1}}},
    "pantano": {"label": "do Pântano", "build": "arcano", "bonus": {2: {"radius": 1.15}, 4: {"slow": 1.3}, 6: {"splash": 1.18, "fx": 1.2}}},
    "geleira": {"label": "da Geleira", "build": "tanque", "bonus": {2: {"chill": .1}, 4: {"hp": 1.1}, 6: {"guard": .1}}},
    "dunas": {"label": "das Dunas", "build": "golpe", "bonus": {2: {"bleed": .12}, 4: {"critdmg": .3}, 6: {"dmg": 1.2, "crit": .05}}},
    "cidadela": {"label": "da Cidadela", "build": "arcano", "bonus": {2: {"splash": 1.1}, 4: {"fx": 1.15}, 6: {"echo": .18, "splash": 1.1}}},
    "abismo": {"label": "do Abismo", "build": "arcano", "bonus": {2: {"lifesteal": .03}, 4: {"splash": 1.15}, 6: {"lifesteal": .05, "echo": .12}}},
}
SET_BOSS = {"reigosma": "praca", "dragao": "vulcao", "kraken": "praia", "ent": "bosque", "avetrovao": "pico", "sombra": "gruta",
            "saporei": "pantano", "mamute": "geleira", "escorpiao": "dunas", "grifo": "cidadela", "devoradorrei": "abismo", "golem": "pedreira"}
# A semente da peça sorteia o conjunto. Esta lista é fixa para que ampliar SETS preserve as peças já vendidas.
SMITH_SETS = ("praca", "vulcao", "praia", "bosque", "pico", "gruta", "pedreira", "forte", "pantano", "geleira", "dunas", "cidadela", "abismo")


def set_of(item) -> str | None:
    """O conjunto pelo lugar de origem, pela escolha da encomenda ou pela semente da peça do ferreiro."""
    if item["kind"] == RELIC:  # a relíquia conta como uma peça do conjunto do lugar do chefão dela (sugestão #9, 23/11/2026)
        return SET_BOSS.get(_col(item, "effect"))
    src = _col(item, "source")
    if src is _MISSING or not src:
        return None
    if src in ("ferreiro", "ferreiro:aposta", "ferreiro:encomenda"):  # a encomenda antiga ainda não guardava a escolha
        return SMITH_SETS[item["seed"] % len(SMITH_SETS)]
    head, _, rest = src.partition(":")
    if head == "noite":  # o item da Noite da Arena não é de lugar nenhum: a semente sorteia o conjunto, como no ferreiro (20/12/2026, o dono)
        return SMITH_SETS[item["seed"] % len(SMITH_SETS)]
    if head == "ferreiro" and rest.startswith("encomenda:"):
        place = rest.partition(":")[2]
        return place if place in SETS else None
    key = rest.partition(":")[0]
    place = key if head == "defesa" else SET_BOSS.get(key) if head == "covil" else None
    return place if place in SETS else None


def sets_worn(item) -> dict[str, int]:
    """Quantas peças de cada conjunto ele veste."""
    out: dict[str, int] = {}
    for i in _many(item) + relics(item):
        k = set_of(i)
        if k:
            out[k] = out.get(k, 0) + 1
    return out


MOD_TEXT = {"dmg": "dano do golpe", "splash": "dano do poder", "rate": "golpes mais rápidos", "hp": "vida", "crit": "chance de crítico",
            "bleed": "do golpe em sangria", "critdmg": "dano do crítico", "chill": "de lentidão em quem bate (no movimento e no ataque)", "slow": "de lentidão em volta", "guard": "do golpe segurado",
            "regen": "da vida de volta por segundo", "thorns": "do golpe devolvido", "double": "chance de golpe duplo", "fx": "força dos elementos",
            "echo": "chance de o poder ecoar", "radius": "área do poder", "lifesteal": "do dano em vida", "reach": "alcance",
            "disrupt": "de chance de quebrar a concentração de quem leva o golpe",
            # as regras dos lendários (02/12/2026) e as da árvore que eles reaproveitam
            "pierce": "da defesa, da guarda e dos espinhos atravessados pelo crítico", "spell_crit": "da chance de crítico também no poder",
            "reflect": "do poder devolvido a quem soltou", "def_dmg": "da defesa contando como força no golpe",
            "vel_armor": "da velocidade contando como defesa", "vel_spell": "da velocidade contando como inteligência no poder",
            "spell_heal": "do dano do poder em cura", "riposte": "da pancada guardada para o revide",
            "far_spell": "a mais no poder na ponta do alcance (a menos colado)"}


# a lentidão em volta tira coisas diferentes em cada lugar: na defesa e contra os chefões (o motor da defesa), só o
# movimento dos monstrinhos; na arena, o movimento e o ataque. A marcada (quem bate, `chill`) tira os dois em todo lugar
SLOW_WHERE = {None: '(na defesa, só no movimento; na arena, no movimento e no ataque)', "pve": "(no movimento)", "pvm": "(no movimento)", "pvp": "(no movimento e no ataque)"}


def mod_text(mod: dict, ctx: str | None = None) -> str:
    """Um bônus em palavras ("+5% dano do golpe, +8% do golpe segurado"). Com `ctx` (`pve`, `pvm`, `pvp`), a lentidão diz
    só o que tira naquele lugar."""
    out = []
    for k, v in mod.items():
        if k == "lives":
            out.append(f"+{v} vidas do cristal")
        elif k == "every":
            out.append(f"o poder vem {-v} golpe{'s' if v < -1 else ''} antes" if v < 0 else f"o poder vem {v} golpe depois")
        elif k == "taunt":
            out.append("puxa os monstrinhos para si")
        elif k == "chain":
            out.append(f"o raio salta em mais {v}")
        elif k == "regen":
            out.append(f"+{v * 100:.1f}% {MOD_TEXT[k]}".replace(".", ","))
        else:
            pct = (v - 1) * 100 if k in ("dmg", "splash", "rate", "hp", "slow", "fx", "radius", "reach") else v * 100
            out.append(f"+{pct:.0f}% {MOD_TEXT.get(k, k)}" + (f" {SLOW_WHERE.get(ctx, SLOW_WHERE[None])}" if k == "slow" else ""))
    return ", ".join(out)


def sets_view(item) -> list[dict]:
    """Os conjuntos vestidos para a página: quantas peças, e cada bônus (2, 4 e 6 peças), aceso ou não."""
    return [{"key": k, "label": f"Conjunto {SETS[k]['label']}", "build": SETS[k]["build"], "n": n,
             "bonus": [{"need": need, "text": mod_text(b), "on": n >= need} for need, b in SETS[k]["bonus"].items()]}
            for k, n in sorted(sets_worn(item).items(), key=lambda kv: -kv[1])]


def set_mods(item) -> list[dict]:
    """Os bônus dos conjuntos vestidos (os de 2, 4 e 6 peças, somados)."""
    return [b for k, n in sets_worn(item).items() for need, b in SETS[k]["bonus"].items() if n >= need]
LEGACY = {"epico": ("furia", "passo", "mira", "eco", "persiste", "braco"), "lendario": ("dragao", "tormenta", "muralha", "gemeo")}
RARITIES = {  # o peso no sorteio (em dez mil), o quanto multiplica o bônus e o poder, e quantos bônus a mais. O ritmo de
    # 16/11/2026: o épico de 4,2% para 1,5% e o lendário de 0,8% para 0,15% (o chefão tira o comum e dobra o resto), com
    # a garantia de um épico a cada `PITY` itens de chefão sem nenhum
    "comum": {"label": "Comum", "weight": 6000, "power": 1.0, "extras": 0},
    "incomum": {"label": "Incomum", "weight": 2800, "power": 1.25, "extras": 1},
    "raro": {"label": "Raro", "weight": 1035, "power": 1.6, "extras": 1},
    "epico": {"label": "Épico", "weight": 150, "power": 2.1, "extras": 2},
    "lendario": {"label": "Lendário", "weight": 15, "power": 2.8, "extras": 3},
}
PITY = 40
ORDER = tuple(RARITIES)
MATERIALS = {  # o material de cada raridade: o nome e as três cores (a escura, a cor e a clara)
    "comum": (("de couro", "#4a2c18", "#8e5a34", "#c98f5c"), ("de pano", "#33344a", "#646a8a", "#a3a9c9"),
              ("de madeira", "#3a2610", "#7a5228", "#b9864e")),
    "incomum": (("de bronze", "#4e2c0c", "#b06a26", "#eaa461"), ("de cobre", "#4a200e", "#bd5a36", "#f39a72")),
    "raro": (("de prata", "#444c5a", "#a7b3c3", "#eef4fb"), ("de aço", "#262d36", "#6c7a8c", "#b9c6d6")),
    "epico": (("de cristal", "#22336a", "#6a8ae8", "#c6d6ff"), ("de ametista", "#34164e", "#9a58d6", "#dcb6ff")),
    "lendario": (("de ouro", "#6a4600", "#e3a812", "#fff1a6"), ("de âmbar", "#7a2e00", "#ff8c1a", "#ffe08a")),
}
GEMS = {"brasa": "#ff5a3a", "mare": "#3ab4ff", "folha": "#5adc5a", "raio": "#ffe23a", "sombra": "#c45aff", "rocha": "#5ae2d2"}
GEM_NONE = "#f2f2ff"
OF_ELEMENT = {"brasa": "da Brasa", "mare": "da Maré", "folha": "da Folha", "raio": "do Raio", "sombra": "da Sombra",
              "rocha": "da Rocha"}
GROWTH = 1.06  # o quanto o poder cresce por nível (era 1,07; o monstrinho cresce 1,075: o item sozinho não acompanha mais)
# a forja (16/11/2026, o dono: "desmanchar itens e forjar melhoria com chance de perder o item conforme vai melhorando"):
# o refino vai do +1 ao +15, separado do nível (o de onde o item caiu). Cada + soma nos bônus das forças (o poder vem só do nível); até o
# +5 nunca falha; do +6 ao +9 a falha volta um; do +10 em diante a falha pode partir o item (metade das vezes), a não ser
# com a pedra de proteção (só dos chefões). O desmanche dá o pó que a forja pede, mais na raridade alta
# o teto do refino subiu do +15 para o +50 (05/12/2026, o dono: "tira a trava do +15 e deixa por hora até o +50"). Do +16
# em diante a chance fica na do +15 (10%), e a regra é a mesma de antes: cada + soma no poder e nas forças (o dono: "mudar
# a regra no meio do caminho não é legal")
REFINE_MAX, REFINE_SAFE, REFINE_BREAK = 50, 5, 10
# cada + soma 5% nos bônus das forças. Até 05/12/2026 cada + também multiplicava o poder por 1,08 (o +15, ×3,17, como 20
# níveis do item); o dono tirou, sem compensar quem já tinha refinado: "vamos remover o ganho de poder no refino, não precisa
# compensar". O poder vem do nível (o elevar), as forças vêm do refino
REFINE_STAT = .05
REFINE_CHANCE = {6: .9, 7: .8, 8: .7, 9: .6, 10: .5, 11: .4, 12: .3, 13: .2, 14: .15, 15: .1}  # a chance de dar certo (até o +5, sempre)
REFINE_CHANCE.update({n: REFINE_CHANCE[15] for n in range(16, REFINE_MAX + 1)})  # do +16 ao +50, a do +15
# a garantia da forja (22/12/2026, a sugestão #74 e o dono, depois de 26 falhas seguidas no +14: 390 pedras contra 85 de
# média; "desde que a expectativa de gasto de pedra fique de acordo com a atual"). Do +10 em diante o item se lembra das
# falhas em cada +: a chance começa em 80% da de `REFINE_CHANCE`, espera algumas falhas e sobe um passo por falha, até a
# certeza. (inicial, espera, passo), calibrados para a média de falhas de antes, (1 - p) / p, a menos de 1% (o teste
# confere). O contador é por item e por + de destino, fica quando o item volta e zera no acerto: assim a média também se
# mantém em quem sobe sem "Não voltar". A troca de pedra do lendário segue no `REFINE_CHANCE`
REFINE_LUCK = {10: (.4, 1, .5), 11: (.32, 1, .15), 12: (.24, 2, .1), 13: (.16, 5, .09), 14: (.12, 7, .05), 15: (.08, 13, .04)}
REFINE_LUCK.update({n: REFINE_LUCK[15] for n in range(16, REFINE_MAX + 1)})
BREAK = .5  # do +10 em diante, a falha parte o item tanto das vezes (sem a pedra)
# a pedra contra a volta (05/12/2026, o dono: "proteger com pedra a regressiva no refinamento é outro checkbox"): na falha,
# pedras de proteção seguram o + de agora; só se gastam se falhar. Estreou do +6 em diante por 5 pedras, e no mesmo dia o
# dono a achou barata: ela libera depois do +15 (`REGRESS_FROM`) e custa o + de destino em pedras (o +16, 16; o +50, 50).
# Com 10% de chance, cada + do +16 em diante leva ~10 tentativas: do +15 ao +50, ~10 mil pedras e ~170 mil de pó no
# lendário (scripts/bichinho_refino.py)
# desceu para o +10 (20/12/2026, o dono: a forja +12 a 30% "tem variância brutal", os Óculos levaram 80 tentativas sem
# passar, porque "a falha com pedra volta 1 nível e o reclimb custa mais que o push"; ele pediu "mais um checkbox pra pedra
# segurar também o nível"). Abre onde abre a pedra da quebra, e o preço segue a regra: o + de destino (o +10, 10; o +15,
# 15). Do +11 ao +12, a média cai de 27 tentativas para 3 e o p90 de 77 para 7, e as pedras sobem de 9 para 30 (a da
# quebra mais as da volta); do +9 ao +15, de ~5.600 tentativas (um muro) para ~30, por ~340 pedras
REGRESS_FROM = 10
PO = {"comum": 1, "incomum": 3, "raro": 8, "epico": 20, "lendario": 50}  # o pó que o desmanche dá, pela raridade
# o desmanche do item refinado devolve só esta parte do pó que o refino gastou (19/11/2026). Antes dava o PO vezes (1 + o
# refino), mais que o refino custava: o lendário ia ao +1 por 15 de pó e desmontava com 50 a mais, e refinar para
# desmontar rendia pó (o dono: "refinar um item faz valer mais a pena que vender sem refinar")
REFINE_REFUND = .5
PO_COST = {"comum": 1, "incomum": 2, "raro": 4, "epico": 8, "lendario": 15}  # o pó que cada + pede (vezes o + de destino)
MATS = {"po": "pó de forja", "pedra": "pedra de proteção", "nectar": "néctar dourado", "cristal": "cristal de memória",
        "berrante": "Berrante de laço", "berrante_reforco": "Berrante de reforço", "berrante_comando": "Berrante de comando", "berrante_rancho": "Berrante do rancho", "elixir": "Elixir do avesso", "molde": "Elixir do molde", "esquecimento": "Elixir do esquecimento",
        "trombeta": "Trombeta do Desafiante"}  # o que a conta guarda (o néctar e o cristal desde 17/11/2026)
MATCH = 1.15  # o item do mesmo elemento do bichinho
CHEST = 60  # quantos itens cabem no baú (o ateliê vende o maior: `chest`, `petshop.CHESTS`)
LEVEL_MAX = 9999
# o teto (17/11/2026, a ideia do dono): o item nasce no máximo em CAP_K × o nível do bichinho, venha de onde vier. Com os
# seis lugares, o item do nível N levava o time além de N, e o muro fugia; com o teto, o muro anda com o bichinho
# (docs/balanceamento-bichinho.md)
# o quanto: era 5 (17/11). Em 19/11/2026 o dono pediu o teto "próximo à dimensão que hoje já está", senão o item novo
# não serve para ninguém: os bichinhos vestem itens de 8 a 11,6 vezes o nível deles (o maior item ÷ o nível), e o 12 deixa
# todos com espaço para achar melhor. O ferreiro vende perto do teto, e a moeda (que sobra) paga
CAP_K = 12
# o começo do teto. Ia estrear com a temporada 1 (23/11/2026), que saiu: o dono ligou o teto em 19/11/2026, "o teto de
# nível do bichinho já existe, é o quanto ele conseguir subir durante a vida útil dele". O item achado antes fica como está
CAP_FROM = datetime.fromisoformat("2026-11-19T00:00:00-03:00").timestamp()  # no horário de Brasília (o do servidor), não no da máquina
# elevar (17/11/2026): o item sobe para o nível de um comum, incomum ou raro mais alto do baú, que vira o combustível e
# some. O refino, o efeito, o conjunto e a pedra ficam: o épico refinado não fica para trás quando cai um item mais alto
FUEL = ("comum", "incomum", "raro")
# o pó do elevar: o PO_COST da raridade a cada ELEVATE_STEP níveis ganhos. Até 19/11/2026 era o PO_COST vezes (1 + o ganho
# ÷ 100), quase o mesmo para subir 50 ou 1.400 níveis: as seis peças épicas iam do 90 ao teto do nível 129 por 720 de pó,
# um quinto da semana do covil, e o pó sobrava (o dono: "após farmar algumas horas eu consigo atualizar todos os meus
# itens pro lvl mais alto e ainda sobra pó"). Com 20, alcançar o teto custa ~0,9 semana do covil e acompanhar o teto
# (+55 por dia) pede 144 de pó por dia nas seis épicas, perto de 30% do covil; o resto vai para o refino
# (scripts/bichinho_po.py)
ELEVATE_STEP = 20
# o pó do elevar também cresce com o nível de chegada (19/11/2026, o dono: o aumento do pó "não refletiu", e o salto curto de
# 100 a 160 níveis seguia custando 30 a 40 de pó, 2% do que quem joga guarda). O salto vira vezes (1 + destino ÷ 400).
# Até a noite de 19/11 o peso parava em 2,5 (do nível 600 em diante), e o dono achou barato de novo: o épico subia do
# 1.490 ao 1.560 (o poder vezes 59) por 80 de pó, 4% do que ele guardava. Sem o teto, o peso segue o nível: no 1.560 é
# 4,9, e acompanhar o teto com as seis peças passa do que o covil dá, então se escolhe quais elevar (scripts/bichinho_po.py)
ELEVATE_SCALE = 400
# as moedas do elevar (19/11/2026): o que o ferreiro cobraria a mais pelo item no nível de chegada (`price`). Antes eram
# 40 + 2 por nível, 420 moedas para o salto de 70 níveis do épico, meio por cento das 87 mil que o dono guardava
# o desconto do elevar pela raridade (19/11/2026, o dono: o custo novo "tá bom pra itens de raridade máxima", e dá para
# "diminuir de leve pro roxo, bastante pros azul e as verdes/brancas"). Vale no pó e nas moedas; o refino não muda
ELEVATE_RARITY = {"comum": .5, "incomum": .5, "raro": .5, "epico": .75, "lendario": 1.0}


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def roll_rarity(rng: random.Random, luck: int = 0) -> str:
    """A raridade do item achado. `luck` 1 (a carta rara, o chefão) tira o comum e dobra as chances do resto."""
    keys = list(ORDER[luck:]) if luck else list(ORDER)
    weights = [RARITIES[k]["weight"] * (2 if luck and k != keys[0] else 1) for k in keys]
    return rng.choices(keys, weights)[0]


def cap(pet_level: int, now: float) -> int | None:
    """O nível mais alto em que o item nasce para um bichinho desse nível (None antes da régua nova)."""
    return CAP_K * max(1, int(pet_level)) if now >= CAP_FROM else None


# a chance de o item da defesa ou do covil de um lugar com elemento ser do tipo dele (`favored`). Era 0,5 (58% do tipo
# puxado); desde 18/11/2026 é 0,75 (79%, e 4% de cada outro), com o combustível do elevar do mesmo tipo (`fuel`): cada
# lugar é a fonte de uma peça, e rodar pelos lugares vale (scripts/bichinho_drops.py)
FAVOR = .75


def favored(element: str | None) -> str | None:
    """O tipo de item que um lugar puxa (17/11/2026, o farm com alvo): o da força do elemento dele (o Vulcão, da Brasa,
    puxa as luvas, da força; a Praia, da Maré, os óculos, da inteligência). Sem elemento, nenhum."""
    from . import pet
    stat = pet.ELEMENTS.get(element or "", {}).get("pull")
    return next((k for k, v in KINDS.items() if v["stat"] == stat), None)


def pulled_by(kind: str) -> list[str]:
    """Os lugares da defesa que puxam o tipo (os nomes, na ordem do mapa): onde buscar o combustível dele."""
    from . import pet
    return [p["label"] for k, p in pet.PLACES.items() if k in SETS and favored(p.get("element")) == kind]


def make(rng: random.Random, level: int, luck: int = 0, element: str | None = None, top: int | None = None, favor: str | None = None) -> dict:
    """Um item novo (ainda fora do baú): o tipo (com `favor`, metade das vezes o desse tipo), o desenho, a raridade, o
    nível (até `top`, o teto do bichinho), a pedra e a semente dos detalhes."""
    level = min(level, top) if top else level
    kind = rng.choice(list(KINDS))
    if favor in KINDS and rng.random() < FAVOR:
        kind = favor
    out = {"kind": kind, "shape": rng.randrange(3), "rarity": roll_rarity(rng, luck), "level": max(1, min(LEVEL_MAX, int(level))),
           "element": element if element is not None else rng.choice([None, *GEMS]) if rng.random() < .5 else None,
           "seed": rng.randrange(2 ** 31)}
    return uniquify(out)


def uniquify(item: dict) -> dict:
    """O lendário (a raridade mais alta) vira um único do tipo dele (o do elemento da pedra sai mais), com o desenho dele."""
    if item["rarity"] == "lendario" and not unique_of(item):
        key = petunique.pick(item["kind"], item["seed"], item.get("element"))
        if key:
            item.update(effect=key, shape=petunique.UNIQUES[key]["shape"], element=petunique.UNIQUES[key]["element"])
    return item


def material(item) -> tuple[str, str, str, str]:
    options = MATERIALS[item["rarity"]]
    return options[item["seed"] % len(options)]


_MISSING = object()


def _col(item, key):
    """Um campo do item que pode não existir (o item novo, ainda fora do baú, é um dicionário sem ele)."""
    try:
        return item[key]
    except (KeyError, IndexError):
        return _MISSING


def unique_of(item) -> str | None:
    """O único que o item é (17/11/2026: o épico e o lendário que caem desde então), ou None."""
    key = effect(item) if item["kind"] != RELIC else None
    return key if key in petunique.UNIQUES else None


def effect(item) -> str | None:
    """O efeito único do item (só o épico e o lendário têm). O do baú vem gravado; o de antes de 16/11/2026 (gravado
    vazio) sai da semente na lista de então; o item novo, ainda fora do baú, sai da semente na lista de agora."""
    stored = _col(item, "effect")
    if stored is not _MISSING and stored:
        return stored if stored in EFFECTS or stored in petunique.UNIQUES else None
    pool = LEGACY.get(item["rarity"], ()) if stored is None else [k for k, e in EFFECTS.items() if e["rarity"] == item["rarity"]]
    return pool[item["seed"] % len(pool)] if pool else None


def _many(item) -> list:
    """Um item ou a lista dos vestidos, sempre como lista."""
    if not item:
        return []
    items = list(item) if isinstance(item, (list, tuple)) else [item]
    return [i for i in items if i["kind"] != RELIC]  # a relíquia não é equipamento: não soma força nem poder, só o efeito dela


def relics(item) -> list:
    """As relíquias vestidas (uma no máximo: o sétimo lugar)."""
    if not item:
        return []
    items = list(item) if isinstance(item, (list, tuple)) else [item]
    return [i for i in items if i["kind"] == RELIC]


def relic_mod(item) -> dict:
    """O efeito da relíquia, pelas estrelas: cada estrela a mais rende 25% a mais do efeito (no que multiplica, da parte
    que passa de 1)."""
    spec = RELICS.get(_col(item, "effect"), {})
    k = 1 + STAR_K * (max(1, refine_of(item)) - 1)
    return {name: (1 + (v - 1) * k if name in ("hp", "rate", "reach", "splash", "dmg", "radius", "slow", "fx") else
                   round(v * k) if name in ("every", "chain", "lives") else v * k) for name, v in spec.get("mod", {}).items()}


def relic_text(effect: str, stars: int) -> str:
    """O que a relíquia faz com as estrelas que ela tem: a frase de origem na 1ª, e o efeito já multiplicado nas outras."""
    spec = RELICS.get(effect, {})
    if stars <= 1:
        return spec.get("text", "")
    return f"Com {stars} estrelas: {mod_text(relic_mod({'effect': effect, 'refine': stars}))}."


def best(item, element: str | None = None):
    """O mais forte dos vestidos (o que dá o poder, o nome e as cores do desenho)."""
    items = _many(item)
    return max(items, key=lambda i: (_one_power(i, element), i["level"], -i["id"] if "id" in i.keys() else 0)) if items else None


def effects(item) -> list[str]:
    """Os efeitos únicos dos itens vestidos."""
    return [k for k in (effect(i) for i in _many(item)) if k]


def effect_mods(item, ctx: str | None = None, element: str | None = None) -> list[dict]:
    """O que os efeitos dos vestidos e a relíquia mudam (para `petpower.mods`). O único muda com o contexto (`pve`, a
    defesa; `pvm`, os chefões; `pvp`, a arena) e com o elemento do bichinho (a ressonância)."""
    out: list[dict] = []
    for i in _many(item):
        key = effect(i)
        if key in petunique.UNIQUES:
            gem = _col(i, "element")
            out += petunique.mods(key, ctx, element, None if gem is _MISSING else gem)
        elif key in EFFECTS:
            out.append(EFFECTS[key]["mod"])
    return out + [relic_mod(r) for r in relics(item)] + set_mods(item)


def name(item) -> str:
    if not isinstance(item, (list, tuple)) and item["kind"] == RELIC:
        stars = max(1, refine_of(item))
        return f"{RELICS.get(_col(item, 'effect'), {}).get('label', 'Relíquia')} {'★' * stars}"
    if isinstance(item, (list, tuple)):
        top = best(item)
        return name(top) + (f" e mais {len(item) - 1}" if len(item) > 1 else "") if top else ""
    plus = f" +{refine_of(item)}" if refine_of(item) else ""
    key = unique_of(item)
    if key:  # o único tem o nome dele
        return f"{petunique.UNIQUES[key]['label']}{plus}"
    shape = KINDS[item["kind"]]["shapes"][item["shape"] % 3]
    tail = f" {OF_ELEMENT[item['element']]}" if item["element"] in OF_ELEMENT else ""
    return f"{shape} {material(item)[0]}{tail}{plus}"


def colors(item) -> list[str]:
    """As quatro cores do equipamento no desenho (petart.palette): a escura, a cor, a clara e a pedra."""
    if item["kind"] == RELIC:
        return list(RELIC_COLORS)
    key = unique_of(item)
    if key:  # o único tem as cores dele; a pedra é a do engaste (05/12/2026: ela se troca na forja)
        own = petunique.UNIQUES[key]["colors"]
        gem = _col(item, "element")
        return [*own[:3], GEMS.get(None if gem is _MISSING else gem, own[3])]
    _, dark, base, light = material(item)
    return [dark, base, light, GEMS.get(item["element"], GEM_NONE)]


# o item amplia o treino (17/11/2026, aprovado pelo dono): o bônus nas forças é uma porcentagem das forças treinadas,
# pela raridade, e não mais um número que crescia com o nível do item (`3 + 0,5 × nível`). Com seis itens perto do nível
# 750 eram uns 1.000 em cada força, contra 100 a 300 do treino: o item decidia tudo, e o nível e o treino não contavam
# (a validação está em docs/decisoes.md). As outras forças sorteadas levam a metade. O nível do item continua no poder
# (o multiplicador do golpe na defesa), preso ao teto pelo nível do bichinho
PCT = {"comum": .10, "incomum": .15, "raro": .25, "epico": .40, "lendario": .60}
# a qualidade dos atributos do lendário (07/12/2026, pedido do dono: o "Perfect Roll", para o lendário que cai no fim do
# jogo continuar valendo e existir a busca da peça perfeita). Cada atributo do lendário (a força principal e as três a
# mais) sorteia uma qualidade, as cinco com a mesma chance, que multiplica a porcentagem dele: na principal, de 48% a 72%;
# nas outras, de 24% a 36%. A média é 1, então o lendário médio vale o mesmo de antes. O refino multiplica o valor já com
# a qualidade. O lendário de antes (a coluna vazia) fica com 50 em todos, o valor de sempre. O sorteio sai da semente do
# item (`quality_of`): o mesmo item nunca sorteia de novo, nem pelo cubo. A medida: scripts/bichinho_qualidade.py
QUALITY = {0: .80, 25: .90, 50: 1.00, 75: 1.10, 100: 1.20}  # a qualidade e o quanto multiplica
QUALITY_BASE, QUALITY_TOP = 50, 100  # a do lendário de antes; a perfeita
# a assimilação (07/12/2026, o mesmo pedido): sacrifica um lendário do mesmo tipo para passar a qualidade de um atributo
# dele, mais alta, para o mesmo atributo de outro lendário. Não falha. O custo cresce com a qualidade de chegada, pela
# raridade dela (cada degrau é bem mais raro de achar que o de baixo; o 100 sai em 1 de 5), e a principal vale o dobro
# (pesa o dobro). Em unidades: o 25, 1; o 50, 2; o 75, 4; o 100, 8. Cada unidade pede ASSIM_PO de pó e ASSIM_COINS
# moedas; os cristais de memória são ASSIM_CRYSTALS em toda assimilação (o dono, 07/12/2026: "fica com 2 cristal";
# antes era 1 a cada 8 unidades, 1 ou 2 por vez). A medida (scripts/bichinho_qualidade.py): a peça
# perfeita pede ~13 lendários do mesmo tipo (a mediana; uns 16 dias de quem farma o lugar que puxa o tipo) e, assimilando
# só o 100, 32 unidades: 9.600 de pó (2 a 4 dias de quem joga muito), 800 mil moedas e 6 cristais (3 assimilações). O
# cristal (~0,4 por dia) pesa, quase junto do doador: a busca é achar o doador. O pó vale o que o refino daria (+20% nas forças é o
# +15 ir ao +22, ~25 mil de pó), sem baratear o gargalo
ASSIM_UNITS = {25: 1, 50: 2, 75: 4, 100: 8}
ASSIM_MAIN = 2
ASSIM_PO, ASSIM_COINS, ASSIM_CRYSTALS = 300, 25_000, 2


def stats_of(item) -> list[tuple[str, float]]:
    """Os atributos do item, na ordem: a força principal do tipo (peso 1) e, do incomum em diante, as outras sorteadas pela
    semente (peso 0,5)."""
    main = KINDS[item["kind"]]["stat"]
    rest = [s for s in STATS if s != main]
    random.Random(item["seed"]).shuffle(rest)
    return [(main, 1.0)] + [(s, .5) for s in rest[:RARITIES[item["rarity"]]["extras"]]]


def has_quality(item) -> bool:
    """Só o lendário de equipamento tem qualidade (a relíquia não tem atributos)."""
    return item["kind"] != RELIC and item["rarity"] == "lendario"


def roll_quality(item) -> dict[str, int]:
    """O sorteio da qualidade de cada atributo, pela semente: o mesmo item sorteia sempre o mesmo."""
    rng = random.Random(f"qualidade:{item['seed']}")
    return {s: rng.choice(list(QUALITY)) for s, _ in stats_of(item)}


def quality_of(item) -> dict[str, int] | None:
    """A qualidade de cada atributo do lendário (None nas outras raridades). A gravada; a coluna vazia (o lendário de antes
    de 07/12/2026) é 50 em todos; o item ainda fora do baú (sem a coluna) mostra o sorteio que vai receber."""
    if not has_quality(item):
        return None
    stored = _col(item, "quality")
    if stored is _MISSING and not isinstance(item, sqlite3.Row):  # a linha de um banco de antes da coluna vale 50
        return roll_quality(item)
    got = json.loads(stored) if stored and stored is not _MISSING else {}
    return {s: int(got.get(s, QUALITY_BASE)) for s, _ in stats_of(item)}


def quality_json(q: dict[str, int]) -> str:
    return json.dumps(q, sort_keys=True)


def overall(q: dict[str, int] | None) -> float | None:
    """A qualidade geral: a média das qualidades dos atributos."""
    return sum(q.values()) / len(q) if q else None


def perfect(item) -> bool:
    """Todos os atributos no 100."""
    q = quality_of(item)
    return bool(q) and all(v == QUALITY_TOP for v in q.values())


def pct(item) -> dict[str, float]:
    """A porcentagem que o item soma em cada força (0,25 = 25%): a principal do tipo e, do incomum em diante, as outras
    sorteadas, com a metade. No lendário, cada uma vezes a qualidade dela (`QUALITY`). O refino soma 5% disso a cada +.
    Com a lista dos vestidos, a soma de todos."""
    if isinstance(item, (list, tuple)) or item["kind"] == RELIC:
        total: dict[str, float] = {}
        for one in _many(item):
            for stat, v in pct(one).items():
                total[stat] = total.get(stat, 0.0) + v
        return total
    if item["rarity"] == "comum" and _col(item, "source") == GIFT:  # o comum da troca dos pesos só segura o poder
        return {}
    return {stat: stat_pct(item, stat, w) for stat, w in stats_of(item)}


def stat_pct(item, stat: str, weight: float, quality: int | None = None) -> float:
    """A porcentagem de um atributo do item, com a qualidade (`quality` troca a dele: a prévia da assimilação)."""
    q = quality if quality is not None else (quality_of(item) or {}).get(stat, QUALITY_BASE)
    return PCT[item["rarity"]] * weight * QUALITY[q] * (1 + REFINE_STAT * refine_of(item))


def assimilate_cost(main: bool, to: int) -> dict[str, int]:
    """O custo de levar um atributo à qualidade `to` (a principal pede o dobro)."""
    units = ASSIM_UNITS[to] * (ASSIM_MAIN if main else 1)
    return {"po": ASSIM_PO * units, "coins": ASSIM_COINS * units, "crystals": ASSIM_CRYSTALS}


def donors(con: sqlite3.Connection, user_id: int, item) -> list[sqlite3.Row]:
    """Os lendários que podem doar para o item: do mesmo tipo, fora de uso (não vestidos), outro item."""
    if not has_quality(item):
        return []
    return con.execute("SELECT * FROM pet_gear WHERE user_id = ? AND id != ? AND pet_id IS NULL AND kind = ? AND rarity = 'lendario'"
                       " ORDER BY id", (user_id, item["id"], item["kind"])).fetchall()


def assimilate_options(con: sqlite3.Connection, user_id: int, item) -> list[dict]:
    """O que a assimilação pode fazer no item: cada doador e cada atributo que os dois têm, com a qualidade do doador
    maior. Com a prévia (a qualidade e a porcentagem antes e depois) e o custo."""
    mine = quality_of(item)
    if not mine:
        return []
    weights = dict(stats_of(item))
    main = KINDS[item["kind"]]["stat"]
    out = []
    for d in donors(con, user_id, item):
        theirs = quality_of(d) or {}
        for stat, q in theirs.items():
            if stat in mine and q > mine[stat]:
                out.append({"donor": d["id"], "donor_name": name(d), "stat": stat, "label": STAT_LABELS[stat], "main": stat == main,
                            "from": mine[stat], "to": q, "from_pct": round(stat_pct(item, stat, weights[stat]) * 100, 1),
                            "to_pct": round(stat_pct(item, stat, weights[stat], q) * 100, 1),
                            "cost": assimilate_cost(stat == main, q)})
    return sorted(out, key=lambda o: (-o["to"], not o["main"], o["stat"], o["donor"]))


def bonus(item, stats: dict[str, float]) -> dict[str, int]:
    """O que os itens somam nas forças treinadas `stats` (a porcentagem de cada uma)."""
    return {s: round(stats.get(s, 0) * v) for s, v in pct(item).items() if item}


def rating(power: float) -> int:
    """O poder legível: dez vezes o logaritmo (cada dez a mais é dez vezes mais forte). "Poder 95" em vez de ×3 bilhões."""
    return round(10 * math.log10(max(1.0, power)))


def refine_of(item) -> int:
    v = _col(item, "refine")
    return 0 if v is _MISSING or not v else int(v)


def _one_power(item, element: str | None = None) -> float:
    value = RARITIES[item["rarity"]]["power"] * GROWTH ** item["level"]  # o refino não pesa no poder (desde 05/12/2026)
    return value * (MATCH if element and item["element"] == element else 1.0)


def power(item, element: str | None = None) -> float:
    """O peso dos itens na defesa: cada um cresce com o nível como os monstrinhos, e mais no bichinho do mesmo elemento.
    Os seis tipos pesam igual (`WEIGHT`): o poder é o produto de cada um elevado a ele, e o lugar vazio conta como 1."""
    items = _many(item)
    if not items:
        return 1.0
    return math.prod(max(1.0, _one_power(i, element)) ** WEIGHT for i in items)


def power_before(item, element: str | None = None) -> float:
    """O poder pela regra até 04/12/2026 (o mais forte inteiro e cada um dos outros a `LOADOUT_K`): só a troca usa."""
    values = sorted((_one_power(i, element) for i in _many(item)), reverse=True)
    if not values:
        return 1.0
    return values[0] * math.prod(max(1.0, v) ** LOADOUT_K for v in values[1:])


def unique_gems(con: sqlite3.Connection) -> int:
    """A pedra manda na ressonância (05/12/2026), uma vez: a pedra de cada único vira o elemento da lore dele, para quem
    tinha a ressonância não a perder (nenhum vestido tinha a pedra combinando). Devolve quantos mudaram."""
    n = 0
    for key, u in petunique.UNIQUES.items():
        n += con.execute("UPDATE pet_gear SET element = ? WHERE effect = ? AND rarity = 'lendario' AND kind != ?"
                         " AND COALESCE(element, '') != ?", (u["element"], key, RELIC, u["element"])).rowcount
    return n


def equalize(con: sqlite3.Connection, now: float) -> list[dict]:
    """A troca dos pesos (04/12/2026), uma vez: cada bichinho que veste algum item ganha o nível de equilíbrio, o menor
    que, como piso nos seis tipos, deixa o Poder novo pelo menos igual ao de antes. Os vestidos abaixo dele sobem até ele
    (a raridade, o refino e o efeito ficam), os de cima ficam, e cada lugar vazio ganha um comum nele, sem bônus nas forças
    (`GIFT`). A relíquia não entra no poder. Uma linha no diário conta o que mudou. Devolve o que fez, bichinho a bichinho."""
    from . import pet
    out = []
    rows = con.execute("SELECT * FROM pets WHERE retired_at IS NULL AND id IN (SELECT pet_id FROM pet_gear WHERE pet_id IS NOT NULL"
                       f" AND kind != '{RELIC}') ORDER BY id").fetchall()
    for row in rows:
        items = [dict(i) for i in worn(con, row["id"]) if i["kind"] != RELIC]
        el, before = row["element"], power_before(items, row["element"])
        have = {i["kind"] for i in items}

        def at(floor: int) -> list[dict]:
            return ([dict(i, level=max(i["level"], floor)) for i in items]
                    + [{"kind": k, "rarity": "comum", "level": floor, "element": None} for k in KINDS if k not in have])

        lo, hi = 0, LEVEL_MAX
        while hi - lo > 1:  # o menor piso que não deixa ninguém mais fraco
            mid = (lo + hi) // 2
            lo, hi = (mid, hi) if power(at(mid), el) < before else (lo, mid)
        raised = [i for i in items if i["level"] < hi]
        for i in raised:
            con.execute("UPDATE pet_gear SET level = ? WHERE id = ?", (hi, i["id"]))
        rng = random.Random(f"pesos:{row['id']}")
        gifts = [k for k in KINDS if k not in have]
        for k in gifts:
            con.execute("INSERT INTO pet_gear(user_id, kind, shape, rarity, level, element, seed, pet_id, found_at, source)"
                        " VALUES (?, ?, ?, 'comum', ?, NULL, ?, ?, ?, ?)",
                        (row["user_id"], k, rng.randrange(3), hi, rng.randrange(2 ** 31), row["id"], _iso(now), GIFT))
        if raised or gifts:
            parts = ([f"{len(raised)} {'item subiu' if len(raised) == 1 else 'itens subiram'} ao nível {hi}"] if raised else []) + \
                    ([f"{len(gifts)} {'lugar vazio ganhou' if len(gifts) == 1 else 'lugares vazios ganharam'} um comum nesse nível,"
                      " que segura o poder e não soma nas forças"] if gifts else [])
            pet._event(con, row, "gear", f"Os seis tipos de item agora pesam igual no Poder: o Poder cresce quando todos sobem"
                       f" juntos. Para {row['name']} não perder força, {' e '.join(parts)}. O Poder dele ficou em"
                       f" {rating(power(worn(con, row['id']), el))}.", now, ref="pesos-iguais")
        out.append({"pet": row["id"], "before": rating(before), "after": rating(power(worn(con, row["id"]), el)),
                    "floor": hi, "raised": len(raised), "gifts": len(gifts)})
    return out


STOCK = 4  # quantos itens o ferreiro da feira tem por dia
STOCK_ODDS = {"comum": 53, "incomum": 30, "raro": 15, "epico": 2}  # o lendário não se vende: só se acha


def stock(user_id: int, day: str, level: int) -> list[dict]:
    """O estoque do dia do ferreiro, para uma conta: o mesmo o dia todo (abrir de novo não sorteia outro), do nível do
    bichinho, um pouco acima ou abaixo."""
    rng = random.Random(f"ferreiro:{user_id}:{day}")
    out = []
    for _ in range(STOCK):
        item = make(rng, max(1, level + rng.randint(-2, 3)))
        item["rarity"] = rng.choices(list(STOCK_ODDS), list(STOCK_ODDS.values()))[0]
        out.append(item | {"source": "ferreiro"})
    return out


def price(item) -> int:
    """O preço no ferreiro: cresce com o nível e bem mais com a raridade."""
    return round((60 + 12 * item["level"]) * RARITIES[item["rarity"]]["power"] ** 1.5)


def scrap_value(item) -> int:
    """As moedas de desmontar um item."""
    return round((3 + item["level"]) * RARITIES[item["rarity"]]["power"])


def scrap_po(item) -> int:
    """O pó de forja de desmontar um item: pela raridade, e a metade do pó que o refino dele gastou (refinar para
    desmontar nunca rende)."""
    n = refine_of(item)
    return PO[item["rarity"]] + int(REFINE_REFUND * PO_COST[item["rarity"]] * n * (n + 1) / 2)


def fails_of(item) -> dict[str, int]:
    """As falhas seguidas do item em cada + de destino ({"14": 3})."""
    v = _col(item, "fails")
    return {} if v is _MISSING or not v else json.loads(v)


def chance(to: int, fails: int = 0) -> float:
    """A chance de o refino para o +`to` dar certo depois de `fails` falhas nesse + (`REFINE_LUCK`)."""
    if to not in REFINE_LUCK:
        return REFINE_CHANCE.get(to, 1.0)
    base, wait, step = REFINE_LUCK[to]
    return round(min(1.0, base + step * max(0, fails - wait)), 4)


def sure_at(to: int) -> int | None:
    """Em qual tentativa o + é certo, no pior azar (None onde não há garantia)."""
    if to not in REFINE_LUCK:
        return None
    n = 0
    while chance(to, n) < 1:
        n += 1
    return n + 1


def count_fail(con: sqlite3.Connection, item, to: int, won: bool) -> None:
    """Depois de uma tentativa do +`to`: a falha soma no contador do item, e o acerto o zera."""
    if to not in REFINE_LUCK:
        return
    fails = fails_of(item)
    fails[str(to)] = fails.get(str(to), 0) + 1
    if won:
        del fails[str(to)]
    con.execute("UPDATE pet_gear SET fails = ? WHERE id = ?", (json.dumps(fails) if fails else None, item["id"]))


def refine_info(item) -> dict | None:
    """O próximo refino: o + de destino, a chance (com as falhas que o item já teve nele), a chance se esta falhar, em qual
    tentativa é certo, o pó e as moedas que pede, e o que acontece se falhar (None no `REFINE_MAX`)."""
    n = refine_of(item) + 1
    if n > REFINE_MAX:
        return None
    fails = fails_of(item).get(str(n), 0)
    sure = chance(n, fails) >= 1  # até o +5, e a tentativa que a garantia já fez certa
    risk = "nada" if sure else "volta" if n < REFINE_BREAK else "quebra"
    luck = {"fails": fails, "chance_next": chance(n, fails + 1), "sure_at": sure_at(n),
            "grows_at": REFINE_LUCK[n][1] + 1 if n in REFINE_LUCK else None}  # a falha em que a chance começa a subir
    return {"to": n, "chance": chance(n, fails), **luck, "po": PO_COST[item["rarity"]] * n,
            "coins": round((20 + 6 * n * n) * RARITIES[item["rarity"]]["power"]), "risk": risk,
            "guard": n if n >= REGRESS_FROM and not sure else None}  # as pedras que seguram o + na falha (o + de destino)


# trocar a pedra do lendário (05/12/2026, a ideia do dono; docs/bichinho-pedra-lendario.md): a pedra (`element`) é o engaste
# do único e manda na ressonância dele (`petunique.mods`); o único fica o mesmo, com a lore. A forja troca a pedra por uma
# **sorteada** entre as outras cinco (o dono: "é aleatório"), com a comida rara do elemento **atual** da pedra (do bichinho
# ativo), cristais e as moedas do refino do +10, com o risco dele: dá certo tantas vezes quanto o +10 (`REFINE_CHANCE`) e,
# na falha, parte o item metade das vezes (`BREAK`), a não ser com as pedras de proteção. Na média, cada troca que dá certo
# gasta 40 comidas raras, 4 cristais e 20 pedras; acertar um elemento escolhido leva ~5 trocas (scripts/bichinho_pedra.py)
GEM_FOOD, GEM_CRYSTALS, GEM_GUARD = 20, 2, 10


def gem_info(item) -> dict | None:
    """Trocar a pedra deste item: o que pede e o risco (só o lendário único; None no resto)."""
    if item["kind"] == RELIC or item["rarity"] != "lendario" or not unique_of(item):
        return None
    now = item["element"] or petunique.UNIQUES[unique_of(item)]["element"]  # a pedra de agora (o único sem pedra: a da lore)
    return {"food": GEM_FOOD, "food_of": now, "crystals": GEM_CRYSTALS, "guard": GEM_GUARD, "chance": REFINE_CHANCE[REFINE_BREAK], "break": BREAK,
            "pool": [e for e in GEMS if e != item["element"]],
            "coins": round((20 + 6 * REFINE_BREAK ** 2) * RARITIES[item["rarity"]]["power"])}


def pity(con: sqlite3.Connection, user_id: int, item: dict) -> None:
    """A garantia do épico: tantos itens de chefão ou do muro sem épico, e o próximo é épico (muda o `item`)."""
    if item["rarity"] in ("epico", "lendario"):
        con.execute("DELETE FROM pet_mats WHERE user_id = ? AND key = 'pity'", (user_id,))
    elif mats(con, user_id).get("pity", 0) + 1 >= PITY:
        item["rarity"] = "epico"

        con.execute("DELETE FROM pet_mats WHERE user_id = ? AND key = 'pity'", (user_id,))
    else:
        give(con, user_id, "pity", 1)


def fuel(con: sqlite3.Connection, user_id: int, item) -> sqlite3.Row | None:
    """O combustível para elevar o item: o comum, incomum ou raro do mesmo tipo e de nível mais alto que ele, fora de uso
    (o de raridade mais baixa primeiro). O épico e o lendário nunca viram combustível sozinhos. Até 18/11/2026 servia
    qualquer tipo, e um lugar só dava o nível das seis peças: agora as botas pedem botas, e o lugar que as puxa."""
    if item["kind"] == RELIC:
        return None
    return con.execute(f"SELECT * FROM pet_gear WHERE user_id = ? AND id != ? AND pet_id IS NULL AND kind = ? AND level > ?"
                       f" AND rarity IN ({','.join('?' * len(FUEL))}) ORDER BY level DESC,"
                       " CASE rarity WHEN 'comum' THEN 0 WHEN 'incomum' THEN 1 ELSE 2 END, COALESCE(refine, 0), id LIMIT 1",
                       (user_id, item["id"], item["kind"], item["level"], *FUEL)).fetchone()


# o cubo (17/11/2026, como o Cubo Horádrico do Diablo 2): três itens do mesmo tipo e da mesma raridade, mais cristais
# de memória, viram o primeiro na raridade seguinte, no nível do mais alto. O refino e o conjunto do primeiro ficam; o
# épico e o lendário ganham um efeito único novo
CUBE_COST = {"comum": 1, "incomum": 2, "raro": 6, "epico": 12}  # os cristais, pela raridade de agora


def cube_mates(con: sqlite3.Connection, user_id: int, item) -> list[sqlite3.Row]:
    """Os dois que o cubo junta com o item: do mesmo tipo e da mesma raridade, fora de uso (os de nível mais alto)."""
    if item["kind"] == RELIC or item["rarity"] not in CUBE_COST:
        return []
    return con.execute("SELECT * FROM pet_gear WHERE user_id = ? AND id != ? AND pet_id IS NULL AND kind = ? AND rarity = ?"
                       " ORDER BY level DESC, COALESCE(refine, 0), id LIMIT 2", (user_id, item["id"], item["kind"], item["rarity"])).fetchall()


def cube_info(con: sqlite3.Connection, user_id: int, item) -> dict | None:
    """O cubo para o item: a raridade de destino, os cristais, o nível e se o baú já tem os dois que ele pede."""
    if item["kind"] == RELIC or item["rarity"] not in CUBE_COST:
        return None
    mates = cube_mates(con, user_id, item)
    return {"to": ORDER[ORDER.index(item["rarity"]) + 1], "to_label": RARITIES[ORDER[ORDER.index(item["rarity"]) + 1]]["label"],
            "cost": CUBE_COST[item["rarity"]], "mates": [m["id"] for m in mates], "ready": len(mates) == 2,
            "level": max([item["level"], *(m["level"] for m in mates)])}


def elevate_po(rarity: str, gain: int, to: int) -> int:
    """O pó de elevar `gain` níveis até o nível `to`: o PO_COST a cada ELEVATE_STEP ganhos, vezes o peso do nível de chegada."""
    mult = (1 + max(0, to) / ELEVATE_SCALE) * ELEVATE_RARITY[rarity]
    return max(1, round(PO_COST[rarity] * max(1, math.ceil(gain / ELEVATE_STEP)) * mult))


def elevate_info(item, fuel_item) -> dict:
    """Elevar o item até o nível do combustível: o nível de destino, o pó e as moedas (mais na raridade alta)."""
    gain = fuel_item["level"] - item["level"]
    mult = RARITIES[item["rarity"]]["power"]
    return {"fuel": fuel_item["id"], "fuel_name": name(fuel_item), "fuel_rarity": fuel_item["rarity"], "to": fuel_item["level"], "gain": gain,
            "po": elevate_po(item["rarity"], gain, fuel_item["level"]),
            "coins": round((40 * mult + price({"level": fuel_item["level"], "rarity": item["rarity"]}) - price(item))
                           * ELEVATE_RARITY[item["rarity"]])}


def mats(con: sqlite3.Connection, user_id: int) -> dict[str, int]:
    """O que a conta guarda para a forja."""
    out = dict.fromkeys(MATS, 0)
    for r in con.execute("SELECT key, n FROM pet_mats WHERE user_id = ?", (user_id,)):
        out[r["key"]] = r["n"]
    return out


# Os três ponteiros da economia (pedido do dono, 23/11/2026): o que entra e o que sai de moedas, pó e cristal, somado por
# dia, conta e origem (`pet_flow`). Só mede, não muda regra: a leitura é o `scripts/bichinho_fluxo.py`. A origem que
# ninguém anotou aparece como "outro", e é sinal de torneira ou ralo novo sem nome.
FLOW = {"moedas": "moedas", "po": "pó", "cristal": "cristal", "itens": "itens"}  # os itens: entram pela origem, saem no desmanche
# os materiais guardados que também entram no fluxo (09/12/2026, o dono: "nem todos materiais de entrada e saída conseguimos
# acompanhar"): os contadores (a semana, o aviso, a garantia, as lojas) ficam de fora, porque não são recurso
FLOW_MATS = {"pedra", "nectar", "berrante", "berrante_comando", "berrante_reforco", "elixir", "molde", "esquecimento"}


def origin(source: str | None) -> str:
    """De onde veio o item, para o fluxo (a `source` do item, sem o lugar e o nível): "chefao", "subida" e "muro" na defesa
    (andando num nível de chefão, andando num nível comum e parado no muro), "marco" (prêmio resgatado),
    "covil", "rainha", "pipeline", "ferreiro",
    "aposta", "encomenda" e "presente". A defesa de antes de 24/11/2026 não dizia como: fica "defesa"."""
    head, _, rest = (source or "").partition(":")
    if head == "defesa":
        how = rest.rpartition(":")[2]
        return how if how in ("chefao", "subida", "muro", "marco") else "defesa"
    if head == "ferreiro":
        return rest.partition(":")[0] or "ferreiro"
    return head or "outro"


def flow(con: sqlite3.Connection, user_id: int, res: str, n: int, src: str = "outro") -> None:
    """Anota `n` de `res` entrando (positivo) ou saindo (negativo) da conta, pela origem `src`, no dia de hoje."""
    if not n or not (res in FLOW or res in FLOW_MATS or res.startswith("frag:")):
        return
    con.execute("INSERT INTO pet_flow(day, user_id, res, src, gain, spend) VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(day, user_id, res, src) DO UPDATE SET gain = gain + excluded.gain, spend = spend + excluded.spend",
                (datetime.now().date().isoformat(), user_id, res, src, max(n, 0), max(-n, 0)))


def give(con: sqlite3.Connection, user_id: int, key: str, n: int, src: str = "outro") -> None:
    con.execute("INSERT INTO pet_mats(user_id, key, n) VALUES (?, ?, ?) ON CONFLICT(user_id, key) DO UPDATE SET n = n + excluded.n",
                (user_id, key, n))
    flow(con, user_id, key, n, src)


def take(con: sqlite3.Connection, user_id: int, key: str, n: int, src: str = "outro") -> bool:
    """Gasta `n` do que a conta guarda; sem o bastante, não gasta nada (devolve False)."""
    ok = con.execute("UPDATE pet_mats SET n = n - ? WHERE user_id = ? AND key = ? AND n >= ?", (n, user_id, key, n)).rowcount > 0
    if ok:
        flow(con, user_id, key, -n, src)
    return ok


ROLL = random.random  # o sorteio da forja (os testes trocam)


def describe(item, element: str | None = None) -> dict:
    """O item para a página: o nome, a raridade, o nível, os bônus, o poder e as cores do ícone."""
    if item["kind"] == RELIC:  # a relíquia: o efeito, as estrelas e de que chefão
        spec = RELICS.get(item["effect"], {})
        stars = max(1, refine_of(item))
        return {"id": item["id"], "kind": RELIC, "kind_label": "Relíquia", "part": "Relíquia", "shape": 0, "relic": item["effect"],
                "effect": {"key": item["effect"], "label": spec.get("label", "Relíquia"), "text": relic_text(item["effect"], stars), "build": spec.get("build")},
                "name": name(item), "rarity": "lendario", "rarity_label": "Relíquia", "level": item["level"], "element": None, "stat": None,
                "bonus": [], "power": 1.0, "rating": 0, "match": False, "colors": colors(item), "pet_id": item["pet_id"], "refine": 0,
                "stars": stars, "stars_max": STARS_MAX, "star_cost": STAR_FRAG * stars if stars < STARS_MAX else None, "frag": relic_frag(item["effect"]), "next": None, "scrap": 0, "scrap_po": 0, "source": item["source"],
                "set": {"key": set_of(item), "label": f"Conjunto {SETS[set_of(item)]['label']}", "build": SETS[set_of(item)]["build"],
                        "bonus": [{"need": need, "text": mod_text(b)} for need, b in SETS[set_of(item)]["bonus"].items()]} if set_of(item) else None}
    add = pct(item)
    q = quality_of(item)
    fx = effect(item)
    uk = unique_of(item)
    return {"id": item["id"], "kind": item["kind"], "kind_label": KINDS[item["kind"]]["label"], "part": KINDS[item["kind"]]["part"],
            "shape": item["shape"] % 3,
            "effect": ({"key": fx, "label": EFFECTS[fx]["label"], "text": EFFECTS[fx]["text"], "build": EFFECTS[fx].get("build")} if fx in EFFECTS else
                       {"key": fx, "label": petunique.UNIQUES[fx]["label"], "text": petunique.UNIQUES[fx]["lore"], "build": petunique.UNIQUES[fx]["build"]}
                       if uk else None),
            "unique": petunique.describe(uk, mod_text) | {"of": OF_ELEMENT[item["element"] or petunique.UNIQUES[uk]["element"]]} if uk else None,
            "gem": gem_info(item),
            "name": name(item), "rarity": item["rarity"], "level": item["level"],
            "rarity_label": "Lendário único" if uk else RARITIES[item["rarity"]]["label"],
            "element": item["element"], "stat": KINDS[item["kind"]]["stat"],
            "bonus": [{"stat": s, "label": STAT_LABELS[s], "value": round(v * 100)} | ({"quality": q[s]} if q else {})
                      for s, v in add.items()],  # em %; no lendário, com a qualidade de cada atributo (0 a 100)
            "quality": {"overall": round(overall(q), 1), "perfect": all(v == QUALITY_TOP for v in q.values())} if q else None,
            "power": round(_one_power(item, element), 2), "rating": rating(_one_power(item, element)), "match": bool(element and item["element"] == element),
            "colors": colors(item), "pet_id": item["pet_id"], "refine": refine_of(item), "next": refine_info(item), "scrap": scrap_value(item),
            "scrap_po": scrap_po(item), "set": {"key": set_of(item), "label": f"Conjunto {SETS[set_of(item)]['label']}", "build": SETS[set_of(item)]["build"],
                                         "bonus": [{"need": need, "text": mod_text(b)} for need, b in SETS[set_of(item)]["bonus"].items()]}
            if set_of(item) else None,
            "source": item["source"]}


# --- o baú ----------------------------------------------------------------------------------------

def items(con: sqlite3.Connection, user_id: int) -> list[sqlite3.Row]:
    return con.execute("SELECT * FROM pet_gear WHERE user_id = ? ORDER BY id", (user_id,)).fetchall()


def worn(con: sqlite3.Connection, pet_id: int) -> list[sqlite3.Row]:
    """Os itens que o bichinho está usando, na ordem do corpo (um de cada tipo). As outras funções daqui (`bonus`,
    `power`, `name`, `effects`) aceitam a lista."""
    rows = con.execute("SELECT * FROM pet_gear WHERE pet_id = ? ORDER BY id", (pet_id,)).fetchall()
    order = list(KINDS) + [RELIC]
    return sorted(rows, key=lambda r: order.index(r["kind"]) if r["kind"] in order else 99)


def scrapped(con: sqlite3.Connection, user_id: int, source: str | None, coins: int, po: int) -> None:
    """Anota o desmanche de um item no fluxo, pela origem dele: o item que sai, as moedas e o pó que ele deu."""
    src = f"desmanche:{origin(source)}"
    flow(con, user_id, "itens", -1, src)
    flow(con, user_id, "moedas", coins, src)
    give(con, user_id, "po", po, src)


def gone(con: sqlite3.Connection, user_id: int, source: str | None, why: str) -> None:
    """Anota no fluxo um item que saiu sem virar moedas nem pó (combustível do elevar, o cubo, a forja que quebra)."""
    flow(con, user_id, "itens", -1, f"{why}:{origin(source)}")


def spare_for(con: sqlite3.Connection, user_id: int, rarity: str, level: int | None = None) -> sqlite3.Row | None:
    """O item que sai do baú cheio para um novo de `rarity` entrar: o pior guardado de raridade menor, fora de uso, sem
    refino e que não é relíquia. O refino é o cuidado de quem joga, e a relíquia não cai de novo. Até 08/12/2026 (a
    sugestão #49 da caixa) só saíam o comum e o incomum: com o baú cheio de raros, o épico e o lendário novos viravam pó
    (22 numa semana, só na defesa).

    Quem tem elemento ou efeito sai por último dentro da raridade (a sugestão #81 da caixa, 22/12/2026): é base e
    combustível de elevar, e quem desmonta na mão escolhe primeiro o item sem nada. E, sabendo o `level` do item que
    entra, um guardado da mesma raridade, sem elemento nem efeito e de nível menor, também pode sair: com o baú só de
    raro para cima, o raro novo virava pó mesmo tendo raro pior guardado."""
    order = list(RARITIES)
    if rarity not in order:
        return None
    lower = order[:order.index(rarity)]
    rank = " ".join(f"WHEN '{r}' THEN {i}" for i, r in enumerate(order))
    plain = "element IS NULL AND COALESCE(effect, '') = ''"
    where = f"rarity IN ({','.join('?' * len(lower))})" if lower else "0"
    params: list = [user_id, RELIC, *lower]
    if level is not None:
        where = f"({where} OR (rarity = ? AND {plain} AND level < ?))"
        params += [rarity, level]
    return con.execute(f"SELECT * FROM pet_gear WHERE user_id = ? AND pet_id IS NULL AND kind != ? AND COALESCE(refine, 0) = 0"
                       f" AND {where} ORDER BY CASE rarity {rank} END, (element IS NOT NULL),"
                       f" (COALESCE(effect, '') != ''), level, id LIMIT 1", params).fetchone()


def lost_entry(thing, new: bool) -> dict:
    """O item que virou pó com o baú cheio, para contar: o nome, a raridade, o nível e se era o que chegou (`new`) ou um
    guardado que saiu para ele entrar."""
    return {"name": name(thing), "rarity": thing["rarity"], "level": thing["level"], "new": new}


def lost_text(lost: list[dict], more: int = 0, top: int = 6) -> str:
    """A frase do que virou pó com o baú cheio: "Com o baú cheio, viraram pó: Luvas de prata (raro) e Elmo de couro
    (comum, que estava guardado)." `more` são os que viraram pó e não estão na lista (o boletim guarda só os primeiros)."""
    if not lost:
        return ""
    shown = [f"{x['name']} ({RARITIES.get(x['rarity'], {}).get('label', x['rarity']).lower()}"
             f"{'' if x.get('new', True) else ', que estava guardado'})" for x in lost[:top]]
    rest = len(lost) - len(shown) + more
    if rest > 0:
        shown.append(f"mais {rest}")
    words = shown[0] if len(shown) == 1 else ", ".join(shown[:-1]) + " e " + shown[-1]
    n = len(lost) + more
    return f"Com o baú cheio, {'virou pó' if n == 1 else 'viraram pó'}: {words}."


def add(con: sqlite3.Connection, user_id: int, item: dict, source: str, now: float, state: dict | None = None, force: bool = False,
        lost: list | None = None) -> int | None:
    """Põe um item no baú. Cheio, o desmanche é automático e paga o mesmo que o manual (as moedas e o pó; as moedas vão
    para o `state` do bichinho, e sem ele só o pó): o item novo tira o lugar do pior item guardado de raridade menor que a
    dele (`spare`). Sem nenhum assim, o item novo é desmontado. Devolve None quando o item novo não entrou. Com `force` (o
    lendário garantido da Reunião e da Rainha), ele entra mesmo com o baú cheio e sem nada para desmontar: um prêmio
    garantido não vira pó. `lost` recebe o que virou pó (`lost_entry`), para o boletim, o baú do lugar e o diário dizerem
    qual item foi (a sugestão #49 da caixa)."""
    flow(con, user_id, "itens", 1, origin(source))

    def scrap(src: str | None, thing, new: bool) -> None:
        coins = scrap_value(thing) if state is not None else 0
        dust = scrap_po(thing)
        origin_, _, tail = source.partition(":")
        if origin_ == "defesa" and tail:
            from . import petrupture
            place = tail.partition(":")[0]
            coins = petrupture.farm(con, user_id, place, now, coins, "defesa", "moedas")
            dust = petrupture.farm(con, user_id, place, now, dust, "defesa", "po")
        scrapped(con, user_id, src, coins, dust)
        if state is not None:
            state["coins"] += coins
        if lost is not None:
            lost.append(lost_entry(thing, new))

    if stored(con, user_id) >= chest(con, user_id):
        spare = spare_for(con, user_id, item["rarity"], item["level"])
        if spare is not None:
            scrap(spare["source"], spare, False)
            con.execute("DELETE FROM pet_gear WHERE id = ?", (spare["id"],))
        elif not force:
            scrap(source, item, True)
            return None
    q = quality_of(item)  # o lendário nasce com a qualidade de cada atributo (o sorteio da semente), gravada
    cur = con.execute("INSERT INTO pet_gear(user_id, kind, shape, rarity, level, element, seed, found_at, source, effect, quality)"
                      " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                      (user_id, item["kind"], item["shape"], item["rarity"], item["level"], item["element"], item["seed"],
                       _iso(now), source, effect(item), quality_json(q) if q else None))  # o efeito fica gravado: a lista pode crescer sem mudar o de ninguém
    return cur.lastrowid


def own(con: sqlite3.Connection, user_id: int, item_id: int) -> sqlite3.Row:
    row = con.execute("SELECT * FROM pet_gear WHERE id = ? AND user_id = ?", (item_id, user_id)).fetchone()
    if row is None:
        raise LookupError("Esse item não está no seu baú.")
    return row


def equip(con: sqlite3.Connection, user_id: int, item_id: int, pet_id: int) -> sqlite3.Row:
    """Veste o item no lugar dele (o do mesmo tipo que ele usava volta para o baú)."""
    row = own(con, user_id, item_id)
    con.execute("UPDATE pet_gear SET pet_id = NULL WHERE pet_id = ? AND kind = ?", (pet_id, row["kind"]))
    con.execute("UPDATE pet_gear SET pet_id = ? WHERE id = ?", (pet_id, row["id"]))
    return own(con, user_id, item_id)


def release(con: sqlite3.Connection, pet_id: int, item_id: int | None = None) -> None:
    """O bichinho que morre ou se aposenta devolve os itens ao baú (com `item_id`, só aquele)."""
    if item_id is None:
        con.execute("UPDATE pet_gear SET pet_id = NULL WHERE pet_id = ?", (pet_id,))
    else:
        con.execute("UPDATE pet_gear SET pet_id = NULL WHERE pet_id = ? AND id = ?", (pet_id, item_id))


ATELIE_TOP = 10  # o nível do ateliê que dobra o baú (o mesmo de `petshop.TOP`; um teste confere)


def chest_base(con: sqlite3.Connection, user_id: int) -> int:
    """O baú que a conta tem sem o prêmio do ateliê: 60, ou o baú maior comprado nele (a conta das compras)."""
    got = con.execute("SELECT n FROM pet_mats WHERE user_id = ? AND key = 'bau'", (user_id,)).fetchone()
    return max(CHEST, got["n"] if got else 0)


def chest(con: sqlite3.Connection, user_id: int) -> int:
    """Quantos itens cabem no baú da conta: 60, ou o baú maior comprado no ateliê. No nível 10 do ateliê, o dobro do que
    ele for (o prêmio do feirante: sempre sobre o baú de agora, então o baú de 140 vira 280)."""
    lvl = con.execute("SELECT n FROM pet_mats WHERE user_id = ? AND key = 'loja:atelie'", (user_id,)).fetchone()
    return chest_base(con, user_id) * (2 if lvl and lvl["n"] >= ATELIE_TOP else 1)


def stored(con: sqlite3.Connection, user_id: int) -> int:
    """Quantos itens ocupam lugar no baú: só os guardados. O que um bichinho está vestindo (`pet_id`) não conta, e tirá-lo
    pode passar do limite (o baú fica acima da capacidade até alguém desmontar; não perde nada)."""
    return con.execute("SELECT COUNT(*) FROM pet_gear WHERE user_id = ? AND pet_id IS NULL", (user_id,)).fetchone()[0]


def full(con: sqlite3.Connection, user_id: int) -> bool:
    return stored(con, user_id) >= chest(con, user_id)


def forget(con: sqlite3.Connection, user_id: int) -> None:
    con.execute("DELETE FROM pet_gear WHERE user_id = ?", (user_id,))
    con.execute("DELETE FROM pet_mats WHERE user_id = ?", (user_id,))
