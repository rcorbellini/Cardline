"""Quem ele é: a ficha v2 (`petidentity`). Os seis eixos de dois lados, o corpo e a plasticidade saem de um lugar só, e
a rede e as leituras da personalidade passam a ler a ficha sem que nenhum bichinho mude de jeito."""

import json

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pet, petbrain, petidentity
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas

T0 = 1_800_000_000.0


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-12-19"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-12-19"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


def state_of(con, pet_id) -> dict:
    return json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (pet_id,)).fetchone()[0])


def test_the_new_sheet_keeps_every_pet_exactly_as_it_was():
    """A rede e a personalidade passam a ler a ficha: sem mudança na vida, o temperamento é o mesmo do nascimento, número
    por número, e os traços da Ficha também."""
    for seed in range(1, 1500):
        st = {"respect": 50.0, "style": None, "learned": {}}
        old = petbrain.temperament(seed)
        assert petidentity.temper(st, seed) == old, seed
        traits = pet.personality(seed, st)
        for trait in ("curioso", "guloso", "carinhoso", "valente", "dorminhoco", "sensivel"):
            assert traits[trait] == round(min(1.0, max(0.0, (old[trait] - 1.0) / .5)), 2), (seed, trait)


def test_six_axes_with_two_sides_the_body_and_how_much_each_can_still_change():
    ident = petidentity.from_seed(77)
    assert set(ident["base"]) == set(petidentity.AXIS_KEYS) and all(-1 <= v <= 1 for v in ident["base"].values())
    assert all(petidentity.PLASTIC[0] <= p <= petidentity.PLASTIC[1] for p in ident["plastic"].values())
    assert ident == petidentity.from_seed(77)  # da semente: sempre a mesma
    # os dois eixos novos variam entre os bichinhos como os outros
    born = [petidentity.from_seed(s)["base"]["orgulho"] for s in range(1, 200)]
    assert min(born) < -.4 and max(born) > .6
    # a criação puxa a Disciplina, e sai junto com o jeito (quando a fase volta)
    calm = {"style": None}
    raised = {"style": "disciplinado"}
    assert petidentity.axis(raised, 77, "disciplina") == pytest.approx(min(1.0, petidentity.axis(calm, 77, "disciplina") + .35))
    assert petidentity.axis({"style": "selvagem"}, 77, "disciplina") < petidentity.axis(calm, 77, "disciplina")
    # a mudança da vida (os Momentos Formadores, no R3) soma no eixo e chega à rede pelo traço dele, dentro do limite
    lived = {"style": None, "identity": ident | {"shifts": [{"axis": "coragem", "delta": 3.0, "source": "teste", "at": T0}]}}
    assert petidentity.axis(lived, 77, "coragem") == 1.0
    assert petidentity.temper(lived, 77)["valente"] == petidentity.TEMPER[1]
    assert petidentity.temper(lived, 77)["guloso"] == ident["body"]["apetite"]  # o corpo não muda com o caráter
    # a plasticidade cai com a fase, e o aposentado não muda mais
    young = petidentity.view(calm, 77, "filhote")["axes"]
    old = petidentity.view(calm, 77, "veterano")["axes"]
    assert all(o["plastic"] < y["plastic"] for y, o in zip(young, old))
    assert all(a["plastic"] == 0 and a["plastic_word"] == "não muda mais" for a in petidentity.view(calm, 77, "adulto", retired=True)["axes"])


def test_a_pet_from_before_the_sheet_gets_the_one_it_was_born_with_and_the_page_shows_it(settings):
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    st = state_of(con, pid)
    seed = con.execute("SELECT seed FROM pets WHERE id = ?", (pid,)).fetchone()[0]
    assert st["identity"] == petidentity.from_seed(seed)  # quem nasce agora já nasce com a ficha
    del st["identity"]  # o de antes da ficha v2
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), pid))
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        r = client.get("/api/pet")
        assert r.status_code == 200, r.text
        who = r.json()["pet"]["identity"]
    assert [a["key"] for a in who["axes"]] == list(petidentity.AXIS_KEYS)
    assert all(a["born"] == petidentity.from_seed(seed)["base"][a["key"]] and a["word"] for a in who["axes"])
    assert [b["key"] for b in who["body"]] == ["apetite", "sono"]
    # a página lê a ficha do nascimento, e o temperamento de antes continua na resposta, igual
    temper = {t["key"]: t["value"] for t in r.json()["pet"]["temper"]}
    assert temper == petbrain.temperament(seed)
