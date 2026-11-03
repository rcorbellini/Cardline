"""O feed do Início: o que as pessoas que você segue fizeram, um card por acontecimento.

- **Pipeline concluída** (abertura, cadastro, registro de selados, exportação de uma lista): nasce da própria tabela `runs` (`sync_runs`), na
  primeira vez que ela fica pronta, então reprocessar não cria outro card nem muda a hora. Cópia para os parceiros e
  cadastro fora da coleção não entram.
- **Lista que avançou** (25, 50, 75 e 100%): conferida quando a coleção da pessoa muda (`db.record_value`). Na primeira
  vez que uma lista é vista, o que ela já tinha fica só marcado (`silent`), para não aparecer como conquista.
- **Marcos da coleção** (cartas e valor): quando passa de um número redondo pela primeira vez. O primeiro dia da
  pessoa no jogo também só marca (o card da pipeline já conta o cadastro).
- **Troca concluída** (`sync_trades`): um card só para as duas pessoas (o dono do card é quem abriu a negociação, e a
  outra fica em `data.other`), com o que cada uma entregou e o preço de mercado do dia da troca. Aparece só para quem
  pode ver as duas contas, e a negociação em andamento nunca entra.

O card só aparece para quem pode ver a conta (`auth.can_view`, sem o acesso do administrador), e a reação de um
toque (🔥) avisa o dono do card no sino (na troca, as duas pessoas). Os comentários (`comment`) também avisam, e quem
escreveu, o dono do card e o administrador apagam.
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from datetime import datetime, timedelta

from . import auth, db, games, notify

CARD_STEPS = (100, 250, 500, 1000, 2500, 5000, 10000, 25000)  # cartas na coleção de um jogo
USD_STEPS = (100, 250, 500, 1000, 2500, 5000, 10000, 25000, 50000, 100000)  # valor (cartas e selados), em dólar como os preços
LIST_STEPS = (25, 50, 75, 100)
LIST_MIN = 10  # lista menor que isso não vira card (dez cartas: um avanço de 25% seria uma carta e meia)
RUN_KINDS = ("abertura", "cadastro", "lacrados", "deck")


def sync_runs(con: sqlite3.Connection) -> None:
    """Cria o card de cada pipeline pronta que ainda não tem, com a hora em que ela terminou. Barato (um INSERT só), então
    roda a cada leitura do feed: vale também para as pipelines rodadas pela linha de comando."""
    with con:
        con.execute(
            "INSERT OR IGNORE INTO events(user_id, game, kind, ref, run_id, created_at)"
            " SELECT user_id, COALESCE(game, 'lorcana'), 'run', CAST(id AS TEXT), id, COALESCE(finished_at, created_at)"
            f" FROM runs WHERE status = 'done' AND user_id IS NOT NULL AND kind IN ({','.join('?' * len(RUN_KINDS))})"
            " AND COALESCE(json_extract(options, '$.partner_video'), 0) = 0"
            " AND COALESCE(json_extract(options, '$.collection'), 1) != 0"
            " AND id NOT IN (SELECT run_id FROM partner_runs)", RUN_KINDS)


def sync_trades(con: sqlite3.Connection) -> None:
    """Cria o card de cada troca concluída que ainda não tem, com a hora em que ela fechou e o jogo das cartas trocadas."""
    rows = con.execute("SELECT * FROM trades t WHERE status = 'done' AND NOT EXISTS (SELECT 1 FROM events e"
                       " WHERE e.kind = 'trade' AND e.ref = CAST(t.id AS TEXT))").fetchall()
    for t in rows:
        found = Counter(r[0] for r in con.execute(
            "SELECT COALESCE(k.game, s.game) FROM trade_items i LEFT JOIN cards k ON k.id = i.card_id"
            " LEFT JOIN sets s ON s.code = i.sealed_set WHERE i.trade_id = ? AND i.refused = 0", (t["id"],)) if r[0])
        with con:
            con.execute("INSERT OR IGNORE INTO events(user_id, game, kind, ref, data, created_at) VALUES (?, ?, 'trade', ?, ?, ?)",
                        (t["user_a"], found.most_common(1)[0][0] if found else "lorcana", str(t["id"]),
                         json.dumps({"other": t["user_b"]}), t["closed_at"] or t["updated_at"]))


def _add(con: sqlite3.Connection, user_id: int, game: str, kind: str, ref: str, data: dict | None = None,
         silent: bool = False, list_id: int | None = None, when: str | None = None) -> bool:
    cur = con.execute("INSERT OR IGNORE INTO events(user_id, game, kind, ref, list_id, data, silent, created_at)"
                      " VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (user_id, game, kind, ref, list_id,
                                                           json.dumps(data) if data else None, int(silent), when or db.now()))
    return cur.rowcount > 0


def _crossed(steps: tuple, before: float, now: float) -> int | None:
    """O maior número redondo que ficou para trás agora (antes estava abaixo dele)."""
    return max((s for s in steps if before < s <= now), default=None)


def value_milestones(con: sqlite3.Connection, user_id: int, game: str, day: str | None = None, when: str | None = None) -> None:
    """Os marcos da coleção num jogo, pela linha do dia em `user_values` contra o máximo dos dias de antes."""
    day = day or db.now()[:10]
    row = con.execute("SELECT cards, cards_usd + COALESCE(sealed_usd, 0) AS usd FROM user_values"
                      " WHERE user_id = ? AND game = ? AND day = ?", (user_id, game, day)).fetchone()
    prev = con.execute("SELECT MAX(cards), MAX(cards_usd + COALESCE(sealed_usd, 0)) FROM user_values"
                       " WHERE user_id = ? AND game = ? AND day < ?", (user_id, game, day)).fetchone()
    if row is None or prev[0] is None:  # o primeiro dia no jogo: o card da pipeline já conta
        return
    with con:
        if n := _crossed(CARD_STEPS, prev[0], row["cards"] or 0):
            _add(con, user_id, game, "cards", str(n), {"n": n}, when=when)
        if usd := _crossed(USD_STEPS, prev[1] or 0, row["usd"] or 0):
            _add(con, user_id, game, "value", str(usd), {"usd": usd}, when=when)


def list_progress(con: sqlite3.Connection, user_id: int) -> list[dict]:
    """O progresso de cada lista da pessoa: quantas cartas pede e quantas ela tem (com a reserva das exclusivas)."""
    from . import lists as lists_mod

    rows = lists_mod.of(con, user_id)
    plan = lists_mod.plan(con, user_id, rows)
    out = []
    for lst in rows:
        want = lists_mod.members(con, lst)
        have = plan.have.get(lst["id"], {})
        total = sum(want.values())
        got = sum(min(have.get(cid, 0), qty) for cid, qty in want.items())
        out.append({"id": lst["id"], "game": lst["game"], "name": lst["name"], "kind": lst["kind"], "total": total, "have": got})
    return out


def check_lists(con: sqlite3.Connection, user_id: int) -> None:
    """O card da lista que passou de 25, 50, 75 ou 100%. Na primeira vez que a lista é vista, só marca o que ela já tem."""
    seen = {r[0] for r in con.execute("SELECT DISTINCT list_id FROM events WHERE user_id = ? AND kind = 'list'", (user_id,))}
    with con:
        for lst in list_progress(con, user_id):
            if lst["total"] < LIST_MIN:
                continue
            pct = lst["have"] * 100 / lst["total"]
            reached = [s for s in LIST_STEPS if s <= pct]
            data = {"pct": 0, "have": lst["have"], "total": lst["total"]}
            if lst["id"] not in seen:  # a lista nova (ou de antes do feed): o que ela já tinha não é conquista
                for s in [0, *reached]:
                    _add(con, user_id, lst["game"], "list", f"{lst['id']}:{s}", {**data, "pct": s}, True, lst["id"])
                continue
            for s in reached:  # só o maior aparece; os de baixo, se passaram juntos, ficam marcados
                _add(con, user_id, lst["game"], "list", f"{lst['id']}:{s}", {**data, "pct": s}, s != reached[-1], lst["id"])


def backfill(con: sqlite3.Connection) -> None:
    """A estreia do feed: os cards das pipelines de antes e os marcos pelo histórico de valor de cada dia. As listas não
    precisam: a primeira conferência de cada uma só marca o que ela já tinha. Um banco antigo demais (de teste, sem as
    colunas das pipelines) fica para a primeira leitura do feed."""
    if {"finished_at", "options", "kind", "user_id", "game", "status"} <= {r[1] for r in con.execute("PRAGMA table_info(runs)")}:
        sync_runs(con)
    days = con.execute("SELECT user_id, game, day, recorded_at FROM user_values ORDER BY user_id, game, day").fetchall()
    for r in days:
        value_milestones(con, r["user_id"], r["game"], r["day"], r["recorded_at"])


# --- quem aparece no feed de quem ---------------------------------------------------------------

def visible(con: sqlite3.Connection, user: auth.User) -> set[int]:
    """As contas que a pessoa pode ver (a dela, os perfis públicos, quem compartilhou com ela e quem aceitou o pedido dela
    para seguir), sem o acesso do administrador: o feed é de quem ela escolheu acompanhar."""
    ids = {user.id} | {r[0] for r in con.execute("SELECT id FROM users WHERE public = 1")}
    ids |= {r[0] for r in con.execute("SELECT owner_id FROM shares WHERE email = ?", (user.email,))}
    ids |= {r[0] for r in con.execute("SELECT followee_id FROM follows WHERE follower_id = ? AND status = 'ok'", (user.id,))}
    return ids


def following(con: sqlite3.Connection, user_id: int) -> set[int]:
    return {r[0] for r in con.execute("SELECT followee_id FROM follows WHERE follower_id = ? AND status = 'ok'", (user_id,))}


# --- os cards -------------------------------------------------------------------------------------

def _person(con: sqlite3.Connection, user_id: int, cache: dict) -> dict:
    if user_id not in cache:
        u = auth.get_user(con, user_id)  # o nome e o endereço, nunca o e-mail
        cache[user_id] = {"id": user_id, "handle": u.handle, "name": u.name, "picture": u.picture} if u else {"id": user_id}
    return cache[user_id]


SLIDES = 24  # cartas no carrossel do card; o resto vira "+N cartas" (abre a pipeline)
BINDER_PAGES = 60  # páginas do fichário no card (um fichário de 9 bolsos com 540 cartas)


def _card_img(settings, set_code: str, card_id: str, fallback: str | None) -> str | None:
    """A imagem de referência da carta: a cópia local, se o sync baixou; senão a da fonte."""
    from .index import image_path

    local = image_path(settings, set_code, card_id)
    return f"/img/{local.relative_to(settings.images_dir).as_posix()}" if local.exists() else fallback


def _interest(con: sqlite3.Connection, owner: int, viewer: int, memo: dict) -> tuple[dict, set]:
    """O que o dono reservou nas listas (não entra em negociação) e as cópias dele que já estão numa negociação aberta com
    quem vê, para o "Tenho interesse" de cada carta do carrossel. Uma vez por dono em cada leitura do feed."""
    from . import lists as lists_mod

    if owner not in memo:
        trading = {r[0] for r in con.execute(
            "SELECT i.collection_id FROM trade_items i JOIN trades t ON t.id = i.trade_id WHERE t.status = 'open'"
            " AND ? IN (t.user_a, t.user_b) AND i.owner_id = ? AND i.collection_id IS NOT NULL", (viewer, owner))}
        memo[owner] = (lists_mod.reserved(con, owner), trading)
    return memo[owner]


def run_card(settings, con: sqlite3.Connection, run: sqlite3.Row, viewer: int | None = None, memo: dict | None = None) -> dict | None:
    """O que o card de uma pipeline mostra: quantas cartas ou selados, o pago, o valor na abertura e o de hoje, a melhor
    carta, as listas em que o cadastro pôs as cartas e o carrossel (as cartas da que mais vale para a que menos vale, com a
    imagem de referência e se quem vê pode pedir a carta numa negociação). None: a pipeline não tem nada para mostrar."""
    from .collection import card_uid, load_scan

    folder = settings.root / run["dir"]
    try:
        scan = load_scan(folder)
    except (OSError, ValueError):
        return None
    url = f"/runs/{folder.name}"
    options = json.loads(run["options"] or "{}")
    out = {"run": run["id"], "run_kind": run["kind"], "paid_usd": run["paid_usd"],
           "poster": f"{url}/overlay.jpg" if (folder / "overlay.jpg").exists() else None, "posts": posts(con, run["id"])}
    ids = [i for i in options.get("lists") or [] if isinstance(i, int)]  # o cadastro direto numa lista: "cadastrou o deck X"
    out["lists"] = [{"id": r["id"], "name": r["name"], "kind": r["kind"]} for r in con.execute(
        f"SELECT id, name, kind FROM lists WHERE id IN ({','.join('?' * len(ids))}) ORDER BY position, id", ids)] if ids else []
    if run["kind"] == "lacrados":
        packs = scan.get("packs", [])
        if not packs:
            return None
        names = Counter(p.get("name") or "Booster Pack" for p in packs)
        out.update(items=len(packs), names=[[n, k] for n, k in names.most_common(3)],
                   slides=[{"name": p.get("name") or "Booster Pack", "crop": f"{url}/{p['crop']}" if p.get("crop") else None,
                            "price": p.get("price_usd"), "sealed": True}
                           for p in sorted(packs, key=lambda p: -(p.get("price_usd") or 0))[:SLIDES]],
                   sets=sorted({p["set"] for p in packs if p.get("set")}),
                   value_open=sum(p.get("price_usd") or 0 for p in packs) if any("price_usd" in p for p in packs) else None,
                   cover=[f"{url}/{p['crop']}" for p in packs if p.get("crop")][:3])
        return out
    cards = scan.get("cards", [])
    if not cards:
        return None
    ids = sorted({x["card_id"] for x in cards})
    rows = {r["id"]: r for r in con.execute(f"SELECT * FROM cards WHERE id IN ({','.join('?' * len(ids))})", ids)}
    now = lambda x: db.price_usd(rows[x["card_id"]], x["foil"]) if x["card_id"] in rows else None  # noqa: E731
    priced = any("price_usd" in x for x in cards)
    best = max(cards, key=lambda x: (x.get("price_usd") if priced else now(x)) or 0)
    best_row = rows.get(best["card_id"])
    out.update(
        cards=len(cards), packs=max((x.get("pack") or 0 for x in cards), default=0) if run["kind"] == "abertura" else 0,
        sets=[s for s, _ in Counter(x.get("set") or (rows[x["card_id"]]["set_code"] if x["card_id"] in rows else "")
                                    for x in cards).most_common() if s][:3],
        value_open=sum(x.get("price_usd") or 0 for x in cards) if priced else None,
        value_now=sum(now(x) or 0 for x in cards),
        paid_market=bool(options.get("paid_market")),
        best={"card": best["card_id"], "name": db.display_name(best_row) if best_row else best["card_id"],
              "foil": bool(best["foil"]), "price": best.get("price_usd") if priced else now(best),
              "crop": f"{url}/{best['crop']}" if best.get("crop") else None},
        cover=[f"{url}/{x['crop']}" for x in sorted((x for x in cards if x.get("crop")),
                                                    key=lambda x: -((x.get("price_usd") if priced else now(x)) or 0))[:3]])
    owner = run["user_id"]
    copies = {r["scan_uid"]: r["id"] for r in con.execute("SELECT id, scan_uid FROM collection WHERE run_id = ?", (run["id"],))}
    reserved, trading = _interest(con, owner, viewer, memo if memo is not None else {}) if viewer and viewer != owner else ({}, set())

    def state(copy: int | None) -> str:  # o "Tenho interesse": a sua, já saiu da coleção, reservada, na negociação ou livre
        if not viewer or viewer == owner:
            return "own"
        return "gone" if copy is None else "trade" if copy in trading else "locked" if copy in reserved else "free"

    order = sorted(cards, key=lambda x: -((x.get("price_usd") if priced else now(x)) or 0))
    qty = Counter(x["card_id"] for x in cards)
    if run["kind"] == "deck":  # a lista tem várias cópias da mesma carta: uma vez cada, com quantas
        order = list({x["card_id"]: x for x in reversed(order)}.values())[::-1]
    out["slides"] = [{"card": x["card_id"], "name": db.display_name(rows[x["card_id"]]) if x["card_id"] in rows else x["card_id"],
                      "foil": bool(x["foil"]), "lang": x.get("lang"), "price": (x.get("price_usd") if priced else now(x)),
                      "img": _card_img(settings, rows[x["card_id"]]["set_code"], x["card_id"], rows[x["card_id"]]["image_normal"])
                      if x["card_id"] in rows else None,
                      "crop": f"{url}/{x['crop']}" if x.get("crop") else None,
                      "copy": copies.get(card_uid(x)), "state": state(copies.get(card_uid(x))),
                      **({"qty": qty[x["card_id"]]} if run["kind"] == "deck" else {})} for x in order[:SLIDES]]
    out["more"] = max(0, len(order) - SLIDES)
    if run["kind"] == "deck":  # a exportação: a imagem (ou o vídeo) vem primeiro, depois as cartas
        deck = scan.get("deck") or {}
        output = options.get("output")
        out.update(list_name=deck.get("name") or run["video_name"], list_kind=deck.get("kind") or options.get("list_kind") or "deck",
                   output=output or "both",
                   image=f"{url}/deck.jpg" if output != "video" and (folder / "deck.jpg").exists() else None,
                   video=f"{url}/overlay.mp4" if output != "image" and (folder / "overlay.mp4").exists() else None)
        if not (out["image"] or out["video"]):
            return None
    album = scan.get("album")
    if run["kind"] == "cadastro" and album and any(x.get("page") and x.get("pocket") for x in cards):
        out["binder"] = _binder(settings, con, run, url, cards, album, rows, now if not priced else None, copies, state)
    return out


def _binder(settings, con: sqlite3.Connection, run: sqlite3.Row, url: str, cards: list[dict], album: dict, rows: dict,
            now, copies: dict, state) -> dict:
    """O fichário do cadastro em vídeo, para o card do feed folhear: as páginas na ordem do vídeo (até `BINDER_PAGES`), o lado
    de cada uma no fichário aberto (para mostrar as duas lado a lado) e, em cada bolso, o exemplar (no formato dos slides do
    carrossel: o toque abre o mesmo detalhe). Com o fichário guardado num lugar (storages.py), a capa é a dele: a cor, a
    foto e o nome."""
    from .collection import card_uid

    cols, nrows = (album.get("layout") or [3, 3])[:2]
    sides = album.get("sides") or []
    items, pages = [], {}
    for x in cards:
        page, pocket = x.get("page"), x.get("pocket")
        if not page or not pocket or page > BINDER_PAGES or not (1 <= pocket[0] <= nrows and 1 <= pocket[1] <= cols):
            continue
        slot = (pocket[0] - 1) * cols + pocket[1] - 1
        here = pages.setdefault(page, [None] * (cols * nrows))
        if here[slot] is not None:
            continue  # dois no mesmo bolso (a impressão trocada): fica o primeiro
        row = rows.get(x["card_id"])
        here[slot] = len(items)
        items.append({"card": x["card_id"], "name": db.display_name(row) if row else x["card_id"], "foil": bool(x["foil"]),
                      "lang": x.get("lang"), "price": x.get("price_usd") if now is None else now(x),
                      "img": _card_img(settings, row["set_code"], x["card_id"], row["image_normal"]) if row else None,
                      "crop": f"{url}/{x['crop']}" if x.get("crop") else None,
                      "copy": copies.get(card_uid(x)), "state": state(copies.get(card_uid(x)))})
    out = {"cols": cols, "rows": nrows, "items": items,
           "pages": [{"n": n, "side": sides[n - 1] if n - 1 < len(sides) else None, "pockets": pockets}
                     for n, pockets in sorted(pages.items())]}
    st = con.execute("SELECT name, container, color, photo FROM storages WHERE run_id = ? AND user_id = ?",
                     (run["id"], run["user_id"])).fetchone()
    if st is not None:
        from .storages import DEFAULT_COLORS

        out["cover"] = {"name": st["name"], "color": st["color"] or DEFAULT_COLORS[st["container"]],
                        "photo": f"/guardados/{st['photo']}" if st["photo"] else None}
    return out


def trade_card(settings, con: sqlite3.Connection, trade_id: int, people: dict) -> dict | None:
    """O que cada pessoa entregou numa troca concluída: a carta (ou o selado), a imagem do catálogo e o preço de mercado
    do dia da troca (o do exemplar que a outra pessoa recebeu)."""
    t = con.execute("SELECT * FROM trades WHERE id = ? AND status = 'done'", (trade_id,)).fetchone()
    if t is None:
        return None
    rows = con.execute("SELECT i.*, k.name, k.version, k.set_code, k.image_normal, k.usd, k.usd_foil, r.price_usd AS paid_usd"
                       " FROM trade_items i LEFT JOIN cards k ON k.id = i.card_id LEFT JOIN collection r ON r.id = i.received_copy"
                       " WHERE i.trade_id = ? AND i.refused = 0 ORDER BY i.id", (trade_id,)).fetchall()
    sides = {t["user_a"]: [], t["user_b"]: []}
    for r in rows:
        if r["sealed_name"] is not None:
            item = {"name": r["sealed_name"], "set": r["sealed_set"], "img": r["sealed_image"], "sealed": True, "price": None}
        else:
            img = _card_img(settings, r["set_code"], r["card_id"], r["image_normal"]) if r["set_code"] else None
            price = r["paid_usd"] if r["paid_usd"] is not None else (db.price_usd(r, bool(r["foil"])) if r["name"] else None)
            item = {"card": r["card_id"], "name": db.display_name(r) if r["name"] else r["card_id"], "foil": bool(r["foil"]),
                    "img": img, "price": price}
        sides.setdefault(r["owner_id"], []).append(item)
    return {"trade": trade_id, "sides": [{"user": _person(con, uid, people), "gives": items,
                                          "usd": sum(i["price"] or 0 for i in items)} for uid, items in sides.items()]}


def posts(con: sqlite3.Connection, run_id: int) -> dict[str, dict]:
    """Os vídeos da pipeline nas redes que dá para tocar no card: os que não estão privados (o YouTube enviado pela API
    fica privado até a auditoria) nem programados para depois. A página monta o player de cada rede."""
    now = datetime.now().astimezone()
    later = lambda when: bool(when) and datetime.fromisoformat(when.replace("Z", "+00:00")).astimezone() > now  # noqa: E731
    return {r["network"]: {"network": r["network"], "post_id": r["post_id"], "url": r["url"], "privacy": r["privacy"]}
            for r in con.execute("SELECT * FROM posts WHERE run_id = ?", (run_id,))
            if r["privacy"] != "private" and not later(r["scheduled_at"])}


def _payload(settings, con: sqlite3.Connection, ev: sqlite3.Row, people: dict, viewer: int | None = None,
             memo: dict | None = None) -> dict | None:
    data = json.loads(ev["data"]) if ev["data"] else {}
    if ev["kind"] == "run":
        run = con.execute("SELECT * FROM runs WHERE id = ?", (ev["run_id"],)).fetchone()
        options = json.loads(run["options"] or "{}") if run else {}
        if run is None or options.get("partner_video") or options.get("collection") is False:
            return None  # mudou depois: o cadastro saiu da coleção
        return run_card(settings, con, run, viewer, memo)
    if ev["kind"] == "trade":
        return trade_card(settings, con, int(ev["ref"]), people)
    if ev["kind"] == "list":
        lst = con.execute("SELECT * FROM lists WHERE id = ?", (ev["list_id"],)).fetchone()
        if lst is None:
            return None
        return {"list": lst["id"], "name": lst["name"], "list_kind": lst["kind"], **data, "bg": list_cards(settings, con, ev["user_id"], lst)}
    if ev["kind"] in ("cards", "value"):
        return {**data, **milestone(settings, con, ev)}
    return data


def list_cards(settings, con: sqlite3.Connection, user_id: int, lst: sqlite3.Row) -> list[dict]:
    """As cartas da lista ao fundo do story dela: as que a pessoa já tem primeiro (as que mais valem), depois as que faltam
    (a página apaga essas), até nove."""
    from . import lists as lists_mod

    want = lists_mod.members(con, lst)
    have = lists_mod.plan(con, user_id).have.get(lst["id"], {})
    rows = {r["id"]: r for r in con.execute(
        f"SELECT id, set_code, image_normal, COALESCE(usd_foil, usd, 0) AS v FROM cards WHERE id IN ({','.join('?' * len(want))})",
        list(want))} if want else {}
    order = sorted(rows.values(), key=lambda r: (not have.get(r["id"]), -r["v"]))[:9]
    return [{"img": img, "have": bool(have.get(r["id"]))} for r in order
            if (img := _card_img(settings, r["set_code"], r["id"], r["image_normal"]))]


def milestone(settings, con: sqlite3.Connection, ev: sqlite3.Row) -> dict:
    """O marco da coleção como story: a linha do valor (ou das cartas) até o dia do marco e, ao fundo, as cartas da pessoa
    naquele jogo que mais valem hoje."""
    key = "cards" if ev["kind"] == "cards" else "usd"
    rows = con.execute("SELECT day, cards, cards_usd + COALESCE(sealed_usd, 0) AS usd FROM user_values WHERE user_id = ?"
                       " AND game = ? AND day <= ? ORDER BY day DESC LIMIT 60",
                       (ev["user_id"], ev["game"], ev["created_at"][:10])).fetchall()
    cards = con.execute("SELECT DISTINCT k.id, k.set_code, k.image_normal, COALESCE(k.usd_foil, k.usd, 0) AS v FROM collection c"
                        " JOIN cards k ON k.id = c.card_id WHERE c.user_id = ? AND k.game = ? ORDER BY v DESC LIMIT 9",
                        (ev["user_id"], ev["game"])).fetchall()
    return {"chart": [{"day": r["day"], "v": r[key]} for r in reversed(rows)],
            "bg": [img for r in cards if (img := _card_img(settings, r["set_code"], r["id"], r["image_normal"]))]}


# --- os comentários: os balões que passam por cima do story e a lista no toque ------------------------------

COMMENT_MAX = 280
COMMENT_BURST = 10  # comentários por minuto, de uma pessoa: mais que isso é abuso


def comment_json(con: sqlite3.Connection, r: sqlite3.Row, people: dict) -> dict:
    return {"id": r["id"], "text": r["text"], "at": r["created_at"], "user": _person(con, r["user_id"], people)}


def recent_comments(con: sqlite3.Connection, event_id: int, people: dict, n: int = 5) -> list[dict]:
    """Os últimos comentários do card, do mais velho para o mais novo (os balões sobem nessa ordem)."""
    rows = con.execute("SELECT * FROM comments WHERE event_id = ? ORDER BY id DESC LIMIT ?", (event_id, n)).fetchall()
    return [comment_json(con, r, people) for r in reversed(rows)]


def comments(con: sqlite3.Connection, ev: sqlite3.Row, user: auth.User, admin: bool = False) -> list[dict]:
    """Todos os comentários do card (até 200), com quem pode apagar cada um: quem escreveu, o dono do card e o administrador."""
    people: dict = {}
    mod = admin or user.id in owners(ev)
    return [{**comment_json(con, r, people), "can_delete": mod or r["user_id"] == user.id} for r in con.execute(
        "SELECT * FROM comments WHERE event_id = ? ORDER BY id LIMIT 200", (ev["id"],))]


def add_comment(con: sqlite3.Connection, ev: sqlite3.Row, user: auth.User, text: str) -> None:
    """Grava o comentário e avisa o dono do card (na troca, as duas pessoas), menos quem escreveu."""
    text = " ".join((text or "").split())
    if not text:
        raise ValueError("Escreva o comentário.")
    if len(text) > COMMENT_MAX:
        raise ValueError(f"Use até {COMMENT_MAX} caracteres no comentário.")
    minute = (datetime.now().astimezone() - timedelta(minutes=1)).isoformat(timespec="seconds")
    if con.execute("SELECT COUNT(*) FROM comments WHERE user_id = ? AND created_at > ?", (user.id, minute)).fetchone()[0] >= COMMENT_BURST:
        raise PermissionError("Muitos comentários seguidos: espere um minuto para comentar de novo.")
    short = text if len(text) <= 60 else text[:57].rstrip() + "…"
    with con:
        con.execute("INSERT INTO comments(event_id, user_id, text, created_at) VALUES (?, ?, ?, ?)", (ev["id"], user.id, text, db.now()))
        for owner in owners(ev):
            if owner != user.id:
                notify.add(con, owner, "comment", f"@{user.handle} comentou {_what(con, ev, owner, True)}: “{short}”", _link(con, ev))


def delete_comment(con: sqlite3.Connection, comment_id: int, user: auth.User, admin: bool = False) -> int:
    """Apaga o comentário (quem escreveu, o dono do card ou o administrador). Devolve o card dele."""
    row = con.execute("SELECT c.*, e.id AS ev FROM comments c JOIN events e ON e.id = c.event_id WHERE c.id = ?",
                      (comment_id,)).fetchone()
    if row is None:
        raise LookupError("Esse comentário não existe mais.")
    ev = con.execute("SELECT * FROM events WHERE id = ?", (row["ev"],)).fetchone()
    if not (admin or row["user_id"] == user.id or user.id in owners(ev)):
        raise PermissionError("Só quem escreveu e o dono do card apagam o comentário.")
    with con:
        con.execute("DELETE FROM comments WHERE id = ?", (comment_id,))
    return ev["id"]


def _event_json(settings, con: sqlite3.Connection, ev: sqlite3.Row, me: int, people: dict, memo: dict | None = None) -> dict | None:
    payload = _payload(settings, con, ev, people, me or None, memo)
    if payload is None:
        return None
    count = con.execute("SELECT COUNT(*) FROM reactions WHERE event_id = ?", (ev["id"],)).fetchone()[0]
    mine = con.execute("SELECT 1 FROM reactions WHERE event_id = ? AND user_id = ?", (ev["id"], me)).fetchone() is not None
    said = con.execute("SELECT COUNT(*) FROM comments WHERE event_id = ?", (ev["id"],)).fetchone()[0]
    return {"id": ev["id"], "kind": ev["kind"], "game": ev["game"], "at": ev["created_at"],
            "user": _person(con, ev["user_id"], people), "reactions": count, "reacted": mine,
            "comments": said, "recent": recent_comments(con, ev["id"], people) if said else [], **payload}


def feed(settings, con: sqlite3.Connection, user: auth.User, scope: str = "seguindo", offset: int = 0,
         limit: int = 20, author: int | None = None) -> dict:
    """Os cards, do mais novo. `seguindo`: você e quem você segue; `todos`: todas as contas que você pode ver; `author`:
    só uma conta (o perfil dela: quem chama já conferiu que pode ver)."""
    sync_runs(con)
    sync_trades(con)
    seen = visible(con, user)
    if author is not None:
        authors = {author}
    else:
        authors = set(seen)
        if scope != "todos":
            authors &= following(con, user.id) | {user.id}
    out, people, memo, pos = [], {}, {}, offset
    marks = ",".join("?" * len(authors))
    # a troca é das duas pessoas: entra pelo dono do card ou pela outra
    where = (f"silent = 0 AND (user_id IN ({marks}) OR (kind = 'trade' AND json_extract(data, '$.other') IN ({marks})))")
    while len(out) < limit:  # um card que sumiu (a pipeline excluída, a lista apagada) não conta no limite
        rows = con.execute(f"SELECT * FROM events WHERE {where} ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?",
                           (*authors, *authors, limit, pos)).fetchall()
        if not rows:
            break
        for ev in rows:
            pos += 1
            if ev["kind"] == "trade" and not {ev["user_id"], json.loads(ev["data"])["other"]} <= seen:
                continue  # a troca só aparece para quem vê as duas pessoas
            if (item := _event_json(settings, con, ev, user.id, people, memo)) is not None:
                out.append(item)
            if len(out) == limit:
                break
    more = con.execute(f"SELECT 1 FROM events WHERE {where} LIMIT 1 OFFSET ?", (*authors, *authors, pos)).fetchone() is not None
    return {"items": out, "next": pos if more else None}


def event_owner(con: sqlite3.Connection, event_id: int) -> sqlite3.Row | None:
    return con.execute("SELECT * FROM events WHERE id = ? AND silent = 0", (event_id,)).fetchone()


def react(con: sqlite3.Connection, ev: sqlite3.Row, user: auth.User, on: bool) -> dict:
    """Põe ou tira a reação de quem vê. A primeira reação de uma pessoa num card avisa o dono dele (tirar e pôr de novo
    não avisa outra vez: o aviso já está no sino)."""
    with con:
        if on:
            cur = con.execute("INSERT OR IGNORE INTO reactions(event_id, user_id, created_at) VALUES (?, ?, ?)",
                              (ev["id"], user.id, db.now()))
            for owner in owners(ev):  # na troca, as duas pessoas
                if cur.rowcount and owner != user.id and not con.execute(
                        "SELECT 1 FROM notifications WHERE user_id = ? AND kind = 'reaction' AND link = ? AND text LIKE ?",
                        (owner, _link(con, ev), f"@{user.handle} %")).fetchone():
                    notify.add(con, owner, "reaction", f"@{user.handle} reagiu com 🔥 {_what(con, ev, owner)}.", _link(con, ev))
        else:
            con.execute("DELETE FROM reactions WHERE event_id = ? AND user_id = ?", (ev["id"], user.id))
    count = con.execute("SELECT COUNT(*) FROM reactions WHERE event_id = ?", (ev["id"],)).fetchone()[0]
    return {"reactions": count, "reacted": on}


def owners(ev: sqlite3.Row) -> list[int]:
    """De quem é o card: o dono e, na troca, a outra pessoa também."""
    return [ev["user_id"], *([json.loads(ev["data"])["other"]] if ev["kind"] == "trade" else [])]


def _what(con: sqlite3.Connection, ev: sqlite3.Row, owner: int, into: bool = False) -> str:
    """O card nas palavras do aviso: "à sua abertura #33 de Lorcana" (reação) ou, com `into`, "na sua abertura…"
    (comentário)."""
    short = games.get(ev["game"]).short
    fem, masc = ("na sua", "no seu") if into else ("à sua", "ao seu")
    if ev["kind"] == "trade":
        other = auth.get_user(con, next(u for u in owners(ev) if u != owner))
        return f"{fem} troca com @{other.handle if other else '?'}"
    if ev["kind"] == "run":
        kind = con.execute("SELECT kind FROM runs WHERE id = ?", (ev["run_id"],)).fetchone()
        name = {"abertura": f"{fem} abertura", "cadastro": f"{masc} cadastro", "lacrados": f"{masc} registro de selados",
                "deck": f"{fem} exportação"}.get(
            kind["kind"] if kind else "", f"{fem} pipeline")
        return f"{name} #{ev['run_id']} de {short}"
    if ev["kind"] == "list":
        lst = con.execute("SELECT name FROM lists WHERE id = ?", (ev["list_id"],)).fetchone()
        return f"{fem} lista “{lst['name'] if lst else '?'}”"
    return f"{masc} marco da coleção de {short}"


def _link(con: sqlite3.Connection, ev: sqlite3.Row) -> str:
    if ev["kind"] == "run":
        return f"#/pipelines/{ev['run_id']}"
    if ev["kind"] == "list":
        return f"#/colecao/listas/{ev['list_id']}"
    if ev["kind"] == "trade":
        return f"#/negociacoes/{ev['ref']}"
    return "#/inicio"
