"""Nos testes, as requisições entram como o administrador (sem passar pelo Google), a não ser nos testes de
contas (marcados com `contas`), que usam as sessões de verdade."""

import pytest

from cardline import auth


def pytest_configure(config):
    config.addinivalue_line("markers", "contas: usa o login de verdade (sem entrar automaticamente)")


@pytest.fixture(autouse=True)
def logged_in(request, monkeypatch):
    if request.node.get_closest_marker("contas"):
        return

    def as_admin(con, settings, token):
        user = auth.admin(con, settings) or auth.upsert_user(con, "teste@cardline.local")
        auth.adopt(con, settings)  # o que os testes criaram sem dono fica com ele
        return user

    monkeypatch.setattr(auth, "request_user", as_admin)


@pytest.fixture(autouse=True)
def isolate_pet_metrics():
    # Cada teste usa seu próprio banco e suas próprias contas.
    from cardline import petmetrics
    petmetrics.drop_pending()


@pytest.fixture(autouse=True)
def isolate_live_fights():
    # A luta ao vivo guarda na memória do processo os ciclos abertos da Arena, as versões e as reprises: cada teste tem o
    # banco dele, e os números das lutas se repetem entre bancos.
    from cardline import pet, petlive
    pet.ARENA_LIVE.clear()
    petlive._VER.clear()
    petlive._REPLAYS.clear()
    petlive.LOOKS.clear()
    yield
    pet.ARENA_LIVE.clear()


@pytest.fixture(autouse=True)
def isolate_boss_sessions():
    # As sessões de chefão do painel ficam na memória do processo (a agenda dos chefões as lê de lá): cada teste tem o banco dele.
    from cardline import petsessions
    petsessions.clear()
    yield
    petsessions.clear()
