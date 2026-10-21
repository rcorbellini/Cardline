"""Por que um set visto de leve não firmou na detecção: refaz a detecção dos sets de uma pipeline e mostra, para cada set
conferido, os instantes que a conferência olhou e quantos pontos o índice inteiro dele deu em cada um.

    scripts/perf/isolado.sh env PYTHONPATH=$PWD ~/cardline/.venv/bin/python scripts/perf/diag_conferencia.py 105 mtg-mat,mtg-mh2
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import cv2

from cardline import scan
from cardline.config import load_settings
from cardline.index import load_index
from cardline.matcher import Matcher
from cardline.video import probe, read_frame_at

if __name__ == "__main__":
    rid, watch = int(sys.argv[1]), set(sys.argv[2].split(","))
    settings = load_settings()
    db = sqlite3.connect(f"file:{settings.db_path}?mode=ro", uri=True)
    video, game = db.execute("SELECT video, game FROM runs WHERE id = ?", (rid,)).fetchone()
    info = probe(settings.root / "prod-runs" / Path(video).relative_to("runs"))
    real = scan._confirm_sets

    def confirm(settings, info, progress, seen, found, weak):
        for code in sorted(watch):
            hits = sorted(seen.get(code, []), reverse=True)
            print(f"{code}: no índice leve {len(hits)} quadros; os melhores {[(n, round(t, 2)) for n, t in hits[:6]]}", flush=True)
            if not hits:
                continue
            matcher = Matcher(load_index(settings, [code]), nfeatures=scan.GRID_FEATURES)
            for n, t in hits[:6]:
                gray = cv2.cvtColor(read_frame_at(info, t, scan.GRID_SHORT_SIDE), cv2.COLOR_RGB2GRAY)
                best = max([0] + [m.inliers for m in matcher.match(gray, candidates=scan.GRID_CARDS)])
                print(f"   {t:7.2f}s  leve {n:3d}  inteiro {best:3d}{'  <- conferido' if (n, t) in hits[:scan.SET_CHECK_FRAMES] else ''}", flush=True)
        return real(settings, info, progress, seen, found, weak)

    scan._confirm_sets = confirm
    weak: list = []
    sets = scan.detect_sets(settings, info, lambda f, m: None, game, every=True, weak=weak, seen_cards=set())
    print(json.dumps({"sets": len(sets), "fracos": weak}, ensure_ascii=False))
