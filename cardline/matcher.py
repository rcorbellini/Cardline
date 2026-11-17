"""Identificação de cartas num frame: SIFT + FLANN + votação + homografia (RANSAC)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from .index import RefIndex, root_sift

FRAME_FEATURES = 4000
RATIO = 0.8  # teste de Lowe (contra o melhor vizinho de *outra* arte)
MIN_VOTES = 6
RANSAC_PX = 6.0
FLANN_INDEX = {"algorithm": 1, "trees": 4}  # kd-trees aleatórias
FLANN_SEARCH = {"checks": 64}
MIN_AREA = 0.02  # a menor carta aceita, em fração do quadro: no vídeo a carta enche boa parte dele
TREES_GB = 30.0  # o teto das árvores guardadas em disco (`set_matcher`): as usadas há mais tempo saem


@dataclass
class Match:
    card: int  # índice no RefIndex
    inliers: int
    votes: int
    H: np.ndarray  # homografia imagem oficial → frame
    quad: np.ndarray  # (4, 2) cantos da carta no frame: sup-esq, sup-dir, inf-dir, inf-esq
    points: np.ndarray | None = None  # (n, 2) os pontos do frame que casaram (os inliers da homografia)
    langs: dict[str, int] | None = None  # os inliers em cada imagem da carta (inglês, português): diz o idioma


@dataclass
class Features:
    """Os pontos de um frame, achados uma vez só: o mesmo frame pode ser casado com vários lotes de índice."""
    shape: tuple[int, int]  # (altura, largura) do frame
    pts: np.ndarray  # (n, 2)
    desc: np.ndarray  # (n, 128)


def detect(sift, gray: np.ndarray, compact: bool = False) -> Features | None:
    """Os pontos do frame. `compact` guarda os descritores em uint8, como no índice (1/4 da memória), para quem
    mantém muitos frames."""
    kps, desc = sift.detectAndCompute(gray, None)
    if desc is None or len(kps) < MIN_VOTES:
        return None
    if compact:
        desc = np.clip(np.rint(desc), 0, 255).astype(np.uint8)
    return Features(gray.shape, np.float32([k.pt for k in kps]), desc)


class Matcher:
    relative_aspect = False  # (as subclasses com outro índice não passam pelo __init__)
    min_area = MIN_AREA

    def __init__(self, ref: RefIndex, nfeatures: int = FRAME_FEATURES, relative_aspect: bool = False, pool: bool = False,
                 trees: Path | None = None, min_area: float = MIN_AREA):
        """`relative_aspect`: a proporção do objeto no quadro é comparada com a da foto de referência dele, não com a de uma
        carta. Para selados (caixas e kits largos), que não têm a proporção de carta.

        `pool`: as imagens da mesma carta (inglês e português) somam os votos. Separadas, cada uma tinha metade, e a carta fraca
        (cortada na borda do quadro, com reflexo) ficava abaixo de `MIN_VOTES` nas duas e nem era conferida: vale nos quadros
        casados com o índice leve (as cartas do álbum da #16). Mas a carta com as duas imagens fica com quase o dobro de pontos
        de referência, e onde uma carta é escolhida contra outra pelos pontos (a reconferência com o índice completo, a busca em
        outros sets) isso pesa contra a carta só em inglês: na #88, uma carta da MOM (que não estava na mesa) tomou o quadro da
        Sundown Pass, de um set sem imagens em português, e ela sumiu. Por isso só soma quem pede.

        `trees`: o arquivo das árvores do FLANN deste índice (`set_matcher`), lidas em vez de montadas, ou montadas e guardadas.

        `min_area`: a menor carta aceita, em fração do quadro. A foto da mesa com 30 ou 40 cartas tem cada uma com 1,4 a 2% dela,
        abaixo do piso do vídeo: as fotos da #186 a #192 saíam sem carta nenhuma, ou com 2 a 4, com casamentos de até 90 pontos
        descartados."""
        self.ref = ref
        self.min_area = min_area
        self.relative_aspect = relative_aspect
        self.sift = cv2.SIFT_create(nfeatures=nfeatures)
        if trees is not None:
            self.flann = _SavedTrees(ref.desc, trees)
        else:
            self.flann = cv2.FlannBasedMatcher(FLANN_INDEX, FLANN_SEARCH)
            self.flann.add([ref.desc])
            self.flann.train()
        ids = {cid: n for n, cid in enumerate(dict.fromkeys(ref.card_ids))}
        self.same_card = np.array([ids[cid] for cid in ref.card_ids], np.int64) if pool else None

    def match(self, gray: np.ndarray | Features | None, candidates: int = 4, repeats: int = 1) -> list[Match]:
        """Cartas verificadas no frame (a imagem ou os pontos dela), da mais visível (mais inliers) para a menos. `repeats`: até
        quantas cópias da mesma carta o frame pode ter (o fichário com duas iguais lado a lado): a cópia seguinte sai dos votos
        da carta que a homografia da anterior não explicou, num lugar que não cobre o dela."""
        feats = detect(self.sift, gray) if isinstance(gray, np.ndarray) else gray
        if feats is None:
            return []
        ref = self.ref
        good_q, good_t = _ratio_test(self.flann, root_sift(feats.desc), ref.groups[ref.owner])
        if len(good_t) < MIN_VOTES:
            return []
        owners = ref.owner[good_t]
        same_card = getattr(self, "same_card", None)
        cards = same_card[owners] if same_card is not None else owners  # a carta de cada voto (as imagens dela juntas)
        votes = np.bincount(cards)
        frame_pts = feats.pts
        sizes = np.asarray(ref.sizes, np.float32)
        h, w = feats.shape
        out = []
        for card in np.argsort(-votes)[:candidates]:
            if votes[card] < MIN_VOTES:
                break
            left = np.nonzero(cards == card)[0]  # os votos da carta que nenhuma cópia achada explica
            copies: list[np.ndarray] = []
            while len(left) >= MIN_VOTES and len(copies) < repeats:
                entries = owners[left]
                # os pontos de cada imagem em frações dela: as duas imagens da carta têm a arte no mesmo lugar, mas podem ter
                # tamanhos diferentes
                src, dst = ref.kp[good_t[left]] / sizes[entries], frame_pts[good_q[left]]
                H, mask = cv2.findHomography(src, dst, cv2.RANSAC, RANSAC_PX, maxIters=2000, confidence=0.995)
                if H is None:
                    break
                inlier = mask.ravel() == 1
                n_votes, left = len(left), left[~inlier]
                if copies and inlier.sum() < MIN_VOTES:
                    break
                per_entry = np.bincount(entries[inlier], minlength=len(ref.card_ids))
                entry = int(np.argmax(per_entry)) if inlier.any() else int(entries[0])  # a imagem que mais casou
                cw, ch = ref.sizes[entry]
                H = H @ np.diag([1.0 / cw, 1.0 / ch, 1.0])  # da imagem dessa entrada (em pixels) para o quadro
                corners = np.float32([[0, 0], [cw, 0], [cw, ch], [0, ch]]).reshape(-1, 1, 2)
                quad = cv2.perspectiveTransform(corners, H).reshape(4, 2)
                if not _plausible(quad, w * h, cw / ch if self.relative_aspect else None, self.min_area) or any(_covers(quad, q) for q in copies):
                    break
                copies.append(quad)
                langs: dict[str, int] = {}
                for e in np.nonzero(per_entry)[0]:
                    langs[ref.lang(int(e))] = langs.get(ref.lang(int(e)), 0) + int(per_entry[e])
                out.append(Match(entry, int(mask.sum()), int(votes[card]) if len(copies) == 1 else n_votes, H, quad, dst[inlier],
                                 langs or None))
        out.sort(key=lambda m: -m.inliers)
        return out


def _covers(a: np.ndarray, b: np.ndarray, most: float = 0.3) -> bool:
    """Dois quadriláteros que se cobrem em mais que `most` da área do menor: o mesmo lugar do quadro."""
    inter, _ = cv2.intersectConvexConvex(np.float32(a), np.float32(b))
    return inter > most * min(cv2.contourArea(np.float32(a)), cv2.contourArea(np.float32(b)))


def _plausible(quad: np.ndarray, frame_area: float, aspect: float | None = None, min_area: float = MIN_AREA) -> bool:
    """Descarta homografias degeneradas: a carta precisa ser um quadrilátero convexo e razoável. `aspect`: a proporção
    (largura/altura) da imagem de referência, quando não é a de uma carta. `min_area`: a menor carta, em fração do quadro."""
    if not cv2.isContourConvex(quad.astype(np.float32).reshape(-1, 1, 2)):
        return False
    area = cv2.contourArea(quad.astype(np.float32))
    if not min_area * frame_area < area < 1.5 * frame_area:
        return False
    sides = np.linalg.norm(quad - np.roll(quad, -1, axis=0), axis=1)
    top, right, bottom, left = sides
    low, high = (0.45, 1.1) if aspect is None else (aspect * 0.62, aspect * 1.53)  # os limites de carta, em torno de 0,72
    return 0.6 < top / bottom < 1.6 and 0.6 < left / right < 1.6 and low < (top + bottom) / (left + right) < high


def _ratio_test(flann, desc: np.ndarray, group_of: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Os 3 vizinhos de cada ponto e o teste de Lowe contra o melhor vizinho de OUTRA arte (`group_of`, por descritor do índice):
    os pontos do frame que passam e o descritor que cada um casou. A conta é a de sempre, em float64 como o Python fazia com o
    `DMatch` (a distância vem em float32)."""
    if isinstance(flann, _SavedTrees):
        idx, dist = flann.search(desc, 3)
    else:
        rows = flann.knnMatch(desc, k=3)
        idx = np.full((len(rows), 3), -1, np.int64)
        dist = np.full((len(rows), 3), np.inf, np.float32)
        for q, nbrs in enumerate(rows):
            for j, n in enumerate(nbrs):
                idx[q, j], dist[q, j] = n.trainIdx, n.distance
    has = idx[:, 0] >= 0
    grp = np.where(idx >= 0, group_of[np.maximum(idx, 0)], -1)
    other = (grp[:, 1:] != grp[:, :1]) & (idx[:, 1:] >= 0)  # vizinhos de outra arte
    first = np.argmax(other, axis=1)
    found = other.any(axis=1)
    d = dist.astype(np.float64)
    d_other = d[np.arange(len(d)), 1 + first]
    keep = has & (~found | (d[:, 0] < RATIO * d_other))
    q = np.nonzero(keep)[0]
    return q, idx[q, 0]


class _SavedTrees:
    """As árvores do FLANN de um índice lidas do disco, ou montadas (do gerador do OpenCV de agora) e guardadas. As mesmas árvores
    dão os mesmos vizinhos, com as mesmas distâncias, que o `FlannBasedMatcher` montado da mesma semente: ler as de um set grande
    leva ~0,5 s, montar, ~5 s (medido em 24/10)."""

    def __init__(self, desc: np.ndarray, path: Path):
        self.desc = desc  # o FLANN guarda só o ponteiro para os dados: eles ficam vivos aqui
        self.index = cv2.flann_Index()
        try:
            if not self.index.load(desc, str(path)):
                raise OSError(path)
            os.utime(path)  # o mais recente fica por último na fila do teto
        except (OSError, cv2.error):
            self.index = cv2.flann_Index(desc, FLANN_INDEX)
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(f".{path.name}.{os.getpid()}")
            self.index.save(str(tmp))
            os.replace(tmp, path)  # outro processo pode estar montando o mesmo set: o arquivo aparece inteiro
            _trim(path.parent, TREES_GB)

    def search(self, query: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray]:
        idx, dist = self.index.knnSearch(query, k, params=FLANN_SEARCH)
        return idx.astype(np.int64), np.sqrt(dist)  # o FLANN dá a distância ao quadrado; o FlannBasedMatcher, a raiz


def _trim(folder: Path, gb: float) -> None:
    files = sorted((p for p in folder.glob("*.flann")), key=lambda p: p.stat().st_mtime)
    total = sum(p.stat().st_size for p in files)
    while files and total > gb * 2**30:
        old = files.pop(0)
        total -= old.stat().st_size
        old.unlink(missing_ok=True)


def set_matcher(settings, code: str, per_card: int | None = None, nfeatures: int = FRAME_FEATURES) -> Matcher:
    """O índice de um set (`per_card` pontos por carta, ou todos) com as árvores do FLANN da semente 0: as mesmas a cada vez, então
    guardadas em disco (`data/cache/flann`) e lidas nas próximas. O arquivo muda com o índice do set (um sync que o refaz) e com o
    OpenCV. Quem monta da semente 0 não depende do gerador de antes; o gerador de depois fica diferente (ler não sorteia), então só
    serve onde a próxima montagem também semeia."""
    from .index import index_path, load_index

    cv2.setRNGSeed(0)
    ref = load_index(settings, [code], per_card=per_card)  # sem o índice, o SystemExit de sempre
    stat = index_path(settings, code).stat()
    name = f"{code}-{per_card or 'todos'}-{stat.st_size}-{stat.st_mtime_ns}-cv{cv2.__version__}.flann"
    return Matcher(ref, nfeatures=nfeatures, trees=settings.cache_dir / "flann" / name)
