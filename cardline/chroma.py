"""O modelo do vídeo realista em chroma key: um vídeo curto de mãos tirando cartas de uma pilha, com as cartas de uma cor
só (verde) sobre um fundo de outra cor (rosa), feito com IA ou gravado. Do modelo, só ficam as mãos, a luz e o
movimento: o fundo, a sleeve e a frente de cada carta são desenhados por cima, quadro a quadro, no lugar das cores.

Preparar o modelo (`analyze`, uma vez, guardado em `<pasta do modelo>/preparo/modelo.json`):

- **As cores** (`find_keys`). O fundo é a cor que domina a beirada do quadro; as cartas, a outra cor forte do meio (longe
  da pele). Cada uma vira uma faixa de matiz no Lab (a sombra quase não muda o matiz).
- **A carta de cima da pilha, quadro a quadro.** A câmera da IA mexe (zoom, balanço): o contorno da pilha inteira (a face,
  a lateral e as cartas desalinhadas embaixo) dá o movimento dela (`track_pile`), pelos lados que concordam (a carta de
  cima saindo empurra um lado só). Nos quadros sem mão perto da pilha, a própria carta de cima (o verde liso, sem as
  linhas das cartas desalinhadas) corrige o lugar.
- **As puxadas** (`flicks`). O verde que passa da pilha (menos o que fica sempre fora dela, medido sem mão perto) é a carta
  puxada: uma carta do tamanho da pilha encaixada nesse verde sem cobrir o fundo (`fit_card`), seguida até sair da tela. A
  que volta para a pilha só mexeu (não troca a carta).
- **As mãos à vista**: a pele dentro da tela em cada quadro. Nos quadros sem mão, o vídeo pode emendar uma puxada na outra
  sem pulo (`plan`).

Gerar (`Model.render`): do modelo só entram as mãos (a pele em pedaços grandes, com a borda limpa) e a luz (a sombra das
mãos no fundo e nas cartas); o verde e a lateral da pilha dele não aparecem. A pilha é desenhada, parada no meio do quadro
em pé (1080×1920) com `PILE_WIDTH` da largura: as sleeves da lateral e a carta de cima na sleeve da cor escolhida
(`sleeve_canvas`). Cada quadro do modelo é levado até a pilha desenhada (a pilha dele cai em cima dela), e a carta puxada
segue o lugar da carta verde do modelo, com o borrão do movimento. Ampliado, o verde do vídeo da IA trazia os blocos da
compressão e balançava em volta da carta parada.
"""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path

import cv2
import numpy as np

VERSION = 4  # 2: o caminho da carta puxada suavizado, começando na pilha; 3 e 4: a tela mais aberta
SIZE = (1080, 1920)  # o quadro do vídeo (em pé)
FPS = 30
SPEED = 1.25  # o modelo toca um pouco mais rápido (as mãos da IA são lentas): ele é lido a 24 quadros por segundo
READ_FPS = FPS / SPEED
PILE_WIDTH = 0.60  # a largura da pilha no quadro do vídeo (mais que isso, a beirada corta a mão antes da palma: o indicador e o
                   # polegar ficavam soltos, com o vão entre eles parecendo um buraco)
PILE_Y = 0.50  # a altura do meio da pilha no quadro
WORK = 360  # o lado menor do quadro no rastreio (a metade de um modelo 720p)
FOLDER = "modelos"  # data/modelos/<id>/
PREP = "preparo"
SKIN_HUE = (20.0, 80.0)  # a faixa de matiz da pele (graus, no plano a*b* do Lab): a cor das cartas e do fundo fica fora


# --- as cores ---------------------------------------------------------------------------------------


def lab(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """A luz (L, 0 a 100), o matiz (graus, 0 a 360) e a força da cor (croma) de cada pixel."""
    L, a, b = cv2.split(cv2.cvtColor(rgb.astype(np.float32) / 255, cv2.COLOR_RGB2LAB))
    chroma, hue = cv2.cartToPolar(a, b, angleInDegrees=True)
    return L, hue, chroma


def hue_gap(h: np.ndarray, center: float) -> np.ndarray:
    return np.abs((h - center + 180) % 360 - 180)


def _peak(hues: np.ndarray, weights: np.ndarray) -> float:
    hist, edges = np.histogram(hues, bins=72, range=(0, 360), weights=weights)
    hist = np.convolve(np.concatenate([hist[-2:], hist, hist[:2]]), np.ones(5) / 5, mode="valid")
    return float((np.argmax(hist) + 0.5) * 5)


def find_keys(rgb: np.ndarray) -> dict:
    """As duas cores do modelo: a do fundo (a que domina a beirada do quadro) e a das cartas (a outra cor forte do meio,
    longe do fundo e da pele), com a largura de cada faixa de matiz. ValueError: o vídeo não é um modelo em chroma key."""
    L, h, C = lab(rgb)
    H, W = L.shape
    edge = np.zeros((H, W), bool)
    m = max(4, round(min(H, W) * 0.04))
    edge[:m] = edge[-m:] = True
    edge[:, :m] = edge[:, -m:] = True
    strong = C > 15
    sel = edge & strong
    if sel.sum() < 0.3 * edge.sum():
        raise ValueError("O fundo do modelo precisa ser de uma cor só, forte (como um rosa ou um azul).")
    bg = _peak(h[sel], C[sel])
    mid = np.zeros((H, W), bool)
    mid[H // 4:3 * H // 4, W // 4:3 * W // 4] = True
    lo, hi = SKIN_HUE
    sel = mid & (C > 20) & (hue_gap(h, bg) > 45) & ~((h >= lo) & (h <= hi))
    if sel.sum() < 0.05 * mid.sum():
        raise ValueError("As cartas do modelo precisam ser de uma cor só, diferente do fundo e da pele (como um verde).")
    card = _peak(h[sel], C[sel])
    keys = {"bg": round(bg, 1), "card": round(card, 1)}
    # a largura de cada faixa: onde está a maior parte dos pixels daquela cor (a sombra muda pouco o matiz; a pele, a
    # lateral da pilha e a mistura das duas cores na borda ficam de fora)
    for name, center, where in (("bg", bg, edge), ("card", card, mid)):
        gap = hue_gap(h, center)
        near = where & strong & (gap < 40)
        spread = float(np.percentile(gap[near], 90)) if near.any() else 16.0
        keys[f"{name}_half"] = round(float(np.clip(spread + 5, 14, 30)), 1)
    keys["card_L"] = round(float(np.median(L[(hue_gap(h, card) < keys["card_half"]) & (C > 20)])), 2)
    return keys


def _band(h: np.ndarray, center: float, half: float, soft: float = 6.0) -> np.ndarray:
    return np.clip((half + soft - hue_gap(h, center)) / (2 * soft), 0, 1)


def matte(rgb: np.ndarray, keys: dict, unmix: bool = True, parts: tuple | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """O quanto cada pixel é carta (`ag`) e fundo (`ap`), de 0 a 1 (o resto, `1 - ag - ap`, é mão ou a lateral da pilha),
    e a luz (L). Na borda da carta com o fundo, o pixel é uma mistura das duas cores (sem nada na frente): a parte de cada
    uma sai da cor dele entre a cor da carta e a do fundo dali (`unmix`), senão a borda viraria um fio de outra cor.
    `parts`: o (L, matiz, croma) do `lab`, quando já calculado."""
    L, h, C = parts if parts is not None else lab(rgb)
    gate = np.clip((C - 10) / 8, 0, 1)
    ap = _band(h, keys["bg"], keys["bg_half"]) * gate
    ag = _band(h, keys["card"], keys["card_half"]) * gate
    s = ap + ag
    over = s > 1
    ap[over] /= s[over]
    ag[over] /= s[over]
    if unmix:
        f = rgb.astype(np.float32)
        sure_g = (ag > 0.9).astype(np.float32)
        sure_p = (ap > 0.9).astype(np.float32)
        wg = cv2.GaussianBlur(sure_g, (0, 0), 2.5)
        wp = cv2.GaussianBlur(sure_p, (0, 0), 2.5)
        unsure = (ag < 0.9) & (ap < 0.9) & (wg > 0.04) & (wp > 0.04)
        if unsure.any():
            cg = cv2.GaussianBlur(f * sure_g[..., None], (0, 0), 2.5) / np.maximum(wg, 1e-4)[..., None]
            cp = cv2.GaussianBlur(f * sure_p[..., None], (0, 0), 2.5) / np.maximum(wp, 1e-4)[..., None]
            d = cg - cp
            t = np.clip(((f - cp) * d).sum(2) / np.maximum((d * d).sum(2), 1.0), 0, 1)
            res = np.linalg.norm(f - (cp + t[..., None] * d), axis=2)
            ok = unsure & (res < 26)
            ag[ok], ap[ok] = t[ok], 1 - t[ok]
    return ag, ap, L


def skin_like(L: np.ndarray, h: np.ndarray, C: np.ndarray) -> np.ndarray:
    """Pele com luz (a mão): o matiz da pele, cor e claridade. A lateral da pilha (escura, sem cor) não passa."""
    lo, hi = SKIN_HUE
    return (h >= lo) & (h <= hi) & (C > 12) & (L > 38)


# --- a geometria ------------------------------------------------------------------------------------


def order_quad(q: np.ndarray) -> np.ndarray:
    """Os cantos na ordem: em cima à esquerda, em cima à direita, embaixo à direita, embaixo à esquerda."""
    q = np.float32(q).reshape(4, 2)
    c = q.mean(0)
    ang = np.arctan2(q[:, 1] - c[1], q[:, 0] - c[0])
    q = q[np.argsort(ang)]  # -pi..pi: começa no de cima à esquerda (ângulo perto de -135°)
    start = int(np.argmin(q.sum(1)))
    return np.roll(q, -start, axis=0)


def fit_quad(mask: np.ndarray) -> np.ndarray | None:
    """O quadrilátero de uma carta (os cantos vivos, sem o arredondado) pela maior mancha da máscara: o contorno convexo,
    os 4 cantos dele e uma reta em cada lado pelo trecho do meio do lado."""
    n, lab_, st, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    if n < 2:
        return None
    i = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    cnt, _ = cv2.findContours((lab_ == i).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(cnt, key=cv2.contourArea).reshape(-1, 2).astype(np.float32)
    hull = cv2.convexHull(c.reshape(-1, 1, 2))
    eps = 0.01 * cv2.arcLength(hull, True)
    ap = cv2.approxPolyDP(hull, eps, True)
    for _ in range(40):
        if len(ap) <= 4:
            break
        eps *= 1.2
        ap = cv2.approxPolyDP(hull, eps, True)
    if len(ap) != 4:
        return None
    q = order_quad(ap.reshape(-1, 2))
    lines = []
    for j in range(4):
        p0, p1 = q[j], q[(j + 1) % 4]
        v = p1 - p0
        ln = float(np.linalg.norm(v))
        v = v / max(ln, 1e-6)
        nrm = np.float32([-v[1], v[0]])
        rel = c - p0
        t, dist = rel @ v, np.abs(rel @ nrm)
        pts = c[(t > 0.15 * ln) & (t < 0.85 * ln) & (dist < max(3.0, 0.02 * ln))]
        if len(pts) < 8:
            lines.append((p0, v))
            continue
        vx, vy, x0, y0 = cv2.fitLine(pts, cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
        lines.append((np.float32([x0, y0]), np.float32([vx, vy])))
    return _corners(lines)


def _corners(lines: list) -> np.ndarray:
    out = []
    for j in range(4):
        (p, u), (r, w) = lines[j - 1], lines[j]
        A = np.float32([[u[0], -w[0]], [u[1], -w[1]]])
        if abs(np.linalg.det(A)) < 1e-6:
            out.append(r)
            continue
        t = np.linalg.solve(A, r - p)
        out.append(p + t[0] * u)
    return np.float32(out)


def quad_size(q: np.ndarray) -> tuple[float, float]:
    """A largura (a média dos lados de cima e de baixo) e a altura (a dos lados) do quadrilátero."""
    w = (np.linalg.norm(q[1] - q[0]) + np.linalg.norm(q[2] - q[3])) / 2
    h = (np.linalg.norm(q[3] - q[0]) + np.linalg.norm(q[2] - q[1])) / 2
    return float(w), float(h)


def similar(q: np.ndarray, tx: float, ty: float, th: float, s: float, c: np.ndarray | None = None) -> np.ndarray:
    """O quadrilátero girado `th` (radianos), escalado `s` em volta de `c` (o meio dele) e deslocado (tx, ty)."""
    c = q.mean(0) if c is None else c
    R = np.float32([[math.cos(th), -math.sin(th)], [math.sin(th), math.cos(th)]])
    return ((q - c) @ R.T) * s + c + np.float32([tx, ty])


def _fill(shape: tuple[int, int], q: np.ndarray) -> np.ndarray:
    m = np.zeros(shape, np.uint8)
    cv2.fillConvexPoly(m, np.round(q * 4).astype(np.int32), 1, lineType=cv2.LINE_8, shift=2)
    return m


def edge_pull(q: np.ndarray, inside: np.ndarray, outside: np.ndarray, reach: float, n: int = 36):
    """Onde cada lado do quadrilátero está de fato: pontos ao longo de cada lado (sem os cantos) procuram, na normal,
    até `reach` px, a passagem da carta (`inside`) para o que fica fora dela (`outside`). Devolve (pontos do lado,
    normal para fora, distância achada, lado) dos que acharam; o resto (o dedo ou outra carta por cima) fica de fora."""
    H, W = inside.shape
    c = q.mean(0)
    us = np.arange(-reach, reach + 1, dtype=np.float32)
    P, N, D, S = [], [], [], []
    for j in range(4):
        p0, p1 = q[j], q[(j + 1) % 4]
        v = p1 - p0
        v = v / max(float(np.linalg.norm(v)), 1e-6)
        nrm = np.float32([v[1], -v[0]])
        if np.dot(nrm, (p0 + p1) / 2 - c) < 0:
            nrm = -nrm
        ts = np.linspace(0.15, 0.85, n, dtype=np.float32)
        pts = p0[None] + (p1 - p0)[None] * ts[:, None]
        xy = pts[:, None, :] + us[None, :, None] * nrm[None, None, :]
        xi = np.clip(np.round(xy[..., 0]).astype(int), 0, W - 1)
        yi = np.clip(np.round(xy[..., 1]).astype(int), 0, H - 1)
        valid = (xy[..., 0] >= 0) & (xy[..., 0] < W) & (xy[..., 1] >= 0) & (xy[..., 1] < H)
        a = inside[yi, xi] & valid
        b = outside[yi, xi] & valid
        # a passagem: carta até u, fora a partir de u+g (g até 3: os pixels do meio não são nem um nem outro)
        neither = ~a & ~b
        both = np.zeros((n, len(us) - 1), bool)
        mid = np.zeros((n, len(us) - 1), np.float32)
        for g in (1, 2, 3):
            if g >= len(us):
                break
            ok = a[:, :-g] & b[:, g:]
            for t in range(1, g):
                ok &= neither[:, t:len(us) - g + t]
            new = ok & ~both[:, :len(us) - g]
            both[:, :len(us) - g] |= new
            mid[:, :len(us) - g][new] = g / 2.0
        for i in range(n):
            js = np.nonzero(both[i])[0]
            if not len(js):
                continue
            j0 = js[np.argmin(np.abs(us[js] + mid[i, js]))]  # a passagem mais perto do lado previsto
            P.append(pts[i])
            N.append(nrm)
            D.append(float(us[j0]) + float(mid[i, j0]))
            S.append(j)
    if not P:
        return np.zeros((0, 2), np.float32), np.zeros((0, 2), np.float32), np.zeros(0, np.float32), np.zeros(0, int)
    return np.float32(P), np.float32(N), np.float32(D), np.int32(S)


def _similarity_fit(A: np.ndarray, D: np.ndarray, scale: bool) -> np.ndarray:
    """Os 4 números do movimento (tx, ty, giro, escala - 1) que melhor explicam os deslocamentos na normal (Huber)."""
    reg = np.diag([0.0, 0.0, 0.0, 0.0 if scale else 1e6]).astype(np.float32) + np.eye(4, dtype=np.float32) * 1e-3
    w = np.ones(len(D), np.float32)
    x = np.zeros(4, np.float32)
    for _ in range(4):
        Aw = A * w[:, None]
        x = np.linalg.solve(Aw.T @ A + reg, Aw.T @ D)
        w = 1.0 / np.maximum(1.0, np.abs(A @ x - D))
    return x


SUBSETS = ((0, 1, 2, 3), (1, 2, 3), (0, 2, 3), (0, 1, 3), (0, 1, 2), (0, 2), (1, 3), (0, 3), (2, 3), (1, 2), (0, 1))


def track_pile(q: np.ndarray, inside: np.ndarray, outside: np.ndarray, reach: float) -> np.ndarray:
    """O contorno da pilha (a face de cima com a lateral e as cartas desalinhadas) no quadro seguinte: o movimento da
    câmera (deslocamento, giro, escala). A câmera mexe todos os lados de um jeito só; a carta de cima saindo empurra um
    lado sozinho. Então o movimento é o que a maioria dos lados concorda (os lados que discordam ficam de fora)."""
    P, N, D, S = edge_pull(q, inside, outside, reach)
    if len(P) < 10:
        return q
    c = q.mean(0)
    rel = P - c
    A = np.stack([N[:, 0], N[:, 1], (N * np.stack([-rel[:, 1], rel[:, 0]], 1)).sum(1), (N * rel).sum(1)], 1)
    count = np.bincount(S, minlength=4)
    have = [j for j in range(4) if count[j] >= 6]
    best, best_key = None, None
    for sub in SUBSETS:
        if not all(j in have for j in sub):
            continue
        sel = np.isin(S, sub)
        scale = (0 in sub and 2 in sub) or (1 in sub and 3 in sub)
        x = _similarity_fit(A[sel], D[sel], scale)
        res = np.abs(A @ x - D)
        agree = [j for j in have if np.median(res[S == j]) < 1.0]
        key = (len(agree), len(sub), -float(res[sel].mean()))
        if best_key is None or key > best_key:
            best, best_key = x, key
    if best is None:
        return q
    tx, ty, th, k = (float(v) for v in best)
    return similar(q, tx, ty, th, 1.0 + k, c)


def fit_card(q0: np.ndarray, free: np.ndarray, bg: np.ndarray, guess: tuple, scale_range=(0.95, 1.08)) -> tuple[tuple, float]:
    """A carta puxada: uma cópia da pilha (`q0`) deslocada, girada e um pouco escalada que cubra o máximo do verde que
    sobra fora da pilha (`free`) sem cobrir o fundo (`bg`). Busca local (padrão) a partir de `guess` (tx, ty, th, s). Sem
    o verde dizer o contrário, a carta fica na altura da pilha e do tamanho dela (ela desliza para o lado)."""
    H, W = free.shape
    c = q0.mean(0)
    freef = free.astype(np.float32)
    bgf = bg.astype(np.float32)
    w, h = quad_size(q0)

    def score(p) -> float:
        q = similar(q0, p[0], p[1], p[2], p[3], c)
        x0, y0 = np.maximum(np.floor(q.min(0)).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(q.max(0)).astype(int) + 1, [W, H])
        if x1 <= x0 or y1 <= y0:
            return -1e9
        m = _fill((y1 - y0, x1 - x0), q - np.float32([x0, y0])).astype(bool)
        fit = float(freef[y0:y1, x0:x1][m].sum() - 2.0 * bgf[y0:y1, x0:x1][m].sum())
        return fit - 0.25 * w * abs(p[1]) - 0.5 * w * h * abs(p[3] - 1.0)

    p = np.array(guess, np.float64)
    best = score(p)
    steps = np.array([w * 0.06, h * 0.03, math.radians(2.5), 0.02])
    for _ in range(80):
        improved = False
        for j in range(4):
            for sgn in (1, -1):
                t = p.copy()
                t[j] += sgn * steps[j]
                if j == 3 and not (scale_range[0] <= t[3] <= scale_range[1]):
                    continue
                v = score(t)
                if v > best + 1e-6:
                    best, p, improved = v, t, True
        if not improved:
            steps *= 0.5
            if steps[0] < 0.25:
                break
    return tuple(float(v) for v in p), best


# --- preparar o modelo ------------------------------------------------------------------------------


def pile_component(G: np.ndarray) -> np.ndarray | None:
    """A mancha verde da pilha no primeiro quadro: a maior das que têm o meio na faixa do meio do quadro."""
    H, W = G.shape
    n, lab_, st, cen = cv2.connectedComponentsWithStats(G.astype(np.uint8), 8)
    best, area = None, 0
    for i in range(1, n):
        if W * 0.25 < cen[i][0] < W * 0.75 and st[i, cv2.CC_STAT_AREA] > area:
            best, area = i, st[i, cv2.CC_STAT_AREA]
    if best is None or area < 0.02 * H * W:
        return None
    return lab_ == best


def view_box(q: np.ndarray, shape: tuple[int, int]) -> tuple[int, int, int, int]:
    """A parte do quadro do modelo que aparece no vídeo quando a pilha é `q` (no espaço do quadro `shape`): a pilha no
    meio, com `PILE_WIDTH` da largura."""
    W, H = SIZE
    s = PILE_WIDTH * W / quad_size(q)[0]
    cx, cy = q.mean(0)
    hw, hh = W / 2 / s, H / 2 / s
    oy = (PILE_Y - 0.5) * H / s
    return int(cx - hw), int(cy - hh - oy), int(math.ceil(cx + hw)), int(math.ceil(cy + hh - oy))


def _clip_box(box, shape) -> tuple[slice, slice]:
    x0, y0, x1, y1 = box
    H, W = shape
    return slice(max(0, y0), min(H, y1)), slice(max(0, x0), min(W, x1))




def masks(small: np.ndarray, keys: dict) -> dict:
    """As máscaras de um quadro (na escala do rastreio): a carta (`G`), o fundo (`K`), o resto (`O`: mão e lateral da
    pilha), a pele com luz, as linhas dentro do verde (a borda de uma carta por cima da outra) e o verde liso entre elas."""
    parts = lab(small)
    ag, ap, L = matte(small, keys, parts=parts)
    _, h, C = parts
    G, K = ag > 0.5, ap > 0.5
    O = ~(G | K)
    lines = cv2.Canny((cv2.GaussianBlur(L, (0, 0), 1.0) * 2.55).astype(np.uint8), 12, 30)
    lines = cv2.dilate(lines, np.ones((3, 3), np.uint8)).astype(bool) & G
    return {"G": G, "K": K, "O": O, "skin": O & skin_like(L, h, C), "lines": lines, "flat": G & ~lines, "L": L}


def top_card(m: dict, center) -> np.ndarray | None:
    """A carta de cima da pilha: o verde liso (sem as linhas das cartas desalinhadas embaixo dela) em volta de `center`."""
    H, W = m["G"].shape
    n, lab_, st, _ = cv2.connectedComponentsWithStats(m["flat"].astype(np.uint8), 8)
    i = lab_[int(np.clip(center[1], 0, H - 1)), int(np.clip(center[0], 0, W - 1))]
    return fit_quad(lab_ == i) if i else None


def _axes(P: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    u = (P[1] - P[0]) + (P[2] - P[3])
    u = u / max(1e-6, float(np.linalg.norm(u)))
    return u, np.float32([-u[1], u[0]])


def protrusion(free: np.ndarray, P: np.ndarray) -> tuple[float, int, np.ndarray]:
    """O quanto o verde de fora da pilha passa do lado esquerdo ou direito dela (fração da largura), o lado (1 direita,
    -1 esquerda) e esse verde: o pedaço grudado na pilha que ocupa pelo menos 30% da altura dela (a carta sendo puxada)."""
    w, hgt = quad_size(P)
    c = P.mean(0)
    u, v = _axes(P)
    # perto da pilha: o verde que fica sempre fora dela (tirado do `free`) pode separar a carta dela por uns pixels
    near = cv2.dilate(_fill(free.shape, P), np.ones((15, 15), np.uint8)).astype(bool)
    n, lab_, st, _ = cv2.connectedComponentsWithStats(free.astype(np.uint8), 8)
    best, side, part = 0.0, 0, np.zeros(free.shape, bool)
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] < 20:
            continue
        comp = lab_ == i
        if not (comp & near).any():
            continue
        ys, xs = np.nonzero(comp)
        rel = np.stack([xs, ys], 1).astype(np.float32) - c
        pu, pv = rel @ u, rel @ v
        if pv.max() - pv.min() < 0.3 * hgt:
            continue
        far = int(np.argmax(np.abs(pu)))
        beyond = (abs(float(pu[far])) - w / 2) / w
        if beyond > best:
            best, side, part = beyond, 1 if pu[far] > 0 else -1, comp
    return best, side, part


def _carry(mask: np.ndarray, src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    """A máscara presa na pilha `src` levada para a pilha `dst` (a câmera mexeu)."""
    A, _ = cv2.estimateAffinePartial2D(src.reshape(-1, 1, 2), dst.reshape(-1, 1, 2))
    if A is None:
        return mask
    H, W = mask.shape
    return cv2.warpAffine(mask.astype(np.uint8), A, (W, H), flags=cv2.INTER_NEAREST).astype(bool)


START = 0.12  # a carta puxada começa a contar quando passa da pilha esta fração da largura dela


def smooth_path(quads: dict[int, np.ndarray], piles: np.ndarray, side: int) -> dict[int, np.ndarray]:
    """O caminho da carta puxada sem tremer: o deslocamento em relação à pilha de cada quadro (para o lado, para baixo),
    o giro e a escala, macios no tempo; o primeiro quadro é a própria pilha (a carta ainda não saiu), e ela só anda para o
    lado da puxada (a medida no começo, com o dedo por cima, ia e voltava e a carta pulava)."""
    ks = sorted(quads)
    rows = []
    for j in ks:
        P, Q = piles[min(j, len(piles) - 1)], quads[j]
        u, v = _axes(P)
        uq, _ = _axes(Q)
        d = Q.mean(0) - P.mean(0)
        ang = math.atan2(float(u[0] * uq[1] - u[1] * uq[0]), float(u @ uq))
        rows.append([float(d @ u), float(d @ v), ang, quad_size(Q)[0] / max(1e-6, quad_size(P)[0])])
    R = np.array(rows, np.float64)
    R[0] = [0.0, 0.0, 0.0, 1.0]
    if len(R) >= 3:
        pad = np.concatenate([R[:1].repeat(3, 0), R, R[-1:].repeat(3, 0)])
        kern = np.exp(-0.5 * (np.arange(-3, 4) / 1.2) ** 2)
        kern /= kern.sum()
        R = np.stack([np.convolve(pad[:, c], kern, mode="valid") for c in range(4)], 1)
        R[0] = [0.0, 0.0, 0.0, 1.0]
    R[:, 0] = side * np.maximum.accumulate(side * R[:, 0])  # só anda para o lado da puxada
    out = {}
    for j, (du, dv, ang, sc) in zip(ks, R):
        P = piles[min(j, len(piles) - 1)]
        u, v = _axes(P)
        t = u * du + v * dv
        out[j] = similar(P, float(t[0]), float(t[1]), float(ang), float(sc))
    return out


HAND_FREE = 0.003  # a fração da tela com pele abaixo da qual o quadro conta como sem mão (o corte ali não aparece)
FEATHER = 28.0  # px do modelo em que a mão some aos poucos na beirada do vídeo dele


def _aspect(q: np.ndarray) -> float:
    w, h = quad_size(q)
    return w / max(h, 1e-6)


def _same_card(q: np.ndarray, P: np.ndarray, aspect0: float, drawn: bool = False) -> bool:
    """A carta de cima achada num quadro calmo (`q`) serve para corrigir a pilha rastreada (`P`): do tamanho dela e
    perto. No desenho (`drawn`), o rastreio pode ter escorregado bastante (a pilha crescia até um terço e ficava assim):
    o tamanho só precisa ser parecido, com a forma da carta do primeiro quadro (`aspect0`)."""
    ratio = cv2.contourArea(q) / max(1.0, cv2.contourArea(P))
    if not drawn:
        return 0.85 < ratio < 1.15 and np.abs(q - P).max() < 0.12 * quad_size(P)[0]
    return 0.7 < ratio < 1.3 and abs(_aspect(q) / aspect0 - 1) < 0.06 and np.abs(q - P).max() < 0.25 * quad_size(P)[0]


def _near(skin: np.ndarray) -> np.ndarray:
    """A pele e o que fica logo em volta dela: o contorno preto da mão de desenho (sem cor, como a lateral da pilha)
    grudava no contorno da pilha e levava o rastreio junto com a mão."""
    return cv2.dilate(skin.astype(np.uint8), _ELLIPSE5).astype(bool)


def hand_in_view(skin: np.ndarray, P: np.ndarray) -> float:
    """A fração da tela (a parte do quadro que aparece no vídeo) com pele: a mão à vista. Fica de fora a faixa logo em volta
    da pilha (a beirada clara da lateral tem a cor da pele), mas o dedo em cima da carta de cima conta."""
    size = skin.shape
    w, hgt = quad_size(P)
    vy0, vx0 = _clip_box(view_box(P, size), size)
    pile = _fill(size, P)
    band = cv2.dilate(pile, np.ones((max(3, int(hgt * 0.16)) | 1, max(3, int(w * 0.06)) | 1), np.uint8)).astype(bool)
    inner = cv2.erode(pile, np.ones((7, 7), np.uint8)).astype(bool)
    seen = (skin & (~band | inner))[vy0, vx0]
    return float(seen.mean()) if seen.size else 0.0


def _scan(info, k: float, fixed: dict[int, np.ndarray] | None, progress, drawn: bool = False) -> dict:
    """Uma passada pelo modelo: a pilha, as puxadas e as mãos de cada quadro, e os quadros calmos em que a carta de cima
    corrigiu a pilha (`anchors`: (quadro, a pilha rastreada, a carta achada), na escala do rastreio). `fixed`: a pilha já
    conhecida de alguns quadros (a da passada anterior, interpolada entre os quadros calmos), no lugar do rastreio.
    `drawn`: o modelo de desenho (a mão com o contorno preto e a carta de cima arrastada devagar)."""
    from collections import deque

    from .video import read_frames

    short = min(info.width, info.height)
    n_est = max(1, int(info.duration * READ_FPS))
    keys = P = size = None
    anchors: list[tuple[int, np.ndarray, np.ndarray]] = []
    frames: list[dict] = []
    flicks: list[dict] = []
    flick = None  # a puxada em andamento: {"start", "dir", "quads": {quadro: quad}, "params", "vel", "base"}
    ring: deque = deque(maxlen=8)  # os últimos quadros (para achar o começo da puxada para trás)
    base = None  # o verde que fica sempre fora da pilha (as cartas desalinhadas embaixo dela), preso na pilha
    last_depth = 1.0
    last_outer = None  # o verde de fora da pilha no quadro anterior (para saber se algo anda)
    stack_L: list[float] = []
    open3 = np.ones((3, 3), np.uint8)
    for idx, rgb in enumerate(read_frames(info, short, fps=READ_FPS)):
        if idx % 12 == 0:
            progress(min(1.0, idx / n_est), f"Lendo o modelo ({idx}/{n_est} quadros)")
        if keys is None:
            keys = find_keys(rgb)
        small = cv2.resize(rgb, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else rgb
        size = small.shape[:2]
        m = masks(small, keys)
        G, K, O, skin = m["G"], m["K"], m["O"], m["skin"]
        if P is None:
            comp = pile_component(G)
            if comp is None:
                raise ValueError("Não achei a pilha de cartas no meio do primeiro quadro do modelo.")
            ys, xs = np.nonzero(comp)
            P = top_card(m, (xs.mean(), ys.mean()))
            if P is None or cv2.contourArea(P) < 0.6 * comp.sum():
                P = fit_quad(comp)
            if P is None or not (0.5 < quad_size(P)[0] / quad_size(P)[1] < 1.15):
                raise ValueError("A pilha do primeiro quadro não tem a forma de uma carta.")
            # o contorno da pilha inteira (a face, a lateral e as cartas desalinhadas): é ele que a câmera mexe
            body = G | (O & ~(_near(skin) if drawn else skin))
            n_, lab_, st_, _ = cv2.connectedComponentsWithStats(body.astype(np.uint8), 8)
            cy, cx = int(np.clip(P[:, 1].mean(), 0, size[0] - 1)), int(np.clip(P[:, 0].mean(), 0, size[1] - 1))
            U = fit_quad(lab_ == lab_[cy, cx]) if lab_[cy, cx] else None
            if U is None or cv2.contourArea(U) < cv2.contourArea(P):
                U = P.copy()
            P0, U0 = P.copy(), U.copy()
            aspect0 = _aspect(P0)
            anchors.append((0, P.copy(), P.copy()))
            offset = np.zeros((4, 2), np.float32)
        else:
            # a câmera: o movimento do contorno da pilha inteira (a carta de cima saindo não mexe nele)
            U = track_pile(U, G | (O & ~(_near(skin) if drawn else skin)), K, reach=8)
            A_, _ = cv2.estimateAffinePartial2D(U0.reshape(-1, 1, 2), U.reshape(-1, 1, 2))
            prior = cv2.transform(P0.reshape(-1, 1, 2), A_).reshape(4, 2).astype(np.float32) if A_ is not None else P
            P = prior + offset
        # calmo: sem puxada, sem mão à vista e com o verde de fora da pilha parado (a carta também anda puxada de longe)
        hand = hand_in_view(skin, P)
        outer = G & ~cv2.dilate(_fill(size, P), np.ones((5, 5), np.uint8)).astype(bool)
        still = last_outer is None or (outer ^ _carry(last_outer[0], last_outer[1], P)).sum() < 0.01 * cv2.contourArea(P)
        last_outer = (outer, P.copy())
        quiet = hand < HAND_FREE and still
        calm = flick is None and quiet
        if fixed is not None and idx in fixed:
            P = fixed[idx]
        elif (quiet if drawn else calm) and idx:
            # (no desenho, mesmo com uma puxada em andamento: sem mão e com nada andando, a carta de cima é confiável)
            # a carta de cima aparece inteira: ela mesma corrige o lugar (a lateral da pilha do vídeo da IA muda de altura
            # com o zoom, e o contorno sozinho erra a carta de cima)
            q = top_card(m, P.mean(0))
            if q is not None and _same_card(q, P, aspect0, drawn):
                anchors.append((idx, P.copy(), q))
                P, offset = q, q - prior
        w, hgt = quad_size(P)
        pile = _fill(size, P)
        free = G & ~cv2.dilate(pile, np.ones((5, 5), np.uint8)).astype(bool)
        if base is not None:
            free &= ~cv2.dilate(_carry(base[0], base[1], P).astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
        seen = cv2.morphologyEx(free.astype(np.uint8), cv2.MORPH_OPEN, open3).astype(bool)
        quad_m = None
        if flick is None:
            if calm:  # nada anda: o verde de fora da pilha é dela mesma (as cartas desalinhadas embaixo)
                base = (G & ~cv2.dilate(pile, np.ones((5, 5), np.uint8)).astype(bool), P.copy())
                free = np.zeros_like(free)
                seen = free
            depth, side, part = protrusion(seen, P)
            if depth > START and last_depth <= START:
                u, _ = _axes(P)
                guess = (float(u[0] * side * depth * w), float(u[1] * side * depth * w), 0.0, 1.0)
                params, _ = fit_card(P, free & cv2.dilate(part.astype(np.uint8), np.ones((15, 15), np.uint8)).astype(bool), K, guess)
                flick = {"start": idx, "dir": side, "quads": {idx: similar(P, *params)}, "params": params, "vel": (0.0, 0.0)}
                # para trás: a carta já saía nos quadros de antes (pouco demais para contar)
                nxt = params
                for j, f_j, K_j, P_j in reversed(ring):
                    if any(g["start"] <= j < g["end"] for g in flicks[-1:]):
                        break
                    g = (nxt[0] * 0.6, nxt[1] * 0.6, nxt[2] * 0.6, 1.0 + (nxt[3] - 1.0) * 0.6)
                    p_j, _ = fit_card(P_j, f_j, K_j, g)
                    if abs(p_j[0]) + abs(p_j[1]) < 0.012 * w or abs(p_j[0]) > abs(nxt[0]):
                        break
                    flick["quads"][j] = similar(P_j, *p_j)
                    nxt = p_j
                quad_m = flick["quads"][idx]
            last_depth = depth
        else:
            tx, ty, th, s = flick["params"]
            vx, vy = flick["vel"]
            guess = (tx + vx, ty + vy, th, s)
            near = cv2.dilate(_fill(size, similar(P, *guess)), np.ones((21, 21), np.uint8)).astype(bool)
            params, _ = fit_card(P, free & near, K, guess)
            flick["vel"] = (params[0] - tx, params[1] - ty)
            flick["params"] = params
            quad_m = similar(P, *params)
            flick["quads"][idx] = quad_m
        if flick is not None:
            box = view_box(P, size)
            vy0, vx0 = _clip_box(box, size)
            m_mask = _fill(size, quad_m)
            inside = m_mask[vy0, vx0].sum() / max(1.0, float(m_mask.sum()))
            moved = (abs(flick["params"][0]) + abs(flick["params"][1])) / w
            long = idx - flick["start"]
            # saiu da tela: uma puxada; voltou para a pilha (ou ficou parada fora dela): só mexeu (a carta não troca)
            if inside < 0.02 or long > 3 * READ_FPS or (long >= 6 and moved < 0.05):
                flick["end"] = idx + 1
                flick["kind"] = "flick" if inside < 0.02 else "wiggle"
                flicks.append(flick)
                flick = None
                last_depth = 1.0
        frames.append({"P": P / k, "hand": round(hand, 4)})
        # a luz da lateral da pilha (sem mão perto), entre a carta de cima e o contorno da pilha
        if hand < HAND_FREE and flick is None:
            side = _fill(size, U).astype(bool) & ~cv2.dilate(pile, np.ones((5, 5), np.uint8)).astype(bool) & O & ~skin
            if side.sum() > 30:
                stack_L.append(float(np.median(m["L"][side])))
        ring.append((idx, free, K, P.copy()))
    if keys is None or not frames:
        raise ValueError("Não deu para ler o vídeo do modelo.")
    if flick is not None:  # o vídeo acabou com a carta saindo: ela não chega a trocar
        flick["end"] = len(frames)
        flick["kind"] = "wiggle"
        flicks.append(flick)
    return {"frames": frames, "flicks": flicks, "keys": keys, "P0": P0, "U0": U0, "stack_L": stack_L, "anchors": anchors}


DRIFT = 0.03  # o erro do rastreio (fração da largura da pilha) num quadro calmo a partir do qual o trecho antes dele é refeito


def _drift_fix(anchors: list[tuple[int, np.ndarray, np.ndarray]]) -> dict[int, np.ndarray]:
    """A pilha dos trechos em que o rastreio escorregou: entre dois quadros calmos, quando o segundo achou a carta de cima
    longe de onde o rastreio estava (a mão de desenho arrasta a carta de cima devagar, e o contorno da pilha ia junto), a
    pilha anda em linha reta de uma carta achada até a outra. Os trechos em que o rastreio acertou ficam como estão."""
    out: dict[int, np.ndarray] = {}
    for (a, _, qa), (b, tracked, qb) in zip(anchors, anchors[1:]):
        if b - a < 2 or np.abs(qb - tracked).max() < DRIFT * quad_size(qb)[0]:
            continue
        for j in range(a, b + 1):
            t = (j - a) / (b - a)
            out[j] = (qa * (1 - t) + qb * t).astype(np.float32)
    return out


def analyze(video: Path, out: Path, progress=lambda p, m="": None, drawn: bool = False) -> dict:
    """Prepara o modelo `video`: as cores, a pilha e a carta puxada em cada quadro, e as mãos à vista. Grava
    `out/modelo.json` e devolve o mesmo dicionário. ValueError: o vídeo não serve (sem as duas cores, sem pilha).
    `drawn`: o modelo de desenho, com duas passadas (a segunda refaz os trechos em que o rastreio escorregou)."""
    from .video import probe

    info = probe(video)
    if info.duration < 2:
        raise ValueError("O modelo precisa de pelo menos 2 segundos de vídeo.")
    k = min(1.0, WORK / min(info.width, info.height))
    got = _scan(info, k, None, lambda p, m="": progress((0.6 if drawn else 0.9) * p, m), drawn)
    fixed = _drift_fix(got["anchors"]) if drawn else {}
    if fixed:  # o rastreio escorregou entre dois quadros calmos: de novo, com a pilha deles
        got = _scan(info, k, fixed, lambda p, m="": progress(0.6 + 0.3 * p, m), drawn)
    frames, flicks, keys, P0, U0, stack_L = (got[x] for x in ("frames", "flicks", "keys", "P0", "U0", "stack_L"))
    n = len(frames)
    Ps = np.stack([f["P"] for f in frames]).astype(np.float32)
    if n >= 3:  # a pilha sem tremer: cada canto na média com os quadros vizinhos
        Ps = cv2.GaussianBlur(Ps.reshape(n, 8), (1, 5), 0, sigmaY=1.0).reshape(n, 4, 2)
    meta = {
        "version": VERSION, "fps": READ_FPS, "frames": n, "size": [info.width, info.height], "keys": keys,
        "pile": [np.round(p, 2).tolist() for p in Ps],
        "hand": [f["hand"] for f in frames],
        "flicks": [{"start": min(f["quads"]), "end": f["end"], "dir": f["dir"], "kind": f["kind"],
                    "quads": {str(j): np.round(q, 2).tolist() for j, q in smooth_path(
                        {j: q / k for j, q in f["quads"].items()}, Ps, f["dir"]).items()}} for f in flicks],
        # o contorno da pilha inteira no espaço da carta de cima do primeiro quadro (a lateral fica entre os dois)
        "outline": np.round(cv2.perspectiveTransform((U0 / k).reshape(-1, 1, 2), cv2.getPerspectiveTransform(
            P0 / k, np.float32([[0, 0], [1, 0], [1, 1], [0, 1]]))).reshape(4, 2), 4).tolist(),
        "stack_L": round(float(np.median(stack_L)), 2) if stack_L else 40.0,
    }
    out.mkdir(parents=True, exist_ok=True)
    tmp = out / "modelo.part.json"
    tmp.write_text(json.dumps(meta))
    tmp.replace(out / "modelo.json")
    progress(1.0, "Modelo pronto")
    return meta


# --- o roteiro ----------------------------------------------------------------------------------------

INTRO = 18  # quadros da pilha parada antes da primeira mão
REST = 14  # quadros, no máximo, de pilha parada entre uma puxada e a seguinte
OUTRO = 24  # quadros da última carta parada no fim
FADE = 4  # quadros do cruzamento num corte (as sombras de um quadro para o do outro trecho)


def cycles(meta: dict) -> list[dict]:
    """As puxadas que dão para usar: cada uma com os quadros sem mão antes (`before`) e depois (`after`), onde o vídeo
    pode emendar. A puxada sem quadro sem mão de um dos lados fica de fora (o corte apareceria na mão)."""
    hand = meta["hand"]
    n = len(hand)
    free = [h < HAND_FREE for h in hand]
    out = []
    for f in meta["flicks"]:
        if f["kind"] != "flick":
            continue
        b = f["start"]
        while b > 0 and not free[b - 1]:
            b -= 1
        a = b
        while a > 0 and free[a - 1]:
            a -= 1
        c = f["end"]
        while c < n and not free[c]:
            c += 1
        d = c
        while d < n and free[d]:
            d += 1
        if a < b and c < d:
            out.append({"before": (a, b), "flick": f, "after": (c, d)})
    return out


def plan(meta: dict, count: int) -> list[dict]:
    """O roteiro do vídeo de `count` cartas: para cada quadro, o quadro do modelo (`k`), a carta da lista em cima da
    pilha (`top`), a que está sendo puxada (`move`, com a puxada `flick`) e se ali há um corte (`cut`: o quadro do modelo
    não é o seguinte do anterior). A primeira carta começa em cima; cada puxada tira uma e mostra a seguinte; a última
    fica em cima no fim. As puxadas do modelo se repetem na ordem, e entre elas a pilha parada fica no máximo `REST`
    quadros (o meio sai)."""
    cyc = cycles(meta)
    if not cyc:
        raise ValueError("O modelo não tem uma puxada inteira com a pilha sem mão antes e depois.")
    flicks = meta["flicks"]
    out: list[dict] = []

    def add(ks, top, flick=None):
        for k in ks:
            e = {"k": k, "top": top, "move": None, "cut": bool(out) and out[-1]["k"] != k - 1}
            if flick is not None:
                if str(k) in flick["quads"]:  # a carta de cima (top - 1) saindo, e a seguinte (top) já embaixo
                    e["move"], e["flick"] = top - 1, flicks.index(flick)
                elif k < flick["start"]:  # a mão chegando: a carta de cima ainda é a de antes
                    e["top"] = top - 1
            out.append(e)

    first = cyc[0]
    a, b = first["before"]
    if count <= 1:  # uma carta só: a pilha parada
        add(range(max(a, b - INTRO - OUTRO), b), 0)
        return out
    add(range(max(a, b - INTRO), b), 0)
    for i in range(1, count):
        c = cyc[(i - 1) % len(cyc)]
        add(range(c["before"][1], c["after"][0]), i, c["flick"])  # a mão chega, puxa a carta de cima (i - 1) e sai
        ca, cb = c["after"]
        if i == count - 1:
            add(range(ca, min(cb, ca + OUTRO)), i)
            break
        na, nb = cyc[i % len(cyc)]["before"]
        if na < cb and ca < nb and nb - ca <= REST:  # a mesma parada do modelo, curta: inteira
            add(range(ca, nb), i)
        else:  # o começo desta parada e o fim da parada antes da próxima puxada (o corte fica no meio, sem mão)
            add(range(ca, min(cb, ca + REST // 2)), i)
            add(range(max(na, nb - (REST - REST // 2)), nb), i)
    return out


# --- desenhar ------------------------------------------------------------------------------------------

SLEEVE = (660, 910)  # a sleeve no espaço dela (66 × 91 mm): é o verde do modelo
FACE = (15, 17, 630, 880)  # onde a frente da carta fica dentro da sleeve (x, y, largura, altura): a sleeve aparece em volta
SPEC = 0.65  # a luz acima da do verde parado vira branco (o reflexo do plástico quando a carta levanta)
SLEEVE_COLOR = "#16161A"  # a sleeve preta, a mais comum


def hex_rgb(c: str | None, default: str = SLEEVE_COLOR) -> tuple[int, int, int]:
    c = (c or default).lstrip("#")
    if not re.fullmatch(r"[0-9A-Fa-f]{6}", c):
        c = default.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def _rounded(w: int, h: int, r: float, ss: int = 2) -> np.ndarray:
    m = np.zeros((h * ss, w * ss), np.uint8)
    rr = max(1, round(r * ss))
    cv2.rectangle(m, (rr, 0), (w * ss - 1 - rr, h * ss - 1), 255, -1)
    cv2.rectangle(m, (0, rr), (w * ss - 1, h * ss - 1 - rr), 255, -1)
    for cx, cy in ((rr, rr), (w * ss - 1 - rr, rr), (rr, h * ss - 1 - rr), (w * ss - 1 - rr, h * ss - 1 - rr)):
        cv2.circle(m, (cx, cy), rr, 255, -1, lineType=cv2.LINE_AA)
    return cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255


def sleeve_canvas(face: np.ndarray | None, color: tuple[int, int, int]) -> np.ndarray:
    """A carta na sleeve (RGBA uint8, no espaço da sleeve, `SLEEVE`): a frente da carta (`face`, RGBA) dentro da sleeve
    opaca da cor `color`, que aparece em volta dela, com a borda do plástico e o véu fosco por cima. Sem `face`, só a
    sleeve (o verso de uma carta da pilha)."""
    sw, sh = SLEEVE
    shape = _rounded(sw, sh, 0.034 * sw)
    rgb = np.empty((sh, sw, 3), np.float32)
    rgb[:] = np.float32(color)
    # a borda do plástico: um fio mais claro em volta e a sombra da carta dentro da sleeve
    rim = shape - cv2.erode(shape, np.ones((5, 5), np.uint8))
    rgb += rim[..., None] * 38
    if face is not None:
        fx, fy, fw, fh = FACE
        f = face if face.shape[:2] == (fh, fw) else cv2.resize(face, (fw, fh), interpolation=cv2.INTER_AREA)
        a = f[..., 3:4].astype(np.float32) / 255
        shadow = np.zeros((sh, sw), np.float32)
        shadow[fy:fy + fh, fx:fx + fw] = a[..., 0]
        shadow = cv2.GaussianBlur(shadow, (0, 0), 3.0)
        rgb *= 1 - 0.35 * shadow[..., None]
        reg = rgb[fy:fy + fh, fx:fx + fw]
        reg[:] = f[..., :3].astype(np.float32) * a + reg * (1 - a)
    # o plástico fosco: um véu claro bem leve e um brilho largo, na diagonal
    yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
    sheen = np.exp(-(((xx / sw - 0.28) + (yy / sh - 0.22) * 0.7) ** 2) / 0.06) * 0.07
    veil = (0.04 + sheen)[..., None]
    rgb = rgb * (1 - veil) + 255 * veil
    return np.dstack([np.clip(rgb, 0, 255), shape * 255]).astype(np.uint8)


DRAWN_LIGHT = 0.5  # o quanto da luz do verde do modelo de desenho vai para as cartas
EDGE_COLOR = (226, 222, 212)  # a borda das cartas na lateral da pilha do desenho (o miolo claro do papel)


def card_canvas(face: np.ndarray | None) -> np.ndarray:
    """A carta sem sleeve (RGBA uint8, no espaço da sleeve, `SLEEVE`), para o desenho: a frente ocupa tudo, com os cantos
    redondos e um fio escuro em volta (o traço do desenho). Sem `face`, o verso escuro."""
    sw, sh = SLEEVE
    shape = _rounded(sw, sh, 0.045 * sw)
    if face is None:
        rgb = np.empty((sh, sw, 3), np.float32)
        rgb[:] = np.float32((40, 40, 48))
    else:
        f = face if face.shape[:2] == (sh, sw) else cv2.resize(face, (sw, sh), interpolation=cv2.INTER_AREA)
        a = f[..., 3:4].astype(np.float32) / 255
        rgb = f[..., :3].astype(np.float32) * a + np.float32((40, 40, 48)) * (1 - a)
    rim = np.clip(shape - cv2.erode(shape, np.ones((5, 5), np.uint8)), 0, 1)[..., None]
    rgb = rgb * (1 - 0.6 * rim) + np.float32((30, 26, 22)) * 0.6 * rim
    return np.dstack([np.clip(rgb, 0, 255), shape * 255]).astype(np.uint8)


def _envelope(L: np.ndarray, bg: np.ndarray, small: int = 4) -> np.ndarray:
    """A luz do fundo sem as sombras: o topo da luz do fundo em volta de cada ponto (a sombra é o que fica abaixo)."""
    h, w = L.shape
    sw, sh = max(1, w // small), max(1, h // small)
    sure = (bg > 0.8).astype(np.float32)
    s = cv2.resize(L * sure, (sw, sh), interpolation=cv2.INTER_AREA)
    wgt = cv2.resize(sure, (sw, sh), interpolation=cv2.INTER_AREA)
    v = np.where(wgt > 0.5, s / np.maximum(wgt, 1e-3), 0).astype(np.float32)
    v = cv2.dilate(v, np.ones((9, 9), np.uint8))
    num = cv2.GaussianBlur(v, (0, 0), 6)
    den = cv2.GaussianBlur((v > 0).astype(np.float32), (0, 0), 6)
    env = np.where(den > 1e-3, num / np.maximum(den, 1e-3), float(L.max()))
    return cv2.resize(env, (w, h), interpolation=cv2.INTER_LINEAR)


def unit_to(q: np.ndarray) -> np.ndarray:
    return cv2.getPerspectiveTransform(np.float32([[0, 0], [1, 0], [1, 1], [0, 1]]), np.float32(q))


class Model:
    """Um modelo pronto: o vídeo, as cores, a pilha e as puxadas de cada quadro (`modelo.json`)."""

    def __init__(self, folder: Path):
        from .video import probe

        self.dir = folder
        self.drawn = style_of(folder) == "desenho"
        self.meta = json.loads((folder / PREP / "modelo.json").read_text())
        self.info = probe(video_of(folder))
        self.keys = self.meta["keys"]
        self.piles = np.float32(self.meta["pile"])
        self.outline = np.float32(self.meta["outline"])
        self.short = min(self.info.width, self.info.height)
        rng = np.random.default_rng(5)
        W, H = SIZE
        self.grain = [cv2.resize(rng.normal(0, 2.2, (H // 2, W // 2)).astype(np.float32), (W, H),
                                 interpolation=cv2.INTER_LINEAR)[..., None] for _ in range(3)]
        # a pilha desenhada fica parada: o lugar dela é a mediana da pilha do modelo levada ao quadro do vídeo
        outs = [cv2.transform(self.piles[j].reshape(-1, 1, 2), self.transform(j)).reshape(4, 2) for j in range(len(self.piles))]
        self.pile = np.median(np.stack(outs), axis=0).astype(np.float32)
        self._stack = None
        # a sombra da pilha encostada na mesa: escura bem junto da base, sumindo em volta
        foot = np.zeros((H, W), np.float32)
        w, hgt = quad_size(self.pile)
        cv2.fillConvexPoly(foot, np.round(self.pile + np.float32([w * 0.01, hgt * (STACK + 0.012)])).astype(np.int32), 1.0)
        self.contact = 1 - 0.45 * cv2.GaussianBlur(foot, (0, 0), w * 0.025)

    def read(self, start: int):
        """Os quadros do modelo a partir de `start` (RGB, no tamanho dele)."""
        from .video import read_frames

        yield from read_frames(self.info, self.short, fps=READ_FPS, start=start / READ_FPS if start else None)

    def transform(self, k: int) -> np.ndarray:
        """A matriz (2×3) que leva o quadro k do modelo ao quadro do vídeo: a pilha em pé, no meio, `PILE_WIDTH` da largura."""
        W, H = SIZE
        q = self.piles[min(k, len(self.piles) - 1)]
        w = quad_size(q)[0]
        u, _ = _axes(q)
        ang = math.atan2(float(u[1]), float(u[0]))
        s = PILE_WIDTH * W / w
        c, sn = math.cos(-ang) * s, math.sin(-ang) * s
        R = np.float32([[c, -sn], [sn, c]])
        mid = q.mean(0)
        t = np.float32([W / 2, H * PILE_Y]) - R @ mid
        return np.hstack([R, t[:, None]]).astype(np.float32)

    def pile_out(self, k: int) -> np.ndarray:
        A = self.transform(k)
        return cv2.transform(self.piles[min(k, len(self.piles) - 1)].reshape(-1, 1, 2), A).reshape(4, 2)

    def layers(self, frame: np.ndarray, k: int, Hk: np.ndarray) -> dict:
        """O que o quadro k do modelo dá ao vídeo, já no quadro do vídeo: a mão (`alpha`, de 0 a 1, e a cor dela em
        `hand`, sem o verde e o rosa que vazam na borda) e a luz (`light`: a das cartas, tirada do verde, e a sombra do
        fundo, tirada do rosa, as duas macias). O verde e a lateral da pilha do modelo não entram: a pilha é desenhada
        limpa (`pile_layer`), e a borda dos blocos do vídeo da IA, ampliada, virava rebarba."""
        W, H = SIZE
        inv = np.linalg.inv(Hk)
        corners = cv2.perspectiveTransform(np.float32([[0, 0], [W, 0], [W, H], [0, H]]).reshape(-1, 1, 2), inv).reshape(-1, 2)
        th, tw = frame.shape[:2]
        x0, y0 = np.clip(np.floor(corners.min(0)).astype(int) - 8, 0, [tw - 1, th - 1])
        x1, y1 = np.clip(np.ceil(corners.max(0)).astype(int) + 8, [x0 + 1, y0 + 1], [tw, th])
        crop = frame[y0:y1, x0:x1]
        Hc = (Hk @ np.float64([[1, 0, x0], [0, 1, y0], [0, 0, 1]])).astype(np.float64)
        parts = lab(crop)
        ag, ap, L = matte(crop, self.keys, parts=parts)
        _, h, C = parts
        other = np.clip(1 - ag - ap, 0, 1)
        # a mão: começa na pele com luz, em pedaços grandes que vêm de fora da pilha do modelo (a beirada clara da lateral
        # dela, da cor da pele, fica toda lá dentro e piscava por cima da pilha desenhada), e cresce para tudo o que não é
        # carta nem fundo fora da pilha (o dedo dobrado e o lado da mão na sombra, que ficavam como buracos); dentro da
        # pilha, só a pele com luz (o dedo em cima da carta), para a lateral e as cartas desalinhadas não entrarem
        lo, hi = SKIN_HUE
        solid = other > 0.5
        lit = ((L > 30) & (h >= lo) & (h <= hi) & (C > 10) & solid).astype(np.uint8)
        lit = cv2.morphologyEx(lit, cv2.MORPH_OPEN, _ELLIPSE3)
        P = self.piles[min(k, len(self.piles) - 1)] - np.float32([x0, y0])
        U = cv2.perspectiveTransform(self.outline.reshape(-1, 1, 2), unit_to(P)).reshape(4, 2)
        zone = np.zeros(lit.shape, np.uint8)
        cv2.fillConvexPoly(zone, np.round(similar(U, 0, 0, 0, 1.04)).astype(np.int32), 1)
        # em cima da carta de cima, a mão é tudo o que não é verde (o lado de baixo do polegar, na sombra, também: a pele
        # com luz deixava ele de fora, e a borda saía serrilhada); só a faixa da lateral e das cartas desalinhadas, em
        # volta dela, fica com a pele com luz
        face = np.zeros(lit.shape, np.uint8)
        cv2.fillConvexPoly(face, np.round(similar(P, 0, 0, 0, 0.92)).astype(np.int32), 1)  # longe da linha da beirada
        border = (zone > 0) & (face == 0)
        n, lab_, st, _ = cv2.connectedComponentsWithStats(lit, 8)
        out_px = np.bincount(lab_[zone == 0].ravel(), minlength=n)
        big = [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= max(40, 0.002 * lit.size)
               and out_px[i] >= 0.15 * st[i, cv2.CC_STAT_AREA]]
        hand_m = np.zeros(lit.shape, np.uint8)
        if big:
            seeds = np.isin(lab_, big)
            grow = ((solid & ~border) | (lit > 0)).astype(np.uint8)
            _, lab2 = cv2.connectedComponents(grow, connectivity=8)
            keep = np.unique(lab2[seeds])
            hand_m = np.isin(lab2, keep[keep > 0]).astype(np.uint8)
            # os recortes pequenos da borda (o lado de baixo do dedo, na sombra) fechados, e os vãos por dentro também
            hand_m = fill_holes(cv2.morphologyEx(hand_m, cv2.MORPH_CLOSE, _ELLIPSE9))
            # na faixa da lateral, o dedo que atravessa a beirada da pilha (de um lado na carta, do outro fora) fica
            # inteiro: o lado de baixo dele, na sombra, não passava na regra da pele com luz e deixava um degrau ali
            bridge = (cv2.morphologyEx(hand_m, cv2.MORPH_CLOSE, _ELLIPSE41) > 0) & border
            hand_m = fill_holes(hand_m | bridge.astype(np.uint8))
        # o contorno da mão liso: a cor do vídeo da IA tem a metade da resolução e vem em blocos de 16 px, e a borda do
        # dedo na sombra (onde só a cor separa a pele da carta) saía em degraus que, ampliados, viravam dentes de uns
        # 35 px; o contorno vira uma curva macia, que passa por cima dos degraus e guarda a forma dos dedos
        shape = smooth_outline(hand_m, OUTLINE_SIGMA)
        hand = cv2.GaussianBlur(shape, (0, 0), 0.7)
        # onde o vídeo do modelo acaba (em cima e embaixo, com a tela mais alta que ele), a mão some aos poucos em vez de
        # ser cortada reta
        yy, xx = np.mgrid[y0:y1, x0:x1]
        edge_d = np.minimum(np.minimum(xx, tw - 1 - xx), np.minimum(yy, th - 1 - yy)).astype(np.float32)
        hand *= np.clip(edge_d / FEATHER, 0, 1)
        # a luz das cartas: o claro e o escuro do verde (a sombra da mão na carta), bem macia; sem verde perto, 1
        green = (ag > 0.6).astype(np.float32)
        lg = np.clip(L / max(1.0, self.keys["card_L"]), 0.5, 1.25)
        light = _spread(lg, green, 5.0)
        # a sombra das mãos e das cartas no fundo: a luz do rosa sobre a luz dele sem sombra, macia
        sure = (ap > 0.85).astype(np.float32)
        # a sombra da mão no rosa da IA é quase preta: na mesa, ela fica mais suave (senão o vão entre os dedos vira buraco)
        sh = np.clip(L / np.maximum(_envelope(L, ap), 1.0), 0.15, 1.0) ** 0.55
        shade = cv2.GaussianBlur(_spread(sh, sure, 2.5), (0, 0), 1.0)
        f = crop.astype(np.float32)
        # a cor da mão: o brilho do modelo (que tem a resolução cheia: as dobras, a unha, a sombra do lado de baixo) com a
        # cor da pele com luz em volta, macia. A cor do vídeo da IA tem a metade da resolução e, na borda do dedo, vem
        # misturada com o verde da carta e o rosa do fundo (o lado de baixo do polegar ficava verde-oliva)
        Y = f @ np.float32([0.299, 0.587, 0.114])
        ref = ((lit > 0) & (cv2.erode(hand_m, _ELLIPSE5) > 0)).astype(np.float32)
        if ref.sum() >= 50:
            ratio = f / np.maximum(Y, 8.0)[..., None]
            mean = (ratio * ref[..., None]).sum((0, 1)) / ref.sum()
            tint = np.dstack([_spread(ratio[..., c], ref, 12.0, float(mean[c])) for c in range(3)])
            f = Y[..., None] * tint
        else:  # sem pele com luz para medir: a pele tem o vermelho > verde > azul, e o que passa disso é o que vazou
            f[..., 1] = np.minimum(f[..., 1], f[..., 0])
            f[..., 2] = np.minimum(f[..., 2], f[..., 1])
        f = np.clip(f, 0, 255)
        out_a = cv2.warpPerspective(hand, Hc, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        out_l = cv2.warpPerspective(np.dstack([light, shade]).astype(np.float32), Hc, (W, H), flags=cv2.INTER_LINEAR,
                                    borderMode=cv2.BORDER_CONSTANT, borderValue=(1, 1))
        out_h = cv2.warpPerspective(f, Hc, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        return {"alpha": out_a, "light": out_l, "hand": out_h}

    def pile_layer(self, canvas: np.ndarray, color: tuple[int, int, int]) -> tuple[int, int, np.ndarray]:
        """A pilha desenhada, parada no lugar dela no quadro do vídeo (`self.pile`): as sleeves da lateral, uma em cima
        da outra (cada uma um pouco desalinhada, com o fio de luz na beirada), e a carta de cima (`canvas`, a sleeve com a
        frente). Devolve (x0, y0, RGBA pré-multiplicado, float32, a cobertura da carta de cima) do retângulo dela."""
        if self.drawn:  # sem sleeve: a lateral é a borda das cartas
            color = EDGE_COLOR
        if self._stack is None or self._stack[0] != color:
            self._stack = (color, self._draw_stack(color))
        x0, y0, stack = self._stack[1]
        out = stack.copy()
        sw, sh = SLEEVE
        rect = np.float32([[0, 0], [sw, 0], [sw, sh], [0, sh]])
        pm = canvas.astype(np.float32)
        pm[..., :3] *= pm[..., 3:4] / 255
        M = cv2.getPerspectiveTransform(rect, (self.pile - np.float32([x0, y0])).astype(np.float32))
        top = cv2.warpPerspective(pm, M, (out.shape[1], out.shape[0]), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        a = top[..., 3:4] / 255
        out[..., :3] = top[..., :3] + out[..., :3] * (1 - a)
        out[..., 3:4] = a + out[..., 3:4] * (1 - a)  # a cobertura de 0 a 1 (a cor já vem multiplicada por ela)
        return x0, y0, out, a

    def _draw_stack(self, color: tuple[int, int, int]) -> tuple[int, int, np.ndarray]:
        W, H = SIZE
        P = self.pile
        w, hgt = quad_size(P)
        drop = np.float32([0, hgt * STACK])
        allq = np.concatenate([P, P + drop])
        x0, y0 = np.maximum(np.floor(allq.min(0)).astype(int) - 24, 0)
        x1, y1 = np.minimum(np.ceil(allq.max(0)).astype(int) + 24, [W, H])
        out = np.zeros((y1 - y0, x1 - x0, 4), np.float32)
        sw, sh = SLEEVE[0] // 2, SLEEVE[1] // 2
        shape = _rounded(sw, sh, 0.034 * sw)
        rim = np.clip(shape - cv2.erode(shape, np.ones((3, 3), np.uint8)), 0, 1)
        rect = np.float32([[0, 0], [sw, 0], [sw, sh], [0, sh]])
        side = np.float32(color) * 0.8 + 20
        rng = np.random.default_rng(3)
        for j in range(LAYERS, 0, -1):  # de baixo para cima
            t = j / LAYERS
            q = P + drop * t + np.float32([rng.normal(0, w * 0.004), 0])
            M = cv2.getPerspectiveTransform(rect, (q - np.float32([x0, y0])).astype(np.float32))
            a = cv2.warpPerspective(shape, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)[..., None]
            r = cv2.warpPerspective(rim, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)[..., None]
            rgb = side * (0.62 + 0.3 * (1 - t)) + r * 34  # mais escura embaixo, com o fio de luz na beirada
            out[..., :3] = rgb * a + out[..., :3] * (1 - a)
            out[..., 3:4] = a + out[..., 3:4] * (1 - a)
        return x0, y0, out

    def compose(self, lay: dict, pile: tuple, moving: list, bg: np.ndarray, k: int) -> np.ndarray:
        """O quadro do vídeo: o fundo com as sombras do modelo, a pilha desenhada (`pile`, de `pile_layer`) e a carta que
        sai (`moving`: [(sleeve RGBA, [quads do obturador aberto])]), as duas com a luz do verde, e a mão do modelo por
        cima."""
        W, H = SIZE
        light = lay["light"]
        if self.drawn:  # o sombreado do verde do desenho é carregado (a carta levantada ficava escura): a metade
            light = np.dstack([1 + (light[..., 0] - 1) * DRAWN_LIGHT, light[..., 1]])
        out = bg * light[..., 1:2]
        x0, y0, layer, face = pile
        ph, pw = layer.shape[:2]
        x1, y1 = min(W, x0 + pw), min(H, y0 + ph)
        layer, face = layer[:y1 - y0, :x1 - x0], face[:y1 - y0, :x1 - x0]
        # a carta de cima recebe a sombra da mão (só escurece); a lateral da pilha fica com a luz dela, parada
        g = 1 + (np.clip(light[y0:y1, x0:x1, 0:1], 0.4, 1.0) - 1) * face
        a = layer[..., 3:4]
        region = out[y0:y1, x0:x1]
        region *= 1 - a
        region += layer[..., :3] * g
        sw, sh = SLEEVE
        rect = np.float32([[0, 0], [sw, 0], [sw, sh], [0, sh]])
        for canvas, quads in moving:
            allq = np.concatenate(quads)
            cx0, cy0 = np.maximum(np.floor(allq.min(0)).astype(int) - 2, 0)
            cx1, cy1 = np.minimum(np.ceil(allq.max(0)).astype(int) + 2, [W, H])
            if cx1 <= cx0 or cy1 <= cy0:
                continue
            pm = canvas.astype(np.float32)
            pm[..., :3] *= pm[..., 3:4] / 255
            acc = np.zeros((cy1 - cy0, cx1 - cx0, 4), np.float32)
            for q in quads:
                M = cv2.getPerspectiveTransform(rect, (np.float32(q) - np.float32([cx0, cy0])).astype(np.float32))
                acc += cv2.warpPerspective(pm, M, (cx1 - cx0, cy1 - cy0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            if len(quads) > 1:
                acc /= len(quads)
            al = acc[..., 3:4] / 255
            g = light[cy0:cy1, cx0:cx1, 0:1]
            region = out[cy0:cy1, cx0:cx1]
            region *= 1 - al
            region += acc[..., :3] * np.minimum(g, 1.0) + al * np.maximum(g - 1.0, 0) * (255 * SPEC)
        # a borda da mão: macia e depois firme de novo, aqui, na resolução do vídeo (ampliada, ela vinha em degraus)
        ah = cv2.GaussianBlur(lay["alpha"], (0, 0), 1.6)
        ah = np.clip((ah - 0.5) * 2.2 + 0.5, 0, 1)[..., None]
        out *= 1 - ah
        out += lay["hand"] * ah
        if not self.drawn:  # o grão da câmera: o desenho é liso
            out += self.grain[k % 3]
        return np.clip(out, 0, 255).astype(np.uint8)

    def render(self, plan: list[dict], faces: list[np.ndarray | None], color: tuple[int, int, int], bg: np.ndarray,
               shutter: float = 0.5):
        """Os quadros do vídeo, na ordem do roteiro (`plan`). `faces[i]`: a frente da carta i da lista (RGBA, `FACE`);
        `bg`: o fundo (RGB float32, do tamanho do vídeo). Num corte, a mão e a luz do modelo cruzam por `FADE` quadros; a
        pilha não muda (é desenhada)."""
        canvases: dict[int, np.ndarray] = {}
        piles: dict[int, tuple] = {}

        def canvas(i: int) -> np.ndarray:
            if i not in canvases:
                if len(canvases) > 4:
                    canvases.pop(next(iter(canvases)))
                face = faces[i] if 0 <= i < len(faces) else None
                canvases[i] = card_canvas(face) if self.drawn else sleeve_canvas(face, color)
            return canvases[i]

        def pile(i: int) -> tuple:
            if i not in piles:
                piles.clear()
                piles[i] = self.pile_layer(canvas(i), color)
            return piles[i]

        table = bg * self.contact[..., None]  # o fundo com a sombra da pilha encostada nele
        flicks = self.meta["flicks"]
        reader, at = None, None
        prev_lay, fade_from, fade_left = None, None, 0
        prev_move = None
        light_state = None  # a luz do quadro anterior (para a média no tempo)
        for e in plan:
            k = e["k"]
            if reader is None or at != k:
                reader = self.read(k)
            frame = next(reader, None)
            at = k + 1
            if frame is None:
                raise ValueError("O vídeo do modelo acabou antes do roteiro.")
            # o quadro do modelo preso na pilha desenhada: a pilha dele cai em cima dela, e a mão anda junto
            Hk = self._to_pile(k) @ np.vstack([self.transform(k), [0, 0, 1]]).astype(np.float64)
            lay = self.layers(frame, k, Hk)
            if e.get("cut") and prev_lay is not None:
                fade_from, fade_left = prev_lay, FADE
            if fade_left > 0 and fade_from is not None:
                w = fade_left / (FADE + 1)
                lay = {key: lay[key] * (1 - w) + fade_from[key] * w for key in lay}
                fade_left -= 1
            prev_lay = lay
            if light_state is not None:
                lay = {**lay, "light": light_state * 0.55 + lay["light"] * 0.45}
            light_state = lay["light"]
            moving = []
            move = None
            if e.get("move") is not None:
                q = np.float32(flicks[e["flick"]]["quads"][str(k)])
                move = cv2.perspectiveTransform(q.reshape(-1, 1, 2), Hk).reshape(4, 2)
                quads = [move]
                if prev_move is not None:  # o borrão: a carta em vários pontos do obturador aberto
                    dist = float(np.abs(move - prev_move).max())
                    steps = 1 if dist < 4 else min(12, int(dist / 8) + 2)
                    quads = [prev_move + (move - prev_move) * (1 - shutter * j / max(1, steps - 1)) for j in range(steps)]
                moving.append((canvas(e["move"]), quads))
            prev_move = move
            yield self.compose(lay, pile(e["top"]), moving, table, k)

    def _to_pile(self, k: int) -> np.ndarray:
        """A homografia que leva a pilha do modelo no quadro do vídeo (`pile_out(k)`) à pilha desenhada (`self.pile`): a
        mão e a carta puxada andam junto com a pilha desenhada, mesmo onde a pilha do modelo balança um pouco."""
        return cv2.getPerspectiveTransform(self.pile_out(k).astype(np.float32), self.pile.astype(np.float32)).astype(np.float64)


_ELLIPSE3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
_ELLIPSE5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
_ELLIPSE7 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
_ELLIPSE9 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
_ELLIPSE41 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41))
OUTLINE_SIGMA = 8.0  # px do modelo: o quanto o contorno da mão é alisado ao longo dele (os blocos da cor têm até 16 px)
STACK = 0.075  # a altura da lateral da pilha, em fração da altura da carta de cima (a câmera vê a frente das sleeves)
LAYERS = 14  # as sleeves que aparecem na lateral


def _spread(values: np.ndarray, weight: np.ndarray, sigma: float, fill: float = 1.0) -> np.ndarray:
    """`values` onde `weight` vale, espalhado (a média ponderada em volta) para onde não vale; longe de tudo, `fill`."""
    num = cv2.GaussianBlur(values * weight, (0, 0), sigma)
    den = cv2.GaussianBlur(weight, (0, 0), sigma)
    return np.where(den > 0.05, num / np.maximum(den, 1e-4), fill).astype(np.float32)


def smooth_outline(mask: np.ndarray, sigma: float, pad: int = 40) -> np.ndarray:
    """A máscara (0 ou 1) com o contorno liso, de 0 a 1 com a borda suave: cada contorno de fora vira uma curva macia (a
    média dos pontos vizinhos ao longo dele, `sigma` px) e é redesenhado com antisserrilhado. Os degraus somem, e a forma
    fica (a ponta de um dedo encolhe uns sigma²/2R px). A beirada da imagem não conta como contorno (a máscara é
    estendida antes)."""
    m = cv2.copyMakeBorder((mask > 0).astype(np.uint8), pad, pad, pad, pad, cv2.BORDER_REPLICATE)
    contours, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    out = np.zeros(m.shape, np.uint8)
    r = max(1, int(round(3 * sigma)))
    kern = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    kern /= kern.sum()
    polys = []
    for c in contours:
        pts = c.reshape(-1, 2).astype(np.float64)
        if len(pts) > 2 * r + 1:  # a curva fechada: a média circular
            wrap = np.concatenate([pts[-r:], pts, pts[:r]])
            pts = np.stack([np.convolve(wrap[:, 0], kern, mode="valid"), np.convolve(wrap[:, 1], kern, mode="valid")], 1)
        polys.append(np.round(pts * 16).astype(np.int32))
    if polys:
        cv2.fillPoly(out, polys, 255, lineType=cv2.LINE_AA, shift=4)
    return out[pad:-pad, pad:-pad].astype(np.float32) / 255


def fill_holes(m: np.ndarray) -> np.ndarray:
    """A máscara com os buracos fechados (o escuro no meio da mão)."""
    h, w = m.shape
    pad = np.zeros((h + 2, w + 2), np.uint8)
    pad[1:-1, 1:-1] = m > 0
    flood = pad.copy()
    cv2.floodFill(flood, np.zeros((h + 4, w + 4), np.uint8), (0, 0), 1)
    return ((pad > 0) | (flood == 0))[1:-1, 1:-1].astype(np.uint8)


# --- os modelos guardados ------------------------------------------------------------------------------
# Cada modelo fica em data/modelos/<id>/: o vídeo (`video.<ext>`), o `info.json` (o nome e se é só do administrador), o
# `poster.jpg` (um quadro, para a lista) e, depois do primeiro uso, o `preparo/modelo.json`.

MODEL_ID = re.compile(r"m\d{1,6}")
VIDEO_TYPES = (".mp4", ".mov", ".m4v", ".webm")
MAX_BYTES = 80 * 1024 * 1024
MAX_SECONDS = 90


def models_dir(settings) -> Path:
    return settings.data_dir / FOLDER


def model_dir(settings, mid: str) -> Path:
    """A pasta do modelo `mid` (como "m1"). LookupError: o modelo não existe."""
    if not MODEL_ID.fullmatch(str(mid or "")):
        raise LookupError("Modelo não encontrado.")
    folder = models_dir(settings) / str(mid)
    if not (folder / "info.json").exists():
        raise LookupError("Modelo não encontrado.")
    return folder


def video_of(folder: Path) -> Path:
    found = sorted(p for p in folder.glob("video.*") if p.suffix.lower() in VIDEO_TYPES)
    if not found:
        raise LookupError("O vídeo do modelo sumiu: envie o modelo de novo.")
    return found[0]


STYLES = ("realista", "desenho")  # o estilo do vídeo da exportação em que o modelo entra


def style_of(folder: Path) -> str:
    """O estilo do modelo: "desenho" (as mãos de um desenho animado, no estilo desenho da exportação) ou "realista"."""
    try:
        style = json.loads((folder / "info.json").read_text()).get("style")
    except (OSError, ValueError):
        return "realista"
    return style if style in STYLES else "realista"


def ready(folder: Path) -> bool:
    p = folder / PREP / "modelo.json"
    if not p.exists():
        return False
    try:
        return json.loads(p.read_text()).get("version") == VERSION
    except ValueError:
        return False


def list_models(settings, admin: bool = False, style: str | None = None) -> list[dict]:
    """Os modelos em chroma key, do mais novo para o mais antigo: {"id", "name", "private", "ready", "created_at",
    "poster", "style"}. O modelo "só para mim" aparece só para o administrador (`admin`); `style`: só os desse estilo."""
    root = models_dir(settings)
    out = []
    for folder in root.iterdir() if root.exists() else []:
        if not MODEL_ID.fullmatch(folder.name) or not (folder / "info.json").exists():
            continue
        try:
            info = json.loads((folder / "info.json").read_text())
        except ValueError:
            continue
        if info.get("private") and not admin:
            continue
        if style is not None and style_of(folder) != style:
            continue
        out.append({"id": folder.name, "name": info.get("name") or f"Modelo {folder.name[1:]}",
                    "private": bool(info.get("private")), "ready": ready(folder), "created_at": info.get("created_at"),
                    "poster": (folder / "poster.jpg").exists(), "style": style_of(folder)})
    return sorted(out, key=lambda m: int(m["id"][1:]), reverse=True)


def check_template(path: Path) -> dict:
    """Confere o vídeo enviado como modelo antes de guardar: a duração e as duas cores com a pilha no meio do primeiro
    quadro. Devolve o primeiro quadro (para a capa) e as cores. ValueError com o que falta."""
    from .video import probe, read_frames

    try:
        info = probe(path)
    except SystemExit:
        raise ValueError("Não deu para abrir o vídeo: envie um MP4, MOV ou WebM.") from None
    if info.duration < 2 or info.duration > MAX_SECONDS:
        raise ValueError(f"O modelo precisa ter entre 2 e {MAX_SECONDS} segundos.")
    first = next(read_frames(info, min(info.width, info.height, 720)), None)
    if first is None:
        raise ValueError("Não deu para ler o vídeo do modelo.")
    keys = find_keys(first)
    k = min(1.0, WORK / min(first.shape[:2]))
    small = cv2.resize(first, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else first
    if pile_component(masks(small, keys)["G"]) is None:
        raise ValueError("Não achei a pilha de cartas no meio do primeiro quadro: ela precisa estar sozinha, no meio.")
    return {"frame": first, "keys": keys}


def add_model(settings, data: bytes, name: str | None, suffix: str = ".mp4", style: str | None = None) -> dict:
    """Guarda um modelo novo (o vídeo enviado pelo administrador) e devolve o item da lista. `style`: "desenho" para as
    mãos de um desenho animado (entram no estilo desenho da exportação). ValueError: o vídeo não serve (com o que
    falta)."""
    import uuid

    from PIL import Image

    from . import db

    if not data:
        raise ValueError("Escolha o vídeo do modelo.")
    if len(data) > MAX_BYTES:
        raise ValueError(f"Vídeo grande demais (máximo {MAX_BYTES // (1024 * 1024)} MB).")
    suffix = suffix.lower() if suffix.lower() in VIDEO_TYPES else ".mp4"
    root = models_dir(settings)
    root.mkdir(parents=True, exist_ok=True)
    tmp = root / f".novo-{uuid.uuid4().hex}{suffix}"
    tmp.write_bytes(data)
    try:
        got = check_template(tmp)
        used = [int(p.name[1:]) for p in root.iterdir() if MODEL_ID.fullmatch(p.name)]
        num = max(used, default=0) + 1
        folder = root / f"m{num}"
        folder.mkdir()
        tmp.replace(folder / f"video{suffix}")
    finally:
        tmp.unlink(missing_ok=True)
    frame = got["frame"]
    im = Image.fromarray(frame)
    im.thumbnail((480, 480))
    im.save(folder / "poster.jpg", quality=85)
    name = " ".join((name or "").split())[:40] or f"Modelo {num}"
    info = {"name": name, "private": False, "created_at": db.now()}
    if style == "desenho":
        info["style"] = "desenho"
    (folder / "info.json").write_text(json.dumps(info))
    return next(m for m in list_models(settings, admin=True) if m["id"] == folder.name)


def update_model(settings, mid: str, name: str | None = None, private: bool | None = None, style: str | None = None) -> dict:
    """Muda o nome que a página mostra, deixa o modelo só para o administrador ou muda o estilo em que ele entra (o
    desenho prepara o modelo de outro jeito: o preparo de antes sai)."""
    folder = model_dir(settings, mid)
    info = json.loads((folder / "info.json").read_text())
    if style in STYLES and style != style_of(folder):
        info["style"] = style
        shutil.rmtree(folder / PREP, ignore_errors=True)
    if name is not None:
        info["name"] = " ".join(name.split())[:40] or f"Modelo {mid[1:]}"
    if private is not None:
        info["private"] = bool(private)
    (folder / "info.json").write_text(json.dumps(info))
    return next(m for m in list_models(settings, admin=True) if m["id"] == mid)


def delete_model(settings, mid: str) -> None:
    shutil.rmtree(model_dir(settings, mid))


def prepare(folder: Path, progress=lambda p, m="": None) -> Path:
    """Prepara o modelo (uma vez; `analyze`) e devolve a pasta do preparo."""
    if not ready(folder):
        analyze(video_of(folder), folder / PREP, progress, drawn=style_of(folder) == "desenho")
    return folder / PREP
