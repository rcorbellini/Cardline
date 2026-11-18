#!/usr/bin/env bash
# Prepara os dados do worktree de experimento SEM tocar na produção:
#  - data/cardline.db: uma CÓPIA do banco (API de backup do SQLite; o original é aberto só para leitura);
#  - data/cache/index, data/cache/images e data/cache/hnsw: links para os da produção (só para ler; nada aqui constrói ou baixa);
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
# o índice HNSW também: sem ele, a detecção e as cartas de outros sets do vídeo caem no FLANN, e a bancada roda diferente da
# produção (a #92 sobrava 3 cartas sem ele e 1 com ele, em 17/11; a memória vai de ~4 para ~14 GB)
[ -d "$PROD/data/cache/hnsw" ] && ln -sfn "$PROD/data/cache/hnsw" "$HERE/data/cache/hnsw"
ln -sfn "$PROD/runs" "$HERE/prod-runs"
echo "pronto: $HERE/data (cópia) e links só de leitura para a produção"
