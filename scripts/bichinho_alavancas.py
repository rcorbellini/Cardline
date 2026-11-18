"""As alavancas do jogo do bichinho: as constantes (os números e as tabelas que se ajustam) e as funções públicas de cada
módulo pet*.py, com o comentário de cada uma e o arquivo:linha. É a busca do "o que já existe" antes de propor uma
mecânica nova (docs/bichinho-mecanicas.md, a escada do reaproveitamento).

    uv run python scripts/bichinho_alavancas.py                       # o resumo: módulos, constantes e funções
    uv run python scripts/bichinho_alavancas.py --busca chefao        # tudo que fala de chefão (sem acento, sem caixa)
    uv run python scripts/bichinho_alavancas.py --busca "energia|guarana" --funcoes
    uv run python scripts/bichinho_alavancas.py --modulo petshop --funcoes

A busca olha o nome, o comentário, a docstring e o começo do valor. Só lê o código: não abre o banco.
"""

from __future__ import annotations

import argparse
import ast
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONST = re.compile(r"[A-Z][A-Z0-9_]+")


def _plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")


def _comment(lines: list[str], node: ast.AST) -> str:
    """O comentário da constante: o do fim da linha ou, sem ele, o bloco de comentários logo acima."""
    first = lines[node.lineno - 1]
    if "#" in first and not first.lstrip().startswith("#"):
        return first.split("#", 1)[1].strip()
    above, i = [], node.lineno - 2
    while i >= 0 and lines[i].lstrip().startswith("#"):
        above.insert(0, lines[i].lstrip()[1:].strip())
        i -= 1
    return " ".join(above)


def scan(path: Path) -> dict:
    src = path.read_text()
    lines, tree = src.splitlines(), ast.parse(src)
    consts, funcs = [], []
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
        for t in targets:
            names = [t] if isinstance(t, ast.Name) else list(t.elts) if isinstance(t, ast.Tuple) else []
            for n in names:
                if isinstance(n, ast.Name) and CONST.fullmatch(n.id):
                    value = " ".join(ast.get_source_segment(src, node.value).split()) if node.value else ""
                    consts.append({"name": n.id, "line": node.lineno, "value": value, "note": _comment(lines, node)})
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
            doc = (ast.get_docstring(node) or "").split("\n\n")[0].replace("\n", " ")
            funcs.append({"name": node.name, "line": node.lineno, "value": "", "note": doc})
    doc = (ast.get_docstring(tree) or "").split("\n")[0]
    return {"path": path.relative_to(ROOT), "lines": len(lines), "doc": doc, "consts": consts, "funcs": funcs}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--busca", help="expressão regular (sem acento e sem caixa) no nome, no comentário e no valor")
    p.add_argument("--modulo", help="só um módulo (pet, petdefense, petshop...)")
    p.add_argument("--funcoes", action="store_true", help="mostra também as funções públicas")
    p.add_argument("--valor", type=int, default=70, help="quantos caracteres do valor mostrar")
    a = p.parse_args()

    mods = [scan(f) for f in sorted((ROOT / "cardline").glob("pet*.py")) if f.stem != "petart"]
    if a.modulo:
        mods = [m for m in mods if m["path"].stem == a.modulo]
    if not a.busca and not a.modulo:
        print(f"{'módulo':12} {'linhas':>6} {'const.':>6} {'funções':>7}  o que é")
        for m in mods:
            print(f"{m['path'].stem:12} {m['lines']:>6} {len(m['consts']):>6} {len(m['funcs']):>7}  {m['doc'][:90]}")
        print(f"{'total':12} {sum(m['lines'] for m in mods):>6} {sum(len(m['consts']) for m in mods):>6} {sum(len(m['funcs']) for m in mods):>7}")
        print("\nUse --busca TERMO para achar o que já existe (o desenho fica no petart.py e no app.js: docs/bichinho-arte.md).")
        return
    rx = re.compile(_plain(a.busca)) if a.busca else None
    hits = 0
    for m in mods:
        rows = m["consts"] + (m["funcs"] if a.funcoes else [])
        rows = [r for r in rows if not rx or rx.search(_plain(f"{r['name']} {r['note']} {r['value'][:200]}"))]
        if not rows:
            continue
        print(f"\n== {m['path']} ({m['doc'][:80]})")
        for r in sorted(rows, key=lambda r: r["line"]):
            value = f" = {r['value'][:a.valor]}{'…' if len(r['value']) > a.valor else ''}" if r["value"] else "()"
            print(f"  {m['path']}:{r['line']}  {r['name']}{value}")
            if r["note"]:
                print(f"      {r['note'][:160]}")
            hits += 1
    print(f"\n{hits} achado(s)")


if __name__ == "__main__":
    main()
