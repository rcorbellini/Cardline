#!/usr/bin/env bash
# Prepara os dados do worktree de experimento SEM tocar na produção:
#  - data/cardline.db: uma CÓPIA do banco (API de backup do SQLite; o original é aberto só para leitura);
#  - data/cache/index e data/cache/images: links para os da produção (só para ler; nada aqui constrói ou baixa);
#  - prod-runs: link só para achar os vídeos e os scan.json de lá (não se chama runs/, para uma pipeline daqui
#    nunca escrever na produção).
set -euo pipefail
PROD="${CARDLINE_PROD:-$HOME/cardline}"
HERE="$(cd "$(dirname "$0")/../.." && pwd)"
[ "$HERE" != "$PROD" ] || { echo "Isto é a produção, não o worktree de experimento." >&2; exit 1; }
mkdir -p "$HERE/data/cache"
python3 - "$PROD/data/cardline.db" "$HERE/data/cardline.db" <<'PY'
import sqlite3, sys
src = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
src.backup(sqlite3.connect(sys.argv[2]))
print("banco copiado")
PY
ln -sfn "$PROD/data/cache/index" "$HERE/data/cache/index"
ln -sfn "$PROD/data/cache/images" "$HERE/data/cache/images"
ln -sfn "$PROD/runs" "$HERE/prod-runs"
echo "pronto: $HERE/data (cópia) e links só de leitura para a produção"
