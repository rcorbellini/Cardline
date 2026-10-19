"""Diagnóstico de um cadastro em vídeo: de 3 em 3 s, o que o vídeo mostra contra o que o scan detectou.

Para cada instante, busca a carta nos índices leves de todos os sets (HNSW) e diz se o scan tem uma carta ali e se o set
da carta estava entre os sets detectados. Só leitura:  scripts/perf/isolado.sh uv run python scripts/perf/diag_cadastro.py ID UID
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import cv2

from cardline import ann, scan
from cardline.config import load_settings
from cardline.index import indexed_sets
from cardline.video import probe, read_frames

if __name__ == "__main__":
    rid, uid = sys.argv[1], sys.argv[2]
    step = float(sys.argv[3]) if len(sys.argv) > 3 else 3.0
    s = load_settings()
    truth = json.loads((s.root / "prod-runs" / f"u{uid}" / rid / "scan.json").read_text())
    video = s.root / "prod-runs" / Path(truth["video"]).relative_to("runs")
    info = probe(video)
    db = sqlite3.connect(f"file:{s.db_path}?mode=ro", uri=True)
    name = lambda cid: db.execute("SELECT name, number, set_code FROM cards WHERE id = ?", (cid,)).fetchone()  # noqa: E731
    engine = ann.open_engine(s, "magic", indexed_sets(s, "magic"))
    matcher = ann.AnnMatcher(engine, scan.GRID_FEATURES)
    cover = [(c["t"], c["t"] + c["frames"] / truth.get("analysis_fps", 10.0), name(c["card_id"])) for c in truth["cards"] if c.get("t") is not None]
    print(f"{len(truth['cards'])} cartas no scan, {len(truth['sets'])} sets: {', '.join(x[4:] for x in truth['sets'])}")
    miss = 0
    for n, frame in enumerate(read_frames(info, scan.GRID_SHORT_SIDE, fps=1 / step)):
        t = n * step
        gray = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)
        found = [m for m in matcher.match(gray, candidates=9) if m.inliers >= 8]
        have = [c[2][0] for c in cover if c[0] - 0.5 <= t <= c[1] + 0.5]
        top = [(name(engine.ref.card_ids[m.card]), m.inliers) for m in found[:2]]
        flag = "" if have else "  <- SEM CARTA NO SCAN"
        miss += 0 if have else 1
        print(f"{t:5.1f}s scan: {have or '-'} | índice leve: " + ", ".join(f"{a[0]} {a[2][4:]}/{a[1]} ({i}p{'' if a[2] in truth['sets'] else ', set FORA dos detectados'})" for a, i in top) + flag)
    print(f"instantes sem carta no scan: {miss}")
