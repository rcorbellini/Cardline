"""O refazer completo grátis (03/12/2026): o reset dos talentos deu só o refazer simples, então quem já existia ganha um
refazer que também devolve as escolhas únicas, sem custo e sem dobrar o preço do pago."""
import json
import sqlite3

import pytest

from cardline import db, pet, pettalents
from tests.test_pet import T0, people, patch_state, settings, state_of  # noqa: F401  (os fixtures vêm de lá)


def _with_choices(con, boss, pid):
    patch_state(con, pid, xp=pet.xp_for(20), level=20, coins=0, paths={"10": "furia", "20": "estouro"})
    for arg in ("firme:1", "firme:2"):
        pet.act(con, boss.id, "talento", arg, now=T0)


def test_the_full_free_reset_returns_points_and_unique_choices_once(settings, people):
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    _with_choices(con, boss, pid)
    with pytest.raises(ValueError, match="já foi usado"):  # quem nasce depois do reset não ganha
        pet.act(con, boss.id, "refazer", "completo", now=T0)
    state = state_of(con, pid)
    state["talent_tree"]["full_reset"] = True
    patch_state(con, pid, talent_tree=state["talent_tree"])
    price = pet.respec_cost(state_of(con, pid))
    assert pet.view(con, boss.id, boss, now=T0)["pet"]["talents"]["tree"]["full_reset"]  # o que a Ficha lê para mostrar o botão
    out = pet.act(con, boss.id, "refazer", "completo", now=T0 + 1)
    state = state_of(con, pid)
    assert "de graça" in out["text"]
    assert state["paths"] == {} and state["talents"] == [] and pettalents.available(state, 20) == pettalents.earned(20)
    assert state["coins"] == 0 and not state["talent_tree"]["full_reset"] and pet.respec_cost(state) == price
    assert state["talent_tree"]["free_reset"]  # o refazer simples continua lá
    assert not pet.view(con, boss.id, boss, now=T0 + 1)["pet"]["talents"]["tree"]["full_reset"]
    with pytest.raises(ValueError, match="já foi usado"):
        pet.act(con, boss.id, "refazer", "completo", now=T0 + 2)


def test_the_tree_migration_gives_the_full_reset_to_everyone_alive(tmp_path):
    path = tmp_path / "arvore-3.db"
    tree = {"version": 3, "free_reset": False, "migrated": True, "gates": {}, "variants": {}, "heritage": []}
    state = {"level": 40, "talents": ["firme"], "paths": {"10": "furia"}, "talent_tree": tree}
    with sqlite3.connect(path) as old:
        old.execute("CREATE TABLE pets (id INTEGER PRIMARY KEY, user_id INTEGER, state TEXT, retired_at TEXT, stash TEXT)")
        old.execute("PRAGMA user_version = 75")
        old.executemany("INSERT INTO pets VALUES (?, 1, ?, ?, ?)", [(1, json.dumps(state), None, None),
                        (2, json.dumps(state), None, "reserva"), (3, json.dumps(state), "salão", None)])
    with db.connect(path) as con:
        active, reserve, hall = [json.loads(raw) for raw, in con.execute("SELECT state FROM pets ORDER BY id")]
        for migrated in (active, reserve):
            assert migrated["talent_tree"]["full_reset"] and migrated["talent_tree"]["version"] == pettalents.TREE_VERSION
            assert migrated["paths"] == state["paths"] and migrated["talents"] == state["talents"]
        assert hall == state
        active["talent_tree"]["full_reset"] = False  # usado: a migração de novo não devolve
        con.execute("UPDATE pets SET state = ? WHERE id = 1", (json.dumps(active),))
        db.MIGRATIONS[76](con)
        assert not json.loads(con.execute("SELECT state FROM pets WHERE id = 1").fetchone()[0])["talent_tree"]["full_reset"]
