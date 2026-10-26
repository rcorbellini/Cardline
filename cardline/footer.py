"""O rodapé de uma carta de Magic, lido por OCR: a impressão exata e a foil.

O índice casa a ARTE da carta, e a reimpressão com a mesma arte em outro set (a Cryptic Serpent da AKH e da CMM, o Tormod's
Crypt da M15 e da DMR, o Vanquisher's Banner da XLN e da TSR) empata com ela: o scan ficava com uma delas quase por sorte,
muitas vezes de um set que nem estava entre os detectados. O que muda de uma impressão para outra é o rodapé, a linha de
coleção ("R 0166" e "MSC • EN"): o código do set e o número. E, na carta foil, o ponto entre o set e o idioma é uma estrela
("HOB ★ EN"), um sinal bem mais firme que o brilho no vídeo.

O Pokémon recente (de 2023 em diante) tem o mesmo no rodapé: a sigla oficial do set, o idioma e o número ("DRI PT 010/182",
"MEP PT 046"). Ali o código impresso é a sigla do set (`sets.abbr`), o tamanho impresso é o oficial (`card_count`), e a
estrela é a raridade, não a foil.

A impressão só muda quando o rodapé aponta outra impressão DA MESMA CARTA (o nome não muda): pelo set e pelo número lidos, ou
só pelo número, se nenhum set foi lido e o número é de uma impressão só. Um número lido errado raramente cai justo no de
outra impressão do mesmo nome. Sem nada legível (vídeo de pouca resolução, o rodapé fora do recorte), a carta segue a
impressão que o rodapé confirmou nas outras cópias dela no vídeo, se a arte é a mesma; sem cópia confirmada, fica o que o
reconhecimento escolheu.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np

from . import db, ocr

LANGS = "EN|PT|SP|ES|FR|DE|IT|JP|JA|KO|RU|CS|CT|PH"
STAR = "*+★☆✦"  # como o OCR lê a estrela do rodapé da foil
DOT = "·•."
BAND = 0.88  # o rodapé: daqui até o pé da carta (fração da altura do recorte)
LINES = ((0.925, 0.955), (0.950, 0.985))  # as duas linhas da coleção (número; set, idioma e artista), na carta moderna


Unavailable = ocr.Unavailable


def _ocr():
    return ocr.engine("rodapé")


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


PAIR = r"(?<!\d)(\d{1,4})\s*/\s*(\d{2,4})(?!\d)"  # "251/279": o número e o tamanho impresso do set (que não é número de carta)


def _clean(text: str) -> str:
    # sem o ano do copyright ("2023 Wizards", "1997 Wizards", e o "©2023 Pokémon" lido torto: "O2oZJPekeoe", "C202J Pekemoo")
    return re.sub(r"(?:19|20)\d\d\s*W|(?:19|20)[\dZJ]{1,2}\s*P[0OE]K", " ", _norm(text))


def pairs(text: str) -> set[tuple[int, int]]:
    """Os pares número/tamanho do set lidos ("235/261"), sem o poder e a resistência ("3/3")."""
    return {(int(a), int(b)) for a, b in re.findall(PAIR, _clean(text)) if len(b) >= 3}


def numbers(text: str) -> set[int]:
    """Os números com cara de número de coleção: "R0360", "0197", "099" e o primeiro de "251/279". Ficam de fora o poder e a
    resistência ("3/3") e o ano do copyright ("2023 Wizards")."""
    return {a for a, _ in pairs(text)} | {int(n) for n in re.findall(r"(?<!\d)(\d{3,4})(?!\d)", re.sub(PAIR, " ", _clean(text)))}


def _before(mark: bool) -> str:
    """O que pode vir colado antes do código: nada no Magic; no Pokémon, a letra da marca de regulamento ("G PRE PT" sai
    "GPREPI", "J MEP PT" sai "JMEPPT")."""
    return r"(?<![A-Z0-9])[A-Z]?" if mark else r"(?<![A-Z0-9])"


def evidence(text: str, set_code: str, number: str, sizes: dict[str, int] | None = None, mark: bool = False) -> tuple[bool, bool]:
    """(o set aparece no rodapé, o número aparece) para uma impressão. O par número/tamanho ("235/261") conta como o set lido
    quando o tamanho é o impresso no set dela (`sizes`: código impresso → tamanho): as cartas de 2015 a 2022 têm o par na
    primeira linha, mais fácil de ler que a do set. `mark`: o Pokémon (`_before`)."""
    code, num = _code_number(set_code, number)
    digits = re.sub(r"\D", "", num)
    size = (sizes or {}).get(code)
    read = pairs(text)
    if digits and size and (int(digits), size) in read:
        return True, True
    # no Pokémon, o tamanho do set lido vale como o set mesmo com o número lido errado ("032/131" no lugar de "022/131" no
    # Vaporeon da PRE): a impressão sai do set, se a carta tem uma só nele (`pick`)
    set_hit = bool(mark and size and any(b == size for _, b in read)) or \
        bool(re.search(rf"{_before(mark)}{re.escape(code)}\W?(?:{LANGS})", _norm(text)))
    return set_hit, bool(digits) and int(digits) in numbers(text)


def _identity(code: str, number: str) -> tuple[str, int]:
    """O que o rodapé mostra de uma impressão: o set impresso e o número (a reimpressão da The List mostra o do original)."""
    printed, num = _code_number(code, number)
    return printed, int(re.sub(r"\D", "", num) or 0)


def pick(text: str, printings: list[tuple[str, str, str]], chosen: str,
         tiebreak: Callable[[list[str]], str | None] | None = None, sizes: dict[str, int] | None = None,
         unnumbered: set[str] | frozenset[str] = frozenset(), mark: bool = False) -> str | None:
    """A impressão (card_id) que o rodapé aponta, se não for `chosen`; None para ficar como está. `printings` são as
    impressões da mesma carta: (card_id, set_code, number). Quando o rodapé lido aponta mais de uma impressão (o número que
    duas têm, ou o set sem o número e com duas versões nele), `tiebreak` escolhe entre elas (ou None, sem certeza). `sizes`
    são os tamanhos impressos dos sets (`evidence`). `unnumbered` são os sets sem o número impresso na carta (antes de
    Exodus, 1998): com a escolhida de um deles, um número lido no rodapé é lixo do OCR e não vale (a Hydroblast da 5ª
    edição virava a da MB2 pelo "165" lido)."""
    scored = []
    for cid, code, number in printings:
        s, n = evidence(text, code, number, sizes, mark)
        # empate: a impressão original antes da reimpressão da The List (o rodapé é o mesmo, só muda o símbolo da List)
        scored.append((2 * s + n, code.split("-", 1)[-1] != "plst", cid == chosen, s, n, cid, code, number))
    if not scored:
        return None
    scored.sort(reverse=True)
    mine = next((x for x in scored if x[5] == chosen), None)
    best = scored[0]

    def one_each(rows: list) -> list[str]:
        """Uma impressão por rodapé diferente (a original antes da reimpressão da The List)."""
        seen: dict[tuple[str, int], str] = {}
        for x in sorted(rows, key=lambda x: not x[1]):
            seen.setdefault(_identity(x[6], x[7]), x[5])
        return list(seen.values())

    def settle(ids: list[str]) -> str | None:
        if len(ids) == 1:
            return ids[0] if ids[0] != chosen else None
        # a escolhida também concorre: o número lido pode estar errado ("0107" no lugar de "0197") e a certa nem estar entre
        # as que ele aponta; a troca só vem se outra ganhar dela com folga
        won = tiebreak(ids + ([chosen] if chosen not in ids else [])) if tiebreak and len(ids) <= 4 else None
        return won if won != chosen else None

    if best[3]:  # um set foi lido
        printed = _identity(best[6], best[7])[0]
        in_set = [x for x in scored if x[3] and _identity(x[6], x[7])[0] == printed]
        if best[4]:  # e o número: a impressão
            return best[5] if best[5] != chosen and (mine is None or best[0] > mine[0] or (best[0] == mine[0] and not mine[1] and best[1])) else None
        return settle(one_each(in_set))  # o set sem o número: a única impressão dele, ou o desempate entre as dele
    read = numbers(text)
    if mine is None or not read or mine[4] or _identity(mine[6], mine[7])[0] in unnumbered:
        return None
    hits = [x for x in scored if x[4] and _identity(x[6], x[7])[1] in read]
    return settle(one_each(hits)) if hits else None


def printed_lang(text: str, set_code: str, number: str, mark: bool = False) -> str | None:
    """O idioma impresso depois do set ("CMM • EN" → "en", "MID • PT" → "pt", "SCR PT" no Pokémon), ou None sem ler."""
    code = re.escape(_code_number(set_code, number)[0])
    m = re.search(rf"{_before(mark)}{code}\W?({LANGS})", _norm(text))
    return m.group(1).lower() if m else None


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


# A estrela pela forma (`star`), na altura da linha do rodapé: medidas em 24/10 nos 526 recortes de Magic da bancada, a estrela
# que o OCR leu tem 0,47 a 0,62 de largura e 0,16 a 0,27 de área (10% a 90%); o ponto, 0,24 a 0,34 e 0,05 a 0,11. Fora das duas
# faixas (um risco ou um reflexo sobre o símbolo), não diz nada.
STAR_SHAPE = ((0.40, 0.65), (0.12, 0.30))  # (largura, área) da estrela
DOT_SHAPE = (0.36, 0.11)  # abaixo das duas, o ponto
# O rodapé sobre a arte clara (a carta sem borda, um reflexo): o ponto gruda no fundo e mede como estrela (a Red Hulk da #108, em
# 3 quadros). Nas estrelas de verdade, o fundo da linha fica abaixo de 43 (95%) e as letras claras, abaixo de 41% da linha.
DARK_BACKGROUND, LIGHT_SHARE = 60, 0.45


def star(crop: np.ndarray, set_code: str, number: str) -> bool | None:
    """A foil pela FORMA do símbolo entre o set e o idioma ("HOB★EN" ou "HOB·EN"): True a estrela, False o ponto, None sem
    achar ou sem certeza. O OCR lê a estrela de muitos jeitos ou a engole ("HOBEN"): nas foil da #88, a estrela estava nítida
    na imagem e o texto não a tinha. As caixas de cada letra (do OCR) dão o vão entre a última letra do código e a primeira do
    idioma; o maior borrão claro nele, medido na altura da linha, é a estrela ou o ponto."""
    code = _code_number(set_code, number)[0]
    h = crop.shape[0]
    band = cv2.resize(crop[int(h * BAND):h], None, fx=2.5, fy=2.5, interpolation=cv2.INTER_CUBIC)
    gray = cv2.cvtColor(band, cv2.COLOR_BGR2GRAY)
    for line in _letter_lines(_ocr()(band, use_cls=False, return_word_box=True)[0] or []):
        t = "".join(ch for ch, _ in line).upper()
        for m in re.finditer(rf"(?<![A-Z0-9]){re.escape(code)}([^A-Z]{{0,2}})(?:{LANGS})", t) if code else ():  # a estrela vira "3★", "+", "#"...
            last, first = line[m.start() + len(code) - 1][1], line[m.end(1)][1]  # a última letra do código, a 1ª do idioma
            return _shape(gray, last, first, line[m.start()][1])
    return None


def _letter_lines(found) -> list[list[tuple[str, np.ndarray]]]:
    """As letras do OCR (com a caixa de cada uma) em linhas, da esquerda para a direita: o código, a estrela e o idioma às vezes
    saem em palavras separadas ("HOB", "★", "EN")."""
    letters = [(ch, np.asarray(box, np.float32)) for _, _, _, boxes, chars, _ in found for ch, box in zip(chars, boxes) if ch.strip()]
    letters.sort(key=lambda lb: lb[1][:, 1].mean())
    lines: list[list[tuple[str, np.ndarray]]] = []
    for ch, box in letters:
        y, hh = box[:, 1].mean(), np.ptp(box[:, 1])
        if lines and abs(lines[-1][-1][1][:, 1].mean() - y) < 0.5 * hh:
            lines[-1].append((ch, box))
        else:
            lines.append([(ch, box)])
    return [sorted(line, key=lambda lb: lb[1][:, 0].min()) for line in lines]


def _shape(gray: np.ndarray, last: np.ndarray, first: np.ndarray, start: np.ndarray) -> bool | None:
    """O maior borrão claro no vão entre `last` e `first` (as caixas das letras), medido na altura da linha: estrela, ponto ou
    sem certeza (`STAR_SHAPE`, `DOT_SHAPE`)."""
    x0, x1 = int(last[:, 0].max()), int(first[:, 0].min())
    y0, y1 = int(last[:, 1].min()), int(last[:, 1].max())
    line_h = y1 - y0
    if x1 - x0 < 2 or line_h < 6:
        return None
    line = gray[y0:y1, int(start[:, 0].min()):int(first[:, 0].max())]
    if line.size == 0:
        return None
    cut, _ = cv2.threshold(line, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if np.median(line[line <= cut]) > DARK_BACKGROUND or (line > cut).mean() > LIGHT_SHARE:
        return None
    n, _, stats, _ = cv2.connectedComponentsWithStats((gray[y0:y1, x0:x1] > cut).astype(np.uint8))
    if n < 2:
        return None
    j = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    width, area = stats[j, cv2.CC_STAT_WIDTH] / line_h, stats[j, cv2.CC_STAT_AREA] / line_h**2
    (w0, w1), (a0, a1) = STAR_SHAPE
    if w0 <= width <= w1 and a0 <= area <= a1:
        return True
    if width < DOT_SHAPE[0] and area < DOT_SHAPE[1]:
        return False
    return None


TIE_MARGIN = 0.05  # o desempate pela imagem só escolhe com essa folga sobre a segunda (na correlação das bordas do rodapé)


def _edges(gray: np.ndarray) -> np.ndarray:
    gray = cv2.GaussianBlur(gray, (0, 0), 1.2)
    return cv2.magnitude(cv2.Sobel(gray, cv2.CV_32F, 1, 0), cv2.Sobel(gray, cv2.CV_32F, 0, 1))


def _line(gray: np.ndarray) -> np.ndarray:
    """A linha de coleção: a metade esquerda do rodapé (o número, o set, o idioma e o artista)."""
    h, w = gray.shape[:2]
    return gray[int(h * 0.895):int(h * 0.985), int(w * 0.03):int(w * 0.62)]


def tiebreak_by_image(settings, con, crop: np.ndarray, ids: list[str], lang: str | None = None) -> str | None:
    """Entre as poucas impressões que o rodapé lido aponta, a que tem a linha de coleção mais parecida com a do recorte (as
    bordas, que pesam menos que a luz), na imagem oficial do idioma da carta (`lang`; a de inglês quando não há a dele);
    None sem folga. Sozinha, essa comparação erra (molduras parecidas de outras impressões); entre as que o texto lido já
    deixou, ela separa (o 235 da Tormod's Crypt: DMR ou MB2). A imagem em português do catálogo é mais borrada que a em
    inglês e, por isso, parece mais com o vídeo borrado de qualquer impressão: com ela, a carta em inglês empatava as duas
    impressões que o número lido apontava."""
    from PIL import Image

    from .index import image_path

    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    target = _edges(_line(gray))
    scores = []
    for cid in ids:
        row = db.card(con, cid)
        paths = [image_path(settings, row["set_code"], cid, x) for x in dict.fromkeys((lang or "en", "en"))] if row else []
        path = next((p for p in paths if p.exists()), None)
        if path is not None:
            ref = cv2.resize(np.asarray(Image.open(path).convert("L")), (gray.shape[1], gray.shape[0]), interpolation=cv2.INTER_AREA)
            area = _edges(cv2.copyMakeBorder(_line(ref), 8, 8, 8, 8, cv2.BORDER_REPLICATE))
            scores.append((float(cv2.matchTemplate(area, target, cv2.TM_CCOEFF_NORMED).max()), cid))
    scores.sort(reverse=True)
    if len(scores) >= 2 and scores[0][0] - scores[1][0] >= TIE_MARGIN:
        return scores[0][1]
    return None


COPY_ART_BITS = 48  # a arte "igual" para seguir as cópias: a moldura de outra época desloca a região da arte (a Thought Scour
# da DKA e a da IMA: 35 bits); arte diferente da mesma carta fica perto de 128, e quase nunca abaixo de 90


def _swap(c: dict, row, footer_info: dict) -> None:
    old = c["card_id"]
    c.update(card_id=row["id"], set=row["set_code"], number=row["number"], name=row["name"], name_pt=row["name_pt"],
             version=row["version"], rarity=row["rarity"], ink=row["ink"], footer=footer_info)
    c["alternatives"] = [{"card_id": old, "inliers": c["inliers"]}] + [
        a for a in c["alternatives"] if a["card_id"] not in (old, row["id"])][:2]


def _same_art(settings, a, b, hashes: dict) -> bool:
    """As duas impressões (linhas do catálogo) com a mesma arte, pelos hashes da arte no índice dos sets delas."""
    from .index import index_path

    def of(row) -> list:
        code = row["set_code"]
        if code not in hashes:
            hashes[code] = {}
            try:
                with np.load(index_path(settings, code)) as z:
                    for cid, h in zip(z["card_ids"].tolist(), z["hashes"]):
                        hashes[code].setdefault(cid, []).append(h)
            except OSError:  # set sem índice
                pass
        return hashes[code].get(row["id"], [])

    ha, hb = of(a), of(b)
    return bool(ha and hb) and min(int(np.unpackbits(x ^ y).sum()) for x in ha for y in hb) <= COPY_ART_BITS


def follow_copies(con, settings, blind: list[dict], confirmed: dict[str, list[dict]]) -> int:
    """A cópia com o rodapé ilegível (o vídeo borrado, o rodapé fora do quadro) segue a impressão que o rodapé confirmou nas
    outras cópias da mesma carta no vídeo. Entre impressões com a mesma arte o reconhecimento não escolhe, fica quase sempre
    com a mesma (a Cryptic Serpent da CMM saía da AKH), e a cópia legível diz qual é a do deck. Só as cópias confirmadas no
    idioma dela contam (a Tormod's Crypt do deck em inglês era da DMR; a em português, da M15), e só quando são todas de uma
    impressão e a arte dela é a da escolhida: uma versão de outra arte (a borderless) foi reconhecida pela arte e fica.
    Devolve quantas trocou."""
    swapped = 0
    hashes: dict[str, dict] = {}
    for c in blind:
        others = [o for o in confirmed.get(c["name"], []) if (o.get("lang") or "en") == (c.get("lang") or "en")]
        if len({o["card_id"] for o in others}) != 1 or others[0]["card_id"] == c["card_id"]:
            continue
        row, mine = db.card(con, others[0]["card_id"]), db.card(con, c["card_id"])
        if row is None or mine is None or not _same_art(settings, row, mine, hashes):
            continue
        _swap(c, row, {"from": c["card_id"], "copies": [o["uid"] for o in others]})
        swapped += 1
    return swapped


PICTURE_MARGIN = 1.3  # o recorte inteiro casa com a imagem dessa impressão pelo menos tantas vezes mais que com a segunda
SYMBOL_MIN = 0.7  # a nota mínima do símbolo da coleção (correlação)...
SYMBOL_MARGIN = 0.15  # ...e a folga sobre a segunda impressão
NO_SYMBOL = {"lea", "leb", "2ed", "3ed", "4ed", "5ed", "ced", "cei", "fbb", "4bb", "sum", "chr"}  # sets sem o símbolo impresso
SYMBOL_WIN = (0.52, 0.65, 0.74, 0.98)  # onde procurar o símbolo no recorte (o fim da linha de tipo, com folga)
SYMBOL_REF = (0.545, 0.62, 0.82, 0.95)  # o símbolo na imagem oficial


def _region(img: np.ndarray, r: tuple[float, float, float, float]) -> np.ndarray:
    h, w = img.shape[:2]
    return img[int(h * r[0]):int(h * r[1]), int(w * r[2]):int(w * r[3])]


def _inliers(a, b) -> int:
    (ka, da), (kb, db_) = a, b
    if da is None or db_ is None or len(ka) < 8 or len(kb) < 8:
        return 0
    pairs = cv2.BFMatcher().knnMatch(da, db_, k=2)
    good = [p[0] for p in pairs if len(p) == 2 and p[0].distance < 0.75 * p[1].distance]
    if len(good) < 8:
        return len(good)
    src = np.float32([ka[g.queryIdx].pt for g in good])
    dst = np.float32([kb[g.trainIdx].pt for g in good])
    _, mask = cv2.findHomography(src, dst, cv2.RANSAC, 5.0)
    return int(mask.sum()) if mask is not None else 0


def by_picture(settings, con, crop: np.ndarray, printings: list[tuple[str, str, str]], lang: str | None,
               cache: dict | None = None) -> tuple[str, str] | None:
    """A impressão de uma carta sem rodapé legível pela imagem: o recorte inteiro contra a imagem oficial de cada impressão
    (SIFT, folga de `PICTURE_MARGIN` sobre a segunda) e, sem folga, o símbolo da coleção (`SYMBOL_MIN`, `SYMBOL_MARGIN`; não
    nos sets antigos sem o símbolo impresso, `NO_SYMBOL`: esses pedem outro caminho, o ano do copyright e a borda). Medido nos
    gabaritos (183 cartas com mais de uma impressão, 4 vídeos): 144 decididas, nenhuma errada; com folgas menores, o Bofur HOB
    251 virava 215 (outra versão do mesmo set). Devolve (card_id, "recorte" ou "símbolo") ou None. A reimpressão da The List
    (a mesma imagem da original) conta como a original."""
    from PIL import Image

    from .index import image_path

    cache = {} if cache is None else cache
    sift = cache.setdefault("sift", cv2.SIFT_create(4000))
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    mine = sift.detectAndCompute(gray, None)
    scores: dict[tuple[str, int], dict] = {}
    for cid, code, number in sorted(printings, key=lambda p: p[1].endswith("plst")):  # a original antes da The List
        paths = [image_path(settings, code, cid, x) for x in dict.fromkeys((lang or "en", "en"))]
        path = next((p for p in paths if p.exists()), None)
        if path is None:
            continue
        key = (str(path), crop.shape)
        if key not in cache:
            ref = cv2.cvtColor(np.asarray(Image.open(path).convert("RGB")), cv2.COLOR_RGB2BGR)
            ref = cv2.resize(ref, (crop.shape[1], crop.shape[0]), interpolation=cv2.INTER_AREA)
            cache[key] = (ref, sift.detectAndCompute(cv2.cvtColor(ref, cv2.COLOR_BGR2GRAY), None))
        ref, feats = cache[key]
        ident = _identity(code, number)
        if ident in scores:
            continue
        symbol = None
        if code.split("-", 1)[-1] not in NO_SYMBOL:
            a, t = _region(gray, SYMBOL_WIN), cv2.cvtColor(_region(ref, SYMBOL_REF), cv2.COLOR_BGR2GRAY)
            symbol = float(cv2.matchTemplate(a.astype(np.float32), t.astype(np.float32), cv2.TM_CCOEFF_NORMED).max())
        scores[ident] = {"cid": cid, "picture": _inliers(mine, feats), "symbol": symbol}
    if len(scores) < 2:
        return None
    ranked = sorted(scores.values(), key=lambda s: -s["picture"])
    if ranked[0]["picture"] >= 20 and ranked[0]["picture"] >= PICTURE_MARGIN * max(1, ranked[1]["picture"]):
        return ranked[0]["cid"], "recorte"
    marked = sorted((s for s in scores.values() if s["symbol"] is not None), key=lambda s: -s["symbol"])
    if (len(marked) == len(scores) and marked[0]["symbol"] >= SYMBOL_MIN
            and marked[0]["symbol"] - marked[1]["symbol"] >= SYMBOL_MARGIN):
        return marked[0]["cid"], "símbolo"
    return None


UNNUMBERED_BEFORE = "1998-06-15"  # Exodus: o primeiro set com o número de coleção impresso na carta


def _unnumbered(con) -> set[str]:
    """Os sets de Magic sem o número de coleção impresso na carta (os de antes de Exodus): o código impresso ("5ED")."""
    return {code.split("-", 1)[-1].upper() for (code,) in
            con.execute("SELECT code FROM sets WHERE game = 'magic' AND released_at < ?", (UNNUMBERED_BEFORE,))}


def _printed_sizes(con, game: str = "magic") -> dict[str, int]:
    """O tamanho impresso de cada set ("DMR" → 261), o do par "235/261" do rodapé. No Pokémon, pela sigla do set e pelo número
    oficial de cartas dele ("DRI" → 182)."""
    if game == "pokemon":
        return {abbr.upper(): size for abbr, size in
                con.execute("SELECT abbr, card_count FROM sets WHERE game = 'pokemon' AND abbr IS NOT NULL AND card_count IS NOT NULL")}
    return {code.split("-", 1)[-1].upper(): size for code, size in
            con.execute("SELECT code, printed_size FROM sets WHERE game = 'magic' AND printed_size IS NOT NULL")}


def _printed_codes(con, game: str) -> Callable[[str], str]:
    """O código que o rodapé imprime para um set: no Magic, o do próprio set (`_code_number`); no Pokémon, a sigla oficial dele
    ("pkm-sv10" → "DRI"), e o set sem sigla fica com o código (o rodapé não o mostra)."""
    if game != "pokemon":
        return lambda code: code
    abbr = {code: a.upper() for code, a in con.execute("SELECT code, abbr FROM sets WHERE game = 'pokemon' AND abbr IS NOT NULL")}
    return lambda code: abbr.get(code, code)


def apply(con, cards: list[dict], run_dir: Path, progress, extra: dict[str, list] | None = None, settings=None,
          game: str = "magic") -> tuple[int, int]:
    """Confere a impressão e a foil de cada carta pelo rodapé do recorte dela. Quando o recorte não diz nada (o rodapé
    borrado ou fora do quadro), lê os outros recortes da carta (`extra`: uid → JPEGs de outros quadros); sem nada legível em
    nenhum, a carta segue as outras cópias dela (`follow_copies`). A impressão trocada guarda de onde veio (`footer`) e fica
    nas alternativas. No Pokémon (`game`), o código impresso é a sigla do set, e a estrela (a raridade) não marca foil nem
    há o símbolo da coleção para conferir. Devolve (impressões trocadas, foils marcadas); sem o OCR, (0, 0)."""
    try:
        _ocr()
    except Unavailable:
        return 0, 0
    swapped = foils = 0
    blind: list[dict] = []
    confirmed: dict[str, list[dict]] = {}  # nome → as cartas cuja impressão o rodapé confirmou (pelo set lido)
    sizes = _printed_sizes(con, game)
    unnumbered = _unnumbered(con) if game == "magic" else set()
    printed = _printed_codes(con, game)
    mark = game == "pokemon"  # a letra da marca de regulamento colada antes da sigla (`_before`)

    def printings_of(name: str) -> list[tuple[str, str, str]]:
        return [(cid, printed(code), number) for cid, code, number in
                con.execute("SELECT id, set_code, number FROM cards WHERE game = ? AND name = ?", (game, name))]

    jobs = []  # o banco só no processo principal: as impressões de cada carta vão prontas para a leitura
    for c in cards:
        crop = cv2.imread(str(run_dir / c["crop"]))
        jobs.append((c, crop, printings_of(c["name"]) if crop is not None else []))

    def text_of(job) -> tuple[str, bool | None] | None:
        """O rodapé lido de uma carta (o recorte e, se ele não diz nada, os outros quadros dela, os mesmos, na mesma ordem) e, no
        Magic, a estrela pela forma no recorte (`star`)."""
        c, crop, printings = job
        if crop is None:
            return None
        return _text(c, crop, printings), _seen_star(c, crop) if game == "magic" else None

    def _seen_star(c, crop) -> bool | None:
        """A estrela vista no recorte E confirmada em outro quadro da carta, sem nenhum quadro com o ponto: num quadro só, o
        ponto borrado do "LTC • EN" da #88 mediu como estrela (e nos outros, ponto)."""
        if not star(crop, c["set"], c["number"]):
            return None
        votes = []
        for jpg in (extra or {}).get(c["uid"], [])[:3]:
            other = cv2.imdecode(np.frombuffer(jpg, np.uint8) if isinstance(jpg, bytes) else jpg, cv2.IMREAD_COLOR)
            if other is not None:
                votes.append(star(other, c["set"], c["number"]))
        return True if True in votes and False not in votes else None

    def _text(c, crop, printings) -> str:
        text = read(crop)
        said = lambda txt: any(any(evidence(txt, code, number, sizes, mark)) for _, code, number in printings)  # noqa: E731
        for jpg in (extra or {}).get(c["uid"], [])[:3]:
            if said(text):
                break
            other = cv2.imdecode(np.frombuffer(jpg, np.uint8) if isinstance(jpg, bytes) else jpg, cv2.IMREAD_COLOR)
            if other is not None:
                text = " | ".join(t for t in (text, read(other)) if t)
        return text

    texts = ocr.map_cards(text_of, jobs, progress, "Lendo o rodapé das cartas")
    for (c, crop, printings), got in zip(jobs, texts):
        if got is None:
            continue
        text, shape = got
        said = lambda txt: any(any(evidence(txt, code, number, sizes, mark)) for _, code, number in printings)  # noqa: E731
        if not said(text):
            blind.append(c)
            continue
        tie = (lambda ids: tiebreak_by_image(settings, con, crop, ids, c.get("lang"))) if settings is not None else None
        new = pick(text, printings, c["card_id"], tie, sizes, unnumbered, mark)
        row = db.card(con, new) if new else None
        if row is not None:
            _swap(c, row, {"from": c["card_id"], "read": text[:160]})
            swapped += 1
        if pick(text, printings, "", sizes=sizes, mark=mark) != c["card_id"]:
            if game == "pokemon" and row is None:
                # o rodapé não confirmou a impressão escolhida nem decidiu outra ("SVET 005", ou só o "004": o número de mais de
                # uma impressão, sem o set): a carta segue as cópias confirmadas, como a de rodapé ilegível (a Psíquica dourada e
                # uma Energia de Raios da MEE na #125)
                blind.append(c)
        else:  # o set lido aponta a impressão que ficou
            # e o idioma impresso ao lado dele vale mais que o do título (que compara as imagens da impressão escolhida: com a
            # impressão errada, uma carta em inglês saía em português)
            lang = printed_lang(text, printed(c["set"]), c["number"], mark)
            if lang in ("en", "pt"):
                c["lang"] = None if lang == "en" else "pt"
            confirmed.setdefault(c["name"], []).append(c)
        if game == "magic" and (foil(text, c["set"], c["number"]) or shape):  # a estrela lida ou vista; o ponto não desmarca
            c["foil"], c["foil_reason"] = True, "rodapé"
            foils += 1
    if settings is not None and game == "pokemon":
        swapped += follow_copies(con, settings, blind, confirmed)
    elif settings is not None:
        swapped += follow_copies(con, settings, blind, confirmed)
        # sem rodapé e sem cópia confirmada: a imagem (o recorte inteiro e o símbolo da coleção)
        cache: dict = {}
        for c in blind:
            if c.get("footer"):  # seguiu as cópias
                continue
            crop = cv2.imread(str(run_dir / c["crop"]))
            printings = [tuple(r) for r in con.execute("SELECT id, set_code, number FROM cards WHERE game = 'magic' AND name = ?",
                                                       (c["name"],))]
            found = by_picture(settings, con, crop, printings, c.get("lang"), cache) if crop is not None and len(printings) > 1 else None
            row = db.card(con, found[0]) if found and found[0] != c["card_id"] else None
            if row is not None:
                _swap(c, row, {"from": c["card_id"], "picture": found[1]})
                swapped += 1
    return swapped, foils
