"""As sessões manuais de chefão (07/12/2026, o pedido do dono): o painel do administrador chama, na hora ou numa hora
marcada, o chefão de evento (o de tempo em tempo), a Reunião dos Filhos (os três juntos) ou a Rainha das Doze, para
ajudar nos testes e na calibragem.

O dono: "com multiplicador de potência somente para a sessão que vai ser feita (onde melhora tudo ou piora tudo)". A
potência (`power`) vale só para o chefão daquela sessão e mexe nos dois lados da luta: ele aguenta `power` vezes mais (o
dano que os bichinhos tiram da vida dele é dividido por ela) e bate `power` vezes mais forte (o golpe que tira vida, o
poder e o combo dos irmãos). Com 1, a luta é a de sempre; com 2, tudo dobra; com 0,5, tudo cai pela metade. O prêmio não
muda: ele sai pela parte do dano, igual ao do chefão de verdade.

Nenhuma sessão é um sistema novo de chefão: cada uma entra no lugar em que o jogo já procura o chefão.

- **evento**: `petdefense.boss_at` devolve o da sessão enquanto ela dura, com o `slot` `EVENT_BASE` + o número dela (longe
  dos trechos de seis horas, dos chamados e da Reunião). O evento comum cuja janela cruza a da sessão sai, como sai para a
  Reunião (`replaces`).
- **reuniao**: entra na agenda (`petreunion.next_start`, `begin`, `host` e `spec`), como as avulsas de antes (`EXTRA`), com as
  opção de segunda fase: se marcada e os três caem dentro da duração, a Rainha das Doze desce `petreunion.PREP` depois,
  com a mesma potência.
- **arena** (09/12/2026): a Noite da Arena fora da agenda (`petnoite.nights` a lê daqui), no lugar da Arena, sem chefão e
  sem potência: a Arena contínua de sempre, com o prêmio da Noite no fim.
- **rainha**: a mesma linha de `pet_bosses` do chamado com as doze relíquias de antes (que saiu em 14/12/2026: para quem joga, ela vem só pela oferenda na Reunião), sem gastar
  as relíquias. O dono da linha é o administrador: o prêmio de quem chamou é dele, se o bichinho dele bater.

A agenda (o chefão de evento e a Reunião) é uma função do tempo, sem o banco, e é chamada a toda hora. Por isso as sessões
ficam também na memória do processo (`_CACHE`), lida do banco no começo do servidor, a cada mudança e na varredura.
"""

from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone

KINDS = {"evento": "Chefão de evento", "reuniao": "Reunião dos Filhos", "rainha": "Rainha das Doze", "arena": "Noite da Arena", "ruptura": "A Grande Ruptura",
         "hora": "Hora dos Chefes"}
PANEL = ("evento", "reuniao", "rainha", "arena", "ruptura", "hora")  # os que o painel chama; a trombeta é de quem joga (`horn`)
HORN = "trombeta"  # o chefão de evento chamado com a Trombeta do Desafiante (o prêmio da Noite da Arena): um evento, de quem tocou
HORN_LABEL = "Trombeta do Desafiante"
HORN_STAY = 3600.0  # quanto o chefão da trombeta fica
LABELS = KINDS | {HORN: HORN_LABEL}
EVENT_BASE = 5_000_000  # o `slot` do chefão de evento de uma sessão: EVENT_BASE + o número dela (abaixo da Reunião)
POWER_MIN, POWER_MAX = .1, 10.0
MIN_STAY, MAX_STAY = 10 * 60.0, 12 * 3600.0
PAST = 120.0  # o começo pode estar até tantos segundos atrás (o relógio de quem marcou "agora")

_LOCK = threading.Lock()
_CACHE: list[dict] = []


class Invalid(ValueError):
    """O pedido não cabe: a mensagem diz o que fazer."""


def _row(r: sqlite3.Row) -> dict:
    return {"id": r["id"], "kind": r["kind"], "place": r["place"], "start": r["t0"], "end": r["t1"], "power": r["power"], "slot": r["slot"],
            "by": r["created_by"], "queen": bool(r["queen"])}


def refresh(con: sqlite3.Connection) -> None:
    """Lê do banco as sessões que valem (as canceladas antes de começar ficam de fora)."""
    rows = [_row(r) for r in con.execute("SELECT * FROM pet_sessions WHERE cancelled = 0 ORDER BY t0")]
    with _LOCK:
        _CACHE[:] = rows


def clear() -> None:
    with _LOCK:
        _CACHE.clear()


def _of(kind: str) -> list[dict]:
    return [s for s in _CACHE if s["kind"] == kind]


def _events() -> list[dict]:
    """As sessões que são um chefão de evento: as do painel e as da trombeta."""
    return [s for s in _CACHE if s["kind"] in ("evento", HORN)]


def event_at(ts: float) -> dict | None:
    """A sessão de chefão de evento que está acontecendo em `ts`, ou None."""
    return next((s for s in _events() if s["start"] <= ts < s["end"]), None)


def horn_host(slot: int) -> int | None:
    """A conta que tocou a trombeta deste chefão de evento, ou None."""
    return next((s["by"] for s in _of(HORN) if event_slot(s) == slot), None)


def event_slot(session: dict) -> int:
    return EVENT_BASE + session["id"]


def event_over(t0: float, t1: float, horn: bool = True) -> bool:
    """Se alguma sessão de chefão de evento cruza o intervalo [t0, t1): o evento comum dessa janela sai. Sem `horn`, só as
    do painel: a trombeta só toca fora do evento da agenda ou depois que ele caiu (`horn`), e passa na frente dele só na
    hora dela, sem apagar o que ele já lutou."""
    return any(s["start"] < t1 and s["end"] > t0 for s in _events() if horn or s["kind"] != HORN)


def arenas() -> list[dict]:
    return _of("arena")


def reunions() -> list[dict]:
    return _of("reuniao")


def reunion_from(start: float) -> dict | None:
    """A sessão da Reunião que começa em `start`, ou None."""
    return next((s for s in _of("reuniao") if abs(s["start"] - start) < 1), None)


def power_of(slot: int) -> float:
    """A potência do chefão do `slot` (a Rainha chamada no painel); 1 fora das sessões."""
    if slot >= EVENT_BASE:
        return next((s["power"] for s in _events() if event_slot(s) == slot), 1.0)
    return next((s["power"] for s in _of("rainha") if s["slot"] == slot), 1.0)


# --- o painel -------------------------------------------------------------------------------------

def places(kind: str) -> list[str]:
    """Os lugares em que cada tipo pode vir."""
    if kind in ("ruptura", "hora"):  # a Hora traz um chefão para cada lugar: o lugar do painel não muda nada
        return ["praca"]
    from . import petdefense, petlair, petreunion
    if kind in ("evento", HORN):
        return list(petdefense.event_places())
    if kind == "reuniao":
        return [p for p in petdefense.places() if p in petreunion.ROLE_OF]
    if kind == "arena":
        return ["arena"]
    return list(petlair.bosses())


def default_stay(kind: str) -> float:
    if kind == "ruptura":
        return 40 * 60.0
    if kind == "hora":
        from . import pethora
        return pethora.STAY
    from . import petdefense, petlair, petnoite, petreunion
    return {HORN: HORN_STAY, "evento": petdefense.BOSS_STAY, "reuniao": petreunion.STAY, "rainha": petlair.QUEEN_STAY, "arena": petnoite.STAY}[kind]


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec="seconds")


def _when(ts: float) -> str:
    from . import petreunion
    return petreunion._clock(ts)


def _check(con: sqlite3.Connection, kind: str, place: str, t0: float, t1: float) -> None:
    """Recusa a sessão que bate com outra coisa do mesmo tipo de luta (o jogo mostra um chefão de evento e uma Reunião por vez)."""
    from . import petdefense, pethora, petnoite, petreunion, petrupture
    if petrupture.reserved(con, t0, t1):
        raise Invalid("Esse horário cruza uma Grande Ruptura. Escolha outra hora.")
    if kind in ("evento", HORN, "reuniao", "hora") and (h := pethora.hours(t0, t1)):  # a Hora já tem um chefão em cada lugar
        raise Invalid(f"A Hora dos Chefes de {_when(h[0]['start'])} cruza esse horário: escolha outra hora.")
    if kind == "hora":
        day = pethora.day_bounds(t0)  # os chefões de uma Hora guardam o dia no `slot`: uma por dia
        if pethora.hours(*day) or pethora.day_bounds(t1 - 1) != day:
            raise Invalid("Já tem uma Hora dos Chefes nesse dia, ou essa passa da meia-noite: escolha outro dia ou outra hora.")
        reunion = petreunion.next_start(t0, full=True)
        if reunion < t1:
            raise Invalid(f"A Reunião dos Filhos de {_when(reunion)} cruza esse horário: escolha outra hora.")
        if event_over(t0, t1):
            raise Invalid("Já tem um chefão de evento do painel ou da trombeta nesse horário: cancele ou encerre o outro antes.")
        return
    if kind == "arena":  # uma Noite por vez: a que cruza outra pagaria o mesmo placar duas vezes
        if any(n["start"] < t1 and n["end"] > t0 for n in petnoite.nights(t0, t1)):
            raise Invalid("Já tem uma Noite da Arena nesse horário: escolha outra hora, ou cancele a outra antes.")
        return
    petdefense.settle(con, (place,), t0)  # o chefão que caiu agora já não fecha o horário
    reunion = petreunion.next_start(t0, full=True)  # a janela vai até o fim mais tarde da Rainha (a fase 2)
    if reunion <= t0 and petreunion.finished(con, petreunion.spec(reunion), t0):  # a de agora já caiu inteira: conta a próxima
        rv = petreunion.spec(reunion)
        reunion = petreunion.next_start(rv["end"] + petreunion.tail(rv["start"]), full=True)
    if kind in ("evento", HORN, "reuniao") and reunion < t1:
        raise Invalid(f"A Reunião dos Filhos de {_when(reunion)} cruza esse horário: escolha outra hora.")
    if kind == "reuniao" and any(int(s["start"] // 3600) == int(t0 // 3600) for s in reunions()):
        raise Invalid("Já tem uma Reunião começando nessa hora: escolha outra.")
    if kind in ("evento", HORN):
        if event_over(t0, t1):
            raise Invalid("Já tem um chefão de evento do painel nesse horário: cancele ou encerre o outro antes.")
        if con.execute("SELECT 1 FROM pet_bosses WHERE place = ? AND owner IS NOT NULL AND done IS NULL AND t0 < ? AND t1 > ?",
                       (place, t1, t0)).fetchone():
            raise Invalid(f"Tem um chefão chamado {petdefense.IN[place]} nesse horário: escolha outro lugar.")
    if petreunion.holds(con, place, t0, t1):
        raise Invalid(f"A Rainha das Doze da Reunião vem {petdefense.IN[place]} nesse horário: escolha outro lugar ou outra hora.")
    if kind == "rainha":
        if con.execute("SELECT 1 FROM pet_bosses WHERE place = ? AND owner IS NOT NULL AND done IS NULL AND t0 < ? AND t1 > ?",
                       (place, t1, t0)).fetchone():
            raise Invalid(f"Já tem um chefão chamado {petdefense.IN[place]} nesse horário: escolha outro lugar ou outra hora.")
        step = 600.0
        t = t0
        while t < t1:
            if (rv := petreunion.at(t)) is not None and rv["place"] == place and not petreunion.over(con, rv):
                raise Invalid(f"A Reunião dos Filhos vem {petdefense.IN[place]} nesse horário: escolha outro lugar ou outra hora.")
            ev = petdefense.boss_here(t, place)
            if ev is not None and not petdefense.fallen(con, ev):
                raise Invalid(f"O chefão de evento vem {petdefense.IN[place]} nesse horário: escolha outro lugar ou outra hora.")
            t += step


def create(con: sqlite3.Connection, user_id: int, kind: str, place: str, start: float | None, minutes: float | None,
           power: float, now: float, queen: bool = False) -> dict:
    """Marca uma sessão (na hora, sem `start`) e devolve a linha dela."""
    from . import petdefense, petlair, petreunion, petrupture
    if kind == "ruptura":
        try:
            return petrupture.schedule(con, start, now, user_id)
        except ValueError as e:
            raise Invalid(str(e)) from e
    if kind not in PANEL:
        raise Invalid("Escolha o chefão de evento, a Reunião dos Filhos, a Rainha das Doze, a Noite da Arena, a Grande Ruptura ou a Hora dos Chefes.")
    if place not in places(kind):
        raise Invalid(f"{KINDS[kind]} não vem nesse lugar: escolha um da lista.")
    if kind == "arena":
        power = 1.0  # a Noite não tem chefão: a luta é a da Arena de sempre
    if not POWER_MIN <= power <= POWER_MAX:
        raise Invalid(f"A potência vai de {POWER_MIN:g} a {POWER_MAX:g}.".replace(".", ","))
    t0 = now if start is None else float(start)
    if t0 < now - PAST:
        raise Invalid("Esse horário já passou: escolha um daqui para a frente, ou deixe em branco para começar agora.")
    t0 = max(t0, now)
    stay = default_stay(kind) if minutes is None else float(minutes) * 60
    if not MIN_STAY <= stay <= MAX_STAY:
        raise Invalid(f"A duração vai de {MIN_STAY / 60:.0f} minutos a {MAX_STAY / 3600:.0f} horas.")
    t1 = t0 + stay
    refresh(con)
    _check(con, kind, place, t0, t1)
    slot = None
    with con:
        if not con.in_transaction:
            con.execute("BEGIN IMMEDIATE")
        if petrupture.reserved(con, t0, t1):
            raise Invalid("Esse horário cruza uma Grande Ruptura. Escolha outra hora.")
        if kind == "rainha":  # a linha do chamado avulso de antes (só o teste do administrador desde 14/12/2026), sem gastar nada
            slot = min(-1, (con.execute("SELECT MIN(slot) FROM pet_bosses").fetchone()[0] or 0) - 1)
            hp = petlair.queen_hp()
            con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, owner, tier, t0, t1, phase_n, phase_at)"
                        " VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?, 1, ?)",
                        (slot, place, hp, hp, petdefense._iso(t0), petdefense._iso(t1), user_id, t0, t1, t0))
        cur = con.execute("INSERT INTO pet_sessions(kind, place, t0, t1, power, slot, created_by, created_at, queen) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                          (kind, place, t0, t1, power, slot, user_id, _iso(now), int(queen)))
    refresh(con)
    return dict(_row(con.execute("SELECT * FROM pet_sessions WHERE id = ?", (cur.lastrowid,)).fetchone()))


def stop(con: sqlite3.Connection, session_id: int, now: float) -> None:
    """Cancela a sessão que ainda não começou, ou encerra agora a que está acontecendo (o chefão vai embora)."""
    from . import petdefense
    r = con.execute("SELECT * FROM pet_sessions WHERE id = ?", (session_id,)).fetchone()
    if r is None or r["cancelled"]:
        raise LookupError("Essa sessão não existe mais.")
    if r["kind"] == "ruptura":
        from . import petrupture, petrupture_live
        with con:
            petrupture_live.advance(con, now)
        try:
            petrupture.cancel(con, session_id, now)
        except ValueError as e:
            raise Invalid(str(e)) from e
        refresh(con)
        return
    if r["t1"] <= now:
        raise Invalid("Essa sessão já acabou.")
    with con:
        if r["t0"] > now:
            con.execute("UPDATE pet_sessions SET cancelled = 1 WHERE id = ?", (session_id,))
            if r["slot"] is not None:
                con.execute("DELETE FROM pet_bosses WHERE slot = ? AND NOT EXISTS (SELECT 1 FROM pet_boss_hits WHERE slot = ?)", (r["slot"], r["slot"]))
        else:
            con.execute("UPDATE pet_sessions SET t1 = ? WHERE id = ?", (now, session_id))
            slots = ([r["slot"]] if r["kind"] == "rainha" else [EVENT_BASE + r["id"]] if r["kind"] in ("evento", HORN)
                     else [] if r["kind"] == "arena" else _hora_slots(r["t0"]) if r["kind"] == "hora" else _reunion_slots(r["t0"]))
            for slot in slots:
                con.execute("UPDATE pet_bosses SET ends_at = ?, t1 = CASE WHEN t1 IS NULL THEN NULL ELSE ? END WHERE slot = ?",
                            (petdefense._iso(now), now, slot))
    refresh(con)


def horn_check(con: sqlite3.Connection, place: str, now: float) -> None:
    """O que impede a Trombeta de tocar agora em `place` (levanta `Invalid` com o motivo; `horn` e o cartão do lugar usam o
    mesmo). O chefão de evento que vem na próxima hora diz até quando (20/12/2026, o dono: "quando não der para tocar, dizer
    o motivo, ex.: tem chefão de evento na próxima hora, tente depois das 01h, e desativar o botão")."""
    from . import petdefense, pethora, petnoite
    if place not in places(HORN):
        raise Invalid("A trombeta chama o chefão num lugar de defesa: leve o bichinho para um deles.")
    t0, t1 = now, now + HORN_STAY
    if pethora.hours(t0, t1):  # na Hora dos Chefes já há um chefão de evento em cada lugar
        raise Invalid("A Hora dos Chefes está acontecendo ou começa na próxima hora: toque a trombeta depois que ela acabar.")
    petdefense.settle(con, {b["place"] for b in (petdefense.boss_at(now),) if b}, now)  # o de evento que caiu agora libera a trombeta
    t = t0
    while t <= t1:
        if (ev := petdefense.boss_at(t)) is not None and not petdefense.fallen(con, ev):  # o que já caiu não fecha a hora
            when = "agora" if ev["start"] <= now else "na próxima hora"
            raise Invalid(f"Tem chefão de evento {when}: tente depois das {petnoite._clock(ev['end'], hour_only=True)}, ou quando ele cair.")
        t += 300.0
    _check(con, HORN, place, t0, t1)


def horn_why(con: sqlite3.Connection, place: str, now: float) -> str | None:
    """O motivo de a Trombeta não tocar agora em `place`, ou None se ela toca (para o cartão do lugar desativar o botão)."""
    try:
        horn_check(con, place, now)
    except Invalid as e:
        return str(e)
    return None


def horn(con: sqlite3.Connection, user_id: int, place: str, now: float) -> dict:
    """A Trombeta do Desafiante (o prêmio do campeão da Noite da Arena, 09/12/2026): chama na hora, para todos, um chefão de
    evento extra no lugar `place`, por `HORN_STAY`. Só cabe fora das janelas do chefão de evento da agenda (a trombeta nunca
    tira o evento de ninguém; o que já caiu, sim, 10/12/2026), longe da Reunião e de um chamado do covil no lugar. Quem gasta
    a trombeta é quem chama."""
    from . import petrupture
    refresh(con)
    horn_check(con, place, now)
    t0, t1 = now, now + HORN_STAY
    with con:
        if not con.in_transaction:
            con.execute("BEGIN IMMEDIATE")
        if petrupture.reserved(con, t0, t1):
            raise Invalid("Esse horário cruza uma Grande Ruptura. Escolha outra hora.")
        cur = con.execute("INSERT INTO pet_sessions(kind, place, t0, t1, power, slot, created_by, created_at) VALUES (?, ?, ?, ?, 1, NULL, ?, ?)",
                          (HORN, place, t0, t1, user_id, _iso(now)))
    refresh(con)
    return dict(_row(con.execute("SELECT * FROM pet_sessions WHERE id = ?", (cur.lastrowid,)).fetchone()))


def end_fallen(con: sqlite3.Connection, now: float) -> None:
    """A sessão de chefão (o evento do painel, a trombeta, a Rainha) cujo chefão caiu acaba na queda (10/12/2026, o dono: o
    jogo é ao vivo, e o prêmio já sai na queda). Antes ela seguia "acontecendo" até o fim da janela, e o horário ficava
    fechado para outro chefão de evento e para a trombeta. Chamada no fechamento de cada rodada de chefão (`petlive._close`)."""
    changed = False
    for s in list(_CACHE):
        if s["kind"] not in ("evento", HORN, "rainha") or not s["start"] <= now < s["end"]:
            continue
        slot = s["slot"] if s["kind"] == "rainha" else event_slot(s)
        r = con.execute("SELECT done FROM pet_bosses WHERE slot = ?", (slot,)).fetchone() if slot is not None else None
        if r is not None and r["done"] is not None and r["done"] < s["end"]:
            con.execute("UPDATE pet_sessions SET t1 = ? WHERE id = ?", (max(s["start"], r["done"]), s["id"]))
            changed = True
    if changed:
        refresh(con)


def _hora_slots(start: float) -> list[int]:
    from . import pethora
    h = {"start": start}
    return [pethora.slot_of(h, p) for p in pethora.places()]


def _reunion_slots(start: float) -> list[int]:
    from . import petreunion
    rslot = int(start // 3600)
    return [petreunion.slot_of(rslot, k) for k in range(len(petreunion.ORDER))] + [petreunion.queen_slot(rslot)]  # e a Rainha dela


def _status(r: sqlite3.Row, now: float) -> str:
    if r["cancelled"]:
        return "cancelada"
    return "agendada" if now < r["t0"] else "acontecendo" if now < r["t1"] else "acabou"


def _boss_line(con: sqlite3.Connection, r: sqlite3.Row) -> dict:
    """Quem vem e a vida de cada um (em %)."""
    from . import petdefense, petnoite, petreunion, petrupture
    if r["kind"] == "ruptura":
        event = con.execute("SELECT * FROM pet_ruptures WHERE session_id = ?", (r["id"],)).fetchone()
        if event is None:
            return {"bosses": [], "fighters": 0}
        state = petrupture.load(event)
        bosses = []
        if boss := state["boss"]:
            front = next(f for f in state["fronts"] if f["place"] == boss["place"])
            bosses.append({"label": petrupture._labels(front)["boss_label"],
                           "hp_pct": round(100 * boss["hp"] / boss["hp_max"]), "down": not boss["hp"]})
        return {"bosses": bosses, "fighters": len(state["players"])}
    if r["kind"] == "hora":  # um chefão em cada lugar
        from . import pethora
        h = {"start": r["t0"], "end": r["t1"], "session": r["id"], "power": r["power"]}
        return {"bosses": [{"label": b["label"], "hp_pct": b["hp_pct"], "down": b["down"]} for b in pethora.lives(con, h, r["t1"])],
                "hitters": len(pethora.standing(con, h))}
    if r["kind"] == "arena":  # quem lutou na Noite até agora (sem chefão)
        return {"bosses": [], "fighters": len(petnoite.standing(con, {"start": r["t0"], "end": r["t1"]}))}
    if r["kind"] == "reuniao":
        rv = petreunion.spec(r["t0"])
        out = []
        for place, slot in zip(rv["trio"], rv["slots"]):
            b = con.execute("SELECT hp, hp_max, done FROM pet_bosses WHERE slot = ?", (slot,)).fetchone()
            out.append({"label": petdefense.BOSSES[place]["label"], "hp_pct": round(100 * b["hp"] / max(1e-9, b["hp_max"])) if b else 100,
                        "down": bool(b and b["done"] is not None)})
        if (q := petreunion.queen_row(con, rv)) is not None:  # a fase 2: a Rainha, depois dos três
            out.append({"label": petdefense.QUEEN_LABEL, "hp_pct": round(100 * q["hp"] / max(1e-9, q["hp_max"])), "down": q["done"] is not None,
                        "queen": True, "starts_at": petdefense._iso(q["t0"]), "ends_at": petdefense._iso(q["t1"])})
        return {"bosses": out}
    slot = r["slot"] if r["kind"] == "rainha" else EVENT_BASE + r["id"]
    b = con.execute("SELECT hp, hp_max, done FROM pet_bosses WHERE slot = ?", (slot,)).fetchone()
    hits = con.execute("SELECT COUNT(*) FROM pet_boss_hits WHERE slot = ? AND dmg > 0", (slot,)).fetchone()[0]
    label = petdefense.QUEEN_LABEL if r["kind"] == "rainha" else petdefense.BOSSES[r["place"]]["label"]
    return {"bosses": [{"label": label, "hp_pct": round(100 * b["hp"] / max(1e-9, b["hp_max"])) if b else 100,
                        "down": bool(b and b["done"] is not None)}], "hitters": hits}


def view(con: sqlite3.Connection, now: float) -> dict:
    """O painel: as sessões (as que vêm e as últimas), os lugares de cada tipo e o que a agenda normal traz."""
    from . import pet, petdefense, petnoite, petreunion
    rows = con.execute("SELECT * FROM pet_sessions ORDER BY (t1 > ?) DESC, t0 DESC LIMIT 40", (now,)).fetchall()
    items = []
    for r in rows:
        items.append({"id": r["id"], "kind": r["kind"], "kind_label": LABELS[r["kind"]], "place": r["place"],
                      "place_label": pet.PLACES[r["place"]]["label"], "starts_at": petdefense._iso(r["t0"]), "ends_at": petdefense._iso(r["t1"]),
                      "power": r["power"], "queen": bool(r["queen"]), "status": _status(r, now), "created_at": r["created_at"], **_boss_line(con, r)})
    ev = petdefense.boss_at(now)
    nxt = None
    t = now
    for _ in range(60):  # o próximo chefão de evento do relógio (o da agenda ou o de uma sessão)
        t += 600.0
        b = petdefense.boss_at(t)
        if b is not None and (ev is None or b["slot"] != ev["slot"]):
            nxt = b
            break
    rv_start = petreunion.next_start(now)
    return {"items": items,
            "kinds": [{"key": k, "label": KINDS[k], "places": [{"key": p, "label": pet.PLACES[p]["label"]} for p in places(k)],
                       "minutes": round(default_stay(k) / 60)} for k in PANEL],
            "power": {"min": POWER_MIN, "max": POWER_MAX},
            "agenda": {"event_now": {"label": ev["label"], "place_label": pet.PLACES[ev["place"]]["label"], "ends_at": petdefense._iso(ev["end"])} if ev else None,
                       "event_next": {"label": nxt["label"], "place_label": pet.PLACES[nxt["place"]]["label"], "starts_at": petdefense._iso(nxt["start"])} if nxt else None,
                       "reunion_next": {"place_label": pet.PLACES[petreunion.host(rv_start)]["label"], "starts_at": petdefense._iso(rv_start)},
                       "arena_next": {"starts_at": petdefense._iso((nt := petnoite.upcoming(now))["start"]), "ends_at": petdefense._iso(nt["end"]),
                                      "live": nt["start"] <= now}}}
