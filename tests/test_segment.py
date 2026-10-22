from cardline.scan import _segment


def rec(i: int, card: int | None = None, inliers: int = 50) -> dict:
    return {"i": i, "matches": [{"card": card, "inliers": inliers}] if card is not None else []}


def timeline(*spans: tuple) -> list[dict]:
    """spans: (carta, inliers, n_frames); carta None = frame sem match."""
    out = []
    for card, inliers, n in spans:
        out += [rec(len(out), card, inliers) for _ in range(n)]
    return out


def cards_of(events: list[dict]) -> list[int]:
    return [e["card"] for e in events]


def test_each_new_top_card_is_a_reveal():
    records = timeline((None, 0, 5), (7, 60, 10), (None, 0, 3), (3, 80, 10), (9, 40, 6))
    assert cards_of(_segment(records, fps=10)) == [7, 3, 9]


def test_short_flicker_does_not_create_a_card():
    records = timeline((7, 60, 10), (3, 30, 2), (7, 60, 5), (5, 70, 10))
    assert cards_of(_segment(records, fps=10)) == [7, 5]


def test_same_card_again_after_another_is_a_second_copy():
    records = timeline((7, 60, 10), (3, 60, 10), (7, 60, 10))
    assert cards_of(_segment(records, fps=10)) == [7, 3, 7]


def test_start_backfills_to_first_weak_match():
    # carta entrando borrada: matches fracos (abaixo do limiar) antes dos firmes
    records = timeline((None, 0, 3), (7, 8, 4), (None, 0, 2), (7, 60, 10))
    events = _segment(records, fps=10)
    assert cards_of(events) == [7]
    assert events[0]["start"] == 3


def test_backfill_stops_at_previous_card():
    records = timeline((3, 60, 10), (7, 8, 3), (7, 60, 10))
    events = _segment(records, fps=10)
    assert events[1]["start"] == 10


# --- cadastro: várias cartas por frame (as páginas de um fichário) ---------------------------------------------------

def page(i: int, *cards: tuple) -> dict:
    """Um frame com as cartas (carta, inliers, linha, coluna) da página à vista."""
    return {"i": i, "matches": [], "grid": [{"card": c, "inliers": n, "quad": [[col * 0.5, row * 0.5]] * 4, "crop": b"",
                                             "sharpness": 1.0} for c, n, row, col in cards]}


def test_every_card_of_a_binder_page_is_a_copy_in_reading_order():
    from cardline.scan import _segment_grid

    first = [(4, 30, 1, 1), (1, 40, 0, 0), (2, 25, 0, 1), (3, 20, 1, 0)]
    second = [(5, 30, 0, 0), (6, 30, 0, 1)]
    records = [page(i, *first) for i in range(20)] + [page(20 + i, *second) for i in range(20)]
    assert cards_of(_segment_grid(records, fps=10)) == [1, 2, 3, 4, 5, 6]


def test_a_binder_card_seen_while_turning_the_page_or_only_weakly_does_not_count():
    from cardline.scan import _segment_grid

    records = [page(i, (1, 40, 0, 0)) for i in range(20)]
    records += [page(20 + i, (2, 30, 0, 0)) for i in range(3)]  # de passagem, ao virar a página
    records += [page(23 + i, (3, 9, 0, 0)) for i in range(20)]  # sempre fraca: nunca firmou
    records += [page(43 + i, (4, 9 if i else 20, 0, 0)) for i in range(10)]  # fraca, mas firmou num frame
    assert cards_of(_segment_grid(records, fps=10)) == [1, 4]


def test_the_same_card_on_a_later_page_is_another_copy():
    from cardline.scan import _segment_grid

    records = [page(i, (1, 40, 0, 0)) for i in range(20)] + [page(20 + i, (2, 40, 0, 0)) for i in range(40)]
    records += [page(60 + i, (1, 40, 0, 0)) for i in range(20)]
    assert cards_of(_segment_grid(records, fps=10)) == [1, 2, 1]


def test_an_album_card_seen_only_in_a_glimpse_counts_when_nothing_else_shows_it():
    from cardline.scan import _segment_grid

    # a página virando: a carta 2 firma em 2 frames só (a mão na frente, a página não parou)
    records = [page(i, (1, 40, 0, 0)) for i in range(20)] + [page(20 + i, (2, 18, 0, 1)) for i in range(2)]
    assert cards_of(_segment_grid(records, fps=10)) == [1]
    assert cards_of(_segment_grid(records, fps=10, glimpses=True)) == [1, 2]


def test_a_glimpse_of_a_card_the_still_page_shows_is_not_a_second_copy():
    from cardline.scan import _segment_grid

    records = [page(i, (1, 40, 0, 0)) for i in range(20)]
    records += [page(60 + i, (1, 30, 0, 0)) for i in range(2)]  # a mesma carta de relance, 4 s depois (voltando a página)
    records += [page(90 + i, (7, 30, 0, 1)) for i in range(2)]  # outra impressão com a mesma arte, de relance
    same_art = lambda card: 1 if card in (1, 7) else card  # noqa: E731
    assert cards_of(_segment_grid(records, fps=10, glimpses=True, art=same_art)) == [1]


def test_two_glimpses_of_the_same_card_count_once():
    from cardline.scan import _segment_grid

    records = [page(i, (2, 20, 0, 0)) for i in range(3)] + [page(100 + i, (2, 14, 0, 0)) for i in range(2)]
    events = _segment_grid(records, fps=10, glimpses=True)
    assert cards_of(events) == [2] and events[0]["start"] == 0  # o relance mais firme, não o último


def test_an_album_card_that_never_firms_goes_to_check_with_fewer_frames():
    from cardline.scan import _segment_grid

    records = [page(i, (1, 40, 0, 0)) for i in range(20)] + [page(20 + i, (3, 10, 0, 1)) for i in range(2)]
    weak: list = []
    _segment_grid(records, fps=10, weak=weak)
    assert weak == []
    _segment_grid(records, fps=10, weak=weak, glimpses=True)
    assert [ev["card"] for ev in weak] == [3]
