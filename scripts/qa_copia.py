"""Cópia local do cardline de verdade, para conferir a página com volume real (listas longas, Estatísticas, redes).

O servidor de teste (qa_server.py) tem pouco dado, e certos problemas de layout só aparecem com muito: uma legenda
com 25 vídeos, uma tabela de 8 colunas, nomes de set compridos. Esta cópia usa o banco de verdade copiado pela API de
backup do SQLite (o original é aberto só para leitura) e o cache de imagens de verdade (só leitura na prática).

Antes de subir, a cópia é desarmada: as publicações programadas são apagadas, e as pipelines e atualizações da fila
viram "falhou", para nada rodar, publicar nem avisar ninguém. Não há tokens das redes nem a chave do Web Push na
pasta da cópia.

    uv run python scripts/qa_copia.py "$SCRATCH/copia"           # porta 8766, sessão do administrador
    uv run python scripts/qa_copia.py "$SCRATCH/copia" --conta 7  # outra conta

A cópia não tem as pastas das pipelines (runs/) nem as fotos de perfil: o gasto e o resultado das aberturas e os
avatares ficam vazios nela. A sessão fica em <pasta>/token (cookie `cardline_sessao`).

A cópia tem dados pessoais de todas as contas: use só para olhar, nunca para testes nem textos, não tire a pasta do
PC e **apague a pasta no fim** (`rm -rf`), depois de parar o servidor (`kill` do PID em `ss -ltnp | grep 8766`).
"""

from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

import uvicorn

from cardline import auth, db, server
from cardline.config import Settings

REAL = Path(__file__).resolve().parent.parent / "data"


def copy_db(dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{REAL / 'cardline.db'}?mode=ro", uri=True)
    out = sqlite3.connect(dest)
    src.backup(out)
    with out:  # desarmar: nada roda, publica nem avisa
        out.execute("DELETE FROM scheduled_posts")
        out.execute("UPDATE runs SET status = 'failed' WHERE status IN ('queued', 'running', 'held', 'interrupted')")
        out.execute("UPDATE jobs SET status = 'failed' WHERE status IN ('queued', 'running')")
        out.execute("DELETE FROM push_subscriptions")
    out.close()
    src.close()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("root", type=Path, help="pasta da cópia (o banco é copiado de novo a cada vez)")
    p.add_argument("--conta", type=int, default=1, help="id da conta da sessão (1: o administrador)")
    p.add_argument("--port", type=int, default=8766)
    a = p.parse_args()
    root = a.root.resolve()
    copy_db(root / "data" / "cardline.db")
    cache = root / "data" / "cache"
    if not cache.exists():
        cache.symlink_to(REAL / "cache", target_is_directory=True)
    settings = Settings(root=root)
    con = db.connect(settings.db_path)
    (root / "token").write_text(auth.new_session(con, a.conta))
    print(f"cópia do cardline em http://127.0.0.1:{a.port} (sessão em {root / 'token'}); apague a pasta no fim")
    uvicorn.run(server.create_app(settings), host="127.0.0.1", port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
