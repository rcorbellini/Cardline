# Os graus da defesa

A ideia é do dono (30/11/2026): "de 2k em 2k dá um bump considerável na força, o personagem já vai ganhar um
presente", como os tormentos do Diablo. O valor +250/+550/+900 também é dele ("algo não linear"), e o "aumentar a
quantidade de levas especiais".

## O problema

O dono relatou que os monstrinhos morriam antes de sair da tela, que só os imunes passavam e que os itens novos tiravam
a força dos monstrinhos de novo. A causa medida:

- A vida cresce 7,5% por nível (`petdefense.GROWTH`) e o item, 6% (`petgear.GROWTH`). Com as sete peças, porém, o
  `LOADOUT_K` (0,08) multiplica o poder do mais forte por `poder ** 0,08` de cada uma das outras seis. Isso dá um
  expoente de 1,48 sobre o item, ou cerca de 9% por nível.
- Com as sete peças num nível I, o muro fica perto de 1,13 × I (I = 2.000 dá 2.380; I = 4.000 dá 4.640). Cada item
  da fronteira empurra o muro para além de onde ele caiu.

Mexer no `LOADOUT_K` baixaria o Poder de todo mundo (o muro do Taku cairia de 3.057 para cerca de 2.475). Os graus
devolvem a distância nos marcos sem baixar nenhum número.

## A regra (`petdefense.GRADES`)

| marco (nível exibido) | grau | vida dos monstrinhos | desafios por chefão |
|---|---|---|---|
| antes do 2.000 | Normal | a do nível | 1 |
| 2.000 | I | a de 250 níveis acima | 2 |
| 4.000 | II | a de 550 níveis acima | 3 |
| 6.000 | III | a de 900 níveis acima | 4 |

- O nível na tela, os prêmios e o covil não mudam: o salto entra só na vida das levas (`roster`) e no lacaio do chefão.
- Os desafios do chefão são os seguintes da mesma sequência (horda, investida, regenerativo, prolongada, escudos),
  aplicados juntos e na ordem. O nome deles aparece unido ("Horda numerosa + Investida rápida").
- Os marcos são os de `MILESTONES` (a lendária do lugar): o grau começa junto com o presente.

## A medida

Muro real (subindo nível a nível até o primeiro que perde) do Taku (#12, Raio, nível 282), sozinho, com as sete peças
dele todas num nível I. A busca binária do `bichinho_muro.py` não serve depois dos desafios: os chefões quebram a
monotonia (a Gruta "passava" do 3.057 pela binária e perde no 2.300 subindo).

| lugar | itens no nível I | hoje | com os graus |
|---|---|---|---|
| Pico | 2.000 | 2.387 | 2.140 |
| Pico | 3.000 | 3.514 | 3.266 |
| Pico | 4.000 | 4.640 | 4.090 |
| Pico | 6.000 | 6.898 | 6.000 (não passa o marco) |
| Praça | 2.000 | 2.392 | 2.138 |
| Praça | 4.000 | 4.643 | 4.080 |
| Praça | 6.000 | 6.893 | 6.000 |
| Gruta | 4.000 | 3.860 | 3.690 |
| Gruta | 6.000 | 5.850 | 4.980 |
| Taku como está (Pico) | — | 3.060 | 2.810 |

Como ler:

- Com o equipamento do grau, entra-se nele com 80 a 140 níveis de folga. Para passar o marco seguinte, é preciso o
  item do grau melhorado (forja, elevar). No grau III, o +900 pede mais que o item do próprio 6.000.
- Dentro de um grau, os itens continuam abrindo cerca de 13% de vantagem. O salto zera isso a cada marco, mas não impede.
- Os desafios empilhados pesam pouco no Pico e na Praça e muito na Gruta (5.850 → 4.980 no grau III).
- O Taku para no Pico (está no 2.819, e o muro passa a 2.810): ele não perde nível, só segura e farma.
- Os lugares atrasados (Gruta no 1.054) seguem fáceis até o 2.000. O dono preferiu não deixar escolher o grau por lugar.

O script da medida ficou fora do repositório (era um laço sobre `petdefense.simulate` com o kit trocado de nível).
