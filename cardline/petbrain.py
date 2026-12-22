"""A rede neural do bichinho: neurônios que disparam (integra e dispara com vazamento, LIF), em numpy.

O que o bichinho sente vira taxa de disparo de neurônios sensoriais; eles excitam populações de humor (alerta, foco,
curioso...), e estas disputam os neurônios motores: a expressão (o que ele faz na tela) e as decisões (obedecer no
treino, a jogada na luta). Nada aqui é sorteio com rótulo: a decisão sai de quem disparou mais.

- **Sentidos** (`SENSES`): cada um é um nível de 0 a 1, e os neurônios dele disparam ao acaso nessa proporção.
- **Hábito** (`habituate`): o mesmo estímulo repetido perde força e se recupera com o tempo (dez carinhos seguidos não
  valem dez).
- **Temperamento** (`temperament`): multiplicadores de cada sentido, tirados da semente do bichinho. Dois bichinhos com
  a mesma vida reagem diferente. O elemento também mexe nos sentidos (`tune`): o de brasa sente menos a bronca.
- **Aprendizado de três fatores** (`trace` e `learn`): o que disparou junto antes de uma decisão fica marcado (o
  rastro); o elogio ou a bronca que vem depois reforça ou enfraquece essas ligações. Só as ligações que chegam nos
  neurônios de decisão aprendem assim, por população, então o que o bichinho aprendeu cabe em poucos números.
- **Costume** (`mold`): cada tipo de cuidado (o cafuné, as cócegas, o castigo) muda aos poucos uma ligação entre um
  sentido e um humor. O bichinho que vive de castigo passa a ficar triste com a bronca; o das cócegas, brincalhão com
  o carinho. Quanto muda depende do jeito e do elemento dele (quem decide é o `pet.py`).
- **Expectativa** (`expect`, Rescorla–Wagner): o quanto ele espera um petisco quando uma pipeline roda.

As ideias (sentidos como neurônios de Poisson com hábito, populações de humor, inibição lateral entre os motores,
temperamento e recompensa) vêm da documentação do projeto pestinha (github.com/mille-okws/pestinha). O código é
próprio: o pestinha é GPL-3.0 e nada dele foi copiado.

A simulação é determinística: a mesma semente, o mesmo estado e o mesmo `salt` dão os mesmos disparos (os testes
dependem disso).
"""

from __future__ import annotations

import functools
import math
from dataclasses import dataclass

import numpy as np

SENSES = ("fome", "sono", "tedio", "carinho", "bronca", "comida", "novidade", "raridade", "falha", "trabalho",
          "comando", "visita", "rival", "vantagem", "vinculo", "dor")
MOODS = ("alerta", "foco", "curioso", "brincalhao", "calmo", "cansado", "frustrado", "triste")
EXPRESS = ("festeja", "observa", "passeia", "pede", "cochila", "emburra", "murcha")  # o que ele faz na tela
DECIDE = ("obedece", "teima")  # o treino
FIGHT = ("ataca", "defende", "especial", "hesita")  # a luta
GROUPS = (EXPRESS, DECIDE, FIGHT)  # dentro de cada grupo de motores, um inibe os outros
POPS = SENSES + MOODS + EXPRESS + DECIDE + FIGHT
SIZE = {**dict.fromkeys(SENSES, 8), **dict.fromkeys(MOODS, 12), **dict.fromkeys(EXPRESS + DECIDE + FIGHT, 10)}
START = {p: sum(SIZE[q] for q in POPS[:i]) for i, p in enumerate(POPS)}
N = sum(SIZE.values())

LABELS = {  # como a página chama cada população
    "fome": "Fome", "sono": "Sono", "tedio": "Tédio", "carinho": "Carinho", "bronca": "Bronca", "comida": "Comida",
    "novidade": "Novidade", "raridade": "Carta rara", "falha": "Algo deu errado", "trabalho": "Pipeline rodando",
    "comando": "Comando", "visita": "Companhia", "rival": "Rival", "vantagem": "Vantagem", "vinculo": "Vínculo", "dor": "Dor",
    "alerta": "Alerta", "foco": "Foco", "curioso": "Curioso", "brincalhao": "Brincalhão", "calmo": "Calmo",
    "cansado": "Cansado", "frustrado": "Frustrado", "triste": "Triste",
    "festeja": "Festejar", "observa": "Observar", "passeia": "Passear", "pede": "Pedir comida", "cochila": "Cochilar",
    "emburra": "Emburrar", "murcha": "Murchar", "obedece": "Obedecer", "teima": "Teimar",
    "ataca": "Atacar", "defende": "Defender", "especial": "Golpe especial", "hesita": "Hesitar",
}

# as ligações entre as populações: (de, para) → peso. Positivo excita, negativo inibe (uma via inibitória).
WIRING: dict[tuple[str, str], float] = {
    # os sentidos mexem no humor
    ("fome", "alerta"): .5, ("fome", "frustrado"): .5, ("fome", "triste"): .2,
    ("sono", "cansado"): 1.2, ("sono", "alerta"): -.5, ("sono", "brincalhao"): -.5,
    ("tedio", "brincalhao"): .4, ("tedio", "curioso"): .5, ("tedio", "triste"): .5,
    ("carinho", "calmo"): .9, ("carinho", "brincalhao"): .8, ("carinho", "triste"): -.8, ("carinho", "frustrado"): -.6,
    ("bronca", "alerta"): .8, ("bronca", "triste"): .7, ("bronca", "frustrado"): .3, ("bronca", "brincalhao"): -.6,
    ("comida", "alerta"): .4, ("comida", "brincalhao"): .7, ("comida", "calmo"): .4, ("comida", "frustrado"): -.5,
    ("novidade", "curioso"): 1.1, ("novidade", "alerta"): .4, ("novidade", "brincalhao"): .4,
    ("raridade", "brincalhao"): 1.3, ("raridade", "curioso"): .5, ("raridade", "alerta"): .5,
    ("falha", "frustrado"): 1.2, ("falha", "triste"): .4,
    ("trabalho", "foco"): .6, ("trabalho", "curioso"): .9,
    ("comando", "foco"): .7, ("comando", "alerta"): .3,
    ("visita", "curioso"): .6, ("visita", "brincalhao"): .8, ("visita", "alerta"): .3,
    ("rival", "alerta"): .9, ("rival", "foco"): .5, ("rival", "frustrado"): .3,
    ("vantagem", "brincalhao"): .4, ("vantagem", "foco"): .6,
    ("vinculo", "calmo"): .5, ("vinculo", "foco"): .5,
    # um humor segura o outro
    ("cansado", "alerta"): -.6, ("cansado", "curioso"): -.6, ("cansado", "brincalhao"): -.7, ("cansado", "foco"): -.6,
    ("calmo", "frustrado"): -.6, ("frustrado", "calmo"): -.5, ("frustrado", "foco"): -.4, ("triste", "brincalhao"): -.6,
    # o humor escolhe a expressão
    ("brincalhao", "festeja"): 1.3, ("alerta", "festeja"): .2,
    ("curioso", "observa"): 1.0, ("foco", "observa"): .6,
    ("curioso", "passeia"): .4, ("brincalhao", "passeia"): .3, ("tedio", "passeia"): .6,
    ("fome", "pede"): 1.3, ("alerta", "pede"): .2,
    ("cansado", "cochila"): 1.4, ("calmo", "cochila"): .2,
    ("frustrado", "emburra"): 1.3,
    ("triste", "murcha"): 1.3,
    # obedecer ou teimar (estas ligações aprendem)
    ("foco", "obedece"): .7, ("calmo", "obedece"): .4, ("alerta", "obedece"): .2, ("vinculo", "obedece"): .9,
    ("frustrado", "teima"): .9, ("cansado", "teima"): .9, ("brincalhao", "teima"): .5, ("fome", "teima"): .6,
    ("triste", "teima"): .4, ("curioso", "teima"): .3, ("comando", "teima"): .5,
    # a jogada na luta (também aprendem)
    ("alerta", "ataca"): 1.0, ("frustrado", "ataca"): .6, ("vantagem", "ataca"): .5,
    ("foco", "defende"): .5, ("calmo", "defende"): .5, ("rival", "defende"): .5,
    ("foco", "especial"): .6, ("brincalhao", "especial"): .5, ("curioso", "especial"): .4,
    ("cansado", "hesita"): .9, ("triste", "hesita"): .7, ("rival", "hesita"): .3, ("vinculo", "hesita"): -.6,
    # a dor (a saúde baixa) derruba o humor
    ("dor", "triste"): .8, ("dor", "cansado"): .6, ("dor", "brincalhao"): -.6,
    # ligações que nascem sem peso e só existem pelo costume (`mold`): o que cada tipo de cuidado ensina
    ("bronca", "foco"): 0.0, ("carinho", "foco"): 0.0, ("vinculo", "brincalhao"): 0.0, ("rival", "brincalhao"): 0.0,
    ("comida", "curioso"): 0.0, ("tedio", "foco"): 0.0,
}
PLASTIC = tuple(k for k in WIRING if k[1] in DECIDE + FIGHT)  # as ligações que o elogio e a bronca mudam
MOLDABLE = frozenset(f"{a}>{b}" for a, b in WIRING if a in SENSES and b in MOODS)  # as que o costume muda
LATERAL = -1.1  # a inibição de um motor sobre os outros do grupo dele
LEARN_MAX = 1.2  # o quanto uma ligação pode mudar, para cima ou para baixo

# o temperamento: cada traço multiplica os sentidos dele
TRAITS = {
    "guloso": ("fome", "comida"),
    "curioso": ("novidade", "trabalho", "tedio"),
    "carinhoso": ("carinho", "visita", "vinculo"),
    "sensivel": ("bronca", "falha"),
    "valente": ("rival", "vantagem"),
    "dorminhoco": ("sono",),
}
TRAIT_LABELS = {"guloso": "Guloso", "curioso": "Curioso", "carinhoso": "Carinhoso", "sensivel": "Sensível",
                "valente": "Valente", "dorminhoco": "Dorminhoco"}

RATE_MAX = 90.0  # Hz de um sentido no nível 1
TAU_M, TAU_S, REFRACTORY = 20.0, 5.0, 4  # ms: a membrana, a corrente da sinapse e a pausa depois do disparo
GAIN = 6.0  # uma população a 40 Hz, com peso 1, leva o alvo um pouco acima do limiar
DENSITY = .6  # a chance de dois neurônios de populações ligadas terem sinapse
WARMUP = 40  # ms do começo que não entram na taxa (a rede ainda está assentando)
BINS = 24  # colunas do monitor


def temperament(seed: int) -> dict[str, float]:
    """Os traços do bichinho, de 0,6 (pouco) a 1,5 (muito), sempre os mesmos para a mesma semente."""
    rng = np.random.default_rng([seed, 7])
    return {t: round(float(v), 2) for t, v in zip(TRAITS, rng.uniform(.6, 1.5, len(TRAITS)))}


def _sense_gain(temper: dict[str, float], tune: dict[str, float] | None = None) -> dict[str, float]:
    gain = dict.fromkeys(SENSES, 1.0)
    for trait, senses in TRAITS.items():
        for s in senses:
            gain[s] = float(temper.get(trait, 1.0))
    for s, k in (tune or {}).items():  # o elemento: o que ele sente menos (ou mais)
        gain[s] *= k
    return gain


@functools.lru_cache(maxsize=256)
def _weights(seed: int, learned: tuple[tuple[str, float], ...]) -> np.ndarray:
    """A matriz das sinapses (para ← de) deste bichinho: as ligações do `WIRING`, sorteadas pela semente, mais o que
    ele aprendeu. Guardada em cache porque a mesma rede roda muitas vezes (uma luta são dezenas de jogadas)."""
    rng = np.random.default_rng([seed, 11])
    delta = dict(learned)
    w = np.zeros((N, N), dtype=np.float32)
    for (pre, post), weight in WIRING.items():
        weight += delta.get(f"{pre}>{post}", 0.0)
        a, b = START[pre], START[post]
        block = (rng.random((SIZE[post], SIZE[pre])) < DENSITY) * rng.uniform(.6, 1.4, (SIZE[post], SIZE[pre]))
        w[b:b + SIZE[post], a:a + SIZE[pre]] = block * (weight * GAIN / (SIZE[pre] * DENSITY))
    for group in GROUPS:
        for pre in group:
            for post in group:
                if pre != post:
                    a, b = START[pre], START[post]
                    w[b:b + SIZE[post], a:a + SIZE[pre]] = LATERAL * GAIN / SIZE[pre]
    return w


LATE: tuple[str, ...] = ()  # as populações que entraram depois (a ocasião da v2, `petskills._sense`): sorteiam o ruído à parte


@functools.lru_cache(maxsize=8)
def _layout(n: int) -> tuple[np.ndarray, np.ndarray]:
    """Os neurônios de antes (na ordem deles) e os das populações de `LATE`, para o tamanho `n` da rede de agora."""
    late = np.zeros(n, dtype=bool)
    for p in LATE:
        late[START[p]:START[p] + SIZE[p]] = True
    return np.flatnonzero(~late), np.flatnonzero(late)


@dataclass(frozen=True)
class Activity:
    """O que a rede fez numa rodada: a taxa de cada população (Hz) e os disparos dela ao longo do tempo (o monitor)."""

    rates: dict[str, float]
    raster: dict[str, list[int]]

    def winner(self, group: tuple[str, ...], floor: float = 2.0) -> str | None:
        """O motor do grupo que mais disparou; None quando nenhum passou do mínimo (ele ficou parado)."""
        best = max(group, key=lambda p: self.rates[p])
        return best if self.rates[best] >= floor else None

    def level(self, pop: str, top: float = 60.0) -> float:
        """A taxa numa escala de 0 a 1."""
        return min(1.0, self.rates[pop] / top)


def run(seed: int, temper: dict[str, float], learned: dict[str, float] | None, senses: dict[str, float],
        ms: int = 260, salt: int = 0, tune: dict[str, float] | None = None) -> Activity:
    """Roda a rede por `ms` milissegundos com os sentidos dados (0 a 1 cada; os que faltam valem 0). `tune` são os
    multiplicadores do elemento, por sentido."""
    w = _weights(seed, tuple(sorted((learned or {}).items())))
    rng = np.random.default_rng([seed, 13, salt & 0xFFFFFFFF])
    gain = _sense_gain(temper, tune)
    n_sense = sum(SIZE[s] for s in SENSES)
    p_fire = np.zeros(n_sense)
    for s in SENSES:
        level = min(1.0, max(0.0, float(senses.get(s, 0.0)))) * gain[s]
        p_fire[START[s]:START[s] + SIZE[s]] = min(1.0, level) * RATE_MAX / 1000.0
    old, new = _layout(N)  # as populações que vieram depois (a ocasião da v2) sorteiam à parte: a rede de antes fica idêntica
    extra = np.random.default_rng([seed, 17, salt & 0xFFFFFFFF]) if len(new) else None
    n_old_sense = int((old < n_sense).sum())

    def draw(fn, n_all, *args):  # o sorteio de sempre para os neurônios de antes, na mesma ordem; os novos pelo `extra`
        if extra is None:
            return getattr(rng, fn)(*args, n_all)
        out = np.empty(n_all)
        mine = old[old < n_all]
        out[mine] = getattr(rng, fn)(*args, len(mine))
        theirs = new[new < n_all]
        out[theirs] = getattr(extra, fn)(*args, len(theirs))
        return out

    v = draw("uniform", N, 0, .5)
    current = np.zeros(N)
    rest = np.zeros(N, dtype=np.int16)
    decay = math.exp(-1.0 / TAU_S)
    counts = np.zeros(N)
    step_bin = max(1, ms // BINS)
    bins = np.zeros((BINS, N), dtype=np.int16)
    for t in range(ms):
        fired = np.zeros(N, dtype=bool)
        fired[:n_sense] = draw("random", n_sense) < p_fire
        v += (-v + current + draw("normal", N, 0, .25)) / TAU_M
        active = rest <= 0
        spikes = (v >= 1.0) & active
        spikes[:n_sense] = False  # os sensoriais só disparam pelo estímulo
        fired |= spikes
        v[spikes] = 0.0
        v[~active] = 0.0
        rest[spikes] = REFRACTORY
        rest[~spikes] -= 1
        current *= decay
        if fired.any():
            current += w[:, fired].sum(axis=1)
        if t >= WARMUP:
            counts += fired
        bins[min(BINS - 1, t // step_bin)] += fired
    seconds = max(1, ms - WARMUP) / 1000.0
    rates, raster = {}, {}
    for p in POPS:
        a, b = START[p], START[p] + SIZE[p]
        rates[p] = round(float(counts[a:b].sum() / SIZE[p] / seconds), 1)
        raster[p] = [int(x) for x in bins[:, a:b].sum(axis=1)]
    return Activity(rates, raster)


def trace(activity: Activity, chosen: str) -> dict[str, float]:
    """O rastro de uma decisão: quanto cada ligação que chega no motor escolhido estava ativa (0 a 1). É o que o
    elogio ou a bronca de depois vai reforçar ou enfraquecer."""
    out = {}
    for pre, post in PLASTIC:
        if post == chosen:
            e = activity.level(pre) * max(.25, activity.level(post))
            if e > .02:
                out[f"{pre}>{post}"] = round(e, 3)
    return out


def learn(learned: dict[str, float], eligibility: dict[str, float], reward: float, rate: float = .5) -> dict[str, float]:
    """A regra de três fatores: a ligação muda na medida do rastro dela e da recompensa (elogio +1, bronca −1). O que o
    bichinho aprendeu fica entre −`LEARN_MAX` e +`LEARN_MAX` por ligação."""
    out = dict(learned)
    for key, e in eligibility.items():
        value = max(-LEARN_MAX, min(LEARN_MAX, out.get(key, 0.0) + rate * reward * e))
        if abs(value) < .005:
            out.pop(key, None)
        else:
            out[key] = round(value, 3)
    return out


def mold(learned: dict[str, float], deltas: dict[str, float], scale: float = 1.0) -> dict[str, float]:
    """O costume: soma `deltas` (ligação "sentido>humor" → quanto) vezes `scale` ao que ele aprendeu, dentro do mesmo
    limite. Só vale para as ligações entre um sentido e um humor."""
    out = dict(learned)
    for key, d in deltas.items():
        if key not in MOLDABLE:
            raise KeyError(key)
        value = max(-LEARN_MAX, min(LEARN_MAX, out.get(key, 0.0) + d * scale))
        if abs(value) < .005:
            out.pop(key, None)
        else:
            out[key] = round(value, 3)
    return out


def merge(a: dict[str, float], b: dict[str, float]) -> dict[str, float]:
    """Soma dois rastros (as jogadas de uma luta inteira), ainda entre 0 e 1."""
    return {k: round(min(1.0, a.get(k, 0.0) + b.get(k, 0.0)), 3) for k in {*a, *b}}


def habituate(habit: dict, channel: str, now: float, use: float = .4, recover: float = 900.0) -> float:
    """O quanto o estímulo ainda vale (0 a 1) e a conta do uso dele: cada vez gasta `use` do que resta, e o que foi
    gasto volta em `recover` segundos. `habit` guarda, por canal, [o que resta, quando]."""
    left, at = habit.get(channel, (1.0, now))
    left = 1.0 - (1.0 - left) * math.exp(-max(0.0, now - at) / recover)
    habit[channel] = [round(left * (1.0 - use), 4), now]
    return left


def expect(value: float, came: bool, rate: float = .25) -> float:
    """Rescorla–Wagner: a expectativa sobe para 1 quando o petisco vem e cai para 0 quando não vem."""
    return round(value + rate * ((1.0 if came else 0.0) - value), 4)


# o humor que dispara vira o jeito de defender (a defesa e o Forte): cada humor, quando dispara mais que a média dos
# humores, mexe numa força do posto (até o valor daqui, com ele dominando)
DRIVE = {
    "foco": {"crit": .08}, "alerta": {"rate": .15}, "curioso": {"reach": .15}, "brincalhao": {"power": 1.0},
    "calmo": {"slow": .1}, "frustrado": {"dmg": .15, "miss": .1}, "cansado": {"rate": -.2}, "triste": {"dmg": -.15},
}
DRIVE_TEXT = {"crit": "{:+.0%} de golpe crítico", "rate": "{:+.0%} de ritmo", "reach": "{:+.0%} de alcance", "slow": "{:+.0%} de lentidão em volta (na defesa, só no movimento; na arena, no movimento e no ataque)",
              "dmg": "{:+.0%} de força", "miss": "erra {:.0%} dos golpes"}


def drive(activity: Activity) -> dict:
    """O humor de agora em jogo: o quanto cada humor passa da média (`share`) e o que isso dá no posto da defesa (`mods`).
    `top` é o humor que manda, se algum manda."""
    total = sum(activity.rates[m] for m in MOODS) or 1.0
    mods: dict[str, float] = {}
    shares = {m: activity.rates[m] / total for m in MOODS}
    for m, share in shares.items():
        k = min(1.0, max(0.0, share * len(MOODS) - 1) / 2)  # nada na média; cheio com o triplo da média
        for key, v in DRIVE[m].items():
            mods[key] = mods.get(key, 0.0) + v * k
    top = max(shares, key=lambda m: shares[m])
    return {"mods": {k: round(v, 3) for k, v in mods.items() if abs(v) >= .005}, "top": top if shares[top] * len(MOODS) >= 1.6 else None,
            "shares": {m: round(v, 3) for m, v in shares.items()}}


def drive_text(mods: dict[str, float]) -> list[str]:
    """O que o humor está dando, em palavras (só o que pesa)."""
    out = [DRIVE_TEXT[k].format(v) for k, v in mods.items() if k in DRIVE_TEXT and abs(v) >= .02]
    if mods.get("power", 0) >= .5:
        out.append("o poder sai um golpe antes")
    return out


def explain(learned: dict[str, float], top: int = 4) -> list[dict]:
    """O que ele aprendeu, em palavras para a página: as ligações que mais mudaram."""
    rows = sorted(learned.items(), key=lambda kv: -abs(kv[1]))[:top]
    return [{"from": LABELS[k.split(">")[0]], "to": LABELS[k.split(">")[1]], "delta": v} for k, v in rows]
