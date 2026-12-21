"""A escalação da Reunião dos Filhos (21/12/2026, o pedido do dono: "pode fazer alguém perder o evento por ter esquecido de
colocar no lugar [...] falta escalar o ativo pra ser direcionado pra lá na hora"): do selo no mapa ao fim, a conta escala o
ativo, e na hora do começo o jogo o leva sozinho para o lugar da Reunião, pela mesma ida da Noite e da Ruptura."""
import json

import pytest

from cardline import db, pet, petdefense
from cardline import petreunion as R
from test_petsessions import crowd, row_of, settings, state_of  # noqa: F401

HOUR = 3600.0


def start_of() -> float:
    return R.next_start(1_800_000_000.0)


def patch(con, pid, **kw):
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state_of(con, pid) | kw), pid))


def mark(con, pid) -> dict | None:
    return state_of(con, pid).get(R.LINEUP_KEY)


def go(con, pid, place, when):
    """A ida à mão do dono, sem o teimoso que às vezes empaca (`pet.act`, "ir")."""
    row = row_of(con, pid)
    with con:
        st = pet._open(row, when)
        pet._travel(con, row, st, place, when)
        pet._save(con, row, st, when)


def notes(con, uid) -> list[str]:
    return [r["text"] for r in con.execute("SELECT text FROM notifications WHERE user_id = ?", (uid,))]


def test_the_reunion_lineup_opens_with_the_seal_and_takes_the_sleeping_pet_there_at_the_start(tmp_path):
    con, start = db.connect(tmp_path / "db.sqlite"), start_of()
    rv = R.spec(start)
    (ana, pid), = crowd(con, "rancho", ["Ana"], start - 3 * 86400)
    patch(con, pid, xp=10**7)  # o lugar já abriu para ele: a ida é a de sempre, sem a visita à fronteira
    # antes do selo no mapa, não dá para escalar
    with pytest.raises(ValueError, match="selo"):
        R.lineup(con, ana.id, True, start - R.TEASE - 60)
    text = R.lineup(con, ana.id, True, start - HOUR)
    assert "escalado" in text and pet._to(rv["place"]) in text
    assert mark(con, pid)["rslot"] == rv["rslot"] and not mark(con, pid).get("placed")
    with pytest.raises(ValueError, match="já está escalado"):
        R.lineup(con, ana.id, True, start - HOUR)
    # a preparação mostra a escalação ao lado da oferenda e do alvo
    card = R.view(con, ana.id, start - HOUR)
    assert card["lineup"] == {"open": True, "on": True, "pet": row_of(con, pid)["name"], "placed_at": None, "why": None, "last": None}
    assert R.view(con, None, start - HOUR)["lineup"] is None
    # tirar e pôr de novo
    assert "saiu da escalação" in R.lineup(con, ana.id, False, start - HOUR)
    assert mark(con, pid) is None and not R.view(con, ana.id, start - HOUR)["lineup"]["on"]
    with pytest.raises(ValueError, match="não escalou"):
        R.lineup(con, ana.id, False, start - HOUR)
    R.lineup(con, ana.id, True, start - HOUR)
    assert R.drive(con, start - 60) == 0 and row_of(con, pid)["place"] == "rancho"  # antes do começo, ele fica onde está
    # na hora, dormindo no rancho: o jogo o acorda e o leva
    patch(con, pid, sleep_until=start + 4 * HOUR, energy=10.0)
    assert R.drive(con, start + 5) == 1
    st = state_of(con, pid)
    assert row_of(con, pid)["place"] == rv["place"] and st["sleep_until"] <= start + 5 and "visit" not in st
    assert mark(con, pid)["placed"] == start + 5 and mark(con, pid)["last"] == {"place": rv["place"], "at": start + 5}
    assert any("acordou e foi sozinho" in t and "Reunião dos Filhos" in t for t in notes(con, ana.id))
    assert R.view(con, ana.id, start + 10)["lineup"]["last"]["place"] == rv["place"]
    # ele é levado uma vez só: se o dono o tira de lá, vale a escolha do dono
    go(con, pid, "rancho", start + 60)
    assert R.drive(con, start + 90) == 0 and row_of(con, pid)["place"] == "rancho"
    # e o selo da Reunião seguinte não herda a escalação desta
    after = R.next_start(rv["end"] + R.tail(start) + 1)
    assert not R.view(con, ana.id, after - HOUR)["lineup"]["on"]


def test_the_reunion_lineup_respects_a_move_after_the_start_waits_for_the_trip_and_skips_the_dead(tmp_path):
    con, start = db.connect(tmp_path / "db.sqlite"), start_of()
    rv = R.spec(start)
    (ana, a), (bia, b), (caio, c) = crowd(con, "rancho", ["Ana", "Bia", "Caio"], start - 3 * 86400)
    for pid, u in ((a, ana), (b, bia), (c, caio)):
        patch(con, pid, xp=10**7)
        R.lineup(con, u.id, True, start - HOUR)
    go(con, a, "campo", start + 2)  # o dono foi mais rápido que a varredura: vale a escolha dele
    patch(con, b, trip={"to": next(iter(pet.TRIPS)), "start": start - 60, "end": start + 300})
    patch(con, c, dead=True)
    assert R.drive(con, start + 5) == 0
    assert row_of(con, a)["place"] == "campo" and mark(con, a)["placed"] == start + 5
    assert "quando voltar" in mark(con, b)["why"] and not mark(con, b).get("placed")
    assert mark(con, c)["placed"] and "não pode mais lutar" in mark(con, c)["why"]
    assert R.drive(con, start + 6) == 0  # sem gravar de novo enquanto a expedição dura
    with con:
        con.execute("UPDATE pets SET state = json_remove(state, '$.trip') WHERE id = ?", (b,))
    assert R.drive(con, start + 301) == 1 and row_of(con, b)["place"] == rv["place"]
    assert any("assim que pôde" in t for t in notes(con, bia.id))
    assert R.drive(con, start + 302) == 0


def test_the_reunion_lineup_during_the_fight_goes_now_and_opens_the_frontier_like_the_hand(tmp_path, monkeypatch):
    con, start = db.connect(tmp_path / "db.sqlite"), start_of()
    far = next(p for p in R.ROLE_OF if pet.PLACES[p].get("min", 0) > 0)
    monkeypatch.setattr(R, "host", lambda s: far)  # a Reunião num lugar da fronteira que ainda não abriu para ele
    rv = R.spec(start)
    (ana, pid), = crowd(con, "rancho", ["Ana"], start - 3 * 86400)
    assert pet.locked_for(state_of(con, pid), far)
    text = R.lineup(con, ana.id, True, start + HOUR)  # escalar com a Reunião em andamento manda na hora
    assert "já está" in text and row_of(con, pid)["place"] == far
    visit = state_of(con, pid)["visit"]
    assert visit["from"] == "rancho" and visit["slots"] == rv["slots"] and visit["until"] == rv["end"]
    # depois que os três caem (sem a Rainha), a escalação fecha
    with con:
        for slot in rv["slots"]:
            con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, done) VALUES (?, ?, 0, ?, ?, ?, ?)"
                        " ON CONFLICT(slot) DO UPDATE SET hp = 0, done = excluded.done",
                        (slot, far, R.HP, petdefense._iso(start), petdefense._iso(rv["end"]), start + 2 * HOUR))
    with pytest.raises(ValueError, match="selo"):
        R.lineup(con, ana.id, False, start + 3 * HOUR)
    assert not R.view(con, ana.id, start + 3 * HOUR)["lineup"]["open"]


def test_the_reunion_lineup_works_with_the_bichinho_token(settings, monkeypatch):
    import time

    from fastapi.testclient import TestClient

    from cardline import auth
    from cardline.server import create_app

    monkeypatch.setattr(R, "TEASE", 8 * 86400.0)  # a próxima terça, qualquer que seja o dia do teste, já está com o selo
    con = db.connect(settings.db_path)
    (user, pid), = crowd(con, "rancho", ["Ana"], time.time() - 60)
    token, _ = auth.new_token(con, user.id, "Reunião", "bichinho", 30)
    client = TestClient(create_app(settings))
    headers = {"Authorization": f"Bearer {token}"}
    saved = client.post("/api/pet/reuniao/escalar", headers=headers, json={"on": True})
    assert saved.status_code == 200 and "escalado" in saved.json()["result"]["text"]
    assert saved.json()["pet"]["reunion"]["lineup"]["on"]
    again = client.post("/api/pet/reuniao/escalar", headers=headers, json={"on": True})
    assert again.status_code == 400 and "já está escalado" in again.json()["detail"]
    removed = client.post("/api/pet/reuniao/escalar", headers=headers, json={"on": False})
    assert removed.status_code == 200 and not removed.json()["pet"]["reunion"]["lineup"]["on"]
