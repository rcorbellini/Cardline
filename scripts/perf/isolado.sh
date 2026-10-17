#!/usr/bin/env bash
# Roda um comando do experimento sem atrapalhar a produção, que mora nesta mesma máquina.
#   scripts/perf/isolado.sh uv run python scripts/perf/bench_hnsw_global.py 64
# - recusa começar se a produção tem pipeline na fila ou rodando, ou sincronização de sets;
# - recusa se faltar disco (MIN_DISCO_GB, padrão 15), porque o banco da produção grava no mesmo disco;
# - limita a memória (MEM, padrão 8G): se estourar, morre o experimento, não a produção;
# - CPU no peso mínimo e só PERF_CPUS (padrão 6) threads; congela tudo enquanto a produção trabalha e
#   continua quando ela fica ociosa (as medições de tempo feitas durante um congelamento não valem).
set -euo pipefail
PROD="${CARDLINE_PROD:-$HOME/cardline}"
HERE="$(cd "$(dirname "$0")/../.." && pwd)"
[ "$HERE" != "$PROD" ] || { echo "Use isto só no worktree de experimento." >&2; exit 1; }
[ "$#" -gt 0 ] || { echo "uso: $0 comando [args...]" >&2; exit 2; }

ocupada() {  # 0 se a produção está trabalhando
  python3 - "$PROD/data/cardline.db" <<'PY'
import sqlite3, sys
c = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True, timeout=5)
busy = c.execute("SELECT 1 FROM runs WHERE status IN ('queued','running') LIMIT 1").fetchone() \
    or c.execute("SELECT 1 FROM jobs WHERE status IN ('queued','running') LIMIT 1").fetchone()
sys.exit(0 if busy else 1)
PY
}
livre_gb() { df --output=avail -BG "$HERE" | tail -1 | tr -dc 0-9; }

ocupada && { echo "A produção está processando: tente quando a fila esvaziar." >&2; exit 3; }
[ "$(livre_gb)" -ge "${MIN_DISCO_GB:-15}" ] || { echo "Disco com menos de ${MIN_DISCO_GB:-15} GB livres: não rodo." >&2; exit 4; }

UNIT="perf-$$"
THREADS="${PERF_CPUS:-6}"
systemd-run --user --quiet --collect --wait --pipe --unit="$UNIT" --working-directory="$HERE" \
  -p MemoryMax="${MEM:-8G}" -p MemorySwapMax=0 -p CPUWeight=1 -p Nice=19 \
  -E OMP_NUM_THREADS="$THREADS" -E OPENBLAS_NUM_THREADS="$THREADS" -E MKL_NUM_THREADS="$THREADS" \
  -E CARDLINE_PROD="$PROD" "$@" &
RUN=$!
frozen=0
while kill -0 "$RUN" 2>/dev/null; do
  sleep 3
  if ocupada; then
    [ "$frozen" = 1 ] || { systemctl --user freeze "$UNIT.service" 2>/dev/null && frozen=1 && echo "[isolado] produção ocupada: experimento congelado" >&2; }
  elif [ "$frozen" = 1 ]; then
    systemctl --user thaw "$UNIT.service" 2>/dev/null && frozen=0 && echo "[isolado] produção livre: experimento continua" >&2
  fi
done
wait "$RUN"
