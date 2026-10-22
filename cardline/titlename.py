"""O nome de uma carta de Magic pelo título impresso. O reconhecimento pela imagem às vezes casa outra carta: quando a
impressão certa está num set que o scan não carregou (a carta parecida de um set carregado fica com o lugar) ou quando a carta
nem está no catálogo. O título lido no recorte (o OCR comum, `ocr.py`) diz qual é.

Nos recortes da produção: na #106 (deck de Commander), 5 cartas saíam trocadas assim (a Gold-Forged Thopteryx como Nezahal, a
Chromatic Lantern como Sol Ring, a Ancient Den como Plains, a Pillar of the Paruns como Exotic Orchard, a Devastating
Onslaught como Sardian Avenger), e na #105 a Stomping Ground saía como Urza's Workshop.

Só troca com prova forte: o título parece pouco o nome da carta (em inglês e nos nomes em português dela) e muito outro nome do
catálogo, com folga. O título lido que é o da carta de antes ou de depois não troca nada: o recorte do buraco da pilha pode ser
de um quadro em que a vizinha aparece (na #105, a Misty Rainforest certa, com o recorte mostrando a Maelstrom seguinte). Mas, com
um buraco da pilha envolvido, a carta cujo título é o da vizinha é a mesma carta, e as duas viram uma (fica a do nome certo): na
#106, a "Nezahal" da imagem era a Gold-Forged Thopteryx que o buraco seguinte leu; na #92, o buraco "The Brothers' War" era o fim
da Song of Eärendil de antes (o recorte do buraco é o quadro em que a carta decidida casou, `pile.inspect_holes`, então o título
da vizinha nele quer dizer que a carta é a vizinha). Duas cópias seguidas de verdade vêm as duas da imagem e não se juntam. O nome impresso diferente do oficial (o Dragon
of Mount Gulg da Ancient Copper Dragon) não está no catálogo e não acha outro nome com folga: fica.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Callable

import cv2
import numpy as np

from . import db, games, ocr, titlelang

OWN_MIN = 0.6  # o título lido parece pelo menos isso com um nome da carta: confirmado
OTHER_MIN = 0.85  # para trocar, ele tem de parecer pelo menos isso com outro nome do catálogo...
OTHER_MARGIN = 0.1  # ...com essa folga sobre o segundo nome mais parecido
MIN_LETTERS = 6  # a leitura curta (um pedaço do título, a carta cortada na borda) não troca nada
RETRY_SHIFT = 0.03  # sem leitura que conclua, a faixa do título desce e sobe isso: o contorno do recorte pode vir deslocado
PIECE_WEAK = 20  # a carta da imagem com menos pontos que isso...
PIECE_S = 0.5  # ...e à vista até isso, com o título da vizinha, é um pedaço dela (a troca de carta), não outra cópia


def catalog_names(con) -> dict[str, str]:
    """Nome normalizado → nome da carta (em inglês), de todas as cartas de Magic do catálogo, com os nomes em português."""
    names: dict[str, str] = {}
    for name, pt in con.execute("SELECT name, name_pt FROM cards WHERE game = 'magic'"):
        names.setdefault(ocr.norm_name(name), name)
        if pt:
            names.setdefault(ocr.norm_name(pt), name)
    return names


def names_pt(con, name: str) -> list[str]:
    """Os nomes em português das impressões da carta (as traduções podem mudar de uma impressão para outra)."""
    return [r[0] for r in con.execute("SELECT DISTINCT name_pt FROM cards WHERE game = 'magic' AND name = ? AND name_pt IS NOT NULL",
                                      (name,))]


def title_reads(crop: np.ndarray, band: tuple[float, float, float, float], first: str | None = None):
    """As leituras do título da carta endireitada (RGB), uma de cada vez: a faixa, `RETRY_SHIFT` abaixo e acima. O recorte do
    buraco e o da carta fraca são endireitados pelo contorno da carta que a imagem decidiu, e a errada desloca o título: na #92,
    o "Song of Eärendil" ficou logo abaixo da faixa (a carta decidida era outra Saga); na #105, o "Rockfall Vale" colado na borda
    de cima (a decidida era a Submerged Boneyard). Quem lê para na primeira leitura que conclui algo. `first`: a leitura da faixa,
    já feita (as primeiras de todas as cartas saem juntas, em paralelo)."""
    y0, y1, x0, x1 = band
    for dy in (0.0, RETRY_SHIFT, -min(RETRY_SHIFT, y0)):
        yield first if dy == 0.0 and first is not None else ocr.read_band(crop, (y0 + dy, y1 + dy, x0, x1))


TOP_EXTRA = 0.15  # o título cortado: a carta recortada de novo com essa folga acima (em alturas de carta)...
TOP_DOWN = 0.20  # ...até essa altura dela


def top_strip(frame: np.ndarray, quad) -> np.ndarray:
    """A faixa de cima da carta, com folga acima, endireitada do quadro (RGB): o título que o contorno deslocado deixou fora do
    recorte (na #105, a Scalding Tarn e a Cavern of Souls tinham o título cortado na borda de cima)."""
    h, w = frame.shape[:2]
    q = np.float32(quad) * np.float32([w, h])
    top_l, top_r = q[0] + (q[0] - q[3]) * TOP_EXTRA, q[1] + (q[1] - q[2]) * TOP_EXTRA
    low_l, low_r = q[0] + (q[3] - q[0]) * TOP_DOWN, q[1] + (q[2] - q[1]) * TOP_DOWN
    width, height = round(SIDE * 488 / 680), round(SIDE * (TOP_EXTRA + TOP_DOWN))
    rect = np.float32([[0, 0], [width, 0], [width, height], [0, height]])
    return cv2.warpPerspective(frame, cv2.getPerspectiveTransform(np.float32([top_l, top_r, low_r, low_l]), rect), (width, height),
                               flags=cv2.INTER_AREA)


def check(con, cards: list[dict], run_dir: Path, progress, sets: list[str], indexed: Callable[[str], bool],
          recut: Callable[[dict], np.ndarray | None] | None = None) -> tuple[int, int]:
    """Confere o nome de cada carta pelo título do recorte e troca a carta quando o título diz, com folga, que é outra. A
    impressão nova é uma dos sets do scan, senão uma de set com índice (`indexed`), senão qualquer uma: o rodapé, que vem
    depois, acerta a impressão pelo set e pelo número. A carta trocada guarda de onde veio (`renamed`) e fica com a antiga
    nas alternativas; a que é o buraco vizinho sai de `cards`, e o trecho dela passa ao buraco. Devolve (trocadas, juntadas);
    sem o OCR, nada muda. Sem leitura que conclua no recorte, `recut` (a carta) dá a faixa de cima dela recortada de novo do vídeo,
    com folga (`top_strip`), e cada linha dela é lida."""
    band = games.get("magic").title_band
    names: dict[str, str] | None = None
    order = sorted(cards, key=lambda c: c["t"])
    renamed = 0
    merged: list[dict] = []

    def first_read(c: dict):  # o recorte e a leitura da faixa de cada carta, em paralelo (não dependem das outras)
        crop = cv2.imread(str(run_dir / c["crop"])) if c.get("crop") else None
        if crop is None:
            return None, None
        rgb = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
        try:
            return rgb, ocr.read_band(rgb, band)
        except ocr.Unavailable:
            return rgb, None

    firsts = ocr.map_cards(first_read, order, progress, "Conferindo o nome pelo título")
    for k, c in enumerate(order):
        rgb, first = firsts[k]
        if rgb is None:
            continue
        if first is None:  # sem o OCR, nada muda
            break
        own = [c["name"], *names_pt(con, c["name"])]
        got, text, done = None, "", False
        try:
            def judge(read: str) -> bool:  # a leitura conclui algo: o título confirma a carta ou é outro nome, com folga
                nonlocal got, text, names
                if len(ocr.norm_name(read)) < MIN_LETTERS:
                    return False
                if max(ocr.likeness(read, n) for n in own) >= OWN_MIN:
                    return True
                names = names if names is not None else catalog_names(con)
                found = ocr.name_of(read, names)
                if found and found[1] >= OTHER_MIN and found[2] >= OTHER_MARGIN and found[0] != c["name"]:
                    got, text = found, read
                    return True
                return False

            done = any(judge(read) for read in title_reads(rgb, band, first))
            if not done and recut is not None and (strip := recut(c)) is not None:
                done = any(judge(line) for line in ocr.read_lines(strip, (0.0, 1.0, 0.04, 0.80)))
        except ocr.Unavailable:
            break
        if got is None:
            continue
        near = {x["name"]: x for x in order[max(0, k - 1):k] + order[k + 1:k + 2] if x not in merged}
        if got[0] in near:  # o título é o da carta de antes ou de depois
            other = near[got[0]]
            # com um buraco no meio, ou sendo um pedaço fraco e curto da vizinha (a "Explore" de 13 pontos em 0,3 s da #105 era o
            # começo da Open the Way seguinte), é a mesma carta: fica a do nome certo
            piece = (c.get("inliers") or 0) < PIECE_WEAK and (c.get("t_end") or c["t"]) - c["t"] <= PIECE_S
            if other.get("found_by") or c.get("found_by") or piece:
                other["t"], other["t_end"] = min(other["t"], c["t"]), max(other.get("t_end") or other["t"], c.get("t_end") or c["t"])
                merged.append(c)
            continue  # duas da imagem: podem ser duas cópias, e ficam
        rows = con.execute("SELECT id, set_code FROM cards WHERE game = 'magic' AND name = ?", (got[0],)).fetchall()
        rows.sort(key=lambda r: (r[1] not in sets, not indexed(r[1])))
        row = db.card(con, rows[0][0])
        old = c["card_id"]
        c.update(card_id=row["id"], set=row["set_code"], number=row["number"], name=row["name"], name_pt=row["name_pt"],
                 version=row["version"], rarity=row["rarity"], ink=row["ink"], renamed={"from": old, "title": text[:80]})
        c["alternatives"] = [{"card_id": old, "inliers": c.get("inliers")}] + [
            a for a in c.get("alternatives", []) if a["card_id"] not in (old, row["id"])][:2]
        lang = titlelang.by_text(text, row["name"], names_pt(con, row["name"]))
        if lang:
            c["lang"] = None if lang == "en" else "pt"
        renamed += 1
    cards[:] = [c for c in cards if c not in merged]
    return renamed, len(merged)


TRACE_WEAK = 60  # pilha: a carta firmada com menos pontos que isso é lida ao longo do trecho dela (pode ser duas)...
TRACE_MIN_S = 0.6  # ...se ficou à vista pelo menos isso (duas cartas no mesmo trecho)
TRACE_RATE = 8.0  # leituras do título por segundo do trecho (a carta da troca rápida fica à vista uns 0,4 s: a Fabled Passage da
TRACE_MAX = 10  # #88, num buraco com a Battlefield Forge, saía 1 vez com 5 por segundo e 3 com 8)...; até tantas
TRACE_READS = 2  # leituras seguidas para um nome valer como carta (uma leitura só pode ser um pedaço de outro título)
SIDE = 680  # o recorte lido, em pixels de altura (o da análise de Magic)


def _warp(frame: np.ndarray, quad) -> np.ndarray:
    h, w = frame.shape[:2]
    width = round(SIDE * 488 / 680)
    rect = np.float32([[0, 0], [width, 0], [width, SIDE], [0, SIDE]])
    return cv2.warpPerspective(frame, cv2.getPerspectiveTransform(np.float32(quad) * np.float32([w, h]), rect), (width, SIDE),
                               flags=cv2.INTER_AREA)


def runs_of(reads: list[tuple[float, str]], own: str, near: set[str]) -> list[list]:
    """As cartas que as leituras do título mostram, em ordem: [nome, primeira leitura, última leitura]. O nome da carta de antes ou
    de depois (ela chegando ou saindo) não conta; um nome precisa de `TRACE_READS` leituras seguidas, menos o da própria carta, que
    já tem a imagem (ou o título do recorte) por ela."""
    runs: list[list] = []
    for t, name in reads:
        if runs and runs[-1][0] == name:
            runs[-1][2], runs[-1][3] = t, runs[-1][3] + 1
        else:
            runs.append([name, t, t, 1])
    return [r[:3] for r in runs if r[0] not in near and (r[3] >= TRACE_READS or r[0] == own)]


def split(con, cards: list[dict], info, run_dir: Path, progress, sets: list[str], indexed: Callable[[str], bool]) -> int:
    """Pilha: a carta fraca e longa pode ser duas, que a imagem casou como uma (a mesma carta errada nas duas: a Breeding Pool e a
    Scalding Tarn da #105 viravam uma Submerged Boneyard; a Glimmervoid e a Pillar of the Paruns da #106, uma Exotic Orchard; e o
    buraco da #88 que leu a Battlefield Forge tinha antes a Fabled Passage, lida na resolução do vídeo). O
    título lido em alguns quadros ao longo do trecho dela diz quantas são (`runs_of`): a carta fica com o nome da primeira (ou
    com o dela, se ele está entre os lidos) e as outras entram depois dela, cada uma no trecho em que foi lida. Devolve quantas
    entraram; sem o OCR, nenhuma."""
    from .video import read_frames

    band = games.get("magic").title_band
    names: dict[str, str] | None = None
    order = sorted(cards, key=lambda c: c["t"])
    todo = [c for c in order if (c.get("inliers") or 0) < TRACE_WEAK and c.get("best_quad") is not None
            and (c.get("t_end") or c["t"]) - c["t"] >= TRACE_MIN_S]  # a do buraco também: ele pode ter tido duas
    side = min(info.width, info.height)
    added: list[dict] = []
    if not todo:
        return 0
    names = catalog_names(con)  # o banco só no processo principal

    def trace(c: dict) -> tuple[list[tuple[float, str]], dict[str, np.ndarray]]:
        """Os nomes lidos ao longo do trecho de uma carta (em paralelo com as outras: não dependem umas das outras)."""
        span = c["t_end"] - c["t"]
        count = int(min(TRACE_MAX, max(3, round(span * TRACE_RATE))))
        reads: list[tuple[float, str]] = []
        crops: dict[str, np.ndarray] = {}
        for j, frame in enumerate(read_frames(info, side, fps=count / span, start=c["t"], duration=span)):
            if j >= count:
                break
            crop = _warp(frame, c["best_quad"])
            got = ocr.name_of(ocr.read_band(crop, band), names)
            if got and got[1] >= OTHER_MIN and got[2] >= OTHER_MARGIN:
                reads.append((round(c["t"] + j * span / count, 2), got[0]))
                crops.setdefault(got[0], crop)
        return reads, crops

    try:
        traced = ocr.map_cards(trace, todo, progress, "Lendo o título ao longo das cartas fracas")
    except ocr.Unavailable:
        return 0
    for c, (reads, crops) in zip(todo, traced):
        k = order.index(c)
        near = {x["name"] for x in order[max(0, k - 1):k] + order[k + 1:k + 2]}
        found = runs_of(reads, c["name"], near)
        if len(found) < 2:
            continue
        keep = next((r for r in found if r[0] == c["name"]), found[0])
        if keep[0] != c["name"]:  # a imagem errou as duas: a carta fica com a primeira lida
            row = _printing(con, keep[0], sets, indexed)
            old = c["card_id"]
            c.update(card_id=row["id"], set=row["set_code"], number=row["number"], name=row["name"], name_pt=row["name_pt"],
                     version=row["version"], rarity=row["rarity"], ink=row["ink"], renamed={"from": old, "title": keep[0]})
            c["alternatives"] = [{"card_id": old, "inliers": c.get("inliers")}] + [
                a for a in c.get("alternatives", []) if a["card_id"] not in (old, row["id"])][:2]
            cv2.imwrite(str(run_dir / c["crop"]), cv2.cvtColor(crops[keep[0]], cv2.COLOR_RGB2BGR))
        end = c["t_end"]
        end_of = lambda i: found[i + 1][1] if i + 1 < len(found) else end  # noqa: E731  (até o título seguinte)
        for i, r in enumerate(found):
            if r is keep:
                continue
            row = _printing(con, r[0], sets, indexed)
            uid = f"t{len(added) + 1}"
            cv2.imwrite(str(run_dir / f"crops/{uid}.jpg"), cv2.cvtColor(crops[r[0]], cv2.COLOR_RGB2BGR))
            added.append({**{key: v for key, v in c.items() if key not in ("renamed", "footer", "maybe_same_as")},
                          "uid": uid, "card_id": row["id"], "set": row["set_code"], "number": row["number"], "name": row["name"],
                          "name_pt": row["name_pt"], "version": row["version"], "rarity": row["rarity"], "ink": row["ink"],
                          "t": r[1], "t_end": end_of(i), "best_t": r[1], "crop": f"crops/{uid}.jpg", "inliers": None,
                          "alternatives": [], "found_by": "título"})
        at = found.index(keep)  # a carta que ficou: o trecho dela, sem o das que entraram
        if at > 0:
            c["t"] = keep[1]
        c["t_end"] = end_of(at)
    cards += added
    cards.sort(key=lambda c: c["t"])
    return len(added)


BASIC_WEAK = 60  # o terreno básico firmado com menos pontos que isso tem a linha de tipo conferida
TYPE_BAND = (0.50, 0.97, 0.04, 0.96)  # a metade de baixo do recorte: a linha de tipo do básico comum e a do de arte inteira
BASIC_TYPES = {"plains": "Plains", "island": "Island", "swamp": "Swamp", "mountain": "Mountain", "forest": "Forest",
               "planicie": "Plains", "ilha": "Island", "pantano": "Swamp", "montanha": "Mountain", "floresta": "Forest"}
TYPE_LINE = re.compile(r"(?:basic(snow)?land|terrenobasico(daneve)?)(" + "|".join(BASIC_TYPES) + ")")


def basic_of(name: str) -> tuple[str, bool] | None:
    """O tipo do terreno básico pelo nome da carta ("Snow-Covered Forest" → ("Forest", True)), ou None."""
    snow = name.startswith("Snow-Covered ")
    kind = name.removeprefix("Snow-Covered ")
    return (kind, snow) if kind in BASIC_TYPES.values() else None


def type_line(text: str) -> tuple[str, bool] | None:
    """O tipo do terreno básico na linha de tipo lida ("Basic Land — Forest", "Terreno Básico da Neve — Floresta"), ou None."""
    m = TYPE_LINE.search(ocr.norm_name(text))
    return (BASIC_TYPES[m.group(3)], bool(m.group(1) or m.group(2))) if m else None


def basic_type(con, cards: list[dict], run_dir: Path, progress, sets: list[str], indexed: Callable[[str], bool]) -> int:
    """O terreno básico fraco cuja linha de tipo diz outro tipo passa a ser o básico dela. Na #105, uma Forest de arte inteira (a
    promo da Judge Academy, de um set fora do catálogo) saía como a Mountain de arte inteira do Year of the Dragon, com 19 pontos:
    o estilo é parecido, ela não tem título no alto (o nome só está na linha de tipo, "Basic Land — Forest") e o rodapé só escolhe
    entre as impressões do mesmo nome. A impressão nova é uma dos sets do scan, senão de set com índice: o rodapé, que vem depois,
    acerta pelo set e pelo número. Só o básico com menos de `BASIC_WEAK` pontos: o firme não muda. Devolve quantas trocou."""
    todo = [c for c in cards if basic_of(c["name"]) and (c.get("inliers") or 0) < BASIC_WEAK and c.get("crop")]
    changed = 0
    for k, c in enumerate(todo):
        progress(k / len(todo), f"Conferindo o tipo dos terrenos básicos ({k + 1}/{len(todo)})")
        crop = cv2.imread(str(run_dir / c["crop"]))
        if crop is None:
            continue
        try:
            text = ocr.read_band(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB), TYPE_BAND)
        except ocr.Unavailable:
            break
        read = type_line(text)
        if read is None or read == basic_of(c["name"]):
            continue
        name = f"Snow-Covered {read[0]}" if read[1] else read[0]
        if not con.execute("SELECT 1 FROM cards WHERE game = 'magic' AND name = ? LIMIT 1", (name,)).fetchone():
            continue
        row = _printing(con, name, sets, indexed)
        old = c["card_id"]
        c.update(card_id=row["id"], set=row["set_code"], number=row["number"], name=row["name"], name_pt=row["name_pt"],
                 version=row["version"], rarity=row["rarity"], ink=row["ink"], renamed={"from": old, "type_line": text[:80]})
        c["alternatives"] = [{"card_id": old, "inliers": c.get("inliers")}] + [
            a for a in c.get("alternatives", []) if a["card_id"] not in (old, row["id"])][:2]
        changed += 1
    return changed


def basic_holes(con, items: list[dict], run_dir: Path, sets: list[str], indexed: Callable[[str], bool]) -> list[tuple[dict, object]]:
    """Os buracos não identificados (`items`, os itens para conferir da pilha) cujo recorte é um terreno básico: o básico de arte
    inteira não tem título no alto, e a imagem o confunde com o básico de arte inteira de outra promo (na #105, a Island da Judge
    Academy ia para conferir com a sugestão da Mountain do Year of the Dragon). A linha de tipo diz qual é. Devolve (item, a
    impressão escolhida), para o scan pôr a carta na lista."""
    out = []
    for u in items:
        crop = cv2.imread(str(run_dir / u["crop"])) if u.get("crop") else None
        if crop is None:
            continue
        try:
            read = type_line(ocr.read_band(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB), TYPE_BAND))
        except ocr.Unavailable:
            break
        if read is None:
            continue
        name = f"Snow-Covered {read[0]}" if read[1] else read[0]
        if con.execute("SELECT 1 FROM cards WHERE game = 'magic' AND name = ? LIMIT 1", (name,)).fetchone():
            out.append((u, _printing(con, name, sets, indexed)))
    return out


def _printing(con, name: str, sets: list[str], indexed: Callable[[str], bool]):
    rows = con.execute("SELECT id, set_code FROM cards WHERE game = 'magic' AND name = ?", (name,)).fetchall()
    rows.sort(key=lambda r: (r[1] not in sets, not indexed(r[1])))
    return db.card(con, rows[0][0])
