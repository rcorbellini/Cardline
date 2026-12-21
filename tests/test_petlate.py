"""O fim de jogo do 6.000 (`petlate`, 21/12/2026, a proposta do dono `docs/bichinho-fim-de-jogo-6k.md`): a chave do lugar,
as levas juntas, a vaga de joia de todos (só nas levas 6.000+), a essência que muda o conjunto e a segurada no nível do
item que cai depois do 6.000."""

import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pet, petdefense, petgear, petlate, petshop
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas

T0 = 1_800_000_000.0  # na grade das rodadas (múltiplo de 100 s)
L = petdefense.LEVEL_TIME
WELL = dict(food=90.0, energy=100.0, joy=90.0, spoil=80.0, respect=80.0, health=100.0, sleep_until=0.0)
PLACE = petlate.PLACES[0]


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.petgoals.picks", lambda user_id, now, travel=True: ([], []))
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)
    monkeypatch.setattr("cardline.petreunion.live", lambda *args: None)
    settings = Settings(root=tmp_path, admin_email="ana@teste.dev")
    con = db.connect(settings.db_path)
    users = [auth.upsert_user(con, f"{n}@teste.dev", f"{n.title()} Teste") for n in ("ana", "bia", "caio")]
    for u in users:
        auth.set_profile(con, u.id, public=True)
    return settings, con, users


def patch_state(con, pet_id, **changes) -> None:
    state = json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (pet_id,)).fetchone()[0]) | changes
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state), pet_id))


def bring(con, user, name: str, level: int, at: float, place: str = PLACE) -> int:
    pid = pet.hatch(con, user.id, None, name, now=at - 10)
    patch_state(con, pid, **WELL)
    with con:
        petdefense.store(con, petdefense.load(con, user.id, place, at) | {"level": level, "best": level - 1}, at)
    pet.act(con, user.id, "ir", place, now=at)
    return pid


def walk(con, pid, now):
    row = con.execute("SELECT * FROM pets WHERE id = ?", (pid,)).fetchone()
    state = pet._open(row, now)
    with con:
        d, _ = petdefense.advance(con, row, state, now)
        pet._save(con, row, state, now)
    return d


def test_the_key_opens_at_6000_and_the_room_climbs_the_stacked_waves_together(world, monkeypatch):
    """A Ana passou do 6.000 no lugar: tem a chave e chama 2 levas juntas (3 só no 8.000). A sala dela, passando sempre, sobe
    dois níveis por rodada, e cada nível rende o prêmio dele. A Bia, abaixo do 6.000, não chama levas juntas."""
    settings, con, (ana, bia, _) = world
    seen = []
    real = petdefense.simulate

    def simulate(place, level, fighters, *args, **kwargs):
        seen.append(kwargs.get("stack", 1))
        return real(place, level, fighters, *args, **kwargs) | {"passed": True}
    monkeypatch.setattr(petdefense, "simulate", simulate)
    a = bring(con, ana, "Aninha", 6101, T0)
    assert petlate.has_key(con, ana.id, PLACE) and not petlate.has_key(con, ana.id, "praca")
    with pytest.raises(ValueError, match="1 a 2"):
        petlate.set_stack(con, ana.id, PLACE, 3, T0)
    with con:
        assert petlate.set_stack(con, ana.id, PLACE, 2, T0)["stack"] == 2
    with pytest.raises(ValueError, match="Passe do nível 6.000"):
        petlate.set_stack(con, bia.id, PLACE, 2, T0)
    before = pet._open(con.execute("SELECT * FROM pets WHERE id = ?", (a,)).fetchone(), T0)["coins"]
    d = walk(con, a, T0 + 6 * L)
    # a rodada da chegada abre sem a escolha (ela vale na próxima que a conta abrir); as outras sobem duas de uma vez
    assert 2 in seen and d["level"] >= 6101 + 2 * 4 and (d["level"] - 6101) % 2 in (0, 1)
    assert d["best"] == d["level"] - 1
    after = pet._open(con.execute("SELECT * FROM pets WHERE id = ?", (a,)).fetchone(), T0 + 6 * L)["coins"]
    assert after - before >= (d["level"] - 6101) * (1 + petdefense.COIN_TOP // 10)  # cada nível subido pagou o dele


def test_the_jewel_only_bites_waves_from_6000_and_reaches_full_strength_at_8000():
    """A trava de nível: abaixo do 6.000 o lugar é o de sempre; a joia cresce até a força cheia no 8.000."""
    j = {"key": "mare_cheia", "tier": 2}
    plain = petdefense.roster(PLACE, 5999)
    assert petdefense.stacked(PLACE, 5999, 1, j) == plain
    n = lambda lv: len(petdefense.stacked(PLACE, lv, 1, j)) / len(petdefense.roster(PLACE, lv))  # noqa: E731
    assert 1.0 < n(6500) < n(8000) and abs(n(8000) - n(8800)) < .15
    veio = petdefense.stacked(PLACE, 8000, 1, {"key": "veio", "tier": 3})
    base = petdefense.roster(PLACE, 8000)
    assert veio[0]["hp"] == pytest.approx(base[0]["hp"] * petdefense.GROWTH ** petlate.HARDER[3])
    terra = petdefense.stacked(PLACE, 8000, 1, {"key": "terra_natal", "tier": 3})
    home = pet.PLACES[PLACE]["element"]
    plain_ones = [m for m in terra if not m.get("boss")]
    assert all(m["element"] == home for m in plain_ones) and sum(m.get("immune") == home for m in plain_ones) >= len(plain_ones) // 3
    # as levas juntas: os monstrinhos dos níveis seguidos, cada nível um pouco depois
    two = petdefense.stacked(PLACE, 6500, 2)
    assert len(two) == len(petdefense.roster(PLACE, 6500)) + len(petdefense.roster(PLACE, 6501))


def test_only_key_holders_place_a_jewel_nobody_removes_it_and_only_an_equal_or_higher_grade_replaces_it_after_the_guard(world):
    settings, con, (ana, bia, caio) = world
    for u, best in ((ana, 6000), (bia, 100), (caio, 7000)):
        with con:
            petdefense.store(con, petdefense.load(con, u.id, PLACE, T0) | {"level": best + 1, "best": best}, T0)
    with con:
        petgear.give(con, ana.id, petlate.jewel_key("veio", 2), 1)
        petgear.give(con, bia.id, petlate.jewel_key("veio", 3), 1)
        petgear.give(con, caio.id, petlate.jewel_key("estandarte", 1), 1)
        petgear.give(con, caio.id, petlate.jewel_key("mare_cheia", 2), 1)
    with pytest.raises(ValueError, match="Passe do nível 6.000"):
        petlate.place_jewel(con, bia.id, PLACE, "veio", 3, T0)  # sem a chave
    with con:
        petlate.place_jewel(con, ana.id, PLACE, "veio", 2, T0)
    assert petgear.mats(con, ana.id)[petlate.jewel_key("veio", 2)] == 0  # encaixar gasta
    with pytest.raises(ValueError, match="grau igual ou maior"):
        petlate.place_jewel(con, caio.id, PLACE, "estandarte", 1, T0 + 10)
    with pytest.raises(ValueError, match="Tente depois"):
        petlate.place_jewel(con, caio.id, PLACE, "mare_cheia", 2, T0 + 10)  # a janela de quem pôs
    view = petlate.view(con, caio, caio.id, PLACE, T0 + 10)
    assert view["jewel"]["label"] == "Veio" and view["jewel"]["by"] == "@ana" and view["jewel"]["guarded"]
    with con:
        petlate.place_jewel(con, caio.id, PLACE, "mare_cheia", 2, T0 + petlate.JEWEL_GUARD + 1)
    assert petlate.jewel_at(con, PLACE, T0 + petlate.JEWEL_GUARD + 2)["key"] == "mare_cheia"
    assert petlate.jewel_at(con, PLACE, T0 + petlate.JEWEL_GUARD + 1 + petlate.JEWEL_TIME + 1) is None  # acaba sozinha


def test_the_jewel_pays_only_scarce_things_and_the_banner_only_with_two_accounts(world):
    settings, con, (ana, *_rest) = world
    mare = {"key": "mare_cheia", "tier": 3}
    got = {}
    with con:
        for lv in range(8000, 8020):
            for k, n in petlate.pay(con, ana.id, PLACE, lv, mare, 1, T0).items():
                got[k] = got.get(k, 0) + n
    frag = f"frag:{petdefense.BOSSES[PLACE]['key']}"
    assert set(got) == {frag} and got[frag] >= 20  # 1,5 por nível na força cheia
    assert petlate.pay(con, ana.id, PLACE, 5999, mare, 1, T0) == {}  # abaixo do 6.000, nada
    banner = {"key": "estandarte", "tier": 3}
    with con:
        alone = sum(sum(petlate.pay(con, ana.id, PLACE, lv, banner, 1, T0).values()) for lv in range(8000, 8100))
        together = sum(sum(petlate.pay(con, ana.id, PLACE, lv, banner, 2, T0).values()) for lv in range(8000, 8100))
    assert alone == 0 and together > 0
    assert petlate.coins_off(PLACE, 8000, {"key": "veio", "tier": 1}) and not petlate.coins_off(PLACE, 5000, {"key": "veio", "tier": 1})


def test_the_place_essence_changes_the_set_and_keeps_everything_else(world):
    """A essência do lugar muda o conjunto da peça (o lendário alto custa mais), sem mexer no nível, no refino, no efeito e
    na pedra. Sem essência bastante, nada muda."""
    settings, con, (ana, *_rest) = world
    pid = bring(con, ana, "Aninha", 10, T0, place="praca")
    item = petgear.uniquify({"kind": "luvas", "shape": 0, "rarity": "lendario", "level": 6000, "element": "brasa", "seed": 7})
    with con:
        item_id = petgear.add(con, ana.id, item, "defesa:vulcao:6000:chefao", T0, None)
        con.execute("UPDATE pet_gear SET refine = 12 WHERE id = ?", (item_id,))
    before = dict(petgear.own(con, ana.id, item_id))
    cost = petlate.set_cost(before)
    assert cost == petlate.SET_COST["lendario"] * 4 * 2  # nível 6.000 e +12
    with pytest.raises(ValueError, match=f"pede {cost}"):
        pet.act(con, ana.id, "conjunto", f"{item_id}:{PLACE}", now=T0 + 1)
    with con:
        petgear.give(con, ana.id, petlate.essence_key(PLACE), cost + 3)
    pet.act(con, ana.id, "conjunto", f"{item_id}:{PLACE}", now=T0 + 2)
    after = dict(petgear.own(con, ana.id, item_id))
    assert petgear.set_of(after) == PLACE and petgear.set_of(before) == "vulcao"
    assert {k: after[k] for k in ("level", "refine", "effect", "element", "rarity")} == {k: before[k] for k in ("level", "refine", "effect", "element", "rarity")}
    assert petgear.mats(con, ana.id)[petlate.essence_key(PLACE)] == 3
    assert pid


def test_the_item_that_drops_after_6000_comes_lower_but_events_stay(world):
    """A segurada depois do 6.000: o item cai em `LATE_K` de cada nível acima, na defesa e no ferreiro; abaixo, igual."""
    settings, con, (ana, *_rest) = world
    assert petgear.late_level(5000) == 5000 and petgear.late_level(6000) == 6000
    assert petgear.late_level(8000) == 6000 + int(2000 * petgear.LATE_K) and petgear.late_level(None) is None
    with con:
        petdefense.store(con, petdefense.load(con, ana.id, "vulcao", T0) | {"level": 8001, "best": 8000}, T0)
    assert petshop.smith_top(con, ana.id, 12000) == petgear.late_level(int(8000 * petshop.SMITH_MARGIN))
    assert petshop.smith_top(con, ana.id, 3000) == 3000  # abaixo do 6.000 o teto do bichinho segue mandando


def test_the_late_game_routes_work_by_the_token(world):
    """Toda função do bichinho também funciona pelo token do escopo `bichinho`."""
    settings, con, (ana, *_rest) = world
    with con:
        petdefense.store(con, petdefense.load(con, ana.id, PLACE, T0) | {"level": 8001, "best": 8000}, T0)
        petgear.give(con, ana.id, petlate.jewel_key("veio", 1), 1)
    token, _ = auth.new_token(con, ana.id, "Agente", "bichinho", 30)
    head = {"Authorization": f"Bearer {token}"}
    with TestClient(create_app(settings)) as client:
        r = client.get(f"/api/pet/defense/late?place={PLACE}", headers=head)
        assert r.status_code == 200 and r.json()["key"] and r.json()["stack_max"] == 3
        assert client.get("/api/pet/defense/late?place=praca", headers=head).status_code == 404
        assert client.post("/api/pet/defense/stack", json={"place": PLACE, "n": 3}, headers=head).json()["stack"] == 3
        assert client.post("/api/pet/defense/stack", json={"place": PLACE, "n": 4}, headers=head).status_code == 400
        r = client.post("/api/pet/defense/jewel", json={"place": PLACE, "jewel": "veio", "tier": 1}, headers=head)
        assert r.status_code == 200 and r.json()["jewel"]["key"] == "veio" and r.json()["jewels"] == []


def test_the_late_game_schema_migrates(tmp_path):
    """O banco de antes (esquema 95) ganha a coluna do conjunto mudado e a vaga de joia."""
    path = tmp_path / "velho.db"
    old = sqlite3.connect(path)
    old.executescript("""
        CREATE TABLE pet_gear (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, kind TEXT NOT NULL,
            shape INTEGER NOT NULL, rarity TEXT NOT NULL, level INTEGER NOT NULL, element TEXT, seed INTEGER NOT NULL,
            pet_id INTEGER, found_at TEXT NOT NULL, source TEXT, effect TEXT, refine INTEGER NOT NULL DEFAULT 0, quality TEXT);
        PRAGMA user_version = 95;
    """)
    old.close()
    con = db.connect(path)
    cols = {r["name"] for r in con.execute("PRAGMA table_info(pet_gear)")}
    assert "set_key" in cols
    assert con.execute("SELECT COUNT(*) FROM pet_place_jewels").fetchone()[0] == 0
