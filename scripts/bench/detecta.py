"""A detecção dos sets ("Detectar coleções") de uma pipeline do dono, com o código do worktree de onde roda: o resultado (os sets,
os de leve e as cartas vistas) e onde o tempo vai (os pontos dos quadros, a busca e a conferência dos candidatos). Só pipelines
do admin: as de contas grátis ficam fora de testes.

    cd ~/cardline-bench && PYTHONPATH=$PWD scripts/perf/isolado.sh python scripts/bench/detecta.py <id> <saída.json>

O worktree precisa do `data/` e do `prod-runs` da bancada (os vídeos vêm de `prod-runs/`, como no `bancada.py`). Para provar
que uma mudança não muda a detecção, compare o campo "result" das duas saídas (antes e depois): tem de sair igual.
"""

import json
import sqlite3
import sys
import time
from pathlib import Path

from cardline import scan
from cardline.config import load_settings


def main() -> None:
    rid, out = int(sys.argv[1]), Path(sys.argv[2])
    settings = load_settings()
    db = sqlite3.connect(f"file:{settings.db_path}?mode=ro", uri=True)
    kind, game, video = db.execute("SELECT kind, game, video FROM runs WHERE id = ?", (rid,)).fetchone()
    path = settings.root / "prod-runs" / Path(video).relative_to("runs")
    t0 = time.time()
    marks: list[list] = []

    def progress(fraction, message):
        phase = ("pontos" if (fraction or 0) < 0.45 else "busca") if message.startswith("Detectando") else \
            "conferência" if message.startswith("Conferindo") else message.split("(")[0].strip()
        if not marks or marks[-1][0] != phase:
            marks.append([phase, round(time.time() - t0, 1)])

    found = scan.find_sets(settings, path, progress, kind, game, None)
    total = round(time.time() - t0, 1)
    phases: dict[str, float] = {}
    for k, (phase, start) in enumerate(marks):
        end = marks[k + 1][1] if k + 1 < len(marks) else total
        phases[phase] = round(phases.get(phase, 0) + end - start, 1)
    out.write_text(json.dumps({"result": found, "seconds": total, "phases": phases}, ensure_ascii=False, sort_keys=True))
    print(f"#{rid}: {total} s {phases} · {len(found['sets'])} sets, {len(found['weak_sets'])} de leve, {len(found['seen_cards'])} cartas vistas")


if __name__ == "__main__":
    main()
