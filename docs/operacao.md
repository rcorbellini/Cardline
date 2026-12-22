# Operação

Como publicar uma mudança no servidor de verdade e cuidar dele. O servidor é um serviço de usuário do systemd
(`deploy/cardline.service`) atrás de um túnel do Cloudflare (`deploy/cloudflared.service`); a instalação está no
README ("Domínio próprio, sem IP fixo"). O que é específico deste PC (endereços, contas) fica em `CLAUDE.local.md`.

## Publicar uma mudança

1. **Atualize o Changelog.** Antes do commit, edite [cardline/web/bichinho-changelog.json](../cardline/web/bichinho-changelog.json).
   Registre as mudanças que quem usa vai perceber, em frases curtas. Use a data da publicação no formato
   `AAAA-MM-DD`. Se já houver uma entrada para a data, acrescente as mudanças nela. Caso contrário, adicione uma
   entrada no topo. Valide com `uv run python -m json.tool cardline/web/bichinho-changelog.json` e inclua o arquivo no commit.
2. **Testes passando e o código no git:** `uv run -q pytest -q`, depois o commit no branch, o `git push` e o PR. A
   publicação é sempre de um commit que já está na `origin/main` (o merge do PR): confira com
   `git merge-base --is-ancestor <commit> origin/main` antes de preparar a cópia. Branch, commit local e `main` local à
   frente da do GitHub não se publicam (21/12/2026, o dono: o projeto caminha para inner source). Na instalação com
   versão isolada, prepare a cópia do commit conforme `CLAUDE.local.md`.
   **Teste pelo token e revise o contrato das automações.** Toda função nova ou alterada do Bichinho que a página oferece
   ao jogador também precisa estar disponível pelo token do escopo `bichinho`. Use rotas `/api/pet/…` para funções
   novas. Exercite as operações com `Authorization: Bearer`, sem cookie de sessão. Documente as rotas, entradas e
   respostas no OpenAPI servido em `GET /api/pet/openapi`:

   ```bash
   uv run python scripts/openapi_bichinho.py --conferir
   ```

   Mudou alguma rota do bichinho ou do sino, um corpo, uma ação do `/api/pet/act`, um número do boletim ou o jeito de
   jogar? Mesmo com o `--conferir` em dia, leia o texto de `cardline/petopenapi.py` (`INTRO`, `GUIDE`, `ACTIONS`,
   `REPORT_FIELDS`) e corrija o que ficou falso (um limite, um preço, um formato de `arg`). Depois suba a `VERSION`,
   rode `scripts/openapi_bichinho.py` e commite o `docs/openapi-bichinho.json` junto: é pela versão que o programa sabe
   que precisa reler o contrato. Os testes já barram rota sem texto, ação fora do catálogo e o arquivo velho; o texto
   certo, só a revisão garante.
   **Revise o manual do jogador** (Mais → Manual na página, `GET /api/pet/manual` para os programas):

   ```bash
   uv run python scripts/manual_bichinho.py --conferir
   ```

   Ele lista, por seção, os commits nos módulos do bichinho depois da última revisão do manual (o último commit em
   `cardline/petmanual.py`). Leia cada seção apontada: os números vêm das constantes e se acertam sozinhos, mas a regra
   descrita em palavras não (um limite novo, um sistema que mudou de jeito, uma ação nova). Corrija o que ficou falso,
   suba `petmanual.VERSION` (mesmo sem mudar o texto: é o que marca a revisão), rode `scripts/manual_bichinho.py` e
   commite o `docs/manual-bichinho.md` junto. Mecânica nova que um jogador precisa saber ganha texto na seção dela.
3. **Espere a fila esvaziar.** Reiniciar no meio de uma pipeline a deixa "interrompida" (ela continua depois, mas
   perde o passo em andamento):

   ```bash
   uv run python -c "
   import sqlite3
   con = sqlite3.connect('file:data/cardline.db?mode=ro', uri=True)
   print('pipelines:', con.execute(\"SELECT id, status FROM runs WHERE status IN ('queued','running')\").fetchall())
   print('atualizações:', con.execute(\"SELECT id, kind, status FROM jobs WHERE status IN ('queued','running')\").fetchall())"
   ```

   As duas listas precisam estar vazias. Se não estiverem, espere: monitore até esvaziar, sem `sleep` longo.
4. **Mudou o `SCHEMA_VERSION`?** Faça o backup antes de reiniciar, pela API de backup do SQLite (copiar o arquivo
   com o servidor no ar pode pegar o banco pela metade):

   ```bash
   uv run python -c "
   import sqlite3
   src = sqlite3.connect('data/cardline.db'); dst = sqlite3.connect('data/cardline-antes-v16.db')  # a versão nova
   src.backup(dst); dst.close()
   chk = sqlite3.connect('file:data/cardline-antes-v16.db?mode=ro', uri=True)
   print(chk.execute('PRAGMA user_version').fetchone()[0], chk.execute('PRAGMA integrity_check').fetchone()[0])"
   ```

5. **Reinicie e confira:**

   ```bash
   systemctl --user restart cardline && sleep 5 && systemctl --user is-active cardline
   curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8000/
   ```

   A migração roda na subida. Para conferir: `PRAGMA user_version` igual ao novo `SCHEMA_VERSION`.
6. **Confira o que mudou, ao vivo** (abaixo). Abra **Bichinho → Mais → Changelog** e confira a entrada da publicação.
   Se der errado, veja o `data/servidor.log`.

Se o serviço lê a pasta de trabalho, uma mudança só em `app.js`, `app.css` ou `index.html` aparece sem reiniciar.
O HTML é `no-cache` e pede o CSS e o JS por um endereço com a versão do arquivo. Na instalação isolada, reinicie
depois de apontar para a cópia nova do commit. Logos e ícones (`/brand/`, `icon-*.png`) ficam um dia em cache.

## Publicar pela issue

Na instalação isolada, os passos 3 a 5 acima (a cópia do commit, a suíte e o contrato nela, a fila, o backup do esquema
e o reinício) estão em `deploy/publicar.sh`. A esteira "Publicar" (`.github/workflows/publicar.yml`) roda esse script
com o último commit da main quando o rcorbellini abre uma issue com o título começando por `[publicar]` (ou com a
etiqueta `publicar`). Depois ela comenta o resultado na issue e a fecha. O corpo da issue não é lido.

- **Quem pode:** só o rcorbellini. Uma issue de publicação aberta por outra conta falha no primeiro job, que roda numa
  máquina do GitHub, e o runner da produção nem é acionado.
- **O runner:** `~/actions-runner-cardline`, com o label `cardline-deploy`, como serviço de usuário
  (`deploy/github-runner.service`; `systemctl --user status github-runner`). Só essa esteira roda nele, e quem garante
  é a trava `deploy/runner-guard.sh` (pedido do dono, 21/12/2026): antes de cada job, o runner a roda, e ela só deixa
  passar a esteira `publicar.yml` da main, pelo evento da issue. Qualquer outra (um branch de sessão ou um PR de fork com
  `runs-on: self-hosted`) falha antes do primeiro passo. Instale a trava fora da pasta do runner e do repositório
  (`install -D -m 0555 deploy/runner-guard.sh ~/.config/cardline/runner-guard.sh`), copie o serviço de novo e reinicie o
  runner; confira com `deploy/runner-guard.sh --conferir` e uma publicação. Cada publicação confere a trava instalada
  contra a da main e avisa na issue quando ela falta ou ficou para trás. O teste `tests/test_ci_seguranca.py` confere que nenhuma outra esteira pede o runner,
  e a pasta `deploy/` é área do dono no CODEOWNERS (o check "Aprovação do dono" pede a etiqueta).
- **Na mão:** `deploy/publicar.sh <commit> --ensaio` faz a cópia, os testes, a fila e o esquema numa pasta temporária,
  sem trocar nada. Sem `--ensaio`, publica.
- **Se falhar depois da troca,** o script volta para a cópia anterior e a issue diz em que versão a produção ficou.
- **As dependências:** a cópia usa o `.venv` de `~/cardline`. Se o `uv.lock` mudou, rode `uv sync` (com os extras do
  CLAUDE.md) na pasta de trabalho antes de pedir a publicação. A suíte da cópia acusa um pacote faltando.

## O aidlepets: o bichinho no domínio próprio

O bichinho está mudando para o aidlepets.com (o repositório rcorbellini/aidlepets). Enquanto a virada não termina, o
aidlepets é este mesmo código, aberto como o site do bichinho, num segundo serviço no mesmo PC e no mesmo banco: a conta é
uma só nos dois, e o login do Google vale nos dois endereços (cada um entra uma vez).

| Parte | O quê |
|---|---|
| `deploy/aidlepets.service` | `cardline serve --site aidlepets --host 127.0.0.1 --port 8001`, na versão que o drop-in dele aponta (o mesmo `isolated-release.conf` do cardline) |
| `data/config.toml` | `aidlepets_url = "https://aidlepets.com"` (o login volta para lá) e `pets_on_aidlepets = true` (o cardline tira o bichinho da página e deixa os laços dele para o aidlepets) |
| O túnel (`deploy/cloudflared.yml`) | o aidlepets.com vai para a porta 8001; no endereço do cardline, as rotas do bichinho (`/api/pet…`, o chat, as sugestões e o estado dos bots, o `PET_ROUTES` do `server.py`) também vão para a 8001, sem redirecionar: os bots e os tokens continuam iguais |
| Google Cloud | o retorno `https://aidlepets.com/api/auth/google/callback` cadastrado no mesmo cliente web (`data/google/web.json`) e o aidlepets.com nos domínios autorizados da tela de consentimento |

O que roda onde: o aidlepets roda a parte do bichinho da agenda (a Ruptura, a Reunião, a varredura e a arena) e guarda a
memória da luta ao vivo e das sessões de chefão; o cardline roda as pipelines, as publicações e o resto. A publicação
(`deploy/publicar.sh`) troca a versão dos dois juntos: reinicia o cardline, espera o banco migrar e só então reinicia o
aidlepets. Se o aidlepets não subir, o cardline fica no ar e a issue avisa (`aidlepets=fora-do-ar`); o log dele é o
`data/aidlepets.log`.

Para ligar, nesta ordem: o serviço do aidlepets (o comentário de `deploy/aidlepets.service`), as chaves no
`data/config.toml`, a regra do túnel com `cloudflared tunnel route dns <túnel> aidlepets.com` e o reinício do cloudflared,
e por último o reinício do cardline. Para desligar, tire o `pets_on_aidlepets` e a regra de caminho do túnel e reinicie os dois.

## Conferir ao vivo com uma sessão temporária

Para chamar a API como uma conta sem passar pelo Google, crie uma sessão, use e **apague no fim**:

```python
import json, urllib.request
from cardline import auth, db
from cardline.config import load_settings

s = load_settings()
con = db.connect(s.db_path)
token = auth.new_session(con, auth.admin(con, s, create=False).id)
try:
    req = urllib.request.Request("http://127.0.0.1:8000/api/auth/me", headers={"Cookie": f"{auth.COOKIE}={token}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        print(json.load(r)["user"]["handle"])
finally:
    auth.end_session(con, token)
```

- Fale com `127.0.0.1:8000`, não com o domínio: o Cloudflare responde 403 ao user agent do `urllib`. Para o
  domínio, use `curl`.
- Para ver um redirecionamento sem segui-lo, use um `HTTPRedirectHandler` que devolve `None`.
- Não imprima e-mails nem tokens na saída.

## Restaurar um backup

1. Pare o serviço: `systemctl --user stop cardline`.
2. Guarde o banco atual com outro nome, junto com o `cardline.db-wal` e o `cardline.db-shm`, se existirem: eles
   fazem parte do banco.
3. Copie o backup para `data/cardline.db`, sem `-wal` nem `-shm` ao lado.
4. Suba o serviço de novo.

Código mais novo que o backup migra o banco de novo na subida. Código mais velho que o banco recusa abrir ("é de
uma versão mais nova do cardline").

## O dia a dia

- **Logs:**
  - do servidor: `data/servidor.log`;
  - de cada pipeline: `runs/u<conta>/<id>/pipeline.log`, que também aparece na página para o dono;
  - da sincronização de sets: `data/cache/sync.log`, que também fica na linha dela em Pipelines → Atualizações.
- **Fila e estado:** as tabelas `runs` (status `queued`, `running`, `held`, `failed`, `interrupted`, `stale`,
  `done`; a ordem da fila em `queue_pos`) e `jobs`. A página de cada pipeline mostra o erro e oferece "continuar de onde parou".
- **Admin → Fila** mostra a pipeline rodando e as que esperam, de todas as contas: arrastar pelo ⠿ muda a ordem,
  **Tirar** deixa uma interrompida sem rodar e **Parar** mata a que está rodando (o processo e os filhos dele). Nos dois
  casos o dono de outra conta recebe um aviso, e "Continuar" na página da pipeline põe de volta no fim da fila.
- **Catálogo:** Admin → Sets (só o administrador) sincroniza e baixa sets, com fila. Pela linha de comando:
  `uv run cardline sync`, ou `--game magic --sets fra`. Com o servidor no ar, prefira a página: a fila evita
  duas sincronizações ao mesmo tempo.
- **Preços:** cada pipeline busca os do set dela. O botão "Atualizar preços" das Estatísticas atualiza os da coleção.
  O preço da abertura de cada carta nunca muda.
- **Narração:** precisa de `uv sync --extra narracao`, porque um `uv sync` sem o extra apaga as dependências. Na
  primeira vez, rode `cardline voz` (baixa o modelo; pede `COQUI_TOS_AGREED=1`). Roda na CPU e leva ~2 min por
  vídeo.
- **Cadastro de pilha:** `pile_mode`, `pile_more_sets` e `pile_trace` (cardline.toml) ligam o modo pilha, a busca nos outros sets e
  o rastro das cartas iguais em sequência. A busca com o índice completo usa até 6 processos de ~3 GB cada e cresce com o catálogo:
  com ~300 sets de Magic (21/10/2026), o scan da #105 (118 s de vídeo) levou 34 min. O rastro soma uns 4 min num vídeo de ~90 s, e
  os trechos sem carta (`pile_holes`: o título lido e a reconferência) mais 2 a 6 min.
  Vídeo que não é pilha não muda. Set sem cartas no catálogo não é reconhecido: baixe pela página (Admin → Sets) antes.
- **Detecção de foil:** precisa do extra `foil` (`uv sync --extra narracao --extra foil`) e do modelo CLIP no disco
  (`~/.cache/huggingface`, ~600 MB; baixa na primeira vez). Sem eles, o passo é pulado e a mensagem diz o que falta. Leva
  ~30 s numa pipeline de 85 s, na CPU.
- **Rodapé por OCR (Magic):** precisa do extra `ocr` (`uv sync --extra narracao --extra foil --extra ocr`); sem ele, o scan
  segue sem ler o rodapé e nada muda. Lê o set, o número e a estrela da foil de cada carta: ~2 s por carta na CPU (3 leituras,
  2 núcleos; a carta sem nada legível lê até 3 outros quadros), uns 3 min num deck de 100. A carta ilegível segue a impressão
  que o rodapé confirmou nas outras cópias dela. Desliga com `footer_ocr = false`.
- **As árvores do FLANN (desde 24/10/2026):** cada set casado com o índice inteiro dele (os quadros sem carta, os outros sets,
  os buracos, a reconferência) guarda as árvores em `data/cache/flann` e lê nas próximas pipelines, com o mesmo resultado. Até
  30 GB (`matcher.TREES_GB`; as usadas há mais tempo saem). Pode apagar a pasta a qualquer hora: as árvores são montadas de novo.
- **OCR na placa da NVIDIA (desde 24/10/2026, na produção):** o extra `ocr-gpu` no lugar do `ocr` (`uv sync --extra narracao
  --extra foil --extra ocr-gpu`; os dois brigam pelo mesmo módulo e o uv recusa juntos) e `CARDLINE_OCR=cuda` (está no
  `deploy/cardline.service`). O rodapé passa a ~0,4 s por carta, o mesmo texto (bancada de 24/10 em `gpu.md`). Três sessões na
  placa (~2,2 GB), divididas pelas leituras; antes, a pipeline descarrega os modelos do Ollama. O log da pipeline diz "OCR na
  GPU"; se a placa não abrir ou falhar no meio, diz "OCR na GPU indisponível/falhou" e a pipeline segue inteira na CPU.
- **Conferência com IA:** precisa do Ollama rodando com o modelo do `verify_model`.

## Reconhecimento mais rápido (chaves e HNSW)

Quatro chaves no `cardline.toml` (ligadas desde 17/10/2026). Cada pipeline lê a configuração quando começa, então mudar
uma chave vale para a próxima pipeline, sem reiniciar. Para desfazer só neste PC, ponha a chave em `data/config.toml`.

| Chave | Faz | Para voltar ao antigo |
|---|---|---|
| `detect_keyframes` | a detecção do set de um booster lê só os quadros-chave | `false` |
| `parallel_photo_sets` | a busca dos sets de uma foto roda em vários processos | `false` |
| `shared_scan_index` | o scan do vídeo tem um índice só (no processo principal) e os processos só fazem o SIFT; as cartas vistas na detecção ficam com todos os pontos | `false` |
| `matcher_engine` | a detecção dos sets de um cadastro usa o índice HNSW (`data/cache/hnsw/<jogo>.faiss`) | `"flann"` |

- **O HNSW só vale para o jogo com índice** e **em dia**: sem o arquivo, ou com um set novo depois dele, a detecção cai no
  FLANN em lotes (mais lenta, mesmo resultado). O `cardline sync` refaz sozinho o índice que já existe e ficou velho (Magic:
  minutos a mais, que crescem com os sets). O índice abre mapeado do disco: ocupa o cache de arquivos (~11 GB em Magic com
  306 sets), não a memória do processo. Para construir à mão: `cardline hnsw --game magic`.
- **Pokémon não tem índice HNSW de propósito**: no replay ele ainda perdia sets (`pkm-sv04.5`, `pkm-xy12`, `pkm-lc`).
  Não construa o dele sem antes repetir `scripts/perf/replay.py`.
- **O estado guardado do reconhecimento** (`runs/u<conta>/<id>/etapas/`, com `scan_checkpoints = true`): os pontos de
  onde a identificação recomeça sem ler o vídeo. Cada um guarda os quadros casados, com os recortes; a próxima leitura
  inteira apaga os de antes, e excluir a pipeline apaga a pasta. Para ver o espaço:
  `du -ch runs/u*/*/etapas | tail -1`; para liberar, apague as pastas `etapas/` (a pipeline volta a recomeçar do vídeo).
- **Desfazer o HNSW de vez:** `matcher_engine = "flann"` e, se quiser o espaço (10,9 GB em Magic), apague `data/cache/hnsw/`.
- **Ver o que mudou:** `docs/experimento-desempenho.md` tem os números do replay e a ferramenta para repetir
  (`scripts/perf/replay.py`, `preparar_dados.sh`, `isolado.sh`).

## Problemas comuns

| Sintoma | Causa e saída |
|---|---|
| A rede de casa não abre a página | O serviço precisa do `--host 0.0.0.0` (está no `deploy/cardline.service`). Depois de editar a unidade: copie de novo para `~/.config/systemd/user/` e rode `systemctl --user daemon-reload`. |
| "Erro 403: access_denied" no login do Google ou do YouTube | O app do Google Cloud está em teste: a conta precisa estar na lista de usuários de teste, ou o app precisa ser publicado. |
| O vídeo sobe privado no YouTube | É regra da API até o projeto passar na auditoria do YouTube. A publicação programada pela API depende disso também. |
| Pipeline "Interrompida" ou "terminou com código -9", e o serviço reiniciou | Falta de memória: o kernel matou o processo (OOM killer). Confirme com `journalctl -k --since "hoje" \| grep -i "out of memory"`. O administrador recebe no sino o pico de RAM do processo; quem usa vê só o aviso de sempre. A unidade tem `OOMPolicy=continue`, então o servidor continua de pé quando só a pipeline é morta. Antes de retomar, ache o passo que cresceu (foi o `detect_sets` com todos os sets de Magic de uma vez). |
| O Instagram não publica | O Instagram baixa o vídeo do `public_url` (https). Pelo IP da rede de casa, sem https, não dá. O token dura 60 dias e se renova sozinho. |
| Envio grande falha pelo domínio | O Cloudflare grátis recusa mais de 100 MB por requisição. A página manda em partes de 32 MB; um cliente próprio precisa fazer o mesmo (`/api/uploads`). |
| O preço do booster não aparece | O set precisa de grupo no TCGplayer (`sets.tcg_group_id`, que vem da sincronização dos ícones). Sem conexão, vale o último carregado (`data/cache/tcgcsv/`). |
| Teste da fila falha de vez em quando | É corrida entre o processo terminar e o resultado ser gravado. Veja `SyncJob.active` antes de mexer em tempos de espera. |
| A luta do chefão ou da Reunião não acompanha quem chega | A página escuta `GET /api/pet/ao-vivo` (SSE). Pelo túnel, a conexão fica aberta: o servidor manda um comentário a cada 25 s (o Cloudflare corta a conexão parada em 100 s) e fecha em 10 min, e o navegador volta sozinho. Confira com `curl -N` numa sessão temporária: chega `event: luta` na hora. Sem SSE, a página ainda busca a luta no fim de cada rodada. A versão de cada lugar fica na memória do servidor: depois de reiniciar, ela volta do zero e a página só busca de novo. |
