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
        assert client.post(f"/api/lists/{epics}/bulk", json={"action": "add", "filter": {"rarities": ["Epic"]}}).json() == {"n": 2}
        # o deck colado em texto (compartilhado, para servir junto com as épicas): a linha que não existe volta para a
        # pessoa corrigir
        made = client.post("/api/lists", json={"game": "lorcana", "name": "Deck do Jafar", "kind": "deck", "exclusive": False,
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

        # a lista tem a visibilidade da conta: quem visita vê as duas (pedir "privada" não muda nada), e nas épicas,
        # que tem a Elsa que falta
        as_(boss)
        client.patch(f"/api/lists/{deck}", json={"public": False})
        as_(friend)
        visit = client.get("/api/lists", headers={"X-Cardline-Owner": str(boss.id)}).json()
        assert [x["name"] for x in visit["lists"]] == ["Épicas", "Deck do Jafar"] and "limit" not in visit
        mine_to_offer = client.get(f"/api/lists/{epics}/offers", headers={"X-Cardline-Owner": str(boss.id)}).json()["people"]
        assert [(o["user"]["handle"], o["items"][0]["card"]) for o in mine_to_offer] == [("amiga", "elsa_epic")]

        # tirar uma carta à mão: a Elsa sai das épicas, e volta
        as_(boss)
        client.put(f"/api/lists/{epics}/cards/elsa_epic", json={"qty": 0})
        assert [x["card"] for x in client.get("/api/lists").json()["lists"][0]["cards"]] == ["jafar_epic"]
        client.put(f"/api/lists/{epics}/cards/elsa_epic", json={"qty": 1})
        assert con.execute("SELECT COUNT(*) FROM list_cards WHERE list_id = ?", (epics,)).fetchone()[0] == 2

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


def test_the_list_page_shows_the_catalog_and_adds_or_removes_what_the_filter_shows(settings, people):
    con, boss, friend = people
    with con:  # o texto da carta também conta na busca ("cartas com texto de Mickey")
        con.execute("""UPDATE cards SET raw = '{"text": "When you play this, if you have Mickey Mouse in play, draw a card."}'
                       WHERE id = 'gaston'""")
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        live = client.post("/api/lists", json={"game": "lorcana", "name": "Épicas"}).json()["id"]
        browse = lambda lst, **q: client.get(f"/api/lists/{lst}/browse", params=q).json()  # noqa: E731
        bulk = lambda lst, **b: client.post(f"/api/lists/{lst}/bulk", json=b).json()  # noqa: E731
        # as épicas: as duas, da que vale mais para a que vale menos, nenhuma na lista; o dono tem o Jafar
        seen = browse(live, rarities="Epic")
        assert [(x["card"], x["member"], x["own"]) for x in seen["items"]] == [("jafar_epic", None, 1), ("elsa_epic", None, 0)]
        assert (seen["count"], seen["add"], seen["remove"], seen["add_usd"]) == (2, 2, 0, 35.0)
        assert set(seen["cards"]) == {"jafar_epic", "elsa_epic"}
        # "Adicionar todas" põe as do filtro, e elas ficam; tirar a Elsa à mão a deixa fora
        assert bulk(live, action="add", filter={"rarities": ["Epic"]}) == {"n": 2}
        client.put(f"/api/lists/{live}/cards/elsa_epic", json={"qty": 0})
        assert [x["card"] for x in browse(live, show="in")["items"]] == ["jafar_epic"]
        assert [x["card"] for x in browse(live, rarities="Epic", show="out")["items"]] == ["elsa_epic"]
        # de novo "Adicionar todas" com o mesmo filtro: só a Elsa entra
        assert bulk(live, action="add", filter={"rarities": ["Epic"]}) == {"n": 1}
        # o texto "Mickey" pega o Mickey pelo nome e o Gaston pelo texto da carta; "falta" mostra só o que não tem
        assert sorted(x["card"] for x in browse(live, q="mickey")["items"]) == ["gaston", "mickey"]
        assert [x["card"] for x in browse(live, q="mickey", have="missing")["items"]] == ["gaston"]
        assert bulk(live, action="add", filter={"q": "mickey"}, have="missing") == {"n": 1}
        # "Remover todas" tira as que o filtro mostra
        assert bulk(live, action="remove", filter={"rarities": ["Epic"]}) == {"n": 2}
        got = client.get("/api/lists").json()["lists"][0]
        assert [x["card"] for x in got["cards"]] == ["gaston"] and "live" not in got and "public" not in got
        # "Na lista", sem filtro nenhum, "Remover todas" esvazia a lista
        assert bulk(live, action="remove", show="in") == {"n": 1}
        # em "Todas", o catálogo inteiro não aparece nem entra de uma vez: pede um filtro antes
        assert browse(live)["need_filter"] and browse(live)["items"] == []
        refused = client.post(f"/api/lists/{live}/bulk", json={"action": "add"})
        assert refused.status_code == 400 and "filtro" in refused.json()["detail"]
        assert [x["card"] for x in browse(live, have="have")["items"]] == ["jafar_epic", "mickey", "jafar"]  # "tenho" já é um filtro

        # pedir uma lista viva não muda nada: as cartas entram e ficam
        closed = client.post("/api/lists", json={"game": "lorcana", "name": "Fechada", "live": True}).json()["id"]
        assert bulk(closed, action="add", filter={"rarities": ["Epic"]}) == {"n": 2}
        assert con.execute("SELECT COUNT(*), MAX(live), MAX(rule) FROM list_cards JOIN lists ON lists.id = list_id"
                           " WHERE list_id = ?", (closed,)).fetchone()[:] == (2, 0, None)

        # no deck, a carta entra com as cópias, e a lista colada vira o filtro (a linha desconhecida volta)
        deck = client.post("/api/lists", json={"game": "lorcana", "name": "Deck", "kind": "deck"}).json()["id"]
        pasted = browse(deck, text="2 Jafar - Wicked Sorcerer\n1 Ninguém")
        assert ([(x["card"], x["qty"]) for x in pasted["items"]], pasted["unknown"]) == ([("jafar", 2)], ["1 Ninguém"])
        assert bulk(deck, action="add", text="2 Jafar - Wicked Sorcerer\n1 Ninguém") == {"n": 2}
        # o Jafar épico é a mesma carta do comum, que já está no deck: só a Elsa entra, com 4 cópias
        epics = browse(deck, rarities="Epic", qty=4)["items"]
        assert [(x["card"], x["member"], x["qty"]) for x in epics] == [("jafar_epic", "jafar", 2), ("elsa_epic", None, 4)]
        assert bulk(deck, action="add", filter={"rarities": ["Epic"]}, qty=4) == {"n": 4}

        # a lista de outra pessoa abre para quem vê a coleção (também sem entrar, no perfil público)
        client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
        visit = {"X-Cardline-Owner": str(boss.id)}
        assert client.get(f"/api/lists/{deck}/browse", headers=visit).status_code == 200
        assert client.get(f"/api/lists/{closed}/browse", headers=visit).status_code == 200
        assert client.post(f"/api/lists/{deck}/bulk", json={"action": "remove"}, headers=visit).status_code == 403
        assert client.post(f"/api/lists/{deck}/bulk", json={"action": "remove"}).status_code == 404  # não é dela
        client.cookies.clear()
        assert client.get(f"/api/lists/{deck}/browse", headers=visit).status_code == 200

        # a amiga, vendo a coleção do dono, filtra pelas listas dela (as suas), não pelas do dono
        client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
        client.post("/api/lists", json={"game": "lorcana", "name": "Procuro"})
        mine = client.get("/api/my-lists?game=lorcana").json()["lists"]
        assert [x["name"] for x in mine] == ["Procuro"]


def test_an_exclusive_list_keeps_its_copies_and_the_order_decides_who_gets_them(settings, people):
    con, boss, friend = people
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        new = lambda name, **o: client.post("/api/lists", json={"game": "lorcana", "name": name, **o}).json()["id"]  # noqa: E731
        shared, one, two = new("Compartilhada"), new("Deck 1", kind="deck"), new("Deck 2", kind="deck")
        for lst in (shared, one, two):  # o dono tem um Mickey só
            client.put(f"/api/lists/{lst}/cards/mickey", json={"qty": 1})
        have = lambda: {x["name"]: x["have"] for x in client.get("/api/lists").json()["lists"]}  # noqa: E731
        # o deck nasce exclusivo: o primeiro da ordem fica com o Mickey, e ele não conta em mais nenhuma lista
        assert have() == {"Compartilhada": 0, "Deck 1": 1, "Deck 2": 0}
        # arrastar o Deck 2 para cima: ele passa a pegar o Mickey
        assert client.put("/api/lists/order", json={"ids": [two, shared, one]}).status_code == 200
        assert [x["name"] for x in client.get("/api/lists").json()["lists"]] == ["Deck 2", "Compartilhada", "Deck 1"]
        assert have() == {"Deck 2": 1, "Compartilhada": 0, "Deck 1": 0}
        # os dois decks compartilhados: a mesma cópia volta a servir a todas
        for lst in (one, two):
            client.patch(f"/api/lists/{lst}", json={"exclusive": False})
        assert set(have().values()) == {1}
        # a ordem é só das próprias listas
        client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
        assert client.put("/api/lists/order", json={"ids": [one]}).status_code == 404


def test_the_schema_26_makes_the_lists_exclusive_or_shared_and_ordered(tmp_path):
    path = tmp_path / "antigo.db"
    old = sqlite3.connect(path)
    old.executescript("""CREATE TABLE lists (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, game TEXT NOT NULL,
        kind TEXT NOT NULL DEFAULT 'colecao', name TEXT NOT NULL, rule TEXT, foil_only INTEGER NOT NULL DEFAULT 0,
        public INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
        INSERT INTO lists(user_id, game, name, rule, created_at, updated_at) VALUES (1, 'lorcana', 'Épicas', '[{"rarities": ["Epic"]}]', 'x', 'x');
        INSERT INTO lists(user_id, game, name, created_at, updated_at) VALUES (1, 'lorcana', 'Avulsas', 'x', 'x');
        PRAGMA user_version = 25;""")
    old.close()
    con = db.connect(path)
    # todas continuam compartilhadas, na ordem em que nasceram (e a 27 fecha a que seguia um filtro)
    assert [tuple(r) for r in con.execute("SELECT name, live, rule, exclusive, position FROM lists ORDER BY id")] == [
        ("Épicas", 0, None, 0, 1), ("Avulsas", 0, None, 0, 2)]


def test_the_schema_27_closes_the_live_lists_and_shows_every_list_with_the_account(settings, people):
    con, boss, _ = people
    with con:  # uma lista viva e privada do esquema 26: segue as épicas, e a Elsa foi tirada à mão
        con.execute("INSERT INTO lists(id, user_id, game, name, rule, public, live, created_at, updated_at)"
                    " VALUES (90, ?, 'lorcana', 'Épicas', '[{\"rarities\": [\"Epic\"]}]', 0, 1, 'x', 'x')", (boss.id,))
        con.executemany("INSERT INTO list_cards(list_id, card_id, qty) VALUES (90, ?, ?)", [("elsa_epic", 0), ("mickey", 1)])
        con.execute("PRAGMA user_version = 26")
    con = db.connect(settings.db_path)
    # as cartas de agora ficam à mão, e a lista passa a ter a visibilidade da conta
    assert tuple(con.execute("SELECT rule, live, public FROM lists WHERE id = 90").fetchone()) == (None, 0, 1)
    assert sorted(tuple(r) for r in con.execute("SELECT card_id, qty FROM list_cards WHERE list_id = 90")) == [
        ("jafar_epic", 1), ("mickey", 1)]


def test_a_list_seen_on_another_profile_is_copied_to_your_lists(settings, people):
    con, boss, friend = people
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        deck = client.post("/api/lists", json={"game": "lorcana", "name": "Deck do Jafar", "kind": "deck"}).json()["id"]
        client.put(f"/api/lists/{deck}/cards/jafar", json={"qty": 4})
        client.put(f"/api/lists/{deck}/cards/mickey", json={"qty": 2})
        # a amiga, no perfil do dono, copia o deck: vira uma lista dela, com as mesmas cartas e o que ela tem
        client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
        made = client.post(f"/api/lists/{deck}/copy")
        assert made.status_code == 201
        mine = client.get("/api/lists").json()["lists"]
        assert [(x["id"], x["name"], x["kind"], x["exclusive"]) for x in mine] == [(made.json()["id"], "Deck do Jafar", "deck", True)]
        assert {x["card"]: x["qty"] for x in mine[0]["cards"]} == {"jafar": 4, "mickey": 2}
        assert len(client.get("/api/lists", headers={"X-Cardline-Owner": str(boss.id)}).json()["lists"]) == 1  # a do dono fica
        # de quem não se vê a coleção, não copia; e o limite do plano vale
        auth.set_profile(con, boss.id, public=False)
        assert client.post(f"/api/lists/{deck}/copy").status_code == 404
        auth.set_profile(con, boss.id, public=True)
        for _ in range(2):
            client.post(f"/api/lists/{deck}/copy")
        full = client.post(f"/api/lists/{deck}/copy")
        assert full.status_code == 403 and "3 listas" in full.json()["detail"]


def test_the_schema_28_makes_every_profile_public_and_new_ones_are_born_public(settings, people):
    con, boss, friend = people
    with con:
        con.execute("UPDATE users SET public = 0")
        con.execute("PRAGMA user_version = 27")
    con = db.connect(settings.db_path)
    assert [r["public"] for r in con.execute("SELECT public FROM users")] == [1, 1]
    new = auth.upsert_user(con, "nova@example.com", "Nova", None)
    assert new.public and auth.is_public(con, new.id)


def test_a_tradable_list_does_not_reserve_its_cards_and_the_schema_30_frees_the_old_ones(settings, people):
    con, boss, _ = people
    from cardline import lists
    mine = lists.create(con, boss.id, "lorcana", "Minha", "colecao")  # o padrão é reservar
    free = lists.create(con, boss.id, "lorcana", "Livre", "colecao", tradable=True)
    for lid in (mine, free):
        lists.set_card(con, boss.id, lid, "mickey", 1)
    assert lists.reserved(con, boss.id)  # a Minha reserva o Mickey
    lists.update(con, boss.id, mine, tradable=True)
    assert not lists.reserved(con, boss.id)  # as duas liberadas: o Mickey continua contando, mas livre
    assert lists.summary(con, lists.get(con, boss.id, mine), lists.plan(con, boss.id).have[mine], {})["tradable"] is True
    with con:  # um banco do esquema 29: as listas de hoje viram livres para troca
        con.execute("UPDATE lists SET tradable = 0")
        con.execute("PRAGMA user_version = 29")
    con = db.connect(settings.db_path)
    assert [r[0] for r in con.execute("SELECT tradable FROM lists")] == [1, 1]


def _magic(con, boss):
    """Três cartas de Magic: o dono tem 2 Sol Ring, 1 Path to Exile e nenhum Mind Stone."""
    with con:
        con.executemany("INSERT INTO cards(id, game, set_code, number, sort_number, name, version, rarity, usd, usd_foil)"
                        " VALUES (?, 'magic', 'mtg-c21', ?, ?, ?, '', 'Uncommon', ?, ?)", [
                            ("sol", "1", 1, "Sol Ring", 1.0, 3.0), ("path", "2", 2, "Path to Exile", 3.0, 6.0),
                            ("stone", "3", 3, "Mind Stone", 0.5, 2.0)])
    collection.add_copies(con, boss.id, "sol", False, None, 2)
    collection.add_copies(con, boss.id, "path", False, None, 1)


def test_a_magic_deck_has_a_sideboard_with_its_own_copies_and_progress(settings, people):
    con, boss, _ = people
    from cardline import lists
    _magic(con, boss)
    deck = lists.create(con, boss.id, "magic", "Deck", "deck")
    lists.set_card(con, boss.id, deck, "sol", 1)
    lists.set_card(con, boss.id, deck, "stone", 1)
    lists.set_card(con, boss.id, deck, "sol", 2, side=True)  # o mesmo Sol Ring, no sideboard: precisa de outras cópias
    lists.set_card(con, boss.id, deck, "path", 1, side=True)
    plan = lists.plan(con, boss.id)
    assert plan.have[deck] == {"sol": 1, "stone": 0} and plan.have_side[deck] == {"sol": 1, "path": 1}  # são 2 Sol Ring
    lst = lists.get(con, boss.id, deck)
    got = lists.summary(con, lst, plan.have[deck], {}, plan.have_side[deck])
    assert (got["total"], got["have"], got["has_side"]) == (2, 1, True)
    assert (got["side"]["total"], got["side"]["have"]) == (3, 2)
    assert lists.missing(con, lst, plan.have[deck], plan.have_side[deck]) == {"stone": 1, "sol": 1}  # falta 1 de cada lista
    # as 3 cópias que contam ficam reservadas, e a cópia do sideboard também
    assert len(lists.reserved(con, boss.id)) == 3
    # colar uma lista com SIDEBOARD: cada seção vai para a sua lista, e o comandante depois da linha em branco volta
    other = lists.create(con, boss.id, "magic", "Colado", "deck")
    added, unknown, ignored = lists.import_text(con, boss.id, other, "Deck\n1 Sol Ring\n\nSIDEBOARD:\n1 Path to Exile\n\n1 Mind Stone")
    assert (added, unknown, ignored) == (3, [], [])
    assert lists.members(con, lists.get(con, boss.id, other)) == {"sol": 1, "stone": 1}
    assert lists.members(con, lists.get(con, boss.id, other), True) == {"path": 1}
    copied = lists.copy(con, boss.id, lists.get(con, boss.id, other))  # copiar a lista leva o sideboard junto
    assert lists.members(con, lists.get(con, boss.id, copied), True) == {"path": 1}


def test_only_the_magic_deck_has_a_sideboard(settings, people):
    con, boss, _ = people
    from cardline import lists
    deck = lists.create(con, boss.id, "lorcana", "Deck", "deck")
    mtg_collection = lists.create(con, boss.id, "magic", "Coleção", "colecao")
    for lid in (deck, mtg_collection):
        with pytest.raises(ValueError):
            lists.set_card(con, boss.id, lid, "jafar", 1, side=True)
    # na lista que não tem sideboard, a seção colada fica de fora e é avisada
    added, unknown, ignored = lists.import_text(con, boss.id, deck, "1 Jafar - Wicked Sorcerer\n\nSIDEBOARD:\n1 Mickey Mouse - Brave Little Tailor")
    assert (added, unknown, ignored) == (1, [], ["1 Mickey Mouse - Brave Little Tailor"])
    assert not lists.summary(con, lists.get(con, boss.id, deck), {}, {})["has_side"]


def test_the_sideboard_is_browsed_and_filled_through_the_api(settings, people):
    con, boss, _ = people
    _magic(con, boss)
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        deck = client.post("/api/lists", json={"game": "magic", "name": "Deck", "kind": "deck"}).json()["id"]
        assert client.put(f"/api/lists/{deck}/cards/sol", json={"qty": 1, "side": True}).status_code == 200
        side = client.get(f"/api/lists/{deck}/browse", params={"show": "in", "side": True}).json()
        main = client.get(f"/api/lists/{deck}/browse", params={"show": "in"}).json()
        assert [x["card"] for x in side["items"]] == ["sol"] and main["items"] == []
        # "Adicionar todas" no sideboard: só as cartas que ainda não estão nele
        made = client.post(f"/api/lists/{deck}/bulk", json={"action": "add", "filter": {"q": "o"}, "side": True}).json()
        assert made["n"] == 2  # Path to Exile e Mind Stone: o Sol Ring já está
        lst = [x for x in client.get("/api/lists").json()["lists"] if x["id"] == deck][0]
        assert lst["has_side"] and lst["side"]["total"] == 3 and lst["total"] == 0
        coll = client.post("/api/lists", json={"game": "lorcana", "name": "C", "kind": "colecao"}).json()["id"]
        assert client.put(f"/api/lists/{coll}/cards/jafar", json={"qty": 1, "side": True}).status_code == 400


def test_the_schema_31_creates_the_sideboard_table(settings, people):
    con, boss, _ = people
    with con:
        con.execute("DROP TABLE list_side")
        con.execute("PRAGMA user_version = 30")
    con = db.connect(settings.db_path)
    assert con.execute("SELECT COUNT(*) FROM list_side").fetchone()[0] == 0


def test_a_pasted_deck_with_sideboard_is_split_between_the_two_add_buttons(settings, people):
    con, boss, _ = people
    _magic(con, boss)
    text = "1 Sol Ring\n1 Mind Stone\n\nSIDEBOARD:\n1 Path to Exile"
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        deck = client.post("/api/lists", json={"game": "magic", "name": "Deck", "kind": "deck"}).json()["id"]
        got = client.get(f"/api/lists/{deck}/browse", params={"text": text, "both": True}).json()
        assert (got["add"], got["add_side"], got["count"]) == (2, 1, 3)
        assert {x["card"]: x["board"] for x in got["items"]} == {"sol": "main", "stone": "main", "path": "side"}
        body = {"action": "add", "text": text}
        assert client.post(f"/api/lists/{deck}/bulk", json={**body, "side": True}).json()["n"] == 1  # o botão do side
        assert client.post(f"/api/lists/{deck}/bulk", json=body).json()["n"] == 2  # o botão do deck
        done = client.get(f"/api/lists/{deck}/browse", params={"text": text, "both": True}).json()
        assert (done["add"], done["add_side"]) == (0, 0)
        # sem a seção, a lista colada pode ir para qualquer um dos dois
        plain = client.get(f"/api/lists/{deck}/browse", params={"text": "1 Sol Ring", "both": True}).json()
        assert plain["items"][0]["board"] is None and plain["items"][0]["in_side"]


def test_a_card_the_owner_has_but_another_exclusive_list_holds_is_busy_not_missing(settings, people):
    """Dois decks exclusivos pedem a mesma carta e o dono tem uma cópia só: a de cima fica com ela, e para a de baixo a carta
    não é "faltante", é "em uso em outra lista" (tem, mas não o bastante)."""
    con, boss, _ = people
    from cardline import lists
    _magic(con, boss)  # 2 Sol Ring, 1 Path to Exile, nenhum Mind Stone
    first = lists.create(con, boss.id, "magic", "Moxfield", "deck")
    second = lists.create(con, boss.id, "magic", "Dwarfs", "deck")
    for lid in (first, second):
        lists.set_card(con, boss.id, lid, "path", 1)   # uma cópia, dois decks
        lists.set_card(con, boss.id, lid, "sol", 1)    # duas cópias, dois decks: cabe nos dois
        lists.set_card(con, boss.id, lid, "stone", 1)  # nenhuma cópia: falta de verdade
    plan = lists.plan(con, boss.id)
    assert plan.have[first] == {"path": 1, "sol": 1, "stone": 0} and plan.have[second] == {"path": 0, "sol": 1, "stone": 0}
    assert plan.busy.get(first, {}) == {}  # a de cima não tem nada preso noutra lista
    assert plan.busy[second] == {"path": {first: 1}}  # só o Path to Exile; o Mind Stone não existe na coleção

    def summary(lid):
        lst = con.execute("SELECT * FROM lists WHERE id = ?", (lid,)).fetchone()
        prices = {r["id"]: r for r in con.execute("SELECT * FROM cards")}
        return lists.summary(con, lst, plan.have[lid], prices, plan.have_side.get(lid, {}), plan.busy.get(lid, {}), plan.busy_side.get(lid, {}))
    top, low = summary(first), summary(second)
    assert (top["have"], top["busy"], top["busy_in"]) == (2, 0, [])
    assert (low["have"], low["busy"], low["total"]) == (1, 1, 3) and low["busy_in"] == [{"id": first, "name": "Moxfield", "n": 1}]
    cards = {x["card"]: x for x in low["cards"]}
    assert (cards["path"]["have"], cards["path"]["busy"], cards["path"]["busy_in"]) == (0, 1, [first])
    assert (cards["sol"]["busy"], cards["stone"]["busy"]) == (0, 0)
    # a página da lista (browse) diz o mesmo de cada carta: tem, está em outra lista, ou falta
    lst = con.execute("SELECT * FROM lists WHERE id = ?", (second,)).fetchone()
    items = {x["card"]: x for x in lists.browse(con, lst, show="in")["items"]}
    assert (items["path"]["have"], items["path"]["own"], items["path"]["busy"]) == (0, 1, 1)
    assert (items["sol"]["busy"], items["stone"]["own"], items["stone"]["busy"]) == (0, 0, 0)


def test_each_copy_says_which_lists_it_stays_in(settings, people):
    """Nas listas, o dono escolhe o exemplar: o Jafar comum mais novo vai para o deck; o mais antigo sai da coleção."""
    con, boss, friend = people
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        deck = client.post("/api/lists", json={"game": "lorcana", "name": "Deck", "kind": "deck", "exclusive": True}).json()["id"]
        album = client.post("/api/lists", json={"game": "lorcana", "name": "Coleção", "exclusive": False}).json()["id"]
        jafars = [r[0] for r in con.execute("SELECT id FROM collection WHERE card_id = 'jafar' ORDER BY id")]

        def placed() -> dict[int, list]:
            mine = client.get("/api/collection").json()["owned"]
            return {x["id"]: x["placed"] for o in mine for x in o["copies"] if x["id"] in jafars}

        def want(lst) -> dict[str, int]:
            got = next(x for x in client.get("/api/lists?game=lorcana").json()["lists"] if x["id"] == lst)
            return {x["card"]: x["qty"] for x in got["cards"]}

        # pôr o terceiro no deck: a carta entra no deck, com uma cópia, e é este exemplar que fica nela
        assert client.put(f"/api/collection/{jafars[2]}/lists", json={"changes": [{"list": deck, "inside": True}]}).status_code == 200
        assert want(deck) == {"jafar": 1}
        assert placed() == {jafars[0]: [], jafars[1]: [], jafars[2]: [deck]}
        # pôr outro no deck cheio: o deck ganha mais uma cópia (este exemplar), em vez de trocar
        client.put(f"/api/collection/{jafars[1]}/lists", json={"changes": [{"list": deck, "inside": True}]})
        assert want(deck) == {"jafar": 2}
        assert placed() == {jafars[0]: [], jafars[1]: [deck], jafars[2]: [deck]}
        # na coleção a completar (uma de cada), o escolhido toma o lugar do que a reserva automática daria
        client.put(f"/api/collection/{jafars[0]}/lists", json={"changes": [{"list": album, "inside": True}]})
        assert placed()[jafars[0]] == [album]
        # tirar do deck: a lista continua pedindo 2 e pega outro, nunca este. O deck conta pelo nome, então vem o Jafar
        # épico (livre), antes do comum que o dono pôs na coleção
        client.put(f"/api/collection/{jafars[1]}/lists", json={"changes": [{"list": deck, "inside": False}]})
        assert want(deck) == {"jafar": 2}
        assert placed() == {jafars[0]: [album], jafars[1]: [], jafars[2]: [deck]}
        epic = con.execute("SELECT id FROM collection WHERE card_id = 'jafar_epic'").fetchone()[0]
        mine = client.get("/api/collection").json()["owned"]
        assert [x["placed"] for o in mine for x in o["copies"] if x["id"] == epic] == [[deck]]
        # a lista de outra conta ou de outro jogo não serve
        other = client.post("/api/lists", json={"game": "magic", "name": "Magic"}).json()["id"]
        assert client.put(f"/api/collection/{jafars[0]}/lists", json={"changes": [{"list": other, "inside": True}]}).status_code == 400
        assert client.put(f"/api/collection/{jafars[0]}/lists", json={"changes": [{"list": 999, "inside": True}]}).status_code == 404
        # vários toques rápidos chegam juntos, e vale o último de cada lista. O deck é exclusivo (fica sozinho com o
        # exemplar): pôr na coleção depois tira do deck
        r = client.put(f"/api/collection/{jafars[0]}/lists", json={"changes": [
            {"list": album, "inside": False}, {"list": deck, "inside": True}, {"list": album, "inside": True}]})
        assert r.status_code == 200 and placed()[jafars[0]] == [album]
        client.put(f"/api/collection/{jafars[0]}/lists", json={"changes": [{"list": deck, "inside": True}]})
        assert placed()[jafars[0]] == [deck]  # e o contrário: no deck, sai da coleção
        # excluir a lista leva junto a escolha
        client.delete(f"/api/lists/{deck}")
        assert con.execute("SELECT COUNT(*) FROM copy_lists WHERE list_id = ?", (deck,)).fetchone()[0] == 0


def test_old_database_moves_the_pinned_list_to_the_copy_lists(tmp_path):
    path = tmp_path / "antigo.db"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE lists (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, game TEXT NOT NULL,"
                " name TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)")
    old.execute("CREATE TABLE collection (id INTEGER PRIMARY KEY AUTOINCREMENT, card_id TEXT NOT NULL, foil INTEGER NOT NULL DEFAULT 0,"
                " run_id INTEGER, added_at TEXT NOT NULL, user_id INTEGER, scan_uid TEXT, crop TEXT, condition TEXT, condition_by TEXT,"
                " list_pin INTEGER)")
    old.execute("INSERT INTO lists(user_id, game, name, created_at, updated_at) VALUES (1, 'lorcana', 'Deck', '', '')")
    old.execute("INSERT INTO collection(card_id, added_at, user_id, list_pin) VALUES ('jafar', '2026-10-20', 1, 1)")
    old.execute("PRAGMA user_version = 36")
    old.commit()
    old.close()
    con = db.connect(path)
    assert [tuple(r) for r in con.execute("SELECT collection_id, list_id, pin FROM copy_lists")] == [(1, 1, 1)]
