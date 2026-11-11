"""Os poderes do bichinho: um por elemento, com o efeito na defesa dos lugares e o desenho na página (`PET_POWER_FX`,
no `app.js`), e os combos de quando dois bichinhos soltam o poder juntos, perto um do outro, no mesmo lugar.

- **O poder** é o golpe especial de antes (a inteligência dá a força e de quantos em quantos golpes ele sai), agora com
  o efeito do elemento: a Labareda queima, a Onda empurra para trás e molha, o Cipó prende no chão, a Corrente salta de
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
COMBO_K = .5  # o estouro do combo: a metade da soma dos estouros de quem soltou junto
COMBO_RADIUS = 10.0  # o alcance do combo no caminho (o estouro sozinho alcança `petdefense.SPLASH`)
JOIN_REACH = 8.0  # o poder alcança mais longe que o golpe: quem está até aqui além do alcance solta junto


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


LABELS = {"brasa": "Brasa", "folha": "Folha", "rocha": "Rocha", "raio": "Raio", "mare": "Maré", "sombra": "Sombra", "neutro": "Estrela"}


def table() -> dict:
    """Os poderes e todos os combos, para a página desenhar e dizer o nome (a regra mora aqui)."""
    every = ("neutro",) + ELEMENTS
    combos = {}
    for i, a in enumerate(every):
        for b in every[i:]:
            c = combo(a, b)
            combos[c["key"]] = {"label": c["label"], "text": c["text"]}
    return {"powers": {k: {"label": v["label"], "text": v["text"]} for k, v in POWERS.items()}, "combos": combos}


def partners(element: str | None) -> list[dict]:
    """Com quem ele combina: o combo com cada elemento (para a ficha)."""
    mine = element if element in ELEMENTS else "neutro"
    out = []
    for other in ELEMENTS:
        c = combo(mine, other)
        out.append({"element": other, "element_label": LABELS[other], "key": c["key"], "label": c["label"], "text": c["text"]})
    return out
