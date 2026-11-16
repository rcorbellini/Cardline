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
  ponto soltam junto (eles se chamam). Dois ou mais juntos fazem o combo: um estouro maior, que soma a força dos dois,
  com o efeito do par de elementos (Vapor, Incêndio, Choque d'água, Eclipse...). Dois do mesmo elemento fazem a
  Ressonância (o efeito em dobro); o sem elemento faz a Estrela cadente com qualquer um.

Os efeitos (`fx`), todos medidos na defesa: `burn` (segundos, dano por segundo em fração do estouro), `slow` (segundos,
quanto tira da velocidade), `root` e `stun` (segundos parado; quem voa escapa do `root`), `vuln` (segundos, dano a mais
que leva), `crack` (segundos, o quanto sobra da casca), `push` (quanto volta no caminho), `pull` (junta todos no meio),
`chain` (em quantos o raio salta) e `bonus` (o estouro do combo a mais).
"""

from __future__ import annotations

POWERS = {
    "brasa": {"label": "Labareda", "text": "Explode em fogo: quem está em volta queima por uns segundos.", "fx": {"burn": (3.0, .3)}},
    "mare": {"label": "Onda", "text": "Empurra os monstrinhos para trás e deixa os molhados mais lentos.",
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
    ("brasa", "mare"): ("Vapor", "A nuvem quente: todos em volta ficam lentos e queimam.", {"slow": (3.0, .5), "burn": (3.0, .3)}),
    ("brasa", "folha"): ("Incêndio", "O fogo pega no mato e queima por mais tempo.", {"burn": (5.0, .45)}),
    ("brasa", "raio"): ("Plasma", "Uma explosão que dobra o estouro.", {"bonus": 1.0}),
    ("brasa", "sombra"): ("Fogo-fátuo", "Queima e amaldiçoa.", {"burn": (3.0, .3), "vuln": (4.0, .3)}),
    ("brasa", "rocha"): ("Magma", "A lava prende e queima.", {"root": 1.5, "burn": (3.0, .3)}),
    ("folha", "mare"): ("Pântano", "Atola: quem anda fica bem lento.", {"slow": (4.0, .65)}),
    ("folha", "raio"): ("Espinho elétrico", "Os cipós dão choque: prende e salta.", {"root": 1.2, "chain": 3}),
    ("folha", "sombra"): ("Espinheiro", "Prende e amaldiçoa.", {"root": 1.5, "vuln": (4.0, .35)}),
    ("folha", "rocha"): ("Muralha", "Raízes e pedra: prende por mais tempo.", {"root": 2.5}),
    ("mare", "raio"): ("Choque d'água", "A água leva o raio para todos em volta.", {"chain": 8, "stun": .6}),
    ("mare", "sombra"): ("Abismo", "Puxa para trás e amaldiçoa.", {"push": 14.0, "vuln": (3.0, .3)}),
    ("mare", "rocha"): ("Lamaçal", "Lama: lentos e com a casca rachada.", {"slow": (3.0, .5), "crack": (4.0, .5)}),
    ("raio", "sombra"): ("Eclipse", "Escurece tudo: todos em volta atordoados.", {"stun": 1.4}),
    ("raio", "rocha"): ("Ímã", "Junta os monstrinhos num ponto e atordoa.", {"pull": True, "stun": .8}),
    ("rocha", "sombra"): ("Cripta", "Racha a casca e amaldiçoa.", {"crack": (4.0, .6), "vuln": (4.0, .4)}),
}
ELEMENTS = ("brasa", "folha", "rocha", "raio", "mare", "sombra")
COMBO_K = .6  # o estouro do combo: 60% da soma dos estouros de quem soltou junto
COMBO_RADIUS = 14.0  # o alcance do combo no caminho (o poder sozinho alcança `POWER_RADIUS`)
JOIN_REACH = 8.0  # o poder alcança mais longe que o golpe: quem está até aqui além do alcance solta junto


def basic(element: str | None) -> dict:
    """O golpe de todo dia de um elemento (o sem elemento só brilha)."""
    return BASIC.get(element or "neutro", BASIC["neutro"])


def power(element: str | None) -> dict:
    """O poder de um elemento (o sem elemento solta a Estrela)."""
    return POWERS.get(element or "neutro", POWERS["neutro"])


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
    "duplo": {"label": "Golpe duplo", "text": "Um golpe em cada cinco sai dobrado.", "trait": "valente", "mod": {"double": .2}, "mark": "pulseira"},
    "aguia": {"label": "Olho de águia", "text": "Alcança 30% mais longe.", "trait": "curioso", "mod": {"reach": 1.3}, "mark": "monoculo"},
    "certeiro": {"label": "Golpe certeiro", "text": "Dez pontos a mais de crítico.", "trait": "disciplinado", "mod": {"crit": .1}, "mark": "alvo"},
    "impeto": {"label": "Ímpeto", "text": "Bate 15% mais rápido.", "trait": "arisco", "mod": {"rate": 1.15}, "mark": "riscos"},
    "foco": {"label": "Foco", "text": "O poder sai um golpe antes.", "trait": "sereno", "mod": {"every": -1}, "mark": "testa"},
    "pedra": {"label": "Pele de pedra", "text": "A lentidão em volta dele dobra.", "trait": "dorminhoco", "mod": {"slow": 2.0}, "mark": "ombreiras"},
    "brilho": {"label": "Brilho", "text": "O poder bate 30% mais forte.", "trait": "mimado", "mod": {"splash": 1.3}, "mark": "estrela"},
    "fogo_vivo": {"label": "Fogo vivo", "element": "brasa", "text": "O fogo do golpe e do poder dura quase o dobro.", "mod": {"fx": 1.8}, "mark": "emblema"},
    "mare_cheia": {"label": "Maré cheia", "element": "mare", "text": "A água molha e empurra 60% mais.", "mod": {"fx": 1.6}, "mark": "emblema"},
    "raiz_funda": {"label": "Raiz funda", "element": "folha", "text": "O golpe enrosca o dobro de vezes, e o cipó prende mais.",
                   "mod": {"fx": 1.5, "basic_chance": .4}, "mark": "emblema"},
    "corrente_longa": {"label": "Corrente longa", "element": "raio", "text": "O raio salta em mais dois.", "mod": {"chain": 2}, "mark": "emblema"},
    "pavor": {"label": "Pavor", "element": "sombra", "text": "A marca dura 60% mais.", "mod": {"fx": 1.6}, "mark": "emblema"},
    "avalanche": {"label": "Avalanche", "element": "rocha", "text": "A rachadura e o tremor duram 60% mais.", "mod": {"fx": 1.6}, "mark": "emblema"},
}
NO_MOD = {"double": 0.0, "reach": 1.0, "crit": 0.0, "rate": 1.0, "every": 0, "slow": 1.0, "splash": 1.0, "fx": 1.0, "chain": 0, "basic_chance": 0.0,
          "dmg": 1.0, "lives": 0}
MULT = ("reach", "rate", "slow", "splash", "fx", "dmg")  # os que multiplicam; o resto soma


def mods(talents: list[str], extra: list[dict] | None = None) -> dict:
    """O que os talentos aprendidos (e, em `extra`, os efeitos únicos do equipamento) somam ou multiplicam na defesa."""
    out = dict(NO_MOD)
    for spec in [TALENTS.get(key, {}).get("mod", {}) for key in talents] + list(extra or []):
        for name, value in spec.items():
            if name in MULT:
                out[name] *= value
            elif name == "basic_chance":
                out[name] = max(out[name], value)
            else:
                out[name] += value
    return out


def offer(seed: int, element: str | None, level: int, taken: list[str]) -> list[str]:
    """Os talentos que ele pode aprender neste nível: o do elemento dele (se ainda não tem) e dois dos outros, sorteados
    pela semente e pelo nível (refazer dá o mesmo)."""
    import random
    rng = random.Random(f"{seed}:talento:{level}")
    mine = [k for k, t in TALENTS.items() if t.get("element") == element and k not in taken]
    rest = [k for k, t in TALENTS.items() if not t.get("element") and k not in taken]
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
