"""O que o PR toca nas áreas que pedem a aprovação do dono (as seções do `.github/CODEOWNERS`), no resumo do GitHub.

    uv run python scripts/ci/areas.py --base HEAD^1        # na esteira: o commit de merge do PR contra a main de antes
    uv run python scripts/ci/areas.py --base origin/main   # na máquina

Mostra, por seção (a esteira, o balanceamento, a entrada e saída de recursos), os arquivos que o PR mudou, e avisa quando o
PR mexe no código do equilíbrio sem subir o `petmetrics.BALANCE` (a regra do CLAUDE.md: "suba o `BALANCE` a cada mudança de
número ou de regra"). Só informa: quem trava o merge é a proteção da main, com a aprovação do code owner.
"""

from __future__ import annotations

import argparse
import fnmatch
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def sections() -> list[tuple[str, list[str]]]:
    """As seções do CODEOWNERS (a linha `# --- Título ---`) e os caminhos de cada uma."""
    out: list[tuple[str, list[str]]] = []
    for line in (ROOT / ".github" / "CODEOWNERS").read_text(encoding="utf-8").splitlines():
        head = re.match(r"#\s*---\s*(.+?)\s*-{3,}\s*$", line)
        if head:
            out.append((head.group(1).split(":")[0], []))
        elif line.strip() and not line.startswith("#") and out:
            out[-1][1].append(line.split()[0])
    return out


def owned(path: str, pattern: str) -> bool:
    pattern = pattern.lstrip("/")
    if pattern.endswith("/"):
        return path.startswith(pattern)
    return fnmatch.fnmatch(path, pattern)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base", default="HEAD^1")
    a = p.parse_args()
    base = subprocess.run(["git", "merge-base", a.base, "HEAD"], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()
    diff = subprocess.run(["git", "diff", "--name-only", base, "HEAD"], cwd=ROOT, check=True, capture_output=True, text=True)
    changed = diff.stdout.split()

    lines = ["### 🔐 Áreas que pedem a aprovação do dono", ""]
    touched = []
    for title, patterns in sections():
        files = [f for f in changed if any(owned(f, pat) for pat in patterns)]
        if files:
            touched.append(title)
            shown = ", ".join(f"`{f}`" for f in files[:15]) + (f" e mais {len(files) - 15}" if len(files) > 15 else "")
            lines.append(f"- **{title}:** {shown}")
    if touched:
        lines += ["", "_Com a proteção da main ligada, este PR só entra com a aprovação de @rcorbellini (o CODEOWNERS)._"]
    else:
        lines.append(f"_O PR não mexe em nenhuma delas ({len(changed)} arquivos mudaram): basta os testes passarem._")

    balance = next((pats for title, pats in sections() if title.startswith("Balanceamento")), [])
    code = [f for f in changed if f.startswith("cardline/") and any(owned(f, pat) for pat in balance)]
    if code:
        bump = subprocess.run(["git", "diff", base, "HEAD", "--", "cardline/petmetrics.py"], cwd=ROOT,
                              capture_output=True, text=True).stdout
        if not re.search(r"^\+BALANCE = ", bump, re.M):
            note = ("O PR mexe no código do equilíbrio e não subiu o `petmetrics.BALANCE`. Se mudou número ou regra, suba a "
                    "versão (o painel compara o antes e o depois por ela).")
            lines += ["", f"> ⚠️ {note}"]
            print(f"::warning file=cardline/petmetrics.py::{note}")

    text = "\n".join(lines) + "\n"
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a", encoding="utf-8") as f:
            f.write(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
