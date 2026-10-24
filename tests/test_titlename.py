"""O nome da carta de Magic pelo título impresso: a carta que a imagem trocou por outra volta a ser a do título."""
import dataclasses

import cv2
import numpy as np
import pytest

from cardline import db, footer, games, ocr, scan, titlename
from cardline.config import Settings

progress = lambda frac, msg: None  # noqa: E731


@pytest.fixture
def catalog(tmp_path):
    """Um catálogo pequeno de Magic e um recorte para cada carta do scan (o OCR é trocado pelo título que o teste quer)."""
    settings = Settings(root=tmp_path)
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    con = db.connect(settings.db_path)
    rows = [("sol-1", "mtg-sol", "1", "Sol Ring", "Anel Solar"), ("lan-9", "mtg-lan", "9", "Chromatic Lantern", None),
            ("lan-2", "mtg-old", "2", "Chromatic Lantern", None), ("orc-5", "mtg-sol", "5", "Exotic Orchard", None),
            ("pil-3", "mtg-pil", "3", "Pillar of the Paruns", None)]
    db.upsert_card_rows(con, [{"id": cid, "game": "magic", "set_code": code, "number": n, "name": name, "name_pt": pt, "rarity": "rare"}
                              for cid, code, n, name, pt in rows], "2026-10-22T00:00:00")
    con.commit()
    (tmp_path / "crops").mkdir()
    return con, tmp_path


def shade(t: float) -> int:
    """O tom de cinza do recorte da carta no tempo `t`: o OCR de mentira lê pelo conteúdo, como o de verdade (as leituras saem
    em paralelo, fora de ordem)."""
    return 20 + round(t * 10) % 220


def card(uid: str, t: float, cid: str, name: str, root) -> dict:
    cv2.imwrite(str(root / f"crops/{uid}.jpg"), np.full((680, 488, 3), shade(t), np.uint8))
    return {"uid": uid, "t": t, "card_id": cid, "name": name, "set": cid.split("-")[0], "number": "1", "crop": f"crops/{uid}.jpg",
            "inliers": 40, "alternatives": [], "lang": None}


def reading(titles: dict[float, str]):
    """O OCR que lê, no recorte de cada carta, o título dado pelo tempo dela (pelo tom do recorte). A segunda leitura, um pouco
    abaixo ou acima (`titlename.title_reads`), é do mesmo recorte: o mesmo título."""
    by_shade = {shade(t): title for t, title in titles.items()}
    return lambda crop, band: by_shade.get(int(round(float(crop.mean()))), "")


def test_the_card_the_picture_swapped_takes_the_name_of_its_title(catalog, monkeypatch):
    con, root = catalog
    cards = [card("01", 1.0, "sol-1", "Sol Ring", root), card("02", 2.0, "orc-5", "Exotic Orchard", root)]
    monkeypatch.setattr(ocr, "read_band", reading({1.0: "Chromatic Lanfern", 2.0: "Exotic Orchard"}))
    assert titlename.check(con, cards, root, progress, ["mtg-lan"], lambda code: True) == (1, 0)
    first = cards[0]
    assert (first["card_id"], first["name"], first["set"]) == ("lan-9", "Chromatic Lantern", "mtg-lan")  # a dos sets do scan
    assert first["renamed"] == {"from": "sol-1", "title": "Chromatic Lanfern"}
    assert first["alternatives"][0]["card_id"] == "sol-1"
    assert cards[1]["card_id"] == "orc-5"  # o título confirma: fica


def test_without_a_printing_in_the_scan_sets_it_takes_one_with_an_index(catalog, monkeypatch):
    con, root = catalog
    cards = [card("01", 1.0, "sol-1", "Sol Ring", root)]
    monkeypatch.setattr(ocr, "read_band", reading({1.0: "Chromatic Lantern"}))
    titlename.check(con, cards, root, progress, ["mtg-sol"], lambda code: code == "mtg-old")
    assert cards[0]["card_id"] == "lan-2"


def test_the_title_in_portuguese_confirms_the_card_and_a_new_name_in_portuguese_sets_the_language(catalog, monkeypatch):
    con, root = catalog
    cards = [card("01", 1.0, "sol-1", "Sol Ring", root)]
    monkeypatch.setattr(ocr, "read_band", reading({1.0: "Anel Solar"}))
    assert titlename.check(con, cards, root, progress, [], lambda code: True) == (0, 0)
    cards = [card("02", 1.0, "orc-5", "Exotic Orchard", root)]
    monkeypatch.setattr(ocr, "read_band", reading({1.0: "Anel Solar"}))
    titlename.check(con, cards, root, progress, [], lambda code: True)
    assert (cards[0]["name"], cards[0]["lang"]) == ("Sol Ring", "pt")


def test_nothing_changes_without_strong_proof(catalog, monkeypatch):
    con, root = catalog
    for title in ("Chrom", "Chromatic Lumen Spire", "Pillar of Paruns Sol"):  # curto; parecido demais com nada; sem folga
        cards = [card("01", 1.0, "sol-1", "Sol Ring", root)]
        monkeypatch.setattr(ocr, "read_band", reading({1.0: title}))
        assert titlename.check(con, cards, root, progress, [], lambda code: True) == (0, 0), title
        assert cards[0]["card_id"] == "sol-1"


def test_the_title_of_the_card_before_or_after_changes_nothing(catalog, monkeypatch):
    """O recorte do buraco da pilha pode ser de um quadro em que a carta vizinha aparece (na #105, a Misty Rainforest certa,
    com o recorte mostrando a Maelstrom seguinte)."""
    con, root = catalog
    cards = [card("01", 1.0, "orc-5", "Exotic Orchard", root), card("02", 2.0, "lan-9", "Chromatic Lantern", root)]
    monkeypatch.setattr(ocr, "read_band", reading({1.0: "Chromatic Lantern", 2.0: "Chromatic Lantern"}))
    assert titlename.check(con, cards, root, progress, [], lambda code: True) == (0, 0)
    assert [c["card_id"] for c in cards] == ["orc-5", "lan-9"]  # duas cartas da imagem: podem ser duas cópias


def test_the_card_whose_title_is_the_neighbouring_hole_is_that_same_card(catalog, monkeypatch):
    """Na #106, a imagem casou a Nezahal no começo da Gold-Forged Thopteryx, e o buraco logo depois leu o título dela: era uma
    carta só."""
    con, root = catalog
    swapped = card("01", 1.0, "sol-1", "Sol Ring", root) | {"t_end": 1.6}
    hole = card("02", 1.6, "lan-9", "Chromatic Lantern", root) | {"t_end": 2.2, "found_by": "título"}
    cards = [swapped, hole]
    monkeypatch.setattr(ocr, "read_band", reading({1.0: "Chromatic Lantern", 1.6: "Chromatic Lantern"}))
    assert titlename.check(con, cards, root, progress, [], lambda code: True) == (0, 1)
    assert cards == [hole] and (hole["t"], hole["t_end"]) == (1.0, 2.2)


def test_the_hole_whose_title_is_the_card_before_is_that_same_card(catalog, monkeypatch):
    """Na #92, o buraco depois da Song of Eärendil virou "The Brothers' War" na reconferência; o recorte dele (o quadro em que
    ela casou) mostra a Song of Eärendil: era o fim da mesma carta."""
    con, root = catalog
    song = card("01", 1.0, "lan-9", "Chromatic Lantern", root) | {"t_end": 1.6}
    hole = card("02", 1.6, "sol-1", "Sol Ring", root) | {"t_end": 2.2, "found_by": "reconferência"}
    cards = [song, hole]
    monkeypatch.setattr(ocr, "read_band", reading({1.0: "Chromatic Lantern", 1.6: "Chromatic Lantern"}))
    assert titlename.check(con, cards, root, progress, [], lambda code: True) == (0, 1)
    assert cards == [song] and (song["t"], song["t_end"]) == (1.0, 2.2)


def test_a_title_just_below_the_band_is_read_again_lower(catalog, monkeypatch):
    """Na #92, o recorte do buraco veio endireitado pelo contorno da carta errada (outra Saga), e o título "Song of Eärendil" ficou
    logo abaixo da faixa: a leitura vazia tenta de novo um pouco abaixo, e o buraco volta a ser a carta de antes. A leitura que
    já acha o título não lê duas vezes."""
    con, root = catalog
    song = card("01", 1.0, "lan-9", "Chromatic Lantern", root) | {"t_end": 1.6}
    hole = card("02", 1.6, "sol-1", "Sol Ring", root) | {"t_end": 2.2, "found_by": "reconferência"}
    asked = []
    band = games.get("magic").title_band

    def read_band(crop, b):
        mine = int(round(float(crop.mean())))
        asked.append((mine, b))
        if mine == shade(1.0):
            return "Chromatic Lantern"  # a carta de antes: lida de primeira
        return "" if b == band else "Chromatic Lantern"  # o buraco: vazio na faixa, o título logo abaixo

    monkeypatch.setattr(ocr, "read_band", read_band)
    cards = [song, hole]
    assert titlename.check(con, cards, root, progress, [], lambda code: True) == (0, 1)
    assert cards == [song] and (song["t"], song["t_end"]) == (1.0, 2.2)
    lower = (band[0] + titlename.RETRY_SHIFT, band[1] + titlename.RETRY_SHIFT, band[2], band[3])
    assert sorted(asked) == sorted([(shade(1.0), band), (shade(1.6), band), (shade(1.6), lower)])


def test_a_title_stuck_to_the_top_edge_is_read_a_little_higher(catalog, monkeypatch):
    """Na #105, a Rockfall Vale (um buraco que a reconferência decidiu como Submerged Boneyard) tinha o título colado na borda de
    cima: a faixa lia "ockian", e logo acima, "Rockfall Vale"."""
    con, root = catalog
    hole = card("01", 1.0, "sol-1", "Sol Ring", root) | {"t_end": 1.6, "found_by": "reconferência"}
    reads = iter(["ockian", "", "Pillar of the Paruns"])
    monkeypatch.setattr(ocr, "read_band", lambda crop, band: next(reads))
    assert titlename.check(con, [hole], root, progress, [], lambda code: True) == (1, 0)
    assert hole["name"] == "Pillar of the Paruns"


def test_a_weak_short_piece_with_the_title_of_the_next_card_is_that_card(catalog, monkeypatch):
    """Na #105, a "Explore" (13 pontos em 0,3 s) era o começo da Open the Way seguinte, que a imagem firmou: o pedaço fraco e curto
    com o título da vizinha é a vizinha. Duas cartas firmes com o mesmo título continuam podendo ser duas cópias."""
    con, root = catalog
    piece = card("01", 1.0, "sol-1", "Sol Ring", root) | {"t_end": 1.3, "inliers": 13}
    lantern = card("02", 1.4, "lan-9", "Chromatic Lantern", root) | {"t_end": 2.4, "inliers": 74}
    cards = [piece, lantern]
    monkeypatch.setattr(ocr, "read_band", reading({1.0: "Chromatic Lantern", 1.4: "Chromatic Lantern"}))
    assert titlename.check(con, cards, root, progress, [], lambda code: True) == (0, 1)
    assert cards == [lantern] and (lantern["t"], lantern["t_end"]) == (1.0, 2.4)
    firm = card("01", 1.0, "sol-1", "Sol Ring", root) | {"t_end": 2.0, "inliers": 45}  # firme e longa: pode ser outra cópia
    lantern = card("02", 2.1, "lan-9", "Chromatic Lantern", root) | {"t_end": 3.1, "inliers": 74}
    cards = [firm, lantern]
    monkeypatch.setattr(ocr, "read_band", reading({1.0: "Chromatic Lantern", 2.1: "Chromatic Lantern"}))
    assert titlename.check(con, cards, root, progress, [], lambda code: True) == (0, 0) and len(cards) == 2


def test_a_title_cut_off_the_crop_is_read_again_from_the_video_with_room_above(catalog, monkeypatch):
    """Na #105, a Scalding Tarn (casada como Submerged Boneyard) tinha o título cortado na borda de cima do recorte: nenhuma faixa
    lia nada. O quadro do vídeo, recortado de novo com folga acima (`top_strip`), mostra o título inteiro, e cada linha é lida."""
    con, root = catalog
    weak = card("01", 1.0, "sol-1", "Sol Ring", root) | {"t_end": 1.6, "inliers": 27, "best_t": 1.2, "best_quad": [[0, 0]] * 4}
    monkeypatch.setattr(ocr, "read_band", lambda crop, band: "")
    monkeypatch.setattr(ocr, "read_lines", lambda strip, band: ["a mesa", "Pillar of the Paruns"])
    asked = []
    assert titlename.check(con, [weak], root, progress, [], lambda code: True, recut=lambda c: asked.append(c["uid"]) or np.zeros((8, 8, 3), np.uint8)) == (1, 0)
    assert weak["name"] == "Pillar of the Paruns" and asked == ["01"]
    # a leitura que conclui no recorte não relê o vídeo
    asked.clear()
    ok = card("02", 2.0, "sol-1", "Sol Ring", root)
    monkeypatch.setattr(ocr, "read_band", lambda crop, band: "Sol Ring")
    titlename.check(con, [ok], root, progress, [], lambda code: True, recut=lambda c: asked.append(c["uid"]))
    assert asked == []


def test_the_strip_above_the_card_holds_what_the_shifted_outline_left_out():
    frame = np.zeros((1000, 800, 3), np.uint8)
    frame[150:200, 200:600] = 255  # o título de verdade, acima do contorno deslocado
    quad = np.float32([[200, 220], [600, 220], [600, 780], [200, 780]]) / np.float32([800, 1000])  # o contorno da carta errada
    strip = titlename.top_strip(frame, quad)
    assert strip.shape[0] == round(titlename.SIDE * (titlename.TOP_EXTRA + titlename.TOP_DOWN))
    rows = np.where(strip[:, strip.shape[1] // 2, 0] > 128)[0]
    assert len(rows) and rows.max() < strip.shape[0] * titlename.TOP_EXTRA / (titlename.TOP_EXTRA + titlename.TOP_DOWN)  # acima da carta


def test_without_the_ocr_nothing_changes(catalog, monkeypatch):
    con, root = catalog
    cards = [card("01", 1.0, "sol-1", "Sol Ring", root)]

    def missing(crop, band):
        raise ocr.Unavailable("sem o extra")

    monkeypatch.setattr(ocr, "read_band", missing)
    assert titlename.check(con, cards, root, progress, [], lambda code: True) == (0, 0) and cards[0]["card_id"] == "sol-1"


def test_the_scan_writes_the_card_of_the_title(tmp_path, monkeypatch):
    """A ligação: a carta que o título trocou chega ao scan.json (com a chave do OCR desligada, não)."""
    from PIL import Image

    from cardline.index import build_set_index, image_path

    settings = Settings(root=tmp_path, footer_ocr=True)
    art = cv2.GaussianBlur(np.random.default_rng(5).integers(0, 256, (700, 500, 3), dtype=np.uint8), (0, 0), 2)
    path = image_path(settings, "mtg-aaa", "mtg-aaa-1")
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(art).save(path, "JPEG", quality=95)
    build_set_index(settings, "mtg-aaa", ["mtg-aaa-1"])
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    con = db.connect(settings.db_path)
    db.upsert_card_rows(con, [{"id": "mtg-aaa-1", "game": "magic", "set_code": "mtg-aaa", "number": "1", "name": "Twin", "rarity": "rare"},
                              {"id": "mtg-zzz-4", "game": "magic", "set_code": "mtg-zzz", "number": "4", "name": "Gold-Forged Thopteryx",
                               "rarity": "uncommon"}], "2026-10-22T00:00:00")
    con.commit()
    photo = np.full((800, 700, 3), 90, np.uint8)
    photo[50:750, 100:600] = art
    Image.fromarray(photo).save(tmp_path / "foto.jpg", "JPEG", quality=95)
    monkeypatch.setattr(ocr, "read_band", lambda crop, band: "Gold-Forged Thopteryx")
    monkeypatch.setattr(footer, "_ocr", lambda: None)
    monkeypatch.setattr(footer, "read", lambda crop: "")
    monkeypatch.setattr(footer, "star", lambda crop, set_code, number: None)
    got = scan.scan_video(settings, tmp_path / "foto.jpg", tmp_path / "r1", ["mtg-aaa"], progress, "cadastro", "magic")["cards"][0]
    assert (got["card_id"], got["name"], got["renamed"]["from"]) == ("mtg-zzz-4", "Gold-Forged Thopteryx", "mtg-aaa-1")
    off = dataclasses.replace(settings, footer_ocr=False)
    assert scan.scan_video(off, tmp_path / "foto.jpg", tmp_path / "r2", ["mtg-aaa"], progress, "cadastro", "magic")["cards"][0]["card_id"] == "mtg-aaa-1"


def test_the_names_read_along_a_card_are_the_cards_in_it():
    reads = [(1.0, "Breeding Pool"), (1.2, "Breeding Pool"), (1.4, "Scalding Tarn"), (1.6, "Scalding Tarn"), (1.8, "Scalding Tarn")]
    assert titlename.runs_of(reads, "Submerged Boneyard", set()) == [["Breeding Pool", 1.0, 1.2], ["Scalding Tarn", 1.4, 1.8]]
    # um nome lido uma vez só é pedaço de outro título; o da própria carta basta uma vez; o da vizinha (chegando) não conta
    reads = [(1.0, "Glimmervoid"), (1.2, "Glimmervoid"), (1.4, "Pillow Fort"), (1.6, "Pillar of the Paruns"), (1.8, "Spire of Industry"),
             (2.0, "Spire of Industry")]
    assert titlename.runs_of(reads, "Pillar of the Paruns", {"Spire of Industry"}) == [["Glimmervoid", 1.0, 1.2],
                                                                                         ["Pillar of the Paruns", 1.6, 1.6]]


class _Info:
    width, height = 600, 900


def _code(start: float, j: int) -> int:
    """O tom do quadro `j` do trecho que começa em `start`: o OCR de mentira sabe de que carta e de que quadro é a leitura (as
    cartas são lidas em paralelo, fora de ordem)."""
    return 10 + round(start * 10) * 2 + j


def _frames(n):
    def read(info, side, fps=None, start=None, duration=None):
        for j in range(n):
            yield np.full((900, 600, 3), _code(start, j), np.uint8)
    return read


def _along(titles: dict[float, list[str]]):
    """O OCR que lê, em cada quadro do trecho de cada carta (pelo começo dele), o título dado."""
    by_code = {_code(start, j): title for start, seq in titles.items() for j, title in enumerate(seq)}
    return lambda crop, band: by_code.get(int(round(float(crop.mean()))), "")


def test_two_cards_the_picture_matched_as_one_become_two(catalog, monkeypatch):
    from cardline import video

    con, root = catalog
    monkeypatch.setattr(titlename, "TRACE_RATE", 5.0)  # 6 leituras em 1,2 s: uma a cada 0,2 s
    quad = [[0.1, 0.1], [0.9, 0.1], [0.9, 0.9], [0.1, 0.9]]
    before = card("01", 0.0, "orc-5", "Exotic Orchard", root) | {"t_end": 1.0, "inliers": 90, "best_quad": quad}
    merged = card("02", 1.0, "sol-1", "Sol Ring", root) | {"t_end": 2.2, "inliers": 28, "best_quad": quad}
    after = card("03", 2.2, "pil-3", "Pillar of the Paruns", root) | {"t_end": 3.0, "inliers": 25, "best_quad": quad}
    cards = [before, merged, after]
    monkeypatch.setattr(video, "read_frames", _frames(6))
    monkeypatch.setattr(ocr, "read_band", _along({
        1.0: ["Chromatic Lantern", "Chromatic Lantern", "Chromatic Lanfern", "Exotic Orchard", "Exotic Orchard", "Exotic Orchard"],
        2.2: ["Pillar of the Paruns"] * 3}))
    # a do meio: "Chromatic Lantern" e depois "Exotic Orchard" (a de antes, chegando de volta? não: a vizinha não conta)
    assert titlename.split(con, cards, _Info(), root, progress, ["mtg-lan"], lambda code: True) == 0
    monkeypatch.setattr(ocr, "read_band", _along({
        1.0: ["Chromatic Lantern", "Chromatic Lantern", "Chromatic Lanfern", "Pillow Fort", "Anel Solar", "Anel Solar"],
        2.2: ["Pillar of the Paruns"]}))
    assert titlename.split(con, cards, _Info(), root, progress, ["mtg-lan"], lambda code: True) == 1
    assert [c["name"] for c in cards] == ["Exotic Orchard", "Chromatic Lantern", "Sol Ring", "Pillar of the Paruns"]
    lantern, ring = cards[1], cards[2]
    assert (lantern["uid"], lantern["t"], lantern["t_end"], lantern["found_by"], lantern["set"]) == ("t1", 1.0, 1.8, "título", "mtg-lan")
    assert (ring["uid"], ring["t"], ring["t_end"]) == ("02", 1.8, 2.2)  # a da imagem, que o título confirmou, fica com o resto
    assert (root / "crops/t1.jpg").exists()


def test_when_the_picture_got_both_wrong_the_card_takes_the_first_name(catalog, monkeypatch):
    from cardline import video

    con, root = catalog
    monkeypatch.setattr(titlename, "TRACE_RATE", 5.0)
    quad = [[0.1, 0.1], [0.9, 0.1], [0.9, 0.9], [0.1, 0.9]]
    wrong = card("01", 1.0, "orc-5", "Exotic Orchard", root) | {"t_end": 2.2, "inliers": 28, "best_quad": quad}
    cards = [wrong]
    monkeypatch.setattr(video, "read_frames", _frames(6))
    titles = iter(["Chromatic Lantern"] * 3 + ["Pillar of the Paruns"] * 3)
    monkeypatch.setattr(ocr, "read_band", lambda crop, band: next(titles, ""))
    assert titlename.split(con, cards, _Info(), root, progress, [], lambda code: True) == 1
    assert [(c["name"], c["t"], c["t_end"]) for c in cards] == [("Chromatic Lantern", 1.0, 1.6), ("Pillar of the Paruns", 1.6, 2.2)]
    assert cards[0]["renamed"]["from"] == "orc-5"


def test_strong_or_short_cards_are_not_read_along_but_holes_are(catalog, monkeypatch):
    from cardline import video

    con, root = catalog
    quad = [[0.1, 0.1], [0.9, 0.1], [0.9, 0.9], [0.1, 0.9]]
    cards = [card("01", 1.0, "orc-5", "Exotic Orchard", root) | {"t_end": 2.2, "inliers": 90, "best_quad": quad},
             card("02", 3.0, "sol-1", "Sol Ring", root) | {"t_end": 3.4, "inliers": 20, "best_quad": quad},
             card("03", 5.0, "pil-3", "Pillar of the Paruns", root) | {"t_end": 6.4, "inliers": 20, "best_quad": quad, "found_by": "título"}]
    read = []
    monkeypatch.setattr(video, "read_frames", lambda info, side, fps=None, start=None, duration=None: read.append(start) or iter([]))
    assert titlename.split(con, cards, _Info(), root, progress, [], lambda code: True) == 0 and read == [5.0]  # só o buraco
