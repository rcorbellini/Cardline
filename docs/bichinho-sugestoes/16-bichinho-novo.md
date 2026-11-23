# A sugestão #16: o bichinho que entra no lugar de outro (23/11/2026)

> **Decisão do dono (23/11/2026):** o bolso (moedas e comidas) é da conta, e isso é um bug, não um desenho. Está feito
> (esquema 61, `docs/decisoes.md`), e as opções B e C da queixa 2 abaixo caem. O covil só ganhou a explicação na tela.
> A queixa 1 (o poder cedo) segue a medir.

## 1. O resumo

Três queixas de quem trocou de bichinho (um novo, de nível 1, que veio da reserva para o rancho). Duas têm causa
achada no código e no banco, e uma ainda precisa de reprodução:

| # | O que a pessoa viu | O que é | O que achamos |
|---|---|---|---|
| 1 | "Sem talento, com 2 ataques já saiu o poder arcano" | **a medir** | o poder de um nível 1 só sai no 7º golpe; ele sai antes junto com o de um aliado (o combo) ou por um efeito de equipamento ou de humor. Falta reproduzir |
| 2 | "Não veio com as comidas da conta, nem com o dinheiro" | **clareza**, com uma **mecânica** possível | comida e moeda são do bolso de cada bichinho (`state["items"]`, `state["coins"]`); o novo nasce com 2 biscoitos e 30 moedas (`START_ITEMS`, `START_COINS`) |
| 3 | "Fiz covil esperando subir do nível 1 e não ganhou experiência" | **regra que a página não explica** | o covil só dá experiência na primeira vitória de cada grau na semana, e a semana é da conta |

Recomendação: explicar as três coisas na página já (barato), medir a primeira antes de mexer, e levar ao dono a decisão
da segunda e da terceira (seção 6).

## 2. A sugestão e o problema por trás

Como chegou (22/11/2026, 2 gostei e nenhum não gostei): quem trocou de personagem achou "coisas quebradas". A pessoa
espera que a conta acompanhe o bichinho (comida e dinheiro) e que o covil sirva de caminho para subir um nível 1.

O problema por trás: **o bichinho novo começa pelado numa conta rica, e os atalhos que a conta já abriu não valem para
ele.** É o começo de um bichinho dentro do fim da conta (`docs/bichinho-fases.md`), o encontro mais frio do jogo.

Fase: o começo (nível 1 a 30) de um bichinho, mas numa conta do fim. Sistemas: a reserva e a troca (`pet.swap`), o
bolso (`pet._fresh`), o covil (`petlair`) e a defesa em time (`petdefense.team`).

## 3. O que existe hoje, com números

Lido do banco de produção só para ler (`mode=ro`), sem nome nem conta aqui:

- **A troca** (`pet.swap`): o ativo vai para a reserva com o estado dele inteiro (comida, moedas, talentos) e o da
  reserva volta para o rancho com o dele. Nada passa de um para o outro. O gacha cria o novo com `_fresh`: 2 biscoitos,
  30 moedas, nenhum talento. O que é da conta e viaja: o baú de equipamento (vestido em quem for), o pó, as pedras, os
  fragmentos, o néctar, os cristais e as cápsulas do rancho.
- **O bolso de quem ficou:** na conta olhada, o bichinho ativo hoje tem 50 mil moedas e 16 tipos de comida; o novo
  chegou com 2 biscoitos. Para o jogador, a conta tem dinheiro e comida, mas ele está no bolso de outro.
- **O covil** (`petlair.challenge`): o prêmio grande (moedas, pó, pedra, relíquia, **experiência 20 por grau**) só sai
  na primeira vitória de cada grau na semana, e essa lista (`pet_lairs.won`) é da conta. A repetida dá só fragmentos
  (o número do grau). A derrota não dá nada. Na conta olhada, **todos os graus de todos os chefões já estavam vencidos
  na semana 47 antes da troca**: o covil do nível 1 só podia dar fragmentos.
- **A volta rápida** (`petlegacy.catchup_of`): o dobro de experiência até 70% do nível do último que se foi. Só existe
  para quem nasce **depois de uma despedida**; o que sai da reserva não tem.
- **O poder** (`petdefense.fighter`): `every = max(2, 7 − inteligência//150 + talentos + itens + humor)`. Um nível 1
  tem 7. Mas o time solta junto: quando um aliado solta o poder, quem está de metade para a frente
  (`hits % every >= every//2`, de 3 a 6 golpes) solta com ele e zera. Para o dono do bichinho novo parece "o poder saiu
  cedo".

## 4. O que os jogos do gênero ensinam

- Nos idle com herdeiros, quem recomeça costuma levar **uma parte do que ficou** (um bolso, um dinheiro de saída), para
  o começo não ser só espera. É o desenho dos cristais de memória e da herança de 10% do cardline, que cuidam das
  forças, mas não do bolso.
- A experiência dobrada até alcançar a conta é o jeito de o idle encurtar o recomeço (a "volta rápida" daqui).

Sem links novos: a base é o que o jogo já faz (`docs/decisoes.md`, as despedidas, e as expedições `1-expedicoes.md`).

## 5. A escada (`docs/bichinho-mecanicas.md`, seção 5)

1. **Ajustar** (dose): não resolve nada aqui, o problema não é um número. A não ser a #3 (o prêmio do covil repetido).
2. **Ligar** (usar um sistema que existe): a **volta rápida** e a **soltura da reserva** já mexem com moeda e
   experiência no começo. É onde as respostas da #2 e da #3 cabem.
3. **Recontextualizar / estender / criar:** o "bolso da conta" (comida e moeda compartilhadas) seria uma conversão de
   quem já joga (`_rescale`) e mudaria a economia inteira. Fica fora.

Parou no degrau 2 (ligar). Qualquer mexida de regra passa pelo `bichinho-design` antes de implementar (regra do
`CLAUDE.md`).

## 6. As opções

### A queixa 2 (comida e moedas)

| Opção | O que faz | Custo |
|---|---|---|
| **A. Explicar (recomendada, já)** | A troca avisa: "A comida e as moedas ficam no bolso de cada bichinho. Elas continuam com Fulano na reserva." O cartão da reserva mostra o bolso | só texto, sem regra nova |
| **B. Passar o bolso** | Na troca, um botão "levar a comida e as moedas" (uma vez, ou com taxa) | muda a economia: as moedas do ativo (a reserva da conta) passam a ser fluidas. Medir `scripts/economia_bichinho.py` |
| **C. Bolso da conta** | Tudo compartilhado | conversão de quem já joga, o maior risco. **Não recomendo** |

Recomendação: **A agora**, e B só se a medida mostrar que não vira atalho para o ralo das moedas (a cápsula do
rancho, 2.000 moedas, e os objetivos de girar).

### A queixa 3 (covil e experiência)

| Opção | O que faz | Custo |
|---|---|---|
| **A. Explicar (recomendada, já)** | Na tela do covil: "A experiência sai na primeira vitória de cada grau na semana. Repetir dá fragmentos." Mais um aviso quando o grau já foi vencido na semana | só texto |
| **B. Ligar à volta rápida** | Vitória repetida dá experiência a quem está abaixo de 70% do nível mais alto da conta (a regra de `catchup`), no lugar de só fragmentos | muda o covil; medir `bichinho_chefoes.py` e a estagnação do começo |
| **C. Um "modo de subir"** | Escolher um grau fácil para farmar | mecânica nova; **não recomendo** (a #17, a outra sugestão em fila, pede algo parecido para a defesa: tratar junto) |

Recomendação: **A agora**; **B** é a proposta de mecânica, para o `bichinho-design` medir e levar ao dono, junto com
a #17.

### A queixa 1 (o poder cedo)

Nada a propor até reproduzir. Plano de medida (uma etapa de script, `scripts/`): montar um nível 1 sem talento com um
veterano ao lado e contar em que golpe sai o primeiro poder, com e sem o aliado e com o humor da rede.
Se for o combo, é **clareza** ("O poder saiu junto com o de [aliado]: quem está na metade solta junto"). Se for outra
coisa (talento, efeito de equipamento ou escolha única que vazou de outro bichinho), é **defeito**, e se conserta com
teste.

## 7. Os pontos sensíveis

| Ponto | Resposta |
|---|---|
| A economia | A B da queixa 2 muda: a moeda do ativo vira transferível. É a opção que precisa da régua (`economia_bichinho.py`). A A não mexe |
| A energia | Não mexe |
| Começo, meio e fim | É o começo de um bichinho numa conta do fim: o foco da sugestão. A B da queixa 3 ajuda o começo e não muda o fim |
| A progressão | A B da queixa 3 dá experiência: validação forte (arena, muro). A experiência do covil é pequena (20 por grau) perto da defesa |
| A defesa | O combo é regra da defesa. Só muda se a medida da queixa 1 achar defeito |
| Os chefões | A B da queixa 3 muda o que o covil repetido rende; medir `bichinho_chefoes.py` |
| A arena | Não se aplica |
| As builds | Não se aplica |
| O idle | O bolso passado não compete com outra atividade |
| A personalidade e o social | Não se aplica |
| Quem já joga | A, nenhuma conversão. B da queixa 2 e B da queixa 3 valem de agora em diante, sem migração |
| A complexidade | A não cria nada. A B da queixa 2 pede um botão; a da 3 reaproveita a volta rápida (a regra existe) |

## 8. O que muda para quem joga

Com as duas "A": a troca e o covil dizem o que acontece, e ninguém acha que quebrou. Com as "B" (se o dono aprovar):
o bichinho novo recebe um empurrão para alcançar a conta.

## 9. As etapas (cada uma num commit)

1. Os textos: o aviso da troca, o cartão da reserva com o bolso, o aviso na tela do covil.
2. O script de medida do poder (a queixa 1) e o resultado nesta análise.
3. Só com a aprovação do dono: as "B", pelo `bichinho-design`.

## 10. Os riscos

- Explicar sem mudar pode parecer pouco: a B da queixa 2 é a que o jogador quer de verdade.
- Passar o bolso sem limite vira jeito de mover a moeda para onde convém (o ralo da cápsula).
- A experiência do covil repetido sem teto faria o covil virar o jeito de subir no começo, e disputaria com a defesa.

## 11. O que o dono decide, e o rascunho da resposta

**Decide:** (1) se aprova as "A" (recomendo); (2) se manda o `bichinho-design` medir as "B", junto com a #17.

**Resposta para a caixa (já com o status "Em análise"):** "Achamos duas das três: a comida e as moedas ficam no
bolso de cada bichinho (o novo começa com 2 biscoitos e 30 moedas), e o covil só dá experiência na primeira vitória
de cada grau na semana. O poder saindo cedo ainda vamos reproduzir. Vamos explicar isso na página e medir como ajudar
quem recomeça."
