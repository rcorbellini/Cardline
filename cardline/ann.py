"""Busca aproximada (HNSW, FAISS) no índice leve de todos os sets de um jogo, de uma vez.

O FLANN em lotes (`scan.light_batches`) só acha o vizinho verdadeiro em ~29% dos casos e custa 6 s por frame com os 116
sets de Magic; o HNSW acha ~96% e custa 0,4 s, sem carregar lote nenhum. O índice vive em `data/cache/hnsw/<jogo>.faiss`
(descritores em 8 bits e o grafo) e `<jogo>.npz` (as entradas: carta, set, pontos, grupos de arte), e só vale enquanto os
índices dos sets não mudarem (`signature`): depois de um `cardline sync`, reconstrua com `cardline hnsw --game <jogo>`.
Sem o índice, ou velho, ou sem o `faiss`, a detecção usa o FLANN em lotes como sempre.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from .config import Settings
from .index import RefIndex, all_art_groups, index_path, indexed_sets, load_index
from .matcher import RATIO, Matcher

M = 32  # vizinhos por nó do grafo
TRAIN_SAMPLE = 300_000  # descritores para treinar o quantizador de 8 bits


def paths(settings: Settings, game: str) -> tuple[Path, Path]:
    folder = settings.cache_dir / "hnsw"
    return folder / f"{game}.faiss", folder / f"{game}.npz"


def signature(settings: Settings, codes: list[str]) -> str:
    """Muda quando um set entra, sai ou tem o índice refeito."""
    parts = []
    for code in codes:
        st = index_path(settings, code).stat()
        parts.append(f"{code}:{st.st_size}:{st.st_mtime_ns}")
    return hashlib.sha1("|".join(parts).encode()).hexdigest()


def build(settings: Settings, game: str, log=print) -> Path:
    """Constrói o índice HNSW do jogo (Magic: ~4 min, pico de ~8 GB de memória). Rode com a fila vazia."""
    import faiss

    from .scan import LIGHT_PER_CARD, light_batches

    codes = indexed_sets(settings, game)
    if not codes:
        raise SystemExit(f"Nenhum set de {game} indexado: rode `cardline sync` antes.")
    batches = light_batches(settings, codes)
    groups, sizes = all_art_groups(settings, codes)
    index = faiss.index_factory(128, f"HNSW{M},SQ8")
    rng = np.random.default_rng(0)
    first, trained = 0, False
    meta: dict[str, list] = {k: [] for k in ("ids", "sets", "langs", "kp", "owner", "sizes", "groups")}
    base = 0
    for n, batch in enumerate(batches, 1):
        last = first + sum(sizes[codes.index(c)] for c in batch)
        ref = load_index(settings, batch, per_card=LIGHT_PER_CARD, groups=groups[first:last])
        first = last
        if not trained:
            index.train(ref.desc[rng.choice(len(ref.desc), min(TRAIN_SAMPLE, len(ref.desc)), replace=False)])
            trained = True
        index.add(ref.desc)
        meta["ids"] += ref.card_ids
        meta["sets"] += ref.card_sets
        meta["langs"] += ref.langs
        meta["kp"].append(ref.kp)
        meta["owner"].append(ref.owner + base)
        meta["sizes"].append(ref.sizes)
        meta["groups"].append(ref.groups)
        base += len(ref.card_ids)
        log(f"  lote {n}/{len(batches)}: {index.ntotal / 1e6:.1f} milhões de descritores")
    faiss_path, meta_path = paths(settings, game)
    faiss_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_faiss, tmp_meta = faiss_path.with_name(faiss_path.name + ".part"), meta_path.with_name(meta_path.name + ".part.npz")
    faiss.write_index(index, str(tmp_faiss))
    np.savez(tmp_meta, signature=signature(settings, codes), codes=np.array(codes), ids=np.array(meta["ids"]),
             sets=np.array(meta["sets"]), langs=np.array(meta["langs"]), kp=np.concatenate(meta["kp"]),
             owner=np.concatenate(meta["owner"]), sizes=np.concatenate(meta["sizes"]), groups=np.concatenate(meta["groups"]))
    tmp_meta.replace(meta_path)  # o índice só vale com as entradas ao lado: o .npz entra por último
    tmp_faiss.replace(faiss_path)
    return faiss_path


@dataclass
class Engine:
    index: object
    ref: RefIndex  # só as entradas (sem os descritores)
    batch_of: np.ndarray  # o lote do FLANN a que cada entrada pertenceria (`scan.light_batches`)


def is_fresh(settings: Settings, game: str) -> bool:
    """O índice HNSW do jogo existe e está em dia com os sets indexados (só lê a assinatura, não o índice)."""
    faiss_path, meta_path = paths(settings, game)
    codes = indexed_sets(settings, game)
    if not (faiss_path.exists() and meta_path.exists() and codes):
        return False
    with np.load(meta_path) as z:
        return str(z["signature"]) == signature(settings, codes)


_CACHE: dict[tuple[str, str], Engine] = {}


def release() -> None:
    """Solta o índice HNSW (o mapa do arquivo, ~11 GB em Magic com 306 sets). O scan escolhe quantos processos usar e quantos
    pontos por carta pela memória livre: com o índice ainda aberto depois da detecção dos sets, ele via menos memória."""
    import gc

    _CACHE.clear()
    gc.collect()


def open_engine(settings: Settings, game: str, codes: list[str]) -> Engine | None:
    """O índice HNSW do jogo, se existe e está em dia com os sets indexados; senão None (usa o FLANN em lotes)."""
    faiss_path, meta_path = paths(settings, game)
    if not (faiss_path.exists() and meta_path.exists()):
        return None
    try:
        import faiss
    except ImportError:
        return None
    key = (str(faiss_path), signature(settings, codes))
    if key in _CACHE:
        _CACHE[key].index.hnsw.efSearch = settings.hnsw_ef
        return _CACHE[key]
    with np.load(meta_path) as z:
        if str(z["signature"]) != key[1]:
            return None
        ref = RefIndex(card_ids=z["ids"].tolist(), card_sets=z["sets"].tolist(), kp=z["kp"], desc=None, owner=z["owner"],
                       offsets=None, sizes=z["sizes"], groups=z["groups"], langs=z["langs"].tolist())
    # mapeado do disco, não copiado: as páginas ficam no cache de arquivos, que o kernel devolve quando falta memória. Lido
    # inteiro para a RAM, eram ~10 GB de memória do processo em Magic, e junto com a conferência do PLST (~8 GB) o OOM
    # killer matava a pipeline (#88). A busca dá os mesmos vizinhos e leva o mesmo tempo com as páginas no cache.
    index = faiss.read_index(str(faiss_path), getattr(faiss, "IO_FLAG_MMAP_IFC", 0))
    index.hnsw.efSearch = settings.hnsw_ef
    _CACHE.clear()  # um jogo de cada vez na memória
    from .scan import light_batches

    to_batch = {code: b for b, batch in enumerate(light_batches(settings, codes)) for code in batch}
    _CACHE[key] = Engine(index, ref, np.array([to_batch[c] for c in ref.card_sets], np.int32))
    return _CACHE[key]


def votes(engine: Engine, desc: np.ndarray, k: int = 16) -> tuple[dict[str, int], dict[str, int]]:
    """Os votos de um recorte em todos os sets do jogo: cada ponto vota no set e na carta do vizinho mais próximo, se passa no
    teste de razão contra o melhor vizinho de outra arte (o do `Matcher`). `desc`: os descritores do recorte, já em RootSIFT.
    Devolve os votos por set e por carta. Medido nas cartas de outros sets (6 pilhas): das 19 cartas que só aquela etapa achou,
    17 tinham o set delas (ou um set com a mesma arte) entre os 3 mais votados, com 5 votos ou mais."""
    dist, ids = engine.index.search(np.ascontiguousarray(desc, dtype=np.float32), k)
    dist = np.sqrt(np.maximum(dist, 0))
    owner = engine.ref.owner[np.maximum(ids, 0)]
    art = np.asarray(engine.ref.groups)[owner]
    other = (art != art[:, :1]) & (ids >= 0)
    other[:, 0] = False
    first = np.argmax(other, axis=1)  # o melhor vizinho de outra arte (sem nenhum entre os k, o ponto vota)
    beaten = other.any(axis=1) & (dist[:, 0] >= RATIO * dist[np.arange(len(ids)), first])
    by_set: dict[str, int] = {}
    by_card: dict[str, int] = {}
    entries, counts = np.unique(owner[(ids[:, 0] >= 0) & ~beaten, 0], return_counts=True)
    for e, n in zip(entries.tolist(), counts.tolist()):
        code, cid = engine.ref.card_sets[e], engine.ref.card_ids[e]
        by_set[code] = by_set.get(code, 0) + n
        by_card[cid] = by_card.get(cid, 0) + n
    return by_set, by_card


class _Match:  # o que o Matcher lê de um DMatch do OpenCV
    __slots__ = ("distance", "trainIdx", "queryIdx")


class _Search:
    """No lugar do `cv2.FlannBasedMatcher`: o mesmo `knnMatch`, com a distância L2 (não ao quadrado) como o OpenCV dá.

    O teste de razão do `Matcher` compara o melhor vizinho com o melhor de *outra arte*. No FLANN em lotes, essa
    comparação só via os descritores do lote do melhor; num índice com todos os sets há mais descritores parecidos, o
    teste ficava bem mais duro e cartas fracas deixavam de passar (no replay, sets que o FLANN achava sumiam). Para dar o
    mesmo resultado, só contam os vizinhos do mesmo lote do melhor (`K` vizinhos buscados, filtrados)."""

    K = 16

    def __init__(self, engine: Engine):
        self.index, self.owner, self.batch_of = engine.index, engine.ref.owner, engine.batch_of

    def knnMatch(self, desc: np.ndarray, k: int = 3) -> list[list[_Match]]:
        dist, ids = self.index.search(np.ascontiguousarray(desc, dtype=np.float32), self.K)
        dist = np.sqrt(np.maximum(dist, 0))
        batch = np.where(ids >= 0, self.batch_of[self.owner[np.maximum(ids, 0)]], -1)
        same = (ids >= 0) & (batch == batch[:, :1])
        order = np.argsort(~same, axis=1, kind="stable")[:, :k]  # os vizinhos do lote do melhor, na ordem
        ids, dist, same = (np.take_along_axis(a, order, axis=1) for a in (ids, dist, same))
        ids, dist, same = ids.tolist(), dist.tolist(), same.tolist()
        out = []
        for q in range(len(ids)):
            row = []
            for j in range(k):
                if not same[q][j]:
                    continue
                m = _Match()
                m.distance, m.trainIdx, m.queryIdx = dist[q][j], ids[q][j], q
                row.append(m)
            out.append(row)
        return out


class AnnMatcher(Matcher):
    """O `Matcher` com a busca no índice HNSW (o teste de razão e a homografia são os mesmos)."""

    def __init__(self, engine: Engine, nfeatures: int):
        self.ref = engine.ref
        self.sift = cv2.SIFT_create(nfeatures=nfeatures)
        self.flann = _Search(engine)
