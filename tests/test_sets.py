import io
import json
import sqlite3
import sys
import time

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from cardline import catalog, db
from cardline.config import Settings
from cardline.overlay import Overlay
from cardline.server import create_app


def png(color=(200, 30, 60), hole=False) -> bytes:
    """Foto de produto em fundo branco: um retângulo colorido (com um "buraco" branco no meio, se pedido)."""
    im = Image.new("RGB", (120, 200), (255, 255, 255))
    draw = ImageDraw.Draw(im)
    draw.rectangle((30, 40, 89, 159), fill=color)
    if hole:
        draw.rectangle((50, 90, 69, 109), fill=(255, 255, 255))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def settings(tmp_path):
    s = Settings(root=tmp_path)
    con = db.connect(s.db_path)
    for code, name in (("1", "The First Chapter"), ("2", "Rise of the Floodborn"), ("P1", "Promo Set 1")):
        db.upsert_set(con, {"code": code, "id": f"set_{code}", "name": name, "released_at": "2023-08-18"})
    con.commit()
    return s


@pytest.fixture
def tcgcsv(monkeypatch):
    """tcgcsv de mentira: o set 1 tem booster avulso, o 2 só caixa e o P1 nem existe lá."""
    calls = []
    groups = {"results": [{"groupId": 101, "abbreviation": "1"}, {"groupId": 102, "abbreviation": "2"}]}
    products = {
        101: [{"name": "The First Chapter Sleeved Booster Pack", "imageUrl": "https://x/sleeved_200w.jpg"},
              {"name": "The First Chapter Booster Pack", "imageUrl": "https://x/pack_200w.jpg"},
              {"name": "The First Chapter Booster Box", "imageUrl": "https://x/box_200w.jpg"}],
        102: [{"name": "Rise of the Floodborn Booster Box", "imageUrl": "https://x/box2_200w.jpg"}],
    }

    def fetch(url, timeout=60):
        calls.append(url)
        if url.endswith("/groups"):
            return json.dumps(groups).encode()
        if url.endswith("/products"):
            return json.dumps({"results": products[int(url.split("/")[-2])]}).encode()
        return png()

    monkeypatch.setattr(catalog.lorcast, "fetch", fetch)
    return calls


def test_quest_sets_the_lorcast_does_not_list_come_from_the_tcgplayer_groups(settings, monkeypatch):
    groups = {"results": [
        {"groupId": 1, "abbreviation": "1", "name": "The First Chapter"},
        {"groupId": 7, "abbreviation": "Q1", "name": "Illumineer's Quest: Deep Trouble", "publishedOn": "2024-05-17T00:00:00"},
        {"groupId": 8, "abbreviation": "P1", "name": "Illumineer's Quest: Promo (já existe)"},
        {"groupId": 9, "abbreviation": None, "name": "Illumineer's Quest: sem sigla"}]}
    monkeypatch.setattr(catalog.lorcast, "fetch", lambda url, timeout=60: json.dumps(groups).encode())
    con = db.connect(settings.db_path)
    assert catalog.sync_quest_sets(con) == 1
    row = con.execute("SELECT * FROM sets WHERE code = 'Q1'").fetchone()
    assert (row["name"], row["released_at"], row["tcg_group_id"], row["booster"], row["game"]) == (
        "Illumineer's Quest: Deep Trouble", "2024-05-17", 7, 0, "lorcana")
    assert con.execute("SELECT name FROM sets WHERE code = 'P1'").fetchone()["name"] == "Promo Set 1"
    assert catalog.sync_quest_sets(con) == 0


def icon_row(settings, code):
    return db.connect(settings.db_path).execute("SELECT * FROM sets WHERE code = ?", (code,)).fetchone()


def test_cutout_removes_only_the_white_around_the_product():
    img = catalog.cutout(png(hole=True))
    assert img.mode == "RGBA"
    assert abs(img.width - 60) <= 2 and abs(img.height - 120) <= 2  # recortado no retângulo
    assert img.getpixel((img.width // 2, img.height // 2))[3] == 255  # branco dentro da arte fica
    assert img.getpixel((img.width // 2, 5))[:3] == (200, 30, 60)


def test_booster_pack_skips_sleeved_boxes_and_displays():
    products = [{"name": "X Sleeved Booster Pack"}, {"name": "X Booster Display"}, {"name": "X Booster Pack"}]
    assert catalog.booster_pack(products) == {"name": "X Booster Pack"}
    assert catalog.booster_pack([{"name": "X Booster Box"}]) is None


def test_sync_downloads_the_booster_photo_once(settings, tcgcsv):
    con = db.connect(settings.db_path)
    assert catalog.sync_set_icons(settings, con) == 1
    row = icon_row(settings, "1")
    assert row["icon_source"] == "tcgplayer" and row["tcg_group_id"] == 101
    assert (settings.root / row["icon"]).exists()
    assert "https://x/pack_in_1000x1000.jpg" in tcgcsv  # a foto grande, não a miniatura
    assert icon_row(settings, "2")["icon"] is None  # sem booster avulso: a página usa o selo
    assert icon_row(settings, "P1")["icon"] is None

    tcgcsv.clear()
    assert catalog.sync_set_icons(settings, con) == 0
    assert not any("1000x1000" in url for url in tcgcsv)


def test_manual_icon_survives_sync_and_reset_brings_back_the_booster(settings, tcgcsv):
    catalog.save_manual_icon(settings, "1", png((10, 200, 10)))
    assert icon_row(settings, "1")["icon_source"] == "manual"
    catalog.sync_set_icons(settings, db.connect(settings.db_path), force=True)
    assert icon_row(settings, "1")["icon_source"] == "manual"

    catalog.reset_icon(settings, "1")
    assert icon_row(settings, "1")["icon_source"] == "tcgplayer"
    catalog.reset_icon(settings, "P1")  # sem foto automática: volta ao selo
    assert icon_row(settings, "P1")["icon"] is None


def test_icons_saved_by_the_old_version_are_downloaded_again_in_full_size(settings, tcgcsv):
    con = db.connect(settings.db_path)
    catalog.sync_set_icons(settings, con)
    old = catalog.icon_path(settings, "1")
    Image.new("RGBA", (345, catalog.LEGACY_MAX), (255, 0, 0, 255)).save(old)  # como a versão antiga guardava
    catalog.thumb_path(settings, "1").unlink()
    tcgcsv.clear()
    assert catalog.sync_set_icons(settings, con) == 1
    assert max(Image.open(old).size) != catalog.LEGACY_MAX and catalog.thumb_path(settings, "1").exists()


def test_sync_replaces_a_manual_icon_whose_file_is_gone(settings, tcgcsv):
    catalog.save_manual_icon(settings, "1", png((10, 200, 10)))
    catalog.icon_path(settings, "1").unlink()  # ex.: apagaram data/cache
    assert catalog.sync_set_icons(settings, db.connect(settings.db_path)) == 1
    assert icon_row(settings, "1")["icon_source"] == "tcgplayer"


def test_manual_icon_needs_a_known_set_and_an_image(settings):
    with pytest.raises(LookupError):
        catalog.save_manual_icon(settings, "99", png())
    with pytest.raises(ValueError):
        catalog.save_manual_icon(settings, "1", b"isso nao e imagem")


def test_a_failed_download_skips_the_set_but_reset_reports_it(settings, tcgcsv, monkeypatch):
    fake = catalog.lorcast.fetch

    def flaky(url, timeout=60):
        if "1000x1000" in url:
            raise OSError("rede caiu")
        return fake(url, timeout)

    monkeypatch.setattr(catalog.lorcast, "fetch", flaky)
    assert catalog.sync_set_icons(settings, db.connect(settings.db_path)) == 0
    with pytest.raises(OSError):
        catalog.reset_icon(settings, "1")


def test_existing_database_gets_the_icon_columns(tmp_path):
    path = tmp_path / "antigo.db"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE sets (code TEXT PRIMARY KEY, id TEXT NOT NULL, name TEXT NOT NULL, released_at TEXT)")
    old.execute("CREATE TABLE runs (id INTEGER PRIMARY KEY, video TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'abertura')")
    old.execute("INSERT INTO sets VALUES ('1', 'set_1', 'The First Chapter', '2023-08-18')")
    old.execute("PRAGMA user_version = 3")
    old.commit()
    old.close()
    row = db.connect(path).execute("SELECT * FROM sets").fetchone()
    assert row["name"] == "The First Chapter" and row["icon"] is None and row["tcg_group_id"] is None


def test_hud_makes_room_for_the_set_icon():
    o = Overlay.__new__(Overlay)  # só o necessário para desenhar o painel
    o.u, o.pack_size, o.cards = 1.0, 12, [{"pack": 1}]
    widths = []
    for pack_set, icons in (({}, {}), ({1: "1"}, {"1": Image.new("RGBA", (300, 500), (255, 0, 0, 255))}),
                            ({1: "Coconut"}, {})):
        o.pack_set, o.icons, o._icon_cache, o._hud_cache = pack_set, icons, {}, {}
        widths.append(o._hud(1, 3, "US$ 2,00", (None,) * 12, None).width)
    plain, photo, badge = widths
    assert plain < photo < badge  # a foto (estreita) e o selo hexagonal empurram o texto para a direita


# --- página -------------------------------------------------------------------------------------


@pytest.fixture
def client(settings, monkeypatch):
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-06"))
    with TestClient(create_app(settings)) as c:
        yield c


def test_sets_api_lists_sets_and_serves_uploaded_icons(client):
    sets = {s["code"]: s for s in client.get("/api/sets").json()}
    assert set(sets) == {"1", "2", "P1"}
    assert sets["1"]["booster"] and not sets["P1"]["booster"]
    assert sets["1"]["icon"] is None and not sets["1"]["recognized"]

    assert client.post("/api/sets/1/icon", content=png()).status_code == 200
    one = next(s for s in client.get("/api/sets").json() if s["code"] == "1")
    assert one["icon"].startswith("/set-icons/1.thumb.webp?v=") and one["icon_source"] == "manual"
    image = client.get(one["icon"])  # a página recebe a miniatura; o vídeo usa o ícone em resolução cheia
    assert image.status_code == 200 and image.headers["content-type"] == "image/webp"
    meta = {s["code"]: s for s in client.get("/api/meta").json()["sets"]}
    assert meta["1"]["icon"] == one["icon"] and meta["P1"]["icon"] is None

    assert client.post("/api/sets/99/icon", content=png()).status_code == 404
    assert client.post("/api/sets/1/icon", content=b"lixo").status_code == 400


def test_reset_icon_endpoint(client, tcgcsv, monkeypatch):
    client.post("/api/sets/1/icon", content=png())
    assert client.delete("/api/sets/1/icon").status_code == 200
    assert next(s for s in client.get("/api/sets").json() if s["code"] == "1")["icon_source"] == "tcgplayer"

    def offline(url, timeout=60):
        raise OSError("sem internet")

    monkeypatch.setattr(catalog.lorcast, "fetch", offline)
    assert client.delete("/api/sets/1/icon").status_code == 502


@pytest.fixture
def fake_sync(monkeypatch):
    """No lugar do `cardline sync` de verdade (que usa a rede): um processo curto. Guarda o que cada um recebeu."""
    real_popen = __import__("subprocess").Popen
    started = []

    def fake_popen(args, **kw):
        started.append(args[args.index("sync") + 1:])
        script = "import time; print('Catálogo: 3 sets', flush=True); time.sleep(0.8); print('Sync concluído.')"
        return real_popen([sys.executable, "-c", script], **kw)

    monkeypatch.setattr("cardline.server.subprocess.Popen", fake_popen)
    return started


def wait_sync(client):
    for _ in range(300):
        status = client.get("/api/sets/sync").json()
        if not status["running"] and not status["queue"]:
            return status
        time.sleep(0.05)
    raise AssertionError("a fila de sincronização não terminou")


def test_syncs_wait_in_line_and_start_by_themselves(client, fake_sync):
    first = client.post("/api/sets/sync").json()
    assert first["running"] is True and first["queue"] == []
    assert client.post("/api/sets/sync").json()["queue"] == []  # a que está rodando não entra de novo
    queued = client.post("/api/sets/2/download").json()["queue"]  # com outra rodando: entra na fila
    assert [q["sets"] for q in queued] == [["2"]]
    assert client.post("/api/sets/2/download").json()["queue"] == queued  # o mesmo set não entra duas vezes
    extra = client.post("/api/sets/P1/download").json()["queue"][-1]
    assert client.delete(f"/api/sets/sync/{extra['id']}").json()["queue"] == queued  # tirou da fila
    assert client.delete(f"/api/sets/sync/{extra['id']}").status_code == 409
    jobs = client.get("/api/jobs").json()
    assert [j["status"] for j in jobs] == ["queued", "running"] and jobs[0]["message"] == "Baixar 2"
    status = wait_sync(client)
    assert fake_sync == [[], ["--sets", "2"]]  # o da fila começou sozinho quando o primeiro terminou
    assert status["ok"] is True and status["finished_at"] and status["log"].splitlines()[-1] == "Sync concluído."
    assert [j["status"] for j in client.get("/api/jobs").json()] == ["done", "done"]


def test_the_sync_queue_survives_a_restart(settings, fake_sync, monkeypatch):
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-06"))
    from cardline import jobs

    jobs.create(db.connect(settings.db_path), "sync", queued=True, params={"sets": ["2"]})
    with TestClient(create_app(settings)) as client:
        wait_sync(client)
    assert fake_sync == [["--sets", "2"]]


def test_existing_database_gets_the_sync_queue(tmp_path):
    path = tmp_path / "antigo.db"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE jobs (id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, status TEXT NOT NULL,"
                " message TEXT, result TEXT, log TEXT, started_at TEXT NOT NULL, finished_at TEXT, user_id INTEGER)")
    old.execute("INSERT INTO jobs(kind, status, started_at) VALUES ('sync', 'done', '2026-10-01')")
    old.execute("PRAGMA user_version = 14")
    old.commit()
    old.close()
    row = db.connect(path).execute("SELECT * FROM jobs").fetchone()
    assert row["status"] == "done" and row["params"] is None



def test_the_search_also_finds_sets_that_are_not_boosters_to_download(settings):
    """Signature Spellbook, Commander e promos não são set de booster: a lista de Magic só os traz com a busca (`q`)."""
    con = db.connect(settings.db_path)
    with con:
        con.executemany("INSERT INTO sets(code, id, name, released_at, game, booster) VALUES (?, ?, ?, '2020-06-26', 'magic', ?)",
                        [("mtg-m21", "m21", "Core Set 2021", 1), ("mtg-ss3", "ss3", "Signature Spellbook: Chandra", 0),
                         ("mtg-ss1", "ss1", "Signature Spellbook: Jace", 0), ("mtg-c21", "c21", "Commander 2021", 0)])
    with TestClient(create_app(settings)) as client:
        codes = lambda **params: {x["code"] for x in client.get("/api/sets", params={"game": "magic", **params}).json()}  # noqa: E731
        assert codes() == {"mtg-m21"}  # sem a busca, só os de booster (e os baixados)
        assert codes(q="spellbook") == {"mtg-m21", "mtg-ss1", "mtg-ss3"}
        assert codes(q="ss3") == {"mtg-m21", "mtg-ss3"}  # também pelo código
        found = next(x for x in client.get("/api/sets", params={"game": "magic", "q": "jace"}).json() if x["code"] == "mtg-ss1")
        assert found["cards"] == 0 and found["booster"] is False  # a página mostra "Baixar"


def test_several_sets_are_downloaded_in_one_request_with_one_sync(settings, fake_sync):
    con = db.connect(settings.db_path)
    with con:
        con.executemany("INSERT INTO sets(code, id, name, released_at, game, booster) VALUES (?, ?, ?, '1995-01-01', 'magic', 1)",
                        [("mtg-ice", "ice", "Ice Age"), ("mtg-all", "all", "Alliances"), ("mtg-hml", "hml", "Homelands")])
    with TestClient(create_app(settings)) as client:
        assert client.post("/api/sets/download", json={"codes": []}).status_code == 400
        missing = client.post("/api/sets/download", json={"codes": ["mtg-ice", "mtg-zzz"]})
        assert missing.status_code == 404 and "mtg-zzz" in missing.json()["detail"]
        assert client.post("/api/sets/download", json={"codes": ["mtg-ice", "mtg-all", "mtg-hml", "mtg-ice"]}).status_code == 200
        wait_sync(client)
    # um processo só para os três (e, no de verdade, uma reconstrução do índice HNSW só)
    assert fake_sync == [["--sets", "mtg-all,mtg-hml,mtg-ice"]]


def test_the_hnsw_index_is_rebuilt_by_the_last_sync_in_line(settings, monkeypatch, capsys):
    """Cada sync refazia o índice HNSW inteiro (~13 min em Magic), por menor que fosse o set: com outro sync na fila, fica
    para o último dela."""
    from argparse import Namespace

    from cardline import ann, cli, jobs

    built = []
    monkeypatch.setattr("cardline.catalog.sync", lambda *a, **kw: None)
    monkeypatch.setattr(ann, "paths", lambda s, game: (settings.root if game == "magic" else settings.root / "nada", None))
    monkeypatch.setattr(ann, "is_fresh", lambda s, game: False)  # o set baixado deixou o índice de Magic velho
    monkeypatch.setattr(ann, "build", lambda s, game: built.append(game))
    settings = Settings(root=settings.root, matcher_engine="hnsw")
    con = db.connect(settings.db_path)
    later = jobs.create(con, "sync", queued=True, params={"sets": ["2"]})
    cli.cmd_sync(settings, Namespace(sets="1", no_images=True, game=None))
    assert built == [] and "último sync da fila" in capsys.readouterr().out
    jobs.begin(con, later)  # o da fila começou: é o último
    cli.cmd_sync(settings, Namespace(sets="2", no_images=True, game=None))
    assert built == ["magic"]
