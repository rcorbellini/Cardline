import io

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from cardline import db, packs, photo
from cardline.config import Settings
from cardline.scan import _photo_events
from cardline.server import create_app


def jpeg(w: int = 300, h: int = 200, orientation: int | None = None, taken: str | None = None) -> bytes:
    """Uma foto de teste: a metade esquerda vermelha, para ver para que lado ela foi virada."""
    im = Image.new("RGB", (w, h), "blue")
    im.paste("red", (0, 0, w // 2, h))
    exif = Image.Exif()
    if orientation:
        exif[0x0112] = orientation
    if taken:
        exif.get_ifd(0x8769)[0x9003] = taken
    out = io.BytesIO()
    im.save(out, "JPEG", exif=exif)
    return out.getvalue()


def test_a_photo_is_turned_the_way_the_camera_showed_it(tmp_path):
    path = tmp_path / "foto.jpg"
    # orientação 6: o celular gravou deitado e pede para girar 90° no sentido horário
    path.write_bytes(jpeg(400, 200, orientation=6, taken="2026:10:14 21:30:05"))
    assert photo.is_photo(path)
    rgb, taken = photo.load(path, 100)
    assert rgb.shape == (200, 100, 3)  # em pé, com o lado menor reduzido a 100
    assert rgb[5, 50, 0] > 200 and rgb[-5, 50, 2] > 200  # o vermelho (a esquerda) foi para cima
    assert taken == "2026-10-14T21:30:05"
    assert photo.load(path, 4000)[0].shape == (400, 200, 3)  # nunca amplia

    video = tmp_path / "x.mp4"
    video.write_bytes(b"\x00" * 64)
    assert not photo.is_photo(video)


def card(card_id: int, x: float, y: float, inliers: int = 30) -> dict:
    quad = [[x, y], [x + 0.2, y], [x + 0.2, y + 0.3], [x, y + 0.3]]
    return {"card": card_id, "inliers": inliers, "quad": quad, "crop": b"", "sharpness": 1.0}


def test_each_card_in_a_photo_is_a_copy_in_reading_order():
    # uma página torta: a fileira de cima desce para a direita, e a carta 4 aparece duas vezes (dois bolsos)
    rec = {"i": 0, "grid": [card(3, 0.7, 0.08), card(4, 0.05, 0.6), card(1, 0.05, 0.02), card(2, 0.38, 0.05),
                            card(4, 0.38, 0.62), card(9, 0.7, 0.6, inliers=9)]}
    events = _photo_events(rec)
    # a carta 9 é fraca demais para uma foto (não há outros quadros para ela firmar)
    assert [ev["card"] for ev in events] == [1, 2, 3, 4, 4]
    assert all(ev["start"] == 0 and len(ev["frames"]) == 1 for ev in events)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-06"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-06"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    with TestClient(create_app(Settings(root=tmp_path))) as c:
        yield c


def booster_art(seed: int) -> np.ndarray:
    """Uma "arte" de booster de teste: formas coloridas espalhadas, que o SIFT reconhece."""
    rng = np.random.default_rng(seed)
    img = np.full((240, 140, 3), 235, np.uint8)
    for _ in range(60):
        color = tuple(int(c) for c in rng.integers(0, 255, 3))
        x, y, r = int(rng.integers(0, 140)), int(rng.integers(0, 240)), int(rng.integers(4, 18))
        if rng.random() < 0.5:
            cv2.circle(img, (x, y), r, color, -1)
        else:
            cv2.rectangle(img, (x, y), (x + r, y + 2 * r), color, -1)
    return img


def test_a_photo_finds_every_booster_even_two_of_the_same_set(tmp_path):
    arts = {"A": booster_art(1), "B": booster_art(2)}
    feats = []
    for code, art in arts.items():
        Image.fromarray(art).save(tmp_path / f"{code}.png")
        feats.append(packs._ref_features(tmp_path / f"{code}.png"))
    ref = packs._ref_index(list(arts), np.concatenate([f[0] for f in feats]), np.concatenate([f[1] for f in feats]),
                           [len(f[0]) for f in feats], [f[2] for f in feats])
    # a mesa: dois boosters do set A em cima, um do B embaixo, cada um de um tamanho
    table = np.full((1000, 800, 3), 150, np.uint8)
    for code, (x, y), k in (("B", (420, 560), 1.4), ("A", (440, 40), 1.5), ("A", (60, 60), 1.6)):
        art = cv2.resize(arts[code], None, fx=k, fy=k)
        table[y:y + art.shape[0], x:x + art.shape[1]] = art
    found = packs.photo_boosters(ref, table)
    assert [f["set"] for f in found] == ["A", "A", "B"]
    assert found[0]["quad"][0][0] < found[1]["quad"][0][0]  # na ordem de leitura: o da esquerda primeiro
    assert all(f["inliers"] >= packs.MIN_INLIERS for f in found)


def test_a_wide_kit_is_found_even_though_it_is_not_card_shaped(tmp_path):
    """O kit do Illumineer's Quest: Deep Trouble é mais largo que alto; a proporção vale em relação à foto oficial."""
    wide = cv2.resize(booster_art(9), (330, 240))
    path = tmp_path / "601.png"
    Image.fromarray(np.dstack([wide, np.full(wide.shape[:2], 255, np.uint8)])).save(path)
    refs = [{"product_id": 601, "set": "Q1", "name": "Kit largo", "path": path}]
    ref = packs.load_product_index(Settings(root=tmp_path), refs, "lorcana")
    table = np.full((900, 1000, 3), 150, np.uint8)
    kit = cv2.resize(wide, None, fx=1.6, fy=1.6)
    table[300:300 + kit.shape[0], 200:200 + kit.shape[1]] = kit
    found = packs.photo_products(ref, refs, table, boosters=[])
    assert len(found) == 1 and found[0]["candidates"][0]["set"] == "Q1"


def test_the_products_to_look_for_include_sets_that_only_have_a_kit(tmp_path, monkeypatch):
    settings = Settings(root=tmp_path)
    con = db.connect(settings.db_path)
    for code, group, icon, booster in (("1", 101, "data/cache/sets/1.png", 1), ("Q1", 102, None, 0), ("P1", None, None, 0)):
        db.upsert_set(con, {"code": code, "id": code, "name": code, "released_at": "2024-05-17", "booster": bool(booster)})
        con.execute("UPDATE sets SET tcg_group_id = ?, icon = ?, icon_source = ? WHERE code = ?",
                    (group, icon, "tcgplayer" if icon else None, code))
    con.commit()
    monkeypatch.setattr(packs.sealed, "products", lambda settings, con, code, stale_ok=False: [
        {"product_id": {"1": 1, "Q1": 2}[code], "name": f"Kit {code}"}, {"product_id": 9, "name": "Booster Pack"}])
    monkeypatch.setattr(packs.sealed, "image_file", lambda settings, product_id, width: tmp_path / f"{product_id}.webp")
    assert [(r["set"], r["product_id"]) for r in packs.product_refs(settings, con, "lorcana")] == [("1", 1), ("Q1", 2)]


def test_the_collection_signup_takes_a_photo_and_the_opening_does_not(client, tmp_path):
    body = jpeg()
    r = client.post("/api/runs?filename=fichario.jpg&kind=abertura&partners=true", content=body)
    assert r.status_code == 400 and "A abertura precisa do vídeo" in r.json()["detail"]

    r = client.post("/api/runs?filename=fichario.jpg&kind=cadastro", content=body)
    assert r.status_code == 201
    run = client.get(f"/api/runs/{r.json()['id']}").json()
    assert run["photo"] and run["video_name"] == "fichario.jpg"
    # a foto fica na pasta da pipeline com a extensão dela
    assert list((tmp_path / "runs").glob(f"u*/{run['id']}/fichario.jpg"))

    again = client.post("/api/runs?filename=outra.jpg&kind=cadastro", content=body)
    assert again.status_code == 409 and again.json()["detail"]["message"].startswith("Esta foto já foi processada")

    heic = client.post("/api/runs?filename=IMG_0001.HEIC&kind=cadastro", content=b"\x00" * 4096)
    assert heic.status_code == 400 and "JPEG" in heic.json()["detail"]
    assert list((tmp_path / "runs" / "_incoming").iterdir()) == []


def test_the_sealed_run_takes_a_photo_without_a_video_to_make(client, tmp_path):
    r = client.post("/api/runs?filename=boosters.jpg&kind=lacrados&overlay=true&narration=true&paid=60", content=jpeg(320, 480))
    assert r.status_code == 201
    run = client.get(f"/api/runs/{r.json()['id']}").json()
    assert run["photo"] and run["kind"] == "lacrados" and run["paid"] == 60
    assert not run["options"]["overlay"] and not run["options"]["narration"]  # sem vídeo, nada de vídeo com overlay
    assert "overlay" not in r.json()["prefs"]  # a foto não muda as opções de vídeo lembradas para o próximo envio


def test_a_sealed_photo_sends_other_products_to_check_and_skips_the_boosters(tmp_path):
    rgba = lambda art: np.dstack([art, np.full(art.shape[:2], 255, np.uint8)])  # noqa: E731
    refs = []
    for pid, seed in ((501, 7), (502, 8)):
        path = tmp_path / f"{pid}.png"
        Image.fromarray(rgba(booster_art(seed))).save(path)
        refs.append({"product_id": pid, "set": "9", "name": f"Kit {pid}", "path": path})
    ref = packs.load_product_index(Settings(root=tmp_path), refs, "lorcana")
    table = np.full((1000, 800, 3), 150, np.uint8)
    kit = cv2.resize(booster_art(7), None, fx=1.8, fy=1.8)
    table[500:500 + kit.shape[0], 300:300 + kit.shape[1]] = kit
    found = packs.photo_products(ref, refs, table, boosters=[])
    assert len(found) == 1 and found[0]["candidates"][0]["product_id"] == 501
    assert found[0]["quad"][0][1] > 0.45  # o recorte é da parte de baixo, onde o kit está
    # o mesmo lugar já reconhecido como booster fica tapado: nada para conferir
    box = [[300 / 800, 0.5], [552 / 800, 0.5], [552 / 800, 0.932], [300 / 800, 0.932]]
    assert packs.photo_products(ref, refs, table, boosters=[{"quad": box}]) == []
    assert packs.photo_products(ref, refs, np.full((600, 400, 3), 150, np.uint8), boosters=[]) == []


def test_the_choice_of_leaving_the_sound_out_is_remembered(client, tmp_path):
    import subprocess

    from cardline.video import ffmpeg_exe
    video = tmp_path / "abertura.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=64x64:rate=10:duration=1",
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    r = client.post("/api/runs?filename=abertura.mp4&kind=abertura&partners=true&mute=true", content=video.read_bytes())
    assert r.status_code == 201 and r.json()["prefs"]["mute"] is True
    assert client.get(f"/api/runs/{r.json()['id']}").json()["options"]["mute"] is True


def test_the_cadastro_signup_puts_the_cards_in_a_new_list_created_with_the_upload(client, tmp_path):
    ok = client.post("/api/runs?filename=a.jpg&kind=cadastro&new_list=Fichário&new_list_kind=colecao", content=jpeg(310, 200))
    assert ok.status_code == 201
    run = client.get(f"/api/runs/{ok.json()['id']}").json()
    assert len(run["options"]["lists"]) == 1
    made = client.get("/api/lists").json()["lists"]
    assert [(x["name"], x["kind"]) for x in made] == [("Fichário", "colecao")] and made[0]["id"] == run["options"]["lists"][0]
    # um vídeo repetido não deixa a lista nova sobrando
    again = client.post("/api/runs?filename=b.jpg&kind=cadastro&new_list=Outra", content=jpeg(310, 200))
    assert again.status_code == 409 and len(client.get("/api/lists").json()["lists"]) == 1
    # exclusiva fica sozinha, e a abertura não tem lista
    deck = client.post("/api/runs?filename=c.jpg&kind=cadastro&lists=%d&new_list=Deck&new_list_kind=deck" % made[0]["id"], content=jpeg(320, 200))
    assert deck.status_code == 400 and "exclusiva" in deck.json()["detail"]
    aber = client.post("/api/runs?filename=d.jpg&kind=abertura&new_list=X", content=jpeg(330, 200))
    assert aber.status_code == 400


def test_the_cadastro_outside_the_collection_is_chosen_on_upload_and_changed_later(client, tmp_path):
    """A ligação: a chave do envio chega às opções da pipeline, e a página muda depois (o registro fica para reprocessar)."""
    out = client.post("/api/runs?filename=a.jpg&kind=cadastro&collection=false", content=jpeg(311, 200))
    assert out.status_code == 201
    rid = out.json()["id"]
    assert client.get(f"/api/runs/{rid}").json()["options"]["collection"] is False
    con = db.connect(Settings(root=tmp_path).db_path)
    with con:
        con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (rid,))
    assert client.patch(f"/api/runs/{rid}", json={"collection": True}).status_code == 200
    assert "collection" not in client.get(f"/api/runs/{rid}").json()["options"]
    assert client.patch(f"/api/runs/{rid}", json={"collection": False}).status_code == 200
    assert client.get(f"/api/runs/{rid}").json()["options"]["collection"] is False
    usual = client.post("/api/runs?filename=b.jpg&kind=cadastro", content=jpeg(312, 200)).json()["id"]
    assert "collection" not in client.get(f"/api/runs/{usual}").json()["options"]  # o padrão: entra na coleção
    assert client.post("/api/runs?filename=c.jpg&kind=lacrados&collection=false", content=jpeg(313, 200)).status_code == 400
