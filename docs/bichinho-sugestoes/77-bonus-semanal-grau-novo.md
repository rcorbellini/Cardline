# 77 — O bônus da semana soma sobre o grau novo do covil

O dono trouxe a sugestão #77 da caixa em 20/12/2026, junto com a revisão do prêmio do covil (o grau novo pagando mais que
repetir): "abrir a semana num grau novo dá 5% de relíquia, enquanto repetir a beira na primeira da semana dá 25%. Quem
sobe é punido justamente no chamado mais valioso da semana". E a regra: "o bônus semanal deveria somar sobre o grau novo,
não competir com ele — primeira da semana em grau novo pagando mais que os 25% da beira repetida".

## O problema

O bônus da semana (a pedra, a relíquia e o ovo) sai só na primeira vitória da semana em cada grau da beira. Até aqui, ele
seguia a parte do grau, como o pó: no grau novo, 20% da chance; num grau já vencido da beira, a chance inteira. Quem
subia trocava a relíquia por pó, e o mais barato era repetir a beira.

## O que mudou

As chances do bônus da semana não seguem mais a parte do grau (`petlair.week_odds`):

- no grau já vencido da beira, a chance inteira, como antes;
- no grau novo, a chance inteira mais a parte dele (`NEW_PART`, 25%): 1,25 vez.

O pó, as moedas, a experiência e a chance do item seguem a parte (25% no grau novo, 12,5% no já vencido).

| Chance na primeira vitória da semana | Grau 5 | Grau 20 | Grau 100 e acima |
|---|---|---|---|
| Relíquia, grau novo (antes → agora) | 0,6% → 3,5% | 1,5% → 9,5% | 5% → 31,25% |
| Relíquia, grau já vencido da beira | 2,8% | 7,6% | 25% |
| Pedra, grau novo (antes → agora) | 8% → 49% | 11% → 68% | 16% → 100% |
| Pedra, grau já vencido da beira | 39% | 54% | 80% |
| Ovo, grau novo (antes → agora) | 0,6% → 3,75% | igual | igual |
| Ovo, grau já vencido da beira | 3% | 3% | 3% |

## Os pontos sensíveis

- **A relíquia:** quem sobe um grau por semana em cada chefão tira 31% em vez de 5%. O salto soma cada grau do caminho:
  o ×5 passa de 23% para 85% de ao menos uma relíquia. A repetida vira fragmentos, então o ralo continua sendo a estrela.
- **A pedra:** do grau 100 em diante, o grau novo dá a pedra sempre (o teto é 100%).
- **O resto** (a arena, a defesa, as builds, os chefões de evento): não se aplica, o prêmio do covil não muda a luta.

## Status

Vamos fazer (20/12/2026): no PR #18, junto com o grau novo pagando mais que repetir, à espera do sim do dono para o
merge. A troca do status na caixa (`scripts/sugestoes.py --decidir 77`) é feita no servidor de casa.
