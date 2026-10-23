"""A foto do exemplar (`scan._view_stage`): o quadro com a carta parada e o contorno conferido com a imagem oficial
(`scan._refine_quad`). O contorno torto do quadro escolhido (a carta passando rápido, o dedo na frente) e o lugar da pilha das
cartas achadas nos buracos deixavam a foto deslocada, com o tapete dentro e o título ou o rodapé de fora."""
import subprocess
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np

from cardline import scan
from cardline.config import Settings
from cardline.index import image_path
from cardline.video import ffmpeg_exe, probe

W, H = 720, 1280  # o quadro, em pé, como os vídeos de pilha
CARD = (244, 340)  # a carta (largura, altura), na proporção de Magic
TRUE = np.float32([[200, 380], [520, 395], [510, 830], [190, 815]])  # onde a carta está no quadro, com um pouco de perspectiva


def texture(seed: int, size: tuple[int, int], per: int = 900) -> np.ndarray:
    """Uma imagem cheia de cantos e manchas (onde o SIFT acha pontos), diferente para cada semente: uma mancha a cada `per`
    pixels."""
    rng = np.random.default_rng(seed)
    w, h = size
    img = np.full((h, w, 3), 30, np.uint8)
    for _ in range(w * h // per):
        x, y = int(rng.integers(0, w)), int(rng.integers(0, h))
        color = [int(v) for v in rng.integers(40, 256, 3)]
        if rng.random() < 0.5:
            cv2.rectangle(img, (x, y), (x + int(rng.integers(4, 30)), y + int(rng.integers(4, 30))), color, -1)
        else:
            cv2.circle(img, (x, y), int(rng.integers(3, 15)), color, -1)
    return img


def scene(card: np.ndarray, quad: np.ndarray) -> np.ndarray:
    """O quadro: um fundo de outra textura (o tapete) com a carta no lugar `quad`."""
    frame = texture(99, (W, H))
    ch, cw = card.shape[:2]
    to_frame = cv2.getPerspectiveTransform(np.float32([[0, 0], [cw, 0], [cw, ch], [0, ch]]), np.float32(quad))
    warped = cv2.warpPerspective(card, to_frame, (W, H))
    inside = cv2.warpPerspective(np.full((ch, cw), 255, np.uint8), to_frame, (W, H)) > 0
    frame[inside] = warped[inside]
    return frame


def displaced(quad: np.ndarray) -> np.ndarray:
    """O contorno torto do quadro escolhido: 15% da altura da carta abaixo e 10% maior (a Terramorphic Expanse da #88)."""
    center = quad.mean(0)
    return (quad - center) * 1.1 + center + [0, 0.15 * np.linalg.norm(quad[3] - quad[0])]


def test_the_outline_of_the_chosen_frame_is_corrected_by_the_official_image():
    card = texture(1, CARD)
    got = scan._refine_quad(scene(card, TRUE), displaced(TRUE), card)
    assert got is not None and np.abs(got - TRUE).max() < 3  # pixels


def test_an_outline_that_covers_only_the_middle_of_the_card_is_corrected():
    """O contorno da análise que cobre só o meio da carta (a Swiftfoot Boots da #88): o conferido tem 1,7 vez a área dele."""
    card = texture(1, CARD)
    middle = (TRUE - TRUE.mean(0)) * 0.77 + TRUE.mean(0)
    got = scan._refine_quad(scene(card, TRUE), middle, card)
    assert got is not None and np.abs(got - TRUE).max() < 3


def test_an_unrelated_image_or_another_art_with_the_same_frame_leaves_the_outline():
    """Casar outra carta não move o contorno; nem a impressão de outra arte com a mesma moldura e o mesmo texto (a Island de
    arte inteira da #105, uma promo conferida com a de Dominaria United: os pontos ficavam só na linha de tipo, e o recorte
    piorava)."""
    card = texture(1, CARD)
    card[-50:] = texture(7, (CARD[0], 50), per=120)  # a faixa de baixo cheia de pontos, como a linha de tipo e o texto
    frame = scene(card, TRUE)
    assert scan._refine_quad(frame, displaced(TRUE), texture(2, CARD)) is None
    other_art = texture(3, CARD)
    other_art[-50:] = card[-50:]  # só a faixa de baixo igual: pontos de sobra, numa parte só da carta
    assert scan._refine_quad(frame, displaced(TRUE), other_art) is None


def video_of(tmp_path, frames: list[np.ndarray]) -> Path:
    """Um vídeo de 10 quadros por segundo com esses quadros."""
    folder = tmp_path / "frames"
    folder.mkdir()
    for k, frame in enumerate(frames):
        cv2.imwrite(str(folder / f"{k:03d}.png"), cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))
    video = tmp_path / "v.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-framerate", "10", "-i", str(folder / "%03d.png"), "-pix_fmt", "yuv420p",
                    "-crf", "12", str(video)], check=True)
    return video


def catalog(tmp_path, card: np.ndarray) -> Settings:
    """O catálogo com a imagem oficial da carta (`image_path`), de onde a foto do exemplar a busca."""
    settings = Settings(root=tmp_path)
    official = image_path(settings, "mtg-tst", "mtg-x")
    official.parent.mkdir(parents=True)
    cv2.imwrite(str(official), cv2.cvtColor(card, cv2.COLOR_RGB2BGR))
    return settings


def scan_of(tmp_path, video: Path, settings: Settings, cards: list[dict], views: dict | None = None) -> SimpleNamespace:
    """O reconhecimento no ponto do recorte: as cartas com o recorte da análise (pequeno) e o quadro e o contorno delas."""
    run_dir = tmp_path / "r"
    (run_dir / "crops").mkdir(parents=True)
    for c in cards:
        cv2.imwrite(str(run_dir / c["crop"]), np.zeros((170, 122, 3), np.uint8))
        c.update({"set": "mtg-tst", "card_id": "mtg-x", "lang": None})
    return SimpleNamespace(info=probe(video), cards=cards, run_dir=run_dir, progress=lambda *a: None, settings=settings,
                           views=views or {})


def crop_of(s: SimpleNamespace, c: dict) -> np.ndarray:
    return cv2.cvtColor(cv2.imread(str(s.run_dir / c["crop"])), cv2.COLOR_BGR2RGB)


def far(img: np.ndarray, card: np.ndarray) -> float:
    """O quanto o recorte difere da carta (0: é a carta)."""
    return float(np.abs(img.astype(np.int16) - cv2.resize(card, (img.shape[1], img.shape[0]))).mean())


def test_the_photo_of_the_exemplar_comes_from_the_checked_outline_after_the_recognition(tmp_path):
    """A foto do exemplar (`_view_stage`, depois de tudo o que decide a lista) busca a imagem oficial da impressão achada no
    catálogo, confere o contorno no quadro e recorta por ele. O recorte de antes do rodapé (`_hd_stage`) e o contorno do
    reconhecimento (`best_quad`, que o título lido ao longo da carta usa em todos os quadros dela) ficam como estavam: com o
    contorno novo neles, a bancada perdeu a Fabled Passage da #88."""
    card = texture(1, CARD)
    wrong = (displaced(TRUE) / [W, H]).round(4).tolist()
    c = {"uid": "01", "crop": "crops/01.jpg", "t": 0.0, "t_end": 0.9, "best_t": 0.3, "best_quad": wrong}
    s = scan_of(tmp_path, video_of(tmp_path, [scene(card, TRUE)] * 10), catalog(tmp_path, card), [c])
    scan._hd_stage(s)
    before = crop_of(s, c)
    assert c["best_quad"] == wrong  # o recorte do rodapé não confere o contorno
    scan._view_stage(s)
    assert far(crop_of(s, c), card) < 0.5 * far(before, card)  # a foto é a carta; antes, deslocada, pegava o tapete
    assert c["best_quad"] == wrong and crop_of(s, c).shape == before.shape


def test_the_photo_comes_from_the_frame_where_the_card_is_still_inside_its_own_stretch(tmp_path):
    """A foto sai do quadro guardado para ela (`Scan.views`, o da carta parada), não do quadro do reconhecimento (o dedo na
    frente); e só quando esse quadro está no trecho da carta: o título lido ao longo dela pode ter dado parte do trecho a outra."""
    card = texture(1, CARD)
    clean = scene(card, TRUE)
    thumb = clean.copy()
    cv2.circle(thumb, (360, 560), 110, (205, 160, 130), -1)  # o polegar sobre a arte
    place = (TRUE / [W, H]).round(4).tolist()
    cards = [{"uid": "01", "crop": "crops/01.jpg", "t": 0.0, "t_end": 0.9, "best_t": 0.7, "best_quad": place},
             {"uid": "02", "crop": "crops/02.jpg", "t": 0.5, "t_end": 0.9, "best_t": 0.7, "best_quad": place},
             {"uid": "03", "crop": "crops/03.jpg", "t": 0.0, "t_end": 0.9, "best_t": 0.7, "best_quad": place}]
    settings = catalog(tmp_path, card)
    s = scan_of(tmp_path, video_of(tmp_path, [clean] * 5 + [thumb] * 5), settings, cards,
                views={"01": (0.2, place), "02": (0.2, place), "03": (0.2, place)})
    other = image_path(settings, "mtg-tst", "mtg-y")  # a terceira com a imagem oficial de outra carta: não confere
    cv2.imwrite(str(other), cv2.cvtColor(texture(2, CARD), cv2.COLOR_RGB2BGR))
    cards[2]["card_id"] = "mtg-y"
    scan._hd_stage(s)
    before = [crop_of(s, c) for c in cards]
    scan._view_stage(s)
    assert far(crop_of(s, cards[0]), card) < 0.5 * far(before[0], card)  # o quadro limpo, sem o polegar
    assert np.array_equal(crop_of(s, cards[1]), before[1])  # o quadro guardado ficou fora do trecho dela: a foto fica
    assert np.array_equal(crop_of(s, cards[2]), before[2])  # o contorno não conferiu no quadro guardado: a foto fica
