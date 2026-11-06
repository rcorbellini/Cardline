"""Listas de cartas que a conta quer ter: uma coleção a completar ("todas as épicas de Lorcana") ou um deck ("o deck
do Jafar").

- **Coleção:** vale a carta exata (o set e o número), uma de cada. Com `foil_only`, só as cópias foil completam.
- **Deck:** vale o nome da carta (o nome e o subtítulo), em qualquer impressão: a mesma carta reimpressa noutro set,
  ou a versão encantada, conta. Cada carta tem de 1 a 99 cópias, e as regras do jogo (60 cartas, até 4 cópias, até 2
  tintas no Lorcana) viram avisos, sem travar.

A página da lista funciona como um carrinho: mostra as cartas da lista, e "Adicionar cartas" procura no catálogo
dos sets com os filtros da coleção (`browse`). As cartas entram e saem uma a uma pelo detalhe da carta (`set_card`), ou
todas as que o filtro mostra (`bulk`), e ficam lá. A lista viva (que seguia um filtro em `rule`) saiu por enquanto:
a migração 27 guardou as cartas dela, à mão.

- **Compartilhada ou exclusiva:** a cópia que completa uma lista compartilhada serve também às outras compartilhadas
  (o cardline sabe o que você tem, não onde a carta está guardada). A cópia que completa uma lista exclusiva é só
  dela; as exclusivas pegam as cópias antes, na ordem das listas (`position`, que o dono muda arrastando).

As cópias que completam uma lista ficam reservadas: não entram em negociação, a menos que o dono libere a cópia
(`collection.tradable`) ou a lista toda (`lists.tradable`, o padrão de hoje é não). O que falta é a "want-list": as listas têm a visibilidade da conta (quem vê a coleção vê as
listas e o que falta nelas), e as cópias livres de quem você vê aparecem como "quem tem".
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from . import auth, db, games
from .games import TOKEN

KINDS = ("colecao", "deck")
RULE_KEYS = ("sets", "rarities", "inks")  # e "q", o texto
MAX_NAME = 60
MAX_BULK = 5000  # "Adicionar todas" de uma vez: mais do que isso, filtre mais
SORTS = ("value", "name", "number")


@dataclass
class Plan:
    """Como a coleção de uma conta preenche as listas dela: quantas cópias cada carta da lista tem, e quais cópias
    ficam reservadas (e por quais listas)."""

    have: dict[int, dict[str, int]] = field(default_factory=dict)  # lista → carta → cópias que contam
    have_side: dict[int, dict[str, int]] = field(default_factory=dict)  # o mesmo, no sideboard do deck
    reserved: dict[int, list[int]] = field(default_factory=dict)  # cópia → listas que ela completa
    used: set[int] = field(default_factory=set)  # as cópias que contam em alguma lista (as liberadas também)
    placed: dict[int, list[int]] = field(default_factory=dict)  # cópia → listas em que ela conta (reservada ou liberada)
    placed_side: set[tuple[int, int]] = field(default_factory=set)  # (cópia, lista): ela conta no sideboard do deck
    # o que a lista pede e o dono TEM, mas está reservado por outra lista exclusiva: lista → carta → {outra lista: cópias}
    busy: dict[int, dict[str, dict[int, int]]] = field(default_factory=dict)
    busy_side: dict[int, dict[str, dict[int, int]]] = field(default_factory=dict)


def _key(card: sqlite3.Row | dict) -> tuple[str, str, str]:
    """A carta para o deck: o nome e o subtítulo, em qualquer impressão."""
    return card["game"], (card["name"] or "").casefold(), (card["version"] or "").casefold()


def get(con: sqlite3.Connection, user_id: int, list_id: int) -> sqlite3.Row:
    row = con.execute("SELECT * FROM lists WHERE id = ? AND user_id = ?", (list_id, user_id)).fetchone()
    if row is None:
        raise LookupError("Lista não encontrada.")
    return row


def of(con: sqlite3.Connection, user_id: int, game: str | None = None) -> list[sqlite3.Row]:
    sql, args = "SELECT * FROM lists WHERE user_id = ?", [user_id]
    if game:
        sql, args = sql + " AND game = ?", [*args, game]
    return con.execute(sql + " ORDER BY COALESCE(position, id), id", args).fetchall()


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
    """Os filtros que a coleção viva seguia (um bloco por filtro; a mais antiga guardava um só). Desde a migração 27
    nenhuma lista segue filtro, e isto só lê o que um banco antigo ainda tiver."""
    if not lst["rule"]:
        return []
    rule = json.loads(lst["rule"])
    return rule if isinstance(rule, list) else [rule]


def create(con: sqlite3.Connection, user_id: int, game: str, name: str, kind: str = "colecao",
           foil_only: bool = False, limit: int | None = None, exclusive: bool | None = None,
           tradable: bool = False) -> int:
    """Uma lista nova (vazia), no fim da ordem; `limit` é quantas listas o plano permite (None: sem limite). O deck
    nasce exclusivo (a mesma carta não fica em dois decks montados) e a coleção, compartilhada."""
    if game not in games.GAMES:
        raise ValueError("Jogo desconhecido.")
    if kind not in KINDS:
        raise ValueError("A lista é uma coleção ou um deck.")
    if kind == "deck" and foil_only:
        raise ValueError("No deck vale qualquer acabamento.")
    if limit is not None and con.execute("SELECT COUNT(*) FROM lists WHERE user_id = ?", (user_id,)).fetchone()[0] >= limit:
        raise PermissionError(f"O plano grátis tem até {limit} listas. Exclua uma para criar outra, ou passe para o Premium.")
    exclusive = kind == "deck" if exclusive is None else exclusive
    now = db.now()
    with con:
        last = con.execute("SELECT MAX(COALESCE(position, id)) FROM lists WHERE user_id = ?", (user_id,)).fetchone()[0] or 0
        return con.execute(
            "INSERT INTO lists(user_id, game, kind, name, foil_only, exclusive, tradable, position, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (user_id, game, kind, _name(name), int(foil_only), int(exclusive), int(tradable), last + 1, now, now)).lastrowid


def copy(con: sqlite3.Connection, user_id: int, src: sqlite3.Row, limit: int | None = None) -> int:
    """Uma lista sua igual a outra (a de outra pessoa, no perfil dela): o nome, o tipo, o acabamento e as cartas, no
    fim da ordem. As cópias seguem o padrão do tipo (o deck exclusivo), porque a reserva é da sua coleção."""
    new = create(con, user_id, src["game"], src["name"], src["kind"], bool(src["foil_only"]), limit)
    with con:
        con.execute("UPDATE lists SET format = ?, featured = ? WHERE id = ?", (src["format"], src["featured"], new))
        con.executemany("INSERT INTO list_cards(list_id, card_id, qty) VALUES (?, ?, ?)",
                        [(new, cid, qty) for cid, qty in members(con, src).items()])
        con.executemany("INSERT INTO list_side(list_id, card_id, qty) VALUES (?, ?, ?)",
                        [(new, cid, qty) for cid, qty in members(con, src, True).items()])
    return new


def deck_format(lst: sqlite3.Row | dict) -> dict | None:
    """O formato do deck além do normal (as regras de `games.Game.deck_formats`, com a `key`), ou None no normal."""
    key = lst["format"] if "format" in lst.keys() else None
    fmt = games.get(lst["game"]).deck_formats.get(key or "") if lst["kind"] == "deck" else None
    return {"key": key, **fmt} if fmt else None


def deck_rules(lst: sqlite3.Row | dict) -> dict:
    """As regras do deck da lista: as do jogo, com as do formato por cima (o Coconut: uma cópia, três tintas)."""
    return {**games.get(lst["game"]).deck, **(deck_format(lst) or {})}


def featured(lst: sqlite3.Row | dict) -> str | None:
    """A carta especial do formato (a do Coconut), quando o formato tem uma e ela foi escolhida."""
    fmt = deck_format(lst)
    return lst["featured"] if fmt and fmt.get("featured_copies") else None


def update(con: sqlite3.Connection, user_id: int, list_id: int, name: str | None = None,
           foil_only: bool | None = None, exclusive: bool | None = None, tradable: bool | None = None,
           format: str | None = None, featured: str | None = None) -> sqlite3.Row:
    """Muda o nome e as opções. No deck, `format` é o formato ("normal" ou um de `Game.deck_formats`) e `featured` a
    carta especial dele (a do Coconut: uma carta do deck; "" tira a escolha)."""
    lst = get(con, user_id, list_id)
    sets = {}
    if format is not None:
        if lst["kind"] != "deck":
            raise ValueError("Só o deck tem formato.")
        g = games.get(lst["game"])
        if format not in ("normal", *g.deck_formats):
            raise ValueError(f"O {g.short} não tem o formato {format}.")
        sets["format"] = None if format == "normal" else format
        if format == "normal":
            sets["featured"] = None
    if featured is not None:
        if lst["kind"] != "deck":
            raise ValueError("Só o deck tem a carta especial.")
        if featured and featured not in members(con, lst):
            raise ValueError("A carta especial precisa estar no deck: ponha a carta nele antes.")
        sets["featured"] = featured or None
    if name is not None:
        sets["name"] = _name(name)
    if foil_only is not None and lst["kind"] == "colecao":
        sets["foil_only"] = int(foil_only)
    if exclusive is not None:
        sets["exclusive"] = int(exclusive)
    if tradable is not None:
        sets["tradable"] = int(tradable)
    if not sets:
        return lst
    with con:
        con.execute(f"UPDATE lists SET {', '.join(f'{k} = ?' for k in sets)}, updated_at = ? WHERE id = ?",
                    (*sets.values(), db.now(), list_id))
    return get(con, user_id, list_id)


def reorder(con: sqlite3.Connection, user_id: int, ids: list[int]) -> None:
    """A nova ordem das listas (as de um jogo): elas trocam de lugar entre si, e as dos outros jogos ficam onde estão."""
    mine = {r["id"]: r for r in of(con, user_id)}
    ids = list(dict.fromkeys(int(i) for i in ids))
    if not ids or any(i not in mine for i in ids):
        raise LookupError("Lista não encontrada.")
    slots = sorted((mine[i]["position"] or i) for i in ids)
    with con:
        con.executemany("UPDATE lists SET position = ? WHERE id = ?", list(zip(slots, ids)))


def delete(con: sqlite3.Connection, user_id: int, list_id: int) -> None:
    get(con, user_id, list_id)
    with con:
        con.execute("DELETE FROM lists WHERE id = ?", (list_id,))  # as cartas vão junto (ON DELETE CASCADE)


def catalog(con: sqlite3.Connection, game: str, flt: dict, ids=None) -> list[sqlite3.Row]:
    """As cartas do catálogo que o filtro pega (só entre `ids`, quando vem), das que mais valem para as que menos
    valem. O texto procura cada palavra no nome (em inglês ou português), no subtítulo e no texto da carta. As fichas
    só entram quando o filtro pede a raridade delas: completar um set é ter as cartas dele."""
    sql, args = "SELECT * FROM cards WHERE game = ?", [game]
    if TOKEN not in (flt.get("rarities") or []):
        sql += " AND rarity IS NOT ?"
        args.append(TOKEN)
    if ids is not None:
        ids = list(ids)
        if not ids:
            return []
        sql += f" AND id IN ({','.join('?' * len(ids))})"
        args += ids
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


def has_side(lst: sqlite3.Row) -> bool:
    """O deck de Magic tem duas listas: o deck e o sideboard. Os outros jogos e as coleções, só uma."""
    return lst["kind"] == "deck" and games.get(lst["game"]).sideboard


def members(con: sqlite3.Connection, lst: sqlite3.Row, side: bool = False) -> dict[str, int]:
    """As cartas da lista e quantas de cada: as dos filtros e as postas à mão, menos as tiradas à mão. Com `side`, as do
    sideboard do deck."""
    if side:
        return {r["card_id"]: r["qty"] for r in con.execute(
            "SELECT card_id, qty FROM list_side WHERE list_id = ? AND qty > 0", (lst["id"],))}
    out = dict.fromkeys(_matches(con, lst), 1)
    for r in con.execute("SELECT card_id, qty FROM list_cards WHERE list_id = ?", (lst["id"],)):
        out[r["card_id"]] = r["qty"]
    return {k: v for k, v in out.items() if v > 0}


def _write(con: sqlite3.Connection, list_id: int, card_id: str, qty: int, in_rule: bool, side: bool = False) -> None:
    """Grava a quantidade da carta (sem abrir transação): a linha à mão só existe quando difere do filtro."""
    if side:  # o sideboard não segue filtro: a carta está nele ou não
        if qty <= 0:
            con.execute("DELETE FROM list_side WHERE list_id = ? AND card_id = ?", (list_id, card_id))
        else:
            con.execute("INSERT INTO list_side(list_id, card_id, qty) VALUES (?, ?, ?)"
                        " ON CONFLICT(list_id, card_id) DO UPDATE SET qty = excluded.qty", (list_id, card_id, qty))
        return
    if qty == (1 if in_rule else 0):
        con.execute("DELETE FROM list_cards WHERE list_id = ? AND card_id = ?", (list_id, card_id))
    else:
        con.execute("INSERT INTO list_cards(list_id, card_id, qty) VALUES (?, ?, ?)"
                    " ON CONFLICT(list_id, card_id) DO UPDATE SET qty = excluded.qty", (list_id, card_id, qty))


def set_card(con: sqlite3.Connection, user_id: int, list_id: int, card_id: str, qty: int, side: bool = False) -> int:
    """Põe a carta na lista com `qty` cópias (0 tira). No deck, outra impressão da mesma carta soma na que já está
    lá. Com `side`, é no sideboard do deck de Magic. Devolve a quantidade que ficou."""
    lst = get(con, user_id, list_id)
    if side and not has_side(lst):
        raise ValueError("Só o deck de Magic tem sideboard.")
    card = db.card(con, card_id)
    if card is None:
        raise LookupError("Essa carta não está no catálogo.")
    if card["game"] != lst["game"]:
        raise ValueError("A carta tem de ser do mesmo jogo da lista.")
    if not 0 <= qty <= (99 if lst["kind"] == "deck" else 1):
        raise ValueError("No deck, de 0 a 99 cópias de cada carta." if lst["kind"] == "deck" else "Na coleção, a carta entra uma vez.")
    if lst["kind"] == "deck":  # a mesma carta noutra impressão: vale a que já está no deck
        same = [cid for cid in members(con, lst, side) if cid != card_id and (c := db.card(con, cid)) and _key(c) == _key(card)]
        if same:
            card_id = same[0]
    with con:
        _write(con, list_id, card_id, qty, not side and card_id in _matches(con, lst), side)
        con.execute("UPDATE lists SET updated_at = ? WHERE id = ?", (db.now(), list_id))
    return qty


def _cards(con: sqlite3.Connection, ids) -> dict[str, sqlite3.Row]:
    ids, out = list(dict.fromkeys(ids)), {}
    for i in range(0, len(ids), 500):
        part = ids[i:i + 500]
        out.update({r["id"]: r for r in con.execute(f"SELECT * FROM cards WHERE id IN ({','.join('?' * len(part))})", part)})
    return out


def add_cards(con: sqlite3.Connection, user_id: int, list_id: int, items: list[tuple[str, int]], side: bool = False) -> int:
    """Um bloco de cartas na lista, de uma vez: no deck, cada carta soma as cópias na que já está lá (outra impressão
    da mesma carta conta como ela); na coleção, a carta entra uma vez. Devolve quantas cartas entraram (no deck, as
    cópias)."""
    lst = get(con, user_id, list_id)
    if side and not has_side(lst):
        raise ValueError("Só o deck de Magic tem sideboard.")
    deck = lst["kind"] == "deck"
    current, in_rule = members(con, lst, side), set() if side else set(_matches(con, lst))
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
            _write(con, list_id, cid, qty, cid in in_rule, side)
        con.execute("UPDATE lists SET updated_at = ? WHERE id = ?", (db.now(), list_id))
    return added


LINE = re.compile(r"^\s*(\d+)\s*[xX×]?\s+(.+?)\s*$")


def _find(con: sqlite3.Connection, game: str, text: str) -> sqlite3.Row | None:
    """A carta de uma linha da lista ("Jafar - Wicked Sorcerer", "Lightning Bolt"): a impressão mais comum (a de
    raridade mais baixa, do set mais antigo)."""
    text = re.sub(r"\s*\((\w+)\)\s*\w*$", "", text)  # o "(SET) 123" do fim, como o Magic exporta
    name, _, version = (p.strip() for p in text.partition(" - "))
    rows = con.execute("SELECT * FROM cards WHERE game = ? AND (name = ? COLLATE NOCASE OR name_pt = ? COLLATE NOCASE)"
                       " AND COALESCE(version, '') = ? COLLATE NOCASE AND rarity IS NOT ?",
                       (game, name, name, version, TOKEN)).fetchall()
    if not rows and version:  # o nome inteiro, quando o próprio nome tem " - "
        rows = con.execute("SELECT * FROM cards WHERE game = ? AND name = ? COLLATE NOCASE AND rarity IS NOT ?",
                           (game, text, TOKEN)).fetchall()
    g = games.get(game)
    return min(rows, key=lambda r: (g.rarity_rank(r["rarity"]) if g.rarity_rank(r["rarity"]) >= 0 else 99,
                                    r["set_code"], r["sort_number"] or 0), default=None)


SIDE = re.compile(r"(side\s*board|maybe\s*board|maybe|considering)\s*:?", re.I)  # o que não entra no deck
HEADER = re.compile(r"(main\s*board|main|deck|commanders?|companion)\s*:?|[^\d].*:", re.I)  # os títulos das seções


@dataclass
class Pasted:
    """O que uma lista colada trouxe: as cartas do deck, as do sideboard, as linhas que não foram reconhecidas e as
    linhas do sideboard como vieram (para avisar, quando o deck não tem sideboard)."""

    items: list[tuple[str, int]] = field(default_factory=list)
    side: list[tuple[str, int]] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)
    side_lines: list[str] = field(default_factory=list)


def read_text(con: sqlite3.Connection, game: str, text: str) -> Pasted:
    """Uma lista em texto, uma carta por linha ("4 Jafar - Wicked Sorcerer", como os sites de deck exportam). A seção
    "SIDEBOARD:" (ou "Maybeboard") vai até a linha em branco, e o que vem depois dela, como o comandante que alguns
    sites põem no fim, volta para o deck."""
    out = Pasted()
    side = False
    for line in text.splitlines():
        if not line.strip():
            side = False
            continue
        if line.strip().startswith(("#", "//")):
            continue
        head = line.strip()
        if SIDE.fullmatch(head):
            side = True
            continue
        if HEADER.fullmatch(head):  # "Deck", "Commander:", "Mainboard": só o título da seção
            side = False
            continue
        m = LINE.match(line)
        qty, what = (int(m.group(1)), m.group(2)) if m else (1, head)
        card = _find(con, game, what)
        if side:
            out.side_lines.append(head)
        if card is None or qty < 1:
            out.unknown.append(head)
        else:
            (out.side if side else out.items).append((card["id"], qty))
    return out


def import_text(con: sqlite3.Connection, user_id: int, list_id: int, text: str) -> tuple[int, list[str], list[str]]:
    """Cola uma lista em texto, somando ao que já está na lista: o deck vai para o deck e o sideboard para o sideboard
    (no deck de Magic). Devolve quantas cartas entraram, as linhas que não foram reconhecidas e as do sideboard que
    ficaram de fora (a lista não tem sideboard)."""
    lst = get(con, user_id, list_id)
    pasted = read_text(con, lst["game"], text)
    added = add_cards(con, user_id, list_id, pasted.items)
    if has_side(lst):
        return added + add_cards(con, user_id, list_id, pasted.side, side=True), pasted.unknown, []
    return added, pasted.unknown, pasted.side_lines


FILTER_SHOW = ("all", "in", "out")  # todas as cartas, só as da lista, só as de fora
FILTER_HAVE = ("all", "have", "missing")  # tenho (na lista: completa; fora: na coleção) ou falta


def _owned(con: sqlite3.Connection, lst: sqlite3.Row) -> tuple[dict, dict]:
    """As cópias do dono da lista, por carta e por nome (no acabamento que a lista pede)."""
    by_card, by_name = defaultdict(int), defaultdict(int)
    for c in con.execute("SELECT c.card_id, c.foil, k.game, k.name, k.version FROM collection c JOIN cards k ON k.id = c.card_id"
                         " WHERE c.user_id = ? AND k.game = ?", (lst["user_id"], lst["game"])):
        if lst["foil_only"] and not c["foil"]:
            continue
        by_card[c["card_id"]] += 1
        by_name[_key(c)] += 1
    return by_card, by_name


def _status(con: sqlite3.Connection, lst: sqlite3.Row, flt: dict | None, text: str | None, show: str, have: str,
            qty: int, lplan: Plan | None = None, side: bool = False) -> tuple[list[dict], list[str], dict[str, sqlite3.Row], list[str]]:
    """As cartas que o filtro (ou a lista colada) pega, cada uma com a situação dela na lista: `member` (a carta da
    lista que ela é: ela mesma, ou no deck outra impressão do mesmo nome), `qty` (as cópias pedidas, ou as que
    entrariam), `have` (as que completam a lista) e `own` (as que a coleção tem)."""
    if show not in FILTER_SHOW or have not in FILTER_HAVE:
        raise ValueError("Filtro de lista desconhecido.")
    deck = lst["kind"] == "deck"
    qty = qty if deck else 1  # na coleção, a carta entra uma vez
    current = members(con, lst, side)
    if text is not None and text.strip():
        pasted = read_text(con, lst["game"], text)
        # a lista colada: o deck traz as do deck; no sideboard, as dele (ou todas, quando a lista não tem a seção)
        found = (pasted.side or pasted.items) if side else pasted.items
        unknown, ignored = pasted.unknown, ([] if side else pasted.side_lines)  # o aviso do sideboard, na página do deck
        rows = _cards(con, [cid for cid, _ in found])
        items = [(rows[cid], n if deck else 1) for cid, n in found if cid in rows]
    else:
        flt = clean_filter(lst["game"], flt)
        unknown, ignored = [], []
        rows_ = catalog(con, lst["game"], flt, ids=current if show == "in" else None)
        items = [(r, qty) for r in rows_]
    names = {}
    if deck:
        mrows = _cards(con, current)
        names = {_key(mrows[cid]): cid for cid in current if cid in mrows}
    lplan = plan(con, lst["user_id"]) if lplan is None else lplan
    got = (lplan.have_side if side else lplan.have).get(lst["id"], {})
    lent = (lplan.busy_side if side else lplan.busy).get(lst["id"], {})
    by_card, by_name = _owned(con, lst)
    out, seen = [], set()
    for r, n in items:
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        member = r["id"] if r["id"] in current else names.get(_key(r)) if deck else None
        if (show == "in") != bool(member) and show != "all":
            continue
        if show == "in" and member != r["id"]:  # no deck, a lista mostra a impressão que está nela
            continue
        own = by_name.get(_key(r), 0) if deck else by_card.get(r["id"], 0)
        x = {"card": r["id"], "member": member, "qty": current[member] if member else n,
             "have": got.get(member, 0) if member else 0, "own": own,
             "busy": sum(lent.get(member, {}).values()) if member else 0, "busy_in": sorted(lent.get(member, {})) if member else []}
        ok = x["have"] >= x["qty"] if member else own > 0
        if have != "all" and (have == "have") != ok:
            continue
        out.append(x)
    return out, unknown, {r["id"]: r for r, _ in items}, ignored


def _whole_catalog(game: str, flt: dict | None, text: str | None, show: str, have: str) -> bool:
    """O catálogo inteiro, sem filtro nenhum: a página não mostra (são milhares de cartas) e pede um filtro antes."""
    return show != "in" and have == "all" and not (text and text.strip()) and not clean_filter(game, flt)


def browse(con: sqlite3.Connection, lst: sqlite3.Row, flt: dict | None = None, text: str | None = None, show: str = "all",
           have: str = "all", sort: str = "value", qty: int = 1, offset: int = 0, limit: int = 240, side: bool = False,
           both: bool = False) -> dict:
    """A página da lista: as cartas do filtro com a situação de cada uma, quantas o "Adicionar todas" e o "Remover
    todas" pegariam (e quanto valem) e as linhas da lista colada que não foram reconhecidas. Fora de "Na lista", sem
    filtro nenhum, volta vazia com `need_filter`. No deck de Magic, `both` mostra o deck e o sideboard juntos (a página
    de adicionar): cada carta traz a situação nas duas listas, e `add` e `add_side` dizem o que cada botão põe."""
    if _whole_catalog(lst["game"], flt, text, show, have):
        clean_filter(lst["game"], flt)
        return {"count": 0, "add": 0, "remove": 0, "add_usd": 0, "usd": 0, "items": [], "unknown": [], "ignored": [], "rows": {},
                "need_filter": True}
    if (side or both) and not has_side(lst):
        raise ValueError("Só o deck de Magic tem sideboard.")
    if both:
        return _browse_both(con, lst, flt, text, show, have, sort, qty, offset, limit)
    items, unknown, rows, ignored = _status(con, lst, flt, text, show, have, qty, side=side)
    if sort == "name":
        items.sort(key=lambda x: (rows[x["card"]]["name"].casefold(), (rows[x["card"]]["version"] or "").casefold()))
    elif sort == "number":
        items.sort(key=lambda x: (rows[x["card"]]["set_code"], rows[x["card"]]["sort_number"] or 0))
    price = lambda x: db.price_usd(rows[x["card"]], bool(lst["foil_only"])) or 0  # noqa: E731
    adds = [x for x in items if not x["member"]]
    rems = [x for x in items if x["member"]]
    return {"count": len(items), "add": len(adds), "remove": len(rems),
            "add_usd": sum(price(x) * x["qty"] for x in adds), "usd": sum(price(x) * x["qty"] for x in items),
            "items": items[offset:offset + limit], "unknown": unknown, "ignored": ignored,
            "rows": {x["card"]: rows[x["card"]] for x in items[offset:offset + limit]}}


def _browse_both(con: sqlite3.Connection, lst: sqlite3.Row, flt: dict | None, text: str | None, show: str, have: str,
                 sort: str, qty: int, offset: int, limit: int) -> dict:
    """A página de adicionar do deck de Magic: as cartas com a situação no deck e no sideboard. Numa lista colada com
    "SIDEBOARD:", cada carta vem da seção dela (`board`) e cada botão põe só a sua; sem a seção, os dois botões põem
    todas."""
    lplan = plan(con, lst["user_id"])
    main, unknown, rows_a, _ = _status(con, lst, flt, text, show, have, qty, lplan, side=False)
    side, _, rows_b, _ = _status(con, lst, flt, text, show, have, qty, lplan, side=True)
    rows = {**rows_b, **rows_a}
    by_main, by_side = {x["card"]: x for x in main}, {x["card"]: x for x in side}
    sections = bool(text and text.strip() and read_text(con, lst["game"], text).side)  # a lista colada tem a seção do side
    items = []
    for cid in [*by_main, *(c for c in by_side if c not in by_main)]:
        m, s = by_main.get(cid), by_side.get(cid)
        base = m or s
        items.append({"card": cid, "own": base["own"], "board": ("main" if not s else "side" if not m else None) if sections else None,
                      "member": m["member"] if m else None, "qty": m["qty"] if m else 0, "have": m["have"] if m else 0,
                      "smember": s["member"] if s else None, "sqty": s["qty"] if s else 0, "shave": s["have"] if s else 0,
                      "busy": m["busy"] if m else 0, "busy_in": m["busy_in"] if m else [],
                      "sbusy": s["busy"] if s else 0, "sbusy_in": s["busy_in"] if s else [],
                      "in_main": m is not None, "in_side": s is not None})
    if sort == "name":
        items.sort(key=lambda x: (rows[x["card"]]["name"].casefold(), (rows[x["card"]]["version"] or "").casefold()))
    elif sort == "number":
        items.sort(key=lambda x: (rows[x["card"]]["set_code"], rows[x["card"]]["sort_number"] or 0))
    price = lambda x: db.price_usd(rows[x["card"]], False) or 0  # noqa: E731
    adds = [x for x in items if x["in_main"] and not x["member"]]
    adds_side = [x for x in items if x["in_side"] and not x["smember"]]
    return {"count": len(items), "add": len(adds), "add_side": len(adds_side),
            "remove": sum(1 for x in items if x["member"]), "remove_side": sum(1 for x in items if x["smember"]),
            "in_list": sum(1 for x in items if x["member"] or x["smember"]),
            "add_usd": sum(price(x) * x["qty"] for x in adds) + sum(price(x) * x["sqty"] for x in adds_side),
            "usd": sum(price(x) * (x["qty"] or x["sqty"]) for x in items),
            "items": items[offset:offset + limit], "unknown": unknown, "ignored": [], "both": True,
            "rows": {x["card"]: rows[x["card"]] for x in items[offset:offset + limit]}}


def bulk(con: sqlite3.Connection, user_id: int, list_id: int, action: str, flt: dict | None = None,
         text: str | None = None, show: str = "all", have: str = "all", qty: int = 1, side: bool = False) -> int:
    """"Adicionar todas" ou "Remover todas": as cartas que a página mostra com esse filtro. Devolve quantas cartas
    entraram ou saíram (no deck, as cópias que entraram)."""
    lst = get(con, user_id, list_id)
    if action not in ("add", "remove"):
        raise ValueError("Adicionar ou remover.")
    if side and not has_side(lst):
        raise ValueError("Só o deck de Magic tem sideboard.")
    clean = clean_filter(lst["game"], flt)
    by_filter = not (text and text.strip()) and have == "all"
    if _whole_catalog(lst["game"], flt, text, show, have):
        raise ValueError("Escolha pelo menos um filtro (busca, set, raridade, cor, tenho/falta ou uma lista colada).")
    if action == "add":
        items, _, _, _ = _status(con, lst, flt, text, show, have, qty, side=side)
        fresh = [(x["card"], x["qty"]) for x in items if not x["member"]]
        if len(fresh) > MAX_BULK:
            raise ValueError(f"São {len(fresh)} cartas: filtre mais (até {MAX_BULK} de uma vez).")
        return add_cards(con, user_id, list_id, fresh, side)
    if by_filter and not clean and show == "in":  # "Na lista", sem filtro nenhum: a lista fica vazia
        n = len(members(con, lst, side))
        with con:
            con.execute(f"DELETE FROM {'list_side' if side else 'list_cards'} WHERE list_id = ?", (list_id,))
            con.execute("UPDATE lists SET rule = NULL, updated_at = ? WHERE id = ?", (db.now(), list_id))
        return n
    items, _, _, _ = _status(con, lst, flt, text, show, have, qty, side=side)
    gone = list(dict.fromkeys(x["member"] for x in items if x["member"]))
    in_rule = set() if side else set(_matches(con, lst))
    with con:
        for cid in gone:
            _write(con, list_id, cid, 0, cid in in_rule, side)
        con.execute("UPDATE lists SET updated_at = ? WHERE id = ?", (db.now(), list_id))
    return len(gone)


def plan(con: sqlite3.Connection, user_id: int, lists: list[sqlite3.Row] | None = None, exclude_run: int | None = None) -> Plan:
    """Quais cópias completam cada lista da conta. As exclusivas vêm primeiro, na ordem das listas, e cada cópia que
    uma delas pega é só dela. Depois as compartilhadas dividem o que sobrou: a mesma cópia serve a todas. Cada carta
    da lista pega as cópias dela (a carta exata na coleção, o nome no deck) nesta ordem: a que o dono pôs nela no
    exemplar (`copy_lists`), as não liberadas, as que já contam noutra lista compartilhada e as mais antigas; a que o dono
    pôs só em outra lista vem por último, e a que ele tirou desta nunca entra. As liberadas contam no progresso, mas não
    ficam reservadas.
    Com `exclude_run`, a coleção é a de antes daquela pipeline (sem as cópias dela)."""
    lists = of(con, user_id) if lists is None else lists
    out = Plan()
    if not lists:
        return out
    copies = con.execute("SELECT c.id, c.card_id, c.foil, c.tradable, k.game, k.name, k.version FROM collection c"
                         " JOIN cards k ON k.id = c.card_id WHERE c.user_id = ? AND (c.run_id IS NULL OR c.run_id IS NOT ?)"
                         " ORDER BY c.id", (user_id, exclude_run)).fetchall()
    pins = {(r[0], r[1]): r[2] for r in con.execute(
        "SELECT p.collection_id, p.list_id, p.pin FROM copy_lists p JOIN collection c ON c.id = p.collection_id"
        " WHERE c.user_id = ?", (user_id,))}
    pinned = {cid for (cid, _), p in pins.items() if p}  # as cópias que o dono pôs em alguma lista
    by_card, by_name = defaultdict(list), defaultdict(list)
    for c in copies:
        by_card[c["card_id"]].append(c)
        by_name[_key(c)].append(c)
    names: dict[str, tuple] = {}
    claimed: dict[int, int] = {}  # as cópias das listas exclusivas → a lista que ficou com cada uma
    order = sorted(lists, key=lambda lst: (not lst["exclusive"], lst["position"] or lst["id"], lst["id"]))
    for lst in order:
        boards = [(False, members(con, lst))] + ([(True, members(con, lst, True))] if has_side(lst) else [])
        out.have[lst["id"]] = {}
        taken: set[int] = set()  # as cópias que o deck desta lista já pegou: o sideboard pega outras
        if lst["kind"] == "deck":
            missing = [cid for _, want in boards for cid in want if cid not in names]
            for i in range(0, len(missing), 500):
                part = missing[i:i + 500]
                for r in con.execute(f"SELECT id, game, name, version FROM cards WHERE id IN ({','.join('?' * len(part))})", part):
                    names[r["id"]] = _key(r)
        for side, want in boards:
            have = out.have_side.setdefault(lst["id"], {}) if side else out.have[lst["id"]]
            for card_id, qty in want.items():
                pool = by_name.get(names.get(card_id), []) if lst["kind"] == "deck" else by_card.get(card_id, [])
                pool = [c for c in pool if c["id"] not in taken and (c["foil"] or not lst["foil_only"])
                        and pins.get((c["id"], lst["id"])) != 0]  # o dono tirou este exemplar desta lista
                theirs = [c for c in pool if claimed.get(c["id"], lst["id"]) != lst["id"]]  # já são de outra lista exclusiva
                pool = [c for c in pool if c["id"] not in claimed]
                pin = lambda c: 0 if pins.get((c["id"], lst["id"])) else 2 if c["id"] in pinned else 1  # noqa: E731
                chosen = sorted(pool, key=lambda c: (pin(c), bool(c["tradable"]), c["id"] not in out.used, c["id"]))[:qty]
                have[card_id] = len(chosen)
                if theirs and len(chosen) < qty:  # falta cópia para esta lista, mas o dono a tem: está noutra lista
                    counts = Counter(claimed[c["id"]] for c in theirs[: qty - len(chosen)])
                    (out.busy_side if side else out.busy).setdefault(lst["id"], {})[card_id] = dict(counts)
                for c in chosen:
                    out.used.add(c["id"])
                    if lst["id"] not in out.placed.setdefault(c["id"], []):
                        out.placed[c["id"]].append(lst["id"])
                    if side:
                        out.placed_side.add((c["id"], lst["id"]))
                    taken.add(c["id"])
                    if lst["exclusive"]:
                        claimed[c["id"]] = lst["id"]
                    if not c["tradable"] and not lst["tradable"]:  # a cópia liberada ou a lista liberada não reservam
                        out.reserved.setdefault(c["id"], []).append(lst["id"])
    return out


def reserved(con: sqlite3.Connection, user_id: int) -> dict[int, list[int]]:
    """As cópias da conta que não entram em negociação, e as listas que cada uma completa."""
    return plan(con, user_id).reserved


def place(con: sqlite3.Connection, user_id: int, copy_id: int, list_id: int, inside: bool) -> None:
    """O dono diz, no exemplar, se ele fica na lista. Dentro: a lista pega este antes dos outros; sem a carta, ela entra
    na lista, e no deck cheio ganha mais uma cópia (na coleção a completar, este toma o lugar do outro). Uma lista
    exclusiva fica sozinha com o exemplar: pôr numa exclusiva tira das outras, e pôr noutra tira da exclusiva em que ele
    estava (vale o último toque). Fora: a lista nunca pega este, e continua pedindo a carta (fica com outro exemplar, se
    houver, ou falta)."""
    row = con.execute("SELECT c.id, c.card_id, k.game FROM collection c JOIN cards k ON k.id = c.card_id"
                      " WHERE c.id = ? AND c.user_id = ?", (copy_id, user_id)).fetchone()
    if row is None:
        raise LookupError("Esse exemplar não está na sua coleção.")
    lst = get(con, user_id, list_id)
    if lst["game"] != row["game"]:
        raise ValueError("A lista é de outro jogo.")
    want = members(con, lst)
    card = db.card(con, row["card_id"])
    member = row["card_id"] if row["card_id"] in want else next(
        (cid for cid in want if lst["kind"] == "deck" and (c := db.card(con, cid)) and _key(c) == _key(card)), None)
    before = plan(con, user_id) if inside else None
    leave = []
    if inside:  # a exclusiva fica sozinha com o exemplar
        excl = {r["id"]: bool(r["exclusive"]) for r in of(con, user_id, lst["game"])}
        leave = [lid for lid in before.placed.get(copy_id, []) if lid != list_id and (excl.get(lid) or lst["exclusive"])]
    with con:
        con.execute("INSERT INTO copy_lists(collection_id, list_id, pin) VALUES (?, ?, ?)"
                    " ON CONFLICT(collection_id, list_id) DO UPDATE SET pin = excluded.pin", (copy_id, list_id, int(inside)))
        con.executemany("INSERT INTO copy_lists(collection_id, list_id, pin) VALUES (?, ?, 0)"
                        " ON CONFLICT(collection_id, list_id) DO UPDATE SET pin = 0", [(copy_id, lid) for lid in leave])
    if not inside:
        return
    if member is None:
        set_card(con, user_id, list_id, row["card_id"], 1)
    elif lst["kind"] == "deck" and list_id not in before.placed.get(copy_id, []) and before.have[list_id].get(member, 0) >= want[member]:
        set_card(con, user_id, list_id, member, want[member] + 1)  # o deck estava cheio: mais uma cópia, a deste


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
    rules, fmt = deck_rules(lst), deck_format(lst)
    who = f"o {fmt['name']}" if fmt else f"o {g.short}"
    cards = {r["id"]: r for r in con.execute(
        f"SELECT * FROM cards WHERE id IN ({','.join('?' * len(want))})", list(want))}
    total = sum(want.values())
    out = []
    if rules.get("exact") and total != rules["size"]:
        out.append(f"O deck tem {total} cartas: {who} pede exatamente {rules['size']}.")
    elif total < rules["size"]:
        out.append(f"O deck tem {total} {'carta' if total == 1 else 'cartas'}: o mínimo é {rules['size']}.")
    special = featured(lst)
    if fmt and fmt.get("featured_copies") and not special:
        out.append(f"Escolha a carta do {fmt['name']} em “Editar a lista”.")
    free = rules.get("unlimited")
    for cid, n in want.items():
        c = cards.get(cid)
        top = rules.get("featured_copies", rules["copies"]) if cid == special else rules["copies"]
        if c is not None and n > top and not (free and free in (c["type"] or "")):
            where = f" no {fmt['name']}" if fmt else ""
            out.append(f"{db.display_name(c)}: {n} {'cópia' if n == 1 else 'cópias'} (o máximo é {top}{where}).")
    if rules.get("colors"):
        colors = sorted({i for c in cards.values() for i in (c["ink"] or "").split("/") if i})
        if len(colors) > rules["colors"]:
            labels = ", ".join(g.colors.get(i, (i,))[0] for i in colors)
            out.append(f"{len(colors)} {g.color_label.lower()}s ({labels}): o máximo é {rules['colors']}.")
    return out


def _board(lst: sqlite3.Row, want: dict[str, int], have: dict[str, int], price, busy: dict[str, dict[int, int]] | None = None) -> dict:
    """Uma das listas do deck (o deck ou o sideboard): as cartas, quantas tem e quanto custa completar. `busy` é o que
    a lista pede e o dono tem, mas está reservado por outra lista (carta → {lista: cópias})."""
    busy = busy or {}
    cards = [{"card": cid, "qty": qty, "have": have.get(cid, 0), "busy": sum(busy.get(cid, {}).values()), "busy_in": sorted(busy.get(cid, {}))}
             for cid, qty in want.items()]
    return {"total": sum(want.values()), "have": sum(x["have"] for x in cards), "busy": sum(x["busy"] for x in cards),
            "missing_usd": sum((price(x["card"]) or 0) * (x["qty"] - x["have"]) for x in cards), "cards": cards}


def summary(con: sqlite3.Connection, lst: sqlite3.Row, have: dict[str, int], prices: dict[str, sqlite3.Row],
            have_side: dict[str, int] | None = None, busy: dict[str, dict[int, int]] | None = None,
            busy_side: dict[str, dict[int, int]] | None = None) -> dict:
    """A lista para a página: as cartas (quantas pede e quantas tem), o progresso e quanto custa completar hoje. No deck
    de Magic, o sideboard vem à parte (`side`), e `missing_usd` soma as duas listas. `busy` conta as cartas que o dono tem
    mas estão reservadas por outra lista exclusiva (`busy_in` diz quais listas: id, nome e cópias)."""
    want = members(con, lst)
    price = lambda cid: db.price_usd(prices[cid], bool(lst["foil_only"])) if cid in prices else None  # noqa: E731
    main = _board(lst, want, have, price, busy)
    cards = main["cards"]
    owned = sorted((x for x in cards if x["have"]), key=lambda x: -(price(x["card"]) or 0))
    side = _board(lst, members(con, lst, True), have_side or {}, price, busy_side) if has_side(lst) else None
    by_list: Counter = Counter()
    for table in (busy or {}, busy_side or {}):
        for counts in table.values():
            by_list.update(counts)
    names = {r["id"]: r["name"] for r in con.execute(
        f"SELECT id, name FROM lists WHERE id IN ({','.join('?' * len(by_list))})", list(by_list))} if by_list else {}
    return {
        "id": lst["id"], "name": lst["name"], "kind": lst["kind"], "game": lst["game"],
        "foil_only": bool(lst["foil_only"]), "exclusive": bool(lst["exclusive"]), "tradable": bool(lst["tradable"]), "updated_at": lst["updated_at"],
        "format": lst["format"] or "normal", "featured": featured(lst),
        "total": main["total"], "have": main["have"], "busy": main["busy"],
        "busy_in": [{"id": i, "name": names.get(i, "?"), "n": n} for i, n in by_list.most_common()],
        "missing_usd": main["missing_usd"] + (side["missing_usd"] if side else 0),
        "cover": [x["card"] for x in (owned or sorted(cards, key=lambda x: -(price(x["card"]) or 0)))[:3]],
        "cards": cards, "warnings": warnings(con, lst, want),
        "has_side": side is not None, **({"side": side} if side else {}),
    }


def missing(con: sqlite3.Connection, lst: sqlite3.Row, have: dict[str, int], have_side: dict[str, int] | None = None) -> dict[str, int]:
    """O que falta na lista (no deck de Magic, o deck e o sideboard juntos): quantas cópias de cada carta."""
    out = {cid: qty - have.get(cid, 0) for cid, qty in members(con, lst).items() if qty > have.get(cid, 0)}
    if has_side(lst):
        lack = {cid: qty - (have_side or {}).get(cid, 0) for cid, qty in members(con, lst, True).items() if qty > (have_side or {}).get(cid, 0)}
        rows = _cards(con, [*out, *lack])
        by_key = {_key(rows[cid]): cid for cid in out if cid in rows}  # a mesma carta numa impressão só
        for cid, n in lack.items():
            target = by_key.get(_key(rows[cid]), cid) if cid in rows else cid
            out[target] = out.get(target, 0) + n
    return out


def offers(con: sqlite3.Connection, lst: sqlite3.Row, people: list[int]) -> list[dict]:
    """Quem tem as cartas que faltam na lista, entre `people`: as cópias livres de cada um (fora das listas dele, ou
    liberadas), até o que falta de cada carta. A carta exata na coleção (no acabamento pedido), o nome no deck."""
    got = plan(con, lst["user_id"])
    lack = missing(con, lst, got.have.get(lst["id"], {}), got.have_side.get(lst["id"], {}))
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


def _run_hits(con: sqlite3.Connection, user_id: int, game: str, run_id: int, cards: list[dict]) -> list[list[tuple[int, bool, str]]]:
    """Para cada carta de uma abertura (na ordem do vídeo), as listas do dono em que ela é nova, cada uma com o lado
    (False: o deck ou a coleção; True: o sideboard) e a carta da lista que ela completa: faz parte da lista e a coleção de antes da pipeline ainda não tinha
    as cópias que a lista pede. A carta que entra numa lista exclusiva é só dela; as compartilhadas dividem a mesma
    cópia. Cada carta que conta já vale para as seguintes (duas iguais, num deck de uma só, marcam a primeira)."""
    ls = of(con, user_id, game)
    if not ls or not cards:
        return [[] for _ in cards]
    base = plan(con, user_id, ls, exclude_run=run_id)
    order = sorted(ls, key=lambda lst: (not lst["exclusive"], lst["position"] or lst["id"], lst["id"]))
    rows = _cards(con, [c["card_id"] for c in cards])
    state = []  # por lista: as duas listas (deck e sideboard) com o que cada carta pede e o que a coleção já tinha
    for lst in order:
        boards = []
        for side in ([False, True] if has_side(lst) else [False]):
            want = members(con, lst, side)
            have = dict((base.have_side if side else base.have).get(lst["id"], {}))
            keys = {}
            if lst["kind"] == "deck":
                keys = {_key(r): cid for cid, r in _cards(con, want).items()}
            boards.append((side, want, have, keys))
        state.append((lst, boards))
    out = []
    for c in cards:
        row, hit = rows.get(c["card_id"]), []
        for lst, boards in state:
            if row is None or (lst["foil_only"] and not c.get("foil")):
                continue
            for side, want, have, keys in boards:
                mid = keys.get(_key(row)) if lst["kind"] == "deck" else (c["card_id"] if c["card_id"] in want else None)
                if mid is not None and have.get(mid, 0) < want[mid]:
                    have[mid] = have.get(mid, 0) + 1
                    hit.append((lst["id"], side, mid))
                    break
            if hit and hit[-1][0] == lst["id"] and lst["exclusive"]:
                break  # a cópia ficou com a lista exclusiva
        out.append(hit)
    return out


def run_marks(con: sqlite3.Connection, user_id: int, game: str, run_id: int, cards: list[dict]) -> list[list[int]]:
    """As listas em que cada carta da abertura é nova (só os ids; veja `_run_hits`)."""
    return [[i for i, _, _ in hit] for hit in _run_hits(con, user_id, game, run_id, cards)]


def cover_of(con: sqlite3.Connection, lst: sqlite3.Row, have: dict[str, int]) -> list[str]:
    """As três cartas que ilustram a lista (o leque dela): as que a coleção tem e mais valem; sem nenhuma, as que mais
    valem. É a mesma conta da página da lista."""
    want = members(con, lst)
    rows = _cards(con, want)
    price = lambda cid: db.price_usd(rows[cid], bool(lst["foil_only"])) or 0 if cid in rows else 0  # noqa: E731
    owned = sorted((c for c in want if have.get(c)), key=lambda c: -price(c))
    return (owned or sorted(want, key=lambda c: -price(c)))[:3]


def run_progress(con: sqlite3.Connection, user_id: int, game: str, run_id: int, cards: list[dict],
                 finals: list[list[int]] | None = None) -> list[list[dict]]:
    """A evolução das listas ao longo da abertura, para o vídeo: para cada carta, em cada lista marcada (`finals`: as da
    pessoa; sem elas, as automáticas), quantas cartas a lista tinha antes e depois dela, o total da lista, quanto falta
    para completar (em US$, antes e depois) e as cartas do leque dela. O ponto de partida é a coleção de antes da
    pipeline."""
    hits = _run_hits(con, user_id, game, run_id, cards)
    finals = [[h[0] for h in hit] for hit in hits] if finals is None else finals
    ls = {lst["id"]: lst for lst in of(con, user_id, game)}
    base = plan(con, user_id, list(ls.values()), exclude_run=run_id)
    now = plan(con, user_id, list(ls.values()))  # a coleção com a pipeline: o leque das cartas que a lista tem
    prog: dict[tuple[int, bool], int] = {}
    total: dict[tuple[int, bool], int] = {}
    missing: dict[tuple[int, bool], float] = {}
    cover: dict[int, list[str]] = {}
    out = []
    for hit, fin in zip(hits, finals):
        where = {lid: (side, mid) for lid, side, mid in hit}
        row = []
        for lid in fin:
            lst = ls.get(lid)
            if lst is None:
                continue
            side, mid = where.get(lid, (False, None))
            side = bool(side) and has_side(lst)
            key = (lid, side)
            if key not in total:
                want = members(con, lst, side)
                have = (base.have_side if side else base.have).get(lid, {})
                prices = _cards(con, want)
                price = lambda cid: db.price_usd(prices[cid], bool(lst["foil_only"])) or 0 if cid in prices else 0  # noqa: E731
                total[key] = sum(want.values())
                prog[key] = sum(have.values())
                missing[key] = sum(max(0, n - have.get(cid, 0)) * price(cid) for cid, n in want.items())
                cover[lid] = cover_of(con, lst, now.have.get(lid, {}))
            if not total[key]:
                continue
            before, gone = prog[key], missing[key]
            prog[key] = min(total[key], before + 1)
            if mid is not None:  # a carta completa uma cópia de `mid`: o que falta desce o preço dela
                c = _cards(con, [mid]).get(mid)
                missing[key] = max(0.0, gone - ((db.price_usd(c, bool(lst["foil_only"])) or 0) if c else 0))
            row.append({"list": lid, "name": lst["name"] + (" · side" if side else ""), "before": before,
                        "after": prog[key], "total": total[key], "missing_before": gone, "missing_after": missing[key],
                        "cover": cover[lid]})
        out.append(row)
    return out


def check_run_lists(con: sqlite3.Connection, user_id: int, game: str, ids) -> list[int]:
    """As listas em que uma pipeline de cadastro põe as cartas: do dono e do jogo da pipeline. Uma lista exclusiva fica
    sozinha (a cópia dela não conta em outra); várias, só compartilhadas."""
    ids = list(dict.fromkeys(int(i) for i in ids or []))
    rows = [get(con, user_id, i) for i in ids]
    if any(r["game"] != game for r in rows):
        raise ValueError("A lista tem de ser do mesmo jogo da pipeline.")
    if len(rows) > 1 and any(r["exclusive"] for r in rows):
        raise ValueError("Uma lista exclusiva fica sozinha na pipeline: escolha só ela, ou só listas compartilhadas.")
    return ids


def revert_run(con: sqlite3.Connection, run_id: int) -> None:
    """Tira de cada lista o que a pipeline pôs nela: a lista volta a ser como era (a carta que já estava lá fica)."""
    rows = con.execute("SELECT * FROM run_lists WHERE run_id = ?", (run_id,)).fetchall()
    with con:
        for r in rows:
            lst = con.execute("SELECT * FROM lists WHERE id = ?", (r["list_id"],)).fetchone()
            if lst is None:
                continue
            left = members(con, lst).get(r["card_id"], 0) - r["qty"]
            _write(con, lst["id"], r["card_id"], max(0, left), False)
            con.execute("UPDATE lists SET updated_at = ? WHERE id = ?", (db.now(), lst["id"]))
        con.execute("DELETE FROM run_lists WHERE run_id = ?", (run_id,))


def apply_run(con: sqlite3.Connection, run_id: int, cards: list[dict]) -> dict[int, int]:
    """Põe as cartas da pipeline nas listas escolhidas (`options.lists`): na coleção a carta entra uma vez, no deck cada
    cópia soma (no deck de Magic, no deck e não no sideboard). Primeiro devolve o que a mesma pipeline já tinha posto,
    então reprocessar não soma de novo. Guarda o que entrou de fato. Devolve, por lista, quantas cartas entraram."""
    run = con.execute("SELECT user_id, options FROM runs WHERE id = ?", (run_id,)).fetchone()
    revert_run(con, run_id)
    ids = json.loads(run["options"] or "{}").get("lists") or []
    counts = Counter(c["card_id"] for c in cards)
    out: dict[int, int] = {}
    for list_id in ids:
        lst = con.execute("SELECT * FROM lists WHERE id = ? AND user_id = ?", (list_id, run["user_id"])).fetchone()
        if lst is None or not counts:
            continue
        before = members(con, lst)
        add_cards(con, run["user_id"], list_id, [(cid, n if lst["kind"] == "deck" else 1) for cid, n in counts.items()])
        after = members(con, lst)
        gained = {cid: n - before.get(cid, 0) for cid, n in after.items() if n > before.get(cid, 0)}
        with con:
            con.executemany("INSERT INTO run_lists(run_id, list_id, card_id, qty) VALUES (?, ?, ?, ?)",
                            [(run_id, list_id, cid, n) for cid, n in gained.items()])
        out[list_id] = sum(gained.values())
    return out


def visible_people(con: sqlite3.Connection, user: auth.User) -> list[int]:
    """As contas cuja coleção a pessoa vê: os perfis públicos, quem compartilhou com ela e quem aceitou o pedido dela
    para seguir."""
    ids = {r[0] for r in con.execute("SELECT id FROM users WHERE public = 1")}
    ids |= {u.id for u in auth.shared_with(con, user)}
    ids |= {r[0] for r in con.execute("SELECT followee_id FROM follows WHERE follower_id = ? AND status = 'ok'", (user.id,))}
    ids.discard(user.id)
    return sorted(ids)
