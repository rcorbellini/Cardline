# O Morcego, o morceguinho travesso da Praça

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

## A identidade

O morceguinho travesso da Praça (da prancha do dono, 03/12/2026): ágil, curioso e atrevido. É uma bola de pelo com
orelhas enormes, que mora no forro das casinhas atrás da Praça e desce em bando quando o portão de cima abre. Não quer
brigar: quer passar rápido, e por isso ninguém o segura.

## A regra contada pela lore

| A regra | Na lore |
|---|---|
| rápido e voa | bate as asas sem parar e passa por cima de tudo |
| a lentidão não pega | voa por cima do que prende quem anda |
| pouca vida | é uma bolinha de pelo |
| o gigante | o adulto: maior, com o tufo lavanda no peito |

## De onde sai cada parte do desenho (`petMorcegoCria`, 04/12/2026)

| Traço da identidade | No desenho |
|---|---|
| a bola de pelo | o corpo redondo com a beira serrilhada e o tufo espetado no alto |
| ouve tudo, curioso | as orelhas enormes, mais altas que a cabeça, com o rosa por dentro |
| bravo e atrevido | os olhos amarelos grandes com a sobrancelha descendo para o meio, e os dois caninos |
| rápido | as asas de membrana com o braço, o pulso, a unha e três dedos, a beira em arcos; 4 quadros batendo |
| o elemento | nas asas (e um pouco no corpo): as chamas na beira (Brasa), os cristais nas pontas (Maré), os ossos de raio (Raio), as asas de folha com a nervura (Folha), a runa em círculo (Sombra), a membrana rosa (Rocha, o "normal" da prancha) |
| o adulto (o gigante) | o tufo lavanda no peito, com as pontas do pelo para baixo |

## As âncoras (o que não muda sem o dono)

- Ele é o morceguinho da prancha: a bola de pelo, as orelhas enormes, os olhos amarelos bravos, os caninos e as asas
  que mudam com o elemento.
- Nada de capa nem de presas grandes de vampiro.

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
  borda), num `petMorcegoCria` novo ligado por `petMonHD`.
- **04/12/2026:** o Morcego da prancha entrou no jogo (`petMorcegoCria`). As expressões além da brava (rindo, assustado,
  dormindo, apaixonado) ficam para quando a cena tiver o momento delas.
