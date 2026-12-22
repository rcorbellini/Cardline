"""A Reunião dos Filhos (02/12/2026, o pedido do dono): três chefões ao mesmo tempo, num lugar só, uma vez por semana.

O dono: "criar algum evento [...] que traga mais que um chefe pra um determinado mapa, e se derrotar todos tem um prêmio
mais da hora, esse evento fica anunciado no mapa"; e depois: "os 3 chefes ao mesmo tempo junto, cada um com sua barra de
vida acima deles [...] o que não pode acontecer é ficar bichinho lá só andando de um lado pra outro". A lore está em
`docs/bichinho-lore/chefoes/reuniao-dos-filhos.md`: a Rainha das Doze, dormindo, chama três filhos de volta a um lugar do
vale, e os três guardam o sono dela.

Não é um sistema novo de chefão: é o chefão de evento (`petdefense`) com três ao mesmo tempo. Cada irmão é uma linha de
`pet_bosses` (o `slot` dele sai de `slot_of`), com a vida em pontos como o de evento, as forças igualadas
(`petdefense.EVENT_STATS`), o golpe de sempre e o da lore (`KITS`, `SKILLS`), o momento e a fraqueza ao combo dele. A luta é
a de todos (`petlive`, 05/12/2026): uma rodada só por vez, a mesma para quem está no lugar, e todo bichinho acordado
luta (a regra da multidão, `petdefense.crowd_k`).

- **Quando:** toda `DAY` (terça), das `HOUR` (16h desde 11/12/2026; era 19h, horário de Brasília) por `STAY` (5 h), no lugar do evento comum que
  cairia nessa janela (`replaces`). O lugar é o do evento que sai (`host`), ou o escolhido para aquela Reunião
  (`HOSTS`). O dia e a hora são constantes: o dono mediu o movimento das contas (o pico é das 21h às 24h; a terça à noite
  é a segunda janela mais cheia).
- **O anúncio:** `TEASE` (48 h) antes, o mapa mostra o selo com a contagem e os três; `WARN` (1 h) antes, o aviso no sino
  e no celular (`warn`, na varredura).
- **Os papéis** (`ROLES`, pela lore de cada filho): o **Escudo** deixa os irmãos com o Blindado (o golpe e o poder perdem
  40%, o combo passa); o **Curandeiro** deixa os irmãos com o Curandeiro (fecham um quarto de cada ferida); o **Golpe**
  solta o poder `GOLPE_K` vezes mais forte. Os modificadores são os do covil (`petlair.AFFIXES`), presos a um irmão.
- **Quando um cai:** os vivos ficam furiosos (o Furioso do covil: atacam de longe duas vezes mais depressa); o último que
  sobra fica também ferido (a fase 3: +25% de dano levado). Na luta solta, a fúria de todos (`FURY_DMG`, `FURY_RATE`,
  `FURY_STEP`) e, por cima, a de cada papel, por irmão caído: o Curandeiro cura mais (`FURY_HEAL`), o Escudo sente menos e
  blinda mais (`FURY_TANK`) e o Golpe bate mais forte e solta o poder mais vezes (`FURY_HIT`, `FURY_POWER`).
- **O foco:** cada conta escolhe em quem os bichinhos dela batem (`set_focus`): o Escudo, o Curandeiro, o Golpe ou o
  Automático, em que a personalidade decide (o valente vai no Golpe, o carinhoso no Curandeiro, o teimoso no Escudo). Irmão
  caído, o bichinho vai no próximo vivo.
- **O prêmio** (`settle`, pago com o do evento em `petdefense.collect_boss`; o formato de 03/12/2026, o dono): tudo num baú
  só, o da Reunião (`petchest.reunion`, o `kind` "reuniao", com desenho próprio), quando ela acaba (`BOSS_SETTLE`, hoje zero, depois da
  última queda, ou do fim). Dentro, cada irmão que caiu paga a quem bateu nele o prêmio do chefão de evento (a experiência,
  o bolo, a cápsula, a pedra e os fragmentos da relíquia dele), com as moedas da Reunião no lugar das do evento (não paga
  duas vezes), mais um item da tabela do chefão (`petgear.make` com a sorte do chefão e a garantia do épico) e pó. O ovo
  raro ou melhor (`EGG_ODDS`, a tabela `pet.odds(EGG_POOL)` só do raro para cima, para a reserva) e `CRYSTALS` cristal saem
  pela presença: cada queda em que a conta estava lutando (`seen`, os trechos das rodadas dela) vale `EGG_STEP` de chance,
  e as três, 100%. Um lendário por Reunião (`LEGEND`) é garantido: sai para uma conta que estava presente, sorteada com o
  peso das quedas que ela viu, e entra no baú mesmo cheio. Tudo entra no fluxo com a origem "reuniao". Os números estão
  medidos em `scripts/bichinho_reuniao.py`, e a luta refeita em `scripts/bichinho_reuniao_luta.py`.
- **A parte de cada um** (21/12/2026, o dono: "podemos fazer por participação, precisa colocar em algo pro suporte também"):
  a participação em cada irmão (`petlive.participation`, a mesma do chefão de evento, do covil e da Rainha): o dano nele, o
  que segurou dele (o golpe que veio no bichinho enquanto ele era o alvo do irmão, `held`, do tamanho que veio) e o que ajudou
  (o crédito do suporte). A régua é `scripts/bichinho_reuniao_parte.py`.
- **A Rainha das Doze, a fase 2** (11/12/2026, o dono; a seção "a Rainha das Doze (a fase 2)" abaixo): só com a oferenda
  das doze relíquias (12/12/2026, o dono: "ela vem só com oferenda, se não perde o especial dela"; `offer`), os três caem dentro
  da janela e ela desce no mesmo lugar `PREP` depois, com as cabeças nos filhos da noite na ordem da queda; o prêmio dela é
  à parte e só sai se ela cair, e o ovo da Reunião esquenta até lá.
- **O relato** (`chronicle`, 05/12/2026): com o baú, o diário de cada um que lutou ganha a Reunião inteira: as quedas com
  a hora, quem mais participou, quem mais caiu (a conta das rodadas, `petchronicle.count_falls`), quem mais fez combos,
  quem levou o lendário e a parte da conta.
"""

from __future__ import annotations

import collections
import functools
import json
import math
import random
import sqlite3
import zlib
from datetime import datetime, timedelta, timezone

from . import auth, feed, notify, pet, petarena, petbrain, petchest, petchronicle, petdefense, petgear, petlean, petmind, petpower, petsessions, petskills, petsupport

DAY, HOUR, TZ = 1, 16, -3  # a terça (segunda é 0), às 16h, no horário de Brasília (UTC-3)
# a Reunião em duas fases (11/12/2026, o dono): ela começa às 16h (era 19h), com a mesma batalha e a mesma janela de 5 h, e
# a Rainha das Doze desce depois dos três. As terças de antes de `SINCE` foram às 19h, sem a Rainha (o que aconteceu fica)
HOUR_BEFORE = 19
SINCE = "2026-12-11T00:00:00-03:00"
STAY = 5 * 3600.0  # quanto os três ficam no lugar
PREP = 15 * 60.0  # a preparação: a Rainha desce no mesmo lugar tanto depois da queda do último filho (o aviso no sino e no celular)
QUEEN_BASE = 20_000_000  # o `slot` da Rainha de cada Reunião: QUEEN_BASE + a hora do começo (longe dos irmãos e do quarto do chamado)
QUEEN_EGG_FROM = "epico"  # "a Rainha choca o ovo da noite": o ovo da Reunião troca para a mesma tabela só do épico para cima
TEASE = 48 * 3600.0  # o selo com a contagem no mapa, antes de começar
WARN = 3600.0  # o aviso no sino e no celular, antes de começar
WEEK = 7 * 86400.0
# as Reuniões fora da terça, cada uma uma vez só (o começo, no horário de Brasília; pode cair no meio da hora). 03/12/2026, o
# dono: "exclusivamente vamos ter o evento amanhã também às 15h"; 04/12/2026: "puxar essa sessão especial de teste pra hoje as
# 21:30"
EXTRA = ("2026-12-03T15:00:00-03:00", "2026-12-04T21:30:00-03:00")
# o lugar escolhido para uma Reunião (o começo, no horário de Brasília), no lugar do sorteio do evento comum. 03/12/2026, o
# dono: "vamos garantir que o próximo evento seja na praça pra ver como vai ficar no novo mapa"
HOSTS = {"2026-12-04T21:30:00-03:00": "praca", "2026-12-08T19:00:00-03:00": "praca"}
HP = 100.0  # a vida de cada irmão, em pontos do evento (o comum tem `petdefense.BOSS_HP`): calibrada em scripts/bichinho_reuniao.py
GOLPE_K = 1.5  # o poder do Golpe, em vezes o do chefão de evento
# os irmãos vizinhos na cena (o Escudo e o Curandeiro, o Curandeiro e o Golpe): o combo dos irmãos na luta solta (`PAIR_*`).
# O combo do cerco de antes (`COMBO_*`, até 14/12/2026) saiu com ele
PAIRS = ((0, 1), (1, 2))  # os vizinhos na cena: o Escudo, o Curandeiro e o Golpe, da esquerda para a direita
BASE = 10_000_000  # o `slot` de cada irmão em `pet_bosses`: BASE + hora do começo × 4 + o papel (longe dos trechos e dos chamados)
ORDER = ("escudo", "cura", "golpe")
ROLES = {
    "escudo": {"label": "Escudo", "aura": "blindado", "text": "Enquanto ele está de pé, os irmãos seguram 40% do golpe e do poder (o combo passa). Furioso, aguenta mais e blinda mais."},
    "cura": {"label": "Curandeiro", "aura": "curandeiro", "text": "Enquanto ele está de pé, os irmãos fecham um quarto de cada ferida. Furioso, cura mais, e mais ainda a cada irmão que cai."},
    "golpe": {"label": "Golpe", "aura": None, "text": "O poder dele sai " + f"{GOLPE_K:g}".replace(".", ",") + " vezes mais forte. Furioso, bate mais forte e solta o poder mais vezes."},
}
# o papel de cada filho, pela lore dele: os de casca e de peso seguram, os de raiz, de água e de gosma refazem, e os de
# fogo, de raio e de sombra batem
ROLE_OF = {"pedreira": "escudo", "geleira": "escudo", "dunas": "escudo",
           "bosque": "cura", "praia": "cura", "pantano": "cura", "praca": "cura",
           "vulcao": "golpe", "pico": "golpe", "cidadela": "golpe", "gruta": "golpe", "abismo": "golpe"}
AUTO = {"golpe": "valente", "cura": "carinhoso", "escudo": "teimoso"}  # no Automático, o traço que puxa cada papel
FOCUS = ("auto",) + ORDER
COINS = (1000, 2000)  # as moedas de cada irmão: a base e o quanto a parte do dano soma (no lugar das do evento)
PO = (60, 60)  # o pó de cada irmão: a base e o quanto a parte do dano soma (o piso; o pó pelo grau, `PO_K`, costuma passar dele)
# o pó e a comida pelo grau (09/12/2026, o dono: "pó caiu pouco", "podia trazer mais comidas raras"; a medida em
# docs/bichinho-premios-chefoes.md): o número fixo valia 3% de um dia de pó de quem joga muito. Cada irmão que cai paga o pó
# de um chamado do covil no grau do recorde da conta (`petlair.po`, `petlair.tier_at`) vezes `PO_K` + a parte, e deixa a
# comida rara do elemento dele, a de um chamado no mesmo grau (`petlair.rare_food`): a Reunião alimenta o covil
PO_K = .5
EGG_POOL = 30  # a tabela do ovo da Reunião: `pet.odds(30)`, só do raro para cima
EGG_STEP = 1 / 3  # a chance do ovo por queda em que a conta estava lutando (03/12/2026, o dono: "33,333% [...] nos 3 vai ser 100%")
CRYSTALS = 1  # o cristal vem junto com o ovo
# o remédio da Reunião (09/12/2026, o dono: "remédio nem caiu"; a trava da energia auditada em
# docs/bichinho-premios-chefoes.md): um comum por Reunião para quem esteve em alguma queda, 1/14 do que o boticário vende
MEDS = {"remedio": 1}
SEEN_GAP = 2  # rodadas: um buraco maior que isso entre duas rodadas da conta abre outro trecho (ela saiu e voltou)
SEEN_MAX = 40  # os trechos guardados por conta (uma Reunião normal tem um ou dois)
SRC = "reuniao"


def _br(n: int) -> str:
    """O número com o ponto do milhar, como se escreve no Brasil (1.000)."""
    return f"{n:,}".replace(",", ".")


# --- a agenda -------------------------------------------------------------------------------------

_SINCE = datetime.fromisoformat(SINCE).timestamp()


def _weekly(day: int) -> float:
    """O começo da Reunião da terça `day` (dias desde 01/01/1970, no horário de Brasília): às `HOUR`, ou às `HOUR_BEFORE` antes de `SINCE`."""
    midnight = day * 86400.0 - TZ * 3600.0
    return midnight + (HOUR if midnight >= _SINCE else HOUR_BEFORE) * 3600.0


def _queen_stay() -> float:
    from . import petlair  # o petlair importa este módulo
    return petlair.QUEEN_STAY


def auto_queen(start: float) -> bool:
    """Se a Reunião é uma sessão do painel com a Rainha marcada (ela desce sozinha, sem oferenda). Sem a marca, a sessão do
    painel é como a terça: a Rainha só vem pela oferenda das doze relíquias (15/12/2026, o dono)."""
    s = petsessions.reunion_from(start)
    return s is not None and bool(s["queen"])


def tail(start: float) -> float:
    """O que a fase 2 pode somar depois do fim da janela: a preparação e as três horas da Rainha (zero antes de `SINCE`)."""
    return PREP + _queen_stay() if start >= _SINCE else 0.0  # a sessão do painel também: sem a marca, a Rainha vem só pela oferenda


def next_start(ts: float, full: bool = False) -> float:
    """O começo da primeira Reunião que ainda não acabou em `ts` (a de agora ou a próxima). Com `full`, a Reunião vai até o
    fim mais tarde da Rainha (`tail`): a agenda é uma função do tempo, então a janela guarda a fase 2 mesmo quando ela não vem."""
    def ends(start: float, end: float) -> float:
        return end + (tail(start) if full else 0.0)
    local = ts + TZ * 3600.0
    day = int(local // 86400)
    day -= ((day + 3) % 7 - DAY) % 7  # 01/01/1970 foi uma quinta (3)
    start = _weekly(day)
    while ends(start, start + STAY) <= ts:
        day += 7
        start = _weekly(day)
    extra = [t for t in (datetime.fromisoformat(x).timestamp() for x in EXTRA) if ends(t, t + STAY) > ts]  # as avulsas que ainda não acabaram
    extra += [s["start"] for s in petsessions.reunions() if ends(s["start"], s["end"]) > ts]  # e as do painel do administrador
    return min([start, *extra])


def replaces(slot: int) -> bool:
    """Se o evento comum do trecho `slot` cai na janela de uma Reunião, das 16h até o fim mais tarde da Rainha (e sai para
    ela entrar)."""
    w0 = slot * petdefense.BOSS_EVERY + petdefense.BOSS_DELAY
    return next_start(w0, full=True) < w0 + petdefense.BOSS_STAY


def host(start: float) -> str:
    """O lugar da Reunião: o da sessão do painel, o escolhido para ela (`HOSTS`) ou o do evento comum que ela tira."""
    if (s := petsessions.reunion_from(start)) is not None:
        return s["place"]
    for when, place in HOSTS.items():
        if abs(datetime.fromisoformat(when).timestamp() - start) < 1:
            return place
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
    s = petsessions.reunion_from(start)  # a do painel: a duração e a potência dela
    return {"rslot": rslot, "place": home, "start": start, "end": s["end"] if s else start + STAY, "trio": trio(rslot, home),
            "slots": [slot_of(rslot, k) for k in range(len(ORDER))], "power": s["power"] if s else 1.0}


def over(con: sqlite3.Connection, rv: dict) -> bool:
    """Se os três irmãos já caíram: a Reunião acabou, mesmo antes do fim da janela, e não fecha mais o lugar."""
    done = [con.execute("SELECT done FROM pet_bosses WHERE slot = ?", (s,)).fetchone() for s in rv["slots"]]
    return all(r is not None and r["done"] is not None for r in done)


def slot_of(rslot: int, k: int) -> int:
    return BASE + rslot * 4 + k


def begin(rslot: int) -> float:
    """O começo da Reunião da hora `rslot`: a avulsa que começa nela (pode ser no meio da hora, como 21h30) ou a hora cheia."""
    for when in EXTRA:
        t = datetime.fromisoformat(when).timestamp()
        if int(t // 3600) == rslot:
            return t
    for s in petsessions.reunions():
        if int(s["start"] // 3600) == rslot:
            return s["start"]
    return rslot * 3600.0


def of_slot(slot: int) -> tuple[dict, int] | None:
    """A Reunião e o irmão (o índice do papel) de um `slot` de `pet_bosses`, ou None se ele não é da Reunião. A Rainha da
    Reunião (a fase 2) vem com o índice `len(ORDER)`."""
    if slot < BASE:
        return None
    if slot >= QUEEN_BASE:
        return spec(begin(slot - QUEEN_BASE)), len(ORDER)
    rslot, k = divmod(slot - BASE, 4)
    return spec(begin(rslot)), k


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
                    "done": r["done"] if r else None, "alive": not r or r["done"] is None or r["done"] > ts,
                    "power": rv.get("power", 1.0)})
    return out


def live(con: sqlite3.Connection, place: str, ts: float) -> dict | None:
    """A Reunião deste lugar agora, se algum irmão ainda está de pé (com eles em `bros`)."""
    rv = at(ts)
    if rv is None or rv["place"] != place:
        return None
    bros = brothers(con, rv, ts)
    return rv | {"bros": bros} if any(b["alive"] for b in bros) else None


# --- o foco ---------------------------------------------------------------------------------------

def focus_of(con: sqlite3.Connection, rslot: int, user_id: int) -> str:
    """O foco da conta nesta Reunião; sem escolha nela, o da última; sem nenhuma, o Automático."""
    r = con.execute("SELECT focus FROM pet_reunion WHERE user_id = ? AND rslot <= ? AND focus IS NOT NULL ORDER BY rslot DESC LIMIT 1",
                    (user_id, rslot)).fetchone()
    return r["focus"] if r and r["focus"] in FOCUS else "auto"


def set_focus(con: sqlite3.Connection, user_id: int, focus: str, now: float) -> dict:
    """Escolhe em quem os bichinhos da conta batem na Reunião de agora (ou na próxima). Na de agora, vale do segundo seguinte
    em diante (`petlive.focus`): o que já passou na rodada fica como foi."""
    if focus not in FOCUS:
        raise ValueError("Escolha o Escudo, o Curandeiro, o Golpe ou o Automático.")
    rslot = int(next_start(now) // 3600)
    from . import petlive
    with con:
        con.execute("INSERT INTO pet_reunion(rslot, user_id, focus) VALUES (?, ?, ?) ON CONFLICT(rslot, user_id) DO UPDATE SET focus = excluded.focus",
                    (rslot, user_id, focus))
        petlive.focus(con, user_id, focus, now)  # na luta de agora, os bichinhos dela mudam de irmão no segundo seguinte
    return {"focus": focus}


# --- a escalação (21/12/2026, o dono: "pode fazer alguém perder o evento por ter esquecido de colocar no lugar, vamos fazer
# semelhante aos outros essa parte, ele já tem na preparação a oferenda e o alvo, falta escalar o ativo pra ser direcionado
# pra lá na hora") ----------------------------------------------------------------------------------------------------
# Do selo no mapa (`TEASE` antes) ao fim, a conta escala o ativo. Quando a Reunião começa, o jogo o leva sozinho para o lugar
# dela, pela ida de sempre das escalações (`pet.go_alone`, a mesma da Noite da Arena e da Grande Ruptura): dormindo, ele
# acorda; numa expedição, vai quando voltar; morto, não vai. O lugar da fronteira que ainda não abriu para ele abre como na
# ida à mão (a visita: ele volta para onde estava quando os três caírem ou forem embora, ou depois da Rainha). Ele é levado
# uma vez só: se o dono o tira de lá depois, vale a escolha do dono. A marca fica no estado do ativo (como a escala da Noite):
# {"rslot", "at"}, e, quando o jogo cuida da ida, {"placed"}, {"why"} (o que impede a ida agora: o jogo tenta de novo) e
# {"last"} (a ida feita: {"place", "at"}).
LINEUP_KEY = "reuniao_escala"


def _lineup_rv(con: sqlite3.Connection, now: float) -> dict | None:
    """A Reunião que aceita a escalação agora: a anunciada (o selo no mapa) ou a de agora, até a queda do último filho; com
    a Rainha a descer ou no campo, até ela cair ou ir embora. Fora disso, None."""
    start = next_start(now)
    cur = next_start(now, full=True)
    if cur < start and (q := queen_row(con, spec(cur))) is not None and q["done"] is None and q["t1"] > now:
        start = cur
    if now < start - TEASE:
        return None
    rv = spec(start)
    if now < start or (now < rv["end"] and not over(con, rv)):
        return rv
    q = queen_row(con, rv)
    return rv if q is not None and q["done"] is None and now < q["t1"] else None


def _lineup_due(stored: dict, mark: dict, now: float) -> bool:
    """Se o jogo tem algo a fazer pelo escalado agora, lido do estado guardado (sem andar o tempo do bichinho)."""
    if mark.get("placed"):
        return False
    trip = stored.get("trip")
    if trip and trip.get("end", math.inf) > now:
        return mark.get("why") is None  # uma vez, para a escalação dizer por que ele ainda não foi
    return True


def drive(con: sqlite3.Connection, now: float, user_id: int | None = None) -> int:
    """Leva os escalados para a Reunião de agora (na varredura, na agenda do servidor e quando o dono abre o bichinho).
    Devolve quantos bichinhos foram levados."""
    rv = _lineup_rv(con, now)
    if rv is None or now < rv["start"]:
        return 0
    sql = f"SELECT * FROM pets WHERE {pet.LIVE} AND json_extract(state, '$.{LINEUP_KEY}.rslot') = ?"
    args: list = [rv["rslot"]]
    if user_id is not None:
        sql, args = sql + " AND user_id = ?", [*args, user_id]
    moved = 0
    for row in con.execute(sql, args).fetchall():
        stored = json.loads(row["state"])
        if not _lineup_due(stored, stored[LINEUP_KEY], now):
            continue
        with con:
            if not con.in_transaction:
                con.execute("BEGIN IMMEDIATE")  # a leitura e a gravação na mesma vez: ninguém mexe nele no meio
            row = con.execute(f"SELECT * FROM pets WHERE id = ? AND {pet.LIVE}", (row["id"],)).fetchone()
            if row is None:
                continue
            st = pet._open(row, now)
            mark = st.get(LINEUP_KEY)
            if not mark or mark.get("rslot") != rv["rslot"] or not _lineup_due(st, mark, now):
                continue
            con.execute("SAVEPOINT lineup")
            try:
                moved += _lineup_go(con, row, st, mark, rv, now)
            except (ValueError, LookupError) as e:  # a viagem recusou: fica o porquê, e o jogo tenta de novo depois
                con.execute("ROLLBACK TO lineup")
                st = pet._open(row, now)
                st[LINEUP_KEY] = st[LINEUP_KEY] | {"why": str(e)}
                pet._save(con, row, st, now)
            con.execute("RELEASE lineup")
    return moved


def _lineup_go(con: sqlite3.Connection, row: sqlite3.Row, st: dict, mark: dict, rv: dict, now: float) -> int:
    """A ida do escalado. Grava o estado dele (com a marca) e devolve 1 se o jogo o levou ou o acordou."""
    from . import petnoite

    name, place = row["name"], rv["place"]

    def done(**kw) -> int:
        st[LINEUP_KEY] = mark | kw
        pet._save(con, row, st, now)
        return 0

    if st.get("stay", {}).get("at", 0) > max(rv["start"], mark["at"]):  # o dono já mudou o lugar depois do começo: vale a dele
        return done(placed=now, why=None)
    if petnoite.holding(st, now):
        return done(why=petnoite.held_text(name, st))
    locked = pet.locked_for(st, place)
    if locked and live(con, place, now) is None:  # a fronteira só abre enquanto um dos três está de pé
        return done(placed=now, why=f"{pet.PLACES[place]['label']} ainda não abriu para o nível de {name}, e a fronteira "
                                    "só abre para a Reunião enquanto um dos três está de pé.")
    went = pet.go_alone(con, row, st, place, now)  # a ida sozinha de sempre, a mesma da Noite da Arena e da Ruptura
    if went["blocked"] == "dead":
        return done(placed=now, why=f"{name} não pode mais lutar.")
    if went["blocked"] == "trip":
        return done(why=f"{pet.away_text(name, st['trip'])} Ele vai para {pet._to(place)} quando voltar.")
    if went["moved"] and locked:  # a visita à fronteira, como na ida à mão (`pet.act`, "ir")
        st["visit"] = {"place": place, "slot": rv["slots"][0], "slots": rv["slots"], "until": rv["end"], "from": went["origin"]}
    st[LINEUP_KEY] = mark | {"placed": now, "why": None, "last": {"place": place, "at": now}}
    pet._save(con, row, st, now)
    if not went["moved"] and not went["woke"]:  # ele já estava lá, acordado: nada a contar
        return 0
    late = rv["start"] < now - 60
    text = (f"{name} acordou para a Reunião dos Filhos {petdefense.IN[place]}: você o escalou." if not went["moved"] else
            f"{name} {'acordou e ' if went['woke'] else ''}foi sozinho para {pet._to(place)}, para a Reunião dos Filhos: "
            + ("você o escalou." if not late else "você o escalou, e ele foi assim que pôde."))
    if went["moved"] and locked:
        text += f" A fronteira abre para ele até a Reunião acabar, e aí ele volta para {pet._to(went['origin'])}."
    pet._event(con, row, "fight", text, now)
    notify.add(con, row["user_id"], "pet", text, link="#/inicio/bichinho?aba=lugares")
    return 1


def lineup(con: sqlite3.Connection, user_id: int, on: bool, now: float) -> str:
    """Escala o ativo para a Reunião anunciada ou a de agora (`on`), ou tira a escalação. Durante a Reunião, ele vai na hora."""
    rv = _lineup_rv(con, now)
    if rv is None:
        raise ValueError("A escalação da Reunião dos Filhos abre quando o selo aparece no mapa, dois dias antes, e fecha "
                         "quando ela acaba.")
    row, st = pet._mine(con, user_id, now)
    name, mark = row["name"], st.get(LINEUP_KEY)
    mine = mark if mark and mark.get("rslot") == rv["rslot"] else None
    with con:
        if not on:
            if mine is None:
                raise ValueError("Você não escalou o seu bichinho nesta Reunião.")
            st.pop(LINEUP_KEY)
            pet._save(con, row, st, now)
            return f"{name} saiu da escalação da Reunião dos Filhos: ele fica onde você deixar."
        if mine is not None:
            raise ValueError(f"{name} já está escalado nesta Reunião.")
        st[LINEUP_KEY] = {"rslot": rv["rslot"], "at": now}
        pet._save(con, row, st, now)
    if now < rv["start"]:
        return (f"{name} está escalado: quando a Reunião dos Filhos começar, às {_hhmm(rv['start'])}, ele vai sozinho para "
                f"{pet._to(rv['place'])}. Dormindo, ele acorda; numa expedição, vai quando voltar.")
    drive(con, now, user_id)
    mark = (json.loads(pet.active(con, user_id)["state"]).get(LINEUP_KEY) or {})
    if mark.get("why"):
        return f"{name} está escalado. {mark['why']}"
    return f"{name} está escalado e já está {petdefense.IN[rv['place']]}, na Reunião dos Filhos."


def lineup_view(con: sqlite3.Connection, rv: dict, user_id: int, now: float) -> dict:
    """A escalação da conta para a página: se ainda dá para escalar (`open`), se o ativo está escalado (`on`), quando o jogo
    cuidou da ida (`placed_at`), o que a impede agora (`why`) e a ida feita (`last`)."""
    row = pet.active(con, user_id)
    mark = json.loads(row["state"]).get(LINEUP_KEY) if row else None
    if mark and mark.get("rslot") != rv["rslot"]:
        mark = None
    cur = _lineup_rv(con, now)
    last = (mark or {}).get("last")
    return {"open": row is not None and cur is not None and cur["rslot"] == rv["rslot"], "on": mark is not None,
            "pet": row["name"] if row else None,
            "placed_at": petdefense._iso(mark["placed"]) if mark and mark.get("placed") else None,
            "why": (mark or {}).get("why"),
            "last": {"place": last["place"], "label": pet.PLACES[last["place"]]["label"], "at": petdefense._iso(last["at"])} if last else None}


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
            st = json.loads(r["state"]) if r else {}
            if r and alive and petlean.boss(st)["wounded"]:  # o Oportunista larga o papel e vai no irmão mais ferido
                out.append(min(alive, key=lambda j: (bros[j]["hp"] / max(1.0, bros[j]["hp_max"]), j)))
                continue
            role = auto_role(r["seed"], st, f["pet"]) if r else ORDER[f["pet"] % len(ORDER)]
        k = ORDER.index(role)
        out.append(next(j for j in (list(range(k, len(ORDER))) + list(range(k))) if j in alive) if alive else k)
    return out


# --- a luta solta (03/12/2026, a escolha do dono) -------------------------------------------------
# O dono: "solta os chefes estilo arena também e solta os bichos estilo arena, onde tem dois times, os dos chefes e seus
# summons (quando tem) e o time dos bichinhos"; "se eles ficam em lugar de combo dos chefes e tem um chefe que é porradeiro
# precisa doer, se vier mais chefes de porrada precisa doer mais ainda. Se vier chefe que cura precisa ser visível ele
# curando ele mesmo ou os outros, se vier chefe tank ele precisa aguentar porrada e até puxar agro pra ele as vezes e quem
# tiver no automático fica lá no agro". E: "vamos nivelar". A régua é scripts/bichinho_reuniao_livre.py, com este motor.
#
# Cada rodada (`petdefense.LEVEL_TIME`) é um trecho da luta no campo em pé da Praça (`FIELD`): os irmãos de pé em cima, com
# a vida de agora, e os bichinhos da sala (todos os acordados no lugar, de todas as contas: `petlive`, a luta ao vivo)
# com as forças da arena niveladas (`brawler`). Os bichinhos sempre atacam, e a personalidade só decide a distância. Cada
# irmão tem o kit do papel (`KITS`) e o golpe dele, pela lore (`SKILLS`, do `skill` de `petdefense.BOSSES`). O golpe dos
# irmãos se mede pela vida do bichinho do meio da sala, então o forte aguenta mais e o fraco cai mais.

FIELD = (70.0, 110.0)  # a largura e a altura do campo: em pé, como a Praça
DT = .2
BOSS_VEL = 60.0  # a velocidade do chefão no acerto: a destreza de quem bate contra ela (`petarena.hit_chance`, a regra da arena)
ECHO_K = 1.5  # o Eco do arcano: o poder se repete pela metade (`petarena`)
# a defesa de cada chefão na luta solta (07/12/2026, o dono: "tem chefes que são anti golpe, tem chefes que são tank e tem
# chefes glass canon, a defesa precisa ser coerente"): os dois números de um lutador da arena, a mesma regra dos bichinhos.
# A defesa (`petarena.through`) segura mais o golpe pequeno que o grande, e o poder a sente menos; a guarda (a Casca da arena)
# segura essa fração do golpe e só `petarena.POWER_GUARD` dela do poder e do combo. Sem defesa, o golpe faz de 1,4 a 1,5 vez a
# média das três builds em todo chefão (a escala da arena: o maior dano num alvo só), e a defesa sozinha aumenta isso (ela segura
# mais o golpe pequeno); é a guarda que deixa o poder passar na frente. A classe sai da lore, do papel (`ROLE_OF`) e do momento:
# - o tanque (os três Escudos, de casca na lore): defesa alta e guarda; o golpe pequeno não passa, e o golpe e o arcano ficam
#   perto. O Golem tem a casca maior da lore ("segura mais da metade do golpe");
# - o anti-golpe (o golpe não acha, afunda ou se perde): guarda alta e nenhuma defesa; o arcano faz de 25% a 34% mais que o
#   golpe. O Kraken é o anti-golpe do dono (02/12/2026), mais que os outros;
# - o glass cannon (os Golpes cujo momento pede o tanque ou o golpe): nada; o golpe faz de 28% a 52% mais que o arcano;
# - o equilibrado (os Curandeiros de lama e de raiz): um pouco de defesa e guarda alta; o golpe e o arcano perto.
# Na média dos doze, as builds sozinhas (tanque, golpe e arcano, em vezes a média das três) ficam em 0,60 / 1,23 / 1,17 (no cerco,
# 0,62 / 1,21 / 1,17). A medida: docs/bichinho-chefoes-luta.md, "A defesa de cada chefão" (scripts/bichinho_evento_solto.py
# --motor --builds --chefoes)
DEFENSE = {
    "mamute": (400.0, .85),  # o tanque
    # o Golem (10/12/2026, era 600 e 0,9): mais defesa e um pouco menos de guarda, porque o combo atravessa a casca
    # (`BOSS_TUNE["golem"]["seam"]`)
    "golem": (1300.0, .89),
    # o Escorpião: a carapaça (09/12/2026, era 400 e 0,85): muita defesa e pouca guarda. A defesa segura o golpe miúdo e o
    # grande racha (`petarena.through`); a guarda segurava os dois por igual e o deixava anti-golpe. 15/12/2026 (era 1.200 e
    # 0,75): com o poder no lugar do golpe (o pacote 1 do motor único), o tanque bate menos golpes miúdos e a carapaça passava a
    # segurar o tanque igual ao golpe e a ser anti-golpe (`ga:defesa` 19, o alvo é até 18); mais casca e menos guarda a devolvem
    "escorpiao": (1400.0, .72),
    # o Kraken: a guarda do anti-golpe é para quem está na tinta; fora dela, a do terceiro número (08/12/2026: o número
    # acompanha o poder, e a tinta, não a guarda fixa, é o que o faz anti-golpe)
    # a Gosmatriz: a guarda inteira enquanto a ninhada a protege; sem cria, a de fora (08/12/2026). Sem guarda nenhuma fora da
    # janela, a Reunião perdia o jeito: na sala grande as crias caem depressa, e o golpe passava à frente
    "kraken": (0.0, .95, .75), "reigosma": (0.0, .9, .85), "sombra": (0.0, .86),  # o anti-golpe
    "dragao": (0.0, 0.0), "avetrovao": (0.0, 0.0), "grifo": (0.0, 0.0), "devoradorrei": (0.0, 0.0),  # o glass cannon
    # o Sapo-rei: o corpo pesado do rei do brejo (08/12/2026, era 150 e 0,85): a dureza que a lama cegando dava (sem ela, o
    # trio tirava 1,24 vez o de hoje), sem copiar a tinta do Kraken
    "saporei": (270.0, .87), "ent": (150.0, .85),  # o equilibrado
}
DEFENSE_KINDS = {  # o nome de cada jeito de defesa, para a página e o manual, e o que ele quer dizer para quem bate
    "tanque": "segura o golpe pequeno (o golpe grande e o poder passam mais)",
    "anti-golpe": "quase não sente o golpe (o poder e o combo passam)",
    "equilibrado": "segura bastante do golpe e um pouco do poder",
    "frágil": "sente tudo (o golpe é a resposta)",
}


def defense_kind(key: str) -> str:
    """O jeito de defesa do chefão `key` na luta solta, pelos números dele (`DEFENSE`): a defesa alta é o tanque, a guarda
    alta sem defesa é o anti-golpe, nada é o frágil (o glass cannon) e o resto é o equilibrado."""
    armor, guard = DEFENSE.get(key, (0.0, 0.0))[:2]
    if armor >= 400:
        return "tanque"
    if guard >= .85 and not armor:  # a Sombra tem 0,86 (09/12/2026): o escuro faz o resto
        return "anti-golpe"
    return "frágil" if not armor and not guard else "equilibrado"
# o covil pelo grau (o pacote 3 do motor único, 14/12/2026; a luta solta desde 07/12): o bichinho entra de verdade, pelo perfil
# "covil" do lutador (a regra dos chefões com o item inteiro, a escala do muro), e quem cresce com o grau é o chefão, como o
# Mythic+ (`lair_ref`): a carapaça, o golpe e a vida dele vezes a escala do grau, `LAIR_SCALE` vezes a vida do monstrinho do
# nível do grau (`petdefense.hp_at`, a mesma conta da vida do grau, `petlair.tier_hp`). O jeito do chefão (o tanque, o
# anti-golpe, o frágil) fica o mesmo em todo grau: a carapaça cresce com o golpe de quem chega na beira. Até 14/12 o bichinho
# entrava nivelado, e a força dele medida pelo lutador da defesa (`force`) multiplicava o dano depois da defesa do chefão e a
# vida contra a do meio da sala (`_forced`): uma conta do bichinho fora do lutador, e a defesa e a guarda contavam duas vezes.
# - `LAIR_SCALE`: o bichinho da beira, de verdade, em vezes o nivelado (o dano dele: o golpe que a carapaça do grau segura
#   como a do evento segura o do nivelado), por vida de monstrinho do nível do grau;
# - `LAIR_MID`: a vida que o golpe do grau mede (o `mid` da luta, como o do bichinho do meio da sala), na escala do grau;
# - `LAIR_DPS`: o dano por segundo, na escala do grau, que derruba a vida do grau em `petlair.ROUNDS` rodadas
#   (`petlive.free_points`).
# A medida: `scripts/bichinho_covil_grau.py` (a beira de cada bichinho em cada chefão, antes e depois, com o motor do jogo).
# As réguas de antes: `LAIR_DMG` 2e-4 e `LAIR_HP` 3,6 (a força de quem derruba o grau no cerco), `LAIR_DPS` 29,2 (o nivelado)
LAIR_SCALE, LAIR_MID, LAIR_DPS = 6.16e-3, 100.0, 40.0
# o momento destes é o golpe da lore deles na luta solta (a ninhada, o escuro, a língua): vem uma vez só. O Sapo-rei entrou em
# 08/12/2026: com a língua como golpe da lore, o momento A língua engolia o que mais bate enquanto o tanque já estava na boca
LORE_MOMENT = ("reigosma", "sombra", "saporei")
MOMENT_LAG = 8.0  # na Reunião, o momento de cada irmão começa tantos segundos depois do anterior (não caem os três juntos)
# o fim do momento pela resposta (`petdefense.MOMENTS[...]["end"]`, 12/12/2026): a chave do fim e o que se conta dentro do
# momento. Os combos (o grupo), os acertos de quem vence o elemento dele (o elemento), os ataques do momento que quem provoca
# puxou (o tanque), a chance do Golpe firme de cada golpe de perto (o golpe) e os poderes de um bichinho só nele (o arcano: os
# poderes de todos juntos abriam com qualquer sala grande, e quem solta um poder a cada golpe é a build de arcano)
END_COUNT = {"combo": "combos", "pass": "passes", "taunt": "taunts", "firm": "firm", "power": "powers"}
EVENT_HP = 1e18  # o chefão de evento na luta solta não cai na rodada: a vida dele é a do banco, contada no fechamento (`petlive`);
# no covil, vezes a escala do grau (o golpe de verdade passa de 1e18)
EAT_SECS = 2.5  # no chefão de evento, quem some come quem cai perto e se cura tantos segundos do dano que a sala tira dele (a régua das crias)
FIRM_K = .5  # o Golpe firme: o golpe da lore do irmão sai pela metade (o mesmo do cerco)
KEY_EVERY = 3  # de quantos em quantos passos o caminho de cada um entra na reprise (fora os pulos, que entram na hora)
BOSS_R = 6.0  # o tamanho de um irmão: o alcance conta até a borda dele
BROOD_R = 2.0  # e o de uma cria
SEP = 8.0  # a distância mínima entre dois bichinhos
DOWN = 10.0  # quem cai volta tanto depois, pela entrada, com a vida cheia (o `petdefense.QUEEN_DOWN` de antes)
PET_COMBO = (1.2, 1.5)  # dois poderes de bichinhos diferentes no mesmo irmão em tanto tempo fazem o combo (em `petpower.COMBO_CHANCE` das vezes), tanto mais forte
TAUNT_EVERY, TAUNT_FOR, TAUNT_R = 12.0, 8.0, 35.0  # o Escudo chama quem está no Automático: de quanto em quanto, por quanto, até onde
GUARD_R, GUARD_K = 18.0, .7  # o Escudo blinda os irmãos até tanto dele: eles sentem tanto do dano
HEAL_EVERY, HEAL_K, HEAL_R, HEAL_SELF = 5.0, .25, 45.0, .5  # o Curandeiro fecha um quarto das feridas dos irmãos perto dele, à
# vista, no mais ferido; nele mesmo, a metade disso (a lore: ele cura os irmãos)
PAIR_EVERY, PAIR_FIRST, TELL, PAIR_R, PAIR_K = 24.0, 12.0, 2.0, 12.0, .30  # o combo dos irmãos vizinhos: o ritmo, o primeiro,
# o aviso, o raio e o dano (da vida do bichinho do meio)
PUNCH_K = .35  # cada irmão de porrada de pé deixa o combo dos irmãos tanto mais forte
FURY_DMG, FURY_RATE, FURY_STEP = 1.35, .8, 1.6  # por irmão caído: o dano dos vivos, o tempo entre os golpes e os passos
# a fúria de cada papel, por cima da de todos (04/12/2026, o dono: "não mexe no que já faz hoje, [...] só vamos dar um extra
# no enrage, fazer a cura curar mais e se cair mais um vai curar ainda mais, o tank também e o que bate [...] o que importa
# nele é o dps"). Tudo por irmão caído, multiplicando: com dois caídos, o quadrado.
FURY_HEAL = 1.5  # a cura do Curandeiro rende tanto mais
FURY_TANK = (.8, .9)  # o Escudo sente tanto do dano nele, e a blindagem dele nos irmãos deixa passar tanto do que deixava
FURY_HIT, FURY_POWER = 1.2, .85  # o Golpe: todo golpe dele tanto mais forte, e o poder (o da lore e a arrancada) a cada tanto do tempo
ESCAPE = .55  # a chance de sair do combo no aviso, para o mais rápido (o lento e o valente, menos)
SLOW, PUSH = .4, 6.0  # a lentidão e o empurrão da onda
DASH = (8.0, .38)  # a arrancada do Golpe: de quanto em quanto e quanto da vida do meio, em quem mais ameaça
THREAT_FADE = .98  # a ameaça (o dano nos irmãos) de cada bichinho se apaga tanto por passo: vale o de uns 10 s para trás
QUICK = {"grifo": .75}  # o Grifo dá arrancadas mais vezes (a lore dele)
BROOD = {"max": 6, "hp": 2.5, "hit": .03, "every": 1.6, "reach": 5.0, "speed": 6.0, "guard": .5}  # as crias da Gosmatriz: a vida
# (em segundos do dano da sala inteira: na sala de 03/12, cada uma vive uns 4 s, e a sala pequena não passa a luta nelas) e o
# golpe (da vida do meio); enquanto houver uma, a mãe sente a metade
SPLASH_R = 10.0  # o alcance do estouro, além da borda quando o alvo é um irmão
EAT_R, EAT_K = 20.0, .005  # quem some come quem cai perto: até onde e quanto da vida volta (meio ponto de 100)
# 09/12/2026: × 0,857 (era 7.820.000). Com o momento de cada irmão na Reunião (o dono: "o chefe que dá poder no covil não pode
# simplesmente não ter esses poderes em outro contexto") e o Devorador com o escuro e a boca, a terça de 08/12 refeita levava 14%
# mais rodadas: a vida volta a durar a mesma noite (a trava do dono, "a tensão de não passar"). A medida: as rodadas guardadas de
# 08/12 (`pet_live`), refeitas pelo motor (`scripts/bichinho_chefoes_habilidades.py`, a terça; a `noite`, 98,9% como no motor de
# antes). Os últimos 2% vieram com o roubo de vida da mordida do Devorador. 11/12/2026: × 1,104 (era 6.700.000). A garra no ritmo
# do centro (o dono: docs/bichinho-garra-relogio.md) solta mais poderes de quem treinou pouca velocidade, e na luta dos chefões o
# poder soma ao golpe: a terça refeita, com o `gain` de cada um, durava 77,8% da noite. Com a conta côncava vendo a garra (`tame`),
# 89,8%; com esta vida, 98,9% (sem a garra, 98,3%), e a sala de todos de hoje leva as mesmas 3,8 h. A parte do #72 (o arcano do
# topo, que a garra quase não acelera) fica onde estava: 28,0% → 28,6% na terça refeita
# 15/12/2026: × 1,055 (era 7.400.000). O pacote 1 do motor único (o bichinho contra o chefão segue a regra da arena: o crítico
# pelas faixas e o que atravessa, o segundo elemento, o acerto, a sorte e o poder no lugar do golpe) encurtava a terça refeita de
# 90,5% para 85,8% da noite, quase toda pelo #163 (a Lança atravessa a guarda do Mamute e da Gosmatriz); com esta vida, volta
HP_UNIT = 7_810_000.0  # a vida de um irmão de vida 1 (`KITS`), em dano da luta solta pela conta côncava (`tame`): a que faz a
# sala de todos os ativos de 08/12/2026, de verdade e no Automático, derrubar o Mamute, o Sapo-rei e o Dragão no mesmo tempo da
# Reunião nivelada de antes (4,1 h; `scripts/bichinho_chefoes_arena.py --so reuniao --calibrar`). Antes era 3.330.000 no dano
# nivelado (a sala de 03/12 derrubava o trio da Praça em 2 h), e sem a conta mais forte a Reunião não caía
# 21/12/2026: × 1,086 com a garra da v2 dos talentos (`petskills.garra_model`: o poder sai pela garra, sem esperar o golpe). A
# v2 ligada encurtava a terça de 08/12 refeita de 92,0% para 84,7% da noite, e toda a diferença é da garra (sem ela, 92,0%; sem
# as fusões, as habilidades, as faixas ou as pedras, 84,7%: a rodada guardada tem a ficha de 08/12). A trava do dono ("a tensão
# de não passar [...] deve se manter"): com esta vida, 91,5%. Só com a garra da v2, para a chave desligada voltar ao jogo de
# antes (`scripts/bichinho_v2_igual.py`); a medida em `docs/bichinho-talentos-v2-arcano-chefoes.md`
HP_GARRA_V2 = 1.086

# o kit de cada papel: a vida (em vezes `HP_UNIT`), o alcance, os passos, o golpe de sempre (de quanto em quanto, quanto da
# vida do meio, o raio: 0 é um alvo só), o jeito de andar e se é de porrada. O quanto cada um sente saiu daqui em 07/12/2026
# (o Escudo sentia 60% e o Golpe 130%): a dureza é uma regra só, a defesa da arena de cada chefão (`DEFENSE`)
KITS = {
    "escudo": {"hp": 1.8, "reach": 10.0, "speed": 3.5, "atk": (2.4, .04, 14.0), "move": "front", "punch": False},
    "cura": {"hp": 1.0, "reach": 24.0, "speed": 3.5, "atk": (2.6, .05, 22.0), "move": "back", "punch": False},
    "golpe": {"hp": .6, "reach": 8.0, "speed": 9.0, "atk": (1.2, .13, 0.0), "move": "hunt", "punch": True},
}
# o golpe de cada filho, pela lore (`petdefense.BOSSES[...]["skill"]`): de quanto em quanto, quanto da vida do meio, o raio (0:
# o bichinho mais perto) e o efeito, por quanto tempo
SKILLS = {
    "pisao": {"every": 10.0, "k": .08, "r": 18.0, "fx": "stun", "secs": 2.0, "label": "o pisão"},
    # as pontas de gelo do Mamute (11/12/2026, separadas do pisão do Golem; a lore: "bate as patas da frente no chão, e o gelo
    # do chão estoura em pontas até o bichinho"): o primeiro da frente fica atordoado (o pisão dele, num só), e o gelo pega o
    # pé de todos em volta, com o golpe mais devagar (`frost`, à parte do enrosco da Nevasca) por dois intervalos. O Golem
    # atordoa todos em volta; o Mamute tira o ritmo deles. A linha (só quem estava na fila do primeiro) foi medida e deixava a
    # Reunião 13% e a fúria 23% mais fáceis: na sala cheia, em volta dele, a fila pega um ou dois
    "gelo": {"every": 10.0, "k": .08, "r": 18.0, "fx": "gelo", "secs": 20.0, "chill": 1.3, "stun": 2.0, "label": "as pontas de gelo"},
    "sopro": {"every": 8.0, "k": .20, "r": 0.0, "fx": "disarm", "secs": 2.0, "label": "o sopro"},
    "tinta": {"every": 9.0, "k": .08, "r": 22.0, "fx": "blind", "secs": 3.0, "label": "a tinta"},
    "raiz": {"every": 9.0, "k": .06, "r": 20.0, "fx": "root", "secs": 2.5, "label": "as raízes"},
    "arrancada": {"every": DASH[0], "k": DASH[1], "r": 0.0, "fx": "dash", "secs": 0.0, "label": "a arrancada"},
    # o escuro da Sombra: some `secs` (só o poder e o combo a acham) e come quem cai perto. Comer a tira do escuro (09/12/2026, o
    # dono: diferente do Devorador, que ataca de dentro do escuro): a refeição dura `meal` segundos, à vista (o golpe a acha), e o
    # poder ou o combo que a acerta nela a espanta (não come). A resposta dela: o poder, e não deixar os fracos caírem
    # come `eat` segundos do dano que a sala tira dela (mais que os 2,5 de `EAT_SECS`: a refeição que o poder espanta não cura).
    # Some 3,5 s a cada 6,5 (era 3 a cada 10) e a guarda é 0,86 (era 0,9): o escuro, e não a guarda fixa, faz dela anti-golpe
    "some": {"every": 6.5, "k": 0.0, "r": 0.0, "fx": "hide", "secs": 3.5, "meal": 1.5, "eat": 3.5, "label": "o escuro"},
    "divide": {"every": 16.0, "k": 0.0, "r": 0.0, "fx": "brood", "secs": 3.0, "label": "a ninhada"},  # era 12 (08/12/2026: a cria agora segura o golpe)
    # a língua do Sapo-rei (08/12/2026): engole o que mais ameaça, de qualquer distância, e o tem na boca por `secs` (sem bater
    # nem andar); quem provoca se oferece no lugar. Contra quem luta sem tanque, e castiga com tempo, não com dano
    "lingua": {"every": 12.0, "k": .02, "r": 0.0, "fx": "gulp", "secs": 8.0, "target": "strong", "label": "a língua"},
    # o escuro do Devorador (09/12/2026, o dono: "aquele poder era legal e bem único dele"; e "ele pode ter corta cura, isso
    # ninguém tem"): apaga a luz como o `some` (só o poder e o combo o acham; não come quem cai, que é da Sombra) e, no escuro, a
    # boca morde quem mais ameaça: arranca `bite` da vida dele (a de quem pega: a conta forte sente) atravessando a casca e deixa
    # a fome por `bite_secs` (quem foi mordido não se cura: a regeneração, o roubo de vida e a cura do poder; o dobro do intervalo,
    # para o mordido não encher a vida antes da próxima). O pedaço vira vida dele (`drain`, o roubo de vida: "isso ajuda ele a ser
    # um atacante único"). O sumir é curto: ele segura a sala derrubando e se fartando, não se escondendo (o dono, 09/12/2026).
    # No escuro ele sai de cena de verdade (`gone`, 21/12/2026, o dono): ninguém bate nele, e a garra não sobe por golpes nele
    # o ferrão do Escorpião-rei (09/12/2026, separado do sopro do Dragão: a lore diz que ele não chega perto, o ferrão alcança
    # de longe): crava em quem está mais colado nele, de qualquer distância, e deixa o veneno, `venom` da vida do meio ao longo de
    # `secs` (duas doses do intervalo: quem segue colado leva a picada nova com a outra ainda correndo, e as doses somam). A
    # carapaça segura o golpe miúdo; o ferrão castiga quem cola. A picada deixa dormente `numb` segundos (a âncora da lore: "deixa
    # o bichinho parado"; o sopro do Dragão são 2). A resposta: a cura e não ficar colado
    # o raio da Ave-trovão (10/12/2026, separado da arrancada do Grifo): lá do alto, a tempestade cai em todos, `k` da vida do
    # meio em cada um (a mesma conta para todos: quem tem mais vida sente menos, e o tanque não puxa o raio), e o raio grande
    # deixa o mais frágil (a menor vida) `secs` sem bater (a âncora da lore: "fica um segundo e meio sem bater"), se o machucou de verdade
    # (`jolt` da vida dele: quem tem vida segura o choque). A arrancada fica com ela em todo contexto (o dono, 10/12/2026: "não
    # gosto de algo exclusivo em algum lugar, dificulta o balanceamento"), como o jeito de chegar no alvo: a do papel Golpe, a
    # cada 8 s, sem dano (`dash`, a parte do dano dela). Com o dano da arrancada inteiro, o trio tirava de 20% a 30% menos; o
    # choque a partir de 6% da vida, somado ao mergulho, também (o raio prende o frágil e ela mergulha nele). Contra quem luta
    # frágil; a resposta é a vida
    "raio": {"every": 9.0, "k": .24, "r": 0.0, "fx": "raio", "secs": 1.5, "jolt": .10, "dash": 0.0, "label": "o raio"},
    "ferrao": {"every": 8.0, "k": .06, "r": 0.0, "fx": "veneno", "secs": 16.0, "numb": 1.0, "venom": .20, "close": (8.0, 14.0, .1), "label": "o ferrão"},
    "escuro": {"every": 7.0, "k": 0.0, "r": 0.0, "fx": "hide", "secs": 1.5, "bite": .4, "bite_fx": "fome", "bite_secs": 14.0,
               "drain": .7, "pierce": True, "gone": True, "label": "o escuro e a boca"},
}
# o golpe da lore na luta solta, quando não é o da defesa do lugar (`petdefense.BOSSES[...]["skill"]`, a lama do Sapo-rei no
# caminho): o Sapo-rei estica a língua, e a lama fica na defesa (a peça dele, não mais a tinta do Kraken)
LORE_SKILL = {"saporei": "lingua", "devoradorrei": "escuro", "escorpiao": "ferrao", "avetrovao": "raio", "mamute": "gelo"}
FX_LABEL = {"stun": "atordoado", "disarm": "sem bater", "blind": "erra a metade", "root": "preso", "slow": "lento", "push": "empurrado",
            "grab": "preso nos braços", "gulp": "na boca do Sapo-rei", "mud": "na lama", "fome": "não se cura", "veneno": "envenenado", "frost": "no gelo"}


# a Reunião na escala da Arena (08/12/2026, a opção A; o dono: "essa escala de grandeza quebra o jogo"): os bichinhos de
# verdade (`brawler` sem nivelar), e o dano de cada um nos irmãos entra pela conta côncava do evento, dentro da luta (`tame`:
# vezes o dano por segundo dele ÷ `TAME_REF`, elevado a `petdefense.FREE_EXPONENT` − 1). Quem bate 3.000 vezes o do meio
# tira 14 vezes; a parte de quem investiu é a maior, e a Reunião não depende de uma conta só
# (scripts/bichinho_chefoes_arena.py: sem a mais forte, 5,5 h em vez de nunca; com ela em dobro, 3,6 h)
TAME_REF = 500.0  # o dano por segundo que entra inteiro (o do bichinho do meio dos ativos de 08/12/2026)


def dps(p: dict) -> float:
    """O dano por segundo da ficha de um bichinho na luta dos chefões: a cada ataque, o golpe ou, na vez da garra, o poder no
    lugar dele (o pacote 1 do motor único, 15/12/2026; antes o poder somava ao golpe), com o poder no ritmo da garra (`gain`,
    `petpower.GARRA_CENTRO`: no máximo um por golpe)."""
    f = min(1.0, p.get("gain", 1.0) / max(1, p["every"]))
    return p["rate"] * (p["dmg"] * (1 - f) + p["splash"] * f)


def tame(p: dict) -> float:
    """O quanto o dano de um bichinho de verdade vale na Reunião: a conta côncava do evento no dano por segundo da ficha dele
    (`dps`). No evento e na Rainha a conta côncava vai no dano que cada um tirou, e já vê a garra; aqui ela sai da ficha, e sem o
    `gain` a garra passava inteira: a terça de 08/12 refeita encurtava 21%, contra 9% com ele (11/12/2026)."""
    return (max(dps(p), 1e-9) / TAME_REF) ** (petdefense.FREE_EXPONENT - 1)


def brawler(row: sqlite3.Row, state: dict, items, now: float, place: str, level: bool = True, profile: str = "chefoes") -> dict:
    """O bichinho na luta dos chefões, pelo lutador único (`petfighter.brawler`, o motor único desde 14/12/2026): nivelado como
    no evento (as forças somam `petdefense.EVENT_STATS` na mesma proporção e os itens ficam no `EVENT_LEVEL`) ou, com `level`
    falso, as forças e os itens de verdade: na escala da arena (a Reunião e a Rainha) ou, com o perfil "covil", na do muro.
    A personalidade decide a distância: o valente cola, o sensível fica na ponta do alcance. A conta mora no lutador: aqui só
    o campo de luta (a sala)."""
    from . import petfighter  # o petfighter importa este módulo
    return petfighter.brawler(row, state, items, now, place, level, profile) | {"mind": mind_of(row, state, now)}


# --- a rede nos chefões (20/12/2026, o dono: "a rede precisa aprender também nos chefes") -------------------------------
# Até aqui o jeito decidia a distância e o sair do combo de uma vez, no começo (`petlean.BOSS`). Agora a rede escolhe de
# `THINK_EVERY` em `THINK_EVERY` segundos, com o que ele sente na hora (a dor, a vantagem, o parceiro perto), um dos quatro
# motores da luta, e cada um vira um jeito de lutar com o chefão (`BOSS_MOVES`); os traços e as Marcas continuam por cima,
# na distância e no sair do combo de base. Cada escolha abre um trecho (`petmind.segment`), e o trecho vale pelo dano dado
# menos o levado: a rodada fechada ensina a rede (`pet.learn_boss`), a mesma rede da arena. A defesa fica de fora (o dono).
THINK_EVERY = 8.0  # de quanto em quanto a rede escolhe o jeito com o chefão
THINK_FIRST = 1.0  # a primeira escolha; cada bichinho começa desencontrado (`THINK_GAP` por posição)
THINK_GAP = .7
THINK_MS = 60  # quanto a rede roda em cada escolha
# A memória de cada chefão (21/12/2026, o dono: "aprender mais forte"): o crédito de cada trecho de 8 s é míope (contra o
# Dragão, colar rende no trecho e custa na rodada), então ele guarda também o que cada jeito rendeu na rodada inteira contra
# cada chefão (`pet.learn_boss`, `mind.boss_plan`). Em cada rodada ele leva um plano para cada chefão: o jeito que mais
# rendeu, ou, com a chance da Curiosidade, outro (o que ele ainda não tentou primeiro). Em cada escolha, o plano vence a rede
# com a chance `PLAN_K`; o resto é dela. A rodada ensina a rede pelo crédito de cada trecho e a memória pelo saldo da rodada.
BOSS_EXPLORE = .2  # a chance de tentar outro plano, vezes 1 + a Curiosidade (o experimentador até 40%, o apegado menos)
PLAN_K = .8
PLAN_RATE = .3  # o quanto cada rodada move o valor do plano na memória
# o motor da rede → o jeito com o chefão: (a distância somada ao `pref` de base, o sair do combo vezes o de base)
BOSS_MOVES = {"ataca": (-.2, .6), "defende": (.12, 1.0), "especial": (0.0, 1.0), "hesita": (.08, 1.7)}


THINK_SALTS = 4  # os sorteios da rede por situação: a mesma situação sente igual (a régua roda milhares de rodadas)


def _think(mind: dict, felt: dict, salt: int) -> tuple[str | None, dict]:
    """A escolha da rede e o rastro de cada motor, com o que ele sente arredondado (a dor e a vantagem de 0,1 em 0,1): a mesma
    situação, com o mesmo sorteio (`THINK_SALTS` por situação), dá a mesma escolha e sai da memória (a luta dos chefões roda
    muitas vezes: a reprise, a prévia do chamado e as réguas)."""
    q = tuple(sorted((k, round(v, 1)) for k, v in felt.items()))
    return _think_cached(mind["seed"], tuple(sorted(mind["temper"].items())), tuple(sorted(mind["learned"].items())), q,
                         salt % THINK_SALTS, tuple(sorted((mind.get("tune") or {}).items())))


@functools.lru_cache(maxsize=20000)
def _think_cached(seed, temper, learned, felt, k, tune) -> tuple[str | None, dict]:
    activity = petbrain.run(seed, dict(temper), dict(learned), dict(felt), ms=THINK_MS,
                            salt=zlib.crc32(f"reuniao-rede:{seed}:{felt}:{k}".encode()) & 0x7FFFFFFF, tune=dict(tune))
    move = activity.winner(petbrain.FIGHT)
    traces = {m: petbrain.trace(activity, m) for m in BOSS_MOVES}
    return move, traces


def mind_out(p: dict) -> dict:
    """O que a rodada leva para a lição (`pet.learn_boss`): o crédito de cada ligação, o valor de cada situação, as jogadas
    e o que a rede escolheu, arredondados (a rodada fechada guarda isto)."""
    top = dict(sorted(p["trace"].items(), key=lambda kv: -kv[1])[:12])
    return {"acct": {k: round(v, 4) for k, v in p["acct"].items()}, "acct_e": {k: round(v, 4) for k, v in p["acct_e"].items()},
            "sit_v": {k: [round(v[0], 4), v[1]] for k, v in p["sit_v"].items()}, "moves": p["moves"],
            "trace": {k: round(v, 4) for k, v in top.items()}, "instinct": p.get("instinct"), "habits": p.get("habits") or {},
            "seen": dict(p["seen"]), "plans": {k: v for k, v in (p.get("plans") or {}).items() if v}, "value": round(round_value(p), 4)}


def round_value(p: dict) -> float:
    """O saldo da rodada inteira, em vidas dele, pelos Instintos (o que é recompensa para ele): o dano dado menos o levado."""
    want = p.get("instinct") or {"dealt": 1.0, "taken": 1.0}
    hp = max(1.0, p["hp_max"])
    return want["dealt"] * sum(p["dealt"]) / hp - want["taken"] * p["taken"] / hp


def mind_of(row, state: dict, now: float) -> dict:
    """O que a rede precisa para escolher nos chefões, tirado do bichinho quando ele entra na sala (a sala guarda isto: a
    reprise da rodada sai igual mesmo depois de ele aprender)."""
    from . import petidentity, petmind
    seed = row["seed"]
    return {"seed": seed, "tune": pet.ELEMENTS[row["element"]]["tune"],
            "temper": {k: round(v, 4) for k, v in petidentity.temper(state, seed).items()},
            "learned": dict(state.get("learned") or {}),
            "felt": {k: round(v, 3) for k, v in pet.senses(state, now).items()},
            "instinct": petmind.instinct(state, seed), "habits": dict(((state.get("mind") or {}).get("boss_habits")) or {}),
            "explore": round(max(0.0, BOSS_EXPLORE * (1 + petidentity.axis(state, seed, "curiosidade"))), 3),
            "plan": {k: dict(v) for k, v in (((state.get("mind") or {}).get("boss_plan")) or {}).items()}}


def plan_for(mind: dict, boss: str, salt: str) -> str | None:
    """O plano da rodada contra o chefão `boss`: com a chance da Curiosidade (`explore`), um jeito que ele ainda não tentou
    (ou outro qualquer, se já tentou todos); senão, o que mais rendeu entre os que ele já tentou. Sem memória e sem tentar,
    nenhum: a rede escolhe sozinha."""
    memory = (mind.get("plan") or {}).get(boss) or {}
    rng = random.Random(zlib.crc32(f"plano:{mind['seed']}:{salt}:{boss}".encode()))
    if rng.random() < mind.get("explore", 0.0):
        fresh = [m for m in BOSS_MOVES if m not in memory]
        return rng.choice(fresh or list(BOSS_MOVES))
    return max(memory, key=lambda m: (memory[m][0], m)) if memory else None


def room(con: sqlite3.Connection, fighters: list[dict], row: sqlite3.Row, state: dict, now: float) -> list[dict]:
    """A sala da rodada: cada bichinho do time do evento (`petdefense.team` com "evento", na mesma ordem: o da conta primeiro)
    como lutador da luta solta (`brawler`), com o acordado."""
    out = []
    for i, f in enumerate(fighters):
        if i == 0:
            r, st = row, state
        else:
            r = con.execute("SELECT * FROM pets WHERE id = ?", (f["pet"],)).fetchone()
            st = pet._open(r, now)
        out.append(brawler(r, st, petgear.worn(con, f["pet"]), now, state["place"]) | {"awake": f["awake"]})
    return out


def lair_ref(level: int) -> dict:
    """O chefão do grau de nível de defesa `level` (`petlair.level`): a escala do grau (a carapaça dele, `scale`), a vida que o
    golpe dele mede (`mid`) e o dano por segundo que derruba a vida do grau em `petlair.ROUNDS` rodadas (`dps`)."""
    scale = LAIR_SCALE * petdefense.hp_at(level)
    return {"level": level, "scale": scale, "mid": LAIR_MID * scale, "dps": LAIR_DPS * scale}


def solo_event(place: str, affixes: dict, phase: int, fury: bool, ref: dict | None = None, immune: list | None = None) -> dict:
    """O chefão de evento sozinho na luta solta (`fight` com `event`, 07/12/2026): o momento e o golpe da lore dele, o
    elemento, as mecânicas da semana (`affixes`) e a fúria: um nível por terço da vida perdido (`phase`), e mais um com o
    Furioso da semana na segunda metade (`fury`). A defesa dele é a de todo chefão da luta solta (`DEFENSE`). No chamado do
    covil e na Rainha das Doze, `ref` é a régua do grau (`lair_ref`); na Rainha, `immune` é o elemento da forma e os segundos
    da rodada em que ela é imune a ele (o combo com ele e, como no cerco, o golpe e o poder de quem é dele)."""
    b = petdefense.BOSSES[place]
    out = {"key": b["key"], "skill": b["skill"], "element": b.get("element"), "affixes": affixes,
           "phase": phase, "fury_levels": max(0, phase - 1) + (1 if fury else 0)}
    return out | ({"ref": ref} if ref else {}) | ({"immune": immune} if immune and immune[1] > 0 else {})


def fight(pets: list[dict], aim: list[int], auto: list[bool], bros: list[dict], salt: str, crowd: float = 1.0,
          length: float = petdefense.LEVEL_TIME, record: bool = False, inputs: tuple | list = (),
          command: dict | None = None, event: dict | None = None) -> dict:
    """Um trecho da luta solta (uma rodada): os bichinhos (`brawler`; `aim`, o irmão de cada um; `auto`, quem está no
    Automático) contra os irmãos de pé (`brothers`, com a vida de agora, em pontos). `crowd` é a regra da multidão
    (`petdefense.crowd_k`): o dano vira pontos de vida do irmão com ela. Devolve, por bichinho, o dano em cada irmão
    (`dealt`, no dano da luta), as quedas, a cura e os combos; por irmão, o quanto a cura devolveu do dano (`net`); e, com
    `record`, a reprise para a cena (o formato está em `docs/bichinho-chefoes-luta.md`).

    A luta ao vivo (`petlive`, 05/12/2026): o bichinho com `join` entra nesse segundo (pela entrada, como quem volta), e
    `inputs` traz o resto, cada um no segundo dele: `(t, "sai", i)` tira o bichinho `i` da luta e `(t, "foco", user, k, auto)`
    troca o irmão dos bichinhos da conta. Até o segundo de cada um, a luta sai igual à de sem ele: quem entra depois não
    conta na régua do começo (`mid`, `room_dps`) e tem o sorteio dele à parte.

    O chefão de evento na luta solta (`event`, 07/12/2026, `solo_event`): um irmão só, no meio do campo, com o papel da lore
    dele, que não cai na rodada (a conta da vida é a do evento, no fechamento: `petlive`); o dano dos bichinhos sai em dano
    da luta (`dealt`, com a cura dele em `net`). Vêm do cerco: o momento dele (`petdefense.MOMENTS`, uma janela dentro da
    luta), a fraqueza ao combo (sempre na fase 1), as mecânicas da semana, a fase como fúria e o `BOSS_TUNE` (o fogo do
    Dragão em quem não provoca, a tinta grossa e o enrosco do Kraken).

    A defesa de todo chefão da luta solta (a Reunião e o de evento, 07/12/2026, o dono: "tem chefes que são anti golpe, tem
    chefes que são tank e tem chefes glass canon"): os dois números de um lutador da arena (`DEFENSE`), a defesa
    (`petarena.through`: segura mais o golpe pequeno que o grande, e o poder a sente menos) e a guarda (a Casca: segura essa
    fração do golpe e só `petarena.POWER_GUARD` dela do poder e do combo). Ela é a única dureza do chefão (o papel não muda
    mais o quanto ele sente)."""
    rng = random.Random(zlib.crc32(f"reuniao-luta:{salt}".encode()))
    combo_rng = random.Random(zlib.crc32(f"reuniao-combo:{salt}".encode()))  # o sorteio do combo dos bichinhos, à parte
    kit_rng = random.Random(zlib.crc32(f"reuniao-kit:{salt}".encode()))  # o Eco, o Duplo e o Golpe firme, à parte também
    W, H = FIELD
    base = [p for p in pets if not p.get("join")] or pets  # a sala do começo da rodada
    lives = sorted(p["hp_max"] for p in base) or [1.0]
    ref = (event or {}).get("ref") or {}  # o chamado do covil: o chefão na escala do grau (`lair_ref`)
    # a vida do bichinho do meio da sala: a régua do golpe dos irmãos (com `mid` no evento, um número fixo: o chefão bate do
    # jeito que ele é, seja qual for a sala; no covil, o do grau)
    mid = (event or {}).get("mid") or ref.get("mid") or lives[(len(lives) - 1) // 2]
    scale = ref.get("scale", 1.0)  # a carapaça do chefão cresce com o grau
    room_dps = sum(dps(p) for p in base if p.get("awake", True)) or 1.0  # o dano por segundo da sala inteira: a régua da vida
    # das crias (a ninhada toma o mesmo pedaço da luta da sala grande e da pequena)
    events = sorted([(p["join"], "entra", i) for i, p in enumerate(pets) if p.get("join")] + [tuple(e) for e in inputs],
                    key=lambda e: e[0])
    t, step = 0.0, 0
    ev = event or {}
    # a cabeça nova da Rainha das Doze (12/12/2026, o dono): presa no momento do filho dela, um atrás do outro e imune ao elemento
    # dela, até o time dar a resposta daquele momento (`END_COUNT`); `fresh` é o teto, em segundos da rodada (os 40 minutos da
    # fase, `petdefense.QUEEN_IMMUNE`). Aberta, ela fica exposta: o momento volta ao ritmo de sempre e a imunidade sai
    cap = float(ev.get("fresh") or 0.0) if event else 0.0
    head = {"opened": None}
    boss_k = next((b.get("power", 1.0) for b in bros), 1.0)  # a potência da sessão do painel (petsessions): aguentam e batem tantas vezes
    B: list[dict] = []
    for b in bros:
        if not b["alive"]:
            continue
        spec_ = petdefense.BOSSES[b["place"]]
        skill = LORE_SKILL.get(b["key"], spec_["skill"])
        kit, sk = KITS[b["role"]], SKILLS[skill]
        top = HP_UNIT * (HP_GARRA_V2 if petskills.garra_model() else 1.0) * kit["hp"]
        x, y = W * (.5 if event else .2 + .3 * b["k"]), 14.0 + (6.0 if b["role"] == "escudo" else 0.0)
        quick = QUICK.get(b["key"], 1.0)
        B.append({"k": b["k"], "role": b["role"], "key": b["key"], "element": b["element"], "kit": kit, "sk": sk, "skill": skill,
                  "tune": petdefense.BOSS_TUNE.get(b["key"]) or {}, "pts": 1.0 if event else HP * crowd / top / boss_k,
                  "hp": EVENT_HP * scale if event else float(b["hp"]), "down": None, "x": x, "y": y, "target": None,
                  "cd": 1.0 + .7 * b["k"], "big": 4.0 + 2.0 * b["k"], "quick": quick,
                  "dash": DASH[0] * quick * .5 if b["role"] == "golpe" and skill != "arrancada" else None,
                  "taunt": TAUNT_EVERY / 2, "heal": HEAL_EVERY, "wound": 0.0, "taken": 0.0, "healed": 0.0, "hide": 0.0, "meal": None, "bleed": None, "bled": 0.0,
                  "defense": DEFENSE.get(b["key"], (0.0, 0.0))[0] * scale, "guard": DEFENSE.get(b["key"], (0.0, 0.0))[1],
                  "guard_out": (DEFENSE.get(b["key"], (0.0, 0.0)) + (None,))[2],
                  "hp0": max(1e-9, EVENT_HP * scale if event else float(b["hp"])), "keys": [[0.0, round(x, 1), round(y, 1), round(b["hp"], 2)]]})
        # o momento dele, em todo contexto (09/12/2026, o dono: "o chefe que dá poder no covil não pode simplesmente não ter esses
        # poderes em outro contexto"): no chefão sozinho e em cada irmão da Reunião, que começam desencontrados
        # presa, a cabeça nova luta no momento do filho, mesmo de quem tem o golpe da lore como momento (`LORE_MOMENT`), e
        # começa nele
        mo_ = petdefense.MOMENTS.get(b["key"]) if cap > 0 or b["key"] not in LORE_MOMENT else None
        B[-1]["MO"] = mo_
        B[-1]["mo"] = {"next": 0.0 if cap > 0 else petdefense.MOMENT_FIRST + MOMENT_LAG * b["k"], "until": None, "start": 0.0,
                       "strike": 0.0, "window": -1.0, "wk": 0.0, "pw": {}} | dict.fromkeys(END_COUNT.values(), 0) if mo_ else None
    aff = ev.get("affixes") or {"keys": []}
    mo_rng = random.Random(zlib.crc32(f"reuniao-momento:{salt}".encode()))  # o alvo sorteado do momento, à parte
    cum: list[list] = []  # no chefão de evento: o dano que ele levou, menos a cura, de segundo em segundo (a vida na página e a queda)
    P: list[dict] = []
    for i, p in enumerate(pets):
        stats = dict(i=i, aim=aim[i], auto=auto[i], hits=0, pulled=0.0, fx={}, push=0.0, threat=0.0, dealt=[0.0, 0.0, 0.0], took=[0.0, 0.0, 0.0], held=[0.0, 0.0, 0.0], taken=0.0, starved=0.0, venom=[],
                     healed=0.0, falls=0, biggest=0.0, pulls=0, combos=[])
        if p.get("join"):  # entra depois: fica fora até o segundo dele, sem tirar nada do sorteio da sala
            P.append(dict(p, **stats, x=W / 2, y=H - 4.0, hp=0.0, down=-1e9, out=True, cd=0.0, keys=[]))
            continue
        bx = W * (.2 + .3 * aim[i])
        x = min(W - 3.0, max(3.0, bx + rng.uniform(-14, 14)))
        y = min(H - 6.0, 20.0 + BOSS_R + p["reach"] * p["pref"] + rng.uniform(0, 16))
        P.append(dict(p, **stats, x=x, y=y, hp=p["hp_max"] if p.get("awake", True) else 0.0,
                      down=None if p.get("awake", True) else -1e9, out=not p.get("awake", True), cd=rng.uniform(0, .8),
                      keys=[[0.0, round(x, 1), round(y, 1), 1.0 if p.get("awake", True) else 0.0]]))
    support = petsupport.Support(P)
    medics = {i for i, p in enumerate(P) if p.get("aid_heal") or p.get("aid_cleanse")}
    casters = {i for i, p in enumerate(P) if p.get("aid_shield") or p.get("aid_call")}
    protected_party = any(p.get("aid_shield") or p.get("aid_reserve") or p.get("aid_cover") for p in P)
    has_dome = any(p.get("aid_dome") for p in P)
    for i, p in enumerate(P):
        p["hp_max"] = support.reserve(i, p["hp_max"])
        if not p["out"]:
            p["hp"] = p["hp_max"]
    max_hp = [p["hp_max"] for p in P]
    # as habilidades da v2 (`petskills`, desligadas no jogo; o P1 dos talentos v2): a mesma ficha da arena, a mesma garra, e no
    # Automático (sem a rede: cada uma sai quando está pronta e a ocasião dela aparece, `skill_use`). Sem habilidade, nada daqui
    skilled = any(p.get("skill") for p in P)
    model = petskills.garra_model()  # a garra da v2 vale para todos, com ou sem habilidade (o dono, 16/12/2026, a opção 1)
    for p in P:
        if model:
            p.update(surplus=0.0, splash0=p["splash"], lost=0.0)
            if petpower.V2.get("garra_inicio"):  # a variante do P5 (a régua): começa com meia garra, como na arena (`charge = every // 2`)
                p["hits"] = float(p["every"] // 2)
        if p.get("skill"):
            p.update(sk_ready=0.0, sk_mode=None, sk_until=0.0, sk_hits=0, sk_tgt=None, sk_sure=False, sk_crit=False, shell=None, shell_by={},
                     surplus=0.0, tguard=(0.0, 0.0), splash0=p["splash"], stance="especial", lost=0.0)
    meteors: list[list] = []  # [hora da queda, bichinho, x, y]
    skill_log: list[list] = []  # [tempo, bichinho, a habilidade, quantos pegou] (a reprise, como na arena)
    open_modes: dict[int, list] = {}  # o modo aberto de cada bichinho (a linha dele): ganha a hora em que acabou, para o desenho
    for i, p in enumerate(P):  # a rede nos chefões: a base do jeito e a primeira escolha de cada um
        if p.get("mind"):
            mind = p["mind"]
            p.update(base_pref=p["pref"], base_escape=p.get("escape_k", 1.0), think_at=THINK_FIRST + THINK_GAP * (i % 6), thought=0,
                     instinct=mind.get("instinct"), habits=mind.get("habits") or {}, dealt_sum=0.0, taken_sum=0.0, seg=None,
                     acct={}, acct_e={}, sit_v={}, moves=[], trace={}, seen=collections.Counter())
    capacity = [p["every"] for p in P]
    S: list[dict] = []  # as crias (a ninhada da Gosmatriz)
    rec = {"cracks": [], "breaths": [], "shots": [], "hits": [], "heals": [], "taunts": [], "tells": [], "fx": [], "downs": [], "ups": [], "hides": [], "eats": [],
           "dashes": [], "bro_downs": [], "broods": [], "joins": [], "leaves": [], "aims": [], "moments": [], "moments_bro": [], "scares": [], "meals": []} if record else None
    charge_tracks = [[[0.0, 0.0]] for _ in P] if record else []
    powers: list[tuple] = []  # (tempo, irmão, bichinho, elemento)
    tell = None  # o combo dos irmãos no ar: (hora do estouro, x, y, força, o par, a chave)
    pair_cd = PAIR_FIRST
    log = collections.Counter()

    def alive() -> list[dict]:
        return [b for b in B if b["down"] is None]

    def fury() -> int:
        if event:
            return ev.get("fury_levels", 0)
        return sum(1 for b in bros if not b["alive"]) + sum(1 for b in B if b["down"] is not None)

    def beats(p: dict, b: dict) -> bool:
        """Se o elemento do bichinho vence o do irmão (quem passa no momento de "pass")."""
        return bool(b["element"]) and pet.edge(p["element"], b["element"]) > 0

    def window(b: dict, p: dict) -> bool:
        """A janela do poder do chefão, em que a guarda dele vale inteira (`DEFENSE`, o terceiro número é a de fora): a tinta
        do Kraken em quem bate (o padrão), ou a ninhada da Gosmatriz de pé (`window` "ninhada")."""
        if b["tune"].get("window") == "ninhada":
            return any(s["down"] is None and s["of"] == b["k"] for s in S)
        return on(p, "blind")

    def guard(b: dict, p: dict) -> float:
        return b["guard"] if b["guard_out"] is None or window(b, p) else b["guard_out"]

    def power_damage(b: dict, size: float, edge: float, gd: float) -> float:
        return size * edge * petarena.through(b["defense"], True, size) * (1 - gd * petarena.POWER_GUARD)

    def moment_on(b: dict) -> bool:
        return b["mo"] is not None and b["mo"]["until"] is not None and t < b["mo"]["until"]

    def power_in(b: dict, p: dict) -> None:
        """O poder de `p` que chega no irmão `b` (ou na ninhada dele) no momento: o arcano responde com os poderes de um bichinho só."""
        pw = b["mo"]["pw"]
        pw[p["i"]] = pw.get(p["i"], 0) + 1
        b["mo"]["powers"] = max(b["mo"]["powers"], pw[p["i"]])

    def fresh() -> bool:
        """Se a cabeça da Rainha ainda está presa: nova, sem a resposta e dentro do teto."""
        return head["opened"] is None and t < cap

    def dark(b: dict) -> bool:
        """Se o irmão está no escuro (o `hide` da Sombra e do Devorador) e não está comendo (a refeição é à vista)."""
        return b["hide"] > t and b["meal"] is None

    def gone(b: dict, p: dict) -> bool:
        """Se o irmão `b` saiu de cena para `p` (21/12/2026, o dono: "quando o chefão sai de cena de verdade, o bichinho não bate
        nele e a garra não sobe"): o momento que o tira de vez (`gone` em `petdefense.MOMENTS`: a Ave no alto, o Escorpião
        enterrado), menos para quem o acha (`pass`: quem vence o elemento dele), ou o escuro que o tira de vez (`gone` em
        `SKILLS`: o do Devorador). Quem só se protege (a casca, a tinta, a raiz, a ninhada, o escuro da Sombra, em que o poder a
        acha) está ali: o golpe sai, a garra sobe e o bloqueio segura o dano."""
        if dark(b) and b["sk"].get("gone"):
            return True
        return moment_on(b) and bool(b["MO"].get("gone")) and not (b["MO"].get("pass") == "weak" and beats(p, b))

    def gate(kind: str, p: dict, b: dict, crit: bool = False, combo: str | None = None) -> float:
        """O quanto do golpe (`hit`), do poder (`power`) ou do combo entra no chefão de evento: o momento (quem vence o
        elemento dele passa, onde vale), a janela de castigo depois dele, a semana (o Blindado e o Espelho seguram o golpe e o
        poder, o Imune quase não sente o combo do elemento da semana). A defesa do chefão vem antes (`DEFENSE`)."""
        if gone(b, p):
            return 0.0  # fora de cena: nem o estouro de perto o acha
        k = 1.0
        if moment_on(b):
            if not (b["MO"].get("pass") == "weak" and beats(p, b)):
                k *= (b["MO"].get("block") or {}).get(kind, 1.0)
        elif b["mo"] is not None and t < b["mo"]["window"]:
            k *= 1 + b["mo"]["wk"]
        keys = aff.get("keys") or []
        if kind in ("hit", "power"):
            k *= (.6 if "blindado" in keys else 1.0) * (.8 if "espelho" in keys else 1.0)
        if kind == "combo" and combo and "imune" in keys and aff.get("element") in combo.split("+"):
            k *= .25
        if ev.get("immune") and (fresh() if "fresh" in ev else t < ev["immune"][1]) and (combo and ev["immune"][0] in combo.split("+") if kind == "combo"
                                                         else p["element"] == ev["immune"][0]):
            k = 0.0  # a Rainha das Doze, no começo da fase: imune ao elemento da forma (o combo com ele e, como no cerco, o golpe e o poder de quem é dele)
        return k

    def mo_hit(spec_: dict, b: dict) -> None:
        """O ataque do momento do irmão `b` (ou o ferrão no fim dele): atordoa, cega ou deixa lento, sem bater."""
        live_ = [p for p in P if p["down"] is None and not p["out"] and not on(p, "gulp") and not (spec_.get("spare_weak") and beats(p, b))]
        if not live_:
            return
        if spec_.get("target") == "all":
            got = live_
        else:
            taunters = [p for p in live_ if p["taunt"]] if spec_.get("taunt") else []
            if taunters:
                one = max(taunters, key=lambda p: (p["taunt"], -p["i"]))
                if moment_on(b):
                    b["mo"]["taunts"] += 1  # quem provoca puxou o ataque do momento (a resposta do tanque)
            elif spec_.get("target") == "strong":
                one = max(live_, key=lambda p: (p["threat"], p["dmg"] * p["rate"], -p["i"]))
            else:
                one = mo_rng.choice(live_)
            got = [one] + ([p for p in live_ if p is not one and dist(p, one) <= SPLASH_R] if spec_.get("splash") else [])
        kind = spec_["kind"]
        for p in got:
            if kind == "slow":
                p["fx"]["chill"], p["chill_k"] = t + spec_["secs"], spec_.get("k", 2.0)
            else:
                p["fx"][kind] = t + spec_["secs"]
                if kind == "blind":  # a Nuvem de tinta do Kraken é a tinta dele: o poder não erra nela (`garra`)
                    p["blind_k"], p["blind_garra"] = .5, bool(spec_.get("garra"))
            if record:
                rec["fx"].append([round(t, 1), p["i"], kind, round(t + spec_["secs"], 1)])

    def dist(a: dict, b: dict) -> float:
        return math.hypot(a["x"] - b["x"], a["y"] - b["y"])

    def on(p: dict, kind: str) -> bool:
        return p["fx"].get(kind, 0.0) > t

    def key(a: dict, force: bool = False) -> None:
        """O ponto do caminho na reprise: [tempo, x, y, vida] (a do irmão em pontos; a do bichinho e a da cria, de 0 a 1)."""
        if record and (force or step % KEY_EVERY == 0):
            life = a["hp"] if "kit" in a else a["hp"] / (a.get("hp_max") or a.get("top") or 1.0)
            a["keys"].append([round(t, 1), round(a["x"], 1), round(a["y"], 1), round(max(0.0, life), 2)])

    def fall(p: dict) -> None:
        if support.active:
            support.reset_life(p["i"])
        p["return_at"] = t + DOWN
        p["falls"] += 1
        p["down"], p["hp"] = t, 0.0
        log["quedas"] += 1
        if record:
            key(p, True)
            rec["downs"].append([round(t, 1), p["i"]])
        for b in alive():  # quem some come quem cai perto
            # a Sombra come quem cai perto (a lore dela). O Devorador come pela boca (a mordida e a fome), e não quem cai: as duas
            # juntas o deixavam imortal na Reunião, e a comida repetia a Sombra
            if b["sk"]["fx"] == "hide" and not b["sk"].get("bite") and dist(b, p) <= EAT_R:
                # no evento, o escuro come segundos do dano que a sala tira dele (o de verdade, depois da defesa e da guarda: o dano
                # de antes delas fazia o chefão de guarda alta se curar mais do que perdia)
                # (09/12/2026, o dono: o mesmo jeito em todo contexto) segundos do dano que a sala tira dele, no evento e na Reunião
                # (antes, na Reunião, meio ponto de vida por queda: com muitas quedas perto, ficava imortal)
                gain = b["sk"].get("eat", EAT_SECS) * b["taken"] / max(t, DT)
                if b["sk"].get("meal"):  # a Sombra sai do escuro e come à vista: a refeição fecha no fim (`meal_end`)
                    if b["meal"] is None:
                        b["meal"] = {"start": t, "until": t + b["sk"]["meal"], "gain": 0.0, "who": []}
                    b["meal"]["gain"] += gain
                    b["meal"]["who"].append(p["i"])
                    continue
                gain = gain if event else min(HP - b["hp"], gain)
                b["hp"] += gain
                b["healed"] += gain
                log["comeu"] += gain
                if record:
                    rec["eats"].append([round(t, 1), b["k"], p["i"], round(gain, 3)])

    def meal_end(b: dict) -> None:
        """A refeição da Sombra chegou ao fim sem susto: o que ela comeu vira vida."""
        m, b["meal"] = b["meal"], None
        gain = m["gain"] if event else min(HP - b["hp"], m["gain"])
        b["hp"] += gain
        b["healed"] += gain
        log["comeu"] += gain
        if record:
            rec["meals"].append([round(m["start"], 1), b["k"], round(t, 1), "comeu"])
            for i in m["who"]:
                rec["eats"].append([round(t, 1), b["k"], i, round(gain / len(m["who"]), 3)])

    def partners(i: int, rescue: bool = False, incoming: bool = False) -> list[int]:
        return [j for j, q in enumerate(P) if j != i and not q["out"] and q["down"] is None and not on(q, "gulp")
                and ((support.reach(i) < dist(P[i], q) <= support.rescue_reach(i)) if rescue
                     else dist(P[i], q) <= support.reach(j if incoming else i))]

    def protect(p: dict, amount: float, element: str | tuple | None) -> float:
        if not protected_party:
            return amount
        hp = [q["hp"] for q in P]
        amount = support.incoming(p["i"], t, amount, element, partners(p["i"], incoming=True), hp,
                                  members=[q["i"] for q in P if not q["out"] and q["down"] is None])
        for q, life in zip(P, hp):
            if life == q["hp"] or q["down"] is not None:
                continue
            q["taken"] += max(0.0, q["hp"] - life)
            q["hp"] = life
            if life <= 0:
                fall(q)
            else:
                key(q, True)
        return amount

    def cleanse(j: int, apply: bool) -> float:
        doses = P[j]["venom"]
        if not doses:
            return 0.0
        dose = max(doses, key=lambda v: max(0, v[0] - t) * v[1])
        left = max(0, dose[0] - t) * dose[1]
        if apply and left:
            doses.remove(dose)
        return left

    def relay(i: int, j: int) -> None:
        delay = min(1 / P[i]["rate"], max(0.0, P[j]["cd"]))
        P[j]["cd"] -= delay
        P[i]["cd"] += delay

    def advance(j: int, fraction: float) -> None:
        P[j]["return_at"] -= fraction * (P[j]["return_at"] - t)

    def hurt(p: dict, amount: float, kind: str, element: str | tuple | None, src: int | None = None) -> float:
        if SKILLS.get(kind, {}).get("pierce"):  # a boca do Devorador atravessa a casca: a guarda e a defesa não seguram
            amount *= boss_k
        else:
            extra = p["tguard"][1] if p.get("tguard") and t < p["tguard"][0] else 0.0  # a pedra da Investida, o Brado (a v2)
            amount *= boss_k * max(0.0, 1 - p["guard"] - extra) * petarena.through(p["armor"], kind != "golpe", amount / max(1.0, p["hp_max"]) * 100)
        amount = protect(p, amount, element)
        sh = p.get("shell")
        if sh and t < sh[0] and sh[2] < sh[1] and amount > 0:  # a Carapaça segura até o teto dela, e guarda quem bateu (a volta)
            held = min(amount, sh[1] - sh[2])
            sh[2] += held
            amount -= held
            if src is not None and src >= 0:
                p["shell_by"][src] = p["shell_by"].get(src, 0.0) + held
        p["taken"] += min(p["hp"], amount)
        p["hp"] -= amount
        p["biggest"] = max(p["biggest"], amount / p["hp_max"])
        log[f"dano:{kind}"] += amount
        if p["hp"] <= 0:
            fall(p)
        return amount

    def strike(src: int, kind: str, targets_: list[dict], amount: float, fx: str | None = None, secs: float = 0.0,
               elements: tuple | None = None) -> None:
        """O golpe de um irmão (`src`, -1 o combo do par, 10 + j uma cria) em vários: o dano e o efeito, na reprise."""
        element = elements
        if protected_party and element is None and kind not in ("golpe", "onda", "arrancada", "cria"):
            element = next((b["element"] for b in B if b["k"] == src), None)
        got = []
        for p in targets_:
            if p["down"] is not None:
                continue
            got.append([p["i"], round(hurt(p, amount, kind, element, src))])
            if 0 <= src < len(p["took"]):  # o golpe de cada irmão nele, do tamanho que veio (antes da defesa e da guarda dele, até
                blow = min(amount * boss_k, p["hp_max"])  # a vida inteira dele), e o que segurou: o que veio enquanto ele era o alvo do
                p["took"][src] += blow
                bro_ = next((b for b in B if b["k"] == src), None)  # irmão (a participação, `petlive.participation`)
                if bro_ is not None and bro_["target"] == p["i"]:
                    p["held"][src] += blow
            if fx and p["down"] is None:
                if fx == "push":
                    p["push"], p["fx"]["slow"] = 1.0, t + 4.0
                elif fx == "mud":  # a lama no pé: anda mais devagar (a lentidão de sempre), com o desenho dela
                    p["fx"]["slow"] = t + secs
                else:
                    p["fx"][fx] = t + secs
                    if fx == "blind":
                        p["blind_k"], p["blind_garra"] = .5, False
                if record:
                    rec["fx"].append([round(t, 1), p["i"], fx, round(t + (1.0 if fx == "push" else secs), 1)])
        if record and got:
            rec["hits"].append([round(t, 1), src, kind, got])

    def poison(p: dict, amount: float) -> None:
        """O veneno do ferrão pinga em `p` (já com a defesa e a guarda dele, contadas na picada)."""
        if protected_party:
            element = next((b["element"] for b in B if b["k"] == p["venom_of"]), None)
            amount = protect(p, amount, element)
        p["taken"] += min(p["hp"], amount)
        p["hp"] -= amount
        log["dano:veneno"] += amount
        p["dripped"] = p.get("dripped", 0.0) + amount
        if record and p["dripped"] >= 1 and round(t / DT) % 5 == 0:
            rec["hits"].append([round(t, 1), p["venom_of"], "veneno", [[p["i"], round(p["dripped"])]]])
            p["dripped"] = 0.0
        if p["hp"] <= 0:
            p["venom"] = []
            fall(p)

    def bro_hurt(b: dict, amount: float, p: dict) -> float:
        """O dano de um bichinho num irmão (já com a defesa dele): o que ele sente (a fúria do Escudo, a blindagem do Escudo, a
        ninhada), em pontos de vida. Na Reunião, pela conta côncava (`tame`)."""
        nonlocal command
        fz = fury()
        amount *= p.get("tame", 1.0)
        if b["role"] == "escudo":
            amount *= FURY_TANK[0] ** fz
        esc = next((x for x in alive() if x["role"] == "escudo"), None)
        if esc and esc is not b and dist(b, esc) <= GUARD_R:
            amount *= GUARD_K * FURY_TANK[1] ** fz
        if b["skill"] == "divide" and any(s["down"] is None and s["of"] == b["k"] for s in S):
            amount *= BROOD["guard"]
        p["dealt"][b["k"]] += amount
        lost = amount * b["pts"]
        b["hp"] = max(0.0, b["hp"] - lost)
        b["taken"] += lost
        if not (b["tune"].get("burn") and beats(p, b)):  # o Ent: a queimada a seiva não fecha
            b["wound"] += lost
        elif b["tune"].get("burn"):
            log["queimado"] += lost
        if b["hp"] <= 0 and b["down"] is None:  # caiu nesta rodada: os outros ficam furiosos (a queda de verdade é a do banco)
            b["down"] = t
            if command and command["role"] == b["role"]:
                command = None
            for s in S:
                if s["of"] == b["k"] and s["down"] is None:
                    s["down"] = t
            if record:
                key(b, True)
                rec["bro_downs"].append([round(t, 1), b["k"]])
        return amount

    def goal(p: dict):
        """Em quem o bichinho bate agora: o Escudo, se ele chamou; a cria que está no caminho; ou o irmão dele. O irmão que saiu
        de cena (`gone`) não é alvo: vale a cria mais perto ou o próximo irmão à vista; sem nenhum, o bichinho fica pronto sem
        bater, de olho nele."""
        live = alive()
        if not live:
            return None
        seen = [b for b in live if not gone(b, p)]
        if command:
            chosen = next((b for b in seen if b["role"] == command["role"]), None)
            if chosen is not None:
                return chosen
        esc = next((b for b in seen if b["role"] == "escudo"), None)
        if esc and p["pulled"] > t:
            return esc
        mine = next((b for b in live if b["k"] == p["aim"]), None)
        if mine is None:  # o irmão dele caiu nesta rodada: o próximo de pé, na ordem dos papéis
            mine = next(b for j in list(range(p["aim"], 3)) + list(range(p["aim"])) for b in live if b["k"] == j)
        hidden = gone(mine, p)
        if S and (p["auto"] or mine["skill"] == "divide" or hidden):
            crias = [s for s in S if s["down"] is None and (hidden or dist(p, s) - BROOD_R <= p["reach"])]
            if crias:
                return min(crias, key=lambda s: (dist(p, s), s["j"]))
        if hidden:  # o dele sumiu: o próximo à vista, na ordem dos papéis
            return next((b for j in list(range(mine["k"], 3)) + list(range(mine["k"])) for b in seen if b["k"] == j), mine)
        return mine

    def think(p: dict, g: dict) -> None:
        """A rede escolhe o jeito com o chefão para o próximo trecho (`BOSS_MOVES`), com o que ele sente agora."""
        mind = p["mind"]
        p["think_at"] = t + THINK_EVERY
        p["thought"] += 1
        mate = any(q is not p and q["down"] is None and not q["out"] and dist(p, q) <= petarena.MATE_NEAR for q in P)
        mine = p["hp"] / max(1.0, p["hp_max"])
        theirs = max(0.0, min(1.0, g["hp"] / g["hp0"])) if "hp0" in g else 1.0
        felt = dict(mind["felt"])
        felt.update(dor=max(felt.get("dor", 0.0), (1 - mine) * petarena.PAIN), vantagem=max(0.0, min(1.0, .5 + (mine - theirs) / 2)),
                    rival=0.0, vinculo=1.0 if mate else felt.get("vinculo", 0.0))
        brain_salt = zlib.crc32(f"reuniao-rede:{salt}:{p['pet']}:{p['thought']}".encode()) & 0x7FFFFFFF
        move, chosen = _think(mind, felt, brain_salt)
        p["dealt_sum"], p["taken_sum"] = sum(p["dealt"]), p["taken"]
        plans = p.setdefault("plans", {})
        if g["key"] not in plans:  # o plano contra este chefão, um por rodada (a memória do chefão)
            plans[g["key"]] = plan_for(mind, g["key"], salt)
        if plans[g["key"]] and move != plans[g["key"]] and random.Random(brain_salt).random() < PLAN_K:
            move = plans[g["key"]]
            p["seen"]["plano"] += 1
        if move is None:  # a rede quieta: fica o jeito de antes, e o trecho não é dela
            petmind.drop(p, t)
            p["seen"]["quieta"] += 1
            return
        d, k = BOSS_MOVES[move]
        p["pref"] = max(.3, min(.98, p["base_pref"] + d))
        p["escape_k"] = p["base_escape"] * k
        chosen = chosen.get(move) or {}
        p["trace"] = petbrain.merge(p["trace"], chosen)
        petmind.segment(p, t, move, chosen, mate)
        p["seg"]["boss"] = g["key"]
        p["seen"][move] += 1
        log[f"rede:{move}"] += 1

    def dash(b: dict, up_: list[dict], amount: float) -> None:
        """A arrancada: o irmão pula no bichinho mais longe e bate nele."""
        far = max(up_, key=lambda p: (p["threat"], dist(p, b), -p["i"]))
        x0, y0 = b["x"], b["y"]
        key(b, True)
        b["x"], b["y"] = far["x"], max(6.0, far["y"] - BOSS_R)
        key(b, True)
        if record:
            rec["dashes"].append([round(t, 1), b["k"], round(x0, 1), round(y0, 1), round(b["x"], 1), round(b["y"], 1), far["i"]])
        b["target"] = far["i"]
        if amount > 0:  # a da Ave só a leva ao alvo (sem o número zero na reprise)
            strike(b["k"], "arrancada", [far], amount)

    def stun_boss(b: dict, secs: float) -> None:
        """O irmão atordoado (a Investida): não anda nem bate. O teto e o retorno decrescente da arena (`petarena.CAPS`, `DR_K`):
        dois tanques não o prendem para sempre."""
        calm = b.get("calm")
        if calm and t < calm[0]:
            secs *= petarena.DR_K ** calm[1]
        until = max(t + min(secs, petarena.CAPS["stun"]), b.get("stun", 0.0))
        log["chefão atordoado"] += until - max(t, b.get("stun", 0.0))  # só o tempo novo
        b["stun"] = until
        b["calm"] = (until + petarena.DR_WIN, calm[1] + 1 if calm and t < calm[0] else 1)

    def blast(p: dict, x: float, y: float, size: float, radius: float, k: float) -> int:
        """Um estouro de `p` no ponto (o Meteoro, o Avatar, o Leque fora do alvo): os irmãos e as crias no raio. Devolve quantos."""
        n = 0
        for b in alive():
            if math.hypot(b["x"] - x, b["y"] - y) <= radius + BOSS_R and not gone(b, p):
                felt = power_damage(b, size, petarena.edge(p, b), guard(b, p)) * gate("power", p, b)
                if felt > 0:
                    p["threat"] += bro_hurt(b, felt, p)
                    n += 1
                if moment_on(b):
                    power_in(b, p)
        for s_ in S:
            if s_["down"] is None and math.hypot(s_["x"] - x, s_["y"] - y) <= radius + BROOD_R:
                s_["hp"] -= p["splash0"] * k
                n += 1
                if s_["hp"] <= 0:
                    s_["down"] = t
                    log["crias na área"] += 1
        return n

    def skill_use(p: dict, g: dict, gain_: float) -> bool | str:
        """A habilidade sai no Automático: pronta (a garra, a recarga, sem modo aberto) e na ocasião dela neste campo (a tabela
        `petskills.FIELDS`). Devolve se ela tomou o lugar do ataque deste passo, ou "modo" (o modo abriu e o ataque segue, já sem a
        garra dele, que entrou aqui)."""
        sk = p["skill"]
        key_ = sk["key"]
        if t < p["sk_ready"] or p["hits"] + gain_ < sk["garra"] - 1e-9 or (p["sk_mode"] and t < p["sk_until"]):
            return False
        if key_ == "furia" and not (p["sk_tgt"] == g["k"] and p["sk_hits"] >= sk["hits"] and p["hits"] >= sk["spend"]):
            return False
        if key_ == "leque" and len([b for b in alive() if dist(b, p) - BOSS_R <= p["reach"] * 1.3]) \
                + len([s_ for s_ in S if s_["down"] is None and dist(s_, p) - BROOD_R <= p["reach"] * 1.3]) < 2:
            return False  # um alvo só: o Leque espera os espalhados (as crias, os irmãos)
        if key_ == "cambalhota" and not any(b["target"] == p["i"] and dist(b, p) - BOSS_R <= b["kit"]["reach"] for b in alive()):
            return False  # ninguém colado nele
        if key_ == "brado" and not any(b["target"] is not None and b["target"] != p["i"] and dist(b, p) - BOSS_R <= sk["reach"] for b in alive()):
            return False  # nenhum amigo apanhando perto dele
        if key_ == "carapaca" and not any(b["target"] == p["i"] for b in alive()):
            return False  # ninguém vindo nele
        p["hits"] += gain_  # o ataque vira a habilidade: a garra dele entra antes de ela gastar
        p["hits"] -= sk["garra"]
        if model:  # o mesmo teto de dois poderes do ataque (o I12): o que passa vira a sobra, e não garra guardada
            p["lost"] = p.get("lost", 0.0) + petskills.overflow(p, petskills.ceiling(p, p["every"]), p["every"], "hits")
        if record:
            petpower.record_charge(charge_tracks[p["i"]], t, p["hits"], p["every"], p["hits"] + sk["garra"])
        p["sk_ready"] = t + sk["cd"]
        log["hab:" + key_] += 1
        if key_ in petskills.MODES:
            p["sk_mode"], p["sk_until"] = key_, t + sk["dur"]
            open_modes[p["i"]] = [round(t, 1), p["i"], key_, 0]
            skill_log.append(open_modes[p["i"]])
            return "modo"
        if key_ == "tiro":
            p["sk_sure"] = True
            p["cd"] = max(p["cd"], sk["aim"])
            return True
        if key_ == "cambalhota":  # salta para longe do irmão que o alcança, e o golpe seguinte crita
            near = min((b for b in alive() if b["target"] == p["i"]), key=lambda b: dist(b, p))
            d = dist(near, p) or 1.0
            p["x"] = min(W - 2.0, max(2.0, p["x"] + (p["x"] - near["x"]) / d * sk["jump"]))
            p["y"] = min(H - 2.0, max(18.0, p["y"] + (p["y"] - near["y"]) / d * sk["jump"] * .5))
            key(p, True)
            p["sk_crit"] = True
            skill_log.append([round(t, 1), p["i"], key_, 1])
            return True
        if key_ == "meteoro":
            meteors.append([t + sk["delay"], p["i"], g["x"], g["y"]])
            return True
        if key_ == "investida":  # vira pedra, salta até o irmão e atordoa quem está em volta do ponto
            d = dist(p, g) or 1.0
            p["x"], p["y"] = g["x"] - (g["x"] - p["x"]) / d * (BOSS_R + SEP / 2), max(18.0, g["y"] - (g["y"] - p["y"]) / d * (BOSS_R + SEP / 2))
            key(p, True)
            p["tguard"] = (t + sk["guard_dur"], sk["guard"])
            got = 0
            for b in alive():
                if dist(b, g) <= sk["radius"] + BOSS_R and not gone(b, p):
                    blow_, open_ = p["dmg"] * sk["k"], gate("hit", p, b)
                    felt = blow_ * petarena.through(b["defense"], False, blow_) * (1 - guard(b, p)) * open_ * petarena.edge(p, b)
                    if felt > 0:
                        p["threat"] += bro_hurt(b, felt, p)
                    if open_ > 0:  # o imune ao elemento dele não sente o salto (o P2: a regra do golpe)
                        stun_boss(b, sk["stun"])
                        got += 1
            skill_log.append([round(t, 1), p["i"], key_, got])
            return True
        if key_ == "brado":  # chama os irmãos em volta para ele e segura mais nesse tempo
            pulled = [b for b in alive() if dist(b, p) - BOSS_R <= sk["reach"]]
            for b in pulled:
                b.update(target=p["i"], protector=p["i"], protect_until=t + sk["taunt"])
            p["tguard"] = (t + sk["taunt"], sk["guard"])
            skill_log.append([round(t, 1), p["i"], key_, len(pulled)])
            return True
        if key_ == "carapaca":
            p["shell"] = [t + sk["dur"], sk["cap"] * p["hp_max"], 0.0]
            p["shell_by"] = {}
            skill_log.append([round(t, 1), p["i"], key_, 0])
            return True
        return False

    def skill_tick() -> None:
        """O que a habilidade faz com o tempo: o Meteoro que cai, a Carapaça que devolve, o modo que acaba."""
        for m_ in [m_ for m_ in meteors if t >= m_[0] - 1e-6]:
            meteors.remove(m_)
            p = P[m_[1]]
            if p["down"] is not None or p["out"]:
                continue  # quem chamou caiu antes: o meteoro não cai
            sk = p["skill"]
            size = p["splash0"] * petpower.POWER_K * (sk["k"] + petskills.take_surplus(p))  # a sobra da garra: o Meteoro maior (o I12)
            n = blast(p, m_[2], m_[3], size, SPLASH_R * sk["radius"], sk["k"])
            skill_log.append([round(t, 1), p["i"], "meteoro", n, round(m_[2], 1), round(m_[3], 1)])  # e o ponto da queda (o desenho)
        for p in P:
            if not p.get("skill"):
                continue
            sh = p.get("shell")
            if sh and (t >= sh[0] or sh[2] >= sh[1]):  # a Carapaça acaba e devolve a cada irmão a parte dele, onde estiver
                p["shell"] = None
                by, p["shell_by"] = p["shell_by"], {}
                got = 0
                for k_, held in by.items():
                    b = next((x for x in alive() if x["k"] == k_), None)
                    if b is not None and p["down"] is None:
                        bro_hurt(b, held * petarena.shell_back(p), p)
                        got += 1
                skill_log.append([round(t, 1), p["i"], "carapaca", got, round(sh[2])])
            if p["sk_mode"] == "furia" and p["hits"] < p["skill"]["spend"]:
                p["sk_until"] = min(p["sk_until"], t)  # acabou a garra: a fúria acaba
            if p["sk_mode"] and t >= p["sk_until"]:
                p["sk_mode"] = None
                if (row := open_modes.pop(p["i"], None)) is not None:
                    row.append(round(p["sk_until"], 1))

    while t < length - 1e-9 and alive():
        t = round(t + DT, 6)
        step += 1
        if support.active:
            support.tick(t)
        while events and events[0][0] <= t + 1e-6:  # as ações ao vivo que chegaram neste segundo
            e = events.pop(0)
            if e[1] == "entra":
                p = P[e[2]]
                jr = random.Random(zlib.crc32(f"reuniao-entra:{salt}:{p['pet']}:{e[0]}".encode()))  # o sorteio dele, à parte
                p.update(out=False, down=None, hp=p["hp_max"], x=W / 2 + jr.uniform(-15, 15), y=H - 4.0, cd=jr.uniform(0, .8))
                if record:
                    key(p, True)
                    rec["joins"].append([round(t, 1), p["i"]])
            elif e[1] == "sai" and not P[e[2]]["out"]:
                p = P[e[2]]
                if support.active:
                    support.reset_life(p["i"])
                p.update(out=True, down=t if p["down"] is None else p["down"])
                if record:
                    key(p, True)
                    rec["leaves"].append([round(t, 1), p["i"]])
            elif e[1] == "ordem":
                command = e[2]
            elif e[1] == "foco":
                for p in P:
                    if p.get("user") == e[2]:
                        p["aim"], p["auto"] = (p.get("auto_k", p["aim"]) if e[4] else e[3]), bool(e[4])
                        if record:
                            rec["aims"].append([round(t, 1), p["i"], p["aim"]])
        for bm in alive():  # o momento de cada irmão: começa, ataca, acaba com a resposta ou no tempo, e deixa a janela
            mo, MO = bm["mo"], bm["MO"]
            if mo is None:
                continue
            if mo["until"] is None and t >= mo["next"] - 1e-6:
                mo.update(dict.fromkeys(END_COUNT.values(), 0), until=t + MO["len"], start=t, strike=t, pw={})
            if mo["until"] is not None:
                if MO.get("strike") and t >= mo["strike"] - 1e-6 and t < mo["until"] - 1e-6:  # no segundo em que acaba, não ataca de novo
                    mo["strike"] = t + MO["strike"]["each"]
                    mo_hit(MO["strike"], bm)
                end_ = MO.get("end") or {}
                answered = any(end_.get(k) and mo[c] >= end_[k] - 1e-9 for k, c in END_COUNT.items())
                if answered or t >= mo["until"] - 1e-6:
                    if not answered and MO.get("sting"):  # ninguém achou a resposta: o ferrão no fim
                        mo_hit(MO["sting"], bm)
                    win = MO.get("window") or (0.0, 0.0)
                    mo["window"], mo["wk"] = t + win[0], win[1]
                    log["momentos"] += 1
                    log["respondidos"] += answered
                    if record:
                        m_ = [round(mo["start"], 1), round(t, 1), "resposta" if answered else "tempo", round(t + win[0], 1)]
                        if event:
                            rec["moments"].append(m_)
                        else:  # na Reunião, com o irmão (a página desenha o momento no corpo dele: `moments_bro`)
                            rec["moments_bro"].append(m_ + [bm["k"]])
                    if answered and fresh():  # a cabeça cansou: exposta até perder um terço
                        head["opened"] = t
                        log["cabeça aberta"] += 1
                        if record:
                            rec["opened"] = round(t, 1)
                    if fresh():  # presa: o momento volta na hora, sem descanso
                        mo.update(until=None, next=t)
                    elif cap > 0 and bm["key"] in LORE_MOMENT:  # aberta: o momento dela é o golpe da lore de novo
                        mo.update(until=None, next=math.inf)
                    else:
                        mo.update(until=None, next=mo["start"] + petdefense.MOMENT_EVERY)
        if event and step % 5 == 0:
            cum.append([round(t, 1), round(B[0]["taken"] - B[0]["healed"], 3)])
        fz = fury()
        dmg_k, rate_k = FURY_DMG ** fz, FURY_RATE ** fz
        if skilled:
            skill_tick()
        # --- os bichinhos ---
        for p in P:
            if p["out"]:
                continue
            if p["down"] is not None:
                if t >= p.get("return_at", p["down"] + DOWN):
                    if support.active:
                        support.reset_life(p["i"])
                    p.update(down=None, hp=p["hp_max"], x=W / 2 + rng.uniform(-15, 15), y=H - 4.0, fx={}, push=0.0, venom=[])
                    if record:
                        key(p, True)
                        rec["ups"].append([round(t, 1), p["i"]])
                continue
            p["threat"] *= THREAT_FADE
            if p["venom"]:  # o veneno do ferrão: cada dose corre até o fim dela (a defesa e a guarda já contaram na picada)
                p["venom"] = [v for v in p["venom"] if t < v[0]]
                drip = sum(v[1] for v in p["venom"]) * DT
                if drip > 0:
                    poison(p, drip)
                    if p["down"] is not None:
                        continue
            if p["regen"] and on(p, "fome"):  # com a fome do Devorador, nada fecha: a cura que não entrou (para a régua)
                p["starved"] += min(p["hp_max"] - p["hp"], p["hp_max"] * p["regen"] * DT)
            elif p["regen"]:
                before = p["hp"]
                p["hp"] = min(p["hp_max"], p["hp"] + p["hp_max"] * p["regen"] * DT)
                p["healed"] += p["hp"] - before
            g = goal(p)
            if g is None:
                break
            if p.get("mind") and t >= p["think_at"] - 1e-6 and "kit" in g:  # a rede escolhe o jeito com o chefão (não com a cria)
                think(p, g)
            if p["push"]:  # empurrado pela onda: vai para trás, sem bater
                p["y"] = min(H - 2.0, p["y"] + PUSH * DT * 2)
                p["push"] = max(0.0, p["push"] - DT)
                key(p)
                continue
            if on(p, "stun") or on(p, "gulp"):  # atordoado, ou na boca do Sapo-rei
                key(p)
                continue
            i = p["i"]
            if support.active and p.get("aid_step") and not on(p, "root"):
                rescue = p.get("rescue")
                if rescue is None:
                    rescue = support.step(i, t, partners(i, rescue=True), [q["hp"] for q in P], max_hp)
                    p["rescue"] = rescue
                if rescue is not None:
                    q = P[rescue]
                    if q["down"] is None and not q["out"]:
                        gap = dist(p, q)
                        stride = min(gap, p["speed"] * DT * 2)
                        if gap > 0:
                            p["x"] += (q["x"] - p["x"]) / gap * stride
                            p["y"] += (q["y"] - p["y"]) / gap * stride
                        key(p, True)
                        if gap - stride > 2:
                            continue
                        if p.get("aid_front"):
                            for b in alive():
                                if b["target"] == rescue:
                                    b.update(protector=i, protect_until=t + 2)
                    p["rescue"] = None
                    continue
            edge_r = BOSS_R if "kit" in g else BROOD_R
            if not on(p, "root"):
                gap = dist(p, g) - edge_r
                want = p["reach"] * p["pref"]
                stride = p["speed"] * (1 - (SLOW if on(p, "slow") else 0.0)) * DT
                if gap > want or gap < want * .6:
                    d = max(1e-6, dist(p, g))
                    sign = 1 if gap > want else -1
                    p["x"] += (g["x"] - p["x"]) / d * min(stride, abs(gap - want)) * sign
                    p["y"] += (g["y"] - p["y"]) / d * min(stride, abs(gap - want)) * sign
                for q in P:  # ninguém em cima do outro
                    if q is not p and q["down"] is None:
                        d = dist(p, q)
                        if d < SEP:
                            p["x"] += (p["x"] - q["x"]) / max(d, .1) * (SEP - d) * .3
                            p["y"] += (p["y"] - q["y"]) / max(d, .1) * (SEP - d) * .3
                p["x"], p["y"] = min(W - 2.0, max(2.0, p["x"])), min(H - 2.0, max(18.0, p["y"]))
            key(p)
            p["cd"] -= DT
            gap = dist(p, g) - edge_r
            if p["cd"] > 0:
                continue
            if gap > p["reach"] or on(p, "disarm") or ("kit" in g and gone(g, p)):  # pronto, sem bater: não guarda golpe (o mesmo
                # ritmo da arena, 10/12/2026); nem em quem saiu de cena, sem outro alvo (o golpe não sai, e a garra não sobe)
                p["cd"] = 0.0
                continue
            sk = p.get("skill")
            mode = p["sk_mode"] if sk and t < p["sk_until"] else None
            fury_rate = sk["rate"] if mode == "furia" else 1.0  # a Fúria bate mais rápido
            p["cd"] += 1 / (p["rate"] * fury_rate) * (p.get("chill_k", 1.0) if on(p, "chill") else 1.0) * (p.get("frost_k", 1.0) if on(p, "frost") else 1.0)  # o enrosco: o golpe tantas vezes mais devagar
            if mode == "furia" and p["sk_tgt"] != g.get("k"):  # trocou de alvo: a fúria acaba
                p["sk_until"], mode = t, None
            sure = bool(sk) and p["sk_sure"]
            # o poder toma o lugar do golpe, como na arena e na defesa (o pacote 1 do motor único, 15/12/2026): o ataque que acerta
            # enche a garra, e o que a completa solta o poder no lugar do golpe (antes, o poder somava ao golpe que acertou). O golpe
            # que erra na tinta do Kraken carrega o poder (o `INK_GARRA` do cerco, 08/12/2026): a tinta tira o golpe, e o poder e o
            # combo não erram. O erro de sempre (a mira, a distância) e a cegueira dos outros seguem sem carregar (na arena e no
            # cerco, carregam: a diferença fica para o dono, medida em docs/bichinho-motor-unico.md, o item 24)
            gain0 = 0.0 if has_dome and support.holding(i, t) else p.get("gain", 1.0)
            used = sk and "kit" in g and skill_use(p, g, gain0)  # a habilidade (a v2) toma o lugar do ataque, com a garra dele
            if used is True:
                continue
            if used == "modo":
                gain0, mode = 0.0, p["sk_mode"]
            ready = p["hits"] + gain0 >= p["every"] - 1e-9  # se este ataque, acertando, solta o poder
            deflected = False
            if i in medics and not ready:  # a cura do Suporte é o golpe dele: o poder, quando vem, toma o lugar dela
                hp = [q["hp"] for q in P]
                # A fome do Devorador também bloqueia a cura que vem de outro bichinho.
                healable = [j for j in partners(i) if not on(P[j], "fome")]
                deflected = support.basic(i, t, healable, hp, max_hp, p["dmg"], cleanse, relay)
                if deflected:
                    for j in healable:
                        if hp[j] != P[j]["hp"]:
                            P[j]["hp"] = hp[j]
                            key(P[j], True)
            # o acerto da arena (`petarena.aim`, o pacote 1): a destreza contra a velocidade do chefão (`BOSS_VEL`), e de longe erra
            # mais, da metade do alcance até a ponta (até a borda dele). Antes, o erro de longe ia ao dobro e multiplicava
            roll, aim_ = rng.random(), petarena.aim(p["dex"], BOSS_VEL, gap, p["reach"])
            inked = on(p, "blind") and p.get("blind_garra")
            if sure:
                roll = 0.0  # o Tiro certeiro não erra
            if not deflected and roll > aim_ * (p.get("blind_k", .5) if on(p, "blind") and not inked else 1.0):
                if sk:
                    p["sk_hits"] = 0  # o erro quebra a sequência da Fúria
                log["errou"] += 1
                if record:  # o erro, para a cena (o sopro do golpe que passou longe): não muda a luta
                    rec["shots"].append([round(t, 1), p["i"], g["k"] if "kit" in g else 10 + g["j"], 3, 0])
                continue
            missed = deflected or inked and roll > aim_ * p.get("blind_k", .5)  # errou na tinta
            gain = gain0
            if gain and p.get("aid_share"):
                friends = partners(i)
                charges = [q["hits"] for q in P]
                gain = support.share(i, gain, friends, charges, capacity)
                for j in friends:
                    if charges[j] != P[j]["hits"]:
                        P[j]["hits"] = charges[j]
                        if record:
                            petpower.record_charge(charge_tracks[j], t, charges[j], capacity[j])
            p["hits"] += gain  # a garra no ritmo do centro (`petpower.GARRA_CENTRO`): a sobra fica para o próximo
            pk, solo = 1.0, False  # o tamanho do poder deste ataque, em poderes; `solo`: sem combo (o estouro do Avatar)
            if model:  # a garra da v2 (o I12): o teto de dois poderes, e o que passa vira a sobra do próximo estouro
                p["lost"] = p.get("lost", 0.0) + petskills.overflow(p, petskills.ceiling(p, p["every"]), p["every"], "hits")
            waiting = bool(sk) and petskills.holds_power(p, t)
            charged = p["hits"]
            power = charged >= p["every"] - 1e-9 and not waiting
            if power:
                p["hits"] = max(0.0, charged - p["every"])
                if model == 1 and p["hits"] >= p["every"] - 1e-9:  # o poder sai pela garra: o segundo no mesmo ataque (o teto é de dois)
                    p["hits"] -= p["every"]
                    pk = 2.0
            if sk and "kit" in g:
                # todo erro quebra a sequência da Fúria, de onde vier (o dono, 21/12/2026: "as regras sempre devemos priorizar
                # ser uniformes"): o golpe que erra na tinta e o que atravessa quem sumiu no escuro zeram a contagem como o erro
                # de sempre, e a Fúria aberta segue (o erro de sempre também não a encerra). O poder que sai no lugar do golpe
                # acerta (a tinta e o escuro não o seguram) e conta. Em quem saiu de cena (`gone`) ninguém bate
                if not power and (missed and not deflected or dark(g)):
                    p["sk_hits"] = 0
                else:
                    p["sk_hits"], p["sk_tgt"] = (p["sk_hits"] + 1, g["k"]) if p["sk_tgt"] == g["k"] else (1, g["k"])
            if mode == "furia":  # a Fúria: cada golpe gasta a garra, e o poder não sai
                p["hits"] = max(0.0, p["hits"] - sk["spend"])
            elif mode == "avatar" and not missed:  # o Avatar: o golpe vira um estouro do elemento, e o poder espera
                power, solo = True, True
                pk = max(sk["k"], sk.get("floor", 0.0) * gain / p["every"])
            elif mode == "leque" and power:
                pk *= sk["k"]
            if record:
                petpower.record_charge(charge_tracks[p["i"]], t, p["hits"], p["every"], charged if power else None)
            if power and i in casters:
                down = sorted((j for j, q in enumerate(P) if j != i and q["down"] is not None and not q["out"]
                               and q.get("return_at", 0) > t), key=lambda j: -P[j]["return_at"]) if p.get("aid_call") else ()
                friends = partners(i) if support.aid_due(i) else ()
                if support.cast(i, t, friends, p["splash"], p["element"], down, advance):
                    continue  # o poder virou a ajuda do Suporte: o ataque foi ela (como na arena)
            if deflected and not power:
                continue
            if missed and not deflected:
                log["errou na tinta"] += 1
                if record:
                    rec["shots"].append([round(t, 1), p["i"], g["k"] if "kit" in g else 10 + g["j"], 3, 0])
                if not power:
                    continue
            blow = not power and not missed  # o golpe: o poder, quando sai, toma o lugar dele
            crit = blow and ((sk and (sure or p["sk_crit"])) or rng.random() < p["crit"])
            if sk and blow:
                p["sk_crit"] = False
            luck = rng.uniform(*petarena.LUCK) if blow else 1.0  # a sorte no dano do golpe, a da arena (o pacote 1)
            if "kit" not in g:  # a cria: o golpe e o poder nela, e o poder pega as outras em volta
                soak = next((b_["tune"].get("soak", 1.0) for b_ in B if b_["k"] == g["of"]), 1.0)  # o golpe afunda na gosma (`soak`)
                mother = next((b_ for b_ in B if b_["k"] == g["of"]), None)
                if power and mother is not None and moment_on(mother):
                    power_in(mother, p)  # o poder em área que limpa a ninhada conta para abrir a mãe (a resposta do arcano)
                basic = p["dmg"] * (petarena.CRIT_K + p["critdmg"] if crit else 1.0) * luck * soak if blow else 0.0
                if basic and (support.openings or p.get("aid_open")):
                    basic = support.hit(i, ("cria", g["j"]), t, basic, partners(i))
                amount = basic + (p["splash"] * pk if power else 0.0)
                for s in S:
                    if s["down"] is None and (s is g or (power and dist(s, g) <= SPLASH_R)):
                        s["hp"] -= amount if s is g else p["splash"]
                        if s["hp"] <= 0:
                            s["down"] = t
                            log["crias no golpe" if s is g else "crias na área"] += 1
                            if record:
                                key(s, True)
                if record:
                    rec["shots"].append([round(t, 1), p["i"], 10 + g["j"], 2 if power else 1 if crit else 0, round(amount)])
                continue
            # a roda da arena, com o segundo elemento (o pacote 1, 15/12/2026; antes, só o primeiro). A roda é a dos bichinhos (1,08 e
            # 0,93), e não a dos monstrinhos da defesa: o chefão sente o elemento como um bichinho (a exceção com nome é o monstrinho)
            edge = petarena.edge(p, g)
            basic = 0.0 if dark(g) or not blow else p["dmg"] * (petarena.CRIT_K + p["critdmg"] if crit else 1.0) * luck  # no escuro, só o poder e o combo acertam
            # a guarda do chefão, que pode valer só na janela do poder dele (o terceiro número de `DEFENSE`, a guarda fora dela;
            # no Kraken, a janela é a tinta: o manto que o golpe não acha é para quem está nela)
            gd = guard(g, p)
            # o crítico que atravessa (o lendário, a Ponta da Lança; a conta da arena, 15/12/2026): a defesa e a guarda seguram menos
            pierce = min(1.0, p.get("pierce", 0.0)) if crit else 0.0
            basic *= petarena.through(g["defense"] * (1 - pierce), False, basic) * (1 - gd * (1 - pierce))  # a defesa e a guarda do chefão, a conta da arena
            basic *= gate("hit", p, g, crit)
            if sk and blow:
                if sure:  # o Tiro certeiro
                    basic *= sk["k"]
                    p["sk_sure"] = False
                    skill_log.append([round(t, 1), p["i"], "tiro", 1])
                elif mode == "furia":
                    basic *= sk["k"]
            if basic > 0 and moment_on(g) and p.get("disrupt"):
                g["mo"]["firm"] += p["disrupt"]  # o Golpe firme de perto (a resposta do golpe), pela chance dele
            amount, kind = basic * edge, 1 if crit else 0
            if amount and (support.openings or p.get("aid_open")):
                amount = support.hit(i, ("irmao", g["k"]), t, amount, partners(i))
            if power:  # o poder (com a força do estouro da arena e o Eco do arcano), e o combo com o de outro bichinho no mesmo irmão
                size = (p["splash"] * pk + (petskills.take_surplus(p, True) * p["splash0"] if model else 0.0)) * petpower.POWER_K \
                    * (ECHO_K if p.get("echo") and kit_rng.random() < p["echo"] else 1.0)
                splash = power_damage(g, size, edge, gd)
                mate = None if solo else next((x for x in reversed(powers) if x[1] == g["k"] and x[2] != p["i"] and t - x[0] <= PET_COMBO[0]), None)
                if mate and combo_rng.random() >= petpower.COMBO_CHANCE:  # o combo dos bichinhos sai às vezes, como na defesa
                    mate = None
                kind = 2
                if moment_on(g):
                    power_in(g, p)
                if mate:
                    ck = petpower.key(p["element"], mate[3])
                    if g["tune"].get("seam"):  # o Golem: só a rachadura entra, e o combo a abre (a guarda não o segura)
                        splash = size * edge * petarena.through(g["defense"], True, size)
                        log["rachaduras"] += 1
                        if record:
                            rec["cracks"].append([round(t, 1), g["k"], p["i"]])
                    splash *= PET_COMBO[1] * petdefense.weakness(g["element"], ck, 1 if event else 3 if len(alive()) == 1 else 1)
                    splash *= gate("combo", p, g, combo=ck)
                    if moment_on(g):
                        g["mo"]["combos"] += 1
                    p["combos"].append((ck, P[mate[2]]["pet"]))
                    P[mate[2]]["combos"].append((ck, p["pet"]))
                    log["combos"] += 1
                    kind = 5
                else:
                    splash *= gate("power", p, g)
                powers.append((t, g["k"], p["i"], p["element"]))
                amount += splash
                # o poder ou o combo a espanta da refeição: ela não come. Só enquanto a refeição dura: no passo em que ela acaba, os
                # golpes vêm antes do fim (`meal_end`), e o poder desse passo espantava uma refeição já comida (11/12/2026)
                if g["meal"] is not None and splash > 0 and t < g["meal"]["until"] - 1e-6:
                    log["espantada"] += 1
                    log["comida perdida"] += g["meal"]["gain"]
                    if record:
                        rec["scares"].append([round(t, 1), g["k"], p["i"], round(g["meal"]["gain"], 3)])
                        rec["meals"].append([round(g["meal"]["start"], 1), g["k"], round(t, 1), "espantada"])
                    g["meal"] = None
                for s in S:  # o poder em área limpa a ninhada em volta do alvo
                    if s["down"] is None and dist(s, g) <= SPLASH_R + BOSS_R:
                        s["hp"] -= p["splash"]
                        if s["hp"] <= 0:
                            s["down"] = t
                            log["crias na área"] += 1
                            if record:
                                key(s, True)
                if p["spell_heal"]:
                    gain = min(p["hp_max"] - p["hp"], splash * p["spell_heal"])
                    if on(p, "fome"):
                        p["starved"] += gain
                    else:
                        p["hp"] += gain
                        p["healed"] += gain
            if amount > 0 and moment_on(g) and (g["MO"].get("end") or {}).get("pass") and beats(p, g):
                g["mo"]["passes"] += 1  # quem vence o elemento dele acha o irmão, no golpe ou no poder (o poder toma o lugar do golpe)
            felt_ = bro_hurt(g, amount, p) if amount > 0 else 0.0
            area_damage = 0.0
            if power:
                # O mesmo estouro alcança os irmãos vizinhos. Cada um sente o poder pela própria defesa.
                for b in alive():
                    if b is g or dist(b, g) > SPLASH_R * (sk["radius"] if mode == "avatar" else 1.0) + BOSS_R:
                        continue
                    edge_b = petarena.edge(p, b)
                    nearby = power_damage(b, size, edge_b, guard(b, p)) * gate("power", p, b)
                    if nearby > 0:
                        area_damage += bro_hurt(b, nearby, p)
                if mode == "leque":  # o Leque: o mesmo poder (já menor) em mais alvos ao alcance, os irmãos e depois as crias
                    others = sorted((b for b in alive() if b is not g and dist(b, p) - BOSS_R <= p["reach"] * 1.3),
                                    key=lambda b: (dist(b, p), b["k"]))[:sk["targets"] - 1]
                    for b in others:
                        nearby = power_damage(b, size, petarena.edge(p, b), guard(b, p)) * gate("power", p, b)
                        if nearby > 0:
                            area_damage += bro_hurt(b, nearby, p)
                    brood = sorted((s_ for s_ in S if s_["down"] is None and dist(s_, p) - BROOD_R <= p["reach"] * 1.3),
                                   key=lambda s_: (dist(s_, p), s_["j"]))[:sk["targets"] - 1 - len(others)]
                    for s_ in brood:
                        s_["hp"] -= p["splash"] * pk
                        if s_["hp"] <= 0:
                            s_["down"] = t
                            log["crias na área"] += 1
                    skill_log.append([round(t, 1), p["i"], "leque", 1 + len(others) + len(brood)])
            if amount <= 0:
                log["no escuro"] += 1
                if area_damage <= 0:
                    if record:  # o golpe comum que atravessa quem sumiu no escuro, para a cena
                        rec["shots"].append([round(t, 1), p["i"], g["k"], 6, 0])
                    continue
            if not power and basic > 0 and g["down"] is None:
                if p.get("double") and kit_rng.random() < p["double"]:  # o Duplo: o golpe sai de novo
                    again = bro_hurt(g, basic * edge, p)
                    felt_ += again
                    if record:
                        rec["shots"].append([round(t, 1), p["i"], g["k"], kind, round(again)])
                if p.get("bleed"):  # a Sangria: a ferida sangra `BLEED_TIME` segundos (vale a mais forte)
                    rate_ = basic * edge * p["bleed"] / petarena.BLEED_TIME
                    if not g["bleed"] or t >= g["bleed"][0] or rate_ >= g["bleed"][1]:
                        g["bleed"] = (t + petarena.BLEED_TIME, rate_, p["i"])
            p["threat"] += felt_
            if p["lifesteal"] and amount > 0:
                gain = min(p["hp_max"] - p["hp"], felt_ * p["lifesteal"])
                if on(p, "fome"):
                    p["starved"] += gain
                else:
                    p["hp"] += gain
                    p["healed"] += gain
            if record:
                rec["shots"].append([round(t, 1), p["i"], g["k"], kind, round(felt_)])
        powers = [x for x in powers if t - x[0] <= PET_COMBO[0]]
        up = [p for p in P if p["down"] is None and not p["out"] and not on(p, "gulp")]  # quem está na boca do Sapo-rei não está ao alcance
        # --- as crias ---
        if any(s["down"] is None for s in S):
            log["ninhada de pé"] += DT
        for s in S:
            if s["down"] is not None or not up:
                continue
            tgt = min(up, key=lambda p: dist(p, s))
            d = dist(s, tgt)
            if d > BROOD["reach"]:
                s["x"] += (tgt["x"] - s["x"]) / d * BROOD["speed"] * DT
                s["y"] += (tgt["y"] - s["y"]) / d * BROOD["speed"] * DT
            key(s)
            s["cd"] -= DT
            if s["cd"] <= 0 and d <= BROOD["reach"] + 1:
                s["cd"] = BROOD["every"]
                strike(10 + s["j"], "cria", [tgt], BROOD["hit"] * mid * dmg_k)
        # --- os irmãos ---
        for b in alive():  # a refeição da Sombra que chegou ao fim
            if b["meal"] is not None and t >= b["meal"]["until"] - 1e-6:
                meal_end(b)
        for b in alive():  # a ferida da Sangria sangra (o dano conta para quem cortou)
            if b["bleed"] and t < b["bleed"][0]:
                src = P[b["bleed"][2]]
                bled = bro_hurt(b, b["bleed"][1] * DT, src)
                b["bled"] += bled
                if record and (b["bled"] >= 1 and round(t / DT) % 5 == 0):
                    rec["shots"].append([round(t, 1), src["i"], b["k"], 4, round(b["bled"])])
                    b["bled"] = 0.0
        for b in alive():
            if support.active:
                up = [p for p in up if p["down"] is None]
            if not up:
                break
            kit = b["kit"]
            if b.get("stun", 0.0) > t:  # atordoado pela Investida (a v2): não anda, não bate e o golpe da lore espera
                continue
            bdmg, brate = (dmg_k * FURY_HIT ** fz, rate_k) if b["role"] == "golpe" else (dmg_k, rate_k)  # a fúria do Golpe
            if b["role"] == "escudo":  # o tanque chama quem está no Automático
                b["taunt"] -= DT
                if b["taunt"] <= 0:
                    b["taunt"] = TAUNT_EVERY
                    pulled = [p for p in up if p["auto"] and dist(p, b) <= TAUNT_R]
                    for p in pulled:
                        p["pulled"] = t + TAUNT_FOR
                        p["pulls"] += 1
                    log["puxados"] += len(pulled)
                    if record and pulled:
                        rec["taunts"].append([round(t, 1), b["k"], [p["i"] for p in pulled], round(t + TAUNT_FOR, 1)])
            if b["role"] == "cura" or (event and "curandeiro" in (aff.get("keys") or [])):  # o Curandeiro fecha as feridas, à vista
                b["heal"] -= DT
                if b["heal"] <= 0:
                    b["heal"] = HEAL_EVERY
                    near = [x for x in alive() if dist(x, b) <= HEAL_R]
                    low = min(near, key=lambda x: x["hp"])  # o mais ferido; nele mesmo, a cura sai pela metade
                    self_k = (1.0 if event and "curandeiro" in (aff.get("keys") or []) else HEAL_SELF) if low is b else 1.0  # com o Curandeiro da semana, inteiro nele mesmo
                    # o Kraken se refaz (o braço cresce de novo), sem a fúria: a dureza dele, com a escala de cada contexto (sozinho,
                    # no evento, no covil e na Rainha; e na Reunião, onde a dureza do trio é a do `HP_UNIT`)
                    mend = low["tune"].get("mend") if low is b else None  # o mesmo em todo contexto (09/12/2026, o dono)
                    gain = sum(x["wound"] for x in near) * HEAL_K * (HEAL_SELF * mend if mend else FURY_HEAL ** fz * self_k)
                    gain = gain if event else min(HP - low["hp"], gain)
                    for x in near:
                        x["wound"] = 0.0
                    if gain > 0:
                        low["hp"] += gain
                        low["healed"] += gain
                        log[f"cura:{low['role']}"] += gain
                        if record:
                            rec["heals"].append([round(t, 1), b["k"], low["k"], round(gain, 3)])
            # o andar: o tanque vai no alvo, o Curandeiro fica atrás, o Golpe caça quem está mais longe
            tgt = P[b["target"]] if b["target"] is not None and P[b["target"]]["down"] is None else None
            if kit["move"] == "hunt" or tgt is None:
                taunters = [p for p in up if p["taunt"] and dist(p, b) <= kit["reach"] * petarena.TAUNT_REACH + BOSS_R]
                if taunters:
                    tgt = max(taunters, key=lambda p: (p["taunt"], -p["i"]))
                elif kit["move"] == "hunt":  # quem mais bateu nos irmãos agora há pouco (a ameaça)
                    tgt = max(up, key=lambda p: (p["threat"], -p["i"]))
                else:
                    tgt = min(up, key=lambda p: dist(p, b))
                b["target"] = tgt["i"]
            if b.get("protect_until", 0) > t and P[b["protector"]] in up:
                tgt = P[b["protector"]]
                b["target"] = tgt["i"]
            d = dist(b, tgt) - BOSS_R
            stride = kit["speed"] * DT * (FURY_STEP if fz else 1.0) * b["tune"].get("stride", 1.0)  # o Sapo-rei não sai do lugar
            if d > kit["reach"] * (.9 if kit["move"] == "back" else .8):  # vai até alcançar
                b["x"] += (tgt["x"] - b["x"]) / max(1e-6, d + BOSS_R) * stride
                b["y"] += (tgt["y"] - b["y"]) / max(1e-6, d + BOSS_R) * stride
            elif kit["move"] == "back" and d < kit["reach"] * .6:  # o Curandeiro fica na ponta do alcance, longe de quem chega
                b["x"] -= (tgt["x"] - b["x"]) / max(1e-6, d + BOSS_R) * stride
                b["y"] -= (tgt["y"] - b["y"]) / max(1e-6, d + BOSS_R) * stride
            # o golpe de sempre
            b["cd"] -= DT
            if b["cd"] <= 0:
                b["cd"] = kit["atk"][0] * brate
                hurt_k = kit["atk"][1] * mid * bdmg * b["tune"].get("atk", 1.0)  # o golpe de sempre dele (o Devorador: a boca carrega a pressão)
                if not kit["atk"][2]:
                    if dist(b, tgt) - BOSS_R <= kit["reach"]:
                        strike(b["k"], "golpe", [tgt], hurt_k)
                else:
                    hit_ = [p for p in up if dist(b, p) - BOSS_R <= kit["atk"][2]]
                    mud = b["tune"].get("mud")  # a lama do Sapo-rei: a onda dele segura os passos (`mud`: os segundos)
                    strike(b["k"], "onda", hit_, hurt_k, "mud" if mud else None, mud or 0.0)
                    for p in hit_:  # os espinhos devolvem um pouco
                        if p["thorns"] and p["down"] is None:
                            bro_hurt(b, p["thorns"] * hurt_k * .1, p)
            # o golpe dele (a lore) e a arrancada do Golpe
            b["big"] -= DT
            if b["big"] <= 0:
                sk = b["sk"]
                b["big"] = (sk["every"] * brate * (FURY_POWER ** fz if b["role"] == "golpe" else 1.0) * (b["quick"] if sk["fx"] == "dash" else 1.0)
                            * b["tune"].get("fury", 1.0) ** fz)  # a fúria potencializa o tipo: o golpe da lore dele sai mais vezes
                live_up = [p for p in up if p["down"] is None]
                # o Golpe firme (como no cerco e na arena): quem bate nele e alcança quebra a concentração, e o golpe sai pela metade
                firm = [p for p in live_up if p.get("disrupt") and goal(p) is b and dist(p, b) - BOSS_R <= p["reach"]]
                cut = max(firm, key=lambda p: (p["disrupt"], -p["i"])) if firm else None
                broke = cut is not None and kit_rng.random() < cut["disrupt"]
                if broke:
                    log["interrompido"] += 1
                    if record:
                        rec["fx"].append([round(t, 1), cut["i"], "disrupt", round(t + .4, 1)])
                bdmg_big = bdmg * (FIRM_K if broke else 1.0)
                if sk["fx"] == "dash" and live_up:
                    dash(b, live_up, sk["k"] * mid * bdmg_big)
                elif sk["fx"] == "hide":
                    b["hide"] = t + sk["secs"]
                    if record:
                        rec["hides"].append([round(t, 1), b["k"], round(t + sk["secs"], 1)])
                    if sk.get("bite") and live_up:  # o Devorador: no escuro, a boca morde quem mais ameaça e deixa a fome
                        tgt = max(live_up, key=lambda p: (p["threat"], p["dmg"] * p["rate"], -p["i"]))
                        before_ = tgt["taken"]
                        strike(b["k"], b["skill"], [tgt], sk["bite"] * tgt["hp_max"] * bdmg_big, sk["bite_fx"], sk["bite_secs"])
                        # o roubo de vida da boca (o dono, 09/12/2026: "isso ajuda ele a ser um atacante único"): o pedaço que
                        # ele arranca vira vida dele, `drain` segundos do dano que a sala tira dele pela mordida inteira (a régua
                        # da comida da Sombra), na parte que pegou. O mesmo em todo contexto; na Reunião, até a vida cheia
                        got = (tgt["taken"] - before_) / max(sk["bite"] * tgt["hp_max"] * bdmg_big, 1e-9)
                        if sk.get("drain") and got > 0:
                            gain = sk["drain"] * min(1.0, got) * b["taken"] / max(t, DT)
                            gain = gain if event else min(HP - b["hp"], gain)
                            b["hp"] += gain
                            b["healed"] += gain
                            if record and gain > 0:
                                rec["heals"].append([round(t, 1), b["k"], b["k"], round(gain, 3)])
                elif sk["fx"] == "brood":
                    born = []
                    for _ in range(min(3, BROOD["max"] - sum(1 for s in S if s["down"] is None))):
                        s = {"j": len(S), "of": b["k"], "x": b["x"] + rng.uniform(-8, 8), "y": b["y"] + 8 + rng.uniform(0, 6),
                             "hp": BROOD["hp"] * room_dps, "top": BROOD["hp"] * room_dps, "cd": 1.0, "down": None, "born": t}
                        s["keys"] = [[round(t, 1), round(s["x"], 1), round(s["y"], 1), 1.0]]
                        S.append(s)
                        born.append(s["j"])
                    log["crias"] += len(born)
                    if record and born:
                        rec["broods"].append([round(t, 1), b["k"], born])
                elif sk["fx"] == "gelo" and live_up:  # as pontas de gelo: o primeiro atordoado, o pé de todos em volta no gelo
                    near = min(live_up, key=lambda p: (dist(p, b), p["i"]))
                    row_ = [p for p in live_up if dist(b, p) - BOSS_R <= sk["r"]] or [near]
                    strike(b["k"], b["skill"], row_, sk["k"] * mid * bdmg_big)
                    if sk.get("stun") and near["down"] is None:  # a ponta que estoura no primeiro: o pisão dele, num só
                        near["fx"]["stun"] = max(near["fx"].get("stun", 0.0), t + sk["stun"])
                        if record:
                            rec["fx"].append([round(t, 1), near["i"], "stun", round(t + sk["stun"], 1)])
                    for p in row_:
                        if p["down"] is None:  # o gelo no pé: o golpe mais devagar, à parte do enrosco (a Nevasca)
                            p["fx"]["frost"], p["frost_k"] = t + sk["secs"], sk["chill"]
                            if record:
                                rec["fx"].append([round(t, 1), p["i"], "frost", round(t + sk["secs"], 1)])
                    log["gelos"] += 1
                    log["gelados"] += len(row_)
                elif sk["r"]:
                    hit_ = [p for p in live_up if dist(b, p) - BOSS_R <= sk["r"]]
                    tune = b["tune"]
                    ink = tune.get("ink") if sk["fx"] == "blind" else None  # a tinta grossa (o Kraken): erra mais, por mais tempo
                    strike(b["k"], b["skill"], hit_, sk["k"] * mid * bdmg_big, sk["fx"], ink[1] if ink else sk["secs"])
                    if ink:
                        for p in hit_:
                            if p["down"] is None:
                                p["blind_k"], p["blind_garra"] = 1 - ink[0], True
                                if tune.get("grab"):  # e os braços prendem quem a tinta pegou, dentro dela, enquanto ela dura
                                    p["fx"]["root"] = t + ink[1]
                                    if record:
                                        rec["fx"].append([round(t, 1), p["i"], "grab", round(t + ink[1], 1)])
                    if tune.get("push"):  # o empurrão da onda: para fora do alcance, devagar na volta
                        for p in hit_:
                            if p["down"] is None:
                                p["push"], p["fx"]["slow"] = 1.0, t + 4.0
                                if tune.get("drag"):  # e volta enroscado: o golpe mais devagar
                                    p["fx"]["chill"], p["chill_k"] = t + tune["drag"][0], tune["drag"][1]
                                if record:
                                    rec["fx"].append([round(t, 1), p["i"], "push", round(t + 4.0, 1)])
                elif sk["fx"] == "raio" and live_up:  # o raio: cai em todos, e o grande deixa sem bater o mais frágil
                    big_ = min(live_up, key=lambda p: (p["hp_max"], p["i"]))
                    strike(b["k"], b["skill"], [p for p in live_up if p is not big_], sk["k"] * mid * bdmg_big)
                    before_ = big_["taken"]
                    strike(b["k"], b["skill"], [big_], sk["k"] * mid * bdmg_big)
                    if big_["down"] is None and (big_["taken"] - before_) >= sk["jolt"] * big_["hp_max"]:  # quem tem vida segura o choque
                        big_["fx"]["stun"] = t + sk["secs"]
                        if record:
                            rec["fx"].append([round(t, 1), big_["i"], "stun", round(t + sk["secs"], 1)])
                    log["raios"] += 1
                elif sk["fx"] == "veneno" and live_up:  # o ferrão: crava no mais colado e deixa a dose do veneno
                    near = min(live_up, key=lambda p: dist(p, b))
                    strike(b["k"], b["skill"], [near], sk["k"] * mid * bdmg_big, "disarm", sk["numb"])  # a picada deixa dormente
                    if near["down"] is None:
                        near["fx"]["veneno"] = t + sk["secs"]
                        if record:
                            rec["fx"].append([round(t, 1), near["i"], "veneno", round(t + sk["secs"], 1)])
                        # crava fundo em quem cola e raso em quem bate de longe: a dose inteira até `close[0]` de distância, e cai até
                        # `close[2]` dela em `close[1]` (quem fica na ponta do alcance)
                        near_, far_, floor_ = sk["close"]
                        gap = dist(near, b) - BOSS_R
                        dose = sk["venom"] * mid * bdmg_big * max(floor_, min(1.0, 1 - (1 - floor_) * (gap - near_) / (far_ - near_)))
                        dose *= boss_k * (1 - near["guard"]) * petarena.through(near["armor"], True, dose / max(1.0, near["hp_max"]) * 100)
                        near["venom"].append((t + sk["secs"], dose / sk["secs"]))
                        near["venom_of"] = b["k"]
                        log["picadas"] += 1
                elif sk.get("target") == "strong" and live_up:  # a língua: em quem provoca, senão no que mais ameaça
                    taunters = [p for p in live_up if p["taunt"]]
                    tgt = (max(taunters, key=lambda p: (p["taunt"], -p["i"])) if taunters
                           else max(live_up, key=lambda p: (p["threat"], p["dmg"] * p["rate"], -p["i"])))
                    strike(b["k"], b["skill"], [tgt], sk["k"] * mid * bdmg_big, sk["fx"], sk["secs"])
                elif live_up:
                    near = min(live_up, key=lambda p: dist(p, b))
                    # o fogo do Dragão: triplo em quem não provoca, em todo contexto (09/12/2026, o dono: o mesmo jeito)
                    bare = b["tune"].get("bare", 1.0) if not near["taunt"] else 1.0
                    strike(b["k"], b["skill"], [near], sk["k"] * mid * bdmg_big * bare, sk["fx"], sk["secs"])
                    if record and b["tune"].get("bare", 1.0) > 1:  # para a cena: o fogo triplo (ninguém provocava) ou o que o tanque segurou
                        rec["breaths"].append([round(t, 1), b["k"], near["i"], round(bare, 1)])
            if b["dash"] is not None:
                b["dash"] -= DT
                if b["dash"] <= 0:
                    b["dash"] = DASH[0] * brate * FURY_POWER ** fz * b["quick"]
                    live_up = [p for p in up if p["down"] is None]
                    if live_up:
                        dash(b, live_up, DASH[1] * mid * bdmg * b["sk"].get("dash", 1.0))  # a Ave: a arrancada a leva ao alvo, e quem bate é o raio
            b["x"], b["y"] = min(W - 4.0, max(4.0, b["x"])), min(H - 4.0, max(6.0, b["y"]))
            key(b)

        # --- o combo dos irmãos vizinhos: avisa e cai no bolo ---
        if tell and t >= tell[0]:
            _, cx, cy, force, pair, ck = tell
            hit_ = [p for p in P if p["down"] is None and not p["out"] and not on(p, "gulp") and math.hypot(p["x"] - cx, p["y"] - cy) <= PAIR_R]
            strike(-1, "combo", hit_, force, elements=tuple(next(b["element"] for b in B if b["k"] == k) for k in pair))
            log["no combo"] += len(hit_)
            tell = None
        pairs = [pr for pr in PAIRS if all(any(b["k"] == k for b in alive()) for k in pr)]
        if pairs and not tell:
            pair_cd -= DT
            if pair_cd <= 0:
                pair_cd = PAIR_EVERY * (.75 if fz else 1.0)
                up = [p for p in P if p["down"] is None and not p["out"] and not on(p, "gulp")]
                if up:
                    center = max(up, key=lambda p: (sum(1 for q in up if dist(p, q) <= PAIR_R), -p["i"]))
                    punch = sum(1 for b in alive() if b["kit"]["punch"])
                    pair = pairs[int(t // PAIR_EVERY) % len(pairs)]
                    els = [next(b["element"] for b in B if b["k"] == k) for k in pair]
                    ck = petpower.key(*els)
                    tell = (t + TELL, center["x"], center["y"], PAIR_K * mid * (1 + PUNCH_K * punch) * dmg_k, pair, ck)
                    if record:
                        rec["tells"].append([round(t, 1), round(t + TELL, 1), round(center["x"], 1), round(center["y"], 1), PAIR_R, list(pair), ck,
                                             petpower.combo(*els)["label"]])
                    for p in up:  # quem vê o aviso a tempo sai do raio
                        if math.hypot(p["x"] - center["x"], p["y"] - center["y"]) <= PAIR_R and not on(p, "stun") and not on(p, "root") \
                                and rng.random() < ESCAPE * min(1.0, p["speed"] / 10) * (1 - .5 * p["brave"]) * p.get("escape_k", 1.0):
                            p["x"] = min(W - 2.0, max(2.0, p["x"] + PAIR_R * (1 if p["x"] >= center["x"] else -1)))
                            key(p, True)
                            log["saiu do combo"] += 1

    def _net(b: dict) -> float:
        return max(0.0, 1 - b["healed"] / b["taken"]) if b["taken"] else 1.0

    for p in P:  # fecha o último trecho de cada um: a lição da rodada (`pet.learn_boss`)
        if p.get("mind"):
            p["dealt_sum"], p["taken_sum"] = sum(p["dealt"]), p["taken"]
            petmind.close(p, t)
    if record and skill_log:
        rec["skills"] = skill_log
    out = {"t": t, "mid": mid, "log": log, "command": command, "opened": head["opened"], "net": [1.0, 1.0, 1.0], "bros": B, "brood": [round((t if s["down"] is None else s["down"]) - s["born"], 1) for s in S],
           "pets": [{"pet": p["pet"], "dealt": p["dealt"], "falls": p["falls"], "taken": p["taken"], "took": p["took"], "held": p["held"], "healed": p["healed"], "starved": p["starved"],
                     "biggest": p["biggest"], "pulls": p["pulls"], "combos": p["combos"], "hp_max": p["hp_max"],
                     **({"mind": mind_out(p)} if p.get("mind") else {})} for p in P]}
    if support.active:
        for i, stats in enumerate(out["pets"]):
            stats["support"] = support.credit[i]
            if event and event.get("rupture"):
                stats["ally_healing"] = support.healing[i]
                stats["protection"] = support.protection[i]
        if record:
            rec["support"] = support.events
    for b in B:
        out["net"][b["k"]] = _net(b)
    if event:
        cum.append([round(t, 1), round(B[0]["taken"] - B[0]["healed"], 3)])
        out["cum"] = cum
    if record:
        for a in P + B + S:
            if not a["keys"] or a["keys"][-1][0] < t:
                key(a, True)
        # para a cena: o tamanho de um irmão, o alcance da blindagem e o do chamado (o raio dos golpes conta até a borda
        # dele); de cada irmão, o raio da onda e o do golpe da lore, e os pontos de vida por unidade de dano (`pts`: a cura
        # vira o mesmo número dos golpes)
        rec.update(free=True, time=round(t, 1), field=list(FIELD), mid=round(mid), boss_r=BOSS_R, guard_r=GUARD_R, taunt_r=TAUNT_R,
                   tracks=[p["keys"] for p in P], hp_max=[round(p["hp_max"]) for p in P], charge=charge_tracks,
                   bros=[{"k": b["k"], "role": b["role"], "key": b["key"], "skill": b["skill"], "skill_label": b["sk"]["label"], "down": False,
                          "wave_r": b["kit"]["atk"][2], "skill_r": b["sk"]["r"], "pts": b["pts"],
                          "track": b["keys"]} if b else {"k": x["k"], "role": x["role"], "key": x["key"], "down": True, "track": []}
                         for x in bros for b in [next((y for y in B if y["k"] == x["k"]), None)]],
                   brood=[{"j": s["j"], "of": s["of"], "born": round(s["born"], 1), "down": round(s["down"], 1) if s["down"] is not None else None,
                           "track": s["keys"]} for s in S])
        out["replay"] = rec
    return out


# --- o prêmio -------------------------------------------------------------------------------------

def egg_odds(floor: str = "raro") -> dict[str, float]:
    """A raridade do ovo de quem bate nos três: a tabela do gacha (`pet.odds(EGG_POOL)`), só do raro para cima. Com a Rainha
    caída (`floor` = `QUEEN_EGG_FROM`), a mesma tabela só do épico para cima: o lendário vai de ~3,4% para ~17%."""
    keep = ("raro", "epico", "lendario")
    keep = keep[keep.index(floor):]
    odds = {r: p for r, p in pet.odds(EGG_POOL).items() if r in keep}
    total = sum(odds.values())
    return {r: p / total for r, p in odds.items()}


def seen(con: sqlite3.Connection, rv: dict, user_id: int, ts: float) -> None:
    """Anota que a conta lutou numa rodada em `ts` (`seen`: os trechos [de, até]); é o que diz se ela estava em cada queda."""
    r = con.execute("SELECT seen FROM pet_reunion WHERE rslot = ? AND user_id = ?", (rv["rslot"], user_id)).fetchone()
    spans = json.loads(r["seen"]) if r and r["seen"] else []
    gap = SEEN_GAP * petdefense.LEVEL_TIME
    for span in spans:
        if span[0] - gap <= ts <= span[1] + gap:
            span[0], span[1] = min(span[0], ts), max(span[1], ts)
            break
    else:
        spans.append([ts, ts])
    spans = sorted(spans)[-SEEN_MAX:]
    con.execute("INSERT INTO pet_reunion(rslot, user_id, seen) VALUES (?, ?, ?) ON CONFLICT(rslot, user_id) DO UPDATE SET seen = excluded.seen",
                (rv["rslot"], user_id, json.dumps([[round(x, 1), round(y, 1)] for x, y in spans])))


def record_combat(con: sqlite3.Connection, rslot: int, user_id: int, round_stats: dict) -> None:
    """Acumula a rodada fechada para que o relatório sobreviva à limpeza das reprises."""
    row = con.execute("SELECT combat FROM pet_reunion WHERE rslot = ? AND user_id = ?", (rslot, user_id)).fetchone()
    previous = json.loads(row["combat"]) if row["combat"] else {}
    stats = {k: previous.get(k, 0) + round_stats[k] for k in ("taken", "healed", "combos", "falls")}
    for k in ("support", "held"):
        if round_stats.get(k) or previous.get(k):
            stats[k] = previous.get(k, 0.0) + round_stats.get(k, 0.0)
    if round_stats.get("parts") or previous.get("parts"):  # a participação, desde 21/12/2026: o dano, o que segurou e o que ajudou
        was, now_ = previous.get("parts") or {}, round_stats.get("parts") or {}
        stats["parts"] = {k: was.get(k, 0.0) + now_.get(k, 0.0) for k in ("dano", "segurou", "ajudou")}
    stats["pet"] = round_stats["pet"]
    con.execute("UPDATE pet_reunion SET combat = ? WHERE rslot = ? AND user_id = ?", (json.dumps(stats), rslot, user_id))


def contributions(con: sqlite3.Connection, rslot: int, user_id: int, queen: bool = False) -> list[dict]:
    """A parte de cada conta na Reunião (com `queen`, na Rainha dela, a fase 2). Nos registros antigos só há o dano creditado
    e os combos dele; na Rainha, também (o dano recebido, a cura e as quedas são dos três irmãos)."""
    slots = [queen_slot(rslot)] if queen else [slot_of(rslot, k) for k in range(len(ORDER))]
    players = {}
    for h in con.execute(f"SELECT user_id, pet_id, dmg, combos FROM pet_boss_hits WHERE slot IN ({','.join('?' * len(slots))}) ORDER BY slot", slots):
        player = players.setdefault(h["user_id"], {"pet": h["pet_id"], "damage": 0.0, "combos": 0})
        player["damage"] += h["dmg"]
        player["combos"] += h["combos"]
    for r in ([] if queen else con.execute("SELECT user_id, combat FROM pet_reunion WHERE rslot = ? AND combat IS NOT NULL", (rslot,))):
        players.setdefault(r["user_id"], {"damage": 0.0}).update(json.loads(r["combat"]))
    if user_id not in players:
        return []
    visible = feed.visible(con, auth.get_user(con, user_id))
    total = sum(p["damage"] for p in players.values())
    result = []
    for uid, player in sorted(players.items(), key=lambda entry: (-entry[1]["damage"], entry[0])):
        name = con.execute("SELECT name FROM pets WHERE id = ?", (player["pet"],)).fetchone() if uid in visible else None
        dmg = player["damage"]
        share = dmg / total if total else 0.0
        result.append({"name": name["name"] if name else None, "mine": uid == user_id,
                       "damage": round(dmg, 2), "damage_share": share, "share": share, "parts": shares(player.get("parts"), share),
                       "taken": round(player["taken"], 2) if "taken" in player else None,
                       **({"support": round(player["support"], 2)} if player.get("support") else {}),
                       **({"held": round(player["held"], 2)} if player.get("held") else {}),
                       "healed": round(player["healed"], 2) if "healed" in player else None,
                       "combos": player["combos"], "falls": player.get("falls")})
    return result


def shares(parts: dict | None, share: float) -> dict | None:
    """A parte da conta (`share`, do prêmio de todos) aberta no porquê (`petlive.participation`): quanto dela veio do dano, do
    que segurou e do que ajudou, na mesma escala (as três somam `share`). None nos registros de antes de 21/12/2026."""
    whole = sum(parts.values()) if parts else 0.0
    if not whole:
        return None
    return {k: share * parts.get(k, 0.0) / whole for k in ("dano", "segurou", "ajudou")}


def was_there(spans: list, done: float | None) -> bool:
    """Se a conta estava lutando quando o irmão caiu: uma rodada dela cobre a queda (a rodada anda `LEVEL_TIME` para trás da
    hora dela, e a última antes da queda do último irmão vem até uma rodada antes)."""
    if done is None:
        return False
    step = petdefense.LEVEL_TIME
    return any(a - step <= done <= b + step for a, b in spans)


def presence(con: sqlite3.Connection, rv: dict, user_id: int) -> list[bool]:
    """Para cada irmão (na ordem dos papéis), se a conta estava lutando quando ele caiu (False para quem não caiu)."""
    r = con.execute("SELECT seen FROM pet_reunion WHERE rslot = ? AND user_id = ?", (rv["rslot"], user_id)).fetchone()
    spans = json.loads(r["seen"]) if r and r["seen"] else []
    dones = [con.execute("SELECT done FROM pet_bosses WHERE slot = ?", (s,)).fetchone() for s in rv["slots"]]
    return [was_there(spans, d["done"] if d else None) for d in dones]


def due(con: sqlite3.Connection, rv: dict) -> float:
    """Quando o baú da Reunião sai: `BOSS_SETTLE` depois da última queda (os três caíram) ou do fim dela (o dano de todo
    mundo e a presença de cada um já entraram na conta)."""
    dones = [r["done"] if r else None for r in (con.execute("SELECT done FROM pet_bosses WHERE slot = ?", (s,)).fetchone() for s in rv["slots"])]
    last = max(dones) if all(d is not None for d in dones) else rv["end"]
    return last + petdefense.BOSS_SETTLE


def _finish(con: sqlite3.Connection, rv: dict, now: float) -> None:
    """A Reunião que acabou com um irmão de pé: fecha as rodadas ao vivo que faltam antes de pagar, para o dano e a presença
    de quem ainda estava no lugar entrarem na conta. A queda do último já sai num fechamento e não precisa disto."""
    if now >= rv["end"]:
        from . import petlive  # o petlive importa este módulo
        petlive.finish(con, f"reuniao:{rv['rslot']}", rv["place"], rv["end"], now)


def legend_to(con: sqlite3.Connection, rv: dict) -> int | None:
    """A conta que leva o lendário garantido da Reunião: a escolhida uma vez (`legend`), sorteada entre quem estava em alguma
    queda, com o peso das quedas que viu. None se nenhum irmão caiu."""
    r = con.execute("SELECT user_id FROM pet_reunion WHERE rslot = ? AND legend = 1", (rv["rslot"],)).fetchone()
    if r:
        return r["user_id"]
    weights = []
    for u in con.execute("SELECT user_id FROM pet_reunion WHERE rslot = ? AND seen IS NOT NULL ORDER BY user_id", (rv["rslot"],)):
        n = sum(presence(con, rv, u["user_id"]))
        if n:
            weights.append((u["user_id"], n))
    if not weights:
        return None
    rng = random.Random(zlib.crc32(f"reuniao-lendario:{rv['rslot']}".encode()))
    winner = rng.choices([u for u, _ in weights], weights=[n for _, n in weights])[0]
    con.execute("UPDATE pet_reunion SET legend = 1 WHERE rslot = ? AND user_id = ?", (rv["rslot"], winner))
    return winner


def settle(con: sqlite3.Connection, row: sqlite3.Row, state: dict, hit_: sqlite3.Row, now: float) -> bool:
    """O baú da Reunião da conta, uma vez, quando ela acaba (`due`): o prêmio de cada irmão em que ela bateu e que caiu, o
    ovo pela presença nas quedas e, para a escolhida, o lendário. Todos os irmãos da conta saem juntos, no primeiro que
    chega aqui; os outros já estão pagos. Devolve se pagou."""
    rv, k = of_slot(hit_["slot"])
    if k == len(ORDER):  # a Rainha da Reunião (a fase 2): o prêmio dela, à parte
        return settle_queen(con, row, state, rv, hit_, now)
    if now < due(con, rv):
        return False
    _finish(con, rv, now)
    if con.execute("SELECT paid FROM pet_boss_hits WHERE slot = ? AND user_id = ?", (hit_["slot"], row["user_id"])).fetchone()["paid"]:
        return False
    where = petdefense.IN[rv["place"]]
    there = presence(con, rv, row["user_id"])
    chest: dict = {"rslot": rv["rslot"], "boss": "reuniao", "label": "Reunião dos Filhos", "reunion": True, "bros": []}
    for k, slot in enumerate(rv["slots"]):
        bro_spec = petdefense.BOSSES[rv["trio"][k]]
        h = con.execute("SELECT h.*, b.done, b.hp, b.hp_max FROM pet_boss_hits h JOIN pet_bosses b ON b.slot = h.slot"
                        " WHERE h.slot = ? AND h.user_id = ?", (slot, row["user_id"])).fetchone()
        b = con.execute("SELECT done, hp, hp_max FROM pet_bosses WHERE slot = ?", (slot,)).fetchone()
        fell = bool(b and b["done"] is not None)
        part = {"boss": bro_spec["key"], "label": bro_spec["label"], "role": ORDER[k], "fell": fell, "present": there[k],
                "share": 0.0, "place_rank": None, "of": None, "combos": 0}
        if h is not None and not h["paid"]:
            share = petdefense.boss_share(con, slot, h["dmg"])
            pos, of = petchest.rank(con, slot, row["user_id"])
            part.update(share=share, place_rank=pos, of=of, combos=h["combos"])
            if fell:
                gain, got = _pay(con, row, state, rv, k, share, h, now)
                petchest._merge(chest, gain)
                pet._event(con, row, "boss", f"Na Reunião dos Filhos, {petdefense.boss_the(bro_spec)} caiu {where}! {row['name']} ajudou "
                           f"({int(share * 100 + .5)}% da participação) e ganhou {pet._names(got)}.", now)
            else:
                left = int(b["hp"] / b["hp_max"] * 100 + .5) if b else 100
                pet._event(con, row, "boss", f"A Reunião dos Filhos acabou {where}: {petdefense.boss_the(bro_spec)} voltou para a mãe com {left}% da vida.", now)
            con.execute("UPDATE pet_boss_hits SET paid = 1 WHERE slot = ? AND user_id = ?", (slot, row["user_id"]))
        chest["bros"].append(part)
    _crown(con, row, state, rv, there, chest, now)
    petchest.reunion(con, row["user_id"], rv["place"], now, chest)
    pet._event(con, row, "boss", chronicle(con, rv, row["user_id"]), now, ref=f"reuniao-relato:{rv['rslot']}")
    return True


def _names_pt(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " e " + parts[-1]


def _span(secs: float) -> str:
    m = int(secs // 60 + .5)
    return f"{m} min" if m < 60 else f"{m // 60}h{m % 60:02d}"


def chronicle(con: sqlite3.Connection, rv: dict, user_id: int | None = None) -> str:
    """O relato da Reunião no diário de cada um que lutou (`petchronicle.tale`, o mesmo de todo chefão): as quedas dos
    três, quem mais participou, quem mais caiu, quem mais fez combos, quem levou o lendário e a parte da conta."""
    viewer = auth.get_user(con, user_id) if user_id is not None else None
    return petchronicle.tale(con, rv["slots"], rv["place"], rv["start"], f"O relato da Reunião dos Filhos {petdefense.IN[rv['place']]}",
                             f"reuniao:{rv['rslot']}", user_id, legend_user=legend_to(con, rv),
                             names={slot: petdefense.boss_the(petdefense.BOSSES[rv["trio"][k]]) for k, slot in enumerate(rv["slots"])},
                             visible=feed.visible(con, viewer) if viewer else None)


def chronicle_support(con: sqlite3.Connection, row: sqlite3.Row, now: float) -> None:
    """Entrega o relato também a quem lutou sem tirar vida dos irmãos."""
    slots = con.execute(
        "SELECT r.rslot FROM pet_reunion r WHERE r.user_id = ? AND r.combat IS NOT NULL AND r.paid = 0"
        " AND NOT EXISTS (SELECT 1 FROM pet_boss_hits h WHERE h.user_id = r.user_id"
        " AND h.slot BETWEEN ? + r.rslot * 4 AND ? + r.rslot * 4 + 2)"
        " AND NOT EXISTS (SELECT 1 FROM pet_events e WHERE e.pet_id = ? AND e.kind = 'boss' AND e.ref = 'reuniao-relato:' || r.rslot)",
        (row["user_id"], BASE, BASE, row["id"]),
    ).fetchall()
    for r in slots:
        rv = spec(begin(r["rslot"]))
        if now >= due(con, rv):
            _finish(con, rv, now)
            pet._event(con, row, "boss", chronicle(con, rv, row["user_id"]), now, ref=f"reuniao-relato:{rv['rslot']}")


def _pay(con: sqlite3.Connection, row: sqlite3.Row, state: dict, rv: dict, k: int, share: float, hit_: sqlite3.Row, now: float) -> tuple[dict, list[str]]:
    """O prêmio de um irmão: o do chefão de evento (com as moedas da Reunião no lugar das dele), o item e o pó. Devolve o
    que entra no baú e os nomes para o diário."""
    from . import petlair  # o petlair importa este módulo
    place, key = rv["trio"][k], petdefense.BOSSES[rv["trio"][k]]["key"]
    best = con.execute("SELECT MAX(best) FROM pet_defense WHERE user_id = ?", (row["user_id"],)).fetchone()[0] or 1
    grade = petlair.tier_at(best)
    coins = COINS[0] + int(COINS[1] * share)
    po = max(PO[0] + int(PO[1] * share), round(petlair.po(grade) * (PO_K + share)))
    xp, frags = 60, 3 + int(12 * share + .5)
    food = pet.RARE_OF.get(petdefense.BOSSES[place].get("element")) or random.Random(  # a Gosmatriz come qualquer rara
        zlib.crc32(f"reuniao-rara:{row['user_id']}:{hit_['slot']}".encode())).choice(sorted(pet.RARE_OF.values()))
    meal = petlair.rare_food(grade)
    state["coins"] += coins
    petgear.flow(con, row["user_id"], "moedas", coins, SRC)
    petgear.give(con, row["user_id"], "po", po, SRC)
    state["xp"] += xp
    state["items"]["bolo"] = state["items"].get("bolo", 0) + 1
    state["items"][food] = state["items"].get(food, 0) + meal
    state["capsules"] = state.get("capsules", 0) + 1
    petgear.give(con, row["user_id"], "pedra", 1)
    petgear.give(con, row["user_id"], f"frag:{key}", frags)
    got = [f"{_br(coins)} moedas", f"{_br(po)} de pó de forja", f"+{xp} de experiência", "um bolo de festa",
           f"{meal} {pet.ITEMS[food]['label'].lower()}", "uma cápsula da máquina do rancho", "uma pedra de proteção", f"{frags} fragmentos da relíquia dele"]
    rng = random.Random(zlib.crc32(f"reuniao:{row['user_id']}:{hit_['slot']}".encode()))
    home = petdefense.BOSSES[place].get("element")
    item = petgear.make(rng, max(1, best), 1, home if rng.random() < .5 else None, petgear.cap(pet.level_of(state["xp"]), now), petgear.favored(home))
    petgear.pity(con, row["user_id"], item)  # a garantia do épico, a mesma dos chefões da defesa
    gear, lost = [], []  # `lost`: o baú de itens cheio, o que virou pó (o novo ou o guardado que saiu para ele), pelo nome
    item_id = petgear.add(con, row["user_id"], item, f"{SRC}:{place}:{rv['rslot']}", now, state, lost=lost)
    if item_id:
        gear.append(item_id)
        got.append(f"{petgear.name(item)} ({petgear.RARITIES[item['rarity']]['label'].lower()})")
    if lost:
        got.append(petgear.lost_text(lost).rstrip(".").replace("Com o baú cheio", "com o baú cheio"))
    return {"coins": coins, "xp": xp, "items": {"bolo": 1, food: meal}, "capsules": 1, "gear": gear, "dusted": lost,
            "mats": {"po": po, "pedra": 1, f"frag:{key}": frags}}, got


def _crown(con: sqlite3.Connection, row: sqlite3.Row, state: dict, rv: dict, there: list[bool], chest: dict, now: float) -> None:
    """O presente da Rainha, uma vez por Reunião: o ovo raro ou melhor (de um dos três, para a reserva) e o cristal, com
    `EGG_STEP` de chance por queda em que a conta estava; e o lendário garantido, para a escolhida (`legend_to`)."""
    con.execute("INSERT INTO pet_reunion(rslot, user_id) VALUES (?, ?) ON CONFLICT(rslot, user_id) DO NOTHING", (rv["rslot"], row["user_id"]))
    if not con.execute("UPDATE pet_reunion SET paid = 1 WHERE rslot = ? AND user_id = ? AND paid = 0", (rv["rslot"], row["user_id"])).rowcount:
        return
    n = sum(there)
    chance = min(1.0, n * EGG_STEP + 1e-9)
    chest.update(present=n, egg_chance=round(min(1.0, n * EGG_STEP), 3))
    if n:  # o remédio: quem esteve em alguma queda
        for k, v in MEDS.items():
            state["items"][k] = state["items"].get(k, 0) + v
        petchest._merge(chest, {"items": dict(MEDS)})
    rng = random.Random(zlib.crc32(f"reuniao-ovo:{row['user_id']}:{rv['rslot']}".encode()))
    if n and rng.random() < chance:  # o ovo fica guardado: a raridade (a tabela da Reunião) e o bichinho saem ao abrir
        rng.choices(list(egg_odds()), weights=list(egg_odds().values()))  # a sorte que a raridade gastava aqui: o resto não muda
        mother = petdefense.BOSSES[rng.choice(rv["trio"])]
        seed = zlib.crc32(f"reuniao-ovo:{row['user_id']}:{rv['rslot']}".encode())
        q = queen_row(con, rv)
        warm = rv["rslot"] if q is not None and q["done"] is None and q["t1"] > now else None  # a Rainha vem: o ovo esquenta até ela cair ou ir embora
        egg_id = pet.lay_egg(con, row["user_id"], now, seed, "reuniao", "da Reunião dos Filhos", odds_=egg_odds(), element=mother.get("element"), warm=warm)
        chest.update(egg_ids=[egg_id])
        petgear.give(con, row["user_id"], "cristal", CRYSTALS, SRC)
        petchest._merge(chest, {"mats": {"cristal": CRYSTALS}})
        if warm is None:
            chest.update(egg="Um ovo da Reunião, para abrir na chocadeira do rancho")
            notify.add(con, row["user_id"], "pet", f"A Rainha mandou um presente: um ovo para abrir na chocadeira do rancho e {CRYSTALS} cristal de memória. "
                       f"Você estava em {n} de {len(rv['slots'])} quedas.", link="#/inicio/bichinho?aba=lugares")
            pet._event(con, row, "boss", f"{row['name']} estava em {n} das {len(rv['slots'])} quedas da Reunião, e a Rainha mandou um ovo (para abrir na "
                       f"chocadeira do rancho) e {CRYSTALS} cristal de memória.", now)
        else:
            chest.update(egg=WARM_TEXT, egg_warm=True)
            notify.add(con, row["user_id"], "pet", f"Um ovo da Reunião e {CRYSTALS} cristal de memória: o ovo fica esquentando na chocadeira até a Rainha "
                       f"cair ou ir embora. Se ela cair com você lá, ela choca o ovo melhor. Você estava em {n} de {len(rv['slots'])} quedas.",
                       link="#/inicio/bichinho?aba=lugares")
            pet._event(con, row, "boss", f"{row['name']} estava em {n} das {len(rv['slots'])} quedas da Reunião e ganhou um ovo, que fica esquentando "
                       f"na chocadeira até a Rainha das Doze cair ou ir embora, e {CRYSTALS} cristal de memória.", now)
    elif n:
        pet._event(con, row, "boss", f"{row['name']} estava em {n} das {len(rv['slots'])} quedas da Reunião ({int(n * EGG_STEP * 100 + .5)}% de "
                   "chance do ovo), e desta vez o ovo não veio.", now)
    if legend_to(con, rv) == row["user_id"]:
        lrng = random.Random(zlib.crc32(f"reuniao-lendario-item:{rv['rslot']}".encode()))
        place = lrng.choice(rv["trio"])
        home = petdefense.BOSSES[place].get("element")
        best = con.execute("SELECT MAX(best) FROM pet_defense WHERE user_id = ?", (row["user_id"],)).fetchone()[0] or 1
        item = petgear.make(lrng, max(1, best), 1, home if lrng.random() < .5 else None, petgear.cap(pet.level_of(state["xp"]), now), petgear.favored(home))
        item["rarity"] = "lendario"
        item = petgear.uniquify(item)
        lost: list = []
        item_id = petgear.add(con, row["user_id"], item, f"{SRC}:lendario:{rv['rslot']}", now, state, force=True, lost=lost)
        petchest._merge(chest, {"gear": [item_id], "legend": True, "dusted": lost})
        notify.add(con, row["user_id"], "pet", f"A Rainha escolheu você entre quem estava na Reunião: {petgear.name(item)} (lendário), no baú da Reunião.",
                   link="#/inicio/bichinho?aba=lugares")
        pet._event(con, row, "boss", f"A Rainha escolheu {row['name']} entre quem estava na Reunião: {petgear.name(item)} (lendário).", now)


# --- a Rainha das Doze (a fase 2) -----------------------------------------------------------------
# 11/12/2026, o dono: quando o último dos três filhos cai dentro da janela (e, desde 12/12/2026, só se alguém fez a oferenda
# das doze relíquias, `offer`; na sessão do painel, a Rainha marcada vale como oferenda), a Rainha das Doze desce no mesmo lugar `PREP`
# depois e fica `petlair.QUEEN_STAY`. As três cabeças são os três filhos da noite, na ordem em que caíram (a primeira a
# cair é a primeira cabeça), e cada uma entra sem fúria. A luta é a da Rainha de sempre (a linha do grau 0 em `pet_bosses`,
# a luta solta de `petlive`, a imunidade de `petdefense.QUEEN_IMMUNE`), sem dono: só quem ofereceu gasta, e só se ela cair. Se às 21h algum filho
# está de pé, a fase 1 paga o que caiu e a Rainha não desce. O prêmio dela só sai se ela cair (`settle_queen`).

WARM_TEXT = "Um ovo da Reunião, esquentando na chocadeira do rancho: abre quando a Rainha das Doze cair ou for embora"
QUEEN_SRC = "reuniao:rainha"


def queen_slot(rslot: int) -> int:
    return QUEEN_BASE + rslot


def queen_row(con: sqlite3.Connection, rv: dict) -> sqlite3.Row | None:
    """A linha da Rainha desta Reunião em `pet_bosses`, ou None se ela não desceu."""
    return con.execute("SELECT * FROM pet_bosses WHERE slot = ?", (queen_slot(rv["rslot"]),)).fetchone()


def queen_end(con: sqlite3.Connection, slots: list[int]) -> float | None:
    """Até quando a Rainha da Reunião dos irmãos `slots` segura quem veio de fora (a visita à fronteira e o chamado do Berrante,
    11/12/2026, o dono: quem veio para a Reunião fica para a Rainha): a queda dela ou o fim da estada. None se ela não desceu."""
    found = of_slot(slots[0]) if slots else None
    if found is None:
        return None
    q = queen_row(con, found[0])
    return None if q is None else (q["done"] if q["done"] is not None else q["t1"])


def queen_power(slot: int) -> float:
    """A potência da Rainha da Reunião: a da sessão do painel que a chamou (1 na terça de sempre)."""
    return spec(begin(slot - QUEEN_BASE)).get("power", 1.0)


def heads_of(con: sqlite3.Connection, rv: dict) -> list[str] | None:
    """Os três filhos (os lugares) na ordem em que caíram, ou None se algum ainda está de pé. Na mesma hora, o papel desempata."""
    dones = [r["done"] if r else None for r in (con.execute("SELECT done FROM pet_bosses WHERE slot = ?", (s,)).fetchone() for s in rv["slots"])]
    if any(d is None for d in dones):
        return None
    return [rv["trio"][k] for k in sorted(range(len(ORDER)), key=lambda k: (dones[k], k))]


def descend(con: sqlite3.Connection, rv: dict) -> bool:
    """O último filho caiu dentro da janela: a Rainha das Doze desce `PREP` depois, no mesmo lugar, com as cabeças na ordem da
    queda, e o aviso vai a todas as contas com bichinho vivo. Uma vez por Reunião (dentro do fechamento da rodada da queda,
    `petlive._close_reunion`). Devolve se ela desceu agora."""
    if tail(rv["start"]) <= 0:  # as Reuniões de antes da fase 2
        return False
    heads = heads_of(con, rv)
    if heads is None:
        return False
    last = max(con.execute("SELECT done FROM pet_bosses WHERE slot = ?", (s,)).fetchone()["done"] for s in rv["slots"])
    if last >= rv["end"]:
        return False
    panel = auto_queen(rv["start"])  # a sessão do painel com a Rainha marcada (o teste do administrador) vale como oferenda
    off = None if panel else offering(con, rv["rslot"])
    if off is None and not panel:  # sem a oferenda, a terça é a Reunião de sempre (12/12/2026, o dono)
        return False
    from . import petlair
    if off is not None and len(petlair.queen_relics(con, off["user_id"])) < len(petgear.SET_BOSS):  # desmontou uma no meio: a oferenda não vale
        if con.execute("INSERT OR IGNORE INTO pet_mats(user_id, key, n) VALUES (?, ?, 0)", (off["user_id"], spent_key(rv["rslot"]))).rowcount:
            notify.add(con, off["user_id"], "pet", "Os três filhos caíram, mas faltava uma das doze relíquias que você ofereceu: a Rainha das Doze "
                       "não desceu, e nada foi gasto.", link="#/inicio/bichinho?aba=lugares")
        return False
    t0 = last + PREP
    t1 = t0 + petlair.QUEEN_STAY
    hp = petlair.queen_hp(heads)  # a vida pelas três cabeças da noite, não pela sala
    if not con.execute("INSERT OR IGNORE INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, sync_v, tier, t0, t1, phase_n, phase_at, heads)"
                       " VALUES (?, ?, ?, ?, ?, ?, 0, 0, ?, ?, 1, ?, ?)",
                       (queen_slot(rv["rslot"]), rv["place"], hp, hp, petdefense._iso(t0), petdefense._iso(t1), t0, t1, t0, json.dumps(heads))).rowcount:
        return False
    if off is not None:  # quem ofereceu entra na arca dela mesmo sem bater (como quem chamava no covil)
        mine = pet.active(con, off["user_id"])
        con.execute("INSERT OR IGNORE INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos) VALUES (?, ?, ?, 0, 0)",
                    (queen_slot(rv["rslot"]), off["user_id"], mine["id"] if mine else None))
    names = ", ".join(f"{petdefense.BOSSES[p]['label']} ({a})" if (a := _head_answer(p)["answer_label"]) else petdefense.BOSSES[p]["label"]
                      for p in heads)
    by = f", pela oferenda de {off['who']}" if off is not None else ""
    text = (f"A Rainha das Doze desce às {_hhmm(t0)} {petdefense.IN[rv['place']]}{by}. As cabeças, nesta ordem, e a resposta que "
            f"cansa cada uma: {names}. Se ela cair com você lá, ela choca o seu ovo da Reunião.")
    for r in con.execute(f"SELECT DISTINCT user_id FROM pets WHERE {pet.LIVE}").fetchall():
        notify.add(con, r["user_id"], "pet", text, link="#/inicio/bichinho?aba=lugares")
    return True


# --- a oferenda das doze relíquias ------------------------------------------------------------------
# 12/12/2026, o dono: "A Rainha não deve vir sempre, ela vem só com oferenda, se não perde o especial dela; caso contrário é
# um evento normal dos 3 irmãos." Uma conta com as doze relíquias de chefão com todas as estrelas (`petlair.queen_relics`, a
# mesma exigência do chamado avulso) as oferece, do selo no mapa (`TEASE`) até a queda do último filho. Uma por Reunião: a
# primeira vale. As relíquias só somem se a Rainha cair (`spend`, na queda); se ela não desce ou vai embora de pé, a conta
# não perde nada. Na queda, quem ofereceu leva o prêmio de quem chama (`petlair.settle_queen`) além do da fase 2. Fica em
# `pet_mats` (sem esquema novo): `oferenda:<rslot>` com a hora, na conta que ofereceu, e `oferenda:<rslot>:gasta` (1: as
# doze foram com ela; 0: faltava uma na hora, nada foi gasto e o prêmio de quem ofereceu não sai).

def offer_key(rslot: int) -> str:
    return f"oferenda:{rslot}"


def spent_key(rslot: int) -> str:
    return f"oferenda:{rslot}:gasta"


def _who(con: sqlite3.Connection, user_id: int) -> str:
    u = auth.get_user(con, user_id)
    return f"@{u.handle}" if u and u.handle else (u.name if u and u.name else "Alguém")


def offering(con: sqlite3.Connection, rslot: int) -> dict | None:
    """A oferenda desta Reunião: a conta, o nome (`@nome`) e a hora; None se ninguém ofereceu."""
    r = con.execute("SELECT user_id, n FROM pet_mats WHERE key = ? ORDER BY n, user_id LIMIT 1", (offer_key(rslot),)).fetchone()
    return None if r is None else {"user_id": r["user_id"], "who": _who(con, r["user_id"]), "at": float(r["n"])}


def offer_open(con: sqlite3.Connection, now: float) -> tuple[dict | None, str | None]:
    """A Reunião que aceita a oferenda agora (do selo no mapa até a queda do último filho), ou o porquê de não aceitar."""
    start = next_start(now)
    if now < start - TEASE:
        return None, "A oferenda abre com o selo da Reunião no mapa, dois dias antes."
    rv = spec(start)
    if auto_queen(start):
        return None, "Esta Reunião é uma sessão do painel com a Rainha marcada: ela desce sozinha, sem oferenda."
    if tail(start) <= 0:
        return None, "Esta Reunião não tem a Rainha."
    if over(con, rv) or now >= rv["end"]:
        return None, "Os três filhos já caíram: a oferenda fecha na queda do último."
    return rv, None


def offer(con: sqlite3.Connection, user: auth.User, now: float) -> dict:
    """Oferece as doze relíquias à Reunião de agora (ou à próxima, com o selo no mapa): se os três caírem dentro da janela, a
    Rainha das Doze desce. Nada é gasto aqui; o aviso vai ao sino e ao celular de todas as contas com bichinho vivo."""
    from . import petlair  # o petlair importa este módulo
    if pet._living(con, user.id, now) is None:
        raise LookupError("Choque um ovo antes.")
    rv, why = offer_open(con, now)
    if rv is None:
        raise pet.Limit(why)
    have = len(petlair.queen_relics(con, user.id))
    if have < len(petgear.SET_BOSS):
        raise pet.Limit(f"A oferenda pede as {len(petgear.SET_BOSS)} relíquias de chefão com todas as estrelas: você tem {have}.")
    with con:  # um comando só: a primeira oferenda vale, mesmo com duas ao mesmo tempo
        ok = con.execute("INSERT INTO pet_mats(user_id, key, n) SELECT ?, ?, ? WHERE NOT EXISTS (SELECT 1 FROM pet_mats WHERE key = ?)",
                         (user.id, offer_key(rv["rslot"]), int(now), offer_key(rv["rslot"]))).rowcount
        off = offering(con, rv["rslot"])
        if not ok:
            if off["user_id"] == user.id:
                raise pet.Limit("Você já ofereceu as doze relíquias nesta Reunião.")
            raise pet.Limit(f"{off['who']} já ofereceu as doze relíquias nesta Reunião: se os três filhos caírem até as "
                            f"{_hhmm(rv['end'])}, a Rainha das Doze desce {petdefense.IN[rv['place']]}.")
        text = (f"{off['who']} ofereceu as doze relíquias: se os três filhos caírem até as {_hhmm(rv['end'])}, a Rainha das Doze desce "
                f"{petdefense.IN[rv['place']]}.")
        for r in con.execute(f"SELECT DISTINCT user_id FROM pets WHERE {pet.LIVE}").fetchall():
            notify.add(con, r["user_id"], "pet", text, link="#/inicio/bichinho?aba=lugares")
    return {"text": text + " As relíquias só vão com ela se ela cair.", "offering": offer_view(con, rv, user.id)}


def offer_view(con: sqlite3.Connection, rv: dict, user_id: int | None) -> dict | None:
    """A oferenda para a página: quem e quando, e se é da conta."""
    off = offering(con, rv["rslot"])
    if off is None:
        return None
    return {"by": off["who"], "at": petdefense._iso(off["at"]), "mine": off["user_id"] == user_id}


def spend(con: sqlite3.Connection, rv: dict) -> bool | None:
    """A Rainha da Reunião caiu: as doze relíquias de quem ofereceu vão com ela, uma vez. Se faltava uma na hora (desmontou
    no meio), nada é gasto e o prêmio de quem ofereceu não sai. Devolve se as doze foram (None sem oferenda)."""
    off = offering(con, rv["rslot"])
    if off is None:
        return None
    r = con.execute("SELECT n FROM pet_mats WHERE user_id = ? AND key = ?", (off["user_id"], spent_key(rv["rslot"]))).fetchone()
    if r is not None:
        return r["n"] == 1
    from . import petlair
    relics = petlair.queen_relics(con, off["user_id"])
    ok = len(relics) >= len(petgear.SET_BOSS)
    con.execute("INSERT INTO pet_mats(user_id, key, n) VALUES (?, ?, ?)", (off["user_id"], spent_key(rv["rslot"]), int(ok)))
    if ok:
        con.executemany("DELETE FROM pet_gear WHERE id = ?", [(x["id"],) for x in relics])
        notify.add(con, off["user_id"], "pet", "A Rainha das Doze caiu, e as doze relíquias que você ofereceu foram com ela: o prêmio de quem "
                   "ofereceu vai para a arca dela.", link="#/inicio/bichinho?aba=lugares")
    else:
        notify.add(con, off["user_id"], "pet", "A Rainha das Doze caiu, mas faltava uma das doze relíquias que você ofereceu: nada foi gasto, "
                   "e o prêmio de quem ofereceu não sai.", link="#/inicio/bichinho?aba=lugares")
    return ok


def queen_round(con: sqlite3.Connection, slot: int, pets: list[dict], ts: float) -> None:
    """Uma rodada da Rainha da Reunião fechada (`petlive._close_free`): quem lutou nela fica na presença (`seen`, a mesma dos
    irmãos: o ovo chocado e o sorteio saem dela) e entra no placar dela, mesmo sem dano (a arca é de quem estava)."""
    rv, _ = of_slot(slot)
    for p in pets:
        seen(con, rv, p["user"], ts)
        con.execute("INSERT OR IGNORE INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos) VALUES (?, ?, ?, 0, 0)", (slot, p["user"], p["pet"]))
    q = queen_row(con, rv)
    if q is not None and q["done"] is not None:  # caiu nesta rodada: as relíquias de quem ofereceu vão com ela
        spend(con, rv)


def holds(con: sqlite3.Connection, place: str, t0: float, t1: float) -> bool:
    """Se a Rainha de uma Reunião (já anunciada, na preparação ou no campo, de pé) ocupa este lugar em [t0, t1): o covil, a
    chamada avulsa e as sessões do painel esperam ela acabar."""
    return con.execute("SELECT 1 FROM pet_bosses WHERE place = ? AND slot >= ? AND done IS NULL AND t0 - ? < ? AND t1 > ?",
                       (place, QUEEN_BASE, PREP, t1, t0)).fetchone() is not None


def finished(con: sqlite3.Connection, rv: dict, ts: float) -> bool:
    """Se a Reunião acabou inteira em `ts` (os três caíram e a Rainha, se desceu, caiu ou foi embora): não fecha mais o lugar."""
    if not over(con, rv):
        return False
    q = queen_row(con, rv)
    return q is None or q["done"] is not None or q["t1"] <= ts


def warming(con: sqlite3.Connection, user_id: int, rslot: int, now: float) -> dict | None:
    """O ovo da Reunião `rslot` ainda esquentando: até quando e o texto; None se ele já abre. Ele esquenta enquanto a Rainha
    está para descer ou de pé e, depois, até o prêmio dela sair para a conta (é ali que ela choca o ovo)."""
    q = con.execute("SELECT done, t0, t1 FROM pet_bosses WHERE slot = ?", (queen_slot(rslot),)).fetchone()
    if q is None:
        return None
    up = q["done"] is None and q["t1"] > now
    h = con.execute("SELECT paid FROM pet_boss_hits WHERE slot = ? AND user_id = ?", (queen_slot(rslot), user_id)).fetchone()
    if not up and (h is None or h["paid"]):
        return None
    text = (f"Esse ovo está esquentando: abre quando a Rainha das Doze cair ou for embora (até as {_hhmm(q['t1'])})." if up
            else "A Rainha das Doze já saiu do campo: o ovo sai da chocadeira assim que o prêmio dela chegar.")
    return {"until": petdefense._iso(q["t1"]), "text": text}


def queen_present(con: sqlite3.Connection, rv: dict, user_id: int, done: float | None) -> bool:
    """Se a conta estava lutando quando a Rainha caiu (a mesma régua das quedas dos irmãos, `was_there`)."""
    r = con.execute("SELECT seen FROM pet_reunion WHERE rslot = ? AND user_id = ?", (rv["rslot"], user_id)).fetchone()
    return was_there(json.loads(r["seen"]) if r and r["seen"] else [], done)


def queen_egg_to(con: sqlite3.Connection, rv: dict, done: float) -> int | None:
    """A conta que leva o ovo lendário sorteado da Rainha da Reunião: a escolhida uma vez (`queen_egg`), entre quem estava
    lutando na queda dela, todos com o mesmo peso. None se ninguém estava."""
    r = con.execute("SELECT user_id FROM pet_reunion WHERE rslot = ? AND queen_egg = 1", (rv["rslot"],)).fetchone()
    if r:
        return r["user_id"]
    there = [u["user_id"] for u in con.execute("SELECT user_id FROM pet_reunion WHERE rslot = ? AND seen IS NOT NULL ORDER BY user_id", (rv["rslot"],))
             if queen_present(con, rv, u["user_id"], done)]
    if not there:
        return None
    winner = random.Random(zlib.crc32(f"reuniao-rainha-ovo:{rv['rslot']}".encode())).choice(there)
    con.execute("UPDATE pet_reunion SET queen_egg = 1 WHERE rslot = ? AND user_id = ?", (rv["rslot"], winner))
    return winner


def queen_po(con: sqlite3.Connection, user_id: int, share: float) -> int:
    """O pó da Rainha da Reunião pela parte do dano: o de um irmão (`PO`, `PO_K`, no grau do recorde da conta)."""
    from . import petlair
    best = con.execute("SELECT MAX(best) FROM pet_defense WHERE user_id = ?", (user_id,)).fetchone()[0] or 1
    return max(PO[0] + int(PO[1] * share), round(petlair.po(petlair.tier_at(best)) * (PO_K + share)))


def _queen_pay(con: sqlite3.Connection, row: sqlite3.Row, state: dict, share: float) -> tuple[dict, list[str]]:
    """O prêmio pelo dano na Rainha da Reunião: o pó e as moedas de um irmão (`queen_po`, `COINS`) e os fragmentos dela pela
    parte (`petlair.QUEEN_HELP`, como quem ajuda na chamada avulsa)."""
    from . import petlair
    po = queen_po(con, row["user_id"], share)
    coins = COINS[0] + int(COINS[1] * share)
    frags = max(1, round(petlair.QUEEN_HELP * share))
    state["coins"] += coins
    petgear.flow(con, row["user_id"], "moedas", coins, QUEEN_SRC)
    petgear.give(con, row["user_id"], "po", po, QUEEN_SRC)
    petgear.give(con, row["user_id"], "frag:rainha", frags)
    return ({"coins": coins, "mats": {"po": po, "frag:rainha": frags}},
            [f"{_br(coins)} moedas", f"{_br(po)} de pó de forja", f"{frags} fragmentos da Rainha das Doze"])


def settle_queen(con: sqlite3.Connection, row: sqlite3.Row, state: dict, rv: dict, hit_: sqlite3.Row, now: float) -> bool:
    """O prêmio da Rainha da Reunião para a conta, uma vez, quando ela cai ou vai embora. Só paga se ela cair: pelo dano, o pó,
    as moedas e os fragmentos dela (`_queen_pay`); pela presença na queda, ela choca o ovo da noite (o ovo da Reunião da
    conta, se ainda não aberto, troca para a tabela só do épico para cima) e dá `CRYSTALS` cristal; e um ovo lendário
    sorteado entre quem estava (`queen_egg_to`). Tudo na arca dela (`petchest.boss`, com a parte de cada um, as cabeças e
    quem estava). Se ela vai embora de pé, só a linha do diário."""
    q = queen_row(con, rv)
    if q is None:
        return False
    if q["done"] is None and now >= q["t1"]:  # foi embora: as rodadas que faltam fecham antes (o dano e a presença de todos)
        from . import petlive  # o petlive importa este módulo
        petlive.finish(con, f"chefao:{q['slot']}", rv["place"], q["t1"], now)
        q = queen_row(con, rv)
    if now < (q["done"] if q["done"] is not None else q["t1"]) + petdefense.BOSS_SETTLE:
        return False
    h = con.execute("SELECT * FROM pet_boss_hits WHERE slot = ? AND user_id = ?", (q["slot"], row["user_id"])).fetchone()
    if h is None or h["paid"]:
        return False
    where = petdefense.IN[rv["place"]]
    heads = json.loads(q["heads"]) if q["heads"] else []
    fell = q["done"] is not None
    there = fell and queen_present(con, rv, row["user_id"], q["done"])
    share = petdefense.boss_share(con, q["slot"], h["dmg"])
    pos, of = petchest.rank(con, q["slot"], row["user_id"])
    chest: dict = {"boss": "rainha", "label": petdefense.QUEEN_LABEL, "queen": True, "reunion_queen": True, "queen_rslot": rv["rslot"],
                   "heads": [petdefense.BOSSES[p]["key"] for p in heads], "fell": fell, "present": there, "share": round(share, 3),
                   "place_rank": pos, "of": of, "combos": h["combos"]}
    con.execute("UPDATE pet_boss_hits SET paid = 1 WHERE slot = ? AND user_id = ?", (q["slot"], row["user_id"]))
    if not fell:
        pet._event(con, row, "boss", f"A Rainha das Doze foi embora {where} com {int(q['hp'] / q['hp_max'] * 100 + .5)}% da vida: "
                   "o prêmio dela fica para a próxima, e o ovo da Reunião sai da chocadeira como veio.", now)
        return True
    if spend(con, rv) and offering(con, rv["rslot"])["user_id"] == row["user_id"]:  # quem ofereceu: o prêmio de quem chama, na arca dele
        from . import petlair
        petlair.settle_queen(con, row, state, rv["place"], share, now, {"place_rank": pos, "of": of, "combos": h["combos"], "offering": True})
    got: list[str] = []
    if h["dmg"] > 0:
        gain, got = _queen_pay(con, row, state, share)
        petchest._merge(chest, gain)
    if there:
        hatched = con.execute("UPDATE pet_eggs SET odds = ?, label = ? WHERE user_id = ? AND origin = 'reuniao' AND warm = ? AND hatched IS NULL",
                              (json.dumps(egg_odds(QUEEN_EGG_FROM)), "da Reunião dos Filhos, chocado pela Rainha", row["user_id"], rv["rslot"])).rowcount
        petgear.give(con, row["user_id"], "cristal", CRYSTALS, QUEEN_SRC)
        petchest._merge(chest, {"mats": {"cristal": CRYSTALS}})
        got.append(f"{CRYSTALS} cristal de memória")
        if hatched:
            chest["egg_hatched"] = True
            got.append("a Rainha chocou o ovo da Reunião (agora só do épico para cima)")
    if queen_egg_to(con, rv, q["done"]) == row["user_id"]:
        seed = zlib.crc32(f"reuniao-rainha-ovo:{row['user_id']}:{rv['rslot']}".encode())
        pet.lay_egg(con, row["user_id"], now, seed, "rainha", "da Rainha das Doze", rarity="lendario")
        chest.update(egg="Um ovo lendário da Rainha, para abrir na chocadeira do rancho", legend=True)
        got.append("um ovo lendário, sorteado entre quem estava")
        notify.add(con, row["user_id"], "pet", "A Rainha das Doze escolheu você entre quem estava na queda dela: um ovo lendário, para abrir na chocadeira do rancho.",
                   link="#/inicio/bichinho?aba=lugares")
    petchest.boss(con, row["user_id"], rv["place"], "covil", now, chest)
    pet._event(con, row, "boss", f"A Rainha das Doze caiu {where}, depois dos três filhos! {row['name']} "
               + (f"teve {round(share * 100)}% da participação e ganhou {pet._names(got)}." if got else "estava na Reunião, mas não na queda dela."), now)
    pet._event(con, row, "boss", petchronicle.boss_tale(con, q["slot"], row["user_id"]), now, ref=f"relato:{q['slot']}")
    return True


def _hhmm(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone(timedelta(hours=TZ))).strftime("%Hh%M").replace("h00", "h")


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
                           "Escolha o foco e escale o seu bichinho, para ele ir sozinho na hora.", link="#/inicio/bichinho?aba=lugares")
                sent += 1
    return sent


def _clock(ts: float) -> str:
    local = datetime.fromtimestamp(ts, timezone(timedelta(hours=TZ)))
    return local.strftime("%d/%m, %Hh") + (f"{local.minute:02d}" if local.minute else "")


def view(con: sqlite3.Connection, user_id: int | None, now: float) -> dict | None:
    """A Reunião para a página: no anúncio (`TEASE` antes), o lugar, os três e quando começa; durante, as vidas, o foco
    da conta, a parte dela em cada irmão e quantos bichinhos estão lutando; na fase 2, a Rainha (`queen`: a descida, a ordem
    das cabeças e a vida). Fora disso, None."""
    start = next_start(now)
    cur = next_start(now, full=True)  # a de antes, se a Rainha dela ainda vai descer ou está no campo depois da janela
    if cur < start and (q := queen_row(con, spec(cur))) is not None and q["done"] is None and q["t1"] > now:
        start = cur
    if now < start - TEASE:
        return None
    rv = spec(start)
    on = start <= now
    bros = brothers(con, rv, now)
    out = {"place": rv["place"], "place_label": pet.PLACES[rv["place"]]["label"], "in": petdefense.IN[rv["place"]], "to": pet._to(rv["place"]),
           "starts_at": petdefense._iso(start), "ends_at": petdefense._iso(rv["end"]), "when": _clock(start), "now": on,
           "focus": focus_of(con, rv["rslot"], user_id) if user_id else "auto",
           "focus_options": [{"key": "auto", "label": "Automático", "text": "A personalidade escolhe: o valente vai no Golpe, o carinhoso no Curandeiro, o teimoso no Escudo."}]
           + [{"key": r, "label": ROLES[r]["label"], "text": ROLES[r]["text"]} for r in ORDER],
           "fighters": petdefense.crowd(con, rv["place"], now) if on else 0,
           "prize": {"each": f"cada irmão: o prêmio do chefão de evento, um item da tabela do chefão, o pó de meio chamado do covil no seu grau (mais pela sua parte), a comida rara dele e {_br(COINS[0])} a {_br(sum(COINS))} moedas",
                     "all": f"cada queda em que você estiver lutando vale {round(EGG_STEP * 100)}% do ovo raro ou melhor (nas três, 100%), com {CRYSTALS} cristal de memória; estar em alguma vale um remédio comum",
                     "legend": "um lendário garantido, sorteado entre quem estava nas quedas",
                     "chest": "tudo num baú só, o da Reunião, quando ela acabar",
                     "queen": (f"só com a oferenda das doze relíquias: se alguém as oferecer e os três caírem até as {_hhmm(rv['end'])}, a Rainha das Doze desce {_span(PREP)} depois, no mesmo lugar, com as cabeças "
                               "na ordem em que eles caíram; o ovo da Reunião fica esquentando até ela cair ou ir embora. Se ela cair: pelo dano, "
                               "o pó e as moedas de um irmão e os fragmentos dela; com você lá, ela choca o ovo melhor (só do épico para cima) "
                               f"e dá {CRYSTALS} cristal; e um ovo lendário, sorteado entre quem estava. Quem ofereceu leva também o prêmio de quem chama "
                               "a Rainha, e as doze só vão com ela se ela cair") if tail(start) else None},
           "present": sum(presence(con, rv, user_id)) if user_id and on else 0,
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
    out["offering"] = offer_view(con, rv, user_id)  # a oferenda das doze relíquias: sem ela, a Rainha não desce
    open_ = offer_open(con, now)[0] if user_id and out["offering"] is None else None
    if open_ is not None and open_["rslot"] == rv["rslot"]:  # o botão "Oferecer as doze relíquias", com quantas a conta tem
        from . import petlair
        have = len(petlair.queen_relics(con, user_id))
        out["offer"] = {"have": have, "need": len(petgear.SET_BOSS), "can": have >= len(petgear.SET_BOSS)}
    else:
        out["offer"] = None
    out["queen"] = queen_view(con, rv, user_id, now)
    out["phase"] = 2 if out["queen"] else 1
    out["lineup"] = lineup_view(con, rv, user_id, now) if user_id else None  # a escalação do ativo: o jogo o leva na hora
    return out


def _head_answer(place: str) -> dict:
    """O momento do filho de `place` e a resposta que cansa a cabeça dele na Rainha (`petdefense.MOMENTS`)."""
    mo = petdefense.MOMENTS.get(petdefense.BOSSES[place]["key"])
    if not mo:
        return {"moment": None, "answer": None, "answer_label": None, "end": None}
    return {"moment": mo["label"], "answer": mo["answer"], "answer_label": petdefense.ANSWERS[mo["answer"]],
            "end": petdefense.moment_end(petdefense.BOSSES[place]["key"])}


def queen_view(con: sqlite3.Connection, rv: dict, user_id: int | None, now: float) -> dict | None:
    """A Rainha da Reunião para a página (a fase 2), ou None se ela não desceu: `state` (preparo, luta, caiu ou foi embora),
    o começo da descida, até quando fica, as cabeças na ordem (a de agora em `head`), a vida e a parte da conta."""
    q = queen_row(con, rv)
    if q is None:
        return None
    heads = json.loads(q["heads"]) if q["heads"] else []
    state = "caiu" if q["done"] is not None and q["done"] <= now else "preparo" if now < q["t0"] else "luta" if now < q["t1"] else "foi_embora"
    mine = con.execute("SELECT dmg FROM pet_boss_hits WHERE slot = ? AND user_id = ?", (q["slot"], user_id)).fetchone() if user_id else None
    names = ", ".join(f"{petdefense.BOSSES[p]['label']} ({a})" if (a := _head_answer(p)["answer_label"]) else petdefense.BOSSES[p]["label"]
                      for p in heads)  # com a resposta que cansa cada cabeça nova
    text = {"preparo": f"A Rainha das Doze desce às {_hhmm(q['t0'])}. As cabeças, nesta ordem, e a resposta de cada uma: {names}.",
            "luta": f"A Rainha das Doze está no campo até as {_hhmm(q['t1'])}. As cabeças, nesta ordem, e a resposta de cada uma: {names}.",
            "caiu": "A Rainha das Doze caiu: o prêmio dela vai para a arca de quem bateu.",
            "foi_embora": "A Rainha das Doze foi embora de pé."}[state]
    return {"state": state, "slot": q["slot"], "descends_at": petdefense._iso(q["t0"]), "ends_at": petdefense._iso(q["t1"]), "prep": PREP,
            # cada cabeça entra presa no momento do filho dela e só cansa com a resposta dele (12/12/2026): a ordem se sabe desde a
            # fase 1, e a página diz o que trazer para cada uma
            "heads": [{"key": petdefense.BOSSES[p]["key"], "place": p, "label": petdefense.BOSSES[p]["label"], "el": petdefense.BOSSES[p].get("element"),
                       "role": ROLE_OF.get(p), **_head_answer(p)} for p in heads],
            "head": min(3, max(1, q["phase_n"] or 1)), "hp": round(q["hp"], 2), "hp_max": q["hp_max"], "down": q["done"] is not None,
            "mine": round(mine["dmg"], 4) if mine else 0.0, "text": text}
