"""Lorcana: a versão da carta pelo título impresso."""
import cv2
import numpy as np

from cardline import db as dbm
from cardline import ocr, titleversion


def test_the_version_read_in_the_title_fixes_the_one_the_picture_chose(tmp_path, monkeypatch):
    """As Magic Broom - Illuminary Keeper da #162 saíam como Lively Sweeper (o reflexo das sleeves). O título lido diz a versão;
    só ela muda, e só com folga."""
    con = dbm.connect(tmp_path / "c.db")
    con.row_factory = __import__("sqlite3").Row
    dbm.upsert_card_rows(con, [
        {"id": "lively", "game": "lorcana", "set_code": "4", "number": "49", "name": "Magic Broom", "version": "Lively Sweeper"},
        {"id": "keeper", "game": "lorcana", "set_code": "4", "number": "48", "name": "Magic Broom", "version": "Illuminary Keeper"},
        {"id": "keeper-9", "game": "lorcana", "set_code": "9", "number": "60", "name": "Magic Broom", "version": "Illuminary Keeper"},
        {"id": "jafar", "game": "lorcana", "set_code": "2", "number": "183", "name": "Jafar", "version": "Dreadnought"},
    ], "2026-11-04T00:00:00")
    (tmp_path / "crops").mkdir()
    for n in ("01", "02", "03"):
        cv2.imwrite(str(tmp_path / "crops" / f"{n}.jpg"), np.zeros((60, 40, 3), np.uint8))
    reads = {"01": ["MAGIC BROOM", "llluminaryKeeper", "Dreamborn"], "02": ["MAGIC BROOM", "Lively Sweeper"],
             "03": ["MAGIC BROOM", "Keeper"]}
    order = []
    monkeypatch.setattr(ocr, "read_lines", lambda crop, band: reads[order.pop(0)])
    monkeypatch.setattr(ocr, "map_cards", lambda fn, items, progress, message: [order.append(c["crop"][6:8]) or fn(c) for c in items])

    def card(n: str) -> dict:
        return {"card_id": "lively", "set": "4", "number": "49", "name": "Magic Broom", "version": "Lively Sweeper",
                "crop": f"crops/{n}.jpg", "inliers": 18, "alternatives": []}

    cards = [card("01"), card("02"), card("03")]
    assert titleversion.check(con, cards, tmp_path, None, ["4"], lambda code: True) == 1
    # a versão lida (com o "I" lido como "l") troca, e a impressão é a do set do scan
    assert (cards[0]["card_id"], cards[0]["version"], cards[0]["number"]) == ("keeper", "Illuminary Keeper", "48")
    assert cards[0]["alternatives"][0]["card_id"] == "lively" and cards[0]["renamed"]["from"] == "lively"
    # a versão que a imagem escolheu, lida, fica; e a leitura pela metade não troca
    assert [c["card_id"] for c in cards[1:]] == ["lively", "lively"]
    # a mesma versão escrita com aspas numa promo ('"Giant Fairy"') não é outra versão: a Tinker Bell não vira a promo
    dbm.upsert_card_rows(con, [
        {"id": "tink", "game": "lorcana", "set_code": "1", "number": "193", "name": "Tinker Bell", "version": "Giant Fairy"},
        {"id": "tink-promo", "game": "lorcana", "set_code": "coconut", "number": "18", "name": "Tinker Bell", "version": '"Giant Fairy"'},
        {"id": "tink-flier", "game": "lorcana", "set_code": "6", "number": "43", "name": "Tinker Bell", "version": "Fast Flier"},
    ], "2026-11-05T00:00:00")
    reads["01"] = ["TINKER BELL", "Giant Fairy", "Floodborn"]
    tink = {**card("01"), "card_id": "tink", "set": "1", "number": "193", "name": "Tinker Bell", "version": "Giant Fairy"}
    assert titleversion.check(con, [tink], tmp_path, None, ["1"], lambda code: True) == 0 and tink["card_id"] == "tink"
    # sem o OCR, nada muda
    monkeypatch.setattr(ocr, "map_cards", lambda fn, items, progress, message: [None for _ in items])
    assert titleversion.check(con, [card("01")], tmp_path, None, ["4"], lambda code: True) == 0
