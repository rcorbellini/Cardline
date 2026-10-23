import dataclasses
import subprocess

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from cardline import db, scan
from cardline.config import Settings
from cardline.index import index_path
from cardline.server import create_app
from cardline.video import ffmpeg_exe


def fake_index(settings, code: str, cards: int, per_card: int) -> None:
    path = index_path(settings, code)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, card_ids=np.array([f"{code}-{i}" for i in range(cards)]), counts=np.full(cards, per_card))


def test_many_sets_fit_in_memory_with_fewer_keypoints_and_processes(tmp_path):
    settings = Settings(root=tmp_path, workers=8)
    fake_index(settings, "1", 200, 900)
    for code in ("pkm-sv01", "pkm-sv02", "pkm-sv03", "pkm-sv04", "pkm-sv05"):
        fake_index(settings, code, 500, 900)
    gb = 1 << 30
    # um set: o índice cheio, todos os processos
    assert scan.plan_workers(settings, ["1"], available=25 * gb) == (None, 8)
    # cinco sets (um cadastro de coleção): menos keypoints por carta e só os processos que cabem na memória livre
    per_card, workers = scan.plan_workers(settings, ["pkm-sv01", "pkm-sv02", "pkm-sv03", "pkm-sv04", "pkm-sv05"],
                                          available=25 * gb)
    assert per_card == scan.DESC_BUDGET // 2500 and 1 <= workers < 8
    assert workers * 2500 * per_card * scan.BYTES_PER_DESC <= 25 * gb * 0.6
    # com pouca memória, um processo só (devagar, mas não cai)
    assert scan.plan_workers(settings, ["pkm-sv01", "pkm-sv02"], available=gb)[1] == 1


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    return Settings(root=tmp_path)


def test_a_collection_pipeline_takes_several_sets_and_refuses_unknown_ones(settings):
    for code in ("pkm-sv01", "pkm-sv02"):
        fake_index(settings, code, 2, 10)
    video = settings.root / "colecao.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "testsrc=size=64x64:rate=10:duration=1",
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    with TestClient(create_app(settings)) as client:
        def send(sets):
            return client.post("/api/runs", params={"filename": "colecao.mp4", "kind": "cadastro", "game": "pokemon",
                                                    "set_hint": sets}, content=video.read_bytes())
        bad = send("pkm-sv01,pkm-sv09")
        assert bad.status_code == 400 and "pkm-sv09" in bad.json()["detail"]
        assert send("1").status_code == 400  # um set de Lorcana
        ok = send("pkm-sv01, pkm-sv02,pkm-sv01")
        assert ok.status_code == 201
    con = db.connect(settings.db_path)
    assert con.execute("SELECT set_hint FROM runs WHERE id = ?", (ok.json()["id"],)).fetchone()[0] == "pkm-sv01,pkm-sv02"


def test_including_a_set_adds_to_the_automatic_ones_instead_of_freezing_the_list(settings):
    for code in ("pkm-sv01", "pkm-sv02"):
        fake_index(settings, code, 2, 10)
    video = settings.root / "colecao.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "testsrc=size=64x64:rate=10:duration=1",
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    with TestClient(create_app(settings)) as client:
        run = client.post("/api/runs", params={"filename": "colecao.mp4", "kind": "cadastro", "game": "pokemon"},
                          content=video.read_bytes()).json()["id"]
        con = db.connect(settings.db_path)
        with con:
            con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (run,))
            con.execute("UPDATE run_steps SET status = 'done' WHERE run_id = ?", (run,))
        assert client.patch(f"/api/runs/{run}", json={"more_sets": ["pkm-sv09"]}).status_code == 400  # sem índice
        assert client.patch(f"/api/runs/{run}", json={"more_sets": ["pkm-sv02", "pkm-sv02"]}).status_code == 200
        detail = client.get(f"/api/runs/{run}").json()
        # a lista não ficou fixa: o set a mais vai nas opções, o scan continua achando os outros sozinho
        assert detail["options"]["more_sets"] == ["pkm-sv02"] and detail["set_hint"] == [] and detail["status"] == "stale"
        assert client.patch(f"/api/runs/{run}", json={"more_sets": []}).status_code == 200
        assert "more_sets" not in client.get(f"/api/runs/{run}").json()["options"]


def test_light_index_is_split_into_batches_that_fit_the_budget(tmp_path):
    settings = Settings(root=tmp_path)
    for code in ("1", "2", "3", "4"):
        fake_index(settings, code, 100, 900)  # 100 cartas × 250 keypoints leves = 25 mil por set
    sets = ["1", "2", "3", "4"]
    assert scan.light_batches(settings, sets) == [sets]  # cabe tudo no orçamento
    assert scan.light_batches(settings, sets, budget=60_000) == [["1", "2"], ["3", "4"]]
    assert scan.light_batches(settings, sets, budget=1) == [["1"], ["2"], ["3"], ["4"]]  # um set grande vai sozinho


def test_art_groups_join_reprints_across_sets_by_hash_only(tmp_path):
    from cardline.index import _art_groups, all_art_groups

    settings = Settings(root=tmp_path)
    rng = np.random.default_rng(1)
    a, b, c = (rng.integers(0, 256, 32, dtype=np.uint8) for _ in range(3))
    near_a = a.copy()
    near_a[0] ^= 0b111  # 3 bits de diferença: a mesma arte
    for code, hashes in (("1", [a, b]), ("2", [near_a, c])):
        path = index_path(settings, code)
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez(path, card_ids=np.array([f"{code}-{i}" for i in range(2)]), hashes=np.stack(hashes))
    groups, sizes = all_art_groups(settings, ["1", "2"])
    assert sizes == [2, 2]
    assert groups[0] == groups[2] and len({*groups.tolist()}) == 3  # a reimpressão no outro set é do mesmo grupo
    # o resultado é o de comparar byte a byte
    hashes = np.stack([a, b, near_a, c])
    slow = _art_groups(hashes.copy(), None)
    assert (slow == groups).all()


def test_detect_sets_gives_the_same_answer_in_one_batch_or_many(tmp_path, monkeypatch):
    from PIL import Image

    from cardline.index import build_set_index, image_path
    from cardline.video import VideoInfo

    settings = Settings(root=tmp_path)
    rng = np.random.default_rng(7)
    arts = {}
    for code in ("1", "2", "3"):
        path = image_path(settings, code, f"{code}-a")
        path.parent.mkdir(parents=True, exist_ok=True)
        arts[code] = (cv2.GaussianBlur(rng.integers(0, 256, (700, 500, 3), dtype=np.uint8), (0, 0), 2) * 1.0).clip(0, 255).astype(np.uint8)
        Image.fromarray(arts[code]).save(path, "PNG")
        build_set_index(settings, code, [f"{code}-a"])
    # o vídeo só mostra a carta do set 2
    monkeypatch.setattr(scan, "read_frames", lambda info, side, fps=None: iter([arts["2"]] * 6))
    info = VideoInfo(tmp_path / "v.mp4", 500, 700, 3.0, 2.0, None, None, False)
    progress = lambda frac, msg: None  # noqa: E731
    loads = []
    real_load = scan.load_index
    monkeypatch.setattr(scan, "load_index", lambda s, codes, **kw: loads.append(codes) or real_load(s, codes, **kw))
    one = scan.detect_sets(settings, info, progress, game="lorcana")
    assert loads == [["1", "2", "3"]]
    loads.clear()
    monkeypatch.setattr(scan, "LIGHT_BUDGET", 1)  # um set por lote
    many = scan.detect_sets(settings, info, progress, game="lorcana")
    assert loads == [["1"], ["2"], ["3"]]
    assert one == many == ["2"]
    assert scan.detect_sets(settings, info, progress, game="lorcana", every=True) == ["2"]  # o cadastro


def test_keyframes_are_read_alone_and_few_of_them_fall_back_to_the_frame_rate(tmp_path):
    from cardline.video import probe, read_keyframes

    video = tmp_path / "v.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=64x64:rate=10:duration=6",
                    "-pix_fmt", "yuv420p", "-g", "10", str(video)], check=True)  # um quadro-chave por segundo
    info = probe(video)
    frames = read_keyframes(info, 64)
    assert frames is not None and len(frames) == 6 and frames[0].shape == (64, 64, 3)
    assert read_keyframes(info, 64, limit=3) is None  # mais que o limite: vídeo longo, volta à taxa de frames
    settings = Settings(root=tmp_path)
    assert scan._keyframes(settings, info, 64) is None  # só 6 (menos de MIN_KEYFRAMES): lê por taxa de frames


def test_the_shared_index_gives_more_keypoints_per_card_and_every_process(tmp_path):
    settings = Settings(root=tmp_path, workers=8, shared_index_budget=4_000_000)
    for code in ("pkm-sv01", "pkm-sv02", "pkm-sv03", "pkm-sv04", "pkm-sv05"):
        fake_index(settings, code, 500, 900)  # 2.500 cartas × 900 = 2,25 milhões de descritores
    gb = 1 << 30
    sets = ["pkm-sv01", "pkm-sv02", "pkm-sv03", "pkm-sv04", "pkm-sv05"]
    per_card, workers = scan.plan_workers(settings, sets, available=25 * gb)
    assert per_card == scan.DESC_BUDGET // 2500 and workers < 8  # um índice por processo: poucos pontos e poucos processos
    assert scan.plan_workers(settings, sets, available=25 * gb, shared=True) == (None, 8)  # um índice só: tudo, e todos os processos
    # com a memória curta, o orçamento do índice único é o mesmo (a mesma lista de cartas com o PC livre ou ocupado)
    assert scan.plan_workers(settings, sets, available=2 * gb, shared=True) == (None, 8)
    small = dataclasses.replace(settings, shared_index_budget=1_000_000)
    assert scan.plan_workers(small, sets, available=2 * gb, shared=True) == scan.plan_workers(small, sets, available=64 * gb, shared=True)
    assert scan.plan_workers(small, sets, shared=True)[0] == 1_000_000 // 2500


def test_the_scan_waits_for_free_memory_instead_of_shrinking_the_index(monkeypatch):
    free = iter([2, 2, 12, 12])
    monkeypatch.setattr(scan, "_mem_available", lambda: next(free) << 30)
    said, slept = [], []
    assert scan.wait_for_memory(10 << 30, lambda f, m: said.append(m), slept.append) is True
    assert len(slept) == 1 and "Esperando memória livre" in said[0]
    monkeypatch.setattr(scan, "_mem_available", lambda: 2 << 30)
    monkeypatch.setattr(scan, "MEMORY_WAIT_S", 30)
    slept.clear()
    assert scan.wait_for_memory(10 << 30, lambda f, m: None, slept.append) is False and len(slept) == 3  # passado o tempo, segue


def test_a_weak_card_is_swapped_for_the_one_that_clearly_wins_in_the_full_set_index(tmp_path, monkeypatch):
    """Uma foil com brilho forte perde a arte no índice leve e sai como outra carta da mesma moldura: o recorte contra o
    índice completo do set mostra a certa com folga."""
    settings = Settings(root=tmp_path)
    con = db.connect(settings.db_path)
    with con:
        con.executemany("INSERT INTO cards(id, set_code, number, sort_number, name, rarity) VALUES (?, 's', ?, ?, ?, 'rare')",
                        [("a", "1", 1, "My Precious"), ("b", "2", 2, "Bofur"), ("c", "3", 3, "Ori")])
    (tmp_path / "crops").mkdir()
    for n in (1, 2, 3, 4):
        cv2.imwrite(str(tmp_path / "crops" / f"0{n}.jpg"), np.zeros((20, 14), np.uint8))

    def card(n, cid, inliers, **kw):
        return {"uid": f"0{n}", "card_id": cid, "set": "s", "number": "1", "name": cid, "name_pt": None, "version": None,
                "rarity": "rare", "ink": None, "lang": None, "inliers": inliers, "crop": f"crops/0{n}.jpg", "alternatives": [], **kw}

    cards = [card(1, "a", 21),  # a Bofur foil, lida como My Precious
             card(2, "c", 30),  # a certa, e o recheck concorda
             card(3, "c", 100),  # firme: nem é conferida
             card(4, "a", 25)]  # a outra tem pontos, mas não com folga
    seen = []

    def rank(settings, code, crops):
        seen.append(len(crops))
        return [[("b", "en", 22), ("a", "en", 8)], [("c", "en", 35), ("b", "en", 5)], [("a", "en", 30), ("c", "en", 20)]]

    monkeypatch.setattr(scan, "_rank_in_set", rank)
    assert scan._recheck(settings, con, cards, tmp_path, lambda f, m: None) == 1
    assert seen == [3]  # só as de pouca certeza, de uma vez por set
    swapped = cards[0]
    assert (swapped["card_id"], swapped["name"], swapped["inliers"]) == ("b", "Bofur", 22)
    assert swapped["alternatives"] == [{"card_id": "a", "inliers": 8}] and swapped["rechecked"] == {"from": "a", "inliers": 8}
    assert [c["card_id"] for c in cards[1:]] == ["c", "c", "a"]


def test_the_sets_editor_changes_auto_extra_and_skipped_sets_at_once(settings):
    for code in ("pkm-sv01", "pkm-sv02", "pkm-sv03"):
        fake_index(settings, code, 2, 10)
    video = settings.root / "colecao.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "testsrc=size=64x64:rate=10:duration=1",
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    with TestClient(create_app(settings)) as client:
        # no formulário: o automático ligado e um set a mais (não fixa a lista)
        run = client.post("/api/runs", params={"filename": "colecao.mp4", "kind": "cadastro", "game": "pokemon",
                                               "more_sets": "pkm-sv02"}, content=video.read_bytes()).json()["id"]
        assert client.get(f"/api/runs/{run}").json()["options"]["more_sets"] == ["pkm-sv02"]
        assert client.post("/api/runs", params={"filename": "colecao.mp4", "kind": "cadastro", "game": "pokemon",
                                                "more_sets": "pkm-zzz"}, content=video.read_bytes() + b"1").status_code == 400
        con = db.connect(settings.db_path)
        with con:
            con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (run,))
            con.execute("UPDATE run_steps SET status = 'done' WHERE run_id = ?", (run,))
        edit = lambda **body: client.patch(f"/api/runs/{run}", json={"scan_sets": body})  # noqa: E731
        assert edit(auto=True, sets=[], more=["pkm-sv02", "pkm-sv03"], skip=["pkm-sv01"]).status_code == 200
        o = client.get(f"/api/runs/{run}").json()
        assert o["options"]["more_sets"] == ["pkm-sv02", "pkm-sv03"] and o["options"]["skip_sets"] == ["pkm-sv01"]
        assert o["set_hint"] == [] and o["status"] == "stale"
        # desligar o automático fixa a lista; as listas a mais e as desligadas saem das opções
        assert edit(auto=False, sets=["pkm-sv01", "pkm-sv02"], more=["pkm-sv03"], skip=[]).status_code == 200
        o = client.get(f"/api/runs/{run}").json()
        assert o["set_hint"] == ["pkm-sv01", "pkm-sv02"] and "more_sets" not in o["options"] and "skip_sets" not in o["options"]
        assert edit(auto=False, sets=[], more=[], skip=[]).status_code == 400  # sem automático, pelo menos um set
        assert edit(auto=True, sets=[], more=["pkm-zzz"], skip=[]).status_code == 400  # sem índice


def test_the_sets_step_finds_the_sets_first_and_the_scan_reuses_them_while_they_still_hold(settings, monkeypatch):
    import json
    from cardline import pipeline
    from cardline.pipeline import RunContext, run_folder
    video = settings.root / "colecao.mp4"
    video.write_bytes(b"x")
    run_id = pipeline.create_run(settings, video, kind="cadastro", game="pokemon")
    con = db.connect(settings.db_path)
    ctx = RunContext(settings, con, run_id)
    calls = {}

    def fake_find(settings_, path, progress, kind, game, hint):
        calls["hint"] = hint
        return {"auto": hint is None, "sets": ["pkm-sv01", "pkm-sv02"] if hint is None else hint,
                "weak_sets": [{"code": "pkm-sv03", "frames": 2}], "seen_cards": ["pkm-sv01-1"]}

    monkeypatch.setattr("cardline.scan.find_sets", fake_find)
    message = pipeline._sets(ctx)
    assert message == "2 sets: sv01, sv02 · 1 de leve no vídeo" and calls["hint"] is None
    assert json.loads((run_folder(settings, run_id) / "sets.json").read_text())["sets"] == ["pkm-sv01", "pkm-sv02"]
    # o scan usa o que o passo achou (sem detectar de novo), enquanto a pessoa não trocar de modo
    assert pipeline._detected_sets(ctx.dir, ctx.run)["sets"] == ["pkm-sv01", "pkm-sv02"]
    with con:
        con.execute("UPDATE runs SET set_hint = 'pkm-sv02' WHERE id = ?", (run_id,))  # escolheu a lista: a detecção antiga não vale
    assert pipeline._detected_sets(ctx.dir, ctx.run) is None
    pipeline._sets(RunContext(settings, con, run_id))  # com a lista escolhida o passo só a registra
    assert calls["hint"] == ["pkm-sv02"]
    assert pipeline._detected_sets(ctx.dir, ctx.run)["sets"] == ["pkm-sv02"]
    # o que a página mostra antes do scan: os sets do passo
    from fastapi.testclient import TestClient
    from cardline.server import create_app
    with TestClient(create_app(settings)) as client:
        detail = client.get(f"/api/runs/{run_id}").json()
        assert detail["sets"] == ["pkm-sv02"] and detail["weak_sets"] == [{"code": "pkm-sv03", "frames": 2}]


def test_the_recording_mode_of_a_video_cadastro_is_chosen_on_create_and_changed_later(settings):
    video = settings.root / "colecao.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "testsrc=size=64x64:rate=10:duration=1",
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    with TestClient(create_app(settings)) as client:
        post = lambda extra, body=b"": client.post("/api/runs", params={"filename": "colecao.mp4", "kind": "cadastro", "game": "pokemon",  # noqa: E731
                                                                      **extra}, content=video.read_bytes() + body)
        run = post({"video_mode": "pilha"}).json()["id"]
        assert client.get(f"/api/runs/{run}").json()["options"]["video_mode"] == "pilha"
        assert post({"video_mode": "voando"}, b"1").status_code == 400
        con = db.connect(settings.db_path)
        with con:
            con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (run,))
            con.execute("UPDATE run_steps SET status = 'done' WHERE run_id = ?", (run,))
        assert client.patch(f"/api/runs/{run}", json={"video_mode": "voando"}).status_code == 400
        assert client.patch(f"/api/runs/{run}", json={"video_mode": "mesa"}).status_code == 200
        o = client.get(f"/api/runs/{run}").json()
        assert o["options"]["video_mode"] == "mesa" and o["status"] == "stale" and o["resume_from"] == "scan"
        with con:
            con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (run,))
            con.execute("UPDATE run_steps SET status = 'done' WHERE run_id = ?", (run,))
        assert client.patch(f"/api/runs/{run}", json={"video_mode": ""}).status_code == 200  # volta ao automático
        assert "video_mode" not in client.get(f"/api/runs/{run}").json()["options"]
        opening = client.post("/api/runs", params={"filename": "a.mp4", "kind": "abertura", "game": "pokemon", "partners": True},
                              content=video.read_bytes() + b"2").json()["id"]
        assert client.patch(f"/api/runs/{opening}", json={"video_mode": "pilha"}).status_code == 400  # só o cadastro


def test_the_mode_the_scan_used_is_kept_and_sent_to_the_page(settings):
    import json
    from cardline import pipeline
    from cardline.pipeline import run_folder

    assert scan.recording_mode("mesa", True, False) == "mesa"  # o que a pessoa escolheu vale sempre
    assert scan.recording_mode(None, True, True) == "pilha"
    assert scan.recording_mode(None, False, True) == "mesa"
    assert scan.recording_mode(None, False, False) == "fichario"
    video = settings.root / "colecao.mp4"
    video.write_bytes(b"x")
    run_id = pipeline.create_run(settings, video, kind="cadastro", game="pokemon")
    with TestClient(create_app(settings)) as client:
        assert client.get(f"/api/runs/{run_id}").json()["video_mode_scan"] is None  # ainda sem scan
        (run_folder(settings, run_id) / "scan.json").write_text(json.dumps({"cards": [], "sets": [], "video_mode": "pilha"}))
        detail = client.get(f"/api/runs/{run_id}").json()
        assert detail["video_mode_scan"] == "pilha" and "video_mode" not in detail["options"]  # no automático, a opção segue vazia


def test_the_crop_of_a_card_comes_from_a_frame_where_it_is_whole():
    """Na mesa, a câmera passa pela carta duas vezes: na primeira, metade dela fica fora do quadro, ainda com muitos pontos
    na parte que aparece; na volta, ela está inteira. O recorte vem da volta, mesmo com menos pontos."""
    inside = [[0.2, 0.2], [0.8, 0.2], [0.8, 0.9], [0.2, 0.9]]
    half_out = [[-0.3, 0.2], [0.3, 0.2], [0.3, 0.9], [-0.3, 0.9]]
    assert scan._visible(inside) == pytest.approx(1.0) and scan._visible(half_out) == pytest.approx(0.5)
    first = {"i": 3, "matches": [{"inliers": 120, "quad": half_out}], "sharpness": 400.0, "crop": b"cortado"}
    back = {"i": 90, "matches": [{"inliers": 70, "quad": inside}], "sharpness": 300.0, "crop": b"inteiro"}
    assert scan._best_frame([first, back])["crop"] == b"inteiro"
    # inteira nos dois: vale o de antes (mais pontos e mais nítido)
    assert scan._best_frame([{**first, "matches": [{"inliers": 120, "quad": inside}]}, back])["crop"] == b"cortado"
    # o quadro sem contorno (o que o modo pilha recupera) entra pela conta de antes
    assert scan._best_frame([{"i": 1, "matches": [{"inliers": 50}], "sharpness": 100.0, "crop": b"sem"}])["crop"] == b"sem"


def test_the_photo_of_a_card_comes_from_a_frame_where_it_is_still():
    """Na pilha, a carta fica parada no topo e depois o dedo a tira: o quadro do dedo, com o contorno torto (15% da altura da
    carta abaixo), tinha mais pontos e mais "nitidez" (o tapete entra no recorte) e ganhava. A Terramorphic Expanse da #88 saía
    deslocada e com o polegar na arte, com o quadro limpo um décimo de segundo antes. Só a foto do exemplar: o reconhecimento
    continua no quadro de antes (o título e o rodapé lidos em outro quadro mudavam a lista)."""
    still = [[0.24, 0.32], [0.78, 0.32], [0.75, 0.64], [0.25, 0.63]]
    # os números da #88: parada, 12 pontos casados; no quadro do dedo, 33, e o dobro da nitidez
    frames = [{"i": 748 + k, "matches": [{"inliers": 12, "quad": still}], "sharpness": 123.0, "crop": b"parada"} for k in range(2)]
    frames.append({"i": 750, "matches": [{"inliers": 33, "quad": (np.float32(still) + [0, 0.05]).tolist()}], "sharpness": 250.0,
                   "crop": b"dedo"})
    frames.append({"i": 751, "matches": [{"inliers": 25, "quad": (np.float32(still) - [0, 0.06]).tolist()}], "sharpness": 300.0,
                   "crop": b"saindo"})
    assert scan._view_frame(frames)["crop"] == b"parada"
    assert scan._best_frame(frames)["crop"] == b"dedo"  # o quadro do reconhecimento é o de antes
    # sem vizinhos (a carta que volta depois de muito tempo), a conta é a do reconhecimento
    alone = [{**frames[0], "i": 10}, {**frames[2], "i": 300}]
    assert scan._view_frame(alone)["crop"] == b"dedo"
    # na mesa a câmera anda o tempo todo, e o que anda um pouco menos que os outros quadros não ganha por isso: aqui ela freia
    # com a carta saindo pela borda (pesando o quanto anda, e não o que anda além do normal da carta, a #91 escolhia esses)
    pan = [{"i": 20 + k, "matches": [{"inliers": 28 if k == 1 else 20, "quad": (np.float32(still) + [0.2 + x, 0]).tolist()}],
            "sharpness": 400.0, "crop": b"inteira" if k == 1 else b"outro"} for k, x in enumerate((0.0, 0.03, 0.06, 0.075))]
    assert scan._view_frame(pan)["crop"] == b"inteira"
