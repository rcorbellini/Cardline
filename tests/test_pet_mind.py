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


def test_the_habit_takes_out_what_happens_whatever_he_chooses():
    # ferido, ele cai de qualquer jeito: a jogada que ele fez não leva a culpa toda, só o que ficou abaixo do Hábito
    f = fighter(hp=20.0)
    petmind.segment(f, 0.0, "hesita", {"dor>hesita": 1.0}, False)
    f["hp"], f["taken_sum"] = 0.0, 20.0
    raw = petmind.lesson(f, False, .3)["dor>hesita"]
    g = fighter(hp=20.0)
    g["habits"] = petmind.habits_after({}, {"sit_v": {"ferido": [-1.0, 1]}}, False, rate=1.0)
    petmind.segment(g, 0.0, "hesita", {"dor>hesita": 1.0}, False)
    g["hp"], g["taken_sum"] = 0.0, 20.0
    assert petmind.lesson(g, False, .3)["dor>hesita"] > raw
    # e o resultado ensina pelo quanto surpreendeu: quem sempre perde não aprende a derrota de novo
    assert g["habits"]["resultado"] == -1.0


def test_the_day_waits_in_a_draft_and_the_sleep_firms_it():
    st = {"rarity": "comum", "learned": {}}
    petmind.draft(st, {"dor>hesita": .2}, "desafio", 1000.0)
    petmind.draft(st, {"dor>hesita": .1, "rival>ataca": -.1}, "arena", 2000.0)
    assert st["learned"] == {} and petmind.pending(st) and st["mind"]["draft"]["n"] == 2
    assert not petmind.due(st, 2000.0) and petmind.due(st, 1000.0 + petmind.DRAFT_MAX)
    out = petmind.consolidate(st, 5000.0)
    assert st["learned"]["dor>hesita"] == pytest.approx(.3) and st["learned"]["rival>ataca"] == pytest.approx(-.1)
    assert not petmind.pending(st) and out["night"]["n"] == 2 and out["night"]["where"] == {"desafio": 1, "arena": 1}
    assert petmind.consolidate(st, 6000.0) is None
    assert "Dormiu e acordou diferente" in petmind.night_line("Gota", st["mind"]["night"])
    assert petmind.view(st)["night"]["moved"][0]["delta"] == pytest.approx(.3)


def test_the_pet_firms_the_day_when_he_sleeps():
    from cardline import pet
    t0 = 1_800_000_000.0
    st = pet._fresh(dict.fromkeys(pet.STATS, 10), t0, 11)
    petmind.draft(st, {"dor>hesita": .2}, "desafio", t0)
    pet.advance(st, t0 + 600)  # acordado: o rascunho espera
    assert petmind.pending(st) and not st["learned"].get("dor>hesita")
    st["energy"], st["sleep_until"] = 20.0, t0 + 600 + 4 * 3600
    pet.advance(st, t0 + 1200)
    assert not petmind.pending(st) and st["learned"]["dor>hesita"] == pytest.approx(.2)
    assert st["mind"]["night"]["why"] == "sono"


def test_the_young_learn_faster_and_the_old_keep_more():
    assert petmind.rate("filhote") > petmind.rate("jovem") > petmind.rate("adulto") > petmind.rate("veterano")
    assert petmind.forget("filhote") > petmind.forget("adulto") > petmind.forget("veterano")
    old = {"dor>hesita": .5}
    assert petmind.apply(old, {}, petmind.forget("veterano"))["dor>hesita"] > petmind.apply(old, {}, petmind.forget("filhote"))["dor>hesita"]
    st = {"learned": dict(old)}
    for _ in range(3):
        petmind.draft(st, {}, "desafio", 0.0, petmind.forget("veterano"))
    petmind.consolidate(st, 1.0)
    assert st["learned"]["dor>hesita"] == pytest.approx(.5 * (1 - petmind.forget("veterano")) ** 3, abs=.002)
