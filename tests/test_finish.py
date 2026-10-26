"""Os acabamentos de cada impressão pelo catálogo: a que só existe foil, a que nunca é foil e a holo do Pokémon."""
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from cardline import db, foilvision, scan
from cardline.config import Settings
from cardline.server import create_app


def row(cid: str, game: str, rarity: str, raw: dict | None = None) -> dict:
    return {"id": cid, "game": game, "set_code": "x", "number": cid[-1], "name": cid, "rarity": rarity, "usd": 1.0,
            "raw": json.dumps(raw) if raw is not None else None}


MAGIC = {"both": {"finishes": ["nonfoil", "foil"]}, "normal": {"finishes": ["nonfoil"]}, "foil": {"finishes": ["foil"]},
         "etched": {"finishes": ["etched"]}}
POKEMON = {  # as variantes do TCGdex
    "blastoise": {"variants": {"normal": False, "holo": True, "reverse": False}},  # o Blastoise ex: só holo
    "pikachu": {"variants": {"normal": True, "holo": False, "reverse": True}},
    "plain": {"variants": {"normal": True, "holo": False, "reverse": False}},
    "reverse": {"variants": {"normal": False, "holo": False, "reverse": True}},
}


def test_each_source_tells_the_finishes_of_a_printing():
    assert [db.finish_of(row("m", "magic", "rare", v)) for v in MAGIC.values()] == ["both", "normal", "foil", "foil"]
    assert [db.finish_of(row("p", "pokemon", "Double rare", v)) for v in POKEMON.values()] == ["holo", "both", "normal", "foil"]
    assert db.finish_of(row("l", "lorcana", "Enchanted")) == "foil" and db.finish_of(row("l", "lorcana", "Rare")) == "both"
    assert db.finish_of(row("m", "magic", "rare", {})) is None  # sem o dado, não se sabe


def test_the_finish_is_kept_when_an_update_does_not_bring_it(tmp_path):
    con = db.connect(Settings(root=tmp_path).db_path)
    db.upsert_card_rows(con, [row("m1", "magic", "rare", MAGIC["foil"])], db.now())
    db.upsert_card_rows(con, [{**row("m1", "magic", "rare"), "usd": 2.0}], db.now())  # só o preço
    assert db.card(con, "m1")["finish"] == "foil"
    db.upsert_card_rows(con, [row("p1", "pokemon", "Double rare", POKEMON["blastoise"])], db.now())
    con.execute("UPDATE cards SET finish = NULL WHERE id = 'p1'")
    db._card_finishes(con)  # a migração tira do que a fonte já tinha trazido
    assert db.card(con, "p1")["finish"] == "holo"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    settings = Settings(root=tmp_path)
    con = db.connect(settings.db_path)
    db.upsert_card_rows(con, [row("p_blastoise", "pokemon", "Double rare", POKEMON["blastoise"]),
                              row("p_pikachu", "pokemon", "Common", POKEMON["pikachu"]),
                              row("m_promo", "magic", "rare", MAGIC["foil"]), row("m_plain", "magic", "rare", MAGIC["normal"])], db.now())
    con.commit()
    with TestClient(create_app(settings)) as c:
        yield c


def owned(client) -> dict:
    return {(o["card"], o["foil"]): len(o["copies"]) for o in client.get("/api/collection").json()["owned"]}


def test_the_collection_keeps_the_finishes_the_printing_has(client):
    # o Blastoise ex só sai holo: o "foil" do Pokémon (o reverse holo) ele não tem
    refused = client.post("/api/collection", json={"card": "p_blastoise", "foil": True})
    assert refused.status_code == 400 and "não existe em reverse holo" in refused.json()["detail"]
    assert client.post("/api/collection", json={"card": "p_pikachu", "foil": True}).is_success
    assert client.post("/api/collection", json={"card": "p_blastoise"}).is_success
    assert client.post("/api/collection", json={"card": "m_promo"}).is_success  # a promo só foil entra foil
    assert client.post("/api/collection", json={"card": "m_plain", "foil": True}).status_code == 400
    assert owned(client) == {("p_pikachu", True): 1, ("p_blastoise", False): 1, ("m_promo", True): 1}
    assert client.get("/api/collection").json()["cards"]["p_blastoise"]["finish"] == "holo"  # a página: o selo e a chave


def test_the_pipeline_marks_the_printing_that_only_exists_foil_and_the_hint_skips_the_holo(tmp_path):
    con = db.connect(Settings(root=tmp_path).db_path)
    db.upsert_card_rows(con, [row("p_reverse", "pokemon", "Common", POKEMON["reverse"]), row("m_promo", "magic", "rare", MAGIC["foil"]),
                              row("p_blastoise", "pokemon", "Double rare", POKEMON["blastoise"])], db.now())
    cards = [{"card_id": cid, "rarity": "x", "foil": False, "foil_reason": None, "foil_score": 0.99}
             for cid in ("p_reverse", "p_blastoise")]
    scan._catalog_foils(SimpleNamespace(con=con, cards=cards, game="pokemon"))
    assert (cards[0]["foil"], cards[0]["foil_reason"]) == (True, "catálogo")
    assert cards[1]["foil"] is False and cards[1]["finish"] == "holo"
    assert not foilvision.hint({"cards": cards}, cards[1])  # o brilho da holo não é sugestão de reverse
    # no Magic, a impressão só foil sem a estrela no rodapé é a impressão errada: a pipeline não a marca foil
    promo = [{"card_id": "m_promo", "rarity": "rare", "foil": False, "foil_reason": None}]
    scan._catalog_foils(SimpleNamespace(con=con, cards=promo, game="magic"))
    assert promo[0]["foil"] is False and promo[0]["finish"] == "foil"


def test_the_finishes_stored_before_are_fixed_in_the_pipelines_and_the_collection(tmp_path):
    from cardline import collection

    settings = Settings(root=tmp_path)
    con = db.connect(settings.db_path)
    db.upsert_card_rows(con, [row("p_blastoise", "pokemon", "Double rare", POKEMON["blastoise"]),
                              row("m_promo", "magic", "rare", MAGIC["foil"]), row("p_pikachu", "pokemon", "Common", POKEMON["pikachu"])],
                        db.now())
    run = con.execute("INSERT INTO runs(video, video_name, video_sha1, dir, status, created_at, kind) VALUES ('v', 'v', 'x', 'runs/u1/9', 'done', ?,"
                      " 'cadastro')", (db.now(),)).lastrowid
    con.commit()
    folder = tmp_path / "runs/u1/9"
    folder.mkdir(parents=True)
    scan_json = {"scanned_at": db.now(), "cards": [
        {"uid": "01", "card_id": "p_blastoise", "foil": True, "foil_reason": "manual", "t": 1.0, "pack": None, "slot": 1},
        {"uid": "02", "card_id": "m_promo", "foil": False, "foil_reason": None, "t": 2.0, "pack": None, "slot": 2},
        {"uid": "03", "card_id": "p_pikachu", "foil": True, "foil_reason": "manual", "t": 3.0, "pack": None, "slot": 3}]}
    collection.save_scan(folder, scan_json)
    for c in scan_json["cards"]:
        con.execute("INSERT INTO collection(card_id, foil, price_usd, added_at, run_id, scan_uid) VALUES (?, ?, 1.0, ?, ?, ?)",
                    (c["card_id"], int(c["foil"]), db.now(), run, c["uid"]))
    con.commit()
    preview = collection.fix_finishes(settings)
    assert sorted((c["where"], c["card"], c["foil"]) for c in preview) == [
        ("coleção", "m_promo", (False, True)), ("coleção", "p_blastoise", (True, False)),
        ("pipeline", "m_promo", (False, True)), ("pipeline", "p_blastoise", (True, False))]
    assert collection.load_scan(folder)["cards"][0]["foil"] is True  # sem aplicar, nada muda
    assert {c["card"] for c in collection.fix_finishes(settings, to_foil=False)} == {"p_blastoise"}  # só tirar a foil
    collection.fix_finishes(settings, apply=True)
    assert [c["foil"] for c in collection.load_scan(folder)["cards"]] == [False, True, True]  # o Pikachu tem reverse: fica
    assert [r["foil"] for r in con.execute("SELECT foil FROM collection ORDER BY id")] == [0, 1, 1]
    assert collection.fix_finishes(settings) == [] and list((tmp_path / "data/backups").glob("acabamentos-*.json"))
    # e o registro da pipeline não grava de novo o acabamento impossível de um scan antigo
    collection.register(con, run, {**scan_json, "cards": [{**scan_json["cards"][0], "foil": True}]})
    assert con.execute("SELECT foil FROM collection WHERE card_id = 'p_blastoise'").fetchone()[0] == 0
