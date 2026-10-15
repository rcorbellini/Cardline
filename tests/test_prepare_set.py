from cardline import db
from cardline.catalog import prepare_set
from cardline.config import Settings
from cardline.index import indexed_sets


def test_a_set_without_card_images_stays_in_the_catalog_without_an_index(tmp_path, capsys):
    # promos e coleções especiais: a fonte (TCGdex) lista as cartas, mas não tem as imagens
    settings = Settings(root=tmp_path)
    con = db.connect(settings.db_path)
    with con:
        con.execute("INSERT INTO cards(id, set_code, number, name, rarity, game) VALUES ('pkm-mep-001', 'pkm-mep', '1', "
                    "'Pikachu', 'Promo', 'pokemon')")
    prepare_set(settings, con, "pkm-mep")
    assert "não tem as imagens" in capsys.readouterr().out
    assert indexed_sets(settings, "pokemon") == []
    assert not settings.index_dir.exists() or not list(settings.index_dir.glob("*.part"))  # nem índice vazio pela metade
