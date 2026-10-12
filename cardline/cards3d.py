"""Cartas em 2,5D para a capa do vídeo: a imagem oficial vira um cartão com espessura e levemente estufado, que
balança devagar em perspectiva. Pouco 3D, de propósito: a carta continua fácil de reconhecer.

Cada quadro gira o cartão (guinada, arfagem e o giro no plano), projeta os cantos com uma perspectiva suave e
desenha, de trás para a frente: a borda (o contorno da frente repetido na direção da profundidade, mais escuro
atrás), a frente (a imagem deformada para os cantos projetados) com uma luz que muda com o giro e um reflexo que
passa pela carta conforme ela vira (arco-íris na foil).
"""

from __future__ import annotations

import math
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw

THICKNESS = 0.06  # espessura, em frações da largura: bem mais grossa que uma carta de verdade ("gordinha")
CORNER = 0.05  # raio do canto arredondado, em frações da largura
DISTANCE = 3.2  # distância da câmera, em alturas da carta: perspectiva leve
LIGHT = np.array([-0.45, -0.55, -1.0]) / np.linalg.norm([-0.45, -0.55, -1.0])  # luz vinda de cima, à esquerda


def _rotation(yaw: float, pitch: float, roll: float) -> np.ndarray:
    """Rotação (graus) em torno de y (guinada), x (arfagem) e z (no plano), nessa ordem."""
    y, p, r = (math.radians(v) for v in (yaw, pitch, roll))
    ry = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    rx = np.array([[1, 0, 0], [0, math.cos(p), -math.sin(p)], [0, math.sin(p), math.cos(p)]])
    rz = np.array([[math.cos(r), -math.sin(r), 0], [math.sin(r), math.cos(r), 0], [0, 0, 1]])
    return rz @ rx @ ry


@lru_cache(maxsize=16)
def _diagonal(w: int, h: int) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    return (xx / w + 0.55 * yy / h) / 1.55


@lru_cache(maxsize=16)
def _bulge(w: int, h: int) -> np.ndarray:
    """O sombreado que estufa a carta: o meio um pouco mais claro que as bordas."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r2 = ((xx / w - 0.5) / 0.5) ** 2 + ((yy / h - 0.5) / 0.5) ** 2
    return (1.04 - 0.11 * r2)[..., None]


class Card3D:
    """Uma carta pronta para ser desenhada em qualquer pose, com `width` pixels de largura (na pose de frente)."""

    def __init__(self, img: Image.Image, width: float, foil: bool = False):
        img = img.convert("RGBA")
        self.width = float(width)
        self.height = self.width * img.height / img.width
        self.foil = foil
        # a fonte fica um pouco maior que o tamanho na tela: a deformação sempre reduz um pouco (fica nítida)
        src_w = max(8, round(self.width * 1.2))
        src_h = max(8, round(src_w * img.height / img.width))
        img = img.resize((src_w, src_h), Image.LANCZOS)
        mask = Image.new("L", (src_w * 4, src_h * 4), 0)  # canto arredondado (o JPG de Magic vem com canto branco)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, src_w * 4 - 1, src_h * 4 - 1], radius=CORNER * src_w * 4, fill=255)
        alpha = np.minimum(np.asarray(img.getchannel("A")), np.asarray(mask.resize((src_w, src_h), Image.LANCZOS)))
        rgb = np.asarray(img.convert("RGB")).astype(np.float32) * _bulge(src_w, src_h)
        # relevo nas bordas, como um travesseiro: a borda virada para a luz (em cima, à esquerda) clareia e a oposta
        # escurece; junto com o meio mais claro, a carta parece estufada
        soft = cv2.GaussianBlur(alpha.astype(np.float32) / 255, (0, 0), 0.03 * src_w)
        gx, gy = cv2.Sobel(soft, cv2.CV_32F, 1, 0), cv2.Sobel(soft, cv2.CV_32F, 0, 1)
        relief = gx * 0.6 + gy * 0.8
        rgb *= 1 + 0.45 * (relief / max(1e-6, float(np.abs(relief).max())))[..., None]
        self.src = np.dstack([rgb.clip(0, 255), alpha.astype(np.float32)])  # RGBA em float
        # a cor da borda: a média da moldura da carta, escurecida (é o "miolo" do cartão)
        ring = np.zeros((src_h, src_w), bool)
        k = max(2, round(0.03 * src_w))
        ring[:k], ring[-k:], ring[:, :k], ring[:, -k:] = True, True, True, True
        ring &= alpha > 200
        border = rgb[ring].mean(axis=0) if ring.any() else np.array([60.0, 60.0, 70.0])
        self.edge = (border * 0.45 + np.array([70.0, 72.0, 82.0]) * 0.4).astype(np.float32)  # visível no escuro
        self.src_size = (src_w, src_h)

    def _shine(self, yaw: float) -> np.ndarray:
        """A frente com o reflexo: uma faixa diagonal que atravessa a carta conforme ela vira."""
        diag = _diagonal(*self.src_size)
        center = 0.5 - 1.9 * math.sin(math.radians(yaw))
        band = np.exp(-(((diag - center) / 0.12) ** 2)) * 0.32
        out = self.src.copy()
        if self.foil:  # na foil, o reflexo é um arco-íris que corre junto com o giro
            hue = ((diag * 1.4 + yaw / 60) % 1.0 * 180).astype(np.uint8)
            hsv = np.dstack([hue, np.full_like(hue, 128), np.full_like(hue, 255)])
            tint = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB).astype(np.float32)
        else:
            tint = np.float32(255)
        out[..., :3] += (tint - out[..., :3]) * band[..., None]
        return out

    def render(self, yaw: float = 0.0, pitch: float = 0.0, roll: float = 0.0,
               scale: float = 1.0) -> tuple[np.ndarray, tuple[float, float]]:
        """O cartão na pose pedida: o sprite RGBA (uint8) e onde fica o centro da carta dentro dele."""
        w, h = self.width * scale, self.height * scale
        rot = _rotation(yaw, pitch, roll)
        corners = np.array([[-w / 2, -h / 2, 0], [w / 2, -h / 2, 0], [w / 2, h / 2, 0], [-w / 2, h / 2, 0]]) @ rot.T
        dist = DISTANCE * h
        quad = corners[:, :2] * (dist / (dist + corners[:, 2:3]))
        back = np.array([0, 0, THICKNESS * w]) @ rot.T  # o centro do verso: a borda aparece nessa direção
        depth = back[:2] * (dist / (dist + back[2]))
        blur, drop = 0.035 * w, 0.03 * h  # a sombra embaixo da carta, que a solta do fundo
        pad = 4 + np.abs(depth).max() + 3 * blur + drop
        x0, y0 = quad.min(axis=0) - pad
        x1, y1 = quad.max(axis=0) + pad
        size = (int(math.ceil(x1 - x0)), int(math.ceil(y1 - y0)))
        dst = (quad - [x0, y0]).astype(np.float32)
        src_w, src_h = self.src_size
        m = cv2.getPerspectiveTransform(np.float32([[0, 0], [src_w, 0], [src_w, src_h], [0, src_h]]), dst)
        face = self._shine(yaw)
        face[..., :3] *= face[..., 3:4] / 255  # pré-multiplicado: a deformação não escurece a borda
        face = cv2.warpPerspective(face, m, size, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        normal = np.array([0, 0, -1.0]) @ rot.T  # a luz muda com o giro: o lado virado para ela fica mais claro
        face[..., :3] *= 1 + 0.9 * (float(normal @ LIGHT) - float(np.array([0, 0, -1.0]) @ LIGHT))
        # a borda: o contorno da frente repetido na direção do verso, de trás para a frente, cada vez mais claro
        # (num canal só: cobertura e luz; a cor entra uma vez no fim)
        steps = min(6, max(1, math.ceil(np.abs(depth).max())))  # passos de até ~1,5 px: a borda fica contínua
        alpha = face[..., 3]
        cover = np.zeros(alpha.shape, np.float32)
        light = np.zeros(alpha.shape, np.float32)
        for k in range(steps, 0, -1):
            dx, dy = depth * k / steps
            shifted = cv2.warpAffine(alpha, np.float32([[1, 0, dx], [0, 1, dy]]), size, flags=cv2.INTER_LINEAR)
            shifted *= 1 / 255
            keep = 1 - shifted
            light *= keep
            light += shifted * np.float32(0.7 + 0.5 * (1 - k / steps))
            cover *= keep
            cover += shifted
        a = alpha[..., None] * np.float32(1 / 255)
        rgb = light[..., None] * self.edge  # pré-multiplicado
        rgb *= 1 - a
        rgb += face[..., :3]
        total = cover * (1 - a[..., 0]) + a[..., 0]
        shadow = cv2.GaussianBlur(cv2.warpAffine(total, np.float32([[1, 0, 0], [0, 1, drop]]), size), (0, 0), blur)
        opacity = total + shadow * 0.5 * (1 - total)  # sombra preta: só a opacidade muda
        np.divide(rgb, np.maximum(opacity, 1e-4)[..., None], out=rgb)
        out = np.empty((size[1], size[0], 4), np.uint8)
        out[..., :3] = rgb.clip(0, 255)
        out[..., 3] = (opacity * 255).clip(0, 255)
        return out, (-x0, -y0)
