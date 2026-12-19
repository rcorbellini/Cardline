"""As inclinações: o motor que faz os traços de nascença e as Marcas mudarem o que ele faz (o passo F5 da ficha,
`docs/bichinho-ficha.md`), começando pela arena e pelo desafio, onde a rede decide as jogadas (`petarena.brawl`).

O dono (19/12/2026): "ele nasce com algo que esse algo no contexto de chefe pode ser bom mas no contexto de arena não",
e nada de "+25% de dano". Por isso um traço nunca mexe num número de força: ele muda **a decisão**, de três jeitos.

- **O que ele sente** (`sense`): a vantagem, a dor, o vínculo e o rival que a rede recebe (`pet.senses`). O Impulsivo se
  sente mais forte no começo da luta, o Casca-grossa sente menos a dor, o Solitário não sente o parceiro.
- **Em quem ele vai** (`pick`): o Teimoso não troca de alvo, o Oportunista vai no mais ferido, o Grudento, o Protetor e o
  Guardião cobrem o parceiro, o Esquentado corre atrás de quem o acertou.
- **A regra que ele dobra** (`rules`): o Sangue-frio não revida, o Esquentado revida por mais tempo, o Inquieto larga a
  guarda, o Paciente só cerca com a garra cheia, o Leal sozinho hesita, o Desacreditado hesita contra quem tem a força
  dele.

- **A inclinação** (`nudge`): numa situação certa, uma chance de trocar a jogada que a rede escolheu. O Impulsivo larga a
  guarda na abertura, o Cauteloso recua ferido, o Casca-grossa avança ferido, o Inquieto larga a guarda, o Confiante
  encara o mais forte, o Desacreditado recua contra quem tem a força dele.

A rede continua decidindo; o jeito muda o que ela recebe, a chance de ele seguir a escolha dela e o que a regra faz com
ela. Quando o jeito troca a
jogada, o porquê fica contado como `jeito` (`petbehavior.REASONS`). Os traços valem mesmo escondidos: escondido é só o
que a ficha ainda não mostra. As Marcas curadas não valem mais.

As Marcas também mexem no aprendizado (`learn_scale`): o Resiliente desaprende menos depois de perder (o que funcionava
fica) e o Aprendeu a mudar desaprende mais (troca de jeito mais rápido).
"""

from __future__ import annotations

OPENING = 8.0  # os primeiros segundos da luta, em que o Impulsivo e o Paciente pesam
CROWD = 4  # a partir de tantos de pé na areia, o Exibido tem plateia
HURT = .5  # abaixo de tanto da vida, ele está ferido
FOE_HURT = .35  # abaixo de tanto da vida, o alvo está quase caindo
AHEAD = .65  # a partir de tanto, ele está ganhando

# o que cada traço e cada Marca faz na arena e no desafio. `sense`: o que soma no que ele sente (`open`: só na abertura;
# `crowd`: só com plateia; `alone`: só sem parceiro perto; `mate`: só com parceiro perto; `rival`: contra um rival dele;
# `stronger`: contra quem é mais forte; `equal`: contra quem tem a força dele); `pain`: quanto da dor ele sente;
# `target`: como ele escolhe o alvo; `rules`: as regras que dobram
LEANS = {
    # os traços de nascença (`petbirth.TRAITS`)
    "teimoso": {"target": "sticky"},
    "impulsivo": {"sense": {"open": {"vantagem": .2}}, "nudge": [("open", ("defende", "hesita"), "ataca", .6)]},
    "paciente": {"sense": {"open": {"vantagem": -.15}}, "rules": {"full_charge"}, "nudge": [("open", ("ataca",), "defende", .35)]},
    "grudento": {"sense": {"mate": {"vinculo": .2}}, "target": "cover"},
    "solitario": {"rules": {"no_mate"}},
    "inquieto": {"nudge": [("any", ("defende",), "ataca", .5)]},
    "cauteloso": {"pain": 1.35, "nudge": [("hurt", ("ataca",), "hesita", .35)]},
    "protetor": {"target": "cover"},
    "oportunista": {"target": "wounded", "nudge": [("foe_hurt", ("defende", "hesita"), "ataca", .5)]},
    "casca_grossa": {"pain": .6, "nudge": [("hurt", ("defende", "hesita"), "ataca", .5)]},
    "rancoroso": {"sense": {"rival": {"rival": .2}}, "nudge": [("rival", ("defende", "hesita"), "ataca", .5)]},
    "exibido": {"sense": {"crowd": {"vantagem": .12}}, "nudge": [("crowd", ("defende", "hesita"), "ataca", .35)]},
    "sangue_frio": {"rules": {"no_revenge"}},
    "esquentado": {"rules": {"long_revenge"}, "target": "attacker", "nudge": [("stung", ("defende", "hesita"), "ataca", .6)]},
    "leal": {"rules": {"alone_hesitates"}, "nudge": [("alone", ("ataca",), "defende", .25)]},
    # as Marcas dos Momentos (`petmoments.MARKS`)
    "desacreditado": {"sense": {"equal": {"vantagem": -.15}}, "rules": {"equal_hesitates"},
                      "nudge": [("equal", ("ataca",), "hesita", .25)]},
    "confiante": {"sense": {"stronger": {"vantagem": .15}}, "nudge": [("stronger", ("defende", "hesita"), "ataca", .5)]},
    "pe_no_chao": {"sense": {"any": {"vantagem": -.05}}, "nudge": [("ahead", ("ataca",), "defende", .2)]},
    "do_time": {"sense": {"mate": {"vinculo": .15}, "alone": {"vantagem": -.05}},
                "nudge": [("mate", ("defende",), "ataca", .35), ("alone", ("ataca",), "defende", .15)]},
    "guardiao": {"target": "cover"},
    "primeiro_eu": {"sense": {"mate": {"vinculo": -.2}}, "nudge": [("hurt", ("ataca",), "hesita", .25)]},
}
LEARN = {"resiliente": .5, "aprendeu_a_mudar": 1.3}  # o quanto da lição de uma derrota fica
EQUAL = 3.0  # a mesma régua dos Momentos (`petmoments.EQUAL`): a diferença de Poder até onde o rival tem a força dele


def sources(state: dict) -> list[str]:
    """Os traços de nascença e as Marcas que valem (as curadas não)."""
    birth = state.get("birth") or {}
    marks = (state.get("moments") or {}).get("marks") or {}
    return list(birth.get("traits") or ()) + [k for k, m in marks.items() if not m.get("healed")]


def knobs(state: dict) -> dict:
    """O jeito dele na luta, juntando os traços e as Marcas: o que soma no que ele sente (por situação), o peso da dor, como
    escolhe o alvo e as regras que dobram. De onde veio cada coisa fica em `from`."""
    out = {"sense": {}, "pain": 1.0, "target": [], "rules": set(), "nudge": [], "from": []}
    for key in sources(state):
        lean = LEANS.get(key)
        if not lean:
            continue
        out["from"].append(key)
        for when, adds in lean.get("sense", {}).items():
            slot = out["sense"].setdefault(when, {})
            for channel, v in adds.items():
                slot[channel] = slot.get(channel, 0.0) + v
        out["pain"] *= lean.get("pain", 1.0)
        if lean.get("target") and lean["target"] not in out["target"]:
            out["target"].append(lean["target"])
        out["rules"] |= lean.get("rules", set())
        out["nudge"] += lean.get("nudge", [])
    return out


def situation(t: float, crowd: int, mate: bool, rival: bool, gap: float, hurt: float, foe_hurt: float, ahead: float,
              stung: bool) -> dict[str, bool]:
    """As situações de agora em que o jeito pesa. `hurt` e `foe_hurt` são a vida dele e a do alvo (de 0 a 1), `ahead` a
    vantagem (0,5 é empate) e `stung` se ele apanhou agora há pouco."""
    return {"any": True, "open": t <= OPENING, "crowd": crowd >= CROWD, "mate": mate, "alone": not mate, "rival": rival,
            "stronger": gap >= EQUAL, "equal": abs(gap) <= EQUAL, "hurt": hurt < HURT, "foe_hurt": foe_hurt < FOE_HURT,
            "ahead": ahead > AHEAD, "stung": stung}


def nudge(k: dict, move: str, on: dict[str, bool], roll) -> str | None:
    """A inclinação na jogada que a rede escolheu: a primeira que vale nesta situação e sai no sorteio (`roll`, o sorteio
    da luta) troca a jogada. Devolve a jogada nova, ou None."""
    for when, moves, to, p in k["nudge"]:
        if on.get(when) and move in moves and roll() < p:
            return to
    return None


def felt(k: dict, senses: dict[str, float], on: dict[str, bool]) -> dict[str, float]:
    """O que ele sente com o jeito: soma o que cada situação de agora (`situation`) pede e pesa a dor."""
    out = dict(senses)
    if k["pain"] != 1.0 and "dor" in out:
        out["dor"] = min(1.0, out["dor"] * k["pain"])
    for when, adds in k["sense"].items():
        if on.get(when):
            for channel, v in adds.items():
                out[channel] = max(0.0, min(1.0, out.get(channel, 0.0) + v))
    if "no_mate" in k["rules"]:
        out["vinculo"] = 0.0
    return out


def learn_scale(state: dict, reward: float) -> float:
    """O quanto da lição fica: as Marcas mexem só no que a derrota ensina."""
    if reward >= 0:
        return 1.0
    scale = 1.0
    for key in sources(state):
        scale *= LEARN.get(key, 1.0)
    return scale
