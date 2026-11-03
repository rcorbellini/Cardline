"""A filmagem base do vídeo realista (um modelo): um vídeo de verdade de uma pilha de cartas (a mão tirando uma por uma,
como nos Reels de deck), gravado num cadastro em pilha, onde as cartas da lista entram no lugar das cartas filmadas. A
mão, o movimento, a luz, a câmera e o som são os da filmagem; só a frente das cartas muda. O administrador marca o
cadastro como modelo (`bases`); um modelo "só para mim" (a filmagem de outra pessoa) não aparece para as outras contas.

Preparar a base (`analyze`, uma vez por filmagem, guardado em `<pasta da pipeline>/base/`):

- **O recorte.** O quadro em pé (1080×1920) sai da parte do vídeo que pode aparecer (`options.base_crop`: sem os botões
  de uma gravação de tela) e centrado na pilha.
- **A pose de cada carta, quadro a quadro.** O rastro do cadastro (`track.json`, 10 vezes por segundo, com os pontos SIFT
  de cada carta) dá as âncoras. Com a carta parada em cima da pilha, o fluxo óptico (KLT) segue os pontos dela de um
  quadro para o outro e as âncoras corrigem a deriva. Na troca, a carta que sai e a que chega são alinhadas pela textura
  delas mesmas (ECC). A carta sem pontos (a energia básica) é achada pela imagem oficial, e a de cabeça para baixo fica
  de pé. O quadro em que a carta parada deixa de bater com a oficial (o polegar levantando) já é a troca.
- **A luz em cima de cada carta**, comparada com a imagem oficial (no idioma da carta filmada): o claro e o escuro de cada
  pedaço (uma grade 6×8) e a cor da luz, que a carta nova recebe.
- **A placa limpa de cada carta** (`clean_plate`): a carta filmada sem o dedo, montada dos quadros em que ela está
  parada. O dedo é o que difere dela.
- **A zona do dedo** (`finger_zone`): por quais trechos da borda o dedo entra nesta filmagem.
- **O que fica de fora**: as cartas com um título gravado por cima (`title_over`), e a nota de cada troca
  (`score_cycles`: o recorte do dedo sai limpo?), para o roteiro usar as melhores.

Trocar (`Base.compose`, a cada quadro do vídeo): a carta nova, com a luz da filmagem, entra no contorno da carta filmada
(com o borrão do movimento quando ela voa), a de baixo antes da de cima, e por cima de tudo fica o dedo de verdade
(`Base.finger`), sólido, tirado do próprio quadro. Entre uma carta e outra, um puxão rápido (`whip`).
"""

from __future__ import annotations

import json
import math
import shutil
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from .collection import load_scan
from .config import Settings

VERSION = 5  # 2: as cartas de pé; 3: a luz sem o dedo e a imagem no idioma; 4: as placas limpas; 5: a nota das trocas
SIZE = (1080, 1920)  # o quadro do vídeo (em pé)
FPS = 30
CARD = (630, 880)  # o espaço da carta (63:88), onde ficam a luz e a frente nova
GRID = (6, 8)  # a grade da luz (colunas, linhas)
TRACK_SCALE = 0.5  # o rastreio quadro a quadro roda na metade da resolução
ECC_SCALE = 0.25
TEX = (158, 220)  # a textura da carta para o ECC (na escala do ECC)
MIN_ANCHOR = 15  # pontos SIFT para uma leitura do rastro valer como âncora
SHUTTER = 0.5  # quanto do movimento entre dois quadros vira borrão (o obturador meio aberto)
WHIP = 4  # os quadros do chicote entre duas cartas; o borrão mais longo que isso encolhe (os quadros do meio saem)
FOLDER = "base"


@dataclass
class Geometry:
    """Como a filmagem vira o quadro do vídeo: a escala (o lado menor lido) e o recorte em pé (x0, y0)."""

    short: int
    x0: int
    y0: int
    scaled: tuple[int, int]

    def to_frame(self, quad_norm) -> np.ndarray:
        sw, sh = self.scaled
        return (np.float32(quad_norm) * np.float32([sw, sh]) - np.float32([self.x0, self.y0])).astype(np.float32)

    def crop(self, frame: np.ndarray) -> np.ndarray:
        W, H = SIZE
        return frame[self.y0:self.y0 + H, self.x0:self.x0 + W]


def geometry(width: int, height: int, center: tuple[float, float], box=None) -> Geometry:
    """A escala que cobre o quadro em pé (1080×1920) e o recorte centrado na pilha (`center`, em fração do vídeo). `box`
    (x0, y0, x1, y1, em fração do vídeo) é a parte que pode aparecer: a gravação de tela de um Reel tem os botões, o nome
    de quem postou e a legenda do Instagram em volta, e eles ficam de fora."""
    W, H = SIZE
    bx0, by0, bx1, by1 = box or (0.0, 0.0, 1.0, 1.0)
    s = max(W / ((bx1 - bx0) * width), H / ((by1 - by0) * height))
    short = round(min(width, height) * s)
    k = short / min(width, height)
    sw, sh = round(width * k / 2) * 2, round(height * k / 2) * 2  # como o `VideoInfo.scaled` lê
    x0 = int(np.clip(center[0] * sw - W / 2, bx0 * sw, max(bx0 * sw, bx1 * sw - W)))
    y0 = int(np.clip(center[1] * sh - H / 2, by0 * sh, max(by0 * sh, by1 * sh - H)))
    return Geometry(short, min(x0, sw - W), min(y0, sh - H), (sw, sh))


# --- o rastreio -----------------------------------------------------------------------------------

LK = dict(winSize=(21, 21), maxLevel=4, criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))


def _inside(shape: tuple[int, int], quad: np.ndarray, shrink: float = 0.1) -> np.ndarray:
    c = quad.mean(0)
    m = np.zeros(shape, np.uint8)
    cv2.fillConvexPoly(m, (c + (quad - c) * (1 - shrink)).astype(np.int32), 255)
    return m


def _klt(a: np.ndarray, b: np.ndarray, quad: np.ndarray, pts):
    """A pose em `b` a partir da pose em `a` (quad na escala do rastreio), pelos pontos de dentro da carta. None: perdeu."""
    if pts is None or len(pts) < 12:
        pts = cv2.goodFeaturesToTrack(a, 300, 0.01, 5, mask=_inside(a.shape, quad))
        if pts is None or len(pts) < 12:
            return None
    nxt, st, _ = cv2.calcOpticalFlowPyrLK(a, b, pts, None, **LK)
    back, st2, _ = cv2.calcOpticalFlowPyrLK(b, a, nxt, None, **LK)
    good = (st.ravel() == 1) & (st2.ravel() == 1) & (np.linalg.norm(back - pts, axis=2).ravel() < 0.6)
    if good.sum() < 12:
        return None
    Hm, inl = cv2.findHomography(pts[good], nxt[good], cv2.RANSAC, 1.0)
    if Hm is None or inl.sum() < 12:
        return None
    q = cv2.perspectiveTransform(quad.reshape(-1, 1, 2), Hm).reshape(4, 2).astype(np.float32)
    keep = nxt[good][inl.ravel() == 1].reshape(-1, 1, 2)
    if len(keep) < 100:
        extra = cv2.goodFeaturesToTrack(b, 300, 0.01, 5, mask=_inside(b.shape, q))
        if extra is not None:
            keep = np.concatenate([keep, extra]).astype(np.float32)
    return q, keep


def _plausible(quad: np.ndarray, area: float) -> bool:
    """Um contorno de carta possível: convexo e com uma área parecida com a da carta parada."""
    if not cv2.isContourConvex(quad.astype(np.float32).reshape(-1, 1, 2)):
        return False
    a = cv2.contourArea(quad.astype(np.float32))
    return 0.6 * area < a < 1.6 * area


def _ecc(tex: np.ndarray, img: np.ndarray, guess: np.ndarray) -> tuple[np.ndarray | None, float]:
    """Alinha a textura da carta à imagem (os dois na escala do ECC), a partir do contorno `guess`. (quad, correlação)."""
    tw, th = TEX
    rect = np.float32([[0, 0], [tw, 0], [tw, th], [0, th]])
    Hm = cv2.getPerspectiveTransform(rect, guess.astype(np.float32)).astype(np.float32)
    try:
        cc, Hm = cv2.findTransformECC(tex, img, Hm, cv2.MOTION_HOMOGRAPHY,
                                      (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 80, 1e-5), None, 3)
    except cv2.error:
        return None, 0.0
    return cv2.perspectiveTransform(rect.reshape(-1, 1, 2), Hm).reshape(4, 2).astype(np.float32), float(cc)


class _Frames:
    """Os quadros da filmagem em cinza, na escala do rastreio, guardados num arquivo (um vídeo de 1 min passa de 1 GB)."""

    def __init__(self, path: Path, n: int, shape: tuple[int, int]):
        self.path = path
        self.arr = np.lib.format.open_memmap(path, mode="w+", dtype=np.uint8, shape=(n, *shape))
        self.n = 0

    def add(self, g: np.ndarray) -> None:
        if self.n < len(self.arr):
            self.arr[self.n] = g
            self.n += 1

    def __getitem__(self, k: int) -> np.ndarray:
        return self.arr[k]

    def small(self, k: int) -> np.ndarray:
        return cv2.resize(self.arr[k], None, fx=ECC_SCALE / TRACK_SCALE, fy=ECC_SCALE / TRACK_SCALE,
                          interpolation=cv2.INTER_AREA).astype(np.float32)

    def close(self) -> None:
        del self.arr
        self.path.unlink(missing_ok=True)


def _anchors(cards: list[dict], track: list[dict], geo: Geometry, n: int) -> dict[str, dict[int, np.ndarray]]:
    """As leituras firmes do rastro de cada carta (na escala do quadro do vídeo), pelo quadro. A leitura de outra carta
    no mesmo instante (a de baixo aparecendo) fica com a carta dela."""
    from .clips import _samples

    out: dict[str, dict[int, np.ndarray]] = {}
    for c in cards:
        got = {}
        for t, quad, inliers in _samples(track, c):
            k = round(t * FPS)
            if inliers >= MIN_ANCHOR and 0 <= k < n:
                got[k] = geo.to_frame(quad)
        if got:
            out[c["uid"]] = got
    return out


def _seed(frames: _Frames, card: dict, ref: np.ndarray | None, guess: np.ndarray) -> dict[int, np.ndarray]:
    """A carta que o rastro não firmou (a energia básica: um símbolo num degradê, quase sem pontos): no meio da janela
    dela no scan, a imagem oficial é alinhada (ECC) a partir do lugar da pilha. Vira a âncora dela, ou nada."""
    if ref is None:
        return {}
    tw, th = TEX
    tex = cv2.GaussianBlur(cv2.resize(cv2.cvtColor(ref.clip(0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY), (tw, th),
                                      interpolation=cv2.INTER_AREA).astype(np.float32), (0, 0), 0.8)
    t0, t1 = card["t"], card.get("t_end") or card["t"]
    out = {}
    for t in (t0 + 0.5 * (t1 - t0), t0 + 0.25 * (t1 - t0), t0 + 0.75 * (t1 - t0)):
        k = round(t * FPS)
        if not 0 <= k < frames.n:
            continue
        got, cc = _ecc(tex, frames.small(k), guess * ECC_SCALE)
        if got is not None and cc > 0.45 and _plausible(got, cv2.contourArea(guess * ECC_SCALE)):
            out[k] = (got / ECC_SCALE).astype(np.float32)
    return out


def _track(frames: _Frames, cards: list[dict], anchors: dict, refs: dict, progress) -> dict[str, dict[int, tuple[np.ndarray, str]]]:
    """A pose de cada carta em cada quadro em que ela aparece: (contorno no quadro do vídeo, como foi achada: "a" âncora,
    "k" fluxo com a carta parada, "e" textura na troca, "x" movimento continuado)."""
    s = TRACK_SCALE
    poses: dict[str, dict[int, tuple[np.ndarray, str]]] = {}
    # as cartas sem âncora firme: o lugar da pilha (a carta firme mais perto no tempo) e a imagem oficial
    known = [(min(A), A[min(A)]) for A in anchors.values()] + [(max(A), A[max(A)]) for A in anchors.values()]
    for c in cards:
        if c["uid"] in anchors or not known:
            continue
        k = round(c["t"] * FPS)
        guess = min(known, key=lambda x: abs(x[0] - k))[1]
        got = _seed(frames, c, refs.get(c["uid"]), guess)
        if got:
            anchors[c["uid"]] = got
    order = [c["uid"] for c in cards if c["uid"] in anchors]
    # parada em cima da pilha: da primeira à última âncora, com o fluxo entre elas
    window = {c["uid"]: (round(c["t"] * FPS), round((c.get("t_end") or c["t"]) * FPS)) for c in cards}
    for j, uid in enumerate(order):
        A = anchors[uid]
        ks = sorted(A)
        P: dict[int, tuple[np.ndarray, str]] = {ks[0]: (A[ks[0]], "a")}
        q, pts = A[ks[0]] * s, None
        lo, hi = window[uid]
        for k in range(ks[0] + 1, max(ks[-1], hi) + 1):
            r = _klt(frames[k - 1], frames[k], q, pts)
            how = "k"
            if r is not None:
                q, pts = r
            if k in A:
                q, pts, how = (0.5 * q + 0.5 * A[k] * s).astype(np.float32), None, "a"
            elif r is None:
                if k > ks[-1]:
                    break  # depois da última âncora, sem o fluxo: a carta já está saindo
                how = "x"
            P[k] = ((q / s).astype(np.float32), how)
        q, pts = A[ks[0]] * s, None
        for k in range(ks[0] - 1, lo - 1, -1):  # antes da primeira âncora, ainda dentro da janela do scan
            r = _klt(frames[k + 1], frames[k], q, pts)
            if r is None:
                break
            q, pts = r
            P[k] = ((q / s).astype(np.float32), "k")
        poses[uid] = P
        progress(0.35 * (j + 1) / max(1, len(order)), "Seguindo as cartas paradas")
    # a troca: a textura de cada carta, tirada dos quadros parados, alinha a que sai (para frente) e a que chega (para trás)
    tw, th = TEX
    rect = np.float32([[0, 0], [tw, 0], [tw, th], [0, th]])

    def texture(uid: str) -> np.ndarray:
        P = poses[uid]
        ks = [k for k, (_, how) in P.items() if how in ("a", "k")]
        pick = ks[:: max(1, len(ks) // 24)]
        stack = [cv2.warpPerspective(frames.small(k), cv2.getPerspectiveTransform(P[k][0] * ECC_SCALE, rect), (tw, th))
                 for k in pick]
        return cv2.GaussianBlur(np.median(np.stack(stack), axis=0).astype(np.float32), (0, 0), 0.8)

    def follow(uid: str, start: int, stop: int, step: int) -> None:
        P = poses[uid]
        tex = texture(uid)
        area = cv2.contourArea(P[start][0] * ECC_SCALE)
        q = P[start][0] * ECC_SCALE
        prev = P.get(start - step, P[start])[0] * ECC_SCALE
        k, misses = start + step, 0
        while 0 <= k < frames.n and (k - stop) * step <= 0:
            guess = (q + (q - prev)).astype(np.float32)
            got, cc = _ecc(tex, frames.small(k), guess)
            if got is not None and cc > 0.4 and _plausible(got, area) and np.abs(got - guess).max() < 0.35 * tw:
                prev, q, how = q, got, "e"
                misses = 0
            else:
                misses += 1
                if misses > 3:
                    break
                prev, q, how = q, (guess + (guess - q) * 0.5).astype(np.float32), "x"  # o borrão: continua e acelera
            P[k] = ((q / ECC_SCALE).astype(np.float32), how)
            if how == "x" and not _on_screen(P[k][0]):
                break
            k += step

    for j, (a, b) in enumerate(zip(order, order[1:])):
        ka, kb = max(poses[a]), min(poses[b])
        follow(a, ka, kb + 10, 1)
        follow(b, kb, ka - 10, -1)
        progress(0.35 + 0.35 * (j + 1) / max(1, len(order) - 1), "Seguindo as cartas na troca")
    return poses


def upright(poses: dict) -> dict[str, int]:
    """Deixa de pé as cartas que estavam de cabeça para baixo na pilha filmada (acontece: uma carta virada no meio): o
    contorno delas gira meia volta, para a carta nova entrar na direção das outras. Devolve as que giraram."""
    ups = {}
    for uid, P in poses.items():
        v = np.median(np.stack([(q[0] + q[1]) / 2 - (q[3] + q[2]) / 2 for q, _ in P.values()]), axis=0)
        if np.linalg.norm(v) > 1:
            ups[uid] = v / np.linalg.norm(v)
    if not ups:
        return {}
    main = np.median(np.stack(list(ups.values())), axis=0)
    turned = {}
    for uid, v in ups.items():
        if float(np.dot(v, main)) < 0:
            poses[uid] = {k: (q[[2, 3, 0, 1]].copy(), how) for k, (q, how) in poses[uid].items()}
            turned[uid] = 2
    return turned


def smooth(poses: dict, radius: int = 2) -> None:
    """Tira o tremor das poses: a média dos cantos em ±`radius` quadros, só entre quadros achados do mesmo jeito (a
    carta parada não se mistura com a que começa a voar)."""
    for P in poses.values():
        ks = sorted(P)
        new = {}
        for k in ks:
            q, how = P[k]
            if how == "x":
                continue
            near = [P[j][0] for j in range(k - radius, k + radius + 1) if j in P and P[j][1] == how]
            new[k] = (np.mean(near, axis=0).astype(np.float32), how)
        P.update(new)


def _on_screen(quad: np.ndarray) -> bool:
    W, H = SIZE
    x0, y0 = quad.min(0)
    x1, y1 = quad.max(0)
    return x1 > 0 and y1 > 0 and x0 < W and y0 < H


# --- a luz ----------------------------------------------------------------------------------------


def skin(rgb: np.ndarray) -> np.ndarray:
    """A chance de cada pixel ser pele (0 a 1), pelo vermelho acima do azul no YCrCb (a pele em qualquer tom tem o Cr
    alto e o Cb baixo), sem as sombras escuras demais e sem a cor saturada (a energia laranja tem o mesmo tom)."""
    ycc = cv2.cvtColor(rgb, cv2.COLOR_RGB2YCrCb).astype(np.float32)
    y, cr, cb = ycc[..., 0], ycc[..., 1], ycc[..., 2]
    chroma = np.sqrt((cr - 128) ** 2 + (cb - 128) ** 2)  # a pele é pouco saturada; o laranja e o amarelo da arte, muito
    # o amarelo claro (uma carta amarela no sol) tem o Cr da pele, mas bem menos azul (Cb): a pele fica acima de ~100
    return (np.clip((cr - cb - 10) / 28, 0, 1) * np.clip((y - 45) / 30, 0, 1) * np.clip((50 - chroma) / 8, 0, 1)
            * np.clip((cb - 94) / 8, 0, 1))


def _fill(m: np.ndarray, fill: float) -> np.ndarray:
    """Os pedaços da grade sem medida (NaN) ficam com a média dos vizinhos; sem nenhuma medida, com `fill`."""
    gy, gx = m.shape
    if np.isnan(m).all():
        m[:] = fill
        return m
    for _ in range(gx + gy):
        holes = np.isnan(m)
        if not holes.any():
            break
        pad = np.pad(m, 1, constant_values=np.nan)
        nb = np.stack([pad[:-2, 1:-1], pad[2:, 1:-1], pad[1:-1, :-2], pad[1:-1, 2:]])
        with np.errstate(all="ignore"):
            avg = np.nanmean(nb, axis=0)
        m[holes] = avg[holes]
    m[np.isnan(m)] = fill
    return m


def fit_light(card: np.ndarray, ref: np.ndarray, weight: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """A luz da filmagem no espaço da carta, como `card ≈ G · ref + B` numa grade (`GRID`, por canal). O ganho e o
    deslocamento de cada canal valem para a carta inteira (pesados por `weight`: sem o dedo), e cada pedaço da grade só
    clareia ou escurece isso (a faixa de sol, a sombra da mão), dentro de limites. Assim um pedaço coberto pelo dedo
    nunca vira uma luz da cor dele (a carta nova ficava com uma mancha rosa, como um dedo transparente)."""
    gx, gy = GRID
    h, w = card.shape[:2]
    wt = weight.astype(np.float32)
    tot = float(wt.sum())
    g = np.ones(3, np.float32)
    b = np.zeros(3, np.float32)
    if tot > 0.05 * wt.size:
        # o claro e o escuro pelo brilho (um ganho e um deslocamento só) e a cor da luz por canal, limitada: com a imagem
        # oficial um pouco diferente da carta filmada (outra arte, uma foil), o ajuste por canal deixava a carta vermelha
        x, y = ref.mean(2), card.mean(2)
        mx, my = float((x * wt).sum() / tot), float((y * wt).sum() / tot)
        vx = float((((x - mx) ** 2) * wt).sum() / tot)
        cxy = float((((x - mx) * (y - my)) * wt).sum() / tot)
        gl = float(np.clip(cxy / (vx + 40.0), 0.4, 2.0)) if vx > 4 else float(np.clip(my / max(mx, 8.0), 0.4, 2.0))
        bl = my - gl * mx
        lum = gl * ref + bl
        seen = (card * wt[..., None]).sum((0, 1)) / tot
        want = np.maximum((lum * wt[..., None]).sum((0, 1)) / tot, 8.0)
        tint = np.clip(seen / want, 0.85, 1.15)
        g, b = (tint * gl).astype(np.float32), (tint * bl).astype(np.float32)
    lit = ref * g + b
    gain = np.full((gy, gx, 3), np.nan, np.float32)
    for j in range(gy):
        for i in range(gx):
            ys, ye, xs, xe = j * h // gy, (j + 1) * h // gy, i * w // gx, (i + 1) * w // gx
            cw_ = wt[ys:ye, xs:xe]
            ct = float(cw_.sum())
            if ct < 0.2 * cw_.size:
                continue
            seen = (card[ys:ye, xs:xe] * cw_[..., None]).sum((0, 1)) / ct
            want = np.maximum((lit[ys:ye, xs:xe] * cw_[..., None]).sum((0, 1)) / ct, 8.0)
            r = seen / want
            lum = float(np.clip(r.mean(), 0.55, 1.7))
            gain[j, i] = lum * np.clip(r / max(r.mean(), 1e-3), 0.88, 1.12)  # a cor da luz muda pouco de um pedaço ao outro
    for ch in range(3):
        _fill(gain[..., ch], 1.0)
    return (gain * g).astype(np.float32), (gain * b).astype(np.float32)


def _light_pass(info, geo: Geometry, cards: dict[str, dict], poses: dict, refs: dict[str, np.ndarray], n: int, progress,
                plates: Path | None = None) -> dict:
    """A luz de cada carta em cada quadro em que ela está parada e à vista (a de cima): {uid: {k: (G, B)}}. Com `plates`
    (uma pasta), grava ali a placa limpa de cada carta (`clean_plate`)."""
    from .video import read_frames

    cw, ch = CARD[0] // 2, CARD[1] // 2
    rect = np.float32([[0, 0], [cw, 0], [cw, ch], [0, ch]])
    top_at: dict[int, str] = {}
    for uid, P in poses.items():
        for k, (_, how) in P.items():
            if how in ("a", "k"):
                top_at.setdefault(k, uid)  # na ordem da pilha: a primeira carta parada no quadro é a de cima
    out: dict[str, dict[int, tuple[np.ndarray, np.ndarray]]] = {uid: {} for uid in poses}
    stack: list[np.ndarray] = []  # os quadros parados da carta de cima (no espaço dela), para a placa limpa
    stack_uid: str | None = None

    def flush() -> None:
        if plates is not None and stack_uid is not None and len(stack) >= 3 and refs.get(stack_uid) is not None:
            clean_plate(stack, refs[stack_uid], plates / stack_uid)
        stack.clear()

    miss: dict[tuple[str, int], float] = {}  # o quanto a carta filmada foge da oficial (com a luz) em cada quadro
    fingers = np.zeros(SEGMENTS, np.int32)  # por quais trechos da borda o dedo entra (a zona do dedo)
    titled: set[str] = set()  # as cartas com um título gravado por cima da filmagem ("Creatures", "Land") enquanto paradas
    rings: dict[tuple[str, int], tuple[np.ndarray, np.ndarray]] = {}  # a volta da carta (fora dela), para ver ela levantando
    rw, rh = 96, 134
    outer = np.float32([[0, 0], [rw, 0], [rw, rh], [0, rh]])
    ring_mask = np.ones((rh, rw), bool)
    ring_mask[round(rh * 0.1):round(rh * 0.9), round(rw * 0.1):round(rw * 0.9)] = False
    for k, frame in enumerate(read_frames(info, geo.short, fps=FPS)):
        if k >= n:
            break
        uid = top_at.get(k)
        if uid is None or k % 2:  # um quadro sim, um não: a luz muda devagar
            continue
        img = geo.crop(frame)
        q = poses[uid][k][0]
        if uid not in titled and title_over(img, q):
            titled.add(uid)
        c = q.mean(0)
        big = (c + (q - c) * 1.25).astype(np.float32)  # a carta e a volta dela (12% para cada lado)
        around = cv2.warpPerspective(img, cv2.getPerspectiveTransform(big, outer), (rw, rh), flags=cv2.INTER_AREA)
        rings[(uid, k)] = (cv2.cvtColor(around, cv2.COLOR_RGB2GRAY).astype(np.float32), skin(around) < 0.5)
        card = cv2.warpPerspective(img, cv2.getPerspectiveTransform(q, rect), (cw, ch), flags=cv2.INTER_AREA).astype(np.float32)
        if uid != stack_uid:
            flush()
            stack_uid = uid
        if len(stack) < 48:
            stack.append(card.clip(0, 255).astype(np.uint8))
        ref = refs[uid]
        sk = cv2.dilate((skin(card.clip(0, 255).astype(np.uint8)) > 0.2).astype(np.uint8), np.ones((9, 9), np.uint8))
        wt = (1.0 - sk).astype(np.float32)  # sem o dedo, com folga em volta dele
        G, B = fit_light(card, ref, wt)
        res = cv2.GaussianBlur(np.abs(card - (cv2.resize(G, (cw, ch)) * ref + cv2.resize(B, (cw, ch)))).mean(2), (0, 0), 3)
        G, B = fit_light(card, ref, wt * (res < max(24.0, 2.0 * float(np.median(res[wt > 0.5])) if (wt > 0.5).any() else 24.0)))
        out[uid][k] = (G.astype(np.float16), B.astype(np.float16))
        if k % 6 == 0:  # o dedo deste quadro: por que trechos da borda ele entra
            lit = np.clip(cv2.resize(G, (cw, ch)) * ref + cv2.resize(B, (cw, ch)), 0, 255)
            Mi = cv2.getPerspectiveTransform(rect, q)
            hh, ww = img.shape[:2]
            cov = cv2.warpPerspective(np.ones((ch, cw), np.float32), Mi, (ww, hh))
            exp = cv2.warpPerspective(lit, Mi, (ww, hh)) * cov[..., None] + img.astype(np.float32) * (1 - cov[..., None])
            occ = Base.occluder(img, cov, exp)
            if occ is not None:
                reg = (cov > 0.5).astype(np.uint8)
                edge = (reg - cv2.erode(reg, np.ones((15, 15), np.uint8))) > 0
                ys, xs = np.nonzero((occ > 0.5) & edge)
                fingers += border_segments(np.stack([xs, ys], 1).astype(np.float32), q)
        res = np.abs(card - (cv2.resize(G, (cw, ch)) * ref + cv2.resize(B, (cw, ch)))).mean(2)
        # o canto da carta que levanta mexe num pedaço dela só: conta o pior décimo (sem a pele, que é o dedo)
        miss[(uid, k)] = float(np.percentile(res[wt > 0.5], 90)) if (wt > 0.5).any() else 99.0
        if k % 30 == 0:
            progress(0.7 + 0.28 * k / n, "Medindo a luz em cima das cartas")
    flush()
    # a volta de cada carta parada contra a volta de sempre dela: a carta levantando (ou entortando) cobre a volta
    for uid in poses:
        mine = [(k, r) for (u, k), r in rings.items() if u == uid]
        if len(mine) < 4:
            continue
        med = np.median(np.stack([g for _, (g, _) in mine]), axis=0)
        for k, (g, ok) in mine:
            m = ring_mask & ok
            d = np.abs(g - med)[m]
            miss[(uid, k)] = max(miss.get((uid, k), 0.0), float(np.percentile(d, 90)) * 1.5 if d.size else 0.0)
    zone = finger_zone(fingers).tolist() if fingers.max() >= 5 else None
    return out, miss, (zone, fingers.tolist()), titled


# --- preparar a base ------------------------------------------------------------------------------


def official(settings: Settings, c: dict) -> Path | None:
    """A imagem oficial da carta filmada, no idioma dela (a impressão em português tem outro texto); sem ela, a em inglês."""
    from .index import image_path

    for lang in dict.fromkeys([c.get("lang") or "en", "en"]):
        path = image_path(settings, c["set"], c["card_id"], lang)
        if path.exists():
            return path
    return None


def folder(settings: Settings, run) -> Path:
    return settings.root / run["dir"] / FOLDER


def analyze(settings: Settings, run, progress=lambda p, m="": None) -> Path:
    """Prepara a filmagem base da pipeline de cadastro em pilha `run` (um sqlite3.Row): as poses e a luz de cada carta.
    Devolve a pasta. ValueError: a pipeline não serve (sem vídeo, sem rastro)."""
    from .video import probe, read_frames

    src = settings.root / run["dir"]
    if not (src / "track.json").exists() or not run["video"]:
        raise ValueError("A filmagem base precisa de um cadastro em pilha em vídeo, com o rastro das cartas.")
    scan = load_scan(src)
    track = json.loads((src / "track.json").read_text())
    options = json.loads(run["options"] or "{}")
    info = probe(settings.root / run["video"]).turned(options.get("turn"))
    cards = [c for c in scan["cards"] if c.get("t") is not None and c.get("card_id")]
    if len(cards) < 3:
        raise ValueError("A filmagem base precisa de pelo menos 3 cartas identificadas.")
    centers = [np.float32(c["quad"]).mean(0) for c in cards if c.get("quad")]
    center = tuple(np.median(np.stack(centers), axis=0)) if centers else (0.5, 0.5)
    geo = geometry(info.width, info.height, center, options.get("base_crop"))
    n = int(info.duration * FPS)
    out = folder(settings, run)
    out.mkdir(exist_ok=True)
    W, H = SIZE
    frames = _Frames(out / "cinza.npy", n, (round(H * TRACK_SCALE), round(W * TRACK_SCALE)))
    try:
        for k, f in enumerate(read_frames(info, geo.short, fps=FPS)):
            if k >= n:
                break
            g = cv2.cvtColor(geo.crop(f), cv2.COLOR_RGB2GRAY)
            frames.add(cv2.resize(g, None, fx=TRACK_SCALE, fy=TRACK_SCALE, interpolation=cv2.INTER_AREA))
            if k % 60 == 0:
                progress(0.15 * k / n, "Lendo a filmagem")
        n = frames.n
        cw, ch = CARD[0] // 2, CARD[1] // 2
        by_uid = {c["uid"]: c for c in cards}
        refs = {}
        for c in cards:
            path = official(settings, c)
            refs[c["uid"]] = None if path is None else np.asarray(Image.open(path).convert("RGB").resize((cw, ch), Image.LANCZOS),
                                                                  np.float32)
        anchors = _anchors(cards, track, geo, n)
        poses = _track(frames, cards, anchors, refs, lambda p, m: progress(0.15 + 0.55 * p, m))
    finally:
        frames.close()
    poses = {uid: P for uid, P in poses.items() if refs.get(uid) is not None}
    turn = upright(poses)
    for uid, t in turn.items():  # a imagem oficial gira junto, para a luz e o que se espera ver continuarem batendo
        refs[uid] = np.ascontiguousarray(np.rot90(refs[uid], 2))
    shutil.rmtree(out / PLATES, ignore_errors=True)
    (out / PLATES).mkdir()
    light, miss, (zone, finger_counts), titled = _light_pass(info, geo, by_uid, poses, refs, n, progress, out / PLATES)
    # a carta parada que deixa de bater com a oficial (o polegar levantando, dobrando, borrando a carta) já é a troca:
    # esses quadros vão para o chicote
    for uid, P in poses.items():
        vals = [v for (u, _), v in miss.items() if u == uid]
        if len(vals) < 4:
            continue
        limit = 1.3 * float(np.median(vals)) + 4.0
        for k in list(P):
            near = [miss[(uid, j)] for j in (k - 1, k, k + 1) if (uid, j) in miss]
            if near and min(near) > limit:
                P[k] = (P[k][0], "x")
        ks = sorted(P)
        cut: list[int] = []
        for k in ks + [None]:  # o trecho curto tirado no meio da carta parada volta (um chicote de 1 quadro piscaria)
            if k is not None and P[k][1] == "x":
                cut.append(k)
                continue
            if cut and len(cut) <= 3 and cut[0] - 1 in P and k == cut[-1] + 1 and P[cut[0] - 1][1] != "x":
                for j in cut:
                    P[j] = (P[j][0], "k")
            cut = []
    # os quadros: em cada um, as cartas à vista, de baixo para cima (a que vem depois na pilha fica embaixo). A continuação
    # do movimento ("x") não entra: o quadro dela é um dos do borrão, feitos na hora (veja `Base.segment`)
    order = [c["uid"] for c in cards if c["uid"] in poses]
    smooth(poses)
    layers = []
    for k in range(n):
        here = [(uid, poses[uid][k]) for uid in reversed(order) if k in poses[uid]]
        if any(how == "x" for _, (_, how) in here):
            here = []
        layers.append([{"uid": uid, "q": np.round(q, 2).tolist(), "how": how} for uid, (q, how) in here])
    rest = {uid: [min(k for k, (_, h) in poses[uid].items() if h in ("a", "k")),
                  max(k for k, (_, h) in poses[uid].items() if h in ("a", "k"))] for uid in order}
    show = {uid: min(poses[uid]) for uid in order}
    keys, Gs, Bs = [], [], []
    for uid, per in light.items():
        for k, (G, B) in per.items():
            keys.append((order.index(uid), k))
            Gs.append(G)
            Bs.append(B)
    np.savez_compressed(out / "luz.npz", keys=np.int32(keys).reshape(-1, 2), G=np.stack(Gs) if Gs else np.zeros((0, 8, 6, 3), np.float16),
                        B=np.stack(Bs) if Bs else np.zeros((0, 8, 6, 3), np.float16))
    meta = {"version": VERSION, "run": run["id"], "fps": FPS, "size": list(SIZE), "frames": n,
            "geometry": {"short": geo.short, "x0": geo.x0, "y0": geo.y0, "scaled": list(geo.scaled)},
            "turn": options.get("turn"), "video": run["video"], "finger_zone": zone, "finger_counts": finger_counts,
            "skip": sorted(titled), "silent": silent(settings.root / run["video"]),
            "cards": [{"uid": uid, "card_id": by_uid[uid]["card_id"], "set": by_uid[uid]["set"], "lang": by_uid[uid].get("lang"),
                       "show": show[uid],
                       "rest": rest[uid], **({"turn": 2} if uid in turn else {})} for uid in order],
            "layers": layers}
    (out / "base.json").write_text(json.dumps(meta))
    scores = score_cycles(settings, run, lambda p, m="": progress(0.9 + 0.1 * p, m))
    for c in meta["cards"]:
        c["score"] = scores.get(c["uid"], 0.0)
    (out / "base.json").write_text(json.dumps(meta))
    progress(1.0, "Filmagem base pronta")
    return out


def bases(settings: Settings, con, user_id: int | None = None) -> list:
    """As filmagens base (os modelos do vídeo realista) que a conta `user_id` pode usar, da mais nova para a mais antiga:
    os cadastros em pilha em vídeo do administrador marcados como base (`options.base`). A marcada só para ele
    (`options.base_private`: uma filmagem de outra pessoa, para testar) não aparece para as outras contas. Só a conta do
    administrador tem filmagem base: a mão dela aparece no vídeo de quem exporta, e a de outra conta nunca."""
    from . import auth

    boss = auth.admin(con, settings, create=False)
    if boss is None:
        return []
    rows = con.execute("SELECT * FROM runs WHERE user_id = ? AND kind = 'cadastro' AND status IN ('done', 'stale')"
                       " AND json_extract(options, '$.base') = 1 AND video IS NOT NULL AND video != ''"
                       " ORDER BY id DESC", (boss.id,)).fetchall()
    return [r for r in rows if user_id == boss.id or not json.loads(r["options"] or "{}").get("base_private")]


def base_name(run) -> str:
    """O nome do modelo, como a página mostra (o dado pelo administrador, ou o número da filmagem)."""
    name = (json.loads(run["options"] or "{}").get("base_name") or "").strip()
    return name or f"Filmagem #{run['id']}"


def pick(settings: Settings, con, template: int | None = None, user_id: int | None = None):
    """A filmagem base de uma exportação: o modelo escolhido (`template`, o número da pipeline da filmagem), se a conta
    ainda pode usá-lo, ou o mais novo. None sem nenhum."""
    choices = bases(settings, con, user_id)
    return next((r for r in choices if r["id"] == template), choices[0] if choices else None)


def swipe_samples(settings: Settings, con, but: int | None = None) -> list[np.ndarray] | None:
    """Os sons de deslizar de verdade de uma filmagem base pronta com som (outra que `but`): a gravação de tela de um Reel
    vem muda, e o modelo dela usa o som de outra filmagem."""
    for r in bases(settings, con):
        if r["id"] == but or not ready(settings, r):
            continue
        try:
            b = Base(settings, r)
            got = swipes(b, plan(b.meta, min(12, max(1, len(b.cards) - 1))))
        except (OSError, ValueError):
            continue
        if got:
            return got
    return None


def silent(video: Path) -> bool:
    """A filmagem não tem som que preste (a gravação de tela de um Reel vem muda): o mais alto fica abaixo de -50 dB."""
    import subprocess

    from .video import ffmpeg_exe

    raw = subprocess.run([ffmpeg_exe(), "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                         capture_output=True).stdout
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    return not len(a) or float(np.abs(a).max()) < 0.003


def finger_ok(mask: np.ndarray | None) -> bool:
    """O recorte do dedo de um quadro parece o de um dedo: nenhum, ou uma forma só e cheia (um dedo com um pedaço da arte
    grudado, ou em pedaços, não)."""
    if mask is None:
        return True
    m = (mask[::4, ::4] > 0.5).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    big = [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] >= 20]
    if len(big) > 1:
        return False
    if not big:
        return True
    hull = cv2.convexHull(cv2.findNonZero((lab == big[0]).astype(np.uint8)))
    return stats[big[0], cv2.CC_STAT_AREA] >= 0.85 * max(1.0, cv2.contourArea(hull))


def score_cycles(settings: Settings, run, progress=lambda p, m="": None) -> dict[str, float]:
    """A nota de cada troca da filmagem base (de 0 a 1): a fração dos quadros com a carta parada em que o recorte do dedo
    sai limpo (`finger_ok`). Com mais trocas que cartas na lista, o roteiro usa as de nota maior (`plan`)."""
    base = Base(settings, run)
    layers = base.meta["layers"]
    good: dict[str, list[bool]] = {}
    for k, frame in enumerate(base.read(0, base.frames)):
        if k % 3 or k >= len(layers) or not layers[k] or any(L["how"] not in ("a", "k") for L in layers[k]):
            continue
        good.setdefault(layers[k][-1]["uid"], []).append(finger_ok(base.finger(k, frame)))
        if k % 90 == 0:
            progress(k / base.frames, "Dando nota a cada troca")
    return {uid: round(float(np.mean(v)), 3) for uid, v in good.items() if v}


def ready(settings: Settings, run) -> bool:
    p = folder(settings, run) / "base.json"
    if not p.exists():
        return False
    try:
        return json.loads(p.read_text()).get("version") == VERSION
    except ValueError:
        return False


def clear(settings: Settings, run) -> None:
    shutil.rmtree(folder(settings, run), ignore_errors=True)


# --- trocar as cartas -----------------------------------------------------------------------------


class Base:
    """A filmagem base pronta: os quadros (lidos do vídeo da pipeline) e, em cada um, onde está cada carta e a luz."""

    def __init__(self, settings: Settings, run):
        from .video import probe

        self.dir = folder(settings, run)
        self.meta = json.loads((self.dir / "base.json").read_text())
        g = self.meta["geometry"]
        self.geo = Geometry(g["short"], g["x0"], g["y0"], tuple(g["scaled"]))
        self.info = probe(settings.root / self.meta["video"]).turned(self.meta.get("turn"))
        self.cards = self.meta["cards"]
        self.order = [c["uid"] for c in self.cards]
        z = np.load(self.dir / "luz.npz")
        self.light: dict[str, dict[int, tuple[np.ndarray, np.ndarray]]] = {uid: {} for uid in self.order}
        for (j, k), G, B in zip(z["keys"], z["G"], z["B"]):
            self.light[self.order[j]][int(k)] = (G.astype(np.float32), B.astype(np.float32))
        self._lk = {uid: np.array(sorted(per)) for uid, per in self.light.items()}
        zone = self.meta.get("finger_zone")
        self.zone = np.array(zone, bool) if zone else None
        self.clean: dict[str, tuple[np.ndarray, np.ndarray]] = {}  # a placa limpa de cada carta filmada e onde ela vale
        for c in self.cards:
            jpg = self.dir / PLATES / f"{c['uid']}.jpg"
            if jpg.exists():
                with Image.open(jpg) as im, Image.open(jpg.with_suffix(".png")) as m:
                    self.clean[c["uid"]] = (np.asarray(im.convert("RGB"), np.float32), np.asarray(m, np.float32) / 255.0)
        self._mask = card_rgba(None)[..., 3].astype(np.float32)  # a forma da carta (os cantos redondos), no espaço dela
        self.refs: dict[str, np.ndarray] = {}  # a imagem oficial de cada carta filmada (o que se espera ver sem o dedo)
        for c in self.cards:
            path = official(settings, c)
            if path is None:
                continue
            ref = np.asarray(Image.open(path).convert("RGB").resize(CARD, Image.LANCZOS), np.float32)
            self.refs[c["uid"]] = np.ascontiguousarray(np.rot90(ref, 2)) if c.get("turn") == 2 else ref

    @property
    def frames(self) -> int:
        return self.meta["frames"]

    def read(self, start: int, count: int):
        """Os quadros `start` a `start + count` (RGB, no tamanho do vídeo)."""
        from .video import read_frames

        for k, f in enumerate(read_frames(self.info, self.geo.short, fps=FPS, start=start / FPS, duration=(count + 1) / FPS)):
            if k >= count:
                break
            yield self.geo.crop(f)

    def light_at(self, uid: str, k: int) -> tuple[np.ndarray, np.ndarray]:
        """A luz da carta no quadro k: a média das medidas perto dele (a luz não pisca de um quadro para o outro)."""
        ks = self._lk.get(uid)
        if ks is None or not len(ks):
            gx, gy = GRID
            return np.ones((gy, gx, 3), np.float32), np.zeros((gy, gx, 3), np.float32)
        near = ks[np.argsort(np.abs(ks - k))[:5]]
        G = np.median(np.stack([self.light[uid][int(x)][0] for x in near]), axis=0)
        B = np.median(np.stack([self.light[uid][int(x)][1] for x in near]), axis=0)
        return G, B

    def expected(self, k: int, frame: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """O quadro k como seria com as cartas filmadas e sem o dedo (a placa limpa de cada uma, ou a imagem oficial com a
        luz), e onde há carta (0 a 1)."""
        H, W = frame.shape[:2]
        expect = frame.astype(np.float32)
        covered = np.zeros((H, W), np.float32)
        cw, ch = CARD
        rect = np.float32([[0, 0], [cw, 0], [cw, ch], [0, ch]])
        for L in self.meta["layers"][k] if k < len(self.meta["layers"]) else []:
            ref = self.refs.get(L["uid"])
            if ref is None:
                continue
            q = np.float32(L["q"])
            G, B = self.light_at(L["uid"], k)
            want = ref * cv2.resize(G, (cw, ch), interpolation=cv2.INTER_CUBIC) + cv2.resize(B, (cw, ch), interpolation=cv2.INTER_CUBIC)
            if L["uid"] in self.clean:
                want = self.from_plate(frame, q, self.clean[L["uid"]], want)
            x0, y0 = np.maximum(np.floor(q.min(0)).astype(int) - 2, 0)
            x1, y1 = np.minimum(np.ceil(q.max(0)).astype(int) + 2, [W, H])
            if x1 <= x0 or y1 <= y0:
                continue
            M = cv2.getPerspectiveTransform(rect, (q - np.float32([x0, y0])).astype(np.float32))
            w = cv2.warpPerspective(np.dstack([want.clip(0, 255), self._mask]), M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)
            a = w[..., 3:4] / 255.0
            expect[y0:y1, x0:x1] = w[..., :3] * a + expect[y0:y1, x0:x1] * (1 - a)
            covered[y0:y1, x0:x1] = np.maximum(covered[y0:y1, x0:x1], a[..., 0])
        return expect, covered

    def finger(self, k: int, frame: np.ndarray) -> np.ndarray | None:
        """A máscara do dedo de verdade no quadro k (o que fica por cima das cartas trocadas), ou None."""
        layers = self.meta["layers"][k] if k < len(self.meta["layers"]) else []
        if not layers:
            return None
        expect, covered = self.expected(k, frame)
        if covered.max() <= 0:
            return None
        return self.occluder(frame, covered, expect, np.float32(layers[-1]["q"]), self.zone)

    def compose(self, k: int, frame: np.ndarray, faces: dict[str, np.ndarray]) -> np.ndarray:
        """O quadro k da filmagem com as cartas trocadas: `faces` dá a frente nova (RGBA, no espaço da carta) de cada
        carta filmada; a que não está ali fica como foi filmada."""
        W, H = SIZE
        out = frame.astype(np.float32)
        layers = self.meta["layers"][k] if k < len(self.meta["layers"]) else []
        prev = {L["uid"]: L["q"] for L in self.meta["layers"][k - 1]} if 0 < k <= len(self.meta["layers"]) else {}
        cw, ch = CARD
        rect = np.float32([[0, 0], [cw, 0], [cw, ch], [0, ch]])
        for L in layers:
            face = faces.get(L["uid"])
            if face is None:
                continue
            q = np.float32(L["q"])
            G, B = self.light_at(L["uid"], k)
            Gb = cv2.resize(G, (cw, ch), interpolation=cv2.INTER_CUBIC)
            Bb = cv2.resize(B, (cw, ch), interpolation=cv2.INTER_CUBIC)
            lit = face[..., :3].astype(np.float32) * Gb + Bb
            alpha = face[..., 3:4].astype(np.float32)
            pm = np.dstack([np.clip(lit, 0, 255) * (alpha / 255.0), alpha])  # a cor já multiplicada pela cobertura
            x0, y0 = np.floor(q.min(0)).astype(int) - 40
            x1, y1 = np.ceil(q.max(0)).astype(int) + 40
            if x1 <= 0 or y1 <= 0 or x0 >= W or y0 >= H:
                continue
            x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
            p = np.float32(prev[L["uid"]]) if L["uid"] in prev else q
            move = float(np.abs(q - p).max())
            steps = 1 if move < 4 else min(14, int(move / 6) + 2)
            acc = np.zeros((y1 - y0, x1 - x0, 4), np.float32)
            for s in range(steps):  # o borrão do movimento: a carta em vários instantes do obturador aberto
                f = 1.0 - SHUTTER * (s / max(1, steps - 1)) if steps > 1 else 1.0
                qs = p + (q - p) * f - np.float32([x0, y0])
                M = cv2.getPerspectiveTransform(rect, qs.astype(np.float32))
                acc += cv2.warpPerspective(pm, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            acc /= steps
            a = acc[..., 3:4] / 255.0
            region = out[y0:y1, x0:x1]
            region[:] = acc[..., :3] + region * (1 - a)
        # o polegar por cima: a pele que entra pela borda das cartas e não é a carta filmada, tirada do quadro
        occ = self.finger(k, frame) if layers else None
        if occ is not None:
            a = occ[..., None]
            out = frame.astype(np.float32) * a + out * (1 - a)
        return np.clip(out, 0, 255).astype(np.uint8)

    @staticmethod
    def from_plate(frame: np.ndarray, q: np.ndarray, plate_: tuple[np.ndarray, np.ndarray], official: np.ndarray) -> np.ndarray:
        """O que se espera ver da carta filmada no quadro (no espaço dela, `CARD`): a placa limpa, com a exposição deste
        quadro (um ganho e um deslocamento por canal, medidos fora da pele), e a imagem oficial com a luz (`official`)
        onde a placa não vale."""
        img, valid = plate_
        ch, cw = img.shape[:2]
        rect = np.float32([[0, 0], [cw, 0], [cw, ch], [0, ch]])
        now = cv2.warpPerspective(frame, cv2.getPerspectiveTransform(q.astype(np.float32), rect), (cw, ch),
                                  flags=cv2.INTER_AREA).astype(np.float32)
        ok = (valid > 0.5) & (skin(now.clip(0, 255).astype(np.uint8)) < 0.3)
        fit = img.copy()
        if ok.sum() > 0.2 * ok.size:
            for c in range(3):
                x, y = img[..., c][ok], now[..., c][ok]
                g = float(np.clip(((x - x.mean()) * (y - y.mean())).mean() / (x.var() + 25.0), 0.7, 1.4))
                fit[..., c] = g * img[..., c] + (y.mean() - g * x.mean())
        W, H = official.shape[1], official.shape[0]
        fit = cv2.resize(fit, (W, H), interpolation=cv2.INTER_LINEAR)
        v = cv2.resize(valid, (W, H), interpolation=cv2.INTER_LINEAR)[..., None]
        return fit * v + official * (1 - v)

    def direction(self, k: int) -> np.ndarray:
        """Para onde a carta de cima vai quando sai no quadro k (o borrão começa aí): o movimento dela nos últimos quadros
        achados, ou para cima."""
        layers = self.meta["layers"]
        last = {}
        for j in range(max(0, k - 6), min(k + 1, len(layers))):
            for L in layers[j]:
                last.setdefault(L["uid"], []).append(np.float32(L["q"]).mean(0))
        best = np.float32([0, -1])
        for pts in last.values():
            if len(pts) >= 2:
                v = pts[-1] - pts[0]
                if np.linalg.norm(v) > 6:
                    best = v / np.linalg.norm(v)
        return best

    def render(self, plan: list[dict], faces: list[np.ndarray]):
        """Os quadros do vídeo, na ordem do roteiro (`plan`): o quadro da filmagem com as cartas trocadas (a carta da
        lista que cada carta filmada vira está em `map`) ou, no borrão, o chicote feito na hora entre o último quadro
        trocado e o próximo; a carta filmada nunca aparece. `faces[i]` é a frente da carta i da lista."""
        pending: list[dict] = []
        before: np.ndarray | None = None
        reader, at = None, None
        for e in plan:
            k = e.get("k")
            fr = None
            if k is not None:
                if reader is None or at != k:  # outro trecho da filmagem: abre a leitura nele
                    reader = self.read(k, self.frames - k)
                fr = next(reader, None)
                at = k + 1
                if e.get("whip"):
                    fr = None
            if fr is not None:
                mapped = {uid: faces[i] for uid, i in e["map"].items()}
                img = self.compose(k, fr, mapped)
                if pending:
                    yield from (img_ for _, img_ in whip(before if before is not None else img, img,
                                                         list(range(len(pending))), self.direction(pending[0].get("k") or k)))
                    pending = []
                before = img
                yield img
            else:
                pending.append(e)
        for _ in pending:  # acabou no borrão: segura o último quadro trocado
            if before is not None:
                yield before

    @staticmethod
    def occluder(frame: np.ndarray, covered: np.ndarray, expect: np.ndarray | None = None, top: np.ndarray | None = None,
                 zone: np.ndarray | None = None) -> np.ndarray | None:
        """O que está por cima das cartas trocadas e é de verdade (o polegar, os dedos), como uma máscara sólida (1 no
        dedo inteiro, com 1 a 2 px de borda suave): o que difere da carta filmada (`expect`, a imagem oficial com a luz),
        tem pele e atravessa a borda da carta, continuando pele do lado de fora (o dedo vem de fora). A arte da cor da pele
        bate com a carta filmada e para na borda, onde começa a beirada branca da sleeve: não conta. Sem `expect`, só a
        pele. O dedo inteiro entra, com os buracos fechados: meio dedo transparente parecia um fantasma. Com a zona do dedo
        (`zone`, os trechos da borda da carta de cima `top` por onde o dedo entra nesta filmagem, `finger_zone`), o que
        entra por outro lado não conta (o brilho de uma foil com a madeira ao lado parecia um dedo), e o dedo não passa de
        `REACH` da largura da carta para dentro dela. A cor do dedo vem do próprio quadro (`thumb_like`)."""
        region = covered > 0.5
        if not region.any():
            return None
        small = (slice(None, None, 2), slice(None, None, 2))
        f = frame[small]
        sk = cv2.GaussianBlur(skin(f), (0, 0), 1.0)
        reg = region[small].astype(np.uint8)
        if expect is not None:
            # o quanto o quadro foge da carta filmada, sem contar o reflexo do plástico e o sol (que só clareiam, sem mudar
            # a cor): a cor diferente, ou mais escuro que a carta (o dedo na frente)
            d = f.astype(np.float32) - expect[small]
            lum = d.mean(2)
            res = cv2.GaussianBlur(np.abs(d - lum[..., None]).mean(2) * 1.5 + np.maximum(0.0, -lum), (0, 0), 1.0)
            core = (res > 30) & (sk > 0.5) & (reg > 0)  # com certeza o dedo: pele e diferente da carta
            cand = (res > 20) & (sk > 0.12)  # o dedo inteiro, com a parte no sol (menos cor) e na sombra
            like = thumb_like(f, core)
            if like is not None:  # a cor do dedo deste quadro: o rótulo laranja desbotado e a moldura da arte ficam de fora
                core &= like
                cand &= like
        else:
            core = sk > 0.5
            cand = sk > 0.35
        if zone is not None and top is not None:  # o dedo entra pela zona e não vai longe dela
            reach = reach_mask(top * 0.5, zone, f.shape[:2])
            cand &= reach
            core &= reach
        # a pele é lisa; a arte (ainda mais a holográfica, que não bate com a imagem oficial) é cheia de detalhe
        gray = cv2.cvtColor(f, cv2.COLOR_RGB2GRAY).astype(np.float32)
        mu = cv2.blur(gray, (7, 7))
        smooth = np.sqrt(np.maximum(cv2.blur(gray * gray, (7, 7)) - mu * mu, 0)) < 14
        cand &= smooth
        core &= smooth
        cand = cv2.morphologyEx((cand & (reg > 0)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        if not cand.any():
            return None
        border = (reg - cv2.erode(reg, np.ones((9, 9), np.uint8))) > 0
        outside = (cv2.dilate(reg, np.ones((9, 9), np.uint8)) > 0) & (reg == 0)  # a faixa logo fora (a beirada da sleeve)
        out_skin = sk > 0.35
        n, lab, stats, _ = cv2.connectedComponentsWithStats(cand, connectivity=8)
        keep = np.zeros_like(cand)
        for i in range(1, n):
            if stats[i, cv2.CC_STAT_AREA] < 150:
                continue
            comp = lab == i
            touch = comp & border
            if not touch.any() or (comp & core).sum() < 0.25 * stats[i, cv2.CC_STAT_AREA]:
                continue
            # do lado de fora, onde o pedaço encosta na borda: é pele também? (o dedo continua; a arte, não)
            near = (cv2.dilate(touch.astype(np.uint8), np.ones((15, 15), np.uint8)) > 0) & outside
            if not near.sum() or (out_skin & near).sum() / near.sum() <= 0.3:
                continue
            if zone is not None and top is not None:
                ys, xs = np.nonzero(touch)
                if not (border_segments(np.stack([xs, ys], 1) * 2.0, top) & zone).any():
                    continue
            keep |= comp.astype(np.uint8)
        if not keep.any():
            return None
        # sem as tiras finas grudadas no dedo (o rótulo ou a moldura da carta filmada, com a pose um pouco fora no canto
        # que o polegar entorta), depois com os vãos e os buracos fechados
        keep = cv2.morphologyEx(keep, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
        keep = cv2.morphologyEx(keep, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))
        keep = fill_holes(keep) & (cv2.dilate(reg, np.ones((5, 5), np.uint8)) > 0)
        # o dedo é uma forma cheia; os pedaços soltos e recortados são o dedo borrado saindo (misturado com a carta
        # filmada): nesses quadros a carta nova fica por cima, porque mostrar a carta filmada por baixo do borrão aparece
        n, lab, stats, _ = cv2.connectedComponentsWithStats(keep, connectivity=8)
        solid = np.zeros_like(keep)
        for i in range(1, n):
            area = stats[i, cv2.CC_STAT_AREA]
            if area < max(150, 0.005 * reg.sum()):  # menos que a ponta de um dedo (uns 80 px de lado no quadro): um resto do borrão
                continue
            comp = (lab == i).astype(np.uint8)
            hull = cv2.convexHull(cv2.findNonZero(comp))
            hull_area = max(1.0, cv2.contourArea(hull))
            if area < 0.5 * hull_area:  # em pedaços: o dedo borrado saindo, misturado com a carta filmada
                continue
            if area >= 0.8 * hull_area:
                # o dedo é uma forma cheia: a ponta clara, a unha e o reflexo da foil do lado dele não deixam mordida
                cv2.fillConvexPoly(solid, hull, 1)
            else:  # mais recortado que um dedo (o dedo de lado, um pedaço da arte grudado): fica como está, sem os vãos
                solid |= cv2.morphologyEx(comp, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
        keep = solid
        if not keep.any():
            return None
        mask = cv2.resize(keep.astype(np.float32), (frame.shape[1], frame.shape[0]), interpolation=cv2.INTER_LINEAR)
        mask = np.clip((cv2.GaussianBlur(mask, (0, 0), 1.2) - 0.5) * 3.0 + 0.5, 0, 1)  # sólido, com a borda suave
        return mask * covered.clip(0, 1)


def thumb_like(rgb: np.ndarray, core: np.ndarray) -> np.ndarray | None:
    """O que tem a cor do dedo deste quadro: a cor (CrCb) dos pixels que são o dedo com certeza (`core`), com a nuvem
    em volta dela (3 desvios). A pele muda pouco de cor do sol para a sombra; a arte da cor da pele quase sempre foge.
    None com pouco dedo para medir."""
    if core.sum() < 300:
        return None
    crcb = cv2.cvtColor(rgb, cv2.COLOR_RGB2YCrCb)[..., 1:].astype(np.float32)
    x = crcb[core]
    mid = np.median(x, axis=0)
    mad = np.median(np.abs(x - mid), axis=0) * 1.4826 + 1.0
    x = x[(np.abs(x - mid) < 2.5 * mad).all(1)]
    if len(x) < 100:
        return None
    cov = np.cov((x - x.mean(0)).T) + np.eye(2) * 4.0
    icov = np.linalg.inv(cov)
    d = crcb - x.mean(0)
    d2 = d[..., 0] ** 2 * icov[0, 0] + 2 * d[..., 0] * d[..., 1] * icov[0, 1] + d[..., 1] ** 2 * icov[1, 1]
    return d2 < 9.0


PLATES = "limpas"  # a pasta das placas limpas, dentro da base


def clean_plate(stack: list[np.ndarray], ref: np.ndarray, path: Path) -> None:
    """A placa limpa de uma carta filmada (como nos efeitos de cinema): a carta sem o dedo, no espaço dela, na luz da
    filmagem. Longe de onde o dedo passa, é a mediana dos quadros em que ela está parada. Onde o dedo passa (onde algum
    quadro tem pele), cada pedaço vem do quadro que mais se parece com a imagem oficial ali (o dedo segura a carta quase o
    tempo todo, e a mediana ficava com ele): se algum quadro mostra a carta sem o dedo, é esse. Onde nenhum mostra (a
    placa ali é pele e foge da imagem oficial), a máscara (`<uid>.png`) diz que a placa não vale, e vale a imagem oficial.
    Grava `<uid>.jpg` e `<uid>.png`."""
    frames = np.stack(stack).astype(np.float32)
    med = np.median(frames, axis=0)
    skins = np.stack([skin(f.astype(np.uint8)) for f in stack])
    # a imagem oficial com a luz da placa: um ganho e um deslocamento por canal sem limite (só para comparar: a cor de uma
    # luz quente, a de uma lâmpada, fica toda no ajuste)
    wt = skins.max(0) < 0.3
    lit = np.empty_like(med)
    for c in range(3):
        x, y = ref[..., c][wt], med[..., c][wt]
        if len(x) > 100 and x.var() > 4:
            g = float(np.clip(np.cov(x, y)[0, 1] / (x.var() + 1.0), 0.2, 3.0))
            lit[..., c] = g * ref[..., c] + (y.mean() - g * x.mean())
        else:
            lit[..., c] = ref[..., c]
    err = np.stack([cv2.GaussianBlur(np.abs(f - lit).mean(2), (0, 0), 3.0) for f in frames])  # o pedaço todo do mesmo quadro
    best = err.argmin(0)
    pick = np.take_along_axis(frames, best[None, ..., None], 0)[0]
    visited = cv2.dilate((skins.max(0) > 0.4).astype(np.uint8), np.ones((15, 15), np.uint8)).astype(np.float32)
    visited = cv2.GaussianBlur(visited, (0, 0), 3.0)[..., None]
    plate_ = pick * visited + med * (1 - visited)
    off = cv2.GaussianBlur(np.abs(plate_ - lit).mean(2), (0, 0), 2.0)
    # onde o dedo passou, a placa que foge da imagem oficial mais que o resto da carta foge ainda tem o dedo (a foil, uma
    # arte diferente e a luz fogem por igual na carta toda, e o limite sobe junto)
    far = visited[..., 0] < 0.2
    usual = float(np.median(off[far])) if far.sum() > 0.1 * far.size else float(np.median(off))
    bad = ((off > max(16.0, 2.5 * usual)) & (visited[..., 0] > 0.5)).astype(np.uint8)
    bad = cv2.dilate(cv2.morphologyEx(bad, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)), np.ones((9, 9), np.uint8))
    Image.fromarray(plate_.clip(0, 255).astype(np.uint8)).save(path.with_suffix(".jpg"), quality=92)
    Image.fromarray((1 - bad) * 255).save(path.with_suffix(".png"), optimize=True)


ZONE_WIDTH = 5  # o trecho de borda mais largo por onde um dedo entra (5 de 16: um canto, com um pouco de cada lado)


def finger_zone(counts: np.ndarray) -> np.ndarray:
    """A zona do dedo pelas contagens de cada trecho da borda: até dois arcos (a mão que segura e a que empurra), cada um
    com no máximo `ZONE_WIDTH` trechos seguidos, os de mais dedos achados. O segundo só entra com pelo menos metade do
    primeiro. Os alarmes falsos (a foil, o sol na mesa, uma carta da cor da pele) se espalham e ficam de fora."""
    counts = np.asarray(counts, np.float32)
    n = len(counts)
    zone = np.zeros(n, bool)
    first = None
    for _ in range(2):
        best, where = -1.0, None
        for w in range(1, ZONE_WIDTH + 1):
            for start in range(n):
                idx = [(start + j) % n for j in range(w)]
                if zone[idx].any():
                    continue
                # a soma do arco, menos o que um trecho fraco no meio dele custa (o arco não engole trecho sem dedo)
                part = counts[idx]
                score = float(part.sum()) - 0.5 * float(part.max()) * (w - 1) * 0.35
                if part.min() >= 0.3 * part.max() and score > best:
                    best, where = score, idx
        if where is None or counts[where].max() < 5 or (first is not None and best < 0.5 * first):
            break
        zone[where] = True
        first = best if first is None else first
    return zone


def title_over(img: np.ndarray, quad: np.ndarray) -> bool:
    """Há um título gravado por cima da filmagem acima da carta (o "Creatures" de um Reel: letras brancas grandes)? Conta
    o branco numa faixa acima da carta, longe da beirada da pilha (as bordas brancas das cartas de baixo)."""
    h = float(np.linalg.norm(quad[3] - quad[0]))
    if h < 10:
        return False
    up = (quad[0] - quad[3]) / h
    a, b = quad[0] + up * 0.08 * h, quad[1] + up * 0.08 * h
    band = np.float32([a + up * 0.42 * h, b + up * 0.42 * h, b, a])
    mask = np.zeros(img.shape[:2], np.uint8)
    cv2.fillConvexPoly(mask, band.astype(np.int32), 1)
    if mask.sum() < 500:
        return False
    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
    white = ((hsv[..., 2] > 215) & (hsv[..., 1] < 45) & (mask > 0)).astype(np.uint8)
    # as letras: vários pedaços brancos do tamanho de uma letra, lado a lado numa linha (o sol na mesa é uma mancha só,
    # ou pontinhos; a beirada da pilha é uma tira comprida)
    n, _, stats, cents = cv2.connectedComponentsWithStats(white, connectivity=8)
    tall = 0.035 * h  # a letra de um título tem pelo menos isso de altura
    letters = [(cents[i][1], stats[i, cv2.CC_STAT_HEIGHT]) for i in range(1, n)
               if stats[i, cv2.CC_STAT_HEIGHT] >= tall and stats[i, cv2.CC_STAT_AREA] >= 0.3 * tall * tall
               and 0.15 <= stats[i, cv2.CC_STAT_WIDTH] / stats[i, cv2.CC_STAT_HEIGHT] <= 2.5
               and stats[i, cv2.CC_STAT_HEIGHT] <= 0.3 * h]
    if len(letters) < 4:
        return False
    ys = np.array([y for y, _ in letters])
    hs = np.array([hh for _, hh in letters])
    same_line = [np.sum(np.abs(ys - y) < 0.6 * np.median(hs)) for y in ys]
    return max(same_line) >= 4


SEGMENTS = 16  # os trechos da borda da carta (4 por lado), para a zona do dedo


REACH = 0.45  # até onde o dedo vai para dentro da carta, a partir da borda por onde entra (em larguras da carta)


def reach_mask(quad: np.ndarray, zone: np.ndarray, shape: tuple[int, int]) -> np.ndarray:
    """Onde o dedo pode estar (no quadro de tamanho `shape`, com a carta de cima em `quad`): até `REACH` da largura da
    carta a partir dos trechos da borda da zona do dedo, e fora da carta (por onde ele vem)."""
    gw, gh = 63, 88  # a carta em milímetros
    seg = np.zeros((gh + 2, gw + 2), np.uint8)
    for i in np.nonzero(zone)[0]:
        side, part = divmod(int(i), 4)
        a, b = part / 4, (part + 1) / 4
        if side == 0:
            seg[0:2, 1 + round(a * gw):1 + round(b * gw)] = 1
        elif side == 1:
            seg[1 + round(a * gh):1 + round(b * gh), -2:] = 1
        elif side == 2:
            seg[-2:, 1 + round((1 - b) * gw):1 + round((1 - a) * gw)] = 1
        else:
            seg[1 + round((1 - b) * gh):1 + round((1 - a) * gh), 0:2] = 1
    dist = cv2.distanceTransform((1 - seg).astype(np.uint8), cv2.DIST_L2, 5)
    near = (dist <= REACH * gw).astype(np.uint8)[1:-1, 1:-1]
    M = cv2.getPerspectiveTransform(np.float32([[0, 0], [gw, 0], [gw, gh], [0, gh]]), quad.astype(np.float32))
    h, w = shape
    inside = cv2.warpPerspective(np.ones((gh, gw), np.uint8), M, (w, h), flags=cv2.INTER_NEAREST) > 0
    ok = cv2.warpPerspective(near, M, (w, h), flags=cv2.INTER_NEAREST) > 0
    return ok | ~inside


def border_segments(points: np.ndarray, quad: np.ndarray) -> np.ndarray:
    """Em quais trechos da borda da carta (`quad`, no quadro) os pontos (x, y) encostam: 4 por lado, no sentido do relógio
    a partir do canto de cima à esquerda (cima, direita, baixo, esquerda)."""
    out = np.zeros(SEGMENTS, bool)
    if not len(points):
        return out
    M = cv2.getPerspectiveTransform(quad.astype(np.float32), np.float32([[0, 0], [1, 0], [1, 1], [0, 1]]))
    uv = cv2.perspectiveTransform(np.float32(points).reshape(-1, 1, 2), M).reshape(-1, 2).clip(0, 1)
    u, v = uv[:, 0], uv[:, 1]
    side = np.stack([v, 1 - u, 1 - v, u], 1).argmin(1)  # o lado mais perto
    pos = np.choose(side, [u, v, 1 - u, 1 - v])
    out[np.unique(side * 4 + np.minimum(3, (pos * 4).astype(int)))] = True
    return out


def fill_holes(m: np.ndarray) -> np.ndarray:
    """A máscara com os buracos fechados (o que não se liga à borda da imagem pelo fundo vira máscara)."""
    h, w = m.shape
    pad = np.zeros((h + 2, w + 2), np.uint8)
    pad[1:-1, 1:-1] = (m > 0).astype(np.uint8)
    flood = pad.copy()
    cv2.floodFill(flood, np.zeros((h + 4, w + 4), np.uint8), (0, 0), 1)
    return ((pad > 0) | (flood == 0))[1:-1, 1:-1].astype(np.uint8)


def _shift_blur(img: np.ndarray, d: np.ndarray, shift: float, length: float) -> np.ndarray:
    """O quadro deslocado `shift` px na direção `d`, com o borrão do movimento de `length` px nela (feito em 1/4 da
    resolução: no borrão não há detalhe para perder)."""
    H, W = img.shape[:2]
    m = np.float32([[1, 0, d[0] * shift], [0, 1, d[1] * shift]])
    moved = cv2.warpAffine(img, m, (W, H), borderMode=cv2.BORDER_REFLECT)
    if length < 3:
        return moved
    small = cv2.resize(moved, (W // 4, H // 4), interpolation=cv2.INTER_AREA).astype(np.float32)
    n = max(3, int(length / 4))
    k = np.zeros((n, n), np.float32)
    c = (n - 1) / 2
    for i in range(n):
        t = i - c
        k[int(round(c + d[1] * t)) % n, int(round(c + d[0] * t)) % n] = 1
    k /= k.sum()
    blurred = cv2.filter2D(small, -1, k, borderType=cv2.BORDER_REFLECT)
    return cv2.resize(blurred, (W, H), interpolation=cv2.INTER_LINEAR).clip(0, 255).astype(np.uint8)


def whip(before: np.ndarray, after: np.ndarray, ks: list[int], d: np.ndarray):
    """Os quadros do borrão entre dois quadros trocados: o de antes sai na direção `d` e o de depois chega, os dois
    borrados, como a câmera acompanhando a carta que voa."""
    H = before.shape[0]
    reach = 0.22 * H
    m = len(ks)
    for i, k in enumerate(ks, start=1):
        e = i / (m + 1)
        e = e * e * (3 - 2 * e)
        blur = reach * 0.9 * math.sin(math.pi * min(1.0, (i - 0.5) / m))
        a = _shift_blur(before, d, reach * e, blur).astype(np.float32)
        b = _shift_blur(after, d, -reach * (1 - e), blur).astype(np.float32)
        yield k, (a * (1 - e) + b * e).clip(0, 255).astype(np.uint8)


def card_rgba(img: Image.Image | None, name: str = "") -> np.ndarray:
    """A frente nova de uma carta no espaço da carta (RGBA), com os cantos redondos de uma carta de verdade."""
    cw, ch = CARD
    if img is None:
        face = Image.new("RGBA", (cw, ch), (40, 40, 48, 255))
    else:
        face = img.convert("RGBA").resize((cw, ch), Image.LANCZOS)
    arr = np.asarray(face).copy()
    r = round(cw * 0.045)
    mask = np.zeros((ch, cw), np.uint8)
    cv2.rectangle(mask, (r, 0), (cw - 1 - r, ch - 1), 255, -1)
    cv2.rectangle(mask, (0, r), (cw - 1, ch - 1 - r), 255, -1)
    for cx, cy in ((r, r), (cw - 1 - r, r), (r, ch - 1 - r), (cw - 1 - r, ch - 1 - r)):
        cv2.circle(mask, (cx, cy), r, 255, -1, lineType=cv2.LINE_AA)
    arr[..., 3] = np.minimum(arr[..., 3], mask)
    return arr


def cycles(meta: dict) -> list[dict]:
    """Os ciclos da filmagem: cada carta da pilha, do quadro em que ela começa a aparecer até a seguinte começar."""
    cards = meta["cards"]
    out = []
    for c, nxt in zip(cards, cards[1:] + [None]):
        end = nxt["show"] if nxt else c["rest"][1] + 1
        out.append({"uid": c["uid"], "start": c["show"], "rest": c["rest"], "end": end})
    return out


def plan(meta: dict, count: int) -> list[dict]:
    """O roteiro do vídeo de `count` cartas: para cada quadro, o quadro da filmagem (`k`), a carta da lista em cima
    (`item`) e qual carta da lista cada carta filmada vira (`map`). A lista maior que a filmagem volta ao começo dela
    (com um chicote no corte), e as cartas com título gravado por cima (`skip`) ficam de fora, com um corte no lugar. O
    borrão sem pose firme fica com no máximo `WHIP` quadros (`whip`: feito na hora)."""
    cyc = cycles(meta)
    skip = set(meta.get("skip") or [])
    usable = [j for j, c in enumerate(cyc) if c["uid"] not in skip]
    if not usable:
        raise ValueError("A filmagem base não tem cartas seguidas.")
    if len(usable) > count:
        # as trocas de nota maior (o recorte do dedo limpo), na ordem da filmagem; a primeira (a mão chegando) por último
        notes = {c["uid"]: c.get("score", 1.0) for c in meta["cards"]}
        score = {c["uid"]: notes.get(c["uid"], 1.0) - (0.5 if j == 0 else 0.0) for j, c in enumerate(cyc)}
        best = sorted(usable, key=lambda j: (-score[cyc[j]["uid"]], j))[:count]
        usable = sorted(best)
    seq = [usable[i % len(usable)] for i in range(count)]
    out: list[dict] = []
    for i, j in enumerate(seq):
        c = cyc[j]
        follows = i > 0 and seq[i - 1] == j - 1  # a carta de antes na filmagem é a de antes na lista
        leads = i + 1 < count and seq[i + 1] == j + 1
        if i > 0 and not follows:
            out += [{"k": None, "item": i, "whip": True, "map": {}} for _ in range(WHIP)]  # o corte vira um chicote
        a = c["start"] if follows else c["rest"][0]
        b = c["end"] if leads else c["rest"][1] + 1
        m = {c["uid"]: i}
        if follows:
            m[cyc[j - 1]["uid"]] = i - 1
        for k in range(a, b):
            out.append({"k": k, "item": i, "map": m})
    # o borrão: quadros sem carta, ou com uma carta filmada que não vira nenhuma da lista
    layers = meta["layers"]

    def gap(e: dict) -> bool:
        """Só a carta parada é de confiança: a que sai ou chega arrastada (achada pela textura) vira o chicote."""
        k = e["k"]
        if k is None:
            return True
        L = layers[k] if k < len(layers) else []
        return not L or any(x["uid"] not in e["map"] or x["how"] not in ("a", "k") for x in L)

    flags = [gap(e) for e in out]
    # o trecho firme curto entre dois borrões também é borrão: borrão, carta, borrão piscaria
    i = 0
    while i < len(flags):
        if not flags[i]:
            j = i
            while j < len(flags) and not flags[j]:
                j += 1
            if 0 < i and j < len(flags) and j - i < 6:
                flags[i:j] = [True] * (j - i)
            i = j
        else:
            i += 1
    final: list[dict] = []
    run: list[dict] = []
    for e, g in zip(out + [None], flags + [False]):
        if e is not None and g:
            run.append({**e, "whip": True})
            continue
        if run and final:  # o borrão no começo do vídeo some
            if len(run) > WHIP:  # fica o meio (o som do puxão está ali)
                mid = len(run) // 2
                run = run[max(0, mid - WHIP // 2):max(0, mid - WHIP // 2) + WHIP]
            final += run
        run = []
        if e is not None:
            final.append(e)
    return final


def audio(base: Base, plan: list[dict], sr: int = 48000) -> np.ndarray:
    """O som da filmagem nos quadros do roteiro (o deslizar de cada carta, de verdade), com um respiro nos cortes, mais
    alto (a filmagem é baixa) e com o chiado do fundo abaixado entre um deslizar e outro."""
    import subprocess

    from .video import ffmpeg_exe

    raw = subprocess.run([ffmpeg_exe(), "-v", "error", "-i", str(base.info.path), "-vn", "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
                         capture_output=True).stdout
    src = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    per = sr // FPS
    out = np.zeros(len(plan) * per, np.float32)
    last = None
    for i, e in enumerate(plan):
        k = e.get("k")
        if k is None:  # o chicote do corte: o som de antes do quadro seguinte (o puxão da carta que chega)
            nxt = next((x.get("k") for x in plan[i:] if x.get("k") is not None), None)
            k = None if nxt is None else max(0, nxt - (WHIP - (i % WHIP)))
        if k is None or (k + 1) * per > len(src):
            continue
        chunk = src[k * per:(k + 1) * per].copy()
        if last is not None and k != last + 1:  # o corte: entra suave (5 ms)
            ramp = min(per, sr // 200)
            chunk[:ramp] *= np.linspace(0, 1, ramp, dtype=np.float32)
        out[i * per:(i + 1) * per] = chunk
        last = k
    if not out.any():
        return out
    hop = sr // 100
    env = np.sqrt(np.convolve(out ** 2, np.ones(hop) / hop, mode="same") + 1e-12)
    peak = float(np.percentile(env, 99.5))
    floor = float(np.percentile(env, 30))
    gain = min(40.0, 0.25 / max(peak, 1e-6))  # o deslizar em -12 dBFS
    # o fundo (o chiado do quarto) cai 12 dB entre um deslizar e outro, sem cortar o começo de cada um
    gate = np.clip((env - floor * 2.0) / (floor * 4.0 + 1e-9), 0, 1)
    gate = np.convolve(gate, np.ones(sr // 50) / (sr // 50), mode="same")
    return (out * gain * (0.25 + 0.75 * gate)).clip(-1, 1)


def swipes(base: Base, plan: list[dict], sr: int = 48000) -> list[np.ndarray]:
    """Os sons de deslizar de verdade da filmagem (o meio de cada borrão), para o vídeo desenhado usar no lugar do
    sintetizado."""
    a = audio(base, plan, sr)
    per = sr // FPS
    out = []
    i = 0
    while i < len(plan):
        if plan[i].get("whip"):
            j = i
            while j < len(plan) and plan[j].get("whip"):
                j += 1
            mid = (i + j) // 2 * per
            clip = a[max(0, mid - int(0.12 * sr)):mid + int(0.18 * sr)]
            if len(clip) and np.abs(clip).max() > 0.05:
                out.append(clip / np.abs(clip).max() * 0.8)
            i = j
        else:
            i += 1
    return out

