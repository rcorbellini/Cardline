"""O boletim do diário (petreport, 04/12/2026): uma linha por hora da defesa, da caça, do chefão e da Arena, com os números
do que aconteceu, para quem joga (e o programa que joga por um token) saber como foi."""

import json
from datetime import datetime

import pytest

from cardline import auth, db, pet, petarena, petdefense, petlair, petopenapi, petreport, petreunion
from cardline.config import Settings

pytestmark = pytest.mark.contas

T0 = 1_800_000_000.0
HOUR = 3600.0
WELL = dict(food=90.0, energy=100.0, joy=90.0, spoil=80.0, respect=80.0)


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.petgoals.picks", lambda user_id, now, travel=True: ([], []))
    settings = Settings(root=tmp_path, admin_email="dono@teste.dev")
    con = db.connect(settings.db_path)
    a = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    b = auth.upsert_user(con, "outra@teste.dev", "Outra Lima")
    return con, a, b


def patch_state(con, pet_id, **changes) -> None:
    state = json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (pet_id,)).fetchone()[0]) | changes
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state), pet_id))


def reports(con, pet_id, what=None) -> list[dict]:
    rows = con.execute("SELECT ref, text, data, via FROM pet_events WHERE pet_id = ? AND kind = 'report' ORDER BY id", (pet_id,)).fetchall()
    for r in rows:  # todo número do boletim está descrito no contrato das automações
        assert set(json.loads(r["data"])) <= set(petopenapi.REPORT_FIELDS), set(json.loads(r["data"])) - set(petopenapi.REPORT_FIELDS)
    out = [{"ref": r["ref"], "text": r["text"], "via": r["via"]} | json.loads(r["data"]) for r in rows]
    return [r for r in out if what in (None, r["what"])]


def total(rows: list[dict], key: str) -> int:
    return sum(r.get(key, 0) for r in rows)


def test_the_defense_tells_each_hour_what_it_won_lost_and_let_through(world):
    """Cada hora da defesa vira uma linha: as rodadas passadas e perdidas (e em que nível), os monstrinhos abatidos e os
    que passaram pela defesa, as vidas que eles tiraram, os chefões da defesa vencidos e o que rendeu. A hora que corre se
    refaz (uma linha só, por cima do diário); o muro, que não simula de novo, conta igual a cada rodada."""
    con, owner, _ = world
    pid = pet.hatch(con, owner.id, None, "Bolota", now=T0)
    patch_state(con, pid, **WELL)
    pet.act(con, owner.id, "ir", "forte", now=T0)  # o Forte guarda o cristal (as vidas); os outros lugares são de caça desde 09/12/2026
    petdefense.view(con, owner, T0 + 20 * 60)
    first = reports(con, pid)
    petdefense.view(con, owner, T0 + 40 * 60)
    again = reports(con, pid)
    hour = petreport.hour_of(T0 + 20 * 60)
    same = [r for r in again if r["hour"] == hour]
    assert len(same) == 1 and same[0]["rounds"] > [r for r in first if r["hour"] == hour][0]["rounds"]  # a hora que corre se refaz
    # seis horas: sobe até o muro e segura
    out = petdefense.view(con, owner, T0 + 6 * HOUR)["defense"]
    rows = reports(con, pid, "defesa")
    assert len({r["ref"] for r in rows}) == len(rows) and {r["hour"] for r in rows} >= {petreport.hour_of(T0 + h * HOUR) for h in range(1, 6)}
    assert total(rows, "rounds") == int(6 * HOUR // petdefense.LEVEL_TIME)  # toda rodada entra uma vez, a do muro também
    assert total(rows, "won") == out["best"] and total(rows, "won") + total(rows, "lost") == total(rows, "rounds")
    assert total(rows, "monsters") == total(rows, "kills") + total(rows, "leaks")
    held = [r for r in rows if r.get("lost")]
    held.sort(key=lambda r: r["hour"])
    assert held and held[-1]["lost_to"] == out["level"]  # a última hora segura no nível de agora
    assert all(a["lost_to"] <= b["lost_to"] <= out["level"] for a, b in zip(held, held[1:]))  # o muro não volta (o filhote cresce na primeira hora)
    assert total(held, "leaks") > 0 and total(held, "lives_lost") > 0  # perdeu porque passaram e tiraram as vidas
    late = max((r for r in held if not r.get("won")), key=lambda r: r["rounds"])  # uma hora inteira parada no muro
    assert late["won"] == 0 and f"não passou no nível {out['level']} nas {late['lost']} rodadas" in late["text"]
    assert "segurou o seu muro sem tentar de novo" in late["text"]  # sozinho, a sala espera no muro dele (a luta de mostra)
    tried = [r for r in rows if r.get("wall_tries")]
    assert tried and "as vidas do Primeiro Ovo acabaram" in tried[0]["text"]  # o porquê do muro (a sugestão #57)
    assert out["holding"] and out["wall"]["level"] == out["level"] and out["wall"]["retry"] == petdefense.WALL_RETRY  # a Defesa conta o muro
    assert out["wall"]["time"] > 0 and not out["wall"]["survival"] and "pets" not in out["wall"]
    assert "passaram pela defesa" in late["text"] and "vidas" in late["text"]
    assert total(rows, "bosses") == 0 and out["best"] < 10
    # mais forte, ele passa o chefão do nível 10: o chefão vai no boletim, não numa linha a cada dez níveis
    patch_state(con, pid, stats=dict.fromkeys(pet.STATS, 400))
    stronger = petdefense.view(con, owner, T0 + 8 * HOUR)["defense"]
    rows = reports(con, pid, "defesa")
    assert stronger["best"] >= 10 and total(rows, "bosses") == stronger["best"] // 10
    beat = [r for r in rows if r.get("bosses")]
    first = beat[0]
    assert first["boss_last"] == first["to"] // 10 * 10 and first["from"] <= 10 <= first["boss_last"]
    assert f"Venceu {first['bosses']} chefões da defesa (o último no nível {first['boss_last']})" in first["text"]
    assert not con.execute("SELECT 1 FROM pet_events WHERE pet_id = ? AND kind = 'defense'", (pid,)).fetchone()
    assert total(rows, "coins") > 0 and all(r["via"] is None for r in rows)
    # a página e o programa leem os números junto do texto
    diary = pet.view(con, owner.id, owner, now=T0 + 8 * HOUR)["diary"]
    top = [e for e in diary if e["kind"] == "report"]
    assert top and top[0]["data"]["what"] == "defesa" and top[0]["text"].startswith("Das ")


def test_the_hunt_counts_how_many_times_the_pet_fell(world):
    """Na caça (Bosque e Abismo) o bichinho é mordido: o boletim diz em quantas rodadas ele caiu, e quantos monstrinhos
    ficaram de pé no fim."""
    con, owner, _ = world
    pid = pet.hatch(con, owner.id, None, "Bolota", now=T0)
    patch_state(con, pid, **WELL)
    with con:  # o nível antes de chegar: a sala da primeira rodada já abre nele
        petdefense.store(con, petdefense.load(con, owner.id, "bosque", T0) | {"level": 400, "best": 399}, T0)
    pet.act(con, owner.id, "ir", "bosque", now=T0)
    petdefense.view(con, owner, T0 + 2 * HOUR)
    rows = reports(con, pid, "defesa")
    assert rows and all(r["map"] == "sobrevivencia" for r in rows)
    assert total(rows, "lost") == total(rows, "rounds") and total(rows, "falls") == total(rows, "rounds")
    full = max(rows, key=lambda r: r["rounds"])
    assert total(rows, "leaks") > 0 and "na caça do Bosque" in full["text"] and "Bolota caiu em todas" in full["text"]


def test_each_post_counts_its_own_falls_against_the_boss():
    """O chefão que tira vida derruba e o bichinho volta: cada posto conta as próprias quedas (`falls_by`), e a soma é a
    do time."""
    state = pet._fresh(dict.fromkeys(pet.STATS, 400), T0, 1)
    hit = petdefense.boss_strike("dragao")["arcane"] / 3

    def post(i: int, **kw) -> dict:
        f = petdefense.fighter({"id": i, "user_id": i, "name": "X", "element": "rocha", "seed": i}, state | {"place": "vulcao"}, None, T0, i == 1, "vulcao")
        return f | {"taunt": 0.0, "disrupt": 0.0, "guard": 0.0} | kw

    spec = petdefense.BOSSES["vulcao"]
    ev = {"skill": spec["skill"], "key": spec["key"], "phase": 1, "element": spec.get("element")} | petdefense.boss_strike(spec["key"])
    res = petdefense.simulate("vulcao", 30, [post(1, hp=hit * 1.5), post(2, hp=1e300)], event=ev, siege=True)
    assert res["falls_by"][0] >= 2 and res["falls_by"][1] == 0 and sum(res["falls_by"]) == res["falls"]


def test_the_boss_hour_tells_the_falls_and_the_share_of_the_damage(world, monkeypatch):
    """Contra o chefão (o de evento, o chamado no covil, a Rainha) a hora diz quantas rodadas, quantas vezes o bichinho
    caiu e quanto do dano do time foi dele."""
    con, owner, _ = world
    pid = pet.hatch(con, owner.id, None, "Bolota", now=T0)
    patch_state(con, pid, **WELL)
    pet.act(con, owner.id, "ir", "vulcao", now=T0)
    spec = petdefense.BOSSES["vulcao"]
    ev = {"skill": spec["skill"], "key": spec["key"], "phase": 1, "element": spec.get("element"), "fury": False, "synced": False,
          "slot": 7} | petdefense.boss_strike(spec["key"], petlair.level(3))
    monkeypatch.setattr(petdefense, "event_for", lambda con, place, at: ev)
    monkeypatch.setattr(petdefense, "present", lambda con, place, at: dict(spec, slot=7, owner=owner.id, tier=3, start=T0, end=T0 + 2 * HOUR))
    monkeypatch.setattr(petdefense, "_boss_hit", lambda *a, **k: None)
    monkeypatch.setattr(petdefense, "_boss_apply", lambda *a, **k: None)  # o chamado na luta solta grava por aqui (07/12/2026)
    monkeypatch.setattr(petreunion, "force", lambda *a, **k: [1.0, 1.0])  # o bichinho na régua do grau III
    monkeypatch.setattr(petreunion, "lair_ref", lambda level: {"level": level, "dmg": 1.0, "hp": 1.0})
    petdefense.view(con, owner, T0 + HOUR)
    rows = reports(con, pid, "chefao")
    assert rows and total(rows, "rounds") == int(HOUR // petdefense.LEVEL_TIME)
    assert total(rows, "falls") >= total(rows, "rounds") and total(rows, "team_falls") >= total(rows, "falls")
    assert total(rows, "dealt") > 0 and total(rows, "dealt") <= total(rows, "team_dealt") + 1e-6
    text = rows[-1]["text"]
    assert f"contra {petdefense.boss_the(spec)} no grau III no Vulcão" in text and "Bolota caiu" in text and "% do dano do time" in text


def test_the_arena_hour_tells_the_cycles_the_points_by_kind_and_the_falls(world):
    """Na Arena, a hora diz quantos ciclos ele lutou, quantos pontos fez e de onde eles vieram (o abate, a ajuda, o time,
    o último em pé), e quantas vezes caiu. Os números batem com o placar de cada ciclo."""
    con, a, b = world
    ids = [pet.hatch(con, u.id, None, name, now=T0) for u, name in ((a, "Gota"), (b, "Brasa"))]
    for pid in ids:
        patch_state(con, pid, **WELL, xp=pet.xp_for(30), stats={s: 120 for s in pet.STATS})
    pet.act(con, a.id, "ir", "arena", now=T0 + 60)
    battles = [pet.act(con, b.id, "ir", "arena", now=T0 + 60)["round"]]  # o segundo chega: o ciclo sai na hora
    battles += pet.arena_round(con, T0 + 60 + pet.ROUND_EVERY)
    assert len(battles) == 2
    assert pet.close_cycles(con, T0 + 60 + 2 * pet.ROUND_EVERY) == battles[1:]  # o boletim conta o ciclo quando ele fecha
    for user, pid in zip((a, b), ids):
        rows = reports(con, pid, "arena")
        logs = [json.loads(con.execute("SELECT log FROM pet_battles WHERE id = ?", (bid,)).fetchone()[0]) for bid in battles]
        mine = [lg["scores"].get(str(user.id), {}) for lg in logs]
        assert total(rows, "cycles") == 2 and total(rows, "points") == sum(m.get("pontos", 0) for m in mine)
        for k in petarena.POINTS:
            assert total(rows, k) == sum(m.get(k, 0) for m in mine)
        downs = sum(sum(1 for _, i in lg["replay"]["downs"] if lg["who"][str(user.id)] == lg["fighters"][i]["name"]) for lg in logs if lg.get("replay"))
        assert total(rows, "downs") == downs
        assert "na Arena" in rows[-1]["text"] and "2 ciclos" in rows[-1]["text"] and all(r["via"] is None for r in rows)


def test_the_report_tells_the_wall_apart_from_the_room_fighting_another_level():
    """A sugestão #57: a conta no muro do 4.000 via "perdeu" com "235 de 235 abatidos", porque as rodadas em que a sala
    lutou no nível de outra conta contavam como perdidas no dela. Agora são três coisas: passou, não passou (com o porquê
    das tentativas) e a sala em outro nível, sem mexer no nível da conta."""
    d = {"what": "defesa", "place": "praca", "map": "sobrevivencia", "hour": T0, "rounds": 10, "won": 0, "lost": 6, "held": 4,
         "lost_from": 4000, "lost_to": 4000, "wall_tries": 6, "wall_secs": 44.4, "wall_wipes": 6, "wall_boss": 6,
         "monsters": 488, "kills": 470, "leaks": 18, "falls": 6, "team_falls": 24}
    text = petreport.text("Gota", d)
    assert "não passou no nível 4.000 em 6 rodadas e, em 4, a sala lutou em outro nível, sem mexer no seu" in text
    assert "Nas 6 tentativas, o time todo caiu, em média aos 7 s, com o chefão do nível de pé." in text
    only = petreport.text("Gota", {"what": "defesa", "place": "praca", "map": "sobrevivencia", "hour": T0, "rounds": 4, "held": 4})
    assert "em 4 rodadas, a sala lutou em outro nível, sem mexer no seu" in only and "não passou" not in only


def test_the_report_text_names_each_kind_of_point():
    d = {"what": "arena", "place": "arena", "hour": T0, "cycles": 20, "points": 37, "abate": 5, "ajuda": 8, "time": 3, "ultimo": 1, "downs": 12,
         "fighter": "Luzuvi"}
    text = petreport.text("Gota", d)
    assert "Luzuvi lutou 20 ciclos e fez 37 pontos" in text
    assert "5 abates (15 pontos), 8 ajudas (16 pontos), 3 abates do time (3 pontos), último em pé 1 vez (3 pontos)" in text
    assert "Caiu 12 vezes" in text


def test_the_schema_79_database_gains_the_report_numbers(tmp_path):
    path = tmp_path / "antigo.db"
    con = db.connect(path)
    con.executescript("ALTER TABLE pet_events DROP COLUMN data; PRAGMA user_version = 79;")
    con.close()
    con = db.connect(path)
    assert "data" in {r[1] for r in con.execute("PRAGMA table_info(pet_events)")}
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION


def test_the_time_playing_by_itself_is_nobodys_action(world, monkeypatch):
    """Uma ação por token faz a conta do tempo andar (a defesa, o que ele fez sozinho): o que essa conta grava no diário não
    leva a marca do token, só o que a ação gravou."""
    con, owner, _ = world
    pid = pet.hatch(con, owner.id, None, "Bolota", now=T0)
    patch_state(con, pid, **WELL)
    pet.act(con, owner.id, "ir", "praca", now=T0)
    real_reward, real_autonomy = petdefense._reward, pet.autonomy

    def reward(con, row, *a, **k):
        pet._event(con, row, "gear", "Da defesa.", T0)
        return real_reward(con, row, *a, **k)

    def autonomy(con, row, *a, **k):
        pet._event(con, row, "will", "Sozinho.", T0)
        return real_autonomy(con, row, *a, **k)

    monkeypatch.setattr(petdefense, "_reward", reward)
    monkeypatch.setattr(pet, "autonomy", autonomy)
    viewer = auth.CURRENT.set(auth.Viewer(owner, owner.id, "bichinho"))
    action = auth.API_ACTION.set(True)
    try:
        assert auth.api_action_by(owner.id)
        pet._event(con, pet.active(con, owner.id), "visit", "A ação.", T0 + HOUR)
        petdefense.advance(con, pet.active(con, owner.id), pet._open(pet.active(con, owner.id), T0 + HOUR), T0 + HOUR)
        pet.view(con, owner.id, owner, now=T0 + HOUR)
    finally:
        auth.API_ACTION.reset(action)
        auth.CURRENT.reset(viewer)
    marks = {r["text"]: r["via"] for r in con.execute("SELECT text, via FROM pet_events WHERE pet_id = ? AND text IN ('Da defesa.', 'Sozinho.', 'A ação.')", (pid,))}
    assert marks == {"A ação.": "api", "Da defesa.": None, "Sozinho.": None}


def test_a_lair_call_shows_in_the_diary_of_everyone_at_the_place(world, monkeypatch):
    """Quem chama o covil (ou a Rainha) num lugar: o bichinho de cada outra conta que está lá ganha a linha no diário, com
    quem chamou, o chefão, o grau e até que horas ele fica. Quem não pode ver a conta de quem chamou lê "Alguém"; quem
    está em outro lugar não fica sabendo; a linha não se repete."""
    con, caller, b = world
    c = auth.upsert_user(con, "terceira@teste.dev", "Terceira Dias")
    d = auth.upsert_user(con, "longe@teste.dev", "Longe Reis")
    auth.set_profile(con, caller.id, public=False)  # perfil fechado: só quem recebeu o compartilhamento vê quem é
    auth.share(con, caller.id, b.email)
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)  # sem o chefão de evento no meio
    ids = {}
    for u, name, place in ((caller, "Gota", "praca"), (b, "Brasa", "praca"), (c, "Folha", "praca"), (d, "Pedra", "vulcao")):
        ids[u.id] = pet.hatch(con, u.id, None, name, now=T0)
        patch_state(con, ids[u.id], **WELL)
        pet.act(con, u.id, "ir", place, now=T0)
    patch_state(con, ids[caller.id], items={"biscoito": 80, "amora_noite": 60})
    petlair.summon(con, caller, "praca", 1, T0 + 20)

    def told(uid):
        return [r["text"] for r in con.execute("SELECT text FROM pet_events WHERE pet_id = ? AND ref LIKE 'chamado:%'", (ids[uid],))]

    until = datetime.fromtimestamp(T0 + 20 + petlair.STAY).strftime("%Hh%M")
    assert told(b.id) == [f"@dono chamou a Gosmatriz no grau I na Praça, onde Brasa está: fica até {until}, e quem estiver lá bate "
                          f"junto e ganha pela parte do dano."]
    assert len(told(c.id)) == 1 and told(c.id)[0].startswith("Alguém chamou a Gosmatriz no grau I na Praça, onde Folha está")
    assert told(d.id) == [] and told(caller.id) == []  # em outro lugar, nada; quem chamou já tem a linha dele
    assert petlair.tell_here(con, caller, "praca", -1, "a Gosmatriz", T0 + HOUR, T0 + 30) == 0  # o mesmo chamado não se repete
