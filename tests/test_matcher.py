"""O matcher: as imagens da mesma carta (inglês e português) somam os votos."""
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
