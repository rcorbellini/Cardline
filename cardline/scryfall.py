"""Catálogo de Magic: The Gathering pelo Scryfall (https://scryfall.com/docs/api).

Sets, cartas, imagens e preços de mercado do TCGplayer (`prices.usd` / `usd_foil`). A carta do catálogo é a
impressão em inglês; a impressão em português do mesmo set (o mesmo número de colecionador) entra como o nome e a
imagem em português da mesma carta, para o reconhecimento comparar com as duas. A Wizards imprimiu Magic em
português até Modern Horizons 3 (2024); sets depois disso só têm a versão em inglês.

As fichas e os emblemas ficam num set à parte no Scryfall (o `tbfz` do `bfz`). Aqui elas entram no set de origem,
com a raridade `token` e o número com um T na frente: o reconhecimento as acha sem um set a mais para procurar, e as
coleções para completar as deixam de fora. O Scryfall não tem fichas em português (a arte casa com a em inglês).
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse

from . import lorcast
from .games import TOKEN  # no Scryfall as fichas são "common"

API = "https://api.scryfall.com"
HEADERS = {"Accept": "application/json"}  # o Scryfall pede User-Agent e Accept em toda chamada
_INTERVAL = 0.1  # a documentação pede 50–100 ms entre chamadas...
_SEARCH_INTERVAL = 0.5  # ...e no máximo 2 por segundo na busca de cartas (com as fichas, 3 buscas seguidas por set davam 429)
_last = 0.0
PREFIX = "mtg-"
# tipos de set que saem em booster (os outros: commander, promos, tokens, digitais...)
BOOSTER_TYPES = {"core", "expansion", "masters", "draft_innovation", "funny"}
TOKEN_SORT = 100_000  # as fichas vêm depois das cartas do set, na ordem do número delas
SETS_TTL = 3600  # a lista de sets é buscada de novo depois disso (o servidor fica dias no ar, e sets novos saem)
_sets_cache: tuple[float, list[dict]] | None = None


def _api(url: str) -> dict:
    global _last
    wait = (_SEARCH_INTERVAL if "/cards/search" in url else _INTERVAL) - (time.monotonic() - _last)
    if wait > 0:
        time.sleep(wait)
    _last = time.monotonic()
    return json.loads(lorcast.fetch(url if url.startswith("http") else API + url, timeout=60, headers=HEADERS))


def _all_sets() -> list[dict]:
    """A lista de sets do Scryfall, como ele manda; uma busca só por sincronização (ela vale `SETS_TTL`)."""
    global _sets_cache
    if _sets_cache is None or time.monotonic() - _sets_cache[0] > SETS_TTL:
        _sets_cache = (time.monotonic(), _api("/sets")["data"])
    return _sets_cache[1]


def token_sets(code: str) -> list[str]:
    """Os sets de fichas do set (código do Scryfall, sem o prefixo): o `tbfz` do `bfz`, os dois do Commander..."""
    return [s["code"] for s in _all_sets()
            if s.get("set_type") == "token" and s.get("parent_set_code") == code and not s.get("digital")]


def fetch_sets() -> list[dict]:
    """Os sets de papel (sem os só digitais), no formato da tabela `sets`."""
    out = []
    for s in _all_sets():
        if s.get("digital"):
            continue
        out.append({
            "code": PREFIX + s["code"], "id": s["id"], "name": s["name"], "released_at": s.get("released_at"),
            "game": "magic", "booster": s.get("set_type") in BOOSTER_TYPES and not s.get("parent_set_code"),
            "abbr": s["code"].upper(), "symbol": s.get("icon_svg_uri"), "card_count": s.get("card_count"),
            "printed_size": s.get("printed_size"),
        })
    return out


def _search(query: str) -> list[dict]:
    """Todas as páginas de uma busca (175 cartas por página); nenhuma carta = lista vazia."""
    url = f"/cards/search?{urllib.parse.urlencode({'q': query, 'unique': 'prints', 'order': 'set'})}"
    cards: list[dict] = []
    while url:
        try:
            page = _api(url)
        except urllib.error.HTTPError as e:
            if e.code == 404:  # o Scryfall responde 404 quando a busca não acha nada
                return cards
            raise
        cards += page.get("data", [])
        url = page.get("next_page") if page.get("has_more") else None
    return cards


def _num(value) -> float | None:
    try:
        return float(value) if value not in (None, "") else None
    except ValueError:
        return None


def _images(c: dict) -> dict:
    """As imagens da carta; nas de duas faces, as da frente (é a face que aparece ao abrir o booster)."""
    return c.get("image_uris") or ((c.get("card_faces") or [{}])[0].get("image_uris")) or {}


def to_row(c: dict) -> dict:
    """Uma carta do Scryfall no formato da tabela `cards`."""
    face = (c.get("card_faces") or [{}])[0]
    colors = c.get("colors") if c.get("colors") is not None else face.get("colors") or []
    prices = c.get("prices") or {}
    images = _images(c)
    number = str(c["collector_number"])
    m = re.match(r"\d+", number)
    return {
        "id": PREFIX + c["id"], "game": "magic", "set_code": PREFIX + c["set"], "number": number,
        "sort_number": int(m.group()) if m else None, "name": c["name"], "name_pt": None, "version": None,
        "rarity": c.get("rarity"),
        "ink": "/".join(colors) or "C", "type": c.get("type_line") or face.get("type_line"),
        "cost": int(c["cmc"]) if c.get("cmc") is not None else None,
        "image_small": images.get("small"), "image_normal": images.get("normal"), "image_large": images.get("large"),
        "image_pt": None, "tcgplayer_url": (c.get("purchase_uris") or {}).get("tcgplayer"),
        "usd": _num(prices.get("usd")), "usd_foil": _num(prices.get("usd_foil")) or _num(prices.get("usd_etched")),
        "raw": json.dumps({k: c.get(k) for k in ("oracle_id", "lang", "frame", "border_color", "finishes",
                                                 "promo_types", "tcgplayer_id", "booster")}),  # booster: sai em booster
    }


def token_row(c: dict, parent: str) -> dict:
    """Uma ficha (ou emblema) do Scryfall como carta do set de origem: o número ganha um T para não bater com o da
    carta de mesmo número do set."""
    row = to_row(c)
    number = str(c["collector_number"])
    row.update(set_code=PREFIX + parent, number=f"T{number}", rarity=TOKEN,
               sort_number=TOKEN_SORT + (row["sort_number"] or 0),
               raw=json.dumps({**json.loads(row["raw"]), "token_set": c["set"]}))
    return row


def fetch_set_cards(code: str, langs: tuple[str, ...] = ("en", "pt")) -> list[dict]:
    """As cartas do set (código do Scryfall, sem o prefixo), com nome e imagem em português quando houver, e as fichas
    dele no fim."""
    rows = [to_row(c) for c in _search(f"e:{code} lang:en")]
    if "pt" in langs and rows:
        by_number = {r["number"]: r for r in rows}
        for c in _search(f"e:{code} lang:pt"):
            row = by_number.get(str(c["collector_number"]))
            if row is None:
                continue
            row["name_pt"] = c.get("printed_name") or ((c.get("card_faces") or [{}])[0].get("printed_name"))
            if c.get("image_status") not in (None, "missing", "placeholder"):
                row["image_pt"] = _images(c).get("normal")
    if rows:
        seen = {r["number"] for r in rows}
        for tokens in token_sets(code):
            for c in _search(f"e:{tokens} lang:en"):
                row = token_row(c, code)
                if row["number"] in seen:  # o segundo set de fichas do mesmo set repete os números: vai o código dele
                    row["number"] = f"{tokens.upper()}-{c['collector_number']}"
                seen.add(row["number"])
                rows.append(row)
    return rows
