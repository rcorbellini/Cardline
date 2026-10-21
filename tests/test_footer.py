"""O rodapé da carta de Magic lido por OCR: a impressão exata (set e número) e a foil (a estrela)."""
import dataclasses

import cv2
import numpy as np
import pytest
from PIL import Image

from cardline import db, footer, scan
from cardline.config import Settings
from cardline.index import build_set_index, image_path

progress = lambda frac, msg: None  # noqa: E731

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
