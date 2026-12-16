# Talentos v2: a rodada 3 (15/12/2026)

> A v2 medida de novo, já com o contrato da garra da rodada 1, nos itens do checklist (`docs/bichinho-talentos-v2-checklist.md`):
> A1 a A5, A8, D1 a D3, H1 a H10, G10, V1, V2 e V5. Tudo desligado no jogo (`petskills.ON = False`, `petpower.V2` vazio): a régua
> `scripts/bichinho_v2_igual.py` confere, antes de cada commit, que a chave desligada é a versão publicada.

(em construção: as seções se completam conforme as rodadas da régua terminam)

## Como medi

**A régua equilibrada, estendida** (`scripts/bichinho_equilibrio.py`): a célula é a build no elemento (os seis e o sem elemento), o
bichinho lendário, as forças treinadas iguais, a árvore v2 pela ordem da régua (`petskills.ORDER`) e as seis peças lendárias do
melhor conjunto do tipo (as Dunas do golpe, o Abismo do arcano, o Bosque do tanque). O que entrou nesta rodada:

- **todas as faixas em que os nós existem:** 1, 50, 100, 120, 200, 220, 310, 400 e 600. O item da faixa é 4,9 vezes o nível (a
  razão do 400 e do 600 da régua de sempre: 1.960 e 2.940);
- **a habilidade só onde ela destrava** (10 pontos no galho, a conta do G7): no nível 1 as builds não têm habilidade e a régua não
  compara as nove;
- **as sementes** (`--semente N`): cada semente troca os bichinhos (a rede de cada um) e o sorteio das lutas; o resultado de uma
  semente se confere com outra (o D2);
- **o intervalo de 95%:** na arena, por reamostragem das rodadas; no triângulo, pelo erro da média dos pares;
- **o ciclo de verdade** (a parte `ciclo`): a arena de seis do jogo não é "até sobrar um". A Arena de todo dia e a Noite são o
  ciclo contínuo (`pet._round`): 160 s com volta em 10 s, depois a areia fecha por 20 s sem volta, e o placar de
  `petarena.score` (o abate vale 3, a ajuda 2, o time 1, o último em pé 3). A liga paga pelo placar, a Noite pela parte do placar e
  o campeão do dia é o 1º do placar. A régua de 15/12 (a parte `seis`) mede só o último em pé, sem volta: é uma parte do ciclo
  (os 20 s finais e os 3 pontos do último), não a arena inteira;
- **as variantes** (a parte `variantes`): a ordem do galho trocada, medida contra a gêmea padrão (a mesma build, o mesmo elemento e
  a mesma habilidade), no duelo direto, no triângulo e no ciclo, sempre pareada. A ablação (o D3) é a variante sem cada nó, com os
  pontos dele em talentos de fora (o orçamento mantido);
- **o item herdado** (`--item-de BUILD=NÍVEL`): o sucessor com as peças do antecessor, muito acima da faixa.

**As habilidades de perto** (`scripts/bichinho_habilidades.py`, novo): a mesma luta três vezes, com as mesmas sementes, só trocando
o jeito de decidir de quem leva a habilidade (a rede, nunca, sempre). O impacto líquido é a rede menos o nunca; o que a rede deixa na
mesa é o sempre menos a rede. Mede também o que cada uma faz de verdade (o H1 a H9), tirado da reprise.

**As variantes de teste no código** (todas atrás da chave, nenhuma no jogo): os três efeitos do Atirador separados
(`V2["atirador_pos"]`, `["atirador_recuo"]`, `["atirador_alvo"]`, o A4); o quanto a Carapaça segurou, na reprise (o H9); o Ferrão
como candidata (`petskills.CANDIDATES`, a régua põe no cardápio com `--candidata ferrao`); a recompensa por abate na pedra Execução
(`V2["execucao_abate"]`); o estouro da Carapaça que volta em quem bateu nela (`V2["casca_volta"]`); e o jeito de decidir por
lutador, só na régua (`fighter["decide"]`).
