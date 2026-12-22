"""O bichinho: um bicho virtual de 8 bits por conta, que nasce de uma pipeline, cresce com o cuidado e o treino, reage
às pipelines da pessoa, passeia por lugares onde encontra os bichinhos dos outros e, sem cuidado, morre.

- **Nascer:** de uma pipeline pronta (o "disco": as cartas dela decidem o elemento, a aparência e as forças do
  começo; a mesma pipeline dá sempre o mesmo bichinho) ou de um ovo do rancho, sem pipeline. A semente decide também o
  que não se vê: o talento em cada força, o gosto por cada comida e brincadeira e quanto tempo ele vive. Um bichinho
  ativo por conta; o que se aposenta ou morre vai para o salão e deixa um décimo das forças para o próximo.
- **Tempo e morte** (`advance`): a comida e a alegria caem até zero. Com a comida no zero a saúde cai (a tristeza
  também adoece, mais devagar) e, bem cuidado, ele sara. Saúde no zero, ele morre; e morre de velhice quando a vida
  dele acaba. O dono é avisado antes (a fome, a doença, a velhice) pela varredura do servidor (`sweep`).
- **Elemento:** a natureza é o elemento com que ele nasceu (as cores das cartas) e não muda: ela decide o poder, a
  força que ele puxa e a que segura, o que a rede sente (`tune`), contra quem é forte e fraco (`WHEEL`) e as formas
  raras. Quem nasce sem elemento desperta na primeira afinidade que chegar a `AFF_MIN`. A afinidade com cada elemento
  (as cartas das pipelines seguintes, a comida, o rancho) decide o segundo elemento: a cor, o bônus menor no treino e o
  tempero do poder.
- **Formas:** ao virar jovem ele ganha a forma da força mais treinada; adulto, a marca do jeito como foi criado
  (mimado, disciplinado, arisco ou sereno); veterano, a segunda forma.
- **Cuidar** (`act`): vários tipos de comida, de carinho, de bronca e de brincadeira. Cada bichinho gosta mais de uns
  do que de outros (o temperamento e o elemento), e cada tipo molda as ligações da rede dele (`petbrain.mold`).
- **Treinar** (`train`, `train_finish`): quem decide se ele obedece é a rede neural. Se obedece, o treino é um mini
  jogo (um por força); a nota do jogo decide o quanto ele ganha, e ir bem reforça a obediência. O jogo fica mais fácil
  conforme ele pratica. O elogio ou a bronca logo depois ensina a rede.
- **Pipelines** (`absorb`): cada pipeline da pessoa que termina vira comida (da cor das cartas dela), moedas e
  afinidade; a carta rara vira iguaria; a que falha o deixa emburrado.
- **Lugares:** o rancho (a casa, só dele) e os lugares de fora, onde aparecem os bichinhos das contas que a pessoa pode
  ver. Cada lugar de elemento dá, de tempos em tempos, a comida de lá (a afinidade só vem do que se escolhe).
- **Lutas:** simuladas aqui, jogada a jogada, com a rede de cada um escolhendo o golpe e o elemento pesando no dano.
  Quem é desafiado nunca perde nada.

O estado (as barras, as forças, o que aprendeu) fica num JSON em `pets.state`, e o tempo anda quando alguém olha
(`_open`) ou quando a varredura passa. As horas dentro do estado são segundos desde 1970. As moedas são de brinquedo:
não se compram nem valem nada fora daqui.
"""

from __future__ import annotations

import colorsys
import contextlib
import json
import math
import random
import secrets
import sqlite3
import threading
import time
import zlib
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from . import auth, feed, games, notify, petart, petbrain, petcall, petchest, petdefense, petgear, petarena, petdex, petgoals, petlair, petleague, petlegacy, petlook, petmetrics, petshop, petunique, petpower, petranch, petreunion
from . import petbehavior, petbirth, petbond, petfighter, pethora, petidentity, petlean, petmind, petmoments, petnoite, petreport, petsignature, petskills, pettalents

STATS = ("vida", "forca", "inteligencia", "destreza", "velocidade", "defesa")
STAT_LABELS = {"vida": "Vida", "forca": "Força", "inteligencia": "Inteligência", "destreza": "Destreza",
               "velocidade": "Velocidade", "defesa": "Defesa"}
# o elemento: o nome, a força que ele puxa (rende mais no treino), a que ele segura (rende menos), o que ele muda nos
# sentidos da rede, o que isso quer dizer para quem lê e as cores das cartas (de cada jogo) que dão afinidade com ele
ELEMENTS = {
    "brasa": {"label": "Brasa", "pull": "forca", "damp": "defesa", "tune": {"bronca": .7, "rival": 1.25},
              "text": "Liga menos para a bronca e se inflama diante de um rival.",
              "colors": ("Ruby", "R", "Fire", "Fighting", "Dragon")},
    "mare": {"label": "Maré", "pull": "inteligencia", "damp": "forca", "tune": {"falha": .6, "novidade": 1.15},
             "text": "Não se abala quando algo dá errado e repara em tudo o que é novo.",
             "colors": ("Sapphire", "U", "Water", "Psychic")},
    "folha": {"label": "Folha", "pull": "vida", "damp": "velocidade", "tune": {"fome": .7},
              "text": "Sente menos fome: a comida dele dura mais.", "colors": ("Emerald", "G", "Grass")},
    "raio": {"label": "Raio", "pull": "velocidade", "damp": "vida", "tune": {"sono": .75, "tedio": 1.25},
             "text": "Recupera a energia depressa, mas se entedia fácil.", "colors": ("Amber", "W", "Lightning")},
    "sombra": {"label": "Sombra", "pull": "destreza", "damp": "inteligencia", "tune": {"visita": .7, "tedio": .7},
               "text": "Fica bem sozinho: a alegria dele cai mais devagar.", "colors": ("Amethyst", "B", "Darkness", "Fairy")},
    "rocha": {"label": "Rocha", "pull": "defesa", "damp": "destreza", "tune": {"dor": .6, "novidade": .8},
              "text": "Aguenta a dor: adoece mais devagar.", "colors": ("Steel", "C", "Metal", "Colorless")},
    "neutro": {"label": "Sem elemento", "pull": None, "damp": None, "tune": {}, "colors": (),
               "text": "Ainda não despertou: a primeira afinidade que chegar a 6 (a comida, as cartas das pipelines, o rancho) vira a natureza dele, para sempre."},
}
ELEMENT_OF = {color: key for key, e in ELEMENTS.items() for color in e["colors"]}
WHEEL = ("brasa", "folha", "rocha", "raio", "mare", "sombra")  # cada um é forte contra os dois seguintes da roda
AFF_MIN = 6.0  # a afinidade que faz um elemento valer
AFF_SWAP = 1.2  # outro segundo elemento só toma o lugar quando passa do atual nesta proporção
AFF_SECOND_MIN = 3.6  # a afinidade que faz aparecer o segundo elemento
PULL, DAMP, PULL2 = 1.3, .75, 1.12  # o quanto o treino rende na força puxada, na segurada e na puxada pelo segundo
LEVEL_A, LEVEL_B = 1.8, 1.75  # a experiência do nível n é LEVEL_A · n^LEVEL_B: cada nível pede um pouco mais
LEVEL_GAIN = 1  # o que cada nível dá em todas as forças


def xp_for(level: int) -> int:
    """A experiência que leva ao nível `level` (o 1 é o começo)."""
    return 0 if level <= 1 else round(LEVEL_A * level ** LEVEL_B)


def level_of(xp: float) -> int:
    """O nível de quem tem `xp` de experiência."""
    level = max(1, int((max(0.0, xp) / LEVEL_A) ** (1 / LEVEL_B)))
    while xp_for(level + 1) <= xp:
        level += 1
    while level > 1 and xp_for(level) > xp:
        level -= 1
    return level


# o nível em que cada fase chega. Até 07/12/2026 era 5, 15 e 35: o jeito travava umas 14 horas depois de nascer e o
# veterano chegava em dois dias, numa vida de 45 a 80; agora a forma sai em uns dois dias, o jeito em uma semana e a
# segunda forma em duas (as medianas da produção). Os bichinhos de antes foram recalculados uma vez (`restage_all`).
STAGE_LEVELS = (1, 25, 100, 200)
STAGES = tuple((key, label, xp_for(level)) for (key, label), level in zip(
    (("filhote", "Filhote"), ("jovem", "Jovem"), ("adulto", "Adulto"), ("veterano", "Veterano")), STAGE_LEVELS))  # a fase, o nome e a experiência
# o quanto cada nível rende nas forças, pela faixa em que o nível cai, vezes o da raridade (20/12/2026, o pedido do dono:
# "deixa assim na idade da primeira forma e conforme as formas vão passando vai ganhando menos", o veterano com 10%). As
# faixas do ganho têm o nome das fases, mas são mais longas que elas (o dono: "o late game é o nível 400, o veterano
# deveria estar por lá", o adulto no 200 e o jovem no 100): até o 199 rende o ganho cheio, do 200 ao 399 a metade e do
# 400 em diante um décimo. As fases de verdade (as formas) seguem em `STAGE_LEVELS`. Quem já tinha passado desses níveis
# foi convertido uma vez (`GAIN_V`, em `_upgrade`): as forças ficam como se a regra de agora valesse desde sempre.
LEVEL_STAGE_GAIN = {"filhote": 1.0, "jovem": 1.0, "adulto": .5, "veterano": .1}
GAIN_LEVELS = (1, 100, 200, 400)  # o nível em que começa cada faixa do ganho, na ordem de LEVEL_STAGE_GAIN
GAIN_V = 2  # a versão do ganho por nível: quem está numa antes é convertido uma vez em `_upgrade`
# o quanto o treino rende, pelo nível: os degraus das fases de antes, para esticar as fases não mudar a força de ninguém
TRAIN_YIELD = ((1, 1.2), (5, 1.0), (15, .8), (35, .5))
XP_OLD_STAGES = (0, xp_for(5), xp_for(15), xp_for(35))  # as fases quando os níveis chegaram, para converter a experiência de antes
XP_OLD = (0, 12, 40, 110)  # as fases de antes dos níveis: a experiência guardada é convertida uma vez (`_upgrade`)
XP = {"treino": 6, "treino_meio": 3, "brincar": 2, "pipeline": 8, "luta": 6, "luta_perdida": 3, "defesa": 1}  # o que cada coisa dá
FORMS = {"vida": "Robusto", "forca": "Brutamontes", "inteligencia": "Sábio", "destreza": "Acrobata", "velocidade": "Alado",
         "defesa": "Couraçado"}  # a forma que cada força dá ao corpo (petart)
STYLES = {"mimado": "Dengoso", "disciplinado": "Disciplinado", "selvagem": "Arisco", "equilibrado": "Sereno"}
# as formas raras: a combinação que desperta cada uma (o elemento, a forma do jovem e o jeito do adulto), o desenho
# (`petart.RARE_LOOKS`) e o que ela é. Despertar dá força em tudo, uma vez; ninguém sabe a combinação antes de achar
RARE_FORMS = {
    "fenix": {"label": "Fênix", "element": "brasa", "form": "inteligencia", "style": "equilibrado", "look": "asas_chama",
              "text": "As asas de fogo de quem estudou com calma."},
    "vulcanico": {"label": "Vulcânico", "element": "brasa", "form": "forca", "style": "selvagem", "look": "magma",
                  "text": "A pele de rocha rachada, com a lava por baixo."},
    "leviata": {"label": "Leviatã", "element": "mare", "form": "vida", "style": "equilibrado", "look": "barbatanas",
                "text": "A barbatana alta e as nadadeiras de quem nada fundo."},
    "sereia": {"label": "Sereia", "element": "mare", "form": "destreza", "style": "mimado", "look": "cauda_peixe",
               "text": "A cauda de peixe de quem foi muito mimado."},
    "guardiao": {"label": "Guardião da mata", "element": "folha", "form": "defesa", "style": "disciplinado", "look": "casca",
                 "text": "A casca de árvore e a coroa de folhas."},
    "fada": {"label": "Fada", "element": "folha", "form": "velocidade", "style": "mimado", "look": "asas_petala",
             "text": "As asas de pétala de quem corre leve."},
    "trovao": {"label": "Pássaro-trovão", "element": "raio", "form": "velocidade", "style": "selvagem", "look": "asas_raio",
               "text": "As asas de raio de quem nunca parou quieto."},
    "arcano": {"label": "Arcano", "element": "raio", "form": "inteligencia", "style": "disciplinado", "look": "orbes",
               "text": "As duas esferas de luz que flutuam em volta da cabeça."},
    "espectro": {"label": "Espectro", "element": "sombra", "form": "destreza", "style": "selvagem", "look": "manto",
                 "text": "O manto de sombra rasgado nas pontas."},
    "oraculo": {"label": "Oráculo", "element": "sombra", "form": "inteligencia", "style": "equilibrado", "look": "terceiro_olho",
                "text": "O terceiro olho na testa e as runas no rosto."},
    "colosso": {"label": "Colosso", "element": "rocha", "form": "defesa", "style": "equilibrado", "look": "placas",
                "text": "As placas de pedra no corpo inteiro."},
    "tita": {"label": "Titã", "element": "rocha", "form": "forca", "style": "disciplinado", "look": "punhos",
             "text": "Os punhos de cristal de quem treinou força com disciplina."},
}
RARE_GAIN = 10  # o que despertar a forma rara dá em todas as forças
# as expedições (20/11/2026, a sugestão #1 da caixa e as ideias do dono; docs/bichinho-sugestoes/1-expedicoes.md): quem
# viaja é um morador do rancho, e o bichinho ativo continua defendendo. Uma viagem por destino ao mesmo tempo (23/11/2026,
# a sugestão #8: docs/bichinho-sugestoes/7-8-expedicoes.md): até três juntas, e a Ilha continua uma por vez, para o
# cristal e o ovo seguirem raros. As Ruínas trazem pó de forja (`po`, menos por hora que a defesa). A viagem não gasta energia e não traz
# equipamento (a defesa é o lugar do item): traz o que não se acha fácil em outro lugar. As horas, as moedas (para o
# ativo), a experiência (para o morador), a comida, a chance da comida rara, do visual que não se vende, da cápsula e, só
# na Ilha, do cristal de memória e do ovo selvagem
TRIPS = {
    # a Trilha traz moedas de verdade (23/11/2026, o dono: "ele não tá sobrando"): a conta que mais joga gasta tudo na
    # feira (`petshop.COINS`: 329 mil já postos nas barracas, e faltam uns 2,9 milhões para as três no nível 10). 600 a
    # 1.000 por viagem; três por dia, uns 10% do que ela ganha
    "trilha": {"label": "Trilha da mata", "hours": 2, "coins": (600, 1000), "xp": 12, "rare": .25, "remedy": .20, "look": 0.0,
               "food": ("fruta", "castanha", "mel"), "text": "Perto e rápida: moedas, comida e, às vezes, uma comida rara ou um remédio.",
               "end": {"coins": (800, 1200), "po": 20}},
    "ruinas": {"label": "Ruínas antigas", "hours": 4, "coins": (18, 32), "xp": 28, "rare": .45, "look": .05, "capsule": .2, "po": 90,
               "food": ("amora", "castanha", "mel"), "text": "Mais longe: o pó de forja das pedras, mais comida rara e, às vezes, uma cápsula ou o visual que não se vende.",
               "end": {"po": 60, "capsule": .5, "crystal": .05}},
    "ilha": {"label": "Ilha distante", "hours": 8, "coins": (40, 70), "xp": 60, "rare": .65, "look": .15, "capsule": .4, "crystal": .05, "egg": .01,
             "food": ("alga", "pimenta", "fruta"),
             "text": "A noite toda: a que mais rende, e a única que traz, com sorte, um cristal de memória ou um ovo selvagem.",
             "end": {"coins": (2000, 3000), "po": 80, "crystal": .2, "egg": .04}},
}
# o prêmio do fim (23/11/2026, a sugestão #11 da caixa, o dono: "o conteúdo antes dele é com recompensa early game, o depois
# dele late"): o que vem acima (`coins`, `rare`, `capsule`, `crystal`...) é o prêmio do começo e cai nas salas antes do
# guardião, para todo mundo, como antes. O `end` só vem para quem passa o guardião, nas salas depois dele, e cresce com as
# salas que sobram (`end_share`): o guardião é calibrado pelo mais forte do jogo, então o fim é de quem chega no topo. O
# cristal segue cinco vezes mais comum que o ovo (o ovo vale mais: é uma vida, que deixa cristais na despedida)
TRIP_LOOKS = ("pegadas",)  # o visual que só as expedições trazem
# as salas (o estilo do Pitfall, decidido pelo design em 20/11/2026): a viagem é uma fila de salas que viram de tela, uma
# a cada `TRIP_ROOM` segundos, sorteadas da semente da viagem. A primeira de cada destino é fixa; nunca duas iguais
# seguidas; na Ilha, o mar (até `TRIP_SEA` salas) vem antes da chegada. O desenho de cada tipo é da arte (`PET_TRIP_ROOMS`)
TRIP_ROOM = 1800.0
TRIP_SEA = 4
TRIP_ROOMS = {
    "trilha": {"first": "placa", "rooms": ("tronco", "riacho", "grota", "amoreira", "toca", "clareira", "oco")},
    "ruinas": {"first": "escada", "rooms": ("ponte", "colunas", "caida", "portal", "cripta", "figueira", "guardiao")},
    "ilha": {"first": "pier", "sea": ("mar", "ondas", "rochedo", "noite"), "land": "chegada",
             "rooms": ("coqueiral", "caranguejos", "gruta", "fogueira", "conchas")},
}
TRIP_FIND_ROOMS = {"cristal": "cristal", "ovo": "ninho"}  # o achado que tem a sala dele (só existe com ele, na Ilha)
# o acontecimento da personalidade (no máximo um por viagem) e a sala de cada destino em que ele acontece (None: numa sala
# qualquer, sem mudar o tipo). O sensível dá meia-volta na última sala: a viagem dele acaba ali
TRIP_EVENTS = {
    "sensivel": {"trilha": "grota", "ruinas": "guardiao", "ilha": "caranguejos"},
    "curioso": {"trilha": "toca", "ruinas": "cripta", "ilha": "gruta"},
    "guloso": {"trilha": "amoreira", "ruinas": "figueira", "ilha": "coqueiral"},
    "valente": {"trilha": None, "ruinas": "guardiao", "ilha": None},
    "carinhoso": {"trilha": "clareira", "ruinas": "figueira", "ilha": "conchas"},
    "dorminhoco": {"trilha": "oco", "ruinas": "caida", "ilha": "fogueira"},
    "disciplinado": {"trilha": None, "ruinas": None, "ilha": None},
}
TRIP_STAR = .25  # cada estrela a mais do morador: tanto a mais de sorte nas coisas raras (como no ofício)
# o guardião (23/11/2026, a sugestão #7 da caixa: docs/bichinho-sugestoes/7-8-expedicoes.md): nas Ruínas, o guardião de
# pedra, que não se mexe e segura a passagem com a carta-escudo; na Ilha, o Caranguejo das pedras, que não gosta de visita.
# Ele segura o morador por tantas salas quanto o dano dele pede (`guard_rooms`: o lutador da arena sem equipamento, com a
# roda dos monstrinhos), de 1 a `GUARD_MAX`. As salas da luta saem do fim, e as coisas raras ficam depois dele: `tail`
# salas para quem passa numa sala só. Calibrado para quem leva 2 salas (a mediana dos moradores de 23/11) trazer o mesmo de
# antes; o que passa numa traz mais, e o que leva 4, menos (nas Ruínas, não passa e volta). Ninguém se machuca. O
# sensível dá meia-volta nele, como antes. A Trilha não tem guardião: é a viagem sem perigo
# (23/11/2026, a sugestão #11 da caixa, o dono: "que os personagens mais fortes do jogo atualmente fiquem a ponto de não
# passar (mesmo com item) na expedição de 8h, próximo de não passar na de 4h e passando na de 2h"): o guardião passou a
# medir o morador com os itens que ele veste e foi calibrado pelo bichinho mais forte do jogo em 23/11 (nível 228, com os
# melhores itens da conta: 25.933 de golpe por segundo). Ele passa a Trilha numa sala, as Ruínas em 3 (de 4 possíveis) e a
# Ilha em 4 (de 5). A Trilha ganhou o dela: o Ouriço da toca, que mora na toca da raiz. Quem não passa traz o prêmio do
# começo (as salas antes dele) e volta sem o do fim. A régua: `scripts/bichinho_expedicoes.py --guardiao`
# (08/12/2026, a sugestão #48 da caixa: docs/bichinho-sugestoes/48-guardiao.md): calibrado pelo mais forte, que tem 85 vezes
# a força do segundo morador, o guardião virou parede (das 145 viagens com ele, nenhuma passou). Agora as salas contam em
# vezes, como o muro, que anda no logaritmo da força: `hold` é a força que passa numa sala só, e cada sala a mais aceita
# `GUARD_K` vezes menos. A força é o golpe e o poder (a conta da Reunião: o arcano também conta). A Trilha é para quem veste
# alguma coisa, as Ruínas para os moradores fortes, e a Ilha para os mais fortes do jogo (o primeiro de fora da conta do
# administrador passa raspando). A régua: `scripts/bichinho_expedicoes.py --guardiao-salas`
TRIP_GUARD = {"trilha": {"room": "toca", "element": "folha", "hold": 60.0, "tail": 3, "label": "o Ouriço da toca"},
              "ruinas": {"room": "guardiao", "element": "rocha", "hold": 900.0, "tail": 3, "label": "o guardião de pedra"},
              "ilha": {"room": "caranguejos", "element": "mare", "hold": 13_000.0, "tail": 4, "label": "o Caranguejo das pedras"}}
GUARD_MAX = 5
GUARD_K = 3.0  # cada sala a mais do guardião aceita tanto menos força
GUARD_EDGE = {1: 1.3, -1: .75, 0: 1.0}  # a roda dos monstrinhos (a da defesa), não a da arena
TRIP_RARE = ("rara", "capsula", "visual", "cristal", "ovo")  # as coisas raras (do começo: antes do guardião)
BONDS = ((3, "Conhecidos"), (12, "Parceiros"), (40, "Inseparáveis"))  # os combos juntos que fazem cada laço, e o nome dele
BOND_K = .15  # o combo de quem tem laço sai mais forte: tanto por nível do laço


def bond_level(combos: int) -> int:
    """O laço de dois bichinhos pelos combos que fizeram juntos: 0 (nenhum) a 3 (Inseparáveis)."""
    return sum(combos >= n for n, _ in BONDS)


def bond_label(level: int) -> str | None:
    return BONDS[level - 1][1] if level else None
DISC_KINDS = ("abertura", "cadastro")  # as pipelines que chocam um ovo (as que põem cartas na coleção)
RUN_KINDS = ("abertura", "cadastro", "lacrados")  # as que ele acompanha

HOUR = 3600.0
DAY = 24 * HOUR
FOOD_SPAN, JOY_SPAN = 48 * HOUR, 36 * HOUR  # o tempo de a barra cheia esvaziar
ENERGY_AWAKE, ENERGY_ASLEEP = 16 * HOUR, 6 * HOUR  # o tempo de a energia encher
STARVE, GRIEF, HEAL = 5 * DAY, 10 * DAY, 4 * DAY  # a saúde cheia acaba em: sem comida, sem alegria; e volta em
HEAL_FOOD, HEAL_JOY = 40.0, 40.0  # ele só sara acima disto
SAD = 20.0  # abaixo disto, a tristeza já adoece (devagar; no zero, no ritmo todo)
WORN = 8 * DAY  # no lugar do elemento que vence o dele, a saúde cheia acaba neste tempo (e lá ele não sara)
SPAN_DAYS = (45, 80)  # quanto vive um bichinho (a semente decide)
STEP = 900.0  # o passo da conta do tempo
WARN_FOOD, WARN_HEALTH, WARN_AGE = 15.0, 50.0, .9  # quando o dono é avisado
SNAPSHOT_HOUR = 4  # a foto do dia de cada bichinho (petmetrics.snapshot) sai na primeira varredura depois desta hora
NAP = 4 * HOUR
REPEAT = 2 * HOUR  # o carinho e a brincadeira do mesmo tipo enjoam: o gosto volta neste tempo
JUDGE = 600.0  # o elogio ou a bronca valem para o treino dos últimos dez minutos
GAME_TIME = 600.0  # o tempo para terminar o mini jogo
STIM_TAU = {"novidade": 1800.0, "raridade": 1800.0, "falha": 1800.0}  # quanto dura um estímulo; os outros, `CARE_TAU`
CARE_TAU = 600.0
# a luta da arena não gasta energia (18/11/2026, o dono: "tá chatão"): o limite dela são as `BATTLES_DAY` do dia
TRAIN_ENERGY, PLAY_ENERGY = 15, 10
WANDER_ENERGY = 20  # cansado, ele não sai passeando por conta própria (prefere cochilar); ir de um lugar a outro não gasta energia
STAY_FIND, STAY_FINDS = 6 * HOUR, 3  # no lugar de um elemento: 1 achado a cada, até
BATTLES_DAY = 5
RIVAL_DAY = 3  # desafios por dia contra o mesmo bichinho (dentro dos `BATTLES_DAY`)
NAME_MAX = 16
SYNC_MAX = 20  # pipelines absorvidas por leitura (o resto fica para a próxima)
DIARY = 30
RANCH = 30
NEIGHBORS = 6  # bichinhos de outras pessoas na cena de um lugar
# o que um bichinho acabou de fazer, para quem está no mesmo lugar ver a mesma animação (11/12/2026, o dono: "a ideia é
# todos verem o mais próximo possível do que o outro está vendo"): o efeito da cena do cuidado, do treino, do item e do
# talento fica `SHOWN_FOR` segundos no cartão dele (`scene.others[].shown`, com quanto tempo faz), e o contador da cena do
# lugar sobe para o `GET /api/pet/ao-vivo` avisar quem olha (o evento `cena`). A animação mais longa dura 4,3 s
SHOWN_FOR = 8.0
SHOWN_FX = ("comer", "carinho", "bronca", "brincar", "acordar", "treino", "vestir", "teima", "talento")
SHOWN_KEYS = ("kind", "arg", "taste", "liked", "felt", "rare", "stat", "done")  # o que o desenho usa (nada da sacola nem da rede)
_SCENE_LOCK = threading.Lock()
_SCENE_VER: dict[str, int] = {}
SYLLABLES = ("bo", "lu", "ti", "ka", "mi", "zu", "pe", "ra", "no", "fi", "gu", "xo", "le", "da", "tu", "vi")

# a comida: o que enche, o que alegra, o preço na loja (0: não se vende), o elemento que ela puxa e a raridade. As raras
# fazem mais: `gain` sobe uma força (`pull` é a que o elemento dele puxa), `aff` é a afinidade, `xp` a experiência,
# `health` a saúde e `days` os dias a mais de vida. `energy` devolve a energia (100 enche, sem enjoar)
ITEMS = {
    "racao": {"label": "Ração", "food": 30, "joy": 0, "price": 0, "text": "Mata a fome, sem graça. Nunca acaba."},
    "biscoito": {"label": "Biscoito", "food": 20, "joy": 12, "price": 15, "text": "O petisco de sempre."},
    "pimenta": {"label": "Pimenta", "food": 15, "joy": 10, "price": 20, "element": "brasa", "text": "Arde: puxa para a Brasa. Se ele gosta, fica mais ousado; se detesta, mais cauteloso."},
    "alga": {"label": "Alga", "food": 15, "joy": 10, "price": 20, "element": "mare", "text": "Salgada: puxa para a Maré. Se ele gosta, fica mais intenso; se detesta, mais estável."},
    "fruta": {"label": "Fruta", "food": 15, "joy": 10, "price": 20, "element": "folha", "text": "Doce: puxa para a Folha. Se ele gosta, fica mais protetor; se detesta, mais independente."},
    "mel": {"label": "Mel", "food": 15, "joy": 10, "price": 20, "element": "raio", "text": "Das abelhas do Pico: puxa para o Raio. Se ele gosta, fica mais experimentador; se detesta, mais apegado ao que conhece."},
    "amora": {"label": "Amora", "food": 15, "joy": 10, "price": 20, "element": "sombra", "text": "Colhida no escuro: puxa para a Sombra. Se ele gosta, fica mais competitivo; se detesta, mais humilde."},
    "castanha": {"label": "Castanha", "food": 15, "joy": 10, "price": 20, "element": "rocha", "text": "Dura de roer: puxa para a Rocha. Se ele gosta, fica mais metódico; se detesta, mais impulsivo."},
    # o dia de vida é raro de verdade (17/11/2026, o dono): a iguaria custa caríssimo na feira (era 150) e quase não
    # cai de graça (a pipeline com carta rara, `IGUARIA_FIND`; as Ruínas e o rancho não a dão mais). É épica (23/11/2026,
    # o dono): o efeito é forte e a venda é controlada
    "iguaria": {"label": "Iguaria", "food": 35, "joy": 25, "price": 25_000, "rarity": "epica", "gain": {"pull": 3}, "days": 1,
                "text": "Raríssima: fortalece e dá mais um dia de vida. Quase nunca vem das cartas raras."},
    "remedio": {"label": "Remédio", "food": 0, "joy": -6, "price": 600, "text": "Amargo, mas devolve a saúde."},
    # os do boticário de nível alto (17/11/2026, `petshop`): não se compram antes do nível dele
    "remedio_forte": {"label": "Remédio forte", "food": 0, "joy": -8, "price": 1_500, "heal": 80, "shop": 3,
                      "text": "Amarguíssimo: devolve muita saúde de uma vez."},
    "tonico": {"label": "Tônico", "food": 0, "joy": 30, "price": 2_000, "heal": 50, "shop": 5, "text": "Doce: devolve a saúde e a alegria juntas."},
    "guarana": {"label": "Guaraná", "food": 0, "joy": 4, "energy": 35, "price": 300,
                "text": "Dá pique: +35 de energia. Um atrás do outro, rende menos."},
    "pimenta_dragao": {"label": "Pimenta-dragão", "food": 20, "joy": 16, "price": 0, "element": "brasa", "rarity": "rara", "aff": 5,
                       "gain": {"forca": 3}, "text": "Arde de verdade. Muita afinidade com a Brasa e mais força."},
    "alga_lunar": {"label": "Alga-lunar", "food": 20, "joy": 16, "price": 0, "element": "mare", "rarity": "rara", "aff": 5,
                   "gain": {"inteligencia": 3}, "text": "Brilha no escuro. Muita afinidade com a Maré e mais inteligência."},
    "fruta_estrela": {"label": "Fruta-estrela", "food": 20, "joy": 16, "price": 0, "element": "folha", "rarity": "rara", "aff": 5,
                      "gain": {"vida": 3}, "text": "Doce como mel. Muita afinidade com a Folha e mais vida."},
    "mel_trovao": {"label": "Mel-trovão", "food": 20, "joy": 16, "price": 0, "element": "raio", "rarity": "rara", "aff": 5,
                   "gain": {"velocidade": 3}, "text": "Dá choque. Muita afinidade com o Raio e mais velocidade."},
    "amora_noite": {"label": "Amora-da-noite", "food": 20, "joy": 16, "price": 0, "element": "sombra", "rarity": "rara", "aff": 5,
                    "gain": {"destreza": 3}, "text": "Só nasce na lua nova. Muita afinidade com a Sombra e mais destreza."},
    "castanha_ferro": {"label": "Castanha-de-ferro", "food": 20, "joy": 16, "price": 0, "element": "rocha", "rarity": "rara", "aff": 5,
                       "gain": {"defesa": 3}, "text": "Quase quebra o dente. Muita afinidade com a Rocha e mais defesa."},
    "acai": {"label": "Açaí", "food": 10, "joy": 12, "energy": 100, "price": 0, "rarity": "epica",  # a cor de épico (07/12/2026, o dono: "o efeito dele é forte"); a chance de achar não muda
             "text": "Enche a energia toda, sem enjoar. Vem dos chefões da defesa e das pipelines com carta rara."},
    "bolo": {"label": "Bolo de festa", "food": 40, "joy": 60, "price": 0, "rarity": "epica", "xp": 15,
             "text": "A alegria fica cheia e ele ganha experiência."},
    "nectar": {"label": "Néctar dourado", "food": 50, "joy": 40, "price": 0, "rarity": "lendaria", "health": 100, "days": 3,
               "gain": {"all": 1}, "text": "Devolve a saúde e dá dias de vida: três no primeiro, dois no segundo e um no terceiro "
                                           "de cada bichinho. Fica guardado na conta."},
}
# o néctar (17/11/2026): raro de verdade e com retorno decrescente. Cada bichinho ganha 3, 2 e 1 dias nos três primeiros
# (no máximo uns 10% da vida); do quarto em diante, só a saúde. Fica na conta (`pet_mats`), não na sacola: sobrevive à
# morte do bichinho, e a pessoa escolhe em quem gastar. O guloso não o come sozinho, e ele não vai de presente
NECTAR_DAYS = (3, 2, 1)
RARITY = {"comum": None, "rara": "rara", "epica": "épica", "lendaria": "lendária"}  # o que a tela escreve
RARE_OF = {i["element"]: k for k, i in ITEMS.items() if i.get("element") and i.get("rarity") == "rara"}  # a rara de cada elemento
SHINY_RATE = 1 / 40  # a chance de nascer brilhante (o dobro com carta rara na pipeline)
RARE_FIND, EPIC_FIND, LEGEND_FIND = .2, .1, .02  # a chance da comida rara por pipeline; com carta rara, a do bolo e a do néctar
IGUARIA_FIND = .05  # a chance da iguaria na pipeline com carta rara (até 17/11/2026, sempre)
PLACE_RARE = .12  # a chance de um achado do lugar ser a comida rara de lá
GEAR_FIND, GEAR_LEVEL = .3, 24  # a chance de equipamento por pipeline (com carta rara, sempre) e o nível máximo de lá
ITEM_AFF = 2.0  # a afinidade que uma comida comum de elemento dá
REMEDY = 40  # a saúde que o remédio devolve
ENERGY_ITEMS = tuple(k for k, i in ITEMS.items() if i.get("energy"))  # o que devolve a energia (o guaraná e o açaí)
MEDS = ("remedio", "remedio_forte", "tonico")  # os que curam (não se come de barriga cheia, ele toma)
BOOST_USE, BOOST_RECOVER = .35, 3 * HOUR  # o guaraná seguido rende menos: cada um gasta isto do pique, que volta neste tempo
# o pique cobra (17/11/2026, o dono: "a energia é muito poderosa: deixa treinar infinito, dá nível infinito e uma bola de
# neve difícil de controlar"). O energético tira saúde (mais um atrás do outro); com a saúde no fim, tira um dia de vida.
# E as fontes fáceis fecharam: o boticário vende poucos por dia, cada um mais caro (`BOOST_DAY`), e a defesa, o chefão e
# a pipeline dão bem menos (`petdefense.BOOST_DROP`, `ACAI_BOSS`, `ACAI_FIND`)
BOOST_HEALTH = {"guarana": 6, "acai": 12}  # a saúde que cada um tira (vezes 1 a 2, pelo pique gasto)
BOOST_LIFE = 20  # abaixo desta saúde, o energético tira um dia de vida
BOOST_DAY = 3  # quantos guaranás o boticário vende por dia, cada um o dobro do anterior
# o remédio de fácil acesso quebrava a trava da energia (19/11/2026, o dono: "coisas que dão energia precisam tirar saúde,
# para evitar treino infinito; o problema é ter remédio a fácil custo e fácil acesso, assim como os itens de energia"):
# um remédio de 45 moedas pagava de 3 a 6 guaranás. Agora os três remédios custam caro (o remédio, 600; era 45; o forte,
# 1.500; o tônico, 2.000). O boticário vende `MED_DAY` por dia em cada cota: a do comum e a do forte com o tônico.
# Cada compra dobra o preço dentro da sua cota. O guaraná foi de 35
# para 300 (dobrando: 300, 600 e 1.200 no dia). No nível 8 do boticário, um terceiro por cota, pelo triplo do segundo
# (`petshop.med_day`, `petshop.med_k`)
MED_DAY = 2
HEALTH_BANDS = ((70, 1.0, 1.0, "Bem", ""), (30, .75, .9, "Abatido", "25% menos experiência e 10% menos força na luta"),
                (0, .5, 1.0, "Doente", "metade da experiência, a defesa pela metade e não luta"))  # (a partir de, experiência, força)


def health_band(state: dict) -> tuple:
    """A faixa da saúde: (a partir de, o quanto da experiência, o quanto da força, o nome, o que pesa)."""
    return next(b for b in HEALTH_BANDS if state["health"] >= b[0])
ACAI_FIND = .10  # a chance do açaí numa pipeline com carta rara (era 35%: o açaí enche a energia toda)
START_ITEMS = {"biscoito": 2}
START_COINS = 30
# a aparência que é dele: o jeito sorteado no nascimento (a chance de cada um) e a história no corpo
QUIRKS = {"droop": .3, "patch": .3, "tooth": .25, "odd": 1 / 25}  # a orelha caída, a mancha, o dente torto, os olhos de duas cores
SCARS = (3, 8, 15)  # as lutas perdidas que deixam a primeira, a segunda e a terceira cicatriz
FED_TAU = 2 * DAY  # a memória de quanto ele come (a média da barra de comida)
FAT, THIN = 75.0, 35.0  # acima, a barriga; abaixo, o magrinho (do jovem em diante)
MEDALS = ((150, "ouro"), (75, "prata"), (25, "bronze"))  # o nível da defesa que dá cada medalha
ART_DIR: Path | None = None  # as imagens das cartas (o servidor põe a pasta dele): a cor da arte das cartas de origem
ORIGIN_V = 2  # a regra da cor de origem: quem ficou sem cor na regra de antes é calculado de novo
# o carinho: o que dá, o traço do temperamento que faz gostar, os elementos que gostam mais (+) e menos (-), o quanto
# vale como elogio depois de um treino e as ligações da rede que o costume molda
PETTING = {
    "cafune": {"label": "Cafuné", "text": "Acalma.", "joy": 8, "spoil": 3, "trait": "carinhoso", "plus": ("mare", "folha"),
               "minus": ("brasa",), "praise": .7, "mold": {"carinho>calmo": .04}},
    "elogio": {"label": "Elogio", "text": "O que mais ensina depois de um treino.", "joy": 5, "spoil": 1, "respect": 1,
               "trait": "valente", "plus": ("brasa", "rocha"), "minus": (), "praise": 1.0, "mold": {"carinho>foco": .05}},
    "cocegas": {"label": "Cócegas", "text": "Agita: alegra muito e cansa um pouco.", "joy": 12, "spoil": 2, "energy": -3,
                "trait": "curioso", "plus": ("raio",), "minus": ("rocha", "sombra"), "praise": .5,
                "mold": {"carinho>brincalhao": .05, "carinho>calmo": -.03}},
    "abraco": {"label": "Abraço", "text": "Aproxima e faz bem à saúde.", "joy": 6, "spoil": 4, "health": 2, "trait": "carinhoso",
               "plus": ("folha",), "minus": ("sombra",), "praise": .7, "mold": {"vinculo>calmo": .04, "carinho>triste": -.04}},
}
# a bronca: a força dela. O quanto ele sente depende de quão sensível ele é (o temperamento e o elemento)
SCOLDS = {
    "olhar": {"label": "Olhar sério", "text": "Leve: só os sensíveis entendem.", "force": .4},
    "voz": {"label": "Voz firme", "text": "Na medida para a maioria.", "force": .7},
    "castigo": {"label": "Castigo", "text": "Forte: ensina os cabeças-duras e machuca os sensíveis.", "force": 1.0},
}
SCOLD_DEAF, SCOLD_HARSH = .35, .9  # sentiu menos do que isto: nem ligou; mais do que isto: passou do ponto
# a brincadeira: a força que ela exercita (o mini jogo dessa força fica mais fácil) e o que o costume molda
PLAYS = {
    "bola": {"label": "Bola", "stat": "velocidade", "text": "Correr atrás da bola.", "mold": {"tedio>brincalhao": .04}},
    "cabo": {"label": "Cabo de guerra", "stat": "forca", "text": "Puxar a corda.", "mold": {"rival>brincalhao": .04}},
    "esconde": {"label": "Esconde-esconde", "stat": "destreza", "text": "Achar e se esconder.", "mold": {"novidade>curioso": .04}},
    "enigma": {"label": "Enigma", "stat": "inteligencia", "text": "Descobrir onde está o petisco.", "mold": {"tedio>foco": .05}},
    "danca": {"label": "Dança", "stat": "vida", "text": "Dançar até perder o fôlego.", "mold": {"vinculo>brincalhao": .04}},
    "almofadas": {"label": "Guerra de almofadas", "stat": "defesa", "text": "Aguentar almofadadas.", "mold": {"rival>frustrado": -.04}},
}
PLAY_SKILL = .04  # o quanto uma brincadeira treina a prática da força dela
# o mini jogo de cada força (a página desenha e joga; aqui ficam o nome e a explicação)
GAMES = {
    "forca": {"key": "quebra", "label": "Quebra-pedra", "how": "Toque quando a barra estiver na faixa clara. São três golpes."},
    "velocidade": {"key": "corrida", "label": "Corrida", "how": "Toque sem parar para ele cruzar a linha antes de o tempo acabar."},
    "destreza": {"key": "pega", "label": "Pega-fruta", "how": "Segure de um lado ou do outro (ou as setas) para ele andar até onde a fruta cai."},
    "inteligencia": {"key": "memoria", "label": "Memória", "how": "Veja a sequência acender e repita na mesma ordem."},
    "defesa": {"key": "escudo", "label": "Escudo", "how": "Toque no lado de onde vem a pedra antes de ela chegar."},
    "vida": {"key": "folego", "label": "Fôlego", "how": "Segure para subir e solte para descer: mantenha a bolha dentro da faixa."},
}
GAME_DONE, GAME_FAIL = .6, .3  # a nota que completa o treino e a que conta como falha
STATIONS = {"forca": "A pedra de quebrar", "velocidade": "A pista", "destreza": "A árvore das frutas", "inteligencia": "As placas da memória",
            "defesa": "O muro do escudo", "vida": "O laguinho do fôlego"}  # o canto de cada força no campo de treino
# os lugares: o rancho é a casa (só o dono o vê lá); nos outros aparecem os bichinhos das contas que a pessoa pode ver
PLACES = {
    "rancho": {"label": "Rancho", "text": "A casa dele: descansa e sara mais rápido. Aqui ele fica sozinho."},
    "praca": {"label": "Praça", "text": "Onde os bichinhos se encontram: a alegria cai mais devagar."},
    "campo": {"label": "Campo de treino", "short": "Campo", "text": "Onde ele treina: cada força tem o seu canto. Parado aqui, ele repete sozinho o último "
                                                  "treino; com amigos por perto, o treino rende mais."},
    "feira": {"label": "Feira", "text": "As barracas de quem vende: a quitanda, o boticário, o ateliê e o ferreiro. Só aqui se compra: "
                                        "toque numa barraca para ver o que ela tem. Meia hora sem comprar, ele volta sozinho para onde estava."},
    # a fronteira: os lugares que abrem com o nível dele (`min`), cada um com os monstrinhos dele, um chefão e a defesa mais
    # forte (e mais rendosa) que a dos lugares do vale; a comida rara de lá aparece mais (`rare`)
    "pantano": {"label": "Pântano", "element": "folha", "item": "fruta", "min": 12, "rare": .3, "region": True,
                "text": "O brejo além da mata: a lama segura os passos, e de lá vêm os sapos-saltadores e os vagalumes. Os monstrinhos são mais "
                        "fortes que os do vale, e a defesa rende mais.", "teaser": "O brejo dos sapos e dos vagalumes, e o Sapo-rei."},
    "geleira": {"label": "Geleira", "element": "mare", "item": "alga", "min": 20, "rare": .3, "region": True,
                "text": "O gelo eterno atrás do Pico: pinguins que deslizam e iétis que fecham as feridas. Dá algas.",
                "teaser": "Os pinguins e os iétis, e o Mamute de gelo."},
    "dunas": {"label": "Dunas", "element": "brasa", "item": "pimenta", "min": 30, "rare": .3, "region": True,
              "text": "A areia que queima, longe do mar: escaravelhos de casca dura e múmias que não caem fácil. Dá pimentas.",
              "teaser": "Os escaravelhos e as múmias, e o Escorpião-rei."},
    "cidadela": {"label": "Cidadela do céu", "short": "Cidadela", "element": "raio", "item": "mel", "min": 45, "rare": .3, "region": True,
                 "text": "As ruínas que flutuam nas nuvens: harpias rápidas e nuvenzinhas que curam as outras. Dá mel.",
                 "teaser": "As harpias e as nuvenzinhas, e o Grifo da tempestade."},
    "abismo": {"label": "Abismo", "element": "sombra", "item": "amora", "min": 60, "rare": .3, "region": True,
               "text": "O fundo de tudo, onde a luz não chega: sombras que desviam e devoradores que se curam. O lugar mais difícil.",
               "teaser": "As sombras-vivas e os devoradores, e o Devorador do abismo."},
    "vulcao": {"label": "Vulcão", "element": "brasa", "item": "pimenta", "text": "Quente: dá pimentas."},
    "praia": {"label": "Praia", "element": "mare", "item": "alga", "text": "Dá algas."},
    "bosque": {"label": "Bosque", "element": "folha", "item": "fruta", "text": "Dá frutas."},
    "pico": {"label": "Pico", "element": "raio", "item": "mel", "text": "Onde caem os raios: dá mel."},
    "gruta": {"label": "Gruta", "element": "sombra", "item": "amora", "text": "Escura: dá amoras."},
    "pedreira": {"label": "Pedreira", "element": "rocha", "item": "castanha", "text": "Dá castanhas."},
    "arena": {"label": "Arena", "text": "Onde as lutas acontecem: quem está aqui luta sem parar, um ciclo a cada 3 minutos. Quem cai volta, e "
                                        "o último em pé quando a areia fecha leva o bônus. Um morador do rancho pode lutar no lugar do seu, e quem desafia também luta aqui."},
    "forte": {"label": "Forte", "text": "O Primeiro Ovo no meio e quatro caminhos: os monstrinhos vêm de todos os lados e atacam o Ovo. "
                                        "Sozinho, ele segura o Ovo de perto; os amigos, nas pontas, seguram os lados mais longe."},
}
# a feira: a loja deixou de ser um botão e virou um lugar. Comprar pede que ele esteja lá (ir não gasta energia), e cada
# barraca vende uma coisa: as comidas e os remédios saem de ITEMS, o estilo do petlook e o equipamento do petgear (o
# estoque do ferreiro muda todo dia e acompanha o nível dele)
SHOP = "feira"
STALLS = {
    "quitanda": {"label": "Quitanda", "who": "Dona Couve", "text": "As comidas de todo dia e as de cada elemento.",
                 "items": ("biscoito", "pimenta", "alga", "fruta", "mel", "amora", "castanha", "iguaria")},
    "boticario": {"label": "Boticário", "who": "Seu Alambique", "text": "O que cura e o que dá pique.", "items": ("remedio", "guarana")},
    "atelie": {"label": "Ateliê", "who": "Mestra Agulha", "text": "Os baús maiores e os rastros. O que você compra fica na conta, para os próximos também."},
    "ferreiro": {"label": "Ferreiro", "who": "Mestre Bigorna", "text": "Equipamento novo todo dia, do tamanho dele. Vai para o baú."},
}


def stall_of(item: str) -> str | None:
    """A barraca que vende a comida ou o remédio `item` (a quitanda ou o boticário), para o objetivo da compra. O ferreiro
    e o ateliê vendem por outras ações."""
    if item in STALLS["quitanda"]["items"] or item in RARE_OF.values() or item == "bolo":
        return "quitanda"
    if item in STALLS["boticario"]["items"] or item in MEDS or item in ENERGY_ITEMS:
        return "boticario"
    return None


TRAIN_PLACE = "campo"  # o campo de treino: lá ele treina à toa e com amigos; o treino pedido é onde ele está (desde 03/12/2026)
DRILL_EVERY, DRILLS = 3 * HOUR, 4  # no campo, parado, ele repete sozinho o último treino: um a cada tanto, até tantos por visita
TOGETHER_K, TOGETHER_MAX = .1, 2  # treinar com amigos acordados no campo rende tanto a mais por amigo, até tantos
# o clima: cada lugar tem o seu, que muda a cada `WEATHER_STEP` (igual para todo mundo); cada elemento gosta de uns
# tempos e não gosta de outros (`LIKES`): gostando, a alegria cai mais devagar, ele descansa mais e bate mais forte na
# defesa; não gostando, o contrário
WEATHERS = {"sol": "Sol", "nublado": "Nublado", "chuva": "Chuva", "tempestade": "Tempestade", "neve": "Neve", "nevoa": "Névoa",
            "calor": "Calor", "vento": "Vento"}
CLIMATE = {
    "rancho": {"sol": 4, "nublado": 3, "chuva": 2, "vento": 1}, "praca": {"sol": 4, "nublado": 3, "chuva": 2, "vento": 1},
    "campo": {"sol": 4, "nublado": 3, "chuva": 2, "vento": 1}, "feira": {"sol": 4, "nublado": 3, "chuva": 2, "vento": 1},
    "pantano": {"chuva": 3, "nevoa": 4, "nublado": 2, "tempestade": 1}, "geleira": {"neve": 5, "vento": 3, "nublado": 2},
    "dunas": {"calor": 5, "sol": 3, "vento": 2}, "cidadela": {"tempestade": 3, "vento": 3, "sol": 2, "nublado": 2},
    "abismo": {"nevoa": 5, "nublado": 3, "tempestade": 1},
    "vulcao": {"calor": 5, "sol": 2, "nublado": 2, "vento": 1}, "praia": {"sol": 4, "chuva": 2, "vento": 2, "tempestade": 1},
    "bosque": {"chuva": 3, "nevoa": 3, "sol": 3, "nublado": 1}, "pico": {"neve": 4, "tempestade": 3, "vento": 2, "sol": 1},
    "gruta": {"nevoa": 5, "nublado": 3, "chuva": 1}, "pedreira": {"sol": 3, "vento": 3, "calor": 2, "nublado": 2},
    "forte": {"sol": 3, "nublado": 3, "vento": 2, "chuva": 2}, "arena": {"sol": 4, "nublado": 3, "vento": 2, "chuva": 1},
}
LIKES = {
    "brasa": {"calor": 1, "sol": 1, "chuva": -1, "neve": -1, "tempestade": -1}, "mare": {"chuva": 1, "tempestade": 1, "calor": -1},
    "folha": {"chuva": 1, "sol": 1, "neve": -1, "calor": -1}, "raio": {"tempestade": 1, "vento": 1, "nevoa": -1},
    "sombra": {"nevoa": 1, "nublado": 1, "sol": -1, "calor": -1}, "rocha": {"vento": 1, "neve": 1, "chuva": -1},
}
WEATHER_STEP = 3 * HOUR


def weather(place: str, ts: float) -> str:
    """O tempo de um lugar numa hora: a sorte é do lugar e do trecho de três horas, então é o mesmo para todo mundo."""
    climate = CLIMATE.get(place, CLIMATE["rancho"])
    rng = random.Random(f"{place}:{int(ts // WEATHER_STEP)}:clima")
    return rng.choices(list(climate), list(climate.values()))[0]


def weather_like(element: str | None, w: str) -> int:
    """1 quando o elemento gosta do tempo, -1 quando não gosta, 0 no resto."""
    return LIKES.get(element or "", {}).get(w, 0)


def weather_feel(state: dict, element: str | None, w: str) -> int:
    """O que ele sente com o tempo: o do elemento e o dele, de nascença (20/12/2026, o dono: "o que lida melhor na chuva
    ou no clima específico, faz ele melhorar quando tá nisso ou piorar em um clima contrário"). O tempo que ele adora
    (`birth.likes`) soma um, o que ele detesta (`birth.hates`) tira um, e o total fica entre -1 e 1. Pesa no humor e no
    descanso (`advance`) e no que ele decide sozinho (`autonomy`), nunca no dano."""
    birth = state.get("birth") or {}
    own = 1 if birth.get("likes") == w else -1 if birth.get("hates") == w else 0
    return max(-1, min(1, weather_like(element, w) + own))
CAUSES = {"fome": "de fome", "tristeza": "de tristeza", "velhice": "de velhice"}


LIVE = "retired_at IS NULL AND stash IS NULL"  # o bichinho ativo: nem no salão, nem na reserva
# o gacha: escolher de 1 a PULL_MAX cartas de uma pipeline; elas decidem o monstrinho, e as de fora puxam a raridade
PULL_MAX = 3
RESERVE = 12  # quantos cabem na reserva (onde o tempo não passa)
LUCK_SCALE = 30.0  # quantas cartas de fora fazem a sorte chegar a 63%
# a raridade do monstrinho: as estrelas, o quanto multiplica as forças do começo, o talento a mais (o treino rende mais a
# vida toda), o quanto cada nível dá em todas as forças (`level`, vezes o LEVEL_GAIN) e os dias de vida a mais. O
# talento e o nível fazem a raridade crescer com ele, em vez de ser só o empurrão do nascimento (16/11/2026)
MON_RARITIES = {
    "comum": {"label": "Comum", "stars": 1, "boost": 1.0, "talent": 0.0, "level": 1.0, "days": 0},
    "incomum": {"label": "Incomum", "stars": 2, "boost": 1.15, "talent": .1, "level": 1.25, "days": 3},
    "raro": {"label": "Raro", "stars": 3, "boost": 1.35, "talent": .2, "level": 1.5, "days": 7},
    "epico": {"label": "Épico", "stars": 4, "boost": 1.6, "talent": .4, "level": 2.0, "days": 12},
    "lendario": {"label": "Lendário", "stars": 5, "boost": 2.0, "talent": .6, "level": 2.5, "days": 20},
}
RARITY_V = 1  # a versão da regra da raridade: os de antes recebem o que os níveis já passados dariam a mais


class Limit(Exception):
    """O limite do dia (desafios, carinho no bichinho de alguém)."""


class PriceChanged(Exception):
    """O preço mudou entre o que a pessoa (ou o agente) viu e o toque: a rota responde 409 com o preço novo."""


# a troca do ativo (07/12/2026, a sugestão #44 da caixa e o dono: "um de graça por bichinho por dia e cada swap seguinte
# vai tendo custo exponencial", com a base em 2,5 mil): conta quem entra como o ativo, no dia; a primeira de cada bichinho
# é grátis, e cada uma depois dela custa `SWAP_BASE` vezes o dobro. Morar, tirar, a Arena e ler a ficha não pagam.
SWAP_FREE, SWAP_BASE = 1, 2_500
# as cotas do dia que andam com o ativo na troca (o bolso é da conta, então a cota também é): os energéticos e os
# remédios do boticário, a feira com limite por dia e o ferreiro. Antes cada bichinho tinha a sua, e a troca as
# multiplicava (a análise da #44: 3 energéticos por bichinho por dia, todos para o principal).
DAY_QUOTAS = ("boosts", "remedies", "meds", "shop", "smith")


# --- o que a semente decide -----------------------------------------------------------------------

def aptitude(seed: int, rarity: str = "comum") -> dict[str, float]:
    """O talento em cada força, de 0,6 a 1,6 (mais a raridade): o quanto o treino dela rende para este bichinho."""
    rng = random.Random(seed ^ 0xA9717)
    extra = MON_RARITIES.get(rarity, MON_RARITIES["comum"])["talent"]
    return {s: round(rng.uniform(.6, 1.6) + extra, 2) for s in STATS}


def level_gain(rarity: str, level: int, by_stage: bool = True) -> int:
    """O que os níveis até `level` dão em cada força (o nível 1 não dá nada): cada nível rende o da raridade vezes o da
    faixa em que ele cai (`LEVEL_STAGE_GAIN`, `GAIN_LEVELS`). A conta é do total, para a fração (o 1,25 do incomum, o décimo do veterano)
    não se perder nível a nível. `by_stage=False` é a conta de antes de 20/12/2026, sem a fase."""
    per = LEVEL_GAIN * MON_RARITIES.get(rarity, MON_RARITIES["comum"])["level"]
    level = max(1, level)
    if not by_stage:
        return math.floor((level - 1) * per)
    total = 0.0
    for key, start, end in zip(LEVEL_STAGE_GAIN, GAIN_LEVELS, GAIN_LEVELS[1:] + (math.inf,)):
        count = min(level, end - 1) - max(2, start) + 1
        if count > 0:
            total += count * LEVEL_STAGE_GAIN[key]
    return math.floor(round(total * per, 6))


def level_step(rarity: str, level: int) -> float:
    """O que o nível `level` rende em cada força, antes do arredondamento do total (a ficha mostra)."""
    return round(LEVEL_GAIN * MON_RARITIES.get(rarity, MON_RARITIES["comum"])["level"]
                 * LEVEL_STAGE_GAIN[[k for k, at in zip(LEVEL_STAGE_GAIN, GAIN_LEVELS) if level >= at][-1]], 3)


def luck(pool: int) -> float:
    """A sorte do gacha, de 0 a 1, pelas cartas de fora: nenhuma, nenhuma sorte; uma pipeline grande, quase toda."""
    return 1 - math.exp(-max(0, pool) / LUCK_SCALE)


def odds(pool: int) -> dict[str, float]:
    """A chance de cada raridade do monstrinho, pelas cartas que ficaram de fora da escolha. Escaneando uma carta sozinha
    (nenhuma de fora), sai comum; o lendário pede uma pipeline grande."""
    k = luck(pool)
    weights = {"comum": 100 - 80 * k, "incomum": 55 * k, "raro": 22 * k ** 1.3, "epico": 6 * k ** 2, "lendario": 2 * k ** 3}
    total = sum(weights.values())
    return {r: w / total for r, w in weights.items()}


def shiny_odds(pool: int, rare_card: bool = False) -> float:
    """A chance de sair brilhante: um em quarenta com a sorte toda, o dobro com carta rara entre as escolhidas."""
    return SHINY_RATE * luck(pool) * (2 if rare_card else 1)


def lifespan(seed: int) -> float:
    """Quanto ele vive, em segundos."""
    return random.Random(seed ^ 0x71DA).uniform(*SPAN_DAYS) * DAY


def edge(mine: str | None, theirs: str | None) -> int:
    """A roda dos elementos: 1 quando `mine` é forte contra `theirs`, -1 quando é fraco, 0 no resto."""
    if mine not in WHEEL or theirs not in WHEEL:
        return 0
    gap = (WHEEL.index(theirs) - WHEEL.index(mine)) % len(WHEEL)
    return 1 if gap in (1, 2) else -1 if gap in (4, 5) else 0


def taste(seed: int, element: str, item: str) -> float:
    """O quanto ele gosta de uma comida, de -1 (detesta) a 1 (adora): a semente, o guloso que ele é e o elemento (a
    comida do elemento dele agrada; a do elemento que o vence, não)."""
    if item == "racao":
        return 0.0
    if item in MEDS:
        return -.5
    value = random.Random(f"{seed}:gosto:{item}").uniform(-.5, .8) + (petbrain.temperament(seed)["guloso"] - 1) * .5
    of = ITEMS[item].get("element")
    if of and of == element:
        value += .6
    elif of and edge(of, element) > 0:
        value -= .7
    if item == "iguaria" or ITEMS[item].get("rarity"):
        value += .5 if item in ("iguaria", "bolo", "nectar") else .35
    return round(max(-1.0, min(1.0, value)), 2)


def taste_label(value: float) -> str:
    return "adora" if value >= .5 else "gosta" if value >= 0 else "torce o nariz" if value >= -.4 else "detesta"


def fondness(seed: int, element: str, kind: str) -> float:
    """O quanto ele gosta de um tipo de carinho ou de brincadeira, de 0,4 a 1,8."""
    if kind in PETTING:
        spec = PETTING[kind]
        value = petbrain.temperament(seed)[spec["trait"]]
        value *= 1.25 if element in spec["plus"] else .75 if element in spec["minus"] else 1.0
    else:
        stat = PLAYS[kind]["stat"]
        value = random.Random(f"{seed}:brinca:{kind}").uniform(.6, 1.4)
        value *= 1.25 if ELEMENTS[element]["pull"] == stat else .8 if ELEMENTS[element]["damp"] == stat else 1.0
    return round(max(.4, min(1.8, value)), 2)


def sensitivity(seed: int, element: str) -> float:
    """O quanto ele sente uma bronca."""
    return petbrain.temperament(seed)["sensivel"] * ELEMENTS[element]["tune"].get("bronca", 1.0)


# --- a personalidade -------------------------------------------------------------------------------

# o que cada traço vira quando ele cresce: o nome e o que ele faz por conta própria (do jovem em diante; mais no adulto)
PERSONAS = {
    "teimoso": {"label": "Teimoso", "text": "Às vezes treina o que quer em vez do que você pediu."},
    "curioso": {"label": "Curioso", "text": "À toa, sai sozinho para conhecer outro lugar."},
    "guloso": {"label": "Guloso", "text": "Com fome, come sozinho o que tem na sacola, às vezes a comida rara."},
    "carinhoso": {"label": "Carinhoso", "text": "Faz carinho sozinho nos bichinhos que encontra."},
    "valente": {"label": "Valente", "text": "Bate mais forte na defesa e, à toa, chama os outros para lutar de brincadeira."},
    "dorminhoco": {"label": "Dorminhoco", "text": "Cochila sozinho quando cansa, até no meio da defesa."},
    "sensivel": {"label": "Sensível", "text": "Volta para casa quando a defesa vai mal ou quando está triste."},
    "disciplinado": {"label": "Disciplinado", "text": "À toa, treina sozinho a força em que tem mais talento."},
    "mimado": {"label": "Mimado", "text": "Pede atenção: sem carinho, a alegria cai mais depressa."},
    "arisco": {"label": "Arisco", "text": "Não para quieto: sai sozinho do lugar com mais facilidade."},
    "sereno": {"label": "Sereno", "text": "Fica onde você deixou e, segurando a defesa, rende mais."},
}
STYLE_PERSONA = {"disciplinado": "disciplinado", "mimado": "mimado", "selvagem": "arisco", "equilibrado": "sereno"}
WILL_STEP = HOUR  # a personalidade decide hora a hora o que fazer sozinha
WILL_SLOTS = 24  # até um dia de decisões por conta (o resto passa sem nada)
AGE_WILL = {"filhote": 0.0, "jovem": .5, "adulto": 1.0, "veterano": .8}  # o quanto a personalidade age sozinha em cada fase
PERSONA_MIN = .3  # a força a partir da qual o traço aparece na ficha e começa a agir


OATH_FREE = .05  # a teimosia que o Juramento Livre põe


def stubborn(state: dict, now: float | None = None) -> float:
    """O quanto ele é teimoso, de 0 a 1: o pouco respeito, a criação (o mimado e o arisco) e o que a rede aprendeu a
    favor de teimar."""
    learned = state.get("learned", {})
    leaning = sum(v for k, v in learned.items() if k.endswith(">teima")) - sum(v for k, v in learned.items() if k.endswith(">obedece"))
    value = _clamp((60 - state["respect"]) / 60, 0, 1) * .6 + (.3 if state.get("style") in ("selvagem", "mimado") else 0) + max(0.0, leaning) * .4
    if state.get("vinculo"):  # o Vínculo (`petbond`): a Confiança tira ou põe teimosia, e a Autonomia alta põe um pouco
        value += petbond.stubborn_shift(state, state["vinculo"].get("at", 0.0) if now is None else now)
    if ((state.get("moments") or {}).get("oath") or {}).get("key") == "livre":  # o Juramento Livre decide sozinho
        value += OATH_FREE
    return round(_clamp(value, 0, 1), 2)


def personality(seed: int, state: dict) -> dict[str, float]:
    """A força de cada traço da personalidade, de 0 a 1: o temperamento (o lado de cima de cada eixo da ficha,
    `petidentity`) e a teimosia que a criação deu. Quanto ela age sozinha depende da fase (`AGE_WILL`)."""
    temper = petidentity.temper(state, seed)
    out = {k: round(_clamp((temper[k] - 1.0) / .5, 0, 1), 2) for k in ("curioso", "guloso", "carinhoso", "valente", "dorminhoco", "sensivel")}
    out["teimoso"] = stubborn(state)
    for style, key in STYLE_PERSONA.items():  # a marca do jeito como foi criado (do adulto em diante)
        out[key] = 1.0 if state.get("style") == style else 0.0
    return out


def will(state: dict) -> float:
    """O quanto a personalidade age sozinha agora: nada no filhote, metade no jovem, toda no adulto."""
    return AGE_WILL[stage_of(state["xp"])[0]]


def persona_view(seed: int, state: dict) -> list[dict]:
    """Os traços que aparecem na ficha: os fortes, do mais forte para o mais fraco, com o que cada um faz."""
    traits = personality(seed, state)
    return [{"key": k, "label": PERSONAS[k]["label"], "text": PERSONAS[k]["text"], "level": v}
            for k, v in sorted(traits.items(), key=lambda kv: -kv[1]) if v >= PERSONA_MIN][:3]


def habits(row: sqlite3.Row, state: dict, now: float) -> dict:
    """O que ele gosta de fazer à toa, na cena: o peso de cada atividade, pela personalidade, pelo elemento, pelo corpo, pelo
    jeito como foi criado e por como ele está agora. A página sorteia com esses pesos (e só desenha: nada disso muda o
    estado dele)."""
    p = personality(row["seed"], state)
    el, body, style = row["element"], _body_family(state), state.get("style")
    tired = _clamp(1 - state["energy"] / 70, 0, 1)
    hungry = _clamp(1 - state["food"] / 80, 0, 1)
    sad = _clamp(1 - state["joy"] / 75, 0, 1)
    acts = {
        "passear": 1.0,
        "explorar": .3 + .9 * p["curioso"],
        "cheirar": .2 + .6 * p["guloso"] + (.6 if el == "folha" else 0),
        "forragear": .1 + .5 * p["guloso"] + 1.2 * hungry,
        "cochilar": .1 + .8 * p["dorminhoco"] + 1.6 * tired,
        "brincar": (.4 + .6 * p["curioso"] + (.5 if el == "raio" else 0)) * (1 - .7 * sad),
        "agua": .1 + (1.2 if el == "mare" else 0) + (.8 if body == "anfibio" else 0),
        "aquecer": .05 + (1.2 if el == "brasa" else 0),
        "escalar": .1 + .5 * p["valente"] + (.8 if el == "rocha" else 0) + (.6 if body in ("golem", "inseto") else 0),
        "esconder": .1 + .8 * p["sensivel"] + (.8 if el == "sombra" else 0) + .6 * sad,
        "correr": .1 + (.9 if el == "raio" else 0) + min(.6, state["stats"]["velocidade"] / 400),
        "treinar": .1 + .6 * p["valente"] + (.7 if style == "disciplinado" else 0) + .3 * p["teimoso"],
        "sentar": .2 + .5 * p["dorminhoco"] + (.6 if style == "equilibrado" else 0) + .6 * sad,
        "voar": .9 if body == "ave" else 0.0,
        "flutuar": .9 if body == "fantasma" else 0.0,
        "pular": .8 if body == "anfibio" else 0.0,
        "social": (.3 + .9 * p["carinhoso"] + .4 * p["valente"] + (.5 if style == "mimado" else 0)) * (1 - .6 * sad),
        "poder": (.2 + .6 * p["valente"] + .3 * p["curioso"] + (.5 if style == "disciplinado" else 0)) * (1 - .7 * tired),
    }
    w = weather(state["place"], now) if now else "sol"
    like = weather_like(el, w)
    if like < 0:  # o tempo de que ele não gosta: se esconde e cochila mais
        acts["esconder"] += 1.0 + (.8 if w == "tempestade" else 0) * (1 + p["sensivel"])
        acts["cochilar"] += .6 + (.8 * p["dorminhoco"] if w in ("chuva", "neve") else 0)
    elif like > 0:  # o de que gosta: brinca e corre mais
        acts["brincar"] += .8
        acts["correr"] += .5 + (.6 if w == "tempestade" else 0) * p["valente"]
    if w == "nevoa":
        acts["explorar"] += 1.0 * p["curioso"]
    if state["place"] == "rancho":  # em casa, ele usa os itens postos (dorme na cama, brinca com a bola, come no comedouro)
        for key, _ in state.get("home") or []:
            use = petranch.ITEMS.get(key, {}).get("use")
            if use in acts:
                acts[use] += .5
    if state["place"] == TRAIN_PLACE:  # no campo, ele treina à toa nos cantos de cada força
        acts["treinar"] += 1.2 + .6 * p["valente"]
        acts["poder"] += .3
        acts["cochilar"] *= .6
    return {"acts": {k: round(v, 2) for k, v in acts.items() if v > 0}, "traits": p, "will": will(state),
            "rhythm": rhythm(row, state, p), "weather": like}


def rhythm(row: sqlite3.Row, state: dict, traits: dict[str, float] | None = None) -> dict:
    """O ritmo dele na cena: de quantos em quantos quadros pisca (`blink`), quantos quadros dura cada respiração
    (`breathe`), o passo (`pace`, 1 é o comum) e o pulinho ao andar (`hop`, em pixels). Um pouco é dele (do jeito
    sorteado) e o resto é a personalidade: o dorminhoco e o sereno são devagar; o arisco, o curioso e o mimado,
    agitados; o golem pesa, e quem voa ou pula quica."""
    p = traits or personality(row["seed"], state)
    rng = random.Random(f"{row['id']}:{row['seed']}:ritmo")
    body = _body_family(state)
    calm = min(1.5, p["dorminhoco"] + .6 * p["sereno"])
    lively = min(1.5, .8 * p["arisco"] + .6 * p["curioso"] + .5 * p["mimado"])
    blink = rng.randint(22, 46) * (1 + .6 * calm) / (1 + .5 * lively)
    breathe = 4 + round(1.6 * calm) - (1 if lively >= .8 else 0) + rng.randrange(2)
    pace = rng.uniform(.85, 1.15) * (1 - .25 * min(1.0, calm)) * (1 + .3 * min(1.0, lively)) * (.8 if body == "golem" else 1.0)
    hop = 0 if body in ("serpente", "fantasma") else min(2, round(rng.random() * .6 + .9 * lively + (.8 if body in ("ave", "inseto", "anfibio") else 0)))
    return {"blink": round(blink), "breathe": max(2, breathe), "pace": round(pace, 2), "hop": hop}


# --- o estado e o tempo ---------------------------------------------------------------------------

def _ts(now: float | None) -> float:
    return time.time() if now is None else float(now)


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def _day(ts: float) -> str:
    return datetime.fromtimestamp(ts).date().isoformat()


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def _fresh(stats: dict[str, int], now: float, seed: int, aff: dict[str, float] | None = None, body: str | None = None) -> dict:
    return {"v": 2, "at": now, "body": body or petart.body_of(seed, "neutro"), "shiny": False, "born": now, "span": lifespan(seed), "food": 70.0, "joy": 70.0, "energy": 80.0, "health": 100.0,
            "spoil": RAISE_START, "respect": RAISE_START, "stats": stats, "xp": 0, "skill": dict.fromkeys(STATS, 0.0),
            "trained": dict.fromkeys(STATS, 0.0), "items": dict(START_ITEMS), "coins": START_COINS, "aff": dict(aff or {}),
            "element2": None, "stim": {}, "habit": {}, "learned": {}, "last": None, "game": None, "expect": .5,
            "sleep_until": 0.0, "trophies": 0, "wins": 0, "losses": 0, "form": None, "style": None, "form2": None,
            "place": "rancho", "stay": {"at": now, "finds": 0}, "dead": None, "warn": {}, "n": 0, "rarity_v": RARITY_V,
            "quirks": roll_quirks(random.Random(f"{seed}:{now}:jeito")), "fed": 70.0, "deeds": {}, "xp_v": 2, "level": 1,
            "level_got": 0, "gain_v": GAIN_V, "talents": [], "identity": petidentity.from_seed(seed)}


def _rescale(xp: float) -> int:
    """A experiência de antes dos níveis no tamanho de agora, sem mudar a fase: cada trecho entre duas fases vira o
    trecho delas agora (o veterano segue, oito por um)."""
    new = XP_OLD_STAGES
    for i in range(3):
        if xp < XP_OLD[i + 1]:
            return round(new[i] + (xp - XP_OLD[i]) * (new[i + 1] - new[i]) / (XP_OLD[i + 1] - XP_OLD[i]))
    return round(new[3] + (xp - XP_OLD[3]) * 8)


def roll_quirks(rng: random.Random) -> dict:
    """O jeito do corpo, sorteado no nascimento (os iguais da mesma espécie se distinguem por ele): de que lado, a orelha
    caída, a mancha num olho, o dente torto e, raro, os olhos de duas cores."""
    return {"side": rng.randrange(2)} | {k: True for k, p in QUIRKS.items() if rng.random() < p}


def marks(state: dict) -> dict:
    """A história no corpo: as cicatrizes das lutas perdidas, a barriga (ou o magrinho) pelo quanto ele come e a
    medalha do recorde dele na defesa."""
    out: dict = {}
    scars = sum(state.get("losses", 0) >= n for n in SCARS)
    if scars:
        out["scar"] = scars
    fed = state.get("fed", 60.0)
    if stage_of(state["xp"])[0] != "filhote":
        if fed >= FAT:
            out["fat"] = True
        elif fed <= THIN:
            out["thin"] = True
    best = state.get("deeds", {}).get("defense", 0)
    medal = next((m for n, m in MEDALS if best >= n), None)
    if medal:
        out["medal"] = medal
    return out


def _art_hue(path: Path) -> float | None:
    """O tom (em graus) que manda na arte de uma carta: o mais forte entre as cores vivas da ilustração (o alto da
    carta, sem a moldura). Nada, se a arte é quase sem cor."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            im = im.convert("RGB")
            w, h = im.size
            art = im.crop((int(.08 * w), int(.07 * h), int(.92 * w), int(.52 * h))).resize((32, 20))
    except Exception:
        return None
    bins = [0.0] * 36
    data = art.tobytes()
    for i in range(0, len(data) - 2, 3):
        hh, ss, vv = colorsys.rgb_to_hsv(data[i] / 255, data[i + 1] / 255, data[i + 2] / 255)
        if ss > .3 and vv > .25:
            bins[int(hh * 36) % 36] += ss * vv
    if sum(bins) < 8:
        return None
    best = max(range(36), key=lambda i: (bins[i - 1] + 2 * bins[i] + bins[(i + 1) % 36], -i))
    return best * 10.0 + 5.0


def origin_hues(con: sqlite3.Connection, card_ids: list[str]) -> list[float]:
    """O tom da arte de cada carta de origem (as que têm imagem), na ordem: vira a cor do enfeite e da barriga."""
    if ART_DIR is None or not card_ids:
        return []
    out = []
    for cid in card_ids:
        card = con.execute("SELECT id, set_code FROM cards WHERE id = ?", (cid,)).fetchone()
        if card is None:
            continue
        try:
            ext = games.of_code(card["set_code"]).image_ext
        except Exception:
            ext = ".jpg"
        hue = _art_hue(ART_DIR / card["set_code"] / f"{card['id']}{ext}")
        if hue is not None:
            out.append(hue)
    return out[:2]


def _origin(con: sqlite3.Connection, row: sqlite3.Row, state: dict) -> list[float]:
    """A cor das cartas de origem. Quem veio antes do gacha usa a mais marcante da pipeline de que nasceu que tenha
    imagem (a promo sem imagem baixada passa a vez para a seguinte)."""
    ids = [c["id"] for c in state.get("cards") or []]
    if ids or not row["run_id"]:
        return origin_hues(con, ids)
    found = con.execute("SELECT c.card_id, k.rarity, k.game, COALESCE(c.price_usd, k.usd) AS usd FROM collection c"
                        " JOIN cards k ON k.id = c.card_id WHERE c.run_id = ?", (row["run_id"],)).fetchall()

    def rank(r):
        try:
            return games.get(r["game"] or "lorcana").rarity_rank(r["rarity"])
        except Exception:
            return 0
    for r in sorted(found, key=lambda r: (rank(r), r["usd"] or 0, r["card_id"]), reverse=True)[:12]:
        if hues := origin_hues(con, [r["card_id"]]):
            return hues
    return []


def _upgrade(row: sqlite3.Row, state: dict, now: float) -> dict:
    """Traz para o formato atual o estado de um bichinho de antes (o da primeira versão, sem saúde nem lugares). O tempo
    parado não é cobrado: ele recomeça alimentado, de `now`."""
    if state.get("v") == 2:
        state.setdefault("body", petart.body_of(row["seed"], row["element"]))  # o corpo chegou depois (16 bits)
        state.setdefault("shiny", False)
        state.setdefault("rarity", "comum")  # o gacha chegou depois: os de antes são comuns
        state.setdefault("cards", [])
        if "quirks" not in state:  # o jeito chegou depois: sorteado uma vez, do id e da semente (fica sempre o mesmo)
            state["quirks"] = roll_quirks(random.Random(f"{row['id']}:{row['seed']}:jeito"))
        state.setdefault("fed", max(40.0, min(70.0, state.get("food", 60.0))))
        if state.get("xp_v") != 2:  # os níveis chegaram depois: a experiência de antes muda de tamanho, na mesma fase
            state["xp"] = _rescale(state.get("xp", 0))
            state["xp_v"], state["level"] = 2, level_of(state["xp"])
        if state.get("rarity_v") != RARITY_V:  # a raridade passou a valer em cada nível: a diferença dos que ele já passou
            level = state.get("level") or 1
            extra = level_gain(state["rarity"], level, by_stage=False) - (level - 1) * LEVEL_GAIN
            for stat in STATS:
                _gain(state, stat, extra)
            state["rarity_v"] = RARITY_V
        if state.get("gain_v") != GAIN_V:  # o ganho por fase (20/12/2026), convertido uma vez (21/12/2026, o dono: "converter
            # me parece mais justo"): as forças perdem o que os níveis deram a mais pela conta de antes, para quem já jogou e quem
            # chega depois ficarem iguais no mesmo nível. O treino, os itens e a árvore não mudam
            level = state.get("level") or 1
            had = state.get("level_got", level_gain(state["rarity"], level, by_stage=False))
            now_gain = level_gain(state["rarity"], level)
            if had > now_gain:  # só quem passou do 200 (até o 199 as duas contas dão o mesmo)
                for stat in STATS:
                    state["stats"][stat] = max(1, state["stats"][stat] - (had - now_gain))
            state["level_got"], state["gain_v"] = now_gain, GAIN_V
        if "retired_at" in row.keys() and row["retired_at"] is None:
            pettalents.migrate(state)
        petidentity.ensure(state, row["seed"])  # a ficha v2 (19/12/2026): a do nascimento, igual ao que ele era
        petbirth.ensure(state, row["seed"], row["element"], aptitude(row["seed"], state.get("rarity", "comum")),
                        state["identity"]["base"])  # o Nascimento (os traços, onde o jeito rende), uma vez
        petbirth.discover(state, now)  # o traço escondido aparece quando ele vive um contexto em que pesa
        if not state.get("dead") and ("retired_at" not in row.keys() or row["retired_at"] is None):
            # o momento que esperou demais: ele decide sozinho, pelo jeito dele (a linha do diário sai no `_save`)
            petmoments.settle(state, row["seed"], stage_of(state["xp"])[0], row["name"], now)
            opened = petmoments.check_life(state, level_of(state["xp"]), now)  # passar de quem veio antes, o fim chegando
            if opened:  # a linha e o aviso saem no `_save` (`_moment_diary`)
                text = petmoments.opened_line(row["name"], opened)
                book = petmoments.book(state)
                book["diary"].append(text)
                book.setdefault("tell", []).append(text)
            if (state.get("moments") or {}).get("marks", {}).get("traumatizado"):  # o Traumatizado sara com o cuidado
                petmoments.heal_by_care(state, petbond.trust(state, now), now)
        return state
    try:
        born = datetime.fromisoformat(row["born_at"]).timestamp()
    except (TypeError, ValueError):
        born = now
    base = _fresh(state.get("stats") or dict.fromkeys(STATS, 10), now, row["seed"], body=petart.body_of(row["seed"], row["element"]))
    treats = state.pop("treats", None) or {}
    for key, value in state.items():
        if key in base and key not in ("at", "items"):
            base[key] = value
    base["xp"] = _rescale(base["xp"])  # a experiência da primeira versão, no tamanho dos níveis
    base["level"] = level_of(base["xp"])
    base["level_got"] = level_gain(base.get("rarity", "comum"), base["level"], by_stage=False)
    base.update(born=min(born, now), at=now, food=max(50.0, base["food"]), joy=max(50.0, base["joy"]),
                items={"biscoito": int(treats.get("petisco", 0)), "iguaria": int(treats.get("iguaria", 0))})
    base["span"] = max(base["span"], now - base["born"] + 30 * DAY)  # quem veio de antes ganha pelo menos mais um mês
    if row["element"] in WHEEL:
        base["aff"] = {row["element"]: 2 * AFF_MIN}
    stage = stage_of(base["xp"])[0]
    ranked = sorted(STATS, key=lambda s: -base["stats"][s])
    if stage != "filhote":
        base["form"] = base["form"] if base["form"] in STATS else ranked[0]
    else:
        base["form"] = None
    if stage in ("adulto", "veterano"):
        base["style"] = _style(base)
    if stage == "veterano":
        base["form2"] = next(s for s in ranked if s != base["form"])
    if "retired_at" in row.keys() and row["retired_at"] is None:
        if state.get("talent_tree"):
            base["talent_tree"] = state["talent_tree"]
            base["talents_before_tree"] = state.get("talents_before_tree", [])
        pettalents.migrate(base)
        for key in ("paths", "path_due"):
            if key in state:
                base[key] = state[key]
    return base


def advance(state: dict, now: float, element: str = "neutro") -> dict:
    """Leva o estado até `now`, em passos: as barras, a saúde, o que o lugar dá e, se for o caso, a morte (`dead`)."""
    if state["dead"]:
        return state
    place = PLACES.get(state["place"], PLACES["rancho"])
    home = state["place"] == "rancho"
    fx = petranch.effects(state.get("home") or [], element) if home else petranch.NONE  # os itens do rancho valem com ele em casa
    food_k = (.8 if element == "folha" else 1.0) * fx["food"] / FOOD_SPAN
    joy_k = (.6 if state["place"] == "praca" else 1.0) * (.8 if element == "sombra" else 1.0) * (1.2 if state.get("style") == "mimado" else 1.0) * fx["joy"] / JOY_SPAN
    rest_k = (1.25 if home else 1.0) * (1.3 if element == "raio" else 1.0) * fx["rest"]
    ill_k = .8 if element == "rocha" else 1.0
    hostile = bool(place.get("element")) and edge(place["element"], element) > 0  # o Vulcão desgasta quem é da Folha
    kin = place.get("element") == element  # no lugar do elemento dele, ele sara mais depressa
    t, end = state["at"], now
    start = t
    feel = (petlean._axes(state) or {}).get("emocao", 0.0)  # à noite o intenso fica triste mais depressa, o estável menos
    while t < end and not state["dead"]:
        dt = min(STEP, end - t)
        like = weather_feel(state, element, weather(state["place"], t))  # o tempo do lugar: gostando, a alegria cai menos e ele descansa mais
        if t + dt > state["born"] + state["span"]:
            dt = max(0.0, state["born"] + state["span"] - t)
        asleep = min(dt, max(0.0, state["sleep_until"] - t))
        if asleep > 0 and petmind.pending(state):  # o sono firma as lições de luta do dia (`petmind`)
            petmind.consolidate(state, t)
        if asleep > 0 and petidentity.diet_pending(state):  # e a comida do dia (`petidentity.settle_diet`)
            petidentity.settle_diet(state, state["identity"]["seed"], t, stage_of(state["xp"])[0])
        if asleep > 0:  # dormindo, ele acorda quando a energia para de subir: encheu (100) ou bateu no teto (ritmo zero)
            rate = 100 * rest_k * (1.2 if like > 0 else .85 if like < 0 else 1.0) / ENERGY_ASLEEP
            if state["energy"] >= 100 or rate <= 0:
                state["sleep_until"], asleep = t, 0.0
            elif state["energy"] + rate * asleep >= 100:
                asleep = (100 - state["energy"]) / rate
                state["sleep_until"] = t + asleep
        awake = dt - asleep
        state["food"] = _clamp(state["food"] - 100 * (awake + asleep / 2) * food_k)
        state["fed"] = state.get("fed", 60.0) + (state["food"] - state.get("fed", 60.0)) * min(1.0, dt / FED_TAU)
        state["joy"] = _clamp(state["joy"] - 100 * awake * joy_k * (.6 if like > 0 else 1.4 if like < 0 else 1.0)
                              * (1 + .3 * feel if feel and petlean.is_night(t) else 1.0))
        state["energy"] = _clamp(state["energy"] + 100 * rest_k * (1.2 if like > 0 else .85 if like < 0 else 1.0)
                                 * (awake / ENERGY_AWAKE + asleep / ENERGY_ASLEEP))
        sad = 1.0 if state["joy"] <= 0 else .5 if state["joy"] < SAD else 0.0
        if state["food"] <= 0 or sad or hostile:
            lost = (dt / STARVE if state["food"] <= 0 else 0) + sad * dt / GRIEF + (dt / WORN if hostile else 0)
            state["health"] = _clamp(state["health"] - 100 * lost * ill_k)
        elif state["food"] > HEAL_FOOD and state["joy"] > HEAL_JOY:
            state["health"] = _clamp(state["health"] + 100 * dt * (1.5 if home or kin else 1.0) * fx["heal"] / HEAL)
        if fx["age"]:  # a fonte da juventude: em casa, parte do tempo não conta para a velhice
            state["span"] += dt * fx["age"]
        t += dt
        if state["health"] <= 0:
            state["dead"] = {"at": t, "cause": "fome" if state["food"] <= 0 else "tristeza"}
        elif t >= state["born"] + state["span"]:
            state["dead"] = {"at": t, "cause": "velhice"}
    stay = state["stay"]
    if place.get("element") and not state["dead"]:  # o lugar de um elemento: os achados (a afinidade vem só do que se escolhe)
        spent = max(0.0, now - stay["at"])
        finds = min(STAY_FINDS, int(spent // STAY_FIND)) - stay["finds"]
        for k in range(max(0, finds)):  # cada achado pode ser a comida rara do lugar (a sorte é da hora em que ele chegou)
            rare = random.Random(f"{stay['at']}:{stay['finds'] + k}:achado").random() < PLACES[state["place"]].get("rare", PLACE_RARE)
            key = RARE_OF[place["element"]] if rare else place["item"]
            state["items"][key] = state["items"].get(key, 0) + 1
        if finds > 0:
            stay["finds"] += finds
    if home and not state["dead"] and (fx["timed"] or fx["mold"]):
        _home_tick(state, t - start, fx, element)
    if state["place"] == TRAIN_PLACE and not state["dead"]:  # no campo, parado, ele repete sozinho o último treino
        drills = min(DRILLS, int(max(0.0, now - stay["at"]) // DRILL_EVERY)) - stay.get("drills", 0)
        if drills > 0:
            stat = drill_stat(state)
            for _ in range(drills):
                _gain(state, stat, 1)
                state["skill"][stat] = round(min(1.0, state["skill"][stat] + .01), 3)
                state["trained"][stat] = round(state["trained"][stat] + .2, 2)
                state["xp"] += 1
            stay["drills"] = stay.get("drills", 0) + drills
    if petmind.due(state, now):  # um dia e meio sem sono: o rascunho firma assim mesmo
        petmind.consolidate(state, now, "cansaco")
    if petidentity.diet_pending(state) and now - (state["identity"].get("diet_night") or {}).get("at", state["born"]) >= petmind.DRAFT_MAX:
        petidentity.settle_diet(state, state["identity"]["seed"], now, stage_of(state["xp"])[0])  # sem sono, a comida firma também
    state["at"] = max(state["at"], state["dead"]["at"] if state["dead"] else now)
    return state


def _home_tick(state: dict, spent: float, fx: dict, element: str) -> None:
    """O que os itens do rancho fazem de tempos em tempos com ele em casa: colher, a afinidade, a prática, a experiência
    e o costume (a ligação da rede que cada item molda). Cada item conta o tempo dele em `state.home_t`."""
    clock = state.setdefault("home_t", {})
    by_element = {p["element"]: p["item"] for p in PLACES.values() if p.get("element")}
    for key, what, hours, arg in fx["timed"]:
        acc = clock.get(key, 0.0) + spent
        n = int(acc // (hours * HOUR))
        clock[key] = acc - n * hours * HOUR
        for _ in range(min(n, petranch.MAKE_CAP) if what == "make" else n):  # o que se colhe tem teto (o rancho não entope)
            if what == "make":
                got = {"elemento": by_element.get(element, "biscoito"), "rara": RARE_OF.get(element, "bolo")}.get(arg, arg)  # o sem elemento: o bolo (nem vida nem energia)
                state["items"][got] = state["items"].get(got, 0) + 1
            elif what == "aff":
                state["aff"][arg] = round(state["aff"].get(arg, 0.0) + 1, 2)
            elif what == "skill":
                stat = min(STATS, key=lambda s: (state["skill"][s], s))
                state["skill"][stat] = round(min(1.0, state["skill"][stat] + .01), 3)
            else:
                state["xp"] += 1
    if fx["mold"]:  # o costume: viver perto do item muda aos poucos a cabeça dele
        acc = clock.get("mold", 0.0) + spent
        n = int(acc // petranch.MOLD_EVERY)
        clock["mold"] = acc - n * petranch.MOLD_EVERY
        if n:
            state["learned"] = petbrain.mold(state["learned"], fx["mold"], min(n, 4))
    for key in [k for k in clock if k != "mold" and k not in {t[0] for t in fx["timed"]}]:
        clock.pop(key)  # o item que saiu do rancho recomeça a conta quando voltar


def _home_fx(state: dict, element: str) -> dict:
    """O que os itens do rancho fazem agora (nada, longe de casa)."""
    return petranch.effects(state.get("home") or [], element) if state["place"] == "rancho" else petranch.NONE


def drill_stat(state: dict) -> str:
    """O que ele treina sozinho no campo: o último treino que o dono pediu (ou, sem nenhum, o que ele mais treinou)."""
    last = state.get("last") or {}
    return last["stat"] if last.get("stat") in STATS else max(STATS, key=lambda s: (state["trained"][s], s))


def asleep(state: dict, now: float) -> bool:
    return state["sleep_until"] > now


def bond(state: dict) -> float:
    """O vínculo, de 0 a 100: a média do mimo (carinho, petisco) e do respeito (treino, bronca justa)."""
    return (state["spoil"] + state["respect"]) / 2


def stage_of(xp: int) -> tuple[str, str, int]:
    return [s for s in STAGES if xp >= s[2]][-1]


def train_yield(xp: float) -> float:
    """O quanto o treino rende no nível de quem tem `xp`: mais no começo, menos no fim (`TRAIN_YIELD`)."""
    level = level_of(xp)
    return [k for n, k in TRAIN_YIELD if level >= n][-1]


def age_days(state: dict, now: float) -> int:
    return int(max(0.0, (state["dead"]["at"] if state["dead"] else now) - state["born"]) // DAY)


SPOIL_ADORE = 3  # o mimo da comida que ele adora (a que ele só gosta dá 2): o dono, 21/12/2026, "dar algo que ele gosta demais mima ele"
RAISE_START = 30.0  # o mimo e o respeito de quem nasce (o vínculo de 30 fica abaixo do Arisco: a criação é que tira)
STYLE_WILD = 35  # o vínculo (a média do mimo e do respeito) abaixo do qual ele sai Arisco
STYLE_GAP = 12  # a diferença entre o mimo e o respeito acima da qual ele sai Dengoso ou Disciplinado
STYLE_NEAR = 5  # quantos pontos de mimo ou de respeito fazem a ficha dizer "quase" outro jeito


def _style(state: dict) -> str:
    """O jeito como foi criado, pelo mimo, pelo respeito e pelo vínculo."""
    if bond(state) < STYLE_WILD:
        return "selvagem"
    if state["spoil"] - state["respect"] > STYLE_GAP:
        return "mimado"
    if state["respect"] - state["spoil"] > STYLE_GAP:
        return "disciplinado"
    return "equilibrado"


def raising(state: dict) -> dict:
    """A criação dele à vista do dono (a sugestão de 07/12/2026: "quem cria um filhote para uma forma rara não tem como
    saber se está no caminho certo"): o mimo e o respeito separados, o jeito que sairia hoje (ou o que saiu) e o jeito
    vizinho, quando bastam até `STYLE_NEAR` pontos de um dos dois para virar."""
    now = _style(state)
    near = None
    for step in range(1, STYLE_NEAR + 1):
        for key, sign in (("spoil", 1), ("spoil", -1), ("respect", 1), ("respect", -1)):
            other = _style(state | {key: _clamp(state[key] + sign * step)})
            if other != now:
                near = other
                break
        if near:
            break
    locked = state.get("style") in STYLES
    return {"spoil": round(state["spoil"]), "respect": round(state["respect"]), "locked": locked,
            "style": state["style"] if locked else now, "label": STYLES[state["style"] if locked else now],
            "near": None if locked or near is None else STYLES[near], "at": STAGE_LEVELS[2],
            "wild": STYLE_WILD, "gap": STYLE_GAP}


def _body_family(state: dict) -> str | None:
    body = state.get("body")
    return "anfibio" if body == petart.petcuia.BODY else body


def _species_label(state: dict) -> str | None:
    return petart.petcuia.LABEL if state.get("body") == petart.petcuia.BODY else None


def kind_label(state: dict) -> str | None:
    """A forma dele em palavras: "Sábio Arisco", "Alado"; a forma rara, quando despertou, no lugar ("Fênix")."""
    if state.get("rare_form") in RARE_FORMS:
        return RARE_FORMS[state["rare_form"]]["label"]
    parts = [FORMS.get(state["form"]), STYLES.get(state["style"])]
    return " ".join(p for p in parts if p) or None


def _awaken(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """A forma rara: crescido, com a forma, o jeito e o elemento de uma das combinações, ele desperta (uma vez, para
    sempre): o desenho muda, ganha força em tudo, e o diário e o sino contam."""
    if state.get("rare_form") or stage_of(state["xp"])[0] not in ("adulto", "veterano"):
        return False
    key = next((k for k, f in RARE_FORMS.items() if (f["element"], f["form"], f["style"]) == (row["element"], state["form"], state["style"])), None)
    if key is None:
        return False
    state["rare_form"] = key
    for stat in STATS:
        _gain(state, stat, RARE_GAIN)
    text = f"{row['name']} despertou uma forma rara: {RARE_FORMS[key]['label']}! +{RARE_GAIN} em todas as forças."
    _event(con, row, "rare", text, now)
    notify.add(con, row["user_id"], "pet", text, link="#/inicio/bichinho")
    return True


def _ranked(state: dict) -> list[str]:
    """As forças pelo que ele mais treinou (no empate, pela força): a primeira vira a forma dele quando fica jovem."""
    trained, stats = state.get("trained") or {}, state.get("stats") or {}
    return sorted(STATS, key=lambda s: (-trained.get(s, 0), -stats.get(s, 0)))


def album(con: sqlite3.Connection, user_id: int) -> dict:
    """As formas raras da conta, por elemento: as que algum bichinho dela já despertou (com quem) e as que faltam, só com
    "???"; as combinações já tentadas (a forma e o jeito dos que cresceram, com quem e se deu uma forma rara); e a dos que
    ainda crescem, com o que já está decidido e o que ele seria se decidisse hoje. O elemento do bichinho de agora vem
    primeiro."""
    found: dict[str, str] = {}
    tried: dict[tuple[str, str, str], dict] = {}
    going: dict[str, list[dict]] = {}
    waiting: list[str] = []
    active_element = None
    for r in con.execute("SELECT name, element, retired_at, stash, state FROM pets WHERE user_id = ? ORDER BY stash IS NOT NULL, id",
                         (user_id,)):
        state = json.loads(r["state"])
        key, element = state.get("rare_form"), r["element"]
        alive = r["retired_at"] is None and not state.get("dead")
        if alive and r["stash"] is None:
            active_element = element
        if key in RARE_FORMS and key not in found:
            found[key] = r["name"]
        if element not in WHEEL:  # sem elemento ainda: a combinação dele só conta quando despertar
            if alive:
                waiting.append(r["name"])
            continue
        form, style = state.get("form"), state.get("style")
        if form in FORMS and style in STYLES:
            one = tried.setdefault((element, form, style), {"form": FORMS[form], "style": STYLES[style], "names": [], "rare": None})
            one["names"].append(r["name"])
            if key in RARE_FORMS:
                one["rare"] = RARE_FORMS[key]["label"]
        elif alive:  # ainda cresce: a forma e o jeito saem nos níveis das fases; até lá, o que ele seria hoje
            lean_form = form if form in FORMS else _ranked(state)[0]
            lean_style = _style(state) if "spoil" in state and "respect" in state else "equilibrado"
            going.setdefault(element, []).append({"name": r["name"], "active": r["stash"] is None, "form": FORMS.get(form),
                                                  "form_lean": FORMS[lean_form], "style_lean": STYLES[lean_style],
                                                  "_combo": (element, lean_form, lean_style)})
    order = list(dict.fromkeys(f["element"] for f in RARE_FORMS.values()))
    if active_element in order:
        order.remove(active_element)
        order.insert(0, active_element)
    groups = []
    for element in order:
        forms = []
        for key, f in RARE_FORMS.items():
            if f["element"] != element:
                continue
            hit = key in found
            forms.append({"key": key, "found": hit, "label": f["label"] if hit else "???", "by": found.get(key),
                          "combo": f"{FORMS[f['form']]} e {STYLES[f['style']]}" if hit else None, "text": f["text"] if hit else None})
        mine = [t for (e, *_), t in tried.items() if e == element]
        on = going.get(element, [])
        for g in on:
            seen = tried.get(g.pop("_combo"))
            g["seen"] = ({"rare": seen["rare"]} if seen else None)
        groups.append({"key": element, "label": ELEMENTS[element]["label"], "forms": forms, "found": sum(f["found"] for f in forms),
                       "tries": mine, "going": on, "combos": len(FORMS) * len(STYLES), "form_at": STAGE_LEVELS[1], "style_at": STAGE_LEVELS[2]})
    return {"found": len(found), "total": len(RARE_FORMS), "elements": groups, "waiting": waiting}


def scene_version(place: str | None) -> int:
    """Sobe a cada efeito novo de um bichinho no lugar (`_shown`): quem escuta o `ao-vivo` busca o bichinho de novo."""
    return _SCENE_VER.get(place, 0) if place else 0


def _shown(state: dict, out: dict, now: float) -> bool:
    """Guarda o efeito da cena do que ele acabou de fazer, para os outros do lugar verem (`SHOWN_FX`). Devolve se guardou:
    quem chama avisa o lugar (`_scene_bump`) depois de gravar."""
    fx = out.get("fx")
    if not fx or fx.get("kind") not in SHOWN_FX:
        return False
    state["shown"] = {"fx": {k: fx[k] for k in SHOWN_KEYS if k in fx}, "at": now}
    return True


def _scene_bump(place: str) -> None:
    with _SCENE_LOCK:
        _SCENE_VER[place] = _SCENE_VER.get(place, 0) + 1


def shown_of(state: dict, now: float) -> dict | None:
    """O efeito recente dele, com `ago` (os segundos desde que começou): a página começa a animação do mesmo quadro."""
    s_ = state.get("shown")
    if not s_ or not 0 <= now - s_["at"] < SHOWN_FOR:
        return None
    return {"fx": s_["fx"], "ago": round(now - s_["at"], 2), "at": s_["at"]}


def active(con: sqlite3.Connection, user_id: int) -> sqlite3.Row | None:
    return con.execute("SELECT * FROM pets WHERE user_id = ? AND retired_at IS NULL AND stash IS NULL ORDER BY id DESC LIMIT 1",
                       (user_id,)).fetchone()


def _plaza_changed(con: sqlite3.Connection, row: sqlite3.Row) -> bool:
    """No autosave da Praça, proteja a leitura que será gravada junto às intenções de outras contas."""
    if row["place"] != "praca":
        return False
    if not con.in_transaction:
        con.execute("BEGIN IMMEDIATE")
    latest = active(con, row["user_id"])
    return latest is None or latest["id"] != row["id"] or latest["state"] != row["state"]


def _stored(row: sqlite3.Row, now: float) -> dict:
    """O estado como está guardado, no formato atual, sem andar o tempo (o salão)."""
    return _upgrade(row, json.loads(row["state"]), now)


def _open(row: sqlite3.Row, now: float) -> dict:
    stored = _stored(row, now)
    return advance(stored, now, lead(row, stored)[0])


def _the(element: str) -> str:
    return f"{'o' if element == 'raio' else 'a'} {ELEMENTS[element]['label']}"


def lead(row, state: dict) -> tuple[str, str | None]:
    """O par que vale no jogo: quem lidera e o segundo. Normalmente, a natureza e a afinidade (`element2`). Com o Elixir do
    avesso (`state["swap"]`, a sugestão #20, 24/11/2026), a afinidade lidera e a natureza vai para segundo: o golpe, a
    roda, o poder, o tempero, o lugar, o tempo e o treino seguem o par invertido. A natureza nunca sai do par (a afinidade
    não a tira) e continua sendo a identidade: o corpo, a cor, a espécie do Monstrodex, as formas e o ofício no rancho."""
    nature, second = row["element"], state.get("element2")
    if state.get("swap") and second and second != nature and nature in WHEEL:
        return second, nature
    return nature, second


def _element(row: sqlite3.Row, state: dict) -> str:
    """A natureza (o elemento com que nasceu) não muda: ela é a identidade dele. Só quem nasceu sem elemento desperta,
    quando a primeira afinidade chega a `AFF_MIN`, e daí fica. A afinidade decide o segundo elemento (a cor, o bônus menor
    no treino e o tempero do poder), que só troca quando outro passa o atual com folga. Atualiza o segundo no estado."""
    aff = {k: v for k, v in state["aff"].items() if k in WHEEL and v > 0}
    nature = row["element"] if row["element"] in ELEMENTS else "neutro"
    top = max(aff, key=lambda k: (aff[k], k), default=None)
    if nature == "neutro" and top and aff[top] >= AFF_MIN:
        nature = top
    if nature == "neutro":
        state["element2"] = None
        return nature
    rest = sorted((k for k in aff if k != nature and aff[k] >= AFF_SECOND_MIN), key=lambda k: (-aff[k], k))
    second, had = (rest[0] if rest else None), state.get("element2")
    if second and had in aff and had != nature and aff[had] >= AFF_SECOND_MIN and aff[second] <= aff[had] * AFF_SWAP:
        second = had  # o segundo de agora só perde o lugar com folga (senão cada biscoito trocaria a cor)
    state["element2"] = second
    return nature


def _save(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> str:
    """Grava o estado, o elemento (o despertar de quem nasceu sem, com a linha no diário) e o lugar. Devolve o elemento."""
    element = _element(row, state)
    _moment_diary(con, row, state, now)
    if element != row["element"]:
        _event(con, row, "element", f"{row['name']} despertou para {_the(element)}: é a natureza dele, para sempre.", now)
    con.execute("UPDATE pets SET state = ?, updated_at = ?, element = ?, place = ? WHERE id = ?",
                (json.dumps(state), _iso(now), element, state["place"], row["id"]))
    petmetrics.flush(con)  # o que a rede fez até aqui (petmetrics.brain) entra junto
    return element


def _moment_row(con: sqlite3.Connection, row: sqlite3.Row, entry: dict, now: float) -> bool:
    """Grava a resolução do Momento em `pet_moments`, uma vez por momento. Devolve se foi esta a gravação."""
    entry["rec"] = True
    return con.execute("INSERT OR IGNORE INTO pet_moments(pet_id, user_id, moment, kind, opened_at, choice, by, resolved_at)"
                       " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                       (row["id"], row["user_id"], entry["id"], entry["kind"], _iso(entry["at"]), entry.get("choice"),
                        entry.get("by", "ninguem"), _iso(entry.get("chosen_at", now)))).rowcount > 0


def _moment_diary(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> None:
    """O momento que ele decidiu sozinho (`petmoments.settle`) vira linha do diário na próxima gravação."""
    m = state.get("moments") or {}
    for entry in (m.get("log") or []) + (m.get("lapsed") or []):  # o que ele decidiu sozinho, ou passou sem resposta
        if not entry.get("rec"):
            _moment_row(con, row, entry, now)
    for text in m.get("diary") or ():
        _event(con, row, "moment", text, now)
    if m.get("diary"):
        m["diary"] = []
    for text in m.get("tell") or ():  # o momento que abriu sozinho (a idade, o nível): o aviso para o dono responder
        notify.add(con, row["user_id"], "pet", f"{text} Você tem {petmoments.OPEN_DAYS} dias para responder.", link="#/inicio/bichinho")
    if m.get("tell"):
        m["tell"] = []
    night = (state.get("mind") or {}).get("night")
    if night and not night.get("told"):  # a noite que firmou o dia (`petmind.consolidate`), uma linha por noite
        line = petmind.night_line(row["name"], night)
        if line:
            _event(con, row, "mind", line, night["at"], ref=f"noite:{night['at']}")
        night["told"] = True
    diet = (state.get("identity") or {}).get("diet_night")
    if diet and not diet.get("told"):  # a noite em que a comida mexeu nele (`petidentity.settle_diet`)
        line = petidentity.diet_line(row["name"], diet)
        if line:
            _event(con, row, "mind", line, diet["at"], ref=f"dieta:{diet['at']}")
        diet["told"] = True


def _event(con: sqlite3.Connection, row: sqlite3.Row, kind: str, text: str, now: float, ref: str | None = None,
           link: str | None = None) -> bool:
    """Uma linha do diário. Com `ref`, só entra uma vez (a mesma pipeline, a mesma visita do dia)."""
    via = "api" if auth.api_action_by(row["user_id"]) else None
    cur = con.execute("INSERT OR IGNORE INTO pet_events(pet_id, user_id, at, kind, ref, text, link, via) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                      (row["id"], row["user_id"], _iso(now), kind, ref, text, link, via))
    return cur.rowcount > 0


def _stim(state: dict, channel: str, level: float, now: float) -> None:
    state["stim"][channel] = [round(max(level, _stim_level(state, channel, now)), 3), now]


def _stim_level(state: dict, channel: str, now: float) -> float:
    level, at = state["stim"].get(channel, (0.0, now))
    return level * math.exp(-max(0.0, now - at) / STIM_TAU.get(channel, CARE_TAU))


def _rng(row: sqlite3.Row, state: dict) -> random.Random:
    state["n"] += 1
    return random.Random(f"{row['seed']}:{state['n']}")


def _gain(state: dict, stat: str, amount: float) -> int:
    gain = max(0, round(amount))
    state["stats"][stat] += gain
    return gain


def _grow(con: sqlite3.Connection, row: sqlite3.Row, state: dict, before: str, now: float) -> bool:
    """O nível e a passagem de fase, com a forma que ela traz: jovem, a da força mais treinada; adulto, a marca do jeito
    como foi criado; veterano, a segunda forma. A forma que falta para a fase de agora vem sempre, mesmo quando a
    experiência subiu antes de alguém olhar (o treino sozinho no campo, a volta da expedição). Devolve se algo mudou."""
    seen = state.get("xp_seen")
    if seen is not None and state["xp"] > seen:  # a experiência desde a última conta: a volta rápida dobra, a saúde baixa tira
        k = (2.0 if level_of(seen) < state.get("catchup", 0) else 1.0) * health_band(state)[1]
        state["xp"] = seen + round((state["xp"] - seen) * k)
    state["xp_seen"] = state["xp"]
    level, had = level_of(state["xp"]), state.get("level") or 1
    changed = level > had
    if level > had:  # cada nível novo dá força em tudo; os marcos da árvore dão pontos
        rarity = state.get("rarity", "comum")
        gain = level_gain(rarity, level) - level_gain(rarity, had)
        for stat in STATS:
            _gain(state, stat, gain)
        state["level_got"] = state.get("level_got", level_gain(rarity, had)) + gain
        state["level"] = level
        for n in pettalents.MILESTONES:
            if had < n <= level:
                _event(con, row, "level", f"{row['name']} chegou ao nível {n} e liberou um ponto de talento.", now)
    key, label, _ = stage_of(state["xp"])
    missing = (key != "filhote" and not state["form"]) or (key in ("adulto", "veterano") and not state["style"]) \
        or (key == "veterano" and not state["form2"])
    if key == before and not missing:
        return changed
    ranked = _ranked(state)
    text = f"{row['name']} cresceu: agora é {label.lower()}."
    if key != "filhote" and not state["form"]:
        state["form"] = ranked[0]
        text = f"{row['name']} virou {label.lower()} e ganhou a forma de {FORMS[state['form']]} (o que mais treinou: {STAT_LABELS[state['form']].lower()})."
    if key in ("adulto", "veterano") and not state["style"]:
        state["style"] = _style(state)
        text = f"{row['name']} virou {label.lower()}: saiu {STYLES[state['style']]}, do jeito como foi criado."
    if key == "veterano" and not state["form2"]:
        state["form2"] = next(s for s in ranked if s != state["form"])
        text = f"{row['name']} virou veterano e ganhou a segunda forma, de {FORMS[state['form2']]}."
    _event(con, row, "grow", text, now)
    _awaken(con, row, state, now)
    return True


def restage(state: dict) -> list[str]:
    """Põe o bichinho na fase do nível dele pelas fases de agora: o que a fase dele ainda não traz sai, e volta quando ele
    chegar ao nível dela (a forma, o jeito e a segunda forma; a forma rara já despertada fica). Devolve o que saiu."""
    key = stage_of(state["xp"])[0]
    lost = []
    if key == "filhote" and state.get("form"):
        lost.append(f"a forma de {FORMS.get(state['form'], state['form'])}")
        state["form"] = None
    if key in ("filhote", "jovem"):  # a forma rara já despertada fica: ela é para sempre (o dono, 07/12/2026)
        if state.get("style"):
            lost.append(f"o jeito {STYLES.get(state['style'], state['style'])}")
            state["style"] = None
    if key != "veterano" and state.get("form2"):
        lost.append(f"a segunda forma, de {FORMS.get(state['form2'], state['form2'])}")
        state["form2"] = None
    return lost


def restage_all(con: sqlite3.Connection, now: float) -> int:
    """As fases mais longas (07/12/2026): os bichinhos vivos voltam à fase do nível deles, e o diário conta o que saiu e
    em que nível volta. Os do salão ficam como viveram. Devolve quantos mudaram."""
    levels = dict(zip(("jovem", "adulto", "veterano"), STAGE_LEVELS[1:]))
    changed = 0
    for row in con.execute("SELECT * FROM pets WHERE retired_at IS NULL").fetchall():
        state = json.loads(row["state"])
        if state.get("dead") or "xp" not in state:
            continue
        lost = restage(state)
        if not lost:
            continue
        label = stage_of(state["xp"])[1].lower()
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state), row["id"]))
        _event(con, row, "grow", f"As fases ficaram mais longas: {row['name']} voltou a ser {label} e ficou sem {', '.join(lost[:-1]) + ' e ' + lost[-1] if len(lost) > 1 else lost[0]}."
               f" A forma sai no nível {levels['jovem']}, o jeito no {levels['adulto']} e a segunda forma no {levels['veterano']}.",
               now, ref="fases-longas")
        changed += 1
    return changed


# --- morrer ---------------------------------------------------------------------------------------

def _pending_paths(state: dict) -> list[int]:
    chosen = state.get("paths") or {}
    return [n for n in pettalents.unlocked_paths(state) if str(n) not in chosen]


def _paths_due(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """As escolhas desbloqueadas pelos caminhos completos que ainda esperam o dono."""
    due = _pending_paths(state)
    before = state.get("path_due") or []
    if due == before:
        return False
    state["path_due"] = due
    for n in due:
        if n not in before:
            _event(con, row, "talent", f"{row['name']} completou um talento e liberou a escolha única {petpower.PATHS[n]['label'].lower()}.", now)
    return True


def _choose_path(con: sqlite3.Connection, row: sqlite3.Row, state: dict, key: str | None, out: dict) -> None:
    """O dono faz a escolha mais antiga liberada pelos talentos completos."""
    due = _pending_paths(state)
    if not due:
        raise ValueError("Complete mais um talento na Ficha para liberar uma escolha única.")
    level = due[0]
    options = petpower.PATHS[level]["options"]
    if key not in options:
        raise ValueError("Essa escolha não está entre as três de agora.")
    state.setdefault("paths", {})[str(level)] = key
    state["path_due"] = due[1:]
    lost = [o["label"] for k, o in options.items() if k != key]
    spec = options[key]
    out.update(pose="happy", fx={"kind": "talento", "arg": key},
               text=f"{row['name']} escolheu {spec['label']}: {spec['text'][0].lower()}{spec['text'][1:]} {' e '.join(lost)} só voltam se refizer os talentos.")


# O refazer da árvore é o Elixir do esquecimento do boticário (14/12/2026, o dono): ele devolve os pontos e abre as escolhas
# únicas de novo. Antes eram três (o grátis de cada bichinho, o completo do reset de 03/12 e o pago, de moedas e pó, que
# dobrava); quem tinha algum grátis guardado ganhou um elixir na conta (`db._respec_potions`).
def _respec(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> str:
    name = row["name"]
    if not pettalents.spent(state) and not state.get("paths"):
        raise ValueError(f"{name} ainda não aprendeu nenhum talento: não há o que refazer.")
    # a troca da árvore (a v2, `pettalents._to_v2`) dá um refazer grátis, uma vez na vida de cada bichinho: ele vem antes do elixir
    free = bool(state["talent_tree"].pop("free_v2", None))
    if not free and not petgear.take(con, row["user_id"], petshop.ESQUECER, 1, "refazer"):
        raise ValueError("Você não tem Elixir do esquecimento. O boticário vende um por semana.")
    pettalents.reset(state)
    state["paths"], state["path_due"] = {}, []
    _paths_due(con, row, state, now)
    if free:
        return f"{name} usou o refazer grátis da árvore nova: os pontos voltaram para gastar e as escolhas únicas abrem de novo."
    return f"{name} bebeu o Elixir do esquecimento: os pontos da árvore voltaram para gastar e as escolhas únicas abrem de novo."


def respec_view(con: sqlite3.Connection, user_id: int, now: float) -> dict:
    """O Elixir do esquecimento na árvore: quantos a conta guarda, o preço e se a semana ainda tem."""
    label, _, price = petshop.POTIONS[petshop.ESQUECER]
    return {"label": label, "have": petgear.mats(con, user_id).get(petshop.ESQUECER, 0), "price": price,
            "week": petshop.elixir_open(con, user_id, now, petshop.ESQUECER)}


# --- o Elixir do molde: as forças investidas mudam de lugar (14/12/2026, o dono) --------------------------------------
# O que ele trouxe ao nascer e o que os níveis deram ficam. O investido (o treino, o campo, as pipelines, os itens, a forma
# rara) volta em "treinos": cada ponto vale 1 / (o talento × o elemento) da força de onde sai, e entra pela taxa da força
# de destino. Assim o talento e o elemento continuam valendo: mover para a força de talento baixo rende menos pontos, como
# o treino rendia. O elemento é o da natureza (fixo): o par invertido e o segundo elemento não mudam a conta, senão beber o
# Elixir do avesso antes viraria ganho.

def remold_rates(row: sqlite3.Row, state: dict) -> dict[str, float]:
    """O quanto cada força rende por treino para este bichinho: o talento vezes o que a natureza puxa ou segura."""
    talent, nature = aptitude(row["seed"], state.get("rarity", "comum")), ELEMENTS.get(row["element"]) or ELEMENTS["neutro"]
    return {s: talent[s] * (PULL if nature["pull"] == s else DAMP if nature["damp"] == s else 1.0) for s in STATS}


def remold_view(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> dict:
    """O Elixir do molde na ficha: o que fica de cada força, o investido, a taxa e os treinos que ele devolve."""
    rates, origin = remold_rates(row, state), stat_origin(con, row, state)
    label, _, price = petshop.POTIONS[petshop.MOLDE]
    units = sum(origin[s]["invested"] / rates[s] for s in STATS)
    return {"label": label, "have": petgear.mats(con, row["user_id"]).get(petshop.MOLDE, 0), "price": price,
            "week": petshop.elixir_open(con, row["user_id"], now, petshop.MOLDE), "units": round(units, 2),
            "stats": [{"key": s, "label": STAT_LABELS[s], "base": origin[s]["born"] + origin[s]["level"], "invested": origin[s]["invested"],
                       "rate": round(rates[s], 4)} for s in STATS]}


def remold_split(arg: str | None) -> dict[str, int]:
    """A divisão pedida, em partes inteiras (`vida:50,forca:50`; o que falta vale 0). Ela é a parte dos treinos de cada força."""
    shares = dict.fromkeys(STATS, 0)
    for piece in (arg or "").split(","):
        key, _, value = piece.partition(":")
        if not piece.strip():
            continue
        try:
            n = int(value)
        except ValueError:
            raise ValueError("Diga a parte de cada força em números inteiros.") from None
        if key.strip() not in STATS or n < 0:
            raise ValueError("Diga a parte de cada força em números inteiros.")
        shares[key.strip()] = n
    if not sum(shares.values()):
        raise ValueError("Ponha alguma parte em pelo menos uma força.")
    return shares


def remold(con: sqlite3.Connection, row: sqlite3.Row, state: dict, arg: str | None, now: float) -> dict[str, int]:
    """Bebe o Elixir do molde: os treinos do investido se dividem pelas partes pedidas, cada força pela taxa dela. Devolve a
    força nova de cada uma."""
    shares, view = remold_split(arg), remold_view(con, row, state, now)
    if view["units"] <= 0:
        raise ValueError(f"{row['name']} ainda não investiu nada nas forças: não há o que redistribuir.")
    if not petgear.take(con, row["user_id"], petshop.MOLDE, 1, "molde"):
        raise ValueError("Você não tem Elixir do molde. O boticário vende um por semana.")
    total = sum(shares.values())
    for x in view["stats"]:
        state["stats"][x["key"]] = x["base"] + round(view["units"] * shares[x["key"]] / total * x["rate"])
    return dict(state["stats"])


def _talent_action(con: sqlite3.Connection, user_id: int, action: str, arg: str | None, now: float) -> dict:
    """O ponto, o refazer e o diário entram juntos. Dois pedidos não gastam o mesmo saldo."""
    with con:
        if not con.in_transaction:
            con.execute("BEGIN IMMEDIATE")
        row, state = _mine(con, user_id, now)
        level = level_of(state["xp"])
        name = row["name"]
        out = {"pose": "happy", "brain": None, "fx": {"kind": "talento"}}
        if action == "talento":
            key, rank, variant = pettalents.buy_talent(state, level, row["element"], arg)
            label = petpower.TALENTS[key]["label"]
            suffix = f" · {variant}" if variant else ""
            out["text"] = f"{name} aprendeu {label} {pettalents.ROMAN[rank]}{suffix}."
            out["fx"]["arg"] = key
        elif action == "atributo_talento":
            label, attr, amount, stage = pettalents.buy_gate(state, level, row["element"], arg)
            text = f"{name} ganhou +{amount} de {attr} em combate no caminho de {label}."
            if stage == "4":
                text += f" Completou o talento {label}."
                finished = pettalents.completions(state)
                if finished <= len(pettalents.PATH_SLOTS):
                    group = pettalents.PATH_SLOTS[finished - 1]
                    restored = petpower.PATH_OF.get((state.get("paths") or {}).get(str(group)))
                    text += f" {restored[1]['label']} voltou a valer." if restored else f" Liberou {petpower.PATHS[group]['label']} em Escolhas únicas."
                _paths_due(con, row, state, now)
            else:
                text += f" Liberou {pettalents.GATES[stage][2].lower()}."
            out["text"] = text
        elif action == "habilidade":  # a habilidade da build (a árvore v2): trocar é livre, a escolha vale na próxima luta
            build = pettalents.lean(state)
            if not petskills.ON or build not in petskills.MENU:
                raise ValueError("As habilidades chegam com a árvore nova: invista num galho de luta (golpe, arcano ou tanque).")
            if arg not in petskills.MENU[build]:
                raise ValueError(f"Escolha uma habilidade do galho {petpower.BUILDS[build].lower()}: "
                                 + ", ".join(petskills.SKILLS[k]["label"] for k in petskills.MENU[build]) + ".")
            state["ability"] = arg
            label = petskills.SKILLS[arg]["label"]
            out["text"] = (f"{name} vai lutar com {label}." if petskills.chosen(state, build)
                           else f"{name} escolheu {label}: ela vale quando o galho tiver {petskills.NEED} pontos.")
        elif action == "caminho":
            _paths_due(con, row, state, now)
            _choose_path(con, row, state, arg, out)
        elif action == "lembranca":
            memory = state.get("memory") or {}
            if (arg not in (memory.get("options") or []) or pettalents.remembered(arg or "") != arg
                    or petpower.TALENTS[arg].get("element", row["element"]) != row["element"]):
                raise ValueError("Essa lembrança não está entre as disponíveis para a natureza do seu bichinho.")
            if pettalents.spent(state) >= max(1, pettalents.earned(level)) or state["talents"].count(arg) >= 2:
                raise ValueError("Para aplicar a lembrança, deixe um ponto livre e escolha um talento abaixo do grau II.")
            pettalents.inherit(state, (arg,), row["element"])
            state["memory"] = None
            out["text"] = f"{name} lembrou de {petpower.TALENTS[arg]['label']}, de {memory['from']}. O grau usa um ponto do nível."
        else:  # `refazer`: o Elixir do esquecimento (o `arg` de antes, livre, completo ou pago, não muda nada)
            out["text"] = _respec(con, row, state, now)
        _event(con, row, "talent", out["text"], now)
        shown = _shown(state, out, now)
        _save(con, row, state, now)
    if shown:
        _scene_bump(state["place"])
    return out


def trip_length(row: sqlite3.Row, state: dict, key: str) -> tuple[float, str | None]:
    """Quanto a expedição dura para ele, pela personalidade: o curioso explora mais, o dorminhoco cochila no caminho, o
    sensível volta mais cedo (e traz menos). Devolve as horas e o porquê."""
    p, base = personality(row["seed"], state), TRIPS[key]["hours"] * petlean.trip(state)["hours"]  # o jeito também mexe no tempo fora
    if p["sensivel"] >= PERSONA_MIN:
        return base * .6, "sensivel"
    if p["dorminhoco"] >= PERSONA_MIN:
        return base * 1.3, "dorminhoco"
    if p["curioso"] >= PERSONA_MIN:
        return base * 1.2, "curioso"
    return base, None


def guard_force(row: sqlite3.Row, state: dict, key: str, now: float, items=()) -> float | None:
    """A força do morador contra o guardião de `key`: o dano por segundo dele na arena, com os itens que ele veste
    (`items`), o golpe e o poder (a conta da Reunião), com o elemento contra o do guardião. None onde não há guardião."""
    g = TRIP_GUARD.get(key)
    if not g:
        return None
    f = petarena.fighter(row, {"element2": None, **state}, list(items), now)
    return f["rate"] * (f["dmg"] + f["splash"] / max(1, f["every"])) * GUARD_EDGE[edge(f["element"], g["element"])]


def guard_rooms_of(key: str, force: float) -> int:
    """As salas que o guardião de `key` segura quem tem a força `force`: uma com a força dele (`hold`), e uma a mais a cada
    `GUARD_K` vezes menos, até `GUARD_MAX`."""
    hold = TRIP_GUARD[key]["hold"]
    if force >= hold:
        return 1
    return max(1, min(GUARD_MAX, 1 + math.ceil(math.log(hold / max(force, 1e-6), GUARD_K) - 1e-6)))


def guard_need(key: str, rooms: int) -> float:
    """A força que passa pelo guardião de `key` em `rooms` salas."""
    return TRIP_GUARD[key]["hold"] / GUARD_K ** (max(1, rooms) - 1)


def guard_rooms(row: sqlite3.Row, state: dict, key: str, now: float, items=()) -> int | None:
    """As salas que o guardião de `key` segura este morador (`guard_force`, `guard_rooms_of`). None onde não há guardião."""
    force = guard_force(row, state, key, now, items)
    return None if force is None else guard_rooms_of(key, force)


def guard_most(key: str, hours: float) -> int:
    """O máximo de salas que o guardião de `key` pode segurar alguém numa viagem de `hours` horas para ele ainda passar
    (a mesma conta de `trip_plan`)."""
    n = max(2, round(hours * HOUR / TRIP_ROOM))
    return n - max(1, n - TRIP_GUARD[key]["tail"] - 1) - 1


def guard_passes(key: str, hours: float, rooms: int) -> bool:
    """Se o morador que o guardião segura `rooms` salas passa por ele antes do fim de uma viagem de `hours` horas."""
    return rooms <= guard_most(key, hours)


def end_share(guard: dict, after: int) -> float:
    """O quanto do prêmio do fim vem: as salas que sobraram depois do guardião, até o inteiro (quem passa numa sala, ou
    quase). Quem não passa não leva nada do fim."""
    return min(1.0, after / (guard["tail"] - 1)) if after > 0 else 0.0


def trip_plan(seed: int, key: str, traits: dict[str, float], stars: int, hours: float, why: str | None,
              looks: tuple[str, ...] = TRIP_LOOKS, egg_ok: bool = True, fight: int | None = None, lean: dict | None = None) -> dict:
    """A viagem inteira, decidida na saída pela semente: o que ele acha e em que sala, as salas (o tipo e a variante), o
    guardião e o acontecimento da personalidade. A página mostra as salas que ele já passou, e a volta entrega o que está
    aqui: o que a trouxinha mostra é o que chega. `looks` são os visuais da viagem que a conta ainda não tem; `egg_ok`, se a
    reserva tem vaga para um ovo; `fight`, as salas que o guardião segura ele (`guard_rooms`; None: sem guardião); `lean`, o
    jeito dele na expedição (`petlean.trip`: o quanto acha e se dá meia-volta no guardião)."""
    spec, plan = TRIPS[key], TRIP_ROOMS[key]
    lean = lean or {"luck": 1.0, "avoid": False}
    rng = random.Random(f"{seed}:volta")
    scale = .6 if why == "sensivel" else 1.0  # o sensível volta mais cedo e traz menos
    luck = (1.5 if traits.get("curioso", 0) >= PERSONA_MIN else 1.0) * (1 + TRIP_STAR * (stars - 1)) * lean["luck"]
    # o sensível dá meia-volta nele (o acontecimento), e o jeito também (o Desconfiado e o Cauteloso não encaram o guardião)
    guard = TRIP_GUARD.get(key) if fight and why != "sensivel" and not lean["avoid"] else None
    n = max(2, round(hours * HOUR / TRIP_ROOM))
    after = 0
    if guard:
        fight = min(fight, GUARD_MAX)
        g0 = max(1, n - guard["tail"] - 1)  # onde ele começa: quem passa numa sala ainda tem `tail` salas depois
        fight = min(fight, n - g0)
        after = n - g0 - fight
    share = end_share(guard, after) if guard else 0.0  # o prêmio do fim: as salas que sobram depois dele
    coins = round(rng.randint(*spec["coins"]) * scale * (1.3 if traits.get("arisco", 0) >= PERSONA_MIN else 1.0))
    xp = round(spec["xp"] * scale * (1.5 if traits.get("valente", 0) >= PERSONA_MIN else 1.0))
    food: Counter = Counter(rng.choice(spec["food"]) for _ in range(1 + rng.randrange(3)))
    lines = []
    if traits.get("guloso", 0) >= PERSONA_MIN:  # o guloso come metade do que achou no caminho
        for k in list(food)[:max(1, sum(food.values()) // 2)]:
            food[k] -= 1
        food = +food
        lines.append("comeu no caminho metade do que achou: ele é guloso")
    finds = [{"kind": "comida", "key": k, "n": n} for k, n in food.items()]
    if spec.get("po"):  # o pó das Ruínas: sempre, e o sensível traz menos
        finds.append({"kind": "po", "key": None, "n": round(spec["po"] * scale)})
    if rng.random() < spec["rare"] * luck * scale:  # a comida rara de um elemento (o açaí não: a energia é escassa)
        finds.append({"kind": "rara", "key": rng.choice(sorted(RARE_OF.values())), "n": 1})
    if spec.get("remedy") and random.Random(f"{seed}:remedio").random() < spec["remedy"] * scale:
        finds.append({"kind": "remedio", "key": "remedio", "n": 1})
    if random.Random(f"{seed}:capsula").random() < spec.get("capsule", 0) * luck * scale:
        finds.append({"kind": "capsula", "key": None, "n": 1})
    if looks and rng.random() < spec["look"] * luck:
        finds.append({"kind": "visual", "key": rng.choice(looks), "n": 1})
    end = spec.get("end") or {}
    friend = 1.5 if traits.get("carinhoso", 0) >= PERSONA_MIN else 1.0  # o carinhoso faz amizade: o selvagem vem mais
    for kind, field, k in (("cristal", "crystal", 1.0), ("ovo", "egg", friend)):  # um só de cada: o do fim (depois dele) ou o do começo
        if kind == "ovo" and not egg_ok:
            continue
        roll, late = random.Random(f"{seed}:{kind}").random(), end.get(field, 0) * luck * share * scale * k
        if roll < late + spec.get(field, 0) * luck * scale * k:
            finds.append({"kind": kind, "key": None, "n": 1} | ({"end": True} if roll < late else {}))
    if share:  # o prêmio do fim: as moedas, o pó e a cápsula de quem passou, pelas salas que sobraram
        re_ = random.Random(f"{seed}:fim")
        if end.get("coins"):
            finds.append({"kind": "moedas", "key": None, "n": round(re_.randint(*end["coins"]) * share * scale), "end": True})
        if end.get("po"):
            finds.append({"kind": "po", "key": None, "n": round(end["po"] * share * scale), "end": True})
        if re_.random() < end.get("capsule", 0) * luck * share * scale:
            finds.append({"kind": "capsula", "key": None, "n": 1, "end": True})
    if traits.get("valente", 0) >= PERSONA_MIN:
        lines.append("enfrentou um monstrinho no caminho: ele é valente")
    if traits.get("carinhoso", 0) >= PERSONA_MIN:
        lines.append("fez amizade com um bichinho selvagem: ele é carinhoso")
    if why == "sensivel":
        lines.append("se assustou e voltou mais cedo: ele é sensível")
    if lean["avoid"] and fight and TRIP_GUARD.get(key) and why != "sensivel":
        lines.append("farejou o guardião de longe e deu a volta: não confia no que não conhece")
    if why == "sensivel":
        event = "sensivel"
    else:
        felt = [t for t in TRIP_EVENTS if t != "sensivel" and traits.get(t, 0) >= PERSONA_MIN]
        event = max(felt, key=lambda t: (traits[t], t)) if felt else None
    if guard:
        lines.append(f"passou por {guard['label']} em {fight} {'sala' if fight == 1 else 'salas'}" if after else
                     f"não passou de {guard['label']} a tempo e voltou sem as coisas do fim")
    # as salas: a primeira fixa; na Ilha, o mar, a chegada e a ilha
    rr = random.Random(f"{seed}:salas")
    types = [plan["first"]]
    pools = [None]
    if "sea" in plan:
        for _ in range(min(TRIP_SEA, max(1, (n - 2) // 3), n - 2)):
            types.append(None)
            pools.append(plan["sea"])
        if len(types) < n:
            types.append(plan["land"])
            pools.append(None)
    land = list(range(len(types), n))
    types += [None] * (n - len(types))
    pools += [plan["rooms"]] * (n - len(pools))
    fixed = {i for i, t in enumerate(types) if t}
    land_rooms = land or [n - 1]
    early_rooms, late_rooms = list(range(1, n)), []
    if guard:  # as salas do guardião (todas do tipo dele): o prêmio do começo antes dele, o do fim depois
        g0 = n - after - fight
        for i in range(g0, g0 + fight):
            types[i] = guard["room"]
            fixed.add(i)
        early_rooms, late_rooms = list(range(1, g0)) or list(range(g0, g0 + fight)), list(range(g0 + fight, n))  # na Trilha curta, o do começo cai na luta
    room_of: dict[int, int] = {}
    for j, f in enumerate(finds):  # o cristal e o ovo têm a sala deles, na ilha
        kind = f["kind"]
        if kind in TRIP_FIND_ROOMS:
            spots = late_rooms if f.get("end") else [i for i in land_rooms if i in early_rooms] or early_rooms
            free = [i for i in spots if i not in fixed and i != n - 1] or [i for i in spots if i not in fixed]
            if not free:  # não sobrou sala livre: fica numa delas, sem a sala própria
                room_of[j] = rr.choice(spots)
                continue
            i = rr.choice(free)
            types[i], room_of[j] = TRIP_FIND_ROOMS[kind], i
            fixed.add(i)
    event_room = None
    if event:
        where = TRIP_EVENTS[event][key]
        if event == "sensivel":
            event_room = n - 1
        elif guard and where == guard["room"]:  # o acontecimento dele é com o guardião: na primeira sala da luta
            event_room = n - after - fight
        else:
            choices = [i for i in (land or range(1, n)) if i not in fixed] or [i for i in range(1, n) if i not in fixed] or [n - 1]
            event_room = rr.choice(choices)
        if where and event_room not in fixed:
            types[event_room] = where
            fixed.add(event_room)
    for i in range(n):  # o resto se sorteia longe das duas salas de antes e das duas de depois (as que já estão fixas): sem o vaivém A-B-A
        if types[i] is None:
            near = {types[j] for j in (i - 2, i - 1, i + 1, i + 2) if 0 <= j < n}
            close = {types[j] for j in (i - 1, i + 1) if 0 <= j < n}
            types[i] = rr.choice([t for t in pools[i] if t not in near] or [t for t in pools[i] if t not in close] or list(pools[i]))
    for j, f in enumerate(finds):
        f["room"] = room_of[j] if j in room_of else rr.choice(late_rooms if f.get("end") else early_rooms)
    return {"coins": coins, "xp": xp, "finds": finds, "lines": lines, "train": traits.get("disciplinado", 0) >= PERSONA_MIN,
            "rooms": [{"type": t, "variant": rr.randrange(3)} for t in types],
            "event": {"kind": event, "room": event_room} if event else None,
            "guard": {"room": n - after - fight, "rooms": fight, "passed": after > 0} if guard else None}


def travelers(con: sqlite3.Connection, user_id: int) -> list[sqlite3.Row]:
    """Os moradores da conta que estão numa expedição (um por destino: a lista tem no máximo um por destino)."""
    return con.execute("SELECT * FROM pets WHERE user_id = ? AND retired_at IS NULL AND stash IS NOT NULL"
                       " AND json_extract(state, '$.trip') IS NOT NULL ORDER BY id", (user_id,)).fetchall()


def away_text(name: str, trip: dict) -> str:
    """A frase de quem está longe, para as ações que esperam a volta."""
    return f"{name} está na expedição ({TRIPS[trip['to']]['label'].lower()}) e volta às {datetime.fromtimestamp(trip['end']).strftime('%H:%M')}."


def _trip_go(con: sqlite3.Connection, row: sqlite3.Row, state: dict, arg: str | None, now: float, out: dict) -> None:
    """Manda um morador do rancho numa expedição (`arg`: o destino e o morador, "ilha:12"). O bichinho ativo continua onde
    está. Uma por vez na conta; o ofício do morador para até a volta (o que ele fez até agora fica pago). Quem chama
    grava, dentro de uma transação."""
    key, _, pid = (arg or "").partition(":")
    if key not in TRIPS:
        raise ValueError("Essa expedição não existe.")
    try:
        target = int(pid)
    except ValueError:
        raise ValueError("As expedições agora são dos moradores do rancho: escolha quem vai.") from None
    if not any(r["id"] == target for r in petranch.residents(con, row["user_id"])):
        raise LookupError("Esse monstrinho não mora no rancho. Ponha ele para morar lá para mandá-lo numa expedição.")
    mover_st = json.loads(next(r for r in petranch.residents(con, row["user_id"]) if r["id"] == target)["state"])
    if mover_st.get("arena_post"):
        raise ValueError("Esse morador está na Arena. Traga ele de volta para mandá-lo numa expedição.")
    if petcall.ranch_busy(mover_st, now):
        raise ValueError(petcall.ranch_busy_text("Esse morador"))
    for r in travelers(con, row["user_id"]):
        trip = json.loads(r["state"])["trip"]
        if r["id"] == target:
            raise ValueError(away_text(r["name"], trip))
        if trip["to"] == key:
            raise ValueError(f"{away_text(r['name'], trip)} Um morador por destino: mande outro para outro lugar.")
    petranch.work(con, row, state, now)  # o ofício até a saída fica pago
    mover = con.execute("SELECT * FROM pets WHERE id = ?", (target,)).fetchone()
    st = json.loads(mover["state"])
    hours, why = trip_length(mover, st, key)
    m = st.get(petnoite.MARK)
    if m and not m.get("back") and now + hours * HOUR > m["start"]:  # o escalado só vai na expedição que volta antes da Noite
        raise ValueError(f"{mover['name']} está escalado para a {petnoite.LABEL} das {petnoite._clock(m['start'], hour_only=True)} e "
                         f"esta expedição volta depois. Escolha uma mais curta ou tire a escala.")
    owned = petlook.owned(con, row["user_id"])
    stashed = con.execute("SELECT COUNT(*) FROM pets WHERE user_id = ? AND retired_at IS NULL AND stash IS NOT NULL", (row["user_id"],)).fetchone()[0]
    seed = secrets.randbits(31)
    plan = trip_plan(seed, key, personality(mover["seed"], st), MON_RARITIES[st.get("rarity", "comum")]["stars"], hours, why,
                     tuple(k for k in TRIP_LOOKS if k not in owned), stashed < RESERVE, guard_rooms(mover, st, key, now, petgear.worn(con, target)),
                     petlean.trip(st, now))  # a que sai à noite: a Curiosidade pesa no quanto ele acha
    st["trip"] = {"to": key, "start": now, "end": now + hours * HOUR, "why": why, "seed": seed} | plan
    con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), target))
    petgoals.tick(con, row, state, "expedicao", now)
    back = datetime.fromtimestamp(now + hours * HOUR).strftime("%H:%M")
    note = {"sensivel": " Ele é sensível: deve voltar mais cedo.", "dorminhoco": " Ele é dorminhoco: vai cochilar no caminho.",
            "curioso": " Ele é curioso: vai explorar cada canto."}.get(why, "")
    out.update(pose="happy", fx={"kind": "ir", "arg": "rancho"}, trip=key,
               text=f"{mover['name']} partiu para {TRIPS[key]['label'].lower()} e volta às {back}.{note}")


def trip_gives(key: str) -> list[dict]:
    """O que uma expedição pode trazer, para o cartão do mapa: a experiência dele, a comida e as chances (as de um
    morador de uma estrela, sem personalidade forte)."""
    t = TRIPS[key]
    out = [{"kind": "xp", "label": f"{t['xp']} de experiência para ele", "chance": 1.0}, {"kind": "comida", "label": "comida", "chance": 1.0}]
    if t["coins"][0] >= 100:  # as moedas só entram no cartão onde pesam (na Trilha)
        out.append({"kind": "moedas", "label": f"{t['coins'][0]:,} a {t['coins'][1]:,} moedas".replace(",", "."), "chance": 1.0})
    if t.get("po"):
        out.append({"kind": "po", "label": f"{t['po']} de pó de forja", "chance": 1.0})
    for kind, field, label in (("rara", "rare", "a comida rara"), ("remedio", "remedy", "um remédio"),
                               ("capsula", "capsule", "uma cápsula"), ("visual", "look", "o visual que não se vende"),
                               ("cristal", "crystal", "um cristal de memória"), ("ovo", "egg", "um ovo selvagem")):
        if t.get(field):
            out.append({"kind": kind, "label": label, "chance": t[field]})
    end, g = t.get("end") or {}, TRIP_GUARD.get(key)
    if g:  # o prêmio do fim, para quem passa o guardião
        after = f"depois de {g['label']}"
        if end.get("coins"):
            out.append({"kind": "moedas", "label": f"{end['coins'][0]:,} a {end['coins'][1]:,} moedas {after}".replace(",", "."), "chance": 1.0, "end": True})
        if end.get("po"):
            out.append({"kind": "po", "label": f"{end['po']} de pó de forja {after}", "chance": 1.0, "end": True})
        for kind, field, label in (("capsula", "capsule", "uma cápsula"), ("cristal", "crystal", "um cristal de memória"), ("ovo", "egg", "um ovo selvagem")):
            if end.get(field):
                out.append({"kind": kind, "label": f"{label} {after}", "chance": end[field], "end": True})
    return out


def _travelers_view(con: sqlite3.Connection, user_id: int, now: float) -> list[dict]:
    """Os moradores que podem ir, para escolher no cartão do mapa: o ofício que para, as estrelas e quanto cada
    expedição dura para ele (a personalidade muda: o sensível volta mais cedo, o dorminhoco e o curioso demoram). Quem
    já está viajando fica de fora."""
    out = []
    for r in petranch.residents(con, user_id):
        st = json.loads(r["state"])
        if st.get("trip") or st.get("arena_post"):
            continue
        worn = petgear.worn(con, r["id"])
        lengths = {k: trip_length(r, st, k) for k in TRIPS}
        force = {k: guard_force(r, st, k, now, worn) for k in TRIP_GUARD}
        guard = {k: guard_rooms_of(k, f) for k, f in force.items()}
        out.append({"id": r["id"], "name": r["name"], "element": r["element"], "job": petranch.resident_job(con, user_id, r, st),
                    "gear": len(worn), "passes": {k: guard_passes(k, lengths[k][0], n) for k, n in guard.items()},
                    # o requisito (a sugestão #48): a força dele contra o guardião, já com o elemento, e a que passa a tempo
                    "force": {k: round(f) for k, f in force.items()},
                    "need": {k: math.ceil(guard_need(k, guard_most(k, lengths[k][0]))) for k in TRIP_GUARD},
                    "stars": MON_RARITIES[st.get("rarity", "comum")]["stars"],
                    "hours": {k: round(h, 1) for k, (h, _) in lengths.items()}, "why": {k: w for k, (_, w) in lengths.items()},
                    "guard": guard})
    return out


def _trip_due(con: sqlite3.Connection, user_id: int, now: float) -> bool:
    return any(json.loads(r["state"])["trip"]["end"] <= now for r in travelers(con, user_id))


def _find_label(f: dict) -> str:
    kind = f["kind"]
    if kind in ("comida", "rara", "remedio"):
        return f"{f['n']} {ITEMS[f['key']]['label'].lower()}"
    if kind == "visual":
        return f"o visual {petlook.LOOKS[f['key']]['label'].lower()}, que não se vende"
    if kind == "po":
        return f"{f['n']} de pó de forja"
    if kind == "moedas":
        return f"{f['n']:,} moedas".replace(",", ".")
    return {"capsula": "uma cápsula da máquina do rancho", "cristal": "um cristal de memória", "ovo": "um ovo selvagem"}[kind]


def _trips_back(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """A volta dos moradores que estavam viajando, quando dá a hora: entrega o que a viagem decidiu na saída (a moeda, a
    comida e a cápsula para o ativo; a experiência para o morador, até o teto dos moradores; o visual, o cristal e o ovo
    para a conta), o diário e o sino. O ofício volta a contar da hora da volta. Quem chama grava, numa transação.
    Devolve se alguém voltou."""
    back = False
    for r in travelers(con, row["user_id"]):
        st = json.loads(r["state"])
        trip = st["trip"]
        if now < trip["end"]:
            continue
        st.pop("trip")
        petmoments.after_trip(st, trip["end"] - trip["start"], now)  # as expedições longas fazem o Explorador
        if st.get("job"):
            st["job"]["at"] = max(st["job"].get("at", 0), trip["end"])  # o tempo longe não conta no ofício
        top = xp_for(max(1, level_of(state["xp"]) - petranch.RES_GAP))
        gained = max(0, min(trip["xp"], top - st.get("xp", 0)))
        st["xp"] = st.get("xp", 0) + gained
        petgoals.check(con, r, st, now)  # o morador também alcança os marcos da vida (o nível)
        lines = list(trip["lines"])
        if trip.get("train"):
            best = max(STATS, key=lambda s: (aptitude(r["seed"], st.get("rarity", "comum"))[s], s))
            if _gain(st, best, 3):
                lines.append(f"treinou {STAT_LABELS[best].lower()} no caminho: ele é disciplinado")
        if not con.execute("UPDATE pets SET state = ? WHERE id = ? AND state = ?", (json.dumps(st), r["id"], r["state"])).rowcount:
            continue  # outra conta chegou antes: a próxima leitura entrega
        state["coins"] += trip["coins"]
        petgear.flow(con, row["user_id"], "moedas", trip["coins"], "expedicao")
        got = [f"{trip['coins']} moedas"] + ([f"+{gained} de experiência para ele"] if gained else [])
        bag: dict = {"coins": trip["coins"], "xp": gained, "trip": TRIPS[trip["to"]]["label"], "pet": r["name"], "lines": lines}
        for f in trip["finds"]:
            kind = f["kind"]
            if kind in ("comida", "rara", "remedio"):
                state["items"][f["key"]] = state["items"].get(f["key"], 0) + f["n"]
                bag.setdefault("items", {})[f["key"]] = bag.get("items", {}).get(f["key"], 0) + f["n"]
            elif kind == "capsula":
                state["capsules"] = state.get("capsules", 0) + 1
                bag["capsules"] = bag.get("capsules", 0) + 1
            elif kind == "visual":
                petlook.give(con, row["user_id"], f["key"], now)
                bag.setdefault("looks", []).append(f["key"])
            elif kind == "cristal":
                petgear.give(con, row["user_id"], "cristal", 1, "expedicao")
                bag.setdefault("mats", {})["cristal"] = 1
            elif kind == "po":
                petgear.give(con, row["user_id"], "po", f["n"], "expedicao")
                bag.setdefault("mats", {})["po"] = bag.get("mats", {}).get("po", 0) + f["n"]
            elif kind == "moedas":  # o prêmio do fim, de quem passou o guardião
                state["coins"] += f["n"]
                petgear.flow(con, row["user_id"], "moedas", f["n"], "expedicao")
                bag["coins"] += f["n"]
            elif kind == "ovo":  # o ovo selvagem fica guardado: abre na chocadeira do rancho
                bag.setdefault("egg_ids", []).append(lay_egg(con, row["user_id"], now, trip["seed"], "expedicao", "selvagem da expedição"))
                bag["egg"] = "Um ovo selvagem, para abrir na chocadeira do rancho"
            got.append(_find_label(f))
        if trip.get("guard"):
            bag["guard"] = bool(trip["guard"]["passed"])
        petchest.bag(con, row["user_id"], trip["to"], trip["end"], bag)  # a trouxinha fica no destino, até a pessoa abrir
        text = (f"{r['name']} voltou de {TRIPS[trip['to']]['label'].lower()}: {_names(got)}."
                + "".join(f" {line[0].upper()}{line[1:]}." for line in lines))
        _event(con, row, "trip", text, now)
        notify.add(con, row["user_id"], "pet", f"{r['name']} voltou da expedição.", link="#/inicio/bichinho")
        back = True
    return back


def expeditions(con: sqlite3.Connection, user_id: int, now: float) -> list[dict]:
    """As expedições de agora, uma por destino, para a página (`expedition`)."""
    return [expedition(con, r, now) for r in travelers(con, user_id)]


def expedition(con: sqlite3.Connection, r: sqlite3.Row, now: float) -> dict:
    """A expedição de um morador, para a página: quem foi (com o desenho para a sala), o destino, a hora da volta e as
    salas que ele já passou, a de agora inclusive, com o que achou e o acontecimento de cada uma. As salas que faltam não
    saem daqui: a surpresa fica para a volta."""
    st = _stored(r, now)
    trip = st["trip"]
    total = len(trip["rooms"])
    span = (trip["end"] - trip["start"]) / total
    cur = min(total - 1, max(0, int((now - trip["start"]) // span)))
    event = trip.get("event") or {}
    guard = trip.get("guard")
    rooms = [{"i": i, "type": room["type"], "variant": room["variant"],
              "finds": [{"kind": f["kind"], "key": f["key"], "n": f["n"], "label": _find_label(f)} for f in trip["finds"] if f["room"] == i],
              "event": event.get("kind") if event.get("room") == i else None,
              "guard": bool(guard) and guard["room"] <= i < guard["room"] + guard["rooms"]}
             for i, room in enumerate(trip["rooms"][:cur + 1])]
    card = _card(con, r, st, now, {}, ("idle", "blink", "walk", "sleep", "happy", "attack", "eat", "watch", "sad"))
    return {"pet": {k: card[k] for k in ("id", "name", "element", "sprite", "habits")}, "to": trip["to"], "label": TRIPS[trip["to"]]["label"],
            "start": _iso(trip["start"]), "end": _iso(trip["end"]), "why": trip.get("why"), "rooms_total": total, "room": cur,
            "room_end": _iso(min(trip["end"], trip["start"] + (cur + 1) * span)), "rooms": rooms, "back": now >= trip["end"],
            # o guardião só aparece quando ele chega nele (a surpresa de passar ou não fica para as salas seguintes)
            "guard": ({"label": TRIP_GUARD[trip["to"]]["label"], "room": guard["room"], "rooms": guard["rooms"],
                       "passed": guard["passed"] if cur >= guard["room"] + guard["rooms"] - 1 else None}
                      if guard and cur >= guard["room"] else None)}


def _trip_back(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """A volta do bichinho ativo que estava numa expedição de antes de 20/11/2026 (quando elas passaram para os
    moradores): o que ele achou (a sorte é da expedição, então refazer dá o mesmo), o que a personalidade fez no caminho,
    o diário e o sino. Sem equipamento, como as de agora. Devolve se ele voltou."""
    trip = state.get("trip")
    if not trip or now < trip["end"]:
        return False
    spec, name = TRIPS[trip["to"]], row["name"]
    rng = random.Random(f"{trip['seed']}:volta")
    p = personality(row["seed"], state)
    scale = .6 if trip.get("why") == "sensivel" else 1.0
    coins = round(rng.randint(*spec["coins"]) * scale * (1.3 if p["arisco"] >= PERSONA_MIN else 1.0))
    xp = round(spec["xp"] * scale * (1.5 if p["valente"] >= PERSONA_MIN else 1.0))
    found: Counter = Counter(rng.choice(spec["food"]) for _ in range(1 + rng.randrange(3)))
    lucky = 1.5 if p["curioso"] >= PERSONA_MIN else 1.0
    if rng.random() < spec["rare"] * lucky * scale:
        found[rng.choice([*RARE_OF.values(), "acai"])] += 1
    lines = []
    if p["guloso"] >= PERSONA_MIN and found:  # o guloso come metade do que achou no caminho
        eaten = max(1, sum(found.values()) // 2)
        for key in list(found)[:eaten]:
            found[key] -= 1
        found = +found
        state["food"] = _clamp(state["food"] + 20)
        lines.append("comeu no caminho metade do que achou: ele é guloso")
    if p["valente"] >= PERSONA_MIN:
        lines.append("enfrentou um monstrinho no caminho: ele é valente")
        if rng.random() < .3:
            state["health"] = _clamp(state["health"] - 10)
            lines[-1] += " (e voltou com um arranhão)"
    if p["carinhoso"] >= PERSONA_MIN:
        state["joy"] = _clamp(state["joy"] + 15)
        lines.append("fez amizade com um bichinho selvagem: ele é carinhoso")
    if p["disciplinado"]:
        best = max(STATS, key=lambda st: (aptitude(row["seed"], state.get("rarity", "comum"))[st], st))
        if _gain(state, best, 3):
            lines.append(f"treinou {STAT_LABELS[best].lower()} no caminho: ele é disciplinado")
    if trip.get("why") == "sensivel":
        lines.append("se assustou e voltou mais cedo: ele é sensível")
    state["coins"] += coins
    petgear.flow(con, row["user_id"], "moedas", coins, "expedicao")
    state["xp"] += xp
    for key, n in found.items():
        state["items"][key] = state["items"].get(key, 0) + n
    got = [f"{coins} moedas", f"+{xp} de experiência", *(f"{n} {ITEMS[k]['label'].lower()}" for k, n in found.items())]
    if random.Random(f"{trip['seed']}:capsula").random() < spec.get("capsule", 0) * lucky * scale:
        state["capsules"] = state.get("capsules", 0) + 1
        got.append("uma cápsula da máquina do rancho")
    if rng.random() < spec["look"] * lucky:
        look = rng.choice(TRIP_LOOKS)
        if petlook.give(con, row["user_id"], look, now):
            got.append(f"o visual {petlook.LOOKS[look]['label'].lower()}, que não se vende")
    text = f"{name} voltou de {spec['label'].lower()}: {_names(got)}." + "".join(f" {line[0].upper()}{line[1:]}." for line in lines)
    state["trip"] = None
    petdefense.arrive(con, row["user_id"], state["place"], now, row, state)  # a defesa de onde ele estava volta a contar
    _event(con, row, "trip", text, now)
    notify.add(con, row["user_id"], "pet", f"{name} voltou da expedição.", link="#/inicio/bichinho")
    return True


def purse_stow(con: sqlite3.Connection, user_id: int, state: dict) -> None:
    """O bolso é da conta (23/11/2026, a sugestão #16 da caixa): as moedas e as comidas moram no bichinho ativo, e quando
    ele sai (morre, se aposenta ou vai para a reserva) o bolso fica guardado na conta para o próximo ativo."""
    coins = int(state.get("coins") or 0)
    items = {k: n for k, n in (state.get("items") or {}).items() if n > 0}
    state["coins"], state["items"] = 0, {}
    if not coins and not items:
        return
    row = con.execute("SELECT coins, items FROM pet_purse WHERE user_id = ?", (user_id,)).fetchone()
    held = json.loads(row["items"]) if row else {}
    for k, n in items.items():
        held[k] = held.get(k, 0) + n
    con.execute("INSERT INTO pet_purse(user_id, coins, items) VALUES (?, ?, ?)"
                " ON CONFLICT(user_id) DO UPDATE SET coins = excluded.coins, items = excluded.items",
                (user_id, (row["coins"] if row else 0) + coins, json.dumps(held)))


def purse_take(con: sqlite3.Connection, user_id: int, state: dict) -> None:
    """O bichinho que vira o ativo recebe o bolso da conta."""
    row = con.execute("SELECT coins, items FROM pet_purse WHERE user_id = ?", (user_id,)).fetchone()
    if row is None:
        return
    state["coins"] = int(state.get("coins") or 0) + row["coins"]
    items = state.setdefault("items", {})
    for k, n in json.loads(row["items"]).items():
        items[k] = items.get(k, 0) + n
    con.execute("DELETE FROM pet_purse WHERE user_id = ?", (user_id,))


def _bury(con: sqlite3.Connection, row: sqlite3.Row, state: dict) -> str:
    """Leva para o salão o bichinho que morreu: a linha no diário e o aviso para o dono. Devolve a frase."""
    at, cause = state["dead"]["at"], state["dead"]["cause"]
    days = age_days(state, at)
    text = f"{row['name']} morreu {CAUSES[cause]}, com {days} dia{'s' if days != 1 else ''}." + petlegacy.farewell(con, row, state)
    _event(con, row, "death", text, at)
    purse_stow(con, row["user_id"], state)  # o bolso é da conta
    con.execute("UPDATE pets SET retired_at = ?, state = ?, updated_at = ? WHERE id = ?", (_iso(at), json.dumps(state), _iso(at), row["id"]))
    petgear.release(con, row["id"])
    notify.add(con, row["user_id"], "pet", text + " Ele está no salão, e o próximo ovo herda parte das forças dele.",
               link="#/inicio/bichinho")
    return text


def _tree_sweep(con: sqlite3.Connection) -> int:
    """Converte a árvore dos bichinhos vivos (o ativo, a reserva e o rancho) para a versão que vale agora, quando a chave da
    v2 liga ou desliga (`pettalents.version`). Quem é aberto converte na hora (`_upgrade`); a varredura pega os que ninguém
    abre, como os moradores que lutam na Noite da Arena pela ficha guardada. O salão fica como está (a lembrança e a fusão
    traduzem na leitura). Só grava se a ficha não mudou entre ler e escrever."""
    n = 0
    target = pettalents.version()
    for pid, raw in con.execute("SELECT id, state FROM pets WHERE retired_at IS NULL AND json_extract(state, '$.talent_tree') IS NOT NULL"
                                " AND json_extract(state, '$.talent_tree.version') != ?", (target,)).fetchall():
        state = json.loads(raw)
        pettalents.migrate(state)
        n += con.execute("UPDATE pets SET state = ? WHERE id = ? AND state = ?", (json.dumps(state), pid, raw)).rowcount
    return n


def sweep(con: sqlite3.Connection, now: float | None = None) -> int:
    """A varredura (`_sweep`), com o que o tempo faz sozinho contando como "tempo" no fluxo (a defesa e o chefão põem a
    origem deles por cima)."""
    with petmetrics.source("tempo"):
        return _sweep(con, now)


def _sweep(con: sqlite3.Connection, now: float | None = None) -> int:
    """A varredura do servidor: enterra quem morreu e avisa o dono, uma vez por episódio, da fome, da doença e da
    velhice. Devolve quantos avisos saíram (para o servidor acordar o envio ao celular)."""
    now, sent = _ts(now), 0
    from . import petrupture, petrupture_live, petsessions
    with con:
        petrupture.reserve(con, now)
        petrupture_live.advance(con, now)
    petrupture.drive(con, now)  # a escalação da Ruptura
    petreunion.drive(con, now)  # e a da Reunião dos Filhos
    petsessions.refresh(con)  # as sessões do painel ficam na memória do processo: a varredura relê o banco
    with con:
        _tree_sweep(con)
    for (pet_id,) in con.execute("SELECT id FROM pets WHERE retired_at IS NULL AND stash IS NULL").fetchall():
        # a linha de agora, não a do começo da varredura: o presente e o desafio por conta própria (`_auto_gift`,
        # `_auto_duel`) mexem no outro bichinho no meio dela
        row = con.execute("SELECT * FROM pets WHERE id = ? AND retired_at IS NULL AND stash IS NULL", (pet_id,)).fetchone()
        if row is None:
            continue
        state = _open(row, now)
        name = row["name"]
        texts = []
        fight = not state["dead"] and (state["place"] in petdefense.OF or will(state) > 0 or bool(state.get("trip"))
                                       or _trip_due(con, row["user_id"], now) or pethora.pending(state, now))  # há o que fazer
        if not state["dead"]:
            old = (now - state["born"]) > WARN_AGE * state["span"]
            checks = (("fome", state["food"] < WARN_FOOD, f"{name} está com fome. Sem comida ele adoece."),
                      ("doente", state["health"] < WARN_HEALTH, f"{name} está doente. Comida, carinho e um remédio o salvam."),
                      ("velho", old, f"{name} está velhinho: restam poucos dias com ele."))
            warn = dict(state["warn"])
            for key, on, text in checks:
                if on and not warn.get(key):
                    warn[key] = True
                    texts.append(text)
                elif not on and warn.get(key):
                    warn.pop(key)
            if warn == state["warn"] and not fight:
                continue
            state["warn"] = warn
        try:
            # o que a defesa rendeu entra no fluxo como dela (o gatilho anota na gravação); fora da defesa, é o tempo
            with con, petmetrics.source("defesa" if state["place"] in petdefense.OF else "tempo"):  # só grava se ninguém mexeu no bichinho enquanto a conta era feita
                if state["dead"]:
                    if con.execute("UPDATE pets SET updated_at = updated_at WHERE id = ? AND state = ? AND retired_at IS NULL AND stash IS NULL",
                                   (row["id"], row["state"])).rowcount:
                        _bury(con, row, state)
                        sent += 1
                    continue
                before = stage_of(state["xp"])[0]
                if _trip_back(con, row, state, now):  # a volta de uma expedição de antes (a do ativo) avisa o dono
                    sent += 1
                if _trips_back(con, row, state, now):  # a volta do morador avisa o dono mesmo sem ele abrir
                    sent += 1
                petcall.home(con, row, state, now)  # o bichinho volta quando acaba o chamado
                visit_home(con, row, state, now)  # e o da visita à fronteira
                market_home(con, row, state, now)  # e o esquecido na feira
                pethora.guide(con, row, state, now)  # a rota da Hora dos Chefes
                autonomy(con, row, state, now)  # a personalidade age sozinha mesmo sem ninguém olhando
                if state["place"] in petdefense.OF:  # a defesa do lugar anda (e os amigos ajudam na hora certa)
                    petdefense.advance(con, row, state, now)
                petdefense.collect_boss(con, row, state, now)
                petrupture.settle(con, row, state, now)
                pethora.settle(con, row, state, now)  # o baú da Hora dos Chefes, mesmo sem a conta abrir
                _grow(con, row, state, before, now)
                # o lugar vai junto: quem sai sozinho na varredura muda de lugar, e a lista de quem está em cada lugar lê a coluna
                if not con.execute("UPDATE pets SET state = ?, updated_at = ?, place = ? WHERE id = ? AND state = ?",
                                   (json.dumps(state), _iso(now), state["place"], row["id"], row["state"])).rowcount:
                    raise _Raced  # o dono mexeu nele agora: desfaz a defesa também, e a próxima leitura conta de novo
                for text in texts:
                    notify.add(con, row["user_id"], "pet", text, link="#/inicio/bichinho")
                    sent += 1
        except _Raced:
            continue
    sent += petrupture.warn(con, now)
    sent += petrupture.settle_missing(con, now)
    sent += petreunion.warn(con, now)  # a Reunião dos Filhos começa em uma hora: o aviso no sino e no celular
    sent += petnoite.warn(con, now)  # e a Noite da Arena
    sent += pethora.warn(con, now)  # e a Hora dos Chefes
    petnoite.drive(con, now)  # a ida e a volta dos escalados (a rodada da Arena também chama, a cada 30 s)
    arena_round(con, now)  # a rodada da arena de quem está lá (sem aviso: fica no diário)
    with con:  # as métricas: o resumo de cada chefão que acabou, o que a rede fez desde a última gravação e a foto do dia
        petmetrics.summarize_bosses(con, now)
        petmetrics.flush(con)
        petmetrics.prune(con, now)
        con.execute("DELETE FROM pet_live WHERE (fight LIKE 'levas:%' OR fight LIKE 'ruptura:%') AND t0 < ?", (now - 2 * DAY,))  # as rodadas das levas (a luta não acaba)
        if datetime.fromtimestamp(now).hour >= SNAPSHOT_HOUR:
            petmetrics.snapshot(con, now)
    return sent


class _Raced(Exception):
    """Outra gravação chegou antes: a varredura desfaz a dela."""


# --- nascer ---------------------------------------------------------------------------------------

def _elements(inks) -> Counter:
    found = Counter()
    for ink in inks:
        for part in str(ink or "").replace(",", "/").split("/"):
            if part.strip() in ELEMENT_OF:
                found[ELEMENT_OF[part.strip()]] += 1
    return found


def _run_cards(con: sqlite3.Connection, run_id: int) -> list[sqlite3.Row]:
    return con.execute("SELECT c.card_id, c.price_usd, k.ink, k.rarity FROM collection c JOIN cards k ON k.id = c.card_id"
                       " WHERE c.run_id = ?", (run_id,)).fetchall()


def _disc(con: sqlite3.Connection, run: sqlite3.Row) -> dict | None:
    """O que nasce de uma pipeline: o elemento (a cor que mais aparece), a afinidade com cada um, a semente e as forças
    do começo (a semente espalha bastante: cada um nasce bom numa coisa)."""
    cards = _run_cards(con, run["id"])
    if not cards:
        return None
    found = _elements(c["ink"] for c in cards)
    element = found.most_common(1)[0][0] if found else "neutro"
    seed = zlib.crc32(f"{run['id']}:{','.join(sorted(c['card_id'] for c in cards))}".encode())
    rng = random.Random(seed)
    stats = {s: 6 + rng.randrange(19) for s in STATS}
    for key, n in found.items():  # cada cor do booster puxa a força dela
        stats[ELEMENTS[key]["pull"]] += min(10, n // 2)
    if element != "neutro":
        stats[ELEMENTS[element]["pull"]] += 6 + min(10, round(math.log2(1 + sum(c["price_usd"] or 0 for c in cards)) * 1.5))
    stats["vida"] += min(10, len(cards) // 6)
    aff = {k: float(min(12, n)) for k, n in found.items()}
    if element != "neutro":
        aff[element] = max(aff[element], AFF_MIN) + 2
    try:
        ranks = [games.get(run["game"] or "lorcana").rarity_rank(c["rarity"]) for c in cards]
    except Exception:
        ranks = []
    rare = any((c["price_usd"] or 0) >= 10 for c in cards) or any(r >= 3 for r in ranks)
    return {"run_id": run["id"], "game": run["game"] or "lorcana", "cards": len(cards), "element": element, "seed": seed,
            "stats": stats, "aff": aff, "rare": rare}


def suggest(seed: int) -> str:
    rng = random.Random(seed ^ 0x5EED)
    return "".join(rng.choice(SYLLABLES) for _ in range(rng.choice((2, 2, 3)))).capitalize()


def _egg(seed: int, element: str) -> dict:
    return {"palette": petart.palette(seed, element), "frames": petart.egg(seed)}


def discs(con: sqlite3.Connection, user_id: int, limit: int = 12) -> list[dict]:
    """As pipelines que a pessoa pode chocar, das mais novas para as mais velhas, com o que cada uma daria."""
    out = []
    rows = con.execute(
        f"SELECT id, game, kind, COALESCE(finished_at, created_at) AS at FROM runs WHERE user_id = ? AND status = 'done'"
        f" AND kind IN ({','.join('?' * len(DISC_KINDS))}) AND id NOT IN (SELECT run_id FROM pet_pulls) ORDER BY id DESC LIMIT 40",
        (user_id, *DISC_KINDS)).fetchall()
    for run in rows:
        d = _disc(con, run)
        if d is None:
            continue
        try:
            game = games.get(d["game"]).short
        except Exception:
            game = d["game"]
        out.append({"run_id": d["run_id"], "game": game, "cards": d["cards"], "at": run["at"], "element": d["element"],
                    "element_label": ELEMENTS[d["element"]]["label"], "suggest": suggest(d["seed"]),
                    "egg": _egg(d["seed"], d["element"])})
        if len(out) >= limit:
            break
    return out


def _name(name: str) -> str:
    name = " ".join((name or "").split())
    if not name:
        raise ValueError("Dê um nome ao bichinho.")
    if len(name) > NAME_MAX:
        raise ValueError(f"O nome tem no máximo {NAME_MAX} letras.")
    return name


def _ranch_seed(con: sqlite3.Connection, user_id: int) -> int:
    """A semente do próximo ovo do rancho da pessoa (o que não vem de pipeline): muda a cada bichinho que ela teve."""
    count = con.execute("SELECT COUNT(*) FROM pets WHERE user_id = ?", (user_id,)).fetchone()[0]
    return zlib.crc32(f"ovo:{user_id}:{count}".encode())


def birth_element(con: sqlite3.Connection, row: sqlite3.Row) -> str:
    """O elemento com que ele nasceu, refeito das cartas: as escolhidas no gacha ou, nos de antes do gacha, a pipeline
    toda. Sem as cartas, "neutro"."""
    ids = [c["id"] for c in json.loads(row["state"]).get("cards") or [] if c.get("id")]
    if ids:
        return species(con, ids)["element"]
    run = con.execute("SELECT * FROM runs WHERE id = ?", (row["run_id"],)).fetchone() if row["run_id"] else None
    disc = _disc(con, run) if run else None
    return disc["element"] if disc else "neutro"


def restore_natures(con: sqlite3.Connection, now: float | None = None, dry: bool = False) -> list[dict]:
    """Uma vez, na chegada da natureza (16/11/2026): o elemento deixou de mudar com a afinidade, e os bichinhos vivos que
    tinham mudado voltam ao de nascimento (a afinidade fica e decide o segundo). Quem nasceu sem elemento, ou de quem não
    dá para refazer as cartas, fica com o de agora (o despertar dele já aconteceu). Devolve o que mudou."""
    now, changed = _ts(now), []
    for row in con.execute("SELECT * FROM pets WHERE retired_at IS NULL ORDER BY id").fetchall():
        birth = birth_element(con, row)
        if birth == "neutro" or birth == row["element"]:
            continue
        changed.append({"pet": row["id"], "name": row["name"], "from": row["element"], "to": birth})
        if dry:
            continue
        state = json.loads(row["state"])
        state["element2"] = None  # refeito pela afinidade na próxima leitura
        with con:
            con.execute("UPDATE pets SET element = ?, state = ? WHERE id = ?", (birth, json.dumps(state), row["id"]))
            _event(con, row, "element", f"{row['name']} voltou à natureza dele, {_the(birth)}: o elemento com que nasceu não muda mais. "
                   "A afinidade agora decide o segundo elemento.", now)
    return changed


def species(con: sqlite3.Connection, card_ids: list[str]) -> dict:
    """O monstrinho que as cartas escolhidas dão, o mesmo para as mesmas cartas em qualquer conta e em qualquer pipeline:
    a semente sai só dos ids delas. As cores das cartas dão o elemento e a afinidade; a raridade e o preço de cada uma,
    as forças do começo."""
    ids = sorted(set(card_ids))
    rows = con.execute(f"SELECT id, game, name, ink, rarity, usd FROM cards WHERE id IN ({','.join('?' * len(ids))})", ids).fetchall()
    seed = zlib.crc32(("especie:" + ",".join(ids)).encode())
    rng = random.Random(seed)
    found = _elements(r["ink"] for r in rows)
    element = max(found, key=lambda k: (found[k], -WHEEL.index(k))) if found else "neutro"
    stats = {s_: 6 + rng.randrange(13) for s_ in STATS}
    rare = False
    for r in sorted(rows, key=lambda r: r["id"]):
        try:
            rank = max(0, games.get(r["game"] or "lorcana").rarity_rank(r["rarity"]))
        except Exception:
            rank = 0
        rare |= rank >= 3 or (r["usd"] or 0) >= 10
        power = 3 + 3 * rank + min(9, round(math.log2(1 + (r["usd"] or 0)) * 2))
        own = _elements([r["ink"]])
        stat = ELEMENTS[own.most_common(1)[0][0]]["pull"] if own else rng.choice(STATS)
        stats[stat] += power
        stats[rng.choice(STATS)] += power // 2
    aff = {k: float(min(12, 4 * n)) for k, n in found.items()}
    if element != "neutro":
        aff[element] = max(aff[element], AFF_MIN) + 2
    names = {r["id"]: r["name"] for r in rows}
    return {"seed": seed, "element": element, "stats": stats, "aff": aff, "rare": rare, "game": rows[0]["game"] if rows else None,
            "cards": [{"id": i, "name": names.get(i, i)} for i in ids]}


def _pull_run(con: sqlite3.Connection, user_id: int, run_id: int) -> sqlite3.Row:
    run = con.execute(f"SELECT id, game, kind FROM runs WHERE id = ? AND user_id = ? AND status = 'done'"
                      f" AND kind IN ({','.join('?' * len(DISC_KINDS))})", (run_id, user_id, *DISC_KINDS)).fetchone()
    if run is None:
        raise LookupError("Essa pipeline não existe ou ainda não terminou.")
    if con.execute("SELECT 1 FROM pet_pulls WHERE run_id = ?", (run_id,)).fetchone():
        raise ValueError("Essa pipeline já virou um monstrinho. Use outra.")
    return run


def locked(con: sqlite3.Connection, user_id: int) -> set[str]:
    """As cartas que já viraram monstrinho nesta conta (não se escolhem de novo, venham de que pipeline vierem)."""
    return {r[0] for r in con.execute("SELECT card_id FROM pet_cards WHERE user_id = ?", (user_id,))}


def _picks(total: int) -> int:
    """Quantas cartas o cardline escolhe: uma nas pipelines pequenas, duas num booster, três num cadastro grande."""
    return 1 if total <= 5 else 2 if total < 30 else 3


def choose(con: sqlite3.Connection, user_id: int, run_id: int) -> tuple[list[str], int]:
    """As cartas que o cardline escolhe para o monstrinho (a pessoa não escolhe): as mais marcantes da pipeline que ainda
    não viraram monstrinho nesta conta. Primeiro a mais rara (no empate, a mais valiosa); as seguintes, de preferência de
    outra cor, para o monstrinho juntar elementos. Devolve as cartas e quantas ficaram de fora (a sorte da raridade)."""
    rows = con.execute("SELECT c.card_id, k.ink, k.rarity, k.game, COALESCE(c.price_usd, k.usd) AS usd FROM collection c"
                       " JOIN cards k ON k.id = c.card_id WHERE c.run_id = ?", (run_id,)).fetchall()
    used = locked(con, user_id)
    best: dict[str, tuple] = {}
    for r in rows:
        if r["card_id"] in used:
            continue
        try:
            rank = games.get(r["game"] or "lorcana").rarity_rank(r["rarity"])
        except Exception:
            rank = 0
        score = (rank, r["usd"] or 0.0, r["card_id"])
        if r["card_id"] not in best or score > best[r["card_id"]][0]:
            own = _elements([r["ink"]])
            best[r["card_id"]] = (score, own.most_common(1)[0][0] if own else "neutro")
    ranked = sorted(best, key=lambda c: best[c][0], reverse=True)
    picked: list[str] = []
    for _ in range(min(_picks(len(rows)), len(ranked))):
        colors = {best[c][1] for c in picked}
        rest = [c for c in ranked if c not in picked]
        fresh = [c for c in rest if best[c][1] not in colors]
        picked.append((fresh or rest)[0])
    return picked, len(rows) - len(picked)


def pull_runs(con: sqlite3.Connection, user_id: int, limit: int = 30) -> list[dict]:
    """As pipelines que ainda podem virar monstrinho (prontas, com cartas livres e sem ter virado nenhum), cada uma com
    quantas cartas o cardline vai escolher, quantas ficam de fora e a chance de cada raridade."""
    out = []
    for run in con.execute(f"SELECT id, game, kind, COALESCE(finished_at, created_at) AS at FROM runs WHERE user_id = ? AND status = 'done'"
                           f" AND kind IN ({','.join('?' * len(DISC_KINDS))}) AND id NOT IN (SELECT run_id FROM pet_pulls)"
                           " ORDER BY id DESC LIMIT 60", (user_id, *DISC_KINDS)):
        picked, pool = choose(con, user_id, run["id"])
        if not picked:
            continue
        try:
            game = games.get(run["game"] or "lorcana").short
        except Exception:
            game = run["game"]
        out.append({"run_id": run["id"], "game": game, "kind": run["kind"], "at": run["at"], "cards": pool + len(picked),
                     "chosen": len(picked), "pool": pool, "shiny": round(shiny_odds(pool), 5),
                     "odds": [{"key": r, "label": MON_RARITIES[r]["label"], "chance": round(v, 5)} for r, v in odds(pool).items()]})
        if len(out) >= limit:
            break
    return out


def _roll(pool: int, rare_card: bool) -> tuple[str, bool]:
    """O sorteio do gacha, de verdade (não da semente): a raridade e o brilho, com as chances das cartas de fora."""
    rng = secrets.SystemRandom()
    table = odds(pool)
    pick, r = "comum", rng.random()
    for key, chance in table.items():
        if r < chance:
            pick = key
            break
        r -= chance
    return pick, rng.random() < shiny_odds(pool, rare_card)


def hatch(con: sqlite3.Connection, user_id: int, run_id: int | None, name: str, now: float | None = None,
          cards: list[str] | None = None) -> int:
    """Deriva um monstrinho (devolve o id dele): o gacha de uma pipeline (`derive`, com as cartas que o cardline escolhe)
    ou, sem pipeline e sem nenhum bichinho, o ovo do rancho."""
    return derive(con, user_id, run_id, cards, name, now)["pet"]


def lay_egg(con: sqlite3.Connection, user_id: int, now: float, seed: int, origin: str, label: str, rarity: str | None = None,
            odds_: dict[str, float] | None = None, element: str | None = None, warm: int | None = None) -> int:
    """Guarda um ovo (03/12/2026, o dono: "o ovo de recompensa precisa ser um ovo, e ele precisa ser aberto [...] no rancho,
    numa chocadeira"): o bichinho só nasce quando a pessoa abre (`open_egg`). A raridade fixa (`rarity`) ou a tabela
    (`odds_`), sorteada ao abrir, para a surpresa ficar na abertura. Com `warm` (a hora da Reunião), o ovo fica esquentando:
    não abre até a Rainha das Doze dela cair ou ir embora (`petreunion.warming`). Grava dentro da transação de quem chama."""
    cur = con.execute("INSERT INTO pet_eggs(user_id, at, origin, label, seed, rarity, odds, element, warm) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                      (user_id, now, origin, label, int(seed) & 0x7FFFFFFF, rarity, json.dumps(odds_) if odds_ else None, element, warm))
    return cur.lastrowid


def egg_known(row) -> dict:
    """O que se sabe de um ovo guardado antes de abrir (11/12/2026, o dono: "se o ovo for lendário não tem distinção alguma
    de um ovo normal"): a raridade fixa (`rarity`, a da Rainha é sempre lendária; o ovo selvagem, sem tabela, é sempre
    comum) ou, no ovo de tabela, o piso (`floor`, a menor raridade que pode sair), o teto (`best`, a maior com ao menos
    0,1%) e a chance de cada uma (`odds`), com a do lendário à parte (`legend`). A surpresa fica na abertura só quando há o que sortear (a decisão de 03/12/2026)."""
    order = list(MON_RARITIES)
    table = json.loads(row["odds"]) if row["odds"] else None
    if row["rarity"] or not table:
        r = row["rarity"] or "comum"
        return {"rarity": r, "floor": r, "best": r, "legend": 1.0 if r == "lendario" else 0.0, "odds": None}
    table = {k: v for k, v in table.items() if k in MON_RARITIES and v >= .001}
    floor = min(table, key=order.index)
    return {"rarity": None, "floor": floor, "best": max(table, key=order.index), "legend": round(table.get("lendario", 0.0), 4),
            "odds": [{"key": k, "label": MON_RARITIES[k]["label"], "chance": round(table[k], 4)} for k in order if k in table]}


def egg_view(row, con: sqlite3.Connection | None = None, now: float | None = None) -> dict:
    """Um ovo guardado como a página e as automações o veem: de onde veio, o desenho e o que se sabe dele (`egg_known`). O
    ovo da Reunião que espera a Rainha vem com `warm` (até quando ela fica e o texto), quando há o banco para conferir."""
    warm = None
    if con is not None and row["warm"] is not None and row["hatched"] is None:
        warm = petreunion.warming(con, row["user_id"], row["warm"], _ts(now))
    return {"id": row["id"], "origin": row["origin"], "label": row["label"], "at": row["at"],
            "egg": _egg(row["seed"], row["element"] or "neutro"), "warm": warm, **egg_known(row)}


def eggs(con: sqlite3.Connection, user_id: int, now: float | None = None) -> list[dict]:
    """Os ovos guardados da conta, para a chocadeira: de onde veio, o desenho e o que se sabe dele (a raridade fixa, ou o
    piso e a chance do lendário; o sorteio da tabela só acontece ao abrir) e, no ovo que espera a Rainha, `warm`."""
    now = _ts(now)
    return [egg_view(r, con, now) for r in con.execute("SELECT * FROM pet_eggs WHERE user_id = ? AND hatched IS NULL ORDER BY at", (user_id,))]


def open_egg(con: sqlite3.Connection, user_id: int, egg_id: int, name: str | None = None, now: float | None = None) -> dict:
    """Abre um ovo guardado na chocadeira: sorteia a raridade (a tabela dele, com a semente dele: abrir de novo não muda) e o
    bichinho nasce, para a reserva se já há um ativo (a reserva cheia não barra, como o ovo selvagem). Devolve o mesmo que o
    gacha da pipeline (`derive`), para a revelação, com `origin_label`."""
    now = _ts(now)
    row = con.execute("SELECT * FROM pet_eggs WHERE id = ? AND user_id = ?", (egg_id, user_id)).fetchone()
    if row is None:
        raise LookupError("Esse ovo não está na sua chocadeira.")
    if row["hatched"] is not None:
        raise ValueError("Esse ovo já foi aberto.")
    if row["warm"] is not None and (w := petreunion.warming(con, user_id, row["warm"], now)):
        raise ValueError(w["text"])
    rarity = row["rarity"]
    if rarity is None and row["odds"]:
        table = json.loads(row["odds"])
        rarity = random.Random(zlib.crc32(f"ovo:{row['seed']}".encode())).choices(list(table), weights=list(table.values()))[0]
    with con:
        res = derive(con, user_id, None, None, (name or "").strip() or suggest(row["seed"]), now, wild=row["seed"], tx=False,
                     rarity=rarity or "comum", element=row["element"], origin_label=f"de um ovo {row['label']}")
        con.execute("UPDATE pet_eggs SET hatched = ?, pet_id = ? WHERE id = ?", (now, res["pet"], egg_id))
    return res | {"origin_label": row["label"]}


def derive(con: sqlite3.Connection, user_id: int, run_id: int | None, cards: list[str] | None, name: str, now: float | None = None,
           wild: int | None = None, tx: bool = True, rarity: str | None = None, origin_label: str | None = None,
           element: str | None = None) -> dict:
    """O gacha: o cardline escolhe as cartas da pipeline (`choose`; `cards` à mão é só para os testes), elas decidem o
    monstrinho, e as que ficam de fora puxam a sorte da raridade e do brilho. A pipeline vira um monstrinho uma vez só, e
    as cartas escolhidas ficam travadas na conta. Se já existe um bichinho ativo, o novo vai para a reserva (onde o tempo
    não passa).

    Com `wild` (a semente de uma expedição), é o ovo selvagem que o morador achou: o ovo do rancho (comum, sem carta e
    sem a sorte das cartas), mesmo para quem já tem bichinhos, e ele vai para a reserva mesmo cheia (a trouxinha já o
    mostrou). Com `tx` falso, grava dentro da transação de quem chama (a volta da expedição, na varredura). `rarity` força a
    raridade do ovo sem pipeline (o ovo da Carta Primeira é sempre lendário), `element` o elemento (o ovo do covil, do
    elemento do chefão; sem ele, neutro), e `origin_label` diz de onde ele veio."""
    now, name = _ts(now), _name(name)
    living = _living(con, user_id, now)
    stashed = con.execute("SELECT COUNT(*) FROM pets WHERE user_id = ? AND retired_at IS NULL AND stash IS NOT NULL", (user_id,)).fetchone()[0]
    if living and stashed >= RESERVE and wild is None:
        raise ValueError(f"A reserva está cheia ({RESERVE}). Solte um monstrinho para derivar outro.")
    if run_id is None:
        if (living or stashed) and wild is None:
            raise ValueError("O ovo do rancho é só para quem ainda não tem nenhum monstrinho. Derive de uma pipeline.")
        seed = wild if wild is not None else _ranch_seed(con, user_id)
        rng = random.Random(seed)
        sp = {"seed": seed, "element": element or "neutro", "stats": {s_: 6 + rng.randrange(17) for s_ in STATS}, "aff": {}, "rare": False,
              "game": None, "cards": []}
        pool = 0
    else:
        _pull_run(con, user_id, run_id)
        rows = con.execute("SELECT c.card_id, k.rarity, k.game, COALESCE(c.price_usd, k.usd) AS usd FROM collection c JOIN cards k ON k.id = c.card_id"
                           " WHERE c.run_id = ?", (run_id,)).fetchall()
        if not rows:
            raise LookupError("Essa pipeline não tem cartas para derivar. Escolha outra.")
        used = locked(con, user_id)
        if cards is None:  # quem escolhe é o cardline: as cartas mais marcantes que ainda não viraram monstrinho
            cards = choose(con, user_id, run_id)[0]
            if not cards:
                raise ValueError("Todas as cartas dessa pipeline já viraram monstrinho. Use outra.")
        cards = list(dict.fromkeys(cards))
        if not 1 <= len(cards) <= PULL_MAX:
            raise ValueError(f"Escolha de 1 a {PULL_MAX} cartas da pipeline.")
        have = {r["card_id"] for r in rows}
        if any(c not in have for c in cards):
            raise ValueError("Essa carta não está nessa pipeline.")
        if any(c in used for c in cards):
            raise ValueError("Essa carta já virou monstrinho nesta conta. Escolha outra.")
        sp = species(con, cards)
        pool = len(rows) - len(cards)
    rarity, shine = _roll(pool, sp["rare"]) if run_id is not None else (rarity or "comum", False)  # o ovo do rancho não tem sorte
    if run_id is not None and not shine and petdex.has(con, user_id, "amuleto"):  # o amuleto brilhante (Monstrodex completo): outra chance
        shine = secrets.SystemRandom().random() < shiny_odds(pool, sp["rare"])
    info = MON_RARITIES[rarity]
    stats = {k: round(v * info["boost"]) for k, v in sp["stats"].items()}
    body = petart.body_of(sp["seed"], sp["element"])
    if run_id is not None and sp["element"] == "mare" and body == "anfibio":
        body = petart.petcuia.BODY
    state = _fresh(stats, now, sp["seed"], sp["aff"], body)
    if petart.uses_native_sprite(body, sp["element"]):
        _element({"element": sp["element"]}, state)
    state.update(shiny=shine, rarity=rarity, cards=sp["cards"], quirks=roll_quirks(secrets.SystemRandom()), talent_tree=pettalents.new_tree(),
                 origin=origin_hues(con, [c["id"] for c in sp["cards"]]), origin_v=ORIGIN_V)
    state["span"] += info["days"] * DAY
    state["home"] = petranch.placed(con, user_id)  # o que está posto no rancho vale para ele quando estiver em casa
    elder = con.execute("SELECT name, state FROM pets WHERE user_id = ? AND retired_at IS NOT NULL AND json_extract(state, '$.released') IS NULL"
                        " AND json_extract(state, '$.fused_into') IS NULL ORDER BY id DESC LIMIT 1", (user_id,)).fetchone()
    petlegacy.birth(con, user_id, state)  # a linhagem da conta e a volta rápida
    if elder and not living:  # a herança: parte das forças do último que foi para o salão (10%, mais 1% por ponto de linhagem)
        share = petlegacy.heir_share(state["lineage"])
        for stat, value in json.loads(elder["state"])["stats"].items():
            _gain(state, stat, value * share)
    state["born_stats"] = dict(state["stats"])  # o começo, para a barra das forças dizer de onde veio cada ponto
    with con if tx else contextlib.nullcontext():
        if con.execute("SELECT 1 FROM pets WHERE user_id = ? LIMIT 1", (user_id,)).fetchone():
            state["coins"], state["items"] = 0, {}  # o kit do começo é só do primeiro da conta: o bolso é da conta
        petgear.flow(con, user_id, "moedas", state["coins"], "inicio")
        if not living:
            purse_take(con, user_id, state)
        cur = con.execute("INSERT INTO pets(user_id, name, game, run_id, element, seed, born_at, state, updated_at, place, stash)"
                          " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'rancho', ?)",
                          (user_id, name, sp["game"], run_id, sp["element"], sp["seed"], _iso(now), json.dumps(state), _iso(now),
                           _iso(now) if living else None))
        row = con.execute("SELECT * FROM pets WHERE id = ?", (cur.lastrowid,)).fetchone()
        if living:
            state["frozen_at"] = now
            con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state), row["id"]))
        if run_id is not None:
            con.execute("INSERT INTO pet_pulls(run_id, user_id, pet_id, at, cards, pool, rarity, shiny) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (run_id, user_id, row["id"], _iso(now), json.dumps(cards), pool, rarity, int(shine)))
            con.executemany("INSERT OR IGNORE INTO pet_cards(user_id, card_id, pet_id, at) VALUES (?, ?, ?, ?)",
                            [(user_id, c, row["id"], _iso(now)) for c in cards])
        origin = (f"da pipeline #{run_id}, de {_names([c['name'] for c in sp['cards']])}" if run_id
                  else origin_label or ("de um ovo selvagem da expedição" if wild is not None else "de um ovo do rancho"))
        _event(con, row, "born", f"{name} nasceu {origin}: {info['label'].lower()} ({'★' * info['stars']})" + (", brilhante!" if shine else ".")
               + (f" Herdou forças de {elder['name']}." if elder and not living else "") + (" Foi para a reserva." if living else ""), now,
               link=f"#/pipelines/{run_id}" if run_id else None)
        _starter(con, row, now) if not living else None
    return {"pet": row["id"], "name": name, "rarity": rarity, "rarity_label": info["label"], "stars": info["stars"], "shiny": shine,
            "cards": [c["name"] for c in sp["cards"]], "species_label": _species_label(state),
            "pool": pool, "reserve": bool(living), "element": sp["element"], "element_label": ELEMENTS[sp["element"]]["label"],
            "sprite": petart.sprite(sp["seed"], sp["element"], "filhote", poses=("idle", "happy"), body=state["body"], shiny=shine, rarity=rarity, element2=state["element2"],
                                    quirks=state["quirks"], origin=state["origin"]),
            "egg": _egg(sp["seed"], sp["element"])}


def _names(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " e " + names[-1]


TIMES = ("at", "born", "will_at")  # as horas do estado que andam juntas quando ele sai da reserva


def _thaw(state: dict, delta: float) -> None:
    """Tira da reserva: as horas do estado andam o tempo que ele ficou parado, para nada ter passado para ele."""
    for key in TIMES:
        if state.get(key):
            state[key] += delta
    if state.get("sleep_until", 0) > 0:
        state["sleep_until"] += delta
    if state.get("stay"):
        state["stay"]["at"] += delta
    if state.get("last"):
        state["last"]["at"] += delta
    for table in ("stim", "habit"):
        for k, v in list(state.get(table, {}).items()):
            if isinstance(v, (list, tuple)) and len(v) == 2:
                state[table][k] = [v[0], v[1] + delta]
    state["game"] = None
    state.pop("frozen_at", None)


def swap_count(state: dict, now: float) -> int:
    """Quantas vezes ele virou o ativo hoje."""
    got = state.get("swaps") or {}
    return got.get("n", 0) if got.get("day") == _day(now) else 0


def swap_cost(state: dict, now: float) -> int:
    """O preço de ele virar o ativo agora: grátis nas `SWAP_FREE` primeiras do dia, depois `SWAP_BASE` dobrando."""
    k = swap_count(state, now)
    return 0 if k < SWAP_FREE else SWAP_BASE * 2 ** (k - SWAP_FREE)


def swap_to(state: dict) -> str:
    """Para onde vai o ativo de agora se este entrar no lugar dele: a Arena, a vaga do rancho ou a reserva."""
    return "arena" if state.get("arena_post") else "rancho" if state.get("job") else "reserva"


def swap_info(state: dict, now: float) -> dict:
    """O que a página e os agentes leem antes de trocar: o preço, quantas vezes ele já entrou hoje e para onde o ativo vai."""
    return {"swap_cost": swap_cost(state, now), "swaps_today": swap_count(state, now), "swap_to": swap_to(state)}


def _merge_day(old, new):
    """Junta dois contadores do mesmo dia: o maior número, a união das listas e o resto pelo de quem sai."""
    if isinstance(old, dict) and isinstance(new, dict):
        return {k: _merge_day(old.get(k), new.get(k)) if k in old and k in new else (old[k] if k in old else new[k]) for k in old.keys() | new.keys()}
    if isinstance(old, list) and isinstance(new, list):
        return old + [x for x in new if x not in old]
    if isinstance(old, (int, float)) and isinstance(new, (int, float)) and not isinstance(old, bool):
        return max(old, new)
    return old


def carry_quotas(old: dict, new: dict, now: float) -> None:
    """As cotas do dia passam do ativo que sai para o que entra (`DAY_QUOTAS` e os objetivos do dia e da semana): o
    bolso é da conta, e a cota também. Junta pelo maior, então quem já tinha contado hoje não ganha de novo."""
    day = _day(now)
    for key in DAY_QUOTAS:
        mine = old.get(key)
        if not isinstance(mine, dict) or mine.get("day") != day:
            continue
        theirs = new.get(key)
        new[key] = _merge_day(mine, theirs) if isinstance(theirs, dict) and theirs.get("day") == day else json.loads(json.dumps(mine))
    g_old, g_new = petgoals._goals(old, now), petgoals._goals(new, now)
    for n, paid in (("n_day", "paid_day"), ("n_week", "paid_week")):
        g_new[n] = _merge_day(g_old[n], g_new[n])
        g_new[paid] = _merge_day(g_old[paid], g_new[paid])


def swap(con: sqlite3.Connection, user_id: int, pet_id: int, now: float | None = None, cost: int | None = None) -> dict:
    """Troca de lugar (a sugestão #44): o monstrinho vira o ativo, e o ativo de agora fica no lugar dele (na reserva, na
    vaga do rancho com o ofício do elemento dele, ou no posto da Arena). A primeira troca de cada um no dia é grátis; as
    outras custam `swap_cost`, pago pelo bolso do ativo. `cost` é o preço que a pessoa viu: se não bate, `PriceChanged`.
    As cotas do dia andam com o ativo (`carry_quotas`). Devolve o que aconteceu: `paid`, `went` e `text`."""
    now = _ts(now)
    row = con.execute("SELECT * FROM pets WHERE id = ? AND user_id = ? AND retired_at IS NULL AND stash IS NOT NULL",
                      (pet_id, user_id)).fetchone()
    if row is None:
        raise LookupError("Esse monstrinho não está na reserva nem no rancho.")
    first = json.loads(row["state"])
    if first.get("trip"):
        raise ValueError(f"{away_text(row['name'], first['trip'])} Ele troca de lugar quando voltar.")
    if petcall.ranch_busy(first, now):
        raise ValueError(petcall.ranch_busy_text(row["name"]))
    living = _living(con, user_id, now)
    for who, st_ in [(row, first)] + ([living] if living else []):  # o escalado da Noite fica na Arena até o fim
        if petnoite.holding(st_, now):
            raise ValueError(petnoite.held_text(who["name"], st_))
    price = swap_cost(first, now) if living else 0
    if cost is not None and cost != price or cost is None and price:
        raise PriceChanged(f"Trocar por {row['name']} custa {petranch._num(price)} moedas agora (a troca grátis dele hoje já foi). "
                           f"Mande \"cost\": {price} para confirmar.")
    went = "reserva"
    with con:
        if living:
            cur, state = living
            if state.get("coins", 0) < price:
                raise ValueError(f"Faltam moedas: trocar por {row['name']} custa {petranch._num(price)} agora, e {cur['name']} tem {petranch._num(state.get('coins', 0))}.")
            petranch.work(con, cur, state, now)  # o ofício e o descanso dos moradores até agora (quem vem do rancho chega descansado)
            row = con.execute("SELECT * FROM pets WHERE id = ?", (row["id"],)).fetchone()
            went = swap_to(json.loads(row["state"]))
            if json.loads(row["state"]).get("arena_post"):
                arena_leave(con, row, now)  # quem entra sai do ciclo ao vivo na hora; o ativo de agora entra no posto dele
            if cur["place"] == ARENA:
                arena_leave(con, cur, now)
            if price:
                state["coins"] -= price
                petgear.flow(con, user_id, "moedas", -price, "troca")
            petdefense.leave(con, cur, state, now)
            called = state.pop("called", None)
            if called:
                petcall.note_departure(con, cur, called, f"{cur['name']} saiu do chamado e foi para a reserva.", now)
            state["frozen_at"] = now
            purse_stow(con, user_id, state)
            if went != "reserva":
                state["job"] = {"at": now, "acc": 0.0, "xp": 0.0}  # a vaga de quem entrou, com o ofício do elemento dele
            _save(con, cur, state, now)
            con.execute("UPDATE pets SET stash = ? WHERE id = ?", (_iso(now), cur["id"]))
            _event(con, cur, "stash", {"reserva": f"{cur['name']} foi para a reserva.",
                                       "rancho": f"{cur['name']} foi morar no rancho, na vaga de {row['name']}.",
                                       "arena": f"{cur['name']} foi para a Arena, no lugar de {row['name']}."}[went], now)
        new = _stored(row, now)
        _thaw(new, now - new.get("frozen_at", now))
        new.pop("job", None)  # quem morava no rancho volta a ser o ativo
        new.pop("arena_post", None)
        if living:
            carry_quotas(state, new, now)
        new["swaps"] = {"day": _day(now), "n": swap_count(new, now) + 1}
        new["place"], new["stay"] = "rancho", {"at": now, "finds": 0}
        new["home"] = petranch.placed(con, user_id)
        purse_take(con, user_id, new)
        con.execute("UPDATE pets SET stash = NULL, place = 'rancho', state = ?, updated_at = ? WHERE id = ?", (json.dumps(new), _iso(now), row["id"]))
        _event(con, row, "stash", f"{row['name']} virou o ativo e voltou para o rancho." + (f" A troca custou {petranch._num(price)} moedas." if price else ""), now)
        if living and went == "arena":
            arena_post(con, user_id, "ir", cur["id"], now)
    where = {"reserva": "na reserva", "rancho": "no rancho, no ofício dele", "arena": "na Arena, lutando os ciclos"}[went]
    text = f"{row['name']} é o ativo agora." + (f" {cur['name']} ficou {where}." if living else "") + (f" A troca custou {petranch._num(price)} moedas." if price else "")
    return {"paid": price, "went": went if living else None, "text": text}


def release(con: sqlite3.Connection, user_id: int, pet_id: int, now: float | None = None) -> int:
    """A despedida de um monstrinho da reserva (o morador também): ele vai para o salão e deixa cristais pelo que viveu
    (`petlegacy.leaves`). Até 23/11/2026 deixava moedas para o ativo e se chamava "soltar" (a sugestão #10 da caixa: dois
    verbos para o mesmo salão confundiam). Devolve os cristais."""
    now = _ts(now)
    row = con.execute("SELECT * FROM pets WHERE id = ? AND user_id = ? AND retired_at IS NULL AND stash IS NOT NULL",
                      (pet_id, user_id)).fetchone()
    if row is None:
        raise LookupError("Esse monstrinho não está na reserva.")
    state = _stored(row, now)
    if state.get("trip"):
        raise ValueError(f"{away_text(row['name'], state['trip'])} Dá para se despedir quando ele voltar.")
    if state.get("arena_post"):
        raise ValueError(f"{row['name']} está na Arena. Traga-o de volta pelo cartão da Arena para se despedir.")
    with con:
        state["released"] = True
        state.pop("job", None)
        left = petlegacy.farewell(con, row, state, released=True)
        con.execute("UPDATE pets SET retired_at = ?, stash = NULL, state = ? WHERE id = ?", (_iso(now), json.dumps(state), row["id"]))
        petgear.release(con, row["id"])
        _event(con, row, "retire", f"{row['name']} se despediu e foi para o salão." + left, now)
    return state["legacy"]["crystals"]


def reserve(con: sqlite3.Connection, user_id: int) -> list[dict]:
    """Os monstrinhos da reserva, do mais novo para o mais velho."""
    people: dict = {}
    out = []
    now, has_active = time.time(), active(con, user_id) is not None
    for r in con.execute("SELECT * FROM pets WHERE user_id = ? AND retired_at IS NULL AND stash IS NOT NULL ORDER BY id DESC", (user_id,)):
        state = petgoals.preview(con, r, _stored(r, 0), time.time())  # os marcos que ele já alcançou, sem gravar
        left = petlegacy.leaves(state, True)
        out.append(_card(con, r, state, 0, people) | {"since": r["stash"], "cards": [c["name"] for c in state.get("cards", [])],
                                                     "level": level_of(state.get("xp", 0)), "job": bool(state.get("job")),
                                                     "away": bool(state.get("trip") or state.get("arena_post")),
                                                     "leaves": left["crystals"], "leaves_marks": left["marks"], "leaves_goals": left["goals"],
                                                     "life": petgoals.life_view(state, state.get("frozen_at") or state["born"])}  # parado: a idade de quando parou
                   | swap_info(json.loads(r["state"]), now) | ({} if has_active else {"swap_cost": 0}))
    return out


def _starter(con: sqlite3.Connection, row: sqlite3.Row, now: float) -> bool:
    """O primeiro equipamento da conta, de presente e já vestido: um item comum de nível 1. Só uma vez por conta."""
    if con.execute("SELECT 1 FROM pet_gear WHERE user_id = ? LIMIT 1", (row["user_id"],)).fetchone():
        return False
    item = petgear.make(random.Random(f"{row['seed']}:presente"), 1)
    item.update(rarity="comum", element=None)
    item_id = petgear.add(con, row["user_id"], item, "presente", now)
    petgear.equip(con, row["user_id"], item_id, row["id"])
    _event(con, row, "gear", f"{row['name']} ganhou o primeiro equipamento: {petgear.name(item)}. O baú fica na ficha.", now)
    return True


def _living(con: sqlite3.Connection, user_id: int, now: float) -> tuple[sqlite3.Row, dict] | None:
    """O bichinho ativo da conta com o estado em `now`. Se ele morreu nesse meio tempo, é enterrado aqui e não há mais
    bichinho ativo."""
    row = active(con, user_id)
    if row is None:
        return None
    state = _open(row, now)
    if state["dead"]:
        with con:
            _bury(con, row, state)
        return None
    return row, state


def _mine(con: sqlite3.Connection, user_id: int, now: float) -> tuple[sqlite3.Row, dict]:
    found = _living(con, user_id, now)
    if found is None:
        raise LookupError("Você não tem um bichinho agora. Choque um ovo no Início.")
    return found


def farewell_view(con: sqlite3.Connection, user_id: int, state: dict) -> dict:
    """O que o ativo deixa se a pessoa se despedir agora (a confirmação mostra antes do toque): os cristais, a linhagem,
    quanto das forças o próximo herda e até que nível ele ganha a volta rápida. A mesma conta do `petlegacy.farewell`."""
    left = petlegacy.leaves(state)
    full = left["goals"] >= len(petgoals.LIFE)
    return left | {"heir": petlegacy.heir_share(min(petlegacy.LINEAGE_MAX, petlegacy.lineage(con, user_id) + left["lineage"])),
                   "catchup": int((petlegacy.CATCHUP_FULL if full else petlegacy.CATCHUP) * level_of(state.get("xp", 0)))}


def rename(con: sqlite3.Connection, user_id: int, name: str) -> None:
    row, _ = _mine(con, user_id, _ts(None))
    with con:
        con.execute("UPDATE pets SET name = ? WHERE id = ?", (_name(name), row["id"]))


def rename_reserve(con: sqlite3.Connection, user_id: int, pet_id: int, name: str) -> None:
    """O nome do que acabou de nascer na reserva (a chocadeira e a fusão: a pessoa vê quem nasceu e só então dá o nome)."""
    row = con.execute(f"SELECT id FROM pets WHERE id = ? AND user_id = ? AND retired_at IS NULL AND stash IS NOT NULL", (pet_id, user_id)).fetchone()
    if row is None:
        raise LookupError("Esse bichinho não está na sua reserva.")
    with con:
        con.execute("UPDATE pets SET name = ? WHERE id = ?", (_name(name), pet_id))


def retire(con: sqlite3.Connection, user_id: int, now: float | None = None) -> None:
    """Aposenta o bichinho: ele vai para o salão, deixa os cristais e a linhagem (`petlegacy.farewell`), e o próximo
    herda parte das forças dele."""
    now = _ts(now)
    row, state = _mine(con, user_id, now)
    state.pop("called", None)
    with con:
        _event(con, row, "retire", f"{row['name']} se despediu e foi para o salão." + petlegacy.farewell(con, row, state), now)
        _moment_diary(con, row, state, now)  # o momento que passou sem resposta fica registrado (`pet_moments`)
        purse_stow(con, user_id, state)
        con.execute("UPDATE pets SET retired_at = ?, state = ? WHERE id = ?", (_iso(now), json.dumps(state), row["id"]))
        petgear.release(con, row["id"])


# --- as pipelines ---------------------------------------------------------------------------------

# a reação à pipeline (17/11/2026, o dono: "mais sinergia com as pipelines e com a rede, usando e retroalimentando"): a
# rede sente a pipeline que terminou (as cartas novas, a carta rara, a expectativa) junto com as barras dele, e a expressão
# que vence decide o que ela rende a mais. Depois, o resultado molda a rede (`REACT_MOLD`): a carta rara ensina a festejar,
# a pipeline comum ensina a prestar atenção, a falha ensina a frustração. Quem abre muito e cuida bem cria um bichinho que
# aproveita mais as pipelines
REACT = {
    "festeja": "festejou as cartas: metade a mais de moedas e alegria",
    "observa": "estudou as cartas: o dobro de experiência e de afinidade",
    "pede": "pediu um petisco no meio das cartas, e ganhou",
}
REACT_MOLD = {"rara": {"raridade>brincalhao": .03, "trabalho>curioso": .02}, "comum": {"novidade>curioso": .015, "trabalho>foco": .01},
              "falha": {"falha>frustrado": .03}}


def react(row: sqlite3.Row, state: dict, run_id: int, n_cards: int, find: bool, now: float) -> str | None:
    """O que a rede faz com a pipeline que terminou: a expressão que vence (`EXPRESS`), com a mesma pipeline dando sempre
    a mesma reação para o mesmo estado."""
    felt = senses(state, now, novidade=.25 if find else _clamp(.2 + n_cards / 60, 0, .7), raridade=1.0 if find else 0.0)
    return _brain(row, state, felt, run_id * 13 + 5, ms=200, where="reacao").winner(petbrain.EXPRESS)


def absorb(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """Passa para o bichinho as pipelines da pessoa que terminaram (ou falharam) desde que ele nasceu, uma vez cada: a
    comida da cor das cartas, as moedas, a afinidade e, com carta rara, a iguaria. Devolve se algo mudou."""
    runs = con.execute(
        "SELECT id, status, game FROM runs r WHERE user_id = ? AND status IN ('done', 'failed')"
        f" AND kind IN ({','.join('?' * len(RUN_KINDS))}) AND COALESCE(finished_at, created_at) >= ?"
        " AND COALESCE(json_extract(options, '$.partner_video'), 0) = 0 AND id NOT IN (SELECT run_id FROM partner_runs)"
        " AND NOT EXISTS (SELECT 1 FROM pet_events e WHERE e.pet_id = ? AND e.kind = 'run' AND e.ref = r.id || ':' || r.status)"
        " ORDER BY id LIMIT ?", (row["user_id"], *RUN_KINDS, row["born_at"], row["id"], SYNC_MAX)).fetchall()
    before = stage_of(state["xp"])[0]
    by_element = {p["element"]: p["item"] for p in PLACES.values() if p.get("element")}
    for run in runs:
        ref, link = f"{run['id']}:{run['status']}", f"#/pipelines/{run['id']}"
        if run["status"] == "failed":
            if _event(con, row, "run", f"A pipeline #{run['id']} falhou, e {row['name']} ficou emburrado.", now, ref, link):
                state["expect"] = petbrain.expect(state["expect"], False)
                state["joy"] = _clamp(state["joy"] - 4)
                _stim(state, "falha", .8, now)
                _mold(state, REACT_MOLD["falha"], 1.0)
            continue
        cards = _run_cards(con, run["id"])
        try:
            ranks = [games.get(run["game"] or "lorcana").rarity_rank(c["rarity"]) for c in cards]
        except Exception:
            ranks = []
        find = any((c["price_usd"] or 0) >= 10 for c in cards) or any(r >= 3 for r in ranks)
        found = _elements(c["ink"] for c in cards)
        got = Counter({"biscoito": 1 + min(2, len(cards) // 12)})
        for key, _ in found.most_common(2):
            got[by_element[key]] += 1
        got["guarana"] += 1  # toda pipeline que termina dá um pique
        luck = random.Random(f"{row['seed']}:{run['id']}:sorte")  # a mesma pipeline dá sempre a mesma sorte
        if luck.random() < RARE_FIND:  # a comida rara da cor que mais apareceu (ou de uma qualquer)
            top = found.most_common(1)[0][0] if found else luck.choice(WHEEL)
            got[RARE_OF[top]] += 1
        if find:
            if random.Random(f"{row['seed']}:{run['id']}:iguaria").random() < IGUARIA_FIND:  # o dia de vida é raro
                got["iguaria"] += 1
            roll = luck.random()
            if roll < LEGEND_FIND:
                got["nectar"] += 1
            elif roll < EPIC_FIND:
                got["bolo"] += 1
        coins = 4 + min(8, len(cards) // 8) + (8 if find else 0)
        drop = petgear.make(luck, 1 + min(GEAR_LEVEL, len(cards) // 3), 1 if find else 0, None, petgear.cap(level_of(state["xp"]), now)) \
            if find or luck.random() < GEAR_FIND else None
        if find and luck.random() < ACAI_FIND:
            got["acai"] += 1
        did = react(row, state, run["id"], len(cards), find, now)  # a rede decide o que ele faz com as cartas
        xp, aff_k = XP["pipeline"], 1.0
        if did == "festeja":
            coins = round(coins * 1.5)
        elif did == "observa":
            xp, aff_k = 2 * XP["pipeline"], 2.0
        elif did == "pede":
            got[by_element[found.most_common(1)[0][0]] if found else "biscoito"] += 1
        items = ", ".join(f"{n} {ITEMS[k]['label'].lower()}" for k, n in got.items())
        text = f"A pipeline #{run['id']} terminou: {items} e {coins} moedas" + (" (saiu carta rara)" if find else "")
        if drop:
            text += f". No meio das cartas: {petgear.name(drop)} ({petgear.RARITIES[drop['rarity']]['label'].lower()}, nível {drop['level']})"
        if did in REACT:
            text += f". {row['name']} {REACT[did]}"
        if not _event(con, row, "run", text + ".", now, ref, link):
            continue
        if petgoals.pipeline_counts(now):  # a pipeline saiu dos objetivos (20/12/2026): só conta até `petgoals.ITEMS_FROM`
            petgoals.tick(con, row, state, "pipeline", now)
        if drop:
            petgear.add(con, row["user_id"], drop, f"pipeline:{run['id']}", now)
        for key, n in got.items():
            state["items"][key] = state["items"].get(key, 0) + n
        _stash_nectar(con, row, state)  # o néctar fica guardado na conta
        state["coins"] += coins
        petgear.flow(con, row["user_id"], "moedas", coins, "pipelines")
        for key, n in found.items():  # as cores das cartas puxam o elemento dele
            state["aff"][key] = round(state["aff"].get(key, 0.0) + aff_k * min(4.0, n / 3), 2)
        if row["element"] in found:  # as cartas do elemento dele o fortalecem
            _gain(state, ELEMENTS[row["element"]]["pull"], min(5, found[row["element"]]))
        if did == "festeja":
            state["joy"] = _clamp(state["joy"] + 12)
        state["xp"] += xp
        state["expect"] = petbrain.expect(state["expect"], True)
        _stim(state, "raridade" if find else "novidade", 1.0 if find else .8, now)
        _mold(state, REACT_MOLD["rara" if find else "comum"], 1.0)  # o resultado volta para a rede
    if runs:
        _grow(con, row, state, before, now)
    return bool(runs)


def _stash_nectar(con: sqlite3.Connection, row: sqlite3.Row, state: dict) -> bool:
    """Passa para a conta o néctar que está na sacola do bichinho (o que chegou por ela e o que ficou de antes de
    17/11/2026). Devolve se algo mudou."""
    n = state["items"].pop("nectar", 0)
    if n > 0:
        petgear.give(con, row["user_id"], "nectar", n)
    return n > 0


def nectar_left(state: dict) -> int:
    """Os dias de vida que o néctar ainda dá a este bichinho."""
    return sum(NECTAR_DAYS[state.get("nectar_used", 0):])


RESOURCES = (  # a mochila (17/11/2026): o que a conta e o bichinho guardam, de onde vem e para que serve
    ("moedas", "Moedas", "A defesa (até o nível 300), as pipelines, as lutas, os chefões e a ajuda aos amigos.",
     "A feira, a forja, o elevar, a máquina do rancho e o refazer."),
    ("po", "Pó de forja", "Desmontar itens (mais na raridade alta), o covil e a liga.", "Refinar, elevar e refazer os talentos."),
    ("pedra", "Pedra de proteção", "O chefão da defesa (5%), o chefão de evento (sempre), o covil e a liga (uma a cada 3 dias cheios).",
     "Segurar o item na forja do +10 em diante e refazer os talentos."),
    ("cristal", "Cristal de memória", "Os bichinhos que vão para o salão, pela raridade e pelo nível, e as expedições (a Ilha, e o fim de quem passa o guardião).",
     "Trocar o efeito de um item, o cubo e o presente aos amigos."),
    ("nectar", "Néctar dourado", "A pipeline com carta rara (2%), o chefão de cem em cem níveis (10%) e a liga (um a cada 10 dias cheios).",
     "Devolver a saúde e dar dias de vida (3, 2 e 1 por bichinho)."),
    ("frag", "Fragmentos de relíquia", "O chefão de evento e o covil, de cada chefão.", "Subir as estrelas da relíquia do mesmo chefão e fundir bichinhos."),
    ("capsulas", "Cápsulas", "Os chefões e as expedições de longe.", "Uma volta grátis na máquina do rancho."),
)


def resources(con: sqlite3.Connection, user_id: int, state: dict) -> list[dict]:
    """A mochila para a página: quanto há de cada recurso, de onde vem e para que serve."""
    m = petgear.mats(con, user_id)
    have = {"moedas": state["coins"], "capsulas": state.get("capsules", 0), "frag": sum(v for k, v in m.items() if k.startswith("frag:")),
            **{k: m.get(k, 0) for k in ("po", "pedra", "cristal", "nectar")}}
    return [{"key": k, "label": label, "n": have[k], "from": src, "use": use} for k, label, src, use in RESOURCES]


def _working(con: sqlite3.Connection, user_id: int) -> tuple[int, float] | None:
    """A pipeline da pessoa que está rodando (ou na fila), e o quanto isso chama a atenção dele."""
    run = con.execute("SELECT id, status FROM runs WHERE user_id = ? AND status IN ('running', 'queued')"
                      " ORDER BY status = 'running' DESC, id LIMIT 1", (user_id,)).fetchone()
    return (run["id"], 1.0 if run["status"] == "running" else .4) if run else None


# --- o humor --------------------------------------------------------------------------------------

def senses(state: dict, now: float, **extra: float) -> dict[str, float]:
    """O que a rede sente agora: as barras, a dor (a saúde baixa), os estímulos que ainda não passaram e o vínculo."""
    out = {"fome": _clamp(1 - state["food"] / 80, 0, 1), "sono": _clamp(1 - state["energy"] / 70, 0, 1),
           "tedio": _clamp(1 - state["joy"] / 75, 0, 1), "dor": _clamp(1 - state["health"] / 60, 0, 1),
           "vinculo": bond(state) / 100}
    for channel in state["stim"]:
        out[channel] = _stim_level(state, channel, now)
    out.update(extra)
    return out


POSE = {"festeja": "happy", "observa": "watch", "passeia": "walk", "pede": "idle", "cochila": "sleep", "emburra": "angry",
        "murcha": "sad", None: "idle"}
SAY = {  # o que a linha de baixo da tela diz: por expressão e pelo sentido mais forte
    ("festeja", "raridade"): "{n} não para de pular: saiu carta rara!", ("festeja", "novidade"): "{n} ficou animado com as cartas novas.",
    ("festeja", "comida"): "{n} adorou a comida.", ("festeja", "carinho"): "{n} está todo feliz com o carinho.",
    ("festeja", "visita"): "{n} recebeu visita e gostou.", ("festeja", None): "{n} está contente.",
    ("observa", "trabalho"): "{n} está de olho na pipeline #{run}.", ("observa", None): "{n} está prestando atenção.",
    ("passeia", None): "{n} está sem o que fazer e saiu passeando.", ("pede", None): "{n} está com fome.",
    ("cochila", None): "{n} está caindo de sono.", ("emburra", "falha"): "{n} ficou emburrado: algo deu errado.",
    ("emburra", "bronca"): "{n} ficou emburrado com a bronca.", ("emburra", None): "{n} está emburrado.",
    ("murcha", "bronca"): "{n} murchou com a bronca.", ("murcha", "dor"): "{n} está doente.", ("murcha", None): "{n} está tristinho.",
    (None, None): "{n} está tranquilo.",
}


def _brain(row: sqlite3.Row, state: dict, felt: dict[str, float], salt: int, ms: int = 260, where: str = "humor",
           group: tuple[str, ...] | None = petbrain.EXPRESS) -> petbrain.Activity:
    """Roda a rede. `where` é o uso (o humor da tela, a reação à pipeline, a defesa, o treino, a arena) e `group` os motores
    que ela decide ali (None: só o humor): os dois vão para as métricas (petmetrics.brain), com o tempo que levou."""
    t0 = time.perf_counter()
    out = petbrain.run(row["seed"], petidentity.temper(state, row["seed"]), state["learned"], felt, ms=ms, salt=salt,
                       tune=ELEMENTS[row["element"]]["tune"])
    petmetrics.brain(row["user_id"], where, time.perf_counter() - t0, out.winner(group) if group else False)
    return out


def _learn(row: sqlite3.Row, state: dict, where: str, trace: dict[str, float], reward: float, now: float | None = None,
           did: str | None = None) -> None:
    """O aprendizado da rede (o elogio, a bronca, o mini jogo, a luta), com a conta nas métricas e no caderno do comportamento
    (`petbehavior.note_learning`: de onde veio, quanto valeu, o que mudou e, no ensino deliberado, a decisão `did`)."""
    before = state["learned"]
    state["learned"] = petbrain.learn(before, trace, reward)
    petmetrics.learned(row["user_id"], where, before, state["learned"], reward)
    petbehavior.note_learning(state, where, before, state["learned"], reward, _ts(now), did)


def _learn_fight(row: sqlite3.Row, state: dict, where: str, fighter: dict, won: bool, scale: float, now: float) -> None:
    """A lição de uma luta (a Mente, `petmind`): o crédito de cada jogada pelos Instintos dele, mais um pouco do resultado,
    com o esquecimento lento. As Marcas mexem no tamanho (`petlean.learn_scale`: o Resiliente guarda o que funcionava, o
    Duelista aprende mais)."""
    negative = petlean.learn_scale(state, -1.0) / petlean.learn_scale(state, 1.0)
    stage = stage_of(state["xp"])[0]  # a fase: o filhote aprende mais depressa e esquece mais, o veterano guarda (`petmind`)
    if not won and petlean.is_night(now):  # à noite a derrota ensina mais ao intenso e menos ao estável (a Emoção)
        scale *= max(.5, 1 + .3 * petidentity.axis(state, row["seed"], "emocao"))
    delta = petmind.lesson(fighter, won, scale * petlean.learn_scale(state, 1.0) * petmind.rate(stage), negative)
    mind = petmind.book(state)
    mind["habits"] = petmind.habits_after(petmind.habits(state), fighter, won)  # os Hábitos andam na hora
    before = state["learned"]
    preview = petmind.apply(before, delta, petmind.forget(stage))  # o que a lição faria: a conta e o caderno do dia contam já
    petmind.draft(state, delta, where, now, petmind.forget(stage))
    petmind.remember(state, fighter, where, now, {"desafio": "O desafio", "arena": "A rodada da arena"}.get(where, where))  # a lição espera o sono no rascunho do dia
    reward = scale if won else -scale
    petmetrics.learned(row["user_id"], where, before, preview, reward)
    petbehavior.note_learning(state, where, before, preview, reward, _ts(now), None)


BOSS_LEARN = .05  # o que a rede aprende por rodada de chefão (100 s; a arena, .03 a cada 3 minutos)
BOSS_FADE = .55  # e o esquecimento de cada rodada, nessa fração do da arena: por hora, o chefão esquece o mesmo que a arena


def learn_boss(row: sqlite3.Row, state: dict, mind_: dict, stood: bool, now: float) -> None:
    """A lição de uma rodada de chefão (`petreunion.think`, 20/12/2026, o dono: "a rede precisa aprender também nos chefes"):
    o crédito de cada escolha da rede (o dano dado menos o levado no trecho dela), mais um pouco do resultado, que aqui é
    terminar a rodada de pé. Os Hábitos dos chefões são à parte dos da arena (a régua do valor é outra); a rede é a mesma."""
    f = dict(mind_)
    f["habits"] = dict(((state.get("mind") or {}).get("boss_habits")) or {})  # os de agora: a sala guardou os da entrada
    if not f.get("acct") and not f.get("trace"):
        return
    negative = petlean.learn_scale(state, -1.0) / petlean.learn_scale(state, 1.0)
    stage = stage_of(state["xp"])[0]
    delta = petmind.lesson(f, stood, BOSS_LEARN * petlean.learn_scale(state, 1.0) * petmind.rate(stage), negative)
    book = petmind.book(state)
    book["boss_habits"] = petmind.habits_after(f["habits"], f, stood)
    before = state["learned"]
    fade = petmind.forget(stage) * BOSS_FADE
    preview = petmind.apply(before, delta, fade)
    petmind.draft(state, delta, "chefoes", now, fade)
    if not any(x["where"] == "chefoes" and now - x["at"] < 3600 for x in book.get("fights") or []):  # uma rodada por hora
        petmind.remember(state, f, "chefoes", now, "O chefão")  # para o ensino pela reprise, sem tirar a vez das outras lutas
    reward = BOSS_LEARN if stood else -BOSS_LEARN
    petmetrics.learned(row["user_id"], "chefoes", before, preview, reward)
    petbehavior.note_learning(state, "chefoes", before, preview, reward, _ts(now), None)
    plans = (f.get("plans") or {})
    if plans:  # a memória do chefão: o plano da rodada vale pelo saldo da rodada inteira (`petreunion.plan_for`)
        from . import petreunion
        memory = book.setdefault("boss_plan", {})
        for boss, move in plans.items():
            seen = memory.setdefault(boss, {})
            v, n = seen.get(move, (f["value"], 0))
            seen[move] = [round(v + petreunion.PLAN_RATE * (f["value"] - v) if n else f["value"], 4), n + 1]
    for move, n in (f.get("seen") or {}).items():  # o que a rede escolheu, contado (a régua dos chefões aprendendo)
        petmetrics.note(row["user_id"], "rede", f"aplica:chefoes:{move}", n)


def mind(row: sqlite3.Row, state: dict, now: float) -> dict:
    """O humor da hora em jogo (`petbrain.drive`): o que a rede, com o que ele sente agora, dá no posto da defesa. Vale
    por hora, para a defesa não mudar de rodada em rodada."""
    out = petbrain.drive(_brain(row, state, senses(state, now), int(now // 3600) * 7 + 3, ms=160, where="defesa", group=None))
    petmetrics.note(row["user_id"], "rede", f"humor:defesa:{out['top'] or 'nenhum'}")
    for k, v in out["mods"].items():  # o quanto o humor mexeu no posto (a soma; a média é v / n do humor)
        petmetrics.note(row["user_id"], "rede", f"efeito:defesa:{k}", 1, v)
    out["label"] = petbrain.LABELS[out["top"]] if out["top"] else None
    out["text"] = petbrain.drive_text(out["mods"])
    return out


def mood(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> dict:
    """O que ele está fazendo agora (a pose e a frase) e a atividade da rede que deu nisso."""
    working = _working(con, row["user_id"])
    felt = senses(state, now, **({"trabalho": working[1] * (.4 + .6 * state["expect"])} if working else {}))
    activity = _brain(row, state, felt, int(now // 30))
    if asleep(state, now):
        return {"express": "cochila", "pose": "sleep", "text": f"{row['name']} está dormindo.", "activity": activity, "watching": None}
    if state.get("trip"):
        back = datetime.fromtimestamp(state["trip"]["end"]).strftime("%H:%M")
        return {"express": "passeia", "pose": "walk", "text": f"{row['name']} está na expedição ({TRIPS[state['trip']['to']]['label']}) e volta às {back}.",
                "activity": activity, "watching": None}
    express = activity.winner(petbrain.EXPRESS)
    cause = max((s for s in felt if s not in ("vinculo", "fome", "sono", "tedio")), key=lambda s: felt[s], default=None)
    if cause is not None and felt[cause] < .15:
        cause = None
    text = SAY.get((express, cause)) or SAY[(express, None)]
    w = weather(state["place"], now)
    like = weather_like(lead(row, state)[0], w)
    if cause is None and like and express in ("passeia", "festeja", "murcha", None):  # nada mais forte: o que ele acha do tempo
        art = "a" if w in ("chuva", "tempestade", "neve", "nevoa") else "o"
        text = f"{{n}} adora {art} {WEATHERS[w].lower()}." if like > 0 else f"{{n}} não gosta d{art} {WEATHERS[w].lower()}."
    if state["health"] < WARN_HEALTH and express not in ("murcha",):
        text = "{n} está doente: precisa de comida, de carinho e de um remédio."
    elif state["food"] <= 0:
        text = "{n} está faminto: sem comida ele adoece."
    return {"express": express, "pose": POSE[express], "text": text.format(n=row["name"], run=working[0] if working else ""),
            "activity": activity, "watching": working[0] if working and express == "observa" else None}


def _monitor(activity: petbrain.Activity | None, acts: tuple[str, ...] = petbrain.EXPRESS) -> dict | None:
    """A atividade da rede para o monitor da página: a taxa (Hz) e os disparos no tempo de cada população. `acts` são
    as saídas que estavam em jogo: o que ele faz parado (o padrão) ou, no treino, obedecer e teimar."""
    if activity is None:
        return None
    groups = (("Sentidos", petbrain.SENSES), ("Humor", petbrain.MOODS), ("Ação", acts))
    return {"bins": petbrain.BINS, "neurons": petbrain.N, "groups": [{"label": label, "pops": [
        {"key": p, "label": petbrain.LABELS[p], "rate": activity.rates[p], "raster": activity.raster[p]} for p in pops]}
        for label, pops in groups]}


# --- a tela ---------------------------------------------------------------------------------------

def _art(item) -> dict | None:
    """O equipamento como o desenho precisa: o tipo e o desenho de cada item vestido, e as cores e a raridade do mais
    forte (todos saem no material dele, para o corpo não virar uma colcha de retalhos)."""
    items = petgear._many(item)
    if not items:
        return None
    top = petgear.best(items)
    return {"kind": top["kind"], "shape": top["shape"], "kinds": [[i["kind"], _look(i), i["rarity"]] for i in items],
            "colors": petgear.colors(top), "rarity": top["rarity"]}  # a raridade de cada um decide como ele aparece no corpo


def _look(item) -> int:
    """O desenho do item no corpo: o do tipo, ou o do lendário de 02/12/2026 que tem o traço dele (`petart._gear_unico`)."""
    shape = petart.unique_shape(petgear.unique_of(item)) if item["rarity"] == "lendario" else None
    return item["shape"] if shape is None else shape


def _sprite(row: sqlite3.Row, state: dict, poses: tuple[str, ...] = petart.POSES, item=None) -> dict:
    sprite = petart.sprite(row["seed"], row["element"], stage_of(state["xp"])[0], state["form"], poses, state["style"],
                         state["form2"], state["element2"], state["body"], state["shiny"], _art(item), state.get("rarity", "comum"),
                         state.get("quirks"), marks(state), state.get("origin"), _talent_marks(row, state),
                         RARE_FORMS.get(state.get("rare_form") or "", {}).get("look"), **_look_args(state, item))
    sprite["veil"] = petlook.veil(state)  # a aura ou as asas compradas: a página desenha em volta dele
    return sprite


# o rastro que um lendário deixa quando ele anda (02/12/2026), pela lore de cada um (`PET_TRAIL_FX` na página): as
# Sandálias da Maré Cheia, a água que sobe onde ele pisa; as do Vento Verde, o vento que passa por baixo e a folha que
# sobe; as Grevas do Trovão, o estalo no passo e o eco que chega depois. O rastro comprado no ateliê vem antes: é a
# escolha de quem joga. Só o lendário (o épico com o efeito de um único, de antes de 17/11/2026, fica sem)
ITEM_TRAILS = {"sandalias_mare": "mare_cheia", "sandalias_vento": "vento_verde", "grevas_trovao": "trovao"}


def _look_args(state: dict, item) -> dict:
    args = petlook.sprite_args(state)
    if not args.get("trail"):
        worn = [petgear.unique_of(i) for i in petgear._many(item) if i["rarity"] == "lendario"] if item else []
        args["trail"] = next((ITEM_TRAILS[k] for k in worn if k in ITEM_TRAILS), args.get("trail"))
    return args


def _look_refund(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """A tinta e o chapéu saíram do ateliê (03/12/2026): quem comprou recebe cinco vezes o preço, uma vez, com o aviso."""
    had = "look_refund" in state
    if not petlook.refund(con, row, state, now):
        return False
    coins = (state.get("look_refund") or {}).get("coins", 0)
    if coins and not had:
        text = f"A tinta e o chapéu saíram do ateliê. O que você comprou voltou cinco vezes: {coins:,} moedas.".replace(",", ".")
        _event(con, row, "look", text, now)
        notify.add(con, row["user_id"], "pet", text, link="#/inicio/bichinho")
    return True


def _color(row: sqlite3.Row, state: dict) -> str:
    """A cor do corpo dele para a bolinha de quem veste no baú (a sugestão #23 da caixa): o tom do corpo, com a luz
    presa numa faixa legível nos dois temas (a tinta noite e a tinta neve saem escuras ou claras demais para uma
    bolinha de 8 px)."""
    base = petart.palette(row["seed"], row["element"], shiny=state["shiny"], paint=petlook.sprite_args(state).get("paint"))[3]
    r, g, b = (int(base[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, light, s = colorsys.rgb_to_hls(r, g, b)
    r, g, b = colorsys.hls_to_rgb(h, min(.68, max(.42, light)), s)
    return f"#{round(r * 255):02x}{round(g * 255):02x}{round(b * 255):02x}"


def _talent_marks(row: sqlite3.Row, state: dict) -> list[str]:
    """As marcas dos talentos no corpo (o emblema leva o elemento dele)."""
    out = []
    for key in dict.fromkeys(state.get("talents") or []):  # o talento de nível II ou III deixa a marca uma vez só
        mark = petpower.TALENTS.get(key, {}).get("mark")
        if mark:
            out.append(f"emblema-{row['element']}" if mark == "emblema" else mark)
    return out


def _arena_badge(con: sqlite3.Connection, row: sqlite3.Row, now: float) -> dict | None:
    """Os troféus da Arena da conta, que aparecem com o bichinho ativo dela (24/11/2026, o dono), e se ela é a campeã de
    ontem (o troféu que vale hoje)."""
    keys = row.keys()
    if any(k in keys and row[k] is not None for k in ("retired_at", "stash")):
        return None
    n, holder = arena_trophies(con, row["user_id"]), row["user_id"] in arena_holders(con, now)
    return {"trophies": n, "holder": holder} if n or holder else None


def _card(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float, people: dict,
          poses: tuple[str, ...] = ("idle",)) -> dict:
    """O bichinho em poucas linhas (a cena de um lugar, a lista dos outros, o salão)."""
    stage = stage_of(state["xp"])
    place = state["place"] if state["place"] in PLACES else "rancho"
    item = petgear.worn(con, row["id"])
    return {"id": row["id"], "name": row["name"], "owner": feed._person(con, row["user_id"], people), "element": row["element"],
            "element_label": ELEMENTS[row["element"]]["label"], "element2": state["element2"],
            "element2_label": ELEMENTS[state["element2"]]["label"] if state["element2"] else None,
            "stage": stage[0], "stage_label": stage[1], "species_label": _species_label(state), "kind": kind_label(state), "trophies": state["trophies"],
            "arena": _arena_badge(con, row, now),
            "place": place, "place_label": PLACES[place]["label"], "asleep": asleep(state, now), "shiny": state["shiny"],
            "gear": petgear.name(item) if item else None, "sprite": _sprite(row, state, poses, item),
            "rarity": state.get("rarity", "comum"), "rarity_label": MON_RARITIES[state.get("rarity", "comum")]["label"],
            "stars": MON_RARITIES[state.get("rarity", "comum")]["stars"],
            "habits": habits(row, state, now) if now else None}


def _fight_block(con: sqlite3.Connection, me: sqlite3.Row | None, mine: dict | None, rival: sqlite3.Row, theirs: dict,
                 now: float) -> str | None:
    """Por que este desafio não pode acontecer agora (ou None, se pode)."""
    if me is None or mine is None or mine["dead"]:
        return "Choque um ovo para desafiar."
    if mine.get("trip"):
        return f"{me['name']} está na expedição."
    if asleep(mine, now):
        return f"{me['name']} está dormindo. Acorde-o para lutar."
    if mine["health"] < 30:
        return f"{me['name']} está doente demais para lutar. Cuide dele antes."
    day = _day(now)
    today = con.execute("SELECT b_pet, json_extract(log, '$.revenge') AS rev FROM pet_battles WHERE a_user = ? AND at >= ?"
                        " AND json_extract(log, '$.round') IS NOT 1",
                        (me["user_id"], day)).fetchall()
    if sum(r["b_pet"] == rival["id"] for r in today) >= RIVAL_DAY:
        return f"Vocês já lutaram {RIVAL_DAY} vezes hoje. Amanhã {rival['name']} aceita outro desafio."
    if not revenge_open(mine, rival["id"]) and sum(not r["rev"] for r in today) >= BATTLES_DAY:  # a revanche não gasta o desafio do dia
        return f"Foram {BATTLES_DAY} desafios hoje. Amanhã tem mais."
    return None


def revenge_open(state: dict, rival_id: int) -> bool:
    """A revanche (17/11/2026): o rival que venceu ele mais vezes do que perdeu. Desafiá-lo não gasta o desafio do dia, e
    vencer rende o dobro na liga."""
    g = (state.get("rivals") or {}).get(str(rival_id))
    return bool(g) and g.get("lost", 0) > g.get("won", 0)


BEATS = {"tanque": "golpe", "golpe": "arcano", "arcano": "tanque"}  # o triângulo: cada jeito vence o seguinte
BUILD_WORD = {"tanque": "o tanque", "golpe": "o golpe", "arcano": "o arcano"}


def _why(fighters: list[dict], winners: list[int]) -> dict | None:
    """Por que quem perdeu (entre quem desafiou e quem foi desafiado) perdeu, em poucas linhas, e o que tentar: o jeito
    (o triângulo), o elemento, os itens e o treino."""
    if (0 in winners) == (1 in winners):
        return None
    w, l = (fighters[0], fighters[1]) if 0 in winners else (fighters[1], fighters[0])
    lean = lambda f: pettalents.lean(f["state"])  # noqa: E731
    gear = lambda f: sum(petgear.bonus(f["item"], f["state"]["stats"]).values()) if f["item"] else 0  # noqa: E731
    trained = lambda f: sum(f["state"]["stats"].values())  # noqa: E731
    lw, ll = lean(w), lean(l)
    lines, tips = [], []
    if ll == "suporte" and len(fighters) == 2:
        lines.append("No duelo, o suporte gasta golpes e poderes de ajuda sem um aliado para recebê-los.")
    if lw and ll and BEATS.get(lw) == ll:
        counter = next(k for k, v in BEATS.items() if v == lw)
        lines.append(f"O jeito: {w['row']['name']} puxa para {BUILD_WORD[lw]}, que vence {BUILD_WORD[ll]}.")
        tips.append(f"{BUILD_WORD[counter][0].upper()}{BUILD_WORD[counter][1:]} vence {BUILD_WORD[lw]}: use um conjunto salvo de itens "
                    f"de {counter} ou refaça os talentos.")
    if edge(w["element"], l["element"]) > 0:
        lines.append(f"O elemento: {ELEMENTS[w['element']]['label']} vence {ELEMENTS[l['element']]['label']}.")
    gw, gl = gear(w), gear(l)
    if gw > 1.2 * max(1, gl):
        lines.append(f"Os itens: os de {w['row']['name']} somam {gw} nas forças; os de {l['row']['name']}, {gl}.")
        tips.append("Eleve e refine os itens, e segure o muro da defesa para achar outros.")
    tw, tl = trained(w), trained(l)
    if tw > 1.2 * max(1, tl):
        lines.append(f"O treino: {w['row']['name']} tem {tw} nas forças treinadas; {l['row']['name']}, {tl}.")
        tips.append("Treine as forças do jeito dele.")
    if not lines:
        lines.append("Foi equilibrada: a rede de cada um escolhe o jeito na hora, e desta vez deu o outro.")
    return {"pet": l["row"]["id"], "name": l["row"]["name"], "lines": lines, "tips": tips[:2]}


def company(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> list[sqlite3.Row]:
    """Quem está com ele agora: os bichinhos acordados (e não na expedição) das contas que o dono pode ver, no mesmo
    lugar. No rancho, ninguém (é a casa)."""
    user = auth.get_user(con, row["user_id"])
    ids = (feed.visible(con, user) - {row["user_id"]}) if user and state["place"] != "rancho" else set()
    if not ids:
        return []
    out = []
    for other in con.execute(f"SELECT * FROM pets WHERE {LIVE} AND place = ? AND user_id IN ({','.join('?' * len(ids))}) ORDER BY id",
                             (state["place"], *ids)).fetchall():
        theirs = _open(other, now)
        if not theirs["dead"] and not asleep(theirs, now) and not theirs.get("trip"):
            out.append(other)
    return out


def _cheered(con: sqlite3.Connection, pet_id: int, visitor: int, now: float) -> bool:
    return con.execute("SELECT 1 FROM pet_events WHERE pet_id = ? AND kind = 'visit' AND ref = ?",
                       (pet_id, f"{visitor}:{_day(now)}")).fetchone() is not None


def _others(con: sqlite3.Connection, viewer: auth.User, now: float, place: str | None = None, skip: int | None = None) -> list[dict]:
    """Os bichinhos vivos das outras contas que quem olha pode ver (num lugar, ou todos), com o que ela pode fazer com
    cada um. O rancho é a casa: lá ninguém de fora aparece."""
    if not viewer.id or place == "rancho":
        return []
    ids = feed.visible(con, viewer) - {viewer.id}
    if not ids:
        return []
    sql = f"SELECT * FROM pets WHERE {LIVE} AND user_id IN ({','.join('?' * len(ids))})"
    args: list = list(ids)
    if place:
        sql += " AND place = ?"
        args.append(place)
    close = feed.following(con, viewer.id)
    me = active(con, viewer.id)
    mine = _open(me, now) if me else None
    people: dict = {}
    out = []
    for row in con.execute(sql, args).fetchall():
        state = _open(row, now)
        if state["dead"] or row["id"] == skip:
            continue
        block = _fight_block(con, me, mine, row, state, now)
        tie = (mine or {}).get("bonds", {}).get(str(row["id"]), {})
        out.append(_card(con, row, state, now, people, ("idle", "blink", "walk", "sleep", "happy", "attack", "angry")) | {
            "bond": bond_level(tie.get("combos", 0)), "rival": bool((mine or {}).get("rivals", {}).get(str(row["id"]))),
            "following": row["user_id"] in close, "fight_block": block, "can_fight": block is None,
            "can_cheer": not _cheered(con, row["id"], viewer.id, now), "shown": shown_of(state, now)})
    out.sort(key=lambda p: (not p["following"], -p["trophies"], p["id"]))
    return out


def _residents_scene(con: sqlite3.Connection, user_id: int, now: float) -> list[dict]:
    """Os moradores do rancho na cena da casa: andam à toa como os outros bichinhos (os hábitos de cada um), sempre
    acordados (estão trabalhando), e o toque diz o ofício. O estado deles está parado na reserva, então não anda o tempo."""
    people: dict = {}
    out = []
    for r in petranch.residents(con, user_id):
        st = _stored(r, now)
        if st.get("trip"):  # longe, na expedição: não está em casa
            continue
        card = _card(con, r, st, now, people, ("idle", "blink", "walk", "sleep", "happy", "attack", "angry"))
        out.append({k: card[k] for k in ("id", "name", "element", "sprite", "habits")} | {"job": petranch.resident_job(con, user_id, r, st)})
    return out


# os que se despediram sem viver (no nível 1: o ovo do gacha solto da reserva; os de antes de 23/11/2026 nem têm o
# `released`): o salão só os conta, numa linha, para não virar uma lista de ovos (o painel Bichinhos, sugestão #10)
_EGG = "json_extract(state, '$.dead') IS NULL AND COALESCE(json_extract(state, '$.xp'), 0) < ?"


def hall_eggs(con: sqlite3.Connection, owner_id: int) -> int:
    """Quantos se despediram no nível 1 (o salão mostra só a conta deles)."""
    return con.execute(f"SELECT COUNT(*) FROM pets WHERE user_id = ? AND retired_at IS NOT NULL AND {_EGG}",
                       (owner_id, xp_for(2))).fetchone()[0]


def _hall(con: sqlite3.Connection, owner_id: int, now: float) -> list[dict]:
    """O salão: os 12 últimos que viveram (os que morreram, os que se despediram e os moradores que saíram), sem os ovos."""
    people: dict = {}
    out = []
    for r in con.execute(f"SELECT * FROM pets WHERE user_id = ? AND retired_at IS NOT NULL AND NOT ({_EGG}) ORDER BY id DESC LIMIT 12",
                         (owner_id, xp_for(2))):
        state = _stored(r, now)
        dead = state["dead"]
        out.append(_card(con, r, state, 0, people) | {
            "retired_at": r["retired_at"], "born_at": r["born_at"], "days": age_days(state, now) if dead else None,
            "legacy": state.get("legacy"), "fused": bool(state.get("fused_into")), "plus": state.get("plus", 0),
            "released": bool(state.get("released")), "level": level_of(state.get("xp", 0)),
            "dead": {"cause": dead["cause"], "label": CAUSES[dead["cause"]]} if dead else None})
    return out


def _element_info(element: str) -> dict:
    e = ELEMENTS[element]
    return {"key": element, "label": e["label"], "text": e["text"],
            "pull": STAT_LABELS.get(e["pull"]), "damp": STAT_LABELS.get(e["damp"]),
            "strong": [ELEMENTS[k]["label"] for k in WHEEL if edge(element, k) > 0],
            "weak": [ELEMENTS[k]["label"] for k in WHEEL if edge(element, k) < 0]}


def _paths_view(state: dict) -> list[dict]:
    chosen = state.get("paths") or {}
    active = set(pettalents.active_paths(state))
    paths = []
    for slot, (n, group) in enumerate(petpower.PATHS.items(), 1):
        key = chosen.get(str(n))
        if key in petpower.PATH_OF:
            spec = petpower.PATH_OF[key][1]
            paths.append({"slot": slot, "key": key, "label": spec["label"], "build": spec["build"], "text": spec["text"],
                          "active": key in active, "title": group["label"],
                          "lost": [{"key": k, "label": o["label"]} for k, o in group["options"].items() if k != key]})
    return paths


def _talents_view(state: dict, nature: str) -> dict:
    """Os caminhos na árvore e os seis conjuntos já existentes de escolhas únicas."""
    due = _pending_paths(state)
    tree = pettalents.view(state, level_of(state["xp"]), nature)
    paths = _paths_view(state)
    saved = {p["slot"]: p for p in paths}
    milestones = []
    for slot, group in enumerate(petpower.PATHS.values(), 1):
        pick = saved.get(slot)
        unlocked = slot <= tree["completed"]
        status = ("ativa" if pick else "disponivel") if unlocked else ("guardada" if pick else "bloqueada")
        milestones.append({"slot": slot, "title": group["label"], "key": pick["key"] if pick else None,
                           "label": pick["label"] if pick else None, "status": status})
    return {"tree": tree, "ability": _ability_view(state),
            "builds": [{"key": b["key"], "label": b["label"], "n": b["spent"]} for b in tree["branches"]],
            "learned": [t for b in tree["branches"] for t in b["talents"] if t["rank"]],
            "paths": paths, "path_milestones": milestones,
            "path_offer": ({"slot": pettalents.PATH_SLOTS.index(due[0]) + 1, "title": petpower.PATHS[due[0]]["label"], "more": len(due) - 1,
                            "options": [{"key": k, **{f: o[f] for f in ("label", "text")}} for k, o in petpower.PATHS[due[0]]["options"].items()]}
                           if due else None)}


def _ability_view(state: dict) -> dict | None:
    """A habilidade da build (a árvore v2, `petskills`): o cardápio do galho dele, a escolhida e o que falta para destravar.
    Sem a v2 ligada, ou sem galho de luta (o suporte), None."""
    build = pettalents.lean(state)
    if not petskills.ON or build not in petskills.MENU:
        return None
    have = pettalents.branch_spent(state, build)
    active = petskills.chosen(state, build)
    pick = state.get("ability") if state.get("ability") in petskills.MENU[build] else None
    options = []
    for key in petskills.MENU[build]:
        spec = petskills.SKILLS[key]
        options.append({"key": key, "label": spec["label"], "text": spec["text"], "cooldown": spec["cd"], "garra": spec["cost"],
                        "chosen": key == (pick or petskills.MENU[build][0])})
    return {"build": build, "label": petpower.BUILDS[build], "need": petskills.NEED, "have": have, "unlocked": active is not None,
            "active": active, "picked": pick, "options": options,
            "reason": None if active else f"Destrava com {petskills.NEED} pontos no galho {petpower.BUILDS[build].lower()} ({have} de {petskills.NEED})."}


ROAD = 6  # quantos marcos o caminho mostra


def _road(state: dict) -> list[dict]:
    """O caminho dele: os próximos níveis que trazem alguma coisa (a fase nova, o talento, a escolha única e o lugar que
    abre), para ele ter sempre um objetivo à vista."""
    lvl, out = level_of(state["xp"]), []
    stage_at = {level_of(xp): label for _, label, xp in STAGES[1:]}
    for n in range(lvl + 1, lvl + 200):
        items = []
        if n in stage_at:
            items.append({"kind": "fase", "label": f"Vira {stage_at[n].lower()}", "text": "A fase nova traz uma forma."})
        if n in pettalents.MILESTONES:
            items.append({"kind": "talento", "label": "Um ponto de talento", "text": "Gaste na árvore ou guarde para depois."})
        for key, place in PLACES.items():
            if place.get("min") == n:
                items.append({"kind": "lugar", "label": f"Abre {_to(key)}", "text": place.get("teaser", place["text"])})
        if items:
            out.append({"level": n, "items": items})
        if len(out) >= ROAD:
            break
    return out


def _avesso_view(con: sqlite3.Connection, row: sqlite3.Row, state: dict) -> dict | None:
    """O Elixir do avesso na ficha: o par de agora, o invertido, quantos a conta guarda e se dá para usar. Sem segundo
    elemento (ou sem natureza), nada a inverter."""
    nature, second = row["element"], state.get("element2")
    if nature not in WHEEL or not second or second == nature:
        return None
    first, then = lead(row, state)
    return {"on": bool(state.get("swap")), "lead": ELEMENTS[first]["label"], "second": ELEMENTS[then]["label"],
            "nature": ELEMENTS[nature]["label"], "have": petgear.mats(con, row["user_id"]).get(petshop.ELIXIR, 0),
            "level": petshop.ELIXIR_LEVEL, "price": petshop.ELIXIR_PRICE}


def _avesso(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float, out: dict) -> None:
    """Bebe o Elixir do avesso (a sugestão #20): o par se inverte, ou volta ao normal. Gasta um da conta. A natureza fica no
    par dos dois jeitos, e a afinidade continua escolhendo o outro elemento com a folga de sempre (`AFF_SWAP`)."""
    nature, second = row["element"], state.get("element2")
    if nature not in WHEEL or not second or second == nature:
        raise ValueError(f"{row['name']} ainda não tem um segundo elemento para trocar de lugar. Ele vem da afinidade.")
    if not petgear.take(con, row["user_id"], petshop.ELIXIR, 1, "avesso"):
        raise ValueError(f"Você não tem Elixir do avesso. O boticário vende um por semana, a partir do nível {petshop.ELIXIR_LEVEL}.")
    state["swap"] = not state.get("swap")
    first, then = lead(row, state)
    text = (f"{row['name']} bebeu o Elixir do avesso: agora {_the(first)} lidera e {_the(then)} fica em segundo."
            if state["swap"] else f"{row['name']} bebeu o Elixir do avesso e voltou ao normal: {_the(first)} lidera de novo.")
    _event(con, row, "element", text, now)
    out.update(pose="happy", fx={"kind": "comer", "arg": "elixir"}, text=text)  # ele toma o frasco na cena (`PET_FOODS.elixir`)


def _spice_view(row: sqlite3.Row, state: dict) -> dict | None:
    """O tempero do arcano na ficha: o efeito do segundo elemento que entra no poder, e se ele já vale (quem pende para o
    arcano). Sem segundo elemento, nada."""
    first, second = lead(row, state)
    if not second or second == first or first == "neutro":
        return None
    return {"element": ELEMENTS[second]["label"], "power": petpower.power(second)["label"], "share": round(petpower.SPICE * 100),
            "arena": round(petarena.SPICE_EL.get(second, petarena.SPICE) * 100), "on": pettalents.lean(state) == "arcano"}


def stat_origin(con: sqlite3.Connection, row: sqlite3.Row, state: dict) -> dict[str, dict[str, int]]:
    """De onde veio cada força treinada: o que ele trouxe ao nascer (a espécie, a raridade e a herança), o que os níveis
    deram e o resto, que foi investido (o treino, o campo, as pipelines, os itens, a forma rara). Quem nasceu antes de
    guardar o começo (`born_stats`) tem o começo refeito: das cartas escolhidas, da semente do ovo ou, sem nenhuma das
    duas, da média de uma espécie. A herança desses fica no investido."""
    rarity = state.get("rarity", "comum")
    born = state.get("born_stats")
    if born is None:
        boost = MON_RARITIES.get(rarity, MON_RARITIES["comum"])["boost"]
        if state.get("parents"):  # a fusão: o sorteio do começo pela média, mais a parte das forças dos dois pais
            mid = petlegacy.FUSE_BASE + (22 - petlegacy.FUSE_BASE) / 2
            rows = con.execute(f"SELECT state FROM pets WHERE id IN ({','.join('?' * len(state['parents']))})", state["parents"]).fetchall()
            parents = [json.loads(r["state"])["stats"] for r in rows]
            base = {s: mid + petlegacy.FUSE_STATS * sum(p.get(s, 0) for p in parents) / boost for s in STATS}
        elif state.get("cards"):
            base = species(con, [c["id"] for c in state["cards"]])["stats"]
        elif not row["run_id"]:
            rng = random.Random(row["seed"])
            base = {s: 6 + rng.randrange(17) for s in STATS}
        else:
            base = dict.fromkeys(STATS, 12)
        born = {s: round(v * boost) for s, v in base.items()}
    levels = state.get("level_got", level_gain(rarity, state.get("level") or 1))
    out = {}
    for s in STATS:
        value = state["stats"][s]
        b = max(0, min(value, born.get(s, 0)))
        lv = max(0, min(value - b, levels))
        out[s] = {"born": b, "level": lv, "invested": value - b - lv}
    return out


def _talent(value: float) -> str:
    return "alto" if value >= 1.25 else "baixo" if value < .9 else "médio"


def view(con: sqlite3.Connection, owner_id: int, viewer: auth.User, now: float | None = None) -> dict:
    """A tela do bichinho de `owner_id`, para quem olha. O dono vê tudo e a leitura dele absorve as pipelines novas (e
    enterra quem morreu); outra pessoa vê o bichinho, as forças e a rede, sem o diário, e a leitura dela não grava nada."""
    from . import petrupture, petrupture_live
    now, mine = _ts(now), viewer.id == owner_id
    if mine:
        with con:
            petrupture_live.advance(con, now)
        petrupture.drive(con, now, owner_id)
        petreunion.drive(con, now, owner_id)  # o escalado da Reunião vai na hora em que ela começa
    row = active(con, owner_id)
    state = _open(row, now) if row else None
    if row is not None and state["dead"]:
        if mine:
            with con:
                _bury(con, row, state)
        row = None
    hall = _hall(con, owner_id, now)
    gone = con.execute("SELECT COUNT(*) FROM pets WHERE user_id = ? AND retired_at IS NOT NULL", (owner_id,)).fetchone()[0]
    gacha = {"reserve": reserve(con, owner_id), "pulls": pull_runs(con, owner_id), "reserve_max": RESERVE, "pull_max": PULL_MAX,
             "hall_total": gone, "hall_eggs": hall_eggs(con, owner_id),  # o salão inteiro e os ovos que ele só conta
             "eggs": eggs(con, owner_id, now),  # os ovos guardados, para a chocadeira do rancho
             "legacy": petlegacy.view(con, owner_id), "dex": petdex.view(con, viewer)} if mine else {}
    if row is None:
        seed = _ranch_seed(con, owner_id)
        return {"pet": None, "mine": mine, "hall": hall, "discs": discs(con, owner_id) if mine else [], "album": album(con, owner_id) if mine else None,
                "egg": _egg(seed, "neutro") | {"suggest": suggest(seed)}, "name_max": NAME_MAX} | gacha
    if mine:
        with con, auth.idle():  # a conta do tempo (a defesa, a volta da viagem, o que ele fez sozinho) não é ação de ninguém
            if _plaza_changed(con, row):
                return view(con, owner_id, viewer, now)
            raw = json.loads(row["state"])
            fresh = raw.get("v") != 2 or "body" not in raw or (raw.get("talent_tree") or {}).get("version") != pettalents.version()
            gift = _starter(con, row, now)
            moved = absorb(con, row, state, now)
            moved |= _stash_nectar(con, row, state)  # o néctar de antes vai para a conta
            moved |= petranch.work(con, row, state, now)  # os moradores do rancho trabalham
            moved |= _trips_back(con, row, state, now)  # a volta do morador que estava na expedição, se já deu a hora
            moved |= petrupture.settle(con, row, state, now)
            moved |= petdex.settle(con, row, state, now)  # os marcos do Monstrodex
            moved |= petgoals.check(con, row, state, now)  # os marcos da vida dele
            moved |= _look_refund(con, row, state, now)  # a tinta e o chapéu que saíram do ateliê voltam em moedas
            if state.get("origin_v") != ORIGIN_V:  # a cor da arte das cartas de origem: calculada uma vez por regra
                state["origin"] = state.get("origin") or _origin(con, row, state)
                state["origin_v"] = ORIGIN_V
                moved = True
            home = petranch.placed(con, owner_id)
            if state.get("home") != home:  # o que está posto no rancho, para a conta do tempo
                state["home"], moved = home, True
            if not state.get("decor_gift") and not petranch.owned(con, owner_id):  # a primeira cápsula da máquina é de presente
                state["decor_gift"], moved = True, True
                state["capsules"] = state.get("capsules", 0) + 1
            moved |= _trip_back(con, row, state, now)  # a volta da expedição, se já deu a hora
            moved |= _paths_due(con, row, state, now)  # as escolhas únicas que ele já alcançou
            moved |= _awaken(con, row, state, now)  # a forma rara, se o elemento de agora completa a combinação
            if "deeds" not in state:  # o recorde da defesa de antes vira a façanha dele (a medalha)
                state["deeds"] = {"defense": max((r["best"] for r in petdefense.records(con, owner_id).values()), default=0)}
                moved = True
            before = stage_of(state["xp"])[0]
            moved |= petcall.home(con, row, state, now)  # o bichinho volta quando acaba o chamado
            moved |= visit_home(con, row, state, now)  # e o da visita à fronteira
            moved |= market_home(con, row, state, now)  # e o esquecido na feira
            moved |= pethora.guide(con, row, state, now)  # a rota da Hora dos Chefes: o próximo chefão de pé, ou a volta
            moved |= autonomy(con, row, state, now)  # o que a personalidade fez sozinha desde a última vez
            defense, fought = petdefense.advance(con, row, state, now)  # a defesa do lugar anda até agora
            helped = petdefense.collect(con, row, state, now)  # a ajuda na defesa dos outros vira moedas
            helped |= petdefense.collect_boss(con, row, state, now)  # o prêmio do chefão de evento
            helped |= petleague.settle(con, row, state, now)  # o prêmio da liga dos dias que passaram
            helped |= petnoite.settle(con, row, state, now)  # o baú da Noite da Arena que acabou
            helped |= pethora.settle(con, row, state, now)  # e o da Hora dos Chefes
            moved |= _grow(con, row, state, before, now)  # o nível que a defesa, a ajuda ou o treino sozinho no campo trouxeram
            if moved or fought or helped or _element(row, state) != row["element"] or fresh or gift:
                with petmetrics.source("defesa" if fought else petmetrics.src()):  # o fluxo anota na gravação: o que a defesa rendeu é dela
                    _save(con, row, state, now)
                row = con.execute("SELECT * FROM pets WHERE id = ?", (row["id"],)).fetchone()
    else:
        defense = None
        _element(row, state)  # o segundo elemento, para a cor (sem gravar)
    stage = stage_of(state["xp"])
    following = [s for s in STAGES if s[2] > state["xp"]]
    feel = mood(con, row, state, now)
    stay_at = (state.get("stay") or {}).get("at")
    event = petdefense.boss_view(con, now, owner_id if mine else None,  # o chefão de evento de agora, onde estiver
                                 (state["place"], stay_at) if mine and stay_at and not state.get("trip") else None,
                                 place=state["place"] if mine and not state.get("trip") else None)
    first = lead(row, state)[0]  # quem lidera o par: com o Elixir do avesso, a afinidade
    element = ELEMENTS[first]
    apt = aptitude(row["seed"], state.get("rarity", "comum"))
    place = state["place"] if state["place"] in PLACES else "rancho"
    people: dict = {}
    aff = sorted(((k, v) for k, v in state["aff"].items() if k in WHEEL and v >= 1), key=lambda kv: -kv[1])[:3]
    item = petgear.worn(con, row["id"])
    combat_stats = pettalents.stats(state)
    extra = petgear.bonus(item, combat_stats) if item else {}
    origin = stat_origin(con, row, state)
    neighbors = _others(con, viewer, now, place, row["id"])
    pet = _card(con, row, state, now, people, petart.POSES) | {
        "game": row["game"], "run_id": row["run_id"], "born_at": row["born_at"], "days": age_days(state, now),
        "old": now - state["born"] > WARN_AGE * state["span"],
        "form": state["form"], "form_label": FORMS.get(state["form"]), "style": state["style"], "style_label": STYLES.get(state["style"]),
        "form2": state["form2"], "form2_label": FORMS.get(state["form2"]),
        "needs": {"food": round(state["food"]), "joy": round(state["joy"]), "energy": round(state["energy"]),
                  "health": round(state["health"])},
        "health_band": {"label": health_band(state)[3], "text": health_band(state)[4], "life": BOOST_LIFE},
        "bond": round(bond(state)), "raising": raising(state) if mine else None,
        "xp": state["xp"], "wins": state["wins"], "losses": state["losses"],
        "next": {"label": following[0][1], "xp": following[0][2], "level": level_of(following[0][2])} if following else None,
        "level": {"n": level_of(state["xp"]), "from": xp_for(level_of(state["xp"])), "to": xp_for(level_of(state["xp"]) + 1),
                  "gain": level_step(state.get("rarity", "comum"), level_of(state["xp"])),
                  "by_stage": [{"stage": key, "label": label, "from": at, "gain": level_step(state.get("rarity", "comum"), at)}
                               for (key, label, _), at in zip(STAGES, GAIN_LEVELS)], "xp": XP},
        "stats": [{"key": s, "label": STAT_LABELS[s], "value": state["stats"][s], "bonus": extra.get(s, 0),
                   "tree_bonus": combat_stats[s] - state["stats"][s], "pull": element["pull"] == s,
                   "damp": element["damp"] == s, "talent": _talent(apt[s]), "skill": round(state["skill"][s], 2), "origin": origin[s],
                   "game": GAMES[s]["label"]} for s in STATS],
        "rarity_info": {k: MON_RARITIES[state.get("rarity", "comum")][k] for k in ("talent", "level", "days")},
        "element_info": _element_info(first),
        "avesso": _avesso_view(con, row, state) if mine else None,
        "molde": remold_view(con, row, state, now) if mine else None,
        "affinity": [{"key": k, "label": ELEMENTS[k]["label"], "value": round(v)} for k, v in aff],
        "sleep_until": _iso(state["sleep_until"]) if asleep(state, now) else None,
        "mood": {"express": feel["express"], "pose": feel["pose"], "text": feel["text"], "watching": feel["watching"]},
        "brain": _monitor(feel["activity"]),
        "mind": {k: v for k, v in mind(row, state, now).items() if k in ("label", "text", "top")},
        "temper": [{"key": t, "label": petbrain.TRAIT_LABELS[t], "value": v} for t, v in petidentity.temper(state, row["seed"]).items()],
        "identity": petidentity.view(state, row["seed"], stage_of(state["xp"])[0], bool(row["retired_at"])),
        "birth": petbirth.view(state, PLACES, WEATHERS) | ({"today": petbirth.today(state, row["seed"], aptitude(row["seed"], state.get("rarity", "comum")))}
                                                          if state.get("birth") else {}),
        "moments": petmoments.view(state, row["name"], now) | {"oath": petmoments.oath_view(state, stage_of(state["xp"])[0])},
        "signature": petsignature.view(state, row["seed"], row["name"], PLACES),
        "mind_day": petmind.view(state) | {"teach": petmind.teach_view(state, now)},
        "vinculo": petbond.view(state, now, {k: v["label"] for k, v in ITEMS.items()}, {k: v["label"] for k, v in PETTING.items()}),
        "persona": persona_view(row["seed"], state), "will": will(state),
        "event": event,
        "trip": ({"to": state["trip"]["to"], "label": TRIPS[state["trip"]["to"]]["label"], "start": _iso(state["trip"]["start"]),
                  "end": _iso(state["trip"]["end"]), "why": state["trip"].get("why")} if state.get("trip") else None),
        "rare_form": ({"key": state["rare_form"], **{f: RARE_FORMS[state["rare_form"]][f] for f in ("label", "text")}}
                      if state.get("rare_form") in RARE_FORMS else None),
        "talents": _talents_view(state, row["element"]) | ({"respec": respec_view(con, row["user_id"], now)} if mine else {}),
        "build": petarena.build(row, state, petgear.worn(con, row["id"]), now, TRAIN_PLACE) if mine else None,
        "power": {**{k: v for k, v in petpower.power(first).items() if k != "fx"}, "partners": petpower.partners(first),
                  "spice": _spice_view(row, state),
                  "done": {k: n for k, n in sorted(state.get("combos", {}).items(), key=lambda kv: -kv[1])}},
        "learned": petbrain.explain(state["learned"]),
        "scene": {"place": place, "label": PLACES[place]["label"], "short": PLACES[place].get("short", PLACES[place]["label"]),
                  "element": PLACES[place].get("element"),
                  "weather": {"key": weather(place, now), "label": WEATHERS[weather(place, now)], "like": weather_like(first, weather(place, now)),
                              "until": _iso((int(now // WEATHER_STEP) + 1) * WEATHER_STEP)},
                  "boss": event if event and event["place"] == place else None,
                  "decor": [{"slot": r["slot"], "key": r["key"], "use": petranch.ITEMS[r["key"]]["use"]} for r in con.execute(
                      "SELECT key, slot FROM pet_decor WHERE user_id = ? AND slot IS NOT NULL ORDER BY slot", (row["user_id"],))
                      if r["key"] in petranch.ITEMS] if place == "rancho" else [],
                  "stalls": petshop.levels(con, row["user_id"]) if place == SHOP else None,  # a feira desenha cada barraca pelo nível dela
                  "others": neighbors if place in petdefense.SURVIVAL else neighbors[:NEIGHBORS],
                  "residents": _residents_scene(con, row["user_id"], now) if place == "rancho" else [],
                  "defense": {"level": defense["level"], "best": defense["best"]} if defense else None},
    }
    out = {"pet": pet, "mine": mine, "hall": hall, "name_max": NAME_MAX, "powers": petpower.table()} | gacha
    if mine:
        out["chests"] = petchest.pending(con, owner_id)  # os baús do lugar, depois de a defesa e os chefões andarem até agora
    if mine:
        last = state["last"]
        seed, el = row["seed"], row["element"]
        pet["coins"] = state["coins"]
        pet["road"] = _road(state)
        pet["market"] = {"place": SHOP, "label": PLACES[SHOP]["label"], "here": place == SHOP and not state.get("trip"),
                         "stalls": [{"key": k, "label": st["label"]} for k, st in STALLS.items()]}
        pet["ranch"] = petranch.view(con, owner_id, state, row["element"])
        pet["residents"] = petranch.residents_view(con, owner_id, state)
        pet["looks"] = petlook.catalog(con, owner_id, state)
        pet["trips"] = [{"key": k, "label": t["label"], "text": t["text"], "hours": t["hours"], "rooms": round(t["hours"] * HOUR / TRIP_ROOM),
                         "gives": trip_gives(k),
                         "guard": {"label": TRIP_GUARD[k]["label"], "element": TRIP_GUARD[k]["element"], "max": GUARD_MAX,
                                   "tail": TRIP_GUARD[k]["tail"], "hold": round(TRIP_GUARD[k]["hold"]), "k": GUARD_K,
                                   # a força mínima que passa a tempo, na duração de base (a de cada morador vem em travelers[].need)
                                   "need": math.ceil(guard_need(k, guard_most(k, t["hours"])))} if k in TRIP_GUARD else None} for k, t in TRIPS.items()]
        pet["expeditions"] = expeditions(con, owner_id, now)  # os moradores viajando agora, um por destino (as salas que já passaram)
        pet["travelers"] = _travelers_view(con, owner_id, now)  # quem do rancho pode ir (quem está viajando fica de fora)
        # os laços só para o dono: têm o nome de bichinhos de outras contas, que podem ser privadas
        pet["bonds"] = {"partners": sorted(({"pet": int(k), "name": v["name"], "combos": v["combos"], "level": bond_level(v["combos"]),
                                             "label": bond_label(bond_level(v["combos"]))} for k, v in (state.get("bonds") or {}).items()),
                                           key=lambda b: (-b["combos"], b["name"]))[:8],
                        "rivals": sorted(({"pet": int(k), **v} for k, v in (state.get("rivals") or {}).items()), key=lambda r: (-r["lost"], r["name"]))[:6],
                        "levels": [{"combos": n, "label": label} for n, label in BONDS]}
        called = _called_view(state, now)
        if called:
            pet["called"] = called  # a faixa "Chamado por @fulano": volta quando o chefão acabar, e dá para tirar de lá
        pet["gear"] = [petgear.describe(i, row["element"]) for i in item]
        pet["loadout"] = {"power": round(petgear.power(item, row["element"]), 2), "rating": petgear.rating(petgear.power(item, row["element"])),
                          "bonus": [{"stat": k, "label": STAT_LABELS[k].lower(), "value": v} for k, v in extra.items()],
                          "slots": [{"kind": k, "label": g["label"], "part": g["part"]} for k, g in petgear.KINDS.items()]
                          + [{"kind": petgear.RELIC, "label": "Relíquia", "part": "Relíquia"}],  # o sétimo lugar: a relíquia dos chefões
                          "sets": petgear.sets_view(item)}
        pet["chest"] = petgear.stored(con, owner_id)
        pet["chest_cap"] = petgear.chest(con, owner_id)  # os lugares do baú da conta: o botão de abrir mostra o desenho dele
        names = {i["id"]: i for i in petgear.items(con, owner_id)}
        now_worn = sorted(i["id"] for i in item)
        pet["loadouts"] = [{"name": x["name"], "items": [petgear.name(names[i]) for i in x["items"] if i in names],
                            "gone": sum(i not in names for i in x["items"]), "on": sorted(i for i in x["items"] if i in names) == now_worn}
                           for x in state.get("loadouts") or []]
        pet["loadouts_max"] = LOADOUTS
        pet["goals"] = petgoals.view(row, state, now, petgoals.can_travel(con, owner_id))  # os objetivos de hoje, da semana e da vida
        memory = state.get("memory") or {}
        memory_options = [{"key": k, "label": petpower.TALENTS[k]["label"], "text": petpower.TALENTS[k]["text"]}
                          for k in memory.get("options") or [] if pettalents.remembered(k) == k
                          and petpower.TALENTS[k].get("element", row["element"]) == row["element"]]
        pet["memory"] = {"from": memory["from"], "options": memory_options} if memory_options else None
        pet["farewell"] = farewell_view(con, owner_id, state)  # a prévia da despedida: o que ele deixa se for agora
        pet["resources"] = resources(con, owner_id, state)
        stash = petgear.mats(con, owner_id).get("nectar", 0) if mine else 0
        left = nectar_left(state)
        pet["items"] = [{"key": k, "label": i["label"], "price": i["price"], "n": stash if k == "nectar" else state["items"].get(k, 0),
                         "text": i["text"] + (f" {row['name']} ainda ganha {left} dia{'s' if left != 1 else ''}." if left else
                                              f" {row['name']} já ganhou os dias dele: agora só devolve a saúde.") if k == "nectar" else i["text"],
                         "free": k == "racao", "rarity": i.get("rarity", "comum"), "rarity_label": RARITY[i.get("rarity", "comum")],
                         "taste": taste_label(taste(seed, el, k)) if k != "racao" and k not in MEDS else None}
                        for k, i in ITEMS.items()]
        pet["cares"] = {
            "carinho": [{"key": k, "label": c["label"], "text": c["text"]} for k, c in PETTING.items()],
            "bronca": [{"key": k, "label": c["label"], "text": c["text"]} for k, c in SCOLDS.items()],
            "brincar": [{"key": k, "label": c["label"], "text": c["text"], "stat": STAT_LABELS[c["stat"]]} for k, c in PLAYS.items()]}
        seen = tuple(feed.visible(con, viewer) - {viewer.id})
        counts = Counter(r["place"] for r in con.execute(
            f"SELECT place FROM pets WHERE {LIVE} AND user_id IN ({','.join('?' * len(seen))})", seen)) if seen else Counter()
        records = petdefense.records(con, owner_id, now)
        live = petdefense.on_map(con, now)  # a miniatura do chefão no lugar onde ele está (o de evento e os chamados)
        reunion = petreunion.view(con, viewer.id if viewer else None, now)  # a Reunião dos Filhos: o selo com a contagem e, durante, as vidas
        pet["reunion"] = reunion
        rupture = petrupture.view(con, viewer.id, now)
        pet["rupture"] = rupture
        if final := (rupture["active"] or {}).get("boss"):
            boss = dict(final, rupture=True, hp_frac=final["hp"] / final["hp_max"],
                        phase=min(3, 1 + int(3 * (1 - final["hp"] / final["hp_max"]))),
                        starts_at=petdefense._iso(datetime.fromisoformat(final["starts_at"]).timestamp()),
                        ends_at=rupture["active"]["ends_at"], element=petdefense.BOSSES[final["place"]].get("element"))
            live[final["place"]] = boss
            if final["place"] == place:
                pet["scene"]["boss"] = boss
        champs: dict = {}  # onde está o troféu da Arena: o bichinho de cada campeão de ontem, no lugar dele (25/11/2026, o dono)
        if holders := arena_holders(con, now):
            for r in con.execute(f"SELECT name, place FROM pets WHERE {LIVE} AND user_id IN ({','.join('?' * len(holders))}) ORDER BY id",
                                 tuple(holders)):
                champs.setdefault(r["place"], []).append(r["name"])
        from . import petsessions
        horn_at = set(petsessions.places(petsessions.HORN))  # onde a Trombeta do Desafiante toca (o cartão do lugar no mapa mostra o botão)
        # e por que ela não toca agora onde ele está (o botão fica desativado, com o motivo); só para quem tem trombeta
        pet["horn_why"] = (petsessions.horn_why(con, place, now)
                           if place in horn_at and petgear.mats(con, owner_id).get(petnoite.HORN_KEY, 0) else None)
        pet["places"] = [{"key": k, "label": p["label"], "short": p.get("short", p["label"]), "text": p["text"], "here": k == place,
                          "min": p.get("min"), "locked": locked_for(state, k) and not (visit := petdefense.event_open(con, k, now)),
                          "visit": locked_for(state, k) and visit, "region": bool(p.get("region")), "found": k in state.get("found", []),
                          "monsters": [m["label"] for m in petdefense.MONSTERS.values() if m.get("region") == k],
                          "boss": petdefense.BOSSES[k]["label"] if p.get("region") and k in petdefense.BOSSES else None,
                          "live_boss": live.get(k), "reunion": reunion if reunion and reunion["place"] == k else None,
                          "pets": counts[k] if k != "rancho" else 0, "trophy": champs.get(k, []), "element": ELEMENTS[p["element"]]["label"] if p.get("element") else None,
                          "milestones": records[k]["milestones"] if k in records else petdefense.milestones(k),
                          "best": records.get(k, {}).get("best", 0), "defense": k in petdefense.OF, "horn": k in horn_at, "map_type": petdefense.map_type(k) if k in petdefense.OF else None,
                          "weather": {"key": (w := weather(k, now)), "label": WEATHERS[w], "like": weather_like(row["element"], w)},
                          "pulls": petgear.KINDS[f]["label"] if k in petgear.SETS and (f := petgear.favored(p.get("element"))) else None,
                          "set_build": petgear.SETS[k]["build"] if k in petgear.SETS else None,
                          "set_bonus": [{"need": need, "text": petgear.mod_text(b)} for need, b in petgear.SETS[k]["bonus"].items()] if k in petgear.SETS else []}
                         for k, p in PLACES.items()]
        stay = state["stay"]
        spot = PLACES[place]
        pet["stay"] = ({"finds": stay["finds"], "item": ITEMS[spot["item"]]["label"], "max": STAY_FINDS,
                        "element": ELEMENTS[spot["element"]]["label"]} if spot.get("element") else
                       {"drills": stay.get("drills", 0), "max": DRILLS, "stat": STAT_LABELS[drill_stat(state)], "every": DRILL_EVERY / HOUR}
                       if place == TRAIN_PLACE else None)
        pet["train"] = {"place": TRAIN_PLACE, "label": PLACES[TRAIN_PLACE]["label"], "here": place == TRAIN_PLACE, "bonus": TOGETHER_K,
                        "max": TOGETHER_MAX, "stations": {s: STATIONS[s] for s in STATS}}
        pet["last"] = ({"stat": last["stat"], "label": STAT_LABELS[last["stat"]], "did": last["did"]}
                       if last and not last["judged"] and now - last["at"] <= JUDGE else None)
        pet["battles_left"] = max(0, BATTLES_DAY - con.execute("SELECT COUNT(*) FROM pet_battles WHERE a_user = ? AND at >= ?"
                                                               " AND json_extract(log, '$.revenge') IS NOT 1 AND json_extract(log, '$.round') IS NOT 1",
                                                               (owner_id, _day(now))).fetchone()[0])
        posted = next((r for r in petranch.residents(con, owner_id) if json.loads(r["state"]).get("arena_post")), None)
        # quem luta pela conta: o que lutou por último entre o ativo na Arena e o morador posto. Na Noite da Arena, o morador
        # posto sem escala para, e o ativo escalado luta: a página seguia o morador e ficava sem a luta (09/12/2026, o dono:
        # "arena acontecendo e eu não consigo ver a batalha")
        cands = ([(None, state)] if place == ARENA else []) + ([(posted, json.loads(posted["state"]))] if posted else [])
        shown, fighter_state = max(cands, key=lambda c: ((c[1].get("arena") or {}).get("at", 0.0), c[0] is not None), default=(None, state))
        last_round = fighter_state.get("arena") or {}
        here = place == ARENA or posted is not None
        pet["arena_round"] = ({"battle": last_round["battle"], "champ": last_round["champ"], "at": _iso(last_round["at"]),
                               "next": _iso(last_round["at"] + ROUND_EVERY), "every": ROUND_EVERY // 60}
                              if here and last_round.get("battle") else {"every": ROUND_EVERY // 60} if here else None)
        intended = next((r for r in petranch.residents(con, owner_id)
                         if json.loads(r["state"]).get("arena_intended") and not json.loads(r["state"]).get("arena_post")), None)
        pet["arena_board"] = arena_board(con, owner_id, now) | {
            # o lutador escalado saiu da Arena sem o dono mandar voltar (a sugestão #78 da caixa, 21/12/2026):
            # o painel avisa em vez de os ciclos pararem em silêncio
            "alert": (f"{intended['name']} era o lutador da Arena e não está mais lá: os ciclos da conta pararam. "
                      f"Mande ele de volta para a Arena para voltar a farmar."
                      if intended is not None and place != ARENA else None),
            "fighter": ({"id": shown["id"], "name": shown["name"], "resident": True} if shown is not None
                        else {"id": row["id"], "name": row["name"], "resident": False} if place == ARENA else None),
            "residents": [{"id": r["id"], "name": r["name"], "gear": len(petgear.worn(con, r["id"])), "away": bool(json.loads(r["state"]).get("trip"))}
                          for r in petranch.residents(con, owner_id)],
            "sheets": _arena_sheets(con, row, state, owner_id, now)}
        out["album"] = album(con, owner_id)  # depois de gravar: a forma que acabou de despertar já aparece
        out["diary"] = []
        for e in con.execute("SELECT * FROM pet_events WHERE pet_id = ? AND text IS NOT NULL ORDER BY id DESC LIMIT ?", (row["id"], DIARY)):
            entry = {"at": e["at"], "kind": e["kind"], "text": e["text"], "link": e["link"], "api": e["via"] == "api"}
            if e["data"]:
                entry["data"] = json.loads(e["data"])
            if e["kind"] == "boss" and (e["ref"] or "").startswith("reuniao-relato:"):
                entry["contributions"] = petreunion.contributions(con, int(e["ref"].split(":")[1]), owner_id)
            out["diary"].append(entry)
    elif viewer.id:
        me = active(con, viewer.id)
        block = _fight_block(con, me, _open(me, now) if me else None, row, state, now)
        pet["can_cheer"], pet["can_fight"], pet["fight_block"] = not _cheered(con, row["id"], viewer.id, now), block is None, block
    return out


# --- cuidar ---------------------------------------------------------------------------------------

def _pending(state: dict, now: float) -> dict | None:
    last = state["last"]
    return last if last and not last["judged"] and now - last["at"] <= JUDGE else None


def _mold(state: dict, deltas: dict[str, float], scale: float) -> None:
    state["learned"] = petbrain.mold(state["learned"], deltas, scale)


def _eat(row: sqlite3.Row, state: dict, item: str, now: float, out: dict) -> None:
    name, spec = row["name"], ITEMS.get(item)
    if spec is None:
        raise ValueError("Essa comida não existe.")
    article = "o" if item in ("biscoito", "mel", "mel_trovao", "bolo", "nectar", "guarana", "acai", "remedio", "remedio_forte", "tonico") else "a"
    if item in MEDS:
        if state["health"] >= 95:
            raise ValueError(f"{name} está com a saúde em dia: guarde {article} {spec['label'].lower()}.")
    elif spec.get("energy"):  # o que dá pique: quem barra é a energia cheia, não a barriga
        if state["energy"] >= 95:
            raise ValueError(f"{name} está cheio de energia: guarde {article} {spec['label'].lower()} para depois.")
    elif state["food"] > 92:
        raise ValueError(f"{name} está de barriga cheia. Espere a fome voltar.")
    if item != "racao":
        if state["items"].get(item, 0) < 1:
            raise ValueError(f"Acabou. {spec['label']} vem das pipelines, dos lugares ou da feira.")
        state["items"][item] -= 1
    likes = taste(row["seed"], row["element"], item)
    used = petbrain.habituate(state["habit"], "comida", now)
    state["food"] = _clamp(state["food"] + spec["food"])
    out["pose"] = "eat"
    out["fx"] = {"kind": "comer", "arg": item, "taste": None if item == "racao" or item in MEDS else taste_label(likes)}
    if item == "racao":
        out["text"] = f"{name} comeu a ração."
        _stim(state, "comida", .6 * used, now)
        return
    if item in MEDS:
        heal = spec.get("heal", REMEDY)
        state["health"] = _clamp(state["health"] + heal)
        state["joy"] = _clamp(state["joy"] + spec["joy"])
        sweet = spec["joy"] > 0
        out.update(pose="happy" if sweet else "sad",
                   text=f"{name} tomou {article} {spec['label'].lower()}{'' if sweet else ' de cara feia'}: +{heal} de saúde"
                        + (f" e +{spec['joy']} de alegria." if sweet else "."))
        return
    state["joy"] = _clamp(state["joy"] + spec["joy"] * (1 + likes if likes >= 0 else likes))
    state["spoil"] = _clamp(state["spoil"] + (SPOIL_ADORE if likes >= .5 else 2 if likes >= 0 else 0))  # o que ele adora mima mais
    petidentity.eat(state, row["seed"], spec.get("element"), likes, bool(spec.get("rarity")))  # a comida molda (`petidentity.DIET`)
    _stim(state, "comida", max(.2, .6 + .5 * likes) * used, now)
    if likes >= 0:  # o que ele gosta de comer o deixa mais brincalhão e curioso com a comida
        _mold(state, {"comida>brincalhao": .03, "comida>curioso": .02}, likes)
    else:  # o que ele não gosta azeda a hora de comer
        _mold(state, {"comida>frustrado": .04, "comida>brincalhao": -.03}, -likes)
        out["pose"] = "angry" if likes < -.4 else "eat"
    if spec.get("energy"):
        _boost(row, state, spec, article, likes, now, out)
        return
    verb = {"adora": "devorou", "gosta": "comeu", "torce o nariz": "comeu sem vontade", "detesta": "engoliu de cara feia"}[taste_label(likes)]
    out["text"] = f"{name} {verb} {article} {spec['label'].lower()}."
    of = spec.get("element")
    if of:
        state["aff"][of] = round(state["aff"].get(of, 0.0) + spec.get("aff", ITEM_AFF), 2)
        out["text"] += f" Mais afinidade com {ELEMENTS[of]['label']}."
    if any(k in spec for k in ("gain", "xp", "health", "days")):  # a iguaria e as raras: o que fazem a mais, numa frase só
        out["fx"]["rare"] = spec.get("rarity", "rara")
        got = []
        days = spec.get("days", 0)
        if item == "nectar":  # o retorno decrescente: 3, 2 e 1 dias; do quarto em diante, só a saúde
            used = state.get("nectar_used", 0)
            state["nectar_used"] = used + 1
            days = NECTAR_DAYS[used] if used < len(NECTAR_DAYS) else 0
            if not days:
                spec = {k: v for k, v in spec.items() if k != "gain"}
        for stat, n in spec.get("gain", {}).items():
            if stat == "all":
                if sum(_gain(state, s, n) for s in STATS):
                    got.append(f"+{n} em todas as forças")
                continue
            stat = (ELEMENTS[row["element"]]["pull"] or max(STATS, key=lambda s: state["stats"][s])) if stat == "pull" else stat
            if (up := _gain(state, stat, n)):
                got.append(f"+{up} de {STAT_LABELS[stat].lower()}")
        if spec.get("xp"):
            state["xp"] += spec["xp"]
            got.append(f"+{spec['xp']} de experiência")
        if spec.get("health"):
            state["health"] = _clamp(state["health"] + spec["health"])
            got.append("a saúde cheia")
        if item == "nectar" and not days:
            got.append(f"nenhum dia a mais: {name} já ganhou os {sum(NECTAR_DAYS)} dias que o néctar dá")
        if days:
            state["span"] += days * DAY
            got.append("mais um dia de vida" if days == 1 else f"mais {days} dias de vida")
        out["text"] = f"{name} saboreou {article} {spec['label'].lower()}" + (f": {', '.join(got[:-1])}{' e ' if len(got) > 1 else ''}{got[-1]}." if got else ".")


def _boost(row: sqlite3.Row, state: dict, spec: dict, article: str, likes: float, now: float, out: dict) -> None:
    """O guaraná e o açaí: a energia volta na hora. O açaí enche tudo; o guaraná rende menos um atrás do outro (o pique
    volta em `BOOST_RECOVER`), menos no dorminhoco crescido e mais no do Raio."""
    name, label = row["name"], spec["label"].lower()
    full = spec["energy"] >= 100
    fresh = petbrain.habituate(state["habit"], "pique", now, use=BOOST_USE, recover=BOOST_RECOVER)  # o açaí também conta no pique gasto
    lazy = personality(row["seed"], state)["dorminhoco"] * will(state)
    raio = row["element"] == "raio"
    k = fresh * (1 - .3 * lazy) * (1.2 if raio else 1.0)
    before = state["energy"]
    state["energy"] = 100.0 if full else _clamp(before + spec["energy"] * k)
    gained = round(state["energy"] - before)
    worn_out = state["health"] < BOOST_LIFE  # com a saúde no fim, o pique custa um dia de vida
    if worn_out:
        state["span"] -= DAY
    cost = round(BOOST_HEALTH.get(next((key for key, s in ITEMS.items() if s is spec), ""), 6) * (2 - fresh))
    state["health"] = _clamp(state["health"] - cost)
    out["fx"]["energy"] = gained
    if out["pose"] == "eat":
        out["pose"] = "happy"
    how = {"adora": f"adorou {article} {label}", "gosta": f"tomou {article} {label}", "torce o nariz": f"tomou {article} {label} sem vontade",
           "detesta": f"tomou {article} {label} de cara feia"}[taste_label(likes)]
    why = ("" if full else " Um atrás do outro, o pique é menor." if fresh < .75 else
           " Ele é dorminhoco: o pique rende menos." if lazy >= PERSONA_MIN else " Ele é do Raio: o pique rende mais." if raio else "")
    out["text"] = (f"{name} {how}: {'a energia encheu' if full else f'+{gained} de energia'}, e {cost} de saúde.{why}"
                   + (" A saúde estava no fim: custou um dia de vida." if worn_out else ""))


def _rest_hint(state: dict) -> str:
    """O que fazer quando falta energia: descansar ou dar o que dá pique (o da sacola, ou o do boticário da feira)."""
    have = next((k for k in ENERGY_ITEMS if state["items"].get(k, 0) > 0), None)
    return f"Deixe-o descansar ou dê um {ITEMS[have]['label'].lower()} da sacola." if have else \
        "Deixe-o descansar ou compre um guaraná no boticário da feira."


def _pet(row: sqlite3.Row, state: dict, kind: str, now: float, out: dict) -> None:
    name, spec = row["name"], PETTING.get(kind)
    if spec is None:
        raise ValueError("Esse carinho não existe.")
    liked = fondness(row["seed"], row["element"], kind) * petbrain.habituate(state["habit"], f"carinho:{kind}", now,
                                                                             recover=REPEAT * _home_fx(state, row["element"])["fresh"])
    out["fx"] = {"kind": "carinho", "arg": kind, "liked": round(liked, 2)}
    state["joy"] = _clamp(state["joy"] + spec["joy"] * liked)
    state["spoil"] = _clamp(state["spoil"] + spec["spoil"] * liked)
    state["respect"] = _clamp(state["respect"] + spec.get("respect", 0))
    state["energy"] = _clamp(state["energy"] + spec.get("energy", 0))
    state["health"] = _clamp(state["health"] + spec.get("health", 0))
    _stim(state, "carinho", min(1.0, liked), now)
    _mold(state, spec["mold"], liked)
    label = spec["label"].lower()
    out.update(pose="happy" if liked >= .6 else "idle",
               text=f"{name} adorou {'as' if kind == 'cocegas' else 'o'} {label}." if liked >= 1.1 else
               f"{name} gostou d{'as' if kind == 'cocegas' else 'o'} {label}." if liked >= .6 else
               f"{name} não ligou muito para {'as' if kind == 'cocegas' else 'o'} {label}.")
    last = _pending(state, now)
    if last:  # o elogio: o que ele acabou de fazer fica mais provável
        _learn(row, state, "elogio", last["trace"], spec["praise"], now, last["did"])
        last["judged"] = True
        if last["did"] == "obedece":
            state["respect"] = _clamp(state["respect"] + 2)
            out["text"] = f"{name} entendeu o elogio: treinar vale a pena."
        else:
            out["text"] = f"{name} ganhou carinho depois de teimar, e vai teimar mais."


def _scold(row: sqlite3.Row, state: dict, kind: str, now: float, out: dict) -> None:
    name, spec = row["name"], SCOLDS.get(kind)
    if spec is None:
        raise ValueError("Essa bronca não existe.")
    felt = spec["force"] * sensitivity(row["seed"], row["element"])
    last = _pending(state, now)
    out["pose"] = "sad"
    out["fx"] = {"kind": "bronca", "arg": kind, "felt": "fraca" if felt < SCOLD_DEAF else "forte" if felt > SCOLD_HARSH else "certa"}
    if felt < SCOLD_DEAF:  # fraca demais para ele: não aprende nada e perde um pouco do respeito
        state["respect"] = _clamp(state["respect"] - 1)
        out.update(pose="idle", text=f"{name} nem ligou para {'o olhar sério' if kind == 'olhar' else 'a bronca'}. Ele pede mais firmeza.")
        return
    harsh = felt > SCOLD_HARSH
    _stim(state, "bronca", min(1.0, felt), now)
    if last:
        _learn(row, state, "bronca", last["trace"], -min(1.0, felt / .6), now, last["did"])
        last["judged"] = True
    if last and last["did"] == "teima":  # a bronca justa: teimar fica menos provável, e o respeito sobe
        state["respect"] = _clamp(state["respect"] + 5)
        state["joy"] = _clamp(state["joy"] - 3)
        _mold(state, {"bronca>foco": .05}, min(1.0, felt))
        out["text"] = f"{name} entendeu a bronca: teimar não compensa."
    else:
        state["joy"] = _clamp(state["joy"] - 12 * min(1.0, felt))
        state["respect"] = _clamp(state["respect"] - 2)
        _mold(state, {"bronca>frustrado": .05}, min(1.0, felt))
        out["text"] = f"{name} não entendeu a bronca e ficou triste."
    if harsh:  # passou do ponto: ele aprende, mas se magoa e se afasta
        state["joy"] = _clamp(state["joy"] - 10)
        state["spoil"] = _clamp(state["spoil"] - 4)
        _mold(state, {"bronca>triste": .06}, 1.0)
        out["text"] += f" Foi forte demais para ele: {name} se magoou."


def _play(row: sqlite3.Row, state: dict, kind: str, now: float, out: dict) -> None:
    name, spec = row["name"], PLAYS.get(kind)
    if spec is None:
        raise ValueError("Essa brincadeira não existe.")
    if state["energy"] < PLAY_ENERGY:
        raise ValueError(f"{name} está cansado demais para brincar. {_rest_hint(state)}")
    fresh = petbrain.habituate(state["habit"], f"brincar:{kind}", now, recover=REPEAT * _home_fx(state, row["element"])["fresh"])
    liked = fondness(row["seed"], row["element"], kind) * fresh
    out["fx"] = {"kind": "brincar", "arg": kind, "liked": round(liked, 2)}
    state["joy"] = _clamp(state["joy"] + 18 * min(1.4, liked))
    state["energy"] = _clamp(state["energy"] - 10)
    petmetrics.energy(row["user_id"], "brincar", 10)
    state["food"] = _clamp(state["food"] - 4)
    state["xp"] += XP["brincar"]
    state["skill"][spec["stat"]] = round(min(1.0, state["skill"][spec["stat"]] + PLAY_SKILL * min(1.4, liked)), 3)
    _mold(state, spec["mold"], liked)
    what = spec["label"].lower()
    stat = STAT_LABELS[spec["stat"]].lower()
    out.update(pose="walk", text=f"{name} enjoou um pouco de {what}. Tente outra brincadeira." if fresh < .5 else
               f"{name} se divertiu muito com {what}: o treino de {stat} fica mais fácil." if liked >= 1.0 else
               f"{name} brincou de {what}, sem muita empolgação: o treino de {stat} fica um pouco mais fácil.")


def _wearer(con: sqlite3.Connection, row: sqlite3.Row, pid: str) -> sqlite3.Row:
    """Quem veste: o bichinho ativo ou um morador do rancho da conta (o morador vai à expedição e à Arena com os itens que
    veste, 23/11/2026, o dono: "com itens você é obrigado a farmar item pra todos"). Um item é de um bichinho só: vestir
    num tira do outro."""
    try:
        target = int(pid)
    except ValueError:
        raise ValueError("Escolha quem vai vestir.") from None
    if target == row["id"]:
        return row
    found = next((r for r in petranch.residents(con, row["user_id"]) if r["id"] == target), None)
    if found is None:
        raise LookupError("Esse monstrinho não mora no rancho. Só o bichinho ativo e os moradores vestem itens.")
    return found


def _gear_act(con: sqlite3.Connection, row: sqlite3.Row, state: dict, action: str, arg: str | None, out: dict,
              now: float | None = None) -> None:
    """Vestir um item do baú, tirar o que ele usa, forjar (refinar: um + a mais, com pó e moedas, e a chance de falhar),
    elevar (sobe para o nível do combustível, `petgear.fuel`, que some) ou desmontar (vira moedas e pó de forja). Na
    forja, `arg` "12:pedra" usa a pedra de proteção. Elevar e tentar a forja contam nos objetivos (`petgoals`)."""
    now = _ts(now)
    name = row["name"]
    who = row
    if action in ("vestir", "tirar") and "@" in (arg or ""):  # num morador do rancho (23/11/2026, a sugestão #11): "12@34"
        arg, _, pid = arg.partition("@")
        who = _wearer(con, row, pid)
        name = who["name"]
    if action == "tirar":  # com o id em `arg`, só aquele item; sem, todos
        items = petgear.worn(con, who["id"])
        if arg:
            items = [i for i in items if str(i["id"]) == str(arg)]
        if not items:
            raise ValueError(f"{name} não está usando isso." if arg else f"{name} não está usando nada.")
        petgear.release(con, who["id"], items[0]["id"] if arg else None)
        out["text"] = f"{petgear.name(items[0])} voltou para o baú." if len(items) == 1 else "Os itens voltaram para o baú."
        return
    if action == "desmontar" and "," in (arg or ""):  # em lote (19/11/2026, o dono): os ids separados por vírgula
        _scrap_many(con, row, state, arg, out)
        return
    item_id, _, flag = (arg or "").partition(":")
    try:
        item = petgear.own(con, row["user_id"], int(item_id))
    except ValueError:
        raise ValueError("Escolha um item do baú.") from None
    label = petgear.name(item)
    if item["kind"] == petgear.RELIC and action in ("forjar", "desmontar"):
        raise ValueError("A relíquia não se forja nem se desmonta: ela sobe de estrela com os fragmentos do chefão dela.")
    if action == "estrela":
        out.update(pose="happy", text=petlair.star(con, row["user_id"], item["id"]), fx={"kind": "vestir"})
        return
    if action == "cubo":  # três do mesmo tipo e raridade, mais cristais, viram este na raridade seguinte
        info = petgear.cube_info(con, row["user_id"], item)
        if info is None:
            raise ValueError("O lendário e a relíquia não sobem de raridade.")
        if not info["ready"]:
            raise ValueError(f"O cubo pede mais dois do tipo {petgear.KINDS[item['kind']]['label'].lower()}, da mesma raridade "
                             f"({petgear.RARITIES[item['rarity']]['label'].lower()}), fora de uso, no baú.")
        if not petgear.take(con, row["user_id"], "cristal", info["cost"], "cubo"):
            raise ValueError(f"O cubo pede {info['cost']} {'cristais' if info['cost'] != 1 else 'cristal'} de memória. "
                             "Eles vêm dos bichinhos que vão para o salão.")
        for mate in con.execute(f"SELECT source FROM pet_gear WHERE id IN ({','.join('?' * len(info['mates']))})", info["mates"]):
            petgear.gone(con, row["user_id"], mate["source"], "cubo")
        con.execute(f"DELETE FROM pet_gear WHERE id IN ({','.join('?' * len(info['mates']))})", info["mates"])
        effect, shape = None, item["shape"]
        if info["to"] == "epico":  # o épico ganha um efeito geral da raridade dele, pela semente do item
            pool = [k for k, e in petgear.EFFECTS.items() if e["rarity"] == "epico"]
            effect = pool[item["seed"] % len(pool)]
        elif info["to"] == "lendario":  # o lendário vira um único do tipo dele
            effect = petunique.pick(item["kind"], item["seed"], item["element"])
            shape = petunique.UNIQUES[effect]["shape"] if effect else shape
        gem = petunique.UNIQUES[effect]["element"] if info["to"] == "lendario" and effect in petunique.UNIQUES else item["element"]
        # o que sobe a lendário recebe a qualidade de cada atributo (o sorteio da semente dele: o cubo não sorteia de novo)
        quality = petgear.quality_json(petgear.roll_quality(dict(item) | {"rarity": "lendario"})) if info["to"] == "lendario" else None
        con.execute("UPDATE pet_gear SET rarity = ?, level = ?, effect = COALESCE(?, effect), shape = ?, element = ?,"
                    " quality = COALESCE(?, quality) WHERE id = ?", (info["to"], info["level"], effect, shape, gem, quality, item["id"]))
        new = petgear.own(con, row["user_id"], item["id"])
        out.update(pose="happy", fx={"kind": "vestir"},
                   text=f"O cubo juntou três: {label} virou {petgear.name(new)} ({info['to_label'].lower()}), no nível {info['level']}.")
        return
    if action == "trocar_pedra":  # a pedra do lendário (05/12/2026, a ideia do dono): "ID" ou "ID:proteger"; a pedra nova é sorteada
        _gem_swap(con, row, state, item, label, flag, out)
        return
    if action == "efeito":  # trocar o efeito, por cristais: o lendário vira o outro único do tipo dele; o épico sorteia outro efeito de épico
        old = petgear.effect(item)
        pool = ([k for k in petunique.of_kind(item["kind"]) if k != old] if item["rarity"] == "lendario" else
                [k for k, e in petgear.EFFECTS.items() if e["rarity"] == "epico" and k != old] if item["rarity"] == "epico" else [])
        if item["kind"] == petgear.RELIC or not pool:
            raise ValueError("Só o épico e o lendário têm efeito para trocar.")
        if not petgear.take(con, row["user_id"], "cristal", petlegacy.EFFECT_COST, "trocar_efeito"):
            raise ValueError(f"Trocar o efeito pede {petlegacy.EFFECT_COST} cristais de memória. Eles vêm dos bichinhos que vão para o salão.")
        new = pool[min(len(pool) - 1, int(petgear.ROLL() * len(pool)))]
        if new in petunique.UNIQUES:
            con.execute("UPDATE pet_gear SET effect = ?, shape = ? WHERE id = ?", (new, petunique.UNIQUES[new]["shape"], item["id"]))
            out.update(pose="happy", fx={"kind": "vestir"},
                       text=f"{label} virou {petgear.name(petgear.own(con, row['user_id'], item['id']))}: {petunique.UNIQUES[new]['lore']}")
        else:
            con.execute("UPDATE pet_gear SET effect = ? WHERE id = ?", (new, item["id"]))
            out.update(pose="happy", fx={"kind": "vestir"}, text=f"{label} trocou o efeito por {petgear.EFFECTS[new]['label']}: "
                                                                    f"{petgear.EFFECTS[new]['text'][0].lower()}{petgear.EFFECTS[new]['text'][1:]}")
        return
    if action == "elevar":
        if item["kind"] == petgear.RELIC:
            raise ValueError("A relíquia não sobe de nível: ela sobe de estrela com os fragmentos do chefão dela.")
        fuel = petgear.fuel(con, row["user_id"], item)
        if fuel is None:
            where = petgear.pulled_by(item["kind"])
            kind = petgear.KINDS[item["kind"]]["label"].lower()
            raise ValueError(f"Falta combustível: elevar {label} pede {kind} comum, incomum ou raro de nível maior que {item['level']}, "
                             f"fora de uso, no baú.{f' Onde cai mais: {' e '.join(where)}.' if where else ''}")
        info = petgear.elevate_info(item, fuel)
        if state["coins"] < info["coins"]:
            raise ValueError(f"Faltam moedas: elevar {label} até o nível {info['to']} custa {info['coins']}.")
        if not petgear.take(con, row["user_id"], "po", info["po"], "elevar"):
            raise ValueError(f"Falta pó de forja: elevar {label} até o nível {info['to']} pede {info['po']}. O pó vem de desmontar itens.")
        state["coins"] -= info["coins"]
        petgear.flow(con, row["user_id"], "moedas", -info["coins"], "elevar")
        con.execute("DELETE FROM pet_gear WHERE id = ?", (fuel["id"],))
        petgear.gone(con, row["user_id"], fuel["source"], "combustivel")
        con.execute("UPDATE pet_gear SET level = ? WHERE id = ?", (info["to"], item["id"]))
        petgoals.tick(con, row, state, "elevar", now)  # o objetivo de elevar um item (20/12/2026, o dono)
        out.update(pose="happy", fx={"kind": "vestir"},
                   text=f"{label} subiu do nível {item['level']} para o {info['to']}, com o refino e o efeito de antes. {info['fuel_name']} foi o combustível.")
        return
    if action == "vestir":
        petgear.equip(con, row["user_id"], item["id"], who["id"])
        part = petgear.KINDS.get(item["kind"], {"part": "Relíquia"})["part"]
        out.update(pose="happy", text=f"{name} agora usa: {label} ({part.lower()}).", fx={"kind": "vestir"})
    elif action == "forjar":
        info = petgear.refine_info(item)
        if info is None:
            raise ValueError(f"{label} já está no +{petgear.REFINE_MAX}, o máximo.")
        if state["coins"] < info["coins"]:
            raise ValueError(f"Faltam moedas: refinar {label} custa {info['coins']}.")
        if not petgear.take(con, row["user_id"], "po", info["po"], "refino"):
            raise ValueError(f"Falta pó de forja: o +{info['to']} pede {info['po']}. O pó vem de desmontar itens.")
        state["coins"] -= info["coins"]
        petgear.flow(con, row["user_id"], "moedas", -info["coins"], "refino")
        petgoals.tick(con, row, state, "forja", now)  # a tentativa conta, dando certo ou não
        n = info["to"]
        flags = set(flag.split(":")) if flag else set()  # "pedra" segura a quebra; "volta" segura o + (05/12/2026, o dono)
        protected = False
        if petgear.ROLL() < info["chance"]:
            result, stones = "certo", 0
            con.execute("UPDATE pet_gear SET refine = ? WHERE id = ?", (n, item["id"]))
            out.update(pose="happy", text=f"A forja deu certo: {label} foi para o +{n}.", fx={"kind": "vestir"})
        elif info["risk"] == "quebra" and not (protected := "pedra" in flags and petgear.take(con, row["user_id"], "pedra", 1)) \
                and petgear.ROLL() < petgear.BREAK:
            result, stones = "partiu", 0
            con.execute("DELETE FROM pet_gear WHERE id = ?", (item["id"],))
            petgear.gone(con, row["user_id"], item["source"], "partiu")
            out.update(pose="sad", text=f"A forja falhou, e {label} se partiu.")
            _event(con, row, "gear", f"Na forja, o {label} se partiu tentando o +{n}.", state.get("at") or 0)
        elif "volta" in flags and info["guard"] and petgear.take(con, row["user_id"], "pedra", info["guard"]):  # a volta protegida: fica no + de agora
            result, stones = "segurou", info["guard"] + int(protected)
            held = " a pedra de proteção segurou o item, e" if info["risk"] == "quebra" and protected else ""
            out.update(pose="sad", text=f"A forja falhou:{held} {info['guard']} pedras seguraram o +{n - 1}.")
        else:
            result, stones = "voltou", int(protected)
            con.execute("UPDATE pet_gear SET refine = ? WHERE id = ?", (n - 2, item["id"]))
            held = " A pedra de proteção segurou." if info["risk"] == "quebra" and protected else ""
            out.update(pose="sad", text=f"A forja falhou: {label} voltou para o +{n - 2}.{held}" if n - 2 else f"A forja falhou: {label} voltou sem refino.{held}")
        petgear.count_fail(con, item, n, result == "certo")
        petmetrics.forge(con, row["user_id"], item, info, result, stones, now)
    else:
        value, po = petgear.scrap_value(item), petgear.scrap_po(item)
        con.execute("DELETE FROM pet_gear WHERE id = ?", (item["id"],))
        state["coins"] += value
        petgear.scrapped(con, row["user_id"], item["source"], value, po)
        out["text"] = f"{label} virou {value} moedas e {po} de pó de forja."


def _gem_swap(con: sqlite3.Connection, row: sqlite3.Row, state: dict, item, label: str, flag: str, out: dict) -> None:
    """Trocar a pedra do lendário (`petgear.gem_info`; docs/bichinho-pedra-lendario.md): gasta a comida rara do elemento da
    pedra de agora (do bichinho ativo), os cristais e as moedas, e dá certo com a chance do +10 do refino; a pedra nova sai
    sorteada entre as outras. Na falha, o item parte metade das vezes, a não ser com as pedras de proteção (`proteger`),
    que seguram e se gastam só nessa tentativa."""
    info = petgear.gem_info(item)
    if info is None:
        raise ValueError("Só o lendário único troca a pedra.")
    guard = flag == "proteger"
    food = RARE_OF[info["food_of"]]
    items = state.setdefault("items", {})
    if items.get(food, 0) < info["food"]:
        raise ValueError(f"Trocar a pedra {petgear.OF_ELEMENT[info['food_of']]} pede {info['food']} de {ITEMS[food]['label']} "
                         f"(tem {items.get(food, 0)}). Ela vem das pipelines, das expedições e do rancho.")
    if state["coins"] < info["coins"]:
        raise ValueError(f"Faltam moedas: trocar a pedra custa {info['coins']}.")
    mats = petgear.mats(con, row["user_id"])
    if guard and mats.get("pedra", 0) < info["guard"]:
        raise ValueError(f"A proteção pede {info['guard']} pedras de proteção (tem {mats.get('pedra', 0)}).")
    if not petgear.take(con, row["user_id"], "cristal", info["crystals"], "trocar_pedra"):
        raise ValueError(f"Trocar a pedra pede {info['crystals']} cristais de memória. Eles vêm dos bichinhos que vão para o salão.")
    if guard:
        petgear.take(con, row["user_id"], "pedra", info["guard"])
    items[food] -= info["food"]
    state["coins"] -= info["coins"]
    petgear.flow(con, row["user_id"], "moedas", -info["coins"], "trocar_pedra")
    if petgear.ROLL() < info["chance"]:
        pool = info["pool"]
        to = pool[min(len(pool) - 1, int(petgear.ROLL() * len(pool)))]
        of = petgear.OF_ELEMENT[to]
        con.execute("UPDATE pet_gear SET element = ? WHERE id = ?", (to, item["id"]))
        out.update(pose="happy", fx={"kind": "vestir"}, text=f"A pedra encaixou: {label} agora tem a pedra {of}, e a ressonância vale "
                                                             f"num bichinho {of}.")
    elif not guard and petgear.ROLL() < info["break"]:
        con.execute("DELETE FROM pet_gear WHERE id = ?", (item["id"],))
        petgear.gone(con, row["user_id"], item["source"], "partiu")
        out.update(pose="sad", text=f"A pedra não encaixou, e {label} se partiu.")
        _event(con, row, "gear", f"Na forja, o {label} se partiu trocando a pedra.", state.get("at") or 0)
    else:
        held = f" As {info['guard']} pedras de proteção seguraram." if guard else ""
        out.update(pose="sad", text=f"A pedra não encaixou: {label} ficou como estava.{held}")


def _assimilate(con: sqlite3.Connection, row: sqlite3.Row, state: dict, arg: str | None, out: dict, now: float) -> None:
    """A assimilação (07/12/2026, o pedido do dono): `arg` "RECEPTOR:DOADOR:ATRIBUTO". O doador, lendário do mesmo tipo e
    fora de uso, some, e a qualidade dele naquele atributo (maior que a do receptor) passa para o receptor; o resto do
    receptor fica igual. Não falha. Gasta moedas, pó e cristais (`petgear.assimilate_cost`). Roda dentro da transação de
    quem chama: tudo é conferido antes de gastar, e cada escrita confere que nada mudou no meio (o doador ainda existe e
    está livre, o receptor tem a qualidade que tinha), senão desfaz tudo."""
    parts = (arg or "").split(":")
    if len(parts) != 3:
        raise ValueError("Escolha o item que recebe, o lendário que doa e o atributo.")
    try:
        target, giver = petgear.own(con, row["user_id"], int(parts[0])), petgear.own(con, row["user_id"], int(parts[1]))
    except ValueError:
        raise ValueError("Escolha dois itens do baú.") from None
    stat = parts[2]
    if not petgear.has_quality(target) or not petgear.has_quality(giver):
        raise ValueError("A assimilação é só entre lendários (a relíquia não tem atributos).")
    if target["id"] == giver["id"]:
        raise ValueError("O lendário não doa para ele mesmo.")
    if target["kind"] != giver["kind"]:
        raise ValueError(f"O doador tem de ser do mesmo tipo: {petgear.KINDS[target['kind']]['label'].lower()}.")
    if giver["pet_id"] is not None:
        raise ValueError(f"{petgear.name(giver)} está vestido. Tire-o antes de doar.")
    mine, theirs = petgear.quality_of(target), petgear.quality_of(giver)
    label = petgear.STAT_LABELS.get(stat, stat)
    if stat not in mine or stat not in theirs:
        raise ValueError(f"Os dois precisam ter {label}.")
    if theirs[stat] <= mine[stat]:
        raise ValueError(f"A qualidade de {label} no doador ({theirs[stat]}) precisa ser maior que a do receptor ({mine[stat]}).")
    cost = petgear.assimilate_cost(stat == petgear.KINDS[target["kind"]]["stat"], theirs[stat])
    have = petgear.mats(con, row["user_id"])
    if state["coins"] < cost["coins"]:
        raise ValueError(f"Faltam moedas: a assimilação custa {cost['coins']}.")
    if have.get("po", 0) < cost["po"]:
        raise ValueError(f"Falta pó de forja: a assimilação pede {cost['po']} (tem {have.get('po', 0)}).")
    if have.get("cristal", 0) < cost["crystals"]:
        raise ValueError(f"A assimilação pede {cost['crystals']} {'cristal' if cost['crystals'] == 1 else 'cristais'} de memória "
                         f"(tem {have.get('cristal', 0)}). Eles vêm dos bichinhos que vão para o salão.")
    before, after = petgear.name(target), dict(mine, **{stat: theirs[stat]})
    if con.execute("DELETE FROM pet_gear WHERE id = ? AND user_id = ? AND pet_id IS NULL AND rarity = 'lendario' AND kind = ?",
                   (giver["id"], row["user_id"], target["kind"])).rowcount != 1:
        raise ValueError("O doador mudou no meio do caminho. Abra o baú de novo.")
    if con.execute("UPDATE pet_gear SET quality = ? WHERE id = ? AND user_id = ? AND COALESCE(quality, '') = COALESCE(?, '')",
                   (petgear.quality_json(after), target["id"], row["user_id"], target["quality"])).rowcount != 1:
        raise ValueError("O item mudou no meio do caminho. Abra o baú de novo.")
    if not (petgear.take(con, row["user_id"], "po", cost["po"], "assimilacao")
            and petgear.take(con, row["user_id"], "cristal", cost["crystals"], "assimilacao")):
        raise ValueError("Faltou pó ou cristal no meio do caminho. Abra o baú de novo.")
    state["coins"] -= cost["coins"]
    petgear.flow(con, row["user_id"], "moedas", -cost["coins"], "assimilacao")
    petgear.gone(con, row["user_id"], giver["source"], "assimilacao")
    new = petgear.own(con, row["user_id"], target["id"])
    done = " Agora é perfeito: todos os atributos no 100." if petgear.perfect(new) else ""
    out.update(pose="happy", fx={"kind": "vestir"},
               text=f"{petgear.name(giver)} foi assimilado: {label} de {before} subiu da qualidade {mine[stat]} para a {theirs[stat]}.{done}")
    _event(con, row, "gear", out["text"], now)


def _scrap_many(con: sqlite3.Connection, row: sqlite3.Row, state: dict, arg: str, out: dict) -> None:
    """Desmontar vários itens de uma vez: cada um vira as moedas e o pó do desmanche de um só. O que está vestido e a
    relíquia não entram, e qualquer um deles na lista recusa o lote inteiro (nada some sem querer)."""
    try:
        ids = sorted({int(x) for x in arg.split(",") if x.strip()})
    except ValueError:
        raise ValueError("Escolha os itens do baú.") from None
    if not ids or len(ids) > petgear.chest(con, row["user_id"]):
        raise ValueError("Escolha os itens do baú.")
    items = [petgear.own(con, row["user_id"], i) for i in ids]
    if any(i["kind"] == petgear.RELIC for i in items):
        raise ValueError("A relíquia não se desmonta: tire-a da seleção.")
    if worn := [petgear.name(i) for i in items if i["pet_id"] is not None]:
        raise ValueError(f"{worn[0]} está em uso: tire do bichinho ou da seleção para desmontar.")
    value, po = sum(petgear.scrap_value(i) for i in items), sum(petgear.scrap_po(i) for i in items)
    con.execute(f"DELETE FROM pet_gear WHERE id IN ({','.join('?' * len(ids))})", ids)
    state["coins"] += value
    for i in items:
        petgear.scrapped(con, row["user_id"], i["source"], petgear.scrap_value(i), petgear.scrap_po(i))
    out["text"] = f"{len(items)} itens viraram {value} moedas e {po} de pó de forja." if len(items) > 1 else \
        f"{petgear.name(items[0])} virou {value} moedas e {po} de pó de forja."


LOADOUTS = 3  # quantos equipamentos salvos cabem


def _loadout(con: sqlite3.Connection, row: sqlite3.Row, state: dict, action: str, arg: str | None, out: dict) -> None:
    """Os equipamentos salvos (17/11/2026, o dono: "se eu perder na arena, consigo mudar itens e build?"): guardar o que ele
    veste agora com um nome, vestir de uma vez um guardado (o que não está mais no baú fica de fora) ou apagar. Trocar de
    item é de graça; trocar de talento continua caro."""
    saved = state.setdefault("loadouts", [])
    if action == "salvar_equipamento":
        worn = [i["id"] for i in petgear.worn(con, row["id"])]
        if not worn:
            raise ValueError(f"{row['name']} não está usando nada para salvar.")
        label = " ".join((arg or "").split())[:24] or f"Equipamento {len(saved) + 1}"
        if len(saved) >= LOADOUTS and not any(x["name"] == label for x in saved):
            raise ValueError(f"Cabem {LOADOUTS} equipamentos salvos. Apague um para salvar outro.")
        saved[:] = [x for x in saved if x["name"] != label] + [{"name": label, "items": worn}]
        out.update(pose="happy", text=f"Salvo: {label}, com {len(worn)} ite{'ns' if len(worn) != 1 else 'm'}.")
        return
    try:
        pick = saved[int(arg or "")]
    except (ValueError, IndexError):
        raise ValueError("Esse equipamento salvo não existe.") from None
    if action == "apagar_equipamento":
        saved.remove(pick)
        out["text"] = f"{pick['name']} foi apagado."
        return
    owned = {i["id"] for i in petgear.items(con, row["user_id"])}
    have = [i for i in pick["items"] if i in owned]
    petgear.release(con, row["id"])
    for item_id in have:
        petgear.equip(con, row["user_id"], item_id, row["id"])
    gone = len(pick["items"]) - len(have)
    out.update(pose="happy", fx={"kind": "vestir"},
               text=f"{row['name']} vestiu {pick['name']}." + (f" {gone} {'itens não estão' if gone != 1 else 'item não está'} mais no baú." if gone else ""))


def _to(place: str) -> str:
    """"a praça", "o vulcão": o lugar com o artigo."""
    if place in ("dunas",):
        return f"as {PLACES[place]['label'].lower()}"
    return f"{'a' if place in ('praca', 'praia', 'gruta', 'pedreira', 'feira', 'arena', 'geleira', 'cidadela') else 'o'} {PLACES[place]['label'].lower()}"


DISCOVER_XP = 10  # a experiência de chegar pela primeira vez num lugar da fronteira


def locked_for(state: dict, place: str) -> bool:
    """O lugar da fronteira que ainda não abriu para ele (pelo nível)."""
    return level_of(state["xp"]) < PLACES.get(place, {}).get("min", 0)


def visit_home(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """A volta da visita à fronteira (`ir` num lugar que ainda não abriu, com o chefão de evento lá): quando ele cai ou vai
    embora, o bichinho volta para onde estava, na hora em que acabou (as rodadas depois disso não contam lá). A mesma volta
    do chamado (`petcall.home`). Devolve se mudou o bichinho."""
    v = state.get("visit")
    if not v:
        return False
    if state["place"] != v["place"] or not locked_for(state, v["place"]):  # saiu antes, ou o nível chegou: ele fica onde está
        state.pop("visit")
        return True
    slots = v.get("slots") or [v["slot"]]  # na Reunião dos Filhos, os três
    dones = [r["done"] for r in con.execute(f"SELECT done FROM pet_bosses WHERE slot IN ({','.join('?' * len(slots))})", slots)]
    fell = len(dones) == len(slots) and all(t is not None and t <= now for t in dones)
    if not fell and now < v["until"]:
        return False
    queen = petreunion.queen_end(con, slots) if fell and v.get("slots") else None  # a Rainha desceu: ele fica para ela
    if queen is not None and now < queen:
        return False
    at = max(state["stay"]["at"], queen if queen is not None else min(now, v["until"], max(dones) if fell else now))
    back = v["from"] if v.get("from") in PLACES and not locked_for(state, v["from"]) else "rancho"
    _travel(con, row, state, back, at)
    who = "a Rainha das Doze" if queen is not None else "os três filhos da Reunião" if v.get("slots") else petdefense.boss_the(petdefense.BOSSES[v["place"]])
    gone = ("foi embora" if queen is not None else "caíram" if fell else "foram embora") if v.get("slots") else ("caiu" if fell else "foi embora")
    _event(con, row, "call", f"{row['name']} voltou para {_to(back)}: {who} {gone}, e {_to(v['place'])} abre no nível {PLACES[v['place']]['min']}.", at)
    return True


MARKET_IDLE = 30 * 60  # a feira esquecida: tanto tempo sem comprar, e ele volta sozinho para onde estava (07/12/2026, o dono)


def market_home(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """A volta da feira: ele vai lá comprar, e quem esquece dele lá perde o que ele fazia antes (a defesa, o rancho). Passado
    `MARKET_IDLE` da chegada ou da última compra (dormindo, quando acordar), ele volta sozinho para o lugar de onde veio, na
    hora em que deu o tempo. Devolve se mudou o bichinho (quem chama grava)."""
    m = state.get("shopping")
    if not m:
        return False
    if state["place"] != SHOP:
        if state.get("called") or state.get("visit"):  # foi ao chefão no meio das compras: a volta é para a feira, e a conta segue
            return False
        state.pop("shopping")
        return True
    if state.get("trip") or state["dead"]:
        return False
    due = max(m["at"] + MARKET_IDLE, state["stay"]["at"])
    if asleep(state, due):
        due = state["sleep_until"]
    if now < due:
        return False
    back = m["from"] if m.get("from") in PLACES and m["from"] != SHOP and not locked_for(state, m["from"]) else "rancho"
    _travel(con, row, state, back, due)
    state.pop("shopping", None)
    text = f"{row['name']} cansou de esperar na feira e voltou sozinho para {_to(back)}."
    _event(con, row, "will", text, due)
    notify.add(con, row["user_id"], "pet", text, link="#/inicio/bichinho")
    return True


def _at(place: str) -> str:
    """"na praça", "no vulcão": o lugar com a preposição."""
    return "n" + _to(place)


def _from(place: str) -> str:
    """"da praça", "do vulcão": de onde ele saiu."""
    return "d" + _to(place)


def _at_market(row: sqlite3.Row, state: dict, now: float | None = None) -> None:
    """Comprar é na feira: ele precisa estar lá (e não na expedição). Cada compra recomeça a conta da volta sozinho."""
    if state.get("trip"):
        raise ValueError(f"{row['name']} está na expedição: a feira espera ele voltar.")
    if state["place"] != SHOP:
        raise ValueError(f"A loja fica na Feira: leve {row['name']} até lá (ir não gasta energia).")
    if now is not None and state.get("shopping"):
        state["shopping"]["at"] = max(state["shopping"]["at"], now)


def _medicine_field(key: str) -> str:
    """O estoque do remédio comum é separado. O contador antigo fica na cota dos outros até virar o dia."""
    return "remedies" if key == "remedio" else "meds"


def _boost_k(state: dict, key: str, now: float, med_top: int = MED_DAY) -> int:
    """O quanto o energético ou o remédio custa a mais agora: o dobro a cada um já comprado hoje, e o terceiro remédio
    (`med_top`, pelo nível do boticário) o triplo do segundo (o preço que a página mostra)."""
    field, top = ("boosts", BOOST_DAY) if key in ENERGY_ITEMS else (_medicine_field(key), med_top) if key in MEDS else (None, 1)
    if field is None:
        return 1
    bought = state.get(field) if (state.get(field) or {}).get("day") == _day(now) else {"n": 0}
    n = min(bought["n"], top - 1)
    return petshop.med_k(n) if key in MEDS else 2 ** n


def _boost_sold(con: sqlite3.Connection, user_id: int, state: dict, key: str, now: float) -> bool:
    """Se o remédio ou o energético acabou hoje no boticário, pelo limite da sua cota ou do açaí."""
    if key in MEDS:
        meds = state.get(_medicine_field(key)) or {}
        return meds.get("day") == _day(now) and meds["n"] >= petshop.med_day(petshop.level(con, user_id, "boticario"))
    if key not in ENERGY_ITEMS:
        return False
    bought = state.get("boosts") if (state.get("boosts") or {}).get("day") == _day(now) else {"n": 0}
    return bought["n"] >= BOOST_DAY or (key == "acai" and bought.get("acai", 0) >= petshop.acai_day(petshop.level(con, user_id, "boticario")))


def _day_left(con: sqlite3.Connection, user_id: int, today: dict, key: str) -> dict:
    """O limite por dia da comida de nível alto da quitanda e quantas ainda vende hoje (`daily` 0 é a sem limite)."""
    if key not in petshop.daily_items():
        return {"daily": 0, "left": None}
    top = petshop.day_limit(con, user_id, key)
    return {"daily": top, "left": max(0, top - today["n"].get(key, 0))}


def _smith_sold(state: dict, day: str) -> list[int]:
    """O que o ferreiro já vendeu hoje (o estoque é do dia: amanhã vem outro)."""
    smith = state.get("smith") or {}
    return list(smith.get("sold", [])) if smith.get("day") == day else []


def _smith_stock(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> list[dict]:
    return petshop.stock(row["user_id"], _day(now), _smith_top(con, row, state, now), petshop.level(con, row["user_id"], "ferreiro"), _worn_levels(con, row))


def _smith_top(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> int:
    """O nível mais alto do ferreiro: o teto do item do bichinho, sem passar do recorde da defesa da conta (`petshop.smith_top`)."""
    level = level_of(state["xp"])
    return petshop.smith_top(con, row["user_id"], petgear.cap(level, now) or level)


def _worn_levels(con: sqlite3.Connection, row: sqlite3.Row) -> dict[str, int]:
    """O nível do que o bichinho veste em cada lugar (a régua do ferreiro e da seta de melhor)."""
    return {g["kind"]: g["level"] for g in petgear.worn(con, row["id"]) if g["kind"] in petgear.KINDS}


def _up_mark(item: dict, worn: dict[str, int]) -> dict:
    """A seta: o nível passa o do item vestido no mesmo lugar (o lugar vazio conta), como no baú."""
    return {"worn_level": worn.get(item["kind"]), "upgrade": item["level"] > (worn.get(item["kind"]) or 0)}


def _smith_buy(con: sqlite3.Connection, row: sqlite3.Row, state: dict, arg: str | None, now: float, out: dict) -> None:
    """Compra um item do estoque do dia do ferreiro: ele vai para o baú."""
    stock, day = _smith_stock(con, row, state, now), _day(now)
    try:
        i = int(arg or "")
        item = stock[i]
    except (ValueError, IndexError):
        raise ValueError("Esse item não está na barraca do ferreiro.") from None
    sold = _smith_sold(state, day)
    if i in sold:
        raise ValueError("Esse já foi vendido hoje. Amanhã o ferreiro traz outros.")
    cost = petgear.price(item)
    if state["coins"] < cost:
        raise ValueError(f"Faltam moedas: {petgear.name(item)} custa {cost}.")
    if petgear.full(con, row["user_id"]):
        raise ValueError("O baú está cheio. Desmonte um item para abrir lugar.")
    petgear.add(con, row["user_id"], item, item["source"], now)
    state["coins"] -= cost
    petgear.flow(con, row["user_id"], "moedas", -cost, "ferreiro")
    petmetrics.count(con, row["user_id"], "feira", f"ferreiro:{item['rarity']}", 1, cost)
    state["smith"] = {"day": day, "sold": sold + [i]}
    out.update(pose="happy", fx={"kind": "vestir"}, text=f"Comprado no ferreiro: {petgear.name(item)}. Está no baú.")


def market(con: sqlite3.Connection, user_id: int, now: float | None = None) -> dict:
    """A feira: as barracas, o que cada uma vende (as comidas e os remédios com quantos ele tem), o estoque do dia do
    ferreiro e se ele está lá para comprar."""
    now = _ts(now)
    row, state = _mine(con, user_id, now)
    sold = _smith_sold(state, _day(now))
    seed, el = row["seed"], row["element"]
    stalls = []
    today = petshop.daily(state, _day(now))
    for key, st in STALLS.items():
        stall = {"key": key, "label": st["label"], "who": st["who"], "text": st["text"]}
        if "items" in st:
            extra = petshop.extra_items(con, user_id, key)  # o que o nível da barraca abre
            med_top = petshop.med_day(petshop.level(con, user_id, "boticario"))
            stall["items"] = [{"key": k, "label": ITEMS[k]["label"], "text": ITEMS[k]["text"], "price": (extra.get(k) or ITEMS[k]["price"]) * _boost_k(state, k, now, med_top) * petshop.day_k(k, today["n"].get(k, 0)),
                               "n": state["items"].get(k, 0), "rarity": ITEMS[k].get("rarity", "comum"), **_day_left(con, user_id, today, k),
                               "sold": _day_left(con, user_id, today, k)["left"] == 0 if k in petshop.daily_items() else _boost_sold(con, user_id, state, k, now),
                               "taste": taste_label(taste(seed, el, k)) if k not in MEDS else None}
                              for k in [*st["items"], *[x for x in extra if x not in st["items"]]] if not ITEMS[k].get("shop") or k in extra]
        if key == "quitanda":  # o que ela compra de volta (do nível 3), com quantos ele tem
            offer = petshop.sell_offer(con, user_id)
            stall["sell"] = [{"key": k, "label": ITEMS[k]["label"], "n": state["items"][k], "price": v, "rarity": ITEMS[k].get("rarity", "comum")}
                             for k, v in offer.items() if state["items"].get(k, 0) > 0]
            shop_level = petshop.level(con, user_id, "quitanda")
            stall["sell_rate"] = petshop.sell_rate(shop_level)
            stall["sell_epic_rate"] = petshop.sell_rate(shop_level, epic=True)
        stalls.append(stall)
    worn = _worn_levels(con, row)
    smith = [petgear.describe({**item, "id": i, "pet_id": None}, el) | {"price": petgear.price(item), "sold": i in sold} | _up_mark(item, worn)
             for i, item in enumerate(_smith_stock(con, row, state, now))]
    item_level = _smith_top(con, row, state, now)  # o ferreiro: até o recorde da defesa da conta
    smith_lv = petshop.level(con, user_id, "ferreiro")
    return {"here": state["place"] == SHOP and not state.get("trip"), "place": SHOP, "label": PLACES[SHOP]["label"], "pet": row["name"],
            "coins": state["coins"], "stalls": stalls, "smith": smith, "chest": petgear.stored(con, user_id), "cap": petgear.chest(con, user_id),
            "chests": petshop.chests(con, user_id),
            "shops": petshop.view(con, user_id, state), "mats": petgear.mats(con, user_id),
            "horns": petshop.horn_stock(con, user_id, state, now),
            "berrante": {"label": petshop.BERRANTE_LABEL, "price": petshop.berrante_price(con, user_id, now), "week": petshop.week_open(con, user_id, "berrante", now),
                         "have": petgear.mats(con, user_id).get("berrante", 0)},
            "berrante_rancho": {"label": petshop.RANCH_HORN_LABEL, "price": petshop.RANCH_HORN_PRICE, "level": petshop.RANCH_HORN_LEVEL,
                                "open": smith_lv >= petshop.RANCH_HORN_LEVEL, "week": petshop.week_open(con, user_id, petshop.RANCH_HORN, now),
                                "have": petgear.mats(con, user_id).get(petshop.RANCH_HORN, 0)},
            "elixir": {"week": petshop.elixir_open(con, user_id, now), "price": petshop.ELIXIR_PRICE, "level": petshop.ELIXIR_LEVEL,
                       "have": petgear.mats(con, user_id).get(petshop.ELIXIR, 0)},
            "elixirs": petshop.elixirs(con, user_id, now),
            "smith_more": {"order": not today["n"].get("encomenda"), "gamble_left": petshop.GAMBLE_DAY - today["n"].get("aposta", 0),
                           "order_price": petshop.order_price(item_level),
                           "order_odds": [{"label": petgear.RARITIES[k]["label"], "percent": round(v, 1)} for k, v in petshop.odds(smith_lv).items()],
                           "sets": [{"key": k, "label": f"Conjunto {s['label']}"} for k, s in petgear.SETS.items()],
                           "gamble_price": petshop.gamble_price(item_level), "gamble": petshop.GAMBLE,
                           "stone": today.get("stone") != datetime.fromtimestamp(now).strftime("%G-%V"), "stone_price": petshop.STONE_PRICE,
                           "kinds": [{"key": k, "label": g["label"]} for k, g in petgear.KINDS.items()],
                           "gems": [{"key": k, "label": ELEMENTS[k]["label"]} for k in petgear.GEMS]}}


def _called_view(state: dict, now: float) -> dict | None:
    """O chamado de um amigo em curso, para a faixa do bichinho: quem chamou, até quando e para onde ele volta."""
    c = state.get("called")
    if not c:
        return None
    return {"by": c["by_handle"], "place": c["place"], "from": c["from"], "from_label": PLACES.get(c["from"], PLACES["praca"])["label"],
            "until": _iso(c["until"]), "slot": c["slot"], "goal": c.get("goal")}


def go_alone(con: sqlite3.Connection, row: sqlite3.Row, state: dict, dest: str, now: float) -> dict:
    """A ida sozinha do ativo para um evento (21/12/2026, o dono: as escalações numa função só): a escalação da Noite da
    Arena (`petnoite.go`), a da Grande Ruptura (`petrupture.drive`) e a de quem mais levar o bichinho pela ordem do dono.
    Morto ou numa expedição, ele não vai (`blocked`: "dead" ou "trip", e quem chama diz o porquê do jeito dele). Senão,
    acorda (dormindo ele não luta), sai da feira e viaja pela viagem de sempre (`_travel`, sem energia), se já não está lá.
    Devolve `woke`, `was` (onde estava), `origin` (para onde voltaria: da feira, o lugar de antes dela) e `moved`.
    `state` é o estado dele: quem chama grava."""
    if state.get("dead"):
        return {"blocked": "dead"}
    if state.get("trip"):
        return {"blocked": "trip"}
    woke = asleep(state, now)
    if woke:
        state["sleep_until"] = now
    was = state["place"]
    origin = ((state.get("shopping") or {}).get("from") or "rancho") if was == SHOP else was
    state.pop("shopping", None)
    if was != dest:
        _travel(con, row, state, dest, now)
    return {"blocked": None, "woke": woke, "was": was, "origin": origin, "moved": was != dest}


def _travel(con: sqlite3.Connection, row: sqlite3.Row, state: dict, dest: str, now: float, *, call_return: bool = False) -> None:
    """A viagem (mandada pelo dono ou por conta dele), que não gasta energia: a defesa de onde ele estava anda até agora
    e para, e a do lugar novo começa. Na Arena, ele sai do ciclo de agora ou entra nele no meio (`arena_join`)."""
    old = state["place"]
    if petnoite.holding(state, now) and dest != ARENA:  # o escalado da Noite fica na Arena até o fim (o dono, 09/12/2026)
        raise ValueError(petnoite.held_text(row["name"], state))
    if dest == ARENA and old != ARENA:  # entrar na Arena durante a Noite é escalar
        petnoite.enter(con, row, state, False, now)
    if dest == SHOP:  # a feira: ele volta sozinho para onde estava (`market_home`); quem volta de um chamado ou de uma visita mantém a origem
        prev = state.get("shopping")
        back = prev["from"] if prev and (state.get("called") or state.get("visit")) else old
        state["shopping"] = {"from": back, "at": now}
    petdefense.leave(con, row, state, now)
    if old == ARENA and dest != ARENA:
        arena_leave(con, row, now)
    called = state.pop("called", None)
    if called and not call_return:
        if "goal" in called:
            state["called_off"] = called["slot"]
        petcall.note_departure(con, row, called, f"{row['name']} saiu do chamado e foi para {_to(dest)}.", now)
    state.pop("visit", None)  # e quem visitava a fronteira no chefão de evento também
    state["place"], state["stay"] = dest, {"at": now, "finds": 0}
    petdefense.arrive(con, row["user_id"], dest, now, row, state)
    if dest == ARENA and old != ARENA:
        arena_join(con, row, state, False, now)
    _stim(state, "novidade", .6, now)


def act(con: sqlite3.Connection, user_id: int, action: str, arg: str | None = None, now: float | None = None) -> dict:
    """Um cuidado do dono: comer, carinho, bronca, brincar (cada um com o tipo em `arg`), descansar, acordar, ir a um
    lugar ou comprar na feira (lá, com ele). Devolve o que aconteceu: a frase e a pose."""
    now = _ts(now)
    if action in ("caminho", "talento", "atributo_talento", "refazer", "lembranca", "habilidade"):
        return _talent_action(con, user_id, action, arg, now)
    row, state = _mine(con, user_id, now)
    name = row["name"]
    before = stage_of(state["xp"])[0]
    out: dict = {"pose": "idle", "brain": None}
    learned0 = dict(state["learned"])
    need = {"comer": state["food"] < 40 or (arg in MEDS and state["health"] < 50), "descansar": state["energy"] < 30}.get(action, False)
    if action == "treinar":  # o treino sem o mini jogo (quem não pode ou não quer jogar)
        return train(con, user_id, arg, solo=True, now=now)
    if action == "expedicao":  # mandar um morador numa expedição (o ativo fica onde está, dormindo ou longe também)
        with con:
            _trip_go(con, row, state, arg, now, out)
            _event(con, row, "trip", out["text"], now)
            _save(con, row, state, now)
        return out
    if action in ("escalar", "desescalar"):  # a escalação da Noite da Arena (o ativo ou um morador, pelo id)
        if action == "escalar":
            try:
                target = int(arg or "")
            except ValueError:
                raise ValueError("Escolha quem vai: o ativo ou um morador do rancho.") from None
        with con:
            petranch.work(con, row, state, now)  # o ofício até agora fica pago
            text = petnoite.escalate(con, row, state, target, now) if action == "escalar" else petnoite.unescalate(con, row, state, now)
            out.update(pose="happy", text=text)
            _save(con, row, state, now)
        if action == "escalar" and petnoite.at(now):
            fought = arena_round(con, now)
            if fought:
                out["round"] = fought[-1]
        return out
    if action in ("rota_hora", "sem_rota_hora"):  # a rota do ativo na Hora dos Chefes (os lugares, separados por vírgula)
        with con:
            text = pethora.set_route(con, row, state, arg, now) if action == "rota_hora" else pethora.clear_route(state, now)
            out.update(pose="happy", text=text)
            _save(con, row, state, now)
        return out
    if action == "arena_morador":  # pôr um morador na Arena ou trazê-lo de volta ("ir:12", "voltar:12")
        verb, _, pid = (arg or "").partition(":")
        try:
            target = int(pid)
        except ValueError:
            raise ValueError("Escolha um morador do rancho ou um da reserva.") from None
        with con:
            petranch.work(con, row, state, now)  # o ofício até agora fica pago
            out.update(pose="happy", text=arena_post(con, user_id, "ir" if verb == "ir" else "voltar", target, now))
            _save(con, row, state, now)
        if verb == "ir":
            fought = arena_round(con, now)
            if fought:
                out["round"] = fought[-1]
        return out
    if action == "morador":  # pôr um da reserva para morar no rancho, ou tirá-lo (longe ou dormindo também)
        verb, _, pid = (arg or "").partition(":")
        try:
            target = int(pid)
        except ValueError:
            raise ValueError("Escolha um monstrinho da reserva.") from None
        with con:
            petranch.work(con, row, state, now)  # o trabalho até agora fica pago antes de mudar quem mora
            out.update(pose="happy", text=petranch.place(con, user_id, target, verb == "por", now))
            _save(con, row, state, now)
        return out
    if action == "rancho":  # os itens do rancho: girar a máquina, abrir a cápsula grátis, pôr e guardar (longe ou dormindo também)
        with con:
            if arg in ("girar", "capsula"):
                got = petranch.spin(con, row["user_id"], state, arg == "capsula", now)
                petgoals.tick(con, row, state, "girar", now)  # o objetivo da máquina: a paga e a grátis contam igual
                text = (f"Saiu da cápsula: {got['label']} ({got['rarity_label'].lower()})." if got["new"] else
                        f"Saiu de novo: {got['label']}, que já está no máximo e virou {got['refund']} moedas." if got.get("max") else
                        f"Saiu de novo: {got['label']}, que subiu para {'★' * got['level']}." if got.get("up") else
                        f"Saiu de novo: {got['label']} (mais uma cópia para o próximo nível).")
                _stim(state, "novidade", .8 if got["new"] else .4, now)  # coisa nova no rancho: ele fica curioso
                out.update(capsule=got, pose="happy", fx={"kind": "vestir"}, text=text)
                _event(con, row, "decor", text, now)
            else:
                out.update(text=petranch.arrange(con, row["user_id"], arg), pose="happy", fx={"kind": "vestir"})
                _stim(state, "novidade", .5, now)
            state["home"] = petranch.placed(con, row["user_id"])
            _save(con, row, state, now)
        return out
    if action == "dispensar_reforcos":
        return petcall.dismiss(con, row, state, now)
    trip = state.get("trip")
    if trip and action not in ("morador", "estilo", "vestir", "tirar", "forjar", "desmontar", "estrela", "elevar", "efeito", "trocar_pedra", "cubo", "assimilar", "comprar", "salvar_equipamento",
                                 "usar_equipamento", "apagar_equipamento"):
        raise ValueError(f"{name} está na expedição ({TRIPS[trip['to']]['label']}) e volta às "
                         f"{datetime.fromtimestamp(trip['end']).strftime('%H:%M')}.")
    if action == "voltar_rancho":  # tirar o morador do chefão do Berrante do rancho (`arg`: o número dele)
        try:
            pid = int(arg or "")
        except ValueError:
            raise ValueError("Diga qual morador volta, pelo número dele.") from None
        out.update(petcall.ranch_back(con, user_id, pid, now))
        return out
    if action == "voltar_chamado":  # tirar o bichinho do chamado de um amigo, quando quiser (dormindo e teimoso também)
        with con:
            out.update(petcall.take_back(con, row, state, now))
            _save(con, row, state, now)
        return out
    if action == "molde":  # beber o Elixir do molde: o investido das forças muda de lugar (dormindo também)
        with con:
            got = remold(con, row, state, arg, now)
            text = f"{name} bebeu o Elixir do molde: " + ", ".join(f"{STAT_LABELS[s].lower()} {got[s]}" for s in STATS) + "."
            _event(con, row, "molde", text, now)
            out.update(pose="happy", fx={"kind": "comer", "arg": petshop.MOLDE}, text=text)
            _save(con, row, state, now)
        return out
    if action == "avesso":  # beber o Elixir do avesso: o par de elementos se inverte (dormindo também)
        with con:
            _avesso(con, row, state, now, out)
            _save(con, row, state, now)
        return out
    if action == "estilo":  # o visual: comprar (só na feira), usar ou tirar (dormindo também)
        if (arg or "").startswith("comprar:"):
            _at_market(row, state, now)
        with con:
            coins = state["coins"]
            out.update(text=petlook.act(con, row, state, arg, now), pose="happy", fx={"kind": "vestir"})
            if (arg or "").startswith("comprar:"):
                petmetrics.count(con, row["user_id"], "feira", f"visual:{arg.partition(':')[2]}", 1, coins - state["coins"])
            _save(con, row, state, now)
        return out
    if action in ("salvar_equipamento", "usar_equipamento", "apagar_equipamento"):  # os equipamentos salvos (dormindo também)
        _loadout(con, row, state, action, arg, out)
        with con:
            _save(con, row, state, now)
        return out
    if action == "assimilar":  # a qualidade de um atributo de um lendário passa para outro, numa transação só (dormindo também)
        with con:
            con.execute("UPDATE pets SET updated_at = updated_at WHERE id = ?", (row["id"],))  # segura a escrita antes de ler de novo
            row, state = _mine(con, user_id, now)
            _assimilate(con, row, state, arg, out, now)
            _save(con, row, state, now)
        return out
    if action in ("vestir", "tirar", "forjar", "desmontar", "estrela", "elevar", "efeito", "trocar_pedra", "cubo"):  # o equipamento: dormindo também se troca
        _gear_act(con, row, state, action, arg, out, now)
        with con:
            _save(con, row, state, now)
        return out
    if action == "trombeta":  # a Trombeta do Desafiante (o prêmio do campeão da Noite da Arena): o chefão de evento para todos, aqui
        from . import petlive, petsessions
        place = state["place"]
        if petgear.mats(con, user_id).get(petnoite.HORN_KEY, 0) < 1:
            raise Limit("Você não tem a Trombeta do Desafiante: ela é o prêmio do campeão da Noite da Arena.")
        try:
            s = petsessions.horn(con, user_id, place, now)
        except petsessions.Invalid as e:
            raise Limit(str(e)) from e
        with con:
            if not petgear.take(con, user_id, petnoite.HORN_KEY, 1, "trombeta"):  # duas abas ao mesmo tempo: a sessão sai, a trombeta fica
                con.execute("DELETE FROM pet_sessions WHERE id = ?", (s["id"],))
                petsessions.refresh(con)
                raise Limit("Você não tem a Trombeta do Desafiante: ela é o prêmio do campeão da Noite da Arena.")
            boss = petdefense.BOSSES[place]
            _event(con, row, "boss", f"{row['name']} tocou a Trombeta do Desafiante {petdefense.IN[place]}, e {petdefense.boss_the(boss)} veio para todos, por uma hora.", now)
        petlive.bump(place)
        return {"pose": "happy", "fx": {"kind": "vestir"},
                "text": f"A trombeta soou {petdefense.IN[place]}: {petdefense.boss_the(boss)} chegou para todos, por uma hora. Se ele cair com você batendo, o seu baú traz um item épico ou melhor."}
    if action == "berrante_rancho":  # o Berrante do rancho (`petshop.RANCH_HORN`: ferreiro 7, um por semana)
        _at_market(row, state, now)
        with con:
            cost = petshop.ranch_horn(con, row, state, now)
            petmetrics.count(con, row["user_id"], "feira", action, 1, cost)
            petgoals.tick(con, row, state, "ferreiro", now)
            _save(con, row, state, now)
        return {"pose": "happy", "fx": {"kind": "vestir"},
                "text": f"Comprado no ferreiro: o {petshop.RANCH_HORN_LABEL}, por {cost} moedas. Ele leva até três moradores do rancho para o chefão do lugar."}
    if action in ("berrante_reforco", "berrante_comando"):
        with con:
            con.execute("UPDATE pets SET updated_at = updated_at WHERE id = ?", (row["id"],))
            row, state = _mine(con, user_id, now)
            _at_market(row, state)
            cost = petshop.buy_horn(con, row, state, action, now)
            petmetrics.count(con, row["user_id"], "feira", action, 1, cost)
            petgoals.tick(con, row, state, "ferreiro", now)
            _save(con, row, state, now)
        return {"pose": "happy", "fx": {"kind": "vestir"},
                "text": f"Comprado no ferreiro: {petshop.HORNS[action][0]}, por {cost} moedas."}
    if action == "ferreiro":  # o equipamento do dia, no ferreiro da feira
        _at_market(row, state, now)
        _smith_buy(con, row, state, arg, now, out)
        petgoals.tick(con, row, state, "ferreiro", now)  # as compras da feira contam nos objetivos (20/12/2026, o dono)
    elif action == "berrante":  # o Berrante de laço do ferreiro (a sugestão #18): chama os amigos de laço no chefão
        _at_market(row, state, now)
        cost = petshop.berrante(con, row, state, now)
        petmetrics.count(con, row["user_id"], "feira", "berrante", 1, cost)
        petgoals.tick(con, row, state, "ferreiro", now)
        out.update(pose="happy", fx={"kind": "vestir"}, text=f"Comprado no ferreiro: o {petshop.BERRANTE_LABEL}, por {cost} moedas. Ele chama os amigos de laço no chefão do lugar.")
    elif action in ("investir", "encomenda", "aposta", "pedra_ferreiro"):  # a feira que cresce (petshop)
        _at_market(row, state, now)
        item_level = _smith_top(con, row, state, now)  # o ferreiro: até o recorde da defesa da conta
        if action == "investir":
            out.update(pose="happy", text=petshop.invest(con, row, state, arg or ""))
        elif action == "pedra_ferreiro":
            cost = petshop.stone(con, row, state, now)
            petmetrics.count(con, row["user_id"], "feira", "pedra", 1, cost)
            petgoals.tick(con, row, state, "ferreiro", now)
            out.update(pose="happy", text=f"Comprada no ferreiro: uma pedra de proteção, por {cost} moedas.")
        else:
            kind, _, options = (arg or "").partition(":")
            gem, _, set_key = options.partition(":")
            worn = _worn_levels(con, row)
            got = (petshop.order(con, row, state, kind, gem or None, item_level, now, set_key or "praca", worn.get(kind)) if action == "encomenda"
                   else petshop.gamble(con, row, state, kind, item_level, now))
            label = petgear.RARITIES[got["rarity"]]["label"].lower()
            petmetrics.count(con, row["user_id"], "feira", f"{action}:{got['rarity']}", 1, got["price"])
            petgoals.tick(con, row, state, "ferreiro", now)  # a encomenda e a aposta
            out.update(pose="happy", fx={"kind": "vestir"},
                       text=(f"{'A encomenda chegou' if action == 'encomenda' else 'A aposta deu'}: {petgear.name(got)} ({label}, nível {got['level']}), "
                             f"por {got['price']} moedas. Está no baú."))
            out["order_item" if action == "encomenda" else "gamble_item"] = petgear.describe(got, _element(row, state)) | _up_mark(got, worn)
            if got["rarity"] == "lendario":
                _event(con, row, "gear", f"A aposta no ferreiro deu um lendário: {petgear.name(got)}!", now)
    elif action == "comprar":
        spec = ITEMS.get(arg or "")
        extra = {k: v for shop in petshop.SHOPS for k, v in petshop.extra_items(con, user_id, shop).items()}  # o que o nível da barraca abre
        if spec is None or not (spec["price"] or arg in extra) or (spec.get("shop") and arg not in extra):
            raise ValueError("Isso não está à venda (ou a barraca ainda não chegou no nível que vende).")
        _at_market(row, state, now)
        cost = extra.get(arg) or spec["price"]
        if arg in petshop.daily_items():  # as comidas de nível alto da quitanda: a rara (3 de cada por dia, 4 no nível 9, cada uma o triplo) e o bolo (um)
            d = petshop.daily(state, _day(now))
            bought, top = d["n"].get(arg, 0), petshop.day_limit(con, user_id, arg)
            if bought >= top:
                raise Limit(f"A quitanda vende {spec['label'].lower()} {'uma vez' if top == 1 else f'{top} vezes'} por dia. Amanhã tem mais.")
            cost *= petshop.day_k(arg, bought)
            daily_buy = (d, bought + 1)
        if arg in ENERGY_ITEMS:  # o pique: poucos por dia, cada um o dobro do anterior
            day = _day(now)
            bought = state.get("boosts") if (state.get("boosts") or {}).get("day") == day else {"day": day, "n": 0}
            if bought["n"] >= BOOST_DAY:
                raise Limit(f"O boticário só vende {BOOST_DAY} energéticos por dia (o guaraná e o açaí juntos). Amanhã tem mais.")
            if arg == "acai" and bought.get("acai", 0) >= petshop.acai_day(petshop.level(con, user_id, "boticario")):
                raise Limit("O boticário já vendeu o açaí de hoje. Amanhã tem mais (e mais um com ele no nível 9).")
            cost = (extra.get(arg) or spec["price"]) * 2 ** bought["n"]
        if arg in MEDS:
            day = _day(now)
            field = _medicine_field(arg)
            meds = state.get(field) or {}
            if meds.get("day") != day:
                meds = {"day": day, "n": 0}
            med_top = petshop.med_day(petshop.level(con, user_id, "boticario"))
            if meds["n"] >= med_top:
                group = "remédios comuns" if arg == "remedio" else "unidades entre remédio forte e tônico"
                more = "" if med_top > MED_DAY else f" No nível {petshop.MED_EXTRA_LEVEL} do boticário, vende mais um."
                raise Limit(f"O boticário só vende {med_top} {group} por dia. Amanhã tem mais.{more}")
            cost *= petshop.med_k(meds["n"])
        if state["coins"] < cost:
            raise ValueError(f"Faltam moedas: {spec['label']} custa {cost}. Elas vêm das pipelines, dos treinos e das lutas.")
        if arg in MEDS:
            state[field] = meds | {"n": meds["n"] + 1}
        if arg in ENERGY_ITEMS:
            state["boosts"] = bought | {"n": bought["n"] + 1} | ({"acai": bought.get("acai", 0) + 1} if arg == "acai" else {})
        if arg in petshop.daily_items():
            daily_buy[0]["n"][arg] = daily_buy[1]
        state["coins"] -= cost
        petgear.flow(con, row["user_id"], "moedas", -cost, "feira_remedio" if arg in MEDS else "feira_energia" if arg in ENERGY_ITEMS else "feira_comida")
        state["items"][arg] = state["items"].get(arg, 0) + 1
        petmetrics.count(con, row["user_id"], "feira", f"compra:{arg}", 1, cost)
        if stall := stall_of(arg):  # a compra conta no objetivo da barraca (a quitanda ou o boticário)
            petgoals.tick(con, row, state, stall, now)
        out.update(text=f"Comprado: 1 {spec['label'].lower()}.", fx={"kind": "comprar", "arg": arg})
    elif action == "elixir":  # os elixires do boticário, um de cada por semana por conta: o do avesso (sem `arg`), o do molde e o do esquecimento
        _at_market(row, state, now)
        key = arg or petshop.ELIXIR
        cost = petshop.elixir(con, row, state, now, key)
        petmetrics.count(con, row["user_id"], "feira", key, 1, cost)
        petgoals.tick(con, row, state, "boticario", now)
        what = {petshop.ELIXIR: "Ele troca de lugar os dois elementos do bichinho.",
                petshop.MOLDE: "Ele redistribui as forças que o bichinho investiu.",
                petshop.ESQUECER: "Ele refaz a árvore de talentos e as escolhas únicas."}[key]
        out.update(pose="happy", fx={"kind": "comprar"},
                   text=f"Comprado no boticário: um {petshop.POTIONS[key][0]}, por {cost} moedas. {what}")
    elif action == "bau":  # o baú maior do ateliê (nível 3: 80 lugares; 5: 100; 7: 120; 9: 140), uma vez por conta
        _at_market(row, state, now)
        try:
            size = int(arg or 0)
        except ValueError:
            raise ValueError("Escolha o baú.") from None
        cost = petshop.buy_chest(con, row, state, size)
        petmetrics.count(con, row["user_id"], "feira", f"bau:{size}", 1, cost)
        out.update(pose="happy", text=f"Comprado no ateliê: o baú de {size} lugares, por {cost} moedas. Ele já guarda tudo.")
    elif action == "vender":  # a quitanda compra de volta a comida dela, pelo preço mostrado na feira
        _at_market(row, state, now)
        label, got = petshop.sell(con, row, state, arg or "")
        petmetrics.count(con, row["user_id"], "feira", f"venda:{arg}", 1, got)
        out.update(text=f"Vendido para a quitanda: 1 {label.lower()}, por {got} moedas.")
    elif action == "acordar":
        if not asleep(state, now):
            raise ValueError(f"{name} já está acordado.")
        state["sleep_until"] = 0.0
        from . import petlive
        petlive.join(con, row, state, state["place"], now)
        out.update(text=f"{name} acordou.", fx={"kind": "acordar"})
    elif asleep(state, now):
        raise ValueError(f"{name} está dormindo. Acorde-o ou espere ele acordar sozinho.")
    elif action == "comer" and arg == "nectar":  # o néctar sai da conta, não da sacola
        if not petgear.take(con, row["user_id"], "nectar", 1):
            raise ValueError("Acabou o néctar. Ele vem das pipelines com carta rara, dos chefões de cem em cem níveis da defesa e da liga.")
        state["items"]["nectar"] = 1
        try:
            _eat(row, state, "nectar", now, out)
        except ValueError:
            petgear.give(con, row["user_id"], "nectar", 1)
            raise
        finally:
            state["items"].pop("nectar", None)
    elif action == "comer":
        _eat(row, state, arg or "racao", now, out)
    elif action == "carinho":
        _pet(row, state, arg or "cafune", now, out)
    elif action == "bronca":
        _scold(row, state, arg or "voz", now, out)
    elif action == "brincar":
        _play(row, state, arg or "bola", now, out)
    elif action == "descansar":
        if petnoite.holding(state, now):
            raise ValueError(petnoite.held_text(name, state))
        from . import petlive
        petlive.leave(con, row, state["place"], now)
        state["sleep_until"] = now + NAP
        out.update(pose="sleep", text=f"{name} foi dormir.", fx={"kind": "dormir"})
    elif action == "ir":
        place = PLACES.get(arg or "")
        if place is None:
            raise ValueError("Esse lugar não existe.")
        if arg == state["place"]:
            raise ValueError(f"{name} já está lá.")
        visit = locked_for(state, arg) and petdefense.event_open(con, arg, now)  # o chefão de evento abre a fronteira enquanto está lá
        if locked_for(state, arg) and not visit:
            raise ValueError(f"{place['label']} abre no nível {place['min']}: {name} está no {level_of(state['xp'])}. "
                             "O caminho, na ficha, mostra o que vem antes.")
        balk = personality(row["seed"], state)["teimoso"] * will(state)
        if balk and _rng(row, state).random() < .25 * balk:  # o teimoso, crescido, às vezes empaca
            out.update(pose="angry", fx={"kind": "teima"}, text=f"{name} empacou e não quis ir: ele é teimoso. Um carinho antes ajuda.")
        else:
            here = state["place"]
            pethora.manual(state, now)  # na Hora dos Chefes, quem manda com a mão tira a rota
            _travel(con, row, state, arg, now)
            out.update(pose="walk", fx={"kind": "ir", "arg": arg}, text=f"{name} voltou para o rancho." if arg == "rancho" else
                       f"{name} foi para {_to(arg)}.")
            if visit and (rv := petreunion.live(con, arg, now)):  # a Reunião dos Filhos: a visita vai até os três caírem
                state["visit"] = {"place": arg, "slot": rv["slots"][0], "slots": rv["slots"], "until": rv["end"], "from": here}
                out["text"] = (f"{name} foi para {_to(arg)} na Reunião dos Filhos: a fronteira abre para ele até os três caírem ou irem "
                               f"embora, e aí ele volta para {_to(here)}.")
            elif visit:
                boss = petdefense.boss_here(now, arg)
                state["visit"] = {"place": arg, "slot": boss["slot"], "until": boss["end"], "from": here}
                out["text"] = (f"{name} foi para {_to(arg)} na visita {petdefense.boss_the(boss, before='de')}: a fronteira abre para ele até o "
                               f"chefão cair ou ir embora, e aí ele volta para {_to(here)}.")
            elif place.get("region") and arg not in state.setdefault("found", []):  # a primeira vez num lugar da fronteira
                state["found"].append(arg)
                state["xp"] += DISCOVER_XP
                out["text"] = f"{name} chegou {_at(arg)} pela primeira vez: +{DISCOVER_XP} de experiência pela descoberta."
                _event(con, row, "found", f"{name} descobriu {_to(arg)}.", now)
    else:
        raise ValueError("Esse cuidado não existe.")
    out["learned"] = _changed(learned0, state["learned"])
    shown = _shown(state, out, now)
    petbond.note_care(state, action, arg or {"comer": "racao", "carinho": "cafune"}.get(action), now, on_time=need,
                      sick=state["health"] < 30)  # o Vínculo: o cuidado do dia, e se foi na hora
    with con:
        if action in ("comer", "carinho", "bronca", "brincar"):
            petgoals.tick(con, row, state, "cuidado", now)
        _grow(con, row, state, before, now)
        _save(con, row, state, now)
    if shown:
        _scene_bump(state["place"])
    if action == "ir" and state["place"] == ARENA:  # chegou na arena: se já tem com quem lutar, a rodada sai agora
        with con:  # um lutador por conta: o morador que estava lá volta para o rancho
            for r in petranch.residents(con, user_id):
                if json.loads(r["state"]).get("arena_post"):
                    arena_post(con, user_id, "voltar", r["id"], now, displaced_by=name)
        fought = arena_round(con, now)
        if fought:
            out["round"] = fought[-1]
    return out


def _changed(before: dict[str, float], after: dict[str, float], top: int = 2) -> list[dict]:
    """As ligações da rede que o cuidado mexeu (as que mais mudaram), para a página dizer o que mudou na cabeça dele."""
    diff = {k: after.get(k, 0.0) - before.get(k, 0.0) for k in set(before) | set(after) if ">" in k}
    rows = sorted((kv for kv in diff.items() if abs(kv[1]) >= .005), key=lambda kv: -abs(kv[1]))[:top]
    return [{"from": petbrain.LABELS[k.split(">")[0]], "to": petbrain.LABELS[k.split(">")[1]], "up": v > 0} for k, v in rows]


# --- a personalidade agindo sozinha -----------------------------------------------------------------

def autonomy(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """O que a personalidade faz por conta própria desde a última conta, hora a hora (até `WILL_SLOTS` horas): o guloso
    come da sacola, o dorminhoco cochila, o curioso e o arisco saem do lugar, o sensível volta para casa, o carinhoso faz
    carinho em quem encontra, o disciplinado treina sozinho. Nada no filhote; do jovem em diante, mais forte no adulto
    (`will`). Cada hora tem a sua sorte (a semente e a hora), então a conta não muda se for refeita. Grava no diário (e
    avisa o dono quando ele sai do lugar); o estado, quem chama grava. Devolve se algo aconteceu."""
    start = state.get("will_at")
    state["will_at"] = now
    if start is None:  # a primeira conta só marca de onde contar (e precisa ser gravada)
        return True
    if state.get("trip"):  # longe, na expedição: nada acontece aqui
        return False
    if petnoite.holding(state, now):  # na Noite da Arena, o escalado só luta: nem sai, nem cochila
        return False
    if state["dead"]:
        return False
    first, last = int(start // WILL_STEP) + 1, int(now // WILL_STEP)
    first = max(first, last - WILL_SLOTS + 1)
    w = will(state)
    if w <= 0 or first > last:
        return False
    name, changed = row["name"], False
    roam = petlean.defense(state)["roam"]  # o jeito (`petlean.DEFENSE`): o Inquieto larga o lugar à toa, o Leal fica
    for slot in range(first, last + 1):
        t = slot * WILL_STEP
        if asleep(state, t):
            continue
        rng = random.Random(f"{row['seed']}:vontade:{slot}")
        p = personality(row["seed"], state)
        place = state["place"]
        roll = rng.random()
        # o guloso com fome come sozinho o que mais gosta (o muito guloso não poupa nem a rara)
        if state["food"] < 35 and roll < .5 * p["guloso"] * w:
            have = [k for k, n in state["items"].items() if n > 0 and k in ITEMS and k not in MEDS and k not in ENERGY_ITEMS
                    and not ITEMS[k].get("days")  # o que dá dia de vida, ele não come sozinho
                    and (not ITEMS[k].get("rarity") or p["guloso"] >= .7)]
            if have:
                pick = max(have, key=lambda k: (taste(row["seed"], row["element"], k), k))
                out: dict = {}
                _eat(row, state, pick, t, out)
                _event(con, row, "will", f"{name} comeu sozinho: {out['text'][len(name) + 1:]} Ele é guloso.", t)
                petbond.note_alone(state, t)  # o Vínculo: a Autonomia conta o que ele fez sozinho
                changed = True
                continue
        roll = rng.random()
        if state["energy"] < 30 and roll < .6 * p["dorminhoco"] * w:  # o dorminhoco cansado cochila onde estiver
            state["sleep_until"] = t + NAP / 2
            _event(con, row, "will", f"{name} cochilou sozinho: ele é dorminhoco.", t)
            petbond.note_alone(state, t)  # o Vínculo: a Autonomia conta o que ele fez sozinho
            changed = True
            continue
        roll = rng.random()
        sky = weather(place, t)
        hates = (state.get("birth") or {}).get("hates") == sky  # o tempo que ele detesta, de nascença
        loves = (state.get("birth") or {}).get("likes") == sky
        if place != "rancho" and hates and not petdefense.holding(con, row["user_id"], place, now) \
                and state["joy"] >= 30 and roll < .2 * w * roam:  # o tempo que ele detesta o manda para casa
            _travel(con, row, state, "rancho", t)
            text = f"{name} voltou sozinho para o rancho: ele detesta {WEATHERS[sky].lower()}."
            _event(con, row, "will", text, t)
            notify.add(con, row["user_id"], "pet", text, link="#/inicio/bichinho")
            petbond.note_alone(state, t)
            changed = True
            continue
        nerve = petidentity.axis(state, row["seed"], "coragem")
        if place != "rancho" and nerve < 0 and petlean.is_night(t) and not petdefense.holding(con, row["user_id"], place, now) \
                and state["joy"] >= 30 and roll < .15 * -nerve * w * roam:  # o cauteloso volta para casa quando anoitece
            _travel(con, row, state, "rancho", t)
            text = f"{name} voltou sozinho para o rancho: anoiteceu e ele é cauteloso."
            _event(con, row, "will", text, t)
            notify.add(con, row["user_id"], "pet", text, link="#/inicio/bichinho")
            petbond.note_alone(state, t)
            changed = True
            continue
        if place != "rancho" and (state["joy"] < 30 or petdefense.holding(con, row["user_id"], place, now)) \
                and roll < .3 * p["sensivel"] * w * roam:  # o sensível volta para casa (o jeito: quem larga o posto à toa volta mais)
            _travel(con, row, state, "rancho", t)
            text = f"{name} voltou sozinho para o rancho: ele é sensível e {'estava triste' if state['joy'] < 30 else 'a defesa ia mal'}."
            _event(con, row, "will", text, t)
            notify.add(con, row["user_id"], "pet", text, link="#/inicio/bichinho")
            petbond.note_alone(state, t)  # o Vínculo: a Autonomia conta o que ele fez sozinho
            changed = True
            continue
        roll = rng.random()
        wander = (.12 * p["curioso"] + .1 * p["arisco"] + (.06 if state["joy"] < 40 else 0)) * w * (0 if p["sereno"] else 1) * roam \
            * (.5 if loves else 1.0) * petlean.night_roam(state, t)  # no tempo que ele adora, ele fica; a hora pesa pelos eixos
        if state["energy"] >= WANDER_ENERGY and roll < wander:  # o curioso e o arisco saem sozinhos do lugar (cansado, não)
            options = [k for k in PLACES if k != place and not locked_for(state, k)]
            home = next((k for k, v in PLACES.items() if v.get("element") == row["element"]), None)
            dest = rng.choices(options, [3 if k == home else 2 if k == TRAIN_PLACE and p["disciplinado"] else 1.5 if k == "praca" else 1
                                         for k in options])[0]
            was = place
            _travel(con, row, state, dest, t)
            why = "é curioso" if p["curioso"] >= p["arisco"] else "é arisco"
            text = f"{name} saiu sozinho {_from(was)} e foi para {_to(dest)}: ele {why}."
            _event(con, row, "will", text, t)
            notify.add(con, row["user_id"], "pet", text, link="#/inicio/bichinho?aba=lugares")
            petbond.note_alone(state, t)  # o Vínculo: a Autonomia conta o que ele fez sozinho
            changed = True
            continue
        roll = rng.random()
        if place != "rancho" and roll < .3 * p["carinhoso"] * w:  # o carinhoso faz carinho em quem está no lugar
            if _auto_cheer(con, row, state, t, rng):
                petbond.note_alone(state, t)  # o Vínculo: a Autonomia conta o que ele fez sozinho
                changed = True
                continue
        roll = rng.random()
        if place != "rancho" and _auto_gift(con, row, state, t, roll, w):  # o presente ao amigo que ele encontra
            petbond.note_alone(state, t)
            changed = True
            continue
        roll = rng.random()
        if place != "rancho" and _auto_duel(con, row, state, t, roll, w):  # e o desafio ao rival
            petbond.note_alone(state, t)
            changed = True
            continue
        roll = rng.random()
        if p["disciplinado"] and roll < .35 * w:  # o disciplinado treina sozinho a força do talento dele
            talent = aptitude(row["seed"], state.get("rarity", "comum"))
            stat = max(STATS, key=lambda s_: (talent[s_], s_))
            camp = place == TRAIN_PLACE  # no campo, a prática rende o dobro
            state["skill"][stat] = round(min(1.0, state["skill"][stat] + (.02 if camp else .01)), 3)
            state["trained"][stat] = round(state["trained"][stat] + (.4 if camp else .2), 2)
            _event(con, row, "will", f"{name} treinou {STAT_LABELS[stat].lower()} sozinho{' no campo' if camp else ''}: ele é disciplinado.", t,
                   ref=f"pratica:{_day(t)}")
            petbond.note_alone(state, t)  # o Vínculo: a Autonomia conta o que ele fez sozinho
            changed = True
    return changed


def _auto_cheer(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float, rng: random.Random) -> bool:
    """O carinho por conta dele num bichinho do mesmo lugar, de uma conta que o dono pode ver (um por dia em cada um, como
    o do dono). O outro bichinho fica mais alegre e o dono dele recebe o aviso; o daqui ganha alegria e uma moeda."""
    user = auth.get_user(con, row["user_id"])
    if user is None:
        return False
    ids = feed.visible(con, user) - {user.id}
    if not ids:
        return False
    found = [r for r in con.execute(f"SELECT * FROM pets WHERE {LIVE} AND place = ? AND user_id IN ({','.join('?' * len(ids))})",
                                    (state["place"], *ids)).fetchall()]
    rng.shuffle(found)
    for other in found:
        theirs = _open(other, now)
        if theirs["dead"] or _cheered(con, other["id"], user.id, now):
            continue
        if not _event(con, other, "visit", f"{row['name']} (de @{user.handle or user.name}) fez carinho em {other['name']} sozinho.", now,
                      f"{user.id}:{_day(now)}"):
            continue
        theirs["joy"] = _clamp(theirs["joy"] + 6)
        _stim(theirs, "visita", .8, now)
        _save(con, other, theirs, now)
        notify.add(con, other["user_id"], "pet", f"{row['name']} fez carinho em {other['name']} por conta própria.", link="#/inicio/bichinho")
        state["joy"] = _clamp(state["joy"] + 3)
        state["coins"] += 1
        petgear.flow(con, row["user_id"], "moedas", 1, "carinho")
        _event(con, row, "will", f"{row['name']} fez carinho em {other['name']} sozinho: ele é carinhoso.", now)
        return True
    return False



# As relações agindo sozinhas (20/12/2026, o dono: "Essa relação pode fazer ele dar presentes sozinho sem você pedir, ele
# escolhe um e dá quando vê o outro, 1 ao dia, igual à ação que o jogador pode fazer, mas ele faz sozinho; e o rival pode
# chamar para o 1x1, que é a batalha que o jogador pode fazer também"). As mesmas ações do dono, com as mesmas regras (o
# presente de cada dia em cada um, os desafios do dia da conta, a régua da saúde, só contas que o dono pode ver), e cada
# uma no máximo uma vez por dia por conta própria. O que decide é a Paixão (`petmoments.passions`, já viva: a amizade
# esfria sem convívio, a rivalidade vencida vira respeito) e o jeito, nunca um bônus: o Laço alto dá presente mais vezes, o
# Orgulho e a Coragem altos chamam o rival mais vezes. O ousado chama até o rival mais forte e apanha mais; o cauteloso só
# chama quem ele aguenta (`DUEL_CARE`).
GIFT_CHANCE = .3  # por hora acordado no mesmo lugar, com a amizade no máximo e o Laço no meio
GIFT_AT = 6.0  # a amizade a partir de quanto ele presenteia (o laço de Parceiros, `BOND_STEPS[0]`)
DUEL_CHANCE = .25  # por hora acordado no mesmo lugar, com a rivalidade no máximo e o Orgulho e a Coragem no meio
DUEL_AT = 8.0  # a rivalidade a partir de quanto ele chama (duas derrotas a mais que vitórias)
DUEL_CARE = 1.3  # o cauteloso (Coragem < 0) não chama o rival com força acima de tanto a dele


def _met(con: sqlite3.Connection, row: sqlite3.Row, state: dict, ties: dict, kind: str, at_least: float,
         now: float) -> list[tuple[float, sqlite3.Row, dict]]:
    """Os bichinhos com essa Paixão (`kind`) forte que estão agora no mesmo lugar, acordados, de contas que o dono pode
    ver: (a Paixão, a linha, o estado), a mais forte antes."""
    user = auth.get_user(con, row["user_id"])
    if user is None:
        return []
    strong = {who: p["v"] for who, p in petmoments.passions(state, now).items() if p["kind"] == kind and p["v"] >= at_least}
    ids = [int(k) for k, tie in ties.items() if tie.get("name") in strong and k.isdigit()]
    seen = feed.visible(con, user) - {user.id}
    if not ids or not seen:
        return []
    found = []
    for other in con.execute(f"SELECT * FROM pets WHERE {LIVE} AND place = ? AND id IN ({','.join('?' * len(ids))})",
                             (state["place"], *ids)).fetchall():
        if other["user_id"] not in seen:
            continue
        theirs = _open(other, now)
        if theirs["dead"] or theirs.get("trip") or asleep(theirs, now):
            continue
        found.append((strong[ties[str(other["id"])]["name"]], other, theirs))
    return sorted(found, key=lambda f: (-f[0], f[1]["id"]))


def _auto_gift(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float, roll: float, w: float) -> bool:
    """O presente por conta dele ao amigo que ele encontra: uma comida da sacola, a que o amigo mais gosta (comum: a rara
    e a que dá dia de vida ficam para o dono decidir). O amigo come na hora, como no presente do dono, e conta como o
    presente do dia da conta para ele. Uma vez por dia."""
    if con.execute("SELECT 1 FROM pet_events WHERE pet_id = ? AND kind = 'will' AND ref = ?", (row["id"], f"presente:{_day(now)}")).fetchone():
        return False
    have = [k for k, n in state["items"].items() if n > 0 and k in ITEMS and k != "racao" and k not in MEDS
            and not ITEMS[k].get("rarity") and not ITEMS[k].get("days")]
    if not have:
        return False
    laco = petidentity.axis(state, row["seed"], "laco")
    for v, other, theirs in _met(con, row, state, state.get("bonds") or {}, "amizade", GIFT_AT, now):
        if roll >= GIFT_CHANCE * min(1.0, v / petmoments.PASSION_MAX) * (1 + .6 * laco) * w:
            return False  # a sorte desta hora é uma só: com o amigo mais querido, ou nada
        ref = f"{row['user_id']}:{_day(now)}"
        if con.execute("SELECT 1 FROM pet_events WHERE pet_id = ? AND kind = 'gift' AND ref = ?", (other["id"], ref)).fetchone():
            continue  # o dono já deu o presente de hoje para ele
        key = max(have, key=lambda k: (taste(other["seed"], other["element"], k), k))
        label = ITEMS[key]["label"].lower()
        out: dict = {}
        before = stage_of(theirs["xp"])[0]
        theirs["items"][key] = theirs["items"].get(key, 0) + 1
        _eat(other, theirs, key, now, out)
        state["items"][key] -= 1
        petgoals.tick(con, other, theirs, "cuidado", now)
        _grow(con, other, theirs, before, now)
        _event(con, other, "gift", f"{row['name']} deu {label} para {other['name']} sozinho. {out['text']}", now, ref)
        _stim(theirs, "novidade", .5, now)
        _save(con, other, theirs, now)
        tie = state.setdefault("bonds", {}).get(str(other["id"]))
        if tie:
            tie["seen"] = round(now)  # o convívio: a amizade esquenta (`petmoments.passions`)
        _event(con, row, "will", f"{row['name']} deu {label} para {other['name']} sozinho: são amigos.", now, f"presente:{_day(now)}")
        notify.add(con, other["user_id"], "pet", f"{row['name']} deu {label} para {other['name']} por conta própria. {out['text']}",
                   link="#/inicio/bichinho")
        return True
    return False


def _power(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> float:
    """A força que ele vê no outro: as forças da luta (com a árvore de talentos) e o que os itens somam, como na ficha."""
    stats = pettalents.stats(state)
    item = petgear.worn(con, row["id"])
    extra = petgear.bonus(item, stats) if item else {}
    return float(sum(stats[s] + extra.get(s, 0) for s in STATS))


def _auto_duel(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float, roll: float, w: float) -> bool:
    """O desafio por conta dele ao rival que ele encontra: o mesmo 1x1 do dono (`_duel`), com as mesmas regras
    (`_fight_block`: a saúde, os desafios do dia da conta). Uma vez por dia. O cauteloso não chama quem é bem mais forte."""
    if con.execute("SELECT 1 FROM pet_events WHERE pet_id = ? AND kind = 'will' AND ref = ?", (row["id"], f"desafio:{_day(now)}")).fetchone():
        return False
    pride, nerve = (petidentity.axis(state, row["seed"], k) for k in ("orgulho", "coragem"))
    for v, other, theirs in _met(con, row, state, state.get("rivals") or {}, "rivalidade", DUEL_AT, now):
        day = 0.0 if petlean.is_night(now) else .5 * pride  # de dia, com gente olhando, o Orgulho pesa o dobro
        if roll >= DUEL_CHANCE * min(1.0, v / petmoments.PASSION_MAX) * max(0.0, 1 + .5 * pride + day + .5 * nerve) * w:
            return False
        if _fight_block(con, row, state, other, theirs, now):
            continue
        if nerve < 0 and _power(con, other, theirs, now) > DUEL_CARE * _power(con, row, state, now):
            continue  # o cauteloso mede o perigo
        user = auth.get_user(con, row["user_id"])
        who = f"@{user.handle}" if user and user.handle else ((user.name if user else None) or "alguém")
        _duel(con, row, state, other, theirs, now, who, alone=True)
        _event(con, row, "will", f"{row['name']} chamou {other['name']} para o desafio sozinho: são rivais.", now, f"desafio:{_day(now)}")
        return True
    return False

# --- treinar --------------------------------------------------------------------------------------

def _ease(state: dict, stat: str, focus: float, now: float) -> float:
    """O quão fácil sai o mini jogo, de 0 a 1: a prática dessa força, a força em si, o foco da rede e o cansaço."""
    tired = _clamp(1 - state["energy"] / 70, 0, 1)
    plan = .1 * (petlean._axes(state) or {}).get("disciplina", 0.0) if not petlean.is_night(now) else 0.0  # de dia, o metódico treina melhor
    return round(_clamp(.15 + .5 * state["skill"][stat] + .2 * min(1.0, state["stats"][stat] / 300) + .15 * focus - .15 * tired + plan, 0, 1), 2)


def train(con: sqlite3.Connection, user_id: int, stat: str | None, solo: bool = False, now: float | None = None) -> dict:
    """Manda treinar uma força. A rede dele decide: se teima, acabou (uma bronca agora ensina); se obedece, devolve o
    mini jogo dessa força (`game`), que a página joga e termina em `train_finish`. `solo`: sem jogo, a nota sai do foco."""
    now = _ts(now)
    row, state = _mine(con, user_id, now)
    name = row["name"]
    if stat not in STATS:
        raise ValueError("Escolha o que treinar.")
    if state.get("trip"):
        raise ValueError(f"{name} está na expedição. Treine quando ele voltar.")
    if asleep(state, now):
        raise ValueError(f"{name} está dormindo. Acorde-o ou espere ele acordar sozinho.")
    if state["energy"] < TRAIN_ENERGY:
        raise ValueError(f"{name} está sem energia para treinar. {_rest_hint(state)}")
    went = ""  # desde 03/12/2026 (o dono) o treino é onde ele está: não vai mais ao campo (o campo só rende a mais, com amigos e à toa)
    activity = _brain(row, state, senses(state, now, comando=1.0), state["n"] + 1, where="treino", group=petbrain.DECIDE)
    did = activity.winner(petbrain.DECIDE) or "teima"
    rng = _rng(row, state)
    trace = petbrain.trace(activity, did)
    out: dict = {"did": did, "brain": _monitor(activity, petbrain.DECIDE), "gain": 0, "went": False}
    if did == "teima":
        state["last"] = {"at": now, "stat": stat, "did": did, "trace": trace, "judged": False}
        state["game"] = None
        state["energy"] = _clamp(state["energy"] - 6)
        petmetrics.energy(row["user_id"], "treino_curto", 6)
        state["joy"] = _clamp(state["joy"] + 2)
        out.update(pose="angry", text=f"{name} teimou e não treinou. Uma bronca agora ensina.", fx={"kind": "teima"})
    else:
        swap = None
        balk = personality(row["seed"], state)["teimoso"] * will(state)
        if balk and rng.random() < .4 * balk:  # obedece, mas do jeito dele: treina a força em que tem mais talento
            talent = aptitude(row["seed"], state.get("rarity", "comum"))
            swap = max((s_ for s_ in STATS if s_ != stat), key=lambda s_: (talent[s_], s_))
            out["swap"] = {"asked": stat, "asked_label": STAT_LABELS[stat], "stat": swap, "label": STAT_LABELS[swap]}
            stat = swap
        focus = activity.level("foco")
        state["energy"] = _clamp(state["energy"] - 18)
        petmetrics.energy(row["user_id"], "treino", 18)
        state["food"] = _clamp(state["food"] - 8)
        state["game"] = {"token": secrets.token_hex(8), "stat": stat, "at": now, "trace": trace, "focus": round(focus, 3),
                         "ease": _ease(state, stat, focus, now)}
        petbond.note_care(state, "treino", "sozinho" if solo else "jogo", now)  # o Vínculo: o treino do dia, e de que jeito
        if solo:
            with con:
                _save(con, row, state, now)
            score = _clamp(.3 + .5 * focus + .2 * state["skill"][stat] + rng.uniform(-.1, .1), 0, .85)
            done = train_finish(con, user_id, state["game"]["token"], score, now) | {"did": did, "brain": out["brain"], "went": False}
            if swap:
                done["text"] = f"Ele é teimoso: foi treinar {STAT_LABELS[swap].lower()} em vez de {out['swap']['asked_label'].lower()}. " + done["text"]
                done["swap"] = out["swap"]
            return done
        game = GAMES[stat]
        out.update(pose="watch", text=((f"{name} obedeceu, mas do jeito dele: foi treinar {STAT_LABELS[stat].lower()} em vez de "
                                               f"{out['swap']['asked_label'].lower()}. Ele é teimoso. Agora é com você: {game['label']}.") if swap else
                                              f"{name} obedeceu. Agora é com você: {game['label']}."),
                   game={"stat": stat, "stat_label": STAT_LABELS[stat], "key": game["key"], "label": game["label"], "how": game["how"],
                         "ease": state["game"]["ease"], "token": state["game"]["token"], "seed": rng.randrange(2 ** 31)})
    shown = _shown(state, out, now)  # a teima (o treino que sai vai no `train_finish`)
    with con:
        _save(con, row, state, now)
    if shown:
        _scene_bump(state["place"])
    return out


def talent_values(con: sqlite3.Connection, user_id: int, now: float | None = None) -> dict:
    """O valor de verdade de cada talento do bichinho ativo (a entrega 1 da revisão dos talentos, 15/12/2026): a Ficha com e sem
    os graus dele e com o próximo grau, no campo de treino, como a Ficha da página (`petarena.talent_values`). Só leitura: não
    gasta nada nem mexe nele."""
    now = _ts(now)
    row, state = _mine(con, user_id, now)
    return {"pet": row["id"]} | petarena.talent_values(row, state, petgear.worn(con, row["id"]), now, row["element"], TRAIN_PLACE)


def behavior(con: sqlite3.Connection, user_id: int, pet_id: int | None = None, now: float | None = None) -> dict:
    """O comportamento à vista (a etapa 1 da Rede Neural v2, `petbehavior`): o que pesa nas decisões em cada lugar, a sonda
    da rede dele (o gêmeo neutro, a natureza e o agora), as decisões de luta e o ensino dos últimos dias. Do ativo ou, com
    `pet_id`, de outro bichinho da conta (o rancho, a reserva, o salão), para comparar. Só leitura: não gasta nada nem mexe
    nele."""
    now = _ts(now)
    if pet_id is None:
        row, state = _mine(con, user_id, now)
    else:
        row = con.execute("SELECT * FROM pets WHERE id = ? AND user_id = ?", (pet_id, user_id)).fetchone()
        if row is None:
            raise LookupError("Esse bichinho não é da sua conta.")
        state = _stored(row, now)
    stage = stage_of(state["xp"])
    return {"pet": row["id"], "name": row["name"], "element": row["element"], "stage": stage[0], "stage_label": stage[1],
            "will": will(state)} | petbehavior.view(row["seed"], ELEMENTS[row["element"]]["tune"], state, now,
                                                  petidentity.temper(state, row["seed"]))


def spar(con: sqlite3.Connection, user_id: int, mode: str, now: float | None = None) -> dict:
    """Validar o ataque ou a defesa com o treinador do campo (19/11/2026, pedido do dono; a luta e a medida em
    `petarena.spar`). Ele fica onde está (desde 03/12/2026, o dono: não vai mais ao campo), e a
    rodada não gasta nem rende nada: não cansa, não dá experiência e a rede não aprende. Cada rodada é outra amostra.
    Devolve a reprise, a medida de segundo em segundo, a ficha e os dois lutadores para o desenho."""
    now = _ts(now)
    row, state = _mine(con, user_id, now)
    name = row["name"]
    if mode not in petarena.SPAR:
        raise ValueError("Escolha o que validar: o ataque ou a defesa.")
    if state.get("trip"):
        raise ValueError(f"{name} está na expedição. Valide quando ele voltar.")
    if asleep(state, now):
        raise ValueError(f"{name} está dormindo. Acorde-o ou espere ele acordar sozinho.")
    went = False  # desde 03/12/2026 (o dono) ele valida onde está: não vai mais ao campo
    items = petgear.worn(con, row["id"])
    out = petarena.spar(row, state, items, now, mode, int(now * 1000) & 0x7FFFFFFF)
    poses = ("idle", "walk", "attack", "guard", "hurt", "happy", "sad")
    out["fighters"] = [{"name": name, "element": row["element"], "element_label": ELEMENTS[row["element"]]["label"],
                        "power_label": petpower.power(row["element"])["label"], "sprite": _sprite(row, state, poses, items), "side": 0},
                       {"name": "Professor Apito", "element": "neutro", "element_label": ELEMENTS["neutro"]["label"],
                        "power_label": petpower.power("neutro")["label"], "figure": "treinador", "endless": True, "side": 1}]
    out.update(went=went, place=TRAIN_PLACE, place_label=PLACES[TRAIN_PLACE]["label"], name=name,
               text="")
    return out


def train_finish(con: sqlite3.Connection, user_id: int, token: str, score: float, now: float | None = None) -> dict:
    """O fim do mini jogo: a nota (0 a 1) decide o quanto a força sobe. Completar (nota a partir de `GAME_DONE`) rende
    mais, deixa o próximo jogo mais fácil e reforça na rede o que o levou a obedecer; falhar feio a enfraquece."""
    now = _ts(now)
    row, state = _mine(con, user_id, now)
    name, game = row["name"], state["game"]
    if not game or game["token"] != token or now - game["at"] > GAME_TIME:
        raise ValueError("Esse treino já passou. Comece outro.")
    try:
        score = _clamp(float(score), 0, 1)
    except (TypeError, ValueError):
        raise ValueError("A nota do treino não veio.") from None
    stat, done, before = game["stat"], score >= GAME_DONE, stage_of(state["xp"])[0]
    first, second = lead(row, state)
    element, second = ELEMENTS[first], (ELEMENTS[second] if second else None)
    pull = PULL if element["pull"] == stat else DAMP if element["damp"] == stat else PULL2 if second and second["pull"] == stat else 1.0
    rng = _rng(row, state)
    mates = [m["name"] for m in company(con, row, state, now)][:TOGETHER_MAX] if state["place"] == TRAIN_PLACE else []
    together = 1 + TOGETHER_K * len(mates)  # treinar junto rende mais
    gain = _gain(state, stat, 6 * train_yield(state["xp"]) * aptitude(row["seed"], state.get("rarity", "comum"))[stat] * pull * (.25 + score)
                 * together * rng.uniform(.9, 1.1))
    state["skill"][stat] = round(min(1.0, state["skill"][stat] + (.06 if done else .02)), 3)
    state["trained"][stat] = round(state["trained"][stat] + .5 + score, 2)
    state["xp"] += XP["treino"] if done else XP["treino_meio"]
    state["last"] = {"at": now, "stat": stat, "did": "obedece", "trace": game["trace"], "judged": False}
    state["game"] = None
    what = STAT_LABELS[stat].lower()
    out: dict = {"did": "obedece", "brain": None, "gain": gain, "score": round(score, 2), "done": done,
                 "fx": {"kind": "treino", "done": done, "stat": stat}, "together": mates}
    if done:
        coins = round(1 + 3 * score)
        state["coins"] += coins
        petgear.flow(con, user_id, "moedas", coins, "treino")
        state["joy"] = _clamp(state["joy"] + 4)
        state["respect"] = _clamp(state["respect"] + 1)
        _learn(row, state, "minijogo", game["trace"], .35 * score, now, "obedece")
        out.update(pose="happy", coins=coins,
                   text=f"{name} completou o treino: +{gain} de {what} e {coins} moedas. Um elogio agora ensina.")
    elif score < GAME_FAIL:
        state["joy"] = _clamp(state["joy"] - 4)
        _learn(row, state, "minijogo", game["trace"], -.25, now, "obedece")
        _stim(state, "falha", .5, now)
        out.update(pose="sad", text=f"O treino não deu certo: só +{gain} de {what}, e {name} ficou frustrado.")
    else:
        out.update(pose="attack", text=f"{name} treinou pela metade: +{gain} de {what}. Um elogio agora ensina.")
    if mates:
        out["text"] += f" Treinou junto de {_names(mates)}: +{round((together - 1) * 100)}%."
    shown = _shown(state, out, now)
    with con:
        petgoals.tick(con, row, state, "treino", now)
        _grow(con, row, state, before, now)
        _save(con, row, state, now)
    if shown:
        _scene_bump(state["place"])
    return out


# --- os outros bichinhos --------------------------------------------------------------------------

def _visible(con: sqlite3.Connection, user: auth.User, pet_id: int, now: float) -> tuple[sqlite3.Row, dict]:
    """O bichinho vivo de outra conta que a pessoa pode ver. O que ela não pode ver não existe (404)."""
    row = con.execute("SELECT * FROM pets WHERE id = ? AND retired_at IS NULL AND stash IS NULL", (pet_id,)).fetchone()
    state = _open(row, now) if row else None
    if row is None or state["dead"] or row["user_id"] == user.id or row["user_id"] not in feed.visible(con, user):
        raise LookupError("Esse bichinho não está ao seu alcance.")
    return row, state


def chest(con: sqlite3.Connection, user_id: int, now: float | None = None) -> dict:
    """O baú de equipamentos da conta: primeiro o que o bichinho usa, depois os mais fortes para ele."""
    stamp = _ts(now)
    found = _living(con, user_id, stamp)
    row, state = found if found else (None, None)
    worn = [i["id"] for i in petgear.worn(con, row["id"])] if row else []
    element = row["element"] if row else None
    items = []
    for i in petgear.items(con, user_id):  # cada item com o elevar de agora (o combustível que o baú tem para ele)
        fuel = petgear.fuel(con, user_id, i)
        items.append(petgear.describe(i, element) | {"elevate": petgear.elevate_info(i, fuel) if fuel else None,
                                                     "cube": petgear.cube_info(con, user_id, i),
                                                     "assimilate": petgear.assimilate_options(con, user_id, i)})
    items.sort(key=lambda i: (i["id"] not in worn, -i["power"], -i["level"], i["id"]))
    wearers = ([{"id": row["id"], "name": row["name"], "active": True, "worn": worn, "color": _color(row, state)}] if row else []) + [
        {"id": r["id"], "name": r["name"], "active": False, "worn": [i["id"] for i in petgear.worn(con, r["id"])],
         "color": _color(r, _stored(r, stamp))}
        for r in petranch.residents(con, user_id)]  # quem pode vestir: o ativo e os moradores (cada item num só), cada um com a cor dele
    return {"items": items, "cap": petgear.chest(con, user_id), "coins": state["coins"] if state else 0, "worn": worn, "mats": petgear.mats(con, user_id),
            "top": petgear.cap(level_of(state["xp"]), stamp) if state else None, "effect_cost": petlegacy.EFFECT_COST,  # o teto: o nível mais alto em que o item cai para ele
            "refine": {"max": petgear.REFINE_MAX, "safe": petgear.REFINE_SAFE, "break": petgear.REFINE_BREAK, "break_k": petgear.BREAK, "regress": petgear.REGRESS_FROM},
            "pet": row["name"] if row else None, "wearers": wearers, "pulls": {k: petgear.pulled_by(k) for k in petgear.KINDS},
            "gems": [{"element": e, "label": ELEMENTS[e]["label"], "of": petgear.OF_ELEMENT[e], "food": RARE_OF[e], "food_label": ITEMS[RARE_OF[e]]["label"],
                      "have": (state.get("items") or {}).get(RARE_OF[e], 0) if state else 0} for e in petgear.GEMS],  # a pedra do lendário: a comida rara de cada elemento
            "slots": [{"kind": k, "label": g["label"], "part": g["part"]} for k, g in petgear.KINDS.items()]
            + [{"kind": petgear.RELIC, "label": "Relíquia", "part": "Relíquia"}]}


def wardrobe(con: sqlite3.Connection, user_id: int, now: float | None = None) -> dict:
    """A vitrine do visual: tudo o que existe, o que a conta tem e o que ele usa. Desde 03/12/2026 só há rastros, e a
    página desenha o ícone de cada um (`petTrailImg`): o bichinho parado com ele seria igual a todos."""
    found = _living(con, user_id, _ts(now))
    if found is None:
        raise LookupError("Choque um ovo antes de escolher o visual.")
    row, state = found
    looks = petlook.catalog(con, user_id, state)
    return {"looks": looks, "coins": state["coins"], "pet": row["name"]}


def ranch(con: sqlite3.Connection, user: auth.User, now: float | None = None) -> list[dict]:
    """Os bichinhos das contas que a pessoa pode ver, com o lugar onde cada um está: primeiro os de quem ela segue,
    depois os com mais troféus."""
    return _others(con, user, _ts(now))[:RANCH]


def cheer(con: sqlite3.Connection, user: auth.User, pet_id: int, now: float | None = None) -> None:
    """O carinho no bichinho de outra pessoa: um por dia em cada um. Alegra os dois bichinhos e avisa o dono."""
    now = _ts(now)
    row, state = _visible(con, user, pet_id, now)
    with con:
        who = f"@{user.handle}" if user.handle else (user.name or "Alguém")
        if not _event(con, row, "visit", f"{who} fez carinho em {row['name']}.", now, f"{user.id}:{_day(now)}"):
            raise Limit(f"Você já fez carinho em {row['name']} hoje. Amanhã ele espera outro.")
        state["joy"] = _clamp(state["joy"] + 6)
        _stim(state, "visita", .8, now)
        _save(con, row, state, now)
        notify.add(con, row["user_id"], "pet", f"{who} fez carinho em {row['name']}.", link="#/inicio/bichinho")
        mine = _living(con, user.id, now)
        if mine:  # quem visita também volta contente, com uma moeda
            mine[1]["joy"] = _clamp(mine[1]["joy"] + 3)
            mine[1]["coins"] += 1
            petgear.flow(con, user.id, "moedas", 1, "carinho")
            _save(con, mine[0], mine[1], now)


# --- o bichinho de outra pessoa, tocado na cena -----------------------------------------------------
# Tocar num bichinho da cena troca o painel de baixo para ele: as barras, o nível, as forças, o que ele veste e os
# talentos, e as ações são as que o seu pode fazer com ele (o carinho, brincar junto, dar um presente, desafiar).
# Nada disso tira nada do outro: brincar alegra os dois (e cansa só o seu), o presente sai da sua sacola.
PLAY_ENERGY, PLAY_JOY, PLAY_JOY_THEIRS = 8, 10, 8  # brincar junto: a energia que o seu gasta e a alegria de cada um


def _play_block(con: sqlite3.Connection, me: sqlite3.Row | None, mine: dict | None, row: sqlite3.Row, theirs: dict, now: float) -> str | None:
    """Por que os dois não podem brincar agora (ou None, se podem)."""
    if me is None or mine is None or mine["dead"]:
        return "Choque um ovo para brincar com os outros."
    if mine.get("trip"):
        return f"{me['name']} está na expedição."
    if asleep(mine, now):
        return f"{me['name']} está dormindo. Acorde-o para brincar."
    if mine["place"] != theirs["place"]:
        return f"Só brinca junto quem está no mesmo lugar: {row['name']} está n{_to(theirs['place'])}."
    if asleep(theirs, now) or theirs.get("trip"):
        return f"{row['name']} está dormindo." if asleep(theirs, now) else f"{row['name']} está na expedição."
    if mine["energy"] < PLAY_ENERGY:
        return f"{me['name']} está cansado demais para brincar. {_rest_hint(mine)}"
    if con.execute("SELECT 1 FROM pet_events WHERE pet_id = ? AND kind = 'playdate' AND ref = ?",
                   (row["id"], f"{me['id']}:{_day(now)}")).fetchone():
        return f"{me['name']} e {row['name']} já brincaram hoje. Amanhã tem mais."
    return None


def _gift_block(con: sqlite3.Connection, user: auth.User, me: sqlite3.Row | None, mine: dict | None, row: sqlite3.Row, now: float) -> str | None:
    if me is None or mine is None or mine["dead"]:
        return "Choque um ovo para dar presentes."
    if not any(n > 0 and k in ITEMS and k != "racao" for k, n in mine["items"].items()) and not petgear.mats(con, user.id).get("cristal"):
        return f"A sacola de {me['name']} está vazia: as comidas vêm das pipelines, dos lugares e da feira."
    if con.execute("SELECT 1 FROM pet_events WHERE pet_id = ? AND kind = 'gift' AND ref = ?", (row["id"], f"{user.id}:{_day(now)}")).fetchone():
        return f"Você já deu um presente para {row['name']} hoje."
    return None


def glance(con: sqlite3.Connection, viewer: auth.User, pet_id: int, now: float | None = None) -> dict:
    """O bichinho de outra conta que a pessoa tocou na cena: o que ela pode ver dele (as barras, o nível, as forças, o
    equipamento, os talentos e o poder) e o que o bichinho dela pode fazer com ele, com o motivo quando não pode."""
    now = _ts(now)
    own = con.execute("SELECT * FROM pets WHERE id = ? AND user_id = ? AND retired_at IS NULL AND stash IS NOT NULL", (pet_id, viewer.id)).fetchone()
    if own is not None:
        return _glance_own(con, own, now)
    row, state = _visible(con, viewer, pet_id, now)
    item = petgear.worn(con, row["id"])
    combat_stats = pettalents.stats(state)
    extra = petgear.bonus(item, combat_stats) if item else {}
    lvl = level_of(state["xp"])
    found = _living(con, viewer.id, now)
    me, mine = found if found else (None, None)
    fight, play, gift = (_fight_block(con, me, mine, row, state, now), _play_block(con, me, mine, row, state, now),
                         _gift_block(con, viewer, me, mine, row, now))
    tie = (mine or {}).get("bonds", {}).get(str(row["id"]), {})
    return _card(con, row, state, now, {}, ("idle", "blink", "happy")) | {
        "mood": mood(con, row, state, now)["text"], "days": age_days(state, now), "wins": state["wins"], "losses": state["losses"],
        "level": {"n": lvl, "from": xp_for(lvl), "to": xp_for(lvl + 1)}, "xp": state["xp"],
        "needs": {"food": round(state["food"]), "joy": round(state["joy"]), "energy": round(state["energy"]), "health": round(state["health"])},
        "stats": [{"key": s, "label": STAT_LABELS[s], "value": state["stats"][s], "bonus": extra.get(s, 0),
                   "tree_bonus": combat_stats[s] - state["stats"][s]} for s in STATS],
        "gear": [petgear.describe(i, row["element"]) for i in item],
        "talents": [{"key": k, "rank": min((state.get("talents") or []).count(k), 5), "tier": petpower.TALENTS[k].get("tier", "comum"),
                     **{f: petpower.TALENTS[k][f] for f in ("label", "text")}} for k in dict.fromkeys(state.get("talents") or []) if k in petpower.TALENTS],
        "paths": [p for p in _paths_view(state) if p["active"]],
        "power": {k: v for k, v in petpower.power(row["element"]).items() if k != "fx"},
        "combo": petpower.combo(me["element"], row["element"])["label"] if me else None,
        "bond": bond_level(tie.get("combos", 0)), "bond_label": bond_label(bond_level(tie.get("combos", 0))),
        "rival": bool((mine or {}).get("rivals", {}).get(str(row["id"]))),
        "me": me["name"] if me else None,
        "actions": {"cheer": not _cheered(con, row["id"], viewer.id, now), "fight": fight is None, "fight_block": fight,
                    "revenge": bool(mine) and revenge_open(mine, row["id"]),
                    "play": play is None, "play_block": play, "gift": gift is None, "gift_block": gift},
        "bag": [{"key": k, "label": ITEMS[k]["label"], "n": n, "rarity": ITEMS[k].get("rarity", "comum"),
                 "rarity_label": RARITY[ITEMS[k].get("rarity", "comum")]} for k, n in sorted((mine or {}).get("items", {}).items())
                if n > 0 and k in ITEMS and k != "racao"]
               + ([{"key": "cristal", "label": "Cristal de memória", "n": petgear.mats(con, viewer.id)["cristal"], "rarity": "lendaria",
                    "rarity_label": "da conta"}] if petgear.mats(con, viewer.id).get("cristal") else []),
    }


def _glance_own(con: sqlite3.Connection, row: sqlite3.Row, now: float) -> dict:
    """A ficha de um bichinho da própria conta que não é o ativo (o morador, quem está na Arena, na expedição ou na
    reserva), só para ler (07/12/2026, a sugestão #44: a troca de ida e volta servia só para ver a energia e o XP). O estado
    guardado: na reserva o tempo está parado, e o morador descansa no rancho. Subir de fase, despertar a forma e aprender
    talentos esperam a vez de ativo (`waits`)."""
    state = _stored(row, now)
    item = petgear.worn(con, row["id"])
    combat_stats = pettalents.stats(state)
    extra = petgear.bonus(item, combat_stats) if item else {}
    lvl = level_of(state["xp"])
    where = ("na expedição" if state.get("trip") else "na Arena" if state.get("arena_post") else "morando no rancho" if state.get("job")
             else "na reserva, com o tempo parado")
    return _card(con, row, state, now, {}, ("idle", "blink", "happy")) | {
        "mine": True, "where": where, "mood": f"{row['name']} está {where}.", "days": age_days(state, state.get("frozen_at") or now),
        "wins": state["wins"], "losses": state["losses"],
        "level": {"n": lvl, "from": xp_for(lvl), "to": xp_for(lvl + 1)}, "xp": state["xp"],
        "needs": {"food": round(state["food"]), "joy": round(state["joy"]), "energy": round(state["energy"]), "health": round(state["health"])},
        "stats": [{"key": s, "label": STAT_LABELS[s], "value": state["stats"][s], "bonus": extra.get(s, 0),
                   "tree_bonus": combat_stats[s] - state["stats"][s]} for s in STATS],
        "gear": [petgear.describe(i, row["element"]) for i in item],
        "talents": [{"key": k, "rank": min((state.get("talents") or []).count(k), 5), "tier": petpower.TALENTS[k].get("tier", "comum"),
                     **{f: petpower.TALENTS[k][f] for f in ("label", "text")}} for k in dict.fromkeys(state.get("talents") or []) if k in petpower.TALENTS],
        "paths": [p for p in _paths_view(state) if p["active"]],
        "power": {k: v for k, v in petpower.power(row["element"]).items() if k != "fx"},
        "waits": "Subir de fase, despertar a forma e aprender os talentos acontecem quando ele virar o ativo.",
        "combo": None, "bond": 0, "bond_label": None, "rival": False, "me": None, "bag": [],
        "actions": {"cheer": False, "fight": False, "fight_block": None, "revenge": False, "play": False, "play_block": None,
                    "gift": False, "gift_block": None},
    } | swap_info(json.loads(row["state"]), now)


def play_with(con: sqlite3.Connection, user: auth.User, pet_id: int, now: float | None = None) -> dict:
    """Brincar junto: os dois se alegram (o seu ganha também a experiência da brincadeira e gasta energia), uma vez por
    dia em cada par, e o dono do outro é avisado."""
    now = _ts(now)
    row, state = _visible(con, user, pet_id, now)
    found = _living(con, user.id, now)
    me, mine = found if found else (None, None)
    block = _play_block(con, me, mine, row, state, now)
    if block:
        raise (Limit if "hoje" in block else ValueError)(block)
    who = f"@{user.handle}" if user.handle else (user.name or "Alguém")
    with con:
        _event(con, row, "playdate", f"{row['name']} brincou com {me['name']}, de {who}.", now, f"{me['id']}:{_day(now)}")
        state["joy"] = _clamp(state["joy"] + PLAY_JOY_THEIRS)
        _stim(state, "visita", .8, now)
        _save(con, row, state, now)
        before = stage_of(mine["xp"])[0]
        mine["joy"], mine["energy"] = _clamp(mine["joy"] + PLAY_JOY), _clamp(mine["energy"] - PLAY_ENERGY)
        mine["xp"] += XP["brincar"]
        _stim(mine, "visita", .8, now)
        _event(con, me, "playdate", f"{me['name']} brincou com {row['name']}.", now)
        _grow(con, me, mine, before, now)
        _save(con, me, mine, now)
        notify.add(con, row["user_id"], "pet", f"{me['name']}, de {who}, brincou com {row['name']}.", link="#/inicio/bichinho")
    return {"text": f"{me['name']} e {row['name']} brincaram juntos.", "pose": "happy", "fx": {"kind": "brincar", "arg": "bola"}}


def gift(con: sqlite3.Connection, user: auth.User, pet_id: int, key: str, now: float | None = None) -> dict:
    """Dar comida para o outro comer na hora ou enviar um cristal, uma vez por dia. O dono é avisado."""
    now = _ts(now)
    row, state = _visible(con, user, pet_id, now)
    found = _living(con, user.id, now)
    me, mine = found if found else (None, None)
    block = _gift_block(con, user, me, mine, row, now)
    if block and "hoje" in block:
        raise Limit(block)
    if me is None or mine is None:
        raise ValueError(block or "Choque um ovo para dar presentes.")
    crystal = key == "cristal"  # o cristal de memória sai da conta e vai para a conta do outro
    if crystal and not petgear.mats(con, user.id).get("cristal"):
        raise ValueError("Você não tem cristal de memória para dar.")
    if not crystal and (key not in ITEMS or key == "racao" or mine["items"].get(key, 0) <= 0):
        raise ValueError("Essa comida não está na sacola.")
    label = "um cristal de memória" if crystal else ITEMS[key]["label"].lower()
    who = f"@{user.handle}" if user.handle else (user.name or "Alguém")
    out: dict = {"pose": "happy", "fx": {"kind": "comprar", "arg": key}}
    shown = False
    with con:
        if crystal:
            petgear.take(con, user.id, "cristal", 1, "presente")
            petgear.give(con, row["user_id"], "cristal", 1, "presente")
        else:
            if asleep(state, now):
                raise ValueError(f"{row['name']} está dormindo. Espere ele acordar para dar comida.")
            before = stage_of(state["xp"])[0]
            state["items"][key] = state["items"].get(key, 0) + 1
            _eat(row, state, key, now, out)
            mine["items"][key] -= 1
            petgoals.tick(con, row, state, "cuidado", now)
            _grow(con, row, state, before, now)
            shown = _shown(state, out, now)
        _event(con, row, "gift", f"{who} deu {label} para {row['name']}." + (f" {out['text']}" if not crystal else ""), now, f"{user.id}:{_day(now)}")
        _stim(state, "novidade", .5, now)
        _save(con, row, state, now)
        _event(con, me, "gift", f"{me['name']} deu {label} para {row['name']}.", now)
        _save(con, me, mine, now)
        notify.add(con, row["user_id"], "pet", f"{who} deu {label} para {row['name']}." + (f" {out['text']}" if not crystal else ""), link="#/inicio/bichinho")
    if shown:
        _scene_bump(state["place"])
    if crystal:
        out["text"] = f"{row['name']} ganhou {label} de {me['name']}."
    return out


# --- a luta ---------------------------------------------------------------------------------------

ARENA = "arena"


def battle(con: sqlite3.Connection, user: auth.User, pet_id: int, now: float | None = None) -> int:
    """Desafia o bichinho de outra conta: um contra um, sem sair do lugar, como o treino (07/12/2026, o dono: "o desafio da
    arena deveria ser uma cópia exata do que acontece na arena porém só com os dois personagens envolvidos, [...] não precisa
    mover o personagem pra arena"). A luta é a do ciclo da Arena (`_arena_fight`: quem cai volta em `RESPAWN` segundos, a
    areia fecha nos últimos `petarena.CLOSE` e vence o último em pé), só com os dois. Antes, o seu ia para a arena e quem
    mais estava acordado lá entrava na luta. Quem desafia arrisca a alegria e um pouco da saúde; o outro só pode ganhar (a
    alegria, as moedas). Os dois aprendem com o resultado."""
    now = _ts(now)
    rival, theirs = _visible(con, user, pet_id, now)
    me, mine = _mine(con, user.id, now)
    block = _fight_block(con, me, mine, rival, theirs, now)
    if block:
        raise Limit(block)
    stage = stage_of(mine["xp"])[0]
    who = f"@{user.handle}" if user.handle else (user.name or "alguém")
    with con:
        battle_id = _duel(con, me, mine, rival, theirs, now, who)
        _grow(con, me, mine, stage, now)
        _save(con, me, mine, now)
    return battle_id


def _duel(con: sqlite3.Connection, me: sqlite3.Row, mine: dict, rival: sqlite3.Row, theirs: dict, now: float, who: str,
          alone: bool = False) -> int:
    """O desafio em si, já liberado por `_fight_block`: a luta, o placar, o aprendizado, o diário e o aviso. Grava o
    desafiado; o desafiante, quem chama grava (o dono no `battle`, a varredura no desafio sozinho, `alone`)."""
    people = [(me, mine), (rival, theirs)]
    fighters = [petarena.fighter(r, st, petgear.worn(con, r["id"]), now) for r, st in people]
    salt = con.execute("SELECT COALESCE(MAX(id), 0) FROM pet_battles").fetchone()[0]  # o máximo, como no ciclo
    side = petarena.pacts(fighters, salt)  # dois: cada um do seu lado
    stages = [stage_of(st["xp"])[0] for _, st in people]
    winners, replay = _arena_fight({"fighters": fighters, "side": side, "at": now, "salt": salt, "inputs": []})
    winners = winners[:1]  # o último em pé
    won = 0 in winners
    for i, f in enumerate(fighters):  # o que deu certo fica, o que deu errado enfraquece
        _learn_fight(f["row"], f["state"], "desafio", f, i in winners, .3, now)
        petbehavior.note_fight(f["state"], f["seen"], now, "desafio")
    mine["xp"] += XP["luta"] if won else XP["luta_perdida"]
    mine["joy"] = _clamp(mine["joy"] + (8 if won else -4))
    mine["coins"] += 5 if won else 1
    petgear.flow(con, me["user_id"], "moedas", 5 if won else 1, "desafio")
    petgoals.tick(con, me, mine, "luta", now)
    if won:
        petgoals.tick(con, me, mine, "vitoria", now)
        mine["respect"] = _clamp(mine["respect"] + 2)
    else:
        mine["health"] = max(min(mine["health"], 20.0), mine["health"] - 6)  # apanhar machuca, mas não mata
    for i, (_, st) in enumerate(people):
        st["wins" if i in winners else "losses"] += 1
        if i in winners:
            st["trophies"] += 1
            if i:  # quem não desafiou só ganha
                st["joy"] = _clamp(st["joy"] + 3)
                st["coins"] += 2
                petgear.flow(con, people[i][0]["user_id"], "moedas", 2, "desafio")
    _stim(theirs, "rival", .6, now)
    rematch = revenge_open(mine, rival["id"])  # antes de o resultado mexer nos rivais
    why = _why(fighters, winners)
    revenge = _rivalry(me, mine, rival, theirs) if won and 1 not in winners else _rivalry(rival, theirs, me, mine) if 1 in winners and not won else None
    snaps = _snaps(fighters, stages, side)
    cur = con.execute("INSERT INTO pet_battles(at, a_pet, b_pet, a_user, b_user, winner, log) VALUES (?, ?, ?, ?, ?, ?, ?)",
                      (_iso(now), me["id"], rival["id"], me["user_id"], rival["user_id"], "a" if won else "b" if 1 in winners else "o",
                       json.dumps({"fighters": snaps, "place": ARENA, "replay": replay, "winners": winners,
                                   "users": sorted({r["user_id"] for r, _ in people}), "revenge": rematch, "why": why,
                                   "sheets": _round_sheets(fighters, [(r, st, False) for r, st in people], side),
                                   "combat": petarena.combat(replay, len(people)), "duel": 1, "pace": arena_pace(replay, len(people)),
                                   "motor": petfighter.stage()})))
    link = f"#/inicio/bichinho?luta={cur.lastrowid}"
    lone = " sozinho" if alone else ""
    _event(con, me, "battle", f"{me['name']} desafiou {rival['name']}{lone} e {'venceu' if won else 'perdeu'}.", now, link=link)
    told = f"{me['name']} (de {who}) desafiou {rival['name']}{lone}, e {rival['name']} {'venceu' if 1 in winners else 'perdeu'}."
    _event(con, rival, "battle", told, now, link=link)
    _after_fight(con, fighters, side, link, now)
    for i, (r, st) in enumerate(people):  # os Momentos Formadores: as derrotas seguidas e a grande vitória
        other = people[1 - i][0]
        left = replay["hp"][i] / max(1.0, replay["hp_max"][i]) if replay.get("hp") else 1.0
        _moment_opened(con, r, petmoments.after_duel(st, fighters[i]["rating"], fighters[1 - i]["rating"], i in winners,
                                                     other["name"], now, left, str(other["id"])), st, now)
    if revenge:
        _event(con, me if won else rival, "rival", revenge, now, link=link)
    _save(con, rival, theirs, now)
    notify.add(con, rival["user_id"], "pet", told, link=link)
    return cur.lastrowid


def _moment_opened(con: sqlite3.Connection, row: sqlite3.Row, opened: dict | None, state: dict, now: float) -> None:
    """O momento que acabou de abrir: a linha no diário e o aviso para o dono responder."""
    if not opened:
        return
    text = petmoments.opened_line(row["name"], opened)
    _event(con, row, "moment", text, now, ref=f"momento:{opened['id']}", link="#/inicio/bichinho")
    notify.add(con, row["user_id"], "pet", f"{text} Você tem {petmoments.OPEN_DAYS} dias para responder.", link="#/inicio/bichinho")


def moment(con: sqlite3.Connection, user_id: int, choice: str, pet_id: int | None = None, now: float | None = None) -> dict:
    """A resposta do dono ao Momento Formador aberto (`petmoments`): vale uma vez e não tem volta. Move os eixos e deixa a
    Marca. Do ativo ou, com `pet_id`, de outro bichinho vivo da conta (o rancho, a reserva)."""
    now = _ts(now)
    if pet_id is None:
        row, state = _mine(con, user_id, now)
    else:
        row = con.execute("SELECT * FROM pets WHERE id = ? AND user_id = ? AND retired_at IS NULL", (pet_id, user_id)).fetchone()
        if row is None:
            raise LookupError("Esse bichinho não é da sua conta.")
        state = _stored(row, now)
    if state.get("dead"):
        raise ValueError(f"{row['name']} não está mais aqui.")
    entry = petmoments.answer(state, row["seed"], stage_of(state["xp"])[0], choice, now)
    text = petmoments.line(row["name"], entry, petmoments.MOMENTS[entry["kind"]])
    with con:
        if not _moment_row(con, row, entry, now):  # outra chamada respondeu antes: nada muda (a resposta vale uma vez)
            raise ValueError("Esse momento já foi respondido.")
        _event(con, row, "moment", text, now)
        _save(con, row, state, now)
    return {"text": text, "moment": petmoments.view(state, row["name"], now)}


def teach(con: sqlite3.Connection, user_id: int, fight: str, move: int, verdict: str, pet_id: int | None = None,
          now: float | None = None) -> dict:
    """O ensino pela reprise (`petmind.teach`): o elogio ou a bronca numa jogada de uma luta das últimas 48 horas. Entra no
    rascunho do dia e firma quando ele dorme. Do ativo ou, com `pet_id`, de outro bichinho vivo da conta."""
    now = _ts(now)
    if pet_id is None:
        row, state = _mine(con, user_id, now)
    else:
        row = con.execute("SELECT * FROM pets WHERE id = ? AND user_id = ? AND retired_at IS NULL", (pet_id, user_id)).fetchone()
        if row is None:
            raise LookupError("Esse bichinho não é da sua conta.")
        state = _stored(row, now)
    if state.get("dead"):
        raise ValueError(f"{row['name']} não está mais aqui.")
    done = petmind.teach(state, fight, move, verdict, now, stage_of(state["xp"])[0])
    word = "elogiou" if verdict == "elogio" else "corrigiu"
    text = f"Você {word} {row['name']} por uma jogada da reprise: {done['move'].lower()}, {done['situation'].lower()}. Ele vai firmar isso quando dormir."
    petbehavior.note_learning(state, "reprise", {}, done["delta"], 1.0 if verdict == "elogio" else -1.0, now, done["move"])
    with con:
        _event(con, row, "teach", text, now)
        _save(con, row, state, now)
    return {"text": text, "teach": done}


def oath(con: sqlite3.Connection, user_id: int, key: str, pet_id: int | None = None, now: float | None = None) -> dict:
    """O Juramento (`petmoments.OATHS`): uma vez, do adulto em diante, e não tem volta. Do ativo ou, com `pet_id`, de outro
    bichinho vivo da conta."""
    now = _ts(now)
    if pet_id is None:
        row, state = _mine(con, user_id, now)
    else:
        row = con.execute("SELECT * FROM pets WHERE id = ? AND user_id = ? AND retired_at IS NULL", (pet_id, user_id)).fetchone()
        if row is None:
            raise LookupError("Esse bichinho não é da sua conta.")
        state = _stored(row, now)
    sworn = petmoments.swear(state, key, stage_of(state["xp"])[0], now)
    label, values, _, changes = petmoments.OATHS[sworn["key"]]
    text = f"{row['name']} jurou ser {label}: {values[0].lower()}{values[1:]}"
    with con:
        _event(con, row, "moment", text, now)
        _save(con, row, state, now)
    return {"text": text, "pose": "happy", "oath": petmoments.oath_view(state, stage_of(state["xp"])[0])}


def _snaps(fighters: list[dict], stages: list[str], side: list[int]) -> list[dict]:
    """Como cada um estava na luta, para a reprise desenhar (o lado é o do começo: a aliança sorteada)."""
    return [{"pet": f["row"]["id"], "name": f["row"]["name"], "seed": f["row"]["seed"], "element": f["element"], "user": f["row"]["user_id"],
             "element2": f["element2"], "stage": stages[i], "form": f["state"]["form"], "style": f["state"]["style"],
             "form2": f["state"]["form2"], "body": f["state"]["body"], "shiny": f["state"]["shiny"], "gear": _art(f["item"]),
             "rarity": f["state"].get("rarity", "comum"), "quirks": f["state"].get("quirks"), "marks": marks(f["state"]),
             "origin": f["state"].get("origin"), "hp": f["hp_max"], "side": side[i], "reach": round(f["reach"], 1)}
            for i, f in enumerate(fighters)]


def _after_fight(con: sqlite3.Connection, fighters: list[dict], side: list[int], link: str, now: float) -> None:
    """O que fica de toda luta da arena: o laço de quem fez combo junto cresce, como na defesa, e cada um guarda com quem
    se aliou (`pact`: na próxima, os dois quase nunca repetem a dupla)."""
    names = {f["row"]["id"]: f["row"]["name"] for f in fighters}
    for i, f in enumerate(fighters):
        f["state"]["pact"] = [fighters[j]["row"]["id"] for j in range(len(fighters)) if j != i and side[j] == side[i]] or None
        for mate, n in sorted(f["combos"].items()):
            tie = f["state"].setdefault("bonds", {}).setdefault(str(mate), {"name": names[mate], "combos": 0})
            before = bond_level(tie["combos"])
            tie.update(name=names[mate], combos=tie["combos"] + n, seen=round(now))  # `seen`: a amizade esquenta (`petmoments.passions`)
            if bond_level(tie["combos"]) > before:
                _event(con, f["row"], "bond", f"{f['row']['name']} e {names[mate]} agora são {bond_label(bond_level(tie['combos'])).lower()}:"
                                              " o combo dos dois sai mais forte.", now, link=link)


# --- a rodada da arena (19/11/2026, o dono: "quando coloco dois personagens na arena, eu esperava que uma luta se
# iniciasse... quando fica somente um vivo ele é o campeão da arena e volta todos novamente... quero duelos dinâmicos").
# Quem está acordado na arena luta sozinho, de `ROUND_EVERY` em `ROUND_EVERY`, todos contra todos até sobrar um, com as
# alianças sorteadas de cada rodada (`petarena.pacts`). Ninguém perde nada: todos voltam inteiros para a próxima. O
# campeão fica com o título até a próxima rodada, e o primeiro título do dia rende o troféu e um ponto na liga (`arena_points`).
# A rodada não gasta o desafio do dia nem a energia e não manda aviso (seria um a cada poucos minutos): fica no diário.
# (19/11/2026, o dono: "sem pausa longa, tipo os mapas de defesa": de 30 min para 3 min. O que cada rodada ensina à rede caiu
# na mesma proporção, para a arena não reescrever a personalidade em poucas horas; as rodadas sem título pago, de mais de um dia,
# saem do banco.)

ROUND_EVERY = 3 * 60  # de quanto em quanto tempo sai uma rodada com os mesmos (o ciclo da arena contínua)
ROUND_LEARN = .03  # o que a rede aprende por rodada (era .3 a cada 30 min: o mesmo por hora)
ROUND_KEEP = 8 * DAY  # o placar de cada ciclo fica por tanto tempo (a liga paga até 7 dias para trás)
ROUND_REPLAYS = 2  # os ciclos mais novos de cada grupo guardam a reprise inteira (o de agora e o de antes)
ROUND_MIN_HEALTH = 30  # doente demais não entra (a mesma régua do desafio)
# a arena contínua (23/11/2026, a sugestão #11 da caixa e a ideia do dono: "matou um é ponto, ajudou é ponto, tava no time
# de quem matou é ponto, foi o último a ficar vivo mais ponto, e a batalha fica contínua: morre, dá um tempo de respawn e
# volta"; e "importante no retorno voltar com todos vivos"). A rodada virou um ciclo de `ROUND_EVERY`: quem cai volta em
# `RESPAWN` segundos, com a vida cheia; nos últimos `petarena.CLOSE` segundos a areia fecha, ninguém volta, e o último em pé
# leva o bônus. Cada ciclo começa com todos vivos e inteiros. Os pontos (`petarena.score`) somam no placar do dia. Cada
# conta põe um lutador na Arena: o ativo ou um morador do rancho, com os itens que veste (o morador deixa o ofício enquanto
# está lá). A rodada pede duas contas.
# O dia na Arena paga mais que um posto do rancho (24/11/2026, o dono: "no rancho você tem 4, 5 lugares, a arena é um só.
# A arena precisa ser melhor"; e "quem acumulou mais ponto no dia precisa levar algum prêmio diferencial"). Na liga, por fora
# do teto do dia (`petleague.prize`): um ponto a cada `ARENA_HOUR` ciclos lutados e um a cada `ARENA_PER_POINT` do placar, em
# que cada ciclo conta até `ARENA_CYCLE_CAP` (o forte rende o dia inteiro, não só a primeira hora). No dia cheio, a Arena
# conta até `ARENA_LEAGUE_MAX`. O campeão do dia (`arena_champions`: o 1º do placar entre as contas que lutaram juntas, com
# `ARENA_PRESENCE` ciclos ou mais) leva o troféu da Arena: no dia seguinte, a defesa dele e a de quem defende junto anda
# mais depressa (`petdefense.TROPHY_ROUND`). Quem perde o 1º lugar depois das `ARENA_WARN_HOUR` recebe um aviso, um por dia.
# A análise está em docs/bichinho-sugestoes/11-arena.md
RESPAWN = 10.0
ROUND_FIGHT = ROUND_EVERY - petarena.CLOSE  # o tempo com volta; depois, a areia fecha
ARENA_HOUR = 20  # ciclos lutados por ponto da liga (uma hora)
ARENA_PER_POINT, ARENA_CYCLE_CAP = 300, 30  # o placar por ponto da liga, e o tanto de cada ciclo que conta
ARENA_PRESENCE = 20  # os ciclos do dia para concorrer ao troféu (e para contar como vencido)
ARENA_LEAGUE_MAX = 5  # os pontos da Arena que contam no dia cheio da liga
ARENA_PAY = {"coins": 30, "po": 1.5}  # o que cada ponto da Arena paga (24/11/2026, o dono: "sobe apenas um pouco"; os desafios pagam `petleague.PER_POINT`)
ARENA_RULE_START = datetime.fromisoformat("2026-11-24T00:00:00-03:00").timestamp()  # o primeiro dia da regra de agora (antes: até 4 pelo placar, mais 1 pela presença)
ARENA_WARN_HOUR = 18  # o aviso de quem perdeu o 1º lugar só sai depois desta hora
TROPHY_KEY, WARN_KEY = "arena_trofeus", "arena_aviso"  # na conta (`pet_mats`): os troféus e o último dia do aviso (o ordinal da data)


def arena_tally(con: sqlite3.Connection, start: float, end: float) -> dict[int, dict]:
    """O placar da Arena de cada conta entre `start` e `end`: os pontos, os ciclos lutados e cada ação, somados na conta
    (a liga é da conta), e os mesmos números de cada bichinho que lutou por ela (`pets`, 24/11/2026, o dono: "a soma dos
    pontos fica pro jogador, mas os números são por bichinhos"), do que fez mais pontos para o que fez menos."""
    def blank() -> dict:
        return {"pontos": 0, "ciclos": 0, **dict.fromkeys(petarena.POINTS, 0)}

    out: dict[int, dict] = {}
    for r in con.execute("SELECT json_extract(log, '$.scores') AS sc, json_extract(log, '$.who') AS who, json_extract(log, '$.pets') AS pets,"
                         " json_extract(log, '$.fighters') AS f FROM pet_battles WHERE at >= ? AND at < ? AND json_extract(log, '$.cycle') = 1"
                         " ORDER BY id", (_iso(start), _iso(end))):
        # quem lutou por cada conta (o morador, quando foi ele): o número e o nome guardados no ciclo; nos de antes de 24/11,
        # só o nome, e nos de antes de 23/11, o da reprise, se ela ainda existe
        who = json.loads(r["who"]) if r["who"] else {str(f["user"]): f["name"] for f in json.loads(r["f"] or "[]")}
        ids = json.loads(r["pets"]) if r["pets"] else {}
        for uid, c in json.loads(r["sc"] or "{}").items():
            acc = out.setdefault(int(uid), blank() | {"pets": {}, "pagos": 0})
            acc["pagos"] += min(ARENA_CYCLE_CAP, c.get("pontos", 0))  # o que paga na liga: cada ciclo, até o teto
            name = who.get(uid)
            one = acc["pets"].setdefault(f"id:{ids[uid]}" if ids.get(uid) else f"nome:{name}", blank() | {"name": name})
            for a in (acc, one):
                a["ciclos"] += 1
                for k, v in c.items():
                    a[k] = a.get(k, 0) + v
    for acc in out.values():  # os ciclos de antes de 24/11 só guardam o nome: juntam no bichinho de mesmo nome que tem o número
        pets = acc["pets"]
        for key in [k for k in pets if k.startswith("nome:")]:
            same = next((k for k in pets if k.startswith("id:") and pets[k]["name"] == pets[key]["name"]), None)
            if same:
                for k, v in pets.pop(key).items():
                    if k != "name":
                        pets[same][k] += v
        acc["pets"] = sorted(pets.values(), key=lambda p: (-p["pontos"], -p["ciclos"]))
    return out


def arena_pay(t: dict, start: float) -> int:
    """Os pontos da liga que um dia na Arena paga (`t`, o placar da conta no dia): a hora lutada e o placar, com o teto de
    cada ciclo. Os dias antes de `ARENA_RULE_START` pagam pela regra de antes (até 4 pelo placar, mais 1 pela presença)."""
    if start < ARENA_RULE_START:
        return min(4, t["pontos"] // ARENA_PER_POINT) + (t["ciclos"] >= ARENA_PRESENCE)
    return t["ciclos"] // ARENA_HOUR + t.get("pagos", 0) // ARENA_PER_POINT


def arena_points(con: sqlite3.Connection, start: float, end: float) -> dict[int, dict[str, int]]:
    """Os pontos da Arena de cada conta para a liga (`petleague.points`): o que paga (`pay`, por fora do teto do dia) e o
    que conta no dia cheio (`full`, até `ARENA_LEAGUE_MAX`)."""
    out = {}
    for uid, t in arena_tally(con, start, end).items():
        n = arena_pay(t, start)
        out[uid] = {"pay": n, "full": min(ARENA_LEAGUE_MAX, n)}
    return out


_CHAMPS: dict[tuple[str, float], dict] = {}  # os campeões dos dias que já acabaram (não mudam mais), por banco e dia


def arena_champions(con: sqlite3.Connection, start: float, end: float) -> dict[int, dict]:
    """Os campeões da Arena do dia: as contas que lutaram juntas num ciclo formam um grupo (e quem lutou com alguém do
    grupo também entra nele), e em cada grupo o 1º do placar entre quem lutou `ARENA_PRESENCE` ciclos é o campeão, se
    venceu alguém com esse tanto. No empate, os dois. Devolve, de cada campeão, os pontos e quem ele venceu."""
    key = (con.execute("PRAGMA database_list").fetchone()[2], start)
    done = end <= time.time()
    if done and key in _CHAMPS:
        return _CHAMPS[key]
    tally = arena_tally(con, start, end)
    group = {uid: uid for uid in tally}

    def top(u: int) -> int:
        while group.setdefault(u, u) != u:
            u = group[u]
        return u

    for (users,) in con.execute("SELECT json_extract(log, '$.users') FROM pet_battles WHERE at >= ? AND at < ? AND json_extract(log, '$.cycle') = 1",
                                (_iso(start), _iso(end))):
        users = json.loads(users or "[]")
        for u in users[1:]:
            group[top(u)] = top(users[0])
    groups: dict[int, list[int]] = {}
    for uid in tally:
        groups.setdefault(top(uid), []).append(uid)
    out = {}
    for members in groups.values():
        able = [u for u in members if tally[u]["ciclos"] >= ARENA_PRESENCE]
        if len(able) < 2:
            continue
        best = max(tally[u]["pontos"] for u in able)
        champs = [u for u in able if tally[u]["pontos"] == best]
        if len(champs) == len(able):  # todos empatados: ninguém venceu ninguém
            continue
        for u in champs:
            out[u] = {"pontos": best, "beat": sorted(set(able) - set(champs), key=lambda v: -tally[v]["pontos"]), "group": sorted(able)}
    if done:
        _CHAMPS[key] = out
    return out


def arena_holders(con: sqlite3.Connection, now: float) -> set[int]:
    """As contas com o troféu da Arena agora: os campeões de ontem (o troféu vale o dia seguinte inteiro)."""
    start, _ = day_bounds(now)
    y = day_bounds(start - 3600)[0]
    return set(arena_champions(con, y, start)) if start - 3600 >= ARENA_RULE_START else set()


def arena_trophies(con: sqlite3.Connection, user_id: int) -> int:
    row = con.execute("SELECT n FROM pet_mats WHERE user_id = ? AND key = ?", (user_id, TROPHY_KEY)).fetchone()
    return row["n"] if row else 0


def _round_ready(st: dict, now: float) -> bool:
    return not st["dead"] and not asleep(st, now) and not st.get("trip") and (st["health"] >= ROUND_MIN_HEALTH or _night_full(st, now))


def _night_full(st: dict, now: float) -> bool:
    """O escalado lutando na Noite da Arena luta com a saúde cheia (09/12/2026, o dono: "Pode deixar eles Full antes de enviar e
    ao voltar volta como estavam?"): entra nos ciclos doente e a doença não tira força dele. A saúde guardada não muda."""
    night = petnoite.at(now)
    return night is not None and petnoite.fights(st, night)


def _arena_fit(st: dict, now: float) -> dict:
    """O estado com que a força dele é contada na Arena: o de sempre, ou, para o escalado da Noite, uma cópia com a saúde cheia
    (a fome e a tristeza continuam valendo). O lutador guarda o estado de verdade (`state`), que é o que se grava depois."""
    return st | {"health": 100.0} if _night_full(st, now) and st.get("health", 100.0) < 100.0 else st


def arena_people(con: sqlite3.Connection, now: float) -> list[tuple[sqlite3.Row, dict, bool]]:
    """Quem está na Arena pronto para o ciclo: os ativos acordados e os moradores postos lá (`arena_post`), um por conta.
    O terceiro campo diz se é morador."""
    out, seen = [], set()
    night = petnoite.at(now)  # na Noite da Arena, só os escalados lutam (o morador posto sem escala espera o fim)
    for row in con.execute(f"SELECT * FROM pets WHERE {LIVE} AND place = ? ORDER BY id", (ARENA,)).fetchall():
        st = _open(row, now)
        if night is not None and not petnoite.fights(st, night):
            continue
        if _round_ready(st, now) and row["user_id"] not in seen:
            out.append((row, st, False))
            seen.add(row["user_id"])
    for row in con.execute("SELECT * FROM pets WHERE retired_at IS NULL AND stash IS NOT NULL AND json_extract(state, '$.arena_post') IS NOT NULL"
                           " ORDER BY id").fetchall():
        st = _stored(row, now)
        if night is not None and not petnoite.fights(st, night):
            continue
        if row["user_id"] not in seen and not st.get("trip") and (st.get("health", 100) >= ROUND_MIN_HEALTH or _night_full(st, now)):
            out.append((row, st, True))
            seen.add(row["user_id"])
    return out


def arena_round(con: sqlite3.Connection, now: float | None = None) -> list[int]:
    """Os ciclos da arena que estão na hora: fecha os que acabaram (`close_cycles`) e junta quem está na Arena em grupos de
    contas que se veem (as duas pessoas precisam poder ver uma à outra, como no feed), até `petarena.MAX`; cada grupo com
    duas contas ou mais abre um ciclo se ninguém dele lutou um ciclo há menos de `ROUND_EVERY`. Devolve os ciclos novos."""
    now = _ts(now)
    petnoite.drive(con, now)  # a Noite da Arena: o escalado vai na hora e volta no fim
    close_cycles(con, now)
    here = arena_people(con, now)
    if len(here) < 2:
        return []
    seen: dict[int, set[int]] = {}
    for row, _, _ in here:
        if row["user_id"] not in seen:
            u = auth.get_user(con, row["user_id"])
            seen[row["user_id"]] = feed.visible(con, u) if u else set()
    groups: list[list[tuple[sqlite3.Row, dict, bool]]] = []
    for person in here:  # cada um entra no primeiro grupo em que todos se veem
        uid = person[0]["user_id"]
        home = next((g for g in groups if len(g) < petarena.MAX
                     and all(uid in seen[r["user_id"]] and r["user_id"] in seen[uid] for r, _, _ in g)), None)
        if home is None:
            groups.append([person])
        else:
            home.append(person)
    out = []
    for group in groups:
        if len({r["user_id"] for r, _, _ in group}) >= 2 and max((st.get("arena") or {}).get("at", 0.0) for _, st, _ in group) <= now - ROUND_EVERY:
            with auth.idle():  # o ciclo é o tempo jogando, mesmo quando a conta anda numa ação por token
                out.append(_round(con, group, now))
    return out


# A Arena ao vivo (05/12/2026, o dono: "e vamos fazer na arena", depois da luta ao vivo dos chefões): o ciclo abre com a luta
# simulada e guardada (`_round`), como antes, mas o placar, o aprendizado e o diário saem no fim dele (`close_cycles`). Quem
# chega na Arena no meio de um ciclo de quem ele vê entra na luta (`arena_join`) e quem vai embora sai (`arena_leave`), os dois
# `ARENA_LEAD` segundos à frente: a luta é refeita (`petarena.brawl` com `join` e `inputs`, o que veio antes fica igual), a
# reprise guardada troca e a página, que escuta o SSE da Arena (`petlive.bump`), toca a nova do mesmo segundo, antes de a
# mudança chegar. Os lutadores de cada ciclo aberto ficam na memória do servidor (`ARENA_LIVE`, com a rede de cada um para o
# aprendizado); depois de reiniciar, o ciclo fecha com a última reprise guardada, sem o aprendizado dele.
ARENA_LEAD = 2.0
ARENA_LIVE: dict[int, dict] = {}
_ARENA_LOCK = threading.Lock()


def _round(con: sqlite3.Connection, people: list[tuple[sqlite3.Row, dict, bool]], now: float) -> int:
    """Abre um ciclo: a luta com volta, simulada inteira e guardada para a página tocar. O placar sai no fim (`close_cycles`)."""
    fighters = [petarena.fighter(r, _arena_fit(st, now), petgear.worn(con, r["id"]), now) | {"state": st} for r, st, _ in people]
    salt = con.execute("SELECT COALESCE(MAX(id), 0) FROM pet_battles").fetchone()[0]  # o máximo, não a conta: apagar rodadas velhas não repete a sorte
    side = petarena.pacts(fighters, salt, None)
    stages = [stage_of(st["xp"])[0] for _, st, _ in people]
    live = {"fighters": fighters, "side": side, "salt": salt, "at": now, "stages": stages, "people": list(people), "inputs": []}
    winners, replay = _arena_fight(live)
    (crow, _, _), (srow, _, _) = people[winners[0]], people[1 if winners[0] == 0 else 0]
    with con:
        con.execute("DELETE FROM pet_battles WHERE at < ? AND json_extract(log, '$.round') = 1", (_iso(now - ROUND_KEEP),))  # o placar velho sai
        cur = con.execute("INSERT INTO pet_battles(at, a_pet, b_pet, a_user, b_user, winner, log) VALUES (?, ?, ?, ?, ?, ?, ?)",
                          (_iso(now), crow["id"], srow["id"], crow["user_id"], srow["user_id"], "r",
                           json.dumps(_arena_log(live, winners, replay) | {"place": ARENA, "round": 1, "cycle": 1, "open": 1, "scores": {}})))
        for r, st, resident in people:  # o ciclo de agora de cada um (a página toca ele; a próxima espera `ROUND_EVERY`)
            st["arena"] = {"at": now, "battle": cur.lastrowid, "champ": False, "day": (st.get("arena") or {}).get("day"), "points": 0}
            if resident:  # o morador não anda pelo `_save` (o lugar dele é o rancho)
                con.execute("UPDATE pets SET state = json_set(state, '$.arena', json(?)) WHERE id = ?", (json.dumps(st["arena"]), r["id"]))
            else:
                _save(con, r, st, now)
    with _ARENA_LOCK:
        ARENA_LIVE[cur.lastrowid] = live
    return cur.lastrowid


def _arena_fight(live: dict) -> tuple[list[int], dict]:
    """A luta do ciclo com quem entrou e saiu até agora (refazer dá o mesmo passado: a rede de cada um é pura)."""
    return petarena.brawl(live["fighters"], live["side"], live["at"], live["salt"], limit=ROUND_FIGHT, last=True, hunt=False,
                          respawn=RESPAWN, inputs=live["inputs"])


def _arena_log(live: dict, winners: list[int], replay: dict) -> dict:
    """O que o ciclo guarda da luta: quem está nela (com quem entrou no meio), a reprise e as fichas."""
    people, fighters = live["people"], live["fighters"]
    return {"fighters": _snaps(fighters, live["stages"], live["side"]), "replay": replay, "winners": winners[:1],
            "users": sorted({r["user_id"] for r, _, _ in people}), "who": {str(r["user_id"]): r["name"] for r, _, _ in people},
            "pets": {str(r["user_id"]): r["id"] for r, _, _ in people}, "residents": [r["id"] for r, _, resident in people if resident],
            "sheets": _round_sheets(fighters, people, live["side"]), "motor": petfighter.stage()}


def _arena_store(con: sqlite3.Connection, battle_id: int, live: dict, fight: tuple[list[int], dict]) -> None:
    """A luta refeita entra no ciclo guardado, e quem olha a Arena busca de novo (o SSE)."""
    row = con.execute("SELECT log FROM pet_battles WHERE id = ?", (battle_id,)).fetchone()
    if row is None:
        return
    data = json.loads(row["log"])
    if not data.get("open"):
        return
    data.update(_arena_log(live, *fight))
    con.execute("UPDATE pet_battles SET log = ? WHERE id = ?", (json.dumps(data), battle_id))
    from . import petlive
    petlive.bump(ARENA)


def arena_join(con: sqlite3.Connection, row: sqlite3.Row, state: dict, resident: bool, now: float) -> bool:
    """Chegou na Arena no meio de um ciclo: entra no ciclo aberto de contas que ele vê e que o veem (um lutador por conta, até
    `petarena.MAX`), `ARENA_LEAD` segundos à frente, se ainda falta para a areia fechar. Marca o ciclo no estado dele (quem
    chama grava). Devolve se entrou; senão, ele espera o próximo ciclo, como antes."""
    if not _round_ready(state, now):
        return False
    night = petnoite.at(now)
    if night is not None and not petnoite.fights(state, night):  # na Noite da Arena, só os escalados lutam
        return False
    uid = row["user_id"]
    seen: dict[int, set[int]] = {}

    def vis(u: int) -> set[int]:
        if u not in seen:
            user = auth.get_user(con, u)
            seen[u] = feed.visible(con, user) if user else set()
        return seen[u]

    with _ARENA_LOCK:
        for battle_id, live in sorted(ARENA_LIVE.items()):
            t = round(now - live["at"] + ARENA_LEAD, 1)
            if not 0 < t < ROUND_FIGHT - ARENA_LEAD:
                continue
            gone = {e[2] for e in live["inputs"] if e[1] == "sai"}
            here = [i for i in range(len(live["fighters"])) if i not in gone]
            users = {live["people"][i][0]["user_id"] for i in here}
            if uid in users or len(here) >= petarena.MAX or not all(u in vis(uid) and uid in vis(u) for u in users):
                continue
            live["fighters"].append(petarena.fighter(row, _arena_fit(state, now), petgear.worn(con, row["id"]), now) | {"state": state, "join": t})
            live["side"].append(max(live["side"]) + 1)  # chega sozinho: as alianças são as do começo
            live["stages"].append(stage_of(state["xp"])[0])
            live["people"].append((row, state, resident))
            fight = _arena_fight(live)
            break
        else:
            return False
    _arena_store(con, battle_id, live, fight)
    state["arena"] = {"at": live["at"], "battle": battle_id, "champ": False, "day": (state.get("arena") or {}).get("day"), "points": 0}
    return True


def arena_leave(con: sqlite3.Connection, row: sqlite3.Row, now: float) -> bool:
    """Foi embora da Arena (viajou, o morador voltou para o rancho): sai do ciclo de agora `ARENA_LEAD` segundos à frente. O
    que ele fez até ali conta no placar do ciclo."""
    with _ARENA_LOCK:
        for battle_id, live in ARENA_LIVE.items():
            mine = [i for i, f in enumerate(live["fighters"]) if f["row"]["id"] == row["id"]]
            if not mine or any(e[1] == "sai" and e[2] == mine[-1] for e in live["inputs"]):
                continue
            i = mine[-1]
            t = round(max(now - live["at"] + ARENA_LEAD, live["fighters"][i].get("join") or 0.0) + petarena.DT, 1)
            if t >= ROUND_FIGHT + petarena.CLOSE:
                return False
            live["inputs"].append((t, "sai", i))
            fight = _arena_fight(live)
            break
        else:
            return False
    _arena_store(con, battle_id, live, fight)
    return True


def close_cycles(con: sqlite3.Connection, now: float | None = None) -> list[int]:
    """Fecha os ciclos que acabaram: o placar de cada um, o último em pé, o que cada um aprende e o diário."""
    now = _ts(now)
    rows = con.execute("SELECT * FROM pet_battles WHERE json_extract(log, '$.open') = 1 AND at <= ? ORDER BY id",
                       (_iso(now - ROUND_EVERY),)).fetchall()
    return [r["id"] for r in rows if _close_cycle(con, r, now)]


def _close_cycle(con: sqlite3.Connection, battle: sqlite3.Row, now: float) -> bool:
    """Um ciclo que acabou: o placar, o último em pé, o que cada um aprende, o laço de quem fez combo junto e o diário, com a
    última luta guardada (a que a página tocou)."""
    with _ARENA_LOCK:
        live = ARENA_LIVE.pop(battle["id"], None)
    data = json.loads(battle["log"])
    if not data.get("open"):
        return False
    at = datetime.fromisoformat(battle["at"]).timestamp()
    replay, snaps = data["replay"], data["fighters"]
    side, n = [f["side"] for f in snaps], len(snaps)
    residents = set(data.get("residents", []))
    people = []
    for f in snaps:  # cada um como está agora (o ciclo durou minutos)
        r = con.execute("SELECT * FROM pets WHERE id = ?", (f["pet"],)).fetchone()
        people.append((r, (_stored(r, now) if f["pet"] in residents else _open(r, now)) if r else None, f["pet"] in residents))
    champ = data["winners"][0]
    acts = petarena.score(replay, side, champ)
    fell = sorted(replay["downs"], key=lambda d: -d[0])  # o vice: o último a cair
    second = next((d[1] for d in fell if d[1] != champ), next(i for i in range(n) if i != champ))
    day = _day(at)
    if live and len(live["fighters"]) == n:  # o que deu certo fica, o que deu errado enfraquece
        for i, f in enumerate(live["fighters"]):
            if people[i][0] is not None:
                _learn_fight(people[i][0], people[i][1], "arena", f, i == champ, ROUND_LEARN, now)
                petbehavior.note_fight(people[i][1], f.get("seen") or {}, now, "arena")
    (crow, cst, _), (srow, _, _) = people[champ], people[second]
    if crow is None or srow is None:  # uma das contas foi excluída no meio: o ciclo fecha sem placar
        con.execute("UPDATE pet_battles SET log = json_remove(log, '$.open') WHERE id = ?", (battle["id"],))
        return False
    first = (cst.get("arena") or {}).get("day") != day  # o primeiro último em pé do dia: a linha no diário e a reprise guardada
    scores = {str(r["user_id"]): {k: v for k, v in acts[i].items() if v} for i, (r, _, _) in enumerate(people) if r is not None}
    users = data["users"]
    leader = _arena_leader(con, users, now)
    with con:
        data.pop("open", None)
        data.update(winners=[champ], paid=first, scores=scores, pace=arena_pace(replay, n), combat=petarena.combat(replay, n))
        con.execute("UPDATE pet_battles SET a_pet = ?, b_pet = ?, a_user = ?, b_user = ?, log = ? WHERE id = ?",
                    (crow["id"], srow["id"], crow["user_id"], srow["user_id"], json.dumps(data), battle["id"]))
        link = f"#/inicio/bichinho?luta={battle['id']}"
        if live and len(live["fighters"]) == n:  # o laço de quem fez combo junto e com quem cada um se aliou
            _after_fight(con, [{"row": people[i][0], "state": people[i][1], "combos": f.get("combos", {})}
                               for i, f in enumerate(live["fighters"]) if people[i][0] is not None], side, link, now)
        for i, (r, st, _) in enumerate(people):
            if r is None:
                continue
            mine = (st.get("arena") or {}).get("battle") == battle["id"]
            st["arena"] = {"at": at, "battle": battle["id"], "champ": i == champ, "day": (st.get("arena") or {}).get("day"),
                           "points": acts[i]["pontos"]} if mine else st.get("arena")
        if live and len(live["fighters"]) == n:  # os Momentos Formadores: a grande vitória e o aliado salvo
            ratings = [f["rating"] for f in live["fighters"]]
            names = [r["name"] if r is not None else "" for r, _, _ in people]
            for i, (r, st, _) in enumerate(people):
                if r is not None:
                    _moment_opened(con, r, petmoments.after_cycle(st, i, replay, ratings, names, champ, now), st, now)
        if (cst.get("arena") or {}).get("battle") == battle["id"]:
            cst["arena"]["day"] = day
        cst["joy"] = _clamp(cst.get("joy", 50) + 3)
        # a vitória na Arena dos objetivos (07/12/2026, o dono: "deveria contar não só os X1 mas também se o personagem foi o
        # último a ficar vivo na arena"): o último em pé do ciclo conta, pela conta (o morador conta no ativo, como o boletim)
        if people[champ][2]:
            arow = active(con, crow["user_id"])
            if arow is not None:
                ast = _open(arow, now)
                petgoals.tick(con, arow, ast, "vitoria", now)
                _save(con, arow, ast, now)
        else:
            petgoals.tick(con, crow, cst, "vitoria", now)
        for i, (r, st, resident) in enumerate(people):  # o boletim da hora: o ciclo, os pontos de cada jeito e as quedas
            if r is None:
                continue
            target = active(con, r["user_id"]) if resident else r  # o morador luta pela conta: o diário que se lê é o do ativo
            if target is not None:
                petreport.add(con, target, "arena", ARENA, now, {
                    "cycles": 1, "points": acts[i]["pontos"], **{k: acts[i][k] for k in petarena.POINTS},
                    "downs": sum(1 for _, who in replay.get("downs", []) if who == i), "fighter": r["name"] if resident else None})
        if first:  # o troféu é do campeão do dia (24/11/2026), não mais de quem ficou em pé por último num ciclo
            others = _names([r["name"] for j, (r, _, _) in enumerate(people) if j != champ and r is not None])
            _event(con, crow, "battle", f"{crow['name']} foi o último em pé na arena contra {others}.", now, f"campeao:{day}", link=link)
        _arena_warn(con, users, leader, now)
        for r, st, resident in people:
            if r is None:
                continue
            if resident:  # o morador não anda pelo `_save` (o lugar dele é o rancho)
                _moment_diary(con, r, st, now)
                con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), r["id"]))
            else:
                _save(con, r, st, now)
        old = [x["id"] for x in con.execute("SELECT id, at FROM pet_battles WHERE json_extract(log, '$.cycle') = 1 AND json_extract(log, '$.paid') IS NOT 1"
                                            " AND json_extract(log, '$.replay') IS NOT NULL AND json_extract(log, '$.open') IS NULL AND id < ?"
                                            " ORDER BY id DESC", (battle["id"],)).fetchall()[ROUND_REPLAYS - 1:]
               if petnoite.at(datetime.fromisoformat(x["at"]).timestamp()) is None]  # os da Noite da Arena ficam (a reprise do resultado)
        if old:  # a reprise dos ciclos velhos sai; o placar fica (a liga do dia lê)
            con.execute(f"UPDATE pet_battles SET log = json_remove(log, '$.replay', '$.fighters') WHERE id IN ({','.join('?' * len(old))})", old)
    from . import petlive
    petlive.bump(ARENA)
    return True


def _round_sheets(fighters: list[dict], people: list, side: list[int]) -> list[dict]:
    """A ficha de cada um no ciclo, para medir quem ganha na arena (`scripts/bichinho_arena_dia.py`, 25/11/2026, o dono):
    o nível, o par de elementos, o arquétipo, as forças com os itens, os itens, a aliança e o que a luta fez dele (a vida, o
    golpe, o poder). Fica no placar mesmo quando a reprise sai."""
    return [petarena.sheet(f) | {"pet": r["id"], "user": r["user_id"], "level": level_of(st.get("xp", 0)), "element": f["element"],
                                 "element2": f["element2"], "swap": bool(st.get("swap")), "side": side[i], "resident": resident,
                                 "stats": {k: round(v) for k, v in f["stats"].items()},
                                 "gear": [[g["kind"], g["rarity"], g["level"]] for g in (f["item"] or []) if g["kind"] in petgear.KINDS],
                                 "relics": len([g for g in (f["item"] or []) if g["kind"] == petgear.RELIC])}
            for i, (f, (r, st, resident)) in enumerate(zip(fighters, people))]


def arena_pace(replay: dict, n: int) -> dict:
    """O ritmo de um ciclo: quantas quedas, quanto dura cada vida (de entrar ou voltar até cair) e quando cai o primeiro.
    É a régua de "as lutas estão rápidas" (25/11/2026, o dono)."""
    alive, lives = dict.fromkeys(range(n), 0.0), []
    for _, i in replay.get("joins", []):  # quem chegou no meio vive desde que chegou
        alive[i] = None
    events = sorted([(t, 1, i) for t, i in replay.get("downs", [])] + [(t, 0, i) for t, i in replay.get("ups", []) + replay.get("joins", [])]
                    + [(t, 2, i) for t, i in replay.get("leaves", [])])
    for t, down, i in events:
        if down == 2:  # foi embora: a vida dele para sem queda
            alive[i] = None
        elif down and alive.get(i) is not None:
            lives.append(t - alive[i])
            alive[i] = None
        elif not down:
            alive[i] = t
    downs = replay.get("downs", [])
    return {"time": round(replay.get("time", 0.0), 1), "downs": len(downs), "first": round(min((t for t, _ in downs), default=0.0), 1),
            "life": round(sum(lives) / len(lives), 1) if lives else None}


def _arena_leader(con: sqlite3.Connection, users: list[int], now: float) -> tuple[int | None, dict]:
    """O 1º do placar de hoje entre `users` (None no empate ou sem placar) e o placar de hoje."""
    tally = arena_tally(con, *day_bounds(now))
    pts = sorted(((tally[u]["pontos"], u) for u in users if u in tally), reverse=True)
    if not pts or (len(pts) > 1 and pts[0][0] == pts[1][0]):
        return None, tally
    return pts[0][1], tally


def _arena_warn(con: sqlite3.Connection, users: list[int], before: tuple[int | None, dict], now: float) -> None:
    """Quem era o 1º do placar entre quem lutou e deixou de ser, depois das `ARENA_WARN_HOUR`, recebe um aviso (um por
    dia): é o chamado para pôr o principal na Arena antes da meia-noite."""
    lost = before[0]
    if lost is None or datetime.fromtimestamp(now).hour < ARENA_WARN_HOUR:
        return
    now_lead, tally = _arena_leader(con, users, now)
    if now_lead in (None, lost):
        return
    today = datetime.fromtimestamp(now).date().toordinal()
    if (con.execute("SELECT n FROM pet_mats WHERE user_id = ? AND key = ?", (lost, WARN_KEY)).fetchone() or [0])[0] == today:
        return
    con.execute("INSERT INTO pet_mats(user_id, key, n) VALUES (?, ?, ?) ON CONFLICT(user_id, key) DO UPDATE SET n = excluded.n",
                (lost, WARN_KEY, today))
    who = feed._person(con, now_lead, {})
    name = f"@{who['handle']}" if who.get("handle") else who.get("name") or "Alguém"
    gap = tally[now_lead]["pontos"] - tally.get(lost, {}).get("pontos", 0)
    hours = max(1, round((day_bounds(now)[1] - now) / 3600))
    notify.add(con, lost, "pet", f"{name} passou você no placar da Arena: faltam {gap} pontos e {hours} hora{'s' if hours > 1 else ''}"
                                 " para a meia-noite. Quem fizer mais pontos hoje leva o troféu.", link="#/inicio/bichinho")


def _arena_sheets(con: sqlite3.Connection, row: sqlite3.Row, state: dict, user_id: int, now: float) -> dict:
    """A ficha de relance de cada um que pode lutar na Arena (o ativo e os moradores do rancho), com os itens que veste,
    pelo número do bichinho: a página mostra a do escolhido para ajudar na escolha (`petarena.sheet`)."""
    def one(r: sqlite3.Row, st: dict) -> dict:
        worn = petgear.worn(con, r["id"])
        s = petarena.sheet(petarena.fighter(r, st, worn, now))
        return s | {"top": [[STAT_LABELS[k], v] for k, v in s["top"]], "gear": len(worn), "element_label": ELEMENTS[r["element"]]["label"],
                    "power_label": petpower.power(r["element"])["label"]}
    out = {str(row["id"]): one(row, state)}
    for r in petranch.residents(con, user_id):
        out[str(r["id"])] = one(r, _stored(r, now))
    return out


def arena_board(con: sqlite3.Connection, user_id: int, now: float) -> dict:
    """O placar do dia da Arena entre quem a conta vê (sem prêmio por posição), o da conta, os pontos que ele vale na liga
    de hoje e as regras do ciclo."""
    start, end = day_bounds(now)
    tally = arena_tally(con, start, end)
    u = auth.get_user(con, user_id)
    seen = (feed.visible(con, u) if u else set()) | {user_id}
    people: dict = {}
    rows = [{"owner": feed._person(con, uid, people), "me": uid == user_id, **t}
            for uid, t in sorted(tally.items(), key=lambda kv: (-kv[1]["pontos"], kv[0])) if uid in seen][:20]
    mine = tally.get(user_id, {"pontos": 0, "ciclos": 0, **dict.fromkeys(petarena.POINTS, 0), "pets": [], "pagos": 0})
    # o 1º de agora entre quem lutou com a conta (o grupo do troféu), e quanto falta para ele
    lead = arena_champions(con, start, end)
    group = next((c["group"] for c in lead.values() if user_id in c["group"]), None)
    first = max((uid for uid in (group or tally) if uid in tally and uid in seen), key=lambda uid: tally[uid]["pontos"], default=None)
    y = day_bounds(start - 3600)[0]
    held = arena_champions(con, y, start) if y >= ARENA_RULE_START else {}
    for r in rows:
        r["first"] = r["owner"]["id"] == first
        r["trophy"] = r["owner"]["id"] in held  # o troféu de ontem, que vale hoje
    return {"table": rows, "mine": mine, "league": arena_pay(mine, start), "ends": end, "trophies": arena_trophies(con, user_id),
            "gap": max(0, tally[first]["pontos"] - mine["pontos"]) if first is not None and first != user_id else 0,
            "leader": feed._person(con, first, people) if first is not None else None,
            "holders": [feed._person(con, uid, people) for uid in held if uid in seen],
            "night": petnoite.view(con, user_id, now),  # a Noite da Arena de agora ou a próxima
            "rules": {"points": petarena.POINTS, "respawn": RESPAWN, "close": petarena.CLOSE, "every": ROUND_EVERY, "hour": ARENA_HOUR,
                      "per_point": ARENA_PER_POINT, "cycle_cap": ARENA_CYCLE_CAP, "presence": ARENA_PRESENCE, "league_max": ARENA_LEAGUE_MAX,
                      "pay": ARENA_PAY, "trophy_round": round(petdefense.LEVEL_TIME * petdefense.TROPHY_ROUND), "trophy_pause": round(petdefense.TROPHY_PAUSE),
                      "round": round(petdefense.LEVEL_TIME)}}


def day_bounds(now: float) -> tuple[float, float]:
    """A meia-noite de hoje e a de amanhã (o dia do placar e da liga)."""
    start = datetime.combine(datetime.fromtimestamp(now).date(), datetime.min.time())
    return start.timestamp(), (start + timedelta(days=1)).timestamp()


def arena_post(con: sqlite3.Connection, user_id: int, verb: str, pet_id: int, now: float,
               displaced_by: str | None = None) -> str:
    """Pôr um morador do rancho na Arena (no lugar do ativo, que continua defendendo) ou trazê-lo de volta. Um lutador por
    conta: o ativo que já está na Arena volta para o rancho. Enquanto ele está lá, o ofício para. Desde 07/12/2026 (a
    sugestão #44), o da reserva vai direto, se houver vaga no rancho: ele passa a morar e vai para a Arena no mesmo toque."""
    row = next((r for r in petranch.residents(con, user_id) if r["id"] == pet_id), None)
    if row is None and verb == "ir" and con.execute("SELECT 1 FROM pets WHERE id = ? AND user_id = ? AND retired_at IS NULL AND stash IS NOT NULL",
                                                    (pet_id, user_id)).fetchone():
        for other in petranch.residents(con, user_id):  # o lutador da conta confere antes de ocupar a vaga
            if json.loads(other["state"]).get("arena_post"):
                raise ValueError(f"{other['name']} já está na Arena: um lutador por conta. Traga ele de volta antes.")
        me = active(con, user_id)
        if me is not None and me["place"] == ARENA:
            raise ValueError(f"{me['name']} já está na Arena: um lutador por conta. Leve ele para outro lugar antes.")
        petranch.place(con, user_id, pet_id, True, now)  # sem vaga, a mensagem do rancho diz o que fazer
        row = next((r for r in petranch.residents(con, user_id) if r["id"] == pet_id), None)
    if row is None:
        raise LookupError("Esse monstrinho não está no rancho nem na reserva.")
    st = json.loads(row["state"])
    if verb == "ir":
        if st.get("trip"):
            raise ValueError(away_text(row["name"], st["trip"]))
        if petcall.ranch_busy(st, now):
            raise ValueError(petcall.ranch_busy_text(row["name"]))
        if st.get("arena_post"):
            raise ValueError(f"{row['name']} já está na Arena.")
        for other in petranch.residents(con, user_id):
            if other["id"] != pet_id and json.loads(other["state"]).get("arena_post"):
                raise ValueError(f"{other['name']} já está na Arena: um lutador por conta. Traga ele de volta antes.")
        me = active(con, user_id)
        if me is not None and me["place"] == ARENA:
            raise ValueError(f"{me['name']} já está na Arena: um lutador por conta. Leve ele para outro lugar antes.")
        petnoite.enter(con, row, st, True, now)  # entrar na Arena durante a Noite é escalar
        st["arena_post"] = {"since": now}
        st["arena_intended"] = True  # a função dele é a Arena: se sair sem o dono mandar, o painel avisa (#78)
        text = f"{row['name']} foi para a Arena lutar os ciclos, com o que veste. O ofício dele para enquanto ele está lá."
        live = _stored(row, now) | {"arena_post": st["arena_post"]}
        if arena_join(con, row, live, True, now):  # entra no ciclo de agora, no meio
            st["arena"] = live["arena"]
    else:
        if petnoite.holding(st, now):
            raise ValueError(petnoite.held_text(row["name"], st))
        if not st.pop("arena_post", None):
            raise ValueError(f"{row['name']} não está na Arena.")
        if not displaced_by:
            st.pop("arena_intended", None)  # voltou porque o dono mandou: a função mudou de propósito, sem alerta
        arena_leave(con, row, now)
        if st.get("job"):
            st["job"]["at"] = max(st["job"].get("at", 0), now)  # o tempo na Arena não conta no ofício
        text = (f"{row['name']} voltou da Arena para o rancho porque {displaced_by} entrou: um lutador por conta. "
                f"Os ciclos dele param até ele voltar para a Arena." if displaced_by
                else f"{row['name']} voltou da Arena para o rancho.")
    con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), row["id"]))
    _event(con, row, "stash", text, now)
    if displaced_by:  # o diário do painel é o do ativo: sem esta linha, a saída do morador era invisível (#78)
        me = active(con, user_id)
        if me is not None and me["id"] != row["id"]:
            _event(con, me, "stash", text, now)
    return text


def _rivalry(winner: sqlite3.Row, won_state: dict, loser: sqlite3.Row, lost_state: dict) -> str | None:
    """Quem perde guarda quem venceu como rival (eles se provocam quando se encontram); quem vence um rival que já tinha
    se vinga, fica mais contente, e o diário conta. Devolve a frase da vingança."""
    grudge = lost_state.setdefault("rivals", {}).setdefault(str(winner["id"]), {"name": winner["name"], "lost": 0, "won": 0})
    grudge.update(name=winner["name"], lost=grudge["lost"] + 1, at=round(lost_state.get("at", 0.0)))  # `at`: a rivalidade esfria sem se enfrentarem
    mine = won_state.setdefault("rivals", {}).get(str(loser["id"]))
    if not mine:
        return None
    mine.update(name=loser["name"], won=mine["won"] + 1, at=round(won_state.get("at", 0.0)))
    won_state["joy"] = _clamp(won_state["joy"] + 8)
    return f"{winner['name']} se vingou de {loser['name']}, o rival dele!"


def battle_json(con: sqlite3.Connection, battle_id: int, user: auth.User) -> dict:
    """A luta para a reprise: só as duas contas dela veem."""
    row = con.execute("SELECT * FROM pet_battles WHERE id = ?", (battle_id,)).fetchone()
    data = json.loads(row["log"]) if row else {}
    if row is None or user.id not in {row["a_user"], row["b_user"], *data.get("users", [])}:
        raise LookupError("Essa luta não existe.")
    if data.get("cycle") and "fighters" not in data:
        raise LookupError("A reprise desse ciclo da Arena já saiu: só os dois mais novos ficam guardados.")
    people: dict = {}
    poses = ("idle", "walk", "attack", "guard", "hurt", "happy", "sad")
    if "fighters" in data:  # a luta da arena: todos os que entraram
        holders = arena_holders(con, datetime.fromisoformat(row["at"]).timestamp())  # quem tinha o troféu no dia da luta: a aura de ouro na reprise também
        for f in data["fighters"]:
            f["trophy"] = f["user"] in holders
            f["owner"] = feed._person(con, f.pop("user"), people)
            f["element_label"] = ELEMENTS[f["element"]]["label"]
            f["power_label"] = petpower.power(f["element"])["label"]
            f["sprite"] = petart.sprite(f.pop("seed"), f["element"], f["stage"], f["form"], poses, f.get("style"), f.get("form2"),
                                        f.get("element2"), f.get("body"), f.get("shiny", False), f.pop("gear", None), f.get("rarity", "comum"),
                                        f.pop("quirks", None), f.pop("marks", None), f.pop("origin", None))
        mine = next((i for i, f in enumerate(data["fighters"]) if f["owner"] and f["owner"].get("id") == user.id), 0)
        out = {"id": row["id"], "at": row["at"], "arena": True, "mine": mine, "winner": row["winner"], "place": ARENA, "place_label": PLACES[ARENA]["label"],
               "fighters": data["fighters"], "winners": data["winners"], "why": data.get("why"), "revenge": bool(data.get("revenge")),
               "round": bool(data.get("round")), "cycle": bool(data.get("cycle")), "scores": data.get("scores"),
               "live": {"start": row["at"], "every": ROUND_EVERY} if data.get("cycle") else None}
        if "replay" in data:  # a luta em tempo real (desde 16/11/2026)
            return out | {"replay": data["replay"]}
        return out | {"turns": data["turns"]}  # a de antes, por vezes
    for key, owner in (("a", row["a_user"]), ("b", row["b_user"])):
        f = data[key]
        f["owner"] = feed._person(con, owner, people) if owner else None
        f["element_label"] = ELEMENTS[f["element"]]["label"]
        f["power_label"] = petpower.power(f["element"])["label"]
        f["sprite"] = petart.sprite(f.pop("seed"), f["element"], f["stage"], f["form"], poses, f.get("style"), f.get("form2"),
                                    f.get("element2"), f.get("body"), f.get("shiny", False), f.pop("gear", None), f.get("rarity", "comum"),
                                    f.pop("quirks", None), f.pop("marks", None), f.pop("origin", None))
    place = data.get("place") if data.get("place") in PLACES else "rancho"
    data["place"], data["place_label"] = place, PLACES[place]["label"]
    return {"id": row["id"], "at": row["at"], "winner": row["winner"], "mine": "a" if user.id == row["a_user"] else "b", **data}


def forget(con: sqlite3.Connection, user_id: int) -> None:
    """Apaga os bichinhos de uma conta que está sendo excluída. As lutas com outras pessoas ficam no diário delas, sem
    a reprise."""
    from . import petrupture

    petrupture.forget(con, user_id)
    petgear.forget(con, user_id)
    petlair.forget(con, user_id)
    petdefense.forget(con, user_id)
    petchest.forget(con, user_id)
    petlook.forget(con, user_id)
    petranch.forget(con, user_id)
    con.execute("DELETE FROM pet_pulls WHERE user_id = ?", (user_id,))
    con.execute("DELETE FROM pet_cards WHERE user_id = ?", (user_id,))
    con.execute("DELETE FROM pet_battles WHERE ? IN (a_user, b_user)", (user_id,))
    con.execute("DELETE FROM pet_events WHERE user_id = ?", (user_id,))
    con.execute("DELETE FROM pets WHERE user_id = ?", (user_id,))
