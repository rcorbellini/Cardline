# Experimento de desempenho (branch `perf/hnsw`)

Trabalho feito **apartado da produção**, num worktree (`~/cardline-perf`, branch local `perf/hnsw`), para validar a troca do motor de busca de
cartas e outras otimizações sem risco. Se não ficar bom, abandona-se tudo. Se ficar, adota-se por merge.

## Regras de isolamento (valem para qualquer sessão aqui)

- Nunca rodar `systemctl`, `cardline serve` na porta 8000, `deploy/` nem `git push` a partir deste worktree.
  Para servir, use `--port 8770`.
- O banco daqui (`data/cardline.db`) é uma **cópia**. Os links `data/cache/index`, `data/cache/images` e
  `prod-runs` são **só de leitura** da produção: nada aqui constrói índice, baixa set ou grava neles.
  Índices novos (HNSW) ficam em `data/cache/hnsw/` (criar), pastas de saída em `data/` ou no scratchpad.
- Preparar ou atualizar os dados: `scripts/perf/preparar_dados.sh` (refaz a cópia do banco e os links).
- **A máquina é a mesma da produção** (CPU, RAM, disco, GPU): o isolamento acima protege código e dados, não os
  recursos. Por isso, **todo teste pesado roda por `scripts/perf/isolado.sh <comando>`**: recusa se a produção tem
  fila ou se o disco tem menos de 15 GB livres, limita a RAM (8 GB: se estourar, morre o experimento e não a
  produção), usa CPU no peso mínimo com 6 threads e **congela o experimento enquanto uma pipeline real roda**
  (as medições de tempo feitas durante um congelamento não valem). Não dá para limitar I/O de disco.
  O disco (um só) está em 94%: um índice HNSW de Magic ocupa ~6 GB, então apague o que não for mais usado.
  Testes de GPU (narração) vão disputar os 8 GB de VRAM com o Ollama: descarregue o modelo antes e só rode
  com a fila vazia.
- Ambiente próprio: `uv sync` (sem `narracao`: 1 teste de narração falha de propósito aqui,
  `test_sealed_narration_is_an_inventory_with_an_ending`; os outros passam: 274 + 8 pulados).
- Os números e scripts abaixo usam dados reais de contas: só para olhar, nunca em testes nem textos.

## Abandonar ou adotar

- **Abandonar:** `git worktree remove --force ~/cardline-perf && git branch -D perf/hnsw`. A produção não muda.
- **Adotar:** testes e replay passando → `git checkout main && git merge perf/hnsw` → publicar como sempre
  (`docs/operacao.md`; índices HNSW novos precisam ser construídos antes de ligar a chave).
- Cada mudança entra atrás de uma chave no `cardline.toml` (padrão = comportamento de hoje, por exemplo
  `matcher_engine = "flann"`), então o merge não muda nada até a chave virar.

## O que foi medido (17/10/2026, PC de produção: Ryzen 7 5700G, RTX 3060 Ti, 30 GB)

- Tempo por passo (50 pipelines): scan 66%, narração 19%, overlay 10%. PC ocupado ≤ 4% do dia: o problema é a
  latência de cada pipeline.
- Recall do vizinho mais próximo contra a busca exata: **FLANN de hoje 22–31%**; FAISS HNSW 93–96%.
- Detecção de set com os 116 sets de Magic: FLANN em lotes **6,1 s/frame** (+95 s carregando lotes por vídeo);
  HNSW global **0,40 s/frame** (ef=64; build 267 s; pico 7,9 GB; 15 M descritores SQ8).
- Vídeo da #55: mesmo set (HOB), 7 contra 8 frames firmes; uma carta limítrofe (13 pontos) se perdeu.
- Abertura de Lorcana 4K HDR: 72 s = detecção do set 23 s + análise 48 s; decodificar o HEVC 10 bits custa 31 s
  (duas passagens); só quadros-chave: 2,0 s contra 13,3 s. SIFT = 79% do custo por frame (0,41 s a 1080 px).
- Overlay 67 s: `blend` numpy 19 s, leitura 10 s, escrita no x264 9 s, conversões ~8 s, tudo em série.
- Narração: XTTS na CPU RTF ≈ 4, carregar 25 s por job, Whisper 2 s por fala; 45% das falas se repetem entre
  pipelines (cache é por pipeline).
- Os scripts de medição (SIFT, decodificação, overlay, narração, FLANN contra FAISS) usaram vídeos de contas reais e ficaram só
  na branch local `perf/hnsw`; aqui ficam as ferramentas gerais: `scripts/perf/replay.py`, `preparar_dados.sh` e `isolado.sh`.

## Tarefas, na ordem (cada uma = um commit nesta branch, atrás de chave, com teste)

1. **Replay (critério de aceite).** `scripts/perf/replay.py`: para cada pipeline concluída (abertura, cadastro, foto),
   roda a detecção de sets e o scan com o motor antigo e o novo, lendo vídeo e `scan.json` de `prod-runs/`
   (saída fora de `prod-runs`), e compara: **mesmos sets, mesmas cartas, nenhuma carta nova errada**, mais tempo e
   memória. Aceite: zero regressão em cartas/sets; só se aceita perda em caso limítrofe com justificativa.
2. **Quadros-chave na detecção do set** (`scan.detect_sets`, `video.read_frames` com `-skip_frame nokey`) e uma
   única decodificação. Chave: `detect_keyframes`. Ganho esperado: −20 s numa abertura 4K.
3. **HNSW no lugar do FLANN** na detecção de sets e em `photo_sets` (índice leve global, 250 pontos por carta;
   depois confirmação por set com o índice cheio; sem candidato, volta ao varrimento atual). Módulo novo
   `cardline/ann.py` (construir, salvar em `data/cache/hnsw/`, carregar com mmap, buscar), `Matcher` aceita o
   motor. Ganho esperado: Magic 430 s → ~26 s; foto 78–312 s → ~10 s. Lembrete: o índice cabe ~6 GB por jogo e o
   disco está em 94%.
4. **Narração:** cache global de falas por (voz, texto) em `data/cache/falas/`, modelo carregado uma vez; depois
   XTTS e Whisper na GPU (extra `narracao-gpu` com torch CUDA; descarregar o modelo do Ollama antes).
5. **Overlay:** `blend` em numba/ROI e decodificação, composição e codificação em threads; conferir **pixel a pixel**
   com o vídeo de hoje (`docs/qa.md`).
6. **SIFT do scan:** amostragem adaptativa (5 fps, refinando onde a carta aparece pouco). A 10 fps, 0,6% das cartas
   de abertura ficam com menos de 3 amostras se cair para 5 fps fixo, então só a versão adaptativa serve.

Raspberry Pi: com ≤ 4% de uso, não ajudam na latência. O único uso que paga é como workers de SIFT (frames de
~0,5 MB) ou como porta de entrada 24 h. Fica para depois, se ainda fizer sentido.

## Resultado do replay (17/10/2026) e estado das tarefas

Critério: nenhum set que o motor de hoje (FLANN, código atual) acha pode sumir. Comparar com o `scan.json` antigo não
basta: o índice cresceu desde a gravação (o FLANN de hoje também perde o `pkm-30th` da #56, por exemplo), e a #29 tem
set escolhido à mão (`set_hint`), que nenhum motor reconhece.

| Tarefa (chave) | Resultado | Veredito |
|---|---|---|
| 2. Quadros-chave (`detect_keyframes`) | 22 aberturas de Lorcana em 4K: **22 de 22 iguais** à produção; 5,6 s contra ~25 s por detecção | Pronta para adotar |
| Foto em paralelo (`parallel_photo_sets`) | #40, #52, #58, #62, #67 iguais à produção; #59 sem o `pkm-pop4`. ~55 s contra 230–310 s (o mesmo algoritmo, em 8 processos) | Pronta, falta conferir a #59 no serial |
| 3. HNSW, Magic (`matcher_engine = "hnsw"`) | Com o teste de razão por lote (abaixo): #63, #64, #65 voltaram a bater com o FLANN de hoje; #17, #52, #55, #60, #62 sem perda. 42–113 s contra 172–331 s | Quase pronta: **rodar todos os cadastros de Magic de novo** com o código final |
| 3. HNSW, Pokémon | **#57 perde `pkm-sv04.5` e `pkm-xy12`; #66 perde `pkm-lc`; #56 e #68 ainda sem comparação com o FLANN de hoje.** `hnsw_ef` 128 e mais candidatas não resolveram | **Não adotar para Pokémon**: não construir o índice HNSW dele (sem índice, cai no FLANN em lotes) |

O que se aprendeu na 3:
- O atalho por candidatos nas fotos perdia sets fracos de páginas com cartas de vários sets: foi trocado pela busca
  paralela.
- O HNSW com todos os sets junto faz o teste de razão contra mais descritores parecidos e perdia cartas que o FLANN em
  lotes aceitava. Por isso `ann._Search` só considera vizinhos do mesmo lote do melhor (`K=16` buscados, filtrados), que
  reproduz o FLANN em lotes. Funcionou em Magic.
- Em Pokémon resta uma perda que não é de precisão (`ef`) nem de número de candidatas. Hipóteses a testar: o corte de
  250 pontos por carta nos sets antigos, ou reimpressões que mudam o grupo de arte entre lotes.

Recomendação de adoção, por partes, cada uma desligada por padrão e ligada uma de cada vez:
1. `detect_keyframes = true` e `parallel_photo_sets = true` (ganho grande, risco baixo).
2. `matcher_engine = "hnsw"` só com o índice de Magic construído (`cardline hnsw --game magic`; Lorcana não precisa,
   Pokémon fica no FLANN). Antes: repetir o replay dos cadastros de Magic e refazer o índice após cada `cardline sync`.
3. Pendentes (tarefas 4, 5, 6): cache global de falas, `blend` do overlay e SIFT adaptativo.

Medições de memória do HNSW: Magic 5,6 GB e Pokémon 3,0 GB em disco; pico de ~8 GB ao construir.
