"""O feed do Início: o que as pessoas que você segue fizeram, um card por acontecimento.

- **Pipeline concluída** (abertura, cadastro, registro de selados): nasce da própria tabela `runs` (`sync_runs`), na
  primeira vez que ela fica pronta, então reprocessar não cria outro card nem muda a hora. Cópia para os parceiros e
  cadastro fora da coleção não entram.
- **Lista que avançou** (25, 50, 75 e 100%): conferida quando a coleção da pessoa muda (`db.record_value`). Na primeira
  vez que uma lista é vista, o que ela já tinha fica só marcado (`silent`), para não aparecer como conquista.
- **Marcos da coleção** (cartas e valor): quando passa de um número redondo pela primeira vez. O primeiro dia da
  pessoa no jogo também só marca (o card da pipeline já conta o cadastro).

O card só aparece para quem pode ver a conta (`auth.can_view`, sem o acesso do administrador), e a reação de um
toque (🔥) avisa o dono do card no sino.
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter

from . import auth, db, games, notify

CARD_STEPS = (100, 250, 500, 1000, 2500, 5000, 10000, 25000)  # cartas na coleção de um jogo
USD_STEPS = (100, 250, 500, 1000, 2500, 5000, 10000, 25000, 50000, 100000)  # valor (cartas e selados), em dólar como os preços
LIST_STEPS = (25, 50, 75, 100)
LIST_MIN = 10  # lista menor que isso não vira card (dez cartas: um avanço de 25% seria uma carta e meia)
RUN_KINDS = ("abertura", "cadastro", "lacrados")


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


def run_card(settings, con: sqlite3.Connection, run: sqlite3.Row) -> dict | None:
    """O que o card de uma pipeline mostra: quantas cartas ou selados, o pago, o valor na abertura e o de hoje, a melhor
    carta e as três que mais valem (os recortes do vídeo). None: a pipeline não tem nada para mostrar."""
    from .collection import load_scan

    folder = settings.root / run["dir"]
    try:
        scan = load_scan(folder)
    except (OSError, ValueError):
        return None
    url = f"/runs/{folder.name}"
    options = json.loads(run["options"] or "{}")
    out = {"run": run["id"], "run_kind": run["kind"], "paid_usd": run["paid_usd"],
           "poster": f"{url}/overlay.jpg" if run["kind"] == "abertura" and (folder / "overlay.jpg").exists() else None}
    if run["kind"] == "lacrados":
        packs = scan.get("packs", [])
        if not packs:
            return None
        names = Counter(p.get("name") or "Booster Pack" for p in packs)
        out.update(items=len(packs), names=[[n, k] for n, k in names.most_common(3)],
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
    return out


def _payload(settings, con: sqlite3.Connection, ev: sqlite3.Row) -> dict | None:
    data = json.loads(ev["data"]) if ev["data"] else {}
    if ev["kind"] == "run":
        run = con.execute("SELECT * FROM runs WHERE id = ?", (ev["run_id"],)).fetchone()
        options = json.loads(run["options"] or "{}") if run else {}
        if run is None or options.get("partner_video") or options.get("collection") is False:
            return None  # mudou depois: o cadastro saiu da coleção
        return run_card(settings, con, run)
    if ev["kind"] == "list":
        lst = con.execute("SELECT id, name, kind FROM lists WHERE id = ?", (ev["list_id"],)).fetchone()
        if lst is None:
            return None
        return {"list": lst["id"], "name": lst["name"], "list_kind": lst["kind"], **data}
    return data


def _event_json(settings, con: sqlite3.Connection, ev: sqlite3.Row, me: int, people: dict) -> dict | None:
    payload = _payload(settings, con, ev)
    if payload is None:
        return None
    count = con.execute("SELECT COUNT(*) FROM reactions WHERE event_id = ?", (ev["id"],)).fetchone()[0]
    mine = con.execute("SELECT 1 FROM reactions WHERE event_id = ? AND user_id = ?", (ev["id"], me)).fetchone() is not None
    return {"id": ev["id"], "kind": ev["kind"], "game": ev["game"], "at": ev["created_at"],
            "user": _person(con, ev["user_id"], people), "reactions": count, "reacted": mine, **payload}


def feed(settings, con: sqlite3.Connection, user: auth.User, scope: str = "seguindo", offset: int = 0,
         limit: int = 20, author: int | None = None) -> dict:
    """Os cards, do mais novo. `seguindo`: você e quem você segue; `todos`: todas as contas que você pode ver; `author`:
    só uma conta (o perfil dela: quem chama já conferiu que pode ver)."""
    sync_runs(con)
    if author is not None:
        authors = {author}
    else:
        authors = visible(con, user)
        if scope != "todos":
            authors &= following(con, user.id) | {user.id}
    out, people, pos = [], {}, offset
    marks = ",".join("?" * len(authors))
    while len(out) < limit:  # um card que sumiu (a pipeline excluída, a lista apagada) não conta no limite
        rows = con.execute(f"SELECT * FROM events WHERE silent = 0 AND user_id IN ({marks})"
                           " ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?", (*authors, limit, pos)).fetchall()
        if not rows:
            break
        for ev in rows:
            pos += 1
            if (item := _event_json(settings, con, ev, user.id, people)) is not None:
                out.append(item)
            if len(out) == limit:
                break
    more = con.execute(f"SELECT 1 FROM events WHERE silent = 0 AND user_id IN ({marks}) LIMIT 1 OFFSET ?",
                       (*authors, pos)).fetchone() is not None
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
            if cur.rowcount and ev["user_id"] != user.id and not con.execute(
                    "SELECT 1 FROM notifications WHERE user_id = ? AND kind = 'reaction' AND link = ? AND text LIKE ?",
                    (ev["user_id"], _link(con, ev), f"@{user.handle} %")).fetchone():
                notify.add(con, ev["user_id"], "reaction", f"@{user.handle} reagiu com 🔥 {_what(con, ev)}.", _link(con, ev))
        else:
            con.execute("DELETE FROM reactions WHERE event_id = ? AND user_id = ?", (ev["id"], user.id))
    count = con.execute("SELECT COUNT(*) FROM reactions WHERE event_id = ?", (ev["id"],)).fetchone()[0]
    return {"reactions": count, "reacted": on}


def _what(con: sqlite3.Connection, ev: sqlite3.Row) -> str:
    """O card nas palavras do aviso: "à sua abertura #33 de Lorcana"."""
    short = games.get(ev["game"]).short
    if ev["kind"] == "run":
        kind = con.execute("SELECT kind FROM runs WHERE id = ?", (ev["run_id"],)).fetchone()
        name = {"abertura": "à sua abertura", "cadastro": "ao seu cadastro", "lacrados": "ao seu registro de selados"}.get(
            kind["kind"] if kind else "", "à sua pipeline")
        return f"{name} #{ev['run_id']} de {short}"
    if ev["kind"] == "list":
        lst = con.execute("SELECT name FROM lists WHERE id = ?", (ev["list_id"],)).fetchone()
        return f"à sua lista “{lst['name'] if lst else '?'}”"
    return f"ao marco da sua coleção de {short}"


def _link(con: sqlite3.Connection, ev: sqlite3.Row) -> str:
    if ev["kind"] == "run":
        return f"#/pipelines/{ev['run_id']}"
    if ev["kind"] == "list":
        return f"#/colecao/listas/{ev['list_id']}"
    return "#/inicio"
