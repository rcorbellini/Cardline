"""Os itens únicos (17/11/2026, o dono: "os épicos precisam ser retrabalhados para cada um ser algo único mesmo, como no
Diablo, até visualmente; pense em como eles ajudariam cada elemento, cada build, em contextos diferentes: PvE, PvM e
PvP").

Desde então, o item épico que cai é um **único**: um item com nome, desenho e cores próprios, sempre do mesmo tipo, com
o efeito dele. O lendário é o mesmo único na versão **ancestral** (como o Ancient do Diablo 3): tudo 50% mais forte
(`ANCESTRAL`). Os épicos e lendários de antes guardam o efeito de antes (`petgear.EFFECTS`).

Cada único tem:
- **o elemento** a que pertence e **o jeito de lutar** (tanque, golpe, arcano) que ele puxa;
- **o efeito de sempre** (`mod`);
- **o efeito de cada contexto** (`ctx`): na defesa dos lugares, contra as levas (`pve`); contra os chefões, o de evento
  e o do covil (`pvm`); e na arena (`pvp`). Um único bom para a defesa pode ser fraco na arena, e é isso que faz o
  equipamento salvo valer: um para cada lugar;
- **a ressonância** (`res`): o a mais quando o elemento do bichinho é o do item;
- **as cores** (a escura, a cor, a clara e a pedra) e o **desenho** (um dos três do tipo), com a marca do elemento no
  ícone.

Começam doze: dois de cada elemento, dois de cada lugar do corpo, quatro de cada jeito. A lista cresce com o tempo (as
temporadas, os sets novos); um único nunca muda depois de lançado, porque o efeito fica gravado no item.
"""

from __future__ import annotations

ANCESTRAL = 1.5  # o lendário: a parte de cada efeito que passa do neutro, vezes isto
CONTEXTS = {"pve": "Na defesa", "pvm": "Contra os chefões", "pvp": "Na arena"}
MULT = ("reach", "rate", "slow", "splash", "fx", "dmg", "hp", "radius")  # os que multiplicam (como petpower.MULT)
WHOLE = ("every", "chain", "lives", "taunt")  # os inteiros

UNIQUES = {
    # a Brasa: o golpe que queima e o poder que espalha
    "punhos_magma": {
        "label": "Punhos de Magma", "kind": "luvas", "shape": 2, "element": "brasa", "build": "golpe",
        "colors": ("#3a0a00", "#c2410c", "#fdba74", "#ff5a3a"), "lore": "Forjados no fundo do Vulcão; ainda queimam quem toca.",
        "mod": {"dmg": 1.12, "bleed": .1}, "ctx": {"pvm": {"dmg": 1.15}, "pvp": {"critdmg": .25}}, "res": {"fx": 1.3}},
    "coroa_cinzas": {
        "label": "Coroa das Cinzas", "kind": "elmo", "shape": 2, "element": "brasa", "build": "arcano",
        "colors": ("#2b1a12", "#7c4a2d", "#f59e0b", "#ff7849"), "lore": "A coroa de um rei que virou fumaça.",
        "mod": {"splash": 1.15, "radius": 1.1}, "ctx": {"pve": {"echo": .12}, "pvm": {"splash": 1.1}}, "res": {"splash": 1.1}},
    # a Maré: o poder que vem antes e a casca que segura
    "monoculo_fundo": {
        "label": "Monóculo do Fundo do Mar", "kind": "oculos", "shape": 2, "element": "mare", "build": "arcano",
        "colors": ("#0b1f3a", "#1d4ed8", "#93c5fd", "#3ab4ff"), "lore": "Quem olha por ele vê a próxima onda antes dela.",
        "mod": {"every": -1, "fx": 1.15}, "ctx": {"pve": {"slow": 1.2}, "pvp": {"chill": .12}}, "res": {"fx": 1.15}},
    "capa_kraken": {
        "label": "Capa do Kraken", "kind": "lenco", "shape": 2, "element": "mare", "build": "tanque",
        "colors": ("#0f2a2e", "#0e7490", "#67e8f9", "#3ab4ff"), "lore": "Oito pontas, e cada uma segura alguma coisa.",
        "mod": {"guard": .06, "slow": 1.2}, "ctx": {"pve": {"lives": 2}, "pvp": {"chill": .15}}, "res": {"hp": 1.1}},
    # a Folha: a vida que volta e a pressa
    "raiz_antiga": {
        "label": "Coração da Raiz Antiga", "kind": "amuleto", "shape": 1, "element": "folha", "build": "tanque",
        "colors": ("#1a2e05", "#4d7c0f", "#bef264", "#5adc5a"), "lore": "Uma semente do primeiro Ent, que ainda bate.",
        "mod": {"regen": .004, "hp": 1.1}, "ctx": {"pvm": {"guard": .08}, "pvp": {"thorns": .1}}, "res": {"regen": .002}},
    "sandalias_vento": {
        "label": "Sandálias do Vento Verde", "kind": "botas", "shape": 1, "element": "folha", "build": "golpe",
        "colors": ("#14301a", "#15803d", "#86efac", "#5adc5a"), "lore": "Quem calça não pisa: flutua um dedo acima da grama.",
        "mod": {"rate": 1.1, "reach": 1.1}, "ctx": {"pve": {"radius": 1.1}, "pvp": {"double": .1}}, "res": {"rate": 1.05}},
    # o Raio: a corrente e o eco
    "grevas_trovao": {
        "label": "Grevas do Trovão", "kind": "botas", "shape": 2, "element": "raio", "build": "golpe",
        "colors": ("#2e2a05", "#a16207", "#fde047", "#ffe23a"), "lore": "Cada passo é um estalo, e o eco chega depois.",
        "mod": {"rate": 1.15}, "ctx": {"pve": {"chain": 1}, "pvp": {"crit": .06, "double": .06}}, "res": {"chain": 1}},
    "olho_tempestade": {
        "label": "Olho da Tempestade", "kind": "oculos", "shape": 1, "element": "raio", "build": "arcano",
        "colors": ("#1e1b4b", "#4338ca", "#fde68a", "#ffe23a"), "lore": "No meio da tormenta, o silêncio que vê tudo.",
        "mod": {"echo": .12, "radius": 1.1}, "ctx": {"pvm": {"splash": 1.2}, "pvp": {"every": -1}}, "res": {"echo": .05}},
    # a Sombra: o crítico e o roubo de vida
    "veu_lua": {
        "label": "Véu da Lua sem Nome", "kind": "lenco", "shape": 0, "element": "sombra", "build": "golpe",
        "colors": ("#1a0b2e", "#5b21b6", "#c4b5fd", "#c45aff"), "lore": "Tecido com a sombra de uma lua que ninguém viu nascer.",
        "mod": {"crit": .06, "critdmg": .25}, "ctx": {"pvm": {"bleed": .15}, "pvp": {"disrupt": .2}}, "res": {"crit": .04}},
    "medalha_eclipse": {
        "label": "Medalha do Eclipse", "kind": "amuleto", "shape": 2, "element": "sombra", "build": "arcano",
        "colors": ("#0f0a1a", "#3b0764", "#e9d5ff", "#c45aff"), "lore": "Quando o sol some, ela brilha.",
        "mod": {"lifesteal": .04, "splash": 1.1}, "ctx": {"pve": {"echo": .1}, "pvp": {"lifesteal": .04}}, "res": {"lifesteal": .02}},
    # a Rocha: a guarda e o golpe devolvido
    "elmo_montanha": {
        "label": "Elmo da Montanha", "kind": "elmo", "shape": 1, "element": "rocha", "build": "tanque",
        "colors": ("#1c1917", "#57534e", "#d6d3d1", "#5ae2d2"), "lore": "Talhado de um pico inteiro; pesa como ele.",
        "mod": {"guard": .08, "hp": 1.1}, "ctx": {"pve": {"taunt": 1, "lives": 2}, "pvm": {"guard": .05}, "pvp": {"thorns": .12}},
        "res": {"guard": .04}},
    "bracadeiras_golem": {
        "label": "Braçadeiras do Golem", "kind": "luvas", "shape": 1, "element": "rocha", "build": "tanque",
        "colors": ("#1f2933", "#475569", "#94a3b8", "#5ae2d2"), "lore": "Arrancadas do Golem Colossal; devolvem cada pancada.",
        "mod": {"thorns": .12, "dmg": 1.06}, "ctx": {"pvm": {"thorns": .1}, "pvp": {"guard": .05}}, "res": {"thorns": .05}},
}


def of_kind(kind: str) -> list[str]:
    return [k for k, u in UNIQUES.items() if u["kind"] == kind]


def pick(kind: str, seed: int, element: str | None = None) -> str | None:
    """O único que cai para um item desse tipo: com `element` (o do lugar), o daquele elemento sai mais vezes; senão,
    pela semente."""
    pool = of_kind(kind)
    if not pool:
        return None
    home = [k for k in pool if UNIQUES[k]["element"] == element]
    if home and seed % 5 < 3:  # três em cinco, o do elemento do lugar
        return home[seed % len(home)]
    return pool[seed % len(pool)]


def scale(mod: dict, k: float) -> dict:
    """O efeito vezes `k` (o ancestral): a parte que passa do neutro."""
    if k == 1:
        return dict(mod)
    return {n: (1 + (v - 1) * k if n in MULT else round(v * k) if n in WHOLE else v * k) for n, v in mod.items()}


def mods(key: str, ancestral: bool, ctx: str | None, element: str | None) -> list[dict]:
    """O que o único muda neste contexto: o de sempre, o do contexto e, no bichinho do mesmo elemento, a ressonância."""
    u = UNIQUES[key]
    k = ANCESTRAL if ancestral else 1.0
    out = [scale(u["mod"], k)]
    if ctx in u["ctx"]:
        out.append(scale(u["ctx"][ctx], k))
    if element and element == u["element"]:
        out.append(scale(u["res"], k))
    return out


def describe(key: str, ancestral: bool, mod_text) -> dict:
    """O único para a página: o nome, a história, o elemento, o jeito e, em palavras, o efeito de sempre, o de cada
    contexto e a ressonância (`mod_text` é o `petgear.mod_text`)."""
    u = UNIQUES[key]
    k = ANCESTRAL if ancestral else 1.0
    return {"key": key, "label": u["label"] + (" ancestral" if ancestral else ""), "lore": u["lore"], "element": u["element"],
            "build": u["build"], "ancestral": ancestral, "always": mod_text(scale(u["mod"], k)),
            "contexts": [{"key": c, "label": CONTEXTS[c], "text": mod_text(scale(u["ctx"][c], k))} for c in CONTEXTS if c in u["ctx"]],
            "res": mod_text(scale(u["res"], k))}
