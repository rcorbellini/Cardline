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


def test_the_same_card_seen_again_after_a_long_pause_is_another_copy():
    # duas Tauros (Jungle e 151) viradas com 3 s de intervalo e nenhuma outra carta firmando no meio
    seq = [("tauros", 50)] * 5 + [None] * 30 + [("tauros", 55)] * 5
    assert len(pile.segment(records(seq), 10, lambda card: card, PLACE, 12)) == 2


def moved(quad, dx):
    return [[x + dx, y] for x, y in quad]


def test_the_same_card_back_in_the_same_place_is_one_copy_and_back_a_bit_off_is_another():
    def with_pose(seq, dx_second):
        recs = records(seq)
        for rec in recs[len(seq) - 5:]:  # os 5 últimos quadros: a segunda aparição
            for m in rec["grid"]:
                m["quad"] = moved(PLACE, dx_second)
        return recs

    seq = [("a", 40)] * 5 + [None] * 10 + [("a", 40)] * 5  # 1 s sem ver a carta
    same_place = pile.segment(with_pose(seq, 0.004), 10, lambda card: card, PLACE, 12)  # 0,7% da largura
    assert len(same_place) == 1  # a mão cobriu a carta, que não se mexeu
    new_copy = pile.segment(with_pose(seq, 0.03), 10, lambda card: card, PLACE, 12)  # 5% da largura
    assert len(new_copy) == 2  # outra cópia, virada em cima
    long_pause = [("a", 40)] * 5 + [None] * 30 + [("a", 40)] * 5  # 3 s: mesmo lugar, mas passou demais
    assert len(pile.segment(with_pose(long_pause, 0.0), 10, lambda card: card, PLACE, 12)) == 2


def test_the_same_card_in_two_printings_stuck_together_is_one_copy_but_two_arts_of_one_basic_are_two():
    same_name = lambda a, b: a.split("-")[0] == b.split("-")[0]  # noqa: E731
    seq = [("a-en", 40)] * 4 + [("a-promo", 30)] * 3  # o reconhecimento alternou entre duas impressões no mesmo cartão
    events = pile.segment(records(seq), 10, lambda card: card, PLACE, 12, same_name=same_name)
    assert len(events) == 1 and events[0]["card"] == "a-en"  # a de mais pontos representa a cópia
    # duas Mountain de artes diferentes viradas em sequência (uma pausa de 0,4 s): duas cartas, não uma de 7 s
    seq = [("mountain-1", 60)] * 8 + [None] * 4 + [("mountain-2", 60)] * 8
    assert [e["card"] for e in pile.segment(records(seq), 10, lambda card: card, PLACE, 12, same_name=same_name)] == ["mountain-1", "mountain-2"]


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


def test_frames_still_without_a_card_are_searched_in_the_other_sets_and_only_a_clear_match_adds_its_set(monkeypatch):
    recs = records([("a", 40), None, None, None, None, None])
    gray = [np.zeros((4, 4), np.uint8)] * 2
    color = {2: np.zeros((4, 4, 3), np.uint8), 4: np.zeros((4, 4, 3), np.uint8)}
    seen = {}
    monkeypatch.setattr(pile, "_crops", lambda settings, info, quad, wanted, *rest: (seen.setdefault("wanted", sorted(wanted)) and sorted(wanted), gray, color))
    monkeypatch.setattr(pile, "_search_sets", lambda settings, codes, gray, features, workers, progress, message: [[(31, "ecl-1", "en")], [(14, "x-9", "en")]])
    sets, found = pile.discover_sets(None, None, recs, PLACE, {0}, ["ecl", "x"], lambda cid: cid.split("-")[0], 10, 100, 100, lambda f, m: None)
    assert seen["wanted"] == [2, 4]  # só os quadros sem carta, de 2 em 2
    assert sets == ["ecl"]  # 14 pontos não bastam para um set que o scan não olhava
    assert pile.attach_found(recs, found, {"ecl-1": 7}.get) == 1
    assert recs[2]["grid"][0]["card"] == 7 and recs[2]["grid"][0]["recovered"]
    assert not recs[4]["grid"]
