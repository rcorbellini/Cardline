import json
import pytest

from cardline import auth, db, lists, pipeline
from cardline.collection import register, save_scan
from cardline.config import Settings
from cardline.pipeline import RunContext, run_folder


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


@pytest.fixture
def world(settings):
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono")
    with con:
        con.executemany("INSERT INTO cards(id, set_code, number, sort_number, name, version, rarity, usd, usd_foil)"
                        " VALUES (?, '1', ?, ?, ?, ?, 'Common', 1.0, 2.0)",
                        [("a", "1", 1, "Mickey", "Detective"), ("b", "2", 2, "Elsa", "Queen"), ("c", "3", 3, "Stitch", "Rock Star"),
                         ("a2", "4", 4, "Mickey", "Detective")])  # a2: outra impressão do mesmo Mickey
    return con, boss


def new_run(settings, boss, ids, kind="cadastro"):
    video = settings.root / f"{ids}.mp4"
    video.write_bytes(b"fake")
    return pipeline.create_run(settings, video, kind=kind, user_id=boss.id, lists=ids)


def card(n, card_id):
    return {"uid": f"{n:02d}", "card_id": card_id, "name": card_id, "version": None, "rarity": "Common", "foil": False,
            "t": float(n), "pack": 1, "slot": n, "price_usd": 1.0}


def commit(settings, con, run_id, cards):
    scan = {"duration": 30.0, "sets": ["1"], "scanned_at": "2026-10-06T12:00:00-03:00", "cards": cards}
    save_scan(run_folder(settings, run_id), scan)
    return pipeline._commit(RunContext(settings, con, run_id))


def test_the_cadastro_puts_its_cards_in_the_lists_and_deleting_it_restores_them(settings, world):
    con, boss = world
    col = lists.create(con, boss.id, "lorcana", "Coleção", "colecao")
    deck = lists.create(con, boss.id, "lorcana", "Deck", "deck", exclusive=False)
    lists.set_card(con, boss.id, col, "b", 1)  # o Elsa já estava na coleção: não conta como posto pela pipeline
    lists.set_card(con, boss.id, deck, "a", 2)
    run_id = new_run(settings, boss, [col, deck])
    msg = commit(settings, con, run_id, [card(1, "a"), card(2, "a2"), card(3, "b"), card(4, "c")])
    assert "em “Coleção”" in msg and "em “Deck”" in msg
    assert lists.members(con, lists.get(con, boss.id, col)) == {"a": 1, "a2": 1, "b": 1, "c": 1}  # na coleção, a carta exata
    assert lists.members(con, lists.get(con, boss.id, deck)) == {"a": 4, "b": 1, "c": 1}  # no deck, o nome: o Mickey soma
    # reprocessar não soma de novo: o que a pipeline pôs sai e entra outra vez
    commit(settings, con, run_id, [card(1, "a"), card(2, "a2"), card(3, "b"), card(4, "c")])
    assert lists.members(con, lists.get(con, boss.id, deck)) == {"a": 4, "b": 1, "c": 1}
    # excluir a pipeline devolve cada lista como estava
    pipeline.delete_run(settings, run_id)
    assert lists.members(con, lists.get(con, boss.id, col)) == {"b": 1}
    assert lists.members(con, lists.get(con, boss.id, deck)) == {"a": 2}


def test_reprocessing_with_other_cards_only_keeps_what_the_new_scan_has(settings, world):
    con, boss = world
    col = lists.create(con, boss.id, "lorcana", "Coleção", "colecao")
    run_id = new_run(settings, boss, [col])
    commit(settings, con, run_id, [card(1, "a"), card(2, "b")])
    commit(settings, con, run_id, [card(1, "a")])  # a Elsa saiu do scan
    assert lists.members(con, lists.get(con, boss.id, col)) == {"a": 1}


def test_a_run_changes_its_lists_later_and_the_commit_goes_stale(settings, world):
    con, boss = world
    col = lists.create(con, boss.id, "lorcana", "Coleção", "colecao")
    other = lists.create(con, boss.id, "lorcana", "Outra", "colecao")
    run_id = new_run(settings, boss, [col])
    commit(settings, con, run_id, [card(1, "a")])
    with con:
        con.execute("UPDATE run_steps SET status = 'done' WHERE run_id = ? AND name = 'commit'", (run_id,))
        con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (run_id,))
    pipeline.update_lists(settings, run_id, [other])
    assert con.execute("SELECT status FROM run_steps WHERE run_id = ? AND name = 'commit'", (run_id,)).fetchone()[0] == "stale"
    commit(settings, con, run_id, [card(1, "a")])
    assert lists.members(con, lists.get(con, boss.id, col)) == {} and lists.members(con, lists.get(con, boss.id, other)) == {"a": 1}


def test_an_exclusive_list_stays_alone_and_only_the_cadastro_has_lists(settings, world):
    con, boss = world
    deck = lists.create(con, boss.id, "lorcana", "Deck", "deck")  # o deck nasce exclusivo
    col = lists.create(con, boss.id, "lorcana", "Coleção", "colecao")
    mtg = lists.create(con, boss.id, "magic", "Magic", "colecao")
    with pytest.raises(ValueError, match="exclusiva"):
        new_run(settings, boss, [deck, col])
    with pytest.raises(ValueError, match="mesmo jogo"):
        new_run(settings, boss, [mtg])
    with pytest.raises(ValueError, match="Só o cadastro"):
        new_run(settings, boss, [col], kind="abertura")
    assert new_run(settings, boss, [deck])  # sozinha, vale


def test_a_card_is_marked_new_for_the_lists_that_still_need_it(settings, world):
    con, boss = world
    from cardline import collection
    col = lists.create(con, boss.id, "lorcana", "Coleção", "colecao")
    deck = lists.create(con, boss.id, "lorcana", "Deck", "deck", exclusive=False)
    for cid in ("a", "b"):
        lists.set_card(con, boss.id, col, cid, 1)
    lists.set_card(con, boss.id, deck, "a", 1)  # o deck pede 1 Mickey (qualquer impressão) e 1 Elsa
    lists.set_card(con, boss.id, deck, "b", 2)
    collection.add_copies(con, boss.id, "b", False, None, 1)  # a Elsa: já tem uma, falta a segunda no deck
    run_id = new_run(settings, boss, None, kind="abertura")
    cards = [card(1, "a2"), card(2, "a"), card(3, "b"), card(4, "b"), card(5, "c")]
    marks = lists.run_marks(con, boss.id, "lorcana", run_id, cards)
    assert marks[0] == [deck]       # o Mickey (outra impressão) completa o deck, mas a coleção quer o a exato
    assert marks[1] == [col]        # o deck de 1 Mickey já foi completo pela carta anterior; a coleção quer este
    assert marks[2] == [deck]       # a Elsa: a coleção já tinha (ela já está lá), o deck ainda pede a segunda
    assert marks[3] == []           # a terceira Elsa não ajuda ninguém
    assert marks[4] == []           # o Stitch não está em nenhuma lista
    # com as cópias da própria pipeline na coleção, a marca é a mesma (a coleção de antes não as conta)
    collection.add_copies(con, boss.id, "a", False, None, 1)
    with con:
        con.execute("UPDATE collection SET run_id = ? WHERE card_id = 'a'", (run_id,))
    assert lists.run_marks(con, boss.id, "lorcana", run_id, cards) == marks


def test_an_exclusive_list_takes_the_new_card_alone(settings, world):
    con, boss = world
    deck = lists.create(con, boss.id, "lorcana", "Deck", "deck")  # exclusivo
    col = lists.create(con, boss.id, "lorcana", "Coleção", "colecao")
    lists.set_card(con, boss.id, deck, "b", 1)
    lists.set_card(con, boss.id, col, "b", 1)
    run_id = new_run(settings, boss, None, kind="abertura")
    assert lists.run_marks(con, boss.id, "lorcana", run_id, [card(1, "b"), card(2, "b")]) == [[deck], [col]]


def test_the_marks_are_edited_per_card_and_come_back_to_automatic(settings, world, monkeypatch):
    from fastapi.testclient import TestClient

    from cardline.server import create_app
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    con, boss = world
    col = lists.create(con, boss.id, "lorcana", "Coleção", "colecao")
    other = lists.create(con, boss.id, "lorcana", "Outra", "colecao")
    lists.set_card(con, boss.id, col, "a", 1)
    run_id = new_run(settings, boss, None, kind="abertura")
    save_scan(run_folder(settings, run_id), {"duration": 30.0, "sets": ["1"], "scanned_at": "2026-10-06T12:00:00-03:00",
                                             "cards": [card(1, "a"), card(2, "b")]})
    with con:
        con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (run_id,))
        con.execute("UPDATE run_steps SET status = 'done' WHERE run_id = ?", (run_id,))
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        cards = lambda: client.get(f"/api/runs/{run_id}").json()["cards"]  # noqa: E731
        assert [(x["lists"], x["lists_auto"], x["lists_edited"]) for x in cards()] == [([col], [col], False), ([], [], False)]
        # tirar a marca e pôr em outra lista: vale para o vídeo e deixa o overlay desatualizado
        assert client.patch(f"/api/runs/{run_id}/cards/01", json={"lists": []}).status_code == 200
        assert client.patch(f"/api/runs/{run_id}/cards/02", json={"lists": [other]}).status_code == 200
        got = cards()
        assert (got[0]["lists"], got[0]["lists_auto"], got[0]["lists_edited"]) == ([], [col], True) and got[1]["lists"] == [other]
        assert con.execute("SELECT status FROM run_steps WHERE run_id = ? AND name = 'overlay'", (run_id,)).fetchone()[0] == "stale"
        assert client.patch(f"/api/runs/{run_id}/cards/01", json={"lists_auto": True}).status_code == 200
        assert cards()[0]["lists"] == [col]
        # de outro jogo ou que não é sua: não vale
        mtg = lists.create(con, boss.id, "magic", "Magic", "colecao")
        assert client.patch(f"/api/runs/{run_id}/cards/01", json={"lists": [mtg]}).status_code == 400
        assert client.patch(f"/api/runs/{run_id}/cards/01", json={"lists": [9999]}).status_code == 404


def test_a_deck_that_needs_four_is_marked_for_each_copy_that_still_helps(settings, world):
    con, boss = world
    from cardline import collection
    deck = lists.create(con, boss.id, "lorcana", "Deck", "deck")
    lists.set_card(con, boss.id, deck, "a", 4)
    collection.add_copies(con, boss.id, "a", False, None, 1)  # já tem 1 das 4
    run_id = new_run(settings, boss, None, kind="abertura")
    cards = [card(n, "a") for n in range(1, 5)]
    marks = lists.run_marks(con, boss.id, "lorcana", run_id, cards)
    assert marks == [[deck], [deck], [deck], []]  # abrir 4 ajuda 3 vezes: com 1 + 3 a lista chega nas 4
    progress = lists.run_progress(con, boss.id, "lorcana", run_id, cards)
    assert [(p["before"], p["after"], p["total"]) for row in progress for p in row] == [(1, 2, 4), (2, 3, 4), (3, 4, 4)]


def test_the_progress_tells_how_much_is_missing_and_which_cards_make_the_fan(settings, world):
    con, boss = world
    from cardline import collection
    deck = lists.create(con, boss.id, "lorcana", "Deck", "deck")
    lists.set_card(con, boss.id, deck, "a", 3)   # a custa US$ 1,00
    lists.set_card(con, boss.id, deck, "b", 1)   # b custa US$ 1,00
    collection.add_copies(con, boss.id, "a", False, None, 1)
    run_id = new_run(settings, boss, None, kind="abertura")
    progress = lists.run_progress(con, boss.id, "lorcana", run_id, [card(1, "a"), card(2, "b")])
    first, second = progress[0][0], progress[1][0]
    assert (first["missing_before"], first["missing_after"]) == (3.0, 2.0)  # faltavam 2 a + 1 b
    assert (second["missing_before"], second["missing_after"]) == (2.0, 1.0)
    assert set(first["cover"]) <= {"a", "b"} and "a" in first["cover"]  # o leque tem as cartas da lista


@pytest.mark.contas  # aqui o login é o de verdade
def test_the_admin_reprocesses_another_accounts_pipeline_and_the_owner_is_told(settings, world, monkeypatch):
    from fastapi.testclient import TestClient

    from cardline import notify
    from cardline.server import create_app
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    con, boss = world
    friend = auth.upsert_user(con, "amigo@teste.dev", "Amigo")
    run_id = new_run(settings, friend, None, kind="abertura")
    with con:
        con.execute("UPDATE runs SET status = 'failed', resume_from = 'scan' WHERE id = ?", (run_id,))
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
        assert client.post(f"/api/runs/{run_id}/admin-rerun", json={}).status_code == 403  # só o administrador
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        assert client.post(f"/api/runs/{run_id}/admin-rerun", json={"from_step": "scan"}).status_code == 200
        assert client.post("/api/runs/9999/admin-rerun", json={}).status_code == 404
        assert con.execute("SELECT status FROM runs WHERE id = ?", (run_id,)).fetchone()[0] == "queued"
        options = json.loads(con.execute("SELECT options FROM runs WHERE id = ?", (run_id,)).fetchone()[0])
        assert options["admin_reprocessed"]["count"] == 1
        assert [n["text"] for n in notify.of(con, friend.id)] == [f"A pipeline #{run_id} foi reprocessada pelo administrador."]
        # a página do dono mostra a anotação
        client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
        assert client.get(f"/api/runs/{run_id}").json()["options"]["admin_reprocessed"]["count"] == 1


@pytest.mark.contas
def test_the_admin_fixes_the_foil_of_another_accounts_card_and_reprocesses_the_collection(settings, world, monkeypatch):
    from fastapi.testclient import TestClient

    from cardline import notify
    from cardline.server import create_app
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    con, boss = world
    friend = auth.upsert_user(con, "amigo@teste.dev", "Amigo")
    third = auth.upsert_user(con, "terceiro@teste.dev", "Terceiro")
    run_id = new_run(settings, friend, None, kind="cadastro")
    commit(settings, con, run_id, [{**card(1, "a"), "set": "1"}, {**card(2, "b"), "set": "1"}])
    with con:
        con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (run_id,))
        con.execute("UPDATE run_steps SET status = 'done' WHERE run_id = ?", (run_id,))
    path = f"/api/runs/{run_id}/cards/01"
    foils = lambda: sorted(r[0] for r in con.execute("SELECT foil FROM collection WHERE user_id = ? AND run_id = ?", (friend.id, run_id)))  # noqa: E731
    with TestClient(create_app(settings)) as client:
        # quem não é administrador não mexe na pipeline de outra conta
        client.cookies.set(auth.COOKIE, auth.new_session(con, third.id))
        assert client.patch(path, json={"foil": True}).status_code == 404
        assert client.get(f"{path}/options").status_code == 404
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        assert client.patch("/api/runs/9999/cards/01", json={"foil": True}).status_code == 404
        # o administrador corrige o acabamento, mas as listas e a remoção continuam só do dono
        assert client.patch(path, json={"lists": []}).status_code == 403
        assert client.patch(path, json={"lists_auto": True}).status_code == 403
        assert client.get(f"{path}/options").status_code == 200
        assert client.patch(path, json={"foil": True}).json() == {"ok": True, "changed": True}
        run = client.get(f"/api/runs/{run_id}", headers={"X-Cardline-Owner": str(friend.id)}).json()  # a página abre assim
        # a pipeline ficou desatualizada, e a anotação aparece
        assert run["status"] == "stale" and run["options"]["admin_edited"]["count"] == 1
        assert foils() == [0, 0]  # a coleção só muda quando reprocessa
        # sem aviso ao dono até o administrador reprocessar; aí sai um aviso só, com as correções
        assert notify.of(con, friend.id) == []
        assert client.post(f"/api/runs/{run_id}/admin-rerun", json={"from_step": None}).status_code == 200
        assert [n["text"] for n in notify.of(con, friend.id)] == [
            f"O administrador fez 1 alteração na pipeline #{run_id} e a reprocessou."]
        assert con.execute("SELECT status FROM runs WHERE id = ?", (run_id,)).fetchone()[0] == "queued"
    # o passo que registra na coleção refaz o registro com a carta como foil
    pipeline._prices(RunContext(settings, con, run_id))
    pipeline._commit(RunContext(settings, con, run_id))
    assert foils() == [0, 1]
    options = json.loads(con.execute("SELECT options FROM runs WHERE id = ?", (run_id,)).fetchone()[0])
    assert options["admin_edited"]["pending"] == 0 and options["admin_edited"]["count"] == 1


@pytest.mark.contas
def test_the_admin_can_change_reprocess_and_delete_any_pipeline_but_not_post_with_the_owners_networks(settings, world, monkeypatch):
    from fastapi.testclient import TestClient

    from cardline import notify
    from cardline.server import create_app
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    con, boss = world
    friend = auth.upsert_user(con, "amiga@teste.dev", "Amiga")
    run_id = new_run(settings, friend, [])
    commit(settings, con, run_id, [card(1, "a"), card(2, "b")])
    with con:
        con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (run_id,))
        con.execute("UPDATE run_steps SET status = 'done' WHERE run_id = ?", (run_id,))
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        path = f"/api/runs/{run_id}"
        # tudo o que o dono faz na pipeline, o administrador faz na de outra conta
        assert client.patch(path, json={"detect_foil": True}).status_code == 200
        assert client.post(f"{path}/rerun", json={"from_step": None}).status_code == 200  # o dono recebe o aviso
        assert [n["text"] for n in notify.of(con, friend.id)][-1].startswith("O administrador fez 1 alteração")
        with con:
            con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (run_id,))
        assert client.delete(f"{path}/cards/01").status_code == 200
        assert client.post(f"{path}/cards/01/restore").status_code == 200
        # as redes são de quem é dono: o administrador não posta o vídeo dela com as próprias contas
        assert client.put(f"{path}/posts", json={"url": "https://youtu.be/abcdefghijk"}).status_code == 404
        assert client.delete(path).status_code == 200
        assert [n["text"] for n in notify.of(con, friend.id)][0] == f"O administrador excluiu a pipeline #{run_id}."
    assert con.execute("SELECT COUNT(*) FROM runs WHERE id = ?", (run_id,)).fetchone()[0] == 0


def test_a_cadastro_outside_the_collection_only_fills_its_lists(settings, world):
    """O deck do vídeo de outra pessoa: as cartas vão para a lista (o que falta) e não entram na coleção. Ligar o registro
    depois traz as cartas para a coleção; desligar de novo tira, e a lista continua igual."""
    con, boss = world
    deck = lists.create(con, boss.id, "lorcana", "Deck do vídeo", "deck")
    video = settings.root / "deck.mp4"
    video.write_bytes(b"fake")
    run_id = pipeline.create_run(settings, video, kind="cadastro", user_id=boss.id, lists=[deck], collection=False)
    options = lambda: json.loads(con.execute("SELECT options FROM runs WHERE id = ?", (run_id,)).fetchone()[0])  # noqa: E731
    copies = lambda: con.execute("SELECT COUNT(*) FROM collection WHERE run_id = ?", (run_id,)).fetchone()[0]  # noqa: E731
    assert options()["collection"] is False
    cards = [card(1, "a"), card(2, "a2"), card(3, "b")]
    msg = commit(settings, con, run_id, cards)
    assert msg.startswith("fora da coleção") and "em “Deck do vídeo”" in msg
    assert copies() == 0 and lists.members(con, lists.get(con, boss.id, deck)) == {"a": 2, "b": 1}
    assert not any(lists.plan(con, boss.id).have[deck].values())  # nada do deck está na coleção: ele inteiro é o que falta
    with con:
        con.execute("UPDATE run_steps SET status = 'done' WHERE run_id = ? AND name = 'commit'", (run_id,))
        con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (run_id,))
    pipeline.update_collection(settings, run_id, True)
    assert "collection" not in options()
    assert con.execute("SELECT status FROM run_steps WHERE run_id = ? AND name = 'commit'", (run_id,)).fetchone()[0] == "stale"
    assert "registradas na coleção" in commit(settings, con, run_id, cards)
    assert copies() == 3 and lists.members(con, lists.get(con, boss.id, deck)) == {"a": 2, "b": 1}
    assert lists.plan(con, boss.id).have[deck] == {"a": 2, "b": 1}
    pipeline.update_collection(settings, run_id, False)
    commit(settings, con, run_id, cards)
    assert copies() == 0 and lists.members(con, lists.get(con, boss.id, deck)) == {"a": 2, "b": 1}
    with pytest.raises(ValueError, match="Só o cadastro"):
        pipeline.create_run(settings, settings.root / "deck.mp4", kind="abertura", user_id=boss.id, collection=False, sha1="x")
    opening = settings.root / "abertura.mp4"
    opening.write_bytes(b"outro")
    with pytest.raises(ValueError, match="Só o cadastro"):
        pipeline.update_collection(settings, pipeline.create_run(settings, opening, kind="abertura", user_id=boss.id), False)
