# A sugestão #48: o guardião da expedição é uma parede

> "HP dos chefes passa do dano do time: o covil LX expirou com 100% de HP e o Dragão levou 1h06 com 6 bichinhos. Sugiro
> teto de HP pelo dano do time presente, ou dano acumulado entre tentativas. O guardião de expedição é uma parede: o Yoto
> falhou 11 vezes no Ouriço com set completo e o jogo não diz o que resolve — mostre o requisito no guardião. Expliquem
> as regras na própria tela, não só no manual."

Chegou em 08/12/2026, com 1 gostei. O dono pediu esta análise só para a parte do guardião. O HP dos chefões é de outra
sessão.

## O resumo

O guardião não deixava ninguém passar. Das 145 viagens com guardião desde 23/11, nenhuma passou. Ele foi calibrado pelo
bichinho mais forte do jogo (a sugestão #11), com as salas em soma: cada sala a mais só baixava um pouco a força pedida.
A força dos bichinhos cresce em vezes, e o mais forte tem 85 vezes a força do segundo morador. Assim, a régua servia para
um bichinho só. A solução para no **degrau 1 (ajustar)**, com um pouco do 2 (ligar): a conta das salas passa a ser em
vezes, como a do muro, e a força soma o poder, como na Reunião. Nada novo: o guardião, as salas, o prêmio do fim e a
tela são os de antes. O dono escolheu essa opção, a recomendada.

## O que existe hoje, com números

`scripts/bichinho_expedicoes.py --guardiao-salas`, no banco de produção só para ler, em 08/12/2026:

- **As trouxinhas:** na Trilha, passaram 0 de 99; nas Ruínas, 0 de 25; na Ilha, 0 de 22.
- **A regra de antes** (`pet.guard_rooms`): salas = ⌈força pedida ÷ golpe por segundo⌉, com o guardião segurando
  19.000, 56.000 e 130.000 por sala. Para passar a Trilha a tempo (2 salas de 3), era preciso 9.500 de golpe por segundo.
- **A força dos moradores**, com os itens que vestem: o Taku (da conta do administrador, nível 398) tem 41.657. Depois
  vêm 490 (Milubo), 338, 304, 148 e 130, e a metade tem menos de 50. O Yoto, o da sugestão, tem 50, com 6 itens.
- **O guardião só via o golpe:** o poder do arcano ficava de fora, e isso tirava de 3% a 46% da força de cada um.

## O que os jogos do gênero ensinam

- Nos idle, a força cresce em vezes, e o requisito anda em vezes também: o andar seguinte pede um múltiplo fixo do
  anterior. É o que o muro do bichinho já faz, e por isso +10% de dano vale perto de 1,3 nível.
- Os chefões de portão de jogos como o Path of Exile e o Diablo mostram o requisito antes da luta (o nível da área, a
  resistência pedida). O jogador sabe o que falta antes de tentar onze vezes.

## A escada

1. **Ajustar um número:** baixar os três `hold` resolveria hoje, mas a régua envelheceria em dias, porque a força
   cresce em vezes e as salas contavam em soma. Por isso o número sozinho não serve.
2. **Ligar o que existe (é aqui que a solução para):** a régua do muro (o logaritmo da força) para as salas, e a conta de
   força da Reunião (`petreunion.tame`: golpe e poder) para o guardião.
3. **Recontextualizar, estender e criar:** não foi preciso.

## As opções

| | Salas em vezes (escolhida) | Salas em vezes, Ilha só do topo | Só mostrar o requisito |
|---|---|---|---|
| Trilha (moradores que passam) | 11 de 16 | 11 de 16 | 0 de 16 |
| Ruínas | 5 | 5 | 0 (o Taku passa) |
| Ilha | Milubo (um terço do fim) e Taku | só o Taku, raspando | só o Taku |
| A régua envelhece? | devagar: 3 vezes de força valem uma sala | devagar | já está velha |

## O que mudou (a tabela de antes e depois)

As salas e o quanto do prêmio do fim cada morador traz, com os itens que veste ("—": não passa):

| Morador | Força (golpe e poder) | Trilha | Ruínas | Ilha |
|---|---|---|---|---|
| Taku (nível 398) | 41.657 | 1/100% → 1/100% | 2/100% → 1/100% | — → 1/100% |
| Milubo (126) | 490 | — → — (sensível: dá meia-volta) | — → 2/100% | — → 4/33% |
| Raion (71) | 338 | — → 1/100% | — → 2/100% | — |
| Seraphin (68) | 304 | — → 1/100% | — → 2/100% | — |
| Alice (59) | 148 | — | — → 3/50% | — |
| Luzuvi (31) | 130 | — → 1/100% | — | — |
| Yoto (49) | 50 | — → 1/100% | — | — |
| Xotaku (44) | 44 | — → 2/50% | — | — |
| Pedreiro (11, sem itens) | 12 | — | — | — |

- **A regra:** `hold` é a força que passa numa sala (Trilha 60, Ruínas 900, Ilha 13.000), e cada sala a mais aceita
  `GUARD_K` = 3 vezes menos, até 5 (`pet.guard_rooms_of`). Para passar a tempo, é preciso 20 na Trilha, 100 nas Ruínas e
  482 na Ilha (`pet.guard_need`, `pet.guard_most`). O elemento continua valendo 1,3 vez (o forte) e 0,75 (o fraco).
- **O requisito na tela:** o cartão do destino diz "Passa numa sala com 60 de força (o golpe e o poder, com os itens);
  cada sala a mais aceita 3 vezes menos". Cada morador mostra a força dele contra aquele guardião e a que falta ("Não
  passa a tempo: força 12, o guardião pede 20").

## A economia

O prêmio do fim, que ninguém levava desde 23/11, volta a sair. Com as viagens da última semana (93 na Trilha, 25 nas
Ruínas e 21 na Ilha), a conta dá, somando todas as contas, perto de 10 mil moedas, 300 de pó e 0,2 cristal por dia. O pó
é o recurso que a #50 diz faltar para subir o lendário. O cristal fica na Ilha, com os mais fortes, como a #11 pediu.

## Para quem joga

A Trilha volta a ser a viagem tranquila: quem veste alguma coisa passa. As Ruínas pedem um morador forte, e a Ilha
continua sendo dos mais fortes do jogo. Cada morador mostra a força que tem e a que precisa, e o cartão explica a regra.
O que já está na estrada volta pelo plano da saída.

## Os riscos

- **O administrador passa tudo numa sala:** ele tem 85 vezes a força do segundo, e nenhuma régua serve aos dois. A Ilha
  é calibrada pelo segundo, que passa raspando.
- **Crescer 3 vezes vale uma sala:** em algumas semanas, os do meio passam as Ruínas. É o arco que se espera, e a régua
  mostra quando subir o `hold`.

## O que o dono decidiu

- 08/12/2026: as salas em vezes (a opção recomendada).

## Conferir em 15/12

Rodar `scripts/bichinho_expedicoes.py --guardiao-salas`: na Trilha deve passar a maioria, nas Ruínas os fortes, e na
Ilha poucos. Ver também o pó e os cristais da origem `expedicao` no `pet_flow`.

## Depois: as duas faixas (08/12/2026)

O dono perguntou onde o jogo mostra a força recomendada. O cartão mostrava só a força que passa numa sala (60, 900,
13.000), que não é o mínimo, e a força de cada morador só aparecia no cartão. Agora o guardião mostra "Para passar: 20
de força · prêmio do fim inteiro: 60" (Ruínas 100 e 900, Ilha 482 e 13.000, na duração de base), e a ficha de cada
morador mostra a força dele contra cada guardião e o que ela dá. A regra não mudou: só o texto.
