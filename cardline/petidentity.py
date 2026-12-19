"""Quem ele é: a ficha v2 do bichinho (o passo R1 da Rede Neural v2, `docs/bichinho-rede-v2-analise.md`).

A personalidade sai de um lugar só. Até aqui ela morava em dois: o temperamento da rede (`petbrain.temperament`, seis
multiplicadores dos sentidos) e as leituras dele espalhadas pelo jogo (`pet.personality`). Agora as duas leem esta ficha.

- **Os eixos** (`AXES`): seis, de −1 a +1, com os dois lados nomeados (o cauteloso e o ousado, o independente e o
  protetor...). Quatro vêm dos traços de antes (o valente vira a Coragem, o carinhoso o Laço, o curioso a Curiosidade, o
  sensível a Emoção), na mesma conta: nenhum bichinho muda de jeito com a ficha nova. A Disciplina e o Orgulho nascem aqui,
  sorteados da semente com a mesma distribuição, e ainda não agem em nada do jogo.
- **O corpo** (`BODY`): o Apetite e o Sono (o guloso e o dorminhoco de antes). São do corpo, não do caráter.
- **A plasticidade** (`plastic`): o quanto cada eixo ainda pode se mover na vida dele, sorteada no nascimento, e menor a
  cada fase (`PHASE`). Nascer cauteloso não é sentença (a proposta, seção 5.1: o potencial é descoberto, o comportamento é
  construído).
- **A criação** empurra a Disciplina (`STYLE_PUSH`): o disciplinado mais metódico, o selvagem mais impulsivo. O empurrão
  segue o jeito: se a fase volta e o jeito sai (`pet.restage`), ele sai junto.
- **As mudanças da vida** (`shifts`): a lista guardada do que moveu cada eixo, de onde veio e quando. Os Momentos
  Formadores (`petmoments`) escrevem nela pelo `shift`, na medida da plasticidade da fase e da Emoção; o eixo de agora
  soma o que estiver nela.

O estado guarda o nascimento (`base`), a plasticidade, o corpo e as mudanças em `identity`. O eixo de agora é sempre
calculado (o nascimento, a criação e as mudanças), então o que mudou sempre tem origem.
"""

from __future__ import annotations

import numpy as np

from . import petbrain

VERSION = 1
# (a chave, o nome, o lado de baixo, o lado de cima, o traço de antes que ele lê, o que ele quer dizer)
AXES = (
    ("coragem", "Coragem", "cauteloso", "ousado", "valente", "O quanto ele arrisca: encara o mais forte ou mede o perigo."),
    ("laco", "Laço", "independente", "protetor", "carinhoso", "O quanto os outros pesam: cuida de quem está perto ou faz o dele."),
    ("disciplina", "Disciplina", "impulsivo", "metódico", None, "Age na hora ou segue o plano e guarda os recursos."),
    ("curiosidade", "Curiosidade", "apegado ao que conhece", "experimentador", "curioso", "Repete o que dá certo ou tenta outro jeito."),
    ("emocao", "Emoção", "estável", "intenso", "sensivel", "O quanto as vitórias e as derrotas mexem com ele."),
    ("orgulho", "Orgulho", "humilde", "competitivo", None, "Joga para o time ou para vencer."),
)
AXIS_KEYS = tuple(a[0] for a in AXES)
TRAIT_OF = {a[4]: a[0] for a in AXES if a[4]}  # o traço de antes → o eixo
BODY = (("apetite", "Apetite", "guloso", "O quanto a fome pesa."), ("sono", "Sono", "dorminhoco", "O quanto o cansaço pesa."))
BODY_OF = {b[2]: b[0] for b in BODY}
PHASE = {"filhote": 1.0, "jovem": .8, "adulto": .5, "veterano": .3}  # o quanto da plasticidade ainda vale em cada fase
STYLE_PUSH = {"disciplinado": .35, "equilibrado": .15, "mimado": -.15, "selvagem": -.35}  # a criação na Disciplina
PLASTIC = (.3, 1.0)  # a plasticidade de nascença de cada eixo
TEMPER = (.5, 1.5)  # o temperamento da rede que um eixo no extremo dá


def _axis_of(temper: float) -> float:
    """O traço de antes (0,6 a 1,5, o meio em 1) no eixo (−0,8 a +1): a mesma conta de `pet.personality`."""
    return round(2 * (temper - 1.0), 2)


def from_seed(seed: int) -> dict:
    """A ficha do nascimento, da semente: os quatro eixos dos traços de antes (sem mudar nada), os dois novos e a
    plasticidade sorteados à parte, e o corpo."""
    temper = petbrain.temperament(seed)
    rng = np.random.default_rng([seed, 29])
    new = {k: _axis_of(float(v)) for k, v in zip(("disciplina", "orgulho"), rng.uniform(.6, 1.5, 2))}
    base = {k: (_axis_of(temper[trait]) if trait else new[k]) for k, *_, trait, _ in AXES}
    plastic = np.random.default_rng([seed, 31]).uniform(*PLASTIC, len(AXES))
    return {"v": VERSION, "seed": seed, "base": base, "plastic": {k: round(float(p), 2) for k, p in zip(AXIS_KEYS, plastic)},
            "body": {key: temper[trait] for key, _, trait, _ in BODY}, "shifts": []}


def of(state: dict, seed: int) -> dict:
    """A ficha guardada; a do nascimento quando o estado ainda não tem, ou quando ela é de outra semente (o estado de
    mentira que as réguas e os testes repetem em vários bichinhos)."""
    ident = state.get("identity")
    return ident if ident and ident.get("v") == VERSION and ident.get("seed") == seed else from_seed(seed)


def ensure(state: dict, seed: int) -> dict:
    """Grava a ficha no estado, uma vez (o bichinho de antes da ficha v2 ganha a do nascimento, igual ao que ele era)."""
    ident = state.get("identity") or {}
    if ident.get("v") != VERSION or ident.get("seed") != seed:
        state["identity"] = from_seed(seed)
    return state["identity"]


def _clamp(v: float) -> float:
    return max(-1.0, min(1.0, v))


def axis(state: dict, seed: int, key: str) -> float:
    """O eixo de agora: o nascimento, o empurrão da criação e as mudanças da vida."""
    ident = of(state, seed)
    v = ident["base"][key] + sum(s["delta"] for s in ident["shifts"] if s["axis"] == key)
    if key == "disciplina":
        v += STYLE_PUSH.get(state.get("style") or "", 0.0)
    return round(_clamp(v), 3)


def axes(state: dict, seed: int) -> dict[str, float]:
    return {k: axis(state, seed, k) for k in AXIS_KEYS}


def temper(state: dict, seed: int) -> dict[str, float]:
    """O temperamento que a rede usa (`petbrain.run`), tirado da ficha: os seis traços de antes, cada um do eixo ou do
    corpo dele. Sem mudança na vida, é exatamente o `petbrain.temperament` do nascimento."""
    ident, now = of(state, seed), axes(state, seed)
    out = {}
    for trait in petbrain.TRAITS:
        if trait in TRAIT_OF:
            out[trait] = round(max(TEMPER[0], min(TEMPER[1], 1.0 + now[TRAIT_OF[trait]] / 2)), 2)
        else:
            out[trait] = ident["body"][BODY_OF[trait]]
    return out


FEEL = .3  # o quanto a Emoção muda o tamanho de uma mudança da vida: o intenso (+1) sente 30% mais, o estável 30% menos


def shift(state: dict, seed: int, key: str, delta: float, source: str, now: float, stage: str | None) -> float:
    """Uma mudança da vida (um Momento Formador): o eixo anda `delta`, vezes o quanto ele ainda muda nesta fase (a
    plasticidade de nascença e a fase) e vezes a Emoção. Fica guardada com a origem. Devolve o quanto andou."""
    ident = ensure(state, seed)
    give = ident["plastic"][key] * PHASE.get(stage or "filhote", 1.0)
    feel = 1.0 + FEEL * axis(state, seed, "emocao")
    moved = round(delta * give * feel, 3)
    if moved:
        ident["shifts"].append({"axis": key, "delta": moved, "from": source, "at": round(now)})
    return moved


def _word(v: float, low: str, high: str) -> str:
    side = high if v > 0 else low
    a = abs(v)
    return "no meio" if a < .15 else f"um pouco {side}" if a < .45 else side if a < .75 else f"muito {side}"


def _give(p: float) -> str:
    return "ainda muda muito" if p >= .6 else "muda aos poucos" if p >= .35 else "quase não muda mais"


def view(state: dict, seed: int, stage: str | None, retired: bool = False) -> dict:
    """Quem ele é, para a página e a API: cada eixo com o valor, a palavra, o nascimento, o que a criação e a vida
    mexeram e o quanto ainda pode mudar nesta fase; o corpo."""
    ident = of(state, seed)
    phase = 0.0 if retired else PHASE.get(stage or "filhote", 1.0)
    out = []
    for key, label, low, high, _, text in AXES:
        now = axis(state, seed, key)
        style = STYLE_PUSH.get(state.get("style") or "", 0.0) if key == "disciplina" else 0.0
        life = round(sum(s["delta"] for s in ident["shifts"] if s["axis"] == key), 3)
        give = round(ident["plastic"][key] * phase, 2)
        out.append({"key": key, "label": label, "low": low, "high": high, "text": text, "value": now,
                    "word": _word(now, low, high), "born": ident["base"][key], "raising": style, "life": life,
                    "plastic": give, "plastic_word": "não muda mais" if not give else _give(give)})
    body = [{"key": key, "label": label, "text": text, "value": ident["body"][key]} for key, label, _, text in BODY]
    return {"axes": out, "body": body, "phase": phase, "shifts": list(ident["shifts"])}
