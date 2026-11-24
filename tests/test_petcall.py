"""O chamado de amigos no chefão de evento (a sugestão #18 da caixa): o Berrante do ferreiro, a prévia de quem vem, o
chamado de bichinhos de verdade, a volta sozinha e o "tirar de lá"."""

import json

import pytest

from cardline import pet, petgear, petshop
from tests.test_pet import HOUR, T0, WELL, people, patch_state, settings, state_of  # noqa: F401  (os fixtures vêm de lá)
from tests.test_pet import _no_daily_goals  # noqa: F401

pytestmark = pytest.mark.contas


def test_the_horn_costs_4500_then_12000_two_a_day_sells_only_at_the_fair_and_survives_the_pet(settings, people):
    con, boss, friend, third = people
    first = pet.hatch(con, boss.id, None, "Corneteiro", now=T0)
    patch_state(con, first, coins=100_000)
    with pytest.raises(ValueError, match="A loja fica na Feira"):
        pet.act(con, boss.id, "berrante", now=T0 + 1)
    pet.act(con, boss.id, "ir", "feira", now=T0 + 2)
    assert pet.market(con, boss.id, now=T0 + 3)["berrante"] == {"price": 4_500, "left": 2, "day": 2, "prices": [4_500, 12_000], "have": 0}
    out = pet.act(con, boss.id, "berrante", now=T0 + 4)
    assert "4500" in out["text"] and state_of(con, first)["coins"] == 95_500 and petgear.mats(con, boss.id)["berrante"] == 1
    assert pet.market(con, boss.id, now=T0 + 5)["berrante"]["price"] == 12_000
    pet.act(con, boss.id, "berrante", now=T0 + 6)
    assert state_of(con, first)["coins"] == 83_500 and petgear.mats(con, boss.id)["berrante"] == 2
    # o limite é o de venda (dois por dia); o que se guarda não tem teto e amanhã tem mais
    with pytest.raises(pet.Limit, match="só vende 2 berrantes por dia"):
        pet.act(con, boss.id, "berrante", now=T0 + 7)
    assert pet.market(con, boss.id, now=T0 + 8)["berrante"]["price"] is None
    pet.act(con, boss.id, "berrante", now=T0 + 24 * HOUR)
    assert petgear.mats(con, boss.id)["berrante"] == 3
    # sem moedas, não compra e não anda o contador
    patch_state(con, first, coins=100)
    with pytest.raises(ValueError, match="Faltam moedas"):
        pet.act(con, boss.id, "berrante", now=T0 + 24 * HOUR + 1)
    assert petgear.mats(con, boss.id)["berrante"] == 3
    # o berrante é da conta: sobrevive à morte do bichinho
    pet.retire(con, boss.id, now=T0 + 25 * HOUR)
    assert petgear.mats(con, boss.id)["berrante"] == 3
    # o fluxo da economia anota o ralo
    spent = con.execute("SELECT SUM(spend) FROM pet_flow WHERE user_id = ? AND res = 'moedas' AND src = 'berrante'", (boss.id,)).fetchone()[0]
    assert spent == 4_500 + 12_000 + 4_500
    assert petshop.BERRANTE_PRICES == (4_500, 12_000)
