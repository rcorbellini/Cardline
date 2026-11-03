import json
import subprocess

import cv2
import numpy as np
import pytest
from PIL import Image

from cardline import audio, deckart, plate
from cardline.config import Settings
from cardline.index import image_path
from cardline.money import Money
from cardline.overlay import Theme
from cardline.video import VideoWriter, ffmpeg_exe, probe

W, H, FPS = 270, 480, 30  # a filmagem de teste: 1/4 do quadro do vídeo, em pé


def _texture(seed: int) -> np.ndarray:
    """A frente de uma carta de mentira: blocos coloridos (cheios de cantos, como a arte de uma carta)."""
    rng = np.random.default_rng(seed)
    blocks = rng.integers(30, 230, (22, 16, 3)).astype(np.uint8)
    face = cv2.resize(blocks, (315, 440), interpolation=cv2.INTER_NEAREST)
    cv2.rectangle(face, (0, 0), (314, 439), (240, 240, 240), 12)  # a borda clara de uma carta
    return face


def _quad(f: int) -> np.ndarray:
    """O contorno da carta de cima no quadro f: no meio, com a mão balançando um pouco."""
    cx, cy = 135 + 3 * np.sin(f / 5), 230 + 2 * np.cos(f / 7)
    w, h = 75, 105
    return np.float32([[cx - w, cy - h], [cx + w, cy - h], [cx + w, cy + h], [cx - w, cy + h]])


@pytest.fixture
def filmagem(tmp_path):
    """Uma filmagem base de mentira (três cartas, uma por segundo, numa mesa), com o rastro e o scan de um cadastro em
    pilha, e um estalo no som a cada troca."""
    settings = Settings(root=tmp_path, admin_email="dono@teste.dev")
    folder = tmp_path / "runs" / "u1" / "7"
    folder.mkdir(parents=True)
    faces = [_texture(k) for k in range(3)]
    ids = [f"card{k}" for k in range(3)]
    for cid, face in zip(ids, faces):
        path = image_path(settings, "1", cid)
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(face).save(path, format="PNG")
    table = np.zeros((H, W, 3), np.uint8)
    table[:] = (150, 110, 70)
    track, n = [], 3 * FPS
    silent = folder / "mudo.mp4"
    writer = VideoWriter(silent, (W, H), FPS, crf=12)
    rect = np.float32([[0, 0], [315, 0], [315, 440], [0, 440]])
    for f in range(n):
        frame = table.copy()
        top = f // FPS
        q = _quad(f)
        card = cv2.warpPerspective(faces[top], cv2.getPerspectiveTransform(rect, q), (W, H))
        cover = cv2.warpPerspective(np.full((440, 315), 255, np.uint8), cv2.getPerspectiveTransform(rect, q), (W, H)) > 128
        frame[cover] = card[cover]
        writer.write(frame)
        if f % 3 == 0:
            track.append({"t": round(f / FPS, 3), "matches": [{"card": ids[top], "inliers": 40, "votes": 40,
                                                                "quad": (q / [W, H]).round(4).tolist()}]})
    writer.close()
    sr = audio.SR
    sound = np.zeros(3 * sr, np.float32)
    for t in (1.0, 2.0):  # o deslizar de cada troca
        a = int(t * sr)
        sound[a:a + 2400] = np.sin(np.arange(2400) / 3.0) * np.linspace(0.6, 0, 2400)
    wav = folder / "som.wav"
    audio.write_wav(wav, np.repeat(sound[:, None], 2, axis=1))
    video = folder / "pilha.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-i", str(silent), "-i", str(wav), "-c:v", "copy", "-c:a", "aac",
                    "-shortest", str(video)], check=True)
    cards = [{"uid": f"0{k + 1}", "card_id": ids[k], "set": "1", "t": k + 0.1, "t_end": k + 0.9,
              "quad": (_quad(k * FPS + 15) / [W, H]).round(4).tolist()} for k in range(3)]
    (folder / "scan.json").write_text(json.dumps({"version": 1, "kind": "cadastro", "game": "lorcana", "video": "x",
                                                  "video_mode": "pilha", "cards": cards}))
    (folder / "track.json").write_text(json.dumps(track))
    run = {"id": 7, "dir": "runs/u1/7", "video": "runs/u1/7/pilha.mp4", "options": "{}"}
    return settings, run, faces


def test_the_base_follows_each_card_and_puts_the_list_card_in_its_place_with_the_light_of_the_footage(filmagem):
    settings, run, faces = filmagem
    plate.analyze(settings, run)
    assert plate.ready(settings, run)
    base = plate.Base(settings, run)
    meta = base.meta
    assert [c["card_id"] for c in meta["cards"]] == ["card0", "card1", "card2"]
    # a pose de cada quadro parado bate com a de verdade (o quadro do vídeo é 4× a filmagem de teste)
    for f in (10, 40, 75):
        got = [L for L in meta["layers"][f] if L["how"] in ("a", "k")]
        assert got, f
        assert np.abs(np.float32(got[-1]["q"]) - _quad(f) * 4).max() < 6, f

    # a troca: a carta nova entra no contorno, com a luz da filmagem (aqui, a mesma da imagem oficial: fica a cor dela)
    red = np.zeros((plate.CARD[1], plate.CARD[0], 4), np.uint8)
    red[..., 0], red[..., 3] = 220, 255
    frame = next(base.read(40, 1))
    out = base.compose(40, frame, {"02": red})
    inside = cv2.fillConvexPoly(np.zeros(frame.shape[:2], np.uint8), (_quad(40) * 4 * 0.9 + _quad(40).mean(0) * 4 * 0.1).astype(np.int32), 1) > 0
    mean = out[inside].mean(0)
    assert mean[0] > 150 and mean[1] < 90 and mean[2] < 90
    card = cv2.dilate(cv2.fillConvexPoly(np.zeros(frame.shape[:2], np.uint8), (_quad(40) * 4).astype(np.int32), 1), np.ones((9, 9), np.uint8)) > 0
    changed = np.abs(out.astype(int) - frame.astype(int)).sum(2) > 30
    assert (changed & ~card).sum() < 0.002 * changed.size  # fora da carta, a mesa fica como foi filmada

    # o roteiro: cinco cartas da lista em três da filmagem (volta ao começo, com um chicote no corte)
    script = plate.plan(meta, 5)
    items = [e["item"] for e in script]
    assert items == sorted(items) and set(items) == set(range(5))
    assert all(len(e["map"]) <= 2 for e in script)
    runs, cur = [], 0
    for e in script:
        cur = cur + 1 if e.get("whip") else 0
        runs.append(cur)
    assert max(runs) <= plate.WHIP

    # o som é o da filmagem, nos mesmos quadros: os estalos das trocas aparecem, mais altos
    sound = plate.audio(base, script)
    assert len(sound) == len(script) * (audio.SR // FPS)
    assert np.abs(sound).max() > 0.2

    # o vídeo realista inteiro: a filmagem com as cartas, a legenda, o som e a imagem do deck no fim
    items = [{"card_id": f"x{k}", "name": f"Carta {k}", "version": None, "qty": 2, "price_usd": 1.5,
              "image": Image.fromarray(faces[(k + 1) % 3]).convert("RGBA")} for k in range(3)]
    money, theme = Money("USD", 1.0, "2026-11-03"), Theme.of(None)
    image = deckart.render_image(items, "Deck de Teste", "lorcana", money, theme, False, "2026-11-03")
    dv = deckart.PlateDeckVideo(items, "Deck de Teste", "lorcana", money, theme, False, image, base, "no deck", "#2FB5C0")
    out_video = settings.root / "overlay.mp4"
    meta_video = deckart.render_video(dv, out_video, lambda *a: None, 0.5)
    info = probe(out_video)
    assert (info.width, info.height, info.has_audio) == (*deckart.VIDEO_SIZE, True)
    assert meta_video["summary"] == pytest.approx(len(dv.plan) / FPS, abs=0.05)
    # desmarcar a base apaga o que foi preparado
    plate.clear(settings, run)
    assert not plate.ready(settings, run)


def test_the_finger_stays_on_top_but_the_orange_art_of_the_filmed_card_does_not():
    frame = np.zeros((400, 300, 3), np.uint8)
    frame[:] = (150, 110, 70)  # a mesa
    frame[80:320, 60:240] = (235, 235, 235)  # a carta filmada, com a beirada clara
    frame[200:300, 70:120] = (230, 140, 30)  # a arte laranja encostada na borda (de fora, a beirada branca)
    skin_rgb = (205, 150, 130)
    cv2.ellipse(frame, (60, 140), (40, 22), 0, 0, 360, skin_rgb, -1)  # o polegar: de fora para dentro da carta
    covered = np.zeros(frame.shape[:2], np.float32)
    covered[86:314, 66:234] = 1  # a carta trocada (a beirada da sleeve fica de fora)
    occ = plate.Base.occluder(frame, covered)
    assert occ is not None
    assert occ[140, 80] > 0.5  # o polegar em cima da carta
    assert occ[250, 90] < 0.1  # a arte laranja, não


def test_the_sleeve_color_paints_the_clear_edges_around_the_card_and_not_the_table():
    frame = np.zeros((400, 300, 3), np.uint8)
    frame[:] = (150, 110, 70)
    frame[70:330, 50:250] = (225, 225, 228)  # as bordas claras das cartas da pilha
    covered = np.zeros(frame.shape[:2], np.float32)
    covered[80:320, 60:240] = 1
    out = frame.astype(np.float32)
    top = np.float32([[60, 80], [240, 80], [240, 320], [60, 320]])
    plate.tint_sleeves(out, frame, top, covered, "#16161A")
    assert out[75, 150].mean() < 120  # a beirada ficou escura (a sleeve preta)
    assert np.abs(out[10, 10] - frame[10, 10]).max() < 1  # a mesa não muda
