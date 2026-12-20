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
import math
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
FLOOR = 1.25  # o piso das moedas do baú: tanto vezes o que a defesa daria à conta nas horas da Noite (09/12/2026, o dono: "mesmo
# perdendo ele precisa ter ganhos, a ponto de querer ir em vez de farmar uma defesa")
FLOOR_DAYS = 7  # os dias antes da Noite que medem a defesa da conta (`pet_flow`, a origem `defesa`)
LEGEND_MIN = 5_000  # a soma dos pontos da Noite (todas as contas) que garante o lendário; abaixo, o item sorteado sai com as chances
# normais (09/12/2026, o dono). Medido no banco de 09/12 (`scripts/bichinho_arena_noite.py --minimo`): 2 contas fazem de 240 a
# 1.830 pontos numa Noite, 3 de 1.065 a 3.705, 4 de 1.745 a 5.240, 6 ou mais de 7.660 para cima, e as 9 de hoje, 9.875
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

def prize(share: float, grade: int, defense: float = 0.0) -> dict:
    """O que a parte paga: as moedas e o pó de um irmão da Reunião (o pó pelo grau do recorde) e uma pedra de proteção. As
    moedas têm o piso de `FLOOR` vezes o que a defesa daria à conta nas horas da Noite (`defense`, de `defense_coins`): até o
    último do placar sai ganhando de quem ficou defendendo."""
    from . import petlair, petreunion
    share = max(0.0, min(1.0, share))
    coins = max(petreunion.COINS[0] + int(petreunion.COINS[1] * share), math.ceil(FLOOR * defense))
    po = max(petreunion.PO[0] + int(petreunion.PO[1] * share), round(petlair.po(grade) * (petreunion.PO_K + share)))
    return {"coins": coins, "po": po, "pedra": 1}


def defense_coins(con: sqlite3.Connection, user_id: int, night: dict) -> float:
    """As moedas que a defesa daria à conta nas horas da Noite: a média por hora dos `FLOOR_DAYS` dias antes dela (`pet_flow`,
    a origem `defesa`), vezes a duração. Conta nova divide pelos mesmos dias (o piso fica baixo, e a parte paga)."""
    day = datetime.fromtimestamp(night["start"], timezone(timedelta(hours=TZ))).date()
    since = (day - timedelta(days=FLOOR_DAYS)).isoformat()
    got = con.execute("SELECT COALESCE(SUM(gain), 0) FROM pet_flow WHERE user_id = ? AND res = 'moedas' AND src = 'defesa'"
                      " AND day >= ? AND day < ?", (user_id, since, day.isoformat())).fetchone()[0]
    return got / (FLOOR_DAYS * 86400.0) * (night["end"] - night["start"])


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
    from . import pet, petchest, petgear, petgoals, petlair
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
        p = prize(mine["share"], petlair.tier_at(best), defense_coins(con, uid, night))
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
            full = sum(t["pontos"] for t in table.values()) >= LEGEND_MIN  # a Noite cheia garante o lendário; a vazia, as chances normais
            lrng = random.Random(zlib.crc32(f"noite-lendario-item:{int(night['start'])}".encode()))
            item = petgear.make(lrng, max(1, best), 1, None, petgear.cap(pet.level_of(state["xp"]), now), None)
            if full:
                item["rarity"] = "lendario"
                item = petgear.uniquify(item)
            lost: list = []
            item_id = petgear.add(con, uid, item, f"{SRC}:{'lendario' if full else 'sorteio'}:{int(night['start'])}", now, state, force=True, lost=lost)
            data["gear"], data["dusted"] = [item_id], lost
            data["night"]["legend"] = full
            data["night"]["drawn"] = True
            kind = petgear.RARITIES[item["rarity"]]["label"].lower()
            parts.append(f"{petgear.name(item)} ({kind}, sorteado entre quem lutou)")
            notify.add(con, uid, "pet", f"A {LABEL} sorteou {'um lendário' if full else 'um item'} para você: {petgear.name(item)}. Está no baú da Arena.",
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
        petgoals.tick(con, row, state, "noite", now)  # o objetivo da semana: levar o baú da Noite (20/12/2026, o dono)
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
        out["points"] = sum(t["pontos"] for t in table.values())  # a soma da Noite: no `LEGEND_MIN`, o lendário é garantido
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
    if ended:  # o resultado da última que acabou (`report`, em GET /api/pet/arena/noite), com o baú da conta, se veio
        rday = datetime.fromtimestamp(ended[-1]["start"], timezone(timedelta(hours=TZ))).strftime("%d/%m")
        out["result"] = {"day": rday, "start": petdefense._iso(ended[-1]["start"])}
        for r in con.execute("SELECT opened, data FROM pet_chests WHERE user_id = ? AND kind = 'liga' ORDER BY id DESC LIMIT 20", (user_id,)):
            n = json.loads(r["data"]).get("night") or {}
            if n.get("day") == rday:
                out["result"].update(rank=n.get("rank"), of=n.get("of"), chest=not r["opened"], champion=bool(n.get("champion")))
                break
    out["titles"] = titles(con, user_id)
    out["lineup"] = lineup(con, user_id, now)  # a escalação: quem vai, em que pé, e quem pode ir
    if out["lineup"]["open"]:  # quantas contas já escalaram alguém (para o aviso da Noite; sem nomes)
        out["escalated"] = len({r["user_id"] for r in _marked(con, night)})
    out["legend_min"] = LEGEND_MIN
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
    for r in con.execute("SELECT json_extract(log, '$.combat') AS c, json_extract(log, '$.fighters') AS f, json_extract(log, '$.sheets') AS sh,"
                         " json_extract(log, '$.who') AS who FROM pet_battles"
                         " WHERE at >= ? AND at < ? AND json_extract(log, '$.cycle') = 1 AND json_extract(log, '$.combat') IS NOT NULL"
                         " ORDER BY id", (pet._iso(night["start"]), pet._iso(night["end"]))):
        # quem é cada um: a lista dos lutadores; no ciclo que já perdeu a reprise (e a lista junto), as fichas, na mesma ordem
        # (o resultado de 09/12 contava só os ciclos com a reprise: "2 ciclos" de quem lutou os 40)
        who = json.loads(r["who"] or "{}")
        fighters = json.loads(r["f"] or "null") or [{"user": x.get("user"), "name": who.get(str(x.get("user")))} for x in json.loads(r["sh"] or "[]")]
        combat = json.loads(r["c"] or "[]")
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
    if table:  # os ciclos do placar (o mesmo que decide o baú)
        out["ciclos"] = table["ciclos"]
    return out


def report(con: sqlite3.Connection, user_id: int, now: float) -> dict:
    """O resultado da última Noite que acabou (até `BACK`): o painel de cada conta e os rankings de quem causou mais dano,
    quem levou mais (o tanque) e quem curou mais. Só tem nome quem a conta de quem olha vê (`feed.visible`, como a Arena ao
    vivo); os outros aparecem sem nome. Sem Noite acabada, LookupError."""
    from . import auth, feed, pet, petarena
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
    day = local.strftime("%d/%m")
    # o resultado que se entende de relance (09/12/2026, o dono: "nem consegui entender quem ganhou… nem vi meu prêmio… nem
    # pódio nem participantes"): o desenho de cada um, o ciclo de cada um para a reprise, o seu baú e o item da Noite
    looks, best = _faces(con, night, user_id)
    for p in players:
        uid = p["owner"]["id"] if "owner" in p else None
        if uid is not None:
            p["sprite"] = looks.get(uid)
        if uid is not None or p["me"]:
            p["replay"] = best.get(uid if uid is not None else user_id)
    total = sum(t["pontos"] for t in table.values())
    legend = legend_to(con, night, table)
    acts = pet.arena_tally(con, night["start"], night["end"])  # de onde vieram os pontos: abates, ajudas, time e último em pé
    for p in players:  # o prêmio de cada um que a conta vê (10/12/2026, o dono: "no pódio podia mostrar os prêmios deles")
        uid = p["owner"]["id"] if "owner" in p else (user_id if p["me"] else None)
        if uid is None:
            continue
        p["acoes"] = {k: (acts.get(uid) or {}).get(k, 0) for k in petarena.POINTS}
        if p["ok"]:
            p["premio"] = _prize_of(con, uid, day, table, night) | {"item": "lendario" if legend == uid and total >= LEGEND_MIN else "sorteado" if legend == uid else None}
    item = {"sure": total >= LEGEND_MIN, "points": total, "min": LEGEND_MIN, "mine": legend == user_id,
            "owner": feed._person(con, legend, people) if legend is not None and legend in seen else None, "hidden": legend is not None and legend not in seen}
    return {"label": LABEL, "day": day, "starts_at": _iso(night["start"]), "ends_at": _iso(night["end"]), "points_rule": petarena.POINTS,
            "cycles": cycles(night), "presence": PRESENCE, "players": players, "ranks": ranks, "item": item,
            "prize": _my_prize(con, user_id, day, table.get(user_id), night, now), "settled": night["end"] + SETTLE <= now}


def _faces(con: sqlite3.Connection, night: dict, viewer: int) -> tuple[dict[int, dict], dict[int, int]]:
    """O desenho do bichinho que mais lutou por cada conta na Noite (das reprises guardadas) e o ciclo de cada conta para a
    reprise: o de mais pontos dela entre os que guardam a luta e que quem olha também lutou (só quem lutou vê o ciclo)."""
    from . import pet, petart
    counts: dict[int, dict] = {}
    best: dict[int, tuple[int, int]] = {}
    for r in con.execute("SELECT id, json_extract(log, '$.fighters') AS f, json_extract(log, '$.scores') AS sc, json_extract(log, '$.users') AS u"
                         " FROM pet_battles WHERE at >= ? AND at < ? AND json_extract(log, '$.cycle') = 1"
                         " AND json_extract(log, '$.replay') IS NOT NULL ORDER BY id", (pet._iso(night["start"]), pet._iso(night["end"]))):
        users = set(json.loads(r["u"] or "[]"))
        scores = json.loads(r["sc"] or "{}")
        for f in json.loads(r["f"] or "[]"):
            uid = f.get("user")
            if uid is None:
                continue
            seen = counts.setdefault(uid, {})
            seen[f["pet"]] = (seen.get(f["pet"], (0, f))[0] + 1, f)
            pts = (scores.get(str(uid)) or {}).get("pontos", 0)
            if viewer in users and pts >= best.get(uid, (-1, 0))[0]:
                best[uid] = (pts, r["id"])
    looks = {}
    for uid, pets in counts.items():
        f = max(pets.values(), key=lambda x: x[0])[1]
        looks[uid] = petart.sprite(f["seed"], f["element"], f["stage"], f["form"], ("idle",), f.get("style"), f.get("form2"), f.get("element2"),
                                   f.get("body"), f.get("shiny", False), f.get("gear"), f.get("rarity", "comum"), f.get("quirks"), f.get("marks"), f.get("origin"))
    return looks, {uid: b[1] for uid, b in best.items()}


def _prize_of(con: sqlite3.Connection, uid: int, day: str, table: dict, night: dict) -> dict:
    """O que o baú da Noite deu (ou vai dar) a uma conta que o levou: o do baú, se já saiu; senão, a mesma conta do
    pagamento (`settle`), que sai quando ela abrir o bichinho."""
    from . import petlair
    for r in con.execute("SELECT data FROM pet_chests WHERE user_id = ? AND kind = 'liga' ORDER BY id DESC LIMIT 20", (uid,)):
        d = json.loads(r["data"])
        if (d.get("night") or {}).get("day") == day:
            return {"coins": d.get("coins", 0), "po": (d.get("mats") or {}).get("po", 0), "pedra": (d.get("mats") or {}).get("pedra", 0),
                    "trombeta": bool((d.get("night") or {}).get("champion"))}
    best = con.execute("SELECT MAX(best) FROM pet_defense WHERE user_id = ?", (uid,)).fetchone()[0] or 1
    p = prize(table[uid]["share"], petlair.tier_at(best), defense_coins(con, uid, night))
    return {"coins": p["coins"], "po": p["po"], "pedra": p["pedra"], "trombeta": uid in champions(table)}


def _my_prize(con: sqlite3.Connection, user_id: int, day: str, mine: dict | None, night: dict, now: float) -> dict:
    """O prêmio da conta na Noite: o baú dela (o que tinha e se já abriu), ou por que não veio (os ciclos, o pagamento que
    sai quando ela abre o bichinho depois do fim)."""
    from . import petgear
    for r in con.execute("SELECT id, opened, data FROM pet_chests WHERE user_id = ? AND kind = 'liga' ORDER BY id DESC LIMIT 20", (user_id,)):
        d = json.loads(r["data"])
        n = d.get("night") or {}
        if n.get("day") != day:
            continue
        gear = []
        for gid in d.get("gear", []):
            g = con.execute("SELECT * FROM pet_gear WHERE id = ?", (gid,)).fetchone()
            if g:
                gear.append({"name": petgear.name(dict(g)), "rarity": g["rarity"]})
        return {"state": "aberto" if r["opened"] else "fechado", "coins": d.get("coins", 0), "po": (d.get("mats") or {}).get("po", 0),
                "pedra": (d.get("mats") or {}).get("pedra", 0), "gear": gear, "rank": n.get("rank"), "of": n.get("of"),
                "champion": bool(n.get("champion")), "horns": n.get("horns", 0)}
    if not mine:
        return {"state": "fora"}
    if not mine["ok"]:
        return {"state": "sem_bau", "ciclos": mine["ciclos"], "need": PRESENCE}
    return {"state": "a_caminho" if night["end"] + SETTLE > now else "ao_abrir"}


def _iso(ts: float) -> str:
    from . import petdefense
    return petdefense._iso(ts)


# --- a escalação (09/12/2026, o dono: "o ideal seria já nesse tempo poder selecionar quem vai batalhar e quando chega na hora
# ele sai sozinho de onde tá, vai pra batalha e no fim volta") ------------------------------------------------------------
# Nada novo no jogo: a ida é a viagem de sempre (`pet._travel`, e o morador pelo posto da Arena, `arena_post`), a volta é a da
# feira (`pet.market_home`: para a origem, e o rancho se ela deixou de valer) e quem leva é a varredura da Arena
# (`pet.arena_round`, a cada 30 s). A marca fica no estado do bichinho escalado (`MARK`):
#   {"start", "end", "at"}            escalado para a Noite que começa em `start`
#   + {"from", "went"}                foi (o morador guarda também "posted": se já estava no posto antes)
#   + {"why"}                         na hora, não pôde ir (o porquê); tenta de novo até o fim
#   + {"back", "to"}                  voltou (ou a Noite acabou sem ele ir: "to" None)

MARK = "night"


def pick_night(now: float) -> dict | None:
    """A Noite que aceita a escalação agora: a de agora ou a próxima, desde que o selo apareceu no mapa (`TEASE` antes)."""
    n = upcoming(now)
    return n if n["start"] - TEASE <= now < n["end"] else None


def _mark(st: dict, night: dict | None) -> dict | None:
    m = st.get(MARK)
    return m if m and night and int(m["start"]) == int(night["start"]) and not m.get("back") else None


def holding(state: dict, now: float) -> bool:
    """Se ele está preso na Arena pela Noite: escalado, já foi e a Noite dele ainda não acabou. Ninguém tira (a troca, a
    viagem, o descanso, a volta do posto), para ninguém abandonar a Noite quando está perdendo (o dono, 09/12/2026)."""
    m = state.get(MARK)
    if not m or not m.get("went") or m.get("back"):
        return False
    live = at(now)
    return bool(live and int(live["start"]) == int(m["start"]))


def held_text(name: str, state: dict) -> str:
    return (f"{name} está na {LABEL} até as {_clock(state[MARK]['end'], hour_only=True)}: quem foi escalado fica na Arena até o fim, "
            "e no fim volta sozinho.")


def fights(state: dict, night: dict) -> bool:
    """Se ele luta na Noite `night`: só os escalados que já foram (o dono: "só os escalados lutam")."""
    m = _mark(state, night)
    return bool(m and m.get("went"))


def _team(con: sqlite3.Connection, user_id: int) -> list[tuple[sqlite3.Row, str, dict]]:
    """O ativo e os moradores da conta, com o estado guardado (a marca da Noite mora nele)."""
    from . import pet, petranch
    out = []
    a = pet.active(con, user_id)
    if a is not None:
        out.append((a, "ativo", json.loads(a["state"])))
    out += [(r, "morador", json.loads(r["state"])) for r in petranch.residents(con, user_id)]
    return out


def _marked(con: sqlite3.Connection, night: dict) -> list[sqlite3.Row]:
    return con.execute("SELECT * FROM pets WHERE retired_at IS NULL AND json_extract(state, '$.night.start') = ?"
                       " AND json_extract(state, '$.night.back') IS NULL ORDER BY id", (int(night["start"]),)).fetchall()


def _write(con: sqlite3.Connection, row: sqlite3.Row, st: dict) -> None:
    con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), row["id"]))


def escalate(con: sqlite3.Connection, row: sqlite3.Row, state: dict, pet_id: int, now: float) -> str:
    """Escala o ativo (`row`, `state`, que quem chama grava) ou um morador para a Noite anunciada ou em andamento. Um por conta:
    escalar outro tira a escala do de antes, menos de quem já está lutando. Durante a Noite, ele vai na hora."""
    from . import pet
    night = pick_night(now)
    if night is None:
        nxt = upcoming(now)
        raise ValueError(f"A escalação da {LABEL} abre quando o selo aparece no mapa, dois dias antes: a próxima é {_clock(nxt['start'])}.")
    team = _team(con, row["user_id"])
    target = next(((r, role, state if role == "ativo" else st) for r, role, st in team if r["id"] == pet_id), None)
    if target is None:
        raise LookupError("Escale o ativo ou um morador do rancho.")
    r, role, st = target
    for other, orole, ost in team:
        ost = state if orole == "ativo" else ost
        if other["id"] != pet_id and holding(ost, now):
            raise ValueError(f"{other['name']} já luta pela conta nesta Noite e fica na Arena até o fim. Um lutador por conta.")
    if _mark(st, night):
        raise ValueError(f"{r['name']} já está escalado para a {LABEL}.")
    if st.get("trip"):
        raise ValueError(f"{pet.away_text(r['name'], st['trip'])} Escale quem não está numa expedição.")
    if st.get("dead"):
        raise ValueError(f"{r['name']} não pode mais lutar.")
    for other, orole, ost in team:  # o de antes sai da escala
        if other["id"] == pet_id:
            continue
        if orole == "ativo":
            if _mark(state, night):
                state.pop(MARK)
        elif _mark(ost, night):
            ost.pop(MARK)
            _write(con, other, ost)
    st[MARK] = {"start": int(night["start"]), "end": int(night["end"]), "at": now}
    live = night["start"] <= now
    if role == "morador":
        if live:
            go(con, r, st, "morador", now)
        _write(con, r, st)
    elif live:
        go(con, r, st, "ativo", now)
    pet._event(con, row, "fight", f"{r['name']} foi escalado para a {LABEL} de {_clock(night['start'])}.", now)
    if live:
        return f"{r['name']} foi escalado e já está na Arena: fica até as {_clock(night['end'], hour_only=True)} e depois volta sozinho."
    return (f"{r['name']} foi escalado para a {LABEL} de {_clock(night['start'])}: na hora ele sai de onde estiver, luta até as "
            f"{_clock(night['end'], hour_only=True)} e volta sozinho.")


def unescalate(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> str:
    """Tira a escala da conta (antes da Noite, ou de quem ainda não foi). Quem já está lutando fica até o fim."""
    night = pick_night(now)
    for r, role, st in _team(con, row["user_id"]):
        st = state if role == "ativo" else st
        m = _mark(st, night)
        if not m:
            continue
        if m.get("went"):
            raise ValueError(held_text(r["name"], st))
        st.pop(MARK)
        if role == "morador":
            _write(con, r, st)
        return f"{r['name']} saiu da escala da {LABEL}."
    raise ValueError("Ninguém da conta está escalado para a Noite.")


def enter(con: sqlite3.Connection, row: sqlite3.Row, state: dict, resident: bool, now: float) -> None:
    """Entrar na Arena durante a Noite é escalar (o dono): marca quem chega, se a conta não tem ninguém lutando nela. `state` é o
    estado de quem chega (quem chama grava)."""
    live = at(now)
    if live is None or _mark(state, live):
        return
    for r, role, st in _team(con, row["user_id"]):
        if r["id"] == row["id"]:
            continue
        if holding(st, now):
            raise ValueError(f"{r['name']} já luta pela conta nesta Noite. Um lutador por conta: ele fica na Arena até o fim.")
        if _mark(st, live):  # o escalado que não pôde ir sai da escala: quem chegou é o lutador
            st.pop(MARK)
            _write(con, r, st)
    state[MARK] = {"start": int(live["start"]), "end": int(live["end"]), "at": now, "went": now,
                   "from": "rancho" if resident else state["place"]}
    if resident:
        state[MARK]["posted"] = False


def go(con: sqlite3.Connection, row: sqlite3.Row, st: dict, role: str, now: float) -> bool:
    """A ida na hora: ele sai de onde estiver e vai para a Arena, e a Noite vence tudo (o dono): dormindo, é acordado; no
    chefão, no chamado ou no covil, sai da luta (o que já deu continua contando). Quem está numa expedição ou na reserva não
    vai (o porquê fica na marca, e a varredura tenta de novo até o fim). `st` é o estado dele: quem chama grava."""
    from . import pet, petlive, petranch
    m = st[MARK]
    if role == "ativo":
        if st.get("dead"):
            m["why"] = "morreu"
            return False
        if st.get("trip"):
            m["why"] = "está numa expedição"
            return False
        woke = pet.asleep(st, now)
        if woke:
            st["sleep_until"] = now
        was = st["place"]
        origin = (st.get("shopping") or {}).get("from") or "rancho" if was == pet.SHOP else was
        st.pop("shopping", None)
        m.update(went=now, **{"from": origin})
        m.pop("why", None)
        if was != pet.ARENA:
            pet._travel(con, row, st, pet.ARENA, now)
        else:
            pet.arena_join(con, row, st, False, now)
        text = (f"{row['name']} {'acordou e ' if woke else ''}saiu {pet._from(was)} para a {LABEL}" if was != pet.ARENA
                else f"{row['name']} começou a {LABEL} na Arena")
    else:
        if st.get("trip"):
            m["why"] = "está numa expedição: vai se voltar antes do fim"
            return False
        if not any(r["id"] == row["id"] for r in petranch.residents(con, row["user_id"])):
            m["why"] = "foi para a reserva"
            return False
        c = st.get("called") or {}
        if c.get("ranch"):  # no chefão pelo Berrante do rancho: sai da luta (o dano dado fica)
            petlive.leave(con, row, c["place"], now)
            st.pop("called")
            st["called_off"] = c["slot"]
        posted = bool(st.get("arena_post"))
        m.update(went=now, posted=posted, **{"from": "rancho"})
        m.pop("why", None)
        if not posted:
            st["arena_post"] = {"since": now}
        live = pet._stored(row, now) | {"arena_post": st["arena_post"], MARK: m}
        if pet.arena_join(con, row, live, True, now):
            st["arena"] = live["arena"]
        text = f"{row['name']} saiu do rancho para a {LABEL}"
    owner = pet.active(con, row["user_id"])
    if owner is not None:
        pet._event(con, owner, "fight", f"{text}: luta até as {_clock(m['end'], hour_only=True)} e volta sozinho.", now)
    notify.add(con, row["user_id"], "pet", f"{text}. Ele luta até as {_clock(m['end'], hour_only=True)} e volta sozinho.",
               link="#/inicio/bichinho?aba=lugares")
    return True


def back(con: sqlite3.Connection, row: sqlite3.Row, st: dict, role: str, now: float) -> None:
    """A volta no fim (a regra da feira, `pet.market_home`): o ativo volta para a origem, ou para o rancho se ela deixou de
    valer; o morador volta para o ofício, ou fica no posto, se já estava nele antes. `st` é o estado dele: quem chama grava."""
    from . import pet
    m = st[MARK]
    if not m.get("went"):  # a Noite acabou sem ele ir
        m.update(back=now, to=None)
        return
    if role == "ativo":
        dest = pet.ARENA
        if st["place"] == pet.ARENA and m.get("from") != pet.ARENA:
            origin = m.get("from")
            dest = origin if origin in pet.PLACES and origin != pet.SHOP and not pet.locked_for(st, origin) else "rancho"
            pet._travel(con, row, st, dest, now)
        else:
            dest = st["place"]
        text = f"{row['name']} voltou sozinho da {LABEL} para {pet._to(dest)}." if dest != pet.ARENA else \
            f"{row['name']} ficou na Arena depois da {LABEL}, onde já estava."
    else:
        dest = pet.ARENA if m.get("posted") else "rancho"
        if not m.get("posted") and st.pop("arena_post", None):
            pet.arena_leave(con, row, now)
            if st.get("job"):
                st["job"]["at"] = max(st["job"].get("at", 0), now)  # o tempo na Arena não conta no ofício
        text = f"{row['name']} voltou sozinho da {LABEL} para o rancho." if dest == "rancho" else \
            f"{row['name']} voltou para o posto da Arena depois da {LABEL}."
    m.update(back=now, to=dest)
    owner = pet.active(con, row["user_id"]) if role == "morador" else row
    if owner is not None:
        pet._event(con, owner, "will", text, now)
    notify.add(con, row["user_id"], "pet", text, link="#/inicio/bichinho")


def drive(con: sqlite3.Connection, now: float) -> bool:
    """A ida e a volta (na varredura da Arena, a cada 30 s): na Noite, quem foi escalado e ainda não foi vai, e o ativo que já
    estava na Arena sem ninguém escalado na conta vira o escalado (entrar na Arena é escalar); no fim, todos voltam."""
    from . import pet
    moved = False
    live = at(now)
    rows = con.execute("SELECT * FROM pets WHERE retired_at IS NULL AND json_extract(state, '$.night') IS NOT NULL"
                       " AND json_extract(state, '$.night.back') IS NULL ORDER BY id").fetchall()
    for r in rows:
        st = json.loads(r["state"])
        m = st[MARK]
        ours = live is not None and int(live["start"]) == int(m["start"])
        role = "ativo" if r["stash"] is None else "morador"
        if ours and not m.get("went") and now - m.get("tried", 0) >= 60:
            with con:
                if role == "ativo":
                    st = pet._open(r, now)
                    m = st[MARK]
                    m["tried"] = now
                    go(con, r, st, role, now)
                    pet._save(con, r, st, now)
                else:
                    m["tried"] = now
                    owner = pet.active(con, r["user_id"])
                    if owner is not None:  # o ofício até a saída fica pago
                        ost = pet._open(owner, now)
                        from . import petranch
                        petranch.work(con, owner, ost, now)
                        pet._save(con, owner, ost, now)
                        r = con.execute("SELECT * FROM pets WHERE id = ?", (r["id"],)).fetchone()
                        st = json.loads(r["state"])
                        st[MARK]["tried"] = now
                    go(con, r, st, role, now)
                    _write(con, r, st)
            moved = True
        elif not ours and now >= m["end"]:
            with con:
                if role == "ativo":
                    st = pet._open(r, now)
                    back(con, r, st, role, now)
                    pet._save(con, r, st, now)
                else:
                    back(con, r, st, role, now)
                    _write(con, r, st)
            moved = True
    if live is not None:  # o ativo que já estava na Arena quando a Noite começou: entrar (e estar) na Arena é escalar
        for r in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} AND place = ? AND json_extract(state, '$.night.start') IS NOT ?"
                             " ORDER BY id", (pet.ARENA, int(live["start"]))).fetchall():
            if any(_mark(st, live) for _, _, st in _team(con, r["user_id"])):
                continue
            with con:
                st = pet._open(r, now)
                if st["dead"]:
                    continue
                st[MARK] = {"start": int(live["start"]), "end": int(live["end"]), "at": now, "went": now, "from": pet.ARENA}
                pet._save(con, r, st, now)
            moved = True
    return moved


def lineup(con: sqlite3.Connection, user_id: int, now: float) -> dict:
    """Para o cartão da Arena (e o token): se a escalação está aberta, quem a conta escalou e em que pé (`status`) e quem pode
    ser escalado (`candidates`)."""
    from . import pet, petdefense
    night = upcoming(now)
    open_ = night["start"] - TEASE <= now < night["end"]
    team = _team(con, user_id)
    pick, rank = None, None
    for r, role, st in team:  # a escala desta Noite; sem ela, a última que voltou
        m = st.get(MARK)
        if not m:
            continue
        current = int(m["start"]) == int(night["start"])
        if not current and not m.get("back"):
            continue
        key = (current, m.get("back") or m["at"])
        if rank is not None and key <= rank:
            continue
        if m.get("back"):
            status = "voltou" if m.get("to") else "nao_foi"
        elif m.get("went"):
            status = "lutando"
        elif night["start"] <= now:
            status = "nao_foi" if m.get("why") else "a_caminho"
        else:
            status = "escalado"
        if m.get("back"):
            back_to = m.get("to")
        elif role == "morador":
            back_to = pet.ARENA if m.get("posted") else "rancho"
        else:
            back_to = m.get("from") if m.get("went") else st.get("place")
            if back_to == pet.SHOP:
                back_to = (st.get("shopping") or {}).get("from") or "rancho"
        rank = key
        pick = {"pet": r["id"], "name": r["name"], "role": role, "status": status, "why": m.get("why"),
                "night_start": petdefense._iso(m["start"]), "at": petdefense._iso(m["at"]),
                "went_at": petdefense._iso(m["went"]) if m.get("went") else None,
                "back_at": petdefense._iso(m["back"]) if m.get("back") else None,
                "from": m.get("from"), "from_label": pet.PLACES[m["from"]]["label"] if m.get("from") in pet.PLACES else None,
                "back_to": back_to, "back_label": pet.PLACES[back_to]["label"] if back_to in pet.PLACES else None}
    held = next((r["name"] for r, _, st in team if holding(st, now)), None)
    cands = []
    for r, role, st in team:
        why = None
        if st.get("dead"):
            why = "morreu"
        elif st.get("trip"):
            why = pet.away_text(r["name"], st["trip"])
        elif held and not holding(st, now):
            why = f"{held} já luta pela conta nesta Noite"
        cands.append({"pet": r["id"], "name": r["name"], "role": role, "level": pet.level_of(st.get("xp", 0)), "element": r["element"],
                      "can": open_ and why is None and not _mark(st, night), "why_not": why,
                      "picked": bool(_mark(st, night))})
    return {"open": open_, "opens_at": petdefense._iso(night["start"] - TEASE), "locked": held is not None, "pick": pick,
            "candidates": cands}
