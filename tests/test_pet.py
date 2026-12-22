"""O bichinho: a rede neural, o desenho, o nascimento, o tempo e a morte, os elementos, o cuidado, o treino com o mini
jogo, os lugares, as pipelines e as lutas."""

import copy
import json
import colorsys
import random
import re
from collections import Counter
import sqlite3

import pytest
from fastapi.testclient import TestClient

from cardline import accounts, auth, db, follows, pet, petarena, petchest, petart, petbrain, petdefense, petfighter, petgear, petgoals, petlair, petlean, petlegacy, petpower, petreunion, petshop, petskills, pettalents, petunique, pipeline
from cardline.collection import register, save_scan
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas  # cada conta entra com a própria sessão
REAL_PICKS = petgoals.picks  # o sorteio de verdade dos objetivos (o fixture `_no_daily_goals` troca ele nos outros testes)

T0 = 1_800_000_000.0  # um instante fixo: as regras recebem a hora, e o teste anda no tempo
HOUR, DAY = 3600.0, 86400.0


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


@pytest.fixture
def people(settings):
    """O dono (perfil público), a amiga (perfil privado) e uma terceira conta (pública), com cartas de três tintas."""
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    friend = auth.upsert_user(con, "amiga@teste.dev", "Amiga Souza")
    third = auth.upsert_user(con, "outra@teste.dev", "Outra Lima")
    auth.set_profile(con, friend.id, public=False)
    with con:
        con.executemany("INSERT INTO cards(id, set_code, number, name, rarity, ink, usd) VALUES (?, '1', ?, ?, ?, ?, ?)", [
            ("ruby_1", "1", "Moana", "Common", "Ruby", .2), ("ruby_2", "2", "Maui", "Common", "Ruby", .3),
            ("ruby_3", "3", "Mulan", "Legendary", "Ruby", 25.0), ("sap_1", "4", "Elsa", "Common", "Sapphire", .1),
            ("steel_1", "5", "Simba", "Common", "Steel", .1), ("steel_2", "6", "Beast", "Common", "Steel", .2)])
    return con, boss, friend, third


def done_run(settings, con, user_id, cards, name="abertura.mp4", status="done") -> int:
    """Uma pipeline já pronta, com as cartas registradas na coleção."""
    video = settings.root / name
    video.write_bytes(name.encode())
    run_id = pipeline.create_run(settings, video, user_id=user_id)
    scan = {"duration": 10.0, "sets": ["1"], "scanned_at": db.now(), "cards": [
        {"uid": f"{n:02d}", "card_id": cid, "foil": False, "t": float(n), "pack": 1, "slot": n, "price_usd": price,
         "crop": f"crops/{n:02d}.jpg"} for n, (cid, price) in enumerate(cards, 1)]}
    save_scan(pipeline.run_folder(settings, run_id), scan)
    if status == "done":
        register(con, run_id, scan)
    with con:
        con.execute("UPDATE runs SET status = ?, finished_at = ? WHERE id = ?", (status, db.now(), run_id))
    return run_id


def state_of(con, pet_id) -> dict:
    return json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (pet_id,)).fetchone()[0])


def patch_state(con, pet_id, **changes) -> None:
    state = state_of(con, pet_id) | changes
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state), pet_id))


RUBY = [("ruby_1", .2), ("ruby_2", .3), ("sap_1", .1)]


def row_of(con, pet_id):
    return con.execute("SELECT * FROM pets WHERE id = ?", (pet_id,)).fetchone()


def boss_hit(con, row, place: str, dmg: float, combos: int, at: float) -> None:
    """Uma conta bate no chefão do lugar nessa hora, pela conta do fechamento da luta solta (`petdefense._boss_apply`): o
    dano dela na vida e no placar do prêmio. Nada se não há chefão lá. (Até 14/12/2026 era o `petdefense._boss_hit` do cerco.)"""
    boss = petdefense.present(con, place, at)
    if boss is not None:
        petdefense._boss_apply(con, row, boss, place, dmg, dmg, combos, at)


def diary(con, pet_id, kind=None) -> list[str]:
    rows = con.execute("SELECT kind, text FROM pet_events WHERE pet_id = ? ORDER BY id", (pet_id,)).fetchall()
    return [r["text"] for r in rows if kind in (None, r["kind"])]


def notes(con, user_id) -> list[str]:
    return [r[0] for r in con.execute("SELECT text FROM notifications WHERE user_id = ? ORDER BY id", (user_id,))]


WELL = dict(food=90.0, energy=100.0, joy=90.0, spoil=80.0, respect=80.0)  # descansado, alimentado e com vínculo: obedece
LAIR_FOOD = {"biscoito": 80, "mel": 80, "amora_noite": 60, "mel_trovao": 50}  # a comida que paga os chamados do covil (petlair.cost)


@pytest.fixture(autouse=True)
def _no_daily_goals(monkeypatch):
    """Os objetivos do dia e da semana saem do sorteio: sem eles, o prêmio de um objetivo não muda as contas dos outros
    testes. Os testes dos objetivos sorteiam os seus (`petgoals.picks`)."""
    monkeypatch.setattr(petgoals, "picks", lambda user_id, now, travel=True: ([], []))


# --- a rede ---------------------------------------------------------------------------------------

def test_the_network_is_the_same_for_the_same_seed_and_each_need_shows_in_what_the_pet_does():
    temper = petbrain.temperament(5)
    assert temper == petbrain.temperament(5) != petbrain.temperament(6)
    assert all(.6 <= v <= 1.5 for v in temper.values())
    hungry = petbrain.run(5, temper, {}, {"fome": 1.0})
    assert hungry.rates == petbrain.run(5, temper, {}, {"fome": 1.0}).rates  # a mesma semente e o mesmo sal: igual
    assert hungry.rates != petbrain.run(5, temper, {}, {"fome": 1.0}, salt=1).rates
    assert len(hungry.raster["fome"]) == petbrain.BINS
    # cada necessidade ganha o motor dela, em bichinhos diferentes
    for seed in (1, 2, 3):
        t = petbrain.temperament(seed)
        for senses, express in (({"fome": 1.0}, "pede"), ({"sono": 1.0}, "cochila"), ({"carinho": 1.0}, "festeja"),
                                ({"falha": 1.0}, "emburra"), ({"trabalho": 1.0}, "observa"), ({"dor": 1.0}, "murcha")):
            assert petbrain.run(seed, t, {}, senses).winner(petbrain.EXPRESS) == express, (seed, senses)
        assert petbrain.run(seed, t, {}, {}).winner(petbrain.EXPRESS) is None  # sem estímulo, fica parado
        # descansado e com vínculo, obedece; cansado, teima
        assert petbrain.run(seed, t, {}, {"comando": 1.0, "vinculo": .8}).winner(petbrain.DECIDE) == "obedece"
        assert petbrain.run(seed, t, {}, {"comando": 1.0, "vinculo": .2, "sono": 1.0}).winner(petbrain.DECIDE) == "teima"


def test_praise_and_scolding_change_what_the_pet_decides_next_time():
    seed, temper = 4, petbrain.temperament(4)
    senses = {"comando": 1.0, "vinculo": .3, "fome": .7}  # com fome e pouco vínculo: teima
    first = petbrain.run(seed, temper, {}, senses)
    assert first.winner(petbrain.DECIDE) == "teima"
    learned = {}
    for _ in range(4):  # a bronca depois de cada teimosia enfraquece as ligações que levaram a ela
        activity = petbrain.run(seed, temper, learned, senses)
        learned = petbrain.learn(learned, petbrain.trace(activity, "teima"), -1.0)
    assert all(k.endswith(">teima") and v < 0 for k, v in learned.items())
    assert min(learned.values()) >= -petbrain.LEARN_MAX
    after = petbrain.run(seed, temper, learned, senses)
    assert after.rates["teima"] < first.rates["teima"]
    assert petbrain.explain(learned)[0]["to"] == petbrain.LABELS["teima"]
    # o elogio desfaz: a recompensa positiva no mesmo rastro leva a ligação de volta
    back = petbrain.learn(learned, {k: 1.0 for k in learned}, 1.0, rate=petbrain.LEARN_MAX * 2)
    assert all(v > 0 for v in back.values())


def test_the_element_tunes_the_senses_and_habit_molds_the_wiring_between_sense_and_mood():
    temper = petbrain.temperament(5)
    plain = petbrain.run(5, temper, {}, {"bronca": 1.0})
    tuned = petbrain.run(5, temper, {}, {"bronca": 1.0}, tune=pet.ELEMENTS["brasa"]["tune"])
    assert tuned.rates["bronca"] < plain.rates["bronca"]  # o de Brasa liga menos para a bronca
    # o costume: a mesma bronca passa a dar mais foco (ou mais tristeza), conforme o que ela virou para ele
    focused = petbrain.mold({}, {"bronca>foco": .3})
    hurt = petbrain.mold({}, {"bronca>triste": .3})
    assert petbrain.run(5, temper, focused, {"bronca": 1.0}).rates["foco"] > plain.rates["foco"]
    assert petbrain.run(5, temper, hurt, {"bronca": 1.0}).rates["triste"] > plain.rates["triste"]
    many = {}
    for _ in range(80):
        many = petbrain.mold(many, {"carinho>calmo": .04, "carinho>triste": -.04}, 1.5)
    assert many == {"carinho>calmo": petbrain.LEARN_MAX, "carinho>triste": -petbrain.LEARN_MAX}  # tem teto
    with pytest.raises(KeyError):  # o costume não mexe na decisão: isso é do elogio e da bronca
        petbrain.mold({}, {"comando>obedece": .1})
    # tudo o que o cuidado molda existe na rede
    used = [k for group in (pet.PETTING, pet.PLAYS) for spec in group.values() for k in spec["mold"]]
    assert set(used) <= petbrain.MOLDABLE


def test_a_repeated_stimulus_is_worth_less_and_the_expectation_follows_the_treats():
    habit = {}
    first = petbrain.habituate(habit, "carinho", 0.0)
    second = petbrain.habituate(habit, "carinho", 1.0)
    third = petbrain.habituate(habit, "carinho", 2.0)
    assert first == 1.0 > second > third  # carinho em seguida vale cada vez menos
    assert petbrain.habituate(habit, "carinho", 2.0 + 3 * 3600) > .95  # e, depois de um tempo, volta a valer
    value = .5
    for _ in range(6):
        value = petbrain.expect(value, True)
    assert value > .9
    assert petbrain.expect(value, False) < value


# --- o desenho e o que a semente decide -----------------------------------------------------------

def test_the_sprite_comes_from_the_seed_and_rarely_are_two_alike():
    young = petart.sprite(42, "brasa", "filhote")
    assert young == petart.sprite(42, "brasa", "filhote")
    assert set(young["frames"]) == set(petart.POSES) and len(young["palette"]) == petart.COLORS
    allowed = set(".") | {format(i, "x") if i < 10 else chr(ord("a") + i - 10) for i in range(1, petart.COLORS + 1)}
    for frames in young["frames"].values():
        for frame in frames:
            assert len(frame) == 24 and all(len(row) == 24 and set(row) <= allowed for row in frame)
    assert len(young["frames"]["idle"]) == 2 and young["frames"]["idle"][0] != young["frames"]["idle"][1]  # ele respira
    filled = lambda frame: sum(ch != "." for row in frame for ch in row)  # noqa: E731
    look = lambda *a, **k: petart.sprite(*a, poses=("idle",), **k)["frames"]["idle"][0]  # noqa: E731
    # o corpo: nove famílias, e o elemento com que nasce pesa no sorteio
    assert young["body"] == petart.body_of(42, "brasa")
    assert {petart.body_of(seed, "mare") for seed in range(300)} == set(petart.BODIES)
    assert sum(petart.body_of(seed, "mare") == "anfibio" for seed in range(300)) > sum(petart.body_of(seed, "brasa") == "anfibio" for seed in range(300))
    assert len({tuple(look(42, "brasa", "adulto", body=body)) for body in petart.BODIES}) == len(petart.BODIES)
    # cresce com a fase, e cada forma muda o corpo: a primeira (jovem), o jeito (adulto) e a segunda (veterano)
    for body in petart.BODIES:
        assert filled(look(42, "brasa", "veterano", body=body)) > filled(look(42, "brasa", "filhote", body=body)), body
    assert len({tuple(look(42, "brasa", "jovem", form, body="bolota")) for form in pet.STATS}) == len(pet.STATS)
    assert len({tuple(look(42, "brasa", "adulto", "forca", style=style, body="bipede")) for style in pet.STYLES}) == len(pet.STYLES)
    assert look(42, "brasa", "veterano", "forca", style="mimado", form2="defesa") != look(42, "brasa", "veterano", "forca", style="mimado")
    # a luz de 16 bits: a rampa do corpo inteira aparece (a sombra funda, a sombra, a cor, o claro e o brilho)
    adult = look(7, "mare", "veterano", body="bolota")
    assert {petart.DEEP, petart.SHADE, petart.BASE, petart.LIGHT, petart.SHINE, petart.LINE} <= set("".join(adult))
    # a cor: cada elemento tem a faixa dele, a semente varia dentro dela e o segundo elemento entra no detalhe
    assert petart.palette(42, "brasa") != petart.palette(42, "mare") != petart.palette(43, "mare")
    assert petart.palette(42, "brasa", "mare") != petart.palette(42, "brasa")
    # duzentos bichinhos do mesmo elemento e da mesma fase: quase nenhum igual, já filhotes
    babies = {(tuple(look(seed, "brasa", "filhote")), tuple(petart.palette(seed, "brasa"))) for seed in range(200)}
    grown = {(tuple(look(seed, "brasa", "adulto", "forca", style="mimado")), tuple(petart.palette(seed, "brasa"))) for seed in range(200)}
    assert len(babies) >= 195 and len(grown) == 200
    # todas as combinações desenham sem sair da grade
    for seed in range(2):
        for element in pet.ELEMENTS:
            for body in petart.BODIES:
                for stage in petart.DIMS:
                    for form in (None, "forca", "velocidade", "defesa", "destreza") if seed else (None, *pet.STATS):
                        petart.sprite(seed, element, stage, form, poses=("idle", "walk", "hurt", "happy"), style="selvagem",
                                      form2="vida", body=body)
    assert len(petart.egg(3)) == 2 and len(petart.egg(3)[0]) == 24


def test_the_seed_also_decides_talent_lifespan_and_what_each_pet_likes():
    assert pet.aptitude(7) == pet.aptitude(7) != pet.aptitude(8)
    assert all(.6 <= v <= 1.6 for seed in range(30) for v in pet.aptitude(seed).values())
    spans = {round(pet.lifespan(seed) / DAY) for seed in range(60)}
    assert min(spans) >= pet.SPAN_DAYS[0] and max(spans) <= pet.SPAN_DAYS[1] and len(spans) > 15
    # o gosto: a ração não muda nada; a comida do elemento dele agrada e a do elemento que o vence desagrada
    assert pet.taste(7, "brasa", "racao") == 0
    for seed in range(20):
        assert pet.taste(seed, "brasa", "pimenta") > pet.taste(seed, "neutro", "pimenta") > pet.taste(seed, "folha", "pimenta") - 1e-9
        assert -1 <= pet.taste(seed, "mare", "alga") <= 1
    assert {pet.taste_label(pet.taste(seed, "neutro", "biscoito")) for seed in range(60)} >= {"adora", "gosta", "torce o nariz"}
    # o carinho e a brincadeira: o temperamento e o elemento
    assert pet.fondness(7, "mare", "cafune") > pet.fondness(7, "neutro", "cafune") > pet.fondness(7, "brasa", "cafune")
    assert pet.fondness(7, "raio", "bola") > pet.fondness(7, "folha", "bola")  # o Raio puxa a velocidade; a Folha segura
    assert pet.sensitivity(7, "brasa") < pet.sensitivity(7, "neutro")
    # a roda: cada elemento é forte contra dois e fraco contra outros dois
    for mine in pet.WHEEL:
        marks = [pet.edge(mine, theirs) for theirs in pet.WHEEL]
        assert (marks.count(1), marks.count(-1), marks.count(0)) == (2, 2, 2)
        assert all(pet.edge(theirs, mine) == -pet.edge(mine, theirs) for theirs in pet.WHEEL)
    assert (pet.edge("mare", "brasa"), pet.edge("brasa", "folha"), pet.edge("neutro", "brasa")) == (1, 1, 0)


# --- nascer ---------------------------------------------------------------------------------------

def test_the_gacha_cardline_picks_the_cards_they_decide_the_monster_and_the_cards_left_out_its_rarity(settings, people, monkeypatch):
    con, boss, friend, third = people
    run_id = done_run(settings, con, boss.id, RUBY)
    big = done_run(settings, con, boss.id, [("ruby_3", 25.0), ("ruby_1", .2), ("ruby_2", .3), ("sap_1", .1), ("steel_1", .1), ("steel_2", .2)],
                   name="b.mp4")
    pulls = {r["run_id"]: r for r in pet.pull_runs(con, boss.id)}
    assert set(pulls) == {run_id, big} and (pulls[run_id]["chosen"], pulls[run_id]["pool"]) == (1, 2)
    # quem escolhe é o cardline: a carta mais marcante (a mais rara; no empate, a mais valiosa) e, numa pipeline maior,
    # a seguinte de outra cor
    assert pet.choose(con, boss.id, run_id) == (["ruby_2"], 2)
    assert pet.choose(con, boss.id, big) == (["ruby_3", "steel_2"], 4)
    assert [pet._picks(n) for n in (1, 5, 6, 12, 29, 30, 200)] == [1, 1, 2, 2, 2, 3, 3]
    with pytest.raises(ValueError, match="nome"):
        pet.derive(con, boss.id, run_id, None, "  ")
    with pytest.raises(LookupError):  # a pipeline de outra conta não deriva
        pet.derive(con, friend.id, run_id, None, "Intruso")
    # as chances: uma carta sozinha (nenhuma de fora) sai sempre comum; muitas de fora puxam a raridade e o brilho
    assert pet.odds(0)["comum"] == 1 and pet.shiny_odds(0) == 0
    assert pet.odds(100)["lendario"] > pet.odds(10)["lendario"] > pet.odds(1)["lendario"] >= 0 and pet.odds(100)["comum"] < .3
    assert pet.shiny_odds(100) > pet.shiny_odds(10) > 0 and pet.shiny_odds(10, True) == pytest.approx(2 * pet.shiny_odds(10))
    assert {o["key"]: o["chance"] for o in pulls[big]["odds"]} == {k: round(v, 5) for k, v in pet.odds(4).items()}
    out = pet.derive(con, boss.id, run_id, None, "Faísca", now=T0)
    row = row_of(con, out["pet"])
    assert out["cards"] == ["Maui"] and (row["element"], row["run_id"], row["place"], row["stash"]) == ("brasa", run_id, "rancho", None)
    state = state_of(con, out["pet"])
    assert state["cards"] == [{"id": "ruby_2", "name": "Maui"}] and state["rarity"] in pet.MON_RARITIES
    assert "de Maui" in diary(con, out["pet"], "born")[0]
    # a barra das forças diz de onde veio cada ponto: o começo fica guardado; os níveis saem da conta; o resto foi investido
    assert state["born_stats"] == state["stats"]
    grown = state | {"level": 30, "level_got": pet.level_gain(state["rarity"], 30), "stats": {k: v + pet.level_gain(state["rarity"], 30) + 7 for k, v in state["stats"].items()}}
    origin = pet.stat_origin(con, row, grown)
    assert all(origin[k] == {"born": state["stats"][k], "level": pet.level_gain(state["rarity"], 30), "invested": 7} for k in pet.STATS)
    old = {k: v for k, v in grown.items() if k != "born_stats"}  # quem nasceu antes: o começo refeito das cartas
    boost = pet.MON_RARITIES[state["rarity"]]["boost"]
    assert {k: o["born"] for k, o in pet.stat_origin(con, row, old).items()} == {
        k: round(v * boost) for k, v in pet.species(con, ["ruby_2"])["stats"].items()}
    assert all(sum(o.values()) == grown["stats"][k] for k, o in pet.stat_origin(con, row, old).items())
    assert {"born", "level", "invested"} == set(pet.view(con, boss.id, boss, now=T0)["pet"]["stats"][0]["origin"])
    # as mesmas cartas dão o mesmo monstrinho em qualquer conta e pipeline: a semente sai só delas
    other = done_run(settings, con, third.id, [("ruby_2", .3), ("sap_1", .1)], name="t.mp4")
    twin = pet.derive(con, third.id, other, ["ruby_2"], "Gêmeo", now=T0)
    assert (row_of(con, twin["pet"])["seed"], row_of(con, twin["pet"])["element"]) == (row["seed"], row["element"])
    # a pipeline vira monstrinho uma vez só, e a carta escolhida fica travada na conta (venha de onde vier)
    with pytest.raises(ValueError, match="já virou um monstrinho"):
        pet.derive(con, boss.id, run_id, None, "De novo")
    again = done_run(settings, con, boss.id, [("ruby_2", .3), ("ruby_1", .2)], name="c.mp4")
    assert pet.choose(con, boss.id, again) == (["ruby_1"], 1)  # a ruby_2 já virou monstrinho: o cardline pula
    with pytest.raises(ValueError, match="já virou monstrinho nesta conta"):
        pet.derive(con, boss.id, again, ["ruby_2"], "Repetido")
    # com um bichinho ativo, o novo vai para a reserva, onde o tempo não passa
    monkeypatch.setattr(pet, "_roll", lambda pool, rare: ("lendario", True))
    second = pet.derive(con, boss.id, big, None, "Aço", now=T0 + HOUR)
    assert second["reserve"] and (second["rarity"], second["stars"], second["shiny"]) == ("lendario", 5, True)
    assert pet.active(con, boss.id)["id"] == out["pet"] and [r["name"] for r in pet.reserve(con, boss.id)] == ["Aço"]
    legend = state_of(con, second["pet"])
    assert legend["span"] == pytest.approx(pet.lifespan(row_of(con, second["pet"])["seed"]) + 20 * DAY)
    # trazer da reserva: o ativo vai para lá, e o que estava parado volta como estava
    patch_state(con, out["pet"], **WELL, at=T0 + 10 * DAY)  # o ativo bem cuidado até agora (dez dias sem comer, ele teria morrido)
    pet.swap(con, boss.id, second["pet"], now=T0 + 10 * DAY)
    assert pet.active(con, boss.id)["id"] == second["pet"]
    back = pet.view(con, boss.id, boss, now=T0 + 10 * DAY)["pet"]
    assert back["needs"]["food"] == round(legend["food"]) and back["days"] == 0 and back["stars"] == 5
    assert [r["name"] for r in pet.reserve(con, boss.id)] == ["Faísca"]
    # a despedida de quem está na reserva: vai para o salão e deixa cristais (nada de moedas para o ativo)
    coins = state_of(con, second["pet"])["coins"]
    leaves = pet.reserve(con, boss.id)[0]["leaves"]
    assert pet.release(con, boss.id, out["pet"], now=T0 + 10 * DAY) == leaves
    assert state_of(con, second["pet"])["coins"] == coins and pet.reserve(con, boss.id) == []
    assert "se despediu" in diary(con, out["pet"], "retire")[0]
    # sem pipeline e sem nenhum monstrinho: o ovo do rancho, sem elemento e sempre comum
    egg = pet.hatch(con, friend.id, None, "Ovinho", now=T0)
    assert tuple(con.execute("SELECT element, game FROM pets WHERE id = ?", (egg,)).fetchone()) == ("neutro", None)
    assert state_of(con, egg)["rarity"] == "comum"
    with pytest.raises(ValueError, match="ovo do rancho"):
        pet.hatch(con, friend.id, None, "Outro", now=T0)


# --- o tempo e a morte ----------------------------------------------------------------------------

def test_without_care_the_pet_gets_sick_and_dies_and_the_next_one_inherits(settings, people, monkeypatch):
    monkeypatch.setattr(petlean, "is_night", lambda ts: False)  # o teste é de antes do dia e da noite: tudo de dia
    con, boss, _, third = people
    pet_id = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    day = pet.view(con, boss.id, boss, now=T0 + DAY)["pet"]
    assert day["needs"] == {"food": 20, "joy": 3, "energy": 100, "health": 99}  # a alegria acaba em um dia e meio; abaixo de 20, a tristeza já adoece
    assert day["mood"]["express"] in ("pede", "passeia", "murcha")  # com fome e entediado, ele pede ou sai à toa
    # a comida chega a zero, e aí a saúde cai; quem olha de fora vê, mas não enterra ninguém
    sick = pet.view(con, boss.id, boss, now=T0 + 3 * DAY)["pet"]
    assert (sick["needs"]["food"], sick["needs"]["joy"]) == (0, 0) and 40 < sick["needs"]["health"] < 70
    assert "doente" in sick["mood"]["text"] or "faminto" in sick["mood"]["text"]
    gone = pet.view(con, boss.id, third, now=T0 + 6 * DAY)
    assert gone["pet"] is None and row_of(con, pet_id)["retired_at"] is None
    # o dono abre: o bichinho morreu de fome, foi para o salão e o dono é avisado
    view = pet.view(con, boss.id, boss, now=T0 + 6 * DAY)
    assert view["pet"] is None and view["egg"]["suggest"]
    assert view["hall"][0]["name"] == "Bolota" and view["hall"][0]["dead"] == {"cause": "fome", "label": "de fome"}
    assert 4 <= view["hall"][0]["days"] <= 5
    # quem vai para o salão deixa cristais de memória (o comum de nível 1: um)
    assert diary(con, pet_id, "death") == [f"Bolota morreu de fome, com {view['hall'][0]['days']} dias. Deixou 1 cristal de memória."]
    assert petgear.mats(con, boss.id)["cristal"] == 1 and view["legacy"]["crystals"] == 1
    assert "morreu de fome" in notes(con, boss.id)[-1] and "herda" in notes(con, boss.id)[-1]
    pet.view(con, boss.id, boss, now=T0 + 7 * DAY)  # outra leitura não enterra de novo
    assert len(diary(con, pet_id, "death")) == 1
    with pytest.raises(LookupError, match="Choque um ovo"):
        pet.act(con, boss.id, "comer", "racao", now=T0 + 7 * DAY)
    # o próximo herda um décimo das forças de quem morreu
    stats = state_of(con, pet_id)["stats"]
    heir = pet.hatch(con, boss.id, None, "Neto", now=T0 + 7 * DAY)
    born = diary(con, heir, "born")[0]
    assert "Herdou forças de Bolota" in born
    assert all(v >= 6 + round(stats[s] * .1) for s, v in state_of(con, heir)["stats"].items())


def test_the_legacy_crystals_lineage_catch_up_and_fusion(settings, people):
    """O que fica de quem se vai (17/11/2026): os cristais e a linhagem pela raridade e pelo nível, a herança maior, a volta
    rápida (o dobro de experiência até 70% do recorde), os usos do cristal e a fusão (dois viram um ovo)."""
    con, boss, friend, third = people
    old = pet.hatch(con, boss.id, None, "Avô", now=T0)
    patch_state(con, old, xp=pet.xp_for(100), level=100, rarity="epico", talents=["firme", "firme", "sangria"],
                stats=dict.fromkeys(pet.STATS, 400))
    pet.retire(con, boss.id, now=T0 + 1)
    # épico no nível 100: 8 × (1 + 100/50) = 24 cristais, mais os marcos da vida (adulto, nível 50 e nível 100: 3 × 2); veterano e o nível 100: 3 pontos de linhagem
    crystals = 24 + 3 * petgoals.LIFE_CRYSTALS
    assert petgear.mats(con, boss.id)["cristal"] == crystals and petlegacy.lineage(con, boss.id) == 3
    assert f"Deixou {crystals} cristais de memória e 3 pontos de linhagem" in diary(con, old, "retire")[0]
    heir = pet.hatch(con, boss.id, None, "Neto", now=T0 + 2)
    st = state_of(con, heir)
    # a herança: 10% + 3% (os pontos) das forças; a linhagem entra nas forças da luta; a volta rápida vai até o nível 70
    assert st["lineage"] == 3 and st["catchup"] == 70 and all(v >= round(400 * .13) for v in st["stats"].values())
    fighter = petdefense.fighter(row_of(con, heir), st | {"place": "praca"}, None, T0 + 2, True, "praca")
    plain = petdefense.fighter(row_of(con, heir), st | {"place": "praca", "lineage": 0}, None, T0 + 2, True, "praca")
    assert fighter["dmg"] > plain["dmg"]
    patch_state(con, heir, **WELL)
    pet.view(con, boss.id, boss, now=T0 + 3)  # a primeira leitura marca a experiência vista
    xp = state_of(con, heir)["xp"]
    patch_state(con, heir, xp=xp + 50)
    pet.view(con, boss.id, boss, now=T0 + 4)
    assert state_of(con, heir)["xp"] == xp + 100  # o dobro, abaixo do nível 70
    # o cristal troca o efeito de um épico (um sorteio novo)
    item = petgear.make(random.Random(3), 50) | {"rarity": "epico"}
    with con:
        item_id = petgear.add(con, boss.id, item, "teste", T0)
    before = petgear.effect(petgear.own(con, boss.id, item_id))
    out = pet.act(con, boss.id, "efeito", str(item_id), now=T0 + 5)
    after = petgear.effect(petgear.own(con, boss.id, item_id))
    assert after != before and petgear.EFFECTS[after]["rarity"] == "epico" and "trocou" in out["text"]  # o épico sorteia outro efeito de épico
    assert petgear.mats(con, boss.id)["cristal"] == crystals - petlegacy.EFFECT_COST
    # O ovo recebe um grau adiantado de cada pai que tinha talento, além do + da fusão.
    pet.retire(con, boss.id, now=T0 + 6)
    have = petgear.mats(con, boss.id)["cristal"]
    with pytest.raises(LookupError):
        petlegacy.fuse(con, boss.id, old, 999_999, "Ninguém", now=T0 + 7)
    with con:
        petgear.give(con, boss.id, "frag:reigosma", 25)
        petgear.give(con, boss.id, "frag:rainha", 15)
    assert petlegacy.view(con, boss.id)["fragments"] == 40
    res = petlegacy.fuse(con, boss.id, old, heir, "Fusão", now=T0 + 7)
    mats = petgear.mats(con, boss.id)
    assert res["cost"] == 7 * (4 + 1) and mats["cristal"] == have and res["plus"] == 1
    assert mats["frag:reigosma"] == 0 and mats["frag:rainha"] == 5
    child = state_of(con, res["pet"])
    assert child["talents"] == child["talent_tree"]["heritage"] == ["firme"]
    assert child["plus"] == 1 and child["rarity"] in ("epico", "lendario")
    info = pet.MON_RARITIES[child["rarity"]]
    parents = [state_of(con, old), state_of(con, heir)]
    assert all(child["stats"][k] >= round(petlegacy.FUSE_BASE * info["boost"] + petlegacy.FUSE_STATS * sum(p["stats"][k] for p in parents)) for k in pet.STATS)
    assert all(state_of(con, p).get("fused_into") == res["pet"] for p in (old, heir))
    assert {x["id"] for x in petlegacy.view(con, boss.id)["pool"]}.isdisjoint({old, heir})  # não entram de novo
    with pytest.raises(LookupError):
        petlegacy.fuse(con, boss.id, old, heir, "De novo", now=T0 + 8)
    # sem fragmentos, a fusão diz o que falta (o filho, que nasceu no rancho, e mais um, no salão)
    pet.retire(con, boss.id, now=T0 + 9)
    pet.hatch(con, boss.id, None, "Ovo", now=T0 + 10)
    pet.retire(con, boss.id, now=T0 + 20)
    with con:
        con.execute("UPDATE pet_mats SET n = 0 WHERE user_id = ? AND key LIKE 'frag:%'", (boss.id,))
    others = [x["id"] for x in petlegacy.view(con, boss.id)["pool"]]
    with pytest.raises(ValueError, match="fragmentos de chefões"):
        petlegacy.fuse(con, boss.id, others[0], others[1], "Pobre", now=T0 + 21)


def test_fusion_odds_get_harder_by_rarity_and_the_plus_can_go_back():
    # a chance de subir vem da raridade de agora, com um pouco a mais por "+", até o dobro
    assert petlegacy.fuse_up("comum", 1) == pytest.approx(.31)
    assert petlegacy.fuse_up("epico", 1) == pytest.approx(.07)
    assert petlegacy.fuse_up("epico", 50) == pytest.approx(.12)  # o teto: o dobro
    assert petlegacy.fuse_up("lendario", 9) == 0
    assert [petlegacy.fuse_up(r, 5) for r in ("comum", "incomum", "raro", "epico")] == sorted(
        [petlegacy.fuse_up(r, 5) for r in ("comum", "incomum", "raro", "epico")], reverse=True)
    # o "+" volta mais quanto maior ele é, até metade das vezes; no +0 nunca volta
    assert petlegacy.fuse_back(0) == 0 and petlegacy.fuse_back(2) == pytest.approx(.10) and petlegacy.fuse_back(30) == .5


def test_sadness_and_old_age_also_kill_and_good_care_heals(settings, people):
    con, boss, friend, third = people
    sad = pet.hatch(con, boss.id, None, "Tristonho", now=T0)
    patch_state(con, sad, food=100.0, joy=0.0, health=1.0)
    assert pet.view(con, boss.id, boss, now=T0 + 6 * HOUR)["hall"][0]["dead"]["cause"] == "tristeza"
    # a velhice: a vida dele acaba mesmo bem cuidado
    old = pet.hatch(con, friend.id, None, "Vovô", now=T0)
    span = state_of(con, old)["span"]
    assert span == pet.lifespan(row_of(con, old)["seed"])
    patch_state(con, old, born=T0 - span + 2 * HOUR, food=100.0, joy=100.0)
    last = pet.view(con, friend.id, friend, now=T0 + HOUR)["pet"]
    assert last["old"] and last["days"] == int((span - HOUR) // DAY)
    view = pet.view(con, friend.id, friend, now=T0 + 3 * HOUR)
    assert view["pet"] is None and view["hall"][0]["dead"]["label"] == "de velhice"
    # doente mas alimentado e contente, ele sara (mais rápido no rancho); o remédio devolve a saúde na hora
    well = pet.hatch(con, third.id, None, "Forte", now=T0)
    patch_state(con, well, food=100.0, joy=100.0, health=40.0)
    home = pet.view(con, third.id, third, now=T0 + 12 * HOUR)["pet"]["needs"]["health"]
    patch_state(con, well, food=100.0, joy=100.0, health=40.0, place="praca", at=T0)  # as mesmas doze horas, fora de casa
    away = pet.view(con, third.id, third, now=T0 + 12 * HOUR)["pet"]["needs"]["health"]
    assert home > away > 40
    patch_state(con, well, health=40.0, items={"remedio": 1}, place="rancho")
    out = pet.act(con, third.id, "comer", "remedio", now=T0)
    assert "+40 de saúde" in out["text"] and state_of(con, well)["health"] == 80
    with pytest.raises(ValueError, match="Acabou"):
        pet.act(con, third.id, "comer", "remedio", now=T0 + 1)
    patch_state(con, well, health=100.0, items={"remedio": 1})
    with pytest.raises(ValueError, match="saúde em dia"):
        pet.act(con, third.id, "comer", "remedio", now=T0 + 2)
    # a iguaria dá mais um dia de vida
    before = state_of(con, well)["span"]
    patch_state(con, well, food=20.0, items={"iguaria": 1})
    assert "mais um dia de vida" in pet.act(con, third.id, "comer", "iguaria", now=T0 + 3)["text"]
    assert state_of(con, well)["span"] == before + DAY


def test_the_sweep_warns_once_per_episode_and_buries_the_dead(settings, people, monkeypatch):
    con, boss, friend, _ = people
    pet_id = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    assert pet.sweep(con, T0 + HOUR) == 0 and notes(con, boss.id) == []
    assert pet.sweep(con, T0 + 30 * HOUR) == 1  # a comida passou do aviso
    assert notes(con, boss.id) == ["Bolota está com fome. Sem comida ele adoece."]
    assert pet.sweep(con, T0 + 31 * HOUR) == 0  # o mesmo episódio: um aviso só
    assert pet.sweep(con, T0 + 4 * DAY) == 1 and "doente" in notes(con, boss.id)[-1]
    # o dono cuida, o episódio acaba, e a fome seguinte avisa de novo
    patch_state(con, pet_id, health=100.0, joy=100.0)
    pet.act(con, boss.id, "comer", "racao", now=T0 + 4 * DAY)
    pet.act(con, boss.id, "comer", "racao", now=T0 + 4 * DAY + 1)
    assert pet.sweep(con, T0 + 4 * DAY + 60) == 0 and state_of(con, pet_id)["warn"] == {}
    assert pet.sweep(con, T0 + 6 * DAY) == 1 and len([n for n in notes(con, boss.id) if "com fome" in n]) == 2
    # quem mexe no bichinho enquanto a varredura faz a conta não é atropelado: ela desiste dessa vez
    real = pet._open

    def racing(row, now):
        state = real(row, now)
        with con:
            con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(json.loads(row["state"]) | {"n": 99}), row["id"]))
        return state

    monkeypatch.setattr(pet, "_open", racing)
    assert pet.sweep(con, T0 + 30 * DAY) == 0 and row_of(con, pet_id)["retired_at"] is None
    monkeypatch.setattr(pet, "_open", real)
    # morto, a varredura enterra e avisa, sem ninguém abrir a página
    assert pet.sweep(con, T0 + 30 * DAY) == 1
    assert row_of(con, pet_id)["retired_at"] and "morreu de fome" in notes(con, boss.id)[-1]
    assert pet.sweep(con, T0 + 31 * DAY) == 0
    # a velhice avisa antes
    old = pet.hatch(con, friend.id, None, "Vovô", now=T0)
    patch_state(con, old, born=T0 - .95 * state_of(con, old)["span"])
    assert pet.sweep(con, T0 + 60) == 1 and "velhinho" in notes(con, friend.id)[-1]


def test_a_pet_from_the_first_version_comes_back_fed_with_health_and_at_least_a_month_to_live(settings, people):
    con, boss, _, third = people
    pet_id = pet.hatch(con, boss.id, None, "Antigo", now=T0)
    seed = row_of(con, pet_id)["seed"]
    stats = {"vida": 40, "forca": 90, "inteligencia": 20, "destreza": 30, "velocidade": 25, "defesa": 60}
    old = {"at": T0, "food": 15.0, "joy": 15.0, "energy": 50.0, "spoil": 70.0, "respect": 40.0, "stats": stats, "xp": 50,
           "treats": {"petisco": 3, "iguaria": 1}, "stim": {}, "habit": {}, "learned": {"comando>obedece": .2}, "last": None,
           "expect": .5, "sleep_until": 0.0, "trophies": 2, "wins": 2, "losses": 0, "form": "forca", "cared_at": T0, "n": 4}
    with con:  # como a primeira versão gravava: sem saúde, sem lugar, com os petiscos
        con.execute("UPDATE pets SET state = ?, element = 'brasa' WHERE id = ?", (json.dumps(old), pet_id))
    later = T0 + 100 * DAY  # cem dias parado (hibernando, na regra antiga)
    seen = pet.view(con, boss.id, third, now=later)["pet"]  # quem olha de fora já o vê inteiro, e não grava nada
    assert seen["needs"]["health"] == 100 and "v" not in state_of(con, pet_id)
    mine = pet.view(con, boss.id, boss, now=later)["pet"]
    assert mine["needs"] == {"food": 50, "joy": 50, "energy": 50, "health": 100}
    # era adulto nas fases de antes; nas de agora (07/12/2026), a fase do nível dele, sem o que ela ainda não traz
    assert (mine["stage"], mine["form"], mine["style"], mine["kind"]) == ("filhote", None, None, None)
    assert {i["key"]: i["n"] for i in mine["items"] if i["n"]} == {"biscoito": 3, "iguaria": 1}
    assert (mine["element"], mine["trophies"], mine["xp"]) == ("brasa", 2, pet._rescale(50))  # a experiência no tamanho dos níveis, na mesma fase
    state = state_of(con, pet_id)  # a leitura do dono grava o formato novo, e o tempo dele passa a contar dali
    assert state["v"] == 2 and state["at"] == later and state["learned"] == {"comando>obedece": .2}
    assert state["span"] >= later - state["born"] + 30 * DAY and state["span"] >= pet.lifespan(seed)
    assert state["aff"] == {"brasa": 2 * pet.AFF_MIN} and "treats" not in state
    assert state["body"] == petart.body_of(seed, "brasa") and state["shiny"] is False  # o corpo do desenho de 16 bits
    assert pet.view(con, boss.id, boss, now=later + DAY)["pet"]["needs"]["food"] == 0  # 50 a menos por dia
    # o da segunda versão, sem o corpo: ganha o corpo pelo elemento de agora, e a leitura do dono o grava
    v2 = state_of(con, pet_id)
    del v2["body"], v2["shiny"]
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(v2), pet_id))
    assert pet.view(con, boss.id, boss, now=later + DAY)["pet"]["sprite"]["body"] == petart.body_of(seed, "brasa")
    assert state_of(con, pet_id)["body"] == petart.body_of(seed, "brasa")


# --- os elementos ---------------------------------------------------------------------------------

def test_the_nature_stays_and_the_affinity_decides_the_second_element(settings, people, monkeypatch):
    monkeypatch.setattr(pet, "weather", lambda place, ts: "vento")  # um tempo de que nenhum destes gosta ou desgosta
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    info = pet.view(con, boss.id, boss, now=T0)["pet"]
    assert (info["element"], info["element_info"]["strong"], info["affinity"]) == ("neutro", [], [])
    # três pimentas: quem nasceu sem elemento desperta na primeira afinidade que chega a 6 (com a linha no diário)
    for k in range(3):
        patch_state(con, pet_id, food=40.0, items={"pimenta": 1})
        out = pet.act(con, boss.id, "comer", "pimenta", now=T0 + k)
        assert "afinidade com Brasa" in out["text"]
    assert row_of(con, pet_id)["element"] == "brasa" and state_of(con, pet_id)["aff"] == {"brasa": 6.0}
    assert diary(con, pet_id, "element") == ["Bolota despertou para a Brasa: é a natureza dele, para sempre."]
    info = pet.view(con, boss.id, boss, now=T0 + 10)["pet"]
    assert info["element_info"] | {"text": ""} == {"key": "brasa", "label": "Brasa", "text": "", "pull": "Força", "damp": "Defesa",
                                                   "strong": ["Folha", "Rocha"], "weak": ["Maré", "Sombra"]}
    assert [s["key"] for s in info["stats"] if s["pull"]] == ["forca"] and [s["key"] for s in info["stats"] if s["damp"]] == ["defesa"]
    assert info["affinity"] == [{"key": "brasa", "label": "Brasa", "value": 6}]
    # a natureza não muda, nem com outra afinidade bem maior: a outra vira o segundo elemento (na cor)
    before = info["sprite"]["palette"]
    patch_state(con, pet_id, aff={"brasa": 6.0, "mare": 30.0})
    info = pet.view(con, boss.id, boss, now=T0 + 20)["pet"]
    assert (info["element"], info["element2"], info["element2_label"]) == ("brasa", "mare", "Maré")
    assert info["sprite"]["palette"] != before and row_of(con, pet_id)["element"] == "brasa"
    # o segundo só troca com folga: a Sombra empatada não tira a Maré; passando 20%, tira
    patch_state(con, pet_id, aff={"brasa": 6.0, "mare": 30.0, "sombra": 33.0}, element2="mare")
    assert pet.view(con, boss.id, boss, now=T0 + 21)["pet"]["element2"] == "mare"
    patch_state(con, pet_id, aff={"brasa": 6.0, "mare": 30.0, "sombra": 37.0})
    assert pet.view(con, boss.id, boss, now=T0 + 22)["pet"]["element2"] == "sombra"
    # passar o tempo na praia dá algas, mas não afinidade: quem joga junto fica no mesmo lugar, e o elemento é escolha
    patch_state(con, pet_id, aff={"brasa": 6.0, "mare": 6.0}, food=100.0, joy=100.0, energy=100.0)
    assert "praia" in pet.act(con, boss.id, "ir", "praia", now=T0 + 30)["text"]
    info = pet.view(con, boss.id, boss, now=T0 + 30 + 5 * HOUR)["pet"]
    assert info["element"] == "brasa" and info["place"] == "praia"
    assert info["stay"] == {"finds": 0, "item": "Alga", "max": 3, "element": "Maré"}
    patch_state(con, pet_id, food=100.0, joy=100.0)
    pet.act(con, boss.id, "carinho", "cafune", now=T0 + 30 + 20 * HOUR)  # um cuidado grava o que o lugar deu
    state = state_of(con, pet_id)
    found = state["items"]["alga"] + state["items"].get("alga_lunar", 0)  # um achado em oito é a alga rara; a defesa da praia também dá alga
    assert found >= 3 and state["stay"] == {"at": T0 + 30, "finds": 3} and state["aff"] == {"brasa": 6.0, "mare": 6.0}
    assert row_of(con, pet_id)["element"] == "brasa" and row_of(con, pet_id)["place"] == "praia"
    # o elemento muda as regras: o de Folha gasta menos comida; o de Sombra, menos alegria
    plain, leaf, shade = (pet.advance(pet._fresh(dict.fromkeys(pet.STATS, 10), T0, 1), T0 + DAY, el) for el in ("neutro", "folha", "sombra"))
    assert leaf["food"] > plain["food"] == shade["food"] and shade["joy"] > plain["joy"] == leaf["joy"]


def test_the_cards_of_a_pipeline_pull_the_element_and_come_as_food_and_coins(settings, people):
    con, boss, *_ = people
    first = done_run(settings, con, boss.id, RUBY)
    pet_id = pet.hatch(con, boss.id, first, "Faísca", now=T0)
    assert state_of(con, pet_id)["items"] == pet.START_ITEMS
    pet.view(con, boss.id, boss)  # a pipeline de que ele nasceu é de antes: não conta
    assert state_of(con, pet_id)["items"] == pet.START_ITEMS
    with con:
        con.execute("UPDATE pets SET born_at = '2020-01-01T00:00:00-03:00' WHERE id = ?", (pet_id,))
        con.execute("UPDATE runs SET finished_at = '2019-01-01T00:00:00-03:00' WHERE id = ?", (first,))
    force, aff = state_of(con, pet_id)["stats"]["forca"], state_of(con, pet_id)["aff"]
    rare = done_run(settings, con, boss.id, [("ruby_1", .2), ("ruby_3", 25.0), ("steel_1", .1)], name="rara.mp4")
    view = pet.view(con, boss.id, boss)
    state = state_of(con, pet_id)
    # um biscoito, a comida das cores das cartas (rubi e aço), um guaraná e as moedas; a sorte da pipeline pode dar a
    # comida rara da cor que mais apareceu e, com carta rara, a iguaria (rara: dá dia de vida), o açaí, o bolo ou o néctar
    luck = {k: n for k, n in state["items"].items() if pet.ITEMS[k].get("rarity") or k == "iguaria"}
    assert {k: n for k, n in state["items"].items() if k not in luck} == {"biscoito": 3, "pimenta": 1, "castanha": 1, "guarana": 1}
    assert pet.IGUARIA_FIND <= .05 and pet.ITEMS["iguaria"]["price"] == 25_000  # o dia de vida é raro (17/11/2026)
    assert set(luck) <= {"pimenta_dragao", "iguaria", "acai", "bolo", "nectar"}
    # a rede sentiu a carta rara e festejou: metade a mais das 12 moedas, e a carta rara ensina a festejar (a rede muda)
    assert (state["coins"], state["xp"]) == (pet.START_COINS + 18, pet.XP["pipeline"]) and "festejou as cartas" in view["diary"][0]["text"]
    assert state["learned"]["raridade>brincalhao"] > 0 and state["learned"]["trabalho>curioso"] > 0
    assert state["stats"]["forca"] == force + 2 + pet.LEVEL_GAIN * (state["level"] - 1)  # duas cartas do elemento dele (e o nível novo)
    assert state["aff"]["brasa"] == aff["brasa"] + round(2 / 3, 2) and state["aff"]["rocha"] == round(1 / 3, 2)
    assert view["pet"]["coins"] == state["coins"]
    assert view["diary"][0]["link"] == f"#/pipelines/{rare}" and "carta rara" in view["diary"][0]["text"] and "18 moedas" in view["diary"][0]["text"]
    assert view["pet"]["mood"]["express"] == "festeja" and "rara" in view["pet"]["mood"]["text"]
    pet.view(con, boss.id, boss)  # outra leitura, ou a pipeline reprocessada: nada a mais
    assert state_of(con, pet_id)["items"]["biscoito"] == 3
    # sem carta rara, a novidade deixa a mesma rede curiosa: ela estuda as cartas (o dobro de experiência)
    patch_state(con, pet_id, stim={})
    assert pet.react(row_of(con, pet_id), state_of(con, pet_id), 999, 10, False, T0) == "observa"
    # quem olha de fora não alimenta o bichinho dos outros
    done_run(settings, con, boss.id, RUBY, name="c.mp4")
    pet.view(con, boss.id, people[3])
    assert state_of(con, pet_id)["items"]["biscoito"] == 3
    pet.view(con, boss.id, boss)
    assert state_of(con, pet_id)["items"]["biscoito"] == 4
    # a que falha derruba a expectativa e o deixa emburrado
    expect = state_of(con, pet_id)["expect"]
    failed = done_run(settings, con, boss.id, RUBY, name="d.mp4", status="failed")
    patch_state(con, pet_id, stim={})
    view = pet.view(con, boss.id, boss)
    assert state_of(con, pet_id)["expect"] < expect
    assert view["pet"]["mood"]["express"] == "emburra" and f"#{failed}" in view["diary"][0]["text"]
    # enquanto uma roda, ele fica olhando
    patch_state(con, pet_id, stim={}, food=90.0, joy=90.0, energy=90.0)
    video = settings.root / "e.mp4"
    video.write_bytes(b"e")
    running = pipeline.create_run(settings, video, user_id=boss.id)
    with con:
        con.execute("UPDATE runs SET status = 'running' WHERE id = ?", (running,))
    mood = pet.view(con, boss.id, boss)["pet"]["mood"]
    assert (mood["express"], mood["watching"]) == ("observa", running) and f"#{running}" in mood["text"]
    # muitas pipelines de aço: a afinidade com a Rocha passa a da Brasa, mas a natureza fica; a Rocha vira o segundo
    with con:
        con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (running,))
    patch_state(con, pet_id, aff={"brasa": 8.0, "rocha": 9.5})
    done_run(settings, con, boss.id, [("steel_1", .1), ("steel_2", .2), ("steel_1", .1)], name="f.mp4")
    info = pet.view(con, boss.id, boss)["pet"]
    assert (info["element"], info["element2"]) == ("brasa", "rocha") and not diary(con, pet_id, "element")
    # quem tinha mudado de elemento pela regra de antes volta ao de nascimento, uma vez, com a afinidade guardada
    with con:
        con.execute("UPDATE pets SET element = 'rocha' WHERE id = ?", (pet_id,))
    assert pet.restore_natures(con, dry=True) == [{"pet": pet_id, "name": "Faísca", "from": "rocha", "to": "brasa"}]
    assert row_of(con, pet_id)["element"] == "rocha"  # a prévia não grava
    pet.restore_natures(con, now=T0)
    assert row_of(con, pet_id)["element"] == "brasa" and state_of(con, pet_id)["aff"]["rocha"] > 9.5
    assert "voltou à natureza dele, a Brasa" in diary(con, pet_id, "element")[-1] and pet.restore_natures(con) == []
    # o elemento muda a cor e o enfeite; o corpo é o do nascimento
    born = state_of(con, pet_id)["body"]
    assert born == petart.body_of(row_of(con, pet_id)["seed"], "brasa") and pet.view(con, boss.id, boss)["pet"]["sprite"]["body"] == born


# --- o cuidado ------------------------------------------------------------------------------------

def test_each_kind_of_food_and_affection_lands_differently_on_each_pet_and_molds_its_network(settings, people):
    con, boss, friend, _ = people
    mine, hers = pet.hatch(con, boss.id, None, "Bolota", now=T0), pet.hatch(con, friend.id, None, "Pipoca", now=T0)
    seeds = {boss.id: row_of(con, mine)["seed"], friend.id: row_of(con, hers)["seed"]}
    likes = {uid: pet.taste(seed, "neutro", "biscoito") for uid, seed in seeds.items()}
    assert likes[boss.id] < -.4 and likes[friend.id] > 0  # o mesmo biscoito: um detesta, a outra gosta
    pet.act(con, boss.id, "comer", "racao", now=T0)
    with pytest.raises(ValueError, match="barriga cheia"):
        pet.act(con, boss.id, "comer", "racao", now=T0 + 1)
    with pytest.raises(ValueError, match="Acabou"):
        patch_state(con, mine, food=50.0)
        pet.act(con, boss.id, "comer", "iguaria", now=T0 + 2)
    with pytest.raises(ValueError, match="não existe"):
        pet.act(con, boss.id, "comer", "pedra", now=T0 + 2)
    joy = state_of(con, mine)["joy"]
    out = pet.act(con, boss.id, "comer", "biscoito", now=T0 + 3)
    state = state_of(con, mine)
    assert (out["pose"], out["text"]) == ("angry", "Bolota engoliu de cara feia o biscoito.")
    assert out["fx"] == {"kind": "comer", "arg": "biscoito", "taste": "detesta"}  # a cena mostra o biscoito e a cara feia
    assert state["joy"] < joy and state["items"]["biscoito"] == 1 and state["food"] == pytest.approx(70, abs=.01)
    assert state["learned"]["comida>frustrado"] > 0 > state["learned"]["comida>brincalhao"]  # comer vira aborrecimento
    joy = state_of(con, hers)["joy"]
    out = pet.act(con, friend.id, "comer", "biscoito", now=T0 + 3)
    state = state_of(con, hers)
    assert out["pose"] == "eat" and "comeu o biscoito" in out["text"]
    assert state["joy"] == pytest.approx(joy + 12 * (1 + likes[friend.id]), abs=.01)
    assert state["learned"]["comida>brincalhao"] > 0 and "comida>frustrado" not in state["learned"]
    # a tela diz o gosto de cada comida para este bichinho
    shown = {i["key"]: i for i in pet.view(con, boss.id, boss, now=T0 + 4)["pet"]["items"]}
    assert shown["biscoito"]["taste"] == "detesta" and shown["racao"] == shown["racao"] | {"free": True, "taste": None, "price": 0}
    assert shown["fruta"]["taste"] == pet.taste_label(pet.taste(seeds[boss.id], "neutro", "fruta"))
    # o carinho: cada tipo vale o quanto ele gosta, repetir o mesmo vale menos, e trocar de tipo volta a valer
    gains = {}
    for k, kind in enumerate(("cafune", "cafune", "cocegas", "abraco")):
        patch_state(con, mine, joy=40.0)
        out = pet.act(con, boss.id, "carinho", kind, now=T0 + 10 + k)
        gains[k] = state_of(con, mine)["joy"] - 40
        assert (out["fx"]["kind"], out["fx"]["arg"]) == ("carinho", kind)
    fond = {kind: pet.fondness(seeds[boss.id], "neutro", kind) for kind in pet.PETTING}
    assert gains[0] == pytest.approx(8 * fond["cafune"], abs=.01) and gains[1] < gains[0]
    assert gains[2] == pytest.approx(12 * fond["cocegas"], abs=.01) and gains[3] == pytest.approx(6 * fond["abraco"], abs=.01)
    learned = state_of(con, mine)["learned"]
    assert learned["carinho>brincalhao"] > 0 and learned["vinculo>calmo"] > 0 and learned["carinho>triste"] < 0
    with pytest.raises(ValueError, match="não existe"):
        pet.act(con, boss.id, "carinho", "beliscao", now=T0 + 20)
    cares = pet.view(con, boss.id, boss, now=T0 + 20)["pet"]["cares"]
    assert [c["key"] for c in cares["carinho"]] == list(pet.PETTING) and [c["key"] for c in cares["bronca"]] == list(pet.SCOLDS)
    assert [(c["key"], c["stat"]) for c in cares["brincar"]][0] == ("bola", "Velocidade")
    # dormindo, só acordar; dormindo a energia volta mais rápido
    patch_state(con, mine, energy=20.0)
    pet.act(con, boss.id, "descansar", now=T0 + 100)
    with pytest.raises(ValueError, match="dormindo"):
        pet.act(con, boss.id, "brincar", "bola", now=T0 + 200)
    napping = pet.view(con, boss.id, boss, now=T0 + 100 + 3 * HOUR)["pet"]
    assert napping["asleep"] and napping["needs"]["energy"] > 80 and napping["mood"]["pose"] == "sleep"
    pet.act(con, boss.id, "acordar", now=T0 + 100 + 3 * HOUR)
    assert not pet.view(con, boss.id, boss, now=T0 + 100 + 3 * HOUR)["pet"]["asleep"]
    with pytest.raises(ValueError):
        pet.act(con, boss.id, "voar", now=T0)


def test_a_shiny_is_rare_and_rare_foods_do_more(settings, people, monkeypatch):
    con, boss, *_ = people
    # o brilhante sai do sorteio do gacha (a chance depende das cartas de fora: `shiny_odds`), com outra cor
    assert petart.palette(42, "brasa", shiny=True) != petart.palette(42, "brasa")
    monkeypatch.setattr(pet, "_roll", lambda pool, rare: ("comum", True))
    pet_id = pet.hatch(con, boss.id, done_run(settings, con, boss.id, RUBY), "Brilho", now=T0)
    view = pet.view(con, boss.id, boss, now=T0)
    assert view["pet"]["shiny"] and view["pet"]["sprite"]["shiny"] and "brilhante" in diary(con, pet_id, "born")[0]
    # a comida rara não se vende: vem da sorte das pipelines, dos lugares e da defesa, e faz mais que a comum
    items = {i["key"]: i for i in view["pet"]["items"]}
    assert (items["nectar"]["rarity_label"], items["nectar"]["price"], items["biscoito"]["rarity_label"]) == ("lendária", 0, None)
    with pytest.raises(ValueError, match="não está à venda"):
        pet.act(con, boss.id, "comprar", "bolo", now=T0)
    # o néctar de antes, na sacola, passa para a conta na primeira leitura (sobrevive à morte do bichinho)
    patch_state(con, pet_id, food=10.0, joy=10.0, health=40.0, items={"nectar": 4, "pimenta_dragao": 1})
    view = pet.view(con, boss.id, boss, now=T0)
    assert "nectar" not in state_of(con, pet_id)["items"] and petgear.mats(con, boss.id)["nectar"] == 4
    nectar = next(i for i in view["pet"]["items"] if i["key"] == "nectar")
    assert nectar["n"] == 4 and "ainda ganha 6 dias" in nectar["text"]
    # o retorno decrescente: 3, 2 e 1 dias; o quarto só devolve a saúde (nem o pouco de tudo)
    spans = []
    for i in range(4):
        patch_state(con, pet_id, food=10.0, health=40.0)
        before = state_of(con, pet_id)
        out = pet.act(con, boss.id, "comer", "nectar", now=T0 + 1 + i)
        after = state_of(con, pet_id)
        assert after["health"] == 100 and out["fx"]["rare"] == "lendaria" and "saboreou o néctar dourado" in out["text"]
        spans.append(round((after["span"] - before["span"]) / DAY))
        gained = all(after["stats"][s] == before["stats"][s] + 1 for s in pet.STATS)
        assert gained == (i < 3)
    assert spans == [3, 2, 1, 0] and "nenhum dia a mais" in out["text"] and petgear.mats(con, boss.id)["nectar"] == 0
    with pytest.raises(ValueError, match="Acabou o néctar"):
        pet.act(con, boss.id, "comer", "nectar", now=T0 + 9)
    # de barriga cheia, o néctar volta para a conta
    petgear.give(con, boss.id, "nectar", 1)
    patch_state(con, pet_id, food=100.0)
    with pytest.raises(ValueError, match="barriga cheia"):
        pet.act(con, boss.id, "comer", "nectar", now=T0 + 10)
    assert petgear.mats(con, boss.id)["nectar"] == 1
    after = state_of(con, pet_id)
    patch_state(con, pet_id, food=10.0)
    pet.act(con, boss.id, "comer", "pimenta_dragao", now=T0 + 2)
    spicy = state_of(con, pet_id)
    assert spicy["stats"]["forca"] == after["stats"]["forca"] + 3 and spicy["aff"]["brasa"] == after["aff"].get("brasa", 0) + 5
    # a sorte das pipelines: com a chance no máximo, a carta rara dá a rara da cor que mais apareceu e o néctar
    monkeypatch.setattr(pet, "RARE_FIND", 1.0)
    monkeypatch.setattr(pet, "LEGEND_FIND", 1.0)
    monkeypatch.setattr(pet, "ACAI_FIND", 1.0)
    monkeypatch.setattr(pet, "IGUARIA_FIND", 1.0)
    with con:
        con.execute("UPDATE pets SET born_at = '2020-01-01T00:00:00-03:00' WHERE id = ?", (pet_id,))
    done_run(settings, con, boss.id, [("ruby_1", .2), ("ruby_3", 25.0), ("steel_1", .1)], name="sorte.mp4")
    pet.view(con, boss.id, boss)
    got = state_of(con, pet_id)["items"]
    assert got.get("pimenta_dragao", 0) >= 1 and (got.get("iguaria"), got.get("acai")) == (1, 1)  # a do nascimento também conta
    assert "nectar" not in got and petgear.mats(con, boss.id)["nectar"] == 2  # o néctar vai direto para a conta


def test_the_guarana_and_the_acai_bring_the_energy_back_and_the_personality_weighs(settings, people, monkeypatch):
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, done_run(settings, con, boss.id, RUBY), "Pique", now=T0)
    # sem energia, o recado diz o que fazer: descansar ou, com a sacola vazia, a loja
    patch_state(con, pet_id, **WELL)
    price = pet.ITEMS["guarana"]["price"]
    patch_state(con, pet_id, energy=5.0, coins=3 * price, items={})
    with pytest.raises(ValueError, match="descansar ou compre um guaraná no boticário da feira"):
        pet.train(con, boss.id, "forca", now=T0 + 1)
    patch_state(con, pet_id, place="feira")
    pet.act(con, boss.id, "comprar", "guarana", now=T0 + 2)
    pet.act(con, boss.id, "comprar", "guarana", now=T0 + 3)  # o segundo do dia custa o dobro (17/11/2026)
    assert state_of(con, pet_id)["coins"] == 3 * price - price - 2 * price and state_of(con, pet_id)["items"]["guarana"] == 2
    patch_state(con, pet_id, coins=10_000)
    pet.act(con, boss.id, "comprar", "guarana", now=T0 + 3)
    with pytest.raises(pet.Limit, match="só vende 3"):  # três por dia
        pet.act(con, boss.id, "comprar", "guarana", now=T0 + 3)
    patch_state(con, pet_id, items={"guarana": 2})
    with pytest.raises(ValueError, match="descansar ou dê um guaraná da sacola"):
        pet.act(con, boss.id, "brincar", "bola", now=T0 + 4)
    # o guaraná devolve a energia na hora, de barriga cheia também (quem barra é a energia cheia)
    patch_state(con, pet_id, food=100.0)
    out = pet.act(con, boss.id, "comer", "guarana", now=T0 + 5)
    first = state_of(con, pet_id)["energy"] - 5.0
    assert first == pytest.approx(35, abs=.1) and out["fx"]["energy"] == 35 and "+35 de energia" in out["text"]
    assert state_of(con, pet_id)["health"] == pytest.approx(100 - pet.BOOST_HEALTH["guarana"], abs=.5) and "6 de saúde" in out["text"]  # o pique cobra
    # um atrás do outro rende menos; o pique volta com o tempo
    out = pet.act(con, boss.id, "comer", "guarana", now=T0 + 6)
    assert state_of(con, pet_id)["energy"] - 40.0 == pytest.approx(35 * (1 - pet.BOOST_USE), abs=.2)
    assert "o pique é menor" in out["text"]
    patch_state(con, pet_id, energy=96.0, items={"guarana": 1, "acai": 1})
    with pytest.raises(ValueError, match="cheio de energia: guarde o guaraná"):
        pet.act(con, boss.id, "comer", "guarana", now=T0 + 7)
    # o açaí, raro, enche tudo, mas também cobra saúde (mais depois de outros piques)
    patch_state(con, pet_id, energy=10.0, health=80.0)
    out = pet.act(con, boss.id, "comer", "acai", now=T0 + 8)
    assert state_of(con, pet_id)["energy"] == 100 and "a energia encheu" in out["text"] and out["fx"]["energy"] == 90
    assert state_of(con, pet_id)["health"] < 80 - pet.BOOST_HEALTH["acai"]
    # com a saúde no fim, o pique custa um dia de vida
    patch_state(con, pet_id, energy=10.0, health=10.0, items={"guarana": 1})
    span = state_of(con, pet_id)["span"]
    out = pet.act(con, boss.id, "comer", "guarana", now=T0 + 9)
    assert state_of(con, pet_id)["span"] == pytest.approx(span - DAY) and "custou um dia de vida" in out["text"]
    # a personalidade: o dorminhoco crescido aproveita menos o pique, e o do Raio, mais
    calm = dict.fromkeys(pet.PERSONAS, 0.0)
    monkeypatch.setattr(pet, "personality", lambda seed, state: calm | {"dorminhoco": 1.0})
    patch_state(con, pet_id, energy=10.0, xp=pet.STAGES[2][2], habit={}, items={"guarana": 2}, at=T0 + 3 * DAY)
    out = pet.act(con, boss.id, "comer", "guarana", now=T0 + 3 * DAY)
    assert state_of(con, pet_id)["energy"] == pytest.approx(10 + 35 * .7, abs=.2) and "dorminhoco" in out["text"]
    monkeypatch.setattr(pet, "personality", lambda seed, state: calm)
    with con:
        con.execute("UPDATE pets SET element = 'raio' WHERE id = ?", (pet_id,))
    patch_state(con, pet_id, energy=10.0, habit={}, at=T0 + 4 * DAY)
    out = pet.act(con, boss.id, "comer", "guarana", now=T0 + 4 * DAY)
    assert state_of(con, pet_id)["energy"] == pytest.approx(10 + 35 * 1.2, abs=.2) and "do Raio" in out["text"]
    # o guloso com fome come sozinho a comida da sacola, mas deixa o pique para o dono
    monkeypatch.setattr(pet, "personality", lambda seed, state: calm | {"guloso": 1.0})
    patch_state(con, pet_id, food=20.0, joy=90.0, energy=100.0, items={"guarana": 3}, at=T0 + 5 * DAY)
    pet.view(con, boss.id, boss, now=T0 + 5 * DAY)
    pet.view(con, boss.id, boss, now=T0 + 6 * DAY)
    held = state_of(con, pet_id)["items"].get("guarana", 0)
    purse = con.execute("SELECT items FROM pet_purse WHERE user_id = ?", (boss.id,)).fetchone()  # se ele morreu, o bolso ficou na conta
    held += json.loads(purse["items"]).get("guarana", 0) if purse else 0
    assert held == 3 and not any("sozinho" in t for t in diary(con, pet_id, "will"))


def test_the_bars_ask_for_care_and_the_coins_are_worth_more(settings, people):
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Folhinha", now=T0)
    with con:
        con.execute("UPDATE pets SET element = 'folha' WHERE id = ?", (pid,))
    health = {}
    for place in ("vulcao", "praca", "bosque"):  # a Brasa vence a Folha: no Vulcão ele se desgasta; no Bosque sara mais
        patch_state(con, pid, food=100.0, joy=100.0, health=80.0, place=place, at=T0, stay={"at": T0, "aff": 0, "finds": 0}, aff={"folha": 30.0})
        with con:
            con.execute("UPDATE pets SET element = 'folha' WHERE id = ?", (pid,))
        health[place] = pet.view(con, boss.id, boss, now=T0 + 12 * HOUR)["pet"]["needs"]["health"]
    assert health["vulcao"] < 80 < health["praca"] < health["bosque"]
    # o mesmo carinho repetido enjoa por um tempo
    patch_state(con, pid, joy=40.0, place="rancho", at=T0, habit={})
    pet.act(con, boss.id, "carinho", "cafune", now=T0)
    first = state_of(con, pid)["joy"] - 40.0
    pet.act(con, boss.id, "carinho", "cafune", now=T0 + 60)
    second = state_of(con, pid)["joy"] - 40.0 - first
    assert 0 < second < first * .7
    # a ajuda na defesa dos amigos vira no máximo ASSIST_DAY moedas por dia em cada lugar de cada um
    with con:
        con.execute("INSERT INTO pet_assists(helper_pet, helper_user, owner_user, place, day, levels) VALUES (?, ?, 99, 'praca', '2027-01-01', 25)",
                    (pid, boss.id))
    row, state = row_of(con, pid), state_of(con, pid)
    coins = state["coins"]
    petdefense.collect(con, row, state, T0)
    assert state["coins"] == coins + petdefense.ASSIST_DAY and not petdefense.collect(con, row, state, T0)
    # e a loja ficou mais cara que o que um treino rende
    assert pet.ITEMS["biscoito"]["price"] > 1 + 3 and pet.ITEMS["guarana"]["price"] >= 30


def test_a_scolding_has_to_fit_the_pet_too_weak_is_ignored_and_too_strong_hurts(settings, people):
    con, boss, friend, _ = people
    tough, soft = pet.hatch(con, boss.id, None, "Casca", now=T0), pet.hatch(con, friend.id, None, "Pluma", now=T0)
    feels = {uid: pet.sensitivity(row_of(con, pid)["seed"], "neutro") for uid, pid in ((boss.id, tough), (friend.id, soft))}
    assert feels[boss.id] < .8 and feels[friend.id] > 1.3  # um cabeça-dura e uma sensível
    stubborn = dict(food=20.0, energy=30.0, spoil=10.0, respect=10.0, learned={}, joy=60.0, habit={})  # assim, teima

    def refuse(user, pet_id, at):
        patch_state(con, pet_id, **stubborn)
        out = pet.train(con, user.id, "defesa", now=at)
        assert (out["did"], out["gain"]) == ("teima", 0) and "game" not in out and "teimou" in out["text"]
        assert pet.view(con, user.id, user, now=at + 1)["pet"]["last"] == {"stat": "defesa", "label": "Defesa", "did": "teima"}

    # o olhar sério não chega no cabeça-dura: nada aprendido, e o treino continua esperando o julgamento
    refuse(boss, tough, T0)
    out = pet.act(con, boss.id, "bronca", "olhar", now=T0 + 5)
    assert "nem ligou" in out["text"] and state_of(con, tough)["learned"] == {} and state_of(con, tough)["respect"] == 9
    # a voz firme, sim: teimar fica menos provável, o respeito sobe e a bronca passa a dar foco
    out = pet.act(con, boss.id, "bronca", "voz", now=T0 + 10)
    state = state_of(con, tough)
    assert out["text"] == "Casca entendeu a bronca: teimar não compensa." and state["respect"] == 14
    assert state["learned"]["bronca>foco"] > 0 and all(v < 0 for k, v in state["learned"].items() if k.endswith(">teima"))
    assert any(k.endswith(">teima") for k in state["learned"])
    assert pet.view(con, boss.id, boss, now=T0 + 11)["pet"]["last"] is None  # já foi julgado
    assert pet.view(con, boss.id, boss, now=T0 + 11)["pet"]["learned"][0]["to"] == "Teimar"
    # a bronca sem motivo só entristece e gasta o respeito
    joy = state["joy"]
    out = pet.act(con, boss.id, "bronca", "voz", now=T0 + 20)
    state = state_of(con, tough)
    assert "não entendeu" in out["text"] and state["joy"] < joy and state["respect"] == 12 and state["learned"]["bronca>frustrado"] > 0
    # na sensível, o olhar basta; a voz firme ensina, mas passa do ponto e magoa
    refuse(friend, soft, T0)
    assert pet.act(con, friend.id, "bronca", "olhar", now=T0 + 5)["text"] == "Pluma entendeu a bronca: teimar não compensa."
    refuse(friend, soft, T0 + HOUR)
    before = state_of(con, soft)
    out = pet.act(con, friend.id, "bronca", "voz", now=T0 + HOUR + 5)
    after = state_of(con, soft)
    assert "entendeu a bronca" in out["text"] and "se magoou" in out["text"]
    assert after["spoil"] == before["spoil"] - 4 and after["joy"] <= before["joy"] - 13 and after["learned"]["bronca>triste"] > 0
    # o elemento pesa: de Brasa, até a sensível liga menos
    assert pet.sensitivity(row_of(con, soft)["seed"], "brasa") == pytest.approx(feels[friend.id] * .7)


def test_playing_cheers_practices_one_skill_and_the_same_game_gets_boring(settings, people):
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    seed = row_of(con, pet_id)["seed"]
    patch_state(con, pet_id, joy=30.0, energy=100.0)
    out = pet.act(con, boss.id, "brincar", "cabo", now=T0)
    state = state_of(con, pet_id)
    fond = pet.fondness(seed, "neutro", "cabo")
    assert out["pose"] == "walk" and "cabo de guerra" in out["text"] and "força" in out["text"]
    assert state["joy"] == pytest.approx(30 + 18 * fond, abs=.01) and state["energy"] == 90 and state["xp"] == pet.XP["brincar"]
    assert state["skill"] == dict.fromkeys(pet.STATS, 0.0) | {"forca": round(pet.PLAY_SKILL * fond, 3)}
    assert state["learned"] == {"rival>brincalhao": pytest.approx(.04 * fond, abs=.001)}
    for k in range(1, 4):
        out = pet.act(con, boss.id, "brincar", "cabo", now=T0 + k)
    assert "enjoou" in out["text"] and "outra brincadeira" in out["text"]
    assert "enjoou" not in pet.act(con, boss.id, "brincar", "enigma", now=T0 + 5)["text"]  # outra brincadeira: novidade
    assert state_of(con, pet_id)["skill"]["inteligencia"] > 0
    patch_state(con, pet_id, energy=5.0)
    with pytest.raises(ValueError, match="cansado"):
        pet.act(con, boss.id, "brincar", "bola", now=T0 + 6)
    # a loja é a feira: comprar pede que ele esteja lá; as moedas compram comida e remédio; a ração não se vende
    with pytest.raises(ValueError, match="A loja fica na Feira"):
        pet.act(con, boss.id, "comprar", "fruta", now=T0 + HOUR)
    patch_state(con, pet_id, place="feira")
    assert "1 fruta" in pet.act(con, boss.id, "comprar", "fruta", now=T0 + HOUR)["text"]
    state = state_of(con, pet_id)
    assert (state["coins"], state["items"]["fruta"]) == (pet.START_COINS - pet.ITEMS["fruta"]["price"], 1)
    with pytest.raises(ValueError, match="Faltam moedas"):
        pet.act(con, boss.id, "comprar", "remedio", now=T0 + HOUR)
    with pytest.raises(ValueError, match="não está à venda"):
        pet.act(con, boss.id, "comprar", "racao", now=T0 + HOUR)


# --- o treino -------------------------------------------------------------------------------------

def test_training_raises_strength_past_999(settings, people):
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    stats = state_of(con, pet_id)["stats"] | {"forca": 999}
    patch_state(con, pet_id, **WELL, stats=stats)

    game = pet.train(con, boss.id, "forca", now=T0)["game"]
    result = pet.train_finish(con, boss.id, game["token"], 1.0, now=T0 + 30)
    state = state_of(con, pet_id)

    assert game["stat"] == "forca"
    assert result["gain"] > 0
    assert state["stats"]["forca"] == 999 + result["gain"] + pet.LEVEL_GAIN * (state["level"] - 1)


def test_training_is_the_pets_decision_and_the_mini_game_score_decides_what_it_gains(settings, people):
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    patch_state(con, pet_id, **WELL)
    before = state_of(con, pet_id)["stats"]["forca"]
    out = pet.train(con, boss.id, "forca", now=T0)
    game = out["game"]
    assert out["did"] == "obedece" and out["gain"] == 0 and "Quebra-pedra" in out["text"]
    assert {k: game[k] for k in ("stat", "stat_label", "key", "label")} == {"stat": "forca", "stat_label": "Força", "key": "quebra",
                                                                             "label": "Quebra-pedra"}
    assert game["how"] and 0 < game["ease"] < .5 and len(game["token"]) == 16 and isinstance(game["seed"], int)
    # o monitor do treino mostra a decisão (obedecer ou teimar); o da tela, o que ele faz parado
    assert [p["key"] for p in out["brain"]["groups"][2]["pops"]] == list(petbrain.DECIDE)
    idle = pet.view(con, boss.id, boss, now=T0 + 1)["pet"]["brain"]
    assert [p["key"] for p in idle["groups"][2]["pops"]] == list(petbrain.EXPRESS)
    assert (idle["neurons"], idle["bins"], len(idle["groups"][0]["pops"][0]["raster"])) == (petbrain.N, petbrain.BINS, petbrain.BINS)
    state = state_of(con, pet_id)
    assert (state["energy"], state["food"]) == (pytest.approx(82, abs=.01), pytest.approx(82, abs=.01))  # só o esforço, por ora
    assert (state["stats"]["forca"], state["xp"]) == (before, 0)
    assert pet.view(con, boss.id, boss, now=T0 + 1)["pet"]["last"] is None
    with pytest.raises(ValueError, match="já passou"):
        pet.train_finish(con, boss.id, "outro", 1.0, now=T0 + 30)
    # o jogo completo: a força sobe bastante, vêm as moedas, a prática, e a rede aprende que obedecer vale
    done = pet.train_finish(con, boss.id, game["token"], 1.0, now=T0 + 30)
    state = state_of(con, pet_id)
    assert (done["done"], done["score"], done["coins"], done["pose"]) == (True, 1.0, 4, "happy") and "completou" in done["text"]
    assert done["gain"] >= 6 and state["stats"]["forca"] == before + done["gain"] + pet.LEVEL_GAIN * (state["level"] - 1)
    assert (state["xp"], state["coins"], state["skill"]["forca"], state["trained"]["forca"]) == (pet.XP["treino"], pet.START_COINS + 4, .06, 1.5)
    assert state["game"] is None and state["learned"] and all(k.endswith(">obedece") and v > 0 for k, v in state["learned"].items())
    with pytest.raises(ValueError, match="já passou"):  # a mesma nota não vale duas vezes
        pet.train_finish(con, boss.id, game["token"], 1.0, now=T0 + 31)
    # o elogio logo depois ensina mais (o de voz é o que mais ensina)
    assert pet.view(con, boss.id, boss, now=T0 + 35)["pet"]["last"] == {"stat": "forca", "label": "Força", "did": "obedece"}
    learned = dict(state["learned"])
    assert "entendeu o elogio" in pet.act(con, boss.id, "carinho", "elogio", now=T0 + 40)["text"]
    praised = state_of(con, pet_id)["learned"]
    assert all(praised[k] > v for k, v in learned.items())
    # o jogo perdido: quase nada de força, nenhuma moeda, e a rede desaprende um pouco
    patch_state(con, pet_id, **WELL)
    again = pet.train(con, boss.id, "forca", now=T0 + HOUR)["game"]
    lost = pet.train_finish(con, boss.id, again["token"], .1, now=T0 + HOUR + 20)
    state = state_of(con, pet_id)
    assert (lost["done"], lost["pose"]) == (False, "sad") and "coins" not in lost and "não deu certo" in lost["text"]
    assert 0 < lost["gain"] < done["gain"] / 2 and state["coins"] == pet.START_COINS + 4
    assert sum(state["learned"].values()) < sum(praised.values())
    assert state["stim"]["falha"][0] > 0 and state["skill"]["forca"] == .08
    # a nota do meio conta como treino pela metade; e fora de 0 a 1 ela é aparada
    patch_state(con, pet_id, **WELL)
    half = pet.train_finish(con, boss.id, pet.train(con, boss.id, "forca", now=T0 + 2 * HOUR)["game"]["token"], .45, now=T0 + 2 * HOUR + 9)
    assert not half["done"] and "pela metade" in half["text"] and lost["gain"] < half["gain"] < done["gain"]
    patch_state(con, pet_id, **WELL)
    top = pet.train_finish(con, boss.id, pet.train(con, boss.id, "forca", now=T0 + 3 * HOUR)["game"]["token"], 7, now=T0 + 3 * HOUR + 9)
    assert top["score"] == 1.0
    # o jogo fica mais fácil com a prática (e com a brincadeira da mesma força); o cansaço atrapalha
    patch_state(con, pet_id, **WELL)
    assert pet.train(con, boss.id, "forca", now=T0 + 4 * HOUR)["game"]["ease"] > game["ease"]
    patch_state(con, pet_id, **WELL, skill=dict.fromkeys(pet.STATS, 0.0) | {"forca": .9})
    easy = pet.train(con, boss.id, "forca", now=T0 + 5 * HOUR)["game"]["ease"]
    patch_state(con, pet_id, **(WELL | {"energy": 30.0}), skill=dict.fromkeys(pet.STATS, 0.0) | {"forca": .9})
    tired = pet.train(con, boss.id, "forca", now=T0 + 6 * HOUR)
    assert easy > .6 and (tired["did"] == "teima" or tired["game"]["ease"] < easy)
    # o jogo tem prazo
    patch_state(con, pet_id, **WELL)
    late = pet.train(con, boss.id, "vida", now=T0 + 7 * HOUR)["game"]
    with pytest.raises(ValueError, match="já passou"):
        pet.train_finish(con, boss.id, late["token"], 1.0, now=T0 + 7 * HOUR + pet.GAME_TIME + 1)
    # sem energia, o treino nem começa
    patch_state(con, pet_id, energy=5.0)
    with pytest.raises(ValueError, match="energia"):
        pet.train(con, boss.id, "forca", now=T0 + 8 * HOUR)
    with pytest.raises(ValueError, match="Escolha"):
        pet.train(con, boss.id, "sorte", now=T0 + 8 * HOUR)


def test_training_alone_skips_the_game_and_the_talent_and_the_element_weigh_on_the_gain(settings, people):
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    patch_state(con, pet_id, **WELL)
    out = pet.act(con, boss.id, "treinar", "defesa", now=T0)  # sem o mini jogo: a nota sai do foco dele, e nunca é a máxima
    state = state_of(con, pet_id)
    assert out["did"] == "obedece" and out["gain"] > 0 and .2 < out["score"] <= .85 and state["game"] is None
    assert out["brain"] and state["trained"]["defesa"] == round(.5 + out["score"], 2)
    # o mesmo jogo, a mesma nota: rende mais na força em que ele tem talento, e na que o elemento dele puxa
    apt = pet.aptitude(row_of(con, pet_id)["seed"])
    best, worst = max(apt, key=apt.get), min(apt, key=apt.get)

    def gain(stat, element="neutro"):
        with con:
            con.execute("UPDATE pets SET element = ? WHERE id = ?", (element, pet_id))
        patch_state(con, pet_id, **WELL, xp=0, n=0, aff={element: 20.0} if element != "neutro" else {}, game=None)
        token = pet.train(con, boss.id, stat, now=T0 + HOUR)["game"]["token"]
        return pet.train_finish(con, boss.id, token, .8, now=T0 + HOUR + 5)["gain"]

    assert gain(best) > gain(worst)
    assert gain("forca", "brasa") > gain("forca") > gain("forca", "mare")  # a Brasa puxa a força; a Maré segura
    shown = {s["key"]: s for s in pet.view(con, boss.id, boss, now=T0 + 2 * HOUR)["pet"]["stats"]}
    assert shown[best]["talent"] == "alto" and shown[worst]["talent"] == pet._talent(apt[worst]) and shown["forca"]["game"] == "Quebra-pedra"


def test_the_experience_counts_in_levels_and_each_level_makes_it_stronger(settings, people):
    # cada nível pede um pouco mais; as fases chegam nos níveis de STAGE_LEVELS
    steps = [pet.xp_for(n + 1) - pet.xp_for(n) for n in range(1, 60)]
    assert all(b >= a for a, b in zip(steps, steps[1:])) and [pet.level_of(s[2]) for s in pet.STAGES] == list(pet.STAGE_LEVELS)
    assert all(pet.level_of(pet.xp_for(n)) == n and pet.level_of(pet.xp_for(n) - 1) == n - 1 for n in range(2, 80))
    # a experiência de antes dos níveis muda de tamanho na mesma fase daquela época (as fases de 5, 15 e 35)
    step = lambda xp, cuts: sum(xp >= c for c in cuts)  # noqa: E731
    for xp in (0, 5, 11, 12, 30, 39, 40, 80, 109, 110, 150):
        assert step(pet._rescale(xp), pet.XP_OLD_STAGES) == step(xp, pet.XP_OLD), xp
    # subir de nível dá força em tudo, e o diário conta a cada cinco
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, None, "Nível", now=T0)
    patch_state(con, pet_id, **WELL, xp=pet.xp_for(4) - 1, level=3)
    before = state_of(con, pet_id)["stats"]
    pet.act(con, boss.id, "brincar", "bola", now=T0 + 1)
    after = state_of(con, pet_id)
    assert after["level"] == pet.level_of(after["xp"]) == 4 and all(after["stats"][k] == v + pet.LEVEL_GAIN for k, v in before.items())
    patch_state(con, pet_id, xp=pet.xp_for(5) - 1, energy=100.0)
    pet.act(con, boss.id, "brincar", "cabo", now=T0 + 2)
    assert "chegou ao nível 5" in diary(con, pet_id, "level")[-1]
    # a tela mostra o nível, o caminho até o próximo e o que dá experiência
    level = pet.view(con, boss.id, boss, now=T0 + 3)["pet"]["level"]
    assert level["n"] == 5 and level["from"] == pet.xp_for(5) and level["to"] == pet.xp_for(6) and level["xp"]["treino"] == 6
    # a raridade vale em cada nível: o épico ganha +2 por nível, e o incomum não perde a fração (1,25 por nível)
    assert [pet.level_gain("incomum", n) for n in (1, 2, 5, 9)] == [0, 1, 5, 10] and pet.level_gain("epico", 80) == 158
    patch_state(con, pet_id, rarity="epico", xp=pet.xp_for(6) - 1, level=5, energy=100.0)
    before = state_of(con, pet_id)["stats"]
    pet.act(con, boss.id, "brincar", "bola", now=T0 + 4)
    assert all(state_of(con, pet_id)["stats"][k] == v + 2 for k, v in before.items())
    shown = pet.view(con, boss.id, boss, now=T0 + 5)["pet"]
    assert shown["level"]["gain"] == 2 and shown["rarity_info"] == {"talent": .4, "level": 2.0, "days": 12}
    # quem nasceu raro antes da regra recebe a diferença dos níveis que já passou, uma vez só
    stats = dict.fromkeys(pet.STATS, 100)
    patch_state(con, pet_id, rarity="lendario", level=41, xp=pet.xp_for(41), stats=stats, rarity_v=0)
    pet.view(con, boss.id, boss, now=T0 + 6)  # a leitura sem mudança não grava: o que vale é o estado aberto
    opened = pet._stored(row_of(con, pet_id), T0 + 6)
    assert opened["stats"] == dict.fromkeys(pet.STATS, 100 + 60) and opened["rarity_v"] == pet.RARITY_V
    assert pet._upgrade(row_of(con, pet_id), opened, T0 + 6)["stats"] == opened["stats"]  # de novo, nada a mais


def test_the_level_gain_falls_with_each_stage_and_old_pets_are_converted_once(settings, people):
    # o pedido do dono (20/12/2026): cheio até a idade da primeira forma, menos a cada faixa, o veterano com 10%, nas faixas
    # mais longas que as fases (o jovem no 100, o adulto no 200 e o veterano no 400, o fim do jogo)
    assert pet.LEVEL_STAGE_GAIN == {"filhote": 1.0, "jovem": 1.0, "adulto": .5, "veterano": .1} and pet.GAIN_LEVELS == (1, 100, 200, 400)
    assert [pet.level_gain("comum", n) for n in (99, 199, 200, 201, 399, 400, 410, 500)] == [98, 198, 198, 199, 298, 298, 299, 308]
    assert pet.level_gain("lendario", 500) == 770 and pet.level_gain("lendario", 500, by_stage=False) == 1247
    assert all(pet.level_gain(r, n) == pet.level_gain(r, n, by_stage=False) for r in pet.MON_RARITIES for n in range(1, 200))
    assert [pet.level_step("incomum", n) for n in (1, 100, 200, 400)] == [1.25, 1.25, .625, .125]
    # quem já tinha passado do 200 é convertido uma vez (21/12/2026, o dono: "converter me parece mais justo"): as forças
    # perdem o que a conta de antes deu a mais, e ficam como as de quem chega depois no mesmo nível
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, None, "Velho", now=T0)
    assert state_of(con, pet_id)["level_got"] == 0  # quem nasce agora cresce pela regra de agora desde o começo
    stats = dict.fromkeys(pet.STATS, 600)
    patch_state(con, pet_id, **WELL, rarity="comum", level=450, xp=pet.xp_for(460) - 1, stats=stats, born_stats=dict.fromkeys(pet.STATS, 20))
    old = state_of(con, pet_id)
    del old["level_got"], old["gain_v"]  # o bichinho de antes do ganho por fase
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(old), pet_id))
    opened = pet._stored(row_of(con, pet_id), T0 + 1)
    cut = 449 - pet.level_gain("comum", 450)
    assert cut == 146 and opened["level_got"] == 303 and opened["gain_v"] == pet.GAIN_V
    assert opened["stats"] == dict.fromkeys(pet.STATS, 600 - cut)  # o treino, os itens e a árvore ficam
    assert pet._upgrade(row_of(con, pet_id), opened, T0 + 1)["stats"] == opened["stats"]  # uma vez só
    pet.act(con, boss.id, "brincar", "bola", now=T0 + 2)
    after = state_of(con, pet_id)
    assert after["level"] == 460 and after["level_got"] == 304 and after["stats"] == dict.fromkeys(pet.STATS, 455)  # dez níveis, +1
    assert all(o == {"born": 20, "level": 304, "invested": 131} for o in pet.stat_origin(con, row_of(con, pet_id), after).values())
    # abaixo do 200 a conversão não tira nada: as duas contas dão o mesmo
    young = dict(after, level=150, stats=dict.fromkeys(pet.STATS, 300), gain_v=1)
    del young["level_got"]
    assert pet._upgrade(row_of(con, pet_id), young, T0 + 3)["stats"] == dict.fromkeys(pet.STATS, 300)
    shown = pet.view(con, boss.id, boss, now=T0 + 3)["pet"]["level"]
    assert shown["gain"] == .1 and [(g["from"], g["gain"]) for g in shown["by_stage"]] == [(1, 1), (100, 1), (200, .5), (400, .1)]


def test_a_level_gives_a_point_and_talents_use_the_new_curve(settings, people, sem_v2):
    from cardline import pettalents
    con, boss, friend, _ = people
    pet_id = pet.hatch(con, boss.id, None, "Aluno", now=T0)
    with con:
        con.execute("UPDATE pets SET element = 'raio' WHERE id = ?", (pet_id,))
    patch_state(con, pet_id, **WELL, xp=pet.xp_for(5) - 1, level=4, aff={"raio": 20.0})
    pet.act(con, boss.id, "brincar", "bola", now=T0 + 1)
    assert "liberou um ponto de talento" in diary(con, pet_id, "level")[-1]
    with pytest.raises(ValueError, match="disponível"):
        pet.act(con, boss.id, "talento", "fogo_vivo:1", now=T0 + 2)
    pick = "aguia"
    out = pet.act(con, boss.id, "talento", "aguia:1", now=T0 + 3)
    state = state_of(con, pet_id)
    assert state["talents"] == [pick] and out["fx"]["kind"] == "talento"
    with pytest.raises(ValueError, match="mais um ponto"):
        pet.act(con, boss.id, "talento", "duplo:1", now=T0 + 4)
    plain = petdefense.fighter(row_of(con, pet_id), state | {"talents": []}, None, T0, True, "praca")
    sharp = petdefense.fighter(row_of(con, pet_id), state | {"talents": ["aguia", "impeto", "duplo"]}, None, T0, True, "praca")
    assert plain["reach"] < sharp["reach"] <= plain["reach"] * 1.3 ** petfighter.profiles()["defesa"].soft[2] + .01  # a potência da arena e as faixas da tela (o pacote 2a)
    assert sharp["rate"] > plain["rate"] and sharp["double"] == pytest.approx(.14)
    assert petdefense.signature([plain]) != petdefense.signature([sharp])
    view = pet.view(con, boss.id, boss, now=T0 + 5)["pet"]["talents"]
    assert [t["key"] for t in view["learned"]] == [pick] and view["tree"]["next"] == 10
    assert {t["key"] for b in view["tree"]["branches"] for t in b["talents"] if t["key"] in ("corrente_longa", "fogo_vivo")} == {"corrente_longa"}
    bare = petart.sprite(5, "raio", "adulto", poses=("idle",))["frames"]["idle"][0]
    assert petart.sprite(5, "raio", "adulto", poses=("idle",), talents=["alvo"])["frames"]["idle"][0] != bare
    # o Golpe duplo aparece como dois golpes no mesmo instante
    double = petdefense.simulate("praca", 20, [dict(sharp, double=1.0)], record=True)["shots"]
    assert any(a[0] == b[0] and a[2] == b[2] and a[4] in (0, 1) and b[4] in (0, 1) for a, b in zip(double, double[1:]))
    # o arcano tempera o poder com o segundo elemento: a Labareda de quem tem Raio em segundo também salta
    assert petpower.lean(["canalizar", "vastidao", "firme"]) == "arcano" and petpower.lean(["canalizar", "firme"]) is None
    assert petpower.lean(["vidente"]) == "arcano" and petpower.lean([]) is None
    assert petpower.spiced("brasa", "raio", .5) == {"burn": (3.0, .3), "chain": 2} and petpower.spiced("brasa", "raio", 0.0) == {"burn": (3.0, .3)}
    assert petpower.spiced("brasa", "raio", .1) == {"burn": (3.0, .3)}  # o salto que arredonda para zero não entra
    assert petpower.spiced("raio", "brasa", .5) == {"chain": 3, "burn": (1.5, .3)} and petpower.spiced("brasa", "brasa", .5) == {"burn": (3.0, .3)}
    with con:
        con.execute("UPDATE pets SET element = 'brasa' WHERE id = ?", (pet_id,))
    fire = state | {"element2": "raio", "aff": {"brasa": 10.0, "raio": 8.0}}
    mage = petdefense.fighter(row_of(con, pet_id), fire | {"talents": ["canalizar", "vastidao"]}, None, T0, True, "praca")
    brute = petdefense.fighter(row_of(con, pet_id), fire | {"talents": ["firme"]}, None, T0, True, "praca")
    assert (mage["spice"], brute["spice"]) == (petpower.SPICE, 0.0) and mage["element2"] == "raio"
    assert petarena.fighter(row_of(con, pet_id), fire | {"talents": ["canalizar"]}, None, T0)["spice"] == petarena.SPICE  # na arena também (24/11)
    log = lambda f: petdefense.simulate("praca", 20, [f], record=True)["powers_log"]  # noqa: E731
    assert sum(len(p[4]) for p in log(dict(mage, every=2))) > sum(len(p[4]) for p in log(dict(mage, every=2, spice=0.0)))
    assert {(p[5], p[6]) for p in log(dict(mage, every=2))} == {("raio", petpower.SPICE)} and {p[5] for p in log(dict(brute, every=2))} == {None}  # o desenho sabe
    shown = pet.view(con, boss.id, boss, now=T0 + 5)["pet"]["power"]
    assert shown["label"] == "Labareda" and (shown["spice"] is None or (shown["spice"]["share"], shown["spice"]["arena"]) == (50, 25))
    # A passagem de nível dá um ponto, mesmo ao teimoso, e não libera uma escolha única.
    patch_state(con, pet_id, xp=pet.xp_for(10) - 1, level=9, respect=0.0, style="mimado", energy=100.0, sleep_until=0.0)
    pet.act(con, boss.id, "brincar", "cabo", now=T0 + 6)
    state = state_of(con, pet_id)
    assert state["talents"] == [pick] and pettalents.available(state, 10) == 1 and not state.get("path_due")


def test_a_completed_talent_unlocks_the_original_unique_choice(settings, people):
    from cardline import pettalents

    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Escolhido", now=T0)
    # A ficha de antes tem uma espera de nível no banco. A API só aceita caminhos completos.
    patch_state(con, pid, **WELL, xp=pet.xp_for(60), level=60, path_due=[10, 20])
    with pytest.raises(ValueError, match="Complete mais um talento"):
        pet.act(con, boss.id, "caminho", "furia", now=T0)
    view = pet.view(con, boss.id, boss, now=T0 + 1)["pet"]["talents"]
    assert view["path_offer"] is None
    assert all(slot["status"] == "bloqueada" for slot in view["path_milestones"])
    assert all(t["kind"] != "unica" for milestone in pet._road(state_of(con, pid)) for t in milestone["items"])

    steps = (("talento", "aguia:1"), ("talento", "aguia:2"), ("atributo_talento", "aguia:1:forca"),
             ("talento", "aguia:3"), ("atributo_talento", "aguia:2:forca"), ("talento", "aguia:4"), ("talento", "aguia:5"),
             ("atributo_talento", "aguia:3:forca"), ("atributo_talento", "aguia:4:forca"))
    patch_state(con, pid, xp=pet.xp_for(44), level=44)
    for action, arg in steps[:-1]:
        pet.act(con, boss.id, action, arg, now=T0 + 2)
    with pytest.raises(ValueError, match="mais um ponto"):
        pet.act(con, boss.id, *steps[-1], now=T0 + 3)
    patch_state(con, pid, xp=pet.xp_for(45), level=45)
    out = pet.act(con, boss.id, *steps[-1], now=T0 + 4)
    assert "Liberou O jeito de lutar" in out["text"]
    state = state_of(con, pid)
    assert pettalents.spent(state) == 9 and state["path_due"] == [10]
    view = pet.view(con, boss.id, boss, now=T0 + 4)["pet"]["talents"]
    assert view["tree"]["completed"] == 1 and view["path_offer"]["slot"] == 1
    assert [opt["key"] for opt in view["path_offer"]["options"]] == ["furia", "guarda", "arcano", "dupla_confianca"]
    with pytest.raises(ValueError, match="não está entre"):
        pet.act(con, boss.id, "caminho", "estouro", now=T0 + 5)
    pet.act(con, boss.id, "caminho", "furia", now=T0 + 6)
    state = state_of(con, pid)
    assert state["paths"] == {"10": "furia"} and state["path_due"] == []
    row = row_of(con, pid)
    plain = petdefense.fighter(row, state | {"paths": {}}, None, T0, True, "praca")
    fury = petdefense.fighter(row, state, None, T0, True, "praca")
    assert fury["dmg"] == pytest.approx(plain["dmg"] * 1.25 ** petfighter.profiles()["defesa"].soft[0], rel=.01)  # a potência da arena (o pacote 2a)
    assert fury["reach"] < plain["reach"] and "furia" in fury["talents"]
    with pytest.raises(ValueError, match="Complete mais um talento"):
        pet.act(con, boss.id, "caminho", "estouro", now=T0 + 7)


def test_a_hidden_combination_awakens_a_rare_form_and_the_album_keeps_it(settings, people):
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, None, "Brasinha", now=T0)
    with con:
        con.execute("UPDATE pets SET element = 'brasa' WHERE id = ?", (pet_id,))
    # adulto, Sábio e Sereno, da Brasa: a Fênix desperta na leitura do dono, uma vez, com força em tudo
    patch_state(con, pet_id, **WELL, xp=pet.STAGES[2][2], level=pet.STAGE_LEVELS[2], form="inteligencia", style="equilibrado", aff={"brasa": 20.0})
    before = state_of(con, pet_id)["stats"]
    view = pet.view(con, boss.id, boss, now=T0 + 1)
    state = state_of(con, pet_id)
    assert state["rare_form"] == "fenix" and all(state["stats"][k] == v + pet.RARE_GAIN for k, v in before.items())
    assert view["pet"]["rare_form"]["label"] == "Fênix" and view["pet"]["kind"] == "Fênix"
    assert "Fênix" in diary(con, pet_id, "rare")[0] and "forma rara" in notes(con, boss.id)[-1]
    pet.view(con, boss.id, boss, now=T0 + 2)
    assert len(diary(con, pet_id, "rare")) == 1 and state_of(con, pet_id)["stats"] == state["stats"]
    # o álbum: a achada com a combinação e quem, as outras só "???", embaixo do elemento delas
    album = {f["key"]: f | {"element": e["key"]} for e in view["album"]["elements"] for f in e["forms"]}
    assert len(album) == 12 and view["album"]["found"] == 1 and album["fenix"]["found"] and album["fenix"]["by"] == "Brasinha"
    assert album["fenix"]["combo"] == "Sábio e Sereno"
    assert not album["tita"]["found"] and album["tita"]["label"] == "???" and album["tita"]["combo"] is None and album["tita"]["element"] == "rocha"
    # a combinação errada não desperta nada; o desenho de cada forma é dele
    other = pet.hatch(con, people[2].id, None, "Comum", now=T0)
    patch_state(con, other, **WELL, xp=pet.STAGES[2][2], level=pet.STAGE_LEVELS[2], form="forca", style="equilibrado")
    pet.view(con, people[2].id, people[2], now=T0 + 3)
    assert "rare_form" not in state_of(con, other)
    plain = petart.sprite(5, "brasa", "adulto", "inteligencia", poses=("idle",), style="equilibrado")["frames"]["idle"][0]
    looks = {f["look"] for f in pet.RARE_FORMS.values()}
    frames = {tuple(petart.sprite(5, "brasa", "adulto", "inteligencia", poses=("idle",), style="equilibrado", rare=k)["frames"]["idle"][0]) for k in looks}
    assert tuple(plain) not in frames and len(frames) == len(looks)


def test_the_album_keeps_the_combinations_tried_in_each_element_and_the_one_still_growing(settings, people):
    con, boss, *_ = people

    def born(name, element, where="salão", **changes):  # o ovo do rancho é só para quem não tem nenhum: nasce e muda de lugar no banco
        pet_id = pet.hatch(con, boss.id, None, name, now=T0)
        patch_state(con, pet_id, **changes)
        retired, stash = {"salão": ("2027-01-01", None), "reserva": (None, "2027-01-01"), "agora": (None, None)}[where]
        with con:
            con.execute("UPDATE pets SET element = ?, retired_at = '2027-01-01' WHERE id = ?", (element, pet_id))
        return lambda: con.execute("UPDATE pets SET retired_at = ?, stash = ? WHERE id = ?", (retired, stash, pet_id))

    # dois adultos da Brasa com a mesma combinação, que não deu, e um da Rocha que morreu: o histórico guarda os três
    moves = [born("Tição", "brasa", form="forca", style="equilibrado"), born("Faísca", "brasa", form="forca", style="equilibrado"),
             born("Pedrita", "rocha", form="vida", style="selvagem")]
    # um jovem da Brasa na reserva (a forma já saiu) e o de agora, um filhote da Rocha
    moves.append(born("Guardado", "brasa", "reserva", form="forca", trained=dict.fromkeys(pet.STATS, 0.0), spoil=50.0, respect=50.0))
    moves.append(born("Pedrinho", "rocha", "agora", trained=dict.fromkeys(pet.STATS, 0.0) | {"defesa": 3.0}, spoil=80.0, respect=20.0))
    moves.append(born("Ovinho", "neutro", "reserva"))  # nasceu sem elemento: espera
    with con:
        for move in moves:
            move()
    A = pet.album(con, boss.id)
    groups = {e["key"]: e for e in A["elements"]}
    assert A["elements"][0]["key"] == "rocha"  # o elemento do de agora vem primeiro
    assert [len(e["forms"]) for e in A["elements"]] == [2] * 6 and A["found"] == 0
    brasa, rocha = groups["brasa"], groups["rocha"]
    assert brasa["tries"] == [{"form": "Brutamontes", "style": "Sereno", "names": ["Tição", "Faísca"], "rare": None}]
    assert brasa["combos"] == len(pet.FORMS) * len(pet.STYLES) and groups["mare"]["tries"] == [] == groups["mare"]["going"]
    # o jovem da reserva: a forma decidida, o jeito de hoje, e o aviso de que essa combinação já foi tentada
    assert brasa["going"] == [{"name": "Guardado", "active": False, "form": "Brutamontes", "form_lean": "Brutamontes",
                               "style_lean": "Sereno", "seen": {"rare": None}}]
    # o filhote de agora: nada decidido, o que ele seria hoje (o mais treinado, o mimo bem acima do respeito)
    assert rocha["tries"][0]["names"] == ["Pedrita"]
    assert rocha["going"] == [{"name": "Pedrinho", "active": True, "form": None, "form_lean": "Couraçado", "style_lean": "Dengoso", "seen": None}]
    # quem nasceu sem elemento espera
    assert A["waiting"] == ["Ovinho"]
    assert pet.view(con, boss.id, boss, now=T0 + 1)["album"]["elements"][0]["key"] == "rocha"


def test_the_owner_sees_the_raising_before_the_style_locks(settings, people, monkeypatch):
    # a sugestão de 07/12/2026: o mimo e o respeito separados, o jeito que sairia hoje e o vizinho perto do corte
    base = {"spoil": 50.0, "respect": 70.0, "style": None}
    assert pet.raising(base) | {"at": 0} == {"spoil": 50, "respect": 70, "locked": False, "style": "disciplinado",
                                             "label": "Disciplinado", "near": None, "at": 0, "wild": pet.STYLE_WILD, "gap": pet.STYLE_GAP}
    assert pet.raising(base | {"spoil": 56.0})["near"] == "Sereno"  # a seis pontos de diferença do corte: quase Sereno
    born = pet.raising({"spoil": pet.RAISE_START, "respect": pet.RAISE_START, "style": None})
    assert born["label"] == "Arisco" and born["near"] is None  # quem nasce está no Arisco, a dez pontos de um lado só de sair
    assert pet.raising({"spoil": 38.0, "respect": pet.RAISE_START, "style": None})["near"] == "Sereno"  # mais um pouco de mimo e sai
    assert pet.raising(base | {"style": "mimado"})["label"] == "Dengoso" and pet.raising(base | {"style": "mimado"})["near"] is None
    # a tela: o dono vê, quem visita não
    con, boss, friend, _ = people
    pet_id = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    patch_state(con, pet_id, **WELL)
    mine = pet.view(con, boss.id, boss, now=T0 + 1)["pet"]["raising"]
    assert (mine["spoil"], mine["respect"], mine["at"]) == (80, 80, pet.STAGE_LEVELS[2]) and mine["label"] == "Sereno"
    assert pet.view(con, boss.id, friend, now=T0 + 2)["pet"]["raising"] is None
    # o manual diz os cortes de verdade: mudou a regra, muda o texto
    from cardline import petmanual
    assert f"vínculo abaixo de {pet.STYLE_WILD}" in petmanual.markdown()
    monkeypatch.setattr(pet, "STYLE_WILD", 41)
    assert "vínculo abaixo de 41" in petmanual.markdown() and pet._style({"spoil": 40.0, "respect": 40.0}) == "selvagem"


def test_longer_stages_keep_the_training_yield_of_each_level():
    # as fases esticaram (07/12/2026), mas o treino rende o mesmo em cada nível que rendia: nenhuma força muda
    before = {4: 1.2, 5: 1.0, 14: 1.0, 15: .8, 34: .8, 35: .5, 300: .5}  # o rendimento das fases de 5, 15 e 35
    assert {n: pet.train_yield(pet.xp_for(n)) for n in before} == before
    # o jovem de nível 40 rende como o veterano de antes: o rendimento não segue a fase
    assert pet.stage_of(pet.xp_for(40))[0] == "jovem" and pet.train_yield(pet.xp_for(40)) == .5
    assert pet.STAGE_LEVELS[1] > 15 and pet.STAGE_LEVELS[2] > 35  # o jeito não trava mais em horas


def test_the_training_gain_goes_through_the_yield_of_the_level(settings, people, monkeypatch):
    # a ligação: o treino de verdade usa o rendimento do nível (sem ele, nada sobe)
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    patch_state(con, pet_id, **WELL)
    seen = []
    monkeypatch.setattr(pet, "train_yield", lambda xp: seen.append(xp) or 0.0)
    game = pet.train(con, boss.id, "forca", now=T0)["game"]
    assert pet.train_finish(con, boss.id, game["token"], 1.0, now=T0 + 30)["gain"] == 0 and seen


def test_longer_stages_put_the_living_back_in_the_stage_of_their_level(settings, people):
    con, boss, friend, third = people
    grown = dict(WELL, form="inteligencia", style="equilibrado", form2="forca", stats=dict.fromkeys(pet.STATS, 50))
    ids = {}
    for who, name, level, extra in ((boss, "Meio", pet.STAGE_LEVELS[2] - 1, {"rare_form": "fenix"}),
                                    (friend, "Pequeno", pet.STAGE_LEVELS[1] - 1, {}),
                                    (third, "Grande", pet.STAGE_LEVELS[3] - 1, {})):
        ids[name] = pet.hatch(con, who.id, None, name, now=T0)
        patch_state(con, ids[name], **grown, **extra, xp=pet.xp_for(level), level=level)
    fourth, fifth = (auth.upsert_user(con, f"{n}@teste.dev", n.title()) for n in ("quarta", "quinta"))
    old = pet.hatch(con, fourth.id, None, "Velho", now=T0)
    patch_state(con, old, **grown, xp=pet.xp_for(pet.STAGE_LEVELS[3]), level=pet.STAGE_LEVELS[3])
    gone = pet.hatch(con, fifth.id, None, "Salao", now=T0)
    patch_state(con, gone, **grown, xp=pet.xp_for(30), level=30)
    with con:
        con.execute("UPDATE pets SET retired_at = '2026-12-01' WHERE id = ?", (gone,))
    stats = state_of(con, ids["Meio"])["stats"]
    with con:
        assert pet.restage_all(con, T0 + 1) == 3
    # o jovem fica com a forma e perde o jeito e a segunda forma; a forma rara já despertada fica, com a força dela
    meio = state_of(con, ids["Meio"])
    assert (meio["form"], meio["style"], meio["rare_form"], meio["form2"]) == ("inteligencia", None, "fenix", None)
    assert meio["stats"] == stats and pet.kind_label(meio) == "Fênix"
    assert "voltou a ser jovem" in diary(con, ids["Meio"], "grow")[-1] and "Fênix" not in diary(con, ids["Meio"], "grow")[-1]
    assert state_of(con, ids["Pequeno"])["form"] is None and "voltou a ser filhote" in diary(con, ids["Pequeno"], "grow")[-1]
    grande = state_of(con, ids["Grande"])
    assert grande["style"] == "equilibrado" and grande["form2"] is None
    # o veterano de agora e o do salão ficam como estão; rodar de novo não muda nada nem repete o diário
    assert state_of(con, old)["form2"] == "forca" and state_of(con, gone)["style"] == "equilibrado"
    with con:
        assert pet.restage_all(con, T0 + 2) == 0
    assert len(diary(con, ids["Meio"], "grow")) == 1
    # chegando ao nível da fase, o jeito sai de novo, pelo mimo e pelo respeito de agora
    patch_state(con, ids["Meio"], xp=pet.xp_for(pet.STAGE_LEVELS[2]) - 1, energy=100.0, spoil=80.0, respect=30.0)
    pet.act(con, boss.id, "brincar", "bola", now=T0 + 3)
    assert state_of(con, ids["Meio"])["style"] == "mimado" and state_of(con, ids["Meio"])["rare_form"] == "fenix"


def test_the_migration_restages_the_real_database(settings, people):
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Antigo", now=T0)
    patch_state(con, pid, **WELL, form="forca", style="equilibrado", form2="vida", xp=pet.xp_for(40), level=40)
    con.execute("PRAGMA user_version = 87")
    con.commit()
    con.close()
    with db.connect(settings.db_path) as con:  # o banco de antes das fases longas: a migração 88 roda na subida
        assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
        state = json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (pid,)).fetchone()[0])
        assert (state["form"], state["style"], state["form2"]) == ("forca", None, None)


def test_growing_gives_the_form_of_what_it_trained_and_the_mark_of_how_it_was_raised(settings, people):
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    trained = dict.fromkeys(pet.STATS, 0.0) | {"velocidade": 5.0, "inteligencia": 3.0}
    patch_state(con, pet_id, xp=pet.STAGES[1][2] - 1, energy=100.0, trained=trained)
    assert pet.view(con, boss.id, boss, now=T0)["pet"]["kind"] is None  # o filhote ainda não tem forma
    pet.act(con, boss.id, "brincar", "bola", now=T0)
    view = pet.view(con, boss.id, boss, now=T0)
    assert (view["pet"]["stage"], view["pet"]["form"], view["pet"]["form_label"], view["pet"]["kind"]) == ("jovem", "velocidade", "Alado", "Alado")
    assert "forma de Alado" in view["diary"][0]["text"] and "velocidade" in view["diary"][0]["text"]
    young = view["pet"]["sprite"]["frames"]["idle"][0]
    # adulto: muito mimo e pouco respeito dão o Dengoso
    patch_state(con, pet_id, xp=pet.STAGES[2][2] - 1, energy=100.0, spoil=80.0, respect=30.0)
    pet.act(con, boss.id, "brincar", "enigma", now=T0 + 1)
    view = pet.view(con, boss.id, boss, now=T0 + 1)
    assert (view["pet"]["stage"], view["pet"]["style"], view["pet"]["kind"]) == ("adulto", "mimado", "Alado Dengoso")
    assert any("Dengoso" in e["text"] for e in view["diary"][:6]) and view["pet"]["sprite"]["frames"]["idle"][0] != young  # (o mimado crescido já escolhe talento sozinho)
    # veterano: a segunda forma, da segunda força mais treinada
    patch_state(con, pet_id, xp=pet.STAGES[3][2] - 1, energy=100.0)
    pet.act(con, boss.id, "brincar", "danca", now=T0 + 2)
    view = pet.view(con, boss.id, boss, now=T0 + 2)
    assert (view["pet"]["stage"], view["pet"]["form2"], view["pet"]["form2_label"], view["pet"]["next"]) == ("veterano", "inteligencia", "Sábio", None)
    # os outros jeitos: o disciplinado, o arisco e o sereno
    base = pet._fresh(dict.fromkeys(pet.STATS, 10), T0, 1)
    assert [pet._style(base | {"spoil": s, "respect": r}) for s, r in ((40, 80), (20, 30), (60, 55))] == ["disciplinado", "selvagem", "equilibrado"]


# --- os lugares e os outros bichinhos -------------------------------------------------------------

def test_at_home_the_pet_is_alone_and_in_the_other_places_it_meets_the_pets_you_can_see(settings, people):
    con, boss, friend, third = people
    mine = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    hers = pet.hatch(con, friend.id, None, "Pipoca", now=T0)
    theirs = pet.hatch(con, third.id, None, "Trovão", now=T0)
    pet.act(con, third.id, "ir", "praca", now=T0)
    pet.act(con, friend.id, "ir", "praca", now=T0)
    home = pet.view(con, boss.id, boss, now=T0 + 60)["pet"]
    assert (home["place"], home["place_label"], home["scene"]["others"], home["stay"]) == ("rancho", "Rancho", [], None)
    places = {p["key"]: p for p in home["places"]}
    assert list(places) == list(pet.PLACES) and places["rancho"]["here"] and not places["praca"]["here"]
    assert places["praca"]["pets"] == 1 and places["vulcao"] == places["vulcao"] | {"pets": 0, "element": "Brasa"}  # a amiga é privada
    with pytest.raises(ValueError, match="já está lá"):
        pet.act(con, boss.id, "ir", "rancho", now=T0 + 60)
    with pytest.raises(ValueError, match="não existe"):
        pet.act(con, boss.id, "ir", "lua", now=T0 + 60)
    # na praça ele encontra o bichinho da terceira (perfil público); o da amiga, de perfil privado, não aparece
    out = pet.act(con, boss.id, "ir", "praca", now=T0 + 60)
    assert (out["pose"], out["text"]) == ("walk", "Bolota foi para a praça.") and state_of(con, mine)["energy"] >= 80  # ir não cansa (ele até descansou um minuto)
    scene = pet.view(con, boss.id, boss, now=T0 + 120)["pet"]["scene"]
    assert (scene["place"], scene["label"], [p["name"] for p in scene["others"]]) == ("praca", "Praça", ["Trovão"])
    met = scene["others"][0]
    assert met["owner"]["handle"] == "outra" and met["can_cheer"] and met["can_fight"] and not met["following"]
    assert set(met["sprite"]["frames"]) == {"idle", "blink", "walk", "sleep", "happy", "attack", "angry"} and "seed" not in met and "needs" not in met
    # a terceira, na praça, vê o do dono; e quem visita o perfil dela vê a mesma cena (menos o próprio bichinho)
    assert [p["name"] for p in pet.view(con, third.id, third, now=T0 + 120)["pet"]["scene"]["others"]] == ["Bolota"]
    assert pet.view(con, third.id, boss, now=T0 + 120)["pet"]["scene"]["others"] == []
    # a lista dos outros diz onde cada um está, de qualquer lugar
    assert [(p["name"], p["place_label"]) for p in pet.ranch(con, boss, now=T0 + 120)] == [("Trovão", "Praça")]
    pet.act(con, boss.id, "ir", "rancho", now=T0 + 180)
    assert pet.view(con, boss.id, boss, now=T0 + 200)["pet"]["scene"]["others"] == []
    assert [p["name"] for p in pet.ranch(con, boss, now=T0 + 200)] == ["Trovão"]
    # quem segue a amiga (pedido aceito) passa a vê-la, na frente
    assert follows.follow(con, boss, auth.get_user(con, friend.id)) == "pending"
    follows.accept(con, friend, boss.id)
    assert [p["name"] for p in pet.ranch(con, boss, now=T0 + 300)] == ["Pipoca", "Trovão"]
    assert pet.view(con, boss.id, boss, now=T0 + 300)["pet"]["places"][1]["pets"] == 2
    # na praça a alegria cai mais devagar; ir de um lugar a outro não gasta energia (nem pede); quem morreu some dos lugares
    assert state_of(con, hers)["place"] == "praca" and row_of(con, hers)["place"] == "praca"
    away = pet.view(con, third.id, third, now=T0 + DAY)["pet"]["needs"]["joy"]
    assert away > pet.view(con, boss.id, boss, now=T0 + DAY)["pet"]["needs"]["joy"]
    patch_state(con, mine, energy=3.0, at=T0 + 300)
    pet.act(con, boss.id, "ir", "bosque", now=T0 + 301)
    assert row_of(con, mine)["place"] == "bosque" and round(state_of(con, mine)["energy"]) == 3
    assert pet.ranch(con, boss, now=T0 + 20 * DAY) == [] and theirs


def test_who_shares_the_place_sees_the_care_animation_of_the_other_pet(settings, people):
    """O dono, 11/12/2026: "a ideia é todos verem o mais próximo possível do que o outro está vendo"."""
    con, boss, friend, third = people
    pet.hatch(con, boss.id, None, "Bolota", now=T0)
    pet.hatch(con, third.id, None, "Trovão", now=T0)
    for uid in (boss.id, third.id):
        pet.act(con, uid, "ir", "praca", now=T0)
    assert pet.view(con, boss.id, boss, now=T0 + 10)["pet"]["scene"]["others"][0]["shown"] is None  # ir não é animação de cuidado
    ver = pet.scene_version("praca")
    out = pet.act(con, third.id, "carinho", next(iter(pet.PETTING)), now=T0 + 20)
    assert pet.scene_version("praca") == ver + 1  # quem escuta o ao-vivo na praça é avisado
    shown = pet.view(con, boss.id, boss, now=T0 + 21.5)["pet"]["scene"]["others"][0]["shown"]
    assert shown["fx"] == {k: out["fx"][k] for k in pet.SHOWN_KEYS if k in out["fx"]} and shown["ago"] == 1.5  # a mesma animação, do mesmo quadro
    assert pet.view(con, boss.id, boss, now=T0 + 20 + pet.SHOWN_FOR)["pet"]["scene"]["others"][0]["shown"] is None  # e passa


def test_training_happens_at_the_training_ground_where_friends_make_it_pay_more(settings, people):
    con, boss, friend, third = people
    mine = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    theirs = pet.hatch(con, third.id, None, "Trovão", now=T0)
    hers = pet.hatch(con, friend.id, None, "Pipoca", now=T0)
    for pid in (mine, theirs, hers):
        patch_state(con, pid, **WELL)
    # o campo é um lugar como os outros, mas sem defesa nem chefão de evento
    assert "campo" in pet.PLACES and "campo" not in petdefense.places() and "campo" not in petdefense.OF
    assert all(b["place"] != "campo" for b in (petdefense.boss_at(T0 + k * 3600) for k in range(400)) if b)
    pet.act(con, boss.id, "ir", "praca", now=T0)
    assert petdefense.load(con, boss.id, "praca")["since"] == T0
    # treinar NÃO leva mais ele ao campo (03/12/2026, o dono): ele treina onde está, e a defesa da praça segue
    start = pet.train(con, boss.id, "forca", now=T0 + 60)
    assert not start["went"] and not start["text"].startswith("Bolota foi para") and row_of(con, mine)["place"] == "praca"
    pet.act(con, boss.id, "ir", "campo", now=T0 + 61)  # o campo é por escolha: lá a defesa da praça para
    assert row_of(con, mine)["place"] == "campo"
    assert petdefense.load(con, boss.id, "praca")["since"] is None and petdefense.view(con, boss, T0 + 120)["defense"] is None
    alone = pet.train_finish(con, boss.id, start["game"]["token"], .9, now=T0 + 120)
    assert alone["together"] == [] and "junto" not in alone["text"] and alone["fx"] == {"kind": "treino", "done": True, "stat": "forca"}
    # com a terceira acordada no campo (perfil público), o treino rende mais; a amiga, de perfil privado, não conta
    pet.act(con, third.id, "ir", "campo", now=T0 + 130)
    pet.act(con, friend.id, "ir", "campo", now=T0 + 130)
    patch_state(con, mine, energy=100.0, food=90.0)
    again = pet.train(con, boss.id, "forca", now=T0 + 200)
    assert not again["went"]
    with_friend = pet.train_finish(con, boss.id, again["game"]["token"], .9, now=T0 + 260)
    assert with_friend["together"] == ["Trovão"] and "Treinou junto de Trovão: +10%." in with_friend["text"]
    patch_state(con, theirs, sleep_until=T0 + DAY, energy=10.0)  # dormindo, não treina junto
    patch_state(con, mine, energy=100.0, food=90.0)
    third_try = pet.train(con, boss.id, "forca", now=T0 + 300)
    assert pet.train_finish(con, boss.id, third_try["game"]["token"], .9, now=T0 + 360)["together"] == []
    # parado no campo, ele repete sozinho o último treino: um a cada três horas, até quatro por visita
    before = state_of(con, mine)
    view = pet.view(con, boss.id, boss, now=T0 + 3 * HOUR + 400)["pet"]
    assert view["stay"]["drills"] == 1 and view["stay"]["stat"] == "Força" and view["train"]["here"]
    one = state_of(con, mine)
    assert one["stats"]["forca"] >= before["stats"]["forca"] + 1 and one["skill"]["forca"] > before["skill"]["forca"]
    later = pet.view(con, boss.id, boss, now=T0 + 2 * DAY)["pet"]
    assert later["stay"]["drills"] == pet.DRILLS  # o resto da visita não rende mais
    # à toa no campo, ele treina mais que no rancho
    here = pet.habits(row_of(con, mine), state_of(con, mine), T0 + 2 * DAY)["acts"]
    home = pet.habits(row_of(con, mine), state_of(con, mine) | {"place": "rancho"}, T0 + 2 * DAY)["acts"]
    assert here["treinar"] > home["treinar"] + 1


def test_the_form_a_stage_brings_comes_even_when_the_experience_rose_before_anyone_looked(settings, people):
    con, boss, friend, third = people
    mine = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    patch_state(con, mine, **WELL, xp=pet.STAGES[1][2] + 1, level=pet.STAGE_LEVELS[1] - 1)  # virou jovem sem ninguém ver (o treino no campo, a expedição)
    view = pet.view(con, boss.id, boss, now=T0 + 60)["pet"]
    assert view["stage"] == "jovem" and view["form"] in pet.STATS and state_of(con, mine)["level"] == pet.STAGE_LEVELS[1]
    assert any("ganhou a forma" in line for line in diary(con, mine, "grow"))


def test_the_capsule_machine_gives_ranch_items_that_work_while_the_pet_is_home(settings, people, monkeypatch):
    from cardline import petranch
    con, boss, friend, third = people
    mine = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    patch_state(con, mine, **WELL, coins=petranch.PRICE * 20)
    # todo item molda uma ligação que a rede tem, e o texto de cada nível diz o número
    assert all(set(i.get("mold", {})) <= petbrain.MOLDABLE for i in petranch.ITEMS.values())
    assert "24%" in petranch.describe("cama", 3) and "6" in petranch.describe("forno", 3)
    ranch = pet.view(con, boss.id, boss, now=T0)["pet"]["ranch"]
    assert (ranch["capsules"], ranch["room"], ranch["found"], len(ranch["slots"])) == (1, petranch.SLOTS, 0, petranch.SLOTS)  # a primeira é de presente
    # a cápsula grátis, depois as de moedas; o repetido sobe de nível e, no máximo, vira moedas
    monkeypatch.setattr(petranch, "roll", lambda rng, have: "cama")
    got = pet.act(con, boss.id, "rancho", "capsula", now=T0 + 10)
    assert got["capsule"]["key"] == "cama" and got["capsule"]["new"] and got["text"] == "Saiu da cápsula: Cama de palha (comum)."
    with pytest.raises(ValueError, match="cápsula grátis"):
        pet.act(con, boss.id, "rancho", "capsula", now=T0 + 11)
    coins = state_of(con, mine)["coins"]
    again = pet.act(con, boss.id, "rancho", "girar", now=T0 + 12)
    assert state_of(con, mine)["coins"] == coins - petranch.PRICE and again["capsule"]["up"] and again["capsule"]["level"] == 2
    pet.act(con, boss.id, "rancho", "girar", now=T0 + 13)
    assert pet.act(con, boss.id, "rancho", "girar", now=T0 + 14)["capsule"]["level"] == 3  # quatro cópias: ★★★
    coins = state_of(con, mine)["coins"]
    full = pet.act(con, boss.id, "rancho", "girar", now=T0 + 15)
    assert full["capsule"]["max"] and state_of(con, mine)["coins"] == coins - petranch.PRICE + petranch.REFUND["comum"]
    assert "virou" in diary(con, mine, "decor")[-1]
    # guardada, a cama não faz nada; posta, a energia volta mais depressa com ele em casa (e só em casa)
    rest = lambda st, place="rancho": pet.advance(json.loads(json.dumps(st)) | {"energy": 20.0, "at": T0 + 100, "place": place, "sleep_until": 0.0},  # noqa: E731
                                                  T0 + 100 + 4 * HOUR)["energy"]
    plain = rest(state_of(con, mine))
    assert pet.act(con, boss.id, "rancho", "por:1:cama", now=T0 + 20)["text"] == "Cama de palha está no rancho."
    st = state_of(con, mine)
    assert st["home"] == [["cama", 3]] and rest(st) > plain and rest(st, "praca") < rest(st)
    # quatro lugares; o quinto abre com seis itens diferentes. Pôr no lugar ocupado guarda o que estava lá
    with pytest.raises(ValueError, match="4 lugares"):
        pet.act(con, boss.id, "rancho", "por:5:cama", now=T0 + 21)
    for key in ("forno", "braseiro", "musica", "boneco", "observatorio"):
        monkeypatch.setattr(petranch, "roll", lambda rng, have, k=key: k)
        pet.act(con, boss.id, "rancho", "girar", now=T0 + 22)
    ranch = pet.view(con, boss.id, boss, now=T0 + 23)["pet"]["ranch"]
    assert ranch["found"] == 6 and ranch["room"] == 5 and ranch["more_at"] == 12
    out = pet.act(con, boss.id, "rancho", "por:1:forno", now=T0 + 24)
    assert out["text"] == "Forninho está no rancho. Cama de palha foi guardado."
    for slot, key in ((2, "braseiro"), (3, "musica"), (4, "observatorio"), (5, "cama")):
        pet.act(con, boss.id, "rancho", f"por:{slot}:{key}", now=T0 + 25)
    view = pet.view(con, boss.id, boss, now=T0 + 26)["pet"]
    assert [d["key"] for d in view["scene"]["decor"]] == ["forno", "braseiro", "musica", "observatorio", "cama"]
    assert any("biscoito" in line for line in view["ranch"]["effects"]) and any("Brasa" in line for line in view["ranch"]["effects"])
    # um dia em casa: o forninho assa (um a cada 12 h), o braseiro puxa a Brasa, o observatório dá experiência e a caixa
    # de música molda a cabeça dele (o carinho acalma mais)
    before = state_of(con, mine)
    patch_state(con, mine, at=T0 + 30, home_t={})
    after = pet.advance(state_of(con, mine), T0 + 30 + DAY + 60)
    assert after["items"]["biscoito"] == before["items"].get("biscoito", 0) + 2
    assert after["aff"].get("brasa", 0) >= before["aff"].get("brasa", 0) + 6 and after["xp"] >= before["xp"] + 8
    assert after["learned"].get("carinho>calmo", 0) > before["learned"].get("carinho>calmo", 0)
    # longe de casa, nada disso acontece
    away = pet.advance(state_of(con, mine) | {"place": "praca"}, T0 + 30 + DAY + 60)
    assert away["items"].get("biscoito", 0) == before["items"].get("biscoito", 0) and away["xp"] == before["xp"]
    # guardar tira o item do rancho (e do que ele faz)
    assert pet.act(con, boss.id, "rancho", "guardar:1", now=T0 + 40)["text"] == "Forninho voltou a ser guardado."
    assert state_of(con, mine)["home"][0][0] == "braseiro"
    with pytest.raises(ValueError, match="vazio"):
        pet.act(con, boss.id, "rancho", "guardar:1", now=T0 + 41)
    # quem visita o perfil vê o rancho dele (os itens postos), mas não a máquina nem os guardados
    seen = pet.view(con, boss.id, third, now=T0 + 42)["pet"]
    assert [d["key"] for d in seen["scene"]["decor"]] == ["braseiro", "musica", "observatorio", "cama"] and "ranch" not in seen


def test_a_cheer_a_day_and_the_challenges_where_the_element_and_the_place_weigh(settings, people):
    con, boss, friend, third = people
    mine = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    hers = pet.hatch(con, friend.id, None, "Pipoca", now=T0)
    theirs = pet.hatch(con, third.id, None, "Trovão", now=T0)
    with pytest.raises(LookupError):  # a amiga é privada
        pet.cheer(con, boss, hers, now=T0)
    with pytest.raises(LookupError):
        pet.battle(con, boss, hers, now=T0)
    # um carinho por dia em cada um, com aviso para o dono; quem visita ganha uma moeda
    joy = state_of(con, theirs)["joy"]
    pet.cheer(con, boss, theirs, now=T0)
    assert state_of(con, theirs)["joy"] == joy + 6 and state_of(con, mine)["coins"] == pet.START_COINS + 1
    with pytest.raises(pet.Limit):
        pet.cheer(con, boss, theirs, now=T0 + HOUR)
    pet.cheer(con, boss, theirs, now=T0 + DAY)
    assert notes(con, third.id)[0] == "@dono fez carinho em Trovão."
    assert not pet.ranch(con, boss, now=T0 + DAY)[0]["can_cheer"]

    def element(pet_id, key):
        with con:
            con.execute("UPDATE pets SET element = ? WHERE id = ?", (key, pet_id))
        patch_state(con, pet_id, aff={key: 20.0})

    # a Maré apaga a Brasa: quem desafia bate mais forte, e o outro, mais fraco
    element(mine, "mare")
    element(theirs, "brasa")
    # forte de sobra: sem a rajada guardada (10/12/2026), com 60 ele derrubava o outro 7 vezes e caía uma, perto do fim, sem
    # tempo de voltar, e o último em pé era o outro
    patch_state(con, mine, stats={s: 200 for s in pet.STATS}, food=80.0, joy=80.0, energy=40.0, at=T0 + DAY)
    patch_state(con, theirs, food=80.0, joy=80.0, at=T0 + DAY)
    before = state_of(con, theirs)
    home = state_of(con, mine)["place"]
    battle_id = pet.battle(con, boss, theirs, now=T0 + DAY)
    fight = pet.battle_json(con, battle_id, boss)
    a, b = fight["fighters"][:2]
    rp = fight["replay"]
    assert fight["arena"] and fight["winner"] == "a" and fight["winners"] == [0] and fight["mine"] == 0 and rp["hp"][1] == 0
    # o desafio é a luta do ciclo da Arena só com os dois (07/12/2026): quem cai volta, a areia fecha e vence o último em pé
    assert "turns" not in fight and rp["downs"] and rp["downs"][-1][1] == 1 and rp["ups"]
    assert rp["time"] >= pet.ROUND_FIGHT and len(fight["fighters"]) == 2
    assert (fight["place"], fight["place_label"], state_of(con, mine)["place"]) == ("arena", "Arena", home)  # sem sair do lugar, como o treino
    assert (a["element_label"], b["element_label"]) == ("Maré", "Brasa")
    assert {s[2] for s in rp["stances"]} <= set(petarena.STANCES) and len(rp["tracks"]) == 2
    assert all(len({(k[1], k[2]) for k in track}) > 2 for track in rp["tracks"])  # os dois andam pela areia
    assert any(s[1] == 0 and s[2] == 1 and s[3] > 0 for s in rp["shots"])
    assert a["sprite"]["frames"]["walk"] and "seed" not in a and b["owner"]["handle"] == "outra"
    winner, loser = state_of(con, mine), state_of(con, theirs)
    assert (winner["trophies"], winner["wins"], winner["xp"]) == (1, 1, pet.XP["luta"])
    assert winner["energy"] >= 40  # a luta não gasta energia (18/11/2026): o limite é o das lutas do dia
    assert winner["coins"] == pet.START_COINS + 2 + 5
    assert (loser["losses"], loser["trophies"], loser["stats"], loser["health"], loser["coins"]) == (1, 0, before["stats"], before["health"], before["coins"])
    # os dois aprendem com a luta: a lição espera o sono no rascunho do dia (`petmind`) e firma quando ele dorme
    assert winner["mind"]["draft"]["n"] == loser["mind"]["draft"]["n"] == 1 and winner["mind"]["draft"]["links"]
    with pytest.raises(LookupError):  # a luta é das duas contas
        pet.battle_json(con, battle_id, friend)
    last = con.execute("SELECT text, link FROM notifications WHERE user_id = ? ORDER BY id DESC", (third.id,)).fetchone()
    assert last["link"] == f"#/inicio/bichinho?luta={battle_id}" and "desafiou Trovão" in last["text"]
    # três desafios por dia contra o mesmo bichinho; o quarto fica para amanhã
    for k in (1, 2):
        assert pet.ranch(con, boss, now=T0 + DAY + 60 * k)[0]["can_fight"]
        pet.battle(con, boss, theirs, now=T0 + DAY + 60 * k)
    with pytest.raises(pet.Limit, match="já lutaram 3 vezes hoje"):
        pet.battle(con, boss, theirs, now=T0 + DAY + 240)
    row = pet.ranch(con, boss, now=T0 + DAY + 240)[0]
    assert not row["can_fight"] and "já lutaram 3 vezes" in row["fight_block"]
    # a mesma luta sai igual de novo (a reprise não depende da sorte)
    again = pet.battle_json(con, battle_id, third)
    assert again["replay"] == fight["replay"] and again["mine"] == 1
    # quem desafia e perde sai machucado
    patch_state(con, theirs, place="vulcao", stats={s: 300 for s in pet.STATS}, food=80.0, joy=80.0, at=T0 + 2 * DAY, energy=90.0)
    patch_state(con, mine, stats={s: 10 for s in pet.STATS}, food=80.0, joy=80.0, energy=90.0, health=100.0, at=T0 + 2 * DAY)
    coins = (state_of(con, mine)["coins"], state_of(con, theirs)["coins"])
    was = (state_of(con, mine)["losses"], state_of(con, theirs)["trophies"], state_of(con, theirs)["wins"])
    lost = pet.battle_json(con, pet.battle(con, boss, theirs, now=T0 + 2 * DAY), boss)
    fell = [d[0] for d in lost["replay"]["downs"]]  # com a volta da Arena, sozinho na areia ninguém decide contra ninguém
    for who in (0, 1):  # a guarda cansa: nunca dura mais que uma escolha da rede (fora quando alguém está caído)
        mine_ = [s for s in lost["replay"]["stances"] if s[1] == who]
        assert all(b[0] - a[0] <= petarena.DECIDE + .01 for a, b in zip(mine_, mine_[1:])
                   if a[2] == "defende" and not any(a[0] - .01 <= t <= b[0] for t in fell))
    assert (lost["winner"], lost["place_label"]) == ("b", "Arena")
    hurt, champion = state_of(con, mine), state_of(con, theirs)
    assert (hurt["health"], hurt["losses"], hurt["coins"]) == (94, was[0] + 1, coins[0] + 1)
    assert (champion["trophies"], champion["wins"], champion["coins"]) == (was[1] + 1, was[2] + 1, coins[1] + 2) and champion["health"] > 99  # quem é desafiado não se machuca
    # por que perdeu (17/11/2026): o treino do outro, com o que tentar
    assert lost["why"]["pet"] == mine and any("O treino" in t for t in lost["why"]["lines"]) and lost["why"]["tips"]
    # a revanche: o rival que venceu não gasta o desafio do dia, e a vitória vale o dobro na liga
    from cardline import petleague
    assert pet.revenge_open(state_of(con, mine), theirs) and pet.glance(con, boss, theirs, now=T0 + 2 * DAY + 30)["actions"]["revenge"]
    patch_state(con, mine, stats={s: 900 for s in pet.STATS}, energy=90.0, health=100.0)
    patch_state(con, theirs, stats={s: 10 for s in pet.STATS})
    left = pet.view(con, boss.id, boss, now=T0 + 2 * DAY + 60)["pet"]["battles_left"]
    rematch = pet.battle_json(con, pet.battle(con, boss, theirs, now=T0 + 2 * DAY + 60), boss)
    assert rematch["revenge"] and rematch["winner"] == "a" and rematch["why"]["pet"] == theirs
    assert pet.view(con, boss.id, boss, now=T0 + 2 * DAY + 90)["pet"]["battles_left"] == left  # não gastou o desafio do dia
    start, end = petleague.bounds(T0 + 2 * DAY + 60)
    with con:
        before_rev = con.execute("SELECT COUNT(*) FROM pet_battles WHERE a_user = ? AND winner = 'a' AND at >= ? AND at < ?"
                                 " AND json_extract(log, '$.revenge') IS NOT 1", (boss.id, pet._iso(start), pet._iso(end))).fetchone()[0]
    assert petleague.points(con, start, end, {boss.id})[boss.id]["points"] >= petleague.WIN * (before_rev + 2)
    assert not pet.revenge_open(state_of(con, mine), theirs)  # vingado: a revanche fecha
    # doente, ele não luta
    patch_state(con, mine, health=25.0, at=T0 + 3 * DAY, food=80.0, joy=80.0)
    with pytest.raises(pet.Limit, match="doente demais"):
        pet.battle(con, boss, theirs, now=T0 + 3 * DAY)
    assert petarena.edge({"element": "folha", "element2": "mare"}, {"element": "brasa"}) == pytest.approx(.98)  # o segundo elemento ajuda
    assert petarena.edge({"element": "mare"}, {"element": "brasa"}) > 1 > petarena.edge({"element": "brasa"}, {"element": "mare"})


def test_touching_someone_elses_pet_shows_it_and_what_yours_can_do_with_it(settings, people):
    con, boss, friend, third = people
    mine = pet.hatch(con, boss.id, None, "Meu", now=T0)
    theirs = pet.hatch(con, third.id, None, "Dela", now=T0)
    hidden = pet.hatch(con, friend.id, None, "Privado", now=T0)
    for pid in (mine, theirs, hidden):
        patch_state(con, pid, **WELL)
        patch_state(con, pid, place="praca", energy=80.0, joy=50.0)
    patch_state(con, mine, items={"pimenta_dragao": 1, "biscoito": 2})
    # o que dá para ver dele: as barras, o nível, as forças, o equipamento e os talentos; e o que o seu pode fazer
    g = pet.glance(con, boss, theirs, now=T0 + 1)
    assert g["name"] == "Dela" and g["needs"]["joy"] == 50 and g["level"]["n"] >= 1 and len(g["stats"]) == 6
    assert [x["name"] for x in g["gear"]] == [petgear.name(petgear.worn(con, theirs))]  # o presente do primeiro item
    assert g["actions"] == {"cheer": True, "fight": g["actions"]["fight"], "fight_block": g["actions"]["fight_block"], "revenge": False, "play": True,
                            "play_block": None, "gift": True, "gift_block": None}
    assert {b["key"] for b in g["bag"]} == {"pimenta_dragao", "biscoito"} and g["me"] == "Meu" and g["combo"]
    with pytest.raises(LookupError):  # o perfil privado de quem ele não segue não existe para ele
        pet.glance(con, boss, hidden, now=T0 + 1)
    # brincar junto: os dois se alegram, o seu cansa um pouco e ganha a experiência; uma vez por dia em cada par
    out = pet.play_with(con, boss, theirs, now=T0 + 2)
    assert "brincaram juntos" in out["text"]
    a, b = state_of(con, mine), state_of(con, theirs)
    assert b["joy"] == pytest.approx(50 + pet.PLAY_JOY_THEIRS, abs=.5) and a["joy"] == pytest.approx(50 + pet.PLAY_JOY, abs=.5)
    assert a["energy"] == pytest.approx(80 - pet.PLAY_ENERGY, abs=.5) and a["xp"] == pet.XP["brincar"]
    assert "brincou com Dela" in diary(con, mine, "playdate")[0] and diary(con, theirs, "playdate")
    with pytest.raises(pet.Limit, match="já brincaram hoje"):
        pet.play_with(con, boss, theirs, now=T0 + 3)
    assert pet.glance(con, boss, theirs, now=T0 + 3)["actions"]["play_block"].endswith("Amanhã tem mais.")
    # só brinca junto quem está no mesmo lugar
    patch_state(con, theirs, place="praia")
    assert "mesmo lugar" in pet.glance(con, boss, theirs, now=T0 + DAY)["actions"]["play_block"]
    # o presente: ele come na hora, um por dia; o dono dele é avisado
    patch_state(con, theirs, food=100)
    with pytest.raises(ValueError, match="barriga cheia"):
        pet.gift(con, boss, theirs, "pimenta_dragao", now=T0 + 4)
    assert state_of(con, mine)["items"]["pimenta_dragao"] == 1
    patch_state(con, theirs, food=50)
    out = pet.gift(con, boss, theirs, "pimenta_dragao", now=T0 + 4)
    assert "pimenta-dragão" in out["text"] and out["fx"]["kind"] == "comer"
    assert state_of(con, mine)["items"]["pimenta_dragao"] == 0 and state_of(con, theirs)["items"].get("pimenta_dragao", 0) == 0
    with pytest.raises(pet.Limit, match="já deu um presente"):
        pet.gift(con, boss, theirs, "biscoito", now=T0 + 5)
    with pytest.raises(ValueError, match="não está na sacola"):
        pet.gift(con, boss, theirs, "nectar", now=T0 + DAY)
    # o cristal de memória não vai de presente, nem pela rota antiga: não aparece na ficha e não sai da conta
    with con:
        petgear.give(con, boss.id, "cristal", 3, "teste")
    assert "cristal" not in [x["key"] for x in pet.glance(con, boss, theirs, now=T0 + DAY)["bag"]]
    with pytest.raises(ValueError, match="não vai de presente"):
        pet.gift(con, boss, theirs, "cristal", now=T0 + DAY)
    assert petgear.mats(con, boss.id)["cristal"] == 3
    # dormindo, ele também recebe: a comida comum não interrompe o sono, o energético acorda
    patch_state(con, mine, items={"biscoito": 1, "acai": 1})
    # `at`: o estado é de agora; senão, nos dois dias de sono a energia encheria e ele acordaria antes do presente
    patch_state(con, theirs, food=50, energy=20, sleep_until=T0 + 2 * DAY + 4 * 3600, at=T0 + 2 * DAY)
    out = pet.gift(con, boss, theirs, "biscoito", now=T0 + 2 * DAY)
    assert "voltou a dormir" in out["text"] and state_of(con, theirs)["sleep_until"] > T0 + 2 * DAY
    patch_state(con, theirs, food=50, energy=20, sleep_until=T0 + 3 * DAY + 4 * 3600, at=T0 + 3 * DAY)
    out = pet.gift(con, boss, theirs, "acai", now=T0 + 3 * DAY)
    st = state_of(con, theirs)
    assert "acordou" in out["text"] and st["sleep_until"] == 0 and st["energy"] == 100
    patch_state(con, mine, items={"biscoito": 2})  # a sacola que as rotas, abaixo, usam
    assert con.execute("SELECT COUNT(*) FROM notifications WHERE user_id = ?", (third.id,)).fetchone()[0] >= 2
    # as rotas: ver, brincar e dar, com a tela dele de volta
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        assert client.get(f"/api/pet/{theirs}").json()["name"] == "Dela"
        assert client.get(f"/api/pet/{hidden}").status_code == 404
        patch_state(con, theirs, place="praca", food=50, sleep_until=0)
        r = client.post(f"/api/pet/{theirs}/play")
        assert r.status_code == 200 and r.json()["result"]["text"] and r.json()["actions"]["play"] is False
        token, _ = auth.new_token(con, boss.id, "Teste", "bichinho", 30)
        client.cookies.clear()
        headers = {"Authorization": f"Bearer {token}"}
        assert client.post(f"/api/pet/{theirs}/gift", json={"item": "biscoito"}, headers=headers).status_code == 200
        assert client.post(f"/api/pet/{theirs}/gift", json={"item": "biscoito"}, headers=headers).status_code == 429


def test_the_frontier_opens_with_the_level_with_its_own_monsters_and_a_stronger_defense(settings, people):
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, None, "Explorador", now=T0)
    patch_state(con, pet_id, **WELL, xp=pet.xp_for(11), level=11)
    # trancado até o nível: o mapa mostra o que vem, e ir antes explica quanto falta
    places = {x["key"]: x for x in pet.view(con, boss.id, boss, now=T0)["pet"]["places"]}
    assert places["pantano"]["locked"] and places["pantano"]["min"] == 12 and places["pantano"]["monsters"] == ["Sapo-saltador", "Vagalume"]
    assert places["pantano"]["boss"] == "Sapo-rei" and not places["praca"]["locked"]
    # o mapa mostra os bônus do conjunto do lugar (2, 4 e 6 peças), em palavras
    assert [b["need"] for b in places["pantano"]["set_bonus"]] == [2, 4, 6] and "área do poder" in places["pantano"]["set_bonus"][0]["text"]
    with pytest.raises(ValueError, match="abre no nível 12"):
        pet.act(con, boss.id, "ir", "pantano", now=T0 + 1)
    road = pet.view(con, boss.id, boss, now=T0 + 1)["pet"]["road"]
    assert road[0]["level"] == 12 and road[0]["items"][0]["label"] == "Abre o pântano"
    # no nível certo, abre; a primeira chegada é uma descoberta
    patch_state(con, pet_id, xp=pet.xp_for(12), level=12)
    out = pet.act(con, boss.id, "ir", "pantano", now=T0 + 2)
    assert "primeira vez" in out["text"] and state_of(con, pet_id)["found"] == ["pantano"] and "descobriu o pântano" in diary(con, pet_id, "found")[0]
    pet.act(con, boss.id, "ir", "praca", now=T0 + 3)
    assert "primeira vez" not in pet.act(con, boss.id, "ir", "pantano", now=T0 + 4)["text"]
    # os monstrinhos de lá, mais fortes que os do vale no mesmo nível, e o chefão de lá
    swamp, square = petdefense.roster("pantano", 5), petdefense.roster("praca", 5)
    assert {m["kind"] for m in swamp} & {"sapo", "vagalume"} and max(m["hp"] for m in swamp) > max(m["hp"] for m in square)
    assert {m["kind"] for m in petdefense.roster("pantano", 10) if m.get("boss")} == {"saporei"}
    assert [b["key"] for b in petdefense.bestiary(5, "pantano") if not b.get("mod") and not b.get("boss")] == ["sapo", "vagalume"]
    # o chefão de evento também visita a fronteira (desde 02/12/2026; a visita abre o lugar a quem ainda não chegou lá)
    assert {(petdefense.boss_at(T0 + n * petdefense.BOSS_EVERY + petdefense.BOSS_DELAY + 1) or {}).get("place") for n in range(200)} >= set(petdefense.REGIONS)
    # o passeio por conta própria não vai aonde ainda não abriu
    assert pet.locked_for({"xp": pet.xp_for(59)}, "abismo") and not pet.locked_for({"xp": pet.xp_for(60)}, "abismo")


def test_the_event_boss_draw_goes_through_every_boss_without_repeating_the_last_ones():
    """O sorteio do chefão de evento (o dono, 30/11/2026: "quase só aparecem os mesmos"): cada ciclo passa por todos os
    chefões uma vez (o vale e a fronteira, nunca o Forte), e o mesmo não volta nos três trechos seguintes, nem na emenda
    entre ciclos nem na troca com o sorteio solto de antes."""
    pool = petdefense.event_places()
    assert set(pool) == set(petdefense.BOSSES) and "forte" not in pool and set(petdefense.REGIONS) <= set(pool)
    first = petdefense.DRAW_FROM
    seq = [petdefense.event_place(s) for s in range(first - 50, first + 40 * len(pool))]
    assert all(seq[i] not in seq[max(0, i - 3):i] for i in range(50 - 3 + 3, len(seq)))  # da troca em diante
    for k in range(40):  # cada ciclo, todos uma vez
        assert sorted(seq[50 + k * len(pool):50 + (k + 1) * len(pool)]) == sorted(pool)
    # antes da troca, o sorteio de sempre (as visitas que já passaram não mudam de lugar)
    assert all(petdefense.event_place(s) == petdefense._loose(s) and petdefense._loose(s) not in petdefense.REGIONS for s in range(first - 50, first))
    # em milhares de trechos, a mesma fatia para cada um e nunca mais de um por dia
    many = Counter(petdefense.event_place(s) for s in range(first, first + 1000 * len(pool)))
    assert set(many.values()) == {1000}
    # é uma função do tempo: o mesmo trecho dá o mesmo lugar, com o cache ou sem ele
    probe = [petdefense.event_place(first + s) for s in (5, 500, 50_000)]
    petdefense._cycle.cache_clear()
    assert probe == [petdefense.event_place(first + s) for s in (5, 500, 50_000)]


def test_the_event_boss_opens_the_frontier_while_it_is_there_and_the_pet_comes_back(settings, people, monkeypatch):
    """Quem ainda não tem o nível vai à fronteira só na visita do chefão de evento (o evento já iguala as forças) e volta
    sozinho para onde estava quando ele vai embora, sem a experiência da descoberta."""
    con, user, *_ = people
    pet_id = pet.hatch(con, user.id, None, "Novato", now=T0)
    patch_state(con, pet_id, **WELL, xp=pet.xp_for(5), level=5, place="vulcao")
    fixed = {"slot": 9, "place": "abismo", "start": T0, "end": T0 + 3 * HOUR, **petdefense.BOSSES["abismo"]}
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: fixed if T0 <= ts < T0 + 3 * HOUR else None)
    places = {x["key"]: x for x in pet.view(con, user.id, user, now=T0 + 60)["pet"]["places"]}
    assert not places["abismo"]["locked"] and places["abismo"]["visit"] and places["geleira"]["locked"] and not places["geleira"]["visit"]
    with pytest.raises(ValueError, match="abre no nível"):
        pet.act(con, user.id, "ir", "geleira", now=T0 + 60)  # sem o chefão lá, a fronteira segue trancada
    xp = state_of(con, pet_id)["xp"]
    out = pet.act(con, user.id, "ir", "abismo", now=T0 + 60)
    st = state_of(con, pet_id)
    assert st["place"] == "abismo" and "volta para o vulcão" in out["text"] and "abismo" not in st.get("found", []) and st["xp"] == xp
    # enquanto o chefão está lá, ele fica
    assert pet.view(con, user.id, user, now=T0 + HOUR)["pet"]["place"] == "abismo"
    # o chefão foi embora: ele volta para o Vulcão, e a fronteira tranca de novo
    seen = pet.view(con, user.id, user, now=T0 + 4 * HOUR)["pet"]
    assert seen["place"] == "vulcao" and "visit" not in state_of(con, pet_id)
    assert "abre no nível 60" in diary(con, pet_id, "call")[0]
    assert {x["key"]: x for x in seen["places"]}["abismo"]["locked"]
    # quem já tem o nível vai como sempre, com a descoberta
    patch_state(con, pet_id, xp=pet.xp_for(60), level=60)
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)
    assert "primeira vez" in pet.act(con, user.id, "ir", "abismo", now=T0 + 5 * HOUR)["text"]


def test_the_routes_let_the_owner_care_and_everyone_else_only_look(settings, people):
    con, boss, friend, third = people
    run_id = done_run(settings, con, boss.id, RUBY)
    with TestClient(create_app(settings)) as client:
        def as_(user):
            client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))

        as_(boss)
        empty = client.get("/api/pet").json()
        assert empty["pet"] is None and empty["mine"] and [d["run_id"] for d in empty["discs"]] == [run_id]
        # o ovo de cada pipeline e o do rancho já vêm com o desenho (dois quadros) e um nome sugerido
        assert all(len(e["egg"]["frames"]) == 2 and e["suggest"] for e in empty["discs"])
        assert len(empty["egg"]["frames"]) == 2 and empty["egg"]["suggest"] and empty["name_max"] == 16
        assert client.post("/api/pet", json={"name": "", "run_id": run_id}).status_code == 400
        born = client.post("/api/pet", json={"name": "Faísca", "run_id": run_id})
        assert born.status_code == 201 and born.json()["pet"]["element_label"] == "Brasa"
        fed = client.post("/api/pet/act", json={"action": "comer", "arg": "racao"}).json()
        assert fed["result"]["pose"] == "eat" and fed["pet"]["needs"]["food"] == 100
        full = client.post("/api/pet/act", json={"action": "comer", "arg": "racao"})
        assert full.status_code == 400 and "barriga cheia" in full.json()["detail"]
        assert client.get("/api/pet/defense").json()["defense"] is None  # no rancho não tem
        went = client.post("/api/pet/act", json={"action": "ir", "arg": "praca"}).json()
        assert went["pet"]["place"] == "praca" and "praça" in went["result"]["text"]
        defense = client.get("/api/pet/defense")
        assert defense.json()["defense"]["level"] == 1 and "no-store" in defense.headers["cache-control"]
        assert client.patch("/api/pet", json={"name": "Fagulha"}).json()["pet"]["name"] == "Fagulha"
        assert "no-store" in client.get("/api/pet").headers["cache-control"]  # muda por conta: nunca em cache
        pet_id = born.json()["pet"]["id"]
        # o treino: a rota começa o mini jogo, e a outra recebe a nota
        patch_state(con, pet_id, **WELL)
        start = client.post("/api/pet/train", json={"stat": "forca"}).json()
        assert start["result"]["did"] == "obedece" and start["result"]["game"]["key"] == "quebra" and start["pet"]["last"] is None
        assert start["pet"]["place"] != "campo" and not start["result"]["went"]  # ele treina onde está
        assert not start["result"]["text"].startswith("Fagulha foi para") and not start["pet"]["train"]["here"]
        end = client.post("/api/pet/train/finish", json={"token": start["result"]["game"]["token"], "score": .9}).json()
        assert end["result"]["done"] and end["result"]["gain"] > 0 and end["pet"]["last"]["did"] == "obedece"
        assert end["pet"]["coins"] == start["pet"]["coins"] + end["result"]["coins"]
        twice = client.post("/api/pet/train/finish", json={"token": start["result"]["game"]["token"], "score": .9})
        assert twice.status_code == 400 and "já passou" in twice.json()["detail"]
        solo = client.post("/api/pet/train", json={"stat": "vida", "solo": True}).json()["result"]
        assert solo["did"] in ("obedece", "teima") and "game" not in solo
        assert client.post("/api/pet/train", json={"stat": "sorte"}).status_code == 400
        # a terceira vê o bichinho do dono (perfil público), sem o diário, as moedas nem a comida, e não cuida dele
        as_(third)
        theirs = {"X-Cardline-Owner": str(boss.id)}
        seen = client.get("/api/pet", headers=theirs).json()
        assert seen["pet"]["name"] == "Fagulha" and not seen["mine"] and "diary" not in seen
        assert not {"items", "coins", "cares", "places", "last", "stay", "train"} & set(seen["pet"]) and seen["pet"]["place_label"] == "Praça"
        assert seen["pet"]["can_cheer"] and not seen["pet"]["can_fight"]
        assert client.post("/api/pet/act", json={"action": "carinho"}, headers=theirs).status_code == 403
        assert client.post("/api/pet/train", json={"stat": "forca"}, headers=theirs).status_code == 403
        assert client.post("/api/pet/act", json={"action": "carinho"}).status_code == 404  # ela ainda não tem o dela
        assert client.post("/api/pet/train", json={"stat": "forca"}).status_code == 404
        assert client.post(f"/api/pet/{pet_id}/cheer").json() == {"ok": True}
        assert client.post(f"/api/pet/{pet_id}/cheer").status_code == 429
        assert client.post("/api/pet", json={"name": "Trovão"}).status_code == 201
        assert [(p["name"], p["place"]) for p in client.get("/api/pet/ranch").json()["pets"]] == [("Fagulha", "praca")]
        fight = client.post(f"/api/pet/{pet_id}/battle")  # a luta é na arena
        assert fight.status_code == 201 and fight.json()["winner"] in ("a", "b") and fight.json()["place"] == "arena"
        assert client.get(f"/api/pet/battles/{fight.json()['id']}").json()["replay"] == fight.json()["replay"]
        assert [client.post(f"/api/pet/{pet_id}/battle").status_code for _ in range(3)] == [201, 201, 429]  # três por dia com o mesmo
        # a amiga não vê a luta dos outros; e o bichinho dela, de perfil privado, não abre para ninguém
        as_(friend)
        assert client.get(f"/api/pet/battles/{fight.json()['id']}").status_code == 404
        client.post("/api/pet", json={"name": "Pipoca"})
        as_(third)
        assert client.get("/api/pet", headers={"X-Cardline-Owner": str(friend.id)}).status_code == 403
        hers = con.execute("SELECT id FROM pets WHERE user_id = ?", (friend.id,)).fetchone()[0]
        assert client.post(f"/api/pet/{hers}/cheer").status_code == 404
        # quem não entrou vê o bichinho do perfil público e mais nada
        client.cookies.clear()
        anon = client.get("/api/pet", headers=theirs).json()["pet"]
        assert anon["name"] == "Fagulha" and anon["scene"]["others"] == []
        assert client.get("/api/pet/ranch", headers=theirs).status_code == 401
        assert client.post(f"/api/pet/{pet_id}/cheer", headers=theirs).status_code == 401
        # aposentar leva para o salão, e a tela volta para o ovo
        as_(boss)
        retired = client.post("/api/pet/retire").json()
        assert retired["pet"] is None and [h["name"] for h in retired["hall"]] == ["Fagulha"]


def test_the_personality_shows_with_age_and_shapes_what_the_pet_does_when_idle(settings, people):
    seed = next(sd for sd in range(500) if petbrain.temperament(sd)["curioso"] > 1.35 and petbrain.temperament(sd)["dorminhoco"] < .9)
    young = pet._fresh(dict.fromkeys(pet.STATS, 40), T0, seed)
    traits = pet.personality(seed, young)
    assert traits["curioso"] > .6 and traits["dorminhoco"] == 0 and set(traits) == set(pet.PERSONAS)
    assert [t["key"] for t in pet.persona_view(seed, young)][0] in ("curioso", "teimoso", "valente", "carinhoso", "guloso", "sensivel")
    # a teimosia vem da criação: pouco respeito, mimo e arisco, e o que a rede aprendeu a favor de teimar
    assert pet.stubborn(young | {"respect": 10.0, "style": "selvagem"}) > pet.stubborn(young | {"respect": 90.0, "style": "disciplinado"})
    assert pet.stubborn(young | {"learned": {"foco>teima": 1.0}}) > pet.stubborn(young)
    # a personalidade age sozinha conforme ele cresce: nada no filhote, toda no adulto
    assert [pet.will(young | {"xp": stage[2]}) for stage in pet.STAGES[:3]] == [0.0, .5, 1.0]
    # à toa, o que ele faz vem do jeito dele: o de Maré vai para a água, o cansado cochila, o curioso explora
    row = {"seed": seed, "element": "mare", "user_id": 1, "id": 1, "name": "X"}
    sea, fire = pet.habits(row, young, T0)["acts"], pet.habits(row | {"element": "brasa"}, young, T0)["acts"]
    assert sea["agua"] > fire["agua"] and fire["aquecer"] > sea["aquecer"]
    assert pet.habits(row, young | {"energy": 5.0}, T0)["acts"]["cochilar"] > sea["cochilar"]
    assert sea["explorar"] > pet.habits(row | {"seed": 1}, young, T0)["acts"]["explorar"] or petbrain.temperament(1)["curioso"] > 1.35
    # a tela leva os hábitos de cada bichinho da cena e a personalidade na ficha
    con, boss, _, third = people
    mine = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    pet.hatch(con, third.id, None, "Trovão", now=T0)
    for uid in (boss.id, third.id):
        patch_state(con, pet.active(con, uid)["id"], **WELL)
        pet.act(con, uid, "ir", "praca", now=T0 + 1)
    view = pet.view(con, boss.id, boss, now=T0 + 2)["pet"]
    assert view["habits"]["acts"]["passear"] == 1.0 and "will" in view and isinstance(view["persona"], list)
    assert view["scene"]["others"][0]["habits"]["traits"].keys() == pet.PERSONAS.keys()
    assert row_of(con, mine)["name"] == "Bolota"


def test_the_sweep_moves_the_place_column_when_the_pet_wanders_off(settings, people, monkeypatch):
    """Quem sai sozinho na varredura (sem ninguém abrir a página) muda também a coluna `place`, que a lista de quem
    está em cada lugar lê. Antes ela ficava no lugar velho, e o bichinho aparecia junto do chefão sem lutar com ele."""
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    traits = dict.fromkeys(pet.PERSONAS, 0.0) | {"arisco": 1.0}
    monkeypatch.setattr(pet, "personality", lambda seed, state: dict(traits))
    patch_state(con, pet_id, **WELL)
    pet.act(con, boss.id, "ir", "gruta", now=T0 + 1)
    assert row_of(con, pet_id)["place"] == "gruta"
    for k in range(1, 6):
        patch_state(con, pet_id, xp=pet.STAGES[2][2], energy=100.0, food=95.0, joy=95.0, health=100.0, sleep_until=0.0)
        pet.sweep(con, T0 + 24 * k * HOUR)
        if diary(con, pet_id, "will"):
            break
    left = diary(con, pet_id, "will")[0]
    assert "saiu sozinho da gruta" in left
    assert row_of(con, pet_id)["place"] == state_of(con, pet_id)["place"] != "gruta"


def test_the_personality_acts_on_its_own_as_the_pet_grows(settings, people, monkeypatch):
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    traits = dict.fromkeys(pet.PERSONAS, 0.0)
    monkeypatch.setattr(pet, "personality", lambda seed, state: dict(traits))
    # o filhote ainda não faz nada sozinho, por mais curioso que seja
    traits.update(curioso=1.0, arisco=1.0)
    patch_state(con, pet_id, **WELL)
    pet.view(con, boss.id, boss, now=T0)
    pet.view(con, boss.id, boss, now=T0 + 20 * HOUR)
    assert row_of(con, pet_id)["place"] == "rancho" and not diary(con, pet_id, "will")
    # o adulto curioso sai sozinho de onde foi deixado, e o dono é avisado
    patch_state(con, pet_id, xp=pet.STAGES[2][2], energy=100.0, food=95.0, joy=95.0, sleep_until=0.0)
    for k in range(1, 4):
        pet.view(con, boss.id, boss, now=T0 + (20 + 24 * k) * HOUR)
        patch_state(con, pet_id, energy=100.0, food=95.0, joy=95.0, health=100.0)
        if diary(con, pet_id, "will"):
            break
    left = diary(con, pet_id, "will")[0]
    assert "saiu sozinho" in left and row_of(con, pet_id)["place"] != "rancho" and any("saiu sozinho" in n for n in notes(con, boss.id))
    # o guloso com fome come sozinho da sacola
    traits.update(curioso=0.0, arisco=0.0, guloso=1.0)
    t = T0 + 120 * HOUR
    patch_state(con, pet_id, food=10.0, items={"biscoito": 3, "pimenta": 2}, will_at=t, sleep_until=0.0)
    pet.view(con, boss.id, boss, now=t + 10 * HOUR)
    eaten = state_of(con, pet_id)["items"]
    assert any("comeu sozinho" in line for line in diary(con, pet_id, "will"))  # (a defesa de onde ele está também dá biscoito)
    # o teimoso crescido obedece, mas às vezes treina o que quer (a força em que tem mais talento)
    traits.update(guloso=0.0, teimoso=1.0)
    talent = pet.aptitude(row_of(con, pet_id)["seed"])
    swapped = None
    for k in range(30):
        patch_state(con, pet_id, **WELL, sleep_until=0.0, game=None, health=100.0)
        out = pet.train(con, boss.id, "vida" if max(talent, key=talent.get) != "vida" else "forca", now=t + 11 * HOUR + k * 60)
        if out.get("swap"):
            swapped = out
            break
    assert swapped and swapped["game"]["stat"] == swapped["swap"]["stat"] != swapped["swap"]["asked"] and "teimoso" in swapped["text"]
    # e às vezes empaca na hora de viajar
    balked = False
    for k in range(40):
        patch_state(con, pet_id, energy=100.0, sleep_until=0.0)
        dest = "praia" if row_of(con, pet_id)["place"] != "praia" else "bosque"
        out = pet.act(con, boss.id, "ir", dest, now=t + 12 * HOUR + k * 60)
        if "empacou" in out["text"]:
            balked = True
            break
    assert balked


def test_equipment_changes_the_outline_of_species_that_show_it():
    for body in petart.BODIES:
        for stage in ("filhote", "adulto"):
            bare = petart.sprite(5, "brasa", stage, poses=("idle",), body=body)["frames"]["idle"][0]
            for kind in petart.GEAR_KINDS:
                for shape in range(3):
                    looks = {}
                    for rarity in ("incomum", "raro", "epico", "lendario"):
                        item = {"kind": kind, "shape": shape, "rarity": rarity, "level": 1, "element": "mare", "seed": 0}
                        looks[rarity] = petart.sprite(5, "brasa", stage, poses=("idle",), body=body,
                                                      gear=pet._art(item))["frames"]["idle"][0]
                    if (body, "brasa") in petart.MODULAR_SPECIES:
                        assert all(frame == bare for frame in looks.values())
                        continue
                    gear_px = {r: sum(ch in "ghij" for row in f for ch in row) for r, f in looks.items()}  # as cores do equipamento
                    assert looks["incomum"] == bare  # o comum e o incomum não aparecem no corpo (ficam na Ficha e no baú)
                    assert gear_px["raro"] >= 2 and looks["raro"] != bare, (body, stage, kind, shape, gear_px)  # a marquinha
                    assert gear_px["epico"] >= 6 and gear_px["lendario"] >= 3, (body, stage, kind, shape, gear_px)  # dá para ver de longe
                    assert len({tuple(looks[r]) for r in ("raro", "epico", "lendario")}) == 3  # cada raridade tem o seu desenho
    # o épico e o lendário brilham na cena
    epic = {"kind": "elmo", "shape": 0, "rarity": "epico", "level": 1, "element": "raio", "seed": 0}
    assert petart.sprite(5, "brasa", "adulto", body="ave", poses=("idle",), gear=pet._art(epic))["aura"] == petgear.GEMS["raio"]
    assert petart.sprite(5, "brasa", "adulto", body="ave", poses=("idle",), gear=pet._art(epic | {"rarity": "raro"}))["aura"] is None


def test_the_rarity_the_quirks_and_the_story_show_on_the_body(settings, people, monkeypatch, tmp_path):
    con, boss, friend, _ = people
    frame = lambda **kw: petart.sprite(77, "mare", "adulto", poses=("idle",), body="bipede", **kw)["frames"]["idle"][0]  # noqa: E731
    count = lambda f, chars: sum(ch in chars for row in f for ch in row)  # noqa: E731
    # a raridade (19/11/2026): cada estrela muda o desenho, na cor dela: as marcas do incomum, a peça do corpo no raro,
    # a borda roxa e a coroa do elemento no épico, e o conjunto do lendário (a borda de ouro, a coroa, as costas, a cauda)
    looks = {r: frame(rarity=r) for r in petart.RARITY_TIER}
    area = lambda f: sum(ch != "." for row in f for ch in row)  # noqa: E731
    assert len({tuple(f) for f in looks.values()}) == 5
    assert petart.palette(77, "mare", rarity="epico")[20:22] != petart.palette(77, "mare", rarity="lendario")[20:22]
    assert count(looks["comum"], "lmz") == 0 < count(looks["incomum"], "lmz") < count(looks["raro"], "lmz") < count(looks["epico"], "lmz")
    assert area(looks["comum"]) == area(looks["incomum"]) < area(looks["raro"]) < area(looks["epico"])  # o raro em diante muda a forma
    assert count(looks["epico"], "z") > 10 and count(looks["lendario"], "z") > 10  # a borda da raridade
    assert count(looks["epico"], "d") < count(looks["raro"], "d")  # a pupila escura virou o brilho
    legends = [petart.sprite(n, "mare", "adulto", poses=("idle",), body="bipede", rarity="lendario")["frames"]["idle"][0] for n in range(77, 87)]
    assert len({tuple(f) for f in legends}) == 10 and len({petart.legend(n)["crown"] for n in range(77, 97)}) >= 4  # cada um é único
    sp = petart.sprite(77, "mare", "adulto", poses=("idle",), rarity="lendario")
    assert len(sp["palette"]) == petart.COLORS and sp["palette"][20] == petart.GLOWS["lendario"][0]
    # o jeito: cada um muda o desenho; os olhos de duas cores pintam uma pupila só
    plain = frame()
    for quirk in ({"patch": True}, {"tooth": True}, {"odd": True}):
        assert frame(quirks={"side": 0} | quirk) != plain, quirk
    eared = next(n for n in range(1, 500) if petart.traits(n)["ears"] in ("ponta", "longa"))  # a orelha caída pede orelha
    ears = lambda **kw: petart.sprite(eared, "mare", "adulto", poses=("idle",), body="bipede", **kw)["frames"]["idle"][0]  # noqa: E731
    assert ears(quirks={"side": 0, "droop": True}) != ears() != ears(quirks={"side": 1, "droop": True})
    assert count(frame(quirks={"side": 1, "odd": True}), "n") >= 1
    assert pet.roll_quirks(random.Random(3)) == pet.roll_quirks(random.Random(3))
    # a história: as cicatrizes, a barriga, o magrinho e a medalha
    assert pet.marks({"xp": pet.STAGES[1][2], "losses": 9, "fed": 80.0, "deeds": {"defense": 80}}) == {"scar": 2, "fat": True, "medal": "prata"}
    assert pet.marks({"xp": pet.STAGES[1][2], "losses": 0, "fed": 20.0, "deeds": {}}) == {"thin": True}
    assert pet.marks({"xp": 0, "losses": 0, "fed": 20.0}) == {}  # o filhote ainda não tem corpo de quem come pouco
    for story in ({"scar": 3}, {"fat": True}, {"thin": True}, {"medal": "ouro"}):
        assert frame(marks=story) != plain, story
    assert count(frame(marks={"medal": "ouro"}), "qrst") >= 4
    assert petart.sprite(77, "mare", "veterano", poses=("idle",), body="bipede")["frames"]["idle"][0] != plain
    # as cartas de origem: o tom da arte vai para o enfeite
    from PIL import Image
    art = tmp_path / "cartas" / "1"
    art.mkdir(parents=True)
    Image.new("RGB", (100, 140), (40, 90, 220)).save(art / "sap_1.jpg")
    monkeypatch.setattr(pet, "ART_DIR", tmp_path / "cartas")
    hue = pet._art_hue(art / "sap_1.jpg")
    assert 215 <= hue <= 235
    assert petart.palette(77, "mare", origin=(hue,))[7] != petart.palette(77, "mare")[7]
    # no nascimento: o jeito sorteado de verdade e a cor das cartas; a mesma espécie em contas diferentes
    monkeypatch.setattr(pet, "origin_hues", lambda con, ids: [hue])
    a = pet.derive(con, boss.id, done_run(settings, con, boss.id, RUBY), ["sap_1"], "Um", now=T0)
    b = pet.derive(con, friend.id, done_run(settings, con, friend.id, RUBY, name="b.mp4"), ["sap_1"], "Dois", now=T0)
    sa, sb = state_of(con, a["pet"]), state_of(con, b["pet"])
    assert row_of(con, a["pet"])["seed"] == row_of(con, b["pet"])["seed"] and sa["origin"] == [hue] and "side" in sa["quirks"]
    # quem veio antes ganha o jeito uma vez (sempre o mesmo) e a medalha do recorde da defesa
    old = a["pet"]
    raw = state_of(con, old)
    for key in ("quirks", "origin", "deeds", "fed"):
        raw.pop(key, None)
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(raw), old))
        con.execute("INSERT INTO pet_defense(user_id, place, level, best, since, state, updated_at) VALUES (?, 'praca', 31, 30, NULL, '{}', '')", (boss.id,))
    # sem cartas do gacha, a cor vem da carta mais marcante da pipeline que tem imagem (a promo sem imagem passa a vez)
    monkeypatch.setattr(pet, "origin_hues", lambda con, ids: [] if ids == ["ruby_3"] else [111.0] if ids else [])
    with con:
        con.execute("UPDATE pets SET run_id = ? WHERE id = ?", (done_run(settings, con, boss.id, [("ruby_3", 25.0), ("ruby_1", .2)], name="c.mp4"), old))
    assert pet._origin(con, row_of(con, old), {"cards": []}) == [111.0]
    monkeypatch.setattr(pet, "origin_hues", lambda con, ids: [hue] if ids else [])
    first = pet._stored(row_of(con, old), T0)["quirks"]
    assert pet._stored(row_of(con, old), T0 + DAY)["quirks"] == first
    view = pet.view(con, boss.id, boss, now=T0 + 1)
    assert state_of(con, old)["deeds"] == {"defense": 30} and pet.marks(state_of(con, old)).get("medal") == "bronze"
    assert view["pet"]["sprite"]["rarity"] == state_of(con, old)["rarity"]
    # comer bem por dias deixa a barriga; a defesa guarda o recorde dele
    patch_state(con, old, fed=60.0, food=100.0, xp=60)
    for day in range(1, 6):
        patch_state(con, old, food=100.0)
        pet.view(con, boss.id, boss, now=T0 + day * DAY)
    assert state_of(con, old)["fed"] > 60.0


def test_each_pet_moves_to_its_own_rhythm(settings, people, monkeypatch):
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, done_run(settings, con, boss.id, RUBY), "Ritmo", now=T0)
    row, state = row_of(con, pet_id), state_of(con, pet_id)
    calm = dict.fromkeys(pet.PERSONAS, 0.0)
    slow = pet.rhythm(row, state, calm | {"dorminhoco": 1.0, "sereno": 1.0})
    fast = pet.rhythm(row, state, calm | {"arisco": 1.0, "curioso": 1.0})
    assert slow["blink"] > fast["blink"] and slow["breathe"] > fast["breathe"] and slow["pace"] < fast["pace"]
    assert fast["hop"] >= slow["hop"] and pet.rhythm(row, state, calm) == pet.rhythm(row, state, calm)  # sempre o mesmo
    view = pet.view(con, boss.id, boss, now=T0)
    assert set(view["pet"]["habits"]["rhythm"]) == {"blink", "breathe", "pace", "hop"}


def test_the_shop_is_the_feira_its_stalls_and_the_smith_with_the_gear_of_the_day(settings, people, monkeypatch):
    con, boss, friend, _ = people
    pet_id = pet.hatch(con, boss.id, None, "Feirante", now=T0)
    patch_state(con, pet_id, coins=50_000, xp=pet.xp_for(12))
    _defense_record(con, boss.id, 10_000)  # a defesa longe: o teto do bichinho manda no ferreiro
    far = pet.market(con, boss.id, now=T0)
    assert not far["here"] and [s["key"] for s in far["stalls"]] == list(pet.STALLS)
    stall = {s["key"]: s for s in far["stalls"]}
    assert {i["key"] for i in stall["quitanda"]["items"]} >= {"biscoito", "iguaria"} and all(i["price"] for i in stall["boticario"]["items"])
    # o estoque do ferreiro é do dia (o mesmo o dia todo, outro amanhã), do teto do item (5 × o nível dele: o 12 dá 60), e o lendário não se vende
    assert far["smith"] == pet.market(con, boss.id, now=T0 + 60)["smith"] and len(far["smith"]) == petgear.STOCK
    assert all(i["set"]["key"] in petgear.SETS for i in far["smith"])
    assert all(.85 * petgear.CAP_K * 12 - 1 <= i["level"] <= petgear.CAP_K * 12 for i in far["smith"])  # perto do teto do nível 12 (nada vestido)
    assert all(i["upgrade"] for i in far["smith"])  # o lugar vazio (ou o item do começo) ganha a seta
    days = [i for d in range(30) for i in petgear.stock(boss.id, f"2027-01-{d + 1:02d}", 20)]
    assert len({(i["kind"], i["level"]) for i in days}) > 20 and not any(i["rarity"] == "lendario" for i in days)
    with pytest.raises(ValueError, match="A loja fica na Feira"):
        pet.act(con, boss.id, "ferreiro", "0", now=T0 + 1)
    pet.act(con, boss.id, "ir", "feira", now=T0 + 2)
    here = pet.market(con, boss.id, now=T0 + 3)
    assert here["here"] and pet.view(con, boss.id, boss, now=T0 + 3)["pet"]["market"]["here"]
    offer = here["smith"][1]
    chest = len(petgear.items(con, boss.id))
    out = pet.act(con, boss.id, "ferreiro", "1", now=T0 + 4)
    assert offer["name"] in out["text"] and state_of(con, pet_id)["coins"] == 50_000 - offer["price"]
    assert len(petgear.items(con, boss.id)) == chest + 1 and petgear.items(con, boss.id)[-1]["source"] == "ferreiro"
    assert pet.chest(con, boss.id, now=T0 + 5)["items"][-1]["set"] == offer["set"]
    assert pet.market(con, boss.id, now=T0 + 5)["smith"][1]["sold"]
    with pytest.raises(ValueError, match="já foi vendido"):
        pet.act(con, boss.id, "ferreiro", "1", now=T0 + 6)
    with pytest.raises(ValueError, match="não está na barraca"):
        pet.act(con, boss.id, "ferreiro", "9", now=T0 + 6)
    patch_state(con, pet_id, coins=0)
    with pytest.raises(ValueError, match="Faltam moedas"):
        pet.act(con, boss.id, "ferreiro", "2", now=T0 + 7)
    # a feira é de quem entrou: a rota existe só com o bichinho
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        assert client.get("/api/pet/feira").json()["stalls"][0]["key"] == "quitanda"
        client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
        assert client.get("/api/pet/feira").status_code == 404


def test_the_look_is_bought_with_coins_stays_with_the_account_and_shows_on_the_body(settings, people):
    from cardline import petlook
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, None, "Estiloso", now=T0)
    patch_state(con, pet_id, coins=400)
    with pytest.raises(ValueError, match="A loja fica na Feira"):
        pet.act(con, boss.id, "estilo", "comprar:estrelas", now=T0)
    patch_state(con, pet_id, place="feira")
    out = pet.act(con, boss.id, "estilo", "comprar:estrelas", now=T0)
    state = state_of(con, pet_id)
    assert state["coins"] == 400 - petlook.LOOKS["estrelas"]["price"] and state["look"] == {"rastro": "estrelas"} and "Comprado" in out["text"]
    with pytest.raises(ValueError, match="já tem"):
        pet.act(con, boss.id, "estilo", "comprar:estrelas", now=T0 + 1)
    with pytest.raises(ValueError, match="Faltam moedas"):
        pet.act(con, boss.id, "estilo", "comprar:arco_iris", now=T0 + 2)
    with pytest.raises(ValueError, match="Compre antes"):
        pet.act(con, boss.id, "estilo", "usar:bolhas", now=T0 + 3)
    with pytest.raises(ValueError, match="não existe"):  # a tinta e o chapéu saíram do ateliê (03/12/2026)
        pet.act(con, boss.id, "estilo", "comprar:cartola", now=T0 + 3)
    pet.act(con, boss.id, "estilo", "tirar:rastro", now=T0 + 5)
    assert pet.view(con, boss.id, boss, now=T0 + 6)["pet"]["sprite"]["trail"] is None
    pet.act(con, boss.id, "estilo", "usar:estrelas", now=T0 + 6)
    shop = pet.wardrobe(con, boss.id, now=T0 + 7)
    looks = {x["key"]: x for x in shop["looks"]}
    assert looks["estrelas"]["worn"] and not looks["bolhas"]["owned"] and {x["kind"] for x in shop["looks"]} == {"rastro", "aura"}
    assert pet.view(con, boss.id, boss, now=T0 + 10)["pet"]["sprite"]["trail"] == "estrelas"
    # o que a conta comprou fica para o próximo bichinho; a exclusiva não se vende
    assert petlook.owned(con, boss.id) == {"estrelas"}
    assert petlook.give(con, boss.id, "pegadas", T0) and not petlook.give(con, boss.id, "pegadas", T0)
    with pytest.raises(ValueError, match="não se vende"):
        pet.act(con, boss.id, "estilo", "comprar:rastro_chefao", now=T0 + 11)
    pet.forget(con, boss.id)
    assert petlook.owned(con, boss.id) == set()


def test_the_retired_paint_and_hat_come_back_five_times_once(settings, people):
    """A tinta e o chapéu saíram do ateliê (03/12/2026, o dono: "quem comprou devolve dinheiro*5 como compensação"): na
    leitura do dono, uma vez, o preço vezes cinco volta para o bichinho ativo, o corpo fica sem eles e chega o aviso. O
    chapéu que não se vendia sai sem moedas, e o rastro fica."""
    from cardline import petlook
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, None, "Vaidoso", now=T0)
    patch_state(con, pet_id, coins=100, look={"tinta": "tinta_ouro", "chapeu": "cartola", "rastro": "estrelas"})
    for key in ("tinta_ouro", "cartola", "coroa_chefao", "estrelas"):
        con.execute("INSERT INTO pet_looks(user_id, key, at) VALUES (?, ?, '2026-11-20T10:00:00')", (boss.id, key))
    con.commit()
    pet.view(con, boss.id, boss, now=T0 + 1)
    state = state_of(con, pet_id)
    assert state["coins"] == 100 + 5 * (500 + 260)
    assert state["look"] == {"rastro": "estrelas"} and petlook.owned(con, boss.id) == {"estrelas"}
    assert con.execute("SELECT COUNT(*) FROM notifications WHERE user_id = ? AND text LIKE '%3.800 moedas%'", (boss.id,)).fetchone()[0] == 1
    assert pet.view(con, boss.id, boss, now=T0 + 2)["pet"]["chest_cap"] == 60  # só uma vez; o botão do baú desenha o de 60
    assert state_of(con, pet_id)["coins"] == 100 + 3800
    assert petlook.sprite_args({"look": {"tinta": "tinta_noite", "chapeu": "cartola"}}) == {"trail": None}


def test_gear_power_grows_with_level_and_rarity_and_the_name_comes_from_the_parts():
    item = {"kind": "luvas", "shape": 2, "rarity": "comum", "level": 10, "element": "brasa", "seed": 3}
    assert petgear.name(item) == "Manoplas de couro da Brasa" and petgear.name(item | {"element": None}) == "Manoplas de couro"
    assert petgear.power(item | {"level": 20}) > petgear.power(item) and petgear.power(item | {"rarity": "raro"}) > petgear.power(item)
    assert petgear.power(item, "brasa") == pytest.approx(petgear.power(item) * petgear.MATCH ** petgear.WEIGHT)  # a pedra combina com o elemento
    # o item amplia o treino (17/11/2026): a porcentagem pela raridade, não pelo nível; o refino soma um pouco
    assert petgear.pct(item) == {"forca": petgear.PCT["comum"]} and petgear.pct(item | {"level": 900}) == petgear.pct(item)
    assert petgear.pct(item | {"rarity": "epico"})["forca"] > petgear.pct(item | {"rarity": "raro"})["forca"] > petgear.pct(item)["forca"]
    assert petgear.pct(item | {"refine": 4})["forca"] > petgear.pct(item)["forca"]
    assert petgear.bonus(item, {"forca": 200}) == {"forca": 20}
    assert len(petgear.pct(item | {"rarity": "lendario"})) == 1 + petgear.RARITIES["lendario"]["extras"]
    assert petgear.scrap_value(item) > 0 and petgear.scrap_po(item | {"rarity": "lendario"}) > petgear.scrap_po(item)
    assert petgear.power(item | {"refine": 5}) == petgear.power(item) and petgear.name(item | {"refine": 5}).endswith(" +5")  # o refino não pesa no poder (05/12/2026)
    rolls = [petgear.roll_rarity(random.Random(n)) for n in range(4000)]
    assert rolls.count("comum") > rolls.count("incomum") > rolls.count("raro") > rolls.count("epico") > rolls.count("lendario") > 0
    assert "comum" not in {petgear.roll_rarity(random.Random(n), 1) for n in range(500)}  # com sorte (carta rara, chefão)


def test_the_equipment_shows_on_the_pet_adds_to_its_forces_and_stays_in_the_chest(settings, people, monkeypatch):
    con, boss, friend, third = people
    pet_id = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    chest = pet.chest(con, boss.id, now=T0)
    gift = chest["items"][0]  # o presente: o primeiro item da conta, comum, de nível 1 e já vestido
    assert len(chest["items"]) == 1 and chest["worn"] == [gift["id"]] and (gift["rarity"], gift["level"], gift["element"]) == ("comum", 1, None)
    assert "primeiro equipamento" in diary(con, pet_id, "gear")[0]
    view = pet.view(con, boss.id, boss, now=T0)["pet"]
    assert [g["id"] for g in view["gear"]] == [gift["id"]] and view["chest"] == 0 and len(view["loadout"]["slots"]) == 7  # os seis e a relíquia  # o vestido não ocupa lugar no baú
    # o item mostra a porcentagem (o comum, 10%), e a ficha, o que ela soma nas forças treinadas dele
    own = next(s for s in view["stats"] if s["key"] == gift["stat"])
    assert gift["bonus"][0]["value"] == 10 and own["bonus"] == round(own["value"] * .10) > 0
    seed, body = row_of(con, pet_id)["seed"], state_of(con, pet_id)["body"]
    plain = petart.sprite(seed, "neutro", "filhote", body=body)["frames"]
    item = lambda rarity: {"kind": gift["kind"], "shape": gift["shape"], "rarity": rarity, "level": 1, "element": None, "seed": 0}  # noqa: E731
    assert petart.sprite(seed, "neutro", "filhote", body=body, gear=pet._art(item("comum")))["frames"] == plain  # o comum não aparece no corpo
    # do raro em diante, aparece (19/11/2026: o equipamento pela raridade)
    assert petart.sprite(seed, "neutro", "filhote", body=body, gear=pet._art(item("epico")))["frames"] != plain
    # a pipeline pode trazer equipamento (aqui, sempre), do nível do tamanho dela
    monkeypatch.setattr(pet, "GEAR_FIND", 1.0)
    with con:
        con.execute("UPDATE pets SET born_at = '2020-01-01T00:00:00-03:00' WHERE id = ?", (pet_id,))
    run = done_run(settings, con, boss.id, [("ruby_1", .2), ("ruby_2", .3), ("sap_1", .1)])
    pet.view(con, boss.id, boss, now=T0)
    found = next(i for i in pet.chest(con, boss.id, now=T0)["items"] if i["source"] == f"pipeline:{run}")
    assert found["level"] == 2 and "No meio das cartas" in diary(con, pet_id, "run")[-1]
    # vestir, refinar (um + a mais, com pó e moedas) e desmontar (vira moedas e pó)
    pet.act(con, boss.id, "vestir", str(found["id"]), now=T0 + 1)
    worn = pet.chest(con, boss.id, now=T0 + 1)["worn"]  # o do mesmo tipo troca; o de outro tipo fica junto
    assert found["id"] in worn and (gift["id"] in worn) == (gift["kind"] != found["kind"])
    nxt = found["next"]
    assert (nxt["to"], nxt["chance"], nxt["risk"]) == (1, 1.0, "nada")
    patch_state(con, pet_id, coins=nxt["coins"])
    with pytest.raises(ValueError, match="Falta pó"):
        pet.act(con, boss.id, "forjar", str(found["id"]), now=T0 + 2)
    with con:
        petgear.give(con, boss.id, "po", nxt["po"])
    pet.act(con, boss.id, "forjar", str(found["id"]), now=T0 + 3)
    forged = next(i for i in pet.chest(con, boss.id, now=T0 + 3)["items"] if i["id"] == found["id"])
    assert forged["refine"] == 1 and forged["level"] == found["level"] and forged["power"] == found["power"] and state_of(con, pet_id)["coins"] == 0
    assert "virou" in pet.act(con, boss.id, "desmontar", str(gift["id"]), now=T0 + 4)["text"]
    assert state_of(con, pet_id)["coins"] == gift["scrap"] and pet.chest(con, boss.id, now=T0 + 4)["mats"]["po"] == gift["scrap_po"]
    pet.hatch(con, third.id, None, "Trovão", now=T0)
    with pytest.raises(LookupError):  # o item de outra conta não existe para ela
        pet.act(con, third.id, "vestir", str(found["id"]), now=T0 + 5)
    # na luta, as forças contam com o equipamento
    worn = petgear.worn(con, pet_id)
    kit = petdefense.kit(row_of(con, pet_id), state_of(con, pet_id), worn, T0 + 5, "arena")
    base = state_of(con, pet_id)["stats"]
    assert kit["stats"][found["stat"]] == base[found["stat"]] + petgear.bonus(worn, base)[found["stat"]]
    # morrer devolve o item ao baú, e o próximo bichinho veste (sem outro presente: a conta já tem baú)
    patch_state(con, pet_id, food=0.0, health=1.0)
    assert pet.view(con, boss.id, boss, now=T0 + 3 * DAY)["pet"] is None
    assert pet.chest(con, boss.id, now=T0 + 3 * DAY)["worn"] == []
    pet.hatch(con, boss.id, None, "Segundo", now=T0 + 3 * DAY)
    assert len(pet.chest(con, boss.id, now=T0 + 3 * DAY)["items"]) == 1
    pet.act(con, boss.id, "vestir", str(found["id"]), now=T0 + 3 * DAY)
    assert [g["id"] for g in pet.view(con, boss.id, boss, now=T0 + 3 * DAY)["pet"]["gear"]] == [found["id"]]

    # o baú cheio desmonta o pior comum que não está em uso para caber o novo (o vestido não ocupa lugar: 60 guardados + 1 vestido)
    rng = random.Random(9)
    with con:
        for _ in range(petgear.CHEST - 1):
            petgear.add(con, boss.id, petgear.make(rng, 1) | {"rarity": "comum"}, "teste", T0)
        new = petgear.add(con, boss.id, petgear.make(rng, 40) | {"rarity": "raro"}, "teste", T0)
    kept = pet.chest(con, boss.id, now=T0 + 3 * DAY)
    assert len(kept["items"]) == petgear.CHEST + 1 and petgear.stored(con, boss.id) == petgear.CHEST
    assert new in {i["id"] for i in kept["items"]} and kept["worn"] == [found["id"]]

def test_six_places_for_the_equipment_and_the_unique_effect_of_the_epic_and_the_legendary(settings, people):
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, None, "Vestido", now=T0)
    rng = random.Random(7)
    ids = {}
    with con:
        petgear.release(con, pet_id)
        for kind in petgear.KINDS:
            item = petgear.make(rng, 20) | {"kind": kind, "rarity": "raro"}
            ids[kind] = petgear.add(con, boss.id, item, "teste", T0)
        extra = petgear.add(con, boss.id, petgear.make(rng, 40) | {"kind": "luvas", "rarity": "lendario"}, "teste", T0)
    for kind in petgear.KINDS:
        pet.act(con, boss.id, "vestir", str(ids[kind]), now=T0 + 1)
    worn = petgear.worn(con, pet_id)
    assert [i["kind"] for i in worn] == list(petgear.KINDS)  # um de cada tipo, na ordem do corpo
    # o poder é o do mais forte, e cada um dos outros soma um pouco; as forças somam as de todos
    alone = petgear.power(petgear.best(worn))
    assert petgear.power(worn) > alone and petgear.power(worn[:1]) == pytest.approx(petgear.power(worn[0]))
    assert petgear.pct(worn)[petgear.KINDS["luvas"]["stat"]] >= petgear.pct(worn[4])[petgear.KINDS["luvas"]["stat"]]
    # vestir as luvas lendárias troca só as luvas; tirar um item devolve só ele
    pet.act(con, boss.id, "vestir", str(extra), now=T0 + 2)
    worn = petgear.worn(con, pet_id)
    assert extra in [i["id"] for i in worn] and ids["luvas"] not in [i["id"] for i in worn] and len(worn) == 6
    pet.act(con, boss.id, "tirar", str(ids["botas"]), now=T0 + 3)
    assert len(petgear.worn(con, pet_id)) == 5
    # o efeito único: só o épico e o lendário, sorteado pela semente, e ele muda a defesa
    legend = next(i for i in petgear.worn(con, pet_id) if i["id"] == extra)
    fx = petgear.effect(legend)
    assert petgear.EFFECTS[fx]["rarity"] == "lendario" and petgear.effect(worn[0]) is None
    assert next(g for g in pet.view(con, boss.id, boss, now=T0 + 4)["pet"]["gear"] if g["id"] == extra)["effect"]["key"] == fx
    from cardline import petdefense
    row, state = row_of(con, pet_id), state_of(con, pet_id)
    f = petdefense.fighter(row, state, petgear.worn(con, pet_id), T0 + 4, True, "praca")
    assert f"item:{fx}" in f["talents"]
    m = petpower.mods([], petgear.effect_mods(petgear.worn(con, pet_id)))
    assert any(m[k] != petpower.NO_MOD[k] for k in petgear.EFFECTS[fx]["mod"])
    # o desenho: todos os vestidos aparecem no corpo
    sprite = pet.view(con, boss.id, boss, now=T0 + 5)["pet"]["sprite"]
    one = petart.sprite(row["seed"], row["element"], "filhote", body=state["body"], gear=pet._art(petgear.worn(con, pet_id)[:1]))
    assert sprite["frames"]["idle"] != one["frames"]["idle"]


def test_the_levels_of_the_defense_never_end_and_grow_for_the_long_run():
    assert petdefense.hp_at(50) > 30 * petdefense.hp_at(1) and petdefense.hp_at(300) > 1e9  # 7,5% por nível
    kinds = lambda level: {m["kind"] for m in petdefense.roster("praca", level)}  # noqa: E731
    assert kinds(1) == {"gosma"} and "reigosma" in kinds(10) and "reigosma" not in kinds(11)  # o chefão de cada lugar
    assert {m["kind"] for m in petdefense.roster("vulcao", 20) if m.get("boss")} == {"dragao"}
    seen = set().union(*(kinds(level) for level in range(1, 100)))
    assert seen >= {k for k, m in petdefense.MONSTERS.items() if not m.get("region")} | {"reigosma"}  # os tipos novos chegam aos poucos
    assert not any(petdefense.MONSTERS[k].get("region") for k in seen if k in petdefense.MONSTERS)  # os da fronteira ficam lá
    assert not any(m["mod"] for m in petdefense.roster("praca", 49)) and any(m["mod"] for lv in range(50, 70) for m in petdefense.roster("praca", lv))
    assert len(petdefense.roster("praca", 200)) > len(petdefense.roster("praca", 20)) > len(petdefense.roster("praca", 1))
    assert petdefense.roster("vulcao", 33) == petdefense.roster("vulcao", 33)  # o mesmo nível dá sempre os mesmos
    home = [m["element"] for lv in range(1, 30) for m in petdefense.roster("vulcao", lv)]
    assert home.count("brasa") > len(home) / 2  # no Vulcão vêm mais monstrinhos de Brasa
    # a rodada: quem é mais forte passa de mais níveis, e o elemento certo ajuda
    state = pet._fresh(dict.fromkeys(pet.STATS, 60), T0, 1) | {"place": "vulcao"}
    row = {"id": 1, "user_id": 1, "name": "X", "element": "mare", "seed": 1}
    def wall(fighters):
        level = 1
        while petdefense.simulate("vulcao", level, fighters)["passed"]:
            level += 1
        return level - 1
    weak = petdefense.fighter(row, state, None, T0, True, "vulcao")
    strong = petdefense.fighter(row, state | {"stats": dict.fromkeys(pet.STATS, 300)}, None, T0, True, "vulcao")
    worse = petdefense.fighter(row | {"element": "folha"}, state, None, T0, True, "vulcao")  # a Brasa vence a Folha
    assert wall([strong]) > wall([weak]) >= wall([worse]) > 0  # o elemento pesa pouco (de 0 a 4 níveis, com ruído; medido em 09/12/2026)
    weaker = petdefense.fighter(row, state | {"stats": dict.fromkeys(pet.STATS, 50)}, None, T0, True, "vulcao")
    assert wall([weaker, dict(weaker, owner=False, lives=0)]) > wall([weaker])  # um amigo junto empurra o muro (de chefão em chefão, de 10 em 10)
    item = {"kind": "luvas", "shape": 0, "rarity": "raro", "level": 40, "element": None, "seed": 1}
    assert wall([petdefense.fighter(row, state | {"stats": dict.fromkeys(pet.STATS, 50)}, item, T0, True, "vulcao")]) > wall([weaker])  # o equipamento também
    replay = petdefense.simulate("vulcao", 12, [weak], record=True)
    assert replay == petdefense.simulate("vulcao", 12, [weak], record=True) and replay["tracks"] and replay["shots"]
    assert all(t["keys"][0][1] == 0 and t["fate"] in ("caiu", "casa") for t in replay["tracks"])


def test_the_monsters_are_only_hit_after_they_walk_into_the_scene(monkeypatch):
    # o caminho da página começa fora da cena: o bichinho forte derrubava a leva antes de ela aparecer (03/12/2026)
    state = pet._fresh(dict.fromkeys(pet.STATS, 300), T0, 1) | {"place": "vulcao"}
    row = {"id": 1, "user_id": 1, "name": "X", "element": "raio", "seed": 1}
    strong = petdefense.fighter(row, state, None, T0, True, "vulcao")
    replay = petdefense.simulate("vulcao", 5, [strong], record=True)
    falls = [t["keys"][-1][1] for t in replay["tracks"] if t["fate"] == "caiu"]
    assert replay["passed"] and falls and min(falls) >= petdefense.ENTER["caminho"]  # todos caem já na cena
    hit = {s[2] for s in replay["shots"] if s[3] > 0}
    assert hit <= {t["id"] for t in replay["tracks"]}
    # o fôlego da entrada: quem entra segura o golpe por uns segundos, devagar, e o fôlego some sozinho
    fresh = [t for t in replay["tracks"] if t["breath"]]
    assert fresh and not any(t["boss"] and t["breath"] for t in replay["tracks"])
    assert all(t["breath"]["secs"] == petdefense.ENTRY_SECS and t["breath"]["total"] > 0 for t in fresh)
    lasted = sorted(t["end"] - t["breath"]["at"] for t in fresh if t["fate"] == "caiu")
    assert lasted[len(lasted) // 2] >= 1.0  # a maioria dura pelo menos um segundo à vista
    monkeypatch.setattr(petdefense, "ENTRY_K", 0.0)  # sem o fôlego, o mesmo bichinho derruba na hora
    bare = petdefense.simulate("vulcao", 5, [strong], record=True)
    quick = sorted(t["end"] - t["keys"][0][0] for t in bare["tracks"] if t["fate"] == "caiu")
    assert not any(t["breath"] for t in bare["tracks"]) and quick[len(quick) // 2] < lasted[len(lasted) // 2]
    # na sobrevivência o monstrinho já nasce na cena (a beira do círculo): o time morde desde o começo
    surv = petdefense.simulate("bosque", 5, [petdefense.fighter(row, state | {"place": "bosque"}, None, T0, True, "bosque")], record=True)
    assert surv["kills"] > 0


def test_from_level_1000_some_monsters_shrug_off_their_own_element_but_not_a_combo(monkeypatch):
    # o protegido (19/11/2026): do 1000 em diante, uns da leva não sentem o próprio elemento; o combo com um amigo passa
    guarded = lambda place, level: [m for m in petdefense.roster(place, level) if m.get("immune")]  # noqa: E731
    assert not guarded("pico", 999) and guarded("pico", 1000) and not guarded("forte", 1500)
    assert all(m["immune"] == m["element"] and not m.get("boss") for m in guarded("pico", 1000))
    share = lambda level: len(guarded("pico", level)) / len(petdefense.roster("pico", level))  # noqa: E731
    assert share(1000) < share(1500) < share(2000)  # um em quatro, um em três, um em dois
    before = [{k: v for k, v in m.items() if k != "immune"} for m in petdefense.roster("pico", 1000)]
    assert before == [{k: v for k, v in m.items() if k != "immune"} for m in petdefense.roster("pico", 1000)]
    # a rodada: três gosmas protegidas de Raio, bem devagar até a casa
    state = pet._fresh(dict.fromkeys(pet.STATS, 300), T0, 1) | {"place": "pico"}
    row = {"id": 1, "user_id": 1, "name": "X", "element": "raio", "seed": 1}
    gosma = lambda t: petdefense._monster("gosma", petdefense.MONSTERS["gosma"], 300.0, t, "raio", None) | {"immune": "raio", "speed": 1.5}  # noqa: E731
    monkeypatch.setattr(petdefense, "roster", lambda place, level: [gosma(2.0 * k) for k in range(3)])
    kills = lambda fighters: petdefense.simulate("pico", 1, fighters)["kills"]  # noqa: E731
    raio = petdefense.fighter(row, state, None, T0, True, "pico") | {"every": 5}  # a cadência do cenário (a garra sai dos talentos, `petpower.garra`)
    assert kills([raio]) == 0  # o mesmo elemento não machuca
    blocked = [sh for sh in petdefense.simulate("pico", 1, [raio], record=True)["shots"] if sh[4] == 10]
    assert blocked and all(sh[3] == 0 and sh[5] in (0, 1, 2, 6, 9) for sh in blocked)  # o acerto segurado diz o tipo (a página desenha o golpe batendo na bolha)
    other = petdefense.fighter(row | {"element": "mare"}, state, None, T0, True, "pico")
    assert kills([other]) > 0  # outro elemento machuca
    friend = dict(raio, owner=False, lives=0, pet=2, rate=raio["rate"] * .7)  # um amigo de Raio, noutro ritmo (o combo pede o poder dele pela metade)
    monkeypatch.setattr(petpower, "COMBO_CHANCE", 1.0)  # o combo sai sempre aqui: a pergunta é se ele atravessa
    assert kills([raio, friend]) > 0  # dois do mesmo elemento: só o combo passa, e passa
    monkeypatch.undo()
    assert petdefense.roster("pico", 1000) == petdefense.roster("pico", 1000)
    assert any(b["key"] == "protegido" for b in petdefense.bestiary(1000, "pico"))
    assert not any(b["key"] == "protegido" for b in petdefense.bestiary(1000, "forte"))


def test_defense_mood_changes_how_long_a_pet_insists_on_a_protected_target(monkeypatch):
    place = "pico"
    row = {"id": 1, "user_id": 1, "name": "A", "element": "raio", "seed": 1}
    state = pet._fresh(dict.fromkeys(pet.STATS, 300), T0, 1) | WELL | {"place": place}
    monster = petdefense._monster("gosma", petdefense.MONSTERS["gosma"], 3_000, 0.0, "raio", None) | {"lane": 0}
    protected = monster | {"immune": "raio"}
    monsters = [protected, monster]
    monkeypatch.setattr(petdefense, "roster", lambda *_: monsters)

    def fight(mood, every=1_000):
        monkeypatch.setattr(pet, "mind", lambda *_: {"mods": {}, "label": None, "top": mood})
        fighter = petdefense.fighter(row, state, None, T0, True, place)
        fighter.update(reach=100, every=every, gain=1.0, dmg=1.0)
        return petdefense.simulate(place, 1_000, [fighter], record=True)

    def swings(result):
        return [s for s in result["shots"] if s[4] in (0, 1) or (s[4] == 10 and s[5] in (0, 1))]

    curious = swings(fight("curioso"))
    focused = swings(fight("foco"))
    assert curious[0][2] == 1 and curious[0][4] == 10
    assert all(s[2] == 2 and s[4] in (0, 1) for s in curious[1:4])
    assert all(s[2] == 1 and s[4] == 10 for s in focused[:3])
    assert focused[3][2] == 2 and focused[3][4] in (0, 1)
    assert any(s[2] == 1 and s[4:] == [10, 2] for s in fight("curioso", every=1)["shots"])
    monsters.pop()
    alone = swings(fight("curioso"))
    assert len(alone) >= 4 and all(s[4] == 10 for s in alone)


def test_each_place_has_its_own_boss_that_fights_back(settings, people, monkeypatch):
    state = pet._fresh(dict.fromkeys(pet.STATS, 60), T0, 1)  # um time que segura o chefão um tempo (o forte o derruba antes de ele atacar)
    def team(place, element="rocha"):
        return [petdefense.fighter({"id": 1, "user_id": 1, "name": "X", "element": element, "seed": 1}, state | {"place": place}, None, T0, True, place)]
    def boss_round(place, element="rocha", level=10):
        return petdefense.simulate(place, level, team(place, element), record=True)
    # cada lugar tem o seu chefão, com o desenho e o ataque dele
    assert {p: b["key"] for p, b in petdefense.BOSSES.items() if p not in petdefense.REGIONS} == {"praca": "reigosma", "vulcao": "dragao", "praia": "kraken", "bosque": "ent",
                                                                    "pico": "avetrovao", "gruta": "sombra", "pedreira": "golem"}
    assert set(petdefense.EVENT_TEXT) == {b["skill"] for b in petdefense.BOSSES.values()}
    # o dragão cospe fogo no posto mais perto (que fica sem bater) e não queima
    dragon = boss_round("vulcao", "brasa")
    assert any(b[1] == "sopro" and b[3] == [0] for b in dragon["boss_log"]) and any(f[2] == "stun" for f in dragon["post_fx"])
    assert not any(k == "burn" for tr in dragon["tracks"] if tr["boss"] for *_, k in tr["fx"])
    # o kraken cega de tinta, o golem atordoa com o pisão, a ave dá arrancadas
    assert any(f[2] == "blind" for f in boss_round("praia")["post_fx"])
    assert any(b[1] == "pisao" for b in boss_round("pedreira")["boss_log"])
    assert any(b[1] == "arrancada" for b in boss_round("pico")["boss_log"])
    # a sombra some de tempos em tempos: nesse tempo, o golpe comum não a acerta
    shade = boss_round("gruta")
    track = next(tr for tr in shade["tracks"] if tr["boss"])
    assert track["hide"] and not any(sh[2] == track["id"] and sh[4] in (0, 1) and a <= sh[0] < b for sh in shade["shots"] for a, b in track["hide"])
    # a Gosmatriz se divide em gosmas quando apanha
    king = boss_round("praca")
    cuts = sum(b[1] == "divide" for b in king["boss_log"])
    assert cuts >= 1 and len(king["tracks"]) == len(petdefense.roster("praca", 10)) + 3 * cuts
    # o chefão vale cinco vidas na casa; o bestiário diz o chefão do lugar
    assert all(tr["lives"] == petdefense.BOSS_LIVES for tr in king["tracks"] if tr["boss"])
    assert next(b for b in petdefense.bestiary(10, "vulcao") if b["key"] == "dragao") | {"text": ""} == {"key": "dragao", "label": "Dragão de Brasa", "text": "", "from": 10,
                                                                                           "seen": True, "boss": True}
    # a curandeira cura quem anda perto, menos queimando; o tatu protege os vizinhos (o poder passa)
    assert petdefense.MONSTERS["curandeira"]["heals"] > 0 and petdefense.MONSTERS["tatu"]["guards"] > 0
    # a fraqueza: o combo com o elemento que vence o dele machuca mais; dois do elemento dele, menos; ferido, mais ainda
    assert petdefense.weakness("brasa", "mare+raio") == 1.5 and petdefense.weakness("brasa", "brasa+brasa") == .5
    assert petdefense.weakness("brasa", "folha+raio") == 1.0 and petdefense.weakness("brasa", "mare+raio", 3) == 1.5 * 1.25
    assert petdefense.weakness(None, "mare+raio") == 1.0  # a Gosmatriz não tem fraqueza
    assert [petdefense.phase({"hp": h, "hp_max": 300}) for h in (300, 150, 50)] == [1, 2, 3]
    con, boss_user, friend, third = people
    mine = pet.hatch(con, boss_user.id, None, "Fogo", now=T0)
    fixed = {"slot": 9, "place": "vulcao", "start": T0, "end": T0 + 3 * HOUR, **petdefense.BOSSES["vulcao"]}
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: fixed if T0 <= ts < T0 + 3 * HOUR else None)
    monkeypatch.setattr(petdefense, "BOSS_HP", 1000.0)
    with con:
        boss_hit(con, row_of(con, mine), "vulcao", 100.0, 2, T0 + 60)
    assert petdefense.event_for(con, "vulcao", T0 + 60) == {"skill": "sopro", "key": "dragao", "phase": 1, "element": "brasa", "fury": False, "synced": True, "slot": 9} \
        and petdefense.event_for(con, "praia", T0 + 60) is None
    seen = petdefense.boss_view(con, T0 + 60, boss_user.id)
    assert (seen["key"], seen["phase"], seen["weak"], seen["resist"]) == ("dragao", 1, ["Maré", "Sombra"], "Brasa")


def test_each_boss_name_takes_its_own_article(settings, people, monkeypatch):
    # o nome de cada chefão com o artigo dele: a Gosmatriz, a Sombra Faminta e a Ave-trovão são "a"; o resto, "o"
    B = petdefense.BOSSES
    assert {p for p, b in B.items() if b.get("art") == "a"} == {"praca", "pico", "gruta"} and all(b.get("art", "o") in ("o", "a") for b in B.values())
    assert petdefense.boss_the(B["praca"]) == "a Gosmatriz" and petdefense.boss_the(B["praca"], cap=True) == "A Gosmatriz"
    assert petdefense.boss_the(B["gruta"], before="de") == "da Sombra Faminta" and petdefense.boss_the(B["vulcao"], before="em") == "no Dragão de Brasa"
    # o painel do evento manda o artigo (a página escreve "A Gosmatriz caiu", "furiosa", "nela"); ela não tem elemento nem fraqueza
    con, boss_user, *_ = people
    fixed = {"slot": 9, "place": "praca", "start": T0, "end": T0 + 3 * HOUR, **B["praca"]}
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: fixed if T0 <= ts < T0 + 3 * HOUR else None)
    seen = petdefense.boss_view(con, T0 + 60, boss_user.id)
    assert (seen["label"], seen["art"], seen["element"], seen["weak"]) == ("Gosmatriz", "a", None, [])


def test_the_fort_has_a_crystal_in_the_middle_attacked_from_four_sides(settings, people):
    con, boss_user, friend, third = people
    state = pet._fresh(dict.fromkeys(pet.STATS, 150), T0, 1)
    fourth = auth.upsert_user(con, "quarta@teste.dev", "Quarta")
    accounts = [boss_user, friend, third, fourth]
    els = ["brasa", "mare", "raio", "folha"]
    def team(n):
        return [petdefense.fighter({"id": i + 1, "user_id": accounts[i].id, "name": "X", "element": els[i], "seed": i + 1}, state | {"place": "forte"}, None, T0, i == 0, "forte")
                for i in range(n)]
    def wall(n):
        f = team(n)
        return next((lv for lv in range(1, 120) if not petdefense.simulate("forte", lv, f)["passed"]), 120)
    # os monstrinhos vêm dos quatro lados; quem chega no cristal para e morde
    weak = petdefense.simulate("forte", 35, team(1), record=True)
    assert weak["fort"] and {tr["lane"] for tr in weak["tracks"]} == {0, 1, 2, 3}
    assert weak["core_log"] and weak["lives"] < weak["lives_max"] and not weak["passed"]
    assert all(tr["fate"] != "casa" or tr["id"] in {b[1] for b in weak["core_log"]} for tr in weak["tracks"])
    # sozinho, ele segura o começo; com os amigos nas pontas, o time vai bem mais longe
    alone, crew = wall(1), wall(4)
    assert alone > 1 and crew > alone + 15
    # é um lugar do mapa com defesa, mas sem chefão de evento
    assert "forte" in pet.PLACES and "forte" in petdefense.places()
    assert all(b["place"] != "forte" for b in (petdefense.boss_at(T0 + k * 3600) for k in range(400)) if b)
    mine = pet.hatch(con, boss_user.id, None, "Muro", now=T0)
    patch_state(con, mine, **WELL)
    pet.act(con, boss_user.id, "ir", "forte", now=T0)
    seen = petdefense.view(con, boss_user, T0 + 30)["defense"]
    assert seen["fort"] and seen["team"][0]["at"] == list(petdefense.FORT_SLOTS[0]) and seen["replay"]["fort"]


def test_the_challenge_is_one_on_one_and_the_arena_is_everyone_against_everyone_until_one_is_left(settings, people):
    con, boss, friend, third = people
    fourth = auth.upsert_user(con, "quarta@teste.dev", "Quarta Reis")
    fifth = auth.upsert_user(con, "quinta@teste.dev", "Quinta Melo")
    ids = [pet.hatch(con, u.id, None, name, now=T0) for u, name in ((boss, "Gota"), (third, "Brasa"), (fourth, "Raio"), (fifth, "Pedra"))]
    for pid, el in zip(ids, ("mare", "brasa", "raio", "rocha")):
        with con:
            con.execute("UPDATE pets SET element = ? WHERE id = ?", (el, pid))
        patch_state(con, pid, **WELL, stats={s: 120 for s in pet.STATS})
    # os do quarto e da quinta já estão na arena, com laço (filhotes: a personalidade ainda não faz aliança)
    for pid, other in ((ids[2], ids[3]), (ids[3], ids[2])):
        patch_state(con, pid, place="arena", bonds={str(other): {"name": "?", "combos": 40}})
        with con:
            con.execute("UPDATE pets SET place = 'arena' WHERE id = ?", (pid,))
    # o desafio é um contra um (07/12/2026, o dono): quem está na arena não entra, e o de quem desafia não sai do lugar
    home = state_of(con, ids[0])["place"]
    fid = pet.battle(con, boss, ids[1], now=T0 + 60)
    fight = pet.battle_json(con, fid, boss)
    names = [f["name"] for f in fight["fighters"]]
    assert names == ["Gota", "Brasa"] and state_of(con, ids[0])["place"] == home
    sides = [f["side"] for f in fight["fighters"]]
    assert len(set(sides)) == 2
    rp = fight["replay"]
    assert {m[2] for m in rp["fx"]} - {"push"}  # os golpes deixam efeito (queima, molha, racha...)
    assert all(0 <= k[1] <= petarena.FIELD[0] and 0 <= k[2] <= petarena.FIELD[1] for track in rp["tracks"] for k in track)
    winners = fight["winners"]
    assert len(winners) == 1 and sum(h > 0 for h in rp["hp"]) <= 1  # o campeão: o último em pé
    # os dois aprendem; quem estava na arena fica de fora da luta e da reprise
    assert state_of(con, ids[0])["mind"]["draft"]["n"] and state_of(con, ids[1])["mind"]["draft"]["n"]  # no rascunho, até o sono
    assert not (state_of(con, ids[2]).get("mind") or {}).get("draft") and state_of(con, ids[2])["bonds"][str(ids[3])]["combos"] == 40
    for who in (fourth, friend):
        with pytest.raises(LookupError):
            pet.battle_json(con, fid, who)
    # a mesma luta dá o mesmo resultado; o combo sai quando dois do mesmo lado soltam o poder no mesmo alvo
    def team(els, bonded, **extra):
        st = pet._fresh(dict.fromkeys(pet.STATS, 150), T0, 1) | WELL | extra
        rows = [{"id": i + 1, "user_id": i + 1, "name": f"P{i}", "element": e, "seed": 7 + i} for i, e in enumerate(els)]
        out = []
        for i, r in enumerate(rows):
            bonds = {str(rows[j]["id"]): {"name": "?", "combos": 40} for j in bonded if j != i} if i in bonded else {}
            out.append(petarena.fighter(r, json.loads(json.dumps(st)) | {"bonds": bonds}, [], T0))
        return out
    f1, f2 = team(["mare", "raio", "brasa", "folha"], {0, 2}), team(["mare", "raio", "brasa", "folha"], {0, 2})
    s1 = [0, 1, 0, 3]  # 0 e 2 aliados
    assert petarena.brawl(f1, s1, T0, 5) == petarena.brawl(f2, list(s1), T0, 5)
    replays = [petarena.brawl(team(["mare", "raio", "brasa", "folha"], {0, 2}), s1, T0, k)[1] for k in range(6)]
    combos = [c[4] for r in replays for c in r["combos"]]
    assert combos and set(combos) <= {"brasa+mare"}
    # as regras que valem em todas: quem recua não bate; a guarda só segura o golpe de quem está guardando
    for r in replays:
        stance = lambda who, t: next((s[2] for s in reversed(r["stances"]) if s[1] == who and s[0] <= t), "ataca")  # noqa: E731
        assert not any(stance(s[1], s[0]) == "hesita" for s in r["shots"] if s[4] in (0, 1, 2, 3, 8))
        assert all(stance(s[2], s[0]) == "defende" for s in r["shots"] if s[4] == 8)
    # quem desafia e quem é desafiado nunca ficam do mesmo lado, mesmo parceiros
    pair = team(["mare", "brasa"], {0, 1})
    assert petarena.pacts(pair, 1)[0] != petarena.pacts(pair, 1)[1]


def test_the_arena_counts_talents_unique_choices_items_and_what_the_brain_chooses(monkeypatch):
    """A ligação: o que está no bichinho (talento, escolha única, item, o que a rede aprendeu) chega na luta."""
    base = pet._fresh(dict.fromkeys(pet.STATS, 100), T0, 1) | WELL
    row = {"id": 1, "user_id": 1, "name": "A", "element": "mare", "seed": 7}
    plain = petarena.fighter(row, base, [], T0)
    fury = petarena.fighter(row, base | {"paths": {"10": "furia"}}, [], T0)
    assert fury["dmg"] == pytest.approx(plain["dmg"] * 1.25 ** petarena.SOFT) and fury["reach"] < plain["reach"]  # o empilhamento pesa menos na arena
    assert petarena.fighter(row, base | {"paths": {"30": "colosso"}}, [], T0)["hp_max"] > plain["hp_max"]  # as vidas da casa viram vida
    bright = petarena.fighter(row, base | {"talents": ["brilho"]}, [], T0)  # a mesma trilha (a do arcano paga menos garra)
    assert petarena.fighter(row, base | {"talents": ["foco"]}, [], T0)["every"] == bright["every"] - 1
    assert petarena.fighter(row, base | {"talents": ["fogo_vivo"]}, [], T0)["fx_k"] > 1
    item = {"id": 1, "kind": "luvas", "shape": 0, "rarity": "lendario", "level": 20, "element": "mare", "seed": 3, "pet_id": 1}
    assert petgear.effect(item) == "gemeo"
    geared = petarena.fighter(row, base, [item], T0)
    assert geared["double"] == .25 and geared["crit"] > plain["crit"] and geared["dmg"] > plain["dmg"]  # o efeito único, a força e o poder do item
    assert "item:gemeo" in geared["talents"]
    # o doente bate mais fraco
    assert petarena.fighter(row, base | {"health": 20.0}, [], T0)["dmg"] < plain["dmg"]
    # a rede escolhe o jeito: quem aprendeu a recuar foge e não bate até apanhar; aí revida (24/11/2026, o dono: "não pode
    # ficar parado como saco de pancada"); quem aprendeu a atacar vai para cima
    shy = base | {"learned": {"rival>hesita": 1.2, "alerta>ataca": -1.2, "vantagem>ataca": -1.2, "frustrado>ataca": -1.2, "rival>defende": -1.2}}
    brave = base | {"learned": {"alerta>ataca": 1.2, "rival>hesita": -1.2}}
    duel = [petarena.fighter(row | {"id": 1, "seed": 7}, brave, [], T0), petarena.fighter(row | {"id": 2, "seed": 8}, shy, [], T0)]
    winners, rp = petarena.brawl(duel, [0, 1], T0, 1)
    time_in = {who: Counter() for who in (0, 1)}
    for who in (0, 1):
        mine = [s for s in rp["stances"] if s[1] == who]
        for a, b in zip(mine, mine[1:] + [[rp["time"], who, None]]):
            time_in[who][a[2]] += b[0] - a[0]
    assert rp["stances"][[s[1] for s in rp["stances"]].index(1)][2] == "hesita"  # o tímido começa fugindo
    first_hit = min(s[0] for s in rp["shots"] if s[1] == 0 and s[2] == 1 and s[3] > 0)
    assert any(s[1] == 1 and s[2] == "ataca" and first_hit < s[0] <= first_hit + petarena.DT * 2 for s in rp["stances"])  # e revida já
    assert any(s[1] == 1 and s[2] == 0 and s[4] in (0, 1, 3) for s in rp["shots"])  # bate de volta
    assert time_in[0]["ataca"] > time_in[0]["hesita"]
    # a rede quieta (nenhum jeito disparou) não é medo: ele vai para a briga
    class Quiet:
        rates = dict.fromkeys(petbrain.POPS, 0.0)
        def winner(self, group, floor=2.0): return None  # noqa: E301,E704
        def level(self, pop, top=60.0): return 0.0  # noqa: E301,E704
    monkeypatch.setattr(pet, "_brain", lambda *a, **k: Quiet())
    _, rp = petarena.brawl([petarena.fighter(row | {"id": 1, "seed": 7}, base, [], T0), petarena.fighter(row | {"id": 2, "seed": 8}, base, [], T0)], [0, 1], T0, 1)
    assert {s[2] for s in rp["stances"]} == {"ataca"} and {0, 1} <= {s[1] for s in rp["shots"] if s[4] in (0, 1)}


def test_the_arena_bands_the_rhythm_and_reach_but_not_the_guard_or_the_thorns():
    """Sem teto duro na arena (30/11/2026, o dono: "se for preciso balanceio em arena evitar tetos, usar talentos pra
    balancear"), e o ritmo e o alcance nas faixas pelo foco (10/12/2026, o dono: o ritmo de antes "não deveria ser atingível
    mesmo com talento e muito status"; o alcance de fora a fora da tela "é um erro"). O que a Ficha mostra é o que vale: quem
    treina a velocidade bate e anda mais que todos, e quem treina a destreza alcança mais, em qualquer nível, abaixo do teto
    das faixas. A guarda e os espinhos seguem sem teto."""
    row = {"id": 1, "user_id": 1, "name": "A", "element": "mare", "seed": 7}
    even = pet._fresh(dict.fromkeys(pet.STATS, 2000), T0, 1) | WELL
    fast = even | {"stats": dict(even["stats"], velocidade=5000)}
    far = even | {"stats": dict(even["stats"], destreza=5000)}
    f_even, f_fast, f_far = (petarena.fighter(row, st, [], T0) for st in (even, fast, far))
    assert f_fast["rate"] > 1.5 * f_even["rate"] and f_fast["speed"] > f_even["speed"]
    assert f_fast["rate"] < petpower.RATE_BANDS[-1][0]
    assert petpower.REACH_BANDS["arena"][-1][0] >= f_far["reach"] > f_even["reach"]
    assert petarena.sheet(f_fast)["rate"] == round(f_fast["rate"], 2) and petarena.sheet(f_far)["reach"] == round(f_far["reach"], 1)
    tank = even | {"talents": ["espinhos"] * 3 + ["casca"] * 2, "paths": {"10": "guarda", "30": "colosso", "40": "tita", "60": "montanha"}}
    t = petarena.fighter(row, tank, [], T0)
    assert t["thorns"] > .25 and t["guard"] > .35  # os tetos de antes da guarda e dos espinhos


def test_walking_into_reach_does_not_release_the_hits_of_the_whole_walk(settings, monkeypatch):
    """A rajada guardada (10/12/2026, o relato do dono: "o primeiro que chega no range do outro evapora o outro"): o tempo até o
    próximo golpe parava de contar só quando ele batia. Andando fora do alcance, os golpes se acumulavam, e o primeiro passo no
    alcance soltava todos de uma vez. Agora o golpe fica pronto e espera: nenhum passo passa do ritmo dele."""
    monkeypatch.setattr(petlean, "is_night", lambda ts: False)  # o teste é de antes do dia e da noite: tudo de dia
    row = {"id": 1, "user_id": 1, "name": "A", "element": "mare", "seed": 7}
    fast = pet._fresh(dict(dict.fromkeys(pet.STATS, 300), velocidade=6000, destreza=1), T0, 1) | WELL
    duel = [petarena.fighter(row | {"id": 1, "seed": 7}, fast, [], T0), petarena.fighter(row | {"id": 2, "seed": 8}, fast, [], T0)]
    for f, spot in zip(duel, ((5.0, 15.0), (95.0, 15.0))):  # longe um do outro: andam antes de alcançar
        f["spot"] = spot
    _, rp = petarena.brawl(duel, [0, 1], T0, 1, limit=8.0)
    first = min(sh[0] for sh in rp["shots"] if sh[1] == 0)
    assert first > 1.0  # andou um tempo antes do primeiro golpe
    per_step = Counter(sh[0] for sh in rp["shots"] if sh[1] == 0 and sh[4] in (0, 1, 2, 3, 8))
    assert max(per_step.values()) <= int(duel[0]["rate"] * petarena.DT) + 2


def _focused(share: float, mean: float, **extra) -> dict:
    """As forças de média `mean` com a velocidade `share` vezes a média (as outras dividem o resto)."""
    vel = share * mean
    rest = (6 * mean - vel) / 5
    return dict(dict.fromkeys(pet.STATS, rest), velocidade=vel, **extra)


def test_the_rate_follows_the_part_of_speed_not_the_size_of_the_pet():
    """O ritmo pelo foco (10/12/2026, o dono: "quem investe em velocidade de forma significativa e tem status precisa ter
    velocidade bem maior que quem não investe"): os itens somam em todas as forças, e quem nunca treinou velocidade chegava a 23
    golpes por segundo. Agora, passada a média `FOCUS_MEAN`, o ritmo segue a parte da velocidade: quem investe bate bem mais
    que quem não investe, em qualquer tamanho, e quem não investe não acelera só por crescer."""
    row = {"id": 1, "user_id": 1, "name": "A", "element": "mare", "seed": 7}
    rate = lambda share, mean, mod=petarena: (  # noqa: E731
        mod.fighter(row, pet._fresh(_focused(share, mean), T0, 1) | WELL, [], T0) if mod is petarena
        else petdefense.fighter(row, pet._fresh(_focused(share, mean), T0, 1) | WELL, [], T0, True, "praca"))["rate"]
    for mod in (petarena, petdefense):
        for mean in (1000, 5000):
            assert rate(2.4, mean, mod) >= 1.7 * rate(.85, mean, mod)
        assert rate(.85, 5000, mod) <= rate(.85, petpower.FOCUS_MEAN, mod) * 1.01  # crescer não acelera quem não investe
        assert rate(.85, 300, mod) < rate(.85, petpower.FOCUS_MEAN, mod)  # e até a média do foco, a velocidade conta como sempre


def test_no_build_reaches_the_rate_top_and_what_the_bands_cut_becomes_hit_strength(monkeypatch):
    """O ritmo de antes "não deveria ser atingível mesmo com talento e muito status" (o dono, 10/12/2026): o teto das faixas,
    um golpe por passo da luta, fica longe até da velocidade toda com os talentos de ritmo. E o golpe veloz não fica inviável:
    o que as faixas tiram do ritmo vira força no golpe e no poder, e o dano por segundo segue o ritmo de antes das faixas."""
    row = {"id": 1, "user_id": 1, "name": "A", "element": "mare", "seed": 7}
    top = petpower.RATE_BANDS[-1][0]
    assert top <= 1 / petarena.DT  # o teto é um golpe por passo: o que a defesa e os chefões já faziam
    allin = pet._fresh(_focused(4.0, 3000), T0, 1) | WELL | {"talents": ["impeto"] * 6}
    for f in (petarena.fighter(row, allin, [], T0), petdefense.fighter(row, allin, [], T0, True, "praca")):
        assert f["rate"] < top
    fast = pet._fresh(_focused(3.0, 3000), T0, 1) | WELL | {"talents": ["impeto"] * 3}
    for make in (lambda: petarena.fighter(row, fast, [], T0), lambda: petdefense.fighter(row, fast, [], T0, True, "praca")):
        cut = make()
        monkeypatch.setattr(petpower, "RATE_BANDS", ((1000.0, 1),))  # sem as faixas
        free = make()
        monkeypatch.undo()
        assert cut["rate"] < free["rate"] and cut["dmg"] > free["dmg"]
        assert cut["rate"] * cut["dmg"] == pytest.approx(free["rate"] * free["dmg"], rel=.01)
    mid = pet._fresh(_focused(2.4, 3000), T0, 1) | WELL
    plain = pet._fresh(_focused(2.4, 3000, forca=0.0), T0, 1) | WELL
    f = petarena.fighter(row, mid, [], T0)
    assert petarena.fighter(row, plain, [], T0)["rate"] >= f["rate"]  # a força a menos sobe a parte da velocidade


def test_the_reach_never_covers_the_screen_but_the_talent_still_counts():
    """O alcance (o dono, 10/12/2026: "alcançar fora a fora na tela é um erro, mesmo com os talentos, mesmo com muito status,
    mas todos terem o mesmo alcance é um erro, o talento deve ser relevante"): na defesa os monstrinhos aparecem a 100 do meio, na
    arena os rivais começam a 76 um do outro. O teto fica longe nos dois, e o talento de alcance pesa abaixo dele."""
    row = {"id": 1, "user_id": 1, "name": "A", "element": "mare", "seed": 7}
    huge = pet._fresh(dict(dict.fromkeys(pet.STATS, 1000), destreza=50000), T0, 1) | WELL
    wide = huge | {"talents": ["aguia"] * 6}
    # a árvore v2 (21/12/2026) alarga a faixa de quem investe no Olho de águia (`petskills.FAIXAS`, `reach_band`): o teto sobe um
    # pouco, mas continua longe da tela inteira
    stretch = 1 + .05 * (5 if petskills.ON else 0)
    arena, defense = petarena.fighter(row, wide, [], T0)["reach"], petdefense.fighter(row, wide, [], T0, True, "praca")["reach"]
    assert arena <= petpower.REACH_BANDS["arena"][-1][0] * stretch and arena < 76 * .7
    assert defense <= petpower.REACH_BANDS["defesa"][-1][0] * stretch and defense < petdefense.PATH * .6
    plain = pet._fresh(dict.fromkeys(pet.STATS, 300), T0, 1) | WELL
    for f in (lambda st: petarena.fighter(row, st, [], T0), lambda st: petdefense.fighter(row, st, [], T0, True, "praca")):
        assert f(plain | {"talents": ["aguia"]})["reach"] > f(plain)["reach"] * 1.1


def test_the_single_fighter_is_the_only_motor_and_the_contexts_differ_only_by_named_profile_fields(tmp_path):
    """O motor único (10 a 14/12/2026, docs/bichinho-motor-unico.md): a defesa, a arena e os chefões montam o bichinho pelo
    lutador (`petfighter`), e os motores de antes saíram (o dono: "quanto mais tempo ficar motor divergente, mais chance de
    colocarem código espalhado"), e com eles a força do covil medida fora do lutador. O que ainda muda de um contexto para
    outro é campo com nome no perfil. Cada luta gravada leva o motor que a calculou."""
    from cardline import petmetrics
    row = {"id": 1, "user_id": 1, "name": "A", "element": "brasa", "seed": 7}
    base = pet._fresh(dict(forca=400, destreza=150, inteligencia=300, velocidade=350, defesa=250, vida=300), T0, 60) | WELL
    builds = {"tanque": {"talents": ["espinhos", "espinhos", "casca", "provocar", "vigor", "gelo"],
                         "paths": {"10": "guarda", "20": "colosso", "30": "tita", "40": "montanha"}},
              "golpe": {"talents": ["firme", "firme", "sangria", "letal", "duplo", "certeiro"],
                        "paths": {"10": "furia", "20": "cadencia", "30": "cacador", "40": "dragao"}},
              "arcano": {"talents": ["canalizar", "canalizar", "eco_arcano", "vastidao", "foco", "brilho"],
                         "paths": {"10": "arcano", "20": "estouro", "30": "vidente", "40": "oraculo"}}}
    gear = [{"id": 1, "kind": "luvas", "shape": 0, "rarity": "lendario", "level": 40, "element": "brasa", "seed": 3, "pet_id": 1},
            {"id": 2, "kind": "elmo", "shape": 0, "rarity": "epico", "level": 25, "element": "mare", "seed": 5, "pet_id": 1}]
    asleep = base | builds["arcano"] | {"sleep_until": T0 + 3600}
    states = [base | b for b in builds.values()] + [base | builds["golpe"] | {"health": 20.0}, base | {"element2": "raio"}, asleep]
    for st in states:
        for items in ([], gear):
            for place in ("praca", "campo"):
                for owner in (True, False):
                    for ctx in (None, "evento", "pvm"):
                        assert petdefense.fighter(row, st, items, T0, owner, place, ctx) == petfighter.defense(row, st, items, T0, owner, place, ctx)
            for place, ctx in ((petarena.ARENA, None), ("campo", "pvp")):
                assert petarena.fighter(row, st, items, T0, place, ctx) == petfighter.arena(row, st, items, T0, place, ctx)
            lair = petreunion.brawler(row, st, items, T0, "praca", False, "covil")  # o covil: de verdade, na escala do muro
            assert lair.pop("mind")["seed"] == row["seed"]  # a rede nos chefões: o que ela precisa para escolher (`petreunion.mind_of`)
            assert lair == petfighter.brawler(row, st, items, T0, "praca", False, "covil")
            if items:  # o item inteiro: o poder dos itens multiplica o golpe e a vida
                real = petreunion.brawler(row, st, items, T0, "praca", False)
                assert lair["dmg"] > real["dmg"] and lair["hp_max"] > real["hp_max"]
            for level in (True, False):
                boss = petreunion.brawler(row, st, items, T0, "praca", level)
                assert {k: v for k, v in boss.items() if k != "mind"} == petfighter.brawler(row, st, items, T0, "praca", level)
                # o crítico pelas faixas, o da arena (o pacote 1, 15/12/2026; era o bruto até 75%)
                lv_st, lv_items = petfighter.leveled(st, items) if level else (st, items)
                raw = petfighter.fighter(row, lv_st, lv_items, T0, "praca", "arena", "pvm")
                band = petdefense.kit(row, lv_st, lv_items, T0, "praca", "pvm")["m"].get("crit_band", 0.0)
                assert boss["crit"] == pytest.approx(petpower.crit(raw["crit"], 100 * band))  # a faixa pessoal (v2)
                assert boss["guard"] == pytest.approx(raw["guard"])  # a guarda da arena, sem o teto de 0,6 (o pacote 1)
    assert petdefense.fighter(row, asleep, [], T0, True, "praca")["dmg"] == 0.0  # a torre que dorme não defende (o perfil)
    assert petarena.fighter(row, asleep, [], T0)["dmg"] > 0  # na arena, quem dorme luta igual
    for module, name in ((petdefense, "_fighter"), (petarena, "_fighter"), (petreunion, "_brawler"), (petreunion, "force"), (petreunion, "_forced")):
        assert not hasattr(module, name)  # um motor só: a conta do lutador não volta para o campo de luta (o covil saiu em 14/12)
    # a dívida: cada diferença entre os contextos é um campo com nome no perfil
    profiles = petfighter.profiles()
    apart = lambda other: {f for f in petfighter.Profile.__dataclass_fields__ if f != "name" and getattr(profiles["arena"], f) != getattr(profiles[other], f)}  # noqa: E731
    assert apart("chefoes") == {"crit_rule"}  # o crítico: as faixas na ficha (na arena, na luta, depois do humor)
    assert apart("covil") == {"crit_rule", "item"}  # e o item inteiro: o grau é um nível de defesa (o pacote 3, 14/12)
    # a defesa: o item inteiro (a decisão A, 14/12) e o que é do lugar; a luta é a da arena (o pacote 2a)
    assert apart("defesa") == {"item", "dmg", "splash", "spell_scale", "freq_k", "hp", "lives_k", "screen", "crit_rule",
                               "cond_hp", "mood", "asleep", "slow", "slow_d"}
    # cada luta gravada leva o motor
    con = db.connect(tmp_path / "m.db")
    petmetrics.round_row(con, T0, "praca", "passagem", 10, True, False, 60.0, 1, 1, 5, 0, 0, False, None, 0, {"pets": []})
    petmetrics.fight(con, "defesa", "praca", "kraken", 10, None, None, True, 30.0, 100.0, {"taken": {}}, T0)
    assert json.loads(con.execute("SELECT data FROM pet_rounds").fetchone()["data"])["motor"] == "unico"
    assert json.loads(con.execute("SELECT data FROM pet_fights").fetchone()["data"])["motor"] == "unico"


def test_the_defense_rate_is_not_rounded_down_to_the_step():
    """O mesmo ritmo dos golpes da arena na defesa (10/12/2026): o tempo parava no zero e o golpe só saía no passo seguinte, então
    o ritmo de 2,5 a 4,9 golpes por segundo dava o mesmo (um golpe a cada dois passos). Agora o que sobra passa para o próximo:
    o ritmo 3 bate às vezes em passos seguidos, e ninguém bate duas vezes no mesmo passo."""
    row = {"id": 1, "user_id": 1, "name": "A", "element": "mare", "seed": 7}
    f = petdefense.fighter(row, pet._fresh(dict.fromkeys(pet.STATS, 300), T0, 1) | WELL, [], T0, True, "praca")
    for rate in (3.0, 4.9):
        shots = petdefense.simulate("praca", 20, [dict(f, rate=rate, every=99, double=0.0, dmg=f["dmg"] * .3)], record=True)["shots"]
        mine = [s[0] for s in shots if s[1] == 0 and s[4] in (0, 1, 3)]
        gaps = [round(b - a, 1) for a, b in zip(mine, mine[1:])]
        assert min(gaps) == pytest.approx(petdefense.DT)


def test_defense_replay_shows_charge_and_keeps_the_fraction_left_after_power():
    row = {"id": 1, "user_id": 1, "name": "A", "element": "mare", "seed": 7}
    state = pet._fresh(dict.fromkeys(pet.STATS, 300), T0, 1) | WELL
    fighter = petdefense.fighter(row, state, [], T0, True, "praca")
    fighter.update(every=3, gain=1.25)
    replay = petdefense.simulate("praca", 20, [fighter], record=True)
    charges = replay["charge"][0]
    assert [c[1] for c in charges[:3]] == [0, .417, .833]
    at, left, before = charges[3]
    assert (left, before) == (.25, 1)
    assert any(shot[0] == at and shot[1] == 0 and shot[4] == 2 for shot in replay["shots"])


def test_the_arena_life_grows_with_the_item_power_not_with_the_level():
    """A escala da luta é o Poder dos itens (o dono, 30/11/2026: "não gosto de amarrar o balanceio ao nível, já temos o poder
    dos itens"): o mesmo bichinho com itens mais fortes aguenta mais; o nível sozinho não muda a vida."""
    row = {"id": 1, "user_id": 1, "name": "A", "element": "mare", "seed": 7}
    st = pet._fresh(dict.fromkeys(pet.STATS, 300), T0, 1) | WELL
    item = {"id": 1, "kind": "luvas", "shape": 0, "rarity": "comum", "level": 20, "element": None, "seed": 3, "pet_id": 1}
    bare, weak, strong = (petarena.fighter(row, st, items, T0) for items in ([], [item], [item | {"level": 400}]))
    assert bare["hp_max"] < weak["hp_max"] < strong["hp_max"] and strong["rating"] > weak["rating"] > 0
    k = (1 + strong["rating"] / petarena.POWER_HP) / (1 + weak["rating"] / petarena.POWER_HP)
    assert strong["hp_max"] / weak["hp_max"] == pytest.approx(k, rel=.01)
    assert petarena.fighter(row, st | {"xp": pet.xp_for(300)}, [], T0)["hp_max"] == bare["hp_max"]


def test_the_arena_power_follows_a_fraction_of_the_item_power_scale():
    """O poder acompanha a escala da vida numa fração (o dono, 30/11/2026, depois do Taku contra o Dante: "e se escalar
    melhor o poder dos itens pro golpe arcano?"): sem isso, o arcano de Poder alto tirava 2% da vida de quem ele derrubava.
    O golpe comum não ganha a fração (ele compensa a vida com o ritmo sem teto)."""
    row = {"id": 1, "user_id": 1, "name": "A", "element": "mare", "seed": 7}
    st = pet._fresh(dict.fromkeys(pet.STATS, 300), T0, 1) | WELL
    item = {"id": 1, "kind": "luvas", "shape": 0, "rarity": "comum", "level": 20, "element": None, "seed": 3, "pet_id": 1}
    weak, strong = (petarena.fighter(row, st, [it], T0) for it in (item, item | {"level": 400}))
    scale = lambda f: (1 + f["rating"] / petarena.POWER_HP) ** petarena.POWER_SCALE  # noqa: E731
    assert 0 < petarena.POWER_SCALE < 1
    assert strong["splash"] / weak["splash"] == pytest.approx(strong["gear"] / weak["gear"] * scale(strong) / scale(weak), rel=.01)
    assert strong["dmg"] / weak["dmg"] == pytest.approx(strong["gear"] / weak["gear"], rel=.01)


def test_the_power_costs_claw_by_the_talents_and_intelligence_makes_it_stronger():
    """A garra do poder (o dono, 30/11/2026: "os bichinhos chegando no teto de 2 golpes não deveria acontecer se não for
    arcano; não tá baixa a garra necessária? ou não precisa penalizar a garra em algum talento?"): o preço sai dos talentos e
    da trilha, na arena e na defesa; a inteligência deixa o poder mais forte, não mais frequente."""
    row = {"id": 1, "user_id": 1, "name": "A", "element": "mare", "seed": 7}
    dull = pet._fresh(dict.fromkeys(pet.STATS, 100), T0, 1) | WELL
    wise = dull | {"stats": dict(dull["stats"], inteligencia=3000)}
    a, b = petarena.fighter(row, dull, [], T0), petarena.fighter(row, wise, [], T0)
    assert a["every"] == b["every"] == petpower.GARRA and b["splash"] > a["splash"]
    d1, d2 = (petdefense.fighter(row, st, None, T0, True, "praca") for st in (dull, wise))
    assert d1["every"] == d2["every"] == petpower.GARRA and d2["splash"] > d1["splash"]
    every = lambda st: petarena.fighter(row, st, [], T0)["every"]  # noqa: E731
    assert every(dull | {"talents": ["impeto"]}) == every(dull | {"paths": {"20": "cadencia"}}) == petpower.GARRA + 1  # o ritmo atrasa o poder
    assert every(dull | {"talents": ["brilho"]}) == petpower.GARRA_ARCANO  # a trilha do arcano paga menos
    assert petpower.PATH_OF["oraculo"][1]["mod"] == {"every": -2}  # o Oráculo só adianta
    assert petpower.garra(True, -9) == (1, pytest.approx(petpower.GARRA_OVER ** 4))  # um poder por golpe; o resto vira força
    focus, vast = (petarena.fighter(row, dull | {"talents": [t]}, [], T0) for t in ("foco", "vastidao"))
    assert focus["every"] == vast["every"] - 1 and focus["splash"] == pytest.approx(vast["splash"] * petarena.FREQ_K)  # adiantar enfraquece


def test_root_and_stun_keep_a_maximum_and_what_talents_stretch_becomes_slow():
    """A exceção da regra sem teto (o dono, 30/11/2026: "ok desde que quem invista em talento pra isso tenha vantagem sobre
    quem não invista"): o preso nunca passa do máximo, e o que os talentos esticam além dele vira lentidão depois."""
    st = pet._fresh(dict.fromkeys(pet.STATS, 200), T0, 1) | WELL
    deep = st | {"talents": ["raiz_funda"] * 3, "paths": {"20": "eco", "30": "vidente", "50": "lua"}}

    def marks(state: dict) -> tuple[list, list]:
        duel = [petarena.fighter({"id": 1, "user_id": 1, "name": "A", "element": "folha", "seed": 7}, state, [], T0),
                petarena.fighter({"id": 2, "user_id": 2, "name": "B", "element": "mare", "seed": 8}, st, [], T0)]
        _, rp = petarena.brawl(duel, [0, 1], T0, 3)
        return [m for m in rp["fx"] if m[3] == 1 and m[2] == "root"], [m for m in rp["fx"] if m[3] == 1 and m[2] == "slow"]

    roots, slows = marks(deep)
    assert roots and all(m[1] - m[0] <= petarena.CAPS["root"] + .11 for m in roots)
    assert max(m[1] - m[0] for m in slows) > petarena.CAPS["root"]  # o tempo esticado vira lentidão
    _, plain = marks(st)
    assert sum(m[1] - m[0] for m in slows) > sum(m[1] - m[0] for m in plain)  # quem investe deixa lento por mais tempo


def test_the_defense_holds_by_the_size_of_the_hit_and_the_hit_chance_never_reaches_zero_or_one():
    """Sem teto, a defesa absoluta viraria imortalidade: ela segura conforme o tamanho do golpe (o golpe grande fura mais) e
    nunca tudo. O acerto é a destreza contra a velocidade, sem chegar a 0 nem a 100%."""
    assert petarena.through(3000, False, 5000) > petarena.through(3000, False, 500) > 0
    assert petarena.through(0, False, 10) == 1.0 and petarena.through(3000, True, 1000) > petarena.through(3000, False, 1000)
    assert petarena.hit_chance(1000, 1000) == pytest.approx(1 / (1 + petarena.HIT_K))
    assert 0 < petarena.hit_chance(10, 1e6) < petarena.hit_chance(1e6, 10) < 1


def test_an_arena_fight_from_before_the_real_time_still_opens_turn_by_turn(settings, people):
    con, boss, friend, third = people
    mine = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    theirs = pet.hatch(con, third.id, None, "Trovão", now=T0)
    patch_state(con, mine, **WELL)
    fid = pet.battle(con, boss, theirs, now=T0 + 60)
    data = json.loads(con.execute("SELECT log FROM pet_battles WHERE id = ?", (fid,)).fetchone()["log"])
    turns = [{"who": 0, "to": 1, "move": "ataca", "hit": True, "dmg": 5, "fx": [], "extra": [], "combo": None, "burn": 0, "edge": 0, "down": [],
              "hp": [10, 5], "garra": [52, 40]}]
    data.pop("replay")
    with con:
        con.execute("UPDATE pet_battles SET log = ? WHERE id = ?", (json.dumps(data | {"turns": turns}), fid))
    old = pet.battle_json(con, fid, boss)
    assert old["arena"] and old["turns"] == turns and "replay" not in old and old["fighters"][0]["sprite"]


def test_the_coach_measures_the_attack_and_the_defense_without_costing_or_paying_anything(settings, people):
    """Validar o ataque e a defesa com o treinador do campo (19/11/2026, pedido do dono): ele vai até o campo, o treinador
    segura o saco (o ataque) ou bate (a defesa), a medida sai de segundo em segundo e a rodada não gasta nem rende nada."""
    con, boss, friend, third = people
    pid = pet.hatch(con, boss.id, None, "Saco", now=T0)
    with con:
        con.execute("UPDATE pets SET element = 'brasa' WHERE id = ?", (pid,))
    patch_state(con, pid, **WELL, stats={"vida": 140, "forca": 220, "inteligencia": 160, "destreza": 180, "velocidade": 150, "defesa": 100})
    before = state_of(con, pid)
    hit = pet.spar(con, boss.id, "ataque", now=T0 + 60)
    after = state_of(con, pid)
    assert not hit["went"] and after["place"] == before["place"] and hit["text"] == ""  # valida onde está (03/12/2026, o dono)
    assert {k: after[k] for k in ("xp", "coins", "learned", "stats")} == {k: before[k] for k in ("xp", "coins", "learned", "stats")}
    assert after["energy"] == pytest.approx(before["energy"], abs=.5) and after["food"] == pytest.approx(before["food"], abs=.5)  # só o minuto que passou
    assert hit["coach"] == round(sum(before["stats"].values()) / 6)  # o treinador é do tamanho dele: a média das forças
    rp, meter, total = hit["replay"], hit["meter"], hit["total"]
    assert rp["time"] >= petarena.SPAR_TIME and not rp["downs"]  # o treinador não cai, e a rodada vai até o fim
    assert not any(s[2] == 0 for s in rp["shots"]) and len({tuple(k[1:]) for k in rp["tracks"][1]}) == 1  # no ataque, ele não bate nem sai do lugar
    assert total["dano"] > 0 and abs(total["dano"] - total["golpe"] - total["arcano"] - total["efeito"]) <= 2
    assert total["arcano"] > 0 and total["poderes"] >= 1 and total["efeito"] > 0  # o poder sai, e a Brasa queima
    assert total["criticos"] <= total["acertos"] <= total["golpes"] and total["dps"] == pytest.approx(total["dano"] / rp["time"], rel=.02)
    assert [m["t"] for m in meter] == sorted(m["t"] for m in meter) and all(a["dano"] <= b["dano"] for a, b in zip(meter, meter[1:]))
    assert meter[-1] == total and hit["sheet"]["crit"] > 0 and hit["fighters"][0]["sprite"] and hit["fighters"][1]["endless"]
    assert total["por_golpe"] == round(total["golpe"] / total["acertos"]) and total["por_poder"] == round(total["arcano"] / total["poderes"])
    # o bichinho forte demais não derruba o treinador na rajada: a rodada vai até os 30 s e mede o dano sustentado (a sugestão #52)
    patch_state(con, pid, stats=dict.fromkeys(before["stats"], 200_000))  # (o ritmo pelo foco, 10/12/2026: o dano vem da força, não do ritmo)
    strong = pet.spar(con, boss.id, "ataque", now=T0 + 60)
    rp, total = strong["replay"], strong["total"]
    assert rp["time"] >= petarena.SPAR_TIME and not rp["downs"] and total["dano"] > petarena.SPAR_HP
    assert total["poderes"] >= 2 and total["recarga"] > 0 and total["por_poder"] > 0
    patch_state(con, pid, stats=before["stats"])
    # na defesa, ele só se defende: quem bate é o treinador; mais defesa e vida seguram mais
    guard = pet.spar(con, boss.id, "defesa", now=T0 + 120)
    rp = guard["replay"]
    assert not guard["went"] and not any(s[1] == 0 and s[4] != 9 for s in rp["shots"]) and any(s[1] == 1 and s[3] > 0 for s in rp["shots"])
    total = guard["total"]
    assert total["dano"] > 0 and total["vida"] < rp["hp_max"][0] and total["golpes"] == total["acertos"] + total["erros"]
    tank = dict(before["stats"], vida=600, defesa=600)
    patch_state(con, pid, stats=tank)
    tough = pet.spar(con, boss.id, "defesa", now=T0 + 120)
    assert tough["sheet"]["hold"] > guard["sheet"]["hold"] and tough["sheet"]["hp"] > guard["sheet"]["hp"]
    # a mesma hora dá a mesma rodada; outra hora, outra amostra
    assert pet.spar(con, boss.id, "ataque", now=T0 + 60)["total"] == pet.spar(con, boss.id, "ataque", now=T0 + 60)["total"]
    with pytest.raises(ValueError, match="o ataque ou a defesa"):
        pet.spar(con, boss.id, "cura", now=T0 + 130)
    patch_state(con, pid, sleep_until=T0 + 10 * HOUR, energy=10.0)
    with pytest.raises(ValueError, match="dormindo"):
        pet.spar(con, boss.id, "ataque", now=T0 + 140)
    # a rota devolve a tela com a rodada em `result`
    patch_state(con, pid, sleep_until=0.0)
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        done = client.post("/api/pet/spar", json={"mode": "defesa"}).json()
        assert done["pet"]["place"] != pet.TRAIN_PLACE and done["result"]["mode"] == "defesa" and done["result"]["meter"]
        assert client.post("/api/pet/spar", json={"mode": "x"}).status_code == 400


def test_the_mood_from_the_brain_changes_how_he_defends_and_each_care_says_what_it_changed(settings, people):
    con, boss, friend, third = people
    # o humor que dispara acima da média vira força no posto; na média, nada
    flat = petbrain.Activity(rates={p: 10.0 for p in petbrain.POPS}, raster={})
    assert petbrain.drive(flat)["mods"] == {} and petbrain.drive(flat)["top"] is None
    angry = petbrain.Activity(rates={p: (60.0 if p == "frustrado" else 5.0) for p in petbrain.POPS}, raster={})
    seen = petbrain.drive(angry)
    assert seen["top"] == "frustrado" and seen["mods"]["dmg"] > 0 and seen["mods"]["miss"] > 0
    assert "erra 10% dos golpes" in petbrain.drive_text(seen["mods"])
    # na defesa: o mesmo bichinho, com fome e sono ou bem cuidado, defende diferente (a rede decide)
    mine = pet.hatch(con, boss.id, None, "Humor", now=T0)
    patch_state(con, mine, **WELL)
    row = row_of(con, mine)
    good = petdefense.fighter(row, state_of(con, mine) | {"place": "praca"}, None, T0, True, "praca")
    bad_state = state_of(con, mine) | {"place": "praca", "food": 0.0, "joy": 5.0, "energy": 5.0}
    bad = petdefense.fighter(row, bad_state, None, T0, True, "praca")
    assert pet.mind(row, bad_state, T0)["mods"] != pet.mind(row, state_of(con, mine), T0)["mods"]
    assert (good["dmg"], good["rate"], good["crit"]) != (bad["dmg"], bad["rate"], bad["crit"])
    assert pet.mind(row, bad_state, T0) == pet.mind(row, bad_state, T0 + 60)  # vale pela hora
    view = pet.view(con, boss.id, boss, now=T0)["pet"]
    assert set(view["mind"]) == {"label", "text", "top"}
    # o cuidado diz o que mexeu na cabeça dele
    out = pet.act(con, boss.id, "bronca", "voz", now=T0 + 10)
    assert out["learned"] and all({"from", "to", "up"} <= set(x) for x in out["learned"])


def test_each_valley_place_has_its_own_monsters_and_its_own_waves():
    # cada lugar do vale tem a sua espécie de cada tipo (o mesmo jeito de agir, outro corpo e outro nome); a Praça fica com os de sempre
    hot = petdefense.roster("vulcao", 40)
    assert all(m["species"] == f"vulcao.{m['kind']}" for m in hot if not m.get("boss"))
    assert all(m["species"] == m["kind"] for m in petdefense.roster("praca", 40) if not m.get("boss"))
    assert {b["label"] for b in petdefense.bestiary(40, "praia") if not b.get("boss") and not b.get("mod")} >= {"Caranguejo", "Água-viva", "Tartaruga"}
    assert petdefense.species_label("bosque.besouro") == "Joaninha" and petdefense.species_label("gosma") == "Gosma"
    assert all(set(v) <= set(petdefense.MONSTERS) | {"cogumelinho"} for v in petdefense.SPECIES.values())
    # a reprise leva a espécie, e o cogumelo que cai vira o filhote da espécie de lá
    state = pet._fresh(dict.fromkeys(pet.STATS, 200), T0, 1)
    team = [petdefense.fighter({"id": 1, "user_id": 1, "name": "X", "element": "brasa", "seed": 1}, state | {"place": "bosque"}, None, T0, True, "bosque")]
    rp = petdefense.simulate("bosque", 30, team, record=True)
    assert all(tr["species"].startswith("bosque.") for tr in rp["tracks"] if not tr["boss"])
    # as levas puxam para os tipos de cada lugar: no Vulcão vem mais casca grossa que na Praia
    def share(place, kinds):
        got = [m["kind"] for lv in range(12, 80) for m in petdefense.roster(place, lv) if not m.get("boss")]
        return sum(k in kinds for k in got) / len(got)
    assert share("vulcao", {"besouro", "tatu"}) > share("praia", {"besouro", "tatu"}) + .05
    assert share("praia", {"lesma", "morcego"}) > share("vulcao", {"lesma", "morcego"})


def test_each_element_has_its_power_and_two_together_make_a_combo(settings, people, monkeypatch):
    from cardline import petpower
    # a tabela: um poder por elemento, um combo para cada par (a ordem não importa)
    table = petpower.table()
    assert set(table["powers"]) == set(petpower.ELEMENTS) | {"neutro"} and len(table["combos"]) == 28
    assert petpower.combo("raio", "mare") == petpower.combo("mare", "raio") and petpower.combo("mare", "raio")["label"] == "Choque d'água"
    assert petpower.combo("brasa", "brasa")["fx"]["burn"][0] == 2 * petpower.POWERS["brasa"]["fx"]["burn"][0]  # a Ressonância dobra
    assert petpower.combo("neutro", "folha")["label"] == "Estrela cadente" and len(petpower.partners("raio")) == 6
    # na defesa: o poder sai de tantos em tantos golpes, com o efeito do elemento; sozinho, nunca há combo
    state = pet._fresh(dict.fromkeys(pet.STATS, 300), T0, 1) | {"place": "praca"}
    fire = petdefense.fighter({"id": 1, "user_id": 1, "name": "Fogo", "element": "brasa", "seed": 1}, state, None, T0, True, "praca")
    bolt = dict(petdefense.fighter({"id": 2, "user_id": 2, "name": "Raio", "element": "raio", "seed": 2}, state, None, T0, False, "praca"),
                owner=False, lives=0)
    alone = petdefense.simulate("praca", 30, [fire], record=True)
    assert alone["powers"] > 0 and alone["combos"] == {} and alone["powers_log"]
    assert all(p_[3] == "brasa" for p_ in alone["powers_log"]) and any(k == "burn" for t in alone["tracks"] for *_, k in t["fx"])
    assert any(s_[4] == 4 for s_ in alone["shots"])  # o fogo que queima aparece como dano, para a barrinha de vida acompanhar
    # juntos, quem está com o poder pela metade solta junto: o combo do par, com quem fez
    both = max((petdefense.simulate("praca", lv, [fire, bolt], record=True) for lv in (20, 30, 40)), key=lambda r: sum(r["combos"].values()))
    assert both["combos"].get("brasa+raio", 0) >= 1 and both["combos_log"] and sorted(both["combo_pets"]["brasa+raio"]) == [1, 2]
    assert both == petdefense.simulate("praca", both["level"], [fire, bolt], record=True)  # a mesma rodada dá sempre o mesmo
    # a Corrente salta: o rastro guarda em quem; o golpe de todo dia do Raio solta a faísca no vizinho
    zap = petdefense.simulate("praca", 40, [dict(bolt, owner=True)], record=True)
    assert any(len(p_[4]) > 1 for p_ in zap["powers_log"]) and any(s_[4] == 6 for s_ in zap["shots"])
    # o golpe de todo dia também é do elemento: a Folha enrosca de vez em quando, a Rocha lasca, a Maré molha
    for element, kind in (("folha", "root"), ("rocha", "crack"), ("mare", "slow")):
        one = petdefense.fighter({"id": 3, "user_id": 1, "name": "X", "element": element, "seed": 3}, state, None, T0, True, "praca")
        tracks = petdefense.simulate("praca", 30, [dict(one, every=10 ** 6)], record=True)["tracks"]  # sem o poder: só o golpe
        assert any(k == kind for t in tracks for *_, k in t["fx"]), element
    assert petpower.basic("brasa")["label"] == "chamusca" and petpower.POWER_RADIUS > 6
    # o primeiro combo de cada tipo vai para o diário, uma vez; a conta fica no bichinho
    con, boss, friend, third = people
    pet_id = pet.hatch(con, boss.id, None, "Fogo", now=T0)
    row = row_of(con, pet_id)
    mine = state_of(con, pet_id)
    res = {"combos": {"brasa+raio": 2}, "combo_pets": {"brasa+raio": [pet_id, 99]}}
    team = [dict(fire, pet=pet_id, name="Fogo"), dict(bolt, pet=99, name="Trovão")]
    with con:
        petdefense._combos(con, row, mine, team, res, "praca", T0)
        petdefense._combos(con, row, mine, team, res, "praca", T0 + 1)
    lines = [t for t in diary(con, pet_id) if "combo" in t]
    assert lines == ["Fogo e Trovão fizeram juntos o combo Plasma pela primeira vez, na defesa da Praça."] and mine["combos"] == {"brasa+raio": 4}
    # a ficha mostra o poder e os combos; à toa, ele treina o poder
    patch_state(con, pet_id, **WELL)
    view = pet.view(con, boss.id, boss, now=T0 + 2)
    assert view["pet"]["power"]["label"] == "Estrela" and len(view["pet"]["power"]["partners"]) == 6
    assert view["powers"]["combos"]["brasa+raio"]["label"] == "Plasma" and "poder" in view["pet"]["habits"]["acts"]


def test_the_combo_comes_only_sometimes_and_whoever_powers_every_hit_joins_it(monkeypatch):
    """O combo com chance (04/12/2026, o dono: o poder alterna entre o solo e o bombado). Com um amigo pela metade, o combo
    sai em `petpower.COMBO_CHANCE` das vezes; quando o sorteio falha, ninguém solta junto e o amigo guarda a garra. O
    sorteio é da rodada: a mesma rodada dá sempre o mesmo. Quem solta o poder a cada golpe (`every` 1) entra no combo dos
    outros, menos no de outro igual a ele."""
    from cardline import petreunion as R

    s60 = pet._fresh(dict.fromkeys(pet.STATS, 60), T0, 1) | {"place": "vulcao"}
    two = [petdefense.fighter({"id": 1, "user_id": 1, "name": "X", "element": "mare", "seed": 1}, s60, None, T0, True, "vulcao"),
           petdefense.fighter({"id": 2, "user_id": 2, "name": "Y", "element": "raio", "seed": 2}, s60, None, T0, False, "vulcao")]
    def siege(chance, team):  # nas levas (o cerco do chefão de evento saiu em 14/12/2026)
        monkeypatch.setattr(petpower, "COMBO_CHANCE", chance)
        return petdefense.simulate("vulcao", 30, team)
    always, never, some = (siege(c, two) for c in (1.0, 0.0, .35))
    count = lambda r: sum(r["combos"].values())  # noqa: E731
    assert count(never) == 0 and 0 < count(some) < count(always)
    assert siege(.35, two) == some
    # sem o combo, o amigo guarda a garra e solta o poder dele depois: os poderes continuam saindo
    assert never["powers"] >= .8 * always["powers"]
    # sozinho não há sorteio: a rodada é a mesma com qualquer chance
    assert siege(0.0, two[:1]) == siege(1.0, two[:1])
    # quem solta o poder a cada golpe está sempre pela metade para os outros, mas dois assim não se chamam a cada golpe
    assert petdefense.half(0, 1, 8) and petdefense.half(5, 1, 8) and not petdefense.half(0, 1, 1)
    assert petdefense.half(2, 4, 4) and not petdefense.half(1, 4, 4) and not petdefense.half(0, 4, 1)
    spam = dict(two[1], every=1)
    assert count(siege(1.0, [two[0], spam])) > 0 and count(siege(1.0, [dict(two[0], every=1), spam])) == 0
    # na arena: o mesmo sorteio e a mesma regra de quem solta a cada golpe
    st = pet._fresh(dict.fromkeys(pet.STATS, 150), T0, 1)

    def arena(chance, every=None):
        monkeypatch.setattr(petpower, "COMBO_CHANCE", chance)
        total = 0
        for k in range(12):  # 12 lutas: sem a rajada guardada (10/12/2026) saem menos poderes, e 6 empatavam as chances
            fs = [petarena.fighter({"id": i + 1, "user_id": i + 1, "name": f"P{i}", "element": e, "seed": 7 + i}, json.loads(json.dumps(st)), [], T0)
                  for i, e in enumerate(("mare", "brasa", "raio"))]
            if every:
                fs[1]["every"] = every
            total += len(petarena.brawl(fs, [0, 0, 2], T0, k)[1]["combos"])
        return total
    assert arena(0.0, 1) == 0 and arena(1.0, 1) > arena(.35, 1) > 0
    # na Reunião, o combo dos bichinhos nos irmãos também sai às vezes (o dos irmãos fica como era)
    monkeypatch.setattr(R, "HP_UNIT", 300_000.0)
    monkeypatch.setattr(petdefense, "MOMENTS", {})  # sem o jeito de cada irmão (a identidade tem o teste dela)
    monkeypatch.setattr(petdefense, "BOSS_TUNE", {})
    monkeypatch.setattr(R, "LORE_SKILL", {})
    trio = ("geleira", "praca", "abismo")
    bros = [{"k": k, "slot": k, "place": pl, "key": petdefense.BOSSES[pl]["key"], "label": petdefense.BOSSES[pl]["label"],
             "element": petdefense.BOSSES[pl].get("element"), "role": R.ORDER[k], "hp": R.HP, "hp_max": R.HP, "alive": True}
            for k, pl in enumerate(trio)]
    room = [{"pet": 100 + i, "user": 10 + i, "name": f"b{i}", "element": "brasa", "element2": None, "hp_max": 1000.0, "dmg": 40.0,
             "splash": 60.0, "rate": 1.5, "reach": 18.0, "speed": 8.0, "armor": 40.0, "dex": 60.0, "crit": .1, "critdmg": 0.0, "every": 4,
             "guard": 0.0, "thorns": 0.0, "regen": 0.0, "lifesteal": 0.0, "spell_heal": 0.0, "taunt": 0.0, "pref": .7, "brave": 0.0,
             "awake": True} for i in range(6)]

    def reunion(chance):
        monkeypatch.setattr(petpower, "COMBO_CHANCE", chance)
        res = R.fight([dict(p_) for p_ in room], [1] * 6, [False] * 6, [dict(b) for b in bros], "combo", 1.0)
        return sum(len(p_["combos"]) for p_ in res["pets"])
    assert reunion(0.0) == 0 and reunion(1.0) > reunion(.35) > 0


def test_partners_make_stronger_combos_and_rivals_remember(settings, people):
    con, boss, friend, third = people
    # na defesa: os combos que o seu fez com cada um contam, e o laço deixa o combo dos dois mais forte
    state = pet._fresh(dict.fromkeys(pet.STATS, 300), T0, 1) | {"place": "praca"}
    fire = petdefense.fighter({"id": 1, "user_id": 1, "name": "Fogo", "element": "brasa", "seed": 1}, state, None, T0, True, "praca")
    bolt = dict(petdefense.fighter({"id": 2, "user_id": 2, "name": "Raio", "element": "raio", "seed": 2}, state, None, T0, False, "praca"),
                owner=False, lives=0)
    level = max((20, 30, 40), key=lambda lv: sum(petdefense.simulate("praca", lv, [fire, bolt])["combos"].values()))
    plain = petdefense.simulate("praca", level, [fire, bolt], record=True)
    tied = petdefense.simulate("praca", level, [dict(fire, bonds={2: 3}), bolt], record=True)
    assert plain["mates"] == {2: sum(plain["combos"].values())} and all(c[5] == 0 for c in plain["combos_log"])
    assert all(c[5] == 3 for c in tied["combos_log"])
    boom = lambda r: sum(c[6] for c in r["combos_log"]) / max(1, len(r["combos_log"]))  # noqa: E731  (o estouro médio de um combo)
    assert plain["combos_log"] and tied["combos_log"] and boom(tied) > boom(plain) * 1.3
    # no bichinho: o laço cresce com os combos e o diário conta quando sobe
    pet_id = pet.hatch(con, boss.id, None, "Fogo", now=T0)
    row, mine = row_of(con, pet_id), state_of(con, pet_id)
    team = [dict(fire, pet=pet_id, name="Fogo"), dict(bolt, pet=99, name="Trovão")]
    with con:
        petdefense._combos(con, row, mine, team, {"combos": {"brasa+raio": 12}, "combo_pets": {}, "mates": {99: 12}}, "praca", T0)
    assert mine["bonds"]["99"] == {"name": "Trovão", "combos": 12, "seen": T0} and pet.bond_level(12) == 2  # `seen`: a amizade esquenta
    assert "agora são parceiros" in diary(con, pet_id, "bond")[-1]
    assert petdefense.fighter(row, mine, None, T0, True, "praca")["bonds"] == {99: 2}
    patch_state(con, pet_id, bonds=mine["bonds"])  # (a conta da defesa grava o estado; aqui, o teste grava)
    # na luta: quem perde guarda o rival; quem vence o rival que tinha se vinga
    theirs = pet.hatch(con, third.id, None, "Trovão", now=T0)
    patch_state(con, pet_id, **WELL, stats=dict.fromkeys(pet.STATS, 5), at=T0)
    patch_state(con, theirs, **WELL, stats=dict.fromkeys(pet.STATS, 400), at=T0)
    pet.battle(con, boss, theirs, now=T0 + 1)
    assert state_of(con, pet_id)["rivals"][str(theirs)]["lost"] == 1
    patch_state(con, pet_id, **WELL, stats=dict.fromkeys(pet.STATS, 600), at=T0 + DAY + 2)  # um desafio por dia entre os dois
    patch_state(con, theirs, **WELL, stats=dict.fromkeys(pet.STATS, 5), at=T0 + DAY + 2)
    pet.battle(con, boss, theirs, now=T0 + DAY + 3)
    assert state_of(con, pet_id)["rivals"][str(theirs)]["won"] == 1 and "se vingou" in diary(con, pet_id, "rival")[-1]
    # a cena e a ficha: o laço e a rivalidade com o seu
    with con:
        con.execute("UPDATE pets SET place = 'praca' WHERE id IN (?, ?)", (pet_id, theirs))
    patch_state(con, pet_id, place="praca", at=T0 + DAY + 4)
    patch_state(con, theirs, place="praca", at=T0 + DAY + 4)
    view = pet.view(con, boss.id, boss, now=T0 + DAY + 5)["pet"]
    met = next(o for o in view["scene"]["others"] if o["id"] == theirs)
    assert met["rival"] and met["bond"] == 0 and view["bonds"]["rivals"][0]["name"] == "Trovão"
    assert view["bonds"]["partners"][0] == {"pet": 99, "name": "Trovão", "combos": 12, "level": 2, "label": "Parceiros"}


def _resident(con, user_id, main, name, element, now, seed=1):
    """Um monstrinho na reserva (a cópia do ativo, para não depender do gacha), posto para morar no rancho."""
    with con:
        cur = con.execute("INSERT INTO pets(user_id, name, game, run_id, element, seed, born_at, state, updated_at, place, stash)"
                          " SELECT user_id, ?, game, run_id, ?, seed + ?, born_at, state, updated_at, 'rancho', ? FROM pets WHERE id = ?",
                          (name, element, seed, pet._iso(now), main))
    patch_state(con, cur.lastrowid, xp=0, level=1, items={})
    pet.act(con, user_id, "morador", f"por:{cur.lastrowid}", now=now)
    return cur.lastrowid


def _stashed(con, user_id) -> int:
    return con.execute("SELECT COUNT(*) FROM pets WHERE user_id = ? AND retired_at IS NULL AND stash IS NOT NULL", (user_id,)).fetchone()[0]


def test_a_resident_goes_on_the_expedition_while_the_pet_stays(settings, people, monkeypatch):
    """As expedições (20/11/2026, a sugestão #1 da caixa e as ideias do dono): quem viaja é um morador do rancho, um por
    destino (23/11/2026, a sugestão #8), e o ativo fica onde está. O ofício do morador para na viagem, a página só vê as salas que ele já passou, e a
    volta entrega o que a viagem decidiu na saída."""
    con, boss, *_ = people
    calm = dict.fromkeys(pet.PERSONAS, 0.0)
    monkeypatch.setattr(pet, "personality", lambda seed, state: calm)
    main = pet.hatch(con, boss.id, None, "Chefe", now=T0)
    patch_state(con, main, **WELL, xp=pet.xp_for(40), level=40, items={"biscoito": 20})
    forja = _resident(con, boss.id, main, "Faísca", "brasa", T0 + 1, seed=1)
    pesca = _resident(con, boss.id, main, "Onda", "mare", T0 + 1, seed=2)
    with pytest.raises(ValueError, match="não existe"):
        pet.act(con, boss.id, "expedicao", f"lua:{forja}", now=T0 + 2)
    with pytest.raises(ValueError, match="moradores"):
        pet.act(con, boss.id, "expedicao", "ilha", now=T0 + 2)
    with pytest.raises(LookupError, match="não mora"):
        pet.act(con, boss.id, "expedicao", f"ilha:{main}", now=T0 + 2)
    out = pet.act(con, boss.id, "expedicao", f"ruinas:{forja}", now=T0 + 2)
    trip = state_of(con, forja)["trip"]
    assert "Faísca partiu para ruínas antigas" in out["text"] and trip["end"] == T0 + 2 + 4 * HOUR
    assert len(trip["rooms"]) == 8 and trip["rooms"][0]["type"] == "escada"
    # o ativo fica: sem viagem, sem gastar energia, defendendo e treinando
    assert not state_of(con, main).get("trip") and state_of(con, main)["energy"] == WELL["energy"]
    assert petdefense.fighter(row_of(con, main), state_of(con, main), None, T0 + 3, True, "praca")["awake"] is True
    # um por destino, e quem já está longe não vai de novo; e, longe, o morador não sai da reserva, não é solto, não é
    # fundido e não sai do rancho
    with pytest.raises(ValueError, match="Um morador por destino"):
        pet.act(con, boss.id, "expedicao", f"ruinas:{pesca}", now=T0 + 3)
    with pytest.raises(ValueError, match="está na expedição"):
        pet.act(con, boss.id, "expedicao", f"trilha:{forja}", now=T0 + 3)
    for call in (lambda: pet.swap(con, boss.id, forja, now=T0 + 3), lambda: pet.release(con, boss.id, forja, now=T0 + 3),
                 lambda: petlegacy.fuse(con, boss.id, forja, pesca, "Filho", now=T0 + 3),
                 lambda: pet.act(con, boss.id, "morador", f"tirar:{forja}", now=T0 + 3)):
        with pytest.raises(ValueError, match="expedição"):
            call()
    # no meio da viagem: as salas que ele já passou (a de agora inclusive), nenhuma depois; em casa, só o outro morador
    view = pet.view(con, boss.id, boss, now=T0 + 2 + 90 * 60)["pet"]
    [ex] = view["expeditions"]
    assert ex["pet"]["name"] == "Faísca" and ex["rooms_total"] == 8 and ex["room"] == 3 and len(ex["rooms"]) == 4
    assert ex["pet"]["sprite"] and [t["id"] for t in view["travelers"]] == [pesca] and all(t["gives"] for t in view["trips"])
    assert [r["id"] for r in pet._residents_scene(con, boss.id, T0 + 2 + 90 * 60)] == [pesca]
    for t in view["trips"]:  # as duas faixas do guardião (a sugestão #48): passar a tempo pede menos do que passar numa sala
        assert t["guard"] is None or 0 < t["guard"]["need"] < t["guard"]["hold"]
    assert next(r for r in view["residents"]["list"] if r["id"] == forja)["trip"]["label"] == "Ruínas antigas"
    # a volta: o que a viagem decidiu na saída chega inteiro (com o pó das Ruínas), e o ofício não conta as horas longe
    # (a forja não fez pó)
    before, po = state_of(con, main), petgear.mats(con, boss.id).get("po", 0)
    pet.view(con, boss.id, boss, now=T0 + 2 + 4 * HOUR + 1)
    after, back = state_of(con, main), state_of(con, forja)
    assert not back.get("trip") and back["xp"] == trip["xp"] and back["job"]["at"] >= trip["end"]
    dust = next(f["n"] for f in trip["finds"] if f["kind"] == "po")
    assert dust == pet.TRIPS["ruinas"]["po"] and "de pó de forja" in diary(con, main, "trip")[-1]
    assert after["coins"] == before["coins"] + trip["coins"] and petgear.mats(con, boss.id).get("po", 0) == po + dust
    for f in trip["finds"]:
        if f["kind"] == "comida":
            assert after["items"][f["key"]] == before["items"].get(f["key"], 0) + f["n"]
    assert diary(con, main, "trip")[-1].startswith("Faísca voltou de ruínas antigas") and notes(con, boss.id)[-1] == "Faísca voltou da expedição."
    assert view and pet.view(con, boss.id, boss, now=T0 + 5 * HOUR)["pet"]["expeditions"] == []
    # a trouxinha: o que veio fica fechada no destino, até a pessoa abrir (a sugestão #21 da caixa), e o bolso já tinha tudo
    from cardline import petchest
    shown = pet.view(con, boss.id, boss, now=T0 + 5 * HOUR)["chests"]["ruinas"]
    assert len(shown["bags"]) == 1 and shown["bags"][0]["tier"] in (None, "raro", "epico") and shown["defense"] is None and shown["bosses"] == []
    bag = petchest.open_place(con, boss.id, "ruinas", T0 + 5 * HOUR)
    assert [b["kind"] for b in bag] == ["trouxa"] and bag[0]["pet"] == "Faísca" and bag[0]["trip"] == pet.TRIPS["ruinas"]["label"]
    assert any(r.get("icon") == "moeda" and r["n"] == trip["coins"] for r in bag[0]["row"])
    assert any(r.get("icon") == "po" and r["n"] == dust for r in bag[0]["row"])
    assert "ruinas" not in pet.view(con, boss.id, boss, now=T0 + 5 * HOUR)["chests"]
    # quem viajava pela regra de antes (o ativo) volta normalmente, e sem equipamento
    gear = con.execute("SELECT COUNT(*) FROM pet_gear WHERE user_id = ?", (boss.id,)).fetchone()[0]
    patch_state(con, main, trip={"to": "trilha", "start": T0 + 5 * HOUR, "end": T0 + 7 * HOUR, "why": None, "seed": 5})
    pet.view(con, boss.id, boss, now=T0 + 7 * HOUR + 1)
    assert not state_of(con, main).get("trip") and "voltou de trilha da mata" in diary(con, main, "trip")[-1]
    assert con.execute("SELECT COUNT(*) FROM pet_gear WHERE user_id = ?", (boss.id,)).fetchone()[0] == gear


def test_three_residents_travel_at_once_one_per_destination(settings, people, monkeypatch):
    """A vaga por destino (23/11/2026, a sugestão #8 da caixa): três moradores viajam juntos, um para cada destino; o
    a página mostra as três viagens, e ninguém sobra para mandar."""
    con, boss, *_ = people
    monkeypatch.setattr(pet, "personality", lambda seed, state: dict.fromkeys(pet.PERSONAS, 0.0))
    main = pet.hatch(con, boss.id, None, "Chefe", now=T0)
    patch_state(con, main, **WELL, xp=pet.xp_for(40), level=40, items={"biscoito": 20})
    who = [_resident(con, boss.id, main, n, "brasa", T0 + 1, seed=i) for i, n in enumerate(("Um", "Dois", "Três"), 1)]
    for key, pid in zip(pet.TRIPS, who):
        pet.act(con, boss.id, "expedicao", f"{key}:{pid}", now=T0 + 2)
    view = pet.view(con, boss.id, boss, now=T0 + 3)["pet"]
    assert sorted(e["to"] for e in view["expeditions"]) == sorted(pet.TRIPS) and view["travelers"] == []
    assert len(pet.travelers(con, boss.id)) == 3


def test_the_trail_brings_real_coins_and_the_card_says_so():
    """A Trilha traz moedas que pesam (23/11/2026, o dono): meio giro da máquina do rancho por viagem, e o cartão conta.
    O sensível traz menos, como em tudo."""
    calm = dict.fromkeys(pet.PERSONAS, 0.0)
    coins = [pet.trip_plan(seed, "trilha", calm, 1, 2, None)["coins"] for seed in range(50)]
    assert min(coins) >= pet.petranch.PRICE // 4 and max(coins) <= pet.petranch.PRICE
    assert pet.trip_plan(1, "trilha", calm, 1, 1.2, "sensivel")["coins"] < min(coins)
    assert [g["kind"] for g in pet.trip_gives("trilha") if not g.get("end")].count("moedas") == 1
    assert not any(g["kind"] == "moedas" and not g.get("end") for k in ("ruinas", "ilha") for g in pet.trip_gives(k))


def test_the_guardian_holds_the_resident_and_the_end_prize_waits_after_him():
    """O guardião (23/11/2026, as sugestões #7 e #11 da caixa): nos três destinos, ele segura o morador por tantas salas
    quanto o dano dele pede, e as salas da luta são as dele. O prêmio do começo (a comida, as coisas raras de sempre) cai
    antes dele, para todo mundo; o do fim (as moedas, o pó, o cristal e o ovo a mais) só depois, para quem passa, e cresce
    com as salas que sobram. Quem não passa a tempo volta só com o do começo. O sensível dá meia-volta nele e não leva o
    fim."""
    calm = dict.fromkeys(pet.PERSONAS, 0.0)
    for key, g in pet.TRIP_GUARD.items():
        hours = pet.TRIPS[key]["hours"]
        late = {}
        for fight in range(1, pet.GUARD_MAX + 1):
            total = 0
            for seed in range(300):
                plan = pet.trip_plan(seed, key, calm, 1, hours, None, fight=fight)
                gd, n = plan["guard"], len(plan["rooms"])
                assert [r["type"] for r in plan["rooms"][gd["room"]:gd["room"] + gd["rooms"]]] == [g["room"]] * gd["rooms"]
                assert all(f["room"] >= gd["room"] + gd["rooms"] for f in plan["finds"] if f.get("end"))
                assert all(f["room"] < (gd["room"] if gd["room"] > 1 else gd["room"] + gd["rooms"]) for f in plan["finds"] if not f.get("end"))
                assert gd["passed"] == (gd["room"] + gd["rooms"] < n)
                total += sum(f["n"] for f in plan["finds"] if f.get("end") and f["kind"] in ("moedas", "po"))
            late[fight] = total / 300
        passing = [late[f] for f in range(1, pet.GUARD_MAX + 1) if pet.trip_plan(1, key, calm, 1, hours, None, fight=f)["guard"]["passed"]]
        assert passing and passing == sorted(passing, reverse=True) and passing[-1] > 0
        assert late[pet.GUARD_MAX] == 0  # não passou: nada do fim
        shy = pet.trip_plan(3, key, calm, 1, hours * .6, "sensivel", fight=1)
        assert shy["guard"] is None and not any(f.get("end") for f in shy["finds"])
    def dust(plan):
        return sum(f["n"] for f in plan["finds"] if f["kind"] == "po")

    assert dust(pet.trip_plan(1, "ruinas", calm, 1, 4, None, fight=pet.GUARD_MAX)) == 90
    assert dust(pet.trip_plan(1, "ruinas", calm, 1, 4, None, fight=1)) == 150
    assert dust(pet.trip_plan(1, "ruinas", calm, 1, 2.4, "sensivel")) == 54
    # o cristal continua mais comum que o ovo, no começo e no fim
    for key, t in pet.TRIPS.items():
        for part in (t, t.get("end") or {}):
            if part.get("egg"):
                assert part.get("crystal", 0) >= 4 * part["egg"]


def test_the_guardian_counts_rooms_in_multiples_and_items_count(settings, people):
    """O guardião (08/12/2026, a sugestão #48 da caixa): as salas contam em vezes, como o muro. Quem tem a força dele
    (`hold`) passa numa sala, e cada sala a mais aceita `GUARD_K` vezes menos força, até `GUARD_MAX`: a Trilha fica ao
    alcance de quem tem um centésimo da força da Ilha. O que ele pede para passar a tempo cai com as salas que a viagem
    tem. E o guardião mede o morador com os itens que ele veste: vestido, ele passa mais rápido."""
    for key, g in pet.TRIP_GUARD.items():
        assert pet.guard_rooms_of(key, g["hold"]) == 1 and pet.guard_rooms_of(key, g["hold"] * 10) == 1
        rooms = [pet.guard_rooms_of(key, g["hold"] / pet.GUARD_K ** i) for i in range(pet.GUARD_MAX + 2)]
        assert rooms == sorted(rooms) and rooms[-1] == pet.GUARD_MAX and len(set(rooms)) == pet.GUARD_MAX
        for r in range(1, pet.GUARD_MAX + 1):  # a força que o requisito mostra passa naquelas salas, e um pouco menos não
            assert pet.guard_rooms_of(key, pet.guard_need(key, r)) == r
            assert r == pet.GUARD_MAX or pet.guard_rooms_of(key, pet.guard_need(key, r) * .99) == r + 1
        most = pet.guard_most(key, pet.TRIPS[key]["hours"])
        assert pet.guard_passes(key, pet.TRIPS[key]["hours"], most) and not pet.guard_passes(key, pet.TRIPS[key]["hours"], most + 1)
    holds = [g["hold"] for g in pet.TRIP_GUARD.values()]
    assert holds == sorted(holds) and holds[-1] >= 100 * holds[0]  # a Trilha é a viagem tranquila; a Ilha, a dos mais fortes
    assert pet.guard_need("trilha", pet.guard_most("trilha", 2)) < pet.guard_need("ilha", pet.guard_most("ilha", 8)) / 20
    con, boss, *_ = people
    main = pet.hatch(con, boss.id, None, "Chefe", now=T0)
    patch_state(con, main, **WELL, xp=pet.xp_for(40), level=40, items={"biscoito": 20})
    res = _resident(con, boss.id, main, "Forte", "neutro", T0 + 1, seed=2)
    patch_state(con, res, stats=dict.fromkeys(pet.STATS, 2000))
    bare = pet.guard_force(row_of(con, res), state_of(con, res), "ilha", T0 + 2)
    item = petgear.make(random.Random(5), 3000)
    item.update(rarity="lendario", element=None, kind="luvas")
    iid = petgear.add(con, boss.id, item, "teste", T0)
    pet.act(con, boss.id, "vestir", f"{iid}@{res}", now=T0 + 2)
    assert [i["id"] for i in petgear.worn(con, res)] == [iid] and iid not in [i["id"] for i in petgear.worn(con, main)]
    dressed = pet.guard_force(row_of(con, res), state_of(con, res), "ilha", T0 + 2, petgear.worn(con, res))
    assert dressed > bare
    assert any(w["id"] == res and w["worn"] == [iid] for w in pet.chest(con, boss.id, T0 + 3)["wearers"])
    with pytest.raises(LookupError, match="não mora"):
        pet.act(con, boss.id, "vestir", f"{iid}@999999", now=T0 + 3)
    pet.act(con, boss.id, "tirar", f"{iid}@{res}", now=T0 + 3)
    assert petgear.worn(con, res) == []


def test_the_chest_dot_takes_the_color_of_who_wears_it(settings, people, monkeypatch):
    """A sugestão #23 da caixa: no baú, a bolinha do item na grade é da cor do bichinho que o veste, e o nome dele na
    escolha de quem veste leva a mesma bolinha. A cor é o tom do corpo, com a luz presa na faixa legível (a tinta noite
    clareia na bolinha, senão ela some no tema escuro; a tinta saiu do ateliê, mas o corpo escuro continua clareando)."""
    con, boss, *_ = people
    main = pet.hatch(con, boss.id, None, "Chefe", now=T0)
    patch_state(con, main, **WELL, xp=pet.xp_for(40), level=40, items={"biscoito": 20})
    res = _resident(con, boss.id, main, "Morador", "folha", T0 + 1, seed=3)
    item = petgear.make(random.Random(7), 500)
    item.update(rarity="raro", element=None, kind="luvas")
    iid = petgear.add(con, boss.id, item, "teste", T0)
    pet.act(con, boss.id, "vestir", f"{iid}@{res}", now=T0 + 2)
    wearers = {w["id"]: w for w in pet.chest(con, boss.id, T0 + 3)["wearers"]}
    assert set(wearers) == {main, res}
    light = lambda c: colorsys.rgb_to_hls(*(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)))[1]
    body = {}
    for pid in (main, res):
        row = row_of(con, pid)
        body[pid] = pet._sprite(row, pet._open(row, T0 + 3), ("idle",))["palette"][3]
        assert wearers[pid]["color"][0] == "#" and len(wearers[pid]["color"]) == 7
        assert .41 <= light(wearers[pid]["color"]) <= .69
    if .42 <= light(body[main]) <= .68:
        assert wearers[main]["color"] == body[main]  # conserva a cor quando já é legível
    row = row_of(con, res)
    monkeypatch.setattr(pet.petart, "palette", lambda *a, **k: [None, None, None, "#1a1430"])  # um corpo quase preto
    assert .41 <= light(pet._color(row, pet._open(row, T0 + 3))) <= .69  # clareia até a faixa
    assert iid in wearers[res]["worn"] and iid not in wearers[main]["worn"]


def test_the_guardian_counts_the_residents_hit_and_element(settings, people, monkeypatch):
    """Quantas salas o guardião segura: o morador forte passa numa sala, o fraco leva mais, e o elemento bom contra o
    guardião ajuda (a roda dos monstrinhos). Medido com um guardião pequeno (o de verdade é calibrado pelo mais forte do
    jogo)."""
    monkeypatch.setitem(pet.TRIP_GUARD, "ilha", pet.TRIP_GUARD["ilha"] | {"hold": 28.0})
    con, boss, *_ = people
    main = pet.hatch(con, boss.id, None, "Chefe", now=T0)
    patch_state(con, main, **WELL, xp=pet.xp_for(40), level=40, items={"biscoito": 20})
    weak = _resident(con, boss.id, main, "Fraco", "neutro", T0 + 1, seed=1)
    patch_state(con, weak, stats=dict.fromkeys(pet.STATS, 1))
    strong = _resident(con, boss.id, main, "Forte", "neutro", T0 + 1, seed=2)
    patch_state(con, strong, stats=dict.fromkeys(pet.STATS, 400))
    rooms = lambda pid, key: pet.guard_rooms(row_of(con, pid), state_of(con, pid), key, T0 + 2)
    assert rooms(strong, "ilha") == 1 and rooms(weak, "ilha") > 1 and rooms(weak, "praca") is None
    # o mesmo morador, forte e fraco contra a maré da Ilha
    good = next(el for el in pet.WHEEL if pet.edge(el, "mare") > 0)
    bad = next(el for el in pet.WHEEL if pet.edge(el, "mare") < 0)
    hit = {}
    for el in (good, bad):
        with con:
            con.execute("UPDATE pets SET element = ? WHERE id = ?", (el, weak))
        hit[el] = rooms(weak, "ilha")
    assert hit[good] < hit[bad]


def test_the_trip_plan_lays_out_the_rooms_and_puts_each_find_in_one(monkeypatch):
    """As salas da expedição (o estilo do Pitfall, 20/11/2026): uma a cada meia hora, a primeira fixa, nunca a mesma de
    uma ou de duas salas antes, o mar antes da ilha; cada achado numa sala; o acontecimento da personalidade puxa a sala dele. Tudo sai da
    semente: a mesma viagem dá sempre o mesmo plano."""
    calm = dict.fromkeys(pet.PERSONAS, 0.0)
    for key, t in pet.TRIPS.items():
        for seed in range(40):
            plan = pet.trip_plan(seed, key, calm, 1, t["hours"], None)
            types = [r["type"] for r in plan["rooms"]]
            assert len(types) == round(t["hours"] * 2) and types[0] == pet.TRIP_ROOMS[key]["first"]
            assert all(a != b for a, b in zip(types, types[1:])) and all(0 <= r["variant"] <= 2 for r in plan["rooms"])
            assert all(types[i] != types[i - 2] for i in range(2, len(types)))  # sem o vaivém de duas salas
            assert all(0 < f["room"] < len(types) for f in plan["finds"]) and plan == pet.trip_plan(seed, key, calm, 1, t["hours"], None)
            if key == "ilha":
                land = types.index("chegada")
                sea = set(pet.TRIP_ROOMS["ilha"]["sea"])
                assert set(types[1:land]) <= sea and 1 <= land - 1 <= pet.TRIP_SEA and not set(types[land + 1:]) & sea
    # o cristal e o ovo: só na Ilha, cada um na sala dele; sem vaga na reserva, nada de ovo
    monkeypatch.setitem(pet.TRIPS["ilha"], "crystal", 1.0)
    monkeypatch.setitem(pet.TRIPS["ilha"], "egg", 1.0)
    plan = pet.trip_plan(7, "ilha", calm, 1, 8, None)
    where = {f["kind"]: f["room"] for f in plan["finds"]}
    assert plan["rooms"][where["cristal"]]["type"] == "cristal" and plan["rooms"][where["ovo"]]["type"] == "ninho"
    assert "ovo" not in {f["kind"] for f in pet.trip_plan(7, "ilha", calm, 1, 8, None, egg_ok=False)["finds"]}
    assert not {"cristal", "ovo"} & {f["kind"] for f in pet.trip_plan(7, "ruinas", calm, 5, 4, None)["finds"]}
    assert "acai" not in {f["key"] for s_ in range(200) for f in pet.trip_plan(s_, "ilha", calm, 5, 8, None)["finds"]}  # a energia é escassa
    # a personalidade: o sensível dá meia-volta na última sala; o guloso para na amoreira e come metade do que achou
    shy = pet.trip_plan(3, "trilha", calm | {"sensivel": 1.0}, 1, 2 * .6, "sensivel")
    assert shy["event"] == {"kind": "sensivel", "room": len(shy["rooms"]) - 1} and shy["rooms"][-1]["type"] == "grota"
    glut = pet.trip_plan(3, "trilha", calm | {"guloso": 1.0}, 1, 2, None)
    assert glut["rooms"][glut["event"]["room"]]["type"] == "amoreira" and "guloso" in glut["lines"][0]
    # o visual que a conta já tem não vem de novo
    monkeypatch.setitem(pet.TRIPS["trilha"], "look", 1.0)
    assert "visual" in {f["kind"] for f in pet.trip_plan(3, "trilha", calm, 1, 2, None)["finds"]}
    assert "visual" not in {f["kind"] for f in pet.trip_plan(3, "trilha", calm, 1, 2, None, looks=())["finds"]}


def test_the_trail_brings_medicine_and_all_trips_can_bring_rare_food(settings, people, monkeypatch):
    from cardline import petchest

    chances = {"trilha": .25, "ruinas": .45, "ilha": .65}
    for key, chance in chances.items():
        gives = {f["kind"]: f["chance"] for f in pet.trip_gives(key)}
        assert gives["rara"] == chance
        assert gives.get("remedio") == (.20 if key == "trilha" else None)

    con, boss, *_ = people
    calm = dict.fromkeys(pet.PERSONAS, 0.0)
    monkeypatch.setattr(pet, "personality", lambda seed, state: calm)
    seed = next(n for n in range(100) if random.Random(f"{n}:remedio").random() < .20)
    monkeypatch.setattr(pet.secrets, "randbits", lambda _: seed)
    main = pet.hatch(con, boss.id, None, "Chefe", now=T0)
    patch_state(con, main, **WELL, xp=pet.xp_for(40), level=40, items={})
    resident = _resident(con, boss.id, main, "Faísca", "brasa", T0 + 1, seed=1)
    pet.act(con, boss.id, "expedicao", f"trilha:{resident}", now=T0 + 2)
    trip = state_of(con, resident)["trip"]
    [found] = [f for f in trip["finds"] if f["kind"] == "remedio"]
    assert found["n"] == 1 and found["key"] == "remedio" and not found.get("end")
    seen = pet.view(con, boss.id, boss, now=T0 + 2 + found["room"] * pet.TRIP_ROOM)["pet"]["expeditions"][0]
    assert any(f["label"] == "1 remédio" for f in seen["rooms"][found["room"]]["finds"])
    pet.view(con, boss.id, boss, now=trip["end"] + 1)
    [bag] = petchest.open_place(con, boss.id, "trilha", trip["end"] + 1)
    assert any(f.get("food") == "remedio" and f["n"] == 1 for f in bag["row"])
    pet.view(con, boss.id, boss, now=trip["end"] + 2)
    assert state_of(con, main)["items"]["remedio"] == 1


def test_the_island_can_bring_a_crystal_and_a_wild_egg_and_the_sweep_brings_him_back(settings, people, monkeypatch):
    """Só a Ilha traz, com sorte, um cristal de memória e um ovo selvagem (o ovo do rancho: comum, sem carta), para a
    reserva. A varredura do servidor traz o morador de volta e avisa, mesmo sem ninguém abrir. Mandar uma expedição conta
    no objetivo do dia."""
    con, boss, *_ = people
    calm = dict.fromkeys(pet.PERSONAS, 0.0)
    monkeypatch.setattr(pet, "personality", lambda seed, state: calm)
    monkeypatch.setattr(petgoals, "picks", lambda user_id, now, travel=True: (["expedicao", "treino", "cuidado"], []))
    main = pet.hatch(con, boss.id, None, "Chefe", now=T0)
    patch_state(con, main, **WELL, xp=pet.xp_for(40), level=40, items={"biscoito": 20}, capsules=0, decor_gift=True)
    viajante = _resident(con, boss.id, main, "Brisa", "folha", T0 + 1)
    patch_state(con, viajante, stats=dict.fromkeys(pet.STATS, 400))  # forte: passa pelo guardião numa sala (a sugestão #7)
    for field in ("crystal", "egg", "capsule"):
        monkeypatch.setitem(pet.TRIPS["ilha"], field, 1.0)
    pet.act(con, boss.id, "expedicao", f"ilha:{viajante}", now=T0 + 2)
    assert "mandar 1 expedição" in diary(con, main, "goal")[-1].lower()
    crystals, stashed = petgear.mats(con, boss.id).get("cristal", 0), _stashed(con, boss.id)
    assert pet.sweep(con, now=T0 + 2 + 8 * HOUR) >= 1
    assert petgear.mats(con, boss.id)["cristal"] == crystals + 1 and state_of(con, main)["capsules"] == 1
    # o ovo selvagem fica guardado (03/12/2026, o dono: o ovo precisa ser aberto): ninguém nasce até abrir na chocadeira
    assert _stashed(con, boss.id) == stashed and notes(con, boss.id)[-1] == "Brisa voltou da expedição."
    [laid] = pet.eggs(con, boss.id)
    assert laid["origin"] == "expedicao" and laid["egg"]["frames"]
    assert laid["rarity"] == "comum" and laid["legend"] == 0 and laid["odds"] is None  # sem tabela: o ovo selvagem é sempre comum, e a chocadeira diz
    bag = json.loads(con.execute("SELECT data FROM pet_chests WHERE user_id = ? AND kind = 'trouxa'", (boss.id,)).fetchone()["data"])
    assert bag["egg_ids"] == [laid["id"]]  # a trouxinha guarda o ovo de verdade, para a ficha mostrar o desenho dele
    born = pet.open_egg(con, boss.id, laid["id"], "Selva", now=T0 + 9 * HOUR)
    assert _stashed(con, boss.id) == stashed + 1 and not pet.eggs(con, boss.id)
    assert born["rarity"] == "comum" and born["name"] == "Selva" and born["sprite"] and "ovo selvagem" in diary(con, born["pet"], "born")[-1]
    with pytest.raises(ValueError):
        pet.open_egg(con, boss.id, laid["id"], None, now=T0 + 9 * HOUR)  # o mesmo ovo não abre duas vezes
    pet.rename_reserve(con, boss.id, born["pet"], "Selvagem")  # o nome depois da revelação, na reserva
    assert con.execute("SELECT name FROM pets WHERE id = ?", (born["pet"],)).fetchone()["name"] == "Selvagem"
    with pytest.raises(LookupError):
        pet.rename_reserve(con, boss.id, main, "Outro")  # o ativo não está na reserva: ele muda pelo nome de sempre
    assert "um cristal de memória" in diary(con, main, "trip")[-1] and not state_of(con, viajante).get("trip")


def test_the_expedition_joins_the_daily_draw_from_the_21st_for_who_has_residents():
    """O desafio do dia (a ideia do dono): mandar uma expedição entra no sorteio de 21/11/2026 em diante, e só para quem
    tem morador. Antes, o sorteio é o de sempre: os objetivos de um dia não mudam no meio dele."""
    from datetime import datetime
    old = datetime(2026, 11, 20, 12).timestamp()
    keys = sorted(k for k in petgoals.DAILY if k not in ("expedicao", "girar") and k not in petgoals.DAY_ITEMS)  # o giro entra só em 24/11, e os itens em 21/12
    for uid in range(1, 40):
        assert REAL_PICKS(uid, old)[0] == random.Random(f"objetivos:{uid}:2026-11-20").sample(keys, petgoals.PICK)
    days = [datetime(2026, 11, 21 + d, 12).timestamp() for d in range(9)]
    drawn = [REAL_PICKS(uid, t, True)[0] for uid in range(1, 30) for t in days]
    assert any("expedicao" in d for d in drawn) and all(len(d) == petgoals.PICK == len(set(d)) for d in drawn)
    assert not any("expedicao" in REAL_PICKS(uid, t, False)[0] for uid in range(1, 30) for t in days)


def test_the_pipeline_leaves_the_goals_and_the_item_goals_come_in_with_the_week_53():
    """O primeiro corte do bichinho para fora do cardline (20/12/2026, o dono: "parar de ter missão de rodar pipeline, troca
    pro algo com os itens"): a pipeline sai do sorteio do dia e da semana em `ITEMS_FROM`, e entram os itens, os chefões e
    as compras na feira. Antes, o sorteio é o de sempre: os objetivos de um dia (e de uma semana) não mudam no meio dele."""
    from datetime import datetime
    before = [datetime(2026, 12, d, 12).timestamp() for d in range(21, 28)]  # a semana 52, de 21 a 27/12
    after = [datetime(2026, 12, 28, 12).timestamp() + d * DAY for d in range(14)]
    # o dia da troca é a segunda que abre a semana da troca: a pipeline da semana conta até o fim dela (`pipeline_counts` lê o dia)
    first = datetime.fromisoformat(petgoals.ITEMS_FROM)
    assert first.weekday() == 0 and petgoals._week(first.timestamp() + 12 * 3600) == petgoals.ITEMS_WEEK
    old = [REAL_PICKS(uid, t) for uid in range(1, 80) for t in before]
    assert "pipeline" in {k for d, _ in old for k in d} and "pipeline" in {k for _, w in old for k in w}
    assert not {k for d, w in old for k in d + w} & (set(petgoals.DAY_ITEMS) | set(petgoals.WEEK_ITEMS))
    new = [REAL_PICKS(uid, t) for uid in range(1, 80) for t in after]
    days, weeks = {k for d, _ in new for k in d}, {k for _, w in new for k in w}
    assert "pipeline" not in days | weeks
    assert set(petgoals.DAY_ITEMS) <= days and set(petgoals.WEEK_ITEMS) <= weeks
    assert all(len(d) == len(set(d)) == petgoals.PICK == len(w) == len(set(w)) for d, w in new)
    # o manual e a página falam só dos que seguem no sorteio; a pipeline conta só até o dia da troca
    assert "pipeline" not in petgoals.current(petgoals.DAILY) + petgoals.current(petgoals.WEEKLY)
    assert petgoals.pipeline_counts(before[-1]) and not petgoals.pipeline_counts(after[0])
    from cardline import petmanual
    text = petmanual._objetivos()
    assert "Terminar" not in text and "Elevar o nível de 1 item" in text and "Lutar na Reunião dos Filhos" in text
    assert "noite" not in petgoals.WEEKLY  # um objetivo preso às duas horas do sábado não fecha para quem joga pouco


def test_raising_an_item_trying_the_forge_and_buying_at_each_stall_count_for_the_goals(settings, people, monkeypatch):
    """Os objetivos dos itens e da feira (20/12/2026, o dono: "elevar lvl de item" e "comprar item em cada casa feirante,
    uma pra cada menos ateliê"): elevar, cada tentativa da forja e a compra em cada barraca contam; o ateliê não tem."""
    con, boss, *_ = people
    monkeypatch.setattr(petgoals, "picks", lambda user_id, now, travel=True: (["elevar", "forja", "quitanda"], ["elevar"]))
    monkeypatch.setattr(petgear, "ROLL", lambda: 0.0)  # a forja dá certo (a tentativa conta de qualquer jeito)
    pid = pet.hatch(con, boss.id, None, "Bigorna", now=T0)
    patch_state(con, pid, **WELL, coins=1_000_000, xp=pet.xp_for(30))

    def put(rarity, level):
        return petgear.add(con, boss.id, petgear.make(random.Random(level), level) | {"rarity": rarity, "kind": "elmo"}, "teste", T0)
    with con:
        item, _fuel = put("raro", 20), put("comum", 40)
        petgear.give(con, boss.id, "po", 10_000)
    pet.act(con, boss.id, "elevar", str(item), now=T0 + 1)
    goals = state_of(con, pid)["goals"]
    assert goals["n_day"]["elevar"] == goals["n_week"]["elevar"] == 1 and goals["paid_day"] == ["elevar"]
    assert goals["paid_week"] == []  # a semana pede cinco
    pet.act(con, boss.id, "forjar", str(item), now=T0 + 2)
    assert state_of(con, pid)["goals"]["paid_day"] == ["elevar"]  # a forja pede duas tentativas
    pet.act(con, boss.id, "forjar", str(item), now=T0 + 3)
    assert state_of(con, pid)["goals"]["paid_day"] == ["elevar", "forja"]
    pet.act(con, boss.id, "ir", "feira", now=T0 + 4)
    coins = state_of(con, pid)["coins"]
    pet.act(con, boss.id, "comprar", "biscoito", now=T0 + 5)
    pet.act(con, boss.id, "comprar", "remedio", now=T0 + 6)
    pet.act(con, boss.id, "ferreiro", "0", now=T0 + 7)
    st = state_of(con, pid)
    assert {k: st["goals"]["n_day"].get(k) for k in ("quitanda", "boticario", "ferreiro")} == {"quitanda": 1, "boticario": 1, "ferreiro": 1}
    assert st["goals"]["paid_day"] == ["elevar", "forja", "quitanda"]
    spent = pet.ITEMS["biscoito"]["price"] + pet.ITEMS["remedio"]["price"] + petgear.price(pet.market(con, boss.id, now=T0 + 8)["smith"][0])
    assert st["coins"] == coins - spent + petgoals.DAY_COINS + petgoals.DAY_BONUS  # a quitanda fechou os três de hoje
    # cada comida e remédio tem a barraca dele; o que o ateliê vende (o baú, o rastro) não tem objetivo
    assert {pet.stall_of(k) for k in ("pimenta", "iguaria", "bolo", pet.RARE_OF["brasa"])} == {"quitanda"}
    assert {pet.stall_of(k) for k in ("remedio", "remedio_forte", "tonico", "guarana", "acai")} == {"boticario"}
    assert pet.stall_of("racao") is None and "atelie" not in petgoals.DAILY


def test_fighting_a_boss_counts_for_the_goals_when_its_prize_comes(settings, people):
    """Lutar contra um chefão (20/12/2026, o dono: "participar dos eventos ou chefes"): conta quando o prêmio sai, caindo ou
    não (bater é participar), uma vez por chefão."""
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Escudo", now=T0)
    patch_state(con, pid, **WELL)
    end = T0 + HOUR
    with con:
        con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, done, sync_v) VALUES (7, 'praca', 0, 100, ?, ?, ?, 1)",
                    (petdefense._iso(T0), petdefense._iso(end), T0 + 600))  # caiu
        con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at) VALUES (8, 'praca', 50, 100, ?, ?)",
                    (petdefense._iso(T0), petdefense._iso(end)))  # foi embora de pé
        for slot in (7, 8):
            con.execute("INSERT INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos) VALUES (?, ?, ?, 10, 0)", (slot, boss.id, pid))
    for t in (end + 60, end + 120):  # pagar de novo não conta de novo
        with con:
            st = state_of(con, pid)
            petdefense.collect_boss(con, row_of(con, pid), st, t)
            pet._save(con, row_of(con, pid), st, t)
    goals = state_of(con, pid)["goals"]
    assert goals["n_day"]["chefao"] == goals["n_week"]["chefao"] == 2


def test_each_place_has_its_weather_and_each_element_likes_some(settings, people, monkeypatch):
    # o tempo é do lugar e do trecho de três horas: o mesmo para todo mundo, e cada lugar com o seu clima
    seen = {place: {pet.weather(place, T0 + k * pet.WEATHER_STEP) for k in range(200)} for place in pet.PLACES}
    assert pet.weather("praia", T0) == pet.weather("praia", T0 + 60) and len(seen["praca"]) > 1
    assert "neve" not in seen["vulcao"] and "calor" not in seen["pico"] and seen["gruta"] <= set(pet.CLIMATE["gruta"])
    assert pet.weather_like("mare", "chuva") == 1 and pet.weather_like("brasa", "chuva") == -1 and pet.weather_like("neutro", "chuva") == 0
    # na chuva, a Maré se alegra (a alegria cai menos e ela descansa mais) e a Brasa murcha; na defesa, bate mais forte quem gosta
    monkeypatch.setattr(pet, "weather", lambda place, ts: "chuva")
    base = pet._fresh(dict.fromkeys(pet.STATS, 60), T0, 1) | {"joy": 80.0, "energy": 40.0, "place": "praia"}
    wet, dry = pet.advance(dict(base), T0 + 6 * HOUR, "mare"), pet.advance(dict(base), T0 + 6 * HOUR, "brasa")
    assert wet["joy"] > dry["joy"] and wet["energy"] > dry["energy"]
    row = {"id": 1, "user_id": 1, "name": "X", "seed": 1}
    likes = petdefense.fighter(row | {"element": "mare"}, base, None, T0, True, "praia")["dmg"]
    hates = petdefense.fighter(row | {"element": "brasa"}, base, None, T0, True, "praia")["dmg"]
    assert likes > hates
    # à toa, quem não gosta se esconde; a tela diz o tempo, até quando e se ele gosta
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, None, "Gota", now=T0)
    with con:
        con.execute("UPDATE pets SET element = 'mare' WHERE id = ?", (pet_id,))
    patch_state(con, pet_id, **WELL, aff={"mare": 20.0})
    view = pet.view(con, boss.id, boss, now=T0 + 1)["pet"]
    assert view["scene"]["weather"]["key"] == "chuva" and view["scene"]["weather"]["like"] == 1 and view["habits"]["weather"] == 1
    fire = pet.habits({"id": 1, "seed": 1, "element": "brasa"}, base, T0)["acts"]
    water = pet.habits({"id": 1, "seed": 1, "element": "mare"}, base, T0)["acts"]
    assert fire["esconder"] > water["esconder"] and water["brincar"] > fire["brincar"]


def test_the_event_boss_comes_for_everyone_and_pays_who_hit_it(settings, people, monkeypatch):
    from cardline import petlook
    # o chefão: um lugar a cada seis horas, por três, o mesmo para todo mundo (nunca no rancho)
    windows = [petdefense.boss_at(T0 + k * 600) for k in range(200)]
    on = [b for b in windows if b]
    assert on and len(on) < len(windows) and all(b["place"] != "rancho" and b["end"] - b["start"] == petdefense.BOSS_STAY for b in on)
    assert petdefense.boss_at(on[0]["start"] + 1) == on[0]
    # as batidas tiram a vida (de todo mundo) e contam para cada conta; quando cai, os dois recebem pela parte do dano
    con, boss_user, friend, third = people
    mine = pet.hatch(con, boss_user.id, None, "Fogo", now=T0)
    theirs = pet.hatch(con, third.id, None, "Raio", now=T0)
    fixed = {"slot": 7, "place": "praca", "start": T0, "end": T0 + 3 * HOUR, **petdefense.BOSSES["praca"]}
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: fixed if T0 <= ts < T0 + 3 * HOUR else None)
    # Um evento aberto antes da escala comum ainda paga na unidade antiga.
    con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at) VALUES (?, ?, 1000, 1000, ?, ?)",
                (fixed["slot"], fixed["place"], petdefense._iso(fixed["start"]), petdefense._iso(fixed["end"])))
    with con:
        boss_hit(con, row_of(con, mine), "praca", 700.0, 7, T0 + 60)
        boss_hit(con, row_of(con, theirs), "praca", 200.0, 2, T0 + 120)
        boss_hit(con, row_of(con, mine), "vulcao", 900.0, 9, T0 + 130)  # em outro lugar: nada
    assert petdefense.boss_life(con, fixed)["hp"] == 100 and petdefense.boss_life(con, fixed)["done"] is None
    with con:
        boss_hit(con, row_of(con, theirs), "praca", 300.0, 3, T0 + 180)
    assert petdefense.boss_life(con, fixed)["done"] == T0 + 180 and "caiu" in notes(con, boss_user.id)[-1]
    with con:
        boss_hit(con, row_of(con, mine), "praca", 500.0, 5, T0 + 240)  # depois de cair, não conta
    assert con.execute("SELECT dmg FROM pet_boss_hits WHERE user_id = ?", (boss_user.id,)).fetchone()[0] == 700
    assert "baú" in notes(con, boss_user.id)[-1]  # o aviso diz que o prêmio já vai (a luta ao vivo contou o dano de todos)
    # o prêmio sai logo depois da queda (`BOSS_SETTLE` é zero desde 08/12/2026), pela parte do total gravado
    coins = state_of(con, mine)["coins"]
    settled = T0 + 180 + petdefense.BOSS_SETTLE + 1
    patch_state(con, mine, **WELL, at=settled)
    view = pet.view(con, boss_user.id, boss_user, now=settled)
    after = state_of(con, mine)
    assert after["coins"] == coins + 60 + round(240 * 700 / 1200) and after["items"]["bolo"] >= 1
    assert petgear.mats(con, boss_user.id).get("nectar", 0) == 0  # o chefão de evento não dá mais néctar (17/11/2026)
    assert "caiu" in diary(con, mine, "boss")[-2] and petlook.owned(con, boss_user.id) & set(petdefense.BOSS_LOOKS)
    assert "58% da participação" in diary(con, mine, "boss")[-2]
    # o relato da luta, logo depois do prêmio (05/12/2026, o dono: "deveria ser semelhante ao que fez pros três aqui [...]
    # pra qualquer outro chefe"): quantos lutaram, a queda com a hora, quem mais bateu, quem mais fez combos e a parte dele
    tale = diary(con, mine, "boss")[-1]
    assert tale.startswith("O relato da Gosmatriz na Praça") and "2 bichinhos lutaram." in tale and "A queda: a Gosmatriz às " in tale
    assert "Quem mais participou: Fogo (58% da participação) e Raio (42% da participação)." in tale and "Quem mais fez combos: Fogo (7) e Raio (5)." in tale
    assert tale.endswith("Fogo: 58% da participação, 7 combos.")
    assert view["pet"]["event"]["down"] and view["pet"]["event"]["mine"] == {"dmg": 700, "combos": 7}
    assert view["pet"]["event"]["total"] == 1200
    pet.view(con, boss_user.id, boss_user, now=settled + 100)
    assert len(diary(con, mine, "boss")) == 2  # o prêmio e o relato, uma vez só
    # o que foi embora sem cair só deixa a linha no diário, depois da janela
    other = {"slot": 8, "place": "praia", "start": T0 + DAY, "end": T0 + DAY + 3 * HOUR, **petdefense.BOSSES["praia"]}
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: other if other["start"] <= ts < other["end"] else None)
    with con:
        boss_hit(con, row_of(con, theirs), "praia", 100.0, 1, T0 + DAY + 60)
    patch_state(con, theirs, **WELL, at=T0 + DAY + 4 * HOUR)
    pet.view(con, third.id, third, now=T0 + DAY + 4 * HOUR)
    assert "foi embora" in diary(con, theirs, "boss")[-2]
    left = re.search(r"com (\d+)% da vida", diary(con, theirs, "boss")[-2]).group(1)
    assert f"No fim, o Kraken foi embora com {left}% da vida." in diary(con, theirs, "boss")[-1]  # o relato bate com o aviso


def test_the_event_boss_prize_follows_the_record_of_the_place_and_the_share_of_the_damage(settings, people, monkeypatch):
    """O prêmio do chefão de evento (20/12/2026, o dono: "escalar o prêmio por o maior lvl do local do evento e também fazer a
    fração por participação algo semelhante ao que fizemos com covil"; e em 21/12: "a ideia desse PR não é aumentar a quantidade
    de ouro que entra"): as moedas cheias são a defesa da conta no recorde do lugar pelo tempo em que o chefão segurou o lugar,
    metade garantida e metade pela parte justa do dano (a parte vezes quem bateu). A sala toda nunca leva mais que as defesas
    paradas. Nunca menos que o prêmio fixo de antes. O recorde de outro lugar não conta."""
    # a tabela: no nível 300, uma hora subindo a defesa rende 36 rodadas de 31 moedas
    assert petdefense.defense_hour(300) == 1116 and petdefense.defense_hour(5000) == 1116 and petdefense.defense_hour(0) == 36
    assert petdefense.event_cut(0) == .5 and petdefense.event_cut(.12) == pytest.approx(.56) and petdefense.event_cut(1) == 1
    assert petdefense.event_cut(.25, 4) == 1 and petdefense.event_cut(.125, 4) == .75 and petdefense.event_cut(-1, 4) == .5
    # quem fez a parte dele (um quarto numa sala de quatro) leva a defesa inteira do tempo parado; nunca mais que ela
    hour = petdefense.event_prize(300, .25, 3600, 4)
    assert hour == {"coins": 1116, "xp": 120, "cut": 1.0}
    for share in (.1, .25, .6, 1.0):
        for n in (1, 3, 6):
            assert petdefense.event_prize(300, share, 2400, n)["coins"] <= round(1116 * 2400 / 3600)
    # a sala toda junta, em qualquer divisão do dano, leva no máximo as defesas paradas de todos
    for parts in ((.25, .25, .25, .25), (.7, .1, .1, .1), (.97, .01, .01, .01)):
        paid = sum(petdefense.event_prize(300, s, 2400, 4)["coins"] for s in parts)
        assert paid <= 4 * round(1116 * 2400 / 3600)
    # o tempo conta: o chefão que cai depressa paga menos, e o que fica além da janela não paga mais que ela
    assert petdefense.event_prize(300, .25, 600, 4)["coins"] < petdefense.event_prize(300, .25, 2400, 4)["coins"]
    assert petdefense.event_prize(300, .25, 10 * 3600, 4) == petdefense.event_prize(300, .25, petdefense.BOSS_STAY, 4)
    # quem bate mais leva mais, no mesmo nível; quem tem o recorde maior leva mais, com a mesma parte
    assert petdefense.event_prize(300, .14, 2400, 4)["coins"] > petdefense.event_prize(300, .10, 2400, 4)["coins"]
    assert petdefense.event_prize(100, .12, 2400, 4)["coins"] < petdefense.event_prize(300, .12, 2400, 4)["coins"]
    # o piso: o recorde baixo (ou nenhum) paga as moedas de antes
    assert petdefense.event_prize(0, .12, 2400, 4)["coins"] == 60 + round(240 * .12)
    assert petdefense.event_prize(0, 0)["xp"] == 60
    # a conta: o recorde dela na Praça (onde o chefão caiu) manda; o do Vulcão, não
    con, boss_user, friend, third = people
    mine = pet.hatch(con, boss_user.id, None, "Fogo", now=T0)
    theirs = pet.hatch(con, third.id, None, "Raio", now=T0)
    with con:
        for place, best in (("praca", 300), ("vulcao", 2000)):
            d = petdefense.load(con, boss_user.id, place, T0)
            d.update(level=best, best=best)
            petdefense.store(con, d, T0)
    fixed = {"slot": 7, "place": "praca", "start": T0, "end": T0 + 3 * HOUR, **petdefense.BOSSES["praca"]}
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: fixed if T0 <= ts < T0 + 3 * HOUR else None)
    con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at) VALUES (?, ?, 1000, 1000, ?, ?)",
                (fixed["slot"], fixed["place"], petdefense._iso(fixed["start"]), petdefense._iso(fixed["end"])))
    with con:
        boss_hit(con, row_of(con, mine), "praca", 120.0, 2, T0 + 60)
        boss_hit(con, row_of(con, theirs), "praca", 880.0, 9, T0 + 120)
    assert petdefense.boss_life(con, fixed)["done"] == T0 + 120
    before = state_of(con, mine)
    with con:
        st = state_of(con, mine)
        assert petdefense.collect_boss(con, row_of(con, mine), st, T0 + 121)
        pet._save(con, row_of(con, mine), st, T0 + 121)
    after = state_of(con, mine)
    want = petdefense.event_prize(300, .12, 120, 2)  # o chefão ficou 2 minutos, e duas contas bateram
    assert want["coins"] < petdefense.defense_hour(300) and want["cut"] == .62
    assert after["coins"] - before["coins"] == want["coins"] and after["xp"] - before["xp"] == want["xp"]
    chest = json.loads(con.execute("SELECT data FROM pet_chests WHERE user_id = ? AND kind = 'chefao'", (boss_user.id,)).fetchone()[0])
    assert (chest["coins"], chest["xp"], chest["worth"], chest["cut"]) == (want["coins"], want["xp"], 300, .62)
    told = diary(con, mine, "boss")[-2]
    assert "12% da participação" in told and "recorde da Praça (nível 300)" in told and "62% do prêmio cheio" in told
    # quem não tem recorde na Praça leva o piso, com a parte dele
    with con:
        st = state_of(con, theirs)
        coins = st["coins"]
        petdefense.collect_boss(con, row_of(con, theirs), st, T0 + 121)
    assert st["coins"] - coins == petdefense.event_prize(0, .88, 120, 2)["coins"] == 60 + round(240 * .88)


def test_a_pet_that_arrives_too_close_to_the_fall_is_told_why_it_did_not_hit(settings, people, monkeypatch):
    con, boss_user, friend, third = people
    mine = pet.hatch(con, boss_user.id, None, "Fogo", now=T0)
    theirs = pet.hatch(con, third.id, None, "Raio", now=T0)
    fixed = {"slot": 7, "place": "praca", "start": T0, "end": T0 + 3 * HOUR, **petdefense.BOSSES["praca"]}
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: fixed if T0 <= ts < T0 + 3 * HOUR else None)
    # Um evento aberto antes da escala comum ainda paga na unidade antiga.
    con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at) VALUES (?, ?, 1000, 1000, ?, ?)",
                (fixed["slot"], fixed["place"], petdefense._iso(fixed["start"]), petdefense._iso(fixed["end"])))
    fall = T0 + 600
    with con:
        boss_hit(con, row_of(con, theirs), "praca", 500.0, 3, fall - 100)  # vivo ainda: ninguém chega tarde
    patch_state(con, mine, **WELL, place="praca", stay={"at": fall - 60, "finds": 0}, at=fall - 50)
    assert pet.view(con, boss_user.id, boss_user, now=fall - 50)["pet"]["event"]["late"] is None
    with con:
        boss_hit(con, row_of(con, theirs), "praca", 2000.0, 5, fall)
    assert petdefense.boss_life(con, fixed)["done"] == fall
    # chegou um minuto antes da queda: a primeira rodada (100 s depois da chegada) só viria depois dela
    patch_state(con, mine, **WELL, place="praca", stay={"at": fall - 60, "finds": 0}, at=fall + 30)
    event = pet.view(con, boss_user.id, boss_user, now=fall + 30)["pet"]["event"]
    assert event["down"] and event["mine"] is None
    assert event["late"] == {"arrived": petdefense._iso(fall - 60), "first": petdefense._iso(fall + 40), "fell": petdefense._iso(fall)}
    # chegou com tempo de sobra (e não bateu por outro motivo), em outro lugar ou olhando o bichinho de outra conta: sem o aviso
    patch_state(con, mine, **WELL, place="praca", stay={"at": fall - 300, "finds": 0}, at=fall + 30)
    assert pet.view(con, boss_user.id, boss_user, now=fall + 30)["pet"]["event"]["late"] is None
    patch_state(con, mine, **WELL, place="vulcao", stay={"at": fall - 60, "finds": 0}, at=fall + 30)
    assert pet.view(con, boss_user.id, boss_user, now=fall + 30)["pet"]["event"]["late"] is None
    patch_state(con, mine, **WELL, place="praca", stay={"at": fall - 60, "finds": 0}, at=fall + 30)
    assert pet.view(con, boss_user.id, third, now=fall + 30)["pet"]["event"]["late"] is None
    # quem bateu não precisa do aviso
    with con:
        con.execute("INSERT INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos) VALUES (7, ?, ?, 10, 1)", (boss_user.id, mine))
    assert pet.view(con, boss_user.id, boss_user, now=fall + 30)["pet"]["event"]["late"] is None


def test_the_defense_of_a_place_runs_on_its_own_and_friends_who_are_there_help(settings, people, monkeypatch):
    con, boss, friend, third = people
    monkeypatch.setattr(petdefense, "BOOST_DROP", 1.0)  # o guaraná em todo nível novo (e o açaí em todo chefão)
    monkeypatch.setattr(petdefense, "ACAI_BOSS", 1.0)
    pet_id = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    patch_state(con, pet_id, **WELL)
    assert pet.view(con, boss.id, boss, now=T0)["pet"]["scene"]["defense"] is None  # o rancho é a casa: sem defesa
    pet.act(con, boss.id, "ir", "praca", now=T0)
    assert pet.view(con, boss.id, boss, now=T0 + 1)["pet"]["scene"]["defense"] == {"level": 1, "best": 0}
    # uma hora depois: as rodadas que couberam, cada nível novo com moedas, e o resumo do que rendeu
    coins = state_of(con, pet_id)["coins"]
    out = petdefense.view(con, boss, T0 + HOUR)["defense"]
    assert out["best"] >= 3 and out["level"] == out["best"] + 1 and state_of(con, pet_id)["coins"] > coins
    assert out["away"]["levels"] == out["best"] and out["away"]["coins"] > 0 and out["log"]
    boosts = {i["key"]: i["n"] for i in out["away"]["items"] if i["key"] in pet.ENERGY_ITEMS}
    assert boosts.get("guarana", 0) + boosts.get("acai", 0) == out["best"] and boosts.get("acai", 0) == out["best"] // 10
    assert petdefense.view(con, boss, T0 + HOUR)["defense"]["away"] is None  # visto uma vez, o resumo zera
    assert out["replay"]["level"] == out["level"] and out["replay"]["tracks"] and out["team"][0]["mine"]
    # o muro: com o mesmo time ele não passa, e segura o último nível, que rende um pouco a cada dez rodadas
    wall = petdefense.view(con, boss, T0 + 3 * HOUR)["defense"]
    held = petdefense.view(con, boss, T0 + 6 * HOUR)["defense"]
    assert held["holding"] and held["level"] == wall["level"] and held["away"]["coins"] > 0 and held["away"]["levels"] == 0
    # dormindo e sozinho, a defesa espera
    patch_state(con, pet_id, sleep_until=T0 + 9 * HOUR, energy=10.0)
    asleep = petdefense.view(con, boss, T0 + 8 * HOUR)["defense"]
    assert asleep["away"] is None and asleep["level"] == held["level"]
    # a outra conta (perfil público) leva um bichinho forte para a praça: ele ajuda o dono a passar do muro
    theirs = pet.hatch(con, third.id, None, "Trovão", now=T0)
    patch_state(con, theirs, **WELL)
    patch_state(con, theirs, stats=dict.fromkeys(pet.STATS, 400))
    pet.act(con, third.id, "ir", "praca", now=T0 + 9 * HOUR)
    patch_state(con, pet_id, sleep_until=0.0, food=90.0, joy=90.0)
    helped = petdefense.view(con, boss, T0 + 11 * HOUR)["defense"]
    assert [f["name"] for f in helped["team"]] == ["Bolota", "Trovão"] and helped["best"] > held["best"] + 5
    assert any(i["source"].startswith("defesa:praca:") for i in pet.chest(con, boss.id, now=T0 + 11 * HOUR)["items"])  # o chefão
    # quem ajudou ganha uma moeda por nível, quando o dono dele olha
    before = state_of(con, theirs)["coins"]
    pet.view(con, third.id, third, now=T0 + 11 * HOUR)
    assert state_of(con, theirs)["coins"] - before >= helped["best"] - held["best"]
    assert any("ajudou" in line for line in diary(con, theirs, "assist"))
    # a varredura do servidor anda a defesa sem ninguém olhar; ir embora para a conta, e o recorde fica
    best = helped["best"]
    pet.sweep(con, now=T0 + 13 * HOUR)
    swept = petdefense.load(con, boss.id, "praca")
    assert swept["best"] >= best and swept["since"] > T0 + 12 * HOUR
    pet.act(con, boss.id, "ir", "rancho", now=T0 + 13 * HOUR)
    gone = petdefense.load(con, boss.id, "praca")
    assert gone["since"] is None and petdefense.view(con, boss, T0 + 20 * HOUR)["records"]["praca"]["best"] == gone["best"]


def test_deleting_the_account_takes_the_pet_the_diary_and_the_battles(settings, people):
    con, boss, friend, third = people
    pet.hatch(con, boss.id, None, "Bolota", now=T0)
    theirs = pet.hatch(con, third.id, None, "Trovão", now=T0)
    pet.battle(con, third, pet.active(con, boss.id)["id"], now=T0)
    pet.cheer(con, boss, theirs, now=T0)
    accounts.delete(settings, con, third.id)
    assert [r[0] for r in con.execute("SELECT name FROM pets")] == ["Bolota"]
    assert {r[0] for r in con.execute("SELECT user_id FROM pet_gear")} == {boss.id}  # o baú dela foi junto
    assert con.execute("SELECT COUNT(*) FROM pet_battles").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM pet_events WHERE user_id = ?", (third.id,)).fetchone()[0] == 0
    assert pet.view(con, boss.id, boss, now=T0)["pet"]["name"] == "Bolota"  # o do dono segue inteiro


def test_the_schema_49_and_50_migrations_create_the_pet_tables_and_the_place(tmp_path):
    path = tmp_path / "antigo.db"
    db.connect(path).close()
    raw = sqlite3.connect(path)  # o banco da versão 48: sem o bichinho
    raw.executescript("DROP TABLE pet_battles; DROP TABLE pet_events; DROP TABLE pets; PRAGMA user_version = 48;")
    raw.close()
    con = db.connect(path)
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
    assert {r[1] for r in con.execute("PRAGMA table_info(pets)")} >= {"user_id", "name", "element", "seed", "state", "retired_at", "place"}
    assert {r[1] for r in con.execute("PRAGMA table_info(pet_events)")} >= {"pet_id", "kind", "ref", "text", "link"}
    assert {r[1] for r in con.execute("PRAGMA table_info(pet_battles)")} >= {"a_pet", "b_pet", "winner", "log"}
    con.close()
    # o banco da versão 49: o bichinho da primeira versão, sem o lugar
    raw = sqlite3.connect(path)
    raw.executescript("""
        ALTER TABLE pets DROP COLUMN place;
        INSERT INTO users(id, email, name, created_at) VALUES (1, 'dono@teste.dev', 'Dono', '2026-11-01T10:00:00-03:00');
        INSERT INTO pets(user_id, name, element, seed, born_at, state, updated_at)
            VALUES (1, 'Antigo', 'brasa', 7, '2026-11-01T10:00:00-03:00', '{"stats": {}}', '2026-11-01T10:00:00-03:00');
        PRAGMA user_version = 49;""")
    raw.close()
    con = db.connect(path)
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION >= 50
    assert tuple(con.execute("SELECT name, place FROM pets").fetchone()) == ("Antigo", "rancho")
    db.connect(path).close()  # a migração pode rodar de novo
    # o banco da versão 50: sem o baú de equipamentos
    raw = sqlite3.connect(path)
    raw.executescript("DROP TABLE pet_gear; PRAGMA user_version = 50;")
    raw.close()
    con = db.connect(path)
    assert {r[1] for r in con.execute("PRAGMA table_info(pet_gear)")} >= {"user_id", "kind", "shape", "rarity", "level", "pet_id"}
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION >= 51
    con.close()
    # o banco da versão 51: sem a defesa dos lugares
    raw = sqlite3.connect(path)
    raw.executescript("DROP TABLE pet_defense; DROP TABLE pet_assists; PRAGMA user_version = 51;")
    raw.close()
    con = db.connect(path)
    assert {r[1] for r in con.execute("PRAGMA table_info(pet_defense)")} >= {"user_id", "place", "level", "best", "since", "state"}
    assert {r[1] for r in con.execute("PRAGMA table_info(pet_assists)")} >= {"helper_pet", "owner_user", "levels", "paid"}
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION >= 52
    con.close()
    # o banco da versão 52: sem o gacha (a reserva, as pipelines usadas e as cartas travadas)
    raw = sqlite3.connect(path)
    raw.executescript("""
        DROP TABLE pet_pulls; DROP TABLE pet_cards; ALTER TABLE pets DROP COLUMN stash;
        UPDATE pets SET run_id = 7;
        PRAGMA user_version = 52;""")
    raw.close()
    con = db.connect(path)
    assert "stash" in {r[1] for r in con.execute("PRAGMA table_info(pets)")}
    assert [tuple(r) for r in con.execute("SELECT run_id, cards, rarity FROM pet_pulls")] == [(7, "[]", "comum")]  # a pipeline de antes já foi usada
    assert {r[1] for r in con.execute("PRAGMA table_info(pet_cards)")} >= {"user_id", "card_id", "pet_id"}
    con.close()
    # o banco da versão 53: sem o visual comprado
    raw = sqlite3.connect(path)
    raw.executescript("DROP TABLE pet_looks; PRAGMA user_version = 53;")
    raw.close()
    con = db.connect(path)
    assert {r[1] for r in con.execute("PRAGMA table_info(pet_looks)")} >= {"user_id", "key", "at"}
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION >= 54
    con.close()
    # o banco da versão 54: sem os chefões de evento
    raw = sqlite3.connect(path)
    raw.executescript("DROP TABLE pet_bosses; DROP TABLE pet_boss_hits; PRAGMA user_version = 54;")
    raw.close()
    con = db.connect(path)
    assert {r[1] for r in con.execute("PRAGMA table_info(pet_bosses)")} >= {"slot", "place", "hp", "hp_max", "done"}
    assert {r[1] for r in con.execute("PRAGMA table_info(pet_boss_hits)")} >= {"slot", "user_id", "dmg", "combos", "paid"}
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION >= 55
    con.close()
    # o banco da versão 55: sem os itens do rancho
    raw = sqlite3.connect(path)
    raw.executescript("DROP TABLE pet_decor; PRAGMA user_version = 55;")
    raw.close()
    con = db.connect(path)
    assert {r[1] for r in con.execute("PRAGMA table_info(pet_decor)")} >= {"user_id", "key", "copies", "slot", "at"}
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION >= 56
    con.close()
    # o banco da versão 56: o baú sem o efeito gravado nem o refino, e sem o pó da forja
    raw = sqlite3.connect(path)
    raw.executescript("""DROP TABLE pet_mats; ALTER TABLE pet_gear RENAME TO old_gear;
        CREATE TABLE pet_gear (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, kind TEXT NOT NULL, shape INTEGER NOT NULL,
            rarity TEXT NOT NULL, level INTEGER NOT NULL, element TEXT, seed INTEGER NOT NULL, pet_id INTEGER, found_at TEXT NOT NULL, source TEXT);
        DROP TABLE old_gear;
        INSERT INTO pet_gear(user_id, kind, shape, rarity, level, element, seed, found_at) VALUES (1, 'luvas', 0, 'epico', 10, NULL, 13, '2026-11-15');
        PRAGMA user_version = 56;""")
    raw.close()
    con = db.connect(path)
    assert {r[1] for r in con.execute("PRAGMA table_info(pet_gear)")} >= {"effect", "refine"}
    assert {r[1] for r in con.execute("PRAGMA table_info(pet_mats)")} >= {"user_id", "key", "n"}
    old = con.execute("SELECT * FROM pet_gear").fetchone()
    assert (old["effect"], old["refine"], petgear.effect(old)) == (None, 0, "passo")  # o item de antes fica com o efeito que tinha
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION >= 57
    db.connect(path).close()


def test_builds_tank_strike_and_arcane_reach_the_arena_and_the_defense():
    """A ligação dos arquétipos: o talento e o efeito do item chegam na luta e mudam o que acontece nela."""
    base = pet._fresh(dict.fromkeys(pet.STATS, 100), T0, 1) | WELL
    row = {"id": 1, "user_id": 1, "name": "A", "element": "mare", "seed": 7}
    plain = petarena.fighter(row, base, [], T0)
    tank = petarena.fighter(row, base | {"talents": ["espinhos", "casca", "gelo", "provocar", "vigor"]}, [], T0)
    assert tank["thorns"] > 0 and tank["guard"] > 0 and tank["chill"] > 0 and tank["taunt"] and tank["hp_max"] > plain["hp_max"]
    strike = petarena.fighter(row, base | {"talents": ["firme", "sangria", "letal"]}, [], T0)
    assert strike["dmg"] > plain["dmg"] and strike["splash"] < plain["splash"] and strike["bleed"] and strike["critdmg"] and strike["disrupt"]
    arcane = petarena.fighter(row, base | {"talents": ["canalizar", "vastidao", "eco_arcano"], "paths": {"30": "vidente"}}, [], T0)
    assert arcane["splash"] > plain["splash"] and arcane["dmg"] < plain["dmg"] and arcane["radius"] > 1 and arcane["echo"]
    # na luta: o golpe comum no tanque volta em espinhos (e não o poder), sangra, e quem bate de perto fica lento
    duel = [petarena.fighter(row | {"id": 1}, base | {"talents": ["firme", "firme", "sangria"]}, [], T0),
            petarena.fighter(row | {"id": 2, "seed": 8}, base | {"talents": ["espinhos", "espinhos", "gelo"]}, [], T0)]
    _, rp = petarena.brawl(duel, [0, 1], T0, 3)
    thorns = [s for s in rp["shots"] if s[4] == 9]
    assert thorns and all(s[1] == 1 and s[2] == 0 for s in thorns)  # do tanque para quem bateu
    assert {m[2] for m in rp["fx"] if m[3] == 1} >= {"bleed"} and {m[2] for m in rp["fx"] if m[3] == 0} >= {"slow"}
    assert all(any(h[0] == s[0] and h[1] == 0 and h[4] in (0, 1, 6, 8) for h in rp["shots"]) for s in thorns)  # só o golpe comum volta
    # na defesa: a sangria e o eco chegam no posto
    post = petdefense.fighter(row, base | {"talents": ["sangria", "eco_arcano", "vastidao", "letal"], "place": "praca"}, None, T0, True, "praca")
    assert post["bleed"] and post["echo"] and post["radius"] > 1 and post["critdmg"]
    res = petdefense.simulate("praca", 40, [post], record=True)  # no nível em que o golpe não mata de uma vez
    assert any(f[2] == "bleed" for m in res["tracks"] for f in m["fx"])
    # o efeito do item novo vem da lista de agora e fica gravado; o de antes, da semente na lista de então
    new = {"kind": "luvas", "shape": 0, "rarity": "lendario", "level": 20, "element": None, "seed": 4}
    assert petgear.effect(new) == "egide" and petgear.effect(new | {"effect": None}) == "dragao" and petgear.EFFECTS["egide"]["build"] == "tanque"
    # as escolhas que saíram da oferta continuam valendo em quem as tem
    assert "sentinela" not in petpower.PATHS[30]["options"] and petpower.mods(["sentinela"])["reach"] == 1.4


def test_map_types_and_survival_where_the_waves_bite_the_pets_and_the_tank_holds():
    """Na caça, os monstros mordem os bichinhos. No Forte, mordem o Ovo."""
    assert (petdefense.map_type("praca"), petdefense.map_type("forte"), petdefense.map_type("bosque"), petdefense.map_type("abismo")) == (
        "sobrevivencia", "centro", "sobrevivencia", "sobrevivencia")  # todo lugar é de caça desde 09/12/2026, menos o Forte
    base = pet._fresh(dict.fromkeys(pet.STATS, 100), T0, 1) | WELL
    row = {"id": 1, "user_id": 1, "name": "A", "element": "mare", "seed": 7}
    plain = petdefense.fighter(row, base | {"place": "bosque"}, None, T0, True, "bosque")
    assert plain["hp"] > 0 and plain["defense"] == 100
    res = petdefense.simulate("bosque", 16, [plain], record=True)
    assert res["survival"] and res["bites"] and res["post_hp"] == [round(plain["hp"])]
    assert res["passed"] == (res["post_downs"][0] is None and res["leaks"] <= res["survivor_limit"])
    assert res["lives_max"] == 1
    assert all(len(t["keys"]) and 0 <= t["lane"] < len(petdefense.SURV_LANES) for t in res["tracks"])
    # quem cai não bate mais: nenhum golpe dele depois da queda
    hard = petdefense.simulate("bosque", 40, [plain], record=True)
    assert not hard["passed"] and hard["post_downs"][0] is not None
    assert not any(s[0] > hard["post_downs"][0] and s[1] == 0 for s in hard["shots"] if s[4] in (0, 1, 3))
    # o tanque que provoca leva as mordidas do time, devolve em espinhos e aguenta mais
    tank = petdefense.fighter(row | {"id": 2, "seed": 8}, base | {"place": "bosque", "talents": ["provocar", "espinhos", "casca", "vigor"]},
                              None, T0, False, "bosque")
    assert tank["taunt"] and tank["hp"] > plain["hp"]
    duo = petdefense.simulate("bosque", 12, [plain, tank], record=True)
    bitten = Counter(b[2] for b in duo["bites"] if b[1] >= 0)
    assert bitten[1] > bitten[0] and any(s[4] == 9 and s[1] == 1 for s in duo["shots"])  # as mordidas vão nele, e os espinhos voltam
    fort = petdefense.simulate("forte", 12, [plain], record=True)
    assert not fort["bites"] and "survivor_limit" not in fort  # no Forte eles mordem o cristal


def test_the_hunt_uses_the_best_defense_still_standing_at_the_end(monkeypatch):
    place = "bosque"
    state = pet._fresh(dict.fromkeys(pet.STATS, 100), T0, 1) | WELL | {"place": place}
    row = {"id": 1, "user_id": 1, "name": "A", "element": "mare", "seed": 7}
    fighter = petdefense.fighter(row, state, None, T0, True, place)
    fighter |= {"hp": 1e12, "defense_stat": 0, "defense": 1000, "dmg": 1e5, "splash": 1e5}
    spec = petdefense.MONSTERS["gosma"]
    early = petdefense._monster("gosma", spec, 1, 0.0, "folha", None)
    late = petdefense._monster("gosma", spec, 1e10, 30.0, "folha", None)
    monkeypatch.setattr(petdefense, "roster", lambda *_: [early] * 10 + [late] * 10)

    alone = petdefense.simulate(place, 1, [fighter])
    assert alone["lives"] == 1 and alone["leaks"] == 10 and alone["survivor_limit"] == 9 and not alone["passed"]
    tank = fighter | {"pet": 2, "owner": False, "defense_stat": 150}
    team = petdefense.simulate(place, 1, [fighter, tank], record=True)
    assert team["leaks"] == team["survivor_limit"] == 10 and team["passed"]
    left = petdefense.simulate(place, 1, [fighter, tank], record=True, inputs=[(55, "sai", 1)], shared=True)
    assert left["survivor_limits"] == [[0, 2, 10], [55, 1, 9]]
    assert left["leaks"] == 10 and not left["passed"]
    assert [petdefense.hunt_limit(stat, 65) for stat in (0, 150, 450, 1000, 2000, 5000, 10000, 100000)] == [9, 10, 12, 13, 15, 17, 19, 24]
    assert petdefense.hunt_limit(10000, 13) == 6


def test_the_combo_share_stays_finite_with_huge_item_power(monkeypatch):
    """O poder dos itens cresce em exponencial: um bichinho com itens perto do nível 4.800 tem o poder perto de 1e155, e a
    fatia de cada um no combo (o estouro vezes o poder dele) passava de 1e308 e virava infinito na sala de todos. A
    página levava um 500 em `GET /api/pet/defense` (14/12/2026)."""
    place = "praca"
    state = pet._fresh(dict.fromkeys(pet.STATS, 100), T0, 1) | WELL | {"place": place}
    fighters = [petdefense.fighter({"id": i + 1, "user_id": i + 1, "name": "A", "element": el, "seed": i}, state, None, T0, i == 0, place)
                | {"dmg": 1e154, "splash": 1e155, "reach": 100, "every": every, "rate": 5.0}
                for i, (el, every) in enumerate((("folha", 4), ("rocha", 1)))]
    spec = petdefense.MONSTERS["gosma"]
    monkeypatch.setattr(petdefense, "roster", lambda *_: [petdefense._monster("gosma", spec, 1e200, 2.0 * i, "brasa", None) for i in range(10)])
    res = petdefense.simulate(place, 1, fighters, record=True, shared=True, seed="x")
    assert res["combos"] and all(0 < b["combo"] < float("inf") for b in res["by_post"])
    json.dumps(res, allow_nan=False)


@pytest.mark.parametrize("place", ["bosque", "abismo"])
def test_survival_hunters_leave_the_center_and_keep_every_fighter(place):
    base = pet._fresh(dict.fromkeys(pet.STATS, 100), T0, 1) | WELL | {"place": place}
    fighters = [
        petdefense.fighter({"id": i + 1, "user_id": i + 1, "name": "A", "element": "mare", "seed": i},
                          base, None, T0, i == 0, place)
        for i in range(8)
    ]
    fighters[-1]["reach"] = 100
    res = petdefense.simulate(place, 12, fighters, record=True)
    assert res["lives_max"] == len(fighters)
    assert len(res["hunter_paths"]) == len(fighters)
    assert all(path[0][1:] != path[1][1:] for path in res["hunter_paths"])
    assert any(shot[1] >= 4 and shot[3] > 0 for shot in res["shots"])
    silent = petdefense.simulate(place, 12, fighters)
    for key in ("kills", "lives", "passed", "combos"):
        assert silent[key] == res[key]


def test_survival_hunters_take_different_routes_even_with_one_target(monkeypatch):
    place = "bosque"
    state = pet._fresh(dict.fromkeys(pet.STATS, 100), T0, 1) | WELL | {"place": place}
    row = {"id": 1, "user_id": 1, "name": "A", "element": "mare", "seed": 7}
    first = petdefense.fighter(row, state, None, T0, True, place)
    other = first | {"pet": 2, "owner": False}
    monster = petdefense._monster("gosma", petdefense.MONSTERS["gosma"], 300, 0.0, "folha", None)
    monkeypatch.setattr(petdefense, "roster", lambda *_: [monster | {"lane": 0}])
    monkeypatch.setattr(petdefense, "survival_start", lambda _: (0.0, 0.0))
    res = petdefense.simulate(place, 1, [first, other], record=True)
    a, b = res["hunter_paths"]
    assert a[0] == b[0] and a[1][2] > 0 > b[1][2]  # saem juntos e escolhem lados diferentes
    assert {shot[1] for shot in res["shots"] if shot[3] > 0} == {0, 1}
    assert res["passed"] and res["kills"] == 1

    # Mesmo podendo acertar desde a largada, um caçador frágil continua avançando e pode cair.
    fragile = first | {"reach": 100, "hp": 10, "dmg": 1}
    lost = petdefense.simulate(place, 1, [fragile], record=True)
    assert lost["shots"] and lost["bites"] and not lost["passed"]


def test_the_forge_refines_up_to_15_and_from_the_tenth_a_failure_can_break_the_item(settings, people, monkeypatch):
    con, boss, friend, third = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, **WELL, coins=10 ** 7)
    item = {"kind": "luvas", "shape": 0, "rarity": "epico", "level": 10, "element": None, "seed": 1}
    with con:
        gid = petgear.add(con, boss.id, item, "teste", T0)
        petgear.give(con, boss.id, "po", 10 ** 5)
    rolls = []
    monkeypatch.setattr(petgear, "ROLL", lambda: rolls.pop(0))
    refine = lambda: con.execute("SELECT refine FROM pet_gear WHERE id = ?", (gid,)).fetchone()  # noqa: E731
    forge = lambda arg=None: pet.act(con, boss.id, "forjar", arg or str(gid), now=T0 + 1)  # noqa: E731
    for n in range(1, 6):  # até o +5 nunca falha (o sorteio nem pesa)
        rolls[:] = [.999]
        forge()
        assert refine()["refine"] == n
    rolls[:] = [.95]  # o +6 tem 90%: falhou, volta um +
    assert "voltou para o +4" in forge()["text"] and refine()["refine"] == 4
    with con:
        con.execute("UPDATE pet_gear SET refine = 9 WHERE id = ?", (gid,))
    rolls[:] = [.9, .1]  # o +10 tem 50%: falhou, e a quebra veio
    assert "se partiu" in forge()["text"] and refine() is None
    assert "se partiu tentando o +10" in diary(con, pid, "gear")[-1]
    # com a pedra de proteção, a falha só volta um +, e a pedra se gasta
    with con:
        gid = petgear.add(con, boss.id, item, "teste", T0)
        con.execute("UPDATE pet_gear SET refine = 11 WHERE id = ?", (gid,))
        petgear.give(con, boss.id, "pedra", 1)
    rolls[:] = [.9]
    assert "A pedra de proteção segurou" in forge(f"{gid}:pedra")["text"] and refine()["refine"] == 10
    assert petgear.mats(con, boss.id)["pedra"] == 0
    rolls[:] = [.9, .9]  # sem pedra, falhou mas não partiu: volta um
    assert "voltou para o +9" in forge(f"{gid}:pedra")["text"]
    # o baú cheio: o item novo vira pó (e nada some sem aviso)
    with con:
        for k in range(petgear.CHEST - 1):
            petgear.add(con, boss.id, item | {"seed": k + 5}, "teste", T0)
    before = petgear.mats(con, boss.id)["po"]
    with con:
        assert petgear.full(con, boss.id) and petgear.add(con, boss.id, item, "teste", T0) is None
    assert petgear.mats(con, boss.id)["po"] == before + petgear.scrap_po(item)


def test_the_pace_items_only_from_bosses_rarer_and_a_legible_power(settings, people):
    """O ritmo: o item só cai no chefão (de dez em dez), cresce menos que o monstrinho, é mais raro e tem garantia."""
    assert petdefense.GEAR_DROP == 0 and petgear.GROWTH < petdefense.GROWTH
    total = sum(r["weight"] for r in petgear.RARITIES.values())
    assert petgear.RARITIES["epico"]["weight"] / total == pytest.approx(.015) and petgear.RARITIES["lendario"]["weight"] / total == pytest.approx(.0015)
    assert (petgear.rating(1.0), petgear.rating(10.0), petgear.rating(3.2e9)) == (0, 10, 95)
    con, boss, friend, third = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    row, state = row_of(con, pid), state_of(con, pid)
    d = {"user_id": boss.id, "place": "praca", "level": 1, "best": 0, "state": {}}
    fighters = [petdefense.fighter(row, state | {"place": "praca"}, None, T0, True, "praca")]
    gift = len(petgear.items(con, boss.id))  # o presente de quem choca o primeiro ovo
    with con:
        for level in range(1, 10):  # os níveis comuns não dão item
            petdefense._reward(con, row, state, d | {"level": level}, fighters, T0 + level)
        assert len(petgear.items(con, boss.id)) == gift
        for k in range(petgear.PITY):  # de dez em dez, o chefão dá; a garantia traz o épico
            petdefense._reward(con, row, state, d | {"level": 10 * (k + 1)}, fighters, T0 + 100 + k)
    rarities = [i["rarity"] for i in petgear.items(con, boss.id)][gift:]
    assert len(rarities) == petgear.PITY and {"epico", "lendario"} & set(rarities)


def test_the_nectar_is_rare_only_on_the_hundreds_first_time_and_in_the_diamond_league(settings, people, monkeypatch):
    """O néctar (17/11/2026): da defesa, só o chefão de cem em cem níveis, na primeira vez da temporada, com 10%; da liga,
    a divisão Diamante. Vai para a conta."""
    from cardline import petleague
    con, boss, friend, third = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    row, state = row_of(con, pid), state_of(con, pid)
    fighters = [petdefense.fighter(row, state | {"place": "praca"}, None, T0, True, "praca")]
    monkeypatch.setattr(petdefense, "NECTAR_BOSS", 1.0)  # a sorte no máximo: só a regra decide
    with con:
        for level in range(10, 100, 10):  # os chefões de dez em dez não dão mais
            petdefense._reward(con, row, state, {"user_id": boss.id, "place": "praca", "level": level, "best": level - 1, "state": {}}, fighters, T0 + level)
        assert petgear.mats(con, boss.id)["nectar"] == 0
        # o 100 já passado nesta temporada (o recorde é maior) não dá de novo
        petdefense._reward(con, row, state, {"user_id": boss.id, "place": "praca", "level": 100, "best": 140, "state": {}}, fighters, T0 + 200)
        assert petgear.mats(con, boss.id)["nectar"] == 0
        petdefense._reward(con, row, state, {"user_id": boss.id, "place": "praca", "level": 100, "best": 99, "state": {}}, fighters, T0 + 300)
    assert petgear.mats(con, boss.id)["nectar"] == 1 and "nectar" not in state["items"]
    assert "néctar dourado" in con.execute("SELECT text FROM pet_events WHERE pet_id = ? AND kind = 'gear' ORDER BY id DESC", (pid,)).fetchone()[0]
    # a liga diária (23/11/2026): o néctar só a cada dez dias cheios, inteiro
    monkeypatch.setattr(petleague, "START", T0 - 60 * DAY)
    monkeypatch.setattr(petleague, "BACK", 30)
    start, _ = petleague.bounds(T0 + DAY)
    with con:
        for d in range(petleague.NECTAR_EVERY):  # dez dias cheios (quatro vitórias por dia: 12 pontos)
            for k in range(4):
                con.execute("INSERT INTO pet_battles(at, a_pet, b_pet, a_user, b_user, winner, log) VALUES (?, ?, 0, ?, ?, 'a', '{}')",
                            (pet._iso(start - (d + 1) * DAY + HOUR + k * 60), pid, boss.id, friend.id))
    patch_state(con, pid, **WELL)
    pet.view(con, boss.id, boss, now=start + HOUR)
    assert petgear.mats(con, boss.id)["nectar"] == 2 and petleague.full_days(con, boss.id) == petleague.NECTAR_EVERY


def test_items_are_born_under_the_pet_level_cap_and_the_wall_keeps_dropping(settings, people, monkeypatch):
    """O teto (17/11/2026, a ideia do dono): o item nasce no máximo em 5 × o nível do bichinho, da temporada 1 em diante.
    Segurando o muro, o item continua caindo, no nível mais alto que o teto deixa (a fronteira conta)."""
    con, boss, friend, third = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, xp=pet.xp_for(20))  # nível 20: o teto é 20 × CAP_K
    top = petgear.CAP_K * 20
    row, state = row_of(con, pid), state_of(con, pid)
    assert petgear.cap(20, T0) == top and petgear.cap(20, petgear.CAP_FROM - 1) is None  # antes de ligar, sem teto
    fighters = [petdefense.fighter(row, state | {"place": "praca"}, None, T0, True, "praca")]
    gift = len(petgear.items(con, boss.id))
    with con:
        petdefense._reward(con, row, state, {"user_id": boss.id, "place": "abismo", "level": 300, "best": 299, "state": {}}, fighters, T0)
        petdefense._reward(con, row, state, {"user_id": boss.id, "place": "praca", "level": 40, "best": 39, "state": {}}, fighters, T0 + 1)
        petdefense._reward(con, row, state, {"user_id": boss.id, "place": "praca", "level": 400, "best": 399, "state": {}}, fighters, petgear.CAP_FROM - 10)
    levels = [i["level"] for i in petgear.items(con, boss.id)][gift:]
    assert levels == [min(370, top), 40, 400]  # o 370 do Abismo para no teto; o 40 fica; antes da régua, sem teto
    # o saque no muro: com a sorte no máximo, cada `FARM_EVERY` rodadas segurando dá um item, do recorde + a fronteira, até o teto
    monkeypatch.setattr(petdefense, "FARM_GEAR_CAP", 1.0)
    d = {"user_id": boss.id, "place": "pantano", "level": 31, "best": 30, "state": {}}
    with con:
        assert petdefense._farm(con, row, state, d, 2 * petdefense.FARM_EVERY, T0 + 5)
    farmed = [i for i in petgear.items(con, boss.id) if i["source"] == "defesa:pantano:30:muro"]
    assert len(farmed) == 2 and {i["level"] for i in farmed} == {30 + petdefense.REGIONS["pantano"]["start"]}


def test_elevate_carries_a_refined_epic_up_with_a_lower_rarity_fuel(settings, people):
    """Elevar: o épico refinado sobe para o nível do comum, incomum ou raro mais alto do baú, do mesmo tipo, que some; o
    refino e o efeito ficam. O épico e o lendário nunca viram combustível, e outro tipo também não (18/11/2026)."""
    con, boss, friend, third = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, coins=10_000)
    def put(rarity, level, kind="elmo"):
        item = petgear.make(random.Random(level), level) | {"rarity": rarity, "kind": kind}
        return petgear.add(con, boss.id, item, "teste", T0)
    with con:
        epic, high_epic, fuel_low, fuel_high = put("epico", 40), put("lendario", 200), put("raro", 90), put("comum", 150)
        put("comum", 400, "botas")  # mais alto, mas de outro tipo: não serve
        con.execute("UPDATE pet_gear SET refine = 7, effect = 'furia' WHERE id = ?", (epic,))
        petgear.give(con, boss.id, "po", 100)
    view = {i["id"]: i for i in pet.chest(con, boss.id, now=T0)["items"]}
    assert view[epic]["elevate"]["fuel"] == fuel_high and view[epic]["elevate"]["to"] == 150  # o comum mais alto; o lendário não
    assert view[high_epic]["elevate"] is None  # nada mais alto que ele
    info = view[epic]["elevate"]
    out = pet.act(con, boss.id, "elevar", str(epic), now=T0 + 1)
    after = petgear.own(con, boss.id, epic)
    assert (after["level"], after["refine"], after["effect"]) == (150, 7, "furia") and "subiu do nível 40 para o 150" in out["text"]
    assert con.execute("SELECT 1 FROM pet_gear WHERE id = ?", (fuel_high,)).fetchone() is None
    assert petgear.mats(con, boss.id)["po"] == 100 - info["po"] and state_of(con, pid)["coins"] == 10_000 - info["coins"]
    # sem combustível mais alto do mesmo tipo, o recado diz o que falta e onde ele cai
    with pytest.raises(ValueError, match="Falta combustível: .*pede elmo .*Onde cai mais: Pedreira"):
        pet.act(con, boss.id, "elevar", str(epic), now=T0 + 2)
    assert pet.chest(con, boss.id, now=T0 + 2)["pulls"]["elmo"] == ["Pedreira"]



def test_elevate_costs_dust_by_the_levels_it_gains():
    """O pó do elevar acompanha o salto (19/11/2026): subir mil níveis custa bem mais que subir vinte, e o lendário mais
    que o épico. Antes era quase o mesmo, e as seis peças chegavam ao teto com o pó de umas horas."""
    def item(rarity, level):
        return petgear.make(random.Random(level), level) | {"id": level, "rarity": rarity, "kind": "elmo", "level": level}
    epic, legend, small, big = item("epico", 100), item("lendario", 100), item("comum", 120), item("comum", 1100)
    one, many = petgear.elevate_info(epic, small)["po"], petgear.elevate_info(epic, big)["po"]
    assert one > 0 and many >= 40 * one  # o salto de mil níveis paga cada trecho
    assert petgear.elevate_info(legend, big)["po"] > many  # o lendário custa mais

def test_elevate_dust_weighs_the_destination_level():
    """O mesmo salto custa mais no nível alto (19/11/2026): 100 níveis até o 200, o 800 e o 5.000 não valem o mesmo, sem
    teto no peso (o épico do 1.490 ao 1.560 custava 80 de pó, e o dono achou barato). As moedas seguem o preço do
    ferreiro: o item mais alto pede mais."""
    low, high, top = (petgear.elevate_po("epico", 100, t) for t in (200, 800, 5000))
    assert low < high < top
    item = {"rarity": "epico", "level": 1490}
    near, far = ({"id": 9, "level": lv, "rarity": "raro", "kind": "elmo", "shape": 0, "element": None, "seed": 1} for lv in (1500, 1560))
    a, b = (petgear.elevate_info(item | {"kind": "elmo"}, f) for f in (near, far))
    assert b["coins"] > a["coins"]
    # a raridade baixa paga menos pelo mesmo salto (o dono: o lendário fica como está, o épico um pouco menos, o resto bem menos)
    cost = {r: petgear.elevate_info({"rarity": r, "level": 1490}, far) for r in petgear.ORDER}
    for low, high in zip(petgear.ORDER, petgear.ORDER[1:]):
        assert cost[low]["po"] < cost[high]["po"] and cost[low]["coins"] < cost[high]["coins"]
    assert cost["lendario"]["po"] == petgear.elevate_po("lendario", 70, 1560) == round(15 * 4 * (1 + 1560 / 400))


def test_refining_to_scrap_never_pays_back_the_dust():
    """Refinar e desmontar não rende pó (19/11/2026): o desmanche devolve só uma parte do pó que o refino gastou. Antes,
    o lendário ia ao +1 por 15 de pó e desmontava com 50 a mais."""
    for rarity in petgear.ORDER:
        spent = 0
        for n in range(1, petgear.REFINE_MAX + 1):
            spent += petgear.PO_COST[rarity] * n
            gained = petgear.scrap_po({"rarity": rarity, "refine": n}) - petgear.scrap_po({"rarity": rarity, "refine": 0})
            assert 0 <= gained < spent
        assert petgear.scrap_po({"rarity": rarity, "refine": 10}) > petgear.scrap_po({"rarity": rarity, "refine": 0})


def test_scrapping_many_items_at_once_pays_each_and_refuses_what_is_in_use(settings, people):
    """O desmanche em lote (19/11/2026, o dono): vários itens de uma vez, cada um com o pó e as moedas de um só. O item
    vestido na lista recusa o lote inteiro, e nada some."""
    con, boss, friend, third = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, coins=0)
    start = {i["id"] for i in petgear.items(con, boss.id)}  # o que ele já tem (o presente de quando nasce) fica fora
    with con:
        ids = [petgear.add(con, boss.id, petgear.make(random.Random(n), 50 + n) | {"rarity": r}, "teste", T0)
               for n, r in enumerate(("comum", "incomum", "raro", "epico"))]
    rows = [petgear.own(con, boss.id, i) for i in ids]
    po, coins = sum(petgear.scrap_po(r) for r in rows[:3]), sum(petgear.scrap_value(r) for r in rows[:3])
    pet.act(con, boss.id, "vestir", str(ids[3]), now=T0 + 1)
    with pytest.raises(ValueError, match="em uso"):
        pet.act(con, boss.id, "desmontar", ",".join(map(str, ids)), now=T0 + 2)
    assert len(petgear.items(con, boss.id)) == len(start) + 4
    out = pet.act(con, boss.id, "desmontar", ",".join(map(str, ids[:3])), now=T0 + 3)
    assert "3 itens viraram" in out["text"] and {i["id"] for i in petgear.items(con, boss.id)} == start | {ids[3]}
    assert petgear.mats(con, boss.id)["po"] == po and state_of(con, pid)["coins"] == coins
    with pytest.raises(LookupError):  # o item de outra conta não entra no lote
        pet.act(con, boss.id, "desmontar", f"{ids[3]},999999", now=T0 + 4)


def test_each_place_is_the_source_of_one_kind_of_gear():
    """O farm com alvo (18/11/2026): o lugar com elemento dá o tipo dele na maioria das vezes, e cada um dos outros fica
    raro; o lugar sem elemento dá de tudo. É o que faz valer rodar pelos lugares."""
    def share(element, kind, n=600):
        rng = random.Random(3)
        fav = petgear.favored(element)
        return sum(petgear.make(rng, 50, 0, None, None, fav)["kind"] == kind for _ in range(n)) / n
    assert share("raio", "botas") > .7 and share("raio", "luvas") < .08
    assert .1 < share(None, "botas") < .25
    assert set(petgear.pulled_by("botas")) == {pet.PLACES["pico"]["label"], pet.PLACES["cidadela"]["label"]}


def test_the_tree_reset_is_the_elixir_of_forgetting_sold_once_a_week(settings, people):
    """O refazer da árvore virou o Elixir do esquecimento (14/12/2026, o dono): o boticário vende um por semana por conta, em
    qualquer nível, e beber devolve os pontos e abre as escolhas únicas de novo. Nenhum bichinho nasce com refazer grátis."""
    from cardline import petshop, pettalents
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    assert "free_reset" not in state_of(con, pid)["talent_tree"]
    patch_state(con, pid, **WELL, xp=pet.xp_for(20), level=20, coins=petshop.POTIONS[petshop.ESQUECER][2] + 10, place="feira",
                paths={"10": "furia", "20": "estouro"})
    for arg in ("firme:1", "firme:2"):
        pet.act(con, boss.id, "talento", arg, now=T0)
    with pytest.raises(ValueError, match="não tem Elixir do esquecimento"):
        pet.act(con, boss.id, "refazer", None, now=T0)
    respec = pet.view(con, boss.id, boss, now=T0)["pet"]["talents"]["respec"]
    assert respec["have"] == 0 and respec["week"]
    pet.act(con, boss.id, "elixir", petshop.ESQUECER, now=T0 + 1)
    with pytest.raises(pet.Limit, match="um Elixir do esquecimento por semana"):
        pet.act(con, boss.id, "elixir", petshop.ESQUECER, now=T0 + 2)
    assert state_of(con, pid)["coins"] == 10 and petgear.mats(con, boss.id)[petshop.ESQUECER] == 1
    pet.act(con, boss.id, "refazer", "pago", now=T0 + 3)  # o modo de antes vem junto e não muda nada
    state = state_of(con, pid)
    assert state["talents"] == [] and state["paths"] == {} and pettalents.available(state, 20) == pettalents.earned(20)
    assert petgear.mats(con, boss.id)[petshop.ESQUECER] == 0
    with pytest.raises(ValueError, match="não há o que refazer"):
        pet.act(con, boss.id, "refazer", None, now=T0 + 4)


def test_the_elixir_of_the_mold_moves_only_the_invested_by_talent_and_nature(settings, people):
    """O Elixir do molde (14/12/2026, o dono, a opção A): o que veio ao nascer e o que os níveis deram ficam; o investido
    volta em treinos pela taxa da força de onde sai (o talento vezes o que a natureza puxa ou segura) e entra pela taxa da
    força de destino. Um por semana no boticário, por conta."""
    from cardline import petshop
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Molde", now=T0)
    with con:
        con.execute("UPDATE pets SET element = 'brasa' WHERE id = ?", (pid,))  # a brasa puxa a força e segura a defesa
    price = petshop.POTIONS[petshop.MOLDE][2]
    born = state_of(con, pid)["stats"]
    stats = dict(born) | {"forca": born["forca"] + 300, "vida": born["vida"] + 100}
    patch_state(con, pid, **WELL, stats=stats, born_stats=born, coins=price, place="feira")
    row, state = row_of(con, pid), state_of(con, pid)
    rates = pet.remold_rates(row, state)
    talent = pet.aptitude(row["seed"], state.get("rarity", "comum"))
    assert rates["forca"] == pytest.approx(talent["forca"] * pet.PULL) and rates["defesa"] == pytest.approx(talent["defesa"] * pet.DAMP)
    view = pet.view(con, boss.id, boss, now=T0)["pet"]["molde"]
    units = 300 / rates["forca"] + 100 / rates["vida"]
    assert view["units"] == pytest.approx(units, abs=.01) and view["have"] == 0
    assert {x["key"]: x["invested"] for x in view["stats"]} == dict.fromkeys(pet.STATS, 0) | {"forca": 300, "vida": 100}
    with pytest.raises(ValueError, match="não tem Elixir do molde"):
        pet.act(con, boss.id, "molde", "defesa:1", now=T0)
    pet.act(con, boss.id, "elixir", petshop.MOLDE, now=T0 + 1)
    with pytest.raises(ValueError, match="números inteiros"):
        pet.act(con, boss.id, "molde", "sorte:1", now=T0 + 2)
    out = pet.act(con, boss.id, "molde", "defesa:3,velocidade:1", now=T0 + 3)
    got = state_of(con, pid)["stats"]
    assert got["forca"] == born["forca"] and got["vida"] == born["vida"]  # o nascer fica
    assert got["defesa"] == born["defesa"] + round(units * .75 * rates["defesa"])
    assert got["velocidade"] == born["velocidade"] + round(units * .25 * rates["velocidade"])
    assert "Elixir do molde" in out["text"] and petgear.mats(con, boss.id)[petshop.MOLDE] == 0
    # de volta para onde estava: os mesmos pontos, porque a conta anda pelos treinos (a diferença é só o arredondamento)
    with con:
        petgear.give(con, boss.id, petshop.MOLDE, 1)
    back = pet.remold_view(con, row_of(con, pid), state_of(con, pid), T0)["units"]
    pet.act(con, boss.id, "molde", f"forca:{round(300 / rates['forca'] * 1000)},vida:{round(100 / rates['vida'] * 1000)}", now=T0 + 4)
    got = state_of(con, pid)["stats"]
    assert back == pytest.approx(units, abs=sum(.5 / r for r in rates.values()))  # meio ponto por força, no arredondamento
    assert abs(got["forca"] - stats["forca"]) <= 1 and abs(got["vida"] - stats["vida"]) <= 1 and got["defesa"] == born["defesa"]


def test_each_talent_has_its_own_attributes_and_branches_at_rank_five(settings, people):
    from cardline import pettalents
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Faísca", now=T0)
    patch_state(con, pid, **WELL, xp=pet.xp_for(268), level=268)
    base = state_of(con, pid)

    def act(action, arg):
        return pet.act(con, boss.id, action, arg, now=T0)

    with pytest.raises(ValueError, match="grau II"):
        act("atributo_talento", "firme:1:forca")
    for arg in ("firme:1", "firme:2"):
        act("talento", arg)
    with pytest.raises(ValueError, match="O grau"):
        act("talento", "firme:2")
    with pytest.raises(ValueError, match="primeiro nó"):
        act("talento", "firme:3")
    act("atributo_talento", "firme:1:forca")
    with pytest.raises(ValueError, match="grau III"):
        act("atributo_talento", "firme:2:destreza")
    with pytest.raises(ValueError, match="só pode ser escolhida no grau V"):
        act("talento", "firme:3:corte")
    act("talento", "firme:3")
    with pytest.raises(ValueError, match="segundo nó"):
        act("talento", "firme:4")
    act("atributo_talento", "firme:2:destreza")
    act("talento", "firme:4")
    with pytest.raises(ValueError, match="versões do grau V"):
        act("talento", "firme:5")
    for rank in (1, 2):
        act("talento", f"letal:{rank}")
    with pytest.raises(ValueError, match="primeiro nó de atributo deste talento"):
        act("talento", "letal:3")
    act("talento", "firme:5:corte")
    state, row = state_of(con, pid), row_of(con, pid)
    assert pettalents.spent(state) == 9 and state["stats"] == base["stats"]
    assert pettalents.stats(state)["forca"] == base["stats"]["forca"] + 3
    assert pettalents.stats(state)["destreza"] == base["stats"]["destreza"] + 5
    assert petdefense.fighter(row, state, [], T0, True, "praca")["bleed"] > 0
    assert petarena.fighter(row, state, [], T0)["bleed"] > 0
    view = pet.view(con, boss.id, boss, now=T0)["pet"]
    assert (view["talents"]["tree"]["cap"], view["talents"]["tree"]["available"], view["talents"]["tree"]["next"]) == (80, 44, 270)
    assert next(s for s in view["stats"] if s["key"] == "forca")["tree_bonus"] == 3


def test_saved_unique_choices_activate_in_order_and_open_again_after_the_reset(settings, people):
    from cardline import pettalents

    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Vigia", now=T0)
    saved = {"10": "guarda", "20": "estouro"}
    patch_state(con, pid, **WELL, xp=pet.xp_for(90), level=90, paths=saved)

    def act(action, arg):
        return pet.act(con, boss.id, action, arg, now=T0)

    for action, arg in (("talento", "casca:1"), ("talento", "casca:2"), ("atributo_talento", "casca:1:defesa"),
                        ("talento", "casca:3"), ("atributo_talento", "casca:2:defesa"), ("talento", "casca:4"), ("talento", "casca:5")):
        act(action, arg)
    with pytest.raises(ValueError, match="atributo anterior"):
        act("atributo_talento", "casca:4:defesa")
    act("atributo_talento", "casca:3:defesa")
    state = state_of(con, pid)
    assert pettalents.active_paths(state) == []
    before = pettalents.learned_mods(state, [])
    assert "Guarda voltou a valer" in act("atributo_talento", "casca:4:defesa")["text"]
    state = state_of(con, pid)
    assert pettalents.spent(state) == 9 and pettalents.active_paths(state) == ["guarda"]
    assert pettalents.stats(state)["defesa"] == state["stats"]["defesa"] + 24
    after = pettalents.learned_mods(state, [])
    assert after["guard"] - before["guard"] == pytest.approx(.05)
    assert after["lives"] - before["lives"] == 3
    talents = pet.view(con, boss.id, boss, now=T0)["pet"]["talents"]
    assert talents["path_offer"] is None and talents["tree"]["completed"] == 1
    assert [slot["status"] for slot in talents["path_milestones"][:3]] == ["ativa", "guardada", "bloqueada"]
    assert [choice["active"] for choice in talents["paths"]] == [True, False]
    with con:
        petgear.give(con, boss.id, "esquecimento", 1)
    act("refazer", None)
    state = state_of(con, pid)
    assert pettalents.available(state, 90) == 18 and state["paths"] == {}
    assert pettalents.active_paths(state) == [] and pettalents.stats(state) == state["stats"]


def test_eighty_points_complete_eight_talents_even_in_the_smallest_branch(sem_v2):
    from cardline import pettalents
    st = {"talent_tree": pettalents.new_tree(), "talents": []}
    assert [pettalents.earned(lvl) for lvl in (4, 268, 395, 400, 1000)] == [0, 53, 79, 80, 80]
    arcano = [key for key, spec in petpower.TALENTS.items() if spec["build"] == "arcano" and not spec.get("element")]
    assert len(arcano) == 9  # com a Fresta Arcana (11/12/2026); os 80 pontos fecham oito deles e sobram 8
    for key in arcano[:8]:
        for rank in (1, 2, 3, 4, 5):
            if rank in (3, 4):
                pettalents.buy_gate(st, 400, "neutro", f"{key}:{rank - 2}:inteligencia")
            suffix = ":concentrado" if key == "vastidao" and rank == 5 else ""
            pettalents.buy_talent(st, 400, "neutro", f"{key}:{rank}{suffix}")
        for stage in (3, 4):
            pettalents.buy_gate(st, 400, "neutro", f"{key}:{stage}:velocidade")
    assert pettalents.spent(st) == 72 and pettalents.next_level(400) is None
    assert pettalents.available(st, 400) == 8 and pettalents.completions(st) == 8
    assert pettalents.unlocked_paths(st) == tuple(petpower.PATHS)
    for key in ("firme", "letal", "aguia", "certeiro"):
        for rank in (1, 2):
            pettalents.buy_talent(st, 400, "neutro", f"{key}:{rank}")
    with pytest.raises(ValueError, match="mais um ponto"):
        pettalents.buy_talent(st, 400, "neutro", "sangria:1")


def test_competing_tree_purchases_cannot_spend_the_same_point(settings, people):
    from concurrent.futures import ThreadPoolExecutor

    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Ponto", now=T0)
    patch_state(con, pid, **WELL, xp=pet.xp_for(5), level=5)

    def buy(key):
        connection = db.connect(settings.db_path)
        try:
            pet.act(connection, boss.id, "talento", f"{key}:1", now=T0)
            return key
        except ValueError as exc:
            assert "mais um ponto" in str(exc)
        finally:
            connection.close()

    with ThreadPoolExecutor(2) as pool:
        bought = [key for key in pool.map(buy, ("casca", "firme")) if key]
    assert len(bought) == 1 and state_of(con, pid)["talents"] == bought


def test_tree_combat_effects_track_the_primary_action_and_the_original_bleed_source(sem_v2):
    from cardline import pettalents

    keys = [key for key, spec in petpower.TALENTS.items() if spec.get("tree_only")]
    assert len(keys) == 18  # dez no triângulo de duelos e oito no Suporte
    assert all(pettalents.effect(key, n)["gain"] for key in keys for n in range(2, 6))
    assert pettalents.effect("casca", 5)["total"] == "segura 22% do dano"
    assert all(pettalents.effect("foco", n)["gain"] for n in range(2, 6))
    cut = [5.0, 10.0, 1]
    assert pettalents.bleed_cut(cut, 1.0, 2, .3) == 0 and cut[0] == 5.0
    assert pettalents.bleed_cut(cut, 1.0, 1, .3) == 12.0 and cut[0] == 3.8
    memo = {}
    assert [pettalents.streak(memo, target, .04) for target in (1, 1, 1, 2)] == [0, .04, .08, 0]
    memo = {}
    assert [pettalents.spell_multiplier(memo, {"spell_mark": .2}, target) for target in (1, 1, 1, 2, 2)] == [1, 1.2, 1, 1, 1.2]


def test_the_lair_calls_the_boss_to_the_field_where_everyone_there_hits_it(settings, people, monkeypatch):
    from cardline import petlair
    con, boss, friend, third = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    fid = pet.hatch(con, friend.id, None, "Brasa", now=T0)
    patch_state(con, pid, **WELL, stats=dict.fromkeys(pet.STATS, 400), talents=["firme", "sangria", "letal"], items=dict(LAIR_FOOD))
    pet.act(con, boss.id, "ir", "praca", now=T0)
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)  # sem o chefão de evento no meio
    # os graus não têm fim, e cada um pede mais que o anterior
    assert petlair.level(1) < petlair.level(10) < petlair.level(30) and petlair.tier_hp("praca", 2) > petlair.tier_hp("praca", 1)
    # os fragmentos crescem sem teto (2 e 1 por grau de antes, no mesmo nível: o 146 é o XXX de antes)
    assert petlair.roman(10) == "X" and petlair.roman(14) == "14" and petlair.prize(146)["frags"] == 60  # do 11 em diante, em algarismos and petlair.prize(146)["repeat"] == 30
    # o pó segue o peso do elevar depois do X de antes (o XLVI): um chamado na beira compra sempre os mesmos níveis de elevar
    assert [petlair.po(t) for t in (1, 46, 51, 86, 146, 246, 496)] == [20, 200, 207, 255, 338, 476, 821]
    with pytest.raises(pet.Limit, match=f"O salto vai até {petlair.JUMP} graus"):  # o salto vai até `JUMP` graus acima do melhor
        petlair.summon(con, boss, "praca", petlair.JUMP + 1, T0 + 10)
    monkeypatch.setattr(petlair, "RELIC_CHANCE", (0,) + (1.0,) * 10)  # a relíquia sai sempre, para o teste
    monkeypatch.setattr(petlair, "WEEK_BASE", 1.0)
    for key in ("NEW_PART", "REPEAT_PART", "COST_PART"):  # e o grau, novo ou não, custa e paga inteiro
        monkeypatch.setattr(petlair, key, 1.0)
    called = petlair.summon(con, boss, "praca", 1, T0 + 20)
    assert "Gota chamou a Gosmatriz no grau I!" in called["text"]  # o nome dela leva o artigo dela
    # ela come a comida do grau, não energia: 8 biscoitos e uma rara qualquer (das que ele tem mais)
    assert called["spent"] == {"biscoito": 8, "amora_noite": 1} and state_of(con, pid)["energy"] == 100.0
    with pytest.raises(pet.Limit, match="já está no campo"):  # um chefão por vez no lugar
        petlair.summon(con, boss, "praca", 1, T0 + 30)
    # ele está no campo como o de evento: a defesa do lugar bate nele, e a página mostra de quem é o chamado
    ev = petdefense.event_for(con, "praca", T0 + 60)
    assert ev is not None and ev["skill"] == petdefense.BOSSES["praca"]["skill"]
    # o mapa mostra a miniatura dele no lugar, para todo mundo (o amigo também vê)
    spots = {p["key"]: p["live_boss"] for p in pet.view(con, friend.id, friend, now=T0 + 60)["pet"]["places"]}
    assert spots["praca"]["key"] == "reigosma" and spots["praca"]["called"] and spots["vulcao"] is None
    shown = petdefense.boss_view(con, T0 + 60, boss.id, place="praca")
    assert shown["moment"]["label"] == petdefense.MOMENTS["reigosma"]["label"] and shown["moment"]["answer_label"]  # a página explica o momento
    assert shown["called"] == {"tier": 1, "roman": "I", "mine": True} and shown["hp_max"] == round(petlair.tier_hp("praca", 1))
    # a luta ao vivo começa no chamado: a rodada de todos conta da chegada dele, inteira, mesmo com a leva da defesa em
    # andamento (a mesma rodada para quem está no lugar)
    d = petdefense.view(con, boss, T0 + 60)["defense"]
    assert d["replay_since"] == T0 + 20 and d["round"] == petdefense.LEVEL_TIME and d["replay_pace"] == 1.0
    assert d["boss"]["hp"] == d["boss"]["hp_max"] and d["live"]["fight"].startswith("chefao:")
    # quem mais está no lugar bate junto; o chefão cai, e o prêmio sai depois da conta de todo mundo
    with con:
        boss_hit(con, row_of(con, fid), "praca", 1.0, 1, T0 + 100)
        boss_hit(con, row_of(con, pid), "praca", 1e40, 3, T0 + 200)
    life = petdefense.boss_life(con, petdefense.called_at(con, "praca", T0 + 200))
    assert life["done"] is not None
    assert "praca" not in petdefense.on_map(con, T0 + 300)  # caído, sai do mapa
    # A queda abre o grau II para quem chamou antes de entregar o prêmio.
    for user, opened in ((boss, 2), (friend, 1)):
        here = next(b for b in petlair.view(con, user.id, "praca", T0 + 201)["bosses"] if b["here"])
        assert here["open"] == opened and here["called"]["down"] and here["won"] == []
    petlair.summon(con, boss, "praca", 2, T0 + 202)
    pet.view(con, boss.id, boss, now=T0 + 200 + petdefense.BOSS_SETTLE + 10)
    pet.view(con, friend.id, friend, now=T0 + 200 + petdefense.BOSS_SETTLE + 10)
    relic = con.execute("SELECT * FROM pet_gear WHERE user_id = ? AND kind = 'reliquia'", (boss.id,)).fetchone()
    assert relic["effect"] == "reigosma" and petgear.refine_of(relic) == 1
    # o relato no diário dos dois (05/12/2026): quem chamou e o grau, quantos lutaram e quem mais bateu
    for p_ in (pid, fid):
        [tale] = [r["text"] for r in con.execute("SELECT text FROM pet_events WHERE pet_id = ? AND ref LIKE 'relato:%'", (p_,))]
        assert tale.startswith("O relato da Gosmatriz na Praça") and "chamado no grau I por Gota." in tale and "2 bichinhos lutaram." in tale
        assert "Quem mais participou: Gota (100% da participação) e Brasa (menos de 1% da participação)." in tale
    # quem chamou leva o prêmio do grau; quem ajudou, os fragmentos e o pó, com piso mesmo sem dano (09/12/2026; o grau e a
    # relíquia são de quem chamou)
    assert petgear.mats(con, friend.id).get("frag:reigosma", 0) >= 3
    assert con.execute("SELECT SUM(gain) FROM pet_flow WHERE user_id = ? AND src = 'covil:ajuda'", (friend.id,)).fetchone()[0] >= petlair.help_po(1, 0)
    assert con.execute("SELECT 1 FROM pet_gear WHERE user_id = ? AND kind = 'reliquia'", (friend.id,)).fetchone() is None
    view = petlair.view(con, boss.id, "praca", T0 + 3000)
    here = next(b for b in view["bosses"] if b["here"])
    assert here["best"] == 1 and 1 in here["won"] and here["calls"] == 0 and here["relic"]["stars"] == 1  # os dois chamados foram em grau novo: nenhum entrou no limite
    assert here["open"] == 2 and here["tiers"][-1]["roman"] == "II" and len(view["affixes"]["keys"]) == 2
    # a página desenha o prêmio de cada grau e a barra da próxima estrela com os números da regra
    assert here["relic"]["need"] == petgear.STAR_FRAG and {"po": 20, "frags": 2, "coins": 50, "repeat": 1}.items() <= here["tiers"][0].items()
    # a relíquia vestida muda o bichinho (pelo efeito dela, sem somar força nem poder), e sobe de estrela com os fragmentos
    pet.act(con, boss.id, "vestir", str(relic["id"]), now=T0 + 3280)
    worn = petgear.worn(con, pid)
    assert any(i["kind"] == "reliquia" for i in worn) and petgear.power([r for r in worn if r["kind"] == "reliquia"]) == 1.0
    kit = petdefense.kit(row_of(con, pid), state_of(con, pid), worn, T0 + 3280, "praca")
    assert kit["m"]["hp"] > 1 and kit["m"]["regen"] > 0 and "reliquia:reigosma:1" in kit["talents"]
    with con:
        petgear.give(con, boss.id, "frag:reigosma", petgear.STAR_FRAG - 1 - petgear.mats(con, boss.id).get("frag:reigosma", 0))
    # um fragmento a menos não sobe: a estrela é o ralo dos fragmentos
    with pytest.raises(ValueError, match="Faltam fragmentos"):
        pet.act(con, boss.id, "estrela", str(relic["id"]), now=T0 + 3289)
    with con:
        petgear.give(con, boss.id, "frag:reigosma", 1)
    assert "2 estrelas" in pet.act(con, boss.id, "estrela", str(relic["id"]), now=T0 + 3290)["text"]
    with pytest.raises(ValueError, match="não se forja"):
        pet.act(con, boss.id, "forjar", str(relic["id"]), now=T0 + 3291)


def test_each_lair_tier_is_about_twice_the_last_and_the_prize_follows_the_level(settings, people):
    """O degrau do covil (08/12/2026, o dono: "de um lvl pra outro você passa de derrotar o chefe rapidamente para não tirar
    nada de dano"): cada grau tem umas duas vezes a vida do anterior (eram 37), e o prêmio é o do grau de antes no mesmo
    nível; o grau novo paga a parte dele, e na semana seguinte, a metade dela (20/12/2026)."""
    import json

    from cardline import petlair
    con, boss, friend, third = people
    ratio = petlair.tier_hp("praca", 31) / petlair.tier_hp("praca", 30)
    assert 1.5 < ratio < 3
    assert petlair.level(petlair.x_tier()) == 1050 and petlair.prize(petlair.x_tier())["frags"] == 20  # o XLVI é o X de antes
    whole, part = petlair.prize(146), petlair.prize(146, petlair.NEW_PART)
    assert part["po"] < whole["po"] and part["coins"] < whole["coins"] and 1 <= part["frags"] < whole["frags"]
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, **WELL)

    def fall(tier, at):
        with con:
            petlair.settle(con, row_of(con, pid), state_of(con, pid), "praca", tier, 1.0, at)
        return json.loads(con.execute("SELECT data FROM pet_chests WHERE user_id = ? AND kind = 'covil' ORDER BY id DESC",
                                      (boss.id,)).fetchone()["data"])

    new = fall(1, T0 + 10)  # vencido pela primeira vez: a parte
    assert new["part"] == petlair.NEW_PART and new["mats"]["po"] == petlair.prize(1, petlair.NEW_PART)["po"] < petlair.po(1)
    later = fall(1, T0 + 8 * DAY)  # na semana seguinte, o mesmo grau já vencido paga a parte dele, a menor
    assert "part" not in later and later["mats"]["po"] == petlair.prize(1, petlair.REPEAT_PART)["po"] < new["mats"]["po"]
    view = next(b for b in petlair.view(con, boss.id, "praca", T0 + 8 * DAY + 1)["bosses"] if b["here"])
    assert [t["part"] for t in view["tiers"]] == [petlair.REPEAT_PART, petlair.NEW_PART]  # a página mostra a parte de cada grau


def test_the_lair_pays_more_for_climbing_a_new_tier_than_for_repeating_one(settings, people):
    """Subir paga mais que farmar (20/12/2026, o dono: "faz o cheio ser mais próximo do 20% (pode ser ligeiramente a mais,
    talvez uns 25%) de hoje e o não cheio ser 50% dele. Mas inverte sim"): o grau novo paga `NEW_PART` do prêmio inteiro de
    antes e o já vencido, a metade. A comida e os fragmentos do grau já vencido ficam como eram."""
    import json
    import math

    from cardline import petlair
    con, boss, _, _ = people
    assert petlair.NEW_PART == .25 and petlair.REPEAT_PART == petlair.NEW_PART / 2
    for t in (100, 268, 400):  # o pó por chamado: o grau novo paga o dobro do já vencido, e os dois bem menos que o inteiro
        whole, new, again = petlair.prize(t), petlair.prize(t, petlair.NEW_PART), petlair.prize(t, petlair.REPEAT_PART)
        assert abs(new["po"] - 2 * again["po"]) <= 1 and new["po"] == round(whole["po"] / 4)
        assert new["xp"] > 0 and again["xp"] == 0  # a experiência segue só no grau novo
        assert again["frags"] == whole["frags"] and new["frags"] == math.ceil(whole["frags"] / 4)  # os fragmentos de sempre
    assert petlair.prize(268, petlair.NEW_PART)["po"] == 126 and petlair.prize(268, petlair.REPEAT_PART)["po"] == 63
    # o bônus da semana soma sobre o grau novo (a ideia 77 do dono): a pedra, a relíquia e o ovo nunca valem menos que repetir a beira
    for t in (5, 20, 100, 268):
        new, again = petlair.prize(t, petlair.NEW_PART), petlair.prize(t, petlair.REPEAT_PART)
        assert again["week"] == petlair.WEEK_BASE and new["week"] == petlair.WEEK_BASE * (1 + petlair.NEW_PART)
        assert again["stone"] <= new["stone"] <= 1.0  # o grau novo nunca dá menos que o já vencido
    # a base (`WEEK_BASE`) deixa o total perto do de antes: no grau novo, 0,25 da chance cheia (era 0,2)
    assert abs(petlair.relic_chance(268) * petlair.prize(268, petlair.NEW_PART)["week"] - .0625) < 1e-9
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, **WELL)
    with con:  # o melhor é o 10
        con.execute("INSERT INTO pet_lairs(user_id, boss, best, week, won, day, tries) VALUES (?, 'reigosma', 10, ?, '[]', NULL, 0)",
                    (boss.id, petlair.week(T0)))

    def fall(tier, at):
        with con:
            petlair.settle(con, row_of(con, pid), state_of(con, pid), "praca", tier, 1.0, at)
        return json.loads(con.execute("SELECT data FROM pet_chests WHERE user_id = ? AND kind = 'covil' ORDER BY id DESC",
                                      (boss.id,)).fetchone()["data"])

    climb = fall(11, T0 + 10)  # o grau novo
    farm = fall(11, T0 + 20)  # repetir o melhor, que agora é o 11
    assert climb["mats"]["po"] == petlair.prize(11, petlair.NEW_PART)["po"] > farm["mats"]["po"] == petlair.prize(11, petlair.REPEAT_PART)["po"]
    assert climb["coins"] > farm["coins"] and climb["xp"] > 0 and not farm["xp"]
    # a comida: o grau novo come a parte do degrau, e o já vencido, a inteira, como antes
    view = next(b for b in petlair.view(con, boss.id, "praca", T0 + 30)["bosses"] if b["here"])
    tiers = {t["tier"]: t for t in view["tiers"]}
    assert tiers[12]["cost"] == petlair.cost("praca", 12, petlair.COST_PART) and tiers[11]["cost"] == petlair.cost("praca", 11)
    assert tiers[12]["po"] > tiers[11]["po"] and tiers[12]["xp"] > 0 == tiers[11]["xp"]
    assert tiers[12]["relic"] > tiers[11]["relic"] == petlair.relic_chance(11) * petlair.WEEK_BASE and tiers[12]["egg"] > tiers[11]["egg"] == petlair.EGG_CHANCE * petlair.WEEK_BASE


def test_the_reunion_and_the_queen_fight_with_the_real_pets_on_the_arena_scale(settings, people):
    """A opção A (08/12/2026, o dono: "essa escala de grandeza quebra o jogo"): na Reunião e na Rainha, os bichinhos de verdade
    (as forças e os itens deles), o dano de cada um na Reunião pela conta côncava do evento (`tame`), e o golpe da Rainha do
    tamanho dela, seja qual for a sala."""
    from cardline import petreunion as R
    con, boss, friend, third = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, **WELL, stats=dict.fromkeys(pet.STATS, 5000))
    row, st = row_of(con, pid), state_of(con, pid)
    real, lev = R.brawler(row, st, [], T0, "praca", level=False), R.brawler(row, st, [], T0, "praca")
    assert real["hp_max"] > 5 * lev["hp_max"]  # o treino conta de verdade (o nivelado soma `EVENT_STATS` só)
    # a conta côncava: quem bate 3.000 vezes o `TAME_REF` tira umas 14 vezes
    dps = R.dps  # o golpe e, na vez da garra, o poder no lugar dele (o pacote 1 do motor único)
    at = dict(real, dmg=R.TAME_REF / real["rate"], splash=R.TAME_REF / real["rate"])
    big = dict(at, dmg=3000 * at["dmg"], splash=3000 * at["splash"])
    assert R.tame(at) == pytest.approx(1.0) and 12 < dps(big) * R.tame(big) / dps(at) < 16
    # a Rainha bate do jeito que ela é: o golpe se mede pelo `mid` dela, não pela sala
    ev = R.solo_event("vulcao", {"keys": []}, 1, False) | {"mid": petlair.QUEEN_MID, "queen": True}
    bros = [{"k": 0, "slot": 0, "place": "vulcao", "key": "dragao", "label": "Dragão", "element": "brasa", "role": R.ROLE_OF["vulcao"],
             "hp": 1.0, "hp_max": 1.0, "alive": True, "power": 1.0}]
    for room in ([real | {"awake": True}], [lev | {"awake": True}, lev | {"awake": True, "pet": -1, "user": -1}]):
        res = R.fight(room, [0] * len(room), [True] * len(room), bros, "rainha", 1.0, petdefense.LEVEL_TIME, event=ev)
        assert res["mid"] == petlair.QUEEN_MID
    assert petlair.queen_hp() == petlair.QUEEN_POINTS


def test_a_lair_jump_eats_the_food_of_every_tier_on_the_way_and_pays_each_prize(settings, people, monkeypatch):
    """O salto do covil (08/12/2026, a ideia do dono: "pro 15 eu pagaria 5× o custo e receberia 5× a recompensa"): o chamado
    vai até `JUMP` graus acima do melhor, come a comida de cada grau do caminho e, se o chefão cai, paga o prêmio de cada um
    numa arca só, como se fossem vencidos um a um."""
    import json

    from cardline import petlair
    con, boss, friend, third = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, **WELL, items={"pimenta": 50, "pimenta_dragao": 50})
    pet.act(con, boss.id, "ir", "vulcao", now=T0)
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)
    with con:
        con.execute("INSERT INTO pet_lairs(user_id, boss, best, week, won, day, tries) VALUES (?, 'dragao', 10, NULL, '[]', NULL, 0)", (boss.id,))
    way = petlair.path_cost("vulcao", 10, 15)
    each = [petlair.cost("vulcao", g, petlair.NEW_PART) for g in range(11, 16)]
    assert way["grades"] == 5 and way["n"] == sum(c["n"] for c in each) and way["rare_n"] == sum(c["rare_n"] for c in each)
    shown = next(b for b in petlair.view(con, boss.id, "vulcao", T0 + 5)["bosses"] if b["here"])
    assert [j["tier"] for j in shown["jumps"]] == [15, 20] and shown["jumps"][0]["cost"]["n"] == way["n"]
    assert shown["jumps"][0]["po"] == sum(petlair.prize(g, petlair.NEW_PART)["po"] for g in range(11, 16))
    one = [petlair.prize(g, petlair.NEW_PART)["stone"] for g in range(11, 16)]
    assert max(one) < shown["jumps"][0]["stone"] < sum(one)  # a chance de ao menos uma pedra
    called = petlair.summon(con, boss, "vulcao", 15, T0 + 10)
    assert called["grades"] == 5 and called["spent"] == {"pimenta": way["n"], "pimenta_dragao": way["rare_n"]}
    assert "um salto de 5 graus" in called["text"]
    slot = con.execute("SELECT slot FROM pet_bosses WHERE owner = ? AND tier = 15", (boss.id,)).fetchone()[0]
    with con:
        con.execute("UPDATE pet_bosses SET done = ?, hp = 0 WHERE slot = ?", (T0 + 100, slot))
        petlair.settle(con, row_of(con, pid), state_of(con, pid), "vulcao", 15, 1.0, T0 + 200, slot=slot)
    arca = json.loads(con.execute("SELECT data FROM pet_chests WHERE user_id = ? AND kind = 'covil' ORDER BY id DESC", (boss.id,)).fetchone()["data"])
    assert arca["from"] == 11 and arca["grade"] == 15
    assert arca["mats"]["po"] == sum(petlair.prize(g, petlair.NEW_PART)["po"] for g in range(11, 16))
    r = petlair._row(con, boss.id, "dragao")
    assert r["best"] == 15 and sorted(r["won"]) == [11, 12, 13, 14, 15]
    assert "salto do 11" in con.execute("SELECT text FROM pet_events WHERE pet_id = ? AND kind = 'boss' ORDER BY id DESC", (pid,)).fetchone()[0]
    # o primeiro grau novo vencido do Dragão abre o chefão maior (a ficha v2; o estado é gravado por quem paga, `collect_boss`)
    assert con.execute("SELECT 1 FROM pet_events WHERE pet_id = ? AND kind = 'moment' AND text LIKE '%Dragão%'", (pid,)).fetchone()


def test_the_lair_step_migration_keeps_each_tier_at_its_level(settings, people):
    """A conversão do degrau (08/12/2026): o melhor grau, os vencidos na semana e os chamados guardados viram o grau do mesmo
    nível (5 × grau − 4)."""
    con, boss, friend, _ = people
    from cardline import petlair
    with con:
        con.execute("INSERT INTO pet_lairs(user_id, boss, best, week, won, day, tries) VALUES (?, 'reigosma', 12, '2026-50', '[11, 12]', NULL, 0)", (boss.id,))
        con.execute("INSERT INTO pet_lairs(user_id, boss, best, week, won, day, tries) VALUES (?, 'dragao', 0, NULL, '[]', NULL, 0)", (friend.id,))
        con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, owner, tier, t0, t1) VALUES (-7, 'praca', 1, 2, 'a', 'b', ?, 12, 1, 2)", (boss.id,))
    con.execute("PRAGMA user_version = 88")
    con.commit()
    con.close()
    con = db.connect(settings.db_path)
    rows = {r[0]: (r[1], r[2]) for r in con.execute("SELECT user_id, best, won FROM pet_lairs")}
    assert rows == {boss.id: (56, "[51, 56]"), friend.id: (0, "[]")}
    assert con.execute("SELECT tier FROM pet_bosses WHERE slot = -7").fetchone()[0] == 56
    assert petlair.level(56) == 600 + 50 * 11  # o mesmo nível do XII de antes


def test_the_repeated_relic_fragments_stop_at_tier_x(settings, people):
    from cardline import petlair
    con, boss, friend, third = people
    spec = petlair.bosses()["vulcao"]
    with con:
        petlair._relic(con, boss.id, spec, 50, T0)  # a primeira entra no baú
        text = petlair._relic(con, boss.id, spec, 50, T0 + 1)  # a repetida vira fragmentos, como no X
    assert "100 fragmentos" in text and petgear.mats(con, boss.id)[f"frag:{spec['key']}"] == 100


def test_the_lair_gives_the_full_prize_again_on_the_best_tier_but_not_below_it(settings, people):
    import json

    from cardline import petlair
    con, boss, friend, third = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, **WELL)

    def fall(tier, at):  # o chefão do grau cai, e a arca diz se foi o prêmio cheio ou a repetição
        with con:
            petlair.settle(con, row_of(con, pid), state_of(con, pid), "praca", tier, 1.0, at)
        last = con.execute("SELECT data FROM pet_chests WHERE user_id = ? AND kind = 'covil' ORDER BY id DESC", (boss.id,)).fetchone()
        return json.loads(last["data"])

    assert not fall(1, T0 + 10).get("repeat") and not fall(2, T0 + 20).get("repeat")  # a primeira vez de cada grau é cheia
    assert fall(2, T0 + 30).get("repeat") is None  # o 2 é o melhor grau: cheio de novo, para não ficar sem loot no muro
    assert fall(1, T0 + 40)["repeat"] is True  # abaixo do melhor, na mesma semana, só fragmentos


def test_the_lair_summoner_gets_half_the_prize_fixed_and_half_by_the_damage_share(settings, people):
    """O prêmio de quem chama (20/12/2026, o dono: "metade do prêmio todos ganham, a outra metade é proporcional"): com 0% do
    dano, metade; com todo o dano, inteiro. Valem o pó, as moedas, a experiência, os fragmentos e as chances do item, da
    pedra, da relíquia e do ovo. Antes, a Bibi levou o prêmio cheio do Devorador 141 sem bater."""
    import json

    from cardline import petlair
    assert petlair.cut(0.0) == .5 and petlair.cut(1.0) == 1.0 and petlair.cut(.3) == pytest.approx(.65)
    assert petlair.cut(-1) == .5 and petlair.cut(2) == 1.0  # a parte do dano fica entre 0 e 1
    full, half = petlair.prize(141), petlair.prize(141, cut=.5)
    assert half["po"] == round(petlair.po(141) * .5) and half["coins"] == round(full["coins"] / 2)
    assert half["stone"] == pytest.approx(full["stone"] / 2, abs=1e-3) and half["odds"] == .5 and full["odds"] == 1.0
    assert 1 <= half["frags"] < full["frags"] and 1 <= half["repeat"] < full["repeat"]
    assert petlair.prize(1, cut=0.5)["frags"] >= 1  # quem chamou leva ao menos um fragmento
    new_full, new_half = petlair.prize(141, petlair.NEW_PART), petlair.prize(141, petlair.NEW_PART, cut=.5)
    assert new_half["xp"] == round(new_full["xp"] / 2) and new_half["odds"] == pytest.approx(petlair.NEW_PART / 2)
    con, boss, friend, third = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, **WELL)

    def fall(place, tier, share, at):  # o chefão cai com a parte de quem chamou, e a arca diz o que saiu
        with con:
            petlair.settle(con, row_of(con, pid), state_of(con, pid), place, tier, share, at)
        return json.loads(con.execute("SELECT data FROM pet_chests WHERE user_id = ? AND kind = 'covil' ORDER BY id DESC",
                                      (boss.id,)).fetchone()["data"])

    fought = fall("praca", 1, 1.0, T0 + 10)  # todo o dano: o prêmio inteiro, sem `cut` na arca
    idle = fall("vulcao", 1, 0.0, T0 + 20)  # nenhum dano: metade
    whole, cut = petlair.prize(1, petlair.NEW_PART), petlair.prize(1, petlair.NEW_PART, cut=.5)
    assert "cut" not in fought and fought["mats"]["po"] == whole["po"] and fought["coins"] == whole["coins"]
    assert idle["cut"] == .5 and idle["mats"]["po"] == cut["po"] < whole["po"]
    assert idle["coins"] == cut["coins"] < whole["coins"] and idle["xp"] == cut["xp"] < whole["xp"]
    assert idle["mats"]["frag:dragao"] == cut["frags"]
    text = con.execute("SELECT text FROM pet_events WHERE pet_id = ? ORDER BY id DESC", (pid,)).fetchone()[0]
    assert "teve 0% da participação" in text and "50% do prêmio: metade garantida" in text
    some = fall("vulcao", 1, .4, T0 + 8 * DAY)  # na semana seguinte, a parte do grau já vencido, e 70% pela parte de 40%
    assert some["cut"] == .7 and some["mats"]["po"] == petlair.prize(1, petlair.REPEAT_PART, False, cut=.7)["po"]


def test_the_lair_jump_with_no_damage_pays_half_of_each_tier(settings, people, monkeypatch):
    """O salto sem bater (o caso do Devorador 141): cada grau do caminho paga a metade fixa, não o prêmio cheio."""
    import json

    from cardline import petlair
    con, boss, friend, third = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, **WELL, items={"pimenta": 50, "pimenta_dragao": 50})
    pet.act(con, boss.id, "ir", "vulcao", now=T0)
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)
    with con:
        con.execute("INSERT INTO pet_lairs(user_id, boss, best, week, won, day, tries) VALUES (?, 'dragao', 10, NULL, '[]', NULL, 0)", (boss.id,))
    petlair.summon(con, boss, "vulcao", 15, T0 + 10)
    slot = con.execute("SELECT slot FROM pet_bosses WHERE owner = ? AND tier = 15", (boss.id,)).fetchone()[0]
    with con:
        con.execute("UPDATE pet_bosses SET done = ?, hp = 0 WHERE slot = ?", (T0 + 100, slot))
        petlair.settle(con, row_of(con, pid), state_of(con, pid), "vulcao", 15, 0.0, T0 + 200, slot=slot)
    arca = json.loads(con.execute("SELECT data FROM pet_chests WHERE user_id = ? AND kind = 'covil' ORDER BY id DESC", (boss.id,)).fetchone()["data"])
    half = [petlair.prize(g, petlair.NEW_PART, cut=.5) for g in range(11, 16)]
    whole = [petlair.prize(g, petlair.NEW_PART) for g in range(11, 16)]
    assert arca["from"] == 11 and arca["cut"] == .5
    assert arca["mats"]["po"] == sum(p["po"] for p in half) < sum(p["po"] for p in whole)
    assert arca["xp"] == sum(p["xp"] for p in half) and arca["coins"] == sum(p["coins"] for p in half)
    assert sorted(petlair._row(con, boss.id, "dragao")["won"]) == [11, 12, 13, 14, 15]  # o caminho conta como vencido


@pytest.mark.parametrize(("pet_level", "expected"), [(250, 2700), (200, 2400)])
def test_lair_equipment_follows_the_grade_and_pet_cap_in_every_region(people, monkeypatch, pet_level, expected):
    from cardline import petlair

    con, boss, _, _ = people
    monkeypatch.setattr(petlair, "REPEAT_PART", 1.0)  # o item sai sempre: o teste é do nível dele
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, **WELL, xp=pet.xp_for(pet_level))
    tier = 241  # nível 3.000
    with con:
        for place in ("praca", "abismo"):
            key = petlair.bosses()[place]["key"]
            con.execute("INSERT INTO pet_lairs(user_id, boss, best) VALUES (?, ?, ?)", (boss.id, key, tier))
            petlair.settle(con, row_of(con, pid), state_of(con, pid), place, tier, 1.0, T0 + 10)
            item = con.execute("SELECT level FROM pet_gear WHERE user_id = ? AND source = ? AND kind != ?",
                               (boss.id, f"covil:{key}:{tier}", petgear.RELIC)).fetchone()
            assert item["level"] == expected


def test_the_lair_xp_comes_only_from_new_tiers_and_stops_growing_at_the_x(settings, people):
    """A experiência do covil (09/12/2026, a opção B do dono): só o grau vencido pela primeira vez dá experiência, e ela para
    de crescer no X, como a pedra; repetir o grau dá o item, o pó e as moedas, sem experiência."""
    import json

    from cardline import petlair
    con, boss, friend, third = people
    x = petlair.x_tier()
    assert petlair.prize(x + 200, petlair.NEW_PART)["xp"] == petlair.prize(x, petlair.NEW_PART)["xp"] > 0  # o teto do X
    assert petlair.prize(1, petlair.NEW_PART)["xp"] < petlair.prize(x, petlair.NEW_PART)["xp"]  # abaixo dele, cresce com o grau
    assert petlair.prize(x)["xp"] == 0  # o grau já vencido não dá experiência
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, **WELL)

    def fall(tier, at):  # a experiência que a arca do covil registrou (a mesma que o bichinho levou)
        with con:
            petlair.settle(con, row_of(con, pid), state_of(con, pid), "praca", tier, 1.0, at)
        chest = json.loads(con.execute("SELECT data FROM pet_chests WHERE user_id = ? AND kind = 'covil' ORDER BY id DESC",
                                       (boss.id,)).fetchone()["data"])
        return chest.get("xp", 0), chest

    gained, chest = fall(1, T0 + 10)
    assert gained == petlair.prize(1, petlair.NEW_PART)["xp"] > 0  # a primeira vez
    gained, chest = fall(1, T0 + 20)  # o melhor de novo: o pó e as moedas, sem experiência
    assert gained == 0 and chest["mats"]["po"] > 0 and chest["coins"] > 0
    gained, _ = fall(1, T0 + 8 * DAY)  # na semana seguinte, inteiro, e ainda sem experiência
    assert gained == 0


def test_the_lair_eats_food_and_the_big_prize_stays_near_the_best_tier(settings, people, monkeypatch):
    import json

    from cardline import petlair
    con, boss, friend, third = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, **WELL, items={"pimenta": 1, "pimenta_dragao": 30})
    pet.act(con, boss.id, "ir", "vulcao", now=T0)
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)
    # o Dragão come a comum do lugar e a rara do elemento dele; a rara cresce devagar com o grau
    assert petlair.cost("vulcao", 1) == {"common": "pimenta", "n": 8, "rare": "pimenta_dragao", "rare_n": 1}
    assert [petlair.rare_food(t) for t in (1, 6, 21, 46, 86, 146, 246, 496)] == [1, 3, 5, 7, 9, 10, 12, 14]  # pelo grau de antes no mesmo nível
    # o grau novo come a parte dele (um quinto, no mínimo 1): subir cinco graus custa o que um custava
    assert petlair.cost("vulcao", 146, petlair.COST_PART) == {"common": "pimenta", "n": 2, "rare": "pimenta_dragao", "rare_n": 2}
    with pytest.raises(pet.Limit, match="2 de pimenta e 1 de pimenta-dragão"):  # falta uma pimenta: não gasta nada
        petlair.summon(con, boss, "vulcao", 1, T0 + 10)
    assert state_of(con, pid)["items"] == {"pimenta": 1, "pimenta_dragao": 30}
    # o melhor grau é o VIII: o prêmio grande da semana fica no IX, no VIII, no VII e no VI; abaixo, só fragmentos
    with con:
        con.execute("INSERT INTO pet_lairs(user_id, boss, best, week, won, day, tries) VALUES (?, 'dragao', 8, ?, '[]', NULL, 0)",
                    (boss.id, petlair.week(T0)))
    monkeypatch.setattr(petlair, "RELIC_CHANCE", (0,) + (1.0,) * 10)
    monkeypatch.setattr(petlair, "STONE", 1.0)
    monkeypatch.setattr(petlair, "EGG_CHANCE", 1.0)
    monkeypatch.setattr(petlair, "WEEK_BASE", 1.0)  # as chances da semana cheias: o teste é de onde o prêmio sai
    monkeypatch.setattr(petlair, "REPEAT_PART", 1.0)  # o grau já vencido paga inteiro: o teste é de onde o prêmio sai

    def fall(tier, at):
        with con:
            petlair.settle(con, row_of(con, pid), state_of(con, pid), "vulcao", tier, 1.0, at)
        return json.loads(con.execute("SELECT data FROM pet_chests WHERE user_id = ? AND kind = 'covil' ORDER BY id DESC", (boss.id,)).fetchone()["data"])

    low = fall(5, T0 + 20)  # abaixo da beira: a primeira vez da semana também é só fragmentos
    assert low["repeat"] is True and not low["gear"] and "po" not in low["mats"]
    big = fall(6, T0 + 30)  # na beira: o prêmio grande, com a pedra, a relíquia e o ovo do elemento do chefão
    assert not big.get("repeat") and big["mats"]["pedra"] == 1 and big["mats"]["po"] == petlair.po(6) and "ovo" in big["egg"]
    egg = con.execute("SELECT * FROM pet_eggs WHERE user_id = ? AND origin = 'covil'", (boss.id,)).fetchone()  # guardado: abre na chocadeira
    assert egg["element"] == "brasa" and egg["rarity"] is None and json.loads(egg["odds"]) == petlair.egg_odds(6)  # o do Dragão, a raridade ao abrir
    assert pet.open_egg(con, boss.id, egg["id"], None, now=T0 + 31)["element"] == "brasa"
    stones = petgear.mats(con, boss.id)["pedra"]
    again = fall(8, T0 + 40)  # o melhor grau: a primeira vez da semana é cheia
    assert again["mats"].get("pedra") == 1
    top = fall(8, T0 + 50)  # repetir o melhor: o item, o pó, as moedas e a experiência; a pedra, a relíquia e o ovo não
    assert top["gear"] and top["mats"]["po"] == petlair.po(8) and "pedra" not in top["mats"] and "egg" not in top and not top.get("relics")
    assert petgear.mats(con, boss.id)["pedra"] == stones + 1


def test_a_new_lair_tier_always_pays_fragments_and_beaten_ones_only_in_the_first_calls(settings, people, monkeypatch):
    from cardline import petlair
    con, boss, friend, third = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, **WELL, items=dict(LAIR_FOOD))
    pet.act(con, boss.id, "ir", "praca", now=T0)
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)

    def call(tier, at):
        petlair.summon(con, boss, "praca", tier, at)
        slot = con.execute("SELECT MIN(slot) FROM pet_bosses").fetchone()[0]
        with con:
            con.execute("UPDATE pet_bosses SET done = ?, hp = 0 WHERE slot = ?", (at + 1, slot))
        return slot

    # o grau I é novo; as repetidas dele entram no limite do dia
    slots = [call(1, T0 + 10 + i * 10) for i in range(petlair.FRAG_CALLS + 2)]
    assert [petlair.carries_frags(con, s) for s in slots] == [True] * (petlair.FRAG_CALLS + 1) + [False]
    here = next(b for b in petlair.view(con, boss.id, "praca", T0 + 100)["bosses"] if b["here"])
    assert here["calls"] == petlair.FRAG_CALLS + 1  # só os chamados em grau já vencido
    # passado o limite, o grau novo ainda dá a leva dele
    assert petlair.carries_frags(con, call(2, T0 + 200))
    assert not petlair.carries_frags(con, call(2, T0 + 300))
    # no dia seguinte, os já vencidos voltam a dar
    assert petlair.carries_frags(con, call(1, T0 + DAY))


def test_the_next_event_ignores_a_previous_damage_peak(settings, people, monkeypatch):
    con, boss_user, friend, third = people
    mine = pet.hatch(con, boss_user.id, None, "Gota", now=T0)
    first = {"slot": 3, "place": "vulcao", "start": T0, "end": T0 + 3 * HOUR, **petdefense.BOSSES["vulcao"]}
    later = {"slot": 4, "place": "praia", "start": T0 + 6 * HOUR, "end": T0 + 9 * HOUR, **petdefense.BOSSES["praia"]}
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: first if ts < T0 + 6 * HOUR else later)
    with con:
        boss_hit(con, row_of(con, mine), "vulcao", 1e40, 1, T0 + 60)  # uma rodada fortíssima: o chefão cai, e o pico fica
    assert petdefense.boss_life(con, first)["done"] is not None
    with con:
        boss_hit(con, row_of(con, mine), "praia", 10.0, 1, T0 + 6 * HOUR + 60)
    assert petdefense.boss_life(con, later)["hp_max"] == petdefense.event_hp("praia")


def test_items_from_the_same_place_make_a_set_with_bonuses_at_two_four_and_six(settings, people):
    con, boss, friend, third = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, **WELL)
    kinds = list(petgear.KINDS)
    with con:
        # As peças antigas do ferreiro também completam o conjunto que veio da defesa e do covil.
        for kind, src in zip(kinds[:4], ("defesa:pedreira:40", "covil:golem:2", "ferreiro:aposta", "ferreiro:encomenda"), strict=True):
            iid = petgear.add(con, boss.id, {"kind": kind, "shape": 0, "rarity": "raro", "level": 40, "element": None, "seed": 6}, src, T0)
            petgear.equip(con, boss.id, iid, pid)
        for kind, src in zip(kinds[4:], ("ferreiro", "pipeline:12"), strict=True):
            iid = petgear.add(con, boss.id, {"kind": kind, "shape": 0, "rarity": "raro", "level": 40, "element": None, "seed": 9}, src, T0)
            petgear.equip(con, boss.id, iid, pid)
    worn = petgear.worn(con, pid)
    assert petgear.sets_worn(worn) == {"pedreira": 4, "geleira": 1}
    kit = petdefense.kit(row_of(con, pid), state_of(con, pid), worn, T0, "praca")
    assert kit["m"]["guard"] == pytest.approx(.04) and kit["m"]["thorns"] == pytest.approx(.08) and "conjunto:pedreira:4" in kit["talents"]
    view = pet.view(con, boss.id, boss, now=T0)
    sets = view["pet"]["loadout"]["sets"]
    assert sets[0]["n"] == 4 and [b["on"] for b in sets[0]["bonus"]] == [True, True, False] and "segurado" in sets[0]["bonus"][0]["text"]
    chest = pet.chest(con, boss.id)
    assert {i["set"]["key"] if i["set"] else None for i in chest["items"]} == {"pedreira", "geleira", None}


def test_a_relic_counts_as_a_piece_of_the_set_of_its_boss_place(settings, people):
    con, boss, friend, third = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, **WELL)
    with con:
        for k, kind in enumerate(list(petgear.KINDS)[:3]):  # três peças da Pedreira
            iid = petgear.add(con, boss.id, {"kind": kind, "shape": 0, "rarity": "raro", "level": 40, "element": None, "seed": k}, "defesa:pedreira:40", T0)
            petgear.equip(con, boss.id, iid, pid)
        # a relíquia do Golem (o chefão da Pedreira) é a quarta peça: acende o bônus de 4, e a de outro chefão não conta
        rid = con.execute("INSERT INTO pet_gear(user_id, kind, shape, rarity, level, element, seed, found_at, source, effect, refine)"
                          " VALUES (?, ?, 0, 'lendario', 40, NULL, 1, ?, 'covil:golem:8', 'golem', 3)", (boss.id, petgear.RELIC, petgear._iso(T0))).lastrowid
        petgear.equip(con, boss.id, rid, pid)
    worn = petgear.worn(con, pid)
    assert petgear.sets_worn(worn) == {"pedreira": 4}
    assert [b["on"] for b in petgear.sets_view(worn)[0]["bonus"]] == [True, True, False]
    assert petgear.describe(worn[-1])["set"]["key"] == "pedreira"
    assert petgear.set_of({"kind": petgear.RELIC, "effect": "dragao"}) == "vulcao"
    # o texto mostra o efeito já multiplicado pelas estrelas (o Mamute com 5 estrelas dá o dobro)
    assert "40% vida" in petgear.relic_text("mamute", 5) and petgear.relic_text("mamute", 1) == petgear.RELICS["mamute"]["text"]


def test_the_daily_league_pays_each_day_by_points_up_to_the_cap_and_once(settings, people, monkeypatch):
    """A liga diária, sem divisões (23/11/2026, a sugestão #11 da caixa): os pontos do dia viram moedas e pó até o teto, o
    prêmio chega no dia seguinte, uma vez só por dia da conta (mesmo trocando de bichinho), e o dia cheio soma no contador
    que nunca zera: a pedra a cada três. Quem tinha a semana da liga de antes guardada não recebe a semana."""
    from cardline import petleague
    con, boss, friend, third = people
    monkeypatch.setattr(petleague, "START", T0 - 60 * DAY)
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0 - HOUR)
    patch_state(con, pid, **WELL, league="2026-47")
    today, _ = petleague.bounds(T0)
    wins = {3: 12, 2: 2, 1: 4}  # dias atrás: as vitórias (12 vitórias passam do teto)

    def won(at):
        con.execute("INSERT INTO pet_battles(at, a_pet, b_pet, a_user, b_user, winner, log) VALUES (?, ?, 0, ?, ?, 'a', '{}')",
                    (pet._iso(at), pid, boss.id, friend.id))
    with con:
        for back, n in wins.items():
            for k in range(n):
                won(today - back * DAY + HOUR + k * 60)
        con.execute("INSERT INTO pet_battles(at, a_pet, b_pet, a_user, b_user, winner, log) VALUES (?, 0, ?, ?, ?, 'b', '{}')",
                    (pet._iso(today - DAY + 2 * HOUR), pid, friend.id, boss.id))  # o amigo desafiou e perdeu: 1 para quem segurou
    day = petleague.points(con, today - DAY, today)
    assert day[boss.id]["points"] == 4 * 3 + 1 and day[boss.id]["held"] == 1 and day[friend.id]["points"] == 1
    assert petleague.prize(36) == {"coins": 20 * petleague.CAP, "po": petleague.CAP, "full": True}
    with con:
        won(T0 + 30)  # hoje: ainda não paga
    view = petleague.view(con, boss, T0 + 60)
    assert view["points"] == 3 and view["prize"]["coins"] == 60 and "division" not in view and view["table"][0]["me"]
    coins, po = state_of(con, pid)["coins"], petgear.mats(con, boss.id).get("po", 0)
    pet.view(con, boss.id, boss, now=T0 + 120)  # a primeira vez que abre: os três dias de antes
    paid = state_of(con, pid)
    expect = sum(min(petleague.CAP, v) for v in (36, 6, 13))
    assert paid["coins"] == coins + 20 * expect and petgear.mats(con, boss.id)["po"] == po + expect and "league" not in paid
    assert petleague.full_days(con, boss.id) == 2 and petgear.mats(con, boss.id).get("pedra", 0) == 0
    assert "A liga pagou o dia" in diary(con, pid, "fight")[-1]
    # o prêmio fica na Arena até a pessoa abrir (25/11/2026: "nem sei o que ganhei"): a medalha, com cada dia
    from cardline import petchest
    assert petchest.pending(con, boss.id)["arena"]["prizes"] == [{"tier": None, "cup": False}]
    (medal,) = petchest.open_place(con, boss.id, "arena", T0 + 150)
    assert medal["kind"] == "liga" and [d["coins"] for d in medal["days"]] == [20 * min(petleague.CAP, v) for v in (36, 6, 13)]
    assert medal["row"][0] == {"icon": "moeda", "n": 20 * expect, "label": "moedas"} and medal["trophies"] == []
    pet.view(con, boss.id, boss, now=T0 + 180)
    assert state_of(con, pid)["coins"] == paid["coins"]  # uma vez só
    # amanhã, o terceiro dia cheio: a pedra
    with con:
        for k in range(3):
            won(T0 + 240 + k * 60)
    patch_state(con, pid, **WELL)
    pet.view(con, boss.id, boss, now=today + DAY + HOUR)
    assert petleague.full_days(con, boss.id) == 3 and petgear.mats(con, boss.id)["pedra"] == 1


def test_saved_loadouts_swap_all_items_at_once(settings, people):
    """Os equipamentos salvos (17/11/2026): guardar o que ele veste, vestir de uma vez outro guardado (o que saiu do baú
    fica de fora) e apagar; até três."""
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    with con:
        ids = [petgear.add(con, boss.id, petgear.make(random.Random(k), 10) | {"kind": kind}, "teste", T0)
               for k, kind in enumerate(("elmo", "luvas", "botas"))]
    worn = lambda: sorted(i["id"] for i in petgear.worn(con, pid))  # noqa: E731
    pet.act(con, boss.id, "tirar", now=T0 + 1)
    with pytest.raises(ValueError, match="não está usando nada"):
        pet.act(con, boss.id, "salvar_equipamento", "Vazio", now=T0 + 1)
    pet.act(con, boss.id, "vestir", str(ids[0]), now=T0 + 2)
    pet.act(con, boss.id, "vestir", str(ids[1]), now=T0 + 3)
    pet.act(con, boss.id, "salvar_equipamento", "Tanque", now=T0 + 4)
    pet.act(con, boss.id, "tirar", now=T0 + 5)
    pet.act(con, boss.id, "vestir", str(ids[2]), now=T0 + 6)
    pet.act(con, boss.id, "salvar_equipamento", "Arena", now=T0 + 7)
    out = pet.act(con, boss.id, "usar_equipamento", "0", now=T0 + 8)
    assert worn() == sorted(ids[:2]) and "vestiu Tanque" in out["text"]
    view = pet.view(con, boss.id, boss, now=T0 + 9)["pet"]["loadouts"]
    assert [x["name"] for x in view] == ["Tanque", "Arena"] and view[0]["on"] and not view[1]["on"]
    with con:  # o item que saiu do baú fica de fora, e o recado conta
        con.execute("DELETE FROM pet_gear WHERE id = ?", (ids[1],))
    pet.act(con, boss.id, "tirar", now=T0 + 10)
    out = pet.act(con, boss.id, "usar_equipamento", "0", now=T0 + 11)
    assert worn() == [ids[0]] and "1 item não está mais no baú" in out["text"]
    pet.act(con, boss.id, "salvar_equipamento", "Três", now=T0 + 12)
    with pytest.raises(ValueError, match="Cabem 3"):
        pet.act(con, boss.id, "salvar_equipamento", "Quatro", now=T0 + 13)
    pet.act(con, boss.id, "apagar_equipamento", "1", now=T0 + 14)
    assert [x["name"] for x in state_of(con, pid)["loadouts"]] == ["Tanque", "Três"]


def test_places_favor_an_item_kind_and_the_cube_raises_rarity(settings, people):
    """O farm com alvo (17/11/2026): o lugar com elemento puxa o tipo da força dele (a maioria das vezes). O cubo: três do
    mesmo tipo e raridade, mais cristais, viram o primeiro na raridade seguinte, no nível do mais alto."""
    assert petgear.favored(pet.PLACES["vulcao"]["element"]) == "luvas" and petgear.favored(None) is None
    kinds = [petgear.make(random.Random(k), 10, favor="luvas")["kind"] for k in range(400)]
    assert kinds.count("luvas") / len(kinds) > .7  # a maioria é do tipo puxado (18/11/2026: três quartos, mais a sorte normal)
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    with con:
        ids = [petgear.add(con, boss.id, petgear.make(random.Random(k), lvl) | {"kind": "elmo", "rarity": "raro"}, "teste", T0)
               for k, lvl in enumerate((40, 90, 60))]
        petgear.add(con, boss.id, petgear.make(random.Random(9), 500) | {"kind": "luvas", "rarity": "raro"}, "teste", T0)  # outro tipo: não entra
        con.execute("UPDATE pet_gear SET refine = 4 WHERE id = ?", (ids[0],))
    chest = {i["id"]: i for i in pet.chest(con, boss.id, now=T0)["items"]}
    assert chest[ids[0]]["cube"]["ready"] and chest[ids[0]]["cube"]["to"] == "epico" and chest[ids[0]]["cube"]["level"] == 90
    with pytest.raises(ValueError, match="6 cristais"):
        pet.act(con, boss.id, "cubo", str(ids[0]), now=T0 + 1)
    with con:
        petgear.give(con, boss.id, "cristal", 10)
    out = pet.act(con, boss.id, "cubo", str(ids[0]), now=T0 + 2)
    up = petgear.own(con, boss.id, ids[0])
    assert (up["rarity"], up["level"], up["refine"]) == ("epico", 90, 4) and petgear.EFFECTS[petgear.effect(up)]["rarity"] == "epico"
    assert "(épico)" in out["text"] and petgear.mats(con, boss.id)["cristal"] == 4 and not petgear.unique_of(up)  # o único é só o lendário
    assert con.execute("SELECT COUNT(*) FROM pet_gear WHERE id IN (?, ?)", ids[1:]).fetchone()[0] == 0
    with pytest.raises(ValueError, match="mais dois do tipo elmo"):  # o épico de agora não tem par
        pet.act(con, boss.id, "cubo", str(ids[0]), now=T0 + 3)


def test_defense_coins_stop_growing_and_the_smith_sells_at_the_cap(settings, people, monkeypatch):
    """A moeda com valor (17/11/2026): a moeda por nível da defesa para de crescer no `COIN_TOP`, e o ferreiro vende do
    teto do item (5 × o nível do bichinho)."""
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, xp=pet.xp_for(20), level=20)
    row, state = row_of(con, pid), state_of(con, pid)
    fighters = [petdefense.fighter(row, state | {"place": "praca"}, None, T0, True, "praca")]
    for level, coins in ((101, 11), (999, 1 + petdefense.COIN_TOP // 10)):
        before = state["coins"]
        with con:
            petdefense._reward(con, row, state, {"user_id": boss.id, "place": "praca", "level": level, "best": level - 1, "state": {}}, fighters, T0)
        assert state["coins"] - before == coins
    top = petgear.CAP_K * 20  # o teto do nível 20
    _defense_record(con, boss.id, 10_000)  # a defesa longe: o teto do bichinho manda
    assert all(.85 * top - 1 <= i["level"] <= top for i in pet._smith_stock(con, row, state, T0))  # sem nada vestido, perto do teto


def _defense_record(con, user_id: int, best: int, place: str = "praca") -> None:
    """O recorde da defesa da conta num lugar (a régua do ferreiro desde 11/12/2026)."""
    with con:
        con.execute("INSERT INTO pet_defense(user_id, place, level, best, updated_at) VALUES (?, ?, ?, ?, '') "
                    "ON CONFLICT(user_id, place) DO UPDATE SET best = excluded.best", (user_id, place, best + 1, best))


def test_the_smith_never_goes_past_the_account_defense_record_plus_a_small_margin(settings, people):
    """O teto do ferreiro (11/12/2026, o dono: "o ferreiro não pode, ele tá atalhando tempo de farm"): o estoque, a
    encomenda e a aposta vão até o teto do bichinho e até o recorde da defesa da conta (com o começo da região) mais 10%,
    no mínimo 50 níveis. O preço segue o nível novo. O covil e a defesa não mudam."""
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Bigorna", now=T0)
    patch_state(con, pid, coins=50_000_000, xp=pet.xp_for(300), place=pet.SHOP)  # o teto do bichinho: 3.600
    with con:
        con.execute("INSERT INTO pet_mats(user_id, key, n) VALUES (?, 'loja:ferreiro', 10)", (boss.id,))
    assert petshop.smith_top(con, boss.id, 3_600) == 50  # sem defesa nenhuma: só a folga mínima
    _defense_record(con, boss.id, 1_000)
    _defense_record(con, boss.id, 1_430, "abismo")  # o abismo começa no 70: conta 1.500
    assert petshop.defense_record(con, boss.id) == 1_500 and petshop.smith_top(con, boss.id, 3_600) == 1_650
    assert petshop.smith_top(con, boss.id, 1_200) == 1_200  # o teto do bichinho abaixo: ele manda
    _defense_record(con, boss.id, 200, "bosque")
    assert petshop.smith_top(con, boss.id, 10_000) == 1_650  # um lugar baixo não puxa o recorde para baixo
    market = pet.market(con, boss.id, now=T0)
    assert market["smith"] and all(i["level"] <= 1_650 for i in market["smith"])
    assert market["smith_more"]["gamble_price"] == petshop.gamble_price(1_650)
    assert market["smith_more"]["order_price"] == petshop.order_price(1_650)
    got = pet.act(con, boss.id, "encomenda", "luvas::praca", now=T0 + 1)["order_item"]
    assert got["level"] <= 1_650
    gambled = [pet.act(con, boss.id, "aposta", kind, now=T0 + 2 + n) for n, kind in enumerate(("botas", "elmo"))]
    levels = [r[0] for r in con.execute("SELECT level FROM pet_gear WHERE user_id = ? AND source = 'ferreiro:aposta'", (boss.id,))]
    assert len(gambled) == 2 and levels == [1_650, 1_650]



def test_legendary_drops_are_uniques_with_context_effects_resonance_and_their_own_look():
    """Os únicos (17/11/2026): o lendário (a raridade mais alta) que cai é um único do tipo dele, com nome, cores e desenho
    próprios; o efeito muda na defesa (pve), nos chefões (pvm) e na arena (pvp), e soma a ressonância no bichinho do mesmo
    elemento. O épico segue com os efeitos gerais."""
    assert {u["kind"] for u in petunique.UNIQUES.values()} == set(petgear.KINDS)  # todo tipo tem os seus
    # desde 02/12/2026, cada tipo tem os três jeitos (o tanque, o golpe e o arcano), e cada elemento tem três ou quatro
    assert all({petunique.UNIQUES[k]["build"] for k in petunique.of_kind(kind)} == {"tanque", "golpe", "arcano"} for kind in petgear.KINDS)
    assert all(3 <= len([u for u in petunique.UNIQUES.values() if u["element"] == e]) <= 4 for e in pet.WHEEL)
    epic = petgear.uniquify({"kind": "luvas", "shape": 0, "rarity": "epico", "level": 50, "element": "brasa", "seed": 3})
    assert not petgear.unique_of(epic) and petgear.effect(epic) in petgear.EFFECTS  # o épico não é único
    item = petgear.uniquify(epic | {"rarity": "lendario"})
    key = petgear.unique_of(item)
    spec = petunique.UNIQUES[key]
    assert key in petunique.of_kind("luvas") and item["shape"] == spec["shape"] and petgear.colors(item) == list(spec["colors"])
    assert petgear.name(item) == spec["label"] and petgear.name(item | {"refine": 3}) == spec["label"] + " +3"
    # o mesmo item rende diferente em cada contexto; no bichinho do elemento dele, mais
    mods = {ctx: petpower.mods([], petgear.effect_mods([item], ctx, None)) for ctx in ("pve", "pvm", "pvp")}
    assert len({json.dumps(m, sort_keys=True) for m in mods.values()}) >= 2
    assert petpower.mods([], petgear.effect_mods([item], "pve", spec["element"])) != mods["pve"]
    # a força de lendário: o efeito do catálogo, 50% a mais
    k, v = next(iter(spec["mod"].items()))
    got = mods["pve"][k] - petpower.NO_MOD[k]
    assert got == pytest.approx((v - (1 if k in petunique.MULT else 0)) * petunique.STRENGTH, rel=.01)
    # a página recebe a história, o efeito de cada contexto e a ressonância
    d = petgear.describe(item | {"id": 1, "pet_id": None, "source": "teste", "refine": 0, "effect": key})
    assert d["rarity_label"] == "Lendário único" and d["unique"]["lore"] and d["unique"]["contexts"] and d["unique"]["res"]


def _rule_duel(attacker: dict, target: dict, rule: dict, salt: int = 1) -> dict:
    """Uma luta de dois na arena, com `rule` posto à mão no primeiro (as regras dos lendários, `petpower.ITEM_RULES`)."""
    row = {"id": 1, "user_id": 1, "name": "A", "element": "folha", "seed": 7}
    a = petarena.fighter(row, attacker, [], T0) | rule
    b = petarena.fighter(row | {"id": 2, "name": "B", "seed": 8}, target, [], T0)
    return petarena.brawl([a, b], [0, 1], T0, salt)[1]


def test_the_new_legendaries_change_how_the_pet_fights():
    """Os lendários de 02/12/2026 (o dono: "itens que mudem a forma de jogar"): cada um traz uma regra, e a regra chega na
    luta. As forças que contam como outras (a defesa no golpe, a velocidade na defesa e no poder), o crítico que atravessa
    a defesa, o poder que acerta crítico e o poder refletido; o revide e a cura do poder vêm da árvore de talentos."""
    row = {"id": 1, "user_id": 1, "name": "A", "element": "folha", "seed": 7}
    st = pet._fresh(dict(dict.fromkeys(pet.STATS, 200), defesa=600, velocidade=600), T0, 1) | WELL

    def worn(key, kind):
        return [{"id": 1, "kind": kind, "shape": 0, "rarity": "lendario", "level": 100, "element": None, "seed": 3, "pet_id": 1, "effect": key}]

    for key, kind, field in (("gorro_geleira", "elmo", "dmg"), ("botas_carapaca", "botas", "armor"), ("sandalias_mare", "botas", "splash")):
        bare = petarena.fighter(row, st, worn("nenhum", kind), T0)
        assert petarena.fighter(row, st, worn(key, kind), T0)[field] > bare[field]  # a força de outra conta aqui, na arena
    plain = petdefense.fighter(row, st, worn("nenhum", "elmo"), T0, True, "praca")
    assert petdefense.fighter(row, st, worn("gorro_geleira", "elmo"), T0, True, "praca")["dmg"] > plain["dmg"]  # e na defesa
    assert petdefense.fighter(row, st, worn("botas_carapaca", "botas"), T0, True, "praca")["defense"] > plain["defense"]
    for key, kind, rule in (("oculos_grifo", "oculos", "pierce"), ("luvas_tremor", "luvas", "spell_crit"), ("viseira_abismo", "oculos", "reflect"),
                            ("cachecol_musgo", "lenco", "spell_heal"), ("cachecol_musgo", "lenco", "far_spell"), ("colar_lascas", "amuleto", "riposte")):
        assert petarena.fighter(row, st, worn(key, kind), T0)[rule] > 0  # o item leva a regra para a luta
        assert petdefense.fighter(row, st, worn(key, kind), T0, True, "praca")[rule] > 0
    # o crítico que atravessa: contra a casca grossa, o crítico de quem atravessa bate mais
    sharp = pet._fresh(dict(dict.fromkeys(pet.STATS, 300), destreza=3000), T0, 1) | WELL
    shell = pet._fresh(dict(dict.fromkeys(pet.STATS, 300), defesa=4000, vida=3000), T0, 2) | WELL

    def crit_mean(rule):
        hits = [sh[3] for k in range(4) for sh in _rule_duel(sharp, shell, rule, k)["shots"] if sh[1] == 0 and sh[4] == 1]
        return sum(hits) / len(hits)

    assert crit_mean({"pierce": 1.0}) > 1.3 * crit_mean({"pierce": 0.0})
    # o poder que acerta crítico: o maior estouro passa do maior sem a regra
    wise = pet._fresh(dict(dict.fromkeys(pet.STATS, 300), destreza=3000, inteligencia=1500), T0, 1) | WELL

    def top_power(rule):
        return max(sh[3] for k in range(4) for sh in _rule_duel(wise, shell, rule, k)["shots"] if sh[1] == 0 and sh[4] == 2)

    assert top_power({"spell_crit": 1.0}) > 1.3 * top_power({"spell_crit": 0.0})
    # o poder de longe: na ponta do alcance bate mais, e colado, menos (a conta da Mira de longe, agora no poder)
    assert pettalents.ranged(.3, 30.0, 30.0) > 1 > pettalents.ranged(.3, 1.0, 30.0)
    # o reflexo: parte do poder volta para quem soltou (sem os espinhos, só o poder volta)
    mirror = pet._fresh(dict.fromkeys(pet.STATS, 300), T0, 2) | WELL
    rp = _rule_duel(mirror, wise, {"reflect": .5, "thorns": 0.0})
    back = [sh for sh in rp["shots"] if sh[1] == 0 and sh[2] == 1 and sh[4] == 9]
    assert back and not [sh for sh in _rule_duel(mirror, wise, {"reflect": 0.0, "thorns": 0.0})["shots"] if sh[1] == 0 and sh[4] == 9]


def test_the_spear_tip_lets_the_crit_through_the_tank_and_does_not_stack_with_the_goggles():
    """A Ponta da Lança (11/12/2026, o dono: "calibre criando ou substituindo um talento do golpe que ajude ele a virar"): a
    regra dos Óculos do Grifo na árvore do golpe, no lugar da Mira de longe. O crítico atravessa a defesa, a guarda e os
    espinhos de quem leva, na arena e na defesa; a fresta do talento e a do lendário não somam: vale a maior."""
    from cardline import pettalents
    row = {"id": 1, "user_id": 1, "name": "A", "element": "folha", "seed": 7}
    plain = pet._fresh(dict(dict.fromkeys(pet.STATS, 300), destreza=3000), T0, 1) | WELL | {"talent_tree": pettalents.new_tree(), "talents": []}
    spear = plain | {"talents": ["ponta_lanca"] * 5}
    arena = petarena.fighter(row, spear, [], T0)
    assert arena["pierce"] > 0 and petarena.fighter(row, plain, [], T0)["pierce"] == 0
    assert petdefense.fighter(row, spear, [], T0, True, "praca")["pierce"] == arena["pierce"]  # e na defesa
    assert "atravessa" in pettalents.effect("ponta_lanca", 5)["total"] and pettalents.effect("ponta_lanca", 2)["gain"]
    assert "far_strike" not in petpower.NO_MOD  # a Mira de longe saiu: ninguém tinha
    # a fresta não soma: com os Óculos, vale a maior das duas
    goggles = [{"id": 1, "kind": "oculos", "shape": 0, "rarity": "lendario", "level": 100, "element": None, "seed": 3, "pet_id": 1,
                "effect": "oculos_grifo"}]
    alone = petarena.fighter(row, plain, goggles, T0)["pierce"]
    assert 0 < alone and petarena.fighter(row, spear, goggles, T0)["pierce"] == max(alone, arena["pierce"])
    # na luta: contra os espinhos, o crítico de quem tem a lança devolve menos (a parte que atravessa não volta)
    shell = petarena.fighter(row | {"id": 2, "name": "B", "seed": 8}, pet._fresh(dict(dict.fromkeys(pet.STATS, 300), vida=3000), T0, 2) | WELL, [], T0)

    def back_per_hit(f):
        sent = back = 0.0
        for k in range(4):
            for sh in petarena.brawl([dict(f), dict(shell, thorns=.5)], [0, 1], T0, k)[1]["shots"]:
                sent += sh[3] if sh[1] == 0 and sh[4] in (0, 1, 8) else 0.0
                back += sh[3] if sh[1] == 1 and sh[2] == 0 and sh[4] == 9 else 0.0
        return back / sent

    bare = petarena.fighter(row, plain, [], T0)
    assert back_per_hit(arena) < .9 * back_per_hit(bare)


def test_the_arcane_crack_lets_the_power_through_the_guard_only_in_the_arena():
    """A Fresta Arcana (11/12/2026, o dono: "pode criar o novo talento"): o décimo do arcano, a irmã da Ponta da Lança no
    poder. O poder atravessa parte da guarda de quem leva, na arena: contra quem segura com a guarda (o tanque), ele entra
    mais; contra quem não tem guarda, é o mesmo poder."""
    from cardline import pettalents
    arcane = [k for k, t in petpower.TALENTS.items() if t["build"] == "arcano" and not t.get("element")]
    assert "fresta_arcana" in arcane and len(arcane) + 1 == sum(t["build"] == "golpe" for t in petpower.TALENTS.values())
    row = {"id": 1, "user_id": 1, "name": "A", "element": "mare", "seed": 7}
    plain = pet._fresh(dict(dict.fromkeys(pet.STATS, 300), inteligencia=3000), T0, 1) | WELL | {"talent_tree": pettalents.new_tree(), "talents": []}
    crack = plain | {"talents": ["fresta_arcana"] * 5}
    with_crack, bare = petarena.fighter(row, crack, [], T0), petarena.fighter(row, plain, [], T0)
    assert with_crack["spell_pierce"] > 0 and bare["spell_pierce"] == 0
    assert "guarda" in pettalents.effect("fresta_arcana", 5)["total"] and pettalents.effect("fresta_arcana", 2)["gain"]
    foe = petarena.fighter(row | {"id": 2, "name": "B", "seed": 8}, pet._fresh(dict(dict.fromkeys(pet.STATS, 300), vida=3000), T0, 2) | WELL, [], T0)

    def per_power(f, guard):
        hits = [sh[3] for k in range(4) for sh in petarena.brawl([dict(f), dict(foe, guard=guard)], [0, 1], T0, k)[1]["shots"]
                if sh[1] == 0 and sh[2] == 1 and sh[4] == 2]
        return sum(hits) / len(hits)

    assert per_power(with_crack, .6) > 1.08 * per_power(bare, .6)  # contra a guarda, o poder entra mais
    assert abs(per_power(with_crack, 0.0) / per_power(bare, 0.0) - 1) < .05  # sem guarda, nada muda


def test_the_garra_fills_at_the_center_rhythm_so_speed_does_not_buy_more_powers(monkeypatch):
    """A garra no ritmo do centro (11/12/2026, o dono: "ok pra b"): cada golpe enche o ritmo de quem tem a velocidade na
    média das forças ÷ o ritmo dele. Quem treinou muita velocidade enche menos por golpe e solta menos poderes; quem treinou
    pouca, mais; quem já solta um por golpe ganha a sobra em força. Vale nos três motores e no lutador único."""
    from cardline import petfighter, pettalents
    row = {"id": 1, "user_id": 1, "name": "A", "element": "mare", "seed": 7}
    base = dict.fromkeys(pet.STATS, 1000)
    fast = pet._fresh(base | {"velocidade": 4000}, T0, 1) | WELL | {"talent_tree": pettalents.new_tree(), "talents": []}
    slow = pet._fresh(base | {"velocidade": 200}, T0, 1) | WELL | {"talent_tree": pettalents.new_tree(), "talents": []}
    f_fast, f_slow = petarena.fighter(row, fast, [], T0), petarena.fighter(row, slow, [], T0)
    assert f_fast["gain"] < 1 < f_slow["gain"]
    assert petdefense.fighter(row, fast, [], T0, True, "praca")["gain"] < 1 < petdefense.fighter(row, slow, [], T0, True, "praca")["gain"]
    assert petreunion.brawler(row, fast, [], T0, "praca", False)["gain"] < 1
    assert petfighter.arena(row, fast, [], T0)["gain"] == f_fast["gain"]  # o lutador único dá a mesma conta
    # a Ficha mostra o poder em segundos: no ritmo do centro, e não no do golpe
    assert petarena.sheet(f_fast)["power_s"] > f_fast["every"] / f_fast["rate"]
    # na luta, quem bate rápido solta menos poderes do que soltava com um ponto por golpe
    foe = petarena.fighter(row | {"id": 2, "name": "B", "seed": 8}, pet._fresh(base | {"vida": 6000}, T0, 2) | WELL, [], T0)

    def powers(f):
        return sum(sum(1 for pw in petarena.brawl([dict(f), dict(foe)], [0, 1], T0, k)[1]["powers"] if pw[1] == 0) for k in range(3))

    now = powers(f_fast)
    monkeypatch.setattr(petpower, "GARRA_CENTRO", False)
    before = petarena.fighter(row, fast, [], T0)
    assert before["gain"] == 1.0 and now < powers(before)
    # o piso: com a garra cheia a cada golpe, a sobra vira força do poder
    monkeypatch.setattr(petpower, "GARRA_CENTRO", True)
    assert petpower.garra_gain(1.0, 1.5, 1) == (1.5, 1.5) and petpower.garra_gain(1.0, 1.5, 4) == (1.5, 1.0)


def test_the_legendary_effect_swap_draws_another_unique_of_the_kind_never_the_same(settings, people, monkeypatch):
    """A troca do efeito do lendário (o dono, 02/12/2026): continua um sorteio entre os outros únicos do tipo, nunca o
    atual; com três ou quatro por tipo, os óculos de arcano chegam ao de golpe e ao de tanque."""
    con, boss, *_ = people
    pet.hatch(con, boss.id, None, "Gota", now=T0)
    with con:
        petgear.give(con, boss.id, "cristal", 3 * petlegacy.EFFECT_COST)
        item_id = petgear.add(con, boss.id, {"kind": "oculos", "shape": 2, "rarity": "lendario", "level": 50, "element": None,
                                             "seed": 3, "effect": "monoculo_fundo"}, "teste", T0)
    seen = []
    for k, roll in enumerate((0.0, .5, .99)):
        monkeypatch.setattr(petgear, "ROLL", lambda roll=roll: roll)
        before = petgear.effect(petgear.own(con, boss.id, item_id))
        pet.act(con, boss.id, "efeito", str(item_id), now=T0 + 1 + k)
        after = petgear.own(con, boss.id, item_id)
        assert after["effect"] != before and after["effect"] in petunique.of_kind("oculos")  # nunca o mesmo, sempre do tipo
        assert after["shape"] == petunique.UNIQUES[after["effect"]]["shape"]  # o desenho vem junto
        seen.append(after["effect"])
    assert {petunique.UNIQUES[k]["build"] for k in seen} >= {"golpe", "tanque"}
    assert petgear.mats(con, boss.id)["cristal"] == 0


def test_low_health_takes_experience_and_strength(settings, people):
    """A saúde em faixas (17/11/2026): abatido (abaixo de 70) ganha 25% menos experiência e luta com 10% menos força;
    doente (abaixo de 30), metade da experiência."""
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, **WELL)
    pet.view(con, boss.id, boss, now=T0 + 1)  # marca a experiência vista
    for health, k in ((100.0, 1.0), (50.0, .75), (20.0, .5)):
        patch_state(con, pid, health=health)
        xp = state_of(con, pid)["xp"]
        patch_state(con, pid, xp=xp + 40)
        view = pet.view(con, boss.id, boss, now=T0 + 2)
        assert state_of(con, pid)["xp"] == xp + round(40 * k)
        assert view["pet"]["health_band"]["label"] == {1.0: "Bem", .75: "Abatido", .5: "Doente"}[k]
    row = row_of(con, pid)
    strong = petdefense.fighter(row, state_of(con, pid) | {"health": 100.0, "place": "praca"}, None, T0, True, "praca")
    tired = petdefense.fighter(row, state_of(con, pid) | {"health": 50.0, "place": "praca"}, None, T0, True, "praca")
    assert tired["dmg"] == pytest.approx(strong["dmg"] * .9, rel=.01)


def test_the_market_grows_with_levels_capped_by_the_pet_and_the_smith_gamble(settings, people):
    """A feira que cresce (17/11/2026): cada barraca sobe de nível com moedas e um material, só até o que o bichinho
    deixa (um a cada 15 níveis dele); o ferreiro melhora o estoque, abre a encomenda, a pedra e a aposta (com chance
    real de lendário); a quitanda e o boticário abrem o que vendem a mais."""
    from cardline import petshop
    con, boss, friend, _ = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, **WELL, place="feira", xp=pet.xp_for(5), level=5, coins=2_000_000)
    with con:
        petgear.give(con, boss.id, "po", 10_000)
    # no nível 5, o bichinho não deixa a barraca passar do 1, mesmo com recursos sobrando
    assert petshop.cap(5) == 1 and petshop.cap(30) == 3 and petshop.cap(500) == petshop.TOP
    with pytest.raises(ValueError, match="ainda é pequeno"):
        pet.act(con, boss.id, "investir", "ferreiro", now=T0 + 1)
    # no nível 135, até o 10; cada nível gasta as moedas e o pó
    patch_state(con, pid, xp=pet.xp_for(135), level=135)
    for n in range(2, 11):
        pet.act(con, boss.id, "investir", "ferreiro", now=T0 + n)
    assert petshop.level(con, boss.id, "ferreiro") == 10
    assert petgear.mats(con, boss.id)["po"] == 10_000 - sum(15 * n * n for n in range(2, 11))
    assert state_of(con, pid)["coins"] == 2_000_000 - sum(petshop.COINS.values())
    upgrades = con.execute("SELECT SUM(n) FROM pet_stats WHERE user_id = ? AND area = 'feira' AND key LIKE 'barraca:ferreiro:%'",
                           (boss.id,)).fetchone()[0]
    assert upgrades == 9
    powder = con.execute("SELECT SUM(n) FROM pet_stats WHERE user_id = ? AND area = 'feira' AND key = 'material:ferreiro:po'",
                         (boss.id,)).fetchone()[0]
    assert powder == sum(15 * n * n for n in range(2, 11))
    assert _flow(con, boss.id, "po")["barracas"] == (0, powder)
    with pytest.raises(ValueError, match="o máximo"):
        pet.act(con, boss.id, "investir", "ferreiro", now=T0 + 20)
    # o estoque cresce e melhora
    assert petshop.stock_size(10) > petshop.stock_size(1) and petshop.odds(10)["epico"] > 5 * petshop.odds(1)["epico"]
    market = pet.market(con, boss.id, now=T0 + 21)
    assert len(market["smith"]) == petshop.stock_size(10) and market["shops"]["ferreiro"]["level"] == 10
    # a encomenda (o tipo e a pedra), uma por dia
    offer = market["smith_more"]
    assert sum(o["percent"] for o in offer["order_odds"]) == pytest.approx(100)
    assert offer["order_price"] < offer["gamble_price"]
    with pytest.raises(ValueError, match="conjunto"):
        pet.act(con, boss.id, "encomenda", "luvas:brasa:invalido", now=T0 + 22)
    out = pet.act(con, boss.id, "encomenda", "luvas:brasa:bosque", now=T0 + 22)
    assert state_of(con, pid)["coins"] == market["coins"] - offer["order_price"]
    assert out["order_item"]["set"]["key"] == "bosque"
    got = con.execute("SELECT * FROM pet_gear WHERE user_id = ? AND source = 'ferreiro:encomenda:bosque'", (boss.id,)).fetchone()
    assert petgear.set_of(got) == "bosque" and got["id"] == out["order_item"]["id"]
    assert petgear.origin(got["source"]) == "encomenda"
    assert got["kind"] == "luvas" and got["element"] == "brasa" and "encomenda chegou" in out["text"]
    with pytest.raises(pet.Limit, match="Uma encomenda por dia"):
        pet.act(con, boss.id, "encomenda", "elmo:", now=T0 + 23)
    # a pedra, uma por semana
    stones = petgear.mats(con, boss.id)["pedra"]
    pet.act(con, boss.id, "pedra_ferreiro", now=T0 + 24)
    assert petgear.mats(con, boss.id)["pedra"] == stones + 1
    with pytest.raises(pet.Limit, match="Uma pedra por semana"):
        pet.act(con, boss.id, "pedra_ferreiro", now=T0 + 25)
    # a aposta: com a sorte no menor número, sai o lendário (um único); três por dia
    prize = pet.act(con, boss.id, "aposta", "botas", now=T0 + 26)["gamble_item"]
    assert prize["set"]["key"] in petgear.SETS
    assert petgear.set_of(petgear.own(con, boss.id, prize["id"])) == prize["set"]["key"]
    row, state = row_of(con, pid), state_of(con, pid)
    with con:
        item = petshop.gamble(con, row, state, "botas", 300, T0 + 27, roll=lambda: 0.0)
    assert item["rarity"] == "lendario" and petgear.unique_of(item) and item["kind"] == "botas"
    assert petgear.set_of(item) in petgear.SETS
    with con:
        assert petshop.gamble(con, row, state, "botas", 300, T0 + 28, roll=lambda: .99)["rarity"] == "incomum"
    with pytest.raises(pet.Limit, match="3 apostas por dia"):
        petshop.gamble(con, row, state, "botas", 300, T0 + 29, roll=lambda: .99)
    # o boticário no nível 3 abre o remédio forte; antes, não se vende
    with pytest.raises(ValueError, match="não está à venda"):
        pet.act(con, boss.id, "comprar", "remedio_forte", now=T0 + 30)
    patch_state(con, pid, items={"remedio": 10, "pimenta_dragao": 15})
    for n in (2, 3):
        pet.act(con, boss.id, "investir", "boticario", now=T0 + 30 + n)
    pet.act(con, boss.id, "comprar", "remedio_forte", now=T0 + 40)
    patch_state(con, pid, health=10.0)
    out = pet.act(con, boss.id, "comer", "remedio_forte", now=T0 + 41)
    assert state_of(con, pid)["health"] >= 90 and "+80 de saúde" in out["text"]
    # a quitanda no nível 5 vende a comida rara, três de cada por dia, cada uma o triplo da anterior (07/12/2026)
    for n in range(2, 6):
        pet.act(con, boss.id, "investir", "quitanda", now=T0 + 42 + n)
    for paid in (500, 1_500, 4_500):
        coins = state_of(con, pid)["coins"]
        quit = next(x for x in pet.market(con, boss.id, now=T0 + 50)["stalls"] if x["key"] == "quitanda")
        pepper = next(x for x in quit["items"] if x["key"] == "pimenta_dragao")
        assert pepper["price"] == paid and pepper["daily"] == 3 and not pepper["sold"]
        pet.act(con, boss.id, "comprar", "pimenta_dragao", now=T0 + 50)
        assert state_of(con, pid)["coins"] == coins - paid
    quit = next(x for x in pet.market(con, boss.id, now=T0 + 50)["stalls"] if x["key"] == "quitanda")
    pepper = next(x for x in quit["items"] if x["key"] == "pimenta_dragao")
    assert pepper["left"] == 0 and pepper["sold"]
    assert next(x for x in quit["items"] if x["key"] == "mel_trovao")["price"] == 500  # a conta é de cada rara
    with pytest.raises(pet.Limit, match="3 vezes por dia"):
        pet.act(con, boss.id, "comprar", "pimenta_dragao", now=T0 + 51)
    # a rara usa o preço novo na compra e na recompra; as épicas têm outra taxa
    assert pet.ITEMS["iguaria"]["rarity"] == "epica"
    assert petshop.food_prices()["bolo"] == 3_000
    patch_state(con, pid, coins=1_000_000, items={"iguaria": 2, "biscoito": 1, "pimenta_dragao": 12, "remedio": 1})
    quit = next(x for x in pet.market(con, boss.id, now=T0 + 51)["stalls"] if x["key"] == "quitanda")
    assert quit["sell_rate"] == .3 and quit["sell_epic_rate"] == .15
    assert {x["key"]: x["price"] for x in quit["sell"]} == {"iguaria": 3_750, "biscoito": 4, "pimenta_dragao": 150}
    pet.act(con, boss.id, "vender", "iguaria", now=T0 + 51)
    assert state_of(con, pid)["coins"] == 1_003_750 and state_of(con, pid)["items"]["iguaria"] == 1
    with pytest.raises(ValueError, match="não compra"):
        pet.act(con, boss.id, "vender", "remedio", now=T0 + 51)
    with pytest.raises(ValueError, match="não tem"):
        pet.act(con, boss.id, "vender", "bolo", now=T0 + 51)
    for n in (6, 7):
        pet.act(con, boss.id, "investir", "quitanda", now=T0 + 51 + n / 10)
    out = pet.act(con, boss.id, "vender", "iguaria", now=T0 + 51.9)
    assert "por 7500 moedas" in out["text"]
    assert petshop.sell_offer(con, boss.id)["bolo"] == 900
    coins = state_of(con, pid)["coins"]
    pet.act(con, boss.id, "vender", "pimenta_dragao", now=T0 + 51.95)
    assert state_of(con, pid)["coins"] == coins + 350
    assert state_of(con, pid)["items"]["iguaria"] == 0
    # no nível 9 da quitanda, uma quarta rara de cada por dia, pelo triplo de novo; a venda de volta segue no preço base
    assert [petshop.rare_day(n) for n in (4, 5, 8, 9, 10)] == [0, 3, 3, 4, 8]
    assert [petshop.RARE_PRICE * petshop.day_k("pimenta_dragao", n) for n in range(4)] == [500, 1_500, 4_500, 13_500]
    assert petshop.day_k("bolo", 3) == 1 and petshop.food_prices()["pimenta_dragao"] == petshop.RARE_PRICE
    # o ateliê sobe só com moedas e vende o baú maior (23/11/2026): o de 80 no nível 3, o de 100 no 5, uma vez por conta
    assert petgear.chest(con, boss.id) == petgear.CHEST == 60
    with pytest.raises(ValueError, match="nível 3 do ateliê"):
        pet.act(con, boss.id, "bau", "80", now=T0 + 52)
    for n in (2, 3):
        pet.act(con, boss.id, "investir", "atelie", now=T0 + 52 + n / 10)
    with pytest.raises(ValueError, match="nível 5 do ateliê"):
        pet.act(con, boss.id, "bau", "100", now=T0 + 52.4)
    coins = state_of(con, pid)["coins"]
    pet.act(con, boss.id, "bau", "80", now=T0 + 52.5)
    assert petgear.chest(con, boss.id) == 80 and state_of(con, pid)["coins"] == coins - petshop.CHESTS[80][1] >= 0
    assert petgear.full(con, boss.id) is False and pet.market(con, boss.id, now=T0 + 52.5)["cap"] == 80
    with pytest.raises(ValueError, match="já tem 80"):
        pet.act(con, boss.id, "bau", "80", now=T0 + 52.6)
    with pytest.raises(ValueError, match="não tem esse baú"):
        pet.act(con, boss.id, "bau", "500", now=T0 + 52.6)
    # a cena da feira leva o nível de cada barraca (a página desenha cada uma pelo dela), também para quem só olha;
    # longe da feira, não leva
    assert pet.view(con, boss.id, boss, now=T0 + 52)["pet"]["scene"]["stalls"] == {"quitanda": 7, "boticario": 3, "ferreiro": 10, "atelie": 3}
    assert pet.view(con, boss.id, friend, now=T0 + 52)["pet"]["scene"]["stalls"]["ferreiro"] == 10
    pet.act(con, boss.id, "ir", "rancho", now=T0 + 53)
    assert pet.view(con, boss.id, boss, now=T0 + 54)["pet"]["scene"]["stalls"] is None


def test_ranch_residents_work_by_element_eat_and_grow_slowly_without_aging(settings, people):
    """Os moradores (17/11/2026): até 3 da reserva moram no rancho, sem envelhecer; cada um trabalha no ofício do
    elemento, come uma comida da sacola por dia (sem comida, para) e ganha experiência devagar, até 10 níveis abaixo
    do ativo. Os itens do rancho ajudam."""
    from cardline import petranch
    con, boss, *_ = people
    main = pet.hatch(con, boss.id, None, "Chefe", now=T0)
    patch_state(con, main, **WELL, xp=pet.STAGES[3][2], level=pet.STAGE_LEVELS[3], items={"biscoito": 10})  # veterano
    def stash(name, element):  # um monstrinho na reserva, do elemento pedido (a cópia do ativo, para não depender do gacha)
        with con:
            cur = con.execute("INSERT INTO pets(user_id, name, game, run_id, element, seed, born_at, state, updated_at, place, stash)"
                              " SELECT user_id, ?, game, run_id, ?, seed + 1, born_at, state, updated_at, 'rancho', ? FROM pets WHERE id = ?",
                              (name, element, pet._iso(T0), main))
        patch_state(con, cur.lastrowid, xp=0, level=1, items={})
        return cur.lastrowid
    forja, pesca = stash("Faísca", "brasa"), stash("Onda", "mare")
    pet.act(con, boss.id, "morador", f"por:{forja}", now=T0 + 1)
    pet.act(con, boss.id, "morador", f"por:{pesca}", now=T0 + 1)
    assert [r["id"] for r in petranch.residents(con, boss.id)] == [forja, pesca]
    # eles aparecem de fato no rancho: a cena da casa leva os dois, com o desenho, os hábitos e o ofício
    scene = pet.view(con, boss.id, boss, now=T0 + 2)["pet"]["scene"]
    assert scene["place"] == "rancho" and [r["id"] for r in scene["residents"]] == [forja, pesca]
    assert all(r["sprite"] and r["habits"] and "por dia" in r["job"] for r in scene["residents"])
    span = state_of(con, forja)["span"]
    # dois dias depois: a forja rende pó, a pesca alga; cada um comeu dois biscoitos; os dois ganharam experiência
    patch_state(con, main, **WELL, at=T0 + 2 * DAY)  # o ativo bem cuidado (senão ele morre no meio do teste)
    pet.view(con, boss.id, boss, now=T0 + 1 + 2 * DAY)
    assert petgear.mats(con, boss.id)["po"] == 12 and state_of(con, main)["items"]["alga"] == 4
    assert state_of(con, main)["items"]["biscoito"] == 10 - 4
    assert state_of(con, forja)["xp"] == 2 * petranch.RES_XP and state_of(con, forja)["span"] == span  # não envelhece
    # sem comida, param
    patch_state(con, main, **WELL, items={}, at=T0 + 4 * DAY)
    before = petgear.mats(con, boss.id)["po"]
    pet.view(con, boss.id, boss, now=T0 + 1 + 4 * DAY)
    assert petgear.mats(con, boss.id)["po"] == before
    # a experiência para 10 níveis abaixo do ativo
    patch_state(con, main, **WELL, items={"biscoito": 99}, at=T0 + 9 * DAY)
    cap = pet.xp_for(pet.STAGE_LEVELS[3] - petranch.RES_GAP)
    patch_state(con, forja, xp=cap - 5)
    pet.view(con, boss.id, boss, now=T0 + 1 + 9 * DAY)
    assert state_of(con, forja)["xp"] == cap
    pet.view(con, boss.id, boss, now=T0 + 1 + 9 * DAY)
    assert state_of(con, forja)["xp"] == cap
    # o item do elemento faz o morador dele render mais
    assert petranch.effects([["braseiro", 1]], None)["res"]["el"]["brasa"] == 1.5
    # o texto do ofício diz o que ele rende de verdade: a raridade e os itens da máquina entram (24/11/2026, o dono)
    fx = petranch.effects([["braseiro", 1], ["cama", 3]], None)["res"]
    assert petranch.job_rate("brasa", "raro", fx) == pytest.approx(6 * 1.5 * 1.2 * 1.5)
    assert petranch.job_text("brasa", petranch.job_rate("brasa", "raro", fx)).startswith("Forja: 16 de pó de forja por dia (6 na base")
    assert petranch.job_text("brasa", 6.0) == petranch.job_text("brasa") == "Forja: 6 de pó de forja por dia"
    assert "Os moradores trabalham 20% mais depressa." in petranch.summary([["braseiro", 1], ["cama", 3]], None)
    assert "A Forja (os moradores de Brasa) rende 50% a mais." in petranch.summary([["braseiro", 1], ["cama", 3]], None)
    # tirar do rancho: volta a só esperar
    pet.act(con, boss.id, "morador", f"tirar:{forja}", now=T0 + 10 * DAY)
    assert [r["id"] for r in petranch.residents(con, boss.id)] == [pesca]


def test_the_monstrodex_counts_species_research_and_pays_milestones_once(settings, people, monkeypatch):
    """O Monstrodex (17/11/2026): 63 espécies (o corpo e o elemento), criadas e vistas, com a pesquisa de 1 a 5; os marcos
    pagam uma vez (25%: cristais; 50%: cápsulas; 75%: uma vaga de morador; 100%: o amuleto brilhante)."""
    from cardline import petdex, petranch
    con, boss, friend, third = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, **WELL)
    view = pet.view(con, boss.id, boss, now=T0 + 1)["dex"]
    assert view["total"] == 63 == len(view["species"]) and view["made"] == 1
    made = next(x for x in view["species"] if x["rank"])
    assert made["rank"] == 1 and made["sprite"]["frames"]
    # a pesquisa sobe com a fase e chega a 5 com o brilhante
    patch_state(con, pid, xp=pet.xp_for(35), shiny=True)
    assert max(petdex.research(con, boss.id).values()) == 5
    # os marcos: com 16 espécies (25%), os cristais, uma vez só
    monkeypatch.setattr(petdex, "research", lambda con, uid: {f"x{i}": 1 for i in range(16)})
    before = petgear.mats(con, boss.id)["cristal"]
    pet.view(con, boss.id, boss, now=T0 + 2)
    pet.view(con, boss.id, boss, now=T0 + 3)
    assert petgear.mats(con, boss.id)["cristal"] == before + 10
    # com 48 (75%), as cápsulas e o lugar a mais de item no rancho (desde o prêmio do boticário, a vaga de morador saiu daqui)
    monkeypatch.setattr(petdex, "research", lambda con, uid: {f"x{i}": 1 for i in range(48)})
    caps = state_of(con, pid).get("capsules", 0)
    pet.view(con, boss.id, boss, now=T0 + 4)
    assert state_of(con, pid)["capsules"] == caps + 5 and petdex.has(con, boss.id, "vaga")
    assert petranch.residents_view(con, boss.id, state_of(con, pid))["room"] == petranch.RESIDENTS
    assert petranch.view(con, boss.id, state_of(con, pid), None)["room"] == petranch.SLOTS + 1
    assert not petdex.has(con, boss.id, "amuleto")


def test_the_apothecary_sells_acai_by_level_inside_the_daily_three(settings, people):
    """O açaí no boticário (18/11/2026, o dono: "de forma controlada e só conforme for upando"): só do nível 6, um por dia
    (dois no 9), e dentro dos três energéticos do dia, com o guaraná: quem leva o açaí leva um guaraná a menos."""
    from cardline import petshop
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, **WELL, place="feira", coins=1_000_000, items={})
    with pytest.raises(ValueError, match="não está à venda"):  # o boticário no nível 1 não tem açaí
        pet.act(con, boss.id, "comprar", "acai", now=T0 + 1)
    with con:
        petgear.give(con, boss.id, "loja:boticario", 6)  # o nível 6
    acai = next(i for s in pet.market(con, boss.id, now=T0 + 2)["stalls"] if s["key"] == "boticario" for i in s["items"] if i["key"] == "acai")
    assert not acai["sold"] and acai["price"] == petshop.ACAI_PRICE
    pet.act(con, boss.id, "comprar", "acai", now=T0 + 2)
    with pytest.raises(pet.Limit, match="já vendeu o açaí de hoje"):  # um por dia no nível 6
        pet.act(con, boss.id, "comprar", "acai", now=T0 + 3)
    pet.act(con, boss.id, "comprar", "guarana", now=T0 + 3)
    pet.act(con, boss.id, "comprar", "guarana", now=T0 + 3)
    with pytest.raises(pet.Limit, match="só vende 3 energéticos"):  # o açaí tomou a vaga do terceiro guaraná
        pet.act(con, boss.id, "comprar", "guarana", now=T0 + 3)
    assert state_of(con, pid)["items"] == {"acai": 1, "guarana": 2}
    # no nível 9, dois por dia: no dia seguinte, dois açaís e um guaraná
    with con:
        petgear.give(con, boss.id, "loja:boticario", 3)
    day2 = T0 + 86_400
    pet.act(con, boss.id, "comprar", "acai", now=day2)
    pet.act(con, boss.id, "comprar", "acai", now=day2 + 1)
    with pytest.raises(pet.Limit, match="já vendeu o açaí de hoje"):
        pet.act(con, boss.id, "comprar", "acai", now=day2 + 2)
    assert state_of(con, pid)["items"]["acai"] == 3


def test_the_defense_never_resets_and_the_item_follows_the_pet_level(settings, people):
    """Sem temporada (19/11/2026, o dono: "os bichos já morrem, o jogador já vai resetar sozinho"): a defesa não zera
    nunca, e o item nasce até 5 × o nível do bichinho (o teto da vida dele)."""
    con, boss, *_ = people
    with con:
        con.execute("INSERT INTO pet_defense(user_id, place, level, best, since, state, updated_at) VALUES (?, 'pico', 500, 600, NULL, '{}', ?)",
                    (boss.id, T0))
    d = petdefense.load(con, boss.id, "pico", T0 + 400 * DAY)
    assert (d["level"], d["best"]) == (500, 600)
    record = petdefense.records(con, boss.id)["pico"]
    assert (record["level"], record["best"]) == (500, 600)
    assert [s["level"] for s in record["milestones"]] == [2000, 4000, 6000]
    assert not any(s["unlocked"] or s["claimed"] for s in record["milestones"])
    assert petgear.cap(20, T0 + 400 * DAY) == petgear.CAP_K * 20


def test_the_goals_of_the_day_the_week_and_the_life(settings, people, monkeypatch):
    """Os objetivos (19/11/2026, o dono: "precisamos de sistema de objetivo"): os de hoje pagam moedas, os da semana pagam
    pó (e os três, uma pedra), uma vez cada; os marcos da vida ficam marcados com a hora e somam cristais na despedida."""
    con, boss, *_ = people
    monkeypatch.setattr(petgoals, "picks", lambda user_id, now, travel=True: (["treino", "cuidado", "luta"], ["treino", "cuidado", "pipeline"]))
    pid = pet.hatch(con, boss.id, None, "Meta", now=T0)
    patch_state(con, pid, **WELL)
    row, state = row_of(con, pid), state_of(con, pid)
    coins = state["coins"]
    with con:
        for _ in range(3):
            petgoals.tick(con, row, state, "treino", T0)
        petgoals.tick(con, row, state, "treino", T0)  # o quarto não paga de novo
    assert state["coins"] == coins + petgoals.DAY_COINS
    view = petgoals.view(row, state, T0)
    assert [x["done"] for x in view["day"]] == [True, False, False] and view["day"][0]["n"] == 3
    # o dia seguinte zera o de hoje, e a semana continua contando
    po = petgear.mats(con, boss.id)["po"]
    with con:
        for _ in range(petgoals.WEEKLY["treino"][1] - 4):
            petgoals.tick(con, row, state, "treino", T0 + DAY)
    assert petgoals.view(row, state, T0 + DAY)["day"][0]["n"] == petgoals.DAILY["treino"][1]  # o de hoje, completo de novo
    assert petgear.mats(con, boss.id)["po"] == po + petgoals.WEEK_PO
    stones = petgear.mats(con, boss.id)["pedra"]
    with con:
        petgoals.tick(con, row, state, "cuidado", T0 + DAY, n=petgoals.WEEKLY["cuidado"][1])
        petgoals.tick(con, row, state, "pipeline", T0 + DAY, n=petgoals.WEEKLY["pipeline"][1])
    assert petgear.mats(con, boss.id)["pedra"] == stones + petgoals.WEEK_STONE  # os três da semana
    # os marcos da vida: o nível 50 sai quando ele chega lá, uma vez, com a hora; a fase adulta, no nível dela
    state["xp"] = pet.xp_for(50)
    with con:
        assert petgoals.check(con, row, state, T0 + 2 * DAY)
    assert set(state["goals"]["life"]) == {"nivel60"}
    state["xp"] = pet.STAGES[2][2]
    with con:
        assert petgoals.check(con, row, state, T0 + 2 * DAY)
        assert not petgoals.check(con, row, state, T0 + 3 * DAY)
    assert {"adulto", "nivel60"} <= set(state["goals"]["life"]) and state["goals"]["life"]["nivel60"] == T0 + 2 * DAY


def test_the_farewell_gives_the_next_one_a_memory_and_a_catch_up_by_the_life_it_had(settings, people):
    """A despedida (19/11/2026, o dono: "a morte deve fazer parte do jogo, até uma estratégia"): o próximo escolhe um
    talento do último que se foi (a lembrança), e a volta rápida vai até 70% do nível dele, ou 85% com todos os marcos."""
    con, boss, *_ = people
    old = pet.hatch(con, boss.id, None, "Mestre", now=T0)
    patch_state(con, old, xp=pet.xp_for(100), level=100, talents=["firme", "sangria", "firme", "letal"])
    pet.retire(con, boss.id, now=T0 + 1)
    heir = pet.hatch(con, boss.id, None, "Aprendiz", now=T0 + 2)
    st = state_of(con, heir)
    assert st["catchup"] == 70 and st["memory"] == {"from": "Mestre", "options": ["letal", "firme", "sangria"]}
    shown = pet.view(con, boss.id, boss, now=T0 + 2)["pet"]["memory"]
    assert shown["from"] == "Mestre" and [o["key"] for o in shown["options"]] == ["letal", "firme", "sangria"]
    with pytest.raises(ValueError, match="não está entre"):
        pet.act(con, boss.id, "lembranca", "eco", now=T0 + 3)
    out = pet.act(con, boss.id, "lembranca", "sangria", now=T0 + 3)
    st = state_of(con, heir)
    assert st["talents"] == ["sangria"] and st["memory"] is None and "Mestre" in out["text"]
    # com todos os marcos da vida, a volta rápida vai até 85% do nível dele
    pet.retire(con, boss.id, now=T0 + 4)
    with con:
        row = row_of(con, heir)
        gone = state_of(con, heir)
        gone["legacy"]["goals"] = len(petgoals.LIFE)
        gone["xp"] = pet.xp_for(100)
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(gone), heir))
    assert petlegacy.catchup_of(con, boss.id) == 85


def test_medicine_is_expensive_and_few_a_day_so_energy_keeps_costing_health(settings, people):
    """O comum tem cota própria. O forte e o tônico dividem estoque e preço entre eles."""
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Doente", now=T0)
    patch_state(con, pid, **WELL, place="feira", coins=100_000, items={}, xp=pet.xp_for(50), level=50)
    with con:
        petgear.give(con, boss.id, "loja:boticario", 5)
    price = pet.ITEMS["remedio"]["price"]
    strong = pet.ITEMS["remedio_forte"]["price"]
    tonic = pet.ITEMS["tonico"]["price"]
    assert price >= 10 * 45  # era 45
    pet.act(con, boss.id, "comprar", "remedio", now=T0 + 1)
    pet.act(con, boss.id, "comprar", "remedio_forte", now=T0 + 2)

    def stock(now):
        stall = next(s for s in pet.market(con, boss.id, now=now)["stalls"] if s["key"] == "boticario")
        return {i["key"]: i for i in stall["items"]}

    shown = stock(T0 + 3)
    assert shown["remedio"]["price"] == 2 * price and not shown["remedio"]["sold"]
    assert shown["tonico"]["price"] == 2 * tonic and not shown["tonico"]["sold"]
    pet.act(con, boss.id, "comprar", "remedio", now=T0 + 4)
    shown = stock(T0 + 5)
    assert shown["remedio"]["sold"] and not shown["tonico"]["sold"]
    with pytest.raises(pet.Limit, match=f"só vende {pet.MED_DAY} remédios comuns por dia. Amanhã tem mais. No nível 8"):
        pet.act(con, boss.id, "comprar", "remedio", now=T0 + 5)
    pet.act(con, boss.id, "comprar", "tonico", now=T0 + 6)
    with pytest.raises(pet.Limit, match="remédio forte e tônico"):
        pet.act(con, boss.id, "comprar", "remedio_forte", now=T0 + 7)
    assert state_of(con, pid)["coins"] == 100_000 - 3 * price - strong - 2 * tonic
    assert state_of(con, pid)["items"]["remedio"] == 2
    shown = stock(T0 + DAY)
    assert all(not shown[k]["sold"] and shown[k]["price"] == pet.ITEMS[k]["price"] for k in pet.MEDS)


def test_apothecary_level_8_sells_a_third_medicine_for_triple_the_second(settings, people):
    """No boticário 8, cada cota ganha uma terceira compra, pelo triplo da segunda (14/12/2026, o dono)."""
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Doente", now=T0)
    patch_state(con, pid, **WELL, place="feira", coins=100_000, items={}, xp=pet.xp_for(120), level=120)
    with con:
        petgear.give(con, boss.id, "loja:boticario", petshop.MED_EXTRA_LEVEL)
    price, strong, tonic = (pet.ITEMS[k]["price"] for k in ("remedio", "remedio_forte", "tonico"))

    def stock(now):
        stall = next(s for s in pet.market(con, boss.id, now=now)["stalls"] if s["key"] == "boticario")
        return {i["key"]: i for i in stall["items"]}

    for n in range(2):
        pet.act(con, boss.id, "comprar", "remedio", now=T0 + 1 + n)
    pet.act(con, boss.id, "comprar", "tonico", now=T0 + 3)
    pet.act(con, boss.id, "comprar", "remedio_forte", now=T0 + 4)
    shown = stock(T0 + 5)
    assert shown["remedio"]["price"] == 6 * price and not shown["remedio"]["sold"]
    assert shown["tonico"]["price"] == 6 * tonic and not shown["tonico"]["sold"]
    pet.act(con, boss.id, "comprar", "remedio", now=T0 + 6)
    pet.act(con, boss.id, "comprar", "tonico", now=T0 + 7)
    assert state_of(con, pid)["coins"] == 100_000 - 9 * price - tonic - 2 * strong - 6 * tonic
    shown = stock(T0 + 8)
    assert shown["remedio"]["sold"] and shown["tonico"]["sold"] and shown["remedio"]["price"] == 6 * price
    with pytest.raises(pet.Limit, match="só vende 3 remédios"):
        pet.act(con, boss.id, "comprar", "remedio", now=T0 + 9)
    assert "terceiro remédio" in petshop.next_cost("boticario", 7)["opens"]


def test_all_three_goals_of_the_day_pay_a_bonus(settings, people, monkeypatch):
    """Os três objetivos de hoje juntos pagam `DAY_BONUS` a mais (19/11/2026, o dono), uma vez."""
    con, boss, *_ = people
    monkeypatch.setattr(petgoals, "picks", lambda user_id, now, travel=True: (["treino", "cuidado", "luta"], []))
    pid = pet.hatch(con, boss.id, None, "Tudo", now=T0)
    row, state = row_of(con, pid), state_of(con, pid)
    coins = state["coins"]
    with con:
        petgoals.tick(con, row, state, "treino", T0, n=3)
        petgoals.tick(con, row, state, "cuidado", T0, n=4)
        assert state["coins"] == coins + 2 * petgoals.DAY_COINS
        petgoals.tick(con, row, state, "luta", T0, n=2)
        petgoals.tick(con, row, state, "luta", T0)
    assert state["coins"] == coins + 3 * petgoals.DAY_COINS + petgoals.DAY_BONUS



# --- a rodada da arena e as alianças que mudam (19/11/2026) ---------------------------------------------------------

def _adult(i: int, el: str = "mare", **extra) -> dict:
    st = pet._fresh(dict.fromkeys(pet.STATS, 120), T0, 7 + i) | WELL | {"xp": pet.xp_for(30)} | extra
    return petarena.fighter({"id": i + 1, "user_id": i + 1, "name": f"P{i}", "element": el, "seed": 7 + i}, st, [], T0)


def test_arena_alliances_come_from_personality_and_change_from_fight_to_fight(monkeypatch):
    """A aliança é sorteada a cada luta: o carinhoso se junta, o valente prefere sozinho, o filhote nunca, quem se aliou
    da última vez quase nunca repete, e quem desafiou e quem foi desafiado nunca ficam juntos."""
    real = pet.personality
    trait = {}
    monkeypatch.setattr(pet, "personality", lambda seed, state: {**real(seed, state), "carinhoso": 0.0, "valente": 0.0, **trait})
    a, b = _adult(0), _adult(1)
    plain = petarena.pact_chance(a, b)
    trait.update(carinhoso=1.0)
    assert petarena.pact_chance(a, b) > plain
    trait.update(carinhoso=0.0, valente=1.0)
    assert petarena.pact_chance(a, b) < plain
    trait.clear()
    assert petarena.pact_chance(_adult(0, xp=0), b) == 0  # o filhote luta sozinho
    assert petarena.pact_chance(_adult(0, pact=2), b) < petarena.pact_chance(a, b)  # a dupla da última luta
    assert petarena.pact_chance(_adult(0, rivals={"2": {"name": "?", "lost": 1, "won": 0}}), b) < petarena.pact_chance(a, b)
    # o sorteio: uma aliança por cabeça, sempre dois lados, e a aliança muda de luta para luta
    trait.update(carinhoso=1.0)
    four = [_adult(i) for i in range(4)]
    seen = set()
    for salt in range(40):
        side = petarena.pacts(four, salt)
        groups = petarena.allies(side)
        assert len(set(side)) >= 2 and side[0] != side[1]
        seen |= {tuple(g) for g in groups}
        assert petarena.pacts(four, salt) == side  # a mesma luta sai igual na reprise
    assert len(seen) >= 3
    assert len(set(petarena.pacts(four[:2], 3))) == 2  # dois na areia: nunca aliança


def test_arena_alliance_has_no_size_limit_and_grudge_against_the_champion_pulls_the_weak_together(monkeypatch):
    """A aliança não tem tamanho máximo (o dono, 24/11): quem perdeu mais do que ganhou do mesmo campeão se junta contra ele
    (o inimigo em comum), e a rede e a personalidade seguem decidindo, porque o rancor só sobe a chance da dupla."""
    real = pet.personality
    monkeypatch.setattr(pet, "personality", lambda seed, state: {**real(seed, state), "carinhoso": 1.0, "valente": 0.0})
    debt = {"1": {"name": "Campeão", "lost": 4, "won": 0}}
    champ = _adult(0)
    weak = [_adult(i, rivals=dict(debt)) for i in range(1, 6)]
    plain = [_adult(i) for i in range(1, 6)]
    assert petarena.common_foes(weak[0], weak[1], [champ, *weak]) > 0 == petarena.common_foes(plain[0], plain[1], [champ, *plain])
    foes = petarena.common_foes(weak[0], weak[1], [champ, *weak])
    assert petarena.pact_chance(weak[0], weak[1], foes) > petarena.pact_chance(plain[0], plain[1])
    bigger = set()
    for salt in range(60):
        side = petarena.pacts([champ, *weak], salt, None)
        assert len(set(side)) >= 2 and petarena.pacts([champ, *weak], salt, None) == side
        bigger |= {len(g) for g in petarena.allies(side)}
    assert max(bigger) >= 3  # mais de dois aliados na mesma areia
    # quem já se aliou na última luta (a lista de aliados guardada) quase nunca repete
    assert petarena.pact_chance(_adult(1, pact=[3, 4]), _adult(2)) <= petarena.pact_chance(_adult(1), _adult(2))
    assert petarena.pact_chance(_adult(1, pact=3), _adult(2)) <= petarena.pact_chance(_adult(1), _adult(2))


def test_arena_fight_goes_until_one_is_left_the_alliance_breaks_and_the_sand_closes():
    """Até sobrar um: quando só sobram aliados, a aliança se desfaz e eles se batem; no fim do tempo, a areia fecha."""
    weak = _adult(2, "folha", stats=dict.fromkeys(pet.STATS, 20))
    trio = [_adult(0), _adult(1, "brasa"), weak]
    winners, rp = petarena.brawl(trio, [0, 0, 2], T0, 4, last=True, hunt=False)
    assert len(rp["charge"]) == len(trio)
    assert all(any(key[0] == at and len(key) == 3 and key[1] < key[2] for key in rp["charge"][who])
               for at, who, *_ in rp["powers"])
    assert len(winners) == 1 and rp["breaks"] and rp["breaks"][0][1] == [0, 1]
    broke = rp["breaks"][0][0]
    assert any(s[0] >= broke and {s[1], s[2]} == {0, 1} for s in rp["shots"])  # os ex-aliados se batem
    assert not any(s[0] < broke and {s[1], s[2]} == {0, 1} for s in rp["shots"] if s[4] != 10)
    # dois que não batem: o tempo acaba, a areia aperta e machuca até sobrar um
    calm = [_adult(0), _adult(1)]
    for f in calm:
        f["passive"] = True
    winners, rp = petarena.brawl(calm, [0, 1], T0, 1, limit=10.0, last=True)
    assert len(winners) == 1 and rp["close"] == 10.0 and rp["time"] <= 10.0 + petarena.CLOSE + petarena.DT
    assert any(s[4] == 10 for s in rp["shots"]) and rp["downs"]
    half = petarena.FIELD[0] / 2
    assert all(abs(k[1] - half) <= petarena.CLOSE_MIN + .1 for track in rp["tracks"] for k in track if k[0] >= rp["time"] - .2)


def test_two_allies_split_before_the_arena_closes_and_stay_apart_after_respawn():
    weak = _adult(2, "folha", stats=dict.fromkeys(pet.STATS, 20))
    trio = [_adult(0), _adult(1, "brasa"), weak]
    side = [0, 0, 2]
    _, replay = petarena.brawl(trio, side, T0, 4, limit=60, last=True, hunt=False, respawn=10)
    broke, separated, apart = replay["breaks"][0]
    assert separated == [0, 1, 2] and len(set(apart[:2])) == 2 and broke < replay["close"]
    returned = next(t for t, i in replay["ups"] if i == 2)
    assert broke < returned
    exchanges = [t for t, a, b, *_ in replay["shots"] if {a, b} == {0, 1}]
    assert any(broke <= t < returned for t in exchanges)
    assert any(t >= returned for t in exchanges)
    assert side == [0, 0, 2]
    # O ex-aliado recebe ponto de time só nas quedas anteriores à separação.
    events = {"shots": [[1, 0, 2, 10, 0], [13, 0, 2, 10, 0]],
              "downs": [[1, 2], [13, 2]], "breaks": [[1.2, [0, 1]]]}
    acts = petarena.score(events, side, None)
    assert acts[0]["abate"] == 2 and acts[1]["time"] == 1


def _standing_sides(replay: dict, side: list[int], t: float) -> tuple[set[int], int]:
    """Os lados de quem está em pé no começo do passo `t`, refeitos pela reprise: a volta e a mudança de lado valem no
    começo do passo, a queda no fim (por isso a queda de `t` ainda não conta)."""
    sides, n = list(side), len(side)
    for at, who, *fresh in replay["breaks"]:
        if at <= t:
            for k, i in enumerate(who):
                sides[i] = fresh[0][k] if fresh else n + i
    down = set()
    for at, kind, i in sorted([(d, 0, i) for d, i in replay["downs"]] + [(u, 1, i) for u, i in replay["ups"]]):
        if at < t or (kind and at == t):
            (down.discard if kind else down.add)(i)
    return {sides[i] for i in range(n) if i not in down}, n - len(down)


def test_when_one_team_is_left_standing_the_teams_form_again():
    """01/12/2026, o dono: "não deveria ficar em nenhum momento todos do mesmo time vivos e nenhum de outro time, nesse
    momento acontece uma nova formulação de times". Três fortes contra três fracos, com volta: o time fraco cai inteiro e
    os fortes se refazem em times na hora, sem ficar um momento parados juntos."""
    strong = [_adult(i, "brasa", stats=dict.fromkeys(pet.STATS, 400)) for i in range(3)]
    weak = [_adult(i, "folha", stats=dict.fromkeys(pet.STATS, 10)) for i in range(3, 6)]
    side = [0, 0, 0, 3, 3, 3]
    _, replay = petarena.brawl(strong + weak, side, T0, 7, limit=60, last=True, hunt=False, respawn=10)
    regroups = [b for b in replay["breaks"] if b[0] < replay["close"]]
    assert regroups and all(sorted(b[1]) == list(range(6)) for b in regroups)
    for b in regroups:  # quem está em pé fica sempre em dois lados ou mais, e os lados novos não repetem os de antes
        assert not set(b[2]) & {0, 3}
    steps = sorted({d for d, _ in replay["downs"]} | {u for u, _ in replay["ups"]} | {b[0] for b in replay["breaks"]})
    for t in steps:
        if t + petarena.DT < replay["close"]:
            sides, up = _standing_sides(replay, side, round(t + petarena.DT, 1))
            assert up < 2 or len(sides) >= 2, (t, sides)
    # o placar segue o time novo: quem virou aliado de quem derrubou leva o ponto de time
    events = {"shots": [[5, 0, 1, 10, 0]], "downs": [[5, 1]], "breaks": [[1.0, [0, 1, 2], [9, 10, 9]]]}
    acts = petarena.score(events, [0, 0, 0], None)
    assert acts[2]["time"] == 1 and acts[0]["abate"] == 1


def test_the_arena_cycle_runs_by_itself_with_respawns_and_scores_the_day(settings, people, monkeypatch):
    """A arena contínua (23/11/2026, a sugestão #11 da caixa e a ideia do dono): quem está na Arena luta sozinho, num ciclo
    de `ROUND_EVERY`. Quem cai volta em `RESPAWN` segundos, inteiro, até a areia fechar; o último em pé leva o bônus, e o
    primeiro título do dia, o troféu. Cada ciclo começa com todos vivos e a vida cheia. As ações (o abate, a ajuda, o time,
    o último) somam no placar do dia, que vale pontos na liga até o teto, mais a presença. Ninguém perde nada, e o desafio
    do dia continua inteiro. Contas que não se veem não lutam juntas."""
    from cardline import petleague
    con, boss, friend, third = people
    ids = [pet.hatch(con, u.id, None, name, now=T0) for u, name in ((boss, "Gota"), (third, "Brasa"), (friend, "Folha"))]
    for pid in ids:
        patch_state(con, pid, **WELL, xp=pet.xp_for(30), stats={s: 120 for s in pet.STATS})
    assert pet.arena_round(con, T0 + 60) == []  # ninguém na arena
    pet.act(con, boss.id, "ir", "arena", now=T0 + 60)
    pet.act(con, friend.id, "ir", "arena", now=T0 + 60)  # privada: não se veem, não lutam juntas
    assert pet.arena_round(con, T0 + 120) == []
    before = {pid: state_of(con, pid) for pid in ids}
    out = pet.act(con, third.id, "ir", "arena", now=T0 + 180)  # o segundo chega: o ciclo sai na hora
    fight = pet.battle_json(con, out["round"], boss)
    assert [f["name"] for f in fight["fighters"]] == ["Gota", "Brasa"] and len(fight["winners"]) == 1 and fight["cycle"]
    assert not fight["scores"]  # a arena ao vivo: o placar sai quando o ciclo acaba
    assert pet.close_cycles(con, T0 + 180 + 60) == [] and pet.close_cycles(con, T0 + 180 + pet.ROUND_EVERY) == [out["round"]]
    fight = pet.battle_json(con, out["round"], boss)
    R = fight["replay"]
    assert R["time"] >= pet.ROUND_FIGHT - 1 or len({i for _, i in R["downs"]}) == 1  # a luta segue até a areia fechar
    assert all(t <= pet.ROUND_FIGHT for t, _ in R["ups"]) and all(any(u[1] == i and u[0] > d for u in R["ups"])
                                                                   for d, i in R["downs"] if d + pet.RESPAWN < pet.ROUND_FIGHT - 1)
    with pytest.raises(LookupError):
        pet.battle_json(con, out["round"], friend)
    champ, loser = ids[fight["winners"][0]], ids[1 - fight["winners"][0]]
    # o último em pé de um ciclo ganha a alegria e a linha no diário; o troféu agora é do campeão do dia (24/11/2026)
    assert state_of(con, champ)["trophies"] == before[champ]["trophies"] and state_of(con, champ)["arena"]["champ"]
    lost = state_of(con, loser)
    assert lost["health"] == pytest.approx(before[loser]["health"], abs=1)  # quem perde não perde nada
    assert "último em pé na arena" in diary(con, champ, "battle")[-1]
    scores = fight["scores"]
    assert scores[str(row_of(con, champ)["user_id"])]["ultimo"] == 1 and all(c["pontos"] >= 0 for c in scores.values())
    # o ciclo grava a ficha de quem lutou e o ritmo, para medir quem ganha (scripts/bichinho_arena_dia.py): ficam no banco
    # mesmo quando a reprise sai
    log = json.loads(con.execute("SELECT log FROM pet_battles WHERE id = ?", (out["round"],)).fetchone()[0])
    assert sorted(s["pet"] for s in log["sheets"]) == sorted(f["pet"] for f in fight["fighters"]) and all({"level", "element", "stats", "gear", "side", "hp", "dps"} <= set(s) for s in log["sheets"])
    assert log["pace"]["downs"] == len(R["downs"]) and (log["pace"]["life"] is None) == (not R["downs"])
    # o próximo ciclo: só depois do intervalo, e o segundo título do dia não dá troféu de novo
    assert pet.arena_round(con, T0 + 180 + 60) == []
    again = pet.arena_round(con, T0 + 180 + pet.ROUND_EVERY + 60)
    assert len(again) == 1
    assert pet.close_cycles(con, T0 + 180 + 2 * pet.ROUND_EVERY + 60) == again  # o segundo fecha no fim dele
    day = petleague.bounds(T0)
    tally = pet.arena_tally(con, *day)
    assert tally[boss.id]["ciclos"] == 2 and tally[boss.id]["pontos"] == sum(
        json.loads(r["log"])["scores"][str(boss.id)].get("pontos", 0) for r in con.execute("SELECT log FROM pet_battles WHERE json_extract(log, '$.cycle') = 1"))
    # a liga: a hora lutada e o placar (cada ciclo até o teto) pagam por fora do teto do dia; o dia cheio conta até 5
    monkeypatch.setattr(pet, "ARENA_PER_POINT", 1)
    monkeypatch.setattr(pet, "ARENA_HOUR", 1)
    paid = sum(min(pet.ARENA_CYCLE_CAP, json.loads(r["log"])["scores"][str(boss.id)].get("pontos", 0))
               for r in con.execute("SELECT log FROM pet_battles WHERE json_extract(log, '$.cycle') = 1"))
    assert tally[boss.id]["pagos"] == paid
    pts = petleague.points(con, *day)
    assert pts[boss.id]["arena"] == 2 + paid and pts[boss.id]["arena_full"] == min(pet.ARENA_LEAGUE_MAX, 2 + paid)
    assert pts[boss.id]["points"] == 2 + paid and pts[boss.id]["losses"] == 0 and pts[boss.id]["held"] == 0
    got = petleague.prize(0, 40, 5)  # 40 pontos da Arena passam do teto de 15, pagam um pouco mais, e o dia cheio só conta 5
    assert got["coins"] == 40 * pet.ARENA_PAY["coins"] and got["po"] == 60 and not got["full"]
    assert petleague.prize(15, 3, 0) == {"coins": 15 * 20 + 90, "po": 15 + 4, "full": True}
    assert petleague.prize(10, 40, 5)["full"] and petleague.prize(30, 0, 0)["po"] == petleague.CAP
    view = pet.view(con, boss.id, boss, now=T0 + 180 + pet.ROUND_EVERY + 120)
    assert view["pet"]["battles_left"] == pet.BATTLES_DAY and view["pet"]["arena_round"]["battle"] == again[0]
    board = view["pet"]["arena_board"]
    assert board["mine"]["ciclos"] == 2 and board["fighter"]["name"] == "Gota"
    assert [[p["name"] for p in r["pets"]] for r in board["table"]] in ([["Gota"], ["Brasa"]], [["Brasa"], ["Gota"]])
    # a conta soma os pontos; os números são de cada bichinho: o morador que entra no lugar do ativo tem a linha dele
    rid = _resident(con, boss.id, ids[0], "Rio", "mare", T0 + 180 + 2 * pet.ROUND_EVERY)
    pet.act(con, boss.id, "ir", "rancho", now=T0 + 180 + 2 * pet.ROUND_EVERY)
    pet.arena_post(con, boss.id, "ir", rid, T0 + 180 + 2 * pet.ROUND_EVERY)
    assert pet.arena_round(con, T0 + 180 + 3 * pet.ROUND_EVERY)
    pet.close_cycles(con, T0 + 180 + 4 * pet.ROUND_EVERY)
    mine = pet.arena_tally(con, *day)[boss.id]
    assert {p["name"]: p["ciclos"] for p in mine["pets"]} == {"Gota": 2, "Rio": 1} and mine["ciclos"] == 3
    assert mine["pontos"] == sum(p["pontos"] for p in mine["pets"]) and mine["abate"] == sum(p["abate"] for p in mine["pets"])
    # o ciclo de antes de 24/11 só guardou o nome: junta no mesmo bichinho, sem uma linha repetida
    with con:
        con.execute("UPDATE pet_battles SET log = json_remove(log, '$.pets') WHERE id = (SELECT MIN(id) FROM pet_battles WHERE json_extract(log, '$.cycle') = 1)")
    assert {p["name"]: p["ciclos"] for p in pet.arena_tally(con, *day)[boss.id]["pets"]} == {"Gota": 2, "Rio": 1}


def _cycles(con, at, scores, n=1):
    """Ciclos da Arena feitos à mão (`scores`: os pontos de cada conta), `n` vezes, em `at`."""
    users = sorted(scores)
    log = {"cycle": 1, "round": 1, "users": users, "scores": {str(u): {"pontos": p} for u, p in scores.items()},
           "who": {str(u): f"P{u}" for u in users}, "pets": {str(u): 1000 + u for u in users}}
    with con:
        con.executemany("INSERT INTO pet_battles(at, a_pet, b_pet, a_user, b_user, winner, log) VALUES (?, 0, 0, ?, ?, 'r', ?)",
                        [(pet._iso(at + i), users[0], users[-1], json.dumps(log)) for i in range(n)])


def test_the_arena_champion_of_the_day_takes_the_trophy_and_a_faster_defense(settings, people):
    """O campeão da Arena (24/11/2026, o dono: "quem acumulou mais ponto no dia precisa levar algum prêmio diferencial"): o
    1º do placar entre quem lutou junto, com `ARENA_PRESENCE` ciclos, leva o troféu da conta no acerto da liga, e no dia
    seguinte a defesa dele e a de quem defende junto anda mais depressa. Quem perde o 1º lugar à noite recebe um aviso."""
    from cardline import petleague
    con, boss, friend, third = people
    day = petleague.bounds(T0)
    _cycles(con, day[0] + 10 * HOUR, {boss.id: 40, third.id: 10}, pet.ARENA_PRESENCE - 1)
    assert pet.arena_champions(con, *day) == {}  # ninguém com a presença ainda
    _cycles(con, day[0] + 11 * HOUR, {boss.id: 40, third.id: 10})
    assert pet.arena_champions(con, *day) == {boss.id: {"pontos": 40 * pet.ARENA_PRESENCE, "beat": [third.id], "group": sorted([boss.id, third.id])}}
    # o pagamento: a hora lutada e o placar com o teto de cada ciclo (40 vira 30)
    pay = pet.arena_points(con, *day)
    assert pay[boss.id]["pay"] == pet.ARENA_PRESENCE // pet.ARENA_HOUR + pet.ARENA_CYCLE_CAP * pet.ARENA_PRESENCE // pet.ARENA_PER_POINT
    # no dia seguinte: o troféu vale para o campeão e para quem defende junto, não para os outros
    nxt = day[1] + 9 * HOUR
    assert pet.arena_holders(con, nxt) == {boss.id} and pet.arena_holders(con, T0) == set()
    mine = pet.hatch(con, boss.id, None, "Gota", now=T0)
    theirs = pet.hatch(con, third.id, None, "Brasa", now=T0)
    for pid, u in ((mine, boss), (theirs, third)):
        patch_state(con, pid, **WELL, xp=pet.xp_for(30))
        pet.act(con, u.id, "ir", "praca", now=day[0] + 12 * HOUR)
    together = petdefense.team(con, row_of(con, theirs), state_of(con, theirs), day[0] + 13 * HOUR)  # de dia: acordados
    assert [f["user"] for f in together] == [third.id, boss.id]  # Gota defende junto com Brasa
    assert petdefense.round_time(con, together[:1], nxt) == petdefense.LEVEL_TIME
    assert petdefense.round_time(con, together, nxt) == petdefense.LEVEL_TIME * petdefense.TROPHY_ROUND
    assert petdefense.round_time(con, together, day[0] + 13 * HOUR) == petdefense.LEVEL_TIME  # o troféu é do dia seguinte
    # onde o troféu está (25/11/2026, o dono: "no mapa saber que o campeão está no vulcão"): o lugar mostra o bichinho do
    # campeão, e no time da defesa ele vem marcado, para a cena pôr a aura nele
    places = {x["key"]: x for x in pet.view(con, third.id, third, now=nxt)["pet"]["places"]}
    assert places["praca"]["trophy"] == ["Gota"] and places["vulcao"]["trophy"] == []
    team = petdefense.view(con, third, nxt)["defense"]["team"]
    assert {t["name"]: t["trophy"] for t in team} == {"Brasa": False, "Gota": True}
    con.execute("DELETE FROM notifications WHERE user_id = ?", (third.id,))  # olhar rodou a defesa, que avisa do item: não é do troféu
    # o acerto da liga entrega o troféu da conta, com a linha no diário; o bichinho ativo mostra
    row, st = row_of(con, mine), state_of(con, mine)
    with con:
        assert petleague.settle(con, row, st, nxt)
    assert pet.arena_trophies(con, boss.id) == 1 and "campeã da Arena" in diary(con, mine, "battle")[-1]
    # a taça fica na Arena, brilhando como o lendário, e o sino avisa (25/11/2026: "nem sei o que ganhei, não vi")
    from cardline import petchest
    assert petchest.pending(con, boss.id)["arena"]["prizes"] == [{"tier": "lendario", "cup": True}]
    assert "a taça e o prêmio da liga estão na Arena" in con.execute("SELECT text FROM notifications WHERE user_id = ?", (boss.id,)).fetchone()[0]
    (cup,) = petchest.open_place(con, boss.id, "arena", nxt)
    assert cup["trophies"][0]["pontos"] == 40 * pet.ARENA_PRESENCE and len(cup["trophies"][0]["beat"]) == 1
    assert pet._card(con, row_of(con, mine), state_of(con, mine), nxt, {})["arena"] == {"trophies": 1, "holder": True}
    assert pet.arena_trophies(con, third.id) == 0
    # o aviso: quem era o 1º e foi passado, depois das 18 h, uma vez por dia
    users = [boss.id, third.id]
    noon, night = day[1] + 12 * HOUR, day[1] + 19 * HOUR
    _cycles(con, noon, {boss.id: 5, third.id: 20}, 2)
    before = pet._arena_leader(con, users, noon)
    _cycles(con, noon + 60, {boss.id: 50, third.id: 0}, 2)
    with con:
        pet._arena_warn(con, users, before, noon)  # de dia, sem aviso
    assert not con.execute("SELECT 1 FROM notifications WHERE user_id = ?", (third.id,)).fetchone()
    with con:
        pet._arena_warn(con, users, before, night)
        pet._arena_warn(con, users, before, night + 60)
    sent = [r["text"] for r in con.execute("SELECT text FROM notifications WHERE user_id = ?", (third.id,))]
    assert len(sent) == 1 and sent[0].startswith("@dono passou você no placar da Arena: faltam 70 pontos")


def test_who_released_a_combo_together_gets_the_assist_even_without_a_hit_of_its_own():
    """O combo fica no nome de quem soltou primeiro: se ele derruba, o abate é desse, e quem soltou junto leva a ajuda."""
    side = [0, 0, 1, 1]  # 0 e 1 juntos; 2 cai; 3 está na aliança de quem cai
    replay = {"shots": [[5.0, 0, 2, 40.0, 5]], "downs": [[5.0, 2]], "combos": [[5.0, [0, 1], 0.0, 0.0, "x", 0, 40, [2]]]}
    acts = petarena.score(replay, side, None)
    assert acts[0]["abate"] == 1 and acts[1]["ajuda"] == 1 and acts[1]["time"] == 1
    assert acts[3]["ajuda"] == 0 and acts[2]["ajuda"] == 0
    old = petarena.score({"shots": replay["shots"], "downs": replay["downs"]}, side, None)  # a reprise sem combos ainda conta
    assert old[0]["abate"] == 1 and old[1]["ajuda"] == 0


def test_old_cycles_lose_the_replay_keep_the_score_and_go_after_a_week(settings, people):
    """O ciclo sai a cada poucos minutos: só os dois mais novos guardam a reprise (o placar fica, para a liga), e os de mais
    de `ROUND_KEEP` saem do banco. O que a rede aprende por ciclo é pequeno, para a arena não reescrever a personalidade."""
    con, boss, friend, third = people
    ids = [pet.hatch(con, u.id, None, name, now=T0) for u, name in ((boss, "Gota"), (third, "Brasa"))]
    for pid in ids:
        patch_state(con, pid, **WELL, xp=pet.xp_for(30), stats={s: 120 for s in pet.STATS})
    pet.act(con, boss.id, "ir", "arena", now=T0 + 60)
    first = pet.act(con, third.id, "ir", "arena", now=T0 + 120)["round"]
    t, made = T0 + 120, [first]
    for _ in range(3):
        t += pet.ROUND_EVERY + 30
        made += pet.arena_round(con, t)
    assert len(made) == 4
    assert pet.close_cycles(con, t + pet.ROUND_EVERY) == made[-1:]  # o último fecha no fim dele (a arena ao vivo)
    pet.battle_json(con, first, boss)  # o primeiro do dia (o do troféu) guarda a reprise
    kept = {r["id"] for r in con.execute("SELECT id FROM pet_battles WHERE json_extract(log, '$.replay') IS NOT NULL AND json_extract(log, '$.paid') IS NOT 1")}
    # A primeira vitória de cada lutador tem reprise guardada e fica fora desta lista.
    common = [m for m in made if not json.loads(con.execute("SELECT log FROM pet_battles WHERE id = ?", (m,)).fetchone()["log"]).get("paid")]
    assert common and kept <= set(common[-pet.ROUND_REPLAYS:]) and common[-1] in kept
    gone = [m for m in common if m not in kept]
    for m in gone:
        with pytest.raises(LookupError, match="já saiu"):
            pet.battle_json(con, m, boss)
    assert all(json.loads(r["log"]).get("scores") for r in con.execute("SELECT log FROM pet_battles"))
    with con:  # os ciclos de antes ficam velhos (mais de `ROUND_KEEP`)
        for m in made:
            con.execute("UPDATE pet_battles SET at = ? WHERE id = ?", (pet._iso(t - pet.ROUND_KEEP - HOUR), m))
    last = pet.arena_round(con, t + pet.ROUND_EVERY + 30)
    assert {r["id"] for r in con.execute("SELECT id FROM pet_battles")} == set(last) and last[0] > max(made)
    assert pet.ROUND_LEARN <= .05


def test_a_resident_fights_in_the_arena_with_his_items_and_leaves_the_job(settings, people, monkeypatch):
    """O morador na Arena (23/11/2026, a sugestão #11 da caixa): ele vai com os itens que veste, o ofício para enquanto ele
    está lá, e o ativo continua defendendo. Um lutador por conta: com o morador lá, o ativo não entra na conta dele, e o ativo
    que vai à Arena traz o morador de volta. Na Arena, o morador não viaja."""
    monkeypatch.setattr(pet, "personality", lambda seed, state: dict.fromkeys(pet.PERSONAS, 0.0))
    con, boss, friend, third = people
    main = pet.hatch(con, boss.id, None, "Chefe", now=T0)
    patch_state(con, main, **WELL, xp=pet.xp_for(40), level=40, items={"biscoito": 20})
    res = _resident(con, boss.id, main, "Lutador", "brasa", T0 + 1, seed=3)
    patch_state(con, res, stats=dict.fromkeys(pet.STATS, 120), health=100.0)
    item = petgear.make(random.Random(5), 30)
    item.update(rarity="raro", element=None, kind="luvas")
    iid = petgear.add(con, boss.id, item, "teste", T0)
    pet.act(con, boss.id, "vestir", f"{iid}@{res}", now=T0 + 2)
    rival = pet.hatch(con, third.id, None, "Rival", now=T0)
    patch_state(con, rival, **WELL, xp=pet.xp_for(30), stats={s: 120 for s in pet.STATS})
    pet.act(con, third.id, "ir", "arena", now=T0 + 3)
    # a ficha de relance do ativo e de cada morador (a escolha do lutador, 23/11/2026)
    sheets = pet.view(con, boss.id, boss, now=T0 + 5)["pet"]["arena_board"]["sheets"]
    assert set(sheets) == {str(main), str(res)}
    s = sheets[str(res)]
    assert s["hp"] > 0 and s["dps"] >= s["dmg"] * s["rate"] > 0 and s["every"] >= 1 and len(s["top"]) == 2
    out = pet.act(con, boss.id, "arena_morador", f"ir:{res}", now=T0 + 10)
    assert "Arena" in out["text"] and out.get("round")
    fight = pet.battle_json(con, out["round"], boss)
    snaps = json.loads(con.execute("SELECT log FROM pet_battles WHERE id = ?", (out["round"],)).fetchone()["log"])["fighters"]
    assert next(f for f in snaps if f["name"] == "Lutador")["gear"] and state_of(con, main)["place"] != "arena"
    assert any(f["name"] == "Lutador" for f in fight["fighters"])
    # o placar do dia mostra quem lutou (o morador), não o ativo da conta (o dono, 23/11/2026), quando o ciclo fecha
    assert pet.close_cycles(con, T0 + 10 + pet.ROUND_EVERY) == [out["round"]]
    board = pet.view(con, boss.id, boss, now=T0 + 11 + pet.ROUND_EVERY)["pet"]["arena_board"]
    assert [p["name"] for p in next(x for x in board["table"] if x["me"])["pets"]] == ["Lutador"] and board["fighter"]["name"] == "Lutador"
    with pytest.raises(ValueError, match="Arena"):
        pet.act(con, boss.id, "expedicao", f"trilha:{res}", now=T0 + 20)
    job_at = state_of(con, res)["job"]["at"]
    pet.view(con, boss.id, boss, now=T0 + 6 * HOUR)  # o ofício não conta o tempo na Arena
    assert state_of(con, res)["job"]["at"] == job_at and state_of(con, res)["arena_post"]
    # o ativo vai à Arena: o morador volta, e o ofício conta de novo dali
    pet.act(con, boss.id, "ir", "arena", now=T0 + 6 * HOUR + 10)
    assert not state_of(con, res).get("arena_post") and state_of(con, res)["job"]["at"] >= T0 + 6 * HOUR
    with pytest.raises(ValueError, match="um lutador por conta"):
        pet.act(con, boss.id, "arena_morador", f"ir:{res}", now=T0 + 6 * HOUR + 20)


def test_the_capsule_machine_counts_for_the_goals_of_the_day_the_week_and_the_life(settings, people, monkeypatch):
    """Girar a máquina (23/11/2026): a grátis e a paga contam igual. O dia paga na primeira volta, a semana na quinta
    (5 giros, 30 de pó), e a vida marca o marco "girar" no giro LIFE_SPINS (250)."""
    from cardline import petranch
    con, boss, *_ = people
    monkeypatch.setattr(petranch, "roll", lambda rng, have: "cama")
    monkeypatch.setattr(petgoals, "picks", lambda user_id, now, travel=True: (["girar"], ["girar"]))
    mine = pet.hatch(con, boss.id, None, "Giro", now=T0)
    patch_state(con, mine, **WELL, capsules=1, coins=petranch.PRICE * 4)
    coins, po = state_of(con, mine)["coins"], petgear.mats(con, boss.id).get("po", 0)
    pet.act(con, boss.id, "rancho", "capsula", now=T0 + 10)  # a grátis conta
    assert state_of(con, mine)["coins"] == coins + petgoals.DAY_COINS  # a primeira volta já paga o do dia
    for i in range(4):
        pet.act(con, boss.id, "rancho", "girar", now=T0 + 20 + i)  # a paga também conta
    assert petgear.mats(con, boss.id).get("po", 0) == po + petgoals.WEEK_PO
    assert state_of(con, mine)["goals"]["n_week"]["girar"] == 5


def test_the_life_milestone_girar_replaces_the_seis_and_the_old_mark_no_longer_counts(settings, people, monkeypatch):
    """O marco "seis" saiu (ele lia a roupa, que é da conta, não do bichinho). Quem já tinha o "seis" marcado não o
    conta mais; o "girar" marca no giro LIFE_SPINS da vida e vale cristais como os outros."""
    from cardline import petranch
    con, boss, *_ = people
    monkeypatch.setattr(petranch, "roll", lambda rng, have: "cama")
    mine = pet.hatch(con, boss.id, None, "Vida", now=T0)
    st = state_of(con, mine)
    st.update(capsules=petgoals.LIFE_SPINS, goals={"life": {"seis": T0}})
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), mine))
    assert petgoals.life_count(state_of(con, mine)) == 0  # o "seis" antigo não conta
    for i in range(petgoals.LIFE_SPINS):
        pet.act(con, boss.id, "rancho", "capsula", now=T0 + 10 + i)
    row, state = row_of(con, mine), state_of(con, mine)
    petgoals.check(con, row, state, T0 + 100)
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state), mine))
    state = state_of(con, mine)
    assert "girar" in state["goals"]["life"] and petgoals.life_count(state) == 1
    view = petgoals.view(row_of(con, mine), state, T0 + 100)
    assert view["life_done"] == 1 and [m["key"] for m in view["life"]] == list(petgoals.LIFE)


def test_the_spin_joins_the_draws_only_from_its_day_and_week(monkeypatch):
    """O giro entra no sorteio do dia a partir de 24/11 e no da semana a partir da 49ª: antes, o sorteio é o de sempre
    (um objetivo novo não muda o que já está na lista de quem joga no meio do dia)."""
    from datetime import datetime
    assert not any("girar" in REAL_PICKS(uid, datetime(2026, 11, 23, 12).timestamp(), True)[0] for uid in range(1, 60))
    assert not any("girar" in REAL_PICKS(uid, datetime(2026, 11, 23, 12).timestamp())[1] for uid in range(1, 60))
    assert any("girar" in REAL_PICKS(uid, datetime(2026, 11, 24 + d, 12).timestamp(), True)[0] for uid in range(1, 60) for d in range(3))
    assert any("girar" in REAL_PICKS(uid, datetime(2026, 11, 30, 12).timestamp())[1] for uid in range(1, 60))


def test_the_life_milestones_with_a_count_show_the_way_until_done(settings, people, monkeypatch):
    """Os marcos com quantidade mostram o caminho enquanto não saem ("Vencer 50 lutas na arena (ainda não, 15/50)"),
    e os sem quantidade ou já alcançados ficam com o texto de sempre."""
    st = {"xp": 0, "wins": 15, "dead": None, "born": 0, "goals": {}}
    g = {"n_life": {"treino": 40, "girar": 21}, "life": {}}
    assert petgoals._life_label("vitorias", "Vencer 50 lutas na arena", g, st, 0) == "Vencer 50 lutas na arena (ainda não, 15/50)"
    assert petgoals._life_label("girar", "Girar a máquina no rancho 250 vezes", g, st, 0) == "Girar a máquina no rancho 250 vezes (ainda não, 21/250)"
    assert petgoals._life_label("abismo", "Descobrir o Abismo", g, st, 0) == "Descobrir o Abismo"  # sem quantidade
    g["life"]["vitorias"] = 1
    assert petgoals._life_label("vitorias", "Vencer 50 lutas na arena", g, st, 0) == "Vencer 50 lutas na arena"  # já saiu


# --- o bolso é da conta (23/11/2026, a sugestão #16 da caixa) -----------------------------------------

def _pocket(con, pet_id):
    st = state_of(con, pet_id)
    return st["coins"], {k: n for k, n in st["items"].items() if n}


def test_the_pocket_follows_the_account_when_the_pet_swaps_with_the_reserve(settings, people):
    """A comida e as moedas são da conta: quem sai da reserva recebe o bolso de quem foi para ela, e o novo da reserva
    nasce sem o kit do começo (só o primeiro bichinho da conta o ganha)."""
    con, boss, friend, _ = people
    first = pet.hatch(con, boss.id, None, "Primeiro", now=T0)
    patch_state(con, first, coins=500, items={"mel": 7, "biscoito": 3})
    run = done_run(settings, con, boss.id, [("ruby_1", 1.0), ("ruby_2", 2.0), ("ruby_3", 25.0)])
    second = pet.derive(con, boss.id, run, None, "Segundo", now=T0 + 10)
    assert second["reserve"] and _pocket(con, second["pet"]) == (0, {})  # o novo, na reserva, não ganha o kit de novo
    assert _pocket(con, first) == (500, {"mel": 7, "biscoito": 3})
    pet.swap(con, boss.id, second["pet"], now=T0 + 20)
    assert _pocket(con, second["pet"]) == (500, {"mel": 7, "biscoito": 3})  # o bolso foi com o ativo
    assert _pocket(con, first) == (0, {})
    pet.swap(con, boss.id, first, now=T0 + 30)
    assert _pocket(con, first) == (500, {"mel": 7, "biscoito": 3}) and _pocket(con, second["pet"]) == (0, {})


def test_the_pocket_survives_the_death_and_the_retirement(settings, people):
    """O bichinho morre (ou se aposenta) e não leva o esforço: o próximo ovo recebe o bolso da conta."""
    con, boss, *_ = people
    first = pet.hatch(con, boss.id, None, "Velho", now=T0)
    patch_state(con, first, coins=900, items={"fruta": 4})
    pet.retire(con, boss.id, now=T0 + HOUR)
    assert _pocket(con, first) == (0, {})
    assert con.execute("SELECT coins FROM pet_purse WHERE user_id = ?", (boss.id,)).fetchone()[0] == 900
    run = done_run(settings, con, boss.id, [("ruby_1", 1.0), ("ruby_2", 2.0), ("ruby_3", 25.0)])
    nxt = pet.derive(con, boss.id, run, None, "Novo", now=T0 + 2 * HOUR)
    assert not nxt["reserve"] and _pocket(con, nxt["pet"]) == (900, {"fruta": 4})
    assert con.execute("SELECT COUNT(*) FROM pet_purse WHERE user_id = ?", (boss.id,)).fetchone()[0] == 0


def test_the_pocket_migration_adds_every_pet_of_the_account_once(tmp_path):
    """Migração 61: as moedas e as comidas de todos os bichinhos da conta (reserva e salão) se somam no ativo, uma vez;
    sem ativo, vão para o bolso da conta."""
    path = tmp_path / "old.db"
    con = db.connect(path)
    a = auth.upsert_user(con, "a@teste.dev", "A")
    b = auth.upsert_user(con, "b@teste.dev", "B")

    def add(uid, name, coins, items, retired=None, stash=None):
        st = pet._fresh({s: 10 for s in pet.STATS}, T0, 1)
        st.update(coins=coins, items=items)
        con.execute("INSERT INTO pets(user_id, name, element, seed, born_at, state, updated_at, retired_at, stash) VALUES (?, ?, 'neutro', 1, ?, ?, ?, ?, ?)",
                    (uid, name, pet._iso(T0), json.dumps(st), pet._iso(T0), retired, stash))
        return con.execute("SELECT last_insert_rowid()").fetchone()[0]

    with con:
        live = add(a.id, "Ativo", 100, {"mel": 1})
        res = add(a.id, "Reserva", 50, {"mel": 2, "fruta": 3}, stash=pet._iso(T0))
        gone = add(a.id, "Salão", 7, {}, retired=pet._iso(T0))
        dead = add(b.id, "Morto", 40, {"alga": 5}, retired=pet._iso(T0))
    con.execute("DROP TABLE pet_purse")
    con.execute("PRAGMA user_version = 60")
    con.commit()
    con.close()
    con = db.connect(path)
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
    assert _pocket(con, live) == (157, {"mel": 3, "fruta": 3})
    assert _pocket(con, res) == (0, {}) and _pocket(con, gone) == (0, {})
    row = con.execute("SELECT coins, items FROM pet_purse WHERE user_id = ?", (b.id,)).fetchone()
    assert row["coins"] == 40 and json.loads(row["items"]) == {"alga": 5} and _pocket(con, dead) == (0, {})


def _flow(con, user_id, res) -> dict:
    return {r["src"]: (r["gain"], r["spend"]) for r in
            con.execute("SELECT src, SUM(gain) gain, SUM(spend) spend FROM pet_flow WHERE user_id = ? AND res = ? GROUP BY src", (user_id, res))}


def test_the_flow_says_where_each_item_came_from_and_where_it_went(settings, people):
    """A origem do item (24/11/2026): a defesa diz se foi o chefão, a subida ou o muro, e o desmanche paga na origem do
    item, para saber de onde vêm as moedas e o pó que sobram."""
    con, boss, friend, _ = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, coins=0)
    assert [petgear.origin(x) for x in ("defesa:vulcao:30:chefao", "defesa:vulcao:31:subida", "defesa:vulcao:30:muro", "defesa:vulcao:30",
                                        "covil:golem:2", "pipeline:12", "ferreiro:aposta", "ferreiro", None)] == \
        ["chefao", "subida", "muro", "defesa", "covil", "pipeline", "aposta", "ferreiro", "outro"]
    before = _flow(con, boss.id, "itens")
    with con:
        ids = [petgear.add(con, boss.id, petgear.make(random.Random(n), 50 + n) | {"rarity": "comum"}, src, T0)
               for n, src in enumerate(("defesa:vulcao:30:chefao", "defesa:vulcao:30:muro", "defesa:vulcao:30:muro"))]
    now = _flow(con, boss.id, "itens")
    assert now["chefao"][0] - before.get("chefao", (0, 0))[0] == 1 and now["muro"][0] - before.get("muro", (0, 0))[0] == 2
    pet.act(con, boss.id, "desmontar", f"{ids[0]},{ids[1]}", now=T0 + 1)
    out = _flow(con, boss.id, "itens")
    assert out["desmanche:chefao"] == (0, 1) and out["desmanche:muro"] == (0, 1)
    coins = _flow(con, boss.id, "moedas")
    assert coins["desmanche:chefao"][0] > 0 and coins["desmanche:muro"][0] > 0 and "desmanche" not in coins


def test_a_full_chest_scraps_by_itself_and_pays_coins_and_dust_like_the_manual_scrap(settings, people, monkeypatch):
    """O baú cheio (24/11/2026, a sugestão #19): o desmanche automático paga as moedas e o pó, como o manual. O comum ou
    incomum novo é desmontado na hora; o raro ou melhor desmonta o pior comum fora de uso e entra. Sem o estado, só o pó."""
    con, boss, friend, _ = people
    pet.hatch(con, boss.id, None, "Gota", now=T0)
    monkeypatch.setattr(petgear, "CHEST", 3)
    with con:
        con.execute("DELETE FROM pet_gear WHERE user_id = ?", (boss.id,))
        for n in range(3):
            petgear.add(con, boss.id, petgear.make(random.Random(n), 40) | {"rarity": "comum"}, "teste", T0)
        assert petgear.chest(con, boss.id) == 3
        state = {"coins": 0}
        common = petgear.make(random.Random(9), 900) | {"rarity": "comum"}
        assert petgear.add(con, boss.id, common, "defesa:vulcao:30:muro", T0, state) is None  # não entrou: virou moedas e pó
        assert state["coins"] == petgear.scrap_value(common) > 0
        assert len(petgear.items(con, boss.id)) == 3
        po = petgear.mats(con, boss.id).get("po", 0)
        rare = petgear.make(random.Random(8), 900) | {"rarity": "raro"}
        spare_value = min(petgear.scrap_value(i) for i in petgear.items(con, boss.id))
        assert petgear.add(con, boss.id, rare, "defesa:vulcao:30:chefao", T0, state)  # entrou, no lugar do pior comum
        assert state["coins"] == petgear.scrap_value(common) + spare_value and petgear.mats(con, boss.id)["po"] > po
        before = petgear.mats(con, boss.id)["po"]
        assert petgear.add(con, boss.id, common, "defesa:vulcao:30:muro", T0) is None  # sem estado, só o pó
        assert petgear.mats(con, boss.id)["po"] == before + petgear.scrap_po(common) and state["coins"] == petgear.scrap_value(common) + spare_value
    assert _flow(con, boss.id, "moedas")["desmanche:muro"][0] == petgear.scrap_value(common)


def test_the_economy_logs_what_comes_in_and_goes_out(settings, people):
    """Os três ponteiros (23/11/2026): cada moeda, pó e cristal que entra ou sai fica somado por dia, conta e origem."""
    con, boss, friend, _ = people
    pet_id = pet.hatch(con, boss.id, done_run(settings, con, boss.id, RUBY), "Conta", now=T0)
    assert _flow(con, boss.id, "moedas") == {"inicio": (pet.START_COINS, 0)}  # o kit do primeiro bichinho da conta é uma torneira
    # o que a conta guarda: a entrada e a saída com a origem; o gasto que falta não se anota
    petgear.give(con, boss.id, "po", 50, "covil")
    assert petgear.take(con, boss.id, "po", 20, "refino") and not petgear.take(con, boss.id, "po", 999, "elevar")
    petgear.give(con, boss.id, "cristal", 3)
    petgear.give(con, boss.id, "pedra", 1, "covil")  # a pedra também (desde 09/12/2026, os materiais guardados entram no fluxo)
    petgear.give(con, boss.id, "pity", 1, "covil")  # o contador não é recurso
    assert _flow(con, boss.id, "po") == {"covil": (50, 0), "refino": (0, 20)}
    assert _flow(con, boss.id, "cristal") == {"outro": (3, 0)} and _flow(con, boss.id, "pedra") == {"covil": (1, 0)}
    assert not _flow(con, boss.id, "pity")
    # as moedas do bichinho: a compra na feira sai pelo ralo do que se comprou
    patch_state(con, pet_id, **WELL)
    patch_state(con, pet_id, place="feira", coins=10_000, items={})
    pet.act(con, boss.id, "comprar", "guarana", now=T0 + 2)
    assert _flow(con, boss.id, "moedas")["feira_energia"] == (0, 10_000 - state_of(con, pet_id)["coins"])
    assert not _flow(con, friend.id, "moedas")


def test_the_economy_log_migrates(settings):
    path = settings.db_path
    con = db.connect(path)
    con.execute("DROP TABLE pet_flow")
    con.execute("PRAGMA user_version = 61")
    con.commit()
    con.close()
    con = db.connect(path)
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
    assert con.execute("SELECT COUNT(*) FROM pet_flow").fetchone()[0] == 0


def test_the_twelve_relics_wake_the_queen_who_changes_heads_and_pays_the_legend(settings, people, monkeypatch):
    """A Rainha das Doze (23/11/2026, ideia do dono): as doze relíquias de chefão com todas as estrelas são o preço dela (desde
    14/12/2026, a oferenda na Reunião; aqui, a linha que a sessão do painel grava, com dono). Ela é o chefão chamado, por três horas, em três formas pela vida; nos primeiros 20 minutos de cada forma é imune ao elemento
    dela. Quem chamou leva o lendário, a chance da relíquia lendária, os fragmentos dela, os cristais e o ovo lendário; quem
    ajudou, os fragmentos e uma chance menor da relíquia."""
    from cardline import petlair
    con, boss, friend, _ = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    fid = pet.hatch(con, friend.id, None, "Brasa", now=T0)
    patch_state(con, pid, **WELL)
    pet.act(con, boss.id, "ir", "vulcao", now=T0)
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)
    keys = sorted(petgear.SET_BOSS)
    with con:
        for k, key in enumerate(keys[:-1]):
            con.execute("INSERT INTO pet_gear(user_id, kind, shape, rarity, level, seed, found_at, source, effect, refine) VALUES (?, 'reliquia', 0, 'lendario', 650, ?, ?, 'covil', ?, 5)",
                        (boss.id, k, pet._iso(T0), key))
    assert len(petlair.queen_relics(con, boss.id)) == 11  # falta uma
    with con:
        con.execute("INSERT INTO pet_gear(user_id, kind, shape, rarity, level, seed, found_at, source, effect, refine) VALUES (?, 'reliquia', 0, 'lendario', 650, 99, ?, 'covil', ?, 4)",
                    (boss.id, pet._iso(T0), keys[-1]))
    assert len(petlair.queen_relics(con, boss.id)) == 11  # com quatro estrelas não conta
    with con:
        con.execute("UPDATE pet_gear SET refine = 5 WHERE user_id = ?", (boss.id,))
    assert petlair.view(con, boss.id, "vulcao", T0 + 15)["queen"]["ready"] == 12
    with con:  # a linha da Rainha com dono (a da sessão "rainha" do painel; o chamado avulso de quem joga saiu em 14/12/2026)
        con.execute("DELETE FROM pet_gear WHERE user_id = ? AND kind = 'reliquia'", (boss.id,))
        con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, owner, tier, t0, t1, phase_n, phase_at) VALUES (-1, 'vulcao', ?, ?, ?, ?, ?, 0, ?, ?, 1, ?)",
                    (petlair.queen_hp(), petlair.queen_hp(), pet._iso(T0 + 20), pet._iso(T0 + 20 + petlair.QUEEN_STAY), boss.id, T0 + 20, T0 + 20 + petlair.QUEEN_STAY, T0 + 20))
        con.execute("INSERT INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos) VALUES (-1, ?, ?, 0, 0)", (boss.id, pid))
    # os primeiros 20 minutos da forma são imunes ao elemento dela; depois, a mesma forma sem a imunidade
    first, later = petdefense.called_at(con, "vulcao", T0 + 30), petdefense.called_at(con, "vulcao", T0 + 20 + petdefense.QUEEN_IMMUNE + 5)
    assert first["queen"] and first["immune"] == first["element"] and later["as"] == first["as"] and later["immune"] is None
    ev = petdefense.event_for(con, "vulcao", T0 + 30)
    assert ev["immune"] == first["immune"]
    shown = petdefense.boss_view(con, T0 + 30, boss.id, place="vulcao")
    assert shown["label"] == "Rainha das Doze" and shown["queen"]["as"] == first["as"] and shown["called"]["mine"]
    heads = shown["queen"]["heads"]  # as três cabeças do chamado, para o desenho: a da fase 1 é a que está na frente
    assert len(set(heads)) == 3 and heads[0] == shown["key"] and all(petdefense.BOSSES[petdefense.queen_form(first["slot"], n + 1)]["key"] == k for n, k in enumerate(heads))
    hp0 = petdefense.boss_life(con, first)["hp"]
    # um terço da vida a menos: a fase seguinte, com outra forma e a imunidade de novo
    with con:
        boss_hit(con, row_of(con, fid), "vulcao", hp0 * .4, 1, T0 + 2000)
    second = petdefense.called_at(con, "vulcao", T0 + 2010)
    assert second["queen_phase"] == 2 and second["as"] != first["as"] and second["immune"] == second["form_element"]
    assert petdefense.called_at(con, "vulcao", T0 + 2000 + petdefense.QUEEN_IMMUNE + 5)["immune"] is None
    monkeypatch.setattr(petlair, "QUEEN_RELIC", 1.0)
    monkeypatch.setattr(petlair, "QUEEN_HELP_RELIC", 1.0)
    with con:
        boss_hit(con, row_of(con, pid), "vulcao", 1e110, 1, T0 + 2020)
    assert petdefense.boss_life(con, first)["done"] is not None
    later_at = T0 + 2020 + petdefense.BOSS_SETTLE + 10
    pet.view(con, boss.id, boss, now=later_at)
    pet.view(con, friend.id, friend, now=later_at)
    relic = con.execute("SELECT * FROM pet_gear WHERE user_id = ? AND kind = 'reliquia'", (boss.id,)).fetchone()
    assert relic["effect"] in petgear.LEGEND_RELICS
    mats = petgear.mats(con, boss.id)
    assert mats["frag:rainha"] == petlair.QUEEN_FRAGS and mats["cristal"] >= petlair.QUEEN_CRYSTALS
    assert con.execute("SELECT 1 FROM pet_gear WHERE user_id = ? AND kind != 'reliquia' AND rarity = 'lendario' AND source = 'rainha'", (boss.id,)).fetchone()
    egg = con.execute("SELECT id FROM pet_eggs WHERE user_id = ? AND origin = 'rainha'", (boss.id,)).fetchone()
    # o ovo dela se mostra lendário desde o baú (11/12/2026, o dono: "se o ovo for lendário não tem distinção alguma"): na
    # chocadeira, no brilho do baú e na ficha, com o desenho dele
    [known] = [e for e in pet.eggs(con, boss.id) if e["id"] == egg["id"]]
    assert known["rarity"] == "lendario" and known["floor"] == "lendario" and known["legend"] == 1.0
    queen_chest = next(b for here in petchest.pending(con, boss.id).values() for b in here["bosses"] if b["kind"] == "covil")
    assert queen_chest["tier"] == "lendario"
    opened = [ch for place in petchest.pending(con, boss.id) for ch in petchest.open_place(con, boss.id, place, later_at + 1) if ch.get("queen")]
    assert opened[0]["eggs"][0]["rarity"] == "lendario" and opened[0]["eggs"][0]["egg"]["frames"] and not opened[0]["eggs"][0]["hatched"]
    assert pet.open_egg(con, boss.id, egg["id"], None)["rarity"] == "lendario"  # o ovo dela é sempre lendário, aberto na chocadeira
    assert 0 < petgear.mats(con, friend.id).get("frag:rainha", 0) <= petlair.QUEEN_FRAGS  # quem ajudou: os fragmentos dela, pela parte
    gain = {(r["user_id"], r["src"]): r["gain"] for r in con.execute("SELECT user_id, src, SUM(gain) gain FROM pet_flow WHERE res = 'po' GROUP BY user_id, src")}
    assert gain[(boss.id, "rainha")] >= petlair.QUEEN_PO and gain[(friend.id, "rainha:ajuda")] > 0  # o pó de quem chamou e o de quem ajudou
    assert con.execute("SELECT 1 FROM pet_gear WHERE user_id = ? AND kind = 'reliquia'", (friend.id,)).fetchone()  # e a chance da relíquia
    # a lendária sobe de estrela com os fragmentos da Rainha das Doze
    with con:
        petgear.give(con, boss.id, "frag:rainha", petgear.STAR_FRAG)
    assert "2 estrelas" in petlair.star(con, boss.id, relic["id"])


def test_the_queen_relic_comes_on_the_third_win_without_it_and_the_dust_follows_the_grade(settings, people, monkeypatch):
    """A garantia da relíquia da Rainha (09/12/2026, o dono: os prêmios "condizentes" com o que ela custa): sem sorte, a
    terceira vitória sem a relíquia lendária a traz, uma que a conta ainda não tem, e o contador recomeça. O pó de quem chama
    segue o melhor grau dela no covil, e o de quem ajuda tem piso e cresce com a parte."""
    from cardline import petlair
    con, boss, _, _ = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    monkeypatch.setattr(petlair, "QUEEN_RELIC", 0.0)
    legend = lambda: con.execute("SELECT effect FROM pet_gear WHERE user_id = ? AND kind = 'reliquia'", (boss.id,)).fetchall()  # noqa: E731
    with con:
        con.execute("INSERT INTO pet_gear(user_id, kind, shape, rarity, level, seed, found_at, source, effect, refine)"
                    " VALUES (?, 'reliquia', 0, 'lendario', 1, 1, ?, 'rainha', ?, 1)", (boss.id, petgear._iso(T0), petgear.LEGEND_RELICS[0]))
    for n in range(petlair.QUEEN_PITY):
        with con:
            petlair.settle_queen(con, row_of(con, pid), st := state_of(con, pid), "vulcao", 1.0, T0 + n)
            pet._save(con, row_of(con, pid), st, T0 + n)
        assert len(legend()) == (1 if n < petlair.QUEEN_PITY - 1 else 2)
    assert legend()[1]["effect"] != petgear.LEGEND_RELICS[0]  # a garantida é uma que ela não tinha
    assert "pity:rainha" not in petgear.mats(con, boss.id)
    low = petlair.queen_po(con, boss.id)
    with con:
        con.execute("INSERT INTO pet_lairs(user_id, boss, best) VALUES (?, 'dragao', 200)", (boss.id,))
    assert low == petlair.QUEEN_PO and petlair.queen_po(con, boss.id) == petlair.QUEEN_PO_CALLS * petlair.po(200) > low
    assert 0 < petlair.help_po(100, 0) < petlair.help_po(100, .5) < petlair.help_po(200, .5)
    assert petlair.tier_at(100) == 1 and petlair.level(petlair.tier_at(petlair.level(57))) == petlair.level(57)


def test_the_queen_phases_migrate(settings):
    con = db.connect(settings.db_path)
    con.execute("ALTER TABLE pet_bosses DROP COLUMN phase_n")
    con.execute("ALTER TABLE pet_bosses DROP COLUMN phase_at")
    con.execute("PRAGMA user_version = 63")
    con.commit()
    con.close()
    con = db.connect(settings.db_path)
    assert {"phase_n", "phase_at"} <= {r[1] for r in con.execute("PRAGMA table_info(pet_bosses)")}


def test_the_lair_call_migrates_and_keeps_the_level_each_account_had_won(settings, people):
    """O covil vira o chamado (23/11/2026): o pet_bosses ganha a conta, o grau e a hora, e os graus vencidos mudam de número
    pelo nível que cada um já tinha vencido (o X de antes, o nível 650, vira o II novo; abaixo do 600, nada)."""
    con, boss, friend, _ = people
    with con:
        con.execute("INSERT INTO pet_lairs(user_id, boss, best, week, won, day, tries) VALUES (?, 'reigosma', 10, '2026-47', '[10]', NULL, 0)", (boss.id,))
        con.execute("INSERT INTO pet_lairs(user_id, boss, best, week, won, day, tries) VALUES (?, 'reigosma', 6, '2026-47', '[6]', NULL, 0)", (friend.id,))
    con.execute("ALTER TABLE pet_bosses DROP COLUMN owner")
    con.execute("ALTER TABLE pet_bosses DROP COLUMN tier")
    con.execute("ALTER TABLE pet_bosses DROP COLUMN t0")
    con.execute("ALTER TABLE pet_bosses DROP COLUMN t1")
    con.execute("PRAGMA user_version = 62")
    con.commit()
    con.close()
    con = db.connect(settings.db_path)
    assert {"owner", "tier", "t0", "t1"} <= {r[1] for r in con.execute("PRAGMA table_info(pet_bosses)")}
    best = dict(con.execute("SELECT user_id, best FROM pet_lairs").fetchall())
    assert best == {boss.id: 6, friend.id: 0}  # e o II de 50 em 50 vira o VI de 10 em 10 (08/12/2026), no mesmo nível
    assert con.execute("SELECT won FROM pet_lairs WHERE user_id = ?", (boss.id,)).fetchone()[0] == "[]"  # a semana recomeça nos graus novos


def test_the_farewell_from_the_reserve_pays_what_it_lived_and_the_preview_matches(settings, people):
    """A sugestão #10 da caixa (23/11/2026): um verbo só para o salão, e quem sai da reserva deixa cristais pelo que viveu.
    O ovo do nível 1 deixa o mesmo de antes (só do raro para cima); o morador que subiu deixa mais. A prévia que a página
    mostra é a mesma conta que a despedida grava, e quem sai da reserva não conta para a volta rápida."""
    con, boss, *_ = people
    active = pet.hatch(con, boss.id, None, "Ativo", now=T0)
    patch_state(con, active, xp=pet.xp_for(40), level=40)
    eggs = {}
    for name, rarity, level in (("Ovo", "comum", 1), ("Raro", "raro", 1), ("Velho", "raro", 36)):
        with con:
            cur = con.execute("INSERT INTO pets(user_id, name, game, run_id, element, seed, born_at, state, updated_at, place, stash) SELECT user_id, ?, game, run_id, element, seed + ?, born_at, state, updated_at, place, ? FROM pets WHERE id = ?",
                              (name, len(eggs) + 1, pet._iso(T0), active))
        eggs[name] = cur.lastrowid
        patch_state(con, eggs[name], rarity=rarity, xp=pet.xp_for(level) if level > 1 else 0, level=level)
    shown = {r["name"]: r["leaves"] for r in pet.reserve(con, boss.id)}
    assert shown["Ovo"] == 0 and shown["Raro"] == petlegacy.RELEASE["raro"]  # o ovo novo: o mesmo de antes
    assert shown["Velho"] > shown["Raro"]  # o morador que viveu deixa mais
    life = {r["name"]: r["life"] for r in pet.reserve(con, boss.id)}["Velho"]  # os marcos de cada um, para o painel
    assert len(life) == len(petgoals.LIFE) and next(m for m in life if m["key"] == "nivel60")["label"].endswith("(ainda não, 36/50)")
    before = petgear.mats(con, boss.id).get("cristal", 0)
    got = sum(pet.release(con, boss.id, eggs[n], now=T0 + 1) for n in ("Ovo", "Raro", "Velho"))
    assert got == sum(shown.values()) and petgear.mats(con, boss.id).get("cristal", 0) == before + got
    assert petlegacy.last_gone(con, boss.id) is None and petlegacy.lineage(con, boss.id) == 0  # a vida que conta é a do ativo
    # o salão do painel Bichinhos: os ovos do nível 1 viram uma conta, e o morador que viveu fica na lista
    view = pet.view(con, boss.id, boss, now=T0 + 2)
    assert [h["name"] for h in view["hall"]] == ["Velho"] and view["hall"][0]["released"] and view["hall_eggs"] == 2 and view["hall_total"] == 3
    # a prévia do ativo é o que a despedida grava
    preview = pet.view(con, boss.id, boss, now=T0 + 2)["pet"]["farewell"]
    have = petgear.mats(con, boss.id).get("cristal", 0)
    pet.retire(con, boss.id, now=T0 + 2)
    assert petgear.mats(con, boss.id)["cristal"] - have == preview["crystals"] and petlegacy.lineage(con, boss.id) == preview["lineage"]
    assert petlegacy.catchup_of(con, boss.id) == preview["catchup"]


def test_the_life_marks_count_for_who_never_was_active(settings, people):
    """O dono (23/11/2026): o marco de nível que o morador alcança subindo no rancho conta, e a despedida de quem nunca foi
    o ativo também paga os marcos. Os dias de vida ficam parados na reserva."""
    con, boss, *_ = people
    active = pet.hatch(con, boss.id, None, "Ativo", now=T0)
    patch_state(con, active, xp=pet.xp_for(150), level=150)
    with con:
        cur = con.execute("INSERT INTO pets(user_id, name, game, run_id, element, seed, born_at, state, updated_at, place, stash) SELECT user_id, 'Morador', game, run_id, element, seed + 1, born_at, state, updated_at, place, ? FROM pets WHERE id = ?",
                          (pet._iso(T0), active))
    res = cur.lastrowid
    patch_state(con, res, xp=pet.xp_for(120), level=120, rarity="comum", goals={}, frozen_at=T0 + DAY, born=T0)
    shown = next(r for r in pet.reserve(con, boss.id) if r["id"] == res)
    marks = {m["key"] for m in shown["life"] if m["done"]}
    assert {"adulto", "nivel60"} <= marks and "dias" not in marks  # o nível conta; a idade, parada, não
    assert shown["leaves_marks"] == petgoals.LIFE_CRYSTALS * shown["leaves_goals"] and shown["leaves_goals"] >= 2
    have = petgear.mats(con, boss.id).get("cristal", 0)
    got = pet.release(con, boss.id, res, now=T0 + 40 * DAY)
    assert got == shown["leaves"] and petgear.mats(con, boss.id)["cristal"] == have + got
    assert state_of(con, res)["legacy"]["goals"] == shown["leaves_goals"]


def test_the_talent_text_says_what_the_level_yields_and_the_build_sheet_matches_the_coach(settings, people, sem_v2):
    """A sugestão #3 da caixa: o texto de cada talento diz o que o nível dele rende (o II rende menos que o I), e a Ficha mostra
    os números da build antes de lutar, da mesma conta da rodada com o treinador."""
    con, boss, friend, third = people
    one, two, three = (petpower.rank_effect("certeiro", n) for n in (1, 2, 3))
    assert one["total"] == "+10 pontos de crítico" and one["gain"] is None
    assert two["total"] == "+16 pontos de crítico" and two["gain"] == "+6 pontos de crítico"
    assert three["total"] == "+20 pontos de crítico" and three["gain"] == "+4 pontos de crítico"
    assert petpower.rank_effect("foco", 3)["gain"] == "nada a mais"  # o poder só anda em golpes inteiros
    pid = pet.hatch(con, boss.id, None, "Ficha", now=T0)
    patch_state(con, pid, **WELL, talents=["certeiro", "certeiro"], stats={"vida": 140, "forca": 220, "inteligencia": 160, "destreza": 180, "velocidade": 150, "defesa": 100})
    mine = pet.view(con, boss.id, boss, now=T0 + 60)["pet"]
    learned = {t["key"]: t for t in mine["talents"]["learned"]}
    assert learned["certeiro"]["rank"] == 2 and learned["certeiro"]["effect"]["total"] == "+12 pontos de crítico"
    atk, guard = pet.spar(con, boss.id, "ataque", now=T0 + 60)["sheet"], pet.spar(con, boss.id, "defesa", now=T0 + 60)["sheet"]
    assert all(mine["build"]["ataque"][k] == v for k, v in atk.items()) and all(mine["build"]["defesa"][k] == v for k, v in guard.items())
    assert pet.view(con, boss.id, friend, now=T0 + 60)["pet"]["build"] is None  # só o dono vê a build


def test_the_crit_above_fifty_costs_more_by_band_instead_of_a_hard_cap(settings, people):
    """O crítico do golpe (pedido do dono, 23/11/2026): até 50% vale um por um; acima, cada ponto efetivo custa mais bruto
    (10 até 60%, 30 até 70%...). 300% de bruto dão 65%, e 100% é praticamente impossível."""
    assert petpower.crit(.3) == pytest.approx(.3) and petpower.crit(.5) == pytest.approx(.5)
    assert petpower.crit(1.5) == pytest.approx(.6) and petpower.crit(3.0) == pytest.approx(.65)
    assert petpower.crit(100.0) == pytest.approx(1.0) and petpower.crit(20.0) < .95
    assert all(petpower.crit(x) < petpower.crit(x + .1) for x in (.4, .9, 2.0, 6.0))  # sempre rende um pouco
    assert petpower.crit_cost(.3) == 1 and petpower.crit_cost(1.0) == 10 and petpower.crit_cost(3.0) == 30
    con, boss, friend, third = people
    pid = pet.hatch(con, boss.id, None, "Mira", now=T0)
    patch_state(con, pid, **WELL, talents=["certeiro"] * 3, stats={"vida": 140, "forca": 220, "inteligencia": 160, "destreza": 2000, "velocidade": 150, "defesa": 100})
    atk = pet.view(con, boss.id, boss, now=T0 + 60)["pet"]["build"]["ataque"]
    assert atk["raw_crit"] > .5 and .5 < atk["crit"] < atk["raw_crit"] and atk["crit"] == pytest.approx(petpower.crit(atk["raw_crit"]), abs=.001)
    assert atk["crit_cost"] >= 10


def test_the_slow_around_him_bends_past_fifty_instead_of_stopping(settings, people):
    """A lentidão em volta, na defesa (a sugestão #53, 10/12/2026): passa dos 50% pelas faixas do crítico, em vez de parar no
    teto que 4 de 9 bichinhos de nível 30+ já tinham alcançado. Até 50% fica igual, e o monstrinho parado é praticamente
    impossível."""
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Casco", now=T0)
    base = {"vida": 300, "forca": 200, "inteligencia": 200, "destreza": 200, "velocidade": 200, "defesa": 300}
    patch_state(con, pid, **WELL, stats=base)
    row, state = row_of(con, pid), state_of(con, pid)
    assert petpower.slow(.3) == pytest.approx(.3) and petpower.slow(.5) == pytest.approx(.5)
    assert .5 < petpower.slow(1.5) < petpower.slow(3.0) < .7 and petpower.slow(20.0) < .95
    assert petpower.crit(3.0) == petpower.slow(3.0)  # a mesma forma do crítico
    low = petdefense.fighter(row, state | {"stats": base | {"defesa": 400}}, None, T0, True, "praca")["slow"]
    high = petdefense.fighter(row, state | {"stats": base | {"defesa": 4000}}, None, T0, True, "praca")["slow"]
    higher = petdefense.fighter(row, state | {"stats": base | {"defesa": 8000}}, None, T0, True, "praca")["slow"]
    assert low < .5 < high < higher < .95


def test_each_point_of_defense_is_worth_the_same_as_the_last(settings, people):
    """A defesa fora da vida (a sugestão #53, 10/12/2026): ela já segura o golpe, e somando também na vida cada ponto valia
    mais que o anterior. Na arena (e nos chefões, que usam o lutador dela) e na sobrevivência da defesa, a defesa segura mais e
    não muda a vida; a vida segue somando."""
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Casca", now=T0)
    base = {"vida": 300, "forca": 200, "inteligencia": 200, "destreza": 200, "velocidade": 200, "defesa": 300}
    patch_state(con, pid, **WELL, stats=base)
    row, state = row_of(con, pid), state_of(con, pid)
    wall, tougher = state | {"stats": base | {"defesa": 3000}}, state | {"stats": base | {"vida": 600}}
    arena = lambda st: petarena.fighter(row, st, None, T0)  # noqa: E731
    surv = lambda st: petdefense.fighter(row, st, None, T0, True, "bosque")  # noqa: E731
    assert arena(wall)["hp_max"] == arena(state)["hp_max"] < arena(tougher)["hp_max"]
    assert arena(wall)["armor"] > arena(state)["armor"]  # a defesa segura mais o golpe
    assert surv(wall)["hp"] == surv(state)["hp"] < surv(tougher)["hp"]


def test_the_defense_fills_the_crate_of_the_place_and_opening_only_shows(settings, people, monkeypatch):
    """Os baús do lugar (24/11/2026, pedido do dono): o que a defesa rende vai para o bolso na hora, como sempre, e também
    para o caixote do lugar, que junta tudo até a pessoa abrir. Abrir só mostra o que entrou e tira o caixote do chão."""
    from cardline import petchest
    con, boss, *_ = people
    monkeypatch.setattr(petdefense, "BOOST_DROP", 1.0)
    pet_id = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    patch_state(con, pet_id, **WELL)
    pet.act(con, boss.id, "ir", "praca", now=T0)
    coins = state_of(con, pet_id)["coins"]
    out = petdefense.view(con, boss, T0 + HOUR)["defense"]
    view = pet.view(con, boss.id, boss, now=T0 + HOUR)
    crate = view["chests"]["praca"]["defense"]
    assert crate["fill"] == 0 and view["chests"]["praca"]["bosses"] == []
    assert state_of(con, pet_id)["coins"] > coins  # o prêmio já está no bolso antes de abrir
    got = petchest.open_place(con, boss.id, "praca", T0 + HOUR)
    assert len(got) == 1 and got[0]["kind"] == "defesa"
    assert got[0]["from"] == 1 and got[0]["to"] == out["best"] and got[0]["levels"] == out["best"] and got[0]["best0"] == 0
    assert got[0]["row"][0] == {"icon": "moeda", "n": got[0]["row"][0]["n"], "label": "moedas"} and got[0]["row"][0]["n"] > 0
    assert any(r.get("food") == "guarana" for r in got[0]["row"])
    # aberto, sai do chão; a defesa que continua enche um caixote novo, a partir do nível em que parou
    assert "praca" not in pet.view(con, boss.id, boss, now=T0 + HOUR)["chests"]
    assert petchest.open_place(con, boss.id, "praca", T0 + HOUR) == []
    petdefense.view(con, boss, T0 + 2 * HOUR)
    again = petchest.open_place(con, boss.id, "praca", T0 + 2 * HOUR)
    assert not again or again[0].get("from", out["best"] + 1) == out["best"] + 1
    # o caixote enche pelo número de níveis, e brilha pelo melhor equipamento que tem dentro
    assert petchest._fill({"levels": 9}) == 0 and petchest._fill({"levels": 10}) == 1 and petchest._fill({"levels": 40}) == 2
    with con:
        item = petgear.make(random.Random(1), 50, 1, None, None, None) | {"rarity": "epico"}
        gid = petgear.add(con, boss.id, item, "teste", T0)
        petchest.defense(con, boss.id, "vulcao", T0, level=50, best=40, coins=3, gear=[gid])
    assert pet.view(con, boss.id, boss, now=T0 + 2 * HOUR)["chests"]["vulcao"]["defense"]["tier"] == "epico"
    shown = petchest.open_place(con, boss.id, "vulcao", T0 + 2 * HOUR)[0]
    assert shown["bosses"] == [50] and shown["gear"][0]["id"] == gid
    # o aberto some do banco depois de uma semana
    petchest.open_place(con, boss.id, "praca", T0 + 2 * HOUR + petchest.KEEP + 10)
    assert not con.execute("SELECT 1 FROM pet_chests WHERE user_id = ? AND opened IS NOT NULL", (boss.id,)).fetchone()


def test_each_boss_that_falls_leaves_its_own_chest_with_the_story(settings, people, monkeypatch):
    """Cada chefão que cai deixa uma arca no lugar, com a parte do dano, a posição e o espólio; o do covil leva o grau, e a
    relíquia faz a arca brilhar como o lendário. Quem ajudou no chamado de outra conta também ganha a arca dele."""
    from cardline import petchest, petlair
    con, boss_user, friend, third = people
    mine = pet.hatch(con, boss_user.id, None, "Fogo", now=T0)
    theirs = pet.hatch(con, third.id, None, "Raio", now=T0)
    fixed = {"slot": 7, "place": "praca", "start": T0, "end": T0 + 3 * HOUR, **petdefense.BOSSES["praca"]}
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: fixed if T0 <= ts < T0 + 3 * HOUR else None)
    # Um evento aberto antes da escala comum ainda paga na unidade antiga.
    con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at) VALUES (?, ?, 1000, 1000, ?, ?)",
                (fixed["slot"], fixed["place"], petdefense._iso(fixed["start"]), petdefense._iso(fixed["end"])))
    with con:
        boss_hit(con, row_of(con, mine), "praca", 700.0, 4, T0 + 60)
        boss_hit(con, row_of(con, theirs), "praca", 300.0, 3, T0 + 120)
    settled = T0 + 120 + petdefense.BOSS_SETTLE + 1
    patch_state(con, mine, **WELL, at=settled)
    view = pet.view(con, boss_user.id, boss_user, now=settled)
    assert view["chests"]["praca"]["bosses"] == [{"kind": "chefao", "tier": "raro"}]  # o visual novo do chefão brilha como o raro
    arca = petchest.open_place(con, boss_user.id, "praca", settled)[0]
    assert arca["kind"] == "chefao" and arca["share"] == 0.7 and arca["place_rank"] == 1 and arca["of"] == 2 and arca["combos"] == 4
    assert {"icon": "moeda", "n": 60 + round(240 * .7), "label": "moedas"} in arca["row"] and arca["looks"]
    # o chamado no covil: a arca de quem chamou, com o grau e a relíquia; e a de quem ajudou
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)
    monkeypatch.setattr(petlair, "RELIC_CHANCE", (0,) + (1.0,) * 10)
    for key in ("NEW_PART", "REPEAT_PART", "COST_PART"):  # o grau paga inteiro: o item e a relíquia saem sempre
        monkeypatch.setattr(petlair, key, 1.0)
    pid = mine
    fid = pet.hatch(con, friend.id, None, "Brasa", now=T0)
    patch_state(con, pid, **WELL, stats=dict.fromkeys(pet.STATS, 400), items=dict(LAIR_FOOD))
    pet.act(con, boss_user.id, "ir", "praca", now=T0 + 3 * HOUR)
    t = T0 + 4 * HOUR
    petlair.summon(con, boss_user, "praca", 1, t)
    with con:
        boss_hit(con, row_of(con, fid), "praca", 1.0, 1, t + 100)
        boss_hit(con, row_of(con, pid), "praca", 1e40, 3, t + 200)
    later = t + 200 + petdefense.BOSS_SETTLE + 10
    assert pet.view(con, boss_user.id, boss_user, now=later)["chests"]["praca"]["bosses"] == [{"kind": "covil", "tier": "lendario"}]
    pet.view(con, friend.id, friend, now=later)
    called = next(c for c in petchest.open_place(con, boss_user.id, "praca", later) if c["kind"] == "covil")
    assert called["grade"] == 1 and called["place_rank"] == 1 and any(g["kind"] == "reliquia" for g in called["gear"])
    helped = next(c for c in petchest.open_place(con, friend.id, "praca", later) if c["kind"] == "covil")
    assert helped["kind"] == "covil" and helped["helper"] and helped["row"][0]["icon"] == "frag"


def test_the_loot_marks_the_item_that_beats_what_the_pet_wears(settings, people):
    """A seta do espólio (25/11/2026, pedido do dono): o item que passa o nível do que o bichinho ativo veste no mesmo
    lugar ganha a seta, indiferente da raridade; o de nível igual ou menor não, e o lugar vazio conta como melhora."""
    from cardline import petchest
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    worn = petgear.worn(con, pet_id)[0]  # o presente, já vestido (comum, nível 1)
    empty_kind = next(k for k in petgear.KINDS if k != worn["kind"])
    rng = random.Random(5)
    with con:
        up = petgear.add(con, boss.id, petgear.make(rng, 900) | {"kind": worn["kind"], "rarity": "comum"}, "teste", T0)
        same = petgear.add(con, boss.id, petgear.make(rng, worn["level"]) | {"kind": worn["kind"], "rarity": "lendario"}, "teste", T0)
        empty = petgear.add(con, boss.id, petgear.make(rng, 1) | {"kind": empty_kind, "rarity": "comum"}, "teste", T0)
        petchest.defense(con, boss.id, "praca", T0, level=1, gear=[up, same, empty])
    got = petchest.open_place(con, boss.id, "praca", T0 + 1)[0]
    marks = {g["id"]: (g["upgrade"], g["worn_level"]) for g in got["gear"]}
    assert marks[up] == (True, worn["level"]) and marks[same] == (False, worn["level"]) and marks[empty] == (True, None)


def test_the_place_chests_migrate(settings):
    con = db.connect(settings.db_path)
    con.execute("DROP TABLE pet_chests")
    con.execute("PRAGMA user_version = 64")
    con.commit()
    con.close()
    con = db.connect(settings.db_path)
    assert {"place", "kind", "opened", "data"} <= {r[1] for r in con.execute("PRAGMA table_info(pet_chests)")}


def test_arcane_spice_counts_in_the_arena_too_and_the_replay_says_which_second_element_went_in():
    """O tempero do arcano vale na arena (o dono, 24/11: "nada deve ser só visual"): o poder do arcano leva o efeito do
    segundo elemento, com o peso de cada elemento na arena, e a reprise guarda qual entrou para o desenho mostrar o real."""
    arc = dict(talents=["canalizar", "canalizar", "vastidao"], element2="sombra")
    me, plain = _adult(0, **arc), _adult(0, element2="sombra")
    assert me["spice"] == petarena.SPICE and plain["spice"] == 0  # só quem pende para o arcano
    assert _adult(0, **dict(arc, element2="brasa"))["spice"] == petarena.SPICE_EL["brasa"] < petarena.SPICE
    _, rp = petarena.brawl([me, _adult(1, "folha")], [0, 1], T0, 5)
    mine = [p for p in rp["powers"] if p[1] == 0]
    assert mine and all(p[6] == "sombra" and p[7] == petarena.SPICE for p in mine)  # o desenho recebe a fração que valeu
    assert any(m[2] == "vuln" and m[3] == 1 for m in rp["fx"])  # a Maldição do segundo elemento marcou de verdade
    _, rp = petarena.brawl([plain, _adult(1, "folha")], [0, 1], T0, 5)
    assert all(p[6] is None for p in rp["powers"] if p[1] == 0)
    assert not any(m[2] == "vuln" for m in rp["fx"])


def test_the_elixir_of_avesso_swaps_the_pair_and_the_nature_never_leaves_it(settings, people):
    """O Elixir do avesso (a sugestão #20, 24/11/2026): o boticário de nível 6 vende um por semana por conta, e beber
    inverte o par (a afinidade lidera; a natureza vai para segundo). Tudo que luta segue o par invertido, a cor e a
    espécie ficam com a natureza, outra afinidade só toma o lugar da de agora (com a folga de sempre) e outro gole volta."""
    from cardline import petshop
    con, boss, _, _ = people
    pid = pet.hatch(con, boss.id, None, "Faísca", now=T0)
    with con:
        con.execute("UPDATE pets SET element = 'raio' WHERE id = ?", (pid,))
    patch_state(con, pid, **WELL, place="feira", coins=100_000, aff={"raio": 10.0, "mare": 20.0, "brasa": 5.0}, element2="mare")
    # antes do nível 6 do boticário, não vende
    with pytest.raises(ValueError, match="nível 6 do boticário"):
        pet.act(con, boss.id, "elixir", None, now=T0 + 1)
    with con:
        con.execute("INSERT INTO pet_mats(user_id, key, n) VALUES (?, 'loja:boticario', 6)", (boss.id,))
    pet.act(con, boss.id, "elixir", None, now=T0 + 2)
    with pytest.raises(pet.Limit, match="um Elixir do avesso por semana"):  # um por semana, da conta
        pet.act(con, boss.id, "elixir", None, now=T0 + 3)
    assert petgear.mats(con, boss.id)[petshop.ELIXIR] == 1 and state_of(con, pid)["coins"] == 100_000 - petshop.ELIXIR_PRICE
    with con:  # na outra semana, outro (a semana que vendeu fica na conta)
        con.execute("UPDATE pet_mats SET n = n - 1 WHERE user_id = ? AND key = 'elixir_semana'", (boss.id,))
    pet.act(con, boss.id, "elixir", None, now=T0 + 4)
    # beber inverte o par: a defesa e a arena lutam com a maré na frente, e o raio em segundo
    pet.act(con, boss.id, "avesso", None, now=T0 + 10 + 1)
    row, st = row_of(con, pid), state_of(con, pid)
    assert row["element"] == "raio" and st["swap"] and pet.lead(row, st) == ("mare", "raio")
    f = petdefense.fighter(row, st, None, T0, True, "praca")
    assert (f["element"], f["element2"]) == ("mare", "raio")
    assert (petarena.fighter(row, st, None, T0)["element"], petarena.fighter(row, st, None, T0)["element2"]) == ("mare", "raio")
    assert any("Elixir do avesso" in x for x in diary(con, pid, "element"))
    view = pet.view(con, boss.id, boss, now=T0 + 10 + 2)["pet"]
    assert view["element"] == "raio" and view["avesso"]["on"] and view["avesso"]["lead"] == pet.ELEMENTS["mare"]["label"]
    assert view["element_info"]["key"] == "mare" and view["power"]["label"] == petpower.power("mare")["label"]
    # outra afinidade que passa a de agora (com a folga) entra no lugar dela; o raio nunca sai do par
    patch_state(con, pid, aff={"raio": 10.0, "mare": 20.0, "brasa": 15.0})
    pet.view(con, boss.id, boss, now=T0 + 10 + 3)
    assert pet.lead(row_of(con, pid), state_of(con, pid)) == ("mare", "raio")  # 15 não passa os 20 da maré
    patch_state(con, pid, aff={"raio": 10.0, "mare": 20.0, "brasa": 30.0})
    pet._element(row_of(con, pid), (st := state_of(con, pid)))
    assert pet.lead(row_of(con, pid), st) == ("brasa", "raio")
    # outro gole volta ao normal; sem elixir, não bebe
    pet.act(con, boss.id, "avesso", None, now=T0 + 10 + 4)
    assert not state_of(con, pid)["swap"] and pet.lead(row_of(con, pid), state_of(con, pid))[0] == "raio"
    with pytest.raises(ValueError, match="não tem Elixir do avesso"):
        pet.act(con, boss.id, "avesso", None, now=T0 + 10 + 5)


def test_event_projection_preserves_the_build_and_the_real_equipment():
    from copy import deepcopy
    row = {"id": 1, "user_id": 1, "name": "Luz", "element": "raio", "seed": 1}
    state = pet._fresh(dict.fromkeys(pet.STATS, 60), T0, 1)
    state["stats"]["forca"] = 180
    item = dict(petgear.make(random.Random(1), 30), kind="luvas", rarity="raro")
    high = dict(item, level=2000)
    original = deepcopy(state)
    def kit(st, it, level):  # o nivelado do chefão de evento (`brawler` com `level`) e o de verdade
        return petreunion.brawler(row, st, [it], T0, "pico", level)
    assert kit(state, high, True)["dmg"] == kit(state, item, True)["dmg"]
    assert kit(state, high, False)["dmg"] > kit(state, item, False)["dmg"]
    assert kit(state, item, True)["dmg"] > kit(state, dict(item, rarity="comum"), True)["dmg"]
    assert state == original and high["level"] == 2000


def test_forecast_matches_points_debited_for_a_full_event_round(settings, people, monkeypatch):
    con, user, _, _ = people
    pid = pet.hatch(con, user.id, None, "Luz", now=T0)
    patch_state(con, pid, **WELL)
    boss = dict(petdefense.BOSSES["praca"], slot=7, start=T0, end=T0+3*HOUR, place="praca")
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: boss)
    pet.act(con, user.id, "ir", "praca", now=T0)
    row, st = row_of(con, pid), state_of(con, pid)
    at = T0 + petdefense.LEVEL_TIME
    with con:  # a primeira rodada: ele chegou com ela aberta e entrou no segundo seguinte (a luta ao vivo)
        petdefense.advance(con, row, st, at)
    before = petdefense.boss_life(con, boss)["hp"]
    assert before < petdefense.event_hp("praca")
    petdefense.view(con, user, at)  # a página abre a rodada de agora, com a sala de agora
    row, st = row_of(con, pid), state_of(con, pid)
    forecast = petdefense.forecast(con, row, st, at)  # a prévia é a mesma luta e a mesma conta do fechamento
    with con:
        petdefense.advance(con, row, st, at + petdefense.LEVEL_TIME)
    assert forecast > 0
    assert petdefense.boss_life(con, boss)["hp"] == pytest.approx(before - forecast)
    first = petdefense.boss_view(con, at)["event_affixes"]
    assert first == petdefense.boss_view(con, at + HOUR)["event_affixes"]
    assert len(set(first["keys"])) == 2


def test_a_catchup_switches_from_the_periodic_boss_to_the_same_boss_called_in_the_lair(people, monkeypatch):
    con, user, _, _ = people
    # o chefão do covil na escala 1 (a carapaça e o golpe do chefão de evento), contra o bichinho de verdade (a luta solta do covil)
    monkeypatch.setattr(petreunion, "lair_ref", lambda level: {"level": level, "scale": 1.0, "dps": 1e3})
    pid = pet.hatch(con, user.id, None, "Luz", now=T0)
    patch_state(con, pid, **WELL)  # e as forças do nivelado do evento: no covil ele entra de verdade
    patch_state(con, pid, stats={k: petdefense.EVENT_STATS / 6 for k in state_of(con, pid)["stats"]})
    dt = petdefense.LEVEL_TIME
    boss = dict(petdefense.BOSSES["praca"], slot=7, start=T0, end=T0+2*dt, place="praca")
    monkeypatch.setattr(petdefense, "boss_at", lambda t: boss if T0 <= t < boss["end"] else None)
    with con:
        con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, owner, tier, t0, t1)"
                    " VALUES (-99, 'praca', 1e8, 1e8, ?, ?, ?, 1, ?, ?)",
                    (petdefense._iso(boss["end"]), petdefense._iso(T0+HOUR), user.id, boss["end"], T0+HOUR))
    pet.act(con, user.id, "ir", "praca", now=T0)
    row, st = row_of(con, pid), state_of(con, pid)
    called_damage = petdefense.forecast(con, row, st, T0 + 2*dt)
    with con:  # as duas rodadas do periódico e a primeira do chamado, que chega quando o periódico vai embora
        petdefense.advance(con, row, st, T0 + 3*dt)
    hits = dict(con.execute("SELECT slot, dmg FROM pet_boss_hits"))
    assert 0 < hits[7] < petdefense.event_hp("praca")
    assert hits[-99] == pytest.approx(called_damage)
    assert hits[-99] > hits[7]


def test_defense_milestones_are_claimed_once_per_place_and_account(settings, people, monkeypatch):
    con, boss, friend, _ = people
    pet.hatch(con, boss.id, None, "Bolota", now=T0)
    with con:
        petdefense.store(con, petdefense.load(con, boss.id, "pico") | {"level": 2000, "best": 1999}, T0)
        petdefense.store(con, petdefense.load(con, boss.id, "geleira") | {"level": 7001, "best": 7000}, T0)

    def claim(place, level):
        return client.post("/api/pet/defense/claim", json={"place": place, "level": level})

    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        assert claim("pico", 2000).status_code == 400  # estar na rodada 2.000 ainda não é vencer
        assert claim("rancho", 2000).status_code == 400
        assert claim("geleira", 7000).status_code == 400
        view = pet.view(con, boss.id, boss, now=T0)
        spots = {p["key"]: p["milestones"] for p in view["pet"]["places"]}
        assert not any(s["unlocked"] for s in spots["pico"])
        assert [s["level"] for s in spots["geleira"] if s["unlocked"]] == [2000, 4000, 6000]
        assert spots["rancho"] == []

        with monkeypatch.context() as patch:
            patch.setattr(petgear, "CHEST", 0)
            assert "baú está cheio" in claim("geleira", 2000).json()["detail"]
        stale = petdefense.load(con, boss.id, "geleira")
        for level in (2000, 4000, 6000):
            res = claim("geleira", level)
            assert res.status_code == 200, res.text
            item = res.json()["gear"]
            assert (item["rarity"], item["level"], item["set"]["key"]) == ("lendario", level, "geleira")
            assert item["unique"]
        with con:
            petdefense.store(con, stale, T0)  # uma rodada iniciada antes do resgate preserva os prêmios recolhidos
            con.execute("DELETE FROM pet_gear WHERE id = ?", (item["id"],))
        assert claim("geleira", 6000).status_code == 400
        assert all(s["claimed"] for s in petdefense.records(con, boss.id)["geleira"]["milestones"])

        client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
        assert claim("geleira", 2000).status_code == 400
        assert not petgear.items(con, friend.id)


def test_a_new_tide_amphibian_hatches_as_the_rabo_de_cuia(settings, people, monkeypatch):
    from cardline import petcuia, petdex

    con, boss, friend, _ = people
    run_id = done_run(settings, con, boss.id, [("sap_1", .1)])
    monkeypatch.setattr(petart, "body_of", lambda seed, element: "anfibio")
    older = pet.hatch(con, boss.id, None, "Mais velho", now=T0)
    patch_state(con, older, xp=pet.xp_for(35))
    with con:
        con.execute("UPDATE pets SET element = 'mare' WHERE id = ?", (older,))

    out = pet.derive(con, boss.id, run_id, ["sap_1"], "Cuia", now=T0 + 1)
    assert out["reserve"] and out["element"] == "mare"
    assert out["rarity"] == "comum" and out["species_label"] == "Rabo-de-Cuia"
    assert state_of(con, out["pet"])["body"] == petcuia.BODY
    assert state_of(con, older)["body"] == "anfibio"
    assert all(len(row) == 48 for row in out["sprite"]["frames"]["idle"][0])
    assert petdex.research(con, boss.id).keys() == {"anfibio:mare"}
    dex = petdex.view(con, boss)
    assert dex["made"] == 1 and dex["total"] == 63
    cuia = next(row for row in dex["species"] if row["key"] == "anfibio:mare")
    assert cuia["body"] == "Rabo-de-Cuia" and cuia["sprite"]["body"] == petcuia.BODY
    assert petdex.view(con, friend)["made"] == 0


def test_rabo_de_cuia_draws_each_phase_and_its_secondary_element():
    from cardline.petcuia import BODY, INDEX

    def sprite(stage, element2=None, **kwargs):
        return petart.sprite(5, "mare", stage, body=BODY, element2=element2, poses=("idle", "sleep"), **kwargs)

    def image(value):
        return [[None if c == "." else value["palette"][INDEX.index(c)] for c in row]
                for row in value["frames"]["idle"][0]]

    baby, young, adult = [image(sprite(stage)) for stage in ("filhote", "jovem", "adulto")]
    assert all(len(grid) == 48 and all(len(row) == 48 for row in grid) for grid in (baby, young, adult))
    assert len({tuple(tuple(row) for row in grid) for grid in (baby, young, adult)}) == 3
    for el in ("folha", "brasa", "raio", "sombra", "rocha"):
        changed = image(sprite("adulto", el))
        assert sum(a != b for ra, rb in zip(adult, changed) for a, b in zip(ra, rb)) > 100
    veteran = sprite("veterano", "raio", rarity="lendario",
                     gear={"kinds": [[kind, 1, "lendario"] for kind in petart.GEAR_KINDS]})
    assert veteran["frames"]["idle"][0] != veteran["frames"]["sleep"][0]
    assert image(veteran) != adult


def test_the_new_thunder_blob_art_applies_to_old_pets_and_eggs(settings, people, monkeypatch):
    con, boss, friend, _ = people
    old = pet.hatch(con, boss.id, None, "Bolota antiga", now=T0)
    patch_state(con, old, body="bolota", xp=pet.STAGES[3][2], aff={"raio": 10, "sombra": 8})
    with con:
        con.execute("UPDATE pets SET element = 'raio' WHERE id = ?", (old,))
        con.execute("UPDATE cards SET ink = 'Amber' WHERE id = 'sap_1'")
    before = state_of(con, old)
    legacy = pet._sprite(row_of(con, old), before | {"element2": "sombra"}, ("idle",))
    assert legacy["body"] == "bolota" and len(legacy["frames"]["idle"][0]) == 48
    dex = pet.view(con, boss.id, boss, now=T0)["dex"]
    species = next(row for row in dex["species"] if row["key"] == "bolota:raio")
    assert species["rank"] == 4 and len(species["sprite"]["frames"]["idle"][0]) == 48

    run_id = done_run(settings, con, friend.id, [("sap_1", .1)])
    monkeypatch.setattr(petart, "body_of", lambda seed, element: "bolota")
    born = pet.derive(con, friend.id, run_id, ["sap_1"], "Faísca", now=T0)
    assert born["element"] == "raio" and state_of(con, born["pet"])["body"] == "bolota"
    assert len(born["sprite"]["frames"]["idle"][0]) == 48
    assert born["sprite"]["frames"]["idle"][0] != legacy["frames"]["idle"][0]
    assert len(petart.sprite(2, "folha", "adulto", body="bolota", poses=("idle",))["frames"]["idle"][0]) == 24
    assert len(petart.sprite(2, "raio", "adulto", body="ave", poses=("idle",))["frames"]["idle"][0]) == 24


def test_thunder_blob_affinities_and_equipment_keep_the_native_frame():
    from cardline import petlook

    gear = {"kinds": [("elmo", 2, "epico"), ("oculos", 2, "lendario")],
            "rarity": "epico", "colors": ["#22336a", "#6a8ae8", "#c6d6ff", "#5adc5a"]}
    look = petlook.sprite_args({"look": {"tinta": "tinta_noite", "chapeu": "cartola"}})

    def art(stage="veterano", second=None, **kwargs):
        return petart.sprite(4, "raio", stage, body="bolota", poses=("idle",), element2=second, **kwargs)

    def colors(sprite):
        return tuple(None if ch == "." else sprite["palette"][petart.petcuia.INDEX.index(ch)]
                     for row in sprite["frames"]["idle"][0] for ch in row)

    base = colors(art())
    shadow = colors(art(second="sombra"))
    assert sum(a != b for a, b in zip(base, shadow)) > 250
    assert len({colors(art(second=el)) for el in ("folha", "brasa", "mare", "rocha", "sombra")}) == 5
    dressed = colors(art(second="sombra", gear=gear, talents=["monoculo", "pulseira", "riscos"], **look))
    assert dressed != shadow and "#5adc5a" not in dressed
    assert dressed == colors(art(second="sombra", talents=["monoculo", "pulseira", "riscos"], **look))
    assert all(color in dressed for color in ("#65466a", "#986f95", "#786087"))
    assert len({colors(art(stage)) for stage in ("filhote", "jovem", "adulto", "veterano")}) == 4


def test_the_fire_golem_native_art_applies_to_old_pets_and_eggs(settings, people, monkeypatch):
    con, boss, friend, _ = people
    previous = pet.hatch(con, boss.id, None, "Golem antigo", now=T0)
    patch_state(con, previous, body="golem", xp=pet.STAGES[3][2], rarity="lendario", aff={"brasa": 10.0, "folha": 8.0})
    with con:
        con.execute("UPDATE pets SET element = 'brasa' WHERE id = ?", (previous,))
    before = state_of(con, previous)
    legacy = pet._sprite(row_of(con, previous), before | {"element2": "folha"}, ("idle",))
    assert legacy["body"] == "golem" and len(legacy["frames"]["idle"][0]) == 48
    dex = pet.view(con, boss.id, boss, now=T0)["dex"]
    species = next(row for row in dex["species"] if row["key"] == "golem:brasa")
    assert species["rank"] == 4 and len(species["sprite"]["frames"]["idle"][0]) == 48

    run_id = done_run(settings, con, friend.id, [("ruby_1", .2)])
    monkeypatch.setattr(petart, "body_of", lambda seed, element: "golem")
    born = pet.derive(con, friend.id, run_id, ["ruby_1"], "Brasa", now=T0)
    assert born["element"] == "brasa" and born["rarity"] == "comum"
    assert state_of(con, born["pet"])["body"] == "golem"
    assert len(born["sprite"]["frames"]["idle"][0]) == 48
    assert len(petart.sprite(5, "folha", "adulto", body="golem", poses=("idle",))["frames"]["idle"][0]) == 24


def test_fire_golem_affinities_and_the_legendary_card_are_independent():
    def draw(stage="veterano", second="folha", **kwargs):
        sprite = petart.sprite(4, "brasa", stage, body="golem", element2=second, poses=("idle",), **kwargs)
        return tuple(None if c == "." else sprite["palette"][petart.petcuia.INDEX.index(c)]
                     for row in sprite["frames"]["idle"][0] for c in row)

    common = draw()
    assert "#d5a256" not in common
    assert "#d5a256" in draw(rarity="lendario")
    assert "#71834b" in common
    assert len({draw(second=el) for el in ("folha", "mare", "raio", "sombra", "rocha")}) == 5
    assert len({draw(stage) for stage in ("filhote", "jovem", "adulto", "veterano")}) == 4
    gear = {"kinds": [("elmo", 2, "epico"), ("oculos", 1, "epico"), ("luvas", 0, "epico"), ("botas", 0, "lendario")],
            "rarity": "lendario", "colors": ["#22336a", "#6a8ae8", "#c6d6ff", "#5adc5a"]}
    dressed = draw(rarity="lendario", gear=gear, talents=["monoculo", "riscos"])
    assert "#d5a256" in dressed and "#71834b" in dressed
    assert dressed == draw(rarity="lendario", talents=["monoculo", "riscos"])


def test_the_arena_trophy_gives_one_more_level_every_four_rounds_won(people, monkeypatch):
    """O troféu da Arena na defesa ao vivo (09/12/2026, o dono escolheu): a sala tem um relógio só, então as levas não
    encurtam mais; com o campeão do dia na sala, a cada quatro rodadas vencidas a conta sobe um nível a mais, com o prêmio
    dele (o ritmo de antes). Sem o troféu, um nível por rodada."""
    con, user, _, _ = people
    pid = pet.hatch(con, user.id, None, "Luz", now=T0)
    patch_state(con, pid, **WELL)
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)
    pet.act(con, user.id, "ir", "praca", now=T0)
    real = petdefense.simulate
    monkeypatch.setattr(petdefense, "simulate", lambda *a, **k: real(*a, **k) | {"passed": True})
    monkeypatch.setattr(pet, "arena_holders", lambda con, now: {user.id})
    row, st = row_of(con, pid), state_of(con, pid)
    start = petdefense.load(con, user.id, "praca", T0)["level"]
    with con:
        d, _ = petdefense.advance(con, row, st, T0 + 8 * petdefense.LEVEL_TIME)  # oito rodadas vencidas: dois níveis a mais
    assert d["level"] == start + 10 and d["best"] == start + 9
    view = petdefense.view(con, user, T0 + 8 * petdefense.LEVEL_TIME)["defense"]
    assert view["round"] == petdefense.LEVEL_TIME and view["trophy"] == ["Luz"]
    monkeypatch.setattr(pet, "arena_holders", lambda con, now: set())  # sem o troféu: um por rodada
    with con:
        d, _ = petdefense.advance(con, row, st, T0 + 12 * petdefense.LEVEL_TIME)
    assert d["level"] == start + 14


def _twelve(con, user_id: int, stars: int | None = None) -> None:
    """As doze relíquias de chefão da conta, com todas as estrelas (o preço da oferenda à Rainha)."""
    with con:
        for k, key in enumerate(sorted(petgear.SET_BOSS)):
            con.execute("INSERT INTO pet_gear(user_id, kind, shape, rarity, level, seed, found_at, source, effect, refine) VALUES (?, 'reliquia', 0, 'lendario', 650, ?, ?, 'covil', ?, ?)",
                        (user_id, k, pet._iso(T0), key, stars or petgear.STARS_MAX))


def _offered(con, user_id: int, rv: dict, at: float) -> None:
    """A oferenda das doze relíquias desta Reunião, gravada direto (para os testes da descida, que montam a queda à mão)."""
    _twelve(con, user_id)
    with con:
        con.execute("INSERT INTO pet_mats(user_id, key, n) VALUES (?, ?, ?)", (user_id, f"oferenda:{rv['rslot']}", int(at)))


def _crowd_at(settings, con, place: str, n: int, now: float) -> list[tuple]:
    """`n` contas públicas, cada uma com um bichinho acordado no lugar (a defesa de lá contando desde `now`)."""
    out = []
    for i in range(n):
        u = auth.upsert_user(con, f"multidao{i}@teste.dev", f"Multidao{i} Teste")
        auth.set_profile(con, u.id, public=True)
        pid = pet.hatch(con, u.id, None, f"Bicho{i}", now=now)
        patch_state(con, pid, **WELL, place=place)
        with con:
            con.execute("UPDATE pets SET place = ? WHERE id = ?", (place, pid))
            petdefense.arrive(con, u.id, place, now)
        out.append((u, pid))
    return out


def test_every_awake_pet_in_the_place_fights_the_event_boss_free_and_all_hit_it(settings, people, monkeypatch):
    """O chefão de evento sem limite (02/12/2026, o dono: "não tem limite de bicho que podem bater [...] o que não pode
    acontecer é ficar bichinho lá só andando de um lado pra outro"): todo bichinho acordado no lugar entra na luta, que
    desde 07/12/2026 é a solta (cada um anda pelo campo, como na arena), com golpes no chefão em toda rodada. Quem dorme
    fica de fora. A vida acompanha quantos batem: com 4, como sempre; com mais, cada um tira menos."""
    con, *_ = people
    fixed = {"slot": 9, "place": "vulcao", "start": T0, "end": T0 + 3 * HOUR, **petdefense.BOSSES["vulcao"]}
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: fixed if T0 <= ts < T0 + 3 * HOUR else None)
    crowd = _crowd_at(settings, con, "vulcao", 11, T0)
    sleepy = crowd[-1][1]
    patch_state(con, sleepy, sleep_until=T0 + 10 * HOUR, energy=10.0)
    user = crowd[0][0]
    for k in range(3):  # três rodadas seguidas: em todas, todos andam pelo campo e batem nele
        view = petdefense.view(con, user, T0 + (k + 1) * petdefense.LEVEL_TIME + 1)["defense"]
        team, rp = view["team"], view["replay"]
        assert len(team) == 10 and sleepy not in {f["pet"] for f in team}
        assert view["siege"] and rp["free"] and len(rp["tracks"]) == len(team) and len(rp["bros"]) == 1
        assert all(len({(k_[1], k_[2]) for k_ in tr}) > 1 for tr in rp["tracks"])  # cada um anda, nenhum parado num posto
        shot = {s[1] for s in rp["shots"] if s[2] == 0 and s[3] not in (3, 6)}
        assert shot == set(range(len(team)))  # ninguém parado: todos batem no chefão
    # a regra da multidão: com 4, nada muda; com 8, cada um tira menos, mas o time inteiro anda mais
    assert petdefense.crowd_k(4) == 1 and petdefense.crowd_k(8) < 1 < 8 * petdefense.crowd_k(8) / 4 < 2
    assert petdefense.crowd(con, "vulcao", T0 + 60) == 10


def test_an_extra_reunion_comes_once_at_its_hour_and_the_tuesday_one_stays(monkeypatch):
    """Uma Reunião avulsa (03/12/2026, o dono: "vamos ter o evento amanhã também às 15h") vem uma vez, na hora dela, no
    lugar do evento comum que cai na janela; depois dela, a da terça segue como antes."""
    from datetime import datetime

    from cardline import petreunion as R
    tuesday = R.next_start(T0)
    extra = datetime.fromtimestamp(T0 + DAY).astimezone().replace(minute=0, second=0, microsecond=0)
    monkeypatch.setattr(R, "EXTRA", (extra.isoformat(),))
    at = extra.timestamp()
    if at + R.STAY > tuesday and at < tuesday + R.STAY:  # a avulsa não pode cair em cima da terça neste teste
        at -= 2 * DAY
        monkeypatch.setattr(R, "EXTRA", (datetime.fromtimestamp(at).astimezone().isoformat(),))
    assert R.next_start(T0) == at and R.at(at + HOUR)["start"] == at
    # o evento comum que cai na janela sai para ela entrar
    assert any(R.replaces(slot) for slot in range(int((at - petdefense.BOSS_STAY) // petdefense.BOSS_EVERY), int((at + R.STAY) // petdefense.BOSS_EVERY) + 1))
    assert R.at(at + R.STAY) is None or R.at(at + R.STAY)["start"] != at
    # passada a avulsa, volta a da terça
    assert R.next_start(at + R.STAY) == tuesday
    # o lugar escolhido para uma Reunião (03/12/2026, o dono: "garantir que o próximo evento seja na praça") vale só para
    # ela: o dono da Praça entra como o Curandeiro, e a Reunião seguinte volta ao sorteio
    after = R.next_start(tuesday + R.STAY)
    drawn = R.spec(after)["place"]
    monkeypatch.setattr(R, "HOSTS", {datetime.fromtimestamp(tuesday).astimezone().isoformat(): "praca"})
    rv = R.spec(tuesday)
    assert rv["place"] == "praca" and rv["trio"][R.ORDER.index("cura")] == "praca"
    assert R.at(tuesday + HOUR)["place"] == "praca"
    assert R.spec(after)["place"] == drawn
    # a avulsa pode começar no meio da hora (04/12/2026, o dono: "puxar essa sessão especial de teste pra hoje as 21:30"): o
    # irmão guardado no banco (o `slot`, pela hora) volta para a mesma Reunião, com o começo, o fim, o lugar e o trio dela
    half = at + 30 * 60
    monkeypatch.setattr(R, "EXTRA", (datetime.fromtimestamp(half).astimezone().isoformat(),))
    monkeypatch.setattr(R, "HOSTS", {datetime.fromtimestamp(half).astimezone().isoformat(): "praca"})
    rv = R.spec(half)
    back, k = R.of_slot(rv["slots"][2])
    assert k == 2 and (back["start"], back["end"], back["place"], back["trio"]) == (half, half + R.STAY, "praca", rv["trio"])
    assert R.at(half + 60)["start"] == half and R.at(half - 60) is None
    assert R._clock(half).endswith("h30")


def test_each_boss_has_a_coherent_arena_defense_in_the_free_fight(monkeypatch):
    """A defesa de cada chefão na luta solta (07/12/2026, o dono: "tem chefes que são anti golpe, tem chefes que são tank e
    tem chefes glass canon, a defesa precisa ser coerente"): a regra da arena (a defesa e a guarda) no lugar da dureza do
    papel. O anti-golpe segura o golpe e deixa o poder passar; o tanque segura mais o golpe pequeno que o grande."""
    from cardline import petreunion as R
    assert set(R.DEFENSE) == {b["key"] for b in petdefense.BOSSES.values()} and all("taken" not in k for k in R.KITS.values())
    kinds = {b["key"]: R.defense_kind(b["key"]) for b in petdefense.BOSSES.values()}
    assert set(kinds.values()) == set(R.DEFENSE_KINDS)
    assert kinds["kraken"] == "anti-golpe" and kinds["golem"] == "tanque" and kinds["avetrovao"] == "frágil"

    def one(**kw) -> dict:
        return {"pet": 100, "user": 10, "name": "b", "element": "folha", "element2": None, "hp_max": 50_000.0, "dmg": 200.0,
                "splash": 0.0, "rate": 1.5, "reach": 18.0, "speed": 8.0, "armor": 40.0, "dex": 60.0, "crit": 0.0, "critdmg": 0.0,
                "every": 1000, "guard": 0.0, "thorns": 0.0, "regen": 0.0, "lifesteal": 0.0, "spell_heal": 0.0, "taunt": 0.0,
                "pref": .7, "brave": 0.0, "awake": True} | kw

    def dealt(pet_: dict, defense: tuple) -> float:
        monkeypatch.setitem(R.DEFENSE, "golem", defense)
        bro = [{"k": 0, "place": "pedreira", "key": "golem", "label": "Golem", "element": "rocha", "role": "escudo", "hp": 1.0,
                "hp_max": 1.0, "alive": True}]
        res = R.fight([pet_], [0], [True], bro, "defesa", 1.0, event=R.solo_event("pedreira", {"keys": []}, 1, False))
        return sum(res["pets"][0]["dealt"])

    hit, power = one(), one(dmg=1.0, splash=150.0, every=1)  # só o golpe; quase só o poder
    held = {name: dealt(p, (0.0, .9)) / dealt(p, (0.0, 0.0)) for name, p in (("golpe", hit), ("poder", power))}
    assert held["golpe"] < .2 < held["poder"]  # a guarda: o golpe quase não entra, o poder passa mais da metade
    small, big = one(dmg=20.0), one(dmg=600.0)
    armor = {name: dealt(p, (600.0, 0.0)) / dealt(p, (0.0, 0.0)) for name, p in (("pequeno", small), ("grande", big))}
    assert armor["pequeno"] < armor["grande"] < 1.0  # a defesa: o golpe pequeno sente mais


def test_the_reunion_fight_is_free_and_each_brother_plays_its_role(monkeypatch):
    """A luta solta da Reunião (03/12/2026, o dono: "solta os chefes estilo arena também e solta os bichos estilo arena";
    "se vier chefe que cura precisa ser visível [...] se vier chefe tank ele precisa aguentar porrada e até puxar agro pra
    ele as vezes e quem tiver no automático fica lá no agro"): cada irmão faz o papel dele no campo, à vista na reprise."""
    from collections import Counter

    from cardline import petreunion as R
    monkeypatch.setattr(R, "HP_UNIT", 300_000.0)
    monkeypatch.setattr(R, "DEFENSE", {})  # o papel de cada um, sem a defesa (ela tem o teste dela)
    monkeypatch.setattr(petdefense, "BOSS_TUNE", {})  # e sem o ajuste de cada chefão (a identidade tem o teste dela)
    monkeypatch.setattr(R, "LORE_SKILL", {})  # e com o golpe da lore da defesa (a boca, a língua: o teste da identidade)

    def one(i: int, **kw) -> dict:
        return {"pet": 100 + i, "user": 10 + i, "name": f"b{i}", "element": "brasa", "element2": None, "hp_max": 1000.0, "dmg": 40.0,
                "splash": 60.0, "rate": 1.5, "reach": 18.0, "speed": 8.0, "armor": 40.0, "dex": 60.0, "crit": .1, "critdmg": 0.0, "every": 4,
                "guard": 0.0, "thorns": 0.0, "regen": 0.0, "lifesteal": 0.0, "spell_heal": 0.0, "taunt": 0.0, "pref": .7, "brave": 0.0,
                "awake": True} | kw

    trio = ("geleira", "praca", "abismo")  # o Mamute (Escudo), a Gosmatriz (Curandeiro) e o Devorador (Golpe)

    def bros(down: int | None = None) -> list[dict]:
        return [{"k": k, "slot": k, "place": p, "key": petdefense.BOSSES[p]["key"], "label": petdefense.BOSSES[p]["label"],
                 "element": petdefense.BOSSES[p].get("element"), "role": R.ORDER[k], "hp": R.HP, "hp_max": R.HP, "alive": k != down}
                for k, p in enumerate(trio)]

    pets = [one(0, dmg=600.0)] + [one(i) for i in range(1, 6)]  # o primeiro bate muito mais: a ameaça (o combo às vezes não sai)
    aim, auto = [1, 1, 1, 0, 2, 2], [False, False, False, True, True, True]
    res = R.fight(pets, aim, auto, bros(), "teste", 1.0, record=True)
    rp = res["replay"]
    assert rp["free"] and len(rp["tracks"]) == len(pets) and all(len(b["track"]) > 10 for b in rp["bros"])
    assert len(rp["charge"]) == len(pets)
    assert any(len(key) == 3 and key[1:] == [0, 1] for key in rp["charge"][0])
    # o tanque chama só quem está no Automático
    assert rp["taunts"] and all(set(x[2]) <= {3, 4, 5} for x in rp["taunts"])
    # o Curandeiro cura à vista: a vida de um irmão sobe na reprise
    assert rp["heals"] and all(h[1] == 1 and h[3] > 0 for h in rp["heals"])
    # o porradeiro vai em quem mais ameaça: a arrancada cai mais no que bate mais
    assert Counter(d[6] for d in rp["dashes"]).most_common(1)[0][0] == 0
    # o combo dos irmãos avisa antes e cai no bolo, `TELL` segundos depois
    assert rp["tells"] and all(x[1] - x[0] == pytest.approx(R.TELL) for x in rp["tells"])
    assert all(any(x[1] <= h[0] < x[1] + R.DT * 1.5 for x in rp["tells"]) for h in rp["hits"] if h[1] == -1)
    # a Gosmatriz solta a ninhada (as crias lutam do lado dos irmãos) e o Devorador some no escuro
    assert rp["broods"] and rp["brood"] and rp["hides"]
    # quem cai volta pela entrada
    assert rp["downs"] and rp["ups"] and all(any(u[1] == d[1] and u[0] >= d[0] + R.DOWN - R.DT for u in rp["ups"]) for d in rp["downs"] if d[0] < rp["time"] - R.DOWN - 1)
    # a fúria: com o Golpe caído, a onda do Escudo pesa mais
    angry = R.fight(pets, [1, 1, 1, 0, 0, 0], auto, bros(down=2), "teste", 1.0, record=True)["replay"]

    def wave(r: dict) -> float:
        got = [n for h in r["hits"] if h[1] == 0 and h[2] == "onda" for _, n in h[3]]
        return sum(got) / len(got)
    assert wave(angry) > wave(rp) * 1.2
    # as crias vivem à vista (04/12/2026, o dono: "as crias podem ter mais vidas"): a vida delas sai do dano da sala inteira,
    # então nem o bichinho muito forte as estoura no primeiro golpe, nem a sala fraca passa a rodada nelas
    monkeypatch.setattr(R, "HP_UNIT", 50_000_000.0)  # a mãe de pé a rodada inteira: a cria só estoura pelos bichinhos

    def blows(room: list[dict]) -> float:
        """Quantos golpes (os que acertam) cada cria que estourou levou, na mediana."""
        r = R.fight(room, [1] * len(room), [False] * len(room), bros(), "crias", 1.0, record=True)["replay"]
        got = sorted(sum(1 for x in r["shots"] if x[2] == 10 + s["j"] and x[3] != 3) for s in r["brood"] if s["down"] is not None)
        return got[len(got) // 2]
    assert blows([one(0, dmg=3000.0)] + [one(i) for i in range(1, 6)]) >= 6 and blows([one(i) for i in range(6)]) >= 6  # eram 3


def test_the_reunion_fury_of_each_role_adds_on_top_and_changes_nothing_while_all_three_stand(monkeypatch):
    """A fúria de cada papel (04/12/2026, o dono: "não mexe no que já faz hoje, pq tá legal, só vamos dar um extra no
    enrage, fazer a cura curar mais e se cair mais um vai curar ainda mais, o tank também e o que bate [...] o que importa
    nele é o dps"): com os três de pé, a luta é a mesma de antes; a cada irmão caído, o Curandeiro cura mais, o Escudo sente
    menos e o Golpe tira mais vida por segundo. Cada extra é provado desligando-o (o valor 1) na mesma luta."""
    from cardline import petreunion as R
    monkeypatch.setattr(R, "HP_UNIT", 300_000.0)

    def one(i: int, **kw) -> dict:
        return {"pet": 100 + i, "user": 10 + i, "name": f"b{i}", "element": "brasa", "element2": None, "hp_max": 1000.0, "dmg": 40.0,
                "splash": 60.0, "rate": 1.5, "reach": 18.0, "speed": 8.0, "armor": 40.0, "dex": 60.0, "crit": .1, "critdmg": 0.0, "every": 4,
                "guard": 0.0, "thorns": 0.0, "regen": 0.0, "lifesteal": 0.0, "spell_heal": 0.0, "taunt": 0.0, "pref": .7, "brave": 0.0,
                "awake": True} | kw

    trio = ("geleira", "praca", "pico")  # o Mamute (Escudo), a Gosmatriz (Curandeiro) e a Ave-trovão (Golpe)

    def bros(*down: int) -> list[dict]:
        return [{"k": k, "slot": k, "place": p, "key": petdefense.BOSSES[p]["key"], "label": petdefense.BOSSES[p]["label"],
                 "element": petdefense.BOSSES[p].get("element"), "role": R.ORDER[k], "hp": R.HP, "hp_max": R.HP, "alive": k not in down}
                for k, p in enumerate(trio)]

    pets = [one(i) for i in range(6)]

    def fight(aim: list[int], *down: int, **off) -> dict:
        with monkeypatch.context() as m:
            for k, v in off.items():
                m.setattr(R, k, v)
            return R.fight([dict(p) for p in pets], aim, [False] * 6, bros(*down), "furia", 1.0, record=True)

    # com os três de pé, nada muda: a mesma luta com a fúria dos papéis desligada
    off = {"FURY_HEAL": 1.0, "FURY_TANK": (1.0, 1.0), "FURY_HIT": 1.0, "FURY_POWER": 1.0}
    aim = [0, 0, 1, 1, 2, 2]
    assert fight(aim)["replay"] == fight(aim, **off)["replay"]

    # o Curandeiro: com o Golpe caído cura mais, e com o Escudo também caído (ele sozinho), mais ainda
    def healed(*down: int, **o) -> float:
        return sum(h[3] for h in fight([0, 0, 0, 2, 2, 2] if 0 not in down else [2] * 6, *down, **o)["replay"]["heals"])
    assert healed(2) > healed(2, FURY_HEAL=1.0) * 1.3
    assert healed(0, 2) > healed(0, 2, FURY_HEAL=1.0) * 1.8  # 1,5 × 1,5

    # o Escudo: com o Curandeiro caído, sente menos do mesmo dano
    def shield_taken(**o) -> float:
        return next(b for b in fight([0] * 6, 1, **o)["bros"] if b["role"] == "escudo")["taken"]
    assert shield_taken() < shield_taken(FURY_TANK=(1.0, 1.0)) * .9

    # o Golpe: com o Escudo caído, tira mais vida dos bichinhos (o dano e o poder mais vezes)
    def golpe_dealt(**o) -> float:
        return sum(n for h in fight([1] * 6, 0, **o)["replay"]["hits"] if h[1] == 2 for _, n in h[3])
    assert golpe_dealt() > golpe_dealt(FURY_HIT=1.0, FURY_POWER=1.0) * 1.15


def test_the_reunion_brings_three_brothers_at_once_with_roles_focus_and_the_prize_of_all_three(settings, people, monkeypatch):
    """A Reunião dos Filhos (02/12/2026, o pedido do dono): toda terça, das 16h às 21h, três chefões ao mesmo tempo no
    lugar do evento comum daquela hora. Cada um tem o papel dele (o Escudo blinda os irmãos, o Curandeiro os cura, o Golpe
    bate mais forte), quem cai deixa os outros furiosos, e cada conta escolhe o foco. O mapa anuncia 48 h antes, o sino
    avisa 1 h antes, cada irmão que cai paga o item, o pó e as moedas da Reunião a quem bateu, e quem bateu nos três ganha o
    ovo raro ou melhor e o cristal."""
    from datetime import datetime, timedelta, timezone

    from cardline import petreunion as R
    con, *_ = people
    start = R.next_start(T0)
    local = datetime.fromtimestamp(start, timezone(timedelta(hours=R.TZ)))
    assert (local.weekday(), local.hour) == (R.DAY, R.HOUR) and start > T0
    rv = R.spec(start)
    assert [R.ROLE_OF[p] for p in rv["trio"]] == list(R.ORDER) and rv["place"] in rv["trio"]
    # o evento comum daquela hora sai para ela entrar
    assert petdefense.boss_at(start + HOUR) is None and R.at(start + HOUR)["place"] == rv["place"]
    assert any(petdefense.boss_at(start - k * HOUR) for k in range(1, 6))
    # o anúncio: 48 h antes, o selo no mapa com os três; antes disso, nada
    (user, pid), (other, oid) = _crowd_at(settings, con, rv["place"], 2, start - 3 * HOUR)
    assert R.view(con, user.id, start - R.TEASE - HOUR) is None
    seen = pet.view(con, user.id, user, now=start - 3 * HOUR)["pet"]
    card = {p["key"]: p for p in seen["places"]}[rv["place"]]["reunion"]
    assert card and not card["now"] and [b["place"] for b in card["bros"]] == rv["trio"]
    # o aviso de uma hora antes, uma vez por conta
    pet.sweep(con, start - 30 * 60)
    pet.sweep(con, start - 20 * 60)
    assert sum("Reunião dos Filhos começa em uma hora" in t for t in notes(con, user.id)) == 1
    # o foco: a conta escolhe o Golpe; a outra fica no Automático
    with pytest.raises(ValueError):
        R.set_focus(con, user.id, "rainha", start)
    R.set_focus(con, user.id, "golpe", start - HOUR)
    assert R.focus_of(con, rv["rslot"], user.id) == "golpe" and R.focus_of(con, rv["rslot"], other.id) == "auto"
    # a oferenda (12/12/2026, o dono): a outra conta oferece as doze relíquias, e a Rainha pode descer depois dos três
    _twelve(con, other.id)
    R.offer(con, other, start - HOUR)
    # a luta: com pouca vida, os três caem um depois do outro, e o bichinho passa para o próximo vivo
    me = R.brawler(row_of(con, pid), state_of(con, pid), petgear.worn(con, pid), start, rv["place"])
    monkeypatch.setattr(R, "HP_UNIT", (me["dmg"] + me["splash"] / me["every"]) * me["rate"] * 120)  # o Golpe cai na primeira rodada
    monkeypatch.setattr(R, "DEFENSE", {})  # a ordem dos três, sem a defesa de cada um (ela tem o teste dela)
    patch_state(con, oid, sleep_until=start + R.STAY, energy=10.0)  # a outra dorme: a conta derruba os três sozinha, na ordem dos papéis
    for pid_, u in ((pid, user), (oid, other)):
        with con:
            petdefense.arrive(con, u.id, rv["place"], start)
    view = petdefense.view(con, user, start + petdefense.LEVEL_TIME + 1)["defense"]
    assert view["reunion"]["now"] and view["team"][0]["bro"] in (0, 1, 2) and view["siege"]
    # a cena é a luta solta: o caminho de cada bichinho e de cada irmão, com a vida dele
    assert view["replay"]["free"] and len(view["replay"]["tracks"]) == len(view["team"]) and len(view["replay"]["bros"]) == 3
    t = start + petdefense.LEVEL_TIME + 1
    for k in range(40):
        for pid_ in (pid, oid):
            with con:
                petdefense.advance(con, row_of(con, pid_), state_of(con, pid_), t + k * petdefense.LEVEL_TIME)
        done = [r["done"] for r in con.execute(f"SELECT done FROM pet_bosses WHERE slot IN ({','.join('?' * 3)})", rv["slots"])]
        if len(done) == 3 and all(done):
            break
    downs = {r["slot"]: r["done"] for r in con.execute(f"SELECT slot, done FROM pet_bosses WHERE slot IN ({','.join('?' * 3)})", rv["slots"])}
    assert len(downs) == 3 and all(downs.values())
    hit = {r["slot"] for r in con.execute("SELECT slot FROM pet_boss_hits WHERE user_id = ?", (user.id,))}
    assert hit == set(rv["slots"])
    # o primeiro que a conta derrubou foi o do foco dela (o Golpe)
    first = con.execute("SELECT slot FROM pet_boss_hits h JOIN pet_bosses b USING (slot) WHERE h.user_id = ? ORDER BY b.done LIMIT 1",
                        (user.id,)).fetchone()[0]
    assert first == rv["slots"][2]
    # o prêmio: depois da conta fechar, cada irmão paga as moedas e o pó da Reunião e um item; nos três, o ovo e o cristal
    before = state_of(con, pid)
    eggs = con.execute("SELECT COUNT(*) FROM pets WHERE user_id = ?", (user.id,)).fetchone()[0]
    later = max(downs.values()) + petdefense.BOSS_SETTLE + 1
    with con:
        st = state_of(con, pid)
        petdefense.collect_boss(con, row_of(con, pid), st, later)
        pet._save(con, row_of(con, pid), st, later)
    goals = state_of(con, pid)["goals"]["n_week"]  # os objetivos (20/12/2026): a Reunião conta uma vez, como um chefão e como ela
    assert (goals.get("reuniao"), goals.get("chefao")) == (1, 1)
    flow = {r["res"]: r["gain"] for r in con.execute("SELECT res, SUM(gain) gain FROM pet_flow WHERE user_id = ? AND src = 'reuniao' GROUP BY res", (user.id,))}
    assert flow["moedas"] >= 3 * R.COINS[0] and flow["po"] >= 3 * R.PO[0] and flow["cristal"] == R.CRYSTALS
    assert state_of(con, pid)["coins"] >= before["coins"] + 3 * R.COINS[0]
    # um item por irmão e o lendário garantido (só ela estava lutando: a outra dormia)
    assert con.execute("SELECT COUNT(*) FROM pet_gear WHERE user_id = ? AND source LIKE 'reuniao:%'", (user.id,)).fetchone()[0] == 4
    assert con.execute("SELECT rarity FROM pet_gear WHERE user_id = ? AND source LIKE 'reuniao:lendario:%'", (user.id,)).fetchone()[0] == "lendario"
    # tudo num baú só, o da Reunião, com os três irmãos e a presença nas três quedas
    chests = con.execute("SELECT kind, data FROM pet_chests WHERE user_id = ? AND data LIKE '%reunion%'", (user.id,)).fetchall()
    assert [c["kind"] for c in chests] == ["reuniao"]
    box = json.loads(chests[0]["data"])
    assert [b["role"] for b in box["bros"]] == list(R.ORDER) and all(b["fell"] and b["present"] for b in box["bros"])
    assert box["present"] == 3 and box["egg_chance"] == 1 and box["egg"] and box["legend"]
    # o remédio pela presença e a comida rara de cada irmão, a de um chamado do covil no grau do recorde da conta (09/12/2026)
    meal = petlair.rare_food(petlair.tier_at(con.execute("SELECT MAX(best) FROM pet_defense WHERE user_id = ?", (user.id,)).fetchone()[0] or 1))
    assert box["items"]["remedio"] == 1 and state_of(con, pid)["items"].get("remedio", 0) >= 1
    assert sum(box["items"].get(k, 0) for k in pet.RARE_OF.values()) == 3 * meal
    # o relato no diário (05/12/2026, o dono: "no diário precisa tá bem completo [...] quem foi que deu mais dano, quem mais
    # caiu, quem levou o lendário"): as quedas na ordem, quem mais bateu, o lendário e a parte da conta; as quedas de cada
    # bichinho vêm da conta das rodadas, guardada no estado da defesa dela
    name = row_of(con, pid)["name"]
    [tale] = [r["text"] for r in con.execute("SELECT text FROM pet_events WHERE pet_id = ? AND ref = ?", (pid, f"reuniao-relato:{rv['rslot']}"))]
    order = [petdefense.boss_the(petdefense.BOSSES[rv["trio"][k]]) for k in sorted(range(3), key=lambda k: downs[rv["slots"][k]])]
    assert tale.index(order[0]) < tale.index(order[1]) < tale.index(order[2]) and "Os três caíram em" in tale
    assert "1 bichinho lutou." in tale and "Quem mais participou" not in tale  # sozinho, sem ranking: a parte dele fecha o relato
    assert f"O lendário da Rainha foi para {name}." in tale and f"{name}: 100% da participação" in tale
    tally = {"rslot": rv["rslot"], "falls": json.loads(con.execute("SELECT state FROM pet_defense WHERE user_id = ? AND place = ?", (user.id, rv["place"])).fetchone()[0])["boss_falls"][f"reuniao:{rv['rslot']}"]}
    rounds = [e["falls"] for e in json.loads(con.execute("SELECT state FROM pet_defense WHERE user_id = ? AND place = ?", (user.id, rv["place"])).fetchone()[0])["log"] if e.get("reunion")]
    assert tally["rslot"] == rv["rslot"] and max(rounds) > 0 and tally["falls"] >= sum(rounds)  # cada rodada soma, mesmo sem simular de novo
    assert tale.endswith(f"caiu {int(tally['falls'] + .5)} vezes.")
    # o ovo fica guardado para a chocadeira, sem a raridade à vista; ao abrir, sai da tabela da Reunião (raro ou melhor)
    [laid] = [e for e in pet.eggs(con, user.id) if e["origin"] == "reuniao"]
    # o que se sabe antes de abrir: o piso (raro) e a chance do lendário, da tabela da Reunião; a raridade, só na abertura
    assert laid["rarity"] is None and laid["floor"] == "raro" and laid["legend"] == round(R.egg_odds()["lendario"], 4)
    assert [o["key"] for o in laid["odds"]] == ["raro", "epico", "lendario"]
    chest = json.loads(con.execute("SELECT data FROM pet_chests WHERE user_id = ? AND kind = 'reuniao'", (user.id,)).fetchone()["data"])
    assert chest["egg_ids"] == [laid["id"]]
    assert con.execute("SELECT COUNT(*) FROM pets WHERE user_id = ?", (user.id,)).fetchone()[0] == eggs
    assert any("ovo" in t and "Rainha" in t for t in notes(con, user.id))
    # pagar de novo não paga duas vezes
    with con:
        petdefense.collect_boss(con, row_of(con, pid), state_of(con, pid), later + HOUR)
    assert len([e for e in pet.eggs(con, user.id) if e["origin"] == "reuniao"]) == 1
    assert con.execute("SELECT COUNT(*) FROM pet_events WHERE ref = ?", (f"reuniao-relato:{rv['rslot']}",)).fetchone()[0] == 1
    # os três caíram dentro da janela: a Rainha desce 15 min depois, e o ovo fica esquentando até ela cair ou ir embora
    queen = R.queen_row(con, rv)
    assert queen is not None and queen["t0"] == pytest.approx(max(downs.values()) + R.PREP)
    assert laid["warm"] and box["egg_warm"]
    with pytest.raises(ValueError, match="esquentando"):
        pet.open_egg(con, user.id, laid["id"], None, now=later + 2 * 60)
    gone = queen["t1"] + 1  # ela foi embora de pé (ninguém lutou nela): o ovo sai da chocadeira como veio
    born = pet.open_egg(con, user.id, laid["id"], None, now=gone)
    assert born["rarity"] in ("raro", "epico", "lendario") and born["origin_label"] == "da Reunião dos Filhos"
    assert con.execute("SELECT COUNT(*) FROM pets WHERE user_id = ?", (user.id,)).fetchone()[0] == eggs + 1
    # ela foi embora de pé: quem ofereceu não perde nenhuma das doze
    with con:
        petdefense.collect_boss(con, row_of(con, oid), state_of(con, oid), gone + 60)
    assert len(petlair.queen_relics(con, other.id)) == len(petgear.SET_BOSS)
    # depois da Reunião e da Rainha, a página volta ao comum
    after = max(gone, start + R.STAY) + HOUR
    assert R.view(con, user.id, after) is None or not R.view(con, user.id, after)["now"]


def test_the_reunion_egg_follows_presence_at_each_fall_and_one_legendary_goes_to_someone_present(settings, people):
    """O prêmio da Reunião (03/12/2026, o dono): "se você estiver presente no momento da queda de um boss você tem 33,333%
    de chance de conseguir o ovo, se participar da queda dos 3 vai ser 100%, o baú precisa vir um único baú [...] precisa
    ter um lendário garantido que vai para alguém que estava presente". Quem saiu no meio só conta as quedas que viu, e
    quem bateu sem estar em nenhuma queda não concorre ao lendário."""
    from cardline import petchest
    from cardline import petreunion as R
    con, *_ = people
    start = R.next_start(T0)
    rv = R.spec(start)
    falls = [start + 3000, start + 1200, start + 2000]  # o Escudo, o Curandeiro e o Golpe
    (full, fid), (part, pid_), (late, lid) = _crowd_at(settings, con, rv["place"], 3, start)
    with con:
        for k, slot in enumerate(rv["slots"]):
            con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, done, sync_v) VALUES (?, ?, 0, 100, ?, ?, ?, 1)",
                        (slot, rv["place"], petdefense._iso(start), petdefense._iso(rv["end"]), falls[k]))
            for u, p_, dmg in ((full, fid, 50.0), (part, pid_, 30.0), (late, lid, 20.0)):
                con.execute("INSERT INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos) VALUES (?, ?, ?, ?, 0)", (slot, u.id, p_, dmg))
        # as rodadas de cada um: a primeira do começo ao fim; a segunda sai depois da queda do Curandeiro; a terceira bate
        # entre as quedas, sem estar em nenhuma
        for ts in range(int(start), int(falls[0]) + 1, 100):
            R.seen(con, rv, full.id, ts)
        for ts in range(int(start), int(falls[1]) + 100, 100):
            R.seen(con, rv, part.id, ts)
        for ts in range(int(falls[1]) + 300, int(falls[2]) - 300, 100):
            R.seen(con, rv, late.id, ts)
    assert R.presence(con, rv, full.id) == [True, True, True]
    assert R.presence(con, rv, part.id) == [False, True, False]
    assert R.presence(con, rv, late.id) == [False, False, False]
    # antes do fim (a última queda mais a conta do dano), nada sai
    # as quedas de cada bichinho, como `play` as conta rodada a rodada (no estado da defesa da conta, no lugar)
    with con:
        for u, n in ((full, 7.4), (part, 2.2)):
            d = con.execute("SELECT state FROM pet_defense WHERE user_id = ? AND place = ?", (u.id, rv["place"])).fetchone()
            st_ = (json.loads(d["state"]) if d else {}) | {"boss_falls": {f"reuniao:{rv['rslot']}": n}}
            con.execute("INSERT INTO pet_defense(user_id, place, state, updated_at) VALUES (?, ?, ?, '') ON CONFLICT(user_id, place)"
                        " DO UPDATE SET state = excluded.state", (u.id, rv["place"], json.dumps(st_)))
    early = R.due(con, rv) - 1
    with con:
        assert not petdefense.collect_boss(con, row_of(con, fid), state_of(con, fid), early)
    later = R.due(con, rv) + 1
    boxes = {}
    for u, p_ in ((full, fid), (part, pid_), (late, lid)):
        with con:
            st = state_of(con, p_)
            petdefense.collect_boss(con, row_of(con, p_), st, later)
            pet._save(con, row_of(con, p_), st, later)
            petdefense.collect_boss(con, row_of(con, p_), state_of(con, p_), later + HOUR)  # de novo: não paga duas vezes
        rows = con.execute("SELECT kind, data FROM pet_chests WHERE user_id = ? AND kind = 'reuniao'", (u.id,)).fetchall()
        assert len(rows) == 1  # um baú só, com os três irmãos
        boxes[u.id] = json.loads(rows[0]["data"])
        assert petchest.pending(con, u.id)[rv["place"]]["bosses"] == [{"kind": "reuniao", "tier": petchest._tier(con, u.id, boxes[u.id])}]
    assert boxes[full.id]["present"] == 3 and boxes[full.id]["egg_chance"] == 1 and boxes[full.id]["egg"]
    assert boxes[part.id]["present"] == 1 and boxes[part.id]["egg_chance"] == pytest.approx(1 / 3, abs=.001)
    assert boxes[late.id].get("present", 0) == 0 and not boxes[late.id].get("egg")
    assert all(len(b["bros"]) == 3 and all(x["fell"] for x in b["bros"]) for b in boxes.values())  # o prêmio de cada irmão continua pelo dano
    # o lendário: um só, para quem estava em alguma queda
    winners = [r["user_id"] for r in con.execute("SELECT user_id FROM pet_reunion WHERE rslot = ? AND legend = 1", (rv["rslot"],))]
    assert len(winners) == 1 and winners[0] in (full.id, part.id)
    legend = con.execute("SELECT user_id, rarity FROM pet_gear WHERE source = ?", (f"reuniao:lendario:{rv['rslot']}",)).fetchall()
    assert [(r["user_id"], r["rarity"]) for r in legend] == [(winners[0], "lendario")] and boxes[winners[0]]["legend"]
    assert petchest._tier(con, winners[0], boxes[winners[0]]) == "lendario"
    # o relato, igual no diário de todos, com a parte de cada um no fim
    names = {u.id: row_of(con, p_)["name"] for u, p_ in ((full, fid), (part, pid_), (late, lid))}
    tales = {u.id: con.execute("SELECT text FROM pet_events WHERE user_id = ? AND ref = ?", (u.id, f"reuniao-relato:{rv['rslot']}")).fetchone()[0]
             for u in (full, part, late)}
    for uid, tale in tales.items():
        assert "3 bichinhos lutaram." in tale
        assert f"Quem mais participou: {names[full.id]} (50% da participação), {names[part.id]} (30% da participação) e {names[late.id]} (20% da participação)." in tale
        assert f"Quem mais caiu: {names[full.id]} (7 vezes) e {names[part.id]} (2 vezes)." in tale
        assert f"O lendário da Rainha foi para {names[winners[0]]}." in tale
    assert tales[part.id].endswith(f"{names[part.id]}: 30% da participação, 0 combos, caiu 2 vezes.")
    assert tales[late.id].endswith(f"{names[late.id]}: 20% da participação, 0 combos.")  # sem a conta das rodadas, o relato não inventa


def test_a_guaranteed_item_enters_a_full_gear_chest(settings, people):
    """O lendário garantido da Reunião não vira pó com o baú de itens cheio (`force`); o item comum vira, como sempre."""
    con, boss, *_ = people
    rng = random.Random(3)
    with con:
        for _ in range(petgear.chest(con, boss.id)):
            con.execute("INSERT INTO pet_gear(user_id, kind, shape, rarity, level, seed, found_at, pet_id) VALUES (?, 'elmo', 0, 'raro', 1, 1, 'x', NULL)",
                        (boss.id,))
        assert petgear.add(con, boss.id, petgear.make(rng, 5) | {"rarity": "raro"}, "teste", T0) is None
        assert petgear.add(con, boss.id, petgear.make(rng, 5) | {"rarity": "lendario"}, "teste", T0, force=True)


def test_worn_items_do_not_take_a_chest_place(settings, people):
    """O item vestido não conta no limite do baú (08/12/2026, o dono): com o baú cheio de guardados, um item novo ainda
    vira pó; mas com o vestido fora da conta há lugar. Tirar o vestido pode passar do limite, sem perder nada."""
    con, boss, *_ = people
    rng = random.Random(3)
    cap = petgear.chest(con, boss.id)
    with con:
        pet = con.execute("SELECT id FROM pets WHERE user_id = ? LIMIT 1", (boss.id,)).fetchone()
        for i in range(cap - 1):
            con.execute("INSERT INTO pet_gear(user_id, kind, shape, rarity, level, seed, found_at, pet_id) VALUES (?, 'elmo', 0, 'raro', 1, 1, 'x', NULL)",
                        (boss.id,))
        for k in ("elmo", "botas", "luvas"):
            con.execute("INSERT INTO pet_gear(user_id, kind, shape, rarity, level, seed, found_at, pet_id) VALUES (?, ?, 0, 'raro', 1, 1, 'x', ?)",
                        (boss.id, k, pet["id"] if pet else 1))
    assert petgear.stored(con, boss.id) == cap - 1 and not petgear.full(con, boss.id)
    assert petgear.add(con, boss.id, petgear.make(rng, 5) | {"rarity": "raro"}, "teste", T0)  # coube: os vestidos não contam
    assert petgear.full(con, boss.id)
    with con:
        con.execute("UPDATE pet_gear SET pet_id = NULL WHERE pet_id IS NOT NULL AND user_id = ?", (boss.id,))
    assert petgear.stored(con, boss.id) == cap + 3 and petgear.full(con, boss.id)  # passou do limite e nada sumiu


def test_the_egg_chest_migrates(settings):
    con = db.connect(settings.db_path)
    con.execute("DROP TABLE pet_eggs")
    con.execute("PRAGMA user_version = 74")
    con.commit()
    con.close()
    con = db.connect(settings.db_path)
    assert {"origin", "seed", "odds", "hatched", "pet_id"} <= {r[1] for r in con.execute("PRAGMA table_info(pet_eggs)")}


def test_the_crystal_makes_a_chest_shine_like_a_legendary(settings, people):
    """O cristal de memória (03/12/2026, o dono: "um dos itens mega importante [...] mais próximo de um item lendário"):
    o baú que traz um cristal brilha como o lendário."""
    from cardline import petchest
    con, boss, *_ = people
    assert petchest._tier(con, boss.id, {"mats": {"cristal": 1}}) == "lendario"
    assert petchest._tier(con, boss.id, {"mats": {"po": 50}}) is None


def test_the_reunion_presence_migrates(settings):
    con = db.connect(settings.db_path)
    con.execute("DROP TABLE pet_reunion")
    con.execute("CREATE TABLE pet_reunion (rslot INTEGER NOT NULL, user_id INTEGER NOT NULL, focus TEXT, warned INTEGER NOT NULL DEFAULT 0,"
                " paid INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (rslot, user_id))")
    con.execute("PRAGMA user_version = 73")
    con.commit()
    con.close()
    con = db.connect(settings.db_path)
    assert {"seen", "legend"} <= {r[1] for r in con.execute("PRAGMA table_info(pet_reunion)")}


def test_the_reunion_in_the_square_shows_the_free_fight(settings, people, monkeypatch):
    """A Reunião de terça (08/12/2026) é na Praça, onde a defesa também oferece os gestos do intervalo (`petintent`): a
    reprise da luta solta (os caminhos em listas, não em monstrinhos) não abre a pausa dos gestos, e a defesa responde com
    ela, sem gesto oferecido."""
    from datetime import datetime, timezone
    from cardline import petreunion as R
    con, *_ = people
    start = R.next_start(T0)
    monkeypatch.setattr(R, "HOSTS", {datetime.fromtimestamp(start, timezone.utc).isoformat(): "praca"})
    assert R.spec(start)["place"] == "praca"
    (user, _), _ = _crowd_at(settings, con, "praca", 2, start)
    view = petdefense.view(con, user, start + petdefense.LEVEL_TIME + 1)["defense"]
    assert view["replay"]["free"] and view["reunion"]["now"] and view["intent_offer"] is None


def test_the_account_arranges_its_own_team_on_the_posts_of_the_place(settings, people, monkeypatch):
    """A arrumação do time (02/12/2026, o dono: "seleciona o personagem e seleciona o local, ou quando não tem nenhum
    selecionando é o próprio que vai"): nos lugares com posto, a conta escolhe o posto de cada um do time dela; quem
    estava lá troca de lugar. Sem arrumação, o time sai igual ao de antes, e a sobrevivência não tem posto."""
    con, boss, _, third = people
    day = T0 + 13 * HOUR  # de dia: acordados
    mine = pet.hatch(con, third.id, None, "Brasa", now=T0)
    helper = pet.hatch(con, boss.id, None, "Gota", now=T0)
    with con:  # a conta da Brasa dá o nível da sala (a dona da casa): a arrumação dela é a que vale na sala de todos
        petdefense.store(con, petdefense.load(con, third.id, "forte") | {"level": 3, "best": 2}, T0)
    real = petdefense.simulate  # a sala sempre passa: ninguém fica no muro, e a Brasa segue à frente (este teste é dos postos)
    monkeypatch.setattr(petdefense, "simulate", lambda *a, **k: real(*a, **k) | {"passed": True})
    for pid, u in ((mine, third), (helper, boss)):
        patch_state(con, pid, **WELL, xp=pet.xp_for(30))
        pet.act(con, u.id, "ir", "forte", now=T0 + 12 * HOUR)

    def squad():
        return petdefense.team(con, row_of(con, mine), state_of(con, mine), day)

    # sem arrumação: a ordem do time, sem posto marcado (a assinatura e os sorteios ficam os de antes)
    before = squad()
    assert [f["pet"] for f in before] == [mine, helper] and not any("post" in f for f in before)
    assert "@" not in petdefense.signature(before)
    d = petdefense.view(con, third, day)["defense"]
    assert d["arrange"] and [t["slot"] for t in d["team"]] == [0, 1]
    assert [(p["slot"], p["at"], p["pet"]) for p in d["posts"]] == [
        (k, petdefense.post_at("forte", k), [mine, helper, None, None][k]) for k in range(len(petdefense.SLOTS))]

    # sem bichinho escolhido, o próprio vai para o posto
    assert petdefense.set_post(con, third.id, None, 2, day) == {"pet": mine, "slot": 2, "place": "forte"}
    after = squad()
    assert {f["pet"]: f["post"] for f in after} == {mine: 2, helper: 1}
    assert petdefense.signature(after) != petdefense.signature(before)
    d = petdefense.view(con, third, day)["defense"]
    assert {t["pet"]: (t["slot"], t["at"]) for t in d["team"]} == {mine: (2, petdefense.post_at("forte", 2)), helper: (1, petdefense.post_at("forte", 1))}
    assert [p["pet"] for p in d["posts"]] == [None, helper, mine, None]
    # o ajudante no posto ocupado: os dois trocam
    petdefense.set_post(con, third.id, helper, 2, day)
    assert {f["pet"]: f["post"] for f in squad()} == {mine: 1, helper: 2}
    # a arrumação é da conta: a do ajudante continua a de sempre
    theirs = petdefense.team(con, row_of(con, helper), state_of(con, helper), day)
    assert [f["pet"] for f in theirs] == [helper, mine] and not any("post" in f for f in theirs)
    # de volta à ordem de antes, o time fica sem posto marcado, como antes
    petdefense.set_post(con, third.id, None, 0, day)
    petdefense.set_post(con, third.id, helper, 1, day)
    assert not any("post" in f for f in squad()) and "@" not in petdefense.signature(squad())

    # o posto muda a rodada: sozinho e fraco, mais para trás, ele começa a bater mais tarde
    (alone,) = before[:1]
    with monkeypatch.context() as m:  # no mapa de caminho (o motor ainda o tem), o posto de trás começa a bater mais tarde
        m.setattr(petdefense, "SURVIVAL", ("bosque", "abismo"))
        first = lambda f: min(s[0] for s in petdefense.simulate("praca", 1, [f], record=True)["shots"] if s[1] == 0)  # noqa: E731
        assert first(dict(alone, post=3)) > first(alone)

    # o Forte também tem posto (em volta do cristal); a sobrevivência, não
    assert petdefense.has_posts("forte") and not petdefense.has_posts("bosque") and not petdefense.has_posts("praca")
    assert petdefense.post_at("forte", 2) == list(petdefense.FORT_SLOTS[2])

    # o que não pode
    with pytest.raises(ValueError):
        petdefense.set_post(con, third.id, None, len(petdefense.SLOTS), day)
    with pytest.raises(LookupError):
        petdefense.set_post(con, third.id, 999_999, 1, day)
    # quem saiu do time libera o posto: sem o ajudante, o próprio fica no dele
    petdefense.set_post(con, third.id, None, 3, day)
    pet.act(con, boss.id, "ir", "pico", now=day)
    assert [(f["pet"], f.get("post")) for f in squad()] == [(mine, 3)]

    # a rota: o próprio (sem `pet`) e os erros
    monkeypatch.setattr(petdefense, "view", lambda c, u, now: {"defense": {"posts": petdefense.load(c, u.id, "forte")["state"]["posts"]}})
    monkeypatch.setattr("cardline.server.time.time", lambda: day)
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, third.id))
        r = client.post("/api/pet/defense/post", json={"slot": 1})
        assert r.status_code == 200 and r.json()["result"] == {"pet": mine, "slot": 1, "place": "forte"}
        assert r.json()["defense"]["posts"] == {str(mine): 1}
        assert client.post("/api/pet/defense/post", json={"slot": 7}).status_code == 400
        assert client.post("/api/pet/defense/post", json={"pet": helper, "slot": 0}).status_code == 404  # não está no time
        pet.act(con, third.id, "ir", "bosque", now=day)
        assert client.post("/api/pet/defense/post", json={"slot": 0}).status_code == 400  # a sobrevivência não tem posto


def test_the_atelier_sells_four_chests_one_every_two_levels():
    """Os baús do ateliê (03/12/2026, o dono: "vamos criar de 120, 140 e redistribuir eles nos lvl do ateliê"): o de 80
    no nível 3, o de 100 no 5, o de 120 no 7 e o de 140 no 9; cada um maior, num nível mais alto e mais caro, e a lista do
    que cada nível abre fala de todos."""
    from cardline import petshop
    assert {size: lvl for size, (lvl, _) in petshop.CHESTS.items()} == {80: 3, 100: 5, 120: 7, 140: 9}
    prices = [price for _, price in petshop.CHESTS.values()]
    assert prices == sorted(prices) and len(set(prices)) == 4
    for size, (lvl, _) in petshop.CHESTS.items():
        assert f"baú de {size} lugares" in petshop.UNLOCKS["atelie"][lvl]


def test_the_aura_or_wings_go_around_him_with_the_trail(settings, people):
    """O que fica em volta (03/12/2026, o dono: "auras em volta dele, ou asas espectrais"): o ateliê vende as auras e as
    asas no tipo "aura", que tem um lugar só e convive com o rastro; o desenho recebe a chave em `sprite.veil`, fora do corpo."""
    from cardline import petlook
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, None, "Alado", now=T0)
    patch_state(con, pet_id, coins=200_000, place="feira")
    assert {k for k, v in petlook.LOOKS.items() if v["kind"] == "aura"} == {"aura_brasa", "aura_bolhas", "aura_estrelas", "asas_fumaca", "asas_luz",  # a primeira leva
                                                                                 "tentaculos_sombra", "tentaculos_mare", "raizes", "vagalume", "orbe", "halo"}  # a segunda
    pet.act(con, boss.id, "estilo", "comprar:estrelas", now=T0 + 1)
    pet.act(con, boss.id, "estilo", "comprar:asas_luz", now=T0 + 2)
    pet.act(con, boss.id, "estilo", "comprar:aura_brasa", now=T0 + 3)  # a aura troca as asas: um lugar só
    state = state_of(con, pet_id)
    assert state["look"] == {"rastro": "estrelas", "aura": "aura_brasa"}
    assert state["coins"] == 200_000 - 200 - 80_000 - 25_000
    sprite = pet.view(con, boss.id, boss, now=T0 + 4)["pet"]["sprite"]
    assert sprite["veil"] == "aura_brasa" and sprite["trail"] == "estrelas"
    pet.act(con, boss.id, "estilo", "usar:asas_luz", now=T0 + 5)
    pet.act(con, boss.id, "estilo", "tirar:aura", now=T0 + 6)
    assert pet.view(con, boss.id, boss, now=T0 + 7)["pet"]["sprite"]["veil"] is None


def test_the_legendary_gem_swap_draws_a_new_gem_moves_the_resonance_and_can_break_without_the_guard(settings, people, monkeypatch):
    """Trocar a pedra do lendário (o dono, 05/12/2026): a pedra nova sai sorteada entre as outras, nunca a mesma, e manda na
    ressonância; o único continua o mesmo. Paga com a comida rara do elemento da pedra de agora, cristais e moedas; na
    falha, as pedras de proteção seguram, e sem elas o item parte."""
    con, boss, *_ = people
    gota = pet.hatch(con, boss.id, None, "Gota", now=T0)
    el, now_gem = "mare", "brasa"
    with con:
        con.execute("UPDATE pets SET element = ? WHERE id = ?", (el, gota))
    patch_state(con, gota, coins=100_000, items={pet.RARE_OF[now_gem]: 2 * petgear.GEM_FOOD})
    with con:
        petgear.give(con, boss.id, "cristal", 3 * petgear.GEM_CRYSTALS)
        petgear.give(con, boss.id, "pedra", petgear.GEM_GUARD)
        item = petgear.uniquify({"kind": "luvas", "shape": 0, "rarity": "lendario", "level": 50, "element": None, "seed": 3})
        assert item["element"] == petunique.UNIQUES[item["effect"]]["element"]  # o único nasce com a pedra da lore
        item_id = petgear.add(con, boss.id, item | {"element": now_gem}, "teste", T0)
    key = petgear.effect(petgear.own(con, boss.id, item_id))
    res = petunique.scale(petunique.UNIQUES[key]["res"], petunique.STRENGTH)
    assert res not in petgear.effect_mods(petgear.own(con, boss.id, item_id), "pvp", el)  # a pedra da Brasa num bichinho da Maré
    # a falha protegida: o item fica, a pedra não muda, e as dez pedras se vão
    monkeypatch.setattr(petgear, "ROLL", lambda: .99)
    out = pet.act(con, boss.id, "trocar_pedra", f"{item_id}:proteger", now=T0 + 1)
    assert "seguraram" in out["text"] and petgear.own(con, boss.id, item_id)["element"] == now_gem
    assert petgear.mats(con, boss.id)["pedra"] == 0
    # dá certo: a pedra nova sai do sorteio entre as outras cinco (aqui, a Maré), e liga a ressonância; o único é o mesmo
    pool = petgear.gem_info(petgear.own(con, boss.id, item_id))["pool"]
    assert now_gem not in pool and len(pool) == len(petgear.GEMS) - 1
    rolls = iter((0.0, (pool.index(el) + .5) / len(pool)))
    monkeypatch.setattr(petgear, "ROLL", lambda: next(rolls))
    pet.act(con, boss.id, "trocar_pedra", str(item_id), now=T0 + 2)
    after = petgear.own(con, boss.id, item_id)
    assert after["element"] == el and petgear.effect(after) == key
    assert res in petgear.effect_mods(after, "pvp", el)
    assert petgear.colors(after)[3] == petgear.GEMS[el]  # a cor da pedra segue o elemento
    assert state_of(con, gota)["items"][pet.RARE_OF[now_gem]] == 0  # pagou com a comida da pedra de antes
    assert petgear.mats(con, boss.id)["cristal"] == petgear.GEM_CRYSTALS
    with pytest.raises(ValueError, match="pede"):  # a próxima troca paga com a comida da Maré, que ele não tem
        pet.act(con, boss.id, "trocar_pedra", str(item_id), now=T0 + 3)
    # a falha sem proteção, no azar: o lendário se parte
    patch_state(con, gota, items={pet.RARE_OF[el]: petgear.GEM_FOOD})
    rolls = iter((.99, 0.0))  # falha, e no sorteio da quebra, parte
    monkeypatch.setattr(petgear, "ROLL", lambda: next(rolls))
    out = pet.act(con, boss.id, "trocar_pedra", str(item_id), now=T0 + 4)
    assert "partiu" in out["text"] and not con.execute("SELECT 1 FROM pet_gear WHERE id = ?", (item_id,)).fetchone()


def test_the_unique_gem_conversion_keeps_the_resonance_of_who_had_it(tmp_path):
    """A conversão (esquema 81): a pedra de cada único vira o elemento da lore dele, e o lendário comum fica como está."""
    path = tmp_path / "antigo.db"
    db.connect(path).close()
    raw = sqlite3.connect(path)
    raw.executescript("""
        INSERT INTO users(id, email, name, created_at) VALUES (7, 'x@teste.dev', 'X', '2026-12-01');
        INSERT INTO pet_gear(user_id, kind, shape, rarity, level, element, seed, effect, found_at) VALUES
            (7, 'luvas', 2, 'lendario', 10, 'folha', 1, 'punhos_magma', '2026-12-01'),
            (7, 'luvas', 1, 'epico', 10, 'folha', 2, NULL, '2026-12-01');
        PRAGMA user_version = 80;""")
    raw.close()
    con = db.connect(path)
    gems = [r[0] for r in con.execute("SELECT element FROM pet_gear ORDER BY seed")]
    assert gems == ["brasa", "folha"] and con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION >= 81
    db.connect(path).close()  # pode rodar de novo


def test_the_refine_guard_against_going_back_costs_stones_only_on_failure(settings, people, monkeypatch):
    """A pedra contra a volta (o dono, 05/12/2026): o refino vai até o +50 e, marcada, a falha gasta tantas pedras quanto
    o + que se tenta e o item fica no + de agora; dando certo, não gasta nada; sem pedras bastantes, volta como antes.
    Do +16 em diante a regra é a mesma: o poder e as forças crescem. Desde 20/12/2026 (o dono: "mais um checkbox pra
    pedra segurar também o nível", com a forja do +12 levando 80 tentativas) ela vale do +10 em diante, onde a pedra
    da quebra também vale; antes do +10, a falha volta um, marcada ou não."""
    con, boss, *_ = people
    gota = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, gota, coins=10_000_000)
    with con:
        petgear.give(con, boss.id, "po", 100_000)
        petgear.give(con, boss.id, "pedra", 100)
        item_id = petgear.add(con, boss.id, {"kind": "luvas", "shape": 0, "rarity": "raro", "level": 50, "element": None, "seed": 3},
                              "teste", T0)
        con.execute("UPDATE pet_gear SET refine = 6 WHERE id = ?", (item_id,))
    item = lambda: petgear.own(con, boss.id, item_id)
    stones = lambda: petgear.mats(con, boss.id)["pedra"]
    assert petgear.REGRESS_FROM == petgear.REFINE_BREAK == 10
    assert petgear.refine_info(item())["guard"] is None
    monkeypatch.setattr(petgear, "ROLL", lambda: .99)
    pet.act(con, boss.id, "forjar", f"{item_id}:volta", now=T0 + 1)  # antes do +10, a falha volta um, sem gastar
    assert item()["refine"] == 5 and stones() == 100
    with con:
        con.execute("UPDATE pet_gear SET refine = 8 WHERE id = ?", (item_id,))
    assert petgear.refine_info(item())["guard"] is None  # o +9 ainda não
    with con:
        con.execute("UPDATE pet_gear SET refine = 9 WHERE id = ?", (item_id,))
    assert petgear.refine_info(item())["guard"] == 10  # o +10: dez pedras
    # o caso do dono: o +11 tentando o +12, as duas marcadas. Falhou: uma pedra segura o item, 12 seguram o +11
    with con:
        con.execute("UPDATE pet_gear SET refine = 11 WHERE id = ?", (item_id,))
    out = pet.act(con, boss.id, "forjar", f"{item_id}:pedra:volta", now=T0 + 2)
    assert item()["refine"] == 11 and stones() == 100 - 1 - 12 and "seguraram o +11" in out["text"]
    out = pet.act(con, boss.id, "forjar", f"{item_id}:volta", now=T0 + 3)  # só a da volta: o item não partiu (.99), fica no +11
    assert item()["refine"] == 11 and stones() == 87 - 12 and "seguraram o +11" in out["text"]
    pet.act(con, boss.id, "forjar", f"{item_id}:pedra", now=T0 + 4)  # só a da quebra: segura o item, e ele volta um
    assert item()["refine"] == 10 and stones() == 74
    with con:
        con.execute("UPDATE pet_gear SET refine = 15 WHERE id = ?", (item_id,))
    at15 = (petgear.pct(item()), petgear.power(item()))
    monkeypatch.setattr(petgear, "ROLL", lambda: 0.0)
    pet.act(con, boss.id, "forjar", f"{item_id}:volta", now=T0 + 5)
    assert item()["refine"] == 16 and stones() == 74  # deu certo: nada se gasta
    assert petgear.pct(item())["forca"] > at15[0]["forca"] and petgear.power(item()) == at15[1]  # o refino soma nas forças, nunca no poder
    assert petgear.refine_info(item())["guard"] == 17
    monkeypatch.setattr(petgear, "ROLL", lambda: .99)
    out = pet.act(con, boss.id, "forjar", f"{item_id}:pedra:volta", now=T0 + 6)  # as duas: uma segura o item, 17 seguram o +
    assert item()["refine"] == 16 and stones() == 74 - 1 - 17 and "seguraram o +16" in out["text"]
    with con:
        con.execute("UPDATE pet_mats SET n = 10 WHERE user_id = ? AND key = 'pedra'", (boss.id,))
    pet.act(con, boss.id, "forjar", f"{item_id}:pedra:volta", now=T0 + 7)  # sem as 17, a pedra da quebra segura e ele volta um
    assert item()["refine"] == 15 and stones() == 9
    with con:
        con.execute("UPDATE pet_gear SET refine = ? WHERE id = ?", (petgear.REFINE_MAX, item_id))
    assert petgear.refine_info(item()) is None


def test_the_smith_varies_the_level_around_what_the_pet_wears_and_marks_the_upgrade(settings, people):
    """O ferreiro (07/12/2026, o dono: "hoje praticamente todos estão vindo como upgrade; faz uma porcentagem só vir"):
    o nível parte do que o bichinho veste no mesmo lugar, só uma parte passa, e a loja e a encomenda mostram a seta."""
    import random
    top, worn = 1_200, 600
    levels = [petshop.smith_level(random.Random(i), top, worn) for i in range(4_000)]
    share = sum(lv > worn for lv in levels) / len(levels)
    assert abs(share - petshop.SMITH_UP) < .03 and max(levels) <= top and min(levels) >= int(worn * petshop.SMITH_LOW)
    assert len(set(levels)) > 300  # alterna os níveis
    order = [petshop.smith_level(random.Random(i), top, worn, petshop.ORDER_UP) for i in range(4_000)]
    assert abs(sum(lv > worn for lv in order) / len(order) - petshop.ORDER_UP) < .03
    assert all(petshop.smith_level(random.Random(i), top, top) <= top for i in range(200))  # no teto, nada passa
    assert all(petshop.smith_level(random.Random(i), top, w) > .84 * top for i in range(200) for w in (None, 1, 299))  # o lugar vazio (ou o item do começo), perto do teto
    # o resto do estoque (o tipo, a raridade) não muda com o que ele veste
    a, b = petshop.stock(1, "2027-01-01", top, 5), petshop.stock(1, "2027-01-01", top, 5, {k: 900 for k in petgear.KINDS})
    assert [(i["kind"], i["rarity"], i["seed"]) for i in a] == [(i["kind"], i["rarity"], i["seed"]) for i in b]
    # a loja e a encomenda levam a seta
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Malho", now=T0)
    patch_state(con, pid, coins=10_000_000, xp=pet.xp_for(100), place=pet.SHOP)
    cap = petgear.CAP_K * 100
    _defense_record(con, boss.id, 10_000)  # a defesa longe: o teto do bichinho manda
    with con:
        for n, kind in enumerate(petgear.KINDS):
            item_id = petgear.add(con, boss.id, petgear.make(random.Random(n), cap // 2) | {"kind": kind, "level": cap // 2}, "teste", T0)
            con.execute("UPDATE pet_gear SET pet_id = ? WHERE id = ?", (pid, item_id))
    smith = pet.market(con, boss.id, now=T0)["smith"]
    assert all(i["worn_level"] == cap // 2 and i["upgrade"] == (i["level"] > cap // 2) for i in smith)
    assert all(cap // 2 * petshop.SMITH_LOW - 1 <= i["level"] <= cap for i in smith)
    with con:
        con.execute("INSERT INTO pet_mats(user_id, key, n) VALUES (?, 'loja:ferreiro', 3)", (boss.id,))
    got = pet.act(con, boss.id, "encomenda", "luvas::praca", now=T0 + 1)["order_item"]
    assert got["worn_level"] == cap // 2 and got["upgrade"] == (got["level"] > cap // 2)


def test_the_acai_has_the_epic_color_without_changing_where_it_comes_from():
    """O açaí (07/12/2026, o dono: "o efeito dele é forte pra ficar como raro"): a cor de épico; a chance de achar é a mesma."""
    assert pet.ITEMS["acai"]["rarity"] == "epica" and "acai" not in pet.RARE_OF.values() and "acai" not in petshop.food_prices()


def test_residents_rest_at_home_in_8h_or_4h_with_the_rest_items_and_the_reserve_stays_frozen(settings, people):
    """A sugestão #42 da caixa (07/12/2026, o dono: "8 h e 4 h"): o morador descansa no rancho, a energia enche de 0 a 100
    em 8 h sem item e em 4 h com os itens de descanso no teto; quem vem do rancho para ser o ativo chega descansado; na
    reserva o tempo continua parado."""
    from cardline import petranch
    con, boss, *_ = people
    main = pet.hatch(con, boss.id, None, "Chefe", now=T0)
    patch_state(con, main, **WELL, xp=pet.xp_for(40), level=40, items={"biscoito": 50})
    def stash(name):
        with con:
            cur = con.execute("INSERT INTO pets(user_id, name, game, run_id, element, seed, born_at, state, updated_at, place, stash)"
                              " SELECT user_id, ?, game, run_id, 'brasa', seed + 1, born_at, state, updated_at, 'rancho', ? FROM pets WHERE id = ?",
                              (name, pet._iso(T0), main))
        patch_state(con, cur.lastrowid, xp=0, level=1, items={}, energy=0.0)
        return cur.lastrowid
    worker, idle = stash("Faísca"), stash("Parado")
    pet.act(con, boss.id, "morador", f"por:{worker}", now=T0 + 1)
    assert petranch.rest_hours(1.0) == 8.0 and petranch.rest_hours(petranch.REST_MAX) == pytest.approx(4.0)
    assert 4.0 < petranch.rest_hours(1.3) < 8.0
    patch_state(con, main, **WELL, at=T0 + 4 * HOUR)
    view = pet.view(con, boss.id, boss, now=T0 + 1 + 4 * HOUR)
    assert state_of(con, worker)["energy"] == pytest.approx(50.0)  # metade das 8 h
    assert state_of(con, idle)["energy"] == 0.0  # a reserva não descansa
    assert next(r for r in view["pet"]["residents"]["list"] if r["id"] == worker)["energy"] == 50
    assert view["pet"]["residents"]["rest_h"] == 8.0
    # a troca paga o descanso até agora: quem vem do rancho chega com a energia do tempo que passou, sem abrir a página antes
    pet.swap(con, boss.id, worker, now=T0 + 1 + 8 * HOUR)
    assert state_of(con, worker)["energy"] == pytest.approx(100.0, abs=.5)
    # com a cama, a rede e a nuvem no teto, 2 h enchem metade
    assert petranch.effects([["cama", 3], ["rede", 3], ["nuvem", 3]], None)["rest"] == petranch.REST_MAX
    pet.act(con, boss.id, "morador", f"por:{main}", now=T0 + 2 + 8 * HOUR)
    patch_state(con, main, energy=0.0)
    patch_state(con, worker, **WELL, home=[["cama", 3], ["rede", 3], ["nuvem", 3]], at=T0 + 2 + 10 * HOUR)
    pet.view(con, boss.id, boss, now=T0 + 2 + 10 * HOUR)
    assert state_of(con, main)["energy"] == pytest.approx(50.0, abs=.5)


def test_the_pet_forgotten_at_the_feira_goes_back_alone_to_where_it_was(settings, people):
    """A feira esquecida (07/12/2026, o dono): meia hora sem comprar e ele volta sozinho para o lugar de onde veio, na hora
    em que deu o tempo; cada compra recomeça a conta; dormindo, espera acordar."""
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Feirante", now=T0)
    patch_state(con, pid, **WELL, coins=50_000, xp=pet.xp_for(12))
    pet.act(con, boss.id, "ir", "praca", now=T0 + 1)
    pet.act(con, boss.id, "ir", "feira", now=T0 + 2)
    assert state_of(con, pid)["shopping"] == {"from": "praca", "at": T0 + 2}
    pet.act(con, boss.id, "comprar", "biscoito", now=T0 + 20 * 60)  # a compra recomeça a conta
    assert state_of(con, pid)["shopping"]["at"] == T0 + 20 * 60
    pet.view(con, boss.id, boss, now=T0 + 45 * 60)
    assert state_of(con, pid)["place"] == "feira"
    pet.view(con, boss.id, boss, now=T0 + 55 * 60)
    st = state_of(con, pid)
    assert st["place"] == "praca" and "shopping" not in st and st["stay"]["at"] == T0 + 50 * 60
    assert any("cansou de esperar na feira e voltou sozinho para a praça" in t for t in diary(con, pid))
    assert any("voltou sozinho para a praça" in t for t in notes(con, boss.id))
    # saiu da feira pelas mãos do dono: a conta some e ele não volta para lá
    pet.act(con, boss.id, "ir", "feira", now=T0 + 2 * HOUR)
    pet.act(con, boss.id, "ir", "rancho", now=T0 + 2 * HOUR + 60)
    pet.view(con, boss.id, boss, now=T0 + 3 * HOUR)
    assert state_of(con, pid)["place"] == "rancho" and "shopping" not in state_of(con, pid)
    # dormindo na feira: volta quando acorda
    pet.act(con, boss.id, "ir", "feira", now=T0 + 4 * HOUR)
    patch_state(con, pid, sleep_until=T0 + 6 * HOUR, energy=10.0)
    pet.view(con, boss.id, boss, now=T0 + 5 * HOUR)
    assert state_of(con, pid)["place"] == "feira"
    pet.view(con, boss.id, boss, now=T0 + 6 * HOUR + 60)
    assert state_of(con, pid)["place"] == "rancho" and state_of(con, pid)["stay"]["at"] == T0 + 6 * HOUR


def _legend(con, user_id, kind, seed, quality=None):
    """Um lendário no baú, com a qualidade escolhida (None: a do sorteio)."""
    item = petgear.uniquify({"kind": kind, "shape": 0, "rarity": "lendario", "level": 50, "element": None, "seed": seed})
    item_id = petgear.add(con, user_id, item, "teste", T0)
    if quality is not None:
        con.execute("UPDATE pet_gear SET quality = ? WHERE id = ?", (json.dumps(quality), item_id))
    return item_id


def test_legendary_attribute_quality_rolls_scales_the_bonus_and_keeps_old_legendaries_at_fifty(settings, people):
    """A qualidade dos atributos (o dono, 07/12/2026): cada atributo do lendário sorteia 0, 25, 50, 75 ou 100, que multiplica
    a porcentagem dele; a média fica no valor de antes; o lendário de antes (sem a coluna) vale 50 em todos; o refino
    multiplica o valor já com a qualidade; as outras raridades não têm qualidade; o cubo que sobe ao lendário sorteia."""
    rolls = Counter(q for s in range(3000) for q in petgear.roll_quality(
        {"kind": "luvas", "rarity": "lendario", "seed": s}).values())
    assert set(rolls) == set(petgear.QUALITY) and max(rolls.values()) / min(rolls.values()) < 1.15  # as cinco, por igual
    assert sum(k * n for k, n in ((petgear.QUALITY[q], n) for q, n in rolls.items())) / sum(rolls.values()) == pytest.approx(1, abs=.01)
    con, boss, *_ = people
    pet.hatch(con, boss.id, None, "Gota", now=T0)
    with con:
        old = _legend(con, boss.id, "luvas", 5)
        con.execute("UPDATE pet_gear SET quality = NULL WHERE id = ?", (old,))  # o lendário de antes
        top = _legend(con, boss.id, "luvas", 6)
        main = petgear.KINDS["luvas"]["stat"]
        extras = [s for s, _ in petgear.stats_of(petgear.own(con, boss.id, top))][1:]
        con.execute("UPDATE pet_gear SET quality = ? WHERE id = ?", (json.dumps({main: 100, **dict.fromkeys(extras, 0)}), top))
    before = petgear.pct(petgear.own(con, boss.id, old))
    assert before[main] == pytest.approx(petgear.PCT["lendario"]) and len(before) == 4  # 60% e as três a mais, 30%
    assert all(v == pytest.approx(petgear.PCT["lendario"] / 2) for s, v in before.items() if s != main)
    best = petgear.pct(petgear.own(con, boss.id, top))
    assert best[main] > before[main] and all(best[s] < petgear.PCT["lendario"] / 2 for s in extras)
    with con:
        con.execute("UPDATE pet_gear SET refine = 10 WHERE id = ?", (top,))
    assert petgear.pct(petgear.own(con, boss.id, top))[main] == pytest.approx(best[main] * (1 + 10 * petgear.REFINE_STAT))
    view = {i["id"]: i for i in pet.chest(con, boss.id, now=T0)["items"]}
    assert view[old]["quality"] == {"overall": 50, "perfect": False}
    assert {b["stat"]: b["quality"] for b in view[top]["bonus"]} == {main: 100, **dict.fromkeys(extras, 0)}
    epic = petgear.describe(dict(petgear.own(con, boss.id, old)) | {"rarity": "epico"})
    assert epic["quality"] is None and all("quality" not in b for b in epic["bonus"])
    # o cubo do épico ao lendário: a qualidade sai do sorteio da semente (o mesmo item, a mesma qualidade)
    with con:
        ids = [petgear.add(con, boss.id, {"kind": "botas", "shape": 0, "rarity": "epico", "level": 40, "element": None, "seed": 70 + k},
                           "teste", T0) for k in range(3)]
        petgear.give(con, boss.id, "cristal", petgear.CUBE_COST["epico"])
    pet.act(con, boss.id, "cubo", str(ids[0]), now=T0 + 1)
    up = petgear.own(con, boss.id, ids[0])
    assert up["rarity"] == "lendario" and json.loads(up["quality"]) == petgear.roll_quality(dict(up))


def test_assimilation_moves_one_attribute_quality_consumes_the_donor_and_refuses_what_it_should(settings, people):
    """A assimilação (o dono, 07/12/2026): um lendário do mesmo tipo, fora de uso, some, e a qualidade de um atributo dele,
    maior, passa para o mesmo atributo do receptor; o resto do receptor fica; não falha; gasta moedas, pó e cristais. Recusa
    tipo diferente, qualidade igual ou menor, atributo que um dos dois não tem, doador vestido e falta de recurso, sem
    gastar nada. A peça com tudo no 100 é perfeita."""
    con, boss, *_ = people
    gota = pet.hatch(con, boss.id, None, "Gota", now=T0)
    main = petgear.KINDS["elmo"]["stat"]
    with con:
        target = _legend(con, boss.id, "elmo", 11)
        stats = [s for s, _ in petgear.stats_of(petgear.own(con, boss.id, target))]
        con.execute("UPDATE pet_gear SET quality = ?, refine = 7, level = 300 WHERE id = ?",
                    (json.dumps({main: 50, **dict.fromkeys(stats[1:], 100)}), target))
        giver = _legend(con, boss.id, "elmo", 12, dict.fromkeys(petgear.STATS, 100))
        weak = _legend(con, boss.id, "elmo", 13, dict.fromkeys(petgear.STATS, 25))
        other = _legend(con, boss.id, "luvas", 14, dict.fromkeys(petgear.STATS, 100))
    cost = petgear.assimilate_cost(True, 100)
    assert cost == {"po": 16 * petgear.ASSIM_PO, "coins": 16 * petgear.ASSIM_COINS, "crystals": petgear.ASSIM_CRYSTALS}
    assert petgear.assimilate_cost(False, 25)["crystals"] == petgear.ASSIM_CRYSTALS == 2  # o cristal é o mesmo em toda assimilação
    assert petgear.assimilate_cost(False, 100)["po"] == cost["po"] // 2  # a principal pede o dobro
    view = {i["id"]: i for i in pet.chest(con, boss.id, now=T0)["items"]}
    opts = view[target]["assimilate"]
    assert {(o["donor"], o["stat"]) for o in opts} == {(giver, main)}  # só o que sobe: o fraco e o de outro tipo não doam
    assert opts[0]["from"] == 50 and opts[0]["to"] == 100 and opts[0]["to_pct"] > opts[0]["from_pct"] and opts[0]["cost"] == cost
    # sem recurso: nada muda
    with pytest.raises(ValueError, match="moedas"):
        pet.act(con, boss.id, "assimilar", f"{target}:{giver}:{main}", now=T0 + 1)
    patch_state(con, gota, coins=cost["coins"])
    with con:
        petgear.give(con, boss.id, "po", cost["po"])
    with pytest.raises(ValueError, match="crista"):
        pet.act(con, boss.id, "assimilar", f"{target}:{giver}:{main}", now=T0 + 2)
    assert con.execute("SELECT 1 FROM pet_gear WHERE id = ?", (giver,)).fetchone() and petgear.mats(con, boss.id)["po"] == cost["po"]
    with con:
        petgear.give(con, boss.id, "cristal", cost["crystals"])
    for arg, why in ((f"{target}:{other}:{main}", "mesmo tipo"), (f"{target}:{weak}:{main}", "maior"),
                     (f"{target}:{target}:{main}", "ele mesmo"),
                     (f"{target}:{giver}:nada", "precisam ter")):
        with pytest.raises(ValueError, match=why):
            pet.act(con, boss.id, "assimilar", arg, now=T0 + 3)
    pet.act(con, boss.id, "vestir", str(giver), now=T0 + 4)
    with pytest.raises(ValueError, match="vestido"):
        pet.act(con, boss.id, "assimilar", f"{target}:{giver}:{main}", now=T0 + 5)
    pet.act(con, boss.id, "tirar", str(giver), now=T0 + 6)
    before = petgear.own(con, boss.id, target)
    out = pet.act(con, boss.id, "assimilar", f"{target}:{giver}:{main}", now=T0 + 7)
    after = petgear.own(con, boss.id, target)
    assert "perfeito" in out["text"] and petgear.perfect(after)
    assert not con.execute("SELECT 1 FROM pet_gear WHERE id = ?", (giver,)).fetchone()  # o doador some
    assert all(before[k] == after[k] for k in ("kind", "rarity", "level", "refine", "effect", "element", "seed", "shape"))
    assert petgear.mats(con, boss.id)["po"] == 0 and petgear.mats(con, boss.id)["cristal"] == 0 and state_of(con, gota)["coins"] == 0
    assert {i["id"]: i for i in pet.chest(con, boss.id, now=T0 + 8)["items"]}[target]["quality"] == {"overall": 100, "perfect": True}
    with pytest.raises(LookupError):  # o mesmo doador não serve duas vezes
        pet.act(con, boss.id, "assimilar", f"{target}:{giver}:{main}", now=T0 + 9)


def test_the_quality_column_migration_keeps_old_legendaries_at_fifty(tmp_path):
    """A coluna da qualidade (esquema 86): o lendário de antes fica sem ela, e vale 50 em todos os atributos."""
    path = tmp_path / "antigo.db"
    db.connect(path).close()
    raw = sqlite3.connect(path)
    raw.executescript("""
        ALTER TABLE pet_gear RENAME TO novo;  -- o baú de antes, sem a coluna
        CREATE TABLE pet_gear AS SELECT id, user_id, kind, shape, rarity, level, element, seed, pet_id, found_at, source, effect, refine FROM novo;
        DROP TABLE novo;
        INSERT INTO users(id, email, name, created_at) VALUES (7, 'x@teste.dev', 'X', '2026-12-01');
        INSERT INTO pet_gear(id, user_id, kind, shape, rarity, level, element, seed, effect, found_at, refine) VALUES
            (1, 7, 'luvas', 2, 'lendario', 10, 'brasa', 1, 'punhos_magma', '2026-12-01', 0);
        PRAGMA user_version = 85;""")
    raw.close()
    con = db.connect(path)
    row = con.execute("SELECT * FROM pet_gear").fetchone()
    assert row["quality"] is None and set(petgear.quality_of(row).values()) == {50}
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION >= 86
    db.connect(path).close()


def test_the_swap_trades_places_with_one_free_per_pet_a_day_and_then_doubles(settings, people):
    """A sugestão #44 da caixa (07/12/2026, o dono: "um de graça por bichinho por dia e cada swap seguinte vai tendo custo
    exponencial"): quem entra vira o ativo, e o ativo fica no lugar dele (a vaga do rancho, a Arena ou a reserva). A
    primeira troca de cada um no dia é grátis; a seguinte só sai com o preço que a pessoa viu, e cada uma dobra."""
    from cardline import petranch
    con, boss, *_ = people
    main = pet.hatch(con, boss.id, None, "Chefe", now=T0)
    patch_state(con, main, **WELL, xp=pet.xp_for(40), level=40, items={"biscoito": 50}, coins=100_000)
    worker = _resident(con, boss.id, main, "Faísca", "raio", T0 + 1)
    fighter = _resident(con, boss.id, main, "Pedrinha", "rocha", T0 + 2, seed=2)
    pet.act(con, boss.id, "arena_morador", f"ir:{fighter}", now=T0 + 3)
    # o morador vira o ativo, e o ativo fica com a vaga e o ofício dele
    info = next(r for r in pet.reserve(con, boss.id) if r["id"] == worker)
    assert (info["swap_cost"], info["swaps_today"], info["swap_to"]) == (0, 0, "rancho")
    done = pet.swap(con, boss.id, worker, now=T0 + 10)
    assert done["paid"] == 0 and done["went"] == "rancho"
    assert pet.active(con, boss.id)["id"] == worker and state_of(con, main).get("job")
    assert len(petranch.residents(con, boss.id)) == 2  # a mesma vaga
    # quem está na Arena entra, e o ativo assume o posto: a conta não fica sem lutador
    assert pet.swap(con, boss.id, fighter, now=T0 + 20)["went"] == "arena"
    assert state_of(con, worker).get("arena_post") and not state_of(con, fighter).get("arena_post")
    assert [p[0]["id"] for p in pet.arena_people(con, T0 + 21) if p[0]["user_id"] == boss.id] == [worker]
    # a segunda troca do mesmo bichinho no dia custa a base, só com o preço confirmado, e a terceira dobra
    pet.swap(con, boss.id, main, now=T0 + 30)  # o principal entra pela primeira vez hoje: grátis
    assert pet.swap_info(state_of(con, fighter), T0 + 31)["swap_cost"] == pet.SWAP_BASE  # a página lê o mesmo, na hora dela
    with pytest.raises(pet.PriceChanged):
        pet.swap(con, boss.id, fighter, now=T0 + 40)
    with pytest.raises(pet.PriceChanged):
        pet.swap(con, boss.id, fighter, now=T0 + 40, cost=1)
    coins = state_of(con, main)["coins"]
    assert pet.swap(con, boss.id, fighter, now=T0 + 40, cost=pet.SWAP_BASE)["paid"] == pet.SWAP_BASE
    assert state_of(con, fighter)["coins"] == coins - pet.SWAP_BASE  # o bolso da conta passou para quem entrou, já pago
    pet.swap(con, boss.id, main, cost=pet.SWAP_BASE, now=T0 + 50)
    assert pet.swap_cost(state_of(con, fighter), T0 + 51) == 2 * pet.SWAP_BASE
    # no dia seguinte, volta a ser grátis
    assert pet.swap_cost(state_of(con, fighter), T0 + DAY) == 0
    # sem moedas, a mensagem diz quanto falta
    patch_state(con, main, coins=10)
    with pytest.raises(ValueError, match="Faltam moedas"):
        pet.swap(con, boss.id, fighter, now=T0 + 60, cost=2 * pet.SWAP_BASE)


def test_the_day_quotas_go_with_the_active_on_the_swap(settings, people, monkeypatch):
    """As cotas do dia são da conta (a análise da #44): trocar o ativo não compra mais energéticos nem paga de novo os
    objetivos do dia. Antes cada bichinho tinha a sua, e a troca as multiplicava."""
    con, boss, *_ = people
    monkeypatch.setattr(petgoals, "picks", lambda user_id, now, travel=True: (["treino", "cuidado", "luta"], ["treino", "cuidado", "pipeline"]))
    main = pet.hatch(con, boss.id, None, "Chefe", now=T0)
    patch_state(con, main, **WELL, xp=pet.xp_for(40), level=40, items={"biscoito": 50}, coins=1_000_000)
    other = _resident(con, boss.id, main, "Faísca", "raio", T0 + 1)
    patch_state(con, main, place="feira")
    for i in range(pet.BOOST_DAY):
        pet.act(con, boss.id, "comprar", "guarana", now=T0 + 2 + i)
    row, state = row_of(con, main), state_of(con, main)
    with con:
        for _ in range(3):
            petgoals.tick(con, row, state, "treino", T0 + 5)
        pet._save(con, row, state, T0 + 5)
    pet.swap(con, boss.id, other, now=T0 + 10)
    patch_state(con, other, place="feira", coins=1_000_000)
    with pytest.raises(pet.Limit):
        pet.act(con, boss.id, "comprar", "guarana", now=T0 + 11)
    row, state = row_of(con, other), state_of(con, other)
    coins = state["coins"]
    with con:
        for _ in range(3):
            petgoals.tick(con, row, state, "treino", T0 + 12)
    assert state["coins"] == coins  # o de hoje já foi pago com o outro


def test_the_own_pet_sheet_reads_the_resident_and_the_reserve_without_swapping(settings, people):
    """A etapa 0 da #44: tocar no morador ou num da reserva abre a ficha dele (a energia, o XP, as forças), só para ler, pela
    página e pelo token, e o ativo não sai do lugar. O de outra conta continua com as ações; o de outra conta fora do
    ativo não existe."""
    from fastapi.testclient import TestClient
    con, boss, friend, _ = people
    main = pet.hatch(con, boss.id, None, "Chefe", now=T0)
    patch_state(con, main, **WELL, items={"biscoito": 50})
    worker = _resident(con, boss.id, main, "Faísca", "raio", T0 + 1)
    patch_state(con, worker, energy=37.0, xp=pet.xp_for(5) + 3)
    sheet = pet.glance(con, boss, worker)
    assert sheet["mine"] and sheet["needs"]["energy"] == 37 and sheet["level"]["n"] == 5 and sheet["waits"]
    assert not any(v for k, v in sheet["actions"].items() if not k.endswith("_block")) and sheet["swap_to"] == "rancho"
    assert pet.active(con, boss.id)["id"] == main
    with pytest.raises(LookupError):
        pet.glance(con, friend, worker)
    token, _ = auth.new_token(con, boss.id, "agente", "bichinho", 30)
    with TestClient(create_app(settings)) as client:
        got = client.get(f"/api/pet/{worker}", headers={"Authorization": f"Bearer {token}"})
        assert got.status_code == 200 and got.json()["needs"]["energy"] == 37
        swapped = client.post("/api/pet/swap", json={"pet_id": worker}, headers={"Authorization": f"Bearer {token}"})
        assert swapped.status_code == 200 and swapped.json()["swap"]["went"] == "rancho"
        back = client.post("/api/pet/swap", json={"pet_id": main}, headers={"Authorization": f"Bearer {token}"})
        assert back.status_code == 200
        again = client.post("/api/pet/swap", json={"pet_id": worker}, headers={"Authorization": f"Bearer {token}"})
        assert again.status_code == 409 and str(pet.SWAP_BASE) in again.json()["detail"].replace(".", "")


def test_the_reserve_goes_to_the_arena_in_one_tap_when_there_is_room(settings, people):
    """A #44: da reserva direto para a Arena (passa a morar e vai lutar no mesmo toque); sem vaga, a mensagem do rancho."""
    from cardline import petranch
    con, boss, *_ = people
    main = pet.hatch(con, boss.id, None, "Chefe", now=T0)
    patch_state(con, main, **WELL, items={"biscoito": 50})
    with con:
        cur = con.execute("INSERT INTO pets(user_id, name, game, run_id, element, seed, born_at, state, updated_at, place, stash)"
                          " SELECT user_id, 'Parado', game, run_id, 'rocha', seed + 9, born_at, state, updated_at, 'rancho', ? FROM pets WHERE id = ?",
                          (pet._iso(T0), main))
    idle = cur.lastrowid
    pet.act(con, boss.id, "arena_morador", f"ir:{idle}", now=T0 + 5)
    st = state_of(con, idle)
    assert st.get("job") and st.get("arena_post")
    pet.act(con, boss.id, "morador", f"tirar:{idle}", now=T0 + 6)  # tirar do rancho também tira da Arena
    assert not state_of(con, idle).get("arena_post")
    for n in range(petranch.resident_slots(0)):
        _resident(con, boss.id, main, f"M{n}", "raio", T0 + 7, seed=20 + n)
    with pytest.raises(ValueError, match="vagas"):
        pet.act(con, boss.id, "arena_morador", f"ir:{idle}", now=T0 + 8)


def test_the_last_one_standing_in_an_arena_cycle_counts_as_a_win_in_the_goals(settings, people, monkeypatch):
    """A vitória na Arena dos objetivos (07/12/2026, o dono: "deveria contar não só os X1 mas também se o personagem foi o
    último a ficar vivo na arena"): fechado o ciclo, o último em pé soma a vitória do dia e da semana; o outro, não."""
    con, a, _, b = people  # a terceira conta é aberta: as duas lutam juntas
    ids = [pet.hatch(con, u.id, None, name, now=T0) for u, name in ((a, "Gota"), (b, "Brasa"))]
    for pid in ids:
        patch_state(con, pid, **WELL, xp=pet.xp_for(30), stats={s: 120 for s in pet.STATS})
    pet.act(con, a.id, "ir", "arena", now=T0 + 60)
    battles = [pet.act(con, b.id, "ir", "arena", now=T0 + 60)["round"]]
    assert pet.close_cycles(con, T0 + 60 + pet.ROUND_EVERY) == battles
    log = json.loads(con.execute("SELECT log FROM pet_battles WHERE id = ?", (battles[0],)).fetchone()[0])
    champ = log["fighters"][log["winners"][0]]["pet"]
    won = {pid: petgoals._goals(state_of(con, pid), T0 + 60 + pet.ROUND_EVERY)["n_day"].get("vitoria", 0) for pid in ids}
    assert won == {pid: 1 if pid == champ else 0 for pid in ids}
    assert petgoals._goals(state_of(con, champ), T0 + 60 + pet.ROUND_EVERY)["n_week"]["vitoria"] == 1


def test_a_sleeping_pet_wakes_by_itself_when_the_energy_stops_rising():
    """Dormindo, ele acorda quando a energia enche (100) ou quando o ritmo dela zera (o teto), não só ao fim do NAP."""
    def sleeping(**over):
        st = pet._fresh(dict.fromkeys(pet.STATS, 10), T0, 1) | {"place": "rancho", "sleep_until": T0 + pet.NAP} | over
        return json.loads(json.dumps(st))
    far = pet.advance(sleeping(energy=10.0), T0 + 60)
    assert pet.asleep(far, T0 + 60)  # a energia sobe: segue dormindo
    near = pet.advance(sleeping(energy=95.0), T0 + pet.NAP)
    assert near["energy"] == 100.0 and T0 < near["sleep_until"] < T0 + pet.NAP  # encheu: acordou antes do fim do NAP
    full = pet.advance(sleeping(energy=100.0), T0 + 60)
    assert not pet.asleep(full, T0 + 60)  # já cheio: não dorme


def test_a_full_chest_keeps_the_better_item_and_says_what_turned_to_dust(settings, people):
    """O baú cheio (08/12/2026, a sugestão #49 da caixa): o item novo tira o lugar do pior guardado de raridade menor (fora
    de uso, sem refino e que não é relíquia), e não vira pó só porque o baú está cheio de raros. O que virou pó vai pelo
    nome para quem conta (o boletim da hora e o baú do lugar)."""
    from cardline import petchest, petreport
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    rng = random.Random(4)
    with con:
        con.execute("DELETE FROM pet_gear WHERE user_id = ?", (boss.id,))
        ids = [petgear.add(con, boss.id, petgear.make(rng, 50 + n) | {"rarity": "raro"}, "teste", T0) for n in range(petgear.chest(con, boss.id))]
        low, refined, worn = ids[0], ids[1], ids[2]  # os três de nível mais baixo: um sem cuidado, um refinado e um vestido
        con.execute("UPDATE pet_gear SET level = 1 WHERE id IN (?, ?, ?)", (low, refined, worn))
        con.execute("UPDATE pet_gear SET level = 0, refine = 3 WHERE id = ?", (refined,))
        con.execute("UPDATE pet_gear SET level = 0, pet_id = ? WHERE id = ?", (pid, worn))
        assert not petgear.full(con, boss.id)  # o vestido não ocupa lugar: falta um guardado para o baú ficar cheio
        petgear.add(con, boss.id, petgear.make(rng, 60) | {"rarity": "raro"}, "teste", T0)
        assert petgear.full(con, boss.id)
        lost: list = []
        epic = petgear.make(rng, 900) | {"rarity": "epico"}
        assert petgear.add(con, boss.id, epic, "defesa:vulcao:30:chefao", T0, {"coins": 0}, lost=lost)  # entrou
        have = {i["id"] for i in petgear.items(con, boss.id)}
        assert low not in have and {refined, worn} <= have  # saiu o raro sem cuidado; o refinado e o vestido ficam
        assert lost == [{"name": lost[0]["name"], "rarity": "raro", "level": 1, "new": False}]
        rare = petgear.make(rng, 900) | {"rarity": "raro"}
        assert petgear.add(con, boss.id, rare, "defesa:vulcao:30:chefao", T0, lost=lost) is None  # o raro não tira outro raro
        assert lost[1]["new"] and lost[1]["rarity"] == "raro"
    said = petgear.lost_text(lost)
    assert "que estava guardado" in said and lost[1]["name"] in said and said.startswith("Com o baú cheio, viraram pó")
    # o boletim da hora soma a lista, guarda os primeiros e diz quantos foram
    d = petreport.merge({}, {"scrapped": 2, "dusted": lost[:1]})
    d = petreport.merge(d, {"scrapped": 1, "dusted": lost[1:]})
    assert d["scrapped"] == 3 and len(d["dusted"]) == 2
    assert lost[0]["name"] in petreport.text("Gota", d | {"what": "defesa", "place": "vulcao", "hour": T0, "rounds": 1, "won": 1})
    # o baú do lugar mostra o que virou pó
    with con:
        petchest.defense(con, boss.id, "vulcao", T0, level=31, best=30, dusted=lost)
    opened = petchest.open_place(con, boss.id, "vulcao", T0 + 1)
    assert [g["name"] for g in opened[0]["dusted"]] == [x["name"] for x in lost] and opened[0]["dusted"][0]["rarity_label"] == "Raro"


def test_level_ten_prizes_of_each_stall_owner(settings, people):
    """Os prêmios do nível 10 (o dono: "prêmios pra quem chegar no lvl 10 de cada feirante, coisas únicas"): o ferreiro dá
    um lugar de item no rancho, o boticário uma vaga de morador (que saiu do Monstrodex, onde virou lugar de item), a
    quitanda dobra a comida rara do dia (da quinta em diante o preço triplica de novo) e o ateliê dobra o baú de agora."""
    from cardline import petranch, petshop
    con, boss, *_ = people
    assert petgear.ATELIE_TOP == petshop.TOP
    base_items, base_res = petranch.slots(0), petranch.resident_slots(0)
    assert petranch.view(con, boss.id, {"coins": 0}, None)["room"] == base_items
    assert petshop.rare_day(9) == 4 and petshop.rare_day(10) == 8
    assert [petshop.RARE_PRICE * petshop.day_k("pimenta_dragao", n) for n in range(6)] == [500, 1_500, 4_500, 13_500, 121_500, 364_500]
    for shop in petshop.SHOPS:  # no nível 9 ninguém leva nada
        with con:
            con.execute("INSERT INTO pet_mats(user_id, key, n) VALUES (?, ?, 9) ON CONFLICT(user_id, key) DO UPDATE SET n = 9", (boss.id, f"loja:{shop}"))
        assert not petshop.has_prize(con, boss.id, shop)
    assert petgear.chest(con, boss.id) == 60 and petranch.view(con, boss.id, {"coins": 0}, None)["room"] == base_items
    for shop in petshop.SHOPS:
        with con:
            con.execute("UPDATE pet_mats SET n = 10 WHERE user_id = ? AND key = ?", (boss.id, f"loja:{shop}"))
    assert petranch.view(con, boss.id, {"coins": 0}, None)["room"] == base_items + 1  # o ferreiro
    assert petranch.resident_slots(0, petranch._resident_bonus(con, boss.id)) == base_res + 1  # o boticário
    assert petshop.day_limit(con, boss.id, "pimenta_dragao") == 8  # a quitanda
    assert petgear.chest(con, boss.id) == 120  # o ateliê: o dobro dos 60 de agora
    with con:
        con.execute("INSERT INTO pet_mats(user_id, key, n) VALUES (?, 'bau', 140)", (boss.id,))
    assert petgear.chest(con, boss.id) == 280 and petgear.chest_base(con, boss.id) == 140  # sempre sobre o baú de agora
    assert [c["owned"] for c in petshop.chests(con, boss.id)] == [True, True, True, True]  # as compras seguem pelo baú sem o prêmio


def test_the_reunion_starts_at_four_and_the_past_tuesdays_stay_at_seven(monkeypatch):
    """A Reunião passa a começar às 16h (11/12/2026, o dono), na mesma terça e com a mesma janela de 5 h; a janela da
    agenda vai das 16h até o fim mais tarde da Rainha, e o evento comum que cai nela sai. As terças de antes ficam às 19h."""
    from datetime import datetime, timedelta, timezone

    from cardline import petreunion as R
    tz = timezone(timedelta(hours=R.TZ))
    start = R.next_start(T0)
    local = datetime.fromtimestamp(start, tz)
    assert (local.weekday(), local.hour) == (R.DAY, 16) and R.spec(start)["end"] - start == R.STAY
    past = datetime(2026, 12, 1, 12, tzinfo=tz).timestamp()  # uma terça de antes: ficou às 19h, sem a Rainha
    assert datetime.fromtimestamp(R.next_start(past), tz).hour == 19 and R.tail(R.next_start(past)) == 0
    assert R.tail(start) == R.PREP + petlair.QUEEN_STAY
    # os eventos comuns da terça: o das 16h e o das 22h saem (a Rainha pode ficar até 00h15); o das 10h fica
    for hour, gone in ((10, False), (16, True), (22, True)):
        t = start + (hour - 16) * HOUR + 60
        assert (petdefense.boss_at(t) is None) == gone, hour


def test_the_queen_descends_after_the_three_in_the_order_they_fell_and_hatches_the_egg(settings, people):
    """A fase 2 (11/12/2026, o dono): o último filho cai dentro da janela e a Rainha das Doze desce no mesmo lugar 15 min
    depois, com as três cabeças na ordem em que os filhos caíram, cada uma sem fúria, e o aviso no sino de todas as contas. A
    fase 1 paga como sempre, mas o ovo da Reunião fica esquentando. Se ela cai: pelo dano, o pó, as moedas e os fragmentos
    dela; pela presença na queda, ela choca o ovo melhor e dá o cristal; e um ovo lendário vai para alguém que estava."""
    from cardline import petchest, petlive
    from cardline import petreunion as R
    con, *_ = people
    start = R.next_start(T0)
    rv = R.spec(start)
    falls = [start + R.STAY - 1200, start + 1200, start + 2000]  # o Escudo (20 min antes do fim), o Curandeiro e o Golpe: o Curandeiro cai primeiro
    (full, fid), (part, pid_), (late, lid) = _crowd_at(settings, con, rv["place"], 3, start)
    with con:
        for k, slot in enumerate(rv["slots"]):
            con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, done, sync_v) VALUES (?, ?, 0, 100, ?, ?, ?, 1)",
                        (slot, rv["place"], petdefense._iso(start), petdefense._iso(rv["end"]), falls[k]))
            for u, p_ in ((full, fid), (part, pid_)):
                con.execute("INSERT INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos) VALUES (?, ?, ?, 10, 0)", (slot, u.id, p_))
        for ts in range(int(start), int(falls[0]) + 1, 100):
            R.seen(con, rv, full.id, ts)
            R.seen(con, rv, part.id, ts)
    _offered(con, late.id, rv, start)  # quem ofereceu (e nem veio lutar)
    with con:
        assert R.descend(con, rv) and not R.descend(con, rv)  # uma vez só
    q = R.queen_row(con, rv)
    assert json.loads(q["heads"]) == [rv["trio"][1], rv["trio"][2], rv["trio"][0]] and q["owner"] is None and q["tier"] == 0
    assert q["t0"] == falls[0] + R.PREP and q["t1"] - q["t0"] == petlair.QUEEN_STAY
    for u in (full, part, late):  # o aviso da preparação, para todas as contas com bichinho vivo
        assert any(t.startswith("A Rainha das Doze desce às") and "nesta ordem" in t for t in notes(con, u.id))
    # na preparação, ela ainda não está no campo; depois, é a Rainha das cabeças da noite, na luta solta
    assert petdefense.called_at(con, rv["place"], q["t0"] - 1) is None
    queen = petdefense.called_at(con, rv["place"], q["t0"] + 1)
    assert queen["queen"] and queen["reunion"] and queen["as"] == petdefense.BOSSES[rv["trio"][1]]["label"]
    F = petlive.at(con, rv["place"], q["t0"] + 1)
    assert F["kind"] == "chefao" and F["queen"]
    # a preparação e a Rainha seguram o lugar: ninguém chama o covil em cima
    assert R.holds(con, rv["place"], q["t0"] - 600, q["t0"] - 300)
    # a terceira cabeça entra sem fúria (na chamada avulsa, a última fase vinha furiosa)
    with con:
        con.execute("UPDATE pet_bosses SET hp = hp_max * .2, phase_n = 3, phase_at = ? WHERE slot = ?", (q["t0"] + 60, q["slot"]))
    room = petlive._room(con, petlive.at(con, rv["place"], q["t0"] + 120), q["t0"] + 120, q["t0"] + 120)
    assert room["event"]["fury_levels"] == 0 and room["event"]["key"] == petdefense.BOSSES[rv["trio"][0]]["key"]
    with con:
        con.execute("UPDATE pet_bosses SET hp = hp_max, phase_n = 1, phase_at = t0 WHERE slot = ?", (q["slot"],))
    # a página: a fase 2, a descida e a ordem das cabeças
    page = R.view(con, full.id, q["t0"] - 60)
    assert page["phase"] == 2 and page["queen"]["state"] == "preparo" and [h["place"] for h in page["queen"]["heads"]] == json.loads(q["heads"])
    assert R.view(con, full.id, rv["end"] + 30 * 60)["queen"]["state"] == "luta"  # depois das 21h, a Rainha segue na página
    # a fase 1 paga como sempre (o baú da Reunião), e o ovo fica esquentando
    later = R.due(con, rv) + 1
    for p_ in (fid, pid_):
        with con:
            st = state_of(con, p_)
            petdefense.collect_boss(con, row_of(con, p_), st, later)
            pet._save(con, row_of(con, p_), st, later)
    [egg] = [e for e in pet.eggs(con, full.id, later) if e["origin"] == "reuniao"]
    assert egg["warm"] and "esquentando" in egg["warm"]["text"]
    with pytest.raises(ValueError, match="esquentando"):
        pet.open_egg(con, full.id, egg["id"], None, now=later)
    # a luta dela: as duas primeiras batem, só a primeira está na queda; a terceira nem veio
    done = q["t0"] + 1800
    with con:
        R.queen_round(con, q["slot"], [{"user": full.id, "pet": fid}, {"user": part.id, "pet": pid_}], q["t0"] + 600)
        con.execute("UPDATE pet_boss_hits SET dmg = ? WHERE slot = ? AND user_id = ?", (60.0, q["slot"], full.id))
        con.execute("UPDATE pet_boss_hits SET dmg = ? WHERE slot = ? AND user_id = ?", (40.0, q["slot"], part.id))
        R.seen(con, rv, full.id, done)
        con.execute("UPDATE pet_bosses SET hp = 0, done = ? WHERE slot = ?", (done, q["slot"]))
    paid = {}
    for u, p_ in ((full, fid), (part, pid_), (late, lid)):
        with con:
            st = state_of(con, p_)
            petdefense.collect_boss(con, row_of(con, p_), st, done + 1)
            pet._save(con, row_of(con, p_), st, done + 1)
            petdefense.collect_boss(con, row_of(con, p_), state_of(con, p_), done + HOUR)  # de novo: não paga duas vezes
        paid[u.id] = {r["res"]: r["gain"] for r in con.execute("SELECT res, SUM(gain) gain FROM pet_flow WHERE user_id = ? AND src = ? GROUP BY res",
                                                                (u.id, R.QUEEN_SRC))}
    assert paid[full.id]["cristal"] == R.CRYSTALS and paid[full.id]["po"] >= R.PO[0] and paid[full.id]["moedas"] >= R.COINS[0]
    assert "cristal" not in paid[part.id] and paid[part.id]["po"] >= R.PO[0]  # bateu, mas não estava na queda: só o prêmio do dano
    assert not paid[late.id]  # quem ofereceu não bateu nem estava: nada do prêmio da fase 2...
    # ...mas leva o de quem chamava a Rainha (`petlair.settle_queen`), e as doze relíquias foram com ela, na queda
    assert petlair.queen_relics(con, late.id) == [] and con.execute("SELECT COUNT(*) FROM pet_gear WHERE user_id = ? AND kind = 'reliquia' AND source = 'covil'", (late.id,)).fetchone()[0] == 0
    assert petgear.mats(con, late.id)["frag:rainha"] == petlair.QUEEN_FRAGS and petgear.mats(con, late.id)["cristal"] >= petlair.QUEEN_CRYSTALS
    assert con.execute("SELECT rarity FROM pet_gear WHERE user_id = ? AND source = 'rainha' AND kind != 'reliquia'", (late.id,)).fetchone()[0] == "lendario"
    assert any("doze relíquias que você ofereceu foram com ela" in t for t in notes(con, late.id))
    assert petgear.mats(con, full.id)["frag:rainha"] == round(petlair.QUEEN_HELP * .6)
    # a Rainha chocou o ovo de quem estava: a tabela só do épico para cima, e ele abre
    odds = json.loads(con.execute("SELECT odds FROM pet_eggs WHERE id = ?", (egg["id"],)).fetchone()[0])
    assert set(odds) == {"epico", "lendario"} and odds["lendario"] > .15
    born = pet.open_egg(con, full.id, egg["id"], None, now=done + 2)
    assert born["rarity"] in ("epico", "lendario")
    # o ovo lendário sorteado: só quem estava na queda (aqui, uma conta só)
    assert [tuple(r) for r in con.execute("SELECT user_id, rarity FROM pet_eggs WHERE origin = 'rainha' AND user_id != ?", (late.id,))] == [(full.id, "lendario")]
    assert con.execute("SELECT rarity FROM pet_eggs WHERE origin = 'rainha' AND user_id = ?", (late.id,)).fetchone()[0] == "lendario"  # o ovo de quem ofereceu
    # a arca dela, com as cabeças, quem estava e a parte de cada um
    [chest] = [c for c in petchest.open_place(con, full.id, rv["place"], done + 3) if c.get("reunion_queen")]
    assert chest["present"] and len(chest["heads"]) == 3
    assert [round(c["damage_share"], 2) for c in chest["contributions"]] == [.6, .4, 0.0]  # quem ofereceu entra na arca com a parte dele (zero)


def test_no_queen_while_a_brother_stands_and_the_egg_opens_right_away(settings, people):
    """Se às 21h algum filho está de pé, a fase 1 paga o que caiu (como sempre) e a Rainha não desce: o ovo não esquenta."""
    from cardline import petreunion as R
    con, *_ = people
    start = R.next_start(T0)
    rv = R.spec(start)
    [(user, pid)] = _crowd_at(settings, con, rv["place"], 1, start)
    with con:
        for k, slot in enumerate(rv["slots"]):
            con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, done, sync_v) VALUES (?, ?, ?, 100, ?, ?, ?, 1)",
                        (slot, rv["place"], 0 if k else 40, petdefense._iso(start), petdefense._iso(rv["end"]), start + 600 * k if k else None))
            con.execute("INSERT INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos) VALUES (?, ?, ?, 10, 0)", (slot, user.id, pid))
        for ts in range(int(start), int(rv["end"]), 100):
            R.seen(con, rv, user.id, ts)
        assert not R.descend(con, rv)
        # o último cair depois da janela também não traz a Rainha
        con.execute("UPDATE pet_bosses SET done = ?, hp = 0 WHERE slot = ?", (rv["end"] + 1, rv["slots"][0]))
        assert not R.descend(con, rv)
        con.execute("UPDATE pet_bosses SET done = NULL, hp = 40 WHERE slot = ?", (rv["slots"][0],))
    assert R.queen_row(con, rv) is None and petdefense.called_at(con, rv["place"], rv["end"] + R.PREP + 60) is None
    later = R.due(con, rv) + 1
    with con:
        st = state_of(con, pid)
        petdefense.collect_boss(con, row_of(con, pid), st, later)
        pet._save(con, row_of(con, pid), st, later)
    box = json.loads(con.execute("SELECT data FROM pet_chests WHERE user_id = ? AND kind = 'reuniao'", (user.id,)).fetchone()[0])
    assert box["present"] == 2 and not box.get("egg_warm")
    for e in pet.eggs(con, user.id, later):
        assert e["warm"] is None
        assert pet.open_egg(con, user.id, e["id"], None, now=later)["rarity"] in ("raro", "epico", "lendario")


def test_the_queen_comes_only_with_the_offering_of_the_twelve_relics(settings, people):
    """A oferenda (12/12/2026, o dono: "A Rainha não deve vir sempre, ela vem só com oferenda, se não perde o especial dela;
    caso contrário é um evento normal dos 3 irmãos"). Sem oferenda, os três caem e nada da Rainha: o ovo abre na hora. Quem
    tem as doze relíquias com todas as estrelas oferece do selo no mapa até a queda do último; a primeira vale, e o aviso vai
    a todos. Nada é gasto na hora, e quem desmontou uma no meio não traz a Rainha nem perde as outras."""
    from cardline import petreunion as R
    con, *_ = people

    def fall(rv, at):
        with con:
            for k, slot in enumerate(rv["slots"]):
                con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, done, sync_v) VALUES (?, ?, 0, 100, ?, ?, ?, 1)",
                            (slot, rv["place"], petdefense._iso(rv["start"]), petdefense._iso(rv["end"]), at + 60 * k))
                con.execute("INSERT INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos) VALUES (?, ?, ?, 10, 0)", (slot, user.id, pid))
            for ts in range(int(rv["start"]), int(at) + 200, 100):
                R.seen(con, rv, user.id, ts)

    start = R.next_start(T0)
    rv = R.spec(start)
    (user, pid), (rich, rid), (poor, _) = _crowd_at(settings, con, rv["place"], 3, start - 3 * HOUR)
    _twelve(con, rich.id)
    _twelve(con, poor.id, stars=petgear.STARS_MAX - 1)
    # antes do selo no mapa, não; sem as doze com todas as estrelas, não
    with pytest.raises(pet.Limit, match="selo"):
        R.offer(con, rich, start - R.TEASE - HOUR)
    with pytest.raises(pet.Limit, match="você tem 0"):
        R.offer(con, poor, start - HOUR)
    page = R.view(con, rich.id, start - HOUR)
    assert page["offering"] is None and page["offer"] == {"have": 12, "need": 12, "can": True}
    assert R.view(con, poor.id, start - HOUR)["offer"]["can"] is False
    # a agenda marca a terça: a oferenda aberta, e com ela feita, a Rainha (14/12/2026, o dono: em destaque)
    from cardline import petagenda
    queen = lambda: next(x["queen"] for x in petagenda.next_items(start - HOUR, con=con) if x["kind"] == "reuniao")
    assert queen() == "aberta"
    # a primeira oferenda vale, e o sino de todos avisa quem ofereceu
    out = R.offer(con, rich, start - HOUR)
    assert queen() == "oferecida"
    handle = f"@{auth.get_user(con, rich.id).handle}"
    assert out["offering"]["by"] == handle and out["offering"]["mine"]
    for u in (user, rich, poor):
        assert any(t.startswith(f"{handle} ofereceu as doze relíquias") for t in notes(con, u.id))
    assert R.view(con, user.id, start - HOUR)["offering"]["by"] == handle and R.view(con, user.id, start - HOUR)["offer"] is None
    with pytest.raises(pet.Limit, match="Você já ofereceu"):
        R.offer(con, rich, start - HOUR + 60)
    _twelve(con, poor.id)  # agora tem as doze, mas outra conta já ofereceu
    with pytest.raises(pet.Limit, match=f"{handle} já ofereceu"):
        R.offer(con, poor, start)
    # nada se gasta na oferenda; ela desmonta uma no meio: os três caem, a Rainha não desce, e nada some
    assert len(petlair.queen_relics(con, rich.id)) == 12
    with con:
        con.execute("DELETE FROM pet_gear WHERE id = (SELECT MIN(id) FROM pet_gear WHERE user_id = ? AND kind = 'reliquia')", (rich.id,))
    fall(rv, start + HOUR)
    with con:
        assert not R.descend(con, rv) and not R.descend(con, rv)
    assert R.queen_row(con, rv) is None and len(petlair.queen_relics(con, rich.id)) == 11
    assert sum("faltava uma das doze" in t for t in notes(con, rich.id)) == 1
    with pytest.raises(pet.Limit, match="já caíram"):  # e depois da queda do último, a oferenda fecha
        R.offer(con, poor, start + 2 * HOUR)
    # a terça seguinte, sem oferenda: a Reunião de sempre (o prêmio de antes da Rainha, e o ovo abre na hora)
    nxt = R.spec(R.next_start(rv["end"] + R.tail(rv["start"]) + 1))
    assert nxt["start"] - rv["start"] == R.WEEK
    fall(nxt, nxt["start"] + HOUR)
    with con:
        assert not R.descend(con, nxt)
    assert R.queen_row(con, nxt) is None
    later = R.due(con, nxt) + 1
    with con:
        st = state_of(con, pid)
        petdefense.collect_boss(con, row_of(con, pid), st, later)
        pet._save(con, row_of(con, pid), st, later)
    box = json.loads(con.execute("SELECT data FROM pet_chests WHERE user_id = ? AND kind = 'reuniao' ORDER BY id DESC", (user.id,)).fetchone()[0])
    assert box["present"] == 3 and box["egg_chance"] == 1 and not box.get("egg_warm") and "esquentando" not in box["egg"]
    [egg] = [e for e in pet.eggs(con, user.id, later) if e["origin"] == "reuniao" and e["warm"] is None][-1:]
    assert pet.open_egg(con, user.id, egg["id"], None, now=later)["rarity"] in ("raro", "epico", "lendario")
    # com a oferenda e as doze inteiras, ela desce, e as relíquias ficam até ela cair
    third = R.spec(R.next_start(nxt["end"] + R.tail(nxt["start"]) + 1))
    if pet._living(con, poor.id, third["start"] - 2 * HOUR) is None:  # duas semanas sem cuidar: um bichinho novo para oferecer
        pet.hatch(con, poor.id, None, "Nova", now=third["start"] - 2 * HOUR)
    R.offer(con, poor, third["start"] - HOUR)
    fall(third, third["start"] + HOUR)
    with con:
        assert R.descend(con, third)
    q = R.queen_row(con, third)
    assert len(petlair.queen_relics(con, poor.id)) == 12
    assert any("pela oferenda de" in t for t in notes(con, user.id))
    assert con.execute("SELECT 1 FROM pet_boss_hits WHERE slot = ? AND user_id = ?", (q["slot"], poor.id)).fetchone()  # quem ofereceu está na arca dela


def test_the_offering_works_by_the_bichinho_token_and_the_lone_queen_call_is_gone(settings, people, monkeypatch):
    """A oferenda pela página também vale pelo token do escopo `bichinho`; a chamada avulsa da Rainha saiu (14/12/2026, o dono:
    ela é só uma opção do evento dos três)."""
    import time

    from fastapi.testclient import TestClient

    from cardline import petreunion as R
    from cardline.server import create_app
    con, boss, *_ = people
    soon = time.time() + HOUR
    monkeypatch.setattr(R, "next_start", lambda ts, full=False: soon)
    pet.hatch(con, boss.id, None, "Gota")
    _twelve(con, boss.id)
    token, _ = auth.new_token(con, boss.id, "robô", "bichinho", 30)
    head = {"Authorization": f"Bearer {token}"}
    with TestClient(create_app(settings)) as client:
        ok = client.post("/api/pet/reuniao/oferenda", headers=head)
        assert ok.status_code == 200 and "ofereceu as doze relíquias" in ok.json()["result"]["text"]
        again = client.post("/api/pet/reuniao/oferenda", headers=head)
        assert again.status_code == 429 and "já ofereceu" in again.json()["detail"]
        assert client.post("/api/pet/lair/rainha", headers=head).status_code in (404, 405)
    assert R.offering(con, int(soon // 3600))["user_id"] == boss.id


def test_the_reunion_queen_columns_migrate(settings):
    """A Rainha da Reunião guarda as cabeças em `pet_bosses.heads`, o ovo esquentando em `pet_eggs.warm` e o sorteio em
    `pet_reunion.queen_egg` (o esquema 91)."""
    con = db.connect(settings.db_path)
    for table, col in (("pet_bosses", "heads"), ("pet_eggs", "warm"), ("pet_reunion", "queen_egg")):
        con.execute(f"ALTER TABLE {table} DROP COLUMN {col}")
    con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at) VALUES (1, 'praia', 1, 1, '', '')")
    con.execute("PRAGMA user_version = 90")
    con.commit()
    con.close()
    con = db.connect(settings.db_path)
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
    assert "heads" in {r[1] for r in con.execute("PRAGMA table_info(pet_bosses)")}
    assert "warm" in {r[1] for r in con.execute("PRAGMA table_info(pet_eggs)")}
    assert "queen_egg" in {r[1] for r in con.execute("PRAGMA table_info(pet_reunion)")}
    assert con.execute("SELECT heads FROM pet_bosses WHERE slot = 1").fetchone()[0] is None


def test_the_queen_head_answer_column_migrates(settings):
    """A cabeça nova da Rainha guarda a hora em que cansou em `pet_bosses.open_at` (o esquema 93); a linha de antes fica
    sem ela, e a cabeça de agora entra presa."""
    con = db.connect(settings.db_path)
    con.execute("ALTER TABLE pet_bosses DROP COLUMN open_at")
    con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at) VALUES (1, 'praia', 1, 1, '', '')")
    con.execute("PRAGMA user_version = 92")
    con.commit()
    con.close()
    con = db.connect(settings.db_path)
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
    assert con.execute("SELECT open_at FROM pet_bosses WHERE slot = 1").fetchone()[0] is None


def test_the_queen_life_follows_the_three_heads_of_the_night_not_the_room():
    """A vida da Rainha da Reunião sai das três cabeças da noite (14/12/2026, o dono: "a ideia não é ser vitória garantida"): a
    noite com a Gosmatriz, que leva muito mais para perder o terço, vem com menos vida; a das cabeças rápidas, com mais. A sala
    não entra: a mesma conta para quem tiver qualquer número de bichinhos. A sessão do painel, sem cabeças, fica na de antes."""
    slow, fast = ["praca", "abismo", "geleira"], ["cidadela", "vulcao", "pico"]
    assert petlair.queen_hp() == petlair.QUEEN_POINTS
    assert petlair.queen_hp(slow) < petlair.QUEEN_POINTS < petlair.queen_hp(fast)
    # o tempo da sala de referência é o mesmo nas duas noites: vida ÷ (minutos de um terço ÷ a vida de um terço)
    minutes = lambda heads: petlair.queen_hp(heads) / (petlair.QUEEN_POINTS / 3) * sum(petlair.QUEEN_HEAD_MIN[p] for p in heads) / 3
    assert minutes(slow) == pytest.approx(petlair.QUEEN_TARGET, rel=.01) and minutes(fast) == pytest.approx(petlair.QUEEN_TARGET, rel=.01)
    assert set(petlair.QUEEN_HEAD_MIN) == set(petdefense.QUEEN_FORMS) | {"praca"}


def test_the_slime_mother_can_be_a_queen_head_without_immunity():
    """Na Reunião, as cabeças são os filhos da noite, e a Gosmatriz (da Praça, sem elemento) pode ser uma: essa cabeça não
    tem imunidade (não há elemento a segurar); as outras seguem imunes nos 20 minutos delas."""
    heads = ["praca", "vulcao", "pedreira"]
    first = petdefense.queen_spec(1, 1, T0, T0 + 60, heads)
    second = petdefense.queen_spec(1, 2, T0, T0 + 60, heads)
    assert first["key"] == petdefense.BOSSES["praca"]["key"] and first["immune"] is None and first["reunion"]
    assert second["immune"] == petdefense.BOSSES["vulcao"]["element"] and second["heads"] == heads


@pytest.fixture
def skills_on():
    """A árvore v2 e as habilidades (`petskills`, ligadas no jogo publicado desde 21/12/2026); o `conftest` devolve o jogo
    publicado no fim (as regras que o teste mexer em `petpower.V2` também)."""
    from cardline import petskills
    petskills.enable()
    yield petskills


def _skilled(build: str, picks: int, skill: str | None = None) -> dict:
    keys = [k for k, s in petpower.TALENTS.items() if s.get("build") == build and not s.get("element") and s.get("tier") != "pedra"]
    talents = [k for k in keys for _ in range(5)][:picks]
    state = pet._fresh(dict.fromkeys(pet.STATS, 300), T0, 1) | WELL | {"talents": talents}
    return state | ({"ability": skill} if skill else {})


def test_the_v2_is_on_in_the_published_game_and_turning_it_off_is_the_old_fight():
    """A árvore v2 e as habilidades estão ligadas no jogo publicado (o dono, 21/12/2026); desligar (`disable`, a volta atrás)
    devolve a luta de antes, sem habilidade."""
    from cardline import petskills, pettalents
    assert petskills.PUBLISHED and petskills.ON and pettalents.version() == pettalents.TREE_V2
    petskills.disable()
    assert pettalents.version() == pettalents.TREE_VERSION and "atirador" not in petpower.TALENTS
    row = {"id": 1, "user_id": 1, "name": "A", "element": "mare", "seed": 7}
    f = petarena.fighter(row, _skilled("golpe", 20), [], T0)
    assert f["skill"] is None
    _, rp = petarena.brawl([f, petarena.fighter(row | {"id": 2, "seed": 8}, _skilled("tanque", 20), [], T0)], [0, 1], T0, 1)
    assert "skills" not in rp


def test_each_build_picks_a_skill_from_its_menu_and_talents_feed_it(skills_on):
    """O cardápio é da build; a escolha fora dele volta para a primeira; os talentos de hoje viram o grau da habilidade; e o galho
    precisa de pontos para destravar."""
    assert set(skills_on.menu("golpe")) >= {"furia"} and set(skills_on.menu("arcano")) >= {"leque"} and "investida" in skills_on.menu("tanque")
    assert skills_on.sheet(_skilled("golpe", 4), "golpe", 8) is None  # poucos pontos no galho
    assert skills_on.sheet(_skilled("golpe", 20), "golpe", 8)["key"] == "furia"
    assert skills_on.sheet(_skilled("golpe", 20, "tiro"), "golpe", 8)["key"] == "tiro"
    assert skills_on.sheet(_skilled("golpe", 20, "leque"), "golpe", 8)["key"] == "furia"  # a do arcano não serve ao golpe
    plain = skills_on.sheet(_skilled("golpe", 20), "golpe", 8)
    lethal = _skilled("golpe", 20)
    lethal["talents"] = lethal["talents"] + ["letal"] * 5
    assert skills_on.sheet(lethal, "golpe", 8)["k"] > plain["k"]
    assert skills_on.sheet(_skilled("tanque", 20, "investida"), "tanque", 8)["garra"] == 8


def test_skills_change_how_the_pet_fights(skills_on):
    """Cada habilidade, sempre que a rede escolhe o especial (`decide` sempre): o Brado puxa e chama, a Investida atordoa no
    ponto, o Meteoro cai depois e a Fúria só sai depois da sequência no mesmo alvo."""
    skills_on.petpower.V2["decide"] = "sempre"
    row = {"id": 1, "user_id": 1, "name": "A", "element": "mare", "seed": 7}

    def fight(build: str, skill: str, foes: int = 2):
        me = petarena.fighter(row, _skilled(build, 30, skill), [], T0)
        others = [petarena.fighter(row | {"id": 2 + k, "seed": 8 + k}, _skilled("golpe", 0), [], T0) for k in range(foes)]
        _, rp = petarena.brawl([me] + others, [0] + [1] * foes, T0, 3)
        return [s for s in rp.get("skills", []) if s[1] == 0], rp

    used, rp = fight("tanque", "brado")
    assert used and all(s[2] == "brado" for s in used) and max(s[3] for s in used) >= 1
    used, rp = fight("tanque", "investida")
    assert used and all(s[2] == "investida" for s in used)
    used, rp = fight("arcano", "meteoro", 3)
    calls = [m for m in rp["fx"] if m[2] == "meteoro"]
    assert calls and any(s[2] == "meteoro" and s[0] >= calls[0][1] - 1e-6 for s in used)  # cai depois do aviso
    used, rp = fight("golpe", "furia", 1)
    first = next((s[0] for s in used if s[2] == "furia"), None)
    if first is not None:  # a fúria só depois de acertos seguidos no mesmo alvo
        hits = [s for s in rp["shots"] if s[1] == 0 and s[4] in (0, 1) and s[0] <= first]
        assert len(hits) >= skills_on.SKILLS["furia"]["hits"] - 1


# --- o contrato da garra (o checklist dos talentos v2, G1 a G9: docs/bichinho-talentos-v2-checklist.md) ------------------------

ROW = {"id": 1, "user_id": 1, "name": "A", "element": "mare", "seed": 7}


def _sturdy(fighter: dict, k: float = 20.0) -> dict:
    """Um alvo que aguenta: a luta dura o bastante para a habilidade sair (a Fúria pede acertos seguidos, o Meteoro junta dois
    poderes)."""
    fighter["hp_max"] *= k
    return fighter


def _garra_seen(monkeypatch) -> list:
    """Cada vez que a luta guarda a garra de alguém, a garra de verdade e o preço do poder (a reprise só guarda a fração, até 1)."""
    seen: list = []
    real = petpower.record_charge

    def spy(track, at, charge, cost, before=None):
        seen.append((charge, cost))
        return real(track, at, charge, cost, before)

    monkeypatch.setattr(petpower, "record_charge", spy)
    return seen


@pytest.mark.parametrize("model", [1.0, 0.0])
def test_the_garra_stays_between_zero_and_the_top_with_every_skill(skills_on, monkeypatch, model):
    """Com cada uma das nove habilidades (a rede sempre no especial), a habilidade sai e a garra nunca fica negativa nem passa do
    máximo. No modelo da v2 (1, o dono, 16/12/2026) o máximo é de dois poderes para todos; no de antes (0), o preço do poder, ou
    dois poderes para o Meteoro. Antes do contrato, os seis segundos do Avatar guardavam a garra sem teto, e os poderes saíam um
    atrás do outro no fim do modo (G3)."""
    skills_on.petpower.V2["decide"] = "sempre"
    skills_on.petpower.V2["garra"] = model
    seen = _garra_seen(monkeypatch)
    for key, spec in skills_on.SKILLS.items():
        seen.clear()
        me = petarena.fighter(ROW, _skilled(spec["build"], 30, key), [], T0)
        assert me["skill"]["key"] == key
        foes = 1 if key == "furia" else 2  # a Fúria pede acertos seguidos no mesmo alvo
        others = [_sturdy(petarena.fighter(ROW | {"id": 2 + k, "seed": 8 + k}, _skilled("golpe", 0), [], T0)) for k in range(foes)]
        _, rp = petarena.brawl([me] + others, [0] + [1] * foes, T0, 5)
        assert [s for s in rp.get("skills", []) if s[1] == 0], key
        top = skills_on.GARRA_TOP if model == 1 or key == "meteoro" else 1
        assert seen and all(-1e-9 <= charge <= top * cost + 1e-9 for charge, cost in seen), key


def test_the_skill_log_carries_what_the_drawing_needs(skills_on, monkeypatch):
    """O desenho de cada habilidade é um só (`petAbilityLayer` no app.js) e lê o registro da luta: o modo (a Fúria, o Leque, o Avatar)
    leva a hora em que acabou de verdade, e a página tem o desenho e o ícone das nove."""
    skills_on.petpower.V2["decide"] = "sempre"
    for key in ("furia", "leque", "avatar"):
        me = _sturdy(petarena.fighter(ROW, _skilled(petskills.SKILLS[key]["build"], 30, key), [], T0))
        foes = 1 if key == "furia" else 2
        others = [_sturdy(petarena.fighter(ROW | {"id": 2 + k, "seed": 8 + k}, _skilled("golpe", 0), [], T0)) for k in range(foes)]
        _, rp = petarena.brawl([me] + others, [0] + [1] * foes, T0, 5)
        rows = [s for s in rp.get("skills", []) if s[1] == 0 and s[2] == key]
        assert rows, key
        closed = [s for s in rows if len(s) > 4]
        assert closed and all(s[0] < s[4] <= s[0] + me["skill"]["dur"] + 1e-6 for s in closed), key  # a ficha (os graus mexem na duração)
    js = (__import__("pathlib").Path(__file__).resolve().parents[1] / "cardline" / "web" / "app.js").read_text()
    for key in petskills.SKILLS:
        for table in ("PET_ABILITY = {", "PET_ABILITY_ICONS = {", "PET_ABILITY_FX = {"):
            body = js.split(table, 1)[1].split("\n};", 1)[0]
            assert f"\n  {key}" in body or f" {key}: " in body or f"  {key}(" in body, (table, key)


def test_the_branch_points_count_grades_attribute_nodes_and_stones(skills_on):
    """Os pontos do galho que destravam a habilidade e as pedras (G7) são os da árvore na página: os graus, os nós de atributo e o
    custo das pedras. Antes, a habilidade contava só os graus, e as pedras contavam tudo."""
    st = _skilled("golpe", 6)
    assert pettalents.branch_spent(st, "golpe") == 6 and skills_on.chosen(st, "golpe") is None
    first = st["talents"][0]
    st["talent_tree"] = pettalents.new_tree() | {"gates": {first: {"1": "forca", "2": "destreza", "3": "forca", "4": "destreza"}}}
    assert pettalents.branch_spent(st, "golpe") == 10 and skills_on.chosen(st, "golpe") == "furia"
    st["talents"] = st["talents"] + ["atirador"]
    assert pettalents.branch_spent(st, "golpe") == 10 + skills_on.STONE_COST
    assert pettalents.branch_spent(st, "tanque") == 0


def test_the_meteor_saving_never_locks_the_power(skills_on):
    """Juntar para o Meteoro nunca trava o poder (G1): sem o especial, ele solta o poder como hoje e o Meteoro não sai; com o
    especial sempre, o Meteoro cai, e na recarga dele o poder volta a sair."""
    def fight(decide: str) -> dict:
        skills_on.petpower.V2["decide"] = decide
        me = _sturdy(petarena.fighter(ROW, _skilled("arcano", 30, "meteoro"), [], T0))
        others = [_sturdy(petarena.fighter(ROW | {"id": 2 + k, "seed": 8 + k}, _skilled("tanque", 9), [], T0)) for k in range(2)]
        return petarena.brawl([me] + others, [0, 1, 1], T0, 11)[1]

    rp = fight("nunca")
    assert not [s for s in rp.get("skills", []) if s[1] == 0] and [p for p in rp["powers"] if p[1] == 0]
    rp = fight("sempre")
    falls = [s for s in rp["skills"] if s[1] == 0 and s[2] == "meteoro"]
    powers = [p for p in rp["powers"] if p[1] == 0]  # o Meteoro que cai também entra em `powers`
    assert falls and len(powers) > len(falls)


def test_the_meteor_saving_does_not_vanish_in_a_friends_combo(skills_on, monkeypatch):
    """Quem junta para o Meteoro não solta junto com o amigo (G6): o combo zera a garra de quem entra, e os poderes guardados
    sumiam. Com o combo sempre e um amigo arcano ao lado, o Meteoro ainda cai."""
    skills_on.petpower.V2["decide"] = "sempre"
    monkeypatch.setattr(petpower, "COMBO_CHANCE", 1.0)
    me = _sturdy(petarena.fighter(ROW, _skilled("arcano", 30, "meteoro"), [], T0))
    mate = _sturdy(petarena.fighter(ROW | {"id": 2, "seed": 8}, _skilled("arcano", 9), [], T0))  # sem habilidade: 9 pontos no galho
    foes = [_sturdy(petarena.fighter(ROW | {"id": 3 + k, "seed": 9 + k}, _skilled("tanque", 9), [], T0)) for k in range(2)]
    _, rp = petarena.brawl([me, mate] + foes, [0, 0, 1, 1], T0, 17)
    sk = me["skill"]
    casts = [s[0] - sk["delay"] for s in rp["skills"] if s[1] == 0 and s[2] == "meteoro"]  # a reprise guarda a queda
    assert casts and [c for c in rp["combos"] if c[1][0] == 1]  # o Meteoro saiu, e o amigo chamou combos
    joined = [c[0] for c in rp["combos"] if 0 in c[1][1:]]
    # só entra na recarga do Meteoro (a reprise arredonda o tempo para 0,1 s: o combo na borda da recarga cai no mesmo décimo)
    assert all(any(cast - 1e-6 <= at < cast + sk["cd"] + .1 for cast in casts) for at in joined)


def test_the_fury_holds_the_power_from_the_hit_that_opens_it(skills_on):
    """Na Fúria o poder não sai, desde o golpe que a abre (G8), e a reprise mostra o fim de verdade (a garra que acaba, o alvo
    que muda), não o previsto (G2)."""
    skills_on.petpower.V2["decide"] = "sempre"
    me = petarena.fighter(ROW, _skilled("golpe", 30, "furia"), [], T0)
    foe = _sturdy(petarena.fighter(ROW | {"id": 2, "seed": 8}, _skilled("tanque", 9), [], T0))
    _, rp = petarena.brawl([me, foe], [0, 1], T0, 13)
    furies = [m for m in rp["fx"] if m[2] == "furia" and m[3] == 0]
    assert furies
    for start, end, _, _ in furies:
        assert not [p for p in rp["powers"] if p[1] == 0 and start <= p[0] < end]


def test_the_shell_burst_and_the_reflections_do_not_loop(skills_on, monkeypatch):
    """O estouro da Carapaça é do tipo espinho: não volta como espinho nem como reflexo (G4). Dois tanques com Carapaça, Espinhos e
    Muralha terminam a luta, e cada espinho ou estouro vem de um golpe direto ou de um estouro. O raio do estouro vai até o outro
    lado da areia só aqui: com o de verdade (12), quem bate de longe fica fora dele."""
    skills_on.petpower.V2["decide"] = "sempre"
    monkeypatch.setitem(skills_on.SKILLS["carapaca"], "radius", 200.0)

    def tank(pid: int, seed: int) -> dict:
        st = _skilled("tanque", 30, "carapaca")
        st["talents"] = st["talents"] + ["muralha"]
        return petarena.fighter(ROW | {"id": pid, "seed": seed}, st, [], T0)

    _, rp = petarena.brawl([tank(1, 7), tank(2, 8)], [0, 1], T0, 9, last=True)
    bursts = [s for s in rp["skills"] if s[2] == "carapaca" and s[3] > 0]
    back = [s for s in rp["shots"] if s[4] == 9]
    direct = [s for s in rp["shots"] if s[4] in (0, 1, 2, 6, 8)]
    assert bursts and len(back) <= len(direct) + sum(s[3] for s in bursts)


def test_the_shell_gives_back_to_whoever_hit_it_wherever_they_are(skills_on, monkeypatch):
    """A Carapaça devolve (`back`, a dose; o dono, 16/12/2026) a cada um que bateu nela a parte dele, onde ele estiver. Sem raio
    nenhum, quem bateu leva o estouro mesmo assim; com a volta desligada (0, o estouro em volta), ninguém."""
    skills_on.petpower.V2["decide"] = "sempre"
    monkeypatch.setitem(skills_on.SKILLS["carapaca"], "radius", 0.0)

    def burst_hits(back: float) -> int:
        monkeypatch.setitem(skills_on.SKILLS["carapaca"], "back", back)
        tank = petarena.fighter(ROW | {"id": 1, "seed": 7}, _skilled("tanque", 30, "carapaca"), [], T0)
        foe = petarena.fighter(ROW | {"id": 2, "seed": 8}, _skilled("golpe", 30), [], T0)
        _, rp = petarena.brawl([tank, foe], [0, 1], T0, 9, last=True)
        return sum(s[3] for s in rp["skills"] if s[2] == "carapaca" and len(s) > 4)

    assert burst_hits(.15) > 0
    assert burst_hits(0.0) == 0


def _lock_state(golpe: int, tanque: int) -> dict:
    """Um golpe com `golpe` graus no galho dele e o Vigor no II com o nó que abre o III, e `tanque` graus a mais no galho do tanque."""
    from cardline import pettalents
    state = _skilled("golpe", golpe)
    others = [k for k, s in petpower.TALENTS.items() if s.get("build") == "tanque" and k != "vigor" and not s.get("element")
              and s.get("tier") != "pedra"]
    state["talents"] += ["vigor", "vigor"] + [k for k in others for _ in range(5)][:tanque]
    state["talent_tree"] = pettalents.new_tree() | {"gates": {"vigor": {"1": "vida"}}}
    return state


def test_the_grade_three_of_another_branch_needs_twenty_points_there(skills_on):
    """A trava do grau III (o dono, 16/12/2026): o golpe leva o Vigor até o II; o III pede 20 pontos no galho do tanque. Com os 20,
    ele passa; o talento do próprio galho nunca trava; desligada, nada muda."""
    from cardline import pettalents
    blocked = _lock_state(golpe=25, tanque=0)
    assert "20 pontos" in (pettalents.talent_reason(blocked, "vigor", 3, 5) or "")
    assert pettalents.talent_reason(blocked, "letal", 3, 5) is None or "20 pontos" not in pettalents.talent_reason(blocked, "letal", 3, 5)
    assert pettalents.talent_reason(_lock_state(golpe=25, tanque=17), "vigor", 3, 5) is None  # 2 + 1 nó + 17 = 20 no tanque
    skills_on.LIVE.discard("trava")
    assert pettalents.talent_reason(blocked, "vigor", 3, 5) is None


def test_the_ruler_tree_stops_other_branch_talents_at_grade_two(skills_on, monkeypatch):
    """Na régua (`petskills.tree_kit`), o tanque do 400 leva as magias do híbrido só até o II (o resto vai para a magia seguinte),
    e o galho dele segue completo."""
    from collections import Counter
    from pathlib import Path
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parent.parent / "scripts"))  # a régua mora em scripts/
    kit = skills_on.tree_kit("tanque", 400, "mare")
    ranks = Counter(kit["talents"])
    magic = [k for k in ranks if petpower.TALENTS[k]["build"] == "arcano"]
    assert magic and all(ranks[k] <= 2 for k in magic)
    assert ranks["vigor"] == 5 and ranks["casca"] == 5



def test_the_v2_garra_releases_the_power_without_waiting_for_a_hit(skills_on):
    """O modelo da garra da v2 (o dono, 16/12/2026): a garra cheia solta o poder sem esperar o golpe. Um bichinho que bate devagar
    e enche três poderes por golpe solta mais poderes no modelo da v2 (até dois no golpe e o resto entre um golpe e outro) que no de
    antes (um por golpe, e a sobra guardada)."""
    def powers(model: float) -> int:
        skills_on.petpower.V2["garra"] = model
        me = _sturdy(petarena.fighter(ROW, _skilled("arcano", 0), [], T0))
        foe = _sturdy(petarena.fighter(ROW | {"id": 2, "seed": 8}, _skilled("golpe", 0), [], T0))
        me["rate"], me["gain"] = 0.3, 3.0 * me["every"]  # um golpe a cada três segundos, três poderes de garra em cada
        _, rp = petarena.brawl([me, foe], [0, 1], T0, 5)
        return sum(1 for p in rp["powers"] if p[1] == 0)
    assert powers(1.0) > powers(0.0)


def test_the_v2_launcher_speeds_the_garra_not_the_blow(skills_on):
    """No modelo da v2 o Lançador (a pedra do arcano) acelera a garra, não o golpe: o golpe segue o mais rápido das builds."""
    st = _skilled("arcano", 30)
    st["talents"] = st["talents"] + ["lancador"]
    skills_on.petpower.V2["garra"] = 0.0
    old = petarena.fighter(ROW, st, [], T0)
    skills_on.petpower.V2["garra"] = 1.0
    new = petarena.fighter(ROW, st, [], T0)
    assert new["rate"] < old["rate"] and new["gain"] > old["gain"]


def test_each_talent_shows_what_it_really_moves_in_the_sheet(settings, people):
    """O valor de verdade de cada talento (a entrega 1 da revisão dos talentos, 15/12/2026): a Ficha sem os graus dele e com eles,
    e com o próximo grau. Acima de 50% de crítico, o Certeiro rende bem menos que o texto promete; o talento que não mexe na
    Ficha (a Vastidão, a área do poder) volta vazio; e só o dono vê, pela rota do bichinho (o token do escopo alcança)."""
    con, boss, friend, third = people
    pid = pet.hatch(con, boss.id, None, "Mira", now=T0)
    patch_state(con, pid, **WELL, talents=["certeiro"] * 3 + ["vastidao"] * 2,
                stats={"vida": 140, "forca": 220, "inteligencia": 160, "destreza": 2000, "velocidade": 150, "defesa": 100})
    v = pet.talent_values(con, boss.id, now=T0 + 60)
    assert v["pet"] == pid and v["base"]["raw_crit"] > .5 and v["base"]["crit_cost"] >= 10
    cert = v["talents"]["certeiro"]
    before, after = cert["now"]["crit"]
    assert cert["rank"] == 3 and before < after < before + .05  # o texto promete 16 pontos; acima de 50%, rende menos de 5
    assert cert["next"]["crit"][1] > cert["next"]["crit"][0]
    assert v["talents"]["vastidao"]["rank"] == 2 and v["talents"]["vastidao"]["now"] == {}  # age na luta (a área), não na Ficha
    letal = v["talents"]["letal"]
    assert "now" not in letal and letal["next"]["crit_k"][1] > letal["next"]["crit_k"][0]
    with pytest.raises(LookupError):
        pet.talent_values(con, friend.id, now=T0 + 60)  # sem bichinho
    assert auth.token_allows("bichinho", "/api/pet/talentos/valor")
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        got = client.get("/api/pet/talentos/valor")
        assert got.status_code == 200 and got.json()["pet"] == pid and "certeiro" in got.json()["talents"]
        client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
        assert client.get("/api/pet/talentos/valor").status_code == 404


def test_the_wall_counts_the_protected_that_passed_by_the_element_they_shrug_off(monkeypatch):
    """O porquê do muro (a entrega 1 da revisão dos talentos, 15/12/2026): a rodada conta os protegidos que passaram, pelo elemento
    que eles não sentem, e a leva protegida diz, com o nome dele, qual protegido ele não fere."""
    place = "pico"
    row = {"id": 1, "user_id": 1, "name": "Faísca", "element": "raio", "seed": 1}
    state = pet._fresh(dict.fromkeys(pet.STATS, 300), T0, 1) | WELL | {"place": place}
    monster = petdefense._monster("gosma", petdefense.MONSTERS["gosma"], 3_000, 0.0, "raio", None) | {"lane": 0}
    monkeypatch.setattr(petdefense, "roster", lambda *_: [monster | {"immune": "raio"}])
    res = petdefense.simulate(place, 1_000, [petdefense.fighter(row, state, None, T0, True, place)])
    assert res["leaks"] == 1 and res["shut_out"] == {"raio": 1}
    beast = next(b for b in petdefense.bestiary(1_000, place, row, state) if b["key"] == "protegido")
    assert "Raio" in beast["you"] and "Faísca" in beast["you"] and "1.000" in beast["you"]
    assert "you" not in next(b for b in petdefense.bestiary(1_000, place) if b["key"] == "protegido")
    plain = row | {"element": "neutro"}  # o protegido sai da roda: quem não tem elemento não tem um que ele não fere
    assert "you" not in next(b for b in petdefense.bestiary(1_000, place, plain, state | {"element": "neutro"}) if b["key"] == "protegido")


# --- a rodada 5 dos talentos v2: o combate (o I12 e o P1; docs/bichinho-talentos-v2-rodada5-combate.md) ----------------------

def test_the_garra_over_the_top_feeds_the_next_burst_instead_of_vanishing(skills_on):
    """A sobra da garra (o I12, o dono aprovou em 16/12/2026): o que passa do teto fica guardado, até um poder, e sai somado ao
    próximo estouro; o resto se perde. No jogo (o jeito 2, o dono em 21/12/2026) só quem leva o Meteoro guarda; no jeito 1, todos.
    Sem a peça (`V2["sobra"] = 0`), tudo o que passa se perde, como antes."""
    assert skills_on.surplus_mode() == 2
    fury = {"charge": 35.0, "skill": {"key": "furia"}}
    assert skills_on.overflow(fury, 20.0, 10) == pytest.approx(1.5) and not fury.get("surplus")  # a Fúria perde a sobra, como hoje
    f = {"charge": 35.0, "skill": {"key": "meteoro"}}
    assert skills_on.overflow(f, 20.0, 10) == pytest.approx(.5)  # 1,5 poder acima: um vira sobra, meio se perde
    assert f["charge"] == 20.0 and f["surplus"] == pytest.approx(1.0)
    f["charge"] = 25.0
    assert skills_on.overflow(f, 20.0, 10) == pytest.approx(.5)  # a sobra já está cheia
    assert skills_on.take_surplus(f) == pytest.approx(1.0) and f["surplus"] == 0.0 and skills_on.take_surplus(f) == 0.0
    skills_on.petpower.V2["sobra"] = 1.0  # a régua: todo estouro leva a sobra
    h = {"charge": 35.0}
    assert skills_on.overflow(h, 20.0, 10) == pytest.approx(.5) and h["surplus"] == pytest.approx(1.0)
    skills_on.petpower.V2["sobra"] = 0.0
    g = {"charge": 35.0, "hits": 35.0}
    assert skills_on.overflow(g, 20.0, 10) == pytest.approx(1.5) and not g.get("surplus")
    assert skills_on.overflow(g, 20.0, 10, "hits") == pytest.approx(1.5) and g["hits"] == 20.0  # a defesa e os chefões guardam em `hits`


def test_the_arena_spends_the_surplus_on_the_power(skills_on):
    """Na arena, quem enche mais garra do que o teto guarda bate mais forte com a sobra (o mesmo combate, a mesma semente)."""
    def left(sobra: float) -> float:
        skills_on.petpower.V2["sobra"] = sobra
        me = _sturdy(petarena.fighter(ROW, _skilled("arcano", 0), [], T0))
        foe = _sturdy(petarena.fighter(ROW | {"id": 2, "seed": 8}, _skilled("golpe", 0), [], T0), 200.0)
        me["rate"], me["gain"] = 0.3, 3.0 * me["every"]  # três poderes de garra por golpe: um passa do teto de dois
        foe["rate"] = .01
        petarena.brawl([me, foe], [0, 1], T0, 5)
        return foe["hp"]
    assert left(1.0) < left(0.0)


def _boss_room(build: str, key: str | None, others: tuple = ("golpe", "arcano", "tanque"), place: str = "praia") -> list[dict]:
    room = []
    for n, (b, sk) in enumerate([(build, key)] + [(o, None) for o in others]):
        room.append(petreunion.brawler(ROW | {"id": n + 1, "seed": 7 + n}, _skilled(b, 30, sk), [], T0, place, True) | {"awake": True, "auto_k": 0})
    return room


def _bro(place: str, k: int) -> dict:
    s = petdefense.BOSSES[place]
    return {"k": k, "place": place, "key": s["key"], "label": s["label"], "element": s.get("element"), "role": petreunion.ROLE_OF[place],
            "hp": petreunion.HP, "hp_max": petreunion.HP, "alive": True}


def test_the_skill_enters_the_defense_and_boss_sheets_only_with_the_key_on():
    """O P1 (a regra do motor único): a habilidade entra na ficha da defesa e na dos chefões pelo lutador, com a mesma conta da
    arena. Com a chave desligada, as duas fichas não ganham campo nenhum."""
    from cardline import petskills
    petskills.disable()
    st = _skilled("golpe", 30, "tiro")
    assert "skill" not in petdefense.fighter(ROW, st, [], T0, True, "praca")
    assert "skill" not in petreunion.brawler(ROW, st, [], T0, "praia", True)
    petskills.enable(("habilidades",))
    try:
        d, b, a = (petdefense.fighter(ROW, st, [], T0, True, "praca"), petreunion.brawler(ROW, st, [], T0, "praia", False),
                   petarena.fighter(ROW, st, [], T0))
        assert d["skill"]["key"] == b["skill"]["key"] == a["skill"]["key"] == "tiro"
        assert d["skill"]["k"] == b["skill"]["k"] == a["skill"]["k"]  # os números são os mesmos: a ficha é uma só
    finally:
        petskills.disable()


@pytest.mark.parametrize("key", ["furia", "tiro", "cambalhota", "leque", "meteoro", "avatar", "investida", "brado", "carapaca"])
def test_each_skill_fires_in_the_defense_and_against_the_bosses(skills_on, key):
    """O P1: cada uma das nove sai na defesa e nos chefões, no Automático (pronta e na ocasião dela, `petskills.FIELDS`). O Leque
    pede dois alvos: contra um chefão sozinho não sai, mas sai na Reunião; a Cambalhota, a Carapaça e o Brado pedem quem morda: no
    Forte (o caminho) ninguém chega no posto."""
    build = skills_on.SKILLS[key]["build"]
    room = _boss_room(build, key)
    trio = [next(x for x, r in petreunion.ROLE_OF.items() if r == role) for role in petreunion.ORDER]
    reuniao = petreunion.fight([dict(p) for p in room], [0] * 4, [False] * 4, [_bro(p, k) for k, p in enumerate(trio)], f"t:{key}", 1.0,
                               record=True)
    assert reuniao["log"]["hab:" + key] >= 1
    assert any(s[1] == 0 and s[2] == key for s in reuniao["replay"]["skills"]) or key == "meteoro" and reuniao["replay"]["skills"]
    evento = petreunion.fight([dict(p) for p in room], [0] * 4, [False] * 4, [_bro("praia", 0)], f"t:{key}", 1.0,
                              event=petreunion.solo_event("praia", {"keys": []}, 1, False))
    if key == "leque":
        assert evento["log"]["hab:leque"] == 0  # um chefão sozinho, sem crias: o Leque espera
    elif key in ("furia", "tiro", "meteoro", "avatar", "investida"):
        assert evento["log"]["hab:" + key] >= 1
    for place in ("praca", "forte"):
        f = petdefense.fighter(ROW, _skilled(build, 30, key) | {"place": place}, [], T0, True, place)
        mate = petdefense.fighter(ROW | {"id": 2, "seed": 9}, _skilled("golpe", 30) | {"place": place}, [], T0, True, place)
        uses = petdefense.simulate(place, 60, [f, mate] if key == "brado" else [f], seed="t")["skill_uses"][0]  # o Brado pede um amigo
        assert (uses.get(key, 0) >= 1) == (place == "praca" or key not in ("cambalhota", "carapaca", "brado"))
    if key == "brado":  # sozinho na sobrevivência ele já leva todas as mordidas: o Brado não gasta a garra à toa
        f = petdefense.fighter(ROW, _skilled(build, 30, key) | {"place": "praca"}, [], T0, True, "praca")
        assert petdefense.simulate("praca", 60, [f], seed="t")["skill_uses"][0].get("brado", 0) == 0


def test_the_v2_garra_never_banks_above_two_powers_in_the_defense_and_bosses(skills_on, monkeypatch):
    """A garra da v2 nos três campos (o P1): na defesa e nos chefões ela também para no teto de dois poderes (o que passa vira a
    sobra ou se perde), e a garra cheia solta dois poderes no mesmo golpe. Antes, ali, a sobra crescia sem teto."""
    seen = _garra_seen(monkeypatch)
    f = petdefense.fighter(ROW, _skilled("arcano", 30, "leque") | {"place": "praca"}, [], T0, True, "praca")
    f["gain"] = 3.0 * f["every"]
    petdefense.simulate("praca", 60, [f], record=True, seed="t")
    room = _boss_room("arcano", "avatar")
    room[0]["gain"] = 3.0 * room[0]["every"]
    petreunion.fight(room, [0] * 4, [False] * 4, [_bro("praia", 0)], "t", 1.0, record=True,
                     event=petreunion.solo_event("praia", {"keys": []}, 1, False))
    assert seen and all(-1e-9 <= charge <= 2 * cost + 1e-9 for charge, cost in seen)


def test_the_investida_stun_on_a_boss_has_the_arena_cap(skills_on):
    """O chefão atordoado pela Investida segue a regra do atordoado da arena: até 2 s, e de novo logo depois dura a metade (dois
    tanques não o prendem para sempre). Medido pelo tempo em que o chefão deixa de bater numa luta com quatro tanques."""
    room = _boss_room("tanque", "investida", others=("tanque", "tanque", "tanque"))  # os quatro com a Investida (a primeira do cardápio)
    res = petreunion.fight([dict(p) for p in room], [0] * 4, [False] * 4, [_bro("praia", 0)], "t", 1.0, record=True,
                           event=petreunion.solo_event("praia", {"keys": []}, 1, False))
    jumps, stunned = res["log"]["hab:investida"], res["log"]["chefão atordoado"]
    assert jumps >= 4 and 0 < stunned < petarena.CAPS["stun"] * jumps  # o teto e o retorno decrescente: menos que 2 s por salto
    assert stunned < .5 * res["t"]  # e o chefão passa a maior parte da luta solto


def test_the_protected_follows_the_same_rule_with_the_v2_skills(skills_on, monkeypatch):
    """O P2: a habilidade segue a regra do protegido de sempre (o golpe não o fere, o estouro pega os vizinhos, o combo passa), e a
    leva protegida do bestiário diz o que a habilidade dele faz no protegido."""
    place = "pico"
    row = {"id": 1, "user_id": 1, "name": "Faísca", "element": "raio", "seed": 1}
    state = _skilled("golpe", 30, "tiro") | {"place": place}
    shielded = petdefense._monster("gosma", petdefense.MONSTERS["gosma"], 3_000, 0.0, "raio", None) | {"lane": 0, "immune": "raio"}
    monkeypatch.setattr(petdefense, "roster", lambda *_: [shielded])
    res = petdefense.simulate(place, 1_000, [petdefense.fighter(row, state, None, T0, True, place)], seed="t")
    assert res["skill_uses"][0].get("tiro", 0) >= 1 and res["shut_out"] == {"raio": 1}  # o tiro saiu e não o feriu
    beast = next(b for b in petdefense.bestiary(1_000, place, row, state) if b["key"] == "protegido")
    assert beast["you"].endswith(skills_on.IMMUNE["tiro"])
    arcane = _skilled("arcano", 30, "meteoro") | {"place": place}
    plain = dict(shielded, immune=None, x0=0.0)
    monkeypatch.setattr(petdefense, "roster", lambda *_: [shielded, plain])
    res = petdefense.simulate(place, 1_000, [petdefense.fighter(row, arcane, None, T0, True, place)], seed="t")
    assert res["skill_uses"][0].get("meteoro", 0) >= 1 and res["shut_out"] == {"raio": 1} and res["kills"] >= 1  # o vizinho cai


@pytest.mark.parametrize("build", ["golpe", "arcano", "tanque"])
def test_every_defense_place_runs_with_the_v2_skills(skills_on, build):
    """A rodada da defesa com a v2 ligada, em todo lugar e com o chefão (que atordoa e cega os postos): nenhum estado da habilidade
    toma o nome de uma regra do lugar (o "hold" da garra apagava o atordoado do chefão)."""
    for k, place in enumerate(petdefense.SURVIVAL + petdefense.FORTS):
        key = skills_on.menu(build)[k % 3]
        f = petdefense.fighter(ROW, _skilled(build, 30, key) | {"place": place}, [], T0, True, place)
        for level in (20, 1_500):  # o chefão do lugar vem a cada dez níveis
            res = petdefense.simulate(place, level, [f], seed="t")
            assert res["time"] > 0 and "skill_uses" in res

def test_the_boss_prize_goes_by_participation_damage_holding_and_helping():
    """A participação (21/12/2026, o dono: "podemos fazer por participação, precisa colocar em algo pro suporte também"): a parte
    de cada conta num chefão sai do dano, do que segurou e do que ajudou. A soma não muda (o prêmio é o mesmo, só a divisão), a
    fatia sem ninguém volta para o dano, e quem só aguenta não passa da parte média da sala."""
    from cardline import petlive as L

    def whole(parts: dict) -> dict:
        return {u: sum(v.values()) for u, v in parts.items()}

    # só o dano: nada muda
    only = whole(L.participation({1: 60.0, 2: 40.0}, {}, {}))
    assert only == pytest.approx({1: 60.0, 2: 40.0})
    # o tanque que segurou e o suporte que ajudou entram; a soma é a mesma
    points, held, aid = {1: 50.0, 2: 30.0, 3: 15.0, 4: 5.0}, {1: 1.0, 2: 1.0, 3: 8.0}, {4: 3.0}
    got = L.participation(points, held, aid)
    assert sum(whole(got).values()) == pytest.approx(sum(points.values()))
    assert set(got[3]) == set(L.PARTS) and got[3]["segurou"] > got[3]["dano"] and got[4]["ajudou"] > got[4]["dano"]
    assert whole(got)[3] > points[3] and whole(got)[4] > points[4]  # o tanque e o suporte levam mais que pelo dano
    assert whole(got)[1] < points[1]  # e quem mais bateu cede um pouco
    assert all(v["segurou"] + v["ajudou"] <= sum(points.values()) / len(points) + 1e-9 for v in got.values())  # o teto
    # sem ninguém ajudando, a fatia da ajuda volta para o dano
    no_aid = L.participation(points, held, {})
    assert all(v["ajudou"] == 0 for v in no_aid.values())
    assert sum(v["dano"] for v in no_aid.values()) == pytest.approx(sum(points.values()) * (1 - L.PART_HELD))
    # quem só aguenta (não bate): no máximo a parte média da sala, e não passa da média de quem bate
    room = {1: 40.0, 2: 35.0, 3: 25.0, 9: 0.0}
    tank = whole(L.participation(room, {1: 2.0, 2: 2.0, 3: 2.0, 9: 50.0}, {}))
    assert 0 < tank[9] <= sum(room.values()) / len(room) + 1e-9
    assert tank[9] <= sum(tank[u] for u in (1, 2, 3)) / 3 + 1e-9
    # e, quando ele também bate, leva mais que sem bater (bater nunca tira parte)
    hits = whole(L.participation(room | {9: 10.0}, {1: 2.0, 2: 2.0, 3: 2.0, 9: 50.0}, {}))
    assert hits[9] / sum(hits.values()) > tank[9] / sum(tank.values())
    # o teto: um só segurando tudo numa sala grande não passa da parte média
    big = {u: 10.0 for u in range(1, 10)} | {99: 0.0}
    alone = whole(L.participation(big, {99: 1.0}, {}))
    assert alone[99] == pytest.approx(sum(big.values()) / len(big))


def test_the_reunion_fight_counts_what_each_pet_held_from_each_brother(monkeypatch):
    """O que cada bichinho segurou de cada irmão (`held`): o golpe que veio nele enquanto ele era o alvo do irmão, do tamanho que
    veio (até a vida dele). Só a conta: a luta sai igual com ou sem ela (o mesmo sorteio)."""
    from cardline import petreunion as R
    monkeypatch.setattr(R, "HP_UNIT", 300_000.0)

    def one(i: int, **kw) -> dict:
        return {"pet": 100 + i, "user": 10 + i, "name": f"b{i}", "element": "brasa", "element2": None, "hp_max": 1000.0, "dmg": 40.0,
                "splash": 60.0, "rate": 1.5, "reach": 18.0, "speed": 8.0, "armor": 40.0, "dex": 60.0, "crit": .1, "critdmg": 0.0, "every": 4,
                "guard": 0.0, "thorns": 0.0, "regen": 0.0, "lifesteal": 0.0, "spell_heal": 0.0, "taunt": 0.0, "pref": .7, "brave": 0.0,
                "awake": True} | kw

    trio = ("geleira", "praca", "abismo")
    bros = lambda: [{"k": k, "slot": k, "place": p, "key": petdefense.BOSSES[p]["key"], "label": petdefense.BOSSES[p]["label"],  # noqa: E731
                     "element": petdefense.BOSSES[p].get("element"), "role": R.ORDER[k], "hp": R.HP, "hp_max": R.HP, "alive": True}
                    for k, p in enumerate(trio)]
    # o tanque cola e provoca; os outros batem de longe
    pets = [one(0, hp_max=6000.0, armor=400.0, taunt=1.0, pref=.1, brave=1.0)] + [one(i) for i in range(1, 5)]
    res = R.fight([dict(p) for p in pets], [0] * 5, [False] * 5, bros(), "segurou", 1.0)
    again = R.fight([dict(p) for p in pets], [0] * 5, [False] * 5, bros(), "segurou", 1.0)
    assert [p["dealt"] for p in res["pets"]] == [p["dealt"] for p in again["pets"]]
    held = [sum(p["held"]) for p in res["pets"]]
    assert held[0] > 0 and held[0] == max(held)  # quem provoca segura mais
    assert all(sum(p["held"]) <= sum(p["took"]) + 1e-9 for p in res["pets"])  # segurar é parte do que veio nele


def test_the_forge_guarantee_keeps_the_average_cost_and_ends_the_bad_luck():
    """A garantia da forja (22/12/2026, a sugestão #74): a média de falhas de cada + é a de antes, e o azar tem fim."""
    for to in range(petgear.REFINE_BREAK, petgear.REFINE_MAX + 1):
        p, alive, mean = petgear.REFINE_CHANCE[to], 1.0, 0.0
        chances = [petgear.chance(to, k) for k in range(petgear.sure_at(to))]
        assert chances == sorted(chances) and chances[-1] == 1 and chances[-2] < 1
        for c in chances:  # a conta exata: a chance de chegar a cada tentativa vezes a de falhar nela
            alive *= 1 - c
            mean += alive
        assert mean == pytest.approx((1 - p) / p, rel=.01)
    assert petgear.chance(6, 50) == petgear.REFINE_CHANCE[6] and petgear.sure_at(6) is None  # antes do +10, nada muda
    unique = petgear.uniquify({"kind": "luvas", "shape": 0, "rarity": "lendario", "level": 50, "element": None, "seed": 3})
    assert petgear.gem_info(unique)["chance"] == petgear.REFINE_CHANCE[10]  # a troca de pedra não muda


def test_the_forge_remembers_the_fails_of_each_step_and_logs_every_try(settings, people, monkeypatch):
    con, boss, *_ = people
    gota = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, gota, coins=10 ** 9)
    with con:
        petgear.give(con, boss.id, "po", 10 ** 6)
        petgear.give(con, boss.id, "pedra", 1000)
        gid = petgear.add(con, boss.id, {"kind": "luvas", "shape": 0, "rarity": "raro", "level": 50, "element": None, "seed": 3}, "teste", T0)
        con.execute("UPDATE pet_gear SET refine = 13 WHERE id = ?", (gid,))
    item = lambda: petgear.own(con, boss.id, gid)  # noqa: E731
    monkeypatch.setattr(petgear, "ROLL", lambda: .999)
    sure = petgear.sure_at(14)
    for k in range(sure - 1):
        info = petgear.refine_info(item())
        assert info["fails"] == k and info["chance"] == petgear.chance(14, k) and info["chance_next"] == petgear.chance(14, k + 1)
        pet.act(con, boss.id, "forjar", f"{gid}:pedra:volta", now=T0 + 1)
    assert petgear.refine_info(item())["risk"] == "nada" and petgear.refine_info(item())["guard"] is None  # a certa não pede pedra
    pet.act(con, boss.id, "forjar", f"{gid}:pedra:volta", now=T0 + 2)  # a certa
    assert item()["refine"] == 14 and petgear.fails_of(item()) == {}
    pet.act(con, boss.id, "forjar", f"{gid}:pedra", now=T0 + 3)  # sem "Não voltar", o item volta, e a conta do +15 fica
    assert item()["refine"] == 13 and petgear.fails_of(item()) == {"15": 1}
    pet.act(con, boss.id, "forjar", f"{gid}:pedra", now=T0 + 4)
    assert item()["refine"] == 12 and petgear.fails_of(item()) == {"15": 1, "14": 1}
    rows = con.execute("SELECT goal, fails, chance, result, stones FROM pet_forge ORDER BY id").fetchall()
    assert len(rows) == sure + 2
    assert tuple(rows[0]) == (14, 0, petgear.chance(14), "segurou", 15)
    assert tuple(rows[sure - 1]) == (14, sure - 1, 1.0, "certo", 0)
    assert tuple(rows[-1]) == (14, 0, petgear.chance(14), "voltou", 1)
    monkeypatch.setattr(petgear, "ROLL", iter((.999, 0.0)).__next__)
    pet.act(con, boss.id, "forjar", str(gid), now=T0 + 5)  # sem pedra nenhuma, partiu
    assert con.execute("SELECT result FROM pet_forge ORDER BY id DESC").fetchone()[0] == "partiu"


def test_the_forge_counter_migrates_an_old_chest(tmp_path):
    path = tmp_path / "antigo.db"
    db.connect(path).close()
    raw = sqlite3.connect(path)
    raw.executescript("ALTER TABLE pet_gear RENAME COLUMN fails TO outra; DROP TABLE pet_forge; PRAGMA user_version = 96;")
    raw.close()
    con = db.connect(path)
    assert "fails" in {r[1] for r in con.execute("PRAGMA table_info(pet_gear)")}
    assert con.execute("SELECT COUNT(*) FROM pet_forge").fetchone()[0] == 0
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION >= 97
