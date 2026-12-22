#!/usr/bin/env bash
# A trava do runner da produção (cardline-deploy): só a esteira "Publicar" da main roda neste PC (pedido do dono,
# 21/12/2026: "esses scripts são perigosos por questão de segurança").
#
# O runner chama este script antes de cada job (ACTIONS_RUNNER_HOOK_JOB_STARTED, em deploy/github-runner.service). Sem a
# trava, qualquer arquivo em .github/workflows/ que peça `runs-on: [self-hosted, cardline-deploy]` roda aqui: um branch
# empurrado por uma sessão, ou um PR de fork aprovado sem ler, executaria código neste PC antes de qualquer revisão. Com
# ela, o job só começa se vier da issue de publicação, pelo arquivo `publicar.yml` da main deste repositório; o resto
# falha aqui, antes do primeiro passo.
#
# Instalar (fora da pasta do runner e do repositório, onde um job não reescreve):
#   install -D -m 0555 deploy/runner-guard.sh ~/.config/cardline/runner-guard.sh
#   cp deploy/github-runner.service ~/.config/systemd/user/ && systemctl --user daemon-reload
#   systemctl --user restart github-runner
# Conferir: `deploy/runner-guard.sh --conferir` simula um pedido certo e um errado.
set -euo pipefail

REPO="rcorbellini/Cardline"
WORKFLOW="$REPO/.github/workflows/publicar.yml@refs/heads/main"

aceita() {  # repositório, evento, arquivo da esteira com a ref, ref
  [ "$1" = "$REPO" ] && [ "$2" = "issues" ] && [ "$3" = "$WORKFLOW" ] && [ "$4" = "refs/heads/main" ]
}

if [ "${1:-}" = "--conferir" ]; then
  aceita "$REPO" issues "$WORKFLOW" refs/heads/main && echo "certo: a Publicar da main passa"
  ! aceita "$REPO" pull_request "$REPO/.github/workflows/x.yml@refs/pull/1/merge" refs/pull/1/merge \
    && echo "certo: um PR é barrado"
  ! aceita "$REPO" issues "$REPO/.github/workflows/publicar.yml@refs/heads/outro" refs/heads/main \
    && echo "certo: a Publicar de outro branch é barrada"
  exit 0
fi

if aceita "${GITHUB_REPOSITORY:-}" "${GITHUB_EVENT_NAME:-}" "${GITHUB_WORKFLOW_REF:-}" "${GITHUB_REF:-}"; then
  echo "Trava do runner: a esteira Publicar da main pode rodar."
  exit 0
fi
echo "::error::Este runner é a máquina da produção e só roda a esteira Publicar da main (deploy/runner-guard.sh)." >&2
echo "Barrado: repositório '${GITHUB_REPOSITORY:-}', evento '${GITHUB_EVENT_NAME:-}', esteira '${GITHUB_WORKFLOW_REF:-}'." >&2
exit 1
