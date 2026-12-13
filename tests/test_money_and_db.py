import pytest

from cardline import db
from cardline.money import Money


def test_money_formats_in_pt_br():
    assert Money("USD").fmt(1234.5) == "US$ 1.234,50"
    assert Money("USD").fmt(0.07, sign=True) == "+US$ 0,07"
    assert Money("BRL", rate=5.0).fmt(2.32) == "R$ 11,60"
    assert Money("USD").fmt(None) == "—"


def lorcast_card(cid: str, number: str, name: str, version: str | None, usd=0.1, usd_foil=0.5) -> dict:
    return {
        "id": cid, "name": name, "version": version, "collector_number": number, "rarity": "Common",
        "ink": "Sapphire", "type": ["Item"], "cost": 1, "set": {"id": "set_x", "code": "1", "name": "The First Chapter"},
        "prices": {"usd": usd, "usd_foil": usd_foil}, "image_uris": {"digital": {}},
    }


@pytest.fixture
def con(tmp_path):
    con = db.connect(tmp_path / "t.db")
    db.upsert_cards(con, [
        lorcast_card("crd_a", "169", "Magic Golden Flower", None),
        lorcast_card("crd_b", "21", "Stitch", "Carefree Surfer"),
        lorcast_card("crd_c", "22", "Stitch", "New Dog", usd=None, usd_foil=3.0),
    ], "2026-10-06T12:00:00-03:00")
    return con


def test_resolve_by_set_and_number(con):
    assert db.resolve_card(con, "1/169")["id"] == "crd_a"
    assert db.resolve_card(con, "1-21")["id"] == "crd_b"


def test_resolve_by_name_and_version(con):
    assert db.resolve_card(con, "magic golden")["id"] == "crd_a"
    assert db.resolve_card(con, "Stitch - New Dog")["id"] == "crd_c"


def test_ambiguous_name_lists_candidates(con):
    with pytest.raises(SystemExit, match="ambíguo"):
        db.resolve_card(con, "Stitch")


def test_price_falls_back_between_finishes(con):
    assert db.price_usd(db.card(con, "crd_a"), foil=True) == 0.5
    assert db.price_usd(db.card(con, "crd_c"), foil=False) == 3.0


def test_schema_33_adds_the_crop_of_each_copy(tmp_path):
    import sqlite3
    path = tmp_path / "antigo.db"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE collection (id INTEGER PRIMARY KEY AUTOINCREMENT, card_id TEXT NOT NULL, foil INTEGER NOT NULL DEFAULT 0,"
                " run_id INTEGER, added_at TEXT NOT NULL, user_id INTEGER, scan_uid TEXT)")
    old.execute("PRAGMA user_version = 32")
    old.commit()
    old.close()
    con = db.connect(path)
    assert "crop" in {r[1] for r in con.execute("PRAGMA table_info(collection)")}


def test_open_boss_keeps_its_damage_scale_after_migration(tmp_path):
    import sqlite3
    path = tmp_path / "antigo.db"
    with sqlite3.connect(path) as old:
        old.execute("CREATE TABLE pet_bosses (slot INTEGER PRIMARY KEY, hp REAL, hp_max REAL)")
        old.execute("INSERT INTO pet_bosses VALUES (3, 2e80, 3e80)")
        old.execute("PRAGMA user_version = 66")
    con = db.connect(path)
    assert tuple(con.execute("SELECT hp, hp_max, sync_v FROM pet_bosses").fetchone()) == (2e80, 3e80, 0)
    con.close()


def test_pet_metrics_migrate_from_schema_67(tmp_path):
    path = tmp_path / "pet-metrics.db"
    con = db.connect(path)
    con.executescript("DROP TABLE pet_stats; DROP TABLE pet_fights; PRAGMA user_version = 67;")
    con.close()


def test_talent_tree_returns_the_level_points_once_for_active_and_stashed_pets(tmp_path):
    import json
    import sqlite3

    from cardline import pettalents

    path = tmp_path / "talentos-antigos.db"
    with sqlite3.connect(path) as old:
        old.execute("CREATE TABLE pets (id INTEGER PRIMARY KEY, user_id INTEGER, state TEXT, retired_at TEXT, stash TEXT)")
        old.execute("PRAGMA user_version = 69")
        state = {"level": 180, "talents": ["firme", "espinhos"], "offers": [{"level": 180}], "paths": {"10": "furia"},
                 "respec": {"count": 2}, "stats": {"forca": 210}}
        old.executemany("INSERT INTO pets VALUES (?, 1, ?, ?, ?)", [(1, json.dumps(state), None, None),
                        (2, json.dumps(state), None, "reserva"), (3, json.dumps(state), "salão", None)])
    con = db.connect(path)
    rows = [json.loads(row[0]) for row in con.execute("SELECT state FROM pets ORDER BY id")]
    for migrated in rows[:2]:
        assert migrated["talent_tree"]["migrated"] and migrated["talent_tree"]["free_reset"]
        assert migrated["talents"] == [] and "offers" not in migrated
        assert migrated["talents_before_tree"] == state["talents"]
        assert migrated["paths"] == state["paths"] and migrated["respec"] == state["respec"] and migrated["stats"] == state["stats"]
        assert pettalents.available(migrated, migrated["level"]) == 36
    assert rows[2] == state
    rows[0]["talent_tree"]["free_reset"] = False
    rows[0]["talents"] = ["firme"]
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = 1", (json.dumps(rows[0]),))
        db.MIGRATIONS[70](con)
    assert json.loads(con.execute("SELECT state FROM pets WHERE id = 1").fetchone()[0]) == rows[0]
    con.close()

    con = db.connect(path)
    tables = {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"pet_flow", "pet_stats", "pet_fights"} <= tables
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
    con.close()


def test_personal_talent_paths_migrate_the_shared_attributes_once(tmp_path):
    import json
    import sqlite3

    from cardline import pettalents

    path = tmp_path / "atributos-compartilhados.db"
    legacy = {"level": 50, "talents": ["firme"] * 5 + ["letal"] * 3, "paths": {"10": "furia"}, "respec": {"count": 2},
              "talent_tree": {"version": 1, "free_reset": False, "migrated": True, "gates": {"golpe": {"1": "forca", "2": "destreza"}},
                              "variants": {"firme": "corte"}, "heritage": []}}
    with sqlite3.connect(path) as old:
        old.execute("CREATE TABLE pets (id INTEGER PRIMARY KEY, user_id INTEGER, state TEXT, retired_at TEXT, stash TEXT)")
        old.execute("PRAGMA user_version = 70")
        old.executemany("INSERT INTO pets VALUES (?, 1, ?, ?, ?)", [(1, json.dumps(legacy), None, None), (2, json.dumps(legacy), "salão", None)])
    with db.connect(path) as con:
        migrated, archived = [json.loads(raw) for raw, in con.execute("SELECT state FROM pets ORDER BY id")]
        tree = migrated["talent_tree"]
        assert archived == legacy and con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
        assert tree["version"] == pettalents.TREE_VERSION and not tree["free_reset"]
        assert tree["gates"] == {"firme": {"1": "forca", "2": "destreza"}, "letal": {"1": "forca"}}
        assert tree["variants"] == {"firme": "corte"}
        assert migrated["talents"] == legacy["talents"] and migrated["paths"] == legacy["paths"] and migrated["respec"] == legacy["respec"]
        assert pettalents.available(migrated, 50) == 0 and pettalents.next_level(50, pettalents.spent(migrated)) == 60
        db.MIGRATIONS[71](con)
        assert json.loads(con.execute("SELECT state FROM pets WHERE id = 1").fetchone()[0]) == migrated


def test_choices_migrate_by_completions_and_paid_masteries_return_the_point(tmp_path):
    import json
    import sqlite3

    from cardline import pettalents

    path = tmp_path / "maestrias.db"
    old_tree = {"version": 2, "migrated": True, "free_reset": True, "variants": {},
                "gates": {"casca": {str(n): "defesa" for n in range(1, 5)}}, "heritage": [], "masteries": ["casca"]}
    state = {"level": 50, "talents": ["casca"] * 5, "paths": {"10": "guarda", "20": "estouro"}, "path_due": [30],
             "talent_tree": old_tree}
    with sqlite3.connect(path) as con:
        con.execute("CREATE TABLE pets (id INTEGER PRIMARY KEY, user_id INTEGER, state TEXT, retired_at TEXT, stash TEXT)")
        con.execute("PRAGMA user_version = 71")
        con.executemany("INSERT INTO pets VALUES (?, 1, ?, ?, ?)", [(1, json.dumps(state), None, "reserva"),
                                                                    (2, json.dumps(state), "salão", None)])
    with db.connect(path) as con:
        migrated, archived = [json.loads(raw) for raw, in con.execute("SELECT state FROM pets ORDER BY id")]
        assert archived == state and con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
        assert migrated["paths"] == state["paths"] and migrated["talents"] == state["talents"]
        assert migrated["talent_tree"]["free_reset"] and migrated["talent_tree"]["gates"] == old_tree["gates"]
        assert "path_due" not in migrated and "masteries" not in migrated["talent_tree"]
        assert pettalents.spent(migrated) == 9 and pettalents.available(migrated, 50) == 1
        assert pettalents.active_paths(migrated) == ["guarda"]
        db.MIGRATIONS[72](con)
        assert json.loads(con.execute("SELECT state FROM pets WHERE id = 1").fetchone()[0]) == migrated


def test_defense_milestones_migrate_from_schema_68(tmp_path):
    import sqlite3
    path = tmp_path / "defesa.db"
    with sqlite3.connect(path) as old:
        old.execute("CREATE TABLE pet_defense (user_id INTEGER, place TEXT, level INTEGER, best INTEGER,"
                    " since REAL, state TEXT, updated_at TEXT, season INTEGER, PRIMARY KEY (user_id, place))")
        old.execute("INSERT INTO pet_defense VALUES (1, 'pico', 2267, 2266, NULL, '{}', '', 0)")
        old.execute("PRAGMA user_version = 68")

    with db.connect(path) as con:
        assert tuple(con.execute("SELECT level, best, milestones FROM pet_defense").fetchone()) == (2267, 2266, "[]")
        assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION


def test_the_reunion_table_is_born_when_migrating_from_schema_72(tmp_path):
    """A Reunião dos Filhos (esquema 73) guarda o foco, o aviso e o prêmio dos três de cada conta: o banco de antes ganha a
    tabela vazia, e o que já estava fica."""
    import sqlite3
    path = tmp_path / "reuniao.db"
    with sqlite3.connect(path) as old:
        old.execute("CREATE TABLE pet_bosses (slot INTEGER PRIMARY KEY, place TEXT NOT NULL, hp REAL NOT NULL, hp_max REAL NOT NULL,"
                    " starts_at TEXT NOT NULL, ends_at TEXT NOT NULL, done REAL)")
        old.execute("INSERT INTO pet_bosses VALUES (9, 'vulcao', 10, 195.8, '', '', NULL)")
        old.execute("PRAGMA user_version = 72")
    with db.connect(path) as con:
        cols = {r[1] for r in con.execute("PRAGMA table_info(pet_reunion)")}
        assert {"rslot", "user_id", "focus", "warned", "paid"} <= cols
        assert con.execute("SELECT COUNT(*) FROM pet_reunion").fetchone()[0] == 0
        assert con.execute("SELECT hp FROM pet_bosses WHERE slot = 9").fetchone()[0] == 10
        assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION >= 73


def test_the_reunion_combat_migration_keeps_earlier_results(tmp_path):
    import sqlite3
    path = tmp_path / "reuniao.db"
    with sqlite3.connect(path) as old:
        old.execute("CREATE TABLE pet_reunion (rslot INTEGER, user_id INTEGER, paid INTEGER, seen TEXT,"
                    " PRIMARY KEY (rslot, user_id))")
        old.execute("INSERT INTO pet_reunion VALUES (500000, 1, 1, '[[1, 2]]')")
        old.execute("PRAGMA user_version = 84")
    with db.connect(path) as con:
        assert tuple(con.execute("SELECT paid, seen, combat FROM pet_reunion").fetchone()) == (1, "[[1, 2]]", None)
        db.MIGRATIONS[85](con)  # pode rodar outra vez
        assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION >= 85


def test_panel_reunion_queen_migration_keeps_old_sessions(tmp_path):
    import sqlite3
    path = tmp_path / "sessoes.db"
    with sqlite3.connect(path) as old:
        old.execute("CREATE TABLE pet_sessions (id INTEGER PRIMARY KEY, kind TEXT)")
        old.execute("INSERT INTO pet_sessions VALUES (1, 'reuniao')")
        old.execute("PRAGMA user_version = 91")
    with db.connect(path) as con:
        assert con.execute("SELECT queen FROM pet_sessions WHERE id = 1").fetchone()[0] == 1
        db.MIGRATIONS[92](con)
        assert con.execute("SELECT queen FROM pet_sessions WHERE id = 1").fetchone()[0] == 1
