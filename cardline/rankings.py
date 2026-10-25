"""Os rankings do Início, por jogo: vários rankings curtos (como os segmentos do Strava) em vez de um só, e os de mês e
de semana recomeçam (como as ligas do Duolingo), para o topo parecer alcançável.

Entra quem está com "Aparecer nos rankings" ligada (`users.ranked`: vem ligada, e a pessoa desliga no menu da foto) e
quem vê pode ver (`feed.visible`, sem o acesso do administrador). Quem desligou vê a própria posição, marcada como só sua.

- **Valor da coleção** (hoje): cartas e selados, o último ponto do `user_values`.
- **Sorte nas aberturas** (mês): o valor das cartas na abertura ÷ o valor pago, a partir de 3 boosters. O valor pago em
  branco já é o preço de mercado do booster, então é a sorte de verdade; o preço da abertura não muda.
- **Maior puxada** (mês): a carta mais cara aberta, pelo preço da abertura.
- **Valorização** (7 dias): só o efeito do preço nas cartas que a pessoa já tinha há uma semana (cadastrar mais não sobe
  ninguém), em porcentagem, a partir de US$ 10.
- **Set mais completo** (hoje): as cartas diferentes de um set de booster ÷ as do set.
"""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta

from . import auth, db, feed
from .catalog import is_booster_set

TOP = 10
MIN_PACKS = 3
MIN_START_USD = 10.0
MIN_SET = 20  # set menor que isso (promos, kits) não conta
BOARDS = {
    "valor": ("Valor da coleção", "hoje"),
    "sorte": ("Sorte nas aberturas", "este mês"),
    "puxada": ("Maior puxada", "este mês"),
    "valorizacao": ("Valorização", "7 dias"),
    "set": ("Set mais completo", "hoje"),
}

_opened: dict[int, tuple] = {}  # pipeline → (versão do scan.json, o que ela abriu)


def _opening(settings, run: sqlite3.Row) -> dict | None:
    """Os boosters, o valor na abertura e a carta mais cara de uma abertura (lidos de novo quando o scan muda)."""
    from .collection import load_scan

    path = settings.root / run["dir"] / "scan.json"
    try:
        st = path.stat()
    except OSError:
        return None
    version = (st.st_mtime_ns, st.st_size)
    cached = _opened.get(run["id"])
    if not cached or cached[0] != version:
        try:
            cards = load_scan(path.parent).get("cards", [])
        except (OSError, ValueError):
            return None
        best = max(cards, key=lambda x: x.get("price_usd") or 0, default=None)
        crop = f"/runs/{path.parent.name}/{best['crop']}" if best and best.get("crop") else None
        cached = _opened[run["id"]] = (version, {
            "packs": max((x.get("pack") or 0 for x in cards), default=0),
            "value": sum(x.get("price_usd") or 0 for x in cards),
            "best": {"card": best["card_id"], "foil": bool(best["foil"]), "price": best.get("price_usd") or 0, "crop": crop,
                     "run": run["id"]} if best else None})
    return cached[1]


def _openings(con: sqlite3.Connection, ids: set[int], game: str, month: str) -> list[sqlite3.Row]:
    marks = ",".join("?" * len(ids))
    return con.execute(
        f"SELECT * FROM runs WHERE kind = 'abertura' AND status = 'done' AND user_id IN ({marks}) AND COALESCE(game, 'lorcana') = ?"
        " AND substr(created_at, 1, 7) = ? AND COALESCE(json_extract(options, '$.partner_video'), 0) = 0"
        " AND id NOT IN (SELECT run_id FROM partner_runs)", (*ids, game, month)).fetchall()


def board_valor(settings, con, ids, game, today) -> dict:
    marks = ",".join("?" * len(ids))
    rows = con.execute(
        f"SELECT user_id, cards_usd + COALESCE(sealed_usd, 0) AS usd, cards FROM user_values v WHERE game = ? AND user_id IN ({marks})"
        " AND day = (SELECT MAX(day) FROM user_values WHERE user_id = v.user_id AND game = v.game)", (game, *ids))
    return {r["user_id"]: (r["usd"], {"usd": r["usd"], "cards": r["cards"]}) for r in rows if r["usd"]}


def board_sorte(settings, con, ids, game, today, month=None) -> dict:
    per: dict[int, dict] = {}
    for run in _openings(con, ids, game, month or today[:7]):
        got = _opening(settings, run)
        if not got or not run["paid_usd"]:
            continue
        p = per.setdefault(run["user_id"], {"packs": 0, "value": 0.0, "paid": 0.0, "runs": 0})
        p["packs"] += got["packs"]
        p["value"] += got["value"]
        p["paid"] += run["paid_usd"]
        p["runs"] += 1
    return {uid: (p["value"] / p["paid"], p) for uid, p in per.items() if p["packs"] >= MIN_PACKS and p["paid"] > 0}


def board_puxada(settings, con, ids, game, today, month=None) -> dict:
    best: dict[int, dict] = {}
    for run in _openings(con, ids, game, month or today[:7]):
        got = _opening(settings, run)
        if got and got["best"] and got["best"]["price"] > best.get(run["user_id"], {}).get("price", 0):
            best[run["user_id"]] = got["best"]
    names = {r["id"]: db.display_name(r) for r in con.execute(
        f"SELECT * FROM cards WHERE id IN ({','.join('?' * len(best))})", [b["card"] for b in best.values()])} if best else {}
    return {uid: (b["price"], {**b, "name": names.get(b["card"], b["card"])}) for uid, b in best.items()}


def board_valorizacao(settings, con, ids, game, today) -> dict:
    start = (date.fromisoformat(today) - timedelta(days=7)).isoformat()
    marks = ",".join("?" * len(ids))
    copies = con.execute(
        f"SELECT c.user_id, c.card_id, c.foil, c.condition, k.usd, k.usd_foil FROM collection c JOIN cards k ON k.id = c.card_id"
        f" WHERE k.game = ? AND c.user_id IN ({marks}) AND substr(c.added_at, 1, 10) < ?", (game, *ids, start)).fetchall()
    if not copies:
        return {}
    cids = sorted({r["card_id"] for r in copies})
    old = {}
    for i in range(0, len(cids), 500):  # o último preço até o começo da semana, carta por carta (num lote só)
        part = cids[i:i + 500]
        old.update({r["card_id"]: r for r in con.execute(
            f"SELECT card_id, usd, usd_foil FROM price_history p WHERE card_id IN ({','.join('?' * len(part))})"
            " AND day = (SELECT MAX(day) FROM price_history WHERE card_id = p.card_id AND day <= ?)", (*part, start))})
    per: dict[int, list[float]] = {}
    for r in copies:
        if r["card_id"] not in old:  # sem preço daquela semana: não dá para dizer quanto mudou
            continue
        before, now = db.price_usd(old[r["card_id"]], bool(r["foil"])), db.price_usd(r, bool(r["foil"]))
        if before is None or now is None:
            continue
        factor = db.condition_factor(r["condition"])
        acc = per.setdefault(r["user_id"], [0.0, 0.0])
        acc[0] += before * factor
        acc[1] += now * factor
    return {uid: ((now - before) / before, {"before": before, "now": now, "change": now - before})
            for uid, (before, now) in per.items() if before >= MIN_START_USD}


def board_set(settings, con, ids, game, today) -> dict:
    sizes = {r["set_code"]: r["n"] for r in con.execute(
        "SELECT set_code, COUNT(*) AS n FROM cards WHERE game = ? GROUP BY set_code", (game,))}
    sets = {r["code"]: r for r in con.execute("SELECT code, name, booster FROM sets WHERE game = ?", (game,))}
    ok = {code for code, n in sizes.items() if n >= MIN_SET and code in sets
          and (bool(sets[code]["booster"]) if sets[code]["booster"] is not None else is_booster_set(code))}
    marks = ",".join("?" * len(ids))
    best: dict[int, tuple] = {}
    for r in con.execute(f"SELECT c.user_id, k.set_code, COUNT(DISTINCT c.card_id) AS n FROM collection c JOIN cards k"
                         f" ON k.id = c.card_id WHERE k.game = ? AND c.user_id IN ({marks}) GROUP BY c.user_id, k.set_code",
                         (game, *ids)):
        if r["set_code"] not in ok:
            continue
        share = r["n"] / sizes[r["set_code"]]
        if share > best.get(r["user_id"], (0,))[0]:
            best[r["user_id"]] = (share, {"set": r["set_code"], "name": sets[r["set_code"]]["name"], "have": r["n"],
                                          "total": sizes[r["set_code"]]})
    return best


FUNCS = {"valor": board_valor, "sorte": board_sorte, "puxada": board_puxada, "valorizacao": board_valorizacao, "set": board_set}


def _ranked(con: sqlite3.Connection) -> set[int]:
    return {r[0] for r in con.execute("SELECT id FROM users WHERE ranked = 1")}


def boards(settings, con: sqlite3.Connection, user: auth.User, game: str, scope: str = "seguindo",
           only: str | None = None) -> dict:
    """Os rankings de um jogo para quem vê: `seguindo` (você e quem você segue) ou `todos` (quem você pode ver)."""
    ids = feed.visible(con, user)
    if scope != "todos":
        ids &= feed.following(con, user.id) | {user.id}
    ranked = _ranked(con)
    ids = {i for i in ids if i in ranked} | {user.id}
    today = db.now()[:10]
    people: dict = {}
    out = []
    for key, (title, period) in BOARDS.items():
        if only and key != only:
            continue
        scores = FUNCS[key](settings, con, ids, game, today)
        order = sorted(scores.items(), key=lambda kv: (-kv[1][0], kv[0]))
        rows = [{"rank": n, "user": feed._person(con, uid, people), "score": score, **detail, "me": uid == user.id}
                for n, (uid, (score, detail)) in enumerate(order, 1)]
        mine = next((r for r in rows if r["me"]), None)
        top = rows[:TOP]
        if mine and mine not in top:
            top.append(mine)
        out.append({"key": key, "title": title, "period": period, "rows": top, "count": len(rows),
                    "me": {"rank": mine["rank"], "hidden": user.id not in ranked} if mine else None})
    return {"boards": out, "ranked": user.id in ranked, "scope": scope, "game": game,
            "following": len(feed.following(con, user.id))}


def champions(settings, con: sqlite3.Connection, user_id: int) -> list[dict]:
    """Os selos do perfil: em que rankings de mês a pessoa ficou em primeiro no mês passado, entre todos os que aparecem
    nos rankings (de qualquer jogo). Quem não aparece nos rankings não ganha selo."""
    ranked = _ranked(con)
    if user_id not in ranked:
        return []
    first = date.fromisoformat(db.now()[:10]).replace(day=1)
    month = (first - timedelta(days=1)).isoformat()[:7]
    out = []
    games_used = [r[0] for r in con.execute("SELECT DISTINCT COALESCE(game, 'lorcana') FROM runs WHERE kind = 'abertura'"
                                            " AND substr(created_at, 1, 7) = ?", (month,))]
    for game in games_used:
        for key in ("sorte", "puxada"):
            scores = FUNCS[key](settings, con, ranked, game, db.now()[:10], month)
            if scores and max(scores.items(), key=lambda kv: (kv[1][0], -kv[0]))[0] == user_id:
                out.append({"board": key, "title": BOARDS[key][0], "game": game, "month": month})
    return out


def opt(con: sqlite3.Connection, user_id: int) -> bool:
    row = con.execute("SELECT ranked FROM users WHERE id = ?", (user_id,)).fetchone()
    return bool(row and row["ranked"])

