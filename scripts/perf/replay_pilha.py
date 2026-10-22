"""Replay do passo "Identificar cartas" de uma pipeline da produção, com o código e a configuração DESTE worktree.

Usa os sets que a produção já detectou (`sets.json`) e as opções da pipeline (modo de gravação, sets incluídos e
desligados), como a pipeline faz, e grava a saída em data/replay-scan/<id><sufixo>, sem tocar na produção.

    scripts/perf/isolado.sh env PYTHONPATH=$PWD ~/cardline/.venv/bin/python scripts/perf/replay_pilha.py 88 [--sem-rastro] [--memoria GB]

`--memoria GB` faz o scan enxergar só tanta memória livre: o orçamento de pontos por carta do índice único sai da memória livre
na hora (`scan.plan_workers`), e o PC ocupado (outro processo, o Ollama) dá menos pontos por carta.
"""

from __future__ import annotations

import dataclasses
import json
import sqlite3
import sys
import time
from pathlib import Path

from cardline import scan
from cardline.config import load_settings

if __name__ == "__main__":
    rid = int(sys.argv[1])
    settings = load_settings()
    suffix = ""
    if "--sem-rastro" in sys.argv:
        settings = dataclasses.replace(settings, pile_trace=False)
        suffix = "-sem-rastro"
    if "--memoria" in sys.argv:
        gb = float(sys.argv[sys.argv.index("--memoria") + 1])
        scan._mem_available = lambda: int(gb * 2**30)
        suffix += f"-mem{gb:g}"
    db = sqlite3.connect(f"file:{settings.db_path}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    run = db.execute("SELECT user_id, kind, game, video, set_hint, options FROM runs WHERE id = ?", (rid,)).fetchone()
    options = json.loads(run["options"] or "{}")
    prod = settings.root / "prod-runs" / f"u{run['user_id']}" / str(rid)
    detected = json.loads((prod / "sets.json").read_text())
    hint = [s.strip() for s in run["set_hint"].split(",")] if run["set_hint"] else None
    video = settings.root / "prod-runs" / Path(run["video"]).relative_to("runs")
    out = settings.data_dir / "replay-scan" / f"{rid}{suffix}"
    t0 = time.time()
    last = [0.0]

    def progress(fraction, message):
        if time.time() - last[0] >= 15:
            last[0] = time.time()
            print(f"[{time.time() - t0:6.0f}s] {message}", flush=True)

    res = scan.scan_video(settings, video, out, hint, progress, run["kind"], run["game"], extra_sets=options.get("more_sets"),
                          skip_sets=options.get("skip_sets"), detected=detected, mode=options.get("video_mode"))
    print(f"#{rid}{suffix}: {len(res['cards'])} cartas em {time.time() - t0:.0f}s -> {out / 'scan.json'}", flush=True)
