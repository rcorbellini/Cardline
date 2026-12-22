"""O motor das inclinações (`petlean`): os traços de nascença e as Marcas mudam a decisão na arena e no desafio, nunca o
dano."""

from cardline import pet  # noqa: F401  (o pet primeiro: o petarena o importa no meio)
from cardline import petarena, petbehavior, petbirth, petlean, petmoments
from scripts.arena_balance import NOW, TREE_LEVELS, make, tree_kit

LEVEL = 60
ALLOWED = {"sense", "pain", "target", "rules", "nudge"}  # nada que mexa num número de força


def fighter(seed: int, lean: str | None, now: float) -> dict:
    row, st, items = make(seed=seed, level=LEVEL, gear=dict(TREE_LEVELS)[LEVEL], learned={}, **tree_kit("golpe", LEVEL, element="mare"))
    st["birth"] = {"traits": [lean] if lean in petbirth.TRAITS else []}
    st["moments"] = {"marks": {lean: {"at": 0}}} if lean in petmoments.MARKS else {}
    return petarena.fighter(row, st, items, now)


def duels(lean: str | None, n: int = 25) -> dict[str, int]:
    out = {"ataca": 0, "defende": 0, "especial": 0, "hesita": 0, "jeito": 0}
    for k in range(n):
        now = NOW + k * 600
        fs = [fighter(7000 + k, lean, now), fighter(90_000 + k, None, now)]
        petarena.brawl(fs, petarena.pacts(fs, k, (0, 1)), now, k, petarena.TIME, last=True, hunt=True)
        for key, v in fs[0]["seen"].items():
            _, _, did, why, _ = key.split("|")
            out[did] += v
            out["jeito"] += v if why == "jeito" else 0
    return out


def test_every_lean_belongs_to_a_trait_or_a_mark_and_none_touches_strength():
    for key, lean in petlean.LEANS.items():
        assert key in petbirth.TRAITS or key in petmoments.MARKS or key.removeprefix("juramento:") in petmoments.OATHS, key
        assert set(lean) <= ALLOWED, key
    assert "jeito" in petbehavior.REASONS


def test_the_healed_wound_stops_weighing_and_the_hidden_trait_still_does():
    st = {"birth": {"traits": ["teimoso", "leal"], "found": {"teimoso": 0}},
          "moments": {"marks": {"desacreditado": {"at": 0, "healed": 5}, "confiante": {"at": 0}}}}
    k = petlean.knobs(st)
    assert k["from"] == ["teimoso", "leal", "confiante"]  # o Leal escondido vale; a ferida curada não
    assert "sticky" in k["target"] and "alone_hesitates" in k["rules"] and "equal_hesitates" not in k["rules"]


def test_the_lesson_of_a_loss_goes_through_the_marks():
    assert petlean.learn_scale({"moments": {"marks": {"resiliente": {"at": 0}}}}, -.3) == .5
    assert petlean.learn_scale({"moments": {"marks": {"resiliente": {"at": 0}}}}, .3) == 1.0
    assert petlean.learn_scale({"moments": {"marks": {"aprendeu_a_mudar": {"at": 0}}}}, -.3) == 1.3


def test_a_trait_changes_what_he_does_in_a_duel_and_the_why_says_it_was_his_way():
    twin, restless, loyal = duels(None), duels("inquieto"), duels("leal")
    share = lambda c, m: c[m] / sum(c[x] for x in ("ataca", "defende", "especial", "hesita"))  # noqa: E731
    assert twin["jeito"] == 0
    assert restless["jeito"] > 0 and share(restless, "defende") < share(twin, "defende")  # o Inquieto larga a guarda
    assert loyal["jeito"] > 0 and share(loyal, "defende") > share(twin, "defende")  # o Leal sozinho segura


def test_the_other_places_take_his_way_through_their_own_rules_never_strength():
    def of(key):
        return {"birth": {"traits": [key]}} if key in petbirth.TRAITS else {"moments": {"marks": {key: {"at": 0}}}}
    for table in (petlean.DEFENSE, petlean.BOSS, petlean.TRIP):
        for key, knobs in table.items():
            assert key in petbirth.TRAITS or key in petmoments.MARKS or key.removeprefix("juramento:") in petmoments.OATHS, key
            assert set(knobs) <= {"retarget", "roam", "pref", "escape", "wounded", "hours", "luck", "avoid"}, key
    assert petlean.defense(of("teimoso"))["retarget"] > 0 > petlean.defense(of("inquieto"))["retarget"]
    assert petlean.defense(of("leal"))["roam"] < 1 < petlean.defense(of("inquieto"))["roam"]
    assert petlean.boss(of("cauteloso"))["pref"] > 0 > petlean.boss(of("impulsivo"))["pref"]
    assert petlean.boss(of("oportunista"))["wounded"]
    assert petlean.trip(of("xereta"))["hours"] > 1 > petlean.trip(of("grudento"))["hours"]
    # um traço ajuda num lugar e custa noutro: o Teimoso insiste na defesa e não troca de alvo na arena
    assert "sticky" in petlean.knobs(of("teimoso"))["target"]


def test_the_wary_one_turns_back_before_the_guardian():
    from cardline import pet
    key = next(k for k in pet.TRIP_GUARD)
    calm = dict.fromkeys(pet.PERSONAS, 0.0)
    hours = pet.TRIPS[key]["hours"]
    brave = pet.trip_plan(1, key, calm, 1, hours, None, fight=1)
    wary = pet.trip_plan(1, key, calm, 1, hours, None, fight=1, lean=petlean.trip({"birth": {"traits": ["desconfiado"]}}))
    assert brave["guard"] and not wary["guard"]
    assert any("deu a volta" in line for line in wary["lines"])
