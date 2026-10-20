"""Identificação de cartas num frame: SIFT + FLANN + votação + homografia (RANSAC)."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from .index import RefIndex, root_sift

FRAME_FEATURES = 4000
RATIO = 0.8  # teste de Lowe (contra o melhor vizinho de *outra* arte)
MIN_VOTES = 6
RANSAC_PX = 6.0


@dataclass
class Match:
    card: int  # índice no RefIndex
    inliers: int
    votes: int
    H: np.ndarray  # homografia imagem oficial → frame
    quad: np.ndarray  # (4, 2) cantos da carta no frame: sup-esq, sup-dir, inf-dir, inf-esq
    points: np.ndarray | None = None  # (n, 2) os pontos do frame que casaram (os inliers da homografia)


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

    def __init__(self, ref: RefIndex, nfeatures: int = FRAME_FEATURES, relative_aspect: bool = False):
        """`relative_aspect`: a proporção do objeto no quadro é comparada com a da foto de referência dele, não com a de uma
        carta. Para selados (caixas e kits largos), que não têm a proporção de carta."""
        self.ref = ref
        self.relative_aspect = relative_aspect
        self.sift = cv2.SIFT_create(nfeatures=nfeatures)
        self.flann = cv2.FlannBasedMatcher({"algorithm": 1, "trees": 4}, {"checks": 64})
        self.flann.add([ref.desc])
        self.flann.train()

    def match(self, gray: np.ndarray | Features | None, candidates: int = 4) -> list[Match]:
        """Cartas verificadas no frame (a imagem ou os pontos dela), da mais visível (mais inliers) para a menos."""
        feats = detect(self.sift, gray) if isinstance(gray, np.ndarray) else gray
        if feats is None:
            return []
        ref = self.ref
        good_q, good_t = [], []
        for nbrs in self.flann.knnMatch(root_sift(feats.desc), k=3):
            if not nbrs:
                continue
            best = nbrs[0]
            group = ref.groups[ref.owner[best.trainIdx]]
            other = next((n for n in nbrs[1:] if ref.groups[ref.owner[n.trainIdx]] != group), None)
            if other is None or best.distance < RATIO * other.distance:
                good_q.append(best.queryIdx)
                good_t.append(best.trainIdx)
        if len(good_t) < MIN_VOTES:
            return []
        good_q, good_t = np.array(good_q), np.array(good_t)
        owners = ref.owner[good_t]
        votes = np.bincount(owners, minlength=len(ref.card_ids))
        frame_pts = feats.pts
        h, w = feats.shape
        out = []
        for card in np.argsort(-votes)[:candidates]:
            if votes[card] < MIN_VOTES:
                break
            sel = owners == card
            src, dst = ref.kp[good_t[sel]], frame_pts[good_q[sel]]
            H, mask = cv2.findHomography(src, dst, cv2.RANSAC, RANSAC_PX, maxIters=2000, confidence=0.995)
            if H is None:
                continue
            cw, ch = ref.sizes[card]
            corners = np.float32([[0, 0], [cw, 0], [cw, ch], [0, ch]]).reshape(-1, 1, 2)
            quad = cv2.perspectiveTransform(corners, H).reshape(4, 2)
            if not _plausible(quad, w * h, cw / ch if self.relative_aspect else None):
                continue
            out.append(Match(int(card), int(mask.sum()), int(votes[card]), H, quad, dst[mask.ravel() == 1]))
        out.sort(key=lambda m: -m.inliers)
        return out


def _plausible(quad: np.ndarray, frame_area: float, aspect: float | None = None) -> bool:
    """Descarta homografias degeneradas: a carta precisa ser um quadrilátero convexo e razoável. `aspect`: a proporção
    (largura/altura) da imagem de referência, quando não é a de uma carta."""
    if not cv2.isContourConvex(quad.astype(np.float32).reshape(-1, 1, 2)):
        return False
    area = cv2.contourArea(quad.astype(np.float32))
    if not 0.02 * frame_area < area < 1.5 * frame_area:
        return False
    sides = np.linalg.norm(quad - np.roll(quad, -1, axis=0), axis=1)
    top, right, bottom, left = sides
    low, high = (0.45, 1.1) if aspect is None else (aspect * 0.62, aspect * 1.53)  # os limites de carta, em torno de 0,72
    return 0.6 < top / bottom < 1.6 and 0.6 < left / right < 1.6 and low < (top + bottom) / (left + right) < high
