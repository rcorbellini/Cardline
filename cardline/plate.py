"""A filmagem base do vídeo realista: um vídeo de verdade de uma pilha de cartas (a mão tirando uma por uma, como nos Reels
de deck), gravado num cadastro em pilha, onde as cartas da lista entram no lugar das cartas filmadas. A mão, o movimento,
a luz, a câmera e o som são os da filmagem; só a frente das cartas muda.

Preparar a base (`analyze`, uma vez por filmagem, guardado em `<pasta da pipeline>/base/`):

- **A pose de cada carta, quadro a quadro.** O rastro do cadastro (`track.json`, 10 vezes por segundo, com os pontos SIFT
  de cada carta) dá as âncoras. Com a carta parada em cima da pilha, o fluxo óptico (KLT) segue os pontos dela de um
  quadro para o outro e as âncoras corrigem a deriva. Na troca, a carta que sai e a que chega são alinhadas pela textura
  delas mesmas, tirada dos quadros parados (ECC: aguenta a luz mudando e o borrão), para frente na que sai e para trás na
  que chega; o que sobra (o borrão mais forte) é a continuação do movimento.
- **A luz em cima de cada carta.** No espaço da carta, cada quadro é comparado com a imagem oficial dela: o ganho e o
  deslocamento de cada pedaço (uma grade 6×8, por canal) guardam a sombra, a faixa de sol e o brilho do plástico. A carta
  nova recebe a mesma luz.

Trocar (`Base.compose`, a cada quadro do vídeo): a carta nova, com a luz da filmagem, entra no contorno da carta filmada
(com o borrão do movimento quando ela voa), a de baixo antes da de cima, e por cima de tudo fica o que é pele e entra pela
borda da carta (o polegar), tirado do próprio quadro.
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

VERSION = 2  # 2: as cartas filmadas de cabeça para baixo ficam de pé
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


def geometry(width: int, height: int, center: tuple[float, float]) -> Geometry:
    """A escala que cobre o quadro em pé (1080×1920) e o recorte centrado na pilha (`center`, em fração do vídeo)."""
    W, H = SIZE
    s = max(W / width, H / height)
    sw, sh = max(W, round(width * s)), max(H, round(height * s))
    sw += sw % 2
    sh += sh % 2
    x0 = int(np.clip(center[0] * sw - W / 2, 0, sw - W))
    y0 = int(np.clip(center[1] * sh - H / 2, 0, sh - H))
    return Geometry(min(sw, sh), x0, y0, (sw, sh))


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
    return np.clip((cr - cb - 10) / 28, 0, 1) * np.clip((y - 45) / 30, 0, 1) * np.clip((50 - chroma) / 8, 0, 1)


def fit_light(card: np.ndarray, ref: np.ndarray, weight: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """A luz da filmagem no espaço da carta: em cada pedaço da grade, por canal, `card ≈ ganho · ref + deslocamento`
    (mínimos quadrados pesados por `weight`). Os pedaços sem pixels bons ficam com a média dos vizinhos."""
    gx, gy = GRID
    h, w = card.shape[:2]
    G = np.full((gy, gx, 3), np.nan, np.float32)
    B = np.full((gy, gx, 3), np.nan, np.float32)
    for j in range(gy):
        for i in range(gx):
            ys, ye, xs, xe = j * h // gy, (j + 1) * h // gy, i * w // gx, (i + 1) * w // gx
            wt = weight[ys:ye, xs:xe]
            tot = float(wt.sum())
            if tot < 0.25 * wt.size:
                continue
            for ch in range(3):
                x, y = ref[ys:ye, xs:xe, ch], card[ys:ye, xs:xe, ch]
                mx, my = float((x * wt).sum() / tot), float((y * wt).sum() / tot)
                vx = float((((x - mx) ** 2) * wt).sum() / tot)
                cxy = float((((x - mx) * (y - my)) * wt).sum() / tot)
                g = float(np.clip(cxy / (vx + 40.0), 0.25, 2.2)) if vx > 4 else float(np.clip(my / max(mx, 8.0), 0.25, 2.2))
                G[j, i, ch], B[j, i, ch] = g, my - g * mx
    for M, fill in ((G, 1.0), (B, 0.0)):
        for ch in range(3):
            m = M[..., ch]
            if np.isnan(m).all():
                m[:] = fill
                continue
            for _ in range(gx + gy):  # preenche os buracos pelos vizinhos
                holes = np.isnan(m)
                if not holes.any():
                    break
                pad = np.pad(m, 1, constant_values=np.nan)
                nb = np.stack([pad[:-2, 1:-1], pad[2:, 1:-1], pad[1:-1, :-2], pad[1:-1, 2:]])
                avg = np.nanmean(np.where(np.isnan(nb), np.nan, nb), axis=0) if not np.isnan(nb).all() else m
                m[holes] = avg[holes]
            m[np.isnan(m)] = fill
    return G, B


def _light_pass(info, geo: Geometry, cards: dict[str, dict], poses: dict, refs: dict[str, np.ndarray], n: int, progress) -> dict:
    """A luz de cada carta em cada quadro em que ela está parada e à vista (a de cima): {uid: {k: (G, B)}}."""
    from .video import read_frames

    cw, ch = CARD[0] // 2, CARD[1] // 2
    rect = np.float32([[0, 0], [cw, 0], [cw, ch], [0, ch]])
    top_at: dict[int, str] = {}
    for uid, P in poses.items():
        for k, (_, how) in P.items():
            if how in ("a", "k"):
                top_at.setdefault(k, uid)  # na ordem da pilha: a primeira carta parada no quadro é a de cima
    out: dict[str, dict[int, tuple[np.ndarray, np.ndarray]]] = {uid: {} for uid in poses}
    miss: dict[tuple[str, int], float] = {}  # o quanto a carta filmada foge da oficial (com a luz) em cada quadro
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
        c = q.mean(0)
        big = (c + (q - c) * 1.25).astype(np.float32)  # a carta e a volta dela (12% para cada lado)
        around = cv2.warpPerspective(img, cv2.getPerspectiveTransform(big, outer), (rw, rh), flags=cv2.INTER_AREA)
        rings[(uid, k)] = (cv2.cvtColor(around, cv2.COLOR_RGB2GRAY).astype(np.float32), skin(around) < 0.5)
        card = cv2.warpPerspective(img, cv2.getPerspectiveTransform(q, rect), (cw, ch), flags=cv2.INTER_AREA).astype(np.float32)
        ref = refs[uid]
        wt = 1.0 - skin(card.clip(0, 255).astype(np.uint8))
        G, B = fit_light(card, ref, wt)
        res = np.abs(card - (cv2.resize(G, (cw, ch)) * ref + cv2.resize(B, (cw, ch)))).mean(2)
        G, B = fit_light(card, ref, wt * (cv2.GaussianBlur(res, (0, 0), 3) < 28))  # sem o que não é a carta
        out[uid][k] = (G.astype(np.float16), B.astype(np.float16))
        res = np.abs(card - (cv2.resize(G, (cw, ch)) * ref + cv2.resize(B, (cw, ch)))).mean(2)
        # o canto da carta que levanta mexe num pedaço dela só: conta o pior décimo (sem a pele, que é o dedo)
        miss[(uid, k)] = float(np.percentile(res[wt > 0.5], 90)) if (wt > 0.5).any() else 99.0
        if k % 30 == 0:
            progress(0.7 + 0.28 * k / n, "Medindo a luz em cima das cartas")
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
    return out, miss


# --- preparar a base ------------------------------------------------------------------------------


def folder(settings: Settings, run) -> Path:
    return settings.root / run["dir"] / FOLDER


def analyze(settings: Settings, run, progress=lambda p, m="": None) -> Path:
    """Prepara a filmagem base da pipeline de cadastro em pilha `run` (um sqlite3.Row): as poses e a luz de cada carta.
    Devolve a pasta. ValueError: a pipeline não serve (sem vídeo, sem rastro)."""
    from .index import image_path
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
    geo = geometry(info.width, info.height, center)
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
            try:
                refs[c["uid"]] = np.asarray(Image.open(image_path(settings, c["set"], c["card_id"])).convert("RGB")
                                            .resize((cw, ch), Image.LANCZOS), np.float32)
            except OSError:
                refs[c["uid"]] = None
        anchors = _anchors(cards, track, geo, n)
        poses = _track(frames, cards, anchors, refs, lambda p, m: progress(0.15 + 0.55 * p, m))
    finally:
        frames.close()
    poses = {uid: P for uid, P in poses.items() if refs.get(uid) is not None}
    turn = upright(poses)
    for uid, t in turn.items():  # a imagem oficial gira junto, para a luz e o que se espera ver continuarem batendo
        refs[uid] = np.ascontiguousarray(np.rot90(refs[uid], 2))
    light, miss = _light_pass(info, geo, by_uid, poses, refs, n, progress)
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
            "turn": options.get("turn"), "video": run["video"],
            "cards": [{"uid": uid, "card_id": by_uid[uid]["card_id"], "set": by_uid[uid]["set"], "show": show[uid],
                       "rest": rest[uid], **({"turn": 2} if uid in turn else {})} for uid in order],
            "layers": layers}
    (out / "base.json").write_text(json.dumps(meta))
    progress(1.0, "Filmagem base pronta")
    return out


def pick(settings: Settings, con):
    """A filmagem base do vídeo realista: o cadastro em pilha mais novo que o administrador marcou como base
    (`options.base`). None sem nenhum. Só a conta do administrador tem filmagem base: a mão dela aparece no vídeo de
    quem exporta, e a de outra pessoa nunca."""
    from . import auth

    boss = auth.admin(con, settings, create=False)
    if boss is None:
        return None
    return con.execute("SELECT * FROM runs WHERE user_id = ? AND kind = 'cadastro' AND status IN ('done', 'stale')"
                       " AND json_extract(options, '$.base') = 1 AND video IS NOT NULL AND video != ''"
                       " ORDER BY id DESC LIMIT 1", (boss.id,)).fetchone()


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
        self.refs: dict[str, np.ndarray] = {}  # a imagem oficial de cada carta filmada (o que se espera ver sem o dedo)
        for c in self.cards:
            from .index import image_path

            try:
                ref = np.asarray(Image.open(image_path(settings, c["set"], c["card_id"])).convert("RGB").resize(CARD, Image.LANCZOS),
                                 np.float32)
            except OSError:
                continue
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
        near = ks[np.argsort(np.abs(ks - k))[:4]]
        w = np.exp(-np.abs(near - k) / 6.0)
        G = sum(self.light[uid][int(x)][0] * wi for x, wi in zip(near, w)) / w.sum()
        B = sum(self.light[uid][int(x)][1] * wi for x, wi in zip(near, w)) / w.sum()
        return G, B

    def compose(self, k: int, frame: np.ndarray, faces: dict[str, np.ndarray], sleeve: str | None = None) -> np.ndarray:
        """O quadro k da filmagem com as cartas trocadas: `faces` dá a frente nova (RGBA, no espaço da carta) de cada
        carta filmada; a que não está ali fica como foi filmada. Com `sleeve` (#RRGGBB), a beirada da sleeve e as
        bordas das cartas da pilha ganham essa cor, com a luz e o brilho da filmagem."""
        W, H = SIZE
        out = frame.astype(np.float32)
        layers = self.meta["layers"][k] if k < len(self.meta["layers"]) else []
        prev = {L["uid"]: L["q"] for L in self.meta["layers"][k - 1]} if 0 < k <= len(self.meta["layers"]) else {}
        covered = np.zeros((H, W), np.float32)
        expect = frame.astype(np.float32)  # o quadro como seria com as cartas filmadas e sem o dedo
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
            ref = self.refs.get(L["uid"])
            pr = None if ref is None else np.dstack([np.clip(ref * Gb + Bb, 0, 255) * (alpha / 255.0), alpha])
            x0, y0 = np.floor(q.min(0)).astype(int) - 40
            x1, y1 = np.ceil(q.max(0)).astype(int) + 40
            if x1 <= 0 or y1 <= 0 or x0 >= W or y0 >= H:
                continue
            x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
            p = np.float32(prev[L["uid"]]) if L["uid"] in prev else q
            move = float(np.abs(q - p).max())
            steps = 1 if move < 4 else min(14, int(move / 6) + 2)
            acc = np.zeros((y1 - y0, x1 - x0, 4), np.float32)
            acc_ref = np.zeros_like(acc) if pr is not None else None
            for s in range(steps):  # o borrão do movimento: a carta em vários instantes do obturador aberto
                f = 1.0 - SHUTTER * (s / max(1, steps - 1)) if steps > 1 else 1.0
                qs = p + (q - p) * f - np.float32([x0, y0])
                M = cv2.getPerspectiveTransform(rect, qs.astype(np.float32))
                acc += cv2.warpPerspective(pm, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
                if pr is not None:
                    acc_ref += cv2.warpPerspective(pr, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            acc /= steps
            a = acc[..., 3:4] / 255.0
            region = out[y0:y1, x0:x1]
            region[:] = acc[..., :3] + region * (1 - a)
            if acc_ref is not None:
                ex = expect[y0:y1, x0:x1]
                ex[:] = acc_ref[..., :3] / steps + ex * (1 - a)
            covered[y0:y1, x0:x1] = np.maximum(covered[y0:y1, x0:x1], a[..., 0])
        if sleeve and layers:
            tint_sleeves(out, frame, np.float32(layers[-1]["q"]), covered, sleeve)
        # o polegar por cima: pele que entra pela borda das cartas e não é a carta filmada, tirada do quadro
        if covered.max() > 0:
            occ = self.occluder(frame, covered, expect)
            if occ is not None:
                a = occ[..., None]
                out = frame.astype(np.float32) * a + out * (1 - a)
        return np.clip(out, 0, 255).astype(np.uint8)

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

    def render(self, plan: list[dict], faces: list[np.ndarray], sleeve: str | None = None):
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
                img = self.compose(k, fr, mapped, sleeve)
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
    def occluder(frame: np.ndarray, covered: np.ndarray, expect: np.ndarray | None = None) -> np.ndarray | None:
        """O que está por cima das cartas trocadas e é de verdade (o polegar, os dedos): a pele dentro da área trocada
        que atravessa a borda dela, continuando pele do lado de fora (o dedo vem de fora da carta). A arte da cor da pele
        (a energia laranja, um rosto) para na borda da carta, onde começa a beirada branca da sleeve, e não conta. A cor
        de pele é a regra geral (o polegar muda de cor do sol para a sombra)."""
        region = covered > 0.5
        if not region.any():
            return None
        small = (slice(None, None, 2), slice(None, None, 2))
        sk = cv2.GaussianBlur(skin(frame[small]), (0, 0), 1.5) > 0.5
        reg = region[small].astype(np.uint8)
        cand = (sk & (reg > 0)).astype(np.uint8)
        cand = cv2.morphologyEx(cand, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        if not cand.any():
            return None
        border = (reg - cv2.erode(reg, np.ones((9, 9), np.uint8))) > 0
        outside = (cv2.dilate(reg, np.ones((9, 9), np.uint8)) > 0) & (reg == 0)  # a faixa logo fora (a beirada da sleeve)
        n, lab = cv2.connectedComponents(cand, connectivity=8)
        keep = np.zeros_like(cand)
        for i in range(1, n):
            comp = lab == i
            touch = comp & border
            if comp.sum() < 150 or not touch.any():
                continue
            # do lado de fora, onde o pedaço encosta na borda: é pele também? (o dedo continua; a arte, não)
            near = (cv2.dilate(touch.astype(np.uint8), np.ones((15, 15), np.uint8)) > 0) & outside
            if near.sum() and (sk & near).sum() / near.sum() > 0.35:
                keep |= comp.astype(np.uint8)
        if not keep.any():
            return None
        if expect is not None:  # dentro do dedo, o que bate com a carta filmada é a arte grudada nele, não o dedo
            res = cv2.GaussianBlur(np.abs(frame[small].astype(np.float32) - expect[small]).mean(2), (0, 0), 2.0)
            keep &= (res > 26).astype(np.uint8)
            keep = cv2.morphologyEx(keep, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
            if not keep.any():
                return None
        keep = cv2.dilate(keep, np.ones((3, 3), np.uint8)).astype(np.float32)
        # a borda do dedo pelo próprio quadro (filtro guiado): a máscara segue o contorno da pele, sem os degraus
        guide = cv2.cvtColor(frame[small], cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
        keep = guided(guide, keep, 6, 1e-3).clip(0, 1)
        mask = cv2.resize(keep, (frame.shape[1], frame.shape[0]), interpolation=cv2.INTER_LINEAR)
        return mask * covered.clip(0, 1)


def tint_sleeves(out: np.ndarray, frame: np.ndarray, top: np.ndarray, covered: np.ndarray, color: str) -> None:
    """Pinta as sleeves (em `out`): o que é claro e sem cor em volta da carta de cima e encosta nela (a beirada da
    sleeve transparente e as bordas das cartas da pilha) vira a cor `color`, com o claro e o escuro da filmagem e o
    reflexo branco do plástico. A mesa, o dedo e a arte ficam."""
    H, W = frame.shape[:2]
    card = covered > 0.5
    width = float(np.linalg.norm(top[1] - top[0]))
    reach = max(3, int(width * 0.18)) | 1
    band = cv2.dilate(card.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (reach, reach))) > 0
    hsv = cv2.cvtColor(frame, cv2.COLOR_RGB2HSV)
    # claro e sem cor: as bordas brancas da pilha (a madeira com sol ainda tem o laranja dela)
    neutral = (hsv[..., 1] < 40) & (hsv[..., 2] > 115) & band & ~card & (skin(frame) < 0.3)
    neutral = cv2.morphologyEx(neutral.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(neutral, connectivity=8)
    touch = (cv2.dilate(card.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0) & ~card
    hits = np.bincount(lab[touch].ravel(), minlength=n)
    # a beirada e as bordas da pilha são um contorno contínuo em volta da carta; os pontos soltos (o sol na madeira) ficam
    keep = np.isin(lab, [i for i in range(1, n) if hits[i] > 30 and stats[i, cv2.CC_STAT_AREA] > 0.004 * width * width])
    if not keep.any():
        return
    # uma beirada contínua: fecha os vãos entre as bordas da pilha e suaviza o contorno (sem os dentes do recorte)
    keep = cv2.morphologyEx(keep.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8)) & band & ~card
    m = cv2.GaussianBlur(keep.astype(np.float32), (0, 0), 2.0)[..., None]
    rgb = np.float32([int(color[i:i + 2], 16) for i in (1, 3, 5)])
    luma = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY).astype(np.float32)[..., None] / 255.0
    lit = rgb * (0.4 + 0.8 * luma) + 255 * np.clip(luma - 0.95, 0, 1) * 4  # só o reflexo forte do plástico fica branco
    out[:] = out * (1 - m) + np.clip(lit, 0, 255) * m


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


def guided(guide: np.ndarray, src: np.ndarray, r: int, eps: float) -> np.ndarray:
    """O filtro guiado (He et al.): suaviza `src` sem atravessar as bordas de `guide`."""
    box = lambda x: cv2.boxFilter(x, -1, (2 * r + 1, 2 * r + 1))  # noqa: E731
    mi, mp = box(guide), box(src)
    a = (box(guide * src) - mi * mp) / (box(guide * guide) - mi * mi + eps)
    b = mp - a * mi
    return box(a) * guide + box(b)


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
    (com um chicote no corte). O borrão sem pose firme fica com no máximo `WHIP` quadros (`whip`: feito na hora)."""
    cyc = cycles(meta)
    if not cyc:
        raise ValueError("A filmagem base não tem cartas seguidas.")
    start = 1 if len(cyc) > count + 1 else 0  # a primeira carta da filmagem costuma ter a mão chegando
    seq = [(start + i) % len(cyc) for i in range(count)]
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

