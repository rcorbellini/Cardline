"""Negociação de cartas entre duas contas.

Quem vê a coleção de outra pessoa (perfil público ou compartilhado) diz que tem interesse numa carta: isso abre a
negociação entre os dois, ou a carta cai na que já está aberta (uma por par). Cada um põe cartas da coleção do outro
(interesse) ou da própria (oferta), tira o que pôs e diz que não negocia uma carta sua que o outro pediu. A troca só
sai quando os dois aceitam a mesma versão dos itens (qualquer mudança pede o aceite de novo), e aí as cartas mudam de
coleção. Qualquer um dos dois encerra a negociação recusando.

Para negociar, o outro precisa poder ver a sua coleção (e pedir cartas dela em troca): com o perfil privado, a
primeira carta que você põe pede para compartilhar a sua conta com essa pessoa (`ShareNeeded`, que a página
confirma).
"""

from __future__ import annotations

import hashlib
import sqlite3

from . import auth, db
from .collection import leave


class Conflict(RuntimeError):
    """O pedido não vale mais para o estado de agora (409)."""


class ShareNeeded(RuntimeError):
    """O outro não vê a sua coleção: a página pede para compartilhar a conta e manda de novo com `share`."""


def other(trade: sqlite3.Row, user_id: int) -> int:
    return trade["user_b"] if trade["user_a"] == user_id else trade["user_a"]


def get(con: sqlite3.Connection, user_id: int, trade_id: int) -> sqlite3.Row:
    """A negociação, se quem pede é um dos dois (para os outros, ela não existe)."""
    t = con.execute("SELECT * FROM trades WHERE id = ? AND ? IN (user_a, user_b)", (trade_id, user_id)).fetchone()
    if t is None:
        raise LookupError("Negociação não encontrada.")
    return t


def _open(con: sqlite3.Connection, user_id: int, trade_id: int) -> sqlite3.Row:
    t = get(con, user_id, trade_id)
    if t["status"] != "open":
        raise Conflict("Essa negociação já foi encerrada.")
    return t


def between(con: sqlite3.Connection, a: int, b: int) -> sqlite3.Row | None:
    """A negociação aberta entre duas contas."""
    return con.execute("SELECT * FROM trades WHERE status = 'open' AND MIN(user_a, user_b) = ? AND MAX(user_a, user_b) = ?",
                       (min(a, b), max(a, b))).fetchone()


def _touch(con: sqlite3.Connection, trade_id: int) -> None:
    con.execute("UPDATE trades SET updated_at = ? WHERE id = ?", (db.now(), trade_id))


def add_item(con: sqlite3.Connection, user_id: int, owner_id: int, card_id: str, foil: bool, lang: str | None,
             partner_id: int | None = None, share: bool = False) -> tuple[int, int]:
    """Põe uma cópia da carta na negociação aberta entre os dois (abre uma, se não houver): uma carta do outro é
    interesse, uma sua é oferta (aí `partner_id` diz para quem). Se o outro não vê a sua coleção, só com `share`, que
    compartilha a sua conta com essa pessoa. Devolve (negociação, item)."""
    user = auth.get_user(con, user_id)
    partner = partner_id if owner_id == user_id else owner_id
    if user is None or partner is None or partner == user_id:
        raise ValueError("Escolha com quem negociar (outra conta).")
    partner_user = auth.get_user(con, partner)
    if partner_user is None:
        raise LookupError("Essa conta não existe mais.")
    if owner_id != user_id and not auth.can_view(con, user, owner_id):
        raise PermissionError("Essa coleção não foi compartilhada com você.")
    if owner_id == user_id and not auth.can_view(con, user, partner) and between(con, user_id, partner) is None:
        # oferecer abre a negociação só com quem você vê: senão, um id qualquer revelaria o nome de uma conta privada
        raise PermissionError("Só dá para oferecer a quem tem o perfil aberto para você ou já negocia com você.")
    hidden = not auth.can_view(con, partner_user, user_id)
    if hidden and not share:
        raise ShareNeeded(f"Para negociar, @{partner_user.handle} precisa ver a sua coleção: compartilhe a sua conta.")
    lang = lang or None
    with con:
        con.execute("BEGIN IMMEDIATE")  # duas cartas pedidas ao mesmo tempo caem na mesma negociação
        trade = between(con, user_id, partner)
        taken = {r[0] for r in con.execute("SELECT collection_id FROM trade_items WHERE trade_id = ?"
                                           " AND collection_id IS NOT NULL", (trade["id"],))} if trade else set()
        copies = [r["id"] for r in con.execute(
            "SELECT id FROM collection WHERE user_id = ? AND card_id = ? AND foil = ? AND COALESCE(lang, '') = ?"
            " ORDER BY run_id IS NULL, id", (owner_id, card_id, int(foil), lang or ""))]
        free = [i for i in copies if i not in taken]
        if not free:
            if copies:
                raise Conflict("Todas as cópias dessa carta já estão na negociação.")
            raise LookupError("Essa carta não está mais na coleção.")
        now = db.now()
        if hidden:
            auth.share_user(con, user_id, partner_user)
        if trade is None:
            trade_id = con.execute("INSERT INTO trades(user_a, user_b, created_at, updated_at) VALUES (?, ?, ?, ?)",
                                   (user_id, partner, now, now)).lastrowid
        else:
            trade_id = trade["id"]
            _touch(con, trade_id)
        item_id = con.execute(
            "INSERT INTO trade_items(trade_id, collection_id, owner_id, added_by, card_id, foil, lang, added_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (trade_id, free[0], owner_id, user_id, card_id, int(foil), lang, now)).lastrowid
    return trade_id, item_id


def _item(con: sqlite3.Connection, trade_id: int, item_id: int) -> sqlite3.Row:
    item = con.execute("SELECT * FROM trade_items WHERE id = ? AND trade_id = ?", (item_id, trade_id)).fetchone()
    if item is None:
        raise LookupError("Essa carta não está na negociação.")
    return item


def remove_item(con: sqlite3.Connection, user_id: int, trade_id: int, item_id: int) -> None:
    _open(con, user_id, trade_id)
    if _item(con, trade_id, item_id)["added_by"] != user_id:
        raise PermissionError("Só quem pôs a carta tira. Se a carta é sua, marque que não negocia.")
    with con:
        con.execute("DELETE FROM trade_items WHERE id = ?", (item_id,))
        _touch(con, trade_id)


def set_refused(con: sqlite3.Connection, user_id: int, trade_id: int, item_id: int, refused: bool) -> None:
    """O dono da carta diz que não negocia (ou volta a negociar) uma carta sua que está na negociação."""
    _open(con, user_id, trade_id)
    if _item(con, trade_id, item_id)["owner_id"] != user_id:
        raise PermissionError("Só o dono da carta diz se ela entra na troca.")
    with con:
        con.execute("UPDATE trade_items SET refused = ? WHERE id = ?", (int(refused), item_id))
        _touch(con, trade_id)


def items(con: sqlite3.Connection, trade_id: int) -> list[dict]:
    """Os itens como estão agora: a carta, o acabamento e o idioma da cópia na coleção (o dono pode ter corrigido);
    sem a cópia, os de quando ela entrou."""
    rows = con.execute(
        "SELECT i.*, c.card_id AS live_card, c.foil AS live_foil, c.lang AS live_lang FROM trade_items i"
        " LEFT JOIN collection c ON c.id = i.collection_id WHERE i.trade_id = ? ORDER BY i.id", (trade_id,)).fetchall()
    out = []
    for r in rows:
        live = r["collection_id"] is not None
        out.append({"id": r["id"], "copy": r["collection_id"], "owner": r["owner_id"], "added_by": r["added_by"],
                    "card": r["live_card"] if live else r["card_id"],
                    "foil": bool(r["live_foil"] if live else r["foil"]), "lang": r["live_lang"] if live else r["lang"],
                    "refused": bool(r["refused"]), "available": live, "added_at": r["added_at"]})
    return out


def version(con: sqlite3.Connection, trade_id: int) -> str:
    """A impressão digital dos itens: o aceite vale para ela, então qualquer mudança (carta posta ou tirada, recusada,
    corrigida ou que saiu da coleção do dono) pede o aceite de novo."""
    parts = [f"{i['id']}:{i['copy']}:{i['card']}:{int(i['foil'])}:{i['lang'] or ''}:{int(i['refused'])}"
             for i in items(con, trade_id)]
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:16]


def active(item: dict) -> bool:
    """Entra na troca: o dono não recusou e a cópia ainda está na coleção dele."""
    return item["available"] and not item["refused"]


def agree(con: sqlite3.Connection, user_id: int, trade_id: int, seen: str) -> bool:
    """Aceita a negociação como ela estava na tela (`seen`). Com o aceite dos dois na mesma versão, as cartas mudam de
    coleção. Devolve se concluiu."""
    with con:
        con.execute("BEGIN IMMEDIATE")  # o aceite e a troca das cartas acontecem juntos, ou nada acontece
        t = _open(con, user_id, trade_id)
        current = version(con, trade_id)
        if seen != current:
            raise Conflict("A negociação mudou enquanto você olhava: confira as cartas e aceite de novo.")
        if not any(active(i) for i in items(con, trade_id)):
            raise ValueError("Ponha pelo menos uma carta disponível na negociação.")
        mine, theirs = ("agreed_a", "agreed_b") if t["user_a"] == user_id else ("agreed_b", "agreed_a")
        con.execute(f"UPDATE trades SET {mine} = ? WHERE id = ?", (current, trade_id))
        if t[theirs] != current:
            return False
        _exchange(con, t, user_id)
    for uid in (t["user_a"], t["user_b"]):
        db.record_value(con, uid)
    return True


def _exchange(con: sqlite3.Connection, t: sqlite3.Row, closer: int) -> None:
    """Cada carta sai da coleção de quem entrega e entra na de quem recebe, pelo preço de mercado de hoje (o preço da
    abertura fica com a pipeline de quem abriu). Os itens sem a cópia saem da negociação."""
    now = db.now()
    for i in items(con, t["id"]):
        if not i["available"]:
            con.execute("DELETE FROM trade_items WHERE id = ?", (i["id"],))
            continue
        con.execute("UPDATE trade_items SET card_id = ?, foil = ?, lang = ? WHERE id = ?",
                    (i["card"], int(i["foil"]), i["lang"], i["id"]))
        if i["refused"]:
            continue
        row = con.execute("SELECT * FROM collection WHERE id = ?", (i["copy"],)).fetchone()
        card = db.card(con, row["card_id"])
        leave(con, row, "troca")
        con.execute("INSERT INTO collection(card_id, foil, lang, price_usd, added_at, user_id, trade_id)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (row["card_id"], row["foil"], row["lang"], db.price_usd(card, bool(row["foil"])), now,
                     other(t, row["user_id"]), t["id"]))
    con.execute("UPDATE trades SET status = 'done', closed_by = ?, closed_at = ?, updated_at = ? WHERE id = ?",
                (closer, now, now, t["id"]))


def refuse(con: sqlite3.Connection, user_id: int, trade_id: int) -> None:
    """Encerra a negociação sem troca. A próxima carta pedida entre os dois abre uma nova."""
    _open(con, user_id, trade_id)
    now = db.now()
    with con:
        con.execute("UPDATE trades SET status = 'refused', closed_by = ?, closed_at = ?, updated_at = ? WHERE id = ?",
                    (user_id, now, now, trade_id))


def of(con: sqlite3.Connection, user_id: int) -> list[sqlite3.Row]:
    """As negociações da conta: as abertas primeiro, depois as mais recentes."""
    return con.execute("SELECT * FROM trades WHERE ? IN (user_a, user_b) ORDER BY status != 'open', updated_at DESC",
                       (user_id,)).fetchall()
