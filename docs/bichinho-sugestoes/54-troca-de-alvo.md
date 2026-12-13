# 54 — Troca de alvo na Defesa

Em 13/12/2026, o dono escolheu trocar de alvo apenas dentro do alcance atual. O problema era insistir num inimigo imune mesmo quando outro já podia receber o ataque.

## Antes e ensaio

A perseguição favorecia o alvo atual. Na hora de atacar, a Defesa escolhia por fôlego, cura, vida e distância, sem considerar a imunidade. O humor já vinha da rede neural calculada para o posto. A partir do nível 1.000, parte da leva é protegida do próprio elemento. Um combo atravessa a proteção comum.

De 07/12 a 13/12, foram 7.533 rodadas simuladas no formato sobrevivência. Dessas, 5.145 foram no nível 1.000 ou acima, com 563 derrotas. Houve algum bloqueio em 4.166 rodadas dessa faixa. Esse contador também inclui a casca de dois acertos.

No protótipo, o bichinho esperava dois ataques bloqueados no mesmo alvo para trocar. Cada comparação usou as mesmas fichas e sementes por nível.

| Ensaio solo | Antes | Troca ao alcance |
|---|---:|---:|
| Praça, níveis 997 a 1.004 | 4 de 8 vitórias, 122 inimigos restantes | 6 de 8 vitórias, 64 restantes |
| Pico, níveis 1.000 a 1.008 | 7 de 9 vitórias, 36 restantes | 9 de 9 vitórias, 7 restantes |
| Dunas, níveis 1.996 a 2.004 | 4 de 9 vitórias, 194 restantes | 4 de 9 vitórias, 194 restantes |

Em outro recorte solo nas Dunas, níveis 1.470 a 1.476, havia outra opção ao alcance em 84 de 1.290 decisões de ataque contra um protegido. O protótipo fez 46 trocas. Foram 791 → 776 acertos físicos bloqueados e 4.122 → 3.995 acertos de poder bloqueados, contando também os acertos secundários do poder. As sete vitórias e os 549 abates se repetiram. O protótipo não preservava todos os casos de área e combo que a implementação preserva.

A régua final, com o humor calculado da ficha nesse mesmo recorte, manteve as sete vitórias, os 549 abates e os 4.122 acertos de poder bloqueados. Os golpes físicos bloqueados foram de 791 para 785. Use o script `scripts/bichinho_alvos.py` para repetir a comparação com a ficha atual.

Perto de recordes de produção, com a implementação final, o ensaio solo no Pico entre 1.968 e 1.974 foi de 5 para 6 vitórias, com 81 para 54 inimigos restantes. Nas Dunas entre 1.476 e 1.482, repetiu 6 vitórias, e os golpes físicos bloqueados caíram de 577 para 571.

Na Praça entre 3.780 e 3.786, foram 6 vitórias antes e depois, tanto solo quanto em dupla. Na dupla, os bloqueios físicos foram de 197 para 160, os de poder de 1.177 para 1.071, e houve 3 combos antes e 4 depois.

## Decisão e entrega

A troca liga a escolha de alvo ao humor que o posto já usa. Curioso ou alerta insiste por um bloqueio, foco ou frustração por três, e os demais por dois. O bichinho passa a atacar uma alternativa útil ao alcance. Se ela sumir, ele ainda tenta o protegido. Se sair um combo ou o poder puder atingir outros inimigos naquela área, mantém o alvo original. Casca comum e esquiva não entram na conta. A opção de mudar também a perseguição mexeria com formação, cura e provocação.

O Path of Exile reviu algumas imunidades a efeitos na versão 3.18.0d. No Bichinho, a oportunidade de mudar de alvo preserva a proteção do inimigo e o papel de aliados de outro elemento. [Notas da versão](https://www.pathofexile.com/forum/view-thread/3274608)

| Ponto | Efeito |
|---|---|
| Economia, progressão e idle | Uma derrota que vira vitória adianta o avanço e o prêmio normal da Defesa. Conferir vitórias e prêmios por hora. |
| Energia | A decisão acontece dentro da mesma rodada. |
| Começo e meio | Protegidos aparecem nas levas só a partir do nível 1.000. |
| Fim, defesa e builds | O teste perto do muro mostrou ganho em algumas posições. Medir a diferença solo e em grupo, nas builds de golpe, arcano, tanque e suporte. |
| Chefões e Arena | O alcance da mudança são as levas da Defesa. Chefões de evento, covil, Rainha, Reunião e Arena usam as próprias regras de alvo. |
| Personalidade e social | O humor dá ritmos diferentes de reação. Com só protegidos, outro elemento ou combo continua ajudando. |
| Quem já joga e complexidade | A memória dura uma rodada. A ficha já aberta antes da publicação mantém a regra antiga. O muro usa a cadência normal para tentar de novo. |

A #64 tem efeito diferente: se o golpe físico passar pela imunidade, só uma ação de fato bloqueada deve alimentar a espera. Conferir a #54 em 20/12/2026 com bloqueios, rodadas vencidas e prêmios da Defesa perto do muro.
