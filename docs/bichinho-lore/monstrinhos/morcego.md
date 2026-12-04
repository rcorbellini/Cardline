# O Morcego, o ladrão de cereja da Praça

A lore e a identidade do Morcego da Praça. O modelo está no `README.md` desta pasta. No código: `petdefense.MONSTERS["morcego"]`
(a regra), `PET_MON.morcego` (o desenho de hoje) e `PET_EL` (a cor). As espécies dos outros lugares (o Morcego-de-cinza, a
Gaivota-brava, a Mariposa…) têm a pele delas e não entram aqui.

## O ponto inicial (03/12/2026)

| O quê | O que já existia |
|---|---|
| O nome e o texto | "Morcego: rápido e voa: a lentidão não pega." |
| A regra | vida 0,55, velocidade 14, voa, desde o nível 4: o segundo monstrinho que quem joga encontra |
| O lugar | a Praça (os de sempre), o Forte e as levas da fronteira |
| O desenho de hoje | de frente, num quadro de 28×28 com 1 pixel por unidade: as asas de membrana com os dedos, as orelhas com o rosa, os olhos vermelhos, os caninos, o corpo todo na cor do elemento |

## A identidade (proposta, espera o dono)

O ladrão de cereja da Praça: rápido, atrevido e guloso. Mora no forro das casinhas atrás da Praça e desce de noite (e de
dia, quando a defesa abre o portão) atrás da fruta das cerejeiras e da barraca. Não quer brigar: quer passar rápido com a
fruta nos pés, e por isso ninguém o segura.

## A lore (proposta)

As cerejeiras da Praça foram plantadas para a festa da primavera e nunca pararam de florir, e onde tem fruta o ano todo
tem morcego. Eles dormem de cabeça para baixo no forro das casinhas e, quando o portão de cima abre, descem em bando: um
olho na cereja, outro no relicário. Quem pega uma cereja não larga mais, e voa com ela agarrada nos pés.

## A regra contada pela lore

| A regra | Na lore |
|---|---|
| rápido e voa | quer passar com a fruta, não brigar |
| a lentidão não pega | voa por cima do que prende quem anda |
| pouca vida | é pequeno e leve: a cereja pesa mais que ele |

## De onde sai cada parte do desenho (a opção A da proposta)

| Traço da identidade | No desenho |
|---|---|
| bicho de fruta | o focinho comprido de morcego de fruta, as orelhas grandes e o olho amarelo de bicho da noite |
| o ladrão de cereja | as duas cerejas da cerejeira da Praça agarradas nos pés |
| atrevido | a sobrancelha que desce para o meio e o dentinho de fora |
| a cor do elemento | na membrana das asas (o pelo é marrom, de morcego de verdade) |
| rápido | a asa grande de cá, com o braço, o cotovelo, o pulso, a unha e os quatro dedos, e a de lá menor e mais escura |

## As âncoras (o que não muda sem o dono)

- Ele é um morcego que voa, rápido, e a lentidão não pega.
- Nada de capa, presas de vampiro grandes ou olhos vermelhos brilhando (o vampiro é de outros jogos).

## O que mudou

- **03/12/2026:** o dono recusou as opções A e B ("Ficou feio, trabalhe em cima dessa referência") e mandou uma prancha
  do Morceguinho (fora do git: `~/.claude/uploads/7390d133-a69e-4ad3-92a2-3306bf945f14/e7076bae-image.webp`). O ladrão
  de cereja sai; a identidade fica a da prancha: ágil, curioso e travesso. O que tirar dela para o desenho:
  - o corpo redondo e peludo (a bola com os tufos na beira), roxo, com o tufo de pelo espetado no alto da cabeça;
  - as orelhas enormes, mais altas que o corpo, com o rosa por dentro e a beira escura;
  - os olhos grandes amarelos com a pupila escura e a sobrancelha brava descendo para o meio, os dois caninos brancos;
  - o tufo lavanda no peito (no adulto, a "barba" em zigue-zague);
  - as asas de membrana rosa com os ossos roxo-escuros e a beira em arcos; os pés laranja;
  - o elemento muda as asas (e tinge um pouco o corpo): as chamas na beira (Brasa), os cristais e as gotas (Maré),
    os raios em zigue-zague (Raio), as asas de folha com a nervura (Folha), as runas em círculo (Sombra); a Rocha fica
    com a asa de pedra;
  - as expressões: bravo (o padrão na defesa), rindo, assustado, dormindo e apaixonado;
  - a fase: o monstrinho normal usa o corpo do filhote ou do jovem (a bola com as asas pequenas) e o gigante, o do
    adulto (as asas grandes e a barba).
  O caminho no código é o da Gosma (`petGosmaCria`: a densidade da cena, a forma em unidades, a luz pela distância até a
  borda), num `petMorcegoCria` novo ligado por `petMonHD`. Ainda não começou.
