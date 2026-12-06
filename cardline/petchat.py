"""A conversa geral do Bichinho e as referências aos perfis, lugares e chefões."""

import re
import sqlite3
import time
import unicodedata

from . import pet, petdefense

MAX_TEXT = 280
HISTORY = 200
BURST = 10
TAG = re.compile(r"(?<![\w@#!])([@#!][a-zA-Z0-9][a-zA-Z0-9_-]{0,29})(?![\w-])")


def catalog() -> list[dict]:
    """Os nomes do mapa e dos chefões vêm das mesmas definições usadas na cena."""
    places = [{"tag": f"#{key}", "label": spec["label"], "kind": "Lugar", "text": spec["text"], "place": key}
              for key, spec in pet.PLACES.items()]
    bosses = [{"tag": f"!{spec['key']}", "label": spec["label"], "kind": "Chefão", "text": spec["text"],
               "place": place} for place, spec in petdefense.BOSSES.items()]
    queen = {"tag": "!rainha", "label": petdefense.QUEEN_LABEL, "kind": "Chefão",
             "text": "Ela muda de forma durante a luta. Veja como encontrá-la em Lugares → Chefões."}
    return places + bosses + [queen]


def _fold(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", value.casefold()) if not unicodedata.combining(c))


def _person(handle: str) -> dict:
    return {"tag": f"@{handle}", "label": f"@{handle}", "kind": "Pessoa", "handle": handle}


def suggest(con: sqlite3.Connection, query: str) -> list[dict]:
    prefix, q = query[0], _fold(query[1:].lstrip())
    if prefix == "@":
        if not re.fullmatch(r"[a-z0-9_-]{2,30}", q):
            return []
        like = q.replace("_", "\\_") + "%"
        rows = con.execute("SELECT handle FROM users WHERE public = 1 AND handle LIKE ? ESCAPE '\\' "
                           "ORDER BY handle LIMIT 6", (like,))
        return [_person(row["handle"]) for row in rows]
    return [item for item in catalog() if item["tag"].startswith(prefix)
            and (q in _fold(item["label"]) or q in item["tag"][1:])][:6]


def recent(con: sqlite3.Connection, user_id: int, admin: bool) -> list[dict]:
    rows = con.execute(
        "SELECT c.*, u.handle, u.public, u.photo, u.picture FROM pet_chat c JOIN users u ON u.id = c.user_id"
        " WHERE c.text IS NOT NULL ORDER BY c.id DESC LIMIT ?", (HISTORY,)).fetchall()
    tags = {m[1].lower() for row in rows for m in TAG.finditer(row["text"])}
    people = [tag[1:] for tag in tags if tag.startswith("@")]
    refs = {item["tag"]: item for item in catalog()}
    # Consulte em lotes para respeitar o limite de parâmetros do SQLite em bancos antigos.
    for i in range(0, len(people), 500):
        batch = people[i:i + 500]
        params = ",".join("?" for _ in batch)
        for row in con.execute(f"SELECT handle FROM users WHERE public = 1 AND handle COLLATE NOCASE IN ({params})", batch):
            person = _person(row["handle"])
            refs[person["tag"].lower()] = person
    messages = []
    for row in reversed(rows):
        mine = row["user_id"] == user_id
        picture = (row["photo"] or row["picture"]) if mine or row["public"] else None
        mentions = {tag: refs[tag] for tag in dict.fromkeys(m[1].lower() for m in TAG.finditer(row["text"])) if tag in refs}
        messages.append({"id": row["id"], "author": row["handle"], "picture": picture, "mine": mine,
                         "text": row["text"], "at": row["created_at"], "can_delete": mine or admin, "mentions": mentions})
    return messages


def send(con: sqlite3.Connection, user_id: int, text: str) -> int:
    text = " ".join(text.split())
    if not text:
        raise ValueError("Escreva uma mensagem.")
    if len(text) > MAX_TEXT:
        raise ValueError(f"Use até {MAX_TEXT} caracteres na mensagem.")
    with con:
        con.execute("BEGIN IMMEDIATE")
        now = time.time()
        count = con.execute("SELECT COUNT(*) FROM pet_chat WHERE user_id = ? AND created_at > ?",
                            (user_id, now - 60)).fetchone()[0]
        if count >= BURST:
            raise PermissionError("Muitas mensagens seguidas. Espere um minuto para enviar outra.")
        cursor = con.execute("INSERT INTO pet_chat(user_id, text, created_at) VALUES (?, ?, ?)", (user_id, text, now))
        con.execute("DELETE FROM pet_chat WHERE id <= (SELECT id FROM pet_chat ORDER BY id DESC LIMIT 1 OFFSET ?) "
                    "AND created_at <= ?", (HISTORY, now - 60))
        return cursor.lastrowid


def remove(con: sqlite3.Connection, message_id: int, user_id: int, admin: bool) -> None:
    with con:
        row = con.execute("SELECT user_id FROM pet_chat WHERE id = ? AND text IS NOT NULL", (message_id,)).fetchone()
        if row is None:
            raise LookupError("A mensagem já saiu do chat.")
        if row["user_id"] != user_id and not admin:
            raise PermissionError("Você só pode apagar as suas mensagens.")
        # Tire o texto e conserve o horário para o limite de envio contar também a mensagem apagada.
        con.execute("UPDATE pet_chat SET text = NULL WHERE id = ?", (message_id,))
