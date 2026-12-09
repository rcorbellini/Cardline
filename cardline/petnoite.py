"""A Noite da Arena (09/12/2026, o pedido do dono: "um evento de Arena por semana, ou seja em determinado horário vai ter
evento pra que seja atrativo todos colocarem seus principais na arena").

Nada novo na luta: é a Arena contínua de sempre (`pet.arena_round`, os ciclos de 3 minutos, o placar de `petarena.POINTS`),
numa hora marcada da semana, com um prêmio no fim. O prêmio é o da Reunião dos Filhos recontextualizado (o degrau 3 da
escada, `docs/bichinho-mecanicas.md`): a parte paga as moedas e o pó de um irmão da Reunião (`petreunion.COINS`, `PO`,
`PO_K`, o pó pelo grau do recorde da conta), a presença garante o baú, e um lendário por Noite é sorteado entre quem lutou,
com o peso dos ciclos lutados (como o `petreunion.legend_to`, com o peso das quedas vistas).

- **A agenda:** todo sábado (`DAY`), das 20h às 22h (`HOUR`, `STAY`), no horário de Brasília, e as Noites que o
  administrador chama no painel (Admin → Chefões, `petsessions` com o tipo `arena`).
- **Quem leva:** a conta que lutou `PRESENCE` ciclos ou mais da Noite (o ativo ou um morador: o lutador da conta na Arena).
- **A parte:** os pontos da conta na Noite sobre os do 1º dela (0 a 1). O mais forte leva o teto, quem fica atrás leva a
  base e um pedaço (a trava "sem liga nivelada": o esforço do farm aparece aqui, e o lendário não depende dele).
- **O prêmio:** chega quando a pessoa abre o bichinho depois do fim (como a liga, `petleague.settle`), na Arena, num baú da
  liga com a marca da Noite (`petchest.league`, `night`). Uma vez por Noite por conta (`pet_mats`, `PAID_KEY`).
- **O aviso:** uma hora antes, no sino e no celular (`warn`, na varredura).

A régua: `scripts/bichinho_arena_noite.py`.
"""

from __future__ import annotations

import json
import random
import sqlite3
import zlib
from datetime import datetime, timedelta, timezone

from . import notify, petsessions

DAY, HOUR, TZ = 5, 20, -3  # o sábado (segunda é 0), às 20h, no horário de Brasília (UTC-3)
STAY = 2 * 3600.0  # quanto dura: 40 ciclos de 3 minutos
WARN = 3600.0  # o aviso no sino e no celular, antes de começar
TEASE = 48 * 3600.0  # o selo da Noite com a contagem no ponto da Arena do mapa, antes de começar (como o da Reunião, `petreunion.TEASE`)
WEEK = 7 * 86400.0
PRESENCE = 10  # os ciclos lutados na Noite para levar o baú (meia hora)
SETTLE = 4 * 60.0  # o prêmio sai tanto depois do fim: o último ciclo aberto antes do fim já fechou (`pet.ROUND_EVERY` e folga)
BACK = 8 * 86400.0  # as Noites pagas para trás (o placar dos ciclos fica `pet.ROUND_KEEP`)
PAID_KEY, WARN_KEY = "arena_noite", "arena_noite_aviso"  # na conta (`pet_mats`): o começo (em minutos) da última Noite paga e da avisada
CHAMP_KEY = "arena_noite_campeao"  # na conta: quantas Noites ela venceu (a contagem do campeão)
HORN_KEY = "trombeta"  # na conta: as Trombetas do Desafiante guardadas (`petsessions.horn` gasta uma)
HORN_PRIZE = 1  # as trombetas que o campeão leva
SRC = "noite"
LABEL = "Noite da Arena"


def _scheduled(ts: float) -> float:
    """O começo da primeira Noite da agenda que ainda não acabou em `ts`."""
    shift = TZ * 3600.0
    day = int((ts + shift) // 86400)
    back = ((day + 3) % 7 - DAY) % 7  # 01/01/1970 foi uma quinta (3)
    start = (day - back) * 86400.0 + HOUR * 3600.0 - shift
    while start + STAY <= ts:
        start += WEEK
    return start


def nights(t0: float, t1: float) -> list[dict]:
    """As Noites (da agenda e do painel) que cruzam [t0, t1), da mais antiga para a mais nova: `start`, `end` e `session`."""
    out = []
    s = _scheduled(t0 - STAY)
    while s < t1:
        if s + STAY > t0:
            out.append({"start": s, "end": s + STAY, "session": None})
        s += WEEK
    for x in petsessions.arenas():
        if x["start"] < t1 and x["end"] > t0 and x["end"] > x["start"]:
            out.append({"start": x["start"], "end": x["end"], "session": x["id"]})
    return sorted(out, key=lambda n: n["start"])


def at(ts: float) -> dict | None:
    """A Noite que está acontecendo em `ts`, ou None."""
    return next((n for n in nights(ts, ts + 1) if n["start"] <= ts < n["end"]), None)


def upcoming(ts: float) -> dict:
    """A Noite de agora ou a próxima (da agenda ou do painel)."""
    now = at(ts)
    if now:
        return now
    return min(nights(ts, ts + WEEK + 1), key=lambda n: n["start"])


def cycles(night: dict) -> int:
    from . import pet
    return int((night["end"] - night["start"]) // pet.ROUND_EVERY)


# --- o prêmio -------------------------------------------------------------------------------------

def prize(share: float, grade: int) -> dict:
    """O que a parte paga: as moedas e o pó de um irmão da Reunião (o pó pelo grau do recorde) e uma pedra de proteção."""
    from . import petlair, petreunion
    share = max(0.0, min(1.0, share))
    coins = petreunion.COINS[0] + int(petreunion.COINS[1] * share)
    po = max(petreunion.PO[0] + int(petreunion.PO[1] * share), round(petlair.po(grade) * (petreunion.PO_K + share)))
    return {"coins": coins, "po": po, "pedra": 1}


def standing(con: sqlite3.Connection, night: dict) -> dict[int, dict]:
    """O placar da Noite de cada conta: os pontos, os ciclos, a parte e se levou o baú (`ok`)."""
    from . import pet
    tally = pet.arena_tally(con, night["start"], night["end"])
    top = max((t["pontos"] for t in tally.values()), default=0) or 1
    return {uid: {"pontos": t["pontos"], "ciclos": t["ciclos"], "share": t["pontos"] / top, "ok": t["ciclos"] >= PRESENCE}
            for uid, t in tally.items()}


def legend_to(con: sqlite3.Connection, night: dict, table: dict[int, dict] | None = None) -> int | None:
    """A conta que leva o lendário da Noite: sorteada entre quem levou o baú, com o peso dos ciclos lutados. A semente é o
    começo da Noite, então o sorteio sai igual para todas as contas, em qualquer hora depois do fim."""
    table = standing(con, night) if table is None else table
    ok = sorted((uid, t["ciclos"]) for uid, t in table.items() if t["ok"])
    if not ok:
        return None
    rng = random.Random(zlib.crc32(f"noite-lendario:{int(night['start'])}".encode()))
    return rng.choices([u for u, _ in ok], weights=[n for _, n in ok])[0]


def champions(table: dict[int, dict]) -> list[int]:
    """O campeão da Noite: o 1º do placar entre quem levou o baú (no empate, os dois). Ninguém, se ninguém levou."""
    ok = {u: t for u, t in table.items() if t["ok"]}
    if not ok:
        return []
    best = max(t["pontos"] for t in ok.values())
    return sorted(u for u, t in ok.items() if t["pontos"] == best)


def titles(con: sqlite3.Connection, user_id: int) -> int:
    return _mat(con, user_id, CHAMP_KEY)


def last_champions(con: sqlite3.Connection, now: float) -> dict | None:
    """A última Noite que acabou (até `BACK`): o dia, os campeões e a contagem de cada um."""
    done = [n for n in nights(now - BACK, now) if n["end"] + SETTLE <= now]
    if not done:
        return None
    night = done[-1]
    champs = champions(standing(con, night))
    return {"day": datetime.fromtimestamp(night["start"], timezone(timedelta(hours=TZ))).strftime("%d/%m"), "champions": champs,
            "start": night["start"]}


def _mat(con: sqlite3.Connection, user_id: int, key: str) -> int:
    row = con.execute("SELECT n FROM pet_mats WHERE user_id = ? AND key = ?", (user_id, key)).fetchone()
    return row["n"] if row else 0


def _set_mat(con: sqlite3.Connection, user_id: int, key: str, n: int) -> None:
    con.execute("INSERT INTO pet_mats(user_id, key, n) VALUES (?, ?, ?) ON CONFLICT(user_id, key) DO UPDATE SET n = excluded.n",
                (user_id, key, n))


def settle(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """O prêmio das Noites que acabaram e ainda não pagaram esta conta (até `BACK` para trás), no bichinho vivo dela: as
    moedas no bolso dele, o pó e a pedra na conta, o lendário no baú de itens; o que entrou fica num baú na Arena."""
    from . import pet, petchest, petgear, petlair
    uid = row["user_id"]
    paid = _mat(con, uid, PAID_KEY)
    due = [n for n in nights(now - BACK, now - SETTLE) if n["end"] + SETTLE <= now and int(n["start"] // 60) > paid]
    if not due:
        return False
    _set_mat(con, uid, PAID_KEY, int(due[-1]["start"] // 60))
    for night in due:
        table = standing(con, night)
        mine = table.get(uid)
        if not mine or not mine["ok"]:
            continue
        best = con.execute("SELECT MAX(best) FROM pet_defense WHERE user_id = ?", (uid,)).fetchone()[0] or 1
        p = prize(mine["share"], petlair.tier_at(best))
        state["coins"] += p["coins"]
        petgear.flow(con, uid, "moedas", p["coins"], SRC)
        petgear.give(con, uid, "po", p["po"], SRC)
        petgear.give(con, uid, "pedra", p["pedra"], SRC)
        ranked = sorted(table, key=lambda u: -table[u]["pontos"])
        data = {"coins": p["coins"], "mats": {"po": p["po"], "pedra": p["pedra"]},
                "night": {"day": datetime.fromtimestamp(night["start"], timezone(timedelta(hours=TZ))).strftime("%d/%m"),
                          "pontos": mine["pontos"], "ciclos": mine["ciclos"], "share": round(mine["share"], 3),
                          "rank": ranked.index(uid) + 1, "of": len(ranked), "legend": False}}
        parts = [f"{p['coins']} moedas", f"{p['po']} de pó de forja", "uma pedra de proteção"]
        if legend_to(con, night, table) == uid:
            lrng = random.Random(zlib.crc32(f"noite-lendario-item:{int(night['start'])}".encode()))
            item = petgear.make(lrng, max(1, best), 1, None, petgear.cap(pet.level_of(state["xp"]), now), None)
            item["rarity"] = "lendario"
            item = petgear.uniquify(item)
            lost: list = []
            item_id = petgear.add(con, uid, item, f"{SRC}:lendario:{int(night['start'])}", now, state, force=True, lost=lost)
            data["gear"], data["dusted"] = [item_id], lost
            data["night"]["legend"] = True
            parts.append(f"{petgear.name(item)} (lendário, sorteado entre quem lutou)")
            notify.add(con, uid, "pet", f"A {LABEL} sorteou um lendário para você: {petgear.name(item)}. Está no baú da Arena.",
                       link="#/inicio/bichinho?aba=lugares")
        if uid in champions(table):  # o campeão: a contagem e a Trombeta do Desafiante, que só sai daqui
            n = titles(con, uid) + 1
            _set_mat(con, uid, CHAMP_KEY, n)
            petgear.give(con, uid, HORN_KEY, HORN_PRIZE, SRC)
            data["night"].update(champion=True, titles=n, horns=HORN_PRIZE)
            parts.append("a Trombeta do Desafiante")
            notify.add(con, uid, "pet", f"Sua conta foi a campeã da {LABEL} de {data['night']['day']} (a {n}ª vez): a Trombeta do Desafiante "
                       "está guardada. Toque num lugar de defesa e chame um chefão de evento para todos.", link="#/inicio/bichinho?aba=lugares")
        petchest.league(con, uid, now, data)
        pet._event(con, row, "fight", f"A {LABEL} de {data['night']['day']} pagou: {pet._names(parts)}. A conta fez "
                                      f"{mine['pontos']} pontos em {mine['ciclos']} ciclos ({data['night']['rank']}º de {len(ranked)}).", now)
    return True


# --- o aviso e a página ---------------------------------------------------------------------------

def warn(con: sqlite3.Connection, now: float) -> int:
    """O aviso de uma hora antes, uma vez por conta com bichinho vivo (na varredura). Devolve quantos saíram."""
    from . import pet
    night = upcoming(now)
    if not night["start"] - WARN <= now < night["start"]:
        return 0
    mark = int(night["start"] // 60)
    sent = 0
    with con:
        for r in con.execute(f"SELECT DISTINCT user_id FROM pets WHERE {pet.LIVE}").fetchall():
            if _mat(con, r["user_id"], WARN_KEY) >= mark:
                continue
            _set_mat(con, r["user_id"], WARN_KEY, mark)
            notify.add(con, r["user_id"], "pet", f"A {LABEL} começa em uma hora: {_clock(night['start'])} até {_clock(night['end'], hour_only=True)}. "
                       f"Ponha o seu mais forte na Arena: quem luta {PRESENCE} ciclos leva o baú, e um lendário é sorteado entre todos.",
                       link="#/inicio/bichinho?aba=lugares")
            sent += 1
    return sent


def _clock(ts: float, hour_only: bool = False) -> str:
    local = datetime.fromtimestamp(ts, timezone(timedelta(hours=TZ)))
    hm = local.strftime("%Hh") + (f"{local.minute:02d}" if local.minute else "")
    return hm if hour_only else local.strftime("%d/%m, ") + hm


def view(con: sqlite3.Connection, user_id: int, now: float) -> dict:
    """Para o cartão da Arena: a Noite de agora ou a próxima, o placar da conta nela, o campeão da última (com a contagem)
    e as trombetas da conta."""
    from . import feed, petdefense, petgear
    night = upcoming(now)
    live = night["start"] <= now < night["end"]
    out = {"label": LABEL, "starts_at": petdefense._iso(night["start"]), "ends_at": petdefense._iso(night["end"]), "live": live,
           "cycles": cycles(night), "presence": PRESENCE, "tease": TEASE}
    if live:
        table = standing(con, {**night, "end": now + 1})
        mine = table.get(user_id, {"pontos": 0, "ciclos": 0, "share": 0.0, "ok": False})
        out["mine"] = {"pontos": mine["pontos"], "ciclos": mine["ciclos"], "share": round(mine["share"], 3)}
        out["fighting"] = len(table)
    last = last_champions(con, now)
    if last and last["champions"]:
        from . import auth
        u = auth.get_user(con, user_id)
        seen = (feed.visible(con, u) if u else set()) | {user_id}  # como o placar do dia: só quem a conta vê
        people: dict = {}
        # a contagem de quem ainda não abriu o bichinho depois da Noite (o prêmio sai quando ele abre) já conta esta
        mark = int(last["start"] // 60)
        shown = [{"owner": feed._person(con, c, people), "titles": titles(con, c) + (_mat(con, c, PAID_KEY) < mark)}
                 for c in last["champions"] if c in seen]
        if shown:
            out["last"] = {"day": last["day"], "champions": shown}
    ended = [n for n in nights(now - BACK, now) if n["end"] <= now]
    if ended:  # o resultado da última que acabou (`report`, em GET /api/pet/arena/noite)
        out["result"] = {"day": datetime.fromtimestamp(ended[-1]["start"], timezone(timedelta(hours=TZ))).strftime("%d/%m")}
    out["titles"] = titles(con, user_id)
    out["horns"] = petgear.mats(con, user_id).get(HORN_KEY, 0)
    return out


# --- o resultado da Noite (09/12/2026, o dono: "ao finalizar esse evento deveria ter um painel semelhante a esse do treinador
# Apito por jogador e ter também um ranking de quem causou mais dano, quem tankou mais, quem curou mais") -------------------
# Nada novo é guardado: cada ciclo fechado da Arena já tem o que cada lutador deu, levou e curou (`petarena.combat`). O
# resultado soma os ciclos da Noite por conta. Os rankings não pagam nada (o prêmio continua sendo o do placar).

RANKS = ("dano", "levado", "curado")
RANK_TOP = 5  # quantos de cada ranking a página mostra (a conta de quem olha aparece sempre, com a posição)


def _blank() -> dict:
    return {"dano": 0.0, "levado": 0.0, "curado": 0.0, "por_tipo": {}, "levado_tipo": {}, "poderes": 0, "combos": 0,
            "quedas": 0, "vivo": 0.0, "ciclos": 0, "erros": 0, "pets": {}}


def tally(con: sqlite3.Connection, night: dict) -> dict[int, dict]:
    """O que cada conta fez na Noite, somado dos ciclos: o dano dado (e de que tipo), o levado, o curado, os poderes, os
    combos, as quedas e o tempo vivo. O bichinho que lutou por ela vai em `pets` (o nome e os ciclos de cada um)."""
    from . import pet
    out: dict[int, dict] = {}
    for r in con.execute("SELECT json_extract(log, '$.combat') AS c, json_extract(log, '$.fighters') AS f FROM pet_battles"
                         " WHERE at >= ? AND at < ? AND json_extract(log, '$.cycle') = 1 AND json_extract(log, '$.combat') IS NOT NULL"
                         " ORDER BY id", (pet._iso(night["start"]), pet._iso(night["end"]))):
        fighters, combat = json.loads(r["f"] or "[]"), json.loads(r["c"] or "[]")
        for f, c in zip(fighters, combat):
            if not f.get("user"):
                continue
            a = out.setdefault(int(f["user"]), _blank())
            a["dano"] += c.get("dealt_total", 0.0)
            a["levado"] += c.get("taken_total", 0.0)
            a["curado"] += c.get("healed", 0.0)
            for src, dst in (("dealt", "por_tipo"), ("taken", "levado_tipo")):
                for k, v in (c.get(src) or {}).items():
                    a[dst][k] = a[dst].get(k, 0.0) + v
            a["poderes"] += c.get("powers", 0)
            a["combos"] += c.get("combos", 0)
            a["quedas"] += c.get("downs", 0)
            a["vivo"] += c.get("alive", 0.0)
            a["erros"] += c.get("miss", 0)
            a["ciclos"] += 1
            name = f.get("name") or ""
            a["pets"][name] = a["pets"].get(name, 0) + 1
    return out


def _sheet(a: dict, table: dict | None) -> dict:
    """A linha de uma conta no resultado, com os números redondos e as médias (como o painel do treinador)."""
    dealt = a["por_tipo"]
    out = {k: round(a[k]) for k in ("dano", "levado", "curado")} | {k: a[k] for k in ("poderes", "combos", "quedas", "ciclos", "erros")}
    out.update(vivo=round(a["vivo"]), dps=round(a["dano"] / a["vivo"], 1) if a["vivo"] else 0.0,
               dtps=round(a["levado"] / a["vivo"], 1) if a["vivo"] else 0.0,
               por_poder=round(dealt.get("poder", 0.0) / a["poderes"]) if a["poderes"] else None,
               por_tipo={k: round(v) for k, v in sorted(dealt.items(), key=lambda kv: -kv[1]) if v >= 1},
               levado_tipo={k: round(v) for k, v in sorted(a["levado_tipo"].items(), key=lambda kv: -kv[1]) if v >= 1},
               pets=[{"name": n, "ciclos": c} for n, c in sorted(a["pets"].items(), key=lambda kv: -kv[1])],
               pontos=(table or {}).get("pontos", 0), ok=bool((table or {}).get("ok")))
    return out


def report(con: sqlite3.Connection, user_id: int, now: float) -> dict:
    """O resultado da última Noite que acabou (até `BACK`): o painel de cada conta e os rankings de quem causou mais dano,
    quem levou mais (o tanque) e quem curou mais. Só tem nome quem a conta de quem olha vê (`feed.visible`, como a Arena ao
    vivo); os outros aparecem sem nome. Sem Noite acabada, LookupError."""
    from . import auth, feed
    done = [n for n in nights(now - BACK, now) if n["end"] <= now]
    if not done:
        raise LookupError("Nenhuma Noite da Arena acabou ainda. O resultado aparece quando a próxima terminar.")
    night = done[-1]
    sums, table = tally(con, night), standing(con, night)
    u = auth.get_user(con, user_id)
    seen = (feed.visible(con, u) if u else set()) | {user_id}
    people: dict = {}
    champs = set(champions(table))
    players = []
    for uid, a in sums.items():
        row = _sheet(a, table.get(uid)) | {"me": uid == user_id, "champion": uid in champs}
        if uid in seen:
            row["owner"] = feed._person(con, uid, people)
        else:  # quem a conta não vê: sem nome nem bichinho
            row["pets"] = []
        players.append(row)
    players.sort(key=lambda p: (-p["pontos"], -p["dano"]))
    for i, p in enumerate(players):
        p["rank"] = i + 1
    ranks = {}
    for key in RANKS:
        order = sorted(range(len(players)), key=lambda i: (-players[i][key], players[i]["rank"]))
        order = [i for i in order if players[i][key] > 0]
        top = order[:RANK_TOP]
        mine = next((i for i in order if players[i]["me"]), None)
        ranks[key] = [{"player": i, "pos": order.index(i) + 1, "value": players[i][key]} for i in top]
        if mine is not None and mine not in top:
            ranks[key].append({"player": mine, "pos": order.index(mine) + 1, "value": players[mine][key]})
    local = datetime.fromtimestamp(night["start"], timezone(timedelta(hours=TZ)))
    return {"label": LABEL, "day": local.strftime("%d/%m"), "starts_at": _iso(night["start"]), "ends_at": _iso(night["end"]),
            "cycles": cycles(night), "presence": PRESENCE, "players": players, "ranks": ranks,
            "settled": night["end"] + SETTLE <= now}


def _iso(ts: float) -> str:
    from . import petdefense
    return petdefense._iso(ts)
