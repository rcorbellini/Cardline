# Talentos v2: a rodada 5, o combate (21/12/2026)

> As habilidades da v2 saem da arena e entram na defesa e nos chefões, pelo motor único, com a regra do protegido e a sobra da
> garra. Itens do checklist (`docs/bichinho-talentos-v2-checklist.md`): o I12, o P1, o P2, o P4, o P5 e a fotografia. O P3 e o I10
> ficam fora. Tudo desligado no jogo (`petskills.ON = False`): a régua `scripts/bichinho_v2_igual.py` confere que a chave
> desligada é a versão de antes.

O eixo é a identidade das builds (o pedido do dono de 16/12/2026), e o equilíbrio é a grade de proteção:

- o golpe: rápido, um alvo, crítico, de longe;
- o arcano: área, bom contra a casca, sofre com o imune;
- o tanque: aguenta, puxa, bate com o reflexo e a defesa.

## Como medi

- **A régua nova** (`scripts/bichinho_v2_combate.py`): a célula da régua equilibrada (o lendário no 400, o conjunto do tipo, o item
  da faixa, a árvore v2, nos elementos maré, brasa e rocha), com a v2 **com** as habilidades na defesa e nos chefões e **sem**
  elas (a ficha sem a habilidade: a v2 de antes desta rodada, com a garra da v2 nos dois). As partes: `defesa`, `imune`, `grupo`,
  `janela` e `real` (a docstring diz o que cada uma mede).
- **O muro em degraus:** a busca ao meio de `bichinho_muro.wall` pula com o ruído de uma rodada só (o tanque com a Investida na
  maré dava 2.000 → 1.664 e, na conta em degraus, 1.900 → 1.850). Nesta rodada o muro é 1.000 + 50 × as rodadas passadas de
  1.000 a 2.400, de 50 em 50.
- **A arena:** `scripts/bichinho_habilidades.py` (o duelo e o ciclo no 400, 24 lutas) e `scripts/bichinho_equilibrio.py matriz
  --v2 --habilidades --so-triangulo` (no 220 e no 400), cada um com a regra nova e com a variante `--ajuste sobra=0`.
- **A sala de verdade:** os seis bichinhos vivos de nível mais alto de uma cópia do banco (só lendo; níveis 604, 514, 506, 233,
  146 e 135), na Reunião, 12 rodadas, uma por trio.

## I12: a garra que passa do teto

**O problema.** Com a garra da v2 (o teto de dois poderes), o que enchia acima do teto se perdia. Na régua das habilidades
(com a sobra desligada, `sobra=0`), a garra perdida no teto, em poderes por minuto vivo:

| habilidade | duelo | ciclo |
|---|---:|---:|
| Avatar | 72,6 | 79,6 |
| Leque | 34,7 | 32,6 |
| Meteoro | 32,7 | 33,1 |
| as outras seis | 0 | 0 |

Só o arcano perde: as três dele seguram o poder esperando a ocasião (o modo, os dois alvos, o ponto).

**A regra (a opção mais legível das duas pedidas):** o que passa do teto fica guardado como sobra, até um poder, e sai somado ao
próximo estouro dele, seja o poder comum, o estouro do Avatar ou o Meteoro que cai. "O que transborda vai no próximo": a mesma
frase para os três, em vez de um Meteoro maior só para o Meteoro. O resto, acima de um poder de sobra, ainda se perde.

A medida (padrão contra `sobra=0`):

A régua das habilidades no 400 (24 lutas; a vitória com a rede e a garra perdida, em poderes por minuto vivo), `sobra=0` → padrão:

| habilidade | duelo: vitória | duelo: perdida | ciclo: pontos | ciclo: perdida |
|---|---|---|---|---|
| Avatar | 0,56 → 0,64 | 72,6 → 26,5 | 1,04 → 1,10 | 79,6 → 33,7 |
| Leque | 0,48 → 0,51 | 34,7 → 6,3 | 1,13 → 1,16 | 32,6 → 7,6 |
| Meteoro | 0,51 → 0,58 | 32,7 → 5,3 | 1,07 → 1,09 | 33,1 → 8,1 |
| Fúria | 0,51 → 0,45 | 0 | 0,91 → 0,91 | 0 |
| Tiro | 0,44 → 0,39 | 0 | 0,95 → 0,91 | 0 |
| Cambalhota | 0,39 → 0,35 | 0 | 0,91 → 0,88 | 0 |

O triângulo (`bichinho_equilibrio.py matriz --v2 --habilidades --so-triangulo`, 16 lutas por par; tanque > golpe · golpe >
arcano · arcano > tanque):

| sobra | 220 | 400 |
|---|---|---|
| 0 (a garra se perde) | 75,5% · 34,3% · 90,2% | 70,0% · 62,8% · 80,7% |
| até meio poder (`sobra_top=0.5`) | — | 70,0% · 54,6% · 87,6% |
| até um poder, em todo estouro (o padrão de agora) | 75,5% · 23,5% · 94,9% | 70,0% · 50,1% · 89,6% |

**A sobra em todo estouro quebra a grade:** é um reforço puro do arcano (só ele segura o poder), o golpe contra o arcano cai de
62,8% (o aceito pelo dono: 63%) para 50,1% no 400 e para 23,5% no 220, e o arcano/folha/avatar vira soberano ("ninguém a vence").
Até meio poder ainda tira 8 pontos do golpe.

**Pela metade (para retomar):** o código tem os três jeitos (`petskills.surplus_mode`, `V2["sobra"]`: 0 se perde; 1 todo
estouro, o padrão de agora com a garra da v2; 2 só o Meteoro guarda, "o Meteoro maior") e o teto (`V2["sobra_top"]`). Falta
medir o jeito 2 no triângulo (`--ajuste sobra=2`, no 220 e no 400; a rodada foi interrompida) e, conforme der, trocar o padrão:
o jeito 2 se mantiver o 400 perto de 63% e o arcano sem soberana; senão o 0, e o I12 volta ao dono. A chave segue desligada,
então nada disso chega ao jogo.

## P1: as habilidades na defesa e nos chefões

A ficha da defesa e a dos chefões ganham a habilidade pelo `petfighter._skill` (a mesma conta da arena, `petskills.sheet`); a
defesa e a Reunião só leem a ficha. Sem rede no meio da luta, a habilidade sai no Automático: pronta (a garra e a recarga) e na
ocasião dela naquele campo. A regra de cada uma está em `petskills.FIELDS`, para a página e o manual:

| habilidade | defesa | chefões |
|---|---|---|
| Fúria | cinco acertos seguidos no mesmo monstrinho | cinco acertos no mesmo chefão (a cria não conta) |
| Tiro certeiro | não erra (nem no esquivo) e sempre crita | sai sempre que está pronto |
| Cambalhota | quando um monstrinho chega para morder; no Forte, não sai | quando um chefão o alcança |
| Leque | dois ou mais ao alcance | dois alvos ou mais (os irmãos, as crias); contra um chefão sozinho, não sai |
| Meteoro | cai no ponto do monstrinho | cai no ponto do chefão (pega as crias e o irmão do lado) |
| Avatar | cada golpe vira um estouro | igual |
| Investida | salta até o monstrinho (no Forte, o posto fica) e atordoa em volta | salta até o chefão e o atordoa (até 2 s; de novo logo depois, a metade) |
| Brado | quando mordem um amigo: quem está perto morde só nele; sozinho ou no Forte, não sai | quando um chefão bate num amigo perto: os chefões em volta vêm nele |
| Carapaça | quando mordem nele; no Forte, não sai | quando um chefão vem nele; devolve 15% a cada um a parte dele |

A garra da v2 vale para todos nos dois campos, com e sem habilidade ("a opção 1 para todos"). O atordoado do chefão usa o teto e o
retorno decrescente da arena (`CAPS["stun"] = 2`, `DR_K = 0,5`, `DR_WIN = 4`); na sala de sempre, o chefão fica 6 s atordoado por
rodada.

**O Brado mudou depois da primeira medida.** Saía com "alguém mordendo o time", e sozinho no lugar o time é ele: gastava a garra de
um poder para chamar quem já o mordia. No Forte, parava os monstrinhos por três segundos e trocava um poder por isso. O muro em
degraus do tanque com o Brado, a média dos três elementos:

| lugar | sem a habilidade | o Brado antes | o Brado agora |
|---|---:|---:|---:|
| Forte | 1.817 | 1.717 | 1.817 |
| Praça | 1.783 | 1.783 | 1.783 |
| Abismo | 1.783 | 1.783 | 1.783 |

Agora ele pede um amigo sendo mordido, a mesma ocasião dos chefões, e no Forte não sai, como a Carapaça e a Cambalhota.

### A defesa com as habilidades (a fotografia)

O tempo para limpar no nível 900 (todos passam), a média de três elementos, sem → com:

| lugar | golpe (Fúria · Tiro · Cambalhota) | arcano (Leque · Meteoro · Avatar) | tanque (Investida · Brado · Carapaça) |
|---|---|---|---|
| Praça | 76→76 · 76→80 · 76→80 | 70→70 · 70→70 · 70→72 | 91→91 · 91→95 · 91→97 |
| Dunas | 69→69 · 69→71 · 69→71 | 70→71 · 70→69 · 70→70 | 86→86 · 86→87 · 86→88 |
| Abismo | 73→73 · 73→73 · 73→72 | 72→71 · 72→71 · 72→73 | 83→82 · 83→84 · 83→85 |
| Cidadela | 68→68 · 68→69 · 68→68 | 69→68 · 69→67 · 69→68 | 73→76 · 73→77 · 73→78 |
| Geleira | 72→72 · 72→71 · 72→71 | 72→72 · 72→71 · 72→72 | 81→83 · 81→82 · 81→85 |
| Pântano | 69→69 · 69→69 · 69→69 | 67→67 · 67→68 · 67→67 | 74→73 · 74→78 · 74→79 |
| Forte | 77→77 · 77→77 · 77→77 | 79→79 · 79→79 · 79→79 | 85→86 · 85→89 · 85→85 |

(medido antes da mudança do Brado: o Brado sozinho agora é igual ao "sem".) A habilidade troca um golpe ou um poder por um efeito,
então o tempo de limpar quase não se mexe: no máximo +5 s (o Tiro e a Cambalhota na Praça, a Carapaça no Pântano). Nenhuma deixa
de passar no 900. O lugar continua sendo o contra de cada build, como o dono decidiu: o tanque é o mais lento em todos.

O muro na Praça, em degraus, a média dos três elementos:

| build | habilidade | sem | com |
|---|---|---:|---:|
| golpe | Fúria, Tiro, Cambalhota | 2.100 | 2.100 |
| arcano | Leque | 2.133 | 2.150 |
| arcano | Meteoro | 2.133 | 2.150 |
| arcano | Avatar | 2.133 | 2.133 |
| tanque | Investida | 1.783 | 1.717 |
| tanque | Brado | 1.783 | 1.783 |
| tanque | Carapaça | 1.783 | 1.750 |

Sozinho na defesa, o tanque paga a habilidade: a Investida −3,7% e a Carapaça −1,9% na Praça (no Abismo, +2,8% e +1,9%; no
Forte, a Investida −2,8%). São habilidades de grupo. Com um amigo no lugar:

| a dupla na Praça (de 1.500 a 3.500) | Investida | Brado | Carapaça |
|---|---|---|---|
| tanque + golpe | 2.117 → 2.117 | 2.117 → 2.117 | 2.117 → 2.100 |
| tanque + arcano | 2.150 → 2.150 | 2.150 → 2.150 | 2.150 → 2.150 |

Em dupla o custo some, mas o ganho também: quem decide o muro da dupla é o amigo. Na defesa, as habilidades do tanque são neutras.

## P2: o protegido

A regra é a de sempre, sem nada novo a decorar: o protegido não sente quem tem o elemento dele, o golpe não o fere, o estouro pega
os vizinhos e o combo com um amigo passa. Nas habilidades:

- o Tiro e a Fúria não o ferem (são golpe); o Meteoro, o Leque e o Avatar pegam quem está em volta dele;
- a Investida mira o vizinho dele (antes, o tanque saltava no protegido e gastava a habilidade à toa) e não o atordoa, nem nos
  chefões imunes ao elemento dele;
- o Brado não o chama; o Leque vai primeiro nos outros.

A leva protegida do bestiário (a página e a API, `petdefense.bestiary`, `you`) ganha a frase da habilidade de quem olha
(`petskills.IMMUNE`).

O muro na Praça com o protegido ÷ sem ele, em degraus (sem → com as habilidades):

| build | habilidade | maré | brasa | rocha |
|---|---|---|---|---|
| golpe | as três | 1,00 → 1,00 | 1,00 → 1,00 | 1,00 → 1,00 |
| arcano | Leque | 1,00 → 1,00 | 1,00 → 1,00 | 0,98 → 1,00 |
| arcano | Meteoro | 1,00 → 1,00 | 1,00 → 1,00 | 0,98 → 1,00 |
| arcano | Avatar | 1,00 → 1,00 | 1,00 → 1,00 | 0,98 → 0,98 |
| tanque | Investida | 0,90 → 0,88 | 0,83 → 0,81 | 0,81 → 0,76 |
| tanque | Brado | 0,90 → 0,88 | 0,83 → 0,79 | 0,81 → 0,86 |
| tanque | Carapaça | 0,90 → 0,86 | 0,83 → 0,81 | 0,81 → 0,83 |

Sem regressão que inviabilize: o golpe e o arcano não sentem o protegido no 400 da Praça, com ou sem habilidade. O tanque já é
quem mais sente hoje (0,81 a 0,90) e fica a até duas rodadas disso (medido antes da mudança do Brado). O farm herdado não muda:
com a chave desligada, as fichas e as lutas são as de hoje.

## P4: os chefões em grupo

A Reunião com a sala de seis no 400 (o item da faixa), 8 Reuniões por sala, até o trio cair ou 36 rodadas. "Segura" é a parte
dos golpes dos chefões que caem no tanque; a parte do dano é o que paga o prêmio.

| sala | rodadas | vence | o tanque segura | quedas por hora (golpe) | a parte do dano (golpe · arcano · tanque) |
|---|---|---|---|---|---|
| 2·2·2 | 3,5 → 3,2 | 100% | 41% → 50% | 10,3 → 6,9 | 27→29% · 21→19% · 2→2% |
| golpe no lugar do tanque | 3,0 → 2,8 | 100% | 8% → 18% | 4,5 → 2,7 | 23→25% · 15→12% · 2→1% |
| arcano no lugar do tanque | 3,0 → 2,8 | 100% | 10% → 15% | 10,5 → 7,4 | 23→25% · 17→16% · 2→2% |
| tanque no lugar do golpe | 4,9 → 4,9 | 100% | 50% → 59% | 15,7 → 10,2 | 43→44% · 24→24% · 3→2% |
| tanque no lugar do arcano | 4,4 → 3,9 | 100% | 56% → 64% | 8,2 → 7,5 | 32→34% · 28→27% · 2→2% |
| arcano no lugar do golpe | 4,0 → 4,0 | 100% | 36% → 44% | 14,6 → 14,6 | 36→36% · 20→20% · 3→2% |
| golpe no lugar do arcano | 3,6 → 3,0 | 100% | 38% → 48% | 3,7 → 3,0 | 27→28% · 15→13% · 2→1% |
| sem tanque | 2,6 → 2,5 | 100% | — | 3,4 → 1,2 | 20→21% · 14→12% · — |

Os usos por rodada na sala de sempre: Meteoro 6,0, Fúria 5,3, Tiro 4,7, Avatar 3,8, Investida 3,8, Brado 3,3, Leque 3,2,
Cambalhota 1,9, Carapaça 0,8.

O que a tabela diz:

- **As identidades aparecem:** o tanque segura mais (41% → 50% na sala de sempre, até 64% com três tanques), o golpe cai menos
  (10,3 → 6,9 por hora) e faz a maior parte do dano, e o arcano divide o dano em área.
- **O tanque não tem papel na vitória:** todas as salas vencem 100%, e a sala sem tanque é a mais rápida (2,5 rodadas, contra 3,2
  da sala de sempre). O tanque faz 2% do dano, então, pelo prêmio por parte, ele quase não ganha. Isso já era assim sem as
  habilidades: as habilidades aumentam o quanto ele segura, mas a Reunião no 400 com o item da faixa não ameaça ninguém (nenhum
  irmão cai em uma rodada) para que segurar valha.

## P5: o chefão que cai em segundos

A primeira queda de um irmão e o primeiro uso de cada habilidade do tanque (16 sementes; a mediana):

| campo e item | a primeira queda | Brado | Carapaça | Investida | o tanque usa antes da queda (Brado · Carapaça · Investida) |
|---|---|---|---|---|---|
| evento, item da faixa | 718 s | 3 s | 19 s | 6 s | 44% · 25% · 50% |
| Reunião, item da faixa | não cai na rodada | 2 s | 8 s | 6 s | — |
| Reunião, item 3.920 | 87 s | 2 s | 9 s | 6 s | 71% · 57% · 29% |
| Reunião, item 7.840 | 55 s | 2 s | 8 s | 6 s | 58% · 33% · 42% |

Na sala de verdade (os seis mais fortes do banco, três arcanos com o Leque, dois tanques com a Investida e um sem build):

| | a primeira queda | o trio inteiro | o primeiro uso do tanque |
|---|---|---|---|
| hoje | 47 s (em 92% das rodadas) | 57 s (em 50%) | — |
| a árvore e a garra da v2, sem as habilidades | 31 s (100%) | 57 s (83%) | — |
| a v2 com as habilidades | 21 s (100%) | 50 s (83%) | Investida, 5 s |

O que isso diz:

- **A janela existe:** o tanque usa a primeira habilidade em 2 a 9 s, antes de qualquer queda medida (a mais cedo, 21 s na sala de
  verdade). O "chefão que cai em segundos" não tira a vez do tanque; tira o motivo de segurar, porque a luta acaba antes de o
  chefão ferir alguém.
- **O que encurta a luta é a árvore v2, não as habilidades:** na sala de verdade a primeira queda vai de 47 s para 31 s só com a
  árvore e a garra da v2; as habilidades levam a 21 s.
- **Começar com meia garra** (`V2["garra_inicio"]`, como a arena) adianta o primeiro uso do tanque em 1 a 3 s e não muda a
  primeira queda (712 s no evento; 93 s e 55 s na Reunião): não resolve, e não proponho.

## A fotografia com a chave ligada contra a desligada

- **A arena (o triângulo):** a tabela do I12 (no 220 e no 400, com e sem a sobra). O jeito 2 da sobra ainda não foi medido.
- **A defesa:** as tabelas do P1 (o tempo de limpar, a passagem no 1.900 e o muro na Praça).
- **Os chefões:** as tabelas do P4 e do P5.
- **A chave desligada:** `bichinho_v2_igual.py` com a cópia do banco e o mesmo instante, contra o commit de antes desta rodada e
  contra a base 927f072: 0 campos diferentes, nenhum campo novo, 31 de 31 lutas iguais (as 13 da arena e, novas nesta rodada, a
  defesa na Praça e no Forte dos mais fortes, o evento na Praia e a Reunião do trio).

## O estado de cada item (21/12/2026, a rodada parou pelo limite de uso)

| item | estado |
|---|---|
| I12 | **pela metade:** a sobra está no código e medida; em todo estouro quebra o triângulo. Falta medir o jeito 2 (só o Meteoro) e escolher o padrão |
| P1 | feito: as nove na defesa e nos chefões pelo motor único, a regra de cada campo em `FIELDS`, testes; o Brado só com um amigo |
| P2 | feito: a regra do protegido nas habilidades, a frase no bestiário, a Investida mira o vizinho; sem regressão que inviabilize |
| P4 | medido; o papel do tanque nos chefões em grupo vai ao dono (abaixo) |
| P5 | medido: a janela existe (o primeiro uso em 2 a 9 s, a primeira queda em 21 s ou mais); a meia garra no começo não resolve |
| fotografia | a defesa e os chefões feitos; a arena só com a sobra 0, meio e um (falta o jeito 2) |
| chave desligada | `bichinho_v2_igual.py`: 0 campos diferentes, 31 de 31 lutas iguais (medido antes dos jeitos da sobra, que só valem com a garra da v2) |

## O que o dono decide

1. **O papel do tanque nos chefões em grupo (P4 e P5).** Hoje ele segura, mas segurar não decide nada: a sala vence sem ele e
   mais depressa, e o prêmio por parte do dano quase não lhe paga.
   - **A (recomendada): o prêmio da Reunião conta a parte do que ele segurou, ao lado da parte do dano.** É ligar o que existe (o
     placar já guarda os golpes recebidos; o degrau 2 da escada) e não muda a luta. O tanque que segura metade dos golpes leva uma
     parte que hoje vai toda para quem bate.
   - B: o chefão da Reunião bate mais forte nos que não são tanque (a fúria já existe), para que a sala sem tanque perca. Muda a
     luta de todos e passa pelo `bichinho-chefoes`.
   - C: deixar como está: o tanque vale na defesa (o lugar é o contra) e na arena, e nos chefões é a escolha de quem gosta.
2. **O atordoado da Investida no chefão.** O chefão fica 6 s parado por rodada, com o teto da arena. A ficha dos chefões não tem
   chefão imune a atordoar; mudar o jeito de algum (o Golem que não para, por exemplo) passa pelo `bichinho-chefoes`. Recomendo
   manter assim e levar à ficha quando a v2 ligar.
3. **O tanque sozinho na defesa paga a habilidade** (a Investida −3,7% e a Carapaça −1,9% no muro da Praça). Recomendo aceitar:
   são habilidades de grupo, e o lugar já é o contra de cada build.
