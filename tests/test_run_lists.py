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
