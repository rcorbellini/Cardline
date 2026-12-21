# O fim de jogo do 6.000: o primeiro corte

A proposta é do dono (21/12/2026, "Cardline — Late game do bichinho: o marco 6k, joias de lugar e recurso do lugar", com a
seção 8 da segurada na curva de poder). O pedido dele: "Faz a proposta do documento". Este é o primeiro corte que a
própria proposta pede: um lugar só, medido pela esteira, antes de abrir para os doze. O código está em `cardline/petlate.py`.

## A ideia

O veterano não ganha número maior: ganha **throughput** (várias levas de uma vez), **autoria** sobre o lugar (a joia na
vaga de todos) e um **recurso do lugar** que monta o item sem subir o teto de força. E, depois do 6.000, o item que cai
vem em nível menor, para o topo parar de fugir em poder e o meio se aproximar.

## O que entrou

| Parte da proposta | Como ficou | Onde |
|---|---|---|
| O item do mapa no 6.000 | A **chave do lugar**: a conta que passou do nível 6.000 da defesa do lugar. Não é item no baú: o recorde da defesa nunca desce, e a página mostra a chave. | `petlate.has_key` |
| Chamar várias levas | **Levas juntas**: 2 no 6.000 e 3 no 8.000. A rodada junta os monstrinhos dos níveis seguidos, cada leva 6 s depois da anterior. Passou, a sala sobe todos esses níveis, cada um com o prêmio dele; falhou, falham todas. Quem escolhe é a conta que dá o nível da sala. | `petlate.STACK`, `petdefense.stacked`, `petlive._close_waves` |
| 1 vaga de todos | `pet_place_jewels`, uma linha por lugar e vaga. | `petlate.place_jewel` |
| A governança | Só quem tem a chave encaixa; encaixar gasta a joia; ninguém tira; ela fica 24 h; troca só por uma de grau igual ou maior, depois de 3 h de quem pôs; a página mostra quem pôs, qual, o grau e quando acaba (quem a conta não vê aparece como "alguém"). | `petlate.JEWEL_TIME`, `JEWEL_GUARD` |
| A trava de nível | A joia só muda as levas do 6.000 para cima e chega à força cheia no 8.000 (a rampa). | `petlate.ramp`, `apply` |
| Pagamento só em escasso | Nenhuma joia paga moeda. | `petlate.pay` |
| As joias (uma por família) | Maré cheia (densidade, paga fragmentos do chefão), Terra natal (elemento, paga a comida rara), Veio (economia, troca a moeda do nível por pó), Estandarte (social, paga a pedra de proteção só com duas contas na sala). | `petlate.JEWELS` |
| O recurso do lugar | A **essência**: cai nas levas 6.000+ do lugar (mais com joia) e muda o conjunto de uma peça para o do lugar, sem mexer no nível, no refino, no efeito e na pedra. O custo cresce com a raridade, o nível e o refino. | `petlate.change_set`, `pet_gear.set_key`, `/api/pet/act` `conjunto` |
| Seção 8: o drop menor depois do 6.000 | O item cai em 85% de cada nível acima do 6.000. Vale na defesa (subida, chefão e muro), no ferreiro (estoque, encomenda e aposta, pelo `smith_top`), no covil e na peça do marco. Os prêmios de evento (Trombeta, Reunião, Noite da Arena, Ruptura, Rainha) ficam como estão: são fontes escassas (o dono, 21/12/2026). | `petgear.late_level`, `LATE_K` |

O lugar do primeiro corte é o **Pico** (`petlate.PLACES`): tem elemento (a Terra natal precisa) e é onde as medidas da
defesa foram feitas. Trocar é uma linha.

## O que ficou para depois, e por quê

- **As levas por bichinho** (seção 2): a defesa hoje é por conta (`pet_defense`, chave `user_id, place`), e a sala ao vivo luta
  no nível mais alto entre as contas. Separar por bichinho é uma migração e mexe na sala. A própria proposta deixa isso
  fora do primeiro corte ("item do mapa + 1 slot + 6 joias + recurso do lugar com mudar-set").
- **4 levas no 10.000:** a vida dos monstrinhos passa do maior número que o Python guarda no nível exibido 8.916 (`hp_at`,
  com o +900 do grau III), então o 10.000 não existe ainda. O poder dos seis lendários também vira infinito perto do item
  8.680. As duas contas precisam de outra escala antes de qualquer marco acima do 8.000.
- **Mais vagas com os marcos coletivos** (3 contas, 10 contas): primeiro medir se uma vaga é disputada.
- **Joias que pedem mecânica nova:** Campeões (o momento do chefão na leva comum, a família da elite), Cerco, Guarda fechada,
  Fúria tardia, Desafio do dono, Clima fechado, Tributo. **Memória** não entra: o cristal de memória "não se farma"
  (`petlegacy`). **Levante** ficou de fora porque as levas juntas já fazem o throughput.
- **Gravar o segundo elemento e o segundo efeito** (seção 4.3): os dois sobem o Poder (o item do mesmo elemento multiplica o
  poder por 1,15), então não são horizontais como a proposta pede. Ficam para uma decisão do dono.

## O que a proposta não decide e o corte escolheu

- **De onde vem a joia:** a proposta diz como ela é usada, não de onde ela vem. O corte faz ela cair no chefão (de dez em
  dez) das levas 6.000+ do lugar, com 15% de chance; com uma joia na vaga, ela pode vir um grau acima (até o 3).
- **Os números:** os graus (3), a força de cada grau, a duração (24 h), a janela (3 h), a chance da essência (8% por nível,
  vezes 1 + o grau da joia), o custo de mudar o conjunto e o `LATE_K` (0,85). Todos são constantes em `petlate` e `petgear`.
- **A trava no 5999:** o dono escolheu antes (20/12/2026) que o item não passasse do nível da defesa depois do 6.000. A
  proposta descarta "teto duro" e não fala dela. O corte segue a proposta e não tem a trava.

## A medida de antes (20/12/2026, bichinhos de teste, `scripts/bichinho_fim_de_jogo.py`)

- Itens 6.000 levam o bichinho até o 5.999 e param no 6.000: falta de 6 a 23 níveis de item.
- Mais poder não vira mais levas juntas: o mesmo bichinho aguenta 3 levas no golpe e 5 no arcano, com itens 6.000 ou 8.500,
  no nível 3.000 ou 5.000. O limite é o ritmo, a área e a mordida.
- A segurada tem faixa estreita: com o item caindo em 6.000 + k × (nível − 6.000), o trio para em uns 6.200 com k = 0,8 e
  uns 6.480 com k = 0,85; com k de 0,885 para cima, não para. Sozinho, o bichinho com o item só do drop para perto do
  6.100. O que já está no baú continua servindo de combustível até acabar.

## A medida de novo com o ganho por fase (#16, 21/12/2026)

Com a main de 21/12 (o ganho por nível cheio até o 199, metade do 200 ao 399, 10% do 400 em diante), os mesmos bichinhos de
teste no nível 550 mudam pouco, porque no 6.000 quem segura é o item:

- **O muro pelo item:** cai de 0 a 25 níveis (itens 6.600: golpe 6.677 → 6.652; itens 8.000: 8.244 → 8.221). Itens 6.000
  seguem parando no 6.001–6.009.
- **As levas juntas:** iguais (golpe 3, às vezes 4; arcano 5). A regra de 2 levas do 6.000 e 3 do 8.000 segue ao alcance.
- **O drop de 85%:** subindo só com o item que cai, sozinho, dupla e trio param no 6.001–6.017, antes e depois; o quarteto
  parava no 6.295 e agora no 6.049. O freio ficou um pouco mais firme, não mais frouxo; nada no 85% precisa mudar.
