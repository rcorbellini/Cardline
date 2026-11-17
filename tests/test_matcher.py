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


def _table(tmp_path, n_cards: int = 4):
    """Uma mesa escura com `n_cards` cartas pequenas (arte sintética), um set indexado com elas e o Scan da foto pronto para as
    etapas que vêm depois do casamento."""
    from cardline import scan

    settings = Settings(root=tmp_path)
    ids = [f"aaa-{k}" for k in range(1, n_cards + 1)]
    for k, cid in enumerate(ids, 1):
        path = image_path(settings, "mtg-aaa", cid)
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(art(k)).save(path, "PNG")
    build_set_index(settings, "mtg-aaa", ids)
    still = np.full((1300, 1500, 3), 25, np.uint8)
    places = [(80 + 360 * k, 120) for k in range(n_cards)]
    for k, (x, y) in enumerate(places, 1):
        still[y:y + 420, x:x + 300] = cv2.resize(art(k), (300, 420), interpolation=cv2.INTER_AREA)
    video = tmp_path / "foto.png"
    Image.fromarray(still).save(video)
    s = scan.Scan(settings, video, tmp_path, lambda f, m=None: None, "cadastro", "magic", None)
    s.still, s.set_codes, s.info = still, ["mtg-aaa"], types.SimpleNamespace(duration=0.0)
    s.ref = load_index(settings, ["mtg-aaa"], per_card=1)
    s.base = {cid: i for i, cid in reversed(list(enumerate(s.ref.card_ids)))}
    quads = [np.float32([[x, y], [x + 300, y], [x + 300, y + 420], [x, y + 420]]) / [1500, 1300] for x, y in places]
    return s, quads


def test_a_weak_photo_card_that_firms_in_the_full_index_of_its_set_enters_the_list(tmp_path):
    """A cópia repetida ou com reflexo casava com 6 a 11 pontos no índice leve e ia para conferir (as 22 das fotos #186 a #192);
    o recorte relido no índice completo do set dá 20 a 93. Entra quem firma; a carta errada continua fraca."""
    from cardline import scan

    s, quads = _table(tmp_path, 2)
    crop = lambda k: cv2.imencode(".jpg", cv2.cvtColor(art(k), cv2.COLOR_RGB2BGR))[1]  # noqa: E731
    right = {"card": s.base["aaa-1"], "inliers": 7, "quad": quads[0].tolist(), "crop": crop(1), "sharpness": 1.0, "langs": {}}
    wrong = {"card": s.base["aaa-1"], "inliers": 7, "quad": quads[1].tolist(), "crop": crop(2), "sharpness": 1.0, "langs": {}}
    s.records = [{"i": 0, "matches": [], "grid": [right, wrong]}]
    scan._photo_firm(s)
    assert right["inliers"] >= scan.PHOTO_FIRM_INLIERS  # firmou: vira carta
    assert wrong["inliers"] == 7  # o recorte é de outra carta: continua para conferir
    assert [ev["card"] for ev in scan._photo_events(s.records[0])] == [s.base["aaa-1"]]


def test_a_card_with_no_points_on_the_photo_is_found_by_its_card_shaped_outline(tmp_path):
    """A carta de sleeve brilhante não casava nada e sumia sem aviso (as Skullclamp da #188). O retângulo do tamanho das cartas
    lidas, onde nenhuma foi lida, é recortado da foto e procurado no índice completo: a carta entra, no lugar e na orientação
    certos. Sem cartas lidas que digam o tamanho, nada é procurado."""
    from cardline import photo, scan

    s, quads = _table(tmp_path, 4)
    known = lambda k: {"card": s.base[f"aaa-{k + 1}"], "inliers": 40, "quad": quads[k].tolist(), "crop": None, "sharpness": 1.0,  # noqa: E731
                       "langs": {}}
    s.records = [{"i": 0, "matches": [], "grid": [known(0), known(1), known(2)]}]  # a quarta não casou
    scan._photo_boxes(s)
    grid = s.records[0]["grid"]
    assert len(grid) == 4 and s.ref.card_ids[grid[3]["card"]] == "aaa-4" and grid[3]["inliers"] >= scan.PHOTO_FIRM_INLIERS
    assert np.allclose(grid[3]["quad"], quads[3], atol=0.01)  # o contorno certo, com o canto de cima à esquerda primeiro
    px = lambda q: np.float32(q) * [1500, 1300]  # noqa: E731
    assert photo.card_boxes(s.still, [px(quads[0]), px(quads[1])]) == []  # com menos de 3 cartas lidas, não há tamanho


def test_the_photo_plan_has_the_two_new_stages_and_the_video_plan_does_not(tmp_path):
    """A ligação: as duas etapas só valem se estão na receita do cadastro por foto (e só nele: o vídeo não muda)."""
    from cardline import scan

    settings = Settings(root=tmp_path)
    photo = [step.name for step in scan.plan_for(settings, "magic", "cadastro", photo=True)]
    video = [step.name for step in scan.plan_for(settings, "magic", "cadastro")]
    assert photo.index("as cartas fracas da foto") < photo.index("as cartas sem leitura da foto") < photo.index("as cópias pelo jeito de gravar")
    assert "as cartas fracas da foto" not in video and "as cartas sem leitura da foto" not in video
