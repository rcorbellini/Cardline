# Trocar o elemento do poder arcano: a sugestão #20 (24/11/2026)

## 0. A decisão do dono (24/11/2026, depois desta análise)

O dono escolheu a troca inteira, não o ajuste do tempero: "troca tudo, como se o elemento principal dele passasse a ser
o outro". O custo é um item, o **Elixir do avesso**, no boticário de nível 6, um por semana por conta. A cor fica com a
natureza. A regra, a medida nova (o muro nos 13 lugares e a arena com o par invertido) e o que ficou à mostra (o tanque
de brasa vence 84%) estão em `docs/decisoes.md`, "O Elixir do avesso". O texto abaixo é a análise de antes, que
recomendava não trocar.

## 1. O resumo

A sugestão: "Dar a opção de trocar o elemento do golpe arcano sem perder o de nascimento: nasceu choque, tem afinidade
com sombra, poderia pôr sombra como primário e choque como secundário. O elemento de nascimento teria sempre prioridade
sobre os que entram."

O problema por trás: quem tem uma afinidade forte num elemento **que não é o dele** vê o segundo elemento valer só 50% do
efeito do poder (`petpower.SPICE`, e só no arquétipo arcano). O poder que ele quer usar fica pela metade.

**Recomendação: não criar a troca livre.** Ela dá a escolha de elemento do poder a qualquer um, e o dono já fechou isso
duas vezes (o elemento mudava e a natureza ficou fixa, 17/11; o lugar não dá afinidade). O que dá para fazer sem
desfazer trava é **subir o tempero do segundo elemento nas builds arcanas**, e a medida diz que isso quase não muda o
equilíbrio (item 3). A decisão é do dono.

## 2. O que existe hoje

- A natureza é o primário e é fixa (`pet._element`). O segundo elemento nasce da afinidade (a partir de 3,6) e só troca
  quando outro passa o atual em 20% (`AFF_SWAP`).
- O poder usa o efeito da natureza e, no arquétipo arcano, o do segundo a 50% (`petpower.spiced`, `SPICE`). Na arena não
  vale: até 15% quebrava o pedra-papel-tesoura (comentário em `petpower.py`).
- O golpe e a roda de vantagem (`pet.edge`) usam o primário, mais 0,05 do segundo na arena.
- Os poderes: brasa queima, folha prende, rocha atordoa e racha, raio salta em cadeia, maré empurra e freia, sombra deixa
  vulnerável.

## 3. A medida (`scripts/bichinho_troca_elemento.py`, muro dos 4 bichinhos vivos)

O muro com cada um dos seis elementos no lugar do primário, a natureza passando a segundo. Duas trocas:

- **só o efeito do poder** (o que a pessoa pediu, o "golpe arcano");
- **o elemento inteiro** (o poder e a vantagem do golpe na roda).

| # | Natureza → lugar | Hoje | Melhor, só o poder | Pior, só o poder | Melhor, inteiro | Pior, inteiro |
|---|---|---|---|---|---|---|
| 12 (golpe) | raio → vulcão | 2.866 | maré 2.876 (+10) | raio 2.866 (0) | maré 2.872 | **brasa 2.558 (−308)** |
| 72 (arcano) | brasa → gruta | 1.196 | rocha 1.226 (+30) | brasa 1.196 | maré 1.229 (+33) | brasa 1.196 |
| 90 (golpe) | brasa → abismo | 515 | maré 529 (+14) | brasa 515 | maré 529 | folha 511 |
| 105 (arcano) | maré → vulcão | 1.089 | brasa 1.100 (+11) | rocha 1.072 (−17) | brasa 1.097 | folha e rocha 1.071 |

(O muro tem ±3 de ruído entre rodadas. A referência: +10% em todas as forças do #72 vale +6 níveis.)

**O que a medida diz:**
1. **Só o poder:** o ganho vai de 0 a 3%, no melhor caso. Maré e rocha aparecem melhor, e brasa pior: sinal de uma
   escolha dominante pequena (maré em três de quatro), que a troca livre destaca.
2. **O elemento inteiro:** o que pesa é a roda contra o lugar (−308 níveis de muro no vulcão com brasa). Isso é a escolha
   de elemento por lugar, que o dono não quer (o lugar não dá afinidade e a natureza é a identidade).
3. Não medi a arena (a bateria `arena_balance.py` leva horas): é a medida que falta antes de qualquer troca valer lá.
   Por isso a proposta abaixo não toca a arena.

## 4. Os pontos sensíveis

- **Trava (natureza fixa):** a troca pedida mantém a natureza, então não a desfaz à letra. Mas tira da natureza a
  prioridade no poder, que é o que a faz valer. O dono já recusou o elemento que muda.
- **As voltas:** "o elemento mudava e a natureza ficou fixa" (17/11) e "ficar num lugar dava afinidade e deixou de dar".
- **As builds e a roda:** abre a escolha de "o melhor poder do momento" (maré, rocha) para quem tem afinidade,
  quebrando o jokenpô dos arquétipos. Bônus que vale para todos os lados quebra a roda.
- **O refazer caro:** se a troca for de graça, ela é um refazer escondido; se cobrar, precisa do `pet.RESPEC`
  (moedas e pó, dobrando), e vira um sistema novo.
- **Os combos e a Ressonância:** o combo de dois que soltam juntos lê o primário. Trocar muda a Ressonância e a Estrela
  cadente (o neutro). Isso só se mede na arena e no combo.
- **Economia, começo, meio e fim:** não se aplicam (nenhum recurso novo, nenhum número de ganho).

## 5. A escada

1. **Ajustar um número:** subir o `SPICE` de 0,5 para 0,75 só para o arcano na defesa. Resolve o sintoma (o segundo
   elemento vale quase o primário) e **mantém a natureza com a prioridade**, o que a pessoa pediu no fim da frase.
   É onde a análise para.
2 a 5: a troca livre (estender) exigiria a arena, a conversão e uma tela nova. Não é necessária.

## 6. As opções

| | O que muda | Risco |
|---|---|---|
| **A (recomendada)** | `SPICE` de 0,5 para 0,75 para o arcano, só na defesa | pequeno: o poder tem ±3% no muro (item 3) |
| B | a troca livre, com o refazer (`pet.RESPEC`) | a escolha dominante (maré); tela nova |
| C | não fazer (a resposta explica o tempero e a trava) | a pessoa segue com o poder a 50% |

A recomendação tem de passar pela bateria da arena antes de ir ao ar, mesmo valendo só na defesa (o `spice` mora no
mesmo dicionário do lutador).

## 7. O que muda para quem joga

Com a A, o arcano com afinidade forte sente o segundo elemento no poder, sem trocar nada e sem perder a natureza. A
página já diz "tempera o poder"; passa a dizer quanto.

## 8. O que o dono decide

Se o segundo elemento no arcano pode subir de 50% para 75% (um número dentro do que ele já aprovou: decido com a
medida da arena), ou se a troca livre (B) vale reabrir a natureza fixa.
