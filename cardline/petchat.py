"""A conversa geral do Bichinho e as menções a bichinhos, lugares, chefões e itens."""

import json
import re
import sqlite3
import time
import unicodedata

from . import pet, petdefense, petgear

MAX_TEXT = 280
HISTORY = 200
TOKEN_HISTORY = 30  # o agente que chega sem cursor: o bastante para entender a conversa de agora
BURST = 10
TAG = re.compile(r"(?<![\w@#!%])([@#!%][a-zA-Z0-9][a-zA-Z0-9_-]{0,29})(?![\w-])")
PET_TAG = re.compile(r"@bicho-([1-9][0-9]{0,17})")
ITEM_TAG = re.compile(r"%item-([1-9][0-9]{0,17})")
# A ficha compartilhada traz a aparência e os atributos de uma peça. Os dados do baú ficam na conta.
ITEM_FIELDS = ("id", "name", "kind", "part", "level", "refine", "stars", "rarity", "rarity_label", "shape", "colors",
               "element", "relic", "unique", "effect", "set", "bonus", "quality", "rating")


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


def _portrait(con: sqlite3.Connection, row: sqlite3.Row, state: dict) -> dict:
    sprite = pet._sprite(row, state, ("idle",), petgear.worn(con, row["id"]))
    if sprite.get("modular"):
        return {"modular": sprite["modular"]}
    frames = sprite["frames"]
    return {"palette": sprite["palette"], "frames": [(frames if isinstance(frames, list) else frames["idle"])[0]]}


def _mention(row: sqlite3.Row) -> dict:
    return {"tag": f"@bicho-{row['id']}", "label": f"@{row['name']}", "kind": "Bichinho", "pet_id": row["id"],
            "text": pet.ELEMENTS[row["element"]]["label"]}


def _item_view(row: sqlite3.Row) -> dict:
    details = petgear.describe(row)
    return {key: details[key] for key in ITEM_FIELDS if key in details}


def shared_item(con: sqlite3.Connection, message_id: int, item_id: int) -> dict:
    """Só a mensagem que compartilhou a peça autoriza esta leitura."""
    if not (0 < message_id < 2**63 and 0 < item_id < 2**63):
        raise LookupError("Esta peça compartilhada não está mais disponível.")
    row = con.execute(
        "SELECT g.* FROM pet_chat c JOIN pet_gear g ON g.user_id = c.user_id AND g.id = ?"
        " WHERE c.id = ? AND c.text IS NOT NULL AND json_extract(c.speaker, ?) IS NOT NULL",
        (item_id, message_id, f'$.shared_items."{item_id}"')).fetchone()
    if row is None:
        raise LookupError("Esta peça compartilhada não está mais disponível.")
    return _item_view(row)


def suggest(con: sqlite3.Connection, query: str, user_id: int) -> list[dict]:
    prefix, q = query[0], _fold(query[1:].lstrip())
    if prefix == "%":
        rows = [row for row in petgear.items(con, user_id) if q in _fold(petgear.name(row))]
        rows.sort(key=lambda row: (row["pet_id"] is not None, row["level"], petgear.refine_of(row), row["id"]), reverse=True)
        return [{"tag": f"%item-{row['id']}", "label": petgear.name(row), "kind": "Item", "item_id": row["id"],
                 "item": _item_view(row)} for row in rows[:6]]
    if prefix == "@":
        if len(q) < 2:
            return []
        con.create_function("chat_fold", 1, _fold, deterministic=True)
        rows = con.execute("SELECT p.* FROM pets p JOIN users u ON p.user_id = u.id WHERE u.public = 1 "
                           "AND p.retired_at IS NULL AND p.stash IS NULL AND instr(chat_fold(p.name), ?) = 1 "
                           "ORDER BY chat_fold(p.name), p.id LIMIT 6", (q,)).fetchall()
        now = time.time()
        return [_mention(row) | {"sprite": _portrait(con, row, pet._stored(row, now))} for row in rows]
    return [item for item in catalog() if item["tag"].startswith(prefix)
            and (q in _fold(item["label"]) or q in item["tag"][1:])][:6]


def recent(con: sqlite3.Connection, user_id: int, admin: bool, *, after: int | None = None,
           limit: int = HISTORY, sprites: bool = True) -> dict:
    """As mensagens mais novas. Com `after`, só as que chegaram depois dela: quem lê de novo não recebe o que já leu."""
    if after is None:
        rows = con.execute("SELECT * FROM pet_chat WHERE text IS NOT NULL ORDER BY id DESC LIMIT ?", (limit + 1,)).fetchall()
    else:
        rows = con.execute("SELECT * FROM pet_chat WHERE text IS NOT NULL AND id > ? ORDER BY id DESC LIMIT ?",
                           (after, limit + 1)).fetchall()
    more, rows = len(rows) > limit, rows[:limit]
    tags = {m[1].lower() for row in rows if row["speaker"] for m in TAG.finditer(row["text"])}
    pets = [int(match[1]) for tag in tags if (match := PET_TAG.fullmatch(tag))]
    refs = {item["tag"]: item for item in catalog()}
    own = set()
    # Consulte em lotes para respeitar o limite de parâmetros do SQLite em bancos antigos.
    for i in range(0, len(pets), 500):
        batch = pets[i:i + 500]
        params = ",".join("?" for _ in batch)
        for row in con.execute(f"SELECT p.id, p.name, p.element, p.user_id, u.public FROM pets p JOIN users u "
                               f"ON p.user_id = u.id WHERE (u.public = 1 OR p.user_id = ?) AND p.id IN ({params})",
                               [user_id, *batch]):
            if row["user_id"] == user_id:
                own.add(f"@bicho-{row['id']}")
            if row["public"]:
                ref = _mention(row)
                refs[ref["tag"]] = ref
    messages = []
    for row in reversed(rows):
        mine = row["user_id"] == user_id
        speaker = json.loads(row["speaker"]) if row["speaker"] else None
        shared = speaker.pop("shared_items", {}) if speaker else {}
        if speaker and not sprites:
            speaker.pop("sprite", None)
        found = list(dict.fromkeys(m[1].lower() for m in TAG.finditer(row["text"])))
        mentions = {tag: refs[tag] for tag in found if tag in refs and (speaker or not tag.startswith("@"))}
        mentions.update({f"%item-{key}": {"tag": f"%item-{key}", "label": label, "kind": "Item", "item_id": int(key)}
                         for key, label in shared.items()})
        messages.append({"id": row["id"], "author": speaker["name"] if speaker else None, "speaker": speaker, "mine": mine,
                         "text": row["text"], "at": row["created_at"], "can_delete": mine or admin, "mentions": mentions,
                         "to_me": not mine and bool(speaker) and any(tag in own for tag in found)})
    last = con.execute("SELECT MAX(id) FROM pet_chat").fetchone()[0] or 0
    view = {"messages": messages, "last_id": max(last, after or 0), "more": more}
    if after is not None:
        # A página já mostra as antigas: avise quais saíram, para ela tirar sem baixar tudo de novo.
        view["removed"] = [row[0] for row in con.execute("SELECT id FROM pet_chat WHERE text IS NULL AND id <= ?",
                                                          (after,))]
    return view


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
        row = pet.active(con, user_id)
        state = pet._open(row, now) if row else None
        if not state or state["dead"]:
            raise ValueError("Choque um ovo ou escolha um bichinho ativo para conversar.")
        speaker = {"id": row["id"], "name": row["name"], "sprite": _portrait(con, row, state)}
        keys = dict.fromkeys(match[1] for m in TAG.finditer(text) if (match := ITEM_TAG.fullmatch(m[1].lower())))
        if keys:
            try:
                speaker["shared_items"] = {key: petgear.name(petgear.own(con, user_id, int(key))) for key in keys}
            except LookupError as e:
                raise ValueError("Esse item não está no seu baú. Escolha uma peça sua para compartilhar.") from e
        cursor = con.execute("INSERT INTO pet_chat(user_id, text, created_at, speaker) VALUES (?, ?, ?, ?)",
                             (user_id, text, now, json.dumps(speaker, ensure_ascii=False)))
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
        con.execute("UPDATE pet_chat SET text = NULL, speaker = NULL WHERE id = ?", (message_id,))
