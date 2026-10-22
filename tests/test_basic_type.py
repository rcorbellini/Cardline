"""O tipo do terreno básico pela linha de tipo: o básico fraco que a imagem trocou por outro (a Forest de arte inteira da #105,
casada como a Mountain de arte inteira de outra promo) volta a ser o básico que a carta diz ser."""
import cv2
import numpy as np
import pytest

from cardline import db, ocr, scan, titlename
from cardline.config import Settings

progress = lambda frac, msg: None  # noqa: E731


@pytest.fixture
def catalog(tmp_path):
    settings = Settings(root=tmp_path)
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    con = db.connect(settings.db_path)
    rows = [("pl24-5", "mtg-pl24", "5", "Mountain"), ("aaa-10", "mtg-aaa", "10", "Forest"), ("old-3", "mtg-old", "3", "Forest"),
            ("khm-1", "mtg-khm", "1", "Snow-Covered Island"), ("sol-1", "mtg-sol", "1", "Sol Ring")]
    db.upsert_card_rows(con, [{"id": cid, "game": "magic", "set_code": code, "number": n, "name": name, "rarity": "common"}
                              for cid, code, n, name in rows], "2026-10-22T00:00:00")
    con.commit()
    (tmp_path / "crops").mkdir()
    return con, tmp_path


def card(uid, cid, name, inliers, root) -> dict:
    cv2.imwrite(str(root / f"crops/{uid}.jpg"), np.full((680, 488, 3), 128, np.uint8))
    return {"uid": uid, "t": 1.0, "card_id": cid, "name": name, "set": "mtg-x", "number": "1", "crop": f"crops/{uid}.jpg",
            "inliers": inliers, "alternatives": []}


def test_the_type_line_says_which_basic_land_it_is():
    assert titlename.type_line("PRMENIORGI ACINTO P0010 JuogeAcaoemy BasicLand-Forest") == ("Forest", False)  # o OCR da #105
    assert titlename.type_line("Terreno Básico da Neve — Montanha") == ("Mountain", True)
    assert titlename.type_line("Land — Forest Island") is None  # o terreno não básico com tipos de básico (a Breeding Pool)
    assert titlename.type_line("215/216 UST·EN JOHN AVON") is None  # o básico de arte inteira sem linha de tipo
    assert titlename.basic_of("Snow-Covered Island") == ("Island", True) and titlename.basic_of("Sol Ring") is None


def test_a_weak_basic_whose_type_line_says_another_type_becomes_that_basic(catalog, monkeypatch):
    con, root = catalog
    weak = card("01", "pl24-5", "Mountain", 19, root)  # a Forest de arte inteira da #105, casada como Mountain com 19 pontos
    monkeypatch.setattr(ocr, "read_band", lambda crop, band: "P0010 JuogeAcaoemy BasicLand-Forest")
    assert titlename.basic_type(con, [weak], root, progress, ["mtg-aaa"], lambda code: True) == 1
    assert (weak["name"], weak["card_id"]) == ("Forest", "aaa-10")  # a impressão de um set do scan; o rodapé acerta depois
    assert weak["renamed"]["from"] == "pl24-5" and weak["alternatives"][0]["card_id"] == "pl24-5"


def test_firm_or_matching_or_other_cards_do_not_change(catalog, monkeypatch):
    con, root = catalog
    firm = card("01", "pl24-5", "Mountain", 90, root)  # firme: a imagem vale mais que a leitura
    same = card("02", "aaa-10", "Forest", 19, root)  # a linha de tipo confirma
    other = card("03", "sol-1", "Sol Ring", 10, root)  # não é básico
    monkeypatch.setattr(ocr, "read_band", lambda crop, band: "Basic Land — Forest")
    assert titlename.basic_type(con, [firm, same, other], root, progress, [], lambda code: True) == 0
    assert [c["card_id"] for c in (firm, same, other)] == ["pl24-5", "aaa-10", "sol-1"]


def test_the_snow_basic_and_the_portuguese_type_line(catalog, monkeypatch):
    con, root = catalog
    weak = card("01", "aaa-10", "Forest", 12, root)
    monkeypatch.setattr(ocr, "read_band", lambda crop, band: "Terreno Básico da Neve — Ilha")
    assert titlename.basic_type(con, [weak], root, progress, [], lambda code: True) == 1
    assert weak["name"] == "Snow-Covered Island"


def test_the_basic_type_step_is_a_magic_step_before_the_footer(tmp_path):
    steps = scan.steps_for(Settings(root=tmp_path, footer_ocr=True), "magic", "cadastro", "pilha")
    assert steps.index("o tipo do terreno básico") < steps.index("o rodapé (impressão, foil e idioma)")
    assert "o tipo do terreno básico" not in scan.steps_for(Settings(root=tmp_path, footer_ocr=True), "pokemon", "cadastro", "fichario")


def test_an_unidentified_hole_that_is_a_basic_land_enters_the_list(catalog, monkeypatch):
    """A ligação: o buraco não identificado da #105 era a Island de arte inteira da Judge Academy (sem título no alto, sugerida como
    a Mountain de outra promo); a linha de tipo diz Island, e ela entra na lista no lugar dela. Com o mesmo básico logo antes ou
    depois, o buraco pode ser o fim dele, e continua para conferir."""
    from pathlib import Path

    con, root = catalog
    db.upsert_card_rows(con, [{"id": "isl-7", "game": "magic", "set_code": "mtg-aaa", "number": "7", "name": "Island",
                               "rarity": "common"}], "2026-10-22T00:00:00")
    con.commit()
    cv2.imwrite(str(root / "crops/u1.jpg"), np.full((680, 488, 3), 128, np.uint8))
    cv2.imwrite(str(root / "crops/u2.jpg"), np.full((680, 488, 3), 128, np.uint8))
    s = scan.Scan(Settings(root=root, footer_ocr=True), Path("."), root, progress, "cadastro", "magic", "pilha")
    s.con = con
    s.cards = [card("01", "aaa-10", "Forest", 120, root) | {"t": 1.0, "slot": 1}, card("02", "pl24-5", "Mountain", 90, root) | {"t": 5.0, "slot": 2},
               card("03", "isl-7", "Island", 80, root) | {"t": 8.0, "slot": 3}]
    s.hole_unsure = [{"uid": "u1", "reason": "unknown", "t": 3.0, "t_end": 3.8, "best_t": 3.4, "crop": "crops/u1.jpg", "quad": [[0, 0]] * 4,
                      "candidates": [{"card_id": "pl24-5", "by": "imagem"}]},
                     {"uid": "u2", "reason": "unknown", "t": 7.0, "t_end": 7.5, "crop": "crops/u2.jpg", "quad": [[0, 0]] * 4,
                      "candidates": []}]
    monkeypatch.setattr(ocr, "read_band", lambda crop, band: "Basic Land — Island" if band == titlename.TYPE_BAND else "")
    scan._basic_type(s)
    assert [(c["name"], c["slot"]) for c in s.cards] == [("Forest", 1), ("Island", 2), ("Mountain", 3), ("Island", 4)]
    island = s.cards[1]
    assert (island["found_by"], island["t"], island["t_end"], island["crop"]) == ("tipo", 3.0, 3.8, "crops/u1.jpg")
    assert [u["uid"] for u in s.hole_unsure] == ["u2"]  # logo antes da Island da imagem: pode ser o começo dela
