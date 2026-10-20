"""Cartas abertas na mesa e a câmera passeando: cada carta física é um rastro pela posição dela NA MESA."""
import cv2
import numpy as np

from cardline import track

JPG = np.frombuffer(b"jpg", np.uint8)


def quad(cx, cy, w=0.2, h=0.28):
    return [[cx - w / 2, cy - h / 2], [cx + w / 2, cy - h / 2], [cx + w / 2, cy + h / 2], [cx - w / 2, cy + h / 2]]


def match(card, cx, cy, inliers=40):
    return {"card": card, "inliers": inliers, "quad": quad(cx, cy), "crop": JPG, "sharpness": 1.0}


def rec(i, matches, pan=(0.0, 0.0)):
    return {"i": i, "matches": [], "grid": matches, "pan": pan}


def events(records, same_name=None):
    return track.segment(records, 10, lambda card: card, 12, 5, None, same_name)


def test_two_equal_cards_side_by_side_in_the_same_frame_are_two_cards():
    records = [rec(i, [match("blast", 0.3, 0.5), match("blast", 0.55, 0.5)]) for i in range(8)]
    assert len(events(records)) == 2  # o segmentador de página juntava as duas numa só


def test_the_same_card_follows_the_camera_and_a_second_copy_stays_a_second_one():
    # a câmera anda 0,1 do quadro por quadro para a esquerda: o conteúdo anda -0,1. A carta A está na mesa em x=0,6 e a B, igual,
    # em x=0,85: no quadro, A aparece em 0,5, 0,4, 0,3... e B 0,25 depois
    records = []
    for i in range(8):
        records.append(rec(i, [match("blast", 0.5 - 0.05 * i, 0.5), match("blast", 0.75 - 0.05 * i, 0.5)], pan=(-0.05, 0.0) if i else (0, 0)))
    assert len(events(records)) == 2


def test_a_card_that_leaves_the_frame_and_comes_back_is_the_same_card_but_a_turned_page_is_another():
    # a câmera anda para a direita (o conteúdo anda -0,08 por quadro) durante 20 quadros e volta (+0,08) por outros 20
    records = []
    for i in range(46):
        pan = (-0.08, 0.0) if 1 <= i <= 20 else (0.08, 0.0) if 21 <= i <= 40 else (0.0, 0.0)
        records.append(rec(i, [], pan=pan))
    camera = np.cumsum([r["pan"][0] for r in records])
    table = 0.4  # onde a carta está na mesa: no quadro, ela fica em table + câmera
    for i in [*range(0, 5), *range(41, 46)]:
        records[i]["grid"] = [match("a", table + camera[i], 0.5)]
    assert len(events(records)) == 1  # saiu do quadro (4 s sem ver) e voltou ao mesmo lugar da mesa
    # a página virou: a câmera parada, a mesma arte no mesmo lugar depois de 5 s sem ver: outra cópia
    still = [rec(i, [match("a", 0.4, 0.5)]) for i in range(6)] + [rec(60 + i, [match("a", 0.4, 0.5)]) for i in range(6)]
    assert len(events(still)) == 2


def test_two_printings_of_one_card_at_the_same_place_are_one_track():
    same_name = lambda a, b: a.split("-")[0] == b.split("-")[0]  # noqa: E731
    records = [rec(i, [match("steel-mbs" if i % 2 else "steel-2xm", 0.4, 0.5, 40 if i % 2 else 25)]) for i in range(8)]
    out = events(records, same_name)
    assert len(out) == 1 and out[0]["card"] == "steel-mbs"  # a de mais pontos representa o rastro


def test_the_pan_of_a_moving_image_is_measured_by_phase_correlation():
    rng = np.random.default_rng(1)
    base = cv2.GaussianBlur((rng.random((400, 600, 3)) * 255).astype(np.uint8), (0, 0), 3)
    frames = [base[:, 12 * k: 12 * k + 480] for k in range(4)]  # a câmera anda 12 px por quadro: a imagem, -12 px (2,5% da largura)
    pans: dict = {}
    for _ in track.with_pans(frames, pans):
        pass
    assert pans[0] == (0.0, 0.0)
    assert all(abs(pans[k][0] - (-12 / 480)) < 0.006 and abs(pans[k][1]) < 0.006 for k in (1, 2, 3)), pans


def test_a_dark_copy_that_never_firms_counts_when_an_equal_card_firmed_one_card_apart():
    # a #91: três Tormod's Crypt lado a lado, de capa preta; a do meio lê 8 a 11 pontos, abaixo do mínimo (12), mas as vizinhas firmam
    records = [rec(i, [match("crypt", 0.2, 0.5, 14), match("crypt", 0.45, 0.5, 9), match("crypt", 0.7, 0.5, 14)]) for i in range(8)]
    assert len(events(records)) == 3


def test_a_weak_track_near_a_firm_equal_card_and_never_with_it_is_that_card_again_not_a_copy():
    # a mesma carta firme e, depois, uma leitura fraca ao lado (0,55 de largura): é a panorâmica errando a posição, não outra cópia
    weak = []
    records = [rec(i, [match("crypt", 0.2, 0.5, 14)]) for i in range(8)] + [rec(i, [match("crypt", 0.31, 0.5, 9)]) for i in range(12, 20)]
    assert len(track.segment(records, 10, lambda card: card, 12, 5, weak)) == 1


def test_a_weak_card_with_no_firm_equal_stays_weak():
    weak = []
    records = [rec(i, [match("crypt", 0.2, 0.5, 9)]) for i in range(8)]
    assert track.segment(records, 10, lambda card: card, 12, 5, weak) == [] and len(weak) == 1


def test_a_weak_track_seen_in_the_same_frame_as_a_firm_equal_card_is_another_copy_however_close():
    # uma carta não está em dois lugares: duas leituras do mesmo desenho no mesmo quadro são duas cartas, mesmo a meia largura
    records = [rec(i, [match("crypt", 0.2, 0.5, 14), match("crypt", 0.35, 0.5, 9)]) for i in range(8)]
    assert len(track.segment(records, 10, lambda card: card, 12, 5, [])) == 2


def test_travel_tells_a_still_camera_from_one_walking_over_the_table():
    still = [rec(i, [], pan=(0.002, -0.001) if i % 2 else (-0.002, 0.001)) for i in range(100)]
    walking = [rec(i, [], pan=(-0.08, 0.0)) for i in range(100)]
    assert track.travel(still) < 0.1
    assert track.travel(walking) > 5
    assert track.travel([{"i": 0, "matches": [], "grid": []}]) == 0.0  # sem o deslocamento (rastreio desligado): não trava nada
