import io

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from cardline import photo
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


def test_the_collection_signup_takes_a_photo_and_the_other_kinds_do_not(client, tmp_path):
    body = jpeg()
    r = client.post("/api/runs?filename=fichario.jpg&kind=abertura&partners=true", content=body)
    assert r.status_code == 400 and "Foto só no cadastro" in r.json()["detail"]
    assert client.post("/api/runs?filename=fichario.jpg&kind=lacrados", content=body).status_code == 400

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
