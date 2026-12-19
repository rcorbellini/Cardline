"""A Mente: o crédito por jogada e os Instintos (o passo F4 da ficha, `docs/bichinho-ficha.md`, seção 6).

O problema que a régua D mostrou (`scripts/bichinho_regua_d.py`, 19/12/2026): a rede aprendia só pelo resultado da luta
inteira. Quem vencia reforçava tudo o que fez, quem perdia enfraquecia tudo, e em 60 desafios todos convergiam para o mesmo
jeito (recuar ferido caía de 95% para 15%, ficar com o parceiro de 90% para 16%). O dono queria o oposto: o bichinho único
pelo nascimento, pelo crescimento e pelos momentos.

- **O crédito por jogada** (`segment`, `close`): cada decisão da rede vale pelo trecho que ela causou, até a próxima: o
  dano que ele deu, o que levou, se ficou de pé, se o parceiro estava junto. O recuo que salvou é reforçado mesmo numa luta
  perdida; o avanço que custou caro enfraquece mesmo numa vitória. Só conta a jogada que a rede escolheu e que valeu (a
  que a regra trocou não é dela).
- **Os Instintos** (`instinct`): o que é recompensa **para ele**, tirado dos eixos e do Juramento. O ousado valoriza o dano
  que dá e liga pouco para o que leva; o cauteloso, o contrário; o protetor, ter o parceiro junto; o competitivo, o
  resultado; o intenso sente tudo mais. É o que faz dois bichinhos aprenderem coisas diferentes com a mesma luta, e o que
  evita que todos virem o mesmo.
- **O resultado ainda conta** (`OUTCOME`), mas pouco, e pesado pelo Orgulho.
- **O esquecimento lento** (`FORGET`): a cada lição, o que ele aprendeu na luta volta um pouco para o meio, então o jeito
  de nascença sempre puxa de volta (o piso que a ficha pede).

Nada disso mexe em força: muda o que a rede reforça.
"""

from __future__ import annotations

from . import petbrain, petidentity

OUTCOME = .3  # o peso do resultado da luta inteira na lição (era a lição toda)
CREDIT_K = 1.5  # o tamanho do crédito de um trecho: o saldo do trecho (em vidas dele) vezes isto
CREDIT_MAX = 1.0
FORGET = .03  # a cada lição de luta, o aprendido de luta volta tanto para o meio
ALIVE = .15  # o trecho em que ele terminou de pé vale tanto a mais (e o que terminou caído, tanto a menos)
SAVED = 3.0  # e tanto mais, vezes o quanto ele estava ferido no começo do trecho


def instinct(state: dict, seed: int) -> dict[str, float]:
    """O que é recompensa para ele: o peso do dano que dá, do que leva, do parceiro junto e do resultado, e o quanto ele
    sente tudo (`feel`). Dos eixos de agora (`petidentity`) e do Juramento."""
    ax = petidentity.axes(state, seed)
    oath = ((state.get("moments") or {}).get("oath") or {}).get("key")
    out = {"dealt": 1.0 + .5 * ax["coragem"], "taken": 1.0 - .4 * ax["coragem"], "mate": .3 + .3 * ax["laco"],
           "outcome": max(.2, 1.0 + .5 * ax["orgulho"]), "feel": 1.0 + .3 * ax["emocao"]}
    if oath == "duelista":
        out["outcome"] += .3
    elif oath in ("guardiao", "companheiro"):
        out["mate"] += .3
    return {k: round(v, 3) for k, v in out.items()}


def segment(f: dict, t: float, chosen: str, trace: dict[str, float], mate: bool) -> None:
    """Abre o trecho de uma decisão da rede (fecha o anterior). `trace` é o rastro da escolha dela."""
    close(f, t)
    f["seg"] = {"t": t, "dealt": f.get("dealt_sum", 0.0), "taken": f.get("taken_sum", 0.0), "trace": trace, "mate": mate,
                "move": chosen, "hp": f.get("hp", 0.0) / max(1.0, f.get("hp_max", 1.0))}


def drop(f: dict, t: float) -> None:
    """A jogada que a regra trocou não é da rede: fecha o trecho anterior e não abre outro."""
    close(f, t)
    f["seg"] = None


def close(f: dict, t: float) -> None:
    """Fecha o trecho aberto: o saldo dele (o dano dado menos o levado, pelos Instintos, em vidas dele), o ficar de pé e o
    parceiro junto viram o crédito de cada ligação do rastro, somado em `acct`."""
    seg = f.get("seg")
    if not seg:
        return
    want = f.get("instinct") or {"dealt": 1.0, "taken": 1.0, "mate": .3, "outcome": 1.0, "feel": 1.0}
    hp = max(1.0, f.get("hp_max", 1.0))
    dealt = (f.get("dealt_sum", 0.0) - seg["dealt"]) / hp
    taken = (f.get("taken_sum", 0.0) - seg["taken"]) / hp
    # ficar de pé vale mais quando ele começou o trecho ferido (o recuo que salvou), pelo quanto ele liga para o que leva
    hurt = 1.0 - seg.get("hp", 1.0)
    value = want["dealt"] * dealt - want["taken"] * taken + (ALIVE if f.get("hp", 0) > 0 else -ALIVE) * (1 + SAVED * hurt * want["taken"])
    if seg["mate"]:
        value += .1 * want["mate"]
    credit = max(-CREDIT_MAX, min(CREDIT_MAX, CREDIT_K * value * want["feel"]))
    acct, mass = f.setdefault("acct", {}), f.setdefault("acct_e", {})
    for key, e in seg["trace"].items():
        acct[key] = acct.get(key, 0.0) + credit * e
        mass[key] = mass.get(key, 0.0) + e
    f["seg"] = None


def lesson(f: dict, won: bool, scale: float, negative: float = 1.0) -> dict[str, float]:
    """A lição da luta: o crédito de cada jogada mais um pouco do resultado (`OUTCOME`, pelo Orgulho), vezes `scale` (o
    tamanho do ensino do lugar). `negative` é o quanto da parte que enfraquece fica (as Marcas: o Resiliente guarda o que
    funcionava). Devolve a mudança de cada ligação, para `apply`."""
    close(f, 0.0)
    want = f.get("instinct") or {"outcome": 1.0, "feel": 1.0}
    out: dict[str, float] = {}
    mass = f.get("acct_e") or {}
    for key, v in (f.get("acct") or {}).items():  # o crédito médio da ligação, no tamanho do rastro dela (até 1), como a lição de antes
        m = mass.get(key, 0.0)
        if m > 0:
            out[key] = out.get(key, 0.0) + v / m * min(1.0, m)
    sign = 1.0 if won else -1.0
    for key, e in (f.get("trace") or {}).items():
        out[key] = out.get(key, 0.0) + OUTCOME * want["outcome"] * want["feel"] * sign * e
    return {k: round(scale * (v if v >= 0 else v * negative), 4) for k, v in out.items() if abs(v) > 1e-4}


def apply(learned: dict[str, float], delta: dict[str, float], forget: float = FORGET) -> dict[str, float]:
    """Aplica a lição: o esquecimento lento nas ligações de luta (voltam um pouco para o meio) e a mudança de cada uma, no
    mesmo limite de sempre (`petbrain.learn`)."""
    out = {k: (round(v * (1 - forget), 3) if k.split(">")[-1] in petbrain.FIGHT else v) for k, v in learned.items()}
    out = {k: v for k, v in out.items() if abs(v) >= .005}
    return petbrain.learn(out, delta, 1.0, rate=1.0)
