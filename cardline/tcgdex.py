"""Catálogo do Pokémon TCG pelo TCGdex (https://tcgdex.dev), em inglês e português.

O TCGdex usa os mesmos ids de set e de carta em todos os idiomas: a carta do catálogo é a internacional (inglês),
com o nome e a imagem da impressão brasileira quando o set saiu em português. Os preços são os do TCGplayer que o
TCGdex traz em cada carta: normal (ou holo, nas raras que só saem holo) e reverse holo (o "foil" do Pokémon).
"""

from __future__ import annotations

import html
import json
import re
import unicodedata
import urllib.error
import urllib.parse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from . import lorcast

API = "https://api.tcgdex.net/v2"
BACKUP = "https://limitlesstcg.nyc3.cdn.digitaloceanspaces.com/tpci"  # as imagens que o TCGdex não tem (Limitless TCG)
BACKUP_LIST = "https://limitlesstcg.com/cards/{abbr}?display=list"  # a lista do set lá: o número e o nome de cada carta
TCGPLAYER = "https://tcgcsv.com/tcgplayer/3"  # os produtos e os preços do TCGplayer (Pokémon é a categoria 3), via tcgcsv.com
UNLIMITED = {"Unlimited": "Normal", "Unlimited Holofoil": "Holofoil"}
PREFIX = "pkm-"
SKIP_SERIES = {"tcgp"}  # Pokémon TCG Pocket: só digital
LOOSE_SERIES = {"misc", "tk", "mc"}  # promos, kits de treinador, McDonald's: não saem em booster
NOT_BOOSTER = re.compile(r"promo|energ|trainer kit|my first battle|deck", re.I)
WORKERS = 8
# a Energia básica com o nome do tipo em português (o do Scarlet & Violet Energy): a versão especial de um set se chama
# "Basic Psychic Energy" no TCGdex, e "Energia Psychic Básica" em português
BASIC_ENERGY_PT = {"Grass": "Energia de Grama", "Fire": "Energia de Fogo", "Water": "Energia de Água", "Lightning": "Energia de Raios",
                   "Psychic": "Energia Psíquica", "Fighting": "Energia de Luta", "Darkness": "Energia de Escuridão",
                   "Metal": "Energia de Metal"}


def _api(path: str):
    return json.loads(lorcast.fetch(API + urllib.parse.quote(path), timeout=60))


def _maybe(path: str):
    try:
        return _api(path)
    except urllib.error.HTTPError as e:
        if e.code == 404:  # o set (ou a carta) não existe nesse idioma
            return None
        raise


def fetch_sets(known: dict[str, dict] | None = None) -> list[dict]:
    """Os sets de papel, no formato da tabela `sets`. A data e a sigla vêm do detalhe de cada set: só os que ainda
    não estão em `known` (código → linha) são consultados."""
    known = known or {}
    pt_names = {s["id"]: s["name"] for s in _api("/pt/sets")}
    brief = []
    for serie in _api("/en/series"):
        if serie["id"] in SKIP_SERIES:
            continue
        for s in (_api(f"/en/series/{serie['id']}") or {}).get("sets", []):
            brief.append((serie["id"], s))

    def detail(item):
        serie, s = item
        row = known.get(PREFIX + s["id"])
        if row is not None and row["released_at"] and row["abbr"]:
            return {"releaseDate": row["released_at"], "abbreviation": {"official": row["abbr"]}}
        return _maybe(f"/en/sets/{s['id']}") or {}

    with ThreadPoolExecutor(WORKERS) as ex:
        details = list(ex.map(detail, brief))
    out = []
    for (serie, s), d in zip(brief, details):
        count = (s.get("cardCount") or {}).get("official") or 0
        out.append({
            "code": PREFIX + s["id"], "id": s["id"], "name": s["name"], "released_at": d.get("releaseDate"),
            "game": "pokemon", "name_pt": pt_names.get(s["id"]),
            "booster": serie not in LOOSE_SERIES and count >= 40 and not s["id"].endswith("p")
            and not NOT_BOOSTER.search(s["name"]),
            "abbr": (d.get("abbreviation") or {}).get("official"),
            "symbol": f"{s['symbol']}.png" if s.get("symbol") else None, "card_count": count or None,
        })
    return out


def _market(tcg: dict, key: str) -> float | None:
    v = tcg.get(key) or {}
    return v.get("marketPrice") if v.get("marketPrice") is not None else v.get("midPrice")


def to_row(card: dict, pt: dict | None = None) -> dict:
    """Uma carta do TCGdex (o detalhe em inglês e, se houver, a versão em português) no formato da tabela."""
    tcg = (card.get("pricing") or {}).get("tcgplayer") or {}
    normal, holo, reverse = _market(tcg, "normal"), _market(tcg, "holofoil"), _market(tcg, "reverse-holofoil")
    product = next((v["productId"] for v in tcg.values() if isinstance(v, dict) and v.get("productId")), None)
    image, image_pt = card.get("image"), (pt or {}).get("image")
    number = str(card["localId"])
    m = re.match(r"\d+", number)
    kind = " · ".join(x for x in (card.get("category"), card.get("stage"), card.get("trainerType"),
                                  card.get("energyType")) if x)
    return {
        "id": PREFIX + card["id"], "game": "pokemon", "set_code": PREFIX + card["set"]["id"], "number": number,
        "sort_number": int(m.group()) if m else None, "name": card["name"], "name_pt": (pt or {}).get("name"),
        "version": None, "rarity": card.get("rarity"), "ink": "/".join(card.get("types") or []) or None,
        "type": kind or None, "cost": None,
        "image_small": f"{image}/low.webp" if image else None, "image_normal": f"{image}/high.webp" if image else None,
        "image_large": f"{image}/high.png" if image else None, "image_pt": f"{image_pt}/high.webp" if image_pt else None,
        "tcgplayer_url": f"https://www.tcgplayer.com/product/{product}" if product else None,
        # rara que só sai holo: o holo é o preço normal dela; o "foil" do Pokémon é o reverse holo
        "usd": normal if normal is not None else holo,
        "usd_foil": reverse if reverse is not None else (holo if normal is not None else None),
        "raw": json.dumps({k: card.get(k) for k in ("hp", "stage", "dexId", "illustrator", "variants", "regulationMark")}),
    }


def _backup_key(number: str) -> tuple[str, int] | None:
    """O número da carta como chave na fonte reserva: o prefixo e o número sem os zeros ("046" → ("", 46), "TG01" → ("TG", 1)).
    Número com outra forma (com letra no fim), None."""
    m = re.fullmatch(r"([A-Za-z]*)0*(\d+)", number)
    return (m.group(1).upper(), int(m.group(2))) if m else None


def backup_image(abbr: str | None, number: str, lang: str = "en", size: str = "LG") -> str | None:
    """A imagem da carta na fonte reserva, pela sigla do set (a da subcoleção, "BRS:TG", está no set dela, "BRS") e o número como
    está lá: só dígitos com três ("MEP/MEP_046_R_PT_LG.png"); com prefixo, sem os zeros ("BRS/BRS_TG1_R_EN_LG.png")."""
    key = _backup_key(number)
    if not abbr or key is None:
        return None
    code = abbr.split(":", 1)[0]
    shown = f"{key[0]}{key[1]}" if key[0] else f"{key[1]:03d}"
    return f"{BACKUP}/{code}/{code}_{shown}_R_{lang.upper()}_{size}.png"


def is_backup(url: str | None) -> bool:
    return bool(url) and url.startswith(BACKUP + "/")


def _plain(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower())


def backup_names(abbr: str) -> dict[tuple[str, int], tuple[str, str]]:
    """As cartas do set na lista da fonte reserva: (prefixo, número) → (nome, o número como está lá). A sigla pode ser a de
    outro set lá (a 30th Classic Collection tem "30C", e o "30C" do Limitless é a 30th Celebration: a 001 dela é a Exeggcute,
    não o Charizard), então a imagem de lá só vale para a carta com o mesmo nome no mesmo número. A subcoleção ("BRS:TG", a
    Trainer Gallery) está na lista do set dela, com o prefixo ("TG1"). Sem a lista (fora do ar), nada."""
    code = abbr.split(":", 1)[0]
    try:
        page = lorcast.fetch(BACKUP_LIST.format(abbr=urllib.parse.quote(code)), timeout=60)
    except OSError:
        return {}
    page = page.decode("utf-8", "replace") if isinstance(page, bytes) else page
    out: dict[tuple[str, int], tuple[str, str]] = {}
    for number, text in re.findall(rf'<a href="/cards/{re.escape(code)}/([A-Za-z]*\d+)">([^<]+)</a>', page):
        key = _backup_key(number)
        if key is not None and text.strip() != number:  # a 1ª coluna é o número, a 2ª, o nome
            out.setdefault(key, (html.unescape(text.strip()), number))
    return out


def _backup_entry(names: dict[tuple[str, int], tuple[str, str]], number: str) -> tuple[str, str] | None:
    """A carta da lista da fonte reserva no número da nossa: com o mesmo prefixo ou, se lá o set não tem esse prefixo, só pelo
    número (as promos do Sun & Moon são "SM01" aqui e "1" lá)."""
    key = _backup_key(number)
    if key is None:
        return None
    return names.get(key) or (names.get(("", key[1])) if key[0] and not any(k[0] == key[0] for k in names) else None)


def _bare(name: str) -> str:
    """O nome para comparar com o do TCGplayer: sem acento e pontuação, a Energia básica sem o "Basic", e a estrela ("Umbreon
    ☆") escrita, como lá ("Umbreon Star")."""
    return re.sub(r"^basic(?=[a-z]+energy$)", "", _plain(name.replace("☆", " Star")))


def subgroups(group: int) -> list[int]:
    """Os grupos do TCGplayer que são parte do set do grupo: a Radiant Collection do Generations ("Generations: Radiant
    Collection", com a mesma sigla, GEN) está no set do Generations no TCGdex, com as cartas RC1 a RC32. O grupo do set é o do
    nome mais parecido (`catalog.group_for`), e sem os subgrupos as cartas RC ficavam sem preço. Só vale o grupo de mesma sigla
    cujo nome começa com o do set e dois-pontos: a "30th Celebration Classic Collection" é outro set. Fora do ar, nenhum."""
    try:
        groups = json.loads(lorcast.fetch(f"{TCGPLAYER}/groups", timeout=60))["results"]
    except (OSError, ValueError, KeyError):
        return []
    main = next((g for g in groups if g["groupId"] == group), None)
    if main is None or not main.get("abbreviation"):
        return []
    return [g["groupId"] for g in groups if g["groupId"] != group and g.get("abbreviation") == main["abbreviation"]
            and g["name"].startswith(main["name"] + ":")]


def tcgplayer_prices(group: int) -> dict[tuple[str, int], list[tuple[str, int, dict[str, float]]]]:
    """Os produtos do grupo do set no TCGplayer (tcgcsv) com o preço de mercado de cada acabamento ("Normal", "Holofoil",
    "Reverse Holofoil"): (prefixo, número) → [(nome, productId, preços)]. Fora do ar, nada."""
    try:
        products = json.loads(lorcast.fetch(f"{TCGPLAYER}/{group}/products", timeout=60))["results"]
        prices = json.loads(lorcast.fetch(f"{TCGPLAYER}/{group}/prices", timeout=60))["results"]
    except (OSError, ValueError, KeyError):
        return {}
    by_product: dict[int, dict[str, float]] = {}
    for p in prices:
        value = p.get("marketPrice") if p.get("marketPrice") is not None else p.get("midPrice")
        if value is not None:
            # os sets antigos (Jungle, Neo) separam a 1ª edição da "Unlimited", que é a impressão comum: ela vale como a normal
            finish = UNLIMITED.get(p.get("subTypeName") or "Normal", p.get("subTypeName") or "Normal")
            by_product.setdefault(p["productId"], {}).setdefault(finish, value)
    out: dict[tuple[str, int], list] = {}
    for product in products:
        number = next((d.get("value") for d in product.get("extendedData", []) if d.get("name") == "Number"), None)
        key = _backup_key(str(number).split("/")[0]) if number else None  # "046/198" → ("", 46)
        if key is not None and product["productId"] in by_product:
            out.setdefault(key, []).append((product["name"], product["productId"], by_product[product["productId"]]))
    return out


def _title_name(title: str) -> str:
    """O nome do produto do TCGplayer sem o número e a variante que vêm nele ("Bulbasaur - 037", "Mew ex (Delta Species)")."""
    return _bare(re.sub(r"\s*[-–]\s*[A-Za-z]*\d+.*$|\s*[(\[].*?[)\]]", "", title))


def _tcgplayer_entry(entries: list[tuple[str, int, dict[str, float]]], name: str) -> tuple[str, int, dict[str, float]] | None:
    """O produto da carta no número dela: com o nome dela (o TCGplayer põe o número e a variante no nome: "Bulbasaur - 037",
    "Chikorita (Cosmos Holo)"); com a carta comum e uma variante no mesmo número, a comum; sem um só, nenhum. A Energia básica é
    "Basic Lightning Energy" lá e "Lightning Energy" no TCGdex: o "Basic" não conta. A cópia dos funcionários ("[Staff]") é
    outra carta: a promo de pré-lançamento tem as duas no mesmo número."""
    same = [e for e in entries if _title_name(e[0]) == _bare(name) and "[Staff]" not in e[0]]
    plain = [e for e in same if "(" not in e[0]]
    chosen = plain or same
    return chosen[0] if len(chosen) == 1 else None


def _named_entry(offer: dict[tuple[str, int], list], name: str) -> tuple[str, int, dict[str, float]] | None:
    """O produto da carta pelo nome, em qualquer número do grupo, se só um tem esse nome: na Classic Collection da Celebrations,
    a carta tem o número da original lá ("Charizard 4/102") e o da coleção aqui (CC002)."""
    same = [e for entries in offer.values() for e in entries if _title_name(e[0]) == _bare(name)]
    return same[0] if len(same) == 1 else None


def fetch_set_cards(set_id: str, langs: tuple[str, ...] = ("en", "pt"), group: int | None = None) -> list[dict]:
    """As cartas do set (id do TCGdex, sem o prefixo): uma consulta por carta, em paralelo. A carta sem imagem no TCGdex fica
    com a da fonte reserva, se lá o mesmo número é a carta do mesmo nome (`backup_names`); a impressão em português só se o
    TCGdex conhece a carta em português. A carta sem preço no TCGdex (as promos MEP) fica com o do TCGplayer, pelo grupo do set
    lá (`group`, o tcg_group_id) e nos subgrupos dele (`subgroups`), no mesmo número e com o mesmo nome (`tcgplayer_prices`)."""
    en = _api(f"/en/sets/{set_id}")
    pt = {}
    if "pt" in langs:
        pt = {c["id"]: c for c in (_maybe(f"/pt/sets/{set_id}") or {}).get("cards", [])}
    with ThreadPoolExecutor(WORKERS) as ex:
        cards = list(ex.map(lambda c: _maybe(f"/en/cards/{c['id']}"), en.get("cards", [])))
    rows = [to_row(c, pt.get(c["id"])) for c in cards if c]
    abbr = (en.get("abbreviation") or {}).get("official")
    lacking = any(not r["image_normal"] or (r["name_pt"] and not r["image_pt"]) for r in rows)
    names = backup_names(abbr) if abbr and lacking else {}
    for r in rows:
        there = _backup_entry(names, r["number"])
        if there is None or _plain(there[0]) != _plain(r["name"]):
            continue  # lá, o número é de outra carta (ou o set não está na lista): sem a reserva
        if not r["image_normal"] and (url := backup_image(abbr, there[1])):
            r["image_small"], r["image_normal"], r["image_large"] = backup_image(abbr, there[1], size="SM"), url, url
        if not r["image_pt"] and r["name_pt"] and (url := backup_image(abbr, there[1], "pt")):
            r["image_pt"] = url
    unpriced = [r for r in rows if r["usd"] is None and r["usd_foil"] is None]
    offers = [tcgplayer_prices(g) for g in (group, *subgroups(group))] if group and unpriced else []
    names = Counter(_bare(r["name"]) for r in rows)
    for r in unpriced:
        key = _backup_key(r["number"])
        found = next((e for o in offers if key and (e := _tcgplayer_entry(o.get(key, []), r["name"]))), None)
        if found is None and offers and names[_bare(r["name"])] == 1:
            found = _named_entry(offers[0], r["name"])  # o número lá é outro: pelo nome, se a carta é a única com ele
        if found is None:
            continue
        _, product, price = found
        normal, holo, reverse = price.get("Normal"), price.get("Holofoil"), price.get("Reverse Holofoil")
        # como o do TCGdex: a rara que só sai holo tem o holo como preço normal; o "foil" do Pokémon é o reverse holo
        r["usd"] = normal if normal is not None else holo
        r["usd_foil"] = reverse if reverse is not None else (holo if normal is not None else None)
        r["tcgplayer_url"] = r["tcgplayer_url"] or f"https://www.tcgplayer.com/product/{product}"
    for r in rows:  # depois do preço, que procura a carta pelo nome do TCGdex
        basic_energy_name(r)
    return rows


def basic_energy_name(row: dict) -> None:
    """A Energia básica de arte especial ("Basic Psychic Energy", a Hyper Rare dourada do 151) com o nome da comum ("Psychic
    Energy"): é a mesma carta, e o nome é o que junta as impressões. Com nomes diferentes, o rodapé lido "SVE PT 005" não
    trocava a dourada pela do deck (só troca entre impressões da mesma carta), as cópias não se seguiam e a lista do deck
    contava dois nomes (a pipeline #125)."""
    m = re.fullmatch(r"Basic (\w+) Energy", row["name"] or "")
    if m and m.group(1) in BASIC_ENERGY_PT:
        row["name"] = f"{m.group(1)} Energy"
        if row.get("name_pt"):
            row["name_pt"] = BASIC_ENERGY_PT[m.group(1)]
