"""O desenho do bichinho: sprites de 24×24 pixels, com a luz e a sombra dos jogos de 16 bits, gerados da semente dele,
do corpo, do elemento, da fase, das formas, do brilho e do equipamento.

- **O corpo** (`BODIES`): nove famílias, cada uma com o desenho dela (a bolota, o bípede, o de quatro patas, a ave, a
  serpente, o fantasma, o inseto, o golem e o anfíbio). O elemento com que ele nasce pesa no sorteio (o da Maré sai mais
  anfíbio, o da Sombra mais fantasma), e o corpo não muda depois: o elemento muda a cor e o enfeite, não o corpo.
- **A semente** decide as medidas (a altura, a largura, a cabeça, as pernas), as orelhas, a cauda, os olhos, a boca, o
  desenho da pele e o desvio da cor. São milhões de combinações: dois bichinhos iguais são raros.
- **A luz** vem de cima e da esquerda. Cada parte grande é um volume, e a distância até a borda dá a curva dele: o meio
  na cor do corpo, a borda de cima clara, a de baixo escura e um brilho perto do alto. As partes finas (pernas, caudas,
  chifres) recebem a luz pelo lado. O contorno é escuro embaixo e da cor do corpo em cima, como nos jogos de 16 bits.
- **A fase** dá o tamanho e o que já apareceu: o filhote é pequeno e sem orelhas; o jovem ganha as orelhas e a primeira
  forma; o adulto, a cauda, os braços e a marca do jeito como foi criado; o veterano, a segunda forma.
- **As formas** (o que o treino mais puxou) mudam o corpo: braços fortes, a pedra na testa, a cauda longa, as asas, o
  casco, a barriga. O jeito deixa uma marca: as bochechas do dengoso, a faixa do disciplinado, os espinhos do arisco, a
  lua do sereno.
- **O brilho** (`shiny`): a versão rara, com outra cor e os detalhes dourados (a página põe as faíscas em volta).
- **O equipamento** aparece no corpo, nas cores do material: o elmo na cabeça, os óculos nos olhos, o lenço no pescoço,
  o amuleto no peito, as luvas nas mãos e as botas nos pés.
- **A raridade** do gacha aparece no corpo, uma coisa a mais por estrela: as pontas das orelhas e da cauda na cor do
  enfeite (incomum), as marcas dos lados (raro), os olhos que brilham (épico) e, no lendário, os olhos de ouro (a
  página põe a auréola).
- **As cartas de origem** dão a cor: a da arte da carta escolhida vai para o enfeite (ou para a barriga, quando o
  enfeite já é a cor do segundo elemento).
- **O jeito de cada um** (`quirks`, sorteados no nascimento, não da espécie): uma orelha caída, a mancha de um lado só,
  o dente torto e, raro, os olhos de duas cores. Os iguais da mesma espécie se distinguem por eles.
- **A história** (`marks`): as cicatrizes das lutas perdidas, a barriga de quem come bem (ou o magrinho), os pelos
  brancos do veterano e a medalha do recorde da defesa.
- **A forma rara** (`rare`, do adulto em diante): o desenho que só ela tem (`RARE_LOOKS`): as asas de fogo, de pétala
  ou de raio, a lava nas rachaduras, as barbatanas, a cauda de peixe, a casca e a coroa de folhas, as esferas de luz, o
  manto rasgado, o terceiro olho, as placas de pedra, os punhos de cristal.
- **Os talentos** (`talents`): cada um deixa uma marca, numa tinta clara de contorno escuro: a pulseira do Golpe
  duplo, o monóculo do Olho de águia, o alvo do Golpe certeiro, os riscos do Ímpeto, a pinta na testa do Foco, as
  ombreiras da Pele de pedra, a estrela do Brilho e o emblema do elemento.

Cada quadro são 24 linhas de 24 caracteres: `.` é vazio, e os outros são o índice da cor na paleta em base 36 (`1` é a
primeira cor, `a` a décima). A página só pinta os quadros (`app.js`, "o bichinho"); o desenho mora aqui para ser testado e
para o mesmo bichinho sair igual em qualquer tela.

Os bichinhos são criações do cardline: nenhum imita personagem de jogo ou de desenho.
"""

from __future__ import annotations

import colorsys
import functools
import math
import random
from collections import deque

from cardline import petcuia, petunique

SIZE = globals().get("_SIZE", 24)  # o quadro: 24×24; o do lendário, 32×32, é este módulo carregado de novo (`_grand`)
CX = SIZE // 2  # o eixo do espelho: entre as colunas 11 e 12 (no quadro de 24)
FLOOR = SIZE - 2  # a última linha do corpo (os pés); a de baixo fica para o contorno
GRAND = SIZE > 24  # o quadro do lendário (19/11/2026: "faz o lendário"), com o pixel nativo, nunca ampliado
ZOOM = 1.2 if GRAND else 1.0  # o corpo do lendário é maior que o dos outros na mesma fase, e sobra quadro para as cartas
GRAND_SIZE = 32
EMPTY = "."
# a paleta: um caractere por cor, em base 36
LINE, DEEP, SHADE, BASE, LIGHT, SHINE = "1", "2", "3", "4", "5", "6"
ACC_D, ACC, ACC_L = "7", "8", "9"
BELLY, BELLY_D = "a", "b"
WHITE, PUPIL, CHEEK, SELOUT = "c", "d", "e", "f"
GEAR_D, GEAR, GEAR_L, GEM = "g", "h", "i", "j"
SPARK = "k"
GLOW, GLOW_L, ODD, SCAR, GREY = "l", "m", "n", "o", "p"  # o olho que brilha, o olho de outra cor, a cicatriz e o pelo branco
MEDAL_D, MEDAL, MEDAL_L, RIBBON = "q", "r", "s", "t"
TALENT, TALENT_D = "u", "v"  # a tinta das marcas dos talentos: clara, com o contorno escuro
HAT_D, HAT, HAT_L = "w", "x", "y"  # o chapéu comprado
GLOW_D = "z"  # o escuro da cor da raridade (19/11/2026): as peças grandes do raro, do épico e do lendário têm volume
COLORS = 35
RARITY_TIER = {"comum": 0, "incomum": 1, "raro": 2, "epico": 3, "lendario": 4}
# a cor de cada raridade (as mesmas da revelação do ovo): as marcas dela e os olhos acesos do épico e do lendário
GLOWS = {"incomum": ("#3fb24a", "#b8f0b0"), "raro": ("#3a8ee6", "#c4e0ff"), "epico": ("#a855e8", "#ead2ff"),
         "lendario": ("#f2b632", "#fff4c4")}
JEWELS = (350, 205, 145, 280, 95, 175, 320)  # o rubi, a safira, a esmeralda, a ametista, o peridoto, a água-marinha, o rosa (o topázio
# saiu em 19/11/2026: no ouro do lendário, a carta e as peças dele viravam uma mancha dourada)
GLOW_DARK = {"incomum": "#1f6e2c", "raro": "#1d4f9c", "epico": "#5e2296", "lendario": "#9a6410"}  # o escuro de cada uma
ODD_EYES = ("#e8a020", "#3a8ee6", "#3cb86a", "#d84a4a")  # a cor do olho diferente
MEDALS = {"bronze": ("#6e3a14", "#c27a3a", "#f2b47c"), "prata": ("#4a5260", "#a8b4c2", "#f2f7fc"),
          "ouro": ("#7a4e00", "#e8b020", "#fff0a0")}

# a cor de cada rampa em cada nível de luz: 0 é a sombra funda e 4, o brilho
RAMPS = {
    "B": (DEEP, SHADE, BASE, LIGHT, SHINE),  # o corpo
    "L": (DEEP, SHADE, BASE, LIGHT, LIGHT),  # braços, pernas e caudas
    "P": (BELLY_D, BELLY_D, BELLY, BELLY, SHINE),  # a barriga e as manchas claras
    "Q": (DEEP, DEEP, SHADE, SHADE, BASE),  # as manchas escuras
    "A": (ACC_D, ACC_D, ACC, ACC_L, ACC_L),  # o enfeite (chama, folha, crista, cristal)
    "W": (SHADE, BASE, LIGHT, SHINE, SHINE),  # asas e membranas
    "H": (BELLY_D, BELLY_D, BELLY, SHINE, SHINE),  # chifre, osso e bico claro
    "G": (GEAR_D, GEAR_D, GEAR, GEAR_L, GEAR_L),  # o equipamento
    "R": (GLOW_D, GLOW, GLOW, GLOW_L, GLOW_L),  # as marcas e as peças da raridade
}
LIT_LINE = {"A": ACC_D, "G": GEAR_D}  # o contorno do lado da luz; o resto usa SELOUT

# o tom (graus), a saturação e a luz do corpo de cada elemento, e o tom do enfeite quando ele só tem um elemento
TONES = {"brasa": (8, .74, .52), "mare": (210, .62, .54), "folha": (118, .44, .47), "raio": (46, .84, .55),
         "sombra": (270, .42, .52), "rocha": (205, .16, .58), "neutro": (34, .32, .70)}
ACCENTS = {"brasa": 42, "mare": 186, "folha": 82, "raio": 200, "sombra": 312, "rocha": 176}
BODIES = {"bolota": "Bolota", "bipede": "Bípede", "quadrupede": "Quadrúpede", "ave": "Ave", "serpente": "Serpente",
          "fantasma": "Fantasma", "inseto": "Inseto", "golem": "Golem", "anfibio": "Anfíbio"}
# o peso de cada corpo no sorteio, pelo elemento com que ele nasce (os outros corpos pesam BODY_REST)
BODY_WEIGHTS = {
    "brasa": {"bipede": 3, "quadrupede": 2, "serpente": 2, "bolota": 1, "ave": 1, "golem": 1},
    "mare": {"anfibio": 3, "serpente": 2, "bolota": 2, "ave": 1, "fantasma": 1},
    "folha": {"quadrupede": 3, "inseto": 2, "anfibio": 2, "bolota": 2, "bipede": 1},
    "raio": {"ave": 3, "inseto": 2, "quadrupede": 2, "bolota": 1, "bipede": 1},
    "sombra": {"fantasma": 3, "serpente": 2, "bipede": 1, "ave": 1, "bolota": 1, "inseto": 1},
    "rocha": {"golem": 3, "bipede": 2, "quadrupede": 2, "bolota": 1, "inseto": 1},
    "neutro": {"bolota": 3},
}
BODY_REST = .5
EARS = ("nenhuma", "ponta", "redonda", "longa", "chifre", "antena", "topete", "barbatana")
TAILS = ("nenhuma", "toco", "longa", "espiral", "chama", "tufo")
ARMS = ("nenhum", "cotoco", "erguido")
EYES = ("ponto", "alto", "olhao", "brilho", "fenda", "ciclope")
MOUTHS = ("traco", "gato", "presa", "sorriso", "bico")
PATTERNS = ("barriga", "pintas", "listras", "liso", "mascara", "meia", "capuz")
STAGE_SCALE = {"filhote": .62, "jovem": .76, "adulto": .9, "veterano": 1.0}
DIMS = STAGE_SCALE  # as fases que existem (os testes e o pet.py usam o nome antigo)
POSES = ("idle", "blink", "happy", "eat", "sleep", "angry", "sad", "watch", "walk", "attack", "guard", "hurt")
TWO = frozenset({"idle", "happy", "eat", "sleep", "watch", "walk"})  # as poses de dois quadros
OLDER = {"filhote": 0, "jovem": 1, "adulto": 2, "veterano": 3}
# o equipamento: o tipo, onde fica e os três desenhos de cada um (gear.py dá os nomes e as cores)
GEAR_KINDS = ("elmo", "oculos", "lenco", "amuleto", "luvas", "botas")
# os vinte únicos (`petunique.UNIQUES`) têm o desenho deles no corpo (`_gear_unico`): o número do desenho passa de
# UNIQUE_SHAPE, um para cada, e o item comum continua nos três desenhos do tipo. Os oito de 02/12/2026 (`petunique.NEW`)
# vêm primeiro e os doze de 17/11/2026 depois, para o número de cada um não mudar quando a lista cresce
UNIQUE_SHAPE = 8
UNIQUE_LOOKS = petunique.NEW + tuple(k for k in petunique.UNIQUES if k not in petunique.NEW)


def unique_shape(key: str | None) -> int | None:
    """O número do desenho do único novo no corpo (ou None, para o desenho do tipo)."""
    return UNIQUE_SHAPE + UNIQUE_LOOKS.index(key) if key in UNIQUE_LOOKS else None


def _gear_shape(shape) -> int:
    shape = int(shape)
    return shape if UNIQUE_SHAPE <= shape < UNIQUE_SHAPE + len(UNIQUE_LOOKS) else shape % 3


# --- as cores -------------------------------------------------------------------------------------

def _hex(h: float, s: float, l: float) -> str:  # noqa: E741 - h, s, l são os nomes de sempre
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360, max(0.0, min(1.0, l)), max(0.0, min(1.0, s)))
    return f"#{round(r * 255):02x}{round(g * 255):02x}{round(b * 255):02x}"


def _toward(h: float, target: float, amount: float) -> float:
    """Gira o tom na direção de `target` (as sombras puxam para o azul e o brilho para o amarelo, como na pintura)."""
    diff = (target - h + 540) % 360 - 180
    return h + max(-amount, min(amount, diff))


def body_of(seed: int, element: str) -> str:
    """O corpo com que ele nasce: o elemento pesa no sorteio, e todo corpo pode sair de todo elemento."""
    weights = BODY_WEIGHTS.get(element, BODY_WEIGHTS["neutro"])
    keys = list(BODIES)
    return random.Random(seed ^ 0xB0D1).choices(keys, [weights.get(k, BODY_REST) for k in keys])[0]


def palette(seed: int, element: str, element2: str | None = None, shiny: bool = False,
            gear: tuple[str, ...] | None = None, rarity: str = "comum", origin: tuple[float, ...] | None = None,
            medal: str | None = None, paint: tuple[float, float, float] | None = None,
            hat: tuple[str, str, str] | None = None) -> list[str]:
    """As cores do bichinho: a rampa do corpo no tom do elemento (desviado pela semente), o enfeite no tom do segundo
    elemento (ou no da arte da carta de origem, ou no do enfeite do elemento), a barriga, os olhos, o contorno, as
    quatro cores do equipamento e as da raridade, do jeito e da história. O brilhante gira o tom do corpo e ganha o
    enfeite dourado. `origin`: o tom (em graus) da arte de cada carta de origem."""
    rng = random.Random(seed ^ 0xC0105)
    h, s, l = TONES.get(element, TONES["neutro"])  # noqa: E741
    h += rng.uniform(-18, 18)
    s = max(.1, s + rng.uniform(-.1, .1))
    l += rng.uniform(-.05, .05)  # noqa: E741
    turn = rng.choice((150, 180, 210, 40, -40))
    belly_h = h + rng.uniform(-30, 30)
    if paint:  # a tinta comprada: o corpo no tom dela (o enfeite e a barriga continuam dele)
        h, s, l = paint  # noqa: E741
    origin = tuple(origin or ())
    card_accent = bool(origin) and not (element2 and element2 in TONES and element2 != element)
    if origin[1 if card_accent else 0:]:  # a outra cor da carta vai para a barriga
        belly_h = origin[1 if card_accent else 0]
    if element2 and element2 in TONES and element2 != element:
        ah, asat, al = TONES[element2]
        asat, al = max(.5, asat), min(.62, al + .04)
    elif card_accent:  # o enfeite na cor da arte da carta de onde ele veio
        ah, asat, al = origin[0], .78, .56
    elif element in ACCENTS:
        ah, asat, al = ACCENTS[element] + rng.uniform(-10, 10), .78, .56
    else:
        ah, asat, al = h + turn, .72, .58
    if rarity == "lendario" and not shiny:  # a joia: o enfeite de cada lendário numa pedra sorteada (dois não saem iguais),
        ah = random.Random(seed ^ 0x6E3A).choice(JEWELS)  # e a barriga perolada no tom dela
        asat, al = .82, .56
        belly_h = ah
    if shiny:
        shift = random.Random(seed ^ 0x5417).choice((140, 180, 220))
        h, belly_h, s = h + shift, belly_h + shift, min(.95, s + .12)
        ah, asat, al = 46, .92, .58
    dark = _toward(h, 245, 14)
    warm = _toward(h, 55, 10)
    gd, gb, gl, gem = gear or ("#4b4950", "#85838e", "#c4c2cc", "#e8e6f2")
    glow, glow_l = GLOWS.get(rarity, (_hex(ah, asat, al), _hex(_toward(ah, 55, 8), asat * .9, min(.9, al + .18))))
    odd = ODD_EYES[random.Random(seed ^ 0x0DD).randrange(len(ODD_EYES))]
    md, mb, ml = MEDALS.get(medal or "bronze", MEDALS["bronze"])
    return [
        _hex(dark, min(.55, s), .11),  # LINE
        _hex(dark, s, l - .25),  # DEEP
        _hex(_toward(h, 245, 7), s, l - .12),  # SHADE
        _hex(h, s, l),  # BASE
        _hex(_toward(h, 55, 5), s * .95, l + .1),  # LIGHT
        _hex(warm, s * .6, min(.95, l + .26)),  # SHINE
        _hex(_toward(ah, 245, 10), asat, al - .2),  # ACC_D
        _hex(ah, asat, al),  # ACC
        _hex(_toward(ah, 55, 8), asat * .9, min(.9, al + .18)),  # ACC_L
        _hex(belly_h, .42, .86),  # BELLY
        _hex(_toward(belly_h, 245, 8), .34, .72),  # BELLY_D
        "#f6f4ec", "#1c1b2b", "#f2899b",  # WHITE, PUPIL, CHEEK
        _hex(dark, s, max(.16, l - .38)),  # SELOUT
        gd, gb, gl, gem,  # o equipamento
        "#ffffff",  # SPARK
        glow, glow_l, odd,  # GLOW, GLOW_L, ODD
        _hex(352, .42, .8), "#dfe3ea",  # SCAR, GREY
        md, mb, ml, "#c8323c",  # a medalha e a fita
        "#fff0b4", "#7a5a1e",  # TALENT, TALENT_D
        *(hat or ("#3a3a44", "#6a6a78", "#a8a8b8")),  # HAT_D, HAT, HAT_L
        GLOW_DARK.get(rarity) or _hex(_toward(ah, 245, 10), asat, al - .2),  # GLOW_D
    ]


# --- a folha de desenho ---------------------------------------------------------------------------

class _Sheet:
    """A grade em construção: `part` diz a que volume cada pixel pertence (a luz é por volume), `ramp` a rampa de cor
    e `ink` o que já tem a cor final (o rosto, a pedra do equipamento)."""

    def __init__(self) -> None:
        self.part: list[list[str | None]] = [[None] * SIZE for _ in range(SIZE)]
        self.ramp: list[list[str | None]] = [[None] * SIZE for _ in range(SIZE)]
        self.ink: list[list[str | None]] = [[None] * SIZE for _ in range(SIZE)]

    def set(self, r: int, c: int, part: str, ramp: str | None = None, mirror: bool = False) -> None:
        for cc in ((c, SIZE - 1 - c) if mirror else (c,)):
            if 0 <= r < SIZE and 0 <= cc < SIZE:
                self.part[r][cc] = part
                self.ramp[r][cc] = ramp or ("L" if part == "S" else "B")

    def tint(self, r: int, c: int, ramp: str, mirror: bool = False) -> None:
        """Pinta só onde já existe corpo (uma marca na pele)."""
        for cc in ((c, SIZE - 1 - c) if mirror else (c,)):
            if 0 <= r < SIZE and 0 <= cc < SIZE and self.part[r][cc] is not None:
                self.ramp[r][cc] = ramp

    def mark(self, r: int, c: int, color: str, mirror: bool = False, over: bool = False) -> None:
        """Uma cor final. Sem `over`, só em cima do corpo."""
        for cc in ((c, SIZE - 1 - c) if mirror else (c,)):
            if 0 <= r < SIZE and 0 <= cc < SIZE and (over or self.part[r][cc] is not None):
                self.ink[r][cc] = color
                if self.part[r][cc] is None:
                    self.part[r][cc], self.ramp[r][cc] = "S", "G"

    def filled(self, r: int, c: int) -> bool:
        return 0 <= r < SIZE and 0 <= c < SIZE and self.part[r][c] is not None

    def oval(self, cy: float, cx: float, ry: float, rx: float, part: str, ramp: str | None = None, fat: float = 1.08,
             only_empty: bool = False) -> None:
        """Uma elipse cheia; o centro pode cair no meio do pixel (cx = 12 é simétrica)."""
        ry, rx = max(ry, .6), max(rx, .6)
        for r in range(math.floor(cy - ry) - 1, math.ceil(cy + ry) + 1):
            for c in range(math.floor(cx - rx) - 1, math.ceil(cx + rx) + 1):
                if ((c + .5 - cx) / rx) ** 2 + ((r + .5 - cy) / ry) ** 2 <= fat:
                    if not only_empty or not self.filled(r, c):
                        self.set(r, c, part, ramp)

    def line(self, r0: int, c0: int, r1: int, c1: int, part: str = "S", ramp: str | None = None, mirror: bool = False) -> None:
        steps = max(abs(r1 - r0), abs(c1 - c0), 1)
        for i in range(steps + 1):
            self.set(round(r0 + (r1 - r0) * i / steps), round(c0 + (c1 - c0) * i / steps), part, ramp, mirror)

    def bbox(self, part: str) -> tuple[int, int, int, int] | None:
        cells = [(r, c) for r in range(SIZE) for c in range(SIZE) if self.part[r][c] == part]
        if not cells:
            return None
        rows, cols = [r for r, _ in cells], [c for _, c in cells]
        return min(rows), max(rows), min(cols), max(cols)

    def half(self, r: int, cx: float = CX) -> int:
        """A meia largura do corpo na linha `r`, contada do eixo."""
        if not 0 <= r < SIZE:
            return 0
        left = next((c for c in range(SIZE) if self.part[r][c] in ("B", "C")), None)
        return 0 if left is None else max(0, round(cx - left))


# --- a luz ----------------------------------------------------------------------------------------

LIGHT_DIR = (-.55, -.65, .52)  # de onde vem a luz: de cima, da esquerda e da frente
KZ = 1.6  # o quanto o volume é fundo (mais alto, mais chato)


def _levels(sh: _Sheet, glint: bool) -> list[list[int]]:
    """O nível de luz de cada pixel, de 0 (sombra funda) a 4 (brilho)."""
    level = [[2] * SIZE for _ in range(SIZE)]
    for vol in ("B", "C"):  # os volumes redondos: a distância até a borda vira a curva
        dist = [[0] * SIZE for _ in range(SIZE)]
        queue: deque = deque()
        for r in range(SIZE):
            for c in range(SIZE):
                if sh.part[r][c] == vol:
                    edge = any(not (0 <= r + dr < SIZE and 0 <= c + dc < SIZE) or sh.part[r + dr][c + dc] != vol
                               for dr in (-1, 0, 1) for dc in (-1, 0, 1))
                    if edge:
                        dist[r][c] = 1
                        queue.append((r, c))
        while queue:
            r, c = queue.popleft()
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    rr, cc = r + dr, c + dc
                    if 0 <= rr < SIZE and 0 <= cc < SIZE and sh.part[rr][cc] == vol and not dist[rr][cc]:
                        dist[rr][cc] = dist[r][c] + 1
                        queue.append((rr, cc))
        box = sh.bbox(vol)
        if box is None:
            continue
        cap = max(2, min(4, (box[1] - box[0]) // 3))
        h = lambda r, c: min(dist[r][c], cap) if 0 <= r < SIZE and 0 <= c < SIZE else 0  # noqa: E731
        for r in range(SIZE):
            for c in range(SIZE):
                if sh.part[r][c] != vol:
                    continue
                nx, ny = h(r, c - 1) - h(r, c + 1), h(r - 1, c) - h(r + 1, c)
                norm = math.sqrt(nx * nx + ny * ny + KZ * KZ)
                v = (nx * LIGHT_DIR[0] + ny * LIGHT_DIR[1] + KZ * LIGHT_DIR[2]) / norm
                level[r][c] = 4 if v >= .9 else 3 if v >= .62 else 2 if v >= .28 else 1 if v >= -.14 else 0
        if glint and vol == "B":  # o brilho: um ponto perto do alto, à esquerda
            top, bottom, left, right = box
            gy, gx = top + (bottom - top) * .2 + .5, left + (right - left) * .28 + .5
            for r in range(top, bottom + 1):
                for c in range(left, right + 1):
                    if sh.part[r][c] == "B" and sh.ramp[r][c] in ("B", "P") and math.hypot(r + .5 - gy, c + .5 - gx) <= (1.1 if bottom - top > 9 else .8):
                        level[r][c] = 4
    for r in range(SIZE):  # as partes finas: a luz pelo lado
        for c in range(SIZE):
            if sh.part[r][c] != "S":
                continue
            free = lambda rr, cc: not (0 <= rr < SIZE and 0 <= cc < SIZE) or sh.part[rr][cc] is None  # noqa: E731
            v = 2 + (free(r, c - 1) or free(r - 1, c)) - (free(r, c + 1) or free(r + 1, c))
            level[r][c] = max(0, min(3, v + (free(r - 1, c) and free(r, c - 1)) - (free(r + 1, c) and free(r, c + 1))))
    for c in range(SIZE):  # o pé no chão fica na sombra
        for r in (FLOOR,):
            if sh.part[r][c] is not None and level[r][c] > 0:
                level[r][c] -= 1
    return level


def _render(sh: _Sheet, glint: bool = True) -> tuple[str, ...]:
    """A grade final: a luz em cada parte, as cores certas por cima e o contorno."""
    level = _levels(sh, glint)
    grid = [[EMPTY] * SIZE for _ in range(SIZE)]
    for r in range(SIZE):
        for c in range(SIZE):
            if sh.ink[r][c]:
                grid[r][c] = sh.ink[r][c]
            elif sh.part[r][c] is not None:
                grid[r][c] = RAMPS[sh.ramp[r][c]][level[r][c]]
    for r in range(SIZE):  # o contorno: escuro embaixo e à direita, da cor da parte em cima e à esquerda
        for c in range(SIZE):
            if sh.part[r][c] is not None:
                continue
            below = r + 1 < SIZE and sh.part[r + 1][c] is not None
            right = c + 1 < SIZE and sh.part[r][c + 1] is not None
            above = r > 0 and sh.part[r - 1][c] is not None
            left = c > 0 and sh.part[r][c - 1] is not None
            if above or left:
                grid[r][c] = LINE
            elif below or right:
                rr, cc = (r + 1, c) if below else (r, c + 1)
                grid[r][c] = getattr(sh, "rim", None) or LIT_LINE.get(sh.ramp[rr][cc], SELOUT)
    return tuple("".join(row) for row in grid)


# --- a semente ------------------------------------------------------------------------------------

@functools.lru_cache(maxsize=1024)
def _genes(seed: int) -> dict:
    rng = random.Random(seed)
    return {
        "tall": rng.random(), "wide": rng.random(), "head": rng.random(), "leg": rng.random(),
        "dome": rng.uniform(.3, .65), "square": rng.uniform(.5, 1.2), "pinch": rng.choice((0.0, 0.0, rng.uniform(.1, .3))),
        "neck": rng.uniform(.38, .58), "hips": rng.choice((1.0, 1.0, rng.uniform(.75, .95))),
        "ears": rng.choice(EARS), "tail": rng.choice(TAILS), "arms": rng.choice(ARMS), "eyes": rng.choice(EYES),
        "apart": rng.random(), "eye_y": rng.random(), "mouth": rng.choice(MOUTHS), "pattern": rng.choice(PATTERNS),
        "cheeks": rng.random() < .22, "hood": rng.random() < .45, "wings": rng.random() < .35, "phase": rng.uniform(0, 6.28),
        "spots": [(rng.random(), rng.random()) for _ in range(5)], "crest": rng.randrange(3), "horn": rng.random() < .4,
    }


def traits(seed: int) -> dict:
    """O que a semente decide no desenho (para os testes e para quem quer entender por que ele saiu assim)."""
    g = _genes(seed)
    return {k: g[k] for k in ("ears", "tail", "arms", "eyes", "mouth", "pattern")}


# --- os corpos ------------------------------------------------------------------------------------
# Cada um desenha o corpo e devolve onde ficam o rosto e o resto: `head` (a linha de cima da cabeça, a meia largura
# ali e o centro), `eye` (a linha e a distância do centro até o olho), `mouth`, `neck` (a linha do lenço), `chest`,
# `hands` e `feet` (o da esquerda; o outro é o espelho), `tail` (de onde a cauda sai, à direita) e `side` (a coluna de
# fora no meio do corpo, de onde saem os braços quando o corpo não tem os dele).

def _profile(g: dict, height: int, width: float) -> list[int]:
    """A meia largura de cada linha de um corpo redondo, de cima para baixo."""
    rows = []
    for i in range(height):
        t = (i + .5) / height
        cap = math.sqrt(max(0.0, 1 - (1 - min(1.0, t / g["dome"])) ** 2)) ** g["square"]
        waist = 1 - g["pinch"] * math.exp(-((t - g["neck"]) / .14) ** 2)
        part = 1.0 if t < g["neck"] else g["hips"]
        rows.append(max(2, min(11, round(width * cap * waist * part + .3))))
    rows[0] = min(rows[0], max(2, rows[min(1, height - 1)] - 1))  # o topo nunca é reto de ponta a ponta
    return rows


ROOM = 10 if GRAND else 7  # as linhas livres em cima do corpo mais alto: a chama de 5 do enfeite, o contorno e a linha vazia da beira
WIDE = CX - 3  # a meia largura máxima de um corpo: o contorno e a linha vazia da beira cabem dos lados


def _feet(sh: _Sheet, at: list[tuple[int, int]], width: int, step: int, lift_rows: int = 1) -> None:
    """Os pés no chão: `at` é a coluna de fora de cada pé da esquerda; no passo, um deles sobe."""
    for i, (r, c) in enumerate(at):
        for side in (0, 1):
            up = lift_rows if step and (step > 0) == (side == 0) else 0
            for dc in range(width):
                col = c + dc if side == 0 else SIZE - 1 - (c + dc)
                for rr in range(r, FLOOR + 1 - up):
                    sh.set(rr, col, "S")


def _legs34(sh: _Sheet, cols, w: int, top: int, step: int, near: str = "L", far: str = "Q") -> None:
    """As pernas de três quartos: `cols` são as colunas de fora das de lá (à esquerda); as de cá são o espelho delas no
    quadro (o corpo fica no meio do quadro, e as luvas e as botas acham os dois lados pelo espelho). As de lá saem mais
    escuras (a rampa Q): é o que dá a profundidade. No passo, um par sobe."""
    for i, c in enumerate(cols):
        for side, ramp in ((0, far), (1, near)):
            up = 1 if step and ((step > 0) == (side == 1)) == (i % 2 == 0) else 0
            for dc in range(w):
                col = c + dc if side == 0 else SIZE - 1 - (c + dc)
                for r in range(top, FLOOR + 1 - up):
                    sh.set(r, col, "S", ramp)


# Os corpos em três quartos (19/11/2026): virados para a direita (a página espelha quando ele anda para a esquerda),
# com o tronco no meio do quadro e cada par de membros simétrico em volta dele; a cabeça e o focinho vão para a frente.
# Cada um devolve as âncoras de sempre (`head`, `eye`, `mouth`, `neck`, `chest`, `hands`, `feet`, `tail`, `side`) e
# mais: `cx`, o centro do rosto (virado para a frente); `turn`, o olho de lá mais estreito; `tail_dir`, para trás.

def _bolota(sh: _Sheet, g: dict, s: float, squash: int, step: int, forms: tuple) -> dict:
    """A bola de três quartos: redonda, o rosto virado para a frente, os pezinhos embaixo e o toco de cauda atrás."""
    ry = min((FLOOR + 1 - ROOM) / 2, max(3.4, (5.6 + 1.6 * g["tall"] + .6 * ("vida" in forms)) * s)) - squash * .7
    rx = min(WIDE - .5, max(3.6, ry * (1.0 + .12 * g["wide"]) + (.9 * ("forca" in forms) - .6 * ("destreza" in forms)) * s) + squash * .5)
    cy = FLOOR - ry + .1
    foot = round(CX - .5 - rx * .45)
    _legs34(sh, [foot], 2, FLOOR, step)
    sh.oval(cy, CX - .5, ry, rx, "B", fat=1.0)
    top = round(cy - ry)
    eye = round(cy - ry * (.34 - .22 * g["eye_y"]))
    mid = round(cy)
    edge = CX - 1 - sh.half(mid)
    return {"head": (top, max(2, sh.half(top + 1)), CX), "eye": (eye, 1 + round(g["apart"] * .6)), "cx": CX - .5 + rx * .35,
            "turn": True, "mouth": eye + 3, "neck": min(FLOOR - 3, eye + 5), "chest": min(FLOOR - 3, eye + 6),
            "hands": [(mid, edge)], "feet": [(FLOOR, foot)], "tail": (round(cy + ry * .3), edge + 1), "tail_dir": -1,
            "side": (mid, edge), "top": top, "bottom": FLOOR}


def _bipede(sh: _Sheet, g: dict, s: float, squash: int, step: int, forms: tuple) -> dict:
    """O boneco de três quartos: a cabeça grande virada para a frente, com o focinho; o corpo estreito; o braço de lá
    atrás e o de cá na frente; as pernas com o vão, o pé de cá apontando para a frente."""
    baby = s / ZOOM < .7
    height = min(FLOOR + 1 - ROOM, round((15 + 4 * g["tall"] + ("vida" in forms)) * s + baby)) - squash
    legs = max(3 if baby else 2, round((3.6 + 2.2 * g["leg"]) * s))
    hry = max(2.6, (3.5 + .9 * g["head"]) * s)
    hrx = max(3.5 if baby else 3.2, (4.1 + 1.0 * g["head"] + .3 * g["wide"]) * s)
    top = FLOOR + 1 - height
    hx, hcy = CX + .6, top + hry
    t_top, t_bot = hcy + hry - .6, FLOOR + 1 - legs + .5
    trx = max(1.6 if baby else 2.0, hrx * ((.46 if baby else .54) + .12 * g["wide"]) + .8 * ("forca" in forms) - .4 * ("destreza" in forms))
    leg = round(CX - .5) - 2
    _legs34(sh, [leg], 2, FLOOR + 1 - legs, step)
    sh.set(FLOOR, SIZE - leg, "S", "L")  # o pé de cá aponta para a frente
    shoulder = round(t_top) + 1
    raised = g["arms"] == "erguido" or "forca" in forms
    arm = round(CX - .5 - trx) - 1
    lift = -3 if raised else 2
    sh.line(shoulder, arm, shoulder + lift, arm - 1, "S", "Q")  # o braço de lá, atrás
    sh.oval((t_top + t_bot) / 2, CX - .5, max(1.6, (t_bot - t_top) / 2), trx, "C")
    sh.oval(hcy, hx, hry, hrx, "B")
    sh.oval(hcy + hry * .3, hx + hrx * .8, 1.2, 1.3, "B")  # o focinho, para a frente
    sh.line(shoulder, SIZE - 1 - arm, shoulder + lift, SIZE - arm, "S", "L")  # o braço de cá, na frente
    eye = round(hcy - hry * .05 + g["eye_y"] * .8)
    return {"head": (top, round(hrx * .55), hx), "eye": (eye, 1 + round(g["apart"] * .6)), "cx": hx + hrx * .3, "turn": True,
            "mouth": eye + 3, "mouth_dx": 1, "neck": round(t_top), "chest": round(t_top) + 2,
            "hands": [(shoulder + lift, arm - 1)], "feet": [(FLOOR - 1, leg)], "tail": (FLOOR - legs - 1, round(CX - .5 - trx)),
            "tail_dir": -1, "side": (shoulder + 1, arm), "top": top, "bottom": FLOOR}


def _quadrupede(sh: _Sheet, g: dict, s: float, squash: int, step: int, forms: tuple) -> dict:
    """De quatro, em três quartos: o corpo comprido na horizontal, as quatro patas (as de lá mais escuras), a cabeça
    na frente e no alto, com o focinho, e a cauda erguida atrás."""
    legs = max(3, round((3.9 + 1.8 * g["leg"]) * s))
    brx = min(WIDE - .5, max(5.0, (6.6 + 1.6 * g["wide"] + ("forca" in forms) - .6 * ("destreza" in forms)) * s))
    bry = max(2.2, (2.9 + 1.0 * g["tall"] + .5 * ("vida" in forms)) * s) - squash * .5
    hrx, hry = max(3.0, (3.6 + 1.1 * g["head"]) * s), max(2.6, (3.2 + .9 * g["head"]) * s)
    head_top = lambda legs: round(FLOOR + 1 - legs - bry + .4 - bry * .6 - hry * 1.5)  # noqa: E731
    while legs > 3 and head_top(legs) < ROOM:  # o mais alto encurta as patas: o enfeite cabe em cima
        legs -= 1
    bcy = FLOOR + 1 - legs - bry + .4
    w = 2 if s / ZOOM >= .8 else 1
    back = round(CX - .5 - brx * .7)
    _legs34(sh, [back, back + w + 1], w, round(bcy), step)  # as de trás e as da frente: o espelho das de trás
    sh.oval(bcy, CX - .5, bry, brx, "C")
    hx, hcy = CX - .5 + brx * .62, bcy - bry * .6 - hry * .5
    top = round(hcy - hry)
    sh.oval(hcy, hx, hry, hrx, "B")
    sh.oval(hcy + hry * .35, hx + hrx * .8, max(1.1, hry * .4), max(1.5, hrx * .45), "B", "P")  # o focinho
    eye = round(hcy - hry * .2 + g["eye_y"] * .6)
    return {"head": (top, round(hrx * .55), hx), "eye": (eye, 1), "cx": hx + hrx * .15, "turn": True,
            "mouth": round(hcy + hry * .55), "mouth_dx": round(hrx * .5), "neck": round(hcy + hry) - 1, "chest": round(hcy + hry) + 1,
            "hands": [(FLOOR - 1, back)], "feet": [(FLOOR - 1, back)], "tail": (round(bcy - bry * .4), round(CX - .5 - brx) + 1),
            "tail_dir": -1, "side": (round(bcy), round(CX - .5 - brx) - 1), "top": top, "bottom": FLOOR}


def _ave(sh: _Sheet, g: dict, s: float, squash: int, step: int, forms: tuple, flap: bool) -> dict:
    """A ave de três quartos: o corpo de ovo, a cabeça na frente com o bico para a frente, a asa dobrada do lado de cá
    (batendo, ela sobe), as penas da cauda para trás e as perninhas finas."""
    legs = max(2, round(2.4 + 1.6 * g["leg"] * s))
    bry = min((FLOOR + 1 - legs - ROOM - 3) / 2, max(3.4, (5.0 + 1.4 * g["tall"] + ("vida" in forms)) * s)) - squash * .5
    brx = max(3.2, (4.2 + 1.0 * g["wide"] + .8 * ("forca" in forms)) * s)
    bx, bcy = CX - .5, FLOOR + 1 - legs - bry
    leg = round(bx) - 2
    _legs34(sh, [leg], 1, FLOOR + 1 - legs, step, near="H")
    sh.set(FLOOR, SIZE - leg, "S", "H")  # os dedos, para a frente
    sh.set(FLOOR, leg + 1, "S", "Q")
    big = s / ZOOM >= .85
    tail_r, tail_c = round(bcy + bry * .15), round(bx - brx)
    for k in range(4 + big + ("velocidade" in forms)):  # as penas da cauda, para trás e para cima
        sh.set(tail_r - k // 2, tail_c - k, "S", "W")
        sh.set(tail_r - k // 2 + 1, tail_c - k, "S", "W")
    sh.oval(bcy, bx, bry, brx, "B")
    sh.oval(bcy + bry * .35, bx + brx * .25, bry * .5, brx * .55, "B", "P")  # o peito claro
    hr = max(2.4, (2.9 + .7 * g["head"]) * s)
    hx, hcy = bx + brx * .45, bcy - bry * .7
    sh.oval(hcy, hx, hr, hr * 1.05, "B")
    for k in range(2 + big):  # o bico, para a frente
        sh.set(round(hcy) + 1, round(hx + hr) + k, "S", "A")
        if k == 0:
            sh.set(round(hcy) + 2, round(hx + hr), "S", "A")
    w0 = round(bx - brx * .55)
    if flap:  # a asa de cá batendo: sobe atrás das costas
        for k in range(4 + big):
            for j in range(3 - k // 2):
                sh.set(round(bcy - bry * .3) - k, w0 + j - k // 2, "S", "W")
    else:  # a asa dobrada, do lado de cá, com as pontas das penas atrás
        for r in range(round(bcy - bry * .2), round(bcy + bry * .65)):
            span = round(brx * .7 * math.sin(math.pi * (r - (bcy - bry * .2)) / (bry * .85)) + .5)
            for c in range(w0, w0 + max(1, span)):
                sh.set(r, c, "S", "W")
        sh.set(round(bcy + bry * .65), w0 - 1, "S", "W")
    top = round(hcy - hr)
    heights = ((2, 3), (3, 4), (2, 4))[g["crest"]]
    for dc, hgt in zip((-1, 0), heights):  # a crista
        for k in range(max(1, hgt - (s / ZOOM < .7))):
            sh.set(top - 1 - k, round(hx) + dc - (k >= 2), "S", "A")
    eye = round(hcy - .3)
    return {"head": (top, max(2, round(hr * .6)), hx), "eye": (eye, 1), "cx": hx + hr * .25, "turn": True, "mouth": None,
            "neck": round(hcy + hr) + 1, "chest": round(hcy + hr) + 2, "hands": [(round(bcy + bry * .3), w0)],
            "feet": [(FLOOR, leg - 1)], "tail": (tail_r, tail_c), "tail_dir": -1, "side": (round(bcy - bry * .2), round(bx - brx) - 1),
            "top": top, "bottom": FLOOR}


def _serpente(sh: _Sheet, g: dict, s: float, squash: int, step: int, forms: tuple) -> dict:
    """A serpente de três quartos: a rodilha deitada no chão, o pescoço em S subindo para a frente e a cabeça virada
    para a frente, com o focinho comprido (e o capuz, quando tem)."""
    crx = min(WIDE - .5, max(4.6, (7.0 + 1.6 * g["wide"] + ("forca" in forms)) * s))
    cry = max(1.8, (2.2 + .5 * g["tall"]) * s)
    c1y = FLOOR + .6 - cry
    sh.oval(c1y, CX - .5, cry, crx, "C")  # a rodilha
    sh.oval(c1y - cry * 1.1, CX - 1.5, cry * .85, crx * .6, "B")
    for k in range(2 + (s / ZOOM >= .85)):  # a ponta da cauda, atrás, subindo
        sh.set(round(c1y) - 1 - k, round(CX - .5 - crx) + 1 + (k > 0), "S", "L")
    height = min(FLOOR + 1 - ROOM, round((16 + 4 * g["tall"] + ("vida" in forms)) * max(s, .8 * ZOOM))) - squash
    top = FLOOR + 1 - height
    hrx, hry = max(3.0, (3.4 + 1.0 * g["head"]) * s), max(2.2, (2.6 + .7 * g["head"]) * s)
    hcy, base = top + hry, round(c1y - cry * 1.4)
    def col(r: int) -> int:
        u = (base - r) / max(1, base - hcy)
        return round(CX + .5 + 2.0 * math.sin(math.pi * 1.1 * u + .4 * step) + 1.2 * u)
    for r in range(round(hcy), base + 1):  # o pescoço em S
        c = col(r)
        sh.set(r, c, "B")
        sh.set(r, c + 1, "B")
        sh.tint(r, c + 1, "P")
    hx = col(round(hcy)) + 1.0
    if g["hood"]:
        sh.oval(hcy + hry * .5, hx - .5, hry * .9, hrx * .9, "C")
    sh.oval(hcy, hx, hry, hrx, "B")
    sh.oval(hcy + .4, hx + hrx * .75, hry * .55, 1.5, "B")  # o focinho comprido
    eye = round(hcy - hry * .1 + g["eye_y"] * .5)
    return {"head": (top, round(hrx * .55), hx), "eye": (eye, 1), "cx": hx + hrx * .25, "turn": True, "mouth": eye + 2,
            "mouth_dx": 1, "neck": min(round(hcy + hry) + 1, base - 1), "chest": base, "hands": [],
            "feet": [(FLOOR, round(CX - .5 - crx * .5))], "tail": None, "side": (base, round(CX - .5 - crx * .6) - 1),
            "top": top, "bottom": FLOOR}


def _fantasma(sh: _Sheet, g: dict, s: float, squash: int, step: int, forms: tuple) -> dict:
    """O fantasma de três quartos: a gota que flutua inclinada para a frente, o alto redondo e a ponta que enrola para
    trás (e balança a cada passo), com os bracinhos de pano."""
    lift = 1 + (1 if step else 0)
    bottom = FLOOR - lift
    height = min(bottom + 1 - ROOM, max(8, round((15 + 4 * g["tall"] + ("vida" in forms)) * s))) - squash
    width = max(3.4, (4.4 + 1.8 * g["wide"] + ("forca" in forms)) * s)
    top = bottom - height + 1
    head = height * .52
    for i in range(height):
        y = i + .5
        if y < head * .5:
            h = width * math.sqrt(max(0.0, 1 - ((head * .5 - y) / (head * .5)) ** 2))
            shift = 1
        elif y < head:
            h, shift = width, 1
        else:
            u = (y - head) / max(1.0, height - head)
            h = width * (1 - u) ** 1.15 + .4
            shift = round(1 - u * (2.4 * s + 1.5) - (step > 0) * u)
        for c in range(CX - max(1, round(h)), CX + max(1, round(h))):
            sh.set(top + i, c + shift, "B")
    mid = top + round(height * .4)
    side = CX - sh.half(mid) - 1
    sh.line(mid, side, mid + 2, side - 1, mirror=True)  # os bracinhos de pano
    eye = top + max(2, round(height * (.26 + .08 * g["eye_y"])))
    return {"head": (top, sh.half(top + 1), CX + 1), "eye": (eye, 1 + round(g["apart"] * .6)), "cx": CX + .5 + width * .35,
            "turn": True, "mouth": eye + 3, "neck": min(bottom - 3, eye + 5), "chest": min(bottom - 3, eye + 6),
            "hands": [(mid + 2, side - 1)], "feet": [], "tail": None, "side": (mid, side), "top": top, "bottom": bottom + 1}


def _inseto(sh: _Sheet, g: dict, s: float, squash: int, step: int, forms: tuple) -> dict:
    """O inseto de três quartos: o abdômen atrás, o tórax e a cabeça na frente, em fila; as seis patas (as de lá mais
    escuras), as antenas para a frente e as asas nas costas."""
    arx, ary = min(6.0, max(3.4, (4.4 + 1.6 * g["wide"] + ("forca" in forms)) * s)), max(2.6, (3.2 + 1.2 * g["tall"] + ("vida" in forms)) * s) - squash * .5
    ax, acy = CX - 2.8, FLOOR - ary - 1.2
    tx, tcy = ax + arx * .95, acy - ary * .35
    hr = max(2.4, (2.8 + .8 * g["head"]) * s)
    hx, hcy = tx + 2.6 * s + hr * .55, tcy - hr * .5
    rows = (round(tcy + 1.5), round(acy + ary * .3), round(acy + ary * .6))
    cols = (round(tx), round(ax + arx * .35), round(ax - arx * .3))
    for k, (r, c) in enumerate(zip(rows, cols)):  # as patas de lá, atrás e escuras
        up = 1 if step and (k % 2 == 0) == (step > 0) else 0
        sh.line(r, c - 1, FLOOR - up, c - 2, "S", "Q")
    if g["wings"] or "velocidade" in forms:  # as asas, nas costas
        sh.oval(acy - ary * .75, ax + .5, ary * .55, arx * .85, "S", "W")
    sh.oval(acy, ax, ary, arx, "C")
    for i, r in enumerate(range(round(acy - ary * .4), round(acy + ary * .8), 2)):  # os gomos
        for c in range(round(ax - arx), round(ax + arx)):
            if i % 2 == 0:
                sh.tint(r, c, "Q")
    sh.oval(tcy, tx, max(1.6, 1.9 * s), max(1.8, 2.2 * s), "C")
    sh.oval(hcy, hx, hr, hr, "B")
    for k, (r, c) in enumerate(zip(rows, cols)):  # as patas de cá
        up = 1 if step and (k % 2 == 1) == (step > 0) else 0
        sh.line(r, c + 1, FLOOR - up, c + 2, "S", "L")
    top = round(hcy - hr)
    for dr, dc in ((-1, 0), (-2, 1), (-3, 2), (-3, 3)):  # as antenas, para a frente
        sh.set(top + dr, round(hx) + dc, "S", "A")
        sh.set(top + dr + 1, round(hx) + dc - 2, "S", "A")
    while top < ROOM and False:
        pass
    eye = round(hcy - .2)
    return {"head": (top, max(2, round(hr * .6)), hx), "eye": (eye, 1), "cx": hx + hr * .25, "turn": True,
            "mouth": round(hcy + hr * .55), "neck": round(tcy), "chest": round(acy - ary * .5),
            "hands": [(rows[0] + 2, cols[0] - 2)], "feet": [], "tail": None, "side": (round(acy), round(ax - arx) - 1),
            "top": top, "bottom": FLOOR}


def _golem(sh: _Sheet, g: dict, s: float, squash: int, step: int, forms: tuple) -> dict:
    """O golem de três quartos: o bloco do tronco, a cabeça afundada na frente, o braço de lá atrás e o de cá grosso,
    na frente, com o punho no chão; os cristais do ombro."""
    legs = max(2, round((2 + 1.5 * g["leg"]) * s))
    tw = min(CX - 6, max(4, round((5.4 + 1.6 * g["wide"] + ("forca" in forms)) * s)))
    th = max(5, round((6.8 + 2.2 * g["tall"] + ("vida" in forms)) * s)) - squash
    tb = FLOOR + 1 - legs
    tt = tb - th
    leg = round(CX - .5) - 3
    _legs34(sh, [leg], 2, tb, step)
    arm = CX - tw - 2  # a coluna de fora do braço de lá (o de cá é o espelho)
    for r in range(tt + 1, FLOOR - 1):
        for k in range(2):
            sh.set(r, arm + k, "S", "Q")
    for r in range(tt, tb):  # o tronco: o bloco de cantos cortados
        cut = 2 if r == tt else 1 if r in (tt + 1, tb - 1) else 0
        for c in range(CX - tw + cut, CX + tw - cut):
            sh.set(r, c, "C")
    hw, hh = max(3, round((3.2 + 1.0 * g["head"]) * s)), max(3, round((3.8 + 1.0 * g["head"]) * s))
    hx, ht = CX - .5 + tw * .45, tt - hh + 2
    for r in range(ht, tt + 2):  # a cabeça, afundada na frente do tronco
        cut = 1 if r in (ht, tt + 1) else 0
        for c in range(round(hx - hw) + cut, round(hx + hw) - cut):
            sh.set(r, c, "B")
    for r in range(tt + 1, FLOOR):  # o braço de cá, grosso, na frente, até o chão
        for k in range(3):
            sh.set(r, SIZE - 1 - arm - k, "S", "L")
    for k in range(4):
        sh.set(FLOOR - 1, SIZE - 1 - arm - k + 1, "S", "L")
    for k in range(3):  # a rachadura
        sh.tint(tt + 2 + k, CX - 3 + k, "Q")
    for dr, dc in ((-1, 0), (-2, 0), (-1, 1)):  # os cristais do ombro de lá
        sh.set(tt + dr, CX - tw + 1 + dc, "S", "A")
    eye = ht + max(1, round(hh * .45))
    return {"head": (ht, hw - 1, hx), "eye": (eye, 1), "cx": hx + hw * .3, "turn": True, "mouth": eye + 2,
            "neck": tt + 1, "chest": tt + 3, "hands": [(FLOOR - 1, arm - 1)], "feet": [(FLOOR - 1, leg)],
            "tail": None, "side": (tt + 2, arm - 1), "top": ht, "bottom": FLOOR}


def _anfibio(sh: _Sheet, g: dict, s: float, squash: int, step: int, forms: tuple) -> dict:
    """O anfíbio de três quartos: agachado, a cabeça larga na frente com a boca comprida, os calombos dos olhos em cima
    (o de lá mais baixo), a coxa dobrada atrás e a pata da frente."""
    brx = min(WIDE - .5, max(4.6, (6.8 + 1.8 * g["wide"] + ("forca" in forms)) * s))
    bry = max(2.4, brx * ((.6 if s / ZOOM < .7 else .52) + .1 * g["tall"]) + .5 * ("vida" in forms) * s) - squash * .7
    bcy = FLOOR + .6 - bry - (1 if step else 0)
    foot = round(CX - .5 - brx * .55)
    sh.oval(FLOOR - 1.4, CX - .5 - brx * .55, 2.0 * max(s, .7 * ZOOM), 2.4 * max(s, .7 * ZOOM), "C")  # a coxa dobrada, atrás
    _legs34(sh, [foot - 1], 3, FLOOR, 0)  # os pés: o de trás comprido e o da frente (o espelho)
    sh.oval(bcy, CX - .5, bry, brx, "B")
    sh.oval(bcy + bry * .45, CX - .5 + brx * .15, bry * .5, brx * .7, "B", "P")
    bump = max(2.1, 2.5 * s)
    by = bcy - bry * .8
    sh.oval(by + .6, CX - .5 + brx * .08, bump * .85, bump * .85, "C")  # o calombo de lá, mais baixo
    sh.oval(by, CX - .5 + brx * .5, bump, bump, "C")  # e o de cá
    eye = round(by - bump * .2)
    top = round(by - bump)
    return {"head": (top, round(brx * .4), CX - .5 + brx * .3), "eye": (eye, max(1, round(brx * .18))),
            "cx": CX - .5 + brx * .29, "turn": True, "mouth": round(bcy - bry * .05), "neck": round(bcy + bry * .15),
            "chest": round(bcy + bry * .4), "hands": [(FLOOR - 1, foot - 1)], "feet": [(FLOOR, foot - 1)],
            "tail": (round(bcy + bry * .4), round(CX - .5 - brx) + 1), "tail_dir": -1, "side": (round(bcy), round(CX - .5 - brx) - 1),
            "top": top, "bottom": FLOOR, "wide_mouth": round(brx * .45)}


BUILDERS = {"bolota": _bolota, "bipede": _bipede, "quadrupede": _quadrupede, "serpente": _serpente, "fantasma": _fantasma,
            "inseto": _inseto, "golem": _golem, "anfibio": _anfibio}
HEADED = frozenset({"bolota", "bipede", "quadrupede", "golem", "fantasma"})  # os que ganham orelhas


# --- as partes comuns ------------------------------------------------------------------------------

def _ears(sh: _Sheet, g: dict, at: dict, body: str, s: float) -> str:
    """As orelhas (do jovem em diante). Devolve o tipo, para o enfeite do elemento saber se o meio da cabeça está livre."""
    ears = g["ears"] if body in HEADED else "nenhuma"
    if body == "fantasma" and ears not in ("antena", "topete"):
        ears = "nenhuma"
    top, half, hx = at["head"]
    cx = round(hx)
    sh = _Axis(sh, cx)  # o espelho em volta da cabeça
    col = cx - max(2, half)
    big = s / ZOOM >= .85
    if ears == "ponta":
        sh.set(top - 1, col, "S", mirror=True)
        sh.set(top - 1, col + 1, "S", "P", mirror=True)
        sh.set(top - 2, col, "S", mirror=True)
        if big:
            sh.set(top - 3, col, "S", mirror=True)
    elif ears == "redonda":
        for ex in (col + 1.0, 2 * cx - col - 1.0):
            sh.oval(top - .7, ex, 1.5 + .3 * big, 1.5 + .3 * big, "S")
        sh.set(top - 1, col, "S", "P", mirror=True)
    elif ears == "longa":
        for k in range(4 + big):
            lean = 1 if k > 2 else 0
            sh.set(top - 1 - k, col - lean, "S", mirror=True)
            sh.set(top - 1 - k, col + 1 - lean, "S", "P" if 0 < k < 3 + big else "L", mirror=True)
    elif ears == "chifre":
        for k, dc in enumerate((1, 1, 0, 0)[:3 + big]):
            sh.set(top - 1 - k, col + dc, "S", "H", mirror=True)
        sh.set(top - 1, col + 2, "S", "H", mirror=True)
    elif ears == "antena":
        sh.set(top - 1, cx - 2, "S", "L", mirror=True)
        sh.set(top - 2, cx - 3, "S", "L", mirror=True)
        for ex in (cx - 3.0, cx + 3.0):
            sh.oval(top - 3.4, ex, 1.1, 1.1, "S", "A")
    elif ears == "topete":
        for k, dc in enumerate((0, 0, 1, 1)[:3 + big]):
            sh.set(top - 1 - k, cx - 1 + dc, "S", "B" if k < 2 else "L")
        sh.set(top - 1, cx, "S", "B")
    elif ears == "barbatana":
        for k in range(2 + big):
            for w in range(-1 + k // 2, 1 - k // 2 + 1):
                sh.set(top - 1 - k, cx + w - (k > 0), "S", "A")
    return ears


def _ornament(sh: _Sheet, element: str, ears: str, at: dict, body: str, s: float, grand: bool = False) -> None:
    """O enfeite do elemento, na cabeça ou nos lados dela. `grand`: o do épico e do lendário, sempre no tamanho cheio."""
    top, half, cx = at["head"]
    cx = round(cx)
    center = ears not in ("topete", "barbatana", "antena") and body not in ("ave", "inseto")
    big = s / ZOOM >= .85 or grand
    baby = s / ZOOM < .7 and not grand  # no filhote o enfeite é um broto pequeno, que cresce com as fases: não engole a forma do corpo
    if element == "brasa" and center and baby:  # a chama pequena
        for dc, hgt in ((-1, 1), (0, 2)):
            for k in range(hgt):
                sh.set(top - 1 - k, cx + dc, "S", "A")
    elif element == "brasa" and center:  # a chama
        for dc, hgt in ((-2, 2), (-1, 3 + big), (0, 4 + big), (1, 2)):
            for k in range(hgt):
                sh.set(top - 1 - k, cx + dc - (k > 2 and dc < 0), "S", "A")
    elif element == "folha" and center and baby:  # o broto de duas folhas
        sh.set(top - 1, cx, "S", "A")
        sh.set(top - 2, cx - 1, "S", "A")
        sh.set(top - 2, cx + 1, "S", "A")
    elif element == "folha" and center:  # o broto
        sh.set(top - 1, cx, "S", "A")
        sh.set(top - 2, cx, "S", "A")
        for c in (cx - 1, cx - 2, cx + 1, cx + 2):
            sh.set(top - 3 + (c in (cx - 2, cx + 2)), c, "S", "A")
        if big:
            sh.set(top - 4, cx - 1, "S", "A")
            sh.set(top - 4, cx + 1, "S", "A")
    elif element == "raio":  # o raio, do lado
        c0 = cx + half - 1
        for k, dc in enumerate((0, 1, 0, 1, 2)[:2 if baby else 4 + big]):
            sh.set(top - 1 - k, c0 + dc, "S", "A")
    elif element == "mare":  # as barbatanas das bochechas
        r = at["eye"][0] + 1
        out = cx - sh.half(r, at["head"][2]) - 1
        for k in range(1 if baby else 2 + big):
            if out - k < 2 or 2 * cx - 1 - (out - k) > SIZE - 3:  # a ponta para antes da beira (o contorno precisa de uma coluna)
                break
            sh.set(r - k // 2, out - k, "S", "A")
            sh.set(r - k // 2, 2 * cx - 1 - (out - k), "S", "A")
    elif element == "sombra" and ears in ("nenhuma", "antena", "topete", "barbatana"):  # os chifrinhos
        c0 = cx - half
        for k, dc in enumerate((0, -1, -1)[:2 + big]):
            sh.set(top - 1 - k, c0 + dc, "S", "A")
            sh.set(top - 1 - k, 2 * cx - 1 - c0 - dc, "S", "A")
    elif element == "rocha" and center and baby:  # a pontinha do cristal
        sh.set(top - 1, cx - 1, "S", "A")
        sh.set(top - 1, cx, "S", "A")
    elif element == "rocha" and center:  # o cristal
        for k in range(2 + big):
            sh.set(top - 1 - k, cx - 1, "S", "A")
            if k < 1 + big:
                sh.set(top - 1 - k, cx, "S", "A")
        sh.set(top - 1, cx - 2, "S", "A")


class _Axis:
    """A folha com o espelho em volta de outra coluna: as orelhas espelham em volta do centro da cabeça, que em três
    quartos vai para a frente (o espelho do quadro jogava a orelha de lá no ar)."""

    def __init__(self, sh: _Sheet, cx: int) -> None:
        self.sh, self.axis = sh, 2 * cx - 1

    def set(self, r: int, c: int, part: str, ramp: str | None = None, mirror: bool = False) -> None:
        self.sh.set(r, c, part, ramp)
        if mirror:
            self.sh.set(r, self.axis - c, part, ramp)

    def oval(self, *args, **kw) -> None:
        self.sh.oval(*args, **kw)


class _Flip:
    """O espelho de uma folha em volta da coluna `c0`: o que se desenha para a direita sai para a esquerda (a cauda de
    três quartos, que sai para trás)."""

    def __init__(self, sh: _Sheet, c0: int) -> None:
        self.sh, self.c0 = sh, c0

    def set(self, r: int, c: int, *args, **kw) -> None:
        self.sh.set(r, 2 * self.c0 - c, *args, **kw)


def _tail(sh: _Sheet, kind: str, at: dict, s: float) -> None:
    if at.get("tail") is None or kind == "nenhuma":
        return
    r, c = at["tail"]
    big = s / ZOOM >= .85
    d = at.get("tail_dir", 1)  # para trás: em três quartos, à esquerda
    reach = {"toco": 2, "longa": 4, "chama": 5, "tufo": 5, "espiral": 3}.get(kind, 4)
    c = min(c, SIZE - 3 - reach) if d > 0 else max(c, 2 + reach)  # o rabo encolhe antes da beira
    sh = _Flip(sh, c) if d < 0 else sh
    if kind == "toco":
        sh.set(r, c + 1, "S")
        sh.set(r, c + 2, "S")
        sh.set(r - 1, c + 1, "S")
        at["tail_tip"] = [(r, c + 2), (r - 1, c + 1)]
    elif kind in ("longa", "chama", "tufo"):
        path = [(0, 1), (0, 2), (-1, 3), (-2, 3), (-3, 4)] + ([(-4, 4)] if big else [])
        for dr, dc in path:
            sh.set(r + dr, c + dc, "S")
        tip_r, tip_c = r + path[-1][0], c + path[-1][1]
        at["tail_tip"] = [(tip_r, tip_c), (r + path[-2][0], c + path[-2][1])]
        if kind == "chama":
            for dr, dc in ((-1, 0), (-2, 0), (-1, 1), (0, 1)):
                sh.set(tip_r + dr, tip_c + dc, "S", "A")
        elif kind == "tufo":
            for dr, dc in ((-1, 0), (-1, 1), (0, 1), (-2, 0)):
                sh.set(tip_r + dr, tip_c + dc, "S", "P")
    elif kind == "espiral":
        for dr, dc in ((0, 1), (0, 2), (-1, 3), (-2, 3), (-3, 2), (-2, 1)):
            sh.set(r + dr, c + dc, "S")
        at["tail_tip"] = [(r - 2, c + 1), (r - 3, c + 2)]
    if d < 0 and at.get("tail_tip"):  # as pontas, no espelho também
        at["tail_tip"] = [(rr, 2 * c - cc) for rr, cc in at["tail_tip"]]


def _pattern(sh: _Sheet, pattern: str, g: dict, at: dict) -> None:
    box = sh.bbox("B")
    if box is None:
        return
    top, bottom, left, right = box
    eye = at["eye"][0]
    if pattern == "barriga":
        cy, cx = (eye + 3 + bottom) / 2 + .5, at["head"][2]
        ry, rx = max(1.2, (bottom - eye - 3) / 2), max(1.5, (right - left) * .28)
        for r in range(SIZE):
            for c in range(SIZE):
                if sh.part[r][c] == "B" and ((c + .5 - cx) / rx) ** 2 + ((r + .5 - cy) / ry) ** 2 <= 1:
                    sh.tint(r, c, "P")
    elif pattern == "pintas":
        for fx, fy in g["spots"]:
            r = round(top + 1 + fy * (bottom - top - 2))
            c = round(left + 1 + fx * (right - left - 2))
            if abs(r - eye) > 1 and sh.part[r][c] == "B":
                sh.tint(r, c, "Q")
                if sh.part[r][c + 1] == "B":
                    sh.tint(r, c + 1, "Q")
    elif pattern == "listras":
        for r in range(top, max(top + 1, eye - 1), 2):
            for c in range(left, right + 1):
                if sh.part[r][c] == "B":
                    sh.tint(r, c, "Q")
    elif pattern == "mascara":
        for r in (eye, eye + 1):
            for c in range(left, right + 1):
                if sh.part[r][c] == "B":
                    sh.tint(r, c, "Q")
    elif pattern == "meia":
        for r in range(FLOOR - 1, FLOOR + 1):
            for c in range(SIZE):
                if sh.part[r][c] is not None and sh.ramp[r][c] in ("B", "L"):
                    sh.ramp[r][c] = "P"
    elif pattern == "capuz":
        for r in range(top, max(top + 1, eye - 1)):
            for c in range(left, right + 1):
                if sh.part[r][c] == "B":
                    sh.tint(r, c, "Q")


def _forms_marks(sh: _Sheet, forms: tuple, style: str | None, g: dict, at: dict, body: str, s: float) -> None:
    eye, gap = at["eye"]
    cx = round(at["head"][2])
    if "inteligencia" in forms:  # a pedra na testa
        r = max(at["head"][0] + 1, eye - 2)
        sh.mark(r, cx - 1, ACC)
        sh.mark(r, cx, ACC_D)
        sh.mark(r - 1, cx - 1, ACC_L)
        sh.mark(r - 1, cx, ACC)
    if "velocidade" in forms and body not in ("ave", "inseto"):  # as asas nas costas
        r, out = at["side"]
        r -= 2
        for i in range(2 + (s / ZOOM >= .85)):
            for k in range(3 - i):
                if not sh.filled(r - k - i, out - i):
                    sh.set(r - k - i, out - i, "S", "W", mirror=True)
    if "defesa" in forms:  # o casco nas costas: placas no alto do corpo
        vol = "C" if sh.bbox("C") else "B"
        box = sh.bbox(vol)
        if box:
            top, bottom, left, right = box
            cut = top + max(2, (bottom - top) // 3) if vol == "C" else top + 2
            for r in range(top, cut + 1):
                for c in range(left, right + 1):
                    if sh.part[r][c] == vol and not (vol == "B" and abs(r - eye) <= 1):
                        sh.tint(r, c, "A" if r < cut else "Q")
    if style == "mimado" or g["cheeks"]:  # as bochechas
        for c in (cx - gap - 3, cx - gap - 2):
            sh.mark(eye + 2, c, CHEEK)
            sh.mark(eye + 2, 2 * cx - 1 - c, CHEEK)
    if style == "disciplinado":  # a faixa na testa, com o nó do lado
        r = max(at["head"][0] + 1, eye - 2)
        for c in range(SIZE):
            if sh.part[r][c] == "B":
                sh.tint(r, c, "A")
        right = max((c for c in range(SIZE) if sh.part[r][c] == "B"), default=None)
        if right is not None:
            sh.set(r, right + 1, "S", "A")
            sh.set(r + 1, right + 2, "S", "A")
    elif style == "selvagem":  # os espinhos e a cicatriz
        top, half, hx = at["head"]
        for k in range(2):
            sh.set(top + 1 + 2 * k, round(hx) - sh.half(top + 1 + 2 * k, hx) - 1, "S", "H", mirror=True)
        sh.mark(eye + 1, cx + gap + 2, LINE)
        sh.mark(eye + 2, cx + gap + 3, LINE)
    elif style == "equilibrado":  # a lua no peito
        r = min(FLOOR - 2, at["chest"])
        sh.mark(r, cx - 1, ACC_L)
        sh.mark(r + 1, cx - 1, ACC_L)
        sh.mark(r + 1, cx, ACC)


# --- o rosto ---------------------------------------------------------------------------------------

EYE_STAMPS = {  # o olho da esquerda: D é a pupila, W o branco, S o brilho, L o traço, Y o amarelo da fenda
    "ponto": ("SD", "DD"),
    "alto": ("SD", "DD", "DD"),
    "olhao": ("LLL", "WSD", "WDD"),
    "brilho": ("SDW", "DDD", "WDD"),
    "fenda": ("YD", "YD", "YD"),
}
STAMP_COLOR = {"D": PUPIL, "W": WHITE, "S": SPARK, "L": LINE, "Y": ACC_L}
STAMP_GLOW = STAMP_COLOR | {"D": GLOW, "S": GLOW_L, "Y": GLOW_L}  # o épico e o lendário: os olhos acesos


def _eye_stamp(style: str, stage: str) -> tuple[str, ...]:
    stamp = EYE_STAMPS.get(style, EYE_STAMPS["ponto"])
    if stage == "filhote" and len(stamp) > 2:
        stamp = ("SD", "DD") if style == "olhao" else stamp[-2:]
    return stamp


def _mirror_stamp(rows: tuple[str, ...]) -> tuple[str, ...]:
    """O olho da direita: o espelho do da esquerda, com o brilho de volta ao lado de onde vem a luz."""
    out = []
    for row in rows:
        m = list(row[::-1])
        if "S" in m:
            i = m.index("S")
            j = next((k for k in range(len(m)) if m[k] == "D"), None)
            if j is not None and j < i:
                m[i], m[j] = "D", "S"
        out.append("".join(m))
    return tuple(out)


def _socket(sh: _Sheet, top: int, col: int, w: int, h: int) -> None:
    """O claro em volta do olho (dos lados e embaixo): sem ele, o olho escuro some no corpo escuro e na máscara."""
    for r in range(top, top + h + 1):
        for c in range(col - 1, col + w + 1):
            if (r == top + h or c in (col - 1, col + w)) and 0 <= r < SIZE and 0 <= c < SIZE \
                    and sh.part[r][c] in ("B", "C") and not sh.ink[r][c]:
                sh.ink[r][c] = LIGHT if sh.ramp[r][c] != "P" else BELLY


def _face(sh: _Sheet, g: dict, at: dict, body: str, stage: str, pose: str, frame: int) -> None:
    eye, gap = at["eye"]
    ink = STAMP_GLOW if at.get("glow") else STAMP_COLOR
    cx = at.get("cx", CX)
    m = round(cx)
    style = "olhao" if g["eyes"] == "ciclope" and body == "anfibio" else g["eyes"]
    closed = pose in ("blink", "sleep", "guard") or (pose == "happy" and frame == 1)
    look = 1 if pose == "watch" and frame == 0 else 0
    if style == "ciclope":  # um olho só, no meio
        w = 4 if stage != "filhote" else 3
        left = m - w // 2
        at.update(cyclops=True, eye_w=w, eye_h=2, gap=0)
        if pose == "hurt":
            for k in range(w):
                sh.mark(eye - 1 + (k % 2) * 2, left + k, LINE)
        elif closed:
            for k in range(w):
                sh.mark(eye, left + k, LINE)
        else:
            rows = ("L" * w, "WS" + "D" * (w - 3) + "W", "W" + "D" * (w - 2) + "W")
            for dr, row in enumerate(rows):
                for dc, ch in enumerate(row):
                    sh.mark(eye - 1 + dr + (pose == "sad"), left + dc + (look if ch in "DS" and dc < w - 1 else 0), ink[ch])
            if pose in ("angry", "attack"):
                sh.mark(eye - 2, left, LINE)
                sh.mark(eye - 2, left + w - 1, LINE)
        _mouth(sh, g, at, pose, frame, cx)
        return
    stamp = _eye_stamp(style, stage)
    w, h = len(stamp[0]), len(stamp)
    gap = max(1, min(gap, sh.half(eye, cx) - w - 1))  # o olho cabe na cabeça
    at.update(gap=gap, eye_w=w, eye_h=h)
    left_col = m - gap - w  # a coluna de fora do olho da esquerda
    for n, col in enumerate((left_col, m + gap)):
        inner, outer = (col + w - 1, col) if n == 0 else (col, col + w - 1)
        if pose == "hurt":  # os olhos em xis
            x0 = col - (n == 0) if w == 2 else col
            _socket(sh, eye - 1, x0, 3, 3)
            for dr, dc in ((0, 0), (0, 2), (1, 1), (2, 0), (2, 2)):
                sh.mark(eye - 1 + dr, x0 + dc, LINE)
            continue
        if closed:
            lid = eye + 1 if h == 2 else eye
            _socket(sh, eye - (h - 2), col, w, h)
            if pose in ("happy", "guard"):  # o arco do olho fechado e contente
                for dc in range(w):
                    sh.mark(lid - 1, col + dc, LINE)
                sh.mark(lid, outer - 1 if n == 0 else outer + 1, LINE)
            else:
                for dc in range(w):
                    sh.mark(lid, col + dc, LINE)
                sh.mark(lid, outer - 1 if n == 0 else outer + 1, LINE)
            continue
        rows = stamp if n == 0 else _mirror_stamp(stamp)
        drop = 1 if pose == "sad" else 0
        _socket(sh, eye - (h - 2) + drop, col, w, h)
        for dr, row in enumerate(rows):
            for dc, ch in enumerate(row):
                if n == 0 and dc == 0 and w > 2 and at.get("turn"):  # o olho de lá, estreito: o rosto virou
                    continue
                shift = look if ch in "DS" and look and dc == 0 else 0
                sh.mark(eye - (h - 2) + dr + drop, col + dc + shift, ink[ch])
        brow = eye - (h - 2) - 1
        if pose in ("angry", "attack"):  # as sobrancelhas: a ponta de dentro desce
            sh.mark(brow, inner, LINE)
            sh.mark(brow - 1, outer, LINE)
        elif pose == "sad":  # a de dentro sobe, e a lágrima escorre
            sh.mark(brow, outer, LINE)
            sh.mark(brow - 1 + drop, inner, LINE)
            sh.mark(eye + 2 + drop, outer, WHITE)
    _mouth(sh, g, at, pose, frame, cx + at.get("mouth_dx", 0))


def _mouth(sh: _Sheet, g: dict, at: dict, pose: str, frame: int, cx: float) -> None:
    row = at.get("mouth")
    if row is None:  # a ave: o bico é a boca
        return
    m = round(cx)
    opened = pose in ("happy", "attack") or (pose == "eat" and frame == 0)
    wide = at.get("wide_mouth")
    if wide:  # o anfíbio: a boca de um lado ao outro
        if opened:
            for c in range(m - wide + 1, m + wide - 1):
                sh.mark(row, c, LINE)
                sh.mark(row + 1, c, WHITE if pose == "attack" else CHEEK)
            sh.mark(row + 2, m - 1, LINE)
            sh.mark(row + 2, m, LINE)
            return
        for c in range(m - wide, m + wide):
            sh.mark(row, c, LINE)
        frown = pose in ("sad", "hurt", "angry")
        sh.mark(row + (1 if frown else -1), m - wide - 1, LINE)
        sh.mark(row + (1 if frown else -1), m + wide, LINE)
        return
    kind = g["mouth"]
    if opened:  # a boca aberta, com a língua (ou os dentes, no ataque)
        for c in (m - 1, m):
            sh.mark(row, c, PUPIL)
            sh.mark(row + 1, c, WHITE if pose == "attack" else CHEEK)
        if pose == "happy":
            sh.mark(row - 1, m - 2, LINE)
            sh.mark(row - 1, m + 1, LINE)
    elif pose in ("eat", "angry"):
        for c in range(m - 2, m + 2):
            sh.mark(row, c, LINE)
    elif pose in ("sad", "hurt"):
        sh.mark(row, m - 1, LINE)
        sh.mark(row, m, LINE)
        sh.mark(row + 1, m - 2, LINE)
        sh.mark(row + 1, m + 1, LINE)
    elif pose == "sleep":
        sh.mark(row, m - 1, LINE)
    elif kind in ("gato", "sorriso"):
        for c, dr in ((m - 2, 0), (m - 1, 1), (m, 1), (m + 1, 0)):
            sh.mark(row + dr, c, LINE)
        if kind == "sorriso":
            sh.mark(row, m - 1, CHEEK)
            sh.mark(row, m, CHEEK)
    elif kind == "bico":
        sh.mark(row, m - 1, ACC)
        sh.mark(row, m, ACC_D)
        sh.mark(row + 1, m - 1, ACC_D)
    else:
        sh.mark(row, m - 1, LINE)
        sh.mark(row, m, LINE)
        if kind == "presa":
            sh.mark(row + 1, m - 1, WHITE)


# --- o equipamento ---------------------------------------------------------------------------------

def _gear(sh: _Sheet, gear: tuple[str, int, int], at: dict, body: str, s: float, frame: int) -> None:
    """O equipamento no corpo, pela raridade do item (19/11/2026, o dono: "o que precisa ser perceptível são itens de
    raridade maior e eles precisam ter um visual mais único, mas vai haver momento onde vão tá com todos slot com essa
    raridade"): o comum e o incomum não aparecem (ficam na Ficha e no baú); o raro é a marquinha, na cor do item, sem
    mudar a forma; o épico é o detalhe que muda o contorno num ponto; o lendário é o visual único, em cor de joia e com
    o brilho, feito para as seis peças conviverem sem esconder o corpo. As cores vêm da paleta (`palette(gear=...)`)."""
    kind, shape, tier = gear
    if tier <= 1:
        return
    if shape >= UNIQUE_SHAPE:  # o único novo: o desenho dele, sempre no lendário
        _gear_unico(sh, kind, UNIQUE_LOOKS[shape - UNIQUE_SHAPE], at, body, s, frame)
    elif tier == 2:
        _gear_raro(sh, kind, shape, at)
    elif tier >= 4:
        _gear_lendario(sh, kind, shape, at, body, s, frame)
    else:
        _gear_epico(sh, (kind, shape), at, body, s, frame)


def _gear_raro(sh: _Sheet, kind: str, shape: int, at: dict) -> None:
    """O item raro: a marquinha na cor dele, pintada sobre o corpo (só onde já há desenho), sem mudar a forma."""
    top, half, hx = at["head"]
    cx = round(hx)
    eye, gap = at["eye"]
    gap = at.get("gap", gap)
    ew, eh = at.get("eye_w", 2), at.get("eye_h", 2)
    paint = lambda r, c, col=GEAR: sh.filled(r, c) and sh.mark(r, c, col, over=True)  # noqa: E731
    if kind == "elmo":  # a faixa no alto da cabeça, com a pedra no meio (ou as três pontinhas da coroa)
        w = max(2, sh.half(top + 1, hx))
        for c in range(cx - w, cx + w):
            paint(top + 1, c, GEAR_L if c % 2 else GEAR)
        paint(top + 1, cx - 1, GEM)
        if shape == 2:
            for c in (cx - w + 1, cx - 1, cx + w - 2):
                paint(top, c, GEAR_L)
    elif kind == "oculos":  # o aro fino sobre os olhos
        fc = round(at.get("cx", hx)); left, right = fc - gap - ew, fc + gap
        lenses = (left,) if at.get("cyclops") else ((right,) if shape == 2 else (left, right))
        for col in lenses:
            for c in range(col, col + ew):
                paint(eye - eh, c, GEAR_L)
            for r in range(eye - eh + 1, eye + 1):  # e os lados do aro, dentro do rosto
                paint(r, col - 1, GEAR)
                paint(r, col + ew, GEAR)
            for r in range(eye - eh + 1, eye + 2):  # e a lente: o branco do olho na cor clara do item (todo olho tem)
                for c in range(col, col + ew):
                    if sh.ink[r][c] == WHITE:
                        sh.mark(r, c, GEAR_L, over=True)
    elif kind == "lenco":  # a faixa no pescoço, abaixo da boca (na primeira linha do corpo livre do rosto)
        r0 = min(FLOOR - 3, max(at["neck"], (at.get("mouth") or 0) + 1))
        for r in range(r0, FLOOR - 1):
            free = [c for c in range(SIZE) if sh.part[r][c] in ("B", "C") and not sh.ink[r][c]]
            if len(free) >= 2:
                for c in free:
                    paint(r, c, GEAR if c % 3 else GEAR_L)
                break
    elif kind == "amuleto":  # o pingente no peito: a pedra e o elo, nas duas primeiras casas do corpo em volta do peito
        r = min(FLOOR - 3, max(at["neck"] + 3, at["chest"]))
        cx = _chest_col(sh, r, cx)
        done = 0
        for rr, cc in ((r, cx - 1), (r - 1, cx - 1), (r, cx), (r + 1, cx - 1), (r - 1, cx), (r + 1, cx)):
            if done < 2 and sh.filled(rr, cc) and sh.ink[rr][cc] not in (PUPIL, WHITE, SPARK):
                sh.mark(rr, cc, GEM if done == 0 else GEAR_L, over=True)
                done += 1
    elif kind == "luvas":  # a mão na cor do item
        for r, c in at.get("hands") or [at["side"]]:
            for dr, dc in ((0, 0), (1, 0), (0, 1), (1, 1)):
                for cc in (c + dc, SIZE - 1 - c - dc):
                    paint(r + dr, cc)
    elif kind == "botas":  # o pé na cor do item: a linha mais baixa do corpo (o fantasma flutua, e o pé dele é a ponta)
        low = max((r for r in range(SIZE) if any(sh.part[r][c] is not None for c in range(SIZE))), default=FLOOR)
        for c in range(SIZE):
            if sh.part[low][c] is not None:
                paint(low, c)


def _gear_lendario(sh: _Sheet, kind: str, shape: int, at: dict, body: str, s: float, frame: int) -> None:
    """O item lendário: o visual único, em cor de joia (`GEM`), com um elemento forte numa zona só de cada peça (a coroa
    na cabeça, a lente nos olhos, a fita atrás, a joia na frente do peito, as mãos e os pés) e no máximo um brilho
    (`SPARK`) por peça: as seis juntas compõem, não viram chuvisco, e o bicho continua à vista."""
    top, half, hx = at["head"]
    cx = round(hx)
    eye, gap = at["eye"]
    gap = at.get("gap", gap)
    ew, eh = at.get("eye_w", 2), at.get("eye_h", 2)
    w = max(2, half)
    def light(r, c, col=GEM, over=False):  # um pixel da peça, só no vazio (ou por cima, com over) e longe da beira
        if 2 <= r < SIZE - 1 and 2 <= c < SIZE - 2 and (over or not sh.filled(r, c)):
            sh.set(r, c, "S", "G")
            sh.mark(r, c, col, over=True)
    if kind == "elmo":
        band = [c for c in range(cx - w, cx + w) if sh.filled(top + 1, c)]
        if shape == 0:  # o diadema: a faixa de ouro na testa e a pedra grande no meio
            for c in band:
                sh.mark(top + 1, c, GEAR_L, over=True)
            light(top + 1, cx - 1, GEM, over=True)
            light(top + 1, cx, GEM, over=True)
            light(top, cx - 1, SPARK, over=True)
        elif shape == 1:  # os chifres de joia, subindo dos lados da cabeça e curvando para fora
            for side in (-1, 1):
                c0 = cx - w if side < 0 else cx + w - 1
                for dr, dc in ((-1, 0), (-2, 0), (-3, side)):
                    light(top + dr, c0 + dc, GEM)
                light(top - 4, c0 + side, GEAR_L)
        else:  # a coroa: a faixa de ouro e as duas pontas de joia dos lados do enfeite
            for c in band:
                sh.mark(top + 1, c, GEAR_L, over=True)
            for dc in (-w, w - 1):
                light(top, cx + dc, GEM)
                light(top - 1, cx + dc, GEM)
            light(top - 2, cx - w, SPARK)
    elif kind == "oculos":  # a lente de joia sobre o branco do olho, o aro de ouro em cima e um brilho
        fc = round(at.get("cx", hx)); left, right = fc - gap - ew, fc + gap
        lenses = (left,) if at.get("cyclops") else ((right,) if shape == 2 else (left, right))
        for col in lenses:
            for r in range(eye - eh + 1, eye + 2):
                for c in range(col, col + ew):
                    if sh.ink[r][c] == WHITE:
                        sh.mark(r, c, GEM, over=True)
            for c in range(col, col + ew):  # o aro de ouro em cima do olho, sempre (no calombo do sapo, ele sai um pixel)
                light(eye - eh, c, GEAR_L, over=True)
        sh.mark(eye - eh + 1, lenses[0], SPARK, over=True)
        if shape == 1 and len(lenses) == 2:  # a viseira: a ponte de ouro ligando as duas lentes
            for c in range(left + ew, right):
                if sh.filled(eye - eh, c):
                    sh.mark(eye - eh, c, GEAR_L, over=True)
        elif shape == 2:  # o monóculo: a correntinha de ouro, por cima do corpo
            light(eye + 2, right + ew, GEAR_L, over=True)
            light(eye + 3, right + ew, GEAR_L, over=True)
    elif kind == "lenco":
        r = min(FLOOR - 3, max(at["neck"], (at.get("mouth") or 0) + 1))
        for c in range(SIZE):  # a faixa de ouro no pescoço, com a pedra no meio
            if sh.part[r][c] in ("B", "C") and not sh.ink[r][c]:
                sh.mark(r, c, GEAR_L, over=True)
        light(r, cx - 1, GEM, over=True)
        cols = [c for c in range(SIZE) if sh.part[r][c] is not None]
        if cols:
            end = max(cols) + 1
            if shape == 2:  # o manto de joia: a barra curta dos dois lados
                for k in range(3):
                    light(r + 1 + k, min(cols) - 1, GEM)
                    light(r + 1 + k, end, GEM)
            else:  # a estola: uma fita de joia que esvoaça para trás (o lado da cauda), a cada quadro
                wave = frame % 2
                d = at.get("tail_dir", 1)
                start = end if d > 0 else min(cols) - 1
                path = ((0, 0), (1, 1), (2, 1 + wave), (3, 2)) if shape == 0 else ((1, 0), (2, 1), (3, 1 + wave), (4, 1 + wave))
                for k, (dr, dc) in enumerate(path):
                    light(r + dr, start + d * dc, GEAR_L if k == len(path) - 1 else GEM)
    elif kind == "amuleto":  # a joia que flutua na frente do peito, subindo e descendo
        r = min(FLOOR - 4, max(at["neck"] + 2, at["chest"])) - frame % 2
        cx = _chest_col(sh, r + 1, cx)
        size = 3 if shape == 1 else 2
        for dr in range(size):
            for dc in range(size):
                if size == 3 and (dr, dc) in ((0, 0), (0, 2), (2, 0), (2, 2)):
                    continue  # o losango
                light(r + dr, cx - size // 2 - (size == 2) + dc, GEM, over=True)
        light(r, cx - 1, SPARK, over=True)
        if shape == 2:  # a medalha: a moldura de ouro dos lados
            light(r, cx - 2, GEAR_L, over=True)
            light(r, cx + 1, GEAR_L, over=True)
    elif kind == "luvas":  # as mãos de joia: o punho de 2×2 na cor da pedra (a manopla ganha a ponta de ouro)
        for r, c in at.get("hands") or [at["side"]]:
            for dr, dc in ((0, 0), (1, 0), (0, 1), (1, 1)):
                for cc in (c + dc, SIZE - 1 - c - dc):
                    light(r + dr, cc, GEM, over=True)
            if shape == 2:
                light(r - 1, c, GEAR_L)
                light(r - 1, SIZE - 1 - c, GEAR_L)
    elif kind == "botas":  # os pés na cor da joia e a asinha de ouro no tornozelo
        for c in range(SIZE):
            if sh.part[FLOOR][c] is not None:
                sh.mark(FLOOR, c, GEM, over=True)
        for r, c in at.get("feet") or [(at.get("bottom", FLOOR), cx - 3)]:
            for side, col in ((-1, c - 1), (1, SIZE - c)):
                light(FLOOR - 1, col, GEAR_L)
                if shape != 1:
                    light(FLOOR - 2, col + side, GEAR_L)


def _gear_unico(sh: _Sheet, kind: str, key: str, at: dict, body: str, s: float, frame: int) -> None:
    """Os vinte únicos (`petunique.UNIQUES`), cada um com o traço dele no corpo, pela lore (a bíblia de arte, seção 2):
    a pena do Grifo, a faixa de vidro do Abismo, as placas da casca, a água que sobe, a pedra rachada, o gorro do Mamute, o
    musgo que brota e as lascas no cordão (os de 02/12/2026); o magma que pinga, as pontas em brasa, a lente da onda, as
    pontas de tentáculo, a semente que bate, a asa de folha, o estalo, a nuvem sobre os olhos, o véu da lua, o eclipse, o
    pico nevado e o espinho de pedra (os de 17/11/2026). Como o lendário genérico: uma zona por peça, um brilho no máximo, e o
    corpo continua à vista. As cores são as do item (`palette(gear=...)`): GEAR_D a escura, GEAR a cor, GEAR_L a clara e
    GEM a do elemento."""
    top, half, hx = at["head"]
    cx = round(hx)
    eye, gap = at["eye"]
    gap = at.get("gap", gap)
    ew, eh = at.get("eye_w", 2), at.get("eye_h", 2)
    w = max(2, half)
    def light(r, c, col=GEM, over=False):  # um pixel da peça, só no vazio (ou por cima, com over) e longe da beira
        if 2 <= r < SIZE - 1 and 2 <= c < SIZE - 2 and (over or not sh.filled(r, c)):
            sh.set(r, c, "S", "G")
            sh.mark(r, c, col, over=True)
    fc = round(at.get("cx", hx))
    left, right = fc - gap - ew, fc + gap
    lenses = (left,) if at.get("cyclops") else (left, right)
    if key == "oculos_grifo":  # as lentes de vidro de tempestade, o aro claro e a pena do Grifo subindo da haste de trás
        for col in lenses:
            for r in range(eye - eh + 1, eye + 2):
                for c in range(col, col + ew):
                    if sh.ink[r][c] == WHITE:
                        sh.mark(r, c, GEAR, over=True)
            for c in range(col - 1, col + ew + 1):
                if sh.filled(eye - eh, c):
                    sh.mark(eye - eh, c, GEAR_L, over=True)
        sh.mark(eye - eh + 1, lenses[0], SPARK, over=True)
        c0 = lenses[0] - 2  # a haste de trás: a pena sobe por fora da cabeça, curvando para trás
        light(eye - eh, c0, GEAR_L)
        light(eye - eh - 1, c0, GEM)
        light(eye - eh - 2, c0 - 1, GEM)
        light(eye - eh - 3, c0 - 1, GEAR_L)
    elif key == "viseira_abismo":  # a faixa de vidro escuro de um olho ao outro; o olho brilha roxo por trás dela
        c1 = (lenses[-1] + ew) if len(lenses) > 1 else lenses[0] + ew
        for r in range(eye - eh + 1, eye + 1):
            for c in range(lenses[0] - 1, c1 + 1):
                if sh.filled(r, c):
                    sh.mark(r, c, GEM if sh.ink[r][c] == PUPIL else GEAR_D, over=True)
        for c in range(lenses[0] - 1, c1 + 1):  # a beira de cima, clara, com o reflexo
            if sh.filled(eye - eh, c):
                sh.mark(eye - eh, c, GEAR, over=True)
        sh.mark(eye - eh, lenses[0], GEAR_L, over=True)
    elif kind == "botas" and key == "botas_carapaca":  # as placas da casca: o pé escuro, a placa clara em cima e o ferrão aceso atrás
        for c in range(SIZE):
            if sh.part[FLOOR][c] is not None:
                sh.mark(FLOOR, c, GEAR, over=True)
        for r, c in at.get("feet") or [(at.get("bottom", FLOOR), cx - 3)]:
            for col, side in ((c, -1), (SIZE - 1 - c, 1)):
                if sh.filled(FLOOR - 1, col):
                    sh.mark(FLOOR - 1, col, GEAR_L, over=True)
                light(FLOOR, col + side, GEM)  # o ferrão, colado no calcanhar
    elif key == "sandalias_mare":  # o pé claro com a tira, e a água que sobe em volta dele, a cada passo
        for c in range(SIZE):
            if sh.part[FLOOR][c] is not None:
                sh.mark(FLOOR, c, GEAR_L, over=True)
        for r, c in at.get("feet") or [(at.get("bottom", FLOOR), cx - 3)]:
            for col, side in ((c, -1), (SIZE - 1 - c, 1)):
                if sh.filled(FLOOR - 1, col):
                    sh.mark(FLOOR - 1, col, GEAR, over=True)
                light(FLOOR, col + side, GEM)  # a poça colada no pé; a gota que sobe a cada passo é da cena (PET_UNIQ_FX)
                light(FLOOR - 1, col + side, GEAR_L if frame % 2 else GEM)
    elif key == "luvas_tremor":  # o punho de pedra, com a rachadura acesa num canto
        for r, c in at.get("hands") or [at["side"]]:
            for dr, dc in ((0, 0), (1, 0), (0, 1), (1, 1)):
                for cc in (c + dc, SIZE - 1 - c - dc):
                    light(r + dr, cc, GEAR if dr else GEAR_L, over=True)
            for cc in (c + 1, SIZE - 2 - c):
                light(r + 1, cc, GEM, over=True)
    elif key == "gorro_geleira":  # o gorro de pelo branco no alto da cabeça, a faixa azul e um pingente de gelo de cada lado
        band = [c for c in range(cx - w, cx + w) if sh.filled(top + 1, c)]
        for c in band:
            sh.mark(top, c, GEAR_L, over=True) if sh.filled(top, c) else light(top, c, GEAR_L)
            sh.mark(top + 1, c, GEAR, over=True)
        for c in band[1:-1]:
            light(top - 1, c, GEAR_L)
        if band:
            light(top - 1, band[1] if len(band) > 2 else band[0], SPARK, over=True)
            for c in (band[0] - 1, band[-1] + 1):
                light(top + 1, c, GEAR_L)
                light(top + 2, c, GEM)
    elif key == "cachecol_musgo":  # o cachecol listrado no pescoço, a ponta caindo para trás e a folhinha que brota
        r = min(FLOOR - 3, max(at["neck"], (at.get("mouth") or 0) + 1))
        cols = [c for c in range(SIZE) if sh.part[r][c] in ("B", "C") and not sh.ink[r][c]]
        for c in cols:
            sh.mark(r, c, GEAR_L if c % 3 == 0 else GEAR, over=True)
        allc = [c for c in range(SIZE) if sh.part[r][c] is not None]
        if allc:
            d = at.get("tail_dir", 1)
            start = max(allc) + 1 if d > 0 else min(allc) - 1
            for k, (dr, dc) in enumerate(((0, 0), (1, 0), (2, 1), (3, 1 + frame % 2))):
                light(r + dr, start + d * dc, GEAR if k < 3 else GEAR_L)
            light(r - 1, start, GEM)  # o broto
    elif key == "colar_lascas":  # o cordão escuro e as três lascas, a do meio acesa
        r = min(FLOOR - 4, max(at["neck"] + 2, at["chest"]))
        cx = _chest_col(sh, r + 1, cx)
        light(r, cx - 2, GEAR_D, over=True)  # o cordão em V
        light(r, cx + 1, GEAR_D, over=True)
        light(r + 1, cx - 1, GEAR_L, over=True)  # a lasca, em pé, com o miolo aceso
        light(r + 2, cx - 1, GEM, over=True)
        light(r + 2, cx, GEAR, over=True)
        light(r + 3, cx - 1, GEAR, over=True)
    elif key == "punhos_magma":  # a crosta escura em cima, o magma aceso embaixo e a gota que pinga a cada passo
        for r, c in at.get("hands") or [at["side"]]:
            for dr, dc in ((0, 0), (1, 0), (0, 1), (1, 1)):
                for cc in (c + dc, SIZE - 1 - c - dc):
                    light(r + dr, cc, GEAR_D if dr == 0 else GEM, over=True)
            light(r + 1, c, GEAR_L, over=True)
            if frame % 2:
                light(r + 2, c + 1, GEM)
                light(r + 2, SIZE - 2 - c, GEM)
    elif key == "coroa_cinzas":  # o aro de ouro queimado, manchado de carvão, e as três pontas em brasa, que tremem como o fogo
        band = [c for c in range(cx - w, cx + w) if sh.filled(top + 1, c)]
        for c in band:
            sh.mark(top + 1, c, GEAR_D if c % 3 == 2 else GEAR_L, over=True)
        if band:
            mid = (band[0] + band[-1]) // 2
            for c in (band[0], mid, band[-1]):
                light(top, c, GEAR_L, over=True)
                light(top - 1, c, SPARK if (c == mid) == bool(frame % 2) else GEM, over=True)
            light(top + 1, mid, GEM, over=True)
    elif key == "monoculo_fundo":  # a lente da onda num olho só, o aro de madrepérola e a corrente de pérolas caindo
        col = lenses[-1]
        for r in range(eye - eh + 1, eye + 2):
            for c in range(col, col + ew):
                if sh.ink[r][c] == WHITE:
                    sh.mark(r, c, GEM, over=True)
        for c in range(col - 1, col + ew + 1):
            light(eye - eh, c, GEAR_L, over=True)
        light(eye - eh + 1, col + ew, GEAR_L, over=True)
        sh.mark(eye - eh + 1, col, SPARK, over=True)
        for k, dr in enumerate((2, 3, 4)):  # as pérolas, com um vão entre elas, e a concha na ponta
            light(eye - eh + 1 + dr, col + ew + (k > 1), GEAR_L if k < 2 else GEM, over=True)
    elif key == "capa_kraken":  # o fecho de pérola no pescoço, a capa caindo dos dois lados e as pontas de tentáculo
        r = min(FLOOR - 3, max(at["neck"], (at.get("mouth") or 0) + 1))
        light(r, cx - 1, GEM, over=True)
        cols = [c for c in range(SIZE) if sh.part[r][c] is not None]
        if cols:
            for edge, side in ((min(cols) - 1, -1), (max(cols) + 1, 1)):
                for k in range(4):
                    light(r + k, edge, GEAR_D if k < 2 else GEAR)
                light(r + 4, edge + side * (frame % 2), GEAR_L)  # a ponta do tentáculo, que se mexe
    elif key == "raiz_antiga":  # a semente em coração no peito, o miolo que bate e o cordão de raiz
        r = min(FLOOR - 4, max(at["neck"] + 2, at["chest"]))
        cx = _chest_col(sh, r + 1, cx)
        for dr, dc in ((0, -2), (0, 0), (1, -2), (1, 0), (2, -1)):  # o coração: dois lobos e a ponta
            light(r + dr, cx + dc, GEAR_D, over=True)
        light(r + 1, cx - 1, SPARK if frame % 2 else GEM, over=True)  # o miolo, batendo
        light(r - 1, cx - 3, GEAR, over=True)  # o cordão de raiz
        light(r - 1, cx + 1, GEAR, over=True)
    elif key == "sandalias_vento":  # o pé verde, a asa de folha no tornozelo e o vento passando por baixo
        for c in range(SIZE):
            if sh.part[FLOOR][c] is not None:
                sh.mark(FLOOR, c, GEAR, over=True)
        for r, c in at.get("feet") or [(at.get("bottom", FLOOR), cx - 3)]:
            for col, side in ((c, -1), (SIZE - 1 - c, 1)):
                light(FLOOR - 1, col + side, GEM)  # a asa, saindo do tornozelo para fora e para cima
                light(FLOOR - 2, col + 2 * side, GEAR_L)
                light(FLOOR, col + side * (1 + frame % 2), GEAR_L)  # o vento
    elif key == "grevas_trovao":  # o pé de bronze, a caneleira escura em cima e o estalo, que pisca no passo
        for c in range(SIZE):
            if sh.part[FLOOR][c] is not None:
                sh.mark(FLOOR, c, GEAR_L, over=True)
        for r, c in at.get("feet") or [(at.get("bottom", FLOOR), cx - 3)]:
            for col, side in ((c, -1), (SIZE - 1 - c, 1)):
                if sh.filled(FLOOR - 1, col):
                    sh.mark(FLOOR - 1, col, GEAR, over=True)
                if frame % 2:
                    light(FLOOR - 1, col + side, GEM)
                    light(FLOOR - 2, col + 2 * side, SPARK)
    elif key == "olho_tempestade":  # a nuvem de tormenta por cima dos olhos e os olhos acesos de ouro, calmos
        c1 = (lenses[-1] + ew) if len(lenses) > 1 else lenses[0] + ew
        for c in range(lenses[0] - 1, c1 + 1):
            light(eye - eh, c, GEAR if (c + frame) % 3 else GEAR_D, over=True)
            light(eye - eh - 1, c, GEAR_D) if lenses[0] <= c < c1 else None
        for col in lenses:
            for r in range(eye - eh + 1, eye + 2):
                for c in range(col, col + ew):
                    if sh.ink[r][c] == WHITE:
                        sh.mark(r, c, GEM, over=True)
        sh.mark(eye - eh + 1, lenses[0], SPARK, over=True)
    elif key == "veu_lua":  # o véu fino no pescoço, com as estrelinhas, e a ponta longa caindo para trás
        r = min(FLOOR - 3, max(at["neck"], (at.get("mouth") or 0) + 1))
        for c in range(SIZE):
            if sh.part[r][c] in ("B", "C") and not sh.ink[r][c]:
                sh.mark(r, c, GEAR_L if c % 3 == 1 else GEAR, over=True)
        light(r, cx - 1, GEM, over=True)  # a lua sem nome, presa no véu
        cols = [c for c in range(SIZE) if sh.part[r][c] is not None]
        if cols:
            d = at.get("tail_dir", 1)
            start = max(cols) + 1 if d > 0 else min(cols) - 1
            for k, (dr, dc) in enumerate(((0, 0), (1, 1), (1, 2), (2, 3 - frame % 2), (3, 4 - frame % 2))):
                light(r + dr, start + d * dc, GEAR if k < 3 else GEAR_L)
    elif key == "medalha_eclipse":  # a medalha redonda: o disco escuro da lua e a coroa de luz em volta, na fita em V
        r = min(FLOOR - 4, max(at["neck"] + 2, at["chest"])) - frame % 2
        cx = _chest_col(sh, r + 1, cx)
        for dr, dc in ((0, -1), (1, -2), (1, 0), (2, -1)):
            light(r + dr, cx + dc, GEAR_L, over=True)
        light(r + 1, cx - 1, GEAR_D, over=True)
        light(r, cx - 2, GEM, over=True)
        light(r - 1, cx - 2, GEAR, over=True)  # a fita
        light(r - 1, cx, GEAR, over=True)
    elif key == "elmo_montanha":  # o elmo de pedra clara, o pico no meio com a neve no cume e o veio de cristal aceso
        band = [c for c in range(cx - w, cx + w) if sh.filled(top + 1, c)]
        for c in band:
            sh.mark(top + 1, c, GEAR, over=True)
            sh.mark(top, c, GEAR_L, over=True) if sh.filled(top, c) else light(top, c, GEAR_L)
        if band:
            mid = (band[0] + band[-1]) // 2
            for c in (mid - 1, mid, mid + 1):
                light(top - 1, c, GEAR if c != mid - 1 else GEAR_L, over=True)
            light(top - 2, mid, SPARK, over=True)  # a neve do cume
            light(top + 1, band[-1], GEM, over=True)  # o veio aceso
    elif key == "bracadeiras_golem":  # o bloco de pedra no antebraço, a runa acesa e o espinho que devolve a pancada
        for r, c in at.get("hands") or [at["side"]]:
            for dr, dc in ((0, 0), (1, 0), (0, 1), (1, 1)):
                for cc in (c + dc, SIZE - 1 - c - dc):
                    light(r + dr, cc, GEAR_D if dc == 1 else GEAR, over=True)
            for cc in (c, SIZE - 1 - c):
                light(r, cc, GEM, over=True)
            light(r, c - 1, GEAR_L)  # o espinho, para fora
            light(r, SIZE - c, GEAR_L)
    else:
        _gear_lendario(sh, kind, 0, at, body, s, frame)


def _gear_epico(sh: _Sheet, gear: tuple[str, int], at: dict, body: str, s: float, frame: int) -> None:
    """O item épico: o detalhe que muda o contorno num ponto (a calota do elmo, a meia-armação, a faixa, o pingente, o
    punho, a bota), no material do item."""
    kind, shape = gear
    top, half, hx = at["head"]
    cx = round(hx)
    eye, gap = at["eye"]
    gap = at.get("gap", gap)
    ew, eh = at.get("eye_w", 2), at.get("eye_h", 2)
    big = s / ZOOM >= .85
    mir = lambda c: 2 * cx - 1 - c  # noqa: E731 - o espelho em volta do centro da cabeça
    if kind == "elmo":  # (19/11/2026: só o alto da cabeça, até duas linhas abaixo do topo; antes ia até os olhos e
        # cobria a cabeça inteira, com as proteções do rosto: o equipamento completo pintava mais da metade do bichinho)
        brow = top  # a aba: o elmo é a calota do alto da cabeça (duas linhas, com a de cima)
        if shape == 2:  # a coroa: a faixa em cima da cabeça e as pontas
            band = (top,)
            for r in band:
                w = max(2, sh.half(r, hx))
                for c in range(cx - w, cx + w):
                    sh.set(r, c, "S", "G")
            w = max(2, sh.half(top, hx))
            for c0, hgt in ((cx - w, 2), (cx - 1, 2 + big), (mir(cx - w), 2)):
                for k in range(hgt):
                    sh.set(top - 1 - k, c0, "S", "G")
                    if c0 == cx - 1:
                        sh.set(top - 1 - k, cx, "S", "G")
                sh.mark(top - hgt, c0, GEAR_L, over=True)
            sh.mark(top + 1, cx - 1, GEM, over=True)
            sh.mark(top + 1, cx, GEM, over=True)
            sh.mark(top, cx - 1, SPARK, over=True)
            return
        for r in range(top - 1, brow + 1):  # o domo: cobre o alto da cabeça e passa um pixel de cada lado na aba
            w = (sh.half(r, hx) + (r == brow)) if r >= top else max(2, half)
            for c in range(cx - w, cx + w):
                sh.set(r, c, "S", "G")
        w = sh.half(brow, hx) + 1
        for c in range(cx - w, cx + w):  # a aba clara
            sh.mark(brow, c, GEAR_L, over=True)
        if shape == 0:  # o gorro: o pompom e as listras
            for dr, dc in ((-2, -1), (-2, 0)):
                sh.set(top + dr, cx + dc, "S", "G")
            sh.mark(top - 2, cx - 1, GEAR_L, over=True)
            for r in range(top, brow, 2):
                for c in range(cx - sh.half(r, hx) - 1, cx + sh.half(r, hx) + 1):
                    if sh.ramp[r][c] == "G" and not sh.ink[r][c]:
                        sh.mark(r, c, GEAR, over=True)
        else:  # o elmo: a crista na cor da pedra e as proteções do rosto
            for k in range(2):
                sh.set(top - 2 - k, cx - 1, "S", "G")
                sh.mark(top - 2 - k, cx - 1, GEM, over=True)
            sh.mark(top, cx - 1, GEM, over=True)
    elif kind == "oculos":
        fc = round(at.get("cx", hx)); left, right = fc - gap - ew, fc + gap
        if at.get("cyclops"):
            left = right = cx - ew // 2
        rows = range(eye - eh + 1, eye + 2)  # a altura do olho
        if shape == 1:  # a viseira: a faixa na cor da pedra, da largura da cabeça, com o friso em cima e o reflexo; as
            # pupilas aparecem pela lente (19/11/2026: a de antes passava da cabeça e cobria o rosto, um terço do bichinho)
            span = range(left - 1, right + ew + 1) if not at.get("cyclops") else range(left - 1, left + ew + 1)
            for c in span:  # de um olho ao outro, não a cabeça inteira: o friso e uma faixa só, na linha de cima dos olhos
                sh.mark(rows[0] - 1, c, GEAR_D, over=True)
                if sh.ink[rows[0]][c] not in (PUPIL, GLOW, ODD):
                    sh.mark(rows[0], c, GEM, over=True)
            for c in (span[1], span[2]):
                sh.mark(rows[0], c, SPARK, over=True)
            return
        lenses = (left,) if shape == 2 or at.get("cyclops") else (left, right)
        if shape == 2:
            lenses = (right,)
        for col in lenses:  # a meia-armação: o aro de cima, claro, e a lente na cor da pedra sobre o branco do olho (sem
            # os aros dos lados e de baixo, que fechavam o rosto)
            for c in range(col - 1, col + ew + 1):
                sh.mark(rows[0] - 1, c, GEAR, over=True)
            for r in rows:
                for c in range(col, col + ew):
                    if sh.ink[r][c] == WHITE:
                        sh.mark(r, c, GEM, over=True)
            sh.mark(rows[0], col - 1, GEAR_D, over=True)
            sh.mark(rows[0], col + ew, GEAR_D, over=True)
        if shape == 0 and len(lenses) == 2:  # a ponte entre os aros (as hastes até os lados da cabeça saíram: cobriam o rosto)
            for c in range(left + ew + 1, right - 1):
                sh.mark(rows[0], c, GEAR, over=True)
        elif shape == 2:  # o monóculo e a correntinha
            for k in range(4):
                sh.mark(rows[-1] + 2 + k, right + ew + (k // 2), GEAR_L, over=True)
    elif kind == "lenco":
        r = min(FLOOR - 3, max(at["neck"], (at.get("mouth") or 0) + 1))  # abaixo da boca: o rosto pinta por cima
        for rr in (r,):  # a faixa no pescoço, um pixel mais larga que o corpo (uma linha: antes eram duas)
            w = max(sh.half(rr, hx), 2) + 1
            for c in range(cx - w, cx + w):
                sh.set(rr, c, "S", "G")
        if shape == 0:  # o lenço: as bolinhas e a ponta na frente
            for c in range(cx - sh.half(r, hx), cx + sh.half(r, hx), 3):
                sh.mark(r, c, GEAR_L, over=True)
            for k, w in enumerate((2, 1)):
                for c in range(cx - w, cx - w + w + (w > 1)):
                    sh.set(r + 1 + k, c, "S", "G")
        elif shape == 1:  # o cachecol: listrado, com a ponta comprida do lado, que balança
            for c in range(SIZE):
                if sh.ramp[r][c] == "G" and c % 3 == 0:
                    sh.mark(r, c, GEAR_L, over=True)
            right = cx + max(sh.half(r + 1, hx), 2)
            for k in range(3 + big):  # a ponta do lado, fina, que balança
                c = right + (k + frame) % 2
                sh.set(r + 1 + k, c, "S", "G")
                if k % 2:
                    sh.mark(r + 1 + k, c, GEAR_L, over=True)
        else:  # a capinha, atrás do corpo, até a cintura (a que abria até o chão fazia um sino e escondia as pernas)
            for rr in range(r + 1, min(FLOOR - 2, r + 5)):
                spread = 1
                left = min((c for c in range(SIZE) if sh.part[rr][c] in ("B", "C", "S") and sh.ramp[rr][c] != "G"), default=None)
                if left is None:
                    continue
                rightmost = max(c for c in range(SIZE) if sh.part[rr][c] is not None)
                for k in range(1, spread + 1):
                    for c in (left - k, rightmost + k):
                        if 0 <= c < SIZE and not sh.filled(rr, c):
                            sh.set(rr, c, "S", "G")
            sh.mark(r, cx - 1, GEM, over=True)
            sh.mark(r, cx, GEM, over=True)
    elif kind == "amuleto":
        neck = at["neck"]
        r = min(FLOOR - 3, max(neck + 3, at["chest"]))
        cx = _chest_col(sh, r, cx)
        w = max(2, sh.half(neck, cx) - 1)
        for k in range(r - neck):  # a corrente em V, do pescoço até o pingente
            c = cx - w + round(k * (w - 1) / max(1, r - neck - 1))
            sh.mark(neck + k, c, GEAR_L, over=True)
            sh.mark(neck + k, mir(c), GEAR_L, over=True)
        if shape == 0:  # o colar: as contas grossas e a do meio, na cor da pedra, com o engaste embaixo
            for k in range(0, r - neck, 2):
                c = cx - w + round(k * (w - 1) / max(1, r - neck - 1))
                for cc in (c, c + 1):
                    sh.mark(neck + k, cc, GEAR, over=True)
                    sh.mark(neck + k, mir(cc), GEAR, over=True)
            for dr in (0, 1):
                for dc in (-1, 0):
                    sh.mark(r + dr, cx + dc, GEM, over=True)
            for dc in (-2, -1, 0, 1):
                sh.mark(r + 2, cx + dc, GEAR_D, over=True)
            sh.mark(r, cx - 1, SPARK, over=True)
        elif shape == 1:  # o amuleto: a pedra grande na moldura
            for dr in range(-1, 2):
                for dc in range(-2, 1):
                    sh.mark(r + dr, cx + dc, GEAR_D if dr in (-1, 1) or dc in (-2, 0) else GEM, over=True)
            sh.mark(r, cx - 1, SPARK, over=True)
        else:  # a medalha: a fita e a medalha redonda
            for dr, dc, col in ((0, -1, GEAR_L), (0, 0, GEAR), (1, -2, GEAR_L), (1, -1, GEAR), (1, 0, GEAR), (1, 1, GEAR_D),
                                (2, -1, GEAR), (2, 0, GEAR_D)):
                sh.mark(r + dr, cx + dc, col, over=True)
            sh.mark(r + 1, cx - 1, GEM, over=True)
    elif kind == "luvas":
        for r, c in at.get("hands") or [at["side"]]:
            size = 2  # o punho de 2×2 na mão, com a coluna de dentro sobre o braço: cresce um pixel para fora, não mais (os
            for dr in range(2):  # de 3 e 4 de lado engordavam os lados, e o bípede virava serpente)
                for dc in range(size):
                    sh.set(r - dr + 1, c - dc + 1, "S", "G", mirror=True)
            if shape == 0:  # a luva: o punho claro
                for dc in range(size):
                    sh.mark(r + 1, c - dc + 1, GEAR_L, mirror=True, over=True)
            elif shape == 1:  # a braçadeira: as listras e o rebite
                sh.mark(r, c, GEAR_L, mirror=True, over=True)
                sh.mark(r, c - 1, GEAR_L, mirror=True, over=True)
                sh.mark(r + 1, c, GEM, mirror=True, over=True)
            else:  # a manopla: o cravo em cima e a pedra
                sh.set(r, c - 1, "S", "G", mirror=True)
                sh.mark(r, c - 1, GEAR_L, mirror=True, over=True)
                sh.mark(r + 1, c - 1, GEM, mirror=True, over=True)
    elif kind == "botas":
        feet = at.get("feet") or [(at.get("bottom", FLOOR), cx - 3)]
        for r, c in feet:
            base = min(FLOOR, max(r, at.get("bottom", FLOOR) - 1) + 1) if body == "fantasma" else FLOOR
            hgt = 1 if shape == 1 else 2  # o pé e o tornozelo (antes, três linhas de quatro)
            for dr in range(hgt):
                for dc in range(0, 2):
                    sh.set(base - dr, c + dc, "S", "G", mirror=True)
            # (a ponta para fora saiu: alargava a base, e a bolota virava sapo)
            if shape == 0:  # a bota: o cano claro
                for dc in range(0, 2):
                    sh.mark(base - 1, c + dc, GEAR_L, mirror=True, over=True)
            elif shape == 1:  # a sandália: a tira sobre o pé
                for dc in (-1, 1):
                    sh.set(base - 1, c + dc, "S", "G", mirror=True)
                    sh.mark(base - 1, c + dc, GEAR_L, mirror=True, over=True)
            else:  # a greva: a placa clara e a pedra
                for dc in range(0, 2):
                    sh.mark(base - 1, c + dc, GEAR_L, mirror=True, over=True)
                sh.mark(base - 1, c, GEM, mirror=True, over=True)


# --- o quadro --------------------------------------------------------------------------------------

# --- a raridade, o jeito e a história ---------------------------------------------------------------

def _trace(sh: _Sheet, r: int, c: int, steps, ramp: str = "R", mirror: bool = False, cx: float | None = None,
           over: bool = False) -> tuple[int, int]:
    """Um traço pixel a pixel: de (r, c), cada passo (dr, dc). Pinta só no vazio (o corpo fica por cima) e nunca nas
    duas linhas e colunas da beira (o contorno e a beira vazia). `mirror` repete do outro lado do eixo (ou de `cx`)."""
    pts = [(r, c)]
    for dr, dc in steps:
        r, c = r + dr, c + dc
        pts.append((r, c))
    axis = (2 * round(cx) - 1) if cx is not None else SIZE - 1
    for rr, cc in pts:
        for col in ((cc, axis - cc) if mirror else (cc,)):
            if 2 <= rr < SIZE - 1 and 2 <= col < SIZE - 2 and (over or not sh.filled(rr, col)):
                sh.set(rr, col, "S", ramp)
    return pts[-1]


def _tuft(sh: _Sheet, r: int, c: int, steps, ramp: str = "L", mirror: bool = False, cx: float | None = None,
          tip: str | None = "R") -> tuple[int, int]:
    """Um tufo: o traço e, embaixo dele, o mesmo traço um passo mais curto (a base de dois pixels e a ponta de um). Um
    traço de um pixel sozinho lê como perna de aranha; o tufo lê como pelo, chama ou pena. Sai na cor do corpo (`L`),
    com a ponta na cor da raridade: parece parte do bicho, e a raridade se vê."""
    steps = tuple(steps)
    if len(steps) >= 2:
        _trace(sh, r + 1, c, steps[:-1], ramp, mirror, cx)
    end = _trace(sh, r, c, steps, ramp, mirror, cx)
    if tip:
        _trace(sh, end[0], end[1], (), tip, mirror, cx, over=True)
    return end


def _top_of(sh: _Sheet, c: int) -> int | None:
    """A primeira linha com desenho na coluna `c`, de cima para baixo."""
    return next((r for r in range(SIZE) if sh.part[r][c] is not None), None)


def _chest_col(sh: _Sheet, r: int, fallback: int) -> int:
    """A coluna do meio do peito na linha `r` (o meio do corpo ali): em três quartos, a cabeça vai para a frente e o
    peito fica para trás, e o pingente e a medalha se penduram no peito, não embaixo da cabeça."""
    cols = [c for c in range(SIZE) if 0 <= r < SIZE and sh.part[r][c] in ("B", "C")]
    return (min(cols) + max(cols) + 1) // 2 if cols else fallback


def _edge(sh: _Sheet, r: int, cx: float = CX) -> int:
    """A coluna logo à esquerda do corpo na linha `r` (de onde uma peça sai para fora)."""
    return round(cx) - max(1, sh.half(r, cx)) - 1


def _marks(sh: _Sheet, at: dict, kind: int, ramp: str = "R") -> None:
    """As marcas na pele, na cor da raridade: listras, pintas ou divisas no alto do corpo (só onde já há corpo)."""
    top, chest = at["head"][0], at["chest"]
    for r in range(top + 2, min(FLOOR - 1, chest + 4)):
        cols = [c for c in range(SIZE) if sh.part[r][c] in ("B", "C")]
        if len(cols) < 4:
            continue
        left, right = min(cols), max(cols)
        if kind == 0 and (r - top) % 3 in (0, 1):  # as listras grossas: dos lados para dentro
            for c in (left, left + 1, left + 2, right, right - 1, right - 2):
                sh.tint(r, c, ramp)
        elif kind == 1 and (r - top) % 4 in (1, 2):  # as manchas: blocos de 2×2 dos lados
            for c in (left + 1, left + 2, right - 1, right - 2):
                sh.tint(r, c, ramp)
        elif kind == 2 and (r - top) % 4 in (0, 1, 2):  # as divisas (o V) nas costas
            k = (r - top) % 4
            for c in (left + k, left + 1 + k, right - k, right - 1 - k):
                sh.tint(r, c, ramp)


def _raro(sh: _Sheet, body: str, at: dict, s: float) -> None:
    """A peça do raro (19/11/2026): uma por corpo, na cor do corpo com a ponta na cor da raridade. Ela sobe do alto ou
    segue um contorno que já existe, e nunca enche os vãos nem engorda os lados: a forma é o que diz o corpo (os tufos
    dos lados faziam a bolota virar sapo, e a gola fechava o vão dos braços do bípede)."""
    top, half, hx = at["head"]
    big = s / ZOOM >= .85
    m = round(hx)
    if body == "bolota":  # a crista de espinhos no alto da bola
        for dc in (-3, -1, 1, 3)[:4 if big else 3]:
            c = m + dc - (dc > 0)
            tc = _top_of(sh, c)
            if tc is not None:
                _trace(sh, tc - 1, c, ((-1, 0),) if abs(dc) == 1 else (), "L")
                _trace(sh, tc - 1 - (abs(dc) == 1), c, (), "R", over=True)
    elif body == "bipede":  # o rabo de leão: comprido, com o tufo na ponta (a cabeça larga não deixa nada nos ombros)
        if not at.get("tail_tip"):
            _tail(sh, "tufo", at, s)
        for r, c in at.get("tail_tip", [])[:1]:
            for dr, dc in ((0, 0), (-1, 0), (0, 1), (-1, 1)):
                _trace(sh, r + dr, c + dc, (), "R", over=True)
    elif body == "quadrupede":  # a crina: espinhos ao longo do alto da cabeça e das costas
        for c in range(m - max(2, half) - 4, m, 2):
            tc = _top_of(sh, c)
            if tc is not None and tc < FLOOR - 4:
                _trace(sh, tc - 1, c, (), "L", mirror=True, cx=hx)
                _trace(sh, tc - 2, c, (), "R", mirror=True, cx=hx)
    elif body == "ave":  # o penacho longo, abrindo para os lados (fino: não engorda a ave)
        _tuft(sh, top - 1, m - 3, ((-1, -1), (-1, -1), (-1, -1), (-1, 0)) + (((-1, -1),) if big else ()), "A", mirror=True)
    elif body == "serpente":  # a barbatana no alto da cabeça, de trás para a frente
        for k, hgt in enumerate((1, 2, 3, 2)):
            c = m - 2 + k
            tc = _top_of(sh, c)
            if tc is not None:
                end = _trace(sh, tc - 1, c, ((-1, 0),) * (hgt - 1), "A")
                _trace(sh, end[0], end[1], (), "R", over=True)
    elif body == "fantasma":  # as fitas finas que saem da ponta e flutuam
        b = at["bottom"] - 2
        cols = [c for c in range(SIZE) if sh.part[b][c] is not None]
        if cols:
            _trace(sh, b, min(cols) - 1, ((1, -1), (0, -1), (1, -1)), "L")
            _trace(sh, b + 1, max(cols) + 1, ((0, 1), (1, 1)), "L")
            _trace(sh, b + 2, min(cols) - 4, (), "R", over=True)
    elif body == "inseto":  # as antenas de pena: as pontas abrem em leque
        for c in range(SIZE):
            r0 = _top_of(sh, c)
            if r0 is not None and r0 < top - 2:
                _trace(sh, r0 - 1, c, ((0, -1 if c < m else 1),), "R")
    elif body == "golem":  # os cristais finos e altos, plantados no alto dos ombros
        head_l = m - max(2, half) - 1
        for k, hgt in enumerate((2, 3 + big, 2)):
            c = head_l - 1 - 2 * k
            tc = _top_of(sh, c)
            if tc is not None:
                end = _trace(sh, tc - 1, c, ((-1, 0),) * (hgt - 1), "R", mirror=True)
    elif body == "anfibio":  # as guelras de axolote, em três galhos de cada lado da cabeça
        e = at["eye"][0]
        for dr, steps in ((-2, ((-1, -1), (-1, -1), (-1, 0))), (0, ((0, -1), (-1, -1), (0, -1), (-1, -1))), (2, ((0, -1), (1, -1), (0, -1)))):
            end = _trace(sh, e + dr, _edge(sh, e + dr), steps, "A", mirror=True)
            _trace(sh, end[0], end[1], (), "R", mirror=True, over=True)


def _epico(sh: _Sheet, element: str, at: dict, s: float, seed: int) -> None:
    """A coroa do elemento, a peça do épico (19/11/2026): em volta do enfeite, na cabeça, no tom do enfeite com as pontas
    na cor da raridade. Fica no alto da cabeça, que já é do enfeite: a forma do corpo continua a dele. (A pele do
    elemento, um padrão por cima do corpo, virou chuvisco a 24 pixels; as peças nos ombros faziam de todos um monte.)"""
    top, half, hx = at["head"]
    m = round(hx)
    w = max(2, half)
    tips = []
    if element == "brasa":  # as três chamas da coroa, de alturas diferentes
        for dc, hgt in ((-w - 1, 3), (-w + 1, 2)):
            tips.append(_trace(sh, top, m + dc, ((-1, 0),) * hgt + ((-1, 1),), "A", mirror=True, cx=hx))
    elif element == "mare":  # o leque de barbatanas de cada lado da cabeça
        for k in range(3):
            tips.append(_trace(sh, top + 1 + k, m - w - 1 - k, ((-1, -1),) * (2 - (k == 2)), "A", mirror=True, cx=hx))
    elif element == "folha":  # a galhada de folhas
        end = _trace(sh, top, m - w, ((-1, 0), (-1, -1), (-1, -1)), "H", mirror=True, cx=hx)
        tips.append(_trace(sh, end[0] + 1, end[1] - 1, ((0, -1),), "A", mirror=True, cx=hx))
        tips.append(_trace(sh, end[0] - 1, end[1], (), "A", mirror=True, cx=hx))
    elif element == "raio":  # os chifres de raio, em ziguezague
        tips.append(_trace(sh, top, m - w, ((-1, -1), (-1, 0), (-1, -1), (-1, 0)), "A", mirror=True, cx=hx))
    elif element == "sombra":  # os chifres de lua, curvando para dentro
        tips.append(_trace(sh, top + 1, m - w - 1, ((-1, -1), (-1, 0), (-1, 0), (-1, 1), (0, 1)), "A", mirror=True, cx=hx))
    else:  # a coroa de cristais, de três alturas
        for dc, hgt in ((-w, 2), (-w - 1, 3), (-w + 2, 1)):
            tips.append(_trace(sh, top - 1, m + dc, ((-1, 0),) * hgt, "A", mirror=True, cx=hx))
    for r, c in tips:  # as pontas na cor da raridade
        _trace(sh, r, c, (), "R", mirror=True, cx=hx, over=True)


LEGEND_CROWNS = ("pontas", "chifres", "galhada", "espiras", "estrela")
LEGEND_TAILS = ("cometa", "dupla", "leque")


def legend(seed: int) -> dict:
    """O conjunto do lendário, sorteado pela semente: a coroa e a cauda. Com a joia (sete), o elemento e a forma de cada
    corpo, dois lendários quase nunca saem iguais."""
    rng = random.Random(seed ^ 0x1E6E7D)
    return {"crown": rng.choice(LEGEND_CROWNS), "tail": rng.choice(LEGEND_TAILS)}


def _inner(r: int, c: int) -> bool:
    """Dentro do quadro, fora da beira (as duas linhas e colunas do contorno e da beira vazia)."""
    return 2 <= r < SIZE - 1 and 2 <= c < SIZE - 2


def _back(sh: _Sheet, r: int, c: int, ramp: str, front: bool = False) -> None:
    """Uma peça do lendário: atrás do corpo (só no vazio) ou, com `front`, por cima."""
    if _inner(r, c) and (front or not sh.filled(r, c)):
        sh.set(r, c, "S", ramp)


def _span(sh: _Sheet, r: int) -> tuple[int, int] | None:
    """A primeira e a última coluna do corpo (o tronco e a cabeça) na linha `r`."""
    cols = [c for c in range(SIZE) if 0 <= r < SIZE and sh.part[r][c] in ("B", "C")]
    return (min(cols), max(cols)) if cols else None


def _box(sh: _Sheet) -> tuple[int, int, int, int]:
    """O retângulo do corpo: a linha de cima, a de baixo, a coluna da esquerda e a da direita."""
    rows = [r for r in range(SIZE) if _span(sh, r)]
    cols = [c for c in range(SIZE) if any(sh.part[r][c] in ("B", "C") for r in range(SIZE))]
    return min(rows), max(rows), min(cols), max(cols)


def _card(sh: _Sheet, top: int, left: int, h: int, w: int, far: bool = False) -> None:
    """A carta (19/11/2026), a marca do lendário: a borda de ouro claro com os cantos redondos, a janela da arte na cor
    da joia (com o brilho no canto) e a caixa do texto em ouro. Em pé e inteira: deitada ou cortada, ela vira escudo.
    `far` é a de trás, um tom mais escura (as asas do inseto)."""
    for i in range(h):
        for j in range(w):
            r, c = top + i, left + j
            if (i in (0, h - 1) and j in (0, w - 1)) or not _inner(r, c):
                continue
            edge = i in (0, h - 1) or j in (0, w - 1)
            if far:
                sh.mark(r, c, GLOW if edge else ACC_D if i <= h * .58 else GLOW_D, over=True)
            else:
                sh.mark(r, c, GLOW_L if edge else ACC_L if (i, j) == (1, 1) else ACC if i <= h * .58 else GLOW, over=True)


def _card_size(k: float) -> tuple[int, int]:
    """A altura e a largura da carta pela fase (k: 0,62 o filhote, 1 o veterano)."""
    return (8, 5) if k >= .85 else (7, 5) if k >= .7 else (6, 4)


def _legend_card(sh: _Sheet, at: dict, frame: int, k: float) -> None:
    """A carta que flutua atrás da cabeça, no vão mais perto dela (nunca na frente do rosto), subindo e descendo."""
    h, w = _card_size(k)
    top, half, hx = at["head"]
    tr, tc = top + 1, round(hx) - half - w - 3

    def free(r: int, c: int, pad: int) -> bool:  # a carta dentro do quadro, e ela e a folga em volta, no vazio
        for rr in range(r - pad, r + h + pad):
            for cc in range(c - pad, c + w + pad):
                if (r <= rr < r + h and c <= cc < c + w and not _inner(rr, cc)) or sh.filled(rr, cc):
                    return False
        return True
    for pad in (3, 2, 1):  # solta: com o vão de um pixel entre o contorno dela e o do corpo, quando cabe
        spots = [(abs(r - tr) + abs(c - tc) * 1.3, r, c) for r in range(3, FLOOR - h) for c in range(3, round(hx) - w)
                 if free(r, c, pad)]
        if spots:
            break
    _, r, c = min(spots) if spots else (0, max(3, tr - h // 2), max(3, tc))
    _card(sh, r - frame % 2, c, h, w)


def _legend_form(sh: _Sheet, body: str, at: dict, s: float, frame: int) -> None:
    """A forma própria de cada corpo no lendário (19/11/2026): a peça grande que muda o contorno dele, no corpo dele."""
    top, half, hx = at["head"]
    k = s / ZOOM  # a fase: de 0,62 (o filhote) a 1 (o veterano)
    t, b, l, rgt = _box(sh)
    up = frame % 2
    if body == "bolota":  # o anel de planeta: a metade de trás atrás do corpo, a da frente por cima
        cy, rx, ry, cx = (t + b) / 2 + 1, (rgt - l) / 2 + 3.5, 2.2, (l + rgt + 1) / 2
        for n in range(160):
            a = 2 * math.pi * n / 160
            _back(sh, round(cy + ry * math.sin(a) - .5 + .25 * math.cos(a)), round(cx + rx * math.cos(a) - .5), "R",
                  front=math.sin(a) > 0)
    elif body == "bipede":  # o manto: dos ombros ao chão, atrás, abrindo; a barra em ouro
        n = at["neck"]
        for r in range(n, FLOOR + 1):
            sp = _span(sh, r) or _span(sh, r - 1)
            if not sp:
                continue
            flare = 2 + round((3 + 3 * k) * ((r - n) / max(1, FLOOR - n)) ** .7)
            for c in range(sp[0] - flare, sp[0] + 1):
                if _inner(r, c) and not sh.filled(r, c):
                    sh.mark(r, c, GLOW if c == sp[0] - flare else ACC if (c + r) % 3 else ACC_D, over=True)
            if r > n + 2 and _inner(r, sp[1] + 1) and not sh.filled(r, sp[1] + 1):
                sh.mark(r, sp[1] + 1, ACC_D, over=True)  # a beira do manto do outro lado
    elif body == "quadrupede":  # a crina: da nuca ao meio das costas, alta perto da cabeça
        c_head, c_end = round(hx) - half, round(l + (rgt - l) * .35)
        for c in range(c_end, c_head + 2):
            top_c = _top_of(sh, c)
            if top_c is None:
                continue
            u = (c - c_end) / max(1, c_head + 1 - c_end)
            hgt = round(1 + (3 + 2 * k) * u ** 1.2)
            for i in range(1, hgt + 1):
                _back(sh, top_c - i, c, "R" if i == hgt and u > .3 else "A")
            if u > .5 and c % 2 == 0:
                _back(sh, top_c - hgt - 1, c - 1, "R")
    elif body == "ave":  # as asas abertas, para cima e para trás (batendo, sobem): penas de dois pixels, a borda clara
        r0, c0 = at["side"][0] - 1, CX - 1
        for dc, front, base in ((-2, False, -10), (1, True, -2)):
            for f in range(4 if k >= .85 else 3):
                ang = math.radians(base - 28 - f * 20 - 10 * up)
                ln = (4 + 3.5 * k) * (1.0 - .12 * abs(f - 1))
                for i in range(round(ln) + 1):
                    rr, cc = r0 - math.cos(ang) * i, c0 + dc + math.sin(ang) * i
                    for th, col in ((0, GLOW_L if i > 1 else GLOW), (1, GLOW if i < ln - 1 else None)):
                        R, C = round(rr + th * .9), round(cc + th * .45)
                        if col and _inner(R, C) and (front or not sh.filled(R, C)):
                            sh.mark(R, C, col if front else (GLOW if col == GLOW_L else GLOW_D), over=True)
    elif body == "serpente":  # o leque do pescoço, atrás da cabeça, com as varetas em ouro
        cy, cx, rad = top + 3.5, round(hx) - half, 4 + 2.5 * k
        for r in range(int(cy - rad) - 1, int(cy + rad) + 2):
            for c in range(int(cx - rad) - 1, int(cx) + 1):
                d = math.hypot(r + .5 - cy, c + .5 - cx)
                if d <= rad and c + .5 <= cx:
                    ang = math.degrees(math.atan2(r + .5 - cy, cx - c - .5))
                    _back(sh, r, c, "R" if abs((ang + 90) % 30 - 15) < 4 or d > rad - 1 else "A")
    elif body == "fantasma":  # o espírito do baralho: mais duas cartas, que giram em volta dele, embaixo (a da frente e
        # a de trás trocam de altura a cada quadro); a carta grande, em cima, já tem o lugar dela
        mid = round(t + (b - t) * .62)
        for n, (c, dr) in enumerate(((rgt + 2, 0), (l - 5, -2))):
            _card(sh, mid + dr + (up if n == 0 else -up), c, 6, 4)
    elif body == "inseto":  # as asas são duas cartas, em pé nas costas: a de lá mais escura, a de cá na frente (batendo,
        # sobem um pixel). O inseto lendário não precisa da carta solta: ele voa com elas
        h, w = _card_size(k)
        c0 = round(l + (rgt - l) * .3)
        _card(sh, t - h + 2 - up, c0 - 2, h, w, far=True)
        _card(sh, t - h + 3 - up, c0 + 1, h, w)
    elif body == "golem":  # as torres de cristal nos ombros, pontudas
        for c0, hts in ((l + 1, (4, 6)), (rgt - 2, (5, 3))):
            for j, hgt in enumerate(hts):
                hgt = round(hgt * (.7 + .4 * k))
                for i in range(hgt):
                    _back(sh, t - 1 - i, c0 + j * 2, "A")
                    _back(sh, t - 1 - i, c0 + j * 2 + 1, "A" if i < hgt - 1 else "R")
                _back(sh, t - 1 - hgt, c0 + j * 2, "R")
    elif body == "anfibio":  # a crista ondulada das costas, como a do tritão, da nuca à cauda
        c_head = round(hx) - 1
        for c in range(l + 2, c_head + 1):
            top_c = _top_of(sh, c)
            if top_c is None:
                continue
            u = (c - l - 2) / max(1, c_head - l - 2)
            hgt = max(1, round((1.5 + 1.5 * k) * (.6 + .4 * math.sin(u * math.pi * 2.5 + .8)) * (.5 + .7 * u)))
            for i in range(1, hgt + 1):
                _back(sh, top_c - i, c, "R" if i == hgt else "A")


def _lendario(sh: _Sheet, seed: int, body: str, at: dict, s: float, rare: str, forms: tuple, frame: int) -> None:
    """O lendário (19/11/2026: "faz o lendário"), no quadro de 32×32 e com o corpo maior: a forma própria de cada corpo
    (`_legend_form`), a coroa e a cauda sorteadas pela semente (`legend`), as asas em ouro e a carta que flutua atrás da
    cabeça, a marca do cardline. Sem as marcas na pele: perto do resto, elas viravam confete."""
    pick = legend(seed)
    top, half, hx = at["head"]
    big = s / ZOOM >= .85
    m = round(hx)
    crown = pick["crown"]
    if crown == "pontas":  # a coroa de cinco pontas, em cima da cabeça
        for dc, hgt in ((-3, 1), (-1, 2), (1, 2), (3, 1)):
            _trace(sh, top - 1, m + dc - (dc > 0), ((-1, 0),) * hgt)
        _trace(sh, top - 1, m - 1, ((-1, 0),) * (2 + big))
        _trace(sh, top - 1, m, ((-1, 0),) * (2 + big))
    elif crown == "chifres":  # os chifres longos, curvando para fora
        c0 = m - max(2, half) - 1
        _trace(sh, top + 1, c0, ((-1, -1), (-1, -1), (-1, 0), (-1, 1)) + (((-1, 0),) if big else ()), mirror=True, cx=hx)
    elif crown == "galhada":  # a galhada com três pontas de cada lado
        c0 = m - max(2, half)
        end = _trace(sh, top, c0, ((-1, 0), (-1, -1), (-1, 0), (-1, -1)), mirror=True, cx=hx)
        _trace(sh, end[0] + 2, end[1] - 1, ((0, -1), (-1, -1)), mirror=True, cx=hx)
        _trace(sh, end[0] + 1, end[1] + 2, ((-1, 0),), mirror=True, cx=hx)
    elif crown == "espiras":  # as duas espiras altas, como orelhas de cristal
        c0 = m - max(2, half) + 1
        _trace(sh, top - 1, c0, ((-1, 0),) * (3 + big) + ((-1, 1),), mirror=True, cx=hx)
        _trace(sh, top - 1, c0 - 1, ((-1, 0),) * 2, mirror=True, cx=hx)
    else:  # a estrela na testa e as duas pontas
        e = at["eye"][0] - at.get("eye_h", 2) - 1
        for dr, dc in ((0, -1), (0, 0), (-1, -1), (-1, 0), (1, -1), (1, 0)):
            if sh.filled(e + dr, m + dc):
                sh.tint(e + dr, m + dc, "R")
        _trace(sh, top - 1, m - 2, ((-1, -1),), mirror=True, cx=hx)
    winged = rare in ("asas_chama", "asas_raio", "asas_petala") or "velocidade" in forms or body == "ave"
    if winged:  # quem já tem asas ganha as asas em ouro (as penas na cor da raridade) e os orbes
        for rr in range(SIZE):
            for c in range(SIZE):
                if sh.ramp[rr][c] == "W":
                    sh.ramp[rr][c] = "R"
    if body == "fantasma":  # a carta grande acha o lugar dela antes das que giram: assim ela não pula de um quadro ao outro
        _legend_card(sh, at, frame, s / ZOOM)
    _legend_form(sh, body, at, s, frame)
    if at.get("tail") and rare != "cauda_peixe":
        tr, tc = at["tail"]
        tail = pick["tail"]
        d = at.get("tail_dir", 1)  # para trás (em três quartos, à esquerda)
        fl = lambda steps: tuple((dr, dc * d) for dr, dc in steps)  # noqa: E731
        if tail == "cometa":  # a cauda longa que acaba numa estrela
            end = _trace(sh, tr, tc + d, fl(((0, 1), (-1, 1), (-1, 1), (-1, 0))))
            for dr, dc in ((-1, 0), (0, -1), (0, 1), (1, 0)):
                _trace(sh, end[0] + dr, end[1] + dc, ())
        elif tail == "dupla":  # as duas caudas
            _trace(sh, tr, tc + d, fl(((0, 1), (-1, 1), (-1, 1))))
            _trace(sh, tr + 1, tc + d, fl(((0, 1), (0, 1), (1, 1))))
        else:  # o leque de penas
            for dr in (-2, -1, 0, 1):
                _trace(sh, tr, tc + d, fl(((dr // 2, 1), (dr, 1)) if dr else ((0, 1), (0, 1))))
    if body not in ("fantasma", "inseto"):
        _legend_card(sh, at, frame, s / ZOOM)


def _rarity(sh: _Sheet, tier: int, at: dict, body: str = "bolota", element: str = "brasa", seed: int = 0,
            s: float = 1.0, rare: str = "", forms: tuple = (), frame: int = 0) -> None:
    """A raridade no corpo (19/11/2026: cada estrela muda a forma, e o lendário é único). Na cor da raridade (`GLOWS`):
    o incomum ganha as marcas na pele e as pontas das orelhas e da cauda; o raro, a peça do corpo (os tufos da bolota,
    a gola do bípede, a juba do quadrúpede, as guelras do anfíbio...); o épico, a peça do raro e a do elemento (a juba
    de fogo, as barbatanas, a galhada, os chifres de raio, os fiapos, os cristais); o lendário, o conjunto sorteado pela
    semente (`legend`: a coroa, as costas, a cauda e as marcas). Os olhos acesos do épico em diante ficam com o rosto."""
    if tier >= 1:
        top = at["head"][0]
        for c in range(SIZE):
            r = next((r for r in range(top) if sh.part[r][c] == "S"), None)
            if r is not None and sh.ramp[r][c] not in ("A", "G"):
                sh.ramp[r][c] = "R"
        for r, c in at.get("tail_tip", [])[:2]:
            if sh.filled(r, c):
                sh.ramp[r][c] = "R"
    if tier in (1, 2):  # as marcas na pele: o sinal do incomum, e o raro também (o épico já tem as duas peças e os olhos)
        _marks(sh, at, random.Random(seed ^ 0x3A7C).randrange(3))
    if tier in (2, 3):
        _raro(sh, body, at, s)
    if tier == 3:
        _epico(sh, element, at, s, seed)
        sh.rim = GLOW_D  # a borda roxa do épico (o lendário tem a de ouro)
    if tier >= 4:
        _lendario(sh, seed, body, at, s, rare, forms, frame)
        sh.rim = GLOW_D  # a borda de ouro: o contorno do lado da luz fica dourado (o lendário se lê de longe)


def _weight(sh: _Sheet, fat: bool, at: dict) -> None:
    """A barriga de quem come bem (um pixel a mais de cada lado embaixo) ou o magrinho (um a menos no tronco)."""
    eye, chest = at["eye"][0], at["chest"]
    rows = range(max(eye + 2, chest), FLOOR - 1) if fat else range(max(eye + 2, chest - 1), FLOOR - 2)
    for r in rows:
        cols = [c for c in range(CX) if sh.part[r][c] in ("B", "C")]
        if len(cols) < 3:
            continue
        left = min(cols)
        if fat:
            if left > 0 and sh.part[r][left - 1] is None:
                sh.set(r, left - 1, sh.part[r][left], sh.ramp[r][left], mirror=True)
        elif len(cols) >= 3:  # o tronco estreito do bípede também afina (19/11/2026)
            for c in (left, SIZE - 1 - left):
                sh.part[r][c] = sh.ramp[r][c] = sh.ink[r][c] = None


def _droop(sh: _Sheet, side: int, at: dict) -> None:
    """Uma orelha caída: a ponta dela tomba para fora."""
    top = at["head"][0]
    cols = range(CX) if side == 0 else range(CX, SIZE)
    ear = [(r, c) for r in range(top) for c in cols if sh.part[r][c] == "S" and sh.ramp[r][c] not in ("A", "G")]
    if len(ear) < 2:
        return
    base = max(r for r, _ in ear)
    out = min(c for r, c in ear if r == base) if side == 0 else max(c for r, c in ear if r == base)
    ramp = next(sh.ramp[r][c] for r, c in ear if r == base)
    for r, c in ear:
        if r < base:
            sh.part[r][c] = sh.ramp[r][c] = sh.ink[r][c] = None
    step = -1 if side == 0 else 1
    for dr, dc in ((-1, 0), (-1, step), (0, 2 * step)):
        r, c = base + dr, out + dc
        if 0 <= c < SIZE and not sh.filled(r, c):
            sh.set(r, c, "S", ramp)


def _patch(sh: _Sheet, side: int, at: dict) -> None:
    """A mancha escura em volta de um olho só (depois do rosto: o olho e o claro em volta dele ficam por cima)."""
    eye = at["eye"][0]
    m = round(at.get("cx", CX))
    gap, w = at.get("gap", at["eye"][1]), at.get("eye_w", 2)
    col = (m - gap - w // 2 - 1) if side == 0 else (m + gap + w // 2)
    for dr in range(-3, 4):
        for dc in range(-3, 4):
            r, c = eye + dr, col + dc
            if abs(dr) + abs(dc) <= 3 and 0 <= r < SIZE and 0 <= c < SIZE and sh.part[r][c] in ("B", "C") \
                    and sh.ramp[r][c] in ("B", "Q") and not sh.ink[r][c]:
                sh.mark(r, c, DEEP if sh.ramp[r][c] == "Q" else SHADE)


def _odd(sh: _Sheet, side: int, at: dict) -> None:
    """Os olhos de duas cores: a pupila de um deles na cor diferente."""
    if at.get("cyclops") or "eye_w" not in at:
        return
    eye, m, gap, w = at["eye"][0], round(at.get("cx", CX)), at["gap"], at["eye_w"]
    cols = range(m - gap - w, m - gap) if side == 0 else range(m + gap, m + gap + w)
    for r in range(eye - 3, eye + 3):
        for c in cols:
            if 0 <= r < SIZE and sh.ink[r][c] == PUPIL:
                sh.ink[r][c] = ODD


def _tooth(sh: _Sheet, side: int, at: dict) -> None:
    """O dente torto: um caninho branco saindo da boca, de um lado só."""
    row = at.get("mouth")
    if row is None or at.get("wide_mouth"):
        return
    m = round(at.get("cx", CX))
    sh.mark(row + 1, m - 2 if side == 0 else m + 1, WHITE)


def _elder(sh: _Sheet, at: dict, pose: str) -> None:
    """O veterano: as sobrancelhas e umas mechas brancas."""
    top, half, hx = at["head"]
    cx = round(hx)
    for c in (cx - 2, cx + 1, cx - 3):
        if sh.part[top][c] in ("B", "C"):
            sh.mark(top, c, GREY)
    if at.get("cyclops") or "eye_w" not in at or pose in ("angry", "attack", "sad"):
        return
    eye, m, gap, w, h = at["eye"][0], round(at.get("cx", CX)), at["gap"], at["eye_w"], at["eye_h"]
    brow = eye - (h - 2) - 1
    for c in list(range(m - gap - w, m - gap)) + list(range(m + gap, m + gap + w)):
        sh.mark(brow, c, GREY)


def _scars(sh: _Sheet, n: int, side: int, at: dict) -> None:
    """As cicatrizes das lutas perdidas (até três): no ombro, no flanco do outro lado e no rosto."""
    chest, eye = at["chest"], at["eye"][0]
    spots = [(chest - 1, side), (chest + 2, 1 - side), (eye - 2, side)]
    for r0, sd in spots[:n]:
        cols = [c for c in range(SIZE) if 0 <= r0 < SIZE and sh.part[r0][c] in ("B", "C")]
        if len(cols) < 4:
            continue
        c0 = min(cols) + 1 if sd == 0 else max(cols) - 3
        for k in range(3):
            sh.mark(r0 - 1 + k, c0 + k if sd == 0 else c0 + 2 - k, SCAR)


def _medal(sh: _Sheet, at: dict) -> None:
    """A medalha do recorde da defesa, presa no peito, do lado direito."""
    r = min(FLOOR - 3, at["chest"])
    c = _chest_col(sh, r, round(at.get("cx", CX))) + 1
    sh.mark(r - 1, c, RIBBON)
    sh.mark(r - 1, c + 1, RIBBON)
    sh.mark(r, c, MEDAL_L)
    sh.mark(r, c + 1, MEDAL)
    sh.mark(r + 1, c, MEDAL)
    sh.mark(r + 1, c + 1, MEDAL_D)


EMBLEMS = {  # o emblema do talento do elemento, no peito (4×4): a chama, a onda, a folha, o raio, a lua, o cristal
    "brasa": ("..#.", ".##.", "####", ".##."), "mare": ("....", "#..#", "####", "...."), "folha": ("..##", ".###", "###.", "#..."),
    "raio": ("..##", ".##.", "####", ".##."), "sombra": (".##.", "#...", "#...", ".##."), "rocha": (".##.", "####", "####", ".##."),
}


def _talents(sh: _Sheet, marks: tuple[str, ...], at: dict, pose: str) -> None:
    """As marcas dos talentos, cada uma no seu lugar do corpo (só onde há corpo; o rosto e o equipamento ficam por cima)."""
    m = round(at.get("cx", CX))
    eye, chest = at["eye"][0], at["chest"]
    for mark in marks:
        if mark == "pulseira":  # o Golpe duplo: duas faixas nos braços (ou nos lados)
            for r, c in at.get("hands") or [at["side"]]:
                for dr in (-1, 0):
                    sh.mark(r + dr, c, TALENT, mirror=True, over=True)
                sh.mark(r + 1, c, TALENT_D, mirror=True, over=True)
        elif mark == "monoculo" and "eye_w" in at and not at.get("cyclops"):  # o Olho de águia: o aro no olho direito
            col, w, h = m + at["gap"], at["eye_w"], at["eye_h"]
            top, bottom = eye - (h - 2) - 1, eye + 2
            for r, c in ((top, col - 1), (top, col + w), (bottom, col - 1), (bottom, col + w)):
                sh.mark(r, c, TALENT, over=True)
            sh.mark(bottom + 1, col + w, TALENT_D)
            sh.mark(bottom + 2, col + w + 1, TALENT_D)
        elif mark == "alvo":  # o Golpe certeiro: o alvo na barriga
            r = min(FLOOR - 3, chest + 2)
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                sh.mark(r + dr, m - 1 + dc, TALENT_D)
            sh.mark(r, m - 1, TALENT)
        elif mark == "riscos":  # o Ímpeto: os riscos de velocidade nas bochechas
            cols = [c for c in range(CX) if sh.part[eye + 1][c] in ("B", "C")] if 0 <= eye + 1 < SIZE else []
            if cols:
                c0 = min(cols)
                for k in range(2):
                    sh.mark(eye + 1 + k, c0 + 1 + k, TALENT, mirror=True)
        elif mark == "testa":  # o Foco: a pinta na testa
            r = max(at["head"][0] + 1, eye - at.get("eye_h", 2) - 2)
            sh.mark(r, m - 1, TALENT)
            sh.mark(r, m, TALENT)
            sh.mark(r - 1, m - 1, TALENT_D)
        elif mark == "ombreiras":  # a Pele de pedra: as placas nos ombros
            r, out = at["side"]
            for dr in (-2, -1):
                for dc in (1, 2):
                    sh.mark(r + dr, out + dc, TALENT_D if dr == -1 else TALENT, mirror=True)
        elif mark == "estrela" and "eye_w" in at:  # o Brilho: a estrela na bochecha esquerda
            r, c = eye + 2, m - at["gap"] - at["eye_w"] - 1
            for dr, dc in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):
                sh.mark(r + dr, c + dc, TALENT if (dr, dc) == (0, 0) else TALENT_D)
        elif mark.startswith("emblema-"):  # o talento do elemento: o emblema no peito, à esquerda
            rows = EMBLEMS.get(mark.split("-", 1)[1])
            if rows:
                r0, c0 = min(FLOOR - 5, chest), m - 5
                for dr, row in enumerate(rows):
                    for dc, ch in enumerate(row):
                        if ch == "#":
                            sh.mark(r0 + dr, c0 + dc, TALENT)


def _wing_feathers(sh: _Sheet, at: dict, ramp: str, zig: bool = False) -> None:
    """As asas que saem dos lados, em penas que crescem para fora (as de raio, em zigue-zague)."""
    r, out = at["side"]
    for k in range(5):
        c = out - k
        hgt = 2 + k + (k % 2) * 2
        for j in range(hgt):
            rr, cc = r - 1 - j, c - (1 if zig and (j // 2) % 2 else 0)
            if 0 <= rr < SIZE and 0 <= cc < CX and not sh.filled(rr, cc):
                sh.set(rr, cc, "S", ramp, mirror=True)
        tip = (r - hgt, c - (1 if zig and ((hgt - 1) // 2) % 2 else 0))
        if 0 <= tip[0] < SIZE and 0 <= tip[1] < CX:
            sh.mark(tip[0], tip[1], SPARK if zig else ACC_L, mirror=True, over=True)


def _rare(sh: _Sheet, look: str, at: dict, frame: int) -> None:
    """O desenho da forma rara, antes do rosto (o rosto e o equipamento ficam por cima)."""
    top, half, hx = at["head"]
    cx, chest = round(hx), at["chest"]
    r, out = at["side"]
    body_rows = [rr for rr in range(chest - 1, FLOOR - 1) if any(sh.part[rr][c] in ("B", "C") for c in range(SIZE))]
    if look in ("asas_chama", "asas_raio"):
        _wing_feathers(sh, at, "A", zig=look == "asas_raio")
    elif look == "asas_petala":
        for cy, cxl, ry, rx in ((r - 3.5, out - 1.0, 2.4, 1.8), (r - .5, out - .5, 1.5, 1.3)):
            sh.oval(cy, cxl, ry, rx, "S", "P", only_empty=True)
            sh.oval(cy, SIZE - cxl, ry, rx, "S", "P", only_empty=True)
    elif look == "magma":  # a pele de rocha (escura, em blocos) e a lava nas rachaduras
        for rr in body_rows:
            for c in range(SIZE):
                if sh.part[rr][c] in ("B", "C") and (rr + c) % 4 == 0:
                    sh.tint(rr, c, "Q")
        for k in range(5):
            sh.mark(chest - 1 + k, cx - 4 + (k % 2), ACC_L, mirror=True)
    elif look == "barbatanas":  # a barbatana alta no alto da cabeça e as nadadeiras dos lados
        for k, w in enumerate((5, 4, 3, 2, 1)):
            for j in range(w):
                sh.set(top - 1 - k, cx - 3 + j + k // 2, "S", "A")
        for dr, dc in ((0, 0), (1, -1), (1, 0), (2, -1), (2, -2)):
            if not sh.filled(r + dr, out + dc):
                sh.set(r + dr, out + dc, "S", "W", mirror=True)
    elif look == "cauda_peixe":  # a cauda de peixe, em leque, no lugar da cauda
        tr, tc = at.get("tail") or (FLOOR - 2, CX + max(2, sh.half(FLOOR - 2)))
        d = at.get("tail_dir", 1)
        for dr, dc in ((0, 1), (0, 2), (-1, 3), (-2, 4), (-3, 4), (1, 3), (2, 4), (3, 4), (-1, 4), (1, 4)):
            if 0 <= tr + dr < SIZE and 0 <= tc + d * dc < SIZE:
                sh.set(tr + dr, tc + d * dc, "S", "A")
    elif look == "casca":  # a casca de árvore (as listras escuras) e a coroa de folhas
        for rr in body_rows:
            for c in range(SIZE):
                if sh.part[rr][c] in ("B", "C") and c % 3 == 0:
                    sh.tint(rr, c, "Q")
        for dc in (-3, 0, 3):
            for dr, dd in ((1, 0), (2, 0), (2, 1)):
                sh.set(top - dr, cx - 1 + dc + dd, "S", "A")
    elif look == "orbes":  # as duas esferas de luz, flutuando dos lados da cabeça
        rr, c = top + 1 - frame % 2, cx - max(2, half) - 4
        for dr, dc, color in ((0, 0, ACC_L), (0, 1, ACC), (1, 0, ACC), (1, 1, ACC_D)):
            sh.mark(rr + dr, c + dc, color, mirror=True, over=True)
        sh.mark(rr, c, SPARK, mirror=True, over=True)
    elif look == "manto":  # o manto de sombra, com a barra rasgada
        for rr in body_rows:
            for c in range(SIZE):
                if sh.part[rr][c] in ("B", "C"):
                    sh.tint(rr, c, "Q")
            cols = [c for c in range(SIZE) if sh.part[rr][c] in ("B", "C")]
            if cols:
                for c in (min(cols) - 1, max(cols) + 1):
                    if 0 <= c < SIZE and not sh.filled(rr, c):
                        sh.set(rr, c, "S", "Q")
        last = [c for c in range(SIZE) if sh.part[FLOOR - 2][c] is not None]
        for c in last[::2]:
            if not sh.filled(FLOOR - 1, c):
                sh.set(FLOOR - 1, c, "S", "Q")
    elif look == "placas":  # as placas de pedra, em faixas
        for rr in body_rows:
            if (rr - chest) % 3 == 2:
                continue
            for c in range(SIZE):
                if sh.part[rr][c] in ("B", "C") and abs(c + .5 - CX) > 1:
                    sh.tint(rr, c, "H")
    elif look == "punhos":  # os punhos de cristal
        for hr, hc in at.get("hands") or [at["side"]]:
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    sh.set(hr + dr, hc + dc, "S", "A", mirror=True)
            sh.mark(hr - 1, hc - 1, SPARK, mirror=True, over=True)


def _rare_face(sh: _Sheet, look: str, at: dict, pose: str) -> None:
    """O que a forma rara põe por cima do rosto: o terceiro olho e as runas do Oráculo."""
    if look != "terceiro_olho":
        return
    m, eye = round(at.get("cx", CX)), at["eye"][0]
    r = max(at["head"][0] + 1, eye - at.get("eye_h", 2) - 2)
    closed = pose in ("blink", "sleep")
    for c in (m - 1, m):
        sh.mark(r - 1, c, LINE)
        sh.mark(r, c, LINE if closed else (PUPIL if c == m - 1 else WHITE))
        sh.mark(r + 1, c, LINE)
    if "gap" in at:
        sh.mark(eye + 2, m - at["gap"] - at.get("eye_w", 2) - 1, ACC_L, mirror=True)


def _hat(sh: _Sheet, key: str, at: dict) -> None:
    """O chapéu comprado, no alto da cabeça (por cima de tudo, menos do equipamento)."""
    top, half, hx = at["head"]
    cx, half = round(hx), max(2, half)

    def px(r: int, c: int, color: str) -> None:
        if 0 <= r < SIZE and 0 <= c < SIZE:
            sh.mark(r, c, color, over=True)
    if key == "bone":  # a copa redonda e a aba para a direita
        for c in range(cx - half + 1, cx + half - 1):
            px(top - 2, c, HAT)
        for c in range(cx - half, cx + half):
            px(top - 1, c, HAT if c > cx - half else HAT_D)
        for c in range(cx - half, cx + half + 3):
            px(top, c, HAT_D)
        px(top - 3, cx - 1, HAT_L)
        px(top - 2, cx - half + 1, HAT_L)
    elif key == "cartola":  # a copa alta com a fita e a aba
        for r in range(top - 7, top):
            for c in range(cx - 3, cx + 3):
                px(r, c, HAT_L if r == top - 2 else HAT_D if c == cx + 2 else HAT)
        for c in range(cx - 5, cx + 5):
            px(top, c, HAT_D)
    elif key == "coroa_flores":  # a faixa verde e as flores
        for c in range(cx - half, cx + half):
            px(top, c, HAT_D)
        for i, c in enumerate(range(cx - half, cx + half, 2)):
            px(top - 1, c, HAT if i % 2 else HAT_L)
            px(top - 1, c + 1, HAT_D)
    elif key == "bruxa":  # o cone torto, a fita e a aba larga
        for k, w in enumerate((1, 1, 2, 3, 4, 5, 6, 7)):
            r, lean = top - 8 + k, max(0, 2 - k)
            for c in range(cx - w // 2 + lean, cx - w // 2 + w + lean):
                px(r, c, HAT_L if k == 6 else HAT)
        for c in range(cx - 6, cx + 6):
            px(top, c, HAT_D)
    elif key == "laco":  # o laço de um lado da cabeça
        c = cx + half - 2
        for dr, dc, color in ((0, 0, HAT_L), (-1, -1, HAT), (-1, -2, HAT), (0, -2, HAT_D), (1, -1, HAT), (-1, 1, HAT), (-1, 2, HAT),
                              (0, 2, HAT_D), (1, 1, HAT)):
            px(top + dr, c + dc, color)
    elif key == "gorro":  # o gorro de lã com o pompom
        for k, w in enumerate((2 * half - 4, 2 * half - 2, 2 * half, 2 * half)):
            r = top - 3 + k
            for c in range(cx - w // 2, cx - w // 2 + w):
                px(r, c, HAT_D if k == 3 else HAT_L if k == 1 and c % 2 else HAT)
        for r, c in ((top - 5, cx - 1), (top - 5, cx), (top - 4, cx - 1), (top - 4, cx)):
            px(r, c, HAT_L)
    elif key == "explorador":  # o chapéu de explorador: a copa baixa com a faixa e a aba larga
        for c in range(cx - half + 1, cx + half - 1):
            px(top - 2, c, HAT)
            px(top - 1, c, HAT_L if c == cx - 1 else HAT_D if c in (cx - half + 1, cx + half - 2) else HAT)
        for c in range(cx - half - 2, cx + half + 2):
            px(top, c, HAT_D)
    elif key == "coroa_chefao":  # a coroa de quem derrubou um chefão: as pontas de ouro e as pedras
        for c in range(cx - 3, cx + 3):
            px(top, c, HAT_D)
            px(top - 1, c, HAT)
        for c in (cx - 3, cx - 1 + (cx % 2 == 0), cx + 2):
            px(top - 2, c, HAT)
            px(top - 3, c, SPARK)
        px(top - 1, cx - 1, HAT_L)
    elif key == "festa":  # o cone listrado com o pompom
        for k, w in enumerate((1, 1, 2, 3, 4, 5)):
            r = top - 6 + k
            for c in range(cx - w // 2, cx - w // 2 + w):
                px(r, c, HAT_L if k % 2 else HAT)
        px(top - 7, cx, SPARK)


def _parse(items: tuple[str, ...]) -> dict:
    """("droop:0", "scar:2", "fat") → {"droop": 0, "scar": 2, "fat": True}."""
    out: dict = {}
    for item in items:
        key, _, value = item.partition(":")
        out[key] = (int(value) if value.isdigit() else value) if value else True
    return out


def _forms(form: str | None, form2: str | None) -> tuple[str, ...]:
    return tuple(f for f in (form, form2) if f)


@functools.lru_cache(maxsize=8192)
def _frame(seed: int, body: str, element: str, stage: str, forms: tuple[str, ...], style: str | None, pose: str, index: int,
           gear: tuple[tuple[str, int], ...], tier: int = 0, quirks: tuple[str, ...] = (), marks: tuple[str, ...] = (),
           talents: tuple[str, ...] = (), rare: str = "", hat: str = "") -> tuple[str, ...]:
    g = _genes(seed)
    q, life = _parse(quirks), _parse(marks)
    side = q.get("side", 0) if q.get("side") in (0, 1) else 0  # o lado do jeito: 0 a esquerda, 1 a direita
    s = STAGE_SCALE[stage] * ZOOM
    age = OLDER[stage]
    squash = 1 if (pose in ("idle", "sleep", "eat") and index == 1) or pose == "guard" else 0
    step = (1 if index == 0 else -1) if pose == "walk" else 0
    flap = pose in ("walk", "happy") and index == 1
    sh = _Sheet()
    if body == "ave":
        at = _ave(sh, g, s, squash, step, forms, flap)
    else:
        at = BUILDERS[body](sh, g, s, squash, step, forms)
    if age >= 1 and ("fat" in life or "thin" in life):
        _weight(sh, "fat" in life, at)
    kinds = {k: sh_ for k, sh_, tier_ in gear if tier_ >= 2}  # o que aparece no corpo: do raro em diante (19/11/2026)
    tiers = {k: tier_ for k, sh_, tier_ in gear}
    covers = kinds.get("elmo") in (0, 1) and tiers.get("elmo") == 3  # o elmo épico cobre o alto; o raro e o lendário, não
    helmet = covers or hat in ("bone", "gorro", "festa", "cartola", "bruxa", "explorador")  # o elmo e o chapéu cobrem o alto da cabeça
    ears = _ears(sh, g, at, body, s) if age >= 1 and not helmet else "nenhuma"
    if not helmet:
        _ornament(sh, element, "topete" if covers else ears, at, body, s, grand=tier >= 3)
    tail = "longa" if "destreza" in forms else (g["tail"] if age >= 2 else "nenhuma")
    if body in ("bolota", "anfibio", "fantasma", "serpente", "inseto") and "luvas" in kinds and not at.get("hands"):
        at["hands"] = []  # sem braços: as luvas trazem os braços junto
    if body in ("bolota", "anfibio") and (g["arms"] != "nenhum" and age >= 2 or "forca" in forms or "luvas" in kinds):
        r, out = at["side"]
        raised = g["arms"] == "erguido" or "forca" in forms
        sh.line(r, out, r + (-2 if raised else 1), out - 1, mirror=True)
        if "forca" in forms:
            sh.set(r - 3, out - 1, "S", mirror=True)
            sh.set(r - 3, out - 2, "S", mirror=True)
        at["hands"] = [(r + (-3 if raised else 1), out - 1)]
    _tail(sh, tail, at, s)
    if q.get("droop") and age >= 1 and not helmet:
        _droop(sh, side, at)
    _pattern(sh, "barriga" if "vida" in forms else g["pattern"], g, at)
    _forms_marks(sh, forms, style if age >= 2 else None, g, at, body, s)
    _rarity(sh, tier, at, body, element, seed, s, rare if age >= 2 else "", forms, index)
    if rare and age >= 2:
        _rare(sh, rare, at, index)
    at["glow"] = tier >= 3
    if "luvas" in kinds and body in ("fantasma", "serpente", "inseto") and not at.get("hands"):
        r, out = at["side"]  # os bracinhos de quem não tem, para segurar as luvas
        sh.line(r, out + 1, r + 1, out - 1, mirror=True)
        at["hands"] = [(r + 1, out - 1)]
    _face(sh, g, at, body, stage, pose, index)
    if q.get("patch") and not at.get("cyclops"):
        _patch(sh, side, at)
    if q.get("odd") and not at["glow"] and pose not in ("blink", "sleep", "guard", "hurt"):
        _odd(sh, 1 - side, at)  # do outro lado da mancha, para os dois aparecerem
    if q.get("tooth"):
        _tooth(sh, side, at)
    if stage == "veterano":
        _elder(sh, at, pose)
    if life.get("scar"):
        _scars(sh, min(3, int(life["scar"])), 1 - side, at)
    if life.get("medal"):
        _medal(sh, at)
    if talents and age >= 1:
        _talents(sh, talents, at, pose)
    if rare and age >= 2:
        _rare_face(sh, rare, at, pose)
    if hat and kinds.get("elmo") is None:  # o elmo, quando ele usa, fica no lugar do chapéu
        _hat(sh, hat, at)
    for item in gear:
        if item[2] >= 2:
            _gear(sh, item, at, body, s, index)
    for r in range(SIZE):  # a beira vazia: o que passou (a capa e o lenço, um pixel além do corpo mais largo) sai dali
        for c in range(SIZE):
            if (r < 2 or c < 2 or c >= SIZE - 2) and sh.part[r][c] is not None:
                sh.part[r][c] = sh.ramp[r][c] = sh.ink[r][c] = None
    return _render(sh)


def frame(seed: int, element: str, stage: str, form: str | None, pose: str, index: int = 0, style: str | None = None,
          form2: str | None = None, body: str | None = None, gear: tuple | None = None, rarity: str = "comum",
          quirks: dict | None = None, marks: dict | None = None) -> list[str]:
    """Um quadro do bichinho: 24 linhas de 24 caracteres (o lendário, 32 de 32)."""
    if body == petcuia.BODY:
        frames = sprite(seed, element, stage, poses=(pose,), body=body, gear=gear, rarity=rarity, quirks=quirks, marks=marks)["frames"][pose]
        return frames[index % len(frames)]
    if rarity == "lendario" and not GRAND:
        return _grand().frame(seed, element, stage, form, pose, index, style, form2, body, gear, rarity, quirks, marks)
    stage = stage if stage in STAGE_SCALE else "filhote"
    body = body if body in BODIES else body_of(seed, element)
    return list(_frame(seed, body, element, stage, _forms(form, form2), style, pose, index, _gear_key(gear),
                       RARITY_TIER.get(rarity, 0), _key(quirks), _key(marks)))


def _key(d: dict | None) -> tuple[str, ...]:
    """O jeito ou a história como chave do desenho: {"droop": 0, "fat": True} → ("droop:0", "fat")."""
    return tuple(sorted(k if v is True else f"{k}:{v}" for k, v in (d or {}).items() if v is not None and v is not False))


def _gear_tier(rarity) -> int:
    """As estrelas de um item (0 comum a 4 lendário); sem a raridade, o desenho do épico (o de sempre)."""
    if isinstance(rarity, int):
        return max(0, min(4, rarity))
    return RARITY_TIER.get(rarity, 3) if rarity else 3


def _gear_key(gear) -> tuple[tuple[str, int, int], ...]:
    """O equipamento como chave do desenho: (tipo, desenho, estrelas). Aceita um item de gear.py ou as tuplas prontas
    ((tipo, desenho) ou (tipo, desenho, raridade))."""
    if not gear:
        return ()
    if isinstance(gear, dict):
        if gear.get("kinds"):  # os itens vestidos (um de cada tipo), na ordem do corpo, cada um com a raridade dele
            return tuple((k, _gear_shape(sh), _gear_tier(rest[0] if rest else gear.get("rarity"))) for k, sh, *rest in gear["kinds"]
                         if k in GEAR_KINDS)
        return (((gear["kind"], _gear_shape(gear.get("shape", 0)), _gear_tier(gear.get("rarity"))),)
                if gear.get("kind") in GEAR_KINDS else ())
    return tuple((k, _gear_shape(sh), _gear_tier(rest[0] if rest else None)) for k, sh, *rest in gear if k in GEAR_KINDS)


def uses_native_sprite(body: str, element: str) -> bool:
    model = petcuia.MODELS.get(body)
    return body == petcuia.BODY or (model is not None and element == model.ELEMENT)


MODULAR_SPECIES = {
    ("bipede", "brasa"): "dante-veterano",
    ("bipede", "rocha"): "dragao-rocha",
    ("golem", "brasa"): "leiteiro",
    ("bolota", "mare"): "bibi",
    ("serpente", "sombra"): "silvao",
    ("inseto", "folha"): "jougofix",
}


def sprite(seed: int, element: str, stage: str, form: str | None = None, poses: tuple[str, ...] = POSES,
           style: str | None = None, form2: str | None = None, element2: str | None = None, body: str | None = None,
           shiny: bool = False, gear: dict | None = None, rarity: str = "comum", quirks: dict | None = None,
           marks: dict | None = None, origin: list[float] | None = None, talents: list[str] | None = None, rare: str | None = None,
           paint: tuple[float, float, float] | None = None, hat: str | None = None, hat_colors: tuple[str, str, str] | None = None,
           trail: str | None = None) -> dict:
    """Todos os quadros que a página anima, por pose, e a paleta. `gear` é o item de gear.py que ele está usando;
    `quirks`, o jeito dele (`pet.quirks`); `marks`, a história (`pet.marks`); `origin`, o tom da arte das cartas de origem.
    O lendário procedural vem em 32×32. Os bichinhos redesenhados usam quadros nativos de 48×48."""
    if body != petcuia.BODY:
        body = body if body in BODIES else body_of(seed, element)
    modular = MODULAR_SPECIES.get((body, element))
    # Os itens continuam no inventário e no combate. A ilustração da espécie conserva o corpo livre.
    if modular:
        gear = None
    if uses_native_sprite(body, element):
        result = petcuia.sprite(_canvas(petcuia.SIZE), seed, stage, poses, element2, shiny, gear, rarity, quirks, marks,
                                talents, rare, paint, hat, hat_colors, trail, body=body, element=element)
    elif rarity == "lendario" and not GRAND:
        result = _grand().sprite(seed, element, stage, form, poses, style, form2, element2, body, shiny, gear, rarity, quirks,
                                 marks, origin, talents, rare, paint, hat, hat_colors, trail)
    else:
        result = _indexed_sprite(seed, element, stage, form, poses, style, form2, element2, body, shiny, gear, rarity,
                                 quirks, marks, origin, talents, rare, paint, hat, hat_colors, trail)
    if modular:
        age = {"filhote": "/child", "jovem": "/young", "adulto": "", "veterano": ""}.get(stage, "/child")
        if modular == "jougofix" and stage == "veterano":
            age = "/veteran"
        result["modular"] = {
            "model": modular + age, "veteran": stage == "veterano", "card": rarity == "lendario",
            "element2": element2 if element2 in TONES and element2 not in (element, "neutro") else None,
            "skin": result["palette"][1:6] if paint or shiny else [], "gear": {},
            "hat": hat, "rare": rare,
        }
    return result


def _indexed_sprite(seed, element, stage, form, poses, style, form2, element2, body, shiny, gear, rarity,
                    quirks, marks, origin, talents, rare, paint, hat, hat_colors, trail):
    stage = stage if stage in STAGE_SCALE else "filhote"
    key = _gear_key(gear)
    colors = tuple(gear["colors"]) if isinstance(gear, dict) and gear.get("colors") else None
    aura = colors[3] if colors and isinstance(gear, dict) and gear.get("rarity") in ("epico", "lendario") else None
    tier, qk, mk = RARITY_TIER.get(rarity, 0), _key(quirks), _key(marks)
    medal = (marks or {}).get("medal")
    return {"palette": palette(seed, element, element2, shiny, colors, rarity, tuple(origin or ()), medal, tuple(paint) if paint else None,
                              tuple(hat_colors) if hat_colors else None), "body": body,
            "shiny": bool(shiny), "aura": aura, "rarity": rarity, "trail": trail,
            "frames": {p: [list(_frame(seed, body, element, stage, _forms(form, form2), style, p, i, key, tier, qk, mk, tuple(sorted(set(talents or ()))), rare or "", hat or ""))
                           for i in range(2 if p in TWO else 1)] for p in poses}}


def _grand():
    """Este módulo no quadro do lendário (32×32): o mesmo desenho, carregado de novo com o quadro maior (`_SIZE`), o
    meio, o chão e o ZOOM dele. Cada um guarda as suas medidas, então os dois desenham juntos sem se atrapalhar."""
    return _canvas(GRAND_SIZE)


@functools.cache
def _canvas(size: int):
    import importlib.util
    spec = importlib.util.spec_from_file_location(f"{__name__}_{size}", __file__)
    mod = importlib.util.module_from_spec(spec)
    mod._SIZE = size
    spec.loader.exec_module(mod)
    return mod


def egg(seed: int) -> list[list[str]]:
    """O ovo, antes de nascer: dois quadros (ele balança). A casca é da cor da barriga, e as pintas, do enfeite."""
    rng = random.Random(seed)
    spots = [(rng.uniform(.15, .85), rng.uniform(.2, .8)) for _ in range(5)]
    frames = []
    for lean in (0, 1):
        sh = _Sheet()
        sh.oval(14.5, CX, 7.6, 6.2, "B", "P")
        for fy, fx in spots:
            r, c = round(8 + fy * 12), round(7 + fx * 10)
            sh.tint(r, c, "A")
            sh.tint(r, c + 1, "A")
            sh.tint(r + 1, c, "A")
        if lean:
            for r in range(SIZE // 2):
                sh.part[r] = sh.part[r][1:] + [None]
                sh.ramp[r] = sh.ramp[r][1:] + [None]
                sh.ink[r] = sh.ink[r][1:] + [None]
        frames.append(list(_render(sh)))
    return frames
