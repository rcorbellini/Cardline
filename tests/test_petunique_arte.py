"""O desenho dos lendários de 02/12/2026 (petunique.NEW): o traço de cada um no corpo e o rastro das Sandálias."""

from cardline import pet, petart, petunique

BODIES = ("bolota", "bipede", "quadrupede", "ave", "serpente", "fantasma", "inseto", "golem", "anfibio")


def _frame(body: str, kind: str, shape: int, index: int = 0) -> list[str]:
    return petart.frame(11, "folha", "adulto", None, "walk", index, body=body, gear=[(kind, shape, "lendario")])


def test_each_new_unique_has_its_own_look_on_every_body():
    shapes = [petart.unique_shape(k) for k in petunique.NEW]
    assert len(set(shapes)) == len(petunique.NEW) and all(s >= petart.UNIQUE_SHAPE for s in shapes)
    assert all(petart.unique_shape(k) is None for k in petunique.UNIQUES if k not in petunique.NEW)  # os de antes não mudam
    for key in petunique.NEW:
        u = petunique.UNIQUES[key]
        for body in BODIES:
            mine = _frame(body, u["kind"], petart.unique_shape(key))
            assert mine != _frame(body, u["kind"], u["shape"]), (key, body)  # não é o lendário genérico do tipo
            assert mine == _frame(body, u["kind"], petart.unique_shape(key))  # o mesmo bichinho sai sempre igual
            assert not any(ch != "." for row in (mine[0], mine[1]) for ch in row)  # a beira de cima fica livre


def test_the_unique_look_rides_on_the_item_and_only_on_the_legendary():
    item = {"kind": "botas", "shape": 1, "rarity": "lendario", "effect": "sandalias_mare", "element": "mare", "seed": 3, "level": 1}
    assert pet._look(item) == petart.unique_shape("sandalias_mare")
    assert pet._look(dict(item, effect="sandalias_vento")) == 1  # o único de antes fica no desenho do tipo
    assert pet._look(dict(item, rarity="epico", effect="furia")) == 1


def test_the_tide_sandals_leave_their_trail_unless_one_was_bought():
    item = {"kind": "botas", "shape": 1, "rarity": "lendario", "effect": "sandalias_mare", "element": "mare", "seed": 3, "level": 1}
    assert pet._look_args({}, [item])["trail"] == "mare_cheia"
    assert pet._look_args({"look": {"rastro": "estrelas"}}, [item])["trail"] == "estrelas"
    assert not pet._look_args({}, [dict(item, effect="grevas_trovao")]).get("trail")
