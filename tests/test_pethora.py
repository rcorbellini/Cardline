"""A Hora dos Chefes (`pethora`, 20/12/2026): todos os chefões de evento ao mesmo tempo, um em cada lugar, no domingo das 21h
às 24h, com a rota (a preparação), a luta de sempre em cada lugar (o acontecimento) e o baú da Hora (a recompensa)."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from cardline import auth, db, pet, petagenda, petchest, petdefense, pethora, petlive, petsessions
from cardline.config import Settings

HOUR = 3600.0
WELL = dict(food=90.0, energy=100.0, joy=90.0, spoil=80.0, respect=80.0)


@pytest.fixture
def con(tmp_path, monkeypatch):
    monkeypatch.setattr(petlive, "_VER", {})
    monkeypatch.setattr(petlive, "_REPLAYS", type(petlive._REPLAYS)())
    petsessions.clear()
    c = db.connect(Settings(root=tmp_path, admin_email="dono@teste.dev").db_path)
    yield c
    petsessions.clear()


def hora_start(after: float = 1_800_000_000.0) -> float:
    return pethora.upcoming(after)["start"]


def state_of(con, pid) -> dict:
    return json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (pid,)).fetchone()[0])


def row_of(con, pid):
    return con.execute("SELECT * FROM pets WHERE id = ?", (pid,)).fetchone()


def put(con, pid, st: dict) -> None:
    with con:
        con.execute("UPDATE pets SET state = ?, place = ? WHERE id = ?", (json.dumps(st), st["place"], pid))


def someone(con, name: str, place: str, now: float, xp: int = 0) -> tuple:
    u = auth.upsert_user(con, f"{name.lower()}@teste.dev", f"{name} Teste")
    pid = pet.hatch(con, u.id, None, f"Bicho de {name}", now=now)
    put(con, pid, state_of(con, pid) | WELL | {"place": place, "xp": max(state_of(con, pid)["xp"], xp)})
    return u, pid


def fall(con, h: dict, place: str, at: float, hits: dict[int, float]) -> None:
    """O chefão da Hora em `place` caiu em `at`, com o dano de cada conta (`hits`: a conta e o dano)."""
    slot = pethora.slot_of(h, place)
    with con:
        con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, sync_v, peak, done) VALUES (?, ?, 0, 100, ?, ?, 1, 0, ?)",
                    (slot, place, petdefense._iso(h["start"]), petdefense._iso(h["end"]), at))
        for uid, dmg in hits.items():
            pid = con.execute("SELECT id FROM pets WHERE user_id = ? ORDER BY id DESC LIMIT 1", (uid,)).fetchone()[0]
            con.execute("INSERT INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos) VALUES (?, ?, ?, ?, 0)", (slot, uid, pid, dmg))


def test_the_boss_hour_is_on_sunday_from_21h_to_midnight_with_every_event_boss_at_once():
    """Domingo, 21h, no horário de Brasília, por três horas: um chefão em cada lugar do chefão de evento (a fronteira também),
    cada um com o `slot` dele. O chefão comum cuja janela cruza a Hora sai, e o domingo de antes da primeira não muda."""
    start = hora_start()
    local = datetime.fromtimestamp(start, timezone(timedelta(hours=-3)))
    assert (local.weekday(), local.hour, local.minute) == (6, 21, 0)
    assert pethora.at(start + 1)["end"] == start + 3 * HOUR
    bosses = petdefense.event_bosses(start + 1)
    assert [b["place"] for b in bosses] == list(petdefense.event_places()) and len(bosses) == 12
    assert len({b["slot"] for b in bosses}) == 12 and all(pethora.of_slot(b["slot"]) for b in bosses)
    for b in bosses:
        assert petdefense.boss_here(start + 1, b["place"])["slot"] == b["slot"]
    assert petdefense.boss_here(start + 1, "rancho") is None
    assert petdefense.boss_at(start + 3 * HOUR + 1) is None  # o comum das 22h saiu para ela, e o das 4h vem depois
    nxt = petdefense.boss_at(start + 7 * HOUR + 1)
    assert nxt is not None and not nxt.get("hora")
    first = datetime.fromisoformat(pethora.SINCE).timestamp()
    assert pethora.at(first - 7 * 86400 + 22 * HOUR) is None  # o domingo de antes da primeira Hora fica como foi
    assert pethora.at(first + 22 * HOUR) is not None


def test_each_boss_of_the_hour_fights_in_its_own_place_and_opens_the_frontier(con):
    """Cada lugar tem o chefão dele ao mesmo tempo: a luta ao vivo de cada um é a de sempre, e a fronteira abre para a
    visita de quem não tem o nível."""
    start = hora_start()
    for place in ("vulcao", "pico", "abismo"):
        assert petdefense.present(con, place, start + 60)["place"] == place
        F = petlive.at(con, place, start + 60)
        assert F["kind"] == "chefao" and F["boss"]["slot"] == pethora.slot_of(pethora.at(start + 1), place)
    assert petdefense.event_open(con, "abismo", start + 60)
    assert set(petdefense.on_map(con, start + 60)) >= set(petdefense.event_places())


def test_the_route_of_the_boss_hour_takes_the_pet_from_boss_to_boss_and_back_home(con):
    """A preparação: a rota abre dois dias antes; na hora, o ativo acorda e vai ao primeiro chefão de pé da rota, ao próximo
    quando ele cai, e volta para onde estava quando a rota acaba."""
    start = hora_start()
    u, pid = someone(con, "Ana", "praia", start - 3 * 86400)
    row, st = row_of(con, pid), state_of(con, pid)
    with pytest.raises(ValueError, match="dois dias antes"):
        pethora.set_route(con, row, st, "vulcao,pico", start - 3 * 86400)
    with pytest.raises(ValueError, match="não tem chefão"):
        pethora.set_route(con, row, st, "rancho", start - HOUR)
    text = pethora.set_route(con, row, st, "vulcao, pico, vulcao", start - HOUR)
    assert "Vulcão" in text and st[pethora.MARK]["route"] == ["vulcao", "pico"]
    assert not pethora.guide(con, row, st, start - 60)  # antes da hora, nada
    st["sleep_until"] = start + HOUR  # dormindo: a Hora acorda
    with con:
        assert pethora.guide(con, row, st, start + 10)
    assert st["place"] == "vulcao" and st[pethora.MARK]["from"] == "praia" and not pet.asleep(st, start + 10)
    h = pethora.at(start + 1)
    fall(con, h, "vulcao", start + 600, {u.id: 10.0})
    with con:
        assert pethora.guide(con, row, st, start + 700)
    assert st["place"] == "pico"
    fall(con, h, "pico", start + 1200, {u.id: 5.0})
    with con:
        assert pethora.guide(con, row, st, start + 1300)
    assert st["place"] == "praia" and st[pethora.MARK]["back"]


def test_moving_the_pet_by_hand_during_the_boss_hour_stops_the_route(con):
    """Quem manda o ativo para outro lugar com a mão durante a Hora decide: a rota para, e no fim ele fica onde o dono deixou."""
    start = hora_start()
    u, pid = someone(con, "Bia", "praia", start - HOUR)
    row, st = row_of(con, pid), state_of(con, pid)
    pethora.set_route(con, row, st, "vulcao", start - HOUR)
    put(con, pid, st)
    pet.act(con, u.id, "ir", "pedreira", start + 60)
    st = state_of(con, pid)
    assert st["place"] == "pedreira" and st[pethora.MARK]["off"]
    with con:
        pethora.guide(con, row_of(con, pid), st, start + 120)
    assert st["place"] == "pedreira"
    with con:
        pethora.guide(con, row_of(con, pid), st, start + 4 * HOUR)
    assert st["place"] == "pedreira" and st[pethora.MARK]["back"]


def test_the_boss_hour_chest_pays_once_by_the_falls_and_the_full_hour_makes_the_drawn_item_legendary(con):
    """A recompensa: depois do fim, quem bateu em alguma queda leva o baú da Hora (as moedas e o pó da Noite pela parte do
    dano, a pedra, o ovo pela presença nas quedas), uma vez só; quem não bateu em queda nenhuma não leva. Com todos os
    chefões caídos, o item sorteado entre quem bateu sai lendário."""
    start = hora_start()
    h = pethora.at(start + 1)
    a, apid = someone(con, "Ana", "praca", start - HOUR)
    b, bpid = someone(con, "Bia", "praca", start - HOUR)
    c, cpid = someone(con, "Cid", "praca", start - HOUR)
    for k, place in enumerate(pethora.places()):
        fall(con, h, place, start + 600 + k, {a.id: 30.0, b.id: 10.0} if k < 6 else {b.id: 10.0})
    with con:  # Cid bateu num chefão que não caiu (outra Hora não conta: aqui, um chefão sem queda)
        con.execute("UPDATE pet_bosses SET done = NULL, hp = 50 WHERE slot = ?", (pethora.slot_of(h, pethora.places()[-1]),))
        con.execute("INSERT INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos) VALUES (?, ?, ?, 5, 0)",
                    (pethora.slot_of(h, pethora.places()[-1]), c.id, cpid))
    table = pethora.standing(con, h)
    assert len(table[a.id]["falls"]) == 6 and len(table[b.id]["falls"]) == 11 and table[c.id]["falls"] == []
    early = start + HOUR
    st = state_of(con, apid)
    with con:
        assert not pethora.settle(con, row_of(con, apid), st, early)  # o último ainda está de pé: espera o fim
    later = h["end"] + pethora.SETTLE + 1
    paid = {}
    for uid, pid in ((a.id, apid), (b.id, bpid), (c.id, cpid)):
        st = state_of(con, pid)
        coins = st["coins"]
        with con:
            pethora.settle(con, row_of(con, pid), st, later)
            put(con, pid, st)
        paid[uid] = st["coins"] - coins
        with con:
            assert not pethora.settle(con, row_of(con, pid), state_of(con, pid), later + HOUR)  # uma vez só
    assert paid[a.id] > 0 and paid[b.id] > 0 and paid[c.id] == 0
    chests = {r["user_id"]: json.loads(r["data"]) for r in con.execute("SELECT user_id, data FROM pet_chests WHERE kind = 'chefao'")}
    assert set(chests) == {a.id, b.id}
    assert chests[a.id]["hora"]["falls"] == 6 and chests[a.id]["hora"]["egg_chance"] == 1.0  # seis quedas: o ovo certo
    assert chests[a.id]["egg_ids"] and chests[a.id]["hora"]["full"] is False
    # a Hora cheia: o último cai também
    h2 = pethora.at(hora_start(h["end"] + 1) + 1)
    for k, place in enumerate(pethora.places()):
        fall(con, h2, place, h2["start"] + 600 + k, {a.id: 30.0, b.id: 10.0})
    done = pethora.due(con, h2)
    assert done == h2["start"] + 600 + len(pethora.places()) - 1  # todos caíram: não espera o fim
    winner = pethora.legend_to(pethora.standing(con, h2), h2)
    pid = apid if winner == a.id else bpid
    st = state_of(con, pid)
    with con:
        assert pethora.settle(con, row_of(con, pid), st, done + 1)
    data = json.loads(con.execute("SELECT data FROM pet_chests WHERE user_id = ? ORDER BY id DESC LIMIT 1", (winner,)).fetchone()[0])
    assert data["hora"]["full"] and data["hora"]["legend"]
    assert con.execute("SELECT rarity FROM pet_gear WHERE id = ?", (data["gear"][0],)).fetchone()[0] == "lendario"


def test_the_boss_hour_regular_event_prize_still_pays_each_boss(con):
    """Cada chefão da Hora que cai paga o prêmio do chefão de evento de sempre a quem bateu (`collect_boss`), além do baú."""
    start = hora_start()
    h = pethora.at(start + 1)
    a, apid = someone(con, "Ana", "vulcao", start - HOUR)
    fall(con, h, "vulcao", start + 600, {a.id: 30.0})
    st = state_of(con, apid)
    coins = st["coins"]
    with con:
        assert petdefense.collect_boss(con, row_of(con, apid), st, start + 700)
    assert st["coins"] > coins
    assert petchest.pending(con, a.id)


def test_the_boss_hour_shows_in_the_event_agenda_and_blocks_other_event_sessions(con):
    """A agenda mostra a Hora que vem (com os doze e os lugares) e a de agora (com a vida de cada um). O painel chama uma Hora
    de teste, e não marca chefão de evento, trombeta nem Reunião em cima dela."""
    start = hora_start()
    nxt = [i for i in petagenda.next_items(start - 86400) if i["kind"] == "hora"]
    assert len(nxt) == 1 and len(nxt[0]["bosses"]) == 12
    assert not [i for i in petagenda.next_items(start - 86400) if i["kind"] == "evento" and i["starts_at"] == petdefense._iso(start + HOUR)]
    now = [i for i in petagenda.now_items(con, start + 60) if i["kind"] == "hora"]
    assert len(now) == 1 and all(b["hp_pct"] == 100 for b in now[0]["bosses"])
    assert not [i for i in petagenda.now_items(con, start + 60) if i["kind"] == "evento"]
    admin = auth.upsert_user(con, "dono@teste.dev", "Dono").id
    with pytest.raises(petsessions.Invalid, match="Hora dos Chefes"):
        petsessions.create(con, admin, "evento", "vulcao", start + HOUR, 30, 1.0, start - HOUR)
    with pytest.raises(petsessions.Invalid, match="Hora dos Chefes"):
        petsessions.horn(con, admin, "vulcao", start + HOUR)
    t = start + 86400 + 5 * 60  # uma Hora de teste do painel, na segunda à noite, com a potência dela
    s = petsessions.create(con, admin, "hora", "praca", t, 60, 2.0, t - 60)
    test = pethora.at(t + 1)
    assert test["session"] == s["id"] and test["power"] == 2.0 and test["end"] == t + HOUR
    assert petdefense.boss_here(t + 1, "pico")["power"] == 2.0
    with pytest.raises(petsessions.Invalid, match="Hora dos Chefes"):
        petsessions.create(con, admin, "hora", "praca", t + 600, 60, 1.0, t - 60)
    with pytest.raises(petsessions.Invalid, match="nesse dia"):  # uma por dia: os chefões dela guardam o dia
        petsessions.create(con, admin, "hora", "praca", t + 2 * HOUR, 30, 1.0, t - 60)


def test_the_boss_hour_gold_shows_apart_in_the_flow_and_in_the_panel(con, capsys):
    """O ouro da Hora aparece à parte (o dono, 21/12/2026: "o importante é ver se as métricas de gold vão dá essa visão"): os
    chefões dela pagam o prêmio do chefão de evento com a origem `hora_chefoes`, o baú com `hora`, o resumo da luta é
    `hora_fim`, e a parte `hora` do painel do equilíbrio mostra quanto ela soltou e em quantos dias de moedas da conta."""
    import importlib.util
    from pathlib import Path

    from cardline import petmetrics
    start = hora_start()
    h = pethora.at(start + 1)
    a, apid = someone(con, "Ana", "vulcao", start - HOUR)
    fall(con, h, "vulcao", start + 600, {a.id: 30.0})
    st = state_of(con, apid)
    with con:
        assert petdefense.collect_boss(con, row_of(con, apid), st, start + 700)
        put(con, apid, st)
        pethora.settle(con, row_of(con, apid), state_of(con, apid), h["end"] + pethora.SETTLE + 1)
        petmetrics.summarize_bosses(con, h["end"] + pethora.SETTLE + 1)
    srcs = {r[0]: r[1] for r in con.execute("SELECT src, SUM(gain) FROM pet_flow WHERE res = 'moedas' GROUP BY src")}
    assert srcs.get(pethora.SRC_BOSSES, 0) > 0 and srcs.get(pethora.SRC, 0) > 0 and "chefao_lugar" not in srcs
    assert con.execute("SELECT COUNT(*) FROM pet_fights WHERE ctx = 'hora_fim'").fetchone()[0] == 1
    path = Path(__file__).resolve().parents[1] / "scripts" / "bichinho_painel.py"
    spec = importlib.util.spec_from_file_location("bichinho_painel", path)
    painel = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(painel)
    con.row_factory = __import__("sqlite3").Row
    painel.hour(con, "2000-01-01")
    out = capsys.readouterr().out
    assert "A Hora dos Chefes" in out and "Os chefões da Hora: 1 luta, 1 caíram" in out
