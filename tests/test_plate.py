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
    assert occ[140, 80] > 0.95  # o polegar em cima da carta, inteiro (meio transparente parecia um fantasma)
    assert occ[250, 90] < 0.05  # a arte laranja, não


def test_the_whole_finger_covers_the_new_card_even_where_it_looks_like_the_filmed_card_and_only_from_its_side():
    expect = np.zeros((800, 600, 3), np.float32)
    expect[:] = (150, 110, 70)
    expect[150:650, 120:480] = (235, 235, 235)  # a carta filmada, como a imagem oficial com a luz mostraria
    frame = expect.astype(np.uint8).copy()
    cv2.ellipse(frame, (150, 300), (110, 50), 0, 0, 360, (205, 150, 130), -1)  # o polegar entrando pela esquerda
    frame[290:312, 190:212] = (235, 235, 235)  # um reflexo no meio do polegar, da cor da carta: vira buraco sem tratar
    covered = np.zeros(frame.shape[:2], np.float32)
    covered[156:644, 126:474] = 1
    top = np.float32([[126, 156], [474, 156], [474, 644], [126, 644]])
    occ = plate.Base.occluder(frame, covered, expect)
    assert occ is not None and occ[300, 200] > 0.95  # o buraco fecha: o dedo inteiro fica por cima
    assert occ[300, 240] > 0.95 and occ[500, 300] < 0.05  # e só o dedo
    # a zona do dedo da filmagem: entrando pelo outro lado (a direita), não é dedo
    right = np.zeros(plate.SEGMENTS, bool)
    right[4:8] = True
    assert plate.Base.occluder(frame, covered, expect, top, right) is None
    left = np.zeros(plate.SEGMENTS, bool)
    left[12:16] = True
    assert plate.Base.occluder(frame, covered, expect, top, left)[300, 200] > 0.95


def test_a_screen_recording_is_cropped_inside_the_instagram_buttons_and_titled_cards_are_skipped():
    # a gravação de tela de um Reel (1008×2244): o recorte em pé fica dentro da parte sem os botões
    box = (0.0, 0.075, 0.885, 0.8)
    geo = plate.geometry(1008, 2244, (0.5, 0.58), box)
    sw, sh = geo.scaled
    assert geo.x0 >= 0 and geo.x0 + plate.SIZE[0] <= box[2] * sw + 1
    assert geo.y0 >= box[1] * sh - 1 and geo.y0 + plate.SIZE[1] <= box[3] * sh + 1
    # sem recorte, a filmagem em pé inteira cobre o quadro
    full = plate.geometry(2160, 3840, (0.5, 0.5))
    assert (full.short, full.x0, full.y0, full.scaled) == (1080, 0, 0, (1080, 1920))

    # o título gravado por cima ("Creatures"), acima da carta; as bordas brancas da pilha, logo acima, não contam
    img = np.zeros((1920, 1080, 3), np.uint8)
    img[:] = (20, 140, 150)  # o playmat
    quad = np.float32([[240, 700], [840, 700], [840, 1540], [240, 1540]])
    img[680:700, 240:840] = 245  # a beirada da pilha
    assert not plate.title_over(img, quad)
    img[300:330, 300:800] = 250  # uma faixa clara comprida (como o sol na mesa): não é título
    assert not plate.title_over(img, quad)
    for i, letter in enumerate("Creatures"):  # as letras, uma ao lado da outra, com o contorno escuro
        cv2.putText(img, letter, (300 + i * 58, 560), cv2.FONT_HERSHEY_SIMPLEX, 2.6, (30, 30, 30), 16)
        cv2.putText(img, letter, (300 + i * 58, 560), cv2.FONT_HERSHEY_SIMPLEX, 2.6, (250, 250, 250), 7)
    assert plate.title_over(img, quad)

    # o roteiro pula a carta com título, com um corte (chicote) no lugar
    cards = [{"uid": f"0{i}", "show": i * 30, "rest": [i * 30 + 5, i * 30 + 25]} for i in range(5)]
    layers = [[{"uid": f"0{k // 30}", "q": [[0, 0], [1, 0], [1, 1], [0, 1]], "how": "k"}] if 5 <= k % 30 <= 25 else [] for k in range(150)]
    meta = {"cards": cards, "layers": layers, "skip": ["02"]}
    script = plate.plan(meta, 3)
    filmed = {uid for e in script for uid in e["map"]}
    assert "02" not in filmed and len({e["item"] for e in script}) == 3
    assert any(e.get("whip") and e["k"] is None for e in script)  # o corte da 01 para a 03


def test_only_the_admin_marks_a_footage_as_a_model_and_a_private_one_stays_with_the_admin(tmp_path, monkeypatch):
    from cardline import auth, db, pipeline

    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    settings = Settings(root=tmp_path, admin_email="dono@teste.dev")
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    friend = auth.upsert_user(con, "amiga@teste.dev", "Amiga Souza")
    video = tmp_path / "pilha.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=64x64:rate=10:duration=1",
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    run_id = pipeline.create_run(settings, video, move=True, kind="cadastro", user_id=boss.id)
    with con:
        con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (run_id,))
    folder = pipeline.run_folder(settings, run_id)
    with pytest.raises(ValueError):  # sem o rastro das cartas (o cadastro ainda não leu o vídeo), não vira modelo
        pipeline.update_base(settings, run_id, True)
    (folder / "track.json").write_text("[]")
    pipeline.update_base(settings, run_id, True, "Mesa de madeira", True)
    run = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    assert plate.base_name(run) == "Mesa de madeira"
    assert [r["id"] for r in plate.bases(settings, con, boss.id)] == [run_id]
    assert plate.bases(settings, con, friend.id) == []  # o modelo só para o administrador (a filmagem de outra pessoa)
    assert plate.pick(settings, con, None, friend.id) is None
    pipeline.update_base(settings, run_id, None, None, False)
    assert [r["id"] for r in plate.bases(settings, con, friend.id)] == [run_id]
    with pytest.raises(ValueError):  # o recorte precisa ser uma parte razoável do vídeo
        pipeline.update_base(settings, run_id, None, None, None, [0.5, 0.5, 0.6, 0.6])
    pipeline.update_base(settings, run_id, None, None, None, [0, 0.075, 0.885, 0.8])
    assert json.loads(con.execute("SELECT options FROM runs WHERE id = ?", (run_id,)).fetchone()[0])["base_crop"] == [0, 0.075, 0.885, 0.8]
    pipeline.update_base(settings, run_id, False)  # desmarcar tira o nome, o "só para mim" e o recorte juntos
    options = json.loads(con.execute("SELECT options FROM runs WHERE id = ?", (run_id,)).fetchone()[0])
    assert not {"base", "base_name", "base_private", "base_crop"} & set(options)
