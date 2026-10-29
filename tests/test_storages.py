import io
import sqlite3

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from cardline import accounts, auth, collection, db, feed, pipeline, storages
from cardline.collection import save_scan
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


@pytest.fixture
def people(settings):
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    friend = auth.upsert_user(con, "amiga@teste.dev", "Amiga Souza")
    auth.set_profile(con, boss.id, public=True)
    with con:
        con.executemany("INSERT INTO cards(id, game, set_code, number, name, version, rarity, usd, usd_foil) VALUES (?, 'lorcana', '1', ?, ?, ?, 'Rare', ?, ?)",
                        [("jafar", "40", "Jafar", "Wicked Sorcerer", 2.0, 5.0), ("elsa", "41", "Elsa", "Snow Queen", 10.0, 30.0),
                         ("moana", "42", "Moana", "Of Motunui", 1.0, 3.0)])
    return con, boss, friend


def binder_run(settings, con, user_id):
    """Uma pipeline do fichário já registrada: a Elsa na página 1 (fileira 1, coluna 2), duas Moana na página 2."""
    video = settings.root / "fichario.mp4"
    video.write_bytes(b"fichario")
    run_id = pipeline.create_run(settings, video, user_id=user_id, kind="cadastro", move=True)
    scan = {"scanned_at": db.now(), "kind": "cadastro", "album": {"pages": 2, "layout": [3, 3], "sides": ["R", "L"]},
            "cards": [{"uid": "01", "card_id": "elsa", "foil": False, "t": 0.5, "pack": None, "slot": 1, "page": 1, "pocket": [1, 2]},
                      {"uid": "02", "card_id": "moana", "foil": False, "t": 2.0, "pack": None, "slot": 2, "page": 2, "pocket": [3, 1]},
                      {"uid": "03", "card_id": "moana", "foil": False, "t": 2.0, "pack": None, "slot": 3, "page": 2, "pocket": [3, 3]}]}
    save_scan(pipeline.run_folder(settings, run_id), scan)
    collection.register(con, run_id, scan)
    return run_id, scan


def photo() -> bytes:
    img = Image.new("RGB", (300, 200), (20, 40, 160))
    exif = Image.Exif()
    exif[0x8825] = {1: "S", 2: (23.0, 33.0, 0.0)}  # a posição GPS do celular
    buf = io.BytesIO()
    img.save(buf, "JPEG", exif=exif)
    return buf.getvalue()


def test_a_binder_keeps_the_pages_of_the_video_and_a_box_keeps_the_deck(settings, people):
    con, boss, friend = people
    run_id, scan = binder_run(settings, con, boss.id)
    jafar = collection.add_copies(con, boss.id, "jafar", False, None, 2)
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        # o fichário preto nasce da pipeline: cada exemplar na página e no bolso em que o vídeo mostrou
        made = client.post("/api/storages", json={"game": "lorcana", "name": "Fichário preto", "run": run_id}).json()
        assert made["added"] == 3
        binder = client.get(f"/api/storages/{made['id']}").json()
        assert (binder["container"], binder["copies"], binder["pages"], binder["value"]) == ("fichario", 3, 2, 12.0)
        assert binder["layout"] == {"cols": 3, "rows": 3, "sides": {"1": "R", "2": "L"}}
        assert [(i["card"], i["page"], i["slot"]) for i in binder["items"]] == [("elsa", 1, 2), ("moana", 2, 7), ("moana", 2, 9)]

        # a caixa azul guarda as cartas do deck do Jafar: os exemplares que completam a lista
        box = client.post("/api/storages", json={"game": "lorcana", "name": "Caixa azul", "container": "caixa", "color": "#2255CC"}).json()["id"]
        deck = client.post("/api/lists", json={"game": "lorcana", "name": "Deck do Jafar", "kind": "deck", "text": "2 Jafar - Wicked Sorcerer"}).json()["id"]
        assert client.post(f"/api/storages/{box}/copies", json={"from_list": deck}).json() == {"added": 2}
        shelf = {s["name"]: s for s in client.get("/api/storages?game=lorcana").json()["storages"]}
        assert (shelf["Caixa azul"]["copies"], shelf["Caixa azul"]["color"]) == (2, "#2255cc")

        # o exemplar fica num lugar só: guardar a Elsa na caixa tira do fichário
        elsa = con.execute("SELECT id FROM collection WHERE card_id = 'elsa'").fetchone()[0]
        assert client.put(f"/api/collection/{elsa}/storage", json={"storage": box}).status_code == 200
        assert client.get(f"/api/storages/{made['id']}").json()["copies"] == 2
        assert storages.where(con, boss.id)[elsa]["name"] == "Caixa azul"

        # a foto da caixa sai sem a posição GPS, e só quem vê a coleção do dono abre
        up = client.post("/api/uploads", json={"filename": "caixa.jpg", "size": len(photo())}).json()["id"]
        client.put(f"/api/uploads/{up}?offset=0", content=photo())
        url = client.put(f"/api/storages/{box}/photo", json={"upload": up}).json()["photo"]
        got = client.get(url)
        assert got.status_code == 200 and 0x8825 not in Image.open(io.BytesIO(got.content)).getexif()

        # a amiga vê os lugares do perfil público, mas não mexe
        client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
        seen = client.get("/api/storages?game=lorcana", headers={"X-Cardline-Owner": str(boss.id)}).json()["storages"]
        assert {s["name"] for s in seen} == {"Fichário preto", "Caixa azul"}
        assert client.patch(f"/api/storages/{box}", json={"name": "Minha"}).status_code == 404
        assert client.put(f"/api/collection/{jafar[0]}/storage", json={"storage": None}).status_code == 404

        # excluir o lugar deixa os exemplares na coleção, sem lugar, e apaga a foto
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        assert client.delete(f"/api/storages/{box}").status_code == 200
        assert con.execute("SELECT COUNT(*) FROM collection WHERE user_id = ?", (boss.id,)).fetchone()[0] == 5
        assert not list(storages.photo_dir(settings).iterdir())


def test_reprocessing_the_binder_puts_the_new_cards_in_their_pockets(settings, people):
    con, boss, _ = people
    run_id, scan = binder_run(settings, con, boss.id)
    sid = storages.create(con, boss.id, "lorcana", "Fichário preto")
    storages.from_run(settings, con, boss.id, sid, run_id)
    # o reprocessamento achou a carta que o reflexo apagava, no bolso do meio da página 1
    scan["cards"].append({"uid": "b1", "card_id": "jafar", "foil": False, "t": 0.6, "pack": None, "slot": 4, "page": 1, "pocket": [2, 2]})
    save_scan(pipeline.run_folder(settings, run_id), scan)
    pipeline._commit(pipeline.RunContext(settings, con, run_id))
    items = storages.as_json(settings, con, storages.get(con, boss.id, sid), full=True)["items"]
    assert [(i["card"], i["page"], i["slot"]) for i in items] == [("elsa", 1, 2), ("jafar", 1, 5), ("moana", 2, 7), ("moana", 2, 9)]


def test_deleting_the_account_takes_its_storages(settings, people):
    con, boss, friend = people
    sid = storages.create(con, friend.id, "lorcana", "Pasta")
    storages.put(con, friend.id, sid, collection.add_copies(con, friend.id, "elsa", False, None, 1))
    accounts.delete(settings, con, friend.id)
    assert con.execute("SELECT COUNT(*) FROM storages").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM storage_copies").fetchone()[0] == 0


def test_the_schema_47_migration_creates_the_storages(tmp_path):
    path = tmp_path / "antigo.db"
    db.connect(path).close()
    raw = sqlite3.connect(path)  # o banco da versão 46: sem os lugares
    raw.executescript("DROP TABLE storage_copies; DROP TABLE storages; PRAGMA user_version = 46;")
    raw.close()
    con = db.connect(path)
    cols = {r[1] for r in con.execute("PRAGMA table_info(storages)")}
    assert {"container", "color", "photo", "layout", "run_id"} <= cols
    assert {r[1] for r in con.execute("PRAGMA table_info(storage_copies)")} >= {"collection_id", "storage_id", "page", "slot"}


def test_the_feed_card_of_a_binder_brings_the_pages_with_each_copy_in_its_pocket(settings, people):
    con, boss, _ = people
    run_id, _ = binder_run(settings, con, boss.id)
    run = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    binder = feed.run_card(settings, con, run)["binder"]
    assert (binder["cols"], binder["rows"]) == (3, 3)
    # a página 1 (direita) com a Elsa no bolso do meio da fileira de cima; a 2 (esquerda) com as duas Moana embaixo
    first, second = binder["pages"]
    assert (first["n"], first["side"], second["side"]) == (1, "R", "L")
    assert binder["items"][first["pockets"][1]]["name"] == "Elsa - Snow Queen"
    assert [binder["items"][i]["card"] if i is not None else None for i in second["pockets"][6:]] == ["moana", None, "moana"]
    assert "cover" not in binder
    # guardado no fichário preto, o card mostra a capa dele
    sid = storages.create(con, boss.id, "lorcana", "Fichário preto", color="#111111")
    storages.from_run(settings, con, boss.id, sid, run_id)
    assert feed.run_card(settings, con, run)["binder"]["cover"] == {"name": "Fichário preto", "color": "#111111", "photo": None}
