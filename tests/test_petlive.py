"""A luta ao vivo (`petlive`, 05/12/2026): a Reunião dos Filhos e os chefões (o de evento, o chamado do covil e a Rainha)
viram uma luta só por lugar, a mesma para todo mundo, com as ações no segundo exato e o aviso por SSE."""
import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pet, petchest, petdefense, petgear, petlair, petlive, petreunion as R
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas  # cada conta entra com a própria sessão

T0 = 1_800_000_000.0
HOUR = 3600.0
L = petdefense.LEVEL_TIME
WELL = dict(food=90.0, energy=100.0, joy=90.0, spoil=80.0, respect=80.0)


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    """A memória da luta ao vivo (as versões e as reprises) é do processo: cada teste começa do zero."""
    monkeypatch.setattr(petlive, "_VER", {})
    monkeypatch.setattr(petlive, "_REPLAYS", type(petlive._REPLAYS)())


def state_of(con, pid) -> dict:
    return json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (pid,)).fetchone()[0])


def row_of(con, pid):
    return con.execute("SELECT * FROM pets WHERE id = ?", (pid,)).fetchone()


def patch_state(con, pid, **changes) -> None:
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state_of(con, pid) | changes), pid))


def crowd(con, place: str, names: list[tuple[str, bool]], now: float) -> list[tuple]:
    """Uma conta por nome (pública ou não), cada uma com um bichinho acordado no lugar."""
    out = []
    for name, public in names:
        u = auth.upsert_user(con, f"{name.lower()}@teste.dev", f"{name} Teste")
        auth.set_profile(con, u.id, public=public)
        pid = pet.hatch(con, u.id, None, f"Bicho de {name}", now=now)
        patch_state(con, pid, **WELL, place=place)
        with con:
            con.execute("UPDATE pets SET place = ? WHERE id = ?", (place, pid))
            petdefense.arrive(con, u.id, place, now)
        out.append((u, pid))
    return out


def before(rep: dict, keys: tuple, t: float, n: int | None = None) -> dict:
    """O que a reprise mostra antes do segundo `t` (das trilhas, as dos `n` primeiros: quem entrou depois tem a dele)."""
    out = {k: [e for e in rep.get(k, []) if e[0] < t - 1e-9] for k in keys}
    if "tracks" in rep and isinstance(rep["tracks"][0], list):
        out["tracks"] = [[k for k in tr if k[0] < t - 1e-9] for tr in rep["tracks"][:n]]
    return out


REU_KEYS = ("shots", "hits", "heals", "taunts", "tells", "fx", "downs", "ups", "dashes", "broods")
BOSS_KEYS = ("shots", "powers_log", "combos_log", "bites", "boss_log")


def test_the_reunion_is_one_fight_for_everyone_and_actions_land_on_their_second(settings, monkeypatch):
    """A Reunião ao vivo: as duas contas no lugar veem a mesma luta (a mesma ordem e a mesma reprise, com quem a conta não vê
    sem nome); a troca de foco no meio da rodada vale do segundo seguinte em diante, e o que já passou na rodada fica igual
    (a cena não pula); quem chega no meio entra no segundo dele e quem vai embora sai. Quando a rodada acaba, a luta com
    todas as ações vale uma vez só, mesmo com as duas contas andando."""
    con = db.connect(settings.db_path)
    start = R.next_start(T0)
    rv = R.spec(start)
    place = rv["place"]
    (ana, apid), (bia, bpid) = crowd(con, place, [("Ana", True), ("Bia", False)], start - HOUR)  # a Bia tem o perfil fechado
    me = R.brawler(row_of(con, apid), state_of(con, apid), petgear.worn(con, apid), start, place)
    monkeypatch.setattr(R, "HP_UNIT", (me["dmg"] + me["splash"] / me["every"]) * me["rate"] * 4000)  # ninguém cai nesta rodada
    # a luta ao vivo, sem o jeito de cada irmão (a identidade tem o teste dela): o fogo triplo do Dragão derrubava quem chega
    monkeypatch.setattr(petdefense, "MOMENTS", {})
    monkeypatch.setattr(petdefense, "BOSS_TUNE", {})
    t = start + 30
    va, vb = petdefense.view(con, ana, t)["defense"], petdefense.view(con, bia, t)["defense"]
    # uma luta só: a mesma rodada, a mesma ordem e a mesma reprise para as duas
    assert va["live"]["fight"] == vb["live"]["fight"] == f"reuniao:{rv['rslot']}"
    assert va["replay_since"] == vb["replay_since"] == start and va["round"] == L and va["replay_pace"] == 1.0
    assert [f["pet"] for f in va["team"]] == [f["pet"] for f in vb["team"]] == sorted([apid, bpid])
    assert va["replay"]["tracks"] == vb["replay"]["tracks"]
    # cada uma vê o seu como dela; a Ana não vê a Bia (perfil fechado): o bichinho dela luta sem nome, com o desenho
    mine = {f["pet"]: f for f in va["team"]}
    assert mine[apid]["mine"] and not mine[bpid]["mine"] and mine[bpid]["anon"] and mine[bpid]["name"] == "" and mine[bpid]["owner"] is None
    assert mine[bpid]["look"]["sprite"] and mine[bpid]["look"]["element"]
    assert not {f["pet"]: f for f in vb["team"]}[apid].get("anon")  # a Bia vê a Ana (perfil aberto)
    # a troca de foco no segundo 30: o passado da rodada fica igual, e o dano dela muda dali em diante
    ver = petlive.version(place)
    R.set_focus(con, ana.id, "golpe", t)
    assert petlive.version(place) > ver  # quem escuta a luta (SSE) busca de novo
    after = petdefense.view(con, ana, t + 1)["defense"]
    assert before(after["replay"], REU_KEYS, 30.0) == before(va["replay"], REU_KEYS, 30.0)
    assert after["replay"]["aims"] and after["replay"]["aims"][0][0] == pytest.approx(30.2)
    assert {f["pet"]: f for f in after["team"]}[apid]["bro"] == 2  # o Golpe
    # quem chega no meio (um bichinho de outra conta, que viaja para lá no segundo 50) entra no segundo dele
    cai = auth.upsert_user(con, "cai@teste.dev", "Cai Teste")
    auth.set_profile(con, cai.id, public=True)
    cpid = pet.hatch(con, cai.id, None, "Bicho do Cai", now=start - HOUR)
    patch_state(con, cpid, **WELL, stats=dict.fromkeys(pet.STATS, 60))  # forte o bastante para bater antes de cair (a luta que ele encontra muda com a defesa de antes)
    with con:
        pet._travel(con, row_of(con, cpid), state := state_of(con, cpid), place, start + 50)
        pet._save(con, row_of(con, cpid), state, start + 50)
    joined = petdefense.view(con, ana, start + 51)["defense"]
    new = {f["pet"]: f for f in joined["team"]}[cpid]
    assert new["join"] == pytest.approx(50.2) and joined["replay"]["joins"] == [[50.2, len(joined["team"]) - 1]]
    assert before(joined["replay"], REU_KEYS, 50.0, 2) == before(after["replay"], REU_KEYS, 50.0, 2)
    # e quem vai embora sai no segundo seguinte
    with con:
        pet._travel(con, row_of(con, cpid), state := state_of(con, cpid), "rancho", start + 70)
        pet._save(con, row_of(con, cpid), state, start + 70)
    gone = petdefense.view(con, ana, start + 71)["defense"]
    assert {f["pet"]: f for f in gone["team"]}[cpid]["leave"] == pytest.approx(70.2)
    # a rodada acaba: as duas contas andam, e a luta de todos vale uma vez só
    with con:
        for pid in (apid, bpid):
            petdefense.advance(con, row_of(con, pid), state_of(con, pid), start + L + 1)
        for pid in (apid, bpid):  # andar de novo não conta de novo
            petdefense.advance(con, row_of(con, pid), state_of(con, pid), start + L + 2)
    hits = {r["user_id"]: r["dmg"] for r in con.execute("SELECT user_id, SUM(dmg) dmg FROM pet_boss_hits GROUP BY user_id")}
    assert set(hits) == {ana.id, bia.id, cai.id} and all(v > 0 for v in hits.values())
    closed = con.execute("SELECT * FROM pet_live WHERE fight = ? AND idx = 0", (f"reuniao:{rv['rslot']}",)).fetchone()
    assert closed["closed"] and set(json.loads(closed["result"])["pets"]) == {str(apid), str(bpid), str(cpid)}
    replay = petlive._run(petlive.at(con, place, start + 1), closed)
    report = R.contributions(con, rv["rslot"], ana.id)
    assert sum(p["damage_share"] for p in report) == pytest.approx(1)
    # a parte de cada uma vem com o porquê (a participação, 21/12/2026), e o porquê soma a parte
    assert all(p["parts"] and sum(p["parts"].values()) == pytest.approx(p["share"]) for p in report)
    assert sum(p["taken"] for p in report) == pytest.approx(sum(p["taken"] for p in replay["pets"]), abs=.02)
    assert sum(p["healed"] for p in report) == pytest.approx(sum(p["healed"] for p in replay["pets"]), abs=.02)
    assert {p["name"] for p in report} == {"Bicho de Ana", "Bicho do Cai", None}
    # a vida de cada irmão é a do fim da luta, e o Golpe (o foco da Ana desde o segundo 30) perdeu mais que o Escudo
    life = [con.execute("SELECT hp FROM pet_bosses WHERE slot = ?", (s,)).fetchone()["hp"] for s in rv["slots"]]
    assert all(hp < R.HP for hp in life)
    # as duas estiveram na rodada: a presença de cada uma conta a hora do fim dela
    assert all(json.loads(con.execute("SELECT seen FROM pet_reunion WHERE rslot = ? AND user_id = ?", (rv["rslot"], u.id)).fetchone()["seen"])
               for u in (ana, bia))
    # o diário de cada bichinho ganha a linha da rodada (uma só)
    for pid, u in ((apid, ana), (bpid, bia)):
        log = json.loads(con.execute("SELECT state FROM pet_defense WHERE user_id = ? AND place = ?", (u.id, place)).fetchone()["state"])["log"]
        assert sum(1 for x in log if x.get("reunion")) == 1


def test_reunion_power_hits_nearby_brother_and_spares_distant_one(settings, monkeypatch):
    con = db.connect(settings.db_path)
    [(_, pid)] = crowd(con, "praca", [("Ana", True)], T0 - HOUR)
    fighter = R.brawler(row_of(con, pid), state_of(con, pid), petgear.worn(con, pid), T0, "praca")
    fighter.update(awake=True, reach=100.0, rate=5.0, every=1, gain=1.0, dex=1e9, echo=0.0, splash=100.0)
    monkeypatch.setattr(R, "HP_UNIT", 10000.0)
    monkeypatch.setattr(R, "FIELD", (40.0, 40.0))
    monkeypatch.setattr(R, "KITS", {role: kit | {"speed": 0.0} for role, kit in R.KITS.items()})
    bros = [dict(k=k, place=place, key=petdefense.BOSSES[place]["key"], element=None, role=role, hp=R.HP, alive=True)
            for k, (place, role) in enumerate((("pedreira", "escudo"), ("praca", "cura"), ("vulcao", "golpe")))]

    res = R.fight([fighter], [0], [False], bros, "estouro", length=.8, record=True)
    direct, nearby, distant = res["pets"][0]["dealt"]
    assert direct > 0 and nearby > 0 and distant == 0
    assert res["replay"]["bros"][1]["track"][-1][3] < R.HP
    assert {shot[2] for shot in res["replay"]["shots"]} == {0}  # o estouro sai uma vez, no irmão mirado

    fighter["every"] = 100
    res = R.fight([fighter], [0], [False], bros, "estouro", length=.8)
    direct, nearby, distant = res["pets"][0]["dealt"]
    assert direct > 0 and nearby == distant == 0


def test_reunion_report_in_chest_and_diary_with_old_damage_and_support(settings, monkeypatch):
    """O token vê o mesmo grupo nos dois painéis, inclusive quem participou sem dano e o que já existia antes."""
    con = db.connect(settings.db_path)
    rv = R.spec(R.next_start(T0))
    place = rv["place"]
    now = rv["end"] + petdefense.BOSS_SETTLE + 1
    monkeypatch.setattr("cardline.server.time.time", lambda: now)
    other = next(p for p in R.ROLE_OF if p != place)  # longe da Reunião: o fim dela não tem mais rodada para fechar
    (ana, apid), (bia, bpid) = crowd(con, other, [("Ana", True), ("Bia", False)], now - 60)
    with con:
        for slot in rv["slots"]:
            con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at) VALUES (?, ?, 20, 100, ?, ?)",
                        (slot, place, petdefense._iso(rv["start"]), petdefense._iso(rv["end"])))
            con.execute("INSERT INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos, paid) VALUES (?, ?, ?, 80, 2, 1)",
                        (slot, ana.id, apid))
        R.seen(con, rv, bia.id, rv["end"])
        for _ in range(2):
            R.record_combat(con, rv["rslot"], bia.id, {"pet": bpid, "taken": 75, "healed": 50, "support": 32, "combos": 1, "falls": 2})
        # Este baú e o relato vieram de uma versão que só registrava dano.
        petchest.reunion(con, ana.id, place, now - 1, {"rslot": rv["rslot"], "coins": 200})
        ref = f"reuniao-relato:{rv['rslot']}"
        pet._event(con, row_of(con, apid), "boss", "O relato da Reunião dos Filhos.", now - 1, ref=ref)
        petdefense.collect_boss(con, row_of(con, bpid), state_of(con, bpid), now)
        petdefense.collect_boss(con, row_of(con, bpid), state_of(con, bpid), now)
    assert con.execute("SELECT COUNT(*) FROM pet_events WHERE pet_id = ? AND ref = ?", (bpid, ref)).fetchone()[0] == 1
    assert con.execute("SELECT COUNT(*) FROM pet_chests WHERE user_id = ?", (bia.id,)).fetchone()[0] == 0
    token, _ = auth.new_token(con, ana.id, "Relato", "bichinho", 30)
    with TestClient(create_app(settings), headers={"Authorization": f"Bearer {token}"}) as client:
        page = client.get("/api/pet")
        assert page.status_code == 200
        diary = next(e["contributions"] for e in page.json()["diary"] if "contributions" in e)
        chest = client.post("/api/pet/chests/open", json={"place": place})
        assert chest.status_code == 200
        assert next(c for c in chest.json()["chests"] if c["kind"] == "reuniao")["contributions"] == diary
    assert diary == [
        {"name": "Bicho de Ana", "mine": True, "damage": 240, "damage_share": 1, "share": 1, "parts": None, "taken": None, "healed": None,
         "combos": 6, "falls": None},
        {"name": None, "mine": False, "damage": 0, "damage_share": 0, "share": 0, "parts": None, "taken": 150, "healed": 100, "support": 64,
         "combos": 2, "falls": 4},
    ]


def test_reunion_contribution_shows_the_part_and_why(settings):
    """A contribuição de cada conta na Reunião (21/12/2026): a parte no prêmio (`share`) e o porquê dela (`parts`: o dano, o que
    segurou e o que ajudou), somados das rodadas, na mesma escala. O registro de antes da participação fica sem o porquê."""
    con = db.connect(settings.db_path)
    rv = R.spec(R.next_start(T0))
    other = next(p for p in R.ROLE_OF if p != rv["place"])
    (ana, apid), (bia, bpid) = crowd(con, other, [("Ana", True), ("Bia", False)], rv["end"])
    with con:
        for slot in rv["slots"]:
            con.execute("INSERT INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos) VALUES (?, ?, ?, 30, 1)", (slot, ana.id, apid))
            con.execute("INSERT INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos) VALUES (?, ?, ?, 10, 0)", (slot, bia.id, bpid))
        R.seen(con, rv, ana.id, rv["end"])
        R.seen(con, rv, bia.id, rv["end"])
        for _ in range(2):  # duas rodadas: a Ana bate, a Bia segura
            R.record_combat(con, rv["rslot"], ana.id, {"pet": apid, "taken": 5, "healed": 0, "combos": 1, "falls": 0, "held": 1.0,
                                                       "parts": {"dano": 42.0, "segurou": 3.0, "ajudou": 0.0}})
            R.record_combat(con, rv["rslot"], bia.id, {"pet": bpid, "taken": 50, "healed": 0, "combos": 0, "falls": 0, "held": 40.0,
                                                       "parts": {"dano": 3.0, "segurou": 12.0, "ajudou": 0.0}})
    got = {c["mine"]: c for c in R.contributions(con, rv["rslot"], ana.id)}
    assert got[True]["share"] == pytest.approx(.75) and got[False]["share"] == pytest.approx(.25)
    assert sum(got[False]["parts"].values()) == pytest.approx(.25) and got[False]["parts"]["segurou"] == pytest.approx(.2)
    assert got[True]["parts"]["dano"] > got[True]["parts"]["segurou"] and got[False]["held"] == 80
    assert got[True]["damage_share"] == got[True]["share"]  # o nome antigo, para as automações de antes


def test_a_boss_fight_is_shared_and_each_account_still_counts_its_own_part(settings, monkeypatch):
    """O chefão de evento ao vivo na luta solta (07/12/2026): a sala é de todos (uma luta só, cada um andando pelo campo), e
    cada conta grava os pontos do bichinho dela (a conta côncava do evento, `free_points`, com a regra da multidão da sala);
    a vida do chefão cai a soma, uma vez por rodada. Quem chega no meio entra no segundo dele, sem mudar o que já passou, e a
    barra da página termina na mesma conta do fechamento."""
    con = db.connect(settings.db_path)
    boss = {"slot": 9, "place": "vulcao", "start": T0, "end": T0 + 3 * HOUR, **petdefense.BOSSES["vulcao"]}
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: boss if T0 <= ts < T0 + 3 * HOUR else None)
    people = crowd(con, "vulcao", [("Ana", True), ("Bia", True), ("Duda", False)], T0 - HOUR)
    (ana, apid), (bia, bpid), (duda, dpid) = people
    v = petdefense.view(con, ana, T0 + 20)["defense"]
    assert v["siege"] and v["live"]["fight"] == "chefao:9" and v["replay_since"] == T0 and v["replay"]["free"]
    assert [f["pet"] for f in v["team"]] == sorted(p for _, p in people) and len(v["replay"]["bros"]) == 1
    assert {f["pet"]: f for f in v["team"]}[dpid]["anon"]  # a Duda tem o perfil fechado
    # o momento do Dragão (o Fôlego de fogo) acontece dentro da luta: aos 12 s, e de 30 em 30
    assert v["replay"]["moments"] and v["replay"]["moments"][0][0] == pytest.approx(petdefense.MOMENT_FIRST)
    meter = v["boss_meter"]["steps"]
    assert meter and meter[-1][1] > 0
    # quem chega no meio entra no segundo dele, e o que já passou na rodada fica igual
    eva = auth.upsert_user(con, "eva@teste.dev", "Eva Teste")
    auth.set_profile(con, eva.id, public=True)
    epid = pet.hatch(con, eva.id, None, "Bicho da Eva", now=T0 - HOUR)
    patch_state(con, epid, **WELL)
    with con:
        pet._travel(con, row_of(con, epid), state := state_of(con, epid), "vulcao", T0 + 40)
        pet._save(con, row_of(con, epid), state, T0 + 40)
    w = petdefense.view(con, ana, T0 + 41)["defense"]
    assert {f["pet"]: f for f in w["team"]}[epid]["join"] == pytest.approx(40.2) and w["replay"]["joins"] == [[40.2, 3]]
    keys = ("shots", "hits", "fx", "downs", "ups", "dashes", "moments")
    assert before(w["replay"], keys, 40.0, 3) == before(v["replay"], keys, 40.0, 3)
    expected = w["boss_meter"]["steps"][-1][1]  # o que a barra mostra no fim da rodada
    # a rodada acaba: cada conta anda (em qualquer ordem), e a conta de todos sai uma vez
    with con:
        for pid in (dpid, apid, bpid, epid, apid):
            petdefense.advance(con, row_of(con, pid), state_of(con, pid), T0 + L + 1)
    life = petdefense.boss_life(con, boss)
    hits = dict(con.execute("SELECT user_id, dmg FROM pet_boss_hits WHERE slot = 9").fetchall())
    assert set(hits) == {ana.id, bia.id, duda.id, eva.id} and all(v_ > 0 for v_ in hits.values())
    assert life["hp"] == pytest.approx(petdefense.event_hp("vulcao") - sum(hits.values()))  # a vida do Dragão (`EVENT_HP_K`)
    assert petdefense.event_hp("vulcao") - life["hp"] == pytest.approx(expected, rel=1e-4)  # a barra da página bateu com o fechamento
    # a parte de cada um: os pontos do bichinho dele, pela conta côncava, com a regra da multidão da sala do começo (três), e
    # repartidos pela participação (o dano, o que segurou e o que ajudou: `petlive.participation`, 21/12/2026)
    result = json.loads(con.execute("SELECT result FROM pet_live WHERE fight = 'chefao:9' AND idx = 0").fetchone()["result"])
    assert hits[ana.id] == pytest.approx(result["points"][str(ana.id)], rel=1e-4)  # o resultado guarda quatro casas
    net = _net(con)
    want = _by_participation(result, lambda d: petdefense.free_points(d * net) * petdefense.crowd_k(3))
    assert result["points"][str(ana.id)] == pytest.approx(want[ana.id], rel=1e-3)


def _held(a: dict, res: dict) -> dict:
    out: dict = {}
    for p, r in zip(a["pets"], res["pets"]):
        out[p["user"]] = out.get(p["user"], 0.0) + sum(r["held"])
    return out


def _aid(a: dict, res: dict) -> dict:
    out: dict = {}
    for p, r in zip(a["pets"], res["pets"]):
        out[p["user"]] = out.get(p["user"], 0.0) + r.get("support", 0.0)
    return out


def _by_participation(result: dict, points) -> dict:
    """A parte de cada conta numa rodada guardada: `points` do dano dela (a conta do contexto), repartido pela participação."""
    own, held, aid = {}, {}, {}
    for p in result["pets"].values():
        u = p["user"]
        own[u] = own.get(u, 0.0) + sum(p["dealt"])
        held[u] = held.get(u, 0.0) + p.get("held", 0.0)
        aid[u] = aid.get(u, 0.0) + p.get("support", 0.0)
    return {u: sum(v.values()) for u, v in petlive.participation({u: points(d) for u, d in own.items()}, held, aid).items()}


def _net(con) -> float:
    """A cura do chefão na rodada 0 do teste (o `net` da luta), refeita pela mesma luta guardada."""
    F = petlive.at(con, "vulcao", T0 + 1)
    row = con.execute("SELECT * FROM pet_live WHERE fight = 'chefao:9' AND idx = 0").fetchone()
    return petlive._run(dict(F, boss=F["boss"]), row)["net"][0]


def test_everyone_in_the_round_where_the_boss_falls_gets_their_part(settings, monkeypatch):
    """A rodada da queda é de todos (05/12/2026, achado na produção: o chamado do covil caiu numa rodada com três contas, e
    só a primeira da lista ficou com a parte, porque as outras gravavam na mesma hora da queda). Quem lutou nela leva a
    parte dele, e a vida e a hora da queda não mudam por isso."""
    con = db.connect(settings.db_path)
    boss = {"slot": 12, "place": "vulcao", "start": T0, "end": T0 + 3 * HOUR, **petdefense.BOSSES["vulcao"]}
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: boss if T0 <= ts < T0 + 3 * HOUR else None)
    people = crowd(con, "vulcao", [("Ana", True), ("Bia", True), ("Cid", True)], T0 - HOUR)
    with con:  # quase caindo: a primeira conta da rodada já derruba
        con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, sync_v) VALUES (12, 'vulcao', 1e-9, ?, ?, ?, 1)",
                    (petdefense.BOSS_HP, petdefense._iso(T0), petdefense._iso(T0 + 3 * HOUR)))
    with con:
        petdefense.advance(con, row_of(con, people[0][1]), state_of(con, people[0][1]), T0 + L + 1)
    life = petdefense.boss_life(con, boss)
    assert life["hp"] == 0 and life["done"] == pytest.approx(T0 + L - 1e-3)
    hits = dict(con.execute("SELECT user_id, dmg FROM pet_boss_hits WHERE slot = 12").fetchall())
    assert set(hits) == {u.id for u, _ in people} and all(v > 0 for v in hits.values())


def test_the_live_fight_starts_now_when_the_old_model_already_hit_it(settings, monkeypatch):
    """A virada: o chefão que já tinha dano gravado no modelo de antes começa ao vivo na rodada de agora, sem refazer as
    rodadas que as contas já contaram; um chefão novo começa do começo."""
    con = db.connect(settings.db_path)
    boss = {"slot": 11, "place": "vulcao", "start": T0, "end": T0 + 3 * HOUR, **petdefense.BOSSES["vulcao"]}
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: boss if T0 <= ts < T0 + 3 * HOUR else None)
    [(ana, apid)] = crowd(con, "vulcao", [("Ana", True)], T0 - HOUR)
    with con:
        con.execute("INSERT INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos) VALUES (11, ?, ?, 1.0, 1)", (ana.id, apid))  # o modelo de antes
    F = petlive.at(con, "vulcao", T0 + 10 * L + 5)
    with con:
        row = petlive.ensure(con, F, T0 + 10 * L + 5)
    assert row["idx"] == 10
    assert con.execute("SELECT MIN(idx) FROM pet_live").fetchone()[0] == 10
    with con:  # a conta que estava atrás só anda: as rodadas de antes da virada não contam de novo
        petdefense.advance(con, row_of(con, apid), state_of(con, apid), T0 + 11 * L + 1)
    assert con.execute("SELECT COUNT(*) FROM pet_live WHERE closed IS NOT NULL").fetchone()[0] == 1


def test_the_live_fight_stream_tells_the_page_when_the_fight_changes(settings, monkeypatch):
    """O SSE (`GET /api/pet/ao-vivo`): na conexão, o lugar e a versão; a cada ação ao vivo, a versão nova. A página busca a
    luta de novo quando ela muda."""
    monkeypatch.setattr("cardline.server.LIVE_STREAM", .6)
    monkeypatch.setattr("cardline.server.LIVE_TICK", .05)
    con = db.connect(settings.db_path)
    ana = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    pid = pet.hatch(con, ana.id, None, "Gota", now=T0)
    with con:
        con.execute("UPDATE pets SET place = 'vulcao' WHERE id = ?", (pid,))
    petlive.bump("vulcao")
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, ana.id))
        with client.stream("GET", "/api/pet/ao-vivo") as r:
            assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
            assert r.headers["cache-control"] == "no-store"  # nunca num cache: o Cloudflare está na frente
            text = "".join(r.iter_text())
    assert "event: luta" in text and '"place": "vulcao"' in text and '"ver": 1' in text


def test_the_live_rounds_migrate(settings):
    """O esquema 82: as rodadas da luta ao vivo (`pet_live`)."""
    path = settings.db_path
    path.parent.mkdir(parents=True, exist_ok=True)
    old = sqlite3.connect(path)
    old.execute("PRAGMA user_version = 81")
    old.close()
    con = db.connect(path)
    cols = {r[1] for r in con.execute("PRAGMA table_info(pet_live)")}
    assert {"fight", "idx", "place", "t0", "length", "room", "inputs", "closed", "result"} <= cols


def test_the_arena_cycle_is_live_who_arrives_joins_on_the_second_and_the_score_comes_at_the_end(settings, monkeypatch):
    """A Arena ao vivo (05/12/2026): o ciclo abre com a luta, e quem chega no meio (de uma conta que todos veem) entra
    `ARENA_LEAD` segundos à frente, sem mudar o que já passou; quem vai embora sai. Quem não é visto espera o próximo ciclo,
    e quem chega com a areia quase fechando também. O placar, o aprendizado e o boletim saem quando o ciclo acaba, com quem
    entrou no meio."""
    con = db.connect(settings.db_path)
    people = []
    for name, public in (("Ana", True), ("Bia", True), ("Cid", True), ("Duda", False), ("Eva", True)):
        u = auth.upsert_user(con, f"{name.lower()}@teste.dev", f"{name} Teste")
        auth.set_profile(con, u.id, public=public)
        pid = pet.hatch(con, u.id, None, f"Bicho de {name}", now=T0 - HOUR)
        patch_state(con, pid, **WELL, xp=pet.xp_for(30), stats={s: 120 for s in pet.STATS})
        people.append((u, pid))
    (ana, apid), (bia, bpid), (cid, cpid), (duda, dpid), (eva, epid) = people
    pet.act(con, ana.id, "ir", "arena", now=T0)
    bid = pet.act(con, bia.id, "ir", "arena", now=T0)["round"]
    first = pet.battle_json(con, bid, ana)
    assert first["live"] and not first["scores"] and len(first["fighters"]) == 2
    # o Cid chega no segundo 40: entra no 42, e o que já passou fica igual
    ver = petlive.version("arena")
    pet.act(con, cid.id, "ir", "arena", now=T0 + 40)
    assert petlive.version("arena") > ver  # quem olha a Arena busca o ciclo de novo
    joined = pet.battle_json(con, bid, cid)  # ele também vê o ciclo
    R0, R1 = first["replay"], joined["replay"]
    assert [f["name"] for f in joined["fighters"]] == ["Bicho de Ana", "Bicho de Bia", "Bicho de Cid"]
    assert R1["joins"] == [[pytest.approx(42.0), 2]]
    keys = ("shots", "powers", "combos", "fx", "downs", "ups", "breaks", "stances")
    assert before(R1, keys, 42.0, 2) == before(R0, keys, 42.0, 2)
    assert state_of(con, cpid)["arena"]["battle"] == bid
    # a Duda (perfil fechado) não entra: ninguém a vê; espera o próximo ciclo
    pet.act(con, duda.id, "ir", "arena", now=T0 + 50)
    assert len(pet.battle_json(con, bid, ana)["fighters"]) == 3
    # a Bia vai embora no segundo 100: sai no 102
    pet.act(con, bia.id, "ir", "rancho", now=T0 + 100)
    left = pet.battle_json(con, bid, ana)["replay"]["leaves"]
    assert left and left[0][1] == 1 and left[0][0] == pytest.approx(102.2)
    # a Eva chega com a areia quase fechando: espera o próximo ciclo
    pet.act(con, eva.id, "ir", "arena", now=T0 + pet.ROUND_FIGHT - 1)
    assert len(pet.battle_json(con, bid, ana)["fighters"]) == 3
    # o ciclo acaba: o placar sai com os três (a Bia lutou até sair), e o boletim de cada um conta o ciclo
    assert pet.close_cycles(con, T0 + pet.ROUND_EVERY) == [bid]
    done = pet.battle_json(con, bid, ana)
    assert set(done["scores"]) == {str(ana.id), str(bia.id), str(cid.id)} and not json.loads(
        con.execute("SELECT log FROM pet_battles WHERE id = ?", (bid,)).fetchone()["log"]).get("open")
    for pid in (apid, cpid):
        assert state_of(con, pid)["arena"]["battle"] == bid
    assert pet.close_cycles(con, T0 + 2 * pet.ROUND_EVERY) == []  # fecha uma vez só


def at_grade(monkeypatch, dps: float = 1e9) -> None:
    """O chefão do covil na escala 1 (`lair_ref`: a carapaça e o golpe do chefão de evento) contra os bichinhos de verdade do
    teste. `dps` é o dano por segundo que derruba a vida do grau em `petlair.ROUNDS` rodadas: alto, a vida do chamado não
    acaba na rodada."""
    monkeypatch.setattr(R, "lair_ref", lambda level: {"level": level, "scale": 1.0, "dps": dps})


def sized(con, people: list[tuple]) -> None:
    """Os bichinhos do teste com as forças do nivelado do evento (`petdefense.EVENT_STATS`, iguais): no covil eles entram de
    verdade, e o recém-nascido não acerta o chefão do grau."""
    for _, pid in people:
        st = state_of(con, pid)
        patch_state(con, pid, stats={k: petdefense.EVENT_STATS / len(st["stats"]) for k in st["stats"]})


def test_the_lair_boss_loses_the_sum_of_each_part_once_even_among_friends(settings, monkeypatch):
    """O covil na luta de todos (05/12/2026, o dono: "se ele tem 500 de vida, o meu personagem bateu 350, outro 50 e outro
    100, ele foi derrotado"): a vida do chamado cai a soma do que cada bichinho tirou, uma vez só, mesmo com três contas que
    se veem (antes, cada uma tirava o time dela inteiro, e o dano de quem se via contava três vezes). Cada conta fica com a
    parte dela, e a barra da página termina na mesma conta."""
    con = db.connect(settings.db_path)
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)
    at_grade(monkeypatch, 1e4)
    people = crowd(con, "praca", [("Ana", True), ("Bia", True), ("Cid", True)], T0 - HOUR)  # perfis abertos: todas se veem
    sized(con, people)
    with con:
        con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, owner, tier, t0, t1) VALUES (-7, 'praca', 1e6, 1e6, ?, ?, ?, 1, ?, ?)",
                    (petdefense._iso(T0), petdefense._iso(T0 + HOUR), people[0][0].id, T0, T0 + HOUR))
    v = petdefense.view(con, people[0][0], T0 + 50)["defense"]
    assert v["live"]["fight"] == "chefao:-7" and len(v["team"]) == 3
    with con:
        petdefense.advance(con, row_of(con, people[0][1]), state_of(con, people[0][1]), T0 + L + 1)
    hits = dict(con.execute("SELECT user_id, dmg FROM pet_boss_hits WHERE slot = -7").fetchall())
    assert set(hits) == {u.id for u, _ in people} and all(v_ > 0 for v_ in hits.values())
    left = con.execute("SELECT hp FROM pet_bosses WHERE slot = -7").fetchone()["hp"]
    assert 1e6 - left == pytest.approx(sum(hits.values()), rel=1e-9)  # a soma das partes, uma vez
    assert 1e6 - left == pytest.approx(v["boss_meter"]["steps"][-1][1], rel=1e-6)  # o que a barra mostrou
    for u, pid in people:  # a prévia de cada conta é a parte dela
        assert petdefense.forecast(con, row_of(con, pid), state_of(con, pid), T0 + L + 1) > 0


def test_command_is_shared_across_rounds_and_only_its_owner_can_change_it(settings, monkeypatch):
    con = db.connect(settings.db_path)
    start = R.next_start(T0)
    rv = R.spec(start)
    place = rv["place"]
    (ana, _), (bia, _) = crowd(con, place, [("Ana", True), ("Bia", True)], start - HOUR)
    monkeypatch.setattr(R, "HP_UNIT", 1e10)
    with con:
        petgear.give(con, ana.id, petlive.COMMAND_ITEM, 1)
        petgear.give(con, bia.id, petlive.COMMAND_ITEM, 1)
    t = start + 30
    F = petlive.at(con, place, t)
    petlive.set_command(con, ana.id, "cura", t)
    assert not petgear.mats(con, ana.id).get(petlive.COMMAND_ITEM)
    with pytest.raises(ValueError, match="já tem um alvo"):
        petlive.set_command(con, bia.id, "golpe", t)
    assert petgear.mats(con, bia.id)[petlive.COMMAND_ITEM] == 1
    assert petlive.scene(con, F, t)["command"] is None
    scene = petlive.scene(con, F, start + L + 2)
    assert scene["command"] == {"role": "cura", "by": ana.id}
    assert scene["aims"] == [R.ORDER.index("cura")] * 2

    # Se o alvo marcado cai, a ordem desaparece do fim da rodada e não volta na próxima.
    a = scene["args"]
    bros = [b | {"hp": 1e-12} if b["role"] == "cura" else b for b in a["bros"]]
    res = R.fight(a["pets"], a["aim"], a["auto"], bros, "queda do alvo", command=a["command"])
    assert next(b for b in res["bros"] if b["role"] == "cura")["down"] is not None
    assert res["command"] is None

    petlive.set_command(con, ana.id, "golpe", start + L + 5)
    assert petlive.scene(con, F, start + L + 7)["command"]["role"] == "golpe"
    petlive.set_command(con, ana.id, "auto", start + L + 8)
    assert petlive.scene(con, F, start + L + 10)["command"] is None
    assert R.focus_of(con, rv["rslot"], ana.id) == "auto"


def test_the_event_boss_alone_in_the_free_fight_keeps_its_moment_phase_and_the_whole_kit(settings):
    """O chefão de evento sozinho na luta solta (`petreunion.fight` com `event`, 07/12/2026): o momento dele vale dentro da
    luta (a Casca de pedra do Golem segura o golpe e o poder enquanto dura, e o combo passa), a fase mais baixa vira fúria
    (ele bate mais forte) e o kit inteiro da arena entra (o Duplo bate de novo)."""
    from cardline import petgear, petreunion as R
    con = db.connect(settings.db_path)
    team = crowd(con, "pedreira", [("Ana", True), ("Bia", True), ("Cid", True)], T0 - HOUR)
    pets = [R.brawler(row_of(con, pid), state_of(con, pid), petgear.worn(con, pid), T0, "pedreira") | {"awake": True} for _, pid in team]
    spec = petdefense.BOSSES["pedreira"]
    bros = [{"k": 0, "place": "pedreira", "key": spec["key"], "element": spec.get("element"), "role": R.ROLE_OF["pedreira"], "hp": 1.0,
             "hp_max": 1.0, "alive": True}]

    def run(phase=1, pets_=pets, **kw):
        return R.fight(pets_, [0] * len(pets_), [True] * len(pets_), bros, "teste", 1.0, record=True,
                       event=R.solo_event("pedreira", {"keys": []}, phase, False), **kw)

    res = run()
    moments = res["replay"]["moments"]
    assert moments and moments[0][0] == pytest.approx(petdefense.MOMENT_FIRST)
    for start, end, _, _ in moments:  # na casca, nenhum golpe nem poder entra com dano
        assert not [s for s in res["replay"]["shots"] if s[2] == 0 and s[3] in (0, 1, 2) and s[4] > 0 and start + .2 < s[0] < end - .2]
    # na fase 3 ele está duas vezes furioso: bate mais forte
    assert sum(p["taken"] for p in run(3)["pets"]) > sum(p["taken"] for p in res["pets"])
    # o kit inteiro: com o Duplo, o mesmo bichinho tira mais
    doubled = [dict(p, double=.5) for p in pets]
    assert sum(sum(p["dealt"]) for p in run(pets_=doubled)["pets"]) > sum(sum(p["dealt"]) for p in res["pets"])
    assert all(k in pets[0] for k in ("echo", "bleed", "double", "disrupt"))


def test_every_event_boss_but_the_brood_and_the_dark_has_its_moment_in_the_free_fight(settings):
    """O momento na luta solta (07/12/2026): todo chefão de evento tem o dele, menos a Gosmatriz e a Sombra, em que o momento
    é o golpe da lore (a ninhada, o escuro). O Devorador, que também some, tem a Fome. E o ataque do momento não sai de novo
    no segundo em que ele acaba."""
    from cardline import petgear, petreunion as R
    con = db.connect(settings.db_path)
    team = crowd(con, "abismo", [("Ana", True), ("Bia", True)], T0 - HOUR)
    pets = [R.brawler(row_of(con, pid), state_of(con, pid), petgear.worn(con, pid), T0, "abismo") | {"awake": True} for _, pid in team]
    for place, spec in petdefense.BOSSES.items():
        if place not in R.ROLE_OF:
            continue
        bros = [{"k": 0, "place": place, "key": spec["key"], "element": spec.get("element"), "role": R.ROLE_OF[place], "hp": 1.0, "hp_max": 1.0, "alive": True}]
        res = R.fight(pets, [0, 0], [True, True], bros, "momento", 1.0, record=True, event=R.solo_event(place, {"keys": []}, 1, False))
        moments = res["replay"]["moments"]
        assert bool(moments) == (spec["key"] not in R.LORE_MOMENT), spec["key"]
        strike = (petdefense.MOMENTS.get(spec["key"]) or {}).get("strike")
        if moments and strike:  # nenhum efeito do ataque sai no segundo do fim
            ends = {round(m[1], 1) for m in moments}
            assert not [f for f in res["replay"]["fx"] if f[2] == strike["kind"] and round(f[0], 1) in ends and f[0] not in {m[0] for m in moments}
                        and abs(f[3] - f[0] - strike["secs"]) < .05]  # o do momento (o golpe da lore tem outra duração)


def test_the_lair_call_fights_free_with_each_pet_real_strength_against_the_grade(settings, monkeypatch):
    """O chamado do covil na luta solta (07/12/2026): a rodada abre com os bichinhos andando (a luta do chefão de evento), cada
    um de verdade, na escala do muro (o perfil "covil" do lutador, o pacote 3 do motor único, 14/12/2026: até então, nivelado
    com a força dele contra uma régua), e a vida cai a soma das partes, uma vez, na conta do grau (`ROUNDS` rodadas do dano
    por segundo do grau). A Rainha das Doze (o grau 0) não é o covil: tem a régua dela."""
    con = db.connect(settings.db_path)
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)
    at_grade(monkeypatch, 1e3)
    people = crowd(con, "vulcao", [("Ana", True), ("Bia", True)], T0 - HOUR)
    sized(con, people)
    with con:
        con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, owner, tier, t0, t1) VALUES (-8, 'vulcao', 1e9, 1e9, ?, ?, ?, 3, ?, ?)",
                    (petdefense._iso(T0), petdefense._iso(T0 + HOUR), people[0][0].id, T0, T0 + HOUR))
    F = petlive.at(con, "vulcao", T0 + 1)
    assert F["kind"] == "chefao" and F["lair"]
    v = petdefense.view(con, people[0][0], T0 + 50)["defense"]
    assert v["replay"]["free"] and v["replay"]["moments"] is not None
    room = json.loads(con.execute("SELECT room FROM pet_live WHERE fight = 'chefao:-8' AND idx = 0").fetchone()["room"])
    assert all("force" not in p for p in room["pets"]) and room["event"]["ref"]["scale"] == 1.0
    for u, pid in people:  # de verdade, na escala do muro: a ficha do perfil do covil, não a nivelada
        real = R.brawler(row_of(con, pid), state_of(con, pid), petgear.worn(con, pid), T0, "vulcao", level=False, profile="covil")
        mine = next(p for p in room["pets"] if p["pet"] == pid)
        assert mine["hp_max"] == real["hp_max"] and mine["dmg"] == pytest.approx(real["dmg"], rel=1e-6)
    with con:
        petdefense.advance(con, row_of(con, people[0][1]), state_of(con, people[0][1]), T0 + L + 1)
    row = con.execute("SELECT * FROM pet_live WHERE fight = 'chefao:-8' AND idx = 0").fetchone()
    res = petlive._run(F, row)
    a = petlive._args(F, row)
    dealt = {u.id: sum(sum(r["dealt"]) for p, r in zip(a["pets"], res["pets"]) if p["user"] == u.id) for u, _ in people}
    k = 1e9 / (petlair.ROUNDS * L * 1e3)  # a vida do grau é `ROUNDS` rodadas do nivelado na régua
    hits = dict(con.execute("SELECT user_id, dmg FROM pet_boss_hits WHERE slot = -8").fetchall())
    want = {u: sum(v.values()) for u, v in petlive.participation(  # repartido pela participação (21/12/2026)
        {u.id: dealt[u.id] * res["net"][0] * k for u, _ in people}, _held(a, res), _aid(a, res)).items()}
    assert sum(hits.values()) == pytest.approx(sum(dealt.values()) * res["net"][0] * k, rel=1e-6)  # a vida cai o mesmo
    for u, _ in people:
        assert hits[u.id] == pytest.approx(want[u.id], rel=1e-6)
    left = con.execute("SELECT hp FROM pet_bosses WHERE slot = -8").fetchone()["hp"]
    assert 1e9 - left == pytest.approx(sum(hits.values()), rel=1e-9)

    # a força de verdade conta: com o dobro do dano, o mesmo bichinho tira bem mais (o chefão é o mesmo, o grau também)
    pets = [dict(p, dmg=2 * p["dmg"], splash=2 * p["splash"]) for p in a["pets"]]
    strong = R.fight(pets, a["aim"], a["auto"], a["bros"], "força", 1.0, L, event=a["event"])
    weak = R.fight(a["pets"], a["aim"], a["auto"], a["bros"], "força", 1.0, L, event=a["event"])
    assert sum(sum(p["dealt"]) for p in strong["pets"]) > 1.5 * sum(sum(p["dealt"]) for p in weak["pets"])
    # e a vida de verdade conta: o golpe do grau tem o tamanho dele (`mid`), e com dez vezes a vida o bichinho cai menos vezes
    grade = dict(a["event"], ref=dict(a["event"]["ref"], mid=max(p["hp_max"] for p in a["pets"])))
    sturdy = [dict(p, hp_max=10 * p["hp_max"]) for p in a["pets"]]
    falls = lambda ps: sum(p["falls"] for p in R.fight(ps, a["aim"], a["auto"], a["bros"], "força", 1.0, L, event=grade)["pets"])  # noqa: E731
    assert falls(sturdy) < falls(a["pets"])

    # a Rainha das Doze (o grau 0) não é o covil: luta solta, com a régua dela
    with con:
        con.execute("UPDATE pet_bosses SET tier = 0, phase_n = 1, phase_at = ? WHERE slot = -8", (T0,))
    Q = petlive.at(con, "vulcao", T0 + 1)
    assert Q["queen"] and not Q["lair"]


def test_the_lair_boss_grows_with_the_grade_and_keeps_its_way(settings):
    """O covil pelo grau (o pacote 3 do motor único, 14/12/2026): quem cresce com o grau é o chefão, como no Mythic+
    (`lair_ref`: a carapaça, o golpe e a vida vezes a escala do grau). O mesmo bichinho tira menos e cai mais no grau acima; e
    o bichinho tantas vezes mais forte no grau tantas vezes maior luta a mesma luta (o jeito do chefão não muda de grau em
    grau: a carapaça do Golem segura o golpe de quem chega na beira como segura o do evento)."""
    con = db.connect(settings.db_path)
    [(_, pid)] = people = crowd(con, "pedreira", [("Ana", True)], T0 - HOUR)
    sized(con, people)
    me = R.brawler(row_of(con, pid), state_of(con, pid), petgear.worn(con, pid), T0, "pedreira", level=False, profile="covil")
    me |= {"awake": True, "auto_k": 0}
    spec = petdefense.BOSSES["pedreira"]
    bros = [{"k": 0, "slot": 0, "place": "pedreira", "key": spec["key"], "label": spec["label"], "element": spec.get("element"),
             "role": R.ROLE_OF["pedreira"], "hp": 1.0, "hp_max": 1.0, "alive": True, "power": 1.0}]

    def fight(p: dict, scale: float) -> dict:
        ev = R.solo_event("pedreira", {"keys": []}, 1, False, {"level": 600, "scale": scale, "mid": 2 * me["hp_max"] * scale, "dps": 1.0})
        return R.fight([dict(p)], [0], [True], [dict(b) for b in bros], "grau", 1.0, L, event=ev)["pets"][0]

    here, above = fight(me, 1.0), fight(me, 4.0)
    assert sum(above["dealt"]) < sum(here["dealt"]) and above["falls"] > here["falls"]
    k = 1e6  # o mesmo bichinho um milhão de vezes mais forte, no grau um milhão de vezes maior
    big = fight(dict(me, dmg=k * me["dmg"], splash=k * me["splash"], hp_max=k * me["hp_max"]), k)
    assert big["falls"] == here["falls"] and sum(big["dealt"]) == pytest.approx(k * sum(here["dealt"]), rel=1e-6)



def test_the_queen_fights_free_in_the_form_of_her_phase_immune_to_its_element_and_changes_head_on_each_third(settings, monkeypatch):
    """A Rainha das Doze na luta solta (07/12/2026): ela luta na forma da fase dela (o papel, o golpe e a defesa do chefão que
    ela veste), e nos primeiros 20 minutos da fase o combo com o elemento da forma não pega. Quando a vida cruza um terço, a
    rodada seguinte abre com a outra cabeça. Desde 08/12/2026 (a opção A), os bichinhos lutam de verdade (sem a régua do
    nível dela), o golpe dela tem o tamanho dela (`QUEEN_MID`) e cada conta tira pela conta côncava, somada."""
    con = db.connect(settings.db_path)
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)
    at_grade(monkeypatch, 1e3)
    people = crowd(con, "vulcao", [("Ana", True), ("Bia", True), ("Cid", True)], T0 - HOUR)
    with con:
        con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, owner, tier, t0, t1, phase_n, phase_at)"
                    " VALUES (-9, 'vulcao', 1e3, 1e3, ?, ?, ?, 0, ?, ?, 1, ?)",
                    (petdefense._iso(T0), petdefense._iso(T0 + 3 * HOUR), people[0][0].id, T0, T0 + 3 * HOUR, T0))
    F = petlive.at(con, "vulcao", T0 + 1)
    assert F["queen"] and not F["lair"]
    v = petdefense.view(con, people[0][0], T0 + 50)["defense"]
    assert v["replay"]["free"]
    room = json.loads(con.execute("SELECT room FROM pet_live WHERE fight = 'chefao:-9' AND idx = 0").fetchone()["room"])
    home = petdefense.queen_form(-9, 1)
    form = petdefense.BOSSES[home]
    assert room["bros"][0]["key"] == form["key"] and room["bros"][0]["role"] == R.ROLE_OF[home]
    assert room["event"]["immune"] == [form["element"], pytest.approx(petdefense.QUEEN_IMMUNE)]
    assert "ref" not in room["event"] and room["event"]["mid"] == petlair.QUEEN_MID and room["event"]["queen"]
    assert all("force" not in p for p in room["pets"])  # de verdade, sem a força contra uma régua
    with con:
        petdefense.advance(con, row_of(con, people[0][1]), state_of(con, people[0][1]), T0 + L + 1)
    row = con.execute("SELECT * FROM pet_live WHERE fight = 'chefao:-9' AND idx = 0").fetchone()
    a, res = petlive._args(F, row), petlive._run(F, row)
    hits = dict(con.execute("SELECT user_id, dmg FROM pet_boss_hits WHERE slot = -9").fetchall())
    own = {u.id: (sum(sum(r["dealt"]) for p, r in zip(a["pets"], res["pets"]) if p["user"] == u.id) * res["net"][0] / petlair.QUEEN_REF)
           ** petdefense.FREE_EXPONENT for u, _ in people}  # a conta côncava de cada conta, sem a regra da multidão
    want = {u: sum(v.values()) for u, v in petlive.participation(own, _held(a, res), _aid(a, res)).items()}  # e a participação
    for u, _ in people:
        assert hits[u.id] == pytest.approx(want[u.id], rel=1e-6)
    left = con.execute("SELECT hp FROM pet_bosses WHERE slot = -9").fetchone()["hp"]
    assert 1e3 - left == pytest.approx(sum(hits.values()), rel=1e-6)  # a vida em pontos da conta dela

    # a imunidade: com todos do elemento da forma, o combo deles não pega enquanto ela dura
    # (com os de antes, nivelados e com o golpe da sala: os recém-nascidos do teste quase não soltam o poder de verdade). O poder
    # a cada 2 golpes: a cada 8, o combo dependia da sorte de uma semente, e a garra no ritmo do centro (11/12/2026) a mudou
    lev = [R.brawler(row_of(con, pid), state_of(con, pid), petgear.worn(con, pid), T0 + L, home) | {"awake": True} for _, pid in people]
    same = [dict(p, element=form["element"], element2=None, every=2) for p in lev]
    soft = {k: v for k, v in a["event"].items() if k != "mid"}
    bare = {k: v for k, v in soft.items() if k != "immune"}
    open_ = R.fight(same, a["aim"], a["auto"], a["bros"], "imune", 1.0, L, event=bare)
    shut = R.fight(same, a["aim"], a["auto"], a["bros"], "imune", 1.0, L, event=soft)
    assert sum(len(p["combos"]) for p in open_["pets"]) > 0
    assert sum(sum(p["dealt"]) for p in shut["pets"]) < sum(sum(p["dealt"]) for p in open_["pets"])

    # a vida cruza o terço: a rodada seguinte abre com a outra cabeça, imune ao elemento dela de novo
    with con:
        con.execute("UPDATE pet_bosses SET hp = ? WHERE slot = -9", (1e3 * 2 / 3 + .01,))
        petdefense.advance(con, row_of(con, people[0][1]), state_of(con, people[0][1]), T0 + 2 * L + 1)
    assert con.execute("SELECT phase_n FROM pet_bosses WHERE slot = -9").fetchone()["phase_n"] == 2
    petdefense.view(con, people[0][0], T0 + 2 * L + 5)
    nxt = json.loads(con.execute("SELECT room FROM pet_live WHERE fight = 'chefao:-9' AND idx = 2").fetchone()["room"])
    second = petdefense.BOSSES[petdefense.queen_form(-9, 2)]
    assert nxt["bros"][0]["key"] == second["key"] != form["key"] and nxt["event"]["immune"][0] == second["element"]


def test_overkill_falls_with_the_bar_on_the_last_hit():
    """A rodada que tira muitas vezes a vida derruba o chefão no golpe que completa o dano, junto com a barra (07/12/2026:
    pela parte dos pontos, o chamado caía no primeiro segundo e a barra e o momento seguiam a rodada inteira)."""
    cum = [[1.0, 10.0], [50.0, 600.0], [99.0, 990.0], [100.0, 1000.0]]
    assert petlive._cross(cum, life=1.0, total=50_000.0) == 100.0
    assert petlive._cross(cum, life=100.0, total=80.0) is None  # não derruba: não cai
    healed = [[1.0, 10.0], [40.0, 1200.0], [100.0, 1000.0]]  # a cura do fim baixa o dano: ele já tinha caído no 40
    assert petlive._cross(healed, life=1.0, total=50_000.0) == 40.0


def test_the_reunion_chest_comes_right_after_the_end_with_everyone_counted(settings, monkeypatch):
    """O prêmio sai sem a espera de antes (`BOSS_SETTLE`): a luta ao vivo conta o dano de todos no fechamento da rodada.
    Na Reunião que acaba com um irmão de pé, quem foi embora antes recebe logo depois do fim, e as rodadas que faltavam
    (as de quem ficou no lugar e ainda não andou) fecham antes, para a parte de cada um sair do total certo."""
    monkeypatch.setattr(R, "STAY", 4 * L)  # uma Reunião curta: quatro rodadas
    con = db.connect(settings.db_path)
    start = R.next_start(T0)
    rv = R.spec(start)
    place, key = rv["place"], f"reuniao:{rv['rslot']}"
    (ana, apid), (bia, bpid) = crowd(con, place, [("Ana", True), ("Bia", True)], start - HOUR)
    me = R.brawler(row_of(con, apid), state_of(con, apid), petgear.worn(con, apid), start, place)
    monkeypatch.setattr(R, "HP_UNIT", (me["dmg"] + me["splash"] / me["every"]) * me["rate"] * 4000)  # ninguém cai
    with con:  # a Ana luta a primeira rodada e vai embora; a Bia fica e não anda mais
        petdefense.advance(con, row_of(con, apid), state_of(con, apid), start + L + 1)
        pet._travel(con, row_of(con, apid), state := state_of(con, apid), "rancho", start + L + 2)
        pet._save(con, row_of(con, apid), state, start + L + 2)
    assert con.execute("SELECT COUNT(*) FROM pet_live WHERE fight = ? AND closed IS NOT NULL", (key,)).fetchone()[0] == 1
    now = rv["end"] + 1
    with con:
        assert petdefense.collect_boss(con, row_of(con, apid), state_of(con, apid), now)
    # as quatro rodadas fecharam, e a Bia (que ficou) tem a parte das quatro
    assert con.execute("SELECT COUNT(*) FROM pet_live WHERE fight = ? AND closed IS NOT NULL", (key,)).fetchone()[0] == 4
    assert con.execute("SELECT COUNT(*) FROM pet_chests WHERE user_id = ? AND kind = 'reuniao'",
                       (ana.id,)).fetchone()[0] == 1
    rows = json.loads(con.execute("SELECT result FROM pet_live WHERE fight = ? AND idx = 3", (key,)).fetchone()["result"])
    assert {p["user"] for p in rows["pets"].values()} == {bia.id}


def test_the_boss_that_falls_mid_round_leaves_the_map_and_frees_the_place_at_the_fall(settings, monkeypatch):
    """O chefão que cai no começo da rodada (10/12/2026, o dono: "demora um tempo pra sumir do mapa o indicativo que o chefe
    tá ali, demora um tempo pra liberar a chamada de um novo chefe"; na produção, o covil caía 1 s depois de chegar e a
    rodada só fechava 100 s depois): a rodada fecha no segundo da queda, e no mesmo segundo ele sai do mapa, o covil chama
    de novo e a conta anda dali (as levas voltam), sem esperar o fim da rodada."""
    con = db.connect(settings.db_path)
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)
    monkeypatch.setattr(petlive, "_FALLS", {})
    at_grade(monkeypatch, 1e-6)
    # como na produção: o dano de quem chamou passa da vida da luta (`EVENT_HP`) e ele cai no primeiro golpe dela; o de quem ajuda
    # é pequeno (com os dois enormes, a queda dependia de quem acertava primeiro no sorteio)
    strong: set = set()
    brawler = R.brawler

    def forced(row, *a, **k):  # quem chamou bate 1e22 vezes mais; quem ajuda, quase nada
        m = brawler(row, *a, **k)
        x = 1e22 if row["user_id"] in strong else 1e-6
        return dict(m, dmg=m["dmg"] * x, splash=m["splash"] * x)
    monkeypatch.setattr(R, "brawler", forced)
    [(ana, apid), _] = crowd(con, "vulcao", [("Ana", True), ("Bia", True)], T0 - HOUR)
    strong.add(ana.id)
    with con:
        con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, owner, tier, t0, t1) VALUES (-9, 'vulcao', 1e3, 1e3, ?, ?, ?, 1, ?, ?)",
                    (petdefense._iso(T0), petdefense._iso(T0 + HOUR), ana.id, T0, T0 + HOUR))
    F = petlive.at(con, "vulcao", T0 + 1e-3)
    with con:
        row = petlive.ensure(con, F, T0 + 1e-3)  # a rodada abre; a queda dela fica marcada para o aviso ao vivo
    fall = petlive._FALLS["vulcao"]
    assert T0 < fall < T0 + L / 2 and row["closed"] is None
    assert not petlive.due("vulcao", fall - 1e-3) and "vulcao" in petdefense.on_map(con, fall - 1e-3)

    now = fall + 1
    assert petlive.due("vulcao", now) and "vulcao" not in petlive._FALLS  # o aviso ao vivo fica com ela uma vez só
    assert "vulcao" not in petdefense.on_map(con, now)  # o mapa fecha a rodada e o tira, no meio dela
    life = petdefense.boss_life(con, F["boss"])
    assert life["hp"] == 0 and life["done"] == pytest.approx(fall)
    done = con.execute("SELECT closed, result FROM pet_live WHERE fight = 'chefao:-9' AND idx = 0").fetchone()
    assert done["closed"] == pytest.approx(now) and json.loads(done["result"])["ended"] == pytest.approx(fall)
    assert petlive.at(con, "vulcao", now) is None and petlive.fight_at(con, "vulcao", now)["kind"] == "levas"
    hits = dict(con.execute("SELECT user_id, dmg FROM pet_boss_hits WHERE slot = -9").fetchall())
    assert ana.id in hits and all(v > 0 for v in hits.values())  # quem chamou leva; quem não bateu antes da queda, não

    # a conta anda da queda: a rodada do chefão conta, e o cursor fica no segundo dela (não no fim da rodada)
    with con:
        d, _ = petdefense.advance(con, row_of(con, apid), state_of(con, apid), now)
    assert d["since"] == pytest.approx(fall)

    # e o covil chama de novo na hora (antes, "já está no campo" até o fim da rodada)
    state = state_of(con, apid)
    with con:
        state["items"] = {k: 999 for k in pet.ITEMS}
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state), apid))
    out = petlair.summon(con, ana, "vulcao", 1, now + 1)
    assert out["tier"] == 1 and petdefense.called_at(con, "vulcao", now + 2)["slot"] != -9


def test_a_falling_boss_does_not_close_the_round_before_the_fall(settings, monkeypatch):
    """A rodada que fecha na queda é a que já chegou nela: antes do segundo da queda, quem olha vê a rodada aberta, e o
    chefão que não cai na rodada não marca nada."""
    con = db.connect(settings.db_path)
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)
    monkeypatch.setattr(petlive, "_FALLS", {})
    at_grade(monkeypatch, 1e9)  # a régua alta: a vida do grau não acaba na rodada
    [(ana, _)] = crowd(con, "vulcao", [("Ana", True)], T0 - HOUR)
    with con:
        con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, owner, tier, t0, t1) VALUES (-10, 'vulcao', 1e3, 1e3, ?, ?, ?, 1, ?, ?)",
                    (petdefense._iso(T0), petdefense._iso(T0 + HOUR), ana.id, T0, T0 + HOUR))
    with con:
        petlive.ensure(con, petlive.at(con, "vulcao", T0 + 1), T0 + 1)
    for t in (T0 + 1, T0 + L / 2, T0 + L - 1):
        assert "vulcao" in petdefense.on_map(con, t)
    assert petlive._FALLS == {} and con.execute("SELECT closed FROM pet_live WHERE fight = 'chefao:-10'").fetchone()["closed"] is None


def test_looking_at_the_map_does_not_open_a_round(settings, monkeypatch):
    """Olhar o mapa (ou o bichinho) só fecha a rodada que já caiu: não abre rodada nenhuma, para quem só olha não entrar na
    sala da luta (a sala é tirada quando a luta é pedida)."""
    con = db.connect(settings.db_path)
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)
    [(ana, _)] = crowd(con, "vulcao", [("Ana", True)], T0 - HOUR)
    with con:
        con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, owner, tier, t0, t1) VALUES (-11, 'vulcao', 1e3, 1e3, ?, ?, ?, 1, ?, ?)",
                    (petdefense._iso(T0), petdefense._iso(T0 + HOUR), ana.id, T0, T0 + HOUR))
    assert "vulcao" in petdefense.on_map(con, T0 + 5)
    assert petdefense.boss_view(con, T0 + 5, ana.id, place="vulcao")["down"] is False
    assert con.execute("SELECT COUNT(*) FROM pet_live").fetchone()[0] == 0


def test_the_live_stream_closes_the_round_at_the_fall(settings, monkeypatch):
    """O aviso ao vivo (`GET /api/pet/ao-vivo`) fecha a rodada no segundo da queda, mesmo sem ninguém pedir a luta: quem
    olha recebe a versão nova e a página busca a defesa (o chefão caído sai da cena)."""
    monkeypatch.setattr("cardline.server.LIVE_STREAM", .4)
    monkeypatch.setattr("cardline.server.LIVE_TICK", .05)
    monkeypatch.setattr(petlive, "_FALLS", {"vulcao": 0.0})
    settled: list[str] = []
    monkeypatch.setattr(petlive, "settle", lambda con, place, now: settled.append(place))
    con = db.connect(settings.db_path)
    ana = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    pid = pet.hatch(con, ana.id, None, "Gota", now=T0)
    with con:
        con.execute("UPDATE pets SET place = 'vulcao' WHERE id = ?", (pid,))
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, ana.id))
        with client.stream("GET", "/api/pet/ao-vivo") as r:
            "".join(r.iter_text())
    assert settled == ["vulcao"] and petlive._FALLS == {}


def test_the_queen_head_stays_caught_until_the_answer_and_the_next_head_comes_caught_again(settings, monkeypatch):
    """A cabeça nova (12/12/2026): a rodada da Rainha abre com ela presa (`fresh`, o teto dos 20 minutos da fase) e imune ao
    elemento dela. Na rodada em que o time dá a resposta, a hora fica em `pet_bosses.open_at`, e a rodada seguinte abre com a
    cabeça exposta (sem `fresh` e sem a imunidade). A cabeça seguinte, no terço seguinte, entra presa de novo. A página diz o
    que a cabeça pede e se está presa ou exposta."""
    con = db.connect(settings.db_path)
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)
    at_grade(monkeypatch, 1e3)
    people = crowd(con, "vulcao", [("Ana", True), ("Bia", True)], T0 - HOUR)
    with con:
        con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, owner, tier, t0, t1, phase_n, phase_at)"
                    " VALUES (-9, 'vulcao', 1e3, 1e3, ?, ?, ?, 0, ?, ?, 1, ?)",
                    (petdefense._iso(T0), petdefense._iso(T0 + 3 * HOUR), people[0][0].id, T0, T0 + 3 * HOUR, T0))
    form = petdefense.BOSSES[petdefense.queen_form(-9, 1)]
    shown = petdefense.view(con, people[0][0], T0 + 50)["defense"]["boss"]
    head = shown["queen"]["head"]
    mo = petdefense.MOMENTS[form["key"]]
    assert head["state"] == "presa" and head["moment"] == mo["label"] and head["answer_label"] == petdefense.ANSWERS[mo["answer"]]
    assert head["end"] == petdefense.moment_end(form["key"]) and shown["queen"]["immune"]
    room = json.loads(con.execute("SELECT room FROM pet_live WHERE fight = 'chefao:-9' AND idx = 0").fetchone()["room"])
    assert room["event"]["fresh"] == pytest.approx(petdefense.QUEEN_IMMUNE) and room["event"]["immune"][0] == form["element"]
    real = R.fight
    monkeypatch.setattr(R, "fight", lambda *a, **k: real(*a, **k) | {"opened": 30.0})  # o time dá a resposta no segundo 30
    with con:
        petdefense.advance(con, row_of(con, people[0][1]), state_of(con, people[0][1]), T0 + L + 1)
    assert con.execute("SELECT open_at FROM pet_bosses WHERE slot = -9").fetchone()["open_at"] == pytest.approx(T0 + 30)
    monkeypatch.setattr(R, "fight", real)
    petdefense.view(con, people[0][0], T0 + L + 5)
    nxt = json.loads(con.execute("SELECT room FROM pet_live WHERE fight = 'chefao:-9' AND idx = 1").fetchone()["room"])
    assert "fresh" not in nxt["event"] and "immune" not in nxt["event"]  # exposta: o momento de sempre, sem a imunidade
    tired = petdefense.called_at(con, "vulcao", T0 + L + 5)
    assert not tired["presa"] and tired["immune"] is None and tired["opened_at"] == pytest.approx(T0 + 30)
    assert petdefense.view(con, people[0][0], T0 + L + 6)["defense"]["boss"]["queen"]["head"]["state"] == "exposta"
    # a vida cruza o terço: a cabeça seguinte entra presa (a resposta da anterior não vale para ela)
    with con:
        con.execute("UPDATE pet_bosses SET hp = ? WHERE slot = -9", (1e3 * 2 / 3 + .01,))
        petdefense.advance(con, row_of(con, people[0][1]), state_of(con, people[0][1]), T0 + 2 * L + 1)
    assert con.execute("SELECT phase_n FROM pet_bosses WHERE slot = -9").fetchone()["phase_n"] == 2
    petdefense.view(con, people[0][0], T0 + 3 * L + 5)
    third = json.loads(con.execute("SELECT room FROM pet_live WHERE fight = 'chefao:-9' AND idx = 3").fetchone()["room"])
    assert third["event"]["fresh"] > 0 and third["bros"][0]["key"] == petdefense.BOSSES[petdefense.queen_form(-9, 2)]["key"]
    assert petdefense.called_at(con, "vulcao", T0 + 3 * L + 5)["presa"]


def test_the_lair_call_that_falls_before_the_page_asks_comes_back_from_the_start(settings, monkeypatch):
    """O chamado que cai antes de a página pedir a luta (20/12/2026, o dono: "chamei um covil e os bichinhos não foram lá pra
    derrotar, ficaram tudo parado, mas a batalha aconteceu"): a rodada fecha na queda, e a defesa pedida depois dela vinha com
    as levas. Com `reprise` (a luta que o chamado devolve), vem a rodada dele do começo, até o tombo; sem ela, ou com outra
    luta, ou muito depois da queda, as levas de sempre."""
    con = db.connect(settings.db_path)
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)
    monkeypatch.setattr(petlive, "_FALLS", {})
    at_grade(monkeypatch, 1e-6)
    brawler = R.brawler
    monkeypatch.setattr(R, "brawler", lambda row, *a, **k: (lambda m: dict(m, dmg=m["dmg"] * 1e22, splash=m["splash"] * 1e22))(brawler(row, *a, **k)))
    [(ana, apid)] = crowd(con, "vulcao", [("Ana", True)], T0 - HOUR)
    state = state_of(con, apid)
    patch_state(con, apid, items={k: 999 for k in pet.ITEMS})
    out = petlair.summon(con, ana, "vulcao", 1, T0)
    key = out["fight"]
    assert key == f"chefao:{petdefense.called_at(con, 'vulcao', T0 + 1)['slot']}" and state["place"] == "vulcao"

    late = T0 + 20  # a página pede depois da queda: a rodada abre e fecha no mesmo pedido
    v = petdefense.view(con, ana, late)["defense"]
    assert (v.get("live") or {}).get("fight") != key and "reprise" not in v and not v["replay"].get("free")  # sem a luta
    fell = json.loads(con.execute("SELECT result FROM pet_live WHERE fight = ?", (key,)).fetchone()["result"])["ended"] - T0
    assert 0 < fell < 20

    v = petdefense.view(con, ana, late + 1, reprise=key)["defense"]
    assert v["live"]["fight"] == key and v["replay"]["free"] and v["reprise"] == {"fight": key, "fell": pytest.approx(fell, abs=.01)}
    assert v["replay_since"] == late + 1 and v["round"] == pytest.approx(fell + petlive._FALL_TAIL)  # do começo, até o tombo
    assert v["replay"]["bro_downs"] == [[pytest.approx(fell), 0]] and v["siege"] and len(v["team"]) == 1
    assert v["boss"]["down"]

    assert "reprise" not in petdefense.view(con, ana, late + 1, reprise="chefao:-999")["defense"]  # outra luta: as levas
    assert "reprise" not in petdefense.view(con, ana, T0 + fell + petlive._REPRISE + 1, reprise=key)["defense"]  # muito depois

    # com a luta ainda de pé, a reprise não muda nada: a rodada ao vivo de sempre
    with con:
        patch_state(con, apid, items={k: 999 for k in pet.ITEMS})
    again = petlair.summon(con, ana, "vulcao", 1, late + 2)
    v = petdefense.view(con, ana, late + 2.1, reprise=again["fight"])["defense"]
    assert v["live"]["fight"] == again["fight"] and "reprise" not in v and v["replay_since"] == pytest.approx(late + 2)


def test_the_defense_route_takes_the_reprise_of_a_lair_fight_only(settings):
    """A página e o token pedem a reprise só de uma luta de chefão (`chefao:<slot>`)."""
    con = db.connect(settings.db_path)
    ana = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    pet.hatch(con, ana.id, None, "Gota", now=T0)
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, ana.id))
        assert client.get("/api/pet/defense", params={"reprise": "chefao:-3"}).status_code == 200
        assert client.get("/api/pet/defense", params={"reprise": "levas:vulcao"}).status_code == 422
        token, _ = auth.new_token(con, ana.id, "bot", "bichinho", 30)  # pelo token do bichinho também
        client.cookies.clear()
        assert client.get("/api/pet/defense", params={"reprise": "chefao:-3"}, headers={"Authorization": f"Bearer {token}"}).status_code == 200
