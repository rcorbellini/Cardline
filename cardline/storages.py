"""Onde as cartas ficam guardadas: o fichário preto da coleção do First Chapter, a caixa azul do deck do Jafar, a pasta das
valiosas com a capa da Malévola. É o terceiro tipo da aba Listas: a coleção e o deck dizem que cartas a pessoa quer; o
armazenamento diz onde estão as que ela tem.

- **O exemplar fica num lugar só** (`storage_copies.collection_id` é a chave): guardar noutro tira do de antes.
- **O fichário tem páginas e bolsos.** O cadastro em vídeo do fichário já sabe a página e o bolso de cada exemplar
  (`scan.json`: `page`, `pocket` e o `album`, com o lado de cada página), e "Guardar neste fichário" leva tudo junto
  (`from_run`). A pipeline fica ligada: reprocessar e registrar de novo acerta as páginas (`sync_run`).
- **A foto e a cor** do objeto servem para reconhecer qual é: a página desenha o objeto em 3D na cor escolhida, com a foto
  por cima (a capa do fichário, a frente da caixa). A foto sai sem EXIF, como as dos exemplares (`media._photo`), e fica em
  `data/media/storages/`, fora do `media.purge`.
- **O deck guardado:** "Guardar as cartas do deck" põe ali os exemplares que completam o deck (`lists.plan`).
"""

from __future__ import annotations

import json
import re
import secrets
import sqlite3
from pathlib import Path

from . import db, games
from .config import Settings

CONTAINERS = {"fichario": "Fichário", "caixa": "Caixa", "deckbox": "Deck box", "outro": "Outro"}
MAX_NAME = 60
COLOR = re.compile(r"#[0-9a-fA-F]{6}")
DEFAULT_COLORS = {"fichario": "#1c1c1e", "caixa": "#2f5fb3", "deckbox": "#7a2e8c", "outro": "#6b6b70"}


def photo_dir(settings: Settings) -> Path:
    return settings.data_dir / "media" / "storages"


def get(con: sqlite3.Connection, user_id: int, storage_id: int) -> sqlite3.Row:
    row = con.execute("SELECT * FROM storages WHERE id = ? AND user_id = ?", (storage_id, user_id)).fetchone()
    if row is None:
        raise LookupError("Lugar não encontrado.")
    return row


def of(con: sqlite3.Connection, user_id: int, game: str | None = None) -> list[sqlite3.Row]:
    sql, args = "SELECT * FROM storages WHERE user_id = ?", [user_id]
    if game:
        sql, args = sql + " AND game = ?", [*args, game]
    return con.execute(sql + " ORDER BY COALESCE(position, id), id", args).fetchall()


def _name(name: str | None) -> str:
    name = " ".join((name or "").split())
    if not name:
        raise ValueError("Dê um nome para o lugar (\"Fichário preto\", \"Caixa azul\").")
    if len(name) > MAX_NAME:
        raise ValueError(f"Use um nome de até {MAX_NAME} letras.")
    return name


def _container(container: str | None) -> str:
    if container not in CONTAINERS:
        raise ValueError("O lugar é um fichário, uma caixa, um deck box ou outro.")
    return container


def _color(color: str | None) -> str | None:
    if color in (None, ""):
        return None
    if not COLOR.fullmatch(color):
        raise ValueError("A cor vai no formato #RRGGBB.")
    return color.lower()


def create(con: sqlite3.Connection, user_id: int, game: str, name: str, container: str = "fichario",
           color: str | None = None) -> int:
    if game not in games.GAMES:
        raise ValueError("Jogo desconhecido.")
    now = db.now()
    with con:
        last = con.execute("SELECT MAX(COALESCE(position, id)) FROM storages WHERE user_id = ?", (user_id,)).fetchone()[0] or 0
        return con.execute(
            "INSERT INTO storages(user_id, game, name, container, color, position, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (user_id, game, _name(name), _container(container), _color(color), last + 1, now, now)).lastrowid


def update(con: sqlite3.Connection, user_id: int, storage_id: int, name: str | None = None, container: str | None = None,
           color: str | None = None, clear_color: bool = False) -> None:
    row = get(con, user_id, storage_id)
    with con:
        con.execute("UPDATE storages SET name = ?, container = ?, color = ?, updated_at = ? WHERE id = ?",
                    (_name(name) if name is not None else row["name"],
                     _container(container) if container is not None else row["container"],
                     None if clear_color else _color(color) if color is not None else row["color"], db.now(), storage_id))


def delete(settings: Settings, con: sqlite3.Connection, user_id: int, storage_id: int) -> None:
    """Apaga o lugar (os exemplares continuam na coleção, só sem lugar) e a foto dele."""
    row = get(con, user_id, storage_id)
    with con:
        con.execute("DELETE FROM storages WHERE id = ?", (storage_id,))
    _drop_photo(settings, row["photo"])


def _drop_photo(settings: Settings, name: str | None) -> None:
    if name:
        (photo_dir(settings) / name).unlink(missing_ok=True)
        (photo_dir(settings) / f"{name[:-4]}-mini.jpg").unlink(missing_ok=True)


def set_photo(settings: Settings, con: sqlite3.Connection, user_id: int, storage_id: int, src: Path | None) -> str | None:
    """A foto do lugar (sem EXIF, até `media.PHOTO_MAX` px), no lugar da de antes; `src` None tira a foto."""
    from .media import _photo

    row = get(con, user_id, storage_id)
    name = None
    if src is not None:
        folder = photo_dir(settings)
        folder.mkdir(parents=True, exist_ok=True)
        name = f"{storage_id}-{secrets.token_hex(6)}.jpg"  # outro nome a cada foto: o cache do navegador não segura a velha
        try:
            _photo(src, folder / name, folder / f"{name[:-4]}-mini.jpg")
        except BaseException:
            (folder / name).unlink(missing_ok=True)
            (folder / f"{name[:-4]}-mini.jpg").unlink(missing_ok=True)
            raise
    with con:
        con.execute("UPDATE storages SET photo = ?, updated_at = ? WHERE id = ?", (name, db.now(), storage_id))
    _drop_photo(settings, row["photo"])
    return name


def photo_owner(con: sqlite3.Connection, name: str) -> int | None:
    """De quem é a foto `name` (ou a miniatura dela), ou None."""
    full = name.replace("-mini.jpg", ".jpg")
    row = con.execute("SELECT user_id FROM storages WHERE photo = ?", (full,)).fetchone()
    return row["user_id"] if row else None


def purge(settings: Settings, con: sqlite3.Connection) -> int:
    """Apaga as fotos sem lugar (a conta saiu). Devolve quantas."""
    folder = photo_dir(settings)
    if not folder.is_dir():
        return 0
    keep = {r[0] for r in con.execute("SELECT photo FROM storages WHERE photo IS NOT NULL")}
    keep |= {f"{n[:-4]}-mini.jpg" for n in keep}
    gone = 0
    for path in folder.iterdir():
        if path.is_file() and path.name not in keep:
            path.unlink()
            gone += 1
    return gone


def _mine(con: sqlite3.Connection, user_id: int, ids: list[int]) -> list[int]:
    if not ids:
        return []
    found = {r[0] for r in con.execute(f"SELECT id FROM collection WHERE user_id = ? AND id IN ({','.join('?' * len(ids))})",
                                       [user_id, *ids])}
    if len(found) != len(set(ids)):
        raise LookupError("Algum exemplar não está na sua coleção.")
    return list(dict.fromkeys(ids))


def put(con: sqlite3.Connection, user_id: int, storage_id: int | None, copy_ids: list[int],
        places: dict[int, tuple[int | None, int | None]] | None = None) -> int:
    """Guarda os exemplares no lugar (o de antes deixa de valer); `storage_id` None tira de onde estiverem. `places`: a página e
    o bolso de cada exemplar, no fichário. Devolve quantos mudaram."""
    ids = _mine(con, user_id, copy_ids)
    if storage_id is not None:
        get(con, user_id, storage_id)
    now = db.now()
    with con:
        if storage_id is None:
            return con.execute(f"DELETE FROM storage_copies WHERE collection_id IN ({','.join('?' * len(ids))})", ids).rowcount if ids else 0
        for cid in ids:
            page, slot = (places or {}).get(cid, (None, None))
            con.execute("INSERT INTO storage_copies(collection_id, storage_id, page, slot, added_at) VALUES (?, ?, ?, ?, ?)"
                        " ON CONFLICT(collection_id) DO UPDATE SET storage_id = excluded.storage_id, page = excluded.page,"
                        " slot = excluded.slot, added_at = CASE WHEN storage_id = excluded.storage_id THEN added_at ELSE excluded.added_at END",
                        (cid, storage_id, page, slot, now))
        con.execute("UPDATE storages SET updated_at = ? WHERE id = ?", (now, storage_id))
    return len(ids)


def run_places(settings: Settings, con: sqlite3.Connection, run_id: int) -> tuple[dict[int, tuple[int | None, int | None]], dict]:
    """Os exemplares que a pipeline do fichário registrou, com a página e o bolso de cada um (do scan.json), e a grade do
    fichário (colunas, fileiras e o lado de cada página)."""
    from .collection import card_uid, load_scan

    run = con.execute("SELECT dir FROM runs WHERE id = ?", (run_id,)).fetchone()
    try:
        scan = load_scan(settings.root / run["dir"]) if run and run["dir"] else {}
    except (OSError, ValueError):
        scan = {}
    album = scan.get("album") or {}
    cols, rows = (album.get("layout") or [3, 3])[:2]
    at = {}
    for c in scan.get("cards", []):
        page, pocket = c.get("page"), c.get("pocket")
        slot = (pocket[0] - 1) * cols + pocket[1] if pocket and 1 <= pocket[0] <= rows and 1 <= pocket[1] <= cols else None
        at[card_uid(c)] = (page, slot)
    out = {r["id"]: at.get(r["scan_uid"], (None, None))
           for r in con.execute("SELECT id, scan_uid FROM collection WHERE run_id = ?", (run_id,))}
    sides = album.get("sides") or []
    layout = {"cols": cols, "rows": rows, "sides": {str(k + 1): s for k, s in enumerate(sides)}}
    return out, layout


def from_run(settings: Settings, con: sqlite3.Connection, user_id: int, storage_id: int, run_id: int) -> int:
    """Guarda no lugar os exemplares da pipeline, cada um na página e no bolso em que o vídeo do fichário mostrou, e liga a
    pipeline ao lugar (reprocessar acerta as páginas, `sync_run`). Devolve quantos."""
    run = con.execute("SELECT user_id FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None or run["user_id"] != user_id:
        raise LookupError("Pipeline não encontrada.")
    get(con, user_id, storage_id)
    places, layout = run_places(settings, con, run_id)
    if not places:
        raise ValueError("Essa pipeline não tem cartas na sua coleção.")
    n = put(con, user_id, storage_id, list(places), places)
    with con:
        con.execute("UPDATE storages SET run_id = ?, layout = ? WHERE id = ?", (run_id, json.dumps(layout), storage_id))
    return n


def sync_run(settings: Settings, con: sqlite3.Connection, run_id: int) -> None:
    """Depois de registrar de novo (reprocessar), o lugar ligado à pipeline acerta as páginas e recebe as cartas novas."""
    for st in con.execute("SELECT id, user_id FROM storages WHERE run_id = ?", (run_id,)).fetchall():
        places, layout = run_places(settings, con, run_id)
        put(con, st["user_id"], st["id"], list(places), places)
        with con:
            con.execute("UPDATE storages SET layout = ? WHERE id = ?", (json.dumps(layout), st["id"]))


def from_list(con: sqlite3.Connection, user_id: int, storage_id: int, list_id: int) -> int:
    """Guarda no lugar os exemplares que completam a lista (o deck guardado na caixa azul). Devolve quantos."""
    from . import lists

    lst = lists.get(con, user_id, list_id)
    plan = lists.plan(con, user_id)
    ids = [cid for cid, where in plan.placed.items() if lst["id"] in where]
    if not ids:
        raise ValueError("Nenhum exemplar seu completa essa lista ainda.")
    return put(con, user_id, storage_id, ids)


def where(con: sqlite3.Connection, user_id: int) -> dict[int, dict]:
    """Exemplar → o lugar dele (id, nome, tipo, cor, página e bolso), da coleção da conta."""
    return {r["collection_id"]: {"id": r["storage_id"], "name": r["name"], "container": r["container"], "color": r["color"],
                                 "page": r["page"], "slot": r["slot"]}
            for r in con.execute("SELECT sc.*, s.name, s.container, s.color FROM storage_copies sc JOIN storages s ON s.id = sc.storage_id"
                                 " WHERE s.user_id = ?", (user_id,))}


def as_json(settings: Settings, con: sqlite3.Connection, st: sqlite3.Row, full: bool = False) -> dict:
    """O lugar para a página: o nome, o tipo, a cor, a foto, quantos exemplares e o valor de hoje; com `full`, os exemplares
    (a carta, o acabamento, o idioma, a página e o bolso, o recorte do scan e a capa da mídia)."""
    from .feed import _card_img

    rows = con.execute(
        "SELECT sc.page, sc.slot, c.id, c.card_id, c.foil, c.lang, c.crop, c.run_id, c.condition, k.name, k.version, k.set_code,"
        " k.number, k.rarity, k.image_normal, k.usd, k.usd_foil, k.game, r.dir AS run_dir,"
        " (SELECT COALESCE(m.poster, m.file) FROM copy_media m WHERE m.collection_id = c.id AND m.file != ''"
        "  ORDER BY m.cover DESC, m.id LIMIT 1) AS media"
        " FROM storage_copies sc JOIN collection c ON c.id = sc.collection_id JOIN cards k ON k.id = c.card_id"
        " LEFT JOIN runs r ON r.id = c.run_id WHERE sc.storage_id = ?"
        " ORDER BY sc.page IS NULL, sc.page, sc.slot, c.id", (st["id"],)).fetchall()
    value = sum(db.price_usd(r, bool(r["foil"])) or 0 for r in rows)
    out = {"id": st["id"], "game": st["game"], "name": st["name"], "container": st["container"],
           "color": st["color"] or DEFAULT_COLORS[st["container"]], "photo": f"/guardados/{st['photo']}" if st["photo"] else None,
           "run": st["run_id"], "layout": json.loads(st["layout"]) if st["layout"] else None,
           "copies": len(rows), "value": round(value, 2), "pages": max((r["page"] or 0 for r in rows), default=0)}
    top = sorted(rows, key=lambda r: -(db.price_usd(r, bool(r["foil"])) or 0))[:3]
    img = lambda r: _card_img(settings, r["set_code"], r["card_id"], r["image_normal"])  # noqa: E731
    out["cover"] = [{"card": r["card_id"], "img": img(r)} for r in top]
    if full:
        out["items"] = [{"copy": r["id"], "card": r["card_id"], "name": db.display_name(r), "set": r["set_code"],
                         "number": r["number"], "foil": bool(r["foil"]), "lang": r["lang"], "page": r["page"], "slot": r["slot"],
                         "price": db.price_usd(r, bool(r["foil"])), "img": img(r),
                         "crop": f"/runs/{r['run_id']}/{r['crop']}" if r["crop"] and r["run_id"] else None,
                         "media": f"/media/{r['media']}" if r["media"] else None} for r in rows]
    return out
