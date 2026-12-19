"""Os Momentos Formadores (`petmoments`): as derrotas seguidas, a primeira grande vitória e o aliado salvo. A escolha vale
uma vez, move os eixos e deixa uma Marca de dois lados; sem resposta, ele decide sozinho."""

import json

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pet, petidentity, petmoments
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas

T0 = 1_800_000_000.0
DAY = petmoments.DAY


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-12-19"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-12-19"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


def fresh(seed: int = 11) -> dict:
    st = {"rarity": "comum", "style": None}
    petidentity.ensure(st, seed)
    return st


def test_three_losses_against_equals_open_the_moment_and_the_gap_does_not_count():
    st = fresh()
    assert petmoments.after_duel(st, 30, 31, False, "Breu", T0) is None
    assert petmoments.after_duel(st, 30, 40, False, "Titã", T0 + 60) is None  # muito mais forte: não conta nem zera
    assert petmoments.after_duel(st, 30, 28, False, "Breu", T0 + 120) is None
    opened = petmoments.after_duel(st, 30, 30, False, "Breu", T0 + 180)
    assert opened and opened["kind"] == "derrotas" and opened["ctx"]["n"] == 3
    # um aberto por vez
    assert petmoments.after_duel(st, 30, 30, True, "Breu", T0 + 240) is None
    # a vitória zera a contagem
    st2 = fresh()
    for t in range(2):
        petmoments.after_duel(st2, 30, 30, False, "Breu", T0 + t)
    petmoments.after_duel(st2, 30, 30, True, "Breu", T0 + 5)
    assert petmoments.after_duel(st2, 30, 30, False, "Breu", T0 + 6) is None and st2["moments"]["streak"] == 1


def test_the_answer_moves_the_axes_once_leaves_a_two_sided_mark_and_has_no_way_back():
    st = fresh()
    for t in range(3):
        petmoments.after_duel(st, 30, 30, False, "Breu", T0 + t)
    before = petidentity.axes(st, 11)
    temper_before = petidentity.temper(st, 11)["valente"]
    entry = petmoments.answer(st, 11, "filhote", "persistir", T0 + DAY)
    after = petidentity.axes(st, 11)
    ident = st["identity"]
    feel = 1 + petidentity.FEEL * before["emocao"]
    assert after["coragem"] == pytest.approx(before["coragem"] + .15 * ident["plastic"]["coragem"] * feel, abs=.002)
    assert petidentity.temper(st, 11)["valente"] >= temper_before  # a Coragem já pesa na rede
    assert entry["by"] == "dono" and entry["mark"] == "resiliente" and "resiliente" in st["moments"]["marks"]
    label, kind, good, cost, _ = petmoments.MARKS["resiliente"]
    assert good and cost  # toda Marca tem um lado bom e um custo
    with pytest.raises(ValueError):
        petmoments.answer(st, 11, "filhote", "deixar", T0 + DAY)
    # o adulto muda menos que o filhote
    young, old = fresh(5), fresh(5)
    a = petidentity.shift(young, 5, "laco", .2, "x", T0, "filhote")
    b = petidentity.shift(old, 5, "laco", .2, "x", T0, "adulto")
    assert abs(b) < abs(a)


def test_protections_gap_and_no_repeat_and_the_big_win_once_in_a_life():
    st = fresh()
    first = petmoments.after_duel(st, 30, 40, True, "Titã", T0)
    assert first["kind"] == "grande_vitoria"
    petmoments.answer(st, 11, "filhote", "foi_voce", T0 + 60)
    for t in range(3):  # cedo demais depois do último
        petmoments.after_duel(st, 30, 30, False, "Breu", T0 + 100 + t)
    assert st["moments"]["open"] is None
    later = T0 + (petmoments.GAP_DAYS + 1) * DAY
    assert petmoments.after_duel(st, 30, 40, True, "Titã", later) is None  # a grande vitória é uma vez só
    for t in range(3):
        petmoments.after_duel(st, 30, 30, False, "Breu", later + t)
    assert st["moments"]["open"]["kind"] == "derrotas"


def test_without_an_answer_he_decides_by_his_own_nature_and_the_diary_says_it_was_him():
    for seed in (3, 4, 8):
        st = fresh(seed)
        petmoments.after_duel(st, 30, 40, True, "Titã", T0)
        assert petmoments.settle(st, seed, "filhote", "Gota", T0 + DAY) is None  # ainda no prazo
        mine = petmoments.own_choice(st, seed, "grande_vitoria")
        entry = petmoments.settle(st, seed, "filhote", "Gota", T0 + petmoments.OPEN_DAYS * DAY + 1)
        assert entry["by"] == "ele" and entry["choice"] == mine
        assert st["moments"]["open"] is None and "decidiu sozinho" in st["moments"]["diary"][0]


def test_the_wound_heals_with_a_hard_win():
    st = fresh()
    for t in range(3):
        petmoments.after_duel(st, 30, 30, False, "Breu", T0 + t)
    petmoments.answer(st, 11, "filhote", "deixar", T0 + 60)
    assert not st["moments"]["marks"]["desacreditado"].get("healed")
    petmoments.after_duel(st, 30, 25, True, "Fraco", T0 + 120)  # contra quem é mais fraco não cura
    assert not st["moments"]["marks"]["desacreditado"].get("healed")
    petmoments.after_duel(st, 30, 31, True, "Breu", T0 + 180)
    assert st["moments"]["marks"]["desacreditado"]["healed"]


def test_holding_an_ally_up_is_a_save_and_a_late_fall_is_not():
    replay = {"hp_max": [100, 100, 100], "shots": [[10.0, 2, 1, 30, 0]], "downs": [], "support": [[11.0, 0, 1, "heal", 25, 0]]}
    assert petmoments.saved(replay, 0) == 1
    assert petmoments.saved(replay | {"downs": [[13.0, 1]]}, 0) is None  # caiu logo depois
    assert petmoments.saved(replay | {"shots": []}, 0) is None  # ninguém batia nele
    assert petmoments.saved(replay | {"support": [[11.0, 0, 1, "heal", 5, 0]]}, 0) is None  # cura pequena
    assert petmoments.saved({"support": [[4.0, 2, 0, "reserve", 40, 0]], "downs": []}, 2) == 0  # a reserva: quem cairia
    st = fresh()
    opened = petmoments.after_cycle(st, 0, replay, [30, 31, 29], ["Gota", "Musgo", "Breu"], 2, T0)
    assert opened["kind"] == "salvou" and opened["ctx"]["ally"] == "Musgo"
    petmoments.answer(st, 11, "filhote", "ninguem_fica", T0 + 60)
    assert st["moments"]["passions"]["Musgo"]["v"] > 0


def test_the_owner_answers_on_the_page_and_the_api(settings):
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    pet.hatch(con, boss.id, None, "Gota", now=T0)
    row = con.execute("SELECT * FROM pets WHERE user_id = ?", (boss.id,)).fetchone()
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        assert client.post("/api/pet/momento", json={"choice": "persistir"}).status_code == 400  # nada aberto
        st = json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (row["id"],)).fetchone()[0])
        for t in range(3):
            petmoments.after_duel(st, 30, 30, False, "Breu", T0 + t)
        with con:
            con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), row["id"]))
        page = client.get("/api/pet").json()["pet"]["moments"]
        assert page["open"]["kind"] == "derrotas" and {c["key"] for c in page["open"]["choices"]} == {"persistir", "repensar", "deixar"}
        assert client.post("/api/pet/momento", json={"choice": "voar"}).status_code == 400
        done = client.post("/api/pet/momento", json={"choice": "repensar"})
        assert done.status_code == 200
        body = done.json()
        assert body["pet"]["moments"]["open"] is None and body["pet"]["moments"]["log"][0]["by"] == "dono"
        assert any(m["key"] == "aprendeu_a_mudar" for m in body["pet"]["moments"]["marks"])
        assert any(s["from"].startswith("momento:derrotas") for s in body["pet"]["identity"]["shifts"])
    diary = [r["text"] for r in con.execute("SELECT text FROM pet_events WHERE pet_id = ? AND kind = 'moment'", (row["id"],))]
    assert any("Você respondeu" in t for t in diary)


def test_the_second_wave_close_calls_easy_runs_and_the_rival():
    st = fresh()
    assert petmoments.after_duel(st, 30, 30, True, "Breu", T0, left=.1)["kind"] == "por_um_fio"
    st = fresh()
    for t in range(petmoments.EASY_RUN - 1):
        assert petmoments.after_duel(st, 30, 20, True, "Fraco", T0 + t) is None
    assert petmoments.after_duel(st, 30, 20, True, "Fraco", T0 + 10)["kind"] == "facil_demais"
    petmoments.answer(st, 11, "filhote", "ninguem_para", T0 + 20)
    assert "arrogante" in st["moments"]["marks"] and petmoments.epithet(st) == "o arrogante"
    petmoments.after_duel(st, 30, 20, False, "Fraco", T0 + 30)  # perder para quem é mais fraco cura
    assert st["moments"]["marks"]["arrogante"]["healed"] and petmoments.epithet(st) is None
    st = fresh()
    st["rivals"] = {"77": {"name": "Breu", "lost": 3, "won": 0}}
    opened = petmoments.after_duel(st, 30, 30, False, "Breu", T0, rival_id="77")
    assert opened["kind"] == "rival"
    petmoments.answer(st, 11, "filhote", "revanche", T0 + 60)
    assert petmoments.passions(st)["Breu"]["kind"] == "rivalidade"


def test_patterns_leave_marks_without_asking():
    st = fresh()
    for t in range(petmoments.HARD_FIGHTS):
        petmoments.after_duel(st, 30, 30 + petmoments.EQUAL + 1, True, "Forte", T0 + t * 3 * DAY)
    assert "calejado" in st["moments"]["marks"]
    st = fresh()
    for t in range(petmoments.LOSS_RUN):
        petmoments.after_duel(st, 30, 45, False, "Forte", T0 + t)
    assert "traumatizado" in st["moments"]["marks"] and st["moments"]["diary"]
    petmoments.heal_by_care(st, petmoments.TRAUMA_HEAL, T0 + DAY)
    assert st["moments"]["marks"]["traumatizado"]["healed"]
    st = fresh()
    for t in range(petmoments.EXPLORER):
        petmoments.after_trip(st, petmoments.LONG_TRIP, T0 + t)
    assert "explorador" in st["moments"]["marks"]


def test_fell_covering_an_ally():
    replay = {"support": [[10.0, 0, 1, "cover", 30, 0]], "downs": [[11.5, 0]], "shots": [], "hp_max": [100, 100]}
    assert petmoments.fell_covering(replay, 0) == 1
    assert petmoments.fell_covering(replay | {"downs": [[20.0, 0]]}, 0) is None


def test_passions_come_from_bonds_and_rivals_and_strong_friends_are_covered():
    st = fresh()
    st["bonds"] = {"5": {"name": "Musgo", "combos": 12}}
    st["rivals"] = {"6": {"name": "Breu", "lost": 2, "won": 0}}
    p = petmoments.passions(st)
    assert p["Musgo"] == {"kind": "amizade", "v": 12} and p["Breu"] == {"kind": "rivalidade", "v": 8}
    assert petmoments.friends(st) == {"Musgo"}


def test_the_oath_is_once_for_adults_and_changes_his_way_not_his_strength():
    from cardline import petlean
    st = fresh()
    with pytest.raises(ValueError):
        petmoments.swear(st, "duelista", "jovem", T0)
    petmoments.swear(st, "duelista", "adulto", T0)
    with pytest.raises(ValueError):
        petmoments.swear(st, "guardiao", "adulto", T0)
    assert "juramento:duelista" in petlean.sources(st)
    assert petlean.learn_scale(st, .3) == pytest.approx(1.3) and petlean.learn_scale(st, -.3) == pytest.approx(1.3)
    assert petmoments.oath_view(st, "adulto")["sworn"]["key"] == "duelista"
    assert petmoments.epithet(st) == "o duelista"


def test_the_owner_swears_on_the_api(settings):
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    pet.hatch(con, boss.id, None, "Gota", now=T0)
    row = con.execute("SELECT * FROM pets WHERE user_id = ?", (boss.id,)).fetchone()
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        assert client.post("/api/pet/juramento", json={"oath": "andarilho"}).status_code == 400  # o filhote ainda não jura
        st = json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (row["id"],)).fetchone()[0])
        st["xp"] = pet.xp_for(pet.STAGE_LEVELS[2])
        with con:
            con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), row["id"]))
        assert client.get("/api/pet").json()["pet"]["moments"]["oath"]["open"]
        done = client.post("/api/pet/juramento", json={"oath": "andarilho"})
        assert done.status_code == 200 and done.json()["pet"]["moments"]["oath"]["sworn"]["key"] == "andarilho"
        assert client.post("/api/pet/juramento", json={"oath": "livre"}).status_code == 400
