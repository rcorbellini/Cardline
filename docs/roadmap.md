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

## O estado em 21/10/2026

| Objetivo | Estado | O que falta |
|---|---|---|
| Achar todas: abertura de booster | Lorcana atingido (26 aberturas) | Magic e Pokémon: nenhum vídeo |
| Achar todas: pilha | Magic quase (#88: as 100 do deck) | Pokémon e Lorcana; pilha reversa |
| Achar todas: mesa | Parcial (#91: 31 de 31) | A lista muda com a memória livre (ver P0) |
| Achar todas: álbum | Não medido | Gravar álbuns |
| Repetidas | Parcial (rastro da pilha, posição na mesa) | Um caso aberto (#89/#90); álbum |
| Versão certa | Magic parcial (rodapé, cópias, idioma) | Sem rodapé legível; Pokémon e Lorcana |
| Melhor quadro | Parcial | Resolução do vídeo original; critério visual |
| Lugar e tempo em tela | Parcial | `t_end` real (hoje é o início da próxima carta) |
| Velocidade | Em andamento | Pilha de Magic: 30 a 37 min para 85 a 118 s de vídeo |
| Ao vivo | Não iniciado | Achar as cartas no aparelho e buscar candidatas em milissegundos |

## O que fazer, na ordem

- **P0, o mesmo vídeo dá a mesma lista:** o orçamento de pontos por carta do índice único sai da memória livre
  (`scan.plan_workers`), e a mesma pipeline achou 60 ou 59 cartas conforme o PC estava ocupado (replay com
  `scripts/perf/replay_pilha.py --memoria`). Orçamento fixo, escolhido pela bancada.
- **P0, a bancada de vídeos-chave:** vídeos com gabarito (cartas, quantidades, impressão, idioma, início e fim) e um comando
  que dá as notas da versão atual. Toda mudança no reconhecimento passa por ela antes do merge. Começa com #88, #91 e #92;
  só vídeos do dono (os de contas grátis ficam fora de testes e textos).
- **P1, a receita de cada jogo × modo:** `scan_video` vira o executor de uma lista de etapas com um contrato comum, e o que é
  do jogo (título, rodapé, símbolo) vira dado do `Game` (o título já é: `Game.title_band`). Uma etapa de cada vez.
- **P1, tempo em tela e lugar de verdade;** **P1, o melhor quadro para mostrar,** recortado no vídeo original.
- **P2, versão certa sem rodapé legível:** o recorte inteiro contra a imagem oficial (SIFT, folga 1,3×) e, quando ele não
  decide, o símbolo da coleção (nota ≥ 0,7, folga 0,15): nos gabaritos, 144 de 183 cartas decididas, nenhuma errada.
- **P3, velocidade** e **ao vivo**, sempre com a bancada de guarda.

## Vídeos-chave que faltam gravar

Um de cada modo por jogo, com a lista do que foi filmado: abertura de Magic e de Pokémon; pilha de Pokémon e de Lorcana; mesa
de Pokémon e de Lorcana; álbum dos três jogos; pilha reversa.
