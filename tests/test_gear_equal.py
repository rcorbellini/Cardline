"""Os seis tipos de item com peso igual no poder (04/12/2026) e a troca que segura o Poder de quem já jogava: o nível de
equilíbrio nos vestidos, o comum sem bônus nos lugares vazios e o covil aberto até perto do recorde da defesa."""
import json

import pytest

from cardline import db, pet, petgear, petlair
from tests.test_pet import T0, people, settings, state_of  # noqa: F401  (os fixtures vêm de lá)


def _item(kind, level, rarity="epico", **kw):
    return {"kind": kind, "shape": 0, "rarity": rarity, "level": level, "element": None, "seed": 7, **kw}


def test_the_six_kinds_weigh_the_same_and_six_at_one_level_keep_the_old_power():
    six = [_item(k, 800) for k in petgear.KINDS]
    assert petgear.power(six) == pytest.approx(petgear.power_before(six))  # a calibração do muro e dos graus não muda
    one = _item("luvas", 800)
    assert petgear.power(one) == pytest.approx(petgear._one_power(one) ** petgear.WEIGHT)
    best, low = _item("luvas", 900), _item("botas", 100)
    up = lambda items, kind: [dict(i, level=i["level"] + 50) if i["kind"] == kind else i for i in items]  # noqa: E731
    pair = [best, low]
    assert petgear.power(up(pair, "botas")) == pytest.approx(petgear.power(up(pair, "luvas")))  # subir qualquer um rende igual
    assert petgear.power_before(up(pair, "luvas")) > petgear.power_before(up(pair, "botas"))  # antes, só o melhor valia
    relic = {**_item("elmo", 1), "kind": petgear.RELIC}
    assert petgear.power(pair + [relic]) == pytest.approx(petgear.power(pair))


def _wear(con, user_id, pet_id, item, source="defesa:vulcao:900"):
    con.execute("INSERT INTO pet_gear(user_id, kind, shape, rarity, level, element, seed, pet_id, found_at, source, effect, refine)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, '2026-12-01T00:00:00', ?, ?, ?)",
                (user_id, item["kind"], item["shape"], item["rarity"], item["level"], item["element"], item["seed"], pet_id,
                 source, item.get("effect"), item.get("refine", 0)))


def test_the_switch_keeps_everyones_power_raises_the_laggards_and_fills_the_empty_slots(settings, people):
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    _wear(con, boss.id, pid, _item("luvas", 1500, "lendario", refine=3))
    _wear(con, boss.id, pid, _item("botas", 1400))
    _wear(con, boss.id, pid, _item("elmo", 120, "comum"))
    con.execute("INSERT INTO pet_gear(user_id, kind, shape, rarity, level, element, seed, pet_id, found_at, source, effect)"
                " VALUES (?, 'reliquia', 0, 'lendario', 300, NULL, 1, ?, '2026-12-01', 'covil', 'grifo')", (boss.id, pid))
    worn = worn_before = petgear.worn(con, pid)
    before, pct_before = petgear.power_before(worn), petgear.pct(worn)
    stats = state_of(con, pid)["stats"]

    done = petgear.equalize(con, T0)
    worn = petgear.worn(con, pid)
    by_kind = {i["kind"]: i for i in worn}
    floor = done[0]["floor"]
    body = [i for i in worn_before if i["kind"] != petgear.RELIC]
    assert done == [{"pet": pid, "before": petgear.rating(before), "after": petgear.rating(petgear.power(worn)), "floor": floor,
                     "raised": sum(i["level"] < floor for i in body), "gifts": 6 - len({i["kind"] for i in body})}]
    assert before <= petgear.power(worn) < before * petgear.GROWTH ** 6  # nunca menos, e no máximo um nível a mais
    assert 120 < floor < 1400 and by_kind["elmo"]["level"] == floor  # o atrasado sobe até o piso
    assert by_kind["luvas"]["level"] == 1500 and by_kind["luvas"]["refine"] == 3 and by_kind["botas"]["level"] == 1400
    assert by_kind["reliquia"]["level"] == 300  # a relíquia não entra no poder
    gifts = [i for i in worn if i["source"] == petgear.GIFT]
    assert sorted(i["kind"] for i in gifts) == sorted(set(petgear.KINDS) - {i["kind"] for i in body}) and {i["level"] for i in gifts} == {floor}
    assert all(i["rarity"] == "comum" and petgear.pct(i) == {} for i in gifts)
    assert petgear.pct(worn) == pct_before and petgear.bonus(worn, stats) == petgear.bonus([i for i in worn if i not in gifts], stats)
    diary = con.execute("SELECT text FROM pet_events WHERE pet_id = ? AND ref = 'pesos-iguais'", (pid,)).fetchone()[0]
    assert f"ao nível {floor}" in diary and f"{len(gifts)} lugares vazios" in diary
    # a ligação: o Poder que a Ficha e o Treino mostram é o da regra nova
    assert pet.view(con, boss.id, boss, now=T0 + 1)["pet"]["loadout"]["rating"] == petgear.rating(petgear.power(worn))


def test_the_switch_opens_the_lair_up_to_two_tiers_below_the_wall_without_lowering_anyone(settings, people):
    con, boss, friend, third = people
    pet.hatch(con, boss.id, None, "Gota", now=T0)
    for user_id, place, best in ((boss.id, "vulcao", 2005), (boss.id, "praia", 900), (friend.id, "vulcao", 650)):
        con.execute("INSERT INTO pet_defense(user_id, place, best, updated_at) VALUES (?, ?, ?, '2026-12-01')", (user_id, place, best))
    keys = [spec["key"] for spec in petlair.bosses().values()]
    con.execute("INSERT INTO pet_lairs(user_id, boss, best, week, won) VALUES (?, ?, 140, '2026-W49', ?)", (boss.id, keys[0], json.dumps([140])))
    tier = (2005 - petlair.FIRST - petlair.OPEN_BELOW * petlair.BASE_STEP) // petlair.STEP + 1  # 100 níveis abaixo do recorde
    out = petlair.open_to_wall(con, T0)
    assert out == [{"user": boss.id, "wall": 2005, "tier": tier, "opened": len(keys) - 1}]  # o amigo, no 650, não chega ao grau I
    best = dict(con.execute("SELECT boss, best FROM pet_lairs WHERE user_id = ?", (boss.id,)).fetchall())
    assert best[keys[0]] == 140 and all(best[k] == tier for k in keys[1:])
    week = con.execute("SELECT week, won FROM pet_lairs WHERE user_id = ? AND boss = ?", (boss.id, keys[0])).fetchone()
    assert tuple(week) == ("2026-W49", "[140]")
    assert not con.execute("SELECT 1 FROM pet_lairs WHERE user_id = ?", (friend.id,)).fetchone()
    assert "grau" in con.execute("SELECT text FROM pet_events WHERE ref = 'covil-aberto'").fetchone()[0]


def test_the_migration_makes_the_switch_on_the_real_database(settings, people):
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    _wear(con, boss.id, pid, _item("luvas", 1500, "lendario"))
    _wear(con, boss.id, pid, _item("botas", 300))
    con.execute("INSERT INTO pet_defense(user_id, place, best, updated_at) VALUES (?, 'vulcao', 1500, '2026-12-01')", (boss.id,))
    before = petgear.power_before(petgear.worn(con, pid))
    con.execute("PRAGMA user_version = 76")
    con.commit()
    con.close()
    with db.connect(settings.db_path) as con:  # o banco de antes da troca: a migração 77 roda na subida
        worn = petgear.worn(con, pid)
        assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
        assert len(worn) == 6 and before <= petgear.power(worn) < before * petgear.GROWTH ** 6
        assert con.execute("SELECT MIN(best) FROM pet_lairs WHERE user_id = ?", (boss.id,)).fetchone()[0] == \
            (1500 - petlair.FIRST - petlair.OPEN_BELOW * petlair.BASE_STEP) // petlair.STEP + 1  # aberto nos graus de então e convertido
