"""O matcher: as imagens da mesma carta (inglês e português) somam os votos."""
import types

import cv2
import numpy as np
from PIL import Image

from cardline.config import Settings
from cardline.index import build_set_index, image_path, load_index
from cardline.matcher import Matcher


def art(seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    img = np.full((680, 488, 3), 128, np.uint8)
    for _ in range(140):  # formas com cantos fortes: muitos pontos
        x, y = int(rng.integers(0, 440)), int(rng.integers(0, 640))
        cv2.rectangle(img, (x, y), (x + int(rng.integers(8, 50)), y + int(rng.integers(8, 50))), [int(v) for v in rng.integers(0, 256, 3)], -1)
    return img


def test_the_two_images_of_a_card_add_their_votes_and_tell_the_language(tmp_path):
    """Com as duas imagens separadas, cada uma tinha parte dos votos (e a carta fraca não chegava ao mínimo em nenhuma)."""
    settings = Settings(root=tmp_path)
    card = art(1)
    noisy = lambda seed: np.clip(card.astype(np.int16) + np.random.default_rng(seed).integers(-12, 13, card.shape), 0, 255).astype(np.uint8)  # noqa: E731
    for lang, img in (("en", noisy(2)), ("pt", noisy(3))):
        path = image_path(settings, "mtg-aaa", "aaa-1", lang)
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(img).save(path, "PNG")
    other = image_path(settings, "mtg-aaa", "aaa-2")
    Image.fromarray(art(9)).save(other, "PNG")
    build_set_index(settings, "mtg-aaa", [("aaa-1", "en"), ("aaa-1", "pt"), "aaa-2"])
    ref = load_index(settings, ["mtg-aaa"])
    frame = np.full((1000, 900), 60, np.uint8)
    frame[150:830, 200:688] = cv2.cvtColor(card, cv2.COLOR_RGB2GRAY)
    found = Matcher(ref, pool=True).match(frame, candidates=4)
    mine = [m for m in found if ref.card_ids[m.card] == "aaa-1"]
    assert len(mine) == 1  # uma carta, não uma por imagem
    m = mine[0]
    assert set(m.langs) == {"en", "pt"} and sum(m.langs.values()) == m.inliers  # os votos das duas, e de qual imagem veio cada um
    assert np.allclose(m.quad, [[200, 150], [688, 150], [688, 830], [200, 830]], atol=6)  # o contorno certo, com as duas imagens
    # sem pedir, cada imagem conta sozinha: onde uma carta é escolhida contra outra pelos pontos, a de duas imagens não leva
    # vantagem sobre a carta só em inglês (a Sundown Pass da #88)
    alone = [m for m in Matcher(ref).match(frame, candidates=4) if ref.card_ids[m.card] == "aaa-1"]
    assert alone and all(len(m.langs) == 1 for m in alone)
    # e os quadros do scan (o índice leve) somam
    from cardline import scan

    scan._init_worker(str(settings.root), ["mtg-aaa"])
    assert scan._worker["matcher"].same_card is not None



def test_the_saved_trees_find_what_the_trees_built_from_the_same_seed_find(tmp_path):
    """`set_matcher` lê do disco as árvores do FLANN que a semente 0 monta (ou monta e guarda): as mesmas cartas, com os mesmos
    pontos e o mesmo contorno, que o `Matcher` montado na hora. O arquivo muda quando o índice do set é refeito."""
    from cardline.index import build_set_index
    from cardline.matcher import set_matcher

    settings = Settings(root=tmp_path)
    for n in range(4):
        path = image_path(settings, "mtg-aaa", f"aaa-{n}")
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(art(n)).save(path, "PNG")
    build_set_index(settings, "mtg-aaa", [f"aaa-{n}" for n in range(4)])
    frame = np.full((1000, 900), 60, np.uint8)
    frame[150:830, 200:688] = cv2.cvtColor(art(2), cv2.COLOR_RGB2GRAY)

    def seen(m):
        return [(m.ref.card_ids[x.card], x.inliers, x.votes, x.quad.round(2).tolist()) for x in m.match(frame, candidates=4)]

    cv2.setRNGSeed(0)
    expected = seen(Matcher(load_index(settings, ["mtg-aaa"])))
    assert expected and expected[0][0] == "aaa-2"
    built = set_matcher(settings, "mtg-aaa")  # monta e guarda
    saved = list((settings.cache_dir / "flann").glob("mtg-aaa-*.flann"))
    assert len(saved) == 1 and seen(built) == expected
    cv2.setRNGSeed(123)  # ler não depende do gerador de agora: a semente 0 é a das árvores guardadas
    assert seen(set_matcher(settings, "mtg-aaa")) == expected
    saved[0].write_bytes(b"lixo")  # um arquivo estragado é montado de novo
    assert seen(set_matcher(settings, "mtg-aaa")) == expected


def test_two_copies_of_a_card_side_by_side_are_two_matches_when_the_frame_can_have_repeats(tmp_path):
    """O fichário com duas iguais lado a lado (a Pepa Madrigal da #126): a homografia acha uma; a outra sai dos votos que
    ela não explicou."""
    settings = Settings(root=tmp_path)
    card = art(1)
    for cid, img in (("aaa-1", card), ("aaa-2", art(9))):
        path = image_path(settings, "mtg-aaa", cid)
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(img).save(path, "PNG")
    build_set_index(settings, "mtg-aaa", ["aaa-1", "aaa-2"])
    ref = load_index(settings, ["mtg-aaa"])
    frame = np.full((900, 1200), 60, np.uint8)
    gray = cv2.cvtColor(card, cv2.COLOR_RGB2GRAY)
    frame[100:780, 60:548] = gray
    frame[100:780, 650:1138] = gray
    lefts = lambda found: sorted(round(float(m.quad[:, 0].min())) for m in found if ref.card_ids[m.card] == "aaa-1")  # noqa: E731
    assert len(lefts(Matcher(ref).match(frame, candidates=4))) == 1
    both = lefts(Matcher(ref).match(frame, candidates=4, repeats=9))
    assert len(both) == 2 and abs(both[0] - 60) <= 6 and abs(both[1] - 650) <= 6


def test_a_small_card_in_a_photo_of_many_cards_is_found_but_the_video_keeps_its_floor(tmp_path):
    """A foto da mesa com 36 cartas (a #192): cada carta tem ~1,5% da foto, abaixo do piso do vídeo (2%), e os casamentos de até
    90 pontos eram descartados: a foto saía sem carta nenhuma. A foto tem o piso dela; o vídeo continua com o de sempre."""
    from cardline import scan
    from cardline.matcher import MIN_AREA

    settings = Settings(root=tmp_path)
    for cid, seed in (("aaa-1", 1), ("aaa-2", 9)):
        path = image_path(settings, "mtg-aaa", cid)
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(art(seed)).save(path, "PNG")
    build_set_index(settings, "mtg-aaa", ["aaa-1", "aaa-2"])
    ref = load_index(settings, ["mtg-aaa"])
    small = cv2.resize(cv2.cvtColor(art(1), cv2.COLOR_RGB2GRAY), (244, 340), interpolation=cv2.INTER_AREA)
    frame = np.full((2400, 2300), 60, np.uint8)
    frame[300:640, 400:644] = small
    assert 0.014 < 244 * 340 / frame.size < 0.016
    found = lambda m: [ref.card_ids[x.card] for x in m.match(frame, candidates=4)]  # noqa: E731
    assert "aaa-1" not in found(Matcher(ref, nfeatures=scan.GRID_FEATURES))  # o piso do vídeo
    assert "aaa-1" in found(Matcher(ref, nfeatures=scan.GRID_FEATURES, min_area=scan.PHOTO_MIN_AREA))
    # a ligação: o scan da foto e a busca dos sets da foto usam o piso da foto; o scan do vídeo, o de sempre
    scan._init_worker(str(settings.root), ["mtg-aaa"], grid=True, photo=True)
    assert scan._worker["matcher"].min_area == scan.PHOTO_MIN_AREA
    assert "aaa-1" in [ref.card_ids[x.card] for x in scan._worker["matcher"].match(frame, candidates=4)]
    scan._init_worker(str(settings.root), ["mtg-aaa"], grid=True)
    assert scan._worker["matcher"].min_area == MIN_AREA
    assert ("aaa-1", ) == tuple(cid for cid, _ in scan._photo_hits("mtg-aaa", settings, frame))


def test_the_photo_scan_finds_each_copy_of_a_card_on_the_table(tmp_path, monkeypatch):
    """A foto da #192 tem oito Fuga de Mana na mesa, e só uma entrava: o casamento achava a carta uma vez. O scan da foto pede
    as cópias (`PHOTO_REPEATS`), como o fichário: cada uma no lugar dela, e as duas viram duas cópias no cadastro."""
    from cardline import scan

    settings = Settings(root=tmp_path)
    for cid, seed in (("aaa-1", 1), ("aaa-2", 9)):
        path = image_path(settings, "mtg-aaa", cid)
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(art(seed)).save(path, "PNG")
    build_set_index(settings, "mtg-aaa", ["aaa-1", "aaa-2"])
    still = np.full((900, 1200, 3), 60, np.uint8)
    still[100:780, 60:548] = art(1)
    still[100:780, 650:1138] = art(1)
    s = scan.Scan(settings, tmp_path / "foto.jpg", tmp_path, lambda f, m=None: None, "cadastro", "magic", None)
    s.still, s.set_codes, s.info = still, ["mtg-aaa"], types.SimpleNamespace(duration=0.0)
    scan._frames(s)
    events = scan._photo_events(s.records[0])
    ref = scan._worker["ref"]
    assert [ref.card_ids[ev["card"]] for ev in events] == ["aaa-1", "aaa-1"]
    lefts = sorted(round(ev["frames"][0]["matches"][0]["quad"][0][0] * 1200) for ev in events)
    assert abs(lefts[0] - 60) <= 6 and abs(lefts[1] - 650) <= 6
