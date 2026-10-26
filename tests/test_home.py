"""O Início: seguir outras contas, o feed do que elas fizeram, as reações, os marcos e os rankings."""

import re
import sqlite3
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from cardline import accounts, auth, collection, db, feed, lists as lists_mod, pipeline, trades
from cardline.collection import register, save_scan
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas  # cada conta entra com a própria sessão


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


@pytest.fixture
def people(settings):
    """O dono (perfil público), a amiga (perfil privado) e uma terceira conta (pública), com duas cartas no catálogo."""
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    friend = auth.upsert_user(con, "amiga@teste.dev", "Amiga Souza")
    third = auth.upsert_user(con, "outra@teste.dev", "Outra Lima")
    auth.set_profile(con, friend.id, public=False)
    with con:
        con.executemany("INSERT INTO cards(id, set_code, number, name, rarity, usd, usd_foil) VALUES (?, '1', ?, ?, 'Rare', ?, ?)",
                        [("crd_1", "1", "Elsa", 10.0, 30.0), ("crd_2", "2", "Stitch", 4.0, 9.0)])
    return con, boss, friend, third


def rows(con, sql, *args) -> list[tuple]:
    return [tuple(r) for r in con.execute(sql, args)]


def done_run(settings, con, user_id, cards, paid_usd=None, name="abertura.mp4", kind="abertura", **kw) -> int:
    """Uma pipeline já pronta, com as cartas registradas na coleção."""
    video = settings.root / name
    video.write_bytes(name.encode())
    run_id = pipeline.create_run(settings, video, user_id=user_id, kind=kind, **kw)
    scan = {"duration": 10.0, "sets": ["1"], "scanned_at": db.now(), "cards": [
        {"uid": f"{n:02d}", "card_id": cid, "foil": False, "t": float(n), "pack": pack, "slot": n, "price_usd": price,
         "crop": f"crops/{n:02d}.jpg"} for n, (cid, pack, price) in enumerate(cards, 1)]}
    save_scan(pipeline.run_folder(settings, run_id), scan)
    register(con, run_id, scan)
    with con:
        con.execute("UPDATE runs SET status = 'done', paid_usd = ?, finished_at = ? WHERE id = ?", (paid_usd, db.now(), run_id))
    return run_id


def test_following_a_public_profile_is_instant_and_a_private_one_waits_for_the_owner(settings, people):
    con, boss, friend, third = people
    with TestClient(create_app(settings)) as client:
        def as_(user):
            client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))

        as_(third)
        assert client.post("/api/follow/dono").json() == {"follow": "ok"}
        assert client.post("/api/follow/dono").json() == {"follow": "ok"}  # de novo: nada muda, nenhum aviso a mais
        assert client.post("/api/follow/outra").status_code == 400  # o próprio perfil
        # o perfil privado não abre: o pedido espera, e a coleção continua fechada
        assert client.post("/api/follow/amiga").json() == {"follow": "pending"}
        mine = {"X-Cardline-Owner": str(friend.id)}
        assert client.get("/api/collection", headers=mine).status_code == 403
        profile = client.get("/api/profiles/dono").json()
        assert (profile["follow"], profile["followers"], profile["following"]) == ("ok", 1, 0)
        assert client.get("/api/profiles/amiga").json()["follow"] == "pending"
        assert "followers" not in client.get("/api/profiles/amiga").json()  # de quem você não vê, nem os números

        as_(boss)  # o dono soube, uma vez só, com o link do perfil de quem seguiu
        notes = client.get("/api/notifications").json()["items"]
        assert [(n["text"], n["link"]) for n in notes] == [("@outra começou a seguir você.", "/@outra")]

        as_(friend)  # a amiga vê o pedido, aceita, e quem pediu passa a ver o perfil dela
        assert client.get("/api/notifications").json()["items"][0]["text"] == "@outra pediu para seguir você."
        asked = client.get("/api/follows").json()
        assert [p["handle"] for p in asked["requests"]] == ["outra"] and asked["followers"] == []
        assert "email" not in asked["requests"][0]
        assert [p["handle"] for p in client.post(f"/api/followers/{third.id}/accept").json()["followers"]] == ["outra"]
        assert client.post(f"/api/followers/{third.id}/accept").status_code == 404  # o pedido já foi aceito

        as_(third)
        assert client.get("/api/collection", headers=mine).status_code == 200
        assert client.get("/api/notifications").json()["items"][0]["text"] == "@amiga aceitou o seu pedido para seguir."
        assert [p["handle"] for p in client.get("/api/people", params={"q": "am"}).json()] == ["amiga"]  # agora a busca acha

        as_(friend)  # tirar o seguidor tira o acesso
        client.delete(f"/api/followers/{third.id}")
        as_(third)
        assert client.get("/api/collection", headers=mine).status_code == 403

        # o dono pede para seguir a amiga; ela fica pública e o pedido que esperava vira seguir de verdade
        as_(boss)
        assert client.post("/api/follow/amiga").json() == {"follow": "pending"}
        as_(friend)
        client.patch("/api/profile", json={"public": True})
        assert [p["handle"] for p in client.get("/api/follows").json()["followers"]] == ["dono"]

    # a conta excluída sai de quem seguia e de quem era seguido
    accounts.delete(settings, con, third.id)
    assert con.execute("SELECT COUNT(*) FROM follows WHERE ? IN (follower_id, followee_id)", (third.id,)).fetchone()[0] == 0


def test_the_feed_shows_finished_pipelines_of_people_you_follow_and_hides_what_you_cannot_see(settings, people):
    con, boss, friend, third = people
    opened = done_run(settings, con, boss.id, [("crd_1", 1, 8.0), ("crd_2", 1, 3.0)], paid_usd=6.0)
    hidden = done_run(settings, con, friend.id, [("crd_2", 1, 4.0)], name="amiga.mp4")
    partner = done_run(settings, con, boss.id, [("crd_1", 1, 8.0)], name="parceiro.mp4", partner_video=True)
    with con:  # publicada: no YouTube (dá para tocar no card), no Instagram privado e no TikTok programado para depois
        con.executemany("INSERT INTO posts(run_id, network, post_id, url, via, privacy, posted_at, scheduled_at) VALUES (?, ?, ?, ?, 'link', ?, ?, ?)",
                        [(opened, "youtube", "abcdefghijk", "https://youtu.be/abcdefghijk", "public", db.now(), None),
                         (opened, "instagram", "1", "https://www.instagram.com/reel/XyZ/", "private", db.now(), None),
                         (opened, "tiktok", "2", "https://www.tiktok.com/@d/video/2", None, db.now(), "2099-01-01T00:00:00Z")])
    with TestClient(create_app(settings)) as client:
        def as_(user):
            client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))

        as_(third)
        assert client.get("/api/feed").json()["items"] == []  # não segue ninguém nem fez nada
        everyone = client.get("/api/feed", params={"scope": "todos"}).json()["items"]
        # o perfil público aparece; o privado da amiga e a cópia para os parceiros, não
        assert [x["run"] for x in everyone] == [opened]
        card = everyone[0]
        assert (card["kind"], card["run_kind"], card["cards"], card["packs"], card["paid_usd"]) == ("run", "abertura", 2, 1, 6.0)
        assert (card["value_open"], card["value_now"]) == (11.0, 14.0)
        assert (card["best"]["name"], card["best"]["price"]) == ("Elsa", 8.0)
        assert list(card["posts"]) == ["youtube"] and card["posts"]["youtube"]["post_id"] == "abcdefghijk"
        # o carrossel começa pela carta que mais valia na abertura, e cada uma diz se dá para pedir numa negociação
        assert [(x["name"], x["price"], x["state"]) for x in card["slides"]] == [("Elsa", 8.0, "free"), ("Stitch", 3.0, "free")]
        assert {k: card["slides"][0][k] for k in ("now", "opened", "set", "number", "rarity")} == {
            "now": 10.0, "opened": 8.0, "set": "1", "number": "1", "rarity": "Rare"}
        assert (card["slides"][0]["condition"], card["slides"][0]["media"]) == (None, [])  # o exemplar: o estado e as fotos
        assert card["lists"] == [] and card["more"] == 0
        elsa = card["slides"][0]
        assert client.post("/api/trades/items", json={"owner": boss.id, "card": "crd_1", "copy_id": elsa["copy"]}).status_code == 201
        again = client.get("/api/feed", params={"scope": "todos"}).json()["items"][0]
        assert [x["state"] for x in again["slides"]] == ["trade", "free"]
        assert card["cover"][0].endswith("crops/01.jpg") and card["user"] == {
            "id": boss.id, "handle": "dono", "name": "Dono Silva", "picture": None}
        client.post("/api/follow/dono")
        assert [x["run"] for x in client.get("/api/feed").json()["items"]] == [opened]

        # a reação: a primeira avisa o dono; tirar e pôr de novo não avisa outra vez
        event = card["id"]
        assert client.post(f"/api/events/{event}/reaction", json={"on": True}).json() == {"reactions": 1, "reacted": True}
        client.post(f"/api/events/{event}/reaction", json={"on": False})
        client.post(f"/api/events/{event}/reaction", json={"on": True})
        friend_card = con.execute("SELECT id FROM events WHERE run_id = ?", (hidden,)).fetchone()["id"]
        assert client.post(f"/api/events/{friend_card}/reaction", json={"on": True}).status_code == 404  # perfil privado
        # o perfil de uma conta só (o Início de quem visita) mostra os cards dela
        assert [x["run"] for x in client.get("/api/activity", headers={"X-Cardline-Owner": str(boss.id)}).json()["items"]] == [opened]

        as_(boss)
        assert {x["state"] for x in client.get("/api/feed").json()["items"][0]["slides"]} == {"own"}  # as suas: sem botão
        notes = [n for n in client.get("/api/notifications").json()["items"] if n["kind"] == "reaction"]
        assert [(n["text"], n["link"]) for n in notes] == [
            (f"@outra reagiu com 🔥 à sua abertura #{opened} de Lorcana.", f"#/pipelines/{opened}")]
        assert client.get("/api/feed").json()["items"][0]["reacted"] is False  # a reação é de quem vê

    # reprocessar não cria outro card nem muda a hora; excluir a pipeline tira o card
    first = con.execute("SELECT created_at FROM events WHERE run_id = ?", (opened,)).fetchone()[0]
    with con:
        con.execute("UPDATE runs SET finished_at = '2099-01-01T00:00:00+00:00' WHERE id = ?", (opened,))
    feed.sync_runs(con)
    assert rows(con, "SELECT created_at FROM events WHERE run_id = ?", opened) == [(first,)]
    assert con.execute("SELECT 1 FROM events WHERE run_id = ?", (partner,)).fetchone() is None
    with con:
        con.execute("DELETE FROM runs WHERE id = ?", (opened,))
    assert con.execute("SELECT COUNT(*) FROM events WHERE run_id = ?", (opened,)).fetchone()[0] == 0


def test_a_registration_into_a_list_names_the_list(settings, people):
    con, boss, friend, third = people
    deck = lists_mod.create(con, boss.id, "lorcana", "Charizard", "deck")
    done_run(settings, con, boss.id, [("crd_1", 0, 8.0)], kind="cadastro", lists=[deck])
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, third.id))
        [card] = client.get("/api/feed", params={"scope": "todos"}).json()["items"]
        assert (card["run_kind"], card["cards"], card["lists"]) == ("cadastro", 1, [{"id": deck, "name": "Charizard", "kind": "deck"}])


def test_milestones_and_list_progress_become_cards_once(settings, people):
    con, boss, *_ = people
    day = lambda n: (date.today() - timedelta(days=n)).isoformat()  # noqa: E731
    with con:  # o primeiro dia no jogo só marca; depois, passar de 100 cartas e de US$ 250 vira card (o maior número)
        con.executemany("INSERT INTO user_values(user_id, game, day, cards_usd, sealed_usd, cards, recorded_at) VALUES (?, 'lorcana', ?, ?, ?, ?, ?)",
                        [(boss.id, day(2), 120.0, None, 90, day(2)), (boss.id, day(1), 200.0, 60.0, 130, day(1))])
    feed.value_milestones(con, boss.id, "lorcana", day(2))
    assert con.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
    feed.value_milestones(con, boss.id, "lorcana", day(1))
    feed.value_milestones(con, boss.id, "lorcana", day(1))
    assert rows(con, "SELECT kind, ref FROM events ORDER BY kind") == [("cards", "100"), ("value", "250")]

    # a lista: na primeira conferência só marca o que já tinha; o avanço depois vira card (só o maior, se passou de dois)
    with con:
        con.executemany("INSERT INTO cards(id, set_code, number, name, rarity, usd) VALUES (?, '3', ?, ?, 'Common', 1.0)",
                        [(f"l_{n}", str(n), f"Carta {n}") for n in range(12)])
    list_id = lists_mod.create(con, boss.id, "lorcana", "Comuns")
    lists_mod.add_cards(con, boss.id, list_id, [(f"l_{n}", 1) for n in range(12)])
    collection.add_copies(con, boss.id, "l_0", False, None, 1)
    feed.check_lists(con, boss.id)
    assert rows(con, "SELECT ref, silent FROM events WHERE kind = 'list'") == [(f"{list_id}:0", 1)]
    for n in range(1, 7):
        collection.add_copies(con, boss.id, f"l_{n}", False, None, 1)
    db.record_value(con, boss.id)  # a coleção mudou: confere as listas
    assert rows(con, "SELECT ref, silent FROM events WHERE kind = 'list' ORDER BY id") == [
        (f"{list_id}:0", 1), (f"{list_id}:25", 1), (f"{list_id}:50", 0)]
    with con:
        con.execute("UPDATE cards SET image_normal = 'https://cartas.example/' || id WHERE id LIKE 'l_%'")
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        items = client.get("/api/feed").json()["items"]
        got = {x["kind"]: x for x in items}
        assert (got["list"]["name"], got["list"]["pct"], got["list"]["have"], got["list"]["total"]) == ("Comuns", 50, 7, 12)
        # ao fundo do story, até nove cartas da lista: as que a pessoa tem primeiro, depois as que faltam
        assert [x["have"] for x in got["list"]["bg"]] == [True] * 7 + [False] * 2
        assert got["cards"]["n"] == 100 and got["value"]["usd"] == 250


def test_rankings_show_everyone_who_did_not_turn_them_off_and_mark_your_own_position(settings, people):
    con, boss, friend, third = people
    today = date.today()
    with con:
        con.execute("INSERT INTO sets(code, id, name, game, booster) VALUES ('9', '9', 'Set Grande', 'lorcana', 1)")
        con.executemany("INSERT INTO cards(id, set_code, number, name, rarity, usd) VALUES (?, '9', ?, ?, 'Common', ?)",
                        [(f"g_{n}", str(n), f"Grande {n}", 2.0) for n in range(20)])
        # uma semana atrás, as cartas grandes valiam metade: quem já as tinha valorizou 100%
        con.executemany("INSERT INTO price_history(card_id, day, usd) VALUES (?, ?, 1.0)",
                        [(f"g_{n}", (today - timedelta(days=9)).isoformat()) for n in range(20)])
    for n in range(10):
        collection.add_copies(con, third.id, f"g_{n}", False, None, 1)
    with con:
        con.execute("UPDATE collection SET added_at = ? WHERE user_id = ?", ((today - timedelta(days=8)).isoformat(), third.id))
    # a terceira abre 3 boosters por US$ 12 e tira US$ 24 (sorte 2×); o dono abre 1 booster (menos que o mínimo)
    done_run(settings, con, third.id, [("crd_1", 1, 18.0), ("crd_2", 2, 3.0), ("crd_2", 3, 3.0)], paid_usd=12.0)
    done_run(settings, con, boss.id, [("crd_1", 1, 9.0)], paid_usd=4.0, name="dono.mp4")
    db.record_value(con)
    assert con.execute("SELECT COUNT(*) FROM users WHERE ranked = 1").fetchone()[0] == 3  # a chave vem ligada
    with TestClient(create_app(settings)) as client:
        def as_(user):
            client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))

        def board(key, **params):
            data = client.get("/api/rankings", params={"game": "lorcana", "scope": "todos", **params}).json()
            return next(b for b in data["boards"] if b["key"] == key)

        as_(boss)  # o dono desliga a chave (no menu da foto): ele se vê, marcado como só dele; os outros não o veem
        assert client.patch("/api/profile", json={"ranked": False}).json()["ranked"] is False
        valor = board("valor")
        assert [(r["user"]["handle"], r["me"]) for r in valor["rows"]] == [("outra", False), ("dono", True)]
        assert valor["me"] == {"rank": 2, "hidden": True}
        assert board("valor", scope="seguindo")["rows"][0]["user"]["handle"] == "dono"  # não segue ninguém: só ele
        sorte = board("sorte")
        assert [(r["user"]["handle"], r["score"], r["packs"]) for r in sorte["rows"]] == [("outra", 2.0, 3)]
        assert [(r["user"]["handle"], r["name"], r["score"]) for r in board("puxada")["rows"]] == [("outra", "Elsa", 18.0), ("dono", "Elsa", 9.0)]
        valoriz = board("valorizacao")["rows"]
        assert [(r["user"]["handle"], r["score"], r["change"]) for r in valoriz] == [("outra", 1.0, 10.0)]
        assert [(r["user"]["handle"], r["have"], r["total"]) for r in board("set")["rows"]] == [("outra", 10, 20)]
        assert client.get("/api/rankings", params={"game": "xadrez"}).status_code == 400

        as_(third)
        assert [r["user"]["handle"] for r in board("valor")["rows"]] == ["outra"]
        as_(boss)
        assert client.patch("/api/profile", json={"ranked": True}).json()["ranked"] is True
        as_(third)
        assert [r["user"]["handle"] for r in board("puxada")["rows"]] == ["outra", "dono"]
        # o perfil privado da amiga, com a chave ligada, só aparece para quem a vê
        done_run(settings, con, friend.id, [("crd_1", 1, 50.0)], paid_usd=4.0, name="amiga.mp4")
        assert "amiga" not in [r["user"]["handle"] for r in board("puxada")["rows"]]


def test_old_database_gets_the_rankings_switch_on_and_the_cards_of_what_already_happened(settings, people):
    con, boss, *_ = people
    run_id = done_run(settings, con, boss.id, [("crd_1", 1, 8.0)])
    with con:
        con.executemany("INSERT INTO user_values(user_id, game, day, cards_usd, cards, recorded_at) VALUES (?, 'lorcana', ?, ?, ?, ?)",
                        [(boss.id, "2026-10-01", 50.0, 10, "2026-10-01T10:00:00-03:00"),
                         (boss.id, "2026-10-02", 600.0, 20, "2026-10-02T10:00:00-03:00")])
        con.execute("DELETE FROM events")
    # o users de antes, sem a chave dos rankings (o DROP COLUMN do SQLite não aceita os comentários do esquema)
    cols = ", ".join(r[1] for r in con.execute("PRAGMA table_info(users)") if r[1] != "ranked")
    ddl = con.execute("SELECT sql FROM sqlite_master WHERE name = 'users'").fetchone()[0]
    ddl = re.sub(r"\n\s*ranked\s[^\n]*", "", ddl).replace("prefs      TEXT,", "prefs      TEXT").replace("TABLE users", "TABLE users_old", 1)
    con.execute("PRAGMA foreign_keys = OFF")
    con.executescript(f"{ddl}; INSERT INTO users_old SELECT {cols} FROM users; DROP TABLE users;"
                      " ALTER TABLE users_old RENAME TO users;")
    con.execute("PRAGMA user_version = 42")
    con.close()
    con = db.connect(settings.db_path)
    # a coluna nasce (43) e todas as contas passam a aparecer nos rankings (44: a chave vem ligada)
    assert rows(con, "SELECT DISTINCT ranked FROM users") == [(1,)]
    assert rows(con, "SELECT kind, ref, created_at FROM events ORDER BY id") == [
        ("run", str(run_id), con.execute("SELECT finished_at FROM runs WHERE id = ?", (run_id,)).fetchone()[0]),
        ("value", "500", "2026-10-02T10:00:00-03:00")]
    assert isinstance(con, sqlite3.Connection)


def test_a_finished_trade_shows_both_sides_to_who_can_see_both_people(settings, people):
    con, boss, friend, third = people
    collection.add_copies(con, boss.id, "crd_1", False, None, 1)
    collection.add_copies(con, third.id, "crd_2", True, None, 1)
    trade, _ = trades.add_item(con, third.id, boss.id, "crd_1", False, None)  # a terceira quer a Elsa do dono
    trades.add_item(con, third.id, third.id, "crd_2", True, None, partner_id=boss.id)  # e oferece o Stitch foil
    for who in (third, boss):
        trades.agree(con, who.id, trade, trades.version(con, trade))
    with TestClient(create_app(settings)) as client:
        def as_(user):
            client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))

        def trade_cards(**params):
            return [x for x in client.get("/api/feed", params=params).json()["items"] if x["kind"] == "trade"]

        # a amiga segue só a terceira (a outra ponta da troca): o card aparece, com o que cada um entregou
        as_(friend)
        client.post("/api/follow/outra")
        [card] = trade_cards()
        assert card["trade"] == trade and card["user"]["handle"] == "outra"
        sides = {sd["user"]["handle"]: sd for sd in card["sides"]}
        assert [(i["name"], i["price"]) for i in sides["dono"]["gives"]] == [("Elsa", 10.0)]
        assert [(i["name"], i["foil"], i["price"]) for i in sides["outra"]["gives"]] == [("Stitch", True, 9.0)]
        assert sides["outra"]["usd"] == 9.0
        # a reação avisa as duas pessoas da troca
        assert client.post(f"/api/events/{card['id']}/reaction", json={"on": True}).json()["reactions"] == 1
        for who in (boss, third):
            as_(who)
            texts = [n["text"] for n in client.get("/api/notifications").json()["items"] if n["kind"] == "reaction"]
            other = "outra" if who is boss else "dono"
            assert texts == [f"@amiga reagiu com 🔥 à sua troca com @{other}."]

        # o dono fica privado: quem não o vê não vê a troca, nem pelo perfil da terceira
        auth.set_profile(con, boss.id, public=False)
        as_(friend)
        assert trade_cards() == [] and trade_cards(scope="todos") == []
        mine = {"X-Cardline-Owner": str(third.id)}
        assert [x for x in client.get("/api/activity", headers=mine).json()["items"] if x["kind"] == "trade"] == []


def test_comments_float_on_the_card_notify_the_owner_and_can_be_removed(settings, people):
    con, boss, friend, third = people
    opened = done_run(settings, con, boss.id, [("crd_1", 1, 8.0)])
    hidden = done_run(settings, con, friend.id, [("crd_2", 1, 4.0)], name="amiga.mp4")
    feed.sync_runs(con)
    ev = con.execute("SELECT id FROM events WHERE run_id = ?", (opened,)).fetchone()["id"]
    private = con.execute("SELECT id FROM events WHERE run_id = ?", (hidden,)).fetchone()["id"]
    with TestClient(create_app(settings)) as client:
        def as_(user):
            client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))

        as_(third)
        assert client.post(f"/api/events/{ev}/comments", json={"text": "   "}).status_code == 400
        assert client.post(f"/api/events/{ev}/comments", json={"text": "x" * 281}).status_code == 400
        said = client.post(f"/api/events/{ev}/comments", json={"text": "Que  Elsa linda!"}).json()
        assert [(c["text"], c["user"]["handle"], c["can_delete"]) for c in said] == [("Que Elsa linda!", "outra", True)]
        assert client.post(f"/api/events/{private}/comments", json={"text": "oi"}).status_code == 404  # perfil privado
        # o card leva a contagem e os últimos comentários (os balões)
        card = client.get("/api/feed", params={"scope": "todos"}).json()["items"][0]
        assert card["comments"] == 1 and [c["text"] for c in card["recent"]] == ["Que Elsa linda!"]
        for n in range(9):  # dez por minuto, no máximo
            client.post(f"/api/events/{ev}/comments", json={"text": f"mais {n}"})
        assert client.post(f"/api/events/{ev}/comments", json={"text": "demais"}).status_code == 429

        as_(boss)  # o dono soube e apaga o comentário de outra pessoa no card dele
        notes = [n["text"] for n in client.get("/api/notifications").json()["items"] if n["kind"] == "comment"]
        assert notes[-1] == f"@outra comentou na sua abertura #{opened} de Lorcana: “Que Elsa linda!”"
        first = client.get(f"/api/events/{ev}/comments").json()[0]
        assert first["can_delete"] is True
        assert len(client.delete(f"/api/comments/{first['id']}").json()) == 9

        as_(friend)  # quem não é dono nem escreveu não apaga
        other = client.get(f"/api/events/{ev}/comments").json()[0]
        assert other["can_delete"] is False and client.delete(f"/api/comments/{other['id']}").status_code == 403

    accounts.delete(settings, con, third.id)  # a conta excluída leva os comentários dela
    assert con.execute("SELECT COUNT(*) FROM comments").fetchone()[0] == 0


def test_find_people_lists_who_was_here_recently_and_milestones_bring_the_chart_and_the_cards(settings, people):
    con, boss, friend, third = people
    with con:  # a amiga (privada) e a terceira acessaram; o dono vê só quem ele pode ver
        con.execute("UPDATE users SET last_seen = ? WHERE id IN (?, ?)", (db.now(), friend.id, third.id))
        con.execute("UPDATE users SET last_seen = '2020-01-01T00:00:00+00:00' WHERE id = ?", (boss.id,))
    collection.add_copies(con, boss.id, "crd_1", True, None, 1)
    with con:
        con.execute("UPDATE cards SET image_normal = 'https://cartas.example/elsa.avif' WHERE id = 'crd_1'")
    day = lambda n: (date.today() - timedelta(days=n)).isoformat()  # noqa: E731
    with con:
        con.executemany("INSERT INTO user_values(user_id, game, day, cards_usd, cards, recorded_at) VALUES (?, 'lorcana', ?, ?, ?, ?)",
                        [(boss.id, day(2), 80.0, 1, day(2)), (boss.id, day(1), 120.0, 1, day(1))])
    feed.value_milestones(con, boss.id, "lorcana", day(1))
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        recent = client.get("/api/people/recent").json()
        assert [(p["handle"], p["follow"]) for p in recent] == [("outra", None)] and "last_seen" not in recent[0]
        client.post("/api/follow/outra")
        assert client.get("/api/people/recent").json()[0]["follow"] == "ok"
        # o marco vem com a linha do valor até o dia dele e as cartas da pessoa ao fundo
        [card] = [x for x in client.get("/api/feed").json()["items"] if x["kind"] == "value"]
        assert card["usd"] == 100 and [p["v"] for p in card["chart"]] == [80.0, 120.0] and card["bg"] == ["https://cartas.example/elsa.avif"]
