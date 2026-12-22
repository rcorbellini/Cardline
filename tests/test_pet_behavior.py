"""O comportamento do bichinho à vista (a etapa 1 da Rede Neural v2, `petbehavior`): o mapa do que pesa, a sonda da rede em
três camadas, as decisões de luta contadas com o porquê das trocas e o ensino com a origem. Nada disso muda a luta."""

import json

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pet, petarena, petbehavior, petbrain, petlean
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas

T0 = 1_800_000_000.0
DAY = 86400.0
WELL = dict(food=90.0, energy=100.0, joy=90.0, spoil=80.0, respect=80.0)


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-12-19"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-12-19"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


def state_of(con, pet_id) -> dict:
    return json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (pet_id,)).fetchone()[0])


def patch_state(con, pet_id, **changes) -> None:
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state_of(con, pet_id) | changes), pet_id))


def test_the_probe_separates_nature_from_what_was_learned_and_is_the_same_every_time():
    seed = 31
    tune = pet.ELEMENTS["mare"]["tune"]
    # a rede que aprendeu a guardar: todas as ligações que levam a guardar no máximo
    guard = {f"{a}>{b}": petbrain.LEARN_MAX for a, b in petbrain.PLASTIC if b == "defende"}
    first = petbehavior.profile(seed, tune, guard)
    assert first == petbehavior.profile(seed, tune, guard)  # determinística: dois bichinhos se comparam por ela
    t = {x["key"]: x for x in first["tendencies"]}
    # o que ele aprendeu aparece como aprendido, claro, e não como natureza
    assert t["guarda"]["learned"] > .15 and t["guarda"]["learned_clear"] and t["guarda"]["clear"]
    assert t["guarda"]["share"] > t["guarda"]["neutral"]
    # sem nada aprendido, a camada do agora é a da natureza
    plain = petbehavior.profile(seed, tune, {})
    assert all(x["learned"] == 0 for x in plain["tendencies"])
    assert [s["agora"] for s in plain["situations"]] == [s["natureza"] for s in plain["situations"]]
    # cada situação roda o mesmo número de vezes em cada camada
    for s in plain["situations"]:
        assert sum(s["neutro"].values()) == sum(s["agora"].values()) == petbehavior.SALTS
    assert 0 <= plain["variety"]["agora"] <= 1


def test_the_map_says_where_the_network_decides_and_the_code_agrees():
    """O mapa é a auditoria de 19/12/2026: se a rede passar a decidir em outro lugar, o mapa precisa mudar junto."""
    src = {name: (petarena.__file__.rsplit("/", 1)[0] + f"/{name}.py") for name in ("petreunion", "petlive", "petlair", "petdefense")}
    for name, path in src.items():
        text = open(path, encoding="utf-8").read()
        uses = "_brain(" in text or "petbrain.FIGHT" in text or "petbrain.run(" in text
        # desde 20/12/2026 a rede escolhe o jeito com o chefão na luta solta (`petreunion.think`); a defesa fica de fora
        assert uses == (name == "petreunion"), f"{name} mudou onde a rede decide: atualize petbehavior.INFLUENCE"
    brain = {x["key"]: x["brain"] for x in petbehavior.INFLUENCE}
    assert brain == {"arena": True, "defesa": False, "chefoes": True, "treino": True}


def test_a_challenge_counts_each_decision_with_why_the_rule_changed_it_and_the_teaching(settings, monkeypatch):
    monkeypatch.setattr(petlean, "is_night", lambda ts: False)  # o teste é de antes do dia e da noite: tudo de dia
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    third = auth.upsert_user(con, "outra@teste.dev", "Outra Lima")
    ids = [pet.hatch(con, u.id, None, name, now=T0) for u, name in ((boss, "Gota"), (third, "Brasa"))]
    for pid in ids:
        patch_state(con, pid, **WELL, stats={s: 120 for s in pet.STATS})
    pet.battle(con, boss, ids[1], now=T0 + 60)
    for pid in ids:
        st = state_of(con, pid)
        day = next(iter(st["behavior"]["d"].values()))
        assert day and all(k.split("|")[0] == "desafio" for k in day)
        # o que valeu sempre é um jeito; a troca só acontece com um porquê da regra
        for key in day:
            _, chose, did, why, _ = key.split("|")
            assert did in petbehavior.STANCES and why in petbehavior.REASONS
            assert (why == "rede") == (chose == did)
        taught = next(iter(st["behavior"]["r"].values()))
        assert taught["desafio"]["n"] == 1 and abs(taught["desafio"]["reward"]) == .3
        # na luta, a rede aprende só nas ligações que levam às jogadas de luta
        assert all(k.split(">")[1] in petbrain.FIGHT for k in taught["desafio"]["links"])
        assert not st["behavior"]["drills"]  # a luta não é ensino deliberado
    view = pet.behavior(con, boss.id, now=T0 + 120)
    fight = view["decisions"][0]
    assert fight["context"] == "desafio" and fight["n"] == sum(c["n"] for c in fight["chose"]) == sum(c["n"] for c in fight["applied"])
    assert not fight["enough"]  # uma luta não é amostra para falar em tendência
    assert 0 <= fight["own"] <= 1
    assert view["teaching"]["by_origin"][0]["key"] == "desafio"


def test_praise_teaches_only_the_training_decision_and_the_window_forgets_old_days(settings):
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    pid = pet.hatch(con, boss.id, None, "Gota", now=T0)
    patch_state(con, pid, **WELL, last={"at": T0 + 10, "stat": "forca", "did": "obedece", "judged": False,
                                         "trace": {"foco>obedece": .8, "calmo>obedece": .5}})
    pet.act(con, boss.id, "carinho", "elogio", now=T0 + 20)
    st = state_of(con, pid)
    drill = st["behavior"]["drills"][-1]
    assert drill["where"] == "elogio" and drill["did"] == "obedece" and drill["reward"] > 0
    assert drill["links"] and all(k.endswith(">obedece") for k in drill["links"])  # o elogio não chega à luta
    view = pet.behavior(con, boss.id, now=T0 + 30)
    recent = view["teaching"]["recent"][0]
    assert recent["label"] == "Elogio" and not any(link["fight"] for link in recent["links"])
    # as decisões e o ensino ficam só os últimos dias
    old = petbehavior._day(T0 - 30 * DAY)
    st["behavior"]["d"][old] = {"arena|ataca|ataca|rede|0": 5}
    st["behavior"]["r"][old] = {"arena": {"n": 1, "reward": .03, "links": {}}}
    petbehavior.note_fight(st, {"arena|defende|ataca|guarda_cansou|1": 2}, T0 + 40)
    assert old not in st["behavior"]["d"] and old not in st["behavior"]["r"]
    seen = petbehavior.decisions(petbehavior._window(st["behavior"])[0])
    assert seen[0]["overrides"][0]["key"] == "guarda_cansou" and seen[0]["with_mate"] == {"n": 2, "guard": 2, "share": 1.0}


def test_the_page_and_the_token_read_the_behavior_of_their_own_pets_only(settings):
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    friend = auth.upsert_user(con, "amiga@teste.dev", "Amiga Souza")
    mine = pet.hatch(con, boss.id, None, "Gota", now=T0)
    theirs = pet.hatch(con, friend.id, None, "Musgo", now=T0)
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        r = client.get("/api/pet/comportamento")
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["pet"] == mine and {"influence", "probe", "decisions", "teaching", "window"} <= set(body)
        assert client.get(f"/api/pet/comportamento?pet={mine}").json()["probe"] == body["probe"]
        assert client.get(f"/api/pet/comportamento?pet={theirs}").status_code == 404  # o de outra conta não existe para ele
        client.cookies.clear()
        token, _ = auth.new_token(con, friend.id, "agente", "bichinho", 30)
        r = client.get("/api/pet/comportamento", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200 and r.json()["pet"] == theirs
