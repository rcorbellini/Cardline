"""Os pontos de recomeço do reconhecimento: o estado guardado antes de algumas etapas (`scan.RECIPE`, `resume`) e o que ele
depende. Leve de propósito (sem OpenCV nem índices): a página confere de onde a pipeline pode recomeçar a cada atualização.

Cada ponto são dois arquivos em `<pipeline>/etapas/`: `<etapa>.pkl`, o estado (que só o `scan` abre), e `<etapa>.json`, o nome
da etapa, a ordem dela na receita e a impressão digital das entradas (`fingerprint`)."""

from __future__ import annotations

import json
from pathlib import Path

STATE_VERSION = 1  # o formato do estado guardado: mudou, o de antes não vale


def state_dir(run_dir: Path) -> Path:
    return run_dir / "etapas"


def fingerprint(video: Path, kind: str, game: str, mode: str | None, hint: list[str] | None, extra_sets: list[str] | None,
                skip_sets: list[str] | None, detected: dict | None) -> dict:
    """O que o estado guardado depende: o vídeo, o tipo, o jogo, o jeito de gravar e os sets (os escolhidos e os detectados).
    Mudou qualquer um, o guardado não vale, e o reconhecimento lê o vídeo de novo."""
    try:
        size = video.stat().st_size
    except OSError:
        size = None
    return {"video": video.name, "size": size, "kind": kind, "game": game, "mode": mode, "hint": hint, "extra_sets": extra_sets,
            "skip_sets": skip_sets, "detected": json.loads(json.dumps(detected, sort_keys=True)) if detected else None,
            "version": STATE_VERSION}


def write_meta(run_dir: Path, key: str, label: str, order: int, fp: dict, saved_at: str) -> None:
    path = state_dir(run_dir) / f"{key}.pkl"
    meta = {"label": label, "order": order, "fingerprint": fp, "saved_at": saved_at, "bytes": path.stat().st_size}
    (state_dir(run_dir) / f"{key}.json").write_text(json.dumps(meta, ensure_ascii=False))


def meta(run_dir: Path, key: str) -> dict | None:
    try:
        return json.loads((state_dir(run_dir) / f"{key}.json").read_text())
    except (OSError, ValueError):
        return None


def points(run_dir: Path, fp: dict) -> list[tuple[str, str]]:
    """Os pontos de onde este reconhecimento pode recomeçar (a chave e o nome da etapa), na ordem da receita."""
    found = []
    for path in state_dir(run_dir).glob("*.json"):
        m = meta(run_dir, path.stem)
        if m and m.get("fingerprint") == fp and (state_dir(run_dir) / f"{path.stem}.pkl").exists():
            found.append((m.get("order", 0), path.stem, m.get("label", path.stem)))
    return [(key, label) for _, key, label in sorted(found)]
