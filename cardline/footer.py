"""O rodapé de uma carta de Magic, lido por OCR: a impressão exata e a foil.

O índice casa a ARTE da carta, e a reimpressão com a mesma arte em outro set (a Cryptic Serpent da AKH e da CMM, o Tormod's
Crypt da M15 e da DMR, o Vanquisher's Banner da XLN e da TSR) empata com ela: o scan ficava com uma delas quase por sorte,
muitas vezes de um set que nem estava entre os detectados. O que muda de uma impressão para outra é o rodapé, a linha de
coleção ("R 0166" e "MSC • EN"): o código do set e o número. E, na carta foil, o ponto entre o set e o idioma é uma estrela
("HOB ★ EN"), um sinal bem mais firme que o brilho no vídeo.

A impressão só muda quando o rodapé aponta outra impressão DA MESMA CARTA (o nome não muda): pelo set e pelo número lidos, ou
só pelo número, se nenhum set foi lido e o número é de uma impressão só. Um número lido errado raramente cai justo no de
outra impressão do mesmo nome. Sem nada legível (vídeo de pouca resolução, o rodapé fora do recorte), fica o que o
reconhecimento escolheu.
"""

from __future__ import annotations

import re
from pathlib import Path

import cv2
import numpy as np

from . import db

LANGS = "EN|PT|SP|ES|FR|DE|IT|JP|JA|KO|RU|CS|CT|PH"
STAR = "*+★☆✦"  # como o OCR lê a estrela do rodapé da foil
DOT = "·•."
BAND = 0.88  # o rodapé: daqui até o pé da carta (fração da altura do recorte)
LINES = ((0.925, 0.955), (0.950, 0.985))  # as duas linhas da coleção (número; set, idioma e artista), na carta moderna
THREADS = 2  # o OCR, sem limite, abre uma thread por núcleo e disputa a CPU com o resto da pipeline


class Unavailable(RuntimeError):
    """O OCR não está instalado (`uv sync --extra ocr`)."""


_engine = None


def _ocr():
    global _engine
    if _engine is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
        except ImportError as e:
            raise Unavailable("o OCR do rodapé precisa do extra: uv sync --extra ocr") from e
        _engine = RapidOCR(det_intra_op_num_threads=THREADS, rec_intra_op_num_threads=THREADS, cls_intra_op_num_threads=THREADS)
    return _engine


def read(crop: np.ndarray) -> str:
    """O texto do rodapé do recorte (BGR), juntando leituras diferentes: a faixa inteira, o lado esquerdo com o contraste
    realçado e as duas linhas da coleção lidas direto. Sem o classificador de orientação, que virava "099" em "660", e as
    linhas sem a detecção, que perdia a linha "VOC • EN" das cartas de 2021 e 2022."""
    eng = _ocr()
    h, w = crop.shape[:2]
    clahe = cv2.createCLAHE(2.0, (8, 8))

    def sharp(gray: np.ndarray) -> np.ndarray:
        return cv2.cvtColor(cv2.resize(clahe.apply(gray), None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC), cv2.COLOR_GRAY2BGR)

    texts: list[str] = []
    band = cv2.resize(crop[int(h * BAND):h], None, fx=2.5, fy=2.5, interpolation=cv2.INTER_CUBIC)
    texts += [r[1] for r in (eng(band, use_cls=False)[0] or [])]
    left = cv2.cvtColor(crop[int(h * BAND):h, :int(w * 0.62)], cv2.COLOR_BGR2GRAY)
    texts += [r[1] for r in (eng(sharp(left), use_cls=False)[0] or [])]
    for y0, y1 in LINES:
        line = cv2.cvtColor(crop[int(h * y0):int(h * y1), int(w * 0.03):int(w * 0.55)], cv2.COLOR_BGR2GRAY)
        found = eng(sharp(line), use_det=False, use_cls=False)[0]
        if found:
            texts.append(found[0][0])
    return " | ".join(t for t in texts if t)


def _code_number(set_code: str, number: str) -> tuple[str, str]:
    """O código e o número como saem no rodapé. Na The List, o rodapé é o do set original ("A25-43" sai "A25" e "043")."""
    code = set_code.split("-", 1)[-1].upper()
    if code == "PLST" and "-" in number:
        code, number = number.split("-", 1)
    return code.upper(), number


def _norm(text: str) -> str:
    t = text.upper()
    t = re.sub(r"(?<=[CURMLSTP])O(?=\d)", "0", t)  # o O lido no lugar do 0: "RO115"
    return re.sub(r"(?<=\d)O|O(?=\d)", "0", t)


def numbers(text: str) -> set[int]:
    """Os números com cara de número de coleção: "R0360", "0197", "099" e o primeiro de "251/279". Ficam de fora o poder e a
    resistência ("3/3") e o ano do copyright ("2023 Wizards")."""
    t = re.sub(r"20\d\d\s*W", " ", _norm(text))
    pair = r"(?<!\d)(\d{1,4})\s*/\s*(\d{2,4})(?!\d)"  # "251/279": o número e o tamanho do set (que não é número de carta)
    found = {int(a) for a, b in re.findall(pair, t) if len(b) >= 3}
    return found | {int(n) for n in re.findall(r"(?<!\d)(\d{3,4})(?!\d)", re.sub(pair, " ", t))}


def evidence(text: str, set_code: str, number: str) -> tuple[bool, bool]:
    """(o set aparece no rodapé, o número aparece) para uma impressão."""
    code, num = _code_number(set_code, number)
    set_hit = bool(re.search(rf"(?<![A-Z0-9]){re.escape(code)}\W?(?:{LANGS})", _norm(text)))
    digits = re.sub(r"\D", "", num)
    return set_hit, bool(digits) and int(digits) in numbers(text)


def pick(text: str, printings: list[tuple[str, str, str]], chosen: str) -> str | None:
    """A impressão (card_id) que o rodapé aponta, se não for `chosen`; None para ficar como está. `printings` são as
    impressões da mesma carta: (card_id, set_code, number)."""
    scored = []
    for cid, code, number in printings:
        s, n = evidence(text, code, number)
        # empate: a impressão original antes da reimpressão da The List (o rodapé é o mesmo, só muda o símbolo da List)
        scored.append((2 * s + n, code.split("-", 1)[-1] != "plst", cid == chosen, s, n, cid, code, number))
    if not scored:
        return None
    scored.sort(reverse=True)
    mine = next((x for x in scored if x[5] == chosen), None)
    best = scored[0]
    if best[3] and best[5] != chosen:
        same_set = [x for x in scored if _code_number(x[6], x[7])[0] == _code_number(best[6], best[7])[0]]
        clearer = mine is None or best[0] > mine[0] or (best[0] == mine[0] and not mine[1] and best[1])
        if clearer and (best[4] or len(same_set) == 1):
            return best[5]
        return None
    if any(x[3] for x in scored):  # um set foi lido, e é o da escolhida
        return None
    read = numbers(text)
    if mine is None or not read or mine[4]:
        return None
    hits = [x for x in scored if x[4] and int(re.sub(r"\D", "", _code_number(x[6], x[7])[1]) or 0) in read]
    hits = [x for x in hits if x[1]] or hits
    return hits[0][5] if len({_code_number(x[6], x[7]) for x in hits}) == 1 else None


def foil(text: str, set_code: str, number: str) -> bool | None:
    """A foil pelo rodapé: a estrela entre o set e o idioma (True), o ponto (False), ou None sem ler. A carta mais antiga não
    tem a estrela mesmo sendo foil: None não diz que ela é comum."""
    code = re.escape(_code_number(set_code, number)[0])
    t = text.upper()
    if re.search(rf"(?<![A-Z0-9]){code}\s*[{re.escape(STAR)}]\s*(?:{LANGS})", t):
        return True
    if re.search(rf"(?<![A-Z0-9]){code}\s*[{re.escape(DOT)}]\s*(?:{LANGS})", t):
        return False
    return None


def apply(con, cards: list[dict], run_dir: Path, progress) -> tuple[int, int]:
    """Confere a impressão e a foil de cada carta de Magic pelo rodapé do recorte dela. A impressão trocada guarda de onde
    veio (`footer`) e fica nas alternativas. Devolve (impressões trocadas, foils marcadas); sem o OCR instalado, (0, 0)."""
    try:
        _ocr()
    except Unavailable:
        return 0, 0
    swapped = foils = 0
    for k, c in enumerate(cards):
        progress(None, f"Lendo o rodapé das cartas ({k + 1}/{len(cards)})")
        crop = cv2.imread(str(run_dir / c["crop"]))
        if crop is None:
            continue
        text = read(crop)
        if not text:
            continue
        printings = [tuple(r) for r in con.execute("SELECT id, set_code, number FROM cards WHERE game = 'magic' AND name = ?",
                                                   (c["name"],))]
        new = pick(text, printings, c["card_id"])
        row = db.card(con, new) if new else None
        if row is not None:
            old = c["card_id"]
            c.update(card_id=row["id"], set=row["set_code"], number=row["number"], name=row["name"], name_pt=row["name_pt"],
                     version=row["version"], rarity=row["rarity"], ink=row["ink"], footer={"from": old, "read": text[:160]})
            c["alternatives"] = [{"card_id": old, "inliers": c["inliers"]}] + [
                a for a in c["alternatives"] if a["card_id"] not in (old, row["id"])][:2]
            swapped += 1
        if foil(text, c["set"], c["number"]):
            c["foil"], c["foil_reason"] = True, "rodapé"
            foils += 1
    return swapped, foils
