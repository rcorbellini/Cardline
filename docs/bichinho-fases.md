# As fases do jogo: começo, meio e fim (análise, 18/11/2026)

O dono: "separe os conteúdos do jogo e coloque a flag em early, mid e end game, e analise como está a distribuição de
recompensa em cada um. Depois vamos pensar onde encaixar a recompensa do cristal". E, sobre o covil: "não gostei de
saber que meu personagem que mal tem alguns dias de jogo já zera todos os covis".

## O resumo

- **As fases, pelo nível do bichinho:** o começo vai do 1 ao 30, o meio do 30 ao 90 e o fim do 90 em diante. As portas
  do jogo (os lugares, as barracas, os talentos, as fases da vida) dizem onde cada uma começa.
- **O ritmo de hoje achata o começo e o meio:** os bichinhos sobem de 11 a 28 níveis por dia. O começo dura um dia, o
  meio vai até o dia 6, e a última porta (a barraca no nível 10) abre perto do dia 12. A vida vai de 45 a 80 dias:
  **uns 90% dela é fim de jogo**, e do dia 12 em diante nada novo abre.
- **O covil é conteúdo do meio:** o grau X equivale ao nível 650 da defesa, que um bichinho do nível 79 já passa. Por
  isso ele "zera os covis" na primeira semana.
- **A recompensa se concentra no começo e no meio** (tudo é novo e abre algo). No fim, quase tudo é o mesmo laço (o muro,
  o prêmio da semana) e o cristal só vem quando o bichinho vai embora.

## As fases

| Fase | Nível | Fase da vida | Quando chega hoje (o ritmo do bichinho do administrador) |
|---|---|---|---|
| Começo (early) | 1 a 30 | Filhote (1), Jovem (25) | do dia 0 ao dia 1 |
| Meio (mid) | 30 a 90 | Jovem | do dia 1 ao dia 6 |
| Fim (end) | 90 em diante | Adulto (100), Veterano (200) | do dia 6 até ele ir embora (45 a 80 dias) |

As fases da vida mudaram em 07/12/2026 (eram 5, 15 e 35; `docs/decisoes.md`, "As fases da vida mais longas"): o
adulto e o veterano passaram para o fim, que era a parte da vida com menos coisa nova.

**O modelo do "quando":** a experiência por dia do bichinho do administrador (o nível 106 em 8 dias), constante. No muro,
a defesa deixa de dar experiência, então do nível 106 em diante o ritmo real é mais lento que o da tabela. Os outros
bichinhos medidos: o nível 80 em 7 dias, o 83 em 3 e o 41 em 1,5 (a volta rápida dá o dobro de experiência até 70% do
maior nível da conta).

| Nível | Dia (modelo) | O que abre |
|---|---|---|
| 5, 10, 15… | — | um talento a cada 5 níveis; uma escolha única a cada 10 |
| 12 | 0,2 | o Pântano (a fronteira) |
| 20 | 0,4 | a Geleira; a barraca até o 2 |
| 30 | 0,9 | as Dunas; a barraca até o 3 (a encomenda do ferreiro) |
| 35 | 1,2 | Veterano (a personalidade pesa menos) |
| 45 | 1,8 | a Cidadela do céu |
| 60 | 3,0 | o Abismo, o último lugar; a barraca até o 5 |
| 90 | 6,0 | a barraca até o 7 (a pedra do ferreiro por semana) |
| 105 | 7,9 | a barraca até o 8 (a aposta do ferreiro) |
| 135 | 12,2 | a barraca no 10 (o topo): **a última porta** |
| 300 | 49 | nada novo; só os números (o teto do item, o muro) |

## Os sistemas com a fase

A marca diz em que fase o sistema é o centro do jogo. "Todas" é o que acompanha a vida inteira.

| Sistema | Fase | Por quê |
|---|---|---|
| Nascer (o gacha das pipelines) | todas | cada pipeline é um ovo, em qualquer fase |
| Cuidar | todas, mais forte no começo | a personalidade pesa mais no filhote e no jovem |
| Treinar | começo e meio | as forças pesam pouco no muro do fim (o item manda) |
| A reação às pipelines | todas | |
| Os talentos e as escolhas únicas | começo e meio | do 5 em diante; no fim, um a cada 5 níveis, cada vez mais devagar |
| Os lugares do vale e a defesa | começo | os seis lugares abrem no nível 1 |
| A fronteira (Pântano a Abismo) | meio | do 12 ao 60 |
| O chefão da defesa (de dez em dez) | começo e meio | na subida; no muro, ele não vem mais |
| O chefão de cem em cem (o néctar) | fim | o recorde da temporada |
| O muro e o saque de segurar | fim | 3,5 itens por dia no teto (da temporada 1 em diante) |
| O chefão de evento | todas | igual em qualquer nível (o prêmio não cresce) |
| O covil, graus I a X | **meio** | o X equivale ao nível 650 da defesa, que o nível 79 já passa |
| A arena e a liga | meio e fim | sem liga nivelada: o fim ganha |
| As expedições | meio e fim | desde 20/11, de um morador (pede a segunda pipeline); a Ilha traz o cristal e o ovo selvagem |
| O equipamento: refino, elevar, cubo, efeito | meio e fim | |
| As relíquias e as estrelas | fim | do covil; as estrelas com os fragmentos |
| A feira: barracas 1 a 6 | começo e meio | até o nível 80 |
| A feira: barracas 7 a 10 (a pedra, a aposta, o açaí) | fim | do nível 90 ao 135 |
| O rancho (a máquina, os moradores) | todas | da conta |
| O estilo (o visual) | todas | |
| O Monstrodex e os marcos | todas | pelas espécies criadas, não pelo nível |
| A temporada (a essência) | fim | a cada 4 semanas |
| A herança (o cristal, a linhagem, a fusão, a volta rápida) | **o fim da vida** e o começo do próximo | só quando ele vai embora |

## A distribuição das recompensas

O que cada fase dá de cada recurso (✔ fonte principal; · fonte pequena; — nada).

| Recurso | Começo (1–30) | Meio (30–90) | Fim (90+) |
|---|---|---|---|
| Experiência | ✔ treino, defesa (1 por nível), descobertas, lutas | ✔ a defesa na subida (até 864 níveis por dia) | · no muro, a defesa para de dar; sobram o treino e as lutas |
| Moedas | ✔ defesa (cresce com o nível), pipelines | ✔ defesa | · param de crescer no nível 300 da defesa (`COIN_TOP`), e sobram (18 mil a 145 mil por conta) |
| Itens | ✔ o chefão de dez em dez | ✔ o chefão, a fronteira (o nível mais o começo dela), o covil | ✔ o muro (3,5 por dia), o covil (1 por grau por semana), a aposta |
| Pó de forja | · desmontar | ✔ desmontar, o covil (20 por grau) | ✔ o mesmo; o gargalo da forja e do refazer |
| Pedra de proteção | · o chefão da defesa (5%) | ✔ o covil (30% + 5% por grau), o evento | ✔ o ferreiro (1 por semana, 25 mil) |
| Cristal de memória | — | · a Ilha (5%, por um morador) | **quando ele vai embora** (e o Monstrodex em 25%, uma vez); a Ilha |
| Néctar | · pipeline com carta rara | · | ✔ o chefão de cem em cem, a liga |
| Fragmentos da relíquia | · o evento | ✔ o covil | ✔ o covil, o evento |
| Cápsulas | ✔ o evento | ✔ as expedições dos moradores | · |
| Essência | — | — | ✔ a temporada (a cada 4 semanas) |
| Energia | ✔ o sono, o guaraná | ✔ | ✔ o açaí do boticário (nível 6 e 9) |

**O que a tabela mostra:**
1. **O começo e o meio são ricos e curtos:** cada dia abre um lugar, uma barraca, um talento. Em 6 dias isso acaba.
2. **O fim é longo e repetido:** o muro, o prêmio da semana do covil (que já está zerado) e a temporada. As portas acabam
   no dia 12, e o resto da vida (de 33 a 68 dias) não tem nada que abra.
3. **O cristal fica fora do jogo ativo:** ele é a única recompensa que não sai de nada que a pessoa faz. É o prêmio de
   uma vida, não de uma atividade, e por isso quase ninguém tem (só uma conta, 10).
4. **A moeda sobra no fim e o pó falta em todas as fases:** já conhecido (o mapa, seção 9).
5. **O covil está no meio, mas paga como o fim:** relíquia, pedra, pó. Quem chega ao fim no dia 6 limpa o covil e fica
   sem o desafio.

## Os caminhos (para a próxima conversa)

Sem decidir agora: são os lugares onde o cristal e o desafio do fim podem entrar, todos com o que já existe.

1. **O covil além do X** (a opção A de `docs/bichinho-chefoes.md`): o covil passa a ser do fim, e o cristal sai do grau
   mais alto da semana. Resolve o "zera os covis" e dá o cristal a quem joga o fim.
2. **O ritmo:** desacelerar a experiência do meio (a defesa dá 1 por nível, até 864 por dia na subida) para o meio durar
   mais que 5 dias. É a experiência: pede a validação forte (a arena, o muro, as tabelas), e o dono já recusou mudanças
   que tiram progresso.
3. **O cristal na temporada:** o fim da temporada (a cada 4 semanas) já paga a essência; o cristal pelo recorde da
   temporada caberia ali.
4. **O cristal nos marcos do Monstrodex:** já paga 10 no 25%; os outros marcos (50%, 75%, 100%) poderiam pagar cristal
   também.

As réguas desta análise: `scripts/bichinho_chefoes.py` (o covil), `scripts/bichinho_muro.py` (o muro),
`scripts/economia_bichinho.py` (os estoques) e a curva de experiência (`pet.xp_for`).
