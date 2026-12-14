"""A defesa dos lugares: um tower defense sem fim, que anda sozinho enquanto o bichinho está lá (como os jogos idle).

- **O caminho:** os monstrinhos entram por um lado do lugar e andam até a casa do outro lado; o bichinho fica num dos
  quatro postos ao lado do caminho e bate em quem passa perto. Cada um que chega na casa tira vidas; o nível passa
  quando sobra alguma.
- **Os níveis não acabam:** a vida dos monstrinhos cresce 7,5% por nível (`GROWTH`), vêm mais deles por leva e mais
  levas por nível, e os tipos novos chegam aos poucos (o morcego no 4, o besouro no 8, a assombração no 15, o cogumelo
  no 25, a lesma de cristal no 40). Do 50 em diante as levas ganham jeitos (veloz, blindado, gigante, esquivo,
  furioso). A cada dez níveis vem um chefão.
- **O bichinho é a torre:** a força dá o dano, a velocidade o ritmo, a destreza o alcance e o golpe crítico, a
  inteligência o poder do elemento (`petpower`: acerta todos em volta, atravessa a casca e tem o efeito do elemento;
  perto de um amigo, vira combo), a defesa a lentidão em volta dele e a
  vida, as vidas da casa. O elemento pesa como na luta (forte, fraco), e o equipamento multiplica (o poder dele cresce
  como os monstrinhos: o item achado num nível alto vale lá).
- **Os amigos ajudam:** os bichinhos das contas que a pessoa pode ver e que estão no mesmo lugar (acordados) ocupam os
  outros três postos e batem junto. Quem ajuda ganha uma moeda por nível que ajudou a passar.
- **O tempo:** cada rodada leva `LEVEL_TIME` segundos. A defesa anda quando alguém olha e na varredura do servidor, até
  `CAP` sem ninguém (o resto se perde, como nos jogos idle). Passou, o próximo nível; não passou, ele fica segurando o
  último que passou e ganha um pouco a cada `FARM_EVERY` rodadas. Com o mesmo time, o mesmo nível dá sempre o mesmo
  resultado: a conta não repete a simulação que já falhou.
- **O chefão de evento:** a cada seis horas, um chefão aparece num lugar (o mesmo para todo mundo) por três horas, com
  a vida dividida por todos. Enquanto ele está no lugar, as levas param (o nível não anda) e o time inteiro bate nele.
  O golpe de quem está sozinho machuca pouco (`SOLO_K`); o combo, que pede amigos, machuca inteiro. Quando ele cai, quem
  bateu recebe (moedas pela parte do dano, experiência, o bolo e o visual do chefão, que não se vende), quando o dono
  olhar, logo depois da queda (`BOSS_SETTLE`): a rodada ao vivo grava a parte de todos quando fecha, e a parte é desse
  total; se a janela passa, ele vai embora.
- **O que rende:** o nível passado pela primeira vez dá moedas, às vezes comida (a rara de vez em quando), guaraná e
  equipamento; o chefão sempre dá equipamento e comida rara, e às vezes o açaí, que enche a energia.

A simulação é determinística (o lugar, o nível e o time): a página reprisa a rodada de agora pelo mesmo cálculo.
"""

from __future__ import annotations

import json
import math
import random
import sqlite3
import zlib
from collections import Counter
from functools import lru_cache
from datetime import datetime

from . import auth, feed, notify, pet, petchest, petchronicle, petgear, petlegacy, petlook, petmetrics, petpower, petreport, petsupport, pettalents

PATH = 100.0  # o comprimento do caminho
SLOTS = (16.0, 38.0, 60.0, 82.0)  # os postos ao lado do caminho: o primeiro é o do dono
# o Forte: o cristal no meio e quatro caminhos chegando nele (de cima, da direita, de baixo e da esquerda). Quem chega
# no cristal para e bate nele até cair; os postos ficam em volta (o do dono, colado no cristal, alcança os quatro lados
# de perto; os dos amigos, nas diagonais, seguram dois caminhos cada um mais longe)
FORTS = ("forte",)
FORT_HP = .6  # a vida dos monstrinhos do Forte, perto da dos outros lugares
CORE_R = 7.0  # o raio do cristal: o monstrinho para aqui
CORE_BITE = 3.0  # de quantos em quantos segundos quem chegou bate no cristal
LANES = ((0.0, -1.0), (1.0, 0.0), (0.0, 1.0), (-1.0, 0.0))  # a direção de cada caminho, do cristal para fora
FORT_SLOTS = ((0.0, 0.0), (8.0, -8.0), (8.0, 8.0), (-8.0, 8.0))
# a sobrevivência (16/11/2026, o dono: "os que vão de ondas atacam os jogadores e eles precisam sobreviver"): as levas vêm de
# todos os lados até o time, no meio, e mordem os bichinhos; passa quem chega ao fim da rodada com alguém de pé. O tanque
# vale aqui: a vida, a guarda, os espinhos, o gelo em quem morde e a provocação (os monstrinhos vão nele). Desde 09/12/2026
# (o dono: "pensei em todos mapas estilo sobrevivência"), todo lugar da defesa é assim, menos o Forte, que guarda o cristal.
# A medida antes (docs/bichinho-defesa-sala.md): o muro de quem joga sozinho mexeu de -2% a +8%
SURVIVAL = ("praca", "vulcao", "praia", "bosque", "pico", "gruta", "pedreira", "pantano", "geleira", "dunas", "cidadela", "abismo")
SURV_LANES = tuple((math.cos(k * math.pi / 8), math.sin(k * math.pi / 8)) for k in range(16))  # de onde cada um vem
SURV_SLOTS = ((-4.0, -3.0), (4.0, -3.0), (-4.0, 4.0), (4.0, 4.0))  # o time, juntinho no meio
SURV_STOP = 9.0  # a distância do meio em que o monstrinho chega no time e morde
HUNT_SPEED = 18.0  # distância por segundo na caça
SURV_BITE, ATK_K, BOSS_BITE = 1.5, .08, 15.0  # de quanto em quanto tempo morde, a fração da vida dele que a mordida tira, e o chefão
SURV_HP0, SURV_VIDA = 40.0, 3.64  # a vida do bichinho na sobrevivência (vezes o poder dos itens, como o golpe). A defesa não
# soma mais (a sugestão #53, a decisão do dono de 10/12/2026): ela contava duas vezes, na vida e na mordida que segura, e cada
# ponto valia mais que o anterior (dobrar a defesa duas vezes dava 4,2 vezes a vida que aguenta). A vida por ponto foi de 3
# para 3,64, a que deixa a mediana dos bichinhos de nível 30+ igual (docs/bichinho-sugestoes/53-curvas.md)
SURV_HP = 1.0  # a vida dos monstrinhos da sobrevivência, perto da dos outros lugares
HUNT_LIMIT = 9  # as dez vidas da defesa antiga deixavam passar até nove monstrinhos comuns
HUNT_DEFENSE_BANDS = ((3, 150), (6, 500), (9, 1250), (12, 2500), (15, 5000))


def has_posts(place: str) -> bool:
    """Os lugares com posto fixo (o caminho e o Forte), onde quem joga arruma o próprio time (`set_post`). Na
    sobrevivência o time fica junto no meio, sem posto."""
    return place in OF and place not in SURVIVAL


def post_at(place: str, slot: int) -> float | list[float]:
    """Onde fica o posto: no caminho, a distância da entrada; no Forte, [x, y] em volta do cristal."""
    return list(FORT_SLOTS[slot % len(FORT_SLOTS)]) if place in FORTS else SLOTS[slot % len(SLOTS)]


def arrange(pets: list[int], chosen: dict) -> list[int]:
    """O posto de cada um do time (na ordem do time), pela arrumação da conta (`chosen`: o bichinho → o posto). Quem tem
    posto escolhido e livre fica nele; os outros pegam o primeiro posto livre, na ordem do time. Sem arrumação, sai
    0, 1, 2, 3, como sempre foi."""
    out: list[int | None] = [None] * len(pets)
    taken: set[int] = set()
    for j, p in enumerate(pets):
        s = chosen.get(str(p))
        if isinstance(s, int) and 0 <= s < len(SLOTS) and s not in taken:
            out[j] = s
            taken.add(s)
    free = iter(s for s in range(len(SLOTS)) if s not in taken)
    return [s if s is not None else next(free) for s in out]


def map_type(place: str) -> str:
    """O tipo do mapa: passagem (de um lado ao outro), centro (de todos os lados para o cristal) ou sobrevivência."""
    return "centro" if place in FORTS else "sobrevivencia" if place in SURVIVAL else "passagem"
HELPERS = 3
DT = .2  # o passo da simulação, em segundos
LEVEL_TIME = 100.0  # o tempo de uma rodada
TROPHY_ROUND = .8  # com o troféu da Arena no time (o campeão de ontem, `pet.arena_holders`), a rodada contra o chefão de evento sai neste tanto do tempo (24/11/2026)
# e a das levas acaba `TROPHY_PAUSE` segundos depois do último monstrinho (30/11/2026, o dono: "vamos ser agressivo com o
# troféu vencedor da arena, coloca a pausa entre as levas com ele a 5s"). A leva continua andando 1/`TROPHY_ROUND` mais
# depressa; o que some é a espera vazia até o fim da rodada. A leva só acaba quando o último monstrinho entra e cai (eles
# entram ao longo de 60 a 70 s), então a rodada da Praça no 1.353 do Taku cai de 80 para cerca de 61 s
TROPHY_PAUSE = 5.0
WALL_RETRY = 30  # na sala ao vivo, de quantas em quantas rodadas o muro guardado é tentado de novo com a mesma sala (o treino e o item novo)
TROPHY_EVERY = 4  # na defesa ao vivo (09/12/2026): com o campeão do dia na sala, a cada tantas rodadas vencidas a conta sobe um nível a mais
CAP = 12 * 3600.0  # o máximo que a defesa anda sem ninguém
FARM_EVERY = 30  # as rodadas sem passar que valem um pouco de moedas
LIVES, LIVES_MAX = 10, 30  # as vidas da casa (e o teto com a vida do bichinho)
GROWTH = 1.075  # o quanto a vida dos monstrinhos cresce por nível
BASE_HP = 8.0
CHAIN_REACH, CHAIN_K = 14.0, .7  # o raio da Corrente salta até esta distância, com esta fração do estouro
BLEED_TIME = 3.0  # quanto dura a ferida da Sangria (o dano dela se espalha nesse tempo)
CRIT_PIERCE = .5  # o crítico acha a fresta: a casca segura só a metade dele (o golpe vale contra o chefão de casca grossa)
LOG = 12  # as últimas rodadas que a página mostra
# os monstrinhos: a vida (vezes a do nível), a velocidade, a casca (o que ela segura do golpe), a esquiva, o que
# regenera por segundo, se voa (a lentidão não pega), em quantos se divide ao cair e o nível em que aparece
MONSTERS = {
    "gosma": {"label": "Gosma", "hp": 1.0, "speed": 8.0, "from": 1, "text": "Devagar e sem defesa."},
    "morcego": {"label": "Morcego", "hp": .55, "speed": 14.0, "fly": True, "from": 4, "text": "Rápido e voa: a lentidão não pega."},
    "besouro": {"label": "Besouro", "hp": 1.6, "speed": 6.0, "armor": .45, "from": 8,
                "text": "A casca segura quase metade do golpe; o poder atravessa."},
    "fantasma": {"label": "Assombração", "hp": .9, "speed": 9.0, "dodge": .3, "from": 15,
                 "text": "Desvia de um golpe em três; o poder não erra."},
    "cogumelo": {"label": "Cogumelo", "hp": 1.3, "speed": 7.0, "split": 2, "from": 25, "text": "Cai e vira dois pequenos."},
    "lesma": {"label": "Lesma de cristal", "hp": 2.6, "speed": 4.5, "regen": .02, "from": 40, "text": "Fecha as feridas com o tempo, menos queimando."},
    "curandeira": {"label": "Curandeira", "hp": 1.1, "speed": 7.0, "heals": .012, "from": 60,
                   "text": "Cura quem anda perto dela; queimando, não cura. O fogo e o estouro dos combos a vencem."},
    "tatu": {"label": "Tatu-escudo", "hp": 1.8, "speed": 6.0, "armor": .5, "guards": .15, "from": 90,
             "text": "A carapaça protege ele e os vizinhos do golpe; a rachadura e o poder passam."},
    # os da fronteira (`region`): só aparecem no lugar deles, desde o primeiro nível de lá
    "sapo": {"label": "Sapo-saltador", "hp": .9, "speed": 12.0, "dodge": .25, "from": 1, "region": "pantano",
             "text": "Pula de um lado para o outro: desvia de um golpe em quatro."},
    "vagalume": {"label": "Vagalume", "hp": .5, "speed": 13.0, "fly": True, "heals": .006, "from": 1, "region": "pantano",
                 "text": "Voa (a lentidão não pega) e a luz dele cura de leve quem está perto."},
    "pinguim": {"label": "Pinguim", "hp": 1.2, "speed": 11.0, "armor": .3, "from": 1, "region": "geleira",
                "text": "Desliza de barriga, rápido, e a pele grossa segura parte do golpe."},
    "yeti": {"label": "Iéti", "hp": 2.4, "speed": 5.0, "armor": .2, "regen": .012, "from": 1, "region": "geleira",
             "text": "Grande e lento, fecha as feridas com o tempo (menos queimando)."},
    "escaravelho": {"label": "Escaravelho", "hp": 1.4, "speed": 7.0, "armor": .55, "guards": .1, "from": 1, "region": "dunas",
                    "text": "A casca segura mais da metade do golpe e protege um pouco os vizinhos."},
    "mumia": {"label": "Múmia", "hp": 1.9, "speed": 6.0, "regen": .02, "split": 2, "from": 1, "region": "dunas",
              "text": "Fecha as feridas (menos queimando) e, quando cai, as faixas viram dois pequenos."},
    "harpia": {"label": "Harpia", "hp": .9, "speed": 16.0, "fly": True, "dodge": .15, "from": 1, "region": "cidadela",
               "text": "A mais rápida de todas: voa e às vezes desvia."},
    "nuvenzinha": {"label": "Nuvenzinha", "hp": 1.1, "speed": 9.0, "fly": True, "heals": .012, "from": 1, "region": "cidadela",
                   "text": "Voa e chove cura em quem passa perto dela."},
    "sombraviva": {"label": "Sombra-viva", "hp": 1.2, "speed": 11.0, "dodge": .35, "from": 1, "region": "abismo",
                   "text": "Some e aparece: desvia de um golpe em três; o poder não erra."},
    "devorador": {"label": "Devorador", "hp": 3.0, "speed": 5.0, "armor": .35, "regen": .015, "from": 1, "region": "abismo",
                  "text": "Enorme, de casca dura, e fecha as feridas com o tempo."},
}
# a fronteira: cada lugar começa como se fosse tantos níveis acima (`start`: a vida dos monstrinhos e o que rende), e as
# levas são quase só dos monstrinhos de lá (com alguns do vale de vez em quando)
REGIONS = {"pantano": {"start": 10}, "geleira": {"start": 20}, "dunas": {"start": 35}, "cidadela": {"start": 50}, "abismo": {"start": 70}}
# os monstrinhos de cada lugar do vale: o mesmo jeito de agir (`MONSTERS`), com o corpo e o nome de lá (a página desenha
# pela espécie, "lugar.tipo"). A Praça e o Forte ficam com os de sempre
SPECIES = {
    "vulcao": {"gosma": "Magmazinho", "morcego": "Morcego-de-cinza", "besouro": "Besouro-de-obsidiana", "fantasma": "Fumarola",
               "cogumelo": "Cogumelo-de-cinza", "cogumelinho": "Cinzinha", "lesma": "Lesma-de-magma", "curandeira": "Salamandra",
               "tatu": "Tatu-de-basalto"},
    "praia": {"gosma": "Água-viva", "morcego": "Gaivota-brava", "besouro": "Caranguejo", "fantasma": "Espuma", "cogumelo": "Anêmona",
              "cogumelinho": "Anemoninha", "lesma": "Caramujo-do-mar", "curandeira": "Sereinha", "tatu": "Tartaruga"},
    "bosque": {"gosma": "Musguinho", "morcego": "Mariposa", "besouro": "Joaninha", "fantasma": "Vagalume", "cogumelo": "Cogumelo-pintado",
               "cogumelinho": "Pintadinho", "lesma": "Lesma-de-folha", "curandeira": "Dríade", "tatu": "Ouriço"},
    "pico": {"gosma": "Floco", "morcego": "Coruja-das-neves", "besouro": "Besouro-de-gelo", "fantasma": "Nevasca", "cogumelo": "Cogumelo-de-gelo",
             "cogumelinho": "Geadinha", "lesma": "Lesma-de-geada", "curandeira": "Fada-do-gelo", "tatu": "Iéti-mirim"},
    "gruta": {"gosma": "Gosma-de-cristal", "morcego": "Morcego-cego", "besouro": "Besouro-ametista", "fantasma": "Eco", "cogumelo": "Cogumelo-brilhante",
              "cogumelinho": "Brilhinho", "lesma": "Lesma-de-cristal", "curandeira": "Fada-luz", "tatu": "Tatu-de-quartzo"},
    "pedreira": {"gosma": "Gosma-de-barro", "morcego": "Morcego-mineiro", "besouro": "Besouro-escavador", "fantasma": "Poeirinha",
                 "cogumelo": "Cogumelo-de-pedra", "cogumelinho": "Pedrinha", "lesma": "Lesma-de-areia", "curandeira": "Toupeira-curandeira",
                 "tatu": "Tatu-mineiro"},
}
# as levas de cada lugar: o peso de cada tipo na hora de escolher a mistura (o que falta pesa 1)
WAVES = {
    "vulcao": {"besouro": 3, "tatu": 3, "lesma": 2, "morcego": 2},  # casca grossa e o que se cura no calor
    "praia": {"lesma": 3, "morcego": 3, "gosma": 2, "curandeira": 2},  # caramujos, gaivotas e águas-vivas
    "bosque": {"cogumelo": 3, "curandeira": 3, "besouro": 2, "gosma": 2},  # o que se divide e o que cura, no mato
    "pico": {"morcego": 3, "fantasma": 3, "tatu": 2},  # o que voa e o que some na nevasca
    "gruta": {"fantasma": 3, "morcego": 3, "lesma": 2, "cogumelo": 2},  # o escuro: os que desviam e os que brilham
    "pedreira": {"besouro": 3, "tatu": 3, "gosma": 2},  # os que cavam e os de casca
}
BOSS_LIVES = 5  # o chefão que chega na casa tira tantas vidas
# o chefão de evento na rodada nunca cai nela, por mais forte que o time seja (a vida de verdade mora no banco,
# `BOSS_HP`). Era 1e12, e o time que bate 1e11 por golpe o derrubava em meio segundo: o resto da rodada ficava parado
SIEGE_HP = 1e300
SOLO_K = .15  # o quanto do golpe comum e do poder chega no chefão de evento (o combo chega inteiro: vir em grupo compensa)
# a entrada (03/12/2026, o dono: "os monstrinhos estão sendo derrotados antes de aparecer na tela"): o caminho da página
# começa fora da cena (x = -0,05 da largura; no Forte, as tocas na beira), e o monstrinho só leva golpe, poder, combo ou
# efeito depois que o centro dele entra (`ENTER`, o u da entrada; a régua é scripts/bichinho_entrada.py: até 4,5 no
# caminho e 9,1 no Forte). Na Praça (o portão), na sobrevivência e no chefão de evento, ele já nasce na cena
ENTER = {"caminho": 5.0, "forte": 10.0}
# o fôlego da entrada (03/12/2026, a ideia do dono: "nos primeiros segundos eles ganham uma vida extra bem elevada, e essa
# vida extra some ao longo de 2 a 3 segundos, para dar um pouco mais de emoção"): cada monstrinho da leva (não o chefão
# nem a cria de quem cai) entra na cena com uma vida a mais que segura `ENTRY_K` vezes o golpe do time em `ENTRY_SECS` e
# some em linha reta nesse tempo (o fogo e a ferida também batem nela). A vida dos monstrinhos é ínfima perto do golpe,
# então o fôlego se mede pelo golpe, não pela vida dele. Enquanto dura, ele anda a `ENTRY_SLOW` da velocidade (entrando
# devagar), e o posto prefere quem já está sem fôlego: sem isso o fôlego segurava o golpe de quem bate num alvo por vez
# enquanto a leva passava (o muro do #114 nas Dunas caía de 640 para 16). A régua: scripts/bichinho_entrada.py
ENTRY_SECS, ENTRY_K, ENTRY_SLOW = 3.0, 2.0, .3
HEAL_REACH, GUARD_REACH = 12.0, 10.0  # o alcance da cura da curandeira e da carapaça do tatu
# o chefão de cada lugar: o mesmo bicho na defesa (a cada dez níveis) e no evento (gigante, a cada seis horas, com a vida
# dividida por todo mundo). `skill` é o ataque dele (na defesa e, no evento, de longe), `every` de quantos em quantos segundos
BOSSES = {
    "praca": {"key": "reigosma", "label": "Gosmatriz", "art": "a", "element": None, "hp": 12.0, "speed": 4.0, "armor": .2, "skill": "divide",
              "text": "Com dois terços e com um terço da vida, ela se divide em três gosmas. Gigante, a ninhada a protege: o golpe afunda nas crias, o poder em área as limpa, e sem cria ela fica mais exposta."},
    "vulcao": {"key": "dragao", "label": "Dragão de Brasa", "element": "brasa", "hp": 13.0, "speed": 4.2, "armor": .25, "skill": "sopro",
               "every": 6.0, "fireproof": True, "text": "Cospe fogo no bichinho mais perto, que fica dois segundos sem bater. O fogo não o queima. Gigante, quem chega perto sem provocar leva o fogo triplo, e quem provoca o segura."},
    "praia": {"key": "kraken", "label": "Kraken", "element": "mare", "hp": 13.0, "speed": 3.8, "armor": .2, "skill": "tinta", "every": 7.0,
              "swim": True, "text": "Solta tinta nos bichinhos perto, que erram metade dos golpes por três segundos (o poder e o combo não erram). A lentidão pega pela metade. Gigante, a tinta é mais grossa e os braços prendem quem ela pega."},
    "bosque": {"key": "ent", "label": "Ent Ancião", "element": "folha", "hp": 11.0, "speed": 3.5, "armor": .3, "skill": "raiz", "regen": .015,
               "text": "Fecha as feridas depressa, menos queimando."},
    "pico": {"key": "avetrovao", "label": "Ave-trovão Gigante", "art": "a", "element": "raio", "hp": 9.5, "speed": 4.6, "armor": .1, "skill": "arrancada",
             "every": 5.0, "fly": True, "text": "Voa (a lentidão e o cipó não pegam) e dá arrancadas para a frente. Gigante, solta o raio em todo o time, e quem tem vida segura o choque."},
    "gruta": {"key": "sombra", "label": "Sombra Faminta", "art": "a", "element": "sombra", "hp": 12.0, "speed": 4.0, "armor": .2, "skill": "some", "every": 6.0,
              "text": "Some no escuro de tempos em tempos (só o poder e o combo acertam) e come quem cai perto dela, para se curar. Gigante, sai do escuro para comer: à vista, o golpe a acha, e o poder ou o combo a espanta da refeição."},
    "pantano": {"key": "saporei", "label": "Sapo-rei", "element": "folha", "hp": 12.5, "speed": 3.8, "armor": .25, "skill": "tinta", "every": 6.0,
                "text": "Cospe lama nos bichinhos perto, que erram metade dos golpes por três segundos. Gigante, estica a língua e engole quem mais ameaça (quem provoca se oferece), a lama segura os passos e ele não sai do lugar."},
    "geleira": {"key": "mamute", "label": "Mamute de gelo", "element": "mare", "hp": 16.0, "speed": 2.8, "armor": .45, "skill": "pisao", "every": 7.0,
                "text": "A casca de gelo segura quase metade do golpe, e o pisão atordoa os bichinhos perto. Gigante, as pontas de gelo atordoam o da frente e prendem o pé de todos em volta: o golpe sai mais devagar."},
    "dunas": {"key": "escorpiao", "label": "Escorpião-rei", "element": "brasa", "hp": 14.0, "speed": 4.4, "armor": .4, "skill": "sopro", "every": 5.0,
              "fireproof": True, "text": "O ferrão deixa o bichinho mais perto dois segundos sem bater. O fogo não o queima. Gigante, a carapaça segura o golpe miúdo (o golpe forte a racha) e o ferrão envenena quem cola nele."},
    "cidadela": {"key": "grifo", "label": "Grifo da tempestade", "element": "raio", "hp": 11.0, "speed": 5.0, "armor": .2, "skill": "arrancada",
                 "every": 4.5, "fly": True, "text": "Voa (a lentidão e o cipó não pegam) e dá arrancadas para a frente, mais vezes. Gigante, mergulha no bichinho que mais ameaça, e o vento das asas desvia o poder."},
    "abismo": {"key": "devoradorrei", "label": "Devorador do abismo", "element": "sombra", "hp": 18.0, "speed": 3.2, "armor": .35, "skill": "some",
               "every": 5.5, "regen": .01, "text": "Some no escuro (só o poder e o combo acertam), fecha as feridas e come quem cai perto dele. Gigante, no escuro, morde quem mais ameaça: arranca um pedaço da vida (a casca não segura), que vira vida dele, e deixa a fome, e quem foi mordido não se cura."},
    "pedreira": {"key": "golem", "label": "Golem Colossal", "element": "rocha", "hp": 15.0, "speed": 3.0, "armor": .6, "skill": "pisao", "every": 8.0,
                 "text": "A casca segura mais da metade do golpe (a rachadura abre) e o pisão atordoa os bichinhos perto. Gigante, a casca segura o golpe e o poder de quem bate sozinho, e o combo a racha e passa inteiro."},
}
BOSS_KEYS = {b["key"] for b in BOSSES.values()}


def boss_the(spec: dict, cap: bool = False, before: str = "") -> str:
    """O nome do chefão com o artigo dele (`art`, "o" se não diz): "a Gosmatriz", "o Dragão de Brasa". `before` junta a
    preposição ("de" vira "da Gosmatriz", "em" vira "na Gosmatriz"); `cap` é para o começo da frase."""
    art = spec.get("art", "o")
    word = {"": art, "de": "d" + art, "em": "n" + art}[before]
    return f"{word[0].upper() + word[1:] if cap else word} {spec['label']}"


EVENT_EVERY = {1: 12.0, 2: 8.0, 3: 6.0}  # o ataque de longe do chefão de evento, de quantos em quantos segundos, por fase
EVENT_TEXT = {  # o que o chefão de evento faz na defesa do lugar dele, de longe
    "divide": "joga gosmas no caminho", "sopro": "cospe fogo no bichinho mais forte do time (dois segundos sem bater)",
    "tinta": "cobre o time de tinta (erram metade dos golpes)", "raiz": "cura os monstrinhos do caminho",
    "arrancada": "solta raios num bichinho do time (um segundo e meio sem bater)", "some": "apaga a luz (o time erra metade dos golpes)",
    "pisao": "faz o chão tremer (o time fica um segundo sem bater)"}
EVENT_TEXT_BY = {"kraken": "cobre o time de tinta grossa (erram nove de cada dez golpes; o poder não erra) e os prende nos braços",
                 "mamute": "bate as patas no chão e o gelo estoura em pontas: o da frente fica atordoado e todos em volta ficam com o pé no gelo (o golpe mais devagar)",
                 "grifo": "bate as asas e a rajada de vento deixa um bichinho um segundo e meio sem bater; mergulha em arrancadas, mais vezes, no que mais ameaça",
                 "saporei": "estica a língua e engole quem mais ameaça por 8 s (quem provoca se oferece), e a lama segura os passos",
                 "escorpiao": "o ferrão alcança de longe quem está mais colado nele e deixa o veneno, que soma em quem segue colado; a carapaça segura o golpe miúdo",
                 "avetrovao": "do alto, solta o raio em todo o time; o grande deixa o mais frágil um segundo e meio sem bater (quem tem vida segura o choque), e mergulha em arrancadas até quem mais ameaça",
                 "ent": "prende o time nas raízes e a seiva fecha as feridas dele, menos as que quem vence a Folha abriu (a queimada fica)",
                 "golem": "faz o chão tremer (o time fica um segundo sem bater); a casca segura quem bate sozinho, e o combo a racha e passa inteiro",
                 "sombra": "some no escuro (só o poder e o combo a acham) e come quem cai perto, à vista: o poder a espanta da refeição",
                 "devoradorrei": "apaga tudo e, no escuro, morde quem mais ameaça (a casca não segura), se cura com o pedaço e deixa a fome: quem foi mordido não se cura"}  # o que muda num chefão só, pela chave
# o golpe que tira vida (30/11/2026, o pedido do dono: "eles precisam atacar, tirar vida dos personagens, fazer eles darem
# respawn"; a proposta em docs/bichinho-chefoes-golpe.md). É o poder da Rainha das Doze (`QUEEN_ARCANE`) levado a todo
# chefão de evento e chamado: no ataque de longe (`EVENT_EVERY`), o poder do elemento dele tira vida. Seis chefões batem
# num alvo só (`one`: quem provoca; sem ele, o do ataque dele) com `BOSS_ONE` mordidas e respingam `BOSS_SPRAY` nos
# outros; os outros seis soltam a onda (`area`), `BOSS_AREA` mordidas em cada um. Quem bate num só é o chefão cujo momento
# pede o tanque ou o elemento; a onda é dos que pedem o golpe, o arcano ou o grupo (o tanque não a puxa: ali vale bater
# mais). A guarda, a defesa e a roda seguram; quem cai fica `QUEEN_DOWN` segundos fora (sem bater, sem combo) e volta com a
# vida cheia. A mordida: no evento, `EVENT_BITE` (as forças são iguais para todos); no chamado, a de um monstrinho do nível
# do grau (`petlair.level`), como a Rainha. A medida: scripts/bichinho_chefao_golpe.py
BOSS_SHAPE = {"dragao": "one", "avetrovao": "one", "saporei": "one", "escorpiao": "one", "ent": "one", "mamute": "one",
              "grifo": "area", "devoradorrei": "area", "sombra": "area", "reigosma": "area", "kraken": "area", "golem": "area"}
BOSS_ONE, BOSS_AREA, BOSS_SPRAY = 30.0, 12.0, .15
# cada chefão com o golpe dele (01/12/2026, o dono: "não calibre todos os chefes iguais, eles precisam ter sua
# individualidade também, alguns vão ser melhor mesmo sem tank outros não, alguns precisam de arcano"): o que muda do
# padrão acima. `one`/`area`: as mordidas; `spray`: o respingo; `bare`: o golpe num só em quem não provoca sai tantas
# vezes mais forte (sem ninguém segurando, ele não se contém). A medida: docs/bichinho-chefoes-golpe.md
BOSS_TUNE: dict[str, dict] = {
    # o Ent (10/12/2026): a seiva fecha qualquer ferida, menos a queimada (a lore: "árvore tem medo de fogo"). O que quem vence
    # a Folha tira dele não entra na ferida que a cura fecha (`burn`), em todo contexto. A resposta: o elemento que vence o dele
    "ent": {"burn": True},
    # o Golem (10/12/2026): só a rachadura entra (a lore). O combo racha a casca e passa inteiro (a guarda não o segura); o golpe
    # e o poder de quem bate sozinho, não. Contra quem bate sozinho, a favor do grupo. A rachadura aberta por segundos (o golpe
    # e o poder entrando por ela) foi medida e deixou a Reunião 50% mais fácil
    "golem": {"seam": True},
    # o Dragão pede o tanque (o Fôlego de fogo atordoa quem mais bate, e o golpe não quebra a concentração dele): quem
    # provoca segura o fogo e se sustenta, perdendo um pouco (o dono, 01/12/2026); sem ninguém provocando, o fogo sai
    # triplo em quem mais bate. Era 15; subiu para 20 no mesmo dia ("a queda não significa perder, ele vai dar respawn,
    # poderia aumentar até um pouco mais o dano do dragão"). Na fase 3, o tanque das builds chega a 2% sem cair; sem ele,
    # caem 11 a 12 vezes, e o trio com tanque tira 17% mais. Com 25, o trio com tanque cai inteiro na fase 3
    "dragao": {"one": 20.0, "bare": 3.0},
    # o Kraken, o anti-golpe pelo poder (02/12/2026, o dono: "a ideia é deixar o kraken anti golpe"; 08/12/2026: "ele é anti
    # golpe devido ao poder que, quando solta, fica o tempo recebendo quase nada de dano de golpe"). A tinta pega o golpe e
    # deixa o poder passar, em todo contexto (o evento, o covil, a Reunião e a Rainha):
    # - `ink`: quem leva a tinta erra tanto do golpe, por tantos segundos (o padrão é metade, por 3 s); o golpe que erra na
    #   tinta carrega o poder (o poder e o combo não erram);
    # - `grab`: os braços prendem quem a tinta pegou, dentro dela, enquanto ela dura (no lugar do empurrão de 03/12/2026,
    #   que tirava o time da tinta e pegava todas as builds igual);
    # - `fury`: a cada fase (no evento) ou irmão caído (na Reunião), a tinta vem tanto mais depressa (o tipo dele na fúria).
    # A medida (scripts/bichinho_chefoes_habilidades.py, 08/12/2026): a tinta tirava −3 pontos de golpe a mais que de arcano
    # no evento, −7 na Reunião e −4 na fúria (todos igual); agora +24, +33 e +51. A guarda (`petreunion.DEFENSE`) continua
    # a do anti-golpe, e a dureza da Reunião fica a de hoje; no evento ele cai 1,7 vez mais depressa (era o mais duro dos
    # doze pelo empurrão e pelo enrosco, que pegavam todos; fica no grupo dos duros). Ainda aceita `push` e `drag` (a onda e o
    # enrosco de antes), sem uso
    "kraken": {"ink": (.9, 7.0), "grab": True, "fury": .8, "mend": 4.8},
    # o Sapo-rei, contra quem luta sem tanque (08/12/2026): o golpe da lore dele na luta solta é a língua (`petreunion.SKILLS`,
    # `LORE_SKILL`), que engole o que mais ameaça e castiga com tempo; quem provoca se oferece. A lama fica na onda dele:
    # - `mud`: a onda de sempre do Curandeiro é a lama do brejo, que segura os passos por tantos segundos (a lentidão);
    # - `stride`: o rei preguiçoso não sai do lugar (a língua e a lama alcançam por ele): tanto do passo do papel.
    # A medida (scripts/bichinho_chefoes_habilidades.py, 8 sementes): com o tanque, a língua tira 2% do trio; sem ele, o golpe
    # sozinho perde 33%; na Reunião, quem se oferece é o tanque (30% contra 8% do golpe). A lama cegando (a tinta do Kraken) saiu
    # da luta solta; o momento dele é a própria língua (`petreunion.LORE_MOMENT`)
    "saporei": {"mud": 3.0, "stride": 0.0},
    # a Gosmatriz, contra o alvo único (08/12/2026): a ninhada a protege, e o poder em área a limpa.
    # - `soak`: o golpe afunda na gosma: a cria sente tanto do golpe (o poder, inteiro);
    # - `window`: a guarda dela (`petreunion.DEFENSE`) vale inteira enquanto há cria de pé, e a de fora sem ela;
    # - `fury`: furiosa, solta a ninhada mais depressa. A ninhada, de 16 em 16 s (era 12).
    # A medida (scripts/bichinho_chefoes_habilidades.py): a ninhada tirava +11 de golpe sobre o arcano, menos que a guarda
    # (+34); agora +38, mais que a guarda (+32); o tanque, que bate num só, perde mais que a área
    "reigosma": {"soak": .5, "window": "ninhada", "fury": .8},
    # o Devorador, o atacante (09/12/2026, o dono: "ia atrás das contas fortes e nem fazia cócega"; a ideia dele: "ele pode ter
    # corta cura, isso ninguém tem"; e o escuro fica: "aquele poder era legal e bem único dele"): o golpe da lore dele na luta
    # solta é o escuro com a boca (`petreunion.SKILLS["escuro"]`, `LORE_SKILL`). Ele some e, no escuro, morde quem mais ameaça,
    # arranca um pedaço da vida de quem pega atravessando a casca, o pedaço vira vida dele (o roubo de vida) e deixa a fome (não
    # se cura). Segura a sala derrubando e se fartando, não se escondendo: o sumir é curto. O mesmo em todo contexto (o dono:
    # nada de um jeito no evento e outro na Reunião); não come quem cai (isso é da Sombra, e as duas juntas o deixavam imortal).
    # A medida (scripts/bichinho_chefoes_habilidades.py, a terça de verdade de 08/12): ele derrubava 9 bichinhos por hora e cada
    # golpe tirava 0,00% da conta forte; a medida de agora está na ficha ("O alvo de cada um")
    "devoradorrei": {},
    # a Sombra (09/12/2026): furiosa, some mais vezes (o escuro dela vem mais depressa). Com o "come quem cai" igual no evento e
    # na Reunião (o dono: o mesmo jeito em todo contexto), o escuro já pesava mais na Reunião e a fúria quase não somava
    "sombra": {"fury": .85},
}
# o golpe que erra ainda dá garra (conta para o poder): o golpe dado, não o acerto, como na arena. `INK_GARRA` é o erro
# na tinta (a do Kraken, a do Sapo-rei, o apagão da Sombra); `MISS_GARRA`, qualquer erro (a esquiva, a frustração).
# Medido em 03/12/2026 (a pergunta do dono, scripts/bichinho_chefao_builds.py --garra): sem garra no erro, o golpe quase
# não muda (o poder é pouco do dano dele; no Kraken, 46% → 47%), o arcano nada (o poder dele sai a cada golpe, e o poder
# não erra), e quem perde é o tanque (Kraken 41% → 45%, Sombra 19% → 25%): pune a build errada, e fica como está
INK_GARRA = MISS_GARRA = True
BOSS_BROKEN = .1  # o golpe interrompido (o `disrupt` da build de golpe) sai com tanto da força
EVENT_BITE = 500.0  # a mordida do evento: com as forças igualadas, o de golpe aguenta umas 24; o tanque, umas 66


def strike_text(boss: dict) -> dict:
    """O golpe que tira vida, para a página: o nome e o que faz."""
    one = BOSS_SHAPE.get(boss["key"]) == "one"
    every = " / ".join(f"{v:g}" for v in EVENT_EVERY.values())
    return {"shape": "one" if one else "area", "label": "Poder num só" if one else "Onda de poder",
            "text": (f"A cada {every} s (pela fase), solta o poder do elemento num bichinho, cheio; os outros sentem um pouco. Quem tem Provocação puxa o golpe."
                     if one else f"A cada {every} s (pela fase), solta uma onda de poder que pega todos os bichinhos.")
            + (f" Sem ninguém com Provocação, o golpe sai {BOSS_TUNE[boss['key']]['bare']:g} vezes mais forte." if one and BOSS_TUNE.get(boss["key"], {}).get("bare", 1.0) > 1 else "")
            + (f" A onda joga todos para longe (fora do posto, {BOSS_TUNE[boss['key']]['push']:g} s sem bater até voltar) e eles voltam enroscados, com o golpe {BOSS_TUNE[boss['key']]['drag'][1]:g} vezes mais devagar por {BOSS_TUNE[boss['key']]['drag'][0]:g} s (o poder não atrasa)."
               if not one and BOSS_TUNE.get(boss["key"], {}).get("push") else "")
            + (f" A tinta dele faz errar {BOSS_TUNE[boss['key']]['ink'][0]:.0%} dos golpes por {BOSS_TUNE[boss['key']]['ink'][1]:g} s (o poder e o combo não erram)"
               + (", e os braços prendem quem ela pega enquanto ela dura" if BOSS_TUNE[boss["key"]].get("grab") else "")
               + (". Furioso, solta a tinta mais vezes." if BOSS_TUNE[boss["key"]].get("fury", 1.0) < 1 else ".")
               + (" Fora da tinta, o golpe acha o manto dele mais fácil." if (petreunion_defense(boss["key"]) or (0, 0))[2:] else "")
               + (" Ele se refaz: fecha boa parte das próprias feridas." if BOSS_TUNE[boss["key"]].get("mend") else "")
               if BOSS_TUNE.get(boss["key"], {}).get("ink") else "")
            + _lore_text(boss["key"])
            + f" Quem cai fica {QUEEN_DOWN:g} segundos fora e volta com a vida cheia. O Golpe firme às vezes quebra a concentração, e o poder sai fraco."}


def _lore_text(key: str) -> str:
    """O golpe da lore que a luta solta dá a um chefão no lugar do da defesa (`petreunion.LORE_SKILL`) e a lama na onda dele."""
    from . import petreunion
    tune, skill = BOSS_TUNE.get(key, {}), petreunion.LORE_SKILL.get(key)
    out = ""
    if skill == "escuro":
        sk = petreunion.SKILLS[skill]
        out += (f" A cada {sk['every']:g} s, apaga tudo e some por {f"{sk['secs']:g}".replace(".", ",")} s; no escuro, a boca morde o bichinho que mais"
                f" ameaça e arranca {sk['bite']:.0%} da vida dele (a guarda e a defesa não seguram), e deixa a fome: por"
                f" {sk['bite_secs']:g} s, quem foi mordido não se cura.")
        if sk.get("drain"):
            out += " O pedaço que ele arranca vira vida dele."
    meal = petreunion.SKILLS["some"] if key == "sombra" else None
    if meal and meal.get("meal"):  # a Sombra: comer a tira do escuro (09/12/2026)
        out += (f" A cada {f"{meal['every']:g}".replace(".", ",")} s, some por {f"{meal['secs']:g}".replace(".", ",")} s (só o poder e"
                f" o combo a acham). Quando um bichinho cai perto, ela sai do escuro e come por {f"{meal['meal']:g}".replace(".", ",")} s,"
                " à vista: o golpe a acha, e o poder ou o combo que a acerta a espanta, e ela não se cura.")
    if skill == "ferrao":  # o Escorpião (09/12/2026): o ferrão de longe no que cola, com o veneno
        sk = petreunion.SKILLS[skill]
        out += (f" A cada {sk['every']:g} s, o ferrão alcança de longe o bichinho mais colado nele, que fica {sk['numb']:g} s dormente (sem bater), e deixa o veneno, que corre por"
                f" {sk['secs']:g} s; quem segue colado leva outra picada com a primeira ainda correndo. Quem bate de longe leva uma"
                " picada rasa. A carapaça segura o golpe miúdo, e o golpe forte (o crítico) a racha.")
    if skill == "raio":  # a Ave-trovão (10/12/2026): o raio em todos, separado da arrancada do Grifo
        sk = petreunion.SKILLS[skill]
        out += (f" A cada {sk['every']:g} s, a tempestade cai em todo o time, a mesma conta para todos (quem tem mais vida sente"
                f" menos), e o raio grande deixa o mais frágil {f"{sk['secs']:g}".replace(".", ",")} s sem bater, se o machucou de"
                " verdade: quem tem vida segura o choque. E mergulha na arrancada até quem mais ameaça, sem bater nela: quem bate é o raio.")
    if tune.get("bare", 1.0) > 1:  # o Dragão (11/12/2026): o sopro no mais perto pede o tanque, em todo contexto
        out += (" O sopro vai no bichinho mais perto: quem provoca segura o fogo, e quem chega perto sem provocar leva o fogo"
                f" {tune['bare']:g} vezes mais forte.")
    if skill == "gelo":  # o Mamute (11/12/2026): as pontas de gelo, separadas do pisão do Golem
        sk = petreunion.SKILLS[skill]
        out += (f" A cada {sk['every']:g} s, bate as patas no chão e o gelo estoura em pontas: o bichinho da frente fica"
                f" {sk['stun']:g} s atordoado, e todos em volta ficam com o pé no gelo, com o golpe"
                f" {f"{sk['chill']:g}".replace(".", ",")} vez mais devagar por {sk['secs']:g} s.")
    if key in petreunion.QUICK and petreunion.QUICK[key] < 1:  # o Grifo (11/12/2026): a arrancada dele, mais vezes
        out += (" Mergulha em arrancadas no bichinho que mais ameaça (no empate, o mais longe) e bate nele, mais vezes que os"
                " outros chefões.")
    if tune.get("burn"):  # o Ent (10/12/2026): a seiva não fecha a queimada
        out += " A seiva fecha as feridas dele, menos as que quem vence a Folha abriu: a queimada fica."
    if tune.get("seam"):  # o Golem (10/12/2026): só a rachadura entra
        out += " O combo racha a casca e passa inteiro: a guarda dele não o segura, e o golpe e o poder de quem bate sozinho, sim."
    if skill == "lingua":
        sk = petreunion.SKILLS[skill]
        out += (f" A cada {sk['every']:g} s, estica a língua no bichinho que mais ameaça, de qualquer distância, e o engole por"
                f" {sk['secs']:g} s (sem bater); quem provoca se oferece no lugar.")
    if tune.get("soak"):
        out += f" As crias seguram o golpe: ele afunda na gosma (a cria sente {tune['soak']:.0%} dele; o poder, inteiro)."
    if tune.get("window") == "ninhada":
        out += " Sem cria em volta, ela fica mais exposta."
    if tune.get("mud"):
        out += f" A onda dele é a lama do brejo, que segura os passos por {tune['mud']:g} s."
    if tune.get("stride") == 0:
        out += " Não sai do lugar."
    return out


def petreunion_defense(key: str) -> tuple | None:
    """A defesa do chefão na luta solta (`petreunion.DEFENSE`), sem importar o módulo no começo (ele importa este)."""
    from . import petreunion
    return petreunion.DEFENSE.get(key)


def boss_strike(key: str, level: int | None = None) -> dict:
    """O golpe que tira vida do chefão `key`: o dano no alvo e a fração nos outros. Sem `level`, o do evento."""
    bite = EVENT_BITE if level is None else hp_at(level) * ATK_K
    tune = BOSS_TUNE.get(key, {})
    if BOSS_SHAPE.get(key) == "one":
        return {"arcane": tune.get("one", BOSS_ONE) * bite, "splash": tune.get("spray", BOSS_SPRAY), "shape": "one", "bare": tune.get("bare", 1.0)}
    return {"arcane": tune.get("area", BOSS_AREA) * bite, "splash": 1.0, "shape": "area"}


# o momento de cada chefão do lugar (23/11/2026, o pedido do dono: "hoje eles tão um saco de pancada"; a proposta em
# docs/bichinho-chefoes-momentos.md). Só no chefão de evento e no chamado (o `siege`): de `MOMENT_EVERY` em
# `MOMENT_EVERY` segundos ele faz a coisa dele por `len` segundos, e a resposta certa passa por ela (o jokenpô das builds,
# a regra do dono: num chefão um jeito vale mais que outro). As peças são as da defesa:
# - `block`: o quanto do golpe (`hit`), do poder (`power`) e do combo (`combo`) entra durante o momento;
# - `pass`: "weak" deixa passar inteiro quem tem o elemento que vence o dele (a fraqueza de sempre);
# - `end`: acaba antes com tantos combos (`combo`), acertos de quem vence o elemento dele (`pass`), ataques do momento em quem
#   provoca (`taunt`), golpes firmes de perto (`firm`: a chance do Golpe firme de cada golpe, somada), poderes de um bichinho
#   só nele (`power`)
#   ou quando os filhotes caem (`brood`, só no cerco). Desde 12/12/2026 todos os doze acabam pela resposta (o dono: a cabeça
#   nova da Rainha só cansa com ela), em todo contexto da luta solta (`petreunion.END_COUNT`);
# - `strike`: o ataque durante o momento (de `each` em `each` segundos; `stun` sem bater, `blind` erra metade, `slow` bate
#   na metade do ritmo; o alvo: `taunt` vai em quem provoca, `strong` no que mais bate, `rand` num sorteado, `all` em todos);
# - `sting`: o ataque no fim, se ninguém achou a resposta;
# - `window`: depois, tantos segundos levando a mais (a janela de castigo).
# A resposta (`answer`) diz qual build ou jeito de time passa melhor: o tanque, o elemento, o grupo, o golpe ou o arcano.
MOMENT_FIRST, MOMENT_EVERY = 12.0, 30.0
MOMENTS = {
    "avetrovao": {"label": "Tempestade", "answer": "tanque", "len": 10.0, "block": {"hit": 0.0},
                  "strike": {"each": 1.0, "kind": "stun", "secs": 2.5, "target": "rand", "taunt": True}, "end": {"taunt": 8},
                  "window": (4.0, .5),
                  "text": "Sobe e some da tela: o golpe não alcança, só o poder e o combo. Lá de cima, um raio por segundo atordoa um bichinho (quem provoca puxa os raios). Oito raios em quem provoca a cansam, e ela volta."},
    "grifo": {"label": "Escudo de vento", "answer": "golpe", "len": 10.0, "block": {"power": .2, "combo": .2},
              "strike": {"each": 2.5, "kind": "blind", "secs": 2.0, "target": "rand"}, "end": {"firm": 3}, "window": (4.0, .5),
              "text": "O vento desvia o poder e o combo (só um quinto entra); o golpe de perto passa inteiro, e três golpes firmes rasgam o vento."},
    "escorpiao": {"label": "Enterrado", "answer": "elemento", "len": 10.0, "block": {"hit": 0.0, "power": 0.0, "combo": 0.0}, "pass": "weak",
                  "end": {"pass": 3}, "sting": {"kind": "stun", "secs": 3.0, "target": "strong", "splash": True}, "window": (4.0, .5),
                  "text": "Se enterra: só quem vence a Brasa o acha na areia, e três acertos o arrancam. Se ninguém achar, sai debaixo do mais forte com o ferrão."},
    "dragao": {"label": "Fôlego de fogo", "answer": "tanque", "len": 8.0,
               "strike": {"each": 2.0, "kind": "stun", "secs": 2.5, "target": "strong", "taunt": True}, "end": {"taunt": 3}, "window": (3.0, .5),
               "text": "Cospe fogo de dois em dois segundos no bichinho que mais bate (quem provoca toma o fogo no lugar). Três sopros em quem provoca o deixam sem fôlego."},
    "golem": {"label": "Casca de pedra", "answer": "grupo", "len": 10.0, "block": {"hit": 0.0, "power": 0.0}, "end": {"combo": 2},
              "window": (5.0, .5), "text": "Fecha a casca: o golpe e o poder não entram. O combo atravessa, e dois combos a quebram."},
    "mamute": {"label": "Nevasca", "answer": "elemento", "len": 12.0,
               "strike": {"each": 12.0, "kind": "slow", "secs": 12.0, "target": "all", "spare_weak": True, "k": 3.0}, "end": {"pass": 3},
               "window": (4.0, .5),
               "text": "A nevasca deixa o time batendo num terço do ritmo, menos quem vence a Maré; três acertos dele encerram a nevasca."},
    # o Kraken é o anti-golpe (o dono, 02/12/2026): na tinta, o golpe de perto se perde e o poder passa pela metade
    "kraken": {"label": "Nuvem de tinta", "answer": "grupo", "len": 10.0, "block": {"hit": 0.0, "power": .5}, "end": {"combo": 2},
               "strike": {"each": 10.0, "kind": "blind", "secs": 10.0, "target": "all", "garra": True}, "window": (4.0, .5),
               "text": "Some na tinta: o golpe se perde e só metade do poder chega. Dois combos limpam a água."},
    "saporei": {"label": "A língua", "answer": "tanque", "len": 8.0,
                "strike": {"each": 8.0, "kind": "stun", "secs": 8.0, "target": "strong", "taunt": True}, "end": {"taunt": 1}, "window": (3.0, .5),
                "text": "Engole o bichinho que mais bate por oito segundos (quem provoca se oferece no lugar). Com quem provoca na boca, fica de boca cheia."},
    "sombra": {"label": "Apagão", "answer": "arcano", "len": 8.0, "block": {"hit": 0.0}, "end": {"power": 4}, "window": (4.0, .5),
               "strike": {"each": 8.0, "kind": "blind", "secs": 8.0, "target": "all"},
               "text": "Apaga a luz: o golpe não acha ela, só o poder e o combo. Quatro poderes do mesmo bichinho nela acendem a luz."},
    "devoradorrei": {"label": "A fome", "answer": "golpe", "len": 12.0, "block": {"power": .25, "combo": 0.0}, "end": {"firm": 3}, "window": (4.0, .5),
                     "text": "Abre a boca e come o combo inteiro e três quartos do poder; o golpe de perto passa, e três golpes firmes fecham a boca."},
    "ent": {"label": "Raiz funda", "answer": "elemento", "len": 10.0, "block": {"hit": 0.0, "power": 0.0, "combo": 0.0}, "pass": "weak",
            "end": {"pass": 3}, "window": (4.0, .5),
            "text": "Crava as raízes e fecha cada ferida; só quem vence a Folha corta, e três acertos arrancam a raiz."},
    "reigosma": {"label": "A ninhada", "answer": "arcano", "len": 12.0, "block": {"hit": 0.0, "power": 0.0, "combo": 0.0}, "end": {"brood": 4, "power": 4},
                 "window": (4.0, .5), "text": "Solta quatro gosmas grandes que a protegem: enquanto houver uma, nada chega nela. O poder em área limpa a ninhada: quatro poderes do mesmo bichinho nela a abrem."},
}
MOMENT_BROOD_HP = 3.0  # a vida de cada gosma da ninhada: tantos segundos dos golpes do time inteiro num alvo só (o poder em área limpa as quatro juntas)
ANSWERS = {"tanque": "o tanque (quem provoca)", "elemento": "o elemento que vence o dele", "grupo": "o grupo (o combo)",
           "golpe": "o golpe (a build de golpe)", "arcano": "o poder (a build de arcano)"}
# o fim de cada momento pela resposta, para o texto (o `end` da luta solta; a ninhada do cerco fica de fora)
END_TEXT = {"combo": ("um combo", "{n} combos"), "pass": ("um acerto de quem vence o elemento dele", "{n} acertos de quem vence o elemento dele"),
            "taunt": ("o ataque do momento em quem provoca", "{n} ataques do momento em quem provoca"),
            "firm": ("um golpe firme de perto", "{n} golpes firmes de perto"), "power": ("um poder", "{n} poderes do mesmo bichinho")}


def moment_end(key: str) -> str | None:
    """O que encerra o momento do chefão `key` antes do tempo, na luta solta ("dois combos"), ou None."""
    end = {k: v for k, v in (MOMENTS.get(key, {}).get("end") or {}).items() if k in END_TEXT}
    if not end:
        return None
    k, n = next(iter(end.items()))
    one, many = END_TEXT[k]
    return one if n == 1 else many.format(n=_num_pt(n))


def _num_pt(n: int) -> str:
    return ("um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez")[n - 1] if 1 <= n <= 10 else str(n)
SPROUT = {"label": "Cogumelinho", "hp": .3, "speed": 9.0}
MODS = {  # os jeitos das levas de nível alto: a partir de que nível e o que mudam
    "veloz": {"label": "veloz", "from": 50, "speed": 1.3},
    "blindado": {"label": "blindado", "from": 100, "armor": .2},
    "gigante": {"label": "gigante", "from": 150, "hp": 2.0, "speed": .8},
    "esquivo": {"label": "esquivo", "from": 200, "dodge": .15},
    "furioso": {"label": "furioso", "from": 300, "fly": True},
}
# o protegido (19/11/2026, a ideia do dono): do nível 1000 em diante, um monstrinho a cada tantos de cada leva não sente o
# próprio elemento. O golpe, o poder e os efeitos de quem tem o elemento dele não pegam; o combo atravessa ("o motivo de
# ser imune a um elemento é precisar de ajuda de alguém"). Sozinho em casa, ele passa e tira uma vida: a resposta é um
# amigo no lugar (o combo, ou o golpe de outro elemento), mais vida ou outro lugar. No Forte não vem (no cristal, ele
# morderia até o fim). A medida: scripts/bichinho_imunes.py e docs/bichinho-imunes.md
PROTECTED = ((2000, 2), (1500, 3), (1000, 4))  # a partir de que nível (o que a pessoa vê), um a cada quantos da leva
RETARGET_TRIES = {"alerta": 1, "curioso": 1, "foco": 3, "frustrado": 3}  # os outros humores insistem duas vezes

# A partir do nível 100, cada chefão traz um desafio; a sequência se repete a cada 50 níveis.
SPECIALS = (
    {"key": "horda", "label": "Horda numerosa", "text": "Mais inimigos, com menos vida. Dano em área ajuda a conter o grupo."},
    {"key": "rapidos", "label": "Investida rápida", "text": "Os inimigos terrestres chegam mais depressa e causam mais estrago. A lentidão é mais eficaz contra eles."},
    {"key": "regeneracao", "label": "Chefão regenerativo", "text": "O chefão se cura depressa e causa mais dano se chegar. Golpes fortes interrompem a cura por dois segundos."},
    {"key": "longa", "label": "Onda prolongada", "text": "Os inimigos chegam por mais tempo. Mantenha o ataque e, na sobrevivência, cuide da vida do time."},
    {"key": "escudos", "label": "Inimigos com escudos", "text": "Os pontos mostram os dois acertos que cada escudo segura; efeitos ainda passam. Ataques frequentes quebram a proteção mais depressa."},
)


# os graus da defesa (30/11/2026, a ideia do dono: "de 2k em 2k dá um bump considerável na força, o personagem já vai
# ganhar um presente", como os tormentos do Diablo). Nos marcos (`MILESTONES`, onde sai a lendária do lugar), os
# monstrinhos passam a ter a vida de tantos níveis acima (o número na tela não muda) e cada chefão traz um desafio a
# mais. O porquê: com as sete peças vestidas, o poder dos itens cresce ~9% por nível (os seis tipos com peso igual, `petgear.WEIGHT`), mais
# que os 7,5% da vida (`GROWTH`), e o muro ficava 13% acima do nível de onde os itens caíram. O salto devolve a
# distância a cada marco: com o equipamento do grau, entra-se nele com pouca folga e para-se na porta do próximo
# (medida em docs/bichinho-graus.md). Cresce de propósito: a folga dos itens cresce com o nível
GRADES = ((2000, 250), (4000, 550), (6000, 900))  # o nível exibido em que o grau começa e os níveis de vida a mais


def grade(level: int) -> int:
    """O grau do nível exibido: 0 antes do primeiro marco."""
    return sum(level >= start for start, _ in GRADES)


def grade_hp(level: int) -> int:
    """Os níveis de vida que o grau soma aos monstrinhos do nível exibido."""
    return next((extra for start, extra in reversed(GRADES) if level >= start), 0)


def grade_view(level: int) -> dict | None:
    """O grau para a página: o de agora (com o que ele soma) e o próximo; nada antes do nível 1000."""
    n = grade(level)
    nxt = next((start for start, _ in GRADES if level < start), None)
    if not n and level < 1000:
        return None
    return {"n": n, "label": f"Grau {_roman(n)}" if n else "Normal", "hp": grade_hp(level), "challenges": 1 + n,
            "next": nxt, "next_label": f"Grau {_roman(n + 1)}" if nxt else None}


def special(level: int) -> dict | None:
    """O desafio do nível exibido, igual para todas as pessoas e lugares. Em cada grau, o chefão traz mais um, os
    seguintes da sequência (`keys`), com os nomes e os textos juntos."""
    if level < 100 or level % 10:
        return None
    start = (level // 10 - 10) % len(SPECIALS)
    picks = [SPECIALS[(start + i) % len(SPECIALS)] for i in range(min(len(SPECIALS), 1 + grade(level)))]
    if len(picks) == 1:
        return picks[0] | {"keys": [picks[0]["key"]]}
    return {"key": picks[0]["key"], "keys": [s["key"] for s in picks], "label": " + ".join(s["label"] for s in picks),
            "text": " ".join(s["text"] for s in picks)}


def next_special(level: int, siege: bool = False) -> dict:
    """O próximo desafio, inclusive o que está pausado pelo chefão de evento."""
    level = level if siege and special(level) else max(100, (level // 10 + 1) * 10)
    return {"level": level, **special(level)}


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def hp_at(level: int) -> float:
    return BASE_HP * GROWTH ** (level - 1)


def roster(place: str, level: int) -> list[dict]:
    """Os monstrinhos do nível, na ordem em que entram: o mesmo lugar e o mesmo nível dão sempre os mesmos."""
    rng = random.Random(zlib.crc32(f"defesa:{place}:{level}".encode()))
    home = pet.PLACES.get(place, {}).get("element")
    region = REGIONS.get(place)
    shown, level = level, level + (region["start"] if region else 0)  # na fronteira, o nível 1 já é o de tantos acima
    kinds = [k for k, m in MONSTERS.items() if level >= m["from"] and not m.get("region")]
    if region:  # as levas de lá: os dois de lá, dobrados, e os três mais novos do vale
        kinds = [k for k, m in MONSTERS.items() if m.get("region") == place] * 2 + kinds[-3:]
    mods = [k for k, m in MODS.items() if level >= m["from"]]
    waves = 3 + (level >= 60) + (level >= 180)
    per = 4 + min(9, level // 12)  # mais monstrinhos por leva, e mais juntos, conforme o nível sobe
    gap = max(.7, 1.6 - level / 250)
    base = hp_at(level + grade_hp(shown))
    out, t = [], 0.0
    weights = WAVES.get(place)
    guard = next((n for lv, n in PROTECTED if shown >= lv), 0) if place not in FORTS else 0
    for _ in range(waves):
        if weights:  # a mistura de cada lugar puxa para os tipos de lá
            pool, mix = list(kinds), []
            while pool and len(mix) < min(len(kinds), 1 + (level >= 12)):
                pick = rng.choices(pool, [weights.get(k, 1) for k in pool])[0]
                mix.append(pick)
                pool.remove(pick)
        else:
            mix = rng.sample(kinds, min(len(kinds), 1 + (level >= 12)))
        mod = rng.choice(mods) if mods and rng.random() < min(.7, .2 + level / 500) else None
        for i in range(per):
            one = _monster(mix[i % len(mix)], MONSTERS[mix[i % len(mix)]], base, t, home if home and rng.random() < .7 else rng.choice(pet.WHEEL), mod)
            if guard and i % guard == guard - 1:  # o protegido: não sente o próprio elemento (não gasta sorteio: os níveis abaixo ficam iguais)
                one["immune"] = one["element"]
            out.append(one | {"species": species(place, one["kind"])})
            t += gap
        t += 3.0
    if shown % 10 == 0:  # o chefão do lugar
        spec = BOSSES.get(place, BOSSES["praca"])
        boss = _monster(spec["key"], spec | {"lives": BOSS_LIVES}, base * (1 + level / 200), t, spec["element"] or rng.choice(pet.WHEEL), None)
        boss.update(boss=True, skill=spec["skill"], every=spec.get("every", 0.0), fireproof=bool(spec.get("fireproof")),
                    swim=bool(spec.get("swim")), minion=base * MONSTERS["gosma"]["hp"])
        out.append(boss)
    challenge = special(shown)
    for key in (challenge or {}).get("keys", []):  # no grau, mais de um, na ordem da sequência
        if key == "horda":
            crowd = []
            for i, m in enumerate(out):
                if m.get("boss"):
                    crowd.append(m)
                    continue
                m["hp"] *= .65
                crowd.append(m)
                if i % 2 == 0:
                    crowd.append(dict(m, t=round(m["t"] + .2, 2)))
            out = sorted(crowd, key=lambda m: m["t"])
        elif key == "rapidos":
            for m in out:
                if not m.get("boss") and not m["fly"]:
                    m["speed"] *= 1.5 if place in FORTS else 1.8
                    m["rush"] = True
                    m["lives"] *= 2
        elif key == "regeneracao":
            for m in out:
                if m.get("boss"):
                    m["t"] = min(m["t"], 18.0)
                    m["regen"] += .035
                    m["hp"] *= 2 if place in SURVIVAL else 1.35
                    m["regen_break"] = True
                    m["lives"] = 12
                    m["core_bite"] = 3
                    if place in SURVIVAL:
                        m["bite_k"] = 1.5
            out.sort(key=lambda m: m["t"])
        elif key == "longa":
            for m in out:
                if not m.get("boss"):
                    m["t"] = round(min(70.0, m["t"] * 1.15), 2)
            # Há pressão por mais tempo; na sobrevivência, a cura e a guarda também seguram as mordidas.
            extra = [dict(m, t=round(min(70.0, m["t"] + 6.0), 2)) for i, m in enumerate(out)
                     if not m.get("boss") and i % (2 if place in SURVIVAL else 4) == 0]
            out = sorted(out + extra, key=lambda m: m["t"])
        elif key == "escudos":
            for m in out:
                if not m.get("boss"):
                    m["shield"] = 2
    return out


def species(place: str, kind: str) -> str:
    """A espécie do monstrinho no lugar ("vulcao.gosma"), ou o tipo dele onde não há espécie própria."""
    return f"{place}.{kind}" if kind in SPECIES.get(place, {}) else kind


def species_label(key: str) -> str:
    place, _, kind = key.partition(".")
    return SPECIES.get(place, {}).get(kind) or MONSTERS.get(key, {}).get("label") or key


def _monster(kind: str, spec: dict, base: float, t: float, element: str, mod: str | None) -> dict:
    m = MODS.get(mod, {})
    return {"t": round(t, 2), "kind": kind, "element": element, "mod": mod, "hp": base * spec["hp"] * m.get("hp", 1.0),
            "speed": spec["speed"] * m.get("speed", 1.0), "armor": min(.7, spec.get("armor", 0.0) + m.get("armor", 0.0)),
            "dodge": min(.5, spec.get("dodge", 0.0) + m.get("dodge", 0.0)), "regen": spec.get("regen", 0.0),
            "fly": bool(spec.get("fly") or m.get("fly")), "split": spec.get("split", 0), "lives": spec.get("lives", 1),
            "heals": spec.get("heals", 0.0), "guards": spec.get("guards", 0.0)}


# --- o time ---------------------------------------------------------------------------------------

def kit(row: sqlite3.Row, state: dict, item, now: float, place: str, ctx: str | None = None, caps: bool = True) -> dict:
    """O que vale num lugar, igual na defesa e na arena: as forças com o equipamento, o poder dele, os traços, a condição
    (doente, faminto, triste), o elemento e o tempo do lugar, se está acordado e o que os talentos, as escolhas únicas e
    os efeitos únicos do equipamento mudam (`petpower.mods`). Quem usa decide o que cada força vira."""
    stats = pettalents.stats(state)
    tree = state.get("talent_tree")
    if item:
        for stat, n in petgear.bonus(item, stats).items():
            stats[stat] += n
    k = petlegacy.boost(state)  # a linhagem da conta e o "+" da fusão
    if k != 1:
        stats = {s: round(v * k) for s, v in stats.items()}
    sick = state["health"] < 30
    el = pet.lead(row, state)[0]  # quem lidera o par (com o Elixir do avesso, a afinidade)
    home = 1.1 if el == pet.PLACES.get(place, {}).get("element") else 1.0
    like = pet.weather_like(el, pet.weather(place, now))  # o tempo do lugar: gostando, bate mais forte
    home *= 1.15 if like > 0 else .9 if like < 0 else 1.0
    talents = sorted((state.get("talents") or []) + pettalents.active_paths(state))  # os talentos e as escolhas únicas
    return {"stats": stats, "power": petgear.power(item, el) if item else 1.0,
            "traits": pet.personality(row["seed"], state), "will": pet.will(state),
            "cond": pet.health_band(state)[2] * (.5 if sick else 1.0) * (.6 if state["food"] <= 0 else 1.0) * (.8 if state["joy"] < 20 else 1.0),
            "home": home,
            "awake": not pet.asleep(state, now) and not state.get("trip"),  # dormindo ou longe, na expedição, ele não defende
            "talents": talents + [f"item:{k}" for k in petgear.effects(item)]
            + [f"reliquia:{r['effect']}:{petgear.refine_of(r)}" for r in petgear.relics(item)]
            + [f"conjunto:{k}:{n}" for k, n in sorted(petgear.sets_worn(item).items()) if n >= 2],
            # os talentos aprendidos e os efeitos do equipamento: o único muda com o contexto (a defesa, os chefões, a arena) e o elemento
            "m": pettalents.learned_mods(state, petgear.effect_mods(item, ctx or ("pvp" if place == "arena" else "pve"), el), caps),
            "tree_sig": json.dumps((tree["version"], tree["gates"], tree["variants"]), sort_keys=True) if tree and talents else "",
            "spice": petpower.SPICE if pettalents.lean(state) == "arcano" else 0.0,
            "bonds": {int(k): pet.bond_level(v.get("combos", 0)) for k, v in (state.get("bonds") or {}).items() if pet.bond_level(v.get("combos", 0))}}


def fighter(row: sqlite3.Row, state: dict, item, now: float, owner: bool, place: str, ctx: str | None = None) -> dict:
    """O bichinho como torre: o que cada força vira na defesa. Responde o motor da entrada (`petfighter.route`: o de hoje,
    `_fighter`, ou o lutador único), com o outro conferindo ao lado."""
    from . import petfighter  # o petfighter importa este módulo
    return petfighter.route("defesa", _fighter, petfighter.defense, (owner, place, ctx), row, state, item, now, owner, place, ctx)


def _fighter(row: sqlite3.Row, state: dict, item, now: float, owner: bool, place: str, ctx: str | None = None) -> dict:
    """O motor de hoje da defesa: o que cada força vira na torre. O equipamento soma nas forças e multiplica o golpe."""
    if ctx == "evento":
        stats = state["stats"]
        total = sum(stats.values()) or 1
        state = state | {"stats": {k: round(EVENT_STATS * v / total) for k, v in stats.items()}}
        item = [dict(i, level=EVENT_LEVEL) for i in (item or ())]
        ctx = "pvm"
    k = kit(row, state, item, now, place, ctx)
    stats, power, traits, will, cond, home, awake, m = (k[x] for x in ("stats", "power", "traits", "will", "cond", "home", "awake", "m"))
    mind = pet.mind(row, state, now) if awake else {"mods": {}, "label": None}  # o humor da rede vira jeito de defender
    mood = mind["mods"]
    md = lambda k: mood.get(k, 0.0)  # noqa: E731
    first, second = pet.lead(row, state)
    # a garra do poder sai dos talentos e da trilha (`petpower.garra`, desde 30/11/2026): a inteligência deixa o poder mais forte
    every, over = petpower.garra(pettalents.lean(state) == "arcano", m["every"], round(md("power")))
    # o ritmo pelo foco e pelas faixas, como na arena (`petpower.focus_k` e `cadence`, 10/12/2026)
    pace, push = petpower.cadence(.8 * (1 + stats["velocidade"] / 300) * petpower.focus_k(stats) * (1 - .1 * traits["dorminhoco"] * will) * m["rate"] * (1 + md("rate")))
    # a garra no ritmo do centro, como na arena (`petpower.GARRA_CENTRO`)
    c = petpower.centered(stats)
    center, _ = petpower.cadence(.8 * (1 + c["velocidade"] / 300) * petpower.focus_k(c) * (1 - .1 * traits["dorminhoco"] * will) * m["rate"] * (1 + md("rate")))
    gain, floor = petpower.garra_gain(pace, center, every)
    return {"pet": row["id"], "user": row["user_id"], "name": row["name"], "element": first, "element2": second,
            "awake": awake, "owner": owner, "power": round(power, 3), "cond": cond,
            "hunt_pace": pet.rhythm(row, state, traits)["pace"] if place in SURVIVAL and ctx is None else 1.0,
            "dmg": round((6 + .25 * (stats["forca"] + m["def_dmg"] * stats["defesa"])) * power * cond * home * (1 + .15 * traits["valente"] * will) * (1 + md("dmg")) * m["dmg"] * push, 3) if awake else 0.0,
            # o alcance pelo foco e pelas faixas da tela, como na arena (`petpower.focus`)
            "rate": round(pace, 3), "gain": gain,
            "reach": round(petpower.reach((9 + petpower.focus(stats, "destreza") / 45) * m["reach"] * (1 + md("reach")), "defesa"), 2),
            "crit": round(petpower.crit(stats["destreza"] / 2500 + m["crit"] + md("crit")), 3),  # as faixas do crítico, como na arena
            "every": every, "miss": round(md("miss"), 3),
            "splash": round((4 + .3 * (stats["inteligencia"] + m["vel_spell"] * stats["velocidade"])) * power * cond * home * m["splash"] * over * push * floor, 3) if awake else 0.0,
            "slow": round(petpower.slow(stats["defesa"] / 2000 * m["slow"] + md("slow")), 3), "lives": min(LIVES_MAX - LIVES, int(stats["vida"] // 60) + m["lives"]) if owner else 0,
            "mood": mind["label"], "retarget_tries": RETARGET_TRIES.get(mind.get("top"), 2),
            "spice": k["spice"], "double": m["double"], "fx_k": m["fx"], "chain_add": m["chain"], "basic_chance": m["basic_chance"], "talents": k["talents"],
            "bonds": k["bonds"], "hp": round((SURV_HP0 + SURV_VIDA * stats["vida"]) * power * cond * m["hp"], 3) if awake else 0.0,
            "defense_stat": stats["defesa"], "defense": stats["defesa"] + m["vel_armor"] * stats["velocidade"],
            "bleed": m["bleed"], "radius": m["radius"], "echo": m["echo"], "critdmg": m["critdmg"], "disrupt": m["disrupt"],
            # o tanque (vale onde os monstrinhos batem nele: a sobrevivência)
            "guard": m["guard"], "thorns": m["thorns"], "chill": m["chill"], "hp_k": m["hp"], "regen": m["regen"], "taunt": m["taunt"], "lifesteal": m["lifesteal"],
            "tree_sig": k["tree_sig"], **{key: m[key] for key in petpower.COMBAT_MODS}}


def team(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float, ctx: str | None = None, extra: tuple = (), *, reinforcement: bool = True) -> list[dict]:
    """Quem defende: o bichinho do dono e os bichinhos acordados das contas que ele pode
    ver e que estão no mesmo lugar (primeiro os que ele chamou com o Berrante, depois os de quem ele segue, depois os mais
    fortes). Na caça e no chefão de evento (`ctx` "evento", sem limite desde 02/12/2026) todos entram. `extra` traz os bichinhos da prévia do chamado, como se já estivessem no lugar."""
    place = state["place"]
    out = [fighter(row, state, petgear.worn(con, row["id"]), now, True, place, ctx)]
    user = auth.get_user(con, row["user_id"])
    ids = (feed.visible(con, user) - {row["user_id"]}) if user else set()
    if not ids:
        return out
    close = feed.following(con, row["user_id"])
    rows = con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} AND place = ? AND user_id IN ({','.join('?' * len(ids))})",
                       (place, *ids)).fetchall()
    pool = [(other, pet._open(other, now)) for other in rows] + [(o, s) for o, s in extra if o["user_id"] in ids]
    helpers = []
    for other, theirs in pool:
        if theirs["dead"] or pet.asleep(theirs, now) or theirs.get("trip"):  # quem está na expedição não ajuda
            continue
        called = theirs.get("called") or {}
        mine = called.get("by") == row["user_id"] and (called.get("until") or 0) > now
        if "goal" in called and (not reinforcement or ctx is not None or not mine or called["host"] != row["id"]):
            continue
        helpers.append((not mine, fighter(other, theirs, petgear.worn(con, other["id"]), now, False, place, ctx)))
    helpers.sort(key=lambda h: (h[0], h[1]["user"] not in close, -h[1]["dmg"] * h[1]["rate"], h[1]["pet"]))
    out += [f for _, f in (helpers if (place in SURVIVAL and ctx is None) or ctx == "evento" else helpers[:HELPERS])]
    if ctx is None and has_posts(place):  # a arrumação da conta (`set_post`): só nas levas dos lugares com posto
        found = con.execute("SELECT state FROM pet_defense WHERE user_id = ? AND place = ?", (row["user_id"], place)).fetchone()
        chosen = json.loads(found["state"]).get("posts") or {} if found else {}
        slots = arrange([f["pet"] for f in out[:len(SLOTS)]], chosen)
        if slots != list(range(len(slots))):  # sem mudança, o time fica igual ao de antes (a assinatura e os sorteios também)
            out = [dict(f, post=s) for f, s in zip(out, slots)] + out[len(SLOTS):]
    return out


def survival_start(slot: int) -> tuple[float, float]:
    """Espalha o grupo perto do meio antes de aparecer a primeira leva."""
    if slot < len(SURV_SLOTS):
        return SURV_SLOTS[slot]
    dx, dy = SURV_LANES[(slot - len(SURV_SLOTS)) % len(SURV_LANES)]
    return dx * SURV_STOP, dy * SURV_STOP


def _hunt_step(fighter: dict) -> tuple[float, float, float, float]:
    """O passo, a distância de combate e o ângulo de aproximação de cada caçador."""
    pet_id = fighter["pet"]
    # O mesmo bichinho conserva o desvio quando muda de posto. Quem provoca chega mais direto para segurar a leva.
    angle = (pet_id * .61803398875 % 1 - .5) * math.pi / 4
    reach = min(SURV_STOP - .2, fighter["reach"] * .8)
    pace = max(.98, min(1.1, 1 + .5 * (fighter.get("hunt_pace", 1.0) - 1)))
    if fighter.get("taunt"):
        angle *= .5
        reach *= .65
        pace = max(1.08, pace)
    return HUNT_SPEED * DT * pace, reach, math.cos(angle), math.sin(angle)


def half(charge: int, every: int, caller: int) -> bool:
    """O amigo pronto para o combo de quem solta o poder a cada `caller` golpes: com o poder pela metade. Quem solta o
    poder a cada golpe (`every` 1, o arcano com a garra no fim) está sempre pronto, menos para outro igual a ele: dois
    assim chamariam um ao outro a cada golpe (o par de arcanos tirava 3,3 vezes o dano no chefão de evento, medido em
    04/12/2026). Antes, a conta `charge % 1` dava sempre 0, e ele nunca entrava no combo de ninguém."""
    if every <= 1:
        return caller > 1
    return charge % every >= max(1, every // 2)


HIT_NAME = {0: "golpe", 1: "critico", 2: "poder", 5: "combo", 6: "salto", 9: "espinhos"}  # o canal de cada acerto (o placar)


def signature(fighters: list[dict]) -> str:
    """O time em poucas letras: o mesmo time no mesmo nível dá o mesmo resultado."""
    return "chefoes;" + ";".join(f"{f['pet']}:{f['dmg']}:{f['rate']}:{f['reach']}:{f['crit']}:{f['every']}:{f['splash']}:{f['slow']}:{f.get('miss', 0)}:"
                                  f"{f['element']}:{f['element2']}:{','.join(f.get('talents', []))}:"
                                  f"{','.join(f'{k}-{v}' for k, v in sorted(f.get('bonds', {}).items()))}"
                                  + (f":{f['tree_sig']}" if f.get("tree_sig") else "") + (f"@{f['post']}" if "post" in f else "") for f in fighters)


def room_signature(place: str, fighters: list[dict]) -> str:
    """A sala em poucas letras: o mesmo time, no mesmo nível, dá a mesma rodada (na sobrevivência, com o passo de cada um na
    caça). É o sorteio da rodada das levas e a chave do muro guardado de cada conta."""
    sig = signature(fighters)
    if place in SURVIVAL:
        sig = "caca2:" + sig + ":" + ",".join(str(f["hunt_pace"]) for f in fighters)
    return sig


def _edge(f: dict, m: dict) -> float:
    k = {1: 1.3, -1: .75, 0: 1.0}[pet.edge(f["element"], m["element"])]
    if f["element2"] and pet.edge(f["element2"], m["element"]) > 0:
        k += .1
    return k


# --- a rodada -------------------------------------------------------------------------------------

def hunt_limit(defense: float, wave_size: int) -> int:
    """Quantos monstrinhos podem sobrar na caça. A Defesa rende por faixas, como o crítico."""
    extra = int(petpower.band(defense, HUNT_DEFENSE_BANDS, unit=1))
    return min(wave_size // 2, HUNT_LIMIT + extra)


def simulate(place: str, level: int, fighters: list[dict], record: bool = False, event: dict | None = None, siege: bool = False,
             lair: dict | None = None, seed: str | None = None, inputs: tuple | list = (), shared: bool = False) -> dict:
    """Uma rodada: os monstrinhos andam, cada posto bate no mais adiantado que está no alcance dele, e quem chega na casa
    tira vidas. De tantos em tantos golpes sai o poder do elemento (`petpower`), e quem do time está com o poder pela
    metade e alcança o mesmo ponto às vezes solta junto (`petpower.COMBO_CHANCE`): o combo. O chefão do lugar ataca os postos (`BOSSES`, `skill`), e o chefão
    de evento, quando está no lugar (`event`: a habilidade e a fase), ataca de longe. Com `record`, guarda o caminho de
    cada monstrinho, cada golpe, cada poder, cada combo, os efeitos em cada um e os ataques nos postos, para a página
    reprisar. Com `siege` (o chefão de evento no lugar), não vem leva: o time bate nele a rodada inteira, de longe, e
    `solo_dmg` diz o que os golpes e os poderes tiraram (o combo vai em `combo_dmg`)."""
    # `lair` (petlair): o covil do chefão, com o grau. Os bichinhos no meio, como na sobrevivência; o chefão (e quem ele
    # chama) em `lair["queue"]`; passa quem derruba o chefão antes de `lair["time"]` com alguém de pé. As mecânicas da
    # semana: `mirror` (o crítico volta em quem bateu), `immune` (o elemento quase não machuca), `fury_at` (dali em diante
    # morde o dobro, duas vezes mais depressa)
    # A luta ao vivo (`petlive`, 05/12/2026): com `shared`, a sala é de todos (nenhum posto é "o dono"): cada um tem a parte
    # dele (`by_post`), e o laço do combo é o maior entre quem soltou junto. `seed` fixa o sorteio da rodada (sem ele, o time),
    # e `inputs` traz quem entra (`(t, "entra", i)`, o posto que começou dormindo) e quem sai (`(t, "sai", i)`) no segundo
    # dele: até lá, a luta sai igual à de sem ele
    if shared:
        fighters = [dict(f) for f in fighters]  # a entrada e a saída mexem no acordado: a sala de quem chamou fica como estava
    queue = list(lair["queue"]) if lair else [] if siege else roster(place, level)
    if place in FORTS and not lair:  # cada monstrinho do Forte passa por menos postos (só os do caminho dele): vem com menos vida
        queue = [dict(m, hp=m["hp"] * FORT_HP) for m in queue]
    surv = place in SURVIVAL or lair is not None
    if surv and not lair:
        queue = [dict(m, hp=m["hp"] * SURV_HP) for m in queue]
    roster_gosma = _monster("gosma", MONSTERS["gosma"], hp_at(level + grade_hp(level)), 0.0, pet.PLACES.get(place, {}).get("element") or "rocha", None)
    sig = seed or signature(fighters)
    rng = random.Random(zlib.crc32(f"{place}:{level}:{sig}".encode()))
    cut_rng = random.Random(zlib.crc32(f"corte:{place}:{level}:{sig}".encode()))  # à parte, para não mexer nos outros sorteios
    combo_rng = random.Random(zlib.crc32(f"combo:{place}:{level}:{sig}".encode()))  # o sorteio do combo, também à parte
    fort = place in FORTS and not lair
    ring = fort or surv  # os dois em que os monstrinhos vêm de vários lados para o meio
    lanes, stop = (SURV_LANES, SURV_STOP) if surv else (LANES, CORE_R)
    hunt = place in SURVIVAL and lair is None and not siege
    # no chefão de evento todos lutam (02/12/2026, o dono: "não tem limite de bicho que podem bater"): o chefão todos
    # alcançam, e o posto só diz onde ele fica na cena (`siege_post`)
    # o posto de cada um: o da arrumação da conta (`f["post"]`, só nas levas dos lugares com posto) ou o da ordem do time
    fixed = [f.get("post", i) if not (surv or siege) else i for i, f in enumerate(fighters if hunt or siege else fighters[:len(SLOTS)])]
    posts = [(SLOTS[k % len(SLOTS)], f) for k, f in zip(fixed, fighters)]
    spots = [survival_start(i) if surv else FORT_SLOTS[k % len(FORT_SLOTS)] if fort else (SLOTS[k % len(SLOTS)], 0.0) for i, k in enumerate(fixed)]
    paths = [[[0.0, *spot]] for spot in spots] if hunt and record else []
    hunt_steps = [_hunt_step(f) for _, f in posts] if hunt else []
    pst = [Counter() for _ in posts]  # o placar de cada posto (petmetrics): o dano por canal, o segurado, o recebido, a cura, as abatidas
    quarry_ids = [None] * len(posts)
    php = [f.get("hp", 0.0) if surv or (event or {}).get("arcane") else 0.0 for _, f in posts]  # a vida de cada um (na sobrevivência e contra a Rainha)
    support = petsupport.Support([f for _, f in posts])
    medics = {i for i, (_, f) in enumerate(posts) if f.get("aid_heal")}
    casters = {i for i, (_, f) in enumerate(posts) if f.get("aid_shield") or f.get("aid_call")}
    protected_party = any(f.get("aid_shield") or f.get("aid_cover") or f.get("aid_reserve") for _, f in posts)
    has_dome = any(f.get("aid_dome") for _, f in posts)
    php = [support.reserve(i, h) for i, h in enumerate(php)]
    php_max = list(php)
    capacity = [f["every"] for _, f in posts]
    return_at = [0.0] * len(posts)
    rescues = [None] * len(posts)
    fronts = [None] * len(posts)
    pdown: list[float | None] = [None] * len(posts)  # quando caiu (na sobrevivência)
    talent_memory: list[dict] = [{} for _ in posts]  # as sequências e os revides duram uma rodada
    can_retarget = level >= PROTECTED[-1][0] and not (event or lair or siege)
    retarget_tries = [f.get("retarget_tries", 0) if can_retarget else 0 for _, f in posts]
    blocked_targets: list[tuple[int | None, int]] = [(None, 0)] * len(posts)
    arc = bool(siege and (event or {}).get("arcane"))  # o chefão que tira vida: quem cai volta (`QUEEN_DOWN`)
    out_log: list[list] = []  # [caiu, posto, voltou]: as quedas e as voltas, para a página e as réguas
    bites: list[list] = []  # as mordidas: [t, monstrinho, posto, dano]
    gored = [0.0] * len(posts)  # a regeneração de cada um, para a reprise

    def pos(m: dict) -> tuple[float, float]:
        """O monstrinho no plano: no caminho comum, a distância andada; no Forte e na sobrevivência, a distância até o meio,
        no caminho dele."""
        if not ring:
            return m["x"], 0.0
        r, (dx, dy) = max(stop, PATH - m["x"]), lanes[m.get("lane", 0)]
        return dx * r, dy * r

    def mdist(a: dict, b: dict) -> float:
        if not ring:
            return abs(a["x"] - b["x"])
        (ax, ay), (bx, by) = pos(a), pos(b)
        return ((ax - bx) ** 2 + (ay - by) ** 2) ** .5

    def pdist(i: int, m: dict) -> float:
        if not ring:
            return abs(spots[i][0] - m["x"])
        (mx, my), (px, py) = pos(m), spots[i]
        return ((mx - px) ** 2 + (my - py) ** 2) ** .5

    zones = [(i, f["reach"], f["slow"]) for i, (p, f) in enumerate(posts) if f["awake"]]  # (na sobrevivência, quem cai deixa de deixar lento)
    lives = lives_max = LIVES + (fighters[0]["lives"] if fighters else 0)
    cool, hits = [0.0] * len(posts), [0] * len(posts)
    charge_tracks = [[[0.0, 0.0]] if f["awake"] and f["dmg"] > 0 else [] for _, f in posts] if record else []
    active: list[dict] = []
    tracks: list[dict] = []
    shots: list[list] = []
    powers: list[list] = []
    combos: list[list] = []
    made: Counter = Counter()
    mates: Counter = Counter()
    burst = [0.0]  # a soma dos estouros dos combos (o que o chefão de evento sente)
    solo = [0.0]  # o que os golpes e os poderes tiraram do chefão de evento (sente só `SOLO_K` disso)
    burst_by: Counter = Counter()  # o estouro de cada par de elementos (o chefão de evento tem fraqueza)
    # a parte do dono (o posto 0) no chefão de evento: o que saiu dos golpes e dos poderes dele e a fatia dele em cada combo,
    # pelo estouro (`splash`) de quem soltou (sugestão #13 da caixa: cada conta grava o que o bichinho dela tirou)
    solo_own, burst_own, burst_own_by, combos_own = [0.0], [0.0], Counter(), [0]
    by_post = [{"solo": 0.0, "combo": 0.0, "by": Counter(), "combos": 0, "mates": Counter(), "kinds": Counter()} for _ in fighters] if shared else []
    events_in = sorted((tuple(e) for e in inputs), key=lambda e: e[0])
    impacts = []
    impacts_all = []  # na sala de todos: (t, o par ou None, o dano, o posto)
    post_moves: list[list] = []  # na luta ao vivo: [t, posto, "entra" ou "sai"], para a página
    first: dict[str, list[int]] = {}
    stun, blind = [0.0] * len(posts), [0.0] * len(posts)  # até quando cada posto fica sem bater e quando erra metade
    boss_log: list[list] = []
    post_fx: list[list] = []
    core_log: list[list] = []  # no Forte, cada mordida no cristal: [t, quem, vidas]
    ev_k = .5 if (event or {}).get("fury") else 1.0  # o Furioso (a mecânica da semana): na segunda metade da estada, ataca duas vezes mais depressa
    ev_every = (QUEEN_EVERY if (event or {}).get("arcane") and not event.get("shape") else EVENT_EVERY.get((event or {}).get("phase", 1), 12.0)) * ev_k  # a Rainha ataca no ritmo dela
    ev_cd = ev_every * (event or {}).get("lag", 1.0) if event else 0.0  # `lag`: na Reunião, cada irmão na hora dele em todas as simulações
    # a Reunião dos Filhos (02/12/2026): os outros irmãos vivos que batem neste grupo (`extra`, de `petreunion.group_event`),
    # cada um no ritmo dele, com o golpe e a parte do momento que ataca; e o combo dos chefões (`boss_combo`), que estoura
    # em todos de tantos em tantos segundos quando dois irmãos vizinhos estão de pé
    extras = [dict(x) for x in (event or {}).get("extra", ())] if siege else []
    for n_x, x in enumerate(extras):
        x["every"] = EVENT_EVERY.get(x.get("phase", 1), 12.0) * (.5 if x.get("fury") else 1.0)
        x["cd"] = x["every"] * x.get("lag", (n_x + 1) / (len(extras) + 1))  # cada um na sua hora: não soltam todos juntos
        x["mo"] = MOMENTS.get(x["key"], {}).get("strike") and MOMENTS[x["key"]]
        x["mo_next"], x["mo_at"], x["mo_cd"] = MOMENT_FIRST + x.get("mo_shift", 0.0), None, 0.0
    bc = (event or {}).get("boss_combo") if siege else None
    bc_next, bc_i = [bc["first"] if bc else 0.0], [0]
    boss_combos: list[list] = []  # [t, irmão, irmão, par, quem levou]
    moments_x: list[list] = []  # os momentos dos outros irmãos: [início, fim, irmão, chefão]
    nxt, t, kills, leaks, uid, fired = 0, 0.0, 0, 0, 0, 0
    tallies: list[petmetrics.BossTally] = []  # a conta de cada chefão da rodada (o do lugar, o de evento)

    breath = ENTRY_K * ENTRY_SECS * sum(f["dmg"] * f["rate"] for _, f in posts if f["awake"] and f["dmg"] > 0)
    enter = 0.0 if surv or siege or place == "praca" else ENTER["forte" if fort else "caminho"]

    def gasp(m: dict, at: float) -> None:
        """O monstrinho da leva entra na cena: toma o fôlego."""
        if breath > 0 and m.get("fresh") and not m.get("boss") and not m.get("event"):
            m["over"], m["over_at"] = breath, at
            if record:
                m["breath"] = {"at": round(at, 1), "secs": ENTRY_SECS, "total": breath, "hits": []}

    def over_left(m: dict) -> float:
        """O fôlego que sobra agora (some em linha reta até `ENTRY_SECS`)."""
        return m["over"] * max(0.0, 1 - (t - m["over_at"]) / ENTRY_SECS) if m.get("over") else 0.0

    def absorb(m: dict, dmg: float) -> float:
        """O fôlego segura o que puder do dano; devolve o que passa para a vida."""
        left = over_left(m)
        if left <= 0 or dmg <= 0:
            return dmg
        take = min(left, dmg)
        m["over"] *= (left - take) / left
        if "breath" in m:  # a página desenha a barra do fôlego: o que sobra em `total` depois de cada acerto
            m["breath"]["hits"].append([round(t, 1), m["over"]])
        return dmg - take

    def spawn(m: dict, x: float, at: float, lane: int | None = None) -> None:
        nonlocal uid
        uid += 1
        one = dict(m, lane=lane if lane is not None else m.get("lane", (uid * 3) % len(LANES) if fort else rng.randrange(len(SURV_LANES))) if ring else 0, id=uid, x=x, max=m["hp"], f=None, keys=[[round(at, 1), round(x, 1)]], t0=round(at, 1), st={}, fx=[], burned=0.0, healed=0.0)
        if one.get("shield"):
            one["shield_hits"] = []
            one["shield_initial"] = one["shield"]
        else:
            one["shield_initial"] = 0
        one["seen"] = one["x"] >= enter  # já na cena (fora dela, nada pega)
        if one["seen"]:
            gasp(one, at)
        if m.get("boss") or m.get("event"):  # o chefão: a conta para calibrar (petmetrics), sempre, mesmo sem a reprise
            one["bs"] = petmetrics.BossTally(m.get("key") or m["kind"], m["element"], m["hp"], at)
            tallies.append(one["bs"])
        active.append(one)
        if record:
            tracks.append(one)

    mo = MOMENTS.get((event or {}).get("key")) if siege else None  # o momento do chefão (só no de evento e no chamado)
    mo_at = [None]  # quando o momento de agora começou (None: fora dele)
    mo_next, mo_win, mo_count, mo_strike = [MOMENT_FIRST + (event or {}).get("mo_shift", 0.0)], [0.0], [0], [0.0]
    slowp = [0.0] * len(posts)  # até quando cada posto bate mais devagar (a nevasca, a onda do Kraken)
    slowk = [1.0] * len(posts)  # e quantas vezes mais devagar (cada um com o seu: na Reunião, a nevasca de um irmão de fora)
    blindk = [.5] * len(posts)  # o quanto erra quem está de tinta (metade; a tinta do Kraken, mais)
    slowg = [False] * len(posts)  # o lento só no golpe: o poder carrega no ritmo de sempre (a onda do Kraken, o anti-golpe)
    away = [0.0] * len(posts)  # até quando está fora do posto (o empurrão da onda do Kraken): voltando, não bate nem carrega o poder
    brood: list[dict] = []  # as gosmas da ninhada
    moments: list[list] = []  # [início, fim, como acabou ("tempo", "resposta"), fim da janela]
    if siege:  # o chefão de evento, parado no meio do lugar, que todos alcançam e que não cai numa rodada
        spawn({"t": 0.0, "kind": "evento", "element": (event or {}).get("element") or "rocha", "mod": None, "hp": SIEGE_HP, "speed": 0.0,
               "armor": 0.0, "dodge": 0.0, "regen": 0.0, "fly": False, "split": 0, "lives": 0, "heals": 0.0, "guards": 0.0,
               "event": True, "key": (event or {}).get("key")}, PATH / 2, 0.0)
    ev_m = active[0] if siege else None  # o chefão de evento (a conta dele: o que o time sentiu e o que ele fez)
    ev_bs = ev_m["bs"] if ev_m else petmetrics.BossTally("", None, 0.0, 0.0)

    def slow_at(m: dict) -> float:
        slow = max((s for i, r, s in zones if pdown[i] is None and pdist(i, m) <= r), default=0.0)
        return min(.75, slow * 1.5) if m.get("rush") else slow

    def standing() -> list[int]:
        return [i for i, (p, f) in enumerate(posts) if f["awake"] and pdown[i] is None]

    # As salas que já abriram guardaram só a armadura. As novas trazem o atributo equipado separado.
    defenses = [f.get("defense_stat", f.get("defense", 0.0)) for _, f in posts] if hunt else []
    limits: list[list] = []

    def hunt_status(at: float, live: list[int]) -> int:
        limit = hunt_limit(max((defenses[i] for i in live), default=0.0), len(queue))
        if record and (not limits or limits[-1][1:] != [len(live), limit]):
            limits.append([round(at, 1), len(live), limit])
        return limit

    last_live = standing() if hunt and record else []
    if hunt and record:
        hunt_status(0.0, last_live)

    def partners(i: int, rescue: bool = False, incoming: bool = False) -> list[int]:
        return [j for j in standing() if j != i
                and ((support.reach(i) < math.dist(spots[i], spots[j]) <= support.rescue_reach(i)) if rescue
                     else math.dist(spots[i], spots[j]) <= support.reach(j if incoming else i))]

    def advance(j: int, fraction: float) -> None:
        return_at[j] -= fraction * (return_at[j] - t)

    def relay(i: int, j: int) -> None:
        delay = min(1 / posts[i][1]["rate"], max(0.0, cool[j]))
        cool[j] -= delay
        cool[i] += delay

    def protected(i: int, dmg: float, element: str | tuple | None = None) -> float:
        if not protected_party:
            return dmg
        nearby = partners(i, incoming=True)
        before = list(php)
        dmg = support.incoming(i, t, dmg, element, nearby, php, members=standing())
        for j in [i, *nearby]:
            paid = before[j] - php[j]
            if paid and record:
                bites.append([round(t, 1), -1, j, round(paid, 1)])
            if paid > 0:
                pst[j]["recebido"] += paid
            if j != i and php[j] <= 0 and before[j] > 0:
                if support.active:
                    support.reset_life(j)
                pdown[j], return_at[j] = round(t, 1), t + QUEEN_DOWN
        return dmg

    def aid_cast(i: int) -> bool:
        down = sorted((j for j, d in enumerate(pdown) if arc and d is not None and return_at[j] > t
                       and posts[j][1]["awake"]), key=lambda j: -return_at[j])
        f = posts[i][1]
        return support.cast(i, t, partners(i), f["splash"], f["element"], down, advance)

    def bite(m: dict, live: list[int] | None = None) -> None:
        """A mordida na sobrevivência: no que provoca, se alguém provoca; senão no mais perto. A guarda e a defesa seguram,
        os espinhos devolvem e o gelo deixa o monstrinho lento (e a próxima mordida demora mais)."""
        live = standing() if live is None else live
        if not live:
            return
        taunt = [i for i in live if posts[i][1].get("taunt")]
        i = min(taunt or live, key=lambda j: (pdist(j, m), j))
        if support.active:
            guards = [j for j in live if fronts[j] and fronts[j][0] == i and fronts[j][1] > t]
            if guards:
                i = min(guards, key=lambda j: pdist(j, m))
        f = posts[i][1]
        bulk = m["minion"] * BOSS_BITE * m.get("bite_k", 1.0) if m.get("boss") else m["max"]  # o chefão morde pela força do nível (a vida dele é enorme), muito mais
        if m.get("rush"):
            bulk *= 1.25
        if lair and m.get("boss") and t >= lair.get("fury_at", 1e9):  # o Furioso: dali em diante, o dobro
            bulk *= 2
        dmg = bulk * ATK_K * (1 - f.get("guard", 0.0) + .5 * f.get("spell_guard", 0.0)) * 100 / (100 + .5 * f.get("defense", 0.0))
        dmg = protected(i, dmg)
        php[i] -= dmg
        pst[i]["recebido"] += dmg
        if php[i] > 0:
            pettalents.ready_riposte(talent_memory[i], f, dmg, php_max[i])
        if "bs" in m:
            m["bs"].dealt[i] += dmg
        if record:
            bites.append([round(t, 1), m["id"], i, round(dmg, 1)])
        if f.get("thorns"):
            hurt(m, dmg * f["thorns"], i, 9)
        if f.get("chill") and not m["fly"]:
            mark(m, "slow", t + 2.0, f["chill"])
        if php[i] <= 0:
            if support.active:
                support.reset_life(i)
            pdown[i], return_at[i] = round(t, 1), t + QUEEN_DOWN

    def mend(m: dict, amount: float) -> None:
        """A vida que volta (a ferida que fecha, a curandeira, a sombra comendo, o ent no evento): conta para a reprise."""
        before = m["hp"]
        m["hp"] = min(m["max"], m["hp"] + amount)
        m["healed"] += m["hp"] - before
        if "bs" in m:
            m["bs"].healed += m["hp"] - before

    def hold(i: int, kind: str, secs: float, by: dict | None = None, miss: float = .5) -> None:
        """Um posto atordoado (`stun`, sem bater) ou cego de tinta (`blind`, erra `miss` dos golpes) até t + secs. `by` é o
        chefão que fez (a conta dele)."""
        table = stun if kind == "stun" else blind
        if kind == "blind":
            blindk[i] = max(blindk[i] if t < blind[i] else 0.0, miss)
        if kind == "stun" and php[i] > 0:
            pettalents.control_recovery(talent_memory[i], True, php[i], posts[i][1].get("recover_control", 0.0))
        if by is not None and "bs" in by:
            by["bs"].held(kind, i, max(0.0, t + secs - max(table[i], t)))  # só o tempo novo (o que já valia não conta duas vezes)
        table[i] = max(table[i], t + secs)
        if record:
            post_fx.append([round(t, 1), round(t + secs, 1), kind, i])

    def drag(i: int, secs: float, k: float, by: petmetrics.BossTally, golpe: bool = False) -> None:
        """Um posto batendo `k` vezes mais devagar até t + secs (a nevasca, a onda do Kraken). `golpe`: só o golpe fica
        lento, e o poder carrega no ritmo de sempre (cada golpe conta `k` para ele)."""
        by.held("slow", i, max(0.0, t + secs - max(slowp[i], t)))
        slowg[i] = golpe and (slowg[i] or t >= slowp[i])  # a nevasca por cima tira o poder do ritmo também
        slowk[i] = max(slowk[i] if t < slowp[i] else 1.0, k)
        slowp[i] = max(slowp[i], t + secs)
        if record:
            post_fx.append([round(t, 1), round(t + secs, 1), "slow", i])

    def near_posts(m: dict | None, reach: float) -> list[int]:
        """Os postos acordados a até `reach` do monstrinho (sem ele, todos: o ataque de longe do chefão de evento)."""
        return [i for i, (p, f) in enumerate(posts) if f["awake"] and pdown[i] is None and (m is None or pdist(i, m) <= reach)]

    def boss_turn(m: dict) -> None:
        """O ataque do chefão do lugar, quando o tempo dele vence."""
        m["cd"] = m.get("cd", m["every"]) - DT
        if m["cd"] > 0 or m["hp"] <= 0:
            return
        m["cd"] = m["every"]
        skill, hit = m["skill"], []
        if skill == "sopro":
            close = sorted(near_posts(m, 22.0), key=lambda i: pdist(i, m))[:1]
            for i in close:
                hold(i, "stun", 2.0, m)
            hit = close
        elif skill == "tinta":
            hit = near_posts(m, 25.0)
            for i in hit:
                hold(i, "blind", 3.0, m)
        elif skill == "pisao":
            hit = near_posts(m, 20.0)
            for i in hit:
                hold(i, "stun", 1.2, m)
        elif skill == "arrancada":
            jump(m, min(PATH - 2, m["x"] + 10.0))
        elif skill == "some":
            m["hide"] = t + 2.0
            m.setdefault("hides", []).append([round(t, 1), round(t + 2.0, 1)])
        else:
            return
        if "bs" in m:
            m["bs"].skill(skill, hit)
        if record and (hit or skill in ("arrancada", "some")):
            boss_log.append([round(t, 1), skill, m["id"], hit, round(m["x"], 1)])

    def beats(e: str | None) -> bool:
        return pet.edge(e, (event or {}).get("element")) > 0

    def mo_k(kind: str, els: list) -> float:
        """O quanto do golpe (`hit`), do poder (`power`) ou do combo (`combo`) de quem tem os elementos `els` entra no
        chefão agora: na janela, a mais; no momento, o que a casca deixa (quem vence o elemento dele passa, se o momento
        deixa, e conta para acabar antes)."""
        if mo is None:
            return 1.0
        if mo_at[0] is None:
            return 1 + mo["window"][1] if t < mo_win[0] else 1.0
        if mo.get("pass") == "weak" and any(beats(e) for e in els):
            if mo.get("end", {}).get("pass"):
                mo_count[0] += 1
            return 1.0
        if kind == "combo" and mo.get("end", {}).get("combo"):
            mo_count[0] += 1
        return mo.get("block", {}).get(kind, 1.0)

    def mo_aim(sp: dict) -> list[int]:
        live = [i for i in standing() if posts[i][1]["awake"]]
        if not live:
            return []
        taunt = [i for i in live if posts[i][1].get("taunt")]
        if sp.get("taunt") and taunt:
            return [min(taunt)]
        if sp["target"] == "all":
            return [i for i in live if not (sp.get("spare_weak") and beats(posts[i][1]["element"]))]
        if sp["target"] == "strong":
            main = max(live, key=lambda j: (posts[j][1]["dmg"] * posts[j][1]["rate"], -j))
        else:
            main = live[int(t * 7) % len(live)]
        if sp.get("splash"):  # o ferrão pega quem está perto do mais forte (o vizinho de posto)
            return [j for j in live if abs(j - main) <= 1]
        return [main]

    def mo_hit(sp: dict) -> list[int]:
        hit = mo_aim(sp)
        for i in hit:
            if sp["kind"] == "slow":
                drag(i, sp["secs"], sp.get("k", 2.0), ev_bs)
            else:
                hold(i, sp["kind"], sp["secs"], ev_m)
        return hit

    def mo_end(how: str) -> None:
        if how == "tempo" and mo.get("sting"):
            mo_hit(mo["sting"])
        mo_win[0] = t + mo["window"][0]
        moments.append([round(mo_at[0], 1), round(t, 1), how, round(mo_win[0], 1)])
        ev_bs.skills[f"momento_{how}"] += 1  # como o momento acabou: no tempo (o time não respondeu) ou na resposta
        mo_at[0] = None
        for g in brood:
            g["hp"] = 0.0
        brood.clear()

    def mo_turn() -> None:
        """O momento do chefão: começa de tantos em tantos segundos, ataca enquanto dura e acaba no tempo ou na resposta."""
        if mo_at[0] is None:
            if t < mo_next[0]:
                return
            mo_at[0], mo_count[0], mo_strike[0] = t, 0, 0.0
            mo_next[0] = t + MOMENT_EVERY
            if mo.get("end", {}).get("brood"):
                hp = MOMENT_BROOD_HP * sum(f["dmg"] * f["rate"] for _, f in posts if f["awake"]) or roster_gosma["hp"]
                for k in range(mo["end"]["brood"]):
                    spawn(dict(roster_gosma, hp=hp, armor=0.0, speed=0.0), PATH / 2 - 4 + 3 * k, t)
                    brood.append(active[-1])
        end = mo.get("end", {})
        if end.get("brood") and not any(g["hp"] > 0 for g in brood):
            return mo_end("resposta")
        if (end.get("pass") and mo_count[0] >= end["pass"]) or (end.get("combo") and mo_count[0] >= end["combo"]):
            return mo_end("resposta")
        if t >= mo_at[0] + mo["len"]:
            return mo_end("tempo")
        sp = mo.get("strike")
        if sp:
            mo_strike[0] -= DT
            if mo_strike[0] <= 0:
                mo_strike[0] = sp["each"]
                hit = mo_hit(sp)
                ev_bs.skill("momento", hit)
                if record:
                    boss_log.append([round(t, 1), "momento", 0, hit, -1.0, None, (event or {}).get("bro")])

    def event_turn(ev: dict | None = None) -> None:
        """O chefão de evento ataca o time de longe, do fundo do lugar. `ev`: um irmão de fora da Reunião (sem ele, o do lugar)."""
        bro = ev.get("bro") if ev else (event or {}).get("bro")
        ev = ev or event
        skill, hit = ev["skill"], []
        down = []
        live = standing()
        taunt = [i for i in live if posts[i][1].get("taunt")]
        # o alvo: quem provoca puxa (o tanque); sem ele, o fogo vai no que mais bate e o resto num sorteado
        main = (min(taunt) if taunt else max(live, key=lambda j: (posts[j][1]["dmg"] * posts[j][1]["rate"], -j)) if skill == "sopro"
                else live[int(t * 7) % len(live)]) if live else None
        broke = None
        if ev.get("shape") and live:  # o Golpe firme quebra a concentração (como na arena): o poder dele sai pela metade
            cut = max(live, key=lambda j: (posts[j][1].get("disrupt", 0.0) if t >= stun[j] else 0.0, -j))
            if t >= stun[cut] and cut_rng.random() < posts[cut][1].get("disrupt", 0.0):
                broke = cut
                ev_bs.skills["interrompido"] += 1
                if record:
                    boss_log.append([round(t, 1), "interrompido", 0, [cut], -1.0, None, bro])
        if ev.get("arcane"):  # o poder do elemento dele (a Rainha e, desde 30/11/2026, todos): cheio no alvo, `splash` nos outros
            splash = ev.get("splash", QUEEN_SPLASH)
            if live:
                for i in live:
                    f = posts[i][1]
                    wheel = 1.5 if pet.edge(ev["element"], f["element"]) > 0 else .5 if pet.edge(f["element"], ev["element"]) > 0 else 1.0
                    guard = min(.6, f.get("guard", 0.0) + (f.get("spell_guard", 0.0) if i == main or splash >= 1 else 0.0))
                    dmg = ev["arcane"] * (1.0 if i == main else splash) * (ev.get("bare", 1.0) if i == main and not taunt else 1.0) * (BOSS_BROKEN if broke is not None else 1.0) * wheel * (1 - guard) * 100 / (100 + .5 * f.get("defense", 0.0))
                    dmg = protected(i, dmg, ev["element"])
                    php[i] -= dmg
                    if i == main and php[i] > 0:
                        pettalents.ready_riposte(talent_memory[i], f, dmg, php_max[i])
                    ev_bs.dealt[i] += dmg
                    if record:
                        bites.append([round(t, 1), -1, i, round(dmg, 1)])
                    if php[i] <= 0:
                        if support.active:
                            support.reset_life(i)
                        pdown[i], return_at[i] = round(t, 1), t + QUEEN_DOWN
                        down.append(i)
        wave = BOSS_TUNE.get(ev.get("key"), {})
        if ev.get("arcane") and broke is None and (wave.get("push") or wave.get("drag")):  # a onda do Kraken empurra e prende
            for i in live:
                if pdown[i] is not None:
                    continue
                if wave.get("push"):  # jogado para fora do posto: só bate de novo quando voltar (andando devagar, enroscado)
                    ev_bs.held("push", i, max(0.0, t + wave["push"] - max(away[i], t)))
                    away[i] = max(away[i], t + wave["push"])
                    if record:
                        post_fx.append([round(t, 1), round(t + wave["push"], 1), "push", i])
                if wave.get("drag"):  # e volta enroscado: o golpe sai mais devagar (o poder carrega no ritmo de sempre)
                    drag(i, wave["drag"][0], wave["drag"][1], ev_bs, golpe=True)
        if skill in ("sopro", "arrancada"):
            if main is not None and pdown[main] is None:
                hold(main, "stun", 2.0 if skill == "sopro" else 1.5, ev_m)
                hit = [main]
        elif skill in ("tinta", "some"):
            hit = near_posts(None, PATH)
            ink = BOSS_TUNE.get(ev.get("key"), {}).get("ink")  # a tinta do Kraken: mais forte e mais longa
            for i in hit:
                hold(i, "blind", ink[1] if ink else 3.0 if ev.get("phase", 1) == 3 else 2.5, ev_m, ink[0] if ink else .5)
        elif skill == "pisao":
            hit = near_posts(None, PATH)
            for i in hit:
                hold(i, "stun", 1.0, ev_m)
        elif skill in ("raiz", "divide") and ev is not event:
            pass  # o irmão de fora: a raiz e a gosma são do campo dele
        elif skill == "raiz":
            for m in active:
                if m["hp"] > 0:
                    mend(m, m["max"] * .15)
        elif skill == "divide":
            for k in range(2):
                spawn(dict(roster_gosma, hp=roster_gosma["hp"]), 0.0, t + DT * k)
        hit = sorted(set(hit) | set(down))
        ev_bs.skill(skill, hit)
        if record:
            boss_log.append([round(t, 1), skill, 0, hit, -1.0, main, bro])

    def extra_moment(x: dict) -> None:
        """O momento de um irmão de fora: só a parte que ataca (`strike`), no tempo dele; a resposta é de quem bate nele."""
        mo_x = x["mo"]
        if x["mo_at"] is None:
            if t < x["mo_next"]:
                return
            x["mo_at"], x["mo_cd"], x["mo_next"] = t, 0.0, t + MOMENT_EVERY
        if t >= x["mo_at"] + mo_x["len"]:
            moments_x.append([round(x["mo_at"], 1), round(t, 1), x.get("bro"), x["key"]])
            x["mo_at"] = None
            return
        x["mo_cd"] -= DT
        if x["mo_cd"] > 0:
            return
        sp = mo_x["strike"]
        x["mo_cd"] = sp["each"]
        live = [i for i in standing() if posts[i][1]["awake"]]
        if not live:
            return
        taunt = [i for i in live if posts[i][1].get("taunt")]
        if sp.get("taunt") and taunt:
            hit = [min(taunt)]
        elif sp["target"] == "all":
            hit = [i for i in live if not (sp.get("spare_weak") and pet.edge(posts[i][1]["element"], x.get("element")) > 0)]
        elif sp["target"] == "strong":
            hit = [max(live, key=lambda j: (posts[j][1]["dmg"] * posts[j][1]["rate"], -j))]
        else:
            hit = [live[int(t * 7) % len(live)]]
        for i in hit:
            if sp["kind"] == "slow":
                drag(i, sp["secs"], sp.get("k", 2.0), ev_bs)
            else:
                hold(i, sp["kind"], sp["secs"], ev_m)
        if record:
            boss_log.append([round(t, 1), "momento", 0, hit, -1.0, None, x.get("bro")])

    def boss_combo_turn() -> None:
        """O combo dos chefões: dois irmãos vizinhos soltam juntos o combo dos elementos deles, que estoura em todos (o mesmo
        par e o mesmo nome do combo dos bichinhos, `petpower.combo`). Os pares vivos se revezam."""
        if t < bc_next[0] or not bc["pairs"]:
            return
        bc_next[0] = t + bc["every"]
        pair = bc["pairs"][bc_i[0] % len(bc["pairs"])]
        bc_i[0] += 1
        hit = []
        for i in standing():
            f = posts[i][1]
            wheel = sum(1.5 if pet.edge(e, f["element"]) > 0 else .5 if pet.edge(f["element"], e) > 0 else 1.0 for e in pair["elements"]) / 2
            guard = min(.6, f.get("guard", 0.0) + f.get("spell_guard", 0.0))
            dmg = pair["arcane"] * wheel * (1 - guard) * 100 / (100 + .5 * f.get("defense", 0.0))
            dmg = protected(i, dmg, tuple(pair["elements"]))
            php[i] -= dmg
            ev_bs.dealt[i] += dmg
            hit.append(i)
            if record:
                bites.append([round(t, 1), -1, i, round(dmg, 1)])
            if php[i] <= 0:
                if support.active:
                    support.reset_life(i)
                pdown[i], return_at[i] = round(t, 1), t + QUEEN_DOWN
        ev_bs.skill("combo", hit)
        boss_combos.append([round(t, 1), pair["bros"][0], pair["bros"][1], pair["key"], hit])
        if record:
            boss_log.append([round(t, 1), "combo", 0, hit, -1.0, None, list(pair["bros"]), pair["key"]])

    def on(m: dict, kind: str) -> list | float | None:
        v = m["st"].get(kind)
        return v if v is not None and t < (v if isinstance(v, float) else v[0]) else None

    def mark(m: dict, kind: str, until: float, value: float = 0.0, src: int = 0) -> None:
        """Um efeito num monstrinho: vale o mais longo e o mais forte."""
        old = m["st"].get(kind)
        if kind in ("root", "stun"):
            m["st"][kind] = max(until, old or 0.0)
        elif kind == "bleed":
            if old and old[0] > t and old[1] > value:
                value, src = old[1], old[2]
            m["st"][kind] = [max(until, old[0] if old else 0.0), value, src]
        else:
            m["st"][kind] = [max(until, old[0] if old else 0.0), max(value, old[1] if old else 0.0), src]
        if record:
            m["fx"].append([round(t, 1), round(until, 1), kind])

    def shielded(m: dict, i: int) -> bool:
        """O protegido não sente quem tem o elemento dele (o combo passa: quem chama checa)."""
        return bool(m.get("immune")) and 0 <= i < len(posts) and posts[i][1]["element"] == m["immune"]

    def attack_target(i: int, near: list[dict]) -> dict:
        if not hunt:  # quem está sem fôlego primeiro
            return max(near, key=lambda m: (not m.get("event"), over_left(m) <= 0, m["x"], -m["id"]))
        f = posts[i][1]
        # Tirar um inimigo ferido da leva reduz as próximas mordidas, mesmo que outro esteja mais perto.
        return min(near, key=lambda m: (over_left(m) > 0, not m.get("regen_break"),
                                       m["hp"] > f["dmg"] * _edge(f, m) * (1 - m["armor"]), pdist(i, m), m["id"]))

    def retarget(i: int, target: dict, near: list[dict]) -> dict:
        previous, attempts = blocked_targets[i]
        if previous == target["id"] and attempts >= retarget_tries[i]:
            valid = [m for m in near if not shielded(m, i)]
            if valid:
                return attack_target(i, valid)
        return target

    def remember_block(i: int, target: dict, blocked: bool) -> None:
        previous, attempts = blocked_targets[i]
        blocked_targets[i] = (target["id"], 1 + (attempts if previous == target["id"] else 0)) if blocked else (None, 0)

    def power_blocked(i: int, target: dict) -> bool:
        """O protegido ainda serve de centro se o poder pode atingir outro monstrinho."""
        if not shielded(target, i):
            return False
        f = posts[i][1]
        radius = petpower.POWER_RADIUS * f.get("radius", 1.0)
        fx = petpower.spiced(f["element"], f.get("element2"), f.get("spice", 0.0))
        if fx.get("chain"):
            radius = max(radius, CHAIN_REACH)
        return not any(m["hp"] > 0 and m["seen"] and not shielded(m, i) and mdist(m, target) <= radius for m in active)

    def hurt(m: dict, dmg: float, i: int, kind: int, through: bool = False) -> float:
        if not m["seen"]:  # ainda fora da cena: o estouro e o raio não pegam
            return 0.0
        blocked = None  # o tipo do acerto que o protegido segurou (a página desenha o golpe que voa e bate na bolha)
        if kind != 5 and not through and shielded(m, i):  # o protegido: o golpe não pega (a página mostra o acerto sem dano)
            dmg, kind, blocked = 0.0, 10, kind
        if m.get("event") and kind != 5 and (event or {}).get("immune") and 0 <= i < len(posts) and posts[i][1]["element"] == event["immune"]:
            dmg, kind, blocked = 0.0, 10, kind  # a Rainha das Doze: imune ao elemento da forma de agora
        if dmg > 0 and kind in (0, 1, 2, 5, 6) and m.get("shield", 0):
            m["shield"] -= 1
            m.setdefault("shield_hits", []).append(round(t + (.25 if kind in (0, 1) else 0), 2))
            dmg, kind, blocked = 0.0, 10, kind
        vuln = on(m, "vuln")
        dmg *= 1 + (vuln[1] if vuln else 0.0)
        if m.get("regen_break") and kind in (0, 1) and dmg >= .05 * m["max"]:
            m["recover_at"] = t + 2.0
        if lair and 0 <= i < len(posts):
            if lair.get("immune") and posts[i][1]["element"] == lair["immune"]:  # a mecânica da semana: imune a um elemento
                dmg *= .25
            if lair.get("mirror") and kind == 1 and m.get("boss") and pdown[i] is None:  # o Espelho: o crítico volta em quem bateu
                reflected = protected(i, dmg * lair["mirror"])
                php[i] -= reflected
                m["bs"].dealt[i] += reflected
                if record:
                    bites.append([round(t, 1), m["id"], i, round(reflected, 1)])
                if php[i] <= 0:
                    if support.active:
                        support.reset_life(i)
                    pdown[i], return_at[i] = round(t, 1), t + QUEEN_DOWN
        dmg = absorb(m, dmg)
        m["hp"] -= dmg
        if 0 <= i < len(posts):
            if blocked is not None:
                pst[i]["bloqueado"] += 1
            elif dmg > 0:
                pst[i][HIT_NAME.get(kind, "outro")] += dmg
                m["last"] = i
        if "bs" in m:
            m["bs"].hurt(dmg, kind, i, posts[i][1]["element"] if 0 <= i < len(posts) else None)
        if (surv or arc) and 0 <= i < len(posts) and posts[i][1].get("lifesteal") and pdown[i] is None:  # o roubo de vida
            before_ = php[i]
            php[i] = min(php_max[i], php[i] + dmg * posts[i][1]["lifesteal"])
            pst[i]["cura"] += php[i] - before_
            gored[i] += php[i] - before_  # a cura entra na reprise com o Vigor (03/12/2026: a vida subia sem a barra mostrar)
        if m.get("event") and kind != 5:  # no chefão de evento, o combo conta à parte (`burst`)
            if mo is not None and 0 <= i < len(posts):  # o momento dele: a casca, a janela
                dmg *= mo_k("hit" if kind in (0, 1) else "power", [posts[i][1]["element"]])
            solo[0] += dmg
            if record and dmg > 0 and (not event.get("synced") or i == 0):
                impacts.append((round(t, 1), None, dmg))
            if i == 0:
                solo_own[0] += dmg
            if shared and 0 <= i < len(posts):
                by_post[i]["solo"] += dmg
                if record and dmg > 0:
                    impacts_all.append((round(t, 1), None, dmg, i))
        if record:
            shots.append([round(t, 1), i, m["id"], round(dmg, 1), kind] + ([blocked] if blocked is not None else []))
        if m.get("skill") == "divide" and m["hp"] > 0:  # a Gosmatriz se divide com dois terços e com um terço da vida
            for cut in (2 / 3, 1 / 3):
                if m["hp"] < m["max"] * cut and cut not in m.setdefault("cuts", []):
                    m["cuts"].append(cut)
                    for k in range(3):
                        spawn(dict(roster_gosma, hp=m["minion"]), max(0.0, m["x"] - 3 * k), t + DT, m["lane"])
                    if "bs" in m:
                        m["bs"].skill("divide", [])
                    if record:
                        boss_log.append([round(t, 1), "divide", m["id"], [], round(m["x"], 1)])
        return dmg

    def jump(m: dict, x: float) -> None:
        """O empurrão e o puxão: o caminho guarda o salto (a página mostra num décimo de segundo)."""
        if record:
            m["keys"].append([round(t, 1), round(m["x"], 1)])
            m["keys"].append([round(t + .1, 1), round(x, 1)])
        m["x"] = x

    def chain(n: int, start: dict, dmg: float, i: int, through: bool = False) -> list[int]:
        """O raio que salta: do alvo para o mais perto que ainda não levou, até `n` vezes."""
        done, at = [start["id"]], start
        for _ in range(n):
            near = [m for m in active if m["hp"] > 0 and m["seen"] and m["id"] not in done and mdist(m, at) <= CHAIN_REACH]
            if not near:
                break
            at = min(near, key=lambda m: (mdist(m, at), m["id"]))
            done.append(at["id"])
            hurt(at, dmg, i, 2, through)
        return done

    def affect(m: dict, fx: dict, base: float, i: int, k: float = 1.0, through: bool = False) -> None:
        """O efeito num monstrinho. `k` estica o tempo (o elemento forte dura mais; o poder, mais ainda). O protegido não
        sente o efeito de quem tem o elemento dele, menos o do combo (`through`)."""
        if (not through and shielded(m, i)) or not m["seen"]:
            return
        if "burn" in fx and not m.get("fireproof"):
            mark(m, "burn", t + fx["burn"][0] * k, base * fx["burn"][1], i)
        if "slow" in fx and not m["fly"]:
            mark(m, "slow", t + fx["slow"][0] * k, fx["slow"][1] * (.5 if m.get("swim") else 1.0))
        if "root" in fx and not m["fly"]:
            mark(m, "root", t + fx["root"] * k)
        if "stun" in fx:
            mark(m, "stun", t + fx["stun"] * k)
        if "vuln" in fx:
            mark(m, "vuln", t + fx["vuln"][0] * k, fx["vuln"][1])
        if "crack" in fx:
            mark(m, "crack", t + fx["crack"][0] * k, fx["crack"][1])

    def effects(fx: dict, target: dict, radius: float, base: float, i: int, src: dict | None = None, long: float = 1.0) -> None:
        """O efeito em quem está em volta. O elemento pesa como no dano: contra quem ele vence, dura mais; contra quem
        o vence, menos (o combo pesa igual em todos)."""
        center = target["x"]
        for m in [m for m in active if m["hp"] > 0 and m["seen"] and mdist(m, target) <= radius]:
            k = (_edge(src, m) if src else 1.0) * long
            affect(m, fx, base, i, k, src is None)  # sem `src` é o combo, que atravessa o protegido
            if src is not None and shielded(m, i):
                continue
            if "push" in fx:
                jump(m, max(0.0, m["x"] - fx["push"] * k))
            if fx.get("pull"):
                jump(m, center + (m["x"] - center) * .2)

    def fire(j: int, target: dict) -> None:
        """O poder de quem está no posto `j`, no ponto do alvo: o estouro (sem casca nem esquiva) e o efeito do elemento."""
        nonlocal fired
        f = posts[j][1]
        fx = petpower.spiced(f["element"], f.get("element2"), f.get("spice", 0.0))
        second = f["element2"] if f.get("spice") and fx != petpower.power(f["element"])["fx"] else None  # o tempero, para o desenho
        radius = petpower.POWER_RADIUS * f.get("radius", 1.0)  # a Vastidão estoura mais longe
        echo = 1.5 if f.get("echo") and rng.random() < f["echo"] else 1.0  # o Eco arcano: o poder se repete pela metade
        focus = pettalents.spell_multiplier(talent_memory[j], f, target["id"])
        if f.get("far_spell") and not target.get("event"):  # o poder de longe (o lendário), como a Mira de longe do golpe
            focus *= pettalents.ranged(f["far_spell"], pdist(j, target), f["reach"])
        restore = f.get("spell_heal", 0.0) if php_max[j] else 0.0
        spill = 0.0
        others = []
        for m in active:
            if m["hp"] > 0 and mdist(m, target) <= radius:
                dmg = f["splash"] * petpower.POWER_K * _edge(f, m) * echo
                if f.get("spell_crit") and rng.random() < f["crit"] * f["spell_crit"]:  # o poder que acerta crítico (o lendário)
                    dmg *= 2 + f.get("critdmg", 0.0)
                if m is target:
                    before = m["hp"]
                    dealt = hurt(m, dmg * focus * (1 - restore), j, 2)
                    spill = max(0.0, dealt - before) * f.get("overflow_spell", 0.0)
                    if restore and pdown[j] is None:
                        healed_ = php[j]
                        php[j] = min(php_max[j], php[j] + min(before, dealt) * restore / (1 - restore))
                        gored[j] += php[j] - healed_  # o Alento: a cura do poder aparece na barra, como a do Vigor
                else:
                    hurt(m, dmg, j, 2)
                    if m["hp"] > 0:
                        others.append(m)
        if spill and others:
            hurt(min(others, key=lambda m: (mdist(m, target), m["id"])), spill, j, 2)
        hops = chain(fx.pop("chain", 0) + (f.get("chain_add", 0) if "chain" in petpower.power(f["element"])["fx"] else 0), target, f["splash"] * CHAIN_K, j)
        effects(fx, target, radius, f["splash"], j, f, petpower.POWER_LONG * f.get("fx_k", 1.0))
        fired += 1
        if record:
            powers.append([round(t, 1), j, -1.0 if target.get("event") else round(target["x"], 1), f["element"] or "neutro", hops, second, f["spice"] if second else 0.0])

    def together(group: list[int], target: dict) -> None:
        """O combo: o estouro maior, com a soma de quem soltou, e o efeito do par de elementos."""
        els = [posts[j][1]["element"] for j in group]
        other = next((e for e in els[1:] if e != els[0]), els[1])
        c = petpower.combo(els[0], other)
        total = sum(posts[j][1]["splash"] for j in group)
        fx = dict(c["fx"])
        if shared:  # na sala de todos, o laço é o maior entre quem soltou junto
            tie = max((posts[a][1].get("bonds", {}).get(posts[b][1]["pet"], 0) for a in group for b in group if a != b), default=0)
        else:
            tie = max((posts[0][1].get("bonds", {}).get(posts[j][1]["pet"], 0) for j in group if j != 0), default=0) if 0 in group else 0
        boom = total * petpower.COMBO_K * (1 + fx.pop("bonus", 0.0)) * (1 + pet.BOND_K * tie)  # o laço deixa o combo mais forte
        if 0 in group:  # o dono fez o combo com estes: o laço cresce
            for j in group:
                if j != 0:
                    mates[posts[j][1]["pet"]] += 1
        for m in active:
            if m["hp"] > 0 and mdist(m, target) <= petpower.COMBO_RADIUS:
                hurt(m, boom, group[0], 5)
        hops = chain(fx.pop("chain", 0), target, total * CHAIN_K * .5, group[0], True)
        effects(fx, target, petpower.COMBO_RADIUS, total * .5, group[0])
        made[c["key"]] += 1
        if target.get("event") and mo is not None:  # o momento dele: o combo atravessa a casca, ou não
            boom *= mo_k("combo", els)
        burst[0] += boom
        burst_by[c["key"]] += boom
        if 0 in group and total > 0:  # a fatia do dono neste combo
            mine = boom * posts[0][1]["splash"] / total
            burst_own[0] += mine
            burst_own_by[c["key"]] += mine
            combos_own[0] += 1
        if shared and total > 0:  # a fatia de cada um, pelo estouro de quem soltou
            for j in group:
                part_j = boom * posts[j][1]["splash"] / total
                by_post[j]["combo"] += part_j
                by_post[j]["by"][c["key"]] += part_j
                by_post[j]["combos"] += 1
                by_post[j]["kinds"][c["key"]] += 1
                for k in group:
                    if k != j:
                        by_post[j]["mates"][posts[k][1]["pet"]] += 1
                if record and siege:
                    impacts_all.append((round(t, 1), c["key"], part_j, j))
        first.setdefault(c["key"], [posts[j][1]["pet"] for j in group])
        if record and siege:
            part = mine if 0 in group and total > 0 else 0.0
            impacts.append((round(t, 1), c["key"], part if event.get("synced") else boom))
        if record:
            combos.append([round(t, 1), group, -1.0 if target.get("event") else round(target["x"], 1), c["key"], hops, tie, round(boom)])

    while t < (lair.get("time", LEVEL_TIME) if lair else LEVEL_TIME):
        if support.active:
            support.tick(t)
        while events_in and events_in[0][0] <= t + 1e-6:  # quem entra e quem sai neste segundo (a luta ao vivo)
            e = events_in.pop(0)
            blocked_targets[e[2]] = (None, 0)
            if support.active:
                support.reset_life(e[2])
            posts[e[2]][1]["awake"] = e[1] == "entra"
            if e[1] == "entra":
                php[e[2]], pdown[e[2]] = php_max[e[2]], None
            if record:
                post_moves.append([round(t, 1), e[2], e[1]])
        while nxt < len(queue) and queue[nxt]["t"] <= t + 1e-9:
            spawn(dict(queue[nxt], fresh=not lair), queue[nxt].get("x0", 0.0), t)  # (no covil, sem fôlego: a luta é com o chefão)
            nxt += 1
        if nxt >= len(queue) and not active:
            break
        if lair and not any(m.get("boss") and m["hp"] > 0 for m in active) and nxt > 0:  # o chefão caiu: a luta acabou
            break
        for m in active:  # andar (parado de atordoado ou preso; mais devagar molhado ou na lentidão em volta de um posto)
            if on(m, "stun") or (not m["fly"] and on(m, "root")):
                f = 0.0
            else:
                f = 1.0 if m["fly"] else 1.0 - slow_at(m) * (.5 if m.get("swim") else 1.0)
                wet = on(m, "slow")
                if wet and not m["fly"]:
                    f *= 1 - wet[1]
            if m.get("over") and t - m["over_at"] < ENTRY_SECS:  # com fôlego, entra devagar
                f *= ENTRY_SLOW
            if record and f != m["f"] and m["f"] is not None:
                m["keys"].append([round(t, 1), round(m["x"], 1)])
            m["f"] = f
            m["x"] += m["speed"] * f * DT
            if not m["seen"] and m["x"] >= enter:
                m["seen"] = True
                gasp(m, t)
            if hunt and m["x"] >= PATH - stop:
                if record and not m.get("at_center"):
                    m["keys"].append([round(t, 1), PATH - stop])
                m["at_center"] = True
                m["x"] = PATH - stop
            fire_ = on(m, "burn")  # o fogo que ainda queima
            if m["regen"] and m["hp"] > 0 and not fire_ and t >= m.get("recover_at", 0):  # fogo e golpes fortes interrompem a cura
                mend(m, m["max"] * m["regen"] * DT)
            if m["heals"] and m["hp"] > 0 and not fire_:  # a curandeira cura quem anda perto (queimando, não)
                for o in active:
                    if o is not m and o["hp"] > 0 and mdist(o, m) <= HEAL_REACH:
                        mend(o, o["max"] * m["heals"] * DT)
            if m.get("boss") and m.get("every"):
                boss_turn(m)
            if fire_ and m["hp"] > 0:
                vuln = on(m, "vuln")
                burn = absorb(m, fire_[1] * DT * (1 + (vuln[1] if vuln else 0.0)))
                m["hp"] -= burn
                m["burned"] += burn
                if len(fire_) > 2 and 0 <= fire_[2] < len(posts):
                    pst[fire_[2]]["fogo"] += burn
                if "bs" in m:
                    m["bs"].dot(burn, "fogo")
            blood = on(m, "bleed")  # a ferida da Sangria (o fogo não apaga, e a casca não segura)
            cut = absorb(m, blood[1] * DT) if blood and m["hp"] > 0 else 0.0
            if cut:
                m["hp"] -= cut
                m["burned"] += cut
                if len(blood) > 2 and 0 <= blood[2] < len(posts):
                    pst[blood[2]]["sangria"] += cut
                if "bs" in m:
                    m["bs"].dot(cut, "sangria")
                fire_ = fire_ or blood
            if record and m["burned"] and (round(t / DT) % 5 == 0 or m["hp"] <= 0):
                shots.append([round(t, 1), (fire_ or [0, 0, 0])[2], m["id"], round(m["burned"], 1), 4])
                m["burned"] = 0.0
            if record and m["healed"] >= .05 and round(t / DT) % 5 == 0:  # a cura, de segundo em segundo: o dano negativo
                shots.append([round(t, 1), -1, m["id"], -round(m["healed"], 1), 7])
                m["healed"] = 0.0
        if hunt:
            quarry = [m for m in active if m["hp"] > 0 and not m.get("event") and m.get("hide", 0) <= t]
            if quarry:
                hunters = [i for i in standing() if t >= stun[i]]
                claims = Counter(quarry_ids[i] for i in hunters)
                for i in hunters:
                    previous = quarry_ids[i]
                    claims[previous] -= 1
                    f = posts[i][1]

                    def chase_score(m: dict) -> tuple[float, int]:
                        # Divide alvos próximos que caem rápido. Os mais resistentes ainda pedem ajuda do time.
                        crowd = 1.5 * min(2, claims[m["id"]]) if not f.get("taunt") and m["hp"] <= 2 * f["dmg"] else 0
                        return pdist(i, m) + crowd - (m["id"] == previous), m["id"]

                    target = min(quarry, key=chase_score)
                    quarry_ids[i] = target["id"]
                    claims[target["id"]] += 1
                    px, py = spots[i]
                    mx, my = pos(target)
                    if support.active and f.get("aid_step"):
                        if rescues[i] is None:
                            rescues[i] = support.step(i, t, partners(i, rescue=True), php, php_max)
                        mate = rescues[i]
                        if mate is not None and mate in hunters:
                            mx, my = spots[mate]
                            cool[i] = max(cool[i], DT * 2)
                            if math.dist(spots[i], spots[mate]) <= 2:
                                if f.get("aid_front"):
                                    fronts[i] = (mate, t + 2)
                                rescues[i] = None
                        else:
                            rescues[i] = None
                    vx, vy = mx - px, my - py
                    distance = math.hypot(vx, vy)
                    pace, reach, turn_x, turn_y = hunt_steps[i]
                    if rescues[i] is not None:
                        pace, reach, turn_x, turn_y = 2 * pace, 1.0, 1.0, 0.0
                    left = distance - reach
                    if left < 1e-6:
                        continue
                    if left > pace:  # abre o passo pelo lado; ao chegar, fecha a distância em linha reta
                        vx, vy = vx * turn_x - vy * turn_y, vy * turn_x + vx * turn_y
                    k = min(left, pace) / distance
                    spots[i] = (px + vx * k, py + vy * k)
                    if paths:
                        path = paths[i]
                        if path[-1][0] < round(t - DT, 1):
                            path.append([round(t - DT, 1), round(px, 2), round(py, 2)])
                        path.append([round(t, 1), *(round(v, 2) for v in spots[i])])
        if surv:
            for m in active:
                if m["hp"] <= 0 or m.get("event"):
                    continue
                close = [i for i in standing() if pdist(i, m) <= SURV_STOP + 1e-6] if hunt else None
                if m["x"] >= PATH - stop or close:
                    if "bite" not in m:
                        m["bite"] = SURV_BITE / 2
                        if record and not hunt:
                            m["keys"].append([round(t, 1), PATH - stop])
                    if not hunt:
                        m["x"] = PATH - stop
                    m["bite"] -= DT
                    if m["bite"] <= 0 and not on(m, "stun") and (not hunt or close):
                        cold = on(m, "slow")
                        m["bite"] = SURV_BITE * (1 + (cold[1] if cold else 0.0)) * (.5 if lair and m.get("boss") and t >= lair.get("fury_at", 1e9) else 1.0)
                        bite(m, close)
            live = standing()
            for i in live:
                f = posts[i][1]
                if f.get("regen"):  # o Vigor, o Colosso: as feridas fecham devagar
                    before = php[i]
                    php[i] = min(php_max[i], php[i] + php_max[i] * f["regen"] * DT)
                    pst[i]["cura"] += php[i] - before
                    gored[i] += php[i] - before
                if record and gored[i] and round(t / DT) % 5 == 0:
                    bites.append([round(t, 1), -1, i, -round(gored[i], 1)])
                    gored[i] = 0.0
            if hunt and record and live != last_live:
                hunt_status(t, live)
                last_live = live
            if not live and not arc:  # caíram todos: a rodada acabou (no chefão que derruba, eles voltam)
                break
        elif fort:  # no Forte, quem chega no cristal para ali e bate nele até cair
            for m in active:
                if m["hp"] > 0 and m["x"] >= PATH - CORE_R:
                    if "bite" not in m:
                        m["bite"] = 0.0
                        leaks += 1
                        if record:
                            m["keys"].append([round(t, 1), PATH - CORE_R])
                    m["x"] = PATH - CORE_R
                    m["bite"] -= DT
                    if m["bite"] <= 0 and lives > 0:
                        m["bite"] = CORE_BITE
                        bite = m.get("core_bite", 2) if m.get("boss") else m["lives"]
                        lives -= bite
                        if "bs" in m:
                            m["bs"].lives += bite
                        if record:
                            core_log.append([round(t, 1), m["id"], bite])
        else:
            for m in [m for m in active if m["x"] >= PATH]:  # chegou na casa
                lives -= m["lives"]
                leaks += 1
                m.update(end=round(t + DT, 1), fate="casa")
                if "bs" in m:
                    m["bs"].lives += m["lives"]
                    m["bs"].end, m["bs"].fate = t + DT, "casa"
                m["keys"].append([m["end"], PATH])
            active = [m for m in active if m["x"] < PATH]
        if arc:  # quem o chefão derrubou volta QUEEN_DOWN segundos depois, com a vida cheia; as feridas fecham como na sobrevivência
            for i, d in enumerate(pdown):
                if d is not None and t >= return_at[i]:
                    if support.active:
                        support.reset_life(i)
                    pdown[i], php[i] = None, php_max[i]
                    talent_memory[i].clear()
                    out_log.append([d, i, round(t, 1)])
                    if record:
                        bites.append([round(t, 1), -1, i, -round(php_max[i], 1)])
            for i in standing() if not surv else ():  # (na sobrevivência, o laço dela já fecha)
                f = posts[i][1]
                if f.get("regen") and php[i] > 0:
                    before = php[i]
                    php[i] = min(php_max[i], php[i] + php_max[i] * f["regen"] * DT)
                    pst[i]["cura"] += php[i] - before
                    gored[i] += php[i] - before
                if record and gored[i] and round(t / DT) % 5 == 0:
                    bites.append([round(t, 1), -1, i, -round(gored[i], 1)])
                    gored[i] = 0.0
        for i in standing():
            if php[i] > 0 and t >= stun[i]:
                restored = pettalents.control_recovery(talent_memory[i], False, php[i], posts[i][1].get("recover_control", 0.0))
                if restored:
                    php[i] = min(php_max[i], php[i] + restored)
                    if record:
                        bites.append([round(t, 1), -1, i, -round(restored, 1)])
        if mo is not None:
            mo_turn()
        if event:
            ev_cd -= DT
            if ev_cd <= 0:
                ev_cd = ev_every
                event_turn()
        for x in extras:
            x["cd"] -= DT
            if x["cd"] <= 0:
                x["cd"] = x["every"]
                event_turn(x)
            if x["mo"]:
                extra_moment(x)
        if bc:
            boss_combo_turn()
        for i, (p, f) in enumerate(posts):  # bater
            # o ritmo dos golpes, o mesmo da arena (10/12/2026): o que sobra do passo passa para o próximo golpe. Antes, o tempo
            # parava no zero e o golpe só saía no passo seguinte, então o ritmo virava 5, 2,5, 1,67... golpes por segundo: de 2,5
            # a 4,9 dava o mesmo, e o golpe veloz não batia mais que o golpe forte. Pronto e sem bater, não guarda golpe
            cool[i] -= DT
            if cool[i] > 0:
                continue
            if not f["awake"] or f["dmg"] <= 0 or t < stun[i] or t < away[i] or pdown[i] is not None:
                cool[i] = 0.0
                continue
            near = [m for m in active if m["hp"] > 0 and m["seen"] and (m.get("event") or pdist(i, m) <= f["reach"]) and m.get("hide", 0.0) <= t]
            if not near:
                cool[i] = 0.0
                continue
            target = attack_target(i, near)
            cool[i] += (slowk[i] if t < slowp[i] else 1.0) / f["rate"]  # na nevasca e na onda do Kraken, mais devagar
            step = round(slowk[i]) if t < slowp[i] and slowg[i] else 1  # o lento só no golpe: o poder não atrasa
            # a garra no ritmo do centro (`petpower.GARRA_CENTRO`): cada golpe enche `gain`, e `hits` guarda o que falta para o
            # próximo poder (a sobra fica); no lento, o poder não atrasa e a sobra se perde, como antes
            add = step * f.get("gain", 1.0)
            if has_dome and support.holding(i, t):
                add = 0.0
            elif f.get("aid_share"):
                friends = partners(i)
                before_hits = list(hits) if record else ()
                add = support.share(i, add, friends, hits, capacity)
                if record:
                    for j in friends:
                        if hits[j] != before_hits[j]:
                            petpower.record_charge(charge_tracks[j], t, hits[j], capacity[j])
            charged = hits[i] + add
            power_now = charged >= f["every"] - 1e-9
            hits[i] = (0.0 if step > 1 else max(0.0, charged - f["every"])) if power_now else charged
            if power_now:  # o poder; quem está pela metade e alcança, às vezes solta junto (`COMBO_CHANCE`)
                if record:
                    petpower.record_charge(charge_tracks[i], t, hits[i], f["every"], charged)
                # o chefão de evento todos alcançam, como no golpe: sem isso, o primeiro posto (o do dono, a 34 do meio)
                # ficava fora dos combos com alcance menor que 26
                if i in casters and aid_cast(i):
                    continue
                ready = [j for j, (pj, g) in enumerate(posts)
                         if j != i and g["awake"] and g["dmg"] > 0 and (not hunt or (pdown[j] is None and t >= stun[j])) and half(hits[j], g["every"], f["every"])
                         and (j not in casters or not (support.aid_due(j) or support.holding(j, t)
                              or g.get("aid_call") and any(d is not None for d in pdown)))
                         and (target.get("event") or pdist(j, target) <= g["reach"] + petpower.JOIN_REACH)]
                group = [i]
                if ready and combo_rng.random() < petpower.COMBO_CHANCE:  # o sorteio falhou: o amigo guarda a garra
                    for j in ready:
                        if j in casters and aid_cast(j):
                            continue
                        group.append(j)
                        if record:
                            petpower.record_charge(charge_tracks[j], t, 0.0, posts[j][1]["every"], hits[j])
                        hits[j] = 0
                        cool[j] = max(cool[j], 1 / posts[j][1]["rate"])
                if retarget_tries[i] and len(group) == 1:
                    blocked = power_blocked(i, target)
                    chosen = retarget(i, target, near) if blocked else target
                    if chosen is target:
                        remember_block(i, target, blocked)
                    target = chosen
                for j in group:
                    fire(j, target)
                if len(group) >= 2:
                    together(group, target)
                    for j in group:
                        blocked_targets[j] = (None, 0)
                continue
            if i in medics:
                friends = partners(i)
                before_hp = list(php) if record else ()
                # Na leva a mordida é direta. Não há ferida periódica no defensor para limpar.
                if support.basic(i, t, friends, php, php_max, f["dmg"], lambda j, apply: 0.0, relay):
                    if record:
                        petpower.record_charge(charge_tracks[i], t, hits[i], f["every"])
                        for j in friends:
                            if php[j] != before_hp[j]:
                                bites.append([round(t, 1), -1, j, round(before_hp[j] - php[j], 1)])
                    continue
            original_target = target
            if retarget_tries[i] and shielded(target, i):
                target = retarget(i, target, near)
            if (target["dodge"] and rng.random() < target["dodge"]) or (t < blind[i] and rng.random() < blindk[i]) \
                    or (f.get("miss") and rng.random() < f["miss"]):  # desviou, ou ele (de tinta ou frustrado) errou
                talent_memory[i].pop("streak", None)
                if not MISS_GARRA or (not INK_GARRA and t < blind[i]):  # o erro sem garra: o golpe não conta para o poder
                    hits[i] -= add
                if record:
                    petpower.record_charge(charge_tracks[i], t, hits[i], f["every"])
                    shots.append([round(t, 1), i, target["id"], 0, 3])
                continue
            if record:
                petpower.record_charge(charge_tracks[i], t, hits[i], f["every"])
            if retarget_tries[i] and target is original_target:
                remember_block(i, target, shielded(target, i))
            crit = rng.random() < f["crit"]
            crack = on(target, "crack")
            guard = max((o["guards"] for o in active if o["guards"] and o is not target and o["hp"] > 0
                         and mdist(o, target) <= GUARD_REACH), default=0.0)  # a carapaça do tatu protege os vizinhos
            armor = min(.8, target["armor"] + guard) * (crack[1] if crack else 1.0)
            base = _edge(f, target) * (1 - armor * (CRIT_PIERCE * (1 - min(1.0, f.get("pierce", 0.0))) if crit else 1))  # o lendário e a Ponta da Lança furam mais
            dmg = f["dmg"] * base * (2 + f.get("critdmg", 0.0) if crit else 1)
            blow = dmg
            if (support.openings or f.get("aid_open")) and not shielded(target, i):
                blow = support.hit(i, target["id"], t, dmg, partners(i))
            hurt(target, blow + talent_memory[i].pop("riposte", 0.0) * base, i, 1 if crit else 0)
            if target["hp"] > 0 and not shielded(target, i):
                cut = pettalents.bleed_cut(on(target, "bleed"), t, i, f.get("bleed_cashout", 0.0)) if crit else 0.0
                if cut:
                    target["hp"] -= cut  # a ferida já sofreu as reduções do golpe que a abriu
                    if "bs" in target:
                        target["bs"].dot(cut, "sangria")
                    if record:
                        shots.append([round(t, 1), i, target["id"], round(cut, 1), 4])
                elif f.get("bleed"):
                    mark(target, "bleed", t + BLEED_TIME, dmg * f["bleed"] / BLEED_TIME, i)
            double = f.get("double", 0.0) + pettalents.streak(talent_memory[i], target["id"], f.get("hunt_streak", 0.0))
            if double and target["hp"] > 0 and rng.random() < double:
                hurt(target, dmg, i, 1 if crit else 0)
                talent_memory[i].pop("streak", None)
            hit = petpower.basic(f["element"])  # o golpe do elemento: o efeito pequeno de cada acerto
            chance = max(hit.get("chance", 1.0), f.get("basic_chance", 0.0))
            if hit["fx"] and (chance >= 1 or rng.random() < chance):
                fx = dict(hit["fx"])
                if fx.pop("chain", 0) and target["hp"] > 0:
                    near = sorted((m for m in active if m["hp"] > 0 and m["seen"] and m is not target and mdist(m, target) <= CHAIN_REACH / 2),
                                  key=lambda m: (mdist(m, target), m["id"]))
                    for m in near[:1 + f.get("chain_add", 0) // 2]:
                        hurt(m, dmg * petpower.BASIC_CHAIN, i, 6)
                affect(target, fx, dmg, i, _edge(f, target) * f.get("fx_k", 1.0))
        for m in [m for m in active if m["hp"] <= 0]:  # quem caiu (o cogumelo vira dois pequenos)
            kills += 1
            if m.get("last") is not None:
                pst[m["last"]]["abatidos"] += 1
            for b in active:  # a sombra faminta come quem cai perto dela
                if b.get("skill") == "some" and b["hp"] > 0 and b is not m and mdist(b, m) <= 15.0:
                    mend(b, b["max"] * .08)
                    if "bs" in b:
                        b["bs"].skill("come", [])
                    if record:
                        boss_log.append([round(t, 1), "come", b["id"], [], round(b["x"], 1)])
            m.update(end=round(t + DT, 1), fate="caiu")
            if "bs" in m:
                m["bs"].end, m["bs"].fate = t + DT, "caiu"
            m["keys"].append([m["end"], round(m["x"], 1)])
            for k in range(m["split"]):
                child = dict(m, kind="cogumelinho", species=species(place, "cogumelinho"), hp=m["max"] * SPROUT["hp"], speed=SPROUT["speed"], split=0, armor=0.0, dodge=0.0, shield=0, shield_hits=[])
                spawn(child, max(0.0, m["x"] - 2 * k), t + DT, m["lane"])
        active = [m for m in active if m["hp"] > 0]
        t += DT
    for m in active:  # o tempo acabou: os que ainda andam chegam na casa (no Forte, quem está no cristal já cobrou mordendo)
        if not surv and (not fort or "bite" not in m):
            lives -= m["lives"]
            if "bs" in m:
                m["bs"].lives += m["lives"]
                m["bs"].fate = "casa"
        leaks += 1
        m.update(end=round(t, 1), fate="casa")
        m["keys"].append([m["end"], round(m["x"], 1)])
    if surv:  # as "vidas" são os bichinhos que ficaram de pé
        live = standing()
        lives, lives_max = len(live), sum(1 for _, f in posts if f["awake"])
    if hunt:
        leaks = sum(m["hp"] > 0 for m in active)
        limit = hunt_status(t, live)
    boss_left = max((m["hp"] for m in tracks or active if m.get("boss")), default=0.0) if lair else 0.0
    if lair:  # no covil, passa quem derruba o chefão (com alguém de pé)
        downed = all(m["hp"] <= 0 for m in (tracks if record else active) if m.get("boss")) and nxt > 0 and not any(m.get("boss") for m in active)
        lives = lives if downed else 0
    falls_by = [0] * len(posts)  # quantas vezes cada um caiu (as quedas com volta e quem acabou no chão)
    for _, i, _ in out_log:
        falls_by[i] += 1
    for i, d in enumerate(pdown):
        falls_by[i] += d is not None
    out = {"level": level, "passed": lives > 0 and (not hunt or leaks <= limit),
           "post_stats": [{k: round(v, 1) for k, v in sorted(c.items())} for c in pst], "lives": max(0, lives), "lives_max": lives_max, "kills": kills, "leaks": leaks,
           "falls_by": falls_by,
           "time": round(t, 1), "monsters": len(queue), "powers": fired, "combos": dict(made), "combo_pets": first,
           "mates": dict(mates), "combo_dmg": round(burst[0], 1), "combo_by": {k: round(v, 1) for k, v in burst_by.items()},
           "solo_dmg": round(solo[0], 1),
           "own": {"solo": round(solo_own[0], 1), "combo": round(burst_own[0], 1), "by": {k: round(v, 1) for k, v in burst_own_by.items()}, "combos": combos_own[0]},
           "moments": moments, "moments_x": moments_x, "boss_combos": boss_combos, "siege": siege, "falls": len(out_log) + sum(d is not None for d in pdown) if arc else 0, "fort": fort, "survival": surv,
           "lair": {"left": round(max(0.0, boss_left), 1)} if lair else None,
           "bosses": [b.summary(t) for b in tallies]}
    if support.active:
        for j, amount in enumerate(support.credit):
            if amount:
                out["post_stats"][j]["apoio"] = round(amount, 1)
        if record:
            out["support"] = support.events
    if hunt:
        out["survivor_limit"] = limit
        if record:
            out["survivor_limits"] = limits
    if shared:
        out["by_post"] = [{"solo": round(b["solo"], 1), "combo": round(b["combo"], 1), "by": {k: round(v, 1) for k, v in b["by"].items()},
                           "combos": b["combos"], "mates": dict(b["mates"]), "kinds": dict(b["kinds"]), "falls": falls_by[i]} for i, b in enumerate(by_post)]
    if record:
        out["tracks"] = [{"id": m["id"], "kind": m["kind"], "species": m.get("species") or species(place, m["kind"]), "element": m["element"], "mod": m["mod"],
                          "hp": round(m["max"], 1), "immune": m.get("immune"), "shield_hits": m.get("shield_hits") if m.get("shield_initial") else None,
                          "fly": m["fly"], "keys": m["keys"], "end": m.get("end"), "fate": m.get("fate"), "fx": m["fx"],
                          "lives": m["lives"], "boss": bool(m.get("boss")), "hide": m.get("hides", []), "event": bool(m.get("event")), "breath": m.get("breath"),
                          "lane": m["lane"]}
                         for m in tracks]
        out["boss_log"] = boss_log
        out["bites"] = bites
        out["charge"] = charge_tracks
        out["post_hp"] = [round(h) for h in php_max] if surv or arc else []
        out["post_downs"] = pdown if surv else []
        if arc:  # as quedas e as voltas, com a forma do golpe (alvo único ou onda) para o desenho
            out["post_out"] = out_log + [[d, i, None] for i, d in enumerate(pdown) if d is not None]
            out["boss_strike"] = event.get("shape") or "one"
        out["core_log"] = core_log
        out["post_fx"] = post_fx
        if paths:
            out["hunter_paths"] = paths
        out["shots"] = shots
        if siege:
            out["impacts"] = impacts
            if shared:
                out["impacts_all"] = impacts_all
                out["post_moves"] = post_moves
        out["powers_log"] = powers
        out["combos_log"] = combos
    return out


# --- o andamento ----------------------------------------------------------------------------------

OF = {"praca": "da Praça", "vulcao": "do Vulcão", "praia": "da Praia", "bosque": "do Bosque", "pico": "do Pico", "gruta": "da Gruta",
      "pedreira": "da Pedreira", "forte": "do Forte", "pantano": "do Pântano", "geleira": "da Geleira", "dunas": "das Dunas",
      "cidadela": "da Cidadela", "abismo": "do Abismo"}
MILESTONES = (2000, 4000, 6000)
GEAR_DROP = 0.0  # a chance de equipamento num nível novo: desde 16/11/2026, só o chefão (de dez em dez) dá
FOOD_DROP, RARE_DROP = .12, .03  # a comida do lugar e a rara, num nível novo
BOOST_DROP, ACAI_BOSS = .01, .10  # o guaraná num nível novo e o açaí no chefão (17/11/2026: eram 5% e 35%, energia demais)
ASSIST_DAY = 10  # os níveis de ajuda que viram moedas, por dia, em cada lugar de cada amigo
FARM_GEAR = .004  # a chance de equipamento a cada recompensa de quem segura o nível (até a régua nova)
# o saque no muro (17/11/2026, com o teto do item): segurando o muro, cai item do nível mais alto que o teto deixa, uns 3,5
# por dia. Sem ele, o bichinho parava dias no muro (o item novo, do teto maior, nunca chegava)
FARM_GEAR_CAP = .12
STONE_BOSS = .05  # a chance da pedra de proteção num chefão da defesa (o de evento sempre dá uma)
CAPSULE_BOSS = .3  # a chance de uma cápsula da máquina do rancho no chefão da defesa (o do evento sempre dá uma)
CAKE_BOSS = .15  # a chance do bolo no chefão da defesa
# a moeda com valor (17/11/2026): a moeda por nível da defesa crescia com o nível sem fim (2.900 por hora no 800), e as
# contas juntavam dezenas de milhares sem onde gastar. Ela para de crescer no nível 300 (31 por nível)
COIN_TOP = 300
# o néctar (17/11/2026; antes, 3% de todo chefão e todo chefão de evento para quem fez 30% do dano, ~1 por conta por dia):
# só no chefão de cem em cem níveis, na primeira vez da temporada, e com esta chance
NECTAR_EVERY, NECTAR_BOSS = 100, .1


BOSS_EVERY, BOSS_DELAY, BOSS_STAY = 6 * 3600.0, 3600.0, 3 * 3600.0  # a cada seis horas, uma hora depois, por três horas
BOSS_HP = 195.8  # pontos por aparição, calibrados em scripts/bichinho_evento_dificuldade.py
# a vida do chefão de evento de cada um, em vezes `BOSS_HP` (11/12/2026; o dono: "ok na subida da vida se for pra compensar a
# dificuldade e manter como tava, o mesmo vale pra todo lugar"). A garra no ritmo do centro (`petpower.GARRA_CENTRO`) solta mais
# poderes de quem treinou pouca velocidade, e na luta solta o poder soma ao golpe: as salas de verdade dos eventos de 07 a
# 11/12/2026 (quem bateu em cada um), com os bichinhos de hoje, derrubavam cada chefão de 6% a 13% mais depressa, já na conta
# côncava (32 sementes, as três fases). A Gosmatriz e a Sombra pedem mais: a área dos poderes a mais limpa a ninhada, e mais
# poderes a espantam da refeição. Com esta vida, o tempo de queda volta ao de antes da garra (a régua confere: o contexto
# `semana` de `scripts/bichinho_chefoes_habilidades.py`, com 5% de folga)
EVENT_HP_K = {
    "reigosma": 1.126, "dragao": 1.061, "kraken": 1.070, "ent": 1.062, "avetrovao": 1.065, "sombra": 1.102,
    "saporei": 1.067, "mamute": 1.064, "escorpiao": 1.065, "grifo": 1.068, "devoradorrei": 1.058, "golem": 1.079,
}


def event_hp(place: str | None) -> float:
    """A vida do chefão de evento de `place`, em pontos: `BOSS_HP` vezes o que a garra pede nele (`EVENT_HP_K`)."""
    return BOSS_HP * EVENT_HP_K.get(BOSSES[place]["key"], 1.0) if place in BOSSES else BOSS_HP


EVENT_LEVEL, EVENT_STATS = 30, 360  # equipamento, campo e orçamento de forças no evento
EVENT_REFERENCE, EVENT_EXPONENT = 94_498, .23
# o chefão de evento na luta solta (07/12/2026, docs/bichinho-chefoes-luta.md): a mesma conta côncava por conta do cerco, na
# escala da luta solta (o forte faz umas 60 vezes o fraco, contra 5.000 no cerco). Com a defesa de cada chefão
# (`petreunion.DEFENSE`), o expoente que devolve a distância de hoje entre o forte e o fraco é 0,33 (o maior desvio de uma
# sala, 19%), e a referência é a unidade (o dano de um ponto por rodada). Calibradas em scripts/bichinho_evento_solto.py
# --motor --calibrar, para o tempo de queda de hoje (no cerco) com 1, 3, 6 e 10 bichinhos
FREE_REFERENCE, FREE_EXPONENT = 1_100.0, .33
# a luta sem limite (02/12/2026, o dono: "não tem limite de bicho que podem bater"): todo bichinho acordado no lugar bate no
# chefão de evento, e a parte de cada um é multiplicada por (`CROWD_REF` / N) ** `CROWD_EXP`, N os bichinhos acordados no
# lugar. Com 4 (o de sempre), nada muda; com mais, cada um tira menos, e o time inteiro anda em N ** (1 - `CROWD_EXP`): o
# chefão não derrete com 30 nem trava com 2. Calibrado em `scripts/bichinho_reuniao.py` (`multidao`)
CROWD_REF, CROWD_EXP = 4, .59
SIEGE_ROW = 8  # os postos de uma fileira no chefão de evento (nos lugares de caminho); os de depois vão para a fileira de trás
SIEGE_U = (16.0, 38.0, 60.0, 82.0, 27.0, 49.0, 71.0, 93.0)  # onde cada posto fica no caminho (os quatro primeiros são os de sempre)

BOSS_SETTLE = 0.0  # a espera do prêmio depois da queda. Era 1.200 s (20 min), para a varredura andar a defesa de todos e o dano
# de cada um entrar na conta. Desde a luta ao vivo (`petlive`), a rodada fecha de uma vez para todo mundo, e a queda é
# marcada nesse fechamento: o dano de todos já está contado. O prêmio sai na hora (08/12/2026, o dono)
BOSS_LOOKS = ("rastro_chefao",)  # a coroa do chefão saiu com os chapéus (03/12/2026)
IN = {"praca": "na Praça", "vulcao": "no Vulcão", "praia": "na Praia", "bosque": "no Bosque", "pico": "no Pico", "gruta": "na Gruta",
      "pedreira": "na Pedreira", "forte": "no Forte", "pantano": "no Pântano", "geleira": "na Geleira", "dunas": "nas Dunas",
      "cidadela": "na Cidadela", "abismo": "no Abismo"}


# o sorteio do chefão de evento (o dono, 30/11/2026: "quase só aparecem os mesmos"; na semana de antes, o Bosque saiu 7
# vezes em 28 e 3 seguidas). Do trecho `DRAW_FROM` em diante, cada ciclo de tantos trechos quantos são os chefões passa
# por todos uma vez, numa ordem embaralhada, e os da fronteira entram (`pet.visit_open` abre o lugar durante a visita). Na
# emenda, os `DRAW_GAP` primeiros de um ciclo vêm da metade que o fim do anterior não usou: o mesmo chefão nunca volta nos
# três trechos seguintes. Cada ciclo só depende da semente dele e da do anterior: `boss_at` continua uma função do tempo,
# barata e igual para todo mundo. Antes de `DRAW_FROM`, o sorteio solto de sempre (as visitas que já passaram não mudam)
DRAW_FROM = 83156  # 02/12/2026, 00:00 UTC
DRAW_GAP = 3


def _loose(slot: int) -> str:
    """O sorteio de antes de `DRAW_FROM`: solto, sem memória e só no vale."""
    return random.Random(f"{slot}:chefao").choice([k for k in places() if k in BOSSES and k not in REGIONS])


def crowd(con: sqlite3.Connection, place: str, at: float) -> int:
    """Quantos bichinhos acordados estão no lugar (de todas as contas, longe da expedição, e os moradores chamados com o
    Berrante do rancho): o N da regra da multidão."""
    n = len(ranch_here(con, place, at))
    for r in con.execute(f"SELECT state FROM pets WHERE {pet.LIVE} AND place = ?", (place,)):
        st = json.loads(r["state"])
        if not st.get("dead") and not st.get("trip") and st.get("place", place) == place and not pet.asleep(st, at):
            n += 1
    return max(1, n)


def ranch_fighting(state: dict, place: str | None, at: float) -> bool:
    """Se o morador chamado com o Berrante do rancho (`petcall.ranch_call`) luta no chefão de `place` em `at` (qualquer lugar, com
    None): o chamado ainda vale, e ele está acordado, fora da expedição e fora da Arena. A volta (`petranch.work`) tira a marca."""
    c = state.get("called") or {}
    return (bool(c.get("ranch")) and (place is None or c.get("place") == place) and (c.get("until") or 0) > at and not state.get("dead")
            and not state.get("trip") and not state.get("arena_post") and not pet.asleep(state, at))


def ranch_here(con: sqlite3.Connection, place: str, at: float) -> list[tuple[sqlite3.Row, dict]]:
    """Os moradores do rancho que lutam no chefão deste lugar em `at` (o Berrante do rancho, 09/12/2026): entram na sala como
    um amigo chamado, cada um com a parte dele, e contam na regra da multidão."""
    out = []
    for r in con.execute("SELECT * FROM pets WHERE retired_at IS NULL AND stash IS NOT NULL AND json_extract(state, '$.called.place') = ?"
                         " ORDER BY id", (place,)):
        st = pet._stored(r, at)
        if ranch_fighting(st, place, at):
            out.append((r, st))
    return out


def crowd_k(n: int) -> float:
    """O quanto vale a parte de cada um com `n` bichinhos batendo juntos (1 com `CROWD_REF`)."""
    return (CROWD_REF / max(1, n)) ** CROWD_EXP


def siege_post(i: int) -> tuple[float, int]:
    """O posto `i` no chefão de evento, nos lugares de caminho: onde fica no caminho e a fileira (0 na frente)."""
    return SIEGE_U[i % SIEGE_ROW], i // SIEGE_ROW


def event_places() -> tuple[str, ...]:
    """Os lugares do chefão de evento: todos os que têm chefão (o Forte não tem), o vale e a fronteira."""
    return tuple(k for k in places() if k in BOSSES)


def _half(edge: int) -> frozenset:
    """A metade dos lugares de onde sai o fim do ciclo `edge` (o começo do seguinte sai da outra metade)."""
    pool = event_places()
    return frozenset(random.Random(f"{edge}:emenda").sample(pool, len(pool) // 2))


@lru_cache(maxsize=64)
def _cycle(k: int) -> tuple[str, ...]:
    """A ordem do ciclo `k` (contado de `DRAW_FROM`): o começo sem o fim do anterior, o meio e o fim, cada parte embaralhada."""
    pool, rng = event_places(), random.Random(f"{k}:ciclo")
    if k == 0:  # a emenda com o sorteio de antes: não repete os últimos dele
        before = {_loose(DRAW_FROM - j) for j in range(1, DRAW_GAP + 1)}
        first = [p for p in pool if p not in before]
    else:
        first = [p for p in pool if p not in _half(k - 1)]
    head = rng.sample(first, DRAW_GAP)
    tail = rng.sample([p for p in pool if p in _half(k) and p not in head], DRAW_GAP)
    middle = [p for p in pool if p not in head and p not in tail]
    rng.shuffle(middle)
    return tuple(head + middle + tail)


def event_place(slot: int) -> str:
    """O lugar do chefão de evento no trecho `slot`."""
    if slot < DRAW_FROM:
        return _loose(slot)
    k, i = divmod(slot - DRAW_FROM, len(event_places()))
    return _cycle(k)[i]


def boss_at(ts: float) -> dict | None:
    """O chefão de evento de agora (ou None): o trecho, o lugar, quando chegou e quando vai embora. É o mesmo para todo mundo.
    O da sessão do painel do administrador (`petsessions`) vem no lugar do comum, com a potência dela."""
    from . import petreunion, petsessions
    if (s := petsessions.event_at(ts)) is not None:
        return {"slot": petsessions.event_slot(s), "place": s["place"], "start": s["start"], "end": s["end"], "power": s["power"],
                "session": s["id"], **BOSSES[s["place"]]}
    slot = int(ts // BOSS_EVERY)
    start = slot * BOSS_EVERY + BOSS_DELAY
    if not start <= ts < start + BOSS_STAY or petreunion.replaces(slot):  # na janela da Reunião dos Filhos, o comum não vem
        return None
    if petsessions.event_over(start, start + BOSS_STAY, horn=False):  # nem na janela de uma sessão do painel
        return None
    place = event_place(slot)
    return {"slot": slot, "place": place, "start": start, "end": start + BOSS_STAY, **BOSSES[place]}


def event_open(con: sqlite3.Connection, place: str, at: float) -> bool:
    """Se o chefão de evento (ou a Reunião dos Filhos) está neste lugar agora e ainda não caiu: a visita dele abre a fronteira
    para quem não tem o nível."""
    from . import petreunion
    if petreunion.live(con, place, at):
        return True
    boss = boss_at(at)
    if boss is None or boss["place"] != place:
        return False
    done = boss_life(con, boss)["done"]
    return done is None or done > at


# a Rainha das Doze (a da Reunião pela oferenda, `petreunion.descend`, e a sessão do painel; a regra do dono, 23/11/2026): três fases pela vida (`phase`, de terço em terço),
# cada uma na forma de um chefão sorteado no chamado; nos primeiros `QUEEN_IMMUNE` segundos de cada fase ela é imune ao
# elemento da forma, e depois fica sem imunidade até perder mais um terço. Ela ataca sozinha: a cada `QUEEN_EVERY` segundos
# solta o poder do elemento da cabeça (`QUEEN_ARCANE` mordidas de um monstrinho do nível dela) em quem provoca (o tanque;
# sem ele, num sorteado), e `QUEEN_SPLASH` disso em cada um dos outros. A guarda e a defesa seguram, a roda dos elementos
# pesa, e quem cai fica `QUEEN_DOWN` segundos fora e volta com a vida cheia. Medido (23/11/2026, o #12 com tudo no teto,
# lendário e o conjunto fechado): o de golpe aguenta 34 mordidas de um monstrinho do nível dela; o tanque só com os talentos
# e a Escama, 57; o tanque treinado em vida e defesa, 780. Com 70 por golpe (o dano: 70 mordidas a cada 6 s), o de golpe cai
# de uma vez, o tanque treinado aguenta uns 13 golpes, e a sobra derruba o de golpe a cada três. O tanque vale mais que um
# terceiro atacante: em três horas, dois de golpe tiram 27% da vida dela; dois e o tanque, 116%; três de golpe, 86%
# Desde 07/12/2026, a luta dela é a luta solta (`petlive`, `petreunion.fight`): ela luta como o chefão da forma (o papel,
# o golpe, o momento e a defesa dele), na régua do nível dela, e o poder arcano abaixo só vale nas rodadas guardadas no cerco
QUEEN_LABEL = "Rainha das Doze"
QUEEN_IMMUNE = 2400.0  # o teto da cabeça presa sem a resposta (era 20 min; 14/12/2026: 40, para a sala sem a resposta não derrubar)
QUEEN_DOWN = 10.0
QUEEN_EVERY, QUEEN_ARCANE, QUEEN_SPLASH = 6.0, 70.0, .15
QUEEN_FORMS = tuple(p for p, b in BOSSES.items() if b.get("element"))  # as formas dela: os chefões que têm elemento


def _queen_level() -> int:
    from . import petlair
    return petlair.QUEEN_LEVEL


def queen_heads(slot: int, heads: list[str] | None = None) -> list[str]:
    """As três cabeças da Rainha das Doze (os lugares dos chefões, na ordem das fases): na Rainha da Reunião, os três filhos
    da noite na ordem em que caíram (`heads`, guardada em `pet_bosses.heads`); na chamada avulsa, uma ordem sorteada por chamado."""
    if heads:
        return list(heads)[:3]
    return random.Random(f"rainha:{slot}").sample(QUEEN_FORMS, 3)


def queen_form(slot: int, n: int, heads: list[str] | None = None) -> str:
    """O lugar do chefão cuja forma a Rainha das Doze veste na fase `n` (1 a 3)."""
    return queen_heads(slot, heads)[min(2, max(1, n) - 1)]


def queen_spec(slot: int, n: int, since: float, at: float, heads: list[str] | None = None, opened: float | None = None,
               reunion: bool | None = None) -> dict:
    """A Rainha das Doze na fase `n`, que começou em `since`: o ataque, o elemento e o desenho do chefão que ela veste. A cabeça
    nova (12/12/2026, o dono) fica presa no momento do filho dela e imune ao elemento dele até o time dar a resposta (`opened`,
    a hora em que ela cansou: `pet_bosses.open_at`, que vale só depois de `since`), no máximo os primeiros 40 minutos da fase
    (`QUEEN_IMMUNE`); depois, exposta. Com `heads`, as cabeças são essas (na Reunião, os filhos da noite na ordem da queda);
    `reunion` (sem ele, se há `heads`) é a Rainha da Reunião, em que cada cabeça entra sem fúria (11/12/2026, o dono)."""
    form = BOSSES[queen_form(slot, n, heads)]
    tired = opened is not None and opened >= since
    shield = not tired and at < since + QUEEN_IMMUNE
    return {**form, "label": QUEEN_LABEL, "art": "a", "queen": True, "as": form["label"], "queen_phase": n,
            "immune": form["element"] if shield else None, "form_element": form["element"], "immune_until": since + QUEEN_IMMUNE if shield else None,
            "presa": shield, "phase_at": since, "opened_at": opened if tired else None,
            "arcane": QUEEN_ARCANE * hp_at(_queen_level()) * ATK_K, "heads": queen_heads(slot, heads),
            "reunion": bool(heads) if reunion is None else reunion}


def called_at(con: sqlite3.Connection, place: str, at: float) -> dict | None:
    """O chefão chamado no covil (`petlair.summon`) que está neste lugar nessa hora, ou None. É o mesmo chefão do evento,
    com a vida fixa pelo grau e uma hora no campo; quem estiver no lugar bate nele como no de evento."""
    # a Rainha da Reunião (a fase 2, `petreunion.descend`) é a linha do grau 0 sem dono: a Reunião a chama, ninguém gasta nada
    r = con.execute("SELECT slot, owner, tier, t0, t1, phase_n, phase_at, heads, open_at FROM pet_bosses WHERE place = ? AND (owner IS NOT NULL OR tier = 0)"
                    " AND t0 <= ? AND t1 > ? ORDER BY t0 DESC LIMIT 1", (place, at, at)).fetchone()
    if r is None:
        return None
    from . import petreunion, petsessions
    heads = json.loads(r["heads"]) if r["heads"] else None
    reunion = r["slot"] >= petreunion.QUEEN_BASE  # a Rainha da Reunião (a chamada avulsa pode guardar as cabeças escolhidas)
    spec = queen_spec(r["slot"], r["phase_n"] or 1, r["phase_at"] or r["t0"], at, heads, r["open_at"], reunion) if r["tier"] == 0 else BOSSES[place]  # o grau 0 é a Rainha das Doze
    power = petreunion.queen_power(r["slot"]) if reunion else petsessions.power_of(r["slot"])  # a da Reunião: a potência da sessão dela
    return {"slot": r["slot"], "place": place, "start": r["t0"], "end": r["t1"], "owner": r["owner"], "tier": r["tier"],
            "power": power, **spec}


def present(con: sqlite3.Connection, place: str, at: float) -> dict | None:
    """O chefão que está neste lugar nessa hora: o de evento, se for a vez dele aqui; senão, o chamado no covil."""
    boss = boss_at(at)
    if boss is not None and boss["place"] == place:
        called = called_at(con, place, at)  # o de evento que já caiu dá a vez ao chamado depois dele
        return called if called is not None and called["start"] >= (boss_life(con, boss)["done"] or math.inf) else boss
    return called_at(con, place, at)


def on_map(con: sqlite3.Connection, at: float) -> dict[str, dict]:
    """Os chefões vivos no campo agora, por lugar, para a miniatura no mapa: o de evento e os chamados no covil (a Rainha
    das Doze com a forma de agora). Quem já caiu sai do mapa."""
    out: dict[str, dict] = {}
    places = {r["place"] for r in con.execute("SELECT DISTINCT place FROM pet_bosses WHERE owner IS NOT NULL AND t0 <= ? AND t1 > ?", (at, at))}
    ev = boss_at(at)
    if ev is not None:
        places.add(ev["place"])
    settle(con, places, at)
    for place in places:
        boss = present(con, place, at)
        if boss is None:
            continue
        life = boss_life(con, boss)
        if life["done"] is not None and at >= life["done"]:
            continue
        out[place] = {"key": boss["key"], "label": boss["label"], "phase": phase(life), "ends_at": _iso(boss["end"]),
                      "called": boss.get("owner") is not None, "tier": boss.get("tier"),
                      "queen": BOSSES[queen_form(boss["slot"], boss["queen_phase"], boss.get("heads"))]["key"] if boss.get("queen") else None}
    return out


def fallen(con: sqlite3.Connection, boss: dict | None) -> bool:
    """Se o chefão já caiu (e não conta mais para fechar o lugar: o chamado, a trombeta e a sessão do painel passam)."""
    return boss is not None and boss_life(con, boss)["done"] is not None


def settle(con: sqlite3.Connection, places, at: float) -> None:
    """A queda de agora vai ao banco antes de ler o chefão destes lugares (`petlive.settle`): a rodada ao vivo em que ele já
    caiu fecha na hora, e ele sai do mapa e libera o lugar no mesmo segundo do prêmio."""
    from . import petlive
    for place in {p for p in places if p}:
        petlive.settle(con, place, at)


def boss_life(con: sqlite3.Connection, boss: dict) -> dict:
    """A vida que sobra do chefão (cheia, se ninguém bateu ainda) e se já caiu."""
    r = con.execute("SELECT hp, hp_max, done, sync_v FROM pet_bosses WHERE slot = ?", (boss["slot"],)).fetchone()
    full = event_hp(boss.get("place"))  # a vida cheia de quem ninguém bateu ainda (a do chefão dele)
    return {"hp": r["hp"] if r else full, "hp_max": r["hp_max"] if r else full, "done": r["done"] if r else None,
            "synced": boss.get("owner") is None and (not r or bool(r["sync_v"]))}


def phase(life: dict) -> int:
    """A fase do chefão de evento pela vida que sobra: 1 (inteiro), 2 (furioso, abaixo de dois terços) e 3 (ferido,
    abaixo de um terço)."""
    k = life["hp"] / max(1.0, life["hp_max"])
    return 1 if k > 2 / 3 else 2 if k > 1 / 3 else 3


def weakness(element: str | None, key: str, stage: int = 1) -> float:
    """O quanto o combo de um par de elementos machuca o chefão de evento: com o elemento que vence o dele, 50% a mais;
    dois do elemento dele, a metade; ferido (a última fase), 25% a mais em todos."""
    els, k = key.split("+"), 1.0
    if element in pet.WHEEL:
        if any(pet.edge(e, element) > 0 for e in els):
            k = 1.5
        elif all(e == element for e in els):
            k = .5
    return k * (1.25 if stage == 3 else 1.0)


def event_for(con: sqlite3.Connection, place: str, at: float) -> dict | None:
    """O chefão de evento que ataca de longe a defesa deste lugar nessa hora (a habilidade e a fase de agora), ou None."""
    boss = present(con, place, at)
    if boss is None:
        return None
    life = boss_life(con, boss)
    if life["done"] is not None and at >= life["done"]:
        return None
    aff = _boss_affixes(boss, life, at)
    fury = "furioso" in aff["keys"] and at >= (boss["start"] + boss["end"]) / 2
    out = {"skill": boss["skill"], "key": boss["key"], "phase": phase(life), "element": boss.get("element"), "fury": fury, "synced": life["synced"], "slot": boss["slot"]}
    if boss.get("immune"):
        out["immune"] = boss["immune"]
    if boss.get("arcane"):
        out["arcane"] = boss["arcane"]
    elif life["synced"] or boss.get("tier"):  # o golpe que tira vida, no nível da luta: o do evento ou o do grau chamado
        from . import petlair
        out |= boss_strike(boss["key"], None if life["synced"] else petlair.level(boss["tier"]))
    if out.get("arcane") and boss.get("power", 1.0) != 1.0:  # a potência da sessão do painel (petsessions): o golpe também
        out["arcane"] *= boss["power"]
    return out


def _boss_affixes(boss: dict, life: dict, at: float) -> dict:
    from . import petlair
    if life["synced"]:
        return petlair.roll_affixes(f"evento:{boss['slot']}")
    return _week(at)


def event_points(damage: float) -> float:
    return (damage / EVENT_REFERENCE) ** EVENT_EXPONENT


def free_points(damage: float) -> float:
    """Os pontos do chefão de evento pela parte de uma conta na luta solta (`petlive`, 07/12/2026): a mesma conta côncava do
    cerco ("o forte sola às vezes, o fraco precisa de companhia"), na escala da luta solta (`FREE_REFERENCE`, `FREE_EXPONENT`)."""
    return (damage / FREE_REFERENCE) ** FREE_EXPONENT if damage > 0 else 0.0


def _week(at: float) -> dict:
    from . import petlair  # o covil importa a defesa: aqui, só na hora
    return petlair.affixes(at)


def affix_k(aff: dict, by: dict | None, solo: float, element: str | None = None) -> tuple[dict | None, float]:
    """As mecânicas da semana no chefão (o de evento e o chamado, a mesma regra): o Blindado segura 40% do golpe e do poder,
    o Espelho devolve um quinto deles, o Curandeiro fecha um quarto de cada ferida e o Imune quase não sente o combo que
    tem o elemento da semana."""
    keys = aff["keys"]
    k = (.6 if "blindado" in keys else 1.0) * (.8 if "espelho" in keys else 1.0)
    heal = .75 if "curandeiro" in keys else 1.0
    if by and "imune" in keys and aff.get("element"):
        by = {key: v * (.25 if aff["element"] in key.split("+") else 1.0) for key, v in by.items()}
    if by:
        by = {key: v * heal for key, v in by.items()}
    return by, solo * k * heal


def boss_felt(boss: dict, stage: int, aff: dict, dmg: float, by: dict | None, solo: float) -> float:
    """O quanto o chefão sente uma rodada: o estouro de cada par pela fraqueza, o golpe e o poder pelo `SOLO_K`, com as
    mecânicas da semana (`aff`) e a imunidade da Rainha."""
    by, solo = affix_k(aff, by, solo)
    if by and boss.get("immune"):  # a Rainha das Doze: o combo com o elemento da forma de agora não pega
        by = {key: (0.0 if boss["immune"] in key.split("+") else v) for key, v in by.items()}
    if by:
        dmg = sum(v * weakness(boss.get("element"), key, stage) for key, v in by.items())
    elif "curandeiro" in aff["keys"]:  # sem o estouro de cada par, o combo inteiro sente a cura
        dmg *= .75
    return dmg + solo * SOLO_K * (1.25 if stage == 3 else 1.0)


def forecast(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float, extra: tuple = ()) -> float:
    """O quanto a vida do chefão cai por rodada (`LEVEL_TIME`) pela conta desta conta, com a sala do lugar do estado: a conta
    do fechamento da luta ao vivo sem gravar nada (`petlive.forecast`, a prévia do chamado). `extra` são os bichinhos que
    ainda não estão lá. Zero se não há chefão vivo no lugar ou ninguém acordado."""
    from . import petlive
    F = petlive.at(con, state["place"], now)
    if F is None or F["kind"] != "chefao":
        return 0.0
    return petlive.forecast(con, F, row, state, now, extra)


def _boss_hit(con: sqlite3.Connection, row: sqlite3.Row, place: str, dmg: float, combos: int, at: float, by: dict | None = None,
              solo: float = 0.0, own: dict | None = None, pace: float = 1.0, crowd_n: int | None = None) -> None:
    """Uma rodada no chefão do lugar, se ele estava lá nessa hora: os combos e, com o redutor `SOLO_K`, os golpes e os
    poderes (`solo`) tiram a vida (que é de todo mundo) e contam para a conta. Com `by` (o estouro de cada par de
    elementos), a fraqueza dele pesa. Quem bateu antes de ele cair recebe o prêmio, mesmo que a conta chegue depois.

    No periódico sincronizado, a parte individual vira pontos e desconta a mesma quantia da vida. No chamado e nos
    eventos legados a vida perde o dano que vem em `dmg`/`by`/`solo`: na luta ao vivo (`petlive`), a parte da conta, e a
    rodada soma as partes de todos uma vez só. O ritmo da rodada ajusta o resultado final."""
    boss = present(con, place, at)
    if boss is None:
        return
    life = boss_life(con, boss)
    stage = phase(life)
    aff = _boss_affixes(boss, life, at)

    def felt(dmg: float, by: dict | None, solo: float) -> float:
        return boss_felt(boss, stage, aff, dmg, by, solo)

    team = dmg = felt(dmg, by, solo)
    if team <= 0:
        return
    if own is not None:
        dmg = felt(own["combo"], own["by"] or None, own["solo"])
        combos = own["combos"]
    if life["synced"]:
        team = dmg = event_points(dmg) * crowd_k(crowd(con, place, at) if crowd_n is None else crowd_n)  # na luta ao vivo, a sala da rodada
    _boss_apply(con, row, boss, place, team * pace / boss.get("power", 1.0), dmg * pace, combos, at)  # a potência da sessão do painel (petsessions): a vida aguenta tantas vezes mais


def _boss_apply(con: sqlite3.Connection, row: sqlite3.Row, boss: dict, place: str, team: float, dmg: float, combos: int, at: float) -> None:
    """Grava uma conta no chefão: a parte dela (`dmg`, no placar do prêmio) e a vida que cai (`team`); a Rainha muda de
    fase, e a queda avisa quem bateu. Quem bate na mesma hora da queda ainda conta (a rodada da queda é de todos)."""
    called = boss.get("owner") is not None
    if not called:
        con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, sync_v, peak) VALUES (?, ?, ?, ?, ?, ?, 1, ?)"
                    " ON CONFLICT(slot) DO UPDATE SET peak = MAX(COALESCE(peak, 0), excluded.peak)",
                    (boss["slot"], place, event_hp(place), event_hp(place), _iso(boss["start"]), _iso(boss["end"]), team))
    done = con.execute("SELECT done FROM pet_bosses WHERE slot = ?", (boss["slot"],)).fetchone()["done"]
    if done is not None and at > done:  # na mesma hora da queda ainda conta: na luta ao vivo, a rodada da queda é de todos
        return
    con.execute("INSERT INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos) VALUES (?, ?, ?, ?, ?)"
                " ON CONFLICT(slot, user_id) DO UPDATE SET dmg = dmg + excluded.dmg, combos = combos + excluded.combos, pet_id = excluded.pet_id",
                (boss["slot"], row["user_id"], row["id"], dmg, combos))
    if done is None:
        con.execute("UPDATE pet_bosses SET hp = MAX(0, hp - ?) WHERE slot = ?", (team, boss["slot"]))
        if boss.get("queen"):  # a Rainha das Doze: perdeu um terço, entra na fase seguinte (outra forma, a imunidade de novo)
            n = phase(boss_life(con, boss))
            if n > boss["queen_phase"]:
                con.execute("UPDATE pet_bosses SET phase_n = ?, phase_at = ? WHERE slot = ?", (n, at, boss["slot"]))
        if con.execute("UPDATE pet_bosses SET done = ? WHERE slot = ? AND hp <= 0 AND done IS NULL", (at, boss["slot"])).rowcount:
            for hit in con.execute("SELECT user_id FROM pet_boss_hits WHERE slot = ?", (boss["slot"],)).fetchall():
                notify.add(con, hit["user_id"], "pet", f"{boss_the(boss, cap=True)} caiu {IN[place]}! O prêmio de quem bateu já vai para o baú do lugar.",
                           link="#/inicio/bichinho?aba=lugares")


def collect_boss(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """O prêmio dos chefões em que a conta bateu: pela parte do dano (moedas), mais a experiência, o bolo e o visual do
    chefão (o néctar saiu daqui em 17/11/2026: com tantos chefões, ele deixava de ser raro). O que foi embora sem cair
    só deixa a linha no diário."""
    # O grau seguinte pode cair antes de sair o prêmio anterior. Paga na ordem das quedas para o melhor grau subir na ordem certa.
    found = con.execute("SELECT h.*, b.place, b.done, b.hp, b.hp_max, b.ends_at, b.owner, b.tier FROM pet_boss_hits h JOIN pet_bosses b ON b.slot = h.slot"
                        " WHERE h.user_id = ? AND h.paid = 0 ORDER BY COALESCE(b.done, b.ends_at), h.slot DESC", (row["user_id"],)).fetchall()
    changed = False
    from . import petreunion
    for hit in found:
        if hit["slot"] >= petreunion.BASE:  # um irmão da Reunião dos Filhos: o prêmio dele (e o de quem bateu nos três)
            changed |= petreunion.settle(con, row, state, hit, now)
            continue
        label, where, there = BOSSES[hit["place"]]["label"], IN[hit["place"]], OF[hit["place"]]
        if hit["done"] is not None:
            if now < hit["done"] + BOSS_SETTLE:  # a queda sai no fechamento da rodada ao vivo, com a parte de todos já gravada
                continue
            total = con.execute("SELECT SUM(dmg) FROM pet_boss_hits WHERE slot = ?", (hit["slot"],)).fetchone()[0] or 1.0
            share = hit["dmg"] / total
            if hit["owner"] is not None:  # o chamado no covil: quem chamou leva o prêmio do grau; quem ajudou, os fragmentos pela parte dele
                from . import petlair
                if hit["owner"] == row["user_id"]:
                    pos, of = petchest.rank(con, hit["slot"], row["user_id"])
                    story = {"place_rank": pos, "of": of, "combos": hit["combos"]}
                    if hit["tier"] == 0:
                        petlair.settle_queen(con, row, state, hit["place"], share, now, story)
                    else:
                        petlair.settle(con, row, state, hit["place"], hit["tier"], share, now, story, slot=hit["slot"])
                elif hit["tier"] == 0:  # quem ajudou contra a Rainha das Doze: os fragmentos dela, pela parte do dano
                    frags = max(1, round(petlair.QUEEN_HELP * share))  # quem bateu ganha ao menos um
                    petgear.give(con, row["user_id"], "frag:rainha", frags)
                    dust = petlair.help_po(petlair.tier_at(petlair.QUEEN_LEVEL), share)  # o pó de quem ajudou, no grau do nível dela
                    petgear.give(con, row["user_id"], "po", dust, "rainha:ajuda")
                    got = [f"{frags} fragmentos dela", f"{dust} de pó de forja"]
                    rng = random.Random(zlib.crc32(f"rainha-ajuda:{row['user_id']}:{hit['slot']}".encode()))
                    if rng.random() < petlair.QUEEN_HELP_RELIC:
                        got.append(petlair.queen_relic(con, row["user_id"], rng, now))
                    pos, of = petchest.rank(con, hit["slot"], row["user_id"])
                    petchest.boss(con, row["user_id"], hit["place"], "covil", now, {
                        "boss": "rainha", "label": "Rainha das Doze", "queen": True, "helper": True, "share": round(share, 3), "place_rank": pos, "of": of,
                        "combos": hit["combos"], "mats": {"frag:rainha": frags, "po": dust}, "relics": got[2:]})
                    pet._event(con, row, "boss", f"A Rainha das Doze caiu {where}! {row['name']} ajudou ({round(share * 100)}% do dano) e ganhou "
                               f"{pet._names(got)}.", now)
                else:  # os fragmentos de quem ajudou: no grau novo sempre; no já vencido, só nos primeiros chamados do dia de quem chamou
                    frags = 3 + round(12 * share) if petlair.carries_frags(con, hit["slot"]) else 0
                    dust = petlair.help_po(hit["tier"], share) if frags else 0  # o pó de quem ajudou, no mesmo portão dos fragmentos
                    if frags:
                        petgear.give(con, row["user_id"], f"frag:{BOSSES[hit['place']]['key']}", frags)
                        petgear.give(con, row["user_id"], "po", dust, "covil:ajuda")
                    pos, of = petchest.rank(con, hit["slot"], row["user_id"])
                    petchest.boss(con, row["user_id"], hit["place"], "covil", now, {
                        "boss": BOSSES[hit["place"]]["key"], "label": label, "grade": hit["tier"], "helper": True, "share": round(share, 3), "place_rank": pos,
                        "of": of, "combos": hit["combos"], "mats": {f"frag:{BOSSES[hit['place']]['key']}": frags, "po": dust} if frags else {}})
                    pet._event(con, row, "boss", f"{boss_the(BOSSES[hit['place']], cap=True)} chamado caiu {where}! {row['name']} ajudou "
                               f"({round(share * 100)}% do dano)" + (f" e ganhou {frags} fragmentos da relíquia dele e {dust} de pó de forja." if frags else
                               f": num grau já vencido, os fragmentos saem nos {petlair.FRAG_CALLS} primeiros chamados do dia de quem chamou."), now)
                pet._event(con, row, "boss", petchronicle.boss_tale(con, hit["slot"], row["user_id"]), now, ref=f"relato:{hit['slot']}")
                con.execute("UPDATE pet_boss_hits SET paid = 1 WHERE slot = ? AND user_id = ?", (hit["slot"], row["user_id"]))
                changed = True
                continue
            coins, xp = 60 + round(240 * share), 60
            state["coins"] += coins
            petgear.flow(con, row["user_id"], "moedas", coins, "chefao_lugar")
            state["xp"] += xp
            state["items"]["bolo"] = state["items"].get("bolo", 0) + 1
            state["capsules"] = state.get("capsules", 0) + 1
            petgear.give(con, row["user_id"], "pedra", 1)  # a pedra de proteção da forja
            frags = 3 + round(12 * share)  # os fragmentos da relíquia dele (petlair), pela parte do dano
            petgear.give(con, row["user_id"], f"frag:{BOSSES[hit['place']]['key']}", frags)
            got = [f"{coins} moedas", f"+{xp} de experiência", "um bolo de festa", "uma cápsula da máquina do rancho", "uma pedra de proteção",
                   f"{frags} fragmentos da relíquia dele"]
            look = BOSS_LOOKS[hit["slot"] % len(BOSS_LOOKS)]
            fresh = petlook.give(con, row["user_id"], look, now)
            if fresh:
                got.append(f"o visual {petlook.LOOKS[look]['label'].lower()}")
            gear, dusted = [], []
            from . import petsessions
            if petsessions.horn_host(hit["slot"]) == row["user_id"]:  # quem tocou a Trombeta do Desafiante: um épico ou melhor
                home = BOSSES[hit["place"]].get("element")
                best = con.execute("SELECT MAX(best) FROM pet_defense WHERE user_id = ?", (row["user_id"],)).fetchone()[0] or 1
                rng = random.Random(zlib.crc32(f"trombeta:{row['user_id']}:{hit['slot']}".encode()))
                item = petgear.make(rng, max(1, best), 1, home if rng.random() < .5 else None, petgear.cap(pet.level_of(state["xp"]), now), petgear.favored(home))
                if item["rarity"] not in ("epico", "lendario"):
                    item["rarity"] = "epico"
                if (item_id := petgear.add(con, row["user_id"], item, f"trombeta:{hit['place']}:{hit['slot']}", now, state, lost=dusted)):
                    gear.append(item_id)
                    got.append(f"{petgear.name(item)} ({petgear.RARITIES[item['rarity']]['label'].lower()}, da trombeta)")
            pos, of = petchest.rank(con, hit["slot"], row["user_id"])
            petchest.boss(con, row["user_id"], hit["place"], "chefao", now, {
                "boss": BOSSES[hit["place"]]["key"], "label": label, "share": round(share, 3), "place_rank": pos, "of": of, "combos": hit["combos"],
                "coins": coins, "xp": xp, "items": {"bolo": 1}, "capsules": 1, "gear": gear, "dusted": dusted,
                "mats": {"pedra": 1, f"frag:{BOSSES[hit['place']]['key']}": frags}, "looks": [look] if fresh else []})
            pet._event(con, row, "boss", f"O {label} caiu {where}! {row['name']} ajudou com {plural_combos(hit['combos'])} "
                       f"({round(share * 100)}% do dano) e ganhou {pet._names(got)}.", now)
        elif now >= datetime.fromisoformat(hit["ends_at"]).timestamp():
            left = round(hit["hp"] / hit["hp_max"] * 100)
            if hit["owner"] is not None and hit["tier"] == 0:
                pet._event(con, row, "boss", f"A Rainha das Doze voltou a dormir {there}, com {left}% da vida: o time não a derrubou nas três horas.", now)
            elif hit["owner"] is not None:
                from . import petlair
                pet._event(con, row, "boss", f"{boss_the(BOSSES[hit['place']], cap=True)} foi embora {there} com {left}% da vida, no grau "
                           f"{petlair.roman(hit['tier'])}: o time não derrubou na hora dele.", now)
            else:
                pet._event(con, row, "boss", f"O {label} foi embora {there} com {left}% da vida: faltaram combos.", now)
        else:
            continue
        pet._event(con, row, "boss", petchronicle.boss_tale(con, hit["slot"], row["user_id"]), now, ref=f"relato:{hit['slot']}")
        con.execute("UPDATE pet_boss_hits SET paid = 1 WHERE slot = ? AND user_id = ?", (hit["slot"], row["user_id"]))
        changed = True
    petreunion.chronicle_support(con, row, now)
    return changed


def plural_combos(n: int) -> str:
    return f"{n} combo" if n == 1 else f"{n} combos"


def boss_view(con: sqlite3.Connection, now: float, user_id: int | None = None, here: tuple[str, float] | None = None,
              place: str | None = None) -> dict | None:
    """O chefão de agora para a página: onde, até quando, a vida, quem mais bateu e quanto a conta bateu. `here` é onde o
    bichinho de quem olha está e desde quando: se ele chegou tão perto da queda que a primeira rodada dele veio depois,
    a página explica por que ele não bateu. O chefão chamado no covil do lugar de quem olha vem no lugar do de evento de
    longe (é ele que está no campo), com `called`: o grau e de quem foi o chamado."""
    boss = boss_at(now)
    spot = here[0] if here else place  # onde o bichinho de quem olha está
    settle(con, (spot, boss["place"] if boss else None), now)
    mine_here = called_at(con, spot, now) if spot else None
    if mine_here is not None and (boss is None or boss["place"] != spot or fallen(con, boss)):
        boss = mine_here
    if boss is None:
        return None
    life = boss_life(con, boss)
    top = con.execute("SELECT h.dmg, h.combos, p.name FROM pet_boss_hits h LEFT JOIN pets p ON p.id = h.pet_id WHERE h.slot = ?"
                      " ORDER BY h.dmg DESC LIMIT 5", (boss["slot"],)).fetchall()
    mine = con.execute("SELECT dmg, combos FROM pet_boss_hits WHERE slot = ? AND user_id = ?", (boss["slot"], user_id)).fetchone() if user_id else None
    total = con.execute("SELECT SUM(dmg) FROM pet_boss_hits WHERE slot = ?", (boss["slot"],)).fetchone()[0] or 0.0
    down = life["done"] is not None
    late = None  # a defesa bate uma vez a cada LEVEL_TIME, contando da chegada: quem chega perto demais da queda não tem rodada com o chefão vivo
    if down and mine is None and here and here[0] == boss["place"] and here[1] + LEVEL_TIME >= life["done"]:
        late = {"arrived": _iso(here[1]), "first": _iso(here[1] + LEVEL_TIME), "fell": _iso(life["done"])}
    el = boss.get("element")
    mo = MOMENTS.get(boss["key"])
    return {"key": boss["key"], "skill": boss["skill"], "text": boss["text"], "event_text": EVENT_TEXT_BY.get(boss["key"], EVENT_TEXT[boss["skill"]]), "phase": phase(life),
            "event_affixes": _boss_affixes(boss, life, now) if life["synced"] else None,
            "strike": strike_text(boss) if not boss.get("queen") else None,
            "moment": {"label": mo["label"], "text": mo["text"], "answer": mo["answer"], "answer_label": ANSWERS[mo["answer"]],
                       "every": MOMENT_EVERY, "len": mo["len"]} if mo else None,
            "weak": [pet.ELEMENTS[k]["label"] for k in pet.WHEEL if el in pet.WHEEL and pet.edge(k, el) > 0],
            "resist": pet.ELEMENTS[el]["label"] if el in pet.WHEEL else None,
            "label": boss["label"], "art": boss.get("art", "o"), "element": boss["element"], "place": boss["place"], "place_label": pet.PLACES[boss["place"]]["label"],
            "where": IN[boss["place"]], "starts_at": _iso(boss["start"]), "ends_at": _iso(boss["end"]), "hp": life["hp"],
            "hp_max": life["hp_max"], "down": down, "total": total,  # a parte de cada um é do total: o excesso do golpe que derrubou também conta
            "prize_at": _iso(life["done"] + BOSS_SETTLE) if down else None, "settle": BOSS_SETTLE, "late": late,
            "top": [{"name": r["name"] or "?", "dmg": r["dmg"], "combos": r["combos"]} for r in top],
            "mine": {"dmg": mine["dmg"], "combos": mine["combos"]} if mine else None,
            "called": {"tier": boss["tier"], "roman": _roman(boss["tier"]) if boss["tier"] else None, "mine": boss["owner"] == user_id} if boss.get("owner") is not None else None,
            "queen": {"as": boss["as"], "phase": boss["queen_phase"], "element": pet.ELEMENTS[boss["form_element"]]["label"] if boss["form_element"] else None,  # a Gosmatriz, cabeça da Reunião, não tem elemento
                     "immune": pet.ELEMENTS[boss["immune"]]["label"] if boss["immune"] else None,
                     "until": _iso(boss["immune_until"]) if boss["immune_until"] else None,
                     # a cabeça nova (12/12/2026): presa no momento do filho até a resposta (no máximo até `until`), ou exposta
                     "head": {"state": "presa" if boss.get("presa") else "exposta", "answer": mo["answer"] if mo else None,
                              "answer_label": ANSWERS[mo["answer"]] if mo else None, "moment": mo["label"] if mo else None,
                              "end": moment_end(boss["key"]), "since": _iso(boss["phase_at"]) if boss.get("phase_at") else None,
                              "opened_at": _iso(boss["opened_at"]) if boss.get("opened_at") else None},
                     "heads": [BOSSES[p]["key"] for p in boss["heads"]], "reunion": boss.get("reunion", False)} if boss.get("queen") else None}  # as três cabeças do chamado, para o desenho (a da fase na frente, as outras atrás)


def _roman(n: int) -> str:
    from . import petlair
    return petlair.roman(n)


# a temporada (17/11/2026) saiu em 19/11/2026, sem nunca ter começado: o dono preferiu os objetivos ("os bichos já
# morrem, o jogador já vai resetar sozinho, cada um no seu tempo"). A defesa não zera, e a essência não existe mais. A
# coluna `season` e a tabela `pet_seasons` ficam no banco, paradas


def places() -> tuple[str, ...]:
    """Os lugares que têm defesa (e chefão de evento): todos menos a casa e o campo de treino."""
    return tuple(k for k in pet.PLACES if k in OF)


def load(con: sqlite3.Connection, user_id: int, place: str, now: float | None = None) -> dict:
    """A defesa da conta num lugar (`now` ficou da temporada, que saiu: a defesa nunca zera)."""
    row = con.execute("SELECT * FROM pet_defense WHERE user_id = ? AND place = ?", (user_id, place)).fetchone()
    if row is None:
        return {"user_id": user_id, "place": place, "level": 1, "best": 0, "since": None, "state": {}}
    return {"user_id": row["user_id"], "place": place, "level": row["level"], "best": row["best"], "since": row["since"],
            "state": json.loads(row["state"])}


def store(con: sqlite3.Connection, d: dict, now: float) -> None:
    con.execute("INSERT INTO pet_defense(user_id, place, level, best, since, state, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)"
                " ON CONFLICT(user_id, place) DO UPDATE SET level = excluded.level, best = excluded.best, since = excluded.since,"
                " state = excluded.state, updated_at = excluded.updated_at",
                (d["user_id"], d["place"], d["level"], d["best"], d["since"], json.dumps(d["state"]), _iso(now)))


def arrive(con: sqlite3.Connection, user_id: int, place: str, now: float, row: sqlite3.Row | None = None, state: dict | None = None) -> None:
    """O bichinho chegou num lugar: a defesa de lá começa a contar agora (o nível e o recorde ficam de antes). Com a luta
    ao vivo no lugar (`row` e `state` dele), ele entra na rodada de agora, no segundo seguinte."""
    if place in OF:
        d = load(con, user_id, place, now)
        d["since"] = now
        store(con, d, now)
    if row is not None and state is not None:
        from . import petlive
        petlive.join(con, row, state, place, now)


def leave(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> None:
    """O bichinho vai embora: a defesa de lá anda até agora e para, e ele sai da luta ao vivo de lá no segundo seguinte."""
    d, _ = advance(con, row, state, now)
    if d is not None:
        if d["state"].get("reinforcement"):
            from . import petcall
            petcall.finish_reinforcements(con, d, now, "quem chamou saiu da defesa")
        d["since"] = None
        store(con, d, now)
    from . import petlive
    petlive.leave(con, row, state["place"], now)


def trophy(con: sqlite3.Connection, fighters: list[dict], now: float) -> bool:
    """Se alguém do time é de uma conta com o troféu da Arena (o campeão de ontem, ele e quem defende junto, 24/11/2026,
    o dono). Não empilha."""
    holders = pet.arena_holders(con, now)
    return bool(holders) and any(f["user"] in holders for f in fighters)


def round_time(con: sqlite3.Connection, fighters: list[dict], now: float, ended: float | None = None) -> float:
    """O tempo de uma rodada para este time. Sem o troféu, `LEVEL_TIME`. Com ele, a rodada das levas acaba `TROPHY_PAUSE`
    depois do último monstrinho (`ended`, o "time" da simulação, que anda 1/`TROPHY_ROUND` mais depressa); sem `ended` (o
    chefão de evento), a rodada inteira em `TROPHY_ROUND`."""
    if not trophy(con, fighters, now):
        return LEVEL_TIME
    return LEVEL_TIME * TROPHY_ROUND if ended is None else min(LEVEL_TIME * TROPHY_ROUND, ended * TROPHY_ROUND + TROPHY_PAUSE)


def advance(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float,
            *, return_visitors: bool = True) -> tuple[dict | None, bool]:
    """Leva a defesa do lugar onde ele está até `now`: as rodadas que couberam desde a última conta (até `CAP`). Muda o
    estado do bichinho (as moedas, a comida, a experiência), e quem chama grava. Devolve a defesa (None no rancho) e se
    algo mudou no bichinho. As rodadas viram o boletim da hora no diário (`petreport`). É o tempo jogando: nada do que
    ela grava no diário leva a marca do token, mesmo quando a conta anda numa ação por token."""
    tally = petreport.Tally()
    with auth.idle():
        out = _advance(con, row, state, now, tally, return_visitors=return_visitors)
        tally.flush(con, row)
    return out


def _round_counts(res: dict) -> dict:
    """Os números de uma rodada das levas para o boletim: os monstrinhos (os abatidos e os que passaram ou ficaram de pé),
    as vidas que eles tiraram, as quedas (a do bichinho é a do posto 0) e os combos."""
    falls = res.get("falls_by") or [0]
    return {"rounds": 1, "won": int(res["passed"]), "lost": int(not res["passed"]), "monsters": res["kills"] + res["leaks"],
            "kills": res["kills"], "leaks": res["leaks"], "lives_lost": 0 if res["survival"] else res["lives_max"] - res["lives"],
            "falls": falls[0], "team_falls": sum(falls), "combos": sum(res["combos"].values())}


def _advance(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float, tally: petreport.Tally,
             *, return_visitors: bool = True) -> tuple[dict | None, bool]:
    """Desde 09/12/2026 a defesa é ao vivo (`petlive.waves`): a sala do lugar luta uma rodada a cada `LEVEL_TIME`, igual para
    todos, e o nível de cada conta anda no fechamento dela. Aqui a conta recebe o que as rodadas fechadas desde a última
    conta deixaram (até `CAP` para trás): o prêmio, o diário e o boletim. O chefão ao vivo no lugar pausa as levas."""
    place = state["place"]
    if place not in OF or state["dead"]:
        return None, False
    from . import petlive
    F = petlive.waves(place)
    with petmetrics.source("defesa"):
        petlive.ensure(con, F, now)  # fecha as rodadas que acabaram (o nível de cada conta anda lá), antes de ler o daqui
    d = load(con, row["user_id"], place, now)
    if state.get("trip") or "goal" in (state.get("called") or {}):  # em expedição ou reforçando a defesa de outra conta
        return d, False
    if d["since"] is None:
        d["since"] = now
        store(con, d, now)
        return d, False
    d["since"] = max(d["since"], now - CAP)
    group = d["state"].get("reinforcement")
    changed = False
    cursor = d["since"]
    with petmetrics.source("defesa"):
        while cursor < now:
            live = petlive.at(con, place, cursor)  # a luta do chefão (a Reunião, o evento, o chamado, a Rainha): as levas param
            if live:
                got = petlive.passed(con, live, cursor, now)
                if got is None or got[0] <= cursor:
                    break
                cursor, result = got
                if result is not None:
                    changed |= petlive.credit(con, row, state, d, live, result, cursor, tally)
                continue
            got = petlive.passed(con, F, cursor, now)
            if got is None or got[0] <= cursor:
                break
            cursor, result = got
            if result is not None and result.get("waves"):
                changed |= petlive.credit_waves(con, row, state, d, F, result, cursor, tally)
    d["since"] = cursor
    fresh = load(con, row["user_id"], place, now)  # o nível e o muro são do fechamento: ficam os de lá
    d["level"], d["best"] = fresh["level"], fresh["best"]
    for k in ("fail", "fail_time", "fail_res"):
        if k in fresh["state"]:
            d["state"][k] = fresh["state"][k]
        else:
            d["state"].pop(k, None)
    if return_visitors and group and (d["best"] >= group["goal"] or now >= group["end"]):
        from . import petcall
        reason = f"a equipe venceu o nível {group['goal']}" if d["best"] >= group["goal"] else "o tempo do reforço acabou"
        petcall.finish_reinforcements(con, d, now, reason)
    store(con, d, now)
    return d, changed


def _measure(con: sqlite3.Connection, row: sqlite3.Row, place: str, level: int, fighters: list[dict], res: dict, at: float,
             ev: dict | None = None) -> None:
    """A rodada com chefão vira uma linha de `pet_fights` (petmetrics), para calibrar: o chefão do lugar na defesa, ou a
    rodada do time contra o chefão de evento, o chamado e a Rainha (o que ele fez e o que o time tirou, com o redutor)."""
    for b in res.get("bosses") or []:
        team = petmetrics.team_of(fighters)
        if ev is None:
            petmetrics.fight(con, "defesa", place, b["kind"], level, row["user_id"], row["id"], res["passed"], b["alive"], b["hp"],
                             b | {"team": team, "lives": res["lives"], "lives_max": res["lives_max"], "survival": res["survival"], "fort": res["fort"]}, at)
            continue
        boss = present(con, place, at) or {}
        ctx = "rainha" if ev.get("arcane") else "chamado" if boss.get("owner") is not None else "evento"
        petmetrics.fight(con, ctx, place, "rainha" if ctx == "rainha" else ev.get("key") or b["kind"], boss["tier"] if boss.get("tier") is not None else level, row["user_id"], row["id"],
                         None, b["alive"], None, b | {"team": team, "phase": ev.get("phase"), "fury": bool(ev.get("fury")), "immune": ev.get("immune"),
                                                     "solo": res["solo_dmg"], "combo": res["combo_dmg"], "combo_by": res["combo_by"],
                                                     "combos": sum(res["combos"].values()), "moments": len(res["moments"]),
                                                     "slot": boss.get("slot")}, at)


def _combos(con: sqlite3.Connection, row: sqlite3.Row, state: dict, fighters: list[dict], res: dict, place: str, at: float) -> None:
    """Os combos da rodada: a conta de cada tipo no bichinho e, no primeiro de cada um, a linha no diário (com quem ele
    fez). A conta é só dele: a defesa de um nunca grava no bichinho do outro."""
    if not res["combos"]:
        return
    seen = state.setdefault("combos", {})
    names = {f["pet"]: f["name"] for f in fighters}
    bonds = state.setdefault("bonds", {})
    for mate, n in sorted(res.get("mates", {}).items()):  # o laço com quem fez combo junto
        tie = bonds.setdefault(str(mate), {"name": names.get(mate, "?"), "combos": 0})
        before = pet.bond_level(tie["combos"])
        tie.update(name=names.get(mate, tie["name"]), combos=tie["combos"] + n)
        after = pet.bond_level(tie["combos"])
        if after > before:
            pet._event(con, row, "bond", f"{row['name']} e {tie['name']} agora são {pet.bond_label(after).lower()}: o combo dos dois sai mais forte.", at)
    for key, n in sorted(res["combos"].items()):
        if key not in seen:
            who = [names[p] for p in res["combo_pets"].get(key, []) if p in names] or [row["name"]]
            label = petpower.combo(*key.split("+"))["label"]
            pet._event(con, row, "combo", f"{pet._names(who)} fizeram juntos o combo {label} pela primeira vez, na defesa {OF[place]}.", at)
        seen[key] = seen.get(key, 0) + n


def _lost(lost: list) -> dict:
    """O que virou pó com o baú cheio, para o boletim da hora: quantos e os primeiros (o texto diz "e mais N")."""
    return {"scrapped": len(lost), "dusted": lost[:petreport.LOST_KEEP]} if lost else {}


def _away(d: dict) -> dict:
    return d["state"].setdefault("away", {"levels": 0, "coins": 0, "items": {}, "gear": [], "capsules": 0})


def _reward(con: sqlite3.Connection, row: sqlite3.Row, state: dict, d: dict, fighters: list[dict], at: float,
            lost: list | None = None) -> None:
    """O que um nível novo rende: moedas, às vezes a comida do lugar (e a rara), às vezes equipamento do nível dele. O
    chefão sempre dá equipamento e comida rara. Quem ajudou ganha o crédito (uma moeda por nível, quando o dono dele olhar)."""
    level, place = d["level"], d["place"]
    rng = random.Random(zlib.crc32(f"premio:{row['user_id']}:{place}:{level}".encode()))
    away = _away(d)
    worth = level + REGIONS.get(place, {}).get("start", 0)  # na fronteira, o nível rende como o de tantos acima
    coins = 1 + min(worth, COIN_TOP) // 10  # a moeda por nível para de crescer no `COIN_TOP` (a fonte não cresce sem fim)
    state["coins"] += coins
    petgear.flow(con, row["user_id"], "moedas", coins, "defesa")
    away["coins"] += coins
    away["levels"] += 1
    chest: dict = {"coins": coins, "items": {}, "gear": [], "capsules": 0, "mats": {}, "dusted": []}  # o que entra no caixote do lugar (petchest)
    deeds = state.setdefault("deeds", {})  # o recorde dele (a medalha no peito)
    deeds["defense"] = max(deeds.get("defense", 0), level)
    boss = level % 10 == 0
    home = pet.PLACES[place].get("element")
    got: Counter = Counter()
    if rng.random() < FOOD_DROP:
        got[pet.PLACES[place].get("item", "biscoito")] += 1
    if boss or rng.random() < RARE_DROP:
        got[pet.RARE_OF[home or rng.choice(pet.WHEEL)]] += 1
    if boss and rng.random() < CAKE_BOSS:
        got["bolo"] += 1
    for key, n in got.items():
        state["items"][key] = state["items"].get(key, 0) + n
        away["items"][key] = away["items"].get(key, 0) + n
        chest["items"][key] = chest["items"].get(key, 0) + n
    state["xp"] += pet.XP["defesa"]
    if boss or rng.random() < GEAR_DROP:
        item = petgear.make(rng, worth, 1 if boss else 0, home if rng.random() < .5 else None, petgear.cap(pet.level_of(state["xp"]), at),
                            petgear.favored(home))
        if boss:  # a garantia: tantos chefões sem épico, e o próximo é épico
            petgear.pity(con, row["user_id"], item)
        # o baú cheio: o que virou pó (o novo ou o guardado que saiu para ele) vai no caixote e no boletim da hora, pelo nome
        # (a sugestão #49 da caixa; antes, uma linha no diário por item raro, e o comum e o guardado sumiam calados)
        item_id = petgear.add(con, row["user_id"], item, f"defesa:{place}:{level}:{'chefao' if boss else 'subida'}", at, state, lost=chest["dusted"])
        if lost is not None:
            lost.extend(chest["dusted"])
        if item_id:
            away["gear"].append(item_id)
            chest["gear"].append(item_id)
            if item["rarity"] in ("epico", "lendario"):
                label = petgear.RARITIES[item["rarity"]]["label"].lower()
                notify.add(con, row["user_id"], "pet", f"A defesa {OF[place]} rendeu um item {label}: {petgear.name(item)}.",
                           link="#/inicio/bichinho")
                pet._event(con, row, "gear", f"A defesa {OF[place]} rendeu um item {label}: {petgear.name(item)} (nível {level}).", at)
    if rng.random() < (ACAI_BOSS if boss else BOOST_DROP):  # o pique: o idle ajuda a treinar
        key = "acai" if boss else "guarana"
        state["items"][key] = state["items"].get(key, 0) + 1
        away["items"][key] = away["items"].get(key, 0) + 1
        chest["items"][key] = chest["items"].get(key, 0) + 1
    if boss and random.Random(zlib.crc32(f"capsula:{row['user_id']}:{place}:{level}".encode())).random() < CAPSULE_BOSS:
        state["capsules"] = state.get("capsules", 0) + 1  # uma cápsula da máquina do rancho
        away["capsules"] = away.get("capsules", 0) + 1
        chest["capsules"] += 1
    if boss and level % NECTAR_EVERY == 0 and level > d["best"] and rng.random() < NECTAR_BOSS:  # o recorde da temporada
        petgear.give(con, row["user_id"], "nectar", 1)  # o néctar fica na conta
        chest["mats"]["nectar"] = 1
        pet._event(con, row, "gear", f"O chefão do nível {level} {OF[place]} deixou um néctar dourado. Ele fica guardado na conta.", at)
    if boss and rng.random() < STONE_BOSS:  # a pedra de proteção da forja: rara, só nos chefões
        petgear.give(con, row["user_id"], "pedra", 1)
        chest["mats"]["pedra"] = 1
        pet._event(con, row, "gear", f"O chefão do nível {level} {OF[place]} deixou uma pedra de proteção (segura o item na forja).", at)
    petchest.defense(con, row["user_id"], place, at, level=level, best=d["best"], **chest)  # o chefão vencido vai no boletim da hora (petreport)
    day = datetime.fromtimestamp(at).date().isoformat()
    for f in fighters[1:]:
        con.execute("INSERT INTO pet_assists(helper_pet, helper_user, owner_user, place, day, levels) VALUES (?, ?, ?, ?, ?, 1)"
                    " ON CONFLICT(helper_pet, owner_user, place, day) DO UPDATE SET levels = levels + 1",
                    (f["pet"], f["user"], row["user_id"], place, day))


def _farm(con: sqlite3.Connection, row: sqlite3.Row, state: dict, d: dict, rounds: int, at: float, lost: list | None = None) -> bool:
    """Segurando o último nível que passou: a cada `FARM_EVERY` rodadas, um pouco de moedas e uma chance pequena de
    equipamento daquele nível."""
    st = d["state"]
    st["farm"] = st.get("farm", 0) + rounds
    paid = False
    while st["farm"] >= FARM_EVERY and d["best"] > 0:
        st["farm"] -= FARM_EVERY
        st["farmed"] = st.get("farmed", 0) + 1
        coins = round((1 + min(d["best"], COIN_TOP) // 20) * (1.2 if state.get("style") == "equilibrado" else 1))  # o sereno rende mais segurando
        state["coins"] += coins
        petgear.flow(con, row["user_id"], "moedas", coins, "defesa")
        _away(d)["coins"] += coins
        petchest.defense(con, row["user_id"], d["place"], at, coins=coins, held=1)
        rng = random.Random(zlib.crc32(f"segura:{row['user_id']}:{d['place']}:{st['farmed']}".encode()))
        top = petgear.cap(pet.level_of(state["xp"]), at)
        if rng.random() < (FARM_GEAR_CAP if top else FARM_GEAR):
            worth = d["best"] + (REGIONS.get(d["place"], {}).get("start", 0) if top else 0)  # na fronteira, como o chefão de lá
            home = pet.PLACES[d["place"]].get("element")
            item = petgear.make(rng, worth, 0, home if rng.random() < .5 else None, top, petgear.favored(home))
            if top:
                petgear.pity(con, row["user_id"], item)
            gone: list = []
            if (item_id := petgear.add(con, row["user_id"], item, f"defesa:{d['place']}:{d['best']}:muro", at, state, lost=gone)):
                _away(d)["gear"].append(item_id)
            petchest.defense(con, row["user_id"], d["place"], at, gear=[item_id] if item_id else [], dusted=gone)
            if lost is not None:
                lost.extend(gone)
        paid = True
    return paid


def holding(con: sqlite3.Connection, user_id: int, place: str, now: float | None = None) -> bool:
    """Se a defesa do lugar está parada no muro (o time de agora não passa do nível)."""
    d = load(con, user_id, place, now)
    return d["state"].get("fail", [None])[0] == d["level"]


def collect(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """A ajuda que o bichinho deu na defesa de outras contas vira moedas (uma por nível), com uma linha no diário."""
    found = con.execute("SELECT * FROM pet_assists WHERE helper_pet = ? AND MIN(levels, ?) > paid", (row["id"], ASSIST_DAY)).fetchall()
    people: dict = {}
    me = auth.get_user(con, row["user_id"]) if found else None
    seen = feed.visible(con, me) if me else set()  # na sala de todos, a ajuda também vai para quem a conta não vê: sem o nome dele
    for a in found:
        n = min(a["levels"], ASSIST_DAY) - a["paid"]  # até ASSIST_DAY por dia em cada lugar de cada amigo
        state["coins"] += n
        petgear.flow(con, row["user_id"], "moedas", n, "ajuda")
        con.execute("UPDATE pet_assists SET paid = MIN(levels, ?) WHERE helper_pet = ? AND owner_user = ? AND place = ? AND day = ?",
                    (ASSIST_DAY, a["helper_pet"], a["owner_user"], a["place"], a["day"]))
        who = feed._person(con, a["owner_user"], people) if a["owner_user"] in seen else {}
        name = f"@{who['handle']}" if who.get("handle") else who.get("name") or "alguém"
        pet._event(con, row, "assist", f"{row['name']} ajudou {name} a passar {n} níve{'is' if n != 1 else 'l'} na defesa "
                   f"{OF.get(a['place'], '')}: +{n} moeda{'s' if n != 1 else ''}.", now, ref=f"{a['owner_user']}:{a['place']}:{a['day']}:{a['levels']}")
    return bool(found)


# --- a tela ---------------------------------------------------------------------------------------

def records(con: sqlite3.Connection, user_id: int, now: float | None = None) -> dict[str, dict]:
    """O nível, o recorde e os resgates de cada lugar."""
    return {r["place"]: {"best": r["best"], "level": r["level"], "milestones": milestones(r["place"], r)}
            for r in con.execute("SELECT place, best, level, milestones FROM pet_defense WHERE user_id = ?", (user_id,))}


def milestones(place: str, record: sqlite3.Row | None = None) -> list[dict]:
    """Os três espaços de recompensa. O recorde conta os níveis vencidos, inclusive os de antes dos resgates."""
    if place not in OF or place not in petgear.SETS:
        return []
    claimed = json.loads(record["milestones"]) if record else []
    best = record["best"] if record else 0
    return [{"level": level, "claimed": level in claimed, "unlocked": best >= level} for level in MILESTONES]


def claim_milestone(con: sqlite3.Connection, user_id: int, place: str, level: int, now: float) -> dict:
    """Sorteia a peça do conjunto no nível do marco e grava o resgate junto com a entrega."""
    if place not in OF or place not in petgear.SETS or level not in MILESTONES:
        raise ValueError("Escolha um dos três prêmios da defesa de um lugar.")
    with con:
        con.execute("BEGIN IMMEDIATE")  # trava a escrita antes de conferir o baú e o resgate
        record = con.execute("SELECT best, milestones FROM pet_defense WHERE user_id = ? AND place = ?",
                             (user_id, place)).fetchone()
        slots = milestones(place, record)
        slot = next(s for s in slots if s["level"] == level)
        if not slot["unlocked"]:
            raise ValueError(f"Vença o nível {level} da defesa para liberar este prêmio.")
        if slot["claimed"]:
            raise ValueError("Você já resgatou este prêmio da defesa.")
        if petgear.full(con, user_id):
            raise ValueError("O baú está cheio. Libere um espaço para resgatar o prêmio da defesa.")
        rng = random.Random(f"marco:{user_id}:{place}:{level}")
        item = petgear.uniquify(petgear.make(rng, level) | {"rarity": "lendario"})
        item_id = petgear.add(con, user_id, item, f"defesa:{place}:{level}:marco", now)
        gear = petgear.describe(petgear.own(con, user_id, item_id))
        slot["claimed"] = True
        con.execute("UPDATE pet_defense SET milestones = ? WHERE user_id = ? AND place = ?",
                    (json.dumps([s["level"] for s in slots if s["claimed"]]), user_id, place))
    return {"gear": gear, "milestones": slots}


def bestiary(level: int, place: str = "praca") -> list[dict]:
    """Os monstrinhos que já aparecem até este nível, os que vêm logo depois e o chefão do lugar."""
    region = REGIONS.get(place)
    out = [{"key": species(place, k), "label": species_label(species(place, k)), "text": m["text"], "from": m["from"], "seen": level >= m["from"]}
           for k, m in MONSTERS.items() if (m.get("region") == place if region else not m.get("region"))]
    boss = BOSSES.get(place, BOSSES["praca"])
    out.append({"key": boss["key"], "label": boss["label"], "text": f"{boss['text']} Vem a cada dez níveis e vale {BOSS_LIVES} vidas.",
                "from": 10, "seen": level >= 10, "boss": True})
    out += [{"key": k, "label": f"Leva {m['label']}", "text": _MOD_TEXT[k], "from": m["from"], "seen": level >= m["from"], "mod": True}
            for k, m in MODS.items()]
    if place not in FORTS:
        start = PROTECTED[-1][0]
        out.append({"key": "protegido", "label": "Leva protegida", "text": _MOD_TEXT["protegido"], "from": start,
                    "seen": level >= start, "mod": True})
    return out


_MOD_TEXT = {"veloz": "Um terço mais rápida.", "blindado": "Casca mais grossa.", "gigante": "O dobro de vida, mais devagar.",
             "esquivo": "Desvia mais.", "furioso": "Nada a deixa lenta.",
             "protegido": "Uns não sentem o próprio elemento; o combo com um amigo passa."}


def view(con: sqlite3.Connection, user: auth.User, now: float) -> dict:
    """A defesa de onde o bichinho de quem entrou está: o nível, o recorde, o time, o que rendeu enquanto a pessoa
    estava fora e a rodada de agora, para a página reprisar (`replay`, que começou em `replay_since`)."""
    found = pet._living(con, user.id, now)
    if found is None:
        return {"defense": None, "records": records(con, user.id, now)}
    row, state = found
    from . import petcall
    with con, petmetrics.source("defesa"):  # o que a defesa rendeu entra no fluxo como dela (o gatilho anota na gravação)
        if pet._plaza_changed(con, row):
            return view(con, user, now)
        before = pet.stage_of(state["xp"])[0]
        returned = "goal" in (state.get("called") or {}) and petcall.home(con, row, state, now)
        d, changed = advance(con, row, state, now)
        changed |= returned
        changed |= collect(con, row, state, now)
        away = d["state"].pop("away", None) if d else None
        if d and away:
            store(con, d, now)
        if changed:
            pet._grow(con, row, state, before, now)
            pet._save(con, row, state, now)
    if d is None:
        return {"defense": None, "records": records(con, user.id, now)}
    visitors = petcall.reinforcements(con, d, now)
    fighters = team(con, row, state, now, reinforcement=bool(visitors))
    T = round_time(con, fighters, now)
    holders = pet.arena_holders(con, now)
    from . import petlive, petreunion
    petlive.settle(con, d["place"], now)  # o chefão que já caiu nesta rodada sai agora, e a cena volta às levas
    F = petlive.fight_at(con, d["place"], now)
    with con:  # abrir a rodada grava a sala dela
        live = petlive.scene(con, F, now) if F else None  # a luta ao vivo: a rodada de todos, com as ações até agora
    waves = bool(live) and F["kind"] == "levas"  # as levas da defesa (a sala de todos)
    room_level = (live["args"].get("level") if live["args"].get("level") is not None else live["args"].get("show")) if waves else None
    shown = room_level if room_level is not None else d["level"]  # o nível que a cena mostra: o da sala
    rv = F["rv"] if live and F["kind"] == "reuniao" else None
    ev = event_for(con, d["place"], now) if live and F["kind"] == "chefao" else None
    meter = None
    if live:
        fighters = [dict(m, owner=m["pet"] == row["id"], awake=True, bro=live["aims"][i] if "aims" in live else None, slow=m.get("slow", 0.0),
                         power=m.get("power", 0.0)) for i, m in enumerate(live["members"])]
        free = bool(live["args"].get("free"))
        if rv or free:  # a luta solta: a sala contra os três (a Reunião) ou contra o chefão de evento, com o irmão de cada um agora
            if free:
                replay, meter = petlive.free_view(F, live)
            else:
                replay = dict(live["res"]["replay"])
            replay["pets"] = [{"pet": m["pet"], "bro": live["aims"][i], "auto": live["args"]["auto"][i]} for i, m in enumerate(live["members"])]
        elif waves:
            replay = {k: v for k, v in live["res"].items() if k not in ("impacts", "impacts_all", "by_post")}
            if live["res"].get("held") and "tracks" not in live["res"]:  # o lugar vazio (ou o chefão chegando): a cena fica parada até a próxima rodada
                replay = {"held": True, "level": room_level, "tracks": [], "time": 0.0, "passed": False, "lives": 0, "lives_max": 0}
        else:
            replay = {k: v for k, v in live["res"].items() if k not in ("impacts", "impacts_all", "by_post")}
            meter = petlive.meter(con, F, live)
        T, pace = live["length"], 1.0
        replay_since, replay_pace = live["t0"], 1.0
    else:
        replay = simulate(d["place"], d["level"], fighters, record=True)
        if trophy(con, fighters, now):  # com o troféu, a próxima leva vem logo depois que esta acaba
            T, pace = round_time(con, fighters, now, replay["time"]), 1 / TROPHY_ROUND
        else:
            pace = LEVEL_TIME / T
        replay_since, replay_pace = d["since"], pace
    people: dict = {}
    gear = [petgear.describe(r) for r in con.execute(f"SELECT * FROM pet_gear WHERE id IN ({','.join('?' * len(away['gear']))})",
                                                      away["gear"]).fetchall()] if away and away["gear"] else []
    from . import petintent
    intent_blocked = bool((live and not waves) or "goal" in (state.get("called") or {}) or state.get("trip") or pet.asleep(state, now) or any(f["user"] in holders for f in fighters))
    intent = petintent.offer(con, user.id, d, fighters, replay, intent_blocked, now)
    out = {"defense": {
        "intent_offer": intent,
        "reinforcement": {"goal": d["state"]["reinforcement"]["goal"], "until": _iso(d["state"]["reinforcement"]["end"]),
                          "pets": [r["id"] for r, _ in visitors]} if visitors else None,
        "place": d["place"], "place_label": pet.PLACES[d["place"]]["label"], "level": d["level"], "best": d["best"],
        "room": {"level": room_level, "mine": d["level"], "walled": bool(live["args"].get("users", {}).get(str(user.id), {}).get("walled")),
                 "accounts": len(live["args"].get("users", {}))} if waves else None,
        "special": None if ev or rv else special(shown), "next_special": next_special(shown, bool(ev or rv)), "grade": grade_view(shown),
        "since": d["since"], "now": now, "round": T, "pace": pace, "replay_since": replay_since, "replay_pace": replay_pace,
        "trophy": sorted({f["name"] for f in fighters if f["user"] in holders}), "holding": d["state"].get("fail", [None])[0] == d["level"], "siege": ev is not None or rv is not None,
        # o porquê do muro (11/12/2026, a sugestão #57): a última tentativa do nível da conta, guardada no fechamento da sala
        "wall": {k: v for k, v in d["state"]["fail_res"].items() if k != "pets"} | {"level": d["level"], "retry": WALL_RETRY}
        if d["state"].get("fail", [None])[0] == d["level"] and d["state"].get("fail_res") else None,
        "reunion": petreunion.view(con, user.id, now) if rv else None,
        "solo_k": SOLO_K, "boss_meter": meter,
        "boss_round": shown % 10 == 0, "boss_name": BOSSES.get(d["place"], BOSSES["praca"])["label"], "log": d["state"].get("log", []),
        "fort": d["place"] in FORTS, "survival": d["place"] in SURVIVAL, "map_type": map_type(d["place"]),
        # a arrumação (`set_post`): os postos do lugar, com quem está em cada um; só nas levas dos lugares com posto
        "arrange": has_posts(d["place"]) and not ev and not rv,
        "posts": [{"slot": k, "at": post_at(d["place"], k), "pet": next((f["pet"] for i, f in enumerate(fighters[:len(SLOTS)]) if f.get("post", i) == k), None)}
                  for k in range(len(SLOTS))] if has_posts(d["place"]) and not ev and not rv else [],
        "team": [{"pet": f["pet"], "name": f["name"], "owner": feed._person(con, f["user"], people), "slot": f.get("post", i),
                  "at": list(survival_start(i)) if d["place"] in SURVIVAL else post_at(d["place"], f.get("post", i)) if d["place"] in FORTS
                  else siege_post(i)[0] if ev or rv else post_at(d["place"], f.get("post", i)),
                  "row": siege_post(i)[1] if (ev or rv) and d["place"] not in SURVIVAL else 0,
                  "bro": f.get("bro"),
                  "mine": f["owner"], "awake": f["awake"], "element": f["element"], "dmg": round(f["dmg"], 1), "rate": f["rate"],
                  "reach": f["reach"], "slow": f["slow"], "power": f["power"], "power_label": petpower.power(f["element"])["label"],
                  "mood": f.get("mood"), "trophy": f["user"] in holders}
                 for i, f in enumerate(fighters)],
        "replay": replay, "path": PATH, "boss": boss_view(con, now, user.id, place=d["place"]),
        "away": {"levels": away["levels"], "coins": away["coins"],
                 "items": [{"key": k, "label": pet.ITEMS[k]["label"], "n": n} for k, n in away["items"].items()],
                 "capsules": away.get("capsules", 0),
                 "gear": gear} if away and (away["levels"] or away["coins"] or away["gear"] or away.get("capsules")) else None,
        "bestiary": bestiary(shown, d["place"]),
    }, "records": records(con, user.id, now)}
    if rv:
        command = live["command"]
        elapsed = now - live["t0"]
        for b in live["res"]["bros"]:
            if b["down"] is not None and b["down"] <= elapsed:
                out["defense"]["reunion"]["bros"][b["k"]]["down"] = True
        out["defense"]["reunion"]["command"] = ({"role": command["role"], "mine": command["by"] == user.id} if command else None)
        out["defense"]["reunion"]["command_have"] = petgear.mats(con, user.id).get(petlive.COMMAND_ITEM, 0)
    if live:  # a luta de todos: quem a conta não vê aparece sem nome, e cada um diz quando entrou e saiu da rodada
        visible = (feed.visible(con, user) if user.id else set()) | {user.id}
        out["defense"]["live"] = {"fight": F["key"], "ver": petlive.version(d["place"])}
        for i, (e, m) in enumerate(zip(out["defense"]["team"], live["members"])):
            if m["user"] not in visible:
                e.update(name="", owner=None, anon=True, look=petlive.look(con, m["pet"], now))
            if i in live["joins"]:
                e["join"] = live["joins"][i]
            if i in live["leaves"]:
                e["leave"] = live["leaves"][i]
    return out


def set_post(con: sqlite3.Connection, user_id: int, pet_id: int | None, slot: int, now: float) -> dict:
    """Arruma o time da conta no lugar onde o bichinho dela está (02/12/2026, o dono: "seleciona o personagem e seleciona o
    local, ou quando não tem nenhum selecionando é o próprio que vai"): leva `pet_id` (o próprio, sem ele) para o posto
    `slot`. Quem estava lá troca com ele. As rodadas que já acabaram ficam como foram; a que está passando e as próximas
    saem com o time arrumado. Guarda no estado da defesa da conta, por lugar."""
    found = pet._living(con, user_id, now)
    if found is None:
        raise LookupError("Você não tem um bichinho vivo para arrumar na defesa.")
    row, state = found
    place = state["place"]
    if not has_posts(place):
        raise ValueError("Este lugar não tem postos: aqui o time luta junto no meio.")
    if not isinstance(slot, int) or not 0 <= slot < len(SLOTS):
        raise ValueError(f"Escolha um dos {len(SLOTS)} postos do lugar.")
    with con:
        before = pet.stage_of(state["xp"])[0]
        _, changed = advance(con, row, state, now)  # fecha as rodadas que já acabaram com o time de antes
        if changed:
            pet._grow(con, row, state, before, now)
            pet._save(con, row, state, now)
        fighters = team(con, row, state, now)[:len(SLOTS)]
        pets = [f["pet"] for f in fighters]
        who = row["id"] if pet_id is None else pet_id
        if who not in pets:
            raise LookupError("Esse bichinho não está no seu time neste lugar.")
        slots = [f.get("post", i) for i, f in enumerate(fighters)]
        j = pets.index(who)
        if slot in slots:  # quem estava no posto vai para o lugar de onde o outro saiu
            slots[slots.index(slot)] = slots[j]
        slots[j] = slot
        d = load(con, user_id, place, now)
        d["state"]["posts"] = {str(p): s for p, s in zip(pets, slots)}
        d["state"].pop("fail", None)  # o time novo tenta de novo o nível do muro (na sala, vale a arrumação da conta que dá o nível)
        store(con, d, now)
        from . import petlive
        petlive.refresh(con, place, now)  # a rodada que está passando já sai com o time arrumado
    return {"pet": who, "slot": slot, "place": place}


def forget(con: sqlite3.Connection, user_id: int) -> None:
    con.execute("DELETE FROM pet_defense WHERE user_id = ?", (user_id,))
    con.execute("DELETE FROM pet_seasons WHERE user_id = ?", (user_id,))
    con.execute("DELETE FROM pet_boss_hits WHERE user_id = ?", (user_id,))
    con.execute("DELETE FROM pet_bosses WHERE owner = ?", (user_id,))  # os chefões que a conta chamou no covil
    con.execute("DELETE FROM pet_reunion WHERE user_id = ?", (user_id,))  # o foco e o prêmio da Reunião dos Filhos
    con.execute("DELETE FROM pet_assists WHERE ? IN (helper_user, owner_user)", (user_id,))
