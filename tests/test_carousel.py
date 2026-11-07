import io
import json
import zipfile

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from cardline import auth, carousel, db, lists, pipeline
from cardline.config import Settings
from cardline.index import image_path
from cardline.overlay import Theme
from cardline.server import create_app

pytestmark = pytest.mark.contas  # cada conta entra com a própria sessão


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)  # a pipeline fica na fila; o teste roda os passos
    monkeypatch.setattr("cardline.catalog.fetch_cards", lambda con, code, langs=(): [])
    return Settings(root=tmp_path, admin_email="dono@teste.dev", public_url="https://cardline.com.br")


def _item(i: int, qty: int = 1, type_: str = "Character", cost: int | None = None, ink: str = "Amber") -> dict:
    return {"card_id": f"c{i:03d}", "name": f"Carta {i:03d}", "version": None, "qty": qty, "price_usd": 0.1 * i,
            "image": None, "type": type_, "cost": (i % 9) + 1 if cost is None else cost, "ink": ink}


def _coconut_items() -> list[dict]:
    """Um deck Coconut: 60 cartas diferentes, uma de cada, e a do Coconut (c000) com 4 cópias; três tintas."""
    types = ["Character"] * 40 + ["Action"] * 8 + ["Action · Song"] * 4 + ["Item"] * 5 + ["Location"] * 3
    inks = ["Amber", "Steel", "Ruby"]
    return [_item(i, 4 if i == 0 else 1, types[i], ink=inks[i % 3]) for i in range(60)]


def _normal_items() -> list[dict]:
    """Um deck normal: 15 cartas diferentes com 4, 3, 2 e 1 cópias; duas tintas."""
    types = ["Character"] * 9 + ["Action"] * 3 + ["Item"] * 2 + ["Location"]
    return [_item(i, 4 - i % 4, types[i], ink="Amber" if i % 2 else "Steel") for i in range(15)]


def test_the_pages_count_the_real_distinct_cards_of_a_coconut_and_of_a_normal_deck():
    # a primeira página da lista tem o bloco de topo (4 linhas de 6); as seguintes, só a grade (5 linhas de 6)
    lay = carousel.layout(stats=True, qr=False)
    assert (lay.first, lay.rest) == (24, 30)
    # o Coconut: 60 diferentes viram 24 + 30 + 6, e a capa faz 4 páginas ("01 DE 04")
    assert [len(p) for p in carousel.paginate(60, lay.first, lay.rest)] == [24, 30, 6]
    # o normal: 15 diferentes cabem na primeira página
    assert [len(p) for p in carousel.paginate(15, lay.first, lay.rest)] == [15]
    # sem as pílulas e a curva, o bloco de topo fica menor (e não perde cartas)
    assert carousel.layout(stats=False, qr=False).header_h < lay.header_h
    assert carousel.layout(stats=False, qr=False).first >= lay.first
    # com o QR code, a última página guarda uma linha para ele: as que não cabem vão para uma página nova
    assert [len(p) for p in carousel.paginate(15, 18, 30, tail=6)] == [12, 3]
    assert [len(p) for p in carousel.paginate(10, 18, 30, tail=6)] == [10]
    assert [len(p) for p in carousel.paginate(60, 18, 30, tail=6)] == [18, 30, 12]
    # nenhuma carta fica de fora nem repete, em qualquer tamanho de deck
    for n in range(0, 130):
        pages = carousel.paginate(n, 18, 30, tail=6)
        assert [i for p in pages for i in p] == list(range(n))


def test_the_pills_count_the_copies_by_type_in_each_game():
    # Lorcana: a canção é uma ação; o Coconut soma as 4 cópias da carta escolhida
    assert carousel.type_counts("lorcana", _coconut_items()) == [
        ("character", "PERSONAGENS", 43), ("item", "ITENS", 5), ("action", "AÇÕES", 12), ("location", "LOCAIS", 3)]
    assert [n for _, _, n in carousel.type_counts("lorcana", _normal_items())] == [24, 7, 6, 2]
    # Magic: a criatura artefato é criatura, o terreno artefato é terreno, instantânea e feitiço são mágicas
    magic = [{"qty": 4, "type": "Artifact Creature — Golem"}, {"qty": 2, "type": "Instant"}, {"qty": 1, "type": "Sorcery"},
             {"qty": 3, "type": "Artifact Land"}, {"qty": 20, "type": "Basic Land — Island"}, {"qty": 1, "type": "Legendary Planeswalker — Jace"}]
    assert carousel.type_counts("magic", magic) == [("creature", "CRIATURAS", 4), ("spell", "MÁGICAS", 3),
                                                     ("permanent", "PERMANENTES", 1), ("land", "TERRENOS", 23)]
    # Pokémon: três pílulas
    pkm = [{"qty": 4, "type": "Pokemon · Basic"}, {"qty": 3, "type": "Trainer · Supporter"}, {"qty": 10, "type": "Energy · Basic · Normal"}]
    assert [n for _, _, n in carousel.type_counts("pokemon", pkm)] == [4, 3, 10]
    assert carousel.group_label("lorcana", "action", "en") == "ACTIONS"


def test_the_cost_curve_goes_from_1_to_7_plus_and_skips_what_has_no_cost():
    items = [_item(1, 4, cost=0), _item(2, 2, cost=1), _item(3, 3, cost=2), _item(4, 1, cost=7), _item(5, 2, cost=10)]
    assert carousel.cost_curve("lorcana", items) == [("0-1", 6), ("2", 3), ("3", 0), ("4", 0), ("5", 0), ("6", 0), ("7+", 3)]
    # sem custo 0, o primeiro é só "1"
    assert carousel.cost_curve("lorcana", items[1:])[0] == ("1", 2)
    # o Coconut soma as cópias: as 63 cartas na curva
    assert sum(n for _, n in carousel.cost_curve("lorcana", _coconut_items())) == 63
    # os terrenos de Magic ficam fora; o Pokémon não tem custo
    magic = [{"qty": 20, "type": "Basic Land — Island", "cost": 0}, {"qty": 4, "type": "Instant", "cost": 2}]
    assert carousel.cost_curve("magic", magic) == [("1", 0), ("2", 4), ("3", 0), ("4", 0), ("5", 0), ("6", 0), ("7+", 0)]
    assert carousel.cost_curve("pokemon", [{"qty": 4, "type": "Pokemon · Basic", "cost": None}]) is None


def test_the_badge_always_shows_the_copies_and_the_grid_goes_by_cost_then_name():
    assert [carousel.badge_text(n) for n in (1, 2, 4)] == ["1X", "2X", "4X"]
    items = [{"card_id": "a", "name": "Zeta", "cost": 2, "qty": 1}, {"card_id": "b", "name": "alfa", "cost": 2, "qty": 1},
             {"card_id": "c", "name": "Beta", "cost": 1, "qty": 4}, {"card_id": "d", "name": "Sem custo", "cost": None, "qty": 1}]
    assert [x["card_id"] for x in carousel.ordered(items)] == ["c", "b", "a", "d"]
    # a carta de destaque: a mais copiada; empate, a de maior custo
    assert carousel.featured_default(items) == "c"
    assert carousel.featured_default([{**x, "qty": 1} for x in items]) == "a"
    # o subtítulo: o formato e a regra dele, ou o deck do jogo, no idioma escolhido
    coconut = {"key": "coconut", **lists.games.get("lorcana").deck_formats["coconut"]}
    assert carousel.subtitle("lorcana", coconut, "pt") == "COCONUT · 25 LORE"
    assert carousel.subtitle("lorcana", None, "pt") == "DECK DE LORCANA"
    assert carousel.subtitle("magic", None, "en") == "MAGIC DECK"


def test_the_options_are_checked_and_only_the_changes_are_kept():
    assert carousel.clean(None) is None
    assert carousel.clean({"theme": "dark", "stats": True}) is None  # tudo padrão: nada guardado
    assert carousel.clean({"theme": "light", "qr": True, "scale": 2, "lang": "en", "cover": "c001"}) == {
        "theme": "light", "qr": True, "scale": 2, "lang": "en", "cover": "c001"}
    for bad in ({"theme": "roxo"}, {"scale": 3}, {"lang": "es"}, {"qr": "sim"}, {"fundo": "liso"}, {"cover": 12}):
        with pytest.raises(ValueError):
            carousel.clean(bad)


def test_the_coconut_and_the_normal_deck_render_cover_and_list_pages():
    def deck(items, fmt=None, featured=None):
        return carousel.Deck("Steelsong", "lorcana", items, fmt, featured, "dono", "https://cardline.com.br/@dono#/colecao/listas/1")

    coconut = {"key": "coconut", **lists.games.get("lorcana").deck_formats["coconut"]}
    pages = carousel.render(deck(_coconut_items(), coconut, "c000"), Theme(), {})
    assert len(pages) == 4 and all(p.size == (1080, 1440) for p in pages)
    # o tema claro tem o fundo creme; o escuro, o azul do cardline (o canto de baixo, longe das cartas e do texto)
    light = carousel.render(deck(_normal_items()), Theme(), {"theme": "light", "qr": True})
    assert len(light) == 2  # capa + as 15 cartas, com a linha do QR code embaixo (cabem 24 - 6)
    assert np.asarray(light[1])[1430, 540].tolist() == list(carousel.CREAM)
    assert np.asarray(pages[1])[1430, 540].mean() < 60
    # em cima não vai nada (nem a marca nem o @): a faixa de cima da página da lista é só o fundo
    top = np.asarray(light[1])[:40, 300:1000]
    assert (top == np.array(carousel.CREAM)).all()
    # o selo é preto e branco em qualquer tema (o centro dele no canto da primeira carta da grade)
    lay = carousel.layout(True, False)
    d = lay.card_w * 0.36
    cx = carousel.MARGIN + lay.card_w - d * 0.38 - d * 0.3
    cy = carousel.TOP + lay.header_h + lay.card_h - d * 0.38
    for page in (pages[1], light[1]):
        assert np.asarray(page)[round(cy), round(cx)].tolist() == list(carousel.BADGE_FILL)
    # a escala 2 dobra o tamanho
    big = carousel.render(deck(_normal_items()[:3]), Theme(), {"scale": 2, "stats": False})
    assert [p.size for p in big] == [(2160, 2880)] * 2


def test_a_coconut_deck_is_chosen_in_the_list_and_exports_as_a_carousel(settings):
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    friend = auth.upsert_user(con, "amiga@teste.dev", "Amiga Souza")
    cards = [("coco", "Coconut Hero", "Character", 5, "Amber"), ("song", "Big Song", "Action · Song", 3, "Steel"),
             ("hat", "Magic Hat", "Item", 2, "Ruby"), ("cove", "Hidden Cove", "Location", 1, "Amber")]
    with con:
        con.executemany("INSERT INTO cards(id, set_code, number, sort_number, name, version, rarity, ink, type, cost, usd)"
                        " VALUES (?, '1', ?, ?, ?, NULL, 'Common', ?, ?, ?, 0.5)",
                        [(cid, str(i), i, name, ink, t, cost) for i, (cid, name, t, cost, ink) in enumerate(cards)])
    for i, (cid, *_) in enumerate(cards):
        path = image_path(settings, "1", cid)
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (63 * 4, 88 * 4), (60 * i, 120, 200 - 40 * i)).save(path, format="PNG")
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        deck = client.post("/api/lists", json={"game": "lorcana", "name": "Coco", "kind": "deck",
                                               "text": "4 Coconut Hero\n2 Big Song\n1 Magic Hat\n1 Hidden Cove"}).json()["id"]
        meta = {g["key"]: g for g in client.get("/api/meta").json()["games"]}
        assert meta["lorcana"]["deck_formats"] == [{"key": "coconut", "name": "Coconut", "featured": True}]
        assert meta["magic"]["deck_formats"] == []
        # o formato só existe no jogo dele, e a carta do Coconut tem de estar no deck
        assert client.patch(f"/api/lists/{deck}", json={"format": "commander"}).status_code == 400
        assert client.patch(f"/api/lists/{deck}", json={"format": "coconut", "featured": "nada"}).status_code == 400
        assert client.patch(f"/api/lists/{deck}", json={"format": "coconut"}).status_code == 200
        got = next(x for x in client.get("/api/lists?game=lorcana").json()["lists"] if x["id"] == deck)
        assert (got["format"], got["featured"]) == ("coconut", None)
        # o Coconut é singleton: duas Big Song é demais; a carta do Coconut ainda falta escolher
        assert "Escolha a carta do Coconut em “Editar a lista”." in got["warnings"]
        assert any(w.startswith("Big Song: 2 cópias (o máximo é 1 no Coconut)") for w in got["warnings"])
        assert any(w.startswith("Coconut Hero: 4 cópias") for w in got["warnings"])
        assert client.patch(f"/api/lists/{deck}", json={"featured": "coco"}).status_code == 200
        got = next(x for x in client.get("/api/lists?game=lorcana").json()["lists"] if x["id"] == deck)
        assert got["featured"] == "coco"
        assert not any(w.startswith("Coconut Hero") for w in got["warnings"])  # a do Coconut pode ter 4

        # o carrossel começa com as opções do último (sem a capa, que é de um deck)
        auth.save_prefs(con, boss.id, {"carousel": {"theme": "light", "cover": "hat"}})
        run_id = client.post(f"/api/lists/{deck}/deck-run?output=carousel").json()["id"]
        run = client.get(f"/api/runs/{run_id}").json()
        assert run["options"]["carousel"] == {"theme": "light"}
        assert [s["label"] for s in run["steps"]][-1] == "Gerar o carrossel"
        assert pipeline.execute(settings, run_id), con.execute("SELECT error FROM runs WHERE id = ?", (run_id,)).fetchone()[0]
        run = client.get(f"/api/runs/{run_id}").json()
        # 4 cartas diferentes: a capa e uma página da lista
        assert [u.rsplit("/", 1)[-1] for u in run["carousel"]["pages"]] == ["01.png", "02.png"]
        assert run["image"].endswith("/deck.jpg")  # a capa vira a imagem do feed
        page = client.get(run["carousel"]["pages"][1])
        assert page.status_code == 200 and Image.open(io.BytesIO(page.content)).size == (1080, 1440)
        with zipfile.ZipFile(io.BytesIO(client.get(run["carousel"]["zip"]).content)) as z:
            assert z.namelist() == ["01.png", "02.png"]

        # mudar uma opção deixa o carrossel desatualizado e guarda a escolha para o próximo
        assert client.patch(f"/api/runs/{run_id}", json={"carousel": {"scale": 5}}).status_code == 400
        assert client.patch(f"/api/runs/{run_id}", json={"carousel": {"theme": "light", "qr": True, "cover": "song"}}).status_code == 200
        assert client.get(f"/api/runs/{run_id}").json()["status"] == "stale"
        assert auth.prefs(con, boss.id)["carousel"] == {"theme": "light", "qr": True}
        assert pipeline.execute(settings, run_id, from_step="overlay")
        assert len(client.get(f"/api/runs/{run_id}").json()["carousel"]["pages"]) == 2

        # trocar para a imagem tira o carrossel
        client.patch(f"/api/runs/{run_id}", json={"output": "image"})
        assert pipeline.execute(settings, run_id, from_step="overlay")
        run = client.get(f"/api/runs/{run_id}").json()
        assert run["carousel"] is None and run["image"]
        folder = settings.root / con.execute("SELECT dir FROM runs WHERE id = ?", (run_id,)).fetchone()[0]
        assert not (folder / carousel.ZIP_NAME).exists() and not list((folder / carousel.FOLDER).glob("*.png"))

        # a outra conta não muda o formato da lista de quem não é ela
        client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
        assert client.patch(f"/api/lists/{deck}", json={"format": "normal"}).status_code == 404


def test_the_carousel_options_follow_the_run_and_the_format_back_to_normal_drops_the_coconut_card(settings):
    con = db.connect(settings.db_path)
    user = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    with con:
        con.execute("INSERT INTO cards(id, set_code, number, name, type, cost, ink) VALUES ('a', '1', '1', 'A', 'Character', 1, 'Amber')")
    lst = lists.create(con, user.id, "lorcana", "Deck", "deck")
    lists.set_card(con, user.id, lst, "a", 2)
    lists.update(con, user.id, lst, format="coconut", featured="a")
    copy = lists.copy(con, user.id, lists.get(con, user.id, lst))
    assert (lists.get(con, user.id, copy)["format"], lists.get(con, user.id, copy)["featured"]) == ("coconut", "a")
    lists.update(con, user.id, lst, format="normal")
    row = lists.get(con, user.id, lst)
    assert (row["format"], row["featured"], lists.deck_rules(row)["copies"]) == (None, None, 4)
    with pytest.raises(ValueError):  # a coleção não tem formato
        lists.update(con, user.id, lists.create(con, user.id, "lorcana", "Épicas"), format="coconut")
    run_id = pipeline.create_deck_run(settings, user.id, lst, output="carousel", carousel={"lang": "en", "cover": "a"})
    assert json.loads(con.execute("SELECT options FROM runs WHERE id = ?", (run_id,)).fetchone()[0])["carousel"] == {"lang": "en"}


def test_the_schema_48_migration_adds_the_deck_format(tmp_path):
    path = tmp_path / "old.db"
    con = db.connect(path)
    with con:
        con.execute("ALTER TABLE lists DROP COLUMN format")
        con.execute("ALTER TABLE lists DROP COLUMN featured")
        con.execute("PRAGMA user_version = 47")
    con.close()
    con = db.connect(path)
    assert {"format", "featured"} <= {r[1] for r in con.execute("PRAGMA table_info(lists)")}
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION


def test_the_list_pages_use_the_illustrated_background_stretched_only_in_the_plain_middle():
    # um fundo como o do dono: mais quadrado que o 3:4, com a moldura, um enfeite em cima e outro embaixo
    art = Image.new("RGB", (1199, 1312), (70, 8, 85))
    art.paste((253, 246, 242), (14, 14, 1185, 1298))
    art.paste((230, 210, 235), (1000, 60, 1100, 160))  # as estrelas
    art.paste((230, 210, 235), (800, 1100, 1000, 1290))  # o castelo
    bg = np.asarray(carousel.fit_background(art, (1080, 1440)))
    assert bg.shape == (1440, 1080, 3)
    # a moldura continua na beirada, em cima, embaixo e dos lados; os enfeites não esticam
    assert bg[2, 540].tolist() == bg[1437, 540].tolist() == bg[720, 3].tolist() == [70, 8, 85]
    assert bg[100, 945].tolist() == [230, 210, 235]  # as estrelas no mesmo lugar (na escala da largura)
    assert bg[1440 - (1312 - 1200) * 1080 // 1199, 810].tolist() == [230, 210, 235]  # o castelo preso ao rodapé

    deck = carousel.Deck("Steelsong", "lorcana", _normal_items(), page_bg=art)
    pages = carousel.render(deck, Theme(), {})
    # a capa segue o tema (escuro); a página da lista tem o fundo ilustrado, com a moldura roxa
    assert np.asarray(pages[1])[2, 540].tolist() == [70, 8, 85]
    assert np.asarray(pages[0])[2, 540].tolist() != [70, 8, 85]
