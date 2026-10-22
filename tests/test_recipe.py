"""A receita do reconhecimento (`scan.RECIPE`): as etapas comuns valem para todos; as exclusivas, para o jogo e o jeito de gravar
delas."""
from cardline.config import Settings
from cardline.scan import steps_for


def test_each_game_and_recording_mode_runs_its_own_steps_on_top_of_the_common_ones(tmp_path):
    settings = Settings(root=tmp_path, footer_ocr=True, hd_crops=True, pile_mode=True)
    common = {"os sets e o plano", "os quadros casados com o índice", "as cópias pelo jeito de gravar", "as cartas",
              "a reconferência das fracas", "o fim de cada carta", "o que conferir", "o scan.json"}
    pile = set(steps_for(settings, "magic", "cadastro", "pilha"))
    assert common <= pile and {"a pilha", "os buracos da pilha", "o rodapé (impressão, foil e idioma)", "a foil pela raridade"} <= pile
    assert not {"a foil pela estrutura do booster", "a ficha do booster fora"} & pile
    booster = set(steps_for(settings, "lorcana", "abertura"))
    assert common <= booster and {"a ficha do booster fora", "a foil pela estrutura do booster"} <= booster
    assert not {"a pilha", "o rodapé (impressão, foil e idioma)", "a foil pela raridade"} & booster
    album = set(steps_for(settings, "pokemon", "cadastro", "fichario"))
    assert "a pilha" not in album and "o rodapé (impressão, foil e idioma)" not in album  # o rodapé é de Magic
    photo = set(steps_for(settings, "magic", "cadastro", photo=True))
    assert not {"a pilha", "o recorte na resolução do vídeo"} & photo
    # a etapa desligada na configuração sai da receita
    assert "o rodapé (impressão, foil e idioma)" not in steps_for(Settings(root=tmp_path), "magic", "cadastro", "mesa")
