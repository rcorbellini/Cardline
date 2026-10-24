# Roadmap do núcleo (o reconhecimento)

Combinado com o dono em 21/10/2026. O núcleo do cardline é a lista fiel ao vídeo: todas as cartas, as repetidas contadas
certo e a versão certa de cada uma, nos principais formatos de gravação, para Magic (prioridade), Pokémon e Lorcana. O
relatório completo daquele dia, com as medições, ficou numa página privada do dono (artifact "Roadmap do núcleo CardLine").

## A ordem

1. **Achar todas as cartas** nos vídeos-chave de cada modo: pilha (e a pilha reversa, se a mesma pipeline não atender),
   mesa e álbum.
2. **Contar as repetidas** com certeza: cópias iguais em sequência, lado a lado e que voltam ao quadro.
3. **Achar a versão certa:** a impressão (set e número), o acabamento e o idioma.

Os algoritmos são N, uns comuns, outros exclusivos de um jogo ou de um modo: o que é comum fica comum, e o exclusivo fica no
jogo ou no modo dele. Um ajuste que funciona num modo ou num jogo não vale para os outros sem medir.

Por cima, sem nunca afetar a detecção (inegociável):

- o melhor quadro de cada carta, para o exemplar;
- o lugar e o tempo em tela de cada carta (início e fim), no exemplar e na pipeline;
- a velocidade da pipeline;
- o reconhecimento ao vivo pela câmera do celular.

## O estado em 24/10/2026

| Objetivo | Estado | O que falta |
|---|---|---|
| Achar todas: abertura de booster | Lorcana atingido (26 aberturas; a embalagem da #51 não conta mais); Magic: a #107 (Collector Booster de The Hobbit), 15 de 15, a carta de arte fora | Pokémon: nenhum vídeo |
| Achar todas: pilha | Magic: #88 100 de 100, #92 42 de 42, #105 97 de 100, #106 92 de 94 (+5 de sets que faltavam sincronizar); o título lido acerta a carta que a imagem trocou, mesmo com o recorte deslocado | O que vem de sets fora do scan e sem sincronizar; a carta do buraco que o título lê e a imagem não confirma; Pokémon e Lorcana; pilha reversa |
| Achar todas: mesa | #91: 31 de 31; a lista não muda mais com a memória | Poucos vídeos |
| Achar todas: álbum | #16 (Pokémon): 36 de 36, com os votos somados, o relance e os bolsos vazios; o bolso com carta que não firma vai para conferir, e a pipeline conta as páginas e os bolsos sem carta identificada (23/10) | Álbum de Magic e de Lorcana; a página sem carta reconhecida (sem grade); o rodapé do Pokémon (set, idioma e número) |
| Repetidas | As fantasma da pilha juntadas com prova física (a volta sem prova, marcada); o buraco que é a carta vizinha some; o pedaço fraco e curto com o título da vizinha é a vizinha | O formato do deck (Commander, adiado pelo dono em 22/10) para decidir a volta sem prova e o comandante mostrado duas vezes |
| Versão certa | Magic: rodapé, cópias, imagem e símbolo, idioma pelo título e pelo rodapé, sets sem número; o terreno básico pela linha de tipo. Pokémon: o rodapé das cartas recentes (a sigla do set, o idioma e o número, 23/10) | A impressão da carta achada pelo título (preferir as de mesma arte); os sets antigos de Magic; o rodapé do Pokémon antigo (só o símbolo e o número) e o de Lorcana |
| Melhor quadro | O recorte refeito na resolução do vídeo; a foto do exemplar no quadro com a carta parada, com o contorno conferido com a imagem oficial, depois de tudo o que decide a lista (as fotos fora do lugar, de 43 para 5 na bancada, com a lista idêntica) | O reflexo; a foto da carta com a impressão chutada (o título, a linha de tipo, a reconferência) |
| Lugar e tempo em tela | O fim real, o quadro e o contorno; o exemplar mostra o trecho | — |
| Velocidade | A análise de 22/10 (abaixo); a leitura do vídeo com a taxa declarada absurda (a #108) não trava mais; recomeçar do ponto guardado; a primeira parte da classe A (22/10: as 9 idênticas, −9% no tempo das etapas); o sync refaz o índice HNSW só no último da fila; as cartas de outros sets com o HNSW na frente (23/10: a pilha 17 a 47% mais rápida); o título lido com ampliação até 480 px (o OCR ampliava até 736) e o resto da classe A: a busca do nome com a poda exata, os buracos da pilha por set, a detecção dos sets em threads e os preços durante o scan (24/10: as 11 da bancada iguais à publicada, a #108 com 2 cartas a mais para conferir com o nome certo; as pilhas 23 a 29% mais rápidas, e a detecção dos sets idêntica nos 9 vídeos) | A estrela do rodapé pela forma, na imagem (com ela, o rodapé lido sem ampliar, 4,7 vezes mais rápido); a conferência dos candidatos da detecção em processos (pede a bancada, e cabe na memória só sem vários índices inteiros juntos, como o da The List); abrir o índice HNSW uma vez por pipeline (~20 s, duas vezes na pilha); depois a B, uma por vez |
| Ao vivo | Fica no roadmap (decisão do dono, 22/10) | — |

## O que fazer, na ordem

- **Feito em 22/10:** a bancada de vídeos-chave (`scripts/bench/`, 9 vídeos com gabarito, 3 deles conferidos com a decklist do
  dono), o mesmo resultado com o PC livre ou ocupado, a receita de etapas por jogo e jeito de gravar (`scan.RECIPE`), as
  repetidas fantasma, o tempo em tela, o recorte na resolução do vídeo, as imagens da mesma carta somando os votos nos quadros,
  a impressão pela imagem e pelo símbolo (Magic), o idioma pelo pé (Pokémon), os buracos nas pontas do vídeo e duas cartas num
  buraco, o nome pelo título (Magic), o relance e os bolsos vazios do álbum, a pipeline em etapas (as barras que não zeram e o
  recomeço sem ler o vídeo), a arte que não é carta na abertura (a embalagem e a carta de arte), o terreno básico pela linha de
  tipo, o título no recorte deslocado, o cadastro fora da coleção (a want-list de deck). Publicado às 18:50, com a bancada
  inteira sem nenhuma carta a menos.
- **Feito em 23/10:** a foto do exemplar (o quadro com a carta parada e o contorno conferido com a imagem oficial), no fim, depois
  de tudo o que decide a lista: a bancada idêntica carta a carta, e as fotos fora do lugar de 43 para 5. O porquê em
  `docs/decisoes.md` ("A foto do exemplar").
- **P1, as cartas de sets fora do scan:** na #105 e na #106 boa parte das que faltam é de um set que a detecção não carregou (ou
  que nem está sincronizado: Transformers e Doctor Who na #106). O título lido já diz o nome; falta trazer a impressão de
  qualquer set (e sincronizar o set que falta, com o aval do dono).
- **P2, a versão certa em Pokémon e Lorcana:** o rodapé de cada jogo (em Pokémon, "DRI PT 124/182": o set, o idioma e o número;
  em Lorcana, "23/204 · EN · 2"); o símbolo da coleção é só de Magic.
- **P2, o rodapé na foto conferida:** na primeira versão da foto do exemplar (o contorno conferido antes do rodapé), a #91 ganhou
  2 impressões e a #16, 2 idiomas; mas o contorno novo no título lido ao longo da carta perdeu uma carta da #88, e a impressão
  ainda não decidida desloca a foto. Testar só o rodapé lendo a foto conferida, com a bancada (nenhuma carta a menos).
- **P2, os sets antigos de Magic:** sem número; a cor da borda, o símbolo (os básicos até a 5ª não têm), o ano do copyright (1995
  na 4ª, 1997 na 5ª) e o canto da Alpha separam as impressões. Precisa de um vídeo com cartas antigas.
- **P3, velocidade** (análise de 22/10, nas rodadas inteiras da bancada e nos passos da produção):
  - **Onde o tempo vai, na pilha** (#88, #92, #105: 21 a 42 min): os quadros sem carta de novo e as cartas de outros sets,
    27–30% juntas (a bancada mede as duas sob "Lendo os quadros sem carta"; pela página, na #108 e na #112, as cartas de outros
    sets levam 7–8 min, a maior etapa, e os quadros sem carta de novo, 0,5–2 min: cada recorte buscado no índice completo de
    cada um dos ~300 sets fora do scan, 0,28 s por busca; montar o índice de um set leva 2 a 5 s); a leitura do vídeo, 21–29%; as iguais
    em sequência, 11–17%; os buracos, 9–10%; o OCR do rodapé e dos títulos, ~20%, em série. **Na abertura e no álbum:** a leitura,
    40–77%, e o recorte em alta resolução, 18–33% (um ffmpeg por carta, em série). **Fora da bancada:** "Detectar coleções" leva
    1,3 a 5,7 min por pipeline (na #16, mais que a identificação). A decodificação do vídeo pesa 2%.
  - **O achado maior:** os vídeos de pilha da bancada têm de 464 a 1008 px no lado menor e são ampliados para 1620 antes do SIFT
    (2,6 vezes mais pixels na #105 e na #106, 12 vezes na #91 e na #92), sem informação nova.
  - **A: o mesmo resultado, garantido** (prova: `comparar.py --identico` contra a rodada anterior): o OCR em paralelo (rodapé,
    títulos, buracos); a reconferência e os outros sets com mais processos (o limite de 4 conta 3,5 GB por processo, e o índice
    de um set ocupa ~1,5 GB); as janelas das iguais em sequência em paralelo; as leituras do recorte em alta resolução em paralelo;
    na detecção dos sets, as consultas ao HNSW em threads e a confirmação dos candidatos em processos; o índice completo de cada
    set montado uma vez por pipeline (hoje, até cinco etapas o montam de novo). Estimado: a pilha 35 a 45% mais rápida e a
    detecção dos sets em ~1 a 2 min. **A primeira parte, publicada em 22/10** (o OCR, o recorte em alta resolução, as iguais em
    sequência e a reconferência em paralelo): as 9 idênticas carta a carta e −9% no tempo das etapas (113,7 para 103,9 min); a
    etapa mais pesada da pilha não estava nela. Os números e o porquê em `docs/decisoes.md` ("Velocidade sem mudar o resultado").
  - **B: deve dar o mesmo, pede a bancada** (nenhuma carta a menos): o SIFT na resolução do próprio vídeo, sem ampliar (a leitura
    das pilhas 2 a 5 vezes mais rápida); as iguais em sequência a no máximo 30 quadros por segundo (as gravações de tela têm 120);
    o HNSW escolhendo os sets candidatos antes da busca completa, na reconferência e nos outros sets. **Medido em 23/10, nas
    cartas de outros sets** (6 pilhas, os recortes que ela procurou consultados no HNSW, o teste de razão contra outra arte):
    das 19 cartas da lista que só ela achou, 17 têm o set certo (ou um com a mesma arte) entre os 3 primeiros, com 5 votos ou
    mais; com esse corte, cada pipeline procuraria 1 a 20 sets em vez de ~300 (de 7–8 min para menos de 1 min). Faltam duas: o
    Command Tower da #112 (o nome é o mais votado, mas na impressão de um set do scan: procurar também nos sets com impressões
    desse nome) e o Sol Ring da #106 (a carta de cima leva os votos; o índice completo o achou pelo texto e pela moldura, que o
    HNSW não tem). Os "de leve" da detecção não serviriam: só 6 das 19 eram de set "de leve". O teste de razão dentro de cada
    set e contra outro nome não ajudaram. **Publicado em 23/10 nas cartas de outros sets** (com os sets dos 2 nomes mais
    votados e a busca nos quadros vizinhos da carta achada): na bancada, a pilha 17 a 47% mais rápida, as mesmas cartas em 4
    pilhas, um item falso a menos na #92 e uma carta a menos na #106 (a Chromatic Lantern promo, fora do catálogo, que sem o
    filtro entrava por engano), publicada assim por decisão do dono. Falta o mesmo na reconferência. Os números em
    `docs/decisoes.md` ("As cartas de outros sets com o HNSW na frente").
  - **O resto da A e o OCR, publicados em 24/10** (o dono liberou a madrugada, "sem perder qualidade"): o título e as outras
    faixas lidos com ampliação até 480 px (o RapidOCR ampliava até 736 antes de procurar o texto: 1 a 1,3 s por título); a
    busca do nome com a poda exata; os buracos da pilha por set, cada índice montado uma vez; a detecção dos sets em threads;
    os preços durante o scan. O OCR sem ampliação nenhuma perdeu a Fabled Passage da #88, e o rodapé sem ampliação trocou
    uma impressão e foils: os dois ficaram de fora. Nas 11 da bancada, a lista igual à publicada (a #108 com 2 cartas a mais
    para conferir, com o nome certo); as pilhas 23 a 29% mais rápidas. Os números em `docs/decisoes.md` ("Velocidade: o título lido
    com menos ampliação").
  - **C: a GPU** (uma RTX 3060 Ti; o driver descasado pede um reinício): a análise de 24/10, com o que precisa e a ordem, está
    em `docs/gpu.md`. Primeiro a decodificação no NVDEC com o mesmo filtro (o mesmo resultado, provado byte a byte); depois o
    OCR na GPU (pede a bancada; deixaria o rodapé rápido sem perder a precisão); a foil e a narração com o torch CUDA; por
    último a busca exata no lugar do FLANN (grande). O SIFT na GPU não vale: refaria os índices de todos os sets. Antes de
    tudo, decidir com o dono a convivência com o Ollama nos 8 GB.
- **P3, ao vivo:** quando o dono decidir.
- **Adiado (decisão do dono, 22/10), o formato do deck:** marcar uma lista como Commander (uma de cada, fora os básicos) resolve
  a volta sem prova e o comandante mostrado no começo e no fim. A proposta, com os formatos de cada jogo, o papel de comandante e
  o leque com ele no centro, está em `docs/decisoes.md` ("Formatos de deck e o comandante").

## Vídeos-chave que faltam gravar

Um de cada modo por jogo, com a lista do que foi filmado: abertura de Pokémon; pilha de Pokémon e de Lorcana; mesa de Pokémon e
de Lorcana; álbum de Magic e de Lorcana; pilha reversa; cartas antigas de Magic (Alpha a 5ª edição).
