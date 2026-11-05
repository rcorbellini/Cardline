"""Lorcana: a versão da carta pelo título impresso. O mesmo personagem tem várias versões ("Magic Broom - Lively Sweeper",
"Magic Broom - Illuminary Keeper"), cada uma com a sua arte, e a imagem com reflexo pode casar a versão errada: na #162 (um
deck em sleeves com brilho), as Magic Broom - Illuminary Keeper saíam como Lively Sweeper. O nome e a versão ficam em linhas
próprias, logo abaixo da arte (`Game.title_band`), e o OCR lê os dois.

Só troca com prova forte: a versão lida parece pelo menos `MIN` com outra versão do mesmo nome, com folga de `MARGIN` sobre a
segunda mais parecida (a atual entre elas). Troca só a versão: o nome continua o da imagem, então o título de uma vizinha de
outro nome no recorte não muda nada.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

import cv2

from . import db, games, ocr

MIN = 0.85  # semelhança mínima do título lido com o nome e a versão
MARGIN = 0.1  # folga sobre a segunda versão mais parecida
SIZE = (420, 588)  # o recorte é lido nesse tamanho (o da pilha, `pile.CROP`): a faixa sai com a mesma altura de letra


def check(con, cards: list[dict], run_dir: Path, progress, sets: list[str], indexed: Callable[[str], bool]) -> int:
    """Confere a versão de cada carta de Lorcana pelo título do recorte e troca quando ele diz, com folga, que é outra versão do
    mesmo nome. A impressão nova é uma dos sets do scan, senão de set com índice. A carta trocada guarda de onde veio
    (`renamed`) e fica com a antiga nas alternativas. Devolve quantas trocou; sem o OCR, nada muda."""
    band = games.get("lorcana").title_band

    def read(c: dict) -> str | None:
        crop = cv2.imread(str(run_dir / c["crop"])) if c.get("crop") else None
        if crop is None:
            return None
        try:
            return "\n".join(ocr.read_lines(cv2.resize(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB), SIZE), band))
        except ocr.Unavailable:
            return None

    texts = ocr.map_cards(read, cards, progress, "Conferindo a versão pelo título")
    swapped = 0
    for c, text in zip(cards, texts):
        if not text or not c.get("version"):
            continue
        rows = con.execute("SELECT id, set_code, version FROM cards WHERE game = 'lorcana' AND name = ? AND version IS NOT NULL",
                           (c["name"],)).fetchall()
        versions = {r[2] for r in rows}
        if len(versions) < 2:
            continue
        keys: dict[str, str] = {}
        for v in sorted(versions):  # uma chave por versão (`ocr.title_of` junta as linhas nas duas ordens): a folga é sobre outra versão
            keys.setdefault(ocr.norm_name(f"{c['name']} {v}"), v)
        found = ocr.title_of(text, keys)
        # a mesma versão escrita de outro jeito no catálogo ('"Giant Fairy"', de uma promo, e 'Giant Fairy') não é outra: trocava a
        # Tinker Bell da #162 pela promo, conforme a ordem do conjunto
        if not found or ocr.norm_name(found[0]) == ocr.norm_name(c["version"]) or found[1] < MIN or found[2] < MARGIN:
            continue
        chosen = sorted((r for r in rows if ocr.norm_name(r[2]) == ocr.norm_name(found[0])),
                        key=lambda r: (r[1] not in sets, not indexed(r[1]), r[1]))
        row = db.card(con, chosen[0][0])
        old = c["card_id"]
        c.update(card_id=row["id"], set=row["set_code"], number=row["number"], name=row["name"], name_pt=row["name_pt"],
                 version=row["version"], rarity=row["rarity"], ink=row["ink"], renamed={"from": old, "title": text.replace("\n", " ")[:80]})
        c["alternatives"] = [{"card_id": old, "inliers": c.get("inliers")}] + [
            a for a in c.get("alternatives", []) if a["card_id"] not in (old, row["id"])][:2]
        swapped += 1
    return swapped
