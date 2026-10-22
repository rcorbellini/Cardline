"""Na abertura, a arte que não é carta: a embalagem do booster (a Stitch da #51) e a carta de arte de Magic (a frente da Art
Series que fecha a #107) mostram só a ilustração de uma carta, a imagem oficial casa nela, e ela não pode entrar como carta."""
from pathlib import Path

from cardline import scan
from cardline.config import Settings


def quad(cx: float, cy: float, w: float, h: float) -> list:
    """O contorno da carta casada, em fração do quadro."""
    return [[cx - w / 2, cy - h / 2], [cx + w / 2, cy - h / 2], [cx + w / 2, cy + h / 2], [cx - w / 2, cy + h / 2]]


def copy(start: int, q: list, n: int = 6) -> dict:
    return {"card": start, "start": start, "frames": [{"i": start + k, "matches": [{"card": start, "inliers": 50, "quad": q}]}
                                                      for k in range(n)]}


def opening(tmp_path, events) -> scan.Scan:
    s = scan.Scan(Settings(root=tmp_path), Path("."), tmp_path, lambda *a: None, "abertura", "lorcana", None)
    s.events = events
    scan._drop_art(s)
    return s


CARD = quad(0.5, 0.5, 0.5, 0.8)  # a carta na mão: 0,4 do quadro, inteira dentro dele


def test_the_art_matched_on_the_pack_or_on_the_art_card_is_not_a_card(tmp_path):
    pack = quad(0.5, 0.6, 0.85, 1.35)  # 2,9 vezes as cartas, um terço fora do quadro (a Stitch da embalagem, #51)
    art_card = quad(0.45, 0.55, 1.0, 1.45)  # 3,6 vezes, metade fora (a frente da carta de arte, no fim da #107)
    s = opening(tmp_path, [copy(0, pack)] + [copy(10 * k, CARD) for k in range(1, 8)] + [copy(80, art_card)])
    assert [ev["start"] for ev in s.events] == [10 * k for k in range(1, 8)]


def test_a_real_card_brought_close_to_the_camera_stays(tmp_path):
    close = quad(0.5, 0.5, 0.85, 1.0)  # 2,1 vezes as vizinhas, mas inteira no quadro: a carta rara mostrada de perto
    leaving = quad(0.75, 0.5, 0.5, 0.8)  # do tamanho das outras, um terço fora do quadro: a carta saindo de cena
    s = opening(tmp_path, [copy(10 * k, CARD) for k in range(6)] + [copy(60, close), copy(70, leaving)])
    assert len(s.events) == 8


def test_without_enough_cards_to_compare_nothing_leaves(tmp_path):
    s = opening(tmp_path, [copy(0, quad(0.5, 0.6, 0.85, 1.35)), copy(10, CARD), copy(20, CARD)])
    assert len(s.events) == 3


def test_the_art_step_belongs_to_every_opening_and_only_to_them(tmp_path):
    settings = Settings(root=tmp_path)
    for game in ("lorcana", "magic", "pokemon"):
        assert "a arte que não é carta" in scan.steps_for(settings, game, "abertura")
        assert "a arte que não é carta" not in scan.steps_for(settings, game, "cadastro", "pilha")
