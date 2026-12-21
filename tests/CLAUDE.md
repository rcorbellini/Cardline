# Testes

`uv run -q pytest -q` roda tudo (~1.200 testes, ~5 min). Rode a suíte inteira antes de cada commit, não só o arquivo
que mudou: as partes se cruzam (planos, perfis, pipelines, overlay).

## Como os testes entram

- **Por padrão, toda requisição entra como o administrador.** O `conftest.py` troca `auth.request_user` e o que foi
  criado sem dono fica com ele.
- **Testes de contas** (entrar, perfis, planos, exclusão, redirecionamento para o `@nome`) marcam o arquivo com
  `pytestmark = pytest.mark.contas` e usam sessões de verdade. Para entrar como uma conta:
  `client.cookies.set(auth.COOKIE, auth.new_session(con, user.id))`.
- Para ter administrador, use `Settings(root=tmp_path, admin_email="dono@teste.dev")` e crie as contas com
  `auth.upsert_user(con, email, nome)`. O endereço sai do primeiro nome (`"Dono Silva"` vira `@dono`).

## Nada de rede

Monkeypatch o que sairia do PC:

| O quê | Como |
|---|---|
| Cotação do dólar | `monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))` e o mesmo em `cardline.server.usd_brl` |
| Pipelines rodando | `monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)`: a pipeline fica na fila |
| TCGplayer (selados) | `monkeypatch.setattr(sealed.lorcast, "fetch", fake)`, que devolve o JSON do tcgcsv (veja `test_sealed.py`) |
| Preços das cartas | `monkeypatch.setattr("cardline.catalog.fetch_cards", lambda con, code, langs=(): [])` |
| Sincronização de sets | o fixture `fake_sync` de `test_sets.py` (um processo curto no lugar do `cardline sync`) |

## Vídeos e imagens de teste

- **Vídeo:** gere com `ffmpeg_exe()` e
  `-f lavfi -i testsrc=size=64x64:rate=10:duration=1 -pix_fmt yuv420p`. Duração diferente gera sha1 diferente, e
  isso importa porque o mesmo vídeo não entra duas vezes. Com som:
  `-f lavfi -i sine=frequency=440:duration=2`.
- **Imagem de carta:** grave um PNG em `index.image_path(settings, set, card_id)`. O Pillow abre pelo conteúdo,
  mesmo com a extensão `.avif` de Lorcana.
- **Pipeline sem rodar os passos:** `pipeline.create_run(...)` e depois `save_scan(pipeline.run_folder(...), scan)`.
  Para executar um passo isolado: `pipeline._prices(pipeline.RunContext(settings, con, run_id))`.
- **Marcar passos como feitos** (para testar o "desatualizado"):
  `UPDATE run_steps SET status = 'done'` e `UPDATE runs SET status = 'done'`.

## Estilo

- O nome do teste descreve o comportamento em inglês, como frase:
  `test_the_next_pipeline_starts_with_the_options_of_the_last_one`.
- Comentários e mensagens em PT-BR, explicando o porquê da conferência
  (`# a liberação para os parceiros vale por vídeo: não fica`).
- Um teste conta uma história (criar, mudar, conferir o efeito) em vez de dez testes de uma linha.
- Overlay: compare sprites e quadros com `numpy`, sem imagem de referência guardada. Para conferir que uma
  refatoração não mudou o vídeo, use a comparação pixel a pixel de `docs/qa.md`.
- **Mudou o esquema do banco?** Escreva o teste de migração: crie à mão a tabela antiga com
  `PRAGMA user_version = N-1`, abra com `db.connect` e confira a coluna nova.
- **Teste que falha de vez em quando** é bug de corrida no código (status antes de o resultado ser gravado), não
  motivo para `sleep` maior. Rode o arquivo várias vezes (`for i in 1 2 3 4; do uv run -q pytest -q tests/; done`)
  antes de dar por resolvido.

## As baterias e a fotografia dos números

- **Cada teste cai em uma bateria** (`tests/baterias.py`), pelo arquivo e pelo nome: a esteira do GitHub roda cada uma num check.
  `--bateria NOME` roda uma; `--bateria todas` mostra quantos caem em cada. Teste novo do bichinho com nome claro
  (`test_the_lair_...`, `test_..._arena_...`) cai sozinho na bateria certa; confira com `--bateria todas` que ele não foi
  para "Bichinho: o resto".
- **A fotografia dos números** (`tests/numeros/`): as constantes do balanceamento e da economia, a ficha do lutador das
  builds da régua e o que cada prêmio paga em pontos fixos (`premios.json`, de `scripts/ci/premios.py`). Prêmio novo, ou
  prêmio que passa a depender de algo novo (a parte do dano, o grau, o recorde), ganha o ponto dele no `premios.py`. A lista
  de cada recurso e de cada evento (`recursos.json` e `eventos.json`, de `scripts/ci/catalogo.py`) e o que cada item faz
  no bichinho e o tempo nas barras (`efeitos.json`, de `scripts/ci/efeitos.py`) também ficam lá: recurso ou evento novo só
  entra com a autorização do dono. Recurso guardado num lugar novo (fora dos catálogos e de `petgear.give`/`take`/`flow`)
  ganha a leitura dele no `catalogo.py`. Não edite os JSON à mão: grave com `uv run python scripts/ci/numeros.py --gravar`. A mudança neles pede
  a aprovação do dono.
