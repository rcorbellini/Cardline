"""As fotos de cadastro do dono, do zero: a detecção dos sets e o scan do código DESTE worktree em cada foto (sem os sets
guardados, porque a foto que não achava set nenhum é justamente o caso), contra o scan.json que a produção gravou.

    scripts/perf/isolado.sh env PYTHONPATH=$PWD .venv/bin/python scripts/bench/fotos.py SAIDA [ID ...] [--sets-de RODADA]

Sem IDs, todas as fotos de cadastro do dono (u1). Cada foto roda num processo próprio. A saída fica em SAIDA/<id>/
(o scan.json e o tempo) e a tabela em SAIDA/resultado.md. Só fotos do dono: as de contas grátis ficam fora de testes.
"""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PHOTO_EXT = (".jpg", ".jpeg", ".png", ".webp", ".heic")


def photo_runs(db: Path) -> list[int]:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = con.execute("SELECT id, video_name FROM runs WHERE user_id = 1 AND kind = 'cadastro' ORDER BY id").fetchall()
    return [rid for rid, name in rows if (name or "").lower().endswith(PHOTO_EXT)]


def run_one(rid: int, out: Path, reuse: Path | None = None) -> None:
    """`reuse`: a pasta de uma rodada anterior, de onde vêm os sets achados (o scan sem os ~5 min da detecção em Magic)."""
    from cardline import scan
    from cardline.config import load_settings

    settings = load_settings()
    con = sqlite3.connect(f"file:{settings.db_path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    run = con.execute("SELECT kind, game, video, set_hint, options FROM runs WHERE id = ?", (rid,)).fetchone()
    options = json.loads(run["options"] or "{}")
    hint = [s.strip() for s in run["set_hint"].split(",")] if run["set_hint"] else None
    video = settings.root / "prod-runs" / Path(run["video"]).relative_to("runs")
    out.mkdir(parents=True, exist_ok=True)
    detect = scan._detect
    detected = json.loads((reuse / "sets.json").read_text()) if reuse and (reuse / "sets.json").exists() else None

    def keep(*args, **kw):  # os sets achados ficam guardados para a próxima rodada
        found = detect(*args, **kw)
        (out / "sets.json").write_text(json.dumps(found, ensure_ascii=False))
        return found

    scan._detect = keep
    t0 = time.time()
    try:
        scan.scan_video(settings, video, out, hint, lambda f, m=None: None, run["kind"], run["game"],
                        extra_sets=options.get("more_sets"), skip_sets=options.get("skip_sets"), detected=detected)
        error = None
    except RuntimeError as exc:
        error = str(exc)
    (out / "tempo.json").write_text(json.dumps({"seconds": round(time.time() - t0, 1), "error": error}, ensure_ascii=False))


def summary(path: Path) -> tuple[Counter, int, list[str]]:
    if not path.exists():
        return Counter(), 0, []
    data = json.loads(path.read_text())
    # a carta que a pessoa confirmou em "Para conferir" (`manual`) era, no scan, um item para conferir
    cards = [c for c in data["cards"] if not c.get("manual")]
    return Counter(c["name"] for c in cards), len(data.get("unsure", [])) + len(data["cards"]) - len(cards), data.get("sets", [])


def main() -> None:
    if sys.argv[1] == "--um":
        run_one(int(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]) if len(sys.argv) > 4 else None)
        return
    args = sys.argv[1:]
    reuse = None
    if "--sets-de" in args:  # os sets de uma rodada anterior: só o scan roda de novo
        k = args.index("--sets-de")
        reuse = Path(args[k + 1]).resolve()
        del args[k:k + 2]
    out = Path(args[0]).resolve()
    ids = [int(a) for a in args[1:]] or photo_runs(ROOT / "data" / "cardline.db")
    rows = ["| Foto | Antes (produção) | Agora | Perdidas | Novas | Conferir antes → agora | Tempo |", "|---|---|---|---|---|---|---|"]
    lost_total = 0
    for rid in ids:
        case = out / str(rid)
        print(f"#{rid}…", flush=True)
        subprocess.run([sys.executable, __file__, "--um", str(rid), str(case)] + ([str(reuse / str(rid))] if reuse else []), check=True)
        prod = next((ROOT / "prod-runs").glob(f"u*/{rid}/scan.json"), None)
        before, unsure_before, _ = summary(prod) if prod else (Counter(), 0, [])
        after, unsure_after, _ = summary(case / "scan.json")
        lost, new = before - after, after - before
        lost_total += sum(lost.values())
        t = json.loads((case / "tempo.json").read_text())
        rows.append(f"| #{rid} | {sum(before.values())} | {sum(after.values())}{' (' + t['error'][:40] + ')' if t['error'] else ''} | "
                    f"{', '.join(f'{n}×{k}' for k, n in lost.items()) or '—'} | {sum(new.values())} | {unsure_before} → {unsure_after} | "
                    f"{t['seconds']:.0f} s |")
        (out / "resultado.md").write_text("\n".join(rows + ["", f"Cartas perdidas no total: {lost_total}"]) + "\n")
    print((out / "resultado.md").read_text())


if __name__ == "__main__":
    main()
