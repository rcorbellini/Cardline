"""Roda uma bateria de testes (`tests/baterias.py`) e escreve o resultado dela no resumo do GitHub Actions (um check por bateria).

    uv run python scripts/ci/bateria.py arena
    uv run python scripts/ci/bateria.py cartas -- -x        # o que vem depois do `--` vai para o pytest

Cada passo da esteira (`.github/workflows/testes.yml`) chama uma bateria. O resumo traz o que ela cobre, quantos testes
passaram, falharam e foram pulados, o tempo, a mensagem de cada falha e a lista do que passou. Fora do GitHub, o resumo
sai na tela. A saída é a do pytest: o passo fica vermelho quando algum teste falha.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))

from baterias import BATTERIES  # noqa: E402


def secs(x: float) -> str:
    return f"{x:.1f} s".replace(".", ",") if x < 90 else f"{int(x // 60)} min {int(x % 60):02d} s"


def read(junit: Path) -> tuple[list[dict], float]:
    """Os testes do relatório JUnit: o nome, o arquivo, o tempo, o resultado e a mensagem."""
    if not junit.exists():
        return [], 0.0
    root = ET.parse(junit).getroot()
    suites = [root] if root.tag == "testsuite" else list(root)
    tests = []
    for case in (c for s in suites for c in s.iter("testcase")):
        kind, message = "passou", ""
        for tag, name in (("failure", "falhou"), ("error", "erro"), ("skipped", "pulado")):
            node = case.find(tag)
            if node is not None:
                kind, message = name, (node.get("message") or node.text or "").strip()
                break
        tests.append({"name": case.get("name", ""), "file": case.get("classname", "").replace(".", "/") + ".py",
                      "time": float(case.get("time") or 0), "kind": kind, "message": message})
    return tests, sum(float(s.get("time") or 0) for s in suites)


def summary(key: str, tests: list[dict], took: float, code: int) -> str:
    _key, title, what, _words = next(b for b in BATTERIES if b[0] == key)
    count = {k: sum(t["kind"] == k for t in tests) for k in ("passou", "falhou", "erro", "pulado")}
    bad = count["falhou"] + count["erro"]
    if code not in (0, 5) and not bad:
        head = f"### ❌ {title}: o pytest parou antes de terminar (saída {code})"
    elif bad:
        head = f"### ❌ {title}: {bad} de {len(tests)} falharam"
    elif not tests:
        head = f"### ⚪ {title}: nenhum teste nesta bateria"
    else:
        head = f"### ✅ {title}: {count['passou']} passaram"
    lines = [head, "", f"_{what[0].upper() + what[1:]}._", "",
             "| Passaram | Falharam | Com erro | Pulados | Tempo |", "|---:|---:|---:|---:|---:|",
             f"| {count['passou']} | {count['falhou']} | {count['erro']} | {count['pulado']} | {secs(took)} |", ""]
    if bad:
        lines += ["**O que falhou:**", ""]
        for t in (t for t in tests if t["kind"] in ("falhou", "erro")):
            first = t["message"].splitlines()[0][:300] if t["message"] else "(sem mensagem)"
            lines.append(f"- `{t['file']}::{t['name']}`: {first}")
        lines.append("")
    if count["pulado"]:
        lines += ["<details><summary>Os pulados e o porquê</summary>", ""]
        lines += [f"- `{t['name']}`: {t['message'][:200]}" for t in tests if t["kind"] == "pulado"]
        lines += ["", "</details>", ""]
    if count["passou"]:
        lines += [f"<details><summary>Os {count['passou']} que passaram</summary>", ""]
        for t in sorted((t for t in tests if t["kind"] == "passou"), key=lambda t: (t["file"], t["name"])):
            lines.append(f"- `{t['file'].removeprefix('tests/')}` {t['name']} ({secs(t['time'])})")
        lines += ["", "</details>", ""]
    return "\n".join(lines) + "\n"


def main() -> int:
    args = sys.argv[1:]
    extra = args[args.index("--") + 1:] if "--" in args else []
    args = args[:args.index("--")] if "--" in args else args
    keys = [b[0] for b in BATTERIES]
    if len(args) != 1 or args[0] not in keys:
        print(f"use: bateria.py {{{','.join(keys)}}} [-- opções do pytest]", file=sys.stderr)
        return 2
    key = args[0]
    with tempfile.TemporaryDirectory() as tmp:
        junit = Path(tmp) / "junit.xml"
        code = subprocess.call([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--bateria", key,
                                f"--junitxml={junit}", "-o", "junit_family=xunit1", *extra], cwd=ROOT)
        tests, took = read(junit)
    text = summary(key, tests, took, code)
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a", encoding="utf-8") as f:
            f.write(text)
    else:
        print("\n" + text)
    return 0 if code == 5 else code  # 5: nenhum teste coletado (a bateria vazia não é falha)


if __name__ == "__main__":
    sys.exit(main())
