"""Os objetivos (19/11/2026, o dono: "não precisamos de sistema de temporada, precisamos de sistema de objetivo; os bichos
já morrem, o jogador já vai resetar sozinho, cada um no seu tempo"). A proposta está em `docs/bichinho-objetivos.md`.

- **Hoje** (`DAILY`): três objetivos sorteados por dia (a semente da conta e do dia), do que a pessoa já faz: treinar,
  cuidar, lutar, vencer, girar a máquina e, de 21/11/2026 em diante, mandar uma expedição (só quem tem morador). Cada um paga moedas e um pouco de experiência. Nenhum paga energia.
- **Os objetivos dos itens e da feira** (20/12/2026, o dono: "parar de ter missão de rodar pipeline, troca pro algo com os
  itens, exemplo elevar lvl de item, (...) participar dos eventos ou chefes", e "comprar item em cada casa feirante, uma pra
  cada menos ateliê"): é o primeiro corte do bichinho para fora do cardline (o aidlepets). A pipeline sai do sorteio do dia
  e da semana a partir de `ITEMS_FROM` (a semana que começa nele, `ITEMS_WEEK`), e entram elevar um item, tentar a forja,
  lutar contra um chefão (o do evento, o chamado do covil, a Rainha e a Reunião contam quando o prêmio sai), comprar na
  quitanda, no boticário e no ferreiro (o ateliê fica de fora: ele vende os baús, uma vez por conta) e, na semana, lutar
  na Reunião dos Filhos e levar o baú da Noite da Arena. A pipeline continua dando comida e moedas ao bichinho (a
  integração bônus), mas não conta mais nos objetivos.
- **A semana** (`WEEKLY`): três objetivos maiores por semana (de segunda a domingo). Cada um paga pó de forja; os três
  juntos, uma pedra de proteção.
- **A vida dele** (`LIFE`): dez marcos que contam a história daquele bichinho, cada um uma vez por vida, lidos do estado
  dele (o nível, a fase, os lugares, as vitórias, a forma rara, o covil, os giros da máquina, os dias). Ficam marcados com a
  hora em que saíram (`state["goals"]["life"]`), e cada um soma `LIFE_CRYSTALS` cristais de memória na despedida
  (`petlegacy.farewell`). A hora é a régua para decidir quantos marcos o ovo da despedida vai pedir
  (`docs/bichinho-despedida.md`; `scripts/bichinho_objetivos.py`).

O progresso do dia e da semana é um contador no estado do bichinho (`tick`), chamado pelas ações que contam; quem chama
grava o estado. O prêmio sai na hora em que o objetivo se completa, com a linha no diário.
"""

from __future__ import annotations

import json
import random
import sqlite3
from datetime import datetime

# o que conta: a chave do contador, o texto (com {n}) e quanto pede
DAILY = {
    "treino": ("Treinar {n} vezes", 3),
    "cuidado": ("Cuidar dele {n} vezes", 4),
    "luta": ("Lutar {n} vezes na arena", 2),
    "vitoria": ("Vencer {n} luta na arena", 1),  # o desafio vencido ou o último em pé num ciclo da Arena (07/12/2026)
    "pipeline": ("Terminar {n} pipeline", 1),  # saiu do sorteio em `ITEMS_FROM` (`DAILY_UNTIL`): fica para os dias de antes
    "expedicao": ("Mandar {n} expedição", 1),  # 20/11/2026, a ideia do dono: só para quem tem morador no rancho
    "girar": ("Girar a máquina no rancho {n} vez", 1),  # 23/11/2026: a cápsula paga ou a grátis, qualquer giro conta
    # os dos itens e da feira (20/12/2026, o dono), no lugar da pipeline
    "elevar": ("Elevar o nível de {n} item", 1),  # o elevar do baú (o combustível some, o item sobe)
    "forja": ("Tentar a forja {n} vezes", 2),  # cada tentativa do refino conta, dando certo ou não (a sorte não é objetivo)
    "chefao": ("Lutar contra {n} chefão", 1),  # o do evento, o chamado do covil, a Rainha ou a Reunião: conta quando o prêmio sai
    "quitanda": ("Fazer {n} compra na quitanda", 1),
    "boticario": ("Fazer {n} compra no boticário", 1),
    "ferreiro": ("Fazer {n} compra no ferreiro", 1),  # o estoque do dia, a encomenda, a aposta, a pedra e os berrantes
}
# a pipeline sai e os objetivos dos itens entram neste dia (e na semana que começa nele, a 52ª): antes, o sorteio é o de
# sempre, para os objetivos de um dia (e de uma semana) não mudarem no meio dele
# 21/12/2026, a revisão: a troca vai para a segunda 28/12, o começo da semana 53, os dois juntos. No dia 21 a semana 52
# já tinha começado (os objetivos mudariam no meio dela), e com o dia e a semana separados a pipeline sorteada na semana
# deixaria de contar no meio dela (`pipeline_counts` lê o dia): o teste confere que o dia é a segunda da semana
ITEMS_FROM = "2026-12-28"
ITEMS_WEEK = "2026-53"
DAY_ITEMS = ("elevar", "forja", "chefao", "quitanda", "boticario", "ferreiro")  # os do dia que entram em `ITEMS_FROM`
# sem a Noite da Arena (21/12/2026, a revisão com o dono): com ela, 58% das semanas teriam um objetivo preso a duas horas
# do sábado, e quem joga pouco não fecha. A Reunião fica (cinco horas da terça, e o Automático luta por ele)
WEEK_ITEMS = ("elevar", "chefao", "reuniao")  # os da semana que entram em `ITEMS_WEEK`
# a expedição entra no sorteio do dia a partir daqui: antes, o sorteio é o de sempre, para os objetivos de um dia não
# mudarem no meio dele
TRAVEL_FROM = "2026-11-21"
GIRO_FROM = "2026-11-24"  # o giro entra no sorteio do dia a partir daqui (mesma regra da expedição)
WEEKLY = {
    "treino": ("Treinar {n} vezes", 20),
    "vitoria": ("Vencer {n} lutas na arena", 8),
    "covil": ("Vencer {n} graus do covil (a primeira vez na semana de cada)", 2),
    "pipeline": ("Terminar {n} pipelines", 3),  # saiu do sorteio na semana `ITEMS_WEEK` (`WEEK_UNTIL`)
    "cuidado": ("Cuidar dele {n} vezes", 25),
    "girar": ("Girar a máquina no rancho {n} vezes", 5),  # 23/11/2026: 5 giros são 10 mil moedas de máquina na semana
    # os dos itens e dos eventos (20/12/2026, o dono), no lugar da pipeline
    "elevar": ("Elevar o nível de {n} itens", 5),
    "chefao": ("Lutar contra {n} chefões", 5),
    "reuniao": ("Lutar na Reunião dos Filhos", 1),  # a de terça (ou a do painel): conta quando o baú dela sai
}
WEEK_FROM = {"girar": "2026-49"} | {k: ITEMS_WEEK for k in WEEK_ITEMS}  # o giro entra a partir da 49ª (não muda a semana que está começando)
WEEK_UNTIL = {"pipeline": ITEMS_WEEK}  # o que sai do sorteio da semana a partir dali
DAILY_FROM = {"expedicao": TRAVEL_FROM, "girar": GIRO_FROM} | {k: ITEMS_FROM for k in DAY_ITEMS}
DAILY_UNTIL = {"pipeline": ITEMS_FROM}  # o que sai do sorteio do dia a partir dali
PICK = 3  # quantos por dia e por semana
DAY_COINS, DAY_XP = 250, 10  # o prêmio de cada objetivo do dia (era 150; o dono, 19/11/2026)
DAY_BONUS = 1_000  # as moedas a mais pelos três de hoje
WEEK_PO, WEEK_STONE = 30, 1  # o de cada objetivo da semana, e a pedra dos três
LIFE_SPINS = 250  # os giros da máquina que o marco "girar" pede na vida (23/11/2026, o dono: 250, não 10; trocou "Vestir as seis peças")
LIFE = {  # os marcos da vida: o texto
    "adulto": "Chegar a adulto",
    "nivel60": "Chegar ao nível 50",  # a chave é a de antes (quem já tinha o 60 mantém o marco)
    "nivel100": "Chegar ao nível 100",
    "abismo": "Descobrir o Abismo",
    "vitorias": "Vencer 50 lutas na arena",
    "treinos": "Treinar 100 vezes",
    "girar": f"Girar a máquina no rancho {LIFE_SPINS} vezes",
    "forma": "Despertar uma forma rara",
    "covil": "Vencer o grau 46 de um covil (o nível 1.050)",
    "dias": "Viver 30 dias",
}
LIFE_CRYSTALS = 2  # os cristais de cada marco da vida, na despedida (aprovado pelo dono em 19/11/2026)


def _day(now: float) -> str:
    return datetime.fromtimestamp(now).date().isoformat()


def _week(now: float) -> str:
    y, w, _ = datetime.fromtimestamp(now).isocalendar()
    return f"{y}-{w:02d}"


def _goals(state: dict, now: float) -> dict:
    """Os contadores dele, com o dia e a semana virados quando passam."""
    g = state.setdefault("goals", {})
    if g.get("day") != _day(now):
        g.update(day=_day(now), n_day={}, paid_day=[])
    if g.get("week") != _week(now):
        g.update(week=_week(now), n_week={}, paid_week=[])
    g.setdefault("n_life", {})
    g.setdefault("life", {})
    return g


def picks(user_id: int, now: float, travel: bool = True) -> tuple[list[str], list[str]]:
    """Os objetivos de hoje e da semana da conta (os mesmos o dia todo e a semana toda). `travel`: se a conta tem morador
    no rancho (sem ele, a expedição não entra no sorteio, e o lugar dela vai para o próximo da fila)."""
    rng = random.Random(f"objetivos:{user_id}:{_day(now)}")
    today = _day(now)
    pool = [k for k in sorted(DAILY) if DAILY_FROM.get(k, "") <= today < DAILY_UNTIL.get(k, "9999")]  # o que está no ar hoje
    if today < TRAVEL_FROM:
        day = rng.sample([k for k in pool if k != "expedicao"], PICK)
    else:
        order = list(pool)
        rng.shuffle(order)
        day = [k for k in order if travel or k != "expedicao"][:PICK]
    wk = _week(now)
    week = random.Random(f"objetivos:{user_id}:{wk}").sample([k for k in sorted(WEEKLY) if WEEK_FROM.get(k, "") <= wk < WEEK_UNTIL.get(k, "9999")], PICK)
    return day, week


def current(spec: dict) -> list[str]:
    """Os objetivos que seguem no sorteio (sem os que já saíram, como a pipeline): o manual e a página falam destes."""
    until = DAILY_UNTIL if spec is DAILY else WEEK_UNTIL
    return [k for k in spec if k not in until]


def pipeline_counts(now: float) -> bool:
    """Se a pipeline ainda conta nos objetivos: só antes de `ITEMS_FROM`, para quem a sorteou hoje (ou na semana) poder
    fechar. Depois, a pipeline só dá a comida e as moedas do bichinho (a integração bônus)."""
    return _day(now) < ITEMS_FROM


def tick(con: sqlite3.Connection, row: sqlite3.Row, state: dict, key: str, now: float, n: int = 1) -> None:
    """Conta uma ação (o treino, o cuidado, a luta…) no dia, na semana e na vida, e paga o que se completou."""
    from . import pet, petgear
    g = _goals(state, now)
    for bucket in ("n_day", "n_week", "n_life"):
        g[bucket][key] = g[bucket].get(key, 0) + n
    day, week = picks(row["user_id"], now, can_travel(con, row["user_id"]))
    for k in day:
        if k == key and k not in g["paid_day"] and g["n_day"].get(k, 0) >= DAILY[k][1]:
            g["paid_day"].append(k)
            state["coins"] += DAY_COINS
            petgear.flow(con, row["user_id"], "moedas", DAY_COINS, "objetivos")
            state["xp"] += DAY_XP
            extra = ""
            if len(g["paid_day"]) == PICK:
                state["coins"] += DAY_BONUS
                petgear.flow(con, row["user_id"], "moedas", DAY_BONUS, "objetivos")
                extra = f" Os três de hoje: mais {DAY_BONUS} moedas."
            pet._event(con, row, "goal", f"Objetivo de hoje: {DAILY[k][0].format(n=DAILY[k][1]).lower()}. +{DAY_COINS} moedas.{extra}", now)
    for k in week:
        if k == key and k not in g["paid_week"] and g["n_week"].get(k, 0) >= WEEKLY[k][1]:
            g["paid_week"].append(k)
            petgear.give(con, row["user_id"], "po", WEEK_PO, "objetivos")
            extra = ""
            if len(g["paid_week"]) == PICK:
                petgear.give(con, row["user_id"], "pedra", WEEK_STONE)
                extra = " Os três da semana: mais uma pedra de proteção."
            pet._event(con, row, "goal", f"Objetivo da semana: {WEEKLY[k][0].format(n=WEEKLY[k][1]).lower()}. +{WEEK_PO} de pó de forja.{extra}", now)


def _life_progress(state: dict, g: dict, now: float) -> dict[str, tuple[int, int]]:
    """Os marcos da vida que têm quantidade: o quanto ele tem e o quanto o marco pede (para a página mostrar o caminho)."""
    from . import pet
    lvl = pet.level_of(state["xp"])
    return {
        "nivel60": (lvl, 50),
        "nivel100": (lvl, 100),
        "vitorias": (state.get("wins", 0), 50),
        "treinos": (g["n_life"].get("treino", 0), 100),
        "girar": (g["n_life"].get("girar", 0), LIFE_SPINS),
        "dias": (int(pet.age_days(state, state.get("frozen_at") or now)), 30),  # na reserva e no rancho, a idade fica parada
    }


def _life_done(con: sqlite3.Connection, row: sqlite3.Row, state: dict, g: dict, now: float) -> dict[str, bool]:
    from . import pet
    prog = {k: v >= need for k, (v, need) in _life_progress(state, g, now).items()}
    return prog | {
        "adulto": pet.stage_of(state["xp"])[0] in ("adulto", "veterano"),
        "abismo": "abismo" in state.get("found", []),
        "forma": bool(state.get("rare_form")),
        "covil": g["n_life"].get("covil_x", 0) >= 1,
    }


def check(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """Marca os marcos da vida que ele alcançou (uma vez cada, com a hora). Devolve se algo mudou."""
    from . import pet
    g = _goals(state, now)
    changed = False
    for k, done in _life_done(con, row, state, g, now).items():
        if done and k not in g["life"]:
            g["life"][k] = now
            changed = True
            pet._event(con, row, "goal", f"Marco da vida: {LIFE[k].lower()}. Vale {LIFE_CRYSTALS} cristais de memória quando ele for para o salão.", now)
    return changed


def life_count(state: dict) -> int:
    """Quantos marcos da vida (os de hoje, `LIFE`) ele já tem. Os que saíram e foram tirados (o "seis") não contam."""
    return len([k for k in ((state.get("goals") or {}).get("life") or {}) if k in LIFE])


def can_travel(con: sqlite3.Connection, user_id: int) -> bool:
    """Se a conta pode mandar uma expedição: ela tem morador no rancho."""
    from . import petranch
    return bool(petranch.residents(con, user_id))


def _life_label(k: str, text: str, g: dict, state: dict, now: float) -> str:
    """O texto do marco; enquanto não foi alcançado, e tem quantidade, mostra o caminho: "Vencer 50 lutas na arena (ainda não, 15/50)"."""
    prog = _life_progress(state, g, now).get(k)
    if prog is None or k in g["life"]:
        return text
    have, need = prog
    return f"{text} (ainda não, {min(have, need)}/{need})"


def preview(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> dict:
    """Uma cópia do estado com os marcos que ele já alcançou marcados, sem gravar nada (o painel mostra os marcos e os
    cristais de quem está na reserva, e quem descansa só é conferido de verdade quando trabalha ou se despede)."""
    state = json.loads(json.dumps(state))
    g = _goals(state, now)
    for k, done in _life_done(con, row, state, g, now).items():
        if done:
            g["life"].setdefault(k, now)
    return state


def life_view(state: dict, now: float) -> list[dict]:
    """Os marcos da vida dele, com o caminho dos que faltam (o painel Bichinhos mostra os de cada um). Lê uma cópia: não
    grava nada."""
    state = json.loads(json.dumps(state))
    g = _goals(state, now)
    return [{"key": k, "label": _life_label(k, t, g, state, now), "done": k in g["life"]} for k, t in LIFE.items()]


def view(row: sqlite3.Row, state: dict, now: float, travel: bool = True) -> dict:
    """Os objetivos para a página: os de hoje e da semana com o progresso, e os marcos da vida."""
    g = _goals(state, now)
    day, week = picks(row["user_id"], now, travel)

    def line(spec: dict, k: str, n: dict, paid: list, prize: str) -> dict:
        label, need = spec[k]
        return {"key": k, "label": label.format(n=need), "n": min(need, n.get(k, 0)), "need": need, "done": k in paid, "prize": prize}

    return {"day": [line(DAILY, k, g["n_day"], g["paid_day"], f"{DAY_COINS} moedas") for k in day],
            "week": [line(WEEKLY, k, g["n_week"], g["paid_week"], f"{WEEK_PO} de pó") for k in week],
            "week_bonus": "uma pedra de proteção pelos três", "day_bonus": f"{DAY_BONUS} moedas pelos três",
            "life": [{"key": k, "label": _life_label(k, t, g, state, now), "done": k in g["life"]} for k, t in LIFE.items()],
            "life_crystals": LIFE_CRYSTALS, "life_done": life_count(state)}
