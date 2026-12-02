"""O desenho dos vinte únicos: o traço de cada um no corpo e os rastros das botas (as Sandálias da Maré Cheia, as do
Vento Verde e as Grevas do Trovão)."""

from cardline import pet, petart, petunique

BODIES = ("bolota", "bipede", "quadrupede", "ave", "serpente", "fantasma", "inseto", "golem", "anfibio")


def _frame(body: str, kind: str, shape: int, index: int = 0) -> list[str]:
    return petart.frame(11, "folha", "adulto", None, "walk", index, body=body, gear=[(kind, shape, "lendario")])


def test_each_unique_has_its_own_look_on_every_body():
    shapes = [petart.unique_shape(k) for k in petunique.UNIQUES]
    assert len(set(shapes)) == len(petunique.UNIQUES) and all(s >= petart.UNIQUE_SHAPE for s in shapes)
    assert [petart.unique_shape(k) for k in petunique.NEW] == list(range(8, 16))  # o número dos de 02/12/2026 não mudou
    for key, u in petunique.UNIQUES.items():
        looks = set()
        for body in BODIES:
            mine = _frame(body, u["kind"], petart.unique_shape(key))
            assert mine != _frame(body, u["kind"], u["shape"]), (key, body)  # não é o lendário genérico do tipo
            assert mine == _frame(body, u["kind"], petart.unique_shape(key))  # o mesmo bichinho sai sempre igual
            assert not any(ch != "." for row in (mine[0], mine[1]) for ch in row)  # a beira de cima fica livre
            looks.add(tuple(mine))
        assert len(looks) == len(BODIES)


def test_two_uniques_of_the_same_kind_never_look_the_same():
    for kind in petart.GEAR_KINDS:
        keys = petunique.of_kind(kind)
        for body in BODIES:
            frames = {tuple(_frame(body, kind, petart.unique_shape(k))) for k in keys}
            assert len(frames) == len(keys), (kind, body)


def test_the_unique_look_rides_on_the_item_and_only_on_the_legendary():
    item = {"kind": "botas", "shape": 1, "rarity": "lendario", "effect": "sandalias_mare", "element": "mare", "seed": 3, "level": 1}
    assert pet._look(item) == petart.unique_shape("sandalias_mare")
    assert pet._look(dict(item, effect="sandalias_vento")) == petart.unique_shape("sandalias_vento")  # o de antes também
    assert pet._look(dict(item, rarity="epico", effect="furia")) == 1


def test_the_boots_leave_their_trail_unless_one_was_bought():
    item = {"kind": "botas", "shape": 1, "rarity": "lendario", "effect": "sandalias_mare", "element": "mare", "seed": 3, "level": 1}
    assert pet._look_args({}, [item])["trail"] == "mare_cheia"
    assert pet._look_args({"look": {"rastro": "estrelas"}}, [item])["trail"] == "estrelas"
    assert pet._look_args({}, [dict(item, effect="sandalias_vento")])["trail"] == "vento_verde"
    assert pet._look_args({}, [dict(item, effect="grevas_trovao")])["trail"] == "trovao"
    assert not pet._look_args({}, [dict(item, effect="botas_carapaca")]).get("trail")
    assert not pet._look_args({}, [dict(item, effect="grevas_trovao", rarity="epico")]).get("trail")


def test_a_lentidao_de_cada_contexto_fala_so_do_lugar_dela():
    """O dono (02/12/2026): na defesa, o texto não fala da arena. A lentidão em volta tira só o movimento na defesa e contra
    os chefões, e o movimento e o ataque na arena; sem contexto, diz os dois lugares."""
    from cardline import petgear, petunique
    d = petunique.describe("monoculo_fundo", petgear.mod_text)
    ctx = {c["key"]: c["text"] for c in d["contexts"]}
    assert ctx["pve"].endswith("de lentidão em volta (no movimento)") and "arena" not in ctx["pve"]
    assert "(no movimento e no ataque)" in ctx["pvp"]
    assert "na arena, no movimento e no ataque" in petgear.mod_text({"slow": 1.3})
