"""As sessões manuais de chefão do painel do administrador (`petsessions`, 07/12/2026): o chefão de evento, a Reunião dos
Filhos e a Rainha das Doze, na hora ou numa hora marcada, com a potência só daquela sessão (a vida e o golpe do chefão)."""
import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pet, petarena, petdefense, petlair, petlive, petreunion, petsessions
from cardline.config import Settings
from cardline.server import create_app

HOUR = 3600.0
L = petdefense.LEVEL_TIME
WELL = dict(food=90.0, energy=100.0, joy=90.0, spoil=80.0, respect=80.0)


def quiet_time() -> float:
    """Uma hora sem chefão de evento nem Reunião por perto (o começo de um trecho de seis horas, antes do chefão chegar)."""
    slot_start = (int(1_800_000_000.0 // petdefense.BOSS_EVERY) + 1) * petdefense.BOSS_EVERY
    while petreunion.next_start(slot_start - 7 * HOUR) < slot_start + 7 * HOUR:
        slot_start += petdefense.BOSS_EVERY
    return slot_start + 60.0


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    monkeypatch.setattr(petlive, "_VER", {})
    monkeypatch.setattr(petlive, "_REPLAYS", type(petlive._REPLAYS)())
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


def state_of(con, pid) -> dict:
    return json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (pid,)).fetchone()[0])


def row_of(con, pid):
    return con.execute("SELECT * FROM pets WHERE id = ?", (pid,)).fetchone()


def crowd(con, place: str, names: list[str], now: float) -> list[tuple]:
    out = []
    for name in names:
        u = auth.upsert_user(con, f"{name.lower()}@teste.dev", f"{name} Teste")
        pid = pet.hatch(con, u.id, None, f"Bicho de {name}", now=now)
        with con:
            con.execute("UPDATE pets SET state = ?, place = ? WHERE id = ?", (json.dumps(state_of(con, pid) | WELL | {"place": place}), place, pid))
            petdefense.arrive(con, u.id, place, now)
        out.append((u, pid))
    return out


def boss_admin(con) -> int:
    return auth.upsert_user(con, "dono@teste.dev", "Dono").id


def fight_event(settings, power: float) -> dict:
    """Um chefão de evento do painel no Vulcão, com duas contas lutando uma rodada: a vida que ele perdeu, o que cada conta
    gravou e o que a barra da página mostrou."""
    con = db.connect(settings.db_path)
    t0 = quiet_time()
    people = crowd(con, "vulcao", ["Ana", "Bia"], t0 - HOUR)
    admin = auth.upsert_user(con, "dono@teste.dev", "Dono")
    s = petsessions.create(con, admin.id, "evento", "vulcao", None, 60, power, t0)
    boss = petdefense.boss_at(t0 + 1)
    v = petdefense.view(con, people[0][0], t0 + 50)["defense"]
    with con:
        petdefense.advance(con, row_of(con, people[0][1]), state_of(con, people[0][1]), t0 + L + 1)
    hits = dict(con.execute("SELECT user_id, dmg FROM pet_boss_hits WHERE slot = ?", (boss["slot"],)).fetchall())
    life = petdefense.boss_life(con, boss)
    struck = sum(d for _, src, _, got in v["replay"]["hits"] if src == 0 for _, d in got)  # o golpe do chefão nos bichinhos, na rodada
    return {"session": s, "boss": boss, "hits": hits, "lost": life["hp_max"] - life["hp"], "meter": v["boss_meter"]["steps"][-1][1],
            "struck": struck,
            "forecast": petdefense.forecast(con, row_of(con, people[1][1]), state_of(con, people[1][1]), t0 + L + 1)}


def test_a_panel_event_comes_now_with_its_power_on_life_and_strike(settings):
    """O chefão de evento do painel vem na hora, no lugar e pelo tempo escolhidos, e a potência atravessa até a luta de
    verdade: com 2, a vida perde a metade do que as contas tiraram, a barra da página faz a mesma conta do fechamento, e o
    golpe que tira vida sai em dobro. Na luta solta (07/12/2026), o chefão que bate mais forte muda a luta, então o crédito
    de cada conta é o da luta dele (não o da luta com potência 1)."""
    one = fight_event(settings, 1.0)
    assert one["boss"]["place"] == "vulcao" and one["boss"]["slot"] == petsessions.EVENT_BASE + one["session"]["id"]
    assert one["boss"]["end"] - one["boss"]["start"] == pytest.approx(HOUR)
    assert one["lost"] == pytest.approx(sum(one["hits"].values()))
    petsessions.clear()
    two = fight_event(Settings(root=settings.root / "dois", admin_email="dono@teste.dev"), 2.0)
    assert two["lost"] == pytest.approx(sum(two["hits"].values()) / 2)
    for r in (one, two):  # a barra da página faz a mesma conta do fechamento
        assert r["meter"] == pytest.approx(r["lost"], rel=1e-5)
    assert two["struck"] > one["struck"] > 0  # na luta solta, o golpe dele sai mais forte
    assert two["forecast"] > 0


def test_a_panel_event_takes_the_place_of_the_regular_one_in_its_window(settings):
    """O comum cuja janela cruza a da sessão sai (como sai para a Reunião); antes e depois dela, a agenda é a de sempre."""
    con = db.connect(settings.db_path)
    t = quiet_time()
    regular = next(petdefense.boss_at(t + k * 600) for k in range(80) if petdefense.boss_at(t + k * 600))
    mid = regular["start"] + HOUR
    other = next(p for p in petdefense.event_places() if p != regular["place"])
    petsessions.create(con, boss_admin(con), "evento", other, mid, 30, 1.0, mid - 10)
    assert petdefense.boss_at(regular["start"] + 1) is None  # a janela inteira do comum sai
    assert petdefense.boss_at(mid + 1)["place"] == other
    assert petdefense.boss_at(mid + 31 * 60) is None
    nxt = petdefense.boss_at(regular["start"] + petdefense.BOSS_EVERY + 1)
    assert nxt is not None and nxt["slot"] == regular["slot"] + 1


def test_a_scheduled_reunion_enters_the_agenda_with_its_power(settings):
    """A Reunião marcada entra na agenda (o anúncio, o lugar, a duração), tira o evento comum da janela, e a potência chega
    à luta dos irmãos: cada ponto de dano vale a metade com 2 (`pts`), e os golpes deles batem mais forte."""
    con = db.connect(settings.db_path)
    now = quiet_time()
    start = now + 3 * HOUR
    petsessions.create(con, boss_admin(con), "reuniao", "bosque", start, 90, 2.0, now)
    assert petreunion.next_start(now) == start
    rv = petreunion.at(start + 60)
    assert rv["place"] == "bosque" and rv["end"] == start + 90 * 60 and rv["power"] == 2.0
    assert petreunion.of_slot(rv["slots"][1])[0]["start"] == start
    assert petreunion.at(start + 91 * 60) is None
    assert petdefense.boss_at(start + 60) is None  # o evento comum sai para ela
    bros = petreunion.brothers(con, rv, start + 60)
    assert all(b["power"] == 2.0 for b in bros)
    people = crowd(con, "bosque", ["Ana", "Bia", "Cid"], start - HOUR)
    pets = [petreunion.brawler(row_of(con, pid), state_of(con, pid), [], start, "bosque") for _, pid in people]
    aim, auto = [0, 1, 2], [False] * 3
    plain = petreunion.fight(pets, aim, auto, [b | {"power": 1.0} for b in bros], "x", length=30.0)
    strong = petreunion.fight(pets, aim, auto, bros, "x", length=30.0)
    assert [b["pts"] for b in strong["bros"]] == pytest.approx([b["pts"] / 2 for b in plain["bros"]])
    assert sum(p["taken"] for p in strong["pets"]) > sum(p["taken"] for p in plain["pets"])


def test_a_panel_queen_waits_for_her_hour_costs_nothing_and_carries_the_power(settings):
    """A Rainha das Doze do painel é a linha do chamado, com o administrador de dono e sem gastar relíquia: antes da hora
    marcada ela não está no campo; na hora, vem com a potência (a luta solta a lê do chefão: a vida aguenta e o golpe bate
    tantas vezes, como no evento acima)."""
    con = db.connect(settings.db_path)
    now = quiet_time()
    admin = auth.upsert_user(con, "dono@teste.dev", "Dono")
    s = petsessions.create(con, admin.id, "rainha", "pico", now + HOUR, None, 3.0, now)
    row = con.execute("SELECT * FROM pet_bosses WHERE slot = ?", (s["slot"],)).fetchone()
    assert row["owner"] == admin.id and row["tier"] == 0 and row["t1"] - row["t0"] == petlair.QUEEN_STAY
    assert petdefense.called_at(con, "pico", now + 10) is None
    queen = petdefense.called_at(con, "pico", now + HOUR + 10)
    assert queen["queen"] and queen["power"] == 3.0


def test_sessions_refuse_what_does_not_fit(settings):
    con = db.connect(settings.db_path)
    now = quiet_time()
    with pytest.raises(petsessions.Invalid, match="potência"):
        petsessions.create(con, boss_admin(con), "evento", "vulcao", None, None, 0.0, now)
    with pytest.raises(petsessions.Invalid, match="já passou"):
        petsessions.create(con, boss_admin(con), "evento", "vulcao", now - HOUR, None, 1.0, now)
    with pytest.raises(petsessions.Invalid, match="lugar"):
        petsessions.create(con, boss_admin(con), "reuniao", "forte", None, None, 1.0, now)
    with pytest.raises(petsessions.Invalid, match="duração"):
        petsessions.create(con, boss_admin(con), "evento", "vulcao", None, 1, 1.0, now)
    petsessions.create(con, boss_admin(con), "reuniao", "praia", now + HOUR, 120, 1.0, now)
    with pytest.raises(petsessions.Invalid, match="Reunião"):  # o evento do painel não cruza a Reunião
        petsessions.create(con, boss_admin(con), "evento", "vulcao", now + 2 * HOUR, 30, 1.0, now)
    with pytest.raises(petsessions.Invalid, match="Reunião"):
        petsessions.create(con, boss_admin(con), "rainha", "praia", now + 2 * HOUR, 30, 1.0, now)
    petsessions.create(con, boss_admin(con), "rainha", "pico", now + 2 * HOUR, 30, 1.0, now)  # em outro lugar, cabe
    with pytest.raises(petsessions.Invalid, match="chamado"):
        petsessions.create(con, boss_admin(con), "rainha", "pico", now + 2 * HOUR + 600, 30, 1.0, now)


def test_stop_cancels_the_scheduled_and_ends_the_running(settings):
    con = db.connect(settings.db_path)
    now = quiet_time()
    later = petsessions.create(con, boss_admin(con), "rainha", "gruta", now + HOUR, None, 1.0, now)
    petsessions.stop(con, later["id"], now)
    assert con.execute("SELECT 1 FROM pet_bosses WHERE slot = ?", (later["slot"],)).fetchone() is None
    ev = petsessions.create(con, boss_admin(con), "evento", "praia", None, 60, 1.0, now)
    assert petdefense.boss_at(now + 600)["place"] == "praia"
    petsessions.stop(con, ev["id"], now + 600)
    assert petdefense.boss_at(now + 601) is None
    with pytest.raises(petsessions.Invalid):
        petsessions.stop(con, ev["id"], now + 700)
    petsessions.clear()  # o servidor reiniciou: a sessão volta do banco, com o fim de agora
    petsessions.refresh(con)
    assert petdefense.boss_at(now + 500)["place"] == "praia" and petdefense.boss_at(now + 601) is None


def test_the_admin_routes(settings, monkeypatch):
    """O painel pelas rotas: só o administrador, com o horário de Brasília quando vem sem fuso."""
    now = quiet_time()
    monkeypatch.setattr("cardline.server.time.time", lambda: now)
    client = TestClient(create_app(settings))
    v = client.get("/api/admin/chefoes").json()
    assert [k["key"] for k in v["kinds"]] == ["evento", "reuniao", "rainha", "arena", "ruptura", "hora"] and v["items"] == []
    r = client.post("/api/admin/chefoes", json={"kind": "evento", "place": "vulcao", "power": 1.5, "minutes": 45})
    assert r.status_code == 201
    item = r.json()["items"][0]
    assert item["status"] == "acontecendo" and item["power"] == 1.5 and item["bosses"][0]["label"]
    local = datetime.fromtimestamp(now + 4 * HOUR, timezone(timedelta(hours=-3)))  # sem o fuso: o horário de Brasília
    r = client.post("/api/admin/chefoes", json={"kind": "rainha", "place": "pico", "starts_at": local.strftime("%Y-%m-%dT%H:%M")})
    assert r.status_code == 201, r.text
    queen = next(i for i in r.json()["items"] if i["kind"] == "rainha")
    assert queen["status"] == "agendada"
    assert abs(datetime.fromisoformat(queen["starts_at"]).timestamp() - (now + 4 * HOUR)) < 60
    assert client.post("/api/admin/chefoes", json={"kind": "evento", "place": "vulcao", "power": 50}).status_code == 400
    assert client.delete(f"/api/admin/chefoes/{queen['id']}").json()["items"][0]["status"] in ("cancelada", "acontecendo")
    assert client.delete("/api/admin/chefoes/999").status_code == 404


@pytest.mark.contas
def test_only_the_admin_calls_bosses(settings):
    client = TestClient(create_app(settings))
    con = db.connect(settings.db_path)
    u = auth.upsert_user(con, "outra@teste.dev", "Outra Pessoa")
    client.cookies.set(auth.COOKIE, auth.new_session(con, u.id))
    assert client.get("/api/admin/chefoes").status_code == 403
    assert client.post("/api/admin/chefoes", json={"kind": "evento", "place": "vulcao"}).status_code == 403


def test_the_sessions_table_migrates(settings):
    con = db.connect(settings.db_path)
    with con:
        con.execute("DROP TABLE pet_sessions")
        con.execute("PRAGMA user_version = 86")
    con.close()
    con = db.connect(settings.db_path)
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
    assert con.execute("SELECT COUNT(*) FROM pet_sessions").fetchone()[0] == 0


def test_the_arena_night_is_on_saturday_evening_away_from_the_event_boss_and_the_panel_can_call_one(settings):
    """A Noite da Arena (09/12/2026, o pedido do dono): todo sábado às 20h de Brasília, por duas horas, fora das janelas do
    chefão de evento (quem põe o ativo na Arena não perde o chefão). O painel chama uma fora da agenda, sem potência, e não
    deixa duas Noites se cruzarem (o mesmo placar pagaria duas vezes)."""
    from cardline import petnoite
    con = db.connect(settings.db_path)
    admin = boss_admin(con)
    night = petnoite.upcoming(1_800_000_000.0)
    local = datetime.fromtimestamp(night["start"], timezone(timedelta(hours=-3)))
    assert (local.weekday(), local.hour, local.minute) == (5, 20, 0) and night["end"] - night["start"] == petnoite.STAY
    assert petnoite.at(night["start"] + 60)["start"] == night["start"] and petnoite.at(night["start"] - 60) is None
    t = night["start"] - petdefense.BOSS_EVERY
    while t < night["end"]:  # nenhum chefão de evento de uma hora antes até o fim (o das 22h chega quando ela acaba)
        if t >= night["start"] - HOUR:
            assert petdefense.boss_at(t) is None
        t += 300.0
    now = quiet_time()
    made = petsessions.create(con, admin, "arena", "arena", None, 30, 4.0, now)
    assert made["power"] == 1.0 and petnoite.at(now + 60)["session"] == made["id"]
    with pytest.raises(petsessions.Invalid, match="Noite da Arena"):
        petsessions.create(con, admin, "arena", "arena", now + 600, 30, 1.0, now)
    assert any(i["kind"] == "arena" for i in petsessions.view(con, now)["items"])
    petsessions.stop(con, made["id"], now + 120)
    assert petnoite.at(now + 600) is None


def test_who_fought_the_arena_night_gets_the_chest_once_and_one_of_them_the_legendary(settings, monkeypatch):
    """O prêmio da Noite: quem lutou `PRESENCE` ciclos leva o baú na Arena (as moedas e o pó de um irmão da Reunião pela
    parte do placar, e uma pedra), uma vez só; um lendário sai para uma das contas que lutaram; quem não foi não leva."""
    from cardline import petchest, petgear, petnoite
    monkeypatch.setattr(petnoite, "PRESENCE", 2)  # dois ciclos bastam no teste (a luta de cada ciclo leva um tempo)
    monkeypatch.setattr(petnoite, "LEGEND_MIN", 1)  # a Noite de duas contas passa do mínimo do lendário no teste
    con = db.connect(settings.db_path)
    admin = boss_admin(con)
    now = quiet_time()
    people = crowd(con, "praca", ["Ana", "Bia", "Caio"], now)
    for u, pid in people[:2]:
        with con:
            st = state_of(con, pid) | WELL | {"xp": pet.xp_for(30), "stats": {s: 120 for s in pet.STATS}}
            con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), pid))
        pet.act(con, u.id, "ir", "arena", now=now + 1)
    s = petsessions.create(con, admin, "arena", "arena", None, 15, 1.0, now)
    t = now + 2
    for _ in range(3):
        t += pet.ROUND_EVERY + 30
        pet.arena_round(con, t)
    pet.close_cycles(con, s["end"] + pet.ROUND_EVERY + 60)
    later = s["end"] + petnoite.SETTLE + 60
    before = {pid: state_of(con, pid)["coins"] for _, pid in people}
    for u, pid in people:
        pet.view(con, u.id, u, now=later)
    chests = {u.id: [json.loads(r["data"]) for r in con.execute("SELECT data FROM pet_chests WHERE user_id = ? AND kind = 'liga'", (u.id,))
                     if "night" in json.loads(r["data"])] for u, _ in people}
    fought = [u.id for u, _ in people[:2]]
    assert all(len(chests[uid]) == 1 for uid in fought) and chests[people[2][0].id] == []
    assert all(state_of(con, pid)["coins"] > before[pid] for _, pid in people[:2])
    legend = [uid for uid in fought if chests[uid][0]["night"]["legend"]]
    assert len(legend) == 1
    item = con.execute("SELECT * FROM pet_gear WHERE id = ?", (chests[legend[0]][0]["gear"][0],)).fetchone()
    assert item["rarity"] == "lendario"
    # o item da Noite não é de lugar nenhum: sai de um conjunto sorteado entre os que existem (20/12/2026, o dono)
    assert petgear.set_of(item) in petgear.SETS and petgear.describe(item)["set"]["key"] == petgear.set_of(item)
    for u, pid in people:  # abrir de novo não paga de novo
        pet.view(con, u.id, u, now=later + HOUR)
    assert all(sum("night" in json.loads(r["data"]) for r in con.execute("SELECT data FROM pet_chests WHERE user_id = ?", (uid,))) == 1 for uid in fought)
    opened = petchest.open_place(con, fought[0], "arena", later + 2 * HOUR)
    assert any(c.get("night") for c in opened)
    # o campeão: o 1º do placar entre quem levou o baú, com a contagem e a Trombeta do Desafiante, que só sai daqui
    table = petnoite.standing(con, {"start": s["start"], "end": s["end"]})
    champ = petnoite.champions(table)
    assert len(champ) >= 1 and set(champ) <= set(fought)
    for uid in fought:
        won = uid in champ
        assert petnoite.titles(con, uid) == int(won) and petgear.mats(con, uid).get("trombeta", 0) == int(won)
        assert bool(chests[uid][0]["night"].get("champion")) == won
    shown = pet.view(con, people[2][0].id, people[2][0], now=later + 3 * HOUR)["pet"]["arena_board"]["night"]
    assert {c["owner"]["id"] for c in shown["last"]["champions"]} == set(champ) and all(c["titles"] == 1 for c in shown["last"]["champions"])
    # o resultado da Noite (09/12/2026, o dono): o painel de cada conta e os rankings do dano, do levado e do curado, somados
    # dos ciclos (`petarena.combat`), sem pagar nada; pela página e pelo token do escopo bichinho
    assert shown["result"]["day"] and shown["tease"] == petnoite.TEASE  # o selo com a contagem no mapa, dois dias antes
    res = petnoite.report(con, fought[0], later)
    by = {p["owner"]["id"]: p for p in res["players"] if "owner" in p}
    assert set(by) <= set(fought) and len(res["players"]) == 2 and res["settled"]
    mine = next(p for p in res["players"] if p["me"])
    assert mine["dano"] > 0 and mine["levado"] > 0 and mine["ciclos"] >= 2 and mine["vivo"] > 0
    assert mine["dps"] == pytest.approx(mine["dano"] / mine["vivo"], rel=.05) and abs(sum(mine["por_tipo"].values()) - mine["dano"]) <= 3
    assert all(p["champion"] == (p["owner"]["id"] in champ) for p in res["players"] if "owner" in p)
    for key in petnoite.RANKS:
        values = [r["value"] for r in res["ranks"][key]]
        assert values == sorted(values, reverse=True) and [r["pos"] for r in res["ranks"][key]] == list(range(1, len(values) + 1))
    assert res["ranks"]["dano"][0]["value"] == max(p["dano"] for p in res["players"])
    # o resultado de relance: o seu baú (o que tinha), o item da Noite, o desenho e a reprise de cada um; os ciclos da Noite
    # guardam a luta (a reprise do resultado), não só os dois mais novos
    for p in res["players"]:  # o prêmio de cada um (o mesmo do baú) e de onde vieram os pontos (10/12/2026, o dono)
        assert sum(n * petarena.POINTS[k] for k, n in p["acoes"].items()) == p["pontos"]
        if p["ok"]:
            assert p["premio"]["coins"] > 0 and p["premio"]["trombeta"] == (p.get("owner", {}).get("id") in champ)
    me_row = next(p for p in res["players"] if p["me"])
    assert me_row["premio"]["coins"] == res["prize"]["coins"] and me_row["premio"]["po"] == res["prize"]["po"]
    assert res["prize"]["state"] == "aberto" and res["prize"]["coins"] > 0 and res["prize"]["rank"] in (1, 2)
    assert res["item"]["points"] == sum(t["pontos"] for t in table.values()) and res["item"]["min"] == petnoite.LEGEND_MIN
    assert all(p.get("sprite") and p.get("replay") for p in res["players"] if "owner" in p)
    assert pet.battle_json(con, mine["replay"], auth.get_user(con, fought[0]))["replay"]
    kept = con.execute("SELECT COUNT(*) FROM pet_battles WHERE json_extract(log, '$.cycle') = 1 AND json_extract(log, '$.replay') IS NOT NULL").fetchone()[0]
    assert kept >= 3
    with con:  # o ciclo que perdeu a reprise (e a lista dos lutadores) ainda conta: as fichas dizem quem é quem
        con.execute("UPDATE pet_battles SET log = json_remove(log, '$.replay', '$.fighters') WHERE json_extract(log, '$.cycle') = 1")
    again = next(p for p in petnoite.report(con, fought[0], later)["players"] if p["me"])
    assert again["dano"] == mine["dano"] and again["ciclos"] == table[fought[0]]["ciclos"] and again["ciclos"] >= 2
    assert shown["result"].get("rank") is None and not shown["result"].get("chest")  # quem não lutou não tem colocação nem baú
    token, _ = auth.new_token(con, fought[1], "Agente", "bichinho", 30)
    monkeypatch.setattr("cardline.server.time.time", lambda: later)
    with TestClient(create_app(settings)) as client:
        got = client.get("/api/pet/arena/noite", headers={"Authorization": f"Bearer {token}"})
        assert got.status_code == 200 and next(p for p in got.json()["players"] if p["me"])["ciclos"] >= 2


def test_the_challenger_horn_shows_on_the_map_places_it_plays_and_plays_by_the_bichinho_token(settings, monkeypatch):
    """A Trombeta no mapa (20/12/2026, o dono: "ganhei o trompete na batalha da arena mas não aparece em lugar algum"): o
    bichinho diz em quais lugares ela toca (`places[].horn`, os do chefão de evento) e quantas a conta guarda
    (`arena_board.night.horns`), para o cartão do lugar mostrar o botão. Pelo token do escopo `bichinho` também."""
    from cardline import petgear, petnoite
    con = db.connect(settings.db_path)
    now = quiet_time() + petdefense.BOSS_DELAY + petdefense.BOSS_STAY
    ((u, pid),) = crowd(con, "praca", ["Ana"], now)
    with con:
        petgear.give(con, u.id, petnoite.HORN_KEY, 2, "teste")
    monkeypatch.setattr(pet, "_ts", lambda t=None: now + 5 if t is None else float(t))
    token, _ = auth.new_token(con, u.id, "robô", "bichinho", 30)
    head = {"Authorization": f"Bearer {token}"}
    with TestClient(create_app(settings)) as client:
        got = client.get("/api/pet", headers=head)
        assert got.status_code == 200
        p = got.json()["pet"]
        horn = {x["key"] for x in p["places"] if x["horn"]}
        assert horn == set(petsessions.places(petsessions.HORN)) and "praca" in horn
        assert not {"rancho", "arena", "feira", "forte"} & horn
        assert p["arena_board"]["night"]["horns"] == 2 and p["horn_why"] is None  # toca: o botão fica ativo
        out = client.post("/api/pet/act", json={"action": "trombeta"}, headers=head)
        assert out.status_code == 200 and "para todos" in out.json()["result"]["text"]
        after = out.json()["pet"]
        assert after["arena_board"]["night"]["horns"] == 1
        # o chefão dela está aqui agora: o motivo, com a hora em que dá para tocar de novo (o botão desativado)
        assert after["horn_why"].startswith("Tem chefão de evento agora: tente depois das ")
        again = client.post("/api/pet/act", json={"action": "trombeta"}, headers=head)
        assert again.status_code != 200 and after["arena_board"]["night"]["horns"] == 1
    boss = petdefense.boss_at(now + 60)
    assert boss and boss["place"] == "praca" and petsessions.horn_host(boss["slot"]) == u.id


def test_the_challenger_horn_calls_an_event_boss_for_everyone_outside_the_schedule(settings):
    """A Trombeta do Desafiante (o prêmio do campeão da Noite): toca onde o ativo está e chama um chefão de evento para todos,
    por uma hora, na hora; gasta a trombeta. Não toca no meio (ou na véspera) do chefão da agenda, para nunca tirar o
    evento de ninguém, nem fora de um lugar de defesa, nem sem trombeta."""
    from cardline import petgear, petnoite
    con = db.connect(settings.db_path)
    now = quiet_time() + petdefense.BOSS_DELAY + petdefense.BOSS_STAY  # depois do chefão da agenda deste trecho: três horas livres
    (u, pid), (other, _) = crowd(con, "praca", ["Ana", "Bia"], now)
    with pytest.raises(pet.Limit, match="não tem"):
        pet.act(con, u.id, "trombeta", now=now + 1)
    with con:
        petgear.give(con, u.id, petnoite.HORN_KEY, 2, "teste")
    out = pet.act(con, u.id, "trombeta", now=now + 2)
    assert "para todos" in out["text"]
    boss = petdefense.boss_at(now + 60)
    assert boss and boss["place"] == "praca" and boss["end"] - boss["start"] == petsessions.HORN_STAY
    assert petsessions.horn_host(boss["slot"]) == u.id and petgear.mats(con, u.id)["trombeta"] == 1
    with pytest.raises(pet.Limit, match="chefão de evento"):  # o dela ainda está aqui
        pet.act(con, u.id, "trombeta", now=now + 120)
    sched = now  # o chefão da agenda: a trombeta não toca na hora dele
    while petdefense.boss_at(sched) is None or petdefense.boss_at(sched).get("session"):
        sched += 600.0
    with pytest.raises(pet.Limit, match="chefão de evento"):
        pet.act(con, u.id, "trombeta", now=sched + 1)
    assert petgear.mats(con, u.id)["trombeta"] == 1
    assert all(k["key"] != "trombeta" for k in petsessions.view(con, now)["kinds"])  # o painel não chama a trombeta


def test_who_blew_the_horn_gets_an_epic_when_the_boss_falls_and_the_others_get_the_usual(settings):
    """O chefão da trombeta paga como o de evento a todos que bateram; quem tocou leva, além disso, um épico ou melhor."""
    from cardline import petgear, petnoite
    con = db.connect(settings.db_path)
    now = quiet_time() + petdefense.BOSS_DELAY + petdefense.BOSS_STAY
    (u, pid), (other, oid) = crowd(con, "praca", ["Ana", "Bia"], now)
    with con:
        petgear.give(con, u.id, petnoite.HORN_KEY, 1, "teste")
    pet.act(con, u.id, "trombeta", now=now + 1)
    slot = petdefense.boss_at(now + 60)["slot"]
    with con:  # a queda, como a luta ao vivo grava: o chefão caiu, e as duas contas bateram
        con.execute("INSERT OR REPLACE INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, done) VALUES (?, 'praca', 0, 100, ?, ?, ?)",
                    (slot, petdefense._iso(now), petdefense._iso(now + petsessions.HORN_STAY), now + 600))
        con.executemany("INSERT OR REPLACE INTO pet_boss_hits(slot, user_id, pet_id, dmg) VALUES (?, ?, ?, ?)", [(slot, u.id, pid, 60.0), (slot, other.id, oid, 40.0)])
    later = now + 600 + petdefense.BOSS_SETTLE + 60
    for who, p_id in ((u, pid), (other, oid)):
        row = row_of(con, p_id)
        st = pet._open(row, later)
        with con:
            assert petdefense.collect_boss(con, row, st, later)
    def gear_of(uid):
        return [r["rarity"] for r in con.execute("SELECT rarity FROM pet_gear WHERE user_id = ? AND source LIKE 'trombeta:%'", (uid,))]
    assert gear_of(u.id) and gear_of(u.id)[0] in ("epico", "lendario") and gear_of(other.id) == []


# --- a escalação da Noite da Arena (09/12/2026, o dono: "poder selecionar quem vai batalhar e quando chega na hora ele sai
# sozinho de onde tá, vai pra batalha e no fim volta") ----------------------------------------------------------------------

def resident(con, user_id, main, name, now, seed=1):
    """Um morador do rancho (a cópia do ativo), como em `tests/test_pet.py`."""
    with con:
        cur = con.execute("INSERT INTO pets(user_id, name, game, run_id, element, seed, born_at, state, updated_at, place, stash)"
                          " SELECT user_id, ?, game, run_id, element, seed + ?, born_at, state, updated_at, 'rancho', ? FROM pets WHERE id = ?",
                          (name, seed, pet._iso(now), main))
    pet.act(con, user_id, "morador", f"por:{cur.lastrowid}", now=now)
    return cur.lastrowid


def saturday_night() -> dict:
    from cardline import petnoite
    return petnoite.upcoming(1_800_000_000.0)


def test_the_arena_night_lineup_goes_at_the_hour_stays_and_comes_back(settings, monkeypatch):
    """A escalação: abre com o selo (48 h antes), um por conta; o morador escalado não começa uma expedição que volta depois do
    começo; na hora, o ativo dormindo acorda e vai, o morador sai do chefão do Berrante; durante a Noite ninguém tira o
    escalado (a viagem, o descanso, a troca, a volta do posto) e só os escalados lutam; no fim, cada um volta para onde estava."""
    from cardline import petnoite, petranch
    con = db.connect(settings.db_path)
    night = saturday_night()
    t0 = night["start"] - petnoite.TEASE - HOUR
    (ana, a), (bia, b), (caio, c) = crowd(con, "praca", ["Ana", "Bia", "Caio"], t0)
    rb = resident(con, bia.id, b, "Rubi", t0)
    rc = resident(con, caio.id, c, "Cobre", t0, seed=2)
    with pytest.raises(ValueError, match="abre quando o selo"):
        pet.act(con, ana.id, "escalar", str(a), now=t0)
    t1 = night["start"] - 3 * HOUR
    lineup = pet.view(con, ana.id, ana, now=t1)["pet"]["arena_board"]["night"]["lineup"]
    assert lineup["open"] and lineup["pick"] is None and {x["pet"] for x in lineup["candidates"]} == {a}
    assert pet.act(con, ana.id, "escalar", str(a), now=t1)["text"]
    ra = resident(con, ana.id, a, "Ametista", t1, seed=3)  # Ana tem também uma moradora posta na Arena, sem escala (o caso do dono)
    with con:
        pet.arena_post(con, ana.id, "ir", ra, t1)
    assert pet.view(con, ana.id, ana, now=t1 + 1)["pet"]["arena_board"]["night"]["escalated"] == 1  # o aviso conta quem escalou
    lineup = pet.view(con, ana.id, ana, now=t1 + 1)["pet"]["arena_board"]["night"]["lineup"]
    assert lineup["pick"]["pet"] == a and lineup["pick"]["status"] == "escalado" and lineup["pick"]["back_to"] == "praca"
    pet.act(con, bia.id, "escalar", str(rb), now=t1)
    with pytest.raises(ValueError, match="escalado"):  # a trilha volta depois das 20h
        pet.act(con, bia.id, "expedicao", f"trilha:{rb}", now=night["start"] - HOUR)
    with con:  # Caio põe o morador no posto da Arena, sem escalar
        pet.arena_post(con, caio.id, "ir", rc, t1)
    # Bia: o morador está no chefão pelo Berrante do rancho quando a Noite começa; Ana: dormindo
    with con:
        st = state_of(con, rb) | {"called": {"by": bia.id, "ranch": True, "slot": 1, "place": "praca", "at": t1, "until": night["start"] + HOUR}}
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), rb))
    pet.act(con, ana.id, "descansar", now=night["start"] - 60)
    assert pet.asleep(state_of(con, a), night["start"] - 30)
    go = night["start"] + 5
    pet.arena_round(con, go)
    sa, sb = state_of(con, a), state_of(con, rb)
    assert row_of(con, a)["place"] == "arena" and not pet.asleep(sa, go + 1) and sa["night"]["went"]
    assert sb.get("arena_post") and not sb.get("called") and sb["night"]["went"] and not sb["night"]["posted"]
    seen = pet.view(con, ana.id, ana, now=go + 1)["pet"]
    assert seen["arena_board"]["night"]["lineup"]["pick"]["status"] == "lutando"
    # a página segue quem luta pela conta: o ativo escalado e o ciclo de agora, não a moradora posta, parada na Noite
    # (09/12/2026, o dono: "arena acontecendo e eu não consigo ver a batalha")
    assert seen["arena_board"]["fighter"]["id"] == a and seen["arena_round"]["battle"] == state_of(con, a)["arena"]["battle"]
    assert ra not in {r["id"] for r, _, _ in pet.arena_people(con, go + 1)}
    # presa: ninguém tira
    for action, arg in (("ir", "praca"), ("descansar", None)):
        with pytest.raises(ValueError, match="até o fim"):
            pet.act(con, ana.id, action, arg, now=go + 60)
    with pytest.raises(ValueError, match="até o fim"):
        pet.act(con, bia.id, "arena_morador", f"voltar:{rb}", now=go + 60)
    with pytest.raises(ValueError, match="até o fim"):
        pet.swap(con, bia.id, rb, now=go + 60, cost=0)
    with pytest.raises(ValueError, match="já luta"):
        pet.act(con, bia.id, "ir", "arena", now=go + 60)
    # só os escalados lutam: o morador posto de Caio fica de fora; entrar na Arena durante a Noite é escalar
    here = {r["id"] for r, _, _ in pet.arena_people(con, go + 60)}
    assert a in here and rb in here and rc not in here
    pet.act(con, caio.id, "arena_morador", f"voltar:{rc}", now=go + 90)
    pet.act(con, caio.id, "ir", "arena", now=go + 120)
    assert state_of(con, c)["night"]["went"] and c in {r["id"] for r, _, _ in pet.arena_people(con, go + 150)}
    # o fim: cada um volta sozinho para onde estava
    end = night["end"] + 5
    pet.arena_round(con, end)
    sa, sb, sc = state_of(con, a), state_of(con, rb), state_of(con, c)
    assert row_of(con, a)["place"] == "praca" and sa["night"]["to"] == "praca"
    assert not sb.get("arena_post") and sb["night"]["to"] == "rancho" and any(r["id"] == rb for r in petranch.residents(con, bia.id))
    assert row_of(con, c)["place"] == "praca" and sc["night"]["to"] == "praca"  # Caio entrou na Arena da Praça durante a Noite: volta para lá
    assert pet.view(con, ana.id, ana, now=end + 1)["pet"]["arena_board"]["night"]["lineup"]["pick"]["status"] == "voltou"
    pet.act(con, ana.id, "ir", "arena", now=end + 60)  # depois da Noite, a Arena é a de sempre
    assert a in {r["id"] for r, _, _ in pet.arena_people(con, end + 90)}


def test_the_arena_night_lineup_by_token_and_the_floor_and_the_legendary_minimum(settings, monkeypatch):
    """Pelo token do escopo bichinho: escalar e ver a escala. O baú tem o piso da defesa de duas horas da conta (até o último
    do placar ganha de quem ficou defendendo) e, numa Noite abaixo do mínimo de pontos, o item sorteado sai com as chances
    normais (o lendário é só da Noite cheia)."""
    from cardline import petnoite
    monkeypatch.setattr(petnoite, "PRESENCE", 2)
    monkeypatch.setattr(petnoite, "LEGEND_MIN", 10 ** 9)
    con = db.connect(settings.db_path)
    night = saturday_night()
    t1 = night["start"] - 2 * HOUR
    people = crowd(con, "praca", ["Ana", "Bia"], t1)
    for u, pid in people:
        with con:
            st = state_of(con, pid) | WELL | {"xp": pet.xp_for(30), "stats": {s: 120 for s in pet.STATS}}
            con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), pid))
    (ana, a), (bia, b) = people
    day = datetime.fromtimestamp(night["start"], timezone(timedelta(hours=petnoite.TZ))).date()
    with con:  # Bia defende bem: 120 mil moedas por semana na defesa, 1.428 em duas horas
        con.execute("INSERT INTO pet_flow(day, user_id, res, src, gain, spend) VALUES (?, ?, 'moedas', 'defesa', 120000, 0)",
                    ((day - timedelta(days=2)).isoformat(), bia.id))
    token, _ = auth.new_token(con, ana.id, "Agente", "bichinho", 30)
    monkeypatch.setattr("cardline.server.time.time", lambda: t1)
    with TestClient(create_app(settings)) as client:
        h = {"Authorization": f"Bearer {token}"}
        assert client.post("/api/pet/act", json={"action": "escalar", "arg": str(a)}, headers=h).status_code < 400
        got = client.get("/api/pet", headers=h).json()["pet"]["arena_board"]["night"]["lineup"]
        assert got["pick"]["pet"] == a and got["pick"]["status"] == "escalado"
    pet.act(con, bia.id, "escalar", str(b), now=t1)
    t = night["start"] + 2
    for _ in range(3):
        t += pet.ROUND_EVERY + 30
        pet.arena_round(con, t)
    pet.close_cycles(con, night["end"] + pet.ROUND_EVERY + 60)
    later = night["end"] + petnoite.SETTLE + 60
    pet.arena_round(con, night["end"] + 5)
    for u, _ in people:
        pet.view(con, u.id, u, now=later)
    chests = {u.id: next(json.loads(r["data"]) for r in con.execute("SELECT data FROM pet_chests WHERE user_id = ? AND kind = 'liga'", (u.id,))
                         if "night" in json.loads(r["data"])) for u, _ in people}
    assert chests[bia.id]["coins"] >= petnoite.FLOOR * 120000 / 7 / 12 - 1
    drawn = [uid for uid, ch in chests.items() if ch["night"].get("drawn")]
    assert len(drawn) == 1 and not chests[drawn[0]]["night"]["legend"]
    src = con.execute("SELECT source FROM pet_gear WHERE id = ?", (chests[drawn[0]]["gear"][0],)).fetchone()["source"]
    assert src.startswith("noite:sorteio")


def test_the_sick_lineup_fights_the_night_at_full_health_and_keeps_his_own(settings, monkeypatch):
    """O escalado doente luta a Noite com a saúde cheia (09/12/2026, o dono: "Pode deixar eles Full antes de enviar e ao voltar
    volta como estavam?"): entra nos ciclos com 20 de saúde e a doença não tira força dele, mas a saúde guardada continua a
    dele, com o tempo. Fora da Noite, o doente continua fora dos ciclos."""
    from cardline import petarena, petgear, petnoite
    monkeypatch.setattr(petnoite, "PRESENCE", 2)
    con = db.connect(settings.db_path)
    night = saturday_night()
    t1 = night["start"] - HOUR
    (ana, a), (bia, b) = crowd(con, "praca", ["Ana", "Bia"], t1)
    with con:
        st = state_of(con, a) | {"health": 20.0}
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), a))
    for u, pid in ((ana, a), (bia, b)):
        pet.act(con, u.id, "escalar", str(pid), now=t1)
    t = night["start"] + 2
    pet.arena_round(con, t)
    assert a in {r["id"] for r, _, _ in pet.arena_people(con, t + 1)}
    sick = pet._open(row_of(con, a), t + 1)
    assert sick["health"] < pet.ROUND_MIN_HEALTH  # guardada, a de antes
    worn = petgear.worn(con, a)
    full, own = petarena.fighter(row_of(con, a), pet._arena_fit(sick, t + 1), worn, t + 1), petarena.fighter(row_of(con, a), sick, worn, t + 1)
    assert full["dmg"] > own["dmg"]  # na Noite, a doença não tira força
    for _ in range(3):
        t += pet.ROUND_EVERY + 30
        pet.arena_round(con, t)
    pet.close_cycles(con, t + pet.ROUND_EVERY + 60)
    assert petnoite.standing(con, {"start": night["start"], "end": t + 1})[ana.id]["ciclos"] >= 2
    assert pet._open(row_of(con, a), t + 1)["health"] < pet.ROUND_MIN_HEALTH  # nada de cura de graça
    after = night["end"] + 5
    pet.arena_round(con, after)
    pet.act(con, ana.id, "ir", "arena", now=after + 60)  # fora da Noite, o doente na Arena não luta, como sempre
    with con:
        st = state_of(con, a) | {"health": 20.0}
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), a))
    assert a not in {r["id"] for r, _, _ in pet.arena_people(con, after + 90)}
    assert pet._arena_fit(pet._open(row_of(con, a), after + 90), after + 90)["health"] < pet.ROUND_MIN_HEALTH


def _fall(con, boss: dict, at: float) -> None:
    """A queda, como a luta ao vivo grava (`petlive._close`): a vida zera na hora da queda, e a sessão dele acaba nela."""
    with con:
        con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, sync_v, done) VALUES (?, ?, 0, 100, ?, ?, 1, ?)"
                    " ON CONFLICT(slot) DO UPDATE SET hp = 0, done = excluded.done",
                    (boss["slot"], boss["place"], petdefense._iso(boss["start"]), petdefense._iso(boss["end"]), at))
        petsessions.end_fallen(con, at)


def test_the_horn_blows_again_as_soon_as_the_event_boss_falls(settings):
    """O chefão de evento que caiu não fecha mais a hora (10/12/2026, o dono: o jogo é ao vivo, e o prêmio já sai na queda):
    a sessão da trombeta acaba na queda, e outra trombeta toca na hora; o chefão da agenda que já caiu também deixa tocar,
    sem apagar o que ele lutou antes (a trombeta passa na frente dele só na hora dela)."""
    from cardline import petgear, petnoite
    con = db.connect(settings.db_path)
    now = quiet_time() + petdefense.BOSS_DELAY + petdefense.BOSS_STAY
    [(u, _)] = crowd(con, "praca", ["Ana"], now)
    with con:
        petgear.give(con, u.id, petnoite.HORN_KEY, 3, "teste")
    pet.act(con, u.id, "trombeta", now=now + 1)
    first = petdefense.boss_at(now + 60)
    _fall(con, first, now + 120)
    s = next(s for s in petsessions._events() if petsessions.event_slot(s) == first["slot"])
    assert s["end"] == pytest.approx(now + 120)  # a sessão acabou na queda
    assert petdefense.boss_at(now + 121) is None
    pet.act(con, u.id, "trombeta", now=now + 121)  # e outra toca na hora (antes: "Já tem um chefão de evento")
    assert petdefense.boss_at(now + 180)["slot"] != first["slot"]

    sched = now  # o chefão da agenda: enquanto está de pé, a trombeta não toca; caído, toca
    while petdefense.boss_at(sched) is None or petdefense.boss_at(sched).get("session"):
        sched += 600.0
    regular = petdefense.boss_at(sched + 1)
    with pytest.raises(pet.Limit, match="chefão de evento"):
        pet.act(con, u.id, "trombeta", now=sched + 1)
    _fall(con, regular, sched + 300)
    with con:
        con.execute("UPDATE pets SET place = ? WHERE user_id = ?", (regular["place"], u.id))
        con.execute("UPDATE pets SET state = json_set(state, '$.place', ?) WHERE user_id = ?", (regular["place"], u.id))
    pet.act(con, u.id, "trombeta", now=sched + 301)
    horn = petdefense.boss_at(sched + 400)
    assert horn["session"] and horn["slot"] != regular["slot"]
    assert petdefense.boss_at(sched + 200)["slot"] == regular["slot"]  # o que veio antes da trombeta segue sendo dele


def test_the_lair_calls_where_the_event_boss_already_fell(settings):
    """O covil e a Rainha não esperam a janela do chefão de evento que já caiu no lugar: chamam na hora, e o chamado é o
    chefão do lugar dali em diante (no mapa e na luta)."""
    con = db.connect(settings.db_path)
    t = quiet_time()
    while petdefense.boss_at(t) is None:
        t += 600.0
    ev = petdefense.boss_at(t)
    [(u, pid)] = crowd(con, ev["place"], ["Ana"], t)
    with con:
        st = state_of(con, pid)
        st["items"] = {k: 999 for k in pet.ITEMS}
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), pid))
    if ev["place"] not in petlair.bosses():
        pytest.skip("o chefão de evento deste trecho veio num lugar sem covil")
    with pytest.raises(pet.Limit, match="de evento"):
        petlair.summon(con, u, ev["place"], 1, t + 1)
    _fall(con, ev, t + 60)
    out = petlair.summon(con, u, ev["place"], 1, t + 61)
    called = petdefense.present(con, ev["place"], t + 62)
    assert out["tier"] == 1 and called["owner"] == u.id
    assert petdefense.on_map(con, t + 62)[ev["place"]]["called"]
    assert petlive.at(con, ev["place"], t + 62)["lair"]
    assert petdefense.present(con, ev["place"], t + 30)["slot"] == ev["slot"]  # antes da queda, o lugar era do de evento


def test_a_panel_reunion_brings_both_phases_with_its_power(settings):
    """A Reunião do painel traz as duas fases (11/12/2026, o dono): os três caem dentro da duração dela e a Rainha das Doze
    desce 15 min depois, no mesmo lugar, com a potência da sessão; ela segura o lugar e entra no painel; encerrar a sessão
    leva a Rainha embora também."""
    con = db.connect(settings.db_path)
    now = quiet_time()
    start = now + 3 * HOUR
    s = petsessions.create(con, boss_admin(con), "reuniao", "bosque", start, 90, 2.0, now, queen=True)
    rv = petreunion.at(start + 60)
    with con:
        for k, slot in enumerate(rv["slots"]):
            con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, done, sync_v) VALUES (?, 'bosque', 0, 100, '', '', ?, 1)",
                        (slot, start + 600 * (3 - k)))
        assert petreunion.descend(con, rv)
    q = petreunion.queen_row(con, rv)
    assert q["t0"] == start + 1800 + petreunion.PREP and json.loads(q["heads"]) == rv["trio"][::-1]
    queen = petdefense.called_at(con, "bosque", q["t0"] + 60)
    assert queen["queen"] and queen["reunion"] and queen["power"] == 2.0
    line = [x for x in petsessions.view(con, start + 60)["items"] if x["id"] == s["id"]][0]
    assert [b.get("queen", False) for b in line["bosses"]] == [False, False, False, True]
    with pytest.raises(petsessions.Invalid, match="Rainha"):  # a chamada avulsa do painel não desce em cima dela
        petsessions.create(con, boss_admin(con), "rainha", "bosque", q["t0"] + 60, None, 1.0, start + 60)
    petsessions.stop(con, s["id"], q["t0"] + 120)
    assert petreunion.queen_row(con, rv)["t1"] == q["t0"] + 120
    assert petdefense.called_at(con, "bosque", q["t0"] + 180) is None


def test_panel_reunion_with_queen_refuses_offering(settings):
    con = db.connect(settings.db_path)
    now = quiet_time()
    start = now + 3 * HOUR
    petsessions.create(con, boss_admin(con), "reuniao", "bosque", start, 90, 1.0, now, True)
    petsessions.refresh(con)
    assert petreunion.auto_queen(start)
    assert petreunion.offer_open(con, start - 60)[0] is None  # marcada: ela desce sozinha, sem oferenda


def test_panel_reunion_without_queen(settings):
    con = db.connect(settings.db_path)
    now = quiet_time()
    start = now + 3 * HOUR
    session = petsessions.create(con, boss_admin(con), "reuniao", "bosque", start, 90, 1.0, now)
    petsessions.refresh(con)
    rv = petreunion.spec(start)
    assert not session["queen"] and petreunion.tail(start) > 0  # sem a marca: como a terça, a Rainha só vem pela oferenda
    assert not petreunion.auto_queen(start)
    rv_open, why = petreunion.offer_open(con, start - 60)  # e a oferenda das doze relíquias vale na sessão do painel
    assert why is None and rv_open["rslot"] == rv["rslot"]
    with con:
        for slot in rv["slots"]:
            con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, done, sync_v) VALUES (?, 'bosque', 0, 100, '', '', ?, 1)", (slot, start + 600))
        assert not petreunion.descend(con, rv)
    assert petreunion.queen_row(con, rv) is None
    assert petreunion.finished(con, rv, start + 601)


def test_the_night_lineup_wakes_the_pet_takes_it_to_the_arena_and_waits_for_the_trip(tmp_path):
    """A ida da Noite da Arena é a ida sozinha de sempre (`pet.go_alone`, a mesma da Grande Ruptura): acorda, sai de onde
    estiver e guarda para onde voltar; quem está numa expedição fica, com o porquê, e a varredura tenta de novo."""
    from cardline import petnoite
    con = db.connect(tmp_path / "db.sqlite")
    night = petnoite.upcoming(1_800_000_000.0)
    start = night["start"]
    (ana, ana_pet), (bia, bia_pet) = crowd(con, "praca", ["Ana", "Bia"], start - 7200)
    for user, pid in ((ana, ana_pet), (bia, bia_pet)):
        with con:
            row = row_of(con, pid)
            st = pet._open(row, start - 3600)
            petnoite.escalate(con, row, st, pid, start - 3600)
            pet._save(con, row, st, start - 3600)
    with con:  # a Ana dorme na hora; a Bia está numa expedição
        con.execute("UPDATE pets SET state = json_set(state, '$.sleep_until', ?) WHERE id = ?", (start + 3600, ana_pet))
        con.execute("UPDATE pets SET state = json_set(state, '$.trip', json(?)) WHERE id = ?",
                    (json.dumps({"to": next(iter(pet.TRIPS)), "start": start - 60, "end": start + 600}), bia_pet))
    assert petnoite.drive(con, start + 5)
    ana_state = state_of(con, ana_pet)
    assert row_of(con, ana_pet)["place"] == pet.ARENA and not pet.asleep(ana_state, start + 6)
    assert ana_state[petnoite.MARK]["from"] == "praca" and ana_state[petnoite.MARK]["went"] == start + 5
    bia_state = state_of(con, bia_pet)
    assert row_of(con, bia_pet)["place"] == "praca"
    assert bia_state[petnoite.MARK]["why"] == "está numa expedição" and "went" not in bia_state[petnoite.MARK]
