"""O placar do chefão aguenta o dano que passa do float: o prêmio nunca vira NaN e o painel não cai (21/12/2026)."""

import math

from cardline import auth, db, pet, petdefense  # o pet primeiro: a ordem dos imports circulares


def _people(con) -> None:
    for n in (1, 2):
        uid = auth.upsert_user(con, f"t{n}@example.com", f"T{n}").id
        con.execute("INSERT INTO pets(id, user_id, name, game, element, seed, born_at, state, updated_at)"
                    " VALUES (?, ?, 'Bibi', 'lorcana', 'mare', 1, '2026-12-01', '{}', '2026-12-01')", (n, uid))


def _boss(con, slot=-1):
    _people(con)
    con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, owner, tier) VALUES (?, 'bosque', 1e110, 1e110,"
                " '2026-12-21T18:00:00-03:00', '2026-12-21T19:00:00-03:00', 1, 281)", (slot,))


def test_parte_com_dano_infinito_gravado_nao_vira_nan(tmp_path):
    con = db.connect(tmp_path / "c.db")
    _boss(con)
    con.execute("INSERT INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos) VALUES (-1, 1, 1, ?, 0)", (math.inf,))
    assert petdefense.boss_share(con, -1, math.inf) == 1.0  # quem bateu sozinho leva a parte toda, como antes do estouro
    con.execute("INSERT INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos) VALUES (-1, 2, 2, 1e300, 0)")
    assert petdefense.boss_share(con, -1, math.inf) == 0.5
    assert petdefense.boss_share(con, -1, None) == 0.0
    assert petdefense.boss_share(con, -9, 5.0) == 0.0  # sem placar: nada de dividir por zero


def test_gravar_o_dano_fica_no_teto(tmp_path):
    con = db.connect(tmp_path / "c.db")
    _boss(con)
    row = {"user_id": 1, "id": 1}
    boss = {"slot": -1, "owner": 1}
    for dmg in (1e300, 1e300, math.inf, math.nan):  # a soma do SQL também passaria do float
        petdefense._boss_apply(con, row, boss, "bosque", 1.0, dmg, 0, 0.0)  # a vida quase não cai: só o placar importa aqui
    got = con.execute("SELECT dmg FROM pet_boss_hits WHERE slot = -1").fetchone()[0]
    assert got == petdefense._DMG_CAP and math.isfinite(got)
    assert petdefense.capped(math.nan) == 0.0 and petdefense.capped(3.0) == 3.0
