"""A régua C: a continuidade entre gerações (o checklist dos talentos v2, itens C1 a C9 e EB1; a revisão 2, §3 e §12).

A premissa (o dono, 15/12/2026): a temporada é a vida do bichinho, não a da conta. O bichinho morre, os itens e os recordes
ficam, e o próximo precisa continuar. Esta régua pega as contas de verdade (o banco só para ler, `mode=ro`), monta o sucessor
de cada uma em cada estágio da recuperação, com o patrimônio intacto, e mede o que ele consegue no motor de hoje (a chave da
v2 desligada, o *baseline*). Com `--v2`, a mesma régua roda com a v2 ligada (`petskills.enable()`), e todo caso, o G0
também, sai do kit da árvore v2 (`petskills.tree_kit`), para comparar o mesmo com o mesmo.

    PYTHONPATH=. python scripts/bichinho_geracoes.py contas
    PYTHONPATH=. python scripts/bichinho_geracoes.py casos --saida /tmp/casos.json
    PYTHONPATH=. python scripts/bichinho_geracoes.py tempo combustivel geracoes
    PYTHONPATH=. python scripts/bichinho_geracoes.py identidade novato talentos
    PYTHONPATH=. python scripts/bichinho_geracoes.py casos --v2

**Os casos** (a revisão, §12): G0, o ativo de hoje como está (o antecessor); G1, o recém-chegado no nível 1; G2, o 50 (10
pontos no galho, a primeira habilidade da v2); G3, o 120 e o 220 (as pedras de 20 e 40 pontos, mais o custo); G4, o fim da
volta rápida (70% e 85% do nível do G0); G5, o nível do G0 de novo. G6 e G7 estão na parte `identidade`, G8 na `geracoes`.

**O sucessor** (`sucessor`): o mesmo elemento, a mesma raridade e o mesmo galho do G0 (o `lean`), vestindo os itens do G0
(`petgear.equip` não pede nível, e `petgear.release` os devolve ao baú na morte). As forças: as do ovo (14 por força, a média
do sorteio de 6 a 22, vezes o `boost` da raridade), a herança (`petlegacy.heir_share` da linhagem que a conta terá, vezes as
forças do G0), o que os níveis dão (`pet.level_gain`) e o treino: o que o G0 tem além do ovo e dos níveis, na fração do tempo
que o sucessor levou até o nível dele (a volta rápida dobra a experiência, então ele chega com menos treino). Os talentos
gastos como a régua da arena gasta (`arena_balance.tree_kit`, o galho concentrado). A rede nova (nada aprendido), sem laços.

**As medidas** (`medir`): a subida sozinho em 24 h a partir do nível da conta no lugar principal (a primeira rodada que ele
não passa, nível a nível, até 864 rodadas: o dia inteiro de defesa); a beira do covil em cada um dos doze chefões (o grau
mais alto que ele derruba sozinho na hora, `bichinho_covil_grau.Covil`), contra os graus que a conta chamou nos últimos 7
dias; o teto do item novo (`petgear.cap`, 12 vezes o nível).

**O farm de 24 h** (`farm`): o que a conta ganhou de verdade nos últimos 7 dias, por origem (`pet_flow`), vezes a retenção
de cada origem no sucessor, pela regra do código: o desmanche dos itens da defesa e do covil vale `(3 + nível) × raridade`
(`petgear.scrap_value`), e o nível do item novo é `min(o nível do chefão, 12 × o nível do bichinho)`, então as moedas do
desmanche caem com o teto, medidas nos chefões de verdade que a conta venceu (os caixotes, `pet_chests`); o pó do desmanche
vem da raridade e fica; o covil paga pelo grau, e o sucessor só perde o chamado acima da beira dele; o resto (a expedição, os
objetivos, a máquina, a liga, a Reunião, a ajuda) não depende do nível. O combustível útil por dia: o item da defesa que
pode elevar um vestido (comum, incomum ou raro, do mesmo tipo, de nível acima do vestido; `petgear.fuel`).

**O que fica de fora:** a sala ao vivo com os bichinhos de outras contas (o farm é o da sala de hoje: se a sala continua
passando, a conta continua subindo; a subida sozinho mede o resto), as mecânicas da semana do covil, o sono e a fome, a
Reunião e a Noite em detalhe (contam como as outras origens), o refino que o sucessor faria com o pó guardado, e o sorteio
das forças do ovo (a média). O tempo de cada estágio usa a experiência por dia da conta nos últimos 7 dias, constante: a
experiência vem da sala e do covil (os graus novos), que o sucessor mantém quando a beira dele passa do melhor da conta.

O bichinho aparece pelo número, nunca pelo nome do dono; as contas sintéticas (`@lucasandrade`, `@biafontes`,
`@caiomenezes`) aparecem pelo nome.
"""

from __future__ import annotations

import argparse
import copy
import json
import math
import random
import sqlite3
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import arena_balance as AB  # noqa: E402
import bichinho_covil_grau as CG  # noqa: E402

from cardline import pet, petarena, petdefense, petgear, petgoals, petlair, petlegacy, petskills, pettalents  # noqa: E402

DB = Path.home() / "cardline" / "data" / "cardline.db"
DAY = 86400.0
ROUNDS_DAY = int(DAY / petdefense.LEVEL_TIME)  # 864 rodadas da defesa num dia
WEEK = 7
SYNTH = {68: "@lucasandrade", 69: "@biafontes", 70: "@caiomenezes"}
BOSS_RARITY = None  # a raridade dos itens do chefão (`roll_rarity` com sorte 1), calculada uma vez
X = pet.xp_for
OPTS = {"v2": False}


# --- as contas de verdade ------------------------------------------------------------------------------------------------

def open_db(path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def awake(state: dict) -> dict:
    st = copy.deepcopy(state)
    st["sleep_until"] = 0.0  # acordado: a régua mede o bichinho em pé
    for k in ("trip", "called", "arena_post", "night"):
        st.pop(k, None)
    return st


def who(uid: int, pid: int) -> str:
    return f"#{pid}" + (f" ({SYNTH[uid]})" if uid in SYNTH else "")


def boss_rarity() -> dict[str, float]:
    """A chance de cada raridade no item do chefão (sorte 1: sem o comum, o resto em dobro)."""
    global BOSS_RARITY
    if BOSS_RARITY is None:
        keys = list(petgear.ORDER[1:])
        w = {k: petgear.RARITIES[k]["weight"] * (2 if k != keys[0] else 1) for k in keys}
        t = sum(w.values())
        BOSS_RARITY = {k: v / t for k, v in w.items()}
    return BOSS_RARITY


def scrap_coins(level: float) -> float:
    """As moedas esperadas de desmontar um item do chefão desse nível (a raridade pela chance)."""
    return sum(p * (3 + level) * petgear.RARITIES[k]["power"] for k, p in boss_rarity().items())


def load_account(con: sqlite3.Connection, row: sqlite3.Row, now: float) -> dict:
    """Tudo o que a régua usa de uma conta: o G0 (o ativo, acordado), os itens, os recordes, a herança que ele deixaria, a
    experiência e o que entrou por dia nos últimos 7 dias, os chefões da defesa vencidos e os chamados do covil."""
    uid = row["user_id"]
    st = awake(pet._open(row, now))
    items = [dict(i) for i in petgear.worn(con, row["id"])]
    L0 = pet.level_of(st["xp"])
    defs = {r["place"]: (r["level"], r["best"]) for r in con.execute("SELECT place, level, best FROM pet_defense WHERE user_id = ?", (uid,))}
    lairs = {r["boss"]: r["best"] for r in con.execute("SELECT boss, best FROM pet_lairs WHERE user_id = ?", (uid,))}
    since = now - WEEK * DAY
    day0 = time.strftime("%Y-%m-%d", time.localtime(since))
    flow: dict = defaultdict(lambda: defaultdict(float))
    for r in con.execute("SELECT res, src, SUM(gain) g FROM pet_flow WHERE user_id = ? AND day >= ? GROUP BY res, src", (uid, day0)):
        flow[r["res"]][r["src"]] = r["g"] / WEEK
    climbed: Counter = Counter()
    bosses: list[tuple[str, int]] = []  # (o lugar, o nível que o chefão vale) de cada chefão da defesa vencido
    # o caixote da defesa junta tudo de um lugar até a pessoa abrir: os que mudaram na semana dão os níveis dos chefões (a
    # distribuição), e a contagem por dia sai do fluxo (um item por chefão: `itens` com a origem `chefao`)
    for r in con.execute("SELECT place, data FROM pet_chests WHERE user_id = ? AND kind = 'defesa' AND updated >= ?", (uid, since)):
        d = json.loads(r["data"])
        climbed[r["place"]] += d.get("levels", 0)
        start = petdefense.REGIONS.get(r["place"], {}).get("start", 0)
        bosses += [(r["place"], b + start) for b in d.get("bosses", [])]
    calls: dict[str, list[int]] = defaultdict(list)  # os graus que a conta chamou, por chefão
    key_of = {p: s["key"] for p, s in petlair.bosses().items()}
    for r in con.execute("SELECT place, tier FROM pet_bosses WHERE owner = ? AND tier > 0 AND t0 >= ?", (uid, since)):
        if r["place"] in key_of:
            calls[key_of[r["place"]]].append(r["tier"])
    covil_items = [json.loads(r["data"]).get("grade") for r in con.execute(
        "SELECT data FROM pet_chests WHERE user_id = ? AND kind = 'covil' AND at >= ? AND json_extract(data, '$.helper') IS NULL", (uid, since))]
    main = max(climbed, key=climbed.get) if climbed else None
    if main not in petdefense.OF:
        main = max((p for p in defs if p in petdefense.OF), key=lambda p: defs[p][0], default="praca")
    full = petgoals.life_count(st) >= len(petgoals.LIFE)
    lin_now = petlegacy.lineage(con, uid)
    lin_after = min(petlegacy.LINEAGE_MAX, lin_now + petlegacy.lineage_of(st))
    xp_day = sum(flow["xp"].values())
    lean = pettalents.lean(st) or max(("golpe", "forca"), ("arcano", "inteligencia"), ("tanque", "vida"), key=lambda b: st["stats"][b[1]])[0]
    return {"uid": uid, "row": row, "st": st, "items": items, "L0": L0, "rarity": st.get("rarity", "comum"), "lean": lean,
            "element": row["element"] or "neutro", "defs": defs, "lairs": lairs, "flow": flow, "climbed": climbed, "bosses": bosses,
            "calls": calls, "covil_grades": [g for g in covil_items if g], "main": main, "full": full, "lin_now": lin_now,
            "bosses_day": flow["itens"].get("chefao", 0.0),
            "lin_after": lin_after, "heir": petlegacy.heir_share(lin_after),
            "catchup": int((petlegacy.CATCHUP_FULL if full else petlegacy.CATCHUP) * L0), "xp_day": xp_day,
            "worn": {i["kind"]: i["level"] for i in items if i["kind"] != petgear.RELIC},
            "power": petgear.power(items, row["element"]), "name": who(uid, row["id"])}


def accounts(con: sqlite3.Connection, now: float, level_min: int, only: list[int]) -> list[dict]:
    out = []
    for row in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY id").fetchall():
        if only and row["id"] not in only:
            continue
        st = pet._open(row, now)
        if st.get("dead") or pet.level_of(st.get("xp", 0)) < level_min:
            continue
        out.append(load_account(con, row, now))
    return out


# --- o sucessor ----------------------------------------------------------------------------------------------------------

def kit(build: str, level: int, element: str) -> dict:
    if OPTS["v2"]:
        return petskills.tree_kit(build, level, element)
    return AB.tree_kit(build, level, element=element if element in pet.WHEEL else "mare")


def catchup_time(L: int, c: int) -> float:
    """O tempo até o nível `L`, em experiência a uma vez (a volta rápida dobra até o nível `c`)."""
    return min(X(L), X(c)) / 2 + max(0, X(L) - X(c))


def days_to(L: int, c: int, xp_day: float) -> float:
    return catchup_time(L, c) / max(1.0, xp_day)


def sucessor(a: dict, L: int, *, rarity: str | None = None, element: str | None = None, build: str | None = None,
             heir: bool = True, train: float = 1.0, catchup: int | None = None, talents: bool = True) -> tuple[dict, dict]:
    """O sucessor da conta `a` no nível `L` (devolve a linha e o estado). O padrão é o mesmo elemento, raridade e galho do G0,
    nascido sem ativo vivo (com a herança), com o treino na fração do tempo que ele levou até `L` (`train` multiplica)."""
    st0 = a["st"]
    r0, r = a["rarity"], rarity or a["rarity"]
    L0 = a["L0"]
    c = a["catchup"] if catchup is None else catchup
    f = min(1.0, catchup_time(L, c) / X(L0)) if L0 > 1 else 0.0
    born0 = st0.get("born_stats") or {}
    apt = (1.1 + pet.MON_RARITIES[r]["talent"]) / (1.1 + pet.MON_RARITIES[r0]["talent"])
    share = a["heir"] if heir else 0.0
    stats = {}
    for k in pet.STATS:
        egg0 = born0.get(k, 14 * pet.MON_RARITIES[r0]["boost"])
        trained = max(0.0, st0["stats"][k] - egg0 - pet.level_gain(r0, L0))
        stats[k] = 14 * pet.MON_RARITIES[r]["boost"] + share * st0["stats"][k] + pet.level_gain(r, L) + trained * f * apt * train
    el = element or a["element"]
    b = build or a["lean"] or "golpe"
    k_ = kit(b, L, el) if talents else {"talents": (), "talent_tree": pettalents.new_tree(), "paths": ()}
    s = copy.deepcopy(st0)
    s.update(xp=X(L), level=L, stats=stats, rarity=r, talents=list(k_["talents"]), talent_tree=k_["talent_tree"],
             paths={str(10 * (i + 1)): p for i, p in enumerate(k_.get("paths") or ()) if p}, learned={}, lineage=a["lin_after"],
             plus=0, bonds={}, rivals={}, catchup=c, element2=None if el != a["element"] else st0.get("element2"))
    if L < pet.STAGE_LEVELS[1]:
        s["form"] = None
    if L < pet.STAGE_LEVELS[2]:
        s["style"] = None
    if L < pet.STAGE_LEVELS[3]:
        s["form2"] = None
    row = dict(a["row"])
    row["element"] = el
    row["id"] = -a["row"]["id"]  # outro número: na arena, o sucessor luta contra o G0 sem se confundir com ele
    return row, s


def g0_by_kit(a: dict) -> tuple[dict, dict]:
    """O G0 com os talentos gastos pelo kit (o da v2, com `--v2`): o mesmo com o mesmo entre a régua de hoje e a v2."""
    k_ = kit(a["lean"] or "golpe", a["L0"], a["element"])
    s = copy.deepcopy(a["st"])
    s.update(talents=list(k_["talents"]), talent_tree=k_["talent_tree"], paths={str(10 * (i + 1)): p for i, p in enumerate(k_.get("paths") or ()) if p})
    return dict(a["row"]), s


# --- as medidas ----------------------------------------------------------------------------------------------------------

WORN_OVERRIDE: dict[int, list] = {}
_worn = petgear.worn


def _worn_patched(con, pet_id):
    return WORN_OVERRIDE.get(pet_id) or _worn(con, pet_id)


petgear.worn = _worn_patched  # a beira do covil lê os itens pelo número do bichinho: o sucessor veste os do caso


def edges(con, row, st: dict, items: list, now: float) -> dict[str, int]:
    """A beira do covil em cada chefão (o grau mais alto que ele derruba sozinho na hora)."""
    WORN_OVERRIDE[row["id"]] = items
    try:
        return {spec["key"]: CG.Covil(con, row, st, place, now).edge() for place, spec in petlair.bosses().items()}
    finally:
        WORN_OVERRIDE.pop(row["id"], None)


SEEDS = 3  # as sortes da rodada em cada nível que o muro prova: passa quem passa na maioria


def wall(place: str, f: dict) -> int:
    """O muro firme contra a sorte. A régua do muro (`bichinho_muro.wall`) dobra até falhar e corta ao meio, e uma rodada
    azarada num nível redondo (1.024, 2.048) parava a busca ali, com o muro verdadeiro em 4.000. Aqui cada nível passa pela
    maioria de `SEEDS` sortes da rodada (a assinatura do time, o nível e a sorte)."""
    base = petdefense.signature([f])

    def passes(lv: int) -> bool:
        ok = 0
        for k in range(SEEDS):
            ok += bool(petdefense.simulate(place, lv, [f], seed=f"{base}:{lv}:{k}")["passed"])
            if ok * 2 > SEEDS or (k + 1 - ok) * 2 > SEEDS:
                break
        return ok * 2 > SEEDS

    lo, hi = 0, 1
    while hi <= 20_000 and passes(hi):
        lo, hi = hi, hi * 2
    if hi > 20_000:
        return 20_001
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if passes(mid) else (lo, mid)
    return hi


RETRY = petdefense.WALL_RETRY  # a rodada que falha deixa a conta no muro por tantas rodadas antes de tentar de novo
PACE_N, PACE_STEP = 12, 30  # os níveis provados acima do nível da conta em cada lugar (uma rodada cada)


def pace(place: str, f: dict, start: int) -> float:
    """A chance de passar uma rodada sozinho logo acima do nível da conta: `PACE_N` níveis, de `PACE_STEP` em `PACE_STEP`
    (uma rodada cada, a sorte pelo nível). O muro não é uma linha: há níveis difíceis (os especiais, os protegidos) que
    passam 3 vezes em 10 no meio de níveis que passam sempre, e o primeiro que falha muda muito com a sorte."""
    return statistics.fmean(petdefense.simulate(place, lv, [f], seed=f"ritmo:{place}:{lv}")["passed"]
                            for lv in range(start, start + PACE_N * PACE_STEP, PACE_STEP))


def per_day(p: float) -> float:
    """Os níveis por dia sozinho com a chance `p` por rodada: cada falha segura a conta `RETRY` rodadas no muro."""
    return 0.0 if p <= 0 else ROUNDS_DAY / (1 + RETRY * (1 - p) / p)


def paces(a: dict, row, st: dict, items: list, now: float) -> dict[str, float]:
    """A chance de passar sozinho logo acima do nível da conta, em cada lugar em que ela tem nível na defesa."""
    return {p: pace(p, petdefense.fighter(row, st, items, now, True, p), a["defs"][p][0]) for p in petdefense.OF if p in a["defs"]}


def edges(con, row, st: dict, items: list, now: float) -> dict[str, int]:
    """A beira do covil em cada chefão (o grau mais alto que ele derruba sozinho na hora)."""
    WORN_OVERRIDE[row["id"]] = items
    try:
        return {spec["key"]: CG.Covil(con, row, st, place, now).edge() for place, spec in petlair.bosses().items()}
    finally:
        WORN_OVERRIDE.pop(row["id"], None)


SEEDS = 3  # as sortes da rodada em cada nível que o muro prova: passa quem passa na maioria


def wall(place: str, f: dict) -> int:
    """O muro firme contra a sorte. A régua do muro (`bichinho_muro.wall`) dobra até falhar e corta ao meio, e uma rodada
    azarada num nível redondo (1.024, 2.048) parava a busca ali, com o muro verdadeiro em 4.000. Aqui cada nível passa pela
    maioria de `SEEDS` sortes da rodada (a assinatura do time, o nível e a sorte)."""
    base = petdefense.signature([f])

    def passes(lv: int) -> bool:
        ok = 0
        for k in range(SEEDS):
            ok += bool(petdefense.simulate(place, lv, [f], seed=f"{base}:{lv}:{k}")["passed"])
            if ok * 2 > SEEDS or (k + 1 - ok) * 2 > SEEDS:
                break
        return ok * 2 > SEEDS

    lo, hi = 0, 1
    while hi <= 20_000 and passes(hi):
        lo, hi = hi, hi * 2
    if hi > 20_000:
        return 20_001
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if passes(mid) else (lo, mid)
    return hi


def walls(a: dict, row, st: dict, items: list, now: float) -> dict[str, int]:
    """O muro sozinho (`wall`, firme contra a sorte) em cada lugar em que a conta tem nível na defesa."""
    return {p: wall(p, petdefense.fighter(row, st, items, now, True, p)) for p in petdefense.OF if p in a["defs"]}


def medir(con, a: dict, row, st: dict, items: list | None, now: float, beira: bool = True) -> dict:
    """O caso medido: a chance de passar sozinho logo acima do nível da conta em cada lugar (e os níveis por dia que isso dá
    no melhor lugar), a beira do covil em cada chefão."""
    items = a["items"] if items is None else items
    pc = paces(a, row, st, items, now)
    out = {"L": pet.level_of(st["xp"]), "forcas": round(sum(st["stats"].values())), "talentos": len(st.get("talents") or []),
           "pontos": pettalents.spent(st) if st.get("talent_tree") else 0, "poder": petgear.rating(petgear.power(items, row["element"])),
           "ritmo": pc, "passa": statistics.fmean(pc.values()) if pc else 0.0, "principal": pc.get(a["main"], 0.0),
           "sozinho_dia": max((per_day(p) for p in pc.values()), default=0.0)}
    if beira:
        out["beira"] = edges(con, row, st, items, now)
    return out


def covil_kept(a: dict, e: dict[str, int]) -> float:
    """A parte dos chamados dos últimos 7 dias que o caso derrubaria sozinho (o grau chamado até a beira dele)."""
    n = sum(len(v) for v in a["calls"].values())
    if not n:
        return 1.0
    return sum(sum(t <= e.get(k, 0) for t in v) for k, v in a["calls"].items()) / n


# --- o farm --------------------------------------------------------------------------------------------------------------

def value_ratio(levels: list[float], L: int, L0: int) -> float:
    """As moedas do desmanche dos itens que caíram, no teto do nível `L` contra o do `L0`."""
    if not levels:
        return 1.0
    top, top0 = petgear.CAP_K * L, petgear.CAP_K * L0
    return sum(scrap_coins(min(w, top)) for w in levels) / sum(scrap_coins(min(w, top0)) for w in levels)


def fuel_day(a: dict, L: int) -> float:
    """O combustível útil por dia: os itens dos chefões da defesa que elevariam um vestido (comum, incomum ou raro, do mesmo
    tipo, acima do nível dele), na distribuição dos níveis dos chefões vencidos e na contagem por dia do fluxo. O tipo pelo
    lugar (`petgear.FAVOR`) e a raridade pela chance."""
    if not a["bosses"] or not a["bosses_day"]:
        return 0.0
    top = petgear.CAP_K * L
    fuel_p = sum(p for k, p in boss_rarity().items() if k in petgear.FUEL)
    kinds = list(petgear.KINDS)
    n = 0.0
    for place, w in a["bosses"]:
        fav = petgear.favored(pet.PLACES[place].get("element"))
        lvl = min(w, top)
        for k in kinds:
            pk = (petgear.FAVOR if k == fav else 0) + (1 - (petgear.FAVOR if fav else 0)) / len(kinds)
            if lvl > a["worn"].get(k, 0):
                n += pk * fuel_p
    return n / len(a["bosses"]) * a["bosses_day"]


REUNIAO_SRC = ("desmanche:reuniao",)
DEFENSE_SCRAP = ("desmanche:chefao", "desmanche:muro", "desmanche:defesa", "desmanche:troca", "desmanche")
DEFENSE_SRC = {"moedas": ("defesa",) + DEFENSE_SCRAP, "po": DEFENSE_SCRAP, "itens": ("chefao", "muro"), "xp": ("defesa",)}
COVIL_SRC = {"moedas": ("covil", "desmanche:covil"), "po": ("covil", "desmanche:covil"), "itens": ("covil",), "xp": ("ver",),
             "fragmentos": ("outro",)}
RESOURCES = ("moedas", "po", "fragmentos", "itens", "xp")


def levels_day(a: dict) -> float:
    """Os níveis da defesa que a conta subiu por dia (7 dias): um chefão (um item com a origem `chefao`) a cada dez."""
    return 10 * a["bosses_day"]


def solo_k(a: dict, sozinho_dia: float) -> float:
    """A parte dos níveis por dia da conta que ele sobe sozinho, no melhor lugar (`per_day` da chance de passar logo acima do
    nível da conta), contra os níveis que a conta subiu por dia com a sala."""
    return min(1.0, sozinho_dia / max(1.0, levels_day(a)))


def farm(a: dict, L: int, kept: float, solo: float) -> dict:
    """O farm de 24 h do caso, por recurso: o que a conta ganhou por dia (7 dias), com a retenção de cada origem no nível
    `L`. Devolve (o G0, o caso na sala de hoje, o caso sozinho) por recurso. Na sala, a defesa sobe como subia (a sala passa
    e toda conta até o nível dela sobe um, `petlive._close_waves`); sozinho, sobe a parte `solo` (`solo_k`). Nos dois, o
    item novo nasce no teto do nível `L` (as moedas e o pó do desmanche caem com ele) e o covil próprio fica na parte dos
    chamados que ele derruba sozinho (`kept`)."""
    L0 = a["L0"]
    dv = value_ratio([w for _, w in a["bosses"]], L, L0)
    cv = value_ratio([petlair.level(g) * petlair.GEAR_PERCENT / 100 for g in a["covil_grades"]], L, L0)
    best = max((b for _, b in a["defs"].values()), default=1)
    rv = value_ratio([best], L, L0)
    xp_k = 2.0 if L < a["catchup"] else 1.0
    out = {}
    for res in RESOURCES:
        if res == "fragmentos":  # os fragmentos de cada chefão do covil, juntos (a origem é `outro`)
            flows = {"outro": sum(sum(by.values()) for key, by in a["flow"].items() if key.startswith("frag:"))}
        else:
            flows = a["flow"].get(res, {})
        g0 = sala = soz = 0.0
        for src, v in flows.items():
            k = 1.0
            if res in ("moedas", "po") and src in DEFENSE_SCRAP:
                k = dv if res == "moedas" else 1.0  # o pó do desmanche vem da raridade (`petgear.scrap_value`): fica
            elif res in ("moedas", "po") and src == "desmanche:covil":
                k = (cv if res == "moedas" else 1.0) * kept
            elif res == "moedas" and src in REUNIAO_SRC:
                k = rv
            elif src in COVIL_SRC.get(res, ()):
                k = kept
            if res == "xp":
                k *= xp_k
            d = solo if src in DEFENSE_SRC.get(res, ()) else 1.0
            g0 += v
            sala += v * k
            soz += v * k * d
        out[res] = (g0, sala, soz)
    out["combustivel"] = (fuel_day(a, L0), fuel_day(a, L), fuel_day(a, L) * solo)
    out["valor_defesa"] = dv
    return out


# --- as partes -----------------------------------------------------------------------------------------------------------

def stages(a: dict) -> list[tuple[str, int | None]]:
    L0 = a["L0"]
    out = [("G0", None), ("G1", 1), ("G2", 50), ("G3a", 120), ("G3b", 220), ("G4a", int(.7 * L0)), ("G4b", int(.85 * L0)), ("G5", L0)]
    return [(k, L) for k, L in out if L is None or L <= L0]


def pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def run_cases(con, now: float, accs: list[dict], a_out: dict, beira: bool = True) -> None:
    print("\n## C1 e C2: o sucessor em cada estágio (o motor " + ("v2" if OPTS["v2"] else "de hoje, a chave desligada") + ")\n")
    print("Farm de 24 h contra o G0, por recurso: na sala de hoje · sozinho (o primeiro dia). O muro é a mediana, nos lugares,"
          " A chance de passar é a média, nos lugares, de uma rodada sozinho logo acima do nível da conta (12 níveis em cada);"
          " os níveis por dia sozinho saem dela no melhor lugar (cada falha segura a conta 30 rodadas).\n")
    for a in accs:
        defs = a["defs"].get(a["main"], (0, 0))
        print(f"### {a['name']}: nível {a['L0']}, {a['rarity']}, {a['element']}, {a['lean']}; Poder {petgear.rating(a['power'])};"
              f" lugar principal {a['main']} (conta no {defs[0]}); {levels_day(a):.0f} níveis da defesa e {a['xp_day']:.0f} de experiência"
              f" por dia; volta rápida até o {a['catchup']}; herança {pct(a['heir'])} (linhagem {a['lin_after']})\n")
        print("| caso | nível | dias | forças | pontos | passa (média) | passa no principal | níveis/dia sozinho | beira (mediana) | Δ beira |"
              " chamados que derruba | teto | moedas | pó | fragmentos | experiência | combustível/dia |")
        print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        res = {}
        base, w0 = None, None
        for key, L in stages(a):
            if L is None:
                row, st = g0_by_kit(a) if OPTS["v2"] else (dict(a["row"]), a["st"])
            else:
                row, st = sucessor(a, L)
            m = medir(con, a, row, st, None, now, beira)
            e = m.get("beira") or {}
            med = statistics.median(e.values()) if e else 0
            if key == "G0":
                base = med
            kept = covil_kept(a, e) if e else 1.0
            sk = solo_k(a, m["sozinho_dia"])
            fm = farm(a, m["L"], kept, sk)
            days = 0.0 if L is None else days_to(L, a["catchup"], a["xp_day"])
            res[key] = m | {"dias": days, "covil": kept, "solo": sk, "farm": fm, "beira_med": med}
            r = lambda k: (f"{pct(fm[k][1] / fm[k][0])} · {pct(fm[k][2] / fm[k][0])}" if fm[k][0] else "—")  # noqa: E731
            print(f"| {key} | {m['L']} | {days:.1f} | {m['forcas']} | {m['pontos']} | {pct(m['passa'])} | {pct(m['principal'])} |"
                  f" {m['sozinho_dia']:.0f} | {med:.0f} | {med - base:+.0f} | {pct(kept)} | {petgear.CAP_K * m['L']} | {r('moedas')} | {r('po')} |"
                  f" {r('fragmentos')} | {r('xp')} | {fm['combustivel'][1]:.1f} (G0 {fm['combustivel'][0]:.1f}) |")
        a_out[a["name"]] = {"L0": a["L0"], "main": a["main"], "xp_day": a["xp_day"], "catchup": a["catchup"], "heir": a["heir"],
                            "levels_day": levels_day(a), "casos": res}
        print()


def run_contas(accs: list[dict]) -> None:
    print("\n## As contas (o G0 de cada uma)\n")
    print("| conta | nível | raridade | elemento | galho | Poder | itens (menor–maior) | lugar principal | nível ali | níveis/dia | covil (melhor, mediana) | chamados/dia | exp/dia | volta | herança |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for a in accs:
        worn = list(a["worn"].values()) or [0]
        calls = sum(len(v) for v in a["calls"].values()) / WEEK
        best = statistics.median(a["lairs"].values()) if a["lairs"] else 0
        print(f"| {a['name']} | {a['L0']} | {a['rarity']} | {a['element']} | {a['lean']} | {petgear.rating(a['power'])} | {min(worn)}–{max(worn)} |"
              f" {a['main']} | {a['defs'].get(a['main'], (0, 0))[0]} | {10 * a['bosses_day']:.0f} | {best:.0f} | {calls:.1f} |"
              f" {a['xp_day']:.0f} | {a['catchup']} | {pct(a['heir'])} |")


def run_tempo(accs: list[dict], out: dict) -> None:
    """Os dias até cada estágio, pela experiência da conta e por perfis de experiência por dia (C2, C3)."""
    print("\n## O tempo de recuperação (dias, com a volta rápida)\n")
    print("| conta | exp/dia | volta até | G2 (50) | G3a (120) | G3b (220) | G4a (70%) | G4b (85%) | G5 (100%) | 1º combustível (12 × nível > menor vestido) | todos os tipos | sem volta rápida, G5 |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    rows = {}
    for a in accs:
        c, r = a["catchup"], a["xp_day"]
        worn = sorted(a["worn"].values()) or [0]
        Ls = {"G2": 50, "G3a": 120, "G3b": 220, "G4a": int(.7 * a["L0"]), "G4b": int(.85 * a["L0"]), "G5": a["L0"]}
        first, all_ = math.ceil((worn[0] + 1) / petgear.CAP_K), math.ceil((worn[-1] + 1) / petgear.CAP_K)
        d = {k: days_to(L, c, r) for k, L in Ls.items()}
        d["fuel1"], d["fuel6"], d["nocatch"] = days_to(first, c, r), days_to(all_, c, r), X(a["L0"]) / max(1.0, r)
        rows[a["name"]] = d | {"first": first, "all": all_}
        cell = lambda k, L: f"{d[k]:.1f}" if L <= a["L0"] else "—"  # noqa: E731
        print(f"| {a['name']} | {r:.0f} | {c} | " + " | ".join(cell(k, L) for k, L in Ls.items())
              + f" | {d['fuel1']:.1f} (nível {first}) | {d['fuel6']:.1f} (nível {all_}) | {d['nocatch']:.1f} |")
    print("\nPerfis (a experiência por dia fixa; a volta rápida até 70% de um antecessor de nível 400, itens no nível 4.000):\n")
    print("| exp/dia | G2 (50) | G3a (120) | G3b (220) | G4a (280) | G5 (400) | 1º combustível (nível 334) | vida de 45 d | vida de 80 d |")
    print("|---|---|---|---|---|---|---|---|---|")
    prof = {}
    for r in (125, 400, 1000, 2500, 4000):
        c = 280
        d = {L: days_to(L, c, r) for L in (50, 120, 220, 280, 400, 334)}
        prof[r] = d
        print(f"| {r} | " + " | ".join(f"{d[L]:.1f}" for L in (50, 120, 220, 280, 400, 334))
              + f" | {pct(min(1, d[334] / 45))} da vida sem combustível | {pct(min(1, d[334] / 80))} |")
    out["tempo"] = {"contas": rows, "perfis": prof}


def run_combustivel(con, accs: list[dict], out: dict) -> None:
    """As cinco perguntas da §3.3 (C6, EB1)."""
    print("\n## O teto do item novo e o combustível (C6, EB1)\n")
    print("| conta | vestidos (nível) | teto do G0 | combustível no baú | chefões/dia | combustível/dia (G0) | nível do 1º combustível | dias até ele | % da vida (45–80 d) |")
    print("|---|---|---|---|---|---|---|---|---|")
    res = {}
    for a in accs:
        worn = a["worn"]
        stock = 0
        for i in con.execute("SELECT kind, level, rarity FROM pet_gear WHERE user_id = ? AND pet_id IS NULL", (a["uid"],)):
            if i["rarity"] in petgear.FUEL and i["level"] > worn.get(i["kind"], 10 ** 9):
                stock += 1
        first = math.ceil((min(worn.values() or [0]) + 1) / petgear.CAP_K)
        d1 = days_to(first, a["catchup"], a["xp_day"])
        res[a["name"]] = {"stock": stock, "first": first, "days": d1, "fuel0": fuel_day(a, a["L0"])}
        print(f"| {a['name']} | {min(worn.values() or [0])}–{max(worn.values() or [0])} | {petgear.CAP_K * a['L0']} | {stock} |"
              f" {a['bosses_day']:.0f} | {fuel_day(a, a['L0']):.1f} | {first} | {d1:.1f} | {pct(min(1, d1 / 45))}–{pct(min(1, d1 / 80))} |")
    out["combustivel"] = res


def life(L_from_xp: float, days: float, rate: float, catchup: int) -> int:
    """O nível no fim de uma vida de `days` dias a `rate` de experiência por dia (a volta rápida dobra abaixo de `catchup`)."""
    xp = L_from_xp
    for _ in range(int(days)):
        xp += rate * (2.0 if pet.level_of(xp) < catchup else 1.0)
    return pet.level_of(xp)


LIVES = ((62, 62, 62), (45, 45, 45), (62, 10, 62), (80, 30, 80))  # a vida vai de 45 a 80 dias (`pet.SPAN_DAYS`); o 10 é a vida curta


def run_geracoes(accs: list[dict], out: dict) -> None:
    """Três transições (C3, G8), a partir dos veteranos de verdade (o nível, os itens e a linhagem de cada um): o nível no fim
    de cada vida, a volta rápida que a próxima herda (70% do último que se foi, `petlegacy.catchup_of`), a herança das forças
    e o patrimônio. O patrimônio é o nível médio dos itens vestidos; ele cresce quando o teto do bichinho, vezes a folga `κ`
    da conta (o vestido sobre o teto, medido no G0), passa dele (a conta eleva com o que cai). A experiência por dia é a da
    conta e a dos perfis, constante na vida inteira (o que fica de fora: a experiência muda com o nível e com a sala)."""
    print("\n## Várias gerações (C3, G8): o nível no fim de cada vida e o patrimônio\n")
    print("| partida | exp/dia | vidas (dias) | geração | nível no fim | volta rápida até | herança | dias até o 1º combustível |"
          " dias sem expandir o patrimônio | % da vida | patrimônio no fim | cresceu? |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    res = {}
    vets = [a for a in accs if a["L0"] >= 300]
    for a in vets:
        worn = list(a["worn"].values())
        kappa = min(1.0, statistics.fmean(worn) / (petgear.CAP_K * a["L0"]))
        for r in sorted({round(a["xp_day"]), 400, 1000, 2500}):
            for lives in LIVES:
                P, low, gone, lin = statistics.fmean(worn), min(worn), a["L0"], a["lin_after"]
                full = a["full"]
                rows = []
                for g, D in enumerate(lives, 1):
                    c = int((petlegacy.CATCHUP_FULL if full else petlegacy.CATCHUP) * gone)
                    L = life(0.0, D, r, c)
                    first = math.ceil((low + 1) / petgear.CAP_K)  # o teto passa a peça mais baixa: o primeiro combustível útil
                    grow = math.ceil((P + 1) / (petgear.CAP_K * kappa))  # o teto, na folga da conta, passa a média: o patrimônio cresce
                    d1, dry = min(D, days_to(first, c, r)), min(D, days_to(grow, c, r))
                    P_end = max(P, kappa * petgear.CAP_K * L)
                    low = max(low, min(P_end, kappa * petgear.CAP_K * L))
                    heir = petlegacy.heir_share(lin)
                    rows.append({"g": g, "D": D, "L": L, "c": c, "heir": heir, "d1": d1, "dry": dry, "P": P_end, "grew": P_end > P})
                    print(f"| {a['name']} (κ {kappa:.2f}) | {r} | {'/'.join(map(str, lives))} | {g} | {L} | {c} | {pct(heir)} | {d1:.0f} | {dry:.0f} |"
                          f" {pct(dry / D)} | {P_end:.0f} | {'sim' if P_end > P else 'não'} |")
                    P, gone = P_end, L
                    lin = min(petlegacy.LINEAGE_MAX, lin + sum(L >= n for n in petlegacy.LINEAGE_LEVELS))
                    full = False  # os marcos da vida: a régua não sabe se a próxima cumpre todos (fica o 70%)
                res[f"{a['name']}:{r}:{'/'.join(map(str, lives))}"] = rows
    out["geracoes"] = res


def run_frequencia(accs: list[dict], out: dict) -> None:
    """As frequências de jogo (C3): 2, 6, 24 e 96 interações por dia. A defesa anda sozinha (a varredura do servidor credita a
    sala de todos, `pet.sweep`); o covil próprio pede um chamado por chefão, e um chefão por lugar de cada vez fica no campo:
    numa interação cabem até 12 chamados (um por chefão). O resto (a expedição, os cuidados, a Reunião, a ajuda) fica como
    está. A experiência por dia de cada frequência dá os dias até cada estágio do sucessor (com a volta rápida)."""
    print("\n## As frequências de jogo (C3): o que cabe em 2, 6, 24 e 96 interações por dia\n")
    print("| conta | chamados/dia de verdade | interações/dia | chamados | moedas | pó | fragmentos | experiência/dia | dias até o 50 | até o 120 | até 70% | até 100% |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    res = {}
    for a in accs:
        calls = sum(len(v) for v in a["calls"].values()) / WEEK
        for f in (2, 6, 24, 96):
            k = min(1.0, 12 * f / calls) if calls else 1.0
            row = {}
            for resn in RESOURCES:
                if resn == "fragmentos":
                    flows = {"outro": sum(sum(by.values()) for key, by in a["flow"].items() if key.startswith("frag:"))}
                else:
                    flows = a["flow"].get(resn, {})
                tot = sum(flows.values())
                kept = sum(v * (k if src in COVIL_SRC.get(resn, ()) else 1.0) for src, v in flows.items())
                row[resn] = kept / tot if tot else 1.0
            xp = a["xp_day"] * row["xp"]
            L0, c = a["L0"], a["catchup"]
            days = {L: days_to(L, c, xp) if L <= L0 else None for L in (50, 120, int(.7 * L0), L0)}
            res[f"{a['name']}:{f}"] = row | {"calls": min(calls, 12 * f), "xp_day": xp, "days": days}
            cell = lambda L: f"{days[L]:.1f}" if days[L] is not None else "—"  # noqa: E731
            print(f"| {a['name']} | {calls:.1f} | {f} | {min(calls, 12 * f):.1f} | {pct(row['moedas'])} | {pct(row['po'])} | {pct(row['fragmentos'])} |"
                  f" {xp:.0f} | " + " | ".join(cell(L) for L in (50, 120, int(.7 * L0), L0)) + " |")
    out["frequencia"] = res


def arena_duel(f_specs: list[tuple], n: int, now: float) -> float:
    """A vitória do primeiro contra o segundo em `n` desafios (metade com os papéis trocados), com a luta do jogo."""
    wins = 0
    for k in range(n):
        order = f_specs if k % 2 == 0 else f_specs[::-1]
        fighters = [petarena.fighter(row, st, items, now + k * 3 * 3600) for row, st, items in order]
        side = petarena.pacts(fighters, k, (0, 1))
        winners, _ = petarena.brawl(fighters, side, now + k * 3 * 3600, k, petarena.TIME, last=True, hunt=True)
        first = 0 if k % 2 == 0 else 1
        wins += first in winners[:1]
    return wins / n


def run_talentos(con, now: float, accs: list[dict], out: dict, n: int) -> None:
    """O talento do começo com os itens herdados (C9): o que os 10 primeiros pontos dão na defesa, no covil e na arena, e o
    salto de poder ao nascer (o sucessor contra o G0 e contra o primeiro bichinho de uma conta nova no mesmo nível)."""
    print("\n## O talento do começo e o salto ao nascer (C9)\n")
    print("| conta | caso | passa, média (sem talentos) | níveis/dia sozinho (sem) | beira, mediana (sem) | arena: contra o G0 | arena: com talentos contra sem |"
          " arena: contra o novato do mesmo nível |")
    print("|---|---|---|---|---|---|---|---|")
    res = {}
    for a in accs:
        g0 = (dict(a["row"]), a["st"], a["items"])
        for L in (1, 50, 120, 220):
            if L > a["L0"]:
                continue
            row, st = sucessor(a, L)
            row_n, st_n = sucessor(a, L, talents=False)
            m = medir(con, a, row, st, None, now)
            mn = medir(con, a, row_n, st_n, None, now)
            nov = novice(a, L)
            vs0 = arena_duel([(row, st, a["items"]), g0], n, now)
            vst = arena_duel([(row, st, a["items"]), (row_n, st_n, a["items"])], n, now) if L > 1 else float("nan")
            vsn = arena_duel([(row, st, a["items"]), nov], n, now)
            bm, bn = statistics.median(m["beira"].values()), statistics.median(mn["beira"].values())
            res[f"{a['name']}:{L}"] = {"passa": (m["passa"], mn["passa"]), "dia": (m["sozinho_dia"], mn["sozinho_dia"]), "beira": (bm, bn),
                                       "vs_g0": vs0, "vs_sem": vst, "vs_novato": vsn}
            print(f"| {a['name']} | G{'1' if L == 1 else '2' if L == 50 else '3'} ({L}) | {pct(m['passa'])} ({pct(mn['passa'])}) | {m['sozinho_dia']:.0f} ({mn['sozinho_dia']:.0f}) |"
                  f" {bm:.0f} ({bn:.0f}) | {pct(vs0)} | {'—' if L == 1 else pct(vst)} | {pct(vsn)} |")
    out["talentos"] = res


def novice(a: dict, L: int, kappa: float = .8, rarity: str = "epico") -> tuple:
    """O primeiro bichinho de uma conta nova no nível `L`: o ovo, os níveis, o treino na mesma proporção do G0, os talentos
    do kit e seis itens de `rarity` a `kappa` do teto dele (o que uma conta sem legado alcança elevando o que cai)."""
    row, st = sucessor(a, L, heir=False, catchup=0)
    st["lineage"] = 0
    lvl = max(1, int(kappa * petgear.CAP_K * L))
    row["id"] = -10 ** 6 - a["row"]["id"]
    items = [{"id": 10 ** 7 + k, "kind": kind, "shape": 0, "rarity": rarity, "level": lvl, "element": a["element"] if a["element"] in petgear.GEMS else None,
              "seed": 1000 + k, "pet_id": row["id"], "refine": 0, "quality": None, "effect": None, "source": "defesa:" + a["main"]}
             for k, kind in enumerate(petgear.KINDS)]
    return row, st, items


def run_novato(con, now: float, accs: list[dict], out: dict) -> None:
    """O primeiro bichinho de uma conta sem legado (C5): no nível 1, o presente (um comum de nível 1); depois, seis épicos a
    80% do teto. A subida sozinho a partir do nível 1 do lugar principal, a beira do covil e a vantagem do sucessor de uma
    conta veterana no mesmo nível."""
    print("\n## O primeiro bichinho de uma conta sem legado (C5)\n")
    print("| referência | nível | itens | muro sozinho (régua do muro) | beira (mediana) | o sucessor da conta veterana no mesmo nível: muro, beira |")
    print("|---|---|---|---|---|---|")
    res = {}
    a = accs[0]
    for L in (1, 50, 120, 220):
        if L == 1:
            row, st = sucessor(a, 1, heir=False, catchup=0)
            st["lineage"] = 0
            items = [{"id": 10 ** 7, "kind": "elmo", "shape": 0, "rarity": "comum", "level": 1, "element": None, "seed": 7, "pet_id": row["id"],
                      "refine": 0, "quality": None, "effect": None, "source": "presente"}]
        else:
            row, st, items = novice(a, L)
        w = wall(a["main"], petdefense.fighter(row, st, items, now, True, a["main"]))
        e = edges(con, row, st, items, now)
        rs, ss = sucessor(a, L)
        ws = wall(a["main"], petdefense.fighter(rs, ss, a["items"], now, True, a["main"]))
        es = edges(con, rs, ss, a["items"], now)
        res[L] = {"muro": w, "beira": statistics.median(e.values()), "muro_suc": ws, "beira_suc": statistics.median(es.values())}
        gear = "1 comum de nível 1" if L == 1 else f"6 épicos no {items[0]['level']}"
        print(f"| {a['name']} (galho {a['lean']}) | {L} | {gear} | {w} | {statistics.median(e.values()):.0f} | {ws}, {statistics.median(es.values()):.0f} |")
    out["novato"] = res


def run_muros(now: float, accs: list[dict], out: dict) -> None:
    """O muro (a régua do muro: a busca por metades, `bichinho_muro.wall`) em cada lugar da defesa, do G0 e do sucessor no 1,
    no 50 e no 220: quanto do muro fica e em quantos lugares ele ainda passa do nível da conta sozinho."""
    print("\n## O muro em cada lugar (a régua do muro), o G0 e o sucessor\n")
    print("| conta | lugares | muro do G0 (mediana) | G1: muro / G0 (mediana, menor) | G2 | G3b | lugares em que o muro passa do nível da conta: G0 · G1 · G2 |")
    print("|---|---|---|---|---|---|---|")
    res = {}
    for a in accs:
        places = [p for p in petdefense.OF if p in a["defs"]]
        cases = {"G0": (dict(a["row"]), a["st"])} | {k: sucessor(a, L) for k, L in (("G1", 1), ("G2", 50), ("G3b", 220)) if L <= a["L0"]}
        walls = {k: {p: wall(p, petdefense.fighter(r, s, a["items"], now, True, p)) for p in places} for k, (r, s) in cases.items()}
        ratio = {k: [walls[k][p] / max(1, walls["G0"][p]) for p in places] for k in walls if k != "G0"}
        above = {k: sum(walls[k][p] > a["defs"][p][0] for p in places) for k in walls}
        res[a["name"]] = {"walls": walls, "above": above, "levels": {p: a["defs"][p][0] for p in places}}
        cell = lambda k: (f"{statistics.median(ratio[k]):.3f} ({min(ratio[k]):.3f})" if k in ratio else "—")  # noqa: E731
        print(f"| {a['name']} | {len(places)} | {statistics.median(walls['G0'].values()):.0f} | {cell('G1')} | {cell('G2')} | {cell('G3b')} |"
              f" {above['G0']} · {above.get('G1', '—')} · {above.get('G2', '—')} |")
    out["muros"] = res


def run_identidade(con, now: float, accs: list[dict], out: dict) -> None:
    """A troca de identidade (C4, G6) e a troca pela reserva (G7), com os itens do G0."""
    print("\n## A troca de identidade (C4, G6) e pela reserva (G7)\n")
    print("| conta | caso | nível | passa (média) | níveis/dia sozinho | beira (mediana) | Δ beira contra o mesmo nível | chamados que derruba |")
    print("|---|---|---|---|---|---|---|---|")
    res = {}
    for a in accs:
        other_el = next(e for e in pet.WHEEL if e != a["element"] and pet.edge(e, a["element"]) == 0)
        other_b = {"arcano": "golpe", "golpe": "tanque", "tanque": "arcano"}.get(a["lean"], "golpe")
        for L in (50, 220):
            if L > a["L0"]:
                continue
            same = medir(con, a, *sucessor(a, L), None, now)
            base = statistics.median(same["beira"].values())
            cases = [("mesmo galho e elemento", sucessor(a, L)),
                     (f"outro elemento ({other_el})", sucessor(a, L, element=other_el)),
                     (f"outro galho ({other_b})", sucessor(a, L, build=other_b)),
                     ("outro galho e elemento", sucessor(a, L, element=other_el, build=other_b)),
                     ("comum", sucessor(a, L, rarity="comum")),
                     ("sem herança das forças (da reserva)", sucessor(a, L, heir=False))]
            for label, (row, st) in cases:
                m = same if label.startswith("mesmo") else medir(con, a, row, st, None, now)
                med = statistics.median(m["beira"].values())
                kept = covil_kept(a, m["beira"])
                res[f"{a['name']}:{L}:{label}"] = {"passa": m["passa"], "dia": m["sozinho_dia"], "beira": med, "kept": kept}
                print(f"| {a['name']} | {label} | {L} | {pct(m['passa'])} | {m['sozinho_dia']:.0f} | {med:.0f} | {med - base:+.0f} | {pct(kept)} |")
        # G7: um morador da reserva de verdade, promovido, com os itens do G0
        for r in con.execute("SELECT * FROM pets WHERE user_id = ? AND retired_at IS NULL AND stash IS NOT NULL ORDER BY id", (a["uid"],)).fetchall():
            st = awake(pet._stored(r, now))
            if pet.level_of(st.get("xp", 0)) < 20:
                continue
            m = medir(con, a, dict(r), st, a["items"], now)
            med = statistics.median(m["beira"].values())
            res[f"{a['name']}:reserva:{r['id']}"] = {"L": m["L"], "passa": m["passa"], "dia": m["sozinho_dia"], "beira": med, "catchup": st.get("catchup"),
                                                     "lineage": st.get("lineage"), "kept": covil_kept(a, m["beira"])}
            print(f"| {a['name']} | da reserva: #{r['id']} ({st.get('rarity')}, {r['element']}, volta até {st.get('catchup') or 0}) |"
                  f" {m['L']} | {pct(m['passa'])} | {m['sozinho_dia']:.0f} | {med:.0f} | — | {pct(covil_kept(a, m['beira']))} |")
    out["identidade"] = res


def wall_seed(place: str, f: dict, seed: str) -> int:
    """O muro com a sorte da rodada fixa em `seed` (a régua do muro usa a assinatura do time)."""
    passes = lambda lv: petdefense.simulate(place, lv, [f], seed=f"{seed}:{lv}")["passed"]  # noqa: E731
    lo, hi = 0, 1
    while hi <= 20_000 and passes(hi):
        lo, hi = hi, hi * 2
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if passes(mid) else (lo, mid)
    return hi


def run_ruido(now: float, accs: list[dict], out: dict, n: int = 8) -> None:
    """A incerteza do muro: o mesmo caso com `n` sortes da rodada diferentes, no lugar principal (o G0 e o G1)."""
    print(f"\n## A incerteza do muro ({n} sementes por caso, lugar principal)\n")
    print("| conta | caso | mediana | menor | maior | G1 / G0 (mediana das razões) |")
    print("|---|---|---|---|---|---|")
    res = {}
    for a in accs:
        cases = {"G0": (dict(a["row"]), a["st"]), "G1": sucessor(a, 1)}
        ws = {k: [wall_seed(a["main"], petdefense.fighter(r, st, a["items"], now, True, a["main"]), f"ruido{i}") for i in range(n)]
              for k, (r, st) in cases.items()}
        ratio = statistics.median(g1 / max(1, g0) for g0, g1 in zip(ws["G0"], ws["G1"]))
        res[a["name"]] = ws | {"ratio": ratio}
        for k, v in ws.items():
            print(f"| {a['name']} | {k} | {statistics.median(v):.0f} | {min(v)} | {max(v)} | {ratio:.2f} |")
    out["ruido"] = res


def run_resumo(path: Path) -> None:
    """O resumo dos casos (C2, C8): de cada estágio, a mediana, o menor e o maior entre as contas, do que o sucessor retém do
    G0 (as moedas, o pó, os fragmentos, a chance de passar e a beira do covil). Lê a saída de `casos` (`--saida`)."""
    d = json.loads(path.read_text())["contas"]
    print(f"\n## O resumo dos casos ({len(d)} contas; mediana, menor e maior)\n")
    print("| caso | contas | dias até ele (mediana) | moedas / G0 | pó / G0 | fragmentos / G0 | passa / G0 | beira, Δ níveis | chamados que derruba / G0 |")
    print("|---|---|---|---|---|---|---|---|---|")
    keys = ("G1", "G2", "G3a", "G3b", "G4a", "G4b", "G5")
    for k in keys:
        rows = [(c["casos"]["G0"], c["casos"][k]) for c in d.values() if k in c["casos"]]
        if not rows:
            continue

        def rng(xs: list[float], fmt=pct) -> str:
            return f"{fmt(statistics.median(xs))} ({fmt(min(xs))}–{fmt(max(xs))})"

        def ret(res: str) -> list[float]:
            return [c["farm"][res][1] / g["farm"][res][1] for g, c in rows if g["farm"][res][1]]  # contra o G0 na mesma régua

        passa = [c["passa"] / g["passa"] for g, c in rows if g["passa"]]
        beira = [c["beira_med"] - g["beira_med"] for g, c in rows]
        cov = [c["covil"] / g["covil"] for g, c in rows if g["covil"]]
        print(f"| {k} | {len(rows)} | {statistics.median(c['dias'] for _, c in rows):.1f} | {rng(ret('moedas'))} | {rng(ret('po'))} |"
              f" {rng(ret('fragmentos'))} | {rng(passa)} | {rng(beira, lambda x: f'{x:+.0f}')} | {rng(cov) if cov else '—'} |")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("partes", nargs="*", default=["contas", "casos"],
                   help="contas, casos, muros, tempo, combustivel, geracoes, frequencia, talentos, novato, identidade, ruido, resumo (com --de)")
    p.add_argument("--banco", type=Path, default=DB)
    p.add_argument("--nivel", type=int, default=80, help="o nível mínimo do G0")
    p.add_argument("--pet", type=int, nargs="*", default=[], help="só estes bichinhos (o ativo de cada conta)")
    p.add_argument("--lutas", type=int, default=40, help="os desafios de cada par na arena")
    p.add_argument("--v2", action="store_true", help="a v2 ligada (petskills.enable) e todo caso pelo kit dela")
    p.add_argument("--sem-beira", action="store_true", help="sem a beira do covil (mais rápido)")
    p.add_argument("--saida", type=Path)
    p.add_argument("--de", type=Path, help="a saída de uma rodada de `casos`, para o `resumo`")
    a = p.parse_args()
    if a.v2:
        OPTS["v2"] = True
        petskills.enable()
    con = open_db(a.banco)
    now = time.time()
    t0 = time.time()
    accs = accounts(con, now, a.nivel, a.pet)
    out: dict = {"when": now, "v2": a.v2, "contas": {}}
    if "contas" in a.partes:
        run_contas(accs)
    if "casos" in a.partes:
        run_cases(con, now, accs, out["contas"], not a.sem_beira)
    if "tempo" in a.partes:
        run_tempo(accs, out)
    if "combustivel" in a.partes:
        run_combustivel(con, accs, out)
    if "geracoes" in a.partes:
        run_geracoes(accs, out)
    if "frequencia" in a.partes:
        run_frequencia(accs, out)
    if "talentos" in a.partes:
        run_talentos(con, now, accs, out, a.lutas)
    if "novato" in a.partes:
        run_novato(con, now, accs, out)
    if "identidade" in a.partes:
        run_identidade(con, now, accs, out)
    if "muros" in a.partes:
        run_muros(now, accs, out)
    if "ruido" in a.partes:
        run_ruido(now, accs, out)
    if "resumo" in a.partes:
        run_resumo(a.de)
    print(f"\n({time.time() - t0:.0f} s; banco {a.banco.name}, {len(accs)} contas, {'v2 ligada' if a.v2 else 'chave desligada'})")
    if a.saida:
        a.saida.write_text(json.dumps(out, default=str, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
