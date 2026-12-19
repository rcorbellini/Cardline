"""O texto de uma régua: no resumo da rodada (GITHUB_STEP_SUMMARY) e, para o comentário no PR, no arquivo de
`CI_COMENTARIO` (`scripts/ci/comentar.py`)."""

from __future__ import annotations

import os


def write(text: str) -> None:
    for var in ("GITHUB_STEP_SUMMARY", "CI_COMENTARIO"):
        target = os.environ.get(var)
        if target:
            with open(target, "a", encoding="utf-8") as f:
                f.write(text + "\n")
    print(text)
