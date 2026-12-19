"""O que fica do bichinho que se vai (17/11/2026, o dono: "quando eu perder um pet, o que acumulei no anterior vai me ajudar
a chegar rápido num resultado próximo?", e "algo que gaste recurso, com os bichinhos aposentados e as suas raridades",
como os Stones of Jordan do Diablo 2). A análise está em `docs/bichinho-longo-prazo.md`.

- **O cristal de memória** (`pet_mats`, chave `cristal`): o bichinho que vai para o salão (de velhice, de doença ou
  aposentado) deixa cristais pela raridade e pelo quanto viveu (`crystals_of`). Quem sai da reserva deixa do raro para
  cima e o que o nível somou (`leaves`). A fonte é lenta e não se farma: o bichinho vive semanas. O cristal é gasto em trocar o
  efeito único de um item e vai de presente para os amigos (um por dia, como a comida).
- **A linhagem**: quem chega a adulto deixa 1 ponto; veterano, 2; e o nível 100, mais 1 (`lineage_of`). Os pontos são
  da conta e dão 1% nas forças de cada bichinho que nasce depois (até `LINEAGE_MAX`), e a herança das forças do último
  sobe de 10% para até 25% (`heir_share`).
- **A volta rápida**: o bichinho novo ganha o dobro de experiência até chegar a 70% do maior nível que a conta já teve
  (`catchup_of`, aplicado em `pet._grow`).
- **A fusão** (como a síntese do Dragon Quest Monsters): dois bichinhos do salão (ou da reserva) viram um ovo. O filho
  herda o talento mais forte de cada um, o elemento do mais velho e o "+" (o maior dos dois, mais um); cada "+" dá 3%
  nas forças e mais chance de a raridade subir. Os dois somem (viram o filho), e a fusão gasta fragmentos de chefões.
"""

from __future__ import annotations

import json
import random
import sqlite3
import zlib

from . import pet, petart, petgear, petgoals, petpower, petranch, pettalents

CRYSTAL = {"comum": 1, "incomum": 2, "raro": 4, "epico": 8, "lendario": 16}  # pela raridade, vezes 1 + nível / 50
RELEASE = {"raro": 1, "epico": 2, "lendario": 4}  # quem sai da reserva no nível 1: só do raro para cima
# e, acima do nível 1, os cristais que o nível soma (23/11/2026, a sugestão #10 da caixa: o morador que trabalhou deixa
# mais; o ovo novo deixa o mesmo de antes, então o gacha não vira fonte de cristal)
LINEAGE_MAX = 30  # os pontos que contam (1% cada nas forças)
LINEAGE_K = .01
HEIR, HEIR_K, HEIR_MAX = .10, .01, .25  # a herança das forças do último: 10% mais 1% por ponto de linhagem, até 25%
# os níveis que dão linhagem: os do adulto e do veterano de antes das fases longas (07/12/2026) e o 100. A linhagem
# soma força na defesa e na arena, e esticar as fases não podia tirar força de ninguém
LINEAGE_LEVELS = (15, 35, 100)
CATCHUP = .7  # o dobro de experiência até 70% do nível do último que se foi
CATCHUP_FULL = .85  # e até 85%, se ele cumpriu todos os marcos da vida (19/11/2026, a despedida como estratégia)
# o que passa ao sucessor da ficha v2 (a proposta, seção 7.5: nunca a personalidade inteira): a Saudade de quem veio antes
# (uma Paixão, `petmoments`), o nível que ele vai querer passar (o momento Passou de quem veio antes) e, se o antecessor
# escolheu ser Mestre no fim da vida, parte do que ele aprendeu na luta
SAUDADE = 8  # a Paixão de saudade do antecessor, de 0 a 20
MESTRE_SHARE = .3  # o quanto do aprendido de luta do Mestre passa ao próximo
MEMORY = 3  # quantos talentos do último que se foi o próximo pode escolher para nascer sabendo (a lembrança)
PLUS_K = .03  # cada "+" da fusão: 3% nas forças
FUSE_K = 7  # fragmentos de chefões por estrela dos dois
# a chance de a raridade subir na fusão, pela raridade de agora, mais FUSE_UP_PLUS por "+", até o dobro (30/11/2026, o dono:
# antes era 10% mais 5% por "+", e perto do +18 subia sempre; o lendário saía em ~10 fusões, em linha reta). Agora, com o
# "+" que volta, o lendário sai em ~21 fusões, e o degrau mais duro é o último (do épico, ~8): scripts/bichinho_fusao.py
FUSE_UP = {"comum": .30, "incomum": .20, "raro": .12, "epico": .06, "lendario": 0.0}
FUSE_UP_PLUS = .01
FUSE_BACK, FUSE_BACK_MAX = .05, .5  # a chance de o "+" voltar um em vez de subir: tanto por "+" do maior pai, até o teto
FUSE_BASE = 11  # mínimo sorteado para cada força; o ovo novo começa em 6
FUSE_STATS = .15  # o filho começa com 15% das forças de cada um
EFFECT_COST = 3  # os cristais para trocar o efeito único de um item
ORDER = tuple(CRYSTAL)


def crystals_of(state: dict) -> int:
    """Os cristais que o bichinho deixa ao ir para o salão."""
    return round(CRYSTAL.get(state.get("rarity", "comum"), 1) * (1 + pet.level_of(state.get("xp", 0)) / 50))


def lineage_of(state: dict) -> int:
    """Os pontos de linhagem que o bichinho deixa: um a cada nível de `LINEAGE_LEVELS` a que chegou."""
    level = pet.level_of(state.get("xp", 0))
    return sum(level >= n for n in LINEAGE_LEVELS)


def leaves(state: dict, released: bool = False) -> dict:
    """O que ele deixaria se fosse para o salão agora, sem gravar nada (a prévia da despedida usa a mesma conta).
    `released`: quem sai da reserva ou do rancho, que não deixa linhagem (a linhagem, a herança e a volta rápida são do
    ativo). Os marcos da vida valem para todos: o morador que subiu de nível no rancho também os alcança (o dono,
    23/11/2026: "mandar embora sem nunca estar ativo também deveria contar"). `marks` são os cristais dos marcos."""
    rarity = state.get("rarity", "comum")
    goals = petgoals.life_count(state)
    marks = petgoals.LIFE_CRYSTALS * goals
    if released:
        return {"crystals": RELEASE.get(rarity, 0) + max(0, crystals_of(state) - CRYSTAL.get(rarity, 1)) + marks, "lineage": 0,
                "goals": goals, "marks": marks}
    return {"crystals": crystals_of(state) + marks, "lineage": lineage_of(state), "goals": goals, "marks": marks}


def farewell(con: sqlite3.Connection, row: sqlite3.Row, state: dict, released: bool = False) -> str:
    """O que o bichinho deixa ao ir para o salão: os cristais (para a conta) e os pontos de linhagem (guardados nele).
    Uma vez só. Devolve a frase para o diário ("" se não deixou nada)."""
    if state.get("legacy"):
        return ""
    from . import petmoments
    petmoments.lapse(state, pet._ts(None) if state.get("dead") is None else state["dead"]["at"], "salão")  # ninguém escolhe por ele
    # os marcos da vida que saíram até o último dia contam, também para quem sai da reserva (o dono, 23/11/2026)
    petgoals.check(con, row, state, pet._ts(None) if state.get("dead") is None else state["dead"]["at"])
    left = leaves(state, released)
    n, points = left["crystals"], left["lineage"]
    state["legacy"] = {"crystals": n, "lineage": points, "goals": left["goals"], "released": released}
    if n:
        petgear.give(con, row["user_id"], "cristal", n, "despedida")
    parts = ([f"{n} {'cristais' if n != 1 else 'cristal'} de memória"] if n else []) + ([f"{points} ponto{'s' if points != 1 else ''} de linhagem"] if points else [])
    return f" Deixou {pet._names(parts)}." if parts else ""


def lineage(con: sqlite3.Connection, user_id: int) -> int:
    """Os pontos de linhagem da conta (os do salão, até `LINEAGE_MAX`)."""
    total = con.execute("SELECT COALESCE(SUM(json_extract(state, '$.legacy.lineage')), 0) FROM pets WHERE user_id = ? AND retired_at IS NOT NULL",
                        (user_id,)).fetchone()[0]
    return min(LINEAGE_MAX, int(total))


def record(con: sqlite3.Connection, user_id: int) -> int:
    """O maior nível que um bichinho da conta já teve (o salão e os vivos)."""
    best = 0
    for (xp,) in con.execute("SELECT json_extract(state, '$.xp') FROM pets WHERE user_id = ?", (user_id,)):
        best = max(best, pet.level_of(xp or 0))
    return best


def last_gone(con: sqlite3.Connection, user_id: int) -> tuple[sqlite3.Row, dict] | None:
    """O último bichinho que foi para o salão (de velhice, de doença ou aposentado; o solto da reserva não conta)."""
    for r in con.execute("SELECT * FROM pets WHERE user_id = ? AND retired_at IS NOT NULL ORDER BY retired_at DESC, id DESC", (user_id,)):
        st = json.loads(r["state"])
        if not (st.get("legacy") or {}).get("released"):
            return r, st
    return None


def catchup_of(con: sqlite3.Connection, user_id: int) -> int:
    """Até que nível o bichinho que nasce agora ganha o dobro de experiência: 70% do nível do último que se foi, ou 85%
    se ele cumpriu todos os marcos da vida (até 19/11/2026, 70% do maior nível da conta)."""
    gone = last_gone(con, user_id)
    if gone is None:
        return 0
    st = gone[1]
    full = (st.get("legacy") or {}).get("goals", 0) >= len(petgoals.LIFE)
    return int((CATCHUP_FULL if full else CATCHUP) * pet.level_of(st.get("xp", 0)))


def memory_of(con: sqlite3.Connection, user_id: int) -> dict | None:
    """A lembrança: até `MEMORY` talentos diferentes do último que se foi, para o próximo escolher um e nascer sabendo."""
    gone = last_gone(con, user_id)
    if gone is None:
        return None
    seen: list[str] = []
    for k in reversed(gone[1].get("talents") or gone[1].get("talents_before_tree") or []):  # os mais recentes primeiro
        if k in petpower.TALENTS and k not in seen:
            seen.append(k)
    return {"from": gone[0]["name"], "options": seen[:MEMORY]} if seen else None


def heir_share(points: int) -> float:
    return min(HEIR_MAX, HEIR + HEIR_K * points)


def boost(state: dict) -> float:
    """O quanto a linhagem e o "+" da fusão multiplicam as forças dele (na defesa e na arena)."""
    return 1 + LINEAGE_K * state.get("lineage", 0) + PLUS_K * state.get("plus", 0)


def birth(con: sqlite3.Connection, user_id: int, state: dict) -> None:
    """O que a conta dá ao bichinho que nasce: a linhagem e a volta rápida (guardadas nele, na hora)."""
    state["lineage"] = lineage(con, user_id)
    state["catchup"] = catchup_of(con, user_id)
    state["memory"] = memory_of(con, user_id)
    gone = last_gone(con, user_id)
    if gone:  # a ficha v2: o que fica de quem veio antes (nunca a personalidade inteira)
        row, st = gone
        state["heir_of"] = {"id": row["id"], "name": row["name"], "level": pet.level_of(st.get("xp", 0))}
        from . import petbrain, petmoments
        m = petmoments.book(state)
        m["passions"][row["name"]] = {"kind": "saudade", "v": SAUDADE, "since": round(state.get("born", 0.0))}
        marks = (st.get("moments") or {}).get("marks") or {}
        if "mestre" in marks:
            state["learned"] = {k: round(v * MESTRE_SHARE, 3) for k, v in (st.get("learned") or {}).items()
                                if k.split(">")[-1] in petbrain.FIGHT and abs(v * MESTRE_SHARE) >= .005}
            state["heir_of"]["mestre"] = True


# --- a fusão --------------------------------------------------------------------------------------

def candidates(con: sqlite3.Connection, user_id: int) -> list[sqlite3.Row]:
    """Quem pode entrar numa fusão: os do salão e os da reserva que ainda não viraram outro."""
    return con.execute("SELECT * FROM pets WHERE user_id = ? AND (retired_at IS NOT NULL OR stash IS NOT NULL)"
                       " AND json_extract(state, '$.fused_into') IS NULL ORDER BY id DESC", (user_id,)).fetchall()


def stars(state: dict) -> int:
    return pet.MON_RARITIES[state.get("rarity", "comum")]["stars"]


def fuse_cost(a: dict, b: dict) -> int:
    return FUSE_K * (stars(a) + stars(b))


def fuse_up(rarity: str, plus: int) -> float:
    """A chance de a raridade subir numa fusão que sai com esse "+"."""
    base = FUSE_UP[rarity]
    return min(2 * base, base + FUSE_UP_PLUS * plus)


def fuse_back(plus: int) -> float:
    """A chance de o "+" do filho voltar um (o maior dos pais menos um) em vez de subir (o maior mais um)."""
    return min(FUSE_BACK_MAX, FUSE_BACK * plus)


def _top_talent(state: dict) -> tuple[str, int] | None:
    talents = [t for t in (state.get("talents") or state.get("talents_before_tree") or []) if t in petpower.TALENTS]
    if not talents:
        return None
    key = max(dict.fromkeys(talents), key=lambda k: (talents.count(k), -talents.index(k)))
    return key, min(talents.count(key), 5 if state.get("talent_tree") and state.get("talents") else 3)


def fuse(con: sqlite3.Connection, user_id: int, a_id: int, b_id: int, name: str, now: float | None = None) -> dict:
    """Funde dois bichinhos do salão (ou da reserva) num ovo: o filho nasce no rancho (ou na reserva, se já houver um
    bichinho), e os dois viram ele. Gasta fragmentos de chefões."""
    now = pet._ts(now)
    name = pet._name(name)
    if a_id == b_id:
        raise ValueError("Escolha dois bichinhos diferentes.")
    found = {r["id"]: r for r in candidates(con, user_id)}
    if a_id not in found or b_id not in found:
        raise LookupError("Esses bichinhos não estão no salão nem na reserva (ou já viraram outro).")
    ra, rb = found[a_id], found[b_id]
    sa, sb = pet._stored(ra, now), pet._stored(rb, now)
    for r, st in ((ra, sa), (rb, sb)):
        if st.get("trip"):
            raise ValueError(f"{pet.away_text(r['name'], st['trip'])} A fusão espera a volta.")
    cost = fuse_cost(sa, sb)
    living = pet._living(con, user_id, now)
    stashed = con.execute("SELECT COUNT(*) FROM pets WHERE user_id = ? AND retired_at IS NULL AND stash IS NOT NULL", (user_id,)).fetchone()[0]
    stashed -= sum(1 for r in (ra, rb) if r["stash"] is not None)  # os da reserva que entram saem dela
    if living and stashed >= pet.RESERVE:
        raise ValueError(f"A reserva está cheia ({pet.RESERVE}). Solte um monstrinho para fundir.")
    fragments = {k: n for k, n in petgear.mats(con, user_id).items() if k.startswith("frag:") and n > 0}
    have = sum(fragments.values())
    if have < cost:
        raise ValueError(f"A fusão de {ra['name']} e {rb['name']} pede {cost} fragmentos de chefões (você tem {have}). "
                         "Enfrente chefões para conseguir mais.")
    seed = zlib.crc32(f"fusao:{ra['seed']}:{rb['seed']}".encode())
    rng = random.Random(seed)
    elder, other = (ra, rb) if sa.get("xp", 0) >= sb.get("xp", 0) else (rb, ra)
    element = elder["element"]
    top = max(sa.get("plus", 0), sb.get("plus", 0))
    back = rng.random() < fuse_back(top)
    plus = max(0, top - 1) if back else top + 1
    rarity = max(sa.get("rarity", "comum"), sb.get("rarity", "comum"), key=ORDER.index)
    up = rarity != ORDER[-1] and rng.random() < fuse_up(rarity, plus)
    if up:
        rarity = ORDER[ORDER.index(rarity) + 1]
    info = pet.MON_RARITIES[rarity]
    stats = {k: round((FUSE_BASE + rng.randrange(23 - FUSE_BASE)) * info["boost"] + FUSE_STATS * (sa["stats"].get(k, 0) + sb["stats"].get(k, 0))) for k in pet.STATS}
    state = pet._fresh(stats, now, seed, {}, petart.body_of(seed, element))
    state.update(rarity=rarity, shiny=bool(sa.get("shiny") or sb.get("shiny")) and rng.random() < .5, cards=[], plus=plus,
                 quirks=pet.roll_quirks(rng), origin=pet.origin_hues(con, []), origin_v=pet.ORIGIN_V, parents=[ra["id"], rb["id"]],
                 born_stats=dict(stats))
    state["span"] += info["days"] * pet.DAY
    state["home"] = petranch.placed(con, user_id)
    talents = [t[0] for t in (_top_talent(sa), _top_talent(sb)) if t]
    state["talent_tree"] = pettalents.new_tree()
    pettalents.inherit(state, talents, element)
    birth(con, user_id, state)
    with con:
        # Usa primeiro o maior saldo, preservando os saldos menores para as relíquias.
        remaining = cost
        for key, n in sorted(fragments.items(), key=lambda item: (-item[1], item[0])):
            spend = min(n, remaining)
            if spend and not petgear.take(con, user_id, key, spend, "fusao"):
                raise ValueError("Os fragmentos mudaram. Abra a fusão novamente.")
            remaining -= spend
            if not remaining:
                break
        state["coins"], state["items"] = 0, {}  # o bolso é da conta: o filho recebe o dela, se for o ativo
        if not living:
            pet.purse_take(con, user_id, state)
        cur = con.execute("INSERT INTO pets(user_id, name, game, run_id, element, seed, born_at, state, updated_at, place, stash)"
                          " VALUES (?, ?, NULL, NULL, ?, ?, ?, ?, ?, 'rancho', ?)",
                          (user_id, name, element, seed, pet._iso(now), json.dumps(state), pet._iso(now), pet._iso(now) if living else None))
        row = con.execute("SELECT * FROM pets WHERE id = ?", (cur.lastrowid,)).fetchone()
        if living:
            state["frozen_at"] = now
            con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state), row["id"]))
        for parent, st in ((ra, sa), (rb, sb)):  # os dois viram o filho: o da reserva vai para o salão
            st["fused_into"] = row["id"]
            con.execute("UPDATE pets SET state = ?, stash = NULL, retired_at = COALESCE(retired_at, ?) WHERE id = ?",
                        (json.dumps(st), pet._iso(now), parent["id"]))
        learned = " e ".join(petpower.TALENTS[k]["label"] for k in state["talents"])
        pet._event(con, row, "born", f"{name} nasceu da fusão de {ra['name']} e {rb['name']}: {info['label'].lower()} ({'★' * info['stars']}), +{plus}"
                   + (f" (o + voltou do {top})" if back else "") + (", e a raridade subiu!" if up else ".") + (f" Herdou {learned}." if learned else "") + (" Foi para a reserva." if living else ""), now)
    return {"pet": row["id"], "name": name, "rarity": rarity, "rarity_label": info["label"], "stars": info["stars"], "plus": plus, "back": back, "up": up,
            "reserve": bool(living), "cost": cost, "talents": [petpower.TALENTS[k]["label"] for k in state["talents"]],
            "sprite": petart.sprite(seed, element, "filhote", poses=("idle", "happy"), body=state["body"], shiny=state["shiny"], rarity=rarity,
                                    quirks=state["quirks"], origin=state["origin"]),
            "egg": pet._egg(seed, element)}  # o ovo da fusão, para a abertura (a mesma da chocadeira)


def view(con: sqlite3.Connection, user_id: int) -> dict:
    """A herança para a página: os cristais, a linhagem, o recorde e quem pode entrar numa fusão."""
    people: dict = {}
    pool = []
    for r in candidates(con, user_id):
        st = pet._stored(r, 0)
        pool.append({"id": r["id"], "name": r["name"], "rarity": st.get("rarity", "comum"),
                     "rarity_label": pet.MON_RARITIES[st.get("rarity", "comum")]["label"], "stars": stars(st), "plus": st.get("plus", 0),
                     "level": pet.level_of(st.get("xp", 0)), "element": r["element"], "reserve": r["stash"] is not None,
                     "talent": (lambda t: {"label": petpower.TALENTS[t[0]]["label"], "rank": t[1]} if t else None)(_top_talent(st)),
                     "sprite": pet._card(con, r, st, 0, people)["sprite"]})
    points = lineage(con, user_id)
    return {"crystals": petgear.mats(con, user_id).get("cristal", 0), "lineage": points, "lineage_max": LINEAGE_MAX,
            "lineage_k": LINEAGE_K, "heir": heir_share(points), "record": record(con, user_id), "catchup": catchup_of(con, user_id),
            "fuse_k": FUSE_K, "fuse_up": FUSE_UP, "fuse_up_plus": FUSE_UP_PLUS, "fuse_back": FUSE_BACK, "fuse_back_max": FUSE_BACK_MAX, "fragments": sum(n for k, n in petgear.mats(con, user_id).items() if k.startswith("frag:") and n > 0), "effect_cost": EFFECT_COST, "pool": pool,
            "crystal_table": CRYSTAL}
