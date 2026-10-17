"""Avisos para a conta: a pipeline que terminou (ou falhou) e o que a outra pessoa fez numa negociação. O administrador
recebe também o aviso de uma conta nova e o de uma pipeline de outra conta que falhou (`kind = "admin"`).

A página mostra os avisos no sino do topo (com o número dos não lidos) e, com a aba aberta em segundo plano, também
como notificação do navegador, se a pessoa deixou. Mudanças seguidas na mesma negociação, ainda não lidas, viram um
aviso só, com a última ação e quantas foram.
"""

from __future__ import annotations

import sqlite3

from . import db, games

KEEP = 100  # avisos guardados por conta: os mais velhos saem


def add(con: sqlite3.Connection, user_id: int, kind: str, text: str, link: str | None = None,
        run_id: int | None = None, trade_id: int | None = None) -> None:
    """Grava o aviso. Dentro de uma transação aberta (a da negociação), entra junto com a mudança."""
    def write() -> None:
        count = 1
        if trade_id:  # a mesma negociação, ainda não lida: um aviso só, que sobe com a última ação
            same = con.execute("SELECT id, count FROM notifications WHERE user_id = ? AND trade_id = ? AND read_at IS NULL"
                               " ORDER BY id DESC LIMIT 1", (user_id, trade_id)).fetchone()
            if same is not None:
                count += same["count"]
                con.execute("DELETE FROM notifications WHERE id = ?", (same["id"],))
        con.execute("INSERT INTO notifications(user_id, kind, text, link, run_id, trade_id, count, created_at)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (user_id, kind, text, link, run_id, trade_id, count, db.now()))
        con.execute("DELETE FROM notifications WHERE user_id = ? AND id NOT IN (SELECT id FROM notifications"
                    " WHERE user_id = ? ORDER BY id DESC LIMIT ?)", (user_id, user_id, KEEP))
    if con.in_transaction:
        write()
    else:
        with con:
            write()


def of(con: sqlite3.Connection, user_id: int, limit: int = 30) -> list[dict]:
    """Os avisos da conta, do mais novo."""
    return [dict(r) for r in con.execute(
        "SELECT id, kind, text, link, count, created_at, read_at FROM notifications WHERE user_id = ?"
        " ORDER BY id DESC LIMIT ?", (user_id, limit))]


def unread(con: sqlite3.Connection, user_id: int) -> int:
    return con.execute("SELECT COUNT(*) FROM notifications WHERE user_id = ? AND read_at IS NULL",
                       (user_id,)).fetchone()[0]


def mark_read(con: sqlite3.Connection, user_id: int) -> None:
    with con:
        con.execute("UPDATE notifications SET read_at = ? WHERE user_id = ? AND read_at IS NULL", (db.now(), user_id))


def run_finished(con: sqlite3.Connection, run_id: int, unsure: int = 0, boss_id: int | None = None,
                 dev_note: str | None = None) -> None:
    """O aviso do fim de uma pipeline para o dono dela: terminou (com quantas cartas ou selados, e quantos itens o
    reconhecimento deixou para conferir) ou falhou. `dev_note` é o que só o administrador precisa saber (a falta de
    memória, por exemplo): vai no aviso dele, nunca no de quem usa."""
    run = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None or run["user_id"] is None or run["status"] not in ("done", "failed"):
        return
    what = {"abertura": "A abertura", "cadastro": "O cadastro", "lacrados": "O registro de selados"}.get(run["kind"], "A pipeline")
    name = f"{what} #{run_id} de {games.get(run['game'] or 'lorcana').short}"
    if run["status"] == "failed":
        error = (run["error"] or "erro desconhecido").strip().splitlines()[0][:160]
        text = f"{name} falhou: {error}"
    elif run["kind"] == "lacrados":
        n, others = con.execute("SELECT COALESCE(SUM(qty), 0), COUNT(*) FILTER (WHERE name != 'Booster Pack') FROM sealed"
                                " WHERE run_id = ?", (run_id,)).fetchone()
        what = ("item", "itens") if others else ("booster", "boosters")  # com caixas e kits escolhidos na foto
        text = f"{name} terminou: {n} {what[0] if n == 1 else what[1]} nos selados."
    else:
        n = con.execute("SELECT COUNT(*) FROM collection WHERE run_id = ?", (run_id,)).fetchone()[0]
        text = f"{name} terminou: {n} {'carta' if n == 1 else 'cartas'} na coleção."
    if run["status"] == "done" and unsure:
        text += f" {unsure} para conferir."
    dev = f" {dev_note}" if dev_note and run["status"] == "failed" else ""
    add(con, run["user_id"], "pipeline", text + (dev if run["user_id"] == boss_id else ""), f"#/pipelines/{run_id}",
        run_id=run_id)
    if run["status"] == "failed" and boss_id is not None and run["user_id"] != boss_id:  # o administrador também fica sabendo
        who = con.execute("SELECT handle FROM users WHERE id = ?", (run["user_id"],)).fetchone()
        handle = who["handle"] if who else None
        add(con, boss_id, "admin", f"{name} de @{handle or run['user_id']} falhou: {error}{dev}",
            f"/@{handle}#/pipelines/{run_id}" if handle else None, run_id=run_id)


def new_account(con: sqlite3.Connection, boss_id: int, user_id: int) -> None:
    """O aviso para o administrador: uma conta nova entrou no cardline (o nome e o endereço, nunca o e-mail)."""
    who = con.execute("SELECT name, handle FROM users WHERE id = ?", (user_id,)).fetchone()
    if who is None or user_id == boss_id:
        return
    name = who["name"] or "Sem nome"
    add(con, boss_id, "admin", f"Nova conta: {name} (@{who['handle']})", f"/@{who['handle']}#/colecao")
