"""A Mente (`petmind`): o crédito por jogada e os Instintos. A jogada que deu certo para ele fica, mesmo numa luta perdida;
o resultado conta pouco."""

import pytest

from cardline import petidentity, petmind


def fighter(seed: int = 11, hp: float = 100.0) -> dict:
    st = {"rarity": "comum"}
    petidentity.ensure(st, seed)
    return {"hp": hp, "hp_max": 100.0, "dealt_sum": 0.0, "taken_sum": 0.0, "seg": None, "acct": {}, "acct_e": {},
            "instinct": petmind.instinct(st, seed), "trace": {}, "state": st}


def test_a_good_move_is_kept_even_in_a_lost_fight_and_a_bad_one_weakens_in_a_win():
    f = fighter()
    petmind.segment(f, 0.0, "ataca", {"vantagem>ataca": 1.0}, False)
    f["dealt_sum"] += 40  # o avanço rendeu
    petmind.segment(f, 2.0, "defende", {"medo>defende": 1.0}, False)
    f["taken_sum"] += 50  # a guarda não segurou nada
    lost = petmind.lesson(f, False, .3)
    assert lost["vantagem>ataca"] > 0 > lost["medo>defende"]
    g = fighter()
    petmind.segment(g, 0.0, "defende", {"medo>defende": 1.0}, False)
    g["taken_sum"] += 50
    assert petmind.lesson(g, True, .3)["medo>defende"] < 0


def test_two_natures_learn_different_things_from_the_same_trade():
    def lesson(axes):
        f = fighter()
        f["state"]["identity"]["base"].update(axes)
        f["instinct"] = petmind.instinct(f["state"], 11)
        petmind.segment(f, 0.0, "ataca", {"vantagem>ataca": 1.0}, False)
        f["dealt_sum"] += 20
        f["taken_sum"] += 25  # deu menos do que levou
        return petmind.lesson(f, True, .3)["vantagem>ataca"]
    assert lesson({"coragem": 1.0}) > lesson({"coragem": -1.0})


def test_forgetting_pulls_fight_links_back_and_the_lesson_stays_in_bounds():
    learned = {"vantagem>ataca": 1.0, "carinho>calmo": .5}
    out = petmind.apply(learned, {})
    assert out["vantagem>ataca"] == pytest.approx(1.0 * (1 - petmind.FORGET)) and out["carinho>calmo"] == .5
    huge = petmind.apply({}, {"vantagem>ataca": 50.0})
    assert huge["vantagem>ataca"] <= 1.2


def test_the_ruled_move_is_not_credited_to_the_network():
    f = fighter()
    petmind.segment(f, 0.0, "ataca", {"vantagem>ataca": 1.0}, False)
    f["dealt_sum"] += 40
    petmind.drop(f, 1.0)  # a regra trocou a próxima: o trecho fecha, e nada novo abre
    f["taken_sum"] += 90
    petmind.close(f, 2.0)
    assert set(f["acct"]) == {"vantagem>ataca"} and f["acct"]["vantagem>ataca"] > 0
