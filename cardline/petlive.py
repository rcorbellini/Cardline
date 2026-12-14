"""A luta ao vivo (05/12/2026, o pedido do dono): a Reunião dos Filhos, o chefão de evento, o chamado do covil e a Rainha
das Doze viram uma luta só por lugar, a mesma para todo mundo, e as ações entram no segundo exato.

O dono: "pra coisas estilo arena e batalha dos 3 deveria ser mais ao vivo"; e, escolhendo: "ambos ver a mesma", "gosto da
ideia do SSE", "e faz pra os chefes e covis e rainha dos 12 ficar nesse novo modelo". Antes, cada conta simulava a rodada
dela, com o sorteio dela: duas pessoas no mesmo lugar viam lutas diferentes, e trocar o foco no meio refazia a rodada
inteira (a cena pulava, e o dano contava como se o foco novo valesse desde o começo).

- **A rodada é de todos:** a luta de um lugar anda em rodadas de `petdefense.LEVEL_TIME` contadas do começo dela, e cada
  rodada é uma linha de `pet_live` (`fight`, `idx`). O sorteio é o da rodada, não o de uma conta.
- **A sala** é tirada quando a rodada abre (`_room`): todo bichinho acordado no lugar, de todas as contas, com as forças
  daquela hora (o que muda no meio vale na rodada seguinte). Quem a conta não pode ver aparece sem nome (`petdefense.view`).
- **As ações ao vivo** (`inputs`), cada uma no segundo dela: quem chega entra (`entra`), quem vai embora sai (`sai`) e a
  troca de foco da Reunião (`foco`). A luta é refeita com elas, e o que veio antes de cada uma sai igual (os dois motores
  guardam o sorteio de quem entra à parte): a cena não pula, e o dano conta do segundo da ação em diante.
- **O fechamento** (`_close`): quando a rodada acaba, a luta com todas as ações é a de verdade, uma vez só. Na Reunião, a
  vida de cada irmão é a do fim da luta e a queda sai no segundo em que ele caiu na cena; nos chefões, cada conta grava a
  parte do bichinho dela (`petdefense._boss_hit`: no de evento, os pontos com a regra da multidão; no chamado e na Rainha,
  o dano dele, e a vida cai a soma das partes, uma vez só). O que é de cada bichinho (o diário, os combos, o boletim) entra
  quando a conta dele anda (`credit`, em `petdefense.advance`).
- **O aviso** (`bump`, `version`): cada ação e cada fechamento sobem a versão do lugar, e a página, que escuta por SSE
  (`GET /api/pet/ao-vivo`), busca a luta de novo. Como o passado não muda, ela continua do mesmo segundo.
- **As levas da defesa** (09/12/2026, o dono: "agora a única batalha que não é ao vivo é a defesa"): cada lugar da defesa
  tem uma luta sem fim (`waves`), na mesma grade de rodadas, que pausa enquanto um chefão está lá. A sala é todo bichinho
  acordado no lugar, de todas as contas, e luta no nível mais alto entre as contas dela que não estão no muro (`_room_waves`):
  quando ela passa, toda conta até esse nível sobe um (cada uma com o prêmio do nível dela) e quem está acima segura; quando
  ela falha, quem deu o nível fica no muro (com esta sala) e a próxima rodada desce para o seguinte. Sozinho, é a defesa de
  antes. O que é de cada bichinho (o prêmio, o diário, o boletim) entra quando a conta dele anda (`credit_waves`).
- **A virada:** a luta que já tinha dano no modelo de antes começa ao vivo na rodada de agora (`_first`), sem refazer as
  rodadas que as contas já contaram. As rodadas ficam guardadas `KEEP` e saem depois.
"""

from __future__ import annotations

import collections
import json
import math
import sqlite3
import threading
import zlib

from . import auth, feed, notify, pet, petchronicle, petdefense, petgear, petlair, petmetrics, petreunion

L = petdefense.LEVEL_TIME  # o tempo de uma rodada
STEP = petdefense.DT  # o passo das duas lutas: a ação entra no começo de um passo
KEEP = 2 * 86400.0  # quanto as rodadas ficam guardadas
REPLAYS = 12  # as reprises guardadas na memória (cada visita do lugar pede a mesma)

_LOCK = threading.RLock()  # só para o que fica na memória (as versões, as reprises): o banco cuida das rodadas
_FALLS: dict[str, float] = {}  # a hora em que o chefão de cada lugar cai na rodada de agora (`ensure`, `due`)
_VER: dict[str, int] = {}
_REPLAYS: collections.OrderedDict = collections.OrderedDict()


# --- o aviso -------------------------------------------------------------------------------------

def bump(place: str) -> None:
    """A luta deste lugar mudou (uma ação ao vivo, uma rodada que fechou): a página que escuta busca de novo."""
    with _LOCK:
        _VER[place] = _VER.get(place, 0) + 1


def version(place: str) -> int:
    return _VER.get(place, 0)


# --- a luta de cada lugar ------------------------------------------------------------------------

def at(con: sqlite3.Connection, place: str, ts: float) -> dict | None:
    """A luta ao vivo deste lugar em `ts`: a Reunião dos Filhos, se algum irmão está de pé; senão o chefão que está lá (o de
    evento, o chamado do covil ou a Rainha), se ele não caiu. None sem nenhuma. Todos lutam a luta solta (07/12/2026); a rodada
    guardada no cerco (de antes da mudança) fecha no cerco (`_args`)."""
    rv = petreunion.live(con, place, ts)
    if rv:
        return {"key": f"reuniao:{rv['rslot']}", "kind": "reuniao", "place": place, "start": rv["start"], "end": rv["end"], "rv": rv}
    ev = petdefense.event_for(con, place, ts)
    if ev is None:
        return None
    boss = petdefense.present(con, place, ts)
    # o chefão de evento (o periódico), o chamado do covil e a Rainha das Doze lutam na luta solta, como a Reunião (07/12/2026)
    lair = boss.get("owner") is not None and (boss.get("tier") or 0) > 0
    queen = bool(boss.get("queen"))  # a chamada com as doze relíquias, a do painel e a da Reunião (a fase 2, sem dono)
    free = place in petreunion.ROLE_OF and (lair or queen or (bool(ev["synced"]) and boss.get("owner") is None))
    return {"key": f"chefao:{boss['slot']}", "kind": "chefao", "place": place, "start": boss["start"], "end": boss["end"],
            "boss": boss, "synced": bool(ev["synced"]), "free": free, "lair": lair and free, "queen": queen and free}


def waves(place: str) -> dict | None:
    """A luta das levas do lugar (a defesa ao vivo): sem começo nem fim, na grade de `L` contada do zero. None fora da defesa."""
    if place not in petdefense.OF:
        return None
    return {"key": f"levas:{place}", "kind": "levas", "place": place, "start": 0.0, "end": math.inf}


def fight_at(con: sqlite3.Connection, place: str, ts: float) -> dict | None:
    """A luta do lugar em `ts`: a do chefão (a Reunião, o evento, o chamado, a Rainha) ou, sem ele, a das levas."""
    return at(con, place, ts) or waves(place)


def index(F: dict, ts: float) -> int:
    return max(0, int((ts - F["start"]) // L))


def last(F: dict) -> int:
    if math.isinf(F["end"]):  # as levas não acabam
        return 1 << 40
    return max(0, math.ceil((F["end"] - F["start"]) / L - 1e-9) - 1)


def bounds(F: dict, idx: int) -> tuple[float, float]:
    t0 = F["start"] + idx * L
    return t0, max(STEP, min(L, F["end"] - t0))


def _get(con: sqlite3.Connection, F: dict, idx: int) -> sqlite3.Row | None:
    return con.execute("SELECT * FROM pet_live WHERE fight = ? AND idx = ?", (F["key"], idx)).fetchone()


def _here(state: dict, place: str, ts: float) -> bool:
    """Se o bichinho luta no lugar: vivo, lá, fora da expedição e acordado. O morador chamado com o Berrante do rancho luta
    no lugar do chamado (`petdefense.ranch_fighting`)."""
    if (state.get("called") or {}).get("ranch"):
        return petdefense.ranch_fighting(state, place, ts)
    return (not state["dead"] and not state.get("trip") and "goal" not in (state.get("called") or {})
            and state.get("place") == place and not pet.asleep(state, ts))


def _alive(con: sqlite3.Connection, F: dict, ts: float) -> bool:
    """Se a luta ainda está de pé em `ts` (algum irmão, ou o chefão; as levas, sempre)."""
    if F["kind"] == "levas":
        return True
    if F["kind"] == "reuniao":
        return petreunion.live(con, F["place"], ts) is not None
    return petdefense.event_for(con, F["place"], ts - 1e-3) is not None


def _started(con: sqlite3.Connection, F: dict) -> bool:
    """Se a luta já tinha dano antes de entrar no modelo ao vivo."""
    slots = F["rv"]["slots"] if F["kind"] == "reuniao" else [F["boss"]["slot"]]
    return con.execute(f"SELECT 1 FROM pet_boss_hits WHERE slot IN ({','.join('?' * len(slots))}) LIMIT 1", slots).fetchone() is not None


# --- a sala --------------------------------------------------------------------------------------

def _member(con: sqlite3.Connection, F: dict, row: sqlite3.Row, state: dict, now: float) -> dict:
    """O bichinho como lutador desta luta: o da luta solta na Reunião, o da defesa (o kit do evento ou o de verdade) no
    chefão. Com o que a página mostra dele e, no chamado, quem o chamou (o time de cada conta)."""
    items = petgear.worn(con, row["id"])
    if F["kind"] == "levas":  # a defesa: o bichinho como defende, com a força de verdade
        return petdefense.fighter(row, state, items, now, False, F["place"])
    if F["kind"] == "reuniao" or F.get("free"):  # a luta solta (a Reunião, o chefão de evento, o chamado do covil e a Rainha)
        # o evento nivelado; a Reunião e a Rainha de verdade, na escala da Arena (08/12/2026); o covil de verdade, na escala do
        # muro, contra o chefão do grau (o pacote 3 do motor único, 14/12/2026)
        real = F["kind"] == "reuniao" or bool(F.get("queen")) or bool(F.get("lair"))
        m = petreunion.brawler(row, state, items, now, F["place"], level=not real, profile="covil" if F.get("lair") else "chefoes")
        if F["kind"] == "reuniao":  # e o dano entra pela conta côncava, dentro da luta
            m["tame"] = petreunion.tame(m)
        m |= {"awake": True, "auto_k": petreunion.ORDER.index(petreunion.auto_role(row["seed"], state, row["id"]))}
    else:
        m = petdefense.fighter(row, state, items, now, False, F["place"], "evento" if F["synced"] else "pvm")
    called = state.get("called") or {}
    m["called_by"] = called.get("by") if (called.get("until") or 0) > now else None
    m.setdefault("user", row["user_id"])
    if called.get("ranch"):  # o morador do rancho: a parte dele conta à parte, como a de um amigo chamado (`free_points`)
        m["part"] = -row["id"]
    return m


def _in_waves(state: dict, place: str, ts: float) -> bool:
    """Se o bichinho defende o lugar nas levas: vivo, lá, fora da expedição e acordado. O amigo chamado com o Berrante de
    reforço também (ele está lá); o morador chamado do rancho, não (ele vem só para o chefão)."""
    return (not state["dead"] and not state.get("trip") and state.get("place") == place and not pet.asleep(state, ts)
            and not (state.get("called") or {}).get("ranch"))


def _room_waves(con: sqlite3.Connection, F: dict, t0: float, now: float, extra: tuple = ()) -> dict:
    """A sala das levas: quem luta, o nível e o que a rodada pode fazer com cada conta. O nível é o mais alto entre as
    contas da sala que não estão no muro com esta sala (a falha guardada: `fail` com a assinatura dela); sem nenhuma, a sala
    segura sem lutar. O bichinho da conta que dá o nível vai na frente (no Forte, as vidas a mais do cristal são dele). O
    amigo chamado com o Berrante de reforço luta, mas a conta dele não anda aqui. `extra` traz quem está chegando agora (o
    banco ainda guarda o lugar de antes dele)."""
    place = F["place"]
    if at(con, place, t0) or at(con, place, t0 + L - 1e-3):  # o chefão está no lugar: as levas param
        return {"paused": True}
    when = now if now < t0 + L else t0
    found = []
    coming = {r["id"] for r, _ in extra}
    for r in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} AND place = ? ORDER BY id", (place,)).fetchall():
        st = pet._open(r, now)
        if r["id"] not in coming and _in_waves(st, place, when):
            found.append((r, st))
    found += [(r, st) for r, st in extra if _in_waves(st, place, when)]
    found.sort(key=lambda x: x[0]["id"])
    done: dict[int, bool] = {}  # o reforço que já cumpriu (a conta que chamou venceu o nível ou o tempo acabou) não luta mais

    def helping(st: dict) -> bool:
        c = st.get("called") or {}
        if "goal" not in c:
            return True
        if c["by"] not in done:
            host = petdefense.load(con, c["by"], place, now)
            done[c["by"]] = host["best"] >= c["goal"] or t0 >= (c.get("until") or math.inf)
        return not done[c["by"]]

    found = [(r, st) for r, st in found if helping(st)]
    if not found:
        return {"fighters": [], "level": None, "users": {}, "sig": ""}
    visiting = {r["user_id"] for r, st in found if "goal" in (st.get("called") or {})}
    users: dict[str, dict] = {}
    for r, st in found:
        if r["user_id"] in visiting or str(r["user_id"]) in users:
            continue
        d = petdefense.load(con, r["user_id"], place, now)
        users[str(r["user_id"])] = {"level": d["level"], "best": d["best"], "fail": d["state"].get("fail")}
    plain = [petdefense.fighter(r, st, petgear.worn(con, r["id"]), now, False, place) for r, st in found]
    sig = petdefense.room_signature(place, plain)
    key = ",".join(str(r["id"]) for r, _ in found)  # quem está na sala: o muro fica guardado para ela
    idx = index(F, t0)

    def walled(u: dict) -> bool:
        """O muro guardado vale para a mesma sala (os mesmos bichinhos) por `WALL_RETRY` rodadas: as forças mudam um pouco a
        cada minuto (a comida, a alegria, o humor da hora), e guardar pela força exata fazia a sala tentar o muro toda rodada."""
        f = u["fail"]
        return (isinstance(f, list) and len(f) >= 3 and f[0] == u["level"] and f[1] == key
                and 0 <= idx - f[2] < petdefense.WALL_RETRY)

    open_ = [(u["level"], int(k)) for k, u in users.items() if not walled(u)]
    level, host = (max(open_, key=lambda x: (x[0], -x[1])) if open_ else (None, None))
    # todos no muro: a sala segura sem lutar, e a cena mostra a luta do muro mais alto (a mesma que ela perdeu)
    show = level if level is not None else max((u["level"] for u in users.values()), default=None)
    if host is None and users:
        host = max(((u["level"], int(k)) for k, u in users.items()), key=lambda x: (x[0], -x[1]))[1]
    fighters = []
    for (r, st), f in zip(found, plain):
        if r["user_id"] == host and not any(x["owner"] for x in fighters):  # o da conta que dá o nível: o dono da casa
            f = petdefense.fighter(r, st, petgear.worn(con, r["id"]), now, True, place)
        fighters.append(f)
    fighters.sort(key=lambda f: (not f["owner"], f["pet"]))
    if host is not None and petdefense.has_posts(place):  # o Forte: vale a arrumação da conta que dá o nível (a dona da casa)
        chosen = petdefense.load(con, host, place, now)["state"].get("posts") or {}
        head = fighters[:len(petdefense.SLOTS)]
        slots = petdefense.arrange([f["pet"] for f in head], chosen)
        if slots != list(range(len(slots))):
            fighters = [dict(f, post=k) for f, k in zip(head, slots)] + fighters[len(head):]
    for u in users.values():
        u["walled"] = walled(u)
        u.pop("fail")
    return {"fighters": fighters, "level": level, "show": show, "host": host, "users": users, "sig": sig, "key": key}


def _room(con: sqlite3.Connection, F: dict, t0: float, now: float) -> dict:
    """Quem luta quando a rodada abre (todo bichinho acordado no lugar, na ordem do número dele) e o estado da luta."""
    if F["kind"] == "levas":
        return _room_waves(con, F, t0, now)
    place, members = F["place"], []
    when = now if now < t0 + L else t0  # a rodada de agora: acordado agora; a de antes: no começo dela
    found = [(r, pet._open(r, now)) for r in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} AND place = ? ORDER BY id", (place,)).fetchall()]
    found += petdefense.ranch_here(con, place, when)  # os moradores chamados com o Berrante do rancho
    for r, st in sorted(found, key=lambda x: x[0]["id"]):
        if _here(st, place, when):
            members.append(_member(con, F, r, st, now))
    if F["kind"] == "reuniao":
        rv = F["rv"]
        focus: dict[str, str] = {}
        for m in members:
            focus.setdefault(str(m["user"]), petreunion.focus_of(con, rv["rslot"], m["user"]))
        return {"pets": members, "focus": focus, "bros": petreunion.brothers(con, rv, t0), "crowd": petdefense.crowd_k(len(members))}
    ev = petdefense.event_for(con, place, t0) or petdefense.event_for(con, place, now)
    if F.get("free"):  # o chefão sozinho na luta solta: a semana, a fase como fúria e a vida de agora (a barra)
        boss = F["boss"]
        life = petdefense.boss_life(con, boss)
        home, immune, ref = place, None, None
        fresh = 0.0
        if F.get("queen"):  # a Rainha das Doze: a forma da fase de agora (o papel, o golpe, o momento e a defesa do chefão dela).
            # A cabeça nova (12/12/2026) fica presa no momento do filho e imune ao elemento dele até a resposta do time
            # (`open_at`, depois do começo da fase), no máximo os `QUEEN_IMMUNE` segundos da fase
            r = con.execute("SELECT phase_n, phase_at, t0, open_at FROM pet_bosses WHERE slot = ?", (boss["slot"],)).fetchone()
            home = petdefense.queen_form(boss["slot"], (r["phase_n"] if r else None) or 1, boss.get("heads"))
            since = ((r["phase_at"] or r["t0"]) if r else None) or boss["start"]
            tired = r is not None and r["open_at"] is not None and r["open_at"] >= since
            fresh = 0.0 if tired else max(0.0, since + petdefense.QUEEN_IMMUNE - t0)
            el = petdefense.BOSSES[home]["element"]  # a Gosmatriz (cabeça possível na Reunião) não tem elemento: sem imunidade
            immune = [el, fresh] if el and fresh > 0 else None
        elif F.get("lair"):  # o covil: a régua do grau
            ref = petreunion.lair_ref(petlair.level(boss["tier"])) | {"rounds": petlair.ROUNDS}
        spec = petdefense.BOSSES[home]
        bros = [{"k": 0, "slot": boss["slot"], "place": home, "key": spec["key"], "label": boss.get("label") or spec["label"],
                 "element": spec.get("element"), "role": petreunion.ROLE_OF[home], "hp": 1.0, "hp_max": 1.0, "alive": True,
                 "power": boss.get("power", 1.0)}]  # a potência da sessão do painel: o golpe dele bate tantas vezes mais
        calm = bool(boss.get("reunion"))  # a Rainha da Reunião: cada cabeça entra sem fúria (11/12/2026, o dono)
        event = petreunion.solo_event(home, petdefense._boss_affixes(boss, life, t0), 1 if calm else ev["phase"], False if calm else bool(ev["fury"]),
                                      ref, immune)
        if F.get("queen"):  # ela bate do jeito que ela é: o golpe tem o tamanho dela, seja qual for a sala (08/12/2026, o dono)
            event |= {"mid": petlair.QUEEN_MID, "queen": True} | ({"fresh": fresh} if fresh > 0 else {})
        return {"pets": members, "bros": bros, "event": event, "crowd": len(members), "life": life["hp"], "hp_max": life["hp_max"]}
    if ev["synced"]:
        level = petdefense.EVENT_LEVEL
    else:  # o chamado: o nível de defesa do meio da sala no lugar (cada conta usava o dela)
        users = sorted({m["user"] for m in members})
        levels = sorted(r[0] for r in con.execute(f"SELECT level FROM pet_defense WHERE place = ? AND user_id IN ({','.join('?' * len(users))})",
                                                     (place, *users))) if users else []
        level = levels[(len(levels) - 1) // 2] if levels else 1
    return {"fighters": members, "ev": ev, "level": level, "crowd": len(members)}


def _thaw(m: dict) -> dict:
    """O lutador que voltou do JSON: o laço é por número de bichinho (o JSON guarda a chave como texto)."""
    m = dict(m)
    if m.get("bonds"):
        m["bonds"] = {int(k): v for k, v in m["bonds"].items()}
    return m


def _aim(focus: str, auto_k: int, alive: list[int]) -> int:
    """O irmão do foco (no Automático, o da personalidade); o caído passa para o próximo de pé, na ordem dos papéis."""
    k = auto_k if focus == "auto" else petreunion.ORDER.index(focus)
    n = len(petreunion.ORDER)
    return next((j for j in [*range(k, n), *range(k)] if j in alive), k) if alive else k


def _args(F: dict, row: sqlite3.Row) -> dict:
    """A sala e as ações da rodada como o motor quer: quem entrou vai no fim da lista, com o segundo dele."""
    room, inputs = json.loads(row["room"]), json.loads(row["inputs"])
    moves: list[tuple] = []
    if F["kind"] == "levas":  # a defesa: quem chega entra acordado no segundo dele, quem sai sai
        if room.get("paused"):
            return {"paused": True, "members": [], "inputs": [], "fighters": []}
        fighters = [_thaw(f) for f in room["fighters"]]
        for e in inputs:
            if e[1] == "entra":
                fighters.append(_thaw(e[2]) | {"awake": False, "join": e[0]})
                moves.append((e[0], "entra", len(fighters) - 1))
            elif e[1] == "sai":
                i = max((j for j, f in enumerate(fighters) if f["pet"] == e[2]), default=None)
                if i is not None:
                    moves.append((e[0], "sai", i))
        return {"fighters": fighters, "level": room["level"], "show": room.get("show", room["level"]), "users": room["users"],
                "sig": room["sig"], "inputs": moves, "members": fighters, "waves": True}
    free = F["kind"] != "reuniao" and "pets" in room  # o formato é o da rodada guardada: a que abriu no cerco fecha no cerco, e vice-versa
    if F["kind"] == "reuniao":
        pets = [_thaw(p) for p in room["pets"]]
        focus = {int(u): f for u, f in room["focus"].items()}
        alive = [b["k"] for b in room["bros"] if b["alive"]]
        for e in inputs:
            if e[1] == "entra":
                pets.append(_thaw(e[2]) | {"join": e[0]})
                focus.setdefault(e[2]["user"], e[3])
            elif e[1] == "sai":
                i = max((j for j, p in enumerate(pets) if p["pet"] == e[2]), default=None)
                if i is not None:
                    moves.append((e[0], "sai", i))
            elif e[1] == "ordem":
                moves.append(tuple(e))
            elif e[1] == "foco":
                k = petreunion.ORDER.index(e[3]) if e[3] != "auto" else 0
                moves.append((e[0], "foco", e[2], _aim(e[3], k, alive), e[3] == "auto"))
        start = {}  # o foco de cada conta quando o bichinho dela entra na rodada (o do começo, ou o que ela trouxe)
        for p in pets:
            start[p["pet"]] = focus.get(p["user"], "auto")
        aim = [_aim(start[p["pet"]], p["auto_k"], alive) for p in pets]
        auto = [start[p["pet"]] == "auto" for p in pets]
        return {"pets": pets, "aim": aim, "auto": auto, "bros": room["bros"], "crowd": room["crowd"], "inputs": moves, "members": pets, "command": room.get("command")}
    if free:  # o chefão de evento e o chamado na luta solta: todos nele, no Automático (a Provocação do Escudo chama todos)
        pets = [_thaw(p) for p in room["pets"]]
        for e in inputs:
            if e[1] == "entra":
                pets.append(_thaw(e[2]) | {"join": e[0]})
            elif e[1] == "sai":
                i = max((j for j, p in enumerate(pets) if p["pet"] == e[2]), default=None)
                if i is not None:
                    moves.append((e[0], "sai", i))
        return {"pets": pets, "aim": [0] * len(pets), "auto": [True] * len(pets), "bros": room["bros"], "crowd": room["crowd"],
                "event": room["event"], "life": room["life"], "hp_max": room["hp_max"], "inputs": moves, "members": pets, "free": True}
    fighters = [_thaw(f) for f in room["fighters"]]
    for e in inputs:
        if e[1] == "entra":
            fighters.append(_thaw(e[2]) | {"awake": False, "join": e[0]})
            moves.append((e[0], "entra", len(fighters) - 1))
        elif e[1] == "sai":
            i = max((j for j, f in enumerate(fighters) if f["pet"] == e[2]), default=None)
            if i is not None:
                moves.append((e[0], "sai", i))
    return {"fighters": fighters, "ev": room["ev"], "level": room["level"], "crowd": room["crowd"], "inputs": moves, "members": fighters}


def _salt(F: dict, idx: int, members: list[dict]) -> str:
    """O sorteio da rodada. Na Reunião, um por rodada (como antes, a hora da rodada). No chefão, o da sala do começo (como
    antes era o do time): a mesma sala dá a mesma luta, e a prévia do chamado (`forecast`) faz a mesma conta."""
    if F["kind"] == "reuniao" or F.get("free"):
        return f"{F['key']}:{idx}"
    return f"{F['key']}:" + petdefense.signature([m for m in members if not m.get("join")])


def _run(F: dict, row: sqlite3.Row, record: bool = False) -> dict:
    """A rodada com todas as ações que ela tem até agora."""
    a = _args(F, row)
    if F["kind"] == "levas":
        if a.get("paused") or not a["fighters"]:  # o chefão no lugar, ou ninguém: sem luta
            return {"held": True}
        if a["level"] is None:  # todos no muro: a sala segura sem lutar; a cena (só ela) repete a luta do muro mais alto
            if record and a.get("show") is not None:
                return petdefense.simulate(F["place"], a["show"], a["fighters"], True, seed=a["sig"], inputs=a["inputs"], shared=True) | {"held": True}
            return {"held": True}
        # o sorteio é o da sala (o nível e quem estava quando ela abriu): a mesma sala no mesmo nível dá sempre a mesma luta, e
        # a falha guardada vale até a sala mudar
        return petdefense.simulate(F["place"], a["level"], a["fighters"], record, seed=a["sig"], inputs=a["inputs"], shared=True)
    salt = _salt(F if a.get("free") or F["kind"] == "reuniao" else dict(F, free=False), row["idx"], a["members"])
    if F["kind"] == "reuniao":
        return petreunion.fight(a["pets"], a["aim"], a["auto"], a["bros"], salt, a["crowd"], row["length"], record, a["inputs"], a["command"])
    if a.get("free"):
        return petreunion.fight(a["pets"], a["aim"], a["auto"], a["bros"], salt, 1.0, row["length"], record, a["inputs"], event=a["event"])
    return petdefense.simulate(F["place"], a["level"], a["fighters"], record, event=a["ev"], siege=True, seed=salt, inputs=a["inputs"], shared=True)


def _share_support(points: dict, aid: dict) -> dict:
    """Reparte a participação existente da rodada. Cura e proteção não tiram vida extra do chefão."""
    total, help_ = sum(points.values()), sum(aid.values())
    if total <= 0 or help_ <= 0:
        return points
    # Até um quinto dos pontos pelo apoio efetivo. Um socorro pequeno dá uma parte pequena.
    pool = min(.2, help_ / (help_ + total))
    return {u: value * (1 - pool) + total * pool * aid.get(u, 0.0) / help_ for u, value in points.items()}


def free_points(a: dict, res: dict, length: float) -> dict[int, float]:
    """Na luta solta, o quanto cada conta tira da vida na rodada, pela parte do bichinho dela (o dano dele, menos a cura do
    chefão). No chefão de evento, a conta côncava do evento (`petdefense.free_points`) com a regra da multidão da sala do
    começo; no chamado do covil, o dano dele (com a força de verdade contra o grau) na vida do grau, somado uma vez; na
    Rainha, a conta côncava na escala da Arena (`petlair.QUEEN_REF`), somada sem a regra da multidão."""
    net = res["net"][0]
    own: dict[int, float] = {}  # a parte de cada conta; o morador chamado com o Berrante do rancho tem a dele (`part`), como um amigo
    user_of: dict[int, int] = {}
    for p, r in zip(a["pets"], res["pets"]):
        key = p.get("part") or p["user"]
        user_of[key] = p["user"]
        own[key] = own.get(key, 0.0) + sum(r["dealt"]) * net
    ev = a.get("event") or {}
    if ev.get("queen"):  # a Rainha: a conta côncava do evento na escala da Arena, e o time soma (sem a regra da multidão)
        k = length / L
        parts = {u: (d / petlair.QUEEN_REF) ** petdefense.FREE_EXPONENT * k if d > 0 else 0.0 for u, d in own.items()}
    elif ev.get("ref"):  # o covil: a vida do grau é `petlair.ROUNDS` rodadas do dano por segundo da escala dele (`lair_ref`)
        dps = ev["ref"].get("dps") or petreunion.lair_ref(ev["ref"]["level"])["dps"]  # a rodada aberta antes de 14/12 não o guardou
        k = a["hp_max"] / (ev["ref"].get("rounds", petlair.ROUNDS) * L * dps)
        parts = {u: d * k for u, d in own.items()}
    else:
        k = petdefense.crowd_k(a["crowd"]) * length / L
        parts = {u: petdefense.free_points(d) * k for u, d in own.items()}
    out: dict[int, float] = {}  # cada parte volta para a conta dona dela (o prêmio é um por conta)
    help_ = collections.Counter()
    for p, r in zip(a["pets"], res["pets"]):
        help_[p.get("part") or p["user"]] += r.get("support", 0.0)
    # A fração usa pontos na mesma unidade do dano, mesmo nos eventos com escala côncava.
    if sum(own.values()) and sum(help_.values()):
        ratio = sum(parts.values()) / sum(own.values())
        parts = _share_support(parts, {u: value * ratio for u, value in help_.items()})
    for key, v in parts.items():
        out[user_of[key]] = out.get(user_of[key], 0.0) + v
    return out


def _cross(cum: list, life: float, total: float) -> float | None:
    """O segundo da rodada em que a vida acaba. Quando a rodada tira mais que a vida, cada golpe tira a sua parte da vida
    (não dos pontos), e ele cai no golpe que completa o dano da rodada: a barra da página chega a zero no mesmo segundo
    (`petBossBarHtml`; o dono, 30/11/2026: a barra zerava no primeiro golpe). Pela parte dos pontos, o chamado bem abaixo
    da beira caía no primeiro segundo, e a barra e o momento dele seguiam a rodada inteira (07/12/2026)."""
    end = cum[-1][1] if cum else 0.0
    if end <= 0 or total < life:
        return None
    return next((t for t, c in cum if c >= end - 1e-9), cum[-1][0])


def forecast(con: sqlite3.Connection, F: dict, row: sqlite3.Row, state: dict, now: float, extra: tuple = ()) -> float:
    """O quanto a vida do chefão cai numa rodada pela conta de `row` (a prévia do chamado): a sala do lugar agora, com ele
    e com os bichinhos de `extra` (que ainda não estão lá), na mesma luta e na mesma conta do fechamento, sem gravar nada."""
    t0, length = bounds(F, index(F, now))
    room = _room(con, F, t0, now)
    members = list(room["pets"] if F.get("free") else room["fighters"])
    have = {m["pet"] for m in members}
    if row["id"] not in have and _here(state, F["place"], now):
        members.append(_member(con, F, row, state, now))
    for r, s in extra:
        if r["id"] not in have:
            members.append(_member(con, F, r, s, now))
    members = [_thaw(m) for m in sorted(json.loads(json.dumps(members)), key=lambda m: m["pet"])]  # como a sala guardada
    mine = [i for i, m in enumerate(members) if m["pet"] == row["id"]]
    if not mine:
        return 0.0
    if F.get("free"):  # o chefão de evento na luta solta: a mesma luta e a mesma conta do fechamento
        n = len(members)
        a = {"pets": members, "crowd": len(members), "event": room["event"], "hp_max": room["hp_max"]}
        res = petreunion.fight(members, [0] * n, [True] * n, room["bros"], _salt(F, index(F, now), members), 1.0, length, event=room["event"])
        return free_points(a, res, length).get(row["user_id"], 0.0) / F["boss"].get("power", 1.0)  # a vida que cai (a potência da sessão)
    res = petdefense.simulate(F["place"], room["level"], members, event=room["ev"], siege=True, seed=_salt(F, 0, members), shared=True)
    boss = F["boss"]
    life = petdefense.boss_life(con, boss)
    aff = petdefense._boss_affixes(boss, life, now)
    if room["ev"]["synced"]:
        own = _sum([res["by_post"][i] for i in mine])
        felt = petdefense.boss_felt(boss, room["ev"]["phase"], aff, own["combo"], own["by"] or None, own["solo"])
        return petdefense.event_points(felt) * petdefense.crowd_k(len(members)) * length / L / boss.get("power", 1.0)
    own = _sum([res["by_post"][i] for i in mine])  # o chamado e a Rainha: o que o bichinho dela tirou, somado uma vez
    return petdefense.boss_felt(boss, room["ev"]["phase"], aff, own["combo"], own["by"] or None, own["solo"]) * length / L / boss.get("power", 1.0)


def recorded(F: dict, row: sqlite3.Row) -> dict:
    """A rodada com a reprise, guardada na memória enquanto as ações dela não mudam."""
    key = (F["key"], row["idx"], zlib.crc32(row["room"].encode()), row["inputs"])  # a sala entra na chave: outra sala, outra luta
    with _LOCK:
        if key in _REPLAYS:
            _REPLAYS.move_to_end(key)
            return _REPLAYS[key]
    res = _run(F, row, True)
    with _LOCK:
        _REPLAYS[key] = res
        while len(_REPLAYS) > REPLAYS:
            _REPLAYS.popitem(last=False)
    return res


def left_at(a: dict) -> dict[int, float]:
    """Quando cada lutador saiu (o índice: o segundo)."""
    return {e[2]: e[0] for e in a["inputs"] if e[1] == "sai"}


# --- abrir, fechar e andar ------------------------------------------------------------------------

def _open(con: sqlite3.Connection, F: dict, idx: int, now: float) -> sqlite3.Row:
    t0, length = bounds(F, idx)
    room = _room(con, F, t0, now)
    if F["kind"] == "reuniao" and idx:
        previous = _get(con, F, idx - 1)
        if previous and previous["result"]:
            room["command"] = json.loads(previous["result"]).get("command")
    con.execute("INSERT OR IGNORE INTO pet_live(fight, idx, place, t0, length, room) VALUES (?, ?, ?, ?, ?, ?)",
                (F["key"], idx, F["place"], t0, length, json.dumps(room)))
    return _get(con, F, idx)


def _first(con: sqlite3.Connection, F: dict, now: float) -> int:
    """A primeira rodada desta luta no modelo ao vivo: a primeira guardada; numa luta nova, o começo dela (até `CAP` para
    trás); numa que já tinha dano no modelo de antes, a de agora."""
    got = con.execute("SELECT MIN(idx) FROM pet_live WHERE fight = ?", (F["key"],)).fetchone()[0]
    if got is not None:
        return got
    if F["kind"] == "levas":  # as levas começam agora: o que veio antes é da defesa de cada conta
        return index(F, now)
    con.execute("DELETE FROM pet_live WHERE t0 < ?", (now - KEEP,))  # as rodadas velhas saem quando uma luta nova começa
    cur = min(index(F, now), last(F))
    return cur if _started(con, F) else max(0, cur - int(petdefense.CAP // L))


def _upto(con: sqlite3.Connection, F: dict, idx: int, now: float) -> sqlite3.Row | None:
    """Fecha, em ordem, as rodadas antes de `idx` e devolve a `idx` (aberta se preciso). None se a luta acabou antes dela
    ou se ela é de antes do modelo ao vivo."""
    first = _first(con, F, now)
    if idx < first:
        return None
    top = con.execute("SELECT MAX(idx) FROM pet_live WHERE fight = ? AND closed IS NOT NULL", (F["key"],)).fetchone()[0]
    begin = first if top is None else top + 1
    if F["kind"] == "levas":  # a defesa anda até `CAP` sem ninguém: o que passou disso não volta (como antes, em cada conta)
        begin = max(begin, idx - int(petdefense.CAP // L))
    for i in range(begin, idx):
        row = _get(con, F, i) or _open(con, F, i, now)
        _close(con, F, row, now)
        t0, length = bounds(F, i)
        if not _alive(con, F, t0 + length):
            return None
    return _get(con, F, idx) or _open(con, F, idx, now)


def ensure(con: sqlite3.Connection, F: dict, now: float) -> sqlite3.Row | None:
    """A rodada de agora, com as de antes fechadas; None se a luta acabou. Sem trava no processo: abrir é `INSERT OR IGNORE`
    e fechar é uma vez só (`_close`); quem chega junto espera a escrita do outro no banco. A rodada em que o chefão (ou o
    último irmão da Reunião) já caiu fecha agora, sem esperar o fim dela (`_fall`)."""
    row = _upto(con, F, min(index(F, now), last(F)), now)
    if row is None or row["closed"] is not None or F["kind"] == "levas":
        return row
    t = _fall(F, row)
    if t is None:
        return row
    if now < t:  # cai mais adiante nesta rodada: o aviso (`due`) fecha na hora certa, mesmo sem ninguém pedir
        with _LOCK:
            _FALLS[F["place"]] = t
        return row
    _close(con, F, row, now, ended=t)
    with _LOCK:
        _FALLS.pop(F["place"], None)
    return None


def _fall(F: dict, row: sqlite3.Row) -> float | None:
    """Quando a luta acaba dentro desta rodada (a hora), pela luta com as ações até agora: o chefão no golpe que zera a vida
    (`_cross`, a mesma conta da barra), a Reunião na queda do último irmão de pé. None se ela passa da rodada.

    O jogo é ao vivo e o prêmio sai na queda (10/12/2026, o dono: "assim como o prêmio vem na mesma hora esses efeitos
    deveriam se encerrar na hora"): antes, a queda só ia ao banco no fim da rodada (até `L` segundos depois), e até lá o
    chefão seguia no mapa e o lugar seguia fechado para outro chamado. O que vem depois da queda não muda o que veio antes
    (a luta é refeita com as ações, e o passado sai igual), então fechar na queda dá o mesmo resultado."""
    a, res = _args(F, row), recorded(F, row)
    if F["kind"] == "reuniao":
        up = [b["k"] for b in a["bros"] if b["alive"]]
        downs = [b["down"] for b in res["bros"] if b["k"] in up]
        return row["t0"] + max(downs) if up and len(downs) == len(up) and all(d is not None for d in downs) else None
    if not a.get("free"):  # a rodada guardada no cerco fecha no fim dela, como sempre
        return None
    total = sum(free_points(a, res, row["length"]).values()) / F["boss"].get("power", 1.0)
    t_c = _cross(res.get("cum", []), a["life"], total)
    return None if t_c is None else row["t0"] + t_c


def settle(con: sqlite3.Connection, place: str, now: float) -> None:
    """Fecha a rodada do chefão deste lugar se ele já caiu nela: quem olha o mapa, chama o covil ou marca uma sessão vê a
    queda na hora, mesmo que ninguém esteja olhando a luta. Só fecha a rodada de agora que já está aberta: olhar não abre
    rodada nenhuma (a sala dela é tirada quando a luta é pedida, `ensure`)."""
    F = at(con, place, now)
    if F is None:
        return
    row = _get(con, F, min(index(F, now), last(F)))
    if row is None or row["closed"] is not None:
        return
    behind = con.execute("SELECT 1 FROM pet_live WHERE fight = ? AND idx < ? AND closed IS NULL LIMIT 1", (F["key"], row["idx"])).fetchone()
    if behind is not None:  # uma rodada de antes ainda por fechar: as rodadas fecham em ordem, quando a luta é pedida
        return
    t = _fall(F, row)
    if t is not None and now >= t:
        with con:
            ensure(con, F, now)


def due(place: str | None, now: float) -> bool:
    """Se a luta deste lugar tem uma queda marcada que já passou: o aviso ao vivo que pergunta primeiro fica com ela e fecha
    a rodada (`settle`); os outros só recebem a versão nova."""
    with _LOCK:
        t = _FALLS.get(place) if place else None
        if t is None or now < t:
            return False
        del _FALLS[place]
        return True


def passed(con: sqlite3.Connection, F: dict, cursor: float, now: float) -> tuple[float, dict | None] | None:
    """Para a conta que anda: a rodada da luta onde `cursor` está (a primeira, se a luta começa depois), fechada. Devolve o
    fim dela e o resultado (None se não houve rodada ao vivo nela), ou None se ela ainda não acabou."""
    idx = min(index(F, cursor), last(F))
    t0, length = bounds(F, idx)
    end = t0 + length
    if end > now:  # só a rodada que fechou na queda do chefão (`ensure`) acaba antes do fim dela
        row = _get(con, F, idx)
        result = json.loads(row["result"]) if row is not None and row["result"] else None
        if result is None or result.get("ended") is None or result["ended"] > now:
            return None
        return result["ended"], result
    row = _upto(con, F, idx, now)
    if row is None:
        return end, None
    if row["closed"] is None:
        _close(con, F, row, now)
        row = _get(con, F, idx)
    result = json.loads(row["result"]) if row["result"] else None
    return (result or {}).get("ended") or end, result


def finish(con: sqlite3.Connection, key: str, place: str, end: float, now: float) -> None:
    """Fecha as rodadas que faltam da luta `key`, que acabou em `end`: o prêmio sai na hora e precisa da conta de todos,
    mesmo de quem ainda não andou (antes, a varredura fazia isso nos 20 min de espera)."""
    F = at(con, place, end - 1e-3)
    if F is not None and F["key"] == key and now >= end:
        passed(con, F, end - 1e-3, now)


def _close(con: sqlite3.Connection, F: dict, row: sqlite3.Row, now: float, ended: float | None = None) -> None:
    """A rodada acabou: a luta com todas as ações vale, uma vez só. `ended` é a hora da queda, quando ela fecha antes do fim
    (`ensure`): as contas andam dali, e a defesa volta no segundo seguinte."""
    if row["closed"] is not None or not con.execute("UPDATE pet_live SET closed = ? WHERE fight = ? AND idx = ? AND closed IS NULL",
                                                    (now, F["key"], row["idx"])).rowcount:
        return
    a, res = _args(F, row), _run(F, row)
    result = (_close_waves(con, F, row, a, res) if F["kind"] == "levas" else _close_reunion(con, F, row, a, res) if F["kind"] == "reuniao"
              else _close_free(con, F, row, a, res) if a.get("free") else _close_boss(con, F, row, a, res))
    if ended is not None:
        result["ended"] = ended
    con.execute("UPDATE pet_live SET result = ? WHERE fight = ? AND idx = ?", (json.dumps(result), F["key"], row["idx"]))
    if F["kind"] == "chefao":  # a sessão do painel (ou a trombeta) cujo chefão caiu acaba na queda
        from . import petsessions
        petsessions.end_fallen(con, now)
    bump(F["place"])


def _close_reunion(con: sqlite3.Connection, F: dict, row: sqlite3.Row, a: dict, res: dict) -> dict:
    """A Reunião: cada irmão fica com a vida do fim da luta e cai no segundo em que caiu nela; a parte de cada conta em cada
    um (o dano dela, menos o que a cura devolveu) vai para o prêmio, e quem lutou fica na presença de cada queda."""
    rv, t0 = F["rv"], row["t0"]
    end = t0 + row["length"]
    B = {b["k"]: b for b in res["bros"]}
    part: dict[int, list[float]] = collections.defaultdict(lambda: [0.0] * len(petreunion.ORDER))
    combat: dict[int, dict] = {}
    aid = collections.Counter()
    for p, r in zip(a["pets"], res["pets"]):
        for k, dealt in enumerate(r["dealt"]):
            if k in B and dealt > 0:
                part[p["user"]][k] += dealt * res["net"][k] * B[k]["pts"]
        stats = combat.setdefault(p["user"], {"taken": 0.0, "healed": 0.0, "combos": 0, "falls": 0})
        if not p.get("part") or "pet" not in stats:  # o ativo da conta, quando ele luta; senão, o morador chamado
            stats["pet"] = p["pet"]
        stats["taken"] += r["taken"]
        stats["healed"] += r["healed"]
        aid[p["user"]] += r.get("support", 0.0)
        stats["support"] = stats.get("support", 0) + r.get("support", 0.0)
        stats["combos"] += len(r["combos"])
        stats["falls"] += r["falls"]
    total_dmg = sum(sum(r["dealt"]) for r in res["pets"])
    if total_dmg and sum(aid.values()):
        for k in B:
            points = {u: part[u][k] for u in combat}
            ratio = sum(points.values()) / total_dmg
            for u, value in _share_support(points, {u: v * ratio for u, v in aid.items()}).items():
                part[u][k] = value
    for k, b in B.items():
        slot = rv["slots"][k]
        con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, sync_v, peak) VALUES (?, ?, ?, ?, ?, ?, 1, 0)"
                    " ON CONFLICT(slot) DO NOTHING", (slot, rv["place"], petreunion.HP, petreunion.HP, petdefense._iso(rv["start"]), petdefense._iso(rv["end"])))
        for u, pts in part.items():
            if pts[k] <= 0:
                continue
            total = sum(pts) or 1.0
            con.execute("INSERT INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos) VALUES (?, ?, ?, ?, ?)"
                        " ON CONFLICT(slot, user_id) DO UPDATE SET dmg = dmg + excluded.dmg, combos = combos + excluded.combos, pet_id = excluded.pet_id",
                        (slot, u, combat[u]["pet"], pts[k], round(combat[u]["combos"] * pts[k] / total)))
            con.execute("UPDATE pet_bosses SET peak = MAX(COALESCE(peak, 0), ?) WHERE slot = ?", (pts[k], slot))
        con.execute("UPDATE pet_bosses SET hp = ? WHERE slot = ? AND done IS NULL", (max(0.0, b["hp"]), slot))
        if b["down"] is not None and con.execute("UPDATE pet_bosses SET hp = 0, done = ? WHERE slot = ? AND done IS NULL",
                                                 (t0 + b["down"], slot)).rowcount:
            spec_ = petdefense.BOSSES[rv["trio"][k]]
            for h in con.execute("SELECT user_id FROM pet_boss_hits WHERE slot = ?", (slot,)).fetchall():
                notify.add(con, h["user_id"], "pet", f"Na Reunião dos Filhos, {petdefense.boss_the(spec_)} caiu {petdefense.IN[rv['place']]}! "
                           "O prêmio vem num baú só, o da Reunião, quando ela acabar. Estar lutando em cada queda vale um terço do ovo.",
                           link="#/inicio/bichinho?aba=lugares")
    for u, stats in combat.items():
        petreunion.seen(con, rv, u, end)
        petreunion.record_combat(con, rv["rslot"], u, stats)
    petreunion.descend(con, rv)  # o último caiu dentro da janela: a Rainha das Doze desce no mesmo lugar (a fase 2)
    return {"pets": {str(p["pet"]): {"user": p["user"], "dealt": [round(x, 2) for x in r["dealt"]], "combos": r["combos"], "falls": r["falls"],
                                    **({"support": round(r["support"], 2)} if r.get("support") else {})}
                     for p, r in zip(a["pets"], res["pets"])},
            "names": {str(p["pet"]): p["name"] for p in a["pets"]}, "command": res["command"]}


def _close_waves(con: sqlite3.Connection, F: dict, row: sqlite3.Row, a: dict, res: dict) -> dict:
    """As levas: o nível de cada conta anda aqui, uma vez, porque a sala da rodada seguinte depende dele. Passou: toda conta
    até o nível da sala sobe um (o prêmio é o do nível dela, quando ela andar), e quem está acima segura. Falhou: quem deu o
    nível fica no muro com esta sala, e quem estava abaixo segura a rodada. A linha das métricas (`pet_rounds`) sai aqui."""
    place, end = F["place"], row["t0"] + row["length"]
    if a.get("paused"):
        return {"paused": True}
    room = json.loads(row["room"])
    level, users, sig = room["level"], room["users"], room["sig"]
    held = res.get("held", False)
    passed = None if held else bool(res["passed"])
    # o troféu da Arena (09/12/2026, o dono escolheu): com o campeão do dia na sala, a cada `TROPHY_EVERY` rodadas vencidas a
    # conta sobe um nível a mais (o ritmo das levas mais curtas de antes, que a sala de relógio único não tem)
    holders = pet.arena_holders(con, end) if passed else set()
    trophy = bool(holders) and any(f["user"] in holders for f in a["fighters"])
    outcome: dict[str, dict] = {}
    for u, info in users.items():
        d = petdefense.load(con, int(u), place, end)
        mine = d["level"]  # o de agora (a sala guardou o da abertura; entre as duas, só esta rodada mexe)
        if passed and mine <= level:
            outcome[u] = {"from": mine, "to": mine + 1, "best": d["best"], "outcome": "passou"}
            d["best"] = max(d["best"], mine)
            d["level"] = mine + 1
            if trophy:
                d["state"]["trophy_n"] = d["state"].get("trophy_n", 0) + 1
                if d["state"]["trophy_n"] >= petdefense.TROPHY_EVERY:
                    d["state"]["trophy_n"] -= petdefense.TROPHY_EVERY
                    outcome[u].update(to=mine + 2, extra=True)
                    d["best"] = max(d["best"], mine + 1)
                    d["level"] = mine + 2
            for k in ("fail", "fail_time", "fail_res"):
                d["state"].pop(k, None)
        elif passed is False and mine == level:
            outcome[u] = {"from": mine, "to": mine, "best": d["best"], "outcome": "muro"}
            d["state"]["fail"] = [mine, room.get("key", sig), index(F, row["t0"])]  # o muro desta sala, desde esta rodada
            d["state"]["fail_res"] = {"kills": res["kills"], "leaks": res["leaks"], "lives": res["lives"], "lives_max": res["lives_max"],
                                      "time": res["time"], "survival": res["survival"], "falls": sum(res.get("falls_by") or []),
                                      "combos": sum(res["combos"].values()),
                                      "pets": {str(f["pet"]): (res.get("falls_by") or [])[i] if i < len(res.get("falls_by") or []) else 0
                                               for i, f in enumerate(a["fighters"])}}  # o muro guardado: as rodadas seguradas contam como esta
            if "survivor_limit" in res:
                d["state"]["fail_res"]["survivor_limit"] = res["survivor_limit"]
        else:  # acima do nível da sala, ou abaixo dela numa sala que não passou, ou todos no muro
            outcome[u] = {"from": mine, "to": mine, "best": d["best"], "outcome": "segurou"}
        petdefense.store(con, d, end)  # lida agora: o `since` (o crédito da conta) fica como estava
    members = a["fighters"]
    stats = res.get("post_stats") or [{} for _ in members]
    by_post = res.get("by_post") or [{} for _ in members]
    pets = {str(f["pet"]): {"user": f["user"], "element": f["element"], "owner": bool(f.get("owner")),
                            "joined": f.get("join"), "stats": stats[i] if i < len(stats) else {},
                            "combos": (by_post[i] if i < len(by_post) else {}).get("combos", 0),
                            "kinds": (by_post[i] if i < len(by_post) else {}).get("kinds", {}),
                            "mates": (by_post[i] if i < len(by_post) else {}).get("mates", {}),
                            "falls": (res.get("falls_by") or [0] * len(members))[i] if i < len(res.get("falls_by") or []) else 0,
                            "dps": round(f["dmg"] * f["rate"], 1), "hp": round(f.get("hp", 0.0), 1)}
            for i, f in enumerate(members)}
    team = None if held else {"kills": res["kills"], "leaks": res["leaks"], "lives": res["lives"], "lives_max": res["lives_max"],
                              "time": res["time"], "survival": res["survival"], "falls": sum(res.get("falls_by") or []),
                              "combos": sum(res["combos"].values())}
    if members:
        challenge = petdefense.special(level) if level is not None else None
        petmetrics.round_row(con, end, place, petdefense.map_type(place), level, passed, held, None if held else res["time"],
                             len(members), len({f["user"] for f in members}), team and team["kills"], team and team["leaks"],
                             team and team["falls"], level is not None and level % 10 == 0,
                             "+".join(challenge["keys"]) if challenge else None, petdefense.grade(level) if level is not None else None,
                             {"pets": pets, "users": outcome, "sig": sig} |
                             ({"survivor_limit": res["survivor_limit"]} if "survivor_limit" in res else {}))
        if not held and level is not None:
            first = con.execute("SELECT * FROM pets WHERE id = ?", (members[0]["pet"],)).fetchone()
            if first is not None:
                petdefense._measure(con, first, place, level, members, res, end)
    return {"waves": True, "level": level, "passed": passed, "held": held, "users": outcome, "pets": pets,
            "names": {str(f["pet"]): f["name"] for f in members}, "team": team}


def credit_waves(con: sqlite3.Connection, row: sqlite3.Row, state: dict, d: dict, F: dict, result: dict, ts: float,
                 tally=None) -> bool:
    """O que a rodada das levas deixa na conta, quando ela anda: o prêmio do nível que ela passou (ou o de segurar o muro),
    os combos e o laço do bichinho dela, a linha do diário e o boletim da hora. O nível já andou no fechamento."""
    mine = (result.get("users") or {}).get(str(row["user_id"]))
    if mine is None:
        return False
    place, st = F["place"], d["state"]
    team = result.get("team") or (st.get("fail_res") if mine["outcome"] == "segurou" and st.get("fail", [None])[0] == mine["from"] else None)
    pets = result.get("pets") or {}
    me = pets.get(str(row["id"]))
    coins, gear, lost = state["coins"], len(petdefense._away(d)["gear"]), []
    seen = None  # quem a conta não vê aparece sem nome também no diário (o combo, o laço): só "um bichinho"
    if any(p["user"] != row["user_id"] for p in pets.values()):
        me_ = auth.get_user(con, row["user_id"])
        seen = feed.visible(con, me_) if me_ else set()
    names = [{"pet": int(k), "name": v if seen is None or pets[k]["user"] in seen else "um bichinho", "user": pets[k]["user"]}
             for k, v in (result.get("names") or {}).items() if k in pets]
    fighters = [x for x in names if x["pet"] == row["id"]] + [x for x in names if x["pet"] != row["id"]]
    if mine["outcome"] == "passou":
        team_ = fighters or [{"pet": row["id"], "user": row["user_id"]}]
        petdefense._reward(con, row, state, dict(d, level=mine["from"], best=mine["best"]), team_, ts, lost)
        if mine.get("extra"):  # o nível a mais do troféu da Arena, com o prêmio dele
            petdefense._reward(con, row, state, dict(d, level=mine["from"] + 1, best=max(mine["best"], mine["from"])), team_, ts, lost)
    else:
        petdefense._farm(con, row, state, d, 1, ts, lost)
    if me and me.get("combos"):
        petdefense._combos(con, row, state, names, {"combos": me["kinds"], "mates": {int(k): v for k, v in me["mates"].items()},
                                                    "combo_pets": {}}, place, ts)
    if team is not None:
        st["log"] = ([{"level": mine["from"], "room": result["level"], "passed": mine["outcome"] == "passou", "lives": team["lives"],
                       "lives_max": team["lives_max"], "at": petdefense._iso(ts), "combos": team["combos"]}] + st.get("log", []))[:petdefense.LOG]
    if tally is not None:
        counts: dict = {"rounds": 1, "map": petdefense.map_type(place)}
        if team is not None:
            falls = me["falls"] if me and result.get("team") else (team.get("pets") or {}).get(str(row["id"]), 0)
            won = mine["outcome"] == "passou"
            counts |= {"won": int(won), "lost": int(not won), "monsters": team["kills"] + team["leaks"],
                       "kills": team["kills"], "leaks": team["leaks"], "lives_lost": 0 if team["survival"] else team["lives_max"] - team["lives"],
                       "falls": falls, "team_falls": team["falls"], "combos": team["combos"]}
        if mine["outcome"] == "passou":
            top = mine["to"] - 1
            counts |= {"from": mine["from"], "to": top}
            tens = [lv for lv in range(mine["from"], top + 1) if lv % 10 == 0]
            if tens:
                counts |= {"bosses": len(tens), "boss_last": tens[-1]}
        elif mine["outcome"] == "muro" or (result.get("held") and result.get("level") in (None, mine["from"])):
            # o muro da conta: a sala tentou o nível dela e não passou (com o motivo, 11/12/2026, a sugestão #57), ou ficou
            # parada nele, segurando (todos no muro: a sala vem sem nível, com a luta de mostra, e não tenta de novo)
            counts |= {"lost_from": mine["from"], "lost_to": mine["from"], "won": 0, "lost": 1}
            if mine["outcome"] == "muro" and team is not None:
                counts |= {"wall_tries": 1, "wall_secs": team["time"], "wall_wipes": int(team["survival"] and team["lives"] <= 0 < team["lives_max"]),
                           "wall_asleep": int(team["survival"] and team["lives_max"] <= 0),  # no fim, ninguém acordado na sala (dormiu ou saiu)
                           "wall_boss": int(mine["from"] % 10 == 0)}
        else:  # a sala lutou no nível de outra conta, e o da conta não andou. Não é derrota dela: antes contava como perdida
            # no nível dela, com os abates da sala lá embaixo (a sugestão #57: "perdeu com 235/235 abatidos")
            counts |= {"won": 0, "lost": 0, "held": 1}
        tally.add("defesa", place, ts, **counts, coins=state["coins"] - coins, items=len(petdefense._away(d)["gear"]) - gear,
                  **petdefense._lost(lost))
    return True


def _sum(parts: list[dict]) -> dict:
    out = {"solo": 0.0, "combo": 0.0, "by": collections.Counter(), "combos": 0}
    for b in parts:
        out["solo"] += b["solo"]
        out["combo"] += b["combo"]
        out["by"].update(b["by"])
        out["combos"] += b["combos"]
    out["by"] = dict(out["by"])
    return out


def _close_free(con: sqlite3.Connection, F: dict, row: sqlite3.Row, a: dict, res: dict) -> dict:
    """O chefão de evento e o chamado do covil na luta solta: cada conta grava a parte dela (`free_points`) e a vida cai a
    soma, uma vez; se ela acaba na rodada, ele cai no golpe que a zera (`_cross`: a barra da página chega a zero junto)."""
    place, boss = F["place"], F["boss"]
    at_ = row["t0"] + row["length"] - 1e-3  # o último instante da rodada (todos gravam na mesma hora: a rodada é de todos)
    if F.get("queen") and res.get("opened") is not None:  # a cabeça nova da Rainha cansou nesta rodada: exposta dali em diante
        con.execute("UPDATE pet_bosses SET open_at = ? WHERE slot = ? AND (open_at IS NULL OR open_at < COALESCE(phase_at, t0))",
                    (row["t0"] + res["opened"], boss["slot"]))
    pts = free_points(a, res, row["length"])
    for u in pts:
        idx = sorted((i for i, p in enumerate(a["pets"]) if p["user"] == u), key=lambda i: bool(a["pets"][i].get("part")))  # o ativo antes dos moradores
        prow = con.execute("SELECT * FROM pets WHERE id = ?", (a["pets"][idx[0]]["pet"],)).fetchone()
        if prow is not None and pts[u] > 0:  # a potência da sessão do painel: a vida aguenta tantas vezes mais
            petdefense._boss_apply(con, prow, boss, place, pts[u] / boss.get("power", 1.0), pts[u], sum(len(res["pets"][i]["combos"]) for i in idx), at_)
    t_c = _cross(res.get("cum", []), a["life"], sum(pts.values()) / boss.get("power", 1.0))
    if t_c is not None:  # caiu nesta rodada: no segundo certo
        con.execute("UPDATE pet_bosses SET done = ? WHERE slot = ? AND ABS(done - ?) < 1e-6", (row["t0"] + t_c, boss["slot"], at_))
    if boss.get("reunion"):  # a Rainha da Reunião: quem estava lutando fica na presença (o ovo chocado e o sorteio) e na arca dela
        petreunion.queen_round(con, boss["slot"], a["pets"], row["t0"] + (t_c if t_c is not None else row["length"]))
    return {"pets": {str(p["pet"]): {"user": p["user"], "dealt": [round(x, 2) for x in r["dealt"]], "combos": r["combos"], "falls": r["falls"],
                                    **({"support": round(r["support"], 2)} if r.get("support") else {})}
                     for p, r in zip(a["pets"], res["pets"])},
            "names": {str(p["pet"]): p["name"] for p in a["pets"]},
            # o dano do time sai das mesmas partes arredondadas de cada um: a parte de um nunca passa do time
            "team": {"dealt": round(sum(round(x, 2) for r in res["pets"] for x in r["dealt"]), 1), "falls": sum(r["falls"] for r in res["pets"])},
            "points": {str(u): round(v, 4) for u, v in pts.items()}}


def _close_boss(con: sqlite3.Connection, F: dict, row: sqlite3.Row, a: dict, res: dict) -> dict:
    """O chefão: cada conta grava a parte do bichinho dela (`petdefense._boss_hit`), com a luta de todos. No de evento, os
    pontos dela com a regra da multidão; no chamado e na Rainha, o dano que ele tirou, e a vida cai a soma das partes, uma vez
    só (05/12/2026, o dono: "se ele tem 500 de vida, o meu personagem bateu 350, outro 50 e outro 100, ele foi derrotado").
    Antes, cada conta tirava o time dela inteiro (ela e os ajudantes que ela via), e o dano de quem se via contava várias
    vezes."""
    place, members, by_post = F["place"], a["fighters"], res["by_post"]
    at_ = row["t0"] + row["length"] - 1e-3  # o último instante da rodada (o chefão vai embora no fim dela)
    pace = row["length"] / L
    users: dict[int, list[int]] = {}
    for i, f in enumerate(members):
        users.setdefault(f["user"], []).append(i)
    for u, idx in users.items():
        prow = con.execute("SELECT * FROM pets WHERE id = ?", (members[idx[0]]["pet"],)).fetchone()
        if prow is None:
            continue
        own = _sum([by_post[i] for i in idx])
        petdefense._boss_hit(con, prow, place, own["combo"], own["combos"], at_, own["by"] or None, own["solo"], own=own, pace=pace,
                             crowd_n=a["crowd"] if a["ev"]["synced"] else None)
    if members:
        first = con.execute("SELECT * FROM pets WHERE id = ?", (members[0]["pet"],)).fetchone()
        if first is not None:
            petdefense._measure(con, first, place, a["level"], members, res, at_, a["ev"])
    team_ = _sum(by_post)
    return {"pets": {str(f["pet"]): by_post[i] | {"user": f["user"]} for i, f in enumerate(members)},
            "names": {str(f["pet"]): f["name"] for f in members}, "combo_pets": res.get("combo_pets", {}),
            "team": {"solo": round(team_["solo"], 1), "combo": round(team_["combo"], 1), "combos": team_["combos"],
                     "falls": sum(b["falls"] for b in by_post)}}


def credit(con: sqlite3.Connection, row: sqlite3.Row, state: dict, d: dict, F: dict, result: dict, ts: float,
           tally=None) -> bool:
    """O que a rodada fechada deixa no bichinho da conta, quando ela anda: os combos (o laço e a primeira vez de cada um), a
    linha do diário e o boletim da hora. Nada, se ele não lutou nela."""
    mine = result["pets"].get(str(row["id"]))
    if mine is None:
        return False
    place, st = F["place"], d["state"]
    names = [{"pet": int(k), "name": v} for k, v in result.get("names", {}).items()]
    free = "points" in result  # o chefão de evento ou o chamado do covil que fechou na luta solta
    if F["kind"] == "reuniao" or free:  # a luta solta: os combos vêm com quem fez junto
        kinds = collections.Counter(ck for ck, _ in mine["combos"])
        pets_of = {ck: sorted({row["id"], *(m for c, m in mine["combos"] if c == ck)}) for ck in kinds}
        petdefense._combos(con, row, state, names, {"combos": dict(kinds), "mates": dict(collections.Counter(m for _, m in mine["combos"])),
                                                    "combo_pets": pets_of}, place, ts)
        st["log"] = ([{"level": d["level"], "siege": True, "reunion": F["kind"] == "reuniao", "at": petdefense._iso(ts), "combos": len(mine["combos"]),
                       "falls": mine["falls"], "solo": int(sum(mine["dealt"]))}] + st.get("log", []))[:petdefense.LOG]
        petchronicle.count_falls(st, F["key"], mine["falls"])  # as quedas do bichinho nesta luta (o relato do diário)
        if free and tally is not None:
            boss = F["boss"]
            tally.add("chefao", place, ts, rounds=1, falls=mine["falls"], team_falls=result["team"]["falls"], combos=len(mine["combos"]),
                      dealt=round(sum(mine["dealt"]), 1), team_dealt=result["team"]["dealt"],  # arredondados do mesmo jeito: a parte nunca passa do time
                      label=petdefense.boss_the(boss) + (f" no grau {petdefense._roman(boss['tier'])}" if boss.get("tier") else ""))
        return True
    petdefense._combos(con, row, state, names, {"combos": mine["kinds"], "mates": {int(k): v for k, v in mine["mates"].items()},
                                                "combo_pets": result.get("combo_pets", {})}, place, ts)
    st["log"] = ([{"level": d["level"], "siege": True, "at": petdefense._iso(ts), "combos": mine["combos"], "solo": round(mine["solo"])}]
                 + st.get("log", []))[:petdefense.LOG]
    petchronicle.count_falls(st, F["key"], mine["falls"])  # as quedas do bichinho nesta luta (o relato do diário)
    if tally is not None:
        boss = F["boss"]
        team = result["team"]
        tally.add("chefao", place, ts, rounds=1, falls=mine["falls"], team_falls=team["falls"], combos=mine["combos"],
                  dealt=round(mine["solo"], 1) + round(mine["combo"], 1), team_dealt=team["solo"] + team["combo"],  # arredondados como os do time
                  label=petdefense.boss_the(boss) + (f" no grau {petdefense._roman(boss['tier'])}" if boss.get("tier") else ""))
    return True


# --- as ações ao vivo -----------------------------------------------------------------------------

def _snap(row: sqlite3.Row, now: float) -> float | None:
    """O segundo da rodada em que a ação entra: o passo seguinte ao de agora (None se a rodada já acabou)."""
    rel = now - row["t0"]
    if rel >= row["length"] - 1e-6:
        return None
    return round(min(row["length"], max(STEP, (math.floor(rel / STEP + 1e-9) + 1) * STEP)), 6)  # o passo depois do que a tela já mostrou


def _in(F: dict, row: sqlite3.Row, pet_id: int) -> bool:
    """Se o bichinho está lutando na rodada agora (estava na sala ou entrou, e não saiu depois)."""
    a = _args(F, row)
    idx = [i for i, m in enumerate(a["members"]) if m["pet"] == pet_id]
    return bool(idx) and idx[-1] not in left_at(a)


def _add(con: sqlite3.Connection, F: dict, now: float, entry: list) -> bool:
    """Põe a ação na rodada de agora, no fim da lista dela (no próprio banco: duas ações juntas não se perdem)."""
    row = ensure(con, F, now)
    if row is None or row["closed"] is not None:
        return False
    t = _snap(row, now)
    if t is None:
        return False
    if not con.execute("UPDATE pet_live SET inputs = json_insert(inputs, '$[#]', json(?)) WHERE fight = ? AND idx = ? AND closed IS NULL",
                       (json.dumps([t, *entry]), F["key"], row["idx"])).rowcount:
        return False
    bump(F["place"])
    return True


def join(con: sqlite3.Connection, row: sqlite3.Row, state: dict, place: str, now: float) -> bool:
    """O bichinho chegou no lugar durante a luta (a do chefão ou a das levas): entra na rodada de agora, no segundo seguinte."""
    F = fight_at(con, place, now)
    if F is None or not (_in_waves(state, place, now) if F["kind"] == "levas" else _here(state, place, now)):
        return False
    cur = ensure(con, F, now)
    if cur is None or _in(F, cur, row["id"]):
        return False
    if F["kind"] == "levas" and cur["inputs"] == "[]" and not json.loads(cur["room"]).get("fighters"):
        # o lugar estava vazio: a sala da rodada se refaz com quem chegou (a defesa começa agora, sem esperar a próxima)
        room = _room_waves(con, F, cur["t0"], now, ((row, state),))
        if room.get("fighters") and con.execute("UPDATE pet_live SET room = ? WHERE fight = ? AND idx = ? AND closed IS NULL AND inputs = '[]'",
                                                (json.dumps(room), F["key"], cur["idx"])).rowcount:
            bump(F["place"])
            return True
    mode = dict(F, free=F["kind"] != "reuniao" and '"pets"' in cur["room"])  # quem chega entra no formato da rodada guardada
    entry = ["entra", _member(con, mode, row, state, now)]
    if F["kind"] == "reuniao":
        entry.append(petreunion.focus_of(con, F["rv"]["rslot"], row["user_id"]))
    return _add(con, F, now, entry)


def refresh(con: sqlite3.Connection, place: str, now: float) -> bool:
    """A sala das levas da rodada de agora se refaz (a arrumação do Forte mudou), se ninguém agiu nela ainda."""
    F = fight_at(con, place, now)
    if F is None or F["kind"] != "levas":
        return False
    cur = ensure(con, F, now)
    if cur is None or cur["inputs"] != "[]":
        return False
    room = _room_waves(con, F, cur["t0"], now)
    if not con.execute("UPDATE pet_live SET room = ? WHERE fight = ? AND idx = ? AND closed IS NULL AND inputs = '[]'",
                       (json.dumps(room), F["key"], cur["idx"])).rowcount:
        return False
    bump(place)
    return True


def leave(con: sqlite3.Connection, row: sqlite3.Row, place: str, now: float) -> bool:
    """O bichinho foi embora (viajou, foi para a reserva): sai da luta no segundo seguinte."""
    F = fight_at(con, place, now)
    if F is None:
        return False
    cur = ensure(con, F, now)
    if cur is None or not _in(F, cur, row["id"]):
        return False
    return _add(con, F, now, ["sai", row["id"]])


def focus(con: sqlite3.Connection, user_id: int, choice: str, now: float) -> bool:
    """A conta trocou o foco na Reunião: os bichinhos dela que estão na luta mudam de irmão no segundo seguinte."""
    found = pet._living(con, user_id, now)
    if found is None:
        return False
    row, state = found
    F = at(con, state["place"], now)
    if F is None or F["kind"] != "reuniao":
        return False
    cur = ensure(con, F, now)
    if cur is None or not _in(F, cur, row["id"]):
        return False
    return _add(con, F, now, ["foco", user_id, choice])


# --- o comando do grupo ----------------------------------------------------------------------------

COMMAND_ITEM = "berrante_comando"


def command_at(a: dict, res: dict, elapsed: float) -> dict | None:
    """A última ordem que já entrou e cujo alvo ainda está de pé naquele segundo."""
    command = a["command"]
    for e in a["inputs"]:
        if e[0] <= elapsed and e[1] == "ordem":
            command = e[2]
    if command:
        k = petreunion.ORDER.index(command["role"])
        if any(b["k"] == k and (b["down"] is None or b["down"] > elapsed) for b in res["bros"]):
            return command
    return None


def set_command(con: sqlite3.Connection, user_id: int, choice: str, now: float) -> dict:
    if choice not in petreunion.FOCUS:
        raise ValueError("Escolha um irmão vivo ou libere o foco do grupo.")
    with con:
        con.execute("UPDATE pets SET updated_at = updated_at WHERE user_id = ? AND " + pet.LIVE, (user_id,))
        row, state = pet._mine(con, user_id, now)
        F = at(con, state["place"], now)
        if not F or F["kind"] != "reuniao" or not _here(state, F["place"], now):
            raise ValueError("Entre na luta da Reunião dos Filhos para usar o Berrante de comando.")
        cur = ensure(con, F, now)
        if cur is None or not _in(F, cur, row["id"]):
            raise ValueError("Espere seu bichinho entrar na luta.")
        snap = _snap(cur, now)
        if snap is None:
            raise ValueError("A rodada está fechando. Tente na próxima.")
        a, res = _args(F, cur), recorded(F, cur)
        # Inclui a ordem já aceita para o mesmo passo, para que dois toques simultâneos não gastem dois itens.
        held = command_at(a, res, snap)
        if held and held["by"] != user_id:
            raise ValueError("O grupo já tem um alvo. Quem tocou o berrante pode trocar ou liberar o foco.")
        if choice == "auto":
            if not held:
                raise ValueError("O grupo está sem foco de comando.")
            command = None
            text = "O foco do grupo foi liberado."
        else:
            living = {b["role"] for b in res["bros"] if b["down"] is None or b["down"] > snap}
            if choice not in living or (not held and len(living) < 2):
                raise ValueError("Escolha um irmão vivo enquanto a batalha tiver mais de um alvo.")
            if held and held["role"] == choice:
                return {"text": "O grupo já está mirando nesse alvo."}
            if not held and not petgear.take(con, user_id, COMMAND_ITEM, 1, "foco_grupo"):
                raise ValueError("Compre um Berrante de comando no Ferreiro, na Feira.")
            command = {"role": choice, "by": user_id}
            text = f"O grupo agora mira no {petreunion.ROLES[choice]['label']}."
        if not _add(con, F, now, ["ordem", command]):
            raise ValueError("A rodada está fechando. Tente na próxima.")
        pet._event(con, row, "call", text, now)
    return {"text": text}


# --- a cena -------------------------------------------------------------------------------------

def scene(con: sqlite3.Connection, F: dict, now: float) -> dict | None:
    """A rodada de agora para a página: a reprise com as ações até agora, os lutadores na ordem dela (com quando cada um
    entrou e saiu) e, no chefão, a vida que a rodada tira (a mesma conta do fechamento)."""
    row = ensure(con, F, now)
    if row is None:
        return None
    a, res = _args(F, row), recorded(F, row)
    joins = {i: m["join"] for i, m in enumerate(a["members"]) if m.get("join")}
    out = {"t0": row["t0"], "length": row["length"], "members": a["members"], "joins": joins, "leaves": left_at(a), "args": a, "res": res}
    if F["kind"] == "reuniao":
        aims = list(a["aim"])
        for e in a["inputs"]:  # o foco de agora (a troca já feita nesta rodada)
            if e[1] == "foco" and e[0] <= now - row["t0"] + 1e-6:
                for i, m in enumerate(a["members"]):
                    if m["user"] == e[2]:
                        aims[i] = m["auto_k"] if e[4] else e[3]
        elapsed = now - row["t0"] + 1e-6
        command = command_at(a, res, elapsed)
        if command:
            aims = [petreunion.ORDER.index(command["role"])] * len(aims)
        out["command"] = command
        out["aims"] = aims
    elif a.get("free"):
        out["aims"] = [0] * len(a["members"])
    return out


def free_view(F: dict, live: dict) -> tuple[dict, dict]:
    """O chefão de evento e o chamado do covil na luta solta, para a página: a reprise com a vida dele (a do banco, caindo na proporção do dano que
    ele leva, como no fechamento, em pontos de `petreunion.HP` como os irmãos da Reunião) e a queda no segundo em que a vida
    acaba; e a barra (`boss_meter`), segundo a segundo."""
    a, res = live["args"], live["res"]
    rp = dict(res["replay"])
    total = sum(free_points(a, res, live["length"]).values()) / F["boss"].get("power", 1.0)  # a vida que cai (a potência da sessão)
    cum = res.get("cum") or [[0.0, 0.0]]
    end, life, top = cum[-1][1], a["life"], a["hp_max"] or petdefense.BOSS_HP

    def left(t: float) -> float:  # a mesma conta da barra: derrubando nesta rodada, cada golpe tira a sua parte da vida (`_cross`)
        c = next((c for tt, c in reversed(cum) if tt <= t + 1e-9), 0.0)
        return max(0.0, life - min(total, life) * (c / end if end > 0 else 0.0))

    rp["bros"] = [dict(b, track=[[k[0], k[1], k[2], round(left(k[0]) / top * petreunion.HP, 2)] for k in b["track"]]) for b in rp["bros"]]
    t_c = _cross(cum, life, total)
    rp["bro_downs"] = [[t_c, 0]] if t_c is not None else []
    steps = [[t, round(total * c / end, 6)] for t, c in cum] if end > 0 else []
    return rp, {"starts_at": petdefense._iso(F["boss"]["start"]), "steps": steps}


def meter(con: sqlite3.Connection, F: dict, live: dict) -> dict:
    """A vida que o chefão perde na rodada de agora, segundo a segundo (a barra da página): a mesma conta do fechamento
    (cada conta como antes), espalhada pelos golpes e combos de todos na hora em que caem."""
    boss, a, res = F["boss"], live["args"], live["res"]
    life = petdefense.boss_life(con, boss)
    stage = petdefense.phase(life)
    aff = petdefense._boss_affixes(boss, life, live["t0"])

    def felt(part: dict) -> float:
        return petdefense.boss_felt(boss, stage, aff, part["combo"], part["by"] or None, part["solo"])

    members, by_post = a["fighters"], res["by_post"]
    users: dict[int, list[int]] = {}
    for i, f in enumerate(members):
        users.setdefault(f["user"], []).append(i)
    total = 0.0
    for u, idx in users.items():
        own = felt(_sum([by_post[i] for i in idx]))
        total += petdefense.event_points(own) * petdefense.crowd_k(a["crowd"]) if a["ev"]["synced"] else own
    total *= live["length"] / L / boss.get("power", 1.0)  # a potência da sessão do painel (petsessions), como no fechamento
    marks: dict[float, float] = {}
    for t, pair, amount, _ in res.get("impacts_all", []):  # o peso de cada golpe é o que o chefão sente dele
        marks[round(t * 2) / 2] = marks.get(round(t * 2) / 2, 0.0) + petdefense.boss_felt(boss, stage, aff, 0, {pair: amount} if pair else None,
                                                                                          0 if pair else amount)
    raw = sum(marks.values()) or 1.0
    steps, acc = [], 0.0
    for t in sorted(marks):
        acc += marks[t]
        steps.append([t, acc / raw * total])
    return {"starts_at": petdefense._iso(boss["start"]), "steps": steps}


LOOKS: collections.OrderedDict = collections.OrderedDict()


def look(con: sqlite3.Connection, pet_id: int, now: float) -> dict | None:
    """O desenho de um bichinho de quem a conta não vê, para ele aparecer na luta sem nome nem dono: o sprite, o elemento e
    os hábitos (a página anda com ele como com os outros). Guardado por algumas horas, como o resto da cena."""
    r = con.execute("SELECT * FROM pets WHERE id = ?", (pet_id,)).fetchone()
    if r is None:
        return None
    key = (pet_id, r["updated_at"], int(now // 3600))
    if key in LOOKS:
        return LOOKS[key]
    st = pet._open(r, now)
    out = {"id": r["id"], "element": r["element"], "sprite": pet._sprite(r, st, ("idle", "blink", "walk", "sleep", "happy", "attack", "angry")),
           "habits": pet.habits(r, st, now)}
    with _LOCK:
        LOOKS[key] = out
        while len(LOOKS) > 64:
            LOOKS.popitem(last=False)
    return out
