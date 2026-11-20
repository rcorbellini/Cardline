import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, ideas
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas  # sessões de verdade: sem o administrador de padrão


@pytest.fixture
def settings(tmp_path):
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


@pytest.fixture
def people(settings):
    """O administrador (dono do cardline) e duas contas comuns."""
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    ana = auth.upsert_user(con, "ana@teste.dev", "Ana Souza")
    bia = auth.upsert_user(con, "bia@teste.dev", "Bia Lima")
    return con, boss, ana, bia


def notes(con, user_id):
    return [r["text"] for r in con.execute("SELECT text FROM notifications WHERE user_id = ? ORDER BY id", (user_id,))]


def test_send_checks_the_text_and_the_daily_limit(people):
    con, boss, ana, _ = people
    with pytest.raises(ValueError, match="pelo menos 10 letras"):
        ideas.create(con, ana, "  curta  ")
    with pytest.raises(ValueError, match="até 400 caracteres"):
        ideas.create(con, ana, "x" * 401)
    # espaços sobrando não contam: a ideia é guardada com um espaço só entre as palavras
    idea = ideas.create(con, ana, "Queria   poder   trocar   o   baú\nde lugar no rancho")
    assert con.execute("SELECT text FROM ideas WHERE id = ?", (idea,)).fetchone()[0] == "Queria poder trocar o baú de lugar no rancho"
    for n in range(ideas.DAY_MAX - 1):
        ideas.create(con, ana, f"Mais uma ideia número {n} para a caixa")
    with pytest.raises(ValueError, match="Volte amanhã"):
        ideas.create(con, ana, "Mais uma que não cabe hoje, passou do limite")
    # o limite é de cada conta: a outra ainda manda
    ideas.create(con, people[3], "Uma ideia da outra conta, que ainda cabe")


def test_vote_toggles_and_switches_one_vote_per_person(people):
    con, boss, ana, bia = people
    idea = ideas.create(con, ana, "Deixar o bichinho dormir mais cedo à noite")
    ideas.vote(con, bia, idea, True)
    ideas.vote(con, boss, idea, False)
    row = ideas.view(con, bia, False)["ideas"][0]
    assert (row["up"], row["down"], row["vote"]) == (1, 1, True)
    ideas.vote(con, bia, idea, True)  # o mesmo voto de novo tira
    assert ideas.view(con, bia, False)["ideas"][0]["vote"] is None
    ideas.vote(con, bia, idea, False)  # trocar muda o voto, não soma outro
    row = ideas.view(con, bia, False)["ideas"][0]
    assert (row["up"], row["down"], row["vote"]) == (0, 2, False)  # o administrador também disse não gostei
    with pytest.raises(LookupError, match="não está mais na caixa"):
        ideas.vote(con, bia, 999, True)


def test_view_orders_by_votes_or_by_newest_and_shows_who_is_who(people):
    con, boss, ana, bia = people
    old = ideas.create(con, ana, "A primeira ideia que a Ana mandou para a caixa")
    new = ideas.create(con, bia, "A segunda ideia, que a Bia mandou depois da Ana")
    ideas.vote(con, boss, new, True)
    ideas.vote(con, ana, new, True)
    assert [x["id"] for x in ideas.view(con, ana, False)["ideas"]] == [new, old]
    assert [x["id"] for x in ideas.view(con, ana, False, "novas")["ideas"]] == [new, old]
    assert [x["id"] for x in ideas.view(con, ana, False, "votos")["ideas"]] == [new, old]
    mine = {x["id"]: x for x in ideas.view(con, ana, False)["ideas"]}
    assert mine[old]["mine"] and mine[old]["can_delete"] and not mine[new]["can_delete"]
    assert mine[new]["vote"] is True and mine[old]["vote"] is None
    # o nome aparece, o e-mail não
    assert mine[new]["user"]["name"] == "Bia Lima" and "email" not in str(mine[new]["user"])
    assert "bia@teste.dev" not in str(ideas.view(con, ana, False))


def test_only_the_admin_decides_and_the_author_gets_a_notice(people):
    con, boss, ana, bia = people
    idea = ideas.create(con, ana, "Um botão para repetir o último passeio do bichinho")
    with pytest.raises(ValueError, match="status da lista"):
        ideas.decide(con, boss, idea, "talvez", "")
    ideas.decide(con, boss, idea, "fazer", "Analisamos e decidimos implantar um atalho na tela do bichinho.")
    row = ideas.view(con, bia, False)["ideas"][0]
    assert row["status"] == "fazer" and row["status_label"] == "Vamos fazer"
    assert row["reply"].startswith("Analisamos") and row["replied_at"]
    assert notes(con, ana.id) == ["A equipe respondeu sua sugestão: vamos fazer."]
    # a mesma decisão de novo não avisa outra vez
    ideas.decide(con, boss, idea, "fazer", "Analisamos e decidimos implantar um atalho na tela do bichinho.")
    assert len(notes(con, ana.id)) == 1
    # a resposta depois de feita: a equipe muda, e a data muda com ela
    ideas.decide(con, boss, idea, "feita", "Pronto: o atalho está no rancho.")
    assert len(notes(con, ana.id)) == 2


def test_the_admin_answering_his_own_idea_gets_no_notice(people):
    con, boss, *_ = people
    idea = ideas.create(con, boss, "Ideia da própria equipe, anotada para não esquecer")
    ideas.decide(con, boss, idea, "analise", "Vamos olhar com calma.")
    assert notes(con, boss.id) == []


def test_delete_is_the_author_only_while_the_queue_holds_it(people):
    con, boss, ana, bia = people
    idea = ideas.create(con, ana, "Uma ideia que a Ana pode apagar enquanto está na fila")
    with pytest.raises(LookupError):
        ideas.delete(con, bia, idea, False)  # a de outra conta não é dela
    ideas.delete(con, ana, idea, False)
    assert ideas.view(con, ana, False)["ideas"] == []

    decided = ideas.create(con, ana, "Uma ideia que a equipe já respondeu e que fica")
    ideas.decide(con, boss, decided, "nao", "Não vamos fazer: o jogo já tem essa função.")
    with pytest.raises(ValueError, match="fica na caixa"):
        ideas.delete(con, ana, decided, False)
    ideas.delete(con, boss, decided, True)  # o administrador apaga qualquer uma
    assert ideas.view(con, ana, False)["ideas"] == []


def test_the_routes_need_a_login_and_only_the_admin_decides(settings, people):
    con, boss, ana, _ = people
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/ideas").status_code == 401  # quem não entrou não vê a caixa
        client.cookies.set(auth.COOKIE, auth.new_session(con, ana.id))
        r = client.post("/api/ideas", json={"text": "Mandar uma ideia pela rota da caixa de sugestões"})
        assert r.status_code == 201 and r.json()["ideas"][0]["mine"] is True and r.json()["admin"] is False
        idea = r.json()["ideas"][0]["id"]
        assert client.post(f"/api/ideas/{idea}/vote", json={"up": True}).json()["ideas"][0]["vote"] is True
        assert client.patch(f"/api/ideas/{idea}", json={"status": "fazer", "reply": "Não deveria"}).status_code == 403
        assert client.post("/api/ideas", json={"text": "curta"}).status_code == 400
        assert client.post(f"/api/ideas/{idea + 50}/vote", json={"up": False}).status_code == 404
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        assert client.get("/api/ideas").json()["admin"] is True
        r = client.patch(f"/api/ideas/{idea}", json={"status": "feita", "reply": "Feito e no ar."})
        assert r.status_code == 200 and r.json()["ideas"][0]["status_label"] == "Feita"
        assert notes(con, ana.id) == ["A equipe respondeu sua sugestão: feita."]


def test_a_database_from_before_the_box_gets_the_tables(tmp_path):
    """Um banco do esquema 59 (antes da caixa) ganha as tabelas ao subir."""
    path = tmp_path / "antigo.db"
    con = db.connect(path)
    con.execute("DROP TABLE idea_votes")
    con.execute("DROP TABLE ideas")
    con.execute("PRAGMA user_version = 59")
    con.commit()
    con.close()
    con = db.connect(path)
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
    cols = {r[1] for r in con.execute("PRAGMA table_info(ideas)")}
    assert {"user_id", "text", "status", "reply", "replied_at", "created_at", "updated_at"} <= cols
    assert {r[1] for r in con.execute("PRAGMA table_info(idea_votes)")} == {"idea_id", "user_id", "up"}


def test_deleting_the_account_takes_its_ideas_and_votes_but_not_the_others(settings, people):
    """Quem sai leva as sugestões e os votos dela; a sugestão de outra conta fica, sem o voto dela."""
    from cardline import accounts
    con, boss, ana, bia = people
    gone = ideas.create(con, ana, "Uma ideia da Ana, que vai com a conta dela")
    kept = ideas.create(con, bia, "Uma ideia da Bia, que continua na caixa")
    ideas.vote(con, ana, kept, True)
    ideas.vote(con, bia, gone, False)
    accounts.delete(settings, con, ana.id)
    left = ideas.view(con, bia, False)["ideas"]
    assert [x["id"] for x in left] == [kept] and (left[0]["up"], left[0]["down"]) == (0, 0)
    assert con.execute("SELECT COUNT(*) FROM idea_votes WHERE user_id = ?", (ana.id,)).fetchone()[0] == 0
