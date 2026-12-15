"""Os tokens de acesso: um programa age pela pessoa com `Authorization: Bearer`, só nas rotas do escopo, só na conta
dela, sem os poderes do administrador, e para de valer na hora em que vence ou é revogado."""

import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, notify, pet as petmod
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas  # aqui o login é o de verdade


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-12-04"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-12-04"))
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


@pytest.fixture
def world(settings):
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    friend = auth.upsert_user(con, "amiga@teste.dev", "Amiga Souza")
    with TestClient(create_app(settings)) as client:
        yield client, con, boss, friend


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def create(client, con, user, **body) -> dict:
    """Cria pela página (com a sessão), como no Perfil, e tira o cookie: daí em diante só o token fala."""
    client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))
    r = client.post("/api/tokens", json={"name": "Meu agente", **body})
    client.cookies.clear()
    assert r.status_code == 201, r.text
    return r.json()


def test_the_token_plays_the_pet_as_its_owner_and_nothing_else(world):
    client, con, boss, friend = world
    notify.add(con, friend.id, "pet", "O Musgo sentiu fome.")
    notify.add(con, boss.id, "pet", "Do dono, não da amiga.")
    made = create(client, con, friend)
    petmod.hatch(con, friend.id, None, "Musgo")
    assert made["token"].startswith(auth.TOKEN_PREFIX) and made["scope"] == "bichinho" and made["last_used"] is None
    # o banco guarda só a impressão digital: o valor não está em lugar nenhum dele
    assert con.execute("SELECT COUNT(*) FROM api_tokens WHERE token_hash = ?", (made["token"],)).fetchone()[0] == 0

    # o valor atravessa o fio: o token é a amiga (o sino dela, não o do dono) e age por ela
    bell = client.get("/api/notifications", headers=bearer(made["token"]))
    assert bell.status_code == 200 and [n["text"] for n in bell.json()["items"]] == ["O Musgo sentiu fome."]
    assert client.post("/api/notifications/read", headers=bearer(made["token"])).json() == {"unread": 0}
    assert notify.unread(con, friend.id) == 0 and notify.unread(con, boss.id) == 1
    pet = client.get("/api/pet", headers=bearer(made["token"]))
    assert pet.status_code == 200 and pet.json()["mine"]
    raising = pet.json()["pet"]["raising"]  # a criação atravessa o fio até o programa: o mimo, o respeito e o jeito de hoje
    assert {"spoil", "respect", "label", "near", "locked", "at"} <= set(raising) and not raising["locked"]
    used = con.execute("SELECT last_used FROM api_tokens WHERE id = ?", (made["id"],)).fetchone()[0]
    assert used is not None  # o último uso aparece no Perfil

    # fora do escopo, nada: nem a coleção, nem a conta, nem o /api/auth (que a página usa sem o gate)
    for method, path in (("GET", "/api/collection"), ("GET", "/api/runs"), ("DELETE", "/api/account"),
                         ("GET", "/api/shares"), ("GET", "/api/auth/me"), ("POST", "/api/auth/logout"),
                         ("GET", "/api/tokens"), ("GET", "/api/admin/users"), ("GET", "/api/profiles/amiga")):
        r = client.request(method, path, headers=bearer(made["token"]))
        assert r.status_code == 403 and "escopo bichinho" in r.json()["detail"], (method, path)
    assert auth.get_user(con, friend.id) is not None  # a exclusão da conta não passou

    # só a conta de quem criou: o X-Cardline-Owner de outra pessoa é recusado
    other = client.get("/api/pet", headers={**bearer(made["token"]), "X-Cardline-Owner": str(boss.id)})
    assert other.status_code == 403
    # e o cookie continua valendo como sempre, sem token
    client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
    assert client.get("/api/collection").status_code == 200


def test_a_wrong_expired_or_revoked_token_stops_at_once(world):
    client, con, boss, friend = world
    made = create(client, con, friend, days=30)
    assert client.get("/api/pet", headers=bearer(made["token"])).status_code == 200
    for wrong in ("", "cl_inventado", made["token"] + "x", made["token"][3:]):
        assert client.get("/api/pet", headers=bearer(wrong)).status_code == 401
    # o cookie de uma sessão também não serve como token
    assert client.get("/api/pet", headers=bearer(auth.new_session(con, friend.id))).status_code == 401

    with con:  # venceu ontem: não se renova com o uso
        con.execute("UPDATE api_tokens SET expires_at = '2020-01-01T00:00:00+00:00' WHERE id = ?", (made["id"],))
    r = client.get("/api/pet", headers=bearer(made["token"]))
    assert r.status_code == 401 and "vencido" in r.json()["detail"]

    second = create(client, con, friend)
    client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
    listed = client.get("/api/tokens").json()["tokens"]
    assert [(t["name"], t["expired"]) for t in listed] == [("Meu agente", False), ("Meu agente", True)]
    assert all("token" not in t and "token_hash" not in t for t in listed)  # o valor nunca volta
    assert client.delete(f"/api/tokens/{second['id']}").status_code == 200
    client.cookies.clear()
    assert client.get("/api/pet", headers=bearer(second["token"])).status_code == 401  # revogado vale na hora


def test_only_the_page_manages_tokens_and_only_its_own(world):
    client, con, boss, friend = world
    made = create(client, con, friend)
    client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
    assert client.delete(f"/api/tokens/{made['id']}").status_code == 404  # o de outra conta é como se não existisse
    assert client.get("/api/tokens").json()["tokens"] == []
    for body, msg in (({"name": "  "}, "nome"), ({"name": "x", "days": 7}, "validade"),
                      ({"name": "x", "scope": "colecao"}, "escopo")):
        r = client.post("/api/tokens", json=body)
        assert r.status_code == 400 and msg in r.json()["detail"]
    for i in range(auth.TOKEN_LIMIT):
        assert client.post("/api/tokens", json={"name": f"t{i}"}).status_code == 201
    full = client.post("/api/tokens", json={"name": "um a mais"})
    assert full.status_code == 400 and "Revogue" in full.json()["detail"]
    # o cookie e o token juntos: vale o token, e ele não cria outro token
    client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
    assert client.post("/api/tokens", json={"name": "x"}, headers=bearer(made["token"])).status_code == 403


def test_the_admin_token_has_no_admin_powers(world, settings):
    client, con, boss, friend = world
    made = create(client, con, boss)
    r = client.get("/api/admin/users", headers=bearer(made["token"]))
    assert r.status_code == 403  # a barreira de fora: o admin não está no escopo
    # e a de dentro: com um token na mão, o dono não é administrador nem se uma rota do escopo perguntar
    assert auth.is_admin(con, settings, boss)
    token = auth.CURRENT.set(auth.Viewer(boss, boss.id, "bichinho"))
    try:
        assert not auth.is_admin(con, settings, boss)
    finally:
        auth.CURRENT.reset(token)


def test_the_schema_77_database_gains_the_tokens_table(tmp_path):
    path = tmp_path / "antigo.db"
    con = db.connect(path)
    con.executescript("DROP TABLE api_tokens; PRAGMA user_version = 77;")
    con.close()
    con = db.connect(path)
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
    cols = {r[1] for r in con.execute("PRAGMA table_info(api_tokens)")}
    assert {"user_id", "name", "token_hash", "scope", "expires_at", "last_used"} <= cols
    with sqlite3.connect(path) as raw:  # a conta excluída leva os tokens junto
        raw.execute("PRAGMA foreign_keys = ON")
        user = auth.upsert_user(con, "x@teste.dev", "X")
        auth.new_token(con, user.id, "t", "bichinho", 30)
        raw.execute("DELETE FROM users WHERE id = ?", (user.id,))
    assert con.execute("SELECT COUNT(*) FROM api_tokens").fetchone()[0] == 0


def test_the_diary_marks_what_the_owner_did_by_token_and_nothing_else(world):
    client, con, boss, friend = world
    made = create(client, con, friend)
    born = client.post("/api/pet", json={"name": "Musgo"}, headers=bearer(made["token"]))  # o ovo do rancho, pelo token
    assert born.status_code == 201, born.text
    client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
    assert client.post("/api/pet", json={"name": "Brasa"}).status_code == 201  # o dono, pela página
    boss_pet = client.get("/api/pet").json()["pet"]["id"]
    client.cookies.clear()
    # pelo token, a amiga torce pelo bichinho do dono: a linha cai no diário dele, sem a marca
    assert client.post(f"/api/pet/{boss_pet}/cheer", headers=bearer(made["token"])).status_code < 400

    def diary(user):
        client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))
        out = client.get("/api/pet").json()["diary"]
        client.cookies.clear()
        return out

    mine = diary(friend)
    assert mine and all(e["api"] for e in mine), mine  # nasceu pelo token: tudo o que a chamada gravou leva a marca
    theirs = diary(boss)
    assert len(theirs) >= 2 and not any(e["api"] for e in theirs), theirs  # a torcida da amiga não denuncia o programa
    # olhar pelo token (GET) não marca nada, e a página do dono também não
    client.get("/api/pet", headers=bearer(made["token"]))
    client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
    client.post("/api/pet/act", json={"action": "comer", "arg": "racao"})
    client.cookies.clear()
    marks = [e["api"] for e in diary(friend)]
    assert marks.count(False) == len(marks) - len(mine), marks  # as linhas novas, da página, sem a marca


def test_the_schema_78_database_gains_the_diary_mark(tmp_path):
    path = tmp_path / "antigo.db"
    con = db.connect(path)
    con.executescript("ALTER TABLE pet_events DROP COLUMN via; PRAGMA user_version = 78;")
    con.close()
    con = db.connect(path)
    assert "via" in {r[1] for r in con.execute("PRAGMA table_info(pet_events)")}


def test_what_the_time_played_by_itself_never_carries_the_mark(world, monkeypatch):
    """O boletim da defesa (e tudo o que a conta do tempo grava) é o tempo jogando: quando uma ação por token faz a conta
    andar, a linha da ação leva a marca e o boletim, não."""
    client, con, boss, friend = world
    made = create(client, con, friend)
    assert client.post("/api/pet", json={"name": "Musgo"}, headers=bearer(made["token"])).status_code == 201
    pet_id = con.execute("SELECT id FROM pets WHERE user_id = ?", (friend.id,)).fetchone()[0]
    with con:  # bem cuidado, para obedecer e defender
        state = json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (pet_id,)).fetchone()[0])
        state.update(food=90.0, energy=100.0, joy=90.0, spoil=80.0, respect=80.0)
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state), pet_id))
    assert client.post("/api/pet/act", json={"action": "ir", "arg": "praca"}, headers=bearer(made["token"])).status_code < 400
    import time as clock  # uma hora se passou na praça (a defesa é ao vivo: o relógio do servidor anda, não o da conta)
    real = clock.time()
    monkeypatch.setattr(clock, "time", lambda: real + 3600)
    assert client.post("/api/pet/act", json={"action": "carinho"}, headers=bearer(made["token"])).status_code < 400
    rows = con.execute("SELECT kind, via FROM pet_events WHERE pet_id = ? AND kind = 'report'", (pet_id,)).fetchall()
    assert rows and all(r["via"] is None for r in rows)
    assert con.execute("SELECT COUNT(*) FROM pet_events WHERE pet_id = ? AND via = 'api'", (pet_id,)).fetchone()[0] > 0


def test_the_token_sees_the_residents_rest_and_the_feira_return(world):
    """A sugestão #42 e a feira esquecida (07/12/2026) pelo token: a energia do morador e as horas do descanso descem no
    `GET /api/pet`, e o bichinho esquecido na feira volta sozinho quando o programa olha."""
    import time
    from cardline import pet as pet_mod
    client, con, boss, friend = world
    made = create(client, con, friend)
    now = time.time()
    main = pet_mod.hatch(con, friend.id, None, "Musgo", now=now - 10)
    with con:
        cur = con.execute("INSERT INTO pets(user_id, name, game, run_id, element, seed, born_at, state, updated_at, place, stash)"
                          " SELECT user_id, 'Faísca', game, run_id, 'brasa', seed + 1, born_at, state, updated_at, 'rancho', ? FROM pets WHERE id = ?",
                          (pet_mod._iso(now), main))
    r = client.post("/api/pet/act", json={"action": "morador", "arg": f"por:{cur.lastrowid}"}, headers=bearer(made["token"]))
    assert r.status_code == 200, r.text
    st = json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (cur.lastrowid,)).fetchone()[0])
    st["energy"], st["job"]["at"] = 0.0, now - 4 * 3600
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), cur.lastrowid))
    res = client.get("/api/pet", headers=bearer(made["token"])).json()["pet"]["residents"]
    assert res["rest_h"] == 8.0 and 49 <= res["list"][0]["energy"] <= 51
    # a feira: vai pelo token, fica esquecida e volta sozinha para o rancho
    assert client.post("/api/pet/act", json={"action": "ir", "arg": "feira"}, headers=bearer(made["token"])).status_code == 200
    st = json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (main,)).fetchone()[0])
    assert st["shopping"]["from"] == "rancho"
    st["shopping"]["at"] = st["stay"]["at"] = time.time() - 31 * 60
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), main))
    assert client.get("/api/pet", headers=bearer(made["token"])).json()["pet"]["place"] == "rancho"


def test_the_token_sees_the_quality_and_assimilates_a_legendary(world):
    """A qualidade dos atributos e a assimilação (07/12/2026) pelo token do escopo bichinho: o baú mostra a qualidade e o
    que dá para assimilar, e a ação passa pela mesma rota da página."""
    from cardline import pet, petgear
    client, con, boss, friend = world
    pid = pet.hatch(con, friend.id, None, "Musgo")
    with con:
        ids = []
        for seed, q in ((11, 0), (12, 100)):
            item = petgear.uniquify({"kind": "botas", "shape": 0, "rarity": "lendario", "level": 30, "element": None, "seed": seed})
            ids.append(petgear.add(con, friend.id, item, "teste", 0))
            con.execute("UPDATE pet_gear SET quality = ? WHERE id = ?", (json.dumps(dict.fromkeys(petgear.STATS, q)), ids[-1]))
        petgear.give(con, friend.id, "po", 10_000)
        petgear.give(con, friend.id, "cristal", 5)
        st = json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (pid,)).fetchone()[0])
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st | {"coins": 1_000_000}), pid))
    token = create(client, con, friend)["token"]
    gear = client.get("/api/pet/gear", headers=bearer(token)).json()
    mine = next(i for i in gear["items"] if i["id"] == ids[0])
    assert mine["quality"]["overall"] == 0 and mine["assimilate"] and all(b["quality"] == 0 for b in mine["bonus"])
    opt = mine["assimilate"][0]
    r = client.post("/api/pet/act", headers=bearer(token), json={"action": "assimilar", "arg": f"{ids[0]}:{opt['donor']}:{opt['stat']}"})
    assert r.status_code == 200, r.text
    assert "assimilado" in r.json()["result"]["text"]
    assert petgear.quality_of(petgear.own(con, friend.id, ids[0]))[opt["stat"]] == 100
    assert not con.execute("SELECT 1 FROM pet_gear WHERE id = ?", (opt["donor"],)).fetchone()


def test_the_token_buys_and_drinks_the_elixirs_of_the_mold_and_of_forgetting(world):
    """Os elixires do refazer (14/12/2026) pelo token: a feira lista os três, a compra e os dois goles passam pela rota da
    página, e a ficha traz a prévia do molde e o elixir da árvore."""
    from cardline import pet, petshop
    client, con, boss, friend = world
    pid = pet.hatch(con, friend.id, None, "Musgo")
    with con:
        st = json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (pid,)).fetchone()[0])
        st["stats"]["forca"] += 50
        st.update(coins=1_000_000, place="feira", food=90.0, energy=100.0, joy=90.0, spoil=80.0, respect=80.0)
        con.execute("UPDATE pets SET state = ?, place = 'feira' WHERE id = ?", (json.dumps(st), pid))
    token = create(client, con, friend)["token"]
    market = client.get("/api/pet/feira", headers=bearer(token)).json()
    assert {x["key"] for x in market["elixirs"]} == {petshop.ELIXIR, petshop.MOLDE, petshop.ESQUECER}
    for key in (petshop.MOLDE, petshop.ESQUECER):
        r = client.post("/api/pet/act", headers=bearer(token), json={"action": "elixir", "arg": key})
        assert r.status_code == 200, r.text
    view = client.get("/api/pet", headers=bearer(token)).json()["pet"]
    assert view["molde"]["have"] == 1 and view["molde"]["units"] > 0 and view["talents"]["respec"]["have"] == 1
    r = client.post("/api/pet/act", headers=bearer(token), json={"action": "molde", "arg": "vida:1"})
    assert r.status_code == 200, r.text
    after = client.get("/api/pet", headers=bearer(token)).json()["pet"]
    assert {x["key"]: x["invested"] for x in after["molde"]["stats"]}["forca"] == 0 and after["molde"]["have"] == 0


def test_the_token_reads_and_sends_to_the_suggestion_box_and_nothing_more(world):
    client, con, boss, friend = world
    made = create(client, con, friend)
    h = bearer(made["token"])
    text = "Deixar o agente avisar quando a defesa cair de nível"
    sent = client.post("/api/ideas", json={"text": text}, headers=h)
    # o valor atravessa o fio: a ideia é da amiga dona do token, vai para a caixa e volta na leitura
    assert sent.status_code == 201 and sent.json()["ideas"][0]["text"] == text and sent.json()["ideas"][0]["mine"]
    assert con.execute("SELECT user_id FROM ideas").fetchone()[0] == friend.id
    box = client.get("/api/ideas", headers=h).json()
    assert [i["text"] for i in box["ideas"]] == [text] and box["left_today"] == box["limits"]["day"] - 1
    assert client.post("/api/ideas", json={"text": "curta"}, headers=h).status_code == 400
    # votar, decidir e apagar ficam na página
    idea = box["ideas"][0]["id"]
    assert client.post(f"/api/ideas/{idea}/vote", json={"up": True}, headers=h).status_code == 403
    assert client.patch(f"/api/ideas/{idea}", json={"status": "feita", "reply": ""}, headers=h).status_code == 403
    assert client.delete(f"/api/ideas/{idea}", headers=h).status_code == 403
    # e o token do dono não decide nada: não é administrador com um token na mão
    owner = bearer(create(client, con, boss)["token"])
    assert client.get("/api/ideas", headers=owner).json()["admin"] is False
    assert client.patch(f"/api/ideas/{idea}", json={"status": "feita", "reply": ""}, headers=owner).status_code == 403


def test_the_admin_pauses_the_test_bots_and_a_bot_token_reads_the_signal(world, settings):
    """O sinal atravessa o fio: o admin muda pela página, o token da conta de teste lê, e só o admin escreve."""
    client, con, boss, friend = world
    bot = create(client, con, friend, scope="bichinho", days=30)["token"]
    r = client.get("/api/bots/estado", headers=bearer(bot))
    assert r.status_code == 200 and r.json() == {"pausado": False}  # começa jogando

    client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
    assert client.put("/api/admin/bots", json={"pausado": True}).json() == {"pausado": True}
    client.cookies.clear()
    assert client.get("/api/bots/estado", headers=bearer(bot)).json() == {"pausado": True}

    assert client.put("/api/admin/bots", json={"pausado": False}, headers=bearer(bot)).status_code == 403  # o token não escreve
    client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
    assert client.put("/api/admin/bots", json={"pausado": False}).status_code == 403  # conta comum também não
    assert client.get("/api/bots/estado").json() == {"pausado": True}
    client.cookies.clear()

    client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
    assert client.put("/api/admin/bots", json={"pausado": False}).json() == {"pausado": False}
    client.cookies.clear()
    assert client.get("/api/bots/estado", headers=bearer(bot)).json() == {"pausado": False}
    assert client.get("/api/bots/estado").status_code == 401  # sem token nem sessão, não lê
