"""O triângulo das builds na esteira: a régua da arena antes (a main) e depois (o PR), lado a lado, no resumo do GitHub.

    uv run python scripts/ci/triangulo.py --base origin/main            # mede só se o PR mexeu no que a régua lê
    uv run python scripts/ci/triangulo.py --base origin/main --sempre   # mede de qualquer jeito
    uv run python scripts/ci/triangulo.py --base origin/main --lutas 40 --procs 3

A régua é a do checklist do motor único (`scripts/bichinho_checklist.py`, sem a parte `motor`, que lê o banco): o
triângulo pela árvore de talentos nos níveis 60, 120, 200 e 400 (o tanque vence o golpe, o golpe vence o arcano e o arcano
vence o tanque), o golpe veloz contra o forte, o atirador, as escolhas únicas que dominavam e quanto dura uma vida. As
sementes são fixas: a mesma pasta dá o mesmo número, e a diferença entre a main e o PR vem do código do PR (uma mudança
pequena também embaralha as sortes, então espere uns pontos de ruído nos itens que não tinham por que mudar).

Não bloqueia o merge: mostra o que entrou e o que saiu da meta. Quem decide é o dono, na aprovação do PR (o CODEOWNERS
pede a dele quando o PR mexe no equilíbrio). Sai com erro só se a régua quebrar (o PR deixou o script sem rodar).
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PARTS = ["triangulo", "golpe", "atirador", "escolhas", "vida"]
# o que a régua lê: o código do bichinho e os próprios scripts da régua (mudar a meta também é mudar o equilíbrio)
WATCHED = re.compile(r"^(cardline/pet[^/]*\.py|scripts/(arena_balance|bichinho_checklist|bichinho_curvas|bichinho_motores)\.py)$")
ROW = re.compile(r"^(?P<item>\S.*?)\s{2,}(?P<value>\S.*?)\s{3}meta (?P<goal>.*?)\s+(?P<mark>ok|FORA|—)$")


def git(*args: str, cwd: Path = ROOT) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def measure(folder: Path, lutas: int, procs: int) -> tuple[dict[str, tuple[str, str, str]], str]:
    """Roda a régua no código de `folder` e devolve {item: (valor, meta, ok|FORA)} e a saída inteira."""
    out = subprocess.run([sys.executable, str(folder / "scripts" / "bichinho_checklist.py"), *PARTS,
                          "--lutas", str(lutas), "--procs", str(procs)],
                         cwd=folder, capture_output=True, text=True)
    if out.returncode:
        raise RuntimeError(f"a régua não rodou em {folder}:\n{out.stdout[-1500:]}\n{out.stderr[-1500:]}")
    rows = {}
    for line in out.stdout.splitlines():
        m = ROW.match(line)
        if m:
            rows[m["item"].strip()] = (m["value"].strip(), m["goal"].strip(), m["mark"])
    return rows, out.stdout


def table(before: dict, after: dict) -> tuple[list[str], int, int, list[str]]:
    """A tabela de cada item (a main, o PR e a meta), quantos saíram e entraram na meta, e as linhas dos itens que mudaram."""
    lines = ["| Item | Meta | Na main | Neste PR | |", "|---|---|---:|---:|---|"]
    left = entered = 0
    moved: list[str] = []
    for item in list(after) + [k for k in before if k not in after]:
        b, a = before.get(item), after.get(item)
        goal = (a or b)[1]
        was, now = (b[2] if b else None), (a[2] if a else None)
        if was == "ok" and now == "FORA":
            left += 1
            note = "🔻 saiu da meta"
        elif was == "FORA" and now == "ok":
            entered += 1
            note = "🔺 entrou na meta"
        elif now == "FORA":
            note = "fora (já estava)"
        elif now == "ok":
            note = "dentro"
        else:
            note = "novo" if not b else "saiu da régua" if not a else ""
        lines.append(f"| {item} | {goal} | {b[0] if b else '—'} | {a[0] if a else '—'} | {note} |")
        if (b[0] if b else None) != (a[0] if a else None):
            moved.append(lines[-1])
    return lines, left, entered, moved


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base", default="HEAD^1", help="o antes: na esteira, o primeiro pai do merge do PR (a main); na máquina, origin/main")
    p.add_argument("--lutas", type=int, default=120, help="as lutas de cada par (mais lutas, menos ruído)")
    p.add_argument("--procs", type=int, default=os.cpu_count() or 2)
    p.add_argument("--sempre", action="store_true", help="mede mesmo quando o PR não mexeu no que a régua lê")
    a = p.parse_args()

    base = git("merge-base", a.base, "HEAD").strip()
    changed = [f for f in git("diff", "--name-only", base, "HEAD").splitlines() if WATCHED.match(f)]
    report = ["### ⚖️ Triângulo das builds (arena)", ""]
    if not changed and not a.sempre:
        report.append("_O PR não mexe no código do bichinho nem na régua: o triângulo não muda e não foi medido._")
        return write(report, 0)

    with tempfile.TemporaryDirectory() as tmp:
        before_dir = Path(tmp) / "main"
        git("worktree", "add", "--detach", str(before_dir), base)
        try:
            after, raw = measure(ROOT, a.lutas, a.procs)
            try:
                before, _ = measure(before_dir, a.lutas, a.procs)
            except RuntimeError as e:  # a main sem a régua (ou quebrada): mostra só o depois
                print(e, file=sys.stderr)
                before = {}
        finally:
            git("worktree", "remove", "--force", str(before_dir))

    lines, left, entered, moved = table(before, after)
    outside = sum(v[2] == "FORA" for v in after.values())
    head = (f"**{left} {'item saiu' if left == 1 else 'itens saíram'} da meta** neste PR" if left
            else "Nenhum item saiu da meta neste PR")
    head += f"; {entered} {'entrou' if entered == 1 else 'entraram'}. {outside} de {len(after)} estão fora da meta agora."
    report += [head, "",
               f"_A régua do checklist do motor único (`scripts/bichinho_checklist.py`), {a.lutas} lutas por par, as mesmas "
               "sementes na main e no PR. Não bloqueia o merge: o equilíbrio passa pela aprovação do dono._", "",
               ("Mexeu em: " + ", ".join(f"`{f}`" for f in changed[:12]) + (" e mais" if len(changed) > 12 else "")
                if changed else "Mexeu em: nada do que a régua lê (medido com `--sempre`)."), "",
               *lines, "", "<details><summary>A saída da régua neste PR (com cada elemento)</summary>", "", "```",
               raw.strip(), "```", "", "</details>"]
    # o comentário no PR: só os itens do triângulo cujo número mudou; sem mudança, nada
    comment = ([report[0], "", head, "", *lines[:2], *moved, "",
                f"_{len(moved)} de {len(after)} itens mudaram. A tabela inteira e a saída da régua estão na rodada._"]
               if moved and before else None)
    return write(report, 0, comment)


def write(lines: list[str], code: int, comment: list[str] | None = None) -> int:
    text = "\n".join(lines) + "\n"
    import resumo  # a pasta scripts/ci entra no caminho por ser a do próprio script
    resumo.write(text, "\n".join(comment) + "\n" if comment else None)
    return code


if __name__ == "__main__":
    sys.exit(main())
