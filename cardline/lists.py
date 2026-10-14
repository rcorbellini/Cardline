"""Listas de cartas que a conta quer ter: uma coleção a completar ("todas as épicas de Lorcana") ou um deck ("o deck
do Jafar").

- **Coleção:** vale a carta exata (o set e o número), uma de cada. Pode seguir filtros do catálogo (raridades, sets,
  cores, um texto), um bloco por filtro em `rule`: um set novo com cartas do filtro entra sozinho. As cartas tiradas à
  mão ficam com quantidade 0 em `list_cards`. Com `foil_only`, só as cópias foil completam.

As cartas entram em blocos pelo montador: um filtro (ou uma lista colada em texto) mostra a prévia (`preview`) e
entra de uma vez (`add_cards`, ou `follow` para a coleção seguir o filtro).
- **Deck:** vale o nome da carta (o nome e o subtítulo), em qualquer impressão: a mesma carta reimpressa noutro set,
  ou a versão encantada, conta. Cada carta tem de 1 a 99 cópias, e as regras do jogo (60 cartas, até 4 cópias, até 2
  tintas no Lorcana) viram avisos, sem travar.

As cópias que completam uma lista ficam reservadas: não entram em negociação, a menos que o dono libere a cópia
(`collection.tradable`). Uma mesma cópia serve a todas as listas em que a carta aparece (o cardline sabe o que você
tem, não onde a carta está guardada): a reserva de uma carta é a maior quantidade pedida entre as listas. O que
falta é a "want-list": quem vê a coleção vê o que falta nas listas públicas, e as cópias livres de quem você vê
aparecem como "quem tem".
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections import defaultdict
from dataclasses import dataclass, field

from . import auth, db, games

KINDS = ("colecao", "deck")
RULE_KEYS = ("sets", "rarities", "inks")  # e "q", o texto
MAX_NAME = 60


@dataclass
class Plan:
    """Como a coleção de uma conta preenche as listas dela: quantas cópias cada carta da lista tem, e quais cópias
    ficam reservadas (e por quais listas)."""

    have: dict[int, dict[str, int]] = field(default_factory=dict)  # lista → carta → cópias que contam
    reserved: dict[int, list[int]] = field(default_factory=dict)  # cópia → listas que ela completa
    used: set[int] = field(default_factory=set)  # as cópias que contam em alguma lista (as liberadas também)


def _key(card: sqlite3.Row | dict) -> tuple[str, str, str]:
    """A carta para o deck: o nome e o subtítulo, em qualquer impressão."""
    return card["game"], (card["name"] or "").casefold(), (card["version"] or "").casefold()


def get(con: sqlite3.Connection, user_id: int, list_id: int) -> sqlite3.Row:
    row = con.execute("SELECT * FROM lists WHERE id = ? AND user_id = ?", (list_id, user_id)).fetchone()
    if row is None:
        raise LookupError("Lista não encontrada.")
    return row


def of(con: sqlite3.Connection, user_id: int, game: str | None = None, public_only: bool = False) -> list[sqlite3.Row]:
    sql, args = "SELECT * FROM lists WHERE user_id = ?", [user_id]
    if game:
        sql, args = sql + " AND game = ?", [*args, game]
    if public_only:
        sql += " AND public = 1"
    return con.execute(sql + " ORDER BY kind, name COLLATE NOCASE, id", args).fetchall()


def _name(name: str | None) -> str:
    name = " ".join((name or "").split())
    if not name:
        raise ValueError("Dê um nome para a lista.")
    if len(name) > MAX_NAME:
        raise ValueError(f"Use um nome de até {MAX_NAME} letras.")
    return name


def clean_filter(game: str, flt: dict | None) -> dict:
    """Um filtro do catálogo, só com o que existe no jogo: raridades, sets, cores e um texto (nome, subtítulo ou o
    texto da carta)."""
    g = games.get(game)
    known = {"sets": None, "rarities": set(g.rarities), "inks": set(g.colors)}
    out: dict = {}
    for k in RULE_KEYS:
        values = [str(v) for v in (flt or {}).get(k) or [] if v]
        if known[k] is not None and any(v not in known[k] for v in values):
            raise ValueError("O filtro tem uma raridade ou cor que não é deste jogo.")
        if values:
            out[k] = sorted(set(values))
    q = " ".join(str((flt or {}).get("q") or "").split())[:80]
    if q:
        out["q"] = q
    return out


def rules(lst: sqlite3.Row) -> list[dict]:
    """Os filtros que a coleção segue (um bloco por filtro). A lista de antes guardava um filtro só."""
    if not lst["rule"]:
        return []
    rule = json.loads(lst["rule"])
    return rule if isinstance(rule, list) else [rule]


def create(con: sqlite3.Connection, user_id: int, game: str, name: str, kind: str = "colecao",
           foil_only: bool = False, public: bool = True, limit: int | None = None) -> int:
    """Uma lista nova (vazia: as cartas entram pelo montador); `limit` é quantas listas o plano permite (None: sem
    limite)."""
    if game not in games.GAMES:
        raise ValueError("Jogo desconhecido.")
    if kind not in KINDS:
        raise ValueError("A lista é uma coleção ou um deck.")
    if kind == "deck" and foil_only:
        raise ValueError("No deck vale qualquer acabamento.")
    if limit is not None and con.execute("SELECT COUNT(*) FROM lists WHERE user_id = ?", (user_id,)).fetchone()[0] >= limit:
        raise PermissionError(f"O plano grátis tem até {limit} listas. Exclua uma para criar outra, ou passe para o Premium.")
    now = db.now()
    with con:
        return con.execute(
            "INSERT INTO lists(user_id, game, kind, name, foil_only, public, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (user_id, game, kind, _name(name), int(foil_only), int(public), now, now)).lastrowid


def update(con: sqlite3.Connection, user_id: int, list_id: int, name: str | None = None, public: bool | None = None,
           foil_only: bool | None = None) -> sqlite3.Row:
    lst = get(con, user_id, list_id)
    sets = {}
    if name is not None:
        sets["name"] = _name(name)
    if public is not None:
        sets["public"] = int(public)
    if foil_only is not None and lst["kind"] == "colecao":
        sets["foil_only"] = int(foil_only)
    if sets:
        with con:
            con.execute(f"UPDATE lists SET {', '.join(f'{k} = ?' for k in sets)}, updated_at = ? WHERE id = ?",
                        (*sets.values(), db.now(), list_id))
    return get(con, user_id, list_id)


def delete(con: sqlite3.Connection, user_id: int, list_id: int) -> None:
    get(con, user_id, list_id)
    with con:
        con.execute("DELETE FROM lists WHERE id = ?", (list_id,))  # as cartas vão junto (ON DELETE CASCADE)


def catalog(con: sqlite3.Connection, game: str, flt: dict) -> list[sqlite3.Row]:
    """As cartas do catálogo que o filtro pega, das que mais valem para as que menos valem. O texto procura cada
    palavra no nome (em inglês ou português), no subtítulo e no texto da carta."""
    sql, args = "SELECT * FROM cards WHERE game = ?", [game]
    for col, k in (("set_code", "sets"), ("rarity", "rarities")):
        if flt.get(k):
            sql += f" AND {col} IN ({','.join('?' * len(flt[k]))})"
            args += flt[k]
    for word in (flt.get("q") or "").split():
        sql += (" AND (name LIKE ? OR name_pt LIKE ? OR version LIKE ?"
                " OR (json_valid(raw) AND json_extract(raw, '$.text') LIKE ?))")
        args += [f"%{word}%"] * 4
    inks = set(flt.get("inks") or [])
    rows = [r for r in con.execute(sql + " ORDER BY COALESCE(usd, usd_foil, 0) DESC, set_code, sort_number", args)
            if not inks or inks & set((r["ink"] or "").split("/"))]
    return rows


def _matches(con: sqlite3.Connection, lst: sqlite3.Row) -> list[str]:
    """As cartas do catálogo que os filtros seguidos pela lista pegam."""
    out: dict[str, None] = {}
    for flt in rules(lst):
        if flt:  # um filtro vazio pegaria o catálogo inteiro
            out.update(dict.fromkeys(r["id"] for r in catalog(con, lst["game"], flt)))
    return list(out)


def members(con: sqlite3.Connection, lst: sqlite3.Row) -> dict[str, int]:
    """As cartas da lista e quantas de cada: as dos filtros e as postas à mão, menos as tiradas à mão."""
    out = dict.fromkeys(_matches(con, lst), 1)
    for r in con.execute("SELECT card_id, qty FROM list_cards WHERE list_id = ?", (lst["id"],)):
        out[r["card_id"]] = r["qty"]
    return {k: v for k, v in out.items() if v > 0}


def _write(con: sqlite3.Connection, list_id: int, card_id: str, qty: int, in_rule: bool) -> None:
    """Grava a quantidade da carta (sem abrir transação): a linha à mão só existe quando difere do filtro."""
    if qty == (1 if in_rule else 0):
        con.execute("DELETE FROM list_cards WHERE list_id = ? AND card_id = ?", (list_id, card_id))
    else:
        con.execute("INSERT INTO list_cards(list_id, card_id, qty) VALUES (?, ?, ?)"
                    " ON CONFLICT(list_id, card_id) DO UPDATE SET qty = excluded.qty", (list_id, card_id, qty))


def set_card(con: sqlite3.Connection, user_id: int, list_id: int, card_id: str, qty: int) -> int:
    """Põe a carta na lista com `qty` cópias (0 tira). No deck, outra impressão da mesma carta soma na que já está
    lá. Devolve a quantidade que ficou."""
    lst = get(con, user_id, list_id)
    card = db.card(con, card_id)
    if card is None:
        raise LookupError("Essa carta não está no catálogo.")
    if card["game"] != lst["game"]:
        raise ValueError("A carta tem de ser do mesmo jogo da lista.")
    if not 0 <= qty <= (99 if lst["kind"] == "deck" else 1):
        raise ValueError("No deck, de 0 a 99 cópias de cada carta." if lst["kind"] == "deck" else "Na coleção, a carta entra uma vez.")
    if lst["kind"] == "deck":  # a mesma carta noutra impressão: vale a que já está no deck
        same = [cid for cid in members(con, lst) if cid != card_id and (c := db.card(con, cid)) and _key(c) == _key(card)]
        if same:
            card_id = same[0]
    with con:
        _write(con, list_id, card_id, qty, card_id in _matches(con, lst))
        con.execute("UPDATE lists SET updated_at = ? WHERE id = ?", (db.now(), list_id))
    return qty


def _cards(con: sqlite3.Connection, ids) -> dict[str, sqlite3.Row]:
    ids, out = list(dict.fromkeys(ids)), {}
    for i in range(0, len(ids), 500):
        part = ids[i:i + 500]
        out.update({r["id"]: r for r in con.execute(f"SELECT * FROM cards WHERE id IN ({','.join('?' * len(part))})", part)})
    return out


def add_cards(con: sqlite3.Connection, user_id: int, list_id: int, items: list[tuple[str, int]]) -> int:
    """Um bloco de cartas na lista, de uma vez: no deck, cada carta soma as cópias na que já está lá (outra impressão
    da mesma carta conta como ela); na coleção, a carta entra uma vez. Devolve quantas cartas entraram (no deck, as
    cópias)."""
    lst = get(con, user_id, list_id)
    deck = lst["kind"] == "deck"
    current, in_rule = members(con, lst), set(_matches(con, lst))
    rows = _cards(con, [*current, *(cid for cid, _ in items)])
    names = {_key(rows[cid]): cid for cid in current if cid in rows} if deck else {}
    final: dict[str, int] = {}
    added = 0
    for cid, qty in items:
        card = rows.get(cid)
        if card is None or card["game"] != lst["game"] or qty < 1:
            continue
        if deck:
            target = names.setdefault(_key(card), cid)
            before = final.get(target, current.get(target, 0))
            final[target] = min(99, before + qty)
            added += final[target] - before
        elif cid not in current and cid not in final:
            final[cid] = 1
            added += 1
    with con:
        for cid, qty in final.items():
            _write(con, list_id, cid, qty, cid in in_rule)
        con.execute("UPDATE lists SET updated_at = ? WHERE id = ?", (db.now(), list_id))
    return added


def follow(con: sqlite3.Connection, user_id: int, list_id: int, flt: dict, exclude: list[str] = ()) -> int:
    """A coleção passa a seguir o filtro: as cartas dele entram agora e as novas do catálogo entram sozinhas. As de
    `exclude` ficam de fora (tiradas à mão). Devolve quantas cartas entraram."""
    lst = get(con, user_id, list_id)
    if lst["kind"] != "colecao":
        raise ValueError("Só a coleção segue o catálogo: no deck, as cartas entram com as cópias.")
    flt = clean_filter(lst["game"], flt)
    if not flt:
        raise ValueError("Escolha pelo menos um filtro (raridade, set, cor ou texto).")
    before = set(members(con, lst))
    blocks = rules(lst)
    if flt not in blocks:
        blocks.append(flt)
    with con:
        con.execute("UPDATE lists SET rule = ?, updated_at = ? WHERE id = ?", (json.dumps(blocks, sort_keys=True), db.now(), list_id))
        for cid in exclude:
            if cid not in before:
                _write(con, list_id, cid, 0, True)
    return len(set(members(con, get(con, user_id, list_id))) - before)


def unfollow(con: sqlite3.Connection, user_id: int, list_id: int, index: int) -> None:
    """A coleção deixa de seguir um filtro: as cartas que só ele punha saem da lista."""
    lst = get(con, user_id, list_id)
    blocks = rules(lst)
    if not 0 <= index < len(blocks):
        raise LookupError("Esse filtro não está mais na lista.")
    del blocks[index]
    with con:
        con.execute("UPDATE lists SET rule = ?, updated_at = ? WHERE id = ?",
                    (json.dumps(blocks, sort_keys=True) if blocks else None, db.now(), list_id))
        left = set(_matches(con, get(con, user_id, list_id)))  # as tiradas à mão de um filtro que saiu não precisam mais da linha
        con.execute(f"DELETE FROM list_cards WHERE list_id = ? AND qty = 0 AND card_id NOT IN ({','.join('?' * len(left)) or "''"})",
                    (list_id, *left))


LINE = re.compile(r"^\s*(\d+)\s*[xX×]?\s+(.+?)\s*$")


def _find(con: sqlite3.Connection, game: str, text: str) -> sqlite3.Row | None:
    """A carta de uma linha da lista ("Jafar - Wicked Sorcerer", "Lightning Bolt"): a impressão mais comum (a de
    raridade mais baixa, do set mais antigo)."""
    text = re.sub(r"\s*\((\w+)\)\s*\w*$", "", text)  # o "(SET) 123" do fim, como o Magic exporta
    name, _, version = (p.strip() for p in text.partition(" - "))
    rows = con.execute("SELECT * FROM cards WHERE game = ? AND (name = ? COLLATE NOCASE OR name_pt = ? COLLATE NOCASE)"
                       " AND COALESCE(version, '') = ? COLLATE NOCASE", (game, name, name, version)).fetchall()
    if not rows and version:  # o nome inteiro, quando o próprio nome tem " - "
        rows = con.execute("SELECT * FROM cards WHERE game = ? AND name = ? COLLATE NOCASE", (game, text)).fetchall()
    g = games.get(game)
    return min(rows, key=lambda r: (g.rarity_rank(r["rarity"]) if g.rarity_rank(r["rarity"]) >= 0 else 99,
                                    r["set_code"], r["sort_number"] or 0), default=None)


def read_text(con: sqlite3.Connection, game: str, text: str) -> tuple[list[tuple[str, int]], list[str]]:
    """Uma lista em texto, uma carta por linha ("4 Jafar - Wicked Sorcerer", como os sites de deck exportam): as
    cartas com as quantidades e as linhas que não foram reconhecidas."""
    items, unknown = [], []
    for line in text.splitlines():
        if not line.strip() or line.strip().startswith(("#", "//")):
            continue
        m = LINE.match(line)
        qty, what = (int(m.group(1)), m.group(2)) if m else (1, line.strip())
        card = _find(con, game, what)
        if card is None or qty < 1:
            unknown.append(line.strip())
        else:
            items.append((card["id"], qty))
    return items, unknown


def import_text(con: sqlite3.Connection, user_id: int, list_id: int, text: str) -> tuple[int, list[str]]:
    """Cola uma lista em texto, somando ao que já está na lista. Devolve quantas cartas entraram e as linhas que não
    foram reconhecidas."""
    items, unknown = read_text(con, get(con, user_id, list_id)["game"], text)
    return add_cards(con, user_id, list_id, items), unknown


def preview(con: sqlite3.Connection, user_id: int, list_id: int, flt: dict | None = None, text: str | None = None,
            qty: int = 1) -> dict:
    """O que um bloco poria na lista, antes de pôr: as cartas (do filtro, ou da lista colada, com as quantidades),
    quais já estão na lista e as linhas não reconhecidas."""
    lst = get(con, user_id, list_id)
    if text is not None:
        items, unknown = read_text(con, lst["game"], text)
    else:
        flt = clean_filter(lst["game"], flt)
        if not flt:
            return {"items": [], "unknown": [], "empty": True}
        items, unknown = [(r["id"], qty) for r in catalog(con, lst["game"], flt)], []
    current = members(con, lst)
    rows = _cards(con, [*current, *(cid for cid, _ in items)])
    names = {_key(rows[cid]): cid for cid in current if cid in rows}
    inside = lambda cid: cid in current or (lst["kind"] == "deck" and _key(rows[cid]) in names)  # noqa: E731
    return {"items": [{"card": cid, "qty": n, "in_list": inside(cid)} for cid, n in items], "unknown": unknown, "rows": rows}


def plan(con: sqlite3.Connection, user_id: int, lists: list[sqlite3.Row] | None = None) -> Plan:
    """Quais cópias completam cada lista da conta. Cada carta da lista pega as cópias dela (a carta exata na coleção,
    o nome no deck) nesta ordem: as não liberadas, as que já contam noutra lista (a mesma cópia serve às duas) e as
    mais antigas. As liberadas contam no progresso, mas não ficam reservadas."""
    lists = of(con, user_id) if lists is None else lists
    out = Plan()
    if not lists:
        return out
    copies = con.execute("SELECT c.id, c.card_id, c.foil, c.tradable, k.game, k.name, k.version FROM collection c"
                         " JOIN cards k ON k.id = c.card_id WHERE c.user_id = ? ORDER BY c.id", (user_id,)).fetchall()
    by_card, by_name = defaultdict(list), defaultdict(list)
    for c in copies:
        by_card[c["card_id"]].append(c)
        by_name[_key(c)].append(c)
    names: dict[str, tuple] = {}
    for lst in lists:
        want = members(con, lst)
        out.have[lst["id"]] = {}
        if lst["kind"] == "deck":
            missing = [cid for cid in want if cid not in names]
            for i in range(0, len(missing), 500):
                part = missing[i:i + 500]
                for r in con.execute(f"SELECT id, game, name, version FROM cards WHERE id IN ({','.join('?' * len(part))})", part):
                    names[r["id"]] = _key(r)
        for card_id, qty in want.items():
            pool = by_name.get(names.get(card_id), []) if lst["kind"] == "deck" else by_card.get(card_id, [])
            if lst["foil_only"]:
                pool = [c for c in pool if c["foil"]]
            chosen = sorted(pool, key=lambda c: (bool(c["tradable"]), c["id"] not in out.used, c["id"]))[:qty]
            out.have[lst["id"]][card_id] = len(chosen)
            for c in chosen:
                out.used.add(c["id"])
                if not c["tradable"]:
                    out.reserved.setdefault(c["id"], []).append(lst["id"])
    return out


def reserved(con: sqlite3.Connection, user_id: int) -> dict[int, list[int]]:
    """As cópias da conta que não entram em negociação, e as listas que cada uma completa."""
    return plan(con, user_id).reserved


def set_tradable(con: sqlite3.Connection, user_id: int, copy_id: int, tradable: bool) -> None:
    """O dono libera para troca uma cópia que completa uma lista (ou volta a reservar)."""
    if con.execute("SELECT 1 FROM collection WHERE id = ? AND user_id = ?", (copy_id, user_id)).fetchone() is None:
        raise LookupError("Essa cópia não está na sua coleção.")
    with con:
        con.execute("UPDATE collection SET tradable = ? WHERE id = ?", (1 if tradable else None, copy_id))


def warnings(con: sqlite3.Connection, lst: sqlite3.Row, want: dict[str, int]) -> list[str]:
    """As regras do deck do jogo que a lista não cumpre (aviso, sem travar)."""
    if lst["kind"] != "deck" or not want:
        return []
    g = games.get(lst["game"])
    rules = g.deck
    cards = {r["id"]: r for r in con.execute(
        f"SELECT * FROM cards WHERE id IN ({','.join('?' * len(want))})", list(want))}
    total = sum(want.values())
    out = []
    if rules.get("exact") and total != rules["size"]:
        out.append(f"O deck tem {total} cartas: o {g.short} pede exatamente {rules['size']}.")
    elif total < rules["size"]:
        out.append(f"O deck tem {total} {'carta' if total == 1 else 'cartas'}: o mínimo é {rules['size']}.")
    free = rules.get("unlimited")
    for cid, n in want.items():
        c = cards.get(cid)
        if c is not None and n > rules["copies"] and not (free and free in (c["type"] or "")):
            out.append(f"{db.display_name(c)}: {n} cópias (o máximo é {rules['copies']}).")
    if rules.get("colors"):
        colors = sorted({i for c in cards.values() for i in (c["ink"] or "").split("/") if i})
        if len(colors) > rules["colors"]:
            labels = ", ".join(g.colors.get(i, (i,))[0] for i in colors)
            out.append(f"{len(colors)} {g.color_label.lower()}s ({labels}): o máximo é {rules['colors']}.")
    return out


def summary(con: sqlite3.Connection, lst: sqlite3.Row, have: dict[str, int], prices: dict[str, sqlite3.Row]) -> dict:
    """A lista para a página: as cartas (quantas pede e quantas tem), o progresso e quanto custa completar hoje."""
    want = members(con, lst)
    price = lambda cid: db.price_usd(prices[cid], bool(lst["foil_only"])) if cid in prices else None  # noqa: E731
    cards = [{"card": cid, "qty": qty, "have": have.get(cid, 0)} for cid, qty in want.items()]
    owned = sorted((x for x in cards if x["have"]), key=lambda x: -(price(x["card"]) or 0))
    return {
        "id": lst["id"], "name": lst["name"], "kind": lst["kind"], "game": lst["game"],
        "rules": rules(lst), "foil_only": bool(lst["foil_only"]),
        "public": bool(lst["public"]), "updated_at": lst["updated_at"],
        "total": sum(want.values()), "have": sum(x["have"] for x in cards),
        "missing_usd": sum((price(x["card"]) or 0) * (x["qty"] - x["have"]) for x in cards),
        "cover": [x["card"] for x in (owned or sorted(cards, key=lambda x: -(price(x["card"]) or 0)))[:3]],
        "cards": cards, "warnings": warnings(con, lst, want),
    }


def missing(con: sqlite3.Connection, lst: sqlite3.Row, have: dict[str, int]) -> dict[str, int]:
    return {cid: qty - have.get(cid, 0) for cid, qty in members(con, lst).items() if qty > have.get(cid, 0)}


def offers(con: sqlite3.Connection, lst: sqlite3.Row, people: list[int]) -> list[dict]:
    """Quem tem as cartas que faltam na lista, entre `people`: as cópias livres de cada um (fora das listas dele, ou
    liberadas), até o que falta de cada carta. A carta exata na coleção (no acabamento pedido), o nome no deck."""
    lack = missing(con, lst, plan(con, lst["user_id"], [lst]).have.get(lst["id"], {}))
    if not lack:
        return []
    wanted = {r["id"]: r for r in con.execute(
        f"SELECT * FROM cards WHERE id IN ({','.join('?' * len(lack))})", list(lack))}
    by_name = {_key(r): cid for cid, r in wanted.items()}
    out = []
    for uid in people:
        if uid == lst["user_id"]:
            continue
        locked = reserved(con, uid)
        found: dict[tuple, dict] = {}
        left = dict(lack)
        for c in con.execute("SELECT c.id, c.card_id, c.foil, c.lang, k.* FROM collection c JOIN cards k ON k.id = c.card_id"
                             " WHERE c.user_id = ? AND k.game = ? ORDER BY c.id", (uid, lst["game"])):
            if c[0] in locked:
                continue
            target = by_name.get(_key(c)) if lst["kind"] == "deck" else c["card_id"] if c["card_id"] in lack else None
            if target is None or left.get(target, 0) <= 0 or (lst["foil_only"] and not c["foil"]):
                continue
            left[target] -= 1
            item = found.setdefault((c["card_id"], bool(c["foil"]), c["lang"]),
                                    {"card": c["card_id"], "foil": bool(c["foil"]), "lang": c["lang"], "n": 0,
                                     "price": db.price_usd(c, bool(c["foil"]))})
            item["n"] += 1
        if found:
            items = sorted(found.values(), key=lambda x: -(x["price"] or 0))
            out.append({"user": uid, "items": items, "n": sum(x["n"] for x in items),
                        "usd": sum((x["price"] or 0) * x["n"] for x in items)})
    return sorted(out, key=lambda x: (-x["n"], -x["usd"]))


def visible_people(con: sqlite3.Connection, user: auth.User) -> list[int]:
    """As contas cuja coleção a pessoa vê: os perfis públicos e quem compartilhou com ela."""
    ids = {r[0] for r in con.execute("SELECT id FROM users WHERE public = 1")}
    ids |= {u.id for u in auth.shared_with(con, user)}
    ids.discard(user.id)
    return sorted(ids)
