import sqlite3

import pytest
from fastapi.testclient import TestClient

from cardline import collection, db, pipeline
from cardline.collection import register, save_scan
from cardline.config import Settings
from cardline.pipeline import run_folder
from cardline.server import create_app


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    return Settings(root=tmp_path)


def card(n: int, t: float, card_id: str | None = None, foil: bool = False) -> dict:
    return {"uid": f"{n:02d}", "card_id": card_id or f"crd_{n}", "name": f"Carta {n}", "version": None,
            "rarity": "Common", "foil": foil, "t": t, "pack": 1, "slot": n, "price_usd": 1.0 * n}


def scan_with(cards: list[dict]) -> dict:
    return {"duration": 30.0, "sets": ["1"], "scanned_at": "2026-10-06T12:00:00-03:00", "cards": cards}


@pytest.fixture
def run(settings):
    video = settings.root / "abertura.mp4"
    video.write_bytes(b"fake")
    run_id = pipeline.create_run(settings, video)
    con = db.connect(settings.db_path)
    with con:
        con.executemany("INSERT INTO cards(id, set_code, number, sort_number, name, version, rarity, usd, usd_foil)"
                        " VALUES (?, '1', ?, ?, ?, ?, ?, ?, ?)",
                        [("crd_1", "1", 1, "Mickey Mouse", "Brave Little Tailor", "Common", 1.0, 4.0),
                         ("crd_2", "2", 2, "Elsa", "Spirit of Winter", "Common", 2.0, 8.0),
                         ("crd_3", "3", 3, "Stitch", "Rock Star", "Common", 3.0, 12.0),
                         ("crd_9", "9", 9, "Belle", "Strange but Special", "Enchanted", 90.0, 90.0)])
        con.execute("INSERT INTO price_history(card_id, day, usd, usd_foil) VALUES ('crd_1', '2026-10-01', 0.5, 2.5)")
        con.execute("UPDATE runs SET recorded_at = '2026-10-01T10:00:00-03:00' WHERE id = ?", (run_id,))
    scan = scan_with([card(1, 1.0), card(2, 3.0), card(3, 5.0)])
    save_scan(run_folder(settings, run_id), scan)
    register(con, run_id, scan)
    return run_id


def owned(client) -> dict:
    """(carta, foil, idioma) → as cópias, como a página da coleção recebe."""
    return {(o["card"], o["foil"], o["lang"]): o["copies"] for o in client.get("/api/collection").json()["owned"]}


def test_the_owner_edits_removes_and_adds_cards_and_reprocessing_keeps_it(settings, run):
    con = db.connect(settings.db_path)
    with TestClient(create_app(settings)) as client:
        before = owned(client)
        first, second = before[("crd_1", False, None)][0], before[("crd_2", False, None)][0]

        # foil corrigida na coleção: o preço de quando entrou passa a ser o da foil no dia da abertura
        edited = client.patch(f"/api/collection/{first['id']}", json={"foil": True})
        assert edited.status_code == 200 and edited.json()["foil"] is True
        now = owned(client)
        assert ("crd_1", False, None) not in now and now[("crd_1", True, None)][0]["paid"] == 2.5
        assert now[("crd_1", True, None)][0]["id"] == first["id"]

        assert client.delete(f"/api/collection/{second['id']}").status_code == 200
        assert client.delete(f"/api/collection/{second['id']}").status_code == 404

        added = client.post("/api/collection", json={"card": "crd_3", "qty": 2})
        assert added.status_code == 201 and len(added.json()["ids"]) == 2
        assert len(owned(client)[("crd_3", False, None)]) == 3  # a da abertura e as duas avulsas
        assert con.execute("SELECT cards FROM user_values").fetchone()[0] == 4  # o valor do Resumo acompanha

        # reprocessar a pipeline: a removida não volta, a foil corrigida fica e a cópia é a mesma (o id não muda)
        scan = scan_with([card(1, 1.0), card(2, 3.0), card(3, 5.0)])
        register(con, run, scan)
        after = owned(client)
        assert ("crd_2", False, None) not in after
        assert [c["id"] for c in after[("crd_1", True, None)]] == [first["id"]]
        assert len(after[("crd_3", False, None)]) == 3

        # a correção na pipeline troca a carta: aí ela vale, por cima do que foi corrigido na coleção
        scan["cards"][0] = card(1, 1.0, card_id="crd_3")
        register(con, run, scan)
        after = owned(client)
        assert ("crd_1", True, None) not in after and len(after[("crd_3", False, None)]) == 4
        assert first["id"] in [c["id"] for c in after[("crd_3", False, None)]]

        # a pipeline mostra a carta que saiu da coleção
        assert {c["uid"]: c["out"] for c in client.get(f"/api/runs/{run}").json()["cards"]}["02"] == "removida"


def test_edits_respect_the_rules_of_the_game(settings, run):
    with TestClient(create_app(settings)) as client:
        belle = client.post("/api/collection", json={"card": "crd_9"}).json()["ids"][0]
        assert owned(client)[("crd_9", True, None)][0]["id"] == belle  # encantada já entra foil
        refused = client.patch(f"/api/collection/{belle}", json={"foil": False})
        assert refused.status_code == 400 and "sempre foil" in refused.json()["detail"]
        some = owned(client)[("crd_1", False, None)][0]["id"]
        assert client.patch(f"/api/collection/{some}", json={"lang": "pt"}).status_code == 400  # Lorcana só em inglês
        assert client.post("/api/collection", json={"card": "nao-existe"}).status_code == 404
        assert client.post("/api/collection", json={"card": "crd_1", "qty": 0}).status_code == 400
        swapped = client.patch(f"/api/collection/{some}", json={"card": "crd_2"}).json()
        assert swapped["card"] == "crd_2"


def test_the_card_from_the_backup_source_shows_our_copy_once_it_is_downloaded(settings, run):
    from cardline import tcgdex
    from cardline.index import image_path

    backup, backup_pt = tcgdex.backup_image("XYZ", "7"), tcgdex.backup_image("XYZ", "7", "pt")
    con = db.connect(settings.db_path)
    with con:
        con.execute("INSERT INTO cards(id, set_code, number, sort_number, name, game, image_normal, image_large, image_pt)"
                    " VALUES ('pkm-xyz-007', 'pkm-xyz', '007', 7, 'Card 7', 'pokemon', ?, ?, ?)", (backup, backup, backup_pt))
    with TestClient(create_app(settings)) as client:
        assert client.post("/api/collection", json={"card": "pkm-xyz-007"}).status_code == 201
        info = lambda: client.get("/api/collection").json()["cards"]["pkm-xyz-007"]  # noqa: E731
        assert info()["img"] == backup  # ainda sem a cópia: a de lá
        path = image_path(settings, "pkm-xyz", "pkm-xyz-007")
        path.parent.mkdir(parents=True)
        path.write_bytes(b"webp")
        shown = info()
        assert shown["img"] == shown["img_large"] == shown["local"] and shown["img"].startswith("/img/pkm-xyz/")
        assert shown["img_pt"] == backup_pt  # a cópia em português ainda não veio


def test_the_catalog_search_finds_by_name_subtitle_or_number(settings, run):
    with TestClient(create_app(settings)) as client:
        find = lambda q: [c["id"] for c in client.get("/api/cards", params={"q": q, "game": "lorcana"}).json()]  # noqa: E731
        assert find("elsa") == ["crd_2"]
        assert find("rock star") == ["crd_3"]
        assert find("1/9") == ["crd_9"]
        assert find("") == []
        assert client.get("/api/cards", params={"q": "x", "game": "xadrez"}).status_code == 400


def test_the_card_detail_gets_the_price_of_each_collection_day(settings, run):
    with TestClient(create_app(settings)) as client:
        prices = client.get("/api/cards/crd_1/prices", params={"foil": True}).json()
        assert prices[0] == {"day": "2026-10-01", "usd": 2.5}  # a coleta de preços daquele dia
        assert prices[-1]["usd"] == 4.0 and prices[-1]["day"] == db.now()[:10]  # e o de agora, hoje
        assert [p["usd"] for p in client.get("/api/cards/crd_1/prices").json()] == [0.5, 1.0]
        assert client.get("/api/cards/nao-existe/prices").status_code == 404


def test_a_scan_that_repeated_the_numbers_is_fixed_by_reprocessing_without_changing_the_copies(settings, run):
    con = db.connect(settings.db_path)
    with con:  # o scan com defeito deu o mesmo número a duas cartas, e à terceira um número que agora é de outra
        con.execute("UPDATE collection SET scan_uid = CASE card_id WHEN 'crd_3' THEN '21' ELSE '09' END")
    before = {r["card_id"]: r["id"] for r in con.execute("SELECT * FROM collection WHERE run_id = ?", (run,))}
    # o scan novo, com os números certos: cada cópia continua a mesma (uma negociação aponta para ela), pela carta e
    # pelo momento do vídeo
    register(con, run, scan_with([card(1, 1.0), card(21, 3.0, card_id="crd_2"), card(3, 5.0)]))
    after = {r["card_id"]: (r["id"], r["scan_uid"]) for r in con.execute("SELECT * FROM collection WHERE run_id = ?", (run,))}
    assert after == {"crd_1": (before["crd_1"], "01"), "crd_2": (before["crd_2"], "21"), "crd_3": (before["crd_3"], "03")}


def test_the_language_of_a_binder_card_counts_both_images():
    from cardline.scan import _lang_of

    frame = lambda card, inliers, langs=None: {"matches": [{"card": card, "inliers": inliers, **({"langs": langs} if langs else {})}]}  # noqa: E731
    lang = {0: "en", 1: "pt"}.get
    assert _lang_of([frame(0, 30), frame(1, 20), frame(1, 15)], lang) == "pt"  # abertura: 35 a 30
    assert _lang_of([frame(0, 30, {"en": 30, "pt": 28}), frame(1, 25, {"pt": 25, "en": 10})], lang) == "pt"  # 53 a 40


def test_old_copies_are_linked_to_the_scan_so_removals_stick(settings, run):
    con = db.connect(settings.db_path)
    with con:
        con.execute("UPDATE collection SET scan_uid = NULL")
    assert collection.link_uids(settings, con) == 3
    assert {r[0] for r in con.execute("SELECT scan_uid FROM collection")} == {"01", "02", "03"}


def test_old_database_gets_the_editable_collection(tmp_path):
    path = tmp_path / "antigo.db"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE collection (id INTEGER PRIMARY KEY AUTOINCREMENT, card_id TEXT NOT NULL, foil INTEGER,"
                " run_id INTEGER, pack INTEGER, slot INTEGER, video_time REAL, price_usd REAL, added_at TEXT NOT NULL,"
                " user_id INTEGER, lang TEXT)")
    old.execute("INSERT INTO collection(card_id, foil, added_at) VALUES ('crd_1', 0, '2026-10-01')")
    old.execute("PRAGMA user_version = 16")
    old.commit()
    old.close()
    con = db.connect(path)
    row = con.execute("SELECT scan_uid, edited_at FROM collection").fetchone()
    assert tuple(row) == (None, None)
    assert con.execute("SELECT COUNT(*) FROM collection_out").fetchone()[0] == 0
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION


def test_identifying_again_keeps_what_the_person_edited(settings, run):
    from cardline.collection import carry_edits, load_scan
    folder = run_folder(settings, run)
    con = db.connect(settings.db_path)
    old = load_scan(folder)
    # a pessoa removeu a carta 01, trocou a 02 pela carta 9 e marcou a 03 como foil e com uma lista
    collection.remove_card(settings, folder, "01")
    collection.swap_card(settings, folder, "02", "crd_9")
    collection.set_card_foil(settings, folder, "03", True)
    collection.set_card_lists(folder, "03", [7])
    edited = load_scan(folder)
    # identificar de novo: a identificação volta como saiu do vídeo, sem as edições
    save_scan(folder, old)
    assert carry_edits(settings, folder, edited) == 4
    again = load_scan(folder)
    assert [c["uid"] for c in again["cards"]] == ["02", "03"] and [c["uid"] for c in again["removed"]] == ["01"]
    two, three = again["cards"]
    assert two["card_id"] == "crd_9" and two["manual"] and three["foil"] and three["foil_reason"] == "manual" and three["lists"] == [7]
    # com outros sets é outra identificação: nada volta
    other = {**old, "sets": ["2"]}
    save_scan(folder, other)
    assert carry_edits(settings, folder, edited) == 0 and len(load_scan(folder)["cards"]) == 3


def test_identifying_again_keeps_what_the_person_decided_about_the_items_to_check(settings, run):
    """O item para conferir que a pessoa resolveu (mesmo que depois tenha removido a carta) ou descartou não volta para conferir
    quando a pipeline é identificada de novo (a #88 em 23/10: o buraco que o dono disse ser The Brothers' War e removeu voltou)."""
    from cardline.collection import carry_edits, load_scan
    folder = run_folder(settings, run)
    scan = load_scan(folder)
    scan["unsure"] = [{"uid": f"u{k}", "reason": "unknown", "t": 2.0 * k, "crop": None, "candidates": [{"card_id": "crd_2"}]}
                      for k in range(1, 5)]
    save_scan(folder, scan)
    old = load_scan(folder)
    collection.resolve_unsure(settings, folder, "u1", "crd_2")  # a carta que ela disse
    collection.resolve_unsure(settings, folder, "u2", "crd_3")
    collection.remove_card(settings, folder, "u2")  # disse e depois removeu
    collection.dismiss_unsure(folder, "u3")  # descartou
    edited = load_scan(folder)
    save_scan(folder, old)  # identificar de novo: os itens voltam como saíram do vídeo
    assert carry_edits(settings, folder, edited) == 3
    again = load_scan(folder)
    assert [u["uid"] for u in again["unsure"]] == ["u4"]  # só o que ela não decidiu
    assert next(c for c in again["cards"] if c["uid"] == "u1")["card_id"] == "crd_2"
    assert [c["uid"] for c in again["removed"]] == ["u2"] and [u["uid"] for u in again["dismissed"]] == ["u3"]


def test_each_copy_keeps_the_crop_of_its_scan_card_and_the_old_ones_get_it_at_startup(tmp_path, monkeypatch):
    """A foto da cópia (o recorte do scan) aparece no detalhe da carta e na negociação, para ver o estado dela."""
    from cardline import collection, db, pipeline
    from cardline.collection import save_scan
    from cardline.config import Settings
    from cardline.pipeline import run_folder
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-19"))
    settings = Settings(root=tmp_path)
    con = db.connect(settings.db_path)
    with con:
        con.execute("INSERT INTO cards(id, set_code, number, sort_number, name, rarity, usd) VALUES ('a', '1', '1', 1, 'Mickey', 'Common', 1.0)")
    video = tmp_path / "v.mp4"
    video.write_bytes(b"fake")
    run_id = pipeline.create_run(settings, video, kind="cadastro")
    folder = run_folder(settings, run_id)
    (folder / "crops").mkdir(exist_ok=True)
    (folder / "crops" / "01.jpg").write_bytes(b"jpg")
    card = {"uid": "01", "card_id": "a", "foil": False, "t": 1.0, "t_end": 2.5, "pack": None, "slot": 1, "price_usd": 1.0, "crop": "crops/01.jpg"}
    scan = {"kind": "cadastro", "duration": 3.0, "sets": ["1"], "scanned_at": "2026-10-19T12:00:00-03:00", "cards": [card]}
    save_scan(folder, scan)
    collection.register(con, run_id, scan)
    assert tuple(con.execute("SELECT crop, video_time, video_end FROM collection").fetchone()) == ("crops/01.jpg", 1.0, 2.5)
    # as de antes: sem o recorte guardado, o servidor o acha no scan ao iniciar
    with con:
        con.execute("UPDATE collection SET crop = NULL")
    assert collection.backfill_crops(con, tmp_path) == 1
    assert con.execute("SELECT crop FROM collection").fetchone()[0] == "crops/01.jpg"
    assert collection.backfill_crops(con, tmp_path) == 0  # só o que ainda não tem
    from fastapi.testclient import TestClient
    from cardline.server import create_app
    with TestClient(create_app(settings)) as client:
        copy = client.get("/api/collection").json()["owned"][0]["copies"][0]
        assert copy["crop"] == f"/runs/{run_id}/crops/01.jpg"
        assert (copy["t"], copy["t_end"]) == (1.0, 2.5)  # o trecho da carta no vídeo: o exemplar mostra início e fim
        assert client.get(copy["crop"]).content == b"jpg"


def test_each_copy_has_its_condition_and_the_collection_value_follows_it(settings, run):
    con = db.connect(settings.db_path)
    with TestClient(create_app(settings)) as client:
        meta = client.get("/api/meta").json()["conditions"]
        assert [(k["code"], k["factor"]) for k in meta] == [("NM", 1.0), ("LP", 0.85), ("MP", 0.7), ("HP", 0.5), ("DMG", 0.35)]
        stitch = owned(client)[("crd_3", False, None)][0]
        assert (stitch["condition"], stitch["condition_by"]) == (None, None)
        # sem estado, o exemplar vale como NM: o valor da coleção não muda até a pessoa dizer o estado
        before = db.collection_value(con, 1)[0]
        assert before == 6.0
        done = client.patch(f"/api/collection/{stitch['id']}", json={"condition": "HP"}).json()
        assert done["condition"] == "HP"
        assert db.collection_value(con, 1)[0] == 1.0 + 2.0 + 3.0 * 0.5
        # o estado é da pessoa, e o preço da abertura não muda com ele (a valorização compara mercado com mercado)
        now = owned(client)[("crd_3", False, None)][0]
        assert (now["condition"], now["condition_by"], now["paid"]) == ("HP", "pessoa", stitch["paid"])
        assert client.patch(f"/api/collection/{stitch['id']}", json={"condition": "SP"}).status_code == 400
        # "" tira o estado
        client.patch(f"/api/collection/{stitch['id']}", json={"condition": ""})
        assert owned(client)[("crd_3", False, None)][0]["condition"] is None
        # mudar outra coisa não mexe no estado
        client.patch(f"/api/collection/{stitch['id']}", json={"condition": "LP"})
        client.patch(f"/api/collection/{stitch['id']}", json={"foil": True})
        assert owned(client)[("crd_3", True, None)][0]["condition"] == "LP"
        # a carta posta à mão já pode vir com o estado
        ids = client.post("/api/collection", json={"card": "crd_1", "condition": "MP", "qty": 2}).json()["ids"]
        assert {c["condition"] for c in owned(client)[("crd_1", False, None)] if c["id"] in ids} == {"MP"}
        assert client.post("/api/collection", json={"card": "crd_1", "condition": "X"}).status_code == 400


def test_old_database_gets_the_condition_of_each_copy(tmp_path):
    path = tmp_path / "antigo.db"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE collection (id INTEGER PRIMARY KEY AUTOINCREMENT, card_id TEXT NOT NULL, foil INTEGER NOT NULL DEFAULT 0,"
                " run_id INTEGER, added_at TEXT NOT NULL, user_id INTEGER, scan_uid TEXT, crop TEXT)")
    old.execute("CREATE TABLE trade_items (id INTEGER PRIMARY KEY AUTOINCREMENT, trade_id INTEGER NOT NULL, collection_id INTEGER,"
                " owner_id INTEGER NOT NULL, added_by INTEGER NOT NULL, card_id TEXT NOT NULL, foil INTEGER NOT NULL DEFAULT 0,"
                " lang TEXT, refused INTEGER NOT NULL DEFAULT 0, added_at TEXT NOT NULL)")
    old.execute("INSERT INTO collection(card_id, added_at) VALUES ('crd_1', '2026-10-01')")
    old.execute("PRAGMA user_version = 33")
    old.commit()
    old.close()
    con = db.connect(path)
    assert {"condition", "condition_by"} <= {r[1] for r in con.execute("PRAGMA table_info(collection)")}
    assert "condition" in {r[1] for r in con.execute("PRAGMA table_info(trade_items)")}
    assert con.execute("SELECT condition FROM collection").fetchone()[0] is None  # a de antes fica sem estado


def test_the_end_of_the_card_in_the_video_is_kept_in_an_old_database(tmp_path):
    """Migração 40: o banco de antes ganha o fim do trecho de cada cópia no vídeo (vazio nas cópias de antes)."""
    path = tmp_path / "old.db"
    con = db.connect(path)
    with con:
        con.execute("INSERT INTO cards(id, set_code, number, sort_number, name, rarity) VALUES ('crd_1', '1', '1', 1, 'Mickey', 'Common')")
        con.execute("INSERT INTO collection(card_id, added_at, video_time) VALUES ('crd_1', '2026-10-01', 4.2)")
    con.execute("ALTER TABLE collection DROP COLUMN video_end")
    con.execute("PRAGMA user_version = 39")
    con.commit()
    con.close()
    con = db.connect(path)
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
    assert tuple(con.execute("SELECT video_time, video_end FROM collection").fetchone()) == (4.2, None)
