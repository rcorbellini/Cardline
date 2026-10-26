"""O rodapé da carta de Magic lido por OCR: a impressão exata (set e número) e a foil (a estrela)."""
import dataclasses

import cv2
import numpy as np
import pytest
from PIL import Image

from cardline import db, footer, scan, scryfall
from cardline.config import Settings
from cardline.index import build_set_index, image_path

progress = lambda frac, msg: None  # noqa: E731


@pytest.fixture(autouse=True)
def _no_shape(monkeypatch, request):
    """O `apply` também olha a forma da estrela (`star`, com o OCR de verdade): nos testes do texto, ela não vê nada."""
    if "star_shape" not in request.keywords:
        monkeypatch.setattr(footer, "star", lambda crop, set_code, number: None)

# leituras de verdade do OCR na #88, como o RapidOCR devolve o rodapé
GLOIN = "3/3 | R0360 | OMEE | LTR·EN TOMASDUCHEK | &02023Wizards ofhe Coast"
SWORDS = "099 | &02021 Wardofthe Coast | 099 | 099 | VOCENIESERDIG"
PATH = "208 | u&c | 2022WizandoftheCoast | 208 | 5 | 2CC·ENTODDLoCKWOOD"
BANNER = "&2017 WardoftheCst | 251/279R | XLN·EN MILIVOI CERAN"
GLOIN_PRINTINGS = [("ltr-132", "mtg-ltr", "132"), ("ltr-360", "mtg-ltr", "360"), ("ltr-583", "mtg-ltr", "583")]


def test_the_collector_numbers_leave_out_power_toughness_set_size_and_year():
    assert footer.numbers(GLOIN) == {360}  # sem o 3/3 e sem o 2023 do copyright
    assert footer.numbers(BANNER) == {251}  # sem o 279, o tamanho do set
    assert footer.numbers("025/361 U | CLB·EN") == {25}
    assert footer.numbers("RO115 | LTC·EN") == {115}  # o O lido no lugar do 0


def test_the_pokemon_copyright_year_read_badly_is_not_a_collector_number():
    """O "©2023 Pokémon" da linha de baixo lido torto ("O2oZJPekeoe", "C202J Pekemoo") dava o 020 e o 202: a Energia de Raios
    da #125 virava a SVE 020, e com duas impressões confirmadas as cópias de rodapé ilegível não seguiam nenhuma."""
    read = "C2o23PokemoniNlntendo/CreaturesGAME FREAK | O2oZJPekeoe/NinerdoKreatures/UAMEFRLAK | C202J Pekemoo/Ninlenco"
    assert footer.numbers(read) == set()
    assert footer.numbers("SVEPT 004 | ©2023 Pokémon/Nintendo") == {4}


def test_the_footer_points_to_another_printing_of_the_same_card_by_set_and_number():
    assert footer.pick(GLOIN, GLOIN_PRINTINGS, "ltr-132") == "ltr-360"
    assert footer.pick(GLOIN, GLOIN_PRINTINGS, "ltr-360") is None  # já é a do rodapé
    banner = [("tsr-402", "mtg-tsr", "402"), ("plst", "mtg-plst", "XLN-251"), ("xln-251", "mtg-xln", "251")]
    assert footer.pick(BANNER, banner, "tsr-402") == "xln-251"  # a original, não a reimpressão da The List


def test_the_list_reprint_gives_way_to_the_original_with_the_same_footer():
    swords = [("plst", "mtg-plst", "VOC-99"), ("voc-99", "mtg-voc", "99"), ("2x2", "mtg-2x2", "12")]
    assert footer.pick(SWORDS, swords, "plst") == "voc-99"


def test_the_number_alone_decides_only_when_it_belongs_to_a_single_printing():
    path = [("mma-25", "mtg-mma", "25"), ("ncc-208", "mtg-ncc", "208"), ("con-15", "mtg-con", "15")]
    assert footer.pick(PATH, path, "mma-25") == "ncc-208"  # o NCC saiu "2CC", mas o 208 é só dela
    assert footer.pick(PATH, path + [("xxx-208", "mtg-xxx", "208")], "mma-25") is None  # o 208 é de duas


def test_nothing_changes_without_a_clear_reading():
    assert footer.pick("", GLOIN_PRINTINGS, "ltr-132") is None
    assert footer.pick("LTR·EN | R0999", GLOIN_PRINTINGS, "ltr-132") is None  # o número lido não é de nenhuma
    two = [("msc-166", "mtg-msc", "166"), ("msc-371", "mtg-msc", "371")]
    assert footer.pick("MSC·EN MICHAEL MACRAE", two, "msc-371") is None  # o set sozinho não escolhe entre duas dele
    assert footer.pick("R0166 | MSC·EN", two, "msc-371") == "msc-166"  # com o número, escolhe


def test_the_star_between_the_set_and_the_language_is_a_foil():
    assert footer.foil("U0202 | HOB★EN TED NASMITH", "mtg-hob", "202") is True
    assert footer.foil("HOB*EN | ERIC DESCHAMPS", "mtg-hob", "88") is True  # o OCR lê a estrela como * ou +
    assert footer.foil("HOB+EN", "mtg-hob", "88") is True
    assert footer.foil("R0212 | HOB·EN DENMAN ROOKE", "mtg-hob", "212") is False
    assert footer.foil("HOBEN", "mtg-hob", "212") is None  # sem ler o que há entre o set e o idioma
    assert footer.foil("287★ | 40K·EN", "mtg-40k", "287★") is False  # a estrela no número de uma promo não é a da foil
    assert footer.foil("099 | VOC★EN", "mtg-plst", "VOC-99") is True  # na The List, o set do rodapé é o original


def test_the_number_with_the_printed_set_size_points_to_the_printing():
    """O "235/261" das cartas de 2015 a 2022: o 235 é de duas impressões, mas 261 é o tamanho impresso só de uma delas."""
    crypt = [("m15-237", "mtg-m15", "237"), ("dmr-235", "mtg-dmr", "235"), ("mb2-235", "mtg-mb2", "235")]
    sizes = {"M15": 269, "DMR": 261}
    assert footer.pick("235/261U | 235261 | REG", crypt, "m15-237", sizes=sizes) == "dmr-235"
    assert footer.pick("235/261U | 235261 | REG", crypt, "m15-237") is None  # sem os tamanhos, o 235 é de duas
    assert footer.pick("235/269U", crypt, "m15-237", sizes=sizes) is None  # o par de nenhuma: só o número, de duas
    scour = [("dka-52", "mtg-dka", "52"), ("plst-ima", "mtg-plst", "IMA-76"), ("ima-76", "mtg-ima", "76")]
    assert footer.pick("076/249 C", scour, "dka-52", sizes={"IMA": 249, "DKA": 158}) == "ima-76"  # na The List, o do original


def test_the_printed_set_size_goes_from_scryfall_to_the_footer(tmp_path, monkeypatch):
    """A ligação: o tamanho impresso que o Scryfall informa chega ao banco (num banco de antes também) e à escolha do rodapé."""
    path = tmp_path / "old.db"
    con = db.connect(path)
    con.execute("ALTER TABLE sets DROP COLUMN printed_size")
    con.execute("PRAGMA user_version = 38")
    con.commit()
    con.close()
    con = db.connect(path)
    monkeypatch.setattr(scryfall, "_all_sets", lambda: [
        {"code": "dmr", "id": "1", "name": "Dominaria Remastered", "set_type": "masters", "card_count": 457, "printed_size": 261},
        {"code": "mb2", "id": "2", "name": "Mystery Booster 2", "set_type": "masters", "card_count": 385},
        {"code": "m15", "id": "3", "name": "Magic 2015", "set_type": "core", "card_count": 284, "printed_size": 269}])
    for s in scryfall.fetch_sets():
        db.upsert_set(con, s)
    db.upsert_card_rows(con, [{"id": cid, "game": "magic", "set_code": code, "number": n, "name": "Tormod's Crypt", "rarity": "uncommon"}
                              for cid, code, n in (("m15-237", "mtg-m15", "237"), ("dmr-235", "mtg-dmr", "235"),
                                                   ("mb2-235", "mtg-mb2", "235"))], "2026-10-21T00:00:00")
    assert footer._printed_sizes(con) == {"DMR": 261, "M15": 269}
    (tmp_path / "crops").mkdir()
    cv2.imwrite(str(tmp_path / "crops/01.jpg"), np.zeros((68, 49, 3), np.uint8))
    monkeypatch.setattr(footer, "_ocr", lambda: None)
    monkeypatch.setattr(footer, "read", lambda crop: "235/261U | 235261 | REG")
    cards = [{"uid": "01", "crop": "crops/01.jpg", "name": "Tormod's Crypt", "card_id": "m15-237", "set": "mtg-m15",
              "number": "237", "inliers": 30, "alternatives": [], "foil": False, "foil_reason": None}]
    assert footer.apply(con, cards, tmp_path, progress) == (1, 0) and cards[0]["card_id"] == "dmr-235"


@pytest.fixture
def twin(tmp_path):
    """A mesma carta, com a mesma arte, em dois sets de Magic, e uma foto dela: o reconhecimento não tem como escolher."""
    settings = Settings(root=tmp_path, footer_ocr=True)
    art = cv2.GaussianBlur(np.random.default_rng(5).integers(0, 256, (700, 500, 3), dtype=np.uint8), (0, 0), 2)
    for code, cid in (("mtg-aaa", "mtg-aaa-1"), ("mtg-bbb", "mtg-bbb-7")):
        path = image_path(settings, code, cid)
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(art).save(path, "JPEG", quality=95)
        build_set_index(settings, code, [cid])
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    con = db.connect(settings.db_path)
    db.upsert_card_rows(con, [{"id": "mtg-aaa-1", "game": "magic", "set_code": "mtg-aaa", "number": "1", "name": "Twin", "rarity": "rare"},
                              {"id": "mtg-bbb-7", "game": "magic", "set_code": "mtg-bbb", "number": "7", "name": "Twin", "rarity": "rare"}],
                        "2026-10-21T00:00:00")
    con.commit()
    photo = np.full((800, 700, 3), 90, np.uint8)
    photo[50:750, 100:600] = art
    path = tmp_path / "foto.jpg"
    Image.fromarray(photo).save(path, "JPEG", quality=95)
    return settings, path


def test_the_scan_takes_the_printing_and_the_foil_from_the_footer(twin, monkeypatch):
    """A ligação: o que o rodapé diz chega à carta gravada no scan.json (com a chave desligada, ou sem o OCR, não)."""
    settings, photo = twin
    sets = ["mtg-aaa", "mtg-bbb"]
    off = scan.scan_video(dataclasses.replace(settings, footer_ocr=False), photo, settings.root / "r0", sets, progress, "cadastro", "magic")
    chosen = off["cards"][0]["card_id"]
    other, read = ("mtg-bbb-7", "R 0007 | BBB★EN ARTISTA") if chosen == "mtg-aaa-1" else ("mtg-aaa-1", "R 0001 | AAA★EN ARTISTA")
    monkeypatch.setattr(footer, "_ocr", lambda: None)
    monkeypatch.setattr(footer, "read", lambda crop: read)
    card = scan.scan_video(settings, photo, settings.root / "r1", sets, progress, "cadastro", "magic")["cards"][0]
    assert (card["card_id"], card["foil"], card["foil_reason"]) == (other, True, "rodapé")
    assert card["footer"]["from"] == chosen and card["alternatives"][0]["card_id"] == chosen
    assert scan.scan_video(dataclasses.replace(settings, footer_ocr=False), photo, settings.root / "r2", sets, progress,
                           "cadastro", "magic")["cards"][0]["card_id"] == chosen

    def missing():
        raise footer.Unavailable("sem o extra")

    monkeypatch.setattr(footer, "_ocr", missing)
    assert scan.scan_video(settings, photo, settings.root / "r3", sets, progress, "cadastro", "magic")["cards"][0]["card_id"] == chosen


def test_the_title_read_by_the_ocr_sets_the_language_of_the_scanned_card(twin, monkeypatch):
    """A ligação: o título lido no recorte inteiro da carta chega ao idioma gravado no scan.json (o nome em português vem
    das impressões da carta no catálogo)."""
    from cardline import ocr

    settings, photo = twin
    con = db.connect(settings.db_path)
    con.execute("UPDATE cards SET name_pt = 'Gêmea' WHERE name = 'Twin'")
    con.commit()
    sets = ["mtg-aaa", "mtg-bbb"]
    off = dataclasses.replace(settings, footer_ocr=False)
    monkeypatch.setattr(ocr, "read_band", lambda crop, band: "Gemea" if crop.shape[0] > 600 else "")
    assert scan.scan_video(off, photo, settings.root / "r1", sets, progress, "cadastro", "magic")["cards"][0]["lang"] == "pt"
    monkeypatch.setattr(ocr, "read_band", lambda crop, band: "Twin")
    assert scan.scan_video(off, photo, settings.root / "r2", sets, progress, "cadastro", "magic")["cards"][0]["lang"] is None


def test_the_list_reprint_with_the_same_footer_does_not_block_the_only_printing_of_a_set():
    # o set lido sem o número certo ("IMA·EN" e "72"): a IMA só tem uma impressão (a da The List tem o mesmo rodapé)
    scour = [("dka-52", "mtg-dka", "52"), ("ima-76", "mtg-ima", "76"), ("plst-ima", "mtg-plst", "IMA-76"), ("2x2-65", "mtg-2x2", "65")]
    assert footer.pick("72 | IMA·END KAG", scour, "dka-52") == "ima-76"


def test_a_footer_that_points_to_several_printings_is_settled_by_the_picture_against_the_current_one():
    crypt = [("m15-237", "mtg-m15", "237"), ("dmr-235", "mtg-dmr", "235"), ("mb2-235", "mtg-mb2", "235")]
    asked = []

    def tie(winner):
        return lambda ids: asked.append(sorted(ids)) or winner

    # o número de duas impressões: a imagem decide entre elas e a atual (o número lido pode estar errado)
    assert footer.pick("235/261U | 235261", crypt, "m15-237", tie("dmr-235")) == "dmr-235"
    assert asked[-1] == ["dmr-235", "m15-237", "mb2-235"]
    assert footer.pick("235/261U", crypt, "m15-237", tie("m15-237")) is None  # a atual ganhou: fica
    assert footer.pick("235/261U", crypt, "m15-237", tie(None)) is None  # sem folga: fica
    assert footer.pick("235/261U", crypt, "m15-237") is None  # sem quem desempate: fica
    # o set sem o número, com duas versões nele: a imagem decide entre as dele
    seize = [("msc-166", "mtg-msc", "166"), ("msc-371", "mtg-msc", "371"), ("uma-147", "mtg-uma", "147")]
    assert footer.pick("MSC·EN MICHAEL", seize, "msc-371", tie("msc-166")) == "msc-166"
    assert asked[-1] == ["msc-166", "msc-371"]


def test_the_picture_tiebreak_compares_with_the_official_image_in_the_language_of_the_card(tmp_path):
    """A imagem em português do catálogo é mais borrada e parece mais com o vídeo de qualquer impressão: a carta em inglês é
    comparada com as imagens em inglês (e a em português com as em português, ou a em inglês quando falta a dela)."""
    settings = Settings(root=tmp_path)
    rng = np.random.default_rng(9)
    base = rng.integers(0, 256, (680, 488), dtype=np.uint8)
    mine, other = (cv2.GaussianBlur(rng.integers(0, 256, (680, 488), dtype=np.uint8), (0, 0), 1.5) for _ in range(2))

    def card(line, blur=0.0):
        img = base.copy()
        img[600:680] = line[600:680]  # a linha de coleção (e o resto do pé da carta)
        return cv2.GaussianBlur(img, (0, 0), blur) if blur else img

    photo = card(mine)
    for code, cid, lang, img in (("mtg-aaa", "aaa-1", "en", card(mine, 1.2)), ("mtg-bbb", "bbb-7", "en", card(other)),
                                 ("mtg-bbb", "bbb-7", "pt", photo)):
        path = image_path(settings, code, cid, lang)
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(img).save(path, "PNG")
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    con = db.connect(settings.db_path)
    db.upsert_card_rows(con, [{"id": "aaa-1", "game": "magic", "set_code": "mtg-aaa", "number": "1", "name": "Twin", "rarity": "rare"},
                              {"id": "bbb-7", "game": "magic", "set_code": "mtg-bbb", "number": "7", "name": "Twin", "rarity": "rare"}],
                        "2026-10-21T00:00:00")
    crop = cv2.cvtColor(photo, cv2.COLOR_GRAY2BGR)
    assert footer.tiebreak_by_image(settings, con, crop, ["aaa-1", "bbb-7"]) == "aaa-1"  # inglês: a bbb-7 em inglês não é
    assert footer.tiebreak_by_image(settings, con, crop, ["aaa-1", "bbb-7"], "pt") == "bbb-7"  # a aaa-1 sem a portuguesa: a inglesa


@pytest.fixture
def copies(tmp_path, monkeypatch):
    """A mesma carta em três sets: dois com a mesma arte (aaa e bbb) e um com outra (ccc). O OCR lê no rodapé dos recortes
    claros a impressão bbb-7, nos cinza a aaa-1, e nada nos escuros."""
    settings = Settings(root=tmp_path, footer_ocr=True)
    rng = np.random.default_rng(5)
    art, other = (cv2.GaussianBlur(rng.integers(0, 256, (700, 500, 3), dtype=np.uint8), (0, 0), 2) for _ in range(2))
    for code, cid, image in (("mtg-aaa", "aaa-1", art), ("mtg-bbb", "bbb-7", art), ("mtg-ccc", "ccc-3", other)):
        path = image_path(settings, code, cid)
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(image).save(path, "JPEG", quality=95)
        build_set_index(settings, code, [cid])
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    con = db.connect(settings.db_path)
    db.upsert_card_rows(con, [{"id": cid, "game": "magic", "set_code": code, "number": n, "name": "Twin", "rarity": "rare"}
                              for cid, code, n in (("aaa-1", "mtg-aaa", "1"), ("bbb-7", "mtg-bbb", "7"), ("ccc-3", "mtg-ccc", "3"))],
                        "2026-10-21T00:00:00")
    (tmp_path / "crops").mkdir()
    for name, value in (("clear", 200), ("gray", 120), ("dark", 0)):
        cv2.imwrite(str(tmp_path / f"crops/{name}.jpg"), np.full((68, 49, 3), value, np.uint8))
    monkeypatch.setattr(footer, "_ocr", lambda: None)
    monkeypatch.setattr(footer, "read", lambda crop: "R 0007 | BBB·EN" if crop.mean() > 150 else "R 0001 | AAA·EN" if crop.mean() > 60 else "")

    def card(uid, crop, cid, lang=None):
        return {"uid": uid, "crop": f"crops/{crop}.jpg", "name": "Twin", "card_id": cid, "set": "mtg-" + cid[:3],
                "number": cid.split("-")[1], "lang": lang, "inliers": 30, "alternatives": [], "foil": False, "foil_reason": None}

    return settings, con, card


def test_a_copy_with_an_unreadable_footer_follows_the_printing_the_other_copies_confirmed(copies, tmp_path):
    settings, con, card = copies
    cards = [card("01", "clear", "aaa-1"), card("02", "dark", "aaa-1")]
    assert footer.apply(con, cards, tmp_path, progress, settings=settings) == (2, 0)
    assert [c["card_id"] for c in cards] == ["bbb-7", "bbb-7"]
    assert cards[1]["footer"] == {"from": "aaa-1", "copies": ["01"]} and cards[1]["alternatives"][0]["card_id"] == "aaa-1"
    # sem as configurações (sem os índices), a cópia fica como o reconhecimento escolheu
    cards = [card("01", "clear", "aaa-1"), card("02", "dark", "aaa-1")]
    assert footer.apply(con, cards, tmp_path, progress) == (1, 0) and cards[1]["card_id"] == "aaa-1"


def test_a_copy_does_not_follow_another_art_another_language_or_copies_that_disagree(copies, tmp_path):
    settings, con, card = copies
    other_art = [card("01", "clear", "aaa-1"), card("02", "dark", "ccc-3")]  # a outra arte foi reconhecida pela arte: fica
    other_lang = [card("01", "clear", "aaa-1"), card("02", "dark", "aaa-1", lang="pt")]
    disagree = [card("01", "clear", "aaa-1"), card("02", "gray", "bbb-7"), card("03", "dark", "aaa-1")]  # bbb-7 e aaa-1
    for cards in (other_art, other_lang, disagree):
        footer.apply(con, cards, tmp_path, progress, settings=settings)
        assert cards[0]["card_id"] == "bbb-7" and "footer" not in cards[-1]
    assert disagree[1]["card_id"] == "aaa-1"


def test_the_language_printed_next_to_the_set_corrects_the_language_of_the_card(copies, tmp_path, monkeypatch):
    """O idioma do título compara as imagens da impressão escolhida; com a impressão errada, a carta em inglês saía em
    português, e a cópia ilegível não seguia a confirmada (o idioma não batia)."""
    settings, con, card = copies
    monkeypatch.setattr(footer, "read", lambda crop: {200: "R 0007 | BBB·EN", 120: "R 0007 | BBB·PT"}.get(int(crop.mean()), ""))
    cards = [card("01", "clear", "aaa-1", lang="pt"), card("02", "gray", "aaa-1"), card("03", "dark", "aaa-1")]
    footer.apply(con, cards, tmp_path, progress, settings=settings)
    assert [c["lang"] for c in cards] == [None, "pt", None]
    assert cards[2]["footer"]["copies"] == ["01"]  # a confirmada em inglês, como a ilegível


def test_the_other_frames_of_a_card_are_read_when_the_best_one_says_nothing(tmp_path, monkeypatch):
    """O rodapé borrado ou fora do quadro no melhor recorte: os outros quadros da carta (os que o scan passa) são lidos."""
    con = db.connect(tmp_path / "c.db")
    db.upsert_card_rows(con, [{"id": "aaa-1", "game": "magic", "set_code": "mtg-aaa", "number": "1", "name": "Twin", "rarity": "rare"},
                              {"id": "bbb-7", "game": "magic", "set_code": "mtg-bbb", "number": "7", "name": "Twin", "rarity": "rare"}],
                        "2026-10-21T00:00:00")
    (tmp_path / "crops").mkdir()
    cv2.imwrite(str(tmp_path / "crops/01.jpg"), np.zeros((68, 49, 3), np.uint8))
    other = cv2.imencode(".jpg", np.full((68, 49, 3), 200, np.uint8))[1]
    monkeypatch.setattr(footer, "_ocr", lambda: None)
    monkeypatch.setattr(footer, "read", lambda crop: "R 0007 | BBB·EN" if crop.mean() > 100 else "")
    cards = [{"uid": "01", "crop": "crops/01.jpg", "name": "Twin", "card_id": "aaa-1", "set": "mtg-aaa", "number": "1",
              "inliers": 30, "alternatives": [], "foil": False, "foil_reason": None}]
    assert footer.apply(con, cards, tmp_path, lambda *a: None) == (0, 0)  # sem os outros quadros, nada
    assert footer.apply(con, cards, tmp_path, lambda *a: None, extra={"01": [other]}) == (1, 0)
    assert cards[0]["card_id"] == "bbb-7"


@pytest.fixture
def printings(tmp_path):
    """Três impressões da mesma carta: duas com a mesma arte e símbolos diferentes (aaa, bbb) e uma com outra arte (ccc)."""
    settings = Settings(root=tmp_path, footer_ocr=True)

    def picture(seed, symbol=None):
        rng = np.random.default_rng(seed)
        img = np.full((680, 488, 3), 128, np.uint8)
        for _ in range(140):
            x, y = int(rng.integers(0, 440)), int(rng.integers(0, 330))  # a arte: a metade de cima
            cv2.rectangle(img, (x, y), (x + int(rng.integers(8, 50)), y + int(rng.integers(8, 50))), [int(v) for v in rng.integers(0, 256, 3)], -1)
        cv2.rectangle(img, (20, 370), (468, 420), (235, 235, 235), -1)  # a linha de tipo
        if symbol == "circle":
            cv2.circle(img, (430, 395), 16, (20, 20, 20), -1)
        elif symbol == "triangle":
            cv2.fillPoly(img, [np.int32([[414, 410], [446, 410], [430, 380]])], (20, 20, 20))
        return img

    images = {"aaa-1": picture(1, "circle"), "bbb-7": picture(1, "triangle"), "ccc-3": picture(9, "circle")}
    for cid, img in images.items():
        code = "mtg-" + cid[:3]
        path = image_path(settings, code, cid)
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(img).save(path, "PNG")
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    con = db.connect(settings.db_path)
    db.upsert_card_rows(con, [{"id": cid, "game": "magic", "set_code": "mtg-" + cid[:3], "number": cid.split("-")[1], "name": "Twin", "rarity": "rare"}
                              for cid in images], "2026-10-21T00:00:00")
    noisy = lambda img: cv2.cvtColor(np.clip(img.astype(np.int16) + np.random.default_rng(4).integers(-10, 11, img.shape), 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR)  # noqa: E731
    return settings, con, images, noisy


def test_without_a_readable_footer_the_picture_and_then_the_set_symbol_pick_the_printing(printings):
    settings, con, images, noisy = printings
    rows = [("aaa-1", "mtg-aaa", "1"), ("bbb-7", "mtg-bbb", "7"), ("ccc-3", "mtg-ccc", "3")]
    # a outra arte: o recorte inteiro decide
    assert footer.by_picture(settings, con, noisy(images["ccc-3"]), rows, None) == ("ccc-3", "recorte")
    # a mesma arte em dois sets: o recorte empata, e o símbolo decide
    assert footer.by_picture(settings, con, noisy(images["bbb-7"]), rows[:2], None) == ("bbb-7", "símbolo")
    assert footer.by_picture(settings, con, noisy(images["aaa-1"]), rows[:2], None) == ("aaa-1", "símbolo")
    # nos sets antigos o símbolo não é impresso: sem ele, não decide (as mesmas imagens, nos sets de antes do símbolo)
    old = [("aaa-1", "mtg-4ed", "1"), ("bbb-7", "mtg-5ed", "7")]
    for cid, code, _ in old:
        path = image_path(settings, code, cid)
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(images[cid]).save(path, "PNG")
    assert footer.by_picture(settings, con, noisy(images["bbb-7"]), old, None) is None


def test_a_card_without_footer_or_copies_takes_the_printing_from_the_picture(printings, tmp_path, monkeypatch):
    """A ligação: a carta sem nada legível no rodapé e sem cópia confirmada passa pela imagem e guarda de onde veio."""
    settings, con, images, noisy = printings
    (tmp_path / "crops").mkdir()
    cv2.imwrite(str(tmp_path / "crops/01.jpg"), noisy(images["bbb-7"]))
    monkeypatch.setattr(footer, "_ocr", lambda: None)
    monkeypatch.setattr(footer, "read", lambda crop: "")
    cards = [{"uid": "01", "crop": "crops/01.jpg", "name": "Twin", "card_id": "aaa-1", "set": "mtg-aaa", "number": "1",
              "inliers": 30, "alternatives": [], "foil": False, "foil_reason": None}]
    assert footer.apply(con, cards, tmp_path, progress, settings=settings) == (1, 0)
    assert cards[0]["card_id"] == "bbb-7" and cards[0]["footer"] == {"from": "aaa-1", "picture": "símbolo"}
    cards[0].update(card_id="aaa-1", set="mtg-aaa", number="1")
    del cards[0]["footer"]
    assert footer.apply(con, cards, tmp_path, progress) == (0, 0)  # sem as configurações (sem as imagens), fica


def test_a_number_read_on_a_card_without_a_collector_number_does_not_move_it():
    """A 5ª edição não imprime o número de coleção (só a partir de Exodus, 1998): o "165" lido no rodapé dela era lixo do OCR e
    levava a Hydroblast para a da MB2, a única com esse número."""
    hydro = [("5ed-94", "mtg-5ed", "94"), ("ema-55", "mtg-ema", "55"), ("ice-72", "mtg-ice", "72"), ("mb2-165", "mtg-mb2", "165")]
    assert footer.pick("165", hydro, "5ed-94") == "mb2-165"  # antes
    assert footer.pick("165", hydro, "5ed-94", unnumbered={"5ED", "ICE"}) is None
    assert footer.pick("MB2·EN 165", hydro, "5ed-94", unnumbered={"5ED", "ICE"}) == "mb2-165"  # com o set lido, vale
    assert footer.numbers("Illus. Kaja Foglio © 1997 Wizards of the Coast") == set()  # o ano do copyright de antes de 2000


def test_the_sets_before_exodus_print_no_collector_number(tmp_path):
    con = db.connect(tmp_path / "c.db")
    for code, day in (("mtg-5ed", "1997-03-24"), ("mtg-exo", "1998-06-15"), ("mtg-ice", "1995-06-03"), ("1", "1990-01-01")):
        db.upsert_set(con, {"code": code, "id": code, "name": code, "released_at": day, "game": "magic" if code != "1" else "lorcana"})
    assert footer._unnumbered(con) == {"5ED", "ICE"}


def test_the_scan_keeps_a_card_without_a_collector_number_when_the_footer_reads_a_number(tmp_path, monkeypatch):
    """A ligação: o apply sabe pelo banco quais sets não imprimem o número, e o "165" lido não move a carta."""
    con = db.connect(tmp_path / "c.db")
    for code, day in (("mtg-5ed", "1997-03-24"), ("mtg-mb2", "2024-08-02")):
        db.upsert_set(con, {"code": code, "id": code, "name": code, "released_at": day, "game": "magic"})
    db.upsert_card_rows(con, [{"id": cid, "game": "magic", "set_code": code, "number": n, "name": "Hydroblast", "rarity": "common"}
                              for cid, code, n in (("5ed-94", "mtg-5ed", "94"), ("mb2-165", "mtg-mb2", "165"))], "2026-10-22T00:00:00")
    (tmp_path / "crops").mkdir()
    cv2.imwrite(str(tmp_path / "crops/01.jpg"), np.zeros((68, 49, 3), np.uint8))
    monkeypatch.setattr(footer, "_ocr", lambda: None)
    monkeypatch.setattr(footer, "read", lambda crop: "165")
    cards = [{"uid": "01", "crop": "crops/01.jpg", "name": "Hydroblast", "card_id": "5ed-94", "set": "mtg-5ed", "number": "94",
              "inliers": 30, "alternatives": [], "foil": False, "foil_reason": None}]
    assert footer.apply(con, cards, tmp_path, progress) == (0, 0) and cards[0]["card_id"] == "5ed-94"


# leituras de verdade do OCR na #16 (Pokémon em português)
RIBOMBEE = "Ribombeeconsegueperceberquando | llust.saino misaki | JTG PT | 164/159"
VAPOREON = "GPREPI | iostkirisAk | GPREPI | aumccoh | 032/131 | hetene"  # o rodapé diz "G PRE PT 022/131": o 2 lido como 3
TUSK = "llUsI.GIDORA | HPREPI | 055/131 | Fraqueza"
LAPRAS = "llust.rika | SCRPT | nas costas.Ele entendeafala humana | H | 031/142"


def test_the_pokemon_footer_points_to_the_printing_by_the_set_abbreviation_and_number():
    """O Pokémon recente: a sigla do set, o idioma e o número com o tamanho oficial ("G PRE PT 032/131"). O Vaporeon do 151
    (MEW 134) que o rodapé diz ser o da Prismatic Evolutions passa para ele; a letra da marca de regulamento vem colada."""
    sizes = {"MEW": 165, "PRE": 131, "TEF": 162}
    tusk = [("pkm-sv05-096", "TEF", "096"), ("pkm-sv05-097", "TEF", "097"), ("pkm-sv08.5-055", "PRE", "055")]
    assert footer.pick(TUSK, tusk, "pkm-sv05-097", sizes=sizes, mark=True) == "pkm-sv08.5-055"
    # o número lido errado: o tamanho do set (131, o da PRE) aponta a única impressão do nome nele
    vaporeon = [("pkm-sv03.5-134", "MEW", "134"), ("pkm-sv08.5-022", "PRE", "022")]
    assert footer.pick(VAPOREON, vaporeon, "pkm-sv03.5-134", sizes=sizes, mark=True) == "pkm-sv08.5-022"
    assert footer.pick(VAPOREON, vaporeon, "pkm-sv03.5-134", sizes=sizes) is None  # no Magic, o número errado não troca
    lapras = [("pkm-sv07-031", "SCR", "031"), ("pkm-sv01-050", "SVI", "050")]
    assert footer.pick(LAPRAS, lapras, "pkm-sv07-031", sizes={"SCR": 142, "SVI": 198}, mark=True) is None  # já é a certa
    assert footer.printed_lang(LAPRAS, "SCR", "031", mark=True) == "pt" and footer.printed_lang(RIBOMBEE, "JTG", "164", mark=True) == "pt"
    assert footer.printed_lang("JMEPPT | 046", "MEP", "046", mark=True) == "pt"  # a promo, sem o tamanho do set
    assert footer.printed_lang("JMEPPT | 046", "MEP", "046") is None  # no Magic, a letra colada antes não vale


def test_the_pokemon_scan_takes_the_printing_and_the_language_from_the_footer(tmp_path, monkeypatch):
    """A ligação: no Pokémon, o rodapé troca a impressão pela sigla do set e põe o idioma; a estrela da raridade não vira foil.
    A etapa é do Pokémon, depois das palavras fixas."""
    settings = Settings(root=tmp_path)
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    con = db.connect(settings.db_path)
    with con:
        con.executemany("INSERT INTO sets(code, id, name, game, abbr, card_count) VALUES (?, ?, ?, 'pokemon', ?, ?)",
                        [("pkm-sv03.5", "sv03.5", "151", "MEW", 165), ("pkm-sv08.5", "sv08.5", "Prismatic Evolutions", "PRE", 131)])
    db.upsert_card_rows(con, [{"id": cid, "game": "pokemon", "set_code": code, "number": n, "name": "Vaporeon", "rarity": "Rare"}
                              for cid, code, n in (("pkm-sv03.5-134", "pkm-sv03.5", "134"), ("pkm-sv08.5-032", "pkm-sv08.5", "032"))],
                        "2026-10-23T00:00:00")
    con.commit()
    (tmp_path / "crops").mkdir()
    cv2.imwrite(str(tmp_path / "crops/01.jpg"), np.zeros((68, 49, 3), np.uint8))
    monkeypatch.setattr(footer, "_ocr", lambda: None)
    monkeypatch.setattr(footer, "read", lambda crop: "GPREPT | 032/131 ★")
    cards = [{"uid": "01", "crop": "crops/01.jpg", "name": "Vaporeon", "card_id": "pkm-sv03.5-134", "set": "pkm-sv03.5",
              "number": "134", "inliers": 30, "alternatives": [], "foil": False, "foil_reason": None, "lang": None}]
    assert footer.apply(con, cards, tmp_path, progress, game="pokemon") == (1, 0)
    assert (cards[0]["card_id"], cards[0]["lang"], cards[0]["foil"]) == ("pkm-sv08.5-032", "pt", False)
    steps = scan.steps_for(Settings(root=tmp_path, footer_ocr=True), "pokemon", "cadastro", "fichario")
    assert steps.index("o rodapé (impressão e idioma)") == steps.index("o idioma pelas palavras fixas") + 1
    assert "o rodapé (impressão e idioma)" not in scan.steps_for(Settings(root=tmp_path, footer_ocr=True), "magic", "cadastro", "pilha")


def _footer_crop(sep: str) -> np.ndarray:
    """Um recorte de carta (488×680) com o rodapé de uma carta moderna, "C 0023" e "HOB<sep>EN", em letras claras no fundo escuro.
    O símbolo é desenhado à mão no tamanho do Magic, medido na altura das letras (a estrela ~0,52 de largura, o ponto ~0,28):
    os da fonte são maiores."""
    from PIL import ImageDraw, ImageFont

    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15)
    img = Image.new("RGB", (488, 680), (20, 20, 22))
    draw = ImageDraw.Draw(img)
    light = (200, 200, 200)
    draw.text((22, 622), "C 0023", fill=light, font=font)
    draw.text((22, 642), "HOB", fill=light, font=font)
    x0, top, x1, bottom = draw.textbbox((22, 642), "HOB", font=font)
    cap = bottom - top
    cx, cy = x1 + 0.45 * cap, top + cap / 2
    if sep == "★":
        r = 0.3 * cap
        pts = [(cx + (r if k % 2 == 0 else 0.5 * r) * np.sin(np.pi * k / 5), cy - (r if k % 2 == 0 else 0.5 * r) * np.cos(np.pi * k / 5))
               for k in range(10)]
        draw.polygon(pts, fill=light)
    else:
        r = 0.14 * cap
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=light)
    draw.text((x1 + 0.9 * cap, 642), "EN", fill=light, font=font)
    draw.text((x1 + 3.2 * cap, 642), "YIGIT KOROGLU", fill=light, font=font)
    return cv2.GaussianBlur(cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR), (3, 3), 0)  # o vídeo borra um pouco


@pytest.mark.star_shape
def test_the_foil_star_is_seen_by_its_shape_even_when_the_text_misses_it(monkeypatch):
    """O OCR lê a estrela do rodapé como "★", "*", "+", "·" ou nada ("HOBEN" nas foil da #88, com a estrela nítida no recorte):
    a forma do símbolo no vão entre o set e o idioma diz estrela ou ponto, medida na altura da linha."""
    pytest.importorskip("rapidocr_onnxruntime")
    import os

    if not os.path.exists("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        pytest.skip("sem a fonte com a estrela")
    assert footer.star(_footer_crop("★"), "mtg-hob", "23") is True
    assert footer.star(_footer_crop("•"), "mtg-hob", "23") is False
    assert footer.star(_footer_crop("★"), "mtg-ltr", "23") is None  # outro set: o vão não é achado


@pytest.mark.star_shape
def test_the_star_seen_marks_the_foil_only_when_another_frame_confirms_it(tmp_path, monkeypatch):
    """A carta vira foil pelo rodapé com a estrela lida, ou VISTA no recorte e confirmada em outro quadro dela sem nenhum ponto
    (num quadro só, o ponto borrado do "LTC • EN" da #88 mediu como estrela). O ponto visto não tira a foil lida."""
    path = tmp_path / "c.db"
    con = db.connect(path)
    db.upsert_card_rows(con, [{"id": "hob-23", "game": "magic", "set_code": "mtg-hob", "number": "23", "name": "Ori", "rarity": "common"}],
                        "2026-10-21T00:00:00")
    (tmp_path / "crops").mkdir()
    cv2.imwrite(str(tmp_path / "crops/01.jpg"), np.zeros((68, 49, 3), np.uint8))
    other, third = (cv2.imencode(".jpg", np.zeros((rows, 50, 3), np.uint8))[1].tobytes() for rows in (70, 72))  # outros quadros
    monkeypatch.setattr(footer, "_ocr", lambda: None)
    card = lambda: [{"uid": "01", "crop": "crops/01.jpg", "name": "Ori", "card_id": "hob-23", "set": "mtg-hob", "number": "23",  # noqa: E731
                     "inliers": 30, "alternatives": [], "foil": False, "foil_reason": None}]
    cases = (  # o texto lido, a forma no recorte, a forma nos outros quadros, quantos outros quadros, a foil esperada
        ("C0023 | HOBEN YIGIT", True, True, True, True),
        ("C0023 | HOBEN YIGIT", True, None, True, False),  # só o recorte viu
        ("C0023 | HOBEN YIGIT", True, True, False, False),  # sem outro quadro para confirmar
        ("C0023 | HOBEN YIGIT", True, False, True, False),  # o outro quadro viu o ponto
        ("C0023 | HOBEN YIGIT", True, (True, False), 2, False),  # um confirma, outro viu o ponto: o ponto veta
        ("C0023 | HOBEN YIGIT", None, True, True, False),  # o recorte não viu: não procura nos outros
        ("C0023 | HOB★EN YIGIT", False, False, True, True),  # a estrela lida vale; o ponto visto não a tira
        ("C0023 | HOB·EN YIGIT", None, None, True, False))
    for text, mine, theirs, has_other, expected in cases:
        monkeypatch.setattr(footer, "read", lambda crop, t=text: t)
        seen = {68: mine, 70: theirs[0] if isinstance(theirs, tuple) else theirs, 72: theirs[1] if isinstance(theirs, tuple) else theirs}
        monkeypatch.setattr(footer, "star", lambda crop, set_code, number, seen=seen: seen[crop.shape[0]])
        cards = card()
        footer.apply(con, cards, tmp_path, progress, extra={"01": [other, third][:int(has_other)]} if has_other else None)
        assert cards[0]["foil"] is expected and (cards[0]["foil_reason"] == "rodapé") is expected, (text, mine, theirs, has_other)


def test_a_pokemon_copy_whose_footer_reads_only_a_shared_number_follows_the_confirmed_copies(tmp_path, monkeypatch):
    """Na #125, o rodapé de uma Psíquica saiu "SVET 005": o "PT" virou "T", o set não conferiu, e o 005 é o número da SVE, da MEE
    e de uma carta de kit. Sem decidir, a carta ficava com a dourada do 151 (US$ 3,90) que a imagem escolheu; agora ela segue a
    impressão que o rodapé das outras cópias confirmou. E a que leu só o "005" (o número dela também, sem o set) segue do mesmo jeito:
    uma Energia de Raios ficava na MEE."""
    settings = Settings(root=tmp_path, footer_ocr=True)
    rng = np.random.default_rng(7)
    art = cv2.GaussianBlur(rng.integers(0, 256, (700, 500, 3), dtype=np.uint8), (0, 0), 2)
    rows = (("pkm-sve-005", "pkm-sve", "005"), ("pkm-mee-005", "pkm-mee", "005"), ("pkm-sv03.5-207", "pkm-sv03.5", "207"))
    for cid, code, _ in rows:
        path = image_path(settings, code, cid)
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(art).save(path, "JPEG", quality=95)
        build_set_index(settings, code, [cid])
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    con = db.connect(settings.db_path)
    for code, abbr, size in (("pkm-sve", "SVE", 24), ("pkm-mee", "MEE", 8), ("pkm-sv03.5", "MEW", 165)):
        db.upsert_set(con, {"code": code, "id": code[4:], "name": abbr, "game": "pokemon", "abbr": abbr, "card_count": size})
    db.upsert_card_rows(con, [{"id": cid, "game": "pokemon", "set_code": code, "number": n, "name": "Psychic Energy", "rarity": "Common"}
                              for cid, code, n in rows], "2026-10-26T00:00:00")
    (tmp_path / "crops").mkdir()
    for name, value in (("clear", 200), ("gray", 120), ("dark", 40)):
        cv2.imwrite(str(tmp_path / f"crops/{name}.jpg"), np.full((68, 49, 3), value, np.uint8))
    monkeypatch.setattr(footer, "_ocr", lambda: None)
    monkeypatch.setattr(footer, "read", lambda crop: "SVEPT | 005" if crop.mean() > 150 else "SVET | 005" if crop.mean() > 80 else "005")
    monkeypatch.setattr(footer, "tiebreak_by_image", lambda *a, **k: None)

    def card(uid, crop, cid):
        return {"uid": uid, "crop": f"crops/{crop}.jpg", "name": "Psychic Energy", "card_id": cid, "set": cid.rsplit("-", 1)[0],
                "number": cid.rsplit("-", 1)[1], "lang": "pt", "inliers": 30, "alternatives": [], "foil": False, "foil_reason": None}

    cards = [card("01", "clear", "pkm-mee-005"), card("02", "gray", "pkm-sv03.5-207"), card("03", "dark", "pkm-mee-005")]
    footer.apply(con, cards, tmp_path, progress, settings=settings, game="pokemon")
    assert [c["card_id"] for c in cards] == ["pkm-sve-005", "pkm-sve-005", "pkm-sve-005"]
    assert cards[1]["footer"]["copies"] == cards[2]["footer"]["copies"] == ["01"]
