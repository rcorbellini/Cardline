# A GPU: o que acelera, o que muda o resultado e a ordem (análise de 24/10/2026)

Análise feita antes de reiniciar a máquina: o driver da NVIDIA está descasado e a placa não responde, então nada aqui foi
medido na GPU. Os ganhos são estimativas a partir dos tempos medidos na CPU. Os aprendizados de 23 e 24/10 que valem para
este trabalho estão em `aprendizados-cadastro-video.md` ("Velocidade e OCR") e em `decisoes.md` ("Velocidade: o título lido
com menos ampliação"); as medições de 17/10 (a narração, o overlay, o FLANN contra a busca exata), em
`experimento-desempenho.md`.

Depois do reinício (24/10), o driver, o Ollama, o NVDEC e o OCR foram medidos: veja "Medido depois do reinício", logo abaixo.
O NVDEC não vale; o OCR na GPU e as árvores do FLANN guardadas foram publicados (as pilhas de 9,9 a 15,6 min viraram 6,5 a 11,1,
o mesmo resultado campo a campo). A narração fica fora (o dono, 24/10); a foil na GPU não paga.

## Medido depois do reinício (24/10/2026)

- **O driver:** o 580.178.04 carregado, a placa responde (CUDA 13.0, que roda os runtimes do CUDA 12). Os pacotes do 570 (e um
  `nvidia-kernel-common-535`) continuam instalados sem atrapalhar; o dono pode tirá-los com sudo, para o descasamento não voltar.
  Em repouso, a VRAM ocupada é 164 MiB (o gnome-shell nas duas telas).
- **O Ollama na GPU:** o `gemma3:4b` como o cardline chama (o contexto padrão do serviço, 32.768) ocupa 2,8 GB, 100% na GPU,
  110 tokens/s; o `qwen3:8b` como o conector do loreforge chama (`num_ctx` 8192), 6,2 GB, 74 tokens/s. Os dois não cabem
  juntos: o Ollama descarrega um para carregar o outro, sozinho.
- **A convivência, decidida:** o loreforge está parado (o dono, 24/10: foco 100% no cardline), então a placa é do cardline. Ele
  pode descarregar o Ollama (`keep_alive: 0`) antes de uma etapa na GPU. O dispositivo do OCR e do CLIP (classe B) se decide uma
  vez no começo da pipeline e não muda no meio: se cada etapa caísse para a CPU por conta própria, a mesma pipeline sairia
  diferente conforme a placa estivesse ocupada. A volta para a CPU fica para a falha de verdade, registrada no log.
- **O NVDEC: exato, e não vale (não publicado).** O ffmpeg é o estático do BtbN (n8.1.3, de 30/09/2026, em `~/opt/ffmpeg-8.1.3`,
  checksum conferido); a chave é `CARDLINE_HWACCEL=cuda` (`video._decode`), desligada.
  - *A prova* (`scripts/bench/nvdec.py`): nos 11 vídeos da bancada, todas as leituras do código (o vídeo inteiro por taxa em
    720, 1080 e 1620 px, os quadros-chave, a taxa do vídeo, trechos com `-ss`, `read_frame_at`) saem iguais byte a byte com e
    sem o NVDEC no mesmo binário. Só depois de um conserto: o NVDEC devolve o quadro em nv12/p010, e no tamanho nativo (a #107,
    818 px no lado menor) o swscale convertia por outro caminho e arredondava diferente. O filtro agora volta ao formato da
    fonte (`format=yuv420p` ou `yuv420p10le`) logo depois do `fps`; sem o formato conhecido, a leitura nem usa a GPU.
  - *A #91* (464×832): o NVDEC recusa (`cuvidCreateDecoder` com argumento inválido) e o ffmpeg decodifica na CPU, igual.
  - *O tempo* (máquina livre, duas rodadas):

    | Leitura | CPU | NVDEC |
    |---|---|---|
    | #16 (4K HDR), inteira a 1620 px e 10 por segundo | 14,2 s (185 s de CPU) | 15,4 s (171 s de CPU) |
    | #112 (pilha), inteira a 1080 px e 10 por segundo | 5,2 s (58 s de CPU) | 10,4 s (19 s de CPU) |
    | Um quadro por `-ss` (o recorte) | 0,16 s | 0,40 s |

  - *A bancada inteira* (sem `--de`), campo a campo: a #16 idêntica, 318,7 s contra 320,6 s; a #112 idêntica, 20,5 contra
    21,0 min (os recortes de 6,5 para 19,2 s e a foto de 12,8 para 19,9 s: cada leitura curta paga ~0,25 s para abrir a GPU).
  - *Por quê:* no 4K HDR o custo da leitura é o tonemap em float (o zscale), não a decodificação; nas pilhas, as 11 threads da
    CPU decodificam o H.264 mais depressa que o NVDEC devolve os quadros. A estimativa de "metade da CPU" estava errada: a
    decodificação sozinha do vídeo inteiro (8,5 s) era medida sem o filtro.
- **O ffmpeg novo muda o HDR mesmo na CPU (classe B):** o 8.1.3 sai igual ao 7.0.2 de hoje byte a byte nos vídeos SDR, mas
  não nos três 4K HDR (#16, #33, #51): no máximo ±2 num punhado de pixels (arredonda para 100% iguais). Na bancada inteira da #16
  muda o texto lido de um rodapé (Vaporeon), três quadriláteros e o melhor quadro de uma carta, sem nenhuma carta mudar. O
  binário de hoje fica.
- **O OCR na GPU: o mesmo resultado, publicado.** O `onnxruntime-gpu` 1.30.0 (a versão do de CPU), com o CUDA 13 e o cuDNN 9
  pelo pip, no extra `ocr-gpu`; a chave é `CARDLINE_OCR=cuda` (`ocr.DEVICE`).
  - *O desenho:* as faixas e o rodapé usam os mesmos três modelos, então há uma sessão de cada na placa para o processo
    inteiro, dividida pelas threads, com uma inferência por vez (`ocr._Gpu`). Com uma sessão por thread (o primeiro desenho),
    4 threads chegaram a 7,6 GB e estouraram a placa na #88; dividindo, o pico é 2,2 GB. O RapidOCR 1.4.4 abriria o CUDA com a
    busca EXHAUSTIVE do cuDNN, refeita a cada tamanho de imagem: as sessões são do cardline, com a heurística, sem o TF32 e com
    um teto de 3 GB cada. Antes de abrir, a pipeline descarrega os modelos do Ollama.
  - *A volta para a CPU:* sem o onnxruntime-gpu ou sem a placa, a pipeline lê na CPU ("OCR na GPU indisponível"); uma falha
    no meio refaz a leitura na CPU e deixa o resto da pipeline lá ("OCR na GPU falhou"), nunca alternando. O onnxruntime de CPU
    abre uma sessão pedida no CUDA na CPU com só um aviso: a sessão confere o provedor de verdade.
  - *O rodapé* nos 565 recortes de Magic da bancada: o mesmo texto em todos; 883 s em 4 threads na CPU, 126 s na GPU (0,34 a
    0,38 s por carta, contra 1,5 a 1,95). A confiança da leitura muda na 6ª casa decimal: é classe B, mas o texto não mudou.
  - *A bancada* (os 11 casos recomeçados de `events`, o mesmo ponto da `20261024-final`): todos idênticos campo a campo.

    | Caso | Tempo (publicado → OCR na GPU) | O rodapé | O nome pelo título |
    |---|---|---|---|
    | #112 pilha | 15,6 → 9,9 min | 257 → 56 s | |
    | #105 pilha | 19,2 → 14,3 min | 250 → 80 s | 55 → 16 s |
    | #106 pilha | 16,1 → 11,1 min | 220 → 42 s | 53 → 16 s |
    | #108 pilha | 9,7* → 6,7 min | 102 → 18 s | 36 → 12 s |
    | #92 pilha | 8,0* → 6,2 min | 67 → 10 s | 27 → 6 s |
    | #91 mesa | 3,9 → 1,6 min | 122 → 21 s | 35 → 8 s |
    | #16 álbum | 3,3 → 1,7 min | 75 → 13 s | |
    | #107 abertura | 0,8 → 0,3 min | 16 → 3 s | 20 → 5 s |
    | #33, #51 (Lorcana) | 0,3 → 0,3 min | | |

    (*) a referência rodou ao lado de outro teste. A #88 não se compara: a referência dela recomeçou de "as cartas". Os buracos
    também caem pela metade (o título lido neles: a #105 de 88 para 45 s).
  - *O que sobra nas pilhas,* agora: os quadros sem carta (~5 min na #112: o SIFT e o FLANN) e a leitura do vídeo (~4,5 min).
- **As árvores do FLANN guardadas em disco (classe A, publicado).** O perfil da #112 (py-spy em todos os processos, na
  bancada com o OCR na GPU): a análise ~280 s (o SIFT e a busca, já em paralelo), os outros sets ~200 s, os quadros sem carta
  ~120 s, a reconferência das fracas 94 s (84 s montando árvores, em série), o seguimento das iguais 56 s e os buracos 48 s.
  Montar as árvores do FLANN somava 651 s de CPU, a busca 568 s, o RANSAC quase nada; ler os índices do disco é rápido (1,8 s
  o maior, em uint8). Toda montagem de um set inteiro semeia antes (`setRNGSeed(0)`), então as árvores são sempre as mesmas: o
  `matcher.set_matcher` as monta uma vez, guarda em `data/cache/flann` (o nome muda com o índice do set e com o OpenCV) e lê nas
  próximas, ~0,8 s contra ~5 s num set grande. Ler dá os mesmos vizinhos e as mesmas distâncias (conferido em 20 mil buscas e
  nos recortes da #112). Só entra onde a montagem semeia logo antes: a detecção dos sets e a foto, que dependem da ordem do
  gerador, continuam montando. O teste de razão passou a ser feito em arrays (a mesma conta, em float64).
  - *A bancada* (os 11 casos de `events`, contra a do OCR na GPU): idênticos campo a campo nas duas rodadas, a que monta e
    guarda e a que lê.

    | Caso | Antes | Montando (1ª) | Lendo (2ª) |
    |---|---|---|---|
    | #112 pilha | 9,9 min | 6,6 | 6,5 |
    | #106 pilha | 11,1 | 7,7 | 7,6 |
    | #105 pilha | 14,3 | 11,4 | 11,1 |
    | #88 pilha | 10,1 | 9,4 | 7,4 |
    | #92 pilha | 6,2 | 5,0 | 5,0 |
    | #91 mesa | 1,6 | 1,2 | 0,8 |
    | #16 álbum | 1,7 | 1,7 | 1,5 |
    | #108 pilha | 6,7 | 6,3 | 6,7 |

    A reconferência das fracas caiu de 98 para 20 s na #112; os quadros sem carta, 30 a 40%; os buracos, 30 a 45%.
  - *O disco:* a busca em outros sets passa por quase todos os sets, e as árvores de Magic na bancada chegaram a 18 GB (~180
    bytes por descritor). O teto é `matcher.TREES_GB` (30 GB): as usadas há mais tempo saem.
- **A foil na GPU: não vale pela velocidade.** Na #112, o passo inteiro leva 17,6 s (o CLIP, 12,6 s). O problema da foil é o
  reconhecimento (achava 5 das 15 foil na #80): é outro trabalho.
- **A busca exata na GPU (no lugar do FLANN):** pela conta, a força bruta contra um índice de 4 milhões de descritores (a
  análise) custa ~5 TFLOP por quadro: em float32 empata com o FLANN, em float16 seria ~2 vezes mais rápida. O ganho de verdade
  seria o reconhecimento (o FLANN acha o vizinho certo em 22 a 31% das vezes), mas muda o resultado e os limiares: projeto
  à parte. O faiss-gpu do pip é de 2024 e trocaria o módulo do HNSW; o CuPy pede a seleção dos vizinhos escrita à mão.
- **Para baratear a leitura do HDR** (o fichário e as aberturas de Lorcana): o tonemap na GPU (libplacebo) ou um filtro mais
  barato. É B: pede a bancada.

## A máquina em 24/10

- **A placa:** GeForce RTX 3060 Ti LHR (GA104, compute capability 8.6), 8 GB. As duas telas (HDMI) estão ligadas nela, não na
  integrada do 5700G: o desktop também ocupa VRAM.
- **O driver:** o módulo carregado é o 580.173.02; o instalado (DKMS, já compilado para os kernels 7.0.0-34 e 7.0.0-38) é o
  580.178.04, igual às bibliotecas, por isso o `nvidia-smi` diz "Driver/library version mismatch". O reinício carrega o módulo
  novo. Atenção: os pacotes do driver 570 (570.211.01) também estão instalados, ao lado dos do 580.
- **O CUDA do sistema:** o toolkit 12.0 do Ubuntu (`nvcc`, `libcudart12`, `libcublas.so.12`), sem cuDNN. As bibliotecas do
  NVDEC (`libnvcuvid`) e do NVENC (`libnvidia-encode`) estão lá.
- **O ambiente do cardline** (`~/cardline/.venv`, Python 3.12) é todo de CPU: onnxruntime 1.30 (só os provedores CPU e Azure),
  opencv-python-headless 5.0 (com OpenCL, sem CUDA), faiss-cpu 1.15 e torch 2.14+cpu (o `pyproject.toml` puxa o torch do índice
  `pytorch-cpu` de propósito).
- **O ffmpeg** é o estático do imageio-ffmpeg (7.0.2): só tem o `vdpau`; nada de NVDEC (`-hwaccel cuda`, os `*_cuvid`), NVENC nem
  filtros CUDA. O do apt (6.1.1, `sudo apt install ffmpeg`, pede a senha do dono) carrega o `libcuda`; sem sudo, um estático
  com CUDA (BtbN, GPL) numa pasta do usuário. O cardline já aceita outro binário por `CARDLINE_FFMPEG`.
- **O Ollama** está ativo: o cardline o usa para escrever a narração (`gemma3:4b`) e na conferência com IA (desligada); o
  loreforge, para a Mente (`qwen3:8b`, 5,2 GB) e o Árbitro (`llama3.1:8b`, 4,9 GB). Hoje roda na CPU; depois do reinício vai
  para a GPU sozinho e disputa os 8 GB com tudo o que vem abaixo.

## Onde o tempo vai hoje (na CPU, depois da publicação de 24/10)

- **Pilha de Magic** (a #112 na bancada, de "as cópias": 15,6 min). O rodapé leva 257 s: é o maior bloco de OCR, com 4 leituras
  por carta e 1,8 s por carta, porque ficou com a ampliação até 736 px. Depois vêm:
  - os quadros sem carta e as cartas de outros sets: 319 + 54 s (o SIFT nos recortes e o FLANN de cada set);
  - os buracos: 107 s;
  - a reconferência das fracas: 98 s;
  - o nome pelo título: 42 s;
  - o título ao longo: 21 s.

  Antes do scan, a leitura do vídeo (~4,5 min na produção: o SIFT e o FLANN) e a detecção dos sets (3 a 4,6 min).
- **Fichário de Pokémon** (a #16, em 4K HDR):
  - a leitura: 105 s;
  - os recortes em 4K e a foto do exemplar: 72 + 24 s (cada um é um ffmpeg que decodifica o HEVC de 10 bits e faz o tonemap
    em 4K);
  - os bolsos: 51 s;
  - a detecção dos sets: 4,9 min na produção (os lotes do FLANN, porque o Pokémon não tem índice HNSW).

  Medido em 24/10 com a máquina livre: decodificar o vídeo inteiro (25 s) leva 8,5 s com 11 núcleos; com o filtro da análise
  (10 quadros por segundo, tonemap, 1620 px), 15,1 s. Metade do custo de ler o vídeo é a decodificação.
- **Abertura:** a narração (o XTTS na CPU fala 4 vezes mais devagar que o tempo real e leva 25 s para carregar) e o overlay
  (~67 s: o `blend` em numpy, a leitura e o x264).

## O que a GPU pode fazer, uma por uma

Classe A: o mesmo resultado, provado byte a byte ou carta a carta. Classe B: pode mudar o resultado; pede a bancada, sem
nenhuma carta a menos. Os ganhos são estimados.

1. **Decodificar no NVDEC, com o mesmo filtro na CPU** (A). *Medido em 24/10: exato e mais lento; não publicado (acima).*
   A decodificação do H.264 e do HEVC é exata pela norma, então os
   pixels têm de sair iguais, e a prova é comparar byte a byte.
   - *Ganho:* nos vídeos 4K HDR (fichário, aberturas de Lorcana), metade da CPU de cada leitura: a detecção, a análise, cada
     recorte e cada foto. Na #16, ~1 a 1,5 min. Nas pilhas gravadas da tela (H.264 pequeno), quase nada.
   - *Precisa:* um ffmpeg com NVDEC (`CARDLINE_FFMPEG`) e `-hwaccel cuda` antes do `-i` em `video.read_frames` e
     `read_keyframes`, atrás de uma chave.
   - *Cuidado:* a busca por instante (`-ss`) dos recortes tem de cair no mesmo quadro. Escalar e fazer o tonemap na GPU também
     (`scale_cuda`, libplacebo) já muda os pixels: é B.
2. **O OCR na GPU, com o onnxruntime-gpu** (B: as contas em float da GPU não são as da CPU).
   - *Ganho:* o rodapé de 257 s para algo como 30 s por pilha, mais o título e os buracos. E o rodapé ficaria com os 736 px de
     hoje, a ampliação que sem GPU custa caro.
   - *Precisa:* o `onnxruntime-gpu` 1.30 no lugar do `onnxruntime`, com o cuDNN 9 e o runtime CUDA 12 pelo pip
     (`nvidia-cudnn-cu12` e companhia). No provedor CUDA:
     - `use_tf32=0`: a Ampere usa o TF32 por padrão, com menos precisão;
     - `cudnn_conv_algo_search` em HEURISTIC ou DEFAULT: cada faixa tem outro tamanho, e a busca EXHAUSTIVE por tamanho
       custaria caro;
     - um limite de memória por sessão;
     - a volta para a CPU se a GPU faltar.
   - *Cuidado:* um motor por thread, como hoje (o RapidOCR guarda estado na chamada). E o rodapé dos vídeos pequenos é frágil,
     como mostrou a #88 em 24/10: cada foil e cada impressão que mudar, conferida no recorte.
3. **A foil (o CLIP do `foilvision`) na GPU** (B).
   - *Ganho:* o passo "Detectar foil", de 0,4 a 0,7 min para segundos.
   - *Precisa:* o torch com CUDA, num extra novo (o padrão continua de CPU).
   - *Cuidado:* as notas mudam um pouco; conferir as foils sugeridas.
4. **A narração (XTTS e Whisper) na GPU** (fora do reconhecimento).
   - *Ganho:* a narração da abertura, de minutos para segundos.
   - *Precisa:* o mesmo torch com CUDA (a tarefa 4 do `experimento-desempenho.md`).
   - *Cuidado:* a VRAM (o XTTS ocupa ~2 GB) junto com o Ollama.
5. **O overlay com NVENC (e NVDEC)** (fora do reconhecimento).
   - *Ganho:* parte dos ~67 s da abertura (o x264 e a leitura).
   - *Precisa:* um ffmpeg com NVENC.
   - *Cuidado:* o vídeo sai diferente do x264; conferir a olho (`qa.md`).
6. **A busca exata (força bruta) na GPU, no lugar do FLANN** (B, projeto grande).
   - *Ganho:* é o maior bloco que sobra nas pilhas. Os quadros sem carta (319 s na #112), as iguais em sequência, os buracos,
     a reconferência, a conferência dos candidatos da detecção e a leitura do vídeo montam e buscam no FLANN: 2 a 6 s para
     montar o índice de cada set, dezenas de vezes por pipeline. A busca exata não monta árvore nem depende do gerador do
     OpenCV.
   - *Precisa:* o torch com CUDA ou o faiss-gpu, por força bruta e em pedaços (o índice inteiro da The List passa de 8 GB).
   - *Cuidado:* o FLANN de hoje acha o vizinho certo em 22 a 31% das vezes (medido em 17/10). Com o vizinho certo, o teste de
     razão e os limiares mudam de sentido: pede a bancada inteira e talvez reajustar os limiares.
7. **O SIFT na GPU:** não vale. O OpenCV do pip não tem SIFT em CUDA, e outra implementação dá outros pontos: os índices de
   todos os sets teriam de ser refeitos, e tudo revalidado.
8. **O HNSW (a detecção e as cartas de outros sets) na GPU:** não dá. O faiss não tem HNSW na GPU, e outro índice daria outros
   vizinhos.
9. **O Ollama:** passa para a GPU sozinho depois do reinício. A narração escrita (o `gemma3:4b`) e o loreforge ficam mais
   rápidos, mas ele disputa a VRAM com os itens 2 a 6.

## A memória da placa (8 GB) e o Ollama

Não cabe tudo junto:

| Quem | Quanto ocupa |
|---|---|
| Os modelos do Ollama | 2,5 a 5,2 GB, mais o contexto |
| O XTTS | ~2 GB |
| O CLIP | ~0,6 GB |
| Cada sessão do OCR | algumas centenas de MB (4 threads de leitura, cada uma com o motor das faixas e o do rodapé) |
| O desktop nas duas telas | uma parte |

Antes de ligar qualquer coisa do cardline na GPU, decidir com o dono:

- **Quem tem a prioridade, e como o Ollama cede.** As opções: `OLLAMA_MAX_LOADED_MODELS=1`, um `keep_alive` curto, ou
  descarregar o modelo (`keep_alive: 0`) antes de uma pipeline.
- **O cardline nunca pode quebrar por falta de VRAM.** Toda parte na GPU volta para a CPU se a placa faltar, e isso fica no log
  da pipeline.

## Depois do reinício, na ordem

O reinício em si: `systemctl reboot` não pede senha na sessão ativa; o cardline, o túnel da Cloudflare, o Ollama e o Claude
Code remoto ("Corbs automático") voltam sozinhos. O que pede sudo (a senha do dono): tirar o driver 570 e o `apt install`.

Os passos 1, 2 e 4 foram feitos em 24/10 (veja "Medido depois do reinício").

1. **O driver.** O `nvidia-smi` tem de mostrar o 580.178.04 e a placa. Se não mostrar, `dpkg -l | grep nvidia-driver`: o 570 e
   o 580 estão instalados juntos; fica o 580, e o dono remove o 570 (pede sudo).
2. **O Ollama.** `ollama ps`, com um modelo carregado, mostra se ele está na GPU. Decidir a convivência (acima).
3. **Nada muda no cardline sozinho:** o ambiente dele é de CPU. Os experimentos vão num ambiente à parte (por exemplo
   `~/cardline-gpu`, com o próprio `.venv`), nunca no `~/cardline/.venv`: trocar o `onnxruntime` lá muda a produção na hora.
4. **NVDEC (A).**
   1. Instalar um ffmpeg com NVDEC.
   2. Em cada vídeo da bancada, comparar byte a byte os quadros do filtro de hoje, com e sem `-hwaccel cuda`, no vídeo inteiro
      e nas buscas por instante dos recortes. Os vídeos: a #16 (4K HDR), as pilhas gravadas da tela, a #91, a #107, e a #33 e
      a #51 (4K).
   3. Se saírem iguais: chave nova (por exemplo `video_hwaccel = "cuda"`, desligada por padrão), a bancada de tempo, e
      publicar.
5. **O OCR na GPU (B).**
   1. No ambiente à parte, o `onnxruntime-gpu` com as opções acima.
   2. Medir o rodapé e o título por carta.
   3. Comparação offline em todos os recortes da bancada, gravando os textos em disco a cada passada.
   4. Principalmente, a bancada inteira contra a publicada, com cada foil, impressão e idioma que mudar conferido no recorte.
6. **A foil e a narração** com o torch CUDA: um extra novo no `pyproject.toml`, sem tirar o de CPU do padrão.
7. **A busca exata na GPU (B, projeto grande).** Começar pela reconferência dos quadros sem carta e pelas cartas de outros
   sets (os recortes, a busca por set), e medir o recall contra o FLANN antes de pensar na bancada.

## O que vale de hoje para esse trabalho

- **As ferramentas da bancada** (no `~/cardline-bench`, que tem o `data/` e o `prod-runs`): o `bancada.py --um ID --saida DIR
  --de events --origem data/bench/20261024-final` recomeça qualquer um dos 11 casos de "as cópias" (os pontos guardados de
  todos estão lá), o `identico.py` compara campo a campo, o `mudancas.py` recorta o rodapé do que mudou e o `detecta.py`
  compara a detecção dos sets (o NVDEC também muda a leitura dela). As referências do código publicado em 24/10 estão em
  `data/bench/20261024-base` e as do código final em `data/bench/20261024-final`.
- **A bancada é o critério** (`scripts/bench/bancada.py`, 11 casos, com e sem gabarito): nenhuma carta a menos, e o que mudar de
  impressão, idioma ou foil, conferido no recorte. Uma comparação offline perfeita nos recortes não basta. Em 24/10, o OCR sem
  ampliação acertava tudo nos recortes da #112 e perdeu a Fabled Passage da #88 na leitura ao longo do buraco: outros
  quadros, outra entrada.
- **O que precisa sair idêntico:**
  - a homografia (`findHomography` com RANSAC) usa um gerador próprio: o mesmo resultado em qualquer thread;
  - as árvores do FLANN gastam o gerador do OpenCV da thread: a semente vai antes de cada montagem, e onde não há semente (a
    conferência dos candidatos da detecção) a ordem das montagens importa;
  - o SIFT dá os mesmos pontos com qualquer número de threads;
  - o OCR na CPU dá o mesmo texto com as mesmas threads.

  Na GPU, o OCR e o CLIP deixam de ser exatos (classe B); a decodificação do vídeo continua exata (classe A).
- **Os tempos só se comparam nas mesmas condições:** em 24/10, as referências que rodaram ao lado de outro teste saíram
  infladas.
- **As regras do dono:**
  - a bancada começa com a produção parada há 40 min (de madrugada, liberado, sem perder qualidade);
  - o `scripts/perf/isolado.sh` derruba o teste se a produção pegar trabalho;
  - nunca usar dados de contas grátis;
  - publicar com a fila vazia.

## Para retomar (numa sessão nova)

> Projeto CardLine (dev em `~/cardline-dev`, produção em `~/cardline` na main, bancada em `~/cardline-bench`). A máquina foi
> reiniciada para consertar o driver da NVIDIA. Leia `docs/gpu.md` (a análise e a ordem), `docs/aprendizados-cadastro-video.md`
> ("Velocidade e OCR") e `docs/decisoes.md` ("Velocidade: o título lido com menos ampliação", 24/10). Primeiro: confira o
> `nvidia-smi` (580.178.04; o 570 também está instalado), veja o Ollama na GPU (`ollama ps`) e me diga o estado e a proposta
> de convivência na VRAM (8 GB), antes de instalar qualquer coisa. Depois siga a ordem do `docs/gpu.md`: o NVDEC com o mesmo
> filtro (provar byte a byte nos vídeos da bancada), o OCR com o onnxruntime-gpu num ambiente à parte (a bancada inteira,
> nenhuma carta a menos), a foil e a narração com o torch CUDA, e só então a busca exata. Regras: responder em português; a
> bancada com a produção parada há 40 min (de madrugada, liberado), sempre pelo `scripts/perf/isolado.sh`; nunca usar dados
> de contas grátis nem mostrar e-mails ou tokens; commit e push na main; publicar = commit, push e reiniciar o serviço com a
> fila vazia; não podemos perder qualidade.
