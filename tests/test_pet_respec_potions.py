"""Os refazeres grátis da árvore viraram o Elixir do esquecimento (14/12/2026, o dono: "mantém 1x pra quem ainda tem eles
disponível"): a conta que ainda guardava algum ganha um elixir, uma vez, e as árvores perdem os grátis."""
import json
import sqlite3

from cardline import db, pettalents


def test_each_account_with_a_saved_free_reset_gets_one_elixir_once(tmp_path, sem_v2):
    path = tmp_path / "arvore-4.db"
    tree = {"version": 4, "free_reset": False, "full_reset": False, "migrated": True, "gates": {}, "variants": {}, "heritage": []}
    free = tree | {"free_reset": True}
    full = tree | {"full_reset": True}
    old_tree = {"version": 3, "free_reset": False, "migrated": True, "gates": {}, "variants": {}, "heritage": []}  # a 4 ainda ia dar o completo
    pets = [  # (id, a conta, a árvore, salão, reserva)
        (1, 1, free, None, None), (2, 1, full, None, "reserva"),  # dois grátis na mesma conta: um elixir
        (3, 2, tree, None, None),  # nada guardado: nada
        (4, 3, tree, "salão", None), (5, 3, free, "salão", None),  # só no salão: nada
        (6, 4, old_tree, None, None),  # a árvore de antes da 4: o completo que ela ganharia
    ]
    with sqlite3.connect(path) as old:
        old.execute("CREATE TABLE pets (id INTEGER PRIMARY KEY, user_id INTEGER, state TEXT, retired_at TEXT, stash TEXT)")
        old.execute("CREATE TABLE pet_mats (user_id INTEGER NOT NULL, key TEXT NOT NULL, n INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (user_id, key))")
        old.execute("INSERT INTO pet_mats VALUES (4, 'esquecimento', 2)")
        old.execute("PRAGMA user_version = 93")
        old.executemany("INSERT INTO pets VALUES (?, ?, ?, ?, ?)",
                        [(i, u, json.dumps({"level": 40, "talents": [], "paths": {}, "talent_tree": t}), r, st) for i, u, t, r, st in pets])
    with db.connect(path) as con:
        got = dict(con.execute("SELECT user_id, n FROM pet_mats WHERE key = 'esquecimento'").fetchall())
        assert got == {1: 1, 4: 3}
        trees = {i: json.loads(raw)["talent_tree"] for i, raw in con.execute("SELECT id, state FROM pets")}
        for i in (1, 2, 3, 6):
            assert trees[i]["version"] == pettalents.TREE_VERSION and "free_reset" not in trees[i] and "full_reset" not in trees[i]
        assert trees[5]["free_reset"]  # o salão não muda
        db.MIGRATIONS[94](con)  # de novo: ninguém tem mais grátis, então nada
        assert dict(con.execute("SELECT user_id, n FROM pet_mats WHERE key = 'esquecimento'").fetchall()) == got
