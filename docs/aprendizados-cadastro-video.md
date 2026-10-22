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

## Em aberto

- Comparar o `fichario` (segmentador de página) com o rastreio num vídeo de fichário real e só então decidir o padrão dele.
- Os dois Tormod em idiomas diferentes (#89/#90); o idioma do rodapé ("M15 • PT") já corrige o da carta quando o set é lido.
- A animação de como gravar cada modo (hoje há um desenho por cartinha).
- Limpeza: o worktree `~/cardline-track` e os pickles do scratchpad; o disco está em 98%.
- Reprocessar a #91 pelo site ("Identificar cartas") para confirmar as 31 cartas; isso descarta as correções do dono.
