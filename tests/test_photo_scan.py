"""O scan de uma foto de cadastro: as cartas que a busca dos sets viu ficam inteiras no índice do scan, e o que casou de
leve vai para conferir em vez de sumir."""
import cv2
import numpy as np
import pytest
from PIL import Image

from cardline import scan
from cardline.config import Settings
from cardline.index import RefIndex, build_set_index, image_path
from cardline.matcher import Match

progress = lambda frac, msg: None  # noqa: E731


@pytest.fixture
def world(tmp_path):
    """Três sets de Lorcana com uma carta de textura aleatória cada, e uma foto com as cartas dos sets 1 e 2 lado a
    lado na mesa."""
    settings = Settings(root=tmp_path)
    rng = np.random.default_rng(11)
    arts = {}
    for code in ("1", "2", "3"):
        path = image_path(settings, code, f"{code}-a")
        path.parent.mkdir(parents=True, exist_ok=True)
        arts[code] = cv2.GaussianBlur(rng.integers(0, 256, (700, 500, 3), dtype=np.uint8), (0, 0), 2)
        Image.fromarray(arts[code]).save(path, "PNG")
        build_set_index(settings, code, [f"{code}-a"])
    photo = np.full((800, 1200, 3), 90, np.uint8)
    photo[50:750, 50:550], photo[50:750, 650:1150] = arts["1"], arts["2"]
    return settings, photo


def test_the_cards_found_while_searching_the_sets_of_a_photo_stay_whole_in_the_scan(world, monkeypatch):
    settings, photo = world
    seen: set[str] = set()
    assert scan.photo_sets(settings, photo, progress, "lorcana", seen) == ["1", "2"]
    assert seen == {"1-a", "2-a"}  # o set 3 não entrou: as parecidas fracas dele não contam
    # a detecção automática guarda essas cartas para o scan, que as deixa com todos os pontos mesmo no índice leve
    detected = scan._detect(settings, photo, None, "cadastro", "lorcana", progress, None)
    assert (detected["sets"], detected["seen_cards"]) == (["1", "2"], ["1-a", "2-a"])
    # com os sets escolhidos pela pessoa, poucos (o índice inteiro cabe), não há o que procurar a mais
    assert scan._detect(settings, photo, None, "cadastro", "lorcana", progress, ["1", "2", "3"])["seen_cards"] == []
    # muitos sets escolhidos: o scan usaria o índice leve, então a foto é procurada nos escolhidos
    monkeypatch.setattr(scan, "plan_workers", lambda s, codes, **kw: (200, 1))
    hinted = scan._detect(settings, photo, None, "cadastro", "lorcana", progress, ["2", "3"])
    assert (hinted["sets"], hinted["seen_cards"]) == (["2", "3"], ["2-a"])


def test_a_photo_keeps_the_faintest_verified_match_to_check(tmp_path):
    """No vídeo, um match de 7 pontos é ruído que outro frame desmente; na foto ele é a única chance de a carta aparecer
    (na #78, uma carta em espanhol casou com 7 pontos e sumiu)."""
    ref = RefIndex(card_ids=["a", "b"], card_sets=["1", "1"], kp=np.zeros((0, 2)), desc=np.zeros((0, 128)),
                   owner=np.zeros(0, int), offsets=np.zeros(3, int), sizes=np.array([[50, 70], [50, 70]]),
                   groups=np.array([0, 1]))
    frame = np.zeros((200, 300, 3), np.uint8)
    quad = lambda x: np.float32([[x, 10], [x + 50, 10], [x + 50, 80], [x, 80]])  # noqa: E731
    shift = lambda x: np.float64([[1, 0, x], [0, 1, 10], [0, 0, 1]])  # noqa: E731
    matches = [Match(0, 40, 40, shift(10), quad(10)), Match(1, 7, 7, shift(150), quad(150))]
    video = scan._record(0, frame, matches, ref, grid=True)
    assert [m["card"] for m in video["grid"]] == [0]
    photo = scan._record(0, frame, matches, ref, grid=True, floor=scan.PHOTO_MIN_INLIERS)
    assert [(m["card"], m["inliers"]) for m in photo["grid"]] == [(0, 40), (1, 7)]
    (tmp_path / "crops").mkdir()
    unsure = scan._weak_photo_cards(photo, lambda e: ref.card_ids[e], tmp_path)
    assert [(u["reason"], u["candidates"]) for u in unsure] == [("weak", [{"card_id": "b", "inliers": 7}])]


def test_a_match_of_a_size_no_card_in_the_photo_has_does_not_take_the_place_of_its_neighbours():
    """Na #78, o emblema com a arte do Gideon casou como a carta do Gideon, com o dobro do tamanho das outras cartas, por
    cima do emblema e da carta ao lado."""
    card = lambda x, y, side=1.0, inliers=40: Match(0, inliers, inliers, np.eye(3), np.float32(  # noqa: E731
        [[x, y], [x + 50 * side, y], [x + 50 * side, y + 70 * side], [x, y + 70 * side]]))
    table = [card(0, 0), card(60, 0), card(120, 0, side=1.1), card(0, 80, side=0.9, inliers=8)]
    ghost = card(0, 0, side=2.1, inliers=23)
    assert scan._card_sized(table + [ghost]) == table
    # com menos de 3 cartas firmes, a mediana não diz qual é o tamanho de uma carta: nada sai
    assert scan._card_sized([table[0], ghost]) == [table[0], ghost]
