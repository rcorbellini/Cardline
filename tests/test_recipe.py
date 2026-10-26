"""A receita do reconhecimento (`scan.RECIPE`): as etapas comuns valem para todos; as exclusivas, para o jogo e o jeito de gravar
delas."""
from cardline.config import Settings
from cardline.scan import steps_for


def test_each_game_and_recording_mode_runs_its_own_steps_on_top_of_the_common_ones(tmp_path):
    settings = Settings(root=tmp_path, footer_ocr=True, hd_crops=True, pile_mode=True, pile_holes=True)
    common = {"os sets e o plano", "os quadros casados com o índice", "as cópias pelo jeito de gravar", "as cartas",
              "a reconferência das fracas", "o fim de cada carta", "o que conferir", "o resultado"}
    pile = set(steps_for(settings, "magic", "cadastro", "pilha"))
    assert common <= pile and {"o lugar da pilha", "uma cópia por troca de carta", "os buracos da pilha", "as cartas dos buracos",
                               "o título ao longo da carta", "o rodapé (impressão, foil e idioma)", "a foil pelo catálogo"} <= pile
    assert not {"a foil pela estrutura do booster", "a ficha do booster fora"} & pile
    booster = set(steps_for(settings, "lorcana", "abertura"))
    assert common <= booster and {"a ficha do booster fora", "a foil pela estrutura do booster"} <= booster
    assert not {"o lugar da pilha", "o rodapé (impressão, foil e idioma)", "a foil pelo catálogo"} & booster
    album = set(steps_for(settings, "pokemon", "cadastro", "fichario"))
    assert "o lugar da pilha" not in album and "o rodapé (impressão, foil e idioma)" not in album  # o rodapé é de Magic
    assert "o título ao longo da carta" not in steps_for(settings, "magic", "cadastro", "mesa")  # o título ao longo é da pilha
    assert all("a foto do exemplar" in steps for steps in (pile, booster, album))  # do vídeo: o quadro com a carta parada
    photo = set(steps_for(settings, "magic", "cadastro", photo=True))
    assert not {"o lugar da pilha", "o recorte na resolução do vídeo", "a foto do exemplar"} & photo
    # a etapa desligada na configuração sai da receita
    assert "o rodapé (impressão, foil e idioma)" not in steps_for(Settings(root=tmp_path), "magic", "cadastro", "mesa")


def test_each_algorithm_of_the_pile_is_a_step_and_the_switched_off_ones_leave(tmp_path):
    """A pilha não é um bloco: o lugar, os quadros sem carta, os outros sets, as iguais em sequência, uma cópia por troca e os
    buracos são etapas, cada uma com a barra dela na página; a chave da configuração tira a etapa da receita."""
    on = Settings(root=tmp_path, pile_more_sets=True, pile_trace=True, pile_holes=True)
    steps = steps_for(on, "magic", "cadastro", "pilha")
    pile = ["o lugar da pilha", "os quadros sem carta, de novo", "as cartas de outros sets", "as iguais em sequência",
            "uma cópia por troca de carta", "os buracos da pilha"]
    assert [n for n in steps if n in pile] == pile
    off = steps_for(Settings(root=tmp_path), "magic", "cadastro", "pilha")
    assert [n for n in off if n in pile] == ["o lugar da pilha", "os quadros sem carta, de novo", "uma cópia por troca de carta"]


def test_the_language_by_the_fixed_words_is_a_pokemon_step(tmp_path):
    settings = Settings(root=tmp_path, footer_ocr=True)
    assert "o idioma pelas palavras fixas" in steps_for(settings, "pokemon", "cadastro", "fichario")
    assert "o idioma pelas palavras fixas" not in steps_for(settings, "magic", "cadastro", "pilha")


def test_the_pokemon_language_step_reads_the_foot_of_each_card(tmp_path, monkeypatch):
    """A ligação: o pé lido muda o idioma da carta; sem leitura que decida, fica o de antes."""
    import cv2
    import numpy as np

    from cardline import ocr, scan

    (tmp_path / "crops").mkdir()
    cv2.imwrite(str(tmp_path / "crops/01.jpg"), np.full((68, 49, 3), 200, np.uint8))
    cv2.imwrite(str(tmp_path / "crops/02.jpg"), np.full((68, 49, 3), 20, np.uint8))
    monkeypatch.setattr(ocr, "read_band", lambda crop, band: "Fraqueza x2 Recuo" if crop.mean() > 100 else "")
    s = scan.Scan(Settings(root=tmp_path), tmp_path, tmp_path, lambda *a: None, "cadastro", "pokemon", "fichario")
    s.cards = [{"uid": "01", "crop": "crops/01.jpg", "lang": None}, {"uid": "02", "crop": "crops/02.jpg", "lang": "pt"}]
    scan._pokemon_lang(s)
    assert [c["lang"] for c in s.cards] == ["pt", "pt"]
