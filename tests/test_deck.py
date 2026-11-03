import json

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from cardline import auth, db, deckart, pipeline
from cardline.config import Settings
from cardline.index import image_path
from cardline.server import create_app
from cardline.video import probe

pytestmark = pytest.mark.contas  # cada conta entra com a própria sessão


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)  # a pipeline fica na fila; o teste roda os passos
    monkeypatch.setattr("cardline.catalog.fetch_cards", lambda con, code, langs=(): [])  # os preços do catálogo valem
    # o vídeo curto: a pilha bem rápida e o fim curto (o desenho é o mesmo)
    monkeypatch.setattr(deckart, "PER_CARD", (0.3, 0.3))
    monkeypatch.setattr(deckart, "INTRO", 0.2)
    monkeypatch.setattr(deckart, "FINALE", 0.4)
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


def _card_png(settings, set_code, card_id, color):
    path = image_path(settings, set_code, card_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (63 * 4, 88 * 4), color).save(path, format="PNG")


def test_a_deck_becomes_a_pipeline_with_the_grid_image_the_total_and_the_pile_video(settings):
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    friend = auth.upsert_user(con, "amiga@teste.dev", "Amiga Souza")
    with con:
        con.executemany("INSERT INTO cards(id, set_code, number, sort_number, name, version, rarity, ink, cost, usd, usd_foil)"
                        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [
                            ("jafar", "1", "40", 40, "Jafar", "Wicked Sorcerer", "Common", "Amethyst", 4, 0.5, 2.0),
                            ("mickey", "1", "12", 12, "Mickey Mouse", "Brave Little Tailor", "Rare", "Amber", 8, 3.0, 9.0),
                            ("gaston", "1", "70", 70, "Gaston", "Arrogant Hunter", "Common", "Ruby", 2, 0.25, 1.0)])
    _card_png(settings, "1", "jafar", (150, 60, 200))
    _card_png(settings, "1", "mickey", (230, 180, 40))  # o Gaston fica sem imagem (nem endereço): vai liso, com o nome
    with TestClient(create_app(settings)) as client:
        def as_(user):
            client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))

        as_(boss)
        deck = client.post("/api/lists", json={"game": "lorcana", "name": "Deck do Jafar", "kind": "deck",
                                               "text": "4 Jafar - Wicked Sorcerer\n2 Mickey Mouse - Brave Little Tailor\n1 Gaston - Arrogant Hunter"}).json()["id"]
        colecao = client.post("/api/lists", json={"game": "lorcana", "name": "Épicas"}).json()["id"]
        # a imagem e o vídeo saem de um deck: a coleção não serve, e o deck de outra conta não existe para quem pede
        assert client.post(f"/api/lists/{colecao}/deck-run").status_code == 400
        made = client.post(f"/api/lists/{deck}/deck-run?currency=USD").json()
        assert made["held"] is False
        run_id = made["id"]
        as_(friend)
        assert client.post(f"/api/lists/{deck}/deck-run").status_code == 404
        as_(boss)

        # os passos do deck: ler, preço e gerar (sem identificar, registrar nem narrar)
        run = client.get(f"/api/runs/{run_id}").json()
        assert (run["kind"], [s["label"] for s in run["steps"]]) == ("deck", ["Ler o deck", "Preço das cartas", "Gerar a imagem e o vídeo"])
        assert pipeline.execute(settings, run_id), con.execute("SELECT error FROM runs WHERE id = ?", (run_id,)).fetchone()[0]

        run = client.get(f"/api/runs/{run_id}").json()
        # uma entrada por cópia, para o valor somar certo: 4 x 0,50 + 2 x 3 + 0,25
        assert run["n_cards"] == 7
        assert run["value_open"] == pytest.approx(8.25)
        assert {x["card"] for x in run["cards"]} == {"jafar", "mickey", "gaston"}
        assert "o deck vale US$ 8,25" in next(s["message"] for s in run["steps"] if s["name"] == "prices")
        assert run["image"].endswith("/deck.jpg") and run["overlay"].endswith("/overlay.mp4")
        assert run["post_suggestion"]["title"].startswith("Quanto vale o deck Deck do Jafar?")
        assert run["duplicates"] == []  # o deck não é um registro: não vira "pipeline repetida"
        # o deck não entra na coleção (as cartas são só as da lista)
        assert con.execute("SELECT COUNT(*) FROM collection WHERE user_id = ?", (boss.id,)).fetchone()[0] == 0

        folder = pipeline.run_folder(settings, run_id)
        image = Image.open(folder / "deck.jpg")
        assert image.size == deckart.IMAGE_SIZE
        info = probe(folder / "overlay.mp4")
        assert (info.width, info.height, info.has_audio) == (*deckart.VIDEO_SIZE, True)
        assert (folder / "overlay.jpg").exists()
        # a imagem e o vídeo são o que quem visita vê; a amiga não acha o deck de outra conta pela pipeline
        assert client.get(run["image"]).status_code == 200


def test_the_grid_fits_the_deck_in_the_biggest_cards_and_the_badge_shows_the_copies():
    # 16 cartas no espaço da imagem: 4 por linha, como o print do deck da Lorcana; as 100 do Commander cabem todas
    cols, rows, w = deckart.grid_layout(16, 1000, 950, 14)
    assert (cols, rows) == (4, 4) and w > 150
    cols, rows, _ = deckart.grid_layout(100, 1000, 950, 14)
    assert cols * rows >= 100 and (cols - 1) * rows < 100  # cabe, sem uma coluna sobrando
    # o selo: o número da quantidade em cima do círculo escuro
    from cardline.overlay import Theme

    badge = np.asarray(deckart.qty_badge(4, 60, Theme.of(None)))
    assert badge[30, 30, 3] > 200 and badge[2, 2, 3] == 0  # redondo: o canto é transparente


def test_reading_the_deck_again_keeps_the_price_of_the_day_it_was_read(settings):
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    with con:
        con.execute("INSERT INTO cards(id, set_code, number, sort_number, name, version, rarity, usd) VALUES"
                    " ('jafar', '1', '40', 40, 'Jafar', 'Wicked Sorcerer', 'Common', 0.5)")
    from cardline import lists

    deck = lists.create(con, boss.id, "lorcana", "Deck", "deck")
    lists.set_card(con, boss.id, deck, "jafar", 2)
    run_id = pipeline.create_deck_run(settings, boss.id, deck)
    ctx = pipeline.RunContext(settings, con, run_id)
    pipeline._scan(ctx)
    pipeline._prices(ctx)
    with con:
        con.execute("UPDATE cards SET usd = 9.0 WHERE id = 'jafar'")
    lists.set_card(con, boss.id, deck, "jafar", 3)
    pipeline._scan(ctx)  # ler de novo: a cópia nova entra; as de antes ficam com o preço que tinham
    scan = json.loads((pipeline.run_folder(settings, run_id) / "scan.json").read_text())
    assert [c.get("price_usd") for c in scan["cards"]] == [0.5, 0.5, None]
