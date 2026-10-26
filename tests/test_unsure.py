"""O que o reconhecimento viu sem certeza: fica para conferir, fora da coleção, até a pessoa dizer o que é."""
import numpy as np
import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, notify, pipeline
from cardline.collection import load_scan, save_scan
from cardline.config import Settings
from cardline.foil import missing_rarity
from cardline.pipeline import run_folder
from cardline.scan import _missing_cards, _weak_photo_cards
from cardline.server import create_app

LORCANA = ["Common"] * 6 + ["Uncommon"] * 3 + ["Rare", "Legendary"] + ["Uncommon"]  # a foil incomum no fim


def card(n: int, rarity: str, t: float) -> dict:
    return {"uid": f"{n:02d}", "card_id": f"crd_{n}", "set": "1", "number": str(n), "name": f"Carta {n}",
            "version": None, "rarity": rarity, "foil": False, "t": t, "crop": None, "pack": 1, "slot": n}


def test_the_booster_structure_tells_which_rarity_is_missing():
    full = [card(n, r, n) for n, r in enumerate(LORCANA, 1)]
    assert missing_rarity(full[:2] + full[3:]) == "comum"  # sem uma das 6 comuns
    assert missing_rarity(full[:9] + full[10:]) == "rara ou acima"
    # sem a foil (incomum) ou sem uma incomum, a conta é a mesma: não dá para dizer qual falta
    assert missing_rarity(full[:11]) is None and missing_rarity(full[:7] + full[8:]) is None


def rec(i: int, card_entry: int, inliers: int) -> dict:
    return {"i": i, "matches": [{"card": card_entry, "inliers": inliers, "quad": None}]}


def test_an_opening_short_of_a_card_asks_for_it_where_the_video_has_room():
    # 11 cartas a cada 2 s, menos um buraco de 5 s entre a 3ª e a 4ª, por onde passou de leve uma carta não reconhecida
    starts = [1, 3, 5, 10, 12, 14, 16, 18, 20, 22, 24]
    cards = [card(n, r, t) for n, (r, t) in enumerate(zip(LORCANA[1:], starts), 1)]
    ids = [c["card_id"] for c in cards] + ["crd_fraca", "crd_passou"]
    records = [rec(70, 11, 9), rec(71, 11, 10), rec(72, 0, 80), rec(90, 12, 7)]  # crd_passou: um frame só, não vale
    unsure = _missing_cards(cards, records, lambda e: ids[e], 12, "lorcana", 26.0)
    assert len(unsure) == 1
    u = unsure[0]
    assert (u["reason"], u["rarity"], u["shown"], u["pack_size"], u["t"]) == ("missing", "comum", 11, 12, 7.5)
    assert u["candidates"] == [{"card_id": "crd_fraca", "inliers": 10}]
    # sobrando cartas (13 de 12), o mais provável é uma repetida: nada para conferir
    assert _missing_cards(cards + [card(12, "Rare", 25), card(13, "Rare", 25.5)], records, lambda e: ids[e], 12,
                          "lorcana", 26.0) == []


def test_a_weak_card_in_a_photo_goes_to_check_with_its_crop(tmp_path):
    (tmp_path / "crops").mkdir()
    jpg = np.frombuffer(b"\xff\xd8 recorte", np.uint8)
    grid = [{"card": 0, "inliers": 40, "quad": [[0, 0], [.2, 0], [.2, .3], [0, .3]], "crop": jpg},
            {"card": 1, "inliers": 9, "quad": [[.5, 0], [.7, 0], [.7, .3], [.5, .3]], "crop": jpg}]
    unsure = _weak_photo_cards({"i": 0, "grid": grid}, lambda e: f"crd_{e}", tmp_path)
    assert [(u["uid"], u["reason"], u["crop"]) for u in unsure] == [("f1", "weak", "crops/f01.jpg")]
    assert unsure[0]["candidates"] == [{"card_id": "crd_1", "inliers": 9}]
    assert (tmp_path / "crops/f01.jpg").read_bytes() == jpg.tobytes()


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-06"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-06"))
    return Settings(root=tmp_path)


@pytest.fixture
def run(settings, tmp_path):
    video = tmp_path / "abertura.mp4"
    video.write_bytes(b"fake")
    run_id = pipeline.create_run(settings, video)
    cards = [card(n, r, n * 2.0) for n, r in enumerate(LORCANA[1:], 1)]
    save_scan(run_folder(settings, run_id), {
        "kind": "abertura", "game": "lorcana", "duration": 30.0, "sets": ["1"], "scanned_at": "2026-10-06T12:00:00-03:00",
        "cards": cards, "unsure": [{"uid": "f1", "reason": "missing", "t": 0.5, "crop": None, "rarity": "comum",
                                    "shown": 11, "pack_size": 12, "candidates": [{"card_id": "crd_x", "inliers": 9}]}]})
    con = db.connect(settings.db_path)
    with con:
        con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (run_id,))
        con.execute("UPDATE run_steps SET status = 'done' WHERE run_id = ?", (run_id,))
        con.executemany("INSERT INTO cards(id, set_code, number, name, rarity) VALUES (?, '1', ?, ?, ?)",
                        [(c["card_id"], c["number"], c["name"], c["rarity"]) for c in cards]
                        + [("crd_x", "40", "Carta X", "Common"), ("crd_e", "205", "Carta E", "Enchanted")])
    return run_id


def test_the_page_lists_what_to_check_and_the_choice_enters_the_pipeline(settings, run):
    folder = run_folder(settings, run)
    with TestClient(create_app(settings)) as client:
        detail = client.get(f"/api/runs/{run}").json()
        assert detail["unsure"] == 1 and detail["unsure_items"][0]["candidates"][0]["card_id"] == "crd_x"
        assert "crd_x" in detail["card_info"]  # a sugestão vem com a imagem e o nome
        assert client.get("/api/runs").json()[0]["unsure"] == 1  # a lista de pipelines avisa

        # descartar e trazer de volta não mudam o resultado
        assert client.delete(f"/api/runs/{run}/unsure/f1").status_code == 200
        detail = client.get(f"/api/runs/{run}").json()
        assert detail["unsure"] == 0 and [u["uid"] for u in detail["dismissed"]] == ["f1"] and detail["status"] == "done"
        assert client.post(f"/api/runs/{run}/unsure/f1/restore").status_code == 200

        assert client.post(f"/api/runs/{run}/unsure/f1", json={}).status_code == 400
        assert client.post(f"/api/runs/{run}/unsure/f1", json={"card": "crd_x"}).status_code == 200
        scan = load_scan(folder)
        assert scan["unsure"] == []
        first = scan["cards"][0]  # no começo do vídeo, onde faltava
        assert (first["card_id"], first["manual"], first["from_unsure"], first["slot"]) == ("crd_x", True, "missing", 1)
        detail = client.get(f"/api/runs/{run}").json()
        assert detail["status"] == "stale" and detail["resume_from"] == "prices" and detail["n_cards"] == 12
        assert client.post(f"/api/runs/{run}/unsure/f1", json={"card": "crd_x"}).status_code == 404


def test_a_foil_only_choice_is_foil(settings, run):
    with TestClient(create_app(settings)) as client:
        client.post(f"/api/runs/{run}/unsure/f1", json={"card": "crd_e"})
    c = next(c for c in load_scan(run_folder(settings, run))["cards"] if c["card_id"] == "crd_e")
    assert c["foil"] and c["foil_reason"] == "raridade"


def test_the_finished_notice_says_how_many_to_check(settings, run):
    con = db.connect(settings.db_path)
    with con:
        con.execute("UPDATE runs SET user_id = ? WHERE id = ?", (auth.upsert_user(con, "dono@teste.dev", "Dono").id, run))
    notify.run_finished(con, run, unsure=1)
    text = con.execute("SELECT text FROM notifications ORDER BY id DESC LIMIT 1").fetchone()[0]
    assert text.endswith("1 para conferir.")


def grid_frame(i: int, card_entry: int, inliers: int) -> dict:
    jpg = np.frombuffer(f"recorte {i}".encode(), np.uint8)
    return {"i": i, "grid": [{"card": card_entry, "inliers": inliers, "quad": [[0, 0], [.3, 0], [.3, .4], [0, .4]],
                              "crop": jpg, "sharpness": 1.0}]}


def test_a_card_that_stays_in_view_without_matching_well_goes_to_check(tmp_path):
    from cardline.scan import _segment_grid, _weak_video_cards
    (tmp_path / "crops").mkdir()
    # a carta 0 firma; a 1 fica parada 6 frames, mas o reflexo do holo não deixa passar de 9 pontos; a 2 passa rápido
    records = [grid_frame(i, 0, 40) for i in range(6)] + [grid_frame(i, 1, 9) for i in range(10, 16)] + \
              [grid_frame(i, 2, 9) for i in range(20, 22)]
    weak = []
    events = _segment_grid(records, 10.0, weak=weak)
    assert [ev["card"] for ev in events] == [0] and [ev["card"] for ev in weak] == [1]
    unsure = _weak_video_cards(weak, set(), lambda e: f"crd_{e}", 10.0, tmp_path)
    assert [(u["reason"], u["t"], u["crop"]) for u in unsure] == [("weak", 1.0, "crops/f01.jpg")]
    assert unsure[0]["candidates"] == [{"card_id": "crd_1", "inliers": 9}]
    assert _weak_video_cards(weak, {"crd_1"}, lambda e: f"crd_{e}", 10.0, tmp_path) == []  # já entrou: não volta


def test_the_sets_of_a_pipeline_can_change_and_it_identifies_again(settings, run):
    index = settings.index_dir
    index.mkdir(parents=True, exist_ok=True)
    for code in ("1", "2"):
        (index / f"set-{code}.npz").write_bytes(b"")
    folder = run_folder(settings, run)
    scan = load_scan(folder)
    scan.update(sets=["1"], weak_sets=[{"code": "2", "inliers": 9}, {"code": "1", "inliers": 7}])
    save_scan(folder, scan)
    with TestClient(create_app(settings)) as client:
        detail = client.get(f"/api/runs/{run}").json()
        assert detail["set_hint"] == [] and detail["weak_sets"] == [{"code": "2", "inliers": 9}]  # o já usado não volta
        assert client.patch(f"/api/runs/{run}", json={"sets": ["1", "2"]}).status_code == 400  # abertura: um set só
        assert client.patch(f"/api/runs/{run}", json={"sets": ["9"]}).status_code == 400  # sem índice
        assert client.patch(f"/api/runs/{run}", json={"sets": ["2"]}).status_code == 200
        detail = client.get(f"/api/runs/{run}").json()
        assert detail["set_hint"] == ["2"] and detail["status"] == "stale" and detail["resume_from"] == "scan"
        assert client.patch(f"/api/runs/{run}", json={"sets": []}).status_code == 200  # vazio: acha sozinho
        assert client.get(f"/api/runs/{run}").json()["set_hint"] == []


def test_the_page_brings_the_page_and_the_pocket_of_each_copy(settings, run):
    """A ligação do fichário virtual: a página e o bolso de cada carta e de cada item para conferir descem do scan.json à página."""
    folder = run_folder(settings, run)
    scan = load_scan(folder)
    scan["cards"][0].update(page=2, pocket=[1, 3])
    scan["unsure"][0].update(page=2, pocket=[3, 1])
    save_scan(folder, scan)
    with TestClient(create_app(settings)) as client:
        detail = client.get(f"/api/runs/{run}").json()
    assert (detail["cards"][0]["page"], detail["cards"][0]["pocket"]) == (2, [1, 3])
    assert (detail["unsure_items"][0]["page"], detail["unsure_items"][0]["pocket"]) == (2, [3, 1])
    assert detail["cards"][1]["pocket"] is None
