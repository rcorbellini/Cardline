"""O manual do jogador do bichinho (petmanual, 04/12/2026): o mesmo texto na página (Mais → Manual) e para os programas
(`GET /api/pet/manual`). Os testes barram o manual do git diferente do que o código gera, o número que não vem do jogo
e o HTML sem escapar."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pet, petgoals, petlair, petmanual, petopenapi, pettalents
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-12-04"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-12-04"))
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


def test_every_section_has_text_html_and_the_modules_it_talks_about():
    secs = petmanual.sections()
    assert len({s["key"] for s in secs}) == len(secs) >= 15
    for s in secs:
        assert s["title"] and s["summary"] and len(s["md"]) > 200, s["key"]
        assert s["html"].startswith(("<p>", "<h4>", "<ul>")) and "**" not in s["html"] and "{" not in s["md"], s["key"]
    for s in petmanual.SECTIONS:  # o --conferir olha esses arquivos: um nome errado esconderia as mudanças
        assert all((ROOT / "cardline" / f"{m}.py").exists() for m in s["sources"]), s["key"]


def test_the_numbers_come_from_the_game(monkeypatch):
    """Mudou a constante, muda o manual: o preço da máquina, o bônus do dia e a trava do grau III."""
    text = petmanual.markdown()
    assert f"{petmanual._n(petgoals.DAY_BONUS)} moedas a mais" in text
    assert "primeiro nó de atributo" in text and f"(+{pettalents.GATES['1'][1]}) abre o grau III" in text
    monkeypatch.setattr(petgoals, "DAY_BONUS", 4321)
    monkeypatch.setattr(petlair, "COMMON_FOOD", 99)
    text = petmanual.markdown()
    assert "4.321 moedas a mais" in text and "99 da comida comum do lugar" in text


def test_the_html_is_escaped_and_keeps_the_short_markdown():
    html = petmanual.to_html("Um <b>x</b> & **forte** e `cl_<x>`.\n\n### Sub\n- item *it*\n  continua\n- outro")
    assert html == ("<p>Um &lt;b&gt;x&lt;/b&gt; &amp; <b>forte</b> e <code>cl_&lt;x&gt;</code>.</p><h4>Sub</h4>"
                    "<ul><li>item <i>it</i> continua</li><li>outro</li></ul>")


def test_the_manual_in_git_is_the_one_the_code_serves():
    saved = (ROOT / "docs" / "manual-bichinho.md").read_text()
    assert saved == petmanual.markdown(), "o manual mudou: revise cardline/petmanual.py, suba a VERSION e rode scripts/manual_bichinho.py"


def test_the_page_and_the_token_read_the_manual(settings):
    con = db.connect(settings.db_path)
    user = auth.upsert_user(con, "amiga@teste.dev", "Amiga Souza")
    token, _ = auth.new_token(con, user.id, "Agente", "bichinho", 30)
    with TestClient(create_app(settings)) as client:
        assert client.get(petmanual.PATH).status_code == 401  # sem entrar, nada
        bearer = {"Authorization": f"Bearer {token}"}
        r = client.get(petmanual.PATH, headers=bearer)
        assert r.status_code == 200 and r.json()["version"] == petmanual.VERSION
        assert [s["key"] for s in r.json()["sections"]] == [s["key"] for s in petmanual.SECTIONS]
        md = client.get(petmanual.PATH, params={"formato": "md"}, headers=bearer)
        assert md.headers["content-type"].startswith("text/markdown") and md.text == petmanual.markdown()
        assert client.get(petmanual.PATH, params={"formato": "pdf"}, headers=bearer).status_code == 400
        client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))  # a página, com a sessão
        assert client.get(petmanual.PATH).json()["sections"][0]["html"]
        # o contrato aponta para o manual
        assert "/api/pet/manual" in client.get(petopenapi.PATH).json()["info"]["description"]
    assert pet.active(con, user.id) is None  # ler o manual não mexe no jogo
