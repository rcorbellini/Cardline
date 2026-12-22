#!/usr/bin/env bash
# Publica um commit na produção, pela rotina da versão isolada (`CLAUDE.local.md` e `docs/operacao.md`):
#   1. extrai o commit em ~/cardline-releases/<commit> (`git archive`, da pasta onde o script roda);
#   2. roda a suíte DENTRO da cópia e confere o contrato das automações (`scripts/openapi_bichinho.py --conferir`);
#   3. espera a fila (`runs` e `jobs`) esvaziar: reiniciar no meio de uma pipeline a deixa interrompida;
#   4. se o SCHEMA_VERSION subiu, faz o backup do banco pela API do SQLite em data/cardline-antes-v<N>.db;
#   5. aponta o drop-in para a cópia, `daemon-reload`, `restart` e confere (serviço ativo, página 200, esquema);
#      se a conferência falhar, volta para a cópia anterior;
#   6. deixa só a cópia ativa e a anterior; as outras vão para legadas/.
#
# Uso: deploy/publicar.sh <commit de 40 dígitos> [--ensaio]
#   --ensaio: faz 1 a 3 numa pasta temporária e mostra o que faria no 4 e no 5, sem tocar na produção.
# Quem chama: a esteira "Publicar" (.github/workflows/publicar.yml), no runner da máquina de produção. Na mão também vale.
# Escreve o resultado em $GITHUB_OUTPUT, se existir (commit, anterior, esquema, backup).
set -euo pipefail

SHA="${1:-}"
ENSAIO="${2:-}"
if ! [[ "$SHA" =~ ^[0-9a-f]{40}$ ]]; then
  echo "Uso: $0 <commit de 40 dígitos> [--ensaio]" >&2
  exit 2
fi
if [ -n "$ENSAIO" ] && [ "$ENSAIO" != "--ensaio" ]; then
  echo "Opção desconhecida: $ENSAIO" >&2
  exit 2
fi

CASA="${CARDLINE_CASA:-$HOME/cardline}"
RELEASES="${CARDLINE_RELEASES:-$HOME/cardline-releases}"
DROPIN="${CARDLINE_DROPIN:-$HOME/.config/systemd/user/cardline.service.d/isolated-release.conf}"
# o aidlepets (deploy/aidlepets.service), se estiver instalado: o mesmo código, trocado junto, depois do cardline
DROPIN_PETS="${AIDLEPETS_DROPIN:-$HOME/.config/systemd/user/aidlepets.service.d/isolated-release.conf}"
PY="$CASA/.venv/bin/python"
DB="$CASA/data/cardline.db"
FILA_ESPERA="${FILA_ESPERA:-3600}"  # quanto esperar a fila esvaziar (s) antes de desistir
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"  # o systemctl --user, fora de uma sessão

saida() {  # uma linha para a esteira (e para quem lê o log)
  echo "$1=$2"
  if [ -n "${GITHUB_OUTPUT:-}" ]; then echo "$1=$2" >> "$GITHUB_OUTPUT"; fi
}
passo() { echo; echo "== $*"; }

ativa_agora() {
  sed -n 's|^Environment=PYTHONPATH=||p' "$DROPIN" | head -n1
}

# a trava do runner (deploy/runner-guard.sh): instalada à mão no PC, fora do repositório. A publicação só avisa quando ela
# falta ou ficou para trás da main, e o aviso sai na issue; quem instala é o dono ou uma sessão local (CLAUDE.md, Segurança)
TRAVA="${CARDLINE_TRAVA:-$HOME/.config/cardline/runner-guard.sh}"
SERVICO="${CARDLINE_RUNNER_SERVICO:-$HOME/.config/systemd/user/github-runner.service}"
if [ ! -x "$TRAVA" ] || ! grep -q "^Environment=ACTIONS_RUNNER_HOOK_JOB_STARTED=" "$SERVICO" 2>/dev/null; then
  echo "AVISO: a trava do runner não está instalada (docs/operacao.md, Publicar pela issue)."
  saida trava faltando
elif ! cmp -s "$TRAVA" "$(dirname "$0")/runner-guard.sh"; then
  echo "AVISO: a trava do runner instalada é diferente da main: instale a nova (docs/operacao.md)."
  saida trava desatualizada
else
  saida trava instalada
fi

ATIVA="$(ativa_agora)"
ANTERIOR_SHA="$(basename "$ATIVA")"
saida commit "$SHA"
saida anterior "$ANTERIOR_SHA"
if [ "$ATIVA" = "$RELEASES/$SHA" ] && [ -z "$ENSAIO" ]; then
  echo "O commit $SHA já é a versão no ar. Nada a fazer."
  saida resultado ja-no-ar
  exit 0
fi

# ---------- 1. a cópia do commit ----------
passo "1. Extrair $SHA"
if [ -n "$ENSAIO" ]; then
  DEST="$(mktemp -d)/$SHA"
  trap 'rm -rf "$(dirname "$DEST")"' EXIT
else
  DEST="$RELEASES/$SHA"
fi
TMP="$DEST.extraindo"
rm -rf "$TMP"
mkdir -p "$TMP"
git archive "$SHA" | tar -x -C "$TMP"
rm -rf "$DEST"
mv "$TMP" "$DEST"
echo "Cópia em $DEST"

# ---------- 2. a suíte e o contrato, dentro da cópia ----------
passo "2. Testes e contrato das automações na cópia"
(
  cd "$DEST"
  # em UTC, como as baterias da esteira (ubuntu-latest): a fotografia dos números guarda datas, e no fuso da máquina
  # (-03) elas saem diferentes e a suíte falha sem nada ter mudado
  TZ=UTC PYTHONPATH="$DEST" PYTHONSAFEPATH=1 "$PY" -m pytest -q -p no:cacheprovider
  PYTHONPATH="$DEST" PYTHONSAFEPATH=1 "$PY" scripts/openapi_bichinho.py --conferir
)

# ---------- 3. a fila vazia ----------
passo "3. Esperar a fila vazia (até ${FILA_ESPERA}s)"
fila() {
  "$PY" - "$DB" <<'PY'
import sqlite3, sys
con = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
runs = con.execute("SELECT id, status FROM runs WHERE status IN ('queued','running')").fetchall()
jobs = con.execute("SELECT id, kind, status FROM jobs WHERE status IN ('queued','running')").fetchall()
if runs or jobs:
    print(f"pipelines: {runs} atualizações: {jobs}")
    sys.exit(1)
PY
}
inicio=$SECONDS
until fila; do
  if [ $((SECONDS - inicio)) -ge "$FILA_ESPERA" ]; then
    echo "A fila não esvaziou em ${FILA_ESPERA}s. Nada foi trocado: publique de novo depois." >&2
    exit 1
  fi
  sleep 30
done
echo "Fila vazia."

# ---------- 4. o backup, se o esquema sobe ----------
passo "4. Esquema"
NOVO="$(sed -n 's/^SCHEMA_VERSION = \([0-9]*\).*/\1/p' "$DEST/cardline/db.py")"
ATUAL="$("$PY" -c "import sqlite3,sys; print(sqlite3.connect(f'file:{sys.argv[1]}?mode=ro', uri=True).execute('PRAGMA user_version').fetchone()[0])" "$DB")"
saida esquema "$ATUAL->$NOVO"
if [ -z "$NOVO" ]; then
  echo "Não achei o SCHEMA_VERSION em cardline/db.py da cópia." >&2
  exit 1
fi
if [ "$NOVO" -gt "$ATUAL" ]; then
  BACKUP="$CASA/data/cardline-antes-v$NOVO.db"
  [ -e "$BACKUP" ] && BACKUP="$CASA/data/cardline-antes-v$NOVO-$(date +%Y%m%d-%H%M%S).db"
  if [ -n "$ENSAIO" ]; then
    echo "[ensaio] o esquema sobe de $ATUAL para $NOVO: faria o backup em $BACKUP"
  else
    "$PY" - "$DB" "$BACKUP" <<'PY'
import sqlite3, sys
src = sqlite3.connect(sys.argv[1]); dst = sqlite3.connect(sys.argv[2])
src.backup(dst); dst.close()
chk = sqlite3.connect(f"file:{sys.argv[2]}?mode=ro", uri=True)
versao, integro = chk.execute("PRAGMA user_version").fetchone()[0], chk.execute("PRAGMA integrity_check").fetchone()[0]
print(f"backup: user_version {versao}, integrity_check {integro}")
sys.exit(0 if integro == "ok" else 1)
PY
    saida backup "$(basename "$BACKUP")"
  fi
elif [ "$NOVO" -lt "$ATUAL" ]; then
  echo "O banco está no esquema $ATUAL e o commit espera $NOVO: código mais velho recusa abrir. Veja 'Restaurar um backup' em docs/operacao.md." >&2
  exit 1
else
  echo "Esquema $ATUAL, sem mudança."
fi

if [ -n "$ENSAIO" ]; then
  passo "5. [ensaio] trocaria o drop-in de $ATIVA para $RELEASES/$SHA, daemon-reload e restart"
  saida resultado ensaio
  exit 0
fi

# ---------- 5. trocar, reiniciar e conferir ----------
passo "5. Trocar a versão e reiniciar"
apontar() {
  sed -i "s|^Environment=PYTHONPATH=.*|Environment=PYTHONPATH=$1|" "$DROPIN"
  if [ -f "$DROPIN_PETS" ]; then sed -i "s|^Environment=PYTHONPATH=.*|Environment=PYTHONPATH=$1|" "$DROPIN_PETS"; fi
  systemctl --user daemon-reload
  systemctl --user restart cardline  # o aidlepets só depois que o cardline migrou o banco (os dois abrem o mesmo)
}
aidlepets() {  # reinicia o aidlepets na versão que o drop-in dele aponta e confere a página dele
  [ -f "$DROPIN_PETS" ] || return 0
  systemctl --user restart aidlepets
  for _ in $(seq 1 30); do
    sleep 2
    systemctl --user is-active --quiet aidlepets || continue
    [ "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8001/)" = "200" ] && return 0
  done
  return 1
}
conferir() {
  for _ in $(seq 1 30); do
    sleep 2
    systemctl --user is-active --quiet cardline || continue
    [ "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/)" = "200" ] || continue
    v="$("$PY" -c "import sqlite3,sys; print(sqlite3.connect(f'file:{sys.argv[1]}?mode=ro', uri=True).execute('PRAGMA user_version').fetchone()[0])" "$DB")"
    [ "$v" = "$1" ] && return 0
  done
  return 1
}
apontar "$DEST"
if conferir "$NOVO"; then
  echo "No ar: $SHA (esquema $NOVO)."
  if ! aidlepets; then
    echo "AVISO: o aidlepets não subiu na versão nova (o cardline está no ar). Veja data/aidlepets.log." >&2
    tail -n 40 "$CASA/data/aidlepets.log" >&2 || true
    saida aidlepets fora-do-ar
  fi
else
  echo "A versão nova não subiu direito (serviço, página ou esquema). Voltando para $ATIVA." >&2
  tail -n 40 "$CASA/data/servidor.log" >&2 || true
  apontar "$ATIVA"
  if conferir "$NOVO" || conferir "$ATUAL"; then
    aidlepets || echo "AVISO: o aidlepets também não voltou. Veja data/aidlepets.log." >&2
    echo "Voltou para $ANTERIOR_SHA." >&2
    saida resultado voltou
  else
    echo "A volta também não subiu: olhe o servidor agora." >&2
    saida resultado fora-do-ar
  fi
  exit 1
fi

# ---------- 6. só a ativa e a anterior ----------
passo "6. Arrumar as cópias"
mkdir -p "$RELEASES/legadas"
for d in "$RELEASES"/*/; do
  nome="$(basename "$d")"
  [[ "$nome" =~ ^[0-9a-f]{7,40}$ ]] || continue  # só as cópias de commit; o resto da pasta não é desta rotina
  if [ "$nome" != "$SHA" ] && [ "$nome" != "$ANTERIOR_SHA" ]; then
    rm -rf "$RELEASES/legadas/$nome"
    mv "$d" "$RELEASES/legadas/$nome"
    echo "legadas/$nome"
  fi
done
saida resultado publicado
