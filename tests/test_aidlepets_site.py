"""O bichinho no domínio próprio: o mesmo código aberto como o aidlepets (`cardline serve --site aidlepets`), no mesmo banco
do cardline, e o cardline sem o bichinho na página (`pets_on_aidlepets`)."""
import pytest
from fastapi.testclient import TestClient

from cardline import pipeline
from cardline.config import Settings, for_site
from cardline.server import PET_ROUTES, create_app


@pytest.fixture
def no_network(monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-12-22"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-12-22"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)


def test_the_aidlepets_process_is_the_same_install_with_its_own_address(tmp_path):
    base = Settings(root=tmp_path, public_url="https://cardline.com.br", aidlepets_url="https://aidlepets.com",
                    pets_on_aidlepets=True)
    assert for_site(base, "cardline") is base
    pets = for_site(base, "aidlepets")
    # o mesmo banco e as mesmas pastas (a conta é uma só), o login do Google voltando para o aidlepets
    assert pets.db_path == base.db_path and pets.public_url == "https://aidlepets.com"
    # e ele nunca se acha "sem o bichinho": é onde o bichinho mora
    assert pets.site == "aidlepets" and not pets.pets_on_aidlepets
    with pytest.raises(SystemExit):
        for_site(base, "outro")


def test_the_pet_routes_are_the_ones_the_tunnel_sends_to_aidlepets():
    for path in ("/api/pet", "/api/pet/act", "/api/pet/ao-vivo", "/api/pet-chat", "/api/pet-chat/12/items/3", "/api/ideas",
                 "/api/ideas/4", "/api/bots/estado"):
        assert PET_ROUTES.fullmatch(path), path
    # o resto do cardline, os avisos do sino (das duas páginas) e as contas ficam onde chegaram
    for path in ("/api/petx", "/api/runs", "/api/notifications", "/api/auth/me", "/api/pets", "/api/bots"):
        assert not PET_ROUTES.fullmatch(path), path


def test_aidlepets_opens_only_the_pet_and_keeps_the_bots_on_the_cardline_address(tmp_path, monkeypatch, no_network):
    recovered = []
    monkeypatch.setattr(pipeline, "recover_interrupted", lambda s: recovered.append(s))
    settings = for_site(Settings(root=tmp_path, public_url="https://cardline.com.br", aidlepets_url="https://aidlepets.com"),
                        "aidlepets")
    with TestClient(create_app(settings)) as client:
        page = client.get("/")
        assert 'data-site="aidlepets"' in page.text and "<title>aidlepets</title>" in page.text
        assert client.get("/api/meta").json()["site"] == "aidlepets"

        def via(host, path):
            return client.get(path, headers={"cf-visitor": '{"scheme":"https"}', "host": host}, follow_redirects=False)

        # a regra do túnel traz as rotas do bichinho que chegam pelo cardline.com.br: ficam aqui, sem redirecionar
        assert via("cardline.com.br", "/api/bots/estado").status_code != 308
        # o resto vai para o endereço do aidlepets, como o cardline faz com um domínio antigo
        r = via("cardline.com.br", "/")
        assert r.status_code == 308 and r.headers["location"] == "https://aidlepets.com/"
    # a pipeline interrompida é do cardline: o processo do aidlepets não mexe nela
    assert recovered == []


def test_cardline_without_the_pet_points_the_page_to_aidlepets(tmp_path, no_network):
    settings = Settings(root=tmp_path, aidlepets_url="https://aidlepets.com/", pets_on_aidlepets=True)
    with TestClient(create_app(settings)) as client:
        meta = client.get("/api/meta").json()
        assert meta["site"] == "cardline" and meta["pets_url"] == "https://aidlepets.com"
        assert "data-site=" not in client.get("/").text  # a página é a do cardline
    # sem a chave, nada muda: o bichinho continua no cardline
    with TestClient(create_app(Settings(root=tmp_path / "b", aidlepets_url="https://aidlepets.com"))) as client:
        assert client.get("/api/meta").json()["pets_url"] == ""
