"""Produtos selados da coleção (boosters, caixas, decks, boxes...), cotados pelo TCGplayer via tcgcsv.com.

Cada set tem o grupo dele no TCGplayer (sets.tcg_group_id, preenchido na sincronização dos ícones), na categoria
do jogo. Os produtos do grupo sem dados de carta (número, raridade) são os selados; o preço é o de mercado do dia.
"""

from __future__ import annotations

import io
import json
import re
import time
from datetime import datetime
from pathlib import Path

from . import db, games, lorcast
from .catalog import is_booster_name, tcgcsv
from .config import Settings
from .money import to_usd

PRODUCTS_TTL = 12 * 3600  # a lista de produtos de um set quase não muda


def _cache(settings: Settings, group: int, what: str):
    return settings.cache_dir / "tcgcsv" / f"{group}-{what}.json"


def _fetch(settings: Settings, group: int, what: str, ttl: float = 0, game: str = "lorcana",
           stale_ok: bool = False, daily: bool = False) -> list[dict]:
    """Uma lista do tcgcsv, guardada em cache. `stale_ok`: sem conexão, vale a última que foi carregada. `daily`: o que já foi
    carregado hoje vale (o tcgcsv atualiza os preços uma vez por dia)."""
    path = _cache(settings, group, what)
    if path.exists() and (ttl and time.time() - path.stat().st_mtime < ttl
                          or daily and datetime.fromtimestamp(path.stat().st_mtime).astimezone().date().isoformat() == db.now()[:10]):
        return json.loads(path.read_text())
    try:
        results = json.loads(lorcast.fetch(f"{tcgcsv(game)}/{group}/{what}"))["results"]
    except OSError:
        if stale_ok and path.exists():
            return json.loads(path.read_text())
        raise
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(results))
    return results


def short_name(name: str, set_name: str | None, game: str = "lorcana") -> str:
    """"Disney Lorcana: The First Chapter Booster Box" → "Booster Box"; "Reality Fracture - Play Booster" → "Play Booster"."""
    name = re.sub(games.get(game).product_prefix, "", name, flags=re.I) if games.get(game).product_prefix else name
    if set_name and name.lower().startswith(set_name.lower()):
        name = name[len(set_name):].strip(" -:") or name
    return name


def group_of(con, set_code: str) -> tuple[int, str, str]:
    """O grupo do set no TCGplayer, o nome do set e o jogo."""
    row = con.execute("SELECT tcg_group_id, name, game FROM sets WHERE code = ?", (set_code,)).fetchone()
    if row is None or row["tcg_group_id"] is None:
        raise LookupError("Este set não tem produtos no TCGplayer (ou os sets ainda não foram sincronizados).")
    return row["tcg_group_id"], row["name"], row["game"]


def products(settings: Settings, con, set_code: str, stale_ok: bool = False) -> list[dict]:
    """Os selados do set à venda no TCGplayer, com o preço de mercado de hoje (o booster avulso primeiro).
    `stale_ok`: sem conexão, os preços da última vez que foram carregados."""
    group, set_name, game = group_of(con, set_code)
    prices = {p["productId"]: p.get("marketPrice") for p in _fetch(settings, group, "prices", game=game, stale_ok=stale_ok, daily=True)
              if p.get("subTypeName") in (None, "Normal")}
    out = [{"product_id": p["productId"], "name": short_name(p["name"], set_name, game), "full_name": p["name"],
            "image": p.get("imageUrl"), "usd": prices.get(p["productId"])}
           for p in _fetch(settings, group, "products", PRODUCTS_TTL, game, stale_ok) if not p.get("extendedData")]
    order = ("Play Booster", "Booster Pack", "Draft Booster", "Set Booster", "Collector Booster", "Booster Box",
             "Booster Bundle", "Sleeved Booster", "Elite Trainer Box", "Starter Deck", "Gift Set", "Illumineer's Trove")
    rank = lambda p: next((i for i, k in enumerate(order) if p["name"].startswith(k)), len(order))  # noqa: E731
    return sorted(out, key=lambda p: (rank(p), p["name"]))


def items(con, user_id: int) -> list[dict]:
    """Os selados em estoque do usuário; `qty` é quanto ainda está fechado (o registrado menos os abertos)."""
    return [{**dict(r), "qty": r["qty"] - r["opened"]} for r in con.execute(
        "SELECT * FROM sealed WHERE qty > opened AND user_id = ? ORDER BY COALESCE(usd, 0) * (qty - opened) DESC, name",
        (user_id,))]


def owner(con, item_id: int) -> int | None:
    row = con.execute("SELECT user_id FROM sealed WHERE id = ?", (item_id,)).fetchone()
    return row["user_id"] if row else None


def boosters(con, user_id: int) -> list[dict]:
    """Os boosters em estoque, para escolher numa abertura (puxa o set e o valor de registro)."""
    return [x for x in items(con, user_id) if re.match(r"(Sleeved )?((Play|Draft|Set|Collector) )?Booster( Pack)?$", x["name"])]


def take(con, item_id: int, n: int) -> dict:
    """Abre `n` do selado (uma pipeline de abertura): saem do estoque, e voltam se a pipeline for excluída."""
    with con:
        if not con.execute("UPDATE sealed SET opened = opened + ? WHERE id = ? AND qty - opened >= ?",
                           (n, item_id, n)).rowcount:
            raise LookupError(f"Não há {n} desse booster fechado nos selados.")
    item = dict(con.execute("SELECT * FROM sealed WHERE id = ?", (item_id,)).fetchone())
    db.record_value(con, item["user_id"])
    return item


def give_back(con, item_id: int, n: int) -> None:
    with con:
        con.execute("UPDATE sealed SET opened = MAX(0, opened - ?) WHERE id = ?", (n, item_id))
    if (uid := owner(con, item_id)) is not None:
        db.record_value(con, uid)


def add(settings: Settings, con, set_code: str, product_id: int, qty: int, paid: float | None, currency: str,
        user_id: int) -> int:
    product = next((p for p in products(settings, con, set_code) if p["product_id"] == product_id), None)
    if product is None:
        raise LookupError("Produto não encontrado entre os selados do set.")
    with con:
        new_id = con.execute(
            "INSERT INTO sealed(product_id, set_code, name, image, qty, paid, paid_currency, paid_usd, usd, price_updated_at,"
            " added_at, registered_usd, user_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (product_id, set_code, product["name"], product["image"], qty, paid, currency.upper() if paid else None,
             to_usd(settings, paid, currency), product["usd"], db.now(), db.now(), product["usd"], user_id)).lastrowid
        record_price(con, product_id, product["usd"])
    db.record_value(con, user_id)
    return new_id


def update(settings: Settings, con, item_id: int, qty: int | None, paid: float | None, currency: str | None,
           paid_sent: bool) -> None:
    row = con.execute("SELECT * FROM sealed WHERE id = ?", (item_id,)).fetchone()
    if row is None:
        raise LookupError("Selado não encontrado.")
    with con:
        if qty is not None:  # a quantidade da página é a que está fechada: os abertos continuam contados
            con.execute("UPDATE sealed SET qty = ? + opened WHERE id = ?", (qty, item_id))
        if paid_sent:
            cur = (currency or row["paid_currency"] or "BRL").upper()
            con.execute("UPDATE sealed SET paid = ?, paid_currency = ?, paid_usd = ? WHERE id = ?",
                        (paid, cur if paid else None, to_usd(settings, paid, cur), item_id))
    db.record_value(con, row["user_id"])


def record_price(con, product_id: int | None, usd: float | None) -> None:
    """O preço de mercado do selado no dia (o último do dia vale), para o gráfico do detalhe."""
    if product_id is not None and usd is not None:
        con.execute("INSERT OR REPLACE INTO sealed_prices(product_id, day, usd) VALUES (?, ?, ?)",
                    (product_id, db.now()[:10], usd))


def price_series(con, product_id: int) -> list[dict]:
    """O preço de mercado do selado em cada dia guardado, com o de agora no dia de hoje."""
    out = {r["day"]: r["usd"] for r in con.execute(
        "SELECT day, usd FROM sealed_prices WHERE product_id = ? ORDER BY day", (product_id,))}
    now = con.execute("SELECT usd FROM sealed WHERE product_id = ? AND usd IS NOT NULL ORDER BY price_updated_at DESC"
                      " LIMIT 1", (product_id,)).fetchone()
    if now is not None:
        out[db.now()[:10]] = now["usd"]
    return [{"day": d, "usd": v} for d, v in sorted(out.items())]


# --- a foto do produto sem o fundo branco ------------------------------------------------------

IMAGE_URL = "https://tcgplayer-cdn.tcgplayer.com/product/{product}_{width}w.jpg"
IMAGE_WIDTHS = (200, 400)


def cutout(data: bytes) -> bytes:
    """A foto do TCGplayer tem fundo branco, que vira um retângulo claro na página (pior no tema escuro). O branco
    ligado à borda da foto fica transparente, com a beirada suave (o JPG deixa um halo claro); o branco de dentro do
    produto fica. Sai em WebP com transparência, recortado no produto."""
    import cv2
    import numpy as np
    from PIL import Image

    rgb = np.asarray(Image.open(io.BytesIO(data)).convert("RGB"))
    light = rgb.min(axis=2)
    near = (light >= 232).astype(np.uint8)
    _, labels = cv2.connectedComponents(near, connectivity=4)
    edge = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    background = np.isin(labels, edge[edge > 0])
    alpha = np.where(background, 0, 255).astype(np.float32)
    # a beirada: perto do fundo, quanto mais claro o pixel, mais transparente (some o halo do JPG)
    ring = cv2.dilate(background.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool) & ~background
    whiteness = np.clip((light.astype(np.float32) - 190) / 55, 0, 1)
    alpha[ring] = 255 * (1 - whiteness[ring])
    alpha = cv2.GaussianBlur(alpha, (3, 3), 0)
    rgba = np.dstack([rgb, alpha.clip(0, 255).astype(np.uint8)])
    ys, xs = np.nonzero(rgba[:, :, 3] > 8)
    if len(xs):
        pad = 2
        rgba = rgba[max(0, ys.min() - pad):ys.max() + pad + 1, max(0, xs.min() - pad):xs.max() + pad + 1]
    out = io.BytesIO()
    Image.fromarray(rgba, "RGBA").save(out, "WEBP", quality=90, method=5)
    return out.getvalue()


def image_file(settings: Settings, product_id: int, width: int) -> Path:
    """A foto do selado, sem o fundo, guardada em cache (baixa do TCGplayer na primeira vez)."""
    width = width if width in IMAGE_WIDTHS else IMAGE_WIDTHS[0]
    path = settings.cache_dir / "sealed" / f"{product_id}_{width}.webp"
    if not path.exists():
        try:
            data = lorcast.fetch(IMAGE_URL.format(product=product_id, width=width), timeout=30)
        except OSError:
            if width == IMAGE_WIDTHS[0]:
                raise
            return image_file(settings, product_id, IMAGE_WIDTHS[0])  # nem todo produto tem a foto maior
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        tmp.write_bytes(cutout(data))
        tmp.replace(path)
    return path


def remove(con, item_id: int) -> None:
    uid = owner(con, item_id)
    with con:
        if not con.execute("DELETE FROM sealed WHERE id = ?", (item_id,)).rowcount:
            raise LookupError("Selado não encontrado.")
    db.record_value(con, uid)


def refresh_prices(settings: Settings, con, progress=lambda fraction, message=None: None,
                   user_id: int | None = None, force: bool = False) -> int:
    """Preço de mercado de hoje dos selados (de um usuário, ou de todos): uma consulta ao tcgcsv por set. O set que já foi
    carregado hoje usa o que está guardado (a fonte muda uma vez por dia), a menos que `force`."""
    sets = [r[0] for r in con.execute("SELECT DISTINCT set_code FROM sealed WHERE product_id IS NOT NULL"
                                      " AND (? IS NULL OR user_id = ?)", (user_id, user_id))]
    n = 0
    for i, code in enumerate(sets):
        group, set_name, game = group_of(con, code)
        progress(i / max(1, len(sets)), f"Selados {i + 1} de {len(sets)}: {set_name}")
        prices = {p["productId"]: p.get("marketPrice") for p in _fetch(settings, group, "prices", game=game, daily=not force)
                  if p.get("subTypeName") in (None, "Normal")}
        with con:
            for r in con.execute("SELECT id, product_id FROM sealed WHERE set_code = ?", (code,)).fetchall():
                if prices.get(r["product_id"]) is not None:
                    con.execute("UPDATE sealed SET usd = ?, price_updated_at = ? WHERE id = ?",
                                (prices[r["product_id"]], db.now(), r["id"]))
                    record_price(con, r["product_id"], prices[r["product_id"]])
                    n += 1
    db.record_value(con, user_id)  # sem usuário: o preço de mercado mudou para todos
    return n


# --- pipeline de selados: os boosters do vídeo ---------------------------------------------


def booster_product(settings: Settings, con, set_code: str, stale_ok: bool = False) -> dict | None:
    """O booster avulso do set no TCGplayer (todas as artes têm o mesmo produto e preço)."""
    return next((p for p in products(settings, con, set_code, stale_ok) if is_booster_name(p["name"])), None)


def market_booster(settings: Settings, con, set_code: str) -> dict | None:
    """O booster avulso do set com o preço de mercado do TCGplayer: o de agora ou, sem conexão, o último carregado.
    None: o set não tem booster com preço no TCGplayer (ou nunca deu para carregar)."""
    try:
        product = booster_product(settings, con, set_code, stale_ok=True)
    except (OSError, ValueError, KeyError, LookupError):
        return None
    return product if product and product["usd"] is not None else None


def price_packs(settings: Settings, con, scan: dict, progress=lambda fraction, message=None: None) -> tuple[int, list[str]]:
    """Preço de mercado de cada booster na hora do registro. Fica como estava ao reprocessar (o booster que
    trocou de set recebe o preço de agora). Devolve (quantos mantiveram o preço, sets sem preço agora)."""
    found, missing, listed = {}, [], {}
    names = {r["code"]: r["name"] for r in con.execute("SELECT code, name FROM sets")}
    for code in sorted({p["set"] for p in scan["packs"] if p.get("product")}):  # os outros selados, escolhidos na página
        try:
            listed[code] = {x["product_id"]: x for x in products(settings, con, code, stale_ok=True)}
        except (OSError, ValueError, KeyError, LookupError):
            listed[code] = {}
    for code in sorted({p["set"] for p in scan["packs"] if not p.get("product")}):
        progress(None, f"Buscando o preço do booster de {names.get(code, code)}")
        try:
            found[code] = booster_product(settings, con, code)
        except (OSError, ValueError, KeyError, LookupError):
            found[code] = None
        if found[code] is None:
            missing.append(code)
    kept = 0
    for p in scan["packs"]:
        if p.get("product"):
            product = listed[p["set"]].get(p["product_id"])
            key = f"{p['set']}/{p['product_id']}"
            if p.get("manual_usd") is not None:
                p.update(price_usd=p["manual_usd"], price_key="manual")
            elif p.get("price_usd") is not None and p.get("price_key") == key:
                kept += 1
            elif product and product["usd"] is not None:
                p.update(price_usd=product["usd"], price_key=key)
            if product:
                p["image"] = product["image"]
            continue
        product = found.get(p["set"])
        if p.get("manual_usd") is not None:  # valor editado na página: fixo
            p.update(price_usd=p["manual_usd"], price_key="manual")
        elif p.get("price_usd") is not None and p.get("price_key") == p["set"]:
            kept += 1
        elif product:
            p.update(price_usd=product["usd"], price_key=p["set"])
        if product:
            p.update(product_id=product["product_id"], image=product["image"])
    return kept, missing


def register_packs(settings: Settings, con, run_id: int, scan: dict, paid: float | None, currency: str | None) -> int:
    """Os boosters do vídeo (e os outros selados escolhidos na foto) viram selados da coleção, um item por set e
    produto (substitui o que esta pipeline tinha registrado; os já abertos numa abertura continuam abertos). O valor
    pago é dividido igualmente entre eles. Um com valor editado vira um item à parte, com o valor fixo (a atualização
    de preços não mexe nele)."""
    groups: dict[tuple, list[dict]] = {}
    for p in scan["packs"]:
        groups.setdefault((p["set"], p.get("name") or "Booster Pack", p.get("manual_usd")), []).append(p)
    each = round(paid / len(scan["packs"]), 2) if paid and scan["packs"] else None
    each_usd = to_usd(settings, each, currency or "BRL") if each else None
    now = db.now()
    user_id = con.execute("SELECT user_id FROM runs WHERE id = ?", (run_id,)).fetchone()["user_id"]  # o dono da pipeline
    with con:
        # o item com valor fixo não tem produto do TCGplayer (é assim que a atualização de preços o deixa quieto)
        existing = {(r["set_code"], r["name"], r["usd"] if r["product_id"] is None else None): r
                    for r in con.execute("SELECT * FROM sealed WHERE run_id = ?", (run_id,))}
        for key, items in groups.items():
            code, name, fixed = key
            first = items[0]
            prices = [i["price_usd"] for i in items if i.get("price_usd") is not None]
            registered = round(sum(prices) / len(prices), 4) if prices else None
            values = (None if fixed is not None else first.get("product_id"), first.get("image"), len(items), each,
                      currency if each else None, each_usd, registered)
            if key in existing:
                con.execute("UPDATE sealed SET product_id = ?, image = ?, qty = MAX(?, opened), paid = ?, paid_currency = ?,"
                            " paid_usd = ?, registered_usd = ?, usd = ?, name = ? WHERE id = ?",
                            (*values, fixed if fixed is not None else existing[key]["usd"] or registered, name,
                             existing[key]["id"]))
            else:
                con.execute("INSERT INTO sealed(product_id, image, qty, paid, paid_currency, paid_usd, registered_usd, usd,"
                            " set_code, name, price_updated_at, added_at, run_id, user_id)"
                            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            (*values, fixed if fixed is not None else registered, code, name, now, now, run_id,
                             user_id))
        for key, row in existing.items():
            if key not in groups:  # saiu da identificação: o que já foi aberto fica registrado como aberto
                if row["opened"]:
                    con.execute("UPDATE sealed SET qty = opened WHERE id = ?", (row["id"],))
                else:
                    con.execute("DELETE FROM sealed WHERE id = ?", (row["id"],))
    db.record_value(con, user_id)
    return sum(len(v) for v in groups.values())

