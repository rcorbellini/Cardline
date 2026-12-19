"""Os Momentos Formadores: o que ele viveu e o que o jogador decidiu por ele (o passo F2 da ficha, `docs/bichinho-ficha.md`,
seção 5.1). Os três primeiros: as derrotas seguidas, a primeira grande vitória e o aliado que ele salvou.

O dono (19/12/2026): "quais momentos ele vivenciou que marcou ele? Quais decisões o jogador fez por ele (estilo the
Witcher) que não tem volta e ajudam a moldar". E, sobre o nascimento, a mesma regra vale aqui: nada de bônus por contexto;
o que muda é quem ele é, e quem ele é muda o que ele faz.

- **O detector** lê o que a luta já calcula: o desafio (`pet.battle`) e o ciclo da Arena (`pet._close_cycle`) chamam
  `after_duel` e `after_cycle`. O momento abre quando o padrão aparece: três derrotas seguidas no desafio contra quem tem a
  força dele (as do gap não contam: `EQUAL`), a primeira vitória sobre alguém muito mais forte (`STRONGER`, uma vez na
  vida) e o socorro que segurou de pé um aliado que estava apanhando (a reserva de vida, a cura, o ombro ou a bolha, sem ele
  cair logo depois).
- **A escolha** vale uma vez e não tem volta (`answer`). Cada resposta move os eixos dele (`petidentity.shift`, pela
  plasticidade da fase e pela Emoção: o intenso sente mais) e deixa uma **Marca** (`MARKS`), que tem dois lados como os
  traços de nascença. A Coragem, o Laço, a Curiosidade e a Emoção já pesam na rede; as Marcas entram nas decisões com o
  motor de comportamento (F5), como inclinações.
- **Sem resposta:** depois de `OPEN_DAYS` dias, ele decide sozinho, pelo jeito dele (`settle`): a resposta que mais combina
  com os eixos de agora. O diário diz que foi ele, e a escolha nunca é inventada como sendo do dono.
- **As proteções:** um momento aberto por vez, no mínimo `GAP_DAYS` dias entre um e outro, nunca o mesmo duas vezes
  seguidas, e a grande vitória uma vez só.

Tudo fica em `state.moments` (o aberto, a história, as Marcas, as Paixões e a contagem das derrotas): não há tabela nova.
"""

from __future__ import annotations

from . import petidentity

VERSION = 1
DAY = 86400.0
OPEN_DAYS = 3  # quantos dias o momento espera a resposta do dono
GAP_DAYS = 2  # no mínimo, tantos dias entre um momento e o próximo
EQUAL = 3.0  # a diferença de Poder (`rating`, em dB: 3 é o dobro) até onde o rival tem a força dele
STRONGER = 5.0  # a partir daqui o rival é muito mais forte (mais ou menos o triplo do Poder)
STREAK = 3  # quantas derrotas seguidas contra iguais abrem o momento
SAVE_WINDOW = (3.0, 6.0)  # o aliado apanhava nos segundos antes do socorro e não caiu nos segundos depois
SAVE_SHARE = .15  # a cura, o ombro e a bolha contam a partir de tanto da vida do aliado
PASSION_MAX = 20

# (o nome, virtude ou ferida, o lado bom, o custo, como se cura (a ferida))
MARKS = {
    "resiliente": ("Resiliente", "virtude", "Depois de perder, não larga o que funcionava.",
                   "Às vezes insiste no que não está dando certo.", None),
    "aprendeu_a_mudar": ("Aprendeu a mudar", "virtude", "Quando não dá certo, tenta outro jeito.",
                         "Às vezes troca de jeito cedo demais.", None),
    "desacreditado": ("Desacreditado", "ferida", "Não se mete em briga que não precisa.",
                      "Hesita contra quem tem a força dele.", "uma vitória difícil"),
    "confiante": ("Confiante", "virtude", "Encara o mais forte de cabeça erguida.",
                  "Às vezes subestima o perigo.", None),
    "pe_no_chao": ("Pé no chão", "virtude", "Não se ilude com uma vitória.",
                   "Custa a acreditar que pode mais.", None),
    "do_time": ("Do time", "virtude", "Divide as vitórias e luta pelos que estão junto.",
                "Sozinho, rende menos.", None),
    "guardiao": ("Guardião", "virtude", "Larga o alvo para cobrir quem está caindo.",
                 "Às vezes esquece de cuidar de si.", None),
    "primeiro_eu": ("Primeiro eu", "virtude", "Não se arrisca à toa pelos outros.",
                    "Os aliados contam menos com ele.", None),
}

# o catálogo: o nome, o conflito (nas palavras dele), o que aconteceu e as respostas, cada uma com o que ela diz, os eixos
# que move e a Marca que deixa
MOMENTS = {
    "derrotas": {
        "label": "Derrotas seguidas",
        "ask": "Será que eu sou forte o suficiente?",
        "what": "{name} perdeu {n} seguidas para quem tem a força dele.",
        "choices": {
            "persistir": ("Vamos de novo", "Perder faz parte.", {"coragem": .15, "emocao": -.1}, "resiliente"),
            "repensar": ("Treinar e voltar diferente", "Do mesmo jeito não dá.", {"curiosidade": .15, "disciplina": .1}, "aprendeu_a_mudar"),
            "deixar": ("Não precisa provar nada", "Lutar não é tudo.", {"coragem": -.15, "laco": .1}, "desacreditado"),
        },
    },
    "grande_vitoria": {
        "label": "A primeira grande vitória",
        "ask": "Foi sorte ou fui eu?",
        "what": "{name} venceu {rival}, muito mais forte que ele.",
        "choices": {
            "foi_voce": ("Foi você", "Você é forte.", {"orgulho": .2, "coragem": .1}, "confiante"),
            "sorte": ("Foi sorte, e que sorte", "Ninguém vence sempre.", {"orgulho": -.1, "emocao": -.05}, "pe_no_chao"),
            "juntos": ("Foi a gente junto", "Ninguém vence sozinho.", {"laco": .15, "orgulho": -.05}, "do_time"),
        },
    },
    "salvou": {
        "label": "Salvou um aliado",
        "ask": "Valeu a pena se arriscar pelo outro?",
        "what": "{name} segurou {ally} de pé quando ia cair.",
        "choices": {
            "ninguem_fica": ("Ninguém fica para trás", "Faria de novo.", {"laco": .2, "coragem": .05}, "guardiao"),
            "cuide_de_si": ("Valeu, mas cuide de você", "Primeiro você inteiro.", {"laco": -.1, "coragem": -.05}, "primeiro_eu"),
        },
    },
}


def book(state: dict) -> dict:
    """O caderno dos momentos no estado (criado na primeira vez)."""
    m = state.get("moments")
    if not m or m.get("v") != VERSION:
        m = state["moments"] = {"v": VERSION, "open": None, "log": [], "marks": {}, "passions": {}, "streak": 0,
                                "diary": [], "last": None, "n": 0}
    return m


def _can_open(m: dict, kind: str, now: float) -> bool:
    if m["open"]:
        return False
    last = m["last"]
    if last and (now - last["at"] < GAP_DAYS * DAY or last["kind"] == kind):
        return False
    return not (kind == "grande_vitoria" and any(e["kind"] == kind for e in m["log"]))


def _offer(state: dict, kind: str, now: float, **ctx) -> dict | None:
    """Abre o momento, se as proteções deixam. Devolve o aberto (para o diário e o aviso)."""
    m = book(state)
    if not _can_open(m, kind, now):
        return None
    m["n"] += 1
    m["open"] = {"id": f"{kind}:{m['n']}", "kind": kind, "at": round(now), "until": round(now + OPEN_DAYS * DAY), "ctx": ctx}
    m["last"] = {"kind": kind, "at": round(now)}
    return m["open"]


def _heal(m: dict, now: float, why: str) -> None:
    for key, mark in m["marks"].items():
        if MARKS[key][4] and not mark.get("healed"):
            mark["healed"] = round(now)
            mark["healed_by"] = why


def after_duel(state: dict, mine: float, theirs: float, won: bool, rival: str, now: float) -> dict | None:
    """O desafio, um contra um: `mine` e `theirs` são o Poder (`rating`) dele e do rival. Conta as derrotas seguidas
    contra iguais, cura a ferida com uma vitória difícil e abre o momento quando for a hora."""
    m = book(state)
    gap = theirs - mine
    if won:
        m["streak"] = 0
        if gap >= 0:
            _heal(m, now, f"venceu {rival}")
        if gap >= STRONGER:
            return _offer(state, "grande_vitoria", now, rival=rival)
        return None
    if abs(gap) > EQUAL:  # a derrota pelo gap (ou contra quem é muito mais fraco) não conta e não zera
        return None
    m["streak"] += 1
    if m["streak"] >= STREAK:
        opened = _offer(state, "derrotas", now, n=m["streak"])
        if opened:
            m["streak"] = 0
        return opened
    return None


def after_cycle(state: dict, i: int, replay: dict, ratings: list[float], names: list[str], champ: int, now: float) -> dict | None:
    """O ciclo da Arena, do lado de `i`: o campeão que venceu alguém muito mais forte na areia e o socorro que segurou um
    aliado de pé."""
    if i == champ and ratings and max(r for j, r in enumerate(ratings) if j != i) - ratings[i] >= STRONGER:
        j = max((j for j in range(len(ratings)) if j != i), key=lambda j: ratings[j])
        opened = _offer(state, "grande_vitoria", now, rival=names[j])
        if opened:
            return opened
    ally = saved(replay, i)
    if ally is not None:
        return _offer(state, "salvou", now, ally=names[ally], ally_index=ally)
    return None


def saved(replay: dict, i: int) -> int | None:
    """O aliado que `i` segurou de pé: a reserva de vida (o salvamento de quem cairia), ou a cura, o ombro ou a bolha grandes
    enquanto ele apanhava, sem ele cair logo depois. Devolve o índice do aliado (o primeiro), ou None."""
    hp = replay.get("hp_max") or []
    before, after = SAVE_WINDOW
    for t, src, j, kind, amount, *_ in replay.get("support") or ():
        if src != i or j == i:
            continue
        if kind != "reserve":
            if kind not in ("heal", "cover", "shield") or j >= len(hp) or amount < SAVE_SHARE * hp[j]:
                continue
            if not any(t - before <= s[0] <= t and s[2] == j and s[1] != j and s[3] > 0 for s in replay.get("shots", ())):
                continue
        if any(t < d[0] <= t + after and d[1] == j for d in replay.get("downs", ())):
            continue
        return j
    return None


def answer(state: dict, seed: int, stage: str, choice: str, now: float, by: str = "dono") -> dict:
    """A escolha: vale uma vez e não tem volta. Move os eixos, deixa a Marca (e, no aliado salvo, a Paixão por ele) e
    guarda na história. `by` é quem escolheu: o dono ou ele mesmo (`settle`)."""
    m = book(state)
    o = m["open"]
    if not o:
        raise ValueError("Não há momento esperando resposta.")
    moment = MOMENTS[o["kind"]]
    if choice not in moment["choices"]:
        raise ValueError("Essa resposta não é deste momento.")
    label, says, shifts, mark = moment["choices"][choice]
    moved = {}
    for axis, delta in shifts.items():
        moved[axis] = petidentity.shift(state, seed, axis, delta, f"momento:{o['id']}", now, stage)
    m["marks"].setdefault(mark, {"at": round(now), "from": o["id"]})
    if o["kind"] == "salvou" and choice == "ninguem_fica":
        p = m["passions"].setdefault(o["ctx"]["ally"], {"kind": "amizade", "v": 0, "since": round(now)})
        p["v"] = min(PASSION_MAX, p["v"] + 4)
    entry = {"id": o["id"], "kind": o["kind"], "at": o["at"], "chosen_at": round(now), "choice": choice, "by": by,
             "ctx": o["ctx"], "moved": moved, "mark": mark}
    m["log"].append(entry)
    m["open"] = None
    return entry


def own_choice(state: dict, seed: int, kind: str) -> str:
    """O que ele escolheria sozinho: a resposta que mais combina com quem ele é agora (os eixos de agora vezes o que cada
    resposta move). Sempre a mesma para o mesmo jeito."""
    now = petidentity.axes(state, seed)
    choices = MOMENTS[kind]["choices"]
    return max(choices, key=lambda c: (sum(now[a] * d for a, d in choices[c][2].items()), c))


def settle(state: dict, seed: int, stage: str, name: str, now: float) -> dict | None:
    """O momento que esperou `OPEN_DAYS` dias sem resposta: ele decide sozinho, pelo jeito dele. A linha do diário fica
    guardada para o próximo gravar (`diary`)."""
    m = state.get("moments")
    o = (m or {}).get("open")
    if not o or now < o["until"]:
        return None
    choice = own_choice(state, seed, o["kind"])
    entry = answer(state, seed, stage, choice, o["until"], by="ele")
    m["diary"].append(line(name, entry, MOMENTS[entry["kind"]]))
    return entry


def line(name: str, entry: dict, moment: dict) -> str:
    label, says, _, mark = moment["choices"][entry["choice"]]
    who = f"{name} decidiu sozinho" if entry["by"] == "ele" else "Você respondeu"
    return f"{moment['label']}: {who}: \"{label}. {says}\" Ficou a marca {MARKS[mark][0]}."


def opened_line(name: str, o: dict) -> str:
    moment = MOMENTS[o["kind"]]
    return f"Um momento para {name}: {moment['what'].format(name=name, **o['ctx'])} \"{moment['ask']}\""


def view(state: dict, name: str, now: float) -> dict:
    """Os momentos para a página e a API: o aberto (com as respostas e até quando espera), a história, as Marcas e as
    Paixões."""
    m = state.get("moments") or {}
    o = m.get("open")
    out = {"open": None, "log": [], "marks": [], "passions": []}
    if o:
        moment = MOMENTS[o["kind"]]
        out["open"] = {"id": o["id"], "kind": o["kind"], "label": moment["label"], "ask": moment["ask"],
                       "what": moment["what"].format(name=name, **o["ctx"]), "until": o["until"],
                       "hours_left": max(0, round((o["until"] - now) / 3600)),
                       "choices": [{"key": k, "label": c[0], "says": c[1],
                                    "moves": [{"axis": a, "sign": 1 if d > 0 else -1} for a, d in c[2].items()],
                                    "mark": MARKS[c[3]][0]} for k, c in moment["choices"].items()]}
    for e in reversed(m.get("log", [])):
        moment = MOMENTS[e["kind"]]
        c = moment["choices"][e["choice"]]
        out["log"].append({"id": e["id"], "kind": e["kind"], "label": moment["label"], "at": e["at"],
                           "what": moment["what"].format(name=name, **e["ctx"]), "choice": c[0], "says": c[1],
                           "by": e["by"], "mark": MARKS[e["mark"]][0], "moved": e["moved"]})
    for key, mk in (m.get("marks") or {}).items():
        label, kind, good, cost, cure = MARKS[key]
        out["marks"].append({"key": key, "label": label, "kind": kind, "good": good, "cost": cost, "cure": cure,
                             "healed": bool(mk.get("healed")), "at": mk["at"]})
    for who, p in (m.get("passions") or {}).items():
        out["passions"].append({"kind": p["kind"], "label": f"Amizade por {who}", "who": who, "value": p["v"], "max": PASSION_MAX})
    return out
