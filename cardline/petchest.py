"""Os baús do lugar (24/11/2026, pedido do dono): o que a defesa e os chefões renderam fica guardado num baú no chão do
lugar, até a pessoa abrir. O baú só mostra: o prêmio entra no bolso na hora, como sempre (o diário continua com a linha).

A defesa enche um caixote por lugar, que junta tudo desde a última vez que a pessoa abriu. Cada chefão que cai (o de
evento, o chamado no covil e a Rainha das Doze) deixa uma arca dele. Cada expedição que volta deixa a trouxinha no
destino (a sugestão #21 da caixa, 24/11/2026): o que ele trouxe, até a pessoa abrir. O prêmio da liga de cada acerto
deixa o dele na Arena (25/11/2026, o dono: "ganhei a arena... e nem sei o que ganhei, não vi"): a taça, no dia do título,
ou a medalha, com o que cada dia pagou. O desenho, a pilha e a abertura estão em
`docs/bichinho-arte.md`, seção 7 ("Os baús do lugar")."""

from __future__ import annotations

import json
import sqlite3

KINDS = ("defesa", "chefao", "covil", "trouxa", "liga", "reuniao", "ruptura")
LEAGUE_PLACE = "arena"  # onde o prêmio da liga fica: a Arena, onde a liga se vê
KEEP = 7 * 86400  # o baú aberto fica guardado uma semana, depois sai do banco
FULL = (10, 40)  # quantos níveis enchem o caixote: até 9, pouco; até 39, a meio; de 40 em diante, cheio
TIERS = ("raro", "epico", "lendario")  # o brilho do baú, pelo melhor que tem dentro (comum e incomum não brilham)
MATS = {"po": ("pó", "pó"), "pedra": ("pedra", "pedras"), "nectar": ("néctar", "néctares"), "cristal": ("cristal", "cristais")}  # o nome curto, como na fileira do covil


def _merge(data: dict, gain: dict) -> None:
    """Soma o que entrou: os números somam, os dicionários somam por chave e as listas crescem."""
    for k, v in gain.items():
        if v is None or v == 0 or v == [] or v == {}:
            continue
        if isinstance(v, bool):
            data[k] = data.get(k) or v
        elif isinstance(v, (int, float)):
            data[k] = data.get(k, 0) + v
        elif isinstance(v, dict):
            box = data.setdefault(k, {})
            for kk, n in v.items():
                box[kk] = box.get(kk, 0) + n
        elif isinstance(v, list):
            data.setdefault(k, []).extend(v)
        else:
            data[k] = v


def defense(con: sqlite3.Connection, user_id: int, place: str, at: float, level: int | None = None, best: int | None = None,
            **gain) -> None:
    """O que a defesa rendeu entra no caixote do lugar (um só por lugar, até a pessoa abrir). `level` é o nível que passou
    agora; `best`, o recorde de antes dele (para a coroa)."""
    row = con.execute("SELECT id, data FROM pet_chests WHERE user_id = ? AND place = ? AND kind = 'defesa' AND opened IS NULL",
                      (user_id, place)).fetchone()
    data = json.loads(row["data"]) if row else {}
    if level is not None:
        data.setdefault("from", level)
        data.setdefault("best0", best or 0)
        data["to"] = max(data.get("to", level), level)
        data["levels"] = data.get("levels", 0) + 1
        if level % 10 == 0:
            data.setdefault("bosses", []).append(level)
    _merge(data, gain)
    if row:
        con.execute("UPDATE pet_chests SET data = ?, updated = ? WHERE id = ?", (json.dumps(data), at, row["id"]))
    else:
        con.execute("INSERT INTO pet_chests(user_id, place, kind, at, updated, data) VALUES (?, ?, 'defesa', ?, ?, ?)",
                    (user_id, place, at, at, json.dumps(data)))


def boss(con: sqlite3.Connection, user_id: int, place: str, kind: str, at: float, data: dict) -> None:
    """A arca de um chefão que caiu: uma por chefão (`kind`: chefao, o de evento; covil, o chamado e a Rainha das Doze)."""
    con.execute("INSERT INTO pet_chests(user_id, place, kind, at, updated, data) VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, place, kind, at, at, json.dumps(data)))


def reunion(con: sqlite3.Connection, user_id: int, place: str, at: float, data: dict) -> None:
    """O baú da Reunião dos Filhos (03/12/2026, o dono: "um único baú com desenho diferente"): um por conta e por Reunião,
    com o prêmio dos três irmãos, o ovo e o lendário. Se já existe um fechado da mesma Reunião, o que chegou soma nele."""
    for r in con.execute("SELECT id, data FROM pet_chests WHERE user_id = ? AND kind = 'reuniao' AND opened IS NULL", (user_id,)).fetchall():
        old = json.loads(r["data"])
        if old.get("rslot") == data.get("rslot"):
            _merge(old, {k: v for k, v in data.items() if k not in ("bros", "rslot")})
            old["bros"] = data.get("bros") or old.get("bros")
            con.execute("UPDATE pet_chests SET updated = ?, data = ? WHERE id = ?", (at, json.dumps(old), r["id"]))
            return
    con.execute("INSERT INTO pet_chests(user_id, place, kind, at, updated, data) VALUES (?, ?, 'reuniao', ?, ?, ?)",
                (user_id, place, at, at, json.dumps(data)))


def bag(con: sqlite3.Connection, user_id: int, place: str, at: float, data: dict) -> None:
    """A trouxinha de uma expedição que voltou, no destino (`place`: trilha, ruinas ou ilha): uma por volta. Guarda o que
    ele trouxe e a história da viagem (o morador, o destino, o que aconteceu no caminho e o guardião)."""
    con.execute("INSERT INTO pet_chests(user_id, place, kind, at, updated, data) VALUES (?, ?, 'trouxa', ?, ?, ?)",
                (user_id, place, at, at, json.dumps(data)))


def league(con: sqlite3.Connection, user_id: int, at: float, data: dict) -> None:
    """O prêmio da liga de um acerto (um ou mais dias que passaram), na Arena: as moedas, os materiais, cada dia e os
    títulos da Arena (`trophies`), para a pessoa ver o que ganhou e por quê."""
    con.execute("INSERT INTO pet_chests(user_id, place, kind, at, updated, data) VALUES (?, ?, 'liga', ?, ?, ?)",
                (user_id, LEAGUE_PLACE, at, at, json.dumps(data)))


def rank(con: sqlite3.Connection, slot: int, user_id: int) -> tuple[int, int]:
    """A posição da conta no dano do chefão e quantos bateram."""
    hits = [r["user_id"] for r in con.execute("SELECT user_id FROM pet_boss_hits WHERE slot = ? ORDER BY dmg DESC", (slot,))]
    return (hits.index(user_id) + 1 if user_id in hits else len(hits), len(hits))


def _tier(con: sqlite3.Connection, user_id: int, data: dict) -> str | None:
    """O brilho: a raridade do melhor equipamento que ainda está no baú da conta; a relíquia brilha como o lendário."""
    if data.get("relics") or data.get("trophies"):
        return "lendario"  # o título da Arena brilha como o lendário: é o maior prêmio do dia
    ids = data.get("gear") or []
    best = None
    if ids:
        for r in con.execute(f"SELECT rarity, kind FROM pet_gear WHERE user_id = ? AND id IN ({','.join('?' * len(ids))})", (user_id, *ids)):
            if r["kind"] == "reliquia":
                return "lendario"
            if r["rarity"] in TIERS and (best is None or TIERS.index(r["rarity"]) > TIERS.index(best)):
                best = r["rarity"]
    if best is None and data.get("looks"):
        return "raro"
    egg = _egg_best(con, user_id, data)
    if egg == "lendario":  # o ovo lendário (o da Rainha das Doze) é o maior prêmio do baú (11/12/2026, o dono: "nem tá mostrando como um item lendário")
        return "lendario"
    if data.get("trip") and (data.get("egg") or (data.get("mats") or {}).get("cristal")):
        return "epico"  # a trouxinha brilha pelo ovo selvagem e pelo cristal de memória
    if (data.get("mats") or {}).get("cristal"):  # o cristal de memória chega como o lendário (03/12/2026, o dono: "um dos itens mega importante")
        return "lendario"
    if data.get("reunion") and data.get("egg"):  # o baú da Reunião: o ovo raro ou melhor brilha no mínimo como o épico
        return best if best == "lendario" else "epico"
    if data.get("days"):  # a liga: o néctar e a pedra dão brilho, como na trouxinha
        mats = data.get("mats") or {}
        return "epico" if mats.get("nectar") else "raro" if mats.get("pedra") else best
    return best


def _eggs(con: sqlite3.Connection, user_id: int, data: dict) -> list:
    """Os ovos que o baú trouxe (`egg_ids`, gravados desde 11/12/2026), as linhas de `pet_eggs` (abertos ou não)."""
    ids = [int(i) for i in data.get("egg_ids") or []]
    if not ids:
        return []
    rows = {r["id"]: r for r in con.execute(f"SELECT * FROM pet_eggs WHERE user_id = ? AND id IN ({','.join('?' * len(ids))})", (user_id, *ids))}
    return [rows[i] for i in ids if i in rows]


def _egg_best(con: sqlite3.Connection, user_id: int, data: dict) -> str | None:
    """A raridade fixa do melhor ovo do baú (o lendário da Rainha), ou None quando o ovo é de tabela ou não há ovo."""
    from . import pet
    order = list(pet.MON_RARITIES)
    fixed = [r["rarity"] for r in _eggs(con, user_id, data) if r["rarity"] in order]
    if not fixed and data.get("queen") and data.get("egg"):
        fixed = ["lendario"]  # os baús da Rainha de antes do `egg_ids`: o ovo dela é sempre lendário
    return max(fixed, key=order.index) if fixed else None


def _fill(data: dict) -> int:
    n = data.get("levels", 0)
    return 0 if n < FULL[0] else 1 if n < FULL[1] else 2


def pending(con: sqlite3.Connection, user_id: int) -> dict:
    """Os baús fechados de cada lugar, para a cena e o mapa: o caixote (quanto encheu e o brilho) e as arcas dos chefões."""
    out: dict = {}
    for r in con.execute("SELECT * FROM pet_chests WHERE user_id = ? AND opened IS NULL ORDER BY at", (user_id,)):
        data = json.loads(r["data"])
        here = out.setdefault(r["place"], {"defense": None, "bosses": [], "bags": [], "prizes": []})
        if r["kind"] == "liga":
            here["prizes"].append({"tier": _tier(con, user_id, data), "cup": bool(data.get("trophies"))})
        elif r["kind"] == "trouxa":
            here["bags"].append({"tier": _tier(con, user_id, data)})
        elif r["kind"] == "defesa":
            here["defense"] = {"fill": _fill(data), "tier": _tier(con, user_id, data)}
        else:
            here["bosses"].append({"kind": r["kind"], "tier": _tier(con, user_id, data)})
    return out


def _things(con: sqlite3.Connection, user_id: int, data: dict, now: float) -> dict:
    """O conteúdo para a ficha: a fileira (moedas, experiência, comidas, cápsulas, materiais e fragmentos), o equipamento
    que ainda está no baú da conta (com a seta do que passa o nível do item que o bichinho ativo veste no mesmo lugar) e as
    relíquias e os visuais por nome."""
    from . import pet, petgear, petlook
    row: list[dict] = []
    if data.get("coins"):
        row.append({"icon": "moeda", "n": data["coins"], "label": "moedas"})
    if data.get("xp"):
        row.append({"icon": "feito", "n": data["xp"], "label": "exp.", "plus": True})
    for key, n in (data.get("items") or {}).items():
        row.append({"food": key, "n": n, "label": pet.ITEMS.get(key, {}).get("label", key)})
    if data.get("capsules"):
        row.append({"icon": "presente", "n": data["capsules"], "label": "cápsulas" if data["capsules"] > 1 else "cápsula"})
    for key, n in (data.get("mats") or {}).items():
        if key.startswith("frag:"):
            row.append({"icon": "frag", "n": n, "label": "fragm."})
        else:
            one, many = MATS.get(key, (key, key))
            row.append({"icon": {"po": "po", "pedra": "pedra", "nectar": "item", "cristal": "cristal"}.get(key, "item"), "n": n, "label": many if n > 1 else one})
    ids = data.get("gear") or []
    gear = []
    if ids:
        found = {r["id"]: r for r in con.execute(f"SELECT * FROM pet_gear WHERE user_id = ? AND id IN ({','.join('?' * len(ids))})", (user_id, *ids))}
        order = list(petgear.RARITIES)
        gear = sorted((petgear.describe(found[i]) for i in ids if i in found), key=lambda g: order.index(g["rarity"]) if g["rarity"] in order else 0)
        pet_row = pet.active(con, user_id)
        worn = {i["kind"]: i["level"] for i in petgear.worn(con, pet_row["id"])} if pet_row else {}  # o que o bichinho ativo veste
        for g in gear:  # a seta: o nível passa o do item vestido no mesmo lugar (indiferente da raridade); lugar vazio conta
            g["worn_level"] = worn.get(g["kind"])
            g["upgrade"] = g["level"] > (g["worn_level"] or 0)
    # `dusted`: o que virou pó com o baú de itens cheio, pelo nome (a sugestão #49 da caixa); `gone`: o que entrou e já saiu
    # (desmontado depois), e o `scrapped` dos baús da Reunião de antes da lista
    return {"row": row, "gear": gear, "dusted": [g | {"rarity_label": petgear.RARITIES.get(g["rarity"], {}).get("label", g["rarity"])}
                                               for g in data.get("dusted") or []],
            "gone": len([i for i in ids if i not in {g["id"] for g in gear}]) + data.get("scrapped", 0),
            "relics": data.get("relics") or [], "looks": [petlook.LOOKS.get(k, {}).get("label", k) for k in data.get("looks") or []],
            "egg": data.get("egg"), "eggs": [pet.egg_view(r, con) | {"hatched": r["hatched"] is not None} for r in _eggs(con, user_id, data)]}


def open_place(con: sqlite3.Connection, user_id: int, place: str, now: float, chest_id: int | None = None) -> list[dict]:
    """Abre os baús do lugar: devolve o que cada um tinha (o caixote primeiro, depois as arcas, a de melhor prêmio por
    último) e marca como abertos. O prêmio já estava no bolso."""
    rows = con.execute(
        "SELECT * FROM pet_chests WHERE user_id = ? AND place = ? AND opened IS NULL"
        " AND (? IS NULL OR id = ?) ORDER BY at", (user_id, place, chest_id, chest_id),
    ).fetchall()
    out = []
    for r in rows:
        data = json.loads(r["data"])
        tier = _tier(con, user_id, data)
        found = {"kind": r["kind"], "at": r["at"], "until": r["updated"], "tier": tier, **_things(con, user_id, data, now),
                    **{k: data[k] for k in ("from", "to", "levels", "bosses", "best0", "boss", "label", "grade", "share", "place_rank",
                                            "of", "combos", "helper", "repeat", "queen", "trip", "pet", "lines", "guard", "days", "trophies",
                                            "streak", "bros", "present", "egg_chance", "egg_rarity", "legend", "night", "heads", "fell", "reunion_queen",
                                            "egg_warm", "egg_hatched", "ruptura") if k in data}}
        if r["kind"] == "reuniao" and "rslot" in data:
            from . import petreunion
            found["contributions"] = petreunion.contributions(con, data["rslot"], user_id)
        elif data.get("queen_rslot") is not None:  # a arca da Rainha da Reunião (a fase 2): a parte de cada um nela
            from . import petreunion
            found["contributions"] = petreunion.contributions(con, data["queen_rslot"], user_id, queen=True)
        out.append(found)
    rank_t = {None: 0, **{t: i + 1 for i, t in enumerate(TIERS)}}
    out.sort(key=lambda c: (c["kind"] != "defesa", c["kind"] == "trouxa", c["kind"] == "liga", rank_t.get(c["tier"], 0)))
    with con:
        if rows:
            con.execute(f"UPDATE pet_chests SET opened = ? WHERE id IN ({','.join('?' * len(rows))})", (now, *[r["id"] for r in rows]))
        con.execute("DELETE FROM pet_chests WHERE user_id = ? AND opened < ?", (user_id, now - KEEP))  # o aberto não volta
    return out


def forget(con: sqlite3.Connection, user_id: int) -> None:
    con.execute("DELETE FROM pet_chests WHERE user_id = ?", (user_id,))
