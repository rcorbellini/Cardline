"""O baú cheio desmonta quem vale menos para quem joga, não só o de menor nível (a sugestão #81 da caixa,
22/12/2026): quem tem elemento ou efeito sai por último, e o item novo desloca o pior da mesma raridade."""

from cardline import auth, db, petgear
from cardline.config import Settings


def _put(con, user_id, rarity, level, element=None, effect=None):
    with con:
        cur = con.execute("INSERT INTO pet_gear(user_id, kind, shape, rarity, level, element, seed, found_at, source, effect)"
                          " VALUES (?, 'elmo', 0, ?, ?, ?, 1, '2026-12-22T00:00:00', 'defesa:praca', ?)",
                          (user_id, rarity, level, element, effect))
    return cur.lastrowid


def test_the_full_chest_spares_element_and_effect_and_displaces_the_same_rarity(tmp_path):
    settings = Settings(root=tmp_path, admin_email="dono@teste.dev")
    con = db.connect(settings.db_path)
    user = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    with_element = _put(con, user.id, "raro", 100, element="mare")
    plain = _put(con, user.id, "raro", 500)  # nível maior, mas sem nada: sai antes do raro com elemento
    # um épico entrando leva o raro sem elemento, mesmo ele sendo de nível maior
    assert petgear.spare_for(con, user.id, "epico", 900)["id"] == plain
    # um raro novo de nível maior desloca o pior raro guardado, em vez de virar pó
    assert petgear.spare_for(con, user.id, "raro", 900)["id"] == plain
    # mas não desloca quem tem elemento nem quem é de nível maior que ele
    with con:
        con.execute("DELETE FROM pet_gear WHERE id = ?", (plain,))
    assert petgear.spare_for(con, user.id, "raro", 900) is None
    assert petgear.spare_for(con, user.id, "epico", 900)["id"] == with_element
