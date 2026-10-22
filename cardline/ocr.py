"""O OCR do cardline (RapidOCR, extra `ocr`), comum a quem lê texto na carta: o rodapé de Magic (`footer`), o título nos
buracos da pilha (`pile`) e o idioma pelo título (`titlelang`). Onde o texto fica na carta é do jogo (`games.Game.title_band`);
aqui fica o motor, a leitura de uma faixa e a comparação do texto lido com os nomes do catálogo.
"""

from __future__ import annotations

import difflib
import unicodedata

import cv2
import numpy as np

THREADS = 2  # o OCR, sem limite, abre uma thread por núcleo e disputa a CPU com o resto da pipeline


class Unavailable(RuntimeError):
    """O OCR não está instalado (`uv sync --extra ocr`)."""


_engine = None


def engine():
    global _engine
    if _engine is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
        except ImportError as e:
            raise Unavailable("o OCR precisa do extra: uv sync --extra ocr") from e
        # o limite vai no global: no RapidOCR 1.4.4, o global (-1, todos os núcleos) passa por cima do `det_`/`rec_`/`cls_`
        # de cada modelo (com os três em 2, o OCR usava 13 núcleos em média; com o global, 2, e o mesmo texto)
        _engine = RapidOCR(intra_op_num_threads=THREADS, inter_op_num_threads=1)
    return _engine


def read_band(crop: np.ndarray, band: tuple[float, float, float, float]) -> str:
    """O texto de uma faixa da carta endireitada (RGB): y0, y1, x0, x1 em frações. As palavras saem da esquerda para a direita:
    o OCR ordena as caixas de cima para baixo, e numa linha um pouco torta "Cryptic" vinha depois de "Serpent"."""
    h, w = crop.shape[:2]
    y0, y1, x0, x1 = band
    gray = cv2.cvtColor(crop[int(h * y0):int(h * y1), int(w * x0):int(w * x1)], cv2.COLOR_RGB2GRAY)
    big = cv2.resize(cv2.createCLAHE(2.0, (8, 8)).apply(gray), None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    boxes = engine()(cv2.cvtColor(big, cv2.COLOR_GRAY2BGR), use_cls=False)[0] or []
    return " ".join(r[1] for r in sorted(boxes, key=lambda r: min(p[0] for p in r[0])))


def read_lines(crop: np.ndarray, band: tuple[float, float, float, float]) -> list[str]:
    """As linhas de texto de uma faixa da carta endireitada (RGB), de cima para baixo, cada uma com as palavras da esquerda para a
    direita: numa faixa alta, o título não se mistura com o que está acima e abaixo dele."""
    h, w = crop.shape[:2]
    y0, y1, x0, x1 = band
    gray = cv2.cvtColor(crop[int(h * y0):int(h * y1), int(w * x0):int(w * x1)], cv2.COLOR_RGB2GRAY)
    big = cv2.resize(cv2.createCLAHE(2.0, (8, 8)).apply(gray), None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    boxes = engine()(cv2.cvtColor(big, cv2.COLOR_GRAY2BGR), use_cls=False)[0] or []
    lines: list[list] = []
    for pts, text, _ in sorted(boxes, key=lambda r: np.mean([p[1] for p in r[0]])):
        cy, height = np.mean([p[1] for p in pts]), max(p[1] for p in pts) - min(p[1] for p in pts)
        if lines and abs(cy - lines[-1][0]) < 0.5 * max(height, 1):
            lines[-1][1].append((min(p[0] for p in pts), text))
        else:
            lines.append([cy, [(min(p[0] for p in pts), text)]])
    return [" ".join(t for _, t in sorted(words)) for _, words in lines]


def norm_name(name: str) -> str:
    """O nome para comparar com o texto lido: só letras e números, sem acento, da face da frente."""
    face = name.split(" // ")[0]
    return "".join(ch for ch in unicodedata.normalize("NFKD", face).encode("ascii", "ignore").decode().lower() if ch.isalnum())


def likeness(text: str, name: str) -> float:
    """O quanto o texto lido parece o nome (0 a 1), na ordem das letras: a ordem das palavras também conta ("Cryptic
    Serpent" contra "Serpente Críptica")."""
    key = norm_name(text)
    return difflib.SequenceMatcher(None, key, norm_name(name)).ratio() if key else 0.0


def name_of(text: str, names: dict[str, str]) -> tuple[str, float, float] | None:
    """O nome de carta (de `names`, nome normalizado → nome) mais parecido com o texto lido: (nome, semelhança, folga sobre
    o segundo mais parecido)."""
    key = norm_name(text)
    if len(key) < 4:
        return None
    near = sorted(((difflib.SequenceMatcher(None, key, k).ratio(), n) for k, n in names.items() if abs(len(k) - len(key)) <= 4),
                  reverse=True)[:2]
    if not near:
        return None
    return near[0][1], near[0][0], near[0][0] - (near[1][0] if len(near) > 1 else 0.0)
