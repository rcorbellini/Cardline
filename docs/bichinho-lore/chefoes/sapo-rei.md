# O Sapo-rei, o chefão do Pântano

A lore e a identidade dele, para quem for mexer no desenho, no texto ou na mecânica. O modelo destes arquivos está em
`docs/bichinho-lore/README.md`, e a regra, na bíblia (`docs/bichinho-arte.md`, seção 1, "A identidade vem antes do
desenho"). Chave no código: `saporei` (`petdefense.BOSSES["pantano"]`, `PET_BOSS_ART.saporei`).

Escrita em 04/12/2026 para o golpe dele (a lama), que era o único dos doze sem desenho próprio. O corpo ainda é o de
antes: o dono pediu para deixar o sapo para o fim do redesenho dos chefões (20/11/2026, "deixa o sapo pro fim"), e este
arquivo não muda o corpo.

## O ponto inicial (o que ele já é)

| O quê | Em 04/12/2026 |
|---|---|
| O nome | Sapo-rei: o sapo maior do brejo, o que manda nos outros |
| O lugar | o Pântano: "o brejo além da mata: a lama segura os passos, e de lá vêm os sapos-saltadores e os vagalumes", com chuva e névoa quase sempre |
| O elemento | folha |
| A regra | vida 12,5, armadura 0,25, velocidade 3,8; a cada seis segundos, "cospe lama nos bichinhos perto, que erram metade dos golpes por três segundos" (o `tinta` da regra, o mesmo do Kraken) |
| No evento | o golpe num só (a língua) em quem provoca, e a lama em todos |
| O momento | "A língua": engole o bichinho que mais bate por oito segundos (quem provoca se oferece no lugar), e depois fica de boca cheia |
| Na Reunião | o Curandeiro: a onda de sempre e a lama nos bichinhos perto |
| A relíquia | a Língua do Sapo-rei: o golpe quebra a concentração uma vez em cinco e alcança 10% mais |
| O desenho | o sapo verde, grande e redondo, de olhos saltados, com a barriga clara, a papada rosa que balança e a coroa de folhas (a da cabeça dele na Rainha das Doze) |

O que o dono e quem joga conhecem: o sapo grande do Pântano, que estica a língua e engole o bichinho. O que estava errado
no jeito: a lama dele era a tinta roxa genérica (`PET_BOSS_FX.tinta`), saindo do meio do topo da cena no covil e
virando a onda roxa do Kraken na Reunião. Quem divide a regra com o Kraken não divide o desenho.

## A identidade

O rei do brejo: velho, pesado e preguiçoso, que não sai do lugar se não precisar, porque a língua e a lama alcançam por
ele. Manda no Pântano do jeito de quem é maior que todos, e não gosta de ser incomodado.

## A lore

O Sapo-rei é o sapo que mais comeu no brejo, e por isso o maior. Os sapos-saltadores e os vagalumes vivem em volta dele, e
as folhas que caem do alto da mata assentam na cabeça dele como uma coroa, que ninguém tira. Quem chega perto leva lama:
ele enche o papo, cospe as bolas de lama do brejo, e o bichinho fica com a lama nos olhos, errando os golpes. Em quem
ameaça mais, ele estica a língua.

## A regra contada pela lore

| A regra (`petdefense`, `petreunion`) | Na lore | No desenho |
|---|---|---|
| cospe lama nos perto (erram metade dos golpes) | a lama do brejo, que gruda nos olhos | antes da hora, o papo enche e a bola de lama cresce na boca, com o brilho verde do pântano; na hora, as bolas saem em arco, com o pingo caindo atrás, estouram em coroa no bichinho e deixam a poça de lama no pé dele (`petSapoMud`, `petMudSplat`, `petMudPuddle`, a rampa `PET_MUD`) |
| o golpe num só do evento | a língua em quem ameaça | a língua que estica da boca, estala no alvo espirrando baba e volta (`petStrikeTongue`); a lama vai nos outros |
| o momento (A língua) | ele engole quem mais bate | a língua gruda e volta com o bichinho na ponta (`PET_MOMENT_STRIKE.saporei`) |
| a relíquia (alcança mais) | a língua que ele deixa | a Língua do Sapo-rei |

## As âncoras

- Ele é o sapo grande e verde do Pântano, rei do brejo, que estica a língua e cospe lama.
- A lama é marrom do brejo, com a luz puxando para o oliva: nunca roxa (a tinta é do Kraken).
- A língua é rosa, com a barriga clara e a ponta redonda.

## O que mudou

- **04/12/2026:** o golpe dele ganhou o desenho próprio (a lama e a poça), o mesmo no covil e na Reunião (o pedido do dono:
  "os golpes dos chefes precisam ser especiais visualmente também, indiferente de onde tá sendo a batalha"). O corpo
  continua o de antes, esperando a vez dele no redesenho.
- **07/12/2026:** a queda dele, que não existia: na luta solta ele sumia da cena quando caía. O rei pesado afunda na lama
  do próprio brejo, e na poça boiam a coroa de folhas torta e a língua largada (a relíquia) (`petSapoFall`).
- **08/12/2026:** a língua vira o golpe dele em toda luta contra o chefão gigante (o evento, o covil, a Rainha e a
  Reunião): a cada 12 segundos ele estica a língua no bichinho que mais ameaça, de qualquer distância, e o engole por oito
  segundos; quem provoca se oferece no lugar, e na boca dele nada o alcança. A língua é também o momento dele (A língua).
  Ele castiga com tempo, e não com dano: contra quem luta sem tanque. A lama
  deixa de ser a tinta do Kraken (que cegava): ela vai na onda dele e segura os passos de quem pega, como o brejo segura. O
  rei preguiçoso não sai do lugar (a língua e a lama alcançam por ele), e o corpo dele é o do rei pesado: a pele grossa e a
  lama seca seguram mais o golpe pequeno. Na defesa do caminho, a lama continua a de antes. No desenho, a língua
  estica, gruda, volta com o bichinho na ponta e ele entra pela boca, a papada rosa fica cheia e chuta enquanto ele está
  dentro e no fim ele é cuspido de volta no lugar dele, e a onda vira as bolas de lama em arco, que deixam a poça marrom e
  os pés atolados (`petSapoGulps`, `PET_BOSS_ONDA`, `petMudMark`; a bíblia, seção 8).
