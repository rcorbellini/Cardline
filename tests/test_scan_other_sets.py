"""As cartas de outros sets com o índice HNSW: cada quadro procurado só nos sets que ele aponta."""
from types import SimpleNamespace

import numpy as np

from cardline import ann, db, pile, scan
from cardline.config import Settings


def scan_of(tmp_path, **flags):
    settings = Settings(root=tmp_path, **flags)
    con = db.connect(settings.db_path)
    with con:
        con.executemany("INSERT INTO cards(id, game, set_code, number, name) VALUES (?, 'magic', ?, '1', ?)",
                        [("tower-c20", "mtg-c20", "Command Tower"), ("tower-cc2", "mtg-cc2", "Command Tower"),
                         ("tower-cmr", "mtg-cmr", "Command Tower"), ("triome", "mtg-iko", "Ketria Triome"),
                         ("blur", "mtg-big", "Ruído")])
    s = scan.Scan(settings, tmp_path / "v.mp4", tmp_path, lambda *a: None, "cadastro", "magic", None)
    s.con, s.set_codes = con, ["mtg-c20"]
    return s


def test_each_frame_gets_its_most_voted_sets_and_the_sets_of_its_most_voted_name(tmp_path, monkeypatch):
    s = scan_of(tmp_path, pile_more_sets_hnsw=True)
    others = ["mtg-big", "mtg-cc2", "mtg-cmr", "mtg-iko"]
    # o quadro 0: a Ketria Triome pela arte; o 1: a arte do Command Tower é a da impressão de um set do scan (c20), e as impressões
    # dele nos outros sets entram pelo nome; o 2: borrado, poucos votos, nenhum set; o 3: o set da carta de cima e, pelo 2º nome
    # (a carta de baixo, quase coberta), as impressões dela
    votes = {0: ({"mtg-iko": 21, "mtg-big": 2}, {"triome": 21, "blur": 2}),
             1: ({"mtg-c20": 11, "mtg-big": 2}, {"tower-c20": 11, "blur": 2}),
             2: ({"mtg-big": 2}, {"blur": 2}),
             3: ({"mtg-big": 9, "mtg-c20": 4}, {"blur": 9, "tower-c20": 4})}  # o 2º nome mais votado também entra
    monkeypatch.setattr(ann, "open_engine", lambda settings, game, codes: object())
    monkeypatch.setattr(ann, "votes", lambda engine, desc: votes[int(desc[0, 0])])
    monkeypatch.setattr(scan, "detect", lambda sift, crop: SimpleNamespace(desc=crop))
    monkeypatch.setattr(scan, "root_sift", lambda desc: desc)
    monkeypatch.setattr(scan, "indexed_sets", lambda settings, game: ["mtg-c20", *others])
    released = []
    monkeypatch.setattr(ann, "release", lambda: released.append(True))
    lists = scan._hnsw_lists(s, others)([np.full((2, 2), k, np.float32) for k in range(4)])
    assert lists == [["mtg-iko"], ["mtg-cc2", "mtg-cmr"], [], ["mtg-big", "mtg-cc2", "mtg-cmr"]]
    assert released  # o índice HNSW sai da memória antes da busca nos sets
    monkeypatch.setattr(ann, "open_engine", lambda settings, game, codes: None)
    assert scan._hnsw_lists(s, others)([np.zeros((2, 2), np.float32)]) is None  # sem o índice em dia: todos os sets


def test_the_switch_hands_the_choice_of_sets_to_the_search_in_the_other_sets(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(pile, "labels", lambda *a: {})
    monkeypatch.setattr(scan, "indexed_sets", lambda settings, game: ["mtg-c20", "mtg-iko"])
    monkeypatch.setattr(pile, "discover_sets", lambda *a, choose=None, **kw: seen.append(choose) or ([], ()))
    for flag in (False, True):
        s = scan_of(tmp_path / str(flag), pile_more_sets_hnsw=flag)
        s.records, s.pile_quad, s.ref = [], None, SimpleNamespace(groups=[])
        scan._pile_discover(s)
    assert seen[0] is None and callable(seen[1])
