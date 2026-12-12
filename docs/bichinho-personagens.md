# Personagens modulares

A Bolota de Raio usa três corpos RGBA de 384 × 384. O filhote nasce no nível 1, o jovem no 25 e o adulto no 100. No nível 200 o veterano ganha mechas sobre o corpo adulto. Uma camada separada mostra a carta do lendário. A natureza de nascimento escolhe o modelo. A afinidade em `element2` escolhe a anatomia secundária, inclusive quando o jogador usa o Elixir do Avesso.

## Espécies em 384 px

| Espécie | Corpo e natureza | Desenvolvimento e movimento |
| --- | --- | --- |
| Bolota de Raio | `bolota` + `raio` | A crista irregular cresce junto dos punhos. Comprime o corpo para o golpe rápido. |
| Bípede de Brasa | `bipede` + `brasa` | A crista aponta para trás e a capa acompanha o salto. A mão colhe a laranja e o focinho alcança a água. |
| Bípede de Rocha | `bipede` + `rocha` | Dragão de placas dorsais. A cauda contrabalança o tronco e o material das escamas acompanha a afinidade. |
| Golem de Brasa | `golem` + `brasa` | O veio de quartzo do filhote dá lugar aos ombros cristalinos e aos punhos pesados. A antecipação é baixa e a batida é curta. |
| Bolota de Maré | `bolota` + `mare` | As primeiras pregas se abrem em barbatanas. A cauda se alonga e ondula ao caminhar. |
| Inseto de Folha | `inseto` + `folha` | O cristal cresce da gema entre as folhas até o engaste dourado. O veterano tem mechas claras sob a viseira. |
| Serpente de Sombra | `serpente` + `sombra` | A volta de trás aparece conforme o pescoço se ergue. No bote, cabeça e pescoço giram sobre a rodilha apoiada. |

As espécies da tabela usam o modelo correspondente para todas as contas e todas as sementes. A regra usa a família e a natureza de nascimento. O segundo elemento acrescenta anatomia. A Brasa e a Maré pertencem ao catálogo do jogo. As referências do pacote chamadas Gelo não viraram afinidade.

Em Dante, cada afinidade tem quadros corporais completos, desde o filhote. A crista nasce na testa e o desenho dos braços acompanha o movimento das mãos. A capa conserva a silhueta aprovada. Em Leiteiro, brota entre os ombros de pedra ou forma uma carapaça sobre um punho. Em Bibi, a ponta da nadadeira dorsal cede à nova estrutura elemental por uma máscara. Barbatanas e cauda principais permanecem na base de Maré. Cartas, chapéus cosméticos e formas despertas são camadas de progressão e estilo.

Os seis slots de combate ficam visíveis nas listas de itens. Os modelos de 384 px mantêm o corpo livre na cena. A produção das três novas espécies usa os PNGs de autoria, o arquivo de encaixes e `uv run python -m scripts.bichinho_atlas_384 PASTA_DE_BASES cardline/web/pets`. Cada quadro corporal é empacotado em RGBA com origem comum `[192, 365]`. Leiteiro e Bibi têm atlas compostos com recortes independentes. Os arquivos `scripts/bichinho_leiteiro_juntas.json` e `scripts/bichinho_bibi_juntas.json` declaram os pivôs, a hierarquia e as máscaras de cada idade. O Leiteiro tem placas de quartzo ligadas ao tronco e punhos articulados. A Bibi tem nadadeiras móveis e duas seções de cauda a partir da forma jovem. Os pés podem girar no tornozelo para acertar o apoio no chão. O golpe sai do quadro 7, com a posição do projétil lida do punho ou da nadadeira nessa pose. As afinidades do dorso, da crista e da cauda usam as mesmas rotações do corpo.

O Dante aprovado na Praça usa os manifestos de `cardline/web/pets/dante-veterano/`. Para gerar as três idades, rode `uv run --with playwright python scripts/bichinho_dante_veterano.py cardline/web/pets/dante-veterano`. A escala de cena é 1,16 para as três fases. O comprimento das pernas, da capa e das mechas muda no desenho de cada idade. Na base e em cada pose, `elementSources` escolhe o atlas do corpo pela afinidade antes de aplicar a tinta. As poses `drink` e `pick` declaram um `contactFrame` e o ponto de contato em cada quadro. As reprises antigas do Dante usam o mesmo desenho. O [Bípede de Rocha](bichinho-lore/bichinhos/bipede-de-rocha.md) herdou o dragão original e usa os manifestos de `cardline/web/pets/dragao-rocha/`. [Identidade e afinidades do Dante](bichinho-lore/bichinhos/dante.md)

Para gerar o dragão nas três idades, rode `uv run python -m scripts.bichinho_dragao_rocha`. O gerador usa a arte de origem em `pets/dante/` e aplica o material de cada afinidade antes de movimentar o corpo. Os despertares Colosso e Titã usam as peças de Rocha do tronco e dos punhos.

O Silvão usa contornos largos e olhos separados para a leitura nas 24 unidades da cena. O gerador `uv run python -m scripts.bichinho_silvao cardline/web/pets/silvao` desenha as três idades e monta os quadros com rodilha, pescoço e cabeça independentes. As mutações de cada idade guardam recortes de dorso, crista e escama com encaixes próprios. No quadro 7 do ataque, do crítico e do poder, o encaixe do focinho indica a origem do projétil. Veja a [identidade da espécie](bichinho-lore/bichinhos/silvao.md).

## Produzir uma espécie

1. Registre a anatomia e o movimento em `docs/bichinho-lore/bichinhos/`. Faça a prancha com as três silhuetas, as afinidades válidas e os encaixes de equipamentos. Confira os contornos sem efeitos na escala de uso e peça aprovação.
2. Desenhe a anatomia de cada idade em transparência. Para o Taku, mantenha a crista desigual, a massa redonda e o vão sob os punhos do adulto. Alinhe a sola em repouso à origem comum. Reserve o espaço para a extensão do golpe. Separe equipamento, afinidades, carta, partículas e chão.
3. Empacote os quadros de cada ação num PNG RGBA com quatro colunas. Use `frameSize` para o corpo e `frameWidth` e `frameHeight` quando uma camada precisa de outra área. Um encaixe usa coordenadas inteiras no quadro nativo. Texturas pequenas de uma peça rígida podem ser reutilizadas em todos os quadros.
4. Declare a espécie em `cardline/web/pets/`. Cada forma tem um `manifest.json`. A ficha do servidor indica em `sprite.modular.model` a pasta relativa à raiz dos modelos. A Bolota usa `taku/child`, `taku/young` e `taku`. Os dados de combate continuam nas unidades do jogo. A origem dos pés ocupa o mesmo ponto do mapa em todas as formas.
5. Anexe a aparência à ficha pela identidade do corpo e da natureza em `petcuia.sprite`. Preserve consumidores das grades indexadas enquanto as superfícies migram. Os chapéus e os despertares de Raio acompanham o Taku nos mesmos atlas de 384 px.

## Linha temporal e encaixes

Em `animations`, cada ação define `frames`, `loop` e o intervalo em milissegundos. O intervalo padrão fica em `frameDurationMs`. `frameData` substitui os encaixes da ação. `overrides` troca a textura ou a máscara de uma peça por seu identificador. `indices` escolhe o quadro das peças que reaproveitam a anatomia de outra ação. As peças rígidas acompanham o encaixe a cada quadro.

As posições em `frames[].anchors` cobrem cabeça, crista, olhos, pescoço, tronco, costas, ombros, punhos, pés, carta e projétil. Uma posição pode ser um par de inteiros ou um objeto com `x`, `y`, `rotation` em graus e `visible`. Para uma mutação que desloca uma peça, registre o novo encaixe em `frameData[i].anchorOverrides[elemento]`. Preserve a linha de chão quando o corpo apenas respira. Espelhe a composição inteira ao virar.

Na defesa e na arena, o cliente consulta os tiros da reprise pelo lutador e pela hora. O quadro de saída da mão é `releaseFrame` na sequência, com o quadro central como padrão. O projétil parte do encaixe correspondente. A esquiva, o dano e o tempo dos tiros continuam vindo da simulação. A cena do rancho e da defesa desenha oito vezes por segundo. A arena usa o relógio da reprise.

## Camadas e materiais

O campo `z` ordena as partes do fundo à frente. Uma camada pode depender de afinidade, slot, grau visual do item, idade veterana, carta lendária, ação ou efeitos ligados. O corpo e o equipamento usam o mesmo índice de tempo.

| Operação | Aplicação |
| --- | --- |
| ADD | Desenha a peça no encaixe e soma o deslocamento local inteiro. O galho, a manopla e a carta têm texturas independentes. |
| REPLACE | Retira os pixels indicados pela máscara alfa e desenha a peça nova na mesma posição. A crista de Sombra do adulto usa essa operação. |
| RECOLOR | Substitui as cores declaradas da região. A pele usa cinco grupos em `skinColors` e pode delimitar a região com `skinMask`. As peças usam `rarityPalettes` para os cinco materiais. |

Nos três manifestos do Taku, `showEquipment: false` oculta todas as peças, inclusive em aparências de reprises antigas. A ficha lista os itens e seus bônus. Os arquivos das armaduras servem à prova de composição.

Separe estruturas dos punhos em lados próximo e distante. Deixe parte da afinidade visível acima do equipamento. Cada slot tem três desenhos por idade. Comum, incomum e raro usam uma peça simples. A épica tem construção intermediária e a lendária ganha a silhueta mais elaborada. O material acompanha a raridade individual da peça vestida. A relíquia pertence à progressão do jogo e não ocupa um sétimo encaixe de vestuário.

## Conferência

Rode `uv run -q pytest -q tests/test_petlayers.py`. Depois execute `uv run python scripts/bichinho_taku_gifs.py /tmp/taku-gifs`. O script lê os PNGs e o manifesto usados pelo navegador e gera quatro composições do golpe, a inspeção dos encaixes e o golpe com VFX.

Confira no navegador o rancho, a defesa, a arena e o retrato da ficha. Use a mesma conta para equipar e tirar a peça. Compare o corpo da Bolota nos mesmos quadros com os slots vazios e ocupados. A imagem deve ser idêntica. Teste uma aparência com tinta e outra com todos os slots ocupados. O desenho usa nearest-neighbor e uma caixa de cena de 24 unidades.

O cliente carrega os atlas da pose e da aparência visíveis. As composições prontas compartilham um cache de até 48 entradas (cerca de 42 MiB para quadros de 480 × 480 com margem). As texturas decodificadas têm orçamento de 80 MiB. Uma varredura a cada 20 segundos descarta entradas sem uso há pelo menos 20 segundos. O retrato requisita as peças quando entra na área visível.

### Medição da primeira entrega

Com o servidor de QA ativo, rode `uv run --with playwright python scripts/bichinho_medicao_web.py /tmp/qa`. O ensaio usa uma janela de 390 × 844 com densidade 2, desenha 12 bichinhos alternando o corpo livre e os três conjuntos completos, 20 inimigos e 40 projéteis de Raio durante 240 quadros e mede o intervalo entre apresentações e o custo da rotina de desenho. Na execução em Chrome no computador, a primeira composição ficou pronta em 222 ms. A média foi de 60 FPS e o percentil 95 de desenho foi 1,2 ms. A página transferiu 629 kB de PNG e o heap JavaScript medido foi 5,1 MiB. Esse contador cobre o JavaScript. As superfícies decodificadas do Canvas e a memória da GPU ficam fora dessa medida. O desempenho de aparelho físico continua por conferir.

### Medição das três espécies adicionais

O Chrome local emulou a tela móvel de 390 × 844 com densidade 2. A cena de ensaio compôs 12 bichinhos com três aparências simultâneas, 20 inimigos e 40 projéteis durante 240 quadros. Nas duas rodadas, a primeira composição ficou pronta entre 216 e 410 ms, com 1,41 MB de PNG transferidos. A média ficou entre 53 e 60 FPS, e o percentil 95 do desenho entre 1,2 e 1,8 ms. O heap JavaScript medido ficou abaixo de 5 MiB. Esse valor exclui as texturas decodificadas e a memória de GPU. A conferência das telas também passou em 320 e 1200 px.

### Troca de pose e troféu da Arena

Durante o carregamento de uma pose, o compositor mantém o último quadro da mesma aparência. Miniaturas, nascimento, minijogos, cenas e reprises usam os atlas para toda espécie que tem modelo modular. A aura do troféu usa o alfa da anatomia do quadro em exibição. A mutação, o espelhamento e a escala entram na máscara. A carta, os projéteis e os efeitos de golpe têm desenho próprio.

O manifesto da Bolota de Maré aumenta a apresentação em 6% no filhote e 12% nas outras idades. O centro e a origem dos pés continuam sendo lidos na caixa da cena. A borda interna da arte de Maré usa dois tons de azul para facilitar a leitura sobre os cenários.

### Medição da Serpente de Sombra

No Chrome local em tela emulada de 390 × 844 e densidade 2, o ensaio desenhou 12 serpentes com três idades e afinidades simultâneas, 20 inimigos e 40 projéteis. Em 240 quadros, a média foi de 57 FPS e o percentil 95 de desenho ficou em 3 ms. A primeira composição levou 271 ms e foram transferidos 233 kB de PNG. O heap JavaScript ficou em 4,8 MiB. A medição de heap cobre apenas o JavaScript. A conferência das telas também passou em 320 e 1200 px.
