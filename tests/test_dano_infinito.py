"""O placar do chefão aguenta o dano que passa do float: o prêmio nunca vira NaN e o painel não cai (21/12/2026)."""

import json
import math

import pytest

from cardline import auth, db, pet, petdefense, petlive  # o pet primeiro: a ordem dos imports circulares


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


def test_participacao_com_numeros_enormes_fica_finita_e_soma_o_mesmo():
    points = {1: 2.2e157, 2: 1.2e145, 3: 8.0e44}
    parts = petlive.participation(points, {1: 2e145, 3: 8e34}, {2: 1e140})
    got = [sum(v.values()) for v in parts.values()]
    assert all(math.isfinite(x) for x in got)
    assert sum(got) == pytest.approx(sum(points.values()))


def test_a_luta_do_covil_de_grau_alto_chega_a_pagina():
    """O chamado no grau 411 (21/12/2026): a rodada tinha infinito, a API respondia 500 e a cena ficava parada."""
    hit = 1.9e159
    a = {"pets": [{"pet": 1, "user": 1}, {"pet": 2, "user": 2}], "crowd": 2, "life": 8.93e150, "hp_max": 8.93e150,
         "event": {"ref": {"level": 4700, "dps": 7.64e147, "rounds": 18}}}
    res = {"net": [1.0], "pets": [{"dealt": [hit], "held": [2e145]}, {"dealt": [1e33], "held": [8e34]}],
           "cum": [[0.0, 0.0], [10.0, hit / 2], [20.0, hit]], "replay": {"bros": [{"track": [[0.0, 1, 1, 100.0], [20.0, 1, 1, 0.0]]}]}}
    F = {"kind": "chefao", "boss": {"start": 1797904213.9}}
    replay, meter = petlive.free_view(F, {"args": a, "res": res, "length": 100.0})
    json.dumps([replay, meter], allow_nan=False)  # como a API: infinito ou NaN derruba a resposta
    assert replay["bro_downs"] == [[20.0, 0]]
    assert meter["steps"][1][1] == pytest.approx(meter["steps"][2][1] / 2)
