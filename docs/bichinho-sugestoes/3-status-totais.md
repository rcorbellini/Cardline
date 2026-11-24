# A sugestão #3: os status totais do bichinho (23/11/2026)

> **Decisão do dono (23/11/2026):** o lugar é o cartão do treinador (opção A) e "faz ae". Está feito: os talentos dizem o que
> o nível rende (`petpower.rank_effect`) e o Treino mostra "Os números da build" (`petarena.build`). É **clareza**, não
> mecânica: nenhum número de equilíbrio mudou. Conferir em 30/11 se a sugestão #2 deixa de aparecer.

## 1. O resumo

| O que a pessoa pediu | O que é | O que achamos |
|---|---|---|
| "Um lugar na ficha com os status totais: quantos golpes para soltar o poder, % de crítico, % de redução de dano" | **clareza** | as contas existem (`petarena.sheet`, e a `sheet` do `petarena.spar`), mas só aparecem na escolha do lutador da Arena e depois de uma rodada com o treinador |
| "Na ficha de talentos não fica claro como cada nível soma, sempre mostra a mesma coisa" | **defeito de texto** | `text` de cada talento é fixo ("Dez pontos a mais de crítico"), mas o nível II rende 60% e o III 40% do efeito (`petpower.RANK_K`). Quem sobe para o III lê o mesmo texto e não vê nada mudar |

Recomendação: mostrar os números da build **antes de gastar uma rodada**, no cartão "Com o treinador" do Treino (o lugar
que o dono já usa para "ver a build em números"), e corrigir os textos dos talentos para dizerem o que o nível dele rende.

## 2. A sugestão e o problema por trás

Como chegou (21/11/2026, 1 gostei): quem monta uma build não consegue conferir o que ela virou. Ele aprende um talento,
sobe para o II, e a tela diz a mesma frase. A pessoa não sabe quanto crítico tem, de quantos em quantos golpes sai o
poder, nem quanto da pancada a defesa segura. O problema é de **confiança na build**: sem ver o total, escolher talento
vira aposta.

Relacionada: a sugestão #2 ("o que aplica em golpe e o que aplica em arcano; crítico no arcano não muda o dano do
poder"). Pede o mesmo tipo de clareza e se resolve junto, com a linha "vale para o golpe / para o poder" em cada número.

## 3. O que existe hoje

- **`petarena.fighter`** é a conta única da luta e da defesa: vida, dano, ritmo, alcance, crítico, `every` (golpes até o
  poder), guarda, espinhos, regeneração. Tudo já sai de `petdefense.kit` (força, talentos, itens, condição, lugar).
- **`petarena.sheet`** resume isso (vida, dano, ritmo, DPS com crítico, poder, `every`, crítico, alcance e as duas maiores
  forças) e só aparece na escolha do lutador da Arena (`petArenaSheetHtml`).
- **`petarena.spar`** devolve, depois da rodada, o que cada força virou contra o treinador (crítico e quanto multiplica,
  chance de acertar, quanto passa da defesa dele; na defesa, quanto segura do golpe e do poder, esquiva, espinhos).
  O botão "Validar" gasta uma luta de 30 s para ver isso, e o painel some ao fechar o diálogo.
- **A aba Talentos** (`petTalentsHtml`) lista o `text` fixo e o numeral. O efeito somado nunca aparece.
- **Contas dos talentos** (`petpower.mods`): cada nível a mais rende `RANK_K = (1, .6, .4)` do efeito. Exemplo: Golpe
  certeiro dá +10, +6 e +4 pontos de crítico (20 no total); Impeto dá 15% mais rápido no I, e o II e o III somam por
  produto (`1,15^1`, `1,15^0,6`, `1,15^0,4`). O jogador não tem como adivinhar isso.
- **Redução de dano:** é dois números, por causa de `POWER_ARMOR`: o golpe sente toda a defesa e o poder, menos.
  O `spar` já os separa (`hold` e `hold_power`).
- **Uso:** a #3 tem um voto e a #2 também; nenhuma das duas é lida no banco (a caixa só tem texto). Não há tabela de uso
  de tela, então a medida é qualitativa.

## 4. O que os jogos do gênero ensinam

Jogos de build (os de ação com árvore de talentos e os de heróis colecionáveis) mostram o **total e a origem**: o número
final num painel fixo e, ao tocar, a lista do que contribuiu ("+10 do talento X, +6 do Y, +4 dos itens"). O total
sozinho não ensina nada, e a origem sozinha obriga a somar de cabeça. É o par que resolve a queixa.

## 5. A escada (`docs/bichinho-mecanicas.md`, seção 5)

Parou no degrau 1, **ajustar o que existe**: nenhuma regra nasce, nenhum recurso, nenhuma tela de verdade.
O que se reaproveita: `petarena.sheet` e `petarena.spar.sheet` (as contas), o cartão "Com o treinador" (o lugar), e
`petpower.RANK_K` (o texto do nível). Os degraus de cima (um painel novo, uma aba nova) não pagam o orçamento de
complexidade, porque o cartão do treinador já existe e já fala de build em números.

## 6. As opções

| | O que é | Prós | Contras |
|---|---|---|---|
| **A (recomendada)** | O cartão "Com o treinador" ganha, **antes dos botões**, a tabela "Os números da build": crítico, de quantos em quantos golpes sai o poder, ritmo, alcance, quanto a defesa segura do golpe e do poder, esquiva, vida. Cada linha diz se vale para o golpe, para o poder ou para os dois. O botão "Validar" continua, para ver na prática. Nos talentos, o texto passa a dizer o nível dele ("agora +16 de crítico: I +10, II +6") | mostra sem gastar energia nem uma rodada; fica junto de onde a pessoa já confere a build; resolve a #2 de graça | um bloco novo na tela do Treino |
| B | A tabela vai na **Ficha > Resumo** | a ficha é o lugar óbvio | duplica o treinador; a Ficha já está cheia (fase, forma, raridade, elemento, afinidade) |
| C | Só corrigir o texto dos talentos | o menor | não responde o pedido principal (o total) |

A resposta é a A: o dono já apontou o treinador como o lugar, e ele é onde a pessoa vai quando quer conferir a build.

Como fica na tela (390 px): uma tabela de duas colunas (nome e valor), um `kvnote` por linha curta dizendo a que vale, e
um `<details>` "De onde vem" com a soma por origem (forças, talentos, itens). Sem número novo de equilíbrio.

## 7. Os pontos sensíveis

| Ponto | Resultado |
|---|---|
| A economia | não se aplica: não cria nem tira recurso |
| A energia | não se aplica: não cria fonte |
| O começo, o meio e o fim | ajuda o começo (quem escolhe os primeiros talentos) e o meio (quem refaz a build); o fim já mede com o treinador |
| A progressão | não mexe em experiência, talento nem item; só mostra |
| A defesa, os chefões, a arena | não muda número; **atenção:** o painel e a luta têm de usar a mesma conta (`fighter`), senão a tela mente |
| As builds | ajuda a achar a armadilha ("o crítico não ajuda o poder") sem mudá-la |
| O idle | não se aplica |
| A personalidade e o social | o painel de outro jogador é só a leitura que a Ficha dele já mostra; não mostrar ao visitante o que ele não vê hoje |
| Quem já joga | não pede conversão: nada é guardado |
| A complexidade | um bloco novo, sem sistema nem recurso novo; paga o orçamento por usar a conta que já existe |

## 8. O que muda para quem joga

- No Treino, em "Com o treinador", uma tabela "Os números da build" que já aparece sem apertar nada.
- Cada talento diz o que o nível dele rende, e a escolha da oferta mostra "Subir a II: +6 de crítico (já tem +10)".
- Cada número diz se vale para o golpe ou para o poder.

## 9. As etapas (cada uma num commit)

1. **Texto dos talentos por nível:** `petpower` devolve, para cada talento aprendido, o que o nível dele rende (a conta
   de `mods` por chave). Testes no `tests/test_pet.py`: o nível I, II e III do Golpe certeiro e do Impeto.
2. **Os números da build:** a rota do bichinho passa a devolver a ficha (a mesma conta de `spar`, sem lutar), e o Treino
   a mostra. O teste confere que a ficha de antes da rodada é igual à da rodada. Conferência no navegador (390, 320 e
   1200 px, escuro e claro) pelo `docs/design.md` e pela skill `layout`.
3. **Mapa e resposta:** `docs/bichinho-mecanicas.md` e a caixa (status `feita`). Conferir em 7 dias se a #2 deixa de
   aparecer.

A arte (`bichinho-arte`) não é necessária: é tabela, sem ícone novo.

## 10. Os riscos

- A tela e a luta divergirem: a conta tem de sair de `petdefense.kit`, nunca de uma cópia.
- Mostrar o total de um morador ou de outra conta: só a do bichinho ativo e do dono, como o treinador já é.
- O crítico passa de 50% no total mas o teto da luta é 50% (`min(.5, crit)`): o painel mostra o que vale na luta e avisa do teto.

## 11. O que o dono decide

Aprovar a opção A (o lugar). O rascunho da resposta para a caixa, quando aprovada:

> Vamos fazer, e o lugar que você sugeriu é o certo: os números da build (crítico, de quantos em quantos golpes sai o
> poder, quanto a defesa segura) vão aparecer no cartão do treinador, sem precisar lutar. E cada talento vai dizer o que o
> nível dele rende (o II rende menos que o I). Obrigado pela ideia!
