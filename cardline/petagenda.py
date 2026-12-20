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
- a Hora dos Chefes: `pethora.hours`, com a vida de cada um dos chefões dela;
- as sessões do painel do administrador (`petsessions`): vêm com `experimental` e a potência, que muda a luta.

A rota (`GET /api/pet/eventos`) pede a sessão ou o token, como o resto da API (10/12/2026, o dono: "Nenhum endpoint fica
exposto sem token/login"). O chamado no covil, a Rainha chamada com as relíquias e o chefão da Trombeta do Desafiante vêm
com quem chamou (`by`, o pedido do dono no mesmo dia): o bichinho com que chamou, como aparece no chat, e o @ só para quem
pode ver a conta, a mesma regra do aviso no diário (`petlair.tell_here`).
"""

from __future__ import annotations

import json
import sqlite3

from . import auth, feed, pet, petdefense, pethora, petnoite, petreunion, petsessions

HORIZON = 7 * 86400.0  # até onde a agenda olha para a frente
EXPERIMENTAL = ("Sessão experimental: a equipe está testando esta luta para validar o jogo. A potência pode deixar o "
                "chefão mais forte ou mais fraco que o de sempre, e o prêmio sai igual, pela parte do dano.")
KINDS = {"evento": "Chefão de evento", "trombeta": petsessions.HORN_LABEL, "covil": "Chamado no covil", "rainha": "Rainha das Doze", "reuniao": "Reunião dos Filhos",
         "arena": "Noite da Arena", "hora": pethora.LABEL}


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


def _queen(con: sqlite3.Connection | None, start: float, now: float) -> str | None:
    """A Rainha na terça (pedido do dono, 14/12/2026: a oferenda é o evento maior e fica em destaque): "oferecida" com a
    oferenda feita, "aberta" enquanto ela pode ser feita, e None sem a Rainha (a sessão do painel decide por si)."""
    if con is None or petreunion.auto_queen(start) or petreunion.tail(start) <= 0:
        return None
    rv = petreunion.spec(start)
    if petreunion.offering(con, rv["rslot"]) is not None:
        return "oferecida"
    return "aberta" if start - petreunion.TEASE <= now and not petreunion.over(con, rv) and now < rv["end"] else None


def _by(con: sqlite3.Connection, slot: int, user_id: int, viewer: auth.User | None, seen: set[int] | None) -> dict:
    """Quem chamou: o bichinho com que chamou (o que entrou na luta ao chamar; senão, o ativo de agora), o @ só para quem pode
    ver a conta, e `mine`."""
    r = con.execute("SELECT p.name FROM pet_boss_hits h JOIN pets p ON p.id = h.pet_id WHERE h.slot = ? AND h.user_id = ? LIMIT 1",
                    (slot, user_id)).fetchone()
    r = r or con.execute("SELECT name FROM pets WHERE user_id = ? AND retired_at IS NULL AND stash IS NULL ORDER BY id DESC LIMIT 1",
                         (user_id,)).fetchone()
    u = auth.get_user(con, user_id)
    handle = f"@{u.handle}" if u and u.handle and seen is not None and user_id in seen else None
    return {"pet": r["name"] if r else None, "handle": handle, "mine": viewer is not None and viewer.id == user_id}


def _sessions(kind: str) -> dict[int, dict]:
    return {s["id"]: s for s in petsessions._of(kind)}


def _queen_session(slot: int) -> dict | None:
    return next((s for s in petsessions._of("rainha") if s["slot"] == slot), None)


def now_items(con: sqlite3.Connection, now: float, viewer: auth.User | None = None) -> list[dict]:
    """O que está acontecendo agora: o chefão de evento (ou o da Trombeta), a Reunião, a Noite da Arena e os chefões
    chamados no campo."""
    out = []
    seen = feed.visible(con, viewer) if viewer is not None and viewer.id else None
    hora = pethora.at(now)
    if hora is not None:  # a Hora dos Chefes: um chefão em cada lugar, num item só
        s = _sessions(pethora.KIND).get(hora["session"]) if hora["session"] else None
        out.append(_item("hora", hora["start"], hora["end"], now, pethora.CHEST_PLACE, s, bosses=pethora.lives(con, hora, now),
                         where="em todos os lugares", place_label="Todos os lugares"))
    ev = petdefense.boss_at(now) if hora is None or petsessions.event_at(now) else None
    if ev is not None:
        life = [{"key": ev["key"], "label": ev["label"], **_life(con, ev["slot"], now)}]
        horn = _sessions(petsessions.HORN).get(ev.get("session")) if ev.get("session") else None
        if horn is not None:  # a Trombeta do Desafiante: um chefão de evento de verdade, chamado por quem joga
            out.append(_item("trombeta", ev["start"], ev["end"], now, ev["place"], None, bosses=life,
                             by=_by(con, ev["slot"], horn["by"], viewer, seen)))
        else:
            s = _sessions("evento").get(ev.get("session")) if ev.get("session") else None
            out.append(_item("evento", ev["start"], ev["end"], now, ev["place"], s, bosses=life))
    rv = petreunion.at(now)
    if rv is not None:
        bros = petreunion.brothers(con, rv, now)
        out.append(_item("reuniao", rv["start"], rv["end"], now, rv["place"], petsessions.reunion_from(rv["start"]),
                         bosses=[{"key": b["key"], "label": b["label"], "role": b["role"], **_life(con, b["slot"], now)} for b in bros],
                         queen=_queen(con, rv["start"], now)))
    night = petnoite.at(now)
    if night is not None:
        s = _sessions("arena").get(night["session"]) if night["session"] else None
        out.append(_item("arena", night["start"], night["end"], now, pet.ARENA, s))
    for r in con.execute("SELECT slot, place, owner, tier, t0, t1 FROM pet_bosses WHERE (owner IS NOT NULL OR tier = 0) AND t0 <= ? AND t1 > ?"
                         " AND (done IS NULL OR done > ?) ORDER BY t0", (now, now, now)):
        if r["tier"] == 0:  # a Rainha das Doze: a do painel ou a chamada com as doze relíquias
            boss = petdefense.called_at(con, r["place"], now)
            heads = {"key": boss["key"], "label": petdefense.QUEEN_LABEL} if boss and boss["slot"] == r["slot"] else {"key": "rainha", "label": petdefense.QUEEN_LABEL}
            if r["owner"] is None:  # a da Reunião (a fase 2): ninguém chamou, a Reunião trouxe
                rv = petreunion.of_slot(r["slot"])[0]
                out.append(_item("rainha", r["t0"], r["t1"], now, r["place"], petsessions.reunion_from(rv["start"]),
                                 bosses=[heads | _life(con, r["slot"], now)], reunion=True))
                continue
            s = _queen_session(r["slot"])  # a do painel é da equipe: sem quem chamou
            out.append(_item("rainha", r["t0"], r["t1"], now, r["place"], s, bosses=[heads | _life(con, r["slot"], now)],
                             **({} if s else {"by": _by(con, r["slot"], r["owner"], viewer, seen)})))
            continue
        b = petdefense.BOSSES[r["place"]]
        out.append(_item("covil", r["t0"], r["t1"], now, r["place"], None, tier=r["tier"], roman=petdefense._roman(r["tier"]),
                         bosses=[{"key": b["key"], "label": b["label"], **_life(con, r["slot"], now)}],
                         by=_by(con, r["slot"], r["owner"], viewer, seen)))
    return sorted(out, key=lambda x: x["ends_at"])


def next_items(now: float, horizon: float = HORIZON, con: sqlite3.Connection | None = None) -> list[dict]:
    """O que vem até `horizon` segundos daqui, do mais perto para o mais longe (o que já começou fica em `now_items`)."""
    t1, out = now + horizon, []
    slot = int(now // petdefense.BOSS_EVERY)
    while (start := slot * petdefense.BOSS_EVERY + petdefense.BOSS_DELAY) < t1:  # os chefões de evento do relógio
        if start > now and (ev := petdefense.boss_at(start + 1)) is not None and not ev.get("session") and not ev.get("hora"):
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
                                      "role": petreunion.ORDER[k]} for k, p in enumerate(rv["trio"])], queen=_queen(con, start, now)))
        t = max(rv["end"], start + 1)
    horas = _sessions(pethora.KIND)
    for h in pethora.hours(now, t1):  # a Hora dos Chefes: todos os chefões de evento, cada um no lugar dele
        if h["start"] > now:
            out.append(_item("hora", h["start"], h["end"], now, pethora.CHEST_PLACE, horas.get(h["session"]) if h["session"] else None,
                             bosses=[{"key": b["key"], "label": b["label"], "place": b["place"], "place_label": pet.PLACES[b["place"]]["label"]}
                                     for b in pethora.bosses(h)], where="em todos os lugares", place_label="Todos os lugares"))
    arenas = _sessions("arena")
    for n in petnoite.nights(now, t1):
        if n["start"] > now:
            out.append(_item("arena", n["start"], n["end"], now, pet.ARENA, arenas.get(n["session"]) if n["session"] else None))
    for s in petsessions._of("rainha"):
        if now < s["start"] < t1:
            out.append(_item("rainha", s["start"], s["end"], now, s["place"], s, bosses=[{"key": "rainha", "label": petdefense.QUEEN_LABEL}]))
    return sorted(out, key=lambda x: x["starts_at"])


def view(con: sqlite3.Connection, now: float, viewer: auth.User | None = None) -> dict:
    """A agenda inteira: `now` (acontecendo), `next` (os próximos sete dias) e o texto das sessões experimentais."""
    from . import petrupture
    rupture = petrupture.view(con, viewer.id if viewer else None, now)
    rupture["upcoming"] = petrupture.upcoming(con, now)
    mine = pet.active(con, viewer.id) if viewer is not None and viewer.id else None  # a rota da Hora mora no estado do ativo
    hora = pethora.view(con, viewer.id if viewer else None, json.loads(mine["state"]) if mine else None, now)
    return {"rupture": rupture, "hora": hora, "now": now_items(con, now, viewer), "next": next_items(now, con=con), "until": petdefense._iso(now + HORIZON),
            "experimental_text": EXPERIMENTAL, "kinds": KINDS}
