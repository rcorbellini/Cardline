"""A agenda dos eventos (10/12/2026): o que está acontecendo agora e o que vem nos próximos sete dias, em todos os lugares.

O dono: "Dentro de lugar poderia ter uma aba de eventos pra informar os evento atual e os próximos eventos programados
(uma semana pra frente?) os eventos acontecendo e covil invocados, e seus lugares. Sempre que puder uma invocação ou
agendamento do admin mostrar aqui também e informar que é uma sessão experimental para validação." E a sugestão #51 da
caixa: os avisos do chat ficavam desatualizados (o chefão anunciado já tinha caído, ou nem existia).

Nada aqui é regra nova: a agenda só lê os lugares em que o jogo já procura cada luta.

- o chefão de evento: `petdefense.boss_at`, que é uma função do tempo (o de amanhã já está sorteado hoje);
- os chamados no covil e a Rainha das Doze: as linhas de `pet_bosses` com dono que estão no campo;
- a Reunião dos Filhos: `petreunion.next_start` e `spec`;
- a Noite da Arena: `petnoite.nights`;
- as sessões do painel do administrador (`petsessions`): vêm com `experimental` e a potência, que muda a luta.

A rota (`GET /api/pet/eventos`) abre sem entrar: a agenda é a mesma para todo mundo e não tem dado de ninguém. Com a
conta, o chamado que é da própria conta vem com `mine`.
"""

from __future__ import annotations

import sqlite3

from . import pet, petdefense, petnoite, petreunion, petsessions

HORIZON = 7 * 86400.0  # até onde a agenda olha para a frente
EXPERIMENTAL = ("Sessão experimental: a equipe está testando esta luta para validar o jogo. A potência pode deixar o "
                "chefão mais forte ou mais fraco que o de sempre, e o prêmio sai igual, pela parte do dano.")
KINDS = {"evento": "Chefão de evento", "covil": "Chamado no covil", "rainha": "Rainha das Doze", "reuniao": "Reunião dos Filhos",
         "arena": "Noite da Arena"}


def _place(key: str) -> dict:
    return {"place": key, "place_label": pet.PLACES[key]["label"], "where": petdefense.IN.get(key, "na Arena")}


def _life(con: sqlite3.Connection, slot: int, now: float) -> dict:
    """A vida que sobra, em %, e se já caiu (cheio, se ninguém bateu ainda)."""
    r = con.execute("SELECT hp, hp_max, done FROM pet_bosses WHERE slot = ?", (slot,)).fetchone()
    if r is None:
        return {"hp_pct": 100, "down": False}
    down = r["done"] is not None and r["done"] <= now
    return {"hp_pct": 0 if down else max(1, round(100 * r["hp"] / max(1e-9, r["hp_max"]))), "down": down}


def _item(kind: str, start: float, end: float, now: float, place: str, session: dict | None = None, **extra) -> dict:
    out = {"kind": kind, "kind_label": KINDS[kind], **_place(place), "starts_at": petdefense._iso(start), "ends_at": petdefense._iso(end),
           "live": start <= now < end, "experimental": session is not None}
    if session is not None:
        out["session"] = session["id"]
        out["power"] = session["power"]
    return out | extra


def _sessions(kind: str) -> dict[int, dict]:
    return {s["id"]: s for s in petsessions._of(kind)}


def _queen_session(slot: int) -> dict | None:
    return next((s for s in petsessions._of("rainha") if s["slot"] == slot), None)


def now_items(con: sqlite3.Connection, now: float, user_id: int | None = None) -> list[dict]:
    """O que está acontecendo agora: o chefão de evento, a Reunião, a Noite da Arena e os chefões chamados no campo."""
    out = []
    ev = petdefense.boss_at(now)
    if ev is not None:
        s = _sessions("evento").get(ev.get("session")) if ev.get("session") else None
        out.append(_item("evento", ev["start"], ev["end"], now, ev["place"], s,
                         bosses=[{"key": ev["key"], "label": ev["label"], **_life(con, ev["slot"], now)}]))
    rv = petreunion.at(now)
    if rv is not None:
        bros = petreunion.brothers(con, rv, now)
        out.append(_item("reuniao", rv["start"], rv["end"], now, rv["place"], petsessions.reunion_from(rv["start"]),
                         bosses=[{"key": b["key"], "label": b["label"], "role": b["role"], **_life(con, b["slot"], now)} for b in bros]))
    night = petnoite.at(now)
    if night is not None:
        s = _sessions("arena").get(night["session"]) if night["session"] else None
        out.append(_item("arena", night["start"], night["end"], now, pet.ARENA, s))
    for r in con.execute("SELECT slot, place, owner, tier, t0, t1 FROM pet_bosses WHERE owner IS NOT NULL AND t0 <= ? AND t1 > ?"
                         " AND (done IS NULL OR done > ?) ORDER BY t0", (now, now, now)):
        if r["tier"] == 0:  # a Rainha das Doze: a do painel ou a chamada com as doze relíquias
            boss = petdefense.called_at(con, r["place"], now)
            heads = {"key": boss["key"], "label": petdefense.QUEEN_LABEL} if boss and boss["slot"] == r["slot"] else {"key": "rainha", "label": petdefense.QUEEN_LABEL}
            out.append(_item("rainha", r["t0"], r["t1"], now, r["place"], _queen_session(r["slot"]),
                             bosses=[heads | _life(con, r["slot"], now)], mine=user_id is not None and r["owner"] == user_id))
            continue
        b = petdefense.BOSSES[r["place"]]
        out.append(_item("covil", r["t0"], r["t1"], now, r["place"], None, tier=r["tier"], roman=petdefense._roman(r["tier"]),
                         bosses=[{"key": b["key"], "label": b["label"], **_life(con, r["slot"], now)}],
                         mine=user_id is not None and r["owner"] == user_id))
    return sorted(out, key=lambda x: x["ends_at"])


def next_items(now: float, horizon: float = HORIZON) -> list[dict]:
    """O que vem até `horizon` segundos daqui, do mais perto para o mais longe (o que já começou fica em `now_items`)."""
    t1, out = now + horizon, []
    slot = int(now // petdefense.BOSS_EVERY)
    while (start := slot * petdefense.BOSS_EVERY + petdefense.BOSS_DELAY) < t1:  # os chefões de evento do relógio
        if start > now and (ev := petdefense.boss_at(start + 1)) is not None and not ev.get("session"):
            out.append(_item("evento", ev["start"], ev["end"], now, ev["place"], None, bosses=[{"key": ev["key"], "label": ev["label"]}]))
        slot += 1
    for s in petsessions._of("evento"):  # e os do painel
        if now < s["start"] < t1:
            b = petdefense.BOSSES[s["place"]]
            out.append(_item("evento", s["start"], s["end"], now, s["place"], s, bosses=[{"key": b["key"], "label": b["label"]}]))
    t = now
    while (start := petreunion.next_start(t)) < t1:
        rv = petreunion.spec(start)
        if start > now:
            out.append(_item("reuniao", start, rv["end"], now, rv["place"], petsessions.reunion_from(start),
                             bosses=[{"key": petdefense.BOSSES[p]["key"], "label": petdefense.BOSSES[p]["label"],
                                      "role": petreunion.ORDER[k]} for k, p in enumerate(rv["trio"])]))
        t = max(rv["end"], start + 1)
    arenas = _sessions("arena")
    for n in petnoite.nights(now, t1):
        if n["start"] > now:
            out.append(_item("arena", n["start"], n["end"], now, pet.ARENA, arenas.get(n["session"]) if n["session"] else None))
    for s in petsessions._of("rainha"):
        if now < s["start"] < t1:
            out.append(_item("rainha", s["start"], s["end"], now, s["place"], s, bosses=[{"key": "rainha", "label": petdefense.QUEEN_LABEL}]))
    return sorted(out, key=lambda x: x["starts_at"])


def view(con: sqlite3.Connection, now: float, user_id: int | None = None) -> dict:
    """A agenda inteira: `now` (acontecendo), `next` (os próximos sete dias) e o texto das sessões experimentais."""
    return {"now": now_items(con, now, user_id), "next": next_items(now), "until": petdefense._iso(now + HORIZON),
            "experimental_text": EXPERIMENTAL, "kinds": KINDS}
