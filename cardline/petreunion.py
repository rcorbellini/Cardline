"""A Reunião dos Filhos (02/12/2026, o pedido do dono): três chefões ao mesmo tempo, num lugar só, uma vez por semana.

O dono: "criar algum evento [...] que traga mais que um chefe pra um determinado mapa, e se derrotar todos tem um prêmio
mais da hora, esse evento fica anunciado no mapa"; e depois: "os 3 chefes ao mesmo tempo junto, cada um com sua barra de
vida acima deles [...] o que não pode acontecer é ficar bichinho lá só andando de um lado pra outro". A lore está em
`docs/bichinho-lore/chefoes/reuniao-dos-filhos.md`: a Rainha das Doze, dormindo, chama três filhos de volta a um lugar do
vale, e os três guardam o sono dela.

Não é um sistema novo de chefão: é o chefão de evento (`petdefense`) com três ao mesmo tempo. Cada irmão é uma linha de
`pet_bosses` (o `slot` dele sai de `slot_of`), com a vida em pontos como o de evento, as forças igualadas
(`petdefense.EVENT_STATS`), o golpe que tira vida (`petdefense.boss_strike`), o momento e a fraqueza ao combo dele. Quem
está no lugar bate nas rodadas da defesa (`petdefense.advance` chama `play`), e todo bichinho acordado luta (a regra da
multidão, `petdefense.crowd_k`).

- **Quando:** toda `DAY` (terça), das `HOUR` (19h, horário de Brasília) por `STAY` (5 h), no lugar do evento comum que
  cairia nessa janela (`replaces`). O lugar é o do evento que sai (`host`). O dia e a hora são constantes: o dono mediu o
  movimento das contas (o pico é das 21h às 24h; a terça à noite é a segunda janela mais cheia).
- **O anúncio:** `TEASE` (48 h) antes, o mapa mostra o selo com a contagem e os três; `WARN` (1 h) antes, o aviso no sino
  e no celular (`warn`, na varredura).
- **Os papéis** (`ROLES`, pela lore de cada filho): o **Escudo** deixa os irmãos com o Blindado (o golpe e o poder perdem
  40%, o combo passa); o **Curandeiro** deixa os irmãos com o Curandeiro (fecham um quarto de cada ferida); o **Golpe**
  solta o poder `GOLPE_K` vezes mais forte. Os modificadores são os do covil (`petlair.AFFIXES`), presos a um irmão.
- **Quando um cai:** os vivos ficam furiosos (o Furioso do covil: atacam de longe duas vezes mais depressa); o último que
  sobra fica também ferido (a fase 3: +25% de dano levado).
- **O foco:** cada conta escolhe em quem os bichinhos dela batem (`set_focus`): o Escudo, o Curandeiro, o Golpe ou o
  Automático, em que a personalidade decide (o valente vai no Golpe, o carinhoso no Curandeiro, o teimoso no Escudo). Irmão
  caído, o bichinho vai no próximo vivo.
- **O prêmio** (`settle`, pago com o do evento em `petdefense.collect_boss`): cada irmão que cai paga a quem bateu nele o
  prêmio do chefão de evento (a experiência, o bolo, a cápsula, a pedra e os fragmentos da relíquia dele), com as moedas
  da Reunião no lugar das do evento (não paga duas vezes), mais um item da tabela do chefão (`petgear.make` com a sorte do
  chefão e a garantia do épico) e pó. Quem bateu nos três ganha ainda o ovo raro ou melhor (`EGG_ODDS`, a tabela
  `pet.odds(EGG_POOL)` só do raro para cima, para a reserva) e `CRYSTALS` cristal. Tudo entra no fluxo com a origem
  "reuniao". Os números estão medidos em `scripts/bichinho_reuniao.py`.
"""

from __future__ import annotations

import json
import random
import sqlite3
import zlib
from datetime import datetime, timedelta, timezone

from . import notify, pet, petchest, petdefense, petgear

DAY, HOUR, TZ = 1, 19, -3  # a terça (segunda é 0), às 19h, no horário de Brasília (UTC-3)
STAY = 5 * 3600.0  # quanto os três ficam no lugar
TEASE = 48 * 3600.0  # o selo com a contagem no mapa, antes de começar
WARN = 3600.0  # o aviso no sino e no celular, antes de começar
WEEK = 7 * 86400.0
# as Reuniões fora da terça, cada uma uma vez só (o começo, no horário de Brasília). 03/12/2026, o dono: "exclusivamente
# vamos ter o evento amanhã também às 15h"
EXTRA = ("2026-12-03T15:00:00-03:00",)
HP = 100.0  # a vida de cada irmão, em pontos do evento (o comum tem `petdefense.BOSS_HP`): calibrada em scripts/bichinho_reuniao.py
GOLPE_K = 1.5  # o poder do Golpe, em vezes o do chefão de evento
# o poder de todos e o combo dos chefões (03/12/2026, o dono: "eles tão sem animação? Ou tão sem poder? Podemos fazer eles
# combar também né?"). Todo irmão vivo solta o golpe dele: o de um alvo só em quem bate nele (sem ninguém, no grupo mais perto
# na cena) e a onda no campo inteiro. Dois irmãos vizinhos na cena (o Escudo e o Curandeiro, o Curandeiro e o Golpe) de pé
# soltam juntos, de `COMBO_EVERY` em `COMBO_EVERY` segundos (um par por vez; com a fúria, `COMBO_FURY` vezes isso), o combo dos
# elementos deles em todos, o mesmo combo dos bichinhos (`petpower.combo`), com `COMBO_K` vezes a média do golpe dos dois. O
# contra-jogo: o Curandeiro está nos dois pares, e derrubá-lo acaba com os combos; derrubar uma ponta deixa o outro par mais
# depressa (a fúria)
COMBO_EVERY, COMBO_FIRST, COMBO_FURY, COMBO_K = 24.0, 18.0, .75, .6
PAIRS = ((0, 1), (1, 2))  # os vizinhos na cena: o Escudo, o Curandeiro e o Golpe, da esquerda para a direita
LAG = (.25, .5, .75)  # a hora do golpe de cada irmão na rodada (em vezes o ritmo dele), a mesma em todas as simulações
BASE = 10_000_000  # o `slot` de cada irmão em `pet_bosses`: BASE + hora do começo × 4 + o papel (longe dos trechos e dos chamados)
ORDER = ("escudo", "cura", "golpe")
ROLES = {
    "escudo": {"label": "Escudo", "aura": "blindado", "text": "Enquanto ele está de pé, os irmãos seguram 40% do golpe e do poder (o combo passa)."},
    "cura": {"label": "Curandeiro", "aura": "curandeiro", "text": "Enquanto ele está de pé, os irmãos fecham um quarto de cada ferida."},
    "golpe": {"label": "Golpe", "aura": None, "text": "O poder dele sai " + f"{GOLPE_K:g}".replace(".", ",") + " vezes mais forte."},
}
# o papel de cada filho, pela lore dele: os de casca e de peso seguram, os de raiz, de água e de gosma refazem, e os de
# fogo, de raio e de sombra batem
ROLE_OF = {"pedreira": "escudo", "geleira": "escudo", "dunas": "escudo",
           "bosque": "cura", "praia": "cura", "pantano": "cura", "praca": "cura",
           "vulcao": "golpe", "pico": "golpe", "cidadela": "golpe", "gruta": "golpe", "abismo": "golpe"}
AUTO = {"golpe": "valente", "cura": "carinhoso", "escudo": "teimoso"}  # no Automático, o traço que puxa cada papel
FOCUS = ("auto",) + ORDER
COINS = (1000, 2000)  # as moedas de cada irmão: a base e o quanto a parte do dano soma (no lugar das do evento)
PO = (60, 60)  # o pó de cada irmão: a base e o quanto a parte do dano soma
EGG_POOL = 30  # a tabela do ovo de quem bate nos três: `pet.odds(30)`, só do raro para cima
CRYSTALS = 1
SRC = "reuniao"


def _br(n: int) -> str:
    """O número com o ponto do milhar, como se escreve no Brasil (1.000)."""
    return f"{n:,}".replace(",", ".")


# --- a agenda -------------------------------------------------------------------------------------

def next_start(ts: float) -> float:
    """O começo da primeira Reunião que ainda não acabou em `ts` (a de agora ou a próxima)."""
    shift = TZ * 3600.0
    local = ts + shift
    day = int(local // 86400)
    back = ((day + 3) % 7 - DAY) % 7  # 01/01/1970 foi uma quinta (3)
    start = (day - back) * 86400.0 + HOUR * 3600.0 - shift
    while start + STAY <= ts:
        start += WEEK
    extra = [t for t in (datetime.fromisoformat(x).timestamp() for x in EXTRA) if t + STAY > ts]  # as avulsas que ainda não acabaram
    return min([start, *extra])


def replaces(slot: int) -> bool:
    """Se o evento comum do trecho `slot` cai na janela de uma Reunião (e sai para ela entrar)."""
    w0 = slot * petdefense.BOSS_EVERY + petdefense.BOSS_DELAY
    return next_start(w0) < w0 + petdefense.BOSS_STAY


def host(start: float) -> str:
    """O lugar da Reunião: o do evento comum que ela tira."""
    first = int(start // petdefense.BOSS_EVERY)
    for slot in range(first - 1, first + int(STAY // petdefense.BOSS_EVERY) + 2):
        if replaces(slot):
            return petdefense.event_place(slot)
    return petdefense.event_place(first)


def trio(rslot: int, home: str) -> list[str]:
    """Os três filhos (os lugares deles), na ordem dos papéis: o dono do lugar e um de cada outro papel, de elementos
    diferentes quando dá."""
    rng = random.Random(f"{rslot}:reuniao")
    pick = {ROLE_OF[home]: home}
    used = {petdefense.BOSSES[home].get("element")}
    for role in ORDER:
        if role in pick:
            continue
        options = [p for p, r in ROLE_OF.items() if r == role and p != home]
        fresh = [p for p in options if petdefense.BOSSES[p].get("element") not in used]
        pick[role] = rng.choice(fresh or options)
        used.add(petdefense.BOSSES[pick[role]].get("element"))
    return [pick[r] for r in ORDER]


def spec(start: float) -> dict:
    """A Reunião que começa em `start`: o lugar, os três e os `slot` de cada irmão."""
    rslot = int(start // 3600)
    home = host(start)
    return {"rslot": rslot, "place": home, "start": start, "end": start + STAY, "trio": trio(rslot, home),
            "slots": [slot_of(rslot, k) for k in range(len(ORDER))]}


def slot_of(rslot: int, k: int) -> int:
    return BASE + rslot * 4 + k


def of_slot(slot: int) -> tuple[dict, int] | None:
    """A Reunião e o irmão (o índice do papel) de um `slot` de `pet_bosses`, ou None se ele não é da Reunião."""
    if slot < BASE:
        return None
    rslot, k = divmod(slot - BASE, 4)
    return spec(rslot * 3600.0), k


def at(ts: float) -> dict | None:
    """A Reunião que está acontecendo em `ts`, ou None."""
    start = next_start(ts)
    return spec(start) if start <= ts else None


# --- os irmãos ------------------------------------------------------------------------------------

def brothers(con: sqlite3.Connection, rv: dict, ts: float) -> list[dict]:
    """Os três, com a vida (em pontos) e se ainda estão de pé em `ts`."""
    out = []
    for k, (place, slot) in enumerate(zip(rv["trio"], rv["slots"])):
        r = con.execute("SELECT hp, hp_max, done FROM pet_bosses WHERE slot = ?", (slot,)).fetchone()
        b = petdefense.BOSSES[place]
        out.append({"k": k, "slot": slot, "place": place, "key": b["key"], "label": b["label"], "art": b.get("art", "o"),
                    "element": b.get("element"), "role": ORDER[k], "hp": r["hp"] if r else HP, "hp_max": r["hp_max"] if r else HP,
                    "done": r["done"] if r else None, "alive": not r or r["done"] is None or r["done"] > ts})
    return out


def live(con: sqlite3.Connection, place: str, ts: float) -> dict | None:
    """A Reunião deste lugar agora, se algum irmão ainda está de pé (com eles em `bros`)."""
    rv = at(ts)
    if rv is None or rv["place"] != place:
        return None
    bros = brothers(con, rv, ts)
    return rv | {"bros": bros} if any(b["alive"] for b in bros) else None


def auras(bros: list[dict], k: int) -> list[str]:
    """Os modificadores que os irmãos vivos dão ao irmão `k` (o Escudo dá o Blindado, o Curandeiro dá o Curandeiro)."""
    return [ROLES[b["role"]]["aura"] for b in bros if b["alive"] and b["k"] != k and ROLES[b["role"]]["aura"]]


def stage(bro: dict, bros: list[dict]) -> int:
    """A fase do irmão: a da vida dele, e a 3 (ferido) quando é o último de pé."""
    if sum(b["alive"] for b in bros) == 1:
        return 3
    return petdefense.phase(bro)


def event_of(bro: dict, bros: list[dict]) -> dict:
    """O irmão como o chefão de evento da simulação: o ataque, a fase, a fúria (algum irmão caiu) e o golpe que tira vida."""
    b = petdefense.BOSSES[bro["place"]]
    out = {"skill": b["skill"], "key": b["key"], "phase": stage(bro, bros), "element": b.get("element"), "synced": True, "slot": bro["slot"],
           "fury": any(not x["alive"] for x in bros)} | petdefense.boss_strike(b["key"])
    if bro["role"] == "golpe":
        out["arcane"] *= GOLPE_K
    return out | {"bro": bro["k"], "lag": LAG[bro["k"]], "mo_shift": 10.0 * bro["k"]}


def aims_at(bro: dict, busy: set[int]) -> int | None:
    """O grupo em que o golpe de um alvo só deste irmão cai: o de quem bate nele; sem ninguém, o grupo mais perto na cena."""
    if bro["k"] in busy:
        return bro["k"]
    return min(busy, key=lambda j: (abs(j - bro["k"]), j)) if busy else None


def group_event(bro: dict, bros: list[dict], busy: set[int]) -> dict:
    """O chefão da simulação do grupo que bate em `bro`: ele mesmo, os outros irmãos vivos que atacam esse grupo (`extra`: a
    onda de quem é de área, e o golpe num só de quem mira esse grupo) e o combo dos pares vizinhos vivos (`boss_combo`).
    `busy`: os irmãos que têm alguém batendo."""
    out = event_of(bro, bros)
    out["extra"] = [event_of(b, bros) for b in bros if b["alive"] and b["k"] != bro["k"]
                    and (petdefense.BOSS_SHAPE.get(b["key"]) != "one" or aims_at(b, busy) == bro["k"])]
    out["boss_combo"] = boss_combo(bros)
    return out


def boss_combo(bros: list[dict]) -> dict | None:
    """Os pares vizinhos de pé, com o combo dos elementos deles (o mesmo dos bichinhos) e a força; None sem nenhum par."""
    from . import petpower
    pairs = []
    for a, b in PAIRS:
        x, y = bros[a], bros[b]
        if not (x["alive"] and y["alive"]):
            continue
        c = petpower.combo(x["element"], y["element"])
        arcane = (event_of(x, bros)["arcane"] + event_of(y, bros)["arcane"]) / 2 * COMBO_K
        pairs.append({"bros": (a, b), "key": c["key"], "label": c["label"], "elements": (x["element"], y["element"]), "arcane": arcane})
    if not pairs:
        return None
    fury = any(not b["alive"] for b in bros)
    return {"pairs": pairs, "every": COMBO_EVERY * (COMBO_FURY if fury else 1.0), "first": COMBO_FIRST}


def felt(bro: dict, bros: list[dict], combo: float, by: dict | None, solo: float) -> float:
    """O quanto o irmão sente: a fraqueza ao combo, o redutor do golpe e as auras dos irmãos vivos."""
    return petdefense.boss_felt(petdefense.BOSSES[bro["place"]], stage(bro, bros), {"keys": auras(bros, bro["k"])}, combo, by or None, solo)


# --- o foco ---------------------------------------------------------------------------------------

def focus_of(con: sqlite3.Connection, rslot: int, user_id: int) -> str:
    """O foco da conta nesta Reunião; sem escolha nela, o da última; sem nenhuma, o Automático."""
    r = con.execute("SELECT focus FROM pet_reunion WHERE user_id = ? AND rslot <= ? AND focus IS NOT NULL ORDER BY rslot DESC LIMIT 1",
                    (user_id, rslot)).fetchone()
    return r["focus"] if r and r["focus"] in FOCUS else "auto"


def set_focus(con: sqlite3.Connection, user_id: int, focus: str, now: float) -> dict:
    """Escolhe em quem os bichinhos da conta batem na Reunião de agora (ou na próxima)."""
    if focus not in FOCUS:
        raise ValueError("Escolha o Escudo, o Curandeiro, o Golpe ou o Automático.")
    rslot = int(next_start(now) // 3600)
    with con:
        con.execute("INSERT INTO pet_reunion(rslot, user_id, focus) VALUES (?, ?, ?) ON CONFLICT(rslot, user_id) DO UPDATE SET focus = excluded.focus",
                    (rslot, user_id, focus))
    return {"focus": focus}


def auto_role(seed: int, state: dict, pet_id: int) -> str:
    """O papel que a personalidade escolhe: o traço mais forte entre o valente, o carinhoso e o teimoso; sem nenhum, o
    sorteio fixo pelo bichinho."""
    traits = pet.personality(seed, state)
    best = max(ORDER, key=lambda r: (traits.get(AUTO[r], 0.0), -ORDER.index(r)))
    return best if traits.get(AUTO[best], 0.0) > 0 else ORDER[pet_id % len(ORDER)]


def targets(con: sqlite3.Connection, rv: dict, fighters: list[dict], bros: list[dict]) -> list[int]:
    """O irmão (o índice) de cada bichinho do time: o foco da conta dele e, no Automático, a personalidade. O irmão caído
    passa para o próximo vivo na ordem dos papéis."""
    alive = [b["k"] for b in bros if b["alive"]]
    choices: dict[int, str] = {}
    out = []
    rows = {r["id"]: r for r in con.execute(f"SELECT id, seed, state FROM pets WHERE id IN ({','.join('?' * len(fighters))})",
                                             [f["pet"] for f in fighters])} if fighters else {}
    for f in fighters:
        if f["user"] not in choices:
            choices[f["user"]] = focus_of(con, rv["rslot"], f["user"])
        role = choices[f["user"]]
        if role == "auto":
            r = rows.get(f["pet"])
            role = auto_role(r["seed"], json.loads(r["state"]), f["pet"]) if r else ORDER[f["pet"] % len(ORDER)]
        k = ORDER.index(role)
        out.append(next(j for j in (list(range(k, len(ORDER))) + list(range(k))) if j in alive) if alive else k)
    return out


# --- a rodada -------------------------------------------------------------------------------------

def play(con: sqlite3.Connection, row: sqlite3.Row, state: dict, d: dict, rv: dict, ts: float, T: float, cache: dict) -> bool:
    """Uma rodada da conta na Reunião: o bichinho dela bate no irmão do foco, junto com quem bate no mesmo (o combo só sai
    entre quem mira o mesmo), e a parte dele tira a vida do irmão, como no chefão de evento. Devolve se algo mudou."""
    place = rv["place"]
    if "team" not in cache:
        cache["team"] = petdefense.team(con, row, state, ts, "evento")
    fighters = cache["team"]
    if not fighters or not fighters[0]["awake"]:
        return False  # a participação dos vizinhos conta nas rodadas das contas deles
    bros = brothers(con, rv, ts)
    if not any(b["alive"] for b in bros):
        return False
    aim = targets(con, rv, fighters, bros)
    bro = bros[aim[0]]
    group = [f for f, k in zip(fighters, aim) if k == bro["k"]]
    ev = group_event(bro, bros, set(aim))
    st = d["state"]
    sig = (f"reuniao2:{bro['slot']}:{ev['phase']}:{ev['fury']}:{','.join(str(b['alive']) for b in bros)}:{sorted(set(aim))}:"
           + ",".join(f"{x['bro']}:{x['phase']}" for x in ev["extra"]) + ":" + petdefense.signature(group))
    if st.get("reunion", {}).get("sig") != sig:
        res = petdefense.simulate(place, petdefense.EVENT_LEVEL, group, event=ev, siege=True)
        petdefense._combos(con, row, state, group, res, place, ts)
        st["reunion"] = {"sig": sig, "own": res["own"]}
        st["log"] = ([{"level": d["level"], "siege": True, "reunion": True, "at": petdefense._iso(ts), "combos": res["own"]["combos"],
                       "solo": int(res["solo_dmg"])}] + st.get("log", []))[:petdefense.LOG]
    own = st["reunion"]["own"]
    points = petdefense.event_points(felt(bro, bros, own["combo"], own["by"], own["solo"])) * petdefense.crowd_k(petdefense.crowd(con, place, ts))
    hit(con, row, rv, bro, points * T / petdefense.LEVEL_TIME, own["combos"], ts)
    return True


def hit(con: sqlite3.Connection, row: sqlite3.Row, rv: dict, bro: dict, points: float, combos: int, ts: float) -> None:
    """Grava a parte da conta no irmão e tira a vida dele; quem cai avisa quem bateu."""
    if points <= 0:
        return
    con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, sync_v, peak) VALUES (?, ?, ?, ?, ?, ?, 1, ?)"
                " ON CONFLICT(slot) DO UPDATE SET peak = MAX(COALESCE(peak, 0), excluded.peak)",
                (bro["slot"], rv["place"], HP, HP, petdefense._iso(rv["start"]), petdefense._iso(rv["end"]), points))
    done = con.execute("SELECT done FROM pet_bosses WHERE slot = ?", (bro["slot"],)).fetchone()["done"]
    if done is not None and ts >= done:
        return
    con.execute("INSERT INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos) VALUES (?, ?, ?, ?, ?)"
                " ON CONFLICT(slot, user_id) DO UPDATE SET dmg = dmg + excluded.dmg, combos = combos + excluded.combos, pet_id = excluded.pet_id",
                (bro["slot"], row["user_id"], row["id"], points, combos))
    if done is None:
        con.execute("UPDATE pet_bosses SET hp = MAX(0, hp - ?) WHERE slot = ?", (points, bro["slot"]))
        if con.execute("UPDATE pet_bosses SET done = ? WHERE slot = ? AND hp <= 0 AND done IS NULL", (ts, bro["slot"])).rowcount:
            spec_ = petdefense.BOSSES[bro["place"]]
            for h in con.execute("SELECT user_id FROM pet_boss_hits WHERE slot = ?", (bro["slot"],)).fetchall():
                notify.add(con, h["user_id"], "pet", f"Na Reunião dos Filhos, {petdefense.boss_the(spec_)} caiu {petdefense.IN[rv['place']]}! "
                           f"O prêmio de quem bateu chega em uns {int(petdefense.BOSS_SETTLE // 60)} minutos.", link="#/inicio/bichinho?aba=lugares")


# --- o prêmio -------------------------------------------------------------------------------------

def egg_odds() -> dict[str, float]:
    """A raridade do ovo de quem bate nos três: a tabela do gacha (`pet.odds(EGG_POOL)`), só do raro para cima."""
    odds = {r: p for r, p in pet.odds(EGG_POOL).items() if r in ("raro", "epico", "lendario")}
    total = sum(odds.values())
    return {r: p / total for r, p in odds.items()}


def settle(con: sqlite3.Connection, row: sqlite3.Row, state: dict, hit_: sqlite3.Row, now: float) -> bool:
    """O prêmio de um irmão em que a conta bateu (quando o dano de todos já entrou) e, no último dos três, o de quem bateu
    em todos. O que foi embora sem cair só deixa a linha no diário. Devolve se pagou ou anotou algo."""
    rv, k = of_slot(hit_["slot"])
    bro = petdefense.BOSSES[rv["trio"][k]]
    where = petdefense.IN[rv["place"]]
    if hit_["done"] is not None:
        if now < hit_["done"] + petdefense.BOSS_SETTLE:
            return False
        total = con.execute("SELECT SUM(dmg) FROM pet_boss_hits WHERE slot = ?", (hit_["slot"],)).fetchone()[0] or 1.0
        share = hit_["dmg"] / total
        got = _pay(con, row, state, rv, k, share, hit_, now)
        pet._event(con, row, "boss", f"Na Reunião dos Filhos, {petdefense.boss_the(bro)} caiu {where}! {row['name']} ajudou "
                   f"({int(share * 100 + .5)}% do dano) e ganhou {pet._names(got)}.", now)
    elif now >= datetime.fromisoformat(hit_["ends_at"]).timestamp():
        left = int(hit_["hp"] / hit_["hp_max"] * 100 + .5)
        pet._event(con, row, "boss", f"A Reunião dos Filhos acabou {where}: {petdefense.boss_the(bro)} voltou para a mãe com {left}% da vida.", now)
    else:
        return False
    con.execute("UPDATE pet_boss_hits SET paid = 1 WHERE slot = ? AND user_id = ?", (hit_["slot"], row["user_id"]))
    _bonus(con, row, state, rv, now)
    return True


def _pay(con: sqlite3.Connection, row: sqlite3.Row, state: dict, rv: dict, k: int, share: float, hit_: sqlite3.Row, now: float) -> list[str]:
    """O prêmio de um irmão: o do chefão de evento (com as moedas da Reunião no lugar das dele), o item e o pó."""
    place, key = rv["trio"][k], petdefense.BOSSES[rv["trio"][k]]["key"]
    coins, po = COINS[0] + int(COINS[1] * share), PO[0] + int(PO[1] * share)
    xp, frags = 60, 3 + int(12 * share + .5)
    state["coins"] += coins
    petgear.flow(con, row["user_id"], "moedas", coins, SRC)
    petgear.give(con, row["user_id"], "po", po, SRC)
    state["xp"] += xp
    state["items"]["bolo"] = state["items"].get("bolo", 0) + 1
    state["capsules"] = state.get("capsules", 0) + 1
    petgear.give(con, row["user_id"], "pedra", 1)
    petgear.give(con, row["user_id"], f"frag:{key}", frags)
    got = [f"{_br(coins)} moedas", f"{po} de pó de forja", f"+{xp} de experiência", "um bolo de festa", "uma cápsula da máquina do rancho",
           "uma pedra de proteção", f"{frags} fragmentos da relíquia dele"]
    rng = random.Random(zlib.crc32(f"reuniao:{row['user_id']}:{hit_['slot']}".encode()))
    best = con.execute("SELECT MAX(best) FROM pet_defense WHERE user_id = ?", (row["user_id"],)).fetchone()[0] or 1
    home = petdefense.BOSSES[place].get("element")
    item = petgear.make(rng, max(1, best), 1, home if rng.random() < .5 else None, petgear.cap(pet.level_of(state["xp"]), now), petgear.favored(home))
    petgear.pity(con, row["user_id"], item)  # a garantia do épico, a mesma dos chefões da defesa
    gear = []
    item_id = petgear.add(con, row["user_id"], item, f"{SRC}:{place}:{rv['rslot']}", now, state)
    if item_id:
        gear.append(item_id)
        got.append(f"{petgear.name(item)} ({petgear.RARITIES[item['rarity']]['label'].lower()})")
    pos, of = petchest.rank(con, hit_["slot"], row["user_id"])
    petchest.boss(con, row["user_id"], rv["place"], "chefao", now, {
        "boss": key, "label": petdefense.BOSSES[place]["label"], "reunion": True, "share": round(share, 3), "place_rank": pos, "of": of,
        "combos": hit_["combos"], "coins": coins, "xp": xp, "items": {"bolo": 1}, "capsules": 1, "gear": gear,
        "mats": {"po": po, "pedra": 1, f"frag:{key}": frags}})
    return got


def _bonus(con: sqlite3.Connection, row: sqlite3.Row, state: dict, rv: dict, now: float) -> None:
    """O prêmio de quem bateu nos três, uma vez por Reunião: o ovo raro ou melhor (de um dos três, para a reserva) e o cristal."""
    hits = con.execute(f"SELECT h.paid, b.done FROM pet_boss_hits h JOIN pet_bosses b ON b.slot = h.slot WHERE h.user_id = ?"
                       f" AND h.slot IN ({','.join('?' * len(rv['slots']))})", (row["user_id"], *rv["slots"])).fetchall()
    if len(hits) < len(rv["slots"]) or not all(h["paid"] and h["done"] is not None for h in hits):
        return
    con.execute("INSERT INTO pet_reunion(rslot, user_id) VALUES (?, ?) ON CONFLICT(rslot, user_id) DO NOTHING", (rv["rslot"], row["user_id"]))
    if not con.execute("UPDATE pet_reunion SET paid = 1 WHERE rslot = ? AND user_id = ? AND paid = 0", (rv["rslot"], row["user_id"])).rowcount:
        return
    rng = random.Random(zlib.crc32(f"reuniao-ovo:{row['user_id']}:{rv['rslot']}".encode()))
    odds = egg_odds()
    rarity = rng.choices(list(odds), weights=list(odds.values()))[0]
    mother = petdefense.BOSSES[rng.choice(rv["trio"])]
    seed = zlib.crc32(f"reuniao-ovo:{row['user_id']}:{rv['rslot']}:{rarity}".encode())
    egg = pet.derive(con, row["user_id"], None, None, pet.suggest(seed), now, wild=seed, tx=False, rarity=rarity, element=mother.get("element"),
                     origin_label="da Reunião dos Filhos")
    petgear.give(con, row["user_id"], "cristal", CRYSTALS, SRC)
    label = pet.MON_RARITIES[egg["rarity"]]["label"].lower()
    petchest.boss(con, row["user_id"], rv["place"], "chefao", now, {"boss": "reuniao", "label": "Reunião dos Filhos", "reunion": True,
                                                                     "egg": egg["name"], "mats": {"cristal": CRYSTALS}})
    notify.add(con, row["user_id"], "pet", f"Os três filhos caíram e a Rainha mandou um presente: um ovo {label} ({egg['name']}, na reserva) e "
               f"{CRYSTALS} cristal de memória.", link="#/inicio/bichinho")
    pet._event(con, row, "boss", f"{row['name']} bateu nos três filhos da Reunião, e a Rainha mandou um ovo {label} ({egg['name']}, na reserva) "
               f"e {CRYSTALS} cristal de memória.", now)


# --- o aviso e a página ---------------------------------------------------------------------------

def warn(con: sqlite3.Connection, now: float) -> int:
    """O aviso de uma hora antes, uma vez por conta com bichinho vivo (na varredura). Devolve quantos saíram."""
    start = next_start(now)
    if not start - WARN <= now < start:
        return 0
    rv = spec(start)
    names = ", ".join(petdefense.BOSSES[p]["label"] for p in rv["trio"])
    sent = 0
    with con:
        for r in con.execute(f"SELECT DISTINCT user_id FROM pets WHERE {pet.LIVE}").fetchall():
            con.execute("INSERT INTO pet_reunion(rslot, user_id) VALUES (?, ?) ON CONFLICT(rslot, user_id) DO NOTHING", (rv["rslot"], r["user_id"]))
            if con.execute("UPDATE pet_reunion SET warned = 1 WHERE rslot = ? AND user_id = ? AND warned = 0", (rv["rslot"], r["user_id"])).rowcount:
                notify.add(con, r["user_id"], "pet", f"A Reunião dos Filhos começa em uma hora {petdefense.IN[rv['place']]}: {names}. "
                           "Escolha o foco e leve o seu bichinho.", link="#/inicio/bichinho?aba=lugares")
                sent += 1
    return sent


def _clock(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone(timedelta(hours=TZ))).strftime("%d/%m, %Hh")


def view(con: sqlite3.Connection, user_id: int | None, now: float) -> dict | None:
    """A Reunião para a página: no anúncio (`TEASE` antes), o lugar, os três e quando começa; durante, as vidas, o foco
    da conta, a parte dela em cada irmão e quantos bichinhos estão lutando. Fora disso, None."""
    start = next_start(now)
    if now < start - TEASE:
        return None
    rv = spec(start)
    on = start <= now
    bros = brothers(con, rv, now)
    out = {"place": rv["place"], "place_label": pet.PLACES[rv["place"]]["label"], "in": petdefense.IN[rv["place"]],
           "starts_at": petdefense._iso(start), "ends_at": petdefense._iso(rv["end"]), "when": _clock(start), "now": on,
           "focus": focus_of(con, rv["rslot"], user_id) if user_id else "auto",
           "focus_options": [{"key": "auto", "label": "Automático", "text": "A personalidade escolhe: o valente vai no Golpe, o carinhoso no Curandeiro, o teimoso no Escudo."}]
           + [{"key": r, "label": ROLES[r]["label"], "text": ROLES[r]["text"]} for r in ORDER],
           "fighters": petdefense.crowd(con, rv["place"], now) if on else 0,
           "prize": {"each": f"cada irmão: o prêmio do chefão de evento, um item da tabela do chefão, {PO[0]} a {sum(PO)} de pó e {_br(COINS[0])} a {_br(sum(COINS))} moedas",
                     "all": f"nos três: um ovo raro ou melhor e {CRYSTALS} cristal de memória"},
           "bros": []}
    for b in bros:
        mine = con.execute("SELECT dmg FROM pet_boss_hits WHERE slot = ? AND user_id = ?", (b["slot"], user_id)).fetchone() if user_id else None
        out["bros"].append({"key": b["key"], "place": b["place"], "label": b["label"], "art": b["art"], "role": b["role"],
                            "role_label": ROLES[b["role"]]["label"], "role_text": ROLES[b["role"]]["text"],
                            "element": pet.ELEMENTS[b["element"]]["label"] if b["element"] else None,
                            "el": b["element"],  # a chave do elemento: o desenho do golpe e do combo dele
                            "moment": (petdefense.MOMENTS.get(b["key"]) or {}).get("label"),  # o nome do momento dele, na faixa da cena
                            "hp": round(b["hp"], 1), "hp_max": b["hp_max"], "down": not b["alive"],
                            "furious": on and b["alive"] and any(not x["alive"] for x in bros),
                            "mine": round(mine["dmg"], 2) if mine else 0.0})
    out["done"] = on and all(b["down"] for b in out["bros"])
    return out


def replay(con: sqlite3.Connection, user_id: int, rv: dict, fighters: list[dict], ts: float) -> tuple[dict, list[dict]]:
    """A rodada de agora para a página: uma simulação por irmão (cada grupo bate no dele) juntada numa só, com os postos de
    todos, para que ninguém fique parado. Os golpes, os momentos e os combos dos três vêm todos, com o irmão de origem
    (`boss_log[6]`, `moments_bro`, `boss_combos`); o mesmo golpe que pega vários grupos (a onda, o combo) vira uma entrada
    só, com todos os que levaram. Devolve a reprise e o time na ordem dela."""
    bros = rv["bros"]
    aim = targets(con, rv, fighters, bros)
    order = sorted(range(len(fighters)), key=lambda i: (aim[i] != aim[0], aim[i], i))  # o grupo de quem olha primeiro
    team = [dict(fighters[i], bro=aim[i]) for i in order]
    merged: dict = {}
    base = 0
    for k in sorted(set(aim), key=lambda k: (k != aim[0], k)):
        group = [f for f in team if f["bro"] == k]
        bro = bros[k]
        res = petdefense.simulate(rv["place"], petdefense.EVENT_LEVEL, group, record=True, event=group_event(bro, bros, set(aim)), siege=True)
        offset = (k + 1) * 100_000
        remap = lambda mid: mid + offset if isinstance(mid, int) and mid >= 0 else mid  # noqa: E731
        lead = not merged
        if lead:
            merged = {key: value for key, value in res.items() if key not in ("shots", "powers_log", "combos_log", "bites", "post_fx", "post_out",
                                                                               "post_hp", "post_downs", "tracks", "impacts", "boss_log", "moments",
                                                                               "moments_x", "boss_combos")}
            merged.update(shots=[], powers_log=[], combos_log=[], bites=[], post_fx=[], post_out=[], post_hp=[], post_downs=[], tracks=[], impacts=[],
                          moments=res["moments"], boss_log=[], moments_bro=[], boss_combos=[])
            logs: dict = {}
            seen_mo: set = set()
        merged["shots"] += [[s[0], s[1] + base, remap(s[2]), *s[3:]] for s in res["shots"]]
        merged["powers_log"] += [[p[0], p[1] + base, *p[2:]] for p in res["powers_log"]]
        merged["combos_log"] += [[c[0], [j + base for j in c[1]], *c[2:]] for c in res["combos_log"]]
        merged["bites"] += [[b[0], remap(b[1]), b[2] + base, *b[3:]] for b in res["bites"]]
        merged["post_fx"] += [[f[0], f[1], f[2], f[3] + base] for f in res["post_fx"]]
        merged["post_out"] += [[o[0], o[1] + base, o[2]] for o in res.get("post_out", [])]
        merged["post_hp"] += res.get("post_hp") or [0] * len(group)
        merged["post_downs"] += res.get("post_downs") or []
        for m in res["tracks"]:
            merged["tracks"].append(dict(m, id=remap(m["id"]), bro=k))  # o irmão de cada grupo (o do foco vem primeiro)
        if lead:
            merged["impacts"] = res.get("impacts", [])
        for b in res["boss_log"]:  # o golpe de cada irmão, uma vez só, com todos os que levaram
            if b[2] != 0:
                continue
            src = b[6] if len(b) > 6 else k
            tag = (b[0], b[1], str(src))
            hit = [j + base for j in b[3]]
            if tag in logs:
                logs[tag][3] = sorted(set(logs[tag][3]) | set(hit))
            else:
                logs[tag] = [b[0], b[1], 0, hit, b[4], (b[5] + base) if len(b) > 5 and isinstance(b[5], int) else None, src, *b[7:]]
        for m in res["moments"]:
            if (m[0], k) not in seen_mo:
                seen_mo.add((m[0], k))
                merged["moments_bro"].append([*m, k])
        for m in res["moments_x"]:
            if (m[0], m[2]) not in seen_mo:
                seen_mo.add((m[0], m[2]))
                merged["moments_bro"].append([m[0], m[1], "fora", m[1], m[2]])
        for c in res["boss_combos"]:
            old = next((x for x in merged["boss_combos"] if x[0] == c[0]), None)
            if old:
                old[4] = sorted(set(old[4]) | {j + base for j in c[4]})
            else:
                merged["boss_combos"].append([c[0], c[1], c[2], c[3], sorted(j + base for j in c[4])])
        base += len(group)
    merged["boss_log"] = list(logs.values()) if merged else []
    for key in ("shots", "powers_log", "combos_log", "bites", "post_fx", "post_out", "boss_log", "moments_bro", "boss_combos"):
        merged[key].sort(key=lambda e: e[0])
    return merged, team
