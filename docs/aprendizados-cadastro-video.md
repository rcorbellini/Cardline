# Cadastro em vídeo: o que aprendemos (19 e 20/10/2026)

Registro do que deu certo e do que não deu nas melhorias do cadastro de coleção em vídeo, com o porquê. O ponto de partida foi a
pipeline #91: um vídeo com 31 cartas, três Tormod's Crypt lado a lado, e o scan achava duas (e, depois de um ajuste, 19 ou 32
cartas). As decisões de produto estão em `decisoes.md`; aqui ficam o caminho, os números e os erros de método.

## O que deu certo

| O que | Por que funcionou | Onde |
|---|---|---|
| **Rastrear a carta pela posição na MESA, não no quadro** | Quatro cópias iguais lado a lado são quatro rastros: a identidade é a arte mais o lugar, e a mesma carta que sai do quadro e volta continua o rastro dela. | `track.py` |
| **Medir a posição em larguras de carta** (e não em fração do quadro) | Com zoom, uma medida em fração do quadro muda de escala a cada aproximação e a mesma carta parecia estar em dois lugares (o Counterspell a mais). Dividir pela largura da carta no quadro deixa a medida igual com ou sem zoom. | `track.segment` |
| **Cópia escura que nunca firma, "gêmea" de uma firme** | Carta de capa preta lê fraco (8 a 11 pontos) mesmo parada. Se uma igual firmou ao lado, a fraca é outra cópia: vale quando aparece no mesmo quadro que a firme (uma carta não está em dois lugares) ou a uma largura ou mais de todas as firmes iguais. Foi o que trouxe o terceiro Tormod. | `track.segment` (`twin`) |
| **Não ligar o modo pilha com a câmera passeando** | O detector da pilha estava no limite (0,69 contra o mínimo de 0,70); com a mesa em larguras subiu para 0,74 e a #91 virou "pilha": juntou as cópias iguais e saíram 19 cartas. A câmera andou 6,3 larguras na #91 e 0,05 na #88 (a pilha de verdade), então o corte em 1,0 separa os dois com folga. | `track.travel`, `pile.MAX_PAN` |
| **Idioma pelo título** | O idioma vinha da imagem que mais casou, e a arte é igual nos dois idiomas. Comparar só a faixa do título com a imagem em inglês e a em português resolveu (Cryptic Serpent em inglês marcado como português). Só Magic. | `titlelang.py` |
| **Lista de deck indiferente à impressão e ao idioma** | Para o deck só importa o nome e a quantidade; a coleção continua separando por carta, acabamento e idioma. O servidor já contava certo; faltava o detalhe da carta mostrar as outras impressões e o total pelo nome. | `lists._key`, detalhe da carta |
| **Uma busca de preços por dia** | Sincronizar toda hora gastava rede e tempo à toa e o histórico guarda um ponto por dia. No mesmo dia vale o que já tem (`force` ignora). | `catalog.prices_fresh`, `sealed._fetch(daily=)` |
| **Link da cópia para a pipeline, no momento do vídeo** | Quem confere a carta quer ver o instante em que ela apareceu: `#/pipelines/ID?t=SEGUNDOS`. | `app.js` (`runSeek`) |
| **Pilha: pedaços curtos da mesma carta em impressões diferentes viram um só** | Na #88, o Path to Exile era da NCC, que não estava no scan, e cada quadro casava ora com a MM3, ora com a TSR (grupos de arte diferentes: o hash difere 66 a 73 bits). A reconferência ainda achou a MM3 no meio do pedaço da TSR, nenhum pedaço chegou a 3 quadros e a carta sumiu. Juntar os pedaços colados de mesmo nome, quando um deles é curto, trouxe a carta (6 quadros). Dois pedaços longos continuam duas cartas. | `pile._join_printings` |
| **Pilha: o quadro reconferido conta pelos vizinhos** | A reconferência (e a busca em outros sets) olha 1 quadro a cada 2. Na #88, a Shared Animosity era do MOR, que só entrou pela busca em outros sets, e firmou em 2 quadros (58 e 33 pontos): 0,4 s à vista, mas abaixo do mínimo de 3 quadros. O quadro reconferido passou a valer `RECOVER_EVERY` quadros; dois quadros soltos do índice leve continuam sem valer. | `pile.seen` |
| **Pilha: a carta firme em 2 quadros seguidos** | O mínimo de 3 quadros (0,3 s) protege da carta de passagem, que lê em quadros soltos. O Clifftop Retreat da #88 ficou ~0,3 s à vista, com o polegar em cima, e firmou em 2 quadros seguidos (12 e 11 pontos): a carta parada lê em quadros seguidos. Dois quadros soltos continuam sem valer. | `pile.segment` (`SHORT_RUN_S`) |
| **Pilha: o rastro da carta que sai** | Duas Mountain iguais em sequência eram a mesma arte continuando em cima. Relendo na taxa cheia só os trechos em que a leitura cai, a carta de cima sai do lugar aos poucos e, no quadro seguinte, a mesma arte está de volta no lugar: é a carta de baixo. A mão por cima não tira a carta do lugar, e a carta ajeitada volta aos poucos. Na #88: as 3 Mountain que faltavam, nos instantes certos, e nenhuma carta partida a mais. | `pile.trace_windows`, `pile.jump_back`, `pile.trace_cuts` |
| **Pilha: o título lido no trecho sem carta** | A carta que passa entre duas outras sem firmar (foil com o polegar em cima, a carta tirada rápido) não tem pontos, mas tem o título legível: o OCR lê "Fabled Dassage" e o catálogo acha Fabled Passage (0,92, folga de 0,23). Recortado onde as cartas vizinhas estavam, não no lugar geral da pilha, que anda. | `pile.inspect_holes`, `pile.decide` |
| **Reconferência repetível: a semente do FLANN a cada set** | O FLANN monta árvores aleatórias. Semeado uma vez por processo, cada set dependia dos que o processo montou antes, e o resultado, de quantos processos rodavam (o número sai da memória livre). No replay da #88 com 3 processos, a The Misty Mountains Cold (a certa) virou The Brothers' War: a mesma busca, com os sets em outra ordem, dava 9 pontos na certa ou 17 na errada. Semeado antes de cada set, o resultado não muda com a ordem. | `pile._search` |
| **Modo de gravação escolhido pela pessoa** | Em vez de limiares sem nome, a pessoa corrige quando o algoritmo erra. O Automático continua igual; `pilha`, `mesa` e `fichario` são opções da pipeline. | `options.video_mode` |

Resultado final do replay da #91 com a configuração parecida com a de produção: **31 cartas** (BEB 4, SS 4, Tormod's Crypt 3,
Cryptic Serpent 3, Counterspell 3, Lórien 3, Sleep 3, Hydroblast 2, Deem 2 e uma de cada: Consider, Thought Scour, Spell Pierce,
Tolarian Terror), idiomas: 23 sem idioma e 8 em português. O replay de 19/10 (#57, #64, #65, #66, #88) não piorou com o rastreio; depois da troca para larguras só a #91 foi refeita por completo.

## O que não deu certo (e o motivo)

- **Detector de cartas como passo próprio** (a ideia de achar as cartas antes de reconhecer): o teste não mostrou ganho, e o dono
  descartou. Regra daqui: ideia só entra se um experimento medido mostrar que é melhor.
- **Voltar atrás no ajuste do Counterspell** (a hipótese do dono, depois do 19): a causa não era o ajuste, era a pilha ligando por
  engano. Reverter teria trazido o Counterspell duplicado de volta. A coordenada em larguras ficou e a pilha ganhou o corte pela
  câmera. Só reverteríamos se o scan completo falhasse; passou (31 cartas).
- **Um passo "tipo de vídeo" antes do scan:** não dá sem mudar a lógica. A decisão da pilha usa as cartas já reconhecidas
  (`pile.detect`) e o deslocamento da câmera sai da mesma leitura dos quadros (`track.with_pans`); decidir antes pediria decodificar o
  vídeo de novo e adivinhar sem as cartas. Ficou como opção da pipeline que o scan obedece.
- **O teste "carta fraca perto de uma firme não é cópia"** contradisse a regra nova (duas no mesmo quadro são cópias). Foi reescrito:
  a fraca vista depois, sem nunca dividir o quadro com a firme, continua sendo a mesma carta.
- **O replay do #89/#90** ainda conta o Tormod em português duas vezes (33 em vez de 31). Causa não investigada; a #91 não sofre disso.
- **Impressão exata** (DMR contra M15, CMM contra AKH): a imagem da arte é a mesma, então o índice não distingue. Resolvido em
  21/10 com o OCR do rodapé (`footer.py`), mas só onde o rodapé se lê: na #91 (464 px) ele tem 5 a 6 px e nada muda. Comparar o
  rodapé com a imagem oficial, sem OCR, piorou (a moldura pesa mais que o texto). Onde ele não se lê, a carta segue a
  impressão que o rodapé confirmou nas outras cópias dela no vídeo (mesmo idioma, mesma arte).

- **Duas cópias da mesma arte no mesmo quadro** (a ideia do rastreio da mesa ao pé da letra): a carta que sai está borrada e lê 4 a 6 pontos. O que separa as cópias é o salto de volta da posição, não um segundo contorno.
- **O desvio mediano da posição, sem o salto:** cortava a carta saindo da pilha e a carta ajeitada (a Reprieve da #88).

- **Sugestão de baixa confiança vira lixo na tela:** o título lido com 0,7 de semelhança e a candidata de 5 pontos no índice leve enchiam a carta não identificada de nomes errados. Cada sugestão tem de ter o próprio sinal mínimo.

## Erros de método (para não repetir)

- **Ler o pedido pelo que parece, não pelo que é:** "cripta" era o Tormod's Crypt, e não uma carta com "cripta" no nome. Antes de
  mexer no algoritmo, olhe os quadros do vídeo e conte à mão.
- **Experimento pesado só pelo `scripts/perf/isolado.sh`** no worktree `~/cardline-track`, nunca na árvore de produção (a produção
  tem toda a CPU e a memória). O isolado mata em silêncio por falta de memória (cgroup): saída 1 e log vazio. A causa aparece em
  `journalctl --user` (oom-kill). Funcionou com `MEM=22G` e `workers=3`. O scan completo de ponta a ponta (`exp_e2e.py`) estourou a
  memória até com 22G, duas vezes, e a causa ficou sem explicação; usei a configuração do `exp_tracker.py`. O `_mem_available` do scan
  ignora o cgroup, então não protege nesse ambiente.
- **Dados de experimento antigos mudam de formato:** um pickle da #89 não tinha a chave `firm`; use `d.get('firm', 12)`.
- **Editar por trecho de texto falha com pequenas diferenças:** nos arquivos grandes, aplicar por linha.
- **Regra medida em poucos trechos de um vídeo passa no limite:** a regra do rastro acertou os 8 trechos reais da #88 e mesmo assim deixava passar a carta ajeitada, que volta aos poucos (um teste sintético mostrou; entrou o salto mínimo). Escreva os casos de controle como teste antes de confiar na medição.
- **Replay com outro número de processos não é o mesmo experimento:** a reconferência dependia da ordem dos sets em cada processo. Antes de atribuir uma diferença à mudança, repita a busca com a ordem trocada.
- **Gabarito lido a olho também erra:** a Thought Scour da #91 estava anotada como DKA e é IMA (moldura de 2015, "076/249 C
  IMA • EN"). Três sinais diferentes (bordas do rodapé, recorte inteiro, símbolo) "erravam" essa carta com folga grande, e o
  recorte inteiro chegou a ser descartado por isso. Quando um sinal novo erra com folga grande, olhe a carta inteira antes.
- **A lista que muda com a memória livre:** o mesmo vídeo, com os mesmos sets, deu 60 ou 59 cartas conforme o PC estava
  ocupado (o orçamento de pontos por carta sai da memória livre). Antes de comparar duas versões, fixe a memória do replay
  (`replay_pilha.py --memoria`) ou compare pelo mesmo orçamento.
- **Mudar uma medida (em larguras) muda o comportamento dos limiares vizinhos:** o detector da pilha estava no limite e ninguém
  tinha reparado. Depois de trocar uma coordenada, rode o replay de TODOS os vídeos (pilha, mesa e fichário), não só o que motivou.

## Velocidade e OCR (23 e 24/10/2026)

O dono pediu para otimizar as pipelines "sem perder qualidade". A pilha ficou 23 a 29% mais rápida com a lista igual à
publicada; os números e as decisões estão em `decisoes.md` ("Velocidade: o título lido com menos ampliação"), e o plano da GPU,
em `gpu.md`.

### O que deu certo

| O que | Por que funcionou | Onde |
|---|---|---|
| **O título com ampliação até 480 px** (o RapidOCR ampliava até 736 por padrão) | A detecção do texto numa imagem de ~4500×736 era quase todo o custo da leitura. Com 480, os títulos difíceis saem iguais ou melhores (235 leituras: 10 a mais, 1 a menos, nenhum trocado), e as etapas do título ficaram 3 a 4 vezes mais rápidas | `ocr.DETECTION` |
| **A busca do nome com a poda exata** | As letras em comum (a `quick_ratio` do difflib) são um teto da semelhança: os nomes vão do maior teto para o menor, e o difflib só roda nos que ainda podem entrar entre os dois primeiros. O mesmo resultado, 16 vezes mais rápido | `ocr.name_of` |
| **Os buracos conferidos por set, em processos** | Idêntico porque a homografia tem um gerador próprio e as árvores do FLANN são semeadas por set: montar o índice uma vez para todos os buracos dá os mesmos pontos | `pile.points_by_set` |
| **A detecção dos sets em 8 threads** | O SIFT e a busca não sorteiam pelo gerador do OpenCV; as árvores dos lotes ficam no processo principal, na sequência de sempre. Idêntica nos 9 vídeos | `scan.detect_sets` |
| **Os preços buscados durante o scan** | Buscar não é gravar: o passo dos preços grava o que veio na hora dele, e o banco muda quando mudava | `pipeline.PricesAhead` |
| **A foil pela forma da estrela no rodapé** (24/10) | A estrela que o OCR engole está nítida na imagem: o vão entre o código e o idioma (pelas caixas de cada letra) mede estrela ou ponto. Com o fundo escuro e a confirmação em outro quadro, 18 foil a mais na bancada, nenhum ponto virou foil | `footer.star` |
| **A prova campo a campo, não só pelas cartas** | Comparar todos os campos de cada carta e de cada item para conferir pegou o que a nota não mostra: o texto guardado de um título com um espaço a mais e o fim de uma carta 0,1 s antes | `scripts/bench/identico.py` |

### O que não deu certo (e o motivo)

- **O OCR sem ampliação nenhuma:** 30 vezes mais rápido e perfeito nos recortes da #112, mas perdeu a Fabled Passage foil da
  #88. No reflexo, o título saía "Eabled Dassaze", e a leitura ao longo do buraco precisa de duas leituras aceitas seguidas.
- **O rodapé sem ampliação:** 4,7 vezes mais rápido, com 3 foils e 2 impressões a mais certas, mas perdeu a impressão da
  Swiftfoot Boots (o "271" do rodapé) e 3 foils certas. Nos vídeos pequenos, a estrela da foil sai como "★", "*", "+", "·" ou
  nada, nos dois motores. Uma regra só com o texto (o "+" fraco) consertou a Model of Unity e quebrou a Iron Hills e a The
  Lonely Mountain. O rodapé ficou como era; a saída é olhar a forma da estrela na imagem.
- **A conferência dos candidatos da detecção em processos:** a semente fixa por candidato mudaria as árvores (classe B), e
  vários índices inteiros juntos não cabem na memória (o da The List passa de 8 GB). Ficou em série, com os quadros do
  candidato seguinte lidos à frente.
- **O SIFT em poucas threads de um núcleo:** com 3 threads (a configuração da bancada), a fase dos pontos ficou mais lenta que
  um SIFT só com o OpenCV em todos os núcleos (26,5 contra 16,4 s); com 8, mais rápida (9,4 s). A detecção não segue o
  `workers`.
- **Abrir o índice HNSW de Magic:** custa ~20 s (o `faiss.read_index` lê o grafo inteiro, mesmo mapeado), e a pilha abre duas
  vezes. Ficou para depois.

### A foil pela estrela do rodapé (24/10)

- **O gabarito da foil:** os gabaritos da bancada não têm a foil (só o nome, a impressão e o idioma). A foil final dos
  `scan.json` da produção, revisada pelo dono, serve, mas é incompleta: o dono confirma as sugestões e não revisa carta por
  carta. Na conta, 11 "comuns" tinham a estrela nítida no recorte: eram foil que ninguém marcou. Conferir no recorte antes de
  chamar algo de falso positivo.
- **O `footer` do `scan.json` só guarda o texto lido quando o rodapé troca a impressão.** Para medir a foil do rodapé, releia o
  rodapé de cada recorte (`footer.read`); o campo gravado deixa ~90% das cartas "sem leitura".
- **O CLIP sozinho não marca foil:** nas 534 cartas revisadas (55 foil), AUC 0,71 e 59% de precisão no limiar de 0,025 (as notas
  mais altas sem ser foil: Command Tower, Sol Ring). Serve como sugestão (pega 15 das 17 foil que o rodapé não viu).
- **O OCR engole a estrela ou a separa:** "HOBEN" com a estrela nítida no recorte; ou "HOB", "★", "EN" em palavras
  diferentes; ou "3★". As caixas de cada letra (`return_word_box=True` no RapidOCR) dão o vão entre o código e o idioma; junte
  as letras da linha de todas as palavras (`footer._letter_lines`).
- **A forma no vão separa bem estrela e ponto** (na altura da linha: estrela 0,47 a 0,62 de largura, ponto 0,24 a 0,34), mas
  erra em dois casos: o ponto borrado num quadro só (o "LTC • EN" da #88) e o ponto sobre a arte clara da carta sem borda (a
  Red Hulk da #108: o ponto gruda no fundo, em todos os quadros). Daí as travas: o fundo da linha escuro, e a estrela vista
  confirmada em outro quadro sem nenhum ponto.
- **O recorte que a pipeline lê não é o recorte final:** o rodapé lê o recorte na resolução do vídeo (`_hd_stage`), e a foto do
  exemplar (`_view_stage`) depois troca o arquivo por outro quadro. A avaliação offline nos recortes finais não viu o erro do
  LTC; só a bancada (e os votos de cada quadro gravados durante ela) mostrou.
- **A fonte do teste não é a do Magic:** o "★" e o "•" da DejaVu são bem maiores que os do rodapé. No teste sintético, o
  símbolo é desenhado à mão no tamanho medido, e a imagem levemente borrada (como o vídeo).
- **Para conferir a olho, amplie a região do código:** os recortes do `mudancas.py` mostram o rodapé inteiro, pequeno demais
  para distinguir estrela de ponto. Corte o canto do código e amplie; ou tire quadros do vídeo na resolução original ao longo da
  janela da carta (`video.read_frame_at` + `warpPerspective` pelo `best_quad`).

### Erros de método (para não repetir)

- **A comparação longa em segundo plano morreu no limite de tempo da tarefa,** na conta final, e os textos lidos não estavam em
  disco. Grave o resultado intermediário de toda comparação longa.
- **A comparação offline nos recortes não viu a perda que a bancada viu:** a perda estava em outra entrada (os quadros ao longo
  do buraco). O critério é a bancada inteira.
- **Uma regra feita para um caso parecia certa e quebrou outros** (o "+" fraco). Confira no recorte cada decisão que muda, em
  todos os casos, antes de manter.
- **Tempos de rodadas feitas ao lado de outro teste não se comparam:** as referências da #88, da #92 e da #108 saíram
  infladas.
- **O roteiro do bash que já está rodando é lido do arquivo antigo:** trocá-lo com `sed -i` (que cria outro arquivo) não muda o
  processo. Mate pelo grupo do processo certo (`ps -o pgid`) e relance. A busca pelo nome também pega o shell que lançou o
  roteiro.
- **O NVDEC parecia ganhar metade da leitura, e perdeu (24/10):** a estimativa comparava a decodificação sozinha com a
  leitura com filtro. No 4K HDR quem pesa é o tonemap; nas pilhas, a CPU decodifica mais depressa. Meça a etapa inteira, como
  o código a chama, antes de estimar o ganho de trocar uma parte dela.
- **A bancada inteira morre no limite de memória padrão do `isolado.sh` (8 GB):** o OOM killer derruba em 20 s, e o log só
  mostra o ffmpeg com o cano quebrado. Rode com `MEM=24G` (a memória que a bancada assume).
- **Uma referência recomeçada (`--de`) não serve para comparar uma rodada inteira:** a #112 inteira saiu diferente da
  `20261024-final` em quadriláteros e instantes, e idêntica a outra rodada inteira. Compare inteira com inteira.
- **Uma sessão do OCR por thread estoura a placa:** com 4 threads (cada uma com os três modelos), 7,6 GB e a #88 caiu sem
  memória; o onnxruntime não devolve a memória da arena. Uma sessão por modelo, dividida, fica em 2,2 GB e no mesmo tempo.
- **O onnxruntime de CPU aceita o provedor CUDA em silêncio:** abre na CPU com um aviso. Confira `get_providers()` da sessão
  antes de dizer no log que está na GPU.
- **Perfil antes de otimizar:** a conta pelos tempos das etapas enganava (o rótulo da etapa só muda no próximo aviso de
  progresso, e "Lendo os quadros sem carta" incluía a busca nos processos). O py-spy com `--subprocesses --idle` deu o tempo de
  cada coisa em cada processo, e o maior custo repetido era montar as árvores do FLANN, não a busca.
- **`comando | tail` engole a falha:** o commit saiu com 2 testes falhando porque o `pytest ... | tail -1 && git commit` olha o
  código do `tail`. Leia o resultado antes de commitar (ou `set -o pipefail`).
- **O teste da quebra tem de mudar o resultado:** o primeiro teste do veto do ponto tinha um quadro extra só (com o ponto), e a
  regra quebrada também não marcava foil: passou com a quebra. Monte o caso em que a regra certa e a quebrada divergem (aqui, um
  quadro com a estrela e outro com o ponto) e confira que a quebra derruba o teste.
- **Leitor novo no `footer.apply` precisa ser trocado nos testes que trocam o `_ocr`:** `test_footer.py` (fixture automática) e
  `test_titlename.py`. Procure `footer, "_ocr"` nos testes.
- **Suposição sobre uma biblioteca, confira antes:** o FLANN do OpenCV devolve a distância L2 (não ao quadrado), ao contrário do
  que eu supunha; o `argpartition` do CuPy vira uma ordenação inteira (estoura a memória com 4.700 × 64 mil); o faiss-gpu do pip
  é de 2024 e trocaria o módulo `faiss` do HNSW.
- **Duas rodadas da bancada no mesmo minuto dividem a pasta** (`data/bench/AAAAMMDD-HHMM`): a segunda escreve por cima. Dê a
  pasta com `--um ID --saida DIR`.
- **As linhas "Broken pipe" do ffmpeg no log da bancada são normais:** a leitura para antes do fim do vídeo e o ffmpeg é
  encerrado.
- **Os casos sem gabarito (#108, #112) não rodam pela lista da bancada:** `bancada.py 112` sai com a tabela vazia; use
  `--um 112 --saida DIR`.

## O deck de Pokémon com as energias (#125, 25 e 26/10/2026)

O deck deluxe do Miraidon (61 cartas, 14 energias básicas) saiu com 54 certas, 6 inventadas e o valor inflado. Depois: 59
certas, nenhuma inventada, 59 impressões certas; os outros 9 casos da bancada idênticos carta a carta.

### O que deu certo

- **O nome da energia dourada é o da comum:** o TCGdex chama as energias de arte especial de "Basic Lightning Energy", e o rodapé
  e as cópias as tratavam como outra carta. `tcgdex.basic_energy_name` dá "Lightning Energy"/"Energia de Raios" (os ids e os
  preços ficam).
- **As energias pela cor:** o índice compara em cinza, e todas as energias básicas são o mesmo redemoinho (um grupo de arte
  só). Três energias seguidas de tipos diferentes viravam uma carta, e um quadro trocava o tipo. Nos grupos de arte com mais de
  um nome (`scan._by_color`), vale o nome cuja imagem oficial tem a cor (a mediana de a*/b* do Lab no miolo) mais perto da do
  quadro, e os grupos se separam por nome.
- **Pontos só numa faixa da carta não confirmam buraco:** a Cheren casava com a Professor's Research só pela barra de Apoiador
  (25 pontos em y≈0,92). `pile.spread`: os pontos têm de cobrir pelo menos 20% da altura da carta de referência.
- **A parecida da vizinha não é carta:** o Air Balloon aparecia como segunda opção nos quadros da Future Booster Energy Capsule
  e virava uma carta curta ao lado dela, ou o buraco o pegava. Uma corrida curta cuja arte está entre os candidatos da corrida
  longa vizinha em 3 quadros ou mais sai (`pile._drop_look_alikes`), e o buraco não aceita a parecida das vizinhas.
- **No Pokémon, o rodapé que não confirma a impressão escolhida nem aponta outra** ("SVET 005", ou só o "004": o número de mais
  de uma impressão, sem o set) deixa a carta seguir as cópias confirmadas, como a de rodapé ilegível.
- **O ano do copyright do Pokémon não é número de carta:** "©2023 Pokémon" lido "O2oZJPekeoe"/"C202J Pekemoo" dava o 020 e
  pôs uma Energia de Raios na SVE 020; com duas impressões "confirmadas", as cópias ilegíveis não seguiam nenhuma (uma ficou
  na MEE 004). `footer._clean` tira o ano antes de "Pok".
- **O índice recarregado desfazia a separação por nome (26/10):** a Energia de Raios limpa dos 22 s da #125 casava (23 a 50
  pontos), mas sumia. A etapa que procura outros sets (`_pile_discover`) recarrega `s.ref`, e os grupos de arte voltavam
  misturados: Psíquica → Raios → Psíquica virava uma Psíquica com uma pausa curta. Agora `_by_color` refaz a separação sempre
  que o índice muda (`Scan.split_ref`) e também passa pelos quadros achados no `_pile_recover` e no `_pile_discover`. #125: 60
  de 61; os outros 8 casos idênticos carta a carta (os 4 com grupos de mais de um nome — #88, #91, #105, #106 — rodados com o
  código publicado a partir da mesma etapa `events`; os outros 4 não têm esses grupos).

### Erros de método (para não repetir)

- **O `mudancas.py` emparelha as cartas pela posição:** com uma carta a mais ou a menos, todas as seguintes aparecem
  "trocadas". Num caso em que a contagem mudou, compare as listas finais (nome, set, número) em vez do relatório.
- **O roteiro no scratchpad importa o código da produção:** a pasta do próprio roteiro vem antes no caminho. Rode com
  `PYTHONPATH=<worktree>`, e o `python -m` com a pasta atual no worktree.
- **A sincronia rodada de um worktree grava no banco da produção os nomes novos:** a sincronia da produção com o código antigo
  desfaz (as 8 energias douradas voltam a "Basic X Energy") até publicar.

## Os acabamentos pelo catálogo (26/10/2026)

- **O dado já estava no banco, sem uso:** o `raw` do Scryfall tem os acabamentos de cada impressão, e o do TCGdex, as variantes.
  Antes de pedir uma lista nova a alguém, olhar o que a fonte já trouxe.
- **No Pokémon, holo não é foil:** no cardline o "foil" do Pokémon é o reverse holo, e a holo de nascença (o Blastoise ex) não
  tem reverse. A detecção de foil via o brilho dela como foil; agora não sugere.
- **A impressão só foil sem foil no rodapé denuncia a impressão errada:** nos cadastros do dono, 8 das 12 cartas de Magic em
  impressões só foil não eram foil, todas promos escolhidas no lugar da comum.

## O fichário: as cópias por bolso (#126, 26/10/2026)

O fichário de Lorcana da #126 (27 páginas 3×3, 213 cartas, gabarito por bolso montado dos quadros, `bench/gabaritos/126.json`)
saía com 164 certas, 8 a mais e 10 para conferir. Depois: 175 certas, nenhuma a mais, 4 para conferir (as 2 com a sugestão
certa ficaram).

### O que deu certo

- **Várias cópias da mesma carta no quadro (`Matcher.match(repeats=...)`, só no fichário):** a homografia acha uma cópia por
  carta; a seguinte sai dos votos que a anterior não explicou, num lugar que não cobre o dela. A Pepa Madrigal da esquerda (20
  pontos), as duas Anna, as duas Mama Odie, os dois Gantu, as duas Vanellope, três das cinco Moana Self-Taught Sailor. Custo:
  milissegundos por carta (o RANSAC de novo sobre o resto dos votos).
- **A cópia é o bolso da página, não a carta (`scan._by_pocket`):** as aparições se ligam pelo lugar (a menos de meia carta do
  quadro anterior), pela página (`album.page_views`) e pelo nome. A reimpressão do set 9 e a versão encantada caem no mesmo
  bolso e são a mesma cópia (a Rafiki, a Jafar, a One Last Hope 3×, o I Find 'Em, a Tuk Tuk, a Look at This Family, a The
  Wall saíam dobradas); a impressão da cópia é a que somou mais pontos nela.
- **A mesma carta noutro bolso logo depois é outra cópia:** a Elsa Storm Chaser da página 5 e a da página 7 (2 s depois, a
  página 6 quase vazia no meio) eram uma só.
- **A página que mostra uma carta só não vira trecho de página:** a carta firme de outro nome no bolso diz que a página virou (a
  Moana Born Leader engolia a Moana Self-Taught Sailor do mesmo lugar da página seguinte). O casamento fraco de outra carta é
  ruído do bolso só enquanto a carta dele firmou há até meio segundo; depois, é a carta nova que não firma, e vai para
  conferir (a The Islands I Pulled from the Sea).
- **A cópia curta ao lado de outra da mesma arte é cópia:** firme em 3 quadros, no mesmo quadro que as outras duas Moana; o
  relance da virada continua sem virar segunda cópia.

### Erros de método (para não repetir)

- **Juntar qualquer carta no bolso é largo demais:** a primeira versão (só o lugar e a página) deu 171 e perdeu as Moana; o
  grupo de arte é estreito demais (as impressões da One Last Hope caem em grupos diferentes). O nome é a fronteira certa.
- **Rodar de `--de events` sobre a etapa guardada mede a segmentação em 3,6 min** em vez dos 10 da #126 inteira; cada ajuste do
  `_by_pocket` foi medido assim, e só a versão final foi para a bancada inteira.
- **O áudio não ajuda a achar a troca de carta (#125):** custa 0,06 s, mas há ~3,5 picos por troca e 60 a 90 com a carta
  parada; nenhuma medida do som (AUC 0,35 a 0,63) separa o da troca.

### O que sobra no fichário

- O reflexo do plástico apaga a carta (a segunda Ariel, o Magic Broom, a Pooh Pirate Ship, o Wreck-It Ralph Admiral
  Underpants, a segunda Sisu): a carta não casa em quadro nenhum.
- Os locais guardados deitados (Ursula's Lair, Seven Dwarfs' Mine, Sugar Rush Speedway Starting Line, RLS Legacy, Pride Lands
  Jungle Oasis).
- A página com uma carta só (Let the Storm Rage On) e as cartas que não casam (Elsa The Fifth Spirit, Mad Hatter, Mystical Rose,
  The Lamp, as ações vermelhas).
- As duas Moana da coluna da esquerda da página 23 (cortadas pela câmera).

## O fichário virtual: a página e o bolso de cada cópia (#126, 26/10/2026)

Cada carta e cada item para conferir do fichário saem com a página (na ordem do vídeo) e o bolso ([fileira, coluna]), e a
página da pipeline mostra as páginas como o vídeo leu, um bolso por exemplar (`album.places`). Medido contra o gabarito da #126
(que tem a página e o bolso de cada carta): das 174 cartas certas pareadas, 174 na página certa e 172 no bolso certo.

### O que deu certo

- **A grade de cada quadro, alinhada pelas cartas em comum:** a câmera anda pela página e cada quadro mostra parte dela. A grade
  do quadro (`lattice`, a mesma dos bolsos vazios) põe as cartas firmes em casas relativas, e cada quadro novo se encaixa na
  página pela casa que as cartas já postas mais repetem.
- **A coluna ou a fileira da borda sem carta vista fica do lado em que a página cabe no quadro:** contar do canto das cartas
  vistas errava a coluna inteira quando a da esquerda não firmou (a página 7 e a 10 da #126: 11 cartas). A página é posta onde
  mais bolsos dela caem dentro dos quadros: o bolso de fora da página cai fora do quadro. De 142 para 165.
- **Duas iguais lado a lado são duas cartas firmes para a página (`page_views`):** a página das Moana Self-Taught Sailor contava
  como uma carta só e não virava página. Muda o `_by_pocket` (a página de cada aparição) só no fichário; a bancada da #126 diz.
- **O quadro com duas cartas firmes também põe cartas, se uma já está posta,** e os quadros da beira do trecho (a carta firme um
  pouco antes ou depois dele) também, se têm carta já posta: as 7 sem bolso (Merlin, Friends on the Other Side, Mulan, Raya...).

### O que sobra

- As duas Moana da coluna da esquerda da página 23 (cortadas pela câmera) saem na página certa e no bolso errado. Na bancada da
  #126 (de `events`), as mesmas 175 cartas; só uma Moana da página 23 mudou de instante (a página agora conta).
- O item para conferir pela carta fraca agora leva o quadro e o contorno dela (`best_t`, `best_quad`) para ter o bolso; o que
  não tem contorno (a falta pela contagem) fica só com a página.
- Guardar a página e o bolso na coleção (o fichário virtual da coleção, não só da pipeline) fica para depois: hoje o lugar vive
  no scan.json, e a coleção chega nele pelo `run_id` e o `scan_uid`.

## Os buracos do fichário de Lorcana e o lado da página (#126, 28/10/2026)

O dono viu na #126 bolsos "vazios" que tinham carta, e suspeitou do reflexo. Olhando o vídeo: dos 38 que faltavam (175 de
213), a maior parte era carta de verdade. **De 175 para 204 de 213, nenhuma a mais** (bancada de `assemble`, 8,1 min contra 4,1).

### O que o vídeo mostrou

- **O passo que olha os bolsos de perto nunca rodou no Lorcana:** `album.TITLE_BANDS` só tinha Magic e Pokémon. O título do
  Lorcana fica no meio da carta, embaixo da arte (`0,50–0,64`); lido ali, o OCR achou THE LAMP, GO THE DISTANCE, MAGIC BROOM,
  MEDALLION WEIGHTS, A PIRATE'S LIFE, e a comparação com a imagem oficial confirmou com 64 a 106 pontos (o mínimo é 25).
- **O reflexo apagava a coluna inteira:** na página 10, a Ariel e o Magic Broom; na 7, a The Lamp e o Mickey. Os bolsos só eram
  procurados dentro do retângulo das cartas firmes. Com o tamanho da página (3 × 3, `layout_of`), os da borda que cabem na página
  entram (`holes(quads, layout)`).
- **As segundas cópias ao lado** (as cinco Moana, os dois Scar, as duas Sisu) não entravam porque o nome já era conhecido. Agora
  cada bolso tem a casa dele na grade da página (`page_grid`, a mesma do fichário virtual): o bolso em que alguma carta firmou
  em qualquer quadro da página não é buraco, e a carta num bolso vazio é outra cópia.
- **O sorteio de 3 em 3 quadros perdia o bolso rente à borda** (a The Lamp só cabia inteira em dois quadros). Com a casa, cada
  bolso é olhado nos 4 quadros em que aparece mais inteiro (`POCKET_VIEWS`).
- **A moldura igual engana a comparação:** com o reflexo apagando a arte, a Wreck-It Ralph Ham Hands encantada casou 86 pontos
  com a Admiral Underpants (que dava 59), e a Sisu Divine Water Dragon tomou o lugar da Emboldened Warrior. A homografia errada
  "dobra" a carta (escala negativa); a certa quase não muda o tamanho. Só conta a projeção que cai no bolso como uma carta:
  convexa, sem espelhar, com a área do bolso (`_sane`). No Lorcana a outra versão é outra carta, e a mais casada precisa de folga
  sobre ela também (`decide(twin=...)`).
- **O lado de cada página** (`album.sides`, no `scan.json`): virar a folha deixa a câmera do mesmo lado e as cartas quase não
  andam (de −0,02 a +0,02 da largura do quadro por quadro); passar para a página do lado anda as cartas (0,03 a 0,07), para a
  esquerda quando a câmera vai para a direita. A #126 é zigue-zague: D, D, E, E, D, D... (a direita, vira, a direita da folha
  seguinte, passa para a esquerda, vira, a esquerda, passa para a direita). A sequência sai pelo Viterbi, que absorve a passagem
  ambígua. Quadro com as duas páginas juntas não existe: a passagem borra e nada casa nela.

- **A página só de cópias iguais desalinhava a grade** (a #124, uma página com três Ariel, três Fishbone Quill e três Aurora):
  o voto pela carta em comum empata, e um quadro dava à página uma quarta coluna; o bolso "vazio" de fora recebia a Ariel de
  novo. O quadro vizinho desempata (`page_grid`): de um quadro para o seguinte a carta anda bem menos que meio bolso.
- **Os outros fichários do dono, sem gabarito, comparados com o código de produção** (de `events`): a #124 (Lorcana) de 122
  para 146 cartas, nenhuma saiu, as 24 novas conferidas no recorte; a #115 (Pokémon), as mesmas cartas. A #16 (o gabarito do
  Pokémon) não existe mais no banco.

### Erros de método (para não repetir)

- **Parar no primeiro quadro que firma** (para economizar OCR) trocou duas cartas: a vista ruim decidia sozinha. A melhor vista
  de cada bolso decide (a v1 olhava mais quadros e acertava; a v2 parava cedo e errou).
- **O recorte do bolso na resolução da análise (1620) e o da alta resolução dão pontos diferentes:** conferir uma decisão no
  recorte HD do `scan.json` não reproduz o que o `inspect` viu. Para depurar, rode o `album.inspect` nos registros de um trecho
  (os quadros da página) com o `short_side` da análise.

### O que sobra na #126

- Os locais deitados com reflexo (Ursula's Lair, Seven Dwarfs' Mine, Sugar Rush Speedway, RLS Legacy, Pride Lands): o título
  girado não sai legível no reflexo.
- A Jasmine e a The Islands (para conferir, com a sugestão), a página com uma carta só (Let the Storm Rage On) e a On Your Feet!
  Now!. A página toda vazia (aos 14 s) não aparece no fichário: sem carta firme, não há página.
- O tempo: a etapa dos bolsos passou de 0 para ~4 min (lê o vídeo inteiro de novo para os quadros escolhidos).

## A pilha rápida com reflexo: a #162 (04/11/2026)

Um deck de Lorcana de 60 cartas, em sleeves laranja com brilho, gravado em 4K HDR: 18 nomes, quase todos com 4 cópias seguidas,
e a carta de cima sai num puxão a cada ~1,1 s. O scan achava **17 de 60**. O gabarito foi contado à mão, quadro a quadro
(`bench/gabaritos/162.json`, no worktree da bancada).

| O que | Por que funcionou | Onde |
|---|---|---|
| **A troca pelo movimento da pilha** | O rastro (`jump_back`) cortou 1 de ~42 trocas: a carta que sai fica 3 ou 4 quadros borrada (sem leitura) e a pilha anda na mão, então não há "salto de volta" para ver. A fração do lugar da pilha que muda de um quadro para o seguinte tem um pico em cada troca (60 picos no vídeo, um por carta). Sozinho o pico corta demais (a mão mexendo, a carta tirada na mão); vale quando a mesma arte estava parada no lugar antes, está firme no lugar depois e **não se lê no quadro do pico**. | `pile.motion`, `pile.motion_cuts` |
| **O título do Lorcana nos buracos** | O `title_band` só existia para Magic: Let the Storm Rage On, Simba, Mr. Smee e Pete ficavam para conferir com o título legível no recorte. O nome e a versão ficam em linhas próprias, e a leitura junta a linha do tipo: lido por linha e procurado em cada linha e em cada par, nas duas ordens. | `games.LORCANA.title_band`, `ocr.title_of` |
| **O título confirmado pelo índice leve** | O índice completo não achou pontos na Let the Storm Rage On (o reflexo apaga a arte), mas o leve via a mesma impressão com 14: com o título lido em 3 quadros, os dois sinais concordam. | `pile.decide` |
| **Cópias dentro de um buraco** | As 4 Let the Storm Rage On eram um buraco só. O mesmo título dos dois lados de um pico de movimento, sem ser lido perto dele, são duas cópias. | `pile.inspect_holes` (`peaks`) |
| **A versão pelo título** | As Magic Broom - Illuminary Keeper saíam como Lively Sweeper (a imagem com reflexo). A versão lida troca só a versão, com folga sobre a outra. | `titleversion.py` |
| **O compasso do vídeo** | Nenhum sinal de um pico só separava a troca da mão por cima em todos os vídeos (a leitura no quadro do pico, o buraco na taxa cheia, o deslocamento da cópia nova, a força do pico: as faixas se sobrepõem entre a #162 e as pilhas de Magic). O que separa é o vídeo inteiro: na #162, 98% dos intervalos entre picos ficam entre 0,7 e 1,4 vez a mediana (1,1 s); nas pilhas de Magic e de Pokémon da bancada (#88, #92, #105, #125), de 50 a 64%. Com compasso, cada pico no compasso é uma troca: a mesma arte é cortada nele, e o trecho de buraco entre dois picos é uma carta inteira, mesmo com o nome da vizinha. | `pile.rhythm`, `pile.on_beat`, `pile._beat_pieces` |
| **A versão lida nos buracos** | As Pete eram sugeridas na versão errada (Bad Guy): a impressão saía da imagem. O nome e a versão lidos juntos em 2 quadros escolhem a impressão, sem a imagem; o pedaço do compasso com só o nome lido fica com a impressão da cópia vizinha de mesmo nome. | `pile._with_version`, `pile._like_neighbor` |
| **O título pela metade com a imagem** | A Simba com o polegar no nome lia 0,80 ("MBA"): 2 leituras assim e a imagem vendo a mesma carta concordam. | `pile.decide` |

Números (bancada a partir das cópias guardadas, `--de events`): a #162 foi de 16 para 37 de 60 só com o movimento e os buracos,
38 com a versão pelo título e **60 de 60** com o compasso (nenhuma a mais, nada para conferir). #88, #92 e #105 iguais; a #106
ganhou a Island que faltava. Nenhuma carta a mais em nenhum.

Depois (05/11/2026), as fotos dos exemplares da #162 saíam lavadas, com um arco-íris rosa e verde que o vídeo não mostra:

| O que | Por que funcionou | Onde |
|---|---|---|
| **O HDR lido com o pico certo** | O HLG do Pixel era lido com o pico de 100 nits e comprimido pelo hable sem dessaturar: o brilho da foil virava arco-íris por cima da arte. Comparado com a imagem oficial, o pico de 1000 nits sem comprimir mostra a carta como ela é (o fundo verde-azulado e o Jafar escuro). Dessaturar (o padrão do hable) estoura para branco. Vale para tudo que lê o vídeo: o reconhecimento, as fotos, os clipes, o overlay e a prévia. O PQ continua como estava (sem vídeo para medir). Bancada: #33, #51 e #162 iguais (a #162 com as impressões melhores). | `video.tone_chain` |
| **O pico do compasso no maior movimento** | Com a imagem mais contrastada, o começo do movimento (a mão se preparando) já passava do limiar, e o corte caía 0,4 s antes da troca: a carta saindo virava outra cópia (um Zeus a mais). O pico do compasso é o quadro de maior movimento. | `pile.motion_peaks` (`at_max`) |
| **A encantada por último no empate** | A Jafar lida pelo título num buraco, sem pontos na imagem, empatava entre a lendária (3/42) e a encantada (3/208), e ficava a primeira do catálogo: a encantada. A raridade só em foil fica por último. | `pile.inspect_holes` (`printings_of`) |
| **A versão escrita de outro jeito** | O catálogo tem a Tinker Bell - '"Giant Fairy"' (uma promo, com aspas) e a Giant Fairy: a versão pelo título via duas versões e trocava a carta pela promo, conforme a ordem de um conjunto. As versões são comparadas sem a pontuação. | `titleversion.py`, `pile.inspect_holes` |

O que não deu:

- **Afrouxar o `jump_back`** (mais quadros sem leitura na troca, o lugar de chegada medido onde a carta para): no limite em que
  ele começava a pegar as trocas da #162 (11 de ~42), já partia cartas de uma cópia só na #88 e na #92. Ficou como estava.
- **O fluxo óptico** (Farneback) no lugar da diferença de quadros: subestima o puxão rápido e confunde a pilha inteira andando na
  mão com a carta saindo.
- **A margem é estreita:** com o pico em 0,30 em vez de 0,35, ou sem a regra "fora do lugar no quadro do pico", apareciam cortes
  falsos na #92. Mexeu num limiar daqui? Rode a bancada inteira. (No compasso o pico é 0,30: lá o vídeo inteiro confirma.)
- **Tirar os números da leitura** ("MAGIC BROOM 2") encurtou o nome cortado pelo polegar ("MBA 5 7"), e o `name_of` só compara
  nomes de comprimento parecido: a Simba sumiu. O título é procurado com e sem os números.
- **O começo de uma linha sozinho** ("Food Fight", da versão do Mickey Mouse - Food Fight Defender) é o nome de outra carta: o
  começo da linha só vale junto com a outra linha (nome e versão).
- **Dois cortes a 1 ou 2 quadros** (o do rastro e o do compasso) deixavam um pedaço que virava carta: com compasso, só os cortes
  dele.

## A foto da mesa com 30 ou 40 cartas: #186 a #192 (17/11/2026)

Sete fotos de Magic (cartas antigas em português, 24 a 36 por foto, umas com sleeve brilhante): quatro falhavam com "Nenhuma carta
reconhecida na foto" e três achavam 2, 4 e 4 cartas. Os sets das cartas estavam todos baixados.

| O que | Por que funcionou | Onde |
|---|---|---|
| **O piso de tamanho da foto** | O `_plausible` do matcher descartava toda carta com menos de 2% do quadro, um piso do vídeo de abertura (uma carta enche o quadro). Na mesa com 36 cartas, cada uma tem 1,4 a 2% da foto: casamentos de 22, 47 e 90 pontos (ALA, RAV, TSP na #192) sumiam sem aviso, na detecção dos sets e no scan. A foto tem o piso dela (0,4%); o vídeo continua com 2%. O lixo que um piso baixo deixaria passar já sai pelo tamanho contra a mediana das cartas firmes (`_card_sized`). | `matcher.MIN_AREA`, `scan.PHOTO_MIN_AREA` |
| **As cópias iguais na foto** | O scan da foto pedia cada carta uma vez (`repeats=1`): das oito Fuga de Mana da #192, entrava uma. Com as cópias do fichário (`PHOTO_REPEATS`), cada uma sai no seu lugar, pelos votos que a homografia da anterior não explicou. Conferido desenhando os contornos sobre as fotos: nenhuma cópia falsa. | `scan._frames` |

Números (`scripts/bench/fotos.py`, todas as fotos de cadastro do dono, do zero, contra o scan.json da produção):

- As sete fotos de Magic: **10 → 146 cartas** só com o piso, **207** com as cópias (#186: 0 → 42; #187: 0 → 40; #188: 2 → 27;
  #189: 0 → 26; #190: 4 → 23; #191: 4 → 24; #192: 0 → 25), de 1 a 7 itens para conferir por foto.
- As 16 fotos antigas (Lorcana e Pokémon): nenhuma carta a menos; a #169 ganhou 3 cópias (Alice e Merlin repetidas no fichário),
  a #175 um Cheshire Cat repetido e a #179 e a #180 a carta que antes ia para conferir. Todas conferidas na foto.
- A "Pain // Suffering" que a #188 achava era uma Roda do Destino (o recorte mostra): saiu certa agora.
- O scan da foto ficou mais rápido (126 a 543 s em vez de 392 a 806 s), quase tudo na detecção dos sets.
- A bancada de vídeos (os 11 casos, 17/11, base e nova pelo `isolado.sh`): idêntica carta a carta (`comparar.py --identico`); o
  vídeo não passa por nada disto.

Erros de método (para não repetir):

- **Ler o "Antes" da produção sem olhar as cartas `manual`:** a Scrooge McDuck da #177 parecia perdida, mas na produção ela tinha
  vindo de "Para conferir", confirmada pelo dono (`manual: true`, `from_unsure: weak`). O `fotos.py` conta essas como itens para
  conferir.
- **A bancada não tinha foto nenhuma:** os 11 casos são vídeos, e o piso de 2% nunca apareceu nela. O `fotos.py` cobre as fotos.
- **A bancada no worktree rodava sem o HNSW:** o `preparar_dados.sh` ligava só o índice e as imagens, e sem o `data/cache/hnsw`
  o vídeo cai no FLANN (a #92 sobrava 3 cartas em vez de 1; ~4 GB em vez de ~14). Liguei o HNSW num worktree só e as duas
  rodadas pareciam diferentes. Agora o script liga os três; base e nova rodaram de novo com ele, idênticas.

Depois, no mesmo dia (o dono: "melhorou bastante, mas ainda falta muita carta"), as duas etapas que faltavam:

| O que | Por que funcionou | Onde |
|---|---|---|
| **A fraca relida no índice completo** | Com 50 sets achados, o scan da foto usa o índice leve, e a cópia repetida ou com reflexo casa com 6 a 11 pontos: ia para conferir (22 itens nas 7 fotos). O recorte, já endireitado, no índice completo do set dela dá 20 a 93, todas certas; a carta errada não acha a dela no set. Entra a que firmar com 18 e for a mesma carta. | `scan._photo_firm` |
| **A carta sem ponto nenhum, pelo contorno** | A sleeve brilhante apaga a arte: nenhum ponto casa, e a carta sumia sem aviso. O contorno dela aparece (pelas bordas e pela claridade contra o tecido): os retângulos do tamanho e da forma das cartas lidas, onde nenhuma foi lida, são recortados da foto na resolução original, procurados no HNSW de todos os sets (os 3 mais votados entre os do scan) e conferidos no índice completo de cada um. Achou 9 retângulos nas #186, #188 e #192, nenhum falso; 8 firmaram (Skullclamp ×2, Semblance Anvil, Mirari, Remand, Lotus Petal, Ixidron, Underground River). O contorno final sai da homografia da carta, com a orientação certa (o recorte pode sair de ponta-cabeça). | `photo.card_boxes`, `scan._photo_boxes` |

Números (as 23 fotos, contra a rodada anterior): #186 42+5 → 49+0; #187 40+6 → 46+0; #188 27+2 → **32 de 32**; #189 26+1 → 27;
#190 23+1 → 24; #192 25+7 → 34+1 (de 36); nas fotos de Lorcana, os itens para conferir com o nome certo viraram cartas (Triton,
Prince Phillip, Hades). Nenhuma carta a menos em nenhuma foto. Cada carta nova conferida pelo título do recorte (as Pétala de
Lótus e as Mirari da #192, a Desenterrar da #189).

O que sobra nas fotos (para outra rodada):

- As cartas de sleeve encostadas umas nas outras (três na #186): o contorno das duas vira um só, grande demais para uma carta.
- O Remand de sleeve da #192 com o reflexo em cima da arte (8 pontos no índice completo).
- A detecção dos sets acha 50 ou mais sets numa foto de 36 cartas, muitos só de reimpressões (C13 a C21, DDx), e leva ~5 min
  (726 sets de Magic, um a um).

## Em aberto

- Comparar o `fichario` (segmentador de página) com o rastreio num vídeo de fichário real e só então decidir o padrão dele.
- Os dois Tormod em idiomas diferentes (#89/#90); o idioma do rodapé ("M15 • PT") já corrige o da carta quando o set é lido.
- A animação de como gravar cada modo (hoje há um desenho por cartinha).
- Limpeza: o worktree `~/cardline-track` e os pickles do scratchpad; o disco está em 98%.
- A velocidade: o NVDEC descartado, o OCR na GPU e as árvores do FLANN guardadas publicados em 24/10; o que sobra e a busca exata em `gpu.md`.
- Um teste da suíte falha de vez em quando (1 em ~4 rodadas inteiras, 24/10; não se repetiu rodando o arquivo sozinho e não
  ficou identificado). Pela regra dos testes, é corrida no código: rodar a suíte em laço com `-rf` até pegar o nome.
- As 17 foil da bancada com o rodapé borrado demais para o texto e para a forma (as Mountain e Plains da #88): outro sinal.
- Reprocessar a #91 pelo site ("Identificar cartas") para confirmar as 31 cartas; isso descarta as correções do dono.
- Duas cartas iguais seguidas quando a de cima some de uma vez sob a mão, sem nunca aparecer saindo (a segunda Iron Valiant da
  #125): o `jump_back` não tem onde cortar.
