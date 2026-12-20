"""O texto de uma régua: o inteiro no resumo da rodada (GITHUB_STEP_SUMMARY) e, para o comentário no PR, só o que
mudou no arquivo de `CI_COMENTARIO` (`scripts/ci/comentar.py`). Sem o que mudou, o arquivo não é escrito, e a régua não
comenta (o pedido do dono, 20/12/2026: "trazer pros comentários só o que alterou nos números")."""

from __future__ import annotations

import os


def write(text: str, comment: str | None = None) -> None:
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a", encoding="utf-8") as f:
            f.write(text + "\n")
    target = os.environ.get("CI_COMENTARIO")
    if target and comment:
        with open(target, "a", encoding="utf-8") as f:
            f.write(comment + "\n")
    print(text)
