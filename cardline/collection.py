"""Coleção: registra as cartas de um run (substituindo as anteriores dele), correções e cartas avulsas."""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections import Counter
from pathlib import Path

from . import db, games
from .config import Settings
from .foil import assign_foils
from .money import money_for


def load_scan(run_dir: Path) -> dict:
    return json.loads((run_dir / "scan.json").read_text())


def save_scan(run_dir: Path, scan: dict) -> None:
    (run_dir / "scan.json").write_text(json.dumps(scan, indent=2, ensure_ascii=False))


def register(con: sqlite3.Connection, run_id: int, scan: dict) -> None:
    """Grava as cartas do scan como as cartas do run, na coleção do dono dele.

    Cada cópia fica ligada à carta do scan (`scan_uid`) e é atualizada no lugar, então o id dela não muda (uma
    negociação aponta para ele). O que a pessoa fez na coleção vale: a carta removida ou trocada não volta
    (`collection_out`), e o acabamento e o idioma corrigidos ficam, a não ser que a pipeline troque a carta."""
    user_id = con.execute("SELECT user_id FROM runs WHERE id = ?", (run_id,)).fetchone()["user_id"]
    with con:
        if not con.in_transaction:
            con.execute("BEGIN IMMEDIATE")  # uma troca concluída ao mesmo tempo não pode cair no meio
        out = {r[0] for r in con.execute("SELECT scan_uid FROM collection_out WHERE run_id = ?", (run_id,))}
        rows = con.execute("SELECT * FROM collection WHERE run_id = ?", (run_id,)).fetchall()
        seen = Counter(r["scan_uid"] for r in rows if r["scan_uid"])
        # um scan_uid repetido não identifica a cópia (um scan com defeito deu o mesmo número a várias cartas)
        by_uid = {r["scan_uid"]: r for r in rows if r["scan_uid"] and seen[r["scan_uid"]] == 1}
        kept: set[int] = set()
        catalog: dict[str, sqlite3.Row | None] = {}
        for c in scan["cards"]:
            uid = card_uid(c)
            if uid in out:
                continue
            # a foil numa impressão que não tem foil não entra na coleção (o scan de antes do catálogo dizer, ou a estrela do
            # rodapé numa impressão sem foil); a impressão só foil sem foil é a impressão errada, e fica para conferir
            entry = catalog.setdefault(c["card_id"], db.card(con, c["card_id"]))
            foil = bool(c["foil"]) and not (entry is not None and db.never_foil(entry))
            row = by_uid.get(uid)
            if row is None or row["id"] in kept or row["card_id"] != c["card_id"]:
                # a mesma carta no mesmo momento do vídeo é a mesma cópia (as de antes do scan_uid e as de um scan
                # com outros números); senão, a cópia deste número, que a pipeline corrigiu para outra carta
                same = next((r for r in rows if r["id"] not in kept and r["card_id"] == c["card_id"]
                             and r["video_time"] == c["t"]), None)
                row = same or (row if row is not None and row["id"] not in kept else None)
            place = (c["pack"], c["slot"], c["t"], c.get("t_end"), uid)
            if row is None:
                con.execute(
                    "INSERT INTO collection(card_id, foil, lang, price_usd, added_at, pack, slot, video_time, video_end, scan_uid,"
                    " run_id, user_id, crop) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (c["card_id"], int(foil), c.get("lang"), c.get("price_usd"), scan["scanned_at"], *place,
                     run_id, user_id, c.get("crop")))
                continue
            kept.add(row["id"])
            if row["edited_at"] and row["card_id"] == c["card_id"]:
                con.execute("UPDATE collection SET pack = ?, slot = ?, video_time = ?, video_end = ?, scan_uid = ?, crop = ? WHERE id = ?",
                            (*place, c.get("crop"), row["id"]))
            else:
                con.execute(
                    "UPDATE collection SET card_id = ?, foil = ?, lang = ?, price_usd = ?, added_at = ?, edited_at = NULL,"
                    " pack = ?, slot = ?, video_time = ?, video_end = ?, scan_uid = ?, crop = ? WHERE id = ?",
                    (c["card_id"], int(foil), c.get("lang"), c.get("price_usd"), scan["scanned_at"], *place,
                     c.get("crop"), row["id"]))
        con.executemany("DELETE FROM collection WHERE id = ?", [(r["id"],) for r in rows if r["id"] not in kept])


def unregister(con: sqlite3.Connection, run_id: int) -> int:
    """Tira da coleção as cópias que a pipeline registrou (o cadastro passou a ficar fora da coleção). Sem a marca de
    `collection_out`: ligar o registro de novo traz as cartas de volta. Devolve quantas saíram."""
    with con:
        return con.execute("DELETE FROM collection WHERE run_id = ?", (run_id,)).rowcount


def backfill_crops(con: sqlite3.Connection, root: Path) -> int:
    """As cópias de antes do recorte (`collection.crop`) ganham o recorte do scan da pipeline delas. Roda na partida do servidor
    e só mexe no que ainda não tem; devolve quantas cópias preencheu."""
    todo = con.execute("SELECT DISTINCT c.run_id, r.dir FROM collection c JOIN runs r ON r.id = c.run_id"
                       " WHERE c.crop IS NULL AND c.scan_uid IS NOT NULL").fetchall()
    filled = 0
    for run_id, folder in todo:
        try:
            scan = load_scan(root / folder)
        except (OSError, ValueError):
            continue
        crops = {card_uid(c): c["crop"] for c in scan.get("cards", []) if c.get("crop")}
        with con:
            for uid, crop in crops.items():
                if (root / folder / crop).is_file():
                    filled += con.execute("UPDATE collection SET crop = ? WHERE run_id = ? AND scan_uid = ? AND crop IS NULL",
                                          (crop, run_id, uid)).rowcount
    return filled


# --- a coleção editada pelo dono: cópias avulsas, acabamento, idioma, carta e remoção ---------------------------


def copy_of(con: sqlite3.Connection, user_id: int, copy_id: int) -> sqlite3.Row:
    row = con.execute("SELECT * FROM collection WHERE id = ? AND user_id = ?", (copy_id, user_id)).fetchone()
    if row is None:
        raise LookupError("Essa cópia não está na sua coleção.")
    return row


def check_finish(card, foil: bool) -> None:
    """Recusa o acabamento que a impressão não tem no catálogo (`db.finish_of`): a que só sai foil não fica normal, e a que
    nunca sai foil (no Pokémon, a que não tem reverse holo) não fica foil."""
    game = games.get(card["game"])
    if not foil and db.always_foil(card):
        if card["rarity"] in game.foil_only:
            raise ValueError(f"{game.rarity_label(card['rarity'])} é sempre {game.foil_label.lower()}.")
        raise ValueError(f"Esta impressão só existe em {game.foil_label.lower()}.")
    if foil and db.never_foil(card):
        raise ValueError(f"Esta impressão não existe em {game.foil_label.lower()}.")


def _finish(card: sqlite3.Row, foil: bool, lang: str | None, check: bool = True) -> tuple[bool, str | None]:
    """O acabamento e o idioma que valem para a carta (`check_finish`; sem `check`, o acabamento que a cópia já tinha fica)."""
    game = games.get(card["game"])
    if check:
        check_finish(card, foil)
    lang = lang or None
    if lang not in (None, "pt") or (lang and lang not in game.langs):
        raise ValueError(f"{game.name} não tem cópia nesse idioma no cardline.")
    return foil, lang


def add_copies(con: sqlite3.Connection, user_id: int, card_id: str, foil: bool, lang: str | None, qty: int,
               condition: str | None = None) -> list[int]:
    """Cartas avulsas (compra, troca fora do cardline...), pelo preço de mercado de hoje."""
    card = db.card(con, card_id)
    if card is None:
        raise LookupError("Essa carta não está no catálogo.")
    if not 1 <= qty <= 99:
        raise ValueError("Adicione de 1 a 99 cópias por vez.")
    foil, lang = _finish(card, foil or db.always_foil(card), lang)
    if condition and condition not in db.CONDITIONS:
        raise ValueError("Escolha o estado entre NM, LP, MP, HP e DMG.")
    with con:
        ids = [con.execute("INSERT INTO collection(card_id, foil, lang, price_usd, added_at, user_id, condition, condition_by)"
                           " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                           (card_id, int(foil), lang, db.price_usd(card, foil), db.now(), user_id, condition or None,
                            "pessoa" if condition else None)).lastrowid
               for _ in range(qty)]
    return ids


def _day_of(con: sqlite3.Connection, row: sqlite3.Row) -> str:
    """O dia em que a cópia entrou: o da abertura (ou do cadastro) para as de pipeline."""
    if row["run_id"]:
        from .pipeline import opening_day

        return opening_day(con.execute("SELECT * FROM runs WHERE id = ?", (row["run_id"],)).fetchone())
    return row["added_at"][:10]


def edit_copy(con: sqlite3.Connection, user_id: int, copy_id: int, card_id: str | None = None,
              foil: bool | None = None, lang: str | None = None, condition: str | None = None) -> sqlite3.Row:
    """Corrige uma cópia na coleção. O preço de quando ela entrou passa a ser o do acabamento certo naquele dia; a
    pipeline e o vídeo continuam como foram (a correção de lá é na página da pipeline). `condition` é o estado de
    conservação ("" tira o estado); dado aqui, é da pessoa, mesmo que a IA tenha sugerido o mesmo."""
    row = copy_of(con, user_id, copy_id)
    if condition is not None:
        if condition and condition not in db.CONDITIONS:
            raise ValueError("Escolha o estado entre NM, LP, MP, HP e DMG.")
        if (condition or None, "pessoa" if condition else None) != (row["condition"], row["condition_by"]):
            with con:
                con.execute("UPDATE collection SET condition = ?, condition_by = ? WHERE id = ?",
                            (condition or None, "pessoa" if condition else None, copy_id))
    card = db.card(con, card_id or row["card_id"])
    if card is None:
        raise LookupError("Essa carta não está no catálogo.")
    if card["game"] != db.card(con, row["card_id"])["game"]:
        raise ValueError("A carta nova tem de ser do mesmo jogo.")
    # a cópia de antes do catálogo dizer o acabamento (a holo do Pokémon marcada como reverse) continua editável no resto
    same = foil is None and card["id"] == row["card_id"]
    if foil is None:  # sem pedir outro acabamento, a cópia fica como estava (ou foil, se a carta nova só existe assim)
        foil = bool(row["foil"]) or db.always_foil(card)
    foil, lang = _finish(card, foil, row["lang"] if lang is None else lang, check=not same)
    if (card["id"], foil, lang) != (row["card_id"], bool(row["foil"]), row["lang"]):
        price = row["price_usd"]
        if (card["id"], foil) != (row["card_id"], bool(row["foil"])):
            price = db.price_on(con, card["id"], foil, _day_of(con, row))
        with con:
            con.execute("UPDATE collection SET card_id = ?, foil = ?, lang = ?, price_usd = ?, edited_at = ? WHERE id = ?",
                        (card["id"], int(foil), lang, price, db.now(), copy_id))
    return copy_of(con, user_id, copy_id)


def leave(con: sqlite3.Connection, row: sqlite3.Row, reason: str) -> None:
    """Tira a cópia da coleção (sem abrir transação: quem chama abre). A de pipeline deixa a marca em
    `collection_out`, para reprocessar a pipeline não trazer a carta de volta."""
    if row["run_id"] and row["scan_uid"]:
        con.execute("INSERT OR REPLACE INTO collection_out(run_id, scan_uid, user_id, reason, at) VALUES (?, ?, ?, ?, ?)",
                    (row["run_id"], row["scan_uid"], row["user_id"], reason, db.now()))
    con.execute("DELETE FROM collection WHERE id = ?", (row["id"],))


def remove_copy(con: sqlite3.Connection, user_id: int, copy_id: int) -> sqlite3.Row:
    row = copy_of(con, user_id, copy_id)
    with con:
        leave(con, row, "removida")
    return row


def link_uids(settings: Settings, con: sqlite3.Connection) -> int:
    """Liga as cópias de antes do `scan_uid` às cartas do scan.json (a mesma carta no mesmo momento do vídeo), para
    a remoção e a troca delas valerem também depois de reprocessar. Roda quando o servidor sobe; devolve quantas."""
    linked = 0
    runs = con.execute("SELECT DISTINCT r.id, r.dir FROM collection c JOIN runs r ON r.id = c.run_id"
                       " WHERE c.scan_uid IS NULL").fetchall()
    for run in runs:
        try:
            cards = load_scan(settings.root / run["dir"])["cards"]
        except (OSError, ValueError):
            continue
        with con:
            for r in con.execute("SELECT id, card_id, video_time FROM collection WHERE run_id = ? AND scan_uid IS NULL",
                                 (run["id"],)).fetchall():
                taken = {x[0] for x in con.execute("SELECT scan_uid FROM collection WHERE run_id = ?", (run["id"],))}
                c = next((c for c in cards if c["card_id"] == r["card_id"] and c["t"] == r["video_time"]
                          and card_uid(c) not in taken), None)
                if c:
                    con.execute("UPDATE collection SET scan_uid = ? WHERE id = ?", (card_uid(c), r["id"]))
                    linked += 1
    return linked


def _game(scan: dict) -> games.Game:
    return games.get(scan.get("game"))


def _pack_size(settings: Settings, scan: dict) -> int:
    return games.pack_size(settings, _game(scan))


def _fill(c: dict, row) -> None:
    c.update(
        card_id=row["id"], set=row["set_code"], number=row["number"], name=row["name"], name_pt=row["name_pt"],
        version=row["version"], rarity=row["rarity"], ink=row["ink"], finish=db.finish(row),
    )


def foil_hints(scan: dict) -> list[dict]:
    """As cartas que a detecção de foil sugere (ainda sem acabamento decidido): vão para "Para conferir"."""
    from .foilvision import hint

    return [c for c in scan.get("cards", []) if hint(scan, c)]


def to_review(scan: dict) -> int:
    """Quantos itens esperam a pessoa conferir: o que o reconhecimento viu sem certeza e as sugestões de foil."""
    return len(scan.get("unsure", [])) + len(foil_hints(scan))


def card_uid(c: dict) -> str:
    """Identificador estável da carta no scan (a posição muda quando outra carta sai ou entra)."""
    if c.get("uid"):
        return c["uid"]
    if c.get("crop"):  # scans antigos: o recorte tem o número original da carta
        return Path(c["crop"]).stem
    return f"m{c['t']:g}-{c['card_id'][-6:]}"


AUTO_FOIL = ("booster", "posição")  # foil deduzida pelo sistema (não pela raridade nem à mão)


def _forget_price(c: dict) -> None:
    """Outro acabamento/carta: o preço da abertura é recalculado (pelo dia da abertura) ao reprocessar."""
    c.pop("price_usd", None)
    c.pop("price_key", None)


def _set_foil(scan: dict, c: dict, foil: bool, row) -> bool:
    """Marca ou desmarca a carta como foil à mão (`row`: a impressão no catálogo; fora dele, o que o scan guardou); devolve se
    algum acabamento mudou."""
    check_finish(row or {"game": _game(scan).key, "rarity": c.get("rarity"), "finish": c.get("finish")}, foil)
    changed = c["foil"] != foil
    c["foil"], c["foil_reason"] = foil, "manual"
    if changed:
        _forget_price(c)
    if foil and scan.get("kind", "abertura") == "abertura":  # um booster tem uma foil: a dedução em outra carta sai
        for other in scan["cards"]:
            if other is not c and other["pack"] == c["pack"] and other["foil"] and other.get("foil_reason") in AUTO_FOIL:
                other["foil"], other["foil_reason"] = False, None
                _forget_price(other)
                changed = True
    return changed


def set_card_foil(settings: Settings, run_dir: Path, uid: str, foil: bool) -> bool:
    """Edita o acabamento de uma carta da pipeline; devolve se mudou algo (aí é preciso reprocessar)."""
    scan = load_scan(run_dir)
    c = next((c for c in scan["cards"] if card_uid(c) == uid), None)
    if c is None:
        raise LookupError("Carta não encontrada nesta pipeline.")
    changed = _set_foil(scan, c, foil, db.card(db.connect(settings.db_path), c["card_id"]))
    _renumber(scan, _pack_size(settings, scan))
    save_scan(run_dir, scan)
    return changed


def set_card_lists(run_dir: Path, uid: str, ids: list[int] | None) -> bool:
    """As listas em que a abertura marca a carta como nova (vale no vídeo): as que a pessoa escolheu ([] tira a marcação)
    ou, com None, as automáticas. Devolve se mudou."""
    scan = load_scan(run_dir)
    c = next((c for c in scan["cards"] if card_uid(c) == uid), None)
    if c is None:
        raise LookupError("Carta não encontrada nesta pipeline.")
    before = (c.get("lists"), c.get("lists_edited"))
    if ids is None:
        c.pop("lists", None)
        c.pop("lists_edited", None)
    else:
        c["lists"], c["lists_edited"] = list(dict.fromkeys(ids)), True
    save_scan(run_dir, scan)
    return before != (c.get("lists"), c.get("lists_edited"))


def carry_edits(settings: Settings, run_dir: Path, old: dict) -> int:
    """Identificar as cartas de novo (reprocessar do começo) não joga fora o que a pessoa fez na identificação anterior:
    a carta removida, a trocada por outra, o acabamento marcado à mão e as listas marcadas voltam na carta do mesmo número
    e do mesmo instante do vídeo; e o item para conferir que ela resolveu (a carta que ela disse, mesmo que depois removida)
    ou descartou não volta para conferir (a #88 em 23/10: o buraco que o dono disse ser The Brothers' War e removeu voltou).
    Só vale com os mesmos sets (outros sets são outra identificação: aí as correções se perdem, como a página avisa).
    Devolve quantas edições voltaram."""
    new = load_scan(run_dir)
    if sorted(old.get("sets", [])) != sorted(new.get("sets", [])):
        return 0
    same = lambda a, b: card_uid(a) == card_uid(b) and abs(a["t"] - b["t"]) < 0.4  # noqa: E731
    con, n = db.connect(settings.db_path), 0
    decided = [(o, "removed" if o.get("removed_at") else "cards") for o in old["cards"] + old.get("removed", []) if o.get("from_unsure")]
    for o, where in decided + [(o, "dismissed") for o in old.get("dismissed", [])]:
        u = next((u for u in new.get("unsure", []) if same(o, u)), None)
        if u is not None:
            new["unsure"].remove(u)
            new.setdefault(where, []).append(o)
            n += 1
    for gone in old.get("removed", []):
        c = next((c for c in new["cards"] if same(gone, c)), None)
        if c is not None:
            new["cards"].remove(c)
            c.update(uid=card_uid(c), removed_at=gone.get("removed_at") or db.now())
            new.setdefault("removed", []).append(c)
            n += 1
    for o in old["cards"]:
        c = next((c for c in new["cards"] if same(o, c)), None)
        if c is None:
            continue
        if o.get("manual") and o["card_id"] != c["card_id"] and (row := db.card(con, o["card_id"])) is not None:
            _fill(c, row)
            c["manual"] = True
            c.pop("check", None)
            c["lang"] = o.get("lang") if o.get("lang") and row["image_pt"] else None
            _forget_price(c)
            n += 1
        if o.get("foil_reason") == "manual":
            try:
                _set_foil(new, c, o["foil"], db.card(con, c["card_id"]))
                n += 1
            except ValueError:
                pass
        if o.get("lists_edited"):
            c["lists"], c["lists_edited"] = o.get("lists", []), True
            n += 1
    if n:
        _renumber(new, _pack_size(settings, new))
        save_scan(run_dir, new)
    return n


def swap_card(settings: Settings, run_dir: Path, uid: str, card_id: str) -> bool:
    """Troca a carta identificada por outra do mesmo jogo; o recorte, o instante e o idioma (se a outra também tem a
    imagem em português) ficam. Devolve se mudou (aí é preciso reprocessar)."""
    scan = load_scan(run_dir)
    c = next((c for c in scan["cards"] if card_uid(c) == uid), None)
    if c is None:
        raise LookupError("Carta não encontrada nesta pipeline.")
    if c["card_id"] == card_id:
        return False
    game = _game(scan)
    row = db.card(db.connect(settings.db_path), card_id)
    if row is None or row["game"] != game.key:
        raise LookupError(f"Carta não encontrada no catálogo de {game.short}.")
    _fill(c, row)
    c["manual"] = True
    c.pop("check", None)  # a conferência com IA era sobre a carta antiga
    c.pop("lists", None)  # as listas marcadas eram da carta antiga: voltam as automáticas
    c.pop("lists_edited", None)
    if c.get("lang") and not row["image_pt"]:
        c["lang"] = None
    if db.always_foil(row):
        c["foil"], c["foil_reason"] = True, db.foil_reason(row)
    elif c.get("foil_reason") in ("raridade", "catálogo") or (c["foil"] and db.never_foil(row)):  # a nova impressão não tem aquele acabamento
        c["foil"], c["foil_reason"] = False, None
    _forget_price(c)
    _renumber(scan, _pack_size(settings, scan))
    save_scan(run_dir, scan)
    return True


def card_options(con: sqlite3.Connection, scan: dict, c: dict, limit: int = 5) -> list[tuple[sqlite3.Row, str]]:
    """As sugestões para trocar uma carta, a mais provável primeiro, cada uma com o porquê: o que a IA leu, a mesma
    carta em outra versão (reimpressão, outra arte do set) e as outras parecidas que o reconhecimento viu ali."""
    seen, out = {c["card_id"]}, []
    where = "na foto" if scan.get("photo") else "no vídeo"

    def take(row, why: str) -> None:
        if row is not None and row["id"] not in seen and len(out) < limit:
            seen.add(row["id"])
            out.append((row, why))

    check = c.get("check") or {}
    if check.get("status") == "divergente" and check.get("number"):
        take(con.execute("SELECT * FROM cards WHERE set_code = ? AND (number = ? OR ltrim(number, '0') = ltrim(?, '0'))",
                         (c["set"], str(check["number"]), str(check["number"]))).fetchone(), "O número que a IA leu")
    same = con.execute("SELECT * FROM cards WHERE game = ? AND name = ? AND version IS ? AND id != ?"
                       " ORDER BY set_code = ? DESC, set_code, sort_number", (_game(scan).key, c["name"], c.get("version"),
                                                                              c["card_id"], c["set"])).fetchall()
    for row in same[:3]:
        take(row, "Outra versão desta carta" if row["set_code"] == c["set"] else "A mesma carta em outro set")
    for alt in c.get("alternatives") or []:
        take(db.card(con, alt["card_id"]), f"Também parecida {where}")
    return out


def resolve_unsure(settings: Settings, run_dir: Path, uid: str, card_id: str, foil: bool = False) -> dict:
    """A pessoa disse qual carta é um item para conferir: ele vira uma carta da pipeline, corrigida à mão, no lugar
    (instante, recorte) em que o reconhecimento a viu. As outras sugestões ficam como alternativas."""
    scan = load_scan(run_dir)
    item = next((u for u in scan.get("unsure", []) if u["uid"] == uid), None)
    if item is None:
        raise LookupError("Este item para conferir não está mais na pipeline.")
    game = _game(scan)
    row = db.card(db.connect(settings.db_path), card_id)
    if row is None or row["game"] != game.key:
        raise LookupError(f"Carta não encontrada no catálogo de {game.short}.")
    c = {"uid": uid, "t": item["t"], "crop": item.get("crop"), "quad": item.get("quad"), "inliers": None, "frames": 0,
         "foil": False, "foil_reason": None, "lang": None, "manual": True, "from_unsure": item["reason"],
         "alternatives": [o for o in item.get("candidates", []) if o.get("card_id") != card_id]}
    _fill(c, row)
    scan["unsure"].remove(item)
    scan["cards"].append(c)
    if db.always_foil(row):
        c["foil"], c["foil_reason"] = True, db.foil_reason(row)
    elif foil:
        _set_foil(scan, c, True, row)
    _renumber(scan, _pack_size(settings, scan))
    save_scan(run_dir, scan)
    return c


def dismiss_unsure(run_dir: Path, uid: str, restore: bool = False) -> None:
    """Descarta um item para conferir (vai para `dismissed`), ou o traz de volta com `restore`."""
    scan = load_scan(run_dir)
    src, dst = ("dismissed", "unsure") if restore else ("unsure", "dismissed")
    item = next((u for u in scan.get(src, []) if u["uid"] == uid), None)
    if item is None:
        raise LookupError("Este item para conferir não está mais na pipeline.")
    scan[src].remove(item)
    scan.setdefault(dst, []).append(item)
    scan[dst].sort(key=lambda u: (u["t"], u["uid"]))
    save_scan(run_dir, scan)


def remove_card(settings: Settings, run_dir: Path, uid: str) -> dict:
    """Tira a carta da identificação; ela fica em `removed` para poder ser restaurada."""
    scan = load_scan(run_dir)
    c = next((c for c in scan["cards"] if card_uid(c) == uid), None)
    if c is None:
        raise LookupError("Carta não encontrada nesta pipeline.")
    scan["cards"].remove(c)
    c.update(uid=uid, removed_at=db.now())
    scan.setdefault("removed", []).append(c)
    _renumber(scan, _pack_size(settings, scan))
    save_scan(run_dir, scan)
    return c


def restore_card(settings: Settings, run_dir: Path, uid: str) -> dict:
    scan = load_scan(run_dir)
    c = next((c for c in scan.get("removed", []) if card_uid(c) == uid), None)
    if c is None:
        raise LookupError("Carta removida não encontrada nesta pipeline.")
    scan["removed"].remove(c)
    c.pop("removed_at", None)
    scan["cards"].append(c)
    _renumber(scan, _pack_size(settings, scan))
    save_scan(run_dir, scan)
    return c


def repeated(cards: list[dict]) -> dict[int, int]:
    """Cartas que já tinham aparecido antes no vídeo (a mesma carta, foil ou não): índice → índice da 1ª aparição."""
    first: dict[str, int] = {}
    out = {}
    for i in sorted(range(len(cards)), key=lambda i: cards[i]["t"]):
        if cards[i]["card_id"] in first:
            out[i] = first[cards[i]["card_id"]]
        else:
            first[cards[i]["card_id"]] = i
    return out


def remove_repeated(settings: Settings, run_dir: Path) -> list[dict]:
    """Sanitiza: tira as cartas repetidas, deixando a primeira aparição de cada uma (vão para `removed`)."""
    scan = load_scan(run_dir)
    gone = [scan["cards"][i] for i in sorted(repeated(scan["cards"]))]
    if gone:
        now = db.now()
        for c in gone:
            c.update(uid=card_uid(c), removed_at=now)
        scan["cards"] = [c for c in scan["cards"] if not any(c is g for g in gone)]
        scan.setdefault("removed", []).extend(gone)
        _renumber(scan, _pack_size(settings, scan))
        save_scan(run_dir, scan)
    return gone


def _renumber(scan: dict, pack_size: int) -> None:
    """Reordena pelo vídeo e refaz boosters e foil (a composição de cada booster pode ter mudado)."""
    cards = scan["cards"]
    cards.sort(key=lambda c: c["t"])
    booster = scan.get("kind", "abertura") == "abertura"
    for i, c in enumerate(cards):
        c["pack"], c["slot"] = (i // pack_size + 1, i % pack_size + 1) if booster else (None, i + 1)
        if c.get("t_end") is None or c["t_end"] < c["t"]:  # o fim de verdade vem do scan; a carta posta à mão vai até a seguinte
            c["t_end"] = cards[i + 1]["t"] if i + 1 < len(cards) else scan["duration"]
    if not booster:  # cadastro: sem booster, a foil é só por raridade ou à mão
        return
    manual = {c["pack"] for c in cards if c.get("foil_reason") == "manual"}  # escolha manual vale para o booster
    if scan.get("game", "lorcana") == "lorcana":  # nos outros jogos a foil fica como a pessoa marcou
        assign_foils([c for c in cards if c["pack"] not in manual], pack_size)


def edit_scan(
    settings: Settings,
    run_dir: Path,
    index: int | None,
    card_ref: str | None = None,
    foil: bool | None = None,
    remove: bool = False,
    add_at: float | None = None,
) -> str:
    """Corrige o resultado da identificação (carta errada, foil, carta a mais ou faltando).

    Só muda o `scan.json`: os passos seguintes (preço, coleção, vídeo) ficam desatualizados até o
    run ser executado de novo a partir dali.
    """
    scan = load_scan(run_dir)
    cards = scan["cards"]
    con = db.connect(settings.db_path)
    if add_at is not None:
        if not card_ref:
            raise SystemExit("--at precisa de --card com a carta a inserir.")
        c = {"uid": uuid.uuid4().hex[:8], "t": add_at, "foil": bool(foil), "foil_reason": "manual" if foil else None,
             "quad": None, "crop": None, "inliers": None, "frames": 0, "alternatives": [], "manual": True}
        _fill(c, db.resolve_card(con, card_ref))
        cards.append(c)
        action = "Adicionada"
    else:
        if index is None or not 1 <= index <= len(cards):
            raise SystemExit(f"Informe o número da carta (1 a {len(cards)}), como aparece na página.")
        c = cards[index - 1]
        if remove:
            c = remove_card(settings, run_dir, card_uid(c))
            return f"Removida: {db.display_name(c)} (dá para restaurar na página)"
        else:
            if card_ref:
                _fill(c, db.resolve_card(con, card_ref))
                c["manual"] = True
                c.pop("check", None)  # a conferência era sobre a carta antiga
                _forget_price(c)
            if foil is not None:
                try:
                    _set_foil(scan, c, foil, db.card(con, c["card_id"]))
                except ValueError as e:
                    raise SystemExit(str(e)) from e
            action = "Corrigida"
    if db.always_foil(db.card(con, c["card_id"])):
        c["foil"] = True
    _renumber(scan, _pack_size(settings, scan))
    save_scan(run_dir, scan)
    where = f" como #{cards.index(c) + 1} (a numeração das seguintes mudou)" if action == "Adicionada" else ""
    return f"{action}{where}: {db.display_name(c)}{' (foil)' if c['foil'] else ''}"


def add(settings: Settings, card_ref: str, foil: bool, qty: int) -> None:
    """Carta obtida fora de vídeo (troca, compra avulsa...)."""
    con = db.connect(settings.db_path)
    row = db.resolve_card(con, card_ref)
    foil = foil or db.always_foil(row)
    try:
        check_finish(row, foil)
    except ValueError as e:
        raise SystemExit(str(e)) from e
    price = db.price_usd(row, foil)
    from .auth import admin

    boss = admin(con, settings)  # pela linha de comando, a carta é do administrador
    user_id = boss.id if boss else None
    with con:
        con.executemany(
            "INSERT INTO collection(card_id, foil, price_usd, added_at, user_id) VALUES (?, ?, ?, ?, ?)",
            [(row["id"], int(foil), price, db.now(), user_id)] * qty,
        )
    if user_id is not None:
        db.record_value(con, user_id)
    print(f"Adicionada: {qty}× {db.display_name(row)} ({row['set_code']}/{row['number']}){' foil' if foil else ''}"
          f" — {money_for(settings).fmt(price)} cada")


def fix_finishes(settings: Settings, apply: bool = False, to_foil: bool = True) -> list[dict]:
    """Acerta o acabamento guardado antes de o catálogo dizer quais a impressão tem (`db.valid_foil`): nos scan.json das
    pipelines (senão o reprocessamento traz de volta) e nas cópias da coleção (com o preço do dia em que ela entrou). Sem
    `apply`, só diz o que mudaria; aplicando, guarda o que mudou em `data/backups/` (para desfazer à mão). Sem `to_foil`, só tira
    a foil da impressão que não tem foil: a impressão só foil guardada como normal costuma ser a impressão errada (a promo no
    lugar da comum), e virar foil mentiria o acabamento."""
    con = db.connect(settings.db_path)
    rows: dict[str, sqlite3.Row | None] = {}
    entry = lambda cid: rows.setdefault(cid, db.card(con, cid))  # noqa: E731
    changes: list[dict] = []
    for run in con.execute("SELECT id, dir, user_id FROM runs WHERE dir IS NOT NULL ORDER BY id").fetchall():
        folder = settings.root / run["dir"]
        if not (folder / "scan.json").exists():
            continue
        scan = load_scan(folder)
        touched = False
        for c in scan.get("cards", []):
            row = entry(c["card_id"])
            if row is None or db.valid_foil(row, c.get("foil", False)) == bool(c.get("foil", False)) or (not to_foil and not c.get("foil")):
                continue
            foil = db.valid_foil(row, c.get("foil", False))
            changes.append({"where": "pipeline", "run": run["id"], "user": run["user_id"], "uid": card_uid(c), "card": c["card_id"],
                            "name": db.display_name(row), "foil": (bool(c["foil"]), foil), "reason": c.get("foil_reason")})
            c["foil"], c["foil_reason"], touched = foil, db.foil_reason(row) if foil else None, True
        if touched and apply:
            save_scan(folder, scan)
    for copy in con.execute("SELECT * FROM collection ORDER BY id").fetchall():
        row = entry(copy["card_id"])
        if row is None or db.valid_foil(row, copy["foil"]) == bool(copy["foil"]) or (not to_foil and not copy["foil"]):
            continue
        foil = db.valid_foil(row, copy["foil"])
        changes.append({"where": "coleção", "copy": copy["id"], "user": copy["user_id"], "card": copy["card_id"],
                        "name": db.display_name(row), "foil": (bool(copy["foil"]), foil), "price_usd": copy["price_usd"]})
        if apply:
            with con:
                con.execute("UPDATE collection SET foil = ?, price_usd = ? WHERE id = ?",
                            (int(foil), db.price_on(con, copy["card_id"], foil, _day_of(con, copy)) or copy["price_usd"], copy["id"]))
    if apply and changes:
        folder = settings.db_path.parent / "backups"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"acabamentos-{db.now()[:19].replace(':', '')}.json").write_text(json.dumps(changes, ensure_ascii=False, indent=1))
        for user in {c["user"] for c in changes if c["where"] == "coleção" and c["user"] is not None}:
            db.record_value(con, user)
    return changes
