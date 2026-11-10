"""O bichinho: um bicho virtual de 8 bits por conta, que nasce de uma pipeline, cresce com o cuidado e o treino, reage
às pipelines da pessoa e encontra os bichinhos de quem ela acompanha (o rancho).

- **Nascer:** de uma pipeline pronta (o "disco": as cartas dela decidem o elemento, a aparência e as forças do
  começo; a mesma pipeline dá sempre o mesmo bichinho) ou de um ovo do rancho, sem pipeline. Um bichinho ativo por
  conta; o aposentado vai para o salão e deixa um décimo das forças para o próximo.
- **Tempo:** a comida e a alegria caem devagar e a energia volta sozinha (mais rápido dormindo). Ninguém morre: as
  barras param num piso e, depois de `HIBERNATE` sem cuidado, ele hiberna (nada mais cai, e acorda no primeiro
  cuidado, sem castigo).
- **Cuidar e treinar** (`act`): comida, carinho, bronca, brincar, descansar e o treino de uma das seis forças. No
  treino quem decide é a rede neural dele (`petbrain`): obedece ou teima, conforme a fome, o sono, o humor e o
  vínculo. O elogio ou a bronca logo depois ensina a rede (o que ele fez fica mais ou menos provável da próxima vez).
- **Pipelines** (`absorb`): cada pipeline da pessoa que termina vira petisco, e a carta rara vira iguaria; a que
  falha o deixa emburrado. Enquanto uma roda, ele fica olhando. É lido da tabela `runs` quando o dono abre a tela,
  então vale também para as pipelines da linha de comando.
- **Rancho:** os bichinhos das contas que a pessoa pode ver. Um carinho por dia em cada um e os desafios: a luta é
  simulada aqui, jogada a jogada, com a rede de cada um escolhendo o golpe. Quem é desafiado nunca perde nada.

O estado (as barras, as forças, o que aprendeu) fica num JSON em `pets.state`, e o tempo só anda quando alguém olha
(`_open`): não existe trabalho de fundo. As horas dentro do estado são segundos desde 1970.
"""

from __future__ import annotations

import json
import math
import random
import sqlite3
import time
import zlib
from collections import Counter
from datetime import datetime

from . import auth, db, feed, games, notify, petart, petbrain

STATS = ("vida", "forca", "inteligencia", "destreza", "velocidade", "defesa")
STAT_LABELS = {"vida": "Vida", "forca": "Força", "inteligencia": "Inteligência", "destreza": "Destreza",
               "velocidade": "Velocidade", "defesa": "Defesa"}
STAT_MAX = 999
ELEMENTS = {  # o elemento, como a página o chama, a força que ele puxa e as cores das cartas (de cada jogo) que o dão
    "brasa": ("Brasa", "forca", ("Ruby", "R", "Fire", "Fighting", "Dragon")),
    "mare": ("Maré", "inteligencia", ("Sapphire", "U", "Water", "Psychic")),
    "folha": ("Folha", "vida", ("Emerald", "G", "Grass")),
    "raio": ("Raio", "velocidade", ("Amber", "W", "Lightning")),
    "sombra": ("Sombra", "destreza", ("Amethyst", "B", "Darkness", "Fairy")),
    "rocha": ("Rocha", "defesa", ("Steel", "C", "Metal", "Colorless")),
    "neutro": ("Do rancho", "vida", ()),
}
ELEMENT_OF = {color: key for key, (_, _, colors) in ELEMENTS.items() for color in colors}
STAGES = (("filhote", "Filhote", 0, 1.2), ("jovem", "Jovem", 12, 1.0), ("adulto", "Adulto", 40, .8),
          ("veterano", "Veterano", 110, .5))  # a fase, o nome, a experiência que pede e o quanto o treino rende
DISC_KINDS = ("abertura", "cadastro")  # as pipelines que chocam um ovo (as que põem cartas na coleção)
RUN_KINDS = ("abertura", "cadastro", "lacrados")  # as que ele acompanha

HOUR = 3600.0
FOOD_SPAN, JOY_SPAN = 48 * HOUR, 72 * HOUR  # o tempo de a barra cheia esvaziar
ENERGY_AWAKE, ENERGY_ASLEEP = 16 * HOUR, 6 * HOUR  # o tempo de a energia encher
FLOOR = 15.0  # as barras não caem sozinhas abaixo disso
HIBERNATE = 10 * 24 * HOUR
NAP = 4 * HOUR
JUDGE = 600.0  # o elogio ou a bronca valem para o treino dos últimos dez minutos
STIM_TAU = {"novidade": 1800.0, "raridade": 1800.0, "falha": 1800.0}  # quanto dura um estímulo; os outros, `CARE_TAU`
CARE_TAU = 600.0
TRAIN_ENERGY, FIGHT_ENERGY, PLAY_ENERGY = 15, 15, 10
BATTLES_DAY = 5
ROUNDS = 15
NAME_MAX = 16
SYNC_MAX = 20  # pipelines absorvidas por leitura (o resto fica para a próxima)
DIARY = 30
RANCH = 30
SYLLABLES = ("bo", "lu", "ti", "ka", "mi", "zu", "pe", "ra", "no", "fi", "gu", "xo", "le", "da", "tu", "vi")


class Limit(Exception):
    """O limite do dia (desafios, carinho no bichinho de alguém)."""


# --- o estado e o tempo ---------------------------------------------------------------------------

def _ts(now: float | None) -> float:
    return time.time() if now is None else float(now)


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def _day(ts: float) -> str:
    return datetime.fromtimestamp(ts).date().isoformat()


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def _fresh(stats: dict[str, int], now: float) -> dict:
    return {"at": now, "cared_at": now, "food": 70.0, "joy": 70.0, "energy": 80.0, "spoil": 30.0, "respect": 30.0,
            "stats": stats, "xp": 0, "treats": {"petisco": 1, "iguaria": 0}, "stim": {}, "habit": {}, "learned": {},
            "last": None, "expect": .5, "sleep_until": 0.0, "trophies": 0, "wins": 0, "losses": 0, "form": None, "n": 0}


def advance(state: dict, now: float) -> dict:
    """Leva as barras até `now`. Depois de `HIBERNATE` sem cuidado o tempo para (ele hiberna)."""
    start, end = state["at"], min(now, state["cared_at"] + HIBERNATE)
    if end > start:
        asleep = max(0.0, min(end, state["sleep_until"]) - start)
        awake = (end - start) - asleep
        for key, lost in (("food", 100 * (awake + asleep / 2) / FOOD_SPAN), ("joy", 100 * awake / JOY_SPAN)):
            state[key] = max(min(state[key], FLOOR), state[key] - lost)
        state["energy"] = _clamp(state["energy"] + 100 * awake / ENERGY_AWAKE + 100 * asleep / ENERGY_ASLEEP)
    state["at"] = max(start, now)
    return state


def hibernating(state: dict, now: float) -> bool:
    return now - state["cared_at"] > HIBERNATE


def asleep(state: dict, now: float) -> bool:
    return state["sleep_until"] > now


def bond(state: dict) -> float:
    """O vínculo, de 0 a 100: a média do mimo (carinho, petisco) e do respeito (treino, bronca justa)."""
    return (state["spoil"] + state["respect"]) / 2


def stage_of(xp: int) -> tuple[str, str, int, float]:
    return [s for s in STAGES if xp >= s[2]][-1]


def active(con: sqlite3.Connection, user_id: int) -> sqlite3.Row | None:
    return con.execute("SELECT * FROM pets WHERE user_id = ? AND retired_at IS NULL ORDER BY id DESC LIMIT 1",
                       (user_id,)).fetchone()


def _open(row: sqlite3.Row, now: float) -> dict:
    return advance(json.loads(row["state"]), now)


def _save(con: sqlite3.Connection, pet_id: int, state: dict, now: float) -> None:
    con.execute("UPDATE pets SET state = ?, updated_at = ? WHERE id = ?", (json.dumps(state), _iso(now), pet_id))


def _event(con: sqlite3.Connection, row: sqlite3.Row, kind: str, text: str, now: float, ref: str | None = None,
           link: str | None = None) -> bool:
    """Uma linha do diário. Com `ref`, só entra uma vez (a mesma pipeline, a mesma visita do dia)."""
    cur = con.execute("INSERT OR IGNORE INTO pet_events(pet_id, user_id, at, kind, ref, text, link) VALUES (?, ?, ?, ?, ?, ?, ?)",
                      (row["id"], row["user_id"], _iso(now), kind, ref, text, link))
    return cur.rowcount > 0


def _stim(state: dict, channel: str, level: float, now: float) -> None:
    state["stim"][channel] = [round(max(level, _stim_level(state, channel, now)), 3), now]


def _stim_level(state: dict, channel: str, now: float) -> float:
    level, at = state["stim"].get(channel, (0.0, now))
    return level * math.exp(-max(0.0, now - at) / STIM_TAU.get(channel, CARE_TAU))


def _rng(row: sqlite3.Row, state: dict) -> random.Random:
    state["n"] += 1
    return random.Random(f"{row['seed']}:{state['n']}")


def _gain(state: dict, stat: str, amount: float) -> int:
    before = state["stats"][stat]
    state["stats"][stat] = int(min(STAT_MAX, before + max(0, round(amount))))
    return state["stats"][stat] - before


def _grow(con: sqlite3.Connection, row: sqlite3.Row, state: dict, before: str, now: float) -> None:
    key, label, _, _ = stage_of(state["xp"])
    if key != before:
        if key in ("adulto", "veterano") and not state["form"]:
            state["form"] = max(STATS, key=lambda s: state["stats"][s])  # o que o treino mais puxou muda o corpo
        _event(con, row, "grow", f"{row['name']} cresceu: agora é {label.lower()}.", now)


# --- nascer ---------------------------------------------------------------------------------------

def _elements(inks) -> Counter:
    found = Counter()
    for ink in inks:
        for part in str(ink or "").replace(",", "/").split("/"):
            if part.strip() in ELEMENT_OF:
                found[ELEMENT_OF[part.strip()]] += 1
    return found


def _run_cards(con: sqlite3.Connection, run_id: int) -> list[sqlite3.Row]:
    return con.execute("SELECT c.card_id, c.price_usd, k.ink, k.rarity FROM collection c JOIN cards k ON k.id = c.card_id"
                       " WHERE c.run_id = ?", (run_id,)).fetchall()


def _disc(con: sqlite3.Connection, run: sqlite3.Row) -> dict | None:
    """O que nasce de uma pipeline: o elemento (a cor que mais aparece), a semente e as forças do começo."""
    cards = _run_cards(con, run["id"])
    if not cards:
        return None
    found = _elements(c["ink"] for c in cards)
    element = found.most_common(1)[0][0] if found else "neutro"
    seed = zlib.crc32(f"{run['id']}:{','.join(sorted(c['card_id'] for c in cards))}".encode())
    rng = random.Random(seed)
    stats = {s: 10 + rng.randrange(9) for s in STATS}
    for key, n in found.items():  # cada cor do booster puxa a força dela
        stats[ELEMENTS[key][1]] += min(10, n // 2)
    stats[ELEMENTS[element][1]] += 6 + min(10, round(math.log2(1 + sum(c["price_usd"] or 0 for c in cards)) * 1.5))
    stats["vida"] += min(10, len(cards) // 6)
    return {"run_id": run["id"], "game": run["game"] or "lorcana", "cards": len(cards), "element": element, "seed": seed,
            "stats": stats}


def suggest(seed: int) -> str:
    rng = random.Random(seed ^ 0x5EED)
    return "".join(rng.choice(SYLLABLES) for _ in range(rng.choice((2, 2, 3)))).capitalize()


def discs(con: sqlite3.Connection, user_id: int, limit: int = 12) -> list[dict]:
    """As pipelines que a pessoa pode chocar, das mais novas para as mais velhas, com o que cada uma daria."""
    out = []
    rows = con.execute(
        f"SELECT id, game, kind, COALESCE(finished_at, created_at) AS at FROM runs WHERE user_id = ? AND status = 'done'"
        f" AND kind IN ({','.join('?' * len(DISC_KINDS))}) ORDER BY id DESC LIMIT 40", (user_id, *DISC_KINDS)).fetchall()
    for run in rows:
        d = _disc(con, run)
        if d is None:
            continue
        try:
            game = games.get(d["game"]).short
        except Exception:
            game = d["game"]
        out.append({"run_id": d["run_id"], "game": game, "cards": d["cards"], "at": run["at"], "element": d["element"],
                    "element_label": ELEMENTS[d["element"]][0], "suggest": suggest(d["seed"]),
                    "egg": {"palette": list(petart.PALETTES[d["element"]]), "frames": petart.egg(d["seed"])}})
        if len(out) >= limit:
            break
    return out


def _name(name: str) -> str:
    name = " ".join((name or "").split())
    if not name:
        raise ValueError("Dê um nome ao bichinho.")
    if len(name) > NAME_MAX:
        raise ValueError(f"O nome tem no máximo {NAME_MAX} letras.")
    return name


def _ranch_seed(con: sqlite3.Connection, user_id: int) -> int:
    """A semente do próximo ovo do rancho da pessoa (o que não vem de pipeline): muda a cada bichinho que ela teve."""
    count = con.execute("SELECT COUNT(*) FROM pets WHERE user_id = ?", (user_id,)).fetchone()[0]
    return zlib.crc32(f"ovo:{user_id}:{count}".encode())


def hatch(con: sqlite3.Connection, user_id: int, run_id: int | None, name: str, now: float | None = None) -> int:
    """Choca o ovo: de uma pipeline pronta da pessoa ou, sem pipeline, um ovo do rancho."""
    now, name = _ts(now), _name(name)
    if active(con, user_id) is not None:
        raise ValueError("Você já tem um bichinho. Aposente o atual para chocar outro.")
    if run_id is None:
        seed = _ranch_seed(con, user_id)
        rng = random.Random(seed)
        disc = {"game": None, "element": "neutro", "seed": seed, "stats": {s: 10 + rng.randrange(7) for s in STATS}}
    else:
        run = con.execute(f"SELECT id, game FROM runs WHERE id = ? AND user_id = ? AND status = 'done'"
                          f" AND kind IN ({','.join('?' * len(DISC_KINDS))})", (run_id, user_id, *DISC_KINDS)).fetchone()
        disc = _disc(con, run) if run else None
        if disc is None:
            raise LookupError("Essa pipeline não tem cartas para chocar. Escolha outra ou use o ovo do rancho.")
    state = _fresh(disc["stats"], now)
    elder = con.execute("SELECT name, state FROM pets WHERE user_id = ? AND retired_at IS NOT NULL ORDER BY id DESC LIMIT 1",
                        (user_id,)).fetchone()
    if elder:  # a herança: um décimo das forças do último aposentado
        for stat, value in json.loads(elder["state"])["stats"].items():
            _gain(state, stat, value * .1)
    with con:
        cur = con.execute("INSERT INTO pets(user_id, name, game, run_id, element, seed, born_at, state, updated_at)"
                          " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                          (user_id, name, disc["game"], run_id, disc["element"], disc["seed"], _iso(now), json.dumps(state), _iso(now)))
        row = con.execute("SELECT * FROM pets WHERE id = ?", (cur.lastrowid,)).fetchone()
        origin = f"da pipeline #{run_id}" if run_id else "de um ovo do rancho"
        _event(con, row, "born", f"{name} nasceu {origin}." + (f" Herdou forças de {elder['name']}." if elder else ""), now,
               link=f"#/pipelines/{run_id}" if run_id else None)
    return row["id"]


def rename(con: sqlite3.Connection, user_id: int, name: str) -> None:
    row = _mine(con, user_id)
    with con:
        con.execute("UPDATE pets SET name = ? WHERE id = ?", (_name(name), row["id"]))


def _mine(con: sqlite3.Connection, user_id: int) -> sqlite3.Row:
    row = active(con, user_id)
    if row is None:
        raise LookupError("Você ainda não tem um bichinho. Choque um ovo no Início.")
    return row


def retire(con: sqlite3.Connection, user_id: int, now: float | None = None) -> None:
    """Aposenta o bichinho: ele vai para o salão, e o próximo herda um décimo das forças dele."""
    now, row = _ts(now), _mine(con, user_id)
    with con:
        _event(con, row, "retire", f"{row['name']} se aposentou e foi para o salão.", now)
        con.execute("UPDATE pets SET retired_at = ?, state = ? WHERE id = ?", (_iso(now), json.dumps(_open(row, now)), row["id"]))


# --- as pipelines ---------------------------------------------------------------------------------

def absorb(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """Passa para o bichinho as pipelines da pessoa que terminaram (ou falharam) desde que ele nasceu, uma vez cada.
    Devolve se algo mudou."""
    runs = con.execute(
        "SELECT id, status, game FROM runs r WHERE user_id = ? AND status IN ('done', 'failed')"
        f" AND kind IN ({','.join('?' * len(RUN_KINDS))}) AND COALESCE(finished_at, created_at) >= ?"
        " AND COALESCE(json_extract(options, '$.partner_video'), 0) = 0 AND id NOT IN (SELECT run_id FROM partner_runs)"
        " AND NOT EXISTS (SELECT 1 FROM pet_events e WHERE e.pet_id = ? AND e.kind = 'run' AND e.ref = r.id || ':' || r.status)"
        " ORDER BY id LIMIT ?", (row["user_id"], *RUN_KINDS, row["born_at"], row["id"], SYNC_MAX)).fetchall()
    before = stage_of(state["xp"])[0]
    for run in runs:
        ref, link = f"{run['id']}:{run['status']}", f"#/pipelines/{run['id']}"
        if run["status"] == "failed":
            if _event(con, row, "run", f"A pipeline #{run['id']} falhou, e {row['name']} ficou emburrado.", now, ref, link):
                state["expect"] = petbrain.expect(state["expect"], False)
                state["joy"] = _clamp(state["joy"] - 4)
                _stim(state, "falha", .8, now)
            continue
        cards = _run_cards(con, run["id"])
        try:
            ranks = [games.get(run["game"] or "lorcana").rarity_rank(c["rarity"]) for c in cards]
        except Exception:
            ranks = []
        find = any((c["price_usd"] or 0) >= 10 for c in cards) or any(r >= 3 for r in ranks)
        treats = 1 + min(2, len(cards) // 12)
        text = f"A pipeline #{run['id']} terminou: {treats} petisco{'s' if treats > 1 else ''}"
        if find:
            text += " e 1 iguaria (saiu carta rara)"
        if not _event(con, row, "run", text + ".", now, ref, link):
            continue
        state["treats"]["petisco"] += treats
        state["treats"]["iguaria"] += 1 if find else 0
        if run["game"] == row["game"] and row["element"] != "neutro":  # as cartas do elemento dele o fortalecem
            _gain(state, ELEMENTS[row["element"]][1], min(5, _elements(c["ink"] for c in cards)[row["element"]]))
        state["xp"] += 3
        state["expect"] = petbrain.expect(state["expect"], True)
        _stim(state, "raridade" if find else "novidade", 1.0 if find else .8, now)
    if runs:
        _grow(con, row, state, before, now)
    return bool(runs)


def _working(con: sqlite3.Connection, user_id: int) -> tuple[int, float] | None:
    """A pipeline da pessoa que está rodando (ou na fila), e o quanto isso chama a atenção dele."""
    run = con.execute("SELECT id, status FROM runs WHERE user_id = ? AND status IN ('running', 'queued')"
                      " ORDER BY status = 'running' DESC, id LIMIT 1", (user_id,)).fetchone()
    return (run["id"], 1.0 if run["status"] == "running" else .4) if run else None


# --- o humor --------------------------------------------------------------------------------------

def senses(state: dict, now: float, **extra: float) -> dict[str, float]:
    """O que a rede sente agora: as barras, os estímulos que ainda não passaram e o vínculo."""
    out = {"fome": _clamp(1 - state["food"] / 80, 0, 1), "sono": _clamp(1 - state["energy"] / 70, 0, 1),
           "tedio": _clamp(1 - state["joy"] / 75, 0, 1), "vinculo": bond(state) / 100}
    for channel in state["stim"]:
        out[channel] = _stim_level(state, channel, now)
    out.update(extra)
    return out


POSE = {"festeja": "happy", "observa": "watch", "passeia": "walk", "pede": "idle", "cochila": "sleep", "emburra": "angry",
        "murcha": "sad", None: "idle"}
SAY = {  # o que a linha de baixo da tela diz: por expressão e pelo sentido mais forte
    ("festeja", "raridade"): "{n} não para de pular: saiu carta rara!", ("festeja", "novidade"): "{n} ficou animado com as cartas novas.",
    ("festeja", "comida"): "{n} adorou a comida.", ("festeja", "carinho"): "{n} está todo feliz com o carinho.",
    ("festeja", "visita"): "{n} recebeu visita e gostou.", ("festeja", None): "{n} está contente.",
    ("observa", "trabalho"): "{n} está de olho na pipeline #{run}.", ("observa", None): "{n} está prestando atenção.",
    ("passeia", None): "{n} está sem o que fazer e saiu passeando.", ("pede", None): "{n} está com fome.",
    ("cochila", None): "{n} está caindo de sono.", ("emburra", "falha"): "{n} ficou emburrado: a pipeline falhou.",
    ("emburra", "bronca"): "{n} ficou emburrado com a bronca.", ("emburra", None): "{n} está emburrado.",
    ("murcha", "bronca"): "{n} murchou com a bronca.", ("murcha", None): "{n} está tristinho.", (None, None): "{n} está tranquilo.",
}


def _brain(row: sqlite3.Row, state: dict, felt: dict[str, float], salt: int, ms: int = 260) -> petbrain.Activity:
    return petbrain.run(row["seed"], petbrain.temperament(row["seed"]), state["learned"], felt, ms=ms, salt=salt)


def mood(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> dict:
    """O que ele está fazendo agora (a pose e a frase) e a atividade da rede que deu nisso."""
    if hibernating(state, now):
        return {"express": None, "pose": "sleep", "text": f"{row['name']} está hibernando. Um cuidado acorda.", "activity": None,
                "watching": None}
    working = _working(con, row["user_id"])
    felt = senses(state, now, **({"trabalho": working[1] * (.4 + .6 * state["expect"])} if working else {}))
    activity = _brain(row, state, felt, int(now // 30))
    if asleep(state, now):
        return {"express": "cochila", "pose": "sleep", "text": f"{row['name']} está dormindo.", "activity": activity, "watching": None}
    express = activity.winner(petbrain.EXPRESS)
    cause = max((s for s in felt if s not in ("vinculo", "fome", "sono", "tedio")), key=lambda s: felt[s], default=None)
    if cause is not None and felt[cause] < .15:
        cause = None
    text = SAY.get((express, cause)) or SAY[(express, None)]
    return {"express": express, "pose": POSE[express], "text": text.format(n=row["name"], run=working[0] if working else ""),
            "activity": activity, "watching": working[0] if working and express == "observa" else None}


def _monitor(activity: petbrain.Activity | None, acts: tuple[str, ...] = petbrain.EXPRESS) -> dict | None:
    """A atividade da rede para o monitor da página: a taxa (Hz) e os disparos no tempo de cada população. `acts` são
    as saídas que estavam em jogo: o que ele faz parado (o padrão) ou, no treino, obedecer e teimar."""
    if activity is None:
        return None
    groups = (("Sentidos", petbrain.SENSES), ("Humor", petbrain.MOODS), ("Ação", acts))
    return {"bins": petbrain.BINS, "neurons": petbrain.N, "groups": [{"label": label, "pops": [
        {"key": p, "label": petbrain.LABELS[p], "rate": activity.rates[p], "raster": activity.raster[p]} for p in pops]}
        for label, pops in groups]}


# --- a tela ---------------------------------------------------------------------------------------

def _sprite(row: sqlite3.Row, state: dict, poses: tuple[str, ...] = petart.POSES) -> dict:
    return petart.sprite(row["seed"], row["element"], stage_of(state["xp"])[0], state["form"], poses)


def _card(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float, people: dict) -> dict:
    """O bichinho em poucas linhas (o rancho, o salão)."""
    stage = stage_of(state["xp"])
    return {"id": row["id"], "name": row["name"], "owner": feed._person(con, row["user_id"], people), "element": row["element"],
            "element_label": ELEMENTS[row["element"]][0], "stage": stage[0], "stage_label": stage[1], "trophies": state["trophies"],
            "hibernating": hibernating(state, now), "sprite": _sprite(row, state, ("idle",))}


def _fight_block(con: sqlite3.Connection, me: sqlite3.Row | None, mine: dict | None, rival: sqlite3.Row, theirs: dict,
                 now: float) -> str | None:
    """Por que este desafio não pode acontecer agora (ou None, se pode)."""
    if me is None or mine is None:
        return "Choque um ovo para desafiar."
    if hibernating(theirs, now):
        return f"{rival['name']} está hibernando."
    if asleep(mine, now):
        return f"{me['name']} está dormindo. Acorde-o para lutar."
    if mine["energy"] < FIGHT_ENERGY:
        return f"{me['name']} está sem energia para lutar. Deixe-o descansar."
    day = _day(now)
    today = con.execute("SELECT b_pet FROM pet_battles WHERE a_user = ? AND at >= ?", (me["user_id"], day)).fetchall()
    if any(r["b_pet"] == rival["id"] for r in today):
        return f"Vocês já lutaram hoje. Amanhã {rival['name']} aceita outro desafio."
    if len(today) >= BATTLES_DAY:
        return f"Foram {BATTLES_DAY} desafios hoje. Amanhã tem mais."
    return None


def _cheered(con: sqlite3.Connection, pet_id: int, visitor: int, now: float) -> bool:
    return con.execute("SELECT 1 FROM pet_events WHERE pet_id = ? AND kind = 'visit' AND ref = ?",
                       (pet_id, f"{visitor}:{_day(now)}")).fetchone() is not None


def view(con: sqlite3.Connection, owner_id: int, viewer: auth.User, now: float | None = None) -> dict:
    """A tela do bichinho de `owner_id`, para quem olha. O dono vê tudo e a leitura dele absorve as pipelines novas;
    outra pessoa vê o bichinho, as forças e a rede, sem o diário, e a leitura dela não grava nada."""
    now, mine = _ts(now), viewer.id == owner_id
    row = active(con, owner_id)
    people: dict = {}
    hall = [_card(con, r, json.loads(r["state"]), 0, people) | {"retired_at": r["retired_at"], "born_at": r["born_at"]}
            for r in con.execute("SELECT * FROM pets WHERE user_id = ? AND retired_at IS NOT NULL ORDER BY id DESC LIMIT 12", (owner_id,))]
    if row is None:
        seed = _ranch_seed(con, owner_id)
        return {"pet": None, "mine": mine, "hall": hall, "discs": discs(con, owner_id) if mine else [],
                "egg": {"palette": list(petart.PALETTES["neutro"]), "frames": petart.egg(seed), "suggest": suggest(seed)},
                "name_max": NAME_MAX}
    state = _open(row, now)
    if mine:
        with con:
            if absorb(con, row, state, now):
                _save(con, row["id"], state, now)
    stage = stage_of(state["xp"])
    following = [s for s in STAGES if s[2] > state["xp"]]
    feel = mood(con, row, state, now)
    pet = _card(con, row, state, now, people) | {
        "game": row["game"], "run_id": row["run_id"], "born_at": row["born_at"], "form": state["form"],
        "form_label": STAT_LABELS.get(state["form"]),
        "needs": {"food": round(state["food"]), "joy": round(state["joy"]), "energy": round(state["energy"])},
        "bond": round(bond(state)), "xp": state["xp"], "wins": state["wins"], "losses": state["losses"],
        "next": {"label": following[0][1], "xp": following[0][2]} if following else None,
        "stats": [{"key": s, "label": STAT_LABELS[s], "value": state["stats"][s], "own": ELEMENTS[row["element"]][1] == s} for s in STATS],
        "asleep": asleep(state, now), "sleep_until": _iso(state["sleep_until"]) if asleep(state, now) else None,
        "mood": {"express": feel["express"], "pose": feel["pose"], "text": feel["text"], "watching": feel["watching"]},
        "sprite": _sprite(row, state), "brain": _monitor(feel["activity"]),
        "temper": [{"key": t, "label": petbrain.TRAIT_LABELS[t], "value": v} for t, v in petbrain.temperament(row["seed"]).items()],
        "learned": petbrain.explain(state["learned"]),
    }
    out = {"pet": pet, "mine": mine, "hall": hall, "name_max": NAME_MAX}
    if mine:
        last = state["last"]
        pet["treats"] = state["treats"]
        pet["last"] = ({"stat": last["stat"], "label": STAT_LABELS[last["stat"]], "did": last["did"]}
                       if last and not last["judged"] and now - last["at"] <= JUDGE else None)
        pet["battles_left"] = max(0, BATTLES_DAY - con.execute("SELECT COUNT(*) FROM pet_battles WHERE a_user = ? AND at >= ?",
                                                               (owner_id, _day(now))).fetchone()[0])
        out["diary"] = [{"at": e["at"], "kind": e["kind"], "text": e["text"], "link": e["link"]} for e in con.execute(
            "SELECT * FROM pet_events WHERE pet_id = ? AND text IS NOT NULL ORDER BY id DESC LIMIT ?", (row["id"], DIARY))]
    elif viewer.id:
        me = active(con, viewer.id)
        block = _fight_block(con, me, _open(me, now) if me else None, row, state, now)
        pet["can_cheer"], pet["can_fight"], pet["fight_block"] = not _cheered(con, row["id"], viewer.id, now), block is None, block
    return out


# --- cuidar e treinar -----------------------------------------------------------------------------

def act(con: sqlite3.Connection, user_id: int, action: str, arg: str | None = None, now: float | None = None) -> dict:
    """Um cuidado do dono. Devolve o que aconteceu: a frase, a pose e, no treino, a atividade da rede que decidiu."""
    now, row = _ts(now), _mine(con, user_id)
    state = _open(row, now)
    name, woke = row["name"], hibernating(state, now)
    state["cared_at"] = state["at"] = now  # qualquer cuidado acorda quem hibernava, sem cobrar o tempo parado
    before = stage_of(state["xp"])[0]
    out: dict = {"pose": "idle", "brain": None}
    if action == "acordar":
        if not asleep(state, now):
            raise ValueError(f"{name} já está acordado.")
        state["sleep_until"] = 0.0
        out["text"] = f"{name} acordou."
    elif asleep(state, now):
        raise ValueError(f"{name} está dormindo. Acorde-o ou espere ele acordar sozinho.")
    elif action == "comer":
        food = arg or "racao"
        if food not in ("racao", "petisco", "iguaria"):
            raise ValueError("Escolha a ração, o petisco ou a iguaria.")
        if state["food"] > 92:
            raise ValueError(f"{name} está de barriga cheia. Espere a fome voltar.")
        if food != "racao" and state["treats"][food] < 1:
            raise ValueError("Acabou. Os petiscos e as iguarias vêm das suas pipelines.")
        liked = petbrain.habituate(state["habit"], "comida", now)
        if food == "racao":
            state["food"] = _clamp(state["food"] + 30)
            out["text"] = f"{name} comeu a ração."
        else:
            state["treats"][food] -= 1
            state["food"] = _clamp(state["food"] + (20 if food == "petisco" else 35))
            state["joy"] = _clamp(state["joy"] + (12 if food == "petisco" else 25))
            state["spoil"] = _clamp(state["spoil"] + 2)
            out["text"] = f"{name} devorou o petisco."
            if food == "iguaria":
                stat = ELEMENTS[row["element"]][1]
                out["text"] = f"{name} saboreou a iguaria: +{_gain(state, stat, 3)} de {STAT_LABELS[stat].lower()}."
        _stim(state, "comida", (.6 if food == "racao" else 1.0) * liked, now)
        out["pose"] = "eat"
    elif action == "carinho":
        liked = petbrain.habituate(state["habit"], "carinho", now)
        state["joy"] = _clamp(state["joy"] + 8 * liked)
        state["spoil"] = _clamp(state["spoil"] + 3 * liked)
        _stim(state, "carinho", liked, now)
        out.update(pose="happy", text=f"{name} gostou do carinho.")
        last = _pending(state, now)
        if last:  # o elogio: o que ele acabou de fazer fica mais provável
            state["learned"] = petbrain.learn(state["learned"], last["trace"], 1.0)
            last["judged"] = True
            if last["did"] == "obedece":
                state["respect"] = _clamp(state["respect"] + 2)
                out["text"] = f"{name} entendeu o elogio: treinar vale a pena."
            else:
                out["text"] = f"{name} ganhou carinho depois de teimar, e vai teimar mais."
    elif action == "bronca":
        last = _pending(state, now)
        _stim(state, "bronca", 1.0, now)
        out["pose"] = "sad"
        if last and last["did"] == "teima":  # a bronca justa: teimar fica menos provável, e o respeito sobe
            state["learned"] = petbrain.learn(state["learned"], last["trace"], -1.0)
            last["judged"] = True
            state["respect"] = _clamp(state["respect"] + 5)
            state["joy"] = _clamp(state["joy"] - 3)
            out["text"] = f"{name} entendeu a bronca: teimar não compensa."
        else:
            if last:
                state["learned"] = petbrain.learn(state["learned"], last["trace"], -1.0)
                last["judged"] = True
            state["joy"] = _clamp(state["joy"] - 12)
            state["respect"] = _clamp(state["respect"] - 2)
            out["text"] = f"{name} não entendeu a bronca e ficou triste."
    elif action == "brincar":
        if state["energy"] < PLAY_ENERGY:
            raise ValueError(f"{name} está cansado demais para brincar. Deixe-o descansar.")
        liked = petbrain.habituate(state["habit"], "brincar", now)
        state["joy"] = _clamp(state["joy"] + 18 * liked)
        state["energy"] = _clamp(state["energy"] - 10)
        state["food"] = _clamp(state["food"] - 4)
        state["xp"] += 1
        out.update(pose="walk", text=f"{name} brincou até cansar." if liked > .5 else f"{name} brincou, mas já enjoou um pouco.")
    elif action == "descansar":
        state["sleep_until"] = now + NAP
        out.update(pose="sleep", text=f"{name} foi dormir.")
    elif action == "treinar":
        if arg not in STATS:
            raise ValueError("Escolha o que treinar.")
        if state["energy"] < TRAIN_ENERGY:
            raise ValueError(f"{name} está sem energia para treinar. Deixe-o descansar.")
        activity = _brain(row, state, senses(state, now, comando=1.0), state["n"] + 1)
        did = activity.winner(petbrain.DECIDE) or "teima"
        rng = _rng(row, state)
        state["last"] = {"at": now, "stat": arg, "did": did, "trace": petbrain.trace(activity, did), "judged": False}
        out["brain"], out["did"] = _monitor(activity, petbrain.DECIDE), did
        if did == "obedece":
            gain = _gain(state, arg, 6 * stage_of(state["xp"])[3] * (.6 + .8 * activity.level("foco")) * rng.uniform(.8, 1.2))
            state["xp"] += 2
            state["energy"] = _clamp(state["energy"] - 18)
            state["food"] = _clamp(state["food"] - 8)
            state["joy"] = _clamp(state["joy"] - 3)
            out.update(pose="attack", gain=gain, text=f"{name} treinou: +{gain} de {STAT_LABELS[arg].lower()}. Um elogio agora ensina.")
        else:
            state["energy"] = _clamp(state["energy"] - 6)
            state["joy"] = _clamp(state["joy"] + 2)
            out.update(pose="angry", gain=0, text=f"{name} teimou e não treinou. Uma bronca agora ensina.")
    else:
        raise ValueError("Esse cuidado não existe.")
    if woke:
        out["text"] = f"{name} acordou da hibernação. " + out["text"]
    with con:
        _grow(con, row, state, before, now)
        _save(con, row["id"], state, now)
    return out


def _pending(state: dict, now: float) -> dict | None:
    last = state["last"]
    return last if last and not last["judged"] and now - last["at"] <= JUDGE else None


# --- o rancho -------------------------------------------------------------------------------------

def _visible(con: sqlite3.Connection, user: auth.User, pet_id: int) -> sqlite3.Row:
    """O bichinho ativo de outra conta que a pessoa pode ver. O que ela não pode ver não existe (404)."""
    row = con.execute("SELECT * FROM pets WHERE id = ? AND retired_at IS NULL", (pet_id,)).fetchone()
    if row is None or row["user_id"] == user.id or row["user_id"] not in feed.visible(con, user):
        raise LookupError("Esse bichinho não está no seu rancho.")
    return row


def ranch(con: sqlite3.Connection, user: auth.User, now: float | None = None) -> list[dict]:
    """Os bichinhos das contas que a pessoa pode ver: primeiro os de quem ela segue, depois os com mais troféus."""
    now = _ts(now)
    ids = feed.visible(con, user) - {user.id}
    if not ids:
        return []
    close = feed.following(con, user.id)
    rows = con.execute(f"SELECT * FROM pets WHERE retired_at IS NULL AND user_id IN ({','.join('?' * len(ids))})", tuple(ids)).fetchall()
    me = active(con, user.id)
    mine = _open(me, now) if me else None
    people: dict = {}
    out = []
    for row in rows:
        state = _open(row, now)
        block = _fight_block(con, me, mine, row, state, now)
        out.append(_card(con, row, state, now, people) | {"following": row["user_id"] in close, "fight_block": block,
                   "can_cheer": not _cheered(con, row["id"], user.id, now), "can_fight": block is None})
    out.sort(key=lambda p: (not p["following"], p["hibernating"], -p["trophies"], p["id"]))
    return out[:RANCH]


def cheer(con: sqlite3.Connection, user: auth.User, pet_id: int, now: float | None = None) -> None:
    """O carinho no bichinho de outra pessoa: um por dia em cada um. Alegra os dois bichinhos e avisa o dono."""
    now, row = _ts(now), _visible(con, user, pet_id)
    state = _open(row, now)
    with con:
        who = f"@{user.handle}" if user.handle else (user.name or "Alguém")
        if not _event(con, row, "visit", f"{who} fez carinho em {row['name']}.", now, f"{user.id}:{_day(now)}"):
            raise Limit(f"Você já fez carinho em {row['name']} hoje. Amanhã ele espera outro.")
        state["joy"] = _clamp(state["joy"] + 6)
        _stim(state, "visita", .8, now)
        _save(con, row["id"], state, now)
        notify.add(con, row["user_id"], "pet", f"{who} fez carinho em {row['name']}.", link="#/inicio/bichinho")
        me = active(con, user.id)
        if me:  # quem visita também volta contente
            mine = _open(me, now)
            mine["joy"] = _clamp(mine["joy"] + 3)
            _save(con, me["id"], mine, now)


# --- a luta ---------------------------------------------------------------------------------------

def _fighter(row: sqlite3.Row, state: dict) -> dict:
    return {"row": row, "state": state, "stats": state["stats"], "hp_max": round(40 + state["stats"]["vida"] * .6), "garra": 30,
            "guard": False, "trace": {}}


def simulate(a: dict, b: dict, now: float, salt: int) -> tuple[str, list[dict]]:
    """A luta, jogada a jogada. Em cada vez a rede do bichinho escolhe: atacar, defender, o golpe especial (pede 50 de
    garra) ou hesitar. Devolve quem venceu ("a" ou "b") e as jogadas, para a página reprisar."""
    rng = random.Random(f"{a['row']['seed']}:{b['row']['seed']}:{salt}")
    for f in (a, b):
        f["hp"] = f["hp_max"]
    order = ("a", "b") if a["stats"]["velocidade"] >= b["stats"]["velocidade"] else ("b", "a")
    side = {"a": a, "b": b}
    log: list[dict] = []
    for turn in range(ROUNDS):
        for who in order:
            me, foe = side[who], side["b" if who == "a" else "a"]
            me["guard"] = False
            me["garra"] = min(100, me["garra"] + 12)
            ahead = .5 + (me["hp"] / me["hp_max"] - foe["hp"] / foe["hp_max"]) / 2
            felt = senses(me["state"], now, rival=1.0, vantagem=_clamp(ahead, 0, 1))
            activity = _brain(me["row"], me["state"], felt, salt * 64 + turn * 2 + (who == "b"), ms=120)
            move = activity.winner(petbrain.FIGHT) or "hesita"
            me["trace"] = petbrain.merge(me["trace"], petbrain.trace(activity, move))
            if move == "especial" and me["garra"] < 50:
                move = "ataca"
            hit, dmg = False, 0
            if move == "defende":
                me["guard"] = True
                me["garra"] = min(100, me["garra"] + 8)
            elif move in ("ataca", "especial"):
                special = move == "especial"
                if special:
                    me["garra"] -= 50
                chance = (.85 if special else .75) + (me["stats"]["destreza"] - foe["stats"]["velocidade"]) / 400
                hit = rng.random() < _clamp(chance, .35, .95)
                if hit:
                    power = (8 + me["stats"]["inteligencia"] * .3) * 1.4 if special else 6 + me["stats"]["forca"] * .22
                    dmg = max(1, round(power * rng.uniform(.85, 1.15) * 100 / (100 + foe["stats"]["defesa"] * .8)
                                       * (.5 if foe["guard"] else 1)))
                    foe["hp"] = max(0, foe["hp"] - dmg)
            log.append({"who": who, "move": move, "hit": hit, "dmg": dmg, "hp": [a["hp"], b["hp"]], "garra": [a["garra"], b["garra"]]})
            if foe["hp"] <= 0:
                return who, log
    left = {k: f["hp"] / f["hp_max"] for k, f in side.items()}
    return ("a" if left["a"] > left["b"] else "b"), log  # no empate vence quem foi desafiado


def battle(con: sqlite3.Connection, user: auth.User, pet_id: int, now: float | None = None) -> int:
    """Desafia o bichinho de outra conta. A luta acontece na hora, sem o outro dono: quem desafia gasta energia e
    arrisca a alegria; quem é desafiado só pode ganhar (o troféu, a alegria). Os dois aprendem com o resultado."""
    now, rival = _ts(now), _visible(con, user, pet_id)
    me = _mine(con, user.id)
    mine, theirs = _open(me, now), _open(rival, now)
    block = _fight_block(con, me, mine, rival, theirs, now)
    if block:
        raise Limit(block)
    mine["cared_at"] = now
    a, b = _fighter(me, mine), _fighter(rival, theirs)
    salt = con.execute("SELECT COUNT(*) FROM pet_battles").fetchone()[0]
    winner, log = simulate(a, b, now, salt)
    won = winner == "a"
    before = stage_of(mine["xp"])[0]
    for f, reward in ((a, .3 if won else -.3), (b, -.3 if won else .3)):  # o que deu certo fica, o que deu errado enfraquece
        f["state"]["learned"] = petbrain.learn(f["state"]["learned"], f["trace"], reward)
    mine["energy"] = _clamp(mine["energy"] - FIGHT_ENERGY)
    mine["xp"] += 4 if won else 2
    mine["joy"] = _clamp(mine["joy"] + (8 if won else -4))
    mine["wins" if won else "losses"] += 1
    theirs["losses" if won else "wins"] += 1
    if won:
        mine["trophies"] += 1
        mine["respect"] = _clamp(mine["respect"] + 2)
    else:
        theirs["trophies"] += 1
        theirs["joy"] = _clamp(theirs["joy"] + 3)
    _stim(theirs, "rival", .6, now)
    snap = {k: {"pet": f["row"]["id"], "name": f["row"]["name"], "seed": f["row"]["seed"], "element": f["row"]["element"],
                "stage": stage, "form": f["state"]["form"], "hp": f["hp_max"]}
            for k, f, stage in (("a", a, before), ("b", b, stage_of(theirs["xp"])[0]))}
    who = f"@{user.handle}" if user.handle else (user.name or "alguém")
    with con:
        cur = con.execute("INSERT INTO pet_battles(at, a_pet, b_pet, a_user, b_user, winner, log) VALUES (?, ?, ?, ?, ?, ?, ?)",
                          (_iso(now), me["id"], rival["id"], me["user_id"], rival["user_id"], winner,
                           json.dumps({"a": snap["a"], "b": snap["b"], "turns": log})))
        link = f"#/inicio/bichinho?luta={cur.lastrowid}"
        _event(con, me, "battle", f"{me['name']} desafiou {rival['name']} e {'venceu' if won else 'perdeu'}.", now, link=link)
        told = f"{me['name']} (de {who}) desafiou {rival['name']}, e {rival['name']} {'perdeu' if won else 'venceu'}."
        _event(con, rival, "battle", told, now, link=link)
        _grow(con, me, mine, before, now)
        _save(con, me["id"], mine, now)
        _save(con, rival["id"], theirs, now)
        notify.add(con, rival["user_id"], "pet", told, link=link)
    return cur.lastrowid


def battle_json(con: sqlite3.Connection, battle_id: int, user: auth.User) -> dict:
    """A luta para a reprise: só as duas contas dela veem."""
    row = con.execute("SELECT * FROM pet_battles WHERE id = ?", (battle_id,)).fetchone()
    if row is None or user.id not in (row["a_user"], row["b_user"]):
        raise LookupError("Essa luta não existe.")
    data, people = json.loads(row["log"]), {}
    poses = ("idle", "attack", "guard", "hurt", "happy", "sad")
    for key, owner in (("a", row["a_user"]), ("b", row["b_user"])):
        f = data[key]
        f["owner"] = feed._person(con, owner, people) if owner else None
        f["sprite"] = petart.sprite(f.pop("seed"), f["element"], f["stage"], f["form"], poses)
    return {"id": row["id"], "at": row["at"], "winner": row["winner"], "mine": "a" if user.id == row["a_user"] else "b", **data}


def forget(con: sqlite3.Connection, user_id: int) -> None:
    """Apaga os bichinhos de uma conta que está sendo excluída. As lutas com outras pessoas ficam no diário delas, sem
    a reprise."""
    con.execute("DELETE FROM pet_battles WHERE ? IN (a_user, b_user)", (user_id,))
    con.execute("DELETE FROM pet_events WHERE user_id = ?", (user_id,))
    con.execute("DELETE FROM pets WHERE user_id = ?", (user_id,))
