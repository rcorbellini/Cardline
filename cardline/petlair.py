"""O covil dos chefões (16/11/2026): o chefão de cada lugar, em graus de I a X, com prêmio que não cai em outro lugar.

O dono: "chefes praticamente impossíveis com loots melhores; uma vez que consegue derrotar, farmar precisa ainda ser difícil;
os itens deles precisam ser algo diferente, que não cai em outro lugar e ajuda de fato".

- **Os graus:** o grau T é o chefão do lugar com a força do nível de defesa `LEVELS[T]` (o I, do nível 20; o X, do 650),
  com a vida fixa (não cresce junto com quem joga: o X continua quase impossível). Vencer um grau abre o seguinte.
- **A luta:** o time (o seu e os amigos acordados que estão no lugar, como na defesa) no meio, o chefão colado nele,
  mordendo pela força do grau e usando o ataque dele; quem cai fica de fora. Passa quem derruba o chefão antes de
  `FIGHT_TIME` segundos. Um alvo só: o golpe (o crítico, a sangria) rende aqui o que o arcano rende nas levas.
- **A mecânica da semana** (`AFFIXES`, duas por semana, as mesmas para todo mundo): blindado, espelho, furioso,
  curandeiro, imune a um elemento.
- **As tentativas:** `TRIES` por dia em cada chefão, e cada uma gasta energia.
- **O prêmio:** a primeira vitória da semana em cada grau dá o prêmio grande (um item do nível do grau, com a sorte do
  chefão; pó de forja; às vezes a pedra de proteção; às vezes a **relíquia** do chefão, mais nos graus altos, e do VIII
  em diante já com três estrelas). Depois, na mesma semana, o mesmo grau só dá fragmentos dele, que sobem a relíquia de
  estrela (`petgear.RELICS`).
"""

from __future__ import annotations

import json
import random
import sqlite3
import zlib
from datetime import datetime

from . import auth, feed, pet, petdefense, petgear, petgoals

TIERS = 10
LEVELS = (0, 20, 50, 90, 140, 200, 270, 350, 440, 540, 650)  # o nível de defesa que cada grau equivale: o X fica além de tudo o que já caiu
FIGHT_TIME = 90.0  # quanto dura a luta (depois, o chefão fica)
HP_K = 10.0  # a vida do chefão: a de um monstrinho do nível do grau, vezes a do chefão (BOSSES.hp), vezes isto
BITE = 6.0  # a mordida do chefão no covil, em monstrinhos do nível do grau (na defesa, `petdefense.BOSS_BITE`)
TRIES = 3  # tentativas por dia em cada chefão
ENERGY = 20  # a energia de cada tentativa
ROMAN = ("", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X")
RELIC_CHANCE = (0, .02, .03, .04, .06, .08, .11, .14, .18, .22, .25)  # na primeira vitória da semana, por grau
ANCESTRAL = 8  # do grau VIII em diante a relíquia sai com três estrelas
STONE = .3  # a chance da pedra de proteção na primeira vitória da semana (mais 5% por grau)
AFFIXES = {
    "blindado": {"label": "Blindado", "text": "A casca segura 40% do golpe comum (o poder passa)."},
    "espelho": {"label": "Espelho", "text": "Um quinto do dano do crítico volta em quem bateu."},
    "furioso": {"label": "Furioso", "text": "Depois de 45 segundos ele morde o dobro, duas vezes mais depressa: derrube antes."},
    "curandeiro": {"label": "Curandeiro", "text": "A cada 20 segundos chama duas curandeiras que o curam: derrube-as."},
    "imune": {"label": "Imune", "text": "Um elemento quase não machuca (um quarto do dano)."},
}
WHEEL_LABELS = {"brasa": "à Brasa", "mare": "à Maré", "folha": "à Folha", "raio": "ao Raio", "sombra": "à Sombra", "rocha": "à Rocha"}


def week(now: float) -> str:
    """A semana (ISO) de agora: o prêmio grande e as mecânicas valem por ela."""
    y, w, _ = datetime.fromtimestamp(now).isocalendar()
    return f"{y}-{w:02d}"


def affixes(now: float) -> dict:
    """As duas mecânicas da semana (as mesmas para todo mundo) e, com a imunidade, o elemento."""
    rng = random.Random(f"covil:{week(now)}")
    keys = rng.sample(sorted(AFFIXES), 2)
    out = {"keys": keys, "element": rng.choice(pet.WHEEL) if "imune" in keys else None}
    out["labels"] = [AFFIXES[k]["label"] + (f" {WHEEL_LABELS[out['element']]}" if k == "imune" else "") for k in keys]
    out["texts"] = [AFFIXES[k]["text"] for k in keys]
    return out


def bosses() -> dict[str, dict]:
    """Os chefões com covil: um por lugar de defesa que tem chefão (o Forte não tem)."""
    return {place: spec for place, spec in petdefense.BOSSES.items() if place in petdefense.OF}


def level(tier: int) -> int:
    """O nível de defesa que o grau equivale."""
    return LEVELS[tier]


def tier_hp(place: str, tier: int) -> float:
    spec = petdefense.BOSSES[place]
    return petdefense.hp_at(level(tier)) * spec["hp"] * HP_K


def setup(place: str, tier: int, aff: dict) -> dict:
    """O que a luta precisa (`petdefense.simulate(lair=...)`): o chefão colado no time, quem ele chama e as mecânicas."""
    spec = petdefense.BOSSES[place]
    base = petdefense.hp_at(level(tier))
    element = spec["element"] or random.Random(f"{place}:{tier}").choice(pet.WHEEL)
    boss = petdefense._monster(spec["key"], spec | {"lives": 0}, base, 0.0, element, None)
    boss["hp"] = tier_hp(place, tier)
    boss.update(boss=True, skill=spec["skill"], every=spec.get("every", 0.0), fireproof=bool(spec.get("fireproof")), swim=bool(spec.get("swim")),
                minion=base * BITE / petdefense.BOSS_BITE, x0=petdefense.PATH - petdefense.SURV_STOP, lane=4, speed=0.0)
    if "blindado" in aff["keys"]:
        boss["armor"] = min(.8, boss["armor"] + .4)
    queue = [boss]
    if "curandeiro" in aff["keys"]:  # as curandeiras, de 20 em 20 segundos, do lado dele
        heal = petdefense.MONSTERS["curandeira"]
        for t in range(20, int(FIGHT_TIME), 20):
            for k in range(2):
                m = petdefense._monster("curandeira", heal, base, float(t) + k * .4, element, None)
                m.update(heals=.02, lane=3 + 2 * k)
                queue.append(m)
    queue.sort(key=lambda m: m["t"])
    return {"queue": queue, "time": FIGHT_TIME, "mirror": .2 if "espelho" in aff["keys"] else 0.0,
            "immune": aff["element"] if "imune" in aff["keys"] else None, "fury_at": 45.0 if "furioso" in aff["keys"] else 1e9}


def fight(place: str, tier: int, fighters: list[dict], aff: dict, record: bool = False) -> dict:
    """Uma luta no covil: o resultado da defesa em modo covil (`won`, a vida que sobrou do chefão, a reprise)."""
    res = petdefense.simulate(place, level(tier), fighters, record=record, lair=setup(place, tier, aff))
    res["won"] = res["passed"]
    res["boss_hp"] = tier_hp(place, tier)
    return res


# --- a conta ---------------------------------------------------------------------------------------

def _row(con: sqlite3.Connection, user_id: int, boss: str) -> dict:
    r = con.execute("SELECT * FROM pet_lairs WHERE user_id = ? AND boss = ?", (user_id, boss)).fetchone()
    return {"best": r["best"], "week": r["week"], "won": json.loads(r["won"] or "[]"), "day": r["day"], "tries": r["tries"]} if r else \
        {"best": 0, "week": None, "won": [], "day": None, "tries": 0}


def _save(con: sqlite3.Connection, user_id: int, boss: str, r: dict) -> None:
    con.execute("INSERT INTO pet_lairs(user_id, boss, best, week, won, day, tries) VALUES (?, ?, ?, ?, ?, ?, ?)"
                " ON CONFLICT(user_id, boss) DO UPDATE SET best = excluded.best, week = excluded.week, won = excluded.won,"
                " day = excluded.day, tries = excluded.tries",
                (user_id, boss, r["best"], r["week"], json.dumps(r["won"]), r["day"], r["tries"]))


def prize(tier: int) -> dict:
    """O prêmio do grau, para a página desenhar (os mesmos números de `challenge`): o pó, a chance da pedra, os fragmentos
    e as moedas da primeira vitória da semana, e os fragmentos da vitória repetida."""
    return {"po": 20 * tier, "stone": round(STONE + .05 * tier, 2), "frags": 2 * tier, "coins": 50 * tier, "repeat": tier}


def star_cost(stars: int | None) -> int | None:
    """Os fragmentos da próxima estrela da relíquia (`star`); sem a relíquia ou com todas as estrelas, nenhum."""
    return petgear.STAR_FRAG * max(1, stars) if stars and stars < petgear.STARS_MAX else None


def view(con: sqlite3.Connection, user_id: int, here: str, now: float) -> dict:
    """O covil para a página: a mecânica da semana e cada chefão (o grau aberto, o melhor, os vencidos na semana, as
    tentativas de hoje, a relíquia que a conta tem e os fragmentos)."""
    wk, day = week(now), datetime.fromtimestamp(now).date().isoformat()
    mats = petgear.mats(con, user_id)
    have = {r["effect"]: petgear.refine_of(r) for r in con.execute("SELECT * FROM pet_gear WHERE user_id = ? AND kind = ?", (user_id, petgear.RELIC))}
    out = []
    for place, spec in bosses().items():
        r = _row(con, user_id, spec["key"])
        relic = petgear.RELICS[spec["key"]]
        out.append({"place": place, "key": spec["key"], "label": spec["label"], "here": place == here, "element": spec["element"],
                    "text": spec["text"], "best": r["best"], "open": min(TIERS, r["best"] + 1),
                    "won": r["won"] if r["week"] == wk else [], "tries": TRIES - (r["tries"] if r["day"] == day else 0),
                    "relic": {"label": relic["label"], "text": petgear.relic_text(spec["key"], have.get(spec["key"]) or 1), "build": relic.get("build"), "stars": have.get(spec["key"]),
                              "frags": mats.get(f"frag:{spec['key']}", 0), "need": star_cost(have.get(spec["key"]))},
                    "tiers": [{"tier": t, "roman": ROMAN[t], "relic": RELIC_CHANCE[t]} | prize(t) for t in range(1, TIERS + 1)]})
    return {"week": wk, "affixes": affixes(now), "bosses": out, "tries": TRIES, "energy": ENERGY, "stars_max": petgear.STARS_MAX}


def challenge(con: sqlite3.Connection, user: auth.User, place: str, tier: int, now: float) -> dict:
    """Desafia o chefão do lugar onde o seu está, no grau escolhido. Gasta uma tentativa e energia; ganha o prêmio."""
    found = pet._living(con, user.id, now)
    if found is None:
        raise LookupError("Choque um ovo antes.")
    row, state = found
    spec = bosses().get(place)
    if spec is None:
        raise ValueError("Esse lugar não tem chefão.")
    if state["place"] != place:
        raise pet.Limit(f"O covil {petdefense.boss_the(spec, before='de')} fica {petdefense.IN[place]}: vá até lá.")
    if pet.asleep(state, now) or state.get("trip"):
        raise pet.Limit(f"{row['name']} precisa estar acordado e no lugar.")
    if state["energy"] < ENERGY:
        raise pet.Limit(f"{row['name']} está sem energia para o chefão (pede {ENERGY}).")
    wk, day = week(now), datetime.fromtimestamp(now).date().isoformat()
    r = _row(con, user.id, spec["key"])
    if r["day"] != day:
        r.update(day=day, tries=0)
    if r["week"] != wk:
        r.update(week=wk, won=[])
    if r["tries"] >= TRIES:
        raise pet.Limit(f"As {TRIES} tentativas de hoje {petdefense.boss_the(spec, before='em')} acabaram. Amanhã tem mais.")
    if not 1 <= tier <= min(TIERS, r["best"] + 1):
        raise pet.Limit(f"Vença o grau {ROMAN[max(1, r['best'])]} antes.")
    aff = affixes(now)
    team = petdefense.team(con, row, state, now, "pvm")  # contra o chefão: os efeitos de chefão dos únicos
    res = fight(place, tier, team, aff, record=True)
    state["energy"] = pet._clamp(state["energy"] - ENERGY)
    r["tries"] += 1
    got: list[str] = []
    rng = random.Random(zlib.crc32(f"covil:{user.id}:{spec['key']}:{tier}:{now}".encode()))
    frag = f"frag:{spec['key']}"
    if res["won"]:
        first = tier not in r["won"]
        r["best"] = max(r["best"], tier)
        if first:
            r["won"].append(tier)
            petgoals.tick(con, row, state, "covil", now)  # os objetivos (o grau da semana; o X conta na vida)
            if tier == TIERS:
                petgoals.tick(con, row, state, "covil_x", now)
            worth = level(tier) + petdefense.REGIONS.get(place, {}).get("start", 0)
            item = petgear.make(rng, worth, 1, pet.PLACES[place].get("element") if rng.random() < .5 else None,
                                petgear.cap(pet.level_of(state["xp"]), now), petgear.favored(pet.PLACES[place].get("element")))
            if petgear.add(con, user.id, item, f"covil:{spec['key']}:{tier}", now):
                got.append(f"{petgear.name(item)} ({petgear.RARITIES[item['rarity']]['label'].lower()})")
            else:
                got.append(f"{petgear.scrap_po(item)} de pó (o baú estava cheio)")
            pz = prize(tier)
            petgear.give(con, user.id, "po", pz["po"], "covil")
            got.append(f"{pz['po']} de pó de forja")
            if rng.random() < STONE + .05 * tier:
                petgear.give(con, user.id, "pedra", 1)
                got.append("uma pedra de proteção")
            if rng.random() < RELIC_CHANCE[tier]:
                got.append(_relic(con, user.id, spec, tier, now))
            petgear.give(con, user.id, frag, 2 * tier)
            got.append(f"{2 * tier} fragmentos")
            state["coins"] += 50 * tier
            petgear.flow(con, user.id, "moedas", 50 * tier, "covil")
            state["xp"] += 20 * tier
            got.append(f"{50 * tier} moedas")
        else:
            petgear.give(con, user.id, frag, tier)
            got.append(f"{tier} fragmentos (o prêmio grande deste grau já saiu nesta semana)")
        text = f"{row['name']} derrubou {petdefense.boss_the(spec)} no grau {ROMAN[tier]}! Ganhou {pet._names(got)}."
    else:
        pct = round((1 - res["lair"]["left"] / res["boss_hp"]) * 100)
        text = f"{petdefense.boss_the(spec, cap=True)} aguentou: o time tirou {pct}% da vida {'dela' if spec.get('art') == 'a' else 'dele'} no grau {ROMAN[tier]}."
    with con:
        _save(con, user.id, spec["key"], r)
        pet._event(con, row, "boss", text, now)
        pet._save(con, row, state, now)
    return {"won": res["won"], "text": text, "tier": tier, "roman": ROMAN[tier], "boss": spec["label"], "key": spec["key"],
            "left": res["lair"]["left"], "hp": res["boss_hp"], "time": res["time"], "team": [f["name"] for f in team],
            "affixes": aff["labels"], "tries": TRIES - r["tries"]}


def _relic(con: sqlite3.Connection, user_id: int, spec: dict, tier: int, now: float) -> str:
    """A relíquia do chefão: a primeira entra no baú (do grau VIII em diante, com três estrelas); a repetida vira fragmentos."""
    if con.execute("SELECT 1 FROM pet_gear WHERE user_id = ? AND kind = ? AND effect = ?", (user_id, petgear.RELIC, spec["key"])).fetchone():
        petgear.give(con, user_id, f"frag:{spec['key']}", 10 * tier)
        return f"a relíquia de novo (virou {10 * tier} fragmentos)"
    stars = 3 if tier >= ANCESTRAL else 1
    cur = con.execute("INSERT INTO pet_gear(user_id, kind, shape, rarity, level, element, seed, found_at, source, effect, refine)"
                      " VALUES (?, ?, 0, 'lendario', ?, NULL, ?, ?, ?, ?, ?)",
                      (user_id, petgear.RELIC, level(tier), zlib.crc32(spec["key"].encode()), petgear._iso(now), f"covil:{spec['key']}:{tier}",
                       spec["key"], stars))
    return f"a relíquia {petgear.RELICS[spec['key']]['label']}{' ancestral' if stars > 1 else ''} (id {cur.lastrowid})"


def star(con: sqlite3.Connection, user_id: int, item_id: int) -> str:
    """Sobe a relíquia de estrela com os fragmentos do chefão dela (`petgear.STAR_FRAG` por estrela que ela já tem)."""
    item = petgear.own(con, user_id, item_id)
    if item["kind"] != petgear.RELIC:
        raise ValueError("Só a relíquia sobe de estrela.")
    stars = max(1, petgear.refine_of(item))
    if stars >= petgear.STARS_MAX:
        raise ValueError("Essa relíquia já tem todas as estrelas.")
    cost = star_cost(stars)
    if not petgear.take(con, user_id, f"frag:{item['effect']}", cost):
        raise ValueError(f"Faltam fragmentos: a próxima estrela pede {cost} do chefão dela.")
    con.execute("UPDATE pet_gear SET refine = ? WHERE id = ?", (stars + 1, item_id))
    return f"{petgear.RELICS[item['effect']]['label']} subiu para {stars + 1} estrelas."


def forget(con: sqlite3.Connection, user_id: int) -> None:
    con.execute("DELETE FROM pet_lairs WHERE user_id = ?", (user_id,))
