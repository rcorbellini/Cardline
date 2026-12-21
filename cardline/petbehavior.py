"""O comportamento do bichinho à vista: o que pesa nas decisões dele, o que ele decidiu e o que o ensino mexeu (a etapa 1 da
Rede Neural v2, `docs/bichinho-rede-v2.md`).

Nada aqui muda a luta. É a leitura que a proposta pede antes de mexer no aprendizado: que quem joga e os agentes reconheçam
as tendências e as decisões sem ler os pesos da rede, e que a auditoria saiba o que de fato altera uma decisão.

- **O mapa** (`INFLUENCE`): em cada lugar, o que a personalidade, o que foi aprendido e o que o ensino alcançam hoje. É o
  resultado da auditoria do código (19/12/2026); o teste `test_pet_behavior.py` confere as partes que dá para conferir.
- **A sonda** (`probe`): a rede do bichinho diante das mesmas situações de luta (`SITUATIONS`), sempre descansado e
  alimentado, em três camadas: o gêmeo neutro (a mesma semente, sem temperamento nem elemento), a natureza (o temperamento e
  o elemento) e o agora (com o que ele aprendeu). A diferença entre as camadas separa o que é dele de nascença do que ele
  aprendeu, e o ruído (`clear`) diz quando a diferença ainda pode ser acaso. É determinística: a mesma rede dá a mesma
  sonda, então dois bichinhos de mesma build se comparam por ela.
- **As decisões** (`note_fight`): cada escolha da rede na luta, por lugar, com o jeito que ela escolheu, o jeito que valeu e
  o porquê da troca (`REASONS`: a rede quieta, o revide, a falta de garra, a guarda cansada). Separa a preferência dele do
  impedimento da regra. Fica por dia, só os últimos `KEEP_DAYS`, em contagem: nenhum tick é guardado.
- **O ensino** (`note_learning`): cada vez que a rede aprende (o elogio, a bronca, o mini jogo, o desafio, a rodada da
  arena), de onde veio, quanto valeu e que ligações mudaram. Por dia, somado por origem, e os últimos `DRILLS_MAX` ensinos
  deliberados (o elogio, a bronca, o mini jogo) um a um, com a decisão a que se ligaram.

Tudo fica no `state` do bichinho (`behavior`), sem tabela nova.
"""

from __future__ import annotations

import functools
import math
from datetime import datetime, timedelta

from . import petbrain

KEEP_DAYS = 14  # quantos dias de decisões e de ensino ficam guardados
DRILLS_MAX = 12  # os últimos ensinos deliberados guardados um a um
MIN_SAMPLE = 60  # decisões de um lugar abaixo disto: a amostra ainda é pequena para falar em tendência
SALTS = 20  # quantas vezes a sonda roda cada situação em cada camada
DELIBERATE = ("elogio", "bronca", "minijogo", "reprise")  # o ensino que vem de quem cuida (o resto vem da luta)

STANCES = ("ataca", "defende", "especial", "hesita")  # os motores da luta (`petbrain.FIGHT`)
STANCE_LABELS = {"ataca": "Avançar", "defende": "Guardar", "especial": "Cercar", "hesita": "Recuar", "quieta": "Nada"}
CONTEXTS = {"arena": "Arena", "desafio": "Desafio", "treino_luta": "Treino de luta"}
REASONS = {  # por que o jeito que valeu não é o que a rede escolheu (`petarena.decide`)
    "rede": "Valeu o que a rede escolheu.",
    "quieta": "A rede ficou quieta e a regra o mandou para a briga.",
    "revida": "Quis recuar, mas tinha apanhado agora há pouco e revidou.",
    "sem_garra": "Quis cercar, mas ainda não tinha garra para o poder e avançou.",
    "guarda_cansou": "Quis guardar de novo, mas a guarda cansa e ele avançou.",
    "jeito": "O jeito dele (um traço de nascença ou uma Marca) mudou a jogada.",
}
ORIGINS = {"elogio": "Elogio", "bronca": "Bronca", "minijogo": "Mini jogo", "desafio": "Desafio", "arena": "Rodada da arena"}

# as situações da sonda: o que a rede sente na luta (`petarena.decide`), fora a fome, o sono e o resto (ele descansado)
SITUATIONS = {
    "par": ("Luta parelha", {"rival": .6, "vantagem": .5}),
    "frente": ("Na frente", {"rival": .6, "vantagem": .9}),
    "atras": ("Perdendo", {"rival": .6, "vantagem": .15, "dor": .4}),
    "ferido": ("Muito ferido", {"rival": .6, "vantagem": .3, "dor": .85}),
    "parceiro": ("Com o parceiro perto", {"rival": .6, "vantagem": .5, "vinculo": 1.0}),
    "rival": ("Contra o rival", {"rival": 1.0, "vantagem": .5}),
}
SPOT = 100  # ms de rede em cada escolha (o mesmo da arena, `petarena.BRAIN_MS`)
NEUTRAL = dict.fromkeys(petbrain.TRAITS, 1.0)

# as tendências que a proposta pede, como a sonda as mede (o jeito e a situação de onde sai cada uma)
TENDENCIES = (
    ("risco", "Ir para a briga", "ataca", None),
    ("guarda", "Guardar e manter a posição", "defende", None),
    ("garra", "Cercar e juntar garra para o poder", "especial", None),
    ("recuo", "Recuar", "hesita", None),
    ("aliados", "Ficar com o parceiro (guardar com ele perto)", "defende", "parceiro"),
    ("ferido", "Recuar quando está muito ferido", "hesita", "ferido"),
)

# o mapa do que pesa hoje (a auditoria de 19/12/2026). `brain`: a rede decide ali; `nature`, `learned` e `teach`: o que a
# natureza, o aprendido e o ensino alcançam; `fixed`: o que é regra e não passa pela personalidade
INFLUENCE = (
    {"key": "arena", "label": "Arena, desafio e treino de luta", "brain": True,
     "decides": "O jeito de lutar a cada 1,6 s: avançar, guardar, cercar ou recuar.",
     "nature": "O temperamento muda o que a rede sente (o valente sente mais o rival, o dorminhoco o sono); o Valente bate mais "
               "forte e o Dorminhoco mais devagar, vezes a fase. Os traços de nascença e as Marcas dos Momentos (`petlean`) "
               "mudam o que ele sente, em quem ele vai, a chance de seguir a escolha da rede em situações certas e as regras "
               "que ele dobra; nunca o dano.",
     "learned": "As ligações que levam a cada jeito, aprendidas nas lutas. O Resiliente desaprende menos depois de perder, e o "
                "Aprendeu a mudar, mais.",
     "teach": "Cada jogada que a rede escolheu vale pelo que ela causou até a próxima (o dano dado e levado, o ficar de pé, o "
              "parceiro junto), pesado pelo que é recompensa para ele (os Instintos: o ousado liga para o dano que dá, o "
              "cauteloso para o que leva), pelo quanto rendeu acima do Hábito da situação. O resultado da luta inteira pesa pouco "
              "(pelo Orgulho e pela surpresa), as lições do dia esperam o sono para firmar, e o aprendido esquece devagar.",
     "fixed": "O alvo (quem desafiou, o rival, o mais perto e mais ferido), o revide depois de apanhar, a guarda que cansa e o "
              "cercar sem garra, que viram avançar."},
    {"key": "defesa", "label": "Defesa dos lugares", "brain": False,
     "decides": "Nada: a rede não escolhe jogadas na defesa.",
     "nature": "O humor da hora (que sai da rede, com o temperamento) mexe nas forças do posto: o foco dá crítico, o alerta dá "
               "ritmo, o cansado tira ritmo. O jeito (`petlean`) muda quantas vezes ele insiste no alvo antes de trocar (o "
               "Teimoso insiste, o Inquieto troca cedo) e o quanto ele larga o posto à toa (o Leal fica, o Inquieto sai).",
     "learned": "O costume dos cuidados muda o humor que dispara, e com ele as forças.",
     "teach": "Nenhum ensino de luta.",
     "fixed": "Para onde atirar e quando soltar o poder."},
    {"key": "chefoes", "label": "Chefões, Reunião, Rainha e covil", "brain": True,
     "decides": "O jeito com o chefão, de 8 em 8 segundos: colar, guardar distância, guardar o poder ou sair do combo.",
     "nature": "O que ele sente na hora (a dor, a vantagem, o parceiro perto) e o temperamento. No Automático, o traço mais "
               "forte escolhe o papel (o valente o Golpe, o carinhoso o Curandeiro, o teimoso o Escudo), e o valente cola no "
               "chefão enquanto o sensível fica na ponta do alcance. O jeito (`petlean`) muda a distância de base (o Impulsivo e "
               "o Esquentado colam, o Cauteloso e o Desconfiado ficam longe), a chance de sair do combo avisado, e o "
               "Oportunista, no Automático, vai no irmão mais ferido. A memória de cada chefão (o jeito que mais rendeu na rodada inteira) "
               "vira o plano da rodada e vence a rede na maior parte das escolhas; a Curiosidade faz ele tentar outro plano às vezes.",
     "learned": "As mesmas ligações da arena: o que ele aprende num lugar vale no outro.",
     "teach": "Cada escolha vale pelo que rendeu até a próxima (o dano dado menos o levado), acima do Hábito dos chefões (à "
              "parte do da arena); terminar a rodada de pé pesa pouco. As lições esperam o sono, como as da arena. O plano aprende pelo "
              "saldo da rodada inteira contra aquele chefão (`boss_plan`).",
     "fixed": "As respostas aos momentos do chefão vêm do papel e dos talentos."},
    {"key": "treino", "label": "Treino", "brain": True,
     "decides": "Obedecer ou teimar no treino.",
     "nature": "O temperamento e o jeito de criação (o mimo e o respeito).",
     "learned": "As ligações que levam a obedecer e a teimar.",
     "teach": "O elogio e a bronca valem para o último treino, por 10 minutos, e só mexem no obedecer e no teimar: não chegam "
              "à luta. O quanto ele gostou do carinho (o liked da resposta) não é o tamanho do ensino: só pesa no mimo e no costume.",
     "fixed": "A nota do mini jogo decide o quanto a força sobe."},
)


def _day(now: float) -> str:
    return datetime.fromtimestamp(now).strftime("%Y-%m-%d")


def _book(state: dict, now: float) -> dict:
    """O caderno do comportamento, sem os dias que já saíram da janela."""
    book = state.setdefault("behavior", {})
    keep = _day(now - KEEP_DAYS * 86400)
    for part in ("d", "r"):
        days = book.setdefault(part, {})
        for d in [d for d in days if d <= keep]:
            del days[d]
    book.setdefault("drills", [])
    return book


def seen_key(context: str, net: str | None, move: str, reason: str, mate: bool) -> str:
    """A chave de uma decisão: o lugar, o que a rede escolheu (`quieta`: nada), o que valeu, o porquê e se o parceiro estava perto."""
    return f"{context}|{net or 'quieta'}|{move}|{reason}|{int(bool(mate))}"


def note_fight(state: dict, seen: dict[str, int], now: float, context: str | None = None) -> None:
    """Soma as decisões de uma luta (as do lutador, `petarena.brawl`) no dia dela. `context` troca o lugar da chave: o desafio
    luta até sobrar um, e por isso a luta o chama de arena (`petarena.decide`)."""
    if not seen:
        return
    day = _book(state, now)["d"].setdefault(_day(now), {})
    for key, n in seen.items():
        if context:
            key = "|".join([context, *key.split("|")[1:]])
        day[key] = day.get(key, 0) + int(n)


def _moved(before: dict[str, float], after: dict[str, float], top: int = 4) -> dict[str, float]:
    keys = {*before, *after}
    out = {k: round(after.get(k, 0.0) - before.get(k, 0.0), 4) for k in keys}
    return dict(sorted(((k, v) for k, v in out.items() if abs(v) >= .0005), key=lambda kv: -abs(kv[1]))[:top])


def note_learning(state: dict, where: str, before: dict[str, float], after: dict[str, float], reward: float, now: float,
                  did: str | None = None) -> None:
    """Uma vez que a rede aprendeu: soma no dia, por origem (quantas vezes, a recompensa e as ligações que mais mudaram) e,
    quando é ensino deliberado, guarda um a um, com a decisão a que ele se ligou."""
    book = _book(state, now)
    moved = _moved(before, after)
    day = book["r"].setdefault(_day(now), {})
    acc = day.setdefault(where, {"n": 0, "reward": 0.0, "links": {}})
    acc["n"] += 1
    acc["reward"] = round(acc["reward"] + reward, 4)
    for k, v in moved.items():
        acc["links"][k] = round(acc["links"].get(k, 0.0) + v, 4)
    acc["links"] = dict(sorted(acc["links"].items(), key=lambda kv: -abs(kv[1]))[:6])
    if where in DELIBERATE:
        book["drills"] = (book["drills"] + [{"at": round(now), "where": where, "reward": round(reward, 3), "did": did,
                                             "links": moved}])[-DRILLS_MAX:]


@functools.lru_cache(maxsize=128)
def _probe(seed: int, temper: tuple, tune: tuple, learned: tuple) -> dict[str, dict[str, int]]:
    out = {}
    for key, (_, felt) in SITUATIONS.items():
        counts = dict.fromkeys(STANCES + ("quieta",), 0)
        for salt in range(SALTS):
            act = petbrain.run(seed, dict(temper), dict(learned), felt, ms=SPOT, salt=0x5EED00 + salt, tune=dict(tune))
            counts[act.winner(petbrain.FIGHT) or "quieta"] += 1
        out[key] = counts
    return out


def probe(seed: int, temper: dict[str, float] | None, tune: dict[str, float] | None, learned: dict[str, float] | None) -> dict:
    """O que a rede escolhe em cada situação de `SITUATIONS`, `SALTS` vezes cada (contagens por jeito; `quieta`: nenhum)."""
    return _probe(seed, tuple(sorted((temper or NEUTRAL).items())), tuple(sorted((tune or {}).items())),
                  tuple(sorted((learned or {}).items())))


def _share(counts: dict[str, dict[str, int]], stance: str, only: str | None = None) -> tuple[float, int]:
    rows = [counts[only]] if only else list(counts.values())
    n = sum(sum(r.values()) for r in rows)
    return (sum(r[stance] for r in rows) / n if n else 0.0), n


def _clear(a: float, na: int, b: float, nb: int) -> bool:
    """A diferença passa do ruído: duas vezes o erro padrão das duas proporções, e pelo menos 5 pontos."""
    se = math.sqrt(max(a * (1 - a), .01) / max(na, 1) + max(b * (1 - b), .01) / max(nb, 1))
    return abs(a - b) >= max(.05, 2 * se)


def _variety(counts: dict[str, dict[str, int]]) -> float:
    """O quanto ele varia de jeito (a entropia das escolhas, de 0, sempre o mesmo, a 1, os quatro por igual)."""
    total = dict.fromkeys(STANCES, 0)
    for r in counts.values():
        for s in STANCES:
            total[s] += r[s]
    n = sum(total.values())
    if not n:
        return 0.0
    h = -sum(c / n * math.log(c / n) for c in total.values() if c)
    return round(h / math.log(len(STANCES)), 3)


def profile(seed: int, tune: dict[str, float] | None, learned: dict[str, float] | None,
            temper: dict[str, float] | None = None) -> dict:
    """A sonda nas três camadas, as tendências e de onde vem cada uma (a natureza ou o aprendido). `temper` é o da ficha
    (`petidentity.temper`); sem ele, o do nascimento."""
    temper = temper or petbrain.temperament(seed)
    layers = {"neutro": probe(seed, NEUTRAL, None, None),
              "natureza": probe(seed, temper, tune, None),
              "agora": probe(seed, temper, tune, learned)}
    tendencies = []
    for key, label, stance, only in TENDENCIES:
        (n0, c0), (n1, c1), (n2, c2) = (_share(layers[k], stance, only) for k in ("neutro", "natureza", "agora"))
        nature, learned_ = round(n1 - n0, 3), round(n2 - n1, 3)
        tendencies.append({
            "key": key, "label": label, "stance": stance, "situation": only, "share": round(n2, 3), "neutral": round(n0, 3),
            "nature": nature, "learned": learned_, "clear": _clear(n2, c2, n0, c0),
            "nature_clear": _clear(n1, c1, n0, c0), "learned_clear": _clear(n2, c2, n1, c1), "n": c2})
    return {
        "situations": [{"key": k, "label": label, "felt": felt,
                        **{layer: layers[layer][k] for layer in layers}} for k, (label, felt) in SITUATIONS.items()],
        "tendencies": tendencies,
        "variety": {layer: _variety(layers[layer]) for layer in layers},
        "salts": SALTS,
        "how": "A rede dele diante das mesmas situações, descansado e alimentado: o gêmeo neutro (a mesma rede, sem "
               "temperamento nem elemento), a natureza (o temperamento e o elemento) e o agora (com o que aprendeu). A "
               "diferença só conta como clara quando passa do ruído das amostras.",
    }


def _window(book: dict) -> tuple[dict, dict]:
    """As decisões e o ensino da janela inteira, somados."""
    seen: dict[str, int] = {}
    for day in book.get("d", {}).values():
        for k, n in day.items():
            seen[k] = seen.get(k, 0) + n
    taught: dict[str, dict] = {}
    for day in book.get("r", {}).values():
        for where, acc in day.items():
            t = taught.setdefault(where, {"n": 0, "reward": 0.0, "links": {}})
            t["n"] += acc["n"]
            t["reward"] = round(t["reward"] + acc["reward"], 4)
            for k, v in acc["links"].items():
                t["links"][k] = round(t["links"].get(k, 0.0) + v, 4)
    return seen, taught


def decisions(seen: dict[str, int]) -> list[dict]:
    """As decisões de luta por lugar: quantas, o que a rede escolheu, o que valeu, o porquê das trocas e o parceiro."""
    out = []
    for ctx, ctx_label in CONTEXTS.items():
        rows = [(k.split("|"), n) for k, n in seen.items() if k.split("|")[0] == ctx]
        total = sum(n for _, n in rows)
        if not total:
            continue
        net = dict.fromkeys(STANCES + ("quieta",), 0)
        applied = dict.fromkeys(STANCES, 0)
        reasons = dict.fromkeys(REASONS, 0)
        mate = mate_guard = 0
        for (_, chose, did, why, near), n in rows:
            net[chose] = net.get(chose, 0) + n
            applied[did] = applied.get(did, 0) + n
            reasons[why] = reasons.get(why, 0) + n
            if near == "1":
                mate += n
                mate_guard += n if chose == "defende" else 0
        out.append({
            "context": ctx, "label": ctx_label, "n": total, "enough": total >= MIN_SAMPLE,
            "chose": [{"key": k, "label": STANCE_LABELS[k], "n": v, "share": round(v / total, 3)} for k, v in net.items() if v],
            "applied": [{"key": k, "label": STANCE_LABELS[k], "n": v, "share": round(v / total, 3)} for k, v in applied.items() if v],
            "overrides": [{"key": k, "text": REASONS[k], "n": v} for k, v in reasons.items() if v and k != "rede"],
            "own": round(reasons["rede"] / total, 3),  # o quanto do que valeu foi escolha dele
            "with_mate": {"n": mate, "guard": mate_guard, "share": round(mate_guard / mate, 3) if mate else None},
        })
    return out


def _links(links: dict[str, float]) -> list[dict]:
    return [{"from": petbrain.LABELS[k.split(">")[0]], "to": petbrain.LABELS[k.split(">")[1]], "key": k, "delta": v,
             "fight": k.split(">")[1] in petbrain.FIGHT} for k, v in links.items()]


def teaching(book: dict, taught: dict) -> dict:
    """O ensino da janela, por origem, e os últimos ensinos deliberados um a um."""
    return {
        "by_origin": [{"key": k, "label": ORIGINS.get(k, k), "n": v["n"], "reward": v["reward"],
                       "links": _links(dict(sorted(v["links"].items(), key=lambda kv: -abs(kv[1]))[:4]))}
                      for k, v in sorted(taught.items(), key=lambda kv: -kv[1]["n"])],
        "recent": [{"at": datetime.fromtimestamp(d["at"]).astimezone().isoformat(timespec="seconds"), "where": d["where"],
                    "label": ORIGINS.get(d["where"], d["where"]), "reward": d["reward"], "did": d.get("did"),
                    "links": _links(d.get("links") or {})} for d in reversed(book.get("drills", []))],
    }


def view(seed: int, tune: dict[str, float] | None, state: dict, now: float, temper: dict[str, float] | None = None) -> dict:
    """Tudo o que a página e a API mostram do comportamento: o mapa, a sonda, as decisões e o ensino da janela."""
    book = dict(state.get("behavior") or {})
    seen, taught = _window(book)
    since = (datetime.fromtimestamp(now) - timedelta(days=KEEP_DAYS - 1)).strftime("%Y-%m-%d")
    return {
        "influence": list(INFLUENCE),
        "probe": profile(seed, tune, state.get("learned"), temper),
        "decisions": decisions(seen),
        "teaching": teaching(book, taught),
        "window": {"days": KEEP_DAYS, "since": since, "min_sample": MIN_SAMPLE},
        "reasons": REASONS,
    }
