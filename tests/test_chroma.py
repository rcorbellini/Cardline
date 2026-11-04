import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from cardline import auth, chroma, db, deckart, pipeline
from cardline.config import Settings
from cardline.index import image_path
from cardline.server import create_app
from cardline.video import VideoWriter, probe

pytestmark = pytest.mark.contas  # o administrador e a outra conta entram com a própria sessão

W, H, FPS = 384, 216, 24  # o modelo de teste: deitado, pequeno, como os vídeos feitos com IA
PINK, GREEN, SKIN, SIDE = (244, 134, 160), (166, 203, 73), (211, 156, 127), (86, 50, 40)
PILE = np.float32([[156, 63], [228, 63], [228, 153], [156, 153]])  # a carta de cima da pilha, no meio do quadro


def _frame(f: int) -> np.ndarray:
    """O quadro f do modelo de mentira: a pilha verde no fundo rosa, com a lateral escura embaixo. Duas puxadas: a mão
    (uma elipse cor de pele) entra pela direita e leva a carta de cima para a direita (quadros 24 a 47), descansa fora,
    e depois entra pela esquerda e leva a outra para a esquerda (quadros 76 a 99). Fora disso, a pilha fica sozinha."""
    img = np.zeros((H, W, 3), np.uint8)
    img[:] = PINK
    cv2.rectangle(img, (156, 153), (228, 160), SIDE, -1)  # a lateral da pilha
    cv2.rectangle(img, (156, 63), (228, 153), GREEN, -1)
    for start, side in ((24, 1), (76, -1)):
        t = f - start
        if not 0 <= t < 24:
            continue
        move = max(0, t - 6) * 9 * side  # a mão chega (6 quadros) e leva a carta
        if move:
            x0 = 156 + move
            cv2.rectangle(img, (x0, 63), (x0 + 72, 153), GREEN, -1)
            cv2.rectangle(img, (x0, 63), (x0 + 1, 153), (120, 150, 50), -1)  # a borda da carta de cima (a sombra dela)
        hx = (228 + 26 if side > 0 else 156 - 26) + move
        cv2.ellipse(img, (int(hx), 110), (34, 20), 0, 0, 360, SKIN, -1)
    rng = np.random.default_rng(f)
    return np.clip(img.astype(np.int16) + rng.integers(-2, 3, img.shape), 0, 255).astype(np.uint8)


@pytest.fixture
def template(tmp_path):
    path = tmp_path / "modelo.mp4"
    writer = VideoWriter(path, (W, H), FPS, crf=14)
    for f in range(5 * FPS):
        writer.write(_frame(f))
    writer.close()
    return path


def test_the_template_is_read_as_hands_taking_cards_off_a_green_pile_on_pink(template, tmp_path):
    meta = chroma.analyze(template, tmp_path / "preparo")
    # as cores: o fundo é o rosa da beirada e as cartas, o verde do meio
    assert chroma.hue_gap(np.float32(meta["keys"]["bg"]), 8) < 15
    assert chroma.hue_gap(np.float32(meta["keys"]["card"]), 110) < 15
    # a pilha (a carta de cima) parada no meio
    pile = np.float32(meta["pile"][10])
    assert np.abs(pile - PILE).max() < 4
    # as duas puxadas, uma para cada lado, achadas desde o começo do movimento e até a carta sair da tela
    flicks = [f for f in meta["flicks"] if f["kind"] == "flick"]
    assert [f["dir"] for f in flicks] == [1, -1]
    assert 28 <= flicks[0]["start"] <= 34 and flicks[0]["end"] <= 48
    # a carta puxada tem o tamanho da pilha e anda junto com a verde
    q = np.float32(flicks[0]["quads"][str(flicks[0]["start"] + 4)])
    x0 = 156 + (flicks[0]["start"] + 4 - 24 - 6) * 9
    assert abs(q[:, 0].min() - x0) < 6 and abs(chroma.quad_size(q)[0] - 72) < 6
    # a mão só aparece em volta das puxadas; antes, no meio e no fim a pilha fica sozinha (onde dá para cortar)
    hand = meta["hand"]
    assert max(hand[:20]) < chroma.HAND_FREE and max(hand[52:72]) < chroma.HAND_FREE and max(hand[104:]) < chroma.HAND_FREE
    assert max(hand[26:40]) > chroma.HAND_FREE

    # o roteiro de 4 cartas: a primeira em cima, cada puxada tira uma e mostra a seguinte, e a última fica no fim;
    # as puxadas se repetem e o corte (quando o modelo volta ao começo) cai num quadro sem mão
    plan = chroma.plan(meta, 4)
    tops = [e["top"] for e in plan]
    assert tops[0] == 0 and tops[-1] == 3 and tops == sorted(tops)
    moves = [(e["move"], e["top"]) for e in plan if e["move"] is not None]
    assert {m for m, _ in moves} == {0, 1, 2} and all(top == m + 1 for m, top in moves)
    for i, e in enumerate(plan):
        if e["cut"]:
            assert hand[e["k"]] < chroma.HAND_FREE and hand[plan[i - 1]["k"]] < chroma.HAND_FREE
    assert chroma.plan(meta, 1) and all(e["move"] is None for e in chroma.plan(meta, 1))


def test_the_model_draws_the_list_card_in_the_sleeve_over_the_chosen_background_with_the_hand_on_top(template, tmp_path,
                                                                                                         monkeypatch):
    folder = tmp_path / "m1"
    (folder / "preparo").mkdir(parents=True)
    template.replace(folder / "video.mp4")
    chroma.analyze(folder / "video.mp4", folder / "preparo")
    model = chroma.Model(folder)
    face = np.zeros((880, 630, 4), np.uint8)
    face[:] = (40, 90, 230, 255)  # a carta da lista: azul
    nxt = face.copy()
    nxt[..., :3] = (230, 200, 40)  # a de baixo: amarela
    bg = np.zeros((1920, 1080, 3), np.float32)
    bg[:] = (30, 30, 30)
    red = chroma.hex_rgb("#B3202A")
    plan = [{"k": k, "top": 0, "move": None, "cut": False} for k in (10, 11, 27)]  # o 27: a mão chegando na pilha
    flick = next(f for f in model.meta["flicks"] if f["kind"] == "flick")
    j = flick["start"] + 3
    plan.append({"k": j, "top": 1, "move": 0, "flick": model.meta["flicks"].index(flick), "cut": True})
    frames = list(model.render(plan, [face, nxt], red, bg))
    assert all(f.shape == (1920, 1080, 3) for f in frames)
    still = frames[0].astype(int)
    P = model.pile
    cx, cy = P.mean(0).astype(int)
    # o meio da pilha é a frente da carta (azul), a beirada é a sleeve vermelha e fora dela o fundo escolhido (sem rosa)
    assert still[cy, cx, 2] > 180 and still[cy, cx, 0] < 90
    edge = (P[0] * 0.5 + P[1] * 0.5 + np.float32([0, 6])).astype(int)  # logo abaixo do lado de cima: a sleeve
    assert still[edge[1], edge[0], 0] > still[edge[1], edge[0], 1] + 40
    assert np.abs(still[100, 100] - 30).max() < 12  # o fundo escolhido, sem nada do rosa
    pink = (still[..., 0] > 200) & (still[..., 1] < 160) & (still[..., 2] > 130)
    assert pink.mean() < 0.001
    # a pilha é desenhada: fica parada de um quadro do modelo para o outro (só o grão muda)
    blur = lambda f: cv2.GaussianBlur(f.astype(np.float32), (0, 0), 4)  # noqa: E731
    y0, y1 = int(P[:, 1].min()), int(P[:, 1].max())
    x0, x1 = int(P[:, 0].min()), int(P[:, 0].max())
    assert np.abs(blur(frames[0])[y0:y1, x0:x1] - blur(frames[1])[y0:y1, x0:x1]).mean() < 1.5
    # a mão do modelo fica por cima, com a cor dela (a borda sem o verde e o rosa)
    skin = (np.abs(frames[2].astype(int) - np.int32(chroma.hex_rgb("#D39C7F"))).max(2) < 30)
    assert skin.mean() > 0.002
    # na puxada, a carta de cima (azul) sai para a direita e a de baixo (amarela) aparece no lugar dela
    moving = frames[3].astype(int)
    left = (P[0] * 0.75 + P[3] * 0.25 + (P[1] - P[0]) * 0.12).astype(int)
    assert moving[left[1], left[0], 0] > 170 and moving[left[1], left[0], 2] < 120


def _card_png(settings, set_code, card_id, color):
    path = image_path(settings, set_code, card_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (63 * 4, 88 * 4), color).save(path, format="PNG")


def test_the_admin_sends_a_template_and_the_realistic_export_uses_it_with_the_chosen_sleeve(template, tmp_path,
                                                                                            monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    monkeypatch.setattr("cardline.catalog.fetch_cards", lambda con, code, langs=(): [])
    monkeypatch.setattr(deckart, "FINALE", 0.4)
    monkeypatch.setattr(chroma, "INTRO", 3)  # o vídeo curto: a pilha parada só uns quadros antes e depois
    monkeypatch.setattr(chroma, "OUTRO", 3)
    settings = Settings(root=tmp_path, admin_email="dono@teste.dev")
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    friend = auth.upsert_user(con, "amiga@teste.dev", "Amiga Souza")
    with con:
        con.executemany("INSERT INTO cards(id, set_code, number, sort_number, name, version, rarity, ink, cost, usd, usd_foil)"
                        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [
                            ("jafar", "1", "40", 40, "Jafar", "Wicked Sorcerer", "Common", "Amethyst", 4, 0.5, 2.0),
                            ("mickey", "1", "12", 12, "Mickey Mouse", "Brave Little Tailor", "Rare", "Amber", 8, 3.0, 9.0)])
    _card_png(settings, "1", "jafar", (150, 60, 200))
    _card_png(settings, "1", "mickey", (230, 180, 40))
    data = template.read_bytes()
    with TestClient(create_app(settings)) as client:
        def as_(user):
            client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))

        # só o administrador envia, vê e apaga os modelos
        as_(friend)
        assert client.get("/api/admin/video-models").status_code == 403
        assert client.post("/api/admin/video-models?name=Mãos", content=data).status_code == 403
        as_(boss)
        # um vídeo que não é chroma key (sem as duas cores) volta com o que falta
        plain = tmp_path / "liso.mp4"
        w = VideoWriter(plain, (W, H), FPS)
        for f in range(3 * FPS):
            w.write(np.full((H, W, 3), 120, np.uint8))
        w.close()
        bad = client.post("/api/admin/video-models?name=Liso", content=plain.read_bytes())
        assert bad.status_code == 400 and "cor" in bad.json()["detail"]
        made = client.post("/api/admin/video-models?name=Duas%20mãos&ext=mp4", content=data)
        assert made.status_code == 201
        mid = made.json()["id"]
        assert made.json()["name"] == "Duas mãos" and made.json()["ready"] is False
        assert client.get(f"/api/admin/video-models/{mid}/poster.jpg").status_code == 200
        # o modelo é o padrão do realista para todo mundo, com o fundo e a sleeve escolhidos
        bases = client.get("/api/meta").json()["video_bases"]
        assert bases[0] == {"id": mid, "name": "Duas mãos", "private": False, "kind": "chroma"}
        as_(friend)
        assert client.get("/api/meta").json()["video_bases"][0]["id"] == mid
        as_(boss)

        deck = client.post("/api/lists", json={"game": "lorcana", "name": "Deck do Jafar", "kind": "deck",
                                               "text": "4 Jafar - Wicked Sorcerer\n2 Mickey Mouse - Brave Little Tailor"}).json()["id"]
        assert client.post(f"/api/lists/{deck}/deck-run?output=video&style=realista&sleeve=vermelha").status_code == 400
        run_id = client.post(f"/api/lists/{deck}/deck-run?currency=USD&output=video&style=realista&template={mid}"
                             f"&sleeve=%23b3202a").json()["id"]
        run = client.get(f"/api/runs/{run_id}").json()
        assert (run["options"]["template"], run["options"]["sleeve"]) == (mid, "#B3202A")
        assert pipeline.execute(settings, run_id), con.execute("SELECT error FROM runs WHERE id = ?", (run_id,)).fetchone()[0]
        folder = pipeline.run_folder(settings, run_id)
        info = probe(folder / "overlay.mp4")
        assert (info.width, info.height, info.has_audio) == (*deckart.VIDEO_SIZE, True)
        assert chroma.ready(chroma.model_dir(settings, mid))  # preparado na primeira exportação, e fica pronto
        assert client.get("/api/admin/video-models").json()["items"][0]["ready"] is True

        # trocar a sleeve e o fundo deixa o vídeo desatualizado; a cor fora do formato volta 400
        assert client.patch(f"/api/runs/{run_id}", json={"sleeve": "azul"}).status_code == 400
        assert client.patch(f"/api/runs/{run_id}", json={"sleeve": "#2453B8", "background": "liso"}).status_code == 200
        run = client.get(f"/api/runs/{run_id}").json()
        assert run["options"]["sleeve"] == "#2453B8" and run["steps"][-1]["status"] == "stale"

        # só para o administrador: some da lista das outras contas, e o modelo que ela não vê não serve
        assert client.patch(f"/api/admin/video-models/{mid}", json={"private": True, "name": "Teste"}).json()["private"] is True
        as_(friend)
        assert all(b["id"] != mid for b in client.get("/api/meta").json()["video_bases"])
        friend_deck = client.post("/api/lists", json={"game": "lorcana", "name": "Meu deck", "kind": "deck",
                                                      "text": "1 Jafar - Wicked Sorcerer"}).json()["id"]
        assert client.post(f"/api/lists/{friend_deck}/deck-run?output=video&style=realista&template={mid}").status_code == 400
        as_(boss)
        # apagar: o modelo sai da lista, e o nome que não é de modelo não existe
        assert client.delete("/api/admin/video-models/x1").status_code == 404
        assert client.delete(f"/api/admin/video-models/{mid}").json() == {"ok": True}
        assert client.get("/api/admin/video-models").json()["items"] == []
        assert not chroma.models_dir(settings).joinpath(mid).exists()


def test_a_drawn_template_is_read_in_two_passes_and_draws_the_bare_card_without_grain(template, tmp_path):
    folder = tmp_path / "m2"
    folder.mkdir()
    template.replace(folder / "video.mp4")
    (folder / "info.json").write_text('{"name": "Mãos de desenho", "style": "desenho"}')
    assert chroma.style_of(folder) == "desenho"
    chroma.prepare(folder)  # o desenho prepara com as duas passadas
    model = chroma.Model(folder)
    assert model.drawn
    assert [f["dir"] for f in model.meta["flicks"] if f["kind"] == "flick"] == [1, -1]
    assert np.abs(np.float32(model.meta["pile"][10]) - PILE).max() < 4
    face = np.zeros((880, 630, 4), np.uint8)
    face[:] = (40, 90, 230, 255)
    bg = np.zeros((1920, 1080, 3), np.float32)
    bg[:] = (30, 30, 30)
    plan = [{"k": k, "top": 0, "move": None, "cut": False} for k in (10, 11)]
    a, b = (f.astype(int) for f in model.render(plan, [face], (200, 30, 30), bg))
    P = model.pile
    # sem sleeve: a frente da carta vai até perto da beirada (a cor escolhida não aparece) e a lateral é a borda clara
    edge = (P[0] * 0.5 + P[1] * 0.5 + np.float32([0, 8])).astype(int)
    assert a[edge[1], edge[0], 2] > 150 and a[edge[1], edge[0], 0] < 90
    below = (P[2] * 0.5 + P[3] * 0.5 + np.float32([0, chroma.quad_size(P)[1] * chroma.STACK * 0.6])).astype(int)
    assert a[below[1], below[0]].min() > 110
    # o desenho é liso: sem o grão da câmera, a pilha parada é igual de um quadro para o outro
    y0, y1 = int(P[:, 1].min()) + 20, int(P[:, 1].max()) - 20
    x0, x1 = int(P[:, 0].min()) + 20, int(P[:, 0].max()) - 20
    assert np.abs(a[y0:y1, x0:x1] - b[y0:y1, x0:x1]).max() <= 2


def test_where_the_tracking_slipped_between_two_calm_frames_the_pile_goes_straight_from_one_to_the_other():
    q0 = PILE.copy()
    q1 = PILE + np.float32([10, 0])
    # o rastreio acertou (a carta achada no segundo quadro calmo bate com ele): o trecho fica como está
    assert chroma._drift_fix([(0, q0, q0), (20, q1 + 0.5, q1)]) == {}
    # escorregou (a pilha rastreada estava 15 px longe da carta achada): o trecho anda em linha reta entre as duas
    fixed = chroma._drift_fix([(0, q0, q0), (20, q1 + np.float32([15, -15]), q1)])
    assert sorted(fixed) == list(range(21))
    assert np.allclose(fixed[10], PILE + np.float32([5, 0]))


def test_a_drawn_template_goes_into_the_drawing_style_and_not_into_the_realistic_choices(template, tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    monkeypatch.setattr("cardline.catalog.fetch_cards", lambda con, code, langs=(): [])
    monkeypatch.setattr(deckart, "FINALE", 0.4)
    monkeypatch.setattr(chroma, "INTRO", 3)
    monkeypatch.setattr(chroma, "OUTRO", 3)
    used = []
    real_init = deckart.DrawnChromaDeckVideo.__init__

    def spy(self, *a, **k):
        used.append(a[7].dir.name)  # o modelo
        real_init(self, *a, **k)

    monkeypatch.setattr(deckart.DrawnChromaDeckVideo, "__init__", spy)
    settings = Settings(root=tmp_path, admin_email="dono@teste.dev")
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    with con:
        con.execute("INSERT INTO cards(id, set_code, number, sort_number, name, version, rarity, ink, cost, usd, usd_foil)"
                    " VALUES ('jafar', '1', '40', 40, 'Jafar', 'Wicked Sorcerer', 'Common', 'Amethyst', 4, 0.5, 2.0)")
    _card_png(settings, "1", "jafar", (150, 60, 200))
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        made = client.post("/api/admin/video-models?name=Desenho&ext=mp4&style=desenho", content=template.read_bytes()).json()
        mid = made["id"]
        assert made["style"] == "desenho"
        assert client.get("/api/meta").json()["video_bases"] == []  # o realista não oferece o modelo de desenho
        deck = client.post("/api/lists", json={"game": "lorcana", "name": "Deck do Jafar", "kind": "deck",
                                               "text": "2 Jafar - Wicked Sorcerer"}).json()["id"]
        run_id = client.post(f"/api/lists/{deck}/deck-run?currency=USD&output=video").json()["id"]
        assert pipeline.execute(settings, run_id), con.execute("SELECT error FROM runs WHERE id = ?", (run_id,)).fetchone()[0]
        assert used == [mid]  # o estilo desenho usou as mãos do modelo
        assert probe(pipeline.run_folder(settings, run_id) / "overlay.mp4").has_audio
        folder = chroma.model_dir(settings, mid)
        assert chroma.ready(folder)
        # virar realista: o preparo de antes sai (o desenho prepara de outro jeito) e o realista passa a oferecer
        assert client.patch(f"/api/admin/video-models/{mid}", json={"style": "realista"}).json()["style"] == "realista"
        assert not chroma.ready(folder)
        assert [b["id"] for b in client.get("/api/meta").json()["video_bases"]] == [mid]
