# Os chefões: o desafio épico dos níveis altos (proposta, 18/11/2026)

Depois: o momento de cada chefão em `docs/bichinho-chefoes-momentos.md` (23/11) e o golpe que tira vida e derruba em
`docs/bichinho-chefoes-golpe.md` (30/11).

O dono: "trabalhar melhor no upgrade dos Boss, hoje nem eu entendi direito como tá, se é individual ou coletivo, mas em
lvls mais alto poderia dar um desafio épico, uma recompensa boa é justo".

## O resumo

O covil, que era para ser "praticamente impossível" no grau X, é vencido sozinho por todo bichinho do nível 79 para
cima, em todos os chefões. O chefão de evento, que era para ser de todo mundo, cai sempre, com 1,2 conta batendo em
média. A proposta: **os graus do covil não param no X** (o XI, o XII… sobem 100 níveis de defesa cada) e o prêmio da
primeira vitória da semana cresce com eles, com o cristal de memória a partir do XI. Nada novo: é o mesmo covil, com
mais graus. E a página ganha uma linha por chefão dizendo se ele é sozinho ou de todo mundo.

## O que existe hoje

| Chefão | Sozinho ou junto | Quando | O que dá | Mora em |
|---|---|---|---|---|
| O da defesa, de dez em dez níveis | sozinho (os amigos no lugar ajudam), automático | a cada 10 níveis da defesa | item com a sorte do chefão, 10% de açaí, 5% de pedra, cápsula | `petdefense` |
| O de cem em cem | o mesmo, no recorde da temporada | a cada 100 níveis | néctar (o recorde) | `petdefense` |
| O de evento | **de todo mundo**: a vida é dividida por quem bate | a cada 6 h, por 3 h, num lugar | moedas pela parte do dano, experiência, bolo, cápsula, pedra, fragmentos, visual | `petdefense.boss_at` |
| O covil, graus I a X | sozinho (os amigos acordados no lugar entram) | 3 tentativas por dia, 20 de energia cada | na primeira vitória da semana em cada grau: item do grau, pó, pedra, relíquia; depois, fragmentos | `petlair` |

**Os números** (banco de 18/11, só leitura; `scripts/bichinho_chefoes.py`):
- **O covil:** só duas contas tentaram, em dois dos doze chefões (a Ave-trovão e o Dragão), e o melhor é o grau IV. Mas a
  luta de verdade mostra que dá muito mais: os bichinhos de nível 79, 83 e 106 vencem o **grau X** em todos os lugares
  medidos; o de nível 41, o IX. O que segura as pessoas é só a escada (um grau abre o seguinte, 3 tentativas por dia).
- **Além do X**, o maior chefão que cada um vence sozinho equivale ao nível de defesa 750 (o de nível 79), 1.100 (o de
  83) e 1.300 a 1.350 (o de 106, cujo muro é 1.390). O covil acompanha o muro, e o X (650) ficou para trás.
- **O de evento:** os 16 que vieram caíram, com 1,2 conta batendo em média (no máximo 2). A vida é de 40 rodadas do time
  mais forte que bateu (`BOSS_ROUNDS`), então quem é forte o derruba sozinho. O prêmio é igual em qualquer nível.

## O que os jogos do gênero ensinam

- **Os graus sem fim:** o Diablo III (as Fendas Maiores) e o Diablo IV (o Poço, de 100 a 200 graus conforme a
  temporada) dão ao fim do jogo uma escada que não acaba, e o prêmio de cada grau é o material da melhoria do item, não
  só mais itens ([Maxroll, o Poço](https://maxroll.gg/d4/resources/pit-guide)).
- **O chefão de todo mundo** só funciona com gente: com poucas contas, ele vira um chefão de uma pessoa só. É o que os
  números mostram aqui.

## A escada

1. **Ajustar um número** não basta: subir a vida do X tira o desafio de quem está no nível 41 e não cria o próximo.
2. **Ligar:** o cristal de memória, que hoje só vem dos bichinhos que vão embora (só uma conta tem, 10), ganha uma
   torneira num lugar que a pessoa já visita: os graus altos do covil.
3. **Estender (onde a proposta para):** os graus do covil continuam depois do X, com a mesma luta, as mesmas mecânicas
   da semana e o mesmo prêmio semanal, crescendo.
4. **Criar:** nada.

## As opções

### A. Os graus além do X (recomendo)

- **Os graus:** do XI em diante, cada grau equivale a 100 níveis de defesa a mais que o anterior (o XI ao 750, o XV ao
  1.150, o XX ao 1.650), sem fim. Hoje: o bichinho de nível 79 chega ao XI, o de 83 ao XIV, o de 106 ao XVI.
- **O prêmio da primeira vitória da semana, do XI em diante** (o mesmo de hoje, crescendo com o grau):
  - o item do grau, com a sorte do chefão e o teto do bichinho, como hoje;
  - o pó fica nos 200 do grau X (o pó é o gargalo da forja, e doze chefões por semana o inundariam);
  - a pedra de proteção sempre;
  - a relíquia: a chance continua subindo 3% por grau, até 50% (hoje o X dá 25%), e do XV em diante ela vem com 4 estrelas;
  - **um cristal de memória** no grau mais alto vencido na semana, em cada chefão. Até 12 por semana para quem faz os
    doze; um cubo de raro para épico custa 6.
- **O que a pessoa vê:** um recorde por chefão ("grau XIV na Ave-trovão") e o próximo grau sempre à vista.

| | Hoje | Com A |
|---|---|---|
| O grau mais alto que existe | X (nível 650) | sem fim (XX = 1.650) |
| Quem vence o último grau | todo bichinho do nível 79 para cima | ninguém: cada um tem o seu recorde |
| Cristais por semana para quem joga o covil | 0 | até 12 (1 por chefão) |
| Pó por semana (os 12 chefões) | até 2.400 (no X) | igual: não cresce além do X |

### B. O chefão de evento de verdade de todo mundo

- A vida do evento passa a somar o time de cada conta que bateu nos últimos eventos, e não só o mais forte.
- O evento ganha uma escada da semana: caiu, o próximo vem um grau acima e o prêmio sobe; foi embora, desce.
- **Por que não agora:** com 1,2 conta por evento, a escada coletiva é de uma pessoa. Vale quando houver mais contas.

### C. Juntar os quatro numa tela só: "o chefão do lugar"

- O chefão de cada lugar é um só, em três contextos: na defesa (sozinho e automático), no covil (sozinho, com os amigos
  no lugar, por grau) e no evento (de todo mundo, a cada 6 h). Uma tela com os três e o recorde de cada.
- É o candidato a juntar do mapa (seção 4). Pede o desenho da tela (o agente `bichinho-arte`) e mexe em três sistemas.
- **Recomendo começar por A** e usar o que ela ensinar para fazer C depois.

## A clareza (vale com qualquer opção)

Uma linha em cada chefão na página, dizendo o que ele é:
- "Na defesa: ele vem a cada dez níveis, e quem está no lugar enfrenta junto."
- "No covil: você escolhe o grau; os amigos acordados no lugar entram na luta."
- "No evento: é de todo mundo. A vida é dividida por quem bate, e cada um ganha pela parte do dano."

Sobre o prêmio do evento (19/11/2026): a parte de cada um é do dano total, mas o dano de cada bichinho só entra quando a defesa
dele anda (quando alguém olha ou na varredura, de 10 em 10 minutos). Pagar na hora da queda dava 100% ao primeiro que olhava
(o Dante levou 300 moedas e o total final dava 63%). Por isso o prêmio sai `BOSS_SETTLE` (20 minutos) depois da queda, e a
página mostra a hora. A porcentagem da lista também é do total: o golpe que derruba passa da vida do chefão, e o excesso conta.

## As etapas (cada uma num commit)

1. Os graus além do X no covil (`petlair.LEVELS` vira uma função), o prêmio do XI em diante, o recorde por chefão e os
   testes (o grau XI abre depois do X; o pó não passa do X; o cristal só no grau mais alto da semana).
2. A linha de cada chefão na página (sozinho ou de todo mundo) e o recorde do covil no ranking (`rankings.py`).
3. A régua: `scripts/bichinho_chefoes.py --alem` antes e depois.

## Os riscos

- **A relíquia mais forte e os 4 estrelas:** a relíquia pesa na defesa e na arena. Mede-se com o muro e a bateria da
  arena antes de abrir as 4 estrelas.
- **O cristal:** 12 por semana para quem faz tudo pode ser muito perto dos 10 que existem hoje. Dá para começar com 1 a
  cada dois graus novos.
- **A energia:** 20 por tentativa, 3 por dia em cada chefão. Os graus altos pedem mais tentativas; a energia fica como
  está (a trava).
- **A temporada 1 (23/11):** o item novo nasce no teto (5 × o nível). Os itens velhos ficam, então quem já tem item alto
  sobe os graus antes. É o mesmo de qualquer escada.

## O que o dono decide

1. A, B ou C (recomendo A agora, C depois).
2. O cristal: 1 por chefão por semana (do XI em diante) ou mais raro.
3. As 4 estrelas da relíquia do XV em diante: sim ou não.
