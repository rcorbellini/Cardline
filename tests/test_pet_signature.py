"""A Assinatura (`petsignature`): a Constelação, o Lema e a biografia. É só leitura da ficha: o mesmo estado dá sempre o
mesmo desenho, a vida muda o desenho, e nada aqui muda o que ele faz."""

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pet, petidentity, petmoments, petsignature
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas

T0 = 1_800_000_000.0
DAY = petmoments.DAY


def fresh(seed: int = 11) -> dict:
    st = {"rarity": "comum", "style": None, "born": T0}
    petidentity.ensure(st, seed)
    return st


def test_the_constellation_is_the_same_for_the_same_life_and_moves_with_it():
    st = fresh()
    a = petsignature.constellation(st, 11)
    assert a == petsignature.constellation(st, 11)
    assert len(a["born"]) == len(a["now"]) == 6 and a["born"] == a["now"] and not a["stars"] and a["color"] is None
    assert all(0 <= p[c] <= 1 for p in a["born"] for c in ("x", "y"))
    # um Momento: o eixo anda, o hexágono de agora sai do de nascença e ganha uma estrela perto do eixo que mexeu
    for i in range(3):
        petmoments.after_duel(st, 30, 30, False, "Breu", T0 + i * 60)
    petmoments.answer(st, 11, "filhote", "persistir", T0 + DAY)
    b = petsignature.constellation(st, 11)
    assert b["now"] != b["born"] and b["born"] == a["born"]
    assert [s["key"] for s in b["stars"]] == ["resiliente"]
    petmoments.swear(st, "guardiao", "adulto", T0 + 2 * DAY)
    assert petsignature.constellation(st, 11)["color"] == petsignature.OATH_COLORS["guardiao"]


def test_passions_draw_lines_from_the_bond_and_the_pride():
    st = fresh()
    st["bonds"] = {"5": {"name": "Musgo", "combos": 12}}
    st["rivals"] = {"6": {"name": "Breu", "lost": 2, "won": 0}}
    lines = {x["who"]: x for x in petsignature.constellation(st, 11)["passions"]}
    assert lines["Musgo"]["kind"] == "amizade" and lines["Breu"]["kind"] == "rivalidade"


def test_the_motto_follows_what_rules_him_now():
    st = fresh()
    first = petsignature.motto(st, 11)
    assert first["text"]
    for i in range(3):
        petmoments.after_duel(st, 30, 30, False, "Breu", T0 + i * 60)
    petmoments.answer(st, 11, "filhote", "repensar", T0 + DAY)
    assert petsignature.motto(st, 11)["text"] == petsignature.MARK_MOTTOS["aprendeu_a_mudar"]
    petmoments.swear(st, "andarilho", "adulto", T0 + 2 * DAY)
    assert petsignature.motto(st, 11) == {"text": petsignature.OATH_MOTTOS["andarilho"], "from": "do Juramento (Andarilho)"}


def test_every_mark_and_oath_has_a_motto():
    assert set(petsignature.MARK_MOTTOS) == set(petmoments.MARKS)
    assert set(petsignature.OATH_MOTTOS) == set(petmoments.OATHS) == set(petsignature.OATH_COLORS)
    assert set(petsignature.AXIS_MOTTOS) == set(petidentity.AXIS_KEYS)


def test_the_biography_tells_the_life_in_order():
    st = fresh()
    for i in range(3):
        petmoments.after_duel(st, 30, 30, False, "Breu", T0 + i * 60)
    petmoments.settle(st, 11, "filhote", "Gota", T0 + 4 * DAY)  # ninguém respondeu: ele decide sozinho
    petmoments.swear(st, "livre", "adulto", T0 + 5 * DAY)
    bio = petsignature.biography(st, 11, "Gota", {})
    assert [b["kind"] for b in bio] == ["momento", "juramento"]
    assert "Ele decidiu sozinho" in bio[0]["text"] and bio[0]["at"] < bio[1]["at"]


def test_the_pet_page_carries_the_signature(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-12-19"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-12-19"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    settings = Settings(root=tmp_path, admin_email="dono@teste.dev")
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    pet.hatch(con, boss.id, None, "Gota", now=T0)
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        sig = client.get("/api/pet").json()["pet"]["signature"]
    assert sig["title"].startswith("Gota") and sig["motto"]["text"] and len(sig["constellation"]["now"]) == 6
    assert sig["biography"][0]["kind"] == "nasceu" and "Gota saiu do ovo" in sig["biography"][0]["text"]
