"""Vídeo com overlay: etiqueta de preço em cada carta revelada e o total do booster acumulando.

Elementos (desenhados com Pillow e mesclados no frame com numpy):
  * HUD no topo: booster atual, cartas reveladas, total animado e um slot por carta com a cor da raridade;
  * etiqueta da carta (raridade, foil, nome, preço) ancorada logo abaixo da carta, com pop-in;
  * "+US$ x" voando da etiqueta até o total;
  * capa no começo (primeiro frame congelado): o booster e o valor pago entram, e o booster voa para o painel;
  * resumo no fim (frame congelado): cartas ordenadas por valor e o total.
"""

from __future__ import annotations

import base64
import colorsys
import io
import math
import itertools
import json
import re
import subprocess
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import audio, db, games, rarity
from .cards3d import Card3D
from .config import Settings
from .logo import CORNERS
from .money import Money
from .scan import Progress
from .video import VideoWriter, ffmpeg_exe, probe, read_frames

FPS = 30
FONTS = Path(__file__).parent / "assets" / "fonts"
SS = 2  # supersampling dos sprites, para bordas suaves

PANEL = (12, 17, 38, 220)
GOLD = (242, 193, 78, 255)
WHITE = (255, 255, 255, 255)
MUTED = (178, 188, 214, 255)
DIM = (255, 255, 255, 46)
INK = (14, 18, 34, 255)  # texto escuro sobre uma cor clara (selo da raridade, ícone do set)
OUTLINE = (10, 12, 22, 255)  # o contorno do texto no estilo sem caixa

POP_IN = 0.35  # duração das animações, em segundos
FADE_OUT = 0.25
FLY = 0.75
COUNT_UP = 0.5
PULSE = 0.3
INTRO_IN = 0.6  # entrada da capa
INTRO_OUT = 0.6  # saída da capa: o booster voa até o lugar do ícone no painel
HUD_IN = 0.35  # sem capa, o painel entra deslizando
LIST_SHOW = 3.4  # segundos que o cartão de uma lista fica na tela depois da etiqueta
LIST_BAR = 0.8  # a barra da lista sobe nesse tempo
LIST_FADE = 0.3
CHASE_EXTRA = 1.0  # segundos a mais de capa quando ela mostra as cartas mais valiosas (para dar tempo de ver)
CHASE_POP = 0.45  # entrada de cada carta da capa
CHASE_BIG = 1.12  # a carta mais valiosa fica no meio, um pouco maior
LOGO_SIZE = 110  # lado maior do logo, em px num vídeo de 1080 no lado menor: cabe ao lado do painel do topo
LOGO_MARGIN = 20


@lru_cache(maxsize=None)
def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / f"Poppins-{weight}.ttf"), size)


def rgba(hex_color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha


def price_color(usd: float | None) -> tuple[int, int, int, int]:
    if usd is None or usd < 1:
        return WHITE
    if usd < 5:
        return rgba("#5BE49B")
    if usd < 20:
        return rgba("#F5C542")
    return rgba("#FF7AB6")


DEFAULT_COLORS = {"panel": "#0C1126", "accent": "#F2C14E", "text": "#FFFFFF"}  # as cores que dá para trocar
HEX = re.compile(r"#?[0-9A-Fa-f]{6}")


def parse_colors(value: dict | str | None) -> dict[str, str | bool] | None:
    """O estilo do overlay: as cores {"panel", "accent", "text"} em #RRGGBB (ou "RRGGBB,RRGGBB,RRGGBB", nessa ordem) e,
    se ligados, `"glass": true` (o vidro líquido), `"minimal": true` (sem caixa: só os valores, com contorno) e
    `"backdrop": "site"` (o fundo de cartas do site na capa e no resumo; na forma de texto, as palavras "vidro",
    "simples" e "fundo" depois das cores). Vidro e sem caixa são jeitos de desenhar o painel: com os dois, fica o sem
    caixa. None quando é tudo o padrão (ou não veio); ValueError quando uma cor não é cor."""
    if not value:
        return None
    flags: dict[str, str | bool] = {}
    if isinstance(value, str):
        parts = [p.strip() for p in value.split(",")]
        extra, parts = parts[len(DEFAULT_COLORS):], parts[:len(DEFAULT_COLORS)]
        if len(parts) != len(DEFAULT_COLORS) or any(e not in ("vidro", "simples", "fundo") for e in extra):
            raise ValueError("Informe as três cores do overlay: fundo, destaque e texto.")
        value = dict(zip(DEFAULT_COLORS, parts))
        if "simples" in extra:
            flags["minimal"] = True
        elif "vidro" in extra:
            flags["glass"] = True
        if "fundo" in extra:
            flags["backdrop"] = "site"
    else:
        if value.get("minimal"):
            flags["minimal"] = True
        elif value.get("glass"):
            flags["glass"] = True
        if value.get("backdrop") == "site":
            flags["backdrop"] = "site"
    out: dict[str, str | bool] = {}
    for key, default in DEFAULT_COLORS.items():
        v = str(value.get(key) or default)
        if not HEX.fullmatch(v):
            raise ValueError(f"Cor inválida no overlay: {v}")
        out[key] = "#" + v.lstrip("#").upper()
    out.update(flags)
    return None if out == DEFAULT_COLORS else out


# o lugar das peças que a pessoa mexeu no Estúdio (a opção `layout` da pipeline): cada logo tem o centro (`x`, `y`, em
# frações do quadro), o tamanho (`s`, sobre o de hoje), o giro (`r`, graus no sentido do relógio) e a opacidade (`o`).
# Peça sem nada guardado fica onde sempre ficou, igual pixel a pixel. Os limites: (tamanho mínimo, máximo, opacidade mínima);
# o do cardline não some (no grátis ele fica sempre: no máximo encolhe até 70% e fica 60% transparente)
LAYOUT_LOGOS = {"logo": (0.4, 2.4, 0.0), "brand": (0.7, 1.6, 0.4)}
# o painel do topo fica no alto ou embaixo (`pos`), com o tamanho (`s`); a etiqueta das cartas só muda o tamanho (ela segue a
# carta e desvia do painel onde ele estiver)
LAYOUT_SIZES = {"hud": (0.8, 1.25), "tag": (0.8, 1.3)}
HUD_PLACES = ("alto", "baixo")


INTRO_RANGE = (1.5, 8.0)  # a capa, quando a pessoa estica na linha do tempo do Estúdio (segundos)
SPEEDS = (2, 4)  # as velocidades de um trecho do vídeo enviado (1 é o normal, que não fica guardado)
MIN_PIECE = 0.2  # o trecho mais curto que dá para cortar ou acelerar, em segundos
UPRIGHT_SHARE = 0.8  # o giro sugerido: a fração dos contornos vistos que precisa apontar para o mesmo lado
UPRIGHT_MIN = 30  # e quantos contornos, no mínimo


def parse_turn(value) -> int | None:
    """O giro do vídeo (graus no sentido do relógio: 90, 180 ou 270); 0 ou nada é sem giro (None)."""
    if value in (None, "", 0, "0"):
        return None
    try:
        turn = int(value) % 360
    except (TypeError, ValueError):
        raise ValueError("O giro do vídeo é 0, 90, 180 ou 270 graus.") from None
    if turn not in (90, 180, 270):
        raise ValueError("O giro do vídeo é 0, 90, 180 ou 270 graus.")
    return turn


def turn_point(x: float, y: float, turn: int | None) -> tuple[float, float]:
    """Um ponto em fração do quadro, no quadro girado `turn` graus no sentido do relógio."""
    turn = (turn or 0) % 360
    return (1 - y, x) if turn == 90 else (1 - x, 1 - y) if turn == 180 else (y, 1 - x) if turn == 270 else (x, y)


def turn_quad(quad, turn: int | None):
    """O contorno de uma carta (em fração do quadro) no quadro girado."""
    return [list(turn_point(x, y, turn)) for x, y in quad] if quad is not None and turn else quad


def turned_scan(scan: dict, turn: int | None) -> dict:
    """O scan com o contorno de cada carta e booster no quadro girado (a etiqueta fica embaixo da carta de pé)."""
    if not turn:
        return scan
    return {**scan, **{k: [{**c, "quad": turn_quad(c.get("quad"), turn)} for c in scan[k]] for k in ("cards", "packs") if scan.get(k)}}


CAM_W = 0.32  # a câmera frontal no canto: a largura com o tamanho 1, em fração do lado menor do quadro
CAM_SIZES = (0.5, 2.0)  # o tamanho que dá para escolher no Estúdio
CAM_MARGIN = 0.035  # a distância das bordas no lugar padrão (embaixo, à direita), em fração do lado menor
CAM_MODES = ("canto", "dividir")


def parse_camera(value: dict | None, current: dict | None) -> dict | None:
    """A camada da câmera frontal mexida no Estúdio por cima da que está guardada (`current`, com o arquivo e o atraso, que a
    página não troca): `mode` ("canto", o padrão, ou "dividir": a tela em duas metades), o centro `x`, `y` e o tamanho `s` no
    canto, `hidden` (fora do vídeo, sem apagar a gravação) e `offset` (quantos segundos ela começou depois do vídeo)."""
    if not current:
        raise ValueError("Esta pipeline não tem a câmera frontal: ela vem da gravação com as duas câmeras.")
    out = {"file": current["file"], "offset": current.get("offset", 0.0)}
    value = value or {}
    mode = value.get("mode") or "canto"
    if mode not in CAM_MODES:
        raise ValueError("A câmera frontal fica no canto ou com a tela dividida.")
    if mode != "canto":
        out["mode"] = mode
    if value.get("x") is not None or value.get("y") is not None:
        x, y = _num(value.get("x")), _num(value.get("y"))
        if x is None or y is None or not (0 <= x <= 1 and 0 <= y <= 1):
            raise ValueError("O lugar da câmera frontal fica dentro do quadro.")
        out["x"], out["y"] = round(x, 4), round(y, 4)
    if (sz := _num(value.get("s"))) is not None and abs(sz - 1) >= 0.005:
        out["s"] = round(min(CAM_SIZES[1], max(CAM_SIZES[0], sz)), 3)
    if value.get("offset") is not None:
        off = _num(value.get("offset"))
        if off is None:
            raise ValueError("O atraso da câmera frontal é um número de segundos.")
        out["offset"] = round(max(-5.0, min(5.0, off)), 3)
    if value.get("hidden"):
        out["hidden"] = True
    return out


def camera_box(cam: dict, size: tuple[int, int], cam_size: tuple[int, int]) -> tuple[int, int, int, int]:
    """Onde a câmera frontal fica no canto: (x0, y0, largura, altura) em pixels, sem sair do quadro."""
    W, H = size
    cw, ch = cam_size
    w = max(16, round(CAM_W * min(W, H) * float(cam.get("s") or 1) / 2) * 2)
    h = max(16, round(w * ch / max(1, cw) / 2) * 2)
    w, h = min(w, W), min(h, H)
    m = CAM_MARGIN * min(W, H)
    cx = cam["x"] * W if cam.get("x") is not None else W - m - w / 2
    cy = cam["y"] * H if cam.get("y") is not None else H - m - h / 2
    x0 = int(round(min(max(0, cx - w / 2), W - w)))
    y0 = int(round(min(max(0, cy - h / 2), H - h)))
    return x0, y0, w, h


def split_side(size: tuple[int, int]) -> str:
    """Como a tela se divide: em pé, o vídeo em cima e a câmera embaixo ("v"); deitado, lado a lado ("h")."""
    return "v" if size[1] >= size[0] else "h"


def split_quad(quad, side: str | None):
    """O contorno de uma carta na metade do vídeo principal com a tela dividida: o meio do quadro vai para a metade de cima
    (ou da esquerda)."""
    if quad is None or not side:
        return quad
    return [[x, y - 0.25] for x, y in quad] if side == "v" else [[x - 0.25, y] for x, y in quad]


def split_scan(scan: dict, side: str | None) -> dict:
    if not side:
        return scan
    return {**scan, **{k: [{**c, "quad": split_quad(c.get("quad"), side)} for c in scan[k]] for k in ("cards", "packs") if scan.get(k)}}


def _round_mask(w: int, h: int, r: float) -> np.ndarray:
    img = Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(img).rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), r * SS, fill=255)
    return (np.asarray(img.resize((w, h), Image.LANCZOS)).astype(np.float32) / 255)[..., None]


def with_camera(frames, cam_path: Path, cam: dict, size: tuple[int, int], fps: float = FPS):
    """Os quadros do vídeo principal com a câmera frontal por cima (no canto, de cantos redondos) ou com a tela dividida
    (o meio do vídeo numa metade e a câmera, cortada para caber, na outra). O quadro i do vídeo está em i/fps s; a câmera
    começa `offset` s depois (antes disso, o primeiro quadro dela parado) e, quando acaba, fica no último."""
    W, H = size
    info = probe(cam_path)
    split = cam.get("mode") == "dividir"
    side = split_side(size)
    if split:
        tw, th = (W, H - H // 2) if side == "v" else (W - W // 2, H)
    else:
        _, _, tw, th = camera_box(cam, size, (info.width, info.height))
    k = max(tw / info.width, th / info.height)  # cobre o espaço todo; o que sobra sai pelos lados
    short = max(2, int(math.ceil(min(info.width, info.height) * k / 2)) * 2)
    source = read_frames(info, short, fps=fps)
    skip = round(-float(cam.get("offset") or 0) * fps)  # a câmera começou antes: pula o começo dela
    for _ in range(max(0, skip)):
        next(source, None)
    wait = max(0, -skip)
    mask = ring = None
    if not split:  # os cantos redondos e um fio claro em volta, para a câmera se destacar do vídeo
        r = 0.09 * min(tw, th)
        mask = _round_mask(tw, th, r)
        b = max(2, round(min(W, H) / 540))
        inner = np.zeros_like(mask)
        inner[b:th - b, b:tw - b] = _round_mask(tw - 2 * b, th - 2 * b, max(1.0, r - b))
        ring = np.clip(mask - inner, 0, 1) * 0.55
    last = None
    for i, frame in enumerate(frames):
        if i >= wait or last is None:
            got = next(source, None)
            if got is not None:
                fh, fw = got.shape[:2]
                y0, x0 = (fh - th) // 2, (fw - tw) // 2
                last = np.ascontiguousarray(got[y0:y0 + th, x0:x0 + tw])
                if last.shape[:2] != (th, tw):
                    last = cv2.resize(got, (tw, th), interpolation=cv2.INTER_AREA)
        out = np.array(frame, copy=True)
        if split:
            if side == "v":
                top = H // 4
                out[:H // 2] = frame[top:top + H // 2]
                out[H // 2:] = last if last is not None else 0
            else:
                left = W // 4
                out[:, :W // 2] = frame[:, left:left + W // 2]
                out[:, W // 2:] = last if last is not None else 0
        elif last is not None:
            x0, y0, _, _ = camera_box(cam, size, (info.width, info.height))
            region = out[y0:y0 + th, x0:x0 + tw].astype(np.float32)
            region = region * (1 - mask) + last.astype(np.float32) * mask
            region = region * (1 - ring) + 255 * ring
            out[y0:y0 + th, x0:x0 + tw] = region.astype(np.uint8)
        yield out


def upright_turn(track: list[dict], size: tuple[int, int]) -> int:
    """O giro que deixa as cartas de pé, pelo contorno de cada uma nos quadros analisados (o lado de cima da imagem
    oficial casado no quadro): o celular deitado em cima da mesa grava sem o giro, e as cartas saem de lado. 0 quando a
    maioria já está de pé ou quando não dá para ter certeza."""
    w, h = size
    votes = [0, 0, 0, 0]  # o lado para onde o alto da carta aponta: cima, direita, baixo, esquerda
    for f in track:
        for m in f.get("matches", []):
            q = m.get("quad")
            if q is None or len(q) != 4:
                continue
            q = np.asarray(q, np.float64) * [w, h]
            ux, uy = (q[0] + q[1]) / 2 - (q[3] + q[2]) / 2
            votes[int(((np.degrees(np.arctan2(ux, -uy)) + 45) % 360) // 90)] += 1
    total = sum(votes)
    side = int(np.argmax(votes))
    if total < UPRIGHT_MIN or votes[side] < UPRIGHT_SHARE * total:
        return 0
    return (0, 270, 180, 90)[side]  # o alto à direita gira para a esquerda (270); à esquerda, para a direita (90)
OUTRO_RANGE = (2.0, 8.0)  # o resumo do fim


def parse_timeline(value: dict | str | None) -> dict | None:
    """Os tempos do vídeo mexidos na linha do tempo do Estúdio: `intro` (quanto a capa dura) e `outro` (o resumo), em
    segundos com uma casa (0 tira a capa ou o resumo do vídeo), e `segments`, os trechos do vídeo enviado tirados
    (`{"de", "ate", "fora": true}`) ou acelerados (`{"de", "ate", "vel": 2}`), em segundos do vídeo enviado. Só fica o que
    veio; vazio vira None (os tempos padrão)."""
    if value in (None, "", {}):
        return None
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError as e:
            raise ValueError("Tempos do vídeo inválidos.") from e
    if not isinstance(value, dict):
        raise ValueError("Tempos do vídeo inválidos.")
    out = {}
    for key, (lo, hi) in (("intro", INTRO_RANGE), ("outro", OUTRO_RANGE)):
        v = _num(value.get(key))
        if v is not None:
            out[key] = 0.0 if v <= 0 else round(max(lo, min(hi, v)), 1)
    if segs := parse_segments(value.get("segments")):
        out["segments"] = segs
    return out or None


def parse_segments(value) -> list[dict]:
    """Os trechos editados do vídeo enviado, conferidos: na ordem, sem se sobrepor (o que se sobrepõe ao anterior é
    cortado), com pelo menos `MIN_PIECE` segundos, e só os que mudam algo (tirado ou 2× e 4×)."""
    if not isinstance(value, list):
        return []
    out, last = [], 0.0
    for seg in sorted((x for x in value if isinstance(x, dict)), key=lambda x: _num(x.get("de")) or 0.0):
        a, b = _num(seg.get("de")), _num(seg.get("ate"))
        if a is None or b is None:
            continue
        a = round(max(a, last, 0.0), 2)
        b = round(b, 2)
        if b - a < MIN_PIECE:
            continue
        if seg.get("fora") is True:
            out.append({"de": a, "ate": b, "fora": True})
        elif (speed := _num(seg.get("vel"))) in SPEEDS:
            out.append({"de": a, "ate": b, "vel": int(speed)})
        else:
            continue
        last = b
    return out


def pieces(segments: list[dict] | None, duration: float) -> list[tuple[float, float, int, bool]]:
    """O vídeo enviado inteiro em trechos (começo, fim, velocidade, tirado), na ordem, cobrindo de 0 a `duration`."""
    out, at = [], 0.0
    for seg in segments or []:
        a, b = max(at, seg["de"]), min(duration, seg["ate"])
        if b <= a:
            continue
        if a > at:
            out.append((at, a, 1, False))
        out.append((a, b, seg.get("vel", 1), bool(seg.get("fora"))))
        at = b
    if at < duration:
        out.append((at, duration, 1, False))
    return out


def out_of(segments: list[dict] | None, t: float, duration: float = math.inf) -> float:
    """O instante `t` do vídeo enviado no vídeo que sai (sem a capa): os trechos tirados somem e os acelerados encolhem.
    Um instante dentro de um trecho tirado vai para a emenda."""
    if not segments:
        return t
    out = 0.0
    for a, b, speed, cut in pieces(segments, max(duration if math.isfinite(duration) else t, t)):
        if t < b:
            return out if cut else out + (max(t, a) - a) / speed
        if not cut:
            out += (b - a) / speed
    return out


def kept_frame(segments: list[dict] | None, k: int, fps: float = 30) -> bool:
    """Se o quadro `k` do vídeo enviado entra no vídeo que sai: fora dos trechos tirados e, nos acelerados, um a cada
    2 ou 4 quadros (contando do começo do trecho)."""
    if not segments:
        return True
    t = k / fps
    for seg in segments:
        if seg["de"] <= t < seg["ate"]:
            if seg.get("fora"):
                return False
            return (k - math.ceil(seg["de"] * fps - 1e-6)) % seg["vel"] == 0
    return True


def intro_seconds(settings: Settings, tl: dict | None, chase: bool) -> float:
    """Quanto a capa dura: a da linha do tempo ou a padrão (mais um pouco com as cartas mais valiosas). Sem capa na
    configuração (0), não há capa."""
    base = max(0.0, settings.intro_seconds)
    if base <= 0:
        return 0.0
    if tl and tl.get("intro") is not None:
        return tl["intro"]
    return base + (CHASE_EXTRA if chase else 0.0)


def outro_seconds(settings: Settings, tl: dict | None) -> float:
    return tl["outro"] if tl and tl.get("outro") is not None else settings.outro_seconds


def plan(cards: list[dict], duration: float, intro: float, outro: float, paid_usd: float | None = None,
         segments: list[dict] | None = None) -> dict:
    """Os tempos do vídeo com overlay, sem desenhar nada (o Estúdio mostra na linha do tempo): a capa, o vídeo enviado
    (com os trechos tirados e acelerados), o último quadro parado até a soma terminar, o resumo e o fim. `cards` são as
    do scan (o `t` no vídeo enviado)."""
    arrive = [c["t"] + POP_IN + FLY for c in cards]
    hold = max(0.0, max(arrive, default=0.0) + COUNT_UP + 0.4 - duration)  # depois do vídeo, o último quadro anda a 1×
    shown = out_of(segments, duration, duration)
    celebration, before, at = None, 0.0, None
    if paid_usd:
        for k in sorted(range(len(cards)), key=lambda k: arrive[k]):
            price = cards[k].get("price_usd") or 0.0
            if price and before + price >= paid_usd:
                at = arrive[k] + COUNT_UP * min(1.0, (paid_usd - before) / price)
                celebration = round(intro + (out_of(segments, at, duration) if at < duration else shown + at - duration), 3)
                break
            before += price
    video = shown + hold
    summary = intro + video
    return {"intro": round(intro, 3), "duration": round(duration, 3), "shown": round(shown, 3), "hold": round(hold, 3),
            "summary": round(summary, 3), "outro": round(outro, 3), "end": round(summary + outro, 3),
            "celebration": celebration, "celebration_at": round(at, 3) if celebration is not None else None}


def _num(v) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def parse_layout(value: dict | str | None) -> dict | None:
    """O lugar das peças do vídeo, com os valores conferidos e só o que difere do padrão (None: tudo no padrão).
    ValueError quando não é um objeto."""
    if not value:
        return None
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError as e:
            raise ValueError("O lugar das peças do vídeo veio num formato inválido.") from e
    if not isinstance(value, dict):
        raise ValueError("O lugar das peças do vídeo veio num formato inválido.")
    out: dict[str, dict] = {}
    for key, (smin, smax, omin) in LAYOUT_LOGOS.items():
        spot = value.get(key)
        if not isinstance(spot, dict):
            continue
        q: dict[str, float | int] = {}
        x, y = _num(spot.get("x")), _num(spot.get("y"))
        if x is not None and y is not None:
            q["x"], q["y"] = round(min(1.0, max(0.0, x)), 3), round(min(1.0, max(0.0, y)), 3)
        if (sc := _num(spot.get("s"))) is not None and abs(sc - 1) >= 0.005:
            q["s"] = round(min(smax, max(smin, sc)), 2)
        if (r := _num(spot.get("r"))) is not None and (r := round(r) % 360):
            q["r"] = r - 360 if r > 180 else r
        if (o := _num(spot.get("o"))) is not None:
            q["o"] = round(min(1.0, max(omin, o)), 2)
        if q:
            out[key] = q
    for key, (smin, smax) in LAYOUT_SIZES.items():
        spot = value.get(key)
        if not isinstance(spot, dict):
            continue
        q = {}
        if spot.get("off") is True:  # o painel ou as etiquetas fora do vídeo (o Estúdio tira a camada)
            q["off"] = True
        if key == "hud" and spot.get("pos") in HUD_PLACES[1:]:
            q["pos"] = spot["pos"]
        if (sc := _num(spot.get("s"))) is not None and abs(sc - 1) >= 0.005:
            q["s"] = round(min(smax, max(smin, sc)), 2)
        if q:
            out[key] = q
    return out or None


# as cores do vidro líquido: as da raridade ficam vivas como as do gráfico da home (as cores do sistema da Apple, as
# mesmas das séries: azul, laranja, verde-água, índigo), no lugar das mais suaves do painel sólido
VIVID = {"red": (255, 69, 58), "orange": (255, 146, 48), "yellow": (255, 214, 10), "green": (48, 209, 88),
         "teal": (0, 218, 195), "blue": (0, 145, 255), "indigo": (109, 124, 255), "purple": (191, 90, 242),
         "pink": (255, 55, 95)}
VIVID_HUES = [(0, "red"), (22, "orange"), (50, "yellow"), (140, "green"), (178, "teal"), (212, "blue"), (245, "indigo"),
              (285, "purple"), (335, "pink"), (360, "red")]


def vivid(color: str) -> str:
    """A cor `#RRGGBB` na versão viva do vidro líquido: a mais próxima, pelo matiz, das cores do sistema que o gráfico usa;
    o cinza (a carta comum) só fica um pouco mais claro."""
    r, g, b = (int(color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    if s < 0.2:
        return "#C9CFDB"
    hue = h * 360
    name = min(VIVID_HUES, key=lambda p: abs(p[0] - hue))[1]
    return "#%02X%02X%02X" % VIVID[name]


def luminance(rgb) -> float:
    """Luminância relativa (a do contraste da WCAG): 0 é preto, 1 é branco."""
    def lin(v: float) -> float:
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = (lin(v) for v in rgb[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ink_on(fill) -> tuple[int, int, int, int]:
    """O texto que mais contrasta com o fundo `fill`: o escuro do overlay ou o branco."""
    return INK if luminance(fill) > 0.19 else WHITE


def mix(a, b, k: float) -> tuple[int, int, int]:
    return tuple(round(x * (1 - k) + y * k) for x, y in zip(a[:3], b[:3]))


@dataclass(frozen=True)
class Theme:
    """As cores do overlay: o fundo dos painéis, o destaque (títulos, contornos, ícone e brilho da capa) e o texto.
    As padrão são o azul-marinho e o dourado do cardline. Raridades, foil e faixas de preço não mudam (num painel
    claro, os preços escurecem para dar para ler)."""

    panel: tuple[int, int, int] = PANEL[:3]
    accent: tuple[int, int, int] = GOLD[:3]
    text: tuple[int, int, int] = WHITE[:3]
    muted_rgb: tuple[int, int, int] = MUTED[:3]
    glass: bool = False  # o vidro líquido: painéis translúcidos, borrados, com a borda acesa
    minimal: bool = False  # sem caixa: só o texto, com contorno; no vídeo, o total no topo e o preço que voa até ele
    site_bg: bool = False  # a capa e o resumo com o fundo de cartas do site, no lugar do vídeo desfocado

    @classmethod
    def of(cls, colors: dict | str | None) -> Theme:
        colors = parse_colors(colors)
        if colors is None:
            return cls()
        panel, accent, text = (rgba(colors[k])[:3] for k in DEFAULT_COLORS)
        return cls(panel, accent, text, mix(text, panel, 0.3) if (panel, accent, text) != (PANEL[:3], GOLD[:3], WHITE[:3]) else MUTED[:3],
                   glass=bool(colors.get("glass")), site_bg=colors.get("backdrop") == "site",
                   minimal=bool(colors.get("minimal")))

    @property
    def light(self) -> bool:
        return luminance(self.panel) > 0.4

    def bg(self, alpha: int = PANEL[3]) -> tuple:
        return (*self.panel, alpha)

    def deep(self, alpha: int) -> tuple:
        """O fundo dos painéis grandes (capa e resumo): um pouco mais escuro que o do painel do topo."""
        return (*(self.panel if self.light else tuple(round(v * 0.84) for v in self.panel)), alpha)

    def gold(self, alpha: int = 255) -> tuple:
        return (*self.accent, alpha)

    @property
    def white(self) -> tuple:
        return (*self.text, 255)

    @property
    def muted(self) -> tuple:
        return (*self.muted_rgb, 255)

    @property
    def dim(self) -> tuple:
        return (*self.text, DIM[3])

    @property
    def ink(self) -> tuple:
        return ink_on(self.accent)

    def price(self, usd: float | None) -> tuple:
        """A cor do preço escrito num painel."""
        color = price_color(usd)
        if color == WHITE:
            return self.white
        return (*mix(color, (0, 0, 0), 0.35), 255) if self.light else color

    def result(self, gain: bool) -> tuple:
        color = rgba("#5BE49B") if gain else rgba("#FF7A7A")
        return (*mix(color, (0, 0, 0), 0.35), 255) if self.light else color


def ease_out_back(x: float) -> float:
    c = 1.70158
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def ease_in_out(x: float) -> float:
    return 3 * x * x - 2 * x * x * x


def ease_out(x: float) -> float:
    return 1 - (1 - x) ** 3


def clamp01(x: float) -> float:
    return min(1.0, max(0.0, x))


class Sprite:
    """Desenho em supersampling: coordenadas e tamanhos em pixels finais."""

    def __init__(self, w: float, h: float):
        self.w, self.h = int(round(w)), int(round(h))
        self.im = Image.new("RGBA", (self.w * SS, self.h * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)
        self.mask: Image.Image | None = None  # o corpo de vidro (o que borra o que passa atrás)
        self.glass_tint: tuple | None = None
        self.stroke = False  # sem caixa: o texto ganha contorno para ser lido sobre o vídeo

    def body(self, box, r, th, fill, outline=None, width=0):
        """O corpo de um painel: sólido (o `fill` e o contorno) ou, no vidro líquido, translúcido, com o reflexo em cima
        e a borda acesa; o que passa atrás dele sai borrado (`blend_scaled`). No estilo sem caixa, não há corpo: o texto
        do painel ganha contorno."""
        if th.minimal:
            self.stroke = True
            return
        if not th.glass:
            self.rrect(box, r, fill=fill, outline=outline, width=width)
            return
        x0, y0, x1, y1 = box
        light = th.light
        self.rrect(box, r, fill=(*fill[:3], 40 if light else 16))
        w, h = max(1, round((x1 - x0) * SS)), max(1, round((y1 - y0) * SS))
        shape = Image.new("L", (w, h), 0)
        ImageDraw.Draw(shape).rounded_rectangle([0, 0, w - 1, h - 1], radius=r * SS, fill=255)
        sheen = np.linspace(46, 8, h, dtype=np.float32)[:, None] * np.ones((1, w), np.float32)  # mais claro em cima (o --glass do site)
        layer = Image.new("RGBA", (w, h), (255, 255, 255, 0))
        layer.putalpha(Image.fromarray((sheen * np.asarray(shape, np.float32) / 255).astype(np.uint8)))
        self.im.alpha_composite(layer, (round(x0 * SS), round(y0 * SS)))
        rim = (255, 255, 255, 150 if light else 105)
        self.rrect(box, r, outline=rim, width=2)
        self.rrect([x0 + 3, y0 + 3, x1 - 3, y1 - 3], max(1, r - 3), outline=(255, 255, 255, 46), width=1)
        self.rrect([x0 + r * 0.7, y0 + 1.5, x1 - r * 0.7, y0 + 3], 1, fill=(255, 255, 255, 58 if not light else 130))  # o fio de luz de cima do vidro (fino: sem borda mais larga)
        if self.mask is None:
            self.mask = Image.new("L", self.im.size, 0)
        full = Image.new("L", self.im.size, 0)
        full.paste(shape, (round(x0 * SS), round(y0 * SS)))
        self.mask = Image.fromarray(np.maximum(np.asarray(self.mask), np.asarray(full)))
        self.glass_tint = (*th.panel, light)

    def rrect(self, box, r, fill=None, outline=None, width=0):
        args = ([v * SS for v in box],)
        kw = {"radius": r * SS, "fill": fill, "outline": outline, "width": int(width * SS)}
        if any(c is not None and c[3] < 255 for c in (fill, outline)) and self.im.getbbox():
            # o ImageDraw substitui pixels em vez de compor: forma translúcida vai numa camada à parte
            layer = Image.new("RGBA", self.im.size, (0, 0, 0, 0))
            ImageDraw.Draw(layer).rounded_rectangle(*args, **kw)
            self.im.alpha_composite(layer)
        else:
            self.d.rounded_rectangle(*args, **kw)

    def text(self, xy, s, weight, size, fill, anchor="la"):
        kw = {}
        if self.stroke:  # contorno escuro (ou claro, num texto escuro), na proporção da letra
            kw = {"stroke_width": max(1, round(size * 0.075 * SS)), "stroke_fill": WHITE if luminance(fill) < 0.19 else OUTLINE}
        self.d.text((xy[0] * SS, xy[1] * SS), s, font=font(weight, int(size * SS)), fill=fill, anchor=anchor, **kw)

    def textlen(self, s, weight, size) -> float:
        return self.d.textlength(s, font=font(weight, int(size * SS))) / SS

    def paste(self, img: Image.Image, xy):
        self.im.alpha_composite(img.resize((img.width * SS, img.height * SS), Image.LANCZOS), (int(xy[0] * SS), int(xy[1] * SS)))

    def done(self, shadow: float = 0) -> Image.Image:
        img = self.im.resize((self.w, self.h), Image.LANCZOS)
        if self.mask is None:
            return with_shadow(img, shadow) if shadow else img
        mask = self.mask.resize((self.w, self.h), Image.LANCZOS)  # no vidro, a sombra sai do corpo e não do reflexo
        if shadow:
            drop = Image.new("RGBA", img.size, (0, 0, 0, 255))
            drop.putalpha(mask.filter(ImageFilter.GaussianBlur(shadow)).point(lambda v: int(v * 0.4)))
            drop.alpha_composite(img)
            img = drop
        img.glass = (mask, self.glass_tint)
        return img


def with_shadow(img: Image.Image, blur: float) -> Image.Image:
    """Sombra suave em volta do sprite (mantém o tamanho; o sprite precisa de margem própria)."""
    alpha = img.getchannel("A").filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * 0.55))
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 255))
    shadow.putalpha(alpha)
    shadow.alpha_composite(img)
    return shadow


def rainbow(w: int, h: int, r: float) -> Image.Image:
    """Pílula com gradiente holográfico (selo FOIL / slot da foil)."""
    xs = np.linspace(0, 1, max(w, 1))
    row = np.array([colorsys.hsv_to_rgb((0.55 + 0.9 * x) % 1, 0.45, 1.0) for x in xs]) * 255
    grad = Image.fromarray(np.repeat(row[None].astype(np.uint8), max(h, 1), axis=0)).convert("RGBA")
    mask = Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=r * SS, fill=255)
    grad.putalpha(mask.resize((w, h), Image.LANCZOS))
    return grad


def blend(dst: np.ndarray, sprite: np.ndarray, x: int, y: int, opacity: float = 1.0) -> None:
    """Mescla um sprite RGBA (uint8) no frame RGB, recortando nas bordas."""
    if opacity <= 0:
        return
    H, W = dst.shape[:2]
    h, w = sprite.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x0 >= x1 or y0 >= y1:
        return
    s = sprite[y0 - y : y1 - y, x0 - x : x1 - x].astype(np.float32)
    a = s[..., 3:4] * (opacity / 255.0)
    region = dst[y0:y1, x0:x1]
    region[:] = (s[..., :3] * a + region * (1.0 - a)).astype(np.uint8)


_BACKDROP: np.ndarray | None = None  # o fundo do site do vídeo que está sendo gerado: o vidro dos painéis o mostra atrás
_BACKDROP_GLASS: np.ndarray | None = None  # ele já borrado e mais vivo, a mesma conta para todo painel


def set_backdrop(backdrop: np.ndarray | None) -> None:
    """Com o fundo de cartas do site, os painéis de vidro mostram esse fundo atrás deles (como no site) em vez do vídeo."""
    global _BACKDROP, _BACKDROP_GLASS
    _BACKDROP = backdrop
    _BACKDROP_GLASS = None
    if backdrop is not None:
        H, W = backdrop.shape[:2]
        blur = cv2.GaussianBlur(backdrop.astype(np.float32), (0, 0), max(2.0, min(W, H) * 0.012))
        _BACKDROP_GLASS = blur


def frost(dst: np.ndarray, mask: Image.Image, x: int, y: int, opacity: float, tint: tuple) -> None:
    """O vidro, como o dos painéis do site (desfoque, cores mais vivas e o véu da cor do painel): atrás do painel (a área
    `mask`, em (x, y)) ficam o fundo de cartas do site, quando ele está ligado, ou o vídeo."""
    if opacity <= 0:
        return
    H, W = dst.shape[:2]
    m = np.asarray(mask, np.float32) / 255
    h, w = m.shape
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x0 >= x1 or y0 >= y1:
        return
    region = dst[y0:y1, x0:x1]
    if _BACKDROP_GLASS is not None and _BACKDROP_GLASS.shape[:2] == (H, W):
        blur = _BACKDROP_GLASS[y0:y1, x0:x1] * 1.18  # o fundo do site, um pouco mais vivo atrás do vidro
    else:
        small = cv2.resize(region, (max(1, (x1 - x0) // 4), max(1, (y1 - y0) // 4)), interpolation=cv2.INTER_AREA)
        sigma = max(2.0, min(w, h) * 0.05 / 4 * 2.2)
        blur = cv2.resize(cv2.GaussianBlur(small, (0, 0), sigma), (x1 - x0, y1 - y0), interpolation=cv2.INTER_LINEAR).astype(np.float32)
    gray = blur.mean(axis=2, keepdims=True)
    blur = gray + (blur - gray) * 1.7  # o saturate(180%) do site
    *rgb, light = tint
    veil = np.array([255.0, 255.0, 255.0] if light else rgb, np.float32)
    blur = blur * 0.58 + veil * 0.42 + (8 if light else 0)  # o véu da cor do painel (42%, como o site)
    a = m[y0 - y:y1 - y, x0 - x:x1 - x, None] * min(1.0, opacity)
    region[:] = np.clip(blur * a + region * (1.0 - a), 0, 255).astype(np.uint8)


def blend_scaled(dst: np.ndarray, img: Image.Image, cx: float, cy: float, scale: float, opacity: float) -> None:
    """Mescla um sprite centrado em (cx, cy) com escala (para pop-in/pulso). Um sprite de vidro borra antes o que há
    atrás dele."""
    glass = getattr(img, "glass", None)
    if abs(scale - 1) > 1e-3:
        size = (max(1, round(img.width * scale)), max(1, round(img.height * scale)))
        img = img.resize(size, Image.BILINEAR)
        if glass:
            glass = (glass[0].resize(size, Image.BILINEAR), glass[1])
    if glass:
        frost(dst, glass[0], round(cx - img.width / 2), round(cy - img.height / 2), opacity, glass[1])
    blend(dst, np.asarray(img), round(cx - img.width / 2), round(cy - img.height / 2), opacity)


def blend_posed(dst: np.ndarray, img: Image.Image, cx: float, cy: float, scale: float, angle: float, opacity: float) -> None:
    """Mescla o sprite centrado em (cx, cy), com escala e rotação (graus, anti-horário)."""
    if opacity <= 0 or scale <= 0:
        return
    if abs(scale - 1) > 1e-3:
        img = img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))), Image.LANCZOS)
    if abs(angle) > 0.05:
        img = img.rotate(angle, resample=Image.BICUBIC, expand=True)
    blend(dst, np.asarray(img), round(cx - img.width / 2), round(cy - img.height / 2), opacity)


@lru_cache(maxsize=8)
def _diagonal(w: int, h: int) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    return (xx / w + 0.6 * yy / h) / 1.6


def shine(img: Image.Image, p: float, width: float = 0.09) -> Image.Image:
    """Faixa de brilho diagonal atravessando o booster (p de 0 a 1), como o reflexo do plástico."""
    a = np.asarray(img).astype(np.float32)
    band = np.exp(-(((_diagonal(img.width, img.height) - (p * 1.3 - 0.15)) / width) ** 2)) * 0.6
    a[..., :3] += (255 - a[..., :3]) * band[..., None]
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")


def card_name(c: dict) -> str:
    """O nome como está na cópia: a impressa em português mostra o nome em português."""
    return c.get("name_pt") if c.get("lang") == "pt" and c.get("name_pt") else c["name"]


class Overlay:
    theme = Theme()  # as cores padrão (o construtor troca pelas da pipeline)

    def __init__(self, scan: dict, money: Money, size: tuple[int, int], pack_size: int, paid_usd: float | None = None,
                 icons: dict[str, Image.Image] | None = None, names: dict[str, str] | None = None,
                 paid: tuple[float, str] | None = None, intro: float = 0.0, logo: Image.Image | None = None,
                 logo_corner: str = "top-right", logo_opacity: float = 0.6, theme: Theme | None = None,
                 chase: list[dict] | None = None, list_events: list[list[dict]] | None = None,
                 list_images: dict[str, Image.Image] | None = None, brand: Image.Image | None = None,
                 layout: dict | None = None):
        self.theme = theme or Theme()
        self.layout = layout or {}  # o lugar das peças que a pessoa mexeu (parse_layout)
        self.list_events = list_events or []  # por carta, a evolução de cada lista marcada (lists.run_progress)
        self.list_images = list_images or {}  # as imagens das cartas dos leques das listas
        self.chase = chase or []  # as cartas mais valiosas que podem sair no booster, para a capa (chase_cards)
        self.cards = scan["cards"]
        self.game = games.get(scan.get("game"))
        self.foil_text = self.game.foil_label.upper()  # FOIL; no Pokémon, REVERSE HOLO
        self.money = money
        self.paid_usd = paid_usd
        self.paid = paid  # (valor, moeda) como foi informado, para a capa
        self.icons = icons or {}  # ícone (foto do booster) de cada set
        self.names = names or {}  # nome de cada set
        self.intro = intro  # segundos de capa antes do vídeo (0 = sem capa)
        k = min(1.0, intro / (INTRO_IN + INTRO_OUT + 0.4)) if intro else 1.0
        self.intro_in, self.intro_out = INTRO_IN * k, INTRO_OUT * k  # capa curta: animações proporcionais
        self._icon_cache: dict = {}
        self._cover: dict | None = None
        # o set de cada booster é o mais comum entre as cartas dele
        self.pack_set = {p: Counter(c["set"] for c in self.cards if c["pack"] == p).most_common(1)[0][0]
                         for p in {c["pack"] for c in self.cards}}
        self.W, self.H = size
        self.u = min(size) / 1080  # unidade: 1 px num vídeo 1080 de lado menor
        self.pack_size = pack_size
        self.margin = 36 * self.u
        hud = self.layout.get("hud", {})
        self.hud_s, self.hud_low = hud.get("s", 1.0), hud.get("pos") == "baixo"  # o painel: o tamanho e embaixo
        self.hud_off, self.tags_off = bool(hud.get("off")), bool(self.layout.get("tag", {}).get("off"))  # camadas tiradas
        self.tags = [self._tag(c) for c in self.cards]
        if (k := self.layout.get("tag", {}).get("s", 1.0)) != 1.0:  # a etiqueta no tamanho escolhido (o lugar sai dele)
            self.tags = [t.resize((max(1, round(t.width * k)), max(1, round(t.height * k))), Image.LANCZOS) for t in self.tags]
        self.tag_pos = [self._anchor(c, tag) for c, tag in zip(self.cards, self.tags)]
        self.flyers = [self._flyer(c) for c in self.cards]
        self._hud_cache: dict = {}
        # instante em que o valor de cada carta "chega" ao total (fim do voo)
        self.arrive = [c["t"] + POP_IN + FLY for c in self.cards]
        self.logo = None
        m = round(LOGO_MARGIN * self.u)
        mine, ours = self.layout.get("logo", {}), self.layout.get("brand", {})
        if logo is not None:  # semitransparente num canto, em todos os frames (ou onde a pessoa pôs, no Estúdio)
            img = self._posed(logo, mine)
            self.logo = np.asarray(img)
            self.logo_xy = self._spot(mine, img.size, (m if "left" in logo_corner else self.W - m - img.width,
                                                       m if "top" in logo_corner else self.H - m - img.height))
            self.logo_opacity = max(0.0, min(1.0, mine.get("o", logo_opacity)))
        self.brand = None
        if brand is not None:  # o logo do cardline, no canto de cima à esquerda, igual ao da pessoa (que fica à direita)
            img = self._posed(brand, ours)
            self.brand = np.asarray(img)
            self.brand_xy = self._spot(ours, img.size, (m, m))
            self.brand_opacity = ours.get("o", 0.6)
            if (self.logo is not None and "x" not in mine and self.logo_xy[0] < self.W / 2 and self.logo_xy[1] < self.H / 2
                    and "x" not in ours):
                self.logo_xy = (self.W - m - self.logo.shape[1], self.logo_xy[1])  # o do canto esquerdo vai para o direito

    def _posed(self, logo: Image.Image, spot: dict) -> Image.Image:
        """O logo no tamanho do canto (o lado maior com LOGO_SIZE), vezes o tamanho e com o giro que a pessoa escolheu."""
        img = logo.copy()
        side = round(LOGO_SIZE * self.u * spot.get("s", 1.0))
        if spot.get("s", 1.0) > 1 and max(img.size) < side:  # maior que o canto: o thumbnail só encolhe
            k = side / max(img.size)
            img = img.resize((max(1, round(img.width * k)), max(1, round(img.height * k))), Image.LANCZOS)
        img.thumbnail((side,) * 2, Image.LANCZOS)
        if spot.get("r"):  # o giro guardado é no sentido do relógio; o do Pillow, ao contrário
            img = img.convert("RGBA").rotate(-spot["r"], resample=Image.BICUBIC, expand=True)
        return img

    def _spot(self, spot: dict, size: tuple[int, int], default: tuple[int, int]) -> tuple[int, int]:
        """O canto de cima à esquerda do logo: o centro que a pessoa escolheu (inteiro dentro do quadro) ou o canto padrão."""
        if "x" not in spot:
            return default
        w, h = size
        return (round(min(max(spot["x"] * self.W - w / 2, 0), max(0, self.W - w))),
                round(min(max(spot["y"] * self.H - h / 2, 0), max(0, self.H - h))))

    def stamp(self, frame: np.ndarray) -> None:
        """Os logos nos cantos (capa, vídeo e resumo): o do cardline e o da pessoa."""
        if self.logo is not None:
            blend(frame, self.logo, *self.logo_xy, self.logo_opacity)
        if self.brand is not None:
            blend(frame, self.brand, *self.brand_xy, self.brand_opacity)

    # ---- sprites ---------------------------------------------------------------------------

    def _tag(self, c: dict) -> Image.Image:
        if self.theme.minimal:  # sem caixa: só o preço, que depois voa até o total
            return self._loose_price(c)
        u = self.u
        pad = 26 * u
        name = card_name(c)
        version = c.get("version") or ""
        price = self.money.fmt(c.get("price_usd"))
        m = Sprite(1, 1)  # só para medir texto
        badge_text, accent = self._badge(c)
        badge_w = m.textlen(badge_text, "SemiBold", 21 * u) + 28 * u
        foil_w = m.textlen(self.foil_text, "Bold", 21 * u) + 36 * u if c.get("foil") else 0
        price_w = m.textlen(price, "ExtraBold", 58 * u)
        name_size = 44 * u
        max_w = self.W - 2 * self.margin
        while True:
            left_w = max(m.textlen(name, "Bold", name_size), m.textlen(version, "Medium", 27 * u),
                         badge_w + foil_w + 10 * u)
            w = pad + 14 * u + left_w + 40 * u + price_w + pad
            if w <= max_w or name_size <= 30 * u:
                break
            name_size -= 2 * u
        w = min(max(w, 560 * u), max_w)
        h = (190 if version else 158) * u
        shadow = 18 * u
        s = Sprite(w + 2 * shadow, h + 2 * shadow)
        ox, oy = shadow, shadow
        th = self.theme
        s.body([ox, oy, ox + w, oy + h], 28 * u, th, th.bg())
        if not th.glass:  # no vidro, a raridade já está na pílula e a borda da esquerda sai
            s.rrect([ox, oy, ox + 12 * u, oy + h], 6 * u, fill=accent)
        x = ox + pad + 14 * u
        y = oy + 22 * u
        s.rrect([x, y, x + badge_w, y + 38 * u], 19 * u, fill=accent)
        s.text((x + badge_w / 2, y + 19 * u), badge_text, "SemiBold", 21 * u, ink_on(accent), anchor="mm")
        if foil_w:
            s.paste(rainbow(round(foil_w), round(38 * u), 19 * u), (x + badge_w + 10 * u, y))
            s.text((x + badge_w + 10 * u + foil_w / 2, y + 19 * u), self.foil_text, "Bold", 21 * u, (20, 20, 40, 255),
                   anchor="mm")
        s.text((x, y + 50 * u), name, "Bold", name_size, th.white)
        if version:
            s.text((x, y + 50 * u + name_size * 1.2), version, "Medium", 27 * u, th.muted)
        s.text((ox + w - pad, oy + h / 2), price, "ExtraBold", 58 * u, th.price(c.get("price_usd")), anchor="rm")
        return s.done(shadow=10 * u)

    def _badge(self, c: dict) -> tuple[str, tuple]:
        """Selo da etiqueta: a raridade da carta, na cor dela."""
        return rarity.label(c["rarity"], self.game).upper(), rgba(self._rcolor(c["rarity"]))

    def _rcolor(self, name: str) -> str:
        """A cor da raridade: a do jogo, ou a viva no vidro líquido."""
        color = rarity.color(name, self.game)
        return vivid(color) if self.theme.glass else color

    def _loose_price(self, c: dict) -> Image.Image:
        """O preço solto do estilo sem caixa: grande, na cor da faixa de preço, com contorno."""
        u = self.u
        text = self.money.fmt(c.get("price_usd"), sign=c.get("price_usd") is not None)
        s = Sprite(1, 1)
        s.stroke = True
        w = s.textlen(text, "ExtraBold", 64 * u) + 48 * u
        s = Sprite(w, 110 * u)
        s.stroke = True
        s.text((w / 2, 55 * u), text, "ExtraBold", 64 * u, price_color(c.get("price_usd")), anchor="mm")
        return s.done(shadow=8 * u)

    def _flyer(self, c: dict) -> Image.Image | None:
        if c.get("price_usd") is None:
            return None
        if self.theme.minimal:  # a própria etiqueta voa
            return self._loose_price(c)
        u = self.u
        text = self.money.fmt(c["price_usd"], sign=True)
        w = Sprite(1, 1).textlen(text, "ExtraBold", 48 * u) + 40 * u
        s = Sprite(w, 90 * u)
        s.text((w / 2, 45 * u), text, "ExtraBold", 48 * u, price_color(c["price_usd"]), anchor="mm")
        return s.done(shadow=6 * u)

    def _fan(self, ids: list[str], height: float) -> Image.Image | None:
        """O leque das cartas de uma lista, como na página (a mais valiosa no meio e por cima, as outras inclinadas), em
        supersampling (`SS` vezes o tamanho final). Sem nenhuma imagem, None."""
        imgs = [self.list_images[i] for i in ids if i in self.list_images][:3]
        if not imgs:
            return None
        ch = round(height * 0.84 * SS)
        tiles = []
        for im in imgs:
            cw = round(ch * im.width / im.height)
            tile = im.convert("RGBA").resize((cw, ch), Image.LANCZOS)
            mask = Image.new("L", (cw * 4, ch * 4), 0)
            ImageDraw.Draw(mask).rounded_rectangle([0, 0, cw * 4 - 1, ch * 4 - 1], radius=0.05 * cw * 4, fill=255)
            tile.putalpha(Image.fromarray(np.minimum(np.asarray(tile.getchannel("A")),
                                                      np.asarray(mask.resize((cw, ch), Image.LANCZOS)))))
            tiles.append(tile)
        cw = tiles[0].width
        # da esquerda para a direita (como na página): a 2ª carta inclinada para a esquerda, a 3ª para a direita e a 1ª,
        # a mais valiosa, no meio e por cima
        slots = {1: {0: (0, 0)}, 2: {1: (-0.07, -4), 0: (0.12, 7)}, 3: {1: (-0.2, -12), 2: (0.2, 12), 0: (0, 0)}}[len(tiles)]
        canvas = Image.new("RGBA", (round(cw * 1.55), round(ch * 1.18)), (0, 0, 0, 0))
        for k in sorted(slots, reverse=True):
            dx, angle = slots[k]
            tile = tiles[k].rotate(-angle, Image.BICUBIC, expand=True)
            canvas.alpha_composite(tile, (round(canvas.width / 2 + dx * cw - tile.width / 2),
                                          round(canvas.height / 2 - tile.height / 2)))
        return canvas

    def _list_card(self, entries: list[dict], e: float) -> Image.Image:
        """O cartão da evolução das listas: uma linha por lista (o leque das cartas dela, o nome, quantas cartas tem, a
        barra e quanto falta para completar), com a barra, a contagem e o que falta a `e` (0 a 1) do caminho do que a
        lista tinha para o que passou a ter."""
        key = (tuple((x["list"], x["name"], x["before"], x["after"], x["total"]) for x in entries), round(e * 16))
        cache = self.__dict__.setdefault("_list_cache", {})
        if key in cache:
            return cache[key]
        u, th = self.u, self.theme
        shown, extra = entries[:3], max(0, len(entries) - 3)
        pad, row_h = 30 * u, 158 * u
        w = min(820 * u, self.W - 2 * self.margin)
        h = 2 * pad + len(shown) * row_h - 24 * u + (34 * u if extra else 0)
        shadow = 18 * u
        s = Sprite(w + 2 * shadow, h + 2 * shadow)
        ox, oy = shadow, shadow
        s.body([ox, oy, ox + w, oy + h], 30 * u, th, th.bg(), outline=th.gold(120), width=2 * u)
        y = oy + pad
        for x in shown:
            fan = self._fan(x.get("cover") or [], 142 * u)
            fan_w = 128 * u if fan is not None else 0
            if fan is not None:
                s.im.alpha_composite(fan, (round((ox + pad - 12 * u) * SS), round((y + (row_h - 24 * u - fan.height / SS) / 2) * SS)))
            left = ox + pad + (fan_w + 16 * u if fan_w else 0)
            now = x["before"] + (x["after"] - x["before"]) * e
            done = x["after"] >= x["total"] and e >= 1
            name = x["name"]
            counter = "COMPLETA" if done else f"{round(now)}/{x['total']}"
            c_w = s.textlen(counter, "ExtraBold", 38 * u)
            while s.textlen(name, "SemiBold", 33 * u) > ox + w - pad - left - c_w - 24 * u and len(name) > 4:
                name = name[:-2].rstrip() + "…"
            s.text((left, y + 32 * u), name, "SemiBold", 33 * u, th.white, anchor="lm")
            s.text((ox + w - pad, y + 32 * u), counter, "ExtraBold", 38 * u, th.result(True) if done else th.white, anchor="rm")
            by = y + 68 * u
            s.rrect([left, by, ox + w - pad, by + 18 * u], 9 * u, fill=th.dim)
            frac = clamp01(now / x["total"])
            if frac > 0:
                s.rrect([left, by, left + max(18 * u, (ox + w - pad - left) * frac), by + 18 * u], 9 * u, fill=th.gold())
            gone = x.get("missing_before", 0) + (x.get("missing_after", 0) - x.get("missing_before", 0)) * e
            if not done and x.get("missing_before") is not None and gone > 0.004:
                s.text((left, y + 110 * u), f"faltam {self.money.fmt(gone)}", "Medium", 27 * u, th.muted, anchor="lm")
            y += row_h
        if extra:
            s.text((ox + w / 2, y - 16 * u + 14 * u), f"+ {extra} {'lista' if extra == 1 else 'listas'}", "Medium", 22 * u, th.muted, anchor="mm")
        img = s.done(shadow=10 * u)
        cache[key] = img
        return img

    def _draw_lists(self, frame: np.ndarray, t: float) -> None:
        """A evolução das listas aparece logo depois da etiqueta de uma carta que é nova para elas e some antes da
        próxima carta marcada."""
        marked = [k for k, ev in enumerate(self.list_events) if ev and k < len(self.cards)]
        for i, k in enumerate(marked):
            start = self.cards[k]["t"] + POP_IN
            nxt = self.cards[marked[i + 1]]["t"] + POP_IN if i + 1 < len(marked) else math.inf
            end = min(start + LIST_SHOW, nxt)
            if not start <= t < end + LIST_FADE:
                continue
            opacity = clamp01((t - start) / LIST_FADE) * (1 - clamp01((t - end) / LIST_FADE))
            e = ease_out(clamp01((t - start - 0.25) / LIST_BAR))
            img = self._list_card(self.list_events[k], e)
            rise = (1 - ease_out(clamp01((t - start) / LIST_FADE))) * 30 * self.u
            if self.hud_low:  # o painel embaixo: o cartão da lista fica logo acima dele
                blend_scaled(frame, img, self.W / 2, self.hud_top - 14 * self.u - img.height / 2 + rise, 1.0, opacity)
            else:
                blend_scaled(frame, img, self.W / 2, self.hud_bottom + 14 * self.u + img.height / 2 - rise, 1.0, opacity)

    def _anchor(self, c: dict, tag: Image.Image) -> tuple[float, float]:
        """Centro da etiqueta: logo abaixo da carta; se não couber, acima; senão, no rodapé (com o painel embaixo, logo
        acima dele)."""
        floor = min(self.H - 40 * self.u, self.hud_top - 20 * self.u)  # até onde a etiqueta pode descer
        rest = min(self.H - 60 * self.u, self.hud_top - 20 * self.u) - tag.height / 2  # o rodapé
        if not c.get("quad"):  # carta inserida à mão, sem posição no vídeo
            return self.W / 2, rest
        q = np.array(c["quad"]) * [self.W, self.H]
        cx = float(np.clip(q[:, 0].mean(), tag.width / 2, self.W - tag.width / 2))
        gap = 8 * self.u
        below = q[:, 1].max() + gap + tag.height / 2
        if below + tag.height / 2 <= floor:
            return cx, below
        above = q[:, 1].min() - gap - tag.height / 2
        if above - tag.height / 2 >= self.hud_bottom + 20 * self.u:
            return cx, above
        return cx, rest

    @property
    def hud_bottom(self) -> float:
        """Onde termina o painel no alto (com ele embaixo, nada ocupa o topo)."""
        return 0.0 if self.hud_low else 38 * self.u + 208 * self.u * self.hud_s

    @property
    def hud_top(self) -> float:
        """Onde começa o painel embaixo (com ele no alto, o pé do quadro)."""
        return self.H - 38 * self.u - 208 * self.u * self.hud_s if self.hud_low else float(self.H)

    def _hud_cy(self, height: float, edge: float) -> float:
        """O centro do painel de altura `height`: no alto, com a borda de cima a `edge` do topo; embaixo, espelhado. Com o
        tamanho escolhido, a borda fica no lugar e o painel cresce para dentro do quadro."""
        half = height * self.hud_s / 2
        return self.H - edge - half if self.hud_low else edge + half

    def _hud(self, pack: int, revealed: int, total_text: str, slots: tuple, session_text: str | None) -> Image.Image:
        key = (pack, revealed, total_text, slots, session_text)
        if key in self._hud_cache:
            return self._hud_cache[key]
        u = self.u
        h = (176 if session_text else 150) * u
        code = self.pack_set.get(pack)
        icon = self._set_icon(code, h - 26 * u) if code else None
        lead = icon.width + 14 * u if icon else 0  # o ícone do set fica à esquerda e o painel alarga
        w = 660 * u + lead
        shadow = 18 * u
        s = Sprite(w + 2 * shadow, h + 2 * shadow)
        ox, oy = shadow, shadow
        th = self.theme
        s.body([ox, oy, ox + w, oy + h], 32 * u, th, th.bg(), outline=th.gold(120), width=2 * u)
        if icon:
            s.paste(icon, (ox + 20 * u, oy + (h - icon.height) / 2))
        x0 = ox + 30 * u + lead
        label = f"BOOSTER {pack}" if self.n_packs > 1 else "BOOSTER"
        s.text((x0, oy + 26 * u), label, "SemiBold", 25 * u, th.gold())
        s.text((x0, oy + 60 * u), f"{revealed}/{self.pack_size} cartas", "Medium", 25 * u, th.muted)
        s.text((ox + w - 30 * u, oy + 58 * u), total_text, "ExtraBold", 62 * u, th.white, anchor="rm")
        n = self.pack_size
        gap = 8 * u
        slot_w = (w - 60 * u - lead - gap * (n - 1)) / n
        y = oy + 112 * u
        for i in range(n):
            x = x0 + i * (slot_w + gap)
            state = slots[i] if i < len(slots) else None
            if state is None:
                s.rrect([x, y, x + slot_w, y + 14 * u], 7 * u, fill=th.dim)
            elif state == "foil":
                s.paste(rainbow(round(slot_w), round(14 * u), 7 * u), (x, y))
            else:
                s.rrect([x, y, x + slot_w, y + 14 * u], 7 * u, fill=rgba(state))
        if session_text:
            s.text((ox + w / 2, oy + h - 22 * u), session_text, "Medium", 21 * u, th.muted, anchor="mm")
        img = s.done(shadow=12 * u)
        self._hud_cache[key] = img
        return img

    def _set_icon(self, code: str, height: float) -> Image.Image:
        """Foto do booster do set no tamanho do painel; sem foto, um selo hexagonal com o número do set."""
        key = (code, round(height))
        if key not in self._icon_cache:
            src = self.icons.get(code)
            if src is not None:
                img = src.copy()
                img.thumbnail((round(height * 0.8), round(height)), Image.LANCZOS)
            else:
                w = height * 0.86
                s = Sprite(w, height)
                hexagon = [(w / 2, 0), (w, height * 0.25), (w, height * 0.75), (w / 2, height), (0, height * 0.75), (0, height * 0.25)]
                s.d.polygon([(x * SS, y * SS) for x, y in hexagon], fill=self.theme.gold())
                size = height * 0.38
                size *= min(1.0, w * 0.74 / s.textlen(code, "ExtraBold", size))  # códigos longos encolhem para caber
                s.text((w / 2, height / 2), code, "ExtraBold", size, self.theme.ink, anchor="mm")
                img = s.done()
            self._icon_cache[key] = img
        return self._icon_cache[key]

    @property
    def n_packs(self) -> int:
        return max((c["pack"] for c in self.cards), default=1)

    # ---- composição por frame --------------------------------------------------------------

    def celebration_time(self) -> float | None:
        """Instante (no vídeo, antes da capa) em que a soma de todas as cartas alcança o valor pago, ou None."""
        if not self.paid_usd:
            return None
        before = 0.0
        for k in sorted(range(len(self.cards)), key=lambda k: self.arrive[k]):
            price = self.cards[k].get("price_usd") or 0.0
            if price and before + price >= self.paid_usd:  # no meio da contagem animada do total
                return self.arrive[k] + COUNT_UP * min(1.0, (self.paid_usd - before) / price)
            before += price
        return None

    def _total_at(self, t: float, cards: list[int]) -> float:
        total = 0.0
        for k in cards:
            p = self.cards[k].get("price_usd") or 0.0
            total += p * clamp01((t - self.arrive[k]) / COUNT_UP)
        return total

    def _total_sprite(self, total_text: str) -> Image.Image:
        """O painel do topo do estilo sem caixa: só o total, grande e com contorno."""
        key = ("simples", total_text)
        if key not in self._hud_cache:
            u = self.u
            s = Sprite(1, 1)
            s.stroke = True
            w = s.textlen(total_text, "ExtraBold", 96 * u) + 60 * u
            s = Sprite(w, 150 * u)
            s.stroke = True
            s.text((w / 2, 75 * u), total_text, "ExtraBold", 96 * u, self.theme.white, anchor="mm")
            self._hud_cache[key] = s.done(shadow=10 * u)
        return self._hud_cache[key]

    def _panel_at(self, t: float) -> tuple[Image.Image, float, float, float]:
        """O painel do topo no instante t: o de cada estilo, ou, sem caixa, só o total de tudo o que já saiu (um número
        só, que vai somando), com o pulso de cada valor que chega."""
        if not self.theme.minimal:
            hud, cx, cy, pulse, _ = self._hud_at(t)
            return hud, cx, cy, pulse
        shown = [k for k, c in enumerate(self.cards) if c["t"] <= t]
        img = self._total_sprite(self.money.fmt(self._total_at(t, shown)))
        pulse = 1.0
        for k in shown:
            x = (t - self.arrive[k]) / PULSE
            if 0 <= x <= 1 and self.cards[k].get("price_usd"):
                pulse = 1 + 0.08 * math.sin(math.pi * x)
        return img, self.W / 2, self._hud_cy(img.height, 40 * self.u), pulse

    def _hud_at(self, t: float) -> tuple[Image.Image, float, float, float, list[int]]:
        """O painel no instante t do vídeo: sprite, centro, escala do pulso e as cartas do booster atual."""
        current = max((k for k, c in enumerate(self.cards) if c["t"] <= t), default=None)
        pack = self.cards[current]["pack"] if current is not None else 1
        in_pack = [k for k, c in enumerate(self.cards) if c["pack"] == pack]
        shown = [k for k in in_pack if self.cards[k]["t"] <= t]
        slots = tuple(
            ("foil" if self.cards[k].get("foil") else self._rcolor(self.cards[k]["rarity"])) if k in shown else None
            for k in in_pack
        )
        session = None
        if self.n_packs > 1:
            all_shown = [k for k, c in enumerate(self.cards) if c["t"] <= t]
            session = f"Total da sessão: {self.money.fmt(self._total_at(t, all_shown))}"
        hud = self._hud(pack, len(shown), self.money.fmt(self._total_at(t, in_pack)), slots, session)
        pulse = 1.0
        for k in in_pack:
            x = (t - self.arrive[k]) / PULSE
            if 0 <= x <= 1 and self.cards[k].get("price_usd"):
                pulse = 1 + 0.06 * math.sin(math.pi * x)
        return hud, self.W / 2, self._hud_cy(hud.height, 38 * self.u), pulse, in_pack

    def draw(self, frame: np.ndarray, t: float) -> None:
        u = self.u
        hud, hud_cx, hud_cy, pulse = self._panel_at(t)
        if self.hud_off:
            pass
        elif not self.intro and t < HUD_IN:  # sem capa, o painel desce do topo (ou sobe do pé); com capa, ele já está no lugar
            e = ease_out(clamp01(t / HUD_IN))
            blend_scaled(frame, hud, hud_cx, hud_cy + (1 - e) * 40 * u * (1 if self.hud_low else -1), pulse * self.hud_s, e)
        else:
            blend_scaled(frame, hud, hud_cx, hud_cy, pulse * self.hud_s, 1.0)

        for k, c in enumerate([] if self.tags_off else self.cards):  # sem etiquetas, o valor também não voa
            start = c["t"]
            end = self.cards[k + 1]["t"] if k + 1 < len(self.cards) else math.inf
            if not start <= t < end + FADE_OUT:
                continue
            x = clamp01((t - start) / POP_IN)
            scale = 0.82 + 0.18 * ease_out_back(x)
            opacity = clamp01(x * 1.6) * (1 - clamp01((t - end) / FADE_OUT))
            cx, cy = self.tag_pos[k]
            flyer = self.flyers[k]
            fx = (t - start - POP_IN) / FLY
            loose = self.theme.minimal and flyer is not None and not self.hud_off  # sem caixa: o preço aparece e ele mesmo voa
            if not loose or fx < 0:
                blend_scaled(frame, self.tags[k], cx, cy, scale * (1.1 if loose else 1.0), opacity)
            if flyer is not None and not self.hud_off and 0 <= fx <= 1:  # sem painel, o valor não tem para onde voar
                e = ease_in_out(fx)
                if loose:
                    sx, sy = cx, cy
                    tx, ty = hud_cx, hud_cy
                else:
                    sx, sy = cx + self.tags[k].width * 0.28, cy
                    tx, ty = hud_cx + (hud.width / 2 - 178 * u) * self.hud_s, hud_cy - 10 * u * self.hud_s  # centro do total no painel
                px, py = sx + (tx - sx) * e, sy + (ty - sy) * e - math.sin(math.pi * e) * 120 * u
                blend_scaled(frame, flyer, px, py, 1.1 - 0.35 * e, 1 - 0.6 * e ** 3)
        if self.list_events:
            self._draw_lists(frame, t)

    # ---- capa ------------------------------------------------------------------------------

    def _cover_panel(self) -> Image.Image:
        """O painel da capa: o set (e quantos boosters, se mais de um) e o valor pago, grande."""
        u, W, th = self.u, self.W, self.theme
        packs = sorted(self.pack_set)
        names = " + ".join(dict.fromkeys(self.names.get(self.pack_set[p], f"Set {self.pack_set[p]}") for p in packs))
        if len(packs) > 1:
            names = f"{len(packs)} boosters · {names}"
        lines = [(names, "SemiBold", 42 * u, th.white)]
        if self.paid:
            value, currency = self.paid
            lines.append((Money(currency).fmt(value), "ExtraBold", 108 * u, th.white))
        m = Sprite(1, 1)
        max_w = W * 0.88 - 96 * u
        fitted = []
        for text, weight, size, color in lines:  # nome de set longo encolhe para caber
            while m.textlen(text, weight, size) > max_w and size > 22 * u:
                size *= 0.94
            fitted.append((text, weight, size, color))
        gap, pad = 22 * u, 44 * u
        w = min(W * 0.88, max(520 * u, max(m.textlen(t, wt, sz) for t, wt, sz, _ in fitted) + 2 * pad))
        h = 2 * pad + sum(sz for _, _, sz, _ in fitted) + gap * (len(fitted) - 1)
        shadow = 24 * u
        s = Sprite(w + 2 * shadow, h + 2 * shadow)
        s.body([shadow, shadow, shadow + w, shadow + h], 36 * u, th, th.deep(236), outline=th.gold(150), width=2 * u)
        y = shadow + pad
        for text, weight, size, color in fitted:
            s.text((shadow + w / 2, y + size / 2), text, weight, size, color, anchor="mm")
            y += size + gap
        return s.done(shadow=16 * u)

    def _booster_images(self, height: float) -> list[Image.Image]:
        images = []
        for code in [self.pack_set[p] for p in sorted(self.pack_set)][:3]:
            src = self.icons.get(code)
            if src is not None:
                img = src.copy()
                img.thumbnail((round(height), round(height)), Image.LANCZOS)
            else:
                img = self._set_icon(code, height)  # sem foto: o selo com o código do set
            images.append(img)
        return images

    def _chip(self, c: dict, size: float) -> Image.Image:
        """O preço embaixo de uma carta da capa (com o selo FOIL, quando é a foil que vale isso)."""
        u, th = self.u, self.theme
        price = self.money.fmt(c["price_usd"])
        m = Sprite(1, 1)
        h, pad = size * 1.6, size * 0.6
        foil_w = m.textlen(self.foil_text, "Bold", size * 0.48) + size * 0.8 if c.get("foil") else 0
        w = m.textlen(price, "ExtraBold", size) + 2 * pad + (foil_w + pad * 0.5 if foil_w else 0)
        shadow = 12 * u
        s = Sprite(w + 2 * shadow, h + 2 * shadow)
        s.body([shadow, shadow, shadow + w, shadow + h], h / 2, th, th.bg(235), outline=th.gold(150), width=2 * u)
        x = shadow + pad
        if foil_w:
            s.paste(rainbow(round(foil_w), round(h * 0.52), h * 0.26), (x, shadow + h * 0.24))
            s.text((x + foil_w / 2, shadow + h / 2), self.foil_text, "Bold", size * 0.48, (20, 20, 40, 255), anchor="mm")
            x += foil_w + pad * 0.5
        s.text((x, shadow + h / 2), price, "ExtraBold", size, th.price(c["price_usd"]), anchor="lm")
        return s.done(shadow=7 * u)

    def _cover_sprites(self) -> dict:
        """Booster(s) em tamanho de capa, painel com o set e o valor pago, o brilho atrás e, se a pipeline pediu, as
        cartas mais valiosas que podem sair no booster (a mais valiosa no meio), cada uma com o preço embaixo. Em
        retrato, de cima para baixo: booster, cartas e painel; em paisagem, o booster ao lado das cartas e o painel
        embaixo."""
        if self._cover is not None:
            return self._cover
        u, W, H = self.u, self.W, self.H
        panel, gap = self._cover_panel(), 36 * u
        n_packs = len(self.pack_set)
        cards: list[dict] = []
        if not self.chase:
            ph = min(0.44 * H, 0.9 * H - gap - panel.height, 900 * u) * (0.86 if n_packs > 1 else 1)
            images = self._booster_images(ph)
            main = images[0]
            top = (H - (main.height + gap + panel.height)) / 2
            cx, cy, panel_cy = W / 2, top + main.height / 2, top + main.height + gap + panel.height / 2
        else:
            n = len(self.chase)
            ratio = max(c["image"].height / c["image"].width for c in self.chase)
            scales = [CHASE_BIG if k == 0 and n > 1 else 1.0 for k in range(n)]
            row = sum(scales) + 0.06 * (n - 1)  # larguras de carta que a fileira ocupa
            per_w = CHASE_BIG * ratio + 0.06 + 0.11 * 1.6  # altura da fileira (carta maior, folga e preço) por largura
            if H >= W:  # retrato: booster, cartas e painel empilhados
                cw = min(0.9 * W / row, 0.32 * H / per_w)
                ph = min(0.36 * H, 0.92 * H - 2 * gap - cw * per_w - panel.height, 820 * u) * (0.86 if n_packs > 1 else 1)
                images = self._booster_images(ph)
                main = images[0]
                top = (H - (main.height + cw * per_w + panel.height + 2 * gap)) / 2
                cx, cy = W / 2, top + main.height / 2
                row_x, row_top = (W - cw * row) / 2, top + main.height + gap
                panel_cy = row_top + cw * per_w + gap + panel.height / 2
            else:  # paisagem: o booster ao lado das cartas, o painel embaixo
                avail = 0.92 * H - gap - panel.height
                ph = min(0.62 * H, avail) * (0.86 if n_packs > 1 else 1)
                images = self._booster_images(ph)
                main = images[0]
                side = main.width * (1.5 if n_packs > 1 else 1)  # o leque dos outros boosters ocupa mais
                cw = min(avail / per_w, (0.94 * W - side - 2 * gap) / row)
                block = max(main.height, cw * per_w)
                top = (H - (block + gap + panel.height)) / 2
                left = (W - (side + 2 * gap + cw * row)) / 2
                cx, cy = left + side / 2, top + block / 2
                row_x, row_top = left + side + 2 * gap, top + (block - cw * per_w) / 2
                panel_cy = top + block + gap + panel.height / 2
            order = [1, 0, 2] if n == 3 else list(range(n))  # da esquerda para a direita: a mais valiosa no meio
            bottom = row_top + CHASE_BIG * ratio * cw if n > 1 else row_top + ratio * cw
            x = row_x
            for slot, k in enumerate(order):
                c, scale = self.chase[k], scales[k]
                width = cw * scale
                h = width * c["image"].height / c["image"].width
                side_of = slot - (n - 1) / 2  # -1 à esquerda, 0 no meio, 1 à direita
                cards.append({"card": Card3D(c["image"], cw, c.get("foil", False)), "scale": scale, "rank": k,
                              "chip": self._chip(c, 0.11 * cw), "x": x + width / 2, "y": bottom - h / 2,
                              "chip_y": bottom + 0.06 * cw + 0.11 * cw * 0.8, "yaw": -12 * side_of, "roll": 5 * side_of,
                              "phase": 2.1 * slot})
                x += width + 0.06 * cw
        glow = Image.new("RGBA", (round(main.width * 2.2), round(main.height * 1.6)), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse([glow.width * 0.2, glow.height * 0.15, glow.width * 0.8, glow.height * 0.85], fill=self.theme.gold(120))
        glow = glow.filter(ImageFilter.GaussianBlur(70 * u))
        self._cover = {"images": images, "panel": panel, "glow": glow, "cx": cx, "cy": cy, "panel_x": W / 2,
                       "panel_cy": panel_cy, "cards": cards}
        return self._cover

    def _hud_icon(self) -> tuple[float, float, float]:
        """Centro e altura do ícone do set no painel do instante 0: é onde o booster da capa pousa."""
        u = self.u
        hud, cx, cy, _, _ = self._hud_at(0.0)
        h = (176 if self.n_packs > 1 else 150) * u
        icon = self._set_icon(self.pack_set[1] if 1 in self.pack_set else next(iter(self.pack_set.values())), h - 26 * u)
        shadow = 18 * u
        k = self.hud_s
        return (cx + (-hud.width / 2 + shadow + 20 * u + icon.width / 2) * k, cy + (-hud.height / 2 + shadow + h / 2) * k,
                icon.height * k)

    def intro_frame(self, first: np.ndarray, dim: np.ndarray, t: float) -> np.ndarray:
        """Quadro da capa no instante t (0 até self.intro): `first` é o primeiro frame, `dim` ele escurecido e desfocado."""
        u, cov = self.u, self._cover_sprites()
        t_out = self.intro - self.intro_out
        x_in = clamp01(t / self.intro_in)
        x_out = clamp01((t - t_out) / self.intro_out) if self.intro_out else 0.0
        k_bg = ease_in_out(clamp01(t / (0.75 * self.intro_in))) * (1 - ease_in_out(x_out))
        frame = (first * (1 - k_bg) + dim * k_bg).astype(np.uint8)
        cx, cy = cov["cx"], cov["cy"]
        blend_scaled(frame, cov["glow"], cx, cy, 1.0, 0.9 * k_bg)
        hud_op = clamp01((x_out - 0.45) / 0.55)  # o painel do topo aparece enquanto o booster chega
        if hud_op > 0 and not self.hud_off:
            hud, hcx, hcy, _ = self._panel_at(0.0)
            blend_scaled(frame, hud, hcx, hcy, self.hud_s, hud_op)
        x_txt = clamp01((t - 0.35 * self.intro_in) / (0.75 * self.intro_in))
        txt_op = ease_in_out(x_txt) * (1 - clamp01(x_out * 2.5))
        if txt_op > 0:
            blend_scaled(frame, cov["panel"], cov.get("panel_x", cx), cov["panel_cy"] + (1 - ease_out(x_txt)) * 60 * u, 1.0,
                         txt_op)
        self._draw_chase(frame, cov["cards"], t, x_out)

        images = cov["images"]
        floating = math.sin(2 * math.pi * max(0.0, t - self.intro_in) / 2.4) * 7 * u * (1 - x_out)
        rise = (1 - ease_out(x_in)) * 150 * u
        pop = 0.6 + 0.4 * ease_out_back(x_in)
        if self.theme.minimal:  # sem caixa não há ícone: o booster voa até o total e some no caminho
            hud, hx, hy, _ = self._panel_at(0.0)
            hh = hud.height * self.hud_s
        else:
            hx, hy, hh = self._hud_icon()
        e = ease_in_out(x_out)
        side = [(-1, 1), (1, 2)] if len(images) == 3 else [(1, 1)] if len(images) == 2 else []
        for offset, i in side:  # os outros boosters, em leque atrás do primeiro
            img = images[i]
            angle = -3 + 9 * offset
            ox = offset * 0.42 * images[0].width * pop
            blend_posed(frame, img, cx + ox, cy + rise + floating, pop, angle, clamp01(x_in * 2.2) * (1 - clamp01(x_out * 2)))
        main = images[0]
        sweep = (t - (self.intro_in + 0.15)) / 0.8
        if 0 <= sweep <= 1:
            main = shine(main, sweep)
        scale = pop + (hh / main.height - pop) * e
        px, py = cx + (hx - cx) * e, cy + rise + floating + (hy - cy) * e
        fade = 1 - ease_in_out(clamp01((x_out - 0.4) / 0.6)) if self.theme.minimal else 1.0
        blend_posed(frame, main, px, py, scale, (-10 + 7 * ease_out(x_in)) * (1 - e), clamp01(x_in * 2.2) * fade)
        return frame

    def _draw_chase(self, frame: np.ndarray, cards: list[dict], t: float, x_out: float) -> None:
        """As cartas mais valiosas na capa: entram uma depois da outra (a mais valiosa primeiro), balançam devagar em
        2,5D (giro leve, flutuando) e somem quando o booster voa para o painel."""
        u = self.u
        leave = ease_in_out(clamp01(x_out * 2.2))
        for c in sorted(cards, key=lambda c: -c["rank"]):  # a mais valiosa por cima
            start = 0.45 * self.intro_in + 0.12 * c["rank"]
            x = clamp01((t - start) / CHASE_POP)
            opacity = clamp01((t - start) / 0.2) * (1 - leave)
            if x <= 0 or opacity <= 0:
                continue
            ph = c["phase"]
            scale = c["scale"] * (0.55 + 0.45 * ease_out_back(x)) * (1 - 0.2 * leave)
            yaw = c["yaw"] + 9 * math.sin(2 * math.pi * t / 3.4 + ph)
            pitch = 9 + 4 * math.sin(2 * math.pi * t / 4.2 + 1.3 * ph)
            lift = (1 - ease_out(x)) * 70 * u + math.sin(2 * math.pi * t / 2.6 + ph) * 6 * u
            img, (ox, oy) = c["card"].render(yaw, pitch, c["roll"], scale)
            blend(frame, img, round(c["x"] - ox), round(c["y"] + lift - oy), opacity)
            blend_scaled(frame, c["chip"], c["x"], c["chip_y"] + lift, 1.0, opacity)

    # ---- resumo final ----------------------------------------------------------------------

    def summary(self) -> Image.Image:
        u = self.u
        rows = sorted(self.cards, key=lambda c: -(c.get("price_usd") or 0))
        extra = max(0, len(rows) - 12)
        rows = rows[:12]
        w = min(940 * u, self.W - 2 * self.margin)
        row_h = 62 * u
        head = (210 * u if self.n_packs > 1 else 180 * u) + (48 * u if self.paid_usd else 0)
        h = head + len(rows) * row_h + (50 * u if extra else 0) + 40 * u
        shadow = 24 * u
        s = Sprite(w + 2 * shadow, h + 2 * shadow)
        ox, oy = shadow, shadow
        th = self.theme
        s.body([ox, oy, ox + w, oy + h], 36 * u, th, th.deep(242), outline=th.gold(150), width=2 * u)
        title = "RESUMO DO BOOSTER" if self.n_packs == 1 else f"RESUMO · {self.n_packs} BOOSTERS"
        s.text((ox + w / 2, oy + 46 * u), title, "SemiBold", 28 * u, th.gold(), anchor="mm")
        total = sum(c.get("price_usd") or 0 for c in self.cards)
        s.text((ox + w / 2, oy + 112 * u), self.money.fmt(total), "ExtraBold", 80 * u, th.white, anchor="mm")
        if self.n_packs > 1:
            per_pack = " · ".join(
                f"#{p}: {self.money.fmt(sum(c.get('price_usd') or 0 for c in self.cards if c['pack'] == p))}"
                for p in range(1, self.n_packs + 1)
            )
            s.text((ox + w / 2, oy + 168 * u), per_pack, "Medium", 22 * u, th.muted, anchor="mm")
        if self.paid_usd:
            diff = total - self.paid_usd
            pct = f" ({diff / self.paid_usd * 100:+.0f}%)".replace("-", "−")
            line = f"pago {self.money.fmt(self.paid_usd)}  ·  resultado {self.money.fmt(diff, sign=True)}{pct}"
            s.text((ox + w / 2, oy + head - 34 * u), line, "SemiBold", 25 * u, th.result(diff >= 0), anchor="mm")
        y = oy + head
        for i, c in enumerate(rows):
            if i == 0 and not th.minimal:  # sem caixa, a faixa da mais valiosa também sai
                s.rrect([ox + 18 * u, y + 3 * u, ox + w - 18 * u, y + row_h - 3 * u], 18 * u,
                        fill=th.gold(38), outline=th.gold(200), width=2 * u)
            mid = y + row_h / 2
            s.d.ellipse([(ox + 40 * u) * SS, (mid - 9 * u) * SS, (ox + 58 * u) * SS, (mid + 9 * u) * SS],
                        fill=rgba(self._rcolor(c["rarity"])))
            price = self.money.fmt(c.get("price_usd"))
            price_w = s.textlen(price, "Bold", 32 * u)
            name = card_name(c) + (f" - {c['version']}" if c.get("version") else "")
            foil_w = s.textlen(self.foil_text, "Bold", 17 * u) + 36 * u
            room = w - 80 * u - price_w - 40 * u - (foil_w + 18 * u if c.get("foil") else 0)
            while s.textlen(name, "SemiBold", 29 * u) > room and len(name) > 4:
                name = name[:-2].rstrip() + "…"
            s.text((ox + 76 * u, mid), name, "SemiBold", 29 * u, th.white, anchor="lm")
            if c.get("foil"):
                fx = ox + 76 * u + s.textlen(name, "SemiBold", 29 * u) + 14 * u
                s.paste(rainbow(round(foil_w), round(30 * u), 15 * u), (fx, mid - 15 * u))
                s.text((fx + foil_w / 2, mid), self.foil_text, "Bold", 17 * u, (20, 20, 40, 255), anchor="mm")
            s.text((ox + w - 40 * u, mid), price, "Bold", 32 * u, th.price(c.get("price_usd")), anchor="rm")
            y += row_h
        if extra:
            s.text((ox + w / 2, y + 25 * u), f"+ {extra} cartas", "Medium", 24 * u, th.muted, anchor="mm")
        return s.done(shadow=16 * u)


class SealedOverlay(Overlay):
    """Vídeo do registro de selados: cada booster colocado na pilha ganha a etiqueta com o set e o preço; o
    painel do topo conta os boosters e soma o valor; a capa mostra os sets e o resumo agrupa por set."""

    def __init__(self, scan: dict, money: Money, size: tuple[int, int], paid_usd: float | None = None,
                 icons: dict[str, Image.Image] | None = None, names: dict[str, str] | None = None,
                 paid: tuple[float, str] | None = None, intro: float = 0.0, logo: Image.Image | None = None,
                 logo_corner: str = "top-right", logo_opacity: float = 0.6, theme: Theme | None = None,
                 brand: Image.Image | None = None, layout: dict | None = None):
        names = names or {}
        packs = [{**p, "name": p.get("set_name") or names.get(p["set"], f"Set {p['set']}"), "version": None,
                  "rarity": None, "foil": False, "pack": 1} for p in scan["packs"]]
        super().__init__({"cards": packs}, money, size, max(1, len(packs)), paid_usd, icons, names, paid, intro,
                         logo, logo_corner, logo_opacity, theme, brand=brand, layout=layout)

    def _badge(self, c: dict) -> tuple[str, tuple]:
        return "BOOSTER", self.theme.gold()

    def _sets_in_order(self) -> list[str]:
        """Os sets na ordem em que aparecem no vídeo, cada um uma vez."""
        return list(dict.fromkeys(c["set"] for c in self.cards))

    def _sealed_hud(self, code: str | None, shown: int, total_text: str) -> Image.Image:
        key = ("lacrados", code, shown, total_text)
        if key in self._hud_cache:
            return self._hud_cache[key]
        u = self.u
        h = 150 * u
        icon = self._set_icon(code, h - 26 * u) if code else None
        lead = icon.width + 14 * u if icon else 0
        w = 660 * u + lead
        shadow = 18 * u
        s = Sprite(w + 2 * shadow, h + 2 * shadow)
        ox, oy = shadow, shadow
        th = self.theme
        s.body([ox, oy, ox + w, oy + h], 32 * u, th, th.bg(), outline=th.gold(120), width=2 * u)
        if icon:
            s.paste(icon, (ox + 20 * u, oy + (h - icon.height) / 2))
        x0 = ox + 30 * u + lead
        s.text((x0, oy + 34 * u), "SELADOS", "SemiBold", 25 * u, th.gold())
        s.text((x0, oy + 72 * u), f"{shown} {'booster' if shown == 1 else 'boosters'}", "Medium", 27 * u, th.muted)
        s.text((ox + w - 30 * u, oy + h / 2), total_text, "ExtraBold", 62 * u, th.white, anchor="rm")
        img = s.done(shadow=12 * u)
        self._hud_cache[key] = img
        return img

    def _hud_at(self, t: float) -> tuple[Image.Image, float, float, float, list[int]]:
        everything = list(range(len(self.cards)))
        shown = [k for k in everything if self.cards[k]["t"] <= t]
        code = self.cards[shown[-1]]["set"] if shown else (self.cards[0]["set"] if self.cards else None)
        hud = self._sealed_hud(code, len(shown), self.money.fmt(self._total_at(t, shown)))
        pulse = 1.0
        for k in shown:
            x = (t - self.arrive[k]) / PULSE
            if 0 <= x <= 1 and self.cards[k].get("price_usd"):
                pulse = 1 + 0.06 * math.sin(math.pi * x)
        return hud, self.W / 2, self._hud_cy(hud.height, 38 * self.u), pulse, everything

    def _hud_icon(self) -> tuple[float, float, float]:
        u = self.u
        hud, cx, cy, _, _ = self._hud_at(0.0)
        h = 150 * u
        icon = self._set_icon(self.cards[0]["set"], h - 26 * u)
        shadow = 18 * u
        k = self.hud_s
        return (cx + (-hud.width / 2 + shadow + 20 * u + icon.width / 2) * k, cy + (-hud.height / 2 + shadow + h / 2) * k,
                icon.height * k)

    def _cover_sprites(self) -> dict:
        """Capa: os boosters dos primeiros sets em leque e o painel com quantos são (o valor fica para o fim)."""
        if self._cover is not None:
            return self._cover
        n = len(self.cards)
        sets = self._sets_in_order()
        self.pack_set = {i + 1: code for i, code in enumerate(sets[:3])}  # a capa da abertura usa o mapa booster→set
        cover = super()._cover_sprites()
        u, W = self.u, self.W
        th = self.theme
        lines = [("REGISTRO DE SELADOS", "SemiBold", 30 * u, th.gold()),
                 (f"{n} {'booster' if n == 1 else 'boosters'}", "ExtraBold", 96 * u, th.white),
                 (f"{len(sets)} {'set' if len(sets) == 1 else 'sets'}", "SemiBold", 34 * u, th.muted)]
        if self.paid:
            lines.append((f"pago {Money(self.paid[1]).fmt(self.paid[0])}", "SemiBold", 34 * u, th.white))
        m = Sprite(1, 1)
        pad, gap = 44 * u, 16 * u
        w = min(W * 0.88, max(560 * u, max(m.textlen(t, wt, sz) for t, wt, sz, _ in lines) + 2 * pad))
        h = 2 * pad + sum(sz for _, _, sz, _ in lines) + gap * (len(lines) - 1)
        shadow = 24 * u
        s = Sprite(w + 2 * shadow, h + 2 * shadow)
        s.body([shadow, shadow, shadow + w, shadow + h], 36 * u, th, th.deep(236), outline=th.gold(150), width=2 * u)
        y = shadow + pad
        for text, weight, size, color in lines:
            s.text((shadow + w / 2, y + size / 2), text, weight, size, color, anchor="mm")
            y += size + gap
        cover["panel"] = s.done(shadow=16 * u)
        main, gap = cover["images"][0], 36 * u  # recentraliza com o painel novo (outra altura)
        top = (self.H - (main.height + gap + cover["panel"].height)) / 2
        cover.update(cy=top + main.height / 2, panel_cy=top + main.height + gap + cover["panel"].height / 2)
        self.pack_set = {1: self.cards[0]["set"]} if self.cards else {}
        return cover

    def summary(self) -> Image.Image:
        """Resumo: o total, quantos boosters e, por set, quantos e quanto valem (do que vale mais)."""
        u = self.u
        groups: dict[str, list[dict]] = {}
        for c in self.cards:
            groups.setdefault(c["set"], []).append(c)
        rows = sorted(groups.items(), key=lambda kv: -sum(c.get("price_usd") or 0 for c in kv[1]))
        extra = max(0, len(rows) - 12)
        rows = rows[:12]
        w = min(940 * u, self.W - 2 * self.margin)
        row_h = 62 * u
        head = 210 * u + (48 * u if self.paid_usd else 0)
        h = head + len(rows) * row_h + (50 * u if extra else 0) + 40 * u
        shadow = 24 * u
        s = Sprite(w + 2 * shadow, h + 2 * shadow)
        ox, oy = shadow, shadow
        th = self.theme
        s.body([ox, oy, ox + w, oy + h], 36 * u, th, th.deep(242), outline=th.gold(150), width=2 * u)
        s.text((ox + w / 2, oy + 46 * u), "RESUMO DOS SELADOS", "SemiBold", 28 * u, th.gold(), anchor="mm")
        total = sum(c.get("price_usd") or 0 for c in self.cards)
        s.text((ox + w / 2, oy + 112 * u), self.money.fmt(total), "ExtraBold", 80 * u, th.white, anchor="mm")
        n = len(self.cards)
        s.text((ox + w / 2, oy + 168 * u), f"{n} {'booster' if n == 1 else 'boosters'} · {len(groups)} "
               f"{'set' if len(groups) == 1 else 'sets'}", "Medium", 24 * u, th.muted, anchor="mm")
        if self.paid_usd:
            diff = total - self.paid_usd
            pct = f" ({diff / self.paid_usd * 100:+.0f}%)".replace("-", "−")
            line = f"pago {self.money.fmt(self.paid_usd)}  ·  resultado {self.money.fmt(diff, sign=True)}{pct}"
            s.text((ox + w / 2, oy + head - 34 * u), line, "SemiBold", 25 * u, th.result(diff >= 0), anchor="mm")
        y = oy + head
        for i, (code, items) in enumerate(rows):
            if i == 0 and not th.minimal:  # sem caixa, a faixa da mais valiosa também sai
                s.rrect([ox + 18 * u, y + 3 * u, ox + w - 18 * u, y + row_h - 3 * u], 18 * u,
                        fill=th.gold(38), outline=th.gold(200), width=2 * u)
            mid = y + row_h / 2
            icon = self._set_icon(code, 48 * u)
            s.paste(icon, (ox + 40 * u, mid - icon.height / 2))
            value = sum(c.get("price_usd") or 0 for c in items)
            price = self.money.fmt(value)
            price_w = s.textlen(price, "Bold", 32 * u)
            name = f"{items[0]['name']}  ×{len(items)}"
            room = w - 120 * u - price_w - 40 * u
            while s.textlen(name, "SemiBold", 29 * u) > room and len(name) > 4:
                name = name[:-2].rstrip() + "…"
            s.text((ox + 100 * u, mid), name, "SemiBold", 29 * u, th.white, anchor="lm")
            s.text((ox + w - 40 * u, mid), price, "Bold", 32 * u, th.price(value), anchor="rm")
            y += row_h
        if extra:
            s.text((ox + w / 2, y + 25 * u), f"+ {extra} sets", "Medium", 24 * u, th.muted, anchor="mm")
        return s.done(shadow=16 * u)


# o fundo do site (web/glass.css): o véu das duas primeiras cores do jogo e as cartas sem desenho nas quatro cores, que
# flutuam no site e aqui ficam paradas. Por carta: largura (% do lado menor), cores, desfoque, opacidade, posição
# (esquerda ou direita, topo ou base, em % da largura/altura ou do lado menor) e giro
GAME_COLORS = {
    "lorcana": ("#3B6CF6", "#E14BD8", "#8B5CF6", "#38BDF8"),
    "magic": ("#E8452C", "#F59E0B", "#C0265F", "#FB7185"),
    "pokemon": ("#2B6FF0", "#FFCC00", "#22B8CF", "#F97316"),
}
SITE_CARDS = [  # (w, cor, cor2, blur, opacidade, (x, y) do centro em fração do quadro, giro em graus, aperto 3D)
    (30, 0, 2, 3, .8, (0.07, 0.24), -14, .92), (17, 1, 0, 0, 1, (0.86, 0.12), 12, .94), (11, 3, 2, 1.5, .7, (0.48, 0.38), -6, .96),
    (34, 2, 1, 4, .75, (0.93, 0.62), 18, .9), (16, 1, 3, 0, 1, (0.17, 0.74), 8, .93), (22, 0, 1, 0, 1, (0.62, 0.86), -18, .95),
    (10, 2, 0, 2, .6, (0.72, 0.20), 24, .97), (26, 3, 0, 2, 1, (0.06, 0.96), -24, .92),
]


def site_backdrop(size: tuple[int, int], game: str | None, theme: Theme, cards: float = 1.0) -> np.ndarray:
    """O fundo do site como quadro do vídeo (RGB, float32): o fundo escuro (ou o claro, num painel claro), o véu das cores
    do jogo e as cartas sem desenho flutuando, no lugar do vídeo desfocado da capa e do resumo. `cards` é o quanto as
    cartas do fundo aparecem (0 tira; a imagem do deck usa menos, para não concorrer com as cartas dele)."""
    W, H = size
    vmin = min(W, H) / 100
    colors = [rgba(c)[:3] for c in GAME_COLORS.get(game or "lorcana", GAME_COLORS["lorcana"])]
    light = theme.light
    base = np.array((231, 234, 243) if light else (6, 9, 20), np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    canvas = np.empty((H, W, 3), np.float32)
    canvas[:] = base
    for (cx, cy, rad), color, alpha in (((0.1, 0.0, 0.6), colors[0], 0.16), ((1.0, 1.0, 0.6), colors[1], 0.13)):
        d = np.sqrt(((xx - cx * W) / (rad * 100 * vmin)) ** 2 + ((yy - cy * H) / (rad * 85 * vmin)) ** 2)
        k = np.clip(1 - d, 0, 1)[..., None] * alpha * (1.8 if light else 1.0)
        canvas = canvas * (1 - k) + np.array(color, np.float32) * k
    if cards <= 0:
        return canvas
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for w_vmin, c1, c2, blur, opacity, (fx, fy), angle, squash in SITE_CARDS:
        cw = w_vmin * vmin * squash
        ch = w_vmin * vmin * 88 / 63
        s = 2
        card = Image.new("RGBA", (round(cw * s), round(ch * s)), (0, 0, 0, 0))
        a, b = np.array(colors[c1], np.float32), np.array(colors[c2], np.float32)
        t = np.linspace(0, 1, card.height, dtype=np.float32)[:, None, None] * np.ones((1, card.width, 1), np.float32)
        grad = a * (1 - t) + (a * 0.55 + b * 0.45) * t
        diag = np.clip(1 - (np.add.outer(np.arange(card.height), np.arange(card.width)) / (card.width + card.height)) / 0.38, 0, 1)[..., None]
        rgb = grad * (1 - 0.55 * diag * 0.55) + 255 * 0.55 * diag * 0.55
        shape = Image.new("L", card.size, 0)
        ImageDraw.Draw(shape).rounded_rectangle([0, 0, card.width - 1, card.height - 1], radius=0.055 * card.width, fill=255)
        card = Image.fromarray(np.dstack([rgb.clip(0, 255).astype(np.uint8), np.asarray(shape)]), "RGBA")
        d = ImageDraw.Draw(card)
        d.rounded_rectangle([0.06 * card.width, 0.06 * card.height, 0.94 * card.width, 0.94 * card.height],
                            radius=0.035 * card.width, outline=(255, 255, 255, 115), width=max(1, round(1.5 * s)))
        m = card.width * 0.13
        cxm, cym = card.width / 2, card.height / 2
        d.polygon([(cxm, cym - m), (cxm + m, cym), (cxm, cym + m), (cxm - m, cym)], outline=(255, 255, 255, 115))
        card = card.resize((round(cw), round(ch)), Image.LANCZOS).rotate(-angle, Image.BICUBIC, expand=True)
        if blur:
            card = card.filter(ImageFilter.GaussianBlur(blur * vmin / 6))
        card.putalpha(card.getchannel("A").point(lambda v, o=opacity * (0.7 if light else 0.85) * min(1.0, cards): int(v * o)))
        layer.alpha_composite(card, (round(fx * W - card.width / 2), round(fy * H - card.height / 2)))
    a = np.asarray(layer, np.float32)
    k = a[..., 3:4] / 255
    return canvas * (1 - k) + a[..., :3] * k


def chase_cards(settings: Settings, con, codes: list[str], n: int = 3) -> list[dict]:
    """As `n` cartas mais valiosas que podem sair nos boosters dos sets `codes`: cada carta uma vez, pelo acabamento
    que vale mais (a foil também sai no booster), com o preço de mercado de agora e a imagem oficial. Ficam de fora
    as promos e, no Magic, o que o Scryfall diz que não sai em booster; carta sem preço ou sem imagem não entra."""
    from .index import image_path

    if not codes:
        return []
    ranked = []
    for r in con.execute(f"SELECT id, set_code, name, rarity, usd, usd_foil, raw, game FROM cards"
                         f" WHERE set_code IN ({','.join('?' * len(codes))})", codes):
        game = games.get(r["game"])
        if (r["rarity"] or "").lower() == "promo":
            continue
        if r["game"] == "magic" and json.loads(r["raw"] or "{}").get("booster") is False:
            continue
        prices = [(v, foil) for v, foil in ((r["usd"], False), (r["usd_foil"], True)) if v is not None]
        if not prices:
            continue
        usd, foil = max(prices, key=lambda p: p[0])
        ranked.append((usd, foil and r["rarity"] not in game.foil_only, r))
    out = []
    for usd, foil, r in sorted(ranked, key=lambda x: -x[0]):
        path = image_path(settings, r["set_code"], r["id"])
        try:
            img = Image.open(path).convert("RGBA")
        except OSError:  # imagem que não baixou: vai a próxima
            continue
        out.append({"card_id": r["id"], "name": r["name"], "price_usd": usd, "foil": foil, "image": img})
        if len(out) == n:
            break
    return out


def brand_logo(game: str | None) -> Image.Image | None:
    """O logo do cardline que vai no canto do vídeo: o ícone da marca na cor do jogo (o mesmo do topo da página)."""
    base = Path(__file__).parent / "web" / "brand"
    for name in (f"{game or 'lorcana'}-dark-icon.png", "lorcana-dark-icon.png", "icon.png"):
        try:
            return Image.open(base / name).convert("RGBA")
        except OSError:
            continue
    return None


def list_cover_images(settings: Settings, con, events: list[list[dict]]) -> dict[str, Image.Image]:
    """As imagens das cartas dos leques das listas do vídeo (as que não baixaram ficam de fora)."""
    from .index import image_path

    ids = list(dict.fromkeys(i for ev in events for x in ev for i in x.get("cover", [])))
    out = {}
    for r in con.execute(f"SELECT id, set_code FROM cards WHERE id IN ({','.join('?' * len(ids))})", ids) if ids else []:
        try:
            out[r["id"]] = Image.open(image_path(settings, r["set_code"], r["id"])).convert("RGBA")
        except OSError:
            continue
    return out


def set_art(settings: Settings, con, scan: dict) -> tuple[dict[str, Image.Image], dict[str, str]]:
    """A foto do booster (o ícone do painel) e o nome de cada set das cartas (ou dos boosters) do scan."""
    items = scan["packs"] if scan.get("kind") == "lacrados" else scan["cards"]
    codes = sorted({c["set"] for c in items})
    icons, names = {}, {}
    for r in con.execute(f"SELECT code, name, icon FROM sets WHERE code IN ({','.join('?' * len(codes))})", codes):
        names[r["code"]] = r["name"]
        if r["icon"] and (settings.root / r["icon"]).exists():
            icons[r["code"]] = Image.open(settings.root / r["icon"]).convert("RGBA")
    return icons, names


def _png_url(img: Image.Image, k: float) -> str:
    """O sprite num PNG em data URL, reduzido por `k` (a prévia não precisa do tamanho do vídeo)."""
    if k < 1:
        img = img.resize((max(1, round(img.width * k)), max(1, round(img.height * k))), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=False)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def studio_parts(settings: Settings, scan: dict, money: Money, size: tuple[int, int], t: float, colors: dict | None = None,
                 layout: dict | None = None, width: int = 540) -> dict:
    """As peças do quadro do Estúdio no instante `t` do vídeo (sem a capa): o painel do total e a etiqueta da carta (ou do
    booster) que está na tela, desenhados pelo mesmo código do vídeo, cada um num PNG transparente com o centro (`x`, `y`)
    e a caixa com o tamanho 1 (`w`, `h`), em frações do quadro, e o tamanho de agora (`s`). Os logos a página desenha."""
    sealed = scan.get("kind") == "lacrados"
    icons, names = set_art(settings, db.connect(settings.db_path), scan)
    theme = Theme.of(colors)
    set_backdrop(site_backdrop(size, scan.get("game"), theme) if theme.glass else None)
    if sealed:
        ov = SealedOverlay(scan, money, size, None, icons, names, theme=theme, layout=layout)
    else:
        ov = Overlay(scan, money, size, games.pack_size(settings, scan.get("game")), None, icons, names, theme=theme,
                     layout=layout)
    W, H = size
    k = width / W
    hud, cx, cy, _ = ov._panel_at(t)
    out = {"hud": None if ov.hud_off else {"src": _png_url(hud, k), "x": float(cx / W), "y": float(cy / H), "w": hud.width / W,
                                            "h": hud.height / H, "s": ov.hud_s, "pos": "baixo" if ov.hud_low else "alto"}, "tag": None}
    shown = [i for i, c in enumerate(ov.cards) if c["t"] <= t]
    if shown and not ov.tags_off:
        i = shown[-1]
        tag, (tx, ty) = ov.tags[i], ov.tag_pos[i]
        ts = (layout or {}).get("tag", {}).get("s", 1.0)
        out["tag"] = {"src": _png_url(tag, k), "x": float(tx / W), "y": float(ty / H), "w": tag.width / ts / W, "h": tag.height / ts / H,
                      "s": ts}
    return out


def render(
    settings: Settings, scan: dict, out: Path, money: Money, progress: Progress, paid_usd: float | None = None,
    paid: float | None = None, paid_currency: str | None = None, logo: Image.Image | None = None,
    colors: dict | None = None, top_cards: bool = False, mute: bool = False, list_events: list[list[dict]] | None = None,
    brand: bool = False, layout: dict | None = None, times: dict | None = None, turn: int | None = None,
    camera: dict | None = None,
) -> Path:
    """Gera o vídeo com overlay e, ao lado, a capa (`.jpg`) e os tempos (`.json`: capa, resumo e fim). Com
    `top_cards`, a capa mostra as 3 cartas mais valiosas que podem sair no booster (e dura um pouco mais). Com
    `list_events` (por carta, a evolução de cada lista em que ela é nova: `lists.run_progress`), a carta nova para uma
    lista ganha o cartão dela com a barra subindo. Com `mute`,
    o som original do vídeo sai e ficam só os efeitos (a narração, depois, também não o traz de volta). `layout`: o lugar
    das peças que a pessoa mexeu no Estúdio (`parse_layout`). `times`: quanto duram a capa e o resumo, mexidos na linha
    do tempo (`parse_timeline`). `turn`: o giro do vídeo enviado (`parse_turn`), com as cartas giradas junto. `camera`: a camada
    da câmera frontal (`parse_camera`; o arquivo mora ao lado de `out`), no canto ou com a tela dividida."""
    sealed = scan.get("kind") == "lacrados"
    scan = turned_scan(scan, turn)
    if not (scan["packs"] if sealed else scan["cards"]):
        raise RuntimeError("Nenhum booster identificado; nada para sobrepor." if sealed
                           else "Nenhuma carta identificada; nada para sobrepor.")
    video = settings.root / scan["video"]
    info = probe(video).turned(turn)
    size = info.scaled(settings.output_short_side)
    cam_path = out.parent / camera["file"] if camera and not camera.get("hidden") else None
    if cam_path and not cam_path.is_file():
        cam_path = None
    split = split_side(size) if cam_path and camera.get("mode") == "dividir" else None
    scan = split_scan(scan, split)  # com a tela dividida, as cartas ficam na metade do vídeo principal
    con = db.connect(settings.db_path)
    icons, names = set_art(settings, con, scan)
    chase = []
    if top_cards and not sealed and settings.intro_seconds > 0:  # o set de cada booster é o mais comum entre as cartas dele
        packs = {c["pack"] for c in scan["cards"]}
        chase = chase_cards(settings, con, sorted({Counter(c["set"] for c in scan["cards"] if c["pack"] == p)
                                                   .most_common(1)[0][0] for p in packs}))
    intro = intro_seconds(settings, times, bool(chase))
    outro = outro_seconds(settings, times)
    segments = (times or {}).get("segments") or None  # os trechos tirados e acelerados na linha do tempo do Estúdio
    corner = settings.logo_corner if settings.logo_corner in CORNERS else CORNERS[0]
    paid_as = (paid, paid_currency or "BRL") if paid else None
    theme = Theme.of(colors)
    brand_img = brand_logo(scan.get("game")) if brand else None
    backdrop = site_backdrop(size, scan.get("game"), theme) if theme.site_bg else None
    set_backdrop(backdrop if theme.glass else None)  # com o vidro, os painéis mostram o fundo do site atrás
    if sealed:
        ov = SealedOverlay(scan, money, size, paid_usd, icons, names, paid_as, intro, logo, corner, settings.logo_opacity,
                           theme, brand=brand_img, layout=layout)
    else:
        ov = Overlay(scan, money, size, games.pack_size(settings, scan.get("game")), paid_usd, icons, names, paid_as,
                     intro, logo, corner, settings.logo_opacity, theme, chase, list_events,
                     list_cover_images(settings, con, list_events or []), brand_img, layout)
    tmp = out.with_name(out.stem + ".imagem.part.mp4")  # o vídeo anterior continua válido até o novo ficar pronto
    writer = VideoWriter(tmp, size, FPS)  # o som entra depois, misturado com o "ka-ching" de cada carta
    written = 0
    frames = read_frames(info, settings.output_short_side, fps=FPS)
    if cam_path:
        frames = with_camera(frames, cam_path, camera, size)
    first = next(frames)
    n_intro = round(intro * FPS)
    total_frames = int(info.duration * FPS) + n_intro
    poster = None
    if n_intro:  # capa: o primeiro frame parado, com o booster e o valor pago
        sharp = first.astype(np.float32)
        dim = np.asarray(Image.fromarray(first).filter(ImageFilter.GaussianBlur(10 * ov.u))).astype(np.float32) * 0.5
        if theme.site_bg:  # o fundo do site no lugar do vídeo desfocado
            dim = backdrop
        poster_at = min(n_intro - 1, round((ov.intro_in + (0.9 if ov.chase else 0.5)) * FPS))  # as cartas já entraram
        for j in range(n_intro):
            canvas = ov.intro_frame(sharp, dim, j / FPS)
            ov.stamp(canvas)
            writer.write(canvas)
            written += 1
            if j == poster_at:
                poster = canvas
            progress(0.95 * j / total_frames, f"Renderizando a capa ({j}/{n_intro} frames)")
    for i, frame in enumerate(itertools.chain([first], frames)):
        if not kept_frame(segments, i, FPS):  # o trecho tirado some; o acelerado fica com um quadro a cada 2 ou 4
            continue
        canvas = frame.copy()
        ov.draw(canvas, i / FPS)
        ov.stamp(canvas)
        writer.write(canvas)
        written += 1
        progress(0.95 * (n_intro + i) / total_frames, f"Renderizando vídeo ({n_intro + i}/{total_frames} frames)")
    # segura o último frame até a soma da última carta terminar de animar
    t = (i + 1) / FPS
    hold = max(ov.arrive) + COUNT_UP + 0.4
    marked = [c["t"] for c, ev in zip(ov.cards, list_events or []) if ev]
    if marked:  # a evolução da última lista marcada também termina de aparecer
        hold = max(hold, marked[-1] + POP_IN + LIST_SHOW + LIST_FADE)
    while t < hold:
        canvas = frame.copy()
        ov.draw(canvas, t)
        ov.stamp(canvas)
        writer.write(canvas)
        written += 1
        t += 1 / FPS
    summary_at = written / FPS if segments else intro + t  # sem trechos editados, a conta de sempre (o vídeo sai igual)
    # resumo: crossfade do último frame (com overlay) para ele mesmo desfocado e escurecido,
    # e o painel entrando por cima
    last = canvas.astype(np.float32)
    bg = Image.fromarray(frame).filter(ImageFilter.GaussianBlur(14 * ov.u))
    bg = (np.asarray(bg).astype(np.float32) * 0.45).astype(np.uint8)
    if theme.site_bg:
        bg = backdrop.astype(np.uint8)
    ov.stamp(bg)  # o logo fica igual durante a transição (os dois lados já têm ele)
    bg = bg.astype(np.float32)
    panel = ov.summary()
    out_frame = canvas
    for j in range(int(outro * FPS)):
        x = clamp01(j / (0.45 * FPS))
        out_frame = (last * (1 - x) + bg * x).astype(np.uint8)
        e = ease_out_back(x)
        blend_scaled(out_frame, panel, ov.W / 2, ov.H / 2 + (1 - e) * 60 * ov.u, 0.94 + 0.06 * e, clamp01(x * 1.4))
        writer.write(out_frame)
        written += 1
    writer.close()
    set_backdrop(None)
    # som: o original depois da capa, o "ka-ching" quando a etiqueta de cada carta aparece e os aplausos quando
    # a soma alcança o valor pago
    progress(0.97, "Misturando o som")
    celebration = ov.celebration_time()
    dur = info.duration
    at = lambda x: intro + (out_of(segments, x, dur) if x < dur else out_of(segments, dur, dur) + x - dur)  # noqa: E731
    effects = {"sounds": [round(at(c["t"]), 3) for c in ov.cards] if settings.card_sound_volume > 0 else [],
               "sound_volume": settings.card_sound_volume,
               "celebration": round(at(celebration), 3) if celebration is not None and settings.celebration_volume > 0 else None,
               "celebration_volume": settings.celebration_volume}
    if segments:
        effects["segments"] = segments  # a narração e o som original seguem os mesmos trechos
    if split:
        effects["split"] = split  # e vai para a metade do vídeo principal, com a tela dividida
    if turn:
        effects["turn"] = turn  # o rastro das cartas (os textos "fora da carta" da narração) gira junto
    track = out.with_name(out.stem + ".som.wav")
    try:
        original = video if info.has_audio and not mute else None
        audio.write_wav(track, audio.soundtrack(original, intro, written / FPS, effects))
        mixed = out.with_suffix(".part.mp4")
        subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-i", str(tmp), "-i", str(track), "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(mixed)],
                       check=True, capture_output=True)
        mixed.replace(out)
    finally:
        tmp.unlink(missing_ok=True)
        track.unlink(missing_ok=True)
    # capa do vídeo na página: a capa do começo (sem spoiler); sem capa, o resumo final
    image = Image.fromarray(poster if poster is not None else out_frame)
    image.thumbnail((720, 720))
    image.save(out.with_suffix(".jpg"), quality=85)
    timing = {"intro": intro, "summary": round(summary_at, 3), **({"layout": layout} if layout else {}),
              "end": round(summary_at + int(outro * FPS) / FPS, 3), **effects,
              "chase": [{"card_id": c["card_id"], "price_usd": c["price_usd"], "foil": c["foil"]} for c in chase]}
    if mute:
        timing["mute"] = True  # a narração lê daqui: sem o som original, ela também não o mistura
    out.with_suffix(".json").write_text(json.dumps(timing))
    return out


def timing(video: Path) -> dict:
    """Tempos do vídeo com overlay (capa, resumo, fim); vídeos de antes da capa não têm o .json."""
    path = video.with_suffix(".json")
    return json.loads(path.read_text()) if path.exists() else {"intro": 0.0}
