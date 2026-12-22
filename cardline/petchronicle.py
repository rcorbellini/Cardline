"""O relato de uma luta com chefão no diário de quem lutou (05/12/2026, o dono: "no diário precisa tá bem completo as
informações do que aconteceu, quem foi que deu mais dano, quem mais caiu, quem levou o lendário"; e depois: "deveria ser
semelhante ao que fez pros três aqui, tanto pra eles quanto pra qualquer outro chefe").

Vale para toda luta em que mais de um bichinho pode bater junto e que deixa a conta em `pet_bosses` / `pet_boss_hits`:
o chefão de evento, o chamado do covil (e a Rainha das Doze) e a Reunião dos Filhos (os três irmãos de uma vez). O
relato sai uma vez por conta e por luta (`ref`), junto com o prêmio, e conta: quando começou, quem chamou (no covil),
cada queda com a hora e o tempo de luta (ou com quanta vida o chefão foi embora), quantos bichinhos lutaram, quem mais
bateu, quem mais caiu, quem mais fez combos, quem levou o lendário (na Reunião) e, no fim, a parte da conta.

As quedas de cada bichinho não ficam em `pet_boss_hits`: a rodada fechada as credita no estado da defesa da conta no lugar (`petlive.credit`)
(`count_falls`, o `boss_falls` do JSON), por luta (a chave da luta ao vivo, `petlive.at`: `chefao:<slot>`, ou `reuniao:<rslot>` nos três irmãos).
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime

FALLS_KEEP = 24  # quantas lutas a conta de quedas guarda no estado da defesa (as mais novas)


def count_falls(st: dict, key: str, falls: float) -> None:
    """Soma `falls` quedas do bichinho da conta na luta `key` (o estado da defesa do lugar, `st`)."""
    book = st.setdefault("boss_falls", {})
    book[key] = round(book.get(key, 0.0) + falls, 3)
    if len(book) > FALLS_KEEP:
        for old in list(book)[:len(book) - FALLS_KEEP]:
            del book[old]


def falls_of(con: sqlite3.Connection, user_id: int, place: str, key: str) -> int | None:
    """As quedas do bichinho da conta na luta `key`; None se a luta não foi contada (antes de 05/12/2026)."""
    d = con.execute("SELECT state FROM pet_defense WHERE user_id = ? AND place = ?", (user_id, place)).fetchone()
    book = (json.loads(d["state"]) if d and d["state"] else {}).get("boss_falls") or {}
    return int(book[key] + .5) if key in book else None


def _and(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " e " + parts[-1]


def _span(secs: float) -> str:
    m = int(max(0.0, secs) // 60 + .5)
    return f"{m} min" if m < 60 else f"{m // 60}h{m % 60:02d}"


def _br(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _pct(part: float, total: float) -> str:
    """A parte da participação (o dano, o que segurou e o que ajudou, `petlive.participation`): quem ajudou pouco aparece com "menos de 1%", e não com um 0% que parece que não bateu."""
    n = int(part / total * 100 + .5)
    return f"{n}%" if n or part <= 0 else "menos de 1%"


def _times(n: int) -> str:
    return f"{n} {'vez' if n == 1 else 'vezes'}"


def tale(con: sqlite3.Connection, slots: list[int], place: str, start: float, title: str, key: str, user_id: int | None = None,
         legend_user: int | None = None, names: dict[int, str] | None = None, visible: set[int] | None = None) -> str:
    """O relato da luta com os chefões `slots` (um só, ou os três irmãos) `place`, desde `start`. `title` abre o relato
    ("O relato do Kraken na Praia"), `key` é a chave da conta de quedas, `legend_user` a conta que levou o lendário (a
    Reunião), `names` o nome com artigo de um chefão que não é o do lugar (a Rainha das Doze, os irmãos da Reunião) e `user_id` a conta que lê (a
    parte dela fecha o relato)."""
    from . import petdefense, petlair
    clock = lambda ts: datetime.fromtimestamp(ts).astimezone().strftime("%Hh%M").replace("h00", "h")  # noqa: E731
    day = datetime.fromtimestamp(start).astimezone().strftime("%d/%m")
    q = ",".join("?" * len(slots))
    bosses = con.execute(f"SELECT slot, place, done, hp, hp_max, owner, tier FROM pet_bosses WHERE slot IN ({q})", slots).fetchall()
    by_slot = {b["slot"]: b for b in bosses}
    from .petdefense import _DMG_CAP  # o placar no teto (o dano que passou do float); aqui, só na hora: a defesa importa a crônica
    rows = con.execute(f"SELECT h.user_id, MIN(h.dmg, ?) AS dmg, h.combos, p.name FROM pet_boss_hits h LEFT JOIN pets p ON p.id = h.pet_id"
                       f" WHERE h.slot IN ({q}) ORDER BY h.rowid", (_DMG_CAP, *slots)).fetchall()
    who: dict[int, dict] = {}
    for r in rows:
        w = who.setdefault(r["user_id"], {"name": r["name"], "dmg": 0.0, "combos": 0})
        w["name"] = r["name"] or w["name"]
        w["dmg"] += r["dmg"]
        w["combos"] += r["combos"]
    for uid, w in who.items():
        w["falls"] = falls_of(con, uid, place, key)
        if visible is not None and uid not in visible:
            w["name"] = "Bichinho de perfil fechado"
    out = [f"{title} ({day}, {clock(start)}):"]
    first = by_slot.get(slots[0])
    if first is not None and first["owner"] is not None:
        caller = who.get(first["owner"], {}).get("name")
        grade = "" if not first["tier"] else f" no grau {petlair.roman(first['tier'])}"
        out.append(f"chamado{grade}" + (f" por {caller}." if caller else "."))
    if who:
        out.append(f"{_times(len(who)).split()[0]} {'bichinho lutou' if len(who) == 1 else 'bichinhos lutaram'}.")
    the = {s: (names or {}).get(s) or petdefense.boss_the(petdefense.BOSSES[by_slot[s]["place"]]) for s in slots if s in by_slot}
    fell = sorted((s for s in slots if s in by_slot and by_slot[s]["done"] is not None), key=lambda s: by_slot[s]["done"])
    stood = [s for s in slots if s in by_slot and by_slot[s]["done"] is None]
    if fell:
        drops = [f"{the[s]} às {clock(by_slot[s]['done'])} ({_span(by_slot[s]['done'] - start)} de luta)" for s in fell]
        out.append(f"{'As quedas' if len(slots) > 1 else 'A queda'}: {_and(drops)}.")
    if stood:
        left = [f"{the[s]} foi embora com {int(by_slot[s]['hp'] / by_slot[s]['hp_max'] * 100 + .5)}% da vida" for s in stood]
        out.append(f"No fim, {_and(left)}.")
    elif len(fell) > 1:
        out.append(f"{'Os três' if len(fell) == 3 else 'Todos'} caíram em {_span(by_slot[fell[-1]]['done'] - start)}.")
    total = sum(w["dmg"] for w in who.values()) or 1.0
    top = [w for w in sorted(who.values(), key=lambda w: -w["dmg"])[:3] if w["dmg"] > 0]
    if len(who) > 1 and top:
        out.append("Quem mais participou: " + _and([f"{w['name']} ({_pct(w['dmg'], total)} da participação)" for w in top]) + ".")
    falls = sorted((w for w in who.values() if w["falls"]), key=lambda w: -w["falls"])[:3]
    if len(who) > 1 and falls:
        out.append("Quem mais caiu: " + _and([f"{w['name']} ({_times(w['falls'])})" for w in falls]) + ".")
    combos = sorted((w for w in who.values() if w["combos"]), key=lambda w: -w["combos"])[:3]
    if len(who) > 1 and combos:
        out.append("Quem mais fez combos: " + _and([f"{w['name']} ({_br(w['combos'])})" for w in combos]) + ".")
    if legend_user is not None:
        out.append(f"O lendário da Rainha foi para {who.get(legend_user, {}).get('name') or 'um bichinho que estava lá'}.")
    me = who.get(user_id) if user_id is not None else None
    if me:
        mine = f"{me['name']}: {_pct(me['dmg'], total)} da participação, {_br(me['combos'])} {'combo' if me['combos'] == 1 else 'combos'}"
        if me["falls"] is not None:
            mine += f", caiu {_times(me['falls'])}" if me["falls"] else ", não caiu nenhuma vez"
        out.append(mine + ".")
    return " ".join(out)


def boss_tale(con: sqlite3.Connection, slot: int, user_id: int) -> str:
    """O relato de um chefão só (o de evento, o chamado do covil, a Rainha das Doze), pela linha dele em `pet_bosses`."""
    from . import petdefense
    b = con.execute("SELECT place, starts_at, owner, tier FROM pet_bosses WHERE slot = ?", (slot,)).fetchone()
    spec = petdefense.BOSSES[b["place"]]
    queen = b["tier"] == 0  # a chamada com as relíquias, a do painel e a da Reunião (a fase 2)
    name = "da Rainha das Doze" if queen else petdefense.boss_the(spec, before="de")
    return tale(con, [slot], b["place"], datetime.fromisoformat(b["starts_at"]).timestamp(), f"O relato {name} {petdefense.IN[b['place']]}",
                f"chefao:{slot}", user_id, names={slot: "a Rainha das Doze"} if queen else None)
