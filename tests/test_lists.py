import sqlite3

import pytest
from fastapi.testclient import TestClient

from cardline import auth, collection, db
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas  # cada conta entra com a própria sessão


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


@pytest.fixture
def people(settings):
    """O dono (administrador) com um Jafar épico, três Jafar comuns (a mesma carta, noutra impressão) e um Mickey; a
    amiga (perfil público, plano grátis) com a Elsa épica e outro Mickey."""
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    friend = auth.upsert_user(con, "amiga@teste.dev", "Amiga Souza")
    auth.set_profile(con, boss.id, public=True)
    auth.set_profile(con, friend.id, public=True)
    with con:
        con.executemany("INSERT INTO cards(id, set_code, number, sort_number, name, version, rarity, ink, usd, usd_foil)"
                        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [
                            ("jafar_epic", "9", "210", 210, "Jafar", "Wicked Sorcerer", "Epic", "Amethyst", 20.0, 20.0),
                            ("elsa_epic", "9", "211", 211, "Elsa", "Snow Queen", "Epic", "Sapphire", 15.0, 15.0),
                            ("jafar", "1", "40", 40, "Jafar", "Wicked Sorcerer", "Common", "Amethyst", 0.1, 1.0),
                            ("mickey", "1", "12", 12, "Mickey Mouse", "Brave Little Tailor", "Rare", "Amber", 2.0, 5.0),
                            ("gaston", "1", "70", 70, "Gaston", "Arrogant Hunter", "Common", "Ruby", 0.2, 1.0)])
    collection.add_copies(con, boss.id, "jafar_epic", True, None, 1)
    collection.add_copies(con, boss.id, "jafar", False, None, 3)
    collection.add_copies(con, boss.id, "mickey", False, None, 1)
    collection.add_copies(con, friend.id, "elsa_epic", True, None, 1)
    collection.add_copies(con, friend.id, "mickey", False, None, 1)
    return con, boss, friend


def test_a_collection_by_filter_and_a_deck_reserve_the_cards_and_list_what_is_missing(settings, people):
    con, boss, friend = people
    with TestClient(create_app(settings)) as client:
        def as_(user):
            client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))

        as_(boss)
        # "todas as épicas": a lista segue o catálogo pelo filtro de raridade
        epics = client.post("/api/lists", json={"game": "lorcana", "name": "Épicas"}).json()["id"]
        assert client.post(f"/api/lists/{epics}/follow", json={"filter": {"rarities": ["Epic"]}}).json() == {"added": 2}
        # o deck colado em texto: a linha que não existe volta para a pessoa corrigir
        made = client.post("/api/lists", json={"game": "lorcana", "name": "Deck do Jafar", "kind": "deck",
                                               "text": "4 Jafar - Wicked Sorcerer\n2x Mickey Mouse - Brave Little Tailor\n1 Coisa Nenhuma"}).json()
        deck = made["id"]
        assert (made["added"], made["unknown"]) == (6, ["1 Coisa Nenhuma"])
        got = {x["id"]: x for x in client.get("/api/lists?game=lorcana").json()["lists"]}
        # a épica: tem o Jafar, falta a Elsa (US$ 15 para completar)
        assert (got[epics]["total"], got[epics]["have"], got[epics]["missing_usd"]) == (2, 1, 15.0)
        # o deck vale o nome: o Jafar épico e os três comuns completam as 4 cópias; falta um Mickey
        assert {x["card"]: (x["qty"], x["have"]) for x in got[deck]["cards"]} == {"jafar": (4, 4), "mickey": (2, 1)}
        assert got[deck]["warnings"] == ["O deck tem 6 cartas: o mínimo é 60."]
        # outra impressão da mesma carta soma na que já está no deck, e uma terceira tinta vira aviso
        client.put(f"/api/lists/{deck}/cards/jafar_epic", json={"qty": 4})
        client.put(f"/api/lists/{deck}/cards/gaston", json={"qty": 1})
        got = {x["id"]: x for x in client.get("/api/lists?game=lorcana").json()["lists"]}
        assert {x["card"] for x in got[deck]["cards"]} == {"jafar", "mickey", "gaston"}
        assert any(w.startswith("3 tintas") for w in got[deck]["warnings"])

        # a mesma cópia serve às duas listas: o Jafar épico conta nas épicas e no deck, e nada fica de fora
        mine = client.get("/api/collection").json()["owned"]
        reserved = sorted((o["card"], bool(x["lists"])) for o in mine for x in o["copies"])
        assert reserved == [("jafar", True)] * 3 + [("jafar_epic", True), ("mickey", True)]
        assert [x["lists"] for o in mine if o["card"] == "jafar_epic" for x in o["copies"]] == [[epics, deck]]

        # quem tem o que falta: a amiga (perfil público) tem a Elsa e um Mickey
        offers = client.get(f"/api/lists/{epics}/offers").json()["people"]
        assert [(o["user"]["handle"], [(x["card"], x["n"]) for x in o["items"]]) for o in offers] == [("amiga", [("elsa_epic", 1)])]
        assert "email" not in offers[0]["user"]
        assert [x["card"] for x in client.get(f"/api/lists/{deck}/offers").json()["people"][0]["items"]] == ["mickey"]

        # a cópia reservada não entra em negociação: nem pedida pela amiga, nem oferecida pelo dono
        as_(friend)
        mickey = {"owner": boss.id, "card": "mickey", "share": True}
        refused = client.post("/api/trades/items", json=mickey)
        assert refused.status_code == 409 and "reservada" in refused.json()["detail"]
        # quem olha vê que a cópia é reservada, sem saber em qual lista
        seen = client.get("/api/collection", headers={"X-Cardline-Owner": str(boss.id)}).json()["owned"]
        assert {o["card"]: [x["locked"] for x in o["copies"]] for o in seen}["mickey"] == [True]
        assert "lists" not in seen[0]["copies"][0]
        # o dono libera o Mickey: ele continua contando no deck, mas agora pode ser pedido
        as_(boss)
        copy = next(x["id"] for o in mine if o["card"] == "mickey" for x in o["copies"])
        assert client.put(f"/api/collection/{copy}/tradable", json={"tradable": True}).status_code == 200
        freed = next(x for o in client.get("/api/collection").json()["owned"] if o["card"] == "mickey" for x in o["copies"])
        assert (freed["lists"], freed["freed"]) == (None, True)
        assert {x["card"]: x["have"] for x in client.get("/api/lists").json()["lists"][1]["cards"]}["mickey"] == 1
        as_(friend)
        assert client.post("/api/trades/items", json=mickey).status_code == 201

        # o deck fica privado: quem visita vê só as épicas, e nelas, que tem a Elsa que falta
        as_(boss)
        client.patch(f"/api/lists/{deck}", json={"public": False})
        as_(friend)
        visit = client.get("/api/lists", headers={"X-Cardline-Owner": str(boss.id)}).json()
        assert [x["name"] for x in visit["lists"]] == ["Épicas"] and "limit" not in visit
        assert client.get(f"/api/lists/{deck}/offers", headers={"X-Cardline-Owner": str(boss.id)}).status_code == 404
        mine_to_offer = client.get(f"/api/lists/{epics}/offers", headers={"X-Cardline-Owner": str(boss.id)}).json()["people"]
        assert [(o["user"]["handle"], o["items"][0]["card"]) for o in mine_to_offer] == [("amiga", "elsa_epic")]

        # tirar uma carta do filtro à mão: a Elsa sai das épicas, e volta
        as_(boss)
        client.put(f"/api/lists/{epics}/cards/elsa_epic", json={"qty": 0})
        assert [x["card"] for x in client.get("/api/lists").json()["lists"][0]["cards"]] == ["jafar_epic"]
        client.put(f"/api/lists/{epics}/cards/elsa_epic", json={"qty": 1})
        assert con.execute("SELECT COUNT(*) FROM list_cards WHERE list_id = ?", (epics,)).fetchone()[0] == 0

        # o plano grátis tem até 3 listas; o administrador, sem limite
        as_(friend)
        for n in range(3):
            assert client.post("/api/lists", json={"game": "lorcana", "name": f"Lista {n}"}).status_code == 201
        full = client.post("/api/lists", json={"game": "lorcana", "name": "Mais uma"})
        assert full.status_code == 403 and "3 listas" in full.json()["detail"]
        assert client.get("/api/lists").json()["limit"] == 3
        # a lista é só de quem criou
        assert client.delete(f"/api/lists/{epics}").status_code == 404
        as_(boss)
        assert client.get("/api/lists").json()["limit"] is None
        assert client.delete(f"/api/lists/{deck}").status_code == 200
        assert con.execute("SELECT COUNT(*) FROM list_cards WHERE list_id = ?", (deck,)).fetchone()[0] == 0


def test_the_schema_25_adds_the_lists_and_the_freed_copy(tmp_path):
    path = tmp_path / "antigo.db"
    old = sqlite3.connect(path)
    old.executescript("""CREATE TABLE collection (id INTEGER PRIMARY KEY, card_id TEXT NOT NULL, foil INTEGER NOT NULL DEFAULT 0,
        run_id INTEGER, pack INTEGER, slot INTEGER, video_time REAL, price_usd REAL, added_at TEXT NOT NULL, user_id INTEGER,
        lang TEXT, scan_uid TEXT, edited_at TEXT, trade_id INTEGER);
        INSERT INTO collection(card_id, added_at) VALUES ('crd_1', '2026-10-01');
        PRAGMA user_version = 24;""")
    old.close()
    con = db.connect(path)
    assert "tradable" in {r[1] for r in con.execute("PRAGMA table_info(collection)")}
    assert con.execute("SELECT tradable FROM collection").fetchone()[0] is None  # nenhuma cópia nasce liberada
    assert con.execute("SELECT COUNT(*) FROM lists").fetchone()[0] == 0


def test_the_builder_previews_each_block_and_adds_it_at_once(settings, people):
    con, boss, friend = people
    with con:  # o texto da carta também conta na busca ("cartas com texto de Mickey")
        con.execute("""UPDATE cards SET raw = '{"text": "When you play this, if you have Mickey Mouse in play, draw a card."}'
                       WHERE id = 'gaston'""")
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        col = client.post("/api/lists", json={"game": "lorcana", "name": "Minha coleção"}).json()["id"]
        # a prévia das épicas: as duas, da que vale mais para a que vale menos, nenhuma na lista ainda
        seen = client.post(f"/api/lists/{col}/preview", json={"filter": {"rarities": ["Epic"]}}).json()
        assert [x["card"] for x in seen["items"]] == ["jafar_epic", "elsa_epic"]
        assert (seen["count"], seen["new"], seen["usd"]) == (2, 2, 35.0) and set(seen["cards"]) == {"jafar_epic", "elsa_epic"}
        # o bloco segue o catálogo, sem a Elsa (tocada na prévia); a prévia seguinte já mostra o Jafar na lista
        assert client.post(f"/api/lists/{col}/follow", json={"filter": {"rarities": ["Epic"]}, "exclude": ["elsa_epic"]}).json() == {"added": 1}
        assert [x["in_list"] for x in client.post(f"/api/lists/{col}/preview", json={"filter": {"rarities": ["Epic"]}}).json()["items"]] == [True, False]
        # outro bloco: o texto "Mickey" pega o Mickey pelo nome e o Gaston pelo texto da carta; entra como cartas avulsas
        mickey = client.post(f"/api/lists/{col}/preview", json={"filter": {"q": "mickey"}}).json()
        assert sorted(x["card"] for x in mickey["items"]) == ["gaston", "mickey"]
        assert client.post(f"/api/lists/{col}/add", json={"cards": [{"card": "mickey"}, {"card": "gaston"}]}).json() == {"added": 2}
        got = client.get("/api/lists").json()["lists"][0]
        assert sorted(x["card"] for x in got["cards"]) == ["gaston", "jafar_epic", "mickey"] and got["rules"] == [{"rarities": ["Epic"]}]
        # deixar de seguir as épicas tira o Jafar, e as cartas avulsas ficam
        assert client.delete(f"/api/lists/{col}/rules/0").status_code == 200
        assert sorted(x["card"] for x in client.get("/api/lists").json()["lists"][0]["cards"]) == ["gaston", "mickey"]
        assert con.execute("SELECT COUNT(*) FROM list_cards WHERE qty = 0").fetchone()[0] == 0  # a Elsa tirada não precisa mais da linha

        # no deck, o filtro entra com as cópias de cada carta, e a lista colada mostra a prévia antes de entrar
        deck = client.post("/api/lists", json={"game": "lorcana", "name": "Deck", "kind": "deck"}).json()["id"]
        assert client.post(f"/api/lists/{deck}/follow", json={"filter": {"rarities": ["Epic"]}}).status_code == 400
        epics = client.post(f"/api/lists/{deck}/preview", json={"filter": {"rarities": ["Epic"]}, "qty": 4}).json()["items"]
        assert [x["qty"] for x in epics] == [4, 4]
        assert client.post(f"/api/lists/{deck}/add", json={"cards": epics}).json() == {"added": 8}
        pasted = client.post(f"/api/lists/{deck}/preview", json={"text": "2 Jafar - Wicked Sorcerer\n1 Ninguém"}).json()
        # o Jafar comum é a mesma carta do épico que já está no deck
        assert (pasted["items"], pasted["unknown"]) == ([{"card": "jafar", "qty": 2, "in_list": True}], ["1 Ninguém"])
        client.post(f"/api/lists/{deck}/add", json={"cards": pasted["items"]})
        assert {x["card"]: x["qty"] for x in client.get("/api/lists").json()["lists"][1]["cards"]} == {"jafar_epic": 6, "elsa_epic": 4}

        # a amiga, vendo a coleção do dono, filtra pelas listas dela (as suas), não pelas do dono
        client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
        client.post("/api/lists", json={"game": "lorcana", "name": "Procuro"})
        mine = client.get("/api/my-lists?game=lorcana").json()["lists"]
        assert [x["name"] for x in mine] == ["Procuro"]
