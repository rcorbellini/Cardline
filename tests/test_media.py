import io
import sqlite3
import subprocess

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from cardline import accounts, auth, collection, db, media
from cardline.config import Settings
from cardline.server import create_app
from cardline.video import ffmpeg_exe, probe

pytestmark = pytest.mark.contas


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


@pytest.fixture
def people(settings):
    """O dono (perfil privado, com uma Elsa), a amiga (com quem ele compartilha) e uma terceira conta."""
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    friend = auth.upsert_user(con, "amiga@teste.dev", "Amiga Souza")
    third = auth.upsert_user(con, "outra@teste.dev", "Outra Lima")
    for u in (boss, friend, third):
        auth.set_profile(con, u.id, public=False)
    with con:
        con.execute("INSERT INTO cards(id, set_code, number, name, rarity, usd, usd_foil) VALUES ('crd_1', '1', '1', 'Elsa', 'Rare', 10, 30)")
    auth.share(con, boss.id, "amiga@teste.dev")
    copy = collection.add_copies(con, boss.id, "crd_1", False, None, 1)[0]
    return con, boss, friend, third, copy


def photo_with_gps() -> bytes:
    """Uma foto deitada (o EXIF manda girar) e com a posição GPS, como sai do celular."""
    img = Image.new("RGB", (300, 200), (200, 30, 30))
    img.paste((30, 30, 200), (0, 0, 150, 200))  # a metade esquerda azul
    exif = Image.Exif()
    exif[0x0112] = 6  # girar 90° no sentido horário
    exif[0x8825] = {1: "S", 2: (23.0, 33.0, 0.0)}  # GPS
    buf = io.BytesIO()
    img.save(buf, "JPEG", exif=exif)
    return buf.getvalue()


def clip_with_sound(tmp_path) -> bytes:
    out = tmp_path / "clipe.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=30:duration=2",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=2", "-pix_fmt", "yuv420p", "-shortest", str(out)], check=True)
    return out.read_bytes()


def send(client, copy_id: int, data: bytes, name: str, role: str | None = None):
    up = client.post("/api/uploads", json={"filename": name, "size": len(data)}).json()["id"]
    client.put(f"/api/uploads/{up}?offset=0", content=data)
    return client.post(f"/api/collection/{copy_id}/media", json={"upload": up, "role": role})


def test_photos_and_clips_of_a_copy_leave_without_location_or_sound_and_only_who_sees_the_collection_opens_them(settings, people, tmp_path):
    con, boss, friend, third, copy = people
    with TestClient(create_app(settings)) as client:
        def as_(user):
            client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))

        as_(boss)
        r = send(client, copy, photo_with_gps(), "IMG_0001.jpg", "frente")
        assert r.status_code == 201
        shot = r.json()
        assert (shot["kind"], shot["role"], shot["source"], shot["w"], shot["h"]) == ("photo", "frente", "envio", 200, 300)
        saved = Image.open(media.media_dir(settings) / shot["url"].split("/")[-1])
        # em pé, como foi tirada (a metade azul foi para cima), e sem o EXIF: a posição GPS não fica no cardline
        assert saved.size == (200, 300) and saved.getpixel((100, 20))[2] > 150 and not saved.getexif()
        clip = send(client, copy, clip_with_sound(tmp_path), "VID.mov", "reflexo").json()
        assert clip["kind"] == "clip" and 1.5 < clip["duration"] <= 2.1
        info = probe(media.media_dir(settings) / clip["url"].split("/")[-1])
        assert not info.has_audio and info.width == 320  # o som não vai junto
        assert client.get(clip["poster"]).status_code == 200
        # nada que não seja foto ou vídeo, e só no exemplar de quem envia
        assert send(client, copy, b"isto nao e midia", "nota.txt").status_code == 400
        assert send(client, copy, photo_with_gps(), "x.jpg", "lado").status_code == 400
        assert not [p for p in media.media_dir(settings).iterdir() if p.stat().st_size == 0]

        # a coleção traz a mídia de cada exemplar; a capa começa vazia (vale o recorte do scan ou a primeira)
        copies = client.get("/api/collection").json()["owned"][0]["copies"]
        assert [m["id"] for m in copies[0]["media"]] == [shot["id"], clip["id"]]
        assert client.put(f"/api/collection/{copy}/cover", json={"media": clip["id"]}).status_code == 200
        copies = client.get("/api/collection").json()["owned"][0]["copies"]
        assert [m["cover"] for m in copies[0]["media"]] == [False, True]
        client.put(f"/api/collection/{copy}/cover", json={"media": None})
        assert not any(m["cover"] for m in client.get("/api/collection").json()["owned"][0]["copies"][0]["media"])

        # a amiga, com quem ele compartilha, vê; a terceira conta e quem não entrou, não (nem a mídia existe para elas)
        as_(friend)
        seen = client.get(shot["url"])
        # o Cloudflare está na frente: a mídia de um exemplar nunca fica num cache compartilhado
        assert seen.status_code == 200 and seen.headers["cache-control"].startswith("private")
        assert client.post(f"/api/collection/{copy}/cover", json={"media": shot["id"]}).status_code in (404, 405)
        assert client.delete(f"/api/media/{shot['id']}").status_code == 404
        as_(third)
        assert client.get(shot["url"]).status_code == 404
        client.cookies.clear()
        assert client.get(shot["url"]).status_code == 404

        # remover a foto apaga o arquivo; remover o exemplar leva o resto
        as_(boss)
        assert client.delete(f"/api/media/{shot['id']}").status_code == 200
        assert client.get(shot["url"]).status_code == 404
        assert not (media.media_dir(settings) / shot["url"].split("/")[-1]).exists()
        client.delete(f"/api/collection/{copy}")
        assert list(media.media_dir(settings).iterdir()) == []


def test_the_media_goes_with_the_copy_in_a_trade_and_leaves_with_the_account(settings, people):
    con, boss, friend, third, copy = people
    with TestClient(create_app(settings)) as client:
        def as_(user):
            client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))

        as_(boss)
        shot = send(client, copy, photo_with_gps(), "a.jpg").json()
        as_(friend)
        auth.set_profile(con, friend.id, public=True)
        trade = client.post("/api/trades/items", json={"owner": boss.id, "card": "crd_1", "share": True}).json()["trade"]
        version = client.get(f"/api/trades/{trade}").json()["version"]
        client.post(f"/api/trades/{trade}/agree", json={"version": version})
        as_(boss)
        assert client.post(f"/api/trades/{trade}/agree", json={"version": version}).json() == {"done": True}
        # a foto agora é do exemplar na coleção da amiga, no mesmo arquivo
        as_(friend)
        mine = client.get("/api/collection").json()["owned"][0]["copies"][0]
        assert [m["id"] for m in mine["media"]] == [shot["id"]]
        assert client.get(shot["url"]).status_code == 200
    # a conta dela sai, e a foto também (o arquivo, não só a linha)
    accounts.delete(settings, con, friend.id)
    media.purge(settings, con)
    assert con.execute("SELECT COUNT(*) FROM copy_media").fetchone()[0] == 0
    assert list(media.media_dir(settings).iterdir()) == []


def test_old_database_gets_the_media_of_the_copies(tmp_path):
    path = tmp_path / "antigo.db"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE collection (id INTEGER PRIMARY KEY AUTOINCREMENT, card_id TEXT NOT NULL, foil INTEGER NOT NULL DEFAULT 0,"
                " run_id INTEGER, added_at TEXT NOT NULL, user_id INTEGER, scan_uid TEXT, crop TEXT, condition TEXT, condition_by TEXT)")
    old.execute("PRAGMA user_version = 34")
    old.commit()
    old.close()
    con = db.connect(path)
    assert {"collection_id", "kind", "role", "source", "cover", "metrics"} <= {r[1] for r in con.execute("PRAGMA table_info(copy_media)")}


def test_the_interest_goes_to_the_chosen_copy_and_the_negotiation_shows_its_photos(settings, people):
    """O dono tem duas Elsas; a amiga quer a segunda (a das fotos), não a primeira cópia livre."""
    con, boss, friend, third, first = people
    second = collection.add_copies(con, boss.id, "crd_1", False, None, 1)[0]
    with TestClient(create_app(settings)) as client:
        def as_(user):
            client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))

        as_(boss)
        shot = send(client, second, photo_with_gps(), "a.jpg", "frente").json()
        client.patch(f"/api/collection/{second}", json={"condition": "LP"})
        as_(friend)
        body = {"owner": boss.id, "card": "crd_1", "copy_id": second, "share": True}
        trade = client.post("/api/trades/items", json=body).json()["trade"]
        item = client.get(f"/api/trades/{trade}").json()["items"][0]
        assert (item["copy"], item["condition"]) == (second, "LP")
        assert [m["id"] for m in item["media"]] == [shot["id"]]
        assert client.get(item["media"][0]["poster"]).status_code == 200  # quem negocia abre a foto
        # o detalhe do item diz de onde o exemplar veio, sem a pipeline e o valor pago, que são do dono
        assert set(item["origin"]) == {"kind", "at", "photo", "received"} and item["origin"]["kind"] is None
        as_(boss)
        assert client.get(f"/api/trades/{trade}").json()["items"][0]["origin"]["paid"] == pytest.approx(10)
        as_(friend)
        # o mesmo exemplar não entra duas vezes, e um exemplar de outra carta (ou que não existe) não serve
        assert client.post("/api/trades/items", json=body).status_code == 409
        assert client.post("/api/trades/items", json={**body, "copy_id": 999}).status_code == 404
        # sem escolher, vem a primeira cópia livre (a outra Elsa)
        client.post("/api/trades/items", json={"owner": boss.id, "card": "crd_1"})
        assert sorted(i["copy"] for i in client.get(f"/api/trades/{trade}").json()["items"]) == sorted([first, second])
