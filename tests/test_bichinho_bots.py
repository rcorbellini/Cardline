"""As contas sintéticas do bichinho (scripts/bichinho_contas.py) e o controle delas (scripts/bichinho_jogar.py): as
contas nascem uma vez, abertas e fora dos rankings, e o jogador só passa pelas rotas do jogo, com o token de acesso dele (escopo bichinho)."""

from __future__ import annotations

import importlib.util
import json
import random
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas
SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def script(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def game(tmp_path, monkeypatch):
    """O app de verdade, em memória: o `call` do jogador fala com ele pelo TestClient, com o token da conta."""
    contas, jogar = script("bichinho_contas"), script("bichinho_jogar")
    settings = Settings(root=tmp_path)
    with TestClient(create_app(settings)) as client:
        con = db.connect(settings.db_path)
        bots = contas.create(con, False, "http://teste", {})
        path = tmp_path / "bots" / "contas.json"
        path.parent.mkdir()
        path.write_text(json.dumps(bots))

        def call(bot, method, route, body=None):
            if not jogar.ALLOWED.match(route.split("?")[0]):
                raise SystemExit("rota de fora do jogo")
            r = client.request(method, route, json=body if method != "GET" else None,
                               headers={"Authorization": f"Bearer {bot['token']}"})
            if r.status_code >= 400:
                raise jogar.GameError(r.status_code, r.json().get("detail", ""))
            return r.json()

        monkeypatch.setattr(jogar, "call", call)
        monkeypatch.setattr(jogar.time, "sleep", lambda s: None)
        yield {"con": con, "contas": contas, "jogar": jogar, "bots": bots, "path": path}


def test_the_three_accounts_are_born_once_open_and_out_of_the_rankings(game):
    con, contas, bots = game["con"], game["contas"], game["bots"]
    assert {b["build"] for b in bots.values()} == {"tanque", "arcano", "golpe"}
    assert len({b["element"] for b in bots.values()}) == 3
    for key, bot in bots.items():
        row = con.execute("SELECT handle, public, ranked, plan FROM users WHERE id = ?", (bot["user_id"],)).fetchone()
        assert (row["handle"], row["public"], row["ranked"]) == (contas.BOTS[key]["handle"], 1, 0)
        assert "bot" not in (row["handle"] + auth.get_user(con, bot["user_id"]).name).lower()  # não dá para ver que é sintética
        user, scope = auth.token_user(con, bot["token"])
        assert (user.id, scope) == (bot["user_id"], "bichinho")
    again = contas.create(con, False, "http://teste", bots)  # rodar de novo não cria outra conta nem troca o token
    assert {k: (b["user_id"], b["token"]) for k, b in again.items()} == {k: (b["user_id"], b["token"]) for k, b in bots.items()}
    fresh = contas.create(con, True, "http://teste", bots)
    assert fresh["tanque"]["token"] != bots["tanque"]["token"]
    assert auth.token_user(con, bots["tanque"]["token"]) is None  # o antigo para de valer: um token só por conta
    # o arquivo de antes guardava a sessão do cookie: vira token, e a sessão morre
    old = auth.new_session(con, bots["golpe"]["user_id"])
    moved = contas.create(con, False, "http://teste", {**fresh, "golpe": {**fresh["golpe"], "token": old}})
    assert moved["golpe"]["token"].startswith(auth.TOKEN_PREFIX) and auth.session_user(con, old) is None


def test_the_player_hatches_cares_trains_and_reads_the_panel(game):
    jogar = game["jogar"]
    bot = jogar.load("tanque", game["path"])
    empty = jogar.collect(bot)
    assert empty["bichinho"] is None and "ovo" in empty["dica"]
    jogar.act(bot, "POST", "/api/pet", {"name": "Musgo"})
    jogar.act(bot, "POST", "/api/pet/act", {"action": "comer", "arg": "racao"})
    res = jogar.train(bot, "vida", False, random.Random(1))
    assert res.get("did") == "teima" or 0 <= res["nota"] <= 1
    panel = jogar.collect(bot)
    b = panel["bichinho"]
    assert b["nome"] == "Musgo" and set(b["forcas"]) == {"vida", "forca", "inteligencia", "destreza", "velocidade", "defesa"}
    assert panel["bau"]["maximo"] and panel["recursos"]["moedas"] is not None
    assert "sprite" not in json.dumps(panel) and "palette" not in json.dumps(panel)  # sem os desenhos
    assert "Musgo" in jogar.text(panel)
    jogar.history(bot, panel)
    log = (game["path"].parent / "tanque" / "acoes.jsonl").read_text().splitlines()
    assert [json.loads(x)["route"] for x in log][:2] == ["/api/pet", "/api/pet/act"]
    assert (game["path"].parent / "tanque" / "historico.jsonl").exists()


def test_the_player_only_reaches_the_game_routes(game):
    jogar = game["jogar"]
    for route in ("/api/pet", "/api/pet/act", "/api/pet/12/battle", "/api/pet/reuniao/oferenda", "/api/notifications"):
        assert jogar.ALLOWED.match(route)
    for route in ("/api/admin/stats", "/api/ideas", "/api/runs", "/api/profile", "/api/collection", "/api/pet/../admin"):
        assert not jogar.ALLOWED.match(route)


def test_the_human_hand_does_not_choose_the_score(game):
    jogar, rng = game["jogar"], random.Random(7)
    easy = [jogar.hand_score(1.0, rng) for _ in range(400)]
    hard = [jogar.hand_score(0.0, rng) for _ in range(400)]
    assert all(0 <= s <= 1 for s in easy + hard)
    assert .4 < sum(hard) / 400 < .5 and .85 < sum(easy) / 400 < .92
    assert sum(s >= .99 for s in easy) < 160  # nem o jogo fácil sai sempre perfeito
