# O visual da página (vidro líquido)

A página segue o **Liquid Glass** da Apple (iOS 26): painéis e controles de vidro translúcido sobre um fundo vivo,
com as cores do jogo. Este guia junta o que as pesquisas e os ajustes com o dono já decidiram, para uma mudança nova
não desfazer uma antiga. O código está em `cardline/web/glass.css` (carregado depois do `app.css`) e as convenções do
código em `cardline/web/CLAUDE.md`.

Antes de mexer no layout: leia os princípios e a seção do componente. Depois: siga o checklist do fim.

**Componente novo só com referência.** Antes de desenhar um controle, procure como a Apple faz (o HIG, os vídeos da
WWDC) e anote aqui a fonte e o que ela diz, em "Fontes das pesquisas". Um controle inventado sem referência (a
"bolha" de 14/10/2026) foi reprovado pelo dono no mesmo dia.

## Princípios

1. **A cor do destaque é da ação principal.** Uma por tela, no máximo duas: Nova pipeline, Salvar, Enviar,
   Adicionar compra. Quando tudo tem cor, nada se destaca.
2. **Estado não é ação.** A opção marcada (Grade/Lista, Cartas/Selados, moeda, o filtro aberto, um chip) fica numa
   lente mais cheia e **sem cor**. A exceção é a navegação: a aba atual do menu de baixo tem o ícone na cor do
   destaque, como a barra de abas do iOS.
3. **Três níveis de botão, pelo estilo e não pelo tamanho:**

   | Nível | Classe | Aparência | Quando |
   |---|---|---|---|
   | Principal | `.btn` | lente com véu e texto na cor do destaque | a ação mais provável da tela |
   | Secundário | `.btn.ghost` | lente clara, texto na cor do texto | as outras ações; **todo botão que se repete por linha ou cartão** |
   | Terciário | `.linkbtn` | texto sublinhado leve, na cor do texto | Limpar filtros, Editar, links de grupo (TCGplayer ↗) |
   | Destrutivo | `.btn.danger`, `.linkbtn.danger` | vermelho | Remover, Excluir (nunca como principal) |

   Botões lado a lado têm a mesma altura. Para mostrar a preferida, mude o estilo, não o tamanho.

   **Tamanho e lugar** (14/10/2026: o dono achou os botões sem padrão, ora pequenos no canto, ora ocupando tudo):

   | Onde | Como | Altura |
   |---|---|---|
   | Rodapé de diálogo ou formulário (`.actions`) | os botões dividem a linha em partes iguais, o principal no fim (à direita), até 520 px; sozinho, ocupa a linha | 44 px, a área de toque mínima da Apple |
   | Ação de página (`+ Adicionar cartas`, `Editar a lista`, `Rodar de novo daqui`) | no tamanho do texto, alinhada à esquerda, nunca esticada | 36 px |
   | Ação repetida por linha ou cartão (`Pedir`, `Tornar Premium`) | `.btn.ghost.small` | 30 px |
   | **Adicionar numa aba da Coleção** (`+ Adicionar` das cartas, dos selados e das listas) | `.btn.ghost` no **lado final** (à direita), na barra da aba | 36 px |

   O "adicionar" de uma aba é a ação principal da tela e vai no lado final, como a barra da Apple (16/10/2026, HIG
   Toolbars: "Only specify one primary action, and put it on the trailing side"). O dono achou o botão pequeno (30 px) pequeno demais
   nos selados e preferiu o tamanho que o "+ Nova lista" tinha (16/10/2026), então os dois têm 36 px, na mesma barra (`.toolbar.addbar`) logo
   depois dos cards de explicação, no computador e no celular. O "+ Adicionar carta" da Cartas
   continua pequeno (30 px) porque divide a linha com a contagem e os filtros. A regra "alinhada à esquerda" da tabela é
   para a ação de uma página de detalhe (`Editar a lista`, `Rodar de novo daqui`), que não tem barra.

   - **O ✕ do canto é o Cancelar.** Diálogo não tem botão "Cancelar" ou "Fechar" que só fecha (a Apple põe um só
     botão de sair numa folha). Fica "Voltar" quando ele leva a outra tela (editar a cópia volta ao detalhe), e
     "Cancelar" num formulário dentro do diálogo que não fecha o diálogo (a nova compra).
   - **A ação principal aparece desde o começo**, desabilitada até o formulário estar pronto ("Adicionar à coleção"
     antes de escolher a carta). Botão que surge do nada parece outra tela.
   - **Ação secundária do conteúdo é texto** (`.linkbtn`) junto do que ela muda: "Escolher outra" ao lado da carta,
     "Escolher outra foto" embaixo do recorte, "Excluir a lista" embaixo do rodapé.
   - **Confirmação e aviso são o `ask()`/`notice()` do `app.js`, nunca `confirm()` ou `alert()`.** A caixa do navegador
     sai cinza, com "cardline.com.br diz" e "OK", fora do vidro (o dono reclamou em 14/10/2026). Pela Apple (HIG
     Alerts):
     - o título curto diz a situação ("Excluir a lista “Moxfield”?"), e o texto vem só se ajudar;
     - o botão diz o verbo ("Excluir", "Desconectar", "Tirar"), e "OK" só no aviso que só informa;
     - o Cancelar fica à esquerda e não é o padrão (o foco cai nele), e Esc e o toque fora também cancelam;
     - `danger` (vermelho) só quando a ação apaga algo. Isto é interpretação: a Apple guarda o estilo destrutivo para
       a ação que a pessoa não escolheu de propósito, mas o próprio iPhone pinta de vermelho o "Apagar foto" do app Fotos.
     - Alerta interrompe: use só para o que não dá para desfazer ou para um erro de uma ação que a pessoa pediu. Erro
       de formulário vai no próprio formulário (`#copy-error`, `#lot-error`).
4. **Nada de vidro sobre vidro.** Dentro de um painel ou diálogo, campos, grupos e formulários usam um preenchimento
   raso (`color-mix(in srgb, var(--text) 5–7%, transparent)`), sem desfoque nem lente. O vidro é a camada que flutua
   sobre o conteúdo.
5. **Nada colorido atrás do vidro.** O desfoque espalha a cor pela superfície inteira (foi o que estragou o deslizar
   das cartas, com as camadas amarela e vermelha atrás).
6. **Cada ação fica no grupo a que pertence.** "+ Mais uma" fica no título "Cópias", "+ Nova compra" fica no título
   "Compras" e "TCGplayer ↗" fica no título "Preço de hoje" (`kvHead(título, ação)`). Não use uma fila de botões
   soltos embaixo dos dados.
7. **O conteúdo dita o resto.** Fotos de carta e de produto aparecem inteiras, sem moldura branca. O vidro serve à
   coleção e nunca compete com ela.
8. **A mudança aparece na hora; guardar é em segundo plano** (28/10/2026: com a rede lenta, o dono mudava uma cor, trocava
   de ferramenta, mexia em outra coisa, e tudo voltava). O que a pessoa muda vale primeiro no estado da página; o servidor
   recebe depois, na ordem, e a resposta dele nunca desfaz o que a pessoa fez depois de pedir (pesquisa: os editores
   *local-first* e a interface otimista gravam no local e sincronizam por trás, e só voltam atrás se o servidor recusar,
   com o aviso). Na página da pipeline, `saveRunOptions(id, corpo)` muda `S.run.options` na hora e manda o `PATCH` numa
   fila; até o último terminar, a atualização da página (`withPending`) mostra o que a pessoa escolheu. No Estúdio, a cor
   mexida vale antes de a ferramenta sair da tela (`flushColors`), e o desenho novo do servidor espera o dedo soltar o
   quadro.

## Tokens

Use sempre os tokens, nunca cor solta (`cardline/web/CLAUDE.md`). Os do vidro ficam no `glass.css`, redefinidos no
tema escuro em dois lugares: `@media (prefers-color-scheme: dark)` e `:root[data-theme="dark"]`.

| Token | Para |
|---|---|
| `--glass`, `--glass-rim`, `--glass-drop`, `--edge` | painéis, diálogos, menus |
| `--lens`, `--lens-rim`, `--lens-glow`, `--spec` | botões e a lente da opção marcada |
| `--tint` | o véu da cor do destaque (só na ação principal e em avisos não lidos) |
| `--bar` | as barras que ficam por cima da página (filtros grudados no topo, menu de baixo) |
| `--s-now`, `--s-spent`, `--s-open`, `--s-sealed`, `--net-*` | as séries dos gráficos e as redes (veja "Cores dos gráficos") |
| `--dot-ring` | o anel dos pontos dos gráficos |
| `--on` | a chave ligada (`.switch`): o verde da chave do iPhone, nunca a cor do destaque |

## Componentes

### Campos e formulários
- **Chamado do Covil:** a chave **Completar com bolo** fica logo abaixo das peças do custo, onde a falta aparece (o
  dono, 14/12/2026: "era só um checkbox próximo do custo pra completar com bolo"). Ela surge quando falta rara (ou
  quando já está ligada) e vale para a tela toda (`PET.lairCake`): ligada, o custo ganha a peça do bolo (+ ×N) e os
  graus que ela completa passam a **chamar**. A confirmação só repete o pagamento, sem outra chave. Sem comida
  suficiente, **Ver custo** abre a prévia com o que falta na sacola e o botão de chamar indisponível. Com o bolo, o
  custo tem três peças: a linha quebra (`flex-wrap`) em 320 px.
- `input` e `select` são um poço raso: o preenchimento leve, a borda fina interna e uma sombra de dentro. Não têm
  lente, halo nem desfoque. O foco é um anel de 2 px na cor do destaque.
- **Criar ou adicionar algo é um diálogo, nunca um formulário aberto na página** (o dono prefere o pop-up, 15/10/2026):
  adicionar carta, nova lista, adicionar selado. A nova pipeline é a exceção, porque é uma tela inteira.
- **Formulário em linhas, como o do iPhone** (`<div class="kv formrows">` com `setRow(rótulo, controle)`): o rótulo
  à esquerda, na cor do texto, e o controle à direita. É o padrão para sim/não, escolhas curtas e quantidade:
  - **sim/não é a chave** (`formSwitch(id, rótulo, ligado, desabilitado)`). A Apple manda usar a chave "só numa linha
    de lista", e no iPhone o formulário é uma lista de linhas. A chave é uma só no app inteiro: pino redondo, verde
    `--on` ligada (a cor padrão da Apple; trocar só se precisar);
  - escolha curta é um `select` compacto à direita (Idioma, Conta);
  - quantidade é o `.stepper` (`qtyStepper(id)`: − 1 +), o mesmo do deck no detalhe da carta;
  - campo de texto e menu de nome comprido ocupam o resto da linha (`class="grow"`: Nome, Set, Produto), o texto
    alinhado à direita;
  - o valor pago é `paidRow(id, pago, moeda)`: "Pago, cada", o valor e R$/US$;
  - escolha entre duas ou três opções é o `.seg` à direita (Tipo, Cópias da lista).
  - **O rótulo fica sempre ao lado** (o dono prefere, 15/10/2026). O que a escolha faz vai no rodapé do grupo
    (`.kvnote` logo abaixo), como os grupos do Ajustes do iPhone, e o rodapé muda com a escolha. Quando o controle
    não cabe ao lado (celular de 320 px), ele desce e fica à direita; a linha da chave nunca desce (o rótulo quebra).
  - Os segmentos ficam do tamanho do texto, não da mesma largura como a Apple sugere "em geral": iguais,
    "Compartilhadas | Exclusivas" não cabia ao lado do rótulo num celular de 390 px.
- **Escolha marcada num formulário também é neutra:** a cor do overlay que se edita (`.cpslot`) usa a lente mais cheia
  com um contorno na cor do texto. O tipo da nova pipeline era um cartão com o botão de rádio (`.kind`), virou um `.seg`
  em 27/10/2026 e voltou a ser cartinha, agora animada, em 28/10/2026 (veja "Nova pipeline e o vídeo com os preços").
- **Nova lista** e **Adicionar selado** (diálogos) seguem o mesmo molde do adicionar carta: o que vai entrar em cima
  (o produto com a foto e o preço de hoje), as linhas, o rodapé do grupo e o principal largo. A **nova compra** de um
  selado abre dentro do detalhe, com as mesmas linhas.
- **Adicionar e editar uma cópia** (diálogo): a carta com "Escolher outra" ao lado, as linhas (acabamento, Idioma,
  Quantidade) e o principal largo no fim, que já aparece desabilitado enquanto se procura. Sem frase de explicação.
  A dica da pipeline de cadastro aparece só enquanto se procura a carta.

### Menu do botão (`data-menu`, teste de 16/10/2026)
O "+ Adicionar" das cartas, o dos selados e o das listas abrem um menu com as duas formas de cadastrar, com os mesmos títulos nas duas abas, cada uma com uma linha que explica: **Adicionar
único** ("Manual: escolha o produto, a quantidade e o valor pago.") e **Adicionar múltiplos** ("Via pipeline: envie uma
foto ou um vídeo dos boosters."). Nas Listas, os mesmos títulos: **Adicionar único** ("Manual: crie a lista e adicione as
cartas dentro dela.") e **Adicionar múltiplos** ("Via pipeline: envie uma foto ou um vídeo e já coloque as cartas em uma lista
nova ou existente."). Nas Cartas, os mesmos títulos: **Adicionar único** ("Manual: procure a carta no catálogo e informe o acabamento, o idioma e a quantidade.") e **Adicionar múltiplos** ("Via pipeline: envie uma foto ou um vídeo das cartas e já registre todas na coleção."). Foi um pedido do dono para testar.
- **Como usar:** o botão leva `data-menu="nome"`, `aria-haspopup="menu"` e `aria-expanded`; as opções vêm de
  `MENUS[nome]()` (`{ title, text, href | run }`). Opção que leva a outra tela é link (`href`); a que faz algo na
  tela é botão (`run`). O botão traz um chevron (`.chev`) que gira aberto, para mostrar que há um menu.
- **Aparência:** o mesmo vidro e a mesma abertura em bolha do popover do "i" (`.menupop` divide as regras do
  `.infopop`), alinhado ao fim do botão, com até 300 px, para cima se faltar espaço. Cada opção é um título de 15 px em
  negrito e uma linha cinza de 13 px; a opção sob o dedo ou com o foco ganha só um preenchimento raso, sem lente
  (nada de vidro sobre vidro). Sem ícones: a Apple diz para pôr ícone em todas as opções do grupo ou em nenhuma.
- **Como se comporta:** um popover por vez (abrir um fecha o outro); fecha com o toque fora, a rolagem, a escolha
  de uma opção e o Esc (que devolve o foco ao botão). Pelo teclado, o foco cai na primeira opção, as setas andam
  entre elas e o Tab fecha.
- **O que diz a Apple (HIG, Pull-down buttons e Menus):** o botão de menu serve para "an Add button presenting item
  types to add"; as opções começam por verbo, em título, e a descrição é opcional. A Apple recomenda **no mínimo três
  opções** e, para uma ou duas, botões comuns; também manda não esconder as ações principais de uma tela num menu.
  Este menu tem duas opções e esconde o "adicionar" de quem chega numa aba vazia, e por isso é um teste: se o dono não
  gostar, volta o botão direto "+ Adicionar selado" com o card explicando o outro caminho. "Adicionar único" e
  "Adicionar múltiplos" seguem o pedido do dono (a Apple tiraria os artigos, mas aqui não há nenhum).

### Seletores, abas e o menu de baixo
- **A Coleção tem o título ao lado do seletor** (`Coleção` + `Cartas | Selados | Listas`, 16/10/2026), como "Pipelines" com os
  tipos: um `.toolbar` com o `<h2>` e o `.seg`. Na tela larga ficam na mesma linha; quando não cabe (as contagens
  "Cartas (310)" no celular de 320 px), o seletor desce para a linha de baixo, com os botões de uma linha só (`.toolbar .seg`
  não quebra o texto dos botões e rola de lado se precisar). Isso resolveu as abas que quebravam em duas linhas com dados reais.
- A opção marcada é uma lente só (`.glider`, do `glide()`), que escorre de uma opção para a outra em 850 ms. Um
  grupo novo com `aria-pressed` ou `aria-current` já ganha o efeito.
- O `glide()` guarda a posição pelo nome do grupo (o `aria-label` e o id mais perto), então um seletor redesenhado
  pelo `patch()` também escorre do lugar do antigo. **Dê sempre um `aria-label` ao grupo**, único na tela. Sem ele, o
  efeito só funciona quando o grupo muda o atributo no lugar (foi o que faltava no filtro das pipelines).
- A lente do seletor (`.seg`) é neutra. A do menu de baixo também, com o ícone na cor do destaque.
- `-webkit-tap-highlight-color: transparent` no `html`: o retângulo azul do Android aparecia antes da lente. O
  retorno do toque é o `scale(.96)` do `:active`.

### Barra de filtros da coleção
- A busca ocupa uma linha. Embaixo ficam a ordem, Grade/Lista e o funil, que precisam caber numa linha só em 320 px
  (por isso saiu a ordem "Maior valor total").
- Os filtros extras, no celular, ficam numa grade de 12 colunas: set e preço, raridade e acabamento, e as cores
  numa linha. O `select` corta com reticências.
- As cores são só os círculos, sem caixa. Com uma marcada, as outras apagam.
- O número no funil é o único ponto de cor da barra. "Limpar filtros" só aparece com um filtro valendo e não desfaz
  a ordem.

### Listas (cartas no modo lista, selados)
- **Os selados são um bloco com cabeçalho, como os grupos da negociação** (`.panel.tradegroup`): o título "Itens", a
  quantidade numa pílula (`.kindchip`) e, à direita, o total de hoje (`.sum`), com as linhas de ponta a ponta embaixo.
  Só a quantidade e o total ficam ali: o pago e o resultado aparecem no detalhe do selado e nas Estatísticas.
- **No celular, linha de lista do iOS:** a miniatura à esquerda, o título com o subtítulo e os detalhes embaixo, e o
  valor à direita, com a quantidade embaixo dele. Sem faixa de cabeçalho e sem rolar para o lado.
- **No computador, tabela:** cabeçalho discreto (texto pequeno, sem caixa alta e sem faixa de fundo), a miniatura
  na primeira coluna e os números alinhados à direita.
- O mesmo produto comprado várias vezes vira uma linha só (`sealedGroups()`), e o detalhe mostra cada compra.
- No perfil de outra pessoa, o "Tenho interesse" fica na linha, como `.btn.ghost small`.

### Lista de pipelines
- **Linhas agrupadas por mês** (`.slist.runlist`, com o título do mês fora do painel), como o histórico da Carteira do
  iPhone, em vez de um cartão de vidro por pipeline.
- **A capa é um leque com as três cartas que mais valem hoje** (`cover`, do servidor; num registro de selados, os
  boosters). O título é o tipo com o número ("Abertura #33"), seguido de até três ícones de set (o resto vira
  "+N") e das redes. Embaixo: a data e o valor pago. Cada pedaço fica num `<span>` sem quebra, para nunca separar
  "pago" de "R$ 45,00".
- **À direita, o valor de hoje e o resultado.** No celular, o resultado só em %.
- **Status só quando pede atenção.** "Concluída" não aparece. Na fila e rodando, a linha de baixo já diz (a vez na
  fila, ou a barra com o passo), então também não ganham chip. Falhou, interrompida e desatualizada ganham.
- **O tipo é informação, não ação:** o `.kindchip` é neutro em todo lugar, sem a cor do destaque.
  Na listagem de listas, o tipo se vê pela forma, não pela cor: Deck é pílula cheia (`.kindchip.deck`) e Coleção é
  pílula só com contorno (`.kindchip.colecao`). A linha de baixo traz "alterada em" com a data da última mudança.
- **"+ Nova pipeline" aparece uma vez só:** no topo (computador) e no menu de baixo (celular). Nada de um terceiro
  botão na barra da lista.
- **As atualizações têm a lista delas** (link "Atualizações", só do dono). Em "Todas" só entra a que está rodando:
  as 55 sincronizações do administrador afogavam as pipelines.
- **O seletor de tipo cabe em 320 px:** com quatro opções, abaixo de 380 px o botão perde padding e fonte. Opção nova
  ali pede outra solução; não deixe o seletor rolar de lado.

### Lista de negociações
- **A tela abre com dois cards de explicação** (`tipCard('negociacoes', …)` "Como funciona" e `tipCard('negociacoes-como', …)`
  "Como começar", agrupados, logo depois do título): o primeiro diz que ali ficam as trocas entre você e outros
  colecionadores e que a troca só sai quando os dois aceitam; o segundo diz como começar (abrir o perfil de outro
  colecionador e tocar em "Tenho interesse" numa carta). Os títulos não repetem o "Negociações" do cabeçalho da tela.
  Eles substituem o parágrafo solto de cima e o texto da tela vazia, que agora só diz "Nenhuma negociação ainda."
- **O título leva o seletor Abertas | Encerradas** (`Negociações` + `.seg`, 16/10/2026), como o título de Pipelines com os
  tipos: cada botão traz a contagem ("Abertas (3)"). Abertas mostra "Sua vez" e "Esperando"; Encerradas mostra "Trocas
  feitas" e "Sem troca" (as recusadas). A escolha fica lembrada (`tradetab`) e vai no endereço só quando é Encerradas
  (`#/negociacoes?situacao=encerradas`). Vazia: "Nenhuma negociação aberta ainda." ou "…encerrada ainda."
- **"+ Nova negociação"** (`.btn.ghost`, 36 px, na barra do lado final depois dos cards) abre o diálogo da busca pelo @
  ("Busca de pessoas", abaixo); o primeiro card diz que, quando ambos aceitam, a troca se encerra e as cartas passam a
  fazer parte das coleções dos novos donos, e o segundo cita o botão e o caminho pelo perfil ("Tenho interesse"). A
  negociação aberta sem cartas aparece na lista como "Sem cartas ainda", e o detalhe mostra "Nada ainda." com o
  "+ Pedir" e o "+ Oferecer".
- **Como as conversas do iPhone:** a foto da pessoa à esquerda (`.avatar.row`, 44 px), o nome, o endereço com a data,
  o que você recebe e entrega e a situação numa frase curta (`tradeLine`). O detalhe guarda a frase inteira.
- **À direita, o leque dos três itens que mais valem, dos dois lados** (`cover`, do servidor). Selado entra com a
  foto recortada (`img.pack`: inteira, com sombra, sem o fundo de carta).
- **Agrupada pela situação, não pela data:** Sua vez e Esperando (nas Abertas), Trocas feitas e Sem troca (nas
  Encerradas), como as caixas do Mail. O grupo já diz
  o estado, então a linha não tem chip de status nem "sua vez".
- Os textos da linha cabem em 320 px ao lado do leque: "recebe 0 (US$ 0,00)", sem a palavra "itens".

### Cartas (a aba da coleção)
- **A aba abre com dois cards de explicação** (`tipCard('cartas', …)` e `tipCard('cartas-cadastro', …)`, em `#cards-tip`,
  acima da barra de filtros) e o "+ Adicionar" (o mesmo menu das outras abas) numa barra do lado final (`.toolbar.addbar`), em 36 px, com o "Limpar filtros" ao lado.
  **A listagem é um bloco com cabeçalho** (`.panel.cardsblock`), como os selados: "Cartas", a quantidade numa pílula, as únicas
  ("277 únicas") e o total do que o filtro mostra à direita; a grade ou a tabela ficam dentro do bloco, e o
  `.blockhead` substitui a antiga linha "310 cartas · 277 únicas · US$ 153,56".
  O primeiro diz o que a aba guarda ("Aqui ficam todas as suas cartas de Lorcana.") e de onde as cartas vêm (aberturas
  de booster, cadastro de coleção ou à mão). O segundo, "Como cadastrar", tem três caminhos: "Adicionar único" (à mão), a
  pipeline de cadastro de coleção (várias de uma vez) e a pipeline de abertura (as cartas de um booster aberto, com o
  vídeo dos preços). No perfil de outra pessoa, um card só ("As cartas de Lorcana de @fulano.") e sem o botão.
- Com os dois cards abertos, a barra de filtros desce bastante no celular. Os ✕ resolvem (cada aba lembra o que foi
  fechado na sessão); se virar problema, o segundo card pode perder a linha da abertura.

### Listas (coleções para completar e decks)
- **A listagem das listas é um bloco com cabeçalho** (`.panel.tradegroup`): "Listas", a quantidade numa pílula e, à direita,
  o total "para completar" (a soma do que falta em cada lista, que conta duas vezes a carta que falta em duas listas
  compartilhadas); sem total quando nada falta. As linhas vão de ponta a ponta do bloco, com o ⠿ e a lixeira.
- **A aba abre com dois cards de explicação** (`tipCard('listas', …)` e `tipCard('listas-cadastro', …)`, agrupados) e o "+ Adicionar"
  (o mesmo menu dos Selados, com "Adicionar único" e "Adicionar múltiplos") na barra do lado final. O segundo, "Como cadastrar", diz os dois caminhos: à mão (criar a lista no
  botão e usar "Adicionar cartas" dentro dela) e pela pipeline de cadastro de coleção, associando as cartas a uma lista que
  já existe ou a uma nova (o campo "Adicionar as cartas a listas" do formulário da pipeline). Com mais de uma lista
  aparece um terceiro card, `tipCard('listas-ordem', …)`, com o aviso de arrastar pelo ⠿ para mudar a ordem (as exclusivas:
  a de cima pega as cartas primeiro); ele substitui a nota solta que ficava embaixo da lista.
  O primeiro só diz o que a aba guarda ("Aqui ficam seus decks e coleções.") e dá **exemplos de coleção do jogo em uso**
  (`Game.list_examples`, em `games.py`, que vai no `/api/meta`): Lorcana, "todas as Épicas, o set The First Chapter";
  Magic, "todas as Míticas, o set Foundations"; Pokémon, "todas as Ultra Raras, o set 151". Jogo novo precisa dos seus
  exemplos, com uma raridade e um set que existam no catálogo. As regras de reserva das cópias e da lista de procura
  saíram do texto da aba (o dono pediu o texto curto, 16/10/2026) e ficam na chave "Cartas livres para troca" do
  formulário da lista.
- **A terceira aba da Coleção** (`Cartas | Selados | Listas`). A visão geral usa as linhas das pipelines
  (`.runrow.listrow`): o leque das três cartas que mais valem, o nome (quebra em 320 px), o tipo ("Coleção ·
  exclusiva"), "5 de 15 · faltam 10", a barra de progresso e o "para completar" à direita.
- **Uma lista só, na ordem do dono** (sem grupos por tipo): a ordem decide quem pega as cópias entre as exclusivas. A
  alça ⠿ (`.draghandle`, `touch-action: none`) fica à esquerda, fora do link; o arraste é com pointer events (a linha
  segue o dedo com `transform` e troca de lugar no DOM ao passar a metade da vizinha) e as setas do teclado fazem o
  mesmo. O código é o `sortable(caixa, salvar)`, o mesmo da fila do Admin; durante o arraste, `caixa._dragging` impede
  o redesenho. Os eventos de mover e soltar vêm da janela: trocar a linha de lugar no DOM tira a captura do ponteiro, e o
  arraste parava na primeira troca (24/10/2026). Nota curta embaixo explica a ordem.
  A lixeira (`.listdel`, cinza, vermelha no hover) fica à direita, fora do link, e pede confirmação (o dono pediu
  excluir dali). Com ela, a coluna "para completar" espremia o nome em 320 px: até 480 px o valor desce para uma
  linha própria (`.svalm`) e a coluna some.
- **A página da lista é um carrinho** (o dono pediu, 14/10/2026: "procura carta e adiciona lá", depois de achar
  estranho o "Na lista | Todas as cartas" com tocar para pôr ou tirar). São duas telas com endereço próprio, para o
  "voltar" do celular funcionar: a lista (`#/colecao/listas/ID`) e "Adicionar cartas" (`…/ID/adicionar`).
  - o topo da lista: o título com os chips do tipo, a frase do que vale, dois cartões de número, os avisos do deck e
    a linha `.listcta` com "+ Adicionar cartas" (a ação principal; no celular, estica) e "Editar a lista" (`ghost`; o
    Excluir fica dentro, como nos Ajustes do iPhone). Antes o Editar era um `.linkbtn` no título, e o dono não achou.
    No perfil de outra pessoa, a mesma linha tem só "Copiar para as minhas listas" (`ghost`), que leva para a cópia,
    no seu perfil; o "Copiar o texto" do deck (área de transferência) mudou de nome para não confundir;
  - o topo de "Adicionar cartas": "← nome da lista", o título e "Ver a lista (N)" à direita (o contador do carrinho),
    com uma frase do que as cores e o ✓ querem dizer;
  - a barra `.filters.listfilters` (gruda no topo): a busca, a ordem, `Grade | Lista` (a mesma escolha da coleção,
    `F.view`) e o funil (fechado ao abrir: no celular, aberto, ele empurrava as cartas para fora da tela), com o set,
    a raridade, "Tenho e falta", as tintas e, só em "Adicionar cartas", as cópias do deck e o campo de colar a lista.
    Ela nasce uma vez por tela (`#list-filters`); o topo e as cartas são `patch()` à parte, senão a atualização
    apagaria o que se digitou;
  - a linha do resultado: a contagem com "Limpar filtros" junto e um botão só, com a quantidade: "Remover todas (N)"
    (`ghost`) na lista, "Adicionar todas (N)" na busca. Sem resultado, sem botão;
  - as cartas: coloridas as que você tem, apagadas e sem cor as que faltam (`.tile.missing`, o mesmo da coleção; na
    tabela, `tr.off`), com o mesmo critério do filtro "Só as que tenho". Na busca, o ✓ verde (`.lmark.on`) marca as que
    já estão na lista. A pílula (`.lpill`) só aparece quando diz algo: "2/4" no deck e "em outra lista";
  - **tocar abre o detalhe** (o dono pediu), e a chave da lista no detalhe põe ou tira. Por isso não há "i" nem
    toque que muda a lista direto;
  - na busca, sem busca nem filtro, nada de catálogo inteiro: a página pede um, e o servidor responde `need_filter`
    e recusa o "Adicionar todas". A lista nova abre direto em "Adicionar cartas".
- **Três estados da carta numa lista: tem, em outra lista, falta** (o dono pediu, 19/10/2026, depois de um deck mostrar
  como "faltando" cartas que ele tinha na coleção: duas listas exclusivas pediam a mesma cópia, e a de cima na ordem
  ficou com ela). O estado vem de `lists.plan` (`Plan.busy`: lista → carta → {outra lista: cópias}) e chega como `busy` e
  `busy_in` em cada carta e em cada lista.
  - **Tem:** a cópia completa a lista (como antes: colorida; no deck, "1/1").
  - **Em outra lista:** o dono tem a carta, mas a cópia é de outra lista exclusiva. A carta fica em **preto e branco** (menos
    apagada que a que falta) **com a borda tracejada laranja** e a pílula com cadeado "🔒 em Moxfield" (`.tile.busy`,
    `.lpill.busy`; o dono pediu a carta sem cor em 19/10/2026, e a borda é o que a separa da que falta). **No modo Lista
    (tabela) vale o mesmo da grade**: miniatura em preto e branco com a bordinha tracejada (`tr.busy .cthumb img`), sem faixa
    lateral. A coluna dos estados tem 180 px e o nome da lista trunca com reticências. No deck, "2/4" continua e a pílula do
    cadeado diz de quem são as outras cópias.
  - **Falta:** o dono não tem. Apagada e sem cor, como antes (`.tile.missing`).
  - **A barra** (`listBar`, `.bar.stack`) tem três trechos: o que tem (azul), o que está em outra lista (**laranja listrado**,
    `--busy`) e o que falta (vazio). O texto diz o mesmo e **só chama de "falta" o que o dono não tem**: "3 de 9 · 🔒 4 em
    Moxfield · faltam 2" (visão geral e cartão "Tenho"/"Deck"). Na página da lista, os avisos ficam **no topo** (abaixo do título, antes dos cartões de número), no padrão dos cards de informação
    (`.tipcard.alert`: ícone de aviso, título em negrito e o texto, com o véu da cor de aviso como o `.viewbanner`, e **sem ✕**,
    porque é o estado de agora e não uma dica que se dispensa). O de cartas em outra lista diz "4 cartas estão com outra lista",
    explica que, entre listas **exclusivas** (em negrito, a palavra do formulário "Cópias") a de cima na ordem fica com a cópia, e
    leva para mudar a ordem. A regra do deck ("O deck tem 9 cartas: o mínimo é 60.") foi para o mesmo formato (o começo vira o
    título); vários avisos ficam num `.tipgroup`.
  - **Fontes** (pesquisa antes de desenhar, como o projeto pede): a HIG de cor e acessibilidade diz para **não usar só a cor**
    para diferenciar objetos ou estados: dar a mesma informação por texto ou forma, e testar em escala de cinza
    (<https://developer.apple.com/help/app-store-connect/manage-app-accessibility/differentiate-without-color-alone-evaluation-criteria>);
    por isso o estado tem o texto da pílula, o cadeado, o contorno tracejado e a listra, além do laranja. Sobre a barra, a HIG de
    indicadores de progresso (<https://developer.apple.com/design/human-interface-guidelines/progress-indicators>): a barra
    determinada mostra quanto já foi concluído e deve ser fiel ao que reporta.
  - **Cor:** `--busy` (laranja do sistema: `rgb(196 98 0)` no claro, `rgb(255 159 10)` no escuro, para ter contraste no vidro).
    Uma cor só para este sentido; não reaproveita `--s-spent` (o gasto dos gráficos).
  - **Armadilha:** a barra **não pode se chamar `.seg`**: `.seg` já é o controle segmentado (vidro, borda e `padding: 3px`), que
    deixava a altura do trecho em 0. Por isso é `.bar.stack`.
- **O cadeado** (`LOCK`, desenho próprio de traço) marca a cópia reservada: na pílula da quantidade da sua grade, nas
  cópias do detalhe ("Reservada para Deck do Jafar · Liberar para troca") e, na coleção de outra pessoa, no lugar
  do "Tenho interesse" ("Reservada", em texto cinza, sem cara de botão).
- **Quem tem o que falta** fica no fim da página, em grupos por pessoa ("@amiga tem 7 cartas que faltam · US$ 406"),
  em linhas com a carta, o subtítulo, o número e "Pedir" (`.btn.ghost.small`, repete por linha). Na lista de outra
  pessoa, o mesmo grupo vira "Você tem", com "Oferecer".
- **O formulário da lista** (diálogo): o nome e dois seletores com rótulo e uma frase embaixo que muda com a escolha
  (`.formgroup`): Tipo (só ao criar) e Cópias (`Compartilhadas | Exclusivas`; o deck nasce exclusivo). Sem chave de
  visibilidade: a lista tem a da conta, e uma nota curta diz isso.
- **O filtro "Lista" da coleção** fica no funil e usa sempre as listas de quem olha (`S.myLists`), também no perfil de
  outra pessoa. É um botão (`.fieldbtn`, a cara do select, com o ">" no fim) que mostra "Todas as listas", o nome da lista ou "2 listas"
  e abre o diálogo "Escolher listas" (abaixo): dá para marcar mais de uma, e a coleção mostra as cartas que estão em alguma delas
  (`lista=1,3` no endereço).
- **No detalhe da carta** (20/10/2026, pedido do dono: "é o exemplar que fica alocado em um deck"), as listas ficam no
  **exemplar**, não na referência: o grupo "Listas" tem uma linha por lista sua, com o nome e a chave (`.switch`) que diz
  se ESTE exemplar fica nela (`copyLists`). A referência não mostra listas, nem no perfil de outra pessoa. Aberto pela
  página de uma lista (`openFrom`), o detalhe ganha só o grupo "Na lista “nome”", com o `.stepper` do deck (− 2 de 4 +) ou
  "Tirar"/"Pôr na lista" da coleção: é o controle da lista de onde a pessoa veio, e o único lugar para mudar a quantidade
  de uma carta. Uma chave por lista é mais clara que um seletor "+ Adicionar a uma lista".

### Card de explicação da tela (`tipCard`, 16/10/2026)
O texto que explica para que serve uma tela (e como encher) fica em cards, nunca solto no meio da página. É o padrão
de todas as telas: o primeiro foi a aba Selados, e as outras (Listas, Estatísticas...) seguem o mesmo.
- **Uma explicação, um card:** `tipCard(id, título, ...linhas)` devolve o card (ou `''` se já foi fechado). Duas
  explicações diferentes na mesma tela (o que a aba guarda, e como cadastrar) são **dois cards, agrupados** em
  `tipGroup(card, card)`, com 8 px entre eles, e não um card com seções: cada um tem o seu "i" e o seu ✕, e fechar
  um não fecha o outro. O dono pediu assim em 16/10/2026, depois de uma versão com divisor e título dos passos dentro
  do mesmo card. Ponha o resultado num container com `patch()`, antes da barra de ações da tela. O `id` é único por
  card (`lacrados`, `lacrados-cadastro`), e o HTML das linhas você escapa.
- **O que tem cada card:** o ícone "i" à esquerda, o título curto em negrito (16 px), uma ou duas linhas de texto e
  o ✕ no canto de cima à direita. É o `TipView` em linha da Apple: tem o botão de fechar no canto, e a Apple prefere
  a dica em linha à que cobre a tela.
- **Todo o texto informativo é igual:** 15 px, cinza (`--muted`), em todos os cards. Só o título é negrito, e só o
  link tem cor.
- **O que diz:** para que serve a tela, ou como as coisas chegam nela, no imperativo, com o caminho primeiro e o
  objetivo no fim ("Use a pipeline… para cadastrar vários de uma vez."), sem negrito. Nada de fonte de preço nem de
  detalhe técnico. Em perfil de outra pessoa, um card só, que diz o que a tela mostra. Nomes de botão e de opção no
  texto não quebram no meio (`&nbsp;`). Um parágrafo de cinco linhas no celular foi reprovado pelo dono.
- **Fechar:** o ✕ guarda `cardline:tip:<id>` no `localStorage` (pelo `store`): fecha de vez neste navegador, mesmo
  depois de fechá-lo e abrir de novo, e só volta se a pessoa limpar os dados do site. Antes ficava no
  `sessionStorage`, e o dono reprovou: o card voltava toda vez que o navegador abria. O card some com um desvanecer
  de 0,2 s, e o grupo some junto quando fecha o último.
- **Aparência:** o vidro puro do painel (`.panel`: mesmo fundo, raio de 28 px, sombra e desfoque), sem véu de cor. O
  aviso de perfil de outra pessoa (`.viewbanner`) é o único card com o véu da cor do destaque, porque diz em que modo
  a pessoa está olhando. Um card de explicação com véu parecia outro fundo ao lado das listas (o dono notou em
  16/10/2026). O ✕ é um glifo plano de 22 px com a área de toque de 44 pt, sem lente (nada de vidro sobre vidro).
- **Ação citada no texto vira link:** se o texto fala de uma opção da tela ("Adicionar único, no botão logo abaixo"), o
  nome dela é um link que faz o mesmo (`data-sealed-add` abre o diálogo de adicionar).

### Busca de pessoas pelo @ (`personSearch`, 16/10/2026)
O diálogo "Nova negociação" procura a pessoa enquanto você digita: uma caixa de busca com as sugestões embaixo, como a
busca de carta do "Adicionar carta" (`.pickcards`).
- **Cada sugestão** é uma linha: a foto (`.avatar.row`, 44 px; a inicial, sem foto), o nome em negrito e, embaixo, em
  cinza, "@endereço · N cartas · N selados". Escolher uma troca a busca pela pessoa escolhida, com "Escolher outra", e
  liga o principal "Abrir negociação", que já aparece desabilitado desde o começo. O Enter escolhe a primeira sugestão.
- **Quando busca:** a partir de duas letras (o @ não conta), 250 ms depois da última tecla; respostas atrasadas são
  descartadas. Sem resultado: "Ninguém encontrado. Só aparecem perfis abertos ou compartilhados com você."
- **Apple (HIG, Searching):** "offer predictive search suggestions while they're typing, you can help people search
  faster and type less". A mesma página manda pensar na privacidade antes de mostrar histórico; por isso a busca não
  guarda nem mostra as pessoas que você já procurou.
- **Privacidade:** a busca só acha perfil público ou compartilhado com quem busca, só pelo começo do endereço e a
  partir de duas letras, até seis por vez (veja `docs/decisoes.md`, "Nova negociação pelo @").

### O botão de informação ("i" + popover)
- **Para que serve:** a explicação curta que hoje ficaria numa nota `.kvnote` embaixo do grupo, e que a pessoa só lê
  uma vez. O "i" (`infoBtn(texto)`) vai depois do rótulo da linha ou do título do grupo; tocar nele abre o popover
  (`.infopop`) logo abaixo dele. No menu da foto: "Perfil público", "Compartilhado com", "Preferências", "Plano" e "Excluir minha conta".
  Nos formulários: "Cartas livres para troca" (nova lista), "Produto" e "Pago, cada" (adicionar selado) e "Compras"
  (detalhe do selado). Na nova pipeline, os títulos de texto fixo do cadastro: "Sets das cartas" e "Como foi
  gravado". Como o `index.html` é estático, o texto fica no atributo `data-infotext` do título e o `app.js` põe o "i"
  ao lado (`.rowtitle`). As opções cujo texto muda com o estado (narração, IA, overlay, parceiros) seguem com o texto à vista. `formSwitch(id, rótulo, ligado, desligado, info)` e `paidRow(…, info)` já recebem o texto; o rótulo
  e o "i" ficam lado a lado (`.kv .k:has(.infobtn)`), e o rótulo curto ("Cartas livres para troca") evita o "i" descer.
- **O que fica à vista:** o que muda com a escolha e precisa ser lido na hora (o rodapé dos formulários). Aviso
  costuma ir em alerta, porque o popover some com um toque fora; a exclusão da conta vai no "i" por decisão do dono
  (16/10/2026), e o diálogo de confirmação repete tudo o que ela apaga.
- **Plano grátis (menu da foto):** o uso de cada limite aparece na própria tela, uma linha por limite ("Aberturas de
  booster hoje, 1 de 2") com a `.bar` embaixo, que fica vermelha quando acaba (`usageRow`). São os quatro limites do
  dia e as listas de cartas. O "i" do Plano só diz que o limite volta à meia-noite. O uso se atualiza ao abrir o menu.
  O Premium e o administrador não têm barras (sem limite).
- **Como se comporta (HIG, Popovers):** abre colado ao botão (para cima quando falta espaço embaixo), sem seta (a seta de losango ficou estranha e o dono
  mandou tirar, 16/10/2026); um popover por vez (abrir outro fecha o
  aberto); fecha com um toque fora e com Esc (que fecha só ele, e o diálogo fica); texto de uma ou duas frases, sem
  botão de fechar; o texto de uma chave que muda (Público/Privado) se atualiza com o popover aberto.
- **Aparência (do dono, 16/10/2026):** translúcido como o aviso de "Perfil de outra pessoa" (`.viewbanner`) e abre e
  fecha como bolha: cresce de 50% passando um pouco de 100% (`cubic-bezier(.34, 1.56, .64, 1)`, 0,34 s) e encolhe em
  0,16 s, saindo do ponto do "i" (`--ax`). Sem fundo: só o desfoque (20 px), a borda acesa e a sombra de vidro.
  **Ele é um popover nativo** (`popover="manual"` + `showPopover()`, na camada superior): dentro do `<dialog>`, que
  já tem `backdrop-filter`, o desfoque do filho não agia e o texto de baixo aparecia nítido. Fecha ao rolar.
  Ícone de 20 px (círculo com o "i", traço de 1,6 px, cinza; na cor do texto no hover e aberto) com a
  área de toque de 44 pt (`::after` com `inset: -12px`). Tem até 300 px e fica sempre dentro da tela.
- **O que não veio da Apple:** a HIG só descreve o botão de ajuda do macOS ("?", que abre a documentação) e as dicas
  (Tips) em popover ou em linha. O "i" é a nossa leitura: um botão de informação que abre um popover. No celular, a
  HIG pede para evitar popover em tela compacta (e usar uma folha); mantivemos o popover porque o texto é de uma
  frase e a folha, sobre um diálogo, seria uma tela sobre outra. Confira no aparelho.

### Ajustes da conta (o menu da foto)
- **Como os Ajustes do iPhone:** o topo centralizado (a foto de 80 px com o selo da câmera, o nome, o e-mail e
  "Trocar a foto") e, embaixo, grupos `.kv` com título (`kvHead`) e uma nota curta depois (`setNote`, `.kvnote`).
- **Cada linha:** `setRow(rótulo, valor)`, com o rótulo à esquerda e o valor ou o controle à direita, sempre: a chave,
  o seletor, o link cinza ou o "Remover". Não ponha a explicação embaixo do rótulo: ela vai na nota do grupo.
- **O que é parecido fica junto:** a chave "Perfil público" e a lista de quem vê ficam lado a lado (Perfil e Compartilhado com);
  o plano, o Admin e "Sair" ficam em Conta. "Excluir minha conta" fica sozinho, por último.
- **Formulário dentro do grupo** (`.kvform`): o campo e um `.btn.ghost small`. Abaixo de 140 px de campo, o botão
  desce.
- **Booleano é chave, escolha é seletor.** As duas ficam à direita da linha, do mesmo jeito. A chave ligada é verde
  (`--on`); o seletor marcado é a lente neutra. Os formulários dos diálogos seguem o mesmo jeito (veja "Campos e formulários").
- **Tokens de acesso** (04/12/2026): o grupo entre as Preferências e a Conta. Cada token é uma linha (o nome e, embaixo,
  o escopo, a validade e o último uso; "Revogar" à direita, que não desce no celular). O `.kvform` cria (o nome, a validade no
  seletor e "Criar"), e o token novo aparece uma vez, acima do formulário, num `code` com "Copiar".
  No diário do bichinho (`petDiaryHtml`), a linha gravada por uma ação do token leva o terminal de 14 px (`PET_API_ICON`)
  antes da hora, na cor dela: discreto, sem selo nem cor de destaque.
- **Sem a cor do destaque no menu:** links de valor são cinza, o selo da câmera é neutro e "Compartilhar" é
  `ghost`. Nenhuma ação ali é a principal da página.

### Painel do administrador
- **Os números nos cartões das Estatísticas** (`.stats` com `statCard(rótulo, número, detalhe)`): um padrão só para
  número solto no app inteiro (Estatísticas, Admin, negociação). O dono preferiu os cartões separados a um painel
  único com os números dentro (14/10/2026). No celular são sempre duas colunas, até 320 px, onde o número desce para
  18 px para "−R$ 579,10" caber numa linha.
- **As contas como linhas** (`.runrow.userrow`): a foto, o nome, o e-mail, os números e o uso de hoje; o plano e a
  ação à direita. No celular, o plano e a ação descem para baixo dos dados, para o e-mail caber inteiro.
- **A ação da linha:** "Tornar Premium" é `.btn.ghost small` (repete por linha); "Voltar ao grátis" é `.linkbtn`.
- **Os modelos do vídeo realista** (03/11/2026): a seção depois dos vídeos dos parceiros (veja "Deck: a imagem e o vídeo").
- **A fila** (`#/admin/fila`, sub-aba entre Painel e Sets, 24/10/2026, pedido do dono): dois blocos `.panel.tradegroup`,
  "Rodando" e "Na fila", com as linhas das listas (`.listrows`, `.runrow.queuerow`): a foto da conta no lugar do leque,
  "Cadastro #12", "@nome · jogo · entrou/começou" e, rodando, a barra com o passo. Na fila, a alça ⠿ à esquerda (o
  mesmo `sortable` das listas, a referência do HIG já anotada lá) e "Tirar" (`.linkbtn`, não apaga nada) à direita;
  rodando, "Parar" (`.btn.ghost.small.danger`, perde o passo em andamento). As duas ações pedem confirmação no `ask()`.
  A página se atualiza a cada 2 s com algo na fila, sem redesenhar no meio do arraste.

### Detalhes (carta, selado)
- Chave e valor em lista agrupada, como os Ajustes do iOS: `<dl class="kv">` com `kv(rótulo, valor, destacar)`. O
  rótulo fica à esquerda, apagado, e o valor à direita, com uma linha fina entre os itens.
- Grupos com título (`kvHead`), como "Preço de hoje", "Cópias" e "Compras".
- No computador a arte fica à esquerda; no celular, em cima. Depois vêm os grupos, o gráfico e a lista de
  cópias ou compras, com Editar e Remover (`.linkbtn`).

### Corrigir o reconhecimento (cartas, boosters, produtos)
- A Apple pede **correção guiada** antes da livre (HIG Machine learning, "Corrections"): primeiro as sugestões, depois
  a busca. Na pipeline, Editar carta abre o mesmo "É outra carta? Trocar" da edição de uma cópia, com as sugestões
  no topo (`.pickcards`, título "Sugestões") e a busca do catálogo embaixo.
- **Poucas sugestões, a mais provável primeiro, cada uma com o porquê** ("Multiple options" e "Attribution"): até 5,
  na ordem o número que a IA leu, a mesma carta em outra versão do set, a mesma carta em outro set e as outras
  parecidas que o reconhecimento viu. O porquê é uma frase, nunca um número de confiança ("Confidence": traduza a
  confiança em conceitos que a pessoa entende).
- **Corrigir a correção:** "Voltar à reconhecida" desfaz a troca antes de salvar.
- O grupo abre sozinho só quando a IA discordou da carta, e aí a busca não abre o teclado.
- **Sugestão de foil** (detecção de foil): usa a mesma seção Para conferir, com o recorte, "Parece foil: nome", o botão
  secundário "Marcar como foil" e o `linkbtn` "Não é". A carta já está na pipeline; a sugestão só pede a confirmação. A chave
  que liga o passo é um `.switchrow` na seção `.runsets` "Foil", como as listas do cadastro.
- **Carta não identificada** (21/10/2026; o lugar mudou em 23/10/2026, pedido do dono): a carta que o reconhecimento viu sem
  firmar, num cadastro (no vídeo ou na foto), fica em **Para conferir**, com o palpite: "Carta não identificada", "Pode ser" a
  sugestão mais provável, **Escolher** e **Descartar** (que manda direto para Descartadas, sem escolher antes), e o instante
  dela no vídeo (o ▶ leva ao original, `seekLine`). As não identificadas vêm primeiro, na ordem do vídeo, e depois o resto
  (a carta que falta num booster, o selado que não é booster). Até 23/10 elas entravam no meio da lista de cartas, no lugar
  delas no vídeo; o dono preferiu a lista de cartas só com as identificadas e todos os palpites juntos. Escolher abre o molde
  de Escolher (abaixo), com as sugestões na ordem do mais provável e o porquê em frase ("Pelo título lido do vídeo",
  "Parecida com o recorte do vídeo").
- **Para conferir** (um grupo `.listgroup`, desde 22/10/2026): com confiança baixa, a Apple pede que a pessoa confirme antes de usar o resultado
  ("Confidence"). Um painel no topo da lista, com o recorte (ou "?"), o que aconteceu numa frase ("Falta uma carta
  comum", a sugestão de foil, o selado que não é booster) e **Escolher** / **Descartar**. Escolher abre o mesmo molde da troca: sugestões e
  busca, e o principal "Incluir na pipeline" só habilita com uma carta escolhida. Com uma sugestão só, numa foto,
  ela já vem escolhida ("select the first option by default"). A sugestão escolhida tem o contorno na cor do texto,
  sem cor de destaque. O descartado vai para "Descartados", com Restaurar.
- **Sets das cartas** (`.runsets`, na pipeline de abertura e de selados; o cadastro usa o campo e o diálogo de "Editor de sets"): os mesmos chips do formulário de nova pipeline (`.setchip`, com ✕) e
  o "+ Adicionar set" num select; os sets que apareceram de leve ficam embaixo, como "Para conferir", com
  **Incluir**. Mudar pede confirmação (`ask`) só quando há correções nas cartas que se perderiam.
- **Qual é este selado?** (selado da foto que não é booster): o recorte ao lado da foto oficial do escolhido, para
  comparar; as sugestões; e as linhas Set e Produto do "Adicionar selado" como escolha livre. A sugestão mais
  parecida já vem escolhida, e mexer no set ou no produto desmarca a sugestão.

### Imagens
- Foto de selado sempre por `sealedImg(src)`. O servidor recorta o fundo branco do TCGplayer
  (`/lacrados/<produto>_<largura>.webp`, `sealed.cutout`) e a página põe só uma sombra (`drop-shadow`). Não use
  fundo branco nem moldura em volta. A foto original fica de reserva se o recorte falhar.
- As fotos são altas (um booster tem 200×336): a miniatura é retangular (64×88), nunca um quadrado que as esmague.

- **Ícone do app no celular:** o manifesto tem os ícones "any" (a arte com o fundo escuro) e os "maskable"
  (`icon-maskable-*.png`): fundo até a borda e as cartas num quadrado de 60% no meio, dentro da zona segura (o
  círculo de 80%). Sem o "maskable", o Android encolhe o ícone dentro de um círculo branco. Os dois saem do
  `scripts/make_brand.py`.

### O Início: feed, rankings e perfil (24/10/2026, pedido do dono)
A aba Estatísticas virou o **Início**, a primeira aba e onde a página abre. O título leva o seletor **Feed | Rankings |
Bichinho | Seus números** (`#home-tabs`; o Bichinho entrou em 10/11/2026 e tem a seção dele, "O bichinho"; com quatro
opções, no celular de até 359 px a última vira "Números", para o seletor não cortar); "Seus números" são as Estatísticas, com o seletor delas numa segunda linha (`.toolbar.stattabs`).
No perfil de outra pessoa o título vira "Perfil" e o seletor, **Atividade | Números** (os rankings são só do seu Início).
- **O card de uma pipeline é um story** (`storyCard()`, pedido do dono, 25/10/2026: "dar mais foco no conteúdo,
  semelhante a um Reels/Shorts/TikTok"; a primeira versão, com a capa e as colunas de números embaixo, ocupava espaço
  demais). Em pé (2:3, até 680 px de altura), sobre a superfície escura de mídia (`--story-bg`, igual nos dois temas, como
  o vídeo), com o conteúdo ocupando o card e o resto por cima: em cima, a foto, o nome, "@endereço · há 2 h", o contador
  "1/12" e o ícone do jogo, sobre um degradê; embaixo, o título (até duas linhas) e uma linha de números ("Pago … · Saiu …
  (+…)"); à direita, a coluna de ações (`.rail`): o 🔥, "›" (abre a pipeline) e "▶" (vai ao vídeo das redes, se houver).
  - **O conteúdo é um carrossel** (`.slides`, `scroll-snap`): as cartas da que mais vale para a que menos vale (a primeira
    é a do meio do leque), até 24 e um slide "+N cartas" que abre a pipeline; o vídeo das redes, quando publicado, é o
    último slide. Cada carta é a imagem de referência em 2,5D, como as da capa do vídeo (`.c3d`: a espessura nas sombras
    de baixo e da direita, o meio mais claro, a borda acesa, o balanço lento e o reflexo que passa; na foil, com as cores
    do arco-íris). Só o slide à vista anima (`.live`), e tudo para com o "reduzir movimento". Embaixo da carta, o nome, o
    preço e o "Tenho interesse" (`ghost small`), que põe aquele exemplar na negociação com o dono; já na negociação, vira
    "✓ Na negociação" (link); reservado numa lista, "Reservada" (texto); a sua carta ou a que já saiu da coleção, nada.
  - **O redesenho volta ao mesmo slide** (`S.slideAt`, `syncStories()`): o polling e a reação redesenham o feed. Com um
    vídeo das redes tocando, o feed não se redesenha (pararia o vídeo). No computador, setas ‹ › aparecem no hover.
  - **O vídeo nas redes** (`netMedia()`), no último slide: a capa do vídeo com o play redondo no meio e a pílula
    "Assistir no YouTube" no canto (`.netplay`); o toque troca pelo player da rede, que ocupa o slide e esconde o que vai
    por cima (o player tem os controles dele). Com mais de uma rede, botões `ghost small` ("▶ Instagram") em cima. Na
    pipeline, a linha "Onde assistir" com o seletor Aqui | YouTube | Instagram | TikTok, que desce para a linha de baixo
    quando não cabe (320 px); fora do story, o player fica na proporção da capa (em pé, até 360 px de largura).
  - **A carta abre o detalhe da coleção ali mesmo, no Início** (`openOwnerCard()`, pedido do dono, 26/10/2026: "era pra ser
    o mesmo existente na coleção"): o mesmo `openCard()`, com o leque dos exemplares da pessoa daquela carta e já no
    exemplar daquela pipeline. Enquanto ele está aberto, a página olha a coleção de quem publicou, só para ver (como no
    perfil dela), e o jogo da carta; o polling não redesenha a página, e fechar devolve tudo (`restoreOwnerCard()`). Os links
    do detalhe para a pipeline vão para o endereço da pessoa (`ownerLink()`). Um detalhe próprio do feed, feito antes,
    foi reprovado: o detalhe da carta é um só no app.
  - **Os comentários** (`talkBtn`, `bubbles`): o 💬 com a contagem fica na coluna, embaixo do 🔥, e abre o diálogo com a lista
    (a foto, o nome, "@endereço · há 2 min" e o texto; "Apagar" em vermelho para quem pode) e o campo com "Enviar" (a ação
    principal). Por cima do story fica **a bolinha dos comentários** (`chatHead()`, pedido do dono, 26/10/2026, no lugar
    dos balões que subiam e ficaram ruins): a foto de quem comentou num círculo, e a fala ao lado num
    balão escuro de até duas linhas, trocando para o próximo comentário a cada 6 s, para dar tempo de
    ler. A pessoa arrasta a bolinha (o dedo ou o mouse) e, ao soltar, ela gruda na borda esquerda ou direita (do lado
    direito, a fala fica à esquerda dela), na altura em que foi solta, fora do topo e do rodapé; o lugar vale para todos os
    cards e fica guardado neste aparelho (é conveniência de quem olha). Tocar abre os comentários. É a cabeça de conversa
    do Messenger e as fotos de quem reagiu que passam nos Reels do Instagram (janeiro de 2025).
    **O movimento** (pedido do dono, 27/10/2026: "a linha branca ao redor do círculo não combina" e "tá muito travado"):
    sem a borda clara, só um anel fino de vidro (`0 0 0 1px` branco a 16%) e a sombra. Parada, a bolinha boia 4 px para
    cima e para baixo (4,2 s). No arraste, a foto cresce um pouco e a fala some; ao soltar, a bolinha desliza até a borda
    com uma mola (`cubic-bezier(.34, 1.56, .64, 1)`, a mesma do 🔥), e o lado sai de onde ela estaria com o embalo do dedo
    (dá para jogá-la para o outro lado). A troca do lado mantém a foto no lugar (só a fala passa para o outro lado dela),
    porque `left` para `right` não anima. O limite do arraste é o da foto, não o da bolinha com a fala: antes, com um
    comentário comprido, ela não passava do meio. Na troca de comentário, a foto nova entra com um pulo e a fala desliza
    de dentro da bolinha, um pouco depois. Com o "reduzir movimento", nada disso anima.
  - **O 🔥 acende** no toque (`.ignite`): cresce, brilha em laranja, balança e assenta, com um anel de calor que se abre
    atrás. Toca uma vez, só ao ligar.
  - **O marco da coleção** (`milestoneStory()`): o mesmo story, com um slide só: ao fundo, as nove cartas que mais valem da
    pessoa, em 2,5D, inclinadas e escurecidas, cada uma balançando no seu ritmo (pedido do dono, 27/10/2026: "tá tudo
    mexendo junto"; `sway()` dá a duração e o começo de cada uma, e o "reduzir movimento" para o monte); na frente, "Valor da coleção" em caixa alta, o número grande, a
    linha dos últimos dias com a área e a linha tracejada do marco, e o último ponto embaixo.
  - **A lista que avançou** (`listStory()`, pedido do dono, 26/10/2026: "no padrão do marco da coleção"): o mesmo story do
    marco, com "Coleção “Nome”" (ou "Deck") em caixa alta, a porcentagem grande ("Completa" em 100%), a barra do progresso
    e "11 de 20 cartas", sobre um monte de até nove cartas da lista: as que a pessoa tem primeiro e, apagadas em cinza, as
    que faltam. Em cima da porcentagem, o leque das cartas da lista que a pessoa já tem e que mais valem (até três, como a
    capa da pipeline, `listFront()`; pedido do dono, 27/10/2026), em 2,5D e sem o escurecido do fundo. As imagens do monte carregam na hora (com `loading="lazy"`, giradas e fora da borda, não carregavam).
  - Os cards sem mídia (a troca) continuam um `.panel`, com o 💬 e o 🔥 no fim da linha de quem.
- **A troca concluída** (`.fctrade`): as duas pessoas lado a lado, cada uma com "Fulano entregou", o leque do que
  entregou, o total e os nomes (até três, depois "e mais N"). "Ver a troca" só aparece para quem participou.
- **A reação é um botão que alterna** (`.react`, com `aria-pressed`): o 🔥 apagado (cinza) e, marcado, aceso e um pouco
  maior, com o número embaixo. Pela Apple (HIG Toggles), o botão que alterna muda a aparência e não depende só da cor
  (aqui, a cor e o tamanho). Fica à direita, como as ações dos vídeos curtos. Responde na hora e volta se o servidor
  recusar. A primeira reação de cada pessoa avisa o dono no sino.
- **O cartão "Você"** (`.youcard`) no topo do feed: "N seguidores · N seguindo" (abre o diálogo Seguir), a sua posição
  no valor entre quem você segue, os selos de campeão e "Seus números ›". O valor saiu do feed (pedido do dono,
  27/10/2026): o feed é de quem você segue, e o seu valor fica em Seus números.
- **O valor da coleção do jogo** fica no topo de Seus números (`renderHomeValue()`, `#home-value`, acima do seletor
  Coleção · Selados · Aberturas · Redes, porque soma cartas e selados): o rótulo em caixa alta, como o `statCard`, a
  mudança em 7 dias em `--up`/`--down` e uma **linha pequena sem eixos** (`sparkline()`, 120×40, `--s-now` com a área do
  `areaUnder` e o ponto de hoje). A linha sem eixos é a da lista de ações do iPhone: mostra a tendência, e o número fica
  ao lado. A Apple (HIG Charting data) aceita o gráfico simples "para olhar de relance" e pede o tamanho de acordo com a
  função; o gráfico completo vem mais abaixo. Como o topo soma os selados, o cartão da aba Coleção se chama **Valor das
  cartas**.
- **O perfil de outra pessoa** (`.profilecard`): a foto de 64 px, o nome, "@endereço · segue você", os números de quem
  segue, os selos de campeão (`.kindchip.champ`) e o **Seguir** como a ação principal da tela (`.btn`, a única com cor).
  Seguindo, ele vira "Seguindo" (`ghost`); no perfil privado, "Pedido enviado". Desfazer pede confirmação no `ask()`. No
  celular de até 420 px, o botão desce e ocupa a linha.
- **Pedidos para seguir** e **Quem seguir** são blocos com linhas (`.panel.tradegroup` com `.listrows`), a ação no fim da
  linha (`.rowacts`): "Aceitar" (`ghost small`, repete por linha) e "Recusar" (`.linkbtn`). O diálogo **Seguir** (o número
  de seguidores) tem o seletor Seguidores | Seguindo, as linhas com "Remover" ou "Deixar de seguir" (texto) e a busca pelo @
  (`personSearch`), que abre o perfil.
- **Os rankings**: a chave "Aparecer nos rankings" fica no menu da foto, em Perfil (pedido do dono, 25/10/2026: é um
  ajuste da conta, como "Perfil público"); desligada, o topo dos Rankings tem uma nota com "Mudar no perfil", que abre o
  menu. Depois vêm o seletor Seguindo | Todos e um bloco por ranking (`.panel.tradegroup.rankboard`): o título, o período numa pílula ("este mês") e
  as linhas com a posição, a foto, o nome e o número à direita. A sua linha diz "Você", tem um fundo raso e, com a chave desligada,
  "só você vê"; fora do top 10, ela vem depois de um "⋯". No computador, dois rankings por linha.
- **No computador o feed é uma coluna de até 680 px**, centrada: a capa do vídeo na largura toda (1200 px) ocupava a tela.
- **Cada pedaço da linha de baixo é um `<span>`** (o ranking da sorte tem três): os spans não quebram, e um texto só
  ("3 boosters · pagou … · saiu …") saía do bloco no celular.

### Estatísticas (por tipo, 16/10/2026)
- **O título leva o seletor** `Coleção | Selados | Aberturas | Redes` (`Estatísticas` + `.seg`, como os tipos em Pipelines),
  e cada tipo mostra só o que é dele: **Coleção** (os números da coleção e o valor por data), **Selados** (o painel dos
  selados), **Aberturas** (investido, resultado, aberturas com valor pago, gasto vs valor e valor médio do booster) e
  **Redes** (visualizações por dia de publicação e por data). Cada bloco leva `data-stat="tipo"` e o JS esconde os dos
  outros (`renderStatTabs`); os gráficos desenham quando o bloco aparece (o `ResizeObserver` de cada um). A escolha fica
  lembrada (`stattab`) e vai no endereço, `?tipo=`, só quando não é Coleção.
- **Um card de explicação por tipo** (`tipCard('estat-…')`, em `#stats-tip`): o que a aba mostra e o que entra na conta
  (as aberturas só com valor pago; o TikTok à mão).
- **A barra de atualizar é uma só** (`.toolbar.addbar.updatebar`, depois do card): o texto da última atualização à
  esquerda (preços e cotação, ou a hora da leitura das redes), o status da tarefa e o limite do plano, e o botão no lado
  final, `.btn.ghost` de 36 px, sempre no mesmo lugar. Nos três primeiros tipos o botão é "↻ Atualizar preços"; em Redes,
  "↻ Atualizar números" (e a barra some sem rede conectada nem vídeo postado). Antes eram dois botões pequenos, um no topo
  e outro dentro do card das redes.

### Gráficos
- Os de linha usam `timeChart()`. A série principal ganha uma área em degradê (`areaUnder()`, com id fixo por
  gráfico e série), linha de 2,5 px, pontos do caminho discretos e o de hoje maior, e a grade pontilhada.
- **A legenda só tem poucos itens** (séries ou redes). O que é de cada barra ou ponto vai no toque (tooltip) e na
  tabela. Uma cor por entidade (por vídeo, por pipeline) explode a legenda: agrupe por categoria (a rede).
- **A exceção: as barras das redes têm uma cor por vídeo** (o dono pediu, 14/10/2026: com a cor da rede, tudo ficava
  vermelho). Não há legenda: quem faz esse papel é a tabela, com o mesmo ponto colorido (`.vdot`) antes do número da
  pipeline, e a tabela vem da mais vista para a menos vista. A cor sai de `videoColor(n)`, na ordem de publicação: o
  matiz anda pelo ângulo de ouro (137,5°), então vídeos vizinhos nunca se parecem, e o tom vem dos tokens
  `--vid-l`/`--vid-c`. Uma fresta de 1 px separa um vídeo do outro na pilha.
- O tooltip é de vidro e sempre fica dentro do gráfico (`Math.max(0, Math.min(W - largura, …))`).
- Rótulos do eixo encolhem para caber (nome, depois o código do set; "10 boosters", depois "10×").

### Cores dos gráficos
As cores do sistema da Apple, escolhidas pelo dono entre três opções (14/10/2026). Cada cor tem um sentido só, o
mesmo em todos os gráficos:

| Token | Sentido | Cor |
|---|---|---|
| `--s-now` | valor de hoje, mercado, cartas (a série principal) | azul |
| `--s-spent` | gasto, pago | laranja |
| `--s-open` | valor na abertura, quando você pegou | menta |
| `--s-sealed` | selados | anil |
| `--net-youtube`, `--net-instagram`, `--net-tiktok` | as redes, na cor da marca de cada uma | vermelho, roxo, ciano |
| `--vid-l`, `--vid-c` | o tom (luminosidade e croma, OKLCH) das cores por vídeo; o matiz vem de `videoColor()` | todas |

- **Uma cor, um sentido.** Antes o verde era "na abertura", "selados" e "TikTok", e o azul era "valor hoje" e
  "YouTube". Série nova ganha um token novo, nunca o de outro sentido.
- **`--up` e `--down` ficam para o resultado** (ganho e perda, no texto). Nenhuma série usa o verde ou o vermelho
  deles.
- **Escuro mais vivo, claro mais escuro.** No escuro, os tons da Apple. No claro, escurecidos até pelo menos 3:1 sobre
  o vidro claro (`rgb(235 238 246)`), o mínimo para uma linha fina. Confira o contraste ao trocar um tom.
- O dourado do destaque não entra nos gráficos: é a cor da ação principal.

### Tabelas ("Ver tabela")
- O resumo é um botão discreto com a seta. A tabela vai num grupo (como o `.kv`), com o cabeçalho sem faixa, os
  títulos quebrando em duas linhas, linhas finas, números à direita e datas curtas (`dayShort`, `dtShort`).
- Tabela larga demais para 390 px recebe `class="stack"`. No celular, cada linha vira um item de lista: `td.brk`
  quebra a linha, cada número leva `data-label` (no singular quando é 1) e zeros e vazios somem (`td.nil`).

### Topo, fundo e movimento
- A marca leva embaixo a pílula do jogo, só texto e seta. Uma lente ali brigava com o logo.
- O fundo tem oito cartas sem desenho que só sobem e descem devagar. A paralaxe com a rolagem saiu porque falhava.
- Todo movimento para com o "reduzir movimento" (`prefers-reduced-motion`).
- Deslizar a carta: os botões Editar e Remover são lentes que surgem com o arraste (`--swl`/`--swr`), sem cor
  atrás do vidro.

## Armadilhas que já quebraram o layout

- **Linha com `.rinfo` e texto longo (Moradores do rancho, 19/11/2026).** `.rinfo > small > span` tem `nowrap`, então
  uma frase longa (o ofício dos moradores) estendia a linha para fora do cartão e o "Tirar" caía em cima do texto.
  Além do `flex: 1; min-width: 0` no `.runrow`, a lista precisa de `white-space: normal` nesses spans. No celular, o
  botão desce para baixo do nome (como no `.petranch`).
- **O `app.css` ganha do `glass.css`.** Uma regra mais específica do `app.css` passa por cima da do vidro. Já
  aconteceu com o fundo vermelho do deslizar (`.swipe-act.right button`) e com a borda dourada do funil aberto
  (`.filtertoggle[aria-expanded]`). No vidro, use a mesma especificidade ou maior e zere `border-color`.
- **`patch()` compara o HTML.** Um id que muda a cada chamada (contador, `Date.now()`) faz o polling redesenhar
  tudo: o tooltip some e o formulário aberto perde o que foi digitado. Use ids fixos e, num diálogo com formulário
  aberto, não redesenhe (`openSealed(key, keep)`).
- **`p.center` tem margem negativa** (`-32px` em cima, feita para o "Escolher outra foto" embaixo do recorte). Um link no
  rodapé de um formulário ("Excluir a lista") usa `.formdel`, que só tem o espaço da grade; com `p.center`, ele subiu 32 px e
  ficou por cima do botão Salvar (o dono viu em 16/10/2026).
- **Texto que não quebra num valor à direita:** `.setref` é `nowrap`. Dentro de `.kv`, ele precisa de
  `white-space: normal`.
- **Item de flex ou grid com texto longo** precisa de `min-width: 0`, e `input` numa linha flex precisa de
  `width: 0; flex: 1`. Senão o diálogo alarga no celular.
- **O que só aparece com dados reais:** a legenda com 25 vídeos e as tabelas com 8 colunas cortadas. O servidor de
  teste tem pouco dado, então confira listas, Estatísticas e negociações com a cópia local (`scripts/qa_copia.py`,
  receita em `docs/qa.md`).
- **O que a captura sem tela não mostra:** o destaque de toque do celular e o `hover`. Peça ao dono para conferir
  no aparelho e diga isso na resposta.
- **`vh` no celular:** `100vh` é a altura da tela com a barra do navegador escondida. Com a barra à vista, o diálogo
  (`max-height: calc(100vh - 32px)`) passava da área visível e encostava em cima e embaixo. Para altura da tela use
  `dvh`, com o `vh` antes como reserva, e deixe 24 px de folga (mais a área segura).
- **Classe genérica num componente novo:** `.empty` já é o estado vazio da página (com padding), e um
  `.runfan.empty` esticou a linha inteira. O bolso vazio do fichário (`.bpocket.empty`) caiu na mesma: ficou com o dobro
  da largura e empurrou a página para fora do card do feed (o dono viu em 02/11/2026; hoje é `.bpocket.nocard`). Dê nomes
  próprios (`.runfan.blank`) e procure a classe no CSS antes (`grep -n '\.nome\b' cardline/web/*.css`).
- **A cópia não tem as fotos das pipelines:** para ver as miniaturas, ligue a pasta do dono só para ler
  (`mkdir <cópia>/runs && ln -s $PWD/runs/u1 <cópia>/runs/u1`, sem a cópia ter criado `runs/u1` antes) e apague
  junto com a cópia.
- **Controle inventado:** a "bolha" (uma pílula com um círculo e ✓ para o sim/não) e o pino da chave em forma de
  pílula, de 14/10/2026, não vinham de componente oficial e ficaram "ovalados" e estranhos para o dono. Saíram no
  mesmo dia. O pino que cresce e vira vidro no toque, do iOS 26, foi criticado até na imprensa (Macworld) por chamar
  atenção demais: não copie.
- **Controle desenhado com `appearance: none` fica ovalado:** ele herda o `padding: 0 10px` e a borda de todo `input`
  (`app.css`), e com `box-sizing: border-box` um círculo de 18 px vira 22×18. O rádio do Tipo da nova pipeline saiu
  assim e o dono viu no celular. Zere `padding` e `border` em todo controle desenhado (`.kind input`, `.switch`) e
  confira o círculo ampliado na captura, não só a tela inteira.
- **`<details>` fechado esconde a tabela da captura:** abra com
  `document.querySelectorAll('details.charttable').forEach(d => d.open = true)`.
- **O `.kindchip` não quebra a linha (Quem ele é, 21/12/2026).** A etiqueta "Traço escondido · aparece em arena, chefões e
  companhia" alargava a página a 320 px. Etiqueta com frase precisa de `white-space: normal` e `max-width: 100%` (e o canto
  menos redondo, que a pílula de duas linhas fica estranha).
- **`overflow-wrap: anywhere` parte a palavra no meio** ("experimentad / or" nos lados dos eixos, a 1200 px, na coluna
  estreita do bichinho). Nos dois rótulos de uma barra, use `break-word` no da esquerda (quebra nos espaços) e `flex: none`
  no da direita. E a grade de duas colunas com nome, estrelas e "i" (`.petvocation`) vira uma coluna abaixo de 440 px.

## Checklist de cada mudança na página

- [ ] Nenhuma tela ganhou uma segunda ação com a cor do destaque. Botão repetido é `ghost`.
- [ ] Opção marcada sem cor. Campo sem lente.
- [ ] Capturas em 390 e 320 px (celular) e 1200 px (computador), nos temas escuro e claro, sem rolagem lateral
      (`scripts/qa_shots.py` faz isso e avisa).
- [ ] O perfil de outra pessoa (só ver) também foi visto, se a tela aparece lá.
- [ ] Listas, gráficos e tabelas conferidos com volume real (`scripts/qa_copia.py`).
- [ ] Diálogos vistos rolados até o fim; formulários abertos; estados vazios.
- [ ] Se a mudança cria um padrão novo ou corrige uma armadilha, este guia ganha a linha correspondente.

## Fontes das pesquisas

- [DisclosureGroup, Apple](https://developer.apple.com/documentation/SwiftUI/DisclosureGroup): um rótulo fixo abre e recolhe o conteúdo do Chat do Bichinho.


- Bichos virtuais (lidos em 10/11/2026, em enciclopédias e guias, sem abrir os jogos), para o bichinho: Tamagotchi (os
  medidores de fome e de alegria em poucos segmentos, o chamado de atenção, a disciplina, e os erros de cuidado que
  decidem a evolução; [Wikipedia](https://en.wikipedia.org/wiki/Tamagotchi),
  [Tamagotchi Wiki, Care](https://tamagotchi.fandom.com/wiki/Care)), Monster Rancher (o monstro que nasce de um disco,
  as seis forças, a lealdade como média do mimo e do medo, o elogio e a bronca depois do treino, a fadiga, e o monstro
  de pouca lealdade que não obedece na luta; [Legend Cup](https://legendcup.com/),
  [Monster Rancher Wiki, Stats](https://monster-rancher.fandom.com/wiki/Category:Stats)) e Tamagotchi Connection (a
  visita, o presente e a amizade entre dois aparelhos;
  [Wikipedia](https://en.wikipedia.org/wiki/Tamagotchi_Connection)). A rede de neurônios vem das ideias da documentação
  do [pestinha](https://github.com/mille-okws/pestinha) (`docs/REDE_NEURAL.md` e `docs/ARQUITETURA.md`: sentidos em
  Poisson com hábito, populações de humor, inibição entre os motores, temperamento e recompensa); só a documentação
  foi lida, porque o projeto é GPL-3.0. Interpretação nossa: o disco é a pipeline; ele morre, com aviso antes (a primeira versão hibernava, e o dono pediu a
  morte); a luta
  acontece sem o outro dono, que nunca perde nada; o monitor da rede mostra grupos e frases, não neurônios soltos; e a
  cena em pixels com barras de segmentos, sem imitar o aparelho nem os personagens. Na segunda rodada a referência
  foi a foto que o dono mandou (um relógio com um mundo de pixels visto de cima): ficaram a vista de cima, o relógio e
  as moedas por cima da cena e os botões redondos.
- Editores com linha do tempo em camadas (lidos em 02/11/2026, em guias, sem abrir os apps), para a proposta do editor de
  vídeo (artifact "Editor de vídeo do cardline", ainda não aprovada): CapCut (dividir no cursor, as pontas que cortam,
  velocidade 2×/4×/8× e em curva, o áudio embaixo do vídeo, a pinça na linha do tempo, a linha que corre por baixo do
  cursor fixo; [Primal Video](https://primalvideo.com/video-creation/editing/capcut-video-editing-tutorial/),
  [Filmora](https://filmora.wondershare.com/advanced-video-editing/capcut-timeline.html)), Edits do Instagram (camadas
  empilhadas, tocar na camada antes de mexer, velocidade até 10×, a biblioteca de efeitos sonoros;
  [NapoleonCat](https://napoleoncat.com/blog/instagram-edits/)), os modelos do CapCut
  ([MiraCamp](https://www.miracamp.com/learn/capcut/make-a-template)) e a edição guardada como lista JSON que a prévia e o
  servidor leem igual ([Descript na FOSDEM 2026](https://fosdem.org/2026/events/attachments/ZFUHDH-bridging_the_gap_between_browser_and_backend_media_processing/slides/266741/presentat_001td9g.pdf)).
  A âncora nas cartas e a etiqueta na emenda do corte são interpretação nossa.
- Editores de vídeo (lidos em 28/10/2026, em guias e páginas de ajuda; não abrimos os apps), para separar o antes e o depois de
  enviar e para o Estúdio: CapCut (a prévia, a linha do tempo e a barra de ferramentas embaixo; tocar no texto da prévia
  escolhe), Edits do Instagram (o desfazer acima da linha do tempo; o vídeo entra primeiro, a edição vem depois), TikTok
  (editar antes da tela de postar), YouTube Studio (preencher enquanto processa) e iMovie (a pinça no título). Os links estão
  em "Antes e depois de enviar". Para guardar sem esperar o servidor: RxDB, *Optimistic UI*, e VP0, *local-first*.
- Apple, HIG Gestures, Sliders e Toolbars (lidos em 28/10/2026, pelo `human-interface-guidelines/<página>.json`), para o
  quadro do Estúdio: "Give people more than one way to interact with your app"; "Indicate when a gesture isn't available";
  custom gestures "Not the only way to perform an important action"; a opacidade de 0 a 100% num controle deslizante
  horizontal, com o valor à vista; na barra de ferramentas, poucos itens e monocromáticos sobre conteúdo colorido.
- Apple, HIG Segmented controls, Lists and tables, Disclosure controls e Sheets (lidos em 27/10/2026, pelo
  `human-interface-guidelines/<página>.json`): o Calendário troca evento/lembrete na folha de criação com um seletor (no
  máximo cinco no iPhone); o estilo agrupado usa título, rodapé e espaço entre grupos, e a seta abre o detalhe; "Place
  controls that people are most likely to use at the top of the disclosure hierarchy so they're always visible, with more
  advanced functionality hidden by default"; a folha serve para "a simple task that they can complete before returning to
  the parent view". Usados na nova pipeline e no card do vídeo. O resumo do valor na linha é como o Ajustes do iPhone faz;
  o aviso "Refazer o vídeo" no card é interpretação nossa.

- Apple, HIG Drag and drop (lido em 27/10/2026, `human-interface-guidelines/drag-and-drop`): mostrar a imagem arrastada
  depois de uns três pontos, translúcida para se distinguir do original; dar outro jeito de fazer o mesmo (menu,
  teclado); deixar desfazer; mostrar um marcador no lugar da soltura enquanto o conteúdo demora a chegar. Usado no
  arraste do texto no Ver do roteiro.

- Apple, HIG Toggles (o botão que alterna muda a aparência, em geral o fundo, sem depender só da cor):
  <https://developer.apple.com/design/human-interface-guidelines/toggles>. HIG Charting data (o gráfico simples, de
  relance, no tamanho da função): <https://developer.apple.com/design/human-interface-guidelines/charting-data>. Usados
  na reação do feed e na linha pequena do cartão "Você" (24/10/2026).
- Apple, TipKit: [Highlighting app features with TipKit](https://developer.apple.com/documentation/tipkit/highlightingappfeatureswithtipkit)
  (a dica em linha, `TipView`, vai dentro da tela e não cobre o que está embaixo, e a pessoa a dispensa no botão de
  fechar no canto de cima à direita; o desenho das dicas está no HIG, "Offering help").
- Apple, HIG: [Toolbars](https://developer.apple.com/design/human-interface-guidelines/toolbars) (uma só ação
  principal, no lado final; menos fundos e controles com cor, para não brigar com o efeito do sistema; no máximo
  três grupos; prefira símbolos simples ao texto, menos em ações como "editar") e
  [Buttons](https://developer.apple.com/design/human-interface-guidelines/buttons) (área de toque de 44×44 pt; o
  espaço em volta separa o botão do resto; rótulo que começa com verbo; estado de toque sempre). Texto lido do JSON
  da página em 16/10/2026.
- Apple, HIG: [Searching](https://developer.apple.com/design/human-interface-guidelines/searching) (sugestões enquanto
  se digita ajudam a buscar mais rápido e a digitar menos; cuidado com a privacidade do histórico de busca). Lido do
  JSON da página em 16/10/2026.
- Apple, HIG: [Pull-down buttons](https://developer.apple.com/design/human-interface-guidelines/pull-down-buttons)
  (o botão de menu para comandos ligados ao seu propósito, como um "Add" com os tipos do que adicionar; no mínimo três
  itens, e para um ou dois use botões; não esconda as ações principais; título do menu só se acrescentar) e
  [Menus](https://developer.apple.com/design/human-interface-guidelines/menus) (opções com verbo, em título; ícone em
  todas as opções do grupo ou em nenhuma; reticências quando falta informação; mostre o item indisponível). Lidos do
  JSON da página em 16/10/2026.
- Apple, HIG: [Popovers](https://developer.apple.com/design/human-interface-guidelines/popovers) (uma pequena
  quantidade de informação; a seta aponta direto para o controle e não cobre o que o abriu; um por vez e nunca em
  cascata; fecha ao tocar fora; só tão grande quanto o conteúdo; não serve para aviso, use alerta; em tela compacta,
  prefira uma folha) e [Offering help](https://developer.apple.com/design/human-interface-guidelines/offering-help)
  (ajuda ligada ao que a pessoa faz agora, fácil de dispensar, uma ou duas frases; dica em popover ou em linha) e
  [Buttons](https://developer.apple.com/design/human-interface-guidelines/buttons) (o botão de ajuda é do macOS, um
  por janela, sem texto que o apresente).

- Apple, Human Interface Guidelines: [Buttons](https://developer.apple.com/design/human-interface-guidelines/buttons)
  (botão de destaque para a ação mais provável, um ou dois por tela; estilo e não tamanho, porque botões de tamanhos
  diferentes lado a lado "parecem confusos e inconsistentes"; área de toque de 44×44 pt; estado de toque sempre;
  papéis principal e destrutivo, e o destrutivo nunca é o principal; no relógio, o principal ocupa a largura e dois
  botões dividem a linha com a mesma altura).
- Apple, HIG: [Toggles](https://developer.apple.com/design/human-interface-guidelines/toggles) (no iPhone, a chave
  "só numa linha de lista"; fora dela, um botão que muda o fundo; o verde padrão "funciona bem na maioria dos casos";
  o estado não pode depender só da cor; o rádio é um círculo vazio ou cheio). O texto da página sai em JSON em
  `developer.apple.com/tutorials/data/design/human-interface-guidelines/<página>.json`, porque a página é montada por
  JavaScript e a busca não a lê.
- Apple, HIG: [Alerts](https://developer.apple.com/design/human-interface-guidelines/alerts) (título curto e completo,
  texto só se acrescentar; até três botões com verbos de uma ou duas palavras; "OK" só no alerta que só informa;
  sempre "Cancelar" para cancelar, à esquerda numa linha, e nunca como padrão; o mais provável à direita; o estilo
  destrutivo para a ação destrutiva que a pessoa não escolheu de propósito; outras formas de cancelar, como o Esc; não
  use alerta só para informar nem para ação comum que se desfaz).
- Apple, HIG: [Lists and tables](https://developer.apple.com/design/human-interface-guidelines/lists-and-tables) (no
  iPhone, o estilo agrupado usa cabeçalhos, rodapés e espaço para separar os grupos; texto curto nas linhas),
  [Text fields](https://developer.apple.com/design/human-interface-guidelines/text-fields) (o tamanho do campo
  conforme o texto esperado; o placeholder some ao digitar, então vale um rótulo à parte) e
  [Segmented controls](https://developer.apple.com/design/human-interface-guidelines/segmented-controls) (até cinco
  segmentos no iPhone, rótulos com substantivos, em geral da mesma largura).
- Apple, HIG: [Sheets](https://developer.apple.com/design/human-interface-guidelines/sheets) (Cancelar ou Fechar sai
  sem salvar; Done conclui; não mostre Cancelar, Done e Voltar juntos; Voltar é para um passo anterior, não para
  fechar).
- Apple, WWDC25 [Get to know the new design system](https://developer.apple.com/videos/play/wwdc2025/356/) (cápsula
  nos controles de toque; no celular, botão em cápsula com folga da borda; a ação principal separada e com cor;
  hierarquia pelo arranjo e pelo agrupamento, não pela decoração).
- Macworld, [This Liquid Glass toggle…](https://www.macworld.com/article/2891233/this-liquid-glass-toggle-is-a-window-into-apples-broken-design-process.html):
  o pino de vidro que cresce no toque distrai mais do que ajuda.
- Governo de Alberta, design system: [Disabled button with a required field](https://v2.design.alberta.ca/examples/disabled-button-with-a-required-field)
  (o botão desabilitado mostra que a ação existe e espera uma condição; habilite assim que ela for cumprida).
- Apple, WWDC25 [Meet Liquid Glass](https://developer.apple.com/videos/play/wwdc2025/219): cor só no que é principal,
  vidro na camada de navegação, nada de vidro sobre vidro.
- Apple, [inset grouped](https://developer.apple.com/documentation/swiftui/liststyle/insetgrouped): listas
  agrupadas.
- Apple, HIG [Color](https://developer.apple.com/design/human-interface-guidelines/color) (cores do sistema com
  variantes de claro e escuro; a mesma cor sem dois sentidos; atenção à cor do conteúdo sob o vidro) e
  [Charting data](https://developer.apple.com/design/human-interface-guidelines/charting-data) (cores constantes
  para o mesmo dado em gráficos diferentes).
- Apple, Human Interface Guidelines: [Machine learning](https://developer.apple.com/design/human-interface-guidelines/machine-learning)
  (erros vão acontecer: dê jeitos fáceis de corrigir; prefira a correção guiada, com alternativas, à livre, ou as
  duas juntas; poucas opções, a mais provável primeiro, fáceis de distinguir; diga o porquê de cada resultado sem
  explicar o modelo; com confiança baixa, peça para a pessoa confirmar antes de usar o resultado, como as Fotos
  fazem com os rostos; abaixo de um limite, não ofereça o resultado).
- W3C, [Web Application Manifest, purpose](https://www.w3.org/TR/appmanifest/#purpose-member) e web.dev,
  [Adaptive icon support with maskable icons](https://web.dev/articles/maskable-icon): o ícone "maskable" ocupa o
  quadrado inteiro, e o que importa fica no círculo central de 80% do lado, porque o sistema recorta o resto.
- SAP Fiori, [key value cell](https://www.sap.com/design-system/fiori-design-android/v26-4/components/list-view-cells/key-value-cell/usage):
  chave e valor numa coluna no celular.
- UXmatters, [Designing mobile tables](https://uxmatters.com/mt/archives/2020/07/designing-mobile-tables.php): tabela
  vira lista no celular, números à direita.

- **Armadilha do `background` (descoberta em 16/10/2026):** `background: var(--glass), color-mix(...), var(--panel)` é
  inválido, porque só a última camada pode ser uma cor; as outras têm de ser imagens. O navegador descarta a
  declaração inteira e o elemento fica **sem fundo**. Conferi no `.viewbanner` (fundo computado: transparente) e é o
  translúcido que o dono gosta nele. Outras regras do `glass.css` usam o mesmo padrão (`var(--lens), color-mix(...)`,
  linhas 144, 165, 172, 216, 255) e não foram conferidas: antes de mexer, leia o `background` computado no
  navegador. Para um fundo de verdade, use um `linear-gradient(cor, cor)` por camada.

### Deck de Magic: Deck e Side (16/10/2026)
- **Duas listas num deck só:** na visão geral, o deck de Magic tem duas barras com o que falta de cada ("Deck: 8 de
  33 · faltam 25", "Side: 1 de 3 · faltam 2"), e o "para completar" soma as duas. Na página da lista, dois cartões
  de número (Deck e Side) e o `.seg.boardseg` "Deck (33) | Side (3)" que troca a lista mostrada.
- **Os botões ficam no resultado de "Adicionar cartas"**, onde está o "Adicionar todas": no deck de Magic são dois,
  "Adicionar todas ao deck (N)" (cor do destaque) e "Adicionar todas ao side (M)" (ghost). Uma lista colada com
  `SIDEBOARD:` aparece separada (cada carta com a etiqueta "para o deck" ou "para o side") e cada botão põe só a sua
  seção; sem a seção, os dois põem todas. Cada carta mostra a situação nas duas listas ("deck 1/1", "side 0/1"). Em
  cima, um botão só: "+ Adicionar cartas" no deck de Magic, "+ Adicionar ao deck" nos outros decks e "+ Adicionar à
  coleção" na coleção.
- **No detalhe da carta**, o deck de Magic ganha duas linhas ("Nome · deck" e "Nome · side"), cada uma com a chave e,
  quando a carta está lá, o passo − 1 +.
- **Pesquisa:** nenhuma referência da Apple para isso; é a leitura do pedido do dono sobre o molde das listas que já
  existe.

### Grupos da lista (16/10/2026)
- **Na página da lista (só as cartas que já estão nela), não em "Adicionar cartas":** o deck se agrupa pelo tipo da
  carta, na ordem de cada jogo, e a coleção pela raridade, da mais rara para a mais comum. **Cada grupo é um bloco
  separado**, o mesmo da negociação (`.panel.listgroup`, como o `.tradeside` de "Você oferece" e "Você recebe"): o
  título em 16 px (`.blockhead h3`), a contagem numa pílula neutra (`.kindchip`) logo depois e, à direita, a ação
  (se houver), com as cartas embaixo, na grade ou na tabela. Na tabela, o bloco é o vidro, então a tabela de dentro fica sem fundo
  (nada de vidro sobre vidro) e as colunas têm a mesma largura em todos os blocos (`colgroup` + `table-layout:
  fixed`, só no computador). Uma primeira versão, com o título como uma linha de 13 px cinza dentro de uma tabela só,
  foi reprovada pelo dono (16/10/2026). Com a lista só pela metade ("Mostrar mais"), a contagem some, porque ficaria
  errada.
- **Magic:** Criaturas, Planeswalkers, Batalhas, Mágicas instantâneas, Feitiços, Artefatos, Encantamentos, Terrenos e
  Outras. É a ordem dos sites de deck de Magic (Moxfield, Archidekt). Uma carta com mais de um tipo vai para o primeiro
  que vale: criatura antes de tudo ("Artefato Criatura" é criatura), terreno antes de artefato ("Terreno Artefato" é
  terreno). Não há grupo do Comandante, porque o cardline não sabe qual é.
- **Lorcana:** Personagens, Ações (as canções são ações), Itens e Locais, os quatro tipos do jogo.
- **Pokémon:** Pokémon, Treinadores e Energias, a divisão do baralho no Pokémon TCG Live e nos sites de lista.
- **Fontes (a pesquisa foi curta, não é uma leitura detalhada de cada site):**
  [Disney Lorcana, Quick Start](https://files.disneylorcana.com/S3_Quick_Start_Book_EN.pdf) (os quatro tipos de carta),
  [EDHREC, guia do Archidekt](https://edhrec.com/guides/how-to-use-archidekt-the-mtg-deckbuilding-site) (o Archidekt
  agrupa o deck por categorias e tipos) e a divisão em Pokémon, Treinador e Energia do baralho do Pokémon TCG. A ordem
  exata dos grupos de Magic e a escolha das canções dentro de Ações são a leitura do que os sites mostram; mude aqui
  se o dono preferir outra.

### Título de bloco (`.blockhead`, 16/10/2026)
- **Um padrão só** para o título de um bloco de vidro com itens dentro: o nome em 16 px, a contagem numa pílula
  neutra (`.kindchip`), uma frase curta em cinza de 13 px (opcional), a soma do valor do bloco (`.sum`, à direita)
  e, depois dela, o botão da ação (`margin-left:
  auto`; no celular ele desce para a linha de baixo, à direita). Vale para os grupos da lista (`.panel.listgroup`) e
  para as duas metades da negociação (`.panel.tradeside`): "Você recebe 2 · da coleção de @fulana · + Pedir".
  Ideia do dono: o título dos grupos da lista ficou melhor que o da negociação, e os dois passaram a ser o mesmo.

### Recolher e expandir os grupos da lista (16/10/2026)
- **Só nos grupos da lista (deck e coleção), não na negociação**, por pedido do dono. Um triângulo no começo do título
  (`.disclose`, ▸ fechado e ▾ aberto, que gira 90° em 0,2 s) e o próprio título também recolhem e expandem. Fechado, o
  bloco mostra só o título e a contagem. O estado vale enquanto a página da lista está aberta, por lado (Deck e Side
  têm os seus) e some ao sair dela. Pelo teclado, o foco fica no triângulo.
- **Fonte:** Apple, HIG, [Disclosure controls](https://developer.apple.com/design/human-interface-guidelines/disclosure-controls):
  o triângulo de revelar "aponta para dentro, a partir da borda de início, quando o conteúdo está escondido, e para
  baixo quando está visível", fica no começo e pede um rótulo que diga o que é mostrado ou escondido (aqui, "Recolher
  Criaturas" / "Expandir Criaturas" no `aria-label`). O botão de revelar da HIG (seta para baixo ou para cima, perto
  do controle) é outro padrão e não foi usado.
- **A soma do valor** aparece no título dos grupos da lista (cópias × preço de hoje, na lista só pela metade some,
  como a contagem) e nas duas metades da negociação (o mesmo número dos cartões de cima).
- **A home das negociações** (`#/negociacoes`) usa o mesmo bloco: "Sua vez", "Esperando" e "Encerradas" são
  `.panel.tradegroup`, com o título, a quantidade de negociações na pílula e as linhas de ponta a ponta dentro do bloco.

### A página da pipeline (22/10/2026, pedido do dono)
- **Ordem:** o título (a trilha e os chips, sem ação nenhuma), o subtítulo (só o que não está em outro lugar: os sets no registro de
  selados, o booster dos selados, os parceiros e as notas do administrador; sem nada disso, ele some), as estatísticas e,
  **logo abaixo delas, os passos** (`.panel.runsteps`, de largura inteira; no computador, em três colunas, para não empurrar
  as cartas). Embaixo, a coluna principal: **os ajustes num card só**, **o original** e as listas (Para conferir,
  Cartas...). A coluna do lado (o vídeo com overlay, a narração e as redes) só existe na abertura; sem ela
  (`.cols.single`), a principal ocupa a largura toda.
- **A trilha do topo (23/10/2026):** no lugar do "← Pipelines" e do "Pipeline #112", o título é uma trilha:
  **Pipelines › Coleção › #112** (`crumbs(links, título)`, um `nav.crumbs` com uma `ol`). Vale para **toda página de
  dentro**, no lugar do antigo "← Voltar" (`.back`, que saiu): Pipelines › Atualizações (› #377), Listas › Teste
  (› Adicionar), Negociações › o nome da pessoa (embaixo, a foto, o @ e o estado da negociação, em `.tradewho`). O último
  item é curto, para a trilha caber numa linha no celular. "Pipelines" leva à lista, o tipo (Abertura, Coleção ou Selados,
  `KIND_CRUMB`) leva à lista já filtrada nele (`?tipo=`), e o número é o `h2` (`aria-current="page"`). Os links são
  cinza e do tamanho de 20 px, o número tem 24 px, e a seta "›" é cinza. O chip do tipo saiu do título, porque a trilha
  já diz; os outros chips (status, repetida, parceiros, redes) ficam na mesma linha e quebram para baixo no celular.
- **O card do vídeo (27/10/2026):** "Onde assistir" e o Com/Sem da versão em cima, o player e, embaixo dele, as linhas do
  vídeo (`videoRowsHtml` dentro de `.kv.formrows.vrows`, com a **Moeda** como primeira linha), as mesmas da nova pipeline,
  e cada uma abre a mesma folha (`videoSheet`, com "Salvar"). Antes eram nove `.vidbar` com Com/Sem antes do player.
  Com a pipeline desatualizada no overlay ou no roteiro, o aviso **Vídeo desatualizado** (`.vidpend`, o fundo raso das
  linhas, sem cor) fica entre o player e as linhas, com o `.btn.ghost.small` **Refazer o vídeo** (o mesmo `resume` do
  rodapé dos passos; com edições nas cartas, "Reprocessar"). É `ghost` porque o rodapé dos passos e o fim das cartas já
  têm o principal.
- **Os passos que não rodaram (27/10/2026)** saem da lista: os pulados (`skipped`) e, numa pipeline concluída ou
  desatualizada, os pendentes (passos que não existiam quando ela rodou). Viram uma linha cinza embaixo da lista
  (`#r-stepsoff`, `.stepsoff`): "Não rodaram: Conferir com IA local · Detectar foil (o booster de Lorcana já indica…)", com o
  motivo quando não é "desligado". Antes o círculo vazio parecia passo que ainda ia rodar. O "Rodar de novo a partir de"
  continua com todos.
- **A data fica nos passos (23/10/2026):** "Gravado em… · 92 cartas" saiu do topo. O bloco dos passos ganhou o
  cabeçalho **Execução**, com a data e a hora da última execução à direita (`started_at` da pipeline; "desde" enquanto
  roda, "Na fila" ou "Ainda não rodou" antes). Sem a duração: depois de um "rodar a partir de", ela mediria só o trecho.
- **As ações da execução ficam no rodapé dos passos** (`.stepsfoot`, 22/10 e 23/10/2026): primeiro "Rodar de novo a
  partir de" [passo ou etapa guardada] + "Rodar"; depois, juntos (`.stepsacts`), o principal "Continuar de…" ou
  "Reprocessar com as edições" e **o Excluir logo ao lado dele**. Com a pipeline esperando o limite do dia, o rodapé tem o "Rodar agora" e o Excluir. Nada disso fica no título.
  Em 23/10 o Excluir foi para o cabeçalho Execução, ao lado da data, e o dono reprovou: o lugar dele é junto do Reprocessar.
- **O fichário conta as páginas** (`albumLine`, 23/10/2026, pedido do dono): em Como foi gravado, embaixo das cartinhas, uma
  linha `muted small` com o que o scan contou (`scan.json`, `album`): "9 páginas de 9 bolsos · 3 bolsos sem carta
  identificada (vazio, fora do quadro ou sem leitura), nas páginas de 0:11, 1:11", ou ", todos com carta". Sem botão nem cor.
- **Os ajustes da identificação num card só** (`#r-opts`, 22/10/2026): Como foi gravado, Sets, Coleção e listas e Foil são
  seções do mesmo `.panel`, separadas por uma linha, em vez de um card cada.
- **O original num card só** (`.panel.origbox`): o vídeo com os contornos e, ao lado (embaixo, quando não cabe), a barra das
  cartas que o vídeo já mostrou e a carta do momento. "Ampliar" e "Baixar o vídeo" ficam no cabeçalho. Ele vem **antes** de Para
  conferir e das Cartas. O nome do arquivo saiu de toda a página (o subtítulo, o original, a pipeline repetida): não diz nada
  a quem confere.
- **Nada solto fora de card** (22/10/2026): o vídeo com overlay e as opções dele são o card "Vídeo com overlay"
  (`.panel.videobox`); o "Faltou um booster?" fica no rodapé do bloco dos boosters (`#r-cardsfoot`); o log da execução é um
  card e **só o administrador o vê** (é para quem cuida do servidor). Os textos de ajuda viram o "i": o de Para conferir fica no
  título do grupo, e "O cardline identificou sozinho…" e "Mudar o modo identifica…" saíram (o "i" de Como foi gravado já diz).
- **A borda amarela numa carta da lista** é a carta que o vídeo original mostra agora (`li.now`, a mesma cor dos contornos
  do vídeo); o contorno na cor do destaque é a carta que mais vale (`.swipe.best`, "Melhor carta").
- **"Para as suas listas"**, a linha no topo com as listas que as cartas tocam, saiu: as listas aparecem em cada carta e na
  seção Coleção e listas.
- **Estatísticas do cadastro:** só "Cartas" e "Valor no cadastro". O valor de hoje fica na coleção e nas Estatísticas.
- **Um tom só:** os ajustes (Como foi gravado, Sets, Coleção e listas, Foil) são `.panel.runsets`, o mesmo vidro dos grupos.
  Antes eram caixas com o `--panel` chapado ao lado das cartas em vidro: dois tons. As linhas de dentro (a chave, o campo, as
  cartas) são o fundo raso das linhas `.kv`/`.tradeitem`, nunca vidro sobre vidro.
- **As listas são o grupo das listas** (`.listgroup`, como os grupos de uma lista e as metades da negociação): o triângulo
  recolhe (vale enquanto a página está aberta, `runGroupsClosed`), o título, a contagem na pílula, o total à direita e a
  ação (Sanitizar). São quatro: **Para conferir**, **Cartas** (ou Boosters/Selados), **Removidas** e **Descartadas**. As linhas
  são a `.pull` de sempre (o deslizar continua); nas linhas fixas (`staticPull`) o recorte e a carta ficam num botão só.
- **Linhas de lista, não um card por carta** (24/10/2026, pedido do dono): dentro dos grupos, as linhas vão de ponta a ponta
  do bloco, uma embaixo da outra, separadas por uma linha fina e sem fundo, como as das listas e da negociação
  (`.tradegroup .slist`). Antes cada carta era uma caixa arredondada com fundo dentro do bloco, fora do padrão. A melhor carta
  ganha a faixa do destaque na borda esquerda (era um contorno em volta), e a carta do momento do vídeo a faixa amarela com um
  fundo leve (era um anel). Arrastando, a linha ganha o fundo da página por baixo, para o botão que surge não aparecer através
  do texto.
- **O Sanitizar é a vassoura** (`BROOM`, `.btn.broom`), com o número de repetidas ao lado ("🧹 5") e, colado nela, o "i" que diz
  o que ela faz (tira as repetidas, deixando a primeira aparição de cada carta, e pede reprocessar). O nome continua no
  `aria-label` e no `title`. Os dois ficam num `.sanit`, para nunca se separarem quando o cabeçalho quebra no celular.
- **Identificar e editar a carta comparam pelo leque** (`compareFanHtml`/`wireCompareFan`, 22/10/2026): o mesmo leque do
  detalhe da carta, com duas cartas, a referência escolhida e o exemplar capturado (o recorte). As setas, o arrastar e os pontos
  trocam a da frente, e tocar amplia. Escolher outra sugestão traz a referência para a frente. Sem carta escolhida, a referência
  é a carta modelo "Escolha a carta" e o exemplar vem na frente. Antes eram duas miniaturas de 64 px lado a lado.
  **Na coleção também** (23/10/2026, pedido do dono): "Editar exemplar" (`editCopy`, do detalhe da carta), onde fica o "É outra
  carta? Trocar", mostra o mesmo leque quando o exemplar tem foto: o recorte do scan ("capturado pela pipeline") ou a capa que
  a pessoa pôs ("na sua foto"). Trocar a carta traz a nova referência para a frente. Sem foto, fica só a referência.
- **Ver de perto (Para conferir):** tocar no recorte abre `inspectUnsure`, um diálogo com o recorte e a carta (ou a sugestão)
  grandes, lado a lado, e as mesmas ações da linha (Não é / Marcar como foil; Descartar / Escolher). Para decidir se uma carta é
  foil, 64 px não bastavam.
- **No celular** (≤ 480 px) o bloco tira largura: as imagens da linha caem para 52 px, e na linha com ações o texto desce para
  baixo das imagens. A coluna (`.runmain`) e os `.runsets` têm `min-width: 0`/`minmax(0, 1fr)`: o select dos sets, com nomes
  longos, alargava a página na abertura.

### O quadro do Estúdio (28/10/2026, pedido do dono)
O dono pediu para mexer nos logos (e, depois, no painel do topo e nos textos) com os dedos: pinça, giro e transparência.
A proposta aprovada está no artifact "Estúdio do vídeo". O quadro (`studioStage`) é o do Estúdio (veja "O Estúdio do vídeo").
- **O quadro** é um quadro do vídeo enviado, na proporção dele, com as peças por cima, medidas em `cqw` para encolherem
  junto. Ele ocupa o espaço que sobra entre a barra de cima e a linha do tempo (`container-type: size` no `.ed-stage`). A
  peça maior que o quadro fica no meio, em vez de pular para o canto.
- **Os gestos** seguem os editores de foto e de Stories: tocar escolhe (a moldura tracejada branca), um dedo arrasta, dois
  fazem a pinça e giram, e o meio dos dedos leva a peça junto. Os dois dedos valem em qualquer lugar do quadro, sobre a
  peça escolhida (a peça pequena não cabe dois dedos). O toque fora, sem pinça, larga a peça. O arraste começa depois de
  4 px (a Apple: "about three points").
- **Encaixes:** perto do meio do quadro a peça encaixa no centro (a linha amarela, `.stg-guide`), e perto de 0° e de 90°
  o giro trava reto. Durante o gesto, em cima do quadro aparece "120% · 15°" (`.stg-read`).
- **O que a peça não aceita, o quadro avisa** (`.stg-hint`, embaixo): "O logo do cardline: de 70% a 160%", "… não
  gira" (HIG Gestures: "Indicate when a gesture isn't available").
- **Gesto nunca é o único caminho** (HIG Gestures): a peça escolhida tem **Tamanho**, **Giro** e **Transparência** em
  controles deslizantes com o número à vista (HIG Sliders: a opacidade de 0 a 100% num controle horizontal), e "Voltar ao
  canto". No computador, a bolinha do canto da peça (só com mouse, `hover: hover`) muda o tamanho e gira, a roda do mouse
  muda o tamanho (com Shift, gira; a pinça do trackpad chega como roda com Ctrl), e no teclado as setas movem, + e − mudam o
  tamanho e [ ] giram.
- **O que se guarda** é só o que difere do padrão (`layoutOf`): `layout.logo`/`layout.brand` com `x`, `y`, `s`, `r` (graus
  no sentido do relógio) e `o`. Sem nada mexido, o vídeo sai igual pixel a pixel. O do cardline encolhe até 70% e fica no
  máximo 60% transparente (o plano grátis não tira o logo; o servidor confere em `overlay.parse_layout`).

- **O painel do total e a etiqueta (28/10/2026):** o painel fica no alto ou embaixo (não solto: a etiqueta precisa saber
  para onde desviar), de 80% a 125%; a etiqueta, de 80% a 130%. No Estúdio, nas ferramentas Painel e Etiqueta. No vídeo, o painel cresce a partir da borda (a de
  cima, ou a de baixo quando ele está embaixo); embaixo, a etiqueta que não cabe abaixo da carta vai para cima dela, o cartão
  das listas fica logo acima do painel, o preço voa para o total lá embaixo e o booster da capa pousa no ícone dele.

### Antes e depois de enviar (28/10/2026, pedido do dono)
O dono achou o Estúdio da véspera "muito ruim" e pediu para pesquisar como os outros fazem: "temos etapa pré
upload/processamento e pós (overlay, textos etc.)". A pesquisa (curta, em guias e páginas de ajuda, não nos apps):
- **CapCut:** a prévia em cima, a linha do tempo no meio e a barra de ferramentas embaixo; tocar no texto da prévia escolhe
  e o arraste muda o lugar; sem nada escolhido, a barra mostra as ferramentas de adicionar
  ([guia da Primal Video](https://primalvideo.com/video-creation/editing/capcut-video-editing-tutorial/),
  [FlexClip](https://www.flexclip.com/learn/edit-on-capcut.html)).
- **Edits, do Instagram:** a linha do tempo com camadas no centro, o desfazer acima dela e a barra para pôr texto,
  legendas e figurinhas; primeiro entra o vídeo, depois a edição, e por fim a exportação
  ([Buffer](https://buffer.com/resources/how-to-use-instagram-edits/), [Kapwing](https://www.kapwing.com/resources/how-to-use-instagram-edits-step-1-pre-order-2/)).
- **TikTok:** escolher o vídeo, editar (texto, figurinhas, som) e só então a tela de postar; o texto na tela é fixo depois de
  publicar ([TechRadar](https://www.techradar.com/computing/tiktok/how-to-edit-tiktok-videos)).
- **YouTube Studio:** o envio começa na hora, e os detalhes se preenchem enquanto ele processa
  ([ajuda do YouTube](https://support.google.com/youtube/answer/57407)).
- **iMovie:** o título se aumenta com a pinça na própria prévia
  ([suporte da Apple](https://support.apple.com/guide/imovie-iphone/knad42dc715/ios)).
- **Guardar sem esperar:** os editores *local-first* gravam no aparelho e sincronizam por trás, mostram o que ainda está
  indo e só voltam atrás se o servidor recusar ([RxDB, Optimistic UI](https://rxdb.info/articles/optimistic-ui.html),
  [VP0](https://vp0.com/blogs/local-first-offline-ui-templates-react/)).

O que mudou com isso:
- **Antes (a nova pipeline):** só o que a leitura das cartas precisa. O vídeo sai no estilo da última pipeline, e o que a
  pessoa muda depois (no Estúdio) vira esse estilo (`remember_style`, no `PATCH /api/runs/{id}`).
- **Depois (a página da pipeline):** o card "O vídeo" tem o player, o **Editar o vídeo** (o principal) e o resumo do que está
  escolhido; as linhas Moeda, Como o vídeo fica e Som saíram dali. O Estúdio só abre depois de identificar as cartas.

### O Estúdio do vídeo (28/10/2026; a linha do tempo em camadas em 02/11/2026, pedido do dono)
`openStudio(pipeline, { tool, line })` é um editor de vídeo de tela inteira, como o CapCut e o Edits (a proposta, com o
protótipo, está no artifact "Editor de vídeo do cardline"; as fontes, em "Fontes das pesquisas"):
- **Em cima:** o ✕ (fecha; o que mudou já está guardado), o título com o estado ("Guardando…", "Guardado · o vídeo muda ao
  gerar", "O vídeo está em dia") e o principal, **Gerar o vídeo** (espera o que ainda está indo para o servidor e refaz o
  vídeo a partir do passo desatualizado). Não existe "Salvar": tudo se guarda sozinho.
- **O quadro** (`studioStage`) com o painel do total, a etiqueta, os logos e os textos que estão na tela no instante do
  cursor. O fundo é a **prévia**: a cópia leve do vídeo enviado (`/studio/video`, 540p, guardada na pasta da pipeline); até ela
  chegar, o quadro parado que o servidor manda. Na capa e no resumo, a capa do último vídeo gerado com "Capa · 3 s" (o resumo,
  escuro e borrado). Tocar numa peça abre os controles dela.
- **A linha do play** (03/11/2026, refeita: o dono achou "feio eles redondinho assim", com os ícones fora do centro): o tempo
  ("0:12,4 / 1:10") e onde o cursor está ("Carta 7 · Elsa") à esquerda, o ▶ no centro e, à direita, a tesoura, ↶, ↷ e, com
  os controles abertos no celular, o ✓ na cor do destaque. **Ícones soltos, sem a lente** (como no CapCut e no Edits): uma
  bolha em cada botão pesava, e a folga de 12 px do `.iconbtn` empurrava o ícone para fora do centro num botão de 36 px.
  Até 400 px, o ▶ sai do centro exato para caber tudo. Tocando, a prévia corre a cópia leve com o som original (se ligado) e a
  música; os textos entram e saem, e o painel e a etiqueta vêm do servidor a cada 0,7 s, sem o quadro. A voz do narrador não
  toca na prévia (ela só existe depois de gerar).
- **A linha do tempo tem a altura das camadas** (até 27 % da tela): o espaço que sobrava embaixo delas agora é do quadro.
- **A linha do tempo** (`renderTimeline`): **o cursor fica fixo no meio e a linha corre por baixo** (CapCut); deslizar anda no
  vídeo, a pinça (no mouse, Ctrl + roda ou o − e o +) aproxima. Uma camada por linha, cada uma com o nome preso à esquerda:
  - **Vídeo:** a capa, o vídeo enviado, o último quadro parado (listrado, até a soma terminar) e o resumo, com um risco
    numerado em cada carta, na cor da raridade (no selado, cada booster);
  - **Painel** (do fim da capa ao resumo), **Etiquetas** (uma por carta, até a próxima), **Textos** e **Voz** (cada fala; a que
    tem as duas aparece nas duas camadas e anda junto; duas ao mesmo tempo abrem outra linha), **Música** e **Efeitos** (um
    ponto por "ka-ching" e a barra dos aplausos).
  - **Tocar abre o conteúdo; segurar pega a barra** (03/11/2026, pedido do dono: "long click… expandir, diminuir ou arrastar;
    um click simples carrega os dados embaixo"). Tocar leva o cursor à barra e abre os controles do que ela mostra. Segurar
    (320 ms, com uma vibração) pega a barra: a fala já anda com o dedo, e a barra pega fica com as **alças brancas**, que esticam
    a capa, o resumo e o texto (`timeline.intro`, `timeline.outro`, `tela.dura`). Tocar no vazio solta. No mouse, arrastar move
    direto e clicar escolhe. Perto do risco de uma carta, do cursor ou da ponta de outra barra, a barra encaixa (a linha amarela
    e uma vibração curta).
  - **Camada vazia não aparece** (Textos, Voz, Música, Efeitos): quem põe é o **Adicionar**. Antes, sete linhas fixas, metade
    vazia, ocupavam a altura da linha do tempo.
  - **As falas contam o tempo da capa do roteiro** (`script_intro`): esticar a capa empurra o vídeo e as falas na tela, e o
    `follow_intro` do servidor faz o mesmo ao narrar. Uma fala nova num roteiro que ainda não existe conta a partir de 0.
  - **Cortar e acelerar o vídeo enviado:** a tesoura da linha do play (ou "Dividir no cursor", no painel do vídeo) divide o
    trecho no cursor; cada trecho é uma barra, e o painel dele tem a **Velocidade** (1×, 2×, 4×; o acelerado fica azul, com o
    selo) e **Tirar este trecho**. O tirado vira uma tesoura vermelha na emenda (tocar devolve). A carta de um trecho tirado
    continua lida e no total: a etiqueta aparece na emenda e o risco dela fica vermelho. As falas ficam presas ao ponto do vídeo
    enviado em que estavam (`withRemap`), e a prévia pula o tirado e acelera o acelerado (no 4×, sem o som). Os trechos ficam em
    `timeline.segments`, nos segundos do vídeo enviado, e não vão para a próxima pipeline (são deste vídeo).
  - As cores das camadas são tokens do `.ed` (`--ed-text`…), iguais nos dois temas, com o texto branco por cima.
- **A barra de ferramentas** no pé (no computador, em cima da coluna da direita): **Adicionar**, **Vídeo** (o giro e o som original;
  com um trecho escolhido, a velocidade), **Estilo** (a moeda, a evolução das listas e as cores), **Logos** e **Som** (o som
  original, a música e o volume). A capa, o resumo, o painel, a etiqueta e cada fala abrem pela barra da camada.
- **O Adicionar mostra todas as camadas que o vídeo pode ter** (03/11/2026; o dono: "pq na hora de adicionar não tá mostrando
  todas opções de layer? Exemplo logo, box, capa, contra capa"), em três grupos, um bloco por camada:
  - **No cursor:** Texto, Narrador e A sua voz (entram onde o cursor está; o título mostra o instante e a carta);
  - **No vídeo todo:** Música de fundo, Painel do total, Etiquetas, O seu logo, Logo do cardline e Câmera frontal (só com a
    gravação das duas câmeras);
  - **Antes e depois do vídeo:** Capa e Resumo (a capa some quando a configuração não tem capa).

  A camada que já está no vídeo tem um ✓ verde no canto e "No vídeo · mudar": tocar abre os controles dela. A que não está
  entra no toque. O painel de cada camada tem **Tirar do vídeo** (`.linkbtn.danger` no título; na música, "Tirar a música"),
  e ela volta pelo Adicionar. No servidor, a capa e o resumo saem com o tempo 0 (`timeline.intro`/`outro`), e o painel e as
  etiquetas com `layout.hud.off`/`layout.tag.off` (sem o painel, o valor da carta não voa). A camada fora some da linha do
  tempo, e os logos ganharam uma camada (Logos). Embaixo do Adicionar fica o roteiro: a voz do narrador, "Todas as falas" e,
  fechado num `details`, escrever outro.
- **No celular, os controles são uma folha** (03/11/2026; o dono achou a tela sem espaço, com os controles cortados em 30 % da
  altura): tocar numa barra ou numa ferramenta troca a linha do tempo e a barra de ferramentas pelos controles (46 % da altura,
  52 % em tela baixa), com o quadro e a linha do ▶ por cima; o **✓** no fim da linha do ▶ volta à linha do tempo, no mesmo
  instante (`closeSheet` ignora a rolagem que o navegador acerta ao mostrar a linha de novo). O Estúdio abre na linha do tempo,
  a não ser que peçam uma ferramenta ou uma fala. No computador nada muda: os controles ficam sempre ao lado.
  **Armadilha:** o `#dlgbody` e o `.ed` precisam de `width: 100%` (e o `.ed` de `grid-template-columns: minmax(0, 1fr)`): sem a
  linha do tempo, que dava a largura, o Estúdio encolhia para a largura do conteúdo.
- **Girar o vídeo** (03/11/2026, a #146): o celular deitado em cima da mesa grava sem o giro, e as cartas saem de lado. O
  servidor compara o alto de cada carta casada (`overlay.upright_turn`, pelo `track.json`; 80 % dos contornos para o mesmo
  lado), e a página mostra, em cima do quadro, "↻ As cartas estão deitadas: pôr o vídeo em pé". Um toque gira (`options.turn`,
  90, 180 ou 270 graus no sentido do relógio); no painel Vídeo, a linha **Girar** (Sem giro | ↻ 90° | 180° | ↺ 90°). A prévia
  gira a cópia leve no CSS (`.ed-vid[data-turn]`, com `container-type: size` no fundo); o quadro parado, as peças e o vídeo vêm
  girados do servidor, com o contorno das cartas girado junto (a etiqueta fica embaixo da carta de pé). O giro é de um vídeo:
  não vai para a próxima pipeline nem para os modelos.
- **A fala tem duas camadas, e cada barra abre só os controles dela** (03/11/2026; o dono: "quando escolho adicionar texto,
  dentro ainda aparece opção de gravar e narrar"):
  - **o Texto** (barra de Textos): o texto, o estilo, o lugar, a cor, o tamanho, o giro e **Na tela** (de 1 a 8 s, com "Tempo
    automático"). Não pergunta quem fala;
  - **a Voz** (barra de Voz): **Quem fala** (Narrador | Você), o que o narrador diz ou o Gravar, sem o estilo do texto.

  A fala que tem as duas (o roteiro automático faz assim) avisa com uma linha ("O narrador também fala este texto. Ver a voz")
  que leva à outra camada, e o título tem **Tirar da tela** ou **Tirar a voz** no lugar do Apagar. A fala só do narrador tem
  "Mostrar também na tela". Antes, um painel só com Quem fala, a chave Texto na tela e a frase do que acontece misturava as
  duas coisas.
- **Nada volta sozinho** (princípio 8): as opções vão num `PATCH` só, 600 ms depois da última mudança (`push`), e as falas
  num `PUT /narration` 700 ms depois (`saveScript`, que só limpa o rascunho se ninguém mexeu no meio). Pôr a primeira fala liga
  o roteiro; tirar todas, desliga. O desenho que o servidor devolve no meio de um gesto espera o dedo soltar.
- **Modelos (02/11/2026):** no fim da ferramenta Estilo, a lista dos modelos (o nome, **Usar** e **Apagar**, como uma linha de
  Ajustes) e o **Guardar este estilo como modelo** (abre o campo do nome no lugar; Enter guarda). O modelo guarda as cores, o
  lugar das peças, a capa e o resumo, o som e o modo do roteiro, nunca os cortes nem os textos (são de um vídeo). Usar aplica
  ao vídeo aberto e mantém os cortes. Na nova pipeline, a linha **Estilo do vídeo** (só com modelos guardados) escolhe entre
  "Como a última pipeline" e cada modelo. O plano grátis guarda 2 (`plans.TEMPLATE_LIMITS`); ficam em `prefs.templates`.
- **A página da pipeline ficou com o player, o Editar o vídeo e o resumo** ("suas cores · o seu logo · Música · 4 textos e 4
  falas"). O card do Roteiro saiu (02/11/2026, pedido do dono: "despoluir a tela principal da pipe"): tudo dele mora no Estúdio.
- **As redes num pop-up** (03/11/2026, pedido do dono: "simplificar o uso pra quem não quer fazer isso"): na página fica o card
  **Nas redes**, com um chip por rede em que o vídeo está (abre o post; as visualizações, "programado · data" ou "publicando…
  40 %") e o botão **Publicar nas redes** (com posts, "Redes: números e mais posts"). O formulário inteiro (título, legenda,
  tags, versão, programar, cada rede, compartilhar e vincular o link) mora no pop-up (`openSocial`), e as atualizações da página
  o redesenham sem apagar o que foi digitado (`renderSocialForm`, montado uma vez por pipeline).

### Nova pipeline e o vídeo com os preços (27/10/2026, pedido do dono)
O dono achou a nova pipeline "perdida e confusa": 3.621 px no celular, três cartões de tipo antes do vídeo, 15 controles
numa lista só e o seletor de cores aberto no meio. A proposta aprovada (com as telas) está no artifact "Redesenho da nova
abertura".
- **A ordem:** o tipo, o vídeo e, depois, um grupo por assunto (`section.newgroup`, com o título em maiúsculas cinza e o
  rodapé `.kvnote`): **O booster** (Origem, Set, Pago), **O vídeo com os preços**, **Conferência** (beta) e os parceiros,
  sozinhos e por último. No cadastro: **Sets das cartas**, **Como foi gravado** e **Onde as cartas entram** (a chave da
  coleção e as listas). Nos selados: **Os boosters** (Pago, total) e o vídeo.
- **O tipo são cartinhas animadas** (28/10/2026, pedido do dono), as mesmas `.modecard` de "Como foi gravado", num
  `radiogroup`: **Abertura** (o booster rasga, três cartas saem em leque e o preço da melhor aparece), **Cadastro** (as cartas
  caem nos bolsos de uma página do fichário) e **Selados** (três boosters fechados, cada um com o preço, e o total). A frase do
  que o tipo faz fica embaixo (`#kind-note`). O preço imita o overlay (fundo azul-noite, texto dourado), por isso usa cor
  solta. Com "reduzir movimento", fica a cena final parada. O estado fica em `newKindValue`, e o `?tipo=` do endereço
  continua valendo. Antes era um `.seg` (como o evento/lembrete do Calendário), que o dono achou pouco claro.
- **O vídeo é uma linha** (`.drop`): o ícone, "Escolher o vídeo" e o formato. Escolhido, o ícone vira a miniatura (o primeiro
  quadro, por um `blob:` do próprio aparelho), e a linha mostra a duração, o tamanho e "Trocar". Arrastar continua valendo
  no computador.
- **Pago é uma linha só:** o `.seg` R$/US$ e o campo. A moeda vale também para o vídeo (o rodapé diz).
- **O vídeo com os preços** é só a chave "Gerar o vídeo" desde 28/10/2026 (veja "Antes e depois de enviar"): o estilo vem da
  última pipeline e se ajusta no Estúdio, depois de identificar as cartas. Antes, eram as linhas Como o vídeo fica, Som e
  Roteiro, com um quadro de exemplo, e o dono achou ruim mexer no vídeo antes de ele existir.
- **O que ficou à vista:** o tipo, o vídeo, o valor pago, a chave do vídeo e a dos parceiros (consentimento não se esconde,
  pela LGPD).
- **Sem o Enviar preso embaixo:** a proposta tinha o rodapé fixo, mas no celular ele ficaria em cima do menu de baixo,
  que já flutua. Com o formulário curto (perto de duas telas), o Enviar fica no fim.
- **Armadilha:** `.form` e `.newgroup` são grid; sem `grid-template-columns: minmax(0, 1fr)`, a coluna implícita
  cresce até o carrossel de "Como foi gravado" e a página rola de lado no celular. E o resumo da linha (`.vrow .v`, sem quebra) precisa de
  `flex: 1 1 0; width: 0`: só com `min-width: 0`, a largura mínima da linha continua sendo o texto inteiro, e a coluna do
  lado da página da pipeline alargava em 320 px.

### Várias mídias e gravar (02/11/2026, pedido do dono)
O dono pediu para escolher mais de uma mídia ("cada mídia deriva uma pipe nova com as configurações selecionadas") e para
gravar direto do cardline, com as duas câmeras quando der, a frontal pequena num canto e editável depois (dividir a tela,
reposicionar). A pesquisa (curta): o **Dual** do Instagram grava a traseira e põe a frontal num retângulo pequeno que se
arrasta para qualquer lugar ([PetaPixel](https://petapixel.com/2022/07/29/instagram-launches-new-dual-camera-feature-similar-to-bereal),
[Business Insider](https://www.businessinsider.in/tech/apps/news/how-to-use-dual-camera-feature-on-instagram/articleshow/93295328.cms));
o **Snapchat** também divide a tela, em cima e embaixo ou lado a lado ([Android Headlines](https://www.androidheadlines.com/2022/08/snapchat-dual-camera-feature.html)).
No navegador, abrir as duas câmeras ao mesmo tempo funciona em parte dos Android e não no iPhone
([WebKit, bug 238492](https://bugs.webkit.org/show_bug.cgi?id=238492)): o cardline tenta e confere se as duas continuam vivas.
- **As mídias são uma lista** (`.medialist`): uma linha por vídeo ou foto, com a miniatura, o nome, a duração e o tamanho
  ("com a câmera frontal" na gravação dupla, e um retângulo claro no canto da miniatura) e o ✕. Embaixo, lado a lado no
  computador e um embaixo do outro no celular, as duas linhas tracejadas de sempre: **Escolher os vídeos** (vira "Mais vídeos")
  e **Gravar agora**. Com duas ou mais, o rodapé diz que cada uma vira uma pipeline com as mesmas opções, e o Enviar mostra a
  conta ("Enviar e processar (3)"). Elas sobem uma de cada vez ("2 de 3 · Enviando 40%"); a que falha fica na lista, com o
  motivo em vermelho, e as outras seguem. Uma só vai para a página dela; várias, para Pipelines.
- **Gravar é uma tela inteira escura** (`.recdlg`), como o app de câmera: o fundo preto e as cores do tema escuro em qualquer
  tema (o vidro claro sobre o preto ficava sem contraste), o ✕ e o tempo no alto, o botão redondo vermelho no meio do pé (vira
  um quadrado gravando) e, à esquerda, trocar de câmera. Com as duas câmeras, a frontal fica no canto de baixo, como sai no
  vídeo, espelhada só na prévia (como toda câmera de selfie), e o **2 câmeras / 1 câmera** do alto troca. Parar mostra o
  vídeo gravado com **Gravar de novo** e **Usar este vídeo** (o principal). O ✕ some enquanto grava.
- **No Estúdio, a camada Câmera** (roxa, logo abaixo do Vídeo): "No canto", "Tela dividida" ou "Fora do vídeo" (listrada). A
  ferramenta tem o seletor dos três, o **Tamanho** (de 50% a 200%) e "Voltar ao canto". No canto, a câmera é uma peça do
  quadro (arrastar e pinça); a cópia leve dela (`/studio/camera`) toca no fundo, no lugar da peça, junto com o vídeo. Dividida,
  a prévia sobe o vídeo 25% e põe a câmera na outra metade, como o vídeo gerado, e a etiqueta vem do servidor já na metade do
  vídeo. A camada é de um vídeo: não vai para a próxima pipeline nem para os modelos.

### Deck: a imagem e o vídeo (03/11/2026, pedido do dono)
O dono mandou o print de um post do Instagram (a grade de um deck campeão de Lorcana, com a quantidade num hexágono no
canto de cada carta) e pediu o mesmo a partir de um deck da aba Listas, com o valor total, e um vídeo como o do cadastro em
pilha (#88), com um dedo tirando as cartas para um lado e para o outro.
- **A entrada é a página do deck:** o botão `ghost` ao lado de "Editar a lista" (a ação principal da tela continua o "+ Adicionar
  ao deck"). Ele cria a pipeline e abre a página dela (veja Exportar, abaixo).
- **A imagem** (`deck.jpg`, 1080×1440, o 3:4 que o Instagram mostra no feed e na grade do perfil desde 2025; antes era 1080×1350) segue o post: o nome do deck em cima, a grade com o maior tamanho de carta que cabe
  (`grid_layout`), a última linha no meio, o **selo da quantidade** (círculo escuro com o aro na cor do destaque, no canto de cima
  à direita) e a pílula do preço no pé da carta (só quando a carta tem 120 px ou mais). Embaixo, o painel do **Valor do deck**,
  com a data do preço e o logo do cardline. O fundo e as cores são os do estilo do overlay.
- **O vídeo** (1080×1920) não tem vídeo enviado: a pilha é desenhada (as bordas das cartas que faltam embaixo e à direita) e
  o polegar também (pele com o sombreado de um cilindro, unha perto da ponta), vindo do canto de baixo e saindo junto com a
  carta, um lado por vez. A etiqueta da carta sai junto com ela: a de baixo já aparece com o nome e o preço dela.
- **Na página da pipeline**, as cartas vêm uma vez cada (`.deckcard`, com o selo da quantidade sobre a imagem e "4× = …"), sem
  deslizar: a edição é na lista. O bloco do lado é "A imagem e o vídeo": a imagem (com Baixar) e, embaixo, o vídeo.
- **Exportar (03/11/2026, segundo pedido):** o botão da lista virou **Exportar** com o chevron, o menu do botão (`data-menu`,
  como o "+ Adicionar"), em decks e coleções: **Imagem** e **Vídeo** criam a pipeline na hora (o fundo padrão), e **Escolher o
  fundo** abre a Nova pipeline no tipo **Exportar** (a quarta cartinha, `.k-ex`: as cartas entram na grade e o total aparece),
  com a lista, o formato (`.seg` Imagem | Vídeo) e o fundo (seletor em menu, com a linha que explica cada um). Sem mídia: o
  bloco das mídias tem `data-kinds` e some. Na página da pipeline, embaixo da imagem (ou do vídeo), as linhas **Formato** e
  **Fundo** (`.vidbar`, o fundo é um botão de menu com a escolhida marcada; "Minha imagem" abre o seletor de arquivo) e o aviso
  de desatualizada com **Gerar a imagem**. O fundo padrão apaga as cartas do fundo do site (20%): com elas inteiras, o dono
  achou que concorriam com as do deck.
- **A proporção da imagem (03/11/2026, pedido do dono):** o dono montou um carrossel no editor do Instagram com música, que é
  de tela cheia (9:16), e a imagem 3:4 cortava dos lados ou sobrava faixa vazia. A linha **Proporção** (`.seg` Feed 3:4 |
  Stories 9:16, só na imagem) fica no formulário e na página da pipeline. A de 9:16 (`deckart.render_story`) é a mesma
  grade, desenhada entre 190 px livres em cima e 230 px embaixo (`STORY_SAFE`: os botões e a legenda do Instagram), sobre o
  fundo inteiro. A escolha fica em `prefs.deck_format`, e o Exportar do menu da lista já vem nela. Na página, a imagem tem
  `max-height: 80vh`, para a de 9:16 não passar da tela.
- **O carrossel (06/11/2026, pedido do dono com um post de carrossel de deck como referência de estrutura):** a terceira
  saída do Exportar. A estrutura veio da referência (capa com a arte, a primeira página com o bloco de topo, as pílulas e a
  curva, a grade de 6 colunas com o selo "1X"), e a identidade é a do cardline: o azul e o dourado (ou as cores escolhidas)
  no escuro, o creme no claro, a Poppins no texto e a Anton (já no projeto, OFL) nos títulos. Na página da pipeline, as
  páginas ficam lado a lado e rolam de lado (`.carpages`, `scroll-snap`, como o carrossel no Instagram), cada uma com
  "Baixar a N", e o **Baixar todas (ZIP)** embaixo. As opções são `.vidbar` como as da imagem; com três botões no Formato,
  a linha não cabia em 320 px: no `.videobox`, a `.vidbar` com `.seg` quebra a linha e os botões ficam à direita (o mesmo
  do "Onde assistir"). A arte da capa: as imagens do catálogo são pequenas (488 px no Lorcana, 674 px na grande), então a
  arte nítida fica numa janela arredondada e a página inteira é a mesma arte desfocada, tingindo o fundo (35% no escuro,
  16% no creme: mais que isso turva o claro). O local de Lorcana vem deitado na imagem e é endireitado antes do recorte. A
  Poppins não tem a seta "→": ela é desenhada.
- **O carrossel, segunda rodada (07/11/2026, pedido do dono):** sem a marca e o @ em cima (o conteúdo sobe para 64 px e a
  primeira página da lista ganha uma linha: 24 cartas). Da segunda página em diante, o fundo é a ilustração que o dono
  mandou (creme com moldura roxa, estrelas em cima, nuvens e castelo embaixo; fica em `data/` por ter marca da Disney). Ela
  é mais quadrada que o 3:4: só a faixa lisa do meio (24% a 76% da altura) estica, para a moldura e os enfeites não
  deformarem. Sobre ela, o texto é escuro e sem cor de destaque. O selo da quantidade é preto e branco (o roxo do destaque
  sobrava). O topo mudou para não ficar igual ao da referência: a carta especial à esquerda; à direita, o formato e as
  cores numa linha, o nome e a curva em colunas finas (sem título: os custos embaixo dizem o que é); as pílulas são
  cheias, com a contagem grande na frente do tipo.
- **No Início (03/11/2026, pedido do dono):** a exportação pronta vira um story como o da abertura (`feed.RUN_KINDS`): o
  primeiro slide é a imagem inteira (`.slide.export`, `object-fit: contain`, sem cortar o 3:4) ou o vídeo com `controls`; depois
  vêm as cartas uma vez cada, com o selo da quantidade (`.slideqty`) no canto da carta em 2,5D.
- **O vídeo realista (03/11/2026, pedido do dono com dois Reels de upgrade de deck):** a primeira versão desenhava a sleeve e
  o polegar, e o dono não viu diferença do desenho ("não parece em nada com um dedo de verdade"). Agora é uma filmagem de
  verdade (`plate.py`): um cadastro em pilha marcado como filmagem base, com as cartas da lista no lugar das filmadas. A
  pesquisa: é a troca de tela dos efeitos de cinema (o rastreio planar da Mocha, a máscara do que passa por cima e a luz
  transferida), não um vídeo gerado por IA, que inventa a arte e o texto das cartas. Nas opções, **Estilo** (`.seg` Desenho |
  Realista, só no vídeo e só com um modelo: `meta.video_bases`) e, com mais de um modelo, **Modelo** (seletor em menu). A
  cor da sleeve saiu (03/11/2026, o dono: "ficou melhor sem cor mesmo"): a sleeve é a da filmagem. O realista esconde o
  **Fundo** (é o da filmagem). A chave **Filmagem base do vídeo realista** fica em "Como foi gravado" do cadastro em pilha, só
  para quem administra, e ligada abre o nome do modelo (campo) e **Só para mim** (a filmagem de outra pessoa, para testar:
  as outras contas não veem). O dedo "meio translúcido" do print do dono vinha da máscara macia (o filtro guiado) e dos
  buracos onde o dedo parecia a carta: agora é sólido, com a borda suave de 1 a 2 px.
- **O realista em chroma key (03/11/2026, pedido do dono com um vídeo feito no Gemini):** o dono achou a filmagem base feia (os
  recortes do dedo) e mandou um vídeo de IA com as cartas verdes num fundo rosa ("coloquei cores chamativas pra ajudar"),
  pedindo a mão realista, o som de verdade, "mais focado nas cartas e menos nas mãos" e "um overlay de um sleeve opaco
  acompanhando". Virou o modelo padrão do realista (`chroma.py`): só as mãos ficam, e a pilha fica parada no meio (começou
  com 80% da largura e foi para 60%: veja abaixo). A primeira versão trocava o verde pela sleeve, e o dono reprovou no mesmo dia ("a base fica se mexendo e a carta
  parada", "muita rebarba"): o verde ampliado 2,3x trazia os blocos da compressão e balançava em volta da carta. Agora a
  pilha inteira é desenhada (sleeves, lateral, sombra) e do modelo vêm só as mãos e a luz. Na segunda conferência ("a pilha
  fica piscando", "mexe de forma estranha", "a mão serrilhada"): a luz do verde da IA tremula de um quadro para o outro, então
  ela só escurece a carta de cima, macia no tempo, e a lateral fica parada; a carta puxada começa na pilha e só anda para o
  lado (a medida no começo ia e voltava); a borda da mão é refeita na resolução do vídeo (macia e firme de novo), rente à pele;
  e a pele que fica toda dentro da pilha (a beirada clara da lateral da IA) não é mão. Na terceira ("a mão direita fica com
  alguns buracos"): só a pele com luz deixava de fora o dedo dobrado e o lado da mão na sombra; agora a mão começa na pele com
  luz e cresce para tudo o que não é carta nem fundo fora da pilha (dentro dela, só a pele com luz), com os recortes pequenos
  da borda fechados. Na quarta ("continua igual", o print com o indicador em cima e o polegar embaixo, soltos): a mão da IA faz
  um "C" em volta da pilha, com a palma bem à direita, e a beirada da tela (80% da largura) cortava antes da palma; o vão
  entre os dedos, com a sombra quase preta da IA, parecia buraco. A pilha passou a 60% da largura (a palma entra e fecha o
  "C"), a sombra da mão ficou mais suave e o contorno da mão ficou liso (os degraus dos blocos da compressão, ampliados,
  tinham de 15 a 20 px). Com a tela mais alta que o vídeo da IA, a mão some aos poucos onde o vídeo dele acaba. Na quinta
  (os prints com o lado de baixo do polegar circulado, "toda serrilhada"): a cor do vídeo da IA tem a metade da resolução e
  vem em blocos de 16 px, e ali, na sombra, só a cor separa a pele da carta; o contorno da mão agora é uma curva macia
  (`smooth_outline`, a média dos pontos ao longo dele), em cima da carta a mão é tudo o que não é verde, o dedo que atravessa
  a beirada da pilha é fechado, e a mão é recolorida: o brilho do modelo (resolução cheia) com a cor da pele com luz em volta
  (o lado de baixo do polegar vinha verde-oliva). Nada de deixar a borda translúcida: o texto da carta aparecia através do
  dedo. Com ele, as opções ganham **Sleeve** (seletor em menu com a amostra da cor, `.slvswatch`, nas
  nove cores mais comuns e "Outra cor", que abre o seletor de cor do aparelho, `#sleeve-other`) e o **Fundo** volta (sem escolher,
  a Mesa vista de cima). No botão, a amostra vem antes do nome e o nome fica à esquerda, como o texto dos outros campos
  (`.fieldbtn .slvswatch + span`: o `space-between` do campo jogava o nome para o meio). Com uma filmagem base, Sleeve e Fundo
  continuam escondidos (são os da filmagem).
- **Os modelos no Admin:** a seção **Modelos do vídeo realista**, depois dos vídeos dos parceiros, com o "+ Enviar modelo"
  (`.btn.ghost.small`) na linha do título e uma linha por modelo (a capa no lugar do leque, o nome e "Pronto" ou "Prepara na
  primeira exportação"). A linha inteira é um botão (`button.runrow.modelrow`, sem o fundo e a borda de botão) que abre o
  diálogo do modelo: Nome, a chave **Só para mim**, Salvar e "Apagar o modelo" embaixo (`.formdel`). Enviar é um diálogo com
  Vídeo (Escolher) e Nome, e o rodapé diz o que o vídeo precisa ter.
- **O filtro Exportações** (antes Decks) das Pipelines só aparece quando há uma pipeline de deck. Com cinco opções, o seletor rola de lado no
  celular: a opção marcada rola para a vista quando o filtro muda (`showRunKind`), e não a cada atualização, para não brigar com
  o dedo.

### O card do deslizar (23/10/2026, pedido do dono)
Acima do bloco das cartas (ou dos boosters) da pipeline, um `tipCard` ("Deslize para editar", id
`pipeline-deslizar`) ensina o gesto da lista: uma linha de mentira (o número, as duas imagens e duas barras de
texto, no fundo raso das linhas) desliza para a direita mostrando o Editar, volta, desliza para a esquerda
mostrando o Remover e volta, em 4,8 s, sem parar. Os botões têm as cores de verdade (destaque e perigo). Embaixo,
uma linha: "Arraste a carta para a direita para editar, ou para a esquerda para remover." Só aparece quando a lista
tem o que editar (a pipeline parada e com cartas); o ✕ fecha de vez, como todo card de explicação. Com
"reduzir movimento", a linha fica parada no meio, com os dois botões à mostra.

### Selo de beta e o modo recomendado (23/10/2026, pedido do dono)
- **Beta:** os recursos que ainda erram muito levam o selo **BETA** (`BETA`, `.betatag`) logo depois do nome da chave:
  **Conferir cada carta com IA local**, **Sugerir quais cartas são foil** e **Narrar o vídeo**. É informação, não ação:
  cinza, com contorno, em maiúsculas, 10,5 px. Na nova pipeline, a IA e a foil ficam juntas no grupo
  **Conferência**, com o selo no título, e o Roteiro é a última linha do vídeo, com o selo no rótulo. O selo também vai na chave de foil da pipeline e na de narração da pipeline do parceiro.
- **Recomendado:** em "Como foi gravado", a **Pilha** é o jeito que o scan lê melhor: a cartinha dela tem a borda e o fundo
  leve na cor do destaque, mesmo sem estar marcada, e o selo **Recomendado** (`.rectag`, cheio na cor do destaque) ao lado do
  nome. Marcada, ela fica com a borda da marcada e o ✓, como as outras; o selo continua.

### Seletor em menu (22/10/2026, pedido do dono)
- **Nenhum `<select>` nativo (começou na página da pipeline e nos diálogos dela):** cada um vira um botão
  com a cara do campo dos sets e das listas (`.fieldbtn.menusel`: o poço raso, o escolhido em texto normal e o chevron
  para baixo; até 23/10/2026 era `.btn.ghost`, e o dono reprovou por destoar do campo dos sets) que abre as opções no menu do "+ Adicionar" (`.menupop`), com a escolhida
  marcada (✓, fundo raso, sem cor). Lista longa (os sets) rola por dentro (`.menupop.long`); dentro de um diálogo o menu ganha
  fundo mais cheio, senão o texto de trás atravessa o vidro.
- **No app inteiro desde 24/10/2026** (pedido do dono, com o print do seletor do Android na nova pipeline e na ordem da
  coleção): os filtros da coleção (ordem, set, raridade, acabamento, idioma), os da página da lista, a nova pipeline (set
  das cartas, booster dos selados), os diálogos (estado e idioma do exemplar, moeda, selados, mídia, YouTube, conta do
  administrador) e o valor pago. Não sobra seletor do sistema em lugar nenhum.
- **O menu do seletor abre do começo do botão**, com pelo menos a largura dele (240 a 400 px); os menus de ação (o "+
  Adicionar") seguem alinhados ao fim. **Com mais de 12 opções** (os sets) o menu ganha um campo "Buscar" no topo, que
  filtra pelo texto sem acento e fica parado enquanto a lista rola; as setas andam só pelas opções que sobraram. Opções
  em grupo (`<optgroup>`, as vozes da narração) ganham o título do grupo em cinza. O ✓ da escolhida não desce sozinho de
  linha.
- **A opção de valor vazio é uma escolha** ("Todos os sets", "Detectar automaticamente", "Não informado"); só no select com
  `data-ph` (o "+ Adicionar set" da pipeline) ela é o nome do botão e fica fora do menu.
- **O jogo usa o mesmo menu** (`MENUS.game`, 24/10/2026): a pílula embaixo da marca abre o `.menupop`, com o ícone do jogo
  (`.menuitem.withicon`), o nome, quantas cartas a coleção tem dele e o ✓. Antes era um painel próprio (`.gamemenu`), com
  outro vidro, outra borda e outro marcador; o dono pediu os dois iguais.
- **Como foi feito:** `menuSelect(sel)` põe o botão ao lado do select e o esconde pela classe `.menusrc`; o select continua
  dono do valor (ler e mudar `.value`, trocar as opções, `disabled`, `hidden`, o `input` e o `change` funcionam como antes),
  então os formulários não mudaram. O botão leva as classes do select (`grow`, `cur`) e o id dele com `-menu`, e o CSS que
  mirava o select mira também o `.menusel` (ou o `#id-menu`). Um `MutationObserver` aplica a troca a todo select que entra
  na página, e os do `index.html` são trocados na carga.

### Cadastro: as listas da pipeline (16/10/2026)
- **Na nova pipeline (tipo cadastro)**, "Adicionar as cartas a listas" (com o "i") usa o componente "Carta em
  listas" (`cardListRow`/`cardListsDl`, o mesmo do detalhe da carta): uma linha por lista do jogo, com o nome (link),
  "coleção" ou "deck, exclusiva" em cinza, o progresso ("4 de 60") e a chave. As pílulas avulsas (`.listchip`) saíram
  (o dono pediu o componente padrão em 16/10/2026). "+ Nova lista" abre o nome e o tipo ali mesmo e vira uma linha
  "nova" com "Tirar": a lista só nasce com o envio (se o envio falhar, ela não sobra). Uma lista exclusiva (o deck
  nasce assim) fica sozinha: ligar uma troca as outras, e ligar uma compartilhada tira a exclusiva.
- **Na página da pipeline**, a seção "Listas" tem, para quem pode editar, o campo da escolha (`.fieldbtn`, o mesmo do filtro da
  coleção), que abre o diálogo "Escolher listas"; quem só vê as escolhidas tem linhas com o nome (link) e o progresso. Salvar com outra
  escolha reprocessa o registro: as cartas saem das listas antigas e entram nas novas.
- **Pedido do dono de 20/10/2026:** a escolha deixou de ser uma lista de chaves aberta na página (formulário e pipeline) e virou um
  campo com cara de seletor (não um botão), igual ao do filtro da coleção, que abre o diálogo e aceita mais de uma lista.

### Escolher listas (diálogo, 20/10/2026)
- **Um diálogo só** (`chooseLists`) para o filtro da coleção, a nova pipeline de cadastro e a página da pipeline: o componente
  "Carta em listas" (`cardListRow`/`cardListsDl`, o do detalhe da carta) em modo de escolha, ou seja, só as chaves: o nome sem link
  (um link tiraria a pessoa do diálogo), o tipo em cinza, o progresso e a chave. Várias listas podem ficar ligadas.
- **Como fecha:** o ✕ cancela (nada muda) e o botão principal, largo no fim, confirma ("Filtrar", "Escolher", "Salvar"). Ele devolve
  as escolhidas só no fim, então a página de trás não redesenha a cada chave (na pipeline, uma chave só reprocessa uma vez).
- **Só no cadastro:** "+ Nova lista" abre o nome e o tipo no diálogo e vira uma linha "nova" com "Tirar"; no filtro, "Limpar a escolha".
  A regra da exclusiva vale (uma exclusiva fica sozinha), menos no filtro, que só olha.
- **O campo que abre** é sempre o `.fieldbtn` (`listsField`/`listsFieldBtn`): cara de seletor, com o ">" no fim, e diz o que está
  escolhido ("Todas as listas" no filtro, "Nenhuma lista" na pipeline, o nome da lista ou "2 listas"). Nada de botão `.btn` para isso. O nome da lista quebra em vez de esbarrar no estado (`.listkv dt { flex: 1 1 auto; min-width: 0 }`).
- **Sem pesquisa da Apple** (pedido do dono): reaproveita o componente e o molde de diálogo dos formulários, sem controle novo.

### Abertura: a marca de lista nas cartas (16/10/2026)
- **Um componente só, "Carta em listas" (`cardListRow` + `cardListsDl`)**, nos três lugares onde uma carta aparece
  ligada a listas (o dono pediu a padronização em 16/10/2026, partindo do detalhe da carta): cada linha é o nome da
  lista (link; no deck de Magic, "· deck" ou "· side" em cinza), o estado (no deck, "2 de 4"; na coleção, "tem" ou
  "falta") e, se for o caso, a chave. No **detalhe da carta**, com o passo − 1 + e a chave de pôr ou tirar; na **linha da
  pipeline**, as listas em que a carta está marcada como nova, só para ver (sem o selo avulso que havia); no **editar a
  carta**, as listas que a carta toca (as que a têm e as marcadas), cada uma com a chave que marca ou desmarca. O
  estado é o de agora (a coleção já com a pipeline), então abrir a 2ª carta de um deck de 4 mostra "2 de 4". Se a
  pessoa tirou a marca de uma carta que o cardline tinha achado, "· sem marca de lista" em cinza.
- **Muitas listas:** o componente é uma `<dl>` de linhas e vai crescer junto (rolagem, busca ou grupos) quando uma
  carta tocar muitas listas; é o ponto único a mudar.
- **No editar da carta**, a seção "Listas" (com o "i") e "Voltar às automáticas" quando a marca foi editada. Trocar a
  carta descarta a edição (a marca vira a da carta nova).
- **No vídeo** (chave "Evolução das listas no vídeo", abertura): o cartão da lista é do estilo do painel do topo
  (fundo e destaque do tema), centralizado logo abaixo dele, com uma linha por lista (até 3 e "+ N listas"): à
  esquerda o leque das cartas da lista (as 3 que ilustram a lista na página, a mais valiosa no meio e por cima, as
  outras inclinadas), e ao lado o nome, "4/10" (ou "COMPLETA", em verde), a barra e "faltam R$ x" (o que falta para
  completar, em cinza, que desce junto com a barra e some quando fecha). A barra e o valor sobem/descem em 0,8 s
  depois da etiqueta da carta, e o cartão some em 3,4 s ou antes da próxima carta marcada. Desligada, o vídeo sai igual ao de antes.
- **Regra:** a carta é nova para uma lista quando ela está na lista (a exata na coleção, o nome no deck, no deck ou no
  sideboard) e a coleção de antes da pipeline ainda não tinha as cópias que a lista pede. A lista exclusiva fica com a
  cópia sozinha; as compartilhadas dividem a mesma. Cada carta que conta vale para as seguintes do vídeo.

### O roteiro do vídeo (26/10/2026, pedido do dono)
**Desde 02/11/2026 as falas moram no Estúdio** (veja "O Estúdio do vídeo"): o card do Roteiro saiu da página da pipeline. O
que vem abaixo é a história de como cada fala chegou às duas perguntas (quem fala e se aparece na tela), que continuam valendo
no painel da fala.
- **O painel "Roteiro"** (antes "Narração"), na coluna do lado da abertura: o título com a origem ("automático",
  "editado por você") e o Desligar; embaixo, o menu **Todas as falas**, a voz do narrador e as falas. Desligado, o `.seg`
  do modo (**Narrador | Texto na tela | Os dois**) escolhe como o roteiro automático começa, antes de **Editar este vídeo**.
  Ligado, o modo saiu da tela (28/10/2026): ele dizia o mesmo que as escolhas de cada fala, e não ficava claro quem ganhava.
  Agora ele mora em dois menus que agem e não ficam marcados: **Todas as falas** (aplica Narrador e texto, Só o narrador
  ou Só o texto a todas, no rascunho) e **Escrever outro roteiro** (o modo do roteiro novo, com a confirmação de antes).
- **Cada fala é um bloco separado por uma linha fina** (sem caixa): ▶, o menu **Quando** (Capa, "7 · Nome da carta",
  Resumo; escolher põe o instante logo depois de a carta aparecer) e o instante em segundos para o ajuste fino, o ✕; o
  texto; e duas perguntas, cada uma no seu controle (28/10/2026, pedido do dono: "voz, na tela e gravar tá confuso"):
  - **Quem fala:** um `.seg` **Narrador | Você | Ninguém** (`lineWho`). Antes eram os chips Voz e Na tela e o 🎤 Gravar
    lado a lado, e "Voz" mudava de sentido depois de gravar ("Sua voz").
  - **Você** abre a linha de baixo (`.lsub`) com o **Gravar** vermelho (`.recbtn`, a bolinha que vira quadrado enquanto grava,
    como o Gravador do iPhone; "Parar · 5 s"). Gravado, viram **▶ Ouvir** e **Gravar de novo**. Até gravar, a fala não
    tem voz (`who: 'voce'` guarda a escolha no rascunho). Trocar para Narrador ou Ninguém tira a gravação da fala, e
    voltar para Você a traz de novo (`kept`): o "Tirar" saiu.
  - **Na tela:** a chave (`.switch`). Ligada, vêm os menus de estilo e posição, o **Ajustar no vídeo** e as bolinhas de cor
    (`.cpswatch` de 24 px). Desligar e ligar de novo volta ao estilo de antes (`oldTela`).
  - **A frase do que acontece** (`.lsays`, `lineSays`): "O narrador fala, e o texto aparece na tela.", "Ninguém fala: o
    texto só aparece na tela." A fala que não sai no vídeo (ninguém fala e sem tela, ou Você sem gravação e sem tela)
    fica com a frase em vermelho, e o **Salvar e refazer o vídeo** só volta quando ela se resolve.
  - Em 320 px, o seletor de quem fala desce para baixo do rótulo (três opções não cabem ao lado dele).
- **O lugar, o tamanho e o giro do texto ficam no Estúdio (28/10/2026):** o **Ajustar no vídeo** de cada fala abre o
  Estúdio na ferramenta Textos, com o texto escolhido no quadro (veja "O Estúdio do vídeo"). Antes, o **Ver** abria uma
  prévia só daquele texto, com o arraste, a pinça e o giro (26 e 27/10/2026); o que ele ensinou ficou no quadro do Estúdio:
  o arraste começa depois de 4 px, perto de 0° e de 90° o giro trava reto, "120% · 15°" aparece em cima durante o gesto,
  e o gesto nunca é o único caminho (os controles Tamanho e Giro, o menu Lugar e as setas do teclado).
- **Os menus da fala dividem a linha** (`flex: 1; width: 0` no `.menusel`): o nome comprido da carta ("12 · The Islands I
  Pulled From the Sea") alargava a coluna no celular. O `.narr` tem `grid-template-columns: minmax(0, 1fr)` pelo mesmo
  motivo.
- **A música de fundo** fica na ferramenta **Som** do Estúdio (era a folha Som até 28/10/2026): a linha "Música" com o
  menu (`.menusel`: "Sem música", "Livres para usar", "Suas músicas" e, no fim, "Enviar uma música…") e o ▶ ao lado
  (`.btn.ghost.small`, o mesmo das vozes). "Apagar esta música" (`.linkbtn.danger`) aparece no rodapé só com uma
  música enviada escolhida.
- **O volume da música (26/10/2026)** vem logo abaixo, só com uma música escolhida: o controle deslizante (`.musicvol`,
  na cor do destaque, como o zoom da foto e o tamanho do texto), o número em % e, na página, o **Ouvir**
  (`.btn.ghost.small`), que toca 10 s do vídeo com a música naquele volume (vira ■ para parar). É a linha "Volume" da
  ferramenta Som; o Ouvir espera a música escolhida chegar ao servidor (a prévia usa a guardada).

### Estilo do overlay: cores, painéis (caixa, vidro ou sem caixa) e fundo do site (16/10/2026)
- **Onde:** na ferramenta **Estilo** do Estúdio (28/10/2026; antes, a folha da linha Estilo). Ao lado do seletor
  de cores ganha o grupo "Estilo", com duas chaves (cada uma com o seu "i"): **Vidro líquido** e **Fundo de cartas do
  site**. A prévia mostra o efeito (`.ovpreview.glass` e `.site`). Os dois valem com o vídeo com overlay ligado.
- **Vidro líquido:** os painéis do vídeo (o do topo, a etiqueta, o cartão das listas, a capa e o resumo) ficam
  translúcidos, com a mesma conta do `glass.css` do site: o que está atrás sai borrado e com as cores a 180%, o véu
  de 42% da cor do painel, o reflexo branco que vai de 18% a 3% de cima para baixo, o reflexo mais forte na borda de
  cima e a borda acesa. **Com o fundo de cartas ligado, o vidro mostra o fundo do site atrás dos painéis, também no
  meio do vídeo** (o dono pediu em 16/10/2026: "o fundo era para ser levado para os cards também"); sem ele, mostra o
  vídeo borrado. A primeira versão escurecia demais e ficava cinza, sem o aspecto do site.
- **Sem borda a mais:** no vidro, a etiqueta da carta perde a faixa de raridade da esquerda (a raridade já está na
  pílula) e o reflexo de cima é um fio de 1,5 px: nenhum lado do painel fica com a borda mais larga. As cores da
  raridade (a pílula, os quadradinhos do painel do topo e as bolinhas do resumo) ficam vivas como as séries do gráfico
  da home (`VIVID`, em `overlay.py`: as cores do sistema da Apple, azul, laranja, verde, índigo…); a comum fica
  cinza-claro. No painel sólido, nada muda.
- **Logo do cardline no vídeo:** o ícone da marca do jogo (`web/brand/<jogo>-dark-icon.png`), no canto de cima à
  esquerda, no tamanho e na transparência do logo da pessoa (110 px num vídeo de 1080, 60%), da capa ao resumo. Chave
  "Logo do cardline no vídeo": no plano grátis ela fica ligada e travada, com o "i" dizendo por quê.
- **Fundo de cartas do site:** a capa e o resumo trocam o vídeo desfocado pelo fundo do site: o fundo escuro com o véu
  das duas primeiras cores do jogo e as cartas sem desenho nas quatro cores (paradas no vídeo; no site elas flutuam).
  As cores de cada jogo são as do `glass.css` (`GAME_COLORS`, em `overlay.py`).
- **Combinações prontas:** Lorcana, Magic e Pokémon são as do site: o fundo escuro do site (`#060914`) com o véu de
  16% da 1ª cor do jogo, a 2ª cor no destaque e o texto branco (Lorcana azul e rosa, Magic vermelho e laranja,
  Pokémon azul e amarelo).
- **Nome:** "Vidro líquido" é o nome que o site já usa (veja o começo deste documento); o dono pediu para ver um nome
  melhor, então fica uma sugestão aberta: "Vidro" ou "Efeito vidro".
- **Painéis: Caixa | Vidro | Sem caixa (26/10/2026, pedido do dono):** "um mais simples, onde não tem o box de fundo,
  só o valor indo somando em outro valor". Vidro e sem caixa são jeitos de desenhar o mesmo painel, então a chave do
  vidro virou um `.seg` de três (com o "i" explicando cada um) e o nome ficou "Vidro", a sugestão em aberto acima. Sem
  caixa (`"minimal": true`): nenhum painel tem corpo (`Sprite.body` só liga o contorno do texto, 7,5% da letra, escuro;
  claro num texto escuro). O painel do topo vira só o total, grande, de tudo o que já saiu (um número só, mesmo com
  vários boosters); a etiqueta vira só o preço, grande, na cor da faixa de preço, e é ele que voa até o total (no
  painel sólido, a etiqueta fica e uma cópia voa). Na capa, sem o ícone do painel, o booster voa até o total e some no
  caminho. A prévia (`.ovpreview.minimal`) esconde o resto e põe o contorno com `text-shadow`. O chip da pipeline diz
  "Sem caixa".

### Editor de sets do cadastro, no padrão das listas (19/10/2026)
- **O pedido do dono:** o editor de sets deve ser como as listas (deck e coleção): a 1ª linha é o **Automático** e as outras são
  os sets, cada um com a sua chave; os sets não aparecem todos, então acima da lista fica um autocomplete, e o set escolhido
  entra na lista já ligado, podendo ser desligado; o que o reconhecimento achar no vídeo também aparece ligado.
- **Como ficou:** `setsEditorHtml` (as linhas com `kv()` e `cardListsDl`, como `cardListRow`, com o nome do set e uma linha
  pequena embaixo: "achado no vídeo", "incluído por você", "escolhido por você", "apareceu de leve no vídeo") e `setPicker`
  (o mesmo padrão da busca de pessoas: `input[type=search]` e `ul.pickcards`; filtra no navegador os sets baixados, mostra até 8,
  e Enter escolhe o primeiro). Vale na página da pipeline de cadastro e no formulário da nova pipeline; a abertura continua com o
  seletor de um set só.
- **O que cada chave faz:** com o Automático ligado, o set achado desligado sai do scan (`skip_sets`) e o set que você pôs entra a
  mais (`more_sets`); desligar um que você pôs o tira da lista. Desligar o Automático fixa a lista com os sets ligados
  (`set_hint`), e ligá-lo de novo volta a achar sozinho. Uma só chamada (`PATCH scan_sets`) muda tudo e deixa a pipeline para
  reprocessar (o aviso de que as correções se perdem sai uma vez por pipeline).

### Editor de sets: o campo e o diálogo (20/10/2026)
- **O pedido do dono:** os sets seguem o conceito das listas da pipeline: um campo com cara de seletor (`.fieldbtn`) que diz o que está
  ligado ("Nenhum set", o nome do set ou "3 sets") e abre um diálogo. O **Automático fica fora**: a linha com a chave
  logo ACIMA do campo (pedido do dono de 22/10/2026: primeiro o modo, depois os sets). O **autocomplete e a lista de sets vão para dentro** do diálogo.
- **Como ficou:** `setsEditorHtml` (o campo + a linha do Automático; só para ver, as linhas de antes) e `chooseSets` (o diálogo:
  `setPicker` no alto, a lista com uma chave por set, "achado no vídeo", "incluído por você" etc.). O set buscado entra no alto da
  lista, já ligado. O ✕ cancela e o botão principal confirma ("Escolher" no formulário, "Salvar" na pipeline), então a pipeline
  recebe uma escolha só (`saveRunSetsFrom`) e o aviso de reprocessar sai uma vez. Sem o Automático, o diálogo exige um set ligado.
- **Sem pesquisa da Apple:** reaproveita o campo e o molde do diálogo "Escolher listas".

### Leque das cópias: a foto de cada cópia e o carrossel no detalhe da carta (19/10/2026)
- **O pedido do dono:** (1) na linha de cada cópia, no detalhe da carta e na negociação, a foto da própria cópia (o recorte do
  scan) para ver o estado dela; (2) no alto do detalhe, a imagem oficial na frente e as cópias em leque atrás, com setas
  laterais que trazem a próxima cópia para a frente, como um carrossel.
- **Pesquisa (Apple HIG, lida em 19/10/2026 pelo JSON da documentação, porque a página renderiza com JavaScript):**
  - *Page controls* (`developer.apple.com/design/human-interface-guidelines/page-controls`): "Use page controls to represent
    movement between an ordered list of pages"; "More than about 10 dots are hard to count at a glance"; "Center a page control
    at the bottom of the view"; toque é interação discreta e arrastar é contínua; "Avoid animating page transitions during
    scrubbing". Com mais de ~10 cópias, o contador "3 de 12" no lugar dos pontos.
  - *Scroll views* (`.../scroll-views`): "Consider supporting page-by-page scrolling if it makes sense for your content";
    "Consider showing a page control when a scroll view is in page-by-page mode"; "displaying partial content at the edge of a
    view indicates that there's more content in that direction". O leque já faz isso: a borda das cartas de trás mostra que há mais.
  - *Zoom:* "If you support zoom, set appropriate maximum and minimum scale values" e o toque duplo amplia e reduz (Fotos, em
    `UIScrollView`/"Zooming by Tapping"). A foto da cópia abre ampliada ao tocar, com limites de ampliação.
- **Decisões:**
  - A imagem oficial é a primeira do leque e as cópias com foto vêm depois, na ordem em que entraram. Cópia sem foto (posta
    à mão) não entra no leque; sem nenhuma cópia com foto, nada muda no detalhe.
  - As setas são botões de verdade (`aria-label` "Cópia anterior" e "Próxima cópia") e também respondem às setas do teclado
    e ao arrastar (sem animar durante o arrasto). A legenda embaixo diz de onde veio: "Imagem oficial" ou "Sua cópia · pipeline
    #89, aos 24 s" (num cadastro de foto, sem os segundos). Quem muda o "prefers-reduced-motion" não vê a transição.
  - Tocar numa linha da lista de cópias traz aquela cópia para a frente do leque, e tocar na carta da frente abre a foto grande.
  - Na negociação o leque mostra só as cópias oferecidas, em modo só leitura; quem vê é quem participa da negociação.
  - Privacidade: o recorte é do que já é mostrado nas pipelines (`SHOWN_FILES`); a página de outra pessoa mostra o recorte só
    das cópias que ela deixou à vista.
- **Dados:** cada cópia guarda o recorte do scan (`collection.crop`, esquema 33); `collection.backfill_crops` preenche as cópias
  de antes ao iniciar o servidor. A coleção devolve `crop` em cada cópia e a negociação, em cada item.
- **Como ficou:** `fanHtml`/`fanShow`/`wireFan` (o leque, com `--d` e `--ad` em cada carta: o deslocamento até a da frente), setas,
  teclado, arrastar (só ao soltar), pontos (até 10) ou o contador "3 de 12", a miniatura em cada cópia da lista (liga a que está na
  frente) e `photoZoom` (um `<dialog>` à parte, na frente do detalhe: toque duplo amplia até o dobro). Na negociação, cada item com
  foto ganha a miniatura (`.tradephoto`), que abre ampliada.
- **Da cópia para a pipeline (19/10/2026):** o "Abertura #N" / "Cadastro #N" da cópia abre a pipeline com `?t=SEGUNDOS` (só vídeo):
  o player do "Original enviado" vai ao instante da carta, meio segundo antes, e a tela rola até ele (`runSeek`, `seekOriginal`;
  espera o `loadedmetadata`, porque o navegador ignora `currentTime` antes dele). Foto não leva o `t`.
  Desde 20/10/2026, o horário de "No vídeo" ("carta 6 · ▶ 11,8 s") também é esse link, e ele leva `&carta=UID` (a carta no scan): o
  player abre **parado** no quadro do rastro em que a carta tem os quatro cantos à vista e mais pontos (`wholeMoment`, o mesmo
  critério do recorte), porque o começo dela pode ser a carta entrando, cortada. Parado, o contorno e "Neste momento" já a mostram.
  Armadilha: o `close` do `<dialog>` chega depois da navegação do link, e o `syncUrl` dele tirava o `?t=`; ele só arruma o
  endereço se a tela ainda é a Coleção.
- **Outras impressões (20/10/2026):** a coleção separa a carta por impressão, acabamento e idioma, mas o deck conta pelo nome. Quando
  há outras entradas da mesma carta (mesmo nome e subtítulo), o detalhe ganha, em "Preço de hoje", embaixo de "Na coleção", a linha
  "Outras impressões" (um botão por entrada: "AKH 48 · PT · foil · 2 ×", que abre aquela entrada) e "Ao todo, pelo nome", a soma que
  o deck usa. Sem isso, o detalhe aberto pelo deck dizia "3 de 3" na lista e "1 ×" na coleção.

### Detalhe por exemplar: referência e exemplar (20/10/2026)
- **O pedido do dono:** o carrossel trocava só a imagem. Ele quer que troque também os dados, separando o que é da carta (a
  referência) do que é de cada exemplar: "posso ter 5x o mesmo Jafar, cada um num idioma, estado, foil ou não, em decks
  diferentes", e cada exemplar terá várias fotos e, depois, clipes (o plano das próximas etapas está em `docs/decisoes.md`).
- **Decisões:**
  - O detalhe é da **impressão** (`card_id`): o leque junta os exemplares de todas as entradas da carta (cada entrada da grade é
    um acabamento e um idioma), na ordem em que entraram. A grade continua separando por foil e idioma.
  - Todo exemplar entra no leque, com ou sem foto. Sem foto nem clipe, aparece uma **carta modelo** (`noMediaCard`, 20/10/2026,
    pedido do dono): no tamanho da carta, fundo opaco (`--bg`: o `--panel` do vidro é translúcido e deixava ver as cartas de trás)
    com um tom raso do texto, borda tracejada, o ícone da câmera, "Sem foto deste exemplar", o nome e as marcas e, para o dono,
    "+ Foto ou clipe". A imagem oficial ali passaria por foto do exemplar. A carta modelo não amplia ao tocar, e a miniatura
    da lista "Exemplares" é a mesma ideia (a câmera num quadro tracejado). A legenda diz "· sem mídia".
  - **O painel ao lado acompanha a carta da frente** (`refPane`/`copyPane`, trocados pelo `show` do `openCard`): com a imagem
    oficial, a referência (set, número, ano, raridade, cor, tipo, "Preço de hoje", outras impressões, o gráfico e
    a lista "Exemplares"); com um exemplar, "Este exemplar" (idioma, acabamento, origem, onde no vídeo, Editar e Remover no
    título do grupo), "Valor" (hoje e na entrada) e "Listas" (a chave de cada lista sua) e "Troca" (Reservado · Liberar), com o
    gráfico do acabamento dele e só o ponto dele. O título fica com o nome no idioma do exemplar e o subtítulo
    "Versão · Exemplar 2 de 5".
  - A lista "Exemplares" da referência é uma linha por exemplar (`.copypick`: miniatura, "Exemplar 2 · PT · Foil", origem,
    data, reservado ou na negociação e o valor de hoje). Tocar traz o exemplar para a frente do leque e rola até ele. As
    ações moram no exemplar, não na linha: uma por lugar.
  - No perfil de outra pessoa, o exemplar mostra "Situação" (livre ou reservado) e o "Tenho interesse" do acabamento e do
    idioma dele.
  - O endereço guarda o exemplar (`&exemplar=ID`), e editar ou liberar volta ao mesmo exemplar.
- **Estado de conservação (etapa 2):** a linha "Estado" do exemplar tem a etiqueta neutra `.condpill` ("LP", sem cor: é dado,
  não estado da tela, como o `.langtag` mas cinza) e o nome ("Pouco usada"; "· sugerido pela IA" quando a IA deu). Em "Valor",
  com estado abaixo de NM, a linha destacada é "Hoje, LP: estimado US$ 0,31" e embaixo "Mercado (NM)"; sem estado, só "Hoje".
  O campo é um `select` no formulário (Editar e Adicionar), com o "i" explicando os fatores. A etiqueta aparece também na
  lista dos exemplares, na legenda do leque e em cada carta da negociação.
- **Fotos e clipes (etapa 3):** pesquisa no HIG (lida em 20/10/2026 pelo JSON da documentação):
  - *Accessibility* (`.../accessibility`): "Avoid autoplaying audio and video content without also providing controls to start
    and stop it"; com o Reduce Motion, "reducing automatic and repetitive animations".
  - *Playing video* (`.../playing-video`): "Use the system video player"; "Always display video content at its original aspect
    ratio".
  - Decisões: o clipe da capa só toca na frente do leque, mudo e em loop, com um botão redondo de pausar/tocar no canto
    (`.fanplay`); com o "reduzir movimento", fica no pôster. Ampliado (`mediaZoom`, o antigo `photoZoom`), é o `<video controls>`
    do navegador, na proporção do arquivo. A grade (`.mediagrid`, como a do app Fotos) tem miniaturas na proporção da carta,
    o selo "▶ 0:03" do clipe e "Capa" na capa (só com mais de uma mídia). As ações do dono (Usar como capa, Remover) ficam no
    ampliado, não na grade: uma por lugar. O "+ Adicionar" fica no título do grupo (`kvHead`), como o "+ Mais um".
  - O formulário de envio mostra a prévia do arquivo escolhido e o "Mostra" (frente, verso, detalhe, reflexo; o vídeo já vem
    em reflexo). **Armadilha:** o botão "Escolher outro arquivo" num `p.center` subiu 32 px sobre o vídeo (a margem negativa
    dele); ficou num `.mediachoose`.
- **Clipe do vídeo sob demanda (etapa 4):** quando o exemplar veio de um vídeo que ainda está no cardline e não tem o clipe
  do scan, "Fotos e clipes" ganha a nota "O vídeo da pipeline #N ainda está aqui: Tirar o clipe da carta do vídeo" (`linkbtn`,
  ação terciária junto do que ela muda); durante o recorte, o texto vira "Recortando o clipe…".
- **Escolher o exemplar (etapa 5):** o "Fica em" (um `select`) saiu no mesmo dia: as chaves das listas foram para o exemplar
  (veja "No detalhe da carta", acima), e "Troca" virou um grupo à parte, só com "Reservado · Liberar". No perfil de outra pessoa, o
  exemplar tem o principal "Tenho interesse neste" (a única cor da tela), com a frase do que acontece embaixo; reservado,
  só a frase. Na negociação, a miniatura de cada cópia é a capa dela, com o número de fotos e clipes no selo.
  Desde 20/10/2026 (pedido do dono), tocar na carta da negociação abre **o mesmo detalhe da coleção** (`openTradeCard`): o leque
  com a imagem oficial e só o exemplar que está na negociação, a referência inteira (sem "Na coleção" e "Outras impressões",
  que são da coleção de alguém) e o exemplar só para ver, com "Na negociação" (de que lado e quem pôs) no lugar de "Troca". A
  imagem oficial abre na referência; a foto e o resto da linha, no exemplar. O seu exemplar tem a pipeline, o instante no vídeo
  e o valor de quando pegou, e o link "Abrir na sua coleção" (para editar); o da outra pessoa diz só o tipo e a data de onde
  veio. A carta pode ser de outro jogo que o escolhido, então os rótulos do detalhe saem do jogo dela (`tradeView`, `curGame`).
  **Armadilha:** no celular o `.dlg .body` era `1fr`, que não encolhe abaixo do conteúdo: aos 320 px o detalhe (da coleção
  também) saía pela direita. Virou `minmax(0, 1fr)`, e o gráfico aceita até 200 px.
  **Armadilha:** o detalhe aberto pelo endereço chega antes das listas, e as chaves sumiam; o `loadLists` redesenha o painel
  aberto (`redrawPane`). E um `<dialog>` novo precisa de `dialog.dlg.classe` para o `padding`: o `dialog.dlg` (padding 0) ganha
  de uma classe só.
- **Interesse por exemplar (20/10/2026, pedido do dono):** quem pede escolhe o exemplar, porque o estado e as fotos mudam
  de um para outro. O botão do card na grade do perfil de outra pessoa diz "Tenho interesse" com um exemplar livre e
  "Escolher exemplar" com mais de um (abre o detalhe no primeiro livre). A referência não tem botão de interesse: uma frase
  "Para negociar, escolha o exemplar" com o `linkbtn` "Ver o exemplar livre"/"Ver os N livres" (`refInterest`). No "+ Pedir" e
  "+ Oferecer" da negociação, a linha da carta com mais de um exemplar livre abre (aria-expanded) as linhas dos exemplares,
  recuadas (`.picksub`): a capa ou a câmera tracejada, o estado, a origem, quantas fotos e o valor no estado.
- **A ordem do exemplar (20/10/2026, pedido do dono):** o nome, as "Fotos e clipes" logo embaixo dele, "Este exemplar",
  "Listas", "Troca" (e o interesse, no perfil de outra pessoa) e, no fim, "Valor" junto com o gráfico.
- **As chaves das listas no exemplar (20/10/2026):** o dono trocava rápido entre elas, e cada toque mandava um pedido e
  redesenhava o detalhe inteiro; o redesenho no meio voltava as chaves e os pedidos se atropelavam. Agora a chave muda na
  hora (o estado é do `<input>`), as trocas esperam 0,7 s depois do último toque e vão num envio só (`listsWait`,
  `PUT /api/collection/{id}/lists`), um envio por vez; o que muda enquanto ele vai segue no próximo, e o detalhe só se
  redesenha quando nada falta enviar. Trocar de exemplar ou fechar o detalhe manda na hora. O título do grupo diz "…",
  "Salvando…" e "Salvo" (`#lists-state`, `aria-live`). **Armadilha:** o `Map` guarda a ordem do primeiro toque de cada
  chave; a ordem que vale é a do último (a exclusiva tira das outras), então a troca repetida sai e entra de novo no fim.
- **A chave da lista exclusiva (20/10/2026, pedido do dono):** é roxa quando ligada (`.switch.excl`, `--on-excl`: o
  systemPurple da Apple, rgb(175 82 222) no claro e rgb(191 90 242) no escuro), com a palavra "exclusiva" na cor à direita,
  junto da chave (`.excltag`, no `dd`: o nome da lista é que quebra; o dono pediu assim), para não depender só da cor. A tela aplica a regra no toque, antes de salvar: ligar a exclusiva
  desliga as outras, e ligar outra desliga a exclusiva; o servidor faz o mesmo ao salvar. É a única exceção ao "estado
  sem cor" além do verde da chave: a cor avisa que essa chave mexe nas outras.
- **Armadilha:** a atualização da coleção (o polling) refaz as entradas. Uma entrada guardada antes não está mais em
  `entries`, e o `printCopies` a juntava de novo ("Exemplar 1 de 5" com 3). O `openCard` troca a entrada recebida pela de agora
  (mesma carta, acabamento e idioma).

### Conferência no original (20/10/2026)
- **O pedido do dono:** conferir as cartas de uma pipeline era baixar a carta e procurar no vídeo. Agora o player do
  "Original enviado" desenha por cima do vídeo o que o scan viu em cada quadro (o `track.json`, por `GET /api/runs/{id}/track`,
  pedido uma vez, na primeira vez que o vídeo toca ou muda de instante).
- **Como ficou:** um `<svg class="origmarks">` sobre o `<video>`, com `pointer-events: none` (os controles do navegador
  continuam funcionando), nas coordenadas do vídeo dentro do player (`checkMarks` desconta as faixas pretas do
  `object-fit`). O contorno da carta identificada no instante é amarelo e cheio, e as outras que o scan viu ficam
  tracejadas e brancas; o nome e os pontos vão em cima, com contorno escuro no texto para ler sobre qualquer imagem. A cor
  é fixa, como a prévia do overlay, porque fica sobre o vídeo. O desenho segue o `requestAnimationFrame` enquanto toca e
  o `seeked`/`timeupdate` parado.
  - "Neste momento" (`checkNow`), embaixo do player: a carta cuja janela (`t` a `t_end`) contém o instante, com o recorte, a
    imagem oficial, o número, o set e a janela; tocar leva à linha dela na lista (`goRow`, a linha pisca). A linha da carta
    do instante ganha a borda amarela (`li.now`).
  - Na lista, o tempo de cada carta virou o botão "▶ 12,4s" (`orig-seek`), que leva o original a meio segundo antes e toca.
  - "Ampliar o vídeo" abre um `<dialog>` à parte (`bigCheck`): o vídeo à esquerda e "Neste momento" à direita (no celular,
    embaixo), começando e terminando no instante do player pequeno. No computador, a coluna do lado era estreita demais.
    No celular o vídeo tem a largura toda e escondia o ✕ do canto (23/10/2026): o ✕ fica por cima (`z-index`) e o diálogo
    ganha uma faixa de 58 px no alto só para ele.
- **O contador (20/10/2026, pedido do dono):** em cima de "Neste momento", "12 de 31 cartas identificadas até aqui" (as cartas
  com `t` até o instante) e uma barra fina na cor dos contornos.
- **Armadilha:** o mesmo nome em duas impressões no mesmo quadro sobrepunha os rótulos; o nome vai uma vez só, na de mais
  pontos.

### Página de endereço que não existe (404, 20/10/2026)
- **O pedido do dono:** um caminho errado mostrava o JSON `{"detail":"Not Found"}`. Agora quem pede uma página (o navegador,
  `Accept: text/html`, fora de `/api/`) recebe `web/naoencontrada.html` com o 404: o fundo do vidro, um cartão no meio com uma
  carta virada e o "?", "404" pequeno, o título "Esta carta não está no baralho", uma frase do que pode ter acontecido, a
  ação principal "Ir para o cardline" e os links do termo, da política e do contato. A API e os arquivos continuam com o JSON.
- **Armadilha:** o arquivo não se chama `404.html`: o `StaticFiles(html=True)` serve um `404.html` sozinho, cru, sem a versão
  do CSS e com o endereço relativo (num caminho com pastas, o `app.css` relativo quebra). Com outro nome, o 404 chega ao
  tratamento do servidor, que passa a página pelo `page_html`.

### Modo de gravação do cadastro: cartinhas em carrossel (20/10/2026)
- **O pedido do dono:** escolher o algoritmo (como o vídeo foi gravado) na criação e na edição da pipeline, em cartinhas num carrossel;
  depois, cada uma ganha uma animação de como gravar.
- **Pesquisa:** as mesmas notas do leque (HIG, *Scroll views*: "displaying partial content at the edge of a view indicates that
  there's more content in that direction"; não é paginação, porque as cartinhas são mais estreitas que a tela, então sem page control).
- **Como ficou:** `modePickerHtml`/`bindModePicker`: um `radiogroup` de verdade (cada cartinha é um `label` com `input[type=radio]`
  invisível por cima, então teclado, leitor de tela e o grupo vêm do navegador). Cartinhas de 132 px no celular (a terceira aparece
  pela borda) e de 150 a 220 px no computador; `scroll-snap-type: x proximity`. A marcada é uma borda e um fundo mais cheios, com um
  ✓, sem cor (princípio 2). Escolher rola o carrossel até ela, e redesenhar (`patchModes`) guarda a posição da rolagem.
- **Onde:** "Como foi gravado" no formulário do cadastro (some com foto) e antes dos sets na página da pipeline (desabilitado
  enquanto roda ou para quem só vê). Na pipeline, mudar descarta as correções, então avisa uma vez (`confirmRescan`, o mesmo aviso dos
  sets). No automático, a marcada é o jeito que o scan usou (`scan.json`, `video_mode`), com uma linha que diz que foi identificado sozinho; o carrossel abre já mostrando a marcada. Os desenhos de traço saíram: cada cartinha tem a animação do seu modo (veja abaixo).
- **A animação de cada modo** (`MODE_ANIM`, `.modeanim`, 23/10/2026, pedido do dono): só CSS, em laço, 64 px de altura. A carta
  é a do fundo do site em miniatura (`.mc`: o degradê, a moldura por dentro e o losango), **nas cores do jogo** (`--g1` a
  `--g4`, de `html[data-game]`: vermelho e laranja no Magic, azul e amarelo no Pokémon, azul e rosa no Lorcana), e a câmera é
  o visor de quatro cantos (`.vf`). **Automático:** o visor numa carta e a varredura descendo, com um ✦ que pisca (o
  cardline olhando). **Pilha:** o visor parado e três cartas revezando no mesmo lugar: a de cima sai de lado e volta para o
  fundo. **Mesa:** seis cartas abertas e o visor passando de uma em uma. **Fichário:** a página de 3×3 parada no visor e, de
  tempo em tempo, a folha virando para a página de outra cor. Com "reduzir movimento", fica a cena parada. A animação não
  recebe toque (`pointer-events: none`): o toque é do rádio da cartinha.

### O fichário folheado (28/10/2026, pedido do dono)

- **O pedido do dono:** que o cadastro em pasta apareça no feed como a própria pasta, "com efeito quando for passar as
  páginas", sabendo "se a página é na esquerda ou na direita" (há quem filme em zigue-zague e quem vá sempre da esquerda para a
  direita), e "algum botão próximo ao álbum pra definir se ver o exemplar ou a referência".
- **Um componente só** (`bookHtml`, `bookTurn`, `bookSpreads`), usado na pipeline (o bloco "Fichário", no lugar da página
  única de antes), no lugar guardado do armazenamento e no story do feed: as páginas **duas a duas**, como o fichário aberto,
  com a lombada no meio. As páginas são o plástico escuro do fichário (`--bk-page`, igual nos dois temas, como a mídia),
  com cada bolso marcado e um brilho fino de plástico por cima da carta (na foil, com as cores).
- **O lado de cada página vem do vídeo** (`album.sides`, no `scan.json`): a página entra no par de cima se ele ainda não tem
  página daquele lado (as duas foram filmadas sem virar a folha); senão abre outro par. Sem o lado, alterna a partir da
  direita (a primeira depois da capa). O rótulo diz "Páginas 2 e 3" (em ordem crescente, mesmo que o vídeo tenha mostrado a 3
  primeiro).
- **Virar a folha:** a folha gira sobre a lombada (`.sheet`, `rotateY` de 0 a −180°, 0,7 s), com a página de agora na frente e
  a seguinte no verso, e escurece no meio do giro; embaixo já aparece o que a folha descobre. Vira com as setas ‹ › ou
  arrastando de lado (`touch-action: pan-y`: a rolagem da página continua; o arraste que virou não abre a carta embaixo do
  dedo). Com o "reduzir movimento", troca sem girar. Pesquisa: o efeito de virar página dos leitores (o Livros da Apple, a
  `turn.js`) e os fichários virtuais de colecionadores (os álbuns do TCG Pocket, os "binders" do Collectr) mostram as duas
  páginas lado a lado e a folha girando; aqui o giro é CSS 3D puro, sem biblioteca.
- **Exemplar | Referência** (`.seg.small`, na barra do fichário): a foto do vídeo (o recorte, ou a mídia do exemplar) ou a
  imagem oficial. É conveniência de quem olha e fica neste aparelho (`store`, `bookFace`); vale para todos os fichários.
- **No feed** (`storyCard` com `x.binder`): o fichário fechado na capa (a cor e a foto do lugar guardado, ou "Fichário" no
  preto), no meio do story, com a pílula "Abrir o fichário ›" embaixo. Ao abrir, ele desliza para o lado e as duas páginas
  ocupam a largura, inclinadas um pouco (`rotateX(10deg)`). O toque num bolso abre o mesmo detalhe da carta do carrossel
  (`data-feed-card="ID:b3"`). O fichário substitui o carrossel das cartas; o vídeo das redes continua no slide seguinte.
- **Armadilha:** a pílula das páginas se chamava `.booknav.story`, e o feed procura `.story` para achar o carrossel
  (`syncStories`): sem `.slides` dentro, o JavaScript quebrava. Classe nova num componente: procure o nome no app.js também.

### Armazenamento (28/10/2026, pedido do dono)

- **O pedido do dono:** as listas com três tipos, "de coleção, de armazenamento ou de deck": o armazenamento diz onde as
  cartas estão ("as cartas do deck X estão na caixa azul, a coleção First Chapter na pasta preta, e a pasta das valiosas tem a
  capa da Malévola"), com foto e cor, "sempre na ideia de mesclar a foto com algo recriado em 3D".
- **O terceiro tipo do "Nova lista"** (`Coleção | Deck | Armazenamento`): escolher Armazenamento troca o formulário pelo do
  lugar (`storageForm`), com "‹ Lista" para voltar. Na aba, os lugares vêm num bloco próprio, "Armazenamento", depois das
  listas: a coleção e o deck são o que a pessoa quer; o lugar é onde está o que ela tem.
- **O objeto em 3D** (`storageObj`, `.obj3d`): seis faces de uma caixa em CSS (sem imagem nem biblioteca), nas medidas do tipo
  (o fichário fino e alto, com a lombada e as páginas aparecendo na borda; a caixa larga com a tampa; o deck box alto), na cor
  escolhida (os lados mais escuros, a tampa mais clara: a luz vem de cima). A foto vai na frente, por cima da cor, com a borda
  na cor do objeto: é o "mesclar a foto com o 3D". Grande, ele balança devagar (parado com o "reduzir movimento").
- **O formulário:** o objeto em 3D no topo muda junto com o tipo, a cor (oito sugestões e o seletor de cor) e a foto; ao
  escolher a foto, a cor sugerida sai dela (a média do meio da foto, sem os pixels muito claros e muito escuros), e a pessoa
  ainda troca.
- **A página do lugar** (`#/colecao/listas/lugar/ID`): o objeto, o nome, o tipo, "Cartas" e "Valor hoje", "+ Guardar cartas"
  (a ação principal: de um vídeo do fichário, com a página e o bolso; ou de um deck ou coleção) e "Editar". O fichário que veio
  de um vídeo mostra as páginas folheadas (sem a capa: o objeto já está no topo); o resto, uma grade de cartas.
- **No exemplar,** o grupo "Guardado", com o menu dos seus lugares (um só por exemplar) e "página 3, bolso 5" no fichário. Na
  pipeline do fichário, "Guardar o fichário" (`ghost small`, no título do bloco) cria o lugar com as páginas; depois, o título
  vira o link "Guardado em “Fichário preto”".

### A caixa de sugestões do rancho (19/11/2026, pedido do dono)

- **O pedido:** no rancho, uma caixa de mensagem em que quem joga manda ideias de melhoria, vê as dos outros, diz gostei
  ou não gostei, e vê o que a equipe decidiu ("o usuário pede X; analisamos e decidimos implantar Z; fica registrado").
- **Sem controle novo:** o gostei e o não gostei são o botão de reação do feed (`.react`, com a lente marcada sem cor), o
  nome vem com o `avatar` dos comentários, a ordem (Mais votadas / Mais novas) é o `.petfilter` do mapa, e o status é o
  `.kindchip`. Nenhum botão novo com cor: o envio é `ghost`, e a decisão da equipe (só o administrador) também.
- **O filtro (23/11/2026, pedido do dono):** a caixa abre só com as abertas (na fila, em análise, vamos fazer); as concluídas
  (feita e não vamos fazer) ficam atrás do filtro "Concluídas", o mesmo `.petfilter` da ordem. O filtro é só da página
  (`IDEA.show`), e o contador do topo conta as abertas.
- **Decisão de produto:** a caixa mostra o nome do perfil, não o e-mail, e a resposta da equipe fica registrada. Quem
  mandou só apaga enquanto a fila não tem decisão. O rascunho (o texto e as respostas) fica na memória da página, porque
  o bichinho redesenha a tela a cada volta dele e o texto digitado não pode sumir.
- **Conferido:** 390, 320 e 1200 px, no escuro e no claro, com ideias, o voto marcado e o formulário de decisão aberto
  (o administrador). Não conferido ainda: a caixa vazia na tela e a visão de quem não tem bichinho (a aba Lugares não existe
  para essa conta, e sem login a caixa não aparece).

### O rancho repaginado (20/11/2026, pedido do dono)

- **O pedido:** "Dá uma repaginada no rancho, olha item a item e o cenário." A arte (os 23 itens, a cabana, o poço, o chão
  e a trilha) está em `docs/bichinho-arte.md`, seção 4, "O rancho, a casa", e a lore em `docs/bichinho-lore/lugares/rancho.md`.
- **O que mudou na página:** a imagem do item nas casas e na lista passou de 56 para 64 px (a tela do desenho é de 32, em
  2 vezes: com 56 px era 1,75 vez e dava pixels de tamanhos diferentes, e agora a máquina de cápsulas, de 32, também fica
  inteira). As casas do rancho ficam um pouco mais altas.
- **Armadilha achada (já existia):** os botões "Abrir a cápsula grátis" e "Girar: N moedas" ficam lado a lado
  (`.actions > .btn` com `min-width: max-content`) e passavam de 390 px com 2.000 moedas ou mais: a página rolava para o
  lado. `.petpane > .actions` quebra a linha.
- **Conferido:** 390 e 320 px (sem rolagem lateral), com o bichinho de verdade (cópia local), e a cena nas larguras de
  150, 195 e 330.

### O manual do jogador (Mais → Manual, 04/12/2026, pedido do dono)

- Uma linha por seção (`.petmanuallist`, no padrão das listas do bichinho): o título em negrito e o resumo de uma linha
  embaixo, com a seta do `details.petmore` à esquerda. Aberta, o texto da seção, com subtítulos (`h4`), listas e
  negrito, numa coluna de no máximo 72 caracteres, para a leitura longa não esticar no computador.
- Várias abertas ao mesmo tempo, e o `data-pet-fold` guarda as abertas quando a tela se redesenha (o bichinho
  atualiza sozinho).
- O HTML de cada seção vem pronto do servidor (`petmanual.to_html`, que escapa tudo antes): a página não interpreta
  Markdown. Sem tabelas no texto: no celular, lista lê melhor.

### Chamar amigos no chefão do evento (24/11/2026, a sugestão #18)

**Chamar amigos** no cartão do chefão abre o diálogo do Berrante (`petCallOpen`, `.petcall`). O cabeçalho mostra o
encontro e o ✕. O rodapé mostra quanto custa, quantos berrantes há e **Tocar o berrante**. Os dois ficam à vista
enquanto a lista e a prévia rolam no meio. **Ir para o lugar** acompanha a ação principal quando o bichinho está longe.
A lista de disponíveis vem com a contagem de selecionados e aceita até três. Os indisponíveis ficam em "Indisponíveis",
com a razão em texto. "Como funciona o chamado" guarda as regras e a devolução do Berrante.

### A agenda dos eventos (Lugares → Eventos, 10/12/2026, pedido do dono)
- Dois blocos: **Acontecendo agora** (a linha com o fundo raso e a barra da vida do chefão) e **Próximos 7 dias**, com o
  dia como título pequeno e cinza (Hoje, Amanhã, "Sábado, 12/12"). Uma linha por evento (`petAgendaRow`, `.petagendarow`):
  o ícone de pixel do tipo, o nome em negrito e a linha pequena. Nos próximos, **a hora vem primeiro** (é o que se procura
  numa agenda) e o tipo não se repete em toda linha: a coroa já diz que é o chefão de evento.
- O selo **Experimental** (a sessão do painel do administrador) e o **Seu chamado** reaproveitam o `.betatag`: informação,
  não ação, cinza e com contorno. Com uma sessão experimental na tela, a frase que explica vem uma vez, embaixo do bloco.
- Tocar na linha abre o lugar no mapa (`data-pet-event-map`, o mesmo do alerta do mapa). As regras da agenda ficam no (i).
- **Quem chamou** (o covil, a Trombeta e a Rainha das relíquias) vai na linha pequena: "Chamado no covil por Musgo (@nome)".
  O @ só aparece quando a conta é visível para quem olha (a regra do aviso no diário); o próprio chamado leva o selo
  **Seu chamado** no lugar do nome.
- **Conferido:** 390, 320 e 1200 px, escuro e claro, com a cópia local (sem rolagem lateral; as cinco sub-abas cabem em 320).

A prévia põe **Sem amigos** e **Com amigos** lado a lado. Mostra o tempo até derrubar o chefão ou a fração da vida
restante que o time tira. O texto diz quanto cada amigo ajuda. Se a ajuda for pequena, a confirmação fica junto do
botão. Enquanto a seleção recalcula a prévia, o botão fica desabilitado. Se a luta mudou, o servidor devolve 409 com a
prévia nova e a mensagem aparece no rodapé. **A faixa do amigo chamado** fica no cartão do encontro (`.petcalled`),
com **Tirar de lá** como `.linkbtn`.

### Os berrantes de reforço e de comando

**Chamar reforços** aparece junto do time na Defesa em um muro. Abre o mesmo diálogo do Berrante, com o nível do muro
e o nível da volta no cabeçalho. A faixa do time mostra a meta e a ação **Dispensar reforços**. Quem foi chamado vê a
mesma faixa com **Tirar de lá**. Na Reunião, a Defesa tem os alvos do **Berrante de comando**. A mira da cena indica o
alvo do grupo enquanto o comando vale. O Ferreiro usa o chifre da família ao lado dos nomes completos.

### O bichinho (10/11/2026, pedido do dono, em três rodadas; a terceira em 11/11/2026)

- **Chat do Bichinho:** a prévia de uma linha usa o lugar da fala da cena, com o botão Chat sempre à mão e um ×
  que fecha a prévia. Na Praça em pé, ela fica no balão no celular e na ficha lateral no computador. O histórico
  abre em **Mais → Chat**, abaixo do seletor de sub-abas, e rola dentro do painel. O atalho da cena abre a mesma aba.
  O campo e a lista ficam fora do HTML que a cena atualiza, e o rascunho fica ao voltar de outra aba. Bichinho, lugar e
  chefão aparecem como menções sublinhadas, com o tipo na sugestão.
  **Mensagens recentes no topo:** o campo de envio fica logo acima da conversa. Quando entram mensagens novas,
  quem está lendo uma antiga continua na mesma linha. O chat de mesa do Loreforge (spec 074) serviu de referência
  para os avatares fora dos balões, com mensagens próprias à direita, as das outras pessoas à esquerda. Os balões usam preenchimentos rasos e o nome e o sprite do bichinho no envio.
  O histórico anterior ao registro de autoria usa um marcador neutro. Quem está sem ativo pode ler. Os avisos de Sistema aparecem no Diário, com texto e horário.
  **Menção de item:** o atalho junto ao campo insere `%` e mostra as peças da conta, com ícone, nível, refino ou
  estrelas. A menção sublinhada abre um diálogo de leitura com o ícone, os dados atuais e os efeitos da peça,
  usando a arte e os componentes do baú. Se ela sair do baú, o diálogo explica que a peça ficou indisponível.
- **Mais → Changelog:** um painel com as mudanças em listas, agrupadas pela data da publicação, da mais recente à
  mais antiga. O seletor de Mais usa recuos menores a 320 px para manter as cinco opções visíveis. Sem bichinho
  ativo, a tela do ovo oferece Chat e Changelog junto do atalho da cena.
- **A Praça em pé** (30/11/2026; o dono mandou uma referência de cena de jogo de celular e aprovou o arranjo em quatro
  rodadas de proposta). Na Praça, a cena é um retrato de 300 de altura. No celular, os botões redondos ficam soltos por
  cima da parte de baixo da cena (sem faixa de fundo), o lugar, a hora e a defesa ficam em cima, à esquerda, e o painel do
  bichinho fica preso embaixo da cena, largo e baixo (o nome, o nível, a experiência e as quatro barras). No computador,
  nada fica por cima da cena: ela fica na coluna da esquerda, e o resto vai para o cartão do lado, em cima dos cuidados.
  Os outros lugares seguem na faixa larga até virarem em pé, um de cada vez. A regra visual está na bíblia
  (`docs/bichinho-arte.md`, seções 4 e 7).
- **Praia modular** (18/12/2026). A arrebentação animada ocupa o alto, com dois contatos no raso. Coqueiro, barco, pedra, estrela e concha ficam fora do miolo de sobrevivência. O cenário anterior cobre a carga. Com movimento reduzido, fixe a maré e as folhas no primeiro quadro.
- **Bosque modular** (18/12/2026). O canvas mantém o espaço da luta e os controles do Bichinho. A pintura usa 376 × 600 pixels para 188 × 300 unidades, com o centro livre. As copas ficam translúcidas na frente dos personagens. Reduzir movimento congela água e vento. A direção artística é a da Clareira do Ent, independente do vidro da página. Veja [a importação](cenas-modulares.md).
- **O largo da Praça** (02/12/2026). As duas entradas interrompem a borda de pedra no eixo da rosa dos ventos.
  Os quatro cantos chanfrados e o caminho da defesa devem caber no mesmo enquadramento em 320 px e no computador.
  O canvas usa a densidade do aparelho para preservar as juntas das lajes e os detalhes das copas. As levas atravessam o eixo central entre os postos. O chefão de evento ou do Covil pisa na rosa dos ventos, com os defensores nas laterais.
  No intervalo sem troféu, o olhar segue um inseto que já está no jardim, a onda nasce no ponto em que a boca toca
  a bacia e a laranja sai do ramo quando o bichinho a alcança. O gesto e a volta ao posto cabem no tempo da defesa.
- **A Arena como a expedição** (23/11/2026, a sugestão #11 da caixa; refeita no mesmo dia, o dono: "A seleção de personagem
  tá ruim, deveria ser semelhante ao da expedição + um item na lista do personagem ativo, junto com um painel de status
  resumido" e "A visualização da arena [...] deveria ser semelhante à da expedição: clica no local + ver arena e aí aparece
  na área principal"). Antes, o ciclo tocava dentro do cartão do lugar e a escolha era uma fileira de botões "Mandar".
  - **O cartão da Arena** (`petArenaPickHtml`): "Quem luta" é a mesma lista do "Quem vai" da expedição (`.petopt
    .pettripwho`, uma marcada por `aria-pressed`, sem cor), com o ativo como o primeiro item e os moradores depois; cada
    um diz "o ativo" ou "morador do rancho", o nível e o estado ("Na areia agora", "Na expedição", "Dormindo"), e o DPS
    no canto, para comparar sem abrir nada. Embaixo, a **ficha de relance** do escolhido (`petArenaSheetHtml`, num fundo
    leve, sem vidro): três números grandes (vida, DPS e o poder, com "a cada N golpes", os `.petmetertile` do treino) e
    os pares das forças mais altas (com os itens), crítico, alcance, itens e build. Os números vêm do servidor
    (`arena_board.sheets`, a mesma conta da luta: `petarena.sheet`). A ação principal muda com o escolhido: **Levar
    Gota** (o ativo), **Mandar Lutador** (o morador), **Trazer Brasinha de volta** (`ghost`) ou desligada com o motivo
    embaixo (um lutador por conta, na expedição, dormindo). Ao lado, **Ver a arena** (`ghost`).
  - **A Arena na cena** (`petArenaOn`, como `petTripOn`): o "Ver a arena" esconde a `.petscene` e mostra o ciclo de agora
    no lugar dela (`#pet-arenaview`, a reprise `openArena(f, { host, at })`); sem ciclo, a areia vazia com a frase do
    porquê (`petArenaStill`). O alto do card diz "A Arena" ("Ao vivo" ou "Sem ciclo agora"), e o painel de baixo traz a
    faixa de quem luta com **Voltar para Gota**, os pontos de hoje, o placar do dia (`.petleague`), o "Como funciona" e o
    menu redondo. Tocar em outro lugar do mapa, ou no Voltar, devolve a cena.
  - **O lutador fora do cartão** (o dono, no mesmo dia): o morador na Arena tem **Ver a arena** na lista dos moradores do
    rancho (no lugar do Tirar, como o **Ver a viagem** de quem viaja), que abre o mapa na Arena e a Arena na cena; e a
    miniatura dele fica em cima do lugar Arena no mapa, como a de quem viaja (`petArenaResident`). O placar do dia mostra
    o nome de quem lutou (o morador, quando foi ele), não o do ativo da conta.
  - **Armadilha:** a reprise mede a largura do pai do canvas; a areia vazia fora do `.petarenalivebox` herdava o
    preenchimento do `.petlcd` e passava da borda. E o `.petmapcard` em grid precisa de `grid-template-columns:
    minmax(0, 1fr)`, senão um valor `nowrap` da ficha alarga a coluna além do cartão. Conferido em 390, 320 e 1200 px,
    nos dois temas, sem rolagem lateral.

As regras da arte (as medidas, as paletas, a luz, a animação, os efeitos e o checklist) ficam em `docs/bichinho-arte.md`;
aqui fica a história de cada tela.

- **O pedido do dono:** "um Tamagotchi multiplayer estilo 8bit, com uma pegada monster rancher e interações com as
  pipeline colocando um pouco de rede neural". Virou a aba **Bichinho** do Início (`#/inicio/bichinho`): o mascote da
  conta, que nasce de uma pipeline. Os nomes e os bichos são do cardline: nada na página cita ou imita os jogos de onde
  veio a ideia.
- **A segunda rodada** (o dono testou e mandou a foto de um relógio com um mundo de pixels visto de cima): a telinha
  verde virou uma **cena** (`.petscene`, `#pet-scene`), com o chão do lugar, as árvores, a casa, e os bichinhos andando
  soltos. O que veio da referência: a vista de cima, o relógio e as moedas por cima da cena, o balão de fala e os botões
  redondos com ícone. O que não veio: os bichos e o mundo dela.
- **A terceira rodada** ("tudo visualmente tá muito igual... se ficar melhor pode puxar o visual pra 16bit"): o desenho
  passou a ser de 16 bits. O bichinho tem 24×24 pixels e vinte cores: a rampa do corpo (sombra funda, sombra, cor,
  claro e brilho, com as sombras puxando para o azul e o brilho para o amarelo), o enfeite, a barriga, os olhos e o
  contorno escuro embaixo e da cor do corpo em cima. São nove corpos, e os olhos ganham um claro em volta (sem ele, o
  olho escuro sumia no corpo escuro e na máscara). O cenário ganhou volume com a mesma luz (de cima e da esquerda), mais
  detalhe e a vida de cada lugar (borboletas, folhas, neve, brasas).
- **Cada cuidado tem a cena dele** (`PET_FX`): a comida aparece na boca e some a cada mordida, com o farelo (o que se
  toma inteiro, o guaraná e o açaí, tem `sip`: some de uma vez, as faíscas amarelas sobem e o balão é o raio); a bola quica
  e ele corre atrás; o cabo de guerra treme; ele some na moita e volta com um susto; os três potes trocam de lugar; o
  chão acende na dança; as almofadas voam; a mão faz cafuné; as estrelas do elogio; a pena das cócegas; os braços do
  abraço; o olho do olhar sério, as ondas da voz e a nuvem de chuva do castigo. No fim, o balão diz o que ele achou (o
  coração, a nota, a gota, a veia). O que vem do servidor é o `fx` da resposta: o tipo e o resultado (o gosto, se a
  bronca foi fraca ou forte), para a cena não contradizer a frase.
- **Os cenários têm fundo e mais coisas** (11/11/2026, pedido do dono): cada lugar ganhou uma faixa de fundo no alto
  (`PET_BACKDROPS`: a mata do rancho, as casinhas da praça, o paredão e o vulcão, a floresta fechada, os picos nevados,
  o teto da gruta com as pedras que pingam, a parede em camadas da pedreira), o chão próprio (`PET_FLOORS`: as
  florzinhas, as pedras em volta da fonte, as rachaduras com brilho de lava, a areia molhada, as folhas secas, a neve e
  as pegadas, o musgo que brilha, o cascalho) e coisas novas, várias com movimento (o laguinho com a ondinha, o poço, a
  horta, a casinha, a estátua, a banca, a fumarola, o caranguejo, o barco, a cabana, o boneco de neve, a tocha, o
  vagonete). As coisas ficam longe do caminho da defesa (`petNearRoad`). O fundo fica atrás das pílulas do topo, que
  continuam legíveis porque são escuras.
- **A vida à toa** (11/11/2026, pedido do dono): sem nada para fazer, cada bichinho escolhe uma atividade com os
  pesos que o servidor manda (`habits`: a personalidade, o elemento, o corpo, a criação e como ele está) e com o que
  existe no lugar (`PET_ACT_SPOTS`): explorar a estátua, cheirar as flores, cavar a horta, cochilar embaixo da árvore,
  nadar no mar ou no laguinho, se esquentar na lava, subir na pedra, se esconder na moita, correr, treinar socos na pedra,
  sentar no banco; a ave voa, o fantasma flutua, o anfíbio pula. Às vezes chama outro bichinho (`PET_PAIRS`):
  cumprimentar, pega-pega, luta de brincadeira, cochilar junto, dividir um biscoito, dançar, e o sensível foge do
  valente. É só desenho: nada disso muda o estado. Na defesa, quando a rodada começa, cada um larga o que fazia e corre
  para o posto; depois que os monstrinhos acabam, voltam a ficar à toa. Com o "reduzir movimento", ninguém anda.
- **A personalidade na ficha** (`petPersonaHtml`): os até três traços fortes, cada um numa linha com o nome, o que ele
  faz sozinho e "forte" ou "médio" à direita (uma palavra, não uma barra: a barra de força é a do temperamento, logo
  abaixo), e uma frase sobre o quanto a idade já deixa agir. O que ele fez sozinho aparece no diário, como o resto.
  Quando o teimoso empaca, a cena mostra o balão da veia e ele tremendo no lugar.
- **O gacha** é um diálogo em passos (`petDerive`): a pipeline (uma linha por pipeline, com quantas cartas o cardline
  escolhe e quantas ficam de fora), depois a chance de cada raridade numa linha (`role="status"`), o nome e **Derivar**.
  A pessoa não escolhe as cartas (pedido do dono): elas aparecem na revelação ("Nasceu de Mulan e Elsa"). A revelação (`petReveal`) é o canvas do visor: o ovo balança três vezes,
  racha, o clarão vem na cor da raridade (a cor é mídia aqui, como a cena) e ele aparece com as faíscas; o título diz o
  nome, a raridade e as estrelas. Na página, a raridade tem a cor dela (veja "A raridade com cara própria").
- **O painel Bichinhos** (`petBichosHtml`, 23/11/2026, sugestão #10 da caixa: "soltar e aposentar levam ao mesmo
  salão, e a página não diz o que cada um deixa"): a gestão que morava em quatro lugares (Mais → Reserva, o rodapé do
  Diário, Mais → Salão e os Moradores) virou um painel só no Rancho (Lugares → Mapa → Rancho, embaixo dos Itens do
  rancho). Uma linha de contas em cima ("1 ativo · 5 trabalhando · 3 descansando · 69 no salão") e os grupos na ordem da
  vida, cada um com o título em versalete (`kvHead`), para quem é quem se ler de relance:
  - **Ativo:** o nome, o nível e o elemento, **Mudar o nome** (texto, embaixo do nome) e **Despedir** (texto vermelho)
    no fim da linha. A ação mais cara do jogo fica longe do Mudar o nome, e no celular a linha do ativo não quebra
    (`.petwho`); a confirmação diz o que ele deixa (cristais, linhagem, herança, volta rápida).
  - **Trabalhando** ("5 de 5"): os moradores com o ofício, o nível e "deixa N cristais"; **Tirar** (`ghost`) e
    **Despedir**. Quem viaja ou está na Arena mostra onde está e **Ver a viagem** ou **Ver a arena**, sem despedir.
  - **Descansando na reserva:** o nível, o corpo, o elemento e o que deixa, com o cristal (`.petleaves`): "deixa 1
    cristal" ou "não deixa cristais"; **Trazer** e **Pôr para morar** (`ghost`, quando há vaga) e **Despedir**. Com mais
    de cinco, os de baixo dobram em "Mais N na reserva".
  - **Novo monstrinho** ("8 de 12 na reserva": os moradores também ocupam a reserva): **Derivar um monstrinho**, a ação
    principal do painel.
  - **Salão:** os cristais no chip, a conta ("4 viveram · 65 saíram no nível 1"), **Fundir dois bichinhos** à vista e o
    resto dobrado em "Ver o salão e a herança" (a linhagem, a herança, a volta rápida e os 12 últimos que viveram). Quem
    se despediu no nível 1 sem morrer (o ovo do gacha) não vira linha: o servidor só conta (`pet.hall_eggs`), e a lista
    termina em "e mais N que saíram no nível 1, sem viver", para o salão não virar uma lista de ovos.
  - Um **Como funciona** no fim, com a regra da reserva, dos moradores, da despedida, da herança e da fusão.

  Mais ficou com Diário e Álbum. Os `?aba=reserva`, `?aba=salao` (e `?aba=bichinhos`) dos avisos abrem o Rancho no mapa
  do vale e rolam até o painel (`petRanchOpen`). Sem bichinho ativo, o painel aparece no lugar do ovo (sem o grupo
  Ativo); sem reserva nem pipeline, o ovo do rancho vem antes e o painel só mostra o salão. No perfil de outra pessoa
  continua só o salão (`petHallHtml`), sem ações.
- **A comida tem desenho** (`PET_FOODS`, 12×12, em 2 vezes): na lista de comer e na loja, à esquerda do nome. É o que
  faz uma comida ser lembrada. A rara ganha faíscas no desenho (uma, duas ou três) e a palavra "rara", "épica" ou
  "lendária" à direita, numa pílula na cor da raridade (`petRarChip`), junto do gosto.
- **O equipamento aparece no corpo** (11/11/2026, pedido do dono: "o item que estiver usando precisa refletir
  visualmente"): cada item muda o contorno do bichinho, não só a cor de dois pixels. O gorro e o elmo cobrem o alto da
  cabeça e passam um pixel de cada lado (e tiram as orelhas e o enfeite, que ficariam por cima); a coroa tem as pontas;
  os óculos têm o aro em volta de cada olho e as hastes, e a viseira é uma faixa de lado a lado; o lenço, o cachecol e
  a capa saem do corpo (a ponta, o rabo que balança, a capa que abre até o chão); o amuleto pende da corrente em V; as
  luvas e as botas são maiores que a mão e o pé, e quem não tem braço ganha bracinhos para segurar as luvas. O épico e
  o lendário soltam pontinhos na cor da pedra, subindo em volta dele na cena. Um teste garante que todo item, em todo
  corpo, tem pelo menos seis pixels nas cores do equipamento.
- **A raridade, o jeito e a história no corpo** (11/11/2026, pedido do dono: "pode fazer tudo de aparência"): uma coisa
  a mais por estrela, sempre na cor da raridade (as mesmas de `PET_RARITY_GLOW` na revelação: verde, azul, roxo,
  dourado), para a pessoa aprender a ler de longe: as pontas das orelhas e da cauda e as pintinhas dos ombros (incomum),
  os espinhos dos ombros (raro), os olhos acesos (épico; piscam mais forte de tempos em tempos, `petGlowPal`) e, no
  lendário, os olhos de ouro e a auréola boiando em cima da cabeça (`PET_RARITY_FX`, só com o movimento ligado). Na
  cena, o raro solta uma faísca azul de vez em quando e o épico e o lendário, pontinhos subindo. O jeito (a orelha
  caída, a mancha escura em volta de um olho, o dente, os olhos de duas cores) e a história (as cicatrizes rosadas, a
  barriga, o magrinho, os pelos brancos do veterano, a medalha com a fita no peito) são do desenho (`petart`), em cores
  próprias da paleta, que passou de 20 para 29 cores (`PET_IDX` vai até 35). A cor da arte da carta de origem entra no
  enfeite, e o enfeite do segundo elemento continua ganhando dela (o segundo elemento é progresso).
- **Os poderes** (11/11/2026, pedido do dono: "poderes com animações de acordo com seus elementos"): cada elemento tem
  o seu desenho (`PET_POWER_FX`), em pixels, na luz dos monstrinhos (`PET_EL`): o clarão e as línguas de fogo da
  Labareda, a crista da Onda que corre para a toca, os ramos do Cipó brotando do chão, o raio da Corrente (cai do céu ou
  sai do bichinho e salta de um monstrinho para outro), o anel de runas e o olho da Maldição, a rachadura, as pedras e a
  poeira do Tremor, o anel da Estrela. Na defesa, o efeito que fica aparece em cima de cada monstrinho enquanto dura
  (`PET_STATUS_FX`: as chamas, as gotas, o cipó nos pés, as estrelinhas girando, a marca roxa, a rachadura branca).
  À toa ele treina o poder na frente dele (`PET_ACTS.poder`); na luta, o golpe especial vira o poder, animado em cima
  do outro, e a frase diz o nome ("soltou o poder Corrente").
- **O golpe de todo dia e o poder grande** (11/11/2026, o dono achou os poderes "singelos" e pediu o ataque básico
  elemental): o golpe voa do bichinho até o monstrinho com o desenho do elemento (`PET_SHOT_FX`: a bola de fogo com
  fagulhas, a gota com o brilho, a folha girando, o raio que acende de uma vez, a bola de sombra com fumaça, a pedra em
  arco) e acerta com o dele (`PET_HIT_FX`); o crítico é maior. O poder ficou grande e demora mais (1,3 s): a coluna de
  fogo de uns 55 pixels, a onda de uns 34 que corre para a toca e enrola a crista, os cipós grossos que rasgam o chão,
  os raios caindo do céu, o poço de sombra com o olho grande, os espinhos de pedra subindo pela rachadura, a estrela
  de oito pontas. Antes de soltar, ele junta a força (`petCharge`), e a cena treme e clareia na cor do poder
  (`PET_SCREEN`, `petScreen`; no combo, mais forte). Com "reduzir movimento", nada treme nem clareia.
- **Os combos:** os feixes de quem soltou junto até o ponto, os dois poderes maiores e o anel nas duas cores
  (`petComboFx`), e o nome embaixo da cena por quase dois segundos ("Combo: Vapor!", `petBanner`, na mesma pílula da
  linha da defesa, `#pet-hud2`). À toa, dois bichinhos perto podem fazer o combo também (`PET_PAIRS.combo`). Na ficha,
  o painel "Poder" diz o que ele faz e lista o combo com cada elemento, com quantas vezes ele já fez; na defesa, cada um
  do time mostra o nome do poder, e um ponto marca as rodadas que tiveram combo.
- **A experiência** (11/11/2026, o dono: "precisa ter uma barra visual de experiência, ainda não entendi bem como ela
  sobe"): a barra fica embaixo das quatro barras do cuidado (`petXpHtml`), com o nível em negrito e, do lado, quanto
  falta e em que nível vem a próxima fase. Usa a mesma barra fina das forças (`.petstatbar`), sem cor de destaque. O
  que dá experiência fica escrito na ficha, na linha da fase, com os números de verdade (vêm do servidor, `level.xp`).
  Na cena, o "+3 XP" sobe do bichinho em letras de pixel com contorno (`petText`, as letras `d0`…`dN` de
  `PET_GLYPHS`), e o nível novo solta estrelas douradas e põe "Nível N!" na pílula de baixo (`petXpWatch` compara a
  experiência de cada resposta com a anterior).
- **Os ícones das escolhas e a escolha única** (16/11/2026, o dono: "gostei desse estilo archer… mas precisa ter de
  tempos em tempos escolhas únicas, que não volta a opção; cada escolha precisa ter ícone ou alguma identidade
  visual"): cada talento e cada escolha única tem um desenho de 9×9 (`PET_SKILL_ICONS`) num medalhão redondo
  (`petSkillBadge`, `.petskill`): o desenho em branco sobre a cor da raridade (o comum cinza, o raro azul, o épico roxo,
  a escolha única dourada com brilho) e o grau no canto da mini Ficha. **A escolha única** fica num cartão dourado
  (`.petunique`) com o título do grupo ("O jeito de lutar") e três botões grandes (`.petuniqueopt`, lado a lado no
  computador e empilhados no celular). A confirmação (`ask`) diz quais opções ficam para trás. Embaixo da barra de nível,
  o link "Escolha única: …" abre a subaba Talentos. **O caminho** (`petRoadHtml`, `.petroad`) lista os próximos seis
  níveis que trazem alguma coisa, com a pílula do nível à esquerda e o que vem em cada marco ao lado.
- **A árvore de talentos:** a Ficha usa toda a largura da aba no computador e mantém a cena em um resumo acima da
  árvore. Golpe, Tanque, Arcano e Suporte ocupam quatro colunas no computador e duas no celular. Cada trilha tem um seletor com ícone de pixel e pontos investidos. A régua dos pontos
  compartilhados agrupa os pontos. O tom do texto marca o gasto, o médio marca o disponível e o apagado vem com o
  nível. Cada talento tem um medalhão da raridade e uma régua com traços para os graus, losangos para os atributos e uma
  estrela no fim. As marcas completas ficam cheias. A próxima, quando pode ser comprada, fica contornada.
- **O caminho de cada talento** fica ao lado da grade em tela larga e abaixo dela nas demais. O primeiro trecho conecta
  I, II, atributo, III, atributo, IV e V. No grau V, os talentos com especialização oferecem as duas versões no próprio detalhe. O segundo
  trecho conecta os dois atributos finais à estrela da escolha única. O último atributo completa o talento e libera
  a próxima escolha. Tocar a estrela mostra o requisito ou abre a seção das escolhas, sem gastar ponto. Dá para abrir
  os nós bloqueados e ver o que eles dão e o que falta. O custo aparece em pontos de talento. A recompensa dos
  atributos é um número na base de combate. A lista das forças distingue esse número do treino permanente e o radar
  mostra a base e o total em combate. Aprender avança o detalhe para o próximo nó e solta estrelas na cena
  (`PET_FX.talento`). A marca no corpo usa tinta clara com contorno escuro (`TALENT`, `TALENT_D`).
- **Escolhas únicas e refazer:** os seis medalhões ficam abaixo da árvore, em duas linhas no celular. O texto identifica
  escolhas ativas, disponíveis, bloqueadas e guardadas. O contorno tracejado marca o bloqueio. O dourado identifica
  uma escolha ativa ou disponível. A oferta mostra as três opções e pede confirmação. No histórico, as que ficaram
  para trás aparecem riscadas (`.petlost s`). O refazer grátis guarda as escolhas feitas e libera de novo seus efeitos
  conforme os caminhos são concluídos. O refazer pago permite escolher de novo ao completar os caminhos.
- **O campo de treino** (12/11/2026, o dono: "o local de treino precisa ser um lugar"): uma cena própria
  (`PET_SCENES.campo`), de terra batida, com a arquibancada de madeira, o placar e as flâmulas no fundo
  (`PET_BACKDROPS.arquibancada`), a pista com as raias de giz embaixo (`PET_FLOORS.lanes`) e um canto por força, que é
  o mini jogo dela de verdade: a pedra rachada (`smash`), a barreira listrada (`hurdle`), a árvore das frutas com a
  cesta (`fruittree`), as quatro placas da memória que acendem uma de cada vez (`tiles`), o muro com o alvo
  (`shieldwall`) e o laguinho (`pond`); mais o boneco de palha, os halteres, os barris e os cones. Depois do treino ele
  aparece no canto da força (`petAtStation`) e faz o exercício dela antes do confete (`PET_DRILL_FX`: as lascas, a
  poeira, a fruta caindo, a lâmpada, a pedrinha que ele apara, as bolhas). O campo não tem o caminho da defesa (só os
  lugares de `PET_ROADS` têm). Na aba Treino, a primeira linha diz onde ele treina, com quem e o que ele faz parado
  lá. A pílula do lugar usa o nome curto (`scene.short`: "Campo · Sol"), porque o comprido cortava no celular.
- **O mapa dos lugares** (12/11/2026, o dono: "os lugares precisam ser um mapa"): a aba Lugares abre com o mapa
  (`petMapPaint`, o terreno pintado uma vez por largura, e `petMapDraw`, a cada quadro, o que mexe: o brilho do mar, a
  cratera e a fumaça, a sombra das nuvens, o tempo de cada lugar em desenhos de 5 pontos (`PET_MAP_SKY`), o anel
  vermelho do chefão de evento e a rota pontilhada da expedição). A posição de cada lugar fica em `PET_MAP` (x em
  fração da largura, y em pixels), então o mapa cabe em qualquer largura; ele usa um número inteiro de vezes, como a
  cena, e só abaixo de 300 px de caixa encolhe um pouco. **Os lugares são botões HTML por cima do desenho**
  (`petPinsHtml`, `.petpin`): a pílula escura com o nome (a escolhida fica branca, `aria-pressed`), o número de
  bichinhos dos outros e a bolinha vermelha do chefão; o seu bichinho fica em pé em cima de onde está, pulando devagar
  (parado com "reduzir movimento"). A área de toque passa da pílula (`::after`). Os da beira do mapa se alinham para
  dentro (`.l`, `.r`). No celular estreito a pílula fica menor e as horas das expedições vão só para o cartão. **O
  cartão** (`petMapCardHtml`) fica embaixo do mapa: a miniatura do lugar, o nome, o tipo, o texto, as linhas do que tem
  lá e a ação principal (**Ir para a praça**, `.btn`; na expedição, **Mandar**; no campo onde ele está, **Abrir o
  treino**, `ghost`). Desligado, o motivo vem escrito embaixo (dormindo, na expedição, sem energia).
- **A fronteira** (16/11/2026, o dono: "áreas travadas do mapa que só libera em determinado nível, com monstros
  diferentes"): o mapa ganhou um seletor em pílulas no topo (`.petmapview`: **O vale** | **A fronteira · 3 de 5**) e um
  segundo terreno (`petMap2Paint`, `PET_MAP2`): a geleira no alto à esquerda, a cidadela numa ilha nas nuvens, o pântano
  à esquerda, as dunas à direita, o abismo embaixo e, no meio, o portão de volta ao vale, com as trilhas saindo dele. Sem
  escolha, o mapa abre no de onde ele está (`petMapView`). O lugar fechado fica embaixo de uma névoa escura que respira
  (`petMap2Draw`) e o pino dele leva o cadeado e "nível 30" (`.petpin.locked`); o aberto e ainda não visitado leva um "!"
  dourado (`.petpinnew`). O cartão do lugar diz o que tem lá (os monstrinhos e o chefão), "Abre no nível 30: Rale está
  no 22 (faltam 8 níveis)" e o botão apagado **Abre no nível 30**. Cada lugar tem a cena dele, num bloco à parte do
  `app.js` ("a fronteira"): o brejo com as árvores mortas e a névoa (`brejo`), o paredão de gelo (`glaciar`), as dunas e o
  sol (`dunas`), o céu com as ilhas e as colunas (`nuvens`) e o paredão escuro com as fendas roxas (`abismo`), mais as
  coisas novas (a taboa, o cacto, a coluna, a nuvem baixa, o iceberg, as costelas), os dez monstrinhos (`PET_MON`) e os
  cinco chefões (`PET_BOSS_ART`).
- **Os itens do rancho** (12/11/2026, o dono: "o seu rancho pode ter itens (gacha) que você coloca lá pra customizar"):
  cada um tem o desenho dele (`PET_DECOR_ART`, a partir do pé, com o que mexe: a chama do braseiro, o peixe do aquário,
  a água da fonte, o balanço, a nota da caixa de música, as faíscas do para-raios e da árvore encantada, as estrelas do
  observatório). Na cena do rancho, os postos ficam em lugares fixos (`PET_DECOR_SLOTS`, longe da casa, do poço, da horta
  e do laguinho; as coisas soltas do cenário não ficam em cima), e à toa ele usa o item da atividade (`use`: dorme na
  cama, brinca com a bola, come no comedouro, se molha na fonte). No mapa, o Rancho tem os atalhos **Bichinhos**,
  **Itens** e **Sugestões**. Cada atalho abre um painel por vez. Em **Itens** (`petHomeHtml`), os lugares ficam numa
  grade de cartões (`.petslot`: o desenho, o nome e as estrelas; o vazio tracejado;
  o que ainda não abriu diz com quantos itens abre), tocar num lugar escolhe (`aria-pressed`) e mostra o item com
  **Guardar**, o que tudo junto faz por ele, a máquina (o desenho dela, as chances e os botões: **Abrir a cápsula
  grátis** como ação principal quando há, senão **Girar: 80 moedas**) e os guardados com **Pôr** (ou **Pôr aqui**, com um
  lugar escolhido). **A cápsula** (`petCapsule`) segue a revelação do gacha: a manivela gira, a cápsula cai e quica, abre
  no clarão da cor da raridade (as mesmas de `PET_RARITY_GLOW`) e o item aparece em uma vez e meia, com o que ele faz;
  com lugar livre, **Pôr no rancho**.
- **O chefão de evento** (12/11/2026): ele fica grande no fundo do lugar (o monstrinho chefão em dobro, balançando),
  com a barra de vida em cima. Cada combo manda um raio grosso até ele, com o dano em letras de pixel. O Mapa mostra o
  terreno e uma chamada curta para o encontro. Selecionar o lugar do chefão abre o cartão (`petEventHtml`) com o retrato,
  a hora de saída, a vida, a sua contribuição e as ações disponíveis. O **i** do título explica o evento. Os chips de fase, fraqueza e mecânicas usam os ícones do jogo e mostram o efeito ao toque.
  O placar completo e as regras abrem ao toque. Os atalhos da cena, do nível e do Covil selecionam o lugar no mapa.
  A vida dos chefões usa nove camadas, inclusive na defesa e na Rainha das Doze. A cor por baixo é a próxima barra.
  A contagem inclui a barra em uso. Na Rainha ela atravessa as trocas de cabeça. A fase continua seguindo os terços da vida total.
- **O clima** (12/11/2026): o tempo do lugar é desenhado por cima da cena (`PET_WEATHER_FX`: a chuva em riscos, a
  tempestade escura com relâmpago, os flocos de neve, as faixas de névoa, o calor que ondula, os riscos do vento, as
  sombras das nuvens, os raios de sol) e aparece na pílula do lugar ("Praça · Chuva"). Quem não gosta do tempo treme
  parado de vez em quando e mostra a gota; quem gosta mostra a nota. Com "reduzir movimento", só fica a cor do tempo.
- **As expedições** (12/11/2026): o painel fica na aba Lugares, entre a defesa e os lugares (`petTripsHtml`): as três,
  com o que rendem, as horas que levam para ele (já com a personalidade) e a energia, e **Mandar** (`ghost`). Longe, o
  painel mostra para onde ele foi, quando volta e uma barra do caminho; ele some da cena (`petCast` não o põe), os
  botões do cuidado ficam desligados e a frase de baixo diz quando ele volta.
  No mapa, o prêmio de remédio usa o mesmo ícone da feira. A sala e a trouxinha mostram esse ícone quando ele é achado.
- **Os laços** (12/11/2026): o painel "Laços" da ficha (só do dono) lista os parceiros, com o nível do laço num
  `kindchip`, e os rivais, com o placar. Na cena, o parceiro perto do seu ganha de vez em quando um coração entre os
  dois, e o rival, a veia; à toa, os rivais se provocam (`PET_PAIRS.provocar`: a cara brava, o pé batendo e a veia) e os
  parceiros se cumprimentam e fazem combo mais vezes. O combo de parceiros põe o nome dos dois na pílula de baixo.
- **O estilo comprado** (12/11/2026; desde 03/12/2026, o que fica em volta e o rastro): o ateliê da feira lista os baús
  maiores, "Em volta" (as auras e as asas, `petVeilImg`) e os rastros, cada linha com o ícone no quadradinho de 48 dos itens (`petChestImg`, `petTrailImg`: o próprio rastro, em três
  marcas) e o botão do preço, **Usar** ou **Tirar** (`ghost`). A tinta e o chapéu saíram (o dono: "nos novos bichinhos isso
  não ficou legal"), e com eles a prévia do bichinho em cada linha. O rastro é desenhado pela página atrás dele
  (`PET_TRAIL_FX`, só com o movimento ligado; o padrão está na bíblia de arte, seção 8).
- **As formas raras** (12/11/2026): o desenho de cada uma é do `petart` (`_rare`, `_rare_face`), do adulto em diante,
  feito de peças que leem de longe (asas, barbatana, cauda de peixe, coroa, esferas, manto, placas, punhos, o terceiro
  olho). Na ficha, a linha "Forma rara" diz o nome e o que ela é; o nome dela também substitui a forma comum nas linhas
  da lista. O álbum fica na aba Álbum (`petAlbumHtml`), separado por elemento (19/11/2026, pedido do dono): o título
  de cada um com a bolinha da cor dele (`.petaldot`) e o placar no `kindchip`; as achadas com a combinação e quem
  despertou; as que faltam juntas numa linha esmaecida ("??? · ???"), para ser uma coleção a descobrir; o bichinho que
  ainda cresce (o de agora e os da reserva, com a pílula "agora" ou "na reserva"), com o que já saiu e o que ele seria
  hoje, e o aviso quando essa combinação já foi tentada; e, embaixo de "Já tentadas: N de 24" (`.petalbumsub`), as
  combinações dos que cresceram, com quem e se deu forma rara. O elemento do bichinho de agora vem primeiro.
- **O ritmo de cada um** (`habits.rhythm`): de quantos em quantos quadros ele pisca, quanto dura cada respiração, o
  passo e o pulinho ao andar. Os bichinhos dos outros também piscam (eles vêm com a pose `blink`).
- **O equipamento** fica na aba Itens (`petGearHtml`). A grade tem seis lugares do corpo e a Relíquia. Cada botão
  mostra o ícone na moldura da raridade, o nome do lugar e o nível ou as estrelas. O lugar vazio tem o desenho
  apagado e a borda tracejada. A soma do poder e das forças vem abaixo da grade, seguida dos **Equipamentos salvos**,
  com destaque para peças que saíram do baú. Os efeitos únicos mostram o efeito principal e o nome da peça.
  Abra o efeito para ver o contexto, a ressonância e a história. **Recursos** abre a lista completa e mostra
  moedas, pó e cristais mesmo recolhido. No corpo, as peças vestidas aparecem no material da mais forte (`pet._art`, `kinds`).
- **O baú** abre em um diálogo (`.petchest`). A carteira em ícones fica no topo. "Desmontar vários" divide a linha
  com Lista/Blocos. Os oito botões de lugar usam ícones, nome acessível e título ao passar o mouse. Cabem em duas
  fileiras em telas estreitas. **Quem veste** escolhe o destinatário de **Usar** entre o ativo e os moradores.
  **Conjunto** filtra as peças, mostra o número de opções por conjunto e tem um botão para limpar a escolha.
  Os dois reaproveitam o menu vertical do cardline (`.fieldbtn.menusel`). Ao abrir por um lugar, o item vestido aparece
  antes dos outros. **Refinar** na peça equipada faz a ação. Se houver risco, confirma a chance, o custo e a proteção.
  Tocar no nome ou na seta abre as ações (`aria-expanded`), com ícones à esquerda e botões alinhados à direita.
  **Elevar** fica visível nas peças comuns a lendárias mesmo quando falta combustível. A linha explica o que serve.
  **O que falta** (09/12/2026, o dono: "o jogador deveria saber de alguma forma qual recurso que tá faltando"): na
  linha do custo de cada ação, o recurso que não dá fica em vermelho (`.petlack`, `--down`) com o quanto tem ao lado
  ("150 de pó (tem 10)"), para não depender só da cor. O botão rápido de Refinar diz o que falta na dica.
  Na peça equipada, o conjunto mostra em negrito quantas peças de quem veste estão em uso. Nos detalhes, pontos
  separam as faixas de 2, 4 e 6 peças no mesmo fluxo de texto, e os títulos das faixas ativas ganham contraste.
  Desmontar pede confirmação. Os blocos exibem nível e refino em valores separados ou as estrelas da relíquia. A regra do refino
  fica no fim. A seta verde ▲ (`.petup` e `.petchestup`) compara o nível no mesmo lugar para quem foi escolhido,
  contando também lugar vazio. A bolinha da cor do corpo indica quem veste a peça (`.petchestworn`, `.petwhodot`)
  e acompanha o nome no seletor e na lista. O bloco também informa quem veste no `title` e no `aria-label`.
- **A defesa dos lugares** acontece na própria cena (fora do rancho): o caminho de terra no chão (`PET_ROAD`, em frações
  da cena, para caber em qualquer largura; as coisas do lugar ficam longe dele), a toca de onde os monstrinhos saem, a
  casa do outro lado (o relicário do Primeiro Ovo, que pisca quando um chega; a placa enche e a casca racha com as vidas), e os bichinhos do time
  parados nos postos, batendo (a pose de ataque e o golpe voando até o alvo, na cor do elemento). Cada monstrinho tem a
  barrinha fina de vida em cima só depois de apanhar. A linha de baixo da cena (`.pethudlow`, a mesma pílula escura do
  topo) diz o nível e as vidas e, no fim da rodada, se passou. A página só reprisa o que o servidor simulou, no tempo
  dele.
  Na caça, `vivos/limite` na pílula e no cartão lateral muda conforme os monstros entram ou caem. Só a fração fica
  vermelha quando passa do limite. Na cena, o vermelho tem fundo escuro para manter o contraste com o cenário.
  O contador acompanha os avisos de combo e, no fim, mostra a contagem usada no resultado.
  Os monstrinhos redesenhados são pintados na densidade da cena e ocupam a mesma caixa de 28 unidades do caminho.
  Confira o contorno e o rosto também na miniatura de 48 px. A bíblia de arte reúne as referências e as poses de cada um.
- **O painel da defesa** abre a aba Lugares (`petDefenseHtml`): o recorde (e, segurando, por que e como empurrar o muro),
  o time, as últimas rodadas em pílulas (a que não passou com `--down` de fundo leve: é o único vermelho, e diz
  "não passou" no `title`), os monstrinhos com o desenho (os que ainda não apareceram, apagados, com o nível em que
  chegam) e as regras numa nota. O que rendeu enquanto a pessoa estava fora não é mais uma frase: fica no caixote
  do lugar, na cena (os baús do lugar, 24/11/2026, `docs/bichinho-arte.md` seção 7), e o toque nele abre a ficha. Cada
  lugar da lista diz o recorde de lá.
  A rodada especial e a próxima aparecem na ficha pelo nome, com o efeito e a estratégia em texto. Na reprise, a bolha
  dos escudos dura até o segundo acerto e os pontos mostram quantos faltam. No protegido, a bolha de imunidade permanece;
  a barra mostra a recuperação do chefão regenerativo.
- **Na ficha de recompensa**, a linha de cada equipamento que pode ser desmanchado tem uma caixa já marcada, à
  direita. Tocar na linha muda a marcação. **Desmanchar selecionados** habilita com pelo menos um item marcado,
  e a confirmação soma as moedas e o pó desses itens. As peças desmarcadas continuam no baú e na ficha.
- **O brilhante** é "Brilhante" na linha do nome (e nas listas) e as faíscas em volta dele na cena (uma cruzinha que
  acende e apaga, a cada cinco segundos). Fora da cena, nenhum brilho nem cor.
- **A cena é mídia**, como a imagem de uma carta ou o story: as cores do chão e das coisas (`PET_SCENES`, no `app.js`)
  e a paleta do bichinho (`petart.palette`, do servidor) são conteúdo e não usam os tokens. É igual nos dois temas; de
  noite (das 19h às 6h) ela escurece sozinha. Fora da cena, nada ganha a cor do elemento (o elemento é uma palavra).
- **Pixel inteiro:** a cena tem 108 pixels de altura e a largura da caixa, ampliada 2 vezes (3 a partir de 640 px),
  com `image-rendering: pixelated`: no celular o bichinho fica do mesmo tamanho de antes, com o dobro de detalhe. Com
  ampliação quebrada os pixels saem de tamanhos diferentes. O mini jogo (88×60) amplia de 2 a 4 vezes, o que couber no
  diálogo; a arena da luta (72×32), 3 ou 4. A miniatura é o desenho de 24×24 em 2 vezes (48 px, sem margem).
- **Desempenho:** cada quadro do bichinho e cada coisa parada do cenário são pintados uma vez numa tela pequena
  (`petBlit`, `petPropCanvas`) e depois só copiados; a cena roda a 8 quadros por segundo sem pesar no celular.
- **Por cima da cena** (`.pethud`, `.pethudchip`): o lugar, a hora e as moedas, em pílulas escuras com texto branco
  (`rgb(12 14 24 / .62)`), a mesma regra do texto sobre foto: o token de texto some no chão claro. As moedas são um
  botão (abre a loja), com a área de toque aumentada por `::after`.
  O que entra depois no alto da cena (uma faixa de vida, uma barra) não passa por cima da coluna da direita: embaixo das
  moedas fica o chip dos objetivos (`2/3`, até 64 px). As barras da Reunião dos Filhos (02/12/2026) ficam na segunda
  fileira, da beira esquerda até 76 px antes da direita; no celular (até 600 px), só a marca de cor e a barra, sem o
  nome, porque a fileira com o nome descia até a cabeça dos chefões. O desenho dentro da cena que fica no alto (a vida em
  cima da cabeça de um chefão) mede as pílulas e as barras (`petReuCovers`) e desce até passar delas.
  A faixa do chefão de evento fica no meio com 84 px livres de cada lado, pelo mesmo chip. Escolher na própria cena (o
  foco da Reunião): um botão transparente em cima de cada chefão, de 44 px ou mais, do meio do corpo ao pé (longe das
  pílulas do topo, para não roubar o toque delas), com a marca desenhada na cena (a seta) e uma pílula embaixo à direita
  que diz o estado e desfaz ("Escudo ×" volta ao Automático); o nome do combo embaixo à esquerda encolhe para caber.
  Na Reunião solta (03/12/2026), os chefões andam: o botão de cada um vai junto, do alto do corpo ao pé (`petReuTapsMove`,
  sem refazer o HTML, para o toque não se perder). Na Praça em pé, no celular, a pílula do foco sobe para logo abaixo do
  chip dos objetivos (embaixo fica o menu redondo), e a linha da luta desce para baixo das três barras do topo.
  A arrumação dos postos da defesa (02/12/2026, o dono) segue o mesmo jeito: a pílula "Postos" (embaixo à direita; na
  Praça em pé, abaixo das pílulas do topo, porque embaixo fica o menu redondo) abre um anel em cada posto, com o número
  (40 px ou mais: no Forte, no celular, os postos ficam a 42 px um do outro), e a barra de quem vai mover, com o seu
  marcado. Tocar no anel leva quem está marcado; depois da troca, a marca volta para o seu. "Pronto" fecha.
- **No baú da Reunião e no Diário**, "Seu combate" traz os números da conta. "Contribuição do grupo" abre a lista de
  participantes, com uma linha por conta e as métricas em texto que quebra no celular. A ficha que junta vários baús
  também mostra esse relatório.
- **O balão** em cima do bichinho mostra o que ele quer ou sente (fome, sono, carinho), em desenho, sem texto: a frase
  fica embaixo da cena (`.petsay`, com a altura de duas linhas para a tela não pular). É a resposta de cada toque, e
  por isso os cuidados não abrem aviso.
- **O menu são cinco botões redondos** (`.petdock`, `.petround`: 48 px, 44 até 359 px), com o ícone em pixels e o nome
  embaixo: **Cuidar, Treinar, Lugares, Ficha e Mais** (16/11/2026, o dono: "os menus de opções que hoje são comer, carinho
  etc. precisam absorver as principais opções e juntar as menos úteis, e devem trabalhar com a tela principal: ao
  selecionar algo lá, algo embaixo molda"; antes eram os cinco cuidados, e o resto ficava numa linha de abas e numa
  rolagem de até 6.600 px no celular). Todos do mesmo peso, sem cor; o escolhido fica mais escuro (`aria-pressed`). O que
  aparece no painel é o do botão escolhido (`petTab`, `PET_MODES`). A partir de 960 px, cena e menu ocupam a coluna
  esquerda com três quintos da largura e o painel abre ao lado. A cena é a tela principal do jogo e fica aberta em todas
  as abas. Trocar a aba pelo menu mantém a posição da página. No celular, o cenário chega perto das bordas e só os textos
  e controles têm recuo interno. Na Arena, a luta ocupa o espaço da cena. Na expedição, esse espaço mostra a sala da viagem.
  - **Cuidar** junta os cinco cuidados em pílulas logo abaixo do menu (`.petfilter.petcares`: Comer, Carinho, Brincar,
    Bronca e Dormir, ou Acordar), com a lista do escolhido (`.petmenu`; a comida, de começo): cada opção é uma linha com
    o nome, uma frase e, à direita, o que importa para escolher (quantos tem e se ele gosta; a força que a brincadeira
    exercita). A comida mostra seis e dobra o resto em "Mais N comidas". Embaixo do card, as últimas linhas do diário.
  - **Lugares, Ficha e Mais** têm sub-abas (`PET_SUBS`, a linha `.seg` embaixo do card): Mapa, Defesa e Turma; Resumo,
    Talentos, Itens e Laços; Diário e Álbum (a Reserva e o Salão foram para o painel Bichinhos do Rancho). Cada uma mostra só o seu pedaço.
  - **O toque na cena** também escolhe: no seu bichinho, Cuidar; no chefão de evento, o cartão do encontro no Mapa; no
    caminho dos monstrinhos, a Defesa; em outro bichinho, o card dele (abaixo). O `?aba=` dos avisos abre o pedaço certo
    (`PET_ABA`, com os nomes de antes).
  - As recompensas da defesa aparecem em três espaços no cartão do lugar no Mapa e abaixo do recorde na Defesa.
    Reaproveitam o visual dos espaços de Equipamento. Cada marco mostra o nível e se está bloqueado, disponível
    para resgate ou resgatado. O presente disponível usa o dourado e o brilho dos equipamentos lendários.
    Ao resgatar, o presente dá lugar ao desenho ampliado da peça no brilho dourado. A abertura pode ser pulada e
    quem reduz movimento vê a peça na hora. A ficha mostra o nome, o nível, o conjunto e os atributos, com o efeito
    e os bônus do conjunto ao toque. **Ver no baú** abre a peça que acabou de sair.
  - **O que é longo e quase não muda fica dobrado** (`details.petmore`, o mesmo jeito do "Ver tabela"): os marcos do
    Caminho depois dos três próximos, os monstrinhos da defesa e as comidas depois da sexta.
  Menu que flutua por cima da cena esconderia o bichinho reagindo.
- **O gosto é uma palavra** ("adora", "gosta", "torce o nariz", "detesta"), não um número nem uma cor: é o que a
  pessoa descobre e lembra.
- **Tocar num bichinho da cena** (16/11/2026, o dono: "toda parte que mostra status e opção de ação em baixo precisa
  mudar pra refletir o do outro personagem, pra poder ver itens também, e as ações em baixo devem se adaptar") **troca o
  card para ele** (`.petcard.petfocus`): a cabeça (`petFocusHeadHtml`) diz o nome, a linha dele e "de @dono", a moldura da
  raridade passa a ser a dele, e o painel de baixo (`petFocusHtml`) começa por uma faixa com a miniatura, "Vendo Bolota,
  de @amiga" e **Voltar para o seu** (`ghost`); depois a frase dele, as quatro barras, o nível e os cinco botões
  redondos, que viram o que o seu pode fazer com ele: Carinho, Brincar, Presente (abre a sua sacola logo abaixo, como o
  Comer, `.petmenu`), Desafiar e Perfil (um link com a mesma cara). O botão que não vale fica apagado e o motivo vem numa
  nota embaixo (uma vez cada). Embaixo, o equipamento dele (com a raridade), as forças numa grade de três
  (`.petfocusstats`) e os talentos em pílulas. Os dados vêm de `GET /api/pet/{id}` (`PET.glance`), e a cena continua a
  sua (o lugar, a hora e as moedas). Tocar no chão, no seu ou em Voltar desfaz. O toque vale num raio de 14 pixels do
  desenho, porque o alvo anda.
- **Movimento:** os bichinhos andam, param e olham; dois quadros por pose. Só com a aba à vista. Com o "reduzir
  movimento" a cena fica parada, e a luta mostra só o resultado.
- **As barras são de segmentos** (`.petmeter`, `.petsegs`: dez na comida, na alegria, na energia e na saúde; cinco no
  jeito), sem cor: o cheio é o texto a 72%. Só a barra baixa (abaixo de 25) usa `--down`, com o rótulo junto. As forças
  são barras contínuas (`.petstatbar`) com o número ao lado e, embaixo, o talento e o que o elemento faz com ela
  ("talento alto · o elemento puxa").
- **A cor do destaque** fica para **Chocar o ovo** (a tela sem bichinho), para **Começar** e **Elogiar** no mini jogo
  e para **Fazer carinho** no perfil de outra pessoa; "Desafiar" ao lado é `ghost`.
- **O jeito de lutar** (`.petbuilds`, no topo dos Talentos): para onde os talentos e as escolhas únicas puxam (Tanque, Golpe,
  Arcano), o que mais puxa em negrito, e uma frase com quem vence quem. Cada talento e escolha leva a etiqueta do
  arquétipo (`.petbuild`): uma palavra numa pílula cinza, sem cor (o arquétipo é texto, não tinta).
- **A sobrevivência na cena** (`petSurvivalDraw`, o Bosque e o Abismo): sem caminho pintado; os monstrinhos chegam em linha
  reta de 16 direções. Os bichinhos acordados perseguem os alvos sem postos nem limite de equipe nas levas.
  A cena interpola as posições calculadas pelo servidor. Cada caçador alterna a passada no próprio ritmo e olha para
  quem está atacando. A folhagem fica translúcida quando cobre um bichinho em combate, inclusive os aliados.
  A mordida é um risco branco e o número vermelho
  em quem levou (a cura, verde), cada bichinho tem a barrinha de vida em cima, e quem cai fica deitado e apagado até a
  próxima rodada. A linha de baixo diz "Nível N · X de pé"; o painel da defesa e o cartão do lugar dizem o tipo do mapa.
- **A garra na luta** aparece em lilás logo abaixo da vida do bichinho na cena e nas fichas de vida da Arena. Cada barra
  acompanha o saldo da reprise. No Forte, onde a vida é a do cristal, a garra aparece sozinha acima de cada bichinho.
- **A linha de sub-abas** (um `.seg` com `aria-pressed`) fica embaixo do card do bichinho, que não sai da tela ao trocar.
  Só aparece com Lugares, Ficha e Mais. O estado vai em `patch()`, e a marcação do seletor fora dele.
- **O retrato na ficha** (18/11/2026, o dono: "uma imagem maior dele pra poder ver os detalhes"): no alto da Ficha, o
  bichinho no verde de visor (`--lcd-bg`), aumentado um número inteiro de vezes com `image-rendering: pixelated` (nunca
  borrado), com o nome embaixo; no computador (720 px ou mais), ao lado do hexágono das forças (`.petsheethead`). A
  escala vem do app.js em variáveis (`--z1`, `--z2`, `--z3`), porque o CSS não arredonda para baixo em todo navegador.
- **A escala dos bichinhos** separa a resolução da arte do porte na cena. A Bolota de Raio, o Rabo-de-Cuia e o Golem de Brasa
  usam quadros nativos de 48×48 e ocupam uma caixa de 24×24 no mundo. A cena tem dois pixels internos por unidade
  para conservar o detalhe. Os quadros de 32×32 dos outros lendários conservam o porte deles. Sombra, balões,
  sobreposição do cenário e toques usam as coordenadas da cena. Ficha e nascimento mostram o quadro nativo.
- **A ficha** (`.petsheet`) é uma lista de definições: fase, forma, criação, idade, elemento, vantagens e afinidades.
  Os ganhos de experiência e raridade e a origem dos elementos ficam em **Como evolui**.
- **O treino:** uma linha por força, com o nome do mini jogo, a prática e um botão de duas setas para cima, com o
  nome acessível “Treinar” seguido do atributo. No painel largo, as seis forças ficam em duas colunas. A barra de cada
  força vem em quatro cores pela origem do ponto (nascimento, níveis, investido, talentos), com a legenda embaixo das
  seis (o dono, 10/12/2026; as cores em `docs/bichinho-arte.md`, seção 7). O **i** explica o
  treino, e os números da build e o monitor de neurônios abrem ao toque. A chave "Sozinho" treina sem o
  jogo: é a alternativa para quem não pode ou não quer jogar (tempo de reação, toque fino), e a escolha fica guardada.
  Depois do treino, a faixa `.petjudge` pergunta "O que você diz?" com **Elogiar** e **Bronca**.
- **Os painéis compactos** usam o cabeçalho de grupo do Cardline. O atalho do baú fica no cabeçalho de Equipamento, os
  testes de Ataque e Defesa ficam no cartão do treinador e os Recursos usam `.slist.listrows` com ícone, nome e saldo
  à direita. Toque num recurso para ler a origem e o uso. A Feira agrupa Comprar e Vender com `kvHead()` e mostra
  preços com o ícone da moeda e o valor. A máquina do rancho usa o mesmo padrão e guarda as chances em **Como funciona**.
  Na Turma e na reserva, as ações ficam alinhadas à direita também no celular. Os ícones têm nome acessível, e a
  ação Despedir fica por extenso. No Álbum, o progresso do Monstrodex e o próximo prêmio aparecem antes da grade.
  As espécies, os outros marcos e as combinações de cada elemento abrem ao toque.
- **O mini jogo é um diálogo** (`.petgame`): o nome, como se joga numa frase, a tela (`.petlcd`, o verde de visor:
  `--lcd-bg`, `--lcd-ink`), uma linha de estado (`role="status"`) e **Começar**. Nada começa sozinho. Cada jogo dura
  poucos segundos, joga-se com um toque (ou dois lados) e também pelo teclado (espaço, setas, 1 a 4). A tela tem
  `touch-action: none` para o toque rápido não rolar nem ampliar a página. No fim, o resultado em uma frase, com
  **Elogiar** e **Fechar**; fechar no meio conta o que foi feito. A linha dos botões tem altura mínima para o diálogo
  não pular quando "Começar" some.
- **Os lugares** (`.petplaces`) reaproveitam `.runrow`: a miniatura do lugar (a cena dele em pequeno), o nome, o que
  ele dá e quantos bichinhos estão lá; o atual é uma opção marcada (fundo a 7% e "✓", sem cor).
- **A raridade com cara própria** (16/11/2026, o dono: "identidade visual dos itens épicos e dos pets épicos precisa
  ser diferente, pra dar de fato a sensação de ter algo único; o fundo dos itens na listagem pode ter cor de acordo com
  a raridade, assim como dos pets"). A regra de antes ("a raridade é uma palavra, sem cor") caiu: a escada de cores é a
  de sempre dos jogos desde o Diablo (verde, azul, roxo, dourado), que as pessoas já sabem ler, e as cores são tokens
  (`--rar-incomum` … `--rar-lendario`, mais escuras no claro). A linha de uma lista ganha `.prar .prar-<raridade>` (o
  `.rar` já era a raridade das cartas: não reaproveitar): o comum fica como era; do incomum em diante, o fundo em degradê
  e a barra na cor à esquerda; o **épico** ganha a borda acesa, o brilho em volta e um reflexo que passa de tempos em
  tempos; o **lendário**, o dourado que pulsa, o reflexo mais rápido e as faíscas piscando. O nome vai na cor (o
  lendário, em degradê dourado), a palavra da raridade vira uma pílula na cor dela (`.rarchip`, `petRarChip`) e o ícone
  (o item, a comida, o item do rancho, a miniatura do bichinho) ganha a moldura. Vale no menu de comer, no baú, na ficha,
  na feira, nos itens do rancho, na reserva, nos outros bichinhos e no salão. O bichinho épico e o lendário ganham a
  moldura acesa em volta da cena e o nome na cor (`.petcard[data-rar]`: o card é vidro e não ganha fundo). Com "reduzir
  movimento", fica a cor, sem o reflexo nem o pulso.
- **A feira** (16/11/2026, o dono: "a loja precisa ficar em uma região do mapa, você vai pra lá e ao clicar na
  construção/vendedor mostra os itens, estilo uma feira"): um lugar do mapa (`PET_MAP.feira`, as tendas listradas
  perto da praça) com a cena dela (`PET_SCENES.feira`): o chão batido, as tendas e o varal de bandeirinhas no fundo
  (`PET_BACKDROPS.tendas`) e quatro barracas (`petStall`, em `PET_STALL_AT`): a lona listrada nas cores de cada uma, a
  placa com o desenho do que vende, quem atende atrás do balcão (pisca e respira) e o que fica no balcão (as frutas, os
  frascos, os rolos de tecido e a cartola, o elmo e a espada, com a bigorna e o fogo da forja do lado). A quitanda, o
  boticário e o ferreiro crescem com o nível de cada uma (18/11/2026: um desenho por nível, de 1 a 10, com o que o nível
  abre, e a obra quando sobe; as regras estão na bíblia de arte, `docs/bichinho-arte.md`, "A feira que cresce"); o
  ferreiro fica no meio da fileira da frente e o ateliê, que não tem nível, na beira. **Cada barraca é
  um botão HTML por cima do desenho** (`.petstall`, do tamanho dela: `--petz` e `--petw` vêm do `petFit`), com o nome
  numa pílula escura no balcão; as coisas soltas do cenário ficam fora da frente delas. Tocar abre **o diálogo da
  feira** (`petShop`, `.petshop`): as quatro barracas num `.seg`, quem atende (`petStallImg`, a barraca no nível dela em 2
  vezes, 104×100, e o nome; logo depois de investir, a obra toca ali) e o que ela vende,
  com o preço no botão. Longe da feira o diálogo abre igual (as moedas no topo da cena levam a ele), mas o preço vira
  texto e o topo diz onde ele está, com **Ir para a feira** (a ação principal; fecha o diálogo e ele vai). O ferreiro
  mostra o conjunto ao lado do nível de cada peça da vitrine. A encomenda e a aposta mostram o nome da peça e o conjunto
  logo abaixo do botão depois da entrega no baú. A vitrine também mostra os bônus, o poder e "vendido" no que já saiu.
- **A cabeça** (`petBrainHtml`, na aba Treino): uma linha por grupo de neurônios, com o nome, os disparos no tempo
  (`.petraster`) e a taxa em Hz. Quem venceu a disputa fica em negrito, sem cor. Por padrão só aparece o que está ativo;
  "Ver a rede inteira" mostra todos os grupos. "O que aprendeu" é uma lista de frases ("Foco → Obedecer", "mais forte"
  em `--up`, "mais fraco" em `--down`): número de sinapse não diz nada a quem cuida.
- **A morte:** a tela de chocar o ovo mostra a lápide na cena do rancho e uma frase ("Faísca morreu de fome, com 12
  dias. O próximo ovo herda um décimo das forças dele."). Sem diálogo, sem vermelho: a notícia já é ruim. O aviso de
  fome, de doença e de velhice chega antes pelo sino.
- **A luta** é um diálogo (`.petfight`). A da arena (16/11/2026, em tempo real, `openArena`) é a rodada da defesa na
  areia: a cena da Arena (o chão, os objetos e a moldura do lugar, copiados para não brigar com a cena de trás) na
  largura do diálogo, em 2 ou 3 vezes; quem está no mesmo lado divide a cor do anel embaixo. Cada um anda pelo caminho
  guardado, com a vida em cima da cabeça e o sinal do jeito que a rede acabou de escolher (a veia vermelha avança,
  a estrela cerca, a gota recua; a guarda é a pose). O golpe voa como na defesa, o poder e o combo usam o mesmo desenho,
  os efeitos ficam em cima de quem levou e o dano sobe em números (amarelo o crítico, cinza o que a guarda segurou). Em
  cima, a lista com a vida de cada um; embaixo, uma frase só com o que é grande (o poder, o combo, quem caiu, o fim),
  para o leitor de tela não receber uma linha por golpe. "2×" e "Pular"/"Ver de novo". As lutas de antes (por vezes)
  e as de dois de antes da arena abrem como eram. Cabe em 320 px. Quando só dois aliados ficam de pé num ciclo, a
  separação aparece no anel e na bolinha da lista no mesmo instante, com um aviso na frase da luta.
- **O treino com o treinador** (19/11/2026, o dono: "dois botões validar ataque e validar defesa… um personagem fake que
  é seu treinador… e os dados coletados vão aparecer na parte inferior"): na aba Treino, embaixo das forças, o grupo
  **Com o treinador** (`kvHead`) com a frase do que cada um mede e os dois botões lado a lado (`.petspar`, `ghost`: a
  ação principal da aba é o Treinar de cada força). Tocar leva ele ao campo e abre a rodada no diálogo da luta: é o
  `openArena` com opções (`openSpar`: a cena do campo, o título, a frase do começo e do fim, sem a lista da vida em cima,
  que o painel já mostra). **O painel de baixo** (`.petmeter`, `petMeterHtml`) conta junto com a luta, de segundo em
  segundo: três números grandes (no ataque, o DPS, o dano total e os críticos; na defesa, o DPS levado, a vida e as
  esquivas), de onde veio o dano em barras (`.petstatbar`, sem cor nova: o golpe, o arcano e o efeito) e o resto numa
  lista de definições (duas colunas; uma abaixo de 400 px). Os números são `.num` (tabulares), para a linha não dançar
  quando mudam. O tempo diz "9 s de 30", nunca o tempo em que ele caiu (entregaria o fim). Embaixo, a frase do que o
  treinador é e só o que a rodada não mede (o multiplicador do crítico, o poder a cada tantos golpes, o quanto a defesa
  segura): a chance de crítico e o ritmo "no papel" brigavam com os medidos, que contam o andar e o humor da luta.
  **Outra rodada** (`ghost`) mede de novo, com outra amostra. Cabe em 320 px.
  Desde 09/12/2026 (a sugestão #52), o treinador nunca cai, e a lista ganha o dano médio por golpe, por poder e a
  recarga do poder; os números grandes do quadro saem curtos (`petBig`: "584 mil", "17,6 mi") para caberem em três
  colunas no celular.
- **O resultado da Noite da Arena** (09/12/2026, o dono: "um painel semelhante a esse do treinador Apito por jogador e um
  ranking de quem causou mais dano, quem tankou mais, quem curou mais"): o botão **Resultado da Noite de dd/mm**
  (`ghost`, com o ícone da taça) no bloco da Noite, embaixo da Arena, abre o diálogo (`openNightReport`). Em cima, os
  três rankings (`.petnightranks`: lado a lado no computador, um embaixo do outro abaixo de 700 px), cada um com o ícone
  (`desafiar`, `imune`, `curandeiro`), o que mede e até 5 linhas; a sua conta vem sempre, em negrito, mesmo fora do top.
  Cada linha é um botão: tocar troca o painel de baixo, que é o do treino (`#pet-meter`, `petNightPanelHtml`): o DPS
  (por segundo de pé), o dano total e o levado; o dano por tipo em barras; e a lista. A linha escolhida fica marcada com
  o fundo, sem a cor do destaque. Quem a conta não vê aparece como "Outra conta". Cabe em 320 px.
- **O resultado da Noite refeito** (09/12/2026, o dono: "nem consegui entender quem ganhou… nem vi meu prêmio… nem pódio
  nem participantes… monte de texto gigante que são explicativo que poderiam estar em um i"; e "a opção de reprise com
  aquele 2× algo parecido com professor Apito"): o diálogo abre com o **pódio** (`.petnightpodium`: o 2º, o 1º e o 3º, o
  1º no meio e mais alto, com o desenho de cada um a 48 px, a coroa do campeão em cima e o degrau em ouro, prata e cobre),
  **Seu prêmio** (`.petnightprize`: o baú da liga, a colocação e o que tinha em pílulas; **Abrir o baú** em `btn` quando
  fechado, o roxo da Noite em volta), a linha do item da Noite, **Participantes** (a lista com o desenho, os pontos, os
  ciclos e o baú), **Destaques** (três botões: mais dano, o tanque, mais cura) e o painel do treino de quem está tocado,
  com **Ver a reprise do melhor ciclo** (`ghost`, abre a reprise de sempre, com o 2× e o Pular). As regras ficam no
  `infoBtn` do título. Em todo o resultado, o nome é o do bichinho que mais lutou pela conta, e a conta vem ao lado em
  `.petnacct`, menor e apagada (o dono, 09/12/2026: "em vez do nome da conta deveria ter o nome do bichinho"). No painel
  de quem está tocado, em cima, o **Prêmio** (`.petnightwon`: as pílulas das moedas, do pó, da pedra, do item e da Trombeta)
  e **De onde vieram os pontos** (as quatro barras do placar, com "1.042 × 3"), o dono em 10/12/2026: "na hora de
  selecionar o primeiro e o terceiro no pódio podia mostrar os prêmios deles" e "foi de kill? foi de último vivo?". A
  reprise de um ciclo da Arena, no diálogo, usa a Arena em pé (a mesma de ao vivo), com a largura da caixa (até 380 px)
  também no computador (`.petarenatall`; o `petFit` não usa os 540 px da tela larga dentro de um `dialog`). Fora da Noite, o cartão da Arena mostra a faixa do resultado (`.petnightresult`) com a colocação e
  **Ver o resultado** (`btn` com o baú esperando, `ghost` depois). Na primeira visita com o baú esperando, o diálogo abre
  sozinho, uma vez por Noite (`petnightseen`). Na faixa e no bloco da Noite, as frases ficaram curtas e o como funciona foi
  para o (i).
- **O selo da Noite no mapa** (09/12/2026, o dono: "ele avisa que horas vai ser e quanto tempo falta? Semelhante a batalha
  dos 3 chefes?"): o mesmo selo da Reunião (`.petpinnoite`, a pílula ao lado do nome do ponto), com a taça e o roxo da
  noite no lugar da coroa e do vermelho, `petnoite.TEASE` (48 h) antes: "5h", "2d"; durante, "agora", num roxo mais claro.
  O nome falado do ponto diz "Noite da Arena em 5h 20min" ou "agora, até 22:00". No bloco da Noite, antes, a linha
  "Começa em…" com a taça; durante, o "até 22h (falta 1h 20min)" no cabeçalho.
- **A escalação da Noite** (09/12/2026, o dono: "pode deixar a imagem do personagem selecionado acima em cor meio
  opaco"; e depois: "ao clicar na arena já na primeira tela precisa tá mais claro que vai ter o evento… e ali mesmo
  precisa trazer a parte de escala, pode usar a própria lista de personagem dali"): no cartão da Arena (o que abre ao
  tocar no ponto do mapa), com a Noite anunciada ou acontecendo, a faixa da Noite no alto (`.petnightbanner`: a taça, o
  roxo do selo, quando começa ou quanto falta e o que a escala faz) e a escala na própria lista **Quem luta**: o escalado
  ganha o `kindchip` "escalado" e vem escolhido, e a ação principal (`btn`) vira **Escalar … para a Noite** (o **Levar**
  ou **Mandar** de sempre fica `ghost` ao lado, antes da Noite); no escalado, **Tirar da escala** (`ghost`); em quem não
  pode, o botão desligado e o porquê. Embaixo da Arena à vista, o bloco da Noite só mostra o escalado num cartão
  (`.petnightpick`: o desenho, o pé em que está e o **Tirar**), sem uma segunda lista. No mapa, até a hora, o escalado fica em cima do ponto da Arena, a 70% e parado, com um contorno branco de
  1 px (`.petpinghost`): sem o contorno, meio transparente, ele sumia no chão do mapa. Lutando, ele aparece inteiro. Cabe em
  320 px.
- **Armadilhas:** `.petranch > li > .runrow` precisa de `flex-basis: 100%` no celular (senão o nome espreme ao lado
  dos botões); o botão do treino desligado durante o pedido tem de religar à mão quando o HTML não muda (o `patch()`
  não troca o que ficou igual).
- **O que a captura não mostra:** os bichinhos andando, os mini jogos na mão (o tempo de cada um foi acertado no
  computador), o toque num bichinho que anda, a reprise da luta, as animações de cada cuidado e a rodada da defesa em
  movimento (as capturas pegam um instante).
- **Estilo v2 dos cenários** (16/11/2026, pelas referências do dono: o Vulcão com a mina, os estandartes e a lava; a Praia
  com a cabana, o píer e o mar; o mapa ilustrado com os nomes em pílulas). O que as referências têm e a cena não tinha:
  moldura, centro, luz e textura. Entrou por cima do que cada lugar já tinha (`PET_V2`), sem trocar o desenho em pixels:
  - **a moldura da frente** (`petFront`, guardada numa tela por lugar e largura): a faixa de baixo (o mar raso com
    pedras e coral, o basalto com a lava escorrendo, as rochas, a neve ou os arbustos), as pedras dos lados e a vinheta
    em degraus. Ela fica por cima dos bichinhos e dos monstrinhos, mas abaixo do tempo e do escuro da noite;
  - **a plataforma redonda do meio** (`PET_PLATFORMS`: pedra, musgo, gelo, cristal, runa acesa, deque de madeira), pintada
    no chão antes do caminho da defesa. Nos lugares com caminho ela fica dentro da curva (`petPlatformAt`), e nenhuma
    coisa do cenário nasce em cima dela;
  - **a luz** (`petGlow`, `PET_LIGHTS`): o halo das tochas, da lava, do caldeirão, dos cristais e da runa, desenhado com
    `lighter` depois do escuro, para brilhar mais à noite e nos lugares escuros. Com "reduzir movimento", não tremula;
  - **o Vulcão** ganhou o chão de basalto roxo, as rachaduras que se dividem com a lava acesa (`cracks2`), o fundo com o
    vulcão em erupção e a cascata de lava (`vulcao2`), os estandartes, o caldeirão e o carrinho de mina. **A Praia**
    ganhou a cabana com o toldo listrado e as pranchas.
  - Falta, para as próximas referências: o fundo e as coisas próprias dos outros lugares e o mapa no estilo ilustrado.
- **Estilo v2, etapa 2** (16/11/2026; o dono: "as rochas são uma bola sem detalhe", pediu pesquisar pixel art e aplicar).
  O que a pesquisa trouxe ([Slynyrd 13, rochas](https://slynyrd.com/blog/2019/1/22/pixelblog-13-rocks),
  [Slynyrd 21, objetos vistos de cima](https://www.slynyrd.com/blog/2019/9/18/pixelblog-21-top-down-objects),
  [Lospec, contornos com cor](https://lospec.com/articles/pixel-art-outlines-part-2-using-color),
  [rochas e lava vistas de cima](https://itch.io/t/4210477/pixel-art-top-down-doom-part-2-rocks-and-lava-nsfw)) e como entrou:
  - **a pedra facetada** (`petRockCv`, `petRock`, `PET_RAMPS`): o polígono angular com a base reta, as faces (sementes de
    Voronoi, cada uma com a inclinação dela), a luz de cima e da esquerda, o tampo aceso e a frente na sombra (a vista
    de cima e de frente), a aresta entre faces (brilho no lado aceso, linha no escuro), o contorno seletivo (escuro só
    embaixo e à direita, nunca preto), as rachaduras com o brilho acima, as pintas e a sombra curta. As rampas têm sete
    tons com hue shift (a sombra puxa para o roxo ou o azul, a luz para o quente) e combinam com o chão de cada lugar
    (`PET_ROCKS`). Perto da lava, a beira de baixo acende (`rim`); no Pico, a capa de neve; no Bosque, a de musgo;
  - **a lava** (`petLavaCv`, `PET_LAVA`): a rampa vermelho → laranja → amarelo → quase branco, a crosta em placas (a
    borda de cada placa mais escura), a beira serrilhada de basalto aceso por dentro e as ilhotas de pedra;
  - **o Vulcão**: as colunas de basalto na frente (`petColumns`: o tampo de seis lados aceso, a face com os veios, a lava
    nos vãos), as pedras empilhadas dos lados, os braseiros de pedra, as samambaias vermelhas, a entrada da mina com as
    lanternas, os trilhos com os dormentes e o carrinho, e a fileira de pedras do pé do penhasco apagada pela fumaça;
  - as pedras de todos os lugares (`rock`, `boulder`, a moldura e as pedrinhas do chão) passaram a ser facetadas.
  - Armadilha: a coisa do cenário perto do caminho da defesa não nasce (`petNearRoad`); a poça de lava encolhe com a
    largura da cena para caber dentro da curva no celular.
- **Estilo v2, etapa 3** (16/11/2026; o dono: "o caminho dos monstros e os outros itens ainda estão ruins; o caminho
  não pode ser padrão em todo mapa, cada um precisa ter um formato diferente"):
  - **um traçado por lugar** (`PET_PATHS`): em degraus na Praça e na Cidadela; em S no Vulcão; em onda na Praia e no
    Pântano; sinuoso no Bosque; em zigue-zague de montanha no Pico; em arco na Gruta; em terraços na Pedreira. Com
    `curve`, passa por Catmull-Rom. O servidor só conta a distância andada, então o formato é só da página;
    `petAlong` passou a medir em linha reta (não mais em quarteirões);
  - **um material por lugar** (`PET_ROAD_MATS`), pintado pixel a pixel pela distância ao meio e pelo quanto andou
    (`petRoadPaint`): o calçamento em fileiras desencontradas, as lajes de basalto com lava em algumas juntas, a
    passarela de tábuas atravessadas com pregos e postes, a terra com sulcos, raízes e grama invadindo, a neve com a
    sombra azul e as pegadas, a pedra da gruta com cristais, o cascalho com os sulcos das rodas e a areia com as marcas
    do vento. A beirada de cima é clara, as outras escuras, e uma sombra rasa em volta deixa o caminho um pouco abaixo;
  - **a plataforma do meio** procura sozinha o ponto do chão mais longe do caminho (`petPlatformAt`), porque cada
    traçado deixa um vão diferente;
  - **os objetos** (técnica das pedras): a folhagem em tufos (`petFoliageCv`: cada tufo aceso de cima e da esquerda,
    os de baixo na frente, o contorno embaixo e à direita e o brilho em pintas, como folhas) nas árvores e nos
    arbustos; o tronco com a casca e a raiz (`petBark`); o pinheiro em quatro camadas serrilhadas (com neve no Pico);
    o barril com aduelas e aros; o caixote com tampo, tábuas, reforço e pregos; o carrinho de mina com rebites e
    minério; o estandarte com dobras, barra dourada e ponta rasgada.
- **Os monstrinhos por lugar** (16/11/2026; pesquisa: a silhueta decide e tem de ler em um segundo; o tema entra por
  peças que mudam a forma, como cristais no gelo e rochas na lava; duas ou três cores por parte e contraste alto nos olhos;
  monstro de lugar é bicho real exagerado). O corpo do tipo (`PET_MON`) leva por cima as peças do lugar (`PET_SKINS`,
  `PET_PARTS`, presas nos pontos de cada tipo em `PET_MON_AT`): placas de basalto, rachaduras e chama; campânula e
  tentáculos, pinças com olhos de antena, concha em espiral, casco de tartaruga; pintas, folhas, asas de mariposa, rabo
  aceso, espinhos; capa de neve, pontas de gelo, olhos de coruja, pelo; cristais, miolo aceso, orelhas grandes, ondas de
  eco; capacete com lanterna, broca, poeira, tijolos. As espécies de cor marcante têm a rampa própria (`PET_MON_RAMP`); as
  outras ficam na cor do elemento, que diz contra quem ele é forte.
- **Mais objetos no v2** (16/11/2026, pela [Slynyrd 44, árvores](https://www.slynyrd.com/blog/2023/5/22/pixelblog-44-top-down-trees):
  tufos de forma parecida e bem espalhados, sombreados como esfera, quatro ou cinco cores por tufo, o tronco em cilindro
  com listras de casca mais largas no meio, nós e raízes): o coqueiro (o tronco curvo em anéis, os cocos, as folhas com a
  nervura e os folíolos caindo na ponta), o guarda-sol em gomos com a beira recortada, a tocha com o pano e o suporte, o
  poste com a lanterna de vidro, a estátua de bronze no pedestal com a placa, a fonte com a água e os jatos, os cristais
  em prismas que pulsam, os cogumelos que brilham, o toco com os anéis, o tronco caído com musgo, o boneco de neve e a
  cabana de troncos com o telhado de neve grossa e os pingentes.
- **Os fundos de cada lugar** (16/11/2026). A [Slynyrd 62, paisagens](https://www.slynyrd.com/blog/2026/5/27/pixelblog-62-landscape-backgrounds)
  manda montar o fundo em planos simples, não num plano muito detalhado: o de perto mais saturado e com mais contraste, e
  cada plano para trás mais claro, menos saturado e puxado para a cor do céu (na floresta, o de longe esquenta para o
  amarelo e o de perto esfria para o azul). A [Slynyrd 51, cidade](https://slynyrd.com/blog/2024/7/25/pixelblog-51-city-builder)
  desenha a casa do telhado para baixo, com a sombra do beiral e o contorno num tom mais escuro que o vizinho, não o
  preto. No `PET_BACKDROPS`: a rua da Praça (telhas em fileiras desencontradas, a cumeeira acesa, reboco, tijolo ou
  enxaimel, janelas com veneziana e floreira, lojas de toldo, chaminés e águas-furtadas), a floresta em três planos com
  os fachos de luz, a cordilheira em dois planos com a face da esquerda acesa e a neve rasgada, a parede da gruta com as
  colunas, as estalactites e os cristais que brilham, e a pedreira em bancadas de blocos com o guindaste e o andaime. O Forte
  tem a muralha dele (ameias, fiadas de pedra com musgo, seteiras e estandartes), separada da pedreira. O
  mar da Praia ganhou o céu, a ilha longe, as faixas de fundo, as cristas e o raso turquesa; o píer e o barco foram
  refeitos, e a plataforma do meio virou um medalhão de pedra na Praça, a roda de cogumelos no Bosque e o lago congelado
  no Pico. Os cones cinza viraram estalagmites, montes de cascalho, blocos cortados e a picareta cravada.
- **O corpo dos monstrinhos** (16/11/2026): o volume (`petVol`) tem o contorno, a sombra com o miolo mais fundo, o
  meio-tom pontilhado na virada da luz, a luz rebatida embaixo e o brilho. Cada tipo ganhou o que o identifica: a poça e a
  gota da gosma, a membrana com os dedos do morcego, a carapaça partida com o reflexo do besouro, a barra em ondas da
  assombração, as lamelas e o anel do cogumelo, as faixas da carapaça do tatu, a concha em espiral e o rastro da lesma.
- **O mapa ilustrado** (16/11/2026): as serras em dois planos com o céu atrás e os pinheiros no sopé, o vulcão com a face
  acesa, a fumaça e o chão rachado, os penhascos da gruta em degraus com cachos de cristal, a mata em tufos, morrinhos e
  canteiros na grama, o mar com o raso e as cristas, a rosa dos ventos e a moldura escurecida. Um rio da serra ao mar
  ficou de fora: com ~215 pontos de largura não cabe entre a Praça, o Campo e o píer.
  Na segunda passada (o dono: "o mapa e a fronteira ainda precisam de refino"), cada lugar virou uma miniatura em 3/4
  com sombra no chão (`petMapHouse`, `petMapTower`, `petMapTree`, `petMapShadow`): a Praça de pedra em anéis com a fonte
  e as casinhas, o Rancho com o celeiro e os canteiros, a Arena em anfiteatro, o Forte com as muralhas, as torres de cone
  e o cristal, o Campo com a pista oval, a cava em degraus da Pedreira (mais escura a cada degrau), as tendas da Feira, o
  píer de tábuas, as ruínas em colunas e os penhascos da Gruta em blocos de tamanhos diferentes com a boca em arco.
- **A fronteira** (16/11/2026): o céu de fim de tarde com estrelas e serras longe; o chão de cada ponto fica com a região
  mais perto, com a borda tremida por ruído (neve, brejo, areia, rocha roxa; o resto é estepe), cada um com a sua textura.
  A Geleira é um maciço de gelo com a língua e as fendas, a Cidadela uma ilha de pedra em ponta sobre nuvens com o templo
  de colunas e degraus que flutuam até ela, o Pântano tem poças com o céu refletido, vitórias-régias, taboas e árvores
  mortas com musgo, as Dunas têm cristas de luz e sombra, cactos e a coluna enterrada, e o Abismo é uma fenda com a luz
  roxa no fundo e pedras flutuando. O portão de volta tem arco de pedra, pedra-chave, o redemoinho aceso e as tochas. A
  névoa dos lugares fechados são rolos com a barriga escura e o alto aceso.
- **O cartão do lugar (Lugares → Mapa, 19/11/2026).** Mesmo pedido do covil: sem a lista de frases. O cartão abre com o
  nome e o tipo, e cada fato é um chip com ícone e uma palavra só (o tempo com ♥ ou ✕ para o gosto dele, o recorde da
  defesa, o chefão de evento com a vida, a estadia em `n/máx`, quantos bichinhos de outros estão lá, os monstrinhos, o que
  cai mais, "Novo" na descoberta; "Nível N" tracejado no lugar fechado). A frase inteira, com a descrição do lugar em
  "Sobre", só aparece ao tocar o chip (`PET.mapChip`, que zera ao trocar de lugar). Reusa `.petlairaff`.
- **O covil (Lugares → Covil, 18/11/2026).** O dono: "tem uma porrada de texto e nada muito visual prático, exemplo
  tentativas e riscada as feitas até o lvl dos chefe do covil mal dá para ver o que passei e não passei". A sub-aba
  passou de "Chefão" para "Covil" (o chefão da defesa e o de evento se confundiam). Abre com o chefão do lugar, o grau
  disponível e o prêmio. O **i** do cabeçalho explica os chamados. As mecânicas da semana ficam depois do prêmio,
  em chips com ícone e descrição ao toque. Ao lado do retrato, a linha "Chamar no grau X custa" e a comida em dois chips (o desenho, o
  "×8" pedido em destaque e o "tem 14" embaixo; o dono não leu "30/8" como custo); o que falta fica tracejado e apagado (30/11/2026: o chamado passou a custar comida, sem
  energia e sem limite por dia). O grau abaixo da beira mostra o fragmento (só dá fragmentos), e o próximo diz
  "comida" quando falta. O prêmio mostra a chance do ovo com o desenho do ovo da expedição, a raridade do ovo numa
  linha, e quantos chamados de hoje ainda dão fragmentos. Os dez graus têm três formas: o vencido na semana cheio com o visto, o próximo na cor do destaque
  (é a ação da tela: "lutar", ou "amanhã" sem tentativa), o fechado tracejado e apagado com o cadeado, e a coroa no
  melhor de sempre. O **i** de **Graus** explica essas marcas. O prêmio do grau aberto é uma fileira de ícones com o número (o item, o pó, a
  chance da pedra e da relíquia, os fragmentos, as moedas) e o repetido até segunda; a relíquia tem as estrelas e a barra
  dos fragmentos até a próxima. Em "Todos os covis", cada chefão tem a régua de I a X acesa até o melhor e as estrelas.
  Os números vêm do servidor (`petlair.prize` e `relic.need`), não da página. A grade e o prêmio param em ~560 px no
  computador. Derrubar o chefão libera o próximo grau de quem chamou na mesma hora. A aba aberta acompanha a queda,
  e o prêmio chega depois da contagem do dano. Na cena do covil, a barra aparece cheia na chegada e os golpes começam
  depois da entrada, mesmo se a rodada já estiver em andamento. O rastro de dano aparece também no golpe final. A
  queda vale no fim da rodada (o dano dela sai de uma vez, e na cena o chefão não cai antes). Quando a rodada tira
  mais que a vida dele (o chamado bem abaixo da beira, sem a compressão do evento), cada golpe tira a sua parte da
  rodada e a barra chega a zero no último, junto com a cena; antes ela zerava no primeiro golpe e ficava no "×0"
  preto, com o chefão ainda lutando.
  - **O salto (08/12/2026; o dono: "estou no 10, quero ter opção de ir pro 11 e também de ir pro 15 e 20 direto, mas
    pro 15 eu pagaria 5× o custo e receberia 5× a recompensa").** Os dois saltos (`here.jumps`) entram na própria grade,
    logo depois do grau aberto, com o número do grau e "⇈×5" / "⇈×10" (o ícone `subir`, o multiplicador em negrito na cor
    do texto): a linha de baixo vira a escolha de quanto chamar. O grau aberto continua chamando com um toque. O salto
    não: o primeiro toque escolhe (`PET.lairJump`), e a cor do destaque passa para ele ("chamar"); o grau aberto fica
    neutro com "×1" e volta a ser o escolhido no toque. Assim a tela tem uma só ação colorida, e o salto, que come a
    comida de todos os graus, nunca sai de um toque só (um segundo toque em menos de 0,5 s é ignorado: o toque duplo sem
    querer). Escolhido o salto, trocam juntos o "Chamar no grau X custa" (a comida somada, com o "tem" e o tracejado do
    que falta) e o quadro do prêmio: "Salto do 333 ao 337 · o prêmio dos 5 graus", a mesma fileira de ícones com as somas
    (o item e a pedra em média, "0,8"; a relíquia e o ovo como a chance de ao menos um; a experiência no **i**) e o risco
    numa linha na cor do texto ("Se não cair em uma hora, a comida dos 5 graus se perde"). Sem comida, o salto escolhido
    fica desabilitado com "comida", como o grau aberto. Os chips da comida tinham 11 px no CSS, mas o `.petoptname small`
    vem depois no arquivo e punha 12,5 px: em 320 px o "tem 103" quebrava em duas linhas. A regra agora tem os dois
    seletores.
- **Os objetivos e a lembrança (19/11/2026).** O dono pediu as duas telas do sistema de objetivos. O progresso do dia
  se vê sem abrir nada: o chip "◎ 2/3" por cima da cena, embaixo das moedas, que leva ao painel **Objetivos** no Cuidar
  (entre os cuidados e "O que aconteceu"). Hoje e A semana são linhas iguais (o quadrado do feito, o nome, a barra, o
  `n/need` e o prêmio em ícone), com o "viram à meia-noite/na segunda" no canto; os três da semana são três marcas ao lado
  da pedra. A vida são dez medalhas (o nome no toque, como os chips do covil) e a soma dos cristais que já valem. A regra
  longa fica no "Como funciona". A lembrança é um cartão em cima da cena, no destaque da escolha única, com as opções de
  talento como botões e a confirmação antes (uma vez só). O prêmio sai sozinho: não tem botão de receber.
- **A expedição na cena** (20/11/2026, o dono: "quando clicar na área do mapa que o morador foi fazer expedição muda a
  tela do jogo e mostra o monstrinho na expedição"): tocar, no mapa do vale, no destino de quem está viajando troca a cena
  pela sala da viagem e o painel de baixo pelo painel dela, como o bichinho de outra pessoa tocado: o alto do card é de
  quem viajou ("Morador do rancho", "Na expedição"), a faixa diz "Viagem de Fagulha" com **Voltar para Chefe** (`ghost`)
  e o menu redondo continua embaixo. Tocar em outro lugar do mapa, ou em outro botão do menu, volta à cena normal. A arte
  e o tempo da reprise estão na bíblia (`docs/bichinho-arte.md`, "As salas da expedição" e "A reprise da expedição").
  - **Os gomos** (`.pettriprooms`): um por sala, sem cor de destaque, com a forma dizendo o estado (cheio, com borda e o
    quanto andou, apagado); o "Sala 3 de 16" e a "volta às 14:20" ficam em cima, numa linha (`.pettriphead`).
  - **A trouxinha:** os chips do que ele achou (`.petlairaff`, sem toque), com o desenho em 2 vezes e o número; na
    pílula de cima da cena, o ícone `trouxa` com o total.
  - **O cartão do destino** (`petTripCardHtml`): o que a viagem traz em chips com o desenho e a chance em palavras, sem o
    número cru (a frase inteira fica no toque e no leitor de tela); "Quem vai" é uma lista de opções (`.petopt`, uma
    marcada por `aria-pressed`, com a lente mais cheia e o visto, sem cor), cada uma com o ofício que para e as horas
    para ele; a ação principal é **Mandar Fagulha**. Com alguém viajando, o cartão diz quem e a hora da volta e leva à
    cena (**Ver a expedição**). Na lista dos moradores, quem viaja aparece "Na expedição", com **Ver a viagem** no lugar
    do Tirar.

O retrato modular da Ficha usa o atlas da idade em alta resolução. Na cena, o encaixe dos pés continua na caixa lógica de 24 unidades. Miniaturas e retratos carregam ao entrar na área visível. O tamanho do PNG e o recorte do efeito ficam no manifesto de cada espécie. [Personagens modulares](bichinho-personagens.md)

### A Grande Ruptura no mapa

Os marcadores mostram a corrupção local em números. O marcador da última frente usa o mesmo ícone da
fenda e uma cor própria. A ficha do local informa a reação, o limiar e os dois vínculos de pulso. Na cena,
o visor mantém o número à vista e abre a mesma ficha. O aviso leva à agenda e ao relatório, que reaproveita
o pódio da Noite da Arena. Em telas estreitas, o visor entra na linha seguinte e os prêmios quebram em linhas.

Em Eventos, a próxima Ruptura aparece na lista de sete dias, no horário dela. Antes da prévia, o toque abre
a data em que as frentes aparecem no mapa. A partir da prévia, a linha leva aos detalhes da edição.

O resultado abre em diálogo no padrão da Noite da Arena. Pódio, participantes e destaques selecionam a ficha de luta.
O resultado coletivo e o baú ficam acima, e o percurso das frentes vem depois das contribuições.
