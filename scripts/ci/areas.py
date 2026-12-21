"""O que o PR toca nas áreas que pedem a aprovação do dono (as seções do `.github/CODEOWNERS`), no resumo do GitHub.

    uv run python scripts/ci/areas.py --base HEAD^1        # na esteira: o commit de merge do PR contra a main de antes
    uv run python scripts/ci/areas.py --base origin/main   # na máquina

Mostra, por seção (os testes do balanceamento e da economia, a esteira), os arquivos que o PR mudou; quando a fotografia
dos números mudou (`tests/numeros/`), o que mudou número a número; e avisa quando o equilíbrio mudou sem subir o
`petmetrics.BALANCE` (a regra do CLAUDE.md: "suba o `BALANCE` a cada mudança de número ou de regra"). Só informa: quem trava
o merge é a proteção da main, com a aprovação do code owner.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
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

    # a fotografia dos números: o que mudou, número a número, para o dono aprovar sabendo o quê
    sys.path.insert(0, str(ROOT / "scripts" / "ci"))
    import numeros

    photos = [f for f in changed if f.startswith("tests/numeros/") and f.endswith(".json")]
    renewed = []  # as fotografias que já existiam e mudaram (a primeira não pede subir o BALANCE)
    numbers: list[str] = []  # o que muda nas fotografias: o comentário no PR leva só isto
    for path in photos:
        old = subprocess.run(["git", "show", f"{base}:{path}"], cwd=ROOT, capture_output=True, text=True)
        before = json.loads(old.stdout) if old.returncode == 0 else {}
        if before and path.endswith(("balanceamento.json", "fichas.json", "premios.json", "efeitos.json", "recursos.json", "eventos.json")):
            renewed.append(path)
        after = json.loads((ROOT / path).read_text(encoding="utf-8")) if (ROOT / path).exists() else {}
        diff = numeros.differences(before, after, limit=25)
        part = ["", f"**O que muda em `{path}`** ({len(diff)} {'linha' if len(diff) == 1 else 'linhas'}):", ""]
        part += [f"- {line}" for line in diff] or ["- nada (só a forma do arquivo)"]
        lines += part
        if diff:
            numbers += part
    if renewed:
        bump = subprocess.run(["git", "diff", base, "HEAD", "--", "cardline/petmetrics.py"], cwd=ROOT,
                              capture_output=True, text=True).stdout
        if not re.search(r"^\+BALANCE = ", bump, re.M):
            note = ("O equilíbrio mudou (a fotografia é nova) e o `petmetrics.BALANCE` não subiu. Suba a versão: o painel "
                    "compara o antes e o depois por ela.")
            lines += ["", f"> ⚠️ {note}"]
            numbers += ["", f"> ⚠️ {note}"]
            print(f"::warning file=cardline/petmetrics.py::{note}")

    text = "\n".join(lines) + "\n"
    import resumo  # a pasta scripts/ci entra no caminho por ser a do próprio script
    resumo.write(text, "\n".join(["### 📸 A fotografia dos números", *numbers]) + "\n" if numbers else None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
