# Os monstrinhos protegidos do nível 1000 em diante (19/11/2026)

**No ar desde 19/11/2026** (a opção B, com o combo atravessando, começando no 1000; `petdefense.PROTECTED`). A decisão
está em `docs/decisoes.md`.

A proposta para o pedido do dono: "bichos com proteção que deixa eles imunes a algo, por exemplo a um elemento
específico ou a golpe. Talvez não uma leva inteira logo de início quando aparecem, mas isso é para o nível 1000+ no
mapa". A ideia é dele. Aqui ficam a medida, as opções e a recomendação.

A régua: `uv run python scripts/bichinho_imunes.py` (lê o banco só para ler e mede sem mexer no jogo, com um gancho
numa cópia de `petdefense`).

## Resumo

- **No nível 1000, o muro é um penhasco.** O dano do bichinho cresce com o item no mesmo ritmo da vida dos monstrinhos,
  então ele mata tudo com um acerto até um nível e, no seguinte, deixa passar muitos de uma vez. O bichinho do
  administrador passa todos os níveis até o 1751 e, no 1752, deixa 23 chegarem na casa.
- **Proteção que só divide o dano não aparece.** O muro anda no logaritmo da força: tirar 75% do dano (a dose do "Imune"
  do covil) vale no máximo uns 19 níveis. Na medida, custou de 0 a 19 níveis.
- **A imunidade a golpe ou a poder também não morde.** Todo bichinho tem os dois canais, e o outro canal sozinho ainda
  mata. Mesmo com levas inteiras imunes, custou de 0 a 47 níveis.
- **A imunidade ao próprio elemento é a única que muda o jogo.** O monstrinho imune ao elemento do bichinho passa direto e
  tira uma vida da casa. A pergunta deixa de ser "quanto dano" e passa a ser "quantas vidas", e quem responde é a força
  **vida**, que hoje quase não pesa no fim do jogo.
- **A recomendação:** um jeito novo das levas, o **protegido**, do 1000 em diante. Um monstrinho em quatro da leva é imune
  ao próprio elemento. Do 1500 em diante, um em três; do 2000 em diante, um em dois. Fora do Forte.
- **O combo atravessa a proteção** (o dono, 19/11/2026: "o motivo de ser imune a um elemento é precisar de ajuda de
  alguém, aí sai golpe combinado que deveria dar para passar"). Com qualquer amigo no lugar, até um do mesmo elemento ou
  um bem mais fraco, o muro volta quase inteiro (de −4 a −15 níveis). Sozinho, custa 218 níveis.
- **Imune a todos os poderes está descartado** (o dono, 19/11/2026: "imune a todos os poderes não é algo legal").

## O que existe hoje (medido em 19/11/2026)

**Quem chega no 1000:** de 47 recordes, duas contas passaram do 1000 e quatro passaram do 500. Os dois do 1000 são no
Pico (1.602 e 1.258), e os quatro maiores recordes também.

**De onde vem o dano** (`bichinho_imunes.py`, sozinho, no lugar onde cada um está, na rodada antes do muro):

| bichinho | elemento | lugar | muro | golpe | poder | fogo |
|---|---|---|---:|---:|---:|---:|
| #12 | raio | Pico | 1.752 | 64% | 31% | 5% |
| #72 | brasa | Cidadela | 1.133 | 4% | 90% | 6% |
| #14 | rocha | Forte | 952 | 22% | 78% | 0% |
| #90 | brasa | Gruta | 576 | 91% | 4% | 5% |

As builds são bem diferentes (#72 é quase só poder; #90 é quase só golpe). Mesmo assim, tirar um canal mal mexe no muro.

**O que o jogo já tem de proteção** (a busca das alavancas: `--busca "imun|resist|armor"`):
- **Na defesa:** a casca (besouro 0,45, tatu 0,5 e os vizinhos), a esquiva (assombração 0,3), o jeito blindado (+0,2 de
  casca, do 100) e o esquivo (+0,15, do 200). Todos protegem só do golpe; o poder "atravessa" e "não erra". O furioso (do
  300) voa, então fica imune à lentidão. Não existe nada que segure o poder.
- **No covil:** a mecânica da semana "Imune" (`petlair.AFFIXES`): o chefão leva um quarto do dano de um elemento sorteado
  (`petdefense.simulate`, `lair["immune"]`).

## As medidas: o muro com cada proteção

Imunidade total (fator 0) só do nível 1000 em diante, no Pico. "Rampa": um monstrinho em quatro de cada leva até o 1500,
um em três até o 2000 e um em dois depois.

| proteção | dose | #12 raio (muro 1.751) | #72 brasa (1.186) |
|---|---|---:|---:|
| golpe | leva inteira, uma em três | −7 | 0 |
| poder | leva inteira, uma em três | −1 | −17 |
| golpe | leva inteira, todas | −14 | 0 |
| poder | leva inteira, todas | −1 | −47 |
| próprio elemento | 75% do dano, uma leva em três | −6 | 0 |
| próprio elemento | leva inteira, uma em três | **−619** | 0 |
| próprio elemento | um em quatro, todas as levas | −5 | 0 |
| próprio elemento | um em dois, todas as levas | **−752** | 0 |
| **próprio elemento** | **rampa (recomendada)** | **−217** (para no 1.534) | 0 |
| próprio elemento, rampa | com vida 600 (20 vidas na casa) | −5 | 0 |

**Com ajuda, e o combo atravessando** (o #12 no Pico, na rampa; o muro do time sem a proteção entre parênteses):

| quem ajuda | o combo atravessa | o combo também para |
|---|---:|---:|
| ninguém | −218 (1.752) | −218 |
| uma cópia dele (o mesmo elemento: só o combo passa) | **−15** (1.774) | −240 |
| #72, brasa, forte | −14 (1.766) | |
| #14, rocha, nível 103 | −4 (1.777) | |
| #90, brasa, nível 59 | −11 (1.757) | −11 |

- **O amigo do mesmo elemento só ajuda pelo combo:** com o combo atravessando, o time perde 15 níveis; se o combo
  também parasse, perderia 240. É a regra do dono funcionando: a ajuda é o combo.
- **O amigo de outro elemento resolve de qualquer jeito,** até o #90, de nível 59, porque o golpe dele pega no
  protegido.

**Como ler:**
- O #72 é brasa no Pico (raio) e não sente a imunidade ao elemento, porque 70% dos monstrinhos de um lugar têm o
  elemento dele. A imunidade ao elemento pesa em quem defende **em casa**. Em casa, no Vulcão, a rampa custou 1 nível ao
  #72: ele tem 16 vidas na casa e um em quatro não passa disso.
- O #12 tem 13 vidas (10 + 212 de vida ÷ 60). Na rampa, do 1500 em diante passam uns 15 imunes por rodada, e ele para no
  1.534. Com a vida em 600 (20 vidas), volta ao penhasco do dano (1.752).
- **No Forte** o monstrinho imune para no cristal e morde até o fim: o #12 no Forte cai de 1.749 para 1.000. O Forte fica
  de fora. Na sobrevivência (Bosque, Abismo), o custo para o #12 foi de 2 e 8 níveis, porque esses lugares não são raio.

## O que os jogos do gênero ensinam

- **Diablo II:** no Inferno, a resistência acima de 100% vira imunidade, e só uns poucos jeitos de quebrá-la existem
  ([Blizzard](https://news.blizzard.com/en-us/article/23827590/diablo-ii-resurrected-ladder-season-two-has-concluded)).
  A reclamação mais repetida é que o jogo empurra para um elemento só e depois põe imunes a ele em toda parte
  ([fórum](https://us.forums.blizzard.com/en/d2r/t/elements-immunity/1014),
  [fórum](https://us.forums.blizzard.com/en/d2r/t/could-we-please-get-rid-of-immunes/125881?page=9)). Quem defende diz
  que a imunidade pede um segundo tipo de dano ou um companheiro de grupo.
- **Path of Exile:** na 3.18.0d, as imunidades dos modificadores dos monstros viraram "efeito reduzido em 80%"
  ([notas](https://www.pathofexile.com/forum/view-thread/3274608),
  [resumo](https://www.player.one/path-exile-substantial-changes-some-monster-modifiers-implemented-patch-147713)).
  O argumento dos jogadores: o monstro imune trava a build inteira e para o progresso
  ([fórum](https://www.pathofexile.com/forum/view-thread/1343158)).
- **A lição para cá:** a imunidade que **trava** o bichinho é a do Diablo II, e é ruim. A que **custa** alguma coisa (as
  vidas) e tem respostas que o jogo já dá (a vida, um amigo de outro elemento, outro lugar) fica com a parte boa: pede um
  segundo jeito de jogar sem fechar a porta. O "efeito reduzido" do Path of Exile não serve aqui, porque no logaritmo do
  muro ele some (a linha dos 75% na tabela).

## A escada

1. **Ajustar um número:** não basta. Subir a casca do blindado ou a esquiva vale poucos níveis (o logaritmo) e só
   protege do golpe.
2. **Ligar o que existe:** é aqui que a resposta mora. O monstrinho imune vira uma vida perdida, e as vidas vêm da força
   vida (`fighter`, `lives`) e dos amigos de outro elemento (os postos 2 a 4). Nenhuma peça nova de resposta.
3. **Recontextualizar:** o "Imune" do covil (`lair["immune"]`) vai para a defesa, com o elemento do próprio monstrinho no
   lugar do elemento sorteado da semana. O sorteio da semana quebraria a regra da defesa ("o mesmo nível dá sempre o mesmo
   resultado").
4. **Estender (onde a proposta parou):** mais um jeito em `petdefense.MODS`, ao lado de veloz, blindado, gigante,
   esquivo e furioso, do 1000 em diante. Família: os jeitos das levas. Nenhum sistema, recurso, tela ou sorteio novo.
5. **Criar:** não precisa.

**O pilar:** o idle (o fim do jogo da defesa ganha uma pergunta nova) e o social leve (o amigo de outro elemento resolve).
A personalidade não pesa direto.

## As opções

| | A. Imune a golpe ou a poder | B. Protegido do próprio elemento, na rampa (recomendada) | C. Protegido, só reduzindo o dano |
|---|---|---|---|
| O que é | um tipo de leva que não leva golpe (ou poder) | um em quatro de cada leva imune ao elemento dele, até um em dois | o "Imune" do covil (75% a menos) |
| Custo no muro, medido | 0 a 47 níveis | 217 níveis para quem defende em casa com pouca vida; 0 a 5 com vida 600; 0 fora de casa | 0 a 19 níveis |
| A escolha que cria | nenhuma: o outro canal resolve sozinho | vida contra dano, defender em casa ou fora, chamar um amigo de outro elemento | nenhuma |
| Risco | um rótulo sem efeito (a escolha falsa) | o #12 do administrador para hoje no 1.603; a vida vira obrigatória no topo | nenhum, e nenhum efeito |

**Por que B:**
- É a única que muda alguma coisa no 1000.
- O que ela pede já existe e quase não vale hoje. A vida dobrada mexia 11 níveis no muro (`docs/bichinho-mecanicas.md`,
  as contas de bolso); aqui, 600 de vida valem 212 níveis.
- Ela tira o melhor lugar óbvio do topo: o lugar do próprio elemento (+10% em casa) deixa de ser sempre o melhor.

**A opção A só faz sentido** se o dono quiser imunidade a golpe pelo sabor (a leitura "esse aí só cai no poder"). Nos
números de hoje ela não pesa: para pesar, um canal teria de ficar fraco demais para matar sozinho, e isso seria mexer nas
builds, não nos monstrinhos.

## O que muda para quem joga (opção B)

- Do nível 1000 em diante, algumas levas trazem monstrinhos com o selo de protegido: "Não sente o próprio elemento: o
  bichinho do mesmo elemento não o machuca". A leva mostra o jeito como mostra "veloz" e "blindado".
- Quem defende fora do elemento do lugar não sente nada.
- Quem defende em casa perde uma vida da casa por protegido que passa. A resposta principal é **chamar alguém**: com
  um amigo no lugar, o combo atravessa a proteção, e o amigo de outro elemento ainda bate direto. Sem amigo, as saídas são
  mais vida (até 30 vidas, com 1.200 de vida) ou defender num lugar de outro elemento.
- **O bichinho do administrador (#12, raio, no Pico, nível 1.603 hoje):** pela medida, para de subir no 1.534 com 13
  vidas. A defesa nunca volta de nível: ele segura o 1.603 e continua ganhando o saque de segurar, mas só sobe de novo com
  mais vida, um amigo ou outro lugar. Os recordes guardados não mudam.

## As etapas (cada uma num commit, quando o dono aprovar)

1. **A regra:** `MODS["protegido"]` (do 1000, só fora do Forte) com a parte da leva pela rampa; `hurt` passa a olhar
   `m["immune"]` além de `lair["immune"]`, menos no combo (`kind == 5`); o texto em `_MOD_TEXT`. Testes em
   `tests/test_pet.py`: o protegido não perde vida para o mesmo elemento, perde para outro e para o combo, não aparece
   antes do 1000 e nem no Forte.
2. **A página:** o selo do protegido na leva e na cena. O desenho vai para o agente `bichinho-arte` (o que ele precisa
   mostrar: o monstrinho com um contorno do próprio elemento, legível no celular, e o golpe que não pega, sem número).
3. **O mapa e as decisões:** `docs/bichinho-mecanicas.md` (os jeitos das levas) e `docs/decisoes.md`.

## Os riscos

- **A vida vira obrigatória no topo.** É o objetivo, mas só para quem defende em casa. Medir de novo uma semana depois.
- **O penhasco continua.** A proteção cria um segundo muro (as vidas), não alisa o primeiro. O penhasco do dano é outro
  problema, para outra conversa.
- **O tempo de simulação:** não muda (é uma comparação a mais no `hurt`).
- **O covil:** o "Imune" de lá continua com 75% a menos, e a medida daqui sugere que ele também pesa pouco. Fica anotado,
  sem mexer.

## O que o dono decide

1. **A opção:** B, com o combo atravessando (o que o dono pediu em 19/11). A e o "imune a todos os poderes" saíram.
2. **Sozinho dá para passar?** Hoje sim, com muita vida (com 600 de vida, o #12 perde só 5 níveis). Isso mantém o social
   leve: quem não tem amigo no topo não trava de vez. Se o dono quiser que a ajuda seja obrigatória mais acima, o
   degrau do 2000 vira a leva inteira (uns 45 protegidos por rodada, mais que as 30 vidas do teto).
3. **A rampa:** um em quatro no 1000, um em três no 1500 e um em dois no 2000. Ou começar mais suave e conferir.
4. **O próprio bichinho dele:** a regra para o #12 no 1.534. Começar no 1000 como ele pediu, ou começar acima do recorde
   de hoje (por exemplo, no 1.700) para ninguém parar já no primeiro dia.
