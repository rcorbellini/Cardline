"""O recorte fino das peças que mexem na Praça (o largo chanfrado): cada planta sem o fundo, e as árvores em blocos.

O dono (03/12/2026): "Precisa arrumar tudo, ser feito um recorte mais fino, elementos por elementos... A árvore pode ser
em blocos e cada um movimenta de forma adequada, precisa fazer um a um."

As peças da pintura saíram de polígonos largos: a árvore levava o muro, a pedra, o caminho e a grama, que balançavam
junto. Aqui, peça por peça:
  1. a planta é separada do fundo pela cor (a regra de cada peça) e pelos polígonos feitos à mão (`keep` força planta,
     `drop` força fundo);
  2. o fundo vai para o chão, ou para a peça que ele é (o muro de baixo), parado e na mesma ordem; a cena parada fica
     igual à de antes;
  3. a peça pode se dividir (a moita de trás do muro e as folhas da frente) e ganha os blocos (`parts`): cada cacho da
     copa, achado pelo divisor de águas a partir das sementes, com o seu pivô, a sua inclinação, o seu período e a sua
     fase. O tronco e os galhos ficam na base, parados.

A fonte é a versão publicada antes (REV); o script grava o chão, o atlas e o manifesto novos com o nome pelo sha256 e
troca a referência no petsquare.js.

Uso: uv run python scripts/praca_recorte.py [--prova PASTA] [--so-prova]
(a prova: o corte, os polígonos e os blocos de cada peça, em PNG; com --so-prova, nada do jogo é gravado)
"""
import argparse
import hashlib
import io
import json
import re
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as nd

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / 'cardline/web/praca/largo'
JS = ROOT / 'cardline/web/petsquare.js'
REV = '1f7545e'  # a pintura publicada antes do recorte fino


def git_bytes(path: str) -> bytes:
    return subprocess.check_output(['git', 'show', f'{REV}:{path}'], cwd=ROOT)


def git_files() -> list[str]:
    out = subprocess.check_output(['git', 'ls-tree', '--name-only', REV, 'cardline/web/praca/largo/'], cwd=ROOT, text=True)
    return out.split()


def hsv(tile):
    rgb = np.ascontiguousarray(tile[..., :3]).astype(np.uint8)
    h = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV_FULL).astype(np.float32)
    return h[..., 0] * 360 / 256, h[..., 1] / 255, h[..., 2] / 255


def poly_mask(shape, polys):
    m = np.zeros(shape, np.uint8)
    for p in polys:
        cv2.fillPoly(m, [np.array(p, np.int32).reshape(-1, 2)], 1)
    return m.astype(bool)


# As regras de cor do fundo. A grama tem o azul alto para o tom dela (a folha clara é verde-limão, quase sem azul); o
# caminho e o muro são bege ou cinza, pouco saturados.
def bg_green_tree(t):
    H, S, V = hsv(t)
    B = t[..., 2].astype(np.float32)
    return (V > .45) & (B > 50) & (((H > 25) & (H < 90) & (S < .72)) | (S < .2))


def bg_cherry(t):  # a cerejeira é rosa e marrom: o verde é o fundo (a grama, as moitas de trás)
    H, S, V = hsv(t)
    return (H > 40) & (H < 170) & (S > .15)


def bg_stone(t):  # a pedra e o muro: pouca cor; a junta escura entre as pedras também
    H, S, V = hsv(t)
    return (S < .36) | ((V < .32) & (S < .55))


def bg_not_wood(t):  # no trecho do muro, só fica o galho marrom e a folha escura
    H, S, V = hsv(t)
    wood = (H < 45) & (S > .42) & (V < .85)
    leaf = (H > 75) & (H < 220) & (S > .25) & (V < .5)
    return ~(wood | leaf)


def bg_not_green(t):  # na frente do muro, só a folha (verde, de qualquer luz) fica
    H, S, V = hsv(t)
    return ~((H > 50) & (H < 200) & (S > .3))


def bg_pink(t):
    H, S, V = hsv(t)
    return ((H > 300) | (H < 18)) & (S > .25)


def bg_wood(t):  # as tábuas da cerca
    H, S, V = hsv(t)
    return (H > 12) & (H < 45) & (S > .3)


def bg_not_flower(t):  # em cima da pedra, só a flor vermelha e a amarela que estão na frente dela
    H, S, V = hsv(t)
    red = ((H > 300) | (H < 20)) & (S > .3)
    yellow = (H > 45) & (H < 75) & (S > .6) & (V > .5)
    return ~(red | yellow)


def bg_all(t):
    return np.ones(t.shape[:2], bool)


RULES = {'folha': bg_green_tree, 'cereja': bg_cherry, 'pedra': bg_stone, 'muro': bg_not_wood, 'verde': bg_not_green, 'rosa': bg_pink, 'madeira': bg_wood, 'flor': bg_not_flower, 'tudo': bg_all,
         'nada': lambda t: np.zeros(t.shape[:2], bool)}

# Cada peça: a regra do fundo, os polígonos (em coordenadas da peça), o destino do que sai (o padrão é o chão),
# as divisões em peças novas e os blocos.
# o tronco da árvore da frente, com o musgo e o líquen (que têm a cor da grama e da pedra)
TRONCO_FRENTE = [[0, 205], [20, 190], [40, 200], [55, 240], [68, 272], [75, 282], [95, 272], [130, 250], [180, 225],
                 [195, 230], [185, 250], [150, 270], [135, 290], [115, 310], [105, 335], [95, 355], [85, 385],
                 [75, 410], [70, 438], [0, 438], [0, 383], [28, 383], [28, 294], [0, 294]]
RAW: dict = {}
SPEC: dict = {
    'arvore-frente': {
        'zones': [
            {'poly': [[0, 296], [26, 296], [28, 380], [0, 380]], 'rule': 'pedra'},
            {'poly': [[152, 344], [128, 350], [108, 366], [92, 388], [82, 404], [78, 418], [130, 430], [175, 352], [175, 344]], 'rule': 'tudo'},
            {'poly': [[116, 300], [155, 300], [155, 316], [116, 316]], 'rule': 'muro'},
            {'poly': [[155, 300], [222, 300], [222, 352], [155, 352]], 'rule': 'muro'},
        ],
        'keep': [TRONCO_FRENTE],
        'drop': [[[0, 282], [26, 282], [26, 314], [0, 314]], [[60, 256], [72, 256], [90, 280], [88, 290], [78, 290], [62, 270]],
                 [[118, 298], [152, 298], [152, 308], [118, 308]], [[156, 278], [184, 278], [184, 292], [156, 292]]],
        'dest': {'muro-baixo-1': [[[0, 294], [240, 294], [240, 438], [0, 438]]]},
        # a copa: o tronco é a raiz (o pé do vento da árvore em 331); cada cacho tem o seu pivô no galho dele
        'tree': 331, 'wind': (.035, 10, 16),
        'still': [[[90, 300], [125, 300], [125, 365], [90, 365]], TRONCO_FRENTE],
        'parts': [
            {'seed': [[[10, 10], [60, 10], [60, 45], [10, 45]]], 'pivot': 70, 'amount': .045},  # o alto, à esquerda
            {'seed': [[[100, 50], [170, 50], [170, 85], [100, 85]]], 'pivot': 105, 'amount': .05},  # o alto, no meio
            {'seed': [[[5, 80], [45, 80], [45, 130], [5, 130]]], 'pivot': 150, 'amount': .03},  # à esquerda, embaixo do alto
            {'seed': [[[100, 110], [160, 110], [160, 150], [100, 150]]], 'pivot': 170, 'amount': .035},  # o miolo
            {'seed': [[[200, 150], [250, 150], [250, 185], [200, 185]]], 'pivot': 215, 'amount': .045},  # o claro da direita
            {'seed': [[[300, 175], [370, 175], [370, 205], [300, 205]]], 'pivot': 225, 'amount': .06},  # a ponta da direita
            {'seed': [[[235, 250], [275, 250], [275, 300], [235, 300]]], 'pivot': 250, 'amount': -.04},  # o cacho que pende
            {'seed': [[[85, 195], [140, 195], [140, 225], [85, 225]]], 'pivot': 250, 'amount': .02},  # perto do tronco
        ],
    },
    # a moita alta atrás do muro e as folhas na frente dele eram uma peça só, com o muro no meio
    'folhas-frente': {
        'zones': [{'poly': [[0, 0], [157, 0], [157, 216], [0, 216]], 'rule': 'nada'},
                  {'poly': [[0, 216], [157, 216], [157, 350], [0, 350]], 'rule': 'verde'}], 'min_crumb': 80,
        'drop': [[[86, 66], [102, 66], [102, 96], [86, 96]]],
        'dest': {'muro-baixo-2': [[[0, 216], [157, 216], [157, 350], [0, 350]]]},
        'split': {'moita-muro': {
            'poly': [[0, 0], [157, 0], [157, 224], [0, 224]], 'foot': 1330, 'at': [945, 1330],
            'tree': 222, 'wind': (.04, 9, 20),
            'parts': [
                {'seed': [[[100, 40], [140, 40], [140, 100], [100, 100]]], 'pivot': 120, 'amount': .04},
                {'seed': [[[60, 150], [120, 150], [120, 200], [60, 200]]], 'pivot': 222, 'amount': .02},
            ]}},
        'tree': 350, 'wind': (.0, 10, 20),
        'parts': [
            {'seed': [[[30, 300], [60, 300], [60, 320], [30, 320]]], 'pivot': 290, 'amount': -.08},
            {'seed': [[[100, 290], [140, 290], [140, 330], [100, 330]]], 'pivot': 350, 'amount': .06},
        ],
    },
    'arvore-fonte': {
        # as folhas acesas pelo sol têm a cor da grama: os cachos claros ficam à mão
        'keep': [[[128, 62], [215, 62], [215, 112], [128, 112]], [[208, 88], [236, 88], [236, 112], [208, 112]],
                 [[12, 122], [68, 122], [68, 158], [12, 158]], [[20, 5], [45, 5], [45, 28], [20, 28]],
                 [[78, 335], [128, 335], [128, 300], [122, 250], [130, 218], [100, 218], [90, 260], [78, 300]]],
        'still': [[[78, 335], [128, 335], [128, 300], [122, 250], [130, 218], [100, 218], [90, 260], [78, 300]]],
        'tree': 220, 'wind': (.035, 8, 3),
        'parts': [
            {'seed': [[[10, 15], [60, 15], [60, 40], [10, 40]]], 'pivot': 70, 'amount': .045},  # o alto, à esquerda
            {'seed': [[[40, 75], [90, 75], [90, 110], [40, 110]]], 'pivot': 140, 'amount': .04},
            {'seed': [[[10, 130], [60, 130], [60, 170], [10, 170]]], 'pivot': 200, 'amount': .03},  # o claro de baixo
            {'seed': [[[130, 60], [190, 60], [190, 100], [130, 100]]], 'pivot': 140, 'amount': .05},  # o alto do meio
            {'seed': [[[210, 80], [250, 80], [250, 130], [210, 130]]], 'pivot': 150, 'amount': .045},
            {'seed': [[[290, 90], [350, 90], [350, 130], [290, 130]]], 'pivot': 160, 'amount': .06},  # a ponta do galho
            {'seed': [[[135, 250], [150, 250], [150, 280], [135, 280]]], 'pivot': 300, 'amount': .02},  # a moita do pé
        ],
    },
    # a copa clara tem a cor da grama: o contorno é feito à mão, pela linha escura da beira dela
    'arvore-media': {
        'rule': 'tudo', 'snap': 6,
        'keep': [[[38, 72], [42, 62], [50, 55], [58, 48], [66, 40], [74, 33], [84, 27], [95, 22], [108, 17], [120, 13],
                  [135, 10], [150, 12], [165, 14], [178, 17], [190, 22], [200, 27], [210, 33], [218, 40], [222, 48],
                  [225, 56], [222, 64], [215, 70], [205, 74], [195, 85], [185, 98], [175, 105], [165, 108],
                  [168, 110], [163, 135], [158, 155], [152, 175], [140, 188], [118, 188], [120, 150], [122, 125],
                  [115, 128], [100, 135], [85, 138], [70, 140], [55, 138], [40, 135], [30, 128], [22, 120],
                  [18, 112], [26, 95], [35, 80]]],
        'cut': [{'poly': [[0, 70], [55, 70], [55, 120], [0, 120]], 'rule': 'rosa'},
                {'poly': [[100, 95], [175, 95], [175, 140], [100, 140]], 'rule': 'folha'}],
        'drop': [[[40, 40], [70, 40], [72, 47], [67, 55], [57, 56], [50, 60], [40, 62]],
                 [[50, 20], [95, 20], [88, 32], [78, 36], [72, 40], [50, 40]]],
        'still': [[[122, 118], [160, 112], [156, 150], [150, 170], [140, 188], [118, 188], [120, 150]]],
        'tree': 189, 'wind': (.035, 9, 6),
        'parts': [
            {'seed': [[[60, 50], [100, 50], [100, 70], [60, 70]]], 'pivot': 100, 'amount': .045},  # a esquerda do alto
            {'seed': [[[120, 25], [170, 25], [170, 50], [120, 50]]], 'pivot': 85, 'amount': .05},  # o alto
            {'seed': [[[180, 40], [210, 40], [210, 60], [180, 60]]], 'pivot': 95, 'amount': .055},  # a direita
            {'seed': [[[30, 100], [70, 100], [70, 125], [30, 125]]], 'pivot': 135, 'amount': .03},  # o de baixo, à esquerda
            {'seed': [[[85, 85], [115, 85], [115, 110], [85, 110]]], 'pivot': 130, 'amount': .03},  # o miolo
        ],
    },
    # a cerejeira é rosa e marrom; sai a grama, a moita de trás, o alto da cerca e as pétalas caídas no chão
    'cerejeira': {
        'rule': 'cereja',
        'cut': [{'poly': [[175, 0], [319, 0], [319, 24], [175, 24]], 'rule': 'madeira'}],
        'drop': [[[238, 295], [265, 295], [265, 335], [238, 335]]],
        'tree': 457, 'wind': (.03, 9, 12), 'wood_hue': (14, 45),
        'parts': [
            {'seed': [[[15, 160], [60, 160], [60, 190], [15, 190]]], 'pivot': 215, 'amount': .04},  # a ponta da esquerda
            {'seed': [[[90, 60], [150, 60], [150, 100], [90, 100]]], 'pivot': 150, 'amount': .045},
            {'seed': [[[180, 30], [230, 30], [230, 70], [180, 70]]], 'pivot': 120, 'amount': .05},  # o alto
            {'seed': [[[260, 40], [310, 40], [310, 90], [260, 90]]], 'pivot': 140, 'amount': .045},
            {'seed': [[[120, 150], [180, 150], [180, 190], [120, 190]]], 'pivot': 235, 'amount': .03},  # o miolo
            {'seed': [[[260, 150], [310, 150], [310, 200], [260, 200]]], 'pivot': 250, 'amount': .03},
            {'seed': [[[255, 400], [295, 400], [295, 440], [255, 440]]], 'pivot': 462, 'amount': .07,  # a moita vermelha do pé
             'within': [[[225, 365], [319, 365], [319, 468], [225, 468]]]},
        ],
    },
    # os canteiros: o contorno à mão encostado na beira (o GrabCut), e a pedra que estava junto vira peça dela
    'flores-fonte': {
        'rule': 'tudo', 'snap': 5,
        'keep': [[[18, 50], [30, 40], [45, 33], [60, 30], [68, 25], [72, 15], [88, 10], [100, 5], [110, 12], [118, 25],
                  [130, 30], [140, 38], [150, 50], [148, 65], [140, 80], [130, 92], [110, 102], [90, 106], [70, 108],
                  [50, 103], [35, 95], [25, 85], [15, 70]]],
        'cut': [{'poly': [[60, 0], [125, 0], [125, 32], [60, 32]], 'rule': 'verde'}],
        'wind': (0, 8, 3),
        'parts': [
            {'seed': [[[95, 15], [115, 15], [115, 50], [95, 50]]], 'pivot': 89, 'amount': .07},  # a samambaia
            {'seed': [[[30, 50], [60, 50], [60, 70], [30, 70]]], 'pivot': 95, 'amount': .05},  # as flores da esquerda
            {'seed': [[[60, 72], [90, 72], [90, 85], [60, 85]]], 'pivot': 102, 'amount': .04},
            {'seed': [[[125, 50], [140, 50], [140, 70], [125, 70]]], 'pivot': 95, 'amount': .05},
        ],
    },
    'hortensias': {
        'rule': 'tudo', 'snap': 4,
        'keep': [[[10, 30], [20, 15], [35, 6], [55, 2], [75, 4], [92, 12], [102, 25], [104, 45], [98, 62], [85, 74],
                  [65, 80], [45, 80], [25, 72], [12, 58], [8, 45]]],
        'wind': (0, 9, 7),
        'parts': [
            {'seed': [[[25, 15], [40, 15], [40, 30], [25, 30]]], 'pivot': 75, 'amount': .06},
            {'seed': [[[50, 5], [65, 5], [65, 15], [50, 15]]], 'pivot': 75, 'amount': .07},  # a flor do alto
            {'seed': [[[80, 15], [95, 15], [95, 30], [80, 30]]], 'pivot': 75, 'amount': .06},
            {'seed': [[[45, 50], [70, 50], [70, 65], [45, 65]]], 'pivot': 82, 'amount': .03},
        ],
    },
    'canteiro-dir': {
        'rule': 'tudo', 'snap': 5,
        'keep': [[[20, 105], [35, 75], [60, 68], [85, 60], [95, 45], [110, 28], [125, 18], [150, 10], [185, 10],
                  [192, 60], [192, 110], [175, 120], [150, 135], [130, 148], [100, 152], [60, 152], [25, 145],
                  [10, 130]]],
        'cut': [{'poly': [[118, 8], [194, 8], [194, 114], [150, 114], [124, 100], [116, 60]], 'rule': 'flor'}],
        'drop': [[[146, 8], [194, 8], [194, 80], [146, 80]]],
        'new': {'pedra-canteiro': {'foot': 1262, 'kind': 'scenery', 'at': [915, 1262]}},
        'dest': {'pedra-canteiro': [[[118, 8], [194, 8], [194, 114], [150, 114], [124, 100], [116, 60]]]},
        'wind': (0, 8, 18),
        'parts': [
            {'seed': [[[100, 40], [115, 40], [115, 60], [100, 60]]], 'pivot': 80, 'amount': .04},  # a moita atrás da pedra
            {'seed': [[[60, 75], [100, 75], [100, 95], [60, 95]]], 'pivot': 115, 'amount': .06},  # as vermelhas
            {'seed': [[[120, 90], [140, 90], [140, 105], [120, 105]]], 'pivot': 115, 'amount': .05},
            {'seed': [[[20, 115], [60, 115], [60, 135], [20, 135]]], 'pivot': 150, 'amount': .05},  # as amarelas
            {'seed': [[[80, 120], [120, 120], [120, 140], [80, 140]]], 'pivot': 150, 'amount': .045},
        ],
    },
    # o estandarte: a vara parada e o pano que balança por baixo; a pedra do muro em volta volta para o muro
    'estandarte': {
        'rule': 'pedra',
        'drop': [[[0, 0], [85, 0], [85, 7], [0, 7]]],
        'dest': {'muro-baixo-2': [[[0, 0], [85, 0], [85, 117], [0, 117]]]},
        'wind': (0, 8, 18), 'still': [[[0, 0], [85, 0], [85, 24], [0, 24]]],
        'parts': [{'seed': [[[25, 30], [60, 30], [60, 90], [25, 90]]], 'pivot': 20, 'amount': -.12, 'period': 8,
                   'phase': 18}],
    },
}


def snap(tile, keep, band):
    sure = nd.binary_erosion(keep, iterations=band)
    near = nd.binary_dilation(keep, iterations=band)
    mask = np.full(keep.shape, cv2.GC_BGD, np.uint8)
    mask[near] = cv2.GC_PR_BGD
    mask[keep] = cv2.GC_PR_FGD
    mask[sure] = cv2.GC_FGD
    mask[tile[..., 3] == 0] = cv2.GC_BGD
    img = np.ascontiguousarray(tile[..., 2::-1]).astype(np.uint8)
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(img, mask, None, bgd, fgd, 6, cv2.GC_INIT_WITH_MASK)
    return (mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD)


def plant_mask(tile, spec):
    op = tile[..., 3] > 0
    shape = op.shape
    bg = RULES[spec.get('rule', 'folha')](tile) & op
    for zone in spec.get('zones', []):  # um trecho com a sua regra (o muro atrás do tronco)
        z = poly_mask(shape, [zone['poly']])
        bg = np.where(z, RULES[zone['rule']](tile) & op, bg)
    keep = poly_mask(shape, spec.get('keep', []))
    drop = poly_mask(shape, spec.get('drop', []))
    bg &= ~keep
    raw = bg.copy()
    # a beira clara da folha é um fio de 1 px; o fundo de verdade aparece em manchas de 3 px ou mais
    core = nd.binary_opening(bg, structure=nd.generate_binary_structure(2, 1), iterations=spec.get('open', 1))
    bg &= nd.binary_dilation(core, iterations=1)
    # o fio de grama que sobrou na beira do recorte antigo encosta no vazio: sai também
    rim = ~op
    for _ in range(2):
        rim |= raw & nd.binary_dilation(rim, iterations=1)
    bg |= rim & op
    lab, n = nd.label(bg)
    if n:
        sizes = nd.sum(bg, lab, range(1, n + 1))
        bg = np.isin(lab, 1 + np.flatnonzero(sizes >= spec.get('min_gap', 6)))
    if spec.get('snap'):  # o contorno feito à mão encosta na linha escura da beira (o GrabCut, numa faixa de N px)
        bg = op & ~snap(tile, keep, spec['snap'])
    bg |= drop & op
    for zone in spec.get('cut', []):  # dentro do que é planta, o que tem a cor do fundo (a flor de outro canteiro)
        cut = poly_mask(shape, [zone['poly']]) & RULES[zone['rule']](tile) & op
        bg |= cut
        drop |= cut
    plant = op & ~bg
    # migalhas de planta soltas no fundo viram fundo; buraquinhos na planta são planta
    lab, n = nd.label(plant)
    if n:
        sizes = nd.sum(plant, lab, range(1, n + 1))
        plant = np.isin(lab, 1 + np.flatnonzero(sizes >= spec.get('min_crumb', 30)))
    holes = op & ~plant & ~drop
    lab, n = nd.label(holes)
    if n:
        sizes = nd.sum(holes, lab, range(1, n + 1))
        plant |= np.isin(lab, 1 + np.flatnonzero(sizes <= 3))
    if not spec.get('snap'):
        plant |= keep & op & ~drop
    return plant


def split_parts(tile, plant, spec):
    """Os blocos da copa: o divisor de águas pelo escuro entre os cachos, a partir das sementes de cada bloco."""
    parts = spec.get('parts', [])
    if not parts:
        return []
    H, S, V = hsv(tile)
    still = poly_mask(plant.shape, spec.get('still', []))  # o tronco e os galhos grossos, parados na base
    lo, hi = spec.get('wood_hue', (0, 45))
    wood = plant & (((H >= lo) & (H < hi) & (S > .35) & (V < .85)) | still) & ~poly_mask(plant.shape, spec.get('leafy', []))
    movable = plant & ~wood
    markers = np.zeros(plant.shape, np.int32)
    for i, part in enumerate(parts, 1):
        markers[poly_mask(plant.shape, part['seed']) & movable] = i
    grey = (255 - (V * 255)).astype(np.uint8)  # o escuro é o vale entre os cachos
    grey[~movable] = 255  # o tronco e o vazio não puxam folha para lado nenhum
    img = cv2.cvtColor(cv2.GaussianBlur(grey, (3, 3), 0), cv2.COLOR_GRAY2BGR)
    cv2.watershed(img, markers)
    labels = np.where(movable, markers, 0)
    labels[labels < 0] = 0
    # cada cacho fica só com os pedaços ligados à semente; o pedaço solto vai para o cacho mais perto dele
    joined = np.zeros_like(labels)
    for i, part in enumerate(parts, 1):
        m = labels == i
        lab, _ = nd.label(m)
        hit = np.unique(lab[poly_mask(plant.shape, part['seed']) & m])
        joined[m & np.isin(lab, hit[hit > 0])] = i
    orphan = movable & (joined == 0)
    if orphan.any() and joined.any():
        _, (iy, ix) = nd.distance_transform_edt(joined == 0, return_indices=True)
        joined[orphan] = joined[iy[orphan], ix[orphan]]
    labels = joined
    out = []
    for i, part in enumerate(parts, 1):
        m = labels == i
        lim = part.get('within')
        if lim:
            m &= poly_mask(plant.shape, lim)
        out.append(m)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--prova', type=Path, help='a pasta das imagens de conferência')
    ap.add_argument('--so-prova', action='store_true', help='só as imagens, sem gravar os arquivos do jogo')
    args = ap.parse_args()

    names = [Path(f).name for f in git_files()]
    plan = json.loads(git_bytes('cardline/web/praca/largo/' + next(n for n in names if n.startswith('cena-'))))
    ground = np.asarray(Image.open(io.BytesIO(git_bytes('cardline/web/praca/largo/' + plan['ground']))).convert('RGBA')).copy()
    atlas = np.asarray(Image.open(io.BytesIO(git_bytes('cardline/web/praca/largo/' + plan['atlas']))).convert('RGBA'))
    records = plan['records']
    origin = {p['id']: (p['x'], p['y']) for p in records}
    tiles = {}
    for p in records:
        u, v, w, h = p['rect']
        tiles[p['id']] = atlas[v:v + h, u:u + w].copy()
    before = compose(ground, records, tiles)

    new_records, created = [], []
    for p in records:
        spec = SPEC.get(p['id'])
        if not spec:
            continue
        tile = tiles[p['id']]
        raw = tile.copy()
        plant = plant_mask(tile, spec)
        RAW[p['id']] = (raw, spec, plant.copy())
        gone = (tile[..., 3] > 0) & ~plant
        # o fundo vai para o chão ou para a peça que ele é
        dest = np.zeros(plant.shape, object)
        dest[:] = 'chao'
        for target, polys in spec.get('dest', {}).items():
            dest[poly_mask(plant.shape, polys)] = target
        for target in set(dest[gone].tolist()):
            sel = gone & (dest == target)
            if target == 'chao':
                paste_ground(ground, tile, sel, p['x'], p['y'])
            else:
                q = next((r for r in records + [c for _, c in created] if r['id'] == target), None)
                if q is None:  # a peça nova (a pedra que estava no canteiro)
                    q = {'id': target, 'x': p['x'], 'y': p['y'], **spec['new'][target]}
                    created.append((p['id'], q))
                    tiles[target] = np.zeros_like(tile)
                    origin[target] = origin[p['id']]
                tiles[target] = paste_tile(q, tiles[target], tile, sel, p['x'], p['y'])
        tile[~plant] = 0
        # as divisões: um pedaço da planta vira outra peça, com o seu pé
        for nid, sub in spec.get('split', {}).items():
            sel = poly_mask(plant.shape, [sub['poly']]) & plant
            piece = np.zeros_like(tile)
            piece[sel] = tile[sel]
            tile[sel] = 0
            plant &= ~sel
            rec = {'id': nid, 'x': p['x'], 'y': p['y'], 'foot': sub['foot'], 'kind': sub.get('kind', 'scenery'),
                   'at': sub['at']}
            tiles[nid] = piece
            origin[nid] = origin[p['id']]
            new_records.append((p['id'], rec, sub))
        tiles[p['id']] = tile
    for after, rec in created:
        records.insert(records.index(next(r for r in records if r['id'] == after)), rec)
    for after, rec, sub in new_records:
        records.insert(records.index(next(r for r in records if r['id'] == after)), rec)
        SPEC[rec['id']] = sub
    # corta a sobra transparente de cada peça mexida
    for p in records:
        if p['id'] in SPEC or any(p['id'] in s.get('dest', {}) for s in SPEC.values()):
            tile = tiles[p['id']]
            ys, xs = np.nonzero(tile[..., 3])
            assert len(xs), f"a peça {p['id']} ficou vazia"
            x0, y0 = xs.min(), ys.min()
            tiles[p['id']] = tile[y0:ys.max() + 1, x0:xs.max() + 1]
            p['x'] += int(x0); p['y'] += int(y0)
            for part in SPEC.get(p['id'], {}).get('parts', []):
                part['_shift'] = (int(x0), int(y0))
    # os blocos, depois da peça já no lugar dela
    part_tiles = {}
    for p in records:
        spec = SPEC.get(p['id'])
        if not spec or not spec.get('parts'):
            continue
        tile = tiles[p['id']]
        plant = tile[..., 3] > 0
        sx, sy = spec['parts'][0]['_shift']
        shifted = {k: [[[x - sx, y - sy] for x, y in poly] for poly in spec.get(k, [])] for k in ('still', 'leafy')}
        parts = [{**part, 'seed': [[[x - sx, y - sy] for x, y in poly] for poly in part['seed']],
                  **({'within': [[[x - sx, y - sy] for x, y in poly] for poly in part['within']]} if 'within' in part else {})}
                 for part in spec['parts']]
        masks = split_parts(tile, plant, {**spec, **shifted, 'parts': parts})
        part_tiles[p['id']] = []
        for part, m in zip(spec['parts'], masks):
            ys, xs = np.nonzero(m)
            x0, y0 = xs.min(), ys.min()
            sub = np.zeros_like(tile)
            sub[m] = tile[m]
            sub = sub[y0:ys.max() + 1, x0:xs.max() + 1]
            part_tiles[p['id']].append((sub, p['x'] + int(x0), p['y'] + int(y0), part, m))

    after = compose(ground, records, tiles)
    diff = np.abs(before[..., :3].astype(int) - after[..., :3].astype(int)).max()
    print('diferença da cena parada (antes da compressão):', diff)

    if args.prova:
        proof(args.prova, tiles, part_tiles, records, before, after)
    if args.so_prova:
        return
    write(ground, records, tiles, part_tiles, plan, origin)


def compose(ground, records, tiles):
    out = Image.fromarray(ground.copy())
    for p in sorted(records, key=lambda r: r['foot']):
        if p['id'] == 'laranja':
            continue
        out.alpha_composite(Image.fromarray(tiles[p['id']]), (p['x'], p['y']))
    return np.asarray(out)


def paste_ground(ground, tile, sel, x, y):
    h, w = sel.shape
    region = Image.fromarray(ground[y:y + h, x:x + w].copy())
    over = np.zeros_like(tile)
    over[sel] = tile[sel]
    region.alpha_composite(Image.fromarray(over))
    ground[y:y + h, x:x + w] = np.asarray(region)


def paste_tile(q, qtile, tile, sel, x, y):
    """Junta os pixels do fundo na peça que eles são (o muro), aumentando o retângulo dela se precisar."""
    h, w = sel.shape
    qh, qw = qtile.shape[:2]
    x0, y0 = min(q['x'], x), min(q['y'], y)
    x1, y1 = max(q['x'] + qw, x + w), max(q['y'] + qh, y + h)
    big = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
    big[q['y'] - y0:q['y'] - y0 + qh, q['x'] - x0:q['x'] - x0 + qw] = qtile
    view = big[y - y0:y - y0 + h, x - x0:x - x0 + w]
    view[sel] = tile[sel]
    q['x'], q['y'] = int(x0), int(y0)
    return big


def proof(folder: Path, tiles, part_tiles, records, before, after):
    folder.mkdir(parents=True, exist_ok=True)
    Image.fromarray(before).save(folder / 'cena-antes.png')
    Image.fromarray(after).save(folder / 'cena-depois.png')
    colors = [(230, 60, 60), (60, 160, 230), (240, 200, 40), (160, 80, 220), (40, 200, 120), (240, 130, 40),
              (220, 80, 170), (90, 220, 220), (150, 150, 40), (255, 255, 255)]
    for pid, (raw, spec, plant) in RAW.items():  # os polígonos sobre a peça original, para acertar à mão
        cut = raw.copy()
        cut[~plant] = (255, 0, 255, 255)
        cut[raw[..., 3] == 0] = (40, 40, 40, 255)
        k = 3 if raw.shape[1] < 400 else 2
        big = Image.fromarray(cut).resize((cut.shape[1] * k, cut.shape[0] * k), Image.NEAREST)
        from PIL import ImageDraw
        d = ImageDraw.Draw(big)
        for v in range(0, max(cut.shape[:2]), 20):
            d.line([(v * k, 0), (v * k, big.height)], fill=(0, 255, 255) if v % 100 else (255, 255, 255))
            d.line([(0, v * k), (big.width, v * k)], fill=(0, 255, 255) if v % 100 else (255, 255, 255))
            d.text((v * k + 2, 2), str(v), fill=(255, 255, 0)); d.text((2, v * k + 2), str(v), fill=(255, 255, 0))
        big.save(folder / f'{pid}-corte.png')
        k = 3 if raw.shape[1] < 400 else 2
        im = Image.new('RGBA', (raw.shape[1], raw.shape[0]), (255, 0, 255, 255))
        im.alpha_composite(Image.fromarray(raw))
        im = np.ascontiguousarray(np.asarray(im.resize((im.width * k, im.height * k), Image.NEAREST))[..., :3])
        for key, color in (('keep', (0, 255, 0)), ('drop', (255, 0, 0)), ('still', (255, 160, 0))):
            for poly in spec.get(key, []):
                cv2.polylines(im, [np.array(poly, np.int32).reshape(-1, 2) * k], True, color, 1)
        for zone in spec.get('zones', []):
            cv2.polylines(im, [np.array(zone['poly'], np.int32).reshape(-1, 2) * k], True, (0, 255, 255), 1)
        for part in spec.get('parts', []):
            for poly in part['seed']:
                cv2.polylines(im, [np.array(poly, np.int32).reshape(-1, 2) * k], True, (255, 255, 255), 1)
        Image.fromarray(im).save(folder / f'{pid}-poligonos.png')
    for p in records:
        if p['id'] not in SPEC and p['id'] not in part_tiles:
            continue
        tile = tiles[p['id']]
        bg = Image.new('RGBA', (tile.shape[1], tile.shape[0]), (255, 0, 255, 255))
        bg.alpha_composite(Image.fromarray(tile))
        k = 2 if tile.shape[1] < 450 else 1
        bg.resize((bg.width * k, bg.height * k), Image.NEAREST).save(folder / f"{p['id']}.png")
        if p['id'] in part_tiles:
            vis = tile.astype(np.float32).copy()
            for i, (_, _, _, _, m) in enumerate(part_tiles[p['id']]):
                vis[m, :3] = vis[m, :3] * .45 + np.array(colors[i % len(colors)]) * .55
            im = Image.new('RGBA', bg.size and (tile.shape[1], tile.shape[0]), (30, 30, 30, 255))
            im.alpha_composite(Image.fromarray(vis.astype(np.uint8)))
            im.resize((im.width * k, im.height * k), Image.NEAREST).save(folder / f"{p['id']}-blocos.png")


def sway_terms(spec, part, i, y0):
    """O vento de um bloco: o da árvore toda (do pé dela) somado ao do cacho (do galho dele), em y da pintura."""
    amount, period, phase = spec.get('wind', (.02, 10, 0))
    terms = []
    if 'tree' in spec:
        terms.append([spec['tree'] + y0, amount, period, phase])
    own_period = part.get('period', 6 + (i * 3) % 5)
    own_phase = part.get('phase', phase + 5 + i * 7)
    gain = 1 if 'period' in part else GAIN
    terms.append([part['pivot'] + y0, part['amount'] * gain, own_period, own_phase])
    return [[int(a), round(float(b), 4), c, d] for a, b, c, d in terms]


GAIN = 1.6  # o balanço de cada cacho, por cima do da árvore (medido no celular: menos que isto não se vê)


def pack(sheets):
    """Empacota as peças em prateleiras de 2048 de largura, a mais alta primeiro, com 2 px de folga."""
    width, pad = 2048, 2
    order = sorted(range(len(sheets)), key=lambda i: -sheets[i].shape[0])
    x = y = shelf = pad
    spots = [None] * len(sheets)
    for i in order:
        h, w = sheets[i].shape[:2]
        if x + w + pad > width:
            x, y, shelf = pad, shelf + pad, shelf + pad
        spots[i] = (x, y)
        x += w + pad
        shelf = max(shelf, y + h)
    atlas = np.zeros((shelf + pad, width, 4), np.uint8)
    for (x, y), sheet in zip(spots, sheets):
        atlas[y:y + sheet.shape[0], x:x + sheet.shape[1]] = sheet
    return atlas, spots


def bleed(arr):
    """A cor do pixel opaco mais perto vai para o transparente em volta: a compressão mistura os vizinhos de 2 em 2 e,
    sem isso, a beira de cada folha ganharia um halo da cor do vazio."""
    if arr.shape[2] < 4:
        return arr
    clear = arr[..., 3] == 0
    _, (iy, ix) = nd.distance_transform_edt(clear, return_indices=True)
    out = arr.copy()
    out[..., :3] = arr[iy, ix, :3]
    return out


def seal(ground, records, tiles):
    """O chão escondido rente ao fundo que aparece entre as folhas ganha a cor dele, para a compressão não puxar o
    verde inventado de baixo da copa para a beira do vão."""
    cover = np.zeros(ground.shape[:2], bool)
    for p in records:
        if p['id'] == 'laranja':
            continue
        t = tiles[p['id']]
        h, w = t.shape[:2]
        cover[p['y']:p['y'] + h, p['x']:p['x'] + w] |= t[..., 3] == 255
    ring = cover & nd.binary_dilation(~cover, iterations=2)
    _, (iy, ix) = nd.distance_transform_edt(cover, return_indices=True)
    out = ground.copy()
    out[ring] = ground[iy[ring], ix[ring]]
    return out


def webp(arr) -> tuple[bytes, str]:
    buf = io.BytesIO()
    Image.fromarray(bleed(arr)).save(buf, 'WEBP', quality=QUALITY, method=6, exact=True)
    data = buf.getvalue()
    return data, hashlib.sha256(data).hexdigest()[:9]


QUALITY = 92


def write(ground, records, tiles, part_tiles, plan, origin):
    sheets, owners = [], []
    for p in records:
        sheets.append(tiles[p['id']]); owners.append((p, None))
        for i, (sub, x, y, part, m) in enumerate(part_tiles.get(p['id'], [])):
            sheets.append(sub); owners.append((p, (i, x, y, part)))
    atlas, spots = pack(sheets)
    for p in records:
        p.pop('parts', None)
    for (p, part), (u, v), sheet in zip(owners, spots, sheets):
        rect = [int(u), int(v), int(sheet.shape[1]), int(sheet.shape[0])]
        if part is None:
            p['rect'] = rect
            continue
        i, x, y, spec_part = part
        spec = SPEC[p['id']]
        p.setdefault('parts', []).append({'rect': rect, 'x': x, 'y': y,
                                          'sway': sway_terms(spec, spec_part, i, origin[p['id']][1])})
    # cada fruta vai com o cacho que a segura
    tree = next((p for p in records if p['kind'] == 'fruittree'), None)
    if tree and tree['id'] in part_tiles:
        for f in plan['fruits']:
            best = None
            for i, (_, _, _, _, m) in enumerate(part_tiles[tree['id']]):
                lx, ly = f['x'] - tree['x'], f['y'] - tree['y']
                ys, xs = np.nonzero(m)
                d = np.min(np.hypot(xs - lx, ys - ly))
                if best is None or d < best[0]:
                    best = (d, i)
            f['part'] = best[1]
    plan['records'] = records
    ground_bytes, gsha = webp(seal(ground, records, tiles)[..., :3].copy())
    atlas_bytes, asha = webp(atlas)
    old = [f for f in ART.iterdir() if re.match(r'(chao|pecas|cena)-[0-9a-f]{9}\.(webp|json)$', f.name)]
    plan['ground'], plan['atlas'] = f'chao-{gsha}.webp', f'pecas-{asha}.webp'
    line = lambda o: json.dumps(o, ensure_ascii=False)
    text = ('{\n  "ground": ' + line(plan['ground']) + ',\n  "atlas": ' + line(plan['atlas']) + ',\n  "records": [\n'
            + ',\n'.join('    ' + line(r) for r in records) + '\n  ],\n  "fruits": [\n'
            + ',\n'.join('    ' + line(f) for f in plan['fruits']) + '\n  ]\n}\n')
    assert json.loads(text) == plan
    csha = hashlib.sha256(text.encode()).hexdigest()[:9]
    for f in old:
        f.unlink()
    (ART / plan['ground']).write_bytes(ground_bytes)
    (ART / plan['atlas']).write_bytes(atlas_bytes)
    (ART / f'cena-{csha}.json').write_text(text)
    js = JS.read_text()
    JS.write_text(re.sub(r"cena-[0-9a-f]{9}\.json", f'cena-{csha}.json', js))
    print('gravado:', plan['ground'], plan['atlas'], f'cena-{csha}.json', 'atlas', atlas.shape[1], 'x', atlas.shape[0])


if __name__ == '__main__':
    main()
