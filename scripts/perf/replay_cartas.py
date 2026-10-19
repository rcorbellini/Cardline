"""Replay no nível das cartas: o scan COMPLETO com a configuração atual contra as cartas gravadas no scan.json da produção.

Mesmo conjunto de sets não prova mesmas cartas (sets a mais podem trazer cartas erradas). Aqui o scan inteiro roda de novo
(saída fora de `prod-runs`) e compara, por pipeline, as cartas (card_id e quantas cópias) com as da produção.

    scripts/perf/isolado.sh uv run python scripts/perf/replay_cartas.py --ids 17,55,63 [--flann]
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sqlite3
import time
from collections import Counter
from pathlib import Path

from cardline import scan
from cardline.config import load_settings


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--ids", required=True)
    p.add_argument("--compartilhado", action="store_true", help="shared_scan_index = true (um índice só no scan)")
    p.add_argument("--orcamento", type=int, default=0, help="shared_index_budget (1200000 = o mesmo índice do jeito antigo)")
    p.add_argument("--flann", action="store_true", help="o jeito antigo (sem HNSW, quadros-chave nem fotos em paralelo)")
    a = p.parse_args()
    settings = load_settings()
    if a.flann:
        settings = dataclasses.replace(settings, matcher_engine="flann", detect_keyframes=False, parallel_photo_sets=False)
    if a.compartilhado:
        settings = dataclasses.replace(settings, shared_scan_index=True, **({"shared_index_budget": a.orcamento} if a.orcamento else {}))
    db = sqlite3.connect(f"file:{settings.db_path}?mode=ro", uri=True)
    out = settings.data_dir / "replay-cartas.jsonl"
    for rid in (int(x) for x in a.ids.split(",")):
        uid, kind, game, hint = db.execute("SELECT user_id, kind, game, set_hint FROM runs WHERE id = ?", (rid,)).fetchone()
        truth = json.loads((settings.root / "prod-runs" / f"u{uid}" / str(rid) / "scan.json").read_text())
        video = settings.root / "prod-runs" / Path(truth["video"]).relative_to("runs")
        work = settings.data_dir / "replay-scan" / str(rid)
        t = time.time()
        res = scan.scan_video(settings, video, work, None, lambda f, m=None: None, kind, game)
        mine = Counter(c["card_id"] for c in res["cards"])
        prod = Counter(c["card_id"] for c in truth["cards"] if not c.get("manual"))  # sem as cartas que a pessoa trocou à mão
        rec = {"run": rid, "kind": kind, "game": game, "motor": "flann" if a.flann else "compartilhado" if a.compartilhado else "novo", "tempo": round(time.time() - t, 1),
               "sets": res["sets"], "sets_producao": truth["sets"], "cartas": sum(mine.values()), "cartas_producao": sum(prod.values()),
               "faltam": sorted((prod - mine).elements()), "a_mais": sorted((mine - prod).elements()), "hint": bool(hint)}
        with open(out, "a") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(f"#{rid:<3} {game:8} {rec['motor']:5} {rec['tempo']:6.1f}s cartas {rec['cartas']}/{rec['cartas_producao']} "
              f"faltam {len(rec['faltam'])} a_mais {len(rec['a_mais'])} sets {'=' if sorted(res['sets']) == sorted(truth['sets']) else '≠'}", flush=True)


if __name__ == "__main__":
    main()
