from cardline.pet import RARE_OF, petdefense
from scripts import bichinho_grande_ruptura as rupture


def test_bau_parcial_paga_remedio_e_comida_pelo_progresso():
    assert rupture.chest(0) == {"remedio": 2}
    assert rupture.chest(44) == {"remedio": 2}
    assert rupture.chest(45) == {"remedio": 2, "comida_rara": 2}
    assert rupture.chest(75, rank=1) == {"remedio": 2, "comida_rara": 2}
    assert rupture.chest(75, boss_down=True, eligible=False) == {}


def test_a_vitoria_entrega_consumiveis_e_o_podio_entrega_mais():
    rare = dict.fromkeys(RARE_OF.values(), 10) | {"pimenta_dragao": 30}
    assert sum(rare.values()) == 80
    for rank, count in ((None, 2), (3, 4), (2, 4), (1, 6)):
        assert rupture.chest(75, boss_down=True, rank=rank, boss_element="brasa") == {"remedio": count, "acai": count} | rare


def test_chefe_neutro_tem_uma_rara_em_destaque_por_edicao():
    featured = rupture.featured_rare(None, edition=3)
    assert featured in RARE_OF.values()
    assert featured == rupture.featured_rare(None, edition=3)
    prize = rupture.chest(75, boss_down=True, edition=3)
    assert prize[featured] == 30
    assert all(prize[k] == 10 for k in RARE_OF.values() if k != featured)


def test_relogio_exige_frentes_simultaneas():
    def win(*args, **kwargs):
        return {"passed": True}

    fronts = rupture.FRONTS
    data = {place: {1: {}, 2: {}, 3: {}} for place, _, _ in fronts}
    result = rupture.run_event(win, 100, data, fronts, [(1,)] * 3, sequential=True)
    assert result.progress == [30, 30, 11]

    result = rupture.run_event(win, 100, data, fronts, [(1,), (2,), (3,)])
    assert result.progress == [30, 30, 30]
    assert result.last_win == 3040


def test_corrupcao_chega_a_levas_abertas():
    changes = {}

    def win(place, level, team, *, seed, shared, corruption):
        changes[seed] = corruption
        return {"passed": True}

    fronts = rupture.FRONTS
    data = {place: {1: {}, 2: {}, 3: {}} for place, _, _ in fronts}
    rupture.run_event(win, 100, data, fronts, [(1,), (2,), (3,)])
    assert changes["ruptura:praia:1"] == ((0, rupture.health_scale(0)),)
    assert changes["ruptura:vulcao:1"] == (
        (0, rupture.health_scale(0)),
        (60, rupture.health_scale(1)),
        (80, rupture.health_scale(2)),
    )
    assert changes["ruptura:praia:2"][0] == (0, rupture.health_scale(1))


def test_cinco_frentes_terminam_em_26_minutos_e_20_segundos_no_cenario_ideal():
    def win(*args, **kwargs):
        return {"passed": True}

    fronts = [(place, 1, i * 20) for i, place in enumerate(rupture.FIVE_FRONTS)]
    data = {place: {a: {} for a in range(5)} for place, _, _ in fronts}
    result = rupture.run_event(win, 100, data, fronts, [(a,) for a in range(5)], waves=15, deadline=2400)
    assert result.progress == [15] * 5
    assert result.last_win == 1580

    result = rupture.run_event(win, 100, data, fronts, [(0,)] * 5, sequential=True, waves=15, deadline=2400)
    assert sum(result.progress) <= 24
    assert 3 * 24 < 5 * 15


def test_sorteio_tem_um_circuito_e_troca_o_conjunto_anterior():
    fronts, exposures = rupture.draw_fronts(3)
    assert (fronts, exposures) == rupture.draw_fronts(3)
    places = {place for place, _, _ in fronts}
    assert len(places) == 5
    assert len({e.reaction for e in exposures}) == 5
    cursor = 0
    for _ in range(4):
        cursor = exposures[cursor].source
        assert cursor != 0
    assert exposures[cursor].source == 0

    following, _ = rupture.draw_fronts(3, previous=places)
    assert len({place for place, _, _ in following}) == 5
    assert {place for place, _, _ in following} != places


def test_a_ordem_decide_quem_recebe_pulso_e_pode_bloquear_a_ultima_leva():
    def simulate(place, level, team, *, seed, shared, corruption, reaction=None):
        return {"passed": reaction != "escudos"}

    fronts = (("praia", 1, 0), ("pedreira", 1, 20))
    data = {"praia": {1: {}}, "pedreira": {2: {}}}
    exposures = [rupture.Exposure(1, 21, "horda"), rupture.Exposure(0, 21, "escudos")]
    config = {"waves": 1, "deadline": 400, "exposures": exposures}
    win = rupture.run_event(simulate, 100, data, fronts, [(1,), (2,)], holds=(1, 0), **config)
    loss = rupture.run_event(simulate, 100, data, fronts, [(1,), (2,)], holds=(0, 1), **config)
    control = rupture.run_event(simulate, 100, data, fronts, [(1,), (2,)], holds=(0, 1), pulse=0, **config)
    assert win.order == ["pedreira", "praia"]
    assert loss.order == ["praia"]
    assert control.order == ["praia", "pedreira"]


def test_motor_aumenta_vida_em_campo_e_na_fila(monkeypatch):
    first = petdefense.roster("praca", 1)[0] | {"hp": 100, "speed": 0}
    monkeypatch.setattr(petdefense, "SURVIVAL", ())
    monkeypatch.setattr(petdefense, "roster", lambda place, level: [first.copy(), first | {"t": 5}])
    simulate = rupture.with_corruption(petdefense)
    plain = petdefense.simulate("praca", 1, [], record=True, seed="ruptura")
    assert simulate("praca", 1, [], record=True, seed="ruptura") == plain
    changed = simulate("praca", 1, [], record=True, seed="ruptura", corruption=((3, 2),))
    assert [m["hp"] for m in changed["tracks"]] == [200, 200]
