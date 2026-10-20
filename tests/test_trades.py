import sqlite3

import pytest
from fastapi.testclient import TestClient

from cardline import accounts, auth, collection, db, notify, pipeline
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
    """O dono (perfil público, com uma Elsa de abertura e uma avulsa), a amiga (perfil privado, com um Stitch) e uma
    terceira conta."""
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    friend = auth.upsert_user(con, "amiga@teste.dev", "Amiga Souza")
    third = auth.upsert_user(con, "outra@teste.dev", "Outra Lima")
    auth.set_profile(con, boss.id, public=True)
    auth.set_profile(con, friend.id, public=False)
    auth.set_profile(con, third.id, public=False)
    with con:
        con.executemany("INSERT INTO cards(id, set_code, number, name, rarity, usd, usd_foil) VALUES (?, '1', ?, ?, 'Rare', ?, ?)",
                        [("crd_1", "1", "Elsa", 10.0, 30.0), ("crd_2", "2", "Stitch", 4.0, 9.0)])
    video = settings.root / "abertura.mp4"
    video.write_bytes(b"x")
    run_id = pipeline.create_run(settings, video, user_id=boss.id)
    scan = {"duration": 10.0, "sets": ["1"], "scanned_at": "2026-10-01T10:00:00-03:00", "cards": [
        {"uid": "01", "card_id": "crd_1", "foil": False, "t": 1.0, "pack": 1, "slot": 1, "price_usd": 8.0}]}
    save_scan(pipeline.run_folder(settings, run_id), scan)
    register(con, run_id, scan)
    collection.add_copies(con, boss.id, "crd_1", False, None, 1)
    collection.add_copies(con, friend.id, "crd_2", False, None, 1)
    return con, boss, friend, third, run_id, scan


def owned(con, user_id) -> list[tuple]:
    return sorted((r["card_id"], r["run_id"] is not None, r["trade_id"] is not None) for r in con.execute(
        "SELECT * FROM collection WHERE user_id = ?", (user_id,)))


def test_two_collectors_negotiate_until_both_agree_and_the_cards_change_hands(settings, people):
    con, boss, friend, third, run_id, scan = people
    elsa = {"owner": boss.id, "card": "crd_1"}
    with TestClient(create_app(settings)) as client:
        def as_(user):
            client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))

        # a amiga vê o perfil público do dono e tem interesse na Elsa; o perfil dela é privado, então a negociação
        # só abre se ela compartilhar a conta com o dono (a página pergunta antes)
        as_(friend)
        asked = client.post("/api/trades/items", json=elsa)
        assert asked.status_code == 428 and asked.json()["detail"]["share"] is True
        assert con.execute("SELECT COUNT(*) FROM trades").fetchone()[0] == 0
        first = client.post("/api/trades/items", json={**elsa, "share": True})
        assert first.status_code == 201
        trade = first.json()["trade"]
        # o compartilhamento aparece para ela com o nome do dono, nunca o e-mail
        assert client.get("/api/shares").json()["mine"] == [{"user": {"id": boss.id, "handle": boss.handle,
                                                                    "name": boss.name, "picture": None}}]
        # as duas Elsas caem na mesma negociação, e a próxima já não pergunta
        assert client.post("/api/trades/items", json=elsa).json()["trade"] == trade
        assert client.post("/api/trades/items", json=elsa).status_code == 409  # não há uma terceira cópia
        # a coleção de quem não compartilhou não abre para interesse, nem dá para oferecer a quem você não vê
        assert client.post("/api/trades/items", json={"owner": third.id, "card": "crd_2"}).status_code == 403
        assert client.post("/api/trades/items", json={"owner": friend.id, "card": "crd_2", "partner": third.id}).status_code == 403
        # ela oferece o Stitch dela na mesma negociação
        offer = client.post("/api/trades/items", json={"owner": friend.id, "card": "crd_2", "partner": boss.id})
        assert offer.json()["trade"] == trade
        # a coleção do dono, vista por ela, diz que as cópias estão na negociação dela
        seen = client.get("/api/collection", headers={"X-Cardline-Owner": str(boss.id)}).json()
        assert [c["trade"] for o in seen["owned"] for c in o["copies"]] == [trade, trade]

        # o dono vê a negociação: recebe o Stitch, entrega as duas Elsas, e é a vez dele
        as_(boss)
        listed = client.get("/api/trades").json()
        assert [(t["id"], t["waiting"], t["other"]["handle"]) for t in listed] == [(trade, "me", "amiga")]
        assert "email" not in listed[0]["other"]
        # a capa da linha: os itens que mais valem, dos dois lados (as duas Elsas dele, depois o Stitch dela)
        assert [x["card"] for x in listed[0]["cover"]] == ["crd_1", "crd_1", "crd_2"]
        assert set(listed[0]["card_info"]) == {"crd_1", "crd_2"}
        detail = client.get(f"/api/trades/{trade}").json()
        # a negociação leva o link da coleção dela, que agora ele vê
        assert (detail["other"]["visible"], detail["other"]["sees_me"]) == (True, True)
        assert client.get("/api/collection", headers={"X-Cardline-Owner": str(friend.id)}).status_code == 200
        assert client.get("/api/auth/me").json()["shared_with_me"][0]["handle"] == friend.handle
        assert (detail["give"], detail["receive"]) == ({"n": 2, "usd": 20.0}, {"n": 1, "usd": 4.0})
        avulsa = next(i for i in detail["items"] if i["owner"] == boss.id and i["copy"] != detail["items"][0]["copy"])
        stitch = next(i for i in detail["items"] if i["owner"] == friend.id)
        # ele não negocia a Elsa avulsa; não pode tirar a carta que ela ofereceu, e ela não decide pela carta dele
        assert client.patch(f"/api/trades/{trade}/items/{avulsa['id']}", json={"refused": True}).status_code == 200
        assert client.delete(f"/api/trades/{trade}/items/{stitch['id']}").status_code == 403
        old = detail["version"]
        detail = client.get(f"/api/trades/{trade}").json()
        assert detail["give"] == {"n": 1, "usd": 10.0} and detail["version"] != old

        as_(friend)
        assert client.patch(f"/api/trades/{trade}/items/{avulsa['id']}", json={"refused": False}).status_code == 403
        assert client.post(f"/api/trades/{trade}/agree", json={"version": detail["version"]}).json() == {"done": False}
        assert client.get(f"/api/trades/{trade}").json()["waiting"] == "other"

        as_(third)  # para quem não está nela, a negociação não existe
        assert client.get(f"/api/trades/{trade}").status_code == 404
        assert client.post(f"/api/trades/{trade}/refuse").status_code == 404

        # os avisos: o dono soube das 4 coisas que a amiga fez, num aviso só (não leu entre uma e outra)
        as_(boss)
        notes = client.get("/api/notifications").json()
        assert notes["unread"] == 1
        assert notes["items"][0]["text"] == "@amiga aceitou a troca: falta o seu aceite."
        assert notes["items"][0]["count"] == 4 and notes["items"][0]["link"] == f"#/negociacoes/{trade}"
        assert client.post("/api/notifications/read").json() == {"unread": 0}
        as_(friend)
        mine = client.get("/api/notifications").json()["items"]
        assert [n["text"] for n in mine] == ["@dono não negocia Elsa."]
        as_(boss)
        stale = client.post(f"/api/trades/{trade}/agree", json={"version": old})
        assert stale.status_code == 409 and "mudou" in stale.json()["detail"]
        assert client.post(f"/api/trades/{trade}/agree", json={"version": detail["version"]}).json() == {"done": True}

    assert notify.of(con, friend.id)[0]["text"].startswith("@dono aceitou, e a troca foi concluída")
    # a Elsa da abertura foi para a amiga, o Stitch para o dono; a avulsa recusada ficou
    assert owned(con, boss.id) == [("crd_1", False, False), ("crd_2", False, True)]
    assert owned(con, friend.id) == [("crd_1", False, True)]
    assert con.execute("SELECT status FROM trades WHERE id = ?", (trade,)).fetchone()[0] == "done"
    received = con.execute("SELECT price_usd FROM collection WHERE user_id = ?", (friend.id,)).fetchone()[0]
    assert received == 10.0  # entra pelo preço de hoje
    # reprocessar a abertura do dono não traz de volta a Elsa que foi trocada
    register(con, run_id, scan)
    assert owned(con, boss.id) == [("crd_1", False, False), ("crd_2", False, True)]
    assert con.execute("SELECT reason FROM collection_out WHERE run_id = ?", (run_id,)).fetchone()[0] == "troca"


def test_any_side_ends_the_negotiation_and_changes_ask_for_a_new_agreement(settings, people):
    con, boss, friend, third, run_id, scan = people
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
        trade = client.post("/api/trades/items", json={"owner": boss.id, "card": "crd_1", "share": True}).json()["trade"]
        version = client.get(f"/api/trades/{trade}").json()["version"]
        assert client.post(f"/api/trades/{trade}/agree", json={"version": version}).json() == {"done": False}

        # o dono tira a cópia da coleção: ela fica indisponível e o aceite da amiga não vale mais
        item = client.get(f"/api/trades/{trade}").json()["items"][0]
        collection.remove_copy(con, boss.id, item["copy"])
        detail = client.get(f"/api/trades/{trade}").json()
        assert detail["items"][0]["available"] is False and detail["agreed"]["me"] is False
        nothing = client.post(f"/api/trades/{trade}/agree", json={"version": detail["version"]})
        assert nothing.status_code == 400  # sem carta disponível, não há troca

        assert client.post(f"/api/trades/{trade}/refuse").status_code == 200
        assert client.get(f"/api/trades/{trade}").json()["status"] == "refused"
        assert client.post(f"/api/trades/{trade}/refuse").status_code == 409
        # ela para de compartilhar: o próximo interesse pergunta de novo e abre outra negociação
        assert client.delete(f"/api/shares/user/{boss.id}").json()["mine"] == []
        assert client.post("/api/trades/items", json={"owner": boss.id, "card": "crd_1"}).status_code == 428
        client.post("/api/trades/items", json={"owner": boss.id, "card": "crd_1", "share": True})
        again = client.get("/api/trades").json()[0]["id"]
        assert again != trade

    # a conta excluída leva as negociações dela; a coleção do outro fica
    accounts.delete(settings, con, friend.id)
    assert con.execute("SELECT COUNT(*) FROM trades").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM trade_items").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM shares").fetchone()[0] == 0
    assert owned(con, boss.id) == [("crd_1", False, False)]  # a avulsa (a da abertura saiu antes)


def test_sealed_boosters_are_negotiated_too(settings, people):
    con, boss, friend, third, run_id, scan = people
    with con:  # o dono tem 3 boosters do set 1, um deles já aberto: 2 fechados
        lot = con.execute("INSERT INTO sealed(product_id, set_code, name, qty, opened, usd, added_at, user_id)"
                          " VALUES (77, '1', 'Booster Pack', 3, 1, 5.0, '2026-10-01', ?)", (boss.id,)).lastrowid
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
        booster = {"owner": boss.id, "sealed": lot, "share": True}
        trade = client.post("/api/trades/items", json=booster).json()["trade"]
        assert client.post("/api/trades/items", json=booster).json()["trade"] == trade
        assert client.post("/api/trades/items", json=booster).status_code == 409  # só 2 fechados
        assert client.post("/api/trades/items", json={"owner": boss.id}).status_code == 400  # nem carta nem selado
        seen = client.get("/api/sealed", headers={"X-Cardline-Owner": str(boss.id)}).json()["items"]
        assert (seen[0]["trade"], seen[0]["in_trade"]) == (trade, 2)
        detail = client.get(f"/api/trades/{trade}").json()
        assert detail["receive"] == {"n": 2, "usd": 10.0}
        assert client.get("/api/trades").json()[0]["cover"] == [{"image": None}, {"image": None}]  # sem foto no teste
        assert detail["items"][0]["name"] == "Booster Pack" and detail["items"][0]["card"] is None
        assert client.post(f"/api/trades/{trade}/agree", json={"version": detail["version"]}).json() == {"done": False}

        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        # o dono abre um booster nesse meio tempo: só sobra 1, e o aceite pede a versão nova
        with con:
            con.execute("UPDATE sealed SET opened = 2 WHERE id = ?", (lot,))
        detail = client.get(f"/api/trades/{trade}").json()
        assert [i["available"] for i in detail["items"]] == [True, False] and detail["receive"]["n"] == 0
        assert detail["give"] == {"n": 1, "usd": 5.0}
        assert client.post(f"/api/trades/{trade}/agree", json={"version": detail["version"]}).json() == {"done": False}
        client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
        assert client.post(f"/api/trades/{trade}/agree", json={"version": detail["version"]}).json() == {"done": True}

    # um booster passou para a amiga; o do dono fica com os abertos (o histórico das pipelines), sem nenhum fechado
    assert tuple(con.execute("SELECT qty, opened FROM sealed WHERE id = ?", (lot,)).fetchone()) == (2, 2)
    got = con.execute("SELECT product_id, name, qty, opened, usd FROM sealed WHERE user_id = ?", (friend.id,)).fetchall()
    assert [tuple(r) for r in got] == [(77, "Booster Pack", 1, 0, 5.0)]


def test_old_database_gets_the_trades(tmp_path):
    import sqlite3

    path = tmp_path / "antigo.db"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE collection (id INTEGER PRIMARY KEY AUTOINCREMENT, card_id TEXT NOT NULL, foil INTEGER,"
                " run_id INTEGER, pack INTEGER, slot INTEGER, video_time REAL, price_usd REAL, added_at TEXT NOT NULL,"
                " user_id INTEGER, lang TEXT, scan_uid TEXT, edited_at TEXT)")
    old.execute("INSERT INTO collection(card_id, foil, added_at) VALUES ('crd_1', 0, '2026-10-01')")
    old.execute("PRAGMA user_version = 17")
    old.commit()
    old.close()
    con = db.connect(path)
    assert con.execute("SELECT trade_id FROM collection").fetchone()[0] is None
    assert con.execute("SELECT COUNT(*) FROM trades").fetchone()[0] == 0


def test_old_database_gets_sealed_negotiations(tmp_path):
    import sqlite3

    path = tmp_path / "antigo.db"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE trade_items (id INTEGER PRIMARY KEY AUTOINCREMENT, trade_id INTEGER NOT NULL,"
                " collection_id INTEGER, owner_id INTEGER NOT NULL, added_by INTEGER NOT NULL, card_id TEXT NOT NULL,"
                " foil INTEGER NOT NULL DEFAULT 0, lang TEXT, refused INTEGER NOT NULL DEFAULT 0, added_at TEXT NOT NULL)")
    old.execute("PRAGMA user_version = 19")
    old.commit()
    old.close()
    con = db.connect(path)
    cols = {r[1] for r in con.execute("PRAGMA table_info(trade_items)")}
    assert {"sealed_id", "sealed_name", "sealed_set", "sealed_image"} <= cols
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION


def test_old_database_gets_the_shares_from_negotiations(tmp_path):
    import sqlite3

    path = tmp_path / "antigo.db"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE shares (owner_id INTEGER NOT NULL, email TEXT NOT NULL, created_at TEXT NOT NULL,"
                " PRIMARY KEY (owner_id, email))")
    old.execute("INSERT INTO shares VALUES (1, 'amiga@teste.dev', '2026-10-01')")
    old.execute("PRAGMA user_version = 18")
    old.commit()
    old.close()
    con = db.connect(path)
    assert auth.shares(con, 1) == [{"email": "amiga@teste.dev"}]
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION


def test_the_owner_hears_when_a_pipeline_ends(settings, people):
    con, boss, friend, third, run_id, scan = people
    with con:
        con.execute("UPDATE runs SET status = 'done', kind = 'cadastro', game = 'pokemon' WHERE id = ?", (run_id,))
    notify.run_finished(con, run_id)
    with con:
        con.execute("UPDATE runs SET status = 'failed', error = 'Nenhuma carta reconhecida no vídeo.' WHERE id = ?", (run_id,))
    notify.run_finished(con, run_id)
    with con:
        con.execute("UPDATE runs SET status = 'held' WHERE id = ?", (run_id,))
    notify.run_finished(con, run_id)  # aguardando o limite do dia: não avisa
    assert [(n["text"], n["link"]) for n in notify.of(con, boss.id)] == [
        (f"O cadastro #{run_id} de Pokémon falhou: Nenhuma carta reconhecida no vídeo.", f"#/pipelines/{run_id}"),
        (f"O cadastro #{run_id} de Pokémon terminou: 1 carta na coleção.", f"#/pipelines/{run_id}")]
    assert notify.of(con, friend.id) == []
    notify.add(con, friend.id, "trade", "@dono pediu Stitch.", "#/negociacoes/1")
    accounts.delete(settings, con, friend.id)
    assert con.execute("SELECT COUNT(*) FROM notifications WHERE user_id = ?", (friend.id,)).fetchone()[0] == 0


def test_the_admin_hears_about_a_failed_pipeline_of_someone_else_and_about_new_accounts(settings, people):
    con, boss, friend, third, run_id, scan = people
    with con:
        con.execute("UPDATE runs SET user_id = ?, status = 'failed', error = 'Nenhuma carta reconhecida na foto.\nresto' WHERE id = ?",
                    (friend.id, run_id))
    notify.run_finished(con, run_id, 0, boss.id)
    mine = [n for n in notify.of(con, boss.id) if n["kind"] == "admin"]
    handle = auth.get_user(con, friend.id).handle
    assert [(n["text"], n["link"]) for n in mine] == [
        (f"A abertura #{run_id} de Lorcana de @{handle} falhou: Nenhuma carta reconhecida na foto.", f"/@{handle}#/pipelines/{run_id}")]
    assert [n["kind"] for n in notify.of(con, friend.id)] == ["pipeline"]  # o dono recebe o dele, sem o do administrador
    # a pipeline do próprio administrador que falha não duplica o aviso
    with con:
        con.execute("UPDATE runs SET user_id = ? WHERE id = ?", (boss.id, run_id))
    notify.run_finished(con, run_id, 0, boss.id)
    assert [n["kind"] for n in notify.of(con, boss.id) if n["kind"] == "admin"] == ["admin"] * 1
    # o aviso de dev (falta de memória) é só do administrador: quem usa continua vendo o texto de sempre
    with con:
        con.execute("UPDATE runs SET user_id = ? WHERE id = ?", (friend.id, run_id))
        con.execute("DELETE FROM notifications")
    note = "O processo foi morto à força, provavelmente por falta de memória."
    notify.run_finished(con, run_id, 0, boss.id, note)
    assert note in [n for n in notify.of(con, boss.id) if n["kind"] == "admin"][0]["text"]
    assert note not in notify.of(con, friend.id)[0]["text"]
    # conta nova: o nome e o endereço, nunca o e-mail
    notify.new_account(con, boss.id, third.id)
    text = notify.of(con, boss.id)[0]["text"]
    assert text.startswith("Nova conta: ") and f"@{auth.get_user(con, third.id).handle}" in text and "@teste.dev" not in text
    notify.new_account(con, boss.id, boss.id)  # o administrador não avisa a si mesmo
    assert notify.of(con, boss.id)[0]["text"] == text


def test_people_search_only_finds_open_or_shared_profiles_and_never_shows_emails(settings, people):
    con, boss, friend, third, run_id, scan = people
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
        found = client.get("/api/people?q=do").json()  # o endereço do dono começa por "do" e o perfil dele é público
        assert [(p["handle"], p["name"], p["cards"], p["sealed"]) for p in found] == [("dono", "Dono Silva", 2, 0)]
        assert "teste.dev" not in client.get("/api/people?q=do").text  # o e-mail nunca sai
        assert client.get("/api/people?q=d").json() == []  # uma letra só lista as contas abertas uma a uma
        assert client.get("/api/people?q=%25%25").json() == []  # o % não vira curinga
        assert client.get("/api/people?q=am").json() == []  # a própria conta não aparece
        assert client.get("/api/people?q=ou").json() == []  # a terceira conta é privada e não compartilhou
        auth.share(con, third.id, friend.email)  # agora ela compartilhou com a amiga
        assert [p["handle"] for p in client.get("/api/people?q=@ou").json()] == ["outra"]  # com ou sem o @
        anonymous = TestClient(create_app(settings))
        assert anonymous.get("/api/people?q=do").status_code == 401


def test_a_negotiation_can_start_empty_from_the_handle_and_cards_join_it_later(settings, people):
    con, boss, friend, third, run_id, scan = people
    with TestClient(create_app(settings)) as client:
        def as_(user):
            client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))

        as_(friend)
        opened = client.post("/api/trades", json={"handle": "@Dono"})
        assert opened.status_code == 201 and opened.json()["created"] is True
        trade = opened.json()["trade"]
        detail = client.get(f"/api/trades/{trade}").json()
        assert detail["items"] == [] and detail["other"]["handle"] == "dono" and detail["status"] == "open"
        assert client.post(f"/api/trades/{trade}/agree", json={"version": detail["version"]}).status_code == 400  # sem cartas

        again = client.post("/api/trades", json={"handle": "dono"}).json()  # uma por par: devolve a que está aberta
        assert again == {"trade": trade, "created": False}
        as_(boss)
        assert client.post("/api/trades", json={"handle": "amiga"}).json() == {"trade": trade, "created": False}  # do outro lado também
        assert [n["text"] for n in client.get("/api/notifications").json()["items"]] == ["@amiga abriu uma negociação com você."]

        as_(friend)  # as cartas caem na mesma negociação (a amiga tem o perfil privado: confirma compartilhar)
        asked = client.post("/api/trades/items", json={"owner": boss.id, "card": "crd_1", "share": True})
        assert asked.status_code == 201 and asked.json()["trade"] == trade
        assert len(client.get(f"/api/trades/{trade}").json()["items"]) == 1


def test_a_negotiation_does_not_start_with_yourself_a_missing_or_a_private_profile(settings, people):
    con, boss, friend, third, run_id, scan = people
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
        answers = [client.post("/api/trades", json={"handle": h}) for h in ("amiga", "ninguem", "outra", "", "@")]
        assert [a.status_code for a in answers] == [404] * 5
        assert len({a.json()["detail"] for a in answers}) == 1  # a mesma resposta: não revela se a conta privada existe
        assert client.get("/api/trades").json() == []
        auth.share(con, third.id, friend.email)  # compartilhada, ela passa a valer
        assert client.post("/api/trades", json={"handle": "outra"}).status_code == 201


def test_a_negotiation_item_carries_the_photo_of_the_copy_and_the_other_person_can_open_it(settings, people):
    """O recorte do scan da cópia aparece na negociação, para a outra pessoa ver o estado da carta."""
    con, boss, friend, third, run_id, scan = people
    folder = pipeline.run_folder(settings, run_id)
    (folder / "crops").mkdir(exist_ok=True)
    (folder / "crops" / "01.jpg").write_bytes(b"foto")
    with con:
        con.execute("UPDATE collection SET crop = 'crops/01.jpg' WHERE run_id = ?", (run_id,))
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
        trade = client.post("/api/trades/items", json={"owner": boss.id, "card": "crd_1", "share": True}).json()["trade"]
        detail = client.get(f"/api/trades/{trade}").json()
        photos = [i["crop"] for i in detail["items"] if i["card"] == "crd_1"]
        assert photos == [f"/runs/{run_id}/crops/01.jpg"]
        assert client.get(photos[0]).content == b"foto"  # o perfil do dono é público: quem negocia abre o recorte
        # a cópia avulsa (sem scan) não tem foto
        client.post("/api/trades/items", json={"owner": boss.id, "card": "crd_1"})
        detail = client.get(f"/api/trades/{trade}").json()
        assert sorted(i["crop"] is None for i in detail["items"]) == [False, True]


def test_the_condition_goes_with_the_copy_and_changing_it_asks_for_a_new_agreement(settings, people):
    con, boss, friend, third, run_id, scan = people
    with TestClient(create_app(settings)) as client:
        def as_(user):
            client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))

        as_(friend)
        trade = client.post("/api/trades/items", json={"owner": boss.id, "card": "crd_1", "share": True}).json()["trade"]
        as_(boss)
        detail = client.get(f"/api/trades/{trade}").json()
        item = detail["items"][0]
        assert item["condition"] is None and detail["give"]["usd"] == 10.0
        # o dono diz o estado da cópia: a negociação mostra o estado e o valor nele, e o aceite de antes não vale
        client.patch(f"/api/collection/{item['copy']}", json={"condition": "MP"})
        now = client.get(f"/api/trades/{trade}").json()
        assert now["items"][0]["condition"] == "MP" and now["give"]["usd"] == 7.0
        assert now["version"] != detail["version"]
        assert client.post(f"/api/trades/{trade}/agree", json={"version": now["version"]}).json() == {"done": False}
        as_(friend)
        assert client.post(f"/api/trades/{trade}/agree", json={"version": now["version"]}).json() == {"done": True}
    # o exemplar chega à amiga no mesmo estado, e o histórico da negociação guarda o estado de quando ela fechou
    got = "SELECT condition, condition_by FROM collection WHERE user_id = ? AND trade_id IS NOT NULL"
    assert tuple(con.execute(got, (friend.id,)).fetchone()) == ("MP", "pessoa")
    con.execute("UPDATE collection SET condition = 'DMG' WHERE user_id = ? AND trade_id IS NOT NULL", (friend.id,))
    assert con.execute("SELECT condition FROM trade_items WHERE trade_id = ?", (trade,)).fetchone()[0] == "MP"


def test_after_the_trade_the_copy_keeps_its_scan_photo_and_the_closed_negotiation_still_shows_it(settings, people):
    """O recorte do scan mora na pasta da pipeline de quem entregou: na troca, ele vira uma foto do exemplar de quem recebe."""
    from PIL import Image

    con, boss, friend, third, run_id, scan = people
    folder = pipeline.run_folder(settings, run_id)
    (folder / "crops").mkdir(exist_ok=True)
    Image.new("RGB", (120, 168), (30, 90, 200)).save(folder / "crops" / "01.jpg")
    with con:
        con.execute("UPDATE collection SET crop = 'crops/01.jpg' WHERE run_id = ?", (run_id,))
    with TestClient(create_app(settings)) as client:
        def as_(user):
            client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))

        as_(friend)
        copy = con.execute("SELECT id FROM collection WHERE run_id = ?", (run_id,)).fetchone()[0]
        trade = client.post("/api/trades/items", json={"owner": boss.id, "card": "crd_1", "copy_id": copy, "share": True}).json()["trade"]
        version = client.get(f"/api/trades/{trade}").json()["version"]
        client.post(f"/api/trades/{trade}/agree", json={"version": version})
        as_(boss)
        assert client.post(f"/api/trades/{trade}/agree", json={"version": version}).json() == {"done": True}
        # a negociação concluída continua mostrando a foto do exemplar (agora na coleção da amiga), para os dois
        shots = client.get(f"/api/trades/{trade}").json()["items"][0]["media"]
        assert [(m["kind"], m["source"], m["cover"]) for m in shots] == [("photo", "scan", True)]
        assert client.get(shots[0]["url"]).status_code == 200
        as_(friend)
        mine = [x for o in client.get("/api/collection").json()["owned"] for x in o["copies"] if x["received"]]
        assert [m["id"] for m in mine[0]["media"]] == [shots[0]["id"]] and mine[0]["crop"] is None


def test_old_database_gets_the_received_copy_of_each_trade_item(tmp_path):
    path = tmp_path / "antigo.db"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE trade_items (id INTEGER PRIMARY KEY AUTOINCREMENT, trade_id INTEGER NOT NULL, collection_id INTEGER,"
                " owner_id INTEGER NOT NULL, added_by INTEGER NOT NULL, card_id TEXT NOT NULL, foil INTEGER NOT NULL DEFAULT 0,"
                " lang TEXT, refused INTEGER NOT NULL DEFAULT 0, added_at TEXT NOT NULL, condition TEXT)")
    old.execute("PRAGMA user_version = 37")
    old.commit()
    old.close()
    con = db.connect(path)
    assert "received_copy" in {r[1] for r in con.execute("PRAGMA table_info(trade_items)")}
