"""Nos testes, as requisições entram como o administrador (sem passar pelo Google), a não ser nos testes de
contas (marcados com `contas`), que usam as sessões de verdade."""

import pytest

from baterias import BATTERIES, KEYS, battery_of
from cardline import auth


def pytest_addoption(parser):
    parser.addoption("--bateria", choices=KEYS + ["todas"],
                     help="roda só os testes desta bateria (tests/baterias.py); `todas` só lista quantos caem em cada")


def pytest_configure(config):
    config.addinivalue_line("markers", "contas: usa o login de verdade (sem entrar automaticamente)")


def pytest_collection_modifyitems(config, items):
    # a esteira roda uma bateria por passo: cada teste cai em uma só, e a soma das baterias é a suíte inteira
    wanted = config.getoption("--bateria")
    if not wanted:
        return
    if wanted == "todas":
        count = {key: 0 for key in KEYS}
        for item in items:
            count[battery_of(item.nodeid)] += 1
        out = config.pluginmanager.get_plugin("terminalreporter")
        for key, title, what, _words in BATTERIES:
            out.write_line(f"{key:9} {count[key]:5}  {title}: {what}")
        config.hook.pytest_deselected(items=list(items))
        items.clear()
        return
    keep = [item for item in items if battery_of(item.nodeid) == wanted]
    config.hook.pytest_deselected(items=[item for item in items if battery_of(item.nodeid) != wanted])
    items[:] = keep


@pytest.fixture(autouse=True)
def logged_in(request, monkeypatch):
    if request.node.get_closest_marker("contas"):
        return

    def as_admin(con, settings, token):
        user = auth.admin(con, settings) or auth.upsert_user(con, "teste@cardline.local")
        auth.adopt(con, settings)  # o que os testes criaram sem dono fica com ele
        return user

    monkeypatch.setattr(auth, "request_user", as_admin)
