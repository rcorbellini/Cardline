"""Chamar os amigos no chefão de evento (a sugestão #18 da caixa, `docs/bichinho-sugestoes/18-chamar-amigos.md`, seção 14).

O Berrante (`petshop.berrante`) leva os bichinhos de verdade dos amigos de laço (Parceiros ou mais, no máximo três) até o
lugar do chefão do evento. Não há eco nem cópia: o chamado é só mover o bichinho do amigo (`pet._travel`), e o resto é o
que já existe. A conta dele roda a defesa e grava o dano dele, o prêmio sai por `petdefense.collect_boss`, igual ao de quem
foi sozinho. O que este módulo faz de novo:

- `preview`: a prévia obrigatória e só de leitura (quem vem, o que cada um larga, quanto ajuda e se o time derruba o
  chefão). Gasta nada e não grava nada. É a mesma conta do time e da rodada (`petdefense.team` e `forecast`).
- `call`: o chamado, tudo ou nada numa transação. Se algo mudou entre a prévia e a confirmação, `Stale` leva a prévia nova.
- `home`: a volta sozinha, no fim do chefão (cai ou vai embora), ao lugar de onde ele veio.
- `take_back`: o "Tirar de lá", que o dono do bichinho faz quando quiser. O berrante volta se o último sai antes da
  primeira rodada.

A Reunião dos Filhos (os três chefões de evento) também vale (03/12/2026, o dono): `_reunion` a entrega como um chefão só, com um
`slot` de chamado dela, e a volta é quando os três caem ou ela acaba (`called.slots`). Sem a previsão de um chefão só: cada irmão
tem a vida dele e cada conta o foco dela.

Só é chamável quem está na defesa normal de um lugar (decisão do dono, 24/11/2026): nunca quem está na Arena, na
expedição ou num chefão. Por isso a volta é simples: o que ele fazia (defender o lugar) é o que volta a fazer. O estado
fica no JSON do bichinho (`called` no do amigo, `call` no de quem chamou, `called_off` no de quem se tirou), então o
esquema não muda.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sqlite3
from datetime import datetime

from . import auth, feed, notify, pet, petdefense, petgear, petshop

MIN_BOND = 2  # o laço mínimo do amigo que vem: Parceiros (12 combos juntos)
HELP_STRONG, HELP_SOME, HELP_LITTLE = .20, .01, .0001  # a fração da vida que sobra que cada veredito pede (forte, ajuda, pouco)
REFUND_RULE = "O berrante volta se todos saírem antes da primeira rodada (100 segundos)."


class Stale(Exception):
    """O que a pessoa viu na prévia mudou antes de ela confirmar: nada foi gasto, e `preview` traz o que vale agora."""

    def __init__(self, message: str, preview: dict):
        super().__init__(message)
        self.preview = preview


def _hhmm(ts: float) -> str:
    return datetime.fromtimestamp(ts).strftime("%H:%M")


def _verdict(share: float) -> str:
    """O quanto da vida que sobra um amigo tira até o fim do chefão: forte, ajuda, pouco ou nada."""
    return "forte" if share >= HELP_STRONG else "ajuda" if share >= HELP_SOME else "pouco" if share >= HELP_LITTLE else "nada"


def _boss_for(con: sqlite3.Connection, state: dict, now: float) -> dict | None:
    """O chefão do chamado: o que está no lugar de quem chama (o de evento ou o chamado no covil, por qualquer conta), e,
    se ele não está num lugar com chefão, o de evento do ar (a prévia manda ele até lá)."""
    here = petdefense.present(con, state["place"], now) if state["place"] in petdefense.OF else None
    return here or _reunion(con, now) or petdefense.boss_at(now)


def _reunion(con: sqlite3.Connection, now: float) -> dict | None:
    """A Reunião dos Filhos de agora como um chefão só para o chamado (03/12/2026, o dono: o berrante nos três chefes de evento): o
    lugar dela, até quando fica e o `slot` de chamado dela (o quarto da conta de `petreunion.slot_of`, que os três irmãos não usam:
    "um chamado por chefão" vale para a Reunião inteira). Os amigos chamados lutam como todo bichinho no lugar (`petdefense.advance`)."""
    from . import petreunion
    rv = petreunion.live(con, (petreunion.at(now) or {}).get("place", ""), now)
    if rv is None:
        return None
    return {"slot": petreunion.slot_of(rv["rslot"], len(petreunion.ORDER)), "slots": rv["slots"], "place": rv["place"], "start": rv["start"],
            "end": rv["end"], "label": "Reunião dos Filhos", "art": "a", "key": "reuniao", "reunion": True, "bros": rv["bros"]}


def _life(con: sqlite3.Connection, boss: dict, now: float) -> dict:
    """A vida do chefão do chamado. Na Reunião, a soma dos três irmãos (em pontos); ela cai quando os três caíram."""
    if not boss.get("reunion"):
        return petdefense.boss_life(con, boss)
    bros = boss["bros"]
    return {"hp": sum(b["hp"] for b in bros if b["alive"]), "hp_max": sum(b["hp_max"] for b in bros), "synced": True,
            "done": None if any(b["alive"] for b in bros) else now}


def _called_now(state: dict, now: float) -> dict | None:
    c = state.get("called")
    return c if c and (c.get("until") or 0) > now else None


def _fresh(row: sqlite3.Row, state: dict, place: str) -> dict:
    """O estado como se ele estivesse no lugar, acordado (a conta da prévia; nada disso vai para o banco)."""
    out = copy.deepcopy(state)
    out["place"], out["sleep_until"] = place, 0.0
    out.pop("trip", None)
    return out


def _why_not(con: sqlite3.Connection, caller: auth.User, friend: sqlite3.Row, st: dict, boss: dict, now: float) -> str | None:
    """Por que o bichinho do amigo não pode vir agora (None se pode). A ordem é a de quem aparece primeiro na vida dele."""
    other = auth.get_user(con, friend["user_id"])
    if other is None or caller.id not in feed.visible(con, other) or other.id not in feed.visible(con, caller):
        return "vocês não se veem: o perfil de um não está aberto para o outro"
    if st["dead"]:
        return "morreu"
    place, called = st["place"], st.get("called")
    if called:
        if (called.get("until") or 0) > now:
            return "já foi chamado e já está lá"
        return "ainda está voltando de um chamado"
    if st.get("called_off") == boss["slot"]:
        return "se tirou deste chefão"
    if st.get("trip"):
        return "está em expedição"
    if place == pet.ARENA:
        return "está na Arena"
    if place == boss["place"]:
        return "já está lá"
    if place not in petdefense.OF:
        return f"não está defendendo um lugar (está {pet._at(place)})"
    live = petdefense.present(con, place, now)
    if live is not None and (petdefense.boss_life(con, live)["done"] is None or petdefense.boss_life(con, live)["done"] > now):
        return "está em outro chefão"
    if pet.locked_for(st, boss["place"]) and not petdefense.event_open(con, boss["place"], now):  # o de evento abre a fronteira
        return f"ainda não pode ir {pet._to(boss['place'])}: abre no nível {pet.PLACES[boss['place']]['min']}"
    if pet.asleep(st, now):
        return f"dorme até as {_hhmm(st['sleep_until'])}"
    if st["health"] < 30:
        return "está doente"
    return None


def _world(con: sqlite3.Connection, place: str, now: float, row: sqlite3.Row, state: dict) -> dict[int, tuple]:
    """As contas que batem no chefão agora, uma por conta: quem está no lugar e acordado, e quem chama (lá ou como se
    estivesse)."""
    out = {row["user_id"]: (row, _fresh(row, state, place))}
    for r in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} AND place = ?", (place,)):
        if r["user_id"] in out:
            continue
        st = pet._open(r, now)
        if not st["dead"] and not pet.asleep(st, now) and not st.get("trip"):
            out[r["user_id"]] = (r, st)
    return out


def _cost(con: sqlite3.Connection, user_id: int, state: dict, now: float) -> dict:
    have = petgear.mats(con, user_id).get("berrante", 0)
    lvl = petshop.level(con, user_id, "ferreiro")
    price = petshop.berrante_price(state, pet._day(now), lvl)
    return {"item": "berrante", "have": have, "price_today": price, "sold_left_today": len(petshop.berrante_prices(lvl)) - petshop.daily(state, pet._day(now))["n"].get("berrante", 0),
            "can_pay": have >= 1, "buy_hint": "barraca do Ferreiro, na Feira"}


def preview(con: sqlite3.Connection, user_id: int, now: float | None = None, picks: list[int] | None = None) -> dict:
    """A prévia do chamado: o chefão do lugar (o de evento ou o chamado no covil), o custo, cada amigo de laço (quem vem, quem não pode e por quê, o que cada um
    larga e quanto ajuda), o time com eles e sem eles, e `ver`, a marca do que foi visto (o `POST` a confere). Só lê.
    `picks` são os amigos marcados (sem ele, os três melhores que podem vir)."""
    now = pet._ts(now)
    row, state = pet._mine(con, user_id, now)
    caller = auth.get_user(con, user_id)
    out = {"boss": None, "cost": _cost(con, user_id, state, now), "friends": [], "team": None, "can_call": False, "why_not": [],
           "refund_rule": REFUND_RULE, "ver": None, "go_to": None, "selected": [], "need_ack": False}
    caller_ok = True  # o lado de quem chama (o chefão, o lugar, o sono, um chamado por chefão); o resto é o dos amigos e do berrante
    boss = _boss_for(con, state, now)
    if boss is None:
        out["why_not"].append("Não há chefão no ar agora.")
        out["caller_ok"] = False
        return out
    life = _life(con, boss, now)
    place = boss["place"]
    left = max(0.0, boss["end"] - now)
    if life["done"] is not None and life["done"] <= now:
        out["why_not"].append("O chefão já caiu.")
        caller_ok = False
    if state["place"] != place or state.get("trip"):
        out["go_to"] = place
        out["why_not"].append(f"O chamado é {petdefense.IN[place]}, no lugar do chefão: leve {row['name']} até lá (ir não gasta energia).")
        caller_ok = False
    elif pet.asleep(state, now):
        out["why_not"].append(f"{row['name']} está dormindo: acorde-o para chamar.")
        caller_ok = False
    if (state.get("call") or {}).get("slot") == boss["slot"]:
        out["why_not"].append("Você já chamou os amigos neste chefão: é um chamado por chefão.")
        caller_ok = False
    out["boss"] = {"label": boss["label"], "place": place, "place_label": pet.PLACES[place]["label"], "where": petdefense.IN[place], "slot": boss["slot"],
                   "ends_at": petdefense._iso(boss["end"]), "hp": round(life["hp"]), "hp_max": round(life["hp_max"]),
                   "hp_pct": round(100 * life["hp"] / max(1.0, life["hp_max"]), 2), "time_left_min": round(left / 60),
                   "rounds_left": int(left // petdefense.LEVEL_TIME), "down": life["done"] is not None}
    # os amigos de laço (os de laço Parceiros ou mais, vivos e de outra conta)
    friends = []
    for key, tie in (state.get("bonds") or {}).items():
        level = pet.bond_level(tie.get("combos", 0))
        fr = con.execute("SELECT * FROM pets WHERE id = ?", (int(key),)).fetchone()
        if level < MIN_BOND or fr is None or fr["retired_at"] is not None or fr["user_id"] == user_id:
            continue
        st = pet._open(fr, now)
        why = "está na reserva" if fr["stash"] is not None else _why_not(con, caller, fr, st, boss, now)
        other = auth.get_user(con, fr["user_id"])
        item = petgear.worn(con, fr["id"])
        fighter = petdefense.fighter(fr, _fresh(fr, st, place), item, now, False, place, "evento" if life["synced"] else "pvm")
        if why is None and fighter["dmg"] <= 0:
            why = "não pode lutar agora"
        friends.append({"pet": fr["id"], "name": fr["name"], "handle": other.handle if other else None, "user": fr["user_id"],
                        "level": pet.level_of(st["xp"]), "element": fr["element"], "element_label": pet.ELEMENTS[fr["element"]]["label"],
                        "element2": st.get("element2"), "element2_label": pet.ELEMENTS[st["element2"]]["label"] if st.get("element2") else None,
                        "bond": {"level": level, "label": pet.bond_label(level), "combos": tie.get("combos", 0)},
                        "doing": _doing(con, fr, st, now), "can": why is None, "why_not": why,
                        "_row": fr, "_state": st, "_power": fighter["dmg"] * fighter["rate"]})
    friends.sort(key=lambda f: (not f["can"], -f["bond"]["level"], -f["_power"], f["pet"]))
    able = [f for f in friends if f["can"]]
    chosen = [f for f in able if f["pet"] in picks][:petdefense.HELPERS] if picks is not None else able[:petdefense.HELPERS]
    for f in friends:
        f["comes"] = f in chosen
        f["leaves"] = (f"larga a defesa {pet._from(f['_state']['place'])} e vai para {pet._to(place)} até as {_hhmm(boss['end'])}; volta sozinho"
                       if f["can"] else None)
    out["selected"] = [f["pet"] for f in chosen]
    # as contas: quanto a vida cai por rodada com os presentes de hoje, e com os que viriam
    if boss.get("reunion"):  # a Reunião não tem a conta de um chefão só (cada irmão tem a sua vida e o foco de cada conta): sem previsão
        for f in friends:
            f["help"] = None
        if chosen:
            out["ver"] = hashlib.sha1(json.dumps([boss["slot"], sorted(f["pet"] for f in chosen)]).encode()).hexdigest()[:16]
    elif life["done"] is None and left > 0 and life["hp"] > 0:
        out["team"], helps = _forecast(con, row, state, now, boss, life, left, able, chosen)
        for f in friends:
            f["help"] = helps.get(f["pet"])
        if chosen:
            out["ver"] = _ver(boss, chosen, out["team"], helps)
    else:
        for f in friends:
            f["help"] = None
    for f in friends:
        f.pop("_row"), f.pop("_state"), f.pop("_power")
    out["friends"] = friends
    if not able:
        out["why_not"].append("Nenhum amigo seu pode vir agora.")
    elif not chosen:
        out["why_not"].append("Marque pelo menos um amigo.")
    if not out["cost"]["can_pay"]:
        prices = petshop.berrante_prices(petshop.level(con, user_id, "ferreiro"))
        out["why_not"].append(f"Você não tem berrante. A barraca do Ferreiro, na Feira, vende ({'/'.join(f'{p:,}'.replace(',', '.') for p in prices)} moedas, {len(prices)} por dia).")
    out["can_call"] = not out["why_not"]
    out["caller_ok"] = caller_ok
    out["need_ack"] = bool(out["team"] and out["team"]["verdict"] in ("pouco", "nada"))
    return out


def _doing(con: sqlite3.Connection, fr: sqlite3.Row, st: dict, now: float) -> str:
    """O que o bichinho do amigo faz hoje, em uma frase."""
    if st.get("trip"):
        return "está em expedição"
    if st["place"] == pet.ARENA:
        return "está na Arena"
    if st["place"] in petdefense.OF:
        best = petdefense.load(con, fr["user_id"], st["place"], now)["best"]
        return f"defende {pet._to(st['place'])}" + (f" (recorde {best:,})".replace(",", ".") if best else "")
    return f"está {pet._at(st['place'])}"


def _forecast(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float, boss: dict, life: dict, left: float,
              able: list[dict], chosen: list[dict]) -> tuple[dict, dict]:
    """O que o time tira do chefão até ele ir embora, sem os amigos e com os marcados, e quanto cada um que pode vir tiraria
    sozinho. É a conta da rodada (`petdefense.forecast`, a parte de cada conta e o redutor do chefão): a vida do chefão perde a
    soma das partes de quem bate nele, por rodada. Cada fração é da vida que sobra agora."""
    place, hp = boss["place"], life["hp"]
    world = _world(con, place, now, row, state)

    def extra_of(f: dict) -> tuple:
        called = {"by": row["user_id"], "slot": boss["slot"], "until": boss["end"]}
        return (f["_row"], _fresh(f["_row"], f["_state"], place) | {"called": called})

    def total(extra: tuple, accounts: dict) -> float:
        return sum(petdefense.forecast(con, r, s, now, extra) for r, s in accounts.values())

    def share(per_round: float) -> float:
        return per_round * left / petdefense.LEVEL_TIME / hp

    without = total((), world)
    extras = tuple(extra_of(f) for f in chosen)
    with_world = dict(world) | {f["user"]: (f["_row"], extras[i][1]) for i, f in enumerate(chosen)}
    with_total = total(extras, with_world)
    helps = {}
    for f in able:
        helps[f["pet"]] = _help(share(petdefense.forecast(con, f["_row"], _fresh(f["_row"], f["_state"], place), now)))
    w0, w1 = share(without), share(with_total)
    falls0, falls1 = w0 >= 1, w1 >= 1
    gain = w1 - w0
    verdict = "derruba" if falls1 and not falls0 else "ajuda" if gain >= HELP_SOME or falls1 else "pouco" if gain >= HELP_LITTLE else "nada"
    rate = lambda s: round(100 * s, 4 if s < .01 else 2)  # noqa: E731
    team = {"without": {"pct_of_remaining": rate(w0), "falls": falls0, "minutes_to_fall": _minutes(hp, without)},
            "with": {"pct_of_remaining": rate(w1), "falls": falls1, "minutes_to_fall": _minutes(hp, with_total)}, "verdict": verdict}
    return team, helps


def _help(share: float) -> dict:
    return {"pct_of_remaining": round(100 * share, 4 if share < .01 else 2), "verdict": _verdict(share)}


def _minutes(hp: float, per_round: float) -> int | None:
    """Em quantos minutos o chefão cai com esse ritmo (None se nunca)."""
    return None if per_round <= 0 else round(hp / per_round * petdefense.LEVEL_TIME / 60)


def _ver(boss: dict, chosen: list[dict], team: dict, helps: dict) -> str:
    """A marca do que a pessoa viu: o chefão, quem vem e a classe de cada veredito (não o número, que muda a cada segundo)."""
    seen = [boss["slot"], sorted(f["pet"] for f in chosen), team["verdict"], team["with"]["falls"], team["without"]["falls"],
            sorted((f["pet"], helps[f["pet"]]["verdict"]) for f in chosen)]
    return hashlib.sha1(json.dumps(seen).encode()).hexdigest()[:16]


# --- o chamado ------------------------------------------------------------------------------------

def call(con: sqlite3.Connection, user_id: int, picks: list[int], ver: str | None, understood: bool = False, now: float | None = None) -> dict:
    """Chama os amigos marcados: tudo ou nada, numa transação. Antes de gastar, confere de novo o que a pessoa viu: se algum
    sumiu, foi tirado, ou o veredito do time mudou, recusa o chamado inteiro (`Stale`, com a prévia nova) e o berrante fica.
    Um chamado parcial (pagar e vir só um de três) seria "achei que vinham vários e veio um fraco" sem a pessoa ter visto."""
    now = pet._ts(now)
    pv = preview(con, user_id, now, picks)
    if not picks:
        raise ValueError("Marque pelo menos um amigo para chamar.")
    if len(picks) > petdefense.HELPERS:
        raise ValueError(f"São no máximo {petdefense.HELPERS} amigos por chamado.")
    if not pv["cost"]["can_pay"]:
        raise ValueError("Você não tem berrante. O ferreiro vende, na Feira.")
    if not pv["caller_ok"]:
        raise ValueError(pv["why_not"][0])
    if sorted(pv["selected"]) != sorted(picks) or len(picks) != len(set(picks)):
        raise Stale("Alguém da sua lista mudou: veja de novo quem vem antes de gastar o berrante.", pv)
    if ver != pv["ver"]:
        raise Stale("O chefão ou o time mudou desde a prévia: veja de novo antes de gastar o berrante.", pv)
    if pv["need_ack"] and not understood:
        raise ValueError("Esses amigos quase não ajudam. Marque que você entendeu para gastar o berrante assim mesmo.")
    row, state = pet._mine(con, user_id, now)
    boss = _boss_for(con, state, now)
    me = auth.get_user(con, user_id)
    names = []
    with con:
        if not petgear.take(con, user_id, "berrante", 1, "chamado"):
            raise ValueError("Você não tem berrante. O ferreiro vende, na Feira.")
        for pid in picks:
            names.append(_bring(con, pid, me, boss, now))
        state["call"] = {"slot": boss["slot"], "at": now, "pets": list(picks), "berrante": 1}
        pet._event(con, row, "call", f"{row['name']} tocou o berrante {petdefense.IN[boss['place']]} e chamou {pet._names(names)}.", now)
        pet._save(con, row, state, now)
    until = "os três caírem ou a Reunião acabar" if boss.get("reunion") else "o chefão cair ou ir embora"
    for_ = f" para {petdefense.boss_the(boss)}" if boss.get("reunion") else ""
    return {"called": names, "text": f"{pet._names(names)} {'veio' if len(names) == 1 else 'vieram'} {petdefense.IN[boss['place']]}{for_}: ficam até {until}."}


def _bring(con: sqlite3.Connection, pet_id: int, me: auth.User, boss: dict, now: float) -> str:
    """Leva o bichinho do amigo ao lugar do chefão (a viagem de sempre, que paga a defesa de antes), guarda o chamado e avisa
    o dono dele. A gravação só pega se ninguém mexeu nele agora: senão desfaz tudo (o berrante também)."""
    fr = con.execute("SELECT * FROM pets WHERE id = ? AND " + pet.LIVE, (pet_id,)).fetchone()
    if fr is None:
        raise Stale("Alguém da sua lista saiu.", preview(con, me.id, now))
    st = pet._open(fr, now)
    before = pet.stage_of(st["xp"])[0]
    origin = st["place"]
    pet._travel(con, fr, st, boss["place"], now)
    st["called"] = {"by": me.id, "by_handle": f"@{me.handle}", "slot": boss["slot"], "place": boss["place"], "from": origin, "at": now, "until": boss["end"]}
    if boss.get("reunion"):
        st["called"]["slots"] = boss["slots"]  # os três irmãos: a volta é quando os três caem (como a visita à fronteira)
    pet._grow(con, fr, st, before, now)
    if not con.execute("UPDATE pets SET state = ?, updated_at = ?, place = ? WHERE id = ? AND state = ?",
                       (json.dumps(st), pet._iso(now), st["place"], fr["id"], fr["state"])).rowcount:
        raise Stale("Alguém da sua lista mexeu no bichinho agora: veja de novo quem vem.", preview(con, me.id, now))
    until = "os três caírem ou a Reunião acabar" if boss.get("reunion") else "o chefão cair ou ir embora"
    text = (f"@{me.handle} chamou {fr['name']} para {petdefense.boss_the(boss)} {petdefense.IN[boss['place']]}. Ele fica até {until} "
            f"(às {_hhmm(boss['end'])}) e volta sozinho para {pet._to(origin)}. O prêmio é o de quem foi sozinho.")
    pet._event(con, fr, "call", text, now)
    notify.add(con, fr["user_id"], "pet", text, link="#/inicio/bichinho")
    return fr["name"]


# --- a volta --------------------------------------------------------------------------------------

def home(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """A volta sozinha: o chefão do chamado caiu ou foi embora, e o bichinho volta ao lugar de onde veio (a viagem de sempre,
    que conta as rodadas até agora antes de sair: o dano de antes da queda entra no prêmio). Idempotente: sem `called`, nada.
    Devolve se mudou o bichinho (quem chama grava)."""
    c = state.get("called")
    if not c:
        return False
    slots = c.get("slots")  # a Reunião: os três irmãos
    if slots:
        dones = [r["done"] for r in con.execute(f"SELECT done FROM pet_bosses WHERE slot IN ({','.join('?' * len(slots))})", slots)]
        fell = len(dones) == len(slots) and all(t is not None and t <= now for t in dones)
    else:
        boss = con.execute("SELECT done FROM pet_bosses WHERE slot = ?", (c["slot"],)).fetchone()
        fell = boss is not None and boss["done"] is not None and boss["done"] <= now
    if not fell and now < (c.get("until") or 0):
        return False
    back = c["from"] if c.get("from") in pet.PLACES else "praca"
    pet._travel(con, row, state, back, now)
    who = "os três filhos da Reunião" if slots else petdefense.boss_the(petdefense.BOSSES[c['place']])
    gone = ("caíram" if fell else "foram embora") if slots else ("caiu" if fell else "foi embora")
    pet._event(con, row, "call", f"{row['name']} voltou para {pet._to(back)}: {who} {gone}.", now)
    return True


def take_back(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> dict:
    """O "Tirar de lá": o dono do bichinho chamado o leva de volta quando quiser (a ação `voltar_chamado`). Não passa pelo "ir"
    comum, de propósito: o teimoso empaca e o sono barra, e a pessoa pediu para tirar a qualquer hora. Neste chefão ele não é
    chamado de novo. Se foi o último e saiu antes da primeira rodada, o berrante volta para quem chamou (uma vez)."""
    c = state.get("called")
    if not c:
        raise ValueError(f"{row['name']} não foi chamado por ninguém.")
    back = c["from"] if c.get("from") in pet.PLACES else "praca"
    pet._travel(con, row, state, back, now)
    state["called_off"] = c["slot"]
    text = f"{row['name']} voltou para {pet._to(back)}. Neste chefão ele não é chamado de novo."
    pet._event(con, row, "call", text, now)
    refunded = _refund(con, row, c, now)
    caller = pet.active(con, c["by"])
    if caller is not None:
        owner = auth.get_user(con, row["user_id"])
        pet._event(con, caller, "call", f"{row['name']}, o bichinho de {'@' + owner.handle if owner else 'um amigo'}, saiu do chamado"
                   + (": o berrante voltou para você." if refunded else "."), now)
    return {"text": text + (" Quem chamou recebeu o berrante de volta." if refunded else ""), "pose": "walk"}


def _refund(con: sqlite3.Connection, friend: sqlite3.Row, c: dict, now: float) -> bool:
    """O berrante volta a quem chamou se o último chamado sai antes da primeira rodada (a de `LEVEL_TIME`): ninguém ajudou.
    Só uma vez por chamado. A gravação no bichinho de quem chamou é por comparação (ele pode estar sendo cuidado agora)."""
    caller = pet.active(con, c["by"])
    if caller is None:
        return False
    raw = json.loads(caller["state"])
    mine = raw.get("call")
    if not mine or mine.get("slot") != c["slot"] or mine.get("refunded") or now - mine["at"] >= petdefense.LEVEL_TIME or friend["id"] not in mine["pets"]:
        return False
    for pid in mine["pets"]:
        if pid == friend["id"]:
            continue
        other = con.execute("SELECT state FROM pets WHERE id = ? AND " + pet.LIVE, (pid,)).fetchone()
        if other is not None and _called_now(json.loads(other["state"]), now):  # ainda tem um amigo lá: o chamado serviu
            return False
    raw["call"] = mine | {"refunded": True}
    if not con.execute("UPDATE pets SET state = ? WHERE id = ? AND state = ?", (json.dumps(raw), caller["id"], caller["state"])).rowcount:
        return False
    petgear.give(con, c["by"], "berrante", 1, "chamado_devolvido")
    return True
