"""Cadastro com várias cartas à vista (uma página de fichário, cartas abertas em fileiras na mesa, a câmera passeando por cima):
cada carta física é um rastro, identificado pela posição dela NA MESA, não no quadro.

O segmentador de página (`scan._segment_grid`) juntava todos os quadros da mesma carta num evento só e abria outro só se ela
sumisse por mais de 3 s: quatro cópias iguais lado a lado, no mesmo quadro, viravam uma. Aqui:

* `Pan` estima, quadro a quadro, quanto a imagem andou (correlação de fase numa miniatura em cinza): a câmera passeando;
* a posição de cada carta é convertida para coordenadas da mesa, em LARGURAS DE CARTA (a posição no quadro, contada a partir do
  centro e dividida pela largura da carta naquele quadro, menos o quanto a câmera andou até ali, também em larguras): a câmera
  chega perto e se afasta, e uma medida em fração do quadro mudaria de escala a cada zoom;
* uma carta casada é a continuação de um rastro da mesma arte que está no mesmo lugar da mesa (a menos de meia largura de
  carta); sem rastro por perto, é uma carta nova. Duas cópias iguais lado a lado são dois rastros, e a mesma carta que sai
  do quadro e volta (a câmera passa de novo) continua o dela, se voltar em até `GAP_S`;
* o deslocamento é refeito com as próprias cartas (a mediana de quanto as cartas já rastreadas andaram), o que segura o erro
  que a estimativa pela imagem acumularia numa panorâmica longa.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator

import cv2
import numpy as np

GAP_S = 3.0  # o rastro que some por mais que isso e reaparece NO MESMO ENQUADRAMENTO é outra cópia (a página virou)
REVISIT = 0.55  # ...mas se a câmera se afastou mais que isso (larguras de carta) de onde o rastro foi visto, a carta saiu do quadro
#                 e voltou: continua o rastro dela, com folga maior (`REVISIT_PLACE`) pelo erro acumulado da panorâmica
REVISIT_PLACE = 0.9
SAME_PLACE = 0.5  # a menos de tanta largura de carta do rastro, na mesa, é a mesma carta
APART = 1.0  # o rastro fraco só vale por uma carta firme igual a no mínimo tantas larguras de distância (outra cópia, não a mesma)
DEFAULT_WIDTH = 0.6  # a largura da carta no quadro (fração) enquanto nenhuma carta foi vista
THUMB = 192  # largura da miniatura em que se estima o deslocamento
MIN_RESPONSE = 0.05  # abaixo disso a correlação não é confiável (a mão cobrindo tudo): vale o deslocamento anterior


class Pan:
    """O quanto a imagem andou de um quadro para o seguinte, em fração do quadro: (dx, dy), medido por correlação de fase."""

    def __init__(self) -> None:
        self.prev: np.ndarray | None = None
        self.last = (0.0, 0.0)
        self.window: np.ndarray | None = None

    def update(self, frame: np.ndarray) -> tuple[float, float]:
        h, w = frame.shape[:2]
        small = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY), (THUMB, max(8, round(THUMB * h / w))),
                           interpolation=cv2.INTER_AREA).astype(np.float32)
        if self.window is None or self.window.shape != small.shape:
            self.window = cv2.createHanningWindow((small.shape[1], small.shape[0]), cv2.CV_32F)
        shift = (0.0, 0.0)
        if self.prev is not None and self.prev.shape == small.shape:
            (dx, dy), response = cv2.phaseCorrelate(self.prev, small, self.window)
            shift = (dx / small.shape[1], dy / small.shape[0]) if response >= MIN_RESPONSE else self.last
        self.prev, self.last = small, shift
        return shift


def with_pans(frames: Iterable[np.ndarray], pans: dict[int, tuple[float, float]]) -> Iterator[np.ndarray]:
    """Os mesmos quadros, anotando em `pans[i]` o quanto a imagem andou do quadro i-1 para o i."""
    pan = Pan()
    for i, frame in enumerate(frames):
        pans[i] = pan.update(frame)
        yield frame


def travel(records: list[dict]) -> float:
    """O quanto a câmera andou de um lado a outro do vídeo, em larguras do quadro (o maior entre x e y). Uma pilha filmada de
    cima quase não anda (a #88: 0,05); a mesa com a câmera passeando anda várias larguras (a #91: 6,3)."""
    if not any("pan" in r for r in records):
        return 0.0
    path = np.cumsum([np.asarray(r.get("pan", (0.0, 0.0)), np.float32) for r in sorted(records, key=lambda r: r["i"])], axis=0)
    return float((path.max(axis=0) - path.min(axis=0)).max())


def _center(quad) -> np.ndarray:
    return np.asarray(quad, np.float32).mean(axis=0)


def _width(quad) -> float:
    q = np.asarray(quad, np.float32)
    return float(np.linalg.norm(q[1] - q[0])) or 1e-3


def segment(records: list[dict], fps: float, key: Callable[[int], object], firm: int, min_run: int,
            weak: list | None = None, same_name: Callable[[int, int], bool] | None = None) -> list[dict]:
    """Os rastros das cartas, no formato de `scan._segment_grid` (cada frame com a carta como `matches[0]`). Cada registro
    traz `pan` (o quanto a imagem andou desde o quadro anterior); sem ele a câmera é tratada como parada. `key` é a arte; a
    mesma carta (`same_name`) em outra impressão, no mesmo lugar da mesa, é o mesmo rastro (o reconhecimento alternou)."""
    tracks: list[dict] = []
    camera = np.zeros(2, np.float32)  # o quanto a câmera andou desde o começo, em larguras de carta
    gap = round(GAP_S * fps)
    scale = DEFAULT_WIDTH  # a largura da carta no quadro: muda com o zoom
    for rec in sorted(records, key=lambda r: r["i"]):
        i = rec["i"]
        matches = sorted(rec.get("grid", []), key=lambda m: -m["inliers"])
        if matches:
            scale = float(np.median([_width(m["quad"]) for m in matches]))
        camera += np.asarray(rec.get("pan", (0.0, 0.0)), np.float32) / scale
        used: set[int] = set()
        links: list[tuple[dict, dict, np.ndarray]] = []
        for m in matches:
            place = (_center(m["quad"]) - 0.5) / scale - camera  # o centro do quadro é a origem: o zoom o mantém no lugar
            best, best_d = None, 9.0
            for t in tracks:
                if id(t) in used:
                    continue
                same_art = t["art"] == key(m["card"])
                if not same_art and not (same_name and same_name(t["entry"], m["card"])):
                    continue
                if i - t["last"] <= gap:
                    limit = SAME_PLACE
                elif t["away"] >= REVISIT:  # a câmera se afastou de onde a carta estava (e pode ter voltado)
                    limit = REVISIT_PLACE  # saiu do quadro e voltou
                else:
                    continue  # a página virou: outra cópia
                d = float(np.linalg.norm(place - t["place"]))
                if d < limit and d - (0.0 if same_art else 0.1) < best_d:  # a mesma arte ganha de uma impressão parecida
                    best, best_d = t, d - (0.0 if same_art else 0.1)
            if best is not None:
                used.add(id(best))
                links.append((best, m, place))
            else:
                t = {"art": key(m["card"]), "entry": m["card"], "place": place, "frames": [], "last": i, "camera": camera.copy(), "away": 0.0}
                tracks.append(t)
                used.add(id(t))
                links.append((t, m, place))
        # refaz o deslocamento com as cartas que já eram rastros: se todas andaram a mais (ou a menos) que o previsto, a
        # câmera andou isso a mais
        old = [(t, place) for t, m, place in links if t["frames"] and i - t["last"] <= 2]
        if old:
            err = np.median([place - t["place"] for t, place in old], axis=0)
            camera += err
            links = [(t, m, place - err) for t, m, place in links]
        for t, m, place in links:
            t["frames"].append({"i": i, "matches": [m], "crop": m["crop"], "sharpness": m["sharpness"]})
            t["place"] = place if len(t["frames"]) == 1 else 0.7 * t["place"] + 0.3 * place
            t["last"] = i
            t["camera"] = camera.copy()
            t["away"] = 0.0
        for t in tracks:  # o quanto a câmera já se afastou de onde cada rastro foi visto pela última vez
            if t["last"] != i:
                t["away"] = max(t["away"], float(np.linalg.norm(camera - t["camera"])))
    best = lambda t: max(t["frames"], key=lambda f: f["matches"][0]["inliers"])["matches"][0]["card"]  # noqa: E731
    firm_in = lambda t: max(f["matches"][0]["inliers"] for f in t["frames"]) >= firm  # noqa: E731
    long_enough = [t for t in tracks if len(t["frames"]) >= min_run]
    firm_tracks = [t for t in long_enough if firm_in(t)]

    def twin(t: dict) -> bool:
        """Uma cópia a mais de uma carta firme: o mesmo desenho (ou o mesmo nome) noutro lugar da mesa. Cartas escuras, de capa
        preta, leem fraco (8 a 11 pontos) mesmo paradas: a vizinha igual que firmou prova a carta. E é outra cópia, não a mesma
        com a posição errada pela panorâmica, se as duas aparecem NO MESMO QUADRO (uma carta não está em dois lugares) ou se
        o rastro está a `APART` larguras ou mais de TODAS as firmes iguais."""
        same = [f for f in firm_tracks if f is not t and (f["art"] == t["art"] or (same_name is not None and same_name(f["entry"], t["entry"])))]
        if not same:
            return False
        mine = {fr["i"] for fr in t["frames"]}
        if any(len(mine & {fr["i"] for fr in f["frames"]}) >= 2 for f in same):
            return True
        return all(float(np.linalg.norm(f["place"] - t["place"])) >= APART for f in same)

    firm_set = {id(t) for t in firm_tracks} | {id(t) for t in long_enough if twin(t)}
    if weak is not None:  # à vista, mas sem firmar
        weak += [{"card": best(t), "frames": t["frames"]} for t in long_enough if id(t) not in firm_set]
    events = []
    for t in long_enough:
        if id(t) in firm_set:
            events.append({"card": best(t), "frames": t["frames"], "start": t["frames"][0]["i"], "place": t["place"]})
    return sorted(events, key=lambda e: (e["start"], e["place"][1], e["place"][0]))
