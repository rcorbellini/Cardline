"""Seguir outras contas, de mão única (como no Letterboxd e no Strava): quem você segue aparece no feed do Início e
no filtro "Seguindo" dos rankings.

Perfil público: segue na hora, e a pessoa recebe um aviso. Perfil privado: vira um pedido (`pending`) que a pessoa
aceita ou recusa. Aceito, quem pediu passa a ver o perfil como num compartilhamento (`auth.can_view`), e o dono tira
esse acesso a qualquer momento removendo o seguidor (sem mexer em compartilhamentos nem negociações).
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta

from . import auth, db, notify


def status(con: sqlite3.Connection, follower_id: int, followee_id: int) -> str | None:
    """`ok`, `pending` ou None (não segue)."""
    row = con.execute("SELECT status FROM follows WHERE follower_id = ? AND followee_id = ?",
                      (follower_id, followee_id)).fetchone()
    return row["status"] if row else None


def follow(con: sqlite3.Connection, user: auth.User, target: auth.User) -> str:
    """Segue (perfil público) ou pede para seguir (privado). Seguir de novo não muda nada nem avisa outra vez."""
    if target.id == user.id:
        raise ValueError("Esse é o seu próprio perfil.")
    current = status(con, user.id, target.id)
    if current:
        return current
    new = "ok" if target.public else "pending"
    with con:
        con.execute("INSERT INTO follows(follower_id, followee_id, status, created_at) VALUES (?, ?, ?, ?)",
                    (user.id, target.id, new, db.now()))
        if new == "ok":
            notify.add(con, target.id, "follow", f"@{user.handle} começou a seguir você.", f"/@{user.handle}")
        else:
            notify.add(con, target.id, "follow", f"@{user.handle} pediu para seguir você.", "#/inicio")
    return new


def follow_official(con: sqlite3.Connection, settings, user: auth.User) -> bool:
    """A conta segue o perfil oficial do cardline (o do administrador), para o Início dela já começar com novidades: na conta
    nova e, uma vez, nas que já existiam. Sem aviso (o administrador já fica sabendo da conta nova) e só se o perfil oficial é
    público: num privado, seguir daria acesso a ele sem o aceite. Quem deixou de seguir não volta a seguir sozinho, porque
    só a conta nova passa por aqui. Seguiu: True."""
    boss = auth.admin(con, settings, create=False)
    if boss is None or boss.id == user.id or not boss.public or status(con, user.id, boss.id):
        return False
    with con:
        con.execute("INSERT INTO follows(follower_id, followee_id, status, created_at) VALUES (?, ?, 'ok', ?)",
                    (user.id, boss.id, db.now()))
    return True


def unfollow(con: sqlite3.Connection, user_id: int, target_id: int) -> None:
    """Deixa de seguir (ou desiste do pedido)."""
    with con:
        con.execute("DELETE FROM follows WHERE follower_id = ? AND followee_id = ?", (user_id, target_id))


def accept(con: sqlite3.Connection, user: auth.User, follower_id: int) -> None:
    """Aceita o pedido: quem pediu passa a ver o perfil (privado) e recebe um aviso."""
    with con:
        cur = con.execute("UPDATE follows SET status = 'ok' WHERE follower_id = ? AND followee_id = ? AND status = 'pending'",
                          (follower_id, user.id))
        if not cur.rowcount:
            raise LookupError("Esse pedido não existe mais.")
        notify.add(con, follower_id, "follow", f"@{user.handle} aceitou o seu pedido para seguir.", f"/@{user.handle}")


def remove(con: sqlite3.Connection, user_id: int, follower_id: int) -> None:
    """Recusa o pedido ou tira um seguidor (num perfil privado, ele deixa de ver)."""
    with con:
        con.execute("DELETE FROM follows WHERE follower_id = ? AND followee_id = ?", (follower_id, user_id))


def _people(con: sqlite3.Connection, sql: str, *args) -> list[dict]:
    return [{"id": r["id"], "handle": r["handle"], "name": r["name"], "picture": auth.picture_of(r), "since": r["created_at"]}
            for r in con.execute(sql, args)]


def of(con: sqlite3.Connection, user_id: int) -> dict:
    """Quem segue a conta, quem ela segue e os pedidos esperando o aceite dela (o nome e o endereço, nunca o e-mail)."""
    base = "SELECT u.*, f.created_at FROM follows f JOIN users u ON u.id = f.{who} WHERE f.{me} = ? AND f.status = ? ORDER BY f.created_at DESC"
    return {
        "followers": _people(con, base.format(who="follower_id", me="followee_id"), user_id, "ok"),
        "following": _people(con, base.format(who="followee_id", me="follower_id"), user_id, "ok"),
        "requests": _people(con, base.format(who="follower_id", me="followee_id"), user_id, "pending"),
        "asked": _people(con, base.format(who="followee_id", me="follower_id"), user_id, "pending"),
    }


def counts(con: sqlite3.Connection, user_id: int) -> dict:
    return {"followers": con.execute("SELECT COUNT(*) FROM follows WHERE followee_id = ? AND status = 'ok'", (user_id,)).fetchone()[0],
            "following": con.execute("SELECT COUNT(*) FROM follows WHERE follower_id = ? AND status = 'ok'", (user_id,)).fetchone()[0]}


def suggestions(con: sqlite3.Connection, user: auth.User, limit: int = 6) -> list[dict]:
    """Quem seguir: perfis públicos que você ainda não segue, dos que têm mais cartas (um perfil vazio não ajuda o feed)."""
    rows = con.execute(
        "SELECT u.*, (SELECT COUNT(*) FROM collection c WHERE c.user_id = u.id) AS n FROM users u"
        " WHERE u.public = 1 AND u.id != ? AND u.handle IS NOT NULL"
        " AND u.id NOT IN (SELECT followee_id FROM follows WHERE follower_id = ?)"
        " ORDER BY n DESC, u.id LIMIT ?", (user.id, user.id, limit)).fetchall()
    return [{"id": r["id"], "handle": r["handle"], "name": r["name"], "picture": auth.picture_of(r), "cards": r["n"]}
            for r in rows if r["n"]]


def recent(con: sqlite3.Connection, user: auth.User, limit: int = 12) -> list[dict]:
    """Quem acessou nos últimos 30 dias, do mais recente (o "Encontrar pessoas", antes de digitar): só perfis que você pode
    ver (públicos, compartilhados com você ou que aceitaram o seu pedido), sem a hora do acesso, com quantas cartas tem e
    se você já segue."""
    since = (datetime.now().astimezone() - timedelta(days=30)).isoformat(timespec="seconds")
    rows = con.execute(
        "SELECT u.*, (SELECT COUNT(*) FROM collection c WHERE c.user_id = u.id) AS n,"
        " (SELECT status FROM follows f WHERE f.follower_id = ? AND f.followee_id = u.id) AS follow FROM users u"
        " WHERE u.id != ? AND u.handle IS NOT NULL AND u.last_seen > ? AND (u.public = 1"
        " OR EXISTS (SELECT 1 FROM shares s WHERE s.owner_id = u.id AND s.email = ?)"
        " OR EXISTS (SELECT 1 FROM follows f WHERE f.followee_id = u.id AND f.follower_id = ? AND f.status = 'ok'))"
        " ORDER BY u.last_seen DESC LIMIT ?", (user.id, user.id, since, user.email, user.id, limit)).fetchall()
    return [{"id": r["id"], "handle": r["handle"], "name": r["name"], "picture": auth.picture_of(r), "cards": r["n"],
             "follow": r["follow"]} for r in rows]
