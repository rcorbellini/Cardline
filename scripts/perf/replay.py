"""Replay das pipelines históricas: os sets que cada configuração acha contra os que a produção gravou no scan.json.

Só a detecção dos sets muda (motor de busca, quadros-chave); o scan seguinte usa os sets achados, então conjunto de
sets igual = resultado igual. Vídeos e scan.json vêm de `prod-runs/` (só leitura); o banco é o do próprio worktree
(`scripts/perf/preparar_dados.sh`). Rode por `scripts/perf/isolado.sh`, com os índices HNSW já construídos:

    scripts/perf/isolado.sh uv run python scripts/perf/replay.py [--jogo magic] [--limite 10] [--config hnsw]
"""

from __future__ import annotations

import argparse
import gc
import dataclasses
import json
import sqlite3
import time
from pathlib import Path

from cardline import ann, photo as photos, scan
from cardline.config import load_settings
from cardline.video import probe

CONFIGS = {  # nome: (matcher_engine, detect_keyframes, parallel_photo_sets)
    "flann": ("flann", False, False),  # o motor de hoje (cadastro não usa quadros-chave: "keyframes" é igual a este)
    "keyframes": ("flann", True, False),
    "hnsw": ("hnsw", False, False),
    "hnsw+keyframes": ("hnsw", True, False),
    "foto-paralela": ("flann", False, True),  # só muda a busca dos sets de uma foto
}


def detect(settings, kind: str, game: str, video: Path) -> list[str]:
    noop = lambda f, m=None: None  # noqa: E731
    if settings.matcher_engine == "flann":  # o índice HNSW (6 GB em Magic) não fica na memória junto com os lotes do FLANN
        ann._CACHE.clear()
        gc.collect()
    try:
        if photos.is_photo(video):
            still, _ = photos.load(video, scan.GRID_SHORT_SIDE)
            return sorted(scan.photo_sets(settings, still, noop, game))
        return sorted(scan.detect_sets(settings, probe(video), noop, game, every=kind == "cadastro", weak=[]))
    except RuntimeError as e:  # "Nenhuma carta reconhecida": sem sets
        return [f"ERRO: {str(e)[:40]}"]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--jogo")
    p.add_argument("--limite", type=int, default=0)
    p.add_argument("--config", action="append", choices=list(CONFIGS), help="padrão: todas menos a flann")
    p.add_argument("--ef", type=int, default=0, help="hnsw_ef (padrão: o do cardline.toml)")
    p.add_argument("--ids", default="", help="só estas pipelines, ex.: 57,63")
    p.add_argument("--desde", type=int, default=0, help="a partir deste id de pipeline")
    p.add_argument("--tipo", choices=["abertura", "cadastro"])
    p.add_argument("--base", default="", help="ids de pipelines em que também roda o FLANN de hoje (é lento), ex.: 17,37")
    a = p.parse_args()
    settings = load_settings()
    prod = Path(settings.root / "prod-runs")
    db = sqlite3.connect(f"file:{settings.db_path}?mode=ro", uri=True)
    rows = db.execute("SELECT id, user_id, kind, game FROM runs WHERE status = 'done' AND kind IN ('abertura', 'cadastro')"
                      + (" AND game = ?" if a.jogo else "") + (" AND kind = ?" if a.tipo else "") + " ORDER BY id",
                      tuple(x for x in (a.jogo, a.tipo) if x)).fetchall()
    base = {int(x) for x in a.base.split(",") if x}
    out = settings.data_dir / "replay.jsonl"
    done = 0
    for rid, uid, kind, game in rows:
        if rid < a.desde or (a.ids and rid not in {int(x) for x in a.ids.split(",")}):
            continue
        folder = prod / f"u{uid}" / str(rid)
        try:
            truth = json.loads((folder / "scan.json").read_text())
        except (OSError, ValueError):
            continue
        video = settings.root / "prod-runs" / Path(truth["video"]).relative_to("runs")
        if not video.exists():
            continue
        for name in (["flann"] if rid in base else []) + (a.config or [c for c in CONFIGS if c not in ("flann", "foto-paralela")]):
            engine, keyframes, par = CONFIGS[name]
            t = time.time()
            got = detect(dataclasses.replace(settings, matcher_engine=engine, detect_keyframes=keyframes, parallel_photo_sets=par,
                                                         **({"hnsw_ef": a.ef} if a.ef else {})), kind, game, video)
            rec = {"ef": a.ef or settings.hnsw_ef, "run": rid, "kind": kind, "game": game, "config": name, "tempo": round(time.time() - t, 1),
                   "igual": got == sorted(truth["sets"]), "achou": got, "producao": sorted(truth["sets"]),
                   "perdeu": sorted(set(truth["sets"]) - set(got)), "a_mais": sorted(set(got) - set(truth["sets"]))}
            with open(out, "a") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"#{rid:<3} {kind:8} {game:8} {name:15} {rec['tempo']:6.1f}s {'igual' if rec['igual'] else 'PERDEU ' + str(rec['perdeu']) if rec['perdeu'] else 'a mais ' + str(rec['a_mais'])}",
                  flush=True)
        done += 1
        if a.limite and done >= a.limite:
            break


if __name__ == "__main__":
    main()
