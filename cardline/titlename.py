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

from pathlib import Path
from typing import Callable

import cv2

from . import db, games, ocr, titlelang

OWN_MIN = 0.6  # o título lido parece pelo menos isso com um nome da carta: confirmado
OTHER_MIN = 0.85  # para trocar, ele tem de parecer pelo menos isso com outro nome do catálogo...
OTHER_MARGIN = 0.1  # ...com essa folga sobre o segundo nome mais parecido
MIN_LETTERS = 6  # a leitura curta (um pedaço do título, a carta cortada na borda) não troca nada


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


def check(con, cards: list[dict], run_dir: Path, progress, sets: list[str], indexed: Callable[[str], bool]) -> tuple[int, int]:
    """Confere o nome de cada carta pelo título do recorte e troca a carta quando o título diz, com folga, que é outra. A
    impressão nova é uma dos sets do scan, senão uma de set com índice (`indexed`), senão qualquer uma: o rodapé, que vem
    depois, acerta a impressão pelo set e pelo número. A carta trocada guarda de onde veio (`renamed`) e fica com a antiga
    nas alternativas; a que é o buraco vizinho sai de `cards`, e o trecho dela passa ao buraco. Devolve (trocadas, juntadas);
    sem o OCR, nada muda."""
    band = games.get("magic").title_band
    names: dict[str, str] | None = None
    order = sorted(cards, key=lambda c: c["t"])
    renamed = 0
    merged: list[dict] = []
    for k, c in enumerate(order):
        progress(None, f"Conferindo o nome pelo título ({k + 1}/{len(order)})")
        crop = cv2.imread(str(run_dir / c["crop"])) if c.get("crop") else None
        if crop is None:
            continue
        try:
            text = ocr.read_band(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB), band)
        except ocr.Unavailable:
            break
        if len(ocr.norm_name(text)) < MIN_LETTERS:
            continue
        if max(ocr.likeness(text, n) for n in [c["name"], *names_pt(con, c["name"])]) >= OWN_MIN:
            continue
        names = names if names is not None else catalog_names(con)
        got = ocr.name_of(text, names)
        if not got or got[1] < OTHER_MIN or got[2] < OTHER_MARGIN or got[0] == c["name"]:
            continue
        near = {x["name"]: x for x in order[max(0, k - 1):k] + order[k + 1:k + 2] if x not in merged}
        if got[0] in near:  # o título é o da carta de antes ou de depois
            other = near[got[0]]
            if other.get("found_by") or c.get("found_by"):  # com um buraco no meio, é a mesma carta: fica a do nome certo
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
