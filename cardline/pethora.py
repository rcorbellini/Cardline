"""A Hora dos Chefes (20/12/2026, o pedido do dono): "um novo evento que chama todos os chefes de evento ao mesmo tempo [...]
semelhante ao evento de chefe que já tem ao longo dos dias". E: "como os outros eventos semanais, ele tem preparação,
acontecimento e recompensa".

Nada novo na luta: é o chefão de evento de sempre (`petdefense.boss_at`), nivelado, com os golpes, o momento e a vida dele,
só que todos de uma vez, cada um no lugar dele. A escada do reaproveitamento (`docs/bichinho-mecanicas.md`): o evento é
estendido (um chefão por lugar em vez de um sorteado), a ida automática é a da escalação da Noite (`petnoite`), e o baú da
Hora recontextualiza o prêmio da Noite (as moedas e o pó de um irmão da Reunião) e o ovo da Reunião.

- **Quando:** todo domingo (`DAY`), das 21h às 24h (`HOUR`, `STAY`), no horário de Brasília, desde `SINCE`, e as Horas que o administrador
  chama no painel (Admin → Chefões, `petsessions` com o tipo `hora`). O dono mediu o movimento das contas: o pico é das 21h
  às 24h (`petreunion`), e o domingo à noite é a única dessas noites livre longe das outras (a Reunião é na terça, a Grande
  Ruptura na quarta e a Noite da Arena no sábado). O chefão de evento comum cuja janela cruza a Hora sai (`replaces`), como sai
  para a Reunião.
- **A preparação:** `TEASE` (48 h) antes, a agenda mostra a Hora com os chefões e os lugares, e a conta monta a rota do ativo
  (`set_route`): a ordem dos lugares em que ele quer bater. Na hora, ele acorda, sai de onde estiver e vai ao primeiro da rota cujo
  chefão está de pé; quando ele cai, vai ao próximo; quando a rota acaba (ou a Hora), volta para onde estava (`guide`). Quem
  mexe nele com a mão durante a Hora tira a rota (o dono decide). `WARN` (1 h) antes, o aviso no sino e no celular (`warn`).
- **O acontecimento:** os chefões de todos os lugares de evento (`petdefense.event_places`, a fronteira também: a visita dele
  abre o lugar para quem não tem o nível) chegam juntos e ficam a Hora inteira. Cada um é uma linha de `pet_bosses` (o `slot`
  sai de `slot_of`) e paga, ao cair, o prêmio do chefão de evento de sempre (`petdefense.collect_boss`) a quem bateu. A regra
  da multidão (`petdefense.crowd_k`) faz o time dividido render mais que todos num chefão só: dividir a sala é o jogo.
- **A recompensa:** quando a Hora acaba (ou quando o último cai), a conta que bateu em algum chefão que caiu leva o baú da
  Hora (`settle`), na Praça: as moedas e o pó da Noite pela parte do dano da conta na Hora inteira (`petnoite.prize`, com o
  piso da defesa nas três horas) e uma pedra; o ovo da Reunião (do raro para cima) com `EGG_STEP` de chance por queda em que
  a conta bateu, e o cristal junto; e um item sorteado entre quem bateu, com o peso das quedas. Se todos os chefões caírem
  (a Hora cheia, a meta de todo mundo junto), o sorteado sai lendário.
"""

from __future__ import annotations

import random
import sqlite3
import zlib
from datetime import datetime, timedelta, timezone

from . import notify, petsessions

LABEL = "Hora dos Chefes"
KIND = "hora"
DAY, HOUR, TZ = 6, 21, -3  # o domingo (segunda é 0), às 21h, no horário de Brasília (UTC-3)
STAY = 3 * 3600.0  # quanto dura: a janela de um chefão de evento comum (`petdefense.BOSS_STAY`)
TEASE = 48 * 3600.0  # a agenda mostra a Hora e a rota abre, antes de começar (como a Reunião e a Noite)
WARN = 3600.0  # o aviso no sino e no celular, antes de começar
WEEK = 7 * 86400.0
SINCE = "2026-12-27T00:00:00-03:00"  # a primeira Hora da agenda (os domingos de antes ficam como foram, com o chefão comum)
BASE = 2_000_000  # o `slot` de cada chefão em `pet_bosses`: BASE + o dia × 16 + o lugar (longe dos trechos e abaixo do painel)
PER_DAY = 16  # os lugares que cabem num dia (hoje são 12)
SETTLE = 4 * 60.0  # o baú sai tanto depois do fim: a última rodada ao vivo de cada lugar já fechou
BACK = 8 * 86400.0  # as Horas pagas para trás
PAID_KEY, WARN_KEY = "hora_chefes", "hora_chefes_aviso"  # na conta (`pet_mats`): o começo (em minutos) da última paga e da avisada
EGG_STEP = 1 / 6  # a chance do ovo por queda em que a conta bateu: seis chefões derrubados, o ovo certo
CRYSTALS = 1  # o cristal vem junto com o ovo
CHEST_PLACE = "praca"  # onde o baú da Hora fica
MARK = "hora"  # a rota no estado do ativo: {"start", "end", "route", "at"} + {"from"} (saiu) + {"off"} (o dono mexeu) + {"back"}
SRC = "hora"  # o baú da Hora no fluxo (`pet_flow.src`)
SRC_BOSSES = "hora_chefoes"  # as moedas dos chefões da Hora no fluxo: o mesmo prêmio do chefão de evento, com a origem da Hora
LINK = "#/inicio/bichinho?aba=eventos"


# --- a agenda -------------------------------------------------------------------------------------

_SINCE = datetime.fromisoformat(SINCE).timestamp()


def _scheduled(ts: float) -> float:
    """O começo da primeira Hora da agenda que ainda não acabou em `ts`."""
    shift = TZ * 3600.0
    day = int((ts + shift) // 86400)
    back = ((day + 3) % 7 - DAY) % 7  # 01/01/1970 foi uma quinta (3)
    start = (day - back) * 86400.0 + HOUR * 3600.0 - shift
    while start + STAY <= ts or start < _SINCE:
        start += WEEK
    return start


def hours(t0: float, t1: float) -> list[dict]:
    """As Horas (da agenda e do painel) que cruzam [t0, t1), da mais antiga para a mais nova: `start`, `end`, `session` e
    `power` (a potência da sessão do painel)."""
    out = []
    s = _scheduled(t0 - STAY)
    while s < t1:
        if s + STAY > t0:
            out.append({"start": s, "end": s + STAY, "session": None, "power": 1.0})
        s += WEEK
    for x in petsessions._of(KIND):
        if x["start"] < t1 and x["end"] > t0 and x["end"] > x["start"]:
            out.append({"start": x["start"], "end": x["end"], "session": x["id"], "power": x["power"]})
    return sorted(out, key=lambda h: h["start"])


def at(ts: float) -> dict | None:
    """A Hora que está acontecendo em `ts`, ou None."""
    return next((h for h in hours(ts, ts + 1) if h["start"] <= ts < h["end"]), None)


def upcoming(ts: float) -> dict:
    """A Hora de agora ou a próxima (da agenda ou do painel)."""
    return at(ts) or min(hours(ts, max(ts, _SINCE) + WEEK + 1), key=lambda h: h["start"])


def places() -> tuple[str, ...]:
    """Os lugares dos chefões da Hora: os do chefão de evento (o vale e a fronteira)."""
    from . import petdefense
    return petdefense.event_places()


def _day(start: float) -> int:
    return int((start + TZ * 3600.0) // 86400)


def day_bounds(ts: float) -> tuple[float, float]:
    """O dia (no horário de Brasília) de `ts`: o começo e o fim. Os chefões de uma Hora guardam o dia no `slot`, então cabe
    uma Hora por dia (a do domingo vai das 21h à meia-noite e não passa para a segunda)."""
    t0 = _day(ts) * 86400.0 - TZ * 3600.0
    return t0, t0 + 86400.0


def slot_of(h: dict, place: str) -> int:
    return BASE + _day(h["start"]) * PER_DAY + places().index(place)


def bosses(h: dict) -> list[dict]:
    """Os chefões da Hora `h`, um por lugar, no formato do `petdefense.boss_at`."""
    from . import petdefense
    return [{"slot": slot_of(h, p), "place": p, "start": h["start"], "end": h["end"], "power": h["power"], "hora": int(h["start"]),
             **({"session": h["session"]} if h["session"] else {}), **petdefense.BOSSES[p]} for p in places()]


def boss_in(ts: float, place: str) -> dict | None:
    """O chefão da Hora neste lugar em `ts`, ou None (fora da Hora, ou num lugar sem chefão)."""
    h = at(ts)
    if h is None or place not in places():
        return None
    return next(b for b in bosses(h) if b["place"] == place)


def of_slot(slot: int) -> bool:
    return BASE <= slot < petsessions.EVENT_BASE


def replaces(slot: int) -> bool:
    """Se o chefão de evento comum do trecho `slot` cruza uma Hora (e sai para ela entrar)."""
    from . import petdefense
    w0 = slot * petdefense.BOSS_EVERY + petdefense.BOSS_DELAY
    return bool(hours(w0, w0 + petdefense.BOSS_STAY))


def _rows(con: sqlite3.Connection, h: dict) -> dict[str, sqlite3.Row | None]:
    """A linha de `pet_bosses` de cada lugar (None se ninguém bateu ainda)."""
    return {p: con.execute("SELECT hp, hp_max, done FROM pet_bosses WHERE slot = ?", (slot_of(h, p),)).fetchone() for p in places()}


def fallen(con: sqlite3.Connection, h: dict, at_: float) -> list[str]:
    """Os lugares cujo chefão já caiu em `at_`."""
    return [p for p, r in _rows(con, h).items() if r is not None and r["done"] is not None and r["done"] <= at_]


def due(con: sqlite3.Connection, h: dict) -> float:
    """Quando o baú sai: logo depois da queda do último, ou `SETTLE` depois do fim."""
    dones = [r["done"] if r else None for r in _rows(con, h).values()]
    if all(d is not None for d in dones):
        return max(dones)
    return h["end"] + SETTLE


def lives(con: sqlite3.Connection, h: dict, now: float) -> list[dict]:
    """Cada chefão da Hora: o lugar, a vida em % e se já caiu (para a agenda e o painel)."""
    from . import pet, petdefense
    out = []
    for p, r in _rows(con, h).items():
        down = r is not None and r["done"] is not None and r["done"] <= now
        b = petdefense.BOSSES[p]
        out.append({"key": b["key"], "label": b["label"], "place": p, "place_label": pet.PLACES[p]["label"],
                    "hp_pct": 0 if down else 100 if r is None else max(1, round(100 * r["hp"] / max(1e-9, r["hp_max"]))), "down": down})
    return out


def _clock(ts: float, hour_only: bool = False) -> str:
    local = datetime.fromtimestamp(ts, timezone(timedelta(hours=TZ)))
    hm = local.strftime("%Hh") + (f"{local.minute:02d}" if local.minute else "")
    return hm if hour_only else local.strftime("%d/%m, ") + hm


# --- a preparação: a rota -------------------------------------------------------------------------

def pick(now: float) -> dict | None:
    """A Hora que aceita a rota agora: a de agora ou a próxima, desde que ela aparece na agenda (`TEASE` antes)."""
    h = upcoming(now)
    return h if h["start"] - TEASE <= now < h["end"] else None


def _mark(state: dict, h: dict | None) -> dict | None:
    m = state.get(MARK)
    return m if m and h and int(m["start"]) == int(h["start"]) and not m.get("back") else None


def _route(arg: str | None) -> list[str]:
    """Os lugares da rota, na ordem, sem repetir. Aceita a chave (pico) separada por vírgula."""
    known = places()
    route: list[str] = []
    for p in (x.strip().lower() for x in (arg or "").split(",")):
        if not p:
            continue
        if p not in known:
            from . import pet
            raise ValueError(f"{pet.PLACES[p]['label'] if p in pet.PLACES else p} não tem chefão na {LABEL}: escolha os lugares de defesa e da fronteira.")
        if p not in route:
            route.append(p)
    if not route:
        raise ValueError(f"Monte a rota com pelo menos um lugar: os chefões da {LABEL} ficam um em cada lugar de defesa e da fronteira.")
    return route


def set_route(con: sqlite3.Connection, row: sqlite3.Row, state: dict, arg: str | None, now: float) -> str:
    """Monta a rota do ativo (`row`, `state`, que quem chama grava) para a Hora anunciada ou em andamento. Durante a Hora, ele
    vai na hora para o primeiro da rota que está de pé."""
    h = pick(now)
    if h is None:
        nxt = upcoming(now)
        raise ValueError(f"A rota da {LABEL} abre quando ela aparece na agenda, dois dias antes: a próxima é {_clock(nxt['start'])}.")
    route = _route(arg)
    if state.get("dead"):
        raise ValueError(f"{row['name']} não pode mais lutar.")
    old = _mark(state, h) or {}
    state[MARK] = {"start": int(h["start"]), "end": int(h["end"]), "route": route, "at": now,
                   **({"from": old["from"]} if "from" in old else {})}
    from . import pet
    names = pet._names([pet.PLACES[p]["label"] for p in route])
    if h["start"] <= now:
        guide(con, row, state, now)
        return f"Rota da {LABEL}: {names}. {row['name']} já segue por ela e volta sozinho no fim."
    return (f"Rota da {LABEL} de {_clock(h['start'])}: {names}. Na hora, {row['name']} sai de onde estiver, vai ao primeiro chefão "
            "de pé da rota, passa ao próximo quando ele cai e volta sozinho no fim.")


def clear_route(state: dict, now: float) -> str:
    """Tira a rota (antes da Hora, ou durante: ele fica onde está)."""
    if not _mark(state, pick(now)):
        raise ValueError(f"O ativo não tem rota para a {LABEL}.")
    state.pop(MARK)
    return f"Rota da {LABEL} desfeita: ele fica onde você deixar."


def manual(state: dict, now: float) -> None:
    """O dono mandou o ativo para outro lugar durante a Hora: a rota para (ele fica onde o dono mandou)."""
    m = _mark(state, at(now))
    if m and now >= m["start"]:
        m["off"] = True


def pending(state: dict, now: float) -> bool:
    """Se a rota tem o que fazer agora (a Hora começou e a volta ainda não aconteceu): a varredura não pula ele."""
    m = state.get(MARK)
    return bool(m and not m.get("back") and now >= m["start"])


def _next(con: sqlite3.Connection, h: dict, route: list[str], now: float) -> str | None:
    down = set(fallen(con, h, now))
    return next((p for p in route if p not in down), None)


def _back(con: sqlite3.Connection, row: sqlite3.Row, state: dict, m: dict, now: float) -> bool:
    """A volta no fim da rota (ou da Hora): para onde estava, e o rancho se lá não abre mais para ele."""
    from . import pet, petnoite
    m["back"] = True
    if "from" not in m or m.get("off"):  # não saiu, ou o dono já mandou para outro lugar: fica
        return True
    dest = m["from"] if m["from"] in pet.PLACES and not pet.locked_for(state, m["from"]) else "rancho"
    if state["place"] != dest and not state.get("trip") and not petnoite.holding(state, now):
        pet._travel(con, row, state, dest, now)
        pet._event(con, row, "fight", f"A rota da {LABEL} acabou, e {row['name']} voltou para {pet._to(dest)}.", now)
    return True


def guide(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """Leva o ativo pela rota da Hora (na varredura e quando a conta abre o bichinho): ao primeiro chefão de pé da rota; ao
    próximo, quando ele cai; e de volta para onde estava no fim. Devolve se mudou o bichinho."""
    m = state.get(MARK)
    if not m or m.get("back") or now < m["start"] or state.get("dead"):
        return False
    from . import pet, petnoite
    h = at(now)
    if h is None or int(h["start"]) != int(m["start"]):  # a Hora acabou
        return _back(con, row, state, m, now)
    if m.get("off"):
        return False
    target = _next(con, h, m["route"], now)
    if target is None:  # todos os da rota caíram
        return _back(con, row, state, m, now)
    if state["place"] == target or state.get("trip") or petnoite.holding(state, now):
        return False
    m.setdefault("from", state["place"])
    if pet.asleep(state, now):  # a Hora acorda, como a Noite da Arena: dormindo, ele não lutaria
        state["sleep_until"] = 0.0
    pet._travel(con, row, state, target, now)
    pet._event(con, row, "fight", f"{row['name']} seguiu a rota da {LABEL} e foi para {pet._to(target)}.", now)
    return True


# --- o aviso --------------------------------------------------------------------------------------

def warn(con: sqlite3.Connection, now: float) -> int:
    """O aviso de uma hora antes, uma vez por conta com bichinho vivo (na varredura). Devolve quantos saíram."""
    from . import pet, petnoite
    h = upcoming(now)
    if not h["start"] - WARN <= now < h["start"]:
        return 0
    mark = int(h["start"] // 60)
    sent = 0
    with con:
        for r in con.execute(f"SELECT DISTINCT user_id FROM pets WHERE {pet.LIVE}").fetchall():
            if petnoite._mat(con, r["user_id"], WARN_KEY) >= mark:
                continue
            petnoite._set_mat(con, r["user_id"], WARN_KEY, mark)
            notify.add(con, r["user_id"], "pet", f"A {LABEL} começa em uma hora: {_clock(h['start'])} até {_clock(h['end'], hour_only=True)}, "
                       f"com os {len(places())} chefões de evento ao mesmo tempo, um em cada lugar. Monte a rota do ativo: quanto mais "
                       "chefões você ajudar a derrubar, melhor o baú da Hora.", link=LINK)
            sent += 1
    return sent


# --- a recompensa ---------------------------------------------------------------------------------

def standing(con: sqlite3.Connection, h: dict) -> dict[int, dict]:
    """O placar da Hora de cada conta: o dano somado, as quedas em que bateu (`falls`, os lugares) e a parte do dano."""
    slots = {slot_of(h, p): p for p in places()}
    marks = ",".join("?" * len(slots))
    table: dict[int, dict] = {}
    for r in con.execute(f"SELECT h.user_id, h.slot, h.dmg, b.done FROM pet_boss_hits h JOIN pet_bosses b ON b.slot = h.slot"
                         f" WHERE h.slot IN ({marks}) AND h.dmg > 0", list(slots)):
        t = table.setdefault(r["user_id"], {"dmg": 0.0, "falls": []})
        t["dmg"] += r["dmg"]
        if r["done"] is not None:
            t["falls"].append(slots[r["slot"]])
    total = sum(t["dmg"] for t in table.values()) or 1.0
    for t in table.values():
        t["share"] = t["dmg"] / total
    return table


def legend_to(table: dict[int, dict], h: dict) -> int | None:
    """A conta que leva o item sorteado da Hora: entre quem bateu em alguma queda, com o peso das quedas. A semente é o começo
    da Hora, então o sorteio sai igual em qualquer hora depois do fim."""
    ok = sorted((uid, len(t["falls"])) for uid, t in table.items() if t["falls"])
    if not ok:
        return None
    rng = random.Random(zlib.crc32(f"hora-lendario:{int(h['start'])}".encode()))
    return rng.choices([u for u, _ in ok], weights=[n for _, n in ok])[0]


def settle(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """O baú das Horas que acabaram e ainda não pagaram esta conta (até `BACK` para trás), no bichinho vivo dela: as moedas no
    bolso dele, o pó, a pedra e o cristal na conta, o ovo na chocadeira e o item no baú de itens. Devolve se algum baú saiu
    (a marca do que já foi conferido grava de todo jeito)."""
    from . import pet, petchest, petdefense, petgear, petlair, petnoite, petreunion
    uid = row["user_id"]
    paid = petnoite._mat(con, uid, PAID_KEY)
    due_ = [h for h in hours(now - BACK, now) if int(h["start"] // 60) > paid and due(con, h) <= now]
    if not due_:
        return False
    petnoite._set_mat(con, uid, PAID_KEY, int(due_[-1]["start"] // 60))
    got = False
    for h in due_:
        table = standing(con, h)
        mine = table.get(uid)
        if not mine or not mine["falls"]:
            continue
        down = fallen(con, h, now)
        full = len(down) == len(places())
        best = con.execute("SELECT MAX(best) FROM pet_defense WHERE user_id = ?", (uid,)).fetchone()[0] or 1
        p = petnoite.prize(mine["share"], petlair.tier_at(best), petnoite.defense_coins(con, uid, h))
        state["coins"] += p["coins"]
        petgear.flow(con, uid, "moedas", p["coins"], SRC)
        petgear.give(con, uid, "po", p["po"], SRC)
        petgear.give(con, uid, "pedra", p["pedra"], SRC)
        n = len(mine["falls"])
        ranked = sorted(table, key=lambda u: -table[u]["dmg"])
        day = datetime.fromtimestamp(h["start"], timezone(timedelta(hours=TZ))).strftime("%d/%m")
        data: dict = {"boss": "hora", "label": LABEL, "hora": {"day": day, "falls": n, "of": len(places()), "down": len(down), "full": full},
                      "share": round(mine["share"], 3), "place_rank": ranked.index(uid) + 1, "of": len(ranked),
                      "coins": p["coins"], "mats": {"po": p["po"], "pedra": p["pedra"]}}
        parts = [f"{p['coins']} moedas", f"{p['po']} de pó de forja", "uma pedra de proteção"]
        rng = random.Random(zlib.crc32(f"hora-ovo:{uid}:{int(h['start'])}".encode()))
        chance = min(1.0, n * EGG_STEP + 1e-9)
        data["hora"]["egg_chance"] = round(min(1.0, n * EGG_STEP), 3)
        if rng.random() < chance:  # o ovo da Reunião: do raro para cima, de um dos chefões que a conta ajudou a derrubar
            mother = petdefense.BOSSES[rng.choice(sorted(mine["falls"]))]
            egg_id = pet.lay_egg(con, uid, now, zlib.crc32(f"hora-ovo:{uid}:{int(h['start'])}".encode()), SRC, f"da {LABEL}",
                                 odds_=petreunion.egg_odds(), element=mother.get("element"))
            petgear.give(con, uid, "cristal", CRYSTALS, SRC)
            data["egg_ids"] = [egg_id]
            data["egg"] = f"Um ovo da {LABEL}, para abrir na chocadeira do rancho"
            data["mats"]["cristal"] = CRYSTALS
            parts.append(f"um ovo e {CRYSTALS} cristal de memória")
        if legend_to(table, h) == uid:  # a Hora cheia garante o lendário; sem ela, o item sai com as chances de sempre
            lrng = random.Random(zlib.crc32(f"hora-lendario-item:{int(h['start'])}".encode()))
            home = petdefense.BOSSES[lrng.choice(sorted(mine["falls"]))].get("element")
            item = petgear.make(lrng, max(1, best), 1, home if lrng.random() < .5 else None, petgear.cap(pet.level_of(state["xp"]), now), petgear.favored(home))
            if full:
                item["rarity"] = "lendario"
                item = petgear.uniquify(item)
            lost: list = []
            item_id = petgear.add(con, uid, item, f"{SRC}:{'lendario' if full else 'sorteio'}:{int(h['start'])}", now, state, force=True, lost=lost)
            data["gear"], data["dusted"] = [item_id], lost
            data["hora"]["drawn"], data["hora"]["legend"] = True, full
            kind = petgear.RARITIES[item["rarity"]]["label"].lower()
            parts.append(f"{petgear.name(item)} ({kind}, sorteado entre quem bateu)")
            notify.add(con, uid, "pet", f"A {LABEL} sorteou {'um lendário' if full else 'um item'} para você: {petgear.name(item)}. Está no baú da Hora, na Praça.",
                       link="#/inicio/bichinho?aba=lugares")
        petchest.boss(con, uid, CHEST_PLACE, "chefao", now, data)
        got = True
        pet._event(con, row, "boss", f"A {LABEL} de {day} pagou: {pet._names(parts)}. A conta ajudou a derrubar {n} de {len(places())} chefões "
                                     f"({round(mine['share'] * 100)}% da participação na Hora, {data['place_rank']}º de {len(ranked)})."
                                     + (" Todos caíram: a Hora cheia." if full else f" Caíram {len(down)} de {len(places())}."), now)
    return got


# --- a página -------------------------------------------------------------------------------------

def view(con: sqlite3.Connection, user_id: int | None, state: dict | None, now: float) -> dict:
    """Para a aba de eventos: a Hora de agora ou a próxima, os chefões (com a vida, na de agora), a rota do ativo e o placar da
    conta na de agora."""
    from . import pet, petdefense
    h = upcoming(now)
    live = h["start"] <= now
    out = {"label": LABEL, "starts_at": petdefense._iso(h["start"]), "ends_at": petdefense._iso(h["end"]), "live": live,
           "open": h["start"] - TEASE <= now, "experimental": h["session"] is not None, "power": h["power"],
           "places": [{"place": p, "place_label": pet.PLACES[p]["label"], "key": petdefense.BOSSES[p]["key"],
                       "label": petdefense.BOSSES[p]["label"], "region": bool(pet.PLACES[p].get("region"))} for p in places()],
           "egg_step": EGG_STEP}
    if live:
        out["bosses"] = lives(con, h, now)
        if user_id is not None:
            mine = standing(con, h).get(user_id)
            out["mine"] = {"falls": len(mine["falls"]), "share": round(mine["share"], 3)} if mine else {"falls": 0, "share": 0.0}
    m = _mark(state or {}, h) if state else None
    out["route"] = {"places": m["route"], "off": bool(m.get("off"))} if m else None
    return out

