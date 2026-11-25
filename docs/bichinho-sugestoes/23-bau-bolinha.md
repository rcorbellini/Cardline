# Sugestão #23: a bolinha do baú e a cor de quem veste (análise, 25/11/2026)

**Status na caixa:** Feita (25/11/2026), publicada em versão isolada. Chegou com 1 gostei e nenhum não gostei.

## Resumo

- **O pedido é de leitura, e está certo.** A bolinha da visão em blocos do baú diz que o item está em uso, mas é uma
  cor só para todo mundo. Desde que o morador pode vestir (as sugestões #11 e #22), o baú tem mais de um dono possível:
  a bolinha não diz de quem é o item.
- **O problema por trás:** o filtro "Quem veste" troca o bichinho, mas a grade não acompanha a troca na leitura de
  relance; a lista diz "com Fulano" em texto de 11 px. Quem está escolhendo o que vestir em quem precisa abrir o item
  para saber se já está com outro.
- **A solução, no degrau 1 (ajustar):** a bolinha ganha a cor do corpo do bichinho (a mesma da paleta do desenho), e a
  mesma bolinha vai ao lado do nome no "Quem veste" e no "vestido"/"com …" da lista. O mouse por cima passa a dizer
  "Vestido por …". Nenhuma regra, número ou recurso novo.

## A sugestão

> "Na gestão do bao, na visão por grade tem uma bolinha pra identificar se está em uso o item, essa bolinha podia ser
> colorida e ter a mesma bolinha ao lado do nome de quem esta usando." (1 gostei, 0 não gostei)

**O problema por trás do pedido:** com um bichinho só, a bolinha bastava: se o item está em uso, é dele. Com os
moradores vestindo, o baú mostra os itens de todos juntos, e a bolinha igual para todos não responde à pergunta que
importa na hora de escolher: "esse aqui já está com quem?".

**A classificação:** clareza (o que a bolinha quer dizer) e arte (a cor e o lugar dela). Não é dose: nada muda de
força. É do bichinho, do meio e do fim (o filtro só aparece quando há morador, e é quando o baú enche), no sistema do
equipamento e do rancho. Não bate em trava do dono, não repete sugestão e não estava aberto em outra sessão
(`git worktree list`, 25/11/2026).

## O que existe hoje (medido em 25/11/2026, o banco só para ler)

- **O uso:** 8 bichinhos vivos; 3 contas com morador (5, 3 e 5 moradores); 372 itens no baú, 79 vestidos. É nas 3 contas
  com morador que o filtro "Quem veste" aparece; nas outras, a bolinha só repete "o ativo está com ele".
- **A grade** (a sugestão #22, 24/11/2026) põe a bolinha `.petchestworn` na cor de destaque (`--accent`) em todo item
  em uso, do ativo ou de um morador, igual.
- **A lista** diz "vestido" (para o bichinho escolhido) ou "com Fulano" (para outro), em texto pequeno e cinza.
- **O filtro** "Quem veste" mostra o nome e, no morador, a pílula "morador", sem nenhuma marca de cor.

## O que os jogos do gênero ensinam

- Os baús de conta dos ARPG marcam a peça em uso pelo nome de quem a usa (o baú de conta do WoW, o de Diablo IV), e a
  cor, quando existe, é atalho e não o único sinal. A régua que vale como argumento é a WCAG 2.2, o critério 1.4.1
  ("Use of Color": a cor não pode ser o único jeito de passar a informação,
  https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html). Aqui o nome continua no filtro, na lista e no
  `title` do bloco: a cor acelera a leitura e não é a única pista.

## A escada: onde parou

- **Degrau 1, ajustar:** a bolinha já existe; mudam a cor e o lugar dela, e a mesma cor chega ao nome. Nada de sistema,
  recurso ou tela nova.
- **Os de baixo não servem:** pôr o desenho do bichinho em cada bloco (degrau 4) pesaria uma grade de blocos de 60 px e
  roubaria a leitura do ícone do item, que é o que se procura ali; e um "quem veste" escrito em cada bloco repetiria a
  lista.

## A proposta

- **Opção A (feita):** a cor do corpo do bichinho (`petart.palette(...)[3]`) na bolinha da grade, a mesma ao lado do
  nome no filtro e no "vestido"/"com …" da lista; o `title` e o `aria-label` dizem quem veste.
- **Opção B (não):** a cor do elemento. Dois bichinhos do mesmo elemento ficariam com a mesma bolinha, e a bíblia de
  arte diz que o elemento é uma palavra fora da cena (`docs/bichinho-arte.md`, seção 1).
- **Opção C (não):** o desenho do bichinho no bloco. Cabe, mas é degrau 4 para um problema que a cor resolve.

| | Antes | Depois |
|---|---|---|
| Bolinha na grade | `--accent`, a mesma para todos | a cor do corpo de quem veste |
| Filtro "Quem veste" | nome e "morador" | a mesma bolinha antes do nome |
| Lista | "vestido" / "com Fulano" em texto | a bolinha antes do texto |
| Mouse por cima | os atributos | os atributos e "Vestido por Fulano" |

## Os pontos sensíveis

- **A economia, a energia, a progressão, a defesa, os chefões, a arena, as builds, o tempo trabalhando e a
  personalidade:** não se aplicam. Não muda número nenhum; o dado é o mesmo `worn` que já vestia.
- **O começo, o meio e o fim:** o filtro só aparece com morador; no começo, a bolinha só confirma o ativo.
- **Quem já joga:** nada muda na regra; a bolinha fica legível.
- **A complexidade:** não entra sistema nem recurso; a cor sai do que já existe (a paleta do desenho).

## O que muda para quem joga

No baú, a bolinha do item na grade passa a ser da cor do bichinho que o está usando, e a mesma bolinha aparece ao lado
do nome dele no "Quem veste" e no "com …" da lista. Trocando de bichinho no filtro, as bolinhas mostram o que cada um
veste. O mouse por cima (ou o leitor de tela) diz "Vestido por …".

## As etapas (um commit)

1. O `color` de cada um no `pet.chest`, a bolinha na grade, no filtro e na lista, o `title` e o `aria-label`, o CSS, o
   teste em `tests/test_pet.py` e o `docs/design.md`.

## Os riscos

- **Duas cores parecidas:** a cor é atalho e o nome está ao lado; a bolinha não é o único sinal.
- **A cor do corpo clara no tema claro:** a bolinha mantém o anel de 2 px do fundo, o mesmo de antes, e tem 9 px no
  nome e 8 px no bloco.

## O que o dono decide

Nada: é o que ele pediu, no degrau 1. Rascunho da resposta para a caixa:

> Feita. No baú, a bolinha do item na grade agora é da cor do bichinho que o está usando, e a mesma bolinha aparece ao
> lado do nome dele no "Quem veste" e no "com …" da lista. O mouse por cima diz "Vestido por …". Obrigado pela ideia!
