"""A caixa de sugestões do rancho: quem joga manda uma ideia de melhoria para o cardline, vê as das outras contas, diz
gostei ou não gostei, e a equipe responde com a decisão ("Vamos fazer", "Feita", "Não vamos fazer"). Tudo fica
registrado: a resposta não some quando a ideia sai do topo, e quem mandou recebe um aviso no sino a cada decisão.

- **Quem manda:** qualquer conta com login, até `DAY_MAX` ideias por dia (a caixa é de todos, e sem limite vira spam).
- **O voto:** gostei (`up = True`) ou não gostei (`up = False`), um por pessoa. Votar de novo no mesmo tira o voto.
- **A decisão:** só o administrador muda o status e escreve a resposta (`decide`). Quem mandou só apaga a ideia
  enquanto ela está na fila: depois de uma decisão, o registro fica (o administrador apaga qualquer uma).
"""

from __future__ import annotations

import sqlite3

from . import auth, db, notify

STATUS = {"aberta": "Na fila", "analise": "Em análise", "fazer": "Vamos fazer", "feita": "Feita", "nao": "Não vamos fazer"}
TEXT_MIN, TEXT_MAX = 10, 400  # o que cabe numa sugestão
REPLY_MAX = 500  # a resposta da equipe, que explica a decisão
DAY_MAX = 5  # ideias por conta por dia
LIMIT = 100  # as ideias que a caixa mostra
ORDER = {"votos": "(up - down) DESC, i.id DESC", "novas": "i.id DESC"}
LINK = "#/inicio/bichinho"  # o aviso de uma decisão leva ao rancho, onde a caixa fica


def _clean(text: str | None) -> str:
    return " ".join((text or "").split())


def _person(con: sqlite3.Connection, user_id: int, cache: dict) -> dict:
    if user_id not in cache:
        u = auth.get_user(con, user_id)  # o nome e o endereço, nunca o e-mail
        cache[user_id] = {"id": user_id, "handle": u.handle, "name": u.name, "picture": u.picture} if u else {"id": user_id}
    return cache[user_id]


def _sent_today(con: sqlite3.Connection, user_id: int) -> int:
    today = db.now()[:10]  # a data de hoje no fuso do servidor, como o resto do banco
    return con.execute("SELECT COUNT(*) FROM ideas WHERE user_id = ? AND substr(created_at, 1, 10) = ?", (user_id, today)).fetchone()[0]


def create(con: sqlite3.Connection, user: auth.User, text: str) -> int:
    text = _clean(text)
    if len(text) < TEXT_MIN:
        raise ValueError(f"Escreva pelo menos {TEXT_MIN} letras na sugestão.")
    if len(text) > TEXT_MAX:
        raise ValueError(f"Use até {TEXT_MAX} caracteres na sugestão.")
    if _sent_today(con, user.id) >= DAY_MAX:
        raise ValueError(f"Você já mandou {DAY_MAX} sugestões hoje. Volte amanhã para mandar outra.")
    now = db.now()
    with con:
        cur = con.execute("INSERT INTO ideas(user_id, text, status, created_at, updated_at) VALUES (?, ?, 'aberta', ?, ?)",
                          (user.id, text, now, now))
    return cur.lastrowid


def vote(con: sqlite3.Connection, user: auth.User, idea_id: int, up: bool) -> None:
    """Gostei ou não gostei. Votar de novo no mesmo tira o voto; trocar muda o voto."""
    if con.execute("SELECT 1 FROM ideas WHERE id = ?", (idea_id,)).fetchone() is None:
        raise LookupError("Essa sugestão não está mais na caixa.")
    current = con.execute("SELECT up FROM idea_votes WHERE idea_id = ? AND user_id = ?", (idea_id, user.id)).fetchone()
    with con:
        if current is not None and bool(current["up"]) == up:
            con.execute("DELETE FROM idea_votes WHERE idea_id = ? AND user_id = ?", (idea_id, user.id))
        else:
            con.execute("INSERT INTO idea_votes(idea_id, user_id, up) VALUES (?, ?, ?)"
                        " ON CONFLICT(idea_id, user_id) DO UPDATE SET up = excluded.up", (idea_id, user.id, int(up)))


def decide(con: sqlite3.Connection, admin: auth.User, idea_id: int, status: str, reply: str) -> None:
    """A decisão da equipe: o status e a resposta. Quem mandou recebe um aviso quando muda."""
    if status not in STATUS:
        raise ValueError("Escolha um dos status da lista.")
    reply = _clean(reply)
    if len(reply) > REPLY_MAX:
        raise ValueError(f"Use até {REPLY_MAX} caracteres na resposta.")
    row = con.execute("SELECT * FROM ideas WHERE id = ?", (idea_id,)).fetchone()
    if row is None:
        raise LookupError("Essa sugestão não está mais na caixa.")
    changed = status != row["status"] or reply != (row["reply"] or "")
    now = db.now()
    with con:
        con.execute("UPDATE ideas SET status = ?, reply = ?, replied_at = ?, updated_at = ? WHERE id = ?",
                    (status, reply or None, now if changed else row["replied_at"], now, idea_id))
        if changed and row["user_id"] != admin.id:
            notify.add(con, row["user_id"], "idea", f"A equipe respondeu sua sugestão: {STATUS[status].lower()}.", LINK)


def delete(con: sqlite3.Connection, user: auth.User, idea_id: int, admin: bool) -> None:
    row = con.execute("SELECT user_id, status, reply FROM ideas WHERE id = ?", (idea_id,)).fetchone()
    if row is None or (row["user_id"] != user.id and not admin):
        raise LookupError("Essa sugestão não é sua.")
    if row["user_id"] == user.id and not admin and (row["status"] != "aberta" or row["reply"]):
        raise ValueError("A equipe já respondeu esta sugestão, então ela fica na caixa.")
    with con:
        con.execute("DELETE FROM ideas WHERE id = ?", (idea_id,))  # os votos saem junto (ON DELETE CASCADE)


def view(con: sqlite3.Connection, viewer: auth.User, admin: bool, order: str = "votos") -> dict:
    """A caixa para quem entrou: as ideias de todas as contas, o voto dele em cada uma e quantas ele ainda pode mandar."""
    rows = con.execute(
        "SELECT i.*, COALESCE(SUM(v.up = 1), 0) AS up, COALESCE(SUM(v.up = 0), 0) AS down,"
        " (SELECT up FROM idea_votes WHERE idea_id = i.id AND user_id = ?) AS vote"
        f" FROM ideas i LEFT JOIN idea_votes v ON v.idea_id = i.id GROUP BY i.id ORDER BY {ORDER.get(order, ORDER['votos'])} LIMIT ?",
        (viewer.id, LIMIT)).fetchall()
    people: dict = {}
    return {
        "ideas": [{
            "id": r["id"], "text": r["text"], "status": r["status"], "status_label": STATUS[r["status"]],
            "reply": r["reply"], "replied_at": r["replied_at"], "created_at": r["created_at"],
            "user": _person(con, r["user_id"], people), "mine": r["user_id"] == viewer.id,
            "up": r["up"], "down": r["down"], "vote": None if r["vote"] is None else bool(r["vote"]),
            "can_delete": r["user_id"] == viewer.id and r["status"] == "aberta" and not r["reply"] or admin,
        } for r in rows],
        "statuses": [{"key": k, "label": v} for k, v in STATUS.items()],
        "admin": admin,
        "left_today": max(0, DAY_MAX - _sent_today(con, viewer.id)),
        "limits": {"min": TEXT_MIN, "max": TEXT_MAX, "reply": REPLY_MAX, "day": DAY_MAX},
    }
