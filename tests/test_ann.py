import cv2
import numpy as np
import pytest
from PIL import Image

pytest.importorskip("faiss")

from cardline import ann, scan  # noqa: E402
from cardline.config import Settings  # noqa: E402
from cardline.index import build_set_index, image_path, index_path  # noqa: E402
from cardline.video import VideoInfo  # noqa: E402


@pytest.fixture
def world(tmp_path):
    """Três sets de Lorcana com uma carta de textura aleatória cada (o Lorcana basta para o teste)."""
    settings = Settings(root=tmp_path, matcher_engine="hnsw")
    rng = np.random.default_rng(7)
    arts = {}
    for code in ("1", "2", "3"):
        path = image_path(settings, code, f"{code}-a")
        path.parent.mkdir(parents=True, exist_ok=True)
        arts[code] = cv2.GaussianBlur(rng.integers(0, 256, (700, 500, 3), dtype=np.uint8), (0, 0), 2)
        Image.fromarray(arts[code]).save(path, "PNG")
        build_set_index(settings, code, [f"{code}-a"])
    return settings, arts


def test_the_hnsw_index_gives_the_same_sets_as_the_batches(world, monkeypatch):
    settings, arts = world
    monkeypatch.setattr(scan, "read_frames", lambda info, side, fps=None: iter([arts["2"]] * 6))
    info = VideoInfo(settings.root / "v.mp4", 500, 700, 3.0, 2.0, None, None, False)
    progress = lambda frac, msg: None  # noqa: E731
    loads = []
    real_load = scan.load_index
    monkeypatch.setattr(scan, "load_index", lambda s, codes, **kw: loads.append(codes) or real_load(s, codes, **kw))
    flann = scan.detect_sets(Settings(root=settings.root), info, progress, game="lorcana")
    assert flann == ["2"] and loads  # sem o índice HNSW, os lotes de sempre
    loads.clear()
    assert ann.open_engine(settings, "lorcana", ["1", "2", "3"]) is None  # ainda não foi construído
    assert scan.detect_sets(settings, info, progress, game="lorcana") == ["2"] and loads  # cai nos lotes
    path = ann.build(settings, "lorcana", log=lambda *_: None)
    assert path.exists() and ann.paths(settings, "lorcana")[1].exists()
    loads.clear()
    assert scan.detect_sets(settings, info, progress, game="lorcana") == ["2"]  # e agora pelo HNSW
    assert loads == []  # nenhum lote carregado
    assert scan.detect_sets(settings, info, progress, game="lorcana", every=True) == ["2"]  # o cadastro também


def test_the_detection_in_threads_finds_what_one_frame_at_a_time_finds(world, monkeypatch):
    """Os pontos de cada frame e a busca (no índice HNSW ou nos lotes do FLANN) em threads (`detect_sets`): os sets, os de leve e
    as cartas vistas são os de um frame por vez, na ordem dos frames."""
    settings, arts = world
    blank = np.full_like(arts["1"], 128)
    frames = [arts["2"], blank, arts["1"], arts["2"], arts["3"], arts["2"], blank, arts["1"], arts["2"], arts["2"]]
    monkeypatch.setattr(scan, "read_frames", lambda info, side, fps=None: iter(frames))
    monkeypatch.setattr(scan, "read_frame_at", lambda info, t, side: frames[int(round(t * scan.GRID_DETECT_FPS))])
    monkeypatch.setattr(scan, "LIGHT_BUDGET", 1)  # sem o HNSW, um set por lote do FLANN
    info = VideoInfo(settings.root / "v.mp4", 500, 700, 5.0, 2.0, None, None, False)

    def detect(threads: int):
        monkeypatch.setattr(scan, "DETECT_THREADS", threads)
        monkeypatch.setattr(scan.os, "cpu_count", lambda: 16)
        weak, seen = [], set()
        sets = scan.detect_sets(settings, info, lambda frac, msg: None, game="lorcana", every=True, weak=weak, seen_cards=seen)
        return sets, weak, sorted(seen)

    batches = detect(1)
    assert detect(4) == batches and batches[0] == ["1", "2", "3"]  # o FLANN em lotes
    ann.build(settings, "lorcana", log=lambda *_: None)
    hnsw = detect(1)
    assert detect(4) == hnsw and hnsw[0] == ["1", "2", "3"]  # e o HNSW


def test_a_set_that_changed_makes_the_hnsw_index_stale_and_the_batches_take_over(world):
    settings, arts = world
    ann.build(settings, "lorcana", log=lambda *_: None)
    assert ann.open_engine(settings, "lorcana", ["1", "2", "3"]) is not None and ann.is_fresh(settings, "lorcana")
    assert not ann.is_fresh(settings, "magic")  # sem índice construído
    build_set_index(settings, "3", ["3-a"])  # o set 3 foi indexado de novo
    ann._CACHE.clear()
    assert not ann.is_fresh(settings, "lorcana")
    assert ann.open_engine(settings, "lorcana", ["1", "2", "3"]) is None
    assert index_path(settings, "3").exists()


def test_a_photo_searched_in_parallel_gives_the_same_sets_as_one_by_one(world):
    settings, arts = world
    import dataclasses
    par = dataclasses.replace(settings, parallel_photo_sets=True, workers=2)
    progress = lambda frac, msg: None  # noqa: E731
    assert scan.photo_sets(par, arts["2"], progress, "lorcana") == scan.photo_sets(settings, arts["2"], progress, "lorcana") == ["2"]
    noise = np.random.default_rng(99).integers(0, 256, (700, 500, 3), dtype=np.uint8)  # nada conhecido
    with pytest.raises(RuntimeError, match="Nenhuma carta reconhecida"):
        scan.photo_sets(par, noise, progress, "lorcana")


def test_the_shared_index_scan_gives_the_same_records_as_one_index_per_process(world):
    """Os mesmos frames, o `_analyze` de cada processo (um índice por processo) e o `shared_records` (um índice só, busca em
    threads) têm de dar o mesmo resultado, frame a frame."""
    settings, arts = world
    frames = [arts["2"], arts["1"], np.roll(arts["2"], 3, axis=1), arts["3"], arts["2"], arts["1"]]
    scan._init_worker(str(settings.root), ["1", "2", "3"], None, False)
    base = [scan._analyze((i, f)) for i, f in enumerate(frames)]
    matcher = scan._worker["matcher"]
    got = scan.shared_records(iter(frames), matcher, False, 2, lambda n: None)
    assert [r["i"] for r in got] == list(range(len(frames)))
    key = lambda rec: [(m["card"], m["inliers"], m["quad"]) for m in rec["matches"]]  # noqa: E731
    assert [key(r) for r in got] == [key(r) for r in base]
    assert [("crop" in r) for r in got] == [("crop" in r) for r in base]
    assert any(r["matches"] for r in got)  # o teste não é vazio

def test_the_hnsw_index_leaves_the_memory_when_the_detection_is_over(world):
    settings, _ = world
    ann.build(settings, "lorcana", log=lambda *_: None)
    assert ann.open_engine(settings, "lorcana", ["1", "2", "3"]) is not None and ann._CACHE
    ann.release()
    assert not ann._CACHE  # o scan, depois da detecção, conta com essa memória


def test_cards_seen_in_the_video_keep_all_their_keypoints_and_the_rest_is_capped(world):
    from cardline.index import load_index

    settings, _ = world
    capped = load_index(settings, ["1", "2", "3"], per_card=10)
    kept = load_index(settings, ["1", "2", "3"], per_card=10, full=frozenset({"2-a"}))
    count = lambda ref: dict(zip(ref.card_ids, np.bincount(ref.owner, minlength=len(ref.card_ids)).tolist()))  # noqa: E731
    assert set(count(capped).values()) == {10}
    assert count(kept)["1-a"] == count(kept)["3-a"] == 10 and count(kept)["2-a"] > 10  # só a carta vista fica inteira
    # e o plano da memória conta os pontos a mais dela
    few = scan.plan_workers(settings, ["1", "2", "3"], available=64 << 30, shared=True)
    assert few[0] is None  # com folga, o índice todo cabe


def test_the_hnsw_index_is_mapped_from_disk_not_copied_into_memory(world, monkeypatch):
    """Lido inteiro, o índice de Magic eram ~10 GB do processo, e com a conferência do PLST o OOM killer matava a pipeline."""
    import faiss

    settings, _ = world
    ann.build(settings, "lorcana", log=lambda *_: None)
    flags = []
    real = faiss.read_index
    monkeypatch.setattr(faiss, "read_index", lambda path, *a: flags.append(a) or real(path, *a))
    ann._CACHE.clear()
    assert ann.open_engine(settings, "lorcana", ["1", "2", "3"]) is not None
    assert flags == [(faiss.IO_FLAG_MMAP_IFC,)]


def test_the_set_check_runs_without_the_hnsw_index_open(world, monkeypatch):
    """A conferência carrega o índice inteiro de cada set candidato (o PLST passa de 8 GB): o HNSW já tem de ter saído."""
    settings, arts = world
    ann.build(settings, "lorcana", log=lambda *_: None)
    monkeypatch.setattr(scan, "read_frames", lambda info, side, fps=None: iter([arts["2"]] * 6))
    open_during_check = []
    real = scan._confirm_sets
    monkeypatch.setattr(scan, "_confirm_sets", lambda *a, **kw: open_during_check.append(bool(ann._CACHE)) or real(*a, **kw))
    info = VideoInfo(settings.root / "v.mp4", 500, 700, 3.0, 2.0, None, None, False)
    assert scan.detect_sets(settings, info, lambda frac, msg: None, game="lorcana", every=True) == ["2"]
    assert open_during_check == [False]


def test_the_points_of_a_crop_vote_for_the_set_and_the_card_of_its_art(world):
    """`ann.votes`: o voto de cada ponto vai para o set e a carta do vizinho mais próximo (o que as cartas de outros sets usam para
    escolher onde procurar cada quadro)."""
    settings, arts = world
    ann.build(settings, "lorcana", log=lambda *_: None)
    engine = ann.open_engine(settings, "lorcana", ["1", "2", "3"])
    feats = scan.detect(cv2.SIFT_create(nfeatures=2000), cv2.cvtColor(arts["2"], cv2.COLOR_RGB2GRAY))
    by_set, by_card = ann.votes(engine, scan.root_sift(feats.desc))
    assert set(by_set) == {"2"} and by_set["2"] >= scan.HNSW_VOTES  # os outros sets, de outra arte, não levam voto
    assert by_card == {"2-a": by_set["2"]}
