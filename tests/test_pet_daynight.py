"""O dia e a noite pelos eixos (20/12/2026): a noite da cena (19h às 6h, no horário do jogo) pesa a Coragem, a
Curiosidade, o Laço e a Emoção; o dia, a Disciplina e o Orgulho. Cada eixo tem dois lados: ganha numa hora, perde noutra."""

from datetime import datetime

from cardline import pet, petidentity, petlean

NIGHT = datetime(2026, 12, 20, 22, 0, tzinfo=petlean.TZ).timestamp()
DAY = datetime(2026, 12, 20, 11, 0, tzinfo=petlean.TZ).timestamp()


def with_axes(at: float, **axes) -> dict:
    ident = petidentity.from_seed(7)
    ident["base"].update(axes)
    return {"identity": ident, "at": at, "style": None}


def test_the_night_is_the_scene_night_in_the_game_clock():
    assert petlean.is_night(NIGHT) and not petlean.is_night(DAY)
    assert petlean.is_night(datetime(2026, 12, 20, 5, 59, tzinfo=petlean.TZ).timestamp())
    assert not petlean.is_night(datetime(2026, 12, 20, 6, 0, tzinfo=petlean.TZ).timestamp())
    assert petlean.is_night(datetime(2026, 12, 20, 19, 0, tzinfo=petlean.TZ).timestamp())


def test_at_night_the_bold_goes_in_and_the_cautious_hesitates():
    bold, shy = with_axes(NIGHT, coragem=.8), with_axes(NIGHT, coragem=-.8)
    assert any(to == "ataca" for _, _, to, _ in petlean.knobs(bold)["nudge"]) and "noite" in petlean.knobs(bold)["from"]
    assert any(to == "hesita" for _, _, to, _ in petlean.knobs(shy)["nudge"])
    assert "noite" not in petlean.knobs(with_axes(DAY, coragem=.8))["from"]  # de dia, nada
    assert petlean.knobs(with_axes(NIGHT, emocao=.8))["pain"] > 1 > petlean.knobs(with_axes(NIGHT, emocao=-.8))["pain"]


def test_each_axis_wins_at_one_hour_and_loses_at_the_other():
    explorer, homebody = with_axes(NIGHT, curiosidade=.8, laco=0), with_axes(NIGHT, curiosidade=-.8, laco=0)
    assert petlean.night_roam(explorer, NIGHT) > 1 > petlean.night_roam(homebody, NIGHT)
    assert petlean.night_roam(with_axes(DAY, orgulho=-.8), DAY) < 1 < petlean.night_roam(with_axes(DAY, orgulho=.8), DAY)
    assert petlean.trip(explorer, NIGHT)["luck"] > 1 > petlean.trip(homebody, NIGHT)["luck"]
    assert petlean.trip(explorer, DAY)["luck"] == 1.0


def test_by_day_the_methodical_trains_better():
    base = {"energy": 100.0, "skill": {"forca": .2}, "stats": {"forca": 100}}
    neat = base | with_axes(DAY, disciplina=.8)
    rash = base | with_axes(DAY, disciplina=-.8)
    assert pet._ease(neat, "forca", .5, DAY) > pet._ease(rash, "forca", .5, DAY)
    assert pet._ease(neat, "forca", .5, NIGHT) == pet._ease(rash, "forca", .5, NIGHT)
