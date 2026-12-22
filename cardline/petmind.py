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

- **Os Hábitos** (`habits`, 19/12/2026): o valor que ele espera de cada situação (sozinho, com o parceiro, muito ferido)
  e do resultado. A jogada ensina pela vantagem sobre o Hábito, então o que acontece com qualquer escolha (cair estando
  ferido) não culpa a jogada, e o resultado ensina pelo quanto surpreendeu. Na régua D (16 sementes, 60 desafios), o
  recuar ferido contra iguais passou de 92% → 15% para 92% → 68%, e quem sempre perde parou de desaprender tudo.
- **O sono** (`draft`, `consolidate`): as lições do dia esperam num rascunho e firmam quando ele dorme (o diário conta
  o que mudou). Sem sono por `DRAFT_MAX`, firmam assim mesmo.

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
HURT_AT = .35  # com até tanto da vida, a situação é "ferido"
HABIT_RATE = .2  # o quanto cada luta move o Hábito (o valor que ele espera de cada situação)
SITUATIONS = {"solto": "Sozinho na briga", "parceiro": "Com o parceiro perto", "ferido": "Muito ferido", "resultado": "O resultado"}
# a fase (a proposta, seção 6): o filhote descobre e aprende mais depressa, o jovem forma hábitos, o adulto refina e o
# veterano guarda o que é. `PHASE_LEARN` é o tamanho de cada lição; `PHASE_FORGET`, o quanto do aprendido volta ao meio.
PHASE_LEARN = {"filhote": 1.5, "jovem": 1.2, "adulto": 1.0, "veterano": .6}
PHASE_FORGET = {"filhote": 1.5, "jovem": 1.0, "adulto": .7, "veterano": .4}
DRAFT_MAX = 36 * 3600
# o ensino pela reprise (a proposta, seção 6.3): o elogio ou a bronca numa jogada de uma luta recente, uma vez por jogada,
# poucas por dia e cada vez menos na mesma situação. Ensina, não programa: entra no rascunho do dia, como as lutas.
MOVES_MAX = 8  # as jogadas guardadas de cada luta (a primeira de cada jogada em cada situação)
FIGHTS_KEPT = 3  # as últimas lutas que dá para ensinar
TEACH_WINDOW = 48 * 3600  # até quando depois da luta
TEACH_DAY = 3  # ensinos por dia
TEACH_K = .25  # o tamanho do ensino, no rastro da jogada
TEACH_REPEAT = .5  # o mesmo ensino (a mesma jogada na mesma situação, do mesmo lado) vale tanto da vez anterior
MOVE_LABELS = {"ataca": "Avançou", "defende": "Guardou", "especial": "Cercou para o poder", "hesita": "Recuou"}
# nos chefões, cada motor é um jeito com o chefão (`petreunion.BOSS_MOVES`)
BOSS_LABELS = {"ataca": "Colou no chefão", "defende": "Guardou distância", "especial": "Guardou o poder", "hesita": "Saiu do combo"}


def label(where: str, move: str) -> str:
    return (BOSS_LABELS if where == "chefoes" else MOVE_LABELS)[move]  # o rascunho que passa tanto tempo sem sono firma assim mesmo (o cansaço também consolida)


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


def situation(hp: float, mate: bool) -> str:
    """A situação do Hábito: muito ferido, com o parceiro perto ou solto."""
    return "ferido" if hp <= HURT_AT else "parceiro" if mate else "solto"


def habits(state: dict) -> dict[str, float]:
    """Os Hábitos dele: o valor que ele espera de cada situação, aprendido luta a luta. O crédito de uma jogada é o quanto
    ela rendeu acima disso (a vantagem): o que acontece com qualquer escolha (cair estando ferido) não ensina nada."""
    return dict(((state.get("mind") or {}).get("habits")) or {})


def segment(f: dict, t: float, chosen: str, trace: dict[str, float], mate: bool) -> None:
    """Abre o trecho de uma decisão da rede (fecha o anterior). `trace` é o rastro da escolha dela."""
    close(f, t)
    hp = f.get("hp", 0.0) / max(1.0, f.get("hp_max", 1.0))
    sit = situation(hp, mate)
    moves = f.setdefault("moves", [])  # as jogadas que o dono pode ensinar depois (a reprise): a primeira de cada tipo
    if len(moves) < MOVES_MAX and not any(m["move"] == chosen and m["sit"] == sit for m in moves) and trace:
        top = dict(sorted(trace.items(), key=lambda kv: -kv[1])[:6])
        moves.append({"t": round(t, 1), "move": chosen, "sit": sit, "trace": {k: round(v, 3) for k, v in top.items()}})
    f["seg"] = {"t": t, "dealt": f.get("dealt_sum", 0.0), "taken": f.get("taken_sum", 0.0), "trace": trace, "mate": mate,
                "move": chosen, "hp": hp, "sit": sit}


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
    value *= want["feel"]
    sit = seg.get("sit") or situation(seg.get("hp", 1.0), seg["mate"])
    seen = f.setdefault("sit_v", {}).setdefault(sit, [0.0, 0])
    seen[0] += value
    seen[1] += 1
    credit = max(-CREDIT_MAX, min(CREDIT_MAX, CREDIT_K * (value - (f.get("habits") or {}).get(sit, 0.0))))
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
    # o resultado pesa pelo quanto surpreendeu: perder quando ele já esperava perder (o Hábito `resultado`) ensina pouco
    sign = (1.0 if won else -1.0) - (f.get("habits") or {}).get("resultado", 0.0)
    for key, e in (f.get("trace") or {}).items():
        out[key] = out.get(key, 0.0) + OUTCOME * want["outcome"] * want["feel"] * sign * e
    return {k: round(scale * (v if v >= 0 else v * negative), 4) for k, v in out.items() if abs(v) > 1e-4}


def habits_after(old: dict[str, float], f: dict, won: bool, rate: float = HABIT_RATE) -> dict[str, float]:
    """Os Hábitos depois da luta: cada situação anda `rate` na direção do que ela rendeu em média nesta luta, e o
    `resultado` (de −1, sempre perde, a +1, sempre vence) na direção desta."""
    out = dict(old)
    cur = out.get("resultado", 0.0)
    out["resultado"] = round(cur + rate * ((1.0 if won else -1.0) - cur), 4)
    for sit, (total, n) in (f.get("sit_v") or {}).items():
        if n:
            cur = out.get(sit, 0.0)
            out[sit] = round(cur + rate * (total / n - cur), 4)
    return out


def apply(learned: dict[str, float], delta: dict[str, float], forget: float = FORGET) -> dict[str, float]:
    """Aplica a lição: o esquecimento lento nas ligações de luta (voltam um pouco para o meio) e a mudança de cada uma, no
    mesmo limite de sempre (`petbrain.learn`)."""
    out = {k: (round(v * (1 - forget), 3) if k.split(">")[-1] in petbrain.FIGHT else v) for k, v in learned.items()}
    out = {k: v for k, v in out.items() if abs(v) >= .005}
    return petbrain.learn(out, delta, 1.0, rate=1.0)


# --- o rascunho do dia e o sono -------------------------------------------------------------------
# Durante o dia, cada lição de luta fica num rascunho (`draft`). Quando ele dorme, o rascunho vira o que ele aprendeu
# (`consolidate`), com o esquecimento lento de todas as lições da noite de uma vez. Sem sono por `DRAFT_MAX`, firma
# assim mesmo. A leitura bonita: ele dormiu e acordou diferente, e o diário conta em quê.


def book(state: dict) -> dict:
    return state.setdefault("mind", {})


def rate(stage: str | None) -> float:
    return PHASE_LEARN.get(stage or "adulto", 1.0)


def forget(stage: str | None) -> float:
    """O esquecimento de uma lição na fase dele."""
    return FORGET * PHASE_FORGET.get(stage or "adulto", 1.0)


def draft(state: dict, delta: dict[str, float], where: str, now: float, fade: float = FORGET) -> dict:
    """Guarda a lição no rascunho do dia (soma ligação a ligação). `fade` é o esquecimento desta lição (`forget`)."""
    m = book(state)
    d = m.get("draft") or {"links": {}, "n": 0, "since": round(now), "where": {}}
    d["keep"] = round(d.get("keep", 1.0) * (1 - fade), 6)
    for k, v in delta.items():
        d["links"][k] = round(d["links"].get(k, 0.0) + v, 4)
    d["links"] = {k: v for k, v in d["links"].items() if abs(v) >= 1e-4}
    d["n"] += 1
    d["where"][where] = d["where"].get(where, 0) + 1
    m["draft"] = d
    return d


def pending(state: dict) -> bool:
    return bool(((state.get("mind") or {}).get("draft") or {}).get("n"))


def consolidate(state: dict, now: float, why: str = "sono") -> dict | None:
    """O sono firma o rascunho: aplica as lições do dia, com o esquecimento de todas elas, e guarda a noite (`night`):
    quantas lições, de onde e as ligações que mais mudaram. Devolve o antes e o depois, ou nada sem rascunho."""
    m = book(state)
    d = m.get("draft")
    if not d or not d.get("n"):
        return None
    before = state.get("learned") or {}
    after = apply(before, d["links"], 1 - d.get("keep", (1 - FORGET) ** d["n"]))
    state["learned"] = after
    moved = {k: round(after.get(k, 0.0) - before.get(k, 0.0), 3) for k in set(before) | set(after)}
    top = sorted(((k, v) for k, v in moved.items() if abs(v) >= .01), key=lambda kv: -abs(kv[1]))[:4]
    m["night"] = {"at": round(now), "n": d["n"], "where": d["where"], "why": why, "moved": dict(top)}
    m["draft"] = None
    return {"before": before, "after": after, "night": m["night"]}


def due(state: dict, now: float) -> bool:
    """O rascunho velho demais: firma sem sono."""
    d = (state.get("mind") or {}).get("draft") or {}
    return bool(d.get("n")) and now - d.get("since", now) >= DRAFT_MAX


def night_line(name: str, night: dict) -> str | None:
    """A frase do diário: o que mudou nele na noite (a ligação que mais mudou)."""
    if not night.get("moved"):
        return None
    key, v = next(iter(night["moved"].items()))
    a, b = key.split(">")
    word = "mais" if v > 0 else "menos"
    head = "Dormiu e acordou diferente" if night.get("why") == "sono" else "O dia firmou mesmo sem sono"
    return (f"{head}: {name} firmou {night['n']} {'lição' if night['n'] == 1 else 'lições'} de luta, e agora "
            f"{petbrain.LABELS[a].lower()} leva {word} a {petbrain.LABELS[b].lower()}.")


def view(state: dict) -> dict:
    """O rascunho de hoje, a última noite e os Hábitos, para a página e a API."""
    m = state.get("mind") or {}
    d = m.get("draft") or {}
    night = m.get("night")
    return {
        "draft": {"n": d.get("n", 0), "since": d.get("since"), "where": d.get("where", {})} if d.get("n") else None,
        "night": ({**night, "moved": [{"from": petbrain.LABELS[k.split('>')[0]], "to": petbrain.LABELS[k.split('>')[1]], "delta": v}
                                      for k, v in night["moved"].items()]} if night else None),
        "habits": [{"key": k, "label": SITUATIONS[k], "value": v} for k, v in habits(state).items() if k in SITUATIONS],
    }


def remember(state: dict, f: dict, where: str, now: float, label: str) -> None:
    """Guarda as jogadas da luta para o ensino pela reprise (as últimas `FIGHTS_KEPT` lutas)."""
    moves = f.get("moves") or []
    if not moves:
        return
    m = book(state)
    fights = [x for x in m.get("fights") or [] if now - x["at"] < TEACH_WINDOW]
    fid = f"{where}:{round(now)}"
    if any(x["id"] == fid for x in fights):
        return
    fights.append({"id": fid, "where": where, "label": label, "at": round(now), "moves": moves, "taught": []})
    m["fights"] = fights[-FIGHTS_KEPT:]


def teach(state: dict, fight: str, move: int, verdict: str, now: float, stage: str | None) -> dict:
    """O elogio (`elogio`) ou a bronca (`bronca`) numa jogada de uma luta recente: a lição entra no rascunho do dia."""
    if verdict not in ("elogio", "bronca"):
        raise ValueError("O ensino é elogio ou bronca.")
    m = book(state)
    f = next((x for x in m.get("fights") or [] if x["id"] == fight), None)
    if f is None or now - f["at"] >= TEACH_WINDOW:
        raise ValueError("Essa luta já passou: dá para ensinar só as das últimas 48 horas.")
    if not 0 <= move < len(f["moves"]):
        raise ValueError("Essa jogada não está nessa luta.")
    if move in f["taught"]:
        raise ValueError("Essa jogada já foi ensinada.")
    day = int((now - 3 * 3600) // 86400)  # o dia no fuso do jogo (−3)
    log = [x for x in m.get("taught") or [] if x["day"] == day]
    if len(log) >= TEACH_DAY:
        raise ValueError(f"Hoje já foram {TEACH_DAY} ensinos: amanhã tem mais.")
    mv = f["moves"][move]
    sign = 1.0 if verdict == "elogio" else -1.0
    same = sum(1 for x in m.get("taught") or [] if x["move"] == mv["move"] and x["sit"] == mv["sit"] and x["sign"] == sign)
    size = TEACH_K * rate(stage) * TEACH_REPEAT ** same
    delta = {k: round(sign * size * v, 4) for k, v in mv["trace"].items()}
    draft(state, delta, "reprise", now, 0.0)
    f["taught"].append(move)
    m["taught"] = (m.get("taught") or [])[-30:] + [{"day": day, "move": mv["move"], "sit": mv["sit"], "sign": sign, "at": round(now)}]
    return {"move": label(f["where"], mv["move"]), "situation": SITUATIONS[mv["sit"]], "verdict": verdict, "size": round(size, 3),
            "left_today": TEACH_DAY - len(log) - 1, "delta": delta}


def teach_view(state: dict, now: float) -> dict:
    """As lutas recentes que dá para ensinar, com as jogadas e quantos ensinos ainda cabem hoje."""
    m = state.get("mind") or {}
    day = int((now - 3 * 3600) // 86400)
    used = sum(1 for x in m.get("taught") or [] if x["day"] == day)
    fights = [{"id": f["id"], "label": f["label"], "at": f["at"],
               "moves": [{"i": i, "t": mv["t"], "move": mv["move"], "label": label(f["where"], mv["move"]), "sit": mv["sit"],
                          "situation": SITUATIONS[mv["sit"]], "taught": i in f["taught"]} for i, mv in enumerate(f["moves"])]}
              for f in reversed(m.get("fights") or []) if now - f["at"] < TEACH_WINDOW]
    return {"fights": fights, "left_today": max(0, TEACH_DAY - used), "per_day": TEACH_DAY}
