"""O bichinho: a rede neural, o desenho, o nascimento de uma pipeline, o cuidado, o treino, as pipelines e o rancho."""

import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from cardline import accounts, auth, db, follows, pet, petart, petbrain, pipeline
from cardline.collection import register, save_scan
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas  # cada conta entra com a própria sessão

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
                                ({"falha": 1.0}, "emburra"), ({"trabalho": 1.0}, "observa")):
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


# --- o desenho ------------------------------------------------------------------------------------

def test_the_sprite_comes_from_the_seed_the_element_and_the_stage():
    young = petart.sprite(42, "brasa", "filhote")
    assert young == petart.sprite(42, "brasa", "filhote")
    assert young["palette"] == list(petart.PALETTES["brasa"])
    assert set(young["frames"]) == set(petart.POSES)
    for frames in young["frames"].values():
        for frame in frames:
            assert len(frame) == 16 and all(len(row) == 16 and set(row) <= set(".12345") for row in frame)
    assert len(young["frames"]["idle"]) == 2 and young["frames"]["idle"][0] != young["frames"]["idle"][1]  # ele respira
    filled = lambda frame: sum(ch != "." for row in frame for ch in row)
    adult = petart.sprite(42, "brasa", "adulto", "forca")
    assert filled(adult["frames"]["idle"][0]) > filled(young["frames"]["idle"][0])  # cresce com a fase
    assert adult["frames"]["idle"][0] != petart.sprite(42, "brasa", "adulto", "defesa")["frames"]["idle"][0]  # a forma muda o corpo
    assert petart.sprite(42, "mare", "filhote")["frames"]["idle"][0] != young["frames"]["idle"][0]  # o enfeite do elemento
    shapes = {petart.traits(seed)["shape"] for seed in range(40)}
    assert shapes == set(petart.SHAPES)
    # todas as combinações desenham sem sair da grade
    for seed in range(12):
        for element in petart.PALETTES:
            for stage in petart.DIMS:
                for form in (None, *pet.STATS):
                    petart.sprite(seed, element, stage, form)
    assert len(petart.egg(3)) == 2


# --- nascer ---------------------------------------------------------------------------------------

def test_a_pipeline_hatches_a_pet_of_its_dominant_colour_and_the_same_pipeline_gives_the_same_pet(settings, people):
    con, boss, friend, _ = people
    run_id = done_run(settings, con, boss.id, RUBY)
    steel = done_run(settings, con, boss.id, [("steel_1", .1), ("steel_2", .2), ("ruby_1", .2)], name="b.mp4")
    found = {d["run_id"]: d for d in pet.discs(con, boss.id)}
    assert (found[run_id]["element"], found[steel]["element"]) == ("brasa", "rocha")
    assert found[run_id]["cards"] == 3 and found[run_id]["suggest"]
    with pytest.raises(ValueError, match="nome"):
        pet.hatch(con, boss.id, run_id, "  ")
    with pytest.raises(LookupError):  # a pipeline de outra conta não choca
        pet.hatch(con, friend.id, run_id, "Intruso")
    pet_id = pet.hatch(con, boss.id, run_id, "Faísca", now=T0)
    row = con.execute("SELECT * FROM pets WHERE id = ?", (pet_id,)).fetchone()
    assert (row["element"], row["game"], row["run_id"], row["name"]) == ("brasa", "lorcana", run_id, "Faísca")
    stats = state_of(con, pet_id)["stats"]
    assert stats["forca"] == max(stats.values())  # as cartas de rubi puxam a força
    with pytest.raises(ValueError, match="Aposente"):
        pet.hatch(con, boss.id, steel, "Outro")
    # aposentado, vai para o salão; a mesma pipeline dá o mesmo bichinho, com um décimo das forças do anterior
    patch_state(con, pet_id, stats=stats | {"defesa": 200})
    pet.retire(con, boss.id, now=T0 + DAY)
    again = pet.hatch(con, boss.id, run_id, "Faísca II", now=T0 + DAY)
    second = con.execute("SELECT * FROM pets WHERE id = ?", (again,)).fetchone()
    assert second["seed"] == row["seed"]
    assert state_of(con, again)["stats"]["defesa"] == stats["defesa"] + 20
    view = pet.view(con, boss.id, boss, now=T0 + DAY)
    assert [h["name"] for h in view["hall"]] == ["Faísca"]
    assert "Herdou" in view["diary"][-1]["text"]
    # sem pipeline: o ovo do rancho
    egg = pet.hatch(con, friend.id, None, "Ovinho", now=T0)
    assert con.execute("SELECT element, game FROM pets WHERE id = ?", (egg,)).fetchone()[:] == ("neutro", None)


# --- o tempo e o cuidado --------------------------------------------------------------------------

def test_the_needs_fall_slowly_stop_at_a_floor_and_the_pet_hibernates_instead_of_dying(settings, people):
    con, boss, *_ = people
    pet.hatch(con, boss.id, None, "Bolota", now=T0)
    day = pet.view(con, boss.id, boss, now=T0 + DAY)["pet"]
    assert day["needs"]["food"] == 20 and 30 < day["needs"]["joy"] < 40 and day["needs"]["energy"] == 100
    assert day["mood"]["express"] == "pede" and "fome" in day["mood"]["text"]
    week = pet.view(con, boss.id, boss, now=T0 + 7 * DAY)["pet"]
    assert (week["needs"]["food"], week["needs"]["joy"], week["hibernating"]) == (15, 15, False)  # o piso: ninguém morre
    asleep = pet.view(con, boss.id, boss, now=T0 + 30 * DAY)["pet"]
    assert asleep["hibernating"] and asleep["mood"]["pose"] == "sleep"
    # o primeiro cuidado acorda, sem cobrar o tempo parado
    out = pet.act(con, boss.id, "comer", "racao", now=T0 + 30 * DAY)
    assert "hibernação" in out["text"] and out["pose"] == "eat"
    back = pet.view(con, boss.id, boss, now=T0 + 30 * DAY + 60)["pet"]
    assert not back["hibernating"] and back["needs"]["food"] == 45


def test_care_feeds_cheers_and_rests_and_says_what_to_do_when_it_cannot(settings, people):
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    pet.act(con, boss.id, "comer", "racao", now=T0)
    with pytest.raises(ValueError, match="barriga cheia"):
        pet.act(con, boss.id, "comer", "racao", now=T0 + 1)
    with pytest.raises(ValueError, match="pipelines"):  # a iguaria só vem das pipelines
        patch_state(con, pet_id, food=50.0)
        pet.act(con, boss.id, "comer", "iguaria", now=T0 + 2)
    assert "petisco" in pet.act(con, boss.id, "comer", "petisco", now=T0 + 3)["text"]  # o ovo vem com um
    assert state_of(con, pet_id)["treats"]["petisco"] == 0
    # o carinho repetido vale cada vez menos
    joy = [state_of(con, pet_id)["joy"]]
    patch_state(con, pet_id, joy=40.0)
    for k in range(3):
        before = state_of(con, pet_id)["joy"]
        pet.act(con, boss.id, "carinho", now=T0 + 10 + k)
        joy.append(state_of(con, pet_id)["joy"] - before)
    assert joy[1] > joy[2] > joy[3] > 0
    # dormindo, só acordar; dormindo a energia volta mais rápido
    patch_state(con, pet_id, energy=20.0)
    pet.act(con, boss.id, "descansar", now=T0 + 100)
    with pytest.raises(ValueError, match="dormindo"):
        pet.act(con, boss.id, "brincar", now=T0 + 200)
    napping = pet.view(con, boss.id, boss, now=T0 + 100 + 3 * HOUR)["pet"]
    assert napping["asleep"] and napping["needs"]["energy"] == 70
    pet.act(con, boss.id, "acordar", now=T0 + 100 + 3 * HOUR)
    assert not pet.view(con, boss.id, boss, now=T0 + 100 + 3 * HOUR)["pet"]["asleep"]
    with pytest.raises(ValueError):
        pet.act(con, boss.id, "voar", now=T0)


def test_training_is_the_pets_decision_and_praise_or_scolding_teaches_it(settings, people):
    con, boss, *_ = people
    pet_id = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    # descansado, alimentado e com vínculo: obedece e a força sobe
    patch_state(con, pet_id, food=90.0, energy=100.0, joy=90.0, spoil=80.0, respect=80.0)
    before = state_of(con, pet_id)["stats"]["forca"]
    out = pet.act(con, boss.id, "treinar", "forca", now=T0)
    assert out["did"] == "obedece" and out["gain"] > 0 and out["brain"]["groups"][2]["label"] == "Ação"
    # o monitor do treino mostra a decisão (obedecer ou teimar); o da tela, o que ele faz parado
    assert [p["key"] for p in out["brain"]["groups"][2]["pops"]] == list(petbrain.DECIDE)
    idle = pet.view(con, boss.id, boss, now=T0 + 1)["pet"]["brain"]
    assert [p["key"] for p in idle["groups"][2]["pops"]] == list(petbrain.EXPRESS)
    assert (idle["neurons"], idle["bins"], len(idle["groups"][0]["pops"][0]["raster"])) == (petbrain.N, petbrain.BINS, petbrain.BINS)
    state = state_of(con, pet_id)
    assert state["stats"]["forca"] == before + out["gain"] and state["energy"] == 82 and state["xp"] == 2
    assert pet.view(con, boss.id, boss, now=T0 + 5)["pet"]["last"] == {"stat": "forca", "label": "Força", "did": "obedece"}
    assert "elogio" in pet.act(con, boss.id, "carinho", now=T0 + 10)["text"]
    learned = state_of(con, pet_id)["learned"]
    assert learned and all(k.endswith(">obedece") and v > 0 for k, v in learned.items())
    assert pet.view(con, boss.id, boss, now=T0 + 11)["pet"]["last"] is None  # já foi julgado
    assert pet.view(con, boss.id, boss, now=T0 + 11)["pet"]["learned"][0]["to"] == "Obedecer"
    # com fome, cansado e sem vínculo: teima; a bronca justa ensina e aumenta o respeito
    patch_state(con, pet_id, food=20.0, energy=30.0, spoil=10.0, respect=10.0, learned={})
    out = pet.act(con, boss.id, "treinar", "defesa", now=T0 + HOUR)
    assert (out["did"], out["gain"]) == ("teima", 0)
    assert "entendeu a bronca" in pet.act(con, boss.id, "bronca", now=T0 + HOUR + 5)["text"]
    state = state_of(con, pet_id)
    assert state["respect"] == 15 and all(k.endswith(">teima") and v < 0 for k, v in state["learned"].items())
    # a bronca sem motivo só entristece
    joy = state["joy"]
    assert "não entendeu" in pet.act(con, boss.id, "bronca", now=T0 + HOUR + 10)["text"]
    assert state_of(con, pet_id)["joy"] == pytest.approx(joy - 12, abs=.01) and state_of(con, pet_id)["respect"] == 13
    # sem energia, o treino nem começa
    patch_state(con, pet_id, energy=5.0)
    with pytest.raises(ValueError, match="energia"):
        pet.act(con, boss.id, "treinar", "forca", now=T0 + HOUR + 20)
    # a experiência faz crescer, e o adulto ganha a forma da força mais treinada
    patch_state(con, pet_id, xp=39, energy=100.0)
    pet.act(con, boss.id, "brincar", now=T0 + 2 * HOUR)
    view = pet.view(con, boss.id, boss, now=T0 + 2 * HOUR)
    assert view["pet"]["stage"] == "adulto" and view["pet"]["form"] == max(state["stats"], key=state["stats"].get)
    assert "cresceu" in view["diary"][0]["text"]


# --- as pipelines ---------------------------------------------------------------------------------

def test_each_finished_pipeline_feeds_the_pet_once_and_a_failed_one_upsets_it(settings, people):
    con, boss, *_ = people
    first = done_run(settings, con, boss.id, RUBY)
    pet_id = pet.hatch(con, boss.id, first, "Faísca", now=T0)
    assert state_of(con, pet_id)["treats"] == {"petisco": 1, "iguaria": 0}
    pet.view(con, boss.id, boss)  # a pipeline de que ele nasceu é de antes: não conta
    assert state_of(con, pet_id)["treats"] == {"petisco": 1, "iguaria": 0}
    with con:
        con.execute("UPDATE pets SET born_at = '2020-01-01T00:00:00-03:00' WHERE id = ?", (pet_id,))
        con.execute("UPDATE runs SET finished_at = '2019-01-01T00:00:00-03:00' WHERE id = ?", (first,))
    force = state_of(con, pet_id)["stats"]["forca"]
    rare = done_run(settings, con, boss.id, [("ruby_1", .2), ("ruby_3", 25.0)], name="rara.mp4")
    view = pet.view(con, boss.id, boss)
    state = state_of(con, pet_id)
    assert state["treats"] == {"petisco": 2, "iguaria": 1} and state["xp"] == 3
    assert state["stats"]["forca"] == force + 2  # duas cartas do elemento dele
    assert view["diary"][0]["link"] == f"#/pipelines/{rare}" and "iguaria" in view["diary"][0]["text"]
    assert view["pet"]["mood"]["express"] == "festeja" and "rara" in view["pet"]["mood"]["text"]
    pet.view(con, boss.id, boss)  # outra leitura, ou a pipeline reprocessada: nada a mais
    assert state_of(con, pet_id)["treats"] == {"petisco": 2, "iguaria": 1}
    # quem olha de fora não alimenta o bichinho dos outros
    done_run(settings, con, boss.id, RUBY, name="c.mp4")
    pet.view(con, boss.id, people[3])
    assert state_of(con, pet_id)["treats"]["petisco"] == 2
    pet.view(con, boss.id, boss)
    assert state_of(con, pet_id)["treats"]["petisco"] == 3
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


# --- o rancho -------------------------------------------------------------------------------------

def test_the_ranch_shows_the_pets_you_can_see_with_one_cheer_a_day_and_the_challenges(settings, people):
    con, boss, friend, third = people
    mine = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    hers = pet.hatch(con, friend.id, None, "Pipoca", now=T0)
    theirs = pet.hatch(con, third.id, None, "Trovão", now=T0)
    # a amiga é privada: o dono só vê o bichinho da terceira; a terceira vê o do dono
    assert [p["name"] for p in pet.ranch(con, boss, now=T0)] == ["Trovão"]
    with pytest.raises(LookupError):
        pet.cheer(con, boss, hers, now=T0)
    with pytest.raises(LookupError):
        pet.battle(con, boss, hers, now=T0)
    # um carinho por dia em cada um, com aviso para o dono
    joy = state_of(con, theirs)["joy"]
    pet.cheer(con, boss, theirs, now=T0)
    assert state_of(con, theirs)["joy"] == joy + 6
    with pytest.raises(pet.Limit):
        pet.cheer(con, boss, theirs, now=T0 + HOUR)
    pet.cheer(con, boss, theirs, now=T0 + DAY)
    note = con.execute("SELECT kind, text, link FROM notifications WHERE user_id = ? ORDER BY id", (third.id,)).fetchone()
    assert tuple(note) == ("pet", "@dono fez carinho em Trovão.", "#/inicio/bichinho")
    assert not pet.ranch(con, boss, now=T0 + DAY)[0]["can_cheer"]
    # o desafio: quem desafia gasta energia; quem é desafiado só pode ganhar
    patch_state(con, mine, stats={s: 60 for s in pet.STATS})
    before = state_of(con, theirs)
    battle_id = pet.battle(con, boss, theirs, now=T0 + DAY)
    fight = pet.battle_json(con, battle_id, boss)
    assert fight["winner"] == "a" and fight["mine"] == "a" and fight["turns"][-1]["hp"][1] == 0
    assert {t["move"] for t in fight["turns"]} <= {"ataca", "defende", "especial", "hesita"}
    assert fight["a"]["sprite"]["frames"]["attack"] and "seed" not in fight["a"] and fight["b"]["owner"]["handle"] == "outra"
    winner, loser = state_of(con, mine), state_of(con, theirs)
    assert (winner["trophies"], winner["wins"], winner["xp"]) == (1, 1, 4) and winner["energy"] < 100
    assert (loser["losses"], loser["trophies"], loser["energy"], loser["stats"]) == (1, 0, before["energy"], before["stats"])
    assert loser["joy"] >= before["joy"] - 100 * DAY / pet.JOY_SPAN - .01  # só o tempo passou
    assert winner["learned"] and loser["learned"]  # os dois aprendem com a luta
    with pytest.raises(LookupError):  # a luta é das duas contas
        pet.battle_json(con, battle_id, friend)
    with pytest.raises(pet.Limit, match="já lutaram"):
        pet.battle(con, boss, theirs, now=T0 + DAY + 60)
    row = pet.ranch(con, boss, now=T0 + DAY + 60)[0]
    assert not row["can_fight"] and "já lutaram" in row["fight_block"]
    note = con.execute("SELECT text, link FROM notifications WHERE user_id = ? ORDER BY id DESC", (third.id,)).fetchone()
    assert note["link"] == f"#/inicio/bichinho?luta={battle_id}" and "desafiou Trovão" in note["text"]
    # a mesma luta sai igual de novo (a reprise não depende da sorte)
    again = pet.battle_json(con, battle_id, third)
    assert again["turns"] == fight["turns"] and again["mine"] == "b"
    # quem segue a amiga (pedido aceito) passa a vê-la no rancho, na frente
    assert follows.follow(con, boss, auth.get_user(con, friend.id)) == "pending"
    follows.accept(con, friend, boss.id)
    assert [p["name"] for p in pet.ranch(con, boss, now=T0 + 2 * DAY)] == ["Pipoca", "Trovão"]
    # quem hiberna não é desafiado
    assert "hibernando" in pet.ranch(con, boss, now=T0 + 40 * DAY)[0]["fight_block"]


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
        assert client.patch("/api/pet", json={"name": "Fagulha"}).json()["pet"]["name"] == "Fagulha"
        assert "no-store" in client.get("/api/pet").headers["cache-control"]  # muda por conta: nunca em cache
        pet_id = born.json()["pet"]["id"]
        # a terceira vê o bichinho do dono (perfil público), sem o diário nem os petiscos, e não cuida dele
        as_(third)
        theirs = {"X-Cardline-Owner": str(boss.id)}
        seen = client.get("/api/pet", headers=theirs).json()
        assert seen["pet"]["name"] == "Fagulha" and not seen["mine"] and "diary" not in seen and "treats" not in seen["pet"]
        assert seen["pet"]["can_cheer"] and not seen["pet"]["can_fight"]
        assert client.post("/api/pet/act", json={"action": "carinho"}, headers=theirs).status_code == 403
        assert client.post("/api/pet/act", json={"action": "carinho"}).status_code == 404  # ela ainda não tem o dela
        assert client.post(f"/api/pet/{pet_id}/cheer").json() == {"ok": True}
        assert client.post(f"/api/pet/{pet_id}/cheer").status_code == 429
        assert client.post("/api/pet", json={"name": "Trovão"}).status_code == 201
        assert [p["name"] for p in client.get("/api/pet/ranch").json()["pets"]] == ["Fagulha"]
        fight = client.post(f"/api/pet/{pet_id}/battle")
        assert fight.status_code == 201 and fight.json()["winner"] in ("a", "b")
        assert client.get(f"/api/pet/battles/{fight.json()['id']}").json()["turns"] == fight.json()["turns"]
        assert client.post(f"/api/pet/{pet_id}/battle").status_code == 429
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
        assert client.get("/api/pet", headers=theirs).json()["pet"]["name"] == "Fagulha"
        assert client.get("/api/pet/ranch", headers=theirs).status_code == 401
        assert client.post(f"/api/pet/{pet_id}/cheer", headers=theirs).status_code == 401
        # aposentar leva para o salão, e a tela volta para o ovo
        as_(boss)
        retired = client.post("/api/pet/retire").json()
        assert retired["pet"] is None and [h["name"] for h in retired["hall"]] == ["Fagulha"]


def test_deleting_the_account_takes_the_pet_the_diary_and_the_battles(settings, people):
    con, boss, friend, third = people
    pet.hatch(con, boss.id, None, "Bolota", now=T0)
    theirs = pet.hatch(con, third.id, None, "Trovão", now=T0)
    pet.battle(con, third, pet.active(con, boss.id)["id"], now=T0)
    pet.cheer(con, boss, theirs, now=T0)
    accounts.delete(settings, con, third.id)
    assert [r[0] for r in con.execute("SELECT name FROM pets")] == ["Bolota"]
    assert con.execute("SELECT COUNT(*) FROM pet_battles").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM pet_events WHERE user_id = ?", (third.id,)).fetchone()[0] == 0
    assert pet.view(con, boss.id, boss, now=T0)["pet"]["name"] == "Bolota"  # o do dono segue inteiro


def test_the_schema_49_migration_creates_the_pet_tables(tmp_path):
    path = tmp_path / "antigo.db"
    db.connect(path).close()
    raw = sqlite3.connect(path)  # o banco da versão 48: sem o bichinho
    raw.executescript("DROP TABLE pet_battles; DROP TABLE pet_events; DROP TABLE pets; PRAGMA user_version = 48;")
    raw.close()
    con = db.connect(path)
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
    assert {r[1] for r in con.execute("PRAGMA table_info(pets)")} >= {"user_id", "name", "element", "seed", "state", "retired_at"}
    assert {r[1] for r in con.execute("PRAGMA table_info(pet_events)")} >= {"pet_id", "kind", "ref", "text", "link"}
    assert {r[1] for r in con.execute("PRAGMA table_info(pet_battles)")} >= {"a_pet", "b_pet", "winner", "log"}
