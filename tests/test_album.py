"""O álbum: os bolsos vazios da página, achados pela grade das cartas firmes e olhados de perto."""
import json
from pathlib import Path

import cv2
import numpy as np

from cardline import album, ocr, scan
from cardline.config import Settings


def card_at(col: int, row: int, x0: float = 0.05, y0: float = 0.05, w: float = 0.25, h: float = 0.35, gap: float = 0.015) -> np.ndarray:
    """O contorno da carta no bolso (coluna, linha) de uma página, em fração do quadro."""
    x, y = x0 + col * (w + gap), y0 + row * (h + gap)
    return np.float32([[x, y], [x + w, y], [x + w, y + h], [x, y + h]])


def test_the_pocket_without_a_card_inside_the_page_is_found():
    page = [card_at(1, 0), card_at(0, 1), card_at(1, 1)]  # a de cima à esquerda não firmou (a holo da #16)
    holes = album.holes(page)
    assert len(holes) == 1 and np.abs(holes[0] - card_at(0, 0)).max() < 0.01


def test_the_pocket_in_the_middle_of_a_nine_pocket_page_is_found():
    page = [card_at(c, r) for r in range(3) for c in range(3) if (c, r) != (1, 1)]
    holes = album.holes(page)
    assert len(holes) == 1 and np.abs(holes[0] - card_at(1, 1)).max() < 0.01


def test_a_tilted_page_keeps_its_grid():
    angle = np.deg2rad(8)
    rot = np.float32([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    turn = lambda q: (q - 0.4) @ rot.T + 0.4  # noqa: E731
    holes = album.holes([turn(card_at(1, 0)), turn(card_at(0, 1)), turn(card_at(1, 1))])
    assert len(holes) == 1 and np.abs(holes[0] - turn(card_at(0, 0))).max() < 0.01


def test_no_guess_beyond_the_cards_or_without_a_grid():
    assert album.holes([card_at(0, 0), card_at(1, 0), card_at(2, 0)]) == []  # a fileira completa: a borda não se adivinha
    assert album.holes([card_at(0, 0), card_at(1, 1)]) == []  # poucas cartas
    scattered = [card_at(0, 0), card_at(1, 0) + np.float32([0.1, 0.0]), card_at(0, 1) + np.float32([0.0, 0.12])]
    assert album.holes(scattered) == []  # cartas espalhadas, fora de uma grade


def test_the_name_is_read_without_the_stage_words(monkeypatch):
    names = {"blastoise": "Blastoise", "blastoiseex": "Blastoise ex", "wartortle": "Wartortle"}
    monkeypatch.setattr(ocr, "read_band", lambda crop, band: "ESTAGIO2 Blastoise ex PS 330")
    assert album.read_name(np.zeros((10, 10, 3), np.uint8), (0, 1, 0, 1), names)[0] == "Blastoise ex"
    monkeypatch.setattr(ocr, "read_band", lambda crop, band: "Evolui de Wartortle")
    assert album.read_name(np.zeros((10, 10, 3), np.uint8), (0, 1, 0, 1), names)[0] == "Wartortle"
    monkeypatch.setattr(ocr, "read_band", lambda crop, band: "PS 330")
    assert album.read_name(np.zeros((10, 10, 3), np.uint8), (0, 1, 0, 1), names) is None


def test_the_pocket_card_needs_points_and_room_over_other_names():
    name = {"a1": "Blastoise ex", "a2": "Blastoise ex", "b": "Blastoise"}.get
    assert album.decide([(233, "a1"), (40, "b")], name) == ("a1", 233)
    assert album.decide([(100, "a1"), (98, "a2"), (40, "b")], name) == ("a1", 100)  # a outra impressão do mesmo nome pode empatar
    assert album.decide([(30, "a1"), (28, "b")], name) is None  # outro nome perto demais
    assert album.decide([(20, "a1")], name) is None  # poucos pontos
    assert album.decide([], name) is None
    # o nome lido é o de uma carta, e a candidata é de outro nome (lido "Blastoise", casou a "Blastoise ex"): só com folga
    assert album.decide([(35, "a1")], name, read="Blastoise") is None
    assert album.decide([(album.OTHER_NAME_MIN, "a1")], name, read="Blastoise") == ("a1", album.OTHER_NAME_MIN)
    assert album.decide([(30, "a1")], name, read="Blastoise ex") == ("a1", 30)  # o mesmo nome: o mínimo de sempre


def test_the_picture_comparison_tells_the_card_apart():
    rng = np.random.default_rng(3)
    art = cv2.GaussianBlur(rng.integers(0, 256, (700, 500), dtype=np.uint8), (0, 0), 2)
    other = cv2.GaussianBlur(rng.integers(0, 256, (700, 500), dtype=np.uint8), (0, 0), 2)
    seen = cv2.warpPerspective(art, cv2.getPerspectiveTransform(np.float32([[0, 0], [500, 0], [500, 700], [0, 700]]),
                                                                np.float32([[12, 8], [490, 0], [500, 690], [0, 700]])), (500, 700))
    scores = album.verify(seen, [("other", other), ("art", art)])
    assert scores[0][1] == "art" and scores[0][0] >= album.VERIFY_MIN and scores[1][0] < album.VERIFY_MIN


def test_the_album_scan_writes_the_card_of_the_pocket(tmp_path, monkeypatch):
    """A ligação: o que os bolsos acharam entra na lista, no lugar dele no vídeo, como as cartas dos buracos."""
    from cardline import db

    settings = Settings(root=tmp_path)
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    con = db.connect(settings.db_path)
    db.upsert_card_rows(con, [{"id": "pkm-sv07-030", "game": "pokemon", "set_code": "pkm-sv07", "number": "030", "name": "Blastoise ex",
                               "rarity": "Double rare"}], "2026-10-22T00:00:00")
    con.commit()
    (tmp_path / "crops").mkdir()
    jpg = cv2.imencode(".jpg", np.zeros((20, 14, 3), np.uint8))[1]
    asked = {}

    def inspect(*args, **kwargs):
        asked["known"] = args[7]
        return [{"card_id": "pkm-sv07-030", "points": 233, "start": 37, "end": 40, "best": 39, "crop": jpg,
                 "quad": card_at(0, 0).tolist(), "by": "bolso"}]

    monkeypatch.setattr(album, "inspect", inspect)
    s = scan.Scan(settings, Path("."), tmp_path, lambda *a: None, "cadastro", "pokemon", "fichario", fps=10.0)
    s.con = con
    s.cards = [{"uid": "01", "t": 0.0, "t_end": 1.5, "name": "Marill", "slot": 1}, {"uid": "02", "t": 5.0, "t_end": 6.0, "name": "Lapras", "slot": 2}]
    scan._pockets(s)
    assert asked["known"] == {"Marill", "Lapras"}
    assert [c["uid"] for c in s.cards] == ["01", "b1", "02"] and [c["slot"] for c in s.cards] == [1, 2, 3]
    pocket = s.cards[1]
    assert (pocket["card_id"], pocket["found_by"], pocket["t"], pocket["t_end"], pocket["inliers"]) == ("pkm-sv07-030", "bolso", 3.7, 4.0, 233)
    assert pocket["best_t"] == 3.9 and pocket["best_quad"] == card_at(0, 0).tolist()
    assert (tmp_path / pocket["crop"]).exists()
    steps = scan.steps_for(settings, "pokemon", "cadastro", "fichario")
    assert "os bolsos vazios do álbum" in steps and "os bolsos vazios do álbum" not in scan.steps_for(settings, "magic", "cadastro", "pilha")


def album_video(tmp_path, with_image: bool = True):
    """Uma página de 4 bolsos em vídeo: três cartas firmes (os registros) e a quarta, "Hidden Card", que o índice não firmou, no
    bolso de cima à esquerda; a imagem oficial dela no cache só com `with_image`. Devolve (settings, con, info, records, bolsos)."""
    import subprocess

    from PIL import Image

    from cardline import db
    from cardline.index import image_path
    from cardline.video import ffmpeg_exe, probe

    settings = Settings(root=tmp_path)
    rng = np.random.default_rng(11)

    def art() -> np.ndarray:
        a = np.full((700, 500, 3), 128, np.uint8)
        for _ in range(160):
            x, y = int(rng.integers(0, 460)), int(rng.integers(0, 660))
            cv2.rectangle(a, (x, y), (x + int(rng.integers(8, 60)), y + int(rng.integers(8, 60))), [int(v) for v in rng.integers(0, 256, 3)], -1)
        return a

    hidden, others = art(), [art() for _ in range(3)]
    if with_image:
        path = image_path(settings, "pkm-hid", "pkm-hid-1")
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(hidden).save(path)
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    con = db.connect(settings.db_path)
    db.upsert_card_rows(con, [{"id": "pkm-hid-1", "game": "pokemon", "set_code": "pkm-hid", "number": "1", "name": "Hidden Card",
                               "rarity": "Rare"}], "2026-10-22T00:00:00")
    con.commit()
    W, H = 1100, 1400
    spots = [card_at(c, r, x0=0.05, y0=0.05, w=0.42, h=0.42, gap=0.03) for r in range(2) for c in range(2)]
    frames = tmp_path / "frames"
    frames.mkdir()
    for k in range(12):
        canvas = np.full((H, W, 3), 30, np.uint8)
        for quad, img in zip(spots, [hidden, *others]):
            x0, y0 = int(quad[0][0] * W), int(quad[0][1] * H)
            x1, y1 = int(quad[2][0] * W), int(quad[2][1] * H)
            canvas[y0:y1, x0:x1] = cv2.resize(img, (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
        Image.fromarray(canvas).save(frames / f"{k:03d}.png")
    video = tmp_path / "album.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-framerate", "10", "-i", str(frames / "%03d.png"), "-crf", "10",
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    records = [{"i": k, "grid": [{"card": n, "inliers": 40, "quad": q.tolist()} for n, q in enumerate(spots[1:])]} for k in range(12)]
    return settings, con, probe(video), records, spots


def test_the_pocket_card_is_found_in_the_video_and_only_when_it_is_new(tmp_path, monkeypatch):
    """De ponta a ponta no vídeo: três cartas firmes numa página de 4 bolsos e a quarta, que o índice não firmou, num bolso. O
    título lido traz a candidata e a imagem oficial confirma. Com a casa na página, o bolso é a cópia: a mesma carta achada em
    outro bolso entra de novo (a segunda Moana ao lado da primeira, na #126)."""
    settings, con, info, records, spots = album_video(tmp_path)
    monkeypatch.setattr(ocr, "read_band", lambda crop, band: "BASICO Hidden Card PS 60")
    found = album.inspect(settings, con, info, records, 10.0, "pokemon", ["pkm-hid"], set(), 1100, 12, lambda *a: None)
    assert [f["card_id"] for f in found] == ["pkm-hid-1"] and found[0]["points"] >= album.VERIFY_MIN
    assert found[0]["by"] == "bolso" and np.abs(np.float32(found[0]["quad"]) - spots[0]).max() < 0.02
    again = album.inspect(settings, con, info, records, 10.0, "pokemon", ["pkm-hid"], {"Hidden Card"}, 1100, 12, lambda *a: None)
    assert [f["card_id"] for f in again] == ["pkm-hid-1"]
    assert album.inspect(settings, con, info, records, 10.0, "lorcana", ["pkm-hid"], set(), 1100, 12, lambda *a: None) == []  # nenhuma carta do jogo


def test_the_pocket_with_a_new_card_that_does_not_confirm_goes_to_review(tmp_path, monkeypatch):
    """O bolso com carta nova que a imagem oficial não confirma (aqui, o set dela não tem imagem) vira um item para conferir, com
    o nome lido como sugestão, em vez de sumir; as vistas do bolso nos quadros do vídeo são um item só. O bolso em que uma carta
    firmou num quadro da página não vira item."""
    settings, con, info, records, spots = album_video(tmp_path, with_image=False)
    monkeypatch.setattr(ocr, "read_band", lambda crop, band: "BASICO Hidden Card PS 60")
    found = album.inspect(settings, con, info, records, 10.0, "pokemon", ["pkm-hid"], set(), 1100, 12, lambda *a: None)
    assert len(found) == 1 and "card_id" not in found[0]
    assert found[0]["suggestions"] == [{"card_id": "pkm-hid-1", "by": "título"}] and found[0]["by"] == "bolso"
    assert (found[0]["start"], found[0]["end"]) == (0, 9) and np.abs(np.float32(found[0]["quad"]) - spots[0]).max() < 0.02
    firm_later = [*records[:11], {"i": 11, "grid": records[11]["grid"] + [{"card": 9, "inliers": 40, "quad": spots[0].tolist()}]}]
    assert album.inspect(settings, con, info, firm_later, 10.0, "pokemon", ["pkm-hid"], set(), 1100, 12, lambda *a: None) == []
    # a página virou: na seguinte, outras cartas, uma delas no lugar do bolso; o bolso da página de antes continua
    turned = records + [{"i": i, "grid": [{"card": 5 + n, "inliers": 40, "quad": q.tolist()} for n, q in enumerate(spots)]} for i in range(12, 20)]
    got = album.inspect(settings, con, info, turned, 10.0, "pokemon", ["pkm-hid"], set(), 1100, 12, lambda *a: None)
    assert [f["suggestions"] for f in got] == [[{"card_id": "pkm-hid-1", "by": "título"}]]


def test_the_views_of_one_pocket_make_one_item():
    a, b = card_at(0, 0), card_at(1, 0)
    views = [{"i": 0, "quad": a, "name": None}, {"i": 3, "quad": a, "name": "X"}, {"i": 3, "quad": b, "name": None},
             {"i": 6, "quad": a, "name": None}, {"i": 9, "quad": a, "name": "Y"}, {"i": 40, "quad": a, "name": "X"}]
    groups = [[(v["i"], v["name"]) for v in g] for g in album.group_views(views)]
    # a outra posição é outro bolso; o outro nome no mesmo lugar é outra carta (a página virou); longe demais, outra vista
    assert groups == [[(0, None), (3, "X"), (6, None)], [(3, None)], [(9, "Y")], [(40, "X")]]


def test_the_suggestions_put_the_name_read_on_the_title_first():
    prints = {"New Card": ["c-scan", "c-other"], "Seen": ["s-1"]}
    names = {"c-scan": "New Card", "c-other": "New Card", "s-1": "Seen", "w-1": "Weak One", "w-2": "Weak Two"}
    group = [{"name": "New Card", "scores": [(12, "c-other"), (3, "c-scan")], "light": {"w-1": 9}},
             {"name": None, "scores": [], "light": {"w-2": 15, "c-scan": 10}}]
    got = album.suggest(group, lambda n: prints.get(n, []), names.get)
    # o nome lido, na impressão que a imagem mais casou; depois as vistas de leve, um nome uma vez
    assert got == [{"card_id": "c-other", "by": "título"}, {"card_id": "w-2", "by": "imagem"}, {"card_id": "w-1", "by": "imagem"}]
    assert album.suggest([{"name": "New Card", "scores": [], "light": {}}], lambda n: prints.get(n, []), names.get) == [
        {"card_id": "c-scan", "by": "título"}]  # sem comparação: a impressão de um set do scan, a primeira


def test_the_album_scan_sends_the_pocket_it_could_not_tell_to_review(tmp_path, monkeypatch):
    """A ligação: o bolso que o álbum não identificou chega à lista do que conferir, com as sugestões, e o pedaço fraco no lugar
    dele não vira um segundo item; o pedaço fraco em outro lugar continua."""
    from types import SimpleNamespace

    from cardline import db

    settings = Settings(root=tmp_path)
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    con = db.connect(settings.db_path)
    (tmp_path / "crops").mkdir()
    jpg = cv2.imencode(".jpg", np.zeros((20, 14, 3), np.uint8))[1]
    monkeypatch.setattr(album, "inspect", lambda *a, **k: [{"suggestions": [{"card_id": "pkm-x-2", "by": "título"}], "start": 20,
                                                            "end": 29, "best": 25, "crop": jpg, "quad": card_at(0, 0).tolist(), "by": "bolso"}])
    s = scan.Scan(settings, Path("."), tmp_path, lambda *a: None, "cadastro", "pokemon", "fichario", fps=10.0)
    s.con, s.grid = con, True
    s.ref, s.base = SimpleNamespace(card_ids=["pkm-x-7", "pkm-x-8"]), {"pkm-x-7": 0, "pkm-x-8": 1}
    weak = lambda card, i, quad: {"card": card, "frames": [{"i": i, "crop": jpg, "sharpness": 1.0,  # noqa: E731
                                                            "matches": [{"card": card, "inliers": 9, "quad": quad.tolist()}]}]}
    s.weak_events = [weak(0, 24, card_at(0, 0)), weak(1, 24, card_at(1, 1))]
    scan._pockets(s)
    scan._unsure_stage(s)
    assert [(u["reason"], u["candidates"]) for u in s.unsure] == [("unknown", [{"card_id": "pkm-x-2", "by": "título"}]),
                                                                    ("weak", [{"card_id": "pkm-x-8", "inliers": 9}])]
    assert s.unsure[0]["t"] == 2.0 and s.unsure[0]["t_end"] == 2.9 and (tmp_path / s.unsure[0]["crop"]).exists()


def page_records(pages: list[tuple[int, int, list]], firm: int = 40) -> list[dict]:
    """Registros de um vídeo de álbum: cada página (primeiro quadro, último quadro, contornos das cartas firmes nela)."""
    out = []
    for a, b, quads in pages:
        out += [{"i": i, "grid": [{"card": n, "inliers": firm, "quad": q.tolist()} for n, q in enumerate(quads)]} for i in range(a, b + 1)]
    return sorted(out, key=lambda r: r["i"])


def test_the_pages_are_the_stretches_with_firm_cards_between_the_turns():
    full = [card_at(c, r) for r in range(2) for c in range(2)]
    records = page_records([(0, 9, full), (16, 30, full)])
    records.insert(12, {"i": 12, "grid": [{"card": 0, "inliers": 40, "quad": full[0].tolist()}]})  # uma carta só: não é página
    records = [r for r in records if r["i"] != 20]  # um quadro tremido no meio da página não a parte em duas
    assert album.page_views(records, 12) == [(0, 9), (16, 30)]
    # a virada sem quadro vazio: as cartas mudam todas (outra página); o relance de três quadros não conta como página
    other = [{"i": i, "grid": [{"card": 10 + n, "inliers": 40, "quad": q.tolist()} for n, q in enumerate(full)]} for i in range(31, 46)]
    glimpse = [{"i": i, "grid": [{"card": 20 + n, "inliers": 40, "quad": q.tolist()} for n, q in enumerate(full)]} for i in range(46, 49)]
    assert album.page_views(records + other + glimpse, 12) == [(0, 9), (16, 30), (31, 45)]


def test_the_album_count_finds_the_page_with_a_pocket_without_a_card():
    """A conta das páginas: o álbum de 4 bolsos, três páginas; na segunda falta uma carta (o bolso de baixo à direita) e na
    terceira a carta que falta foi para conferir (o bolso olhado de perto). A carta vista de relance na virada fica de fora, e a
    que firmou em duas páginas seguidas (o evento longo) conta na página em que está."""
    full = [card_at(c, r) for r in range(2) for c in range(2)]
    records = page_records([(0, 9, full), (16, 30, full[:3]), (40, 50, full[:3])])
    cards = [{"t": 0.0, "t_end": 5.0, "quad": full[0].tolist()}, {"t": 1.2, "t_end": 1.2, "quad": full[3].tolist()}]
    unsure = [{"t": 4.2, "t_end": 4.9, "quad": full[3].tolist()}]
    got = album.page_summary(records, 12, 10.0, cards, unsure)
    assert got == {"pages": 3, "layout": [2, 2], "pockets": 4, "blank": 1, "short_pages": [{"t": 1.6, "t_end": 3.1, "missing": 1}]}
    assert album.page_summary(page_records([(0, 9, full[:2])]), 12, 10.0, [], []) is None  # sem grade (duas cartas), sem conta


def test_the_album_scan_writes_the_page_count(tmp_path):
    """A ligação: o scan.json do fichário leva a conta das páginas; o da pilha, não."""
    from types import SimpleNamespace

    settings = Settings(root=tmp_path)
    full = [card_at(c, r) for r in range(2) for c in range(2)]
    for mode, expected in (("fichario", True), ("pilha", False)):
        s = scan.Scan(settings, tmp_path / "v.mp4", tmp_path, lambda *a: None, "cadastro", "pokemon", mode, fps=10.0)
        s.grid, s.records = True, page_records([(0, 9, full)])
        s.cards = [{"uid": "01", "card_id": "c3", "t": 0.0, "t_end": 0.9, "best_t": 0.5, "best_quad": full[3].tolist()}]
        s.info = SimpleNamespace(creation_time=None, duration=1.0, width=1080, height=1920)
        s.ref, s.base = SimpleNamespace(card_ids=["c0", "c1", "c2", "c3"]), {"c0": 0, "c1": 1, "c2": 2, "c3": 3}
        (tmp_path / "v.mp4").write_bytes(b"x")
        for r in s.records:
            r["matches"] = []
        scan._write(s)
        written = json.loads((tmp_path / "scan.json").read_text())
        assert ("album" in written) is expected
        if expected:
            assert written["album"] == {"pages": 1, "layout": [2, 2], "pockets": 4, "blank": 0, "short_pages": [], "sides": ["R"]}
            assert (written["cards"][0]["page"], written["cards"][0]["pocket"]) == (1, [2, 2])  # o fichário virtual
        else:
            assert "pocket" not in written["cards"][0]


def test_each_copy_gets_its_page_and_pocket():
    """O fichário virtual: a câmera mostra a página 3 × 3 em dois pedaços (as duas colunas da esquerda, depois as duas da
    direita, que no quadro ficam onde as outras estavam); os pedaços se alinham pela coluna do meio, que os dois mostram. Na
    segunda página, a coluna da esquerda está vazia: a página fica onde os bolsos dela cabem no quadro."""
    at = lambda c, r: card_at(c, r, w=0.3, h=0.3)  # noqa: E731
    left = [{"card": 3 * r + c, "inliers": 40, "quad": at(c, r).tolist()} for r in range(3) for c in range(2)]
    right = [{"card": 3 * r + c + 1, "inliers": 40, "quad": at(c, r).tolist()} for r in range(3) for c in range(2)]
    second = [{"card": 20 + r, "inliers": 40, "quad": at(c, r).tolist()} for r in range(3) for c in (1, 2) if (c, r) != (2, 2)]
    records = ([{"i": i, "grid": left} for i in range(0, 10)] + [{"i": i, "grid": right} for i in range(10, 20)]
               + [{"i": i, "grid": second} for i in range(40, 50)])
    item = lambda card, t, quad: {"card_id": card, "t": t, "t_end": t, "best_t": t, "best_quad": quad.tolist()}  # noqa: E731
    cards = [item(0, 0.2, at(0, 0)), item(8, 1.5, at(1, 2)), item(5, 1.2, at(1, 1)), item(21, 4.3, at(1, 1))]
    unsure = [{"t": 4.5, "best_t": 4.5, "best_quad": at(2, 2).tolist()},  # a carta fraca no bolso que faltava
              {"t": 3.0}]  # sem contorno: só a página
    album.places(records, 12, 10.0, cards + unsure)
    assert [(c["page"], c["pocket"]) for c in cards + unsure] == [(1, [1, 1]), (1, [3, 3]), (1, [2, 3]), (2, [2, 2]), (2, [3, 3]),
                                                                    (None, None)]


def test_two_equal_cards_side_by_side_make_a_page():
    """Duas cópias da mesma carta lado a lado são duas cartas firmes: a página que só mostra elas conta (as Moana da #126)."""
    twins = [{"card": 7, "inliers": 40, "quad": card_at(c, 0).tolist()} for c in range(2)]
    records = [{"i": i, "grid": twins} for i in range(10)]
    assert album.page_views(records, 12) == [(0, 9)]
    copies = [{"card_id": 7, "t": 0.0, "t_end": 0.9, "best_t": 0.5, "best_quad": card_at(c, 0).tolist()} for c in (1, 0)]
    album.places(records, 12, 10.0, copies)
    assert [c["pocket"] for c in copies] == [[1, 2], [1, 1]]


def test_with_the_page_size_the_pockets_of_the_border_are_looked_at_too():
    """A coluna da esquerda inteira apagada pelo reflexo (a Ariel e o Magic Broom da #126): sem o tamanho da página, a borda não
    se adivinha; com a página 3 × 3, os bolsos que faltam para completar a grade entram."""
    page = [card_at(c, r) for r in range(3) for c in (1, 2)]
    assert album.holes(page) == []
    holes = album.holes(page, (3, 3))
    left = [h for h in holes if all(np.abs(h - card_at(0, r)).max() < 0.01 for r in [round((h[0][1] - 0.05) / 0.365)])]
    assert len(left) == 3  # a coluna da esquerda (e a da direita de fora, que cai fora do quadro e o `inside` corta)
    assert len(album.holes([card_at(c, r) for r in range(3) for c in range(3)], (3, 3))) == 0


def test_a_folded_match_is_not_a_card():
    """A homografia que "dobra" a imagem oficial (espelhada, ou encolhida num canto) não conta pontos: é a moldura, igual em
    todas as cartas do Lorcana, casando com a carta apagada pelo reflexo."""
    w, h = 500, 700
    straight = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), np.float32([[20, 30], [480, 30], [480, 670], [20, 670]]))
    mirrored = np.float64([[-1.32, -0.1, 328.1], [-2.88, -0.21, 713.5], [0, 0, 1]])  # a Ham Hands da #126
    small = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), np.float32([[0, 0], [100, 0], [100, 140], [0, 140]]))
    assert album._sane(straight, w, h) and not album._sane(mirrored, w, h) and not album._sane(small, w, h)


def test_in_lorcana_another_version_is_another_card():
    """No Lorcana, a outra versão do mesmo nome é outra carta: a mais casada precisa de folga sobre ela (no Magic, a outra
    impressão do mesmo nome pode empatar, e o rodapé escolhe)."""
    name = {"au": "Wreck-It Ralph", "hh": "Wreck-It Ralph"}.get
    version = {"au": ("Wreck-It Ralph", "Admiral Underpants"), "hh": ("Wreck-It Ralph", "Ham Hands")}.get
    assert album.decide([(60, "au"), (55, "hh")], name) == ("au", 60)
    assert album.decide([(60, "au"), (55, "hh")], name, twin=version) is None
    assert album.decide([(60, "au"), (20, "hh")], name, twin=version) == ("au", 60)


def drift_records(steps: list[tuple[int, float]]) -> list[dict]:
    """Um vídeo de fichário: cada página (quantos quadros, o quanto as cartas andam por quadro na passagem para a seguinte).
    As cartas de cada página são outras; a página fica parada no meio e anda nos últimos e nos primeiros quadros."""
    out, i = [], 0
    for k, (n, drift) in enumerate(steps):
        before = steps[k - 1][1] if k else 0.0
        for j in range(n):
            dx = (j - 2) * before if j < 3 else (j - n + 3) * drift if j >= n - 3 else 0.0
            out.append({"i": i, "grid": [{"card": 10 * k + c, "inliers": 40, "quad": (card_at(c, 0) + np.float32([dx, 0])).tolist()}
                                         for c in range(3)]})
            i += 1
        i += 6  # a virada (ou a passagem borrada): quadros sem carta firme
    return out


def test_the_side_of_each_page_comes_from_how_the_cards_move_between_pages():
    """O lado da página no fichário aberto: virar a folha deixa a câmera do mesmo lado (as cartas quase não andam); passar para a
    página do lado anda as cartas (para a esquerda quando a câmera vai para a direita). O zigue-zague da #126: a primeira da
    direita, vira a folha (direita de novo), passa para a esquerda, vira (esquerda), passa para a direita."""
    records = drift_records([(20, 0.0), (20, 0.05), (20, 0.0), (20, -0.05), (20, 0.0)])
    assert album.sides(records, 12) == ["R", "R", "L", "L", "R"]
    # quem filma sempre da esquerda para a direita: passa para a direita, vira a folha e volta a câmera para a esquerda, passa
    records = drift_records([(20, -0.05), (20, 0.05), (20, -0.05), (20, 0.0)])
    assert album.sides(records, 12) == ["L", "R", "L", "R"]


def test_a_page_of_equal_copies_keeps_its_columns_while_the_camera_pans():
    """A página só de cópias iguais (a fileira das três Aurora, na #124): num quadro, uma Aurora e a carta única de baixo; nos
    seguintes, duas Aurora (a da direita primeiro) e a de baixo apagada. O voto pela carta em comum empata, e a Aurora nova caía
    no bolso da outra: a página ganhava uma coluna a mais. O quadro vizinho desempata: de um quadro para o seguinte a carta anda
    bem menos que meio bolso."""
    at = lambda c, r, pan=0.0: (card_at(c, r, w=0.3, h=0.3) - np.float32([pan, 0])).tolist()  # noqa: E731
    records = [{"i": i, "grid": [{"card": 1, "inliers": 40, "quad": at(0, 0)}, {"card": 2, "inliers": 40, "quad": at(0, 1)}]}
               for i in range(5)]
    records += [{"i": i, "grid": [{"card": 1, "inliers": 40, "quad": at(1, 0, 0.004 * (i - 4))},
                                  {"card": 1, "inliers": 40, "quad": at(0, 0, 0.004 * (i - 4))}]} for i in range(5, 12)]
    _, _, cells_of = album.page_grid(records, 12)
    assert sorted(cells_of[0]) == [(0, 0), (0, 1), (1, 0)]
