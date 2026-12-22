# O mapa das mecânicas do bichinho

O inventário do jogo do bichinho: os sistemas, os recursos (de onde vêm e para onde vão), as famílias em que o jogo já
se repete, a regra de reaproveitar antes de criar e as decisões do dono que não se desfazem. É o documento do agente
`bichinho-design` (`.claude/agents/bichinho-design.md`), e quem propõe uma mecânica nova começa por aqui. **Não é o guia
de quem joga:** esse é o manual do jogador (`cardline/petmanual.py`, Mais → Manual, `GET /api/pet/manual`,
`docs/manual-bichinho.md`). Mecânica que muda para o jogador muda também a seção dela no manual.

Os números mudam toda semana e não ficam aqui: a busca das alavancas
(`uv run python scripts/bichinho_alavancas.py --busca TERMO`) mostra cada constante com o comentário e o arquivo:linha, e
`scripts/economia_bichinho.py` mostra o que cada conta guarda. As decisões, com o porquê e as datas, estão em
`docs/decisoes.md` ("O bichinho" em diante), e as análises maiores em `docs/balanceamento-bichinho.md`,
`docs/bichinho-longo-prazo.md`, `docs/bichinho-endgame.md` e `docs/bichinho-feira-rancho-dex.md`.

## Por que este mapa existe (18/11/2026)

O dono: "sinto que todo problema que temos criamos algo 100% novo em vez de reaproveitar melhor as mecânicas que temos".
Os números de 18/11/2026 confirmam:
- em nove dias (10 a 18/11), foram 73 commits no jogo e 15 módulos `pet*.py`, com 8.782 linhas;
- o jogo tem 474 constantes de ajuste e 277 funções públicas;
- tem oito recursos guardados (moedas, pó, pedra, cristal, néctar, fragmentos, cápsulas e essência; a essência saiu em
  19/11 com a temporada), fora a energia, a
  experiência e as comidas;
- tem três sistemas de chefão (eram quatro: o covil e o de evento viraram uma luta só em 23/11), cinco sorteios e sete jeitos de melhorar um item (seção 4).

Cada peça resolveu um pedido de verdade, e várias já reaproveitam bem (a arena usa o campo e o kit da defesa). O
problema é a soma: cada mecânica nova é mais uma coisa para a pessoa aprender, mais um número para equilibrar e mais um
lugar para o próximo problema aparecer.

## 1. Os pilares

- **O pedido do dono** (10/11/2026): "um Tamagotchi multiplayer estilo 8bit, com uma pegada Monster Rancher e
  interações com as pipeline colocando um pouco de rede neural".
- **Os três pilares que ele repete:**
  - o **gacha** (nascer das pipelines, a raridade, o brilhante);
  - o **idle** (o tempo trabalha por você: a defesa, as expedições, o rancho);
  - a **personalidade** (a rede de neurônios decide, mais forte no jovem e no adulto).
- **O social é leve:** os amigos ajudam na defesa, mandam presentes, lutam na arena e fazem laços. Quem é desafiado nunca
  perde nada.
- **A regra do nascimento** (o dono, 21/12/2026; o gacha e a personalidade juntos): "ao nascer [...] ele pode ser de N
  raridades e de N personalidades com N características que tendenciam você usar ele melhor em algum contexto, arena,
  chefes, defesa, rancho, expedição"; "nada impede você de usar em outro lugar, só não vai tirar o melhor proveito dele";
  "todos tem trade off e alguns são completamente ruins mesmo, só servem pra coleção, então tirar um épico ruim é
  possível". Depois do nascimento, o dia a dia molda (a comida, o carinho, o treino, a bronca) e os Momentos mudam para
  sempre, e nem todo bichinho vive todos. A meta: "mesmo que venha o mesmo épico pra duas pessoas com o mesmo sorteio
  inicial, eles ainda vão ser diferentes". A personalidade age sozinha e se vê (luta sozinha, se nega, volta antes).
- **O jeito em cada lugar, por uma tabela só** (21/12/2026): cada lugar diz o que o jeito muda nele pela tabela do
  `petlean` (`DEFENSE`, `BOSS`, `TRIP`, `LOOT`, o rancho); o jeito muda a decisão, nunca o dano; cada inclinação custa em
  outro lugar, e nenhuma vence em todos ("sempre tentando ter trocas pra não ter uma soberana em tudo"). As próximas
  colunas estão em `docs/bichinho-ficha.md`, seção 8.1.
- Toda proposta diz a qual pilar ela serve. Se não serve a nenhum, é candidata a não existir.

Na Praça, as pausas entre levas permitem cuidados espontâneos. Os hábitos e as necessidades pesam na escolha.
O chafariz recupera energia, a laranja alimenta e explorar a fruta também traz alegria. Na partilha, quem oferece
ganha alegria e quem come ganha comida. Seguir a borboleta ou acompanhar uma folha traz alegria. A defesa sorteia a
oportunidade (~1 em cada 3 rodadas), confere os participantes na conclusão e registra cada ação no diário. Não há
limite por dia (04/12/2026): o ganho é que é pequeno (0,05 a 0,25 por ação) e os pesos têm a mesma base, com o hábito e
a necessidade somando até +50%. Assim, com a Praça aberta 24 h, a energia fica em ~20% da recuperação natural, e a
saciedade e a alegria só caem mais devagar. A cena sai mesmo com a barra cheia, sem ganho. O troféu da Arena no time
encurta o intervalo e impede essas ações. A régua por ação e os pesos ficam em `petintent.py`.

### A árvore de Suporte (13/12/2026)

Oito talentos usam os pontos e os graus da ficha. Golpe de Socorro e Bolha de Guarda substituem ações ofensivas até
quando o suporte está sozinho. Ombro Amigo e Reserva de Vida custam vida própria. Partilha de Fôlego e Abrir a Guarda
cedem garra e dano ao companheiro. Limpar a Ferida troca um golpe por uma limpeza, e Passo de Resgate leva o suporte
até um aliado ferido. Os nós intermediários investem em alcance ou força da ajuda.

Há seis opções únicas de Suporte nos marcos existentes. Último de Pé e Chamado de Volta disputam o último marco.
Manto Elemental e Revezamento são versões de grau V. A imunidade dura dois segundos e cada alvo só a recebe de novo
para o mesmo elemento após doze segundos. Chamado corta 30% da espera restante uma vez por queda, onde há retorno.
No Forte, o cristal não recebe ajuda. Abrir a Guarda e Partilha de Fôlego servem aos companheiros que o defendem.

Até 21/12/2026, o crédito nos chefões redistribuía até 20% da participação existente conforme a ajuda efetiva. Desde então, é a fatia
"ajudou" da participação (`petlive.participation`): 20% fixos repartidos pela ajuda de cada um, ao lado dos 30% do que cada um
segurou (o tanque) e dos 50% do dano, com o teto da parte média da sala (a Reunião dos Filhos, abaixo). As regras partilhadas
ficam em `petsupport.py`. Os testes comparam a mesma leva e o mesmo chefe com e sem apoio.

## 2. O ciclo central

1. **Nascer:** a pipeline vira um ovo. O cardline escolhe as cartas, e o servidor sorteia a raridade e o brilho.
2. **Cuidar:** as barras (comida, alegria, energia e saúde) pedem comida, carinho, brincadeira e sono. Cada cuidado molda
   a rede.
3. **Treinar:** gasta energia. A rede decide se ele obedece, o mini jogo dá a nota, e a nota dá forças, prática e
   experiência. Os atributos base continuam crescendo ao passar de 999.
4. **Crescer:** a experiência dá os níveis; os níveis dão as fases (jovem 25, adulto 100, veterano 200, desde 07/12/2026; o rendimento do treino segue o nível, não a fase), as formas, até 80 pontos na árvore. Os caminhos completos liberam as escolhas
   únicas a cada dez.
5. **Defender:** o idle. A defesa dos lugares rende experiência, moedas, itens do conjunto do lugar, pó, pedra e néctar.
6. **Equipar:** o item multiplica o golpe e amplia as forças treinadas. A forja, o elevar, o cubo e o resto empurram o
   muro.
7. **Ir embora:** de velhice (de 45 a 80 dias), de doença ou pela despedida (o botão Despedir, no ativo e em quem está na
   reserva, desde 23/11, a sugestão #10). A herança (o cristal, a linhagem, a volta rápida e a fusão) ajuda o próximo
   bichinho; quem sai da reserva deixa só cristais, pelo que viveu e pelos marcos da vida, que o morador também alcança subindo no rancho (`petlegacy.leaves`). A tela de tudo isso é o painel
   Bichinhos do Rancho (o ativo, quem trabalha, quem descansa, o derivar, o salão e a fusão; `petBichosHtml`).
   **A troca do ativo** (07/12/2026, a sugestão #44): Trocar põe um da reserva ou do rancho como o ativo, e o ativo fica no
   lugar dele (a reserva, a vaga do rancho ou o posto da Arena; `pet.swap`). A primeira troca de cada bichinho no dia é
   grátis; depois, `SWAP_BASE` (2.500 moedas) dobrando, um ralo de moedas (`pet_flow`, origem `troca`). As cotas do dia
   (`DAY_QUOTAS` e os objetivos) andam com o ativo (`pet.carry_quotas`). A ficha de quem não é o ativo se lê sem trocar
   (`pet.glance`, `mine: true`).

**Os arcos de tempo** que dão ritmo ao ciclo:
- **De 3 em 3 horas:** o clima de cada lugar.
- **De 6 em 6 horas:** o chefão de evento.
- **Toda terça, das 16h às 21h** (até 08/12/2026, das 19h às 24h; a mudança é de 11/12/2026, o dono): a Reunião dos Filhos, e, só com a oferenda das doze relíquias (12/12/2026, o dono), a Rainha das Doze `PREP` (15 min) depois da queda do último filho, por 3 h (a fase 2). A janela da agenda vai das 16h até o fim mais tarde da Rainha (00h15): os eventos comuns das 16h e das 22h da terça saem (`replaces` com `next_start(full=True)`). No lugar do evento comum daquela hora (desde 02/12/2026), ou no escolhido para ela (`petreunion.HOSTS`: a avulsa de 04/12, às 21h30, e a de 08/12, as duas na Praça). A avulsa (`EXTRA`) pode começar no meio da hora (`begin` acha o começo dela pela hora guardada no banco).
- **Todo dia:** os limites (lutas, os fragmentos dos três primeiros chamados do covil, o guaraná do boticário, os presentes).
- **Todo dia:** a liga (diária e sem divisões desde 23/11, a sugestão #11).
- **Toda semana:** a mecânica dos chefões (a do covil vale também no de evento) e a pedra do ferreiro.
- **A vida dele (45 a 80 dias):** o arco longo. A temporada de 4 semanas saiu em 19/11/2026 sem nunca ter começado: a
  vida já é a temporada, e o próximo bichinho é o recomeço.
- **A vida dele:** a fase de cada um.

## 3. Os sistemas

| Sistema | O que a pessoa faz | Gasta | Rende | Mora em |
|---|---|---|---|---|
| Nascer (o gacha das pipelines) | escolhe a pipeline | a pipeline (cada uma uma vez) | o bichinho, com raridade e brilho; a reserva de 12; o bolso (moedas e comidas) é da conta e anda com o ativo (`pet.purse_stow`, `pet.purse_take`) | `pet.derive`, `pet.choose` |
| Cuidar | come, carinho, brinca, bronca, dorme | comida | as barras, o gosto, a rede (`mold`), a afinidade | `pet.act` |
| Treinar | o mini jogo no campo | energia | forças, prática, experiência | `pet.train`, `pet.GAMES` |
| O Elixir do molde (desde 14/12/2026, o dono) | na ficha, em Treino, diz a parte de cada força e bebe | o elixir (400 mil moedas, um por semana por conta, em qualquer nível do boticário) | o investido muda de lugar: cada ponto vira treino pela taxa da força de onde sai (o talento vezes o que a natureza puxa ou segura) e entra pela de destino; o nascer e os níveis ficam. O elemento é o da natureza, para o Elixir do avesso não virar ganho | `pet.remold`, `pet.remold_rates`, `pet.stat_origin` |
| A reação às pipelines | termina uma pipeline | — | comida, moedas, afinidade, guaraná; com carta rara, açaí, iguaria e néctar | `pet.absorb`, `pet.react` |
| Crescer | — | experiência | as forças, a fase, a forma, a árvore de talentos, as escolhas únicas, o caminho; refazer a árvore e as escolhas únicas pede o Elixir do esquecimento (desde 14/12/2026: 400 mil moedas, um por semana por conta; os grátis saíram, e cada conta que guardava algum ganhou um elixir) | `pet`, `pettalents`, `petpower.TALENTS`, `pet._respec` |
| O elemento | bebe o Elixir do avesso (desde 24/11, a sugestão #20): o par se inverte, e outro gole volta | afinidade; o elixir (20 mil moedas, um por semana por conta, no boticário 6) | o segundo elemento, a roda (forte e fraco), o tempero do arcano (50% na defesa, 25% na arena, com o peso de cada elemento); com o elixir, a afinidade lidera e a natureza vai para segundo (o golpe, a roda, o poder, o lugar, o tempo e o treino), e a cor, a espécie, as formas e o ofício no rancho ficam com a natureza | `pet.ELEMENTS`, `pet.WHEEL`, `pet.lead`, `petpower`, `petarena.SPICE`, `petshop.elixir` |
| A defesa dos lugares | deixa ele num lugar. **Ao vivo desde 09/12/2026** (`petlive.waves`, `docs/bichinho-defesa-sala.md`): uma sala por lugar, igual para todos, com todo bichinho acordado lá, de todas as contas; ela luta no nível mais alto entre as contas dela que não estão no muro, e vencendo, toda conta até esse nível sobe um (o prêmio do nível dela) e quem está acima segura: carregar o amigo é o jeito do jogo. Todo lugar é caça (`SURVIVAL`), menos o Forte. No Forte, **arruma o próprio time** (vale a arrumação da conta que dá o nível da sala) (desde 02/12, o dono: "seleciona o personagem e seleciona o local, ou quando não tem nenhum selecionando é o próprio que vai"): escolhe o posto do seu e o de cada ajudante, e quem estava lá troca; a arrumação é da conta, por lugar, e quem sai do time libera o posto (sem arrumação, o time de sempre; a sobrevivência, o chefão de evento e a Reunião não têm posto). Desde 03/12, o monstrinho só apanha depois de entrar na cena (`ENTER`) e entra com o fôlego: uma vida a mais de 2× o golpe do time em 3 s, que some sozinha, andando a 30% enquanto dura (`ENTRY_*`; não no chefão nem no covil) | tempo | experiência, moedas (até o nível 300), itens do conjunto (cada lugar com elemento é a fonte de um tipo: 79%), pedra, néctar, fragmentos | `petdefense`, `petgear.favored`, `petdefense.set_post` (`POST /api/pet/defense/post`) |
| O muro | fica no recorde | tempo | o saque de segurar | `petdefense` |
| A troca de alvo (#54) | na Defesa, o humor da rede define quanto insiste num protegido: curioso e alerta 1, foco e frustrado 3, demais 2 bloqueios | — | troca só se outro alvo já está ao alcance; o combo e o poder que pega outros na área podem usar o alvo original | `petdefense.simulate`, `pet.mind` |
| Os tipos de mapa | — | — | o caminho, o Forte (quatro lados) e a sobrevivência (Bosque e Abismo). Na sobrevivência, os bichinhos se dividem entre alvos próximos, chegam pelo próprio ângulo e reaproveitam o ritmo da personalidade. Quem provoca encurta o passo até a frente da leva. Todos perseguem até a distância de mordida, mesmo quando já conseguem atacar de longe | `petdefense.map_type`, `petdefense.simulate`, `pet.rhythm` |
| O chefão da defesa | passa o nível de dez em dez | — | item, pedra (5%), néctar (de cem em cem) | `petdefense` |
| O chefão de evento | **sem limite de bichinhos** (desde 02/12, o dono: "não tem limite de bicho que podem bater [...] o que não pode acontecer é ficar bichinho lá só andando"): todo bichinho acordado no lugar entra no time de quem olha (sem o corte de `HELPERS` e dos quatro postos; `siege_post` põe oito por fileira), e a parte de cada um vale (`CROWD_REF` / N) ** `CROWD_EXP` (0,59; N os bichinhos acordados no lugar, `crowd`): com 4 nada muda, e o time anda em N^0,41; o lugar sai de um ciclo de 12 (o vale e a fronteira, cada um uma vez a cada três dias, nunca nos três trechos seguintes; desde 02/12, `petdefense.event_place`), e na visita dele a fronteira abre a quem não tem o nível, que volta sozinho quando ele cai ou vai embora (`pet.visit_home`); a cada aparição, dois modificadores, 195,8 de vida, equipamento no nível 30 e 360 pontos de atributos proporcionais ao treino. Cada conta tira da vida sua contribuição, incluindo sua fatia dos combos. Quem joga vai ao lugar e faz combos (ou **toca o Berrante de laço** e chama os bichinhos dos amigos de laço, que ficam até ele cair ou ir embora: `petcall`); de 30 em 30 s o chefão faz o momento dele, e a resposta certa (o tanque, o elemento, o grupo, o golpe ou o arcano) passa, com a janela de castigo depois (desde 23/11); **e tira vida** (desde 30/11, o poder da Rainha levado a todos: seis batem num só, quem provoca puxa, e seis soltam a onda em todos; quem cai fica 10 s fora e volta com a vida cheia; o Golpe firme quebra a concentração e o poder sai com 10%; `petdefense.boss_strike`, `docs/bichinho-chefoes-golpe.md`); a miniatura dele aparece no mapa | — | pedra, cápsula, visual, fragmentos | `petdefense.boss_at`, `petdefense.present` (o de evento ou o chamado no covil: a mesma luta), `petdefense.MOMENTS`, `petdefense.on_map` |
| A Reunião dos Filhos (desde 02/12, o pedido do dono) | toda terça, das 16h às 21h desde 11/12/2026 (era das 19h às 24h; `petreunion.DAY`, `HOUR`, `STAY`, `HOUR_BEFORE` e `SINCE` para as terças de antes). **Em duas fases** (11/12/2026, o dono; o degrau 2, ligar a Reunião à Rainha que já existe): **só com a oferenda** (12/12/2026, o dono: "ela vem só com oferenda, se não perde o especial dela"; o degrau 3, recontextualizar o preço da chamada avulsa como a oferenda da Reunião, `petreunion.offer`, `POST /api/pet/reuniao/oferenda`): a conta com as doze relíquias de chefão na 5ª estrela as oferece do selo no mapa até a queda do último filho, uma por Reunião (a primeira vale, `pet_mats` `oferenda:<rslot>` com a hora; o aviso vai a todos); as doze só vão se ela cair (`spend`, na queda: `oferenda:<rslot>:gasta`), e quem ofereceu leva o prêmio de quem chamava (`petlair.settle_queen`) além do da fase 2; sem oferenda, a terça é a Reunião de sempre e o ovo não esquenta; se faltar uma das doze na descida, ela não desce, e na queda, nada é gasto e o prêmio de quem ofereceu não sai. Se os três caem dentro da janela, a Rainha das Doze desce no mesmo lugar `PREP` (15 min) depois, por `QUEEN_STAY` (3 h), a mesma luta dela (`petreunion.descend`, a linha do grau 0 sem dono em `pet_bosses`, `slot` `QUEEN_BASE` + a hora), com as cabeças nos três filhos da noite na ordem da queda (`pet_bosses.heads`) e cada cabeça sem fúria; o aviso da preparação vai a todas as contas com bichinho vivo; com filho de pé às 21h, ela não desce. A fase 1 é a de sempre: no lugar e no horário do evento comum que ela tira: três chefões **ao mesmo tempo**, um de cada papel (`ROLE_OF` pela lore), cada um com 100 pontos de vida (`HP`). Cada conta escolhe o foco (Escudo, Curandeiro, Golpe ou o Automático, em que a personalidade decide). **A luta solta** (desde 03/12, a escolha do dono: "solta os chefes estilo arena também e solta os bichos estilo arena"; "vamos nivelar e executar"; `petreunion.fight`): cada rodada é um trecho da luta no campo em pé da Praça, os irmãos contra a sala (o time do evento; desde 08/12/2026, os bichinhos de verdade na escala da Arena, `brawler(level=False)`, com o dano de cada um pela conta côncava do evento, `tame`), todos sempre atacando, a personalidade decidindo a distância e o de longe errando mais. O kit do papel (`KITS`): o **Escudo** aguenta (1,8 de vida), chama quem está no Automático a cada 12 s e blinda os irmãos perto dele; o **Curandeiro** fica na ponta do alcance dele e fecha um quarto das feridas dos irmãos a cada 5 s, à vista (nele mesmo, a metade); o **Golpe** é o porradeiro (0,6 de vida) e vai em quem mais ameaça, com a arrancada. **A defesa de cada chefão** (desde 07/12, o dono: "tem chefes que são anti golpe, tem chefes que são tank e tem chefes glass canon"; `DEFENSE`, a mesma regra da arena, no lugar do quanto cada papel sentia): a defesa (`petarena.through`, segura mais o golpe pequeno) e a guarda (a Casca, segura o golpe e só 55% dela do poder). Os três Escudos são tanques (defesa alta e guarda), o Kraken, a Gosmatriz e a Sombra são anti-golpe (guarda alta: o arcano é a resposta), o Dragão, a Ave-trovão, o Grifo e o Devorador são glass cannon (nada: o golpe é a resposta) e o Sapo-rei e o Ent são equilibrados (`defense_kind`, no manual). O golpe de cada filho pela lore (`SKILLS`, do `skill` do chefão): o pisão, o sopro, a tinta, as raízes, a arrancada, o escuro (só o poder e o combo acertam, e ele come quem cai perto) e a ninhada (as crias da Gosmatriz, do lado dos irmãos; desde 04/12, o dono: "as crias podem ter mais vidas", a vida de cada uma é 2,5 s do dano por segundo da sala inteira, `BROOD`, e ela vive uns 4 s em vez de 0,4). O combo dos irmãos vizinhos avisa 2 s antes e cai no bolo mais cheio, mais forte com cada porradeiro de pé; a fúria cresce a cada queda. O golpe dos irmãos se mede pela vida do bichinho do meio da sala. Cada conta leva o dano do próprio bichinho em cada irmão, menos a cura, como pontos (`HP_UNIT`, com a regra da multidão). **A parte é a participação** (desde 21/12/2026, o dono: "podemos fazer por participação, precisa colocar em algo pro suporte também"; o degrau 4, estender o crédito do suporte de 13/12/2026 ao tanque, `docs/bichinho-reuniao-participacao.md`): os pontos de cada irmão se repartem em três fatias, `1 − PART_HELD − PART_AID` (50%) pelo dano, `PART_HELD` (30%) pelo que cada um **segurou** (o golpe do irmão que veio no bichinho enquanto ele era o alvo do irmão, do tamanho que veio e até a vida dele: `held`, só a conta, sem mudar a luta) e `PART_AID` (20%) pelo que **ajudou** (o crédito do suporte), cada fatia pela parte de cada um nela; a fatia sem ninguém volta para o dano, e segurar mais ajudar vale no máximo a parte média da sala (1 ÷ as contas: quem só aguenta não leva mais que a média de quem bate) (`petlive.participation`). A soma não muda: a vida dos irmãos e o total pago são os mesmos. A mesma regra no chefão de evento, no covil e na Rainha (`petlive.free_points`). A página mostra a parte de cada um e o porquê (`contributions`: `share` e `parts`, a barra de três cores na Contribuição do grupo) e o relato diz "quem mais participou". O selo com a contagem no mapa 48 h antes e o aviso 1 h antes (na varredura). A fronteira abre como na visita do evento. **O rumo** (04/12, o dono): "grande chance de esse modelo estilo arena ser nosso modelo final pra todos chefe, tanto covil quanto de evento"; a decisão sai depois da Reunião de 08/12, e o desenho de cada golpe já se faz para servir ao covil e à Reunião | — | **tudo num baú só, o da Reunião** (desde 03/12, o dono; `petchest.reunion`, o `kind` `reuniao`, com desenho próprio), quando ela acaba (logo depois da última queda ou do fim; eram 20 min até 08/12/2026, veja as voltas). Dentro, cada irmão que caiu: o prêmio do chefão de evento (a experiência, o bolo, a cápsula, a pedra, os fragmentos dele) com as moedas da Reunião no lugar das do evento (1.000 + 2.000 × a parte), 60 + 60 × a parte de pó e um item da tabela do chefão (`petgear.make` com a sorte e a garantia do épico). **Desde 09/12/2026** (a decisão do dono, `docs/bichinho-premios-chefoes.md`): o pó de cada irmão segue o grau do recorde da conta (`petlair.po(petlair.tier_at(recorde)) × (PO_K + a parte)`, no mínimo o de antes), cada irmão deixa a comida rara do elemento dele (a de um chamado do covil no mesmo grau, `petlair.rare_food`) e quem esteve em alguma queda leva um remédio comum (`MEDS`, a trava da energia auditada). **O ovo pela presença** (desde 03/12, o dono: "33,333% [...] nos 3 vai ser 100%"): cada queda em que a conta estava lutando (`pet_reunion.seen`, os trechos das rodadas dela) vale 1/3 de chance (`EGG_STEP`) do ovo raro ou melhor (`pet.odds(30)` do raro para cima: 81/16/3%) com 1 cristal; e **um lendário garantido por Reunião**, sorteado entre quem estava em alguma queda, com o peso das quedas que viu (`legend_to`), que entra no baú de itens mesmo cheio (`petgear.add(force=True)`). Tudo com a origem `reuniao` no fluxo. **A fase 2 paga à parte, só se a Rainha cair** (`petreunion.settle_queen`, a origem `reuniao:rainha`, na arca dela, `petchest.boss` com `reunion_queen`, as cabeças e a parte de cada um): pela participação, o pó e as moedas de um irmão e `petlair.QUEEN_HELP` × a parte em fragmentos dela; pela presença na queda, 1 cristal e "a Rainha choca o ovo da noite" (o ovo da Reunião da conta, que fica **esquentando** na chocadeira, `pet_eggs.warm`, até ela cair ou ir embora, passa para a mesma tabela só do épico para cima, `egg_odds(QUEEN_EGG_FROM)`: o lendário de 3,4% para 17,4%, o mesmo ovo); e um ovo lendário sorteado entre quem estava (`queen_egg_to`, `pet_reunion.queen_egg`). Medido em `scripts/bichinho_rainha_reuniao.py`: +2.127 de pó por semana (1,2%), +7 cristais (+13%), +9.000 moedas e um ovo a mais | `petreunion`, `petdefense.advance`, `petchest.reunion`, `scripts/bichinho_reuniao_livre.py` (a régua da luta solta); a luta antiga (`petdefense.simulate` com `extra`), só nas réguas `bichinho_reuniao.py` e `bichinho_reuniao_luta.py` |
| O covil (graus sem fim, desde 23/11) | chama o chefão do lugar num grau: ele chega no campo como o de evento e fica uma hora, e quem está no lugar bate junto (a vida é fixa pelo grau: 18 rodadas de quem segura o muro no nível dele; o I no 600, de 10 em 10 desde 08/12/2026, uns 2 vezes a vida por grau; era de 50 em 50, 37 vezes; o prêmio e a comida seguem o grau de antes no mesmo nível, `petlair.worth`, e o grau vencido pela primeira vez paga `NEW_PART` = 1/5 do prêmio grande, as quantidades e as chances); o salto (08/12/2026, a ideia do dono): até `JUMP` = 10 graus acima do melhor num chamado, comendo a comida de cada grau do caminho e pagando o prêmio de cada um. Desde 07/12, a luta é a solta do chefão de evento; desde 14/12 (o pacote 3 do motor único), cada bichinho entra de verdade, na escala do muro (o perfil "covil" do lutador: a regra dos chefões com o item inteiro), e o chefão cresce com o grau (`petreunion.lair_ref`: a carapaça, o golpe e a vida vezes `LAIR_SCALE` × a vida do monstrinho do nível, `LAIR_MID`, `LAIR_DPS`), como o Mythic+; a vida cai a soma das partes, uma vez | comida, desde 30/11 (sem energia e sem limite por dia): 8 da comum do lugar e a rara do elemento do chefão, `1 + ⌊2·log₂ grau⌋` (1 no I, 7 no X, 12 no L; a Gosmatriz come biscoito e qualquer rara), `petlair.cost` | quem chamou: equipamento a 90% do nível de defesa do grau, em qualquer lugar e até o teto do bichinho (13/12/2026), pó, pedra, relíquia, ovo do elemento do chefão (3%, a raridade pela tabela do gacha com o grau, desde 30/11) e fragmentos. O prêmio grande da semana só na beira (o melhor, o seguinte e os `WINDOW` = 2 abaixo); a repetida do melhor dá item, pó e moedas, sem pedra, relíquia, ovo e experiência; a experiência (desde 09/12/2026, a decisão do dono, `docs/bichinho-xp-covil.md`) sai só no grau vencido pela primeira vez e para de crescer no X (`XP_GRADE` × `min(worth, TIERS)` × a parte: no máximo 40 por grau; era sem teto e era 78% a 92% da experiência de quem chama); os fragmentos (de quem chamou e de quem ajudou) sempre no grau novo da semana e, nos graus já vencidos, só nos 3 primeiros chamados do dia de cada chefão, como antes (`petlair.fresh`, `petlair.carries_frags`: a comida não adianta a Rainha) (os fragmentos crescem sem teto, desde 02/12: 2 por grau no prêmio grande e 1 nas repetidas, `petlair.prize`; o pó, 20 por grau até o X, depois segue o peso do elevar: 476 no L, 821 no C, `petlair.po`, desde 30/11); quem ajudou: fragmentos pela parte do dano (a estrela da relíquia, o ralo deles: 300 por estrela que ela tem, 3.000 de 1 a 5, desde 23/11); e, desde 09/12/2026, o pó do grau vezes 0,1 + 0,4 × a parte (`petlair.help_po`, `HELP_PO`), no mesmo portão dos fragmentos (o piso paga estar lá: sem a relíquia, os fragmentos não serviam) | `petlair`, `petdefense.called_at` |
| O chefão de evento (o prêmio desde 21/12/2026, o PR #20: as moedas pagam a defesa que ficou parada, o recorde da conta no lugar × o tempo da chegada à queda, metade fixa e metade pela parte justa do dano, a parte × quem bateu, `petdefense.event_prize`; a sala nunca leva mais que as defesas paradas, 602 moedas por prêmio contra 727 da defesa, medido) | **sem limite de bichinhos** (desde 02/12, o dono: "não tem limite de bicho que podem bater [...] o que não pode acontecer é ficar bichinho lá só andando"): todo bichinho acordado no lugar entra no time de quem olha (sem o corte de `HELPERS` e dos quatro postos; `siege_post` põe oito por fileira), e a parte de cada um vale (`CROWD_REF` / N) ** `CROWD_EXP` (0,59; N os bichinhos acordados no lugar, `crowd`): com 4 nada muda, e o time anda em N^0,41; o lugar sai de um ciclo de 12 (o vale e a fronteira, cada um uma vez a cada três dias, nunca nos três trechos seguintes; desde 02/12, `petdefense.event_place`), e na visita dele a fronteira abre a quem não tem o nível, que volta sozinho quando ele cai ou vai embora (`pet.visit_home`); a cada aparição, dois modificadores, 195,8 de vida, equipamento no nível 30 e 360 pontos de atributos proporcionais ao treino. Cada conta tira da vida sua contribuição, incluindo sua fatia dos combos. Quem joga vai ao lugar e faz combos (ou **toca o Berrante de laço** e chama os bichinhos dos amigos de laço, que ficam até ele cair ou ir embora: `petcall`); de 30 em 30 s o chefão faz o momento dele, e a resposta certa (o tanque, o elemento, o grupo, o golpe ou o arcano) passa, com a janela de castigo depois (desde 23/11); **e tira vida** (desde 30/11, o poder da Rainha levado a todos: seis batem num só, quem provoca puxa, e seis soltam a onda em todos; quem cai fica 10 s fora e volta com a vida cheia; o Golpe firme quebra a concentração e o poder sai com 10%; `petdefense.boss_strike`, `docs/bichinho-chefoes-golpe.md`); a miniatura dele aparece no mapa | — | pedra, cápsula, visual, fragmentos | `petdefense.boss_at`, `petdefense.present` (o de evento ou o chamado no covil: a mesma luta), `petdefense.MOMENTS`, `petdefense.on_map` |
| A Reunião dos Filhos (desde 02/12, o pedido do dono) | toda terça, das 16h às 21h desde 11/12/2026 (era das 19h às 24h; `petreunion.DAY`, `HOUR`, `STAY`, `HOUR_BEFORE` e `SINCE` para as terças de antes). **Em duas fases** (11/12/2026, o dono; o degrau 2, ligar a Reunião à Rainha que já existe): **só com a oferenda** (12/12/2026, o dono: "ela vem só com oferenda, se não perde o especial dela"; o degrau 3, recontextualizar o preço da chamada avulsa como a oferenda da Reunião, `petreunion.offer`, `POST /api/pet/reuniao/oferenda`): a conta com as doze relíquias de chefão na 5ª estrela as oferece do selo no mapa até a queda do último filho, uma por Reunião (a primeira vale, `pet_mats` `oferenda:<rslot>` com a hora; o aviso vai a todos); as doze só vão se ela cair (`spend`, na queda: `oferenda:<rslot>:gasta`), e quem ofereceu leva o prêmio de quem chamava (`petlair.settle_queen`) além do da fase 2; sem oferenda, a terça é a Reunião de sempre e o ovo não esquenta; se faltar uma das doze na descida, ela não desce, e na queda, nada é gasto e o prêmio de quem ofereceu não sai. Se os três caem dentro da janela, a Rainha das Doze desce no mesmo lugar `PREP` (15 min) depois, por `QUEEN_STAY` (3 h), a mesma luta dela (`petreunion.descend`, a linha do grau 0 sem dono em `pet_bosses`, `slot` `QUEEN_BASE` + a hora), com as cabeças nos três filhos da noite na ordem da queda (`pet_bosses.heads`) e cada cabeça sem fúria; o aviso da preparação vai a todas as contas com bichinho vivo; com filho de pé às 21h, ela não desce. A fase 1 é a de sempre: no lugar e no horário do evento comum que ela tira: três chefões **ao mesmo tempo**, um de cada papel (`ROLE_OF` pela lore), cada um com 100 pontos de vida (`HP`). Cada conta escolhe o foco (Escudo, Curandeiro, Golpe ou o Automático, em que a personalidade decide). **A luta solta** (desde 03/12, a escolha do dono: "solta os chefes estilo arena também e solta os bichos estilo arena"; "vamos nivelar e executar"; `petreunion.fight`): cada rodada é um trecho da luta no campo em pé da Praça, os irmãos contra a sala (o time do evento; desde 08/12/2026, os bichinhos de verdade na escala da Arena, `brawler(level=False)`, com o dano de cada um pela conta côncava do evento, `tame`), todos sempre atacando, a personalidade decidindo a distância e o de longe errando mais. O kit do papel (`KITS`): o **Escudo** aguenta (1,8 de vida), chama quem está no Automático a cada 12 s e blinda os irmãos perto dele; o **Curandeiro** fica na ponta do alcance dele e fecha um quarto das feridas dos irmãos a cada 5 s, à vista (nele mesmo, a metade); o **Golpe** é o porradeiro (0,6 de vida) e vai em quem mais ameaça, com a arrancada. **A defesa de cada chefão** (desde 07/12, o dono: "tem chefes que são anti golpe, tem chefes que são tank e tem chefes glass canon"; `DEFENSE`, a mesma regra da arena, no lugar do quanto cada papel sentia): a defesa (`petarena.through`, segura mais o golpe pequeno) e a guarda (a Casca, segura o golpe e só 55% dela do poder). Os três Escudos são tanques (defesa alta e guarda), o Kraken, a Gosmatriz e a Sombra são anti-golpe (guarda alta: o arcano é a resposta), o Dragão, a Ave-trovão, o Grifo e o Devorador são glass cannon (nada: o golpe é a resposta) e o Sapo-rei e o Ent são equilibrados (`defense_kind`, no manual). O golpe de cada filho pela lore (`SKILLS`, do `skill` do chefão): o pisão, o sopro, a tinta, as raízes, a arrancada, o escuro (só o poder e o combo acertam, e ele come quem cai perto) e a ninhada (as crias da Gosmatriz, do lado dos irmãos; desde 04/12, o dono: "as crias podem ter mais vidas", a vida de cada uma é 2,5 s do dano por segundo da sala inteira, `BROOD`, e ela vive uns 4 s em vez de 0,4). O combo dos irmãos vizinhos avisa 2 s antes e cai no bolo mais cheio, mais forte com cada porradeiro de pé; a fúria cresce a cada queda. O golpe dos irmãos se mede pela vida do bichinho do meio da sala. Cada conta leva o dano do próprio bichinho em cada irmão, menos a cura, como pontos (`HP_UNIT`, com a regra da multidão). O selo com a contagem no mapa 48 h antes e o aviso 1 h antes (na varredura). A fronteira abre como na visita do evento. **A escalação** (desde 21/12/2026): na preparação, ao lado da oferenda e do foco, a conta escala o ativo, e na hora ele vai sozinho para o lugar dela (`petreunion.lineup`, `drive`, `pet.go_alone`; veja a ida sozinha). **O rumo** (04/12, o dono): "grande chance de esse modelo estilo arena ser nosso modelo final pra todos chefe, tanto covil quanto de evento"; a decisão sai depois da Reunião de 08/12, e o desenho de cada golpe já se faz para servir ao covil e à Reunião | — | **tudo num baú só, o da Reunião** (desde 03/12, o dono; `petchest.reunion`, o `kind` `reuniao`, com desenho próprio), quando ela acaba (logo depois da última queda ou do fim; eram 20 min até 08/12/2026, veja as voltas). Dentro, cada irmão que caiu: o prêmio do chefão de evento (a experiência, o bolo, a cápsula, a pedra, os fragmentos dele) com as moedas da Reunião no lugar das do evento (1.000 + 2.000 × a parte), 60 + 60 × a parte de pó e um item da tabela do chefão (`petgear.make` com a sorte e a garantia do épico). **Desde 09/12/2026** (a decisão do dono, `docs/bichinho-premios-chefoes.md`): o pó de cada irmão segue o grau do recorde da conta (`petlair.po(petlair.tier_at(recorde)) × (PO_K + a parte)`, no mínimo o de antes), cada irmão deixa a comida rara do elemento dele (a de um chamado do covil no mesmo grau, `petlair.rare_food`) e quem esteve em alguma queda leva um remédio comum (`MEDS`, a trava da energia auditada). **O ovo pela presença** (desde 03/12, o dono: "33,333% [...] nos 3 vai ser 100%"): cada queda em que a conta estava lutando (`pet_reunion.seen`, os trechos das rodadas dela) vale 1/3 de chance (`EGG_STEP`) do ovo raro ou melhor (`pet.odds(30)` do raro para cima: 81/16/3%) com 1 cristal; e **um lendário garantido por Reunião**, sorteado entre quem estava em alguma queda, com o peso das quedas que viu (`legend_to`), que entra no baú de itens mesmo cheio (`petgear.add(force=True)`). Tudo com a origem `reuniao` no fluxo. **A fase 2 paga à parte, só se a Rainha cair** (`petreunion.settle_queen`, a origem `reuniao:rainha`, na arca dela, `petchest.boss` com `reunion_queen`, as cabeças e a parte de cada um): pelo dano, o pó e as moedas de um irmão e `petlair.QUEEN_HELP` × a parte em fragmentos dela; pela presença na queda, 1 cristal e "a Rainha choca o ovo da noite" (o ovo da Reunião da conta, que fica **esquentando** na chocadeira, `pet_eggs.warm`, até ela cair ou ir embora, passa para a mesma tabela só do épico para cima, `egg_odds(QUEEN_EGG_FROM)`: o lendário de 3,4% para 17,4%, o mesmo ovo); e um ovo lendário sorteado entre quem estava (`queen_egg_to`, `pet_reunion.queen_egg`). Medido em `scripts/bichinho_rainha_reuniao.py`: +2.127 de pó por semana (1,2%), +7 cristais (+13%), +9.000 moedas e um ovo a mais | `petreunion`, `petdefense.advance`, `petchest.reunion`, `scripts/bichinho_reuniao_livre.py` (a régua da luta solta); a luta antiga (`petdefense.simulate` com `extra`), só nas réguas `bichinho_reuniao.py` e `bichinho_reuniao_luta.py` |
| O covil (graus sem fim, desde 23/11) | chama o chefão do lugar num grau: ele chega no campo como o de evento e fica uma hora, e quem está no lugar bate junto (a vida é fixa pelo grau: 18 rodadas de quem segura o muro no nível dele; o I no 600, de 10 em 10 desde 08/12/2026, uns 2 vezes a vida por grau; era de 50 em 50, 37 vezes; o prêmio e a comida seguem o grau de antes no mesmo nível, `petlair.worth`, e, desde 21/12/2026 (os PRs #10 e #18, juntos), o grau novo paga `NEW_PART` = 25% do prêmio grande e o já vencido `REPEAT_PART` = 12,5%; o bônus da semana (a pedra, a relíquia e o ovo) soma no grau novo sobre a base `WEEK_BASE` = 0,2, para o total ficar perto do de antes (543 graus novos para 6 repetidos numa semana: sem a base, as relíquias iam ×6,2); quem chama leva metade fixa e metade pela parte do dano, `petlair.cut`); o salto (08/12/2026, a ideia do dono): até `JUMP` = 10 graus acima do melhor num chamado, comendo a comida de cada grau do caminho e pagando o prêmio de cada um. Desde 07/12, a luta é a solta do chefão de evento; desde 14/12 (o pacote 3 do motor único), cada bichinho entra de verdade, na escala do muro (o perfil "covil" do lutador: a regra dos chefões com o item inteiro), e o chefão cresce com o grau (`petreunion.lair_ref`: a carapaça, o golpe e a vida vezes `LAIR_SCALE` × a vida do monstrinho do nível, `LAIR_MID`, `LAIR_DPS`), como o Mythic+; a vida cai a soma das partes, uma vez | comida, desde 30/11 (sem energia e sem limite por dia): 8 da comum do lugar e a rara do elemento do chefão, `1 + ⌊2·log₂ grau⌋` (1 no I, 7 no X, 12 no L; a Gosmatriz come biscoito e qualquer rara), `petlair.cost` | quem chamou: equipamento a 90% do nível de defesa do grau, em qualquer lugar e até o teto do bichinho (13/12/2026), pó, pedra, relíquia, ovo do elemento do chefão (3%, a raridade pela tabela do gacha com o grau, desde 30/11) e fragmentos. O prêmio grande da semana só na beira (o melhor, o seguinte e os `WINDOW` = 2 abaixo); a repetida do melhor dá item, pó e moedas, sem pedra, relíquia, ovo e experiência; a experiência (desde 09/12/2026, a decisão do dono, `docs/bichinho-xp-covil.md`) sai só no grau vencido pela primeira vez e para de crescer no X (`XP_GRADE` × `min(worth, TIERS)` × a parte: no máximo 40 por grau; era sem teto e era 78% a 92% da experiência de quem chama); os fragmentos (de quem chamou e de quem ajudou) sempre no grau novo da semana e, nos graus já vencidos, só nos 3 primeiros chamados do dia de cada chefão, como antes (`petlair.fresh`, `petlair.carries_frags`: a comida não adianta a Rainha) (os fragmentos crescem sem teto, desde 02/12: 2 por grau no prêmio grande e 1 nas repetidas, `petlair.prize`; o pó, 20 por grau até o X, depois segue o peso do elevar: 476 no L, 821 no C, `petlair.po`, desde 30/11); quem ajudou: fragmentos pela parte do dano (a estrela da relíquia, o ralo deles: 300 por estrela que ela tem, 3.000 de 1 a 5, desde 23/11); e, desde 09/12/2026, o pó do grau vezes 0,1 + 0,4 × a parte (`petlair.help_po`, `HELP_PO`), no mesmo portão dos fragmentos (o piso paga estar lá: sem a relíquia, os fragmentos não serviam) | `petlair`, `petdefense.called_at` |
| O Bolo de festa no covil (#62) | a chave "Completar com bolo", ao lado do custo do grau ou do salto | desde 14/12/2026, 2 bolos por rara que falta, sem teto (`CAKE_PER_RARE`); a comida comum é cobrada inteira | os prêmios do grau e do salto | `petlair._pay`, `POST /api/pet/lair` com `use_cake` |
| A Rainha das Doze (desde 23/11, o chefão das doze relíquias, ideia do dono) | **uma porta só** (14/12/2026, o dono: ela é só uma opção do evento dos três): a fase 2 da Reunião dos Filhos, pela oferenda das doze relíquias de chefão na 5ª estrela (as cabeças nos filhos da noite; veja a Reunião). A chamada avulsa (`petlair.summon_queen`, `POST /api/pet/lair/rainha`) saiu; a sessão "rainha" do painel fica para o teste do administrador. Ela é o chefão chamado, por três horas, em três fases pela vida (desde 08/12/2026, na luta solta com os bichinhos de verdade na escala da Arena, o golpe do tamanho dela, `QUEEN_MID`, e a vida em pontos da conta côncava somada, `QUEEN_POINTS`): cada uma na forma de um chefão, imune ao elemento dela nos primeiros 20 minutos (o combo com ele e o golpe e o poder de quem é dele). Desde 07/12, na luta solta: cada fase luta como o chefão que ela veste (o papel, o golpe, o momento, a defesa e o `BOSS_TUNE`), na régua do nível dela (`lair_ref(QUEEN_LEVEL)`; a vida são `QUEEN_ROUNDS` rodadas do nivelado na régua), e o poder arcano próprio dela saiu (a regra única) | as doze relíquias, na oferenda, só se ela cair (o ralo dos fragmentos e da sorte da relíquia); a energia da chamada avulsa saiu com ela | quem ofereceu (era quem chamou): um lendário no teto, 10% de uma das três relíquias lendárias (tanque, golpe, arcano: só dela), 750 fragmentos dela, 10 cristais, 200 de pó, a pedra e um ovo lendário garantido; quem ajudou: fragmentos dela pela parte, o pó (`help_po` no grau do nível dela) e 5% da relíquia lendária. Desde 09/12/2026, o pó de quem chama é o de `QUEEN_PO_CALLS` (10) chamados no melhor grau (`queen_po`; eram 200), e a relíquia lendária vem garantida na `QUEEN_PITY`ª (3ª) vitória sem ela, uma que a conta não tem (o contador `pity:rainha`, a garantia do épico) | `petreunion.offer`, `petreunion.spend`, `petlair.settle_queen`, `petdefense.card_spec` |
| A arena e a liga | desafia (5 por dia) ou deixa um lutador na Arena: o ativo ou um morador do rancho, com os itens que veste (desde 23/11, a sugestão #11); a Arena é contínua: um ciclo a cada 3 min, quem cai volta em 10 s, nos últimos 20 s a areia fecha e o último em pé leva o bônus; cada ciclo começa com todos vivos | — (o ativo: o que a defesa daria; o morador: o ofício) | o desafio: experiência, moedas; o ciclo: o placar do dia (abate 3, ajuda 2, time 1, último 3, `petarena.POINTS`; o abate é o último golpe, e quem soltou junto o combo que derrubou leva a ajuda); na liga, por fora do teto de 15 (desde 24/11, o dono: "a arena precisa ser melhor" que um posto do rancho), um ponto a cada 20 ciclos lutados e um a cada 300 do placar, com cada ciclo contando até 30, e cada ponto da Arena paga 30 moedas e 1,5 de pó (`pet.ARENA_PAY`; no dia cheio, a Arena conta até 5); o campeão do dia (o 1º entre quem lutou junto, com 20 ciclos) leva o troféu da conta, e no dia seguinte, com ele na sala da defesa, a cada 4 rodadas vencidas cada conta que venceu sobe um nível a mais (`petdefense.TROPHY_EVERY`, desde 09/12/2026, a escolha do dono: a sala ao vivo tem um relógio só; antes, de 30/11, a leva andava 1,25× mais depressa e a próxima vinha 5 s depois, `TROPHY_PAUSE`); quem perde o 1º lugar depois das 18 h recebe um aviso; a liga (diária, sem divisões, desde 23/11): 20 moedas e 1 de pó por ponto, até 15 no dia; o dia cheio (10) soma no contador da conta, que nunca zera: a pedra a cada 3, o néctar a cada 10 | `petarena`, `pet.arena_round`, `pet.arena_post`, `petleague` |
| A Noite da Arena (desde 09/12/2026, o pedido do dono: "um evento de Arena por semana [...] pra que seja atrativo todos colocarem seus principais na arena") | todo sábado, das 20h às 22h (`petnoite.DAY`, `HOUR`, `STAY`: 40 ciclos), a Arena contínua de sempre, fora das janelas do chefão de evento (o das 16h acaba às 19h e o das 22h chega quando ela acaba): quem põe o ativo não perde chefão nenhum, só a defesa de duas horas; o administrador chama outras no painel (`petsessions`, o tipo `arena`, sem potência). O degrau 3 (recontextualizar): a agenda da Reunião, o prêmio de um irmão dela e o lendário sorteado pela presença | — (o ativo: a defesa das duas horas, de 400 a 2.400 moedas nas contas de hoje) | quem lutou `PRESENCE` (10) ciclos: o baú da Noite na Arena (o da liga com a marca `night`): as moedas e o pó de um irmão da Reunião pela parte (os pontos sobre os do 1º da Noite; `petreunion.COINS`, `PO`, `PO_K`, o pó pelo grau do recorde) e uma pedra; e um lendário por Noite, sorteado entre quem levou o baú com o peso dos ciclos lutados (como o `petreunion.legend_to`). O aviso 1 h antes. Uma vez por Noite por conta (`pet_mats`, `arena_noite`). **O campeão** (desde 09/12/2026, o dono: "o campeão do evento e quantas vezes acumulado"; e um prêmio "que se ganha só ali", que ele pediu consumível e temporário): o 1º do placar entre quem levou o baú, com a contagem na conta (`arena_noite_campeao`) e a **Trombeta do Desafiante** (`trombeta` no `pet_mats`), que chama na hora, para todos, um chefão de evento de 1 h onde o ativo está, fora das janelas da agenda (o degrau 3: a sessão de evento do painel na mão de quem joga, `petsessions.horn`); quem tocou leva um épico ou melhor se ele cair batendo. **A escalação** (desde 09/12/2026, o dono: "poder selecionar quem vai batalhar e quando chega na hora ele sai sozinho de onde tá, vai pra batalha e no fim volta"; o degrau 2, ligar a viagem, o posto da Arena e a volta da feira): o ativo ou um morador fora de expedição, um por conta, para a Noite anunciada (desde o selo, `TEASE`) ou em andamento (`act` `escalar`/`desescalar`, a marca `night` no estado dele); na hora ele vai acordado e saindo do chefão ou do covil, fica preso na Arena até o fim (sem troca, viagem, descanso ou volta do posto), só os escalados lutam (entrar na Arena durante a Noite é escalar), e no fim volta sozinho para a origem (o rancho, se ela não vale mais); o escalado não começa expedição que volte depois do começo (`petnoite.drive`, na rodada da Arena); na Noite, o escalado luta com a saúde cheia (entra nos ciclos doente e a doença não tira força, `pet._arena_fit`), sem mudar a saúde guardada (09/12/2026, o dono: "Pode deixar eles Full antes de enviar e ao voltar volta como estavam?"). **O piso do baú** (o dono: "mesmo perdendo ele precisa ter ganhos"): as moedas nunca abaixo de `FLOOR` (1,25) vez a defesa de 2 h da conta (`defense_coins`, 7 dias de `pet_flow`). **O lendário pelo mínimo** (`LEGEND_MIN`, 5.000 pontos somados da Noite): abaixo, o item sorteado sai com as chances normais | `petnoite`, `petsessions.horn`, `pet.arena_board` (`night`, `lineup`), `scripts/bichinho_arena_noite.py` (`--minimo`, `--premio`) |
| A luta da arena (desde 30/11, sem teto) | as forças fazem o que fazem, sem máximo; a escala da luta é o Poder dos itens (a vida cresce 1/15 por ponto, e o poder a mesma escala elevada a 0,1, `POWER_SCALE`); a areia cabe o maior alcance; o acerto é a destreza contra a velocidade e a defesa segura conforme o tamanho do golpe; a única exceção é o preso e o atordoado (3 s e 2 s), e o que os talentos esticam além vira lentidão e dano levado | — | — | `petarena.fighter`, `petarena.through`, `petarena.hit_chance`, `docs/bichinho-arena-tetos.md` |
| A garra do poder (desde 30/11; no ritmo do centro desde 11/12) | cada golpe enche o ritmo do centro (a velocidade na média das forças) ÷ o ritmo do bichinho, e a sobra fica; quem já solta um poder por golpe ganha a sobra em força (`petpower.GARRA_CENTRO`, `garra_gain`); o poder custa 8, e 6 na trilha do arcano; os talentos adiantam (Foco, Arcano, Ampulheta, Oráculo) ou atrasam (Ímpeto, Cadência); a inteligência deixa o poder mais forte, não mais frequente; na arena, cada golpe adiantado deixa o poder 15% mais fraco | — | o poder, na defesa e na arena | `petpower.garra`, `petarena.FREQ_K` |
| O treinador (validar o ataque e a defesa) | uma rodada de 30 s no campo | — | só a medida: o dano por segundo, os críticos, o golpe, o arcano; o que leva, esquiva e segura | `petarena.spar`, `pet.spar` |
| As expedições (do rancho, desde 20/11) | manda um morador por 2, 4 ou 8 h, um por destino (até três juntos, desde 23/11); o ativo continua defendendo; a viagem é uma fila de salas (o estilo do Pitfall), e a página mostra as que ele já passou | o ofício do morador nas horas da viagem | moedas (para o ativo), experiência (para o morador), comida, comida rara (25% na Trilha, 45% nas Ruínas, 65% na Ilha, antes dos efeitos do morador), visual, cápsula; na Trilha, 20% de chance de um remédio comum e 600 a 1.000 moedas (meio giro da máquina); nas Ruínas, 90 de pó no retorno normal, mais até 60 depois do guardião; só na Ilha, o cristal (5%) e o ovo selvagem (1%). Nos três destinos, o guardião (`TRIP_GUARD`; a Trilha desde a sugestão #11) segura o morador pela força dele (o golpe e o poder, com os itens que veste e o elemento); desde 08/12 (a #48) as salas contam em vezes: passa numa sala com a força dele (`hold`: 60, 900, 13.000), e cada sala a mais aceita `GUARD_K` (3) vezes menos; o cartão mostra a força de cada morador e a que ele precisa, e o prêmio do fim (`TRIPS[...]["end"]`: moedas, pó, cápsula, cristal e ovo a mais) só vem depois dele, para quem passa; o do começo cai antes, para todos | `pet.TRIPS`, `pet.trip_plan`, `pet.expedition` |
| O equipamento | veste (o ativo e os moradores, desde a sugestão #11: cada item num bichinho só), refina (até o +50 desde 05/12; do +10 em diante o item se lembra das falhas em cada + e a chance sobe até ser certa, com o gasto médio de antes: a garantia da forja, `petgear.REFINE_LUCK`, 22/12, a sugestão #74; cada + soma só nas forças (o poder do item vem do nível, desde 05/12), e a pedra contra a volta segura o + na falha por tantas pedras quanto o + que se tenta), desmonta (um ou vários de uma vez), eleva, junta no cubo, troca o efeito (no lendário, um sorteio entre os outros únicos do tipo, nunca o atual), sobe a relíquia; troca a pedra do lendário (desde 05/12, a ideia do dono: a pedra manda na ressonância e a nova sai sorteada entre as outras cinco; 20 da comida rara do elemento da pedra de agora, 2 cristais e moedas, 50% de dar certo e, na falha, 50% de partir, a não ser com 10 pedras de proteção; `docs/bichinho-pedra-lendario.md`); **a qualidade do lendário** (desde 07/12, o pedido do dono, o "Perfect Roll"): cada atributo do lendário sorteia 0, 25, 50, 75 ou 100 (×0,8 a ×1,2 na porcentagem dele; a média é a de antes; o lendário de antes vale 50; o cubo que chega ao lendário sorteia pela semente), e **a assimilação** sacrifica um lendário do mesmo tipo, fora de uso, para passar a qualidade maior de um atributo, sem falha, com pó e moedas pela qualidade de chegada e 2 cristais (`petgear.QUALITY`, `ASSIM_*`; a régua `scripts/bichinho_qualidade.py`) | moedas, pó, pedra, cristal, fragmentos, a comida rara (a pedra do lendário), o lendário repetido do mesmo tipo (a assimilação) | o poder, as forças, os conjuntos, os efeitos únicos: 20 únicos desde 02/12, cada tipo com os três jeitos, e os 8 novos com uma regra que muda o jeito de lutar (`petpower.ITEM_RULES`: o crítico que atravessa, o poder com crítico, o reflexo do poder, a defesa no golpe, a velocidade na defesa e no poder, o poder de longe; o revide e a cura do poder vêm da árvore) | `petgear`, `petunique`, `petpower.ITEM_RULES` |

Os conjuntos seguem o estilo (tanque, golpe ou arcano) do lugar, nunca o elemento: assim qualquer bichinho usa o conjunto de qualquer lugar, e o mapa tem todas as combinações. O "gelo" do tanque (`chill`) é a lentidão em quem bate, não dano de gelo; desde 19/11 o texto diz "lentidão em quem bate". O chip do conjunto no mapa mostra os bônus de 2, 4 e 6 peças (`places[].set_bonus`).
| A feira | compra e sobe as barracas | moedas e um material | comida, remédios (2 comuns por dia e mais 2 entre forte e tônico, com preço separado por cota; no boticário 8, um terceiro em cada cota, pelo triplo do segundo), energéticos (3 por dia: o guaraná e, no boticário 6, o açaí), os três elixires, um de cada por semana (o do avesso no boticário 6; o do molde e o do esquecimento, 400 mil moedas, em qualquer nível), equipamentos de conjunto (visível na vitrine, escolhido na encomenda e sorteado na aposta) | `petshop` |
| O rancho | gira a máquina (2.000 moedas, desde 19/11; eram 80), põe os itens, escolhe os moradores (que andam pela cena da casa) | moedas ou cápsulas | o efeito em casa, a colheita, o ofício dos moradores | `petranch`, `pet._residents_scene` |
| A chocadeira do rancho (desde 03/12, o dono: "o ovo de recompensa precisa ser um ovo, e ele precisa ser aberto [...] no rancho, numa chocadeira") | abre os ovos guardados: o da Reunião (pela presença; com a Rainha a caminho, esquentando até ela cair ou ir embora, `petreunion.warming`), o do covil (o grau), o da Rainha (lendário) e o selvagem da expedição. O bichinho só nasce ao abrir, com a revelação da tela de chocar | — | a raridade sorteada na abertura (a tabela de cada origem, fixa pela semente do ovo: abrir depois não muda) e o bichinho, para a reserva (cheia não barra) | `pet.lay_egg`, `pet.open_egg`, `pet_eggs`, `POST /api/pet/eggs/open` |
| O estilo | compra | moedas | só o visual | `petlook` |
| A herança | — | — (a fusão gasta cristais) | o cristal (e os dos marcos da vida), a linhagem, a volta rápida (pelo nível do último que se foi), a lembrança (um talento dele), o ovo da fusão | `petlegacy` |
| As coleções | cria espécies, desperta formas | — | os marcos do Monstrodex (cristais, cápsulas, vaga, amuleto) | `petdex`, `pet.album` |
| Os objetivos (sem a pipeline desde a semana 53, 28/12/2026, o PR #12: o dia sorteia também elevar, a forja, um chefão e uma compra em cada barraca; a semana, elevar, os chefões e a Reunião, sem a Noite, presa a duas horas do sábado; `petgoals.ITEMS_FROM`) | faz o que já faz (treina, cuida, luta, o covil, as pipelines; de 21/11, manda uma expedição, se tem morador; de 24/11, gira a máquina, paga ou grátis) | — | hoje: 250 moedas cada e 1.000 pelos três; a semana: pó (e a pedra pelos três); a vida: 10 marcos, 2 cristais cada na despedida (o marco "girar", 10 giros, troca o "seis") | `petgoals` |
| O social | ajuda, presenteia, faz laços; a comida de presente é consumida na hora, com os efeitos e limites normais; quem está dormindo também recebe (o guaraná e o açaí acordam; o resto não interrompe o sono); só comida passa entre contas (o cristal, desde 22/12, a sugestão #80, não vai de presente); **chama os amigos de laço no chefão com o Berrante de laço** (desde 24/11, a sugestão #18; o nome e um por semana desde 09/12: a prévia mostra quem vem, tudo ou nada, eles voltam sozinhos no fim) | o Berrante de laço (4.500 moedas, um por semana, desde 09/12; eram dois por dia, três no ferreiro 4) | combo +15% por nível de laço, rivais; o prêmio do chefão para o amigo chamado, pelo caminho normal | `pet.BONDS`, `petcall`, `petshop.berrante` |
| Berrante de reforço | Leva até três Parceiros para a defesa travada de quem chamou. Eles ocupam os postos de ajuda primeiro, com a própria defesa pausada. Voltam após cinco níveis vencidos, 30 min, fim do chamado ou início de uma luta de chefão. Ida e volta nos dois Diários. | 4.500 moedas no Ferreiro, um por dia | As rodadas usam os prêmios e laços da defesa normal. | `petcall.reinforce`, `petdefense.team` |
| Berrante de comando | Na Reunião dos Filhos, marca um irmão vivo para todo o grupo. Quem tocou pode trocar ou liberar. Na queda do alvo, cada bichinho retoma o foco individual. | 4.500 moedas no Ferreiro, um por dia | Prioriza o alvo na luta compartilhada. | `petlive.set_command`, `petreunion.fight` |
| Berrante do rancho (desde 09/12, o pedido do dono) | Leva até três moradores do próprio rancho para o chefão onde o ativo está (o de evento, o chamado do covil, a Rainha, a Reunião): a mesma prévia, o tudo ou nada, a volta sozinha e o "Tirar de lá" do chamado dos amigos. O morador não viaja: a marca `called` com `ranch` o põe na sala da luta ao vivo (`petdefense.ranch_here`), com a parte dele, como um amigo, dentro da regra da multidão. O ofício para enquanto ele luta; expedição, Arena, troca e mudança esperam | 300.000 moedas no Ferreiro nível 7, um por semana | o prêmio da conta, um só, pela soma das partes | `petcall.ranch_preview`, `ranch_call`, `ranch_home`, `ranch_back`, `petlive.free_points` (`part`) |
| O clima | — | — | o gosto mexe na alegria, no descanso e na defesa | `pet.WEATHERS`, `pet.LIKES` |
| A personalidade | — | — | obedecer, a jogada, o humor na defesa, agir sozinho, a aliança na arena, sem tamanho máximo (o carinhoso se junta, o valente não, e quem deve ao mesmo campeão se junta contra ele). **Desde 19/12/2026 sai da ficha v2** (`petidentity`, a Rede Neural v2, `docs/bichinho-rede-v2-analise.md`): seis eixos de dois lados (Coragem, Laço, Disciplina, Curiosidade, Emoção e Orgulho), o corpo (Apetite e Sono) e o quanto cada eixo ainda muda, menos a cada fase. Os quatro eixos que vêm dos traços de antes dão a mesma conta (nenhum bichinho mudou de jeito); a criação puxa a Disciplina. **A comida molda** (21/12/2026, o dono: "pimenta deixa ele mais alguma coisa [...] dar comida que ele não gosta torna alguma coisa, dar algo que ele gosta demais mima ele"; o degrau 3, a comida do elemento já puxava a afinidade; `petidentity.DIET`): a do elemento puxa o eixo que o elemento conta (a Brasa a Coragem, a Folha o Laço, a Rocha a Disciplina, o Raio a Curiosidade, a Maré a Emoção, a Sombra o Orgulho), para cima quando ele gosta e para baixo quando detesta; a rara conta como duas; as refeições do dia firmam no sono (como as lições de luta), até 0,03 por noite antes da plasticidade e da fase (`DIET_STEP`, cheio com três refeições do mesmo eixo) e no máximo 0,3 na vida (`DIET_CAP`, uma entrada só, que vai e volta com a dieta); o que ele adora mima 3 em vez de 2 (`pet.SPOIL_ADORE`). A régua `scripts/bichinho_dieta.py` (200 sementes, três refeições por dia): em 7 dias, 19% a 31% dos filhotes mudam de palavra num eixo; em 30, 60% a 84% (no adulto, 42% a 65%); a jogada de avançar muda até 10 pontos. **O Nascimento** (19/12/2026, `petbirth`): de dois a quatro traços de dois lados no ovo (o dono: nada de bônus por contexto; cada traço muda o que ele faz e ajuda num lugar e atrapalha noutro; o primeiro à vista, os outros descobertos quando ele vive um lugar em que pesam), a terra natal, os tempos e onde o jeito rende em estrelas, como leitura com o porquê (a régua `scripts/bichinho_vocacao.py`); pesam na luta pelo jeito (abaixo). **Os Momentos Formadores** (19/12/2026, `petmoments`): as derrotas seguidas contra iguais, a primeira grande vitória e o aliado salvo abrem um momento (e, desde a segunda leva, por um fio, vencer fácil demais, o rival e caiu protegendo, com as Marcas de padrão Calejado, Traumatizado e Explorador, as Paixões, o epíteto e o Juramento do adulto); a resposta do dono (ou a dele, sem resposta em 3 dias) move os eixos pela plasticidade e deixa uma Marca de dois lados, que pesa na arena e no desafio. **O jeito na luta** (19/12/2026, `petlean`): na arena e no desafio, os traços e as Marcas mudam o que a rede sente, o alvo, a chance de seguir a escolha dela numa situação certa e as regras que ele dobra (o porquê `jeito` no caderno), nunca o dano; na defesa, a insistência no alvo e o largar o posto; nos chefões, a distância, o sair do combo e o alvo do Oportunista no Automático; na expedição, o tempo fora, o quanto acha e o guardião; o Resiliente e o Aprendeu a mudar mexem no quanto a derrota ensina (a régua `scripts/bichinho_jeitos.py`). **O Vínculo** (19/12/2026, `petbond`): a Confiança (a constância do cuidado dos últimos 14 dias), o Afeto (o mimo), o Respeito e a Autonomia (o que ele faz sozinho), a Lealdade e os Costumes; a Confiança e a Autonomia mexem na teimosia. **A Mente** (19/12/2026, `petmind`): a luta ensina pelo crédito de cada jogada (o dano dado e levado no trecho dela, o ficar de pé, o parceiro junto), pesado pelos Instintos (os eixos e o Juramento); o resultado da luta inteira pesa pouco (pelo Orgulho) e o aprendido de luta esquece devagar (a régua D, `scripts/bichinho_regua_d.py --mente`); desde a segunda leva, a jogada ensina pela vantagem sobre os Hábitos (o valor esperado de cada situação e do resultado) e as lições do dia firmam no sono (ou depois de 36 horas sem dormir); a fase pesa no tamanho da lição e no esquecimento (o filhote aprende e esquece mais, o veterano guarda) e o dono ensina uma jogada pela reprise (`POST /api/pet/ensinar`: elogio ou bronca, até 3 por dia, nas lutas das últimas 48 horas). A terceira leva dos Momentos (19/12/2026): o chefão maior (o primeiro grau novo de cada chefão do covil), passou de quem veio antes e o fim chegando, com as Marcas Caçador de gigantes, Respeita os gigantes, Dono do próprio caminho, Herdeiro, Perto dos seus, Sereno e A última chama; cada resposta fica uma vez na tabela `pet_moments` (a migração 96) e o momento aberto de quem vai para o salão passa sem resposta. O sucessor traz a Saudade de quem veio antes (uma Paixão) e o nível dele como meta (`petlegacy.birth`); nada do jeito nem do aprendido de luta passa (20/12/2026, o dono: "cada um tem o seu próprio comportamento, sem herança de personalidade"; a resposta Ensinar o que sabe do fim da vida virou Ficar perto dos seus, a Marca que cobre o time na vida dele). **A rede nos chefões** (20/12/2026, o dono: "a rede precisa aprender também nos chefes, por hora fica a defesa de fora"): na luta solta (o evento, a Reunião, a Rainha e o chamado do covil), a rede escolhe de 8 em 8 segundos o jeito com o chefão (`petreunion.BOSS_MOVES`: atacar vira colar, defender vira guardar distância, cercar vira guardar o poder e hesitar vira sair do combo), com a dor, a vantagem e o parceiro perto; os traços e as Marcas ficam como a distância e o sair do combo de base; desde 21/12 (o dono: "aprender mais forte"), ele guarda o que cada jeito rendeu na rodada inteira contra cada chefão (`mind.boss_plan`, `PLAN_RATE`) e leva o melhor como o plano da rodada, que vence a rede em 80% das escolhas (`PLAN_K`), porque o crédito de cada trecho de 8 s é míope (contra o Dragão, colar rende no trecho e custa na rodada); o que ele ainda não tentou vem primeiro, e a Curiosidade faz ele tentar outro plano (`BOSS_EXPLORE`, 20% vezes 1 + a Curiosidade). A sala guarda o que a rede sabia na entrada (a reprise sai igual) e a rodada fechada ensina a mesma rede da arena (`pet.learn_boss`, no `petlive.credit`), com Hábitos à parte e o esquecimento da arena por hora. A régua `jeito` (`scripts/ci/jeito.py`, na esteira) mostra o que muda contra o gêmeo que não aprende. As **relações vivas** (19/12/2026, `petmoments.passions`): a amizade esfria sem convívio (folga de 7 dias, piso de 30%) e esquenta quando lutam juntos de novo (`bonds[].seen`); a rivalidade esfria sem se enfrentarem (`rivals[].at`) e, vencida 3 vezes a mais, vira respeito; quando há amizade e rivalidade pelo mesmo, vale o saldo; a saudade e as Paixões dos Momentos caem devagar até 40%. **As Paixões agem sozinhas** (20/12/2026, o dono: o presente e o 1x1 que o jogador faz, ele faz sozinho, um por dia): na autonomia de hora em hora (`pet._auto_gift`, `pet._auto_duel`), o amigo de Paixão 6+ no mesmo lugar ganha uma comida comum da sacola (a que ele mais gosta), e o rival de Paixão 8+ é chamado para o desafio (`pet._duel`, o mesmo do dono); as mesmas regras do dono (o presente do dia da conta, `_fight_block`, só contas visíveis), uma vez por dia cada; a chance sobe com a Paixão, o Laço (presente) e o Orgulho e a Coragem (desafio), e o cauteloso não chama quem tem mais de 1,3 vez a força dele. A varredura relê a linha de cada bichinho na hora de passar por ele. **As vocações do jeito** (20/12/2026, o dono: o explorador que mexe mais no mapa, o que rende mais no rancho, o que lida melhor com um tempo): o traço de nascença **Caseiro** (`petbirth`, Folha e Rocha, não nasce com o Inquieto; sai num sorteio à parte, `petbirth.LATE`, que troca o último traço do ovo, para os ovos de antes continuarem iguais) rende 1,5x no ofício do rancho (`petlean.RANCH`, o Inquieto 0,85x), fica 25% menos fora na expedição e larga mais o posto da defesa; com o **Xereta** no time (`petlean.MAP`, também o Inquieto e a Marca Explorador), a cena da Praça (`petintent`) sai em até metade das rodadas em vez de uma em três, e ele examina mais; o tempo que ele adora e o que detesta de nascença (`birth.likes`, `birth.hates`) somam ao do elemento (`pet.weather_feel`, de -1 a 1): pesa na alegria e no descanso, segura ele no lugar no tempo que adora e o manda sozinho para o rancho no que detesta, nunca no dano; o tempo que ele adora dá o nome (`petbirth.WEATHER_NAMES`: o Calorento, o Friorento, o Chuvoso...). O **Catador** (o magic find, o dono: "melhora chance dos drop de item mas piora significativamente a batalha"), raro (6% no sorteio à parte, o dobro na Sombra e no Raio): 1,4x no que acha na expedição e 1,5x na comida, na rara e no guaraná de cada nível novo da defesa (`petlean.LOOT`; o guaraná fica, 21/12/2026, o dono: "guaraná é uma bosta, um dos piores itens do jogo, faz você consumir mais remédio e remédio é mais escasso que tudo", então ele não afrouxa a trava da energia); na luta, 55% das jogadas viram hesitar, não revida e sente 40% mais a dor (a régua `scripts/bichinho_jeitos.py`, 100 lutas: no desafio contra o gêmeo vence 5% em vez de 50%; na arena de seis, ataca 43% menos e as vitórias não caem, porque ficar de fora o deixa vivo até o fim); na defesa, larga o posto 1,8x e insiste 2 a menos no alvo; nos chefões, sai do combo avisado na metade das vezes. **O dia e a noite pelos eixos** (20/12/2026, o dono: "a noite e dia não ser mais algo apenas estético [...] usar os eixos existentes", com equilíbrio entre ganho e perda): a noite da cena (19h às 6h, UTC-3, `petlean.is_night`; a página também passou a usar esse relógio, e não o de quem olha) dá na luta a inclinação da Coragem (o ousado ataca, o cauteloso hesita, 0,3 por ponto), o Laço no que ele sente do parceiro e a Emoção na dor (`petlean.clock_lean`, pela hora do estado); sozinho, o experimentador e o independente saem mais e o apegado e o protetor ficam, e o cauteloso volta para casa quando anoitece (`petlean.night_roam`, `pet.autonomy`); a expedição que sai à noite acha mais com o experimentador (`petlean.trip`); o intenso fica triste mais depressa e a derrota de noite ensina mais a ele (`pet.advance`, `pet._learn_fight`). De dia, o metódico treina melhor (`pet._ease`), o competitivo chama o rival mais (`pet._auto_duel`) e sai mais do lugar, e o humilde fica no posto. As réguas da arena, da defesa e dos chefões rodam às 11h, de dia, e não veem a noite; a da economia passa pelas noites da semana. Onde ele rende **hoje** (19/12/2026, `petbirth.today`, o dono: "precisa ser algo volátil"): as estrelas de cada lugar seguem os eixos de agora, as Marcas e o Juramento (`MARK_FIT`, `OATH_FIT`, cada um soma num lugar e tira de outro), com o porquê no "i". **A Assinatura** (19/12/2026, `petsignature`): a Constelação (os eixos de nascença e de agora, uma estrela por Marca, uma linha por Paixão, a cor do Juramento), o Lema (do Juramento, da Marca mais nova ou do eixo mais forte) e a biografia em frases; só leitura, nada muda o que ele faz. O comportamento à vista em `GET /api/pet/comportamento` (`petbehavior`) | `petidentity`, `petbirth`, `petmoments`, `petlean`, `petbond`, `petmind`, `petsignature`, `petbrain`, `pet.PERSONAS`, `petarena.pact_chance`, `petbehavior` |

**As fases** (18/11/2026, `docs/bichinho-fases.md`): o começo vai do nível 1 ao 30, o meio do 30 ao 90 e o fim do 90 em
diante. Cada sistema tem a fase em que é o centro do jogo na tabela de lá. Proposta nova diz em que fase entra; hoje o
fim é a maior parte da vida (do dia 6 ao 45–80) e o que tem menos coisa nova.

## 4. As famílias: onde o jogo já se repete

Cada família já tem várias peças. **O próximo problema de uma família se resolve dentro dela:** uma variação, um
parâmetro ou a ligação com outra peça, e não mais um sistema na lista.

| Família | Quantos | Quais | Alavancas de variar sem criar |
|---|---|---|---|
| Chefões | 3 | o de dez em dez da defesa, o de cem em cem, e o do lugar (o de evento, o chamado no covil e, desde 02/12, os três da Reunião dos Filhos: a mesma luta) | dois modificadores de `petlair.AFFIXES` por semana no covil e por aparição no periódico, o ataque de cada chefão (`petdefense.BOSSES`), o momento de cada um e a resposta dele (`petdefense.MOMENTS`, desde 23/11), o golpe que tira vida e derruba (`petdefense.BOSS_SHAPE`, a mesma peça da Rainha, desde 30/11), os graus |
| Sorteios | 5 | o ovo da pipeline, a cápsula do rancho, o estoque e a aposta do ferreiro, o item que cai | `petgear.RARITIES`, `petranch.ODDS`, a sorte (`luck`), o teto pelo nível |
| Melhorar o item | 8 | o refino da forja, o elevar, o cubo, trocar o efeito, as estrelas da relíquia, os conjuntos, a encomenda, a assimilação da qualidade (07/12: o cubo do lendário, um doador do mesmo tipo em vez de dois) | o custo em pó, pedra e cristal; o risco; o teto pelo nível; a qualidade de chegada |
| Coleções | 4 | o álbum das formas raras, o Monstrodex, os itens do rancho (6 e 12 diferentes abrem lugares), as relíquias | os marcos e o que cada um paga |
| O tempo trabalhando | 6 | a defesa, o muro, as expedições (dos moradores, desde 20/11: não disputam mais com a defesa), os moradores do rancho, a colheita do rancho, a Arena contínua (o placar do dia e a hora lutada, por fora do teto da liga; o ativo ou um morador; desde 24/11, rende mais que um posto do rancho) | o quanto rende por hora; o teto (`COIN_TOP`) |
| Lojas | 4 | as barracas da feira (quitanda, boticário, ferreiro), a máquina do rancho, o estilo | o preço, o nível da barraca, o limite do dia |
| Energia | 4 fontes | o sono, o descanso do rancho, o guaraná (do boticário, de toda pipeline e da defesa) e o açaí (do chefão da defesa, da pipeline com carta rara e, desde 18/11, do boticário no nível 6: um por dia, dois no 9, dentro dos três energéticos do dia) | o pique, o limite do dia, a chance de cair (a energia é a mais perigosa: seção 6) |
| Força contra monstrinhos | 7 camadas | o treino, o nível (com a raridade), os talentos, o item (com o conjunto e o único), a forma rara, a linhagem (a essência saiu em 19/11) | o peso de cada camada |
| A ida sozinha (as escalações) | 2 | a escalação da Noite da Arena (`petnoite.go`), a da Grande Ruptura (`petrupture.drive`, desde 20/12) e a da Reunião dos Filhos (`petreunion.drive`, desde 21/12/2026, o dono: "falta escalar o ativo pra ser direcionado pra lá na hora"; a marca `reuniao_escala` no estado do ativo, uma ida por Reunião, com a visita à fronteira da ida à mão): numa função só desde 21/12/2026 (`pet.go_alone`, o dono: "já junta na função"), que acorda, sai da feira e faz a viagem de sempre, e não leva quem morreu ou está numa expedição | o que cada evento faz antes (a ordem, a trava da Noite) e o texto do porquê; o próximo evento que leva o bichinho sozinho (a rota da Hora dos Chefes, #21) usa a mesma função |
| Ritmos | 6 | 3 h, 6 h, o dia, a semana, 4 semanas, a vida | o que cada ritmo reabre |

**A luta contra os chefões** (03/12/2026): o dono escolheu levar a Reunião para a luta solta no estilo da arena, no formato da Praça (os dois times), nivelada; ela está no jogo desde 03/12 (`petreunion.fight`), e a de 08/12 é na Praça. A proposta, a régua, o formato da reprise e as decisões em aberto estão em `docs/bichinho-chefoes-luta.md`. Os outros chefões (o de evento, o chamado, a Rainha) seguem na luta de cerco até a Reunião provar. **O chefão de evento na luta solta** (05/12/2026, o pedido do dono, a ordem: o de evento, o covil, a Rainha; as decisões de 07/12): ele luta a luta da Reunião com um irmão só, com o papel da lore dele, o momento como janela, a semana, a fase como fúria e o `BOSS_TUNE`. A conta da vida é a côncava por conta do evento na escala da luta solta (`petdefense.free_points`: `FREE_EXPONENT` 0,33, `FREE_REFERENCE` 1.100, a vida 195,8 e a regra da multidão de sempre), e ele cai no segundo em que a vida acaba. O dono recusou o peso no golpe e a vida por chefão ("uma regra só para toda luta livre"; "deixar o papel decidir"): o equilíbrio das builds vem da defesa da arena de cada chefão (acima, na Reunião), e a dureza do papel saiu. A medida, as classes e as tabelas estão em `docs/bichinho-chefoes-luta.md` ("A defesa de cada chefão"). **O chamado do covil na luta solta** (07/12/2026, o segundo da ordem): a mesma luta do chefão de evento, nivelada, com a defesa de cada chefão, e cada bichinho com a força de verdade contra a régua do grau (`petreunion.force`: o dano por segundo em vezes o do nivelado e a vida que o golpe do cerco sente; `lair_ref`: a régua em vidas do monstrinho do nível do grau). O dano entra depois da defesa do chefão (a defesa segura o golpe do tamanho do nivelado) e a vida conta contra a do meio da sala (o golpe do grau tira de cada um o mesmo, seja qual for a sala). A vida do grau não mudou (a trava "sem liga nivelada") e cai a soma das partes, uma vez. Medido em `scripts/bichinho_covil_solto.py`: sozinho, a mediana das rodadas é a do cerco, e as quedas também; o chefão frágil cai mais depressa e o anti-golpe mais devagar, como no evento; o grupo é a soma (no cerco, o combo deixava o grupo até 3,6 vezes mais rápido que a soma). **O covil pelo grau** (14/12/2026, o pacote 3 do motor único): o bichinho entra de verdade, na escala do muro (o perfil "covil" do lutador), e quem cresce com o grau é o chefão (a carapaça, o golpe e a vida, `lair_ref`); a força medida fora do lutador (`petreunion.force`, `_forced`) saiu, e com ela a defesa e a guarda que contavam duas vezes. Medido com `scripts/bichinho_covil_grau.py` (9 bichinhos × 12 chefões, 4 sementes): a beira igual em 87 de 108 pares e a um grau no resto, as rodadas no mesmo grau em 1,02 vez as de antes; quem tem pouca defesa cai menos. **A Rainha das Doze na luta solta** (07/12/2026, o último da ordem): cada fase luta como o chefão que ela veste, na régua do nível dela, sem o poder arcano próprio, e a imunidade segura o combo com o elemento da forma e o golpe e o poder de quem é dele, como no cerco. Medido com `scripts/bichinho_covil_solto.py --rainha` (os bichinhos levados ao ponto de projeto dela): a mediana dos times fica em 1,15 vez o tempo do cerco, e o `QUEEN_ROUNDS` fica em 200; sozinho cai na metade do tempo (o poder dela derrubava), em três leva 1,4 vez e ainda cai nas 3 h; a forma pesa mais (a frágil em 0,4 vez o tempo da forma do meio, o Kraken em 2,7); o tanque que só segura acelera o par frágil em 10% (no cerco, 27%).

**Os motores da luta** (09/12/2026, `docs/bichinho-motor-unico.md`): o mesmo bichinho vira três lutadores, o da defesa
(`petdefense.fighter`), o da arena (`petarena.fighter`, também o do Apito e da Ficha) e o dos chefões (`petreunion.brawler`),
com o golpe, o crítico, a roda, o item e o efeito do elemento diferentes em cada um (o #90 tem 41% de crítico na defesa, 60%
na arena e 75% nos chefões). O dono aprovou juntar: um lutador só, uma ficha por chefão e o contexto como dados, trocados
por strangler fig com execução em paralelo (o lutador novo primeiro reproduz os três com diferença zero). A régua é
`scripts/bichinho_motores.py`. **As primeiras peças comuns** (10/12/2026): o foco (`petpower.focus_k`), as faixas
(`petpower.band`, `rate`, `reach`) e o ritmo dos golpes (o que sobra do passo passa para o próximo, nada se guarda andando)
valem nos três. Na Reunião, o ritmo deixava dois alvos de fúria abaixo do limite (a Gosmatriz e a Sombra), numa medida que as
quedas embaralham: o dono escolheu que eles medem o mecanismo (o tempo no escuro, as crias que seguram o golpe; a ficha dos
chefões, ponto de melhoria 15).

**As regras que mudam o jeito de lutar** (os lendários de 02/12/2026, `petpower.ITEM_RULES`, e os talentos da árvore,
`TREE_COMBAT_MODS`) são uma família só: a mesma conta vale venha de onde vier. Desde 11/12/2026, a fresta do crítico
(`pierce`: atravessa a defesa, a guarda e os espinhos) vem dos Óculos do Grifo e da Ponta da Lança, e não soma (vale a maior,
`petpower.TAKE_MAX`); a conta da distância ficou só no poder (o Cachecol de Musgo). A fresta também passou ao poder, na
guarda (`spell_pierce`, a Fresta Arcana, o décimo talento do arcano, 11/12/2026): a guarda é a defesa do tanque contra o
poder, então a fresta do poder é a peça do arcano contra ele, só na arena. Quando um jeito precisa de uma resposta,
a regra de um lendário pode virar talento (e o contrário) antes de nascer uma regra nova.

> **Proposta, não está no jogo (15/12/2026, a revisão dos talentos pedida pelo dono em 14/12; `docs/bichinho-talentos-v2.md`).**
> A árvore v2 estende o que existe em vez de criar: (1) **a faixa pessoal**, o talento do galho desloca a faixa do crítico, do
> ritmo e do alcance só de quem investe (`petpower.band` com `shift`); (2) **as pedras-chave**, duas por galho, travadas por 20 e
> 40 pontos no galho, a maioria feita das regras dos lendários (`def_dmg` no Bastião, `reflect` na Muralha, `spell_crit` na
> Sobrecarga); (3) **as fusões**, sete talentos a menos (o Brilho no Canalizar, o Ritmo de Caça no Duplo, o Talho na Sangria, a
> Pele de pedra no Gelo, a Retomada no Vigor; o Aparo e o Alento saem); e (4) **a técnica**, a segunda habilidade de cada build
> (a Rajada, a Chuva, o Ímã), paga com a garra e escolhida pela população "especial" da rede, com um sentido novo, a ocasião. É o
> degrau 4 (estender), e a técnica é o único "criar": entra na família do golpe e do poder, e saem sete talentos. Medido no 400:
> 73% · 70% · 66% sem a técnica (hoje 75% · 67% · 77%); a técnica pede a calibragem dela. Espera a decisão do dono.
>
> **A segunda rodada (15/12/2026, o dono: sim ao pacote da árvore, "mais do mesmo" na técnica, medir equilibrado e sem
> combinação soberana).** As técnicas viraram **as habilidades por build** (`cardline/petskills.py`, desligado, `ON = False`):
> a Fúria, o Tiro certeiro e a Cambalhota (golpe); o Leque, o Meteoro e o Avatar do elemento (arcano); a Investida de pedra, o
> Brado e a Carapaça (tanque). Cada uma com garra e recarga, nó único que destrava com 10 pontos no galho, os graus vindos dos
> talentos de hoje (o degrau 3: o Letal alimenta a Fúria, a Vastidão o Meteoro). A régua nova é a **régua equilibrada**
> (`scripts/bichinho_equilibrio.py`: 21 combinações de build e elemento no 400 e no 600, lendário com o conjunto do tipo, o um
> contra um cruzado, a arena de seis, o muro por jeito de leva, os chefões e o detector da combinação soberana). Com as
> habilidades e duas correções (o Atirador do golpe escolhe o alvo; a Carapaça estoura com 70%), o triângulo do 400 fica em 67%
> · 78% · 73% e nenhuma combinação lidera dois campos.
>
> **A troca da árvore (21/12/2026, atrás da mesma chave; `docs/bichinho-talentos-v2-rodada6-migracao.md`).** Com a v2 ligada,
> cada árvore viva converte uma vez para a `TREE_VERSION` 6 (`pettalents._to_v2`, na leitura e na varredura): os graus dos
> fundidos vão para o talento que ficou, até o V, com os nós que ele pede; os do Aparo e do Alento voltam livres; a trava do
> grau III vale também para a árvore que já existe (o talento de outro galho sem 20 pontos no galho volta ao II); as escolhas
> únicas, as variantes, a lembrança, a herança e os itens ficam; e quem tinha investido ganha **um refazer grátis na vida**
> (`free_v2`, antes do Elixir do esquecimento). Desligar devolve as pedras e volta à 5 (`_from_v2`). O salão não muda: a
> lembrança e a fusão traduzem o talento que saiu na leitura (`pettalents.remembered`). Nenhum recurso novo: o refazer grátis
> é o mesmo refazer, uma vez.
>
> **A rodada 5, o combate (21/12/2026; `docs/bichinho-talentos-v2-rodada5-combate.md`).** As nove habilidades saem da arena e
> entram na defesa e nos chefões pelo motor único (`petfighter._skill`; a regra de cada campo em `petskills.FIELDS`, no
> Automático: pronta e na ocasião). A garra que passa do teto vira a sobra do próximo estouro, até um poder (o degrau 3: o que se
> perdia vira o poder seguinte). O protegido segue a regra de sempre também nas habilidades (`petskills.IMMUNE`, na leva do
> bestiário). A régua é `scripts/bichinho_v2_combate.py` (a defesa, o protegido, a Reunião por vaga de build, a janela do tanque
> e a sala de verdade). Medido: nos chefões em grupo o tanque segura mais com as habilidades (41% → 50% dos golpes), mas a sala
> vence sem ele e mais depressa: o papel dele ali está com o dono.
>
> **O arcano da v2 contra os chefões (21/12/2026; `docs/bichinho-talentos-v2-arcano-chefoes.md`).** O arcano "a mais" da régua
> dos chefões era quase todo da régua: ligar a v2 trocava os itens dos bichinhos dela (`arena_balance.make`, a ocasião sorteia à
> parte desde então) e o Brilho valia por cima do Canalizar. No bichinho de verdade, a v2 deixa o arcano igual contra os chefões
> no 220 e no 400 e o golpe ×1,8 a ×2,0, pela Fúria. Nada do arcano mudou; o fator da v2 na faixa (`V2_K`) foi medido de novo, e
> a Reunião ganhou a vida da garra da v2 (`petreunion.HP_GARRA_V2`, × 1,086: a terça refeita 84,7% → 91,5%). A régua é
> `scripts/bichinho_v2_arcano_chefoes.py`.

**Candidatos a juntar** (para a próxima conversa com o dono, não para fazer sem ele): os quatro chefões poderiam ser um
sistema só com contextos (onde aparece, de quanto em quanto, o que pede: combo, alvo único, sobreviver); os sete jeitos
de melhorar o item poderiam caber em menos telas; o álbum das formas raras poderia ser uma coluna do Monstrodex.

## 5. A escada do reaproveitamento

Antes de propor qualquer coisa, suba a escada **na ordem**. A proposta diz em qual degrau parou e por que os de baixo
não resolvem.

1. **Ajustar um número.** Muitos problemas são de dose: a busca das alavancas acha a constante. Exemplo: a moeda que
   sobrava parou de crescer no nível 300 (`COIN_TOP`).
2. **Ligar o que existe.** A saída de um sistema vira a entrada de outro: o recurso que sobra ganha um ralo num sistema
   que já existe, e o que falta ganha uma torneira num lugar que a pessoa já visita. Exemplo: o refazer passou a gastar
   pó e pedra, que já eram o gargalo.
3. **Recontextualizar.** A mesma mecânica em outro lugar ou contexto, com uma torção. É o método dos níveis da Nintendo
   (apresentar, desenvolver, torcer, concluir: uma ideia explorada até o fim antes da próxima). Exemplos: a arena usa o
   campo e o kit da defesa (`petdefense.kit`); os monstrinhos de cada lugar têm o corpo de lá e o jeito de agir do tipo
   (`SPECIES`).
4. **Estender.** Um parâmetro, um grau ou uma variação numa mecânica que já existe. Exemplos: os jeitos das levas
   (veloz, blindado, gigante; o protegido do 1000, que trouxe o "Imune" do covil para a defesa), a mecânica da semana do covil, os tipos de mapa, os níveis das barracas.
5. **Criar.** Só quando os quatro degraus não resolvem. A proposta traz:
   - por que cada degrau de baixo não serve;
   - a família onde entra e o que ela aposenta, junta ou simplifica (o orçamento de complexidade: entra uma, sai ou
     funde outra);
   - o pilar que ela serve;
   - se pede recurso novo, por que nenhum dos oito serve (recurso novo é o mais caro de todos: precisa de torneira, ralo,
     tela na mochila e equilíbrio).

**Sinais de que a proposta pulou degraus:** um recurso novo para consertar outro recurso; uma loja, um sorteio ou um
chefão a mais; uma regra que existe só para tapar a anterior; uma tela nova para algo que cabe numa linha de uma tela
que existe.

## 6. As travas (as decisões do dono)

Nada aqui se propõe desfazer sem o dono pedir.

- **Nada do bichinho vai para a pipeline** (o vídeo, o overlay). Ele vive no Início. A pipeline alimentar o bichinho
  pode.
- **O que devolve a saúde também é escasso** (19/11): "o problema é ter remédio a fácil custo e fácil acesso, assim como
  ter itens de energia a fácil custo e fácil acesso". O energético cobra saúde, e o remédio barato desfazia a cobrança.
- **A energia é escassa** (17/11): "a energia é muito poderosa: deixa você treinar infinito". Fonte nova de energia, ou
  algo que a deixe mais fácil, passa pelo dono, com a auditoria de todas as fontes antes.
- **O refazer é caro de verdade:** moeda sozinha não conta (sobra). Em 18/11 o dono achou caro demais ("tá caro") e
  tirou a pedra: ficaram moedas e pó, pelo nível, dobrando a cada refazer pago. Desde 14/12/2026, o refazer é um elixir do
  boticário, e a trava é a semana: o Elixir do esquecimento (a árvore e as escolhas únicas) e o do molde (as forças
  investidas), 400 mil moedas cada, um de cada por semana por conta. Nenhum bichinho nasce com refazer grátis (o dono:
  "por hora não precisa dar grátis pra ninguém").
- **A arena não tem liga nivelada:** o esforço do farm (os itens, a build) tem de aparecer em algum lugar.
- **A força conta em todo lugar** (o dono, 14/12/2026: "os jogadores precisam ter um objetivo, eles estão farmando e juntando
  itens pra ficar forte [...] se todo lugar for nivelado era mais fácil só juntar uns itens e parar de evoluir. Precisamos ter
  conteúdos variados feito pra todo tipo de jogador do early ao late game"). O único nivelado é o chefão de evento, com nome
  (o perfil do contexto: todos lutam juntos na mesma régua, e a build, o elemento e o único contam). A arena, a Noite, a
  defesa, o covil (a escada dos graus), a Reunião e a Rainha medem a força de verdade, e nenhuma régua do equilíbrio pode
  apagar a diferença de força: o "tempo de uma vida" é medido entre iguais (o item 18 do motor único), e a escala do item na
  defesa (a etapa 6) só entra se cada item melhor continuar subindo o muro, sem teto. Proposta que encolhe a diferença entre
  o forte e o fraco num lugar que hoje a mede passa pelo dono.
- **Antes de mexer na experiência ou no peso dos talentos,** vem a validação forte: a bateria da arena
  (`scripts/arena_balance.py`) e o muro do Katu, com as tabelas de antes e depois. Os pontos de estagnação preocupam o
  dono.
- **O crítico do golpe não tem teto duro** (o dono, 23/11): até 50% vale um por um; acima, cada ponto custa mais bruto
  (10 até 60%, 30 até 70%, 50 até 80%, 70 até 90%, 100 depois; `petpower.CRIT_BANDS`). 300% de bruto dão 65%. O poder não
  tem crítico. A medida: `docs/bichinho-sugestoes/critico-curva.md` e `scripts/bichinho_critico.py`.
- **Equilibrar sem teto** (o dono, 30/11/2026): "se for preciso balanceio em arena, evitar tetos; usar talentos pra balancear
  é uma forma mais elegante, seja dando drawback em talento forte ou ajustando um talento pra melhorar desempenho contra
  alguma build". O teto é a exceção da exceção: quando mais de uma build o alcança, o atributo vira igual para todos e a
  escolha perde o sentido. A contrapartida mora **no talento**, como a Fúria, o Arcano, o Firme e o Canalizar já fazem (o
  Ímpeto bate mais rápido e atrasa o poder), e não numa regra para todos; o que está fraco ganha um talento que o ajuda
  contra quem o vence. O alvo é a arena de muitos (a de seis: cada build com uma parte parecida dos pontos); o um contra
  um pode ser pedra-papel-tesoura. E também (30/11): "não gosto de amarrar o balanceio ao nível, já temos o poder dos itens
  [...] e ele já tem função de balanceio"; "você voltou a amarrar tudo em status e colocar tetos/% neles". A escala da
  arena é o Poder dos itens, nunca o nível (nem a média das forças como "centro do nível"). Cada força faz o que já faz,
  sem uma razão nova inventada para cada atributo. A exceção aprovada: o preso e o atordoado têm tempo máximo, "desde que
  quem invista em talento pra isso tenha vantagem sobre quem não invista" (o que passa vira lentidão e dano levado; a
  medida está na seção 12.1). A análise: `docs/bichinho-arena-tetos.md` (seção 12),
  `scripts/arena_tetos.py` (`--regras poder`, e `arena` para a arena de seis) e `scripts/bichinho_garra.py`.
- **Pender pode; dominar não** (o dono, 11/12/2026): "Só pra deixar registrado, não tem problema em ser um pouco mais pendente pra uma build em cima de outra, ainda mais quando elemento é forte quanto a ele; não vai ser sempre 60-80%, não tem como ser flat porque temos muitas variáveis; o que não pode ter é uma combinação dominante que não perde de ninguém ou que massivamente ganha da maioria". A meta do triângulo (de 65% a 80% no 400, mais larga antes)
  é a média de cada lado, nunca uma faixa para cada combinação: com o elemento a favor, uma build pode vencer a outra por
  mais. O que a régua não aceita é a combinação (a build, o elemento e a personalidade) que não perde de ninguém (nenhuma a
  vence com mais de 55%) ou que vence por 75% ou mais a maioria das outras (`scripts/bichinho_matriz.py`, a parte
  `dominantes` e a linha de cada nível da matriz). Em 11/12: o tanque da folha e o da maré no 120 (vencem por muito 12 e 11
  das 20) e, como build, o tanque do 120, que não perde de nenhuma com qualquer personalidade; o arcano sem elemento no 200
  não perde de ninguém, mas só existe na régua (nenhum bichinho passou do nível 4 sem despertar). O 60 e o 400, nenhuma.
  E logo depois (11/12): "se no 400 não tem dominante tá bom, durante o caminho não é um problema": o limite vale no fim
  do jogo (o 400, os talentos fechados); no 60, no 120 e no 200, a régua mostra e ninguém corrige por isso.
- **O teto da loja é o nível do bichinho,** e o topo tem uma chance pequena e real de algo ótimo (a aposta).
- **Os elementos e a raridade:**
  - a natureza (o elemento do nascimento) é fixa e nunca sai do par. Desde 24/11 (o dono, na sugestão #20: "troca tudo,
    como se o elemento principal dele passasse a ser o outro"), o Elixir do avesso deixa a afinidade liderar; a natureza
    fica em segundo, segue sendo a identidade (a cor, a espécie, as formas) e volta à frente com outro gole. A folga da
    afinidade (`AFF_SWAP`) segue a de sempre. O custo é o limite: um elixir por semana por conta;
  - o lugar não dá afinidade (só achados);
  - a raridade vale a vida toda;
  - o brilhante é só visual;
  - o arcano tempera o poder na defesa e na arena (desde 24/11, o dono: "nada deve ser só visual"; "temos elemento pra
    balancear caso o arcano quebrar"): na arena com 25%, e o segundo elemento que pesa demais entra com menos
    (`petarena.SPICE_EL`, `SPICE_CHAIN`). O desenho mostra o segundo elemento só quando ele entra de verdade.
- **Ele morre** (a primeira versão hibernava, e o dono pediu a morte). O dia de vida é raro: a iguaria custa 25 mil.
- **O jogo está fácil:** não baratear.
- **Sem temporada, nada zera** (18 e 19/11/2026): "início de temporadas costumam ser danosas"; "não precisamos de
  sistema de temporada, precisamos de sistema de objetivo; os bichos já morrem, o jogador já vai resetar sozinho, cada um
  no seu tempo". O teto de nível é o que ele alcança na vida, e o item segue esse teto (12 × o nível, desde 19/11; era 5).
- **O bichinho novo pode vir mais forte** pelos itens que o anterior deixou no baú (19/11/2026): o dono não vê problema.
  Se o nível passar a crescer sem fim por isso, a resposta pensada é um teto de nível pelo anterior (o nível dele + X).
- **Os prêmios dos marcos da defesa** são uma exceção ao teto do bichinho (pedido do dono, 27/11/2026). Vencer os níveis
  2.000, 4.000 e 6.000 libera um resgate por conta em cada lugar. A peça é lendária, sorteada do conjunto do lugar
  e tem o nível do marco, mesmo que seja resgatada mais tarde. O recorde já registrado vale. Com o baú cheio, o
  prêmio continua disponível para resgate.
- **Os graus da defesa vêm com os marcos** (ideia e valores do dono, 30/11/2026): no 2.000, no 4.000 e no 6.000, os
  monstrinhos ganham a vida de 250, 550 e 900 níveis acima, e cada chefão traz mais um desafio. O nível exibido não
  muda. Eles compensam o poder dos itens, que com as seis peças no mesmo nível cresce mais que a vida (desde 04/12/2026 os seis tipos pesam igual, `petgear.WEIGHT`, com o mesmo total). Medida em `docs/bichinho-graus.md`.
  **São para ser sentidos** (o dono, 08/12/2026: "os saltos do 2k, 4k e 6k é tipo quando muda de normal, nightmare e hell do Diablo, é pra ser algo a ser sentido"): não se propõe alisá-los em rampa.
- **O combo sai às vezes** (04/12/2026, a ideia e a decisão são do dono: "o combo não ser em 100% das vezes [...]
  alternar entre poder solo e bombado"; "não gosto de exceção, não precisa, a porcentagem vai fazer uma hora vir o
  combo; hoje tá caindo muito rápido"). Com um amigo pela metade e no alcance, ele solta junto em 35% das vezes
  (`petpower.COMBO_CHANCE`, o sorteio da rodada, `combo_rng`). Se o sorteio falha, o amigo guarda a garra e solta o dele
  depois, sozinho. Vale na defesa, na arena e no combo dos bichinhos nos irmãos da Reunião; o combo dos irmãos fica como
  era. **Sem exceção** no protegido e nos momentos de grupo (o Golem e o Kraken). Medido em
  `scripts/bichinho_combo_chance.py` (antes → depois):
  - **o chefão de evento demora mais** (o dono queria: "os chefões tão caindo tudo muito fácil"): 1,15× na dupla, 1,33×
    no trio e 1,28× com seis; no trio, os combos por rodada vão de 43 para 22;
  - **os momentos de grupo quebram menos** (no trio): o Golem, de 100% para 67% das vezes (4,9 s → 7,6 s); o Kraken, de
    100% para 83% (3,6 s → 7,3 s);
  - **o protegido pesa mais para quem joga com um elemento só** (o dono aceitou): o bichinho de Raio em casa com um gêmeo
    passa 95% dos níveis de 1500 a 1999 com o combo sempre e **50%** agora; com dois gêmeos, de 100% para 65%. Do 2000 em
    diante (um em dois), a dupla de um elemento só passa a não segurar (de 33% para 0%). Com um amigo de outro elemento,
    nada muda;
  - **o laço cresce mais devagar** (cresce com os combos: uns 2× mais lento); a arena quase não sente (o combo já era 7%
    dos poderes, e a ajuda continua 56% do placar).
  - **Quem solta o poder a cada golpe** (`every` 1, o arcano com a garra no fim) agora entra no combo dos outros: antes a
    conta `hits % 1` dava sempre 0 e ele nunca entrava. Dois assim não se chamam (`petdefense.half`): o par de arcanos
    tiraria 3,3× o dano no chefão de evento, e virava a única dupla que vale a pena.
- **O dono gosta do crédito das ideias dele:** a proposta diz de quem veio cada uma (o teto do item pelo nível foi dele).
- **Nomes e bichos são do cardline:** a página não cita nem imita outro jogo. Os documentos podem citar a referência
  (o Diablo, o Monster Rancher), porque é análise.

## 7. As voltas (o que já foi feito e desfeito)

Para não repetir:
- **O que foi desfeito:**
  - o elevar aceitava combustível de qualquer tipo, e um lugar só dava o nível das seis peças: desde 18/11, só do
    mesmo tipo, e o lugar puxa o tipo dele em 79% (era 58%);
  - hibernar virou morrer (10/11);
  - o refazer grátis por temporada virou caro (17/11), e o caro perdeu a pedra, com menos pó e mais moedas (18/11); em
    14/12 o refazer virou o Elixir do esquecimento (o grátis de cada bichinho e o pago, de moedas e pó, saíram), e o
    refazer das forças entrou como o Elixir do molde. Devolver os treinos em energia foi descartado: no bichinho de nível
    545 seriam uns 1.300 treinos, perto de 19.500 de energia guardada;
  - a temporada de 4 semanas (o reset da defesa e a essência) saiu antes de começar (19/11): no lugar, os objetivos;
  - o marco "Vestir as seis peças" saiu da vida (23/11, sugestão do administrador): o equipamento é da conta, não do
    bichinho, e o marco lia a roupa dele. No lugar, "Girar a máquina no rancho 250 vezes" (o dono, 23/11: 10 era fácil demais) (o contador da vida, sem sistema novo);
  - ficar num lugar dava afinidade, e deixou de dar (17/11);
  - o chefão de evento ficou só no vale em 16/11 (a fronteira deixaria os novos de fora) e voltou à fronteira em 30/11, com a
    visita: o evento já iguala as forças, e o lugar abre enquanto ele está lá;
  - o elemento mudava, e a natureza ficou fixa (17/11); em 24/11, o dono abriu uma porta controlada: o Elixir do avesso
    inverte o par, sem tirar a natureza dele;
  - o épico com efeito único virou "só o lendário é único" (17/11);
  - o açaí em 35% das pipelines com carta rara caiu para 10%, e o guaraná sem limite virou 3 por dia, dobrando de preço;
  - o guardião da expedição calibrado pelo mais forte do jogo (23/11, a #11), com as salas em soma, virou parede: o mais
    forte tinha 85 vezes a força do segundo morador, e das 145 viagens com guardião nenhuma passou. Desde 08/12 (a #48),
    as salas contam em vezes (como o muro) e a força soma o poder. Calibrar uma régua fixa pelo topo não serve quando a
    força cresce em vezes;
  - o prêmio dos chefões (o de evento, o covil, a Rainha e a Reunião) esperava 20 min depois da queda (`BOSS_SETTLE`),
    para a varredura andar a defesa de todos e o dano de cada um entrar na conta. Com a luta ao vivo (05/12), a rodada
    fecha de uma vez para todo mundo e a queda é marcada nesse fechamento: desde 08/12 (a pergunta do dono), o prêmio sai
    na hora. A Reunião que acaba com um irmão de pé fecha as rodadas que faltam antes de pagar (`petlive.finish`). A
    economia não muda: o mesmo prêmio, sem a espera. Mediana de 05 a 08/12: 20 min no covil (229 baús) e 23 min no evento
    (58);
  - os lados da arena vinham do laço (os mesmos sempre juntos) e a luta parava no lado que sobrava: desde 19/11, a
    aliança é sorteada a cada luta e a luta vai até sobrar um;
  - a Ponta da Lança fazia o golpe mais forte na ponta do alcance e mais fraco colado (a Mira de longe, `far_strike`): em
    11/12 virou a fresta do crítico, a resposta do golpe ao tanque, e a Mira saiu do jogo (nenhum bichinho a tinha).
- O cristal de memória ia de presente (um por dia, como a comida, desde 17/11, para virar "a moeda dos jogadores"): ninguém
  mandou um em 172 presentes, e ele deixou de ir em 22/12 (a sugestão #80). Recurso de progressão não passa entre contas.
- **Propostas que o dono recusou** (porque tiravam progresso): a média geométrica das forças, a exigência de força para
  usar o item e a experiência só dos chefões. E (11/12/2026) mexer nos espinhos para todos contra o golpe (as faixas na
  arena, o número menor, as faixas também na defesa): "nem a nem b nem c, calibre criando ou substituindo um talento do golpe
  que ajude ele a virar". Era a trava de 30/11 ("Equilibrar sem teto"): o que está fraco ganha um talento contra quem o vence.
- **Como ler isso:** as voltas são mais caras que as mecânicas. Mudar a regra de quem já joga pede conversão (`_rescale`,
  `rarity_v`, `xp_v`, `gain_v`: o ganho por fase de 21/12/2026, o PR #16, tirou das forças de quem passou do 200 o que a conta de antes deu a mais) e explicação.

## 8. As réguas (validar com números)

Para comparar a troca de alvo com as mesmas fichas e sementes, rode `uv run python scripts/bichinho_alvos.py LUGAR PRIMEIRO ÚLTIMO ID [ID_OUTRO]`.

| Para medir | Ferramenta |
|---|---|
| O que já existe (as constantes e as funções, com o comentário) | `uv run python scripts/bichinho_alavancas.py --busca TERMO [--funcoes]` |
| A régua equilibrada (15/12/2026, o dono: "medir de forma equilibrada, cruzando build x elemento, lvl 400+, set lendário fechado do seu tipo"): 21 combinações (ou 63, com as habilidades) no mesmo nível, lendário, o conjunto do tipo; o um contra um cruzado (o triângulo pela relação dos elementos), a arena de seis sorteada, o muro sem os degraus por jeito de leva, os chefões de evento, a raridade e as alavancas da força do nível e do item; o detector da combinação soberana (`soberana --ler`) | `PYTHONPATH=. python scripts/bichinho_equilibrio.py matriz seis muro chefoes --niveis 400,600 [--habilidades] --saida ARQ` |
| O arcano e o golpe da v2 contra os chefões (a régua dos alvos e a árvore de verdade por nível, sem e com a v2, por peça; os alvos com o bichinho da árvore; o `V2_K`; a terça refeita) | `uv run python scripts/bichinho_v2_arcano_chefoes.py [razao\|arvore\|alvos\|terca\|k] [--variante sem:PEÇA,perfil:X,fusao:X]` |
| O jeito de cada chefão (os alvos da ficha dos chefões) com o bichinho da árvore de verdade nos níveis 60, 120 e 400 (21/12/2026, o dono: "precisa cobrir o nível 400 também [...] e pôr nos checks da pipeline"): cada alvo com a medida e o sinal (passa, a exceção da Fúria do golpe que o dono aceitou, o ponto aberto, não passa); `--niveis antes` é o kit de seis talentos de antes da v2. Na esteira, o check `alvos` (a main de antes contra o PR) | `uv run python scripts/bichinho_chefoes_habilidades.py --conferir [--niveis 60,120,400] [--so LUGAR] [--sementes 16]`; `uv run python scripts/ci/reguas.py comparar alvos --base HEAD^1` |
| O combate da v2 nos três campos (a defesa com e sem as habilidades, o muro com o protegido, a Reunião trocando uma vaga de build, a janela do tanque antes da primeira queda, a sala de verdade de uma cópia do banco) | `uv run python scripts/bichinho_v2_combate.py defesa imune grupo janela [real --banco COPIA --now N]` |
| A identidade de cada build (a ficha, de onde vem o dano na arena de seis, os alvos por poder, a distância, o peso de cada talento no 400, a rede contra a moeda) | `PYTHONPATH=. python scripts/bichinho_talentos_v2.py ficha identidade peso [--v2]` |
| O muro de um bichinho e o peso de cada peça (itens, talentos, forças); `troca:DE:PARA` dá o muro de quem pusesse os pontos de um talento em outro do mesmo galho | `uv run python scripts/bichinho_muro.py --variantes sem_itens,forcas:1.1,troca:certeiro:ponta_lanca` |
| A arrumação do time na defesa (02/12): o mesmo time em cada jeito de ocupar os postos, num nível (passa, vidas, tempo, golpes e poderes de cada um) e o muro do time em cada arrumação | `uv run python scripts/bichinho_postos.py [--dono 12 --ajudantes 90 --lugar praca --nivel N] [--sem-muro]` |
| Quem ganha na Arena de verdade, dia a dia: o placar de cada bichinho (os pontos por ciclo, o último em pé contra o esperado, os abates), a ficha (o nível, o par, o arquétipo, as forças com os itens, os itens), as médias por elemento, arquétipo, nível e raridade, as alianças e o ritmo (quanto dura uma vida). Cada ciclo grava a ficha (`sheets`) e o ritmo (`pace`) desde 25/11 | `uv run python scripts/bichinho_arena_dia.py [--dias 7] [--dia AAAA-MM-DD] [--desde AAAA-MM-DDTHH:MM]` |
| O ritmo da arena contínua simulado (níveis iguais e misturados), com a vida vezes 1, 1,5, 2 e 3 | `uv run python scripts/arena_balance.py ritmo` |
| O elemento do poder: o muro com cada elemento no lugar do primário (a sugestão #20); `--inverte`: o par invertido do Elixir do avesso nos treze lugares | `uv run python scripts/bichinho_troca_elemento.py [--lugar vulcao] [--inverte]` |
| A entrada dos monstrinhos na defesa (03/12): o `u` em que o caminho da página entra na cena, quantos caem fora dela (precisa dar 0%) e quanto cada um dura depois de aparecer (até 1, 2 e 3 s, a mediana), bichinho por bichinho no nível de agora; com `--folego`, outro fôlego da entrada | `uv run python scripts/bichinho_entrada.py [--largura 300] [--folego 3:2:.3]` |
| A arena: o nível, o elemento, as builds, os talentos, o laço; a rodada (o tempo, o lugar de quem vence, as alianças de rodada em rodada); o rancor (`rancor`: um campeão contra cinco que perderam dele); o tempero do arcano (`tempero`: o triângulo com cada segundo elemento); o par invertido (`inverte`: a+b contra b+a, em cada arquétipo, contra os seis elementos); o triângulo peça a peça (`triangulo`, só pedindo: cada escolha e cada talento tirado, e quanto a vitória muda; com os kits de antes da árvore); o triângulo pela árvore de talentos (`arvore`, 10/12: os pontos de cada nível gastos como os bichinhos de verdade, `tree_kit`, nos níveis 60, 120, 200 e 400 com os itens de cada faixa) | `uv run python scripts/arena_balance.py [royale]` |
| A árvore de talentos: o saldo, o triângulo, a mistura e a diferença para a oferta antiga. `--equipamento 1920` repete a bateria com épicos | `uv run python scripts/bichinho_talentos.py --regra arvore --arena --niveis 60,120,240` |
| A economia de cada conta (moedas, pó, pedra, cristal, néctar, baú, recorde) | `uv run python scripts/economia_bichinho.py` |
| **Os ponteiros da economia** (moedas, pó e cristal desde 23/11/2026; os itens desde 24/11): o que entrou e saiu por origem, a razão saída/entrada, o estoque e os dias de estoque no ritmo de gasto; conta por conta e dia a dia. Toda torneira ou ralo novo desses três anota a origem (`src` do `petgear.give`/`take`/`flow`); a origem "outro" é um nome que falta. **O item tem origem** (24/11): entra por `chefao`, `subida` e `muro` (a defesa andando num nível de chefão, num comum, e parada no muro), `covil`, `pipeline`, `ferreiro`, `aposta`; sai por `desmanche:<origem>` (que paga as moedas e o pó com a origem do item), `combustivel`, `cubo` e `partiu`. Os itens de antes de 24/11 ficam como `defesa`. **O baú cheio paga moedas e pó** (24/11, a sugestão #19): o desmanche automático rende o mesmo que o manual; o comum ou incomum novo é desmontado na hora, e o raro ou melhor desmonta o pior comum fora de uso e entra (`petgear.add`, com o `state` de quem recebe). **Desde 08/12 (a sugestão #49)** o novo tira o lugar do pior guardado de raridade menor (fora de uso, sem refino e que não é relíquia: `petgear.spare_for`), e o que virou pó vai pelo nome ao boletim da hora (`scrapped`, `dusted`) e ao baú do lugar (`dusted`); o lendário da Rainha entra mesmo cheio, como o da Reunião | `uv run python scripts/bichinho_fluxo.py [--dias 30] [--res itens] [--conta 1] [--dia 2026-11-23] [--contas] [--diario]` |
| Os marcos da vida: quais saíram e em que dia da vida (para o ovo da despedida) | `uv run python scripts/bichinho_objetivos.py` |
| O que cai em cada lugar e se vale rodar pelos lugares (o farm com alvo, o combustível do elevar) | `uv run python scripts/bichinho_drops.py --favor .5,.75` |
| A experiência do covil (09/12/2026): quanto da experiência de cada conta veio do covil na semana, na regra de hoje, na A (o teto do X) e na B (o teto e só o grau novo), e a conversão da vida de cada bichinho (o nível, as forças, os talentos e o teto do item) | `uv run python scripts/bichinho_xp_covil.py [--de AAAA-MM-DD --ate AAAA-MM-DD]` |
| O Elixir do molde nos bichinhos de verdade: o investido, os treinos que ele devolve e o que dá tudo na força que mais rende e na que menos rende | `uv run python scripts/bichinho_molde.py` |
| O pó de forja: o que entra (o covil, o desmanche) e o que o elevar, o refino e o refazer tiram | `uv run python scripts/bichinho_po.py [--passo 10] [--raridade lendario]` |
| O dano de cada canal (golpe, poder, fogo) e o muro com monstrinhos protegidos (golpe, poder, o próprio elemento; a parte da leva, a rampa, a vida) | `uv run python scripts/bichinho_imunes.py [--de 1000 --fator 0 --cada 0 --vida 600]` |
| As expedições: o uso, e a Ilha contra subir a defesa, segurar o muro e dormir, e o dia inteiro em cada regra | `uv run python scripts/bichinho_expedicoes.py` |
| As expedições dos moradores: o destino de cada volta, a força de cada morador, as salas que o guardião seguraria e o dia com uma vaga por destino (as sugestões #7 e #8) | `uv run python scripts/bichinho_expedicoes.py --moradores` |
| O saque no muro (a sugestão #17): quem está parado no muro, se o muro caiu num chefão, o teto e o nível do saque; o dia no muro (itens, épicos, pó e experiência) hoje, com o chefão que volta e subindo | `uv run python scripts/bichinho_saque.py [--volta 8]` |
| O crítico e os tetos de cada build (o pedido do dono de 23/11): o crítico bruto de quem joga e os tetos em que encosta, a curva por faixas (`soft`), o triângulo em cada regra (o crítico do golpe, o do poder, a guarda e os espinhos, o piso do poder, o quanto o poder passa pelo tanque), os ativos de verdade um contra o outro, o muro e o covil | `uv run python scripts/bichinho_critico.py uso curva arena reais muro [--regras teto,dono,dono+arc_10]` |
| A Reunião solta, com o motor do jogo (`petreunion.fight`, 03/12/2026): a sala de uma Reunião (nivelada, com o foco de cada conta) contra o trio da próxima ou o daquela, rodada a rodada; o foco do dia, todos no Automático e as seis ordens; as quedas, a parte do dano, o maior golpe, a cura, os puxados pelo Escudo, as crias (quanto vivem, quem as derruba, a ninhada de pé) e o combo dos irmãos. Com `--calibrar`, o `HP_UNIT` que dá `--minutos`; com `--salas`, a ninhada na sala grande e na pequena (`docs/bichinho-chefoes-luta.md`) | `uv run python scripts/bichinho_reuniao_livre.py [--trio proxima\|sala] [--calibrar --minutos 120] [--ordens] [--salas]` |
| Os moradores no chefão de evento (o Berrante do rancho, 09/12/2026; o dono escolheu a parte própria dentro da regra da multidão): a força de cada morador contra a do ativo na luta nivelada, e os pontos da conta, de cada outro bichinho e do time com 0, 3 e 6 bichinhos de outras contas, em três regras (o morador somado na conta; como parte própria dentro da regra da multidão; como parte própria fora dela) | `uv run python scripts/bichinho_berrante_rancho.py [--max 3] [--outros 0 3 6]` |
| A participação nos chefões (21/12/2026): a parte de cada build (golpe, arcano, tanque, suporte e o tanque que não bate) em salas de quatro a dez, na Reunião e no evento, com a v2 ligada e desligada, antes e depois; e a terça de 08/12 refeita, com o total pago (as moedas, o pó e os fragmentos) antes e depois | `uv run python scripts/bichinho_reuniao_parte.py [--ctx evento\|terca] [--niveis 120,400] [--v2 sim\|nao]` |
| A Rainha na Reunião (11/12/2026): o prêmio da fase 2 conta por conta (o pó de um irmão pela parte média da última Reunião, as moedas, os fragmentos e o cristal) contra o pó e o cristal da semana, e o ovo da Reunião antes e depois de chocado | `uv run python scripts/bichinho_rainha_reuniao.py [caminho/do.db]` |
| Os prêmios dos chefões contra a renda de cada conta (09/12/2026, `docs/bichinho-premios-chefoes.md`): o baú da Reunião em dias de pó e de moedas e as opções (o pó pelo grau, a rara de cada irmão), o que quem ajuda no covil ganha (os fragmentos sem a relíquia e o pó da opção) e o caminho até a Rainha (os fragmentos que faltam, as semanas, o prêmio contra um chamado) | `uv run python scripts/bichinho_premios_chefoes.py [--so reuniao|ajuda|rainha] [--po-k .5] [--piso .1 --k .4]` |
| O cerco dos chefões saiu (14/12/2026): as réguas que mediam no cerco (a luta de antes da luta solta: o chefão parado no meio do lugar e o time batendo dos postos) saíram com ele, e o commit da saída as tem: o golpe que tira vida e quem cada chefão pune (`bichinho_chefao_golpe.py`, `bichinho_chefao_builds.py`), o momento (`bichinho_chefao_luta.py`), o evento na luta solta contra o cerco (`bichinho_evento_solto.py`), a Reunião no cerco (`bichinho_reuniao.py`, `bichinho_reuniao_luta.py`), o covil no cerco (`bichinho_covil.py`), a chance do combo, a parte de cada conta, o Berrante, o sorteio, a dificuldade e a escala do evento. A régua dos chefões agora é a da luta solta: `bichinho_chefoes_habilidades.py` (e os alvos), `bichinho_reuniao_livre.py`, `bichinho_chefoes_arena.py` e `bichinho_covil_grau.py` | — |
| O covil pelo grau (14/12/2026, o pacote 3 do motor único): a beira de cada bichinho em cada chefão (o grau mais alto que cai sozinho na hora), a luta inteira nela e um grau acima (as rodadas e as quedas por rodada), com o motor do jogo (`petlive._member`, `petreunion.fight`, `petlive.free_points`); roda no código de qualquer pasta (`--codigo`), e `comparar` põe o antes e o depois lado a lado (a beira, as rodadas no mesmo grau, as quedas na mesma faixa, por trilha e por chefão); `--constantes` experimenta os números do grau. A régua de 07/12 (`bichinho_covil_solto.py`, o cerco contra a solta) e a do degrau de 08/12 (`bichinho_covil_degrau.py`) saíram com a força do covil: o commit da saída as tem | `uv run python scripts/bichinho_covil_grau.py beira --salvar ANTES.json --codigo PASTA`; `... beira --graus ANTES.json --salvar DEPOIS.json`; `... comparar ANTES.json DEPOIS.json` |
| Os chefões de todos na escala da Arena (08/12/2026, a opção A): a ficha de cada bichinho nivelado e de verdade, o chefão de evento (a sala de todos e cada um sozinho, a parte e as quedas), a Reunião (hoje, a côncava, a A e a A côncava, com a estabilidade: sem a conta mais forte e com ela em dobro) e a Rainha (os times pelas contas mais fortes, o golpe de tamanho fixo e a vida que deixa as três mais fortes no limiar) | `uv run python scripts/bichinho_chefoes_arena.py --banco ~/cardline/data/cardline.db [--so ficha,evento,reuniao,rainha] [--golpe 1,3,10,30] [--multidao]` |
| O guardião de cada destino pela meta do dono (o golpe por segundo de cada bichinho com os melhores itens da conta e as salas em cada calibração; a sugestão #11) | `uv run python scripts/bichinho_expedicoes.py --guardiao` |
| O guardião de antes e o de agora (a sugestão #48): quantas trouxinhas passaram de verdade e, para cada morador com os itens que veste, as salas e o quanto do prêmio do fim | `uv run python scripts/bichinho_expedicoes.py --guardiao-salas` |
| A arena como lugar: o uso das rodadas e da liga, a hora na arena contra a defesa e o ofício, e quem venceria as rodadas entre os bichinhos de verdade (a sugestão #11) | `uv run python scripts/bichinho_arena.py [--rodadas 200] [--itens] [--pontos]` (o morador vestido; os pontos por abate, ajuda, time e último em pé) |
| A fusão: quantas fusões levam do comum ao lendário (a média, o p10 e o p90, os fragmentos, as fusões por degrau e o "+" no fim) | `uv run python scripts/bichinho_fusao.py` |
| O rodízio: as trocas, o morar, o tirar e a Arena de cada conta, o vai e vem (o morador que vira o ativo e volta em minutos) e os toques com a troca de lugar (a sugestão #44) | `uv run python scripts/bichinho_rodizio.py [--dias 14]` |
| Quem vai para o salão e por onde (solto, aposentado, morto, fundido; as rajadas de soltar), a reserva e os moradores de hoje e o que cada um deixaria ao sair, hoje e pelo que viveu (a sugestão #10) | `uv run python scripts/bichinho_salao.py [--niveis 1,10,20,50]` |
| Os únicos (os lendários): o espelho (cada um contra o mesmo bichinho sem o efeito), o triângulo dos jeitos com cada um (a build que vira), o muro no lugar do elemento e o arcano de longe (os talentos de alcance com o Cachecol de Musgo) | `uv run python scripts/bichinho_unicos.py [--so arena\|triangulo\|muro\|longe] [--cruzado]` |
| O refino com as pedras: as tentativas, o pó e as pedras do +A ao +B, com e sem a pedra contra a volta (do +16 em diante, o + de destino em pedras, desde 05/12) | `uv run python scripts/bichinho_refino.py [--de 5] [--ate 15] [--raridade lendario]`; `--real` compara as tentativas gravadas (`pet_forge`) com a chance |
| A pedra do lendário: as tentativas, os cristais, as comidas e as pedras até um elemento escolhido, com e sem a proteção, e a chance de partir antes | `uv run python scripts/bichinho_pedra.py` |
| A vida da arena pelo Poder dos itens (10/12/2026, `petarena.LIFE_BANDS`): a Arena refeita com os bichinhos de verdade em cada forma das faixas, com quanto dura uma vida e o primeiro que cai (a meta: de 20 a 30 s). Os bichinhos de forças muito diferentes juntos não servem para calibrar (o topo derruba os outros no primeiro segundo) | `uv run python scripts/bichinho_curvas.py vida --pets 90,178,112,113,114,179 --faixas "1e6:1;30:1,1e6:3"` |
| O ritmo e o alcance pelo foco e pelas faixas (10/12/2026): para cada bichinho de nível 30+ e cada build da bateria nos níveis 60, 200 e 490, a média das forças, a parte da velocidade e da destreza, o talento, o ritmo e o alcance na arena e na defesa, e o dano contra o do golpe forte. Mede a árvore em que roda: o antes é a cópia publicada | `uv run python scripts/bichinho_curvas.py faixas` |
| Os motores da luta lado a lado (09/12/2026, o motor único): o mesmo bichinho na defesa, na arena e no Apito, no evento e no covil (nivelado) e na Reunião e na Rainha (o golpe, o poder, o ritmo, o crítico, o alcance, a vida e a força do covil), e as regras que mudam de um motor para outro. É o "antes" da execução em paralelo. `paralelo` (10/12): o lutador único contra os três, campo a campo, em todos os bichinhos vivos e em cada contexto, com o tempo de cada um. `refaz` (14/12, a etapa 2): as mesmas lutas pelos dois motores, com as mesmas sortes; as duas saíram com os motores de antes (14/12) | `uv run python scripts/bichinho_motores.py [regras] [fichas] [--pet N]` |
| A matriz completa da arena (11/12/2026, o pedido do dono antes da garra): as 3 builds em cada elemento (os seis e o sem elemento) contra todas, nos níveis da régua, com o triângulo pela média das 49 combinações de elemento, a força de cada célula e as combinações viradas; a personalidade (cada traço e a rede aprendida, sozinhos, contra o gêmeo neutro) e os jeitos (cada personalidade em cada build contra as três builds, nos sete elementos). Os números ficam em JSON (`data/regua/`). `--treino natural` põe cada arquétipo no treino dele (o tanque na vida e na defesa, o golpe forte, veloz ou atirador, o arcano sábio); `--garra antiga` mede com a garra de antes da garra no ritmo do centro (11/12/2026, `petpower.GARRA_CENTRO`; `docs/bichinho-garra-relogio.md`); `reais --pets` e `chefoes --pets` medem os bichinhos de verdade nos duelos, na arena contínua com todos e contra os doze chefões; `dominantes --ler ARQ` aplica o critério do dono a uma rodada gravada | `uv run python scripts/bichinho_matriz.py [matriz] [personalidade] [jeitos] [dominantes] [--lutas 40] [--niveis 120,400] [--treino natural] [--garra antiga] [reais|chefoes --pets 72,163] [--grades] [--saida ARQ]` |
| A revisão do checklist do motor único (10/12/2026, o pedido do dono: revisar ao fim de cada etapa): cada item contra a meta (o lutador contra os três, o triângulo pela árvore em cada faixa com a meta do nível, o golpe veloz, o atirador, as escolhas que dominavam, quanto dura uma vida), em uns 45 s; os alvos dos chefões, a tabela dos talentos (cada um fechando primeiro, contra os outros dois arquétipos, e quem o tem) e o galho inteiro do 400 sem cada talento (`sem`) só pedindo; `--mexe TALENTO.CAMPO=VALOR` dá o depois de uma proposta com a mesma régua (`=-` tira o efeito), `--ordem GALHO=t1,t2,...` a ordem em que o galho gasta os pontos, `--unico GALHO=CHAVE` o lendário único vestido nas faixas de lendários e `--niveis 200,400` só essas faixas (no triângulo e nos talentos). Desde 11/12 o triângulo e os talentos medem nos seis elementos (`--elemento todos`, o padrão: a média, cada elemento na linha de baixo, as lutas divididas e cada elemento com as suas sementes; `--elemento mare` é a régua de antes), e o arcano gasta os pontos que sobram no talento do elemento dele | `uv run python scripts/bichinho_checklist.py [triangulo] [golpe] [chefoes] [talentos] [sem] [--mexe ponta_lanca.pierce=0.25] [--unico golpe=oculos_grifo] [--elemento rocha]` |
| O motor único no jogo de verdade (10/12/2026, o dono: "ver se ele tem as métricas e conseguimos distinguir da forma atual"): por entrada (a defesa, a arena, os chefões), quem respondeu, quantas fichas o paralelo conferiu e quantas diferiram (e em que campo), os erros e o tempo de cada motor na mesma ficha; e as rodadas, as lutas de chefão e os ciclos da arena de cada motor. `--motor` deixa as partes da defesa, das builds e do carregar só com um motor | `uv run python scripts/bichinho_painel.py --parte motor` (`--motor antigo`) |
| As curvas das forças (a sugestão #53): o que cada força vira na arena e na defesa (o menor, a mediana e o maior, e os tetos da defesa) e o quanto ela rende ao dobrar e ao dobrar de novo (a curva: 3 é linear; acima de 3, cada ponto vale mais que o anterior) | `uv run python scripts/bichinho_curvas.py [uso] [dobra] [--pet N]` |
| Os prêmios dos chefões como o jogo de verdade os paga (21/12/2026, a revisão dos PRs #10, #18, #20 e #21): pelas arcas dos últimos dias, quantos chamados do covil sobem um grau novo, repetem ou ajudam, a parte do dano de quem chama, e o pó e as chances da semana pela regra da main e de cada proposta; no chefão de evento, quantas contas batem e as moedas pela regra de hoje e pelo recorde no lugar. Existe porque a régua da economia da esteira joga uma conta de referência que chama o covil uma vez por dia, e no jogo de verdade o covil é a maior torneira do pó | `uv run python scripts/bichinho_premios_reais.py --dias 7` (com o `PYTHONPATH` do ramo da proposta para a regra dela) |
| O ganho por fase nos bichinhos que já existem (21/12/2026, o PR #16): pelo ritmo das fotos do dia, o que os próximos 30 dias dariam nas forças pela regra de antes e pela de agora, e a diferença que fica para sempre entre quem passou do 200 e do 400 antes da regra e quem chega depois | `uv run python scripts/bichinho_ganho_por_fase.py --dias 30` |
| A caixa de sugestões: a lista (só lendo) e a troca do status pela rota da página | `uv run python scripts/sugestoes.py [--decidir N --status S --resposta "…"]` |

O muro e a economia leem o banco de produção só para ler (`mode=ro`). A curva de uma temporada inteira (o `curva.py` de
`docs/balanceamento-bichinho.md`) ficou fora do git e se perdeu: se precisar dela de novo, entre no repositório como
`scripts/`, não no scratchpad.

**As contas de bolso:**
- **O muro anda no logaritmo da força:** a vida dos monstrinhos cresce 7,5% por nível (`petdefense.GROWTH`), então +10%
  de dano vale perto de 1,3 nível, e o dobro, perto de 10. Medido em 18/11/2026 no bichinho do administrador (nível
  100, no Pico): muro 1.248; sem os itens, 70; sem os talentos, 1.216; com as forças vezes 2, 1.259. O item, que
  multiplica o poder, manda no muro; a força treinada pesa pouco nele. Mudança de equilíbrio na defesa se mede em
  níveis de muro, não em porcentagem de força.
- **O item que dá a escolha entre X e Y custa mais que X mais Y** (a curva de custo de Schreiber).
- **A roda dos elementos e o triângulo das builds são intransitivos:** nenhum lado passa de uns 70 a 78% contra o
  fraco, e os iguais ficam perto de 50% (as metas em `scripts/arena_balance.py`). Bônus que vale para todos os lados
  quebra a roda (foi o que o arcano fez na arena).

## 9. As lacunas conhecidas (17/11/2026)

**Conferir em 20/12/2026:** a troca de alvo da #54, pelos bloqueios, rodadas vencidas e prêmios da Defesa perto do muro. Veja [a sugestão #54](bichinho-sugestoes/54-troca-de-alvo.md).

De `docs/bichinho-longo-prazo.md` e `docs/decisoes.md`, ainda abertas:
- **O conteúdo de cada fase e de cada jogador** (o dono, 14/12/2026: "conteúdos variados feito pra todo tipo de jogador do
  early ao late game", com a trava "a força conta em todo lugar"). Medido na Noite de 12/12 (as reprises dos 40 ciclos, a
  vida de cada um de entrar ou voltar até cair): os do topo vivem 33 s (#72) e 75 s (#163), o do meio 14 s (#105), e os
  tanques dos níveis 75 a 135, 3 s (#178) e 1,2 s (#179), caindo 447 e 260 vezes. A diferença de força aparece, como a trava
  quer; o que falta medir é o que a Noite e cada sistema dão de objetivo a quem está no começo e no meio (a parte, a presença,
  a aliança contra o mais forte, `petarena.pacts`), fase a fase, antes de propor. A régua: `bichinho_arena_dia.py` e o muro.
- **O teto do `float` na defesa** (14/12/2026). O poder dos itens (`petgear.power`) sobe 10^0,035 por nível de item com os
  seis vestidos, e a vida dos monstrinhos 1,075 por nível. Os dois passam de 1e308, o maior número do servidor, perto do
  nível 9.000 (de item e de defesa). Hoje o maior item vestido está no 5.450 e a sala mais alta no 4.330, parada desde 12/12.
  O primeiro sintoma já apareceu e foi corrigido: a parte de cada um no combo multiplicava o estouro (1e156) pelo poder
  (1e155) antes de dividir, e virava infinito. Isso dava 500 em `GET /api/pet/defense` em 13 de cada 400 salas. Antes do
  nível 9.000, a conta da defesa precisa ir para o logaritmo, como a arena já faz com o Poder dos itens (`item="log"`).
- **O calendário das cartas** (uma espécie ou um chefão por set lançado): o conteúdo que se renova sozinho.
- **A "sorte"** (o *magic find*): ficou de fora porque pedia uma força nova. Antes de criar, procure se uma força ou um
  recurso que existe faz o papel.
- **O painel da economia na página:** hoje só o script.
- **Os jeitos na arena (medido em 02/12/2026, `scripts/bichinho_unicos.py`):** sem único, o tanque vence o golpe em 98%
  das lutas, pelos espinhos (sem eles, o golpe vence 57%). O dono preferiu reequilibrar pelos únicos, e não pelas regras:
  o Óculos do Grifo leva o golpe a 36% contra o tanque. O Coração da Raiz Antiga (+38 contra o arcano) e a Medalha do
  Eclipse (+39 contra o tanque) são os únicos mais fortes, e ficam como estão. O alcance sozinho piora o arcano na arena
  (ele recua e bate de costas): o Olho de águia só vale com o Cachecol de Musgo. Em 11/12, a regra dos Óculos foi também
  para a árvore do golpe (a Ponta da Lança, abaixo), e a fresta não soma: com os dois, vale a maior.
- **A moeda:** perdeu o crescimento sem fim, mas ainda acumula. Os ralos dela ficam nos sistemas que existem. Em 19/11 a
  cápsula do rancho foi de 80 para 2.000 moedas (o ralo num sistema que existe: a coleção inteira no ★★★ pede ~900
  cápsulas, 1,8 milhão de moedas). **Conferir em 26/11:** o estoque das contas (`scripts/economia_bichinho.py`) e as
  cápsulas grátis guardadas (havia contas com 40 e 45 sem abrir). **Conferir em 26/11 também o giro:** os objetivos de
  girar (dia 1, semana 5, vida 250) são o ralo de moedas; a conta do que sai do sorteio está em
  `scripts/bichinho_objetivos.py --sorteio`, e o ovo da despedida com a troca, em `--ovo --troca seis=girar`.
- **A escalação da Noite** (09/12/2026): conferir na primeira Noite com ela (`scripts/bichinho_arena_noite.py --premio` e `--minimo`) quantas contas escalaram, quantas não puderam ir e por quê (`night.why` no estado), se a soma passou do `LEGEND_MIN` (5.000) e se o piso (`FLOOR`) pagou acima da defesa de cada conta. A soma dos pontos cresce com a força das contas: rever o mínimo junto.
- **A Noite da Arena** (09/12/2026, `docs/decisoes.md`): nos 7 dias antes dela, as três contas mais fortes lutaram na Arena
  quase só com moradores (2.850 a 2.940 ciclos), e os ativos quase nunca (4, 10 e 478). **Conferir em 13/12 e 20/12** com
  `scripts/bichinho_arena_dia.py --dia AAAA-MM-DD` e `scripts/bichinho_arena_noite.py`: quantas contas puseram o ativo,
  quantas chegaram aos 10 ciclos, a parte de cada uma (na simulação, o #1 faz 175 pontos por ciclo e o 2º, 21: a parte do
  resto fica na base) e o pó da origem `noite` no `pet_flow`. Se a parte só pagar a base, a próxima dose é a curva da parte
  (a raiz dos pontos), não um prêmio novo.
- **O muro não mede mais o grau do covil** (07/12/2026, `scripts/bichinho_covil_solto.py`): a vida do grau é "18 rodadas de quem segura o muro no nível" (`SIEGE_K` 16, de 23/11), mas hoje a beira de cada bichinho ativo fica de 1 a 7 graus acima do grau do muro dele (cada grau é 37 vezes a vida): o dano no chefão cresceu com os itens e o muro não. A régua da luta solta do covil (`LAIR_*`) se mede pelo cerco, não pelo muro, então isso não mexe nela; mexer no `SIEGE_K` mudaria a vida de todos os graus (a trava). Decidir com o dono se o covil volta a se prender ao muro. O mesmo vale para a Rainha (o nível 3.270 é o do #12 de 23/11): no banco de hoje, os dois mais fortes passam dela num instante, nas duas lutas, e os outros precisam de 10¹³ a 10⁷⁷ vezes a força.
- **A força espalhada em mais de 100 ordens de grandeza** (08/12/2026, a análise da Rainha de outra sessão e o dono: "essa escala de grandeza quebra o jogo"; `docs/bichinho-chefoes-arena.md`): a força na régua da defesa cresce 1,088 vezes por nível de item, e os 9 ativos ficam de 10⁵ a 10¹²⁵. Feito em 08/12 (a opção A, "1 em ambos"): a Reunião e a Rainha lutam com os bichinhos de verdade na escala da Arena, pela conta côncava do evento (na Reunião dentro da luta, `petreunion.tame`; na Rainha somada, `petlair.QUEEN_REF`), e a Rainha bate do jeito que ela é (`QUEEN_MID`). O evento e o covil ficam. **Conferir na Reunião de 08/12 e na próxima Rainha:** o tempo, as partes e as quedas (`scripts/bichinho_reuniao_luta.py`, `scripts/bichinho_chefoes_arena.py`).
- **O degrau do covil era maior que a luta** (08/12/2026, o dono: "de um lvl pra outro você passa de derrotar o chefe rapidamente para não tirar nada de dano"; `docs/bichinho-covil-degrau.md`): um grau eram 50 níveis de defesa (37 vezes a vida), a faixa em que o chefão cai entre 3 e 60 min tem uns 45, e 93% dos chamados caíam em até 5 min. Feito em 08/12 (a decisão do dono, as três recomendações): o degrau de 10 níveis (4,5 graus de luta por bichinho), a conversão uma vez (5 × grau − 4), o prêmio pelo nível e o grau novo pagando 1/5; as repetidas da semana ficam coladas no melhor (`WINDOW` 2). **Conferir em 15/12:** `scripts/bichinho_covil_degrau.py --chamados --desde 2026-12-08` (a maior parte dos chamados do grau novo entre 3 e 60 min), o pó e os fragmentos (`scripts/bichinho_fluxo.py --res po`) e quanto tempo as repetidas da semana tomam.
- **Os chefões não desafiam os níveis altos** (18/11/2026): todo bichinho do nível 79 para cima vencia o covil no grau
  X. Resolvido no covil em 23/11 (os graus sem fim, do 600 em diante); o chefão de evento continua caindo sempre, com
  1,2 conta batendo. **Conferir em 30/11:** os graus vencidos por conta, os chamados que foram embora sem cair, o pó do
  covil (`scripts/bichinho_fluxo.py --res po`) e se a mecânica da semana deixou o de evento difícil demais.
- **O penhasco do muro** (19/11/2026): no topo, o dano cresce com o item no ritmo da vida dos monstrinhos, e o muro é
  um penhasco (o #12 passava tudo até o 1.751 e deixava 23 passarem no 1.752). Proteção que só divide o dano vale no
  máximo uns 19 níveis. O protegido (abaixo) não alisa o penhasco: cria um segundo muro, o das vidas. Alisar o primeiro
  é outra conversa.
- **O protegido está no ar** (19/11/2026, a ideia é do dono, e a regra do combo também): do 1000 em diante, uns da leva
  não sentem o próprio elemento, e o combo atravessa (`petdefense.PROTECTED`, `docs/bichinho-imunes.md`). Desde
  04/12/2026 o combo sai em 35% das vezes, também no protegido: o time de um elemento só segura menos (a trava "O combo
  sai às vezes"). **Conferir em
  26/11:** se as contas do topo passaram a defender com amigo, ter mais vida ou trocar de lugar; e o selo no desenho, com
  o agente `bichinho-arte`.
- **O ovo da despedida** (19/11/2026): os objetivos e a despedida nova estão no ar; quantos marcos da vida pedem o ovo
  se decide com a medida (`scripts/bichinho_objetivos.py`), como o dono pediu.
- **O covil é a torneira grande do pó** (19/11/2026): 12 chefões × 20 de pó por grau, na primeira vitória da semana,
  dão 3.600 de pó por semana a quem vence até o grau V. O elevar ficou mais caro (`petgear.ELEVATE_STEP`, e o peso do nível de chegada, `ELEVATE_SCALE`); se o pó
  ainda sobrar, a próxima dose é o prêmio do covil (`petlair.prize`), não um ralo novo.
  Em 19/11 à noite o elevar ficou mais caro de novo: o peso do nível de chegada sem teto (no 1.560, 4,9) e as moedas
  pelo preço do ferreiro (`petgear.price`), com o desconto da raridade (`ELEVATE_RARITY`: o lendário paga
  tudo, o épico 75%, o resto a metade). Acompanhar o teto com as seis épicas passa do covil: escolhe-se quais
  elevar. E fechou-se uma torneira escondida: o desmanche do item refinado dava mais pó que o refino custava; agora
  devolve a metade do pó do refino (`petgear.REFINE_REFUND`).
- **As expedições passaram para os moradores** (20/11/2026, a sugestão #1 da caixa e as ideias do dono,
  `docs/bichinho-sugestoes/1-expedicoes.md`): só 4 tinham voltado em nove dias, porque a viagem do ativo disputava com a
  subida da defesa (3,5 vezes a experiência, 15 vezes as cápsulas) e com o sono. Agora viaja um morador por vez, sem
  energia e sem equipamento, e a Ilha traz o cristal e o ovo selvagem. **Conferir em 27/11:** o uso, os cristais e os
  ovos que entraram (`scripts/bichinho_expedicoes.py`), e se o cristal ficou fácil (a dose é a chance da Ilha). E, se
  nenhum bichinho ativo ficou com uma viagem da regra de antes, tirar o estado "na expedição" do ativo (as travas no
  cuidado, no treino, no sono, na defesa e na arena, e o `pet._trip_back`): é o que a mudança prometeu simplificar.
- **Conferir em 26/11 (uma semana do combustível do mesmo tipo e do teto do item):** o pó que sobra, por elevar menos
  (`scripts/economia_bichinho.py`), e se as contas passaram a ter recorde em mais de um lugar.

- **A luta da arena no topo é de um golpe** (23/11/2026, medido para a sugestão #11, `scripts/bichinho_arena.py`): entre os
  ativos de verdade, com o equipamento, a rodada acaba em 0 a 2 s, e o mais forte vence de 92% a 100%. As metas da arena
  (o duelo de 20 a 30 s) foram medidas nos níveis 30 e 60, com bichinhos de mentira. Mexer nisso pede a validação forte.

- **O muro rende pouco e não conta** (23/11/2026, as sugestões #17, #12 e #14, `docs/bichinho-sugestoes/17-muro-covil.md`):
  parado no muro, 3,5 itens por dia, 0,06 épico e nenhuma experiência, contra 86 itens e 5,3 épicos subindo. O texto do
  cartão (que dizia "a cada dez rodadas") foi corrigido. A proposta, o chefão que volta no muro, espera o dono; o covil
  segue na proposta dos graus além do X.
- **Os chefões eram saco de pancada** (23/11/2026, o pedido do dono, `docs/bichinho-chefoes-momentos.md`): o ataque tirava
  de 0% a 18% do dano do time. Desde 23/11 cada chefão do lugar tem um momento (`petdefense.MOMENTS`) com a resposta dele
  (o jokenpô das builds, de propósito): sem ela, de 20% a 49% a menos. **Conferir em 30/11:** os chamados que foram embora
  sem cair por chefão, e se alguma resposta ninguém tem (a régua: `scripts/bichinho_chefao_luta.py`).
- **O poder dos chefões fazia pouca diferença** (30/11/2026, o dono: "eles precisam atacar, tirar vida dos personagens, fazer eles
  darem respawn", `docs/bichinho-chefoes-golpe.md`): o momento só atordoava, cegava ou deixava lento, e ninguém caía. Desde
  30/11 o chefão de evento e o chamado tiram vida (o poder da Rainha, recontextualizado): no covil, sozinho na beira, o de
  golpe e o de arcano perdem de 4 a 8 níveis do muro, e o tanque, 3 (um grau são 50); no evento, o trio com o tanque passou
  de melhor em 3 para 7 dos 12 chefões; sozinho no covil, o golpe de 2 para 4. A defesa de dez em dez fica como está.
- **O Kraken é o anti-golpe** (02/12/2026, o dono: "a ideia é deixar o kraken anti golpe, por isso a tinta faz eles
  errar mais e onda diminui a velocidade de ataque"). Sem peça nova (degrau 2, ligar o que existe), tudo nele pega o golpe
  e deixa o poder passar: a tinta de sempre (`blind`) com a força por chefão (`BOSS_TUNE["kraken"]["ink"]`: erra 75% do
  golpe por 4 s; o poder e o combo não erram); o empurrão da onda (`push`: desde 03/12, a onda joga todos para fora do
  posto, e por 1 s, até voltarem, ninguém bate nem carrega o poder; mais que isso pune as três builds igual; o Golpe firme
  que quebra a onda segura); o enroscado é a peça da Nevasca só no golpe
  (`drag`: o golpe na metade do ritmo por 4 s, o poder no ritmo de sempre; cada posto guarda o seu ritmo, `slowk`, o que
  também corrige a Nevasca de um irmão de fora na Reunião); e a Nuvem de tinta deixa passar metade do poder (era nada).
  O que cada build perde sozinha no evento (`scripts/bichinho_chefao_builds.py`): era tanque 28%, golpe 40%, arcano 33%;
  agora 40%, 46% e 33% (oito sementes; na fase 3, 60%, 63% e 56%). Com os três mais fortes do banco, 29% → 43% sozinho
  e 24% → 35% no trio. Um primeiro corte no
  mesmo dia (o empurrão como atordoar, a lentidão no poder também) punia as três builds igual (46/46/44%) e saiu. O golpe
  que erra continua dando garra (03/12, a pergunta do dono): sem ela, o golpe quase não muda (46% → 47%), o arcano nada (o
  poder dele sai a cada golpe) e o tanque perde mais (41% → 45%); a chave fica em `petdefense.INK_GARRA`/`MISS_GARRA`. A
  defesa de dez em dez fica como está.
- **O covil tinha o chefão fora do alcance** (23/11/2026, a sugestão #14, `docs/bichinho-sugestoes/14-covil.md`): a luta de
  90 s no meio saiu no mesmo dia. O covil chama o chefão de evento, que bate de longe e cai nas rodadas da defesa.
- **A parte no chefão é a do time** (24/11/2026, a sugestão #13, `docs/bichinho-sugestoes/13-combo-parte.md`): cada conta
  grava no chefão de evento o dano do time inteiro (o dela e o de até três vizinhos), então as partes saem iguais (50% / 50%
  contra 97% / 3% de verdade) e o chefão sente o time uma vez por conta (2,9× com três). A proposta, a parte de cada um
  sem mexer na vida, espera o dono.

- **Os talentos acabam e as builds ficam iguais** (25/11/2026, o dono; `docs/bichinho-talentos.md`): a oferta antiga
  esgotava uma build do 90 ao 120 e fazia os três arquétipos convergirem no 285. A árvore limita o saldo a 18, deixa
  investir em qualquer trilha e cobra dois nós de atributo para percorrer os cinco graus. A migração devolve o saldo
  de quem já jogava, e o primeiro refazer da árvore era gratuito (até 14/12/2026: hoje, o Elixir do esquecimento).

- **O rodízio desmontava o resto** (07/12/2026, a sugestão #44, `docs/bichinho-sugestoes/44-rodizio.md`): feito em
  07/12 (a ficha sem trocar, a troca de lugar com custo, as cotas da conta, a reserva para a Arena num toque). **Conferir
  em 14/12** com `scripts/bichinho_rodizio.py`: o vai e vem deve cair perto de zero, e as moedas da origem `troca` no
  `pet_flow` dizem se o custo morde (um ralo pequeno é o esperado).

- **O baú cheio (08/12/2026, a sugestão #49):** o item novo tira o lugar do pior guardado de raridade menor, e o que
  virou pó aparece pelo nome no boletim e no baú do lugar. Antes, com o baú cheio de raros (5 das 11 contas com itens),
  o épico e o lendário novos viravam pó (22 desde 01/12, só na defesa). **Conferir em 15/12:** os épicos e lendários
  guardados nas contas cheias, o pó do desmanche (`bichinho_fluxo.py --res po`) e se alguém reclama de um raro de
  conjunto que saiu (a resposta guardada é o cadeado, a opção C de `bichinho-sugestoes/49-bau-cheio.md`).

- **O guardião da expedição era parede** (08/12/2026, a sugestão #48, `docs/bichinho-sugestoes/48-guardiao.md`): as
  salas em vezes e o requisito no cartão (as duas faixas, `trips[].guard.need` e `hold`: Trilha 20/60, Ruínas
  100/900, Ilha 482/13.000; e a força de cada morador na ficha dele, a pergunta do dono). **Conferir em 15/12** com `scripts/bichinho_expedicoes.py --guardiao-salas`:
  as trouxinhas que passam por destino (a Trilha, a maioria; a Ilha, raras) e o pó e os cristais a mais no `pet_flow`
  (origem `expedicao`).

- **Três motores de luta** (09/12/2026, `docs/bichinho-motor-unico.md`): a direção aprovada, as etapas 1 a 3 sem mudar o
  jogo (o lutador único com diferença zero) e a 4 em diante uma decisão por vez (o crítico, o segundo elemento e o efeito do
  elemento nos chefões; o item em logaritmo na defesa por último, com a conversão). **A rodada de 10/12** (a seção 9 de lá):
  a cadência, o ritmo, o alcance, a defesa fora da vida e a lentidão já convergiram sem o lutador único; faltam o crítico
  (três contas), a roda, o acerto, o golpe e o poder, o item (de 89% a 99,9% do muro) e o covil. **A etapa 1 está feita**
  (10/12): o lutador único (`cardline/petfighter.py`) nasce ao lado dos três, com um perfil por motor (cada campo que difere
  é uma decisão a convergir), e reproduz os três com diferença zero. **A troca e o paralelo** (10/12, antes da etapa 2, o
  pedido do dono de ter as métricas e distinguir o novo do de hoje): as três entradas (`petdefense.fighter`,
  `petarena.fighter`, `petreunion.brawler`) passaram por `petfighter.route` (de 10 a 14/12/2026: o paralelo de quatro dias com zero fichas diferentes e as lutas refeitas iguais), e desde 14/12 chamam o lutador direto, com os motores de antes fora (a regra: o número do bichinho na luta só no `petfighter`; o que muda por contexto é campo do perfil); antes, o outro motor conferia ao lado no jogo de verdade, e tudo vai para as métricas (`pet_stats`, área `motor`;
  cada rodada, luta de chefão e ciclo da arena leva o `motor`). **O pacote 1** (15/12/2026, o dono: "Ok"): o bichinho contra o
  chefão segue a regra da arena (o crítico pelas faixas e o que atravessa, a guarda sem teto, o segundo elemento, o acerto em
  `petarena.aim`, a sorte e o poder no lugar do golpe), com a vida de cada contexto compensando o tempo de queda; o efeito do
  elemento no poder e o golpe que erra enchendo a garra ficam para o dono. **O checklist** (a seção 10 de lá, o pedido do dono): os
  itens até o motor único e o triângulo fechados, revistos ao fim de cada etapa com `scripts/bichinho_checklist.py`; a meta
  do triângulo é de 65% a 80% no 400 (o dono) e mais larga antes (50–85% no 60, 55–85% no 120, 60–85% no 200).
- **As curvas das forças** (a sugestão #53, `docs/bichinho-sugestoes/53-curvas.md`): a lentidão em volta, na defesa, usa as
  faixas do crítico desde 10/12/2026 (`petpower.slow`; `petpower.band` é a curva de toda fração que cresce com as forças).
  A defesa fora da vida (a única força que acelerava) está no ar desde 10/12. **O ritmo e o alcance pelo foco** (10/12): passada
  a média 400 das forças, o ritmo segue a parte da velocidade (`petpower.focus_k`), com as faixas e o teto que ninguém alcança
  (`RATE_BANDS`, `REACH_BANDS`), e o que as faixas tiram vira força no golpe (`petpower.cadence`); o mesmo ritmo dos golpes
  nos três motores. **Conferir em 17/12:** o muro na Praça dos bichinhos com a lentidão acima de 50% (`bichinho_muro.py`), e
  a Arena de verdade do sábado com o ritmo novo (`bichinho_arena_dia.py`: quanto dura uma vida). **Aberto:** na Arena de verdade,
  uma vida dura 59 s (a meta é de 20 a 30), nos bichinhos do meio; o duelo do topo, 23 s. Depois da publicação do foco, 73 s
  (3 bichinhos, 69 ciclos, `bichinho_arena_dia.py --desde`); o duelo do topo, 26 s. Cortar a vida dos itens
  (`petarena.LIFE_BANDS`, a régua `bichinho_curvas.py vida`) acerta o meio e faz o topo evaporar de novo (7 s): pede outra
  regra (`docs/bichinho-sugestoes/53-curvas.md`).
- **O foco de cada força e a garra** (10/12/2026, `docs/bichinho-forcas-foco.md`): a velocidade serve a todas as builds
  (+17% a +22% de dano por +25%), porque a garra enche por golpe nos três motores; a destreza rende quase nada a qualquer
  build; o tanque e o arcano têm uma força só. As faixas no alcance e no ritmo estão no ar (pelo foco, acima); a garra pelo
  relógio virou a garra no ritmo do centro (11/12/2026, B' de `docs/bichinho-garra-relogio.md`: a velocidade não solta mais
  poderes, ela fica com o golpe); a defesa no golpe do tanque espera. O golpe veloz rende de 0,82 a 0,88 do golpe forte (era 0,87 a 0,93):
  a paridade dos dois golpes entra na rodada do triângulo.
- **O triângulo das builds no nível 60** (10/12/2026, depois do conserto da rajada da Arena): o arcano vence o golpe em 80%
  e o tanque em 98% (era 83%); o tanque vence o golpe em 89%. O triângulo pedido é tanque > golpe > arcano > tanque. A defesa
  no golpe do tanque (aprovada) leva o tanque contra o arcano a 9% (25%) ou 19% (50%), mas o tanque contra o golpe vai a 95%
  ou 98%: o golpe é a build fraca, e a rodada é dos talentos e das escolhas (`scripts/arena_balance.py build`). Em 10/12,
  depois do foco: 85%, 100% e 12% para o golpe contra o arcano. A régua `arena_balance.py triangulo` tira uma peça por vez:
  o arcano ganha com cinco peças de 20% a 38% (as maiores, as duas que adiantam o poder, a escolha Arcano e o Oráculo); as do
  golpe somam de 0% a 7% cada, e a Fúria atrapalha (sem ela, +15 pontos contra o arcano); contra o arcano, nenhuma peça do
  tanque muda o resultado. **Tudo isso com os kits de antes da árvore de talentos** (`BUILD_KITS`: seis escolhas no nível 60
  e cada talento repetido somando inteiro), que nenhum bichinho vivo tem. **Pela árvore** (10/12, `arena_balance.py arvore`,
  `tree_kit`: os pontos gastos como os bichinhos de verdade, com os itens de cada faixa), o triângulo muda de faixa em faixa:
  47%, 88% e 7% no nível 60 (tanque > golpe, golpe > arcano, arcano > tanque); 90%, 83% e 25% no 120; 100%, 23% e 90% no 200;
  100%, 68% e 77% no 400. Nenhuma faixa tem os três lados de 65% a 80%. O golpe veloz rende 0,81 do forte no 60 e 1,00 e 1,10
  no 200 e no 400. A revisão dos talentos com o dono (o checklist do motor único, item 5) parte da tabela de cada talento
  (`bichinho_checklist.py talentos`). **O tanque** (10/12, a proposta na seção 11 de `docs/bichinho-motor-unico.md`): quem
  segura o golpe em 100% no fim são os espinhos, que somam o talento e as escolhas (47% no 400) sem teto na arena. O dono
  recusou mexer nos espinhos (11/12) e pediu um talento do golpe: **a Ponta da Lança** (seção 12 do mesmo documento) virou a
  fresta dos Óculos do Grifo (o crítico atravessa a defesa, a guarda e os espinhos; 50% no grau V, abaixo dos 60% dos
  Óculos; não soma com eles). Com 320 lutas por par, o tanque contra o golpe foi de 45%, 86%, 96% e 99% para 45%, 84%, 79% e
  72% (no 60 a Lança ainda não tem ponto), e o 400 ficou em 72%, 82% e 67%: o golpe contra o arcano subiu 10 pontos (a fresta
  também passa pela defesa do arcano), dois acima da meta, para a revisão do arcano com a garra A. Na defesa, a Lança rende
  como o talento que troca (de 0 a +4 níveis no muro do #114). **O arcano** (11/12, o dono: "acho que arcano tá com talentos
  a menos"; a seção 13): os 82% eram a régua, que não tinha o talento do elemento do arcano (8 dos 80 pontos sem gastar no
  400); e a régua media só a maré, o melhor elemento do arcano. Nos seis elementos (960 lutas por par), com a Lança em 58% no
  grau V: 59%, 94% e 8% no 60; 81%, 75% e 32% no 120; 83%, 47% e 72% no 200; 76%, 72% e 49% no 400. Falta o arcano contra o
  tanque no fim (a Fresta Arcana, aprovada pelo dono e no ar: 76%, 70% e 73% no 400) e o arcano do começo e do meio (o
  Foco e o piso da garra, com a garra A).
- **O elemento pesa mais que a build na arena do fim** (11/12/2026, achado na régua dos seis elementos): com os mesmos
  talentos e os dois lados do mesmo elemento, o arcano vence o tanque em 82% na maré e em 29% na rocha (31% na folha); o
  tanque vence o golpe em 72% na maré e em 94% na rocha. A lentidão e o empurrão da maré são o jeito de manter o tanque
  longe; os talentos de elemento (a Maré cheia, a Raiz funda...) e o que o tanque tem contra o controle (a Retomada) entram
  na revisão dos talentos de elemento (o checklist do motor único, 5f).
- **A personalidade pesa como um talento na arena** (11/12/2026, a matriz, `docs/bichinho-motor-unico.md` seção 14): o
  Valente (de ±12 a ±20 pontos no 120), o Dorminhoco no máximo (até −18) e a rede aprendida (guardar: até −31 contra o
  arcano e +16 do tanque contra o golpe; cercar: até +21 no arcano). O Guloso, o Curioso, o Carinhoso e o Sensível ficam no
  ruído. No 400, o efeito cai para uns ±10. A garra A muda o cercar; a tabela é o antes dela.
- **Com o treino de cada um, o tanque domina o golpe no 400** (11/12/2026, a matriz com `--treino natural`): o tanque de
  vida e defesa vence o golpe forte, o veloz e o atirador por mais de 90%, com qualquer garra, e as sete combinações dele
  passam do limite de dominante. Com as forças iguais, não (75%). A ressalva: o golpe aparece em três treinos e pesa mais na
  conta da maioria. Nenhum tanque de verdade passa do 125 para conferir na Arena.
- **O tanque contra o tanque no 400 vai sempre até a areia fechar** (11/12/2026, a matriz): passa dos 60 s, e o elemento
  decide quem aguenta o fim (a folha e a rocha perdem de quase todos).
- **O Forte cobra o ritmo ou o alcance do golpe** (11/12/2026, achado na medida da Lança, de antes dela): o #114 (nível 127)
  sem o Ímpeto cai de 790 para 248 no muro do Forte, com qualquer talento no lugar, menos o Olho de águia. A régua da defesa
  por talento (o checklist do motor único, 5c) diz se é o chefão do Forte ou o lugar.

## 10. Como este mapa se mantém

- **Mecânica nova, aposentada ou fundida:** a tabela da seção 3 e a família da seção 4 mudam no mesmo commit.
- **Decisão nova do dono:** entra nas travas (seção 6), com a data e a frase dele.
- **O que foi desfeito:** entra nas voltas (seção 7).
- **Os números do topo:** são recontados com `scripts/bichinho_alavancas.py` sem argumentos.
- **A sugestão da caixa do rancho:** segue `docs/bichinho-sugestoes/README.md`. A análise fica em
  `docs/bichinho-sugestoes/`, e o que ela achar de lacuna entra na seção 9.

## As fontes

Lidas em 18/11/2026, para montar este mapa e o agente.

- **A profundidade antes da largura:**
  - [Mechanics: Depth Knows Best](https://www.gamedeveloper.com/design/mechanics---depth-knows-best): a largura se mede
    contando as mecânicas; a profundidade é aprender algo novo da mesma mecânica a cada encontro;
  - [How many mechanics should a game have?](https://gamedeveloper.com/design/how-many-mechanics-should-a-game-have-):
    o pulo do Mario serve para o buraco, o inimigo, o bloco e o item;
  - [Do you want your game to do everything or one thing very well?](https://www.gamedeveloper.com/design/do-you-want-your-game-to-do-everything-or-do-one-thing-very-well-)
    (Damion Schubert, BioWare): fazer um sistema muito bem já é difícil;
  - [Intro to Rational Game Design](https://jboger.substack.com/p/intro-to-rational-game-design): os parâmetros de uma
    mecânica dão variedade com menos mecânicas.
- **Explorar uma ideia antes de passar à próxima:** o método de quatro tempos dos níveis do Mario 3D World (apresentar,
  desenvolver, torcer, concluir; o kishōtenketsu), do
  [Game Maker's Toolkit](https://www.nintendolife.com/news/2015/03/video_nintendos_four_step_stage_design_is_why_you_love_super_mario_games_so_much).
- **O orçamento de complexidade:**
  - o [New World Order](https://mtg.wiki/page/New_World_Order) do Magic (Mark Rosewater): a complexidade tem lugar e
    limite, e a que passa do limite precisa de um motivo;
  - a [complexity creep](https://mtg.wiki/page/Complexity_creep) como o risco de todo jogo que cresce por anos.
- **Juntar em vez de empilhar:** as ligas do Path of Exile, que entram por uma temporada e depois voltam ao jogo
  retrabalhadas, fundidas ou só com as peças que deram certo
  ([guia do conteúdo fixo](https://outof.games/realms/pathofexile/guides/387-path-of-exile-core-content-guide/)).
- **O equilíbrio com método:**
  - Ian Schreiber, *Game Balance Concepts* e *Game Balance* (com Brenda Romero,
    [Routledge](https://www.routledge.com/Game-Balance/Schreiber-Romero/p/book/9781315156422)): o transitivo, com a curva
    de custo, e o intransitivo (a pedra-papel-tesoura, como a roda dos elementos e o triângulo das builds), com a matriz
    de resultados;
  - [notas do curso](https://bowling-bash.blogspot.com/2011/03/literature-game-balance-ch3-transitive.html): o item que
    dá a escolha entre X e Y custa mais que X mais Y;
  - Sid Meier, "um jogo é uma série de escolhas interessantes"
    ([GDC 2012](https://gamedeveloper.com/design/gdc-2012-sid-meier-on-how-to-see-games-as-sets-of-interesting-decisions)):
    a escolha óbvia não é escolha.
- **A economia em torneiras e ralos:**
  - os diagramas do [Machinations](https://machinations.io/articles/what-is-game-economy-design) (Joris Dormans e Ernest
    Adams, *Game Mechanics: Advanced Game Design*);
  - [Sinks & Faucets](https://medium.com/1kxnetwork/sinks-faucets-lessons-on-designing-effective-virtual-game-economies-c8daf6b88d05):
    sem ralo, o estoque cresce e a moeda perde o valor; ralo demais vira escassez e frustração; o jogador sempre acha a
    torneira mais fácil.
- **A matemática do idle:** Anthony Pecorella, *The Math of Idle Games*
  ([parte I](https://gamedeveloper.com/design/the-math-of-idle-games-part-i),
  [II](https://gamedeveloper.com/disciplines/the-math-of-idle-games-part-ii),
  [III](https://gamedeveloper.com/design/the-math-of-idle-games-part-iii)): o custo exponencial contra a produção
  polinomial e o *prestige* (aqui, a temporada e a herança).
- **Os laços e os arcos:** Daniel Cook (Lost Garden): o laço ensina com a repetição e o arco conta uma vez (o nascimento,
  a fase, a morte) ([notas](https://mechanicsofmagic.com/2022/05/04/sketchnote-loops-and-arcs-2/)).

A Reunião chamada pelo painel pode incluir a Rainha depois dos três, por opção da sessão: lá, a escolha marcada vale como a oferenda (sem relíquia e sem o prêmio de quem ofereceu). Sem ela, a janela termina com os irmãos e o ovo segue o prêmio normal.

### A Grande Ruptura

A [Grande Ruptura](bichinho-grande-ruptura.md) cruza a Defesa compartilhada com o nivelamento e a luta solta
dos chefões de evento. O relógio é comum às cinco frentes. A ordem de purificação muda o destino dos pulsos,
e o último mapa guarda o chefão corrompido. A agenda anuncia as frentes e o baú da Praça usa o pódio e o sorteio
já conhecidos da Noite da Arena.
