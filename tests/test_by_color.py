"""As cartas de nomes diferentes com a mesma arte em cinza (as Energias básicas do Pokémon) pela cor do recorte: a carta de cada
quadro é a da cor parecida, e o grupo de arte passa a separar os nomes (a Psíquica, a Elétrica e a Psíquica seguidas da
#125 eram uma cópia só)."""
from pathlib import Path

import cv2
import numpy as np
import pytest
from PIL import Image

from cardline import db, scan
from cardline.config import Settings
from cardline.index import RefIndex, image_path

PURPLE, YELLOW, ORANGE = (150, 80, 190), (240, 210, 40), (200, 110, 50)


def energy(rgb) -> np.ndarray:
    """Uma Energia endireitada: o fundo da cor do tipo e o redemoinho cinza (o que o índice vê igual em todas)."""
    img = np.zeros((70, 50, 3), np.uint8)
    img[:] = rgb
    cv2.circle(img, (25, 35), 12, (90, 90, 90), -1)
    return img


def jpg(rgb) -> np.ndarray:
    return cv2.imencode(".jpg", cv2.cvtColor(energy(rgb), cv2.COLOR_RGB2BGR))[1]


@pytest.fixture
def setup(tmp_path):
    settings = Settings(root=tmp_path)
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    con = db.connect(settings.db_path)
    cards = [("pkm-sve-005", "Psychic Energy", PURPLE), ("pkm-sve-004", "Lightning Energy", YELLOW),
             ("pkm-sve-006", "Fighting Energy", ORANGE), ("pkm-sv01-1", "Sprigatito", None)]
    db.upsert_card_rows(con, [{"id": cid, "game": "pokemon", "set_code": cid.rsplit("-", 1)[0], "number": "1", "name": name,
                               "rarity": "Common"} for cid, name, _ in cards], "2026-10-26T00:00:00")
    con.commit()
    for cid, _, rgb in cards:
        if rgb is not None:
            path = image_path(settings, cid.rsplit("-", 1)[0], cid)
            path.parent.mkdir(parents=True, exist_ok=True)
            Image.fromarray(energy(rgb)).save(path)
    ref = RefIndex(card_ids=[c[0] for c in cards], card_sets=[c[0].rsplit("-", 1)[0] for c in cards], kp=np.zeros((0, 2)),
                   desc=np.zeros((0, 128)), owner=np.zeros(0, int), offsets=np.zeros(5, int), sizes=np.array([[50, 70]] * 4),
                   groups=np.array([0, 0, 0, 3]))  # as três Energias no mesmo grupo de arte, como no índice de verdade
    s = scan.Scan(settings, Path("."), tmp_path, lambda *a: None, "cadastro", "pokemon", "pilha", grid=True)
    s.ref, s.con = ref, con
    return s


def frame(i, card, rgb, inliers=10):
    quad = [[0.1, 0.1], [0.6, 0.1], [0.6, 0.8], [0.1, 0.8]]
    return {"i": i, "matches": [{"card": card, "inliers": inliers, "votes": inliers, "quad": quad}],
            "grid": [{"card": card, "inliers": inliers, "quad": quad, "crop": jpg(rgb), "sharpness": 1.0, "langs": {"en": inliers}}]}


def test_each_frame_takes_the_energy_of_its_colour_and_the_groups_split_the_names(setup):
    s = setup
    # a Psíquica casada como Luta, a Elétrica casada como Psíquica, e uma carta comum que não muda
    s.records = [frame(0, 2, PURPLE), frame(1, 0, YELLOW), frame(2, 3, (30, 140, 60), 40)]
    scan._by_color(s)
    assert [r["grid"][0]["card"] for r in s.records] == [0, 1, 3]
    assert [r["matches"][0]["card"] for r in s.records] == [0, 1, 3]  # o topo do quadro segue a grade
    assert len({int(g) for g in s.ref.groups[:3]}) == 3 and int(s.ref.groups[3]) == 3


def test_the_same_energy_in_two_mixed_groups_is_one_art(setup):
    """A Elétrica comum e a dourada caíam em grupos de arte diferentes (cada um com outras Energias): separado por nome, cada
    grupo dava uma arte, e a pilha partia a mesma carta em duas."""
    s = setup
    s.ref.card_ids.append("pkm-sv01-257")
    s.ref.card_sets.append("pkm-sv01")
    s.ref.sizes = np.array([[50, 70]] * 5)
    s.ref.groups = np.array([0, 0, 0, 3, 9])
    db.upsert_card_rows(s.con, [{"id": "pkm-sv01-257", "game": "pokemon", "set_code": "pkm-sv01", "number": "257",
                                 "name": "Lightning Energy", "rarity": "Hyper rare"}], "2026-10-26T00:00:00")
    s.ref.groups[0] = 9  # a Psíquica no grupo da Elétrica dourada: os dois grupos ficam misturados
    s.records = []
    scan._by_color(s)
    assert int(s.ref.groups[1]) == int(s.ref.groups[4]) != int(s.ref.groups[0])


def test_without_names_sharing_an_art_nothing_changes(setup):
    s = setup
    s.ref.groups = np.array([0, 1, 2, 3])
    s.records = [frame(0, 2, PURPLE)]
    scan._by_color(s)
    assert s.records[0]["grid"][0]["card"] == 2 and s.ref.groups.tolist() == [0, 1, 2, 3]
