"""O bichinho mudou para o aidlepets (22/12/2026): o cardline não tem mais nada dele, e o que sobrou de fora (os links, os
tokens dos bots) aponta para lá."""
import pytest
from fastapi.testclient import TestClient

from cardline.config import Settings
from cardline.server import create_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-12-22"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-12-22"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    with TestClient(create_app(Settings(root=tmp_path))) as c:
        yield c


def test_the_page_points_the_pet_links_to_aidlepets(client):
    # os links do bichinho que sobraram (os avisos antigos, os favoritos) abrem no aidlepets
    assert client.get("/api/meta").json()["pets_url"] == "https://aidlepets.com"


def test_the_pet_routes_are_gone_and_the_bots_tokens_point_to_aidlepets(client):
    # pelo endereço do cardline, as rotas do bichinho vão para o aidlepets na regra do túnel: aqui elas não existem mais
    for path in ("/api/pet", "/api/pet/openapi", "/api/pet-chat", "/api/ideas", "/api/bots/estado", "/api/tokens"):
        assert client.get(path).status_code == 404, path
    # um bot que chega aqui com o token (fora da regra do túnel) sabe para onde ir
    r = client.get("/api/runs", headers={"Authorization": "Bearer cl_qualquer"})
    assert r.status_code == 401 and "aidlepets.com" in r.json()["detail"]
