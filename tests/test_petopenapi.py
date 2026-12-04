"""O contrato das automações do bichinho (petopenapi, 04/12/2026): o OpenAPI que o token lê para saber o que fazer. Os
testes barram o contrato velho: rota do escopo sem texto, ação do `pet.act` fora do catálogo, número do boletim sem
descrição e o arquivo do git diferente do que o código gera."""

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pet, petopenapi
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-12-04"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-12-04"))
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


@pytest.fixture
def app(settings):
    return create_app(settings)


def test_every_route_the_token_reaches_says_what_it_does_and_when(app):
    reach = petopenapi.routes(app)
    assert ("POST", "/api/pet/act") in reach and ("GET", "/api/notifications") in reach
    assert [r for r in reach if r not in petopenapi.GUIDE] == [], "rota do escopo sem texto em petopenapi.GUIDE"
    assert [r for r in petopenapi.GUIDE if r not in reach] == [], "texto de rota que não existe mais (ou saiu do escopo)"
    doc = petopenapi.spec(app)
    assert all(not p.startswith(("/api/admin", "/api/tokens", "/api/auth", "/api/collection")) for p in doc["paths"])
    for path, ops in doc["paths"].items():
        for method, op in ops.items():
            assert op["summary"] and op["description"] and op["tags"], (method, path)


def test_every_action_the_pet_understands_is_in_the_catalog():
    """A ação nova do `pet.act` (um `action == "..."`) precisa entrar no catálogo, com o formato do `arg`."""
    src = (ROOT / "cardline" / "pet.py").read_text()
    names = set(re.findall(r'action == "(\w+)"', src))
    for group in re.findall(r"action in \(([^)]*)\)", src):
        names |= set(re.findall(r'"(\w+)"', group))
    assert names == set(petopenapi.ACTIONS), (sorted(names - set(petopenapi.ACTIONS)), sorted(set(petopenapi.ACTIONS) - names))


def test_the_contract_in_git_is_the_one_the_code_serves(app):
    """`docs/openapi-bichinho.json` é o contrato revisado: mudou o jogo, rode `scripts/openapi_bichinho.py`, revise o diff
    e suba a VERSION."""
    served = json.loads(json.dumps(petopenapi.spec(app), ensure_ascii=False))
    saved = json.loads((ROOT / "docs" / "openapi-bichinho.json").read_text())
    assert served == saved, "o contrato mudou: revise cardline/petopenapi.py, suba a VERSION e rode scripts/openapi_bichinho.py"


def test_the_token_reads_the_contract_and_the_automatic_docs_are_gone(settings):
    con = db.connect(settings.db_path)
    user = auth.upsert_user(con, "amiga@teste.dev", "Amiga Souza")
    token, _ = auth.new_token(con, user.id, "Agente", "bichinho", 30)
    with TestClient(create_app(settings)) as client:
        r = client.get(petopenapi.PATH, headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200 and r.json()["openapi"].startswith("3.") and r.json()["info"]["version"] == petopenapi.VERSION
        assert r.json()["components"]["securitySchemes"]["token"]["scheme"] == "bearer"
        assert client.get(petopenapi.PATH).status_code == 401  # sem entrar, nada
        # o /openapi.json e o /docs automáticos mostravam a todos as rotas do administrador
        assert "/api/admin" not in client.get("/openapi.json").text and "swagger" not in client.get("/docs").text.lower()
    assert pet.active(con, user.id) is None  # ler o contrato não mexe no jogo
