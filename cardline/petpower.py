"""Os poderes do bichinho: um por elemento, com o efeito na defesa dos lugares e o desenho na página (`PET_POWER_FX`,
no `app.js`), e os combos de quando dois bichinhos soltam o poder juntos, perto um do outro, no mesmo lugar.

- **O golpe de todo dia** também é do elemento (`BASIC`): cada acerto deixa um efeito pequeno (a Brasa chamusca, a
  Maré molha, a Folha às vezes enrosca, o Raio solta uma faísca no vizinho, a Sombra marca de leve, a Rocha lasca a
  casca). O poder é o grande.
- **O poder** é o golpe especial de antes (a inteligência dá a força e de quantos em quantos golpes ele sai), agora com
  o efeito do elemento, num estouro maior (`POWER_RADIUS`, `POWER_K`): a Labareda queima, a Onda empurra para trás e molha, o Cipó prende no chão, a Corrente salta de
  um monstrinho para outro, a Maldição marca (o marcado leva mais dano) e o Tremor atordoa e racha a casca. O
  bichinho sem elemento solta a Estrela, só o estouro.
- **O combo:** quando um solta o poder, os amigos do time que já estão com o poder pela metade e alcançam o mesmo
  ponto às vezes soltam junto (eles se chamam): sai em `COMBO_CHANCE` das vezes (desde 04/12/2026, o dono: o poder
  alterna entre o solo e o bombado; se o sorteio falha, o amigo guarda a garra e solta o dele depois, sozinho). Quem
  solta o poder a cada golpe está sempre pela metade. Dois ou mais juntos fazem o combo: um estouro maior, que soma a força dos dois,
  com o efeito do par de elementos (Vapor, Incêndio, Choque d'água, Eclipse...). Dois do mesmo elemento fazem a
  Ressonância (o efeito em dobro); o sem elemento faz a Estrela cadente com qualquer um.

Os efeitos (`fx`), todos medidos na defesa: `burn` (segundos, dano por segundo em fração do estouro), `slow` (segundos,
quanto tira da velocidade), `root` e `stun` (segundos parado; quem voa escapa do `root`), `vuln` (segundos, dano a mais
que leva), `crack` (segundos, o quanto sobra da casca), `push` (quanto volta no caminho), `pull` (junta todos no meio),
`chain` (em quantos o raio salta) e `bonus` (o estouro do combo a mais).
"""

from __future__ import annotations

from collections import Counter

from . import petsupport

POWERS = {
    "brasa": {"label": "Labareda", "text": "Explode em fogo: quem está em volta queima por uns segundos.", "fx": {"burn": (3.0, .3)}},
    "mare": {"label": "Onda", "text": "Empurra os monstrinhos para trás, e os molhados andam e batem mais devagar.",
             "fx": {"push": 8.0, "slow": (2.5, .35)}},
    "folha": {"label": "Cipó", "text": "Prende no chão por um instante (quem voa escapa).", "fx": {"root": 1.2}},
    "raio": {"label": "Corrente", "text": "O raio salta para até três monstrinhos perto.", "fx": {"chain": 3}},
    "sombra": {"label": "Maldição", "text": "Marca os monstrinhos: o marcado leva mais dano.", "fx": {"vuln": (4.0, .3)}},
    "rocha": {"label": "Tremor", "text": "Atordoa e racha a casca.", "fx": {"stun": .8, "crack": (3.0, .5)}},
    "neutro": {"label": "Estrela", "text": "Um estouro de luz em volta.", "fx": {}},
}

BASIC = {  # o golpe de todo dia, por elemento: o nome do que ele deixa e o efeito pequeno (`chance`: nem todo golpe)
    "brasa": {"label": "chamusca", "fx": {"burn": (2.0, .25)}},
    "mare": {"label": "molha", "fx": {"slow": (1.2, .2)}},
    "folha": {"label": "enrosca", "fx": {"root": .5}, "chance": .2},
    "raio": {"label": "faísca", "fx": {"chain": 1}},
    "sombra": {"label": "marca", "fx": {"vuln": (2.0, .12)}},
    "rocha": {"label": "lasca", "fx": {"crack": (2.0, .7)}},
    "neutro": {"label": "brilha", "fx": {}},
}
POWER_RADIUS, POWER_K, POWER_LONG = 9.0, 1.4, 1.3  # o poder: o alcance no caminho, a força do estouro e o tanto a mais que o efeito dura
BASIC_CHAIN = .4  # a faísca do golpe do Raio: a fração do golpe que pula para o vizinho

_PAIRS = {  # o par de elementos: o nome, o que faz e o efeito
    ("brasa", "mare"): ("Vapor", "A nuvem quente: todos em volta andam e batem mais devagar, e queimam.", {"slow": (3.0, .5), "burn": (3.0, .3)}),
    ("brasa", "folha"): ("Incêndio", "O fogo pega no mato e queima por mais tempo.", {"burn": (5.0, .45)}),
    ("brasa", "raio"): ("Plasma", "Uma explosão que dobra o estouro.", {"bonus": 1.0}),
    ("brasa", "sombra"): ("Fogo-fátuo", "Queima e amaldiçoa.", {"burn": (3.0, .3), "vuln": (4.0, .3)}),
    ("brasa", "rocha"): ("Magma", "A lava prende e queima.", {"root": 1.5, "burn": (3.0, .3)}),
    ("folha", "mare"): ("Pântano", "Atola: anda e bate bem mais devagar.", {"slow": (4.0, .65)}),
    ("folha", "raio"): ("Espinho elétrico", "Os cipós dão choque: prende e salta.", {"root": 1.2, "chain": 3}),
    ("folha", "sombra"): ("Espinheiro", "Prende e amaldiçoa.", {"root": 1.5, "vuln": (4.0, .35)}),
    ("folha", "rocha"): ("Muralha", "Raízes e pedra: prende por mais tempo.", {"root": 2.5}),
    ("mare", "raio"): ("Choque d'água", "A água leva o raio para todos em volta.", {"chain": 8, "stun": .6}),
    ("mare", "sombra"): ("Abismo", "Puxa para trás e amaldiçoa.", {"push": 14.0, "vuln": (3.0, .3)}),
    ("mare", "rocha"): ("Lamaçal", "Lama: andam e batem mais devagar, com a casca rachada.", {"slow": (3.0, .5), "crack": (4.0, .5)}),
    ("raio", "sombra"): ("Eclipse", "Escurece tudo: todos em volta atordoados.", {"stun": 1.4}),
    ("raio", "rocha"): ("Ímã", "Junta os monstrinhos num ponto e atordoa.", {"pull": True, "stun": .8}),
    ("rocha", "sombra"): ("Cripta", "Racha a casca e amaldiçoa.", {"crack": (4.0, .6), "vuln": (4.0, .4)}),
}
ELEMENTS = ("brasa", "folha", "rocha", "raio", "mare", "sombra")
COMBO_K = .6  # o estouro do combo: 60% da soma dos estouros de quem soltou junto
COMBO_CHANCE = .35  # quando há amigo pela metade e no alcance, a chance de ele soltar junto (o combo); sem ela, o poder sai solo
COMBO_RADIUS = 14.0  # o alcance do combo no caminho (o poder sozinho alcança `POWER_RADIUS`)
JOIN_REACH = 8.0  # o poder alcança mais longe que o golpe: quem está até aqui além do alcance solta junto


def basic(element: str | None) -> dict:
    """O golpe de todo dia de um elemento (o sem elemento só brilha)."""
    return BASIC.get(element or "neutro", BASIC["neutro"])


def power(element: str | None) -> dict:
    """O poder de um elemento (o sem elemento solta a Estrela)."""
    return POWERS.get(element or "neutro", POWERS["neutro"])


# o tempero do arcano: o efeito do segundo elemento entra no poder com esta fração, na defesa. Na arena vale menos
# (`petarena.SPICE` e `SPICE_EL`, desde 24/11/2026), porque o pedra-papel-tesoura dos arquétipos é mais sensível
SPICE = .5


def lean(talents: list[str]) -> str | None:
    """O arquétipo para onde ele pende: o que tem mais talentos e escolhas únicas (cada nível conta), só quando passa os
    outros dois. Sem nenhum, ou empatado, nenhum."""
    count = Counter(TALENTS.get(k, {}).get("build") or PATH_OF.get(k, (0, {}))[1].get("build") for k in talents)
    count.pop(None, None)
    ranked = count.most_common(2)
    return ranked[0][0] if ranked and (len(ranked) == 1 or ranked[0][1] > ranked[1][1]) else None


def spiced(element: str | None, second: str | None, k: float) -> dict:
    """O efeito do poder: o da natureza e, com `k` (o tempero do arcano), o do segundo elemento com essa fração (o tempo,
    o salto, o empurrão e o atordoar encolhem; a força do efeito fica). Onde os dois têm o mesmo efeito, vale o maior."""
    fx = dict(power(element)["fx"])
    if not k or not second or second == element or second not in POWERS:
        return fx
    for name, value in POWERS[second]["fx"].items():
        if isinstance(value, tuple):
            add = (round(value[0] * k, 2), value[1])
            fx[name] = max(fx[name], add) if name in fx else add
        elif name == "chain":
            if round(value * k):
                fx[name] = max(fx.get(name, 0), round(value * k))
        else:
            fx[name] = max(fx.get(name, 0.0), round(value * k, 2))
    return fx


def key(a: str | None, b: str | None) -> str:
    """O nome curto do combo de dois elementos, na ordem da roda: "brasa+mare", "raio+raio", "neutro+folha"."""
    a, b = a if a in ELEMENTS else "neutro", b if b in ELEMENTS else "neutro"
    order = ("neutro",) + ELEMENTS
    return "+".join(sorted((a, b), key=order.index))


def combo(a: str | None, b: str | None) -> dict:
    """O combo de dois elementos: o nome, o que faz e o efeito."""
    k = key(a, b)
    x, y = k.split("+")
    if x == y and x != "neutro":  # a Ressonância: o efeito do elemento em dobro
        fx: dict = {}
        for name, value in POWERS[x]["fx"].items():
            if isinstance(value, tuple):  # o dobro do tempo e metade a mais da força
                fx[name] = (value[0] * 2, min(.8, value[1] * 1.5))
            else:
                fx[name] = value if isinstance(value, bool) else value * 2
        return {"key": k, "label": f"Ressonância de {LABELS[x]}", "text": "Dois do mesmo elemento: o efeito em dobro.",
                "fx": fx | {"bonus": .5}}
    if "neutro" in (x, y):  # a Estrela cadente: o efeito do outro, e o estouro cresce
        other = y if x == "neutro" else x
        return {"key": k, "label": "Estrela cadente", "text": "A luz soma ao poder do outro: o estouro cresce.",
                "fx": dict(POWERS[other]["fx"]) | {"bonus": .5}}
    found = _PAIRS.get((x, y)) or _PAIRS.get((y, x))
    label, text, fx = found
    return {"key": k, "label": label, "text": text, "fx": dict(fx)}


# --- os talentos ----------------------------------------------------------------------------------
# A cada `TALENT_EVERY` níveis ele aprende um: o que muda na defesa (`mod`), o traço que gosta dele (o teimoso escolhe
# pelo gosto) e a marca que deixa no corpo (`petart`). Os do elemento deixam o golpe e o poder dele mais fortes.
TALENT_EVERY = 5
TALENTS = {
    "duplo": {"tier": "raro", "label": "Golpe duplo", "text": "Um golpe em cada cinco sai dobrado.", "trait": "valente", "mod": {"double": .2}, "mark": "pulseira"},
    "aguia": {"tier": "comum", "label": "Olho de águia", "text": "Alcança 30% mais longe.", "trait": "curioso", "mod": {"reach": 1.3}, "mark": "monoculo"},
    "certeiro": {"tier": "comum", "label": "Golpe certeiro", "text": "Dez pontos a mais de crítico.", "trait": "disciplinado", "mod": {"crit": .1}, "mark": "alvo"},
    "impeto": {"tier": "comum", "label": "Ímpeto", "text": "Bate 15% mais rápido, e o poder sai um golpe depois.", "trait": "arisco",
               "mod": {"rate": 1.15, "every": 1}, "mark": "riscos"},
    "foco": {"tier": "raro", "label": "Foco", "text": "O poder sai um golpe antes.", "trait": "sereno", "mod": {"every": -1}, "mark": "testa"},
    "pedra": {"tier": "comum", "label": "Pele de pedra", "text": "A lentidão em volta dele dobra (na defesa, só no movimento; na arena, no movimento e no ataque).", "trait": "dorminhoco", "mod": {"slow": 2.0}, "mark": "ombreiras"},
    "brilho": {"tier": "raro", "label": "Brilho", "text": "O poder bate 30% mais forte.", "trait": "mimado", "mod": {"splash": 1.3}, "mark": "estrela"},
    "fogo_vivo": {"tier": "epico", "label": "Fogo vivo", "element": "brasa", "text": "O fogo do golpe e do poder dura quase o dobro.", "mod": {"fx": 1.8}, "mark": "emblema"},
    "mare_cheia": {"tier": "epico", "label": "Maré cheia", "element": "mare", "text": "A água molha e empurra 60% mais.", "mod": {"fx": 1.6}, "mark": "emblema"},
    "raiz_funda": {"tier": "epico", "label": "Raiz funda", "element": "folha", "text": "O golpe enrosca o dobro de vezes, e o cipó prende mais.",
                   "mod": {"fx": 1.5, "basic_chance": .4}, "mark": "emblema"},
    "corrente_longa": {"tier": "epico", "label": "Corrente longa", "element": "raio", "text": "O raio salta em mais dois.", "mod": {"chain": 2}, "mark": "emblema"},
    "pavor": {"tier": "epico", "label": "Pavor", "element": "sombra", "text": "A marca dura 60% mais.", "mod": {"fx": 1.6}, "mark": "emblema"},
    "avalanche": {"tier": "epico", "label": "Avalanche", "element": "rocha", "text": "A rachadura e o tremor duram 60% mais.", "mod": {"fx": 1.6}, "mark": "emblema"},
    # os arquétipos (16/11/2026): o tanque aguenta e devolve, o golpe troca o poder pelo golpe comum, o arcano faz o contrário
    "espinhos": {"tier": "comum", "build": "tanque", "label": "Espinhos", "text": "Devolve 15% do dano que leva a quem bateu.", "trait": "valente",
                 "mod": {"thorns": .15}, "mark": "ombreiras"},
    "casca": {"tier": "comum", "build": "tanque", "label": "Casca grossa", "text": "Segura 10% de todo dano que leva.", "trait": "dorminhoco",
              "mod": {"guard": .1}, "mark": "ombreiras"},
    "vigor": {"tier": "comum", "build": "tanque", "label": "Vigor", "text": "10% mais vida, e as feridas fecham devagar.", "trait": "guloso",
              "mod": {"hp": 1.1, "regen": .002}, "mark": "ombreiras"},
    "gelo": {"tier": "raro", "build": "tanque", "label": "Pele gelada", "text": "Quem bate nele anda 20% mais devagar e bate mais devagar, por um tempo.", "trait": "sereno",
             "mod": {"chill": .2}, "mark": "ombreiras"},
    "provocar": {"tier": "raro", "build": "tanque", "label": "Provocação", "text": "Os monstrinhos e os rivais vão nele primeiro, e ele segura 5% do dano.",
                 "trait": "valente", "mod": {"taunt": 1, "guard": .05}, "mark": "ombreiras"},
    "firme": {"tier": "comum", "build": "golpe", "label": "Golpe firme", "text": "O golpe comum sai 25% mais forte e às vezes quebra a concentração de quem leva (tira garra); o poder sai 20% mais fraco.",
              "trait": "disciplinado", "mod": {"dmg": 1.25, "splash": .8, "disrupt": .2}, "mark": "alvo"},
    "sangria": {"tier": "raro", "build": "golpe", "label": "Sangria", "text": "O golpe comum deixa uma ferida que sangra 25% dele em três segundos.",
                "trait": "arisco", "mod": {"bleed": .25}, "mark": "riscos"},
    "letal": {"tier": "raro", "build": "golpe", "label": "Golpe letal", "text": "O crítico bate 50% a mais.", "trait": "disciplinado",
              "mod": {"critdmg": .5}, "mark": "alvo"},
    "canalizar": {"tier": "comum", "build": "arcano", "label": "Canalizar", "text": "O poder sai 35% mais forte; o golpe comum, 20% mais fraco.",
                  "trait": "sereno", "mod": {"splash": 1.35, "dmg": .8}, "mark": "testa"},
    "vastidao": {"tier": "comum", "build": "arcano", "label": "Vastidão", "text": "O poder estoura 30% mais longe.", "trait": "curioso",
                 "mod": {"radius": 1.3}, "mark": "estrela"},
    "eco_arcano": {"tier": "raro", "build": "arcano", "label": "Eco arcano", "text": "Um poder em cada quatro se repete, com metade da força.",
                   "trait": "curioso", "mod": {"echo": .25}, "mark": "testa"},
    # a Ponta da Lança (11/12/2026, o dono: "calibre criando ou substituindo um talento do golpe que ajude ele a virar"): a
    # regra dos Óculos do Grifo (o crítico que atravessa a defesa, a guarda e os espinhos) na árvore do golpe, no lugar da
    # Mira de longe (o golpe mais forte na ponta do alcance), que nenhum bichinho escolheu. É a resposta do golpe ao tanque:
    # o crítico acha a fresta da casca e não leva os espinhos inteiros. O grau V atravessa 58%, abaixo dos 60% dos Óculos (o
    # lendário segue a fresta maior). Era 50% (11/12), medido só na maré; nos seis elementos, o tanque ainda vencia o golpe em
    # 85% no 400, e com 58%, em 76% (11/12, a seção 13). A medida: docs/bichinho-motor-unico.md, seções 12 e 13
    "ponta_lanca": {"tier": "raro", "build": "golpe", "label": "Ponta da Lança", "text": "O crítico acha a fresta: atravessa parte da defesa, da guarda e dos espinhos de quem leva. Não soma com outra fresta: vale a maior.",
                   "trait": "curioso", "mod": {"pierce": .2636}, "mark": "alvo", "tree_only": True},
    "ritmo_caca": {"tier": "raro", "build": "golpe", "label": "Ritmo de Caça", "text": "Acertos seguidos no mesmo alvo acumulam chance de Golpe Duplo, até três vezes. O duplo ou a troca de alvo reiniciam a sequência.",
                  "trait": "arisco", "mod": {"hunt_streak": .025}, "mark": "riscos", "tree_only": True},
    "talho_rapido": {"tier": "raro", "build": "golpe", "label": "Talho Rápido", "text": "Um crítico adianta parte da sua Sangria e encurta a ferida na mesma proporção.",
                     "trait": "disciplinado", "mod": {"bleed_cashout": .15}, "mark": "riscos", "tree_only": True},
    "aparo": {"tier": "raro", "build": "tanque", "label": "Aparo", "text": "Sobreviver a uma pancada forte prepara o próximo golpe. O reforço tem um limite ligado ao dano do seu golpe.",
              "trait": "valente", "mod": {"riposte": .15}, "mark": "ombreiras", "tree_only": True},
    "guarda_arcana": {"tier": "raro", "build": "tanque", "label": "Guarda Arcana", "text": "Segura mais dano de poderes diretos, mas deixa passar mais dano nos golpes comuns.",
                     "trait": "sereno", "mod": {"spell_guard": .06}, "mark": "ombreiras", "tree_only": True},
    "retomada": {"tier": "raro", "build": "tanque", "label": "Retomada", "text": "Ao sair de um atordoamento ou raiz, recupera parte da vida perdida durante o controle.",
                 "trait": "disciplinado", "mod": {"recover_control": .14}, "mark": "ombreiras", "tree_only": True},
    "selo_arcano": {"tier": "raro", "build": "arcano", "label": "Selo Arcano", "text": "O segundo poder seguido no mesmo alvo principal tem um impacto mais forte. A marca se desfaz ao reforçar o acerto.",
                    "trait": "disciplinado", "mod": {"spell_mark": .12}, "mark": "testa", "tree_only": True},
    "transbordo": {"tier": "raro", "build": "arcano", "label": "Transbordo", "text": "Quando o poder derruba o alvo principal, parte do dano que sobrou passa para outro inimigo atingido pelo mesmo estouro.",
                   "trait": "curioso", "mod": {"overflow_spell": .20}, "mark": "estrela", "tree_only": True},
    "alento_arcano": {"tier": "raro", "build": "arcano", "label": "Alento Arcano", "text": "Converte parte do dano direto do poder no alvo principal em cura própria, nas lutas em que ele pode se ferir.",
                      "trait": "sereno", "mod": {"spell_heal": .06}, "mark": "testa", "tree_only": True},
    # a Fresta Arcana (11/12/2026, o dono: "acho que arcano tá com talentos a menos"; "pode criar o novo talento"): o décimo do
    # arcano, a irmã da Ponta da Lança no poder. A guarda (a Casca, o Provocar, a Guarda arcana) é a defesa do tanque contra o
    # poder; a fresta atravessa parte dela, então pesa contra o tanque e quase nada contra quem não tem guarda. Só na arena (os
    # monstrinhos da defesa não têm guarda contra o poder; a Reunião fica fora, como a Lança). O grau V atravessa 35%. A
    # medida: docs/bichinho-motor-unico.md, seção 13
    "fresta_arcana": {"tier": "raro", "build": "arcano", "label": "Fresta Arcana", "text": "O poder acha a fresta: atravessa parte da guarda de quem leva, na Arena.",
                      "trait": "disciplinado", "mod": {"spell_pierce": .1591}, "mark": "estrela", "tree_only": True},
}
for _key, (_mod, _label, _text) in petsupport.TALENTS.items():
    TALENTS[_key] = {"tier": "raro", "build": "suporte", "label": _label, "text": _text,
                     "trait": "carinhoso", "mod": {_mod: 1}, "mark": "estrela", "tree_only": True}

BUILDS = {"suporte": "Suporte", "tanque": "Tanque", "golpe": "Golpe", "arcano": "Arcano"}  # os arquétipos: o que cada talento, escolha e efeito puxa
for _k in ("duplo", "certeiro", "impeto"):
    TALENTS[_k]["build"] = "golpe"
for _k in ("foco", "brilho"):
    TALENTS[_k]["build"] = "arcano"
TALENTS["pedra"]["build"] = "tanque"
TALENTS["aguia"]["build"] = "golpe"
for _k, _t in TALENTS.items():  # os do elemento esticam o efeito do poder: arcanos
    if _t.get("element"):
        _t["build"] = "arcano"
TALENT_RANKS = 3  # um talento pode voltar na oferta e subir de nível (I, II, III)
RANK_K = (1.0, .6, .4)  # o quanto cada nível a mais rende do efeito (o II rende 60% do I; o III, 40%)
ROMAN = ("", "I", "II", "III", "IV", "V")

# --- as escolhas únicas -----------------------------------------------------------------------------
# A cada dez níveis, três caminhos para ele: o dono escolhe um, e os outros dois não voltam nunca mais (para esse
# bichinho). É o que dá peso à escolha: o talento comum pode voltar e subir; a escolha única marca quem ele é.
PATHS = {
    10: {"label": "O jeito de lutar", "options": {
        "furia": {"label": "Fúria", "text": "O golpe sai 25% mais forte, mas alcança 10% menos.", "mod": {"dmg": 1.25, "reach": .9}},
        "guarda": {"label": "Guarda", "build": "tanque", "text": "Segura 5% do dano, quem bate anda e bate mais devagar, a lentidão em volta cresce 60% (na defesa, só no movimento; na arena, no movimento e no ataque) e a casa ganha três vidas.",
                   "mod": {"slow": 1.6, "lives": 3, "guard": .05, "chill": .1}},
        "arcano": {"label": "Arcano", "text": "O poder sai dois golpes antes, mas o golpe bate 15% menos.", "mod": {"every": -2, "dmg": .85}}}},
    20: {"label": "O despertar do poder", "options": {
        "estouro": {"label": "Estouro", "text": "O poder bate 60% mais forte.", "mod": {"splash": 1.6}},
        "eco": {"label": "Eco do elemento", "text": "O efeito do elemento dura o dobro.", "mod": {"fx": 2.0}},
        "cadencia": {"label": "Cadência", "text": "Bate 25% mais rápido, e o poder sai um golpe depois.", "mod": {"rate": 1.25, "every": 1}}}},
    30: {"label": "O instinto", "options": {
        "cacador": {"label": "Caçador", "text": "Quinze pontos a mais de crítico, um golpe em dez sai dobrado e o golpe quebra a concentração do outro às vezes.", "mod": {"crit": .15, "double": .1, "disrupt": .15}},
        "vidente": {"label": "Vidente", "build": "arcano", "text": "O poder estoura 40% mais longe e o efeito do elemento dura 50% mais.", "mod": {"radius": 1.4, "fx": 1.5}},
        "colosso": {"label": "Colosso", "build": "tanque", "text": "12% mais vida, devolve 6% do dano que leva e seis vidas a mais no Primeiro Ovo.",
                    "mod": {"lives": 6, "hp": 1.12, "thorns": .06}}}},
    40: {"label": "A lenda", "options": {
        "fenix": {"label": "Fênix", "text": "O golpe e o poder saem 20% mais fortes.", "mod": {"dmg": 1.2, "splash": 1.2}},
        "ampulheta": {"label": "Ampulheta", "text": "Bate 20% mais rápido, e o poder sai um golpe antes.", "mod": {"rate": 1.2, "every": -1}},
        "tita": {"label": "Titã", "build": "tanque", "text": "Segura 7% do dano, 8% mais vida, cinco vidas a mais no Primeiro Ovo e a lentidão em volta cresce 50% (na defesa, só no movimento; na arena, no movimento e no ataque).",
                 "mod": {"lives": 5, "slow": 1.5, "guard": .07, "hp": 1.08}}}},
    50: {"label": "A ascensão", "options": {
        "sol": {"label": "Sol", "text": "O golpe sai 30% mais forte.", "mod": {"dmg": 1.3}},
        "lua": {"label": "Lua", "text": "O poder bate 50% mais forte, e o efeito do elemento dura 50% mais.", "mod": {"splash": 1.5, "fx": 1.5}},
        "estrela": {"label": "Estrela-guia", "text": "Vinte pontos a mais de crítico.", "mod": {"crit": .2}}}},
    60: {"label": "O mito", "options": {
        "dragao": {"label": "Dragão", "text": "O golpe sai 25% mais forte, e o efeito do elemento dura 30% mais.", "mod": {"dmg": 1.25, "fx": 1.3}},
        "oraculo": {"label": "Oráculo", "text": "O poder sai dois golpes antes.", "mod": {"every": -2}},
        "montanha": {"label": "Montanha", "build": "tanque", "text": "Segura 8% do dano, devolve 8%, 10% mais vida, oito vidas a mais no Primeiro Ovo e a lentidão em volta dobra (na defesa, só no movimento; na arena, no movimento e no ataque).",
                     "mod": {"lives": 8, "slow": 2.0, "guard": .08, "thorns": .08, "hp": 1.1}}}},
}
for _level, _options in petsupport.PATHS.items():
    for _key, (_mod, _label, _text) in _options.items():
        PATHS[_level]["options"][_key] = {"build": "suporte", "label": _label, "text": _text, "mod": {_mod: 1}}

# as escolhas que saíram da oferta, mas continuam valendo em quem já tinha escolhido (o nível e o que fazem)
LEGACY_PATHS = {30: {"sentinela": {"label": "Sentinela", "build": "golpe", "text": "Alcança 40% mais longe.", "mod": {"reach": 1.4}}}}
for _tier, _keys in {"golpe": ("furia", "cadencia", "cacador", "fenix", "sol", "estrela", "dragao"),
                     "arcano": ("arcano", "estouro", "eco", "ampulheta", "lua", "oraculo")}.items():  # o arquétipo de cada escolha de antes
    for _m in PATHS.values():
        for _k in _keys:
            if _k in _m["options"]:
                _m["options"][_k]["build"] = _tier
PATH_OF = {k: (level, spec) for level, m in PATHS.items() for k, spec in (m["options"] | LEGACY_PATHS.get(level, {})).items()}  # a escolha e o nível dela


NO_MOD = {"double": 0.0, "reach": 1.0, "crit": 0.0, "rate": 1.0, "every": 0, "slow": 1.0, "splash": 1.0, "fx": 1.0, "chain": 0, "basic_chance": 0.0,
          "dmg": 1.0, "lives": 0,
          # os de 16/11/2026: o tanque (a guarda, os espinhos, o gelo em quem bate, a vida, a regeneração, a provocação), o golpe
          # (a sangria, o crítico mais forte) e o arcano (o estouro maior, o eco), e o roubo de vida das relíquias
          "guard": 0.0, "thorns": 0.0, "chill": 0.0, "hp": 1.0, "regen": 0.0, "taunt": 0.0, "bleed": 0.0, "critdmg": 0.0, "radius": 1.0,
          "echo": 0.0, "lifesteal": 0.0, "disrupt": 0.0,
          "hunt_streak": 0.0, "bleed_cashout": 0.0, "riposte": 0.0, "spell_guard": 0.0,
          "recover_control": 0.0, "spell_mark": 0.0, "overflow_spell": 0.0, "spell_heal": 0.0, "focused_spell": 0.0, "spell_pierce": 0.0,
          # as regras dos lendários de 02/12/2026 (petunique, o dono: "itens que mudem a forma de jogar"): o crítico que
          # atravessa a defesa e a guarda (desde 11/12/2026, também a Ponta da Lança da árvore do golpe; a maior vale, não
          # somam), o poder que acerta crítico, o reflexo do poder (os espinhos dele) e as forças que contam como outras (a
          # defesa no golpe, a velocidade na defesa e no poder), e o poder de longe (mais forte na ponta do alcance, mais
          # fraco colado; a mesma conta valia no golpe pela Mira de longe da árvore, que saiu em 11/12/2026)
          "pierce": 0.0, "spell_crit": 0.0, "reflect": 0.0, "def_dmg": 0.0, "vel_armor": 0.0, "vel_spell": 0.0, "far_spell": 0.0}
NO_MOD.update(dict.fromkeys(petsupport.MODS, 0))
# o protótipo da revisão dos talentos (docs/bichinho-talentos-v2.md; `petskills.enable` liga): a pressa e o longe que não
# passam pela potência da arena, as faixas pessoais (o crítico e o alcance) e as pedras-chave. Sem o protótipo, ficam neutros
NO_MOD.update(haste=1.0, far=1.0, crit_band=0.0, reach_band=0.0, atirador=0.0, caster=0.0)
# a potência inteira dos talentos de identidade (o V5 da rodada 3, só a régua: `petskills.enable(("identidade",))`): o golpe do
# Firme, o poder do Canalizar e a vida do Vigor multiplicam fora da potência da arena. Sem a régua, 1 (nada muda)
NO_MOD.update(dmg_id=1.0, splash_id=1.0, hp_id=1.0)
# os alvos a mais do poder (a Vastidão da v2, o dono, 16/12/2026: "soma alvos de verdade, não só raio"); sem a v2, 0
NO_MOD.update(spread=0.0)
V2: dict = {}  # as regras do protótipo ligadas nesta rodada (vazio: o jogo de hoje)
TREE_COMBAT_MODS = petsupport.MODS + ("hunt_streak", "bleed_cashout", "riposte", "spell_guard", "recover_control",
                    "spell_mark", "overflow_spell", "spell_heal", "focused_spell", "spell_pierce")
ITEM_RULES = ("pierce", "spell_crit", "reflect", "def_dmg", "vel_armor", "vel_spell", "far_spell")  # as regras dos lendários (a fresta também na Ponta da Lança)
TAKE_MAX = ("basic_chance", "pierce")  # os que não somam: vale a maior fonte (a Raiz funda; a fresta do crítico, 11/12/2026)
COMBAT_MODS = TREE_COMBAT_MODS + ITEM_RULES + ("crit_band", "atirador", "caster", "spread")  # o que vai do kit para o lutador, na defesa e na arena
MULT = ("reach", "rate", "slow", "splash", "fx", "dmg", "hp", "radius", "haste", "far", "dmg_id", "splash_id", "hp_id")  # os que multiplicam; o resto soma
CAPS = {"guard": .6, "thorns": .6, "chill": .6, "echo": .6, "lifesteal": .3, "taunt": 1.0, "disrupt": .5}  # o teto dos que somam


def mods(talents: list[str], extra: list[dict] | None = None, caps: bool = True) -> dict:
    """O que os talentos aprendidos (cada nível a mais rende menos, `RANK_K`), as escolhas únicas (as chaves de
    `PATH_OF`, na mesma lista) e, em `extra`, os efeitos únicos do equipamento somam ou multiplicam na defesa. Sem `caps`
    (a arena, desde 30/11/2026), os que somam não param em `CAPS`."""
    out, seen = dict(NO_MOD), Counter()
    specs = []
    for key in talents:
        seen[key] += 1
        if seen[key] > TALENT_RANKS:  # a cópia além do III (de antes da trava, 19/11/2026) não soma
            continue
        k = RANK_K[seen[key] - 1]
        spec = TALENTS.get(key, {}).get("mod") or PATH_OF.get(key, (0, {}))[1].get("mod") or {}
        specs.append((spec, k))
    specs += [(spec, 1.0) for spec in extra or []]
    for spec, k in specs:
        for name, value in spec.items():
            if name in MULT:
                out[name] *= value ** k
            elif name in TAKE_MAX:
                out[name] = max(out[name], value * k if name == "pierce" else value)
            elif name in ("every", "chain", "lives"):
                out[name] += round(value * k) if k < 1 else value
            else:
                out[name] += value * k
    for name, top in CAPS.items() if caps else ():
        out[name] = min(top, out[name])
    return out


# a garra do poder (30/11/2026, o dono: "os bichinhos chegando no teto de 2 golpes não deveria acontecer se não for
# arcano; não tá baixa a garra necessária? ou não precisa penalizar a garra em algum talento?"): cada golpe dá uma garra,
# e o poder custa GARRA, ou GARRA_ARCANO na trilha do arcano; os talentos e as escolhas mexem (o Foco, o Arcano, a
# Ampulheta e o Oráculo adiantam; o Ímpeto e a Cadência atrasam). A inteligência deixa o poder mais forte, não mais
# frequente. A medida: docs/bichinho-arena-tetos.md, seção 12, e scripts/bichinho_garra.py
GARRA, GARRA_ARCANO = 8, 6
GARRA_OVER = 1.1  # um poder por golpe é o mais que dá: cada golpe que os talentos ainda adiantariam vira tanto de força do poder
# a garra no ritmo do centro (a garra A, 11/12/2026, o dono: "ok pra b"; docs/bichinho-garra-relogio.md): cada golpe enche a
# garra o tanto do ritmo do centro (o de quem tem a velocidade igual à média das próprias forças) ÷ o ritmo dele. Quem bate
# mais rápido que o centro enche menos por golpe e quem bate mais devagar, mais: o poder sai no ritmo do centro para todos, e
# a velocidade deixa de soltar mais poderes (ela fica com o golpe). Quem já solta um poder por golpe transforma a sobra
# inteira em força do poder (o piso inteiro). Desligada (`False`), é a garra de antes: um ponto por golpe (a régua compara)
GARRA_CENTRO = True


def centered(stats: dict) -> dict:
    """As forças com a velocidade na média delas: o centro, de onde sai o ritmo da garra (`GARRA_CENTRO`)."""
    return stats | {"velocidade": sum(stats.values()) / max(1, len(stats))}


def garra_gain(pace: float, center: float, every: int) -> tuple[float, float]:
    """O quanto cada golpe enche da garra (o ritmo do centro ÷ o do bichinho) e a força a mais do poder de quem já solta um
    por golpe (a sobra do piso). Com `GARRA_CENTRO` desligada, um ponto por golpe e nada a mais."""
    if not GARRA_CENTRO or pace <= 0:
        return 1.0, 1.0
    gain = center / pace
    return gain, max(1.0, gain / max(1, every))


def record_charge(track: list[list], at: float, charge: float, cost: int, before: float | None = None) -> None:
    """Guarda só mudanças na fração da garra e, quando gasta, a fração antes de soltar o poder."""
    at = round(at, 1)
    fill = round(max(0.0, min(1.0, charge / cost)), 3)
    spent = round(min(1.0, before / cost), 3) if before is not None else 0.0
    if track and track[-1][0] == at:
        last = track.pop()
        if len(last) == 3:
            spent = max(spent, last[2])
    if spent > fill:
        track.append([at, fill, spent])
    elif not track or track[-1][1] != fill:
        track.append([at, fill])


def garra(arcane: bool, every: float, mood: float = 0.0) -> tuple[int, float]:
    """A cada quantos golpes sai o poder e o quanto ele fica mais forte: o preço da trilha (`GARRA` ou `GARRA_ARCANO`) mais
    o que os talentos, as escolhas e os itens mexem (`every`) e menos o humor que adianta (`mood`). Abaixo de um golpe, o
    que sobra vira força (`GARRA_OVER` por golpe) e não se perde."""
    raw = (GARRA_ARCANO if arcane else GARRA) + every - mood
    return max(1, round(raw)), GARRA_OVER ** max(0.0, 1 - raw)


CRIT_BANDS = ((50, 1), (60, 10), (70, 30), (80, 50), (90, 70), (100, 100))  # o crítico do golpe (pedido do dono, 23/11/2026): até
# quanto de efetivo vai cada faixa, em pontos, e quanto bruto custa cada ponto dela. Até 50% vale um por um; de 60% para cima
# é para poucos (300% de bruto dão 65%), e 100% é praticamente impossível. A medida: docs/bichinho-sugestoes/critico-curva.md


SLOW_BANDS = CRIT_BANDS  # a lentidão em volta, na defesa (10/12/2026, a sugestão #53): a mesma forma do crítico no lugar do
# teto duro de 50%, que 4 de 9 bichinhos de nível 30+ já tinham alcançado. Até 50% vale um por um; 100% (o monstrinho parado)
# é praticamente impossível. A medida: docs/bichinho-sugestoes/53-curvas.md


def band(raw: float, bands: tuple = CRIT_BANDS, unit: float = 100, shift: float = 0.0) -> float:
    """O efetivo de um bruto pelas faixas: cada faixa vai até `top` pontos e custa `cost` pontos do bruto por ponto. É a
    curva de tudo o que cresce com as forças e não pode crescer sem fim (o crítico, a lentidão, o ritmo, o alcance): nada de
    teto duro, cada ponto a mais custa mais. `unit` diz quantos pontos vale um do bruto: 100 na fração (o crítico em pontos
    de porcentagem), 1 no que já tem unidade (os golpes por segundo, o alcance)."""
    if shift:  # a faixa pessoal (o protótipo da revisão dos talentos): o talento empurra os topos da faixa só para quem investe
        bands = tuple((top + shift, cost) for top, cost in bands)
    pts, left, low = 0.0, max(0.0, raw) * unit, 0
    for top, cost in bands:
        span = (top - low) * cost
        if left <= span:
            return (pts + left / cost) / unit
        pts, left, low = top, left - span, top
    return pts / unit


# O ritmo e o alcance pelo foco (10/12/2026, a sugestão #53 e o relato da arena do dono: "quem investe em velocidade de forma
# significativa e tem status precisa ter velocidade bem maior que quem não investe"; o ritmo de antes "não deveria ser
# atingível mesmo com talento e muito status"). Os itens somam em todas as forças, então a velocidade e a destreza cresciam
# com o nível e os itens de todo mundo: quem nunca treinou velocidade chegava a 23 golpes por segundo e alcançava a tela
# inteira. Até a média das forças chegar a `FOCUS_MEAN`, nada muda; dali em diante, o ritmo é o de hoje vezes
# `FOCUS_MEAN` ÷ a média (`focus_k`), e o alcance e os passos contam a força nessa mesma conta: vale a parte da força na
# média (o foco da build), não o tamanho dela. A medida: `scripts/bichinho_curvas.py faixas`
FOCUS_MEAN = 400.0
# as faixas do ritmo, depois dos talentos (o talento conta inteiro até a dobra): cada faixa vai até `top` golpes por segundo e
# custa `cost` de bruto por golpe. O teto, 5 (um golpe por passo da luta), pede 15,5 de bruto, três vezes o golpe veloz com
# os talentos de ritmo. O que as faixas tiram do ritmo não se perde: vira força no golpe e no poder (`cadence`), como a garra
# que passa de um por golpe (`GARRA_OVER`). Assim o golpe veloz segue rendendo, com os golpes que a animação acompanha
RATE_BANDS = ((4.0, 1), (4.5, 3), (5.0, 20))
# o alcance, na medida de cada tela: na arena, a areia tem 100 de largura e os rivais começam a 76 um do outro; na defesa, os
# monstrinhos aparecem a 100 do meio. O teto fica longe da borda nos dois
REACH_BANDS = {"arena": ((32.0, 1), (40.0, 2), (45.0, 16)), "defesa": ((30.0, 1), (40.0, 2), (50.0, 4), (55.0, 16))}


def focus_k(stats: dict) -> float:
    """O quanto o ritmo e a força do ritmo, do alcance e dos passos contam (`FOCUS_MEAN`): 1 até a média das forças chegar a
    `FOCUS_MEAN`; depois, `FOCUS_MEAN` ÷ a média."""
    mean = sum(stats.values()) / max(1, len(stats))
    return min(1.0, FOCUS_MEAN / mean) if mean > 0 else 1.0


def focus(stats: dict, key: str) -> float:
    """A força `key` que o alcance e os passos contam: ela mesma até a média `FOCUS_MEAN`; depois, a parte dela na média
    vezes `FOCUS_MEAN`."""
    return stats[key] * focus_k(stats)


def rate(raw: float) -> float:
    """Os golpes por segundo que valem na luta, pelas faixas de `RATE_BANDS`."""
    return band(raw, RATE_BANDS, 1)


def cadence(raw: float) -> tuple[float, float]:
    """Os golpes por segundo e o quanto cada golpe (e o poder) fica mais forte com o ritmo que as faixas tiraram."""
    eff = rate(raw)
    return eff, (raw / eff if eff > 0 else 1.0)


def reach(raw: float, screen: str, shift: float = 0.0) -> float:
    """O alcance que vale na luta, pelas faixas da tela (`REACH_BANDS`: `arena` ou `defesa`)."""
    return band(raw, REACH_BANDS[screen], 1, shift)


def crit(raw: float, shift: float = 0.0) -> float:
    """O crítico que vale na luta (fração) a partir do bruto (a destreza, os talentos, os itens e o humor somados), pelas
    faixas de `CRIT_BANDS`: no lugar do teto duro de 50%, cada ponto a mais custa mais."""
    return band(raw, CRIT_BANDS, 100, shift)


def slow(raw: float) -> float:
    """A lentidão em volta dele na defesa (fração) a partir do bruto (a defesa, os talentos e o humor), pelas faixas de
    `SLOW_BANDS`."""
    return band(raw, SLOW_BANDS)


def crit_cost(raw: float) -> int:
    """Quanto bruto custa o próximo ponto de crítico efetivo, para a Ficha dizer em que faixa ele está."""
    eff = crit(raw) * 100
    return next((cost for top, cost in CRIT_BANDS if eff < top - 1e-9), CRIT_BANDS[-1][1])


def _pct(x: float) -> str:
    """Um número de porcentagem como a página lê: inteiro quando dá, uma casa quando não."""
    x = round(x, 1)
    return str(int(x)) if x == int(x) else str(x).replace(".", ",")


def _phrases(vals: dict[str, float]) -> list[str]:
    """O efeito dito em palavras. `vals` traz, de cada coisa que mudou, a razão (as que multiplicam, `MULT`) ou o valor que
    soma. As frases dizem o que o número muda, para o jogador ler o que o nível dele rende."""
    out = []
    for name, v in vals.items():
        up = v - 1 if name in MULT else v
        if abs(up) < 1e-9:
            continue
        pc = _pct(abs(up) * 100)
        more = up > 0
        out.append({
            "reach": f"o alcance fica {pc}% {'maior' if more else 'menor'}", "rate": f"bate {pc}% {'mais rápido' if more else 'mais devagar'}",
            "slow": f"a lentidão em volta fica {pc}% {'maior' if more else 'menor'} (na defesa, só no movimento; na arena, no movimento e no ataque)", "splash": f"o poder sai {pc}% {'mais forte' if more else 'mais fraco'}",
            "fx": f"o efeito do elemento dura {pc}% {'mais' if more else 'menos'}", "dmg": f"o golpe comum sai {pc}% {'mais forte' if more else 'mais fraco'}",
            "hp": f"{pc}% {'mais' if more else 'menos'} de vida", "radius": f"o poder estoura {pc}% {'mais longe' if more else 'mais perto'}",
            "crit": f"{'+' if more else '-'}{pc} pontos de crítico", "critdmg": f"o crítico bate {pc}% {'a mais' if more else 'a menos'}",
            "double": f"{pc}% dos golpes saem dobrados", "echo": f"{pc}% dos poderes se repetem", "guard": f"segura {pc}% do dano",
            "thorns": f"devolve {pc}% do dano", "chill": f"quem bate anda {pc}% mais devagar e bate mais devagar", "regen": f"cura {pc}% da vida por segundo",
            "bleed": f"a ferida sangra {pc}% do golpe", "disrupt": f"{pc}% de chance de quebrar a concentração", "basic_chance": f"{pc}% de chance de enroscar",
            "taunt": "chama os inimigos para ele",
            "pierce": f"o crítico atravessa {pc}% da defesa, da guarda e dos espinhos",
            "spell_crit": f"o poder também acerta crítico, com {pc}% da chance do golpe",
            "reflect": f"devolve {pc}% do poder a quem soltou",
            "def_dmg": f"{pc}% da defesa conta como força no golpe",
            "vel_armor": f"{pc}% da velocidade conta como defesa",
            "vel_spell": f"{pc}% da velocidade conta como inteligência no poder",
            "far_spell": f"o poder bate até {pc}% mais forte na ponta do alcance (e mais fraco colado)",
            "hunt_streak": f"{pc} pontos de chance de duplo por acerto na sequência",
            "bleed_cashout": f"antecipa {pc}% da ferida restante",
            "riposte": f"reserva {pc}% da pancada para o revide",
            "spell_guard": f"segura mais {pc}% do poder direto",
            "recover_control": f"recupera {pc}% da vida perdida durante o controle",
            "spell_mark": f"o segundo impacto bate {pc}% mais forte",
            "overflow_spell": f"redireciona {pc}% do dano excedente",
            "spell_heal": f"converte {pc}% do dano direto em cura",
            "spell_pierce": f"o poder atravessa {pc}% da guarda",
            "focused_spell": f"o alvo principal recebe {pc}% mais dano direto do poder",
            "every": f"o poder sai {abs(round(v))} {'golpe' if abs(round(v)) == 1 else 'golpes'} {'antes' if v < 0 else 'depois'}",
            "chain": f"o raio salta em mais {round(v)}",
        }.get(name, ""))
    return [x for x in out if x]


def rank_effect(key: str, rank: int) -> dict:
    """O que o talento `key` rende no nível `rank` (I, II, III), para a Ficha: o total (`total`) e o que o nível acrescentou
    sobre o de antes (`gain`, só do II em diante). Sai de `mods`, a mesma conta da luta, então o texto nunca mente: o II rende
    60% do I e o III, 40% (`RANK_K`)."""
    spec = TALENTS.get(key, {}).get("mod") or {}
    now = mods([key] * rank)
    total = {n: now[n] for n in spec}
    gain = None
    if rank > 1:
        was = mods([key] * (rank - 1))
        gain = {n: (now[n] / was[n] if n in MULT else now[n] - was[n]) for n in spec}
    return {"total": "; ".join(_phrases(total)), "gain": ("; ".join(_phrases(gain)) or "nada a mais") if gain is not None else None}



def rank(talents: list[str], key: str) -> int:
    """Em que nível ele já tem o talento (0: ainda não tem)."""
    return min(TALENT_RANKS, talents.count(key))


def offer(seed: int, element: str | None, level: int, learned: list[str], offered: list[str] = (), redo: int = 0) -> list[str]:
    """Os talentos que ele pode aprender neste nível: o do elemento dele (se ainda não está no nível máximo) e dois dos
    outros, sorteados pela semente e pelo nível (abrir de novo dá o mesmo). O que ele já tem pode voltar, para subir de
    nível; o que já está numa oferta esperando, não. `redo` é quantas vezes ele refez os talentos: cada vez, um sorteio
    novo."""
    import random
    rng = random.Random(f"{seed}:talento:{level}" + (f":refazer{redo}" if redo else ""))
    open_ = lambda k: rank(list(learned), k) < TALENT_RANKS and k not in offered  # noqa: E731
    mine = [k for k, t in TALENTS.items() if t.get("element") == element and open_(k) and not t.get("tree_only")]
    rest = [k for k, t in TALENTS.items() if not t.get("element") and open_(k) and not t.get("tree_only")]
    rng.shuffle(rest)
    return (mine[:1] + rest)[:3] if mine else rest[:3]


def preferred(options: list[str], traits: dict[str, float], seed: int) -> str:
    """O que ele escolhe sozinho: o talento do traço mais forte dele (o do elemento vale metade)."""
    import random
    rng = random.Random(f"{seed}:gosto-talento")
    return max(options, key=lambda k: (traits.get(TALENTS[k].get("trait", ""), .5), rng.random()))


LABELS = {"brasa": "Brasa", "folha": "Folha", "rocha": "Rocha", "raio": "Raio", "mare": "Maré", "sombra": "Sombra", "neutro": "Estrela"}


def table() -> dict:
    """Os poderes e todos os combos, para a página desenhar e dizer o nome (a regra mora aqui)."""
    every = ("neutro",) + ELEMENTS
    combos = {}
    for i, a in enumerate(every):
        for b in every[i:]:
            c = combo(a, b)
            combos[c["key"]] = {"label": c["label"], "text": c["text"]}
    return {"powers": {k: {"label": v["label"], "text": v["text"]} for k, v in POWERS.items()}, "combos": combos,
            "basic": {k: v["label"] for k, v in BASIC.items()}}


def partners(element: str | None) -> list[dict]:
    """Com quem ele combina: o combo com cada elemento (para a ficha)."""
    mine = element if element in ELEMENTS else "neutro"
    out = []
    for other in ELEMENTS:
        c = combo(mine, other)
        out.append({"element": other, "element_label": LABELS[other], "key": c["key"], "label": c["label"], "text": c["text"]})
    return out
