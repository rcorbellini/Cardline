"""Negociação de cartas entre duas contas.

Quem vê a coleção de outra pessoa (perfil público ou compartilhado) diz que tem interesse numa carta: isso abre a
negociação entre os dois, ou a carta cai na que já está aberta (uma por par). Cada um põe cartas da coleção do outro
(interesse) ou da própria (oferta), tira o que pôs e diz que não negocia uma carta sua que o outro pediu. A troca só
sai quando os dois aceitam a mesma versão dos itens (qualquer mudança pede o aceite de novo), e aí as cartas mudam de
coleção. Qualquer um dos dois encerra a negociação recusando.

Além das cartas, entram os selados (um booster, uma caixa): cada item é uma unidade de um selado em estoque, e na
troca ela sai do estoque de quem entrega e vira um selado de quem recebe.

As cópias que completam uma lista do dono (lists.py) não entram, a menos que ele libere a cópia.

Para negociar, o outro precisa poder ver a sua coleção (e pedir cartas dela em troca): com o perfil privado, a
primeira carta que você põe pede para compartilhar a sua conta com essa pessoa (`ShareNeeded`, que a página
confirma).
"""

from __future__ import annotations

import hashlib
import sqlite3

from . import auth, db, lists, media, notify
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


def _tell(con: sqlite3.Connection, trade_id: int, actor_id: int, to_id: int, what: str) -> None:
    """O aviso para a outra pessoa da negociação ("@ana pediu Elsa."), na mesma transação da mudança."""
    actor = auth.get_user(con, actor_id)
    notify.add(con, to_id, "trade", f"@{actor.handle if actor else 'alguém'} {what}", f"#/negociacoes/{trade_id}",
               trade_id=trade_id)


def _label(con: sqlite3.Connection, item: sqlite3.Row) -> str:
    """O nome do item para o aviso: a carta (com o subtítulo) ou o selado."""
    if item["sealed_name"]:
        return item["sealed_name"]
    card = db.card(con, item["card_id"])
    if card is None:
        return "uma carta"
    return f"{card['name']} ({card['version']})" if card["version"] else card["name"]


def add_item(con: sqlite3.Connection, user_id: int, owner_id: int, card_id: str | None, foil: bool, lang: str | None,
             partner_id: int | None = None, share: bool = False, sealed_id: int | None = None,
             copy_id: int | None = None) -> tuple[int, int]:
    """Põe uma cópia da carta na negociação aberta entre os dois (abre uma, se não houver): uma carta do outro é
    interesse, uma sua é oferta (aí `partner_id` diz para quem). Se o outro não vê a sua coleção, só com `share`, que
    compartilha a sua conta com essa pessoa. Com `sealed_id` (no lugar da carta), põe uma unidade desse selado. Com
    `copy_id`, é aquele exemplar (o estado e as fotos dele); sem, a primeira cópia livre.
    Devolve (negociação, item)."""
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
    if not card_id and not sealed_id:
        raise ValueError("Escolha uma carta ou um selado.")
    with con:
        con.execute("BEGIN IMMEDIATE")  # duas cartas pedidas ao mesmo tempo caem na mesma negociação
        trade = between(con, user_id, partner)
        lot = None
        if sealed_id:
            lot = con.execute("SELECT * FROM sealed WHERE id = ? AND user_id = ?", (sealed_id, owner_id)).fetchone()
            if lot is None or lot["qty"] <= lot["opened"]:
                raise LookupError("Esse selado não está mais na coleção.")
            taken = con.execute("SELECT COUNT(*) FROM trade_items WHERE trade_id = ? AND sealed_id = ?",
                                (trade["id"], sealed_id)).fetchone()[0] if trade else 0
            if taken >= lot["qty"] - lot["opened"]:
                raise Conflict("Todas as unidades desse selado já estão na negociação.")
        else:
            taken = {r[0] for r in con.execute("SELECT collection_id FROM trade_items WHERE trade_id = ?"
                                               " AND collection_id IS NOT NULL", (trade["id"],))} if trade else set()
            copies = [r["id"] for r in con.execute(
                "SELECT id FROM collection WHERE user_id = ? AND card_id = ? AND foil = ? AND COALESCE(lang, '') = ?"
                " ORDER BY run_id IS NULL, id", (owner_id, card_id, int(foil), lang or ""))]
            if copy_id is not None:
                if copy_id not in copies:
                    raise LookupError("Esse exemplar não está mais na coleção.")
                if copy_id in taken:
                    raise Conflict("Esse exemplar já está na negociação.")
                copies = [copy_id]
            locked = lists.reserved(con, owner_id)  # as cópias que completam uma lista do dono não entram
            free = [i for i in copies if i not in taken and i not in locked]
            if not free:
                if any(i in locked for i in copies if i not in taken):
                    raise Conflict("Essa cópia completa uma lista sua: libere ela para troca no detalhe da carta."
                                   if owner_id == user_id else "Essa carta está reservada numa lista do dono: ela não entra em negociação.")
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
        if lot is not None:
            item_id = con.execute(
                "INSERT INTO trade_items(trade_id, owner_id, added_by, card_id, added_at, sealed_id, sealed_name,"
                " sealed_set, sealed_image) VALUES (?, ?, ?, '', ?, ?, ?, ?, ?)",
                (trade_id, owner_id, user_id, now, lot["id"], lot["name"], lot["set_code"], lot["image"])).lastrowid
        else:
            item_id = con.execute(
                "INSERT INTO trade_items(trade_id, collection_id, owner_id, added_by, card_id, foil, lang, added_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (trade_id, free[0], owner_id, user_id, card_id, int(foil), lang, now)).lastrowid
        item = con.execute("SELECT * FROM trade_items WHERE id = ?", (item_id,)).fetchone()
        verb = "ofereceu" if owner_id == user_id else "pediu"
        _tell(con, trade_id, user_id, partner, f"{'abriu uma negociação e ' if trade is None else ''}{verb} {_label(con, item)}.")
    return trade_id, item_id


def open_with(con: sqlite3.Connection, user_id: int, handle: str) -> tuple[int, bool]:
    """Abre uma negociação sem cartas com a pessoa do endereço `handle`, ou devolve a que já está aberta entre os dois
    (uma por par). Só vale com quem você vê (perfil público ou compartilhado) ou com quem já negocia com você: para
    qualquer outro endereço a resposta é a mesma ("não achei"), para não revelar uma conta privada. As cartas entram
    depois, e é aí que, com o perfil privado, a página pede para compartilhar a sua conta. Devolve (negociação, nova)."""
    user = auth.get_user(con, user_id)
    partner = auth.by_handle(con, handle) if handle.strip().lstrip("@") else None
    if user is None or partner is None or partner.id == user_id:
        raise LookupError("Não achei esse perfil. Só dá para negociar com perfis abertos ou compartilhados com você.")
    with con:
        con.execute("BEGIN IMMEDIATE")
        trade = between(con, user_id, partner.id)
        if trade is not None:
            return trade["id"], False
        if not auth.can_view(con, user, partner.id):
            raise LookupError("Não achei esse perfil. Só dá para negociar com perfis abertos ou compartilhados com você.")
        now = db.now()
        trade_id = con.execute("INSERT INTO trades(user_a, user_b, created_at, updated_at) VALUES (?, ?, ?, ?)",
                               (user_id, partner.id, now, now)).lastrowid
        _tell(con, trade_id, user_id, partner.id, "abriu uma negociação com você.")
    return trade_id, True


def _item(con: sqlite3.Connection, trade_id: int, item_id: int) -> sqlite3.Row:
    item = con.execute("SELECT * FROM trade_items WHERE id = ? AND trade_id = ?", (item_id, trade_id)).fetchone()
    if item is None:
        raise LookupError("Essa carta não está na negociação.")
    return item


def remove_item(con: sqlite3.Connection, user_id: int, trade_id: int, item_id: int) -> None:
    t, item = _open(con, user_id, trade_id), _item(con, trade_id, item_id)
    if item["added_by"] != user_id:
        raise PermissionError("Só quem pôs a carta tira. Se a carta é sua, marque que não negocia.")
    with con:
        con.execute("DELETE FROM trade_items WHERE id = ?", (item_id,))
        _touch(con, trade_id)
        _tell(con, trade_id, user_id, other(t, user_id), f"tirou {_label(con, item)} da negociação.")


def set_refused(con: sqlite3.Connection, user_id: int, trade_id: int, item_id: int, refused: bool) -> None:
    """O dono da carta diz que não negocia (ou volta a negociar) uma carta sua que está na negociação."""
    t, item = _open(con, user_id, trade_id), _item(con, trade_id, item_id)
    if item["owner_id"] != user_id:
        raise PermissionError("Só o dono da carta diz se ela entra na troca.")
    with con:
        con.execute("UPDATE trade_items SET refused = ? WHERE id = ?", (int(refused), item_id))
        _touch(con, trade_id)
        _tell(con, trade_id, user_id, other(t, user_id),
              f"{'não negocia' if refused else 'voltou a negociar'} {_label(con, item)}.")


def items(con: sqlite3.Connection, trade_id: int) -> list[dict]:
    """Os itens como estão agora: a carta, o acabamento e o idioma da cópia na coleção (o dono pode ter corrigido);
    sem a cópia, os de quando ela entrou. As fotos e os clipes são os do exemplar (depois da troca, os do exemplar na
    coleção de quem recebeu). Um selado vale enquanto houver unidade fechada para ele (as primeiras
    unidades pedidas ficam com o estoque que sobrou)."""
    rows = con.execute(
        "SELECT i.*, c.card_id AS live_card, c.foil AS live_foil, c.lang AS live_lang, c.crop AS live_crop,"
        " c.condition AS live_condition,"
        " c.run_id AS live_run, s.qty - s.opened AS stock,"
        " s.usd AS sealed_usd FROM trade_items i LEFT JOIN collection c ON c.id = i.collection_id"
        " LEFT JOIN sealed s ON s.id = i.sealed_id WHERE i.trade_id = ? ORDER BY i.id", (trade_id,)).fetchall()
    out, used = [], {}
    for r in rows:
        if r["sealed_name"] is not None:
            used[r["sealed_id"]] = used.get(r["sealed_id"], 0) + 1
            out.append({"id": r["id"], "sealed": r["sealed_id"], "name": r["sealed_name"], "set": r["sealed_set"],
                        "image": r["sealed_image"], "owner": r["owner_id"], "added_by": r["added_by"], "card": None,
                        "foil": False, "lang": None, "copy": None, "refused": bool(r["refused"]),
                        "available": r["sealed_id"] is not None and used[r["sealed_id"]] <= (r["stock"] or 0),
                        "price": r["sealed_usd"], "added_at": r["added_at"]})
            continue
        live = r["collection_id"] is not None
        out.append({"id": r["id"], "copy": r["collection_id"], "owner": r["owner_id"], "added_by": r["added_by"],
                    "card": r["live_card"] if live else r["card_id"],
                    "foil": bool(r["live_foil"] if live else r["foil"]), "lang": r["live_lang"] if live else r["lang"],
                    "condition": r["live_condition"] if live else r["condition"],
                    "refused": bool(r["refused"]), "available": live, "added_at": r["added_at"],
                    # a foto da cópia (o recorte do scan) e as fotos e os clipes dela, para a outra pessoa ver o estado
                    "crop": f"/runs/{r['live_run']}/{r['live_crop']}" if live and r["live_crop"] and r["live_run"] else None,
                    "media": [], "_shots": r["collection_id"] or r["received_copy"]})  # fechada: o exemplar de quem recebeu
    live_ids = [i["_shots"] for i in out if i.get("_shots")]
    if live_ids:
        by_copy = {i["_shots"]: i for i in out if i.get("_shots")}
        for r in con.execute(f"SELECT * FROM copy_media WHERE file != '' AND collection_id IN ({','.join('?' * len(live_ids))})"
                             " ORDER BY id", live_ids):
            by_copy[r["collection_id"]]["media"].append(media.as_json(r))
    for i in out:
        i.pop("_shots", None)
    return out


def version(con: sqlite3.Connection, trade_id: int) -> str:
    """A impressão digital dos itens: o aceite vale para ela, então qualquer mudança (carta posta ou tirada, recusada,
    corrigida, com outro estado de conservação ou que saiu da coleção do dono) pede o aceite de novo."""
    parts = [f"{i['id']}:{i['copy']}:{i['card']}:{int(i['foil'])}:{i['lang'] or ''}:{int(i['refused'])}"
             + (f":{i['condition']}" if i.get("condition") else "")  # o estado também (sem ele, a versão de antes)
             + (f":s{i['sealed']}:{int(i['available'])}" if i.get("name") else "") for i in items(con, trade_id)]
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:16]


def active(item: dict) -> bool:
    """Entra na troca: o dono não recusou e a cópia ainda está na coleção dele."""
    return item["available"] and not item["refused"]


def agree(con: sqlite3.Connection, user_id: int, trade_id: int, seen: str, settings=None) -> bool:
    """Aceita a negociação como ela estava na tela (`seen`). Com o aceite dos dois na mesma versão, as cartas mudam de
    coleção. Com `settings`, o recorte do scan de cada exemplar trocado vira uma foto dele na coleção de quem recebe (o
    recorte mora na pasta da pipeline de quem entregou). Devolve se concluiu."""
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
            _tell(con, trade_id, user_id, other(t, user_id), "aceitou a troca: falta o seu aceite.")
            return False
        crops = _exchange(con, t, user_id)
        _tell(con, trade_id, user_id, other(t, user_id), "aceitou, e a troca foi concluída: as cartas já mudaram de coleção.")
    if settings is not None:  # depois da transação: gravar a mídia abre as dela
        for copy_id, to, folder, crop in crops:
            path = settings.root / folder / crop
            if not path.is_file():
                continue
            try:
                shot = media.add(settings, con, to, copy_id, path, role="frente", source="scan", kind="photo")
            except (ValueError, OSError):
                continue  # sem a foto do scan, o exemplar continua com a mídia que já tinha
            with con:  # o recorte era a capa quando o dono não tinha escolhido outra: continua sendo
                con.execute("UPDATE copy_media SET cover = 1 WHERE id = ? AND NOT EXISTS"
                            " (SELECT 1 FROM copy_media WHERE collection_id = ? AND cover = 1)", (shot, copy_id))
    for uid in (t["user_a"], t["user_b"]):
        db.record_value(con, uid)
    return True


def _exchange(con: sqlite3.Connection, t: sqlite3.Row, closer: int) -> list:
    """Cada carta sai da coleção de quem entrega e entra na de quem recebe, pelo preço de mercado de hoje (o preço da
    abertura fica com a pipeline de quem abriu), com o estado, as fotos e os clipes. Os itens sem a cópia saem da
    negociação. Devolve (exemplar novo, quem recebe, o arquivo do recorte do scan) de cada carta que tinha recorte."""
    now = db.now()
    crops = []
    for i in items(con, t["id"]):
        if not i["available"]:
            con.execute("DELETE FROM trade_items WHERE id = ?", (i["id"],))
            continue
        if i.get("name") is not None:  # selado: uma unidade sai do estoque de quem entrega e vira selado de quem recebe
            if not i["refused"]:
                _give_sealed(con, i["sealed"], other(t, i["owner"]), now)
            continue
        con.execute("UPDATE trade_items SET card_id = ?, foil = ?, lang = ?, condition = ? WHERE id = ?",
                    (i["card"], int(i["foil"]), i["lang"], i["condition"], i["id"]))
        if i["refused"]:
            continue
        row = con.execute("SELECT * FROM collection WHERE id = ?", (i["copy"],)).fetchone()
        card = db.card(con, row["card_id"])
        to = other(t, row["user_id"])
        new = con.execute("INSERT INTO collection(card_id, foil, lang, price_usd, added_at, user_id, trade_id, condition,"
                          " condition_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                          (row["card_id"], row["foil"], row["lang"], db.price_usd(card, bool(row["foil"])), now,
                           to, t["id"], row["condition"], row["condition_by"])).lastrowid
        media.move(con, row["id"], new, to)  # as fotos e os clipes vão junto com o exemplar
        con.execute("UPDATE trade_items SET received_copy = ? WHERE id = ?", (new, i["id"]))
        if row["crop"] and row["run_id"]:
            run = con.execute("SELECT dir FROM runs WHERE id = ?", (row["run_id"],)).fetchone()
            if run and run["dir"]:
                crops.append((new, to, run["dir"], row["crop"]))
        leave(con, row, "troca")
    con.execute("UPDATE trades SET status = 'done', closed_by = ?, closed_at = ?, updated_at = ? WHERE id = ?",
                (closer, now, now, t["id"]))
    return crops


def _give_sealed(con: sqlite3.Connection, sealed_id: int, to: int, now: str) -> None:
    """Uma unidade do selado muda de dono, pelo preço de mercado de hoje (o pago fica com quem pagou). O selado de
    quem entrega some quando acaba o estoque, a menos que tenha unidades abertas (elas são o histórico das pipelines).
    """
    lot = con.execute("SELECT * FROM sealed WHERE id = ?", (sealed_id,)).fetchone()
    if lot["qty"] - 1 <= 0:
        con.execute("DELETE FROM sealed WHERE id = ?", (sealed_id,))
    else:
        con.execute("UPDATE sealed SET qty = qty - 1 WHERE id = ?", (sealed_id,))
    same = con.execute("SELECT id FROM sealed WHERE user_id = ? AND product_id IS ? AND set_code IS ? AND name = ?"
                       " AND run_id IS NULL AND paid IS NULL", (to, lot["product_id"], lot["set_code"], lot["name"])).fetchone()
    if same is not None:  # junta com o mesmo produto sem valor pago: um booster a mais
        con.execute("UPDATE sealed SET qty = qty + 1 WHERE id = ?", (same["id"],))
        return
    con.execute("INSERT INTO sealed(product_id, set_code, name, image, qty, usd, price_updated_at, added_at,"
                " registered_usd, user_id) VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?)",
                (lot["product_id"], lot["set_code"], lot["name"], lot["image"], lot["usd"], lot["price_updated_at"],
                 now, lot["usd"], to))


def refuse(con: sqlite3.Connection, user_id: int, trade_id: int) -> None:
    """Encerra a negociação sem troca. A próxima carta pedida entre os dois abre uma nova."""
    t = _open(con, user_id, trade_id)
    now = db.now()
    with con:
        con.execute("UPDATE trades SET status = 'refused', closed_by = ?, closed_at = ?, updated_at = ? WHERE id = ?",
                    (user_id, now, now, trade_id))
        _tell(con, trade_id, user_id, other(t, user_id), "encerrou a negociação sem troca.")


def of(con: sqlite3.Connection, user_id: int) -> list[sqlite3.Row]:
    """As negociações da conta: as abertas primeiro, depois as mais recentes."""
    return con.execute("SELECT * FROM trades WHERE ? IN (user_a, user_b) ORDER BY status != 'open', updated_at DESC",
                       (user_id,)).fetchall()
