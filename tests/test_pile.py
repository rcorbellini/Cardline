"""Cadastro de uma pilha: as cartas viradas uma a uma no mesmo lugar do vídeo."""
import numpy as np

from cardline import pile

PLACE = [[0.2, 0.35], [0.8, 0.35], [0.8, 0.72], [0.2, 0.72]]
JPG = np.frombuffer(b"jpg", np.uint8)


def match(card, inliers, quad=PLACE, **extra):
    return {"card": card, "inliers": inliers, "quad": quad, "crop": JPG, "sharpness": 1.0, **extra}


def records(sequence, fps=10):
    """sequence: por quadro, (carta, pontos) ou None (a carta virando, sem casar)."""
    return [{"i": i, "matches": [], "grid": [match(*item)] if item else []} for i, item in enumerate(sequence)]


def event(card, quad=PLACE):
    return {"card": card, "frames": [{"i": 0, "matches": [match(card, 30, quad)]}]}


def test_a_pile_is_found_when_the_cards_sit_in_the_same_place_and_a_binder_page_is_not():
    assert pile.detect([event(n) for n in range(10)]) is not None
    assert pile.detect([event(n) for n in range(5)]) is None  # poucas cartas para dizer
    spread = [[[0.1 * k, 0.1], [0.1 * k + 0.08, 0.1], [0.1 * k + 0.08, 0.3], [0.1 * k, 0.3]] for k in range(9)]  # uma página de fichário
    assert pile.detect([event(n, q) for n, q in enumerate(spread)]) is None


def test_every_swap_opens_a_new_copy_even_of_the_same_card_in_a_row():
    # Mountain, Mountain, Plains, Mountain: o segmentador de página juntava as duas Mountain de até 3 s numa só
    seq = [("mountain", 60)] * 5 + [None] * 2 + [("plains", 50)] * 5 + [("mountain", 70)] * 5
    events = pile.segment(records(seq), 10, lambda card: card, PLACE, 12)
    assert [e["card"] for e in events] == ["mountain", "plains", "mountain"]
    # a mesma carta com uma pausa curta (brilho, o dedo na frente) é a mesma cópia
    seq = [("mountain", 60)] * 4 + [None] * 2 + [("mountain", 60)] * 4
    assert len(pile.segment(records(seq), 10, lambda card: card, PLACE, 12)) == 1
    # um quadro solto de outra carta não parte a cópia nem vira carta
    seq = [("mountain", 60)] * 4 + [("plains", 20)] + [("mountain", 60)] * 4
    assert [e["card"] for e in pile.segment(records(seq), 10, lambda card: card, PLACE, 12)] == ["mountain"]


def test_the_same_card_in_two_printings_next_to_each_other_is_one_copy():
    seq = [("a-en", 40)] * 4 + [("a-promo", 30)] * 3
    events = pile.segment(records(seq), 10, lambda card: card.split("-")[0], PLACE, 12)
    assert len(events) == 1 and events[0]["card"] == "a-en"  # a de mais pontos representa a cópia


def test_a_card_found_again_in_the_full_index_needs_enough_points_or_a_neighbour_that_agrees():
    # quadros 0, 2, 4 reconferidos: a carta "x" com 14 pontos em dois seguidos vale; "y" com 14 pontos sozinha não
    seq = [("x", 14, PLACE, {"recovered": True}), None, ("x", 15, PLACE, {"recovered": True}), None, ("y", 14, PLACE, {"recovered": True})]
    recs = [{"i": i, "matches": [], "grid": [match(*item[:3], **item[3])] if item else []} for i, item in enumerate(seq)]
    out = pile.labels(recs, PLACE, lambda card: card, 12)
    assert sorted(out) == [0, 2] and {v[0] for v in out.values()} == {"x"}
    alone = [{"i": 0, "matches": [], "grid": [match("z", 19, recovered=True)]}, {"i": 2, "matches": [], "grid": [match("w", 20, recovered=True)]}]
    assert sorted(pile.labels(alone, PLACE, lambda card: card, 12)) == [2]  # 19 sem vizinho que concorde não vale; 20 vale sozinha


def test_a_card_in_another_place_of_the_frame_is_not_the_one_on_top():
    seq = [("a", 40)] * 5
    recs = records(seq)
    recs[2]["grid"].append(match("b", 90, [[0.0, 0.0], [0.1, 0.0], [0.1, 0.1], [0.0, 0.1]]))  # um cantinho do quadro
    assert [e["card"] for e in pile.segment(recs, 10, lambda card: card, PLACE, 12)] == ["a"]
