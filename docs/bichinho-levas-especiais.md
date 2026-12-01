# Levas especiais da defesa

A partir do nível 100, cada rodada de chefão traz um dos cinco desafios, na ordem: horda, investida rápida, chefão
regenerativo, onda prolongada e escudos. A sequência volta ao começo a cada 50 níveis. O chefão e as recompensas do
lugar continuam; no cerco de evento e no covil, as levas normais ficam suspensas. Nos graus (2.000, 4.000 e 6.000,
`docs/bichinho-graus.md`), cada chefão traz um desafio a mais, os seguintes da sequência, juntos.

- **Horda:** metade dos monstrinhos comuns vem em dobro e todos eles têm 65% da vida. O poder em área pode acertar vários.
- **Investida rápida:** os terrestres andam 80% mais depressa (50% no Forte). Se chegarem, tiram o dobro de vidas da
  casa ou do cristal, ou mordem 25% mais forte na sobrevivência. A lentidão em volta dos postos é 50% mais forte contra
  eles, até o limite de 75%.
- **Chefão regenerativo:** chega até o segundo 18, tem 35% mais vida (o dobro na sobrevivência) e recupera mais 3,5%
  da vida máxima por segundo. Um golpe direto que tire ao menos 5% da vida máxima suspende a cura por dois segundos.
  Fogo também interrompe a cura se ele puder queimar. Se chegar, tira 12 vidas da casa, 3 por mordida do cristal ou morde
  50% mais forte na sobrevivência. Os caçadores dão prioridade a ele quando está ao alcance.
- **Onda prolongada:** as entradas dos comuns se espaçam em 15% e há um inimigo extra a cada quatro (a cada dois na
  sobrevivência). O chefão entra na hora de sempre. As entradas dos comuns vão até 70 segundos da rodada de 100 segundos.
- **Escudos:** cada monstrinho comum tem dois acertos de proteção contra dano direto; efeitos como fogo e sangria passam.
  A reprise guarda cada acerto para a bolha sumir no momento certo.

Na comparação da versão inicial, com 300 rodadas, cinco sementes, três builds e Praça, Forte, Bosque e Abismo, a quantidade de
vitórias sem e com o desafio foi: horda 23→16, rápidos 14→14, regenerativo 20→20, prolongada 21→20 e escudos 29→25
(45 rodadas em cada tipo); os 75 níveis sem desafio ficaram em 63→63. A amostra não demonstra que cada estratégia é a
melhor em todos os lugares: horda e escudos pesaram mais, e os outros exigem mais observação. Como há degraus especiais,
a busca binária da régua de muro não garante mais o primeiro nível perdido.

Na recalibragem, a comparação pareada com `scripts/bichinho_desafios.py` usou 36 rodadas por desafio, com três
builds, três sementes e os mesmos quatro mapas. As vitórias na rodada normal e na especial foram horda 15→11,
investida 10→7, regenerativo 13→12, prolongada 20→14 e escudos 26→18. O regenerativo teve efeito mais visível no
Abismo (9→8 vitórias e 6→5 chefões abatidos). A amostra não mostra queda de vitórias em todos os mapas. Um teste
isolado com o mesmo dano teórico por segundo confirma que golpes fortes interrompem a cura e derrubam o chefão onde
os golpes leves permitem que ele se cure.
