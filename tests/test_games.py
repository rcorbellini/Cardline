import io
import json
import sqlite3

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from cardline import catalog, db, games, lorcast, scryfall, sealed, tcgdex
from cardline.config import Settings
from cardline.index import image_path
from cardline.scan import _segment
from cardline.server import create_app


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-08"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-08"))
    return Settings(root=tmp_path)


def scry(number, name, rarity="common", colors=("U",), usd="0.10", foil="0.50", lang="en", printed=None, image="normal.jpg"):
    return {"id": f"id-{lang}-{number}", "set": "m21", "collector_number": number, "name": name, "printed_name": printed,
            "lang": lang, "rarity": rarity, "colors": list(colors), "type_line": "Creature", "cmc": 2.0,
            "image_uris": {"small": "s.jpg", "normal": image, "large": "l.jpg"}, "image_status": "highres_scan",
            "prices": {"usd": usd, "usd_foil": foil}, "purchase_uris": {"tcgplayer": "https://tcgplayer.com/x"}}


def test_magic_cards_come_with_the_portuguese_print(monkeypatch):
    def search(query):
        if "lang:pt" in query:
            return [scry("1", "Ugin, the Spirit Dragon", lang="pt", printed="Ugin, o Dragão Espírito", image="pt.jpg")]
        return [scry("1", "Ugin, the Spirit Dragon", "mythic", (), "12.23", None), scry("2", "Bolt", colors=("R", "U"))]

    monkeypatch.setattr(scryfall, "_search", search)
    monkeypatch.setattr(scryfall, "_all_sets", lambda: [])  # sem set de fichas
    ugin, bolt = scryfall.fetch_set_cards("m21")
    assert ugin["id"] == "mtg-id-en-1" and ugin["set_code"] == "mtg-m21" and ugin["game"] == "magic"
    assert ugin["name_pt"] == "Ugin, o Dragão Espírito" and ugin["image_pt"] == "pt.jpg"
    assert ugin["ink"] == "C" and ugin["usd"] == 12.23 and ugin["usd_foil"] is None  # incolor; sem preço foil
    assert bolt["ink"] == "R/U" and bolt["image_pt"] is None and bolt["usd_foil"] == 0.5


def test_pokemon_prices_holo_and_reverse():
    card = {"id": "sv01-025", "localId": "025", "name": "Pikachu", "rarity": "Rare", "types": ["Lightning"],
            "category": "Pokemon", "stage": "Basic", "image": "https://assets.tcgdex.net/en/sv/sv01/025", "set": {"id": "sv01"},
            "pricing": {"tcgplayer": {"holofoil": {"productId": 7, "marketPrice": 3.0},
                                      "reverse-holofoil": {"productId": 7, "marketPrice": 4.5}}}}
    row = tcgdex.to_row(card, {"name": "Pikachu", "image": "https://assets.tcgdex.net/pt/sv/sv01/025"})
    assert row["id"] == "pkm-sv01-025" and row["set_code"] == "pkm-sv01" and row["ink"] == "Lightning"
    assert row["usd"] == 3.0 and row["usd_foil"] == 4.5  # a rara só sai holo: holo é o preço normal; o reverse é o "foil"
    assert row["image_normal"].endswith("/en/sv/sv01/025/high.webp") and row["image_pt"].endswith("/pt/sv/sv01/025/high.webp")
    assert row["tcgplayer_url"] == "https://www.tcgplayer.com/product/7" and row["type"] == "Pokemon · Basic"
    common = tcgdex.to_row({**card, "pricing": {"tcgplayer": {"normal": {"marketPrice": 0.1}, "holofoil": {"marketPrice": 2}}}})
    assert common["usd"] == 0.1 and common["usd_foil"] == 2 and common["name_pt"] is None


def test_pokemon_cards_without_an_image_get_the_one_from_the_backup_source(monkeypatch):
    def api(path):
        assert path == "/en/sets/xyz"
        return {"abbreviation": {"official": "XYZ"}, "cards": [{"id": "xyz-007"}, {"id": "xyz-TG01"}, {"id": "xyz-008"}, {"id": "xyz-009"}]}

    def maybe(path):
        if path == "/pt/sets/xyz":
            return {"cards": [{"id": "xyz-007", "name": "Carta Sete"}]}
        local = path.rsplit("-", 1)[-1]
        return {"id": path.rsplit("/", 1)[-1], "localId": local, "name": f"Card {local}", "set": {"id": "xyz"},
                **({"image": "https://assets.tcgdex.net/en/x/xyz/008"} if local == "008" else {})}

    listing = ('<td><a href="/cards/XYZ/7">7</a></td><td><a href="/cards/XYZ/7">Card 007</a></td>'
               '<td><a href="/cards/XYZ/9">9</a></td><td><a href="/cards/XYZ/9">Another &#039;Card</a></td>')
    asked = []
    monkeypatch.setattr(tcgdex, "_api", api)
    monkeypatch.setattr(tcgdex, "_maybe", maybe)
    monkeypatch.setattr(tcgdex.lorcast, "fetch", lambda url, timeout=60: asked.append(url) or listing.encode())
    seven, trainer_gallery, eight, nine = tcgdex.fetch_set_cards("xyz")
    assert asked == ["https://limitlesstcg.com/cards/XYZ?display=list"]
    assert nine["image_normal"] is None  # lá, o número 9 é outra carta (a sigla de outro set): a imagem de lá não serve
    assert tcgdex.backup_names("XYZ") == {("", 7): ("Card 007", "7"), ("", 9): ("Another 'Card", "9")}
    assert seven["image_normal"] == seven["image_large"] == f"{tcgdex.BACKUP}/XYZ/XYZ_007_R_EN_LG.png"
    assert seven["image_small"].endswith("/XYZ_007_R_EN_SM.png") and seven["image_pt"].endswith("/XYZ_007_R_PT_LG.png")
    assert trainer_gallery["image_normal"] is None  # o TG01 não está na lista de lá
    assert eight["image_normal"] == "https://assets.tcgdex.net/en/x/xyz/008/high.webp"  # a do TCGdex fica
    assert eight["image_pt"] is None  # o TCGdex não conhece a carta em português: a reserva em português nem é tentada


def test_the_backup_source_finds_the_subset_and_the_promo_numbers_of_its_list(monkeypatch):
    """A subcoleção ("BRS:TG", a Trainer Gallery) está na lista do set dela com o prefixo e sem os zeros ("TG1"); as promos do
    Sun & Moon são "SM01" aqui e "1" lá. O nome continua tendo de bater."""
    lists = {"BRS": '<a href="/cards/BRS/1">1</a><a href="/cards/BRS/1">Exeggcute</a>'
                    '<a href="/cards/BRS/TG1">TG1</a><a href="/cards/BRS/TG1">Flareon</a>',
             "SMP": '<a href="/cards/SMP/1">1</a><a href="/cards/SMP/1">Rowlet</a>'}
    monkeypatch.setattr(tcgdex.lorcast, "fetch", lambda url, timeout=60: lists[url.split("/cards/")[1].split("?")[0]].encode())
    trainer = tcgdex.backup_names("BRS:TG")
    assert tcgdex._backup_entry(trainer, "TG01") == ("Flareon", "TG1")
    assert tcgdex._backup_entry(trainer, "TG02") is None  # o 2 do set principal não serve: lá o prefixo existe
    assert tcgdex.backup_image("BRS:TG", "TG1", "pt").endswith("/BRS/BRS_TG1_R_PT_LG.png")
    assert tcgdex._backup_entry(tcgdex.backup_names("SMP"), "SM01") == ("Rowlet", "1")
    assert tcgdex.backup_image("SMP", "1").endswith("/SMP/SMP_001_R_EN_LG.png")


def test_a_pokemon_card_without_a_price_takes_the_tcgplayer_one_by_number_and_name(monkeypatch):
    """A carta sem preço no TCGdex (as promos MEP) fica com o do TCGplayer, pelo grupo do set lá, no mesmo número e com o mesmo
    nome; com a comum e uma variante no mesmo número, a comum. A carta com preço no TCGdex fica com o dele, e a de outro nome
    no número, sem preço."""
    def api(path):
        return {"abbreviation": {"official": "XYZ"}, "cards": [{"id": f"xyz-{n}"} for n in ("023", "037", "046", "050")]}

    names = {"023": "Mega Charizard X ex", "037": "Bulbasaur", "046": "Chikorita", "050": "Tepig"}

    def maybe(path):
        if path.startswith("/pt/"):
            return None
        local = path.rsplit("-", 1)[-1]
        priced = {"pricing": {"tcgplayer": {"holofoil": {"marketPrice": 1.5}}}} if local == "050" else {}
        return {"id": f"xyz-{local}", "localId": local, "name": names[local], "set": {"id": "xyz"}, "image": "https://assets.tcgdex.net/x", **priced}

    products = [{"productId": 1, "name": "Mega Charizard X ex - 023", "extendedData": [{"name": "Number", "value": "023"}]},
                {"productId": 2, "name": "Bulbasaur - 037", "extendedData": [{"name": "Number", "value": "037"}]},
                {"productId": 3, "name": "Bulbasaur - 037 (Cosmos Holo)", "extendedData": [{"name": "Number", "value": "037"}]},
                {"productId": 4, "name": "Cyndaquil - 046", "extendedData": [{"name": "Number", "value": "046"}]},
                {"productId": 5, "name": "Tepig - 050", "extendedData": [{"name": "Number", "value": "050"}]}]
    prices = [{"productId": 1, "subTypeName": "Holofoil", "marketPrice": 25.56}, {"productId": 2, "subTypeName": "Holofoil", "marketPrice": 19.22},
              {"productId": 3, "subTypeName": "Holofoil", "marketPrice": 2.0}, {"productId": 4, "subTypeName": "Holofoil", "marketPrice": 9.0},
              {"productId": 5, "subTypeName": "Holofoil", "marketPrice": 3.0}]

    def fetch(url, timeout=60):
        if url == f"{tcgdex.TCGPLAYER}/groups":
            return json.dumps({"results": [{"groupId": 777, "name": "XYZ", "abbreviation": "XYZ"}]}).encode()
        assert url.startswith(f"{tcgdex.TCGPLAYER}/777/")
        return json.dumps({"results": products if url.endswith("/products") else prices}).encode()

    monkeypatch.setattr(tcgdex, "_api", api)
    monkeypatch.setattr(tcgdex, "_maybe", maybe)
    monkeypatch.setattr(tcgdex.lorcast, "fetch", fetch)
    monkeypatch.setattr(tcgdex, "backup_names", lambda abbr: {})
    mega, bulba, chiko, tepig = tcgdex.fetch_set_cards("xyz", langs=(), group=777)
    assert (mega["usd"], mega["usd_foil"], mega["tcgplayer_url"]) == (25.56, None, "https://www.tcgplayer.com/product/1")
    assert bulba["usd"] == 19.22  # a comum, não a Cosmos Holo do mesmo número
    assert chiko["usd"] is None  # no 046 do TCGplayer está outra carta
    assert tepig["usd"] == 1.5  # o preço do TCGdex fica
    assert tcgdex.fetch_set_cards("xyz", langs=())[0]["usd"] is None  # sem o grupo do set, nada


def test_the_tcgplayer_price_comes_also_from_the_subgroup_the_unlimited_print_and_the_basic_energy(monkeypatch):
    """A Radiant Collection do Generations é outro grupo no TCGplayer ("Generations: Radiant Collection", mesma sigla), e as
    cartas RC do set ficam com o preço de lá; a "30th Celebration Classic Collection", de mesma sigla mas outro set, não entra.
    Nos sets antigos, a impressão "Unlimited" vale como a comum (a 1ª edição não). A "Basic Lightning Energy" do TCGplayer é a
    "Lightning Energy" do TCGdex."""
    names = {"RC6": "Flareon EX", "3": "Flareon", "4": "Lightning Energy", "RC7": "Vaporeon"}
    monkeypatch.setattr(tcgdex, "_api", lambda path: {"cards": [{"id": f"g1-{n}"} for n in names]})
    monkeypatch.setattr(tcgdex, "_maybe", lambda path: {"id": path.rsplit("/", 1)[-1], "localId": path.rsplit("-", 1)[-1],
                                                        "name": names[path.rsplit("-", 1)[-1]], "set": {"id": "g1"}, "image": "https://x"})
    monkeypatch.setattr(tcgdex, "backup_names", lambda abbr: {})
    groups = [{"groupId": 1728, "name": "Generations", "abbreviation": "GEN"},
              {"groupId": 1729, "name": "Generations: Radiant Collection", "abbreviation": "GEN"},
              {"groupId": 1730, "name": "Generations Classic Collection", "abbreviation": "GEN"},
              {"groupId": 1731, "name": "Generations: Outra Sigla", "abbreviation": "GNX"}]
    number = lambda n: [{"name": "Number", "value": n}]  # noqa: E731
    catalog_of = {
        1728: ([{"productId": 1, "name": "Flareon (3)", "extendedData": number("3/83")},
                {"productId": 2, "name": "Basic Lightning Energy - 004", "extendedData": number("4")}],
               [{"productId": 1, "subTypeName": "1st Edition Holofoil", "marketPrice": 300.0},
                {"productId": 1, "subTypeName": "Unlimited Holofoil", "marketPrice": 90.0},
                {"productId": 2, "subTypeName": "Normal", "marketPrice": 0.15}]),
        1729: ([{"productId": 3, "name": "Flareon EX", "extendedData": number("RC6/RC32")}],
               [{"productId": 3, "subTypeName": "Holofoil", "marketPrice": 85.0}]),
        1730: ([{"productId": 4, "name": "Vaporeon", "extendedData": number("RC7")}], [{"productId": 4, "marketPrice": 9.0}]),
        1731: ([{"productId": 5, "name": "Vaporeon", "extendedData": number("RC7")}], [{"productId": 5, "marketPrice": 9.0}]),
    }

    def fetch(url, timeout=60):
        if url.endswith("/groups"):
            return json.dumps({"results": groups}).encode()
        products, prices = catalog_of[int(url.split("/")[-2])]
        return json.dumps({"results": products if url.endswith("/products") else prices}).encode()

    monkeypatch.setattr(tcgdex.lorcast, "fetch", fetch)
    assert tcgdex.subgroups(1728) == [1729]
    rows = {r["number"]: r for r in tcgdex.fetch_set_cards("g1", langs=(), group=1728)}
    assert (rows["RC6"]["usd"], rows["RC6"]["tcgplayer_url"]) == (85.0, "https://www.tcgplayer.com/product/3")
    assert rows["3"]["usd"] == 90.0  # a Unlimited, não a 1ª edição
    assert rows["4"]["usd"] == 0.15
    assert rows["RC7"]["usd"] is None  # só nos grupos que não são parte do set


def test_the_basic_energy_of_special_art_has_the_name_of_the_common_one(monkeypatch):
    """A "Basic Psychic Energy" dourada do 151 é a Psychic Energy, nos dois idiomas: o nome junta as impressões da mesma carta.
    O preço é procurado antes, pelo nome que o TCGdex dá. Energia especial ("Telepathic Psychic Energy") fica como está."""
    names = {"207": "Basic Psychic Energy", "208": "Telepathic Psychic Energy", "209": "Basic Fire Energy"}
    pt = {"cards": [{"id": "xyz-207", "name": "Energia Psychic Básica"}, {"id": "xyz-209", "name": "Energia Fire Básica"}]}

    def maybe(path):
        if path.startswith("/pt/"):
            return pt
        local = path.rsplit("-", 1)[-1]
        return {"id": f"xyz-{local}", "localId": local, "name": names[local], "set": {"id": "xyz"}, "image": "https://assets.tcgdex.net/x"}

    monkeypatch.setattr(tcgdex, "_api", lambda path: {"cards": [{"id": f"xyz-{n}"} for n in names]})
    monkeypatch.setattr(tcgdex, "_maybe", maybe)
    monkeypatch.setattr(tcgdex, "backup_names", lambda abbr: {})
    rows = tcgdex.fetch_set_cards("xyz")
    assert [(r["name"], r["name_pt"]) for r in rows] == [
        ("Psychic Energy", "Energia Psíquica"), ("Telepathic Psychic Energy", None), ("Fire Energy", "Energia de Fogo")]


def test_the_image_from_the_backup_source_is_saved_in_the_format_of_the_cache(tmp_path, monkeypatch):
    png = io.BytesIO()
    Image.new("RGBA", (40, 56), (200, 30, 30, 255)).save(png, "PNG")
    monkeypatch.setattr(lorcast, "_fetch", lambda url, timeout=30: png.getvalue())
    dest = tmp_path / "pkm-xyz" / "pkm-xyz-007.webp"
    catalog.download_converted(f"{tcgdex.BACKUP}/XYZ/XYZ_007_R_EN_LG.png", dest)
    with Image.open(dest) as im:
        assert im.format == "WEBP" and im.size == (40, 56)


def test_an_image_the_backup_source_does_not_have_leaves_the_catalog(settings, monkeypatch):
    """O endereço da fonte reserva que não existe (403) sai do catálogo: a página mostraria a imagem quebrada. A imagem que
    veio fica, e o set é indexado com ela."""
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    con = db.connect(settings.db_path)
    good, bad = tcgdex.backup_image("XYZ", "1"), tcgdex.backup_image("XYZ", "2")
    db.upsert_card_rows(con, [{"id": f"pkm-xyz-{n}", "game": "pokemon", "set_code": "pkm-xyz", "number": n, "name": f"Card {n}",
                               "rarity": "Rare", "image_normal": url, "image_large": url, "image_small": url} for n, url in (("1", good), ("2", bad))],
                        "2026-10-23T00:00:00")
    con.commit()

    def download(url, dest):
        if url == bad:
            raise OSError("HTTP Error 403: Forbidden")
        dest.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (40, 56), (90, 140, 200)).save(dest, "WEBP")

    built = []
    monkeypatch.setattr(catalog, "download_converted", download)
    monkeypatch.setattr(catalog, "build_set_index", lambda settings, code, pairs: built.append(pairs))
    catalog.prepare_set(settings, con, "pkm-xyz")
    rows = {r["id"]: r for r in con.execute("SELECT id, image_normal, image_small FROM cards WHERE set_code = 'pkm-xyz'")}
    assert rows["pkm-xyz-1"]["image_normal"] == good and rows["pkm-xyz-2"]["image_normal"] is None and rows["pkm-xyz-2"]["image_small"] is None
    assert built == [[("pkm-xyz-1", "en")]]


def test_two_tcgplayer_groups_with_the_same_abbreviation_go_to_the_set_with_the_closest_name():
    """A 30th Celebration e a Classic Collection dela são "30C" no TCGplayer: cada set fica com o grupo do nome dele."""
    groups = [{"groupId": 24722, "name": "ME: 30th Celebration", "abbreviation": "30C"},
              {"groupId": 24837, "name": "ME: 30th Celebration Classic Collection", "abbreviation": "30C"},
              {"groupId": 1, "name": "Destined Rivals", "abbreviation": "DRI"}]
    by_abbr: dict = {}
    for g in groups:
        by_abbr.setdefault(g["abbreviation"].lower(), []).append(g)
    row = lambda code, name, abbr: {"code": code, "name": name, "abbr": abbr}  # noqa: E731
    assert catalog.group_for(row("pkm-30th", "30th Celebration", "30C"), by_abbr)["groupId"] == 24722
    assert catalog.group_for(row("pkm-30th-c", "30th Classic Collection", "30C"), by_abbr)["groupId"] == 24837
    assert catalog.group_for(row("pkm-sv10", "Destined Rivals", "DRI"), by_abbr)["groupId"] == 1
    assert catalog.group_for(row("pkm-x", "Nada", "ZZZ"), by_abbr) is None


def test_a_set_whose_abbreviation_differs_on_tcgplayer_finds_the_group_by_name():
    """A sigla do TCGdex nem sempre é a do TCGplayer: a Celebrations: Classic Collection é "CEL:CC" aqui e "CCC" lá, os promos
    do XY são "XY Black Star Promos" aqui e "XY Promos" lá, e o Cosmic Eclipse vem com a série na frente ("SM - Cosmic
    Eclipse"). A Team Rocket Returns é "TR" aqui, que lá é a Team Rocket: o grupo com o mesmo nome vale mais."""
    groups = [{"groupId": 2931, "name": "Celebrations: Classic Collection", "abbreviation": "CCC"},
              {"groupId": 1451, "name": "XY Promos", "abbreviation": "PR"},
              {"groupId": 1407, "name": "Black and White Promos", "abbreviation": "PR"},
              {"groupId": 2534, "name": "SM - Cosmic Eclipse", "abbreviation": "SM12"},
              {"groupId": 1373, "name": "Team Rocket", "abbreviation": "TR"},
              {"groupId": 1428, "name": "EX Team Rocket Returns", "abbreviation": "RR"},
              {"groupId": 1, "name": "Dupla", "abbreviation": "D1"}, {"groupId": 2, "name": "Dupla", "abbreviation": "D2"}]
    by_abbr: dict = {}
    for g in groups:
        by_abbr.setdefault(g["abbreviation"].lower(), []).append(g)
    by_name = catalog.groups_by_name(groups)
    group = lambda code, name, abbr: (catalog.group_for({"code": code, "name": name, "abbr": abbr}, by_abbr, by_name)  # noqa: E731
                                      or {}).get("groupId")
    assert group("pkm-cel25cc", "Celebrations Classic Collection", "CEL:CC") == 2931
    assert group("pkm-xyp", "XY Black Star Promos", "XYP") == 1451
    assert group("pkm-bwp", "BW Black Star Promos", "BWP") == 1407
    assert group("pkm-sm12", "Cosmic Eclipse", "CEC") == 2534
    assert group("pkm-base5", "Team Rocket", "RO") == 1373
    assert group("pkm-ex7", "Team Rocket Returns", "TR") == 1428
    assert group("pkm-dupla", "Dupla", "ZZ") is None  # dois grupos com o mesmo nome: nenhum dos dois


def test_a_card_with_another_number_on_tcgplayer_takes_the_price_by_its_unique_name(monkeypatch):
    """Na Classic Collection, a carta tem lá o número da original ("Charizard 4/102") e aqui o da coleção (CC002): o preço vem
    pelo nome, se só uma carta do set e um produto do grupo têm esse nome. A "Umbreon ☆" é "Umbreon Star" lá. Nome repetido no
    set fica sem preço (não dá para saber qual é). Na promo de pré-lançamento, a cópia "[Staff]" é outra carta."""
    names = {"CC002": "Charizard", "CC015": "Umbreon ☆", "CC030": "Pikachu", "CC031": "Pikachu", "019": "Baxcalibur"}
    monkeypatch.setattr(tcgdex, "_api", lambda path: {"cards": [{"id": f"cc-{n}"} for n in names]})
    monkeypatch.setattr(tcgdex, "_maybe", lambda path: {"id": path.rsplit("/", 1)[-1], "localId": path.rsplit("-", 1)[-1],
                                                        "name": names[path.rsplit("-", 1)[-1]], "set": {"id": "cc"}, "image": "https://x"})
    monkeypatch.setattr(tcgdex, "backup_names", lambda abbr: {})
    monkeypatch.setattr(tcgdex, "subgroups", lambda group: [])
    number = lambda n: [{"name": "Number", "value": n}]  # noqa: E731
    products = [{"productId": 1, "name": "Charizard", "extendedData": number("4/102")},
                {"productId": 2, "name": "Umbreon Star", "extendedData": number("17/17")},
                {"productId": 3, "name": "Pikachu", "extendedData": number("58/102")},
                {"productId": 4, "name": "Baxcalibur - 019 (Prerelease)", "extendedData": number("019")},
                {"productId": 5, "name": "Baxcalibur - 019 (Prerelease) [Staff]", "extendedData": number("019")}]
    prices = [{"productId": i, "subTypeName": "Holofoil", "marketPrice": float(i * 10)} for i in range(1, 6)]
    monkeypatch.setattr(tcgdex.lorcast, "fetch", lambda url, timeout=60: json.dumps(
        {"results": products if url.endswith("/products") else prices}).encode())
    rows = {r["number"]: r for r in tcgdex.fetch_set_cards("cc", langs=(), group=2931)}
    assert (rows["CC002"]["usd"], rows["CC002"]["tcgplayer_url"]) == (10.0, "https://www.tcgplayer.com/product/1")
    assert rows["CC015"]["usd"] == 20.0
    assert rows["CC030"]["usd"] is None and rows["CC031"]["usd"] is None
    assert rows["019"]["usd"] == 40.0


def test_codes_and_images_by_game(settings):
    assert games.of_code("mtg-fra") is games.MAGIC and games.of_code("pkm-sv01-001") is games.POKEMON
    assert games.of_code("P1") is games.LORCANA and games.short_code("mtg-fra") == "FRA"
    assert catalog.full_code("FRA", "magic") == "mtg-fra" and catalog.full_code("sv01", "pokemon") == "pkm-sv01"
    assert catalog.full_code("1") == "1" and catalog.full_code("mtg-fra", "magic") == "mtg-fra"
    assert image_path(settings, "1", "crd_x").name == "crd_x.avif"
    assert image_path(settings, "pkm-sv01", "pkm-sv01-001", "pt").name == "pkm-sv01-001@pt.webp"
    assert games.pack_size(settings, None) == 12 and games.pack_size(settings, "magic") == 14


def test_boosters_on_tcgplayer():
    mtg = [{"name": "Reality Fracture - Collector Booster"}, {"name": "Reality Fracture - Sleeved Play Booster"},
           {"name": "Reality Fracture - Play Booster"}, {"name": "Reality Fracture - Play Booster Display"}]
    assert catalog.booster_pack(mtg)["name"] == "Reality Fracture - Play Booster"
    pkm = [{"name": "Code Card - Shrouded Fable Booster Pack"}, {"name": "Shrouded Fable Booster Pack"}]
    assert catalog.booster_pack(pkm)["name"] == "Shrouded Fable Booster Pack"
    assert sealed.short_name("Reality Fracture - Play Booster", "Reality Fracture", "magic") == "Play Booster"
    assert catalog.is_booster_name("Play Booster") and not catalog.is_booster_name("Collector Booster")


def test_the_same_card_in_two_languages_is_one_reveal():
    rec = lambda i, card: {"i": i, "matches": [{"card": card, "inliers": 40}]}  # noqa: E731
    records = [rec(i, ["en", "pt"][i % 2]) for i in range(8)] + [rec(i, "outra") for i in range(8, 14)]
    events = _segment(records, 10, key=lambda c: "carta" if c in ("en", "pt") else c)
    assert [e["card"] for e in events] == ["carta", "outra"] and len(events[0]["frames"]) == 8


def test_old_database_gets_games_and_value_per_game(tmp_path):
    path = tmp_path / "data" / "cardline.db"
    path.parent.mkdir()
    con = sqlite3.connect(path)
    con.executescript("""
        CREATE TABLE sets (code TEXT PRIMARY KEY, id TEXT NOT NULL, name TEXT NOT NULL, released_at TEXT, icon TEXT,
                           icon_source TEXT, tcg_group_id INTEGER);
        CREATE TABLE user_values (user_id INTEGER NOT NULL, day TEXT NOT NULL, cards_usd REAL NOT NULL, sealed_usd REAL,
                                  cards INTEGER NOT NULL, recorded_at TEXT NOT NULL, PRIMARY KEY (user_id, day));
        INSERT INTO sets VALUES ('1', 'set_1', 'The First Chapter', '2023-08-18', NULL, NULL, NULL);
        INSERT INTO sets VALUES ('P1', 'set_p1', 'Promo', '2023-08-18', NULL, NULL, NULL);
        INSERT INTO user_values VALUES (1, '2026-10-01', 10.0, NULL, 3, '2026-10-01T12:00:00');
    """)
    con.execute("PRAGMA user_version = 11")
    con.commit()
    con.close()
    con = db.connect(path)
    assert [tuple(r) for r in con.execute("SELECT game, day, cards_usd FROM user_values")] == [("lorcana", "2026-10-01", 10.0)]
    assert {r["code"]: (r["game"], r["booster"]) for r in con.execute("SELECT * FROM sets")} == \
        {"1": ("lorcana", 1), "P1": ("lorcana", 0)}


def test_value_is_recorded_per_game(settings):
    from cardline import auth

    con = db.connect(settings.db_path)
    user = auth.upsert_user(con, "dono@teste.dev")
    db.upsert_set(con, {"code": "mtg-m21", "id": "x", "name": "Core Set 2021", "game": "magic", "booster": True})
    db.upsert_card_rows(con, [{"id": "mtg-a", "game": "magic", "set_code": "mtg-m21", "number": "1", "name": "A",
                               "usd": 2.0, "usd_foil": 5.0}], "2026-10-08T12:00:00-03:00")
    with con:
        con.execute("INSERT INTO collection(card_id, foil, added_at, user_id, lang) VALUES ('mtg-a', 1, 'x', ?, 'pt')", (user.id,))
    db.record_value(con, user.id)
    rows = [tuple(r) for r in con.execute("SELECT game, cards_usd, cards FROM user_values WHERE user_id = ?", (user.id,))]
    assert rows == [("magic", 5.0, 1)]  # Lorcana e Pokémon, sem nada, não ganham pontos zerados


def test_api_speaks_games(settings):
    con = db.connect(settings.db_path)
    db.upsert_set(con, {"code": "pkm-sv01", "id": "sv01", "name": "Scarlet & Violet", "game": "pokemon", "booster": True,
                        "name_pt": "Escarlate e Violeta", "released_at": "2023-03-31"})
    db.upsert_set(con, {"code": "pkm-svp", "id": "svp", "name": "Promos", "game": "pokemon", "booster": False})
    db.upsert_card_rows(con, [{"id": "pkm-sv01-001", "game": "pokemon", "set_code": "pkm-sv01", "number": "001",
                               "name": "Pineco", "name_pt": "Pineco", "rarity": "Common", "usd": 0.1}], db.now())
    con.commit()
    with TestClient(create_app(settings)) as client:
        meta = client.get("/api/meta").json()
        assert [g["key"] for g in meta["games"]] == ["lorcana", "magic", "pokemon"]
        pokemon = next(g for g in meta["games"] if g["key"] == "pokemon")
        assert pokemon["foil_label"] == "Reverse holo" and pokemon["pack_size"] == 10
        examples = {g["key"]: g["list_examples"] for g in meta["games"]}  # os exemplos da aba Listas, de cada jogo
        assert all(len(x) == 2 for x in examples.values()) and len({tuple(x) for x in examples.values()}) == 3
        assert "Épicas" in examples["lorcana"][0] and "Míticas" in examples["magic"][0] and "Ultra" in examples["pokemon"][0]
        assert [s["code"] for s in meta["sets"]] == ["pkm-sv01"]  # só os sets já baixados de Pokémon
        assert meta["sets"][0]["released_at"] == "2023-03-31"  # a página mostra o ano da carta por ele
        assert next(g for g in meta["games"] if g["key"] == "pokemon")["langs"] == ["en", "pt"]  # e só filtra idioma onde há português
        sets = client.get("/api/sets?game=pokemon").json()
        assert [(s["short"], s["name_pt"], s["cards"]) for s in sets] == [("sv01", "Escarlate e Violeta", 1)]
        assert client.get("/api/sets?game=lorcana").json() == []
        card = client.get("/api/collection").json()
        assert card == {"cards": {}, "owned": []}
        assert client.get("/api/history?game=pokemon").json() == {"value": [], "views": []}
