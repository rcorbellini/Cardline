"""Cadastro de uma pilha: as cartas viradas uma a uma no mesmo lugar do vídeo."""
import cv2
import numpy as np

from cardline import games, pile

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
    monkeypatch.setattr(pile, "_search_sets", lambda settings, codes, gray, features, workers, progress, message, lists:
                        seen.setdefault("lists", lists) or [[(31, "ecl-1", "en")], [(14, "x-9", "en")]])
    sets, found = pile.discover_sets(None, None, recs, PLACE, {0}, ["ecl", "x"], lambda cid: cid.split("-")[0], 10, 100, 100, lambda f, m: None)
    assert seen["wanted"] == [2, 4]  # só os quadros sem carta, de 2 em 2
    assert seen["lists"] is None  # sem quem escolha os sets de cada quadro, cada um em todos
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

    import cardline.index  # noqa: F401  (antes do pool falso: importado durante o teste, o índice guardaria o falso de vez)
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


def run_pile(s):
    """As etapas da pilha da receita, na ordem e só as que valem, como o scan roda."""
    from cardline import scan

    for step in scan.RECIPE:
        if step.key.startswith("pile_") and scan._applies(step, s):
            step.run(s)


def pile_scan(settings, mode, records, events, ref):
    from pathlib import Path

    from cardline import scan

    return scan.Scan(settings, Path("."), Path("."), lambda *a: None, "cadastro", "magic", mode, grid=True, records=records,
                     events=events, ref=ref)


def test_the_chosen_mode_pile_runs_even_with_the_camera_moving_and_the_automatic_one_does_not(monkeypatch):
    from types import SimpleNamespace

    moving = [{"i": i, "pan": (0.5, 0.0)} for i in range(6)]  # a câmera andou 3 larguras: a mesa, não uma pilha
    from cardline import scan

    monkeypatch.setattr(pile, "recover", lambda *a, **k: None)
    monkeypatch.setattr(scan, "_by_color", lambda s: None)
    monkeypatch.setattr(pile, "segment", lambda *a, **k: ["pilha"])
    monkeypatch.setattr(pile, "merge_phantoms", lambda runs, *a, **k: runs)
    settings = SimpleNamespace(pile_mode=True, pile_more_sets=False, pile_trace=False, pile_holes=False, workers=1)
    events = [event(n) for n in range(10)]
    auto = pile_scan(settings, None, moving, events, SimpleNamespace(groups=[0] * 10))
    run_pile(auto)
    assert auto.events is events and not auto.piled and auto.pile_quad is None
    chosen = pile_scan(settings, "pilha", moving, list(events), SimpleNamespace(groups=[0] * 10))
    run_pile(chosen)
    assert chosen.events == ["pilha"] and chosen.piled


def shifted(dx: float, dy: float = 0.0) -> list:
    return [[x + dx, y + dy] for x, y in PLACE]


def test_a_card_in_transit_over_the_pile_is_not_another_copy():
    """A #88: a Reprieve saiu da pilha, passou de volta por cima na mão (andando) e partia em duas a Legion de baixo."""
    seq = ([("reprieve", 80)] * 6 + [("legion", 30)] * 3 + [None] * 4 + [("legion", 60)] * 6)
    recs = records(seq)
    for k, dx in zip(range(9, 13), (-0.22, -0.26, -0.3, -0.34)):  # a Reprieve passando de lado, longe do lugar, e andando
        recs[k]["grid"] = [match("reprieve", 30, shifted(dx, 0.03))]
    events = pile.segment(recs, 10, lambda card: card, PLACE, 12)
    assert [e["card"] for e in events] == ["reprieve", "legion", "reprieve", "legion"]  # antes
    assert [e["card"] for e in pile.merge_phantoms(events, recs, PLACE, lambda card: card, 10)] == ["reprieve", "legion"]


def test_the_card_covered_by_another_and_seen_again_is_the_same_copy():
    """A #88: a Sundering Eruption chegou de lado por cima da Seize the Day, que ainda aparecia (fraca) no lugar, e saiu."""
    seq = [("seize", 50)] * 5 + [None] * 2 + [("sundering", 40)] * 8 + [None] * 2 + [("seize", 50)] * 6
    recs = records(seq)
    for k in range(7, 10):  # a Sundering chegando, e a Seize ainda vista embaixo
        recs[k]["grid"].append(match("seize", 7))
    key = lambda card: card  # noqa: E731
    events = pile.merge_phantoms(pile.segment(recs, 10, key, PLACE, 12), recs, PLACE, key, 10)
    assert [e["card"] for e in events] == ["seize", "sundering"]
    # sem a de baixo aparecendo, não dá para saber: as duas ficam, a segunda marcada
    recs = records(seq)
    events = pile.merge_phantoms(pile.segment(recs, 10, key, PLACE, 12), recs, PLACE, key, 10)
    assert [e["card"] for e in events] == ["seize", "sundering", "seize"] and events[2]["maybe_same"] is events[0]


def test_a_real_copy_after_another_card_is_kept_and_not_flagged_when_the_first_left_in_sight():
    """A #105: a Mountain saiu andando para a direita; a seguinte revelou outra carta, e mais tarde outra Mountain."""
    seq = [("mountain", 90)] * 5 + [("mountain", 40)] * 2 + [None] * 2 + [("path", 70)] * 6 + [None] * 2 + [("mountain", 90)] * 6
    recs = records(seq)
    recs[5]["grid"] = [match("mountain", 40, shifted(0.08))]
    recs[6]["grid"] = [match("mountain", 30, shifted(0.18))]  # saindo, à vista
    key = lambda card: card  # noqa: E731
    events = pile.merge_phantoms(pile.segment(recs, 10, key, PLACE, 12), recs, PLACE, key, 10)
    assert [e["card"] for e in events] == ["mountain", "path", "mountain"] and "maybe_same" not in events[2]
    # e duas iguais seguidas, separadas pelo rastro, continuam duas
    seq = [("mountain", 60)] * 6 + [("mountain", 8)] + [("mountain", 60)] * 6
    events = pile.segment(records(seq), 10, key, PLACE, 12, cuts={6})
    assert len(pile.merge_phantoms(events, records(seq), PLACE, key, 10, cuts={6})) == 2


def test_a_firm_card_seen_in_two_frames_in_a_row_counts():
    # a #88: o Clifftop Retreat ficou ~0,3 s à vista, com o polegar em cima, e firmou em 2 quadros seguidos (12 e 11 pontos)
    seq = [("inferno", 60)] * 5 + [None] * 4 + [("clifftop", 12), ("clifftop", 11)] + [None] * 4 + [("party", 49)] * 5
    assert [e["card"] for e in pile.segment(records(seq), 10, lambda card: card, PLACE, 12)] == ["inferno", "clifftop", "party"]
    # sem firmar, 2 quadros continuam pouco
    seq = [("inferno", 60)] * 5 + [None] * 4 + [("clifftop", 11), ("clifftop", 10)] + [None] * 4 + [("party", 49)] * 5
    assert [e["card"] for e in pile.segment(records(seq), 10, lambda card: card, PLACE, 12)] == ["inferno", "party"]
    # e um quadro só também
    seq = [("inferno", 60)] * 5 + [None] * 4 + [("clifftop", 40)] + [None] * 4 + [("party", 49)] * 5
    assert [e["card"] for e in pile.segment(records(seq), 10, lambda card: card, PLACE, 12)] == ["inferno", "party"]


def test_a_short_card_that_was_a_candidate_in_the_long_card_next_to_it_is_that_card():
    """Na #125, o Air Balloon (outra carta, de arte parecida) era a segunda candidata em vários quadros da Future Booster Energy
    Capsule e firmou nos 2 quadros em que ela saía: é a capsule vista de novo, não uma carta."""
    seq = [("capsule", 40)] * 8 + [("balloon", 14), ("balloon", 12)] + [None] * 4 + [("energy", 40)] * 5
    recs = records(seq)
    for rec in recs[2:7]:
        rec["matches"] = [match("capsule", 40), match("balloon", 12)]  # a candidata parecida, por baixo da capsule
    key = lambda card: card  # noqa: E731
    assert [e["card"] for e in pile.segment(recs, 10, key, PLACE, 12)] == ["capsule", "energy"]
    # sem aparecer entre as candidatas da vizinha, a carta curta firme continua sendo outra carta (o Clifftop Retreat da #88)
    assert [e["card"] for e in pile.segment(records(seq), 10, key, PLACE, 12)] == ["capsule", "balloon", "energy"]


def test_a_cut_from_the_trace_splits_two_copies_of_the_same_art_and_nothing_joins_them_back():
    seq = [("mountain", 60)] * 6 + [("mountain", 8)] + [("mountain", 60)] * 6  # duas Mountain iguais, a troca no meio
    key = lambda card: card  # noqa: E731
    assert len(pile.segment(records(seq), 10, key, PLACE, 12)) == 1  # sem o rastro, a mesma arte continua uma cópia
    events = pile.segment(records(seq), 10, key, PLACE, 12, cuts={7})
    assert [(e["start"], len(e["frames"])) for e in events] == [(0, 7), (7, 6)]
    # nem a pausa curta da mesma arte nem a junção de impressões juntam de volta o que o rastro separou
    seq = [("mountain", 60)] * 6 + [None] * 3 + [("mountain", 60)] * 2
    same_name = lambda a, b: True  # noqa: E731
    assert len(pile.segment(records(seq), 10, key, PLACE, 12, same_name=same_name, cuts={9})) == 2
    # o corte numa troca de arte não muda nada
    seq = [("a", 60)] * 5 + [("b", 60)] * 5
    assert len(pile.segment(records(seq), 10, key, PLACE, 12, cuts={5})) == 2


def _trace(xs, n=40, y=0.5):
    """O rastro de uma carta a 60 quadros por segundo: x de cada quadro (None = não achada)."""
    return [(k / 60, (x, y), 0.5, n) for k, x in enumerate(xs) if x is not None]


def test_the_card_jumping_back_into_place_after_leaving_is_the_one_below():
    # a carta de cima sai para a esquerda (até 0,2 largura de carta) e, no quadro seguinte, a mesma arte está no lugar
    leave = [0.5] * 6 + [0.48, 0.46, 0.44, 0.42, 0.40] + [0.5] * 6
    assert pile.jump_back(_trace(leave), (0.5, 0.5), 0.5, 1 / 60) == [11 / 60]
    # a mão por cima: os pontos caem, a carta não sai do lugar
    hand = [(k / 60, (0.5, 0.5), 0.5, 40 if k < 6 or k > 10 else 9) for k in range(17)]
    assert pile.jump_back(hand, (0.5, 0.5), 0.5, 1 / 60) == []
    # a carta saindo sem outra igual embaixo: o rastro acaba fora do lugar
    assert pile.jump_back(_trace([0.5] * 6 + [0.46, 0.42, 0.38, 0.34] + [None] * 6), (0.5, 0.5), 0.5, 1 / 60) == []
    # a carta ajeitada: sai e volta aos poucos
    assert pile.jump_back(_trace([0.5] * 6 + [0.46, 0.42, 0.40, 0.42, 0.44, 0.46, 0.48] + [0.5] * 6), (0.5, 0.5), 0.5, 1 / 60) == []
    # um quadro solto fora do lugar (a homografia errou) não é a carta saindo
    assert pile.jump_back(_trace([0.5] * 6 + [0.40] + [0.5] * 6), (0.5, 0.5), 0.5, 1 / 60) == []
    # e quadros com poucos pontos não contam
    weak = [(t, c, w, 5 if 6 <= k <= 10 else 40) for k, (t, c, w, n) in enumerate(_trace(leave))]
    assert pile.jump_back(weak, (0.5, 0.5), 0.5, 1 / 60) == []


def test_only_the_drops_inside_one_art_are_looked_at_up_close():
    seq = [("mountain", 60)] * 6 + [("mountain", 12)] + [("mountain", 60)] * 6 + [("plains", 50)] * 8
    wins = pile.trace_windows(records(seq), PLACE, lambda card: card, 10)
    assert [(w["start"], w["end"], w["entry"]) for w in wins] == [(4, 8, "mountain")]
    assert np.allclose(wins[0]["home"], [0.5, 0.535]) and abs(wins[0]["width"] - 0.6) < 1e-6
    # um quadro sem carta no meio do pedaço também
    seq = [("mountain", 60)] * 6 + [None] + [("mountain", 60)] * 6
    assert [(w["start"], w["end"]) for w in pile.trace_windows(records(seq), PLACE, lambda card: card, 10)] == [(4, 9)]
    # a carta lendo sempre igual, ou caindo só na beirada do pedaço, não tem o que olhar
    assert pile.trace_windows(records([("a", 60)] * 10 + [("a", 10)]), PLACE, lambda card: card, 10) == []
    # a pausa que `segment` junta (até `MAX_PAUSE_S`) também é olhada: as duas Iron Valiant da #125, com 0,4 s sem carta na troca
    seq = [("valiant", 30)] * 7 + [None] * 3 + [("valiant", 11)] + [None] * 3 + [("valiant", 25)] * 8
    assert [(w["start"], w["end"]) for w in pile.trace_windows(records(seq), PLACE, lambda card: card, 10)] == [(5, 16)]
    # e a pausa longa, que `segment` já separa, não
    seq = [("valiant", 30)] * 7 + [None] * 20 + [("valiant", 25)] * 8
    assert pile.trace_windows(records(seq), PLACE, lambda card: card, 10) == []


def test_a_swap_too_fast_to_read_is_cut_by_the_motion_of_the_pile():
    """A #162: a carta de cima sai num puxão, borrada (sem leitura), e a de baixo é igual. No pico de movimento com a mesma arte
    parada no lugar antes e firme depois, começa outra cópia; a mão mexendo por cima de uma carta que continua lida, não."""
    key = lambda card: card  # noqa: E731
    # Jafar parada, 3 quadros sem leitura (a troca, pico aos 0,6 s) e Jafar de novo no lugar
    seq = [("jafar", 20)] * 5 + [None] * 3 + [("jafar", 18)] * 5
    peaks = pile.motion_peaks([(k / 30, 0.05) for k in range(15)] + [(0.5, 0.6), (0.53, 0.5), (0.6, 0.1)])
    assert peaks == [0.5]
    assert pile.motion_cuts(records(seq), PLACE, key, 10, peaks) == {5}
    events = pile.segment(records(seq), 10, key, PLACE, 12, cuts=pile.motion_cuts(records(seq), PLACE, key, 10, peaks))
    assert len(events) == 2
    # a carta lida no lugar no instante do pico: a mão por cima, a carta ficou
    still = [("jafar", 20)] * 13
    assert pile.motion_cuts(records(still), PLACE, key, 10, peaks) == set()
    # ...a não ser lida fora do lugar: é a carta saindo
    gone = [[0.2, 0.55], [0.8, 0.55], [0.8, 0.92], [0.2, 0.92]]
    recs = records(still)
    recs[5]["grid"] = [match("jafar", 20, gone)]
    assert pile.motion_cuts(recs, PLACE, key, 10, peaks) == {5}
    # outra arte depois do pico: a troca já aparece, nada a cortar
    assert pile.motion_cuts(records([("jafar", 20)] * 5 + [None] * 3 + [("genie", 20)] * 5), PLACE, key, 10, peaks) == set()
    # sem a mesma arte firme no lugar depois (só a carta de passagem, fraca), não
    assert pile.motion_cuts(records([("jafar", 20)] * 5 + [None] * 3 + [("jafar", 6)] + [None] * 4), PLACE, key, 10, peaks) == set()
    # e um movimento pequeno (a mão parada por cima) não é pico
    assert pile.motion_peaks([(k / 30, 0.2) for k in range(30)]) == []
    # o pico no quadro de maior movimento: o começo pode ser a mão se preparando, 0,4 s antes da troca
    slow = [(0.0, 0.31), (0.2, 0.33), (0.4, 0.62), (0.45, 0.4)]
    assert pile.motion_peaks(slow, 0.3) == [0.0] and pile.motion_peaks(slow, 0.3, at_max=True) == [0.4]


def test_a_video_flipped_in_rhythm_has_one_card_per_beat():
    """A #162 vira uma carta a cada ~1,1 s: 98% dos intervalos entre picos ficam no compasso, e cada pico é uma troca. As pilhas
    de Magic e de Pokémon da bancada (a mão ajeitando, a carta mostrada por mais tempo) ficam de 50 a 64%: sem compasso."""
    steady = [1.1 * k + (0.08 if k % 3 == 0 else -0.05) for k in range(1, 40)]
    beat = pile.rhythm(steady)
    assert beat is not None and abs(beat - 1.1) < 0.1
    # a mão ajeitando a carta dá um pico fora do compasso: não é troca
    assert 12.65 not in pile.on_beat(sorted(steady + [12.65]), beat)
    assert len(pile.on_beat(steady, beat)) == len(steady)
    # o ritmo irregular não é compasso; e poucos picos não dizem nada
    irregular = list(np.cumsum([0.6, 2.5, 1.0, 0.4, 1.8, 3.0, 0.9, 1.2, 0.5, 2.2, 1.4, 0.7, 2.8, 1.1, 0.3]))
    assert pile.rhythm(irregular) is None
    assert pile.rhythm(steady[:8]) is None


def test_a_hole_in_a_video_in_rhythm_is_one_card_per_beat_even_with_the_name_of_the_neighbor():
    """Com compasso, o trecho do buraco entre dois picos é uma carta inteira: a Jafar entre dois puxões, com a Jafar antes e
    depois, é outra cópia (sem compasso, a vizinha lida no buraco era a mão por cima). As pontas sem pico são o fim e o começo das
    vizinhas e não viram nada (o "Charge!" da #162 era o fim de um Mickey)."""
    sharp = {i: float(i % 5) for i in range(0, 80)}
    sampled = list(range(0, 80, 2))
    whole = pile._beat_pieces(10, 49, [21.0, 32.0, 43.0], 11.0, 79, sampled, sharp)
    assert [(w[0], w[1]) for w in whole] == [(21, 31), (32, 42)]
    # o trecho curto entre dois picos (menos da metade do compasso) não é uma carta inteira
    assert [(w[0], w[1]) for w in pile._beat_pieces(10, 49, [21.0, 24.0, 43.0], 11.0, 79, sampled, sharp)] == [(24, 42)]
    # o começo e o fim do vídeo contam como troca: a primeira carta, sem pico antes dela
    assert [(w[0], w[1]) for w in pile._beat_pieces(0, 30, [11.0, 22.0], 11.0, 79, sampled, sharp)] == [(0, 10), (11, 21)]
    assert [(w[0], w[1]) for w in pile._beat_pieces(60, 79, [68.0], 11.0, 79, sampled, sharp)] == [(68, 79)]
    assert pile._beat_pieces(60, 79, [68.0], 11.0, 79, sampled, sharp)[0][3]  # encosta no fim do vídeo: só carta decidida
    assert not any(w[3] for w in pile._beat_pieces(10, 49, [21.0, 32.0, 43.0], 11.0, 79, sampled, sharp))
    # a carta de 2 quadros logo depois do pico (quadros 39 e 40, o pico no 38) é a carta desse compasso: o resto do buraco
    # (41 a 47, até o pico 48) não é outra
    assert pile._beat_pieces(41, 47, [38.0, 48.0], 10.0, 79, sampled, sharp) == []
    assert [(w[0], w[1]) for w in pile._beat_pieces(41, 47, [40.5, 48.0], 10.0, 79, sampled, sharp)] == [(41, 47)]


def test_the_pile_events_split_where_the_trace_says_a_copy_starts(monkeypatch):
    """A ligação: os cortes do rastro chegam ao `segment` (com a chave desligada, não)."""
    from types import SimpleNamespace

    from cardline import scan

    recs = records([(0, 60)] * 6 + [(0, 8)] + [(0, 60)] * 6)
    monkeypatch.setattr(pile, "recover", lambda *a, **k: None)
    monkeypatch.setattr(pile, "trace_cuts", lambda settings, info, windows, *rest: {7} if windows else set())
    monkeypatch.setattr(scan.db, "card", lambda con, cid: {"set_code": "x", "name": "m", "version": None})
    ref = SimpleNamespace(groups=[0] * 10, card_ids=["m"] * 10)
    for on, copies in ((True, 2), (False, 1)):
        settings = SimpleNamespace(pile_mode=False, pile_more_sets=False, pile_trace=on, pile_holes=False, workers=1)
        s = pile_scan(settings, "pilha", recs, [event(n) for n in range(10)], ref)
        run_pile(s)
        assert len(s.events) == copies


def test_each_set_of_the_full_index_search_builds_its_trees_from_a_fresh_seed(monkeypatch):
    """O FLANN monta árvores aleatórias. Semeado uma vez por processo, o set dependia dos que o processo montou antes, e a
    reconferência, de quantos processos rodavam: na #88, com 3 em vez de 6, a The Misty Mountains Cold (a certa) virou The
    Brothers' War (medido: a mesma busca, com os sets em outra ordem, achava 9 pontos na certa ou 17 na errada). Com cartas
    sintéticas o FLANN acha os vizinhos exatos e o efeito não aparece; aqui fica a regra: cada set pelo `set_matcher`, que semeia
    antes de montar (ou lê as árvores dessa semente: `test_matcher`)."""
    import cardline.matcher

    events = []
    monkeypatch.setattr(pile.np, "load", lambda path: type("Z", (), {"__enter__": lambda s: {"counts": np.ones(3)},
                                                                       "__exit__": lambda s, *a: None})())

    class Recorder:
        def __init__(self, ref):
            self.ref = ref

        def match(self, gray, candidates):
            return []

    monkeypatch.setattr(cardline.matcher, "set_matcher", lambda settings, code, per_card, features: events.append(code) or Recorder(code))
    pile._search("/tmp", ["a", "b", "c"], [np.zeros((4, 4), np.uint8)], 100)
    assert events == ["a", "b", "c"]


def test_a_hole_is_a_long_stretch_without_a_firm_card_between_two_cards():
    events = [{"frames": [{"i": 0}, {"i": 5}]}, {"frames": [{"i": 12}, {"i": 20}]}, {"frames": [{"i": 22}, {"i": 30}]}]
    assert pile.holes(events, 10) == [(6, 11)]  # 6 quadros sem carta; os 1 de 20 a 22 são só a troca


def test_the_title_read_finds_the_name_even_with_a_letter_wrong():
    names = {pile.norm_name(n): n for n in ("Fabled Passage", "Honorable Passage", "Path of Ancestry", "Slate of Ancestry",
                                            "Glóin the Mighty // Easy Pickings")}
    name, ratio, margin = pile.name_of("Fabled Dassage", names)  # a #88: o reflexo da foil virou o P num D
    assert name == "Fabled Passage" and ratio >= pile.TITLE_MIN and margin >= pile.TITLE_MARGIN
    assert pile.name_of("Path | ofAncestry", names)[0] == "Path of Ancestry"
    assert pile.name_of("Gloin the Mighty", names)[0] == "Glóin the Mighty // Easy Pickings"  # a face da frente, sem acento
    assert pile.name_of("7", names) is None  # pouco texto


def test_what_a_hole_is_by_its_title_its_candidates_and_their_check():
    names = {"fab-eld": "Fabled Passage", "fab-blb": "Fabled Passage", "path": "Path of Ancestry", "tower": "Command Tower",
             "plains": "Plains"}
    printings = {"Fabled Passage": ["fab-eld", "fab-blb"], "Path of Ancestry": ["path"], "Command Tower": ["tower"], "Plains": ["plains"]}
    decide = lambda titles, light, points, neighbors=(): pile.decide(titles, light, points, lambda n: printings.get(n, []),  # noqa: E731
                                                                      names.get, set(neighbors))
    fab = ("Fabled Passage", 0.92, 0.23)
    # o título em 2 quadros e a imagem confirmando uma impressão: a carta, pelo título (a Fabled Passage foil da #88)
    assert decide([fab, fab, None], {}, {"fab-eld": 10, "fab-blb": 0}) == {"card_id": "fab-eld", "by": "título", "points": 10}
    # sem título, a candidata que firma no índice completo (a Path of Ancestry da #88: 7 e 8 pontos no leve, 45 no completo)
    assert decide([None, None, None], {"path": 8}, {"path": 45}) == {"card_id": "path", "by": "reconferência", "points": 45}
    # o completo sem confirmar (o reflexo apaga a arte), mas o leve vendo ali essa impressão: o título e a imagem concordam (a
    # Let the Storm Rage On da #162: 14 pontos no leve, nenhum no completo)
    assert decide([fab, fab, fab], {"fab-blb": 14}, {}) == {"card_id": "fab-blb", "by": "título", "points": 14}
    # o título pela metade (o polegar em cima da Simba, 0,80) em 2 quadros, com a imagem vendo uma impressão dele
    half = ("Path of Ancestry", 0.81, 0.15)
    assert decide([half, half, None], {"path": 8}, {}) == {"card_id": "path", "by": "título", "points": 8}
    assert "suggestions" in decide([half, half, None], {}, {})  # sem a imagem, não
    # o título sem a imagem confirmar, ou a candidata sem firmar: sugestões, o título primeiro
    out = decide([fab, fab, ("Plains", 0.82, 0.1)], {"tower": 7}, {"fab-eld": 3, "tower": 9})
    assert out == {"suggestions": [{"card_id": "fab-eld", "by": "título"}, {"card_id": "plains", "by": "título"},
                                   {"card_id": "tower", "by": "imagem"}]}
    # um título lido pela metade não vira sugestão (a #88: "ective inier" virava Scrivener, 0,7 com folga de 0,03)
    names["scrivener"] = "Scrivener"
    printings["Scrivener"] = ["scrivener"]
    assert decide([("Scrivener", 0.7, 0.03), None, None], {}, {}) is None
    # um título lido só uma vez não basta para valer sozinho
    assert "suggestions" in decide([fab, None, None], {}, {"fab-eld": 10})
    # o buraco que é a carta de antes ou de depois (a mão por cima) não vira nada, nem a candidata que é ela
    assert decide([fab, fab, fab], {}, {"fab-eld": 30}, neighbors={"Fabled Passage"}) is None
    assert decide([None, None, None], {"tower": 8}, {"tower": 40}, neighbors={"Command Tower"}) is None
    # e sem nada lido nem visto, nada; nem com uma candidata parecida de leve demais (a #105: Explore com 5 pontos)
    assert decide([None, None, None], {}, {}) is None
    assert decide([None, None, None], {"tower": 5}, {}) is None


def test_a_lorcana_hole_takes_the_printing_of_the_version_read_with_the_name():
    """As Pete da #162: "PETE" e "Games Referee" lidos em 3 quadros, e a imagem sem pontos (o reflexo). A impressão sugerida
    saía pela imagem, na versão errada (Bad Guy). O nome e a versão lidos com firmeza valem sem a imagem."""
    prints = {("Pete", None): ["bad-guy", "referee"], ("Pete", "Games Referee"): ["referee"]}
    names = {"bad-guy": "Pete", "referee": "Pete"}
    decide = lambda titles, light, points: pile.decide(titles, light, points, lambda n, v=None: prints.get((n, v), []),  # noqa: E731
                                                       names.get, set())
    read = ("Pete", 1.0, 0.2, "Games Referee")
    assert decide([read, read, ("Pete", 1.0, 0.2)], {}, {"bad-guy": 3}) == {"card_id": "referee", "by": "título", "points": 0}
    # a versão lida uma vez só não decide sozinha: fica a sugestão
    assert "suggestions" in decide([read, ("Pete", 1.0, 0.2), ("Pete", 1.0, 0.2)], {}, {})


def test_a_whole_card_in_rhythm_with_only_the_name_read_takes_the_printing_of_the_copy_next_to_it():
    """A Pete dos 64,5 s da #162: "PETE" lido em 3 quadros, a linha da versão coberta pelo polegar e a imagem sem pontos. No
    compasso é outra cópia da Pete colada a ela, e fica com a impressão dela; sem a vizinha de mesmo nome, continua sugestão."""
    pete = ("Pete", 1.0, 0.2)
    piece = {"lo": 45, "hi": 55, "titles": [pete, pete, None]}
    names = {"referee": "Pete", "broom": "Magic Broom"}
    found = [{"card_id": "referee", "start": 35, "end": 44}]
    events = [{"card": 0, "frames": [{"i": 20}, {"i": 33}]}]
    card_of = {0: ("broom", "4")}.get
    assert pile._like_neighbor(piece, events, found, card_of, names.get, 11.0) == {"card_id": "referee", "by": "título", "points": 0}
    assert pile._like_neighbor(piece, events, [], card_of, names.get, 11.0) is None  # a vizinha é outra carta
    assert pile._like_neighbor({**piece, "titles": [pete, None, None]}, events, found, card_of, names.get, 11.0) is None
    # uma leitura firme e o mesmo nome em mais duas fracas (o polegar em cima do nome) também
    weak = [pete, ("Pete", 0.67, 0.07), ("Pete", 0.6, 0.05)]
    assert pile._like_neighbor({**piece, "titles": weak}, events, found, card_of, names.get, 11.0)["card_id"] == "referee"
    assert pile._like_neighbor({**piece, "titles": weak[:2]}, events, found, card_of, names.get, 11.0) is None


def test_the_holes_are_looked_at_in_their_sharpest_frames(tmp_path, monkeypatch):
    """A ligação dentro da pilha: os quadros do buraco são lidos, as candidatas vistas ali e as impressões do nome lido são
    conferidas, e o resultado traz o trecho e o recorte."""
    from cardline import db as dbm
    from cardline.config import Settings

    settings = Settings(root=tmp_path)
    con = dbm.connect(tmp_path / "c.db")
    dbm.upsert_card_rows(con, [{"id": "path-ltc", "game": "magic", "set_code": "mtg-ltc", "number": "322", "name": "Path of Ancestry"},
                               {"id": "tower-ltc", "game": "magic", "set_code": "mtg-ltc", "number": "301", "name": "Command Tower"},
                               {"id": "expanse-ltc", "game": "magic", "set_code": "mtg-ltc", "number": "337", "name": "Terramorphic Expanse"}],
                         "2026-10-21T00:00:00")
    gray = {3 + k: np.full((40, 30), k * 10, np.uint8) for k in range(6)}  # os quadros 3 a 8, o último o mais nítido
    color = {3 + k: np.zeros((40, 30, 3), np.uint8) for k in range(6)}
    places = []
    monkeypatch.setattr(pile, "_hole_crops", lambda info, place, a, b, fps, side: places.append((place, a, b)) or (gray, color))
    monkeypatch.setattr(pile, "sharpness", lambda g: float(g[0, 0]))
    monkeypatch.setattr(pile, "read_title", lambda crop, band, lines=False: "Path | ofAncestry")
    checked = []
    monkeypatch.setattr(pile, "card_points", lambda s, code, crops, f, cache=None, where=None: checked.append((code, len(crops))) or {"path-ltc": 45})
    entries = {0: ("tower-ltc", "mtg-ltc"), 1: ("path-ltc", "mtg-ltc"), 2: ("expanse-ltc", "mtg-ltc")}
    events = [{"card": 0, "frames": [{"i": 0}, {"i": 2}]}, {"card": 2, "frames": [{"i": 9}, {"i": 12}]}]
    records = [{"i": i, "grid": [match(1, 7)] if i in (4, 5) else []} for i in range(13)]
    out = pile.inspect_holes(settings, None, con, "magic", records, events, PLACE, entries.get, ["mtg-ltc"], 10, 100, 100,
                             lambda f, m: None)
    assert [(h["card_id"], h["by"], h["start"], h["end"]) for h in out] == [("path-ltc", "título", 3, 8)]
    assert checked == [("mtg-ltc", pile.HOLE_FRAMES)] and out[0]["best"] == 8  # o mais nítido
    assert places == [(PLACE, 3, 8)]  # sem carta firme por perto, o lugar geral da pilha
    # o recorte é o quadro em que a carta decidida casou (o mais nítido podia mostrar a vizinha: a Misty Rainforest da #105)
    monkeypatch.setattr(pile, "card_points", lambda s, code, crops, f, cache=None, where=None:
                        (where.update({"path-ltc": 2}) if where is not None else None) or {"path-ltc": 45})
    out = pile.inspect_holes(settings, None, con, "magic", records, events, PLACE, entries.get, ["mtg-ltc"], 10, 100, 100,
                             lambda f, m: None)
    assert out[0]["best"] == 6  # o terceiro dos mais nítidos (8, 7, 6)


def test_a_lorcana_hole_is_named_by_the_title_and_the_version_read_line_by_line(tmp_path, monkeypatch):
    """Na #162 (um deck de Lorcana em sleeves com reflexo), Let the Storm Rage On, Simba, Mr. Smee e Pete ficavam para conferir
    com o título legível no recorte: o Lorcana não tinha a faixa do título. Ela é lida por linha (o nome e a versão em linhas
    próprias) e a impressão sai da imagem, entre as do nome lido."""
    from cardline import db as dbm
    from cardline.config import Settings

    settings = Settings(root=tmp_path)
    con = dbm.connect(tmp_path / "c.db")
    dbm.upsert_card_rows(con, [{"id": "smee", "game": "lorcana", "set_code": "3", "number": "184", "name": "Mr. Smee", "version": "Bumbling Mate"},
                               {"id": "smee-steady", "game": "lorcana", "set_code": "1", "number": "15", "name": "Mr. Smee", "version": "Steady Hand"},
                               {"id": "jafar", "game": "lorcana", "set_code": "2", "number": "183", "name": "Jafar", "version": "Dreadnought"},
                               {"id": "broom", "game": "lorcana", "set_code": "4", "number": "48", "name": "Magic Broom", "version": "Illuminary Keeper"}],
                         "2026-11-04T00:00:00")
    gray = {3 + k: np.full((40, 30), k * 10, np.uint8) for k in range(6)}
    color = {3 + k: np.zeros((40, 30, 3), np.uint8) for k in range(6)}
    monkeypatch.setattr(pile, "_hole_crops", lambda info, place, a, b, fps, side: (gray, color))
    monkeypatch.setattr(pile, "sharpness", lambda g: float(g[0, 0]))
    bands = []
    monkeypatch.setattr(pile, "read_title", lambda crop, band, lines=False: bands.append((band, lines)) or "MR.SMEE 3\nBurnbling Mate\nStoryborn·Ally- Pirate")
    monkeypatch.setattr(pile, "card_points", lambda s, code, crops, f, cache=None, where=None: {"smee": 14} if code == "3" else {"smee-steady": 3})
    entries = {0: ("jafar", "2"), 1: ("broom", "4"), 2: ("smee", "3")}
    events = [{"card": 0, "frames": [{"i": 0}, {"i": 2}]}, {"card": 1, "frames": [{"i": 9}, {"i": 12}]}]
    records = [{"i": i, "grid": [match(2, 6)] if i in (4, 5) else []} for i in range(13)]  # o índice leve viu de leve
    out = pile.inspect_holes(settings, None, con, "lorcana", records, events, PLACE, entries.get, ["2", "3", "4"], 10, 100, 100,
                             lambda f, m: None)
    assert [(h["card_id"], h["by"]) for h in out] == [("smee", "título")]
    assert bands and all(b == (games.get("lorcana").title_band, True) for b in bands)


def test_a_hole_named_by_the_title_does_not_take_the_enchanted_printing_without_the_picture(tmp_path, monkeypatch):
    """A segunda Jafar da #162: "JAFAR / Striking Illusionist" lido no buraco, e a imagem sem pontos (o reflexo). A lendária (3/42)
    e a encantada (3/208) têm o mesmo nome e a mesma versão; o empate caía na encantada, de outra arte."""
    from cardline import db as dbm
    from cardline.config import Settings

    con = dbm.connect(tmp_path / "c.db")
    dbm.upsert_card_rows(con, [
        {"id": "jafar-208", "game": "lorcana", "set_code": "3", "number": "208", "name": "Jafar", "version": "Striking Illusionist", "rarity": "Enchanted"},
        {"id": "jafar-42", "game": "lorcana", "set_code": "3", "number": "42", "name": "Jafar", "version": "Striking Illusionist", "rarity": "Legendary"},
        {"id": "genie", "game": "lorcana", "set_code": "6", "number": "53", "name": "Genie", "version": "Wish Fulfilled"},
        {"id": "mickey", "game": "lorcana", "set_code": "4", "number": "187", "name": "Mickey Mouse", "version": "Playful Sorcerer"}],
        "2026-11-05T00:00:00")
    gray = {3 + k: np.full((40, 30), k * 10, np.uint8) for k in range(6)}
    color = {3 + k: np.zeros((40, 30, 3), np.uint8) for k in range(6)}
    monkeypatch.setattr(pile, "_hole_crops", lambda *a: (gray, color))
    monkeypatch.setattr(pile, "sharpness", lambda g: float(g[0, 0]))
    monkeypatch.setattr(pile, "read_title", lambda crop, band, lines=False: "JAFAR 7\nStriking Illusionist\nFloodborn·Villain")
    monkeypatch.setattr(pile, "card_points", lambda *a, **k: {})
    import cardline.index
    monkeypatch.setattr(cardline.index, "index_path", lambda settings, code: tmp_path)
    entries = {0: ("genie", "6"), 1: ("mickey", "4")}
    events = [{"card": 0, "frames": [{"i": 0}, {"i": 2}]}, {"card": 1, "frames": [{"i": 9}, {"i": 12}]}]
    out = pile.inspect_holes(Settings(root=tmp_path), None, con, "lorcana", [], events, PLACE, entries.get, ["3", "4", "6"], 10, 100, 100,
                             lambda f, m: None)
    assert [(h["card_id"], h["by"]) for h in out] == [("jafar-42", "título")]


def test_a_hole_does_not_take_the_look_alike_of_the_card_next_to_it(tmp_path, monkeypatch):
    """Na #125, o Air Balloon que a pilha já descartava (a parecida da Future Booster Energy Capsule, candidata em vários quadros
    dela) voltava pelo buraco logo depois, conferido no índice completo."""
    from cardline import db as dbm
    from cardline.config import Settings

    settings = Settings(root=tmp_path)
    con = dbm.connect(tmp_path / "c.db")
    dbm.upsert_card_rows(con, [{"id": "capsule", "game": "pokemon", "set_code": "pkm-sv05", "number": "149", "name": "Future Booster Energy Capsule"},
                               {"id": "balloon", "game": "pokemon", "set_code": "pkm-me01", "number": "166", "name": "Air Balloon"},
                               {"id": "rod", "game": "pokemon", "set_code": "pkm-sv02", "number": "188", "name": "Super Rod"}],
                         "2026-10-26T00:00:00")
    gray = {3 + k: np.full((40, 30), k * 10, np.uint8) for k in range(6)}
    color = {3 + k: np.zeros((40, 30, 3), np.uint8) for k in range(6)}
    monkeypatch.setattr(pile, "_hole_crops", lambda info, place, a, b, fps, side: (gray, color))
    monkeypatch.setattr(pile, "sharpness", lambda g: float(g[0, 0]))
    monkeypatch.setattr(pile, "read_title", lambda crop, band, lines=False: "")
    monkeypatch.setattr(pile, "card_points", lambda s, code, crops, f, cache=None, where=None: {"balloon": 30} if code == "pkm-me01" else {})
    entries = {0: ("capsule", "pkm-sv05"), 1: ("balloon", "pkm-me01"), 2: ("rod", "pkm-sv02")}
    events = [{"card": 0, "frames": [{"i": 0}, {"i": 1}, {"i": 2}]}, {"card": 2, "frames": [{"i": 9}, {"i": 12}]}]
    records = [{"i": i, "matches": [], "grid": [match(1, 7)] if i in (4, 5) else []} for i in range(13)]
    hole = lambda: pile.inspect_holes(settings, None, con, "pokemon", records, events, PLACE, entries.get, ["pkm-sv05"], 10, 100, 100,  # noqa: E731
                                      lambda f, m: None)
    assert [h.get("card_id") for h in hole()] == ["balloon"]  # sem ter sido candidata na vizinha, o buraco é o Air Balloon
    for i in (0, 1, 2):
        records[i]["matches"] = [match(0, 40), match(1, 12)]
    assert hole() == []


def test_the_full_index_check_says_in_which_crop_each_card_matched(tmp_path):
    from PIL import Image

    from cardline.config import Settings
    from cardline.index import build_set_index, image_path

    settings = Settings(root=tmp_path)
    rng = np.random.default_rng(4)
    art = np.full((700, 500, 3), 128, np.uint8)
    for _ in range(160):
        x, y = int(rng.integers(0, 460)), int(rng.integers(0, 660))
        cv2.rectangle(art, (x, y), (x + int(rng.integers(8, 60)), y + int(rng.integers(8, 60))), [int(v) for v in rng.integers(0, 256, 3)], -1)
    path = image_path(settings, "mtg-aaa", "mtg-aaa-1")
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(art).save(path, "JPEG", quality=95)
    build_set_index(settings, "mtg-aaa", ["mtg-aaa-1"])
    gray = cv2.cvtColor(cv2.resize(art, (420, 588)), cv2.COLOR_RGB2GRAY)
    where: dict = {}
    points = pile.card_points(settings, "mtg-aaa", [np.zeros_like(gray), gray, cv2.GaussianBlur(gray, (0, 0), 3)], 4000, None, where)
    assert points["mtg-aaa-1"] >= 12 and where == {"mtg-aaa-1": 1}


def test_points_only_in_a_band_of_the_card_do_not_count_in_a_hole(tmp_path, monkeypatch):
    """O buraco que mostra só a faixa de baixo da carta (a moldura que as cartas do mesmo tipo dividem) não confirma carta
    nenhuma: na #125, a Cheren casou 25 pontos só na faixa de Apoiador da Professor's Research que saía."""
    from PIL import Image

    from cardline.config import Settings
    from cardline.index import build_set_index, image_path

    settings = Settings(root=tmp_path)
    rng = np.random.default_rng(4)
    art = np.full((700, 500, 3), 128, np.uint8)
    for _ in range(400):
        x, y = int(rng.integers(0, 480)), int(rng.integers(0, 680))
        cv2.rectangle(art, (x, y), (x + int(rng.integers(6, 30)), y + int(rng.integers(6, 30))), [int(v) for v in rng.integers(0, 256, 3)], -1)
    path = image_path(settings, "mtg-aaa", "mtg-aaa-1")
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(art).save(path, "JPEG", quality=95)
    build_set_index(settings, "mtg-aaa", ["mtg-aaa-1"])
    gray = cv2.cvtColor(cv2.resize(art, (420, 588)), cv2.COLOR_RGB2GRAY)
    band = np.full_like(gray, 128)
    band[-90:] = gray[-90:]  # só a faixa de baixo à vista
    assert pile.card_points(settings, "mtg-aaa", [gray], 4000)["mtg-aaa-1"] >= 12
    assert pile.card_points(settings, "mtg-aaa", [band], 4000) == {}
    monkeypatch.setattr(pile, "HOLE_SPREAD", 0.0)
    assert pile.card_points(settings, "mtg-aaa", [band], 4000).get("mtg-aaa-1", 0) >= 6  # a faixa casa: é a altura que não vale


def test_the_holes_check_each_set_once_and_the_points_go_back_to_each_hole(tmp_path):
    """A conferência dos buracos por set (`points_by_set`): o índice de cada set é montado uma vez para todos os pedidos que o
    querem, em processos, e cada pedido recebe os pontos (e o recorte de cada carta) que teria conferindo sozinho, aqui mesmo."""
    from PIL import Image

    from cardline.config import Settings
    from cardline.index import build_set_index, image_path

    settings = Settings(root=tmp_path)
    rng = np.random.default_rng(5)
    arts = {}
    for code, cid in (("mtg-aaa", "mtg-aaa-1"), ("mtg-aaa", "mtg-aaa-2"), ("mtg-bbb", "mtg-bbb-1")):
        art = np.full((700, 500, 3), 128, np.uint8)
        for _ in range(160):
            x, y = int(rng.integers(0, 460)), int(rng.integers(0, 660))
            cv2.rectangle(art, (x, y), (x + int(rng.integers(8, 60)), y + int(rng.integers(8, 60))), [int(v) for v in rng.integers(0, 256, 3)], -1)
        path = image_path(settings, code, cid)
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(art).save(path, "JPEG", quality=95)
        arts[cid] = cv2.cvtColor(cv2.resize(art, (420, 588)), cv2.COLOR_RGB2GRAY)
    build_set_index(settings, "mtg-aaa", ["mtg-aaa-1", "mtg-aaa-2"])
    build_set_index(settings, "mtg-bbb", ["mtg-bbb-1"])
    blank = np.zeros_like(arts["mtg-aaa-1"])
    asks = [(["mtg-aaa"], [blank, arts["mtg-aaa-2"]]), (["mtg-bbb", "mtg-aaa"], [arts["mtg-bbb-1"], arts["mtg-aaa-1"]]),
            (["mtg-zzz"], [arts["mtg-aaa-1"]])]  # o mtg-zzz não tem índice
    alone = pile.points_by_set(settings, asks, 4000, workers=1)
    assert pile.points_by_set(settings, asks, 4000, workers=2) == alone
    assert alone[0]["mtg-aaa"][0]["mtg-aaa-2"] >= 12 and alone[0]["mtg-aaa"][1]["mtg-aaa-2"] == 1
    assert alone[1]["mtg-bbb"][1] == {"mtg-bbb-1": 0} and alone[1]["mtg-aaa"][1]["mtg-aaa-1"] == 1
    assert alone[2] == {"mtg-zzz": ({}, {})}


def test_the_place_of_a_hole_is_where_the_cards_next_to_it_sat():
    # a #88: a pilha anda, e o lugar geral (a mediana do vídeo) cortava o título da Fabled Passage
    low = [[0.2, 0.40], [0.8, 0.40], [0.8, 0.77], [0.2, 0.77]]
    recs = [{"i": i, "grid": [match("a", 40, low)]} for i in (1, 2)] + [{"i": i, "grid": [match("b", 40, low)]} for i in (9, 10)]
    recs.append({"i": 0, "grid": [match("z", 40, [[0.0, 0.0], [0.1, 0.0], [0.1, 0.1], [0.0, 0.1]])]})  # fora da pilha
    assert np.allclose(pile.local_place(recs, PLACE, 3, 8), low)
    assert pile.local_place([], PLACE, 3, 8) == PLACE


def test_what_the_holes_reveal_reaches_the_scan_as_a_card_and_as_an_unidentified_card(tmp_path, monkeypatch):
    """A ligação de ponta a ponta: um vídeo de pilha de verdade, e o que os buracos acharam (aqui, simulado) chega ao scan.json:
    a carta achada entra na lista, no lugar dela, e a não identificada vira item para a pessoa dizer qual é."""
    import dataclasses
    import subprocess

    from PIL import Image

    from cardline import db as dbm
    from cardline import scan
    from cardline.config import Settings
    from cardline.index import build_set_index, image_path
    from cardline.video import ffmpeg_exe

    settings = Settings(root=tmp_path, pile_holes=True)
    rng = np.random.default_rng(8)
    art = np.full((700, 500, 3), 128, np.uint8)
    for _ in range(160):  # formas com cantos fortes: os pontos sobrevivem à compressão do vídeo
        x, y = int(rng.integers(0, 460)), int(rng.integers(0, 660))
        cv2.rectangle(art, (x, y), (x + int(rng.integers(8, 60)), y + int(rng.integers(8, 60))), [int(v) for v in rng.integers(0, 256, 3)], -1)
    path = image_path(settings, "mtg-aaa", "mtg-aaa-1")
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(art).save(path, "JPEG", quality=95)
    build_set_index(settings, "mtg-aaa", ["mtg-aaa-1"])
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    con = dbm.connect(settings.db_path)
    dbm.upsert_card_rows(con, [{"id": "mtg-aaa-1", "game": "magic", "set_code": "mtg-aaa", "number": "1", "name": "Uma", "rarity": "rare"},
                               {"id": "mtg-bbb-7", "game": "magic", "set_code": "mtg-bbb", "number": "7", "name": "Outra", "rarity": "rare"}],
                         "2026-10-21T00:00:00")
    con.commit()
    frames = tmp_path / "frames"
    frames.mkdir()
    for k in range(30):  # 3 s a 10 quadros por segundo, a carta parada no mesmo lugar
        canvas = np.full((900, 700, 3), 60, np.uint8)
        canvas[100:800, 100:600] = art
        Image.fromarray(canvas).save(frames / f"{k:03d}.png")
    video = tmp_path / "pilha.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-framerate", "10", "-i", str(frames / "%03d.png"), "-crf", "5",  # a textura sobrevive
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    jpg = cv2.imencode(".jpg", art)[1]
    found = [{"card_id": "mtg-bbb-7", "by": "título", "points": 10, "start": 12, "end": 15, "best": 13, "crop": jpg, "quad": PLACE},
             {"suggestions": [{"card_id": "mtg-aaa-1", "by": "imagem"}], "start": 20, "end": 24, "best": 22, "crop": jpg, "quad": PLACE},
             # o buraco que leu a própria carta que está ali (a reconferência a acertou depois): não é outra cópia
             {"card_id": "mtg-aaa-1", "by": "título", "points": 10, "start": 5, "end": 8, "best": 6, "crop": jpg, "quad": PLACE}]
    monkeypatch.setattr(pile, "recover", lambda *a, **k: 0)
    monkeypatch.setattr(pile, "inspect_holes", lambda *a, **k: list(found))
    from cardline import footer
    given = {}
    monkeypatch.setattr(footer, "apply", lambda con, cards, run_dir, progress, extra=None, settings=None: given.update(extra=extra) or (0, 0))
    progress = lambda f, m: None  # noqa: E731
    res = scan.scan_video(dataclasses.replace(settings, footer_ocr=True), video, tmp_path / "r1", ["mtg-aaa"], progress, "cadastro",
                          "magic", mode="pilha")
    # o rodapé recebe os outros quadros de cada carta, para quando o melhor não disser nada
    assert given["extra"]["01"] and all(isinstance(j, np.ndarray) for j in given["extra"]["01"])
    hole = next(c for c in res["cards"] if c["uid"] == "h1")
    assert (hole["card_id"], hole["found_by"], hole["t"], hole["t_end"]) == ("mtg-bbb-7", "título", 1.2, 1.5)
    assert (hole["best_t"], hole["best_quad"]) == (1.3, PLACE)  # o quadro do recorte: refeito na resolução do vídeo, como os outros
    assert [c["name"] for c in res["cards"]].count("Uma") == 1  # o buraco que repetia a carta parada saiu
    # o tempo em tela de verdade (o último quadro em que a carta foi vista, não o começo da seguinte) e onde ela estava
    card = next(c for c in res["cards"] if c["uid"] == "01")
    assert card["t"] == 0.0 and 2.5 <= card["t_end"] <= 2.9 and card["t"] <= card["best_t"] <= card["t_end"]
    assert len(card["best_quad"]) == 4
    assert [c["slot"] for c in res["cards"]] == list(range(1, len(res["cards"]) + 1))  # a ordem do vídeo
    assert [(u["uid"], u["reason"], u["candidates"]) for u in res["unsure"]] == [("u1", "unknown", [{"card_id": "mtg-aaa-1", "by": "imagem"}])]
    assert (tmp_path / "r1" / hole["crop"]).exists() and (tmp_path / "r1" / res["unsure"][0]["crop"]).exists()
    off = scan.scan_video(dataclasses.replace(settings, pile_holes=False), video, tmp_path / "r2", ["mtg-aaa"], progress, "cadastro",
                          "magic", mode="pilha")
    assert not any(c["uid"].startswith("h") for c in off["cards"]) and off["unsure"] == []


def test_a_hole_frame_showing_a_piece_of_the_next_card_does_not_decide(tmp_path, monkeypatch):
    """A troca: o quadro mais nítido do buraco pode ser a carta seguinte chegando, lida pela metade ("Dragon", de Dragonlord
    Atarka, na #105). Ele não decide nem vira sugestão; os outros quadros decidem."""
    from cardline import db as dbm
    from cardline.config import Settings

    con = dbm.connect(tmp_path / "c.db")
    dbm.upsert_card_rows(con, [{"id": "atarka", "game": "magic", "set_code": "mtg-sld", "number": "1", "name": "Dragonlord Atarka"},
                               {"id": "dragon", "game": "magic", "set_code": "mtg-unk", "number": "2", "name": "Dragon"},
                               {"id": "path", "game": "magic", "set_code": "mtg-ltc", "number": "322", "name": "Path of Ancestry"},
                               {"id": "tower", "game": "magic", "set_code": "mtg-ltc", "number": "301", "name": "Command Tower"}],
                         "2026-10-21T00:00:00")
    gray = {3 + k: np.full((40, 30), k * 10, np.uint8) for k in range(6)}
    color = {3 + k: np.full((40, 30, 3), k, np.uint8) for k in range(6)}
    monkeypatch.setattr(pile, "_hole_crops", lambda *a: (gray, color))
    monkeypatch.setattr(pile, "sharpness", lambda g: float(g[0, 0]))
    # os quadros mais nítidos (8 e 7) mostram a carta seguinte chegando; os outros, a do buraco
    monkeypatch.setattr(pile, "read_title", lambda crop, band, lines=False: "Dragon" if crop[0, 0, 0] >= 4 else "Path of Ancestry")
    monkeypatch.setattr(pile, "card_points", lambda s, code, crops, f, cache=None, where=None: {"path": 30} if code == "mtg-ltc" else {})
    import cardline.index
    monkeypatch.setattr(cardline.index, "index_path", lambda settings, code: tmp_path)  # todo set tem índice
    entries = {0: ("tower", "mtg-ltc"), 2: ("atarka", "mtg-sld")}
    events = [{"card": 0, "frames": [{"i": 0}, {"i": 2}]}, {"card": 2, "frames": [{"i": 9}, {"i": 12}]}]
    out = pile.inspect_holes(Settings(root=tmp_path), None, con, "magic", [], events, PLACE, entries.get, ["mtg-ltc"], 10, 100, 100,
                             lambda f, m: None)
    assert [(h["card_id"], h["by"]) for h in out] == [("path", "título")]


def test_the_points_of_each_crop_are_found_once_for_every_set_of_the_full_index_search(monkeypatch):
    """O SIFT de um recorte dá sempre os mesmos pontos: achados uma vez, servem para todos os sets (eram refeitos a cada set)."""
    import cardline.matcher

    monkeypatch.setattr(pile.np, "load", lambda path: type("Z", (), {"__enter__": lambda s: {"counts": np.ones(3)},
                                                                       "__exit__": lambda s, *a: None})())
    found, seen = [], []
    monkeypatch.setattr(cardline.matcher, "detect", lambda sift, gray: found.append(gray) or ("pontos", len(found)))

    class Recorder:
        def __init__(self, ref):
            self.ref = ref

        def match(self, feats, candidates):
            seen.append(feats)
            return []

    monkeypatch.setattr(cardline.matcher, "set_matcher", lambda settings, code, per_card, features: Recorder(code))
    crops = [np.zeros((4, 4), np.uint8), np.ones((4, 4), np.uint8)]
    pile._search("/tmp", ["a", "b", "c"], crops, 100)
    assert len(found) == 2  # uma vez por recorte, não por set
    assert seen == [("pontos", 1), ("pontos", 2)] * 3  # os mesmos pontos em cada set


def test_the_stretches_before_the_first_card_and_after_the_last_are_holes_too():
    """A última carta do deck da #105 ficou 0,7 s à vista antes do fim e não estava entre duas cartas: ninguém olhava."""
    events = [{"frames": [{"i": 0}, {"i": 5}]}, {"frames": [{"i": 12}, {"i": 20}]}, {"frames": [{"i": 22}, {"i": 30}]}]
    assert pile.holes(events, 10, last=45) == [(6, 11), (31, 45)]
    late = [{"frames": [{"i": 10}, {"i": 15}]}, {"frames": [{"i": 30}, {"i": 40}]}]
    assert pile.holes(late, 10, last=40) == [(0, 9), (16, 29)]
    assert pile.holes(late, 10) == [(16, 29)]  # sem saber o fim do vídeo, só entre as cartas


def test_two_cards_passing_in_one_hole_are_two_cards(tmp_path, monkeypatch):
    """A troca rápida de duas cartas, uma atrás da outra, sem nenhuma firmar (a Riverpyre Verge e a Cavern of Souls da #105): o
    título lido ao longo do buraco muda de nome, e cada carta decide com os quadros dela."""
    from cardline import db as dbm
    from cardline.config import Settings

    con = dbm.connect(tmp_path / "c.db")
    dbm.upsert_card_rows(con, [{"id": "riverpyre", "game": "magic", "set_code": "mtg-dft", "number": "1", "name": "Riverpyre Verge"},
                               {"id": "cavern", "game": "magic", "set_code": "mtg-lci", "number": "2", "name": "Cavern of Souls"},
                               {"id": "tower", "game": "magic", "set_code": "mtg-ltc", "number": "301", "name": "Command Tower"},
                               {"id": "sulfur", "game": "magic", "set_code": "mtg-dmr", "number": "3", "name": "Sulfur Falls"}],
                         "2026-10-21T00:00:00")
    frames = range(3, 13)
    gray = {i: np.full((40, 30), i, np.uint8) for i in frames}
    color = {i: np.full((40, 30, 3), i, np.uint8) for i in frames}
    monkeypatch.setattr(pile, "_hole_crops", lambda *a: (gray, color))
    monkeypatch.setattr(pile, "sharpness", lambda g: float(g[0, 0]))
    monkeypatch.setattr(pile, "read_title", lambda crop, band, lines=False: "Riverpyre Verge" if crop[0, 0, 0] <= 6 else "" if crop[0, 0, 0] == 7 else "Cavern of Souls")
    monkeypatch.setattr(pile, "card_points", lambda s, code, crops, f, cache=None, where=None: {"riverpyre": 30, "cavern": 30})
    import cardline.index
    monkeypatch.setattr(cardline.index, "index_path", lambda settings, code: tmp_path)
    entries = {0: ("tower", "mtg-ltc"), 2: ("sulfur", "mtg-dmr")}
    events = [{"card": 0, "frames": [{"i": 0}, {"i": 2}]}, {"card": 2, "frames": [{"i": 13}, {"i": 15}]}]
    out = pile.inspect_holes(Settings(root=tmp_path), None, con, "magic", [], events, PLACE, entries.get, ["mtg-ltc"], 10, 100, 100,
                             lambda f, m: None)
    assert [(h["card_id"], h["start"], h["end"]) for h in out] == [("riverpyre", 3, 5), ("cavern", 8, 12)]
    # um nome só no buraco: uma carta, como antes
    monkeypatch.setattr(pile, "read_title", lambda crop, band, lines=False: "Cavern of Souls")
    out = pile.inspect_holes(Settings(root=tmp_path), None, con, "magic", [], events, PLACE, entries.get, ["mtg-ltc"], 10, 100, 100,
                             lambda f, m: None)
    assert [(h["card_id"], h["start"], h["end"]) for h in out] == [("cavern", 3, 12)]
    # o mesmo nome dos dois lados de um pico de movimento, ilegível nele: a de cima saiu e a de baixo é igual (as quatro Let the
    # Storm Rage On da #162 eram um buraco só); o pico com o nome lido junto dele é a mão por cima, e a carta continua uma
    monkeypatch.setattr(pile, "read_title", lambda crop, band, lines=False: "" if crop[0, 0, 0] in (7, 8) else "Cavern of Souls")
    hole = lambda peaks: [(h["card_id"], h["start"], h["end"]) for h in pile.inspect_holes(  # noqa: E731
        Settings(root=tmp_path), None, con, "magic", [], events, PLACE, entries.get, ["mtg-ltc"], 10, 100, 100, lambda f, m: None, peaks=peaks)]
    assert hole([0.75]) == [("cavern", 3, 5), ("cavern", 9, 12)]
    assert hole([0.45]) == [("cavern", 3, 12)]  # lido no quadro 5, ao lado do pico
    assert hole([]) == [("cavern", 3, 12)]


def test_the_sets_chosen_for_each_frame_go_to_the_search():
    """Com quem escolha (o índice HNSW, `scan._hnsw_lists`), a busca recebe os sets de cada recorte."""
    import pytest

    recs = records([("a", 40), None, None, None])
    seen = {}
    mp = pytest.MonkeyPatch()
    mp.setattr(pile, "_crops", lambda *a: ([2], [np.zeros((4, 4), np.uint8)], {2: np.zeros((4, 4, 3), np.uint8)}))
    mp.setattr(pile, "_search_sets", lambda settings, codes, gray, features, workers, progress, message, lists: seen.setdefault("lists", lists) and [[]])
    try:
        pile.discover_sets(None, None, recs, PLACE, {0}, ["ecl", "x"], lambda cid: cid, 10, 100, 100, lambda f, m: None,
                           choose=lambda gray: [["ecl"]] * len(gray))
    finally:
        mp.undo()
    assert seen["lists"] == [["ecl"]]


def test_each_crop_is_searched_only_in_its_sets_with_the_same_points_as_in_all(tmp_path):
    """A busca com os sets de cada recorte faz, em cada par recorte × set, a mesma conta da busca em todos os sets."""
    from PIL import Image

    from cardline.config import Settings
    from cardline.index import build_set_index, image_path

    settings = Settings(root=tmp_path)
    rng = np.random.default_rng(11)
    arts = {}
    for code in ("1", "2", "3"):
        path = image_path(settings, code, f"{code}-a")
        path.parent.mkdir(parents=True, exist_ok=True)
        arts[code] = cv2.GaussianBlur(rng.integers(0, 256, (588, 420, 3), dtype=np.uint8), (0, 0), 2)
        Image.fromarray(arts[code]).save(path, "PNG")
        build_set_index(settings, code, [f"{code}-a"])
    crops = [cv2.cvtColor(arts[c], cv2.COLOR_RGB2GRAY) for c in ("1", "2", "3")]
    progress = lambda f, m: None  # noqa: E731
    every = pile._search_sets(settings, ["1", "2", "3"], crops, 2000, 2, progress, "x")
    assert [top[0][1] for top in every] == ["1-a", "2-a", "3-a"]
    some = pile._search_sets(settings, ["1", "2", "3"], crops, 2000, 2, progress, "x", [["2"], ["2", "3"], []])
    assert some[1] == every[1]  # o set dele estava na lista: a mesma carta, com os mesmos pontos
    assert all(hit[1] != "1-a" for hit in some[0]) and some[2] == []  # o set certo fora da lista: não acha (e sem lista, nada)
    assert pile._search_sets(settings, ["1", "2", "3"], crops, 2000, 2, progress, "x", [[], [], []]) == [[], [], []]


def test_a_card_found_in_a_frame_is_also_searched_in_its_set_in_the_neighbouring_frames(monkeypatch):
    """Com os sets de cada recorte: o recorte vizinho de um que achou a carta também a procura no set dela, e o achado espalha de
    vizinho em vizinho (a Dragonhawk da #105 perdia as pontas, onde o índice HNSW vota pouco). Quadros longe não entram."""
    recs = records([("a", 40)] + [None] * 20)
    ids = [2, 4, 6, 8, 10, 30]
    gray = [np.full((4, 4), k, np.uint8) for k in range(len(ids))]
    color = {i: np.zeros((4, 4, 3), np.uint8) for i in ids}
    # o que a busca completa acharia em cada par recorte × set: a carta "blb-1" em todos os recortes, mas o índice HNSW só aponta
    # o set dela no recorte do quadro 4
    table = {(k, "blb"): (40 + k, "blb-1", "en") for k in range(len(ids))}
    calls = []

    def search(settings, codes, gray, features, workers, progress, message, lists):
        calls.append(lists)
        return [[table[(k, c)] for c in chosen if (k, c) in table] for k, chosen in enumerate(lists)]

    monkeypatch.setattr(pile, "_crops", lambda *a: (ids, gray, color))
    monkeypatch.setattr(pile, "_search_sets", search)
    sets, found = pile.discover_sets(None, None, recs, PLACE, {0}, ["blb", "x"], lambda cid: cid.split("-")[0], 10, 100, 100,
                                     lambda f, m: None, choose=lambda g: [[], ["blb"], [], [], [], []])
    assert sets == ["blb"]
    assert [bool(top) for top in found[3]] == [True, True, True, True, True, False]  # o 30 está longe dos outros: fica sem
    assert calls[0] == [[], ["blb"], [], [], [], []]
    assert calls[1] == [["blb"], [], ["blb"], ["blb"], [], []]  # do 4 para o 2, o 6 e o 8 (até 4 quadros)
    assert calls[2] == [[], [], [], [], ["blb"], []]  # e do 6 e do 8 para o 10
    assert len(calls) == 3  # cada par recorte × set uma vez só
