"""As relações agindo sozinhas (20/12/2026): o amigo que ele encontra ganha um presente da sacola dele, e o rival que ele
encontra é chamado para o 1x1. As mesmas ações do dono, com as mesmas regras, uma vez por dia cada, por conta própria."""

import pytest

from cardline import db, pet
from tests.test_pet import DAY, T0, notes, patch_state, people, row_of, settings, state_of  # noqa: F401  (os fixtures vêm de lá)

pytestmark = pytest.mark.contas


def meet(con, *ids, place="praca"):
    for i in ids:
        patch_state(con, i, place=place, sleep_until=0, food=80.0, joy=80.0, health=100.0, at=T0)
        with con:
            con.execute("UPDATE pets SET place = ? WHERE id = ?", (place, i))


def gifts(con, pet_id):
    return [r[0] for r in con.execute("SELECT text FROM pet_events WHERE pet_id = ? AND kind = 'gift' ORDER BY id", (pet_id,))]


def test_he_gives_his_friend_one_present_a_day_and_it_is_the_owners_present_of_the_day(settings, people):
    con, boss, friend, third = people
    mine = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    theirs = pet.hatch(con, third.id, None, "Trovão", now=T0)
    meet(con, mine, theirs)
    patch_state(con, mine, items={"biscoito": 2, "fruta": 1}, bonds={str(theirs): {"name": "Trovão", "combos": 40, "seen": T0}})
    st = state_of(con, mine)
    with con:
        assert pet._auto_gift(con, row_of(con, mine), st, T0 + 60, 0.0, 1.0)
    assert sum(st["items"].values()) == 2  # saiu uma comida da sacola, a que o Trovão mais gosta
    assert "sozinho" in gifts(con, theirs)[0] and "por conta própria" in notes(con, third.id)[0]
    with con:
        assert not pet._auto_gift(con, row_of(con, mine), st, T0 + 120, 0.0, 1.0)  # um por dia
    with con:
        pet._save(con, row_of(con, mine), st, T0 + 120)
    with pytest.raises(pet.Limit):  # é o presente do dia da conta para ele, como o do dono
        pet.gift(con, boss, theirs, "biscoito" if st["items"].get("biscoito") else "fruta", now=T0 + 180)
    st = state_of(con, mine)
    with con:
        assert pet._auto_gift(con, row_of(con, mine), st, T0 + DAY, 0.0, 1.0)  # no dia seguinte, de novo


def test_no_present_without_a_strong_friendship_in_the_same_place_from_an_account_he_can_see(settings, people):
    con, boss, friend, third = people
    mine = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    theirs = pet.hatch(con, third.id, None, "Trovão", now=T0)
    hers = pet.hatch(con, friend.id, None, "Pipoca", now=T0)  # a amiga é privada
    meet(con, mine, theirs, hers)
    patch_state(con, mine, items={"biscoito": 3}, bonds={str(theirs): {"name": "Trovão", "combos": 1, "seen": T0},  # sem laço
                                                       str(hers): {"name": "Pipoca", "combos": 40, "seen": T0}})
    st = state_of(con, mine)
    with con:
        assert not pet._auto_gift(con, row_of(con, mine), st, T0 + 60, 0.0, 1.0)
    st["bonds"][str(theirs)]["combos"] = 40
    st["place"] = "campo"  # longe dele
    with con:
        assert not pet._auto_gift(con, row_of(con, mine), st, T0 + 60, 0.0, 1.0)
    st["place"] = "praca"
    st["items"] = {"remedio": 2}  # remédio e o que é raro ficam para o dono decidir
    with con:
        assert not pet._auto_gift(con, row_of(con, mine), st, T0 + 60, 0.0, 1.0)


def test_he_calls_his_rival_once_a_day_and_the_cautious_one_measures_the_danger(settings, people):
    con, boss, friend, third = people
    mine = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    theirs = pet.hatch(con, third.id, None, "Trovão", now=T0)
    meet(con, mine, theirs)
    patch_state(con, mine, rivals={str(theirs): {"name": "Trovão", "lost": 3, "won": 0, "at": T0}})
    st = state_of(con, mine)
    with con:
        assert pet._auto_duel(con, row_of(con, mine), st, T0 + 60, 0.0, 1.0)
    fight = con.execute("SELECT a_pet, b_pet FROM pet_battles ORDER BY id DESC").fetchone()
    assert tuple(fight) == (mine, theirs)
    assert any("sozinho" in t for t in notes(con, third.id))
    with con:
        assert not pet._auto_duel(con, row_of(con, mine), st, T0 + 120, 0.0, 1.0)  # um por dia
    # o cauteloso não chama o rival bem mais forte
    st = state_of(con, mine)
    st["identity"]["base"]["coragem"] = -.8
    st["rivals"][str(theirs)]["lost"] = 9
    patch_state(con, theirs, stats={s: 400 for s in pet.STATS})
    with con:
        assert not pet._auto_duel(con, row_of(con, mine), st, T0 + DAY, 0.0, 1.0)
    st["identity"]["base"]["coragem"] = .8  # o ousado chama assim mesmo
    with con:
        assert pet._auto_duel(con, row_of(con, mine), st, T0 + DAY, 0.0, 1.0)


def test_the_respected_rival_is_not_called(settings, people):
    con, boss, friend, third = people
    mine = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    theirs = pet.hatch(con, third.id, None, "Trovão", now=T0)
    meet(con, mine, theirs)
    patch_state(con, mine, rivals={str(theirs): {"name": "Trovão", "lost": 0, "won": 4, "at": T0}})  # vencida: é respeito
    st = state_of(con, mine)
    with con:
        assert not pet._auto_duel(con, row_of(con, mine), st, T0 + 60, 0.0, 1.0)
