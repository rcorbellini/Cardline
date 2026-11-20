"""A caixa de sugestões do rancho, para quem analisa (docs/bichinho-sugestoes/README.md).

Sem argumentos, lista as ideias lendo o banco só para ler: o número, o status, os votos, o dia e o texto, sem quem
mandou (os dados das outras contas não vão para as análises).

Com `--decidir N --status S --resposta "…"`, grava a decisão pela rota da página (`PATCH /api/ideas/N` no servidor de
127.0.0.1:8000), com uma sessão temporária do administrador, apagada no fim. É a rota que avisa quem mandou: nunca mude
o status direto no banco.

    uv run python scripts/sugestoes.py
    uv run python scripts/sugestoes.py --decidir 1 --status analise --resposta "Estamos medindo…"
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cardline import ideas  # noqa: E402

SERVER = "http://127.0.0.1:8000"


def show(db_path: Path) -> None:
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = con.execute("SELECT i.id, i.status, i.text, i.reply, substr(i.created_at, 1, 10) AS day,"
                       " COALESCE(SUM(v.up = 1), 0) AS up, COALESCE(SUM(v.up = 0), 0) AS down"
                       " FROM ideas i LEFT JOIN idea_votes v ON v.idea_id = i.id GROUP BY i.id ORDER BY i.id").fetchall()
    if not rows:
        print("A caixa está vazia.")
    for r in rows:
        print(f"#{r['id']}  {ideas.STATUS[r['status']]}  👍 {r['up']} 👎 {r['down']}  {r['day']}")
        print(f"    {r['text']}")
        if r["reply"]:
            print(f"    resposta: {r['reply']}")


def decide(idea_id: int, status: str, reply: str) -> None:
    from cardline import auth, db
    from cardline.config import load_settings

    if status not in ideas.STATUS:
        sys.exit(f"Use um destes status: {', '.join(ideas.STATUS)}.")
    if len(" ".join(reply.split())) > ideas.REPLY_MAX:
        sys.exit(f"A resposta passa de {ideas.REPLY_MAX} caracteres: encurte.")
    s = load_settings()
    con = db.connect(s.db_path)
    admin = auth.admin(con, s, create=False)
    if admin is None:
        sys.exit("Este banco não tem a conta do administrador.")
    token = auth.new_session(con, admin.id)
    try:
        req = urllib.request.Request(f"{SERVER}/api/ideas/{idea_id}", method="PATCH",
                                     data=json.dumps({"status": status, "reply": reply}).encode(),
                                     headers={"Cookie": f"{auth.COOKIE}={token}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                box = json.load(r)
        except urllib.error.HTTPError as e:
            sys.exit(f"O servidor respondeu {e.code}: {e.read().decode(errors='replace')}")
        except urllib.error.URLError as e:
            sys.exit(f"O servidor não respondeu em {SERVER} ({e.reason}). Ele está no ar?")
    finally:
        auth.end_session(con, token)
    idea = next((x for x in box["ideas"] if x["id"] == idea_id), None)
    print(f"#{idea_id}: {idea['status_label'] if idea else status}. Quem mandou recebeu o aviso no sino.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--decidir", type=int, metavar="N", help="o número da sugestão")
    ap.add_argument("--status", choices=list(ideas.STATUS), help="o status novo")
    ap.add_argument("--resposta", default="", help=f"a resposta da equipe (até {ideas.REPLY_MAX} caracteres)")
    ap.add_argument("--banco", type=Path, default=ROOT / "data" / "cardline.db", help="o banco, para a lista")
    args = ap.parse_args()
    if args.decidir is None:
        show(args.banco)
        return
    if not args.status:
        sys.exit("Diga o status novo (--status).")
    decide(args.decidir, args.status, args.resposta)


if __name__ == "__main__":
    main()
