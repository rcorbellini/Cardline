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
    assert (p["Musgo"]["kind"], p["Musgo"]["v"], p["Breu"]["kind"], p["Breu"]["v"]) == ("amizade", 12, "rivalidade", 8)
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


def test_the_bigger_boss_opens_once_per_boss_and_only_on_a_new_grade():
    st = fresh()
    assert petmoments.after_boss(st, "sapo", "o Sapo", "III", False, T0) is None
    opened = petmoments.after_boss(st, "sapo", "o Sapo", "III", True, T0)
    assert opened and opened["kind"] == "chefao_maior"
    petmoments.answer(st, 11, "jovem", "foi", T0 + DAY)
    assert petmoments.after_boss(st, "sapo", "o Sapo", "IV", True, T0 + 5 * DAY) is None  # o mesmo chefão: uma vez na vida
    from cardline import petlean
    assert "cacador_de_gigantes" in petlean.sources(st) and petlean.boss(st)["pref"] < 0


def test_passing_the_predecessor_and_the_end_of_life_open_once():
    st = fresh()
    st.update(heir_of={"name": "Bibi", "level": 40}, born=T0, span=40 * DAY)
    assert petmoments.check_life(st, 40, T0 + DAY) is None
    opened = petmoments.check_life(st, 41, T0 + DAY)
    assert opened["kind"] == "recorde" and opened["ctx"] == {"heir": "Bibi", "level": 40}
    petmoments.answer(st, 11, "jovem", "orgulho", T0 + 2 * DAY)
    assert petmoments.check_life(st, 50, T0 + 10 * DAY) is None  # não abre de novo; o fim ainda não chegou
    end = petmoments.check_life(st, 50, T0 + 35 * DAY)
    assert end["kind"] == "fim"
    petmoments.lapse(st, T0 + 36 * DAY, "salão")  # foi para o salão sem resposta: ninguém escolhe por ele
    m = st["moments"]
    assert m["open"] is None and m["lapsed"][0]["kind"] == "fim" and not any(e["kind"] == "fim" for e in m["log"])


def test_the_successor_misses_the_one_before_and_the_master_passes_part_of_what_he_learned(tmp_path):
    from cardline import petlegacy
    con = db.connect(Settings(root=tmp_path, admin_email="dono@teste.dev").db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    old = pet.hatch(con, boss.id, None, "Bibi", now=T0)
    st = json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (old,)).fetchone()[0])
    st["xp"] = pet.xp_for(40)
    st["learned"] = {"dor>hesita": .5, "fome>pede": .4}
    petmoments.book(st)["marks"]["mestre"] = {"at": T0, "from": "fim:1"}
    petmoments.book(st)["open"] = {"id": "x:1", "kind": "rival", "at": T0, "until": T0 + 3 * DAY, "ctx": {"rival": "Breu"}}
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), old))
    pet.retire(con, boss.id, now=T0 + 1)
    gone = json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (old,)).fetchone()[0])
    assert gone["moments"]["open"] is None and gone["moments"]["lapsed"][0]["why"] == "salão"  # ninguém escolhe por ele
    heir = pet.hatch(con, boss.id, None, "Neto", now=T0 + 2)
    new = json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (heir,)).fetchone()[0])
    assert new["heir_of"]["name"] == "Bibi" and new["heir_of"]["level"] == 40 and new["heir_of"]["mestre"]
    assert new["moments"]["passions"]["Bibi"]["kind"] == "saudade"
    # do Mestre, só parte do que ele aprendeu na luta (nunca o resto da personalidade)
    assert new["learned"] == {"dor>hesita": pytest.approx(.5 * petlegacy.MESTRE_SHARE)}


def test_the_answer_counts_once_even_with_two_calls_at_the_same_time(tmp_path):
    con = db.connect(Settings(root=tmp_path, admin_email="dono@teste.dev").db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    st = json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (pid,)).fetchone()[0])
    for i in range(3):
        petmoments.after_duel(st, 30, 30, False, "Breu", T0 + i * 60)
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), pid))
    mid = st["moments"]["open"]["id"]
    # a outra chamada já gravou a resposta: esta não muda nada
    with con:
        con.execute("INSERT INTO pet_moments(pet_id, user_id, moment, kind, opened_at, choice, by, resolved_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (pid, boss.id, mid, "derrotas", "2027-01-15T00:00:00", "persistir", "dono", "2027-01-15T00:00:00"))
    with pytest.raises(ValueError):
        pet.moment(con, boss.id, "deixar", now=T0 + 600)
    after = json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (pid,)).fetchone()[0])
    assert after["moments"]["open"]["id"] == mid and not after["moments"]["log"]
    con.execute("DELETE FROM pet_moments")
    pet.moment(con, boss.id, "persistir", now=T0 + 700)
    assert [tuple(r) for r in con.execute("SELECT choice, by FROM pet_moments")] == [("persistir", "dono")]


def test_friendship_cools_without_company_and_warms_again():
    st = fresh()
    st["bonds"] = {"5": {"name": "Musgo", "combos": 12, "seen": T0}}
    assert petmoments.passions(st, T0 + 5 * DAY)["Musgo"]["v"] == 12  # dentro da folga
    cool = petmoments.passions(st, T0 + 20 * DAY)["Musgo"]
    assert cool["v"] < 12 and cool["cooling"]
    assert petmoments.passions(st, T0 + 90 * DAY)["Musgo"]["v"] == pytest.approx(12 * petmoments.FRIEND_FLOOR)  # nunca some
    assert "Musgo" not in petmoments.friends(st | {"at": T0 + 90 * DAY})  # e deixa de ser amigo que ele corre para cobrir
    st["bonds"]["5"]["seen"] = T0 + 89 * DAY  # lutaram juntos de novo
    assert petmoments.passions(st, T0 + 90 * DAY)["Musgo"]["v"] == 12


def test_a_beaten_rival_becomes_respect_and_a_friend_who_beats_him_becomes_a_rival():
    st = fresh()
    st["rivals"] = {"6": {"name": "Breu", "lost": 1, "won": 4, "at": T0}}
    assert petmoments.passions(st, T0)["Breu"]["kind"] == "respeito"
    st["bonds"] = {"7": {"name": "Gota", "combos": 3, "seen": T0}}  # amizade de 6
    st["rivals"]["8"] = {"name": "Gota", "lost": 3, "won": 0, "at": T0}  # e ela o derrubou 3 vezes: rivalidade de 12
    gota = petmoments.passions(st, T0)["Gota"]
    assert gota["kind"] == "rivalidade" and gota["v"] == 6 and gota["turned"]
    # sem se enfrentarem, a rivalidade esfria até a metade (12 → 6), e a amizade até o piso (6 → 1,8)
    assert petmoments.passions(st, T0 + 90 * DAY)["Gota"]["v"] == pytest.approx(6 - 6 * petmoments.FRIEND_FLOOR)


def test_missing_the_one_before_fades_slowly_but_never_goes():
    st = fresh()
    petmoments.book(st)["passions"]["Bibi"] = {"kind": "saudade", "v": 8, "since": T0}
    assert petmoments.passions(st, T0)["Bibi"]["v"] == 8
    assert 8 * petmoments.LONG_FLOOR < petmoments.passions(st, T0 + 30 * DAY)["Bibi"]["v"] < 8
    assert petmoments.passions(st, T0 + 365 * DAY)["Bibi"]["v"] == pytest.approx(8 * petmoments.LONG_FLOOR)
