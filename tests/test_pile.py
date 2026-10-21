"""Cadastro de uma pilha: as cartas viradas uma a uma no mesmo lugar do vídeo."""
import cv2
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


def test_the_same_art_back_after_a_short_pause_is_one_copy_and_after_a_long_one_is_another():
    key = lambda card: card  # noqa: E731
    short = [("a", 40)] * 5 + [None] * 10 + [("a", 40)] * 5  # 1 s: a mão cobriu a carta
    assert len(pile.segment(records(short), 10, key, PLACE, 12)) == 1
    long = [("a", 40)] * 5 + [None] * 30 + [("a", 40)] * 5  # 3 s
    assert len(pile.segment(records(long), 10, key, PLACE, 12)) == 2


def test_two_printings_of_one_card_join_only_when_the_pictures_match(monkeypatch):
    same_name = lambda a, b: a.split("-")[0] == b.split("-")[0]  # noqa: E731
    seq = [("hill-7ed", 40)] * 4 + [None] * 4 + [("hill-8ed", 30)] * 4  # o reconhecimento alternou entre duas impressões
    monkeypatch.setattr(pile, "look_alike", lambda a, b: 120)  # a mesma ilustração
    events = pile.segment(records(seq), 10, lambda card: card, PLACE, 12, same_name=same_name)
    assert len(events) == 1 and events[0]["card"] == "hill-7ed"  # a de mais pontos representa a cópia
    # duas Mountain de artes diferentes viradas em sequência (0,4 s de intervalo): duas cartas, não uma de 7 s
    seq = [("mountain-1", 60)] * 8 + [None] * 4 + [("mountain-2", 60)] * 8
    monkeypatch.setattr(pile, "look_alike", lambda a, b: 3)  # outra ilustração
    events = pile.segment(records(seq), 10, lambda card: card, PLACE, 12, same_name=same_name)
    assert [e["card"] for e in events] == ["mountain-1", "mountain-2"]
    # sem ser a mesma carta (outro nome), nem se olha a imagem
    seq = [("a-1", 40)] * 4 + [("b-1", 40)] * 4
    monkeypatch.setattr(pile, "look_alike", lambda a, b: 999)
    assert len(pile.segment(records(seq), 10, lambda card: card, PLACE, 12, same_name=same_name)) == 2


def test_a_card_that_flickers_between_printings_frame_by_frame_is_still_one_copy():
    # a #88: um Path to Exile da NCC (set fora do scan) casava ora com a MM3, ora com a TSR, um quadro de cada; a
    # reconferência achou a MM3 no meio do pedaço da TSR, e nenhum pedaço chegou aos 3 quadros: a carta sumia
    same_name = lambda a, b: a.split("-")[0] == b.split("-")[0]  # noqa: E731
    seq = ([("settle-hob", 30)] * 7 + [None] * 3 + [("path-mm3", 26), ("path-tsr", 24), ("path-mm3", 25), ("path-tsr", 22),
           ("path-mm3", 41), ("path-tsr", 12)] + [None] * 2 + [("signet-ltc", 40)] * 5)
    events = pile.segment(records(seq), 10, lambda card: card, PLACE, 12, same_name=same_name)
    assert [e["card"] for e in events] == ["settle-hob", "path-mm3", "signet-ltc"]
    assert len(events[1]["frames"]) == 6
    # dois pedaços longos de artes diferentes continuam duas cartas (duas Mountain, uma após a outra)
    seq = [("mountain-1", 60)] * 8 + [("mountain-2", 60)] * 8
    assert len(pile.segment(records(seq), 10, lambda card: card, PLACE, 12, same_name=same_name)) == 2


def test_a_card_found_again_in_two_checked_frames_counts_the_frames_in_between():
    # a #88: a Shared Animosity só firmou na reconferência, que olha 1 quadro a cada 2: dois quadros achados são 0,4 s
    # à vista, e não 2 quadros abaixo do mínimo
    seq = [("inferno", 60)] * 5 + [None] * 4 + [("animosity", 58, PLACE, {"recovered": True}), None,
                                                ("animosity", 33, PLACE, {"recovered": True})] + [None] * 4 + [("party", 49)] * 5
    recs = [{"i": i, "matches": [], "grid": [match(*item[:3], **(item[3] if len(item) > 3 else {}))] if item else []}
            for i, item in enumerate(seq)]
    assert [e["card"] for e in pile.segment(recs, 10, lambda card: card, PLACE, 12)] == ["inferno", "animosity", "party"]
    # dois quadros soltos do índice leve continuam abaixo do mínimo (a carta de passagem, ao virar)
    seq = [("inferno", 60)] * 5 + [None] * 4 + [("animosity", 58), None, ("animosity", 33)] + [None] * 4 + [("party", 49)] * 5
    assert [e["card"] for e in pile.segment(records(seq), 10, lambda card: card, PLACE, 12)] == ["inferno", "party"]


def test_the_look_alike_of_two_crops_counts_the_points_they_share():
    rng = np.random.default_rng(3)
    art = (rng.random((420, 300)) * 255).astype(np.uint8)
    art = cv2.GaussianBlur(art, (0, 0), 2)  # uma "ilustração" com textura
    other = cv2.GaussianBlur((rng.random((420, 300)) * 255).astype(np.uint8), (0, 0), 2)
    jpg = lambda img: cv2.imencode(".jpg", img)[1]  # noqa: E731
    assert pile.look_alike(jpg(art), jpg(art)) >= pile.SAME_LOOK
    assert pile.look_alike(jpg(art), jpg(other)) < pile.SAME_LOOK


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


def test_fewer_search_processes_when_the_memory_is_short(monkeypatch):
    seen = {}

    class Pool:
        def __init__(self, n, ctx):
            seen["n"] = n

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def map(self, fn, *args):
            return [[[] for _ in args[2][0]] for _ in args[0]]

    import concurrent.futures
    monkeypatch.setattr(concurrent.futures, "ProcessPoolExecutor", Pool)

    from pathlib import Path
    from cardline.config import Settings

    settings = Settings(root=Path("/nao-existe"))
    codes = [f"s{i}" for i in range(8)]
    monkeypatch.setattr(pile, "mem_available", lambda: 8 * 10**9)  # cabem 2 processos de 3,5 GB
    pile._search_sets(settings, codes, [np.zeros((4, 4), np.uint8)], 100, 6, lambda f, m: None, "x")
    assert seen["n"] == 2
    monkeypatch.setattr(pile, "mem_available", lambda: 1 * 10**9)  # quase sem memória: um só
    pile._search_sets(settings, codes, [np.zeros((4, 4), np.uint8)], 100, 6, lambda f, m: None, "x")
    assert seen["n"] == 1


def test_a_forced_pile_takes_the_median_place_of_any_number_of_cards():
    spread = [[[0.1 * k, 0.1], [0.1 * k + 0.08, 0.1], [0.1 * k + 0.08, 0.3], [0.1 * k, 0.3]] for k in range(3)]
    assert pile.detect([event(n, q) for n, q in enumerate(spread)]) is None
    assert pile.detect([event(n, q) for n, q in enumerate(spread)], force=True) is not None
    assert pile.detect([], force=True) is None  # sem nenhuma carta não há lugar


def test_the_chosen_mode_pile_runs_even_with_the_camera_moving_and_the_automatic_one_does_not(monkeypatch):
    from types import SimpleNamespace

    from cardline import scan

    moving = [{"i": i, "pan": (0.5, 0.0)} for i in range(6)]  # a câmera andou 3 larguras: a mesa, não uma pilha
    events = [event(n) for n in range(10)]
    monkeypatch.setattr(pile, "recover", lambda *a, **k: None)
    monkeypatch.setattr(pile, "segment", lambda *a, **k: ["pilha"])
    settings = SimpleNamespace(pile_more_sets=False, workers=1)
    args = (settings, None, None, moving, events, [], SimpleNamespace(groups=[0] * 10), {}, [], "magic", 10.0, lambda *a: None)
    assert scan._pile_events(*args)[0] is events
    assert scan._pile_events(*args, force=True)[0] == ["pilha"]


def test_each_set_of_the_full_index_search_builds_its_trees_from_a_fresh_seed(monkeypatch):
    """O FLANN monta árvores aleatórias. Semeado uma vez por processo, o set dependia dos que o processo montou antes, e a
    reconferência, de quantos processos rodavam: na #88, com 3 em vez de 6, a The Misty Mountains Cold (a certa) virou The
    Brothers' War (medido: a mesma busca, com os sets em outra ordem, achava 9 pontos na certa ou 17 na errada). Com cartas
    sintéticas o FLANN acha os vizinhos exatos e o efeito não aparece; aqui fica a regra: a semente vem antes de cada set."""
    import cardline.index
    import cardline.matcher

    events = []
    monkeypatch.setattr(pile.cv2, "setRNGSeed", lambda seed: events.append("semente"))
    monkeypatch.setattr(pile.np, "load", lambda path: type("Z", (), {"__enter__": lambda s: {"counts": np.ones(3)},
                                                                       "__exit__": lambda s, *a: None})())
    monkeypatch.setattr(cardline.index, "load_index", lambda settings, codes, per_card=None: codes[0])

    class Recorder:
        def __init__(self, ref, nfeatures):
            events.append(ref)
            self.ref = ref

        def match(self, gray, candidates):
            return []

    monkeypatch.setattr(cardline.matcher, "Matcher", Recorder)
    pile._search("/tmp", ["a", "b", "c"], [np.zeros((4, 4), np.uint8)], 100)
    assert events == ["semente", "a", "semente", "b", "semente", "c"]
