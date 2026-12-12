# A defesa ao vivo, numa sala só por lugar (proposta e medida, 09/12/2026)

**No jogo desde 09/12/2026** com a opção A (a sala no nível mais alto de quem não está no muro, carregando o amigo), a
caça em todo lugar e as métricas novas; as decisões estão em `docs/decisoes.md` ("A defesa ao vivo, a caça em todo lugar e
as métricas do equilíbrio"). O que segue é a análise e a medida de antes. A régua é
`uv run python scripts/bichinho_defesa_sala.py` (lê o banco só para ler e mede numa cópia de `petdefense`, com ganchos).

## Limite de monstros vivos (12/12/2026)

A caça precisa terminar com alguém de pé e com, no máximo, 9 monstros vivos mais o bônus da maior Defesa equipada
entre os sobreviventes. Cada monstro vivo conta uma vez, inclusive o chefão da leva. O limite fica em, no máximo,
metade da leva prevista. A escala aproveita as faixas do crítico (`petpower.band`). As três primeiras vagas custam 150
pontos de Defesa cada. As próximas trincas custam 500, 1.250, 2.500 e 5.000 pontos por vaga. Em uma leva grande,
450 de Defesa dá limite 12, 2.000 dá 15 e 10.000 dá 19. O limite máximo é 24.

No histórico de caça, 1.326 de 5.095 vitórias deixaram mais de nove monstros vivos. Nas 3.790 vitórias para as quais ainda
havia ficha da sala, a estimativa com a maior armadura entre os participantes barraria pelo menos 782. Essa estimativa
inclui quem caiu e, por isso, tende a superestimar a Defesa disponível no fim. Entre as 1.759 vitórias sem quedas, a mesma
estimativa barraria 85. O corte se concentra nas salas acima do nível 3.000. As rodadas novas registram o limite em
`pet_rounds.data.survivor_limit` e usam a versão de equilíbrio `2026-12-12a`.

## O pedido

O dono: "agora a única batalha que não é ao vivo é a defesa". A ideia é trazer a defesa para o modelo da luta ao vivo
(`petlive`), "sempre rodar na dificuldade de quem tá mais alto, mas cada um sobe sempre um nível ao passar", e "tornar tudo
o mesmo modelo para facilitar no balanceamento". E depois: todos os mapas em estilo sobrevivência, com as levas especiais da
defesa de hoje, e algo que diferencie os lugares além do chefão.

## As opções que estavam na mesa

- **A, a sala no nível mais alto de quem não está no muro:** quem está até esse nível sobe +1 quando a sala passa; quem
  está acima segura. É o pedido do dono, sem que todos fiquem presos no muro do mais forte.
- **B, cada um no próprio nível, na mesma cena:** o golpe, o poder e a vida de cada bichinho entram na escala do nível dele
  (como a escala de cada jogador do Diablo 4). A sala passa ou não, e todos sobem +1.
- **O protegido de cada bichinho:** a dose do protegido pelo nível de cada um, e não pelo da sala.

## O que a medida mostrou (09/12/2026, os bichinhos vivos)

**1. Hoje, quem defende em grupo sobe até o muro do mais forte.** O amigo ajuda com o golpe de verdade, no nível da conta.
Na Praça, os quatro chegam ao 3.298–3.303 com o grupo; sozinhos, os muros são 528, 780, 900 e 3.303. Três das quatro
contas da Praça estão centenas ou milhares de níveis acima do próprio muro (o #114 no 3.205, com o muro sozinho no 796). O
nível da conta, em grupo, mede o amigo mais forte.

**2. A opção A dá o mesmo resultado de hoje, numa cena só.** A sala sobe até o muro do grupo, e todos sobem junto.

**3. A opção B, como foi proposta, quebra: ela leva todos além do muro do mais forte.** Na escala de cada um, quem está
abaixo do próprio muro passa qualquer nível da sala sozinho. A sala só para quando ele chega no muro dele, e todos sobem
junto até lá. Na Praça, com o #72 no nível 687 e o muro no 3.246, a sala anda 2.580 rodadas: o #114 iria do 3.205 ao 5.785
(o muro dele sozinho é 796). O teto da ajuda ("ninguém conta mais forte que no próprio muro") não resolve: com qualquer
folga, ele ainda passa a sala sozinho. **Não fazer a B com a subida de todos pela sala.**

| lugar | quem | nível | muro sozinho | hoje, com o grupo | B (a sala junta) |
|---|---|---:|---:|---:|---:|
| Praça | #114 | 3.205 | 796 | 3.265 | 5.785 |
| Praça | #112 | 1.827 | 939 | 3.264 | 4.407 |
| Praça | #179 | 1.367 | 560 | 3.263 | 3.947 |
| Praça | #72 | 687 | 3.246 | 3.248 | 3.267 |
| Abismo | #113 | 1.150 | 680 | 3.628 | 3.835 |
| Abismo | #105 | 941 | 3.628 | 3.631 | 3.626 |
| Abismo | #178 | 80 | 985 | 3.632 | 2.765 |

(Os muros "com o grupo" e da B são na sobrevivência; no mapa de hoje, os de grupo dão o mesmo até uns 30 níveis.)

**4. Todo lugar em sobrevivência mexe pouco no muro de quem joga sozinho:** de −56 a +68 níveis (−2% a +8%).

| bichinho | lugar | mapa de hoje | muro hoje | sobrevivência | dif |
|---|---|---|---:|---:|---:|
| #72 | Praça | passagem | 3.303 | 3.247 | −56 |
| #90 | Geleira | passagem | 560 | 564 | +4 |
| #112 | Praça | passagem | 900 | 939 | +39 |
| #114 | Praça | passagem | 795 | 796 | +1 |
| #163 | Pântano | passagem | 3.840 | 3.908 | +68 |
| #179 | Praça | passagem | 528 | 560 | +32 |

**5. Na sobrevivência, o protegido quase não pesa.** No mapa de caminho, ele passa e tira uma vida da casa (custava ~217
níveis sozinho, `docs/bichinho-imunes.md`). Na sobrevivência, ele só fica mordendo até o fim: custa de 0 a 33 níveis aos
três bichinhos com muro acima do 1.000. Mesmo mordendo 30 vezes mais, custa de 33 a 55. **Com tudo em sobrevivência, a
alavanca de dificuldade do protegido some, e precisa de outra.** O protegido de cada bichinho (em vez do da sala) não fez
diferença nos grupos medidos, porque a subida em grupo é decidida pelo mais forte.

## O que fica para o dono decidir

1. **Carregar o amigo continua?** Hoje e na A, o nível da conta em grupo é o muro do mais forte. Se continuar, a A leva a
   defesa ao vivo sem mexer no equilíbrio. Se não, a subida tem de ser de cada um: a cena é de todos, e cada conta passa
   o nível dela se o bichinho dela passaria, com uma ajuda limitada do grupo (o mesmo jeito do chefão de evento, a conta
   de cada um). Os que estão acima do próprio muro param até o muro alcançar, sem perder nível.
2. **O que faz a sobrevivência apertar no fim do jogo,** já que o protegido perde a força ali. Candidatos a medir: o
   protegido que não morre fica mais forte com o tempo; o escudo por toques (cai com acertos de outro elemento ou do
   combo); o perigo de cada lugar.
3. **O que diferencia os lugares** (a proposta, sem medida ainda): por onde a leva vem (o leque da Praia, as passagens do
   Pico e da Cidadela, a escuridão da Gruta, o cristal do Forte), o perigo do lugar ligado ao clima que já existe e uma
   leva especial só de cada lugar.
