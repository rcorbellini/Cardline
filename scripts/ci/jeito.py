"""A régua do jeito (a Rede Neural v2, o PR #1): o que a ficha faz o bichinho fazer, medido contra o gêmeo.

O pedido do dono (20/12/2026): "réguas são sempre bem vindas, medir tudo que dá e colocar na pipe/action". Cada parte devolve
linhas `{linha: {coluna: valor}}`, com sementes fixas (a mesma pasta dá o mesmo número), e entra na régua `jeito` da esteira
(`scripts/ci/reguas.py comparar jeito`), a main de antes contra o PR. A parte que a main de antes não tem sai em branco.

- **Os chefões aprendendo** (`chefoes_aprendendo`): o golpe do nível 60, sozinho contra o chefão de evento, `ROUNDS` rodadas
  em que a rede escolhe o jeito (`petreunion.BOSS_MOVES`) e aprende com cada uma (`pet.learn_boss`, firmando no sono de
  `SLEEP_EVERY` em `SLEEP_EVERY` rodadas), contra o gêmeo que luta igual e não aprende. O dano, as quedas e o que ele levou
  (em vidas) das primeiras e das últimas `WINDOW` rodadas, e o que a rede escolheu no fim.
- **A ficha prevê** (`previsibilidade`): `PETS` bichinhos de sementes diferentes, cada um contra o gêmeo de ficha neutra (os
  eixos no meio e sem traços), no desafio (a fração de ataques) e no chefão (a fração de vezes que colou). A ficha prevê o lado
  pela Coragem: o ousado ataca e cola mais que o gêmeo, o cauteloso menos. O acerto é a fração em que o lado bateu (entre os de
  Coragem longe do meio) e a correlação entre a Coragem e a diferença.
- **O dia e a noite** (`dia_noite`): o mais ousado e o mais cauteloso das sementes, no desafio de dia e de noite (a fração de
  ataques e de recuos), e as regras do relógio (o sair sozinho, o voltar para casa e a expedição) pelos eixos.
- **Sozinho** (`sozinho`): os presentes e os desafios por conta própria numa semana, pela conta das regras (`pet._auto_gift`,
  `pet._auto_duel`), com `TOGETHER` horas juntos e acordados por dia.
- **As vocações** (`vocacoes`): o Caseiro, o Catador, o Inquieto e o Xereta contra o gêmeo sem nada: o rancho, a expedição, o
  que cai na defesa, a cena da Praça, o desafio (`DUELS` lutas) e os chefões (`BOSS_ROUNDS` rodadas).
"""

from __future__ import annotations

import statistics

LEVEL = 60
ROUNDS, WINDOW, SLEEP_EVERY = 48, 8, 12
BOSS_PLACES = ("pedreira", "vulcao", "bosque")
PETS = 16
DUELS = 30
BOSS_ROUNDS = 12
TOGETHER = 6
MOVES = ("ataca", "defende", "especial", "hesita")


def _game():
    import arena_balance as AB
    from cardline import pet, petarena, petbirth, petbrain, petdefense, petidentity, petlean, petmind, petmoments, petreunion
    return AB, pet, petarena, petbirth, petbrain, petdefense, petidentity, petlean, petmind, petmoments, petreunion


def _make(seed: int, traits: list | None = None, neutral: bool = False, at: float | None = None):
    AB, pet, *_ = _game()
    from cardline import petidentity
    row, st, items = AB.make(seed=seed, level=LEVEL, gear=dict(AB.TREE_LEVELS)[LEVEL], build="equilibrado", learned={},
                             **AB.tree_kit("golpe", LEVEL, element="mare"))
    st["birth"] = {"traits": list(traits or [])}
    st["sleep_until"] = 0.0
    if neutral:  # o gêmeo de ficha neutra: os eixos no meio (o temperamento da rede no meio também)
        ident = petidentity.from_seed(seed)
        ident["base"] = dict.fromkeys(ident["base"], 0.0)
        st["identity"] = ident
    if at is not None:
        st["at"] = at
    return row, st, items


def _event(place: str):
    *_, petdefense, _, _, _, _, R = _game()
    spec = petdefense.BOSSES[place]
    bros = [dict(k=0, place=place, key=spec["key"], element=spec.get("element"), role=R.ROLE_OF.get(place, "golpe"),
                 hp=R.HP, alive=True)]
    return bros, R.solo_event(place, {}, 1, False)


def _boss_round(row, st, items, now: float, place: str, salt: str) -> dict:
    *_, R = _game()
    f = R.brawler(row, st, items, now, place) | {"awake": True}
    bros, event = _event(place)
    return R.fight([f], [0], [False], bros, salt, event=event)["pets"][0]


# --- os chefões aprendendo ---------------------------------------------------------------------------------------------------
def _learning(job) -> tuple[str, dict]:
    place, seed = job
    AB, pet, *_ , petmind, _, R = _game()
    if not hasattr(R, "BOSS_MOVES"):
        return place, {}
    out = {}
    for learn in (True, False):
        row, st, items = _make(seed)
        dealt, falls, taken, seen = [], [], [], {}
        for k in range(ROUNDS):
            now = AB.NOW + k * 100.0
            r = _boss_round(row, st, items, now, place, f"aprende:{place}:{k}")
            dealt.append(sum(r["dealt"]))
            falls.append(r["falls"])
            taken.append(r["taken"] / max(1.0, r["hp_max"]))
            if k >= ROUNDS - WINDOW:
                for m, n in (r.get("mind") or {}).get("seen", {}).items():
                    seen[m] = seen.get(m, 0) + n
            if learn and r.get("mind"):
                pet.learn_boss(row, st, r["mind"], r["falls"] == 0, now)
                if (k + 1) % SLEEP_EVERY == 0:
                    petmind.consolidate(st, now)
        out["aprende" if learn else "gemeo"] = {"dealt": dealt, "falls": falls, "taken": taken, "seen": seen}
    return place, out


def chefoes_aprendendo(pool) -> dict:
    *_, petdefense, _, _, _, _, R = _game()
    if not hasattr(R, "BOSS_MOVES"):
        return {}
    rows: dict = {}
    jobs = [(p, s) for p in BOSS_PLACES for s in (11, 12)]
    got: dict = {}
    for place, r in pool.map(_learning, jobs):
        got.setdefault(place, []).append(r)
    for place, runs in got.items():
        def avg(who, key, part):
            vals = [x for r in runs for x in (r[who][key][:WINDOW] if part == 0 else r[who][key][-WINDOW:])]
            return statistics.mean(vals) if vals else 0.0
        seen = {}
        for r in runs:
            for m, n in r["aprende"]["seen"].items():
                seen[m] = seen.get(m, 0) + n
        tot = sum(n for m, n in seen.items() if m in MOVES) or 1
        label = petdefense.BOSSES[place]["label"]
        rows[f"Chefões aprendendo · {label}"] = {
            "dano antes": round(avg("aprende", "dealt", 0)), "dano depois": round(avg("aprende", "dealt", 1)),
            "gêmeo depois": round(avg("gemeo", "dealt", 1)),
            "quedas antes": round(avg("aprende", "falls", 0), 2), "quedas depois": round(avg("aprende", "falls", 1), 2),
            "gêmeo quedas": round(avg("gemeo", "falls", 1), 2),
            "levou antes": f"{avg('aprende', 'taken', 0):.0%}", "levou depois": f"{avg('aprende', 'taken', 1):.0%}",
            "gêmeo levou": f"{avg('gemeo', 'taken', 1):.0%}",
            "colou": f"{seen.get('ataca', 0) / tot:.0%}", "distância": f"{seen.get('defende', 0) / tot:.0%}",
            "saiu do combo": f"{seen.get('hesita', 0) / tot:.0%}"}
    return rows


# --- a ficha prevê ------------------------------------------------------------------------------------------------------------
def _duels(row, st, items, n: int, now: float, salt: int) -> dict:
    AB, pet, petarena, *_ = _game()
    moves = dict.fromkeys(MOVES, 0)
    wins = 0
    for k in range(n):
        t = now + k * 600 if now else AB.NOW + k * 600
        if st.get("at") is not None:
            st["at"] = t
        me = petarena.fighter(row, st, items, t)
        orow, ost, oitems = _make(90_000 + salt * 1000 + k, at=t if st.get("at") is not None else None)
        foe = petarena.fighter(orow, ost, oitems, t)
        fs = [me, foe]
        side = petarena.pacts(fs, k, (0, 1))
        winners, _ = petarena.brawl(fs, side, t, salt * 1000 + k, petarena.TIME, last=True, hunt=True)
        wins += 0 in winners[:1]
        for key, v in fs[0]["seen"].items():
            did = key.split("|")[2]
            moves[did] = moves.get(did, 0) + v
    tot = sum(moves.values()) or 1
    return {"share": {m: moves.get(m, 0) / tot for m in MOVES}, "wins": wins / max(1, n)}


def _boss_share(row, st, items, place: str, n: int, salt: str) -> float | None:
    AB, *_ = _game()
    seen = {}
    for k in range(n):
        r = _boss_round(row, st, items, AB.NOW + k * 100.0, place, f"{salt}:{k}")
        for m, c in (r.get("mind") or {}).get("seen", {}).items():
            seen[m] = seen.get(m, 0) + c
    tot = sum(c for m, c in seen.items() if m in MOVES)
    return seen.get("ataca", 0) / tot if tot else None


def _predict(seed: int) -> dict:
    AB, pet, petarena, petbirth, petbrain, petdefense, petidentity, *_ = _game()
    row, st, items = _make(seed)
    _, twin, _ = _make(seed, neutral=True)
    out = {"seed": seed, "coragem": petidentity.axis(st, seed, "coragem")}
    me, tw = _duels(row, st, items, DUELS, 0, seed), _duels(row, twin, items, DUELS, 0, seed)
    out["duel"] = me["share"]["ataca"] - tw["share"]["ataca"]
    a, b = _boss_share(row, st, items, "pedreira", 4, f"prev:{seed}"), _boss_share(row, twin, items, "pedreira", 4, f"prev:{seed}")
    out["boss"] = None if a is None or b is None else a - b
    return out


def _pearson(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 3 or statistics.pstdev(xs) == 0 or statistics.pstdev(ys) == 0:
        return None
    mx, my = statistics.mean(xs), statistics.mean(ys)
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / len(xs)
    return cov / (statistics.pstdev(xs) * statistics.pstdev(ys))


def previsibilidade(pool) -> dict:
    res = list(pool.map(_predict, [1000 + 37 * i for i in range(PETS)]))
    rows = {}
    for key, label in (("duel", "no desafio, a fração de ataques"), ("boss", "no chefão, a fração de vezes que colou")):
        pts = [(r["coragem"], r[key]) for r in res if r[key] is not None]
        far = [(c, d) for c, d in pts if abs(c) >= .2 and abs(d) > 1e-9]
        hit = sum((c > 0) == (d > 0) for c, d in far)
        corr = _pearson([c for c, _ in pts], [d for _, d in pts])
        rows[f"A ficha prevê · {label}"] = {
            "bichinhos": len(pts), "acerto do lado": f"{hit}/{len(far)}" if far else "—",
            "correlação": "—" if corr is None else round(corr, 2),
            "diferença média": f"{statistics.mean(abs(d) for _, d in pts):.0%}" if pts else "—"}
    return rows


# --- o dia e a noite -----------------------------------------------------------------------------------------------------------
def _clock(job) -> tuple[int, dict]:
    seed, night = job
    AB, *_ = _game()
    t = AB.NOW + (10 * 3600 if night else 0)  # AB.NOW é 11h13 (UTC−3): mais 10 horas, 21h13
    row, st, items = _make(seed, at=t)
    r = _duels(row, st, items, DUELS, t, seed + (500 if night else 0))
    return seed, {"night": night, **r["share"]}


def dia_noite(pool) -> dict:
    AB, pet, petarena, petbirth, petbrain, petdefense, petidentity, petlean, *_ = _game()
    if not hasattr(petlean, "is_night"):
        return {}
    seeds = [1000 + 37 * i for i in range(PETS)]
    cor = {s: petidentity.axis({}, s, "coragem") for s in seeds}
    bold, shy = max(seeds, key=cor.get), min(seeds, key=cor.get)
    got = {}
    for seed, r in pool.map(_clock, [(s, n) for s in (bold, shy) for n in (False, True)]):
        got.setdefault(seed, {})["noite" if r["night"] else "dia"] = r
    rows = {}
    for seed, label in ((bold, "o mais ousado"), (shy, "o mais cauteloso")):
        d, n = got[seed]["dia"], got[seed]["noite"]
        rows[f"Dia e noite · {label} (Coragem {cor[seed]:+.2f})"] = {
            "ataca de dia": f"{d['ataca']:.0%}", "ataca de noite": f"{n['ataca']:.0%}",
            "recua de dia": f"{d['hesita']:.0%}", "recua de noite": f"{n['hesita']:.0%}"}
    day, night = AB.NOW, AB.NOW + 10 * 3600
    cur = {s: petidentity.axis({}, s, "curiosidade") for s in seeds}
    for seed, label in ((max(seeds, key=cur.get), "o mais experimentador"), (min(seeds, key=cur.get), "o mais apegado")):
        rows[f"Dia e noite · {label} (Curiosidade {cur[seed]:+.2f})"] = {
            "sai sozinho de dia": f"{petlean.night_roam(_ident(seed), day):.2f}x", "sai sozinho de noite": f"{petlean.night_roam(_ident(seed), night):.2f}x",
            "acha na expedição de noite": f"{petlean.trip(_ident(seed), night)['luck']:.2f}x"}
    return rows


def _ident(seed: int) -> dict:
    from cardline import petidentity
    st: dict = {}
    petidentity.ensure(st, seed)
    return st


# --- sozinho -------------------------------------------------------------------------------------------------------------------
def sozinho(pool) -> dict:
    AB, pet, *_ , petmoments, _ = _game()
    if not hasattr(pet, "GIFT_CHANCE"):
        return {}
    rows = {}
    top = petmoments.PASSION_MAX
    for v in (pet.GIFT_AT, (pet.GIFT_AT + top) / 2, top):
        cells = {}
        for laco in (-.5, 0.0, .5):
            p = min(1.0, pet.GIFT_CHANCE * min(1.0, v / top) * (1 + .6 * laco))
            cells[f"Laço {laco:+.1f}"] = round(7 * (1 - (1 - p) ** TOGETHER), 1)
        rows[f"Sozinho · presentes por semana (amizade {v:g})"] = cells
    for v in (pet.DUEL_AT, (pet.DUEL_AT + top) / 2, top):
        cells = {}
        for pride, nerve, label in ((-.5, -.5, "humilde e cauteloso"), (0.0, 0.0, "no meio"), (.5, .5, "competitivo e ousado")):
            day = .5 * pride
            p = [min(1.0, max(0.0, pet.DUEL_CHANCE * min(1.0, v / top) * (1 + .5 * pride + d + .5 * nerve))) for d in (day, 0.0)]
            miss = (1 - p[0]) ** (TOGETHER / 2) * (1 - p[1]) ** (TOGETHER / 2)  # metade das horas de dia, metade de noite
            cells[label] = round(7 * (1 - miss), 1)
        rows[f"Sozinho · desafios por semana (rivalidade {v:g})"] = cells
    return rows


# --- as vocações ---------------------------------------------------------------------------------------------------------------
def _vocation(job) -> tuple[str, dict]:
    lean = job
    AB, pet, petarena, petbirth, *_ = _game()
    traits = [lean] if lean else []
    row, st, items = _make(4242, traits)
    duel = _duels(row, st, items, DUELS, 0, 77)
    falls = 0
    for k in range(BOSS_ROUNDS):
        falls += _boss_round(row, st, items, AB.NOW + k * 100.0, "pedreira", f"vocacao:{k}")["falls"]
    return lean or "", {"wins": duel["wins"], "falls": falls / BOSS_ROUNDS}


def vocacoes(pool) -> dict:
    AB, pet, petarena, petbirth, petbrain, petdefense, petidentity, petlean, *_ = _game()
    if not hasattr(petlean, "RANCH"):
        return {}
    from cardline import petranch
    leans = ["", *[x for x in ("caseiro", "catador", "inquieto", "xereta") if x in petbirth.TRAITS]]
    got = dict(pool.map(_vocation, leans))
    rows = {}
    for lean in leans:
        st = {"birth": {"traits": [lean] if lean else []}}
        base = petranch.job_rate("folha", "comum", None)
        trip = petlean.trip(st)
        rows[f"Vocação · {lean.capitalize() if lean else 'gêmeo sem nada'}"] = {
            "rancho": f"{petranch.job_rate('folha', 'comum', None, st) / base:.2f}x",
            "tempo fora": f"{trip['hours']:.2f}x", "acha na expedição": f"{trip['luck']:.2f}x",
            "cai na defesa": f"{petlean.loot(st):.2f}x", "larga o posto": f"{petlean.defense(st)['roam']:.2f}x",
            "cena da Praça": f"{min(.5, 1 / 3 * petlean.roams(st)):.0%}",
            "vence o desafio": f"{got[lean]['wins']:.0%}", "quedas no chefão": round(got[lean]["falls"], 2)}
    return rows


PARTS = (chefoes_aprendendo, previsibilidade, dia_noite, sozinho, vocacoes)


def measure(pool) -> dict:
    out: dict = {}
    for part in PARTS:
        try:
            out |= part(pool)
        except Exception as e:  # a main de antes sem o que a parte usa: a parte sai em branco, as outras seguem
            out[f"{part.__name__} (não rodou)"] = {"erro": type(e).__name__}
    return out
