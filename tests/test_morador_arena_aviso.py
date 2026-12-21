"""O morador escalado na Arena contínua não sai dela em silêncio (a sugestão #78 da caixa, 21/12/2026): se o
ativo entra na Arena e desloca o morador, o diário do ativo conta e o painel avisa que os ciclos pararam, até o
dono mandar o morador voltar ou tirá-lo da função de propósito."""

import json

import pytest

from cardline import auth, db, pet
from cardline.config import Settings

T0 = 1_800_000_000.0
WELL = dict(food=90.0, energy=100.0, joy=90.0, spoil=80.0, respect=80.0)


def _state(con, pet_id):
    return json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (pet_id,)).fetchone()[0])


def _patch(con, pet_id, **changes):
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(_state(con, pet_id) | changes), pet_id))


def test_the_arena_resident_displaced_by_the_active_pet_warns_in_the_diary_and_the_panel(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    settings = Settings(root=tmp_path, admin_email="dono@teste.dev")
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    main = pet.hatch(con, boss.id, None, "Chefe", now=T0)
    _patch(con, main, **WELL, items={"biscoito": 10})
    with con:  # um morador da reserva, cópia do ativo
        cur = con.execute("INSERT INTO pets(user_id, name, game, run_id, element, seed, born_at, state, updated_at, place, stash)"
                          " SELECT user_id, 'Milubo', game, run_id, 'rocha', seed + 1, born_at, state, updated_at, 'rancho', ?"
                          " FROM pets WHERE id = ?", (pet._iso(T0), main))
    resident = cur.lastrowid
    _patch(con, resident, xp=0, level=1, items={})
    pet.act(con, boss.id, "morador", f"por:{resident}", now=T0 + 1)
    pet.act(con, boss.id, "arena_morador", f"ir:{resident}", now=T0 + 2)
    view = pet.view(con, boss.id, boss, now=T0 + 3)["pet"]
    assert view["arena_board"]["alert"] is None
    assert next(r for r in view["residents"]["list"] if r["id"] == resident)["arena"] is True
    # o ativo entra na Arena: o morador volta para o rancho, mas não em silêncio
    _patch(con, main, **WELL)
    pet.act(con, boss.id, "ir", "arena", now=T0 + 4)
    diary = [r[0] for r in con.execute("SELECT text FROM pet_events WHERE pet_id = ? ORDER BY id", (main,))]
    assert any("Milubo voltou da Arena" in t and "ciclos dele param" in t for t in diary)
    _patch(con, main, **WELL)
    pet.act(con, boss.id, "ir", "rancho", now=T0 + 5)
    view = pet.view(con, boss.id, boss, now=T0 + 6)["pet"]
    assert "Milubo era o lutador da Arena" in view["arena_board"]["alert"]
    # mandar de volta apaga o alerta; tirar da função de propósito também
    pet.act(con, boss.id, "arena_morador", f"ir:{resident}", now=T0 + 7)
    assert pet.view(con, boss.id, boss, now=T0 + 8)["pet"]["arena_board"]["alert"] is None
    pet.act(con, boss.id, "arena_morador", f"voltar:{resident}", now=T0 + 9)
    assert pet.view(con, boss.id, boss, now=T0 + 10)["pet"]["arena_board"]["alert"] is None
