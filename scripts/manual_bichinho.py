"""Gera o manual do jogador do bichinho (`docs/manual-bichinho.md`) e confere se ele acompanha o jogo.

    uv run python scripts/manual_bichinho.py             # grava o arquivo (recusa se o texto mudou sem subir a VERSION)
    uv run python scripts/manual_bichinho.py --conferir  # só confere: sai com 1 se há o que revisar

O `--conferir` olha duas coisas:
1. o arquivo está igual ao que o código gera (um número que mudou numa constante muda o manual sozinho);
2. os commits que mexeram nos módulos de cada seção (`petmanual.SECTIONS[...]["sources"]`) depois da última revisão do
   manual (o último commit que mudou `cardline/petmanual.py`). Cada um é uma regra que pode ter mudado: leia a seção,
   corrija o texto se precisar e suba `petmanual.VERSION` (mesmo sem mudar o texto: é o que marca a revisão).

A rotina de publicação (`docs/operacao.md`, passo 1) pede para rodar o `--conferir` antes de publicar."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cardline import petmanual  # noqa: E402

OUT = ROOT / "docs" / "manual-bichinho.md"
SELF = "cardline/petmanual.py"


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout.strip()


def pending() -> dict[str, list[str]]:
    """As seções e os commits nos módulos delas depois da última revisão do manual (o último commit no petmanual.py)."""
    try:
        last = _git("log", "-1", "--format=%H", "--", SELF)
    except (subprocess.CalledProcessError, FileNotFoundError):
        return {}
    if not last:
        return {}
    out: dict[str, list[str]] = {}
    for s in petmanual.SECTIONS:
        files = [f"cardline/{m}.py" for m in s["sources"]]
        log = _git("log", "--format=%h %s", f"{last}..HEAD", "--", *files)
        if log:
            out[s["title"]] = log.splitlines()
    return out


def _body(text: str) -> str:
    return re.sub(r"^Versão \S+\. ", "", text, count=1, flags=re.M)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--conferir", action="store_true", help="só confere se o manual está em dia com o jogo")
    a = p.parse_args()
    new = petmanual.markdown()
    old = OUT.read_text() if OUT.exists() else None
    rel = OUT.relative_to(ROOT)
    if not a.conferir:
        if old is not None and _body(old) != _body(new) and f"Versão {petmanual.VERSION}." in old:
            print(f"O manual mudou e a VERSION continua {petmanual.VERSION}: suba petmanual.VERSION (os programas a usam para "
                  "saber que precisam reler) e rode de novo.")
            return 1
        if new != old:
            OUT.write_text(new)
            print(f"{rel} gravado (versão {petmanual.VERSION}). Revise o diff antes do commit.")
        else:
            print(f"{rel} em dia (versão {petmanual.VERSION}).")
        return 0
    bad = 0
    if new != old:
        print(f"{rel} está velho: o texto ou um número do jogo mudou. Revise as seções, suba petmanual.VERSION e rode "
              "scripts/manual_bichinho.py.")
        bad = 1
    todo = pending()
    if todo:
        print("O jogo mudou depois da última revisão do manual. Confira se estas seções ainda dizem a verdade:")
        for title, commits in todo.items():
            print(f"\n  {title}")
            for c in commits[:8]:
                print(f"    {c}")
            if len(commits) > 8:
                print(f"    … e mais {len(commits) - 8}")
        print("\nCorrija o que ficou falso em cardline/petmanual.py, suba petmanual.VERSION (mesmo sem mudar o texto: é o que "
              "marca a revisão) e rode scripts/manual_bichinho.py.")
        bad = 1
    if not bad:
        print(f"{rel} em dia (versão {petmanual.VERSION}), sem mudanças no jogo depois da última revisão.")
    return bad


if __name__ == "__main__":
    raise SystemExit(main())
