"""Bancada da Grande Ruptura com o motor da Defesa e uma leitura do banco.

    uv run python scripts/bichinho_grande_ruptura.py
    uv run python scripts/bichinho_grande_ruptura.py --codigo /tmp/cardline-maquina

As fichas partem dos itens e atributos do banco, com a opção de nivelamento.
Os bichinhos entram alimentados, saudáveis e acordados. A saída traz totais por mapa.
"""

from __future__ import annotations

import argparse
import heapq
import inspect
import math
import random
import re
import sqlite3
import sys
from dataclasses import dataclass
from datetime import datetime
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONTS = (("praia", 601, 0), ("bosque", 1201, 20), ("vulcao", 1601, 40))
FIVE_FRONTS = ("praia", "bosque", "pedreira", "vulcao", "pico")
FIVE_LEVELS = {"fixos": (601, 1201, 1251, 1601, 1951), "nivelado": (66, 71, 75, 80, 84)}
MAP_REACTIONS = {
    "praia": (66, "horda"), "bosque": (71, "regeneracao"), "pedreira": (75, "escudos"),
    "vulcao": (80, "rapidos"), "pico": (84, "protegidos"), "gruta": (78, "esquiva"), "praca": (75, "longa"),
}
WAVES = 30
DEADLINE = 120 * 60
INITIAL_HP = 1.15
CORRUPTION_STEP = .005
CORRUPTION_PULSE = 20
PRIZE_WAVES = 75
BOSS_PRIZE_WEIGHT = 15
FULL_CHEST = {"remedio": 2, "acai": 2}
PODIUM_CHESTS = {
    1: {"remedio": 6, "acai": 6},
    2: {"remedio": 4, "acai": 4},
    3: {"remedio": 4, "acai": 4},
}
FINAL_RARE = 30
OTHER_RARE = 10
REWARD_LABELS = {
    "remedio": ("remédio", "remédios"), "comida_rara": ("comida rara", "comidas raras"), "acai": ("açaí", "açaís"),
}
WHEN = datetime.fromisoformat("2026-12-16T20:00:00-03:00").timestamp()


@dataclass(frozen=True)
class Exposure:
    source: int
    threshold: int
    reaction: str


@dataclass
class Result:
    progress: list[int]
    attempts: list[int]
    last_win: float
    order: list[str]


def draw_fronts(seed: int, previous=()):
    rng = random.Random(seed)
    previous = set(previous)
    places = rng.sample(list(MAP_REACTIONS), 5)
    while set(places) == previous:
        places = rng.sample(list(MAP_REACTIONS), 5)
    ring = rng.sample(range(5), 5)
    origins = dict(zip(ring, ring[-1:] + ring[:-1], strict=True))
    thresholds = rng.sample([75, 78, 81, 84, 87], 5)
    fronts = [(place, MAP_REACTIONS[place][0], 20 * i) for i, place in enumerate(places)]
    exposures = [Exposure(origins[i], thresholds[i], MAP_REACTIONS[p][1]) for i, p in enumerate(places)]
    return fronts, exposures


def health_scale(corruption: int, step: float = CORRUPTION_STEP) -> float:
    return INITIAL_HP * (1 + step * corruption)


def featured_rare(element: str | None, edition: int) -> str:
    from cardline.pet import RARE_OF

    rare = RARE_OF.get(element)
    if rare:
        return rare
    return random.Random(f"ruptura-rara:{edition}").choice(sorted(RARE_OF.values()))


def chest(wins: int, *, boss_down: bool = False, rank: int | None = None, eligible: bool = True,
          boss_element: str | None = None, edition: int = 0) -> dict[str, int]:
    if not eligible:
        return {}
    if wins == PRIZE_WAVES and boss_down:
        from cardline.pet import RARE_OF

        rare = dict.fromkeys(RARE_OF.values(), OTHER_RARE)
        rare[featured_rare(boss_element, edition)] = FINAL_RARE
        return PODIUM_CHESTS.get(rank, FULL_CHEST) | rare
    partial = {"comida_rara": 2} if 2 * wins >= PRIZE_WAVES + BOSS_PRIZE_WEIGHT else {}
    return {"remedio": FULL_CHEST["remedio"]} | partial


def corrupt_roster(queue: list[dict], reaction: str) -> list[dict]:
    """As variantes da Defesa que passam a valer nas próximas levas do mapa."""
    if reaction == "horda":
        extra = [m | {"t": m["t"] + .2} for m in queue[::2] if not m.get("boss")]
        wave = sorted(queue + extra, key=lambda m: m["t"])
        extra = [m | {"t": m["t"] + .4} for m in wave[::2] if not m.get("boss")]
        return sorted(wave + extra, key=lambda m: m["t"])
    if reaction == "longa":
        extra = [m | {"t": min(85, m["t"] + 8)} for m in queue[::3] if not m.get("boss")]
        wave = sorted(queue + extra, key=lambda m: m["t"])
        extra = [m | {"t": min(85, m["t"] + 10)} for m in wave[1::3] if not m.get("boss")]
        return sorted(wave + extra, key=lambda m: m["t"])
    for i, m in enumerate(queue):
        if m.get("boss"):
            continue
        if reaction == "escudos":
            m["shield"] = max(m.get("shield", 0), 4)
        elif reaction == "regeneracao":
            m.update(regen=m["regen"] + .08, regen_break=True)
        elif reaction == "rapidos" and not m["fly"]:
            m.update(speed=m["speed"] * 2.34, rush=True)
        elif reaction == "protegidos" and i % 2 == 1:
            m["immune"] = m["element"]
        elif reaction == "esquiva":
            m["dodge"] = min(.5, m["dodge"] + .30)
    return queue


def with_corruption(defense):
    """Copia só a simulação e acrescenta as mudanças de corrupção ao relógio dela."""
    if "corruption" in inspect.signature(defense.simulate).parameters:
        return defense.simulate
    source = inspect.getsource(defense.simulate)
    signature = "shared: bool = False) -> dict:"
    clock = re.findall(r"^    while t < .*:$", source, re.MULTILINE)
    roster = re.findall(r"^    queue = .+$", source, re.MULTILINE)
    if source.count(signature) != 1 or len(clock) != 1 or len(roster) != 1:
        raise RuntimeError("O relógio da Defesa mudou. Confira o gancho de corrupção da bancada.")
    source = source.replace(signature, "shared: bool = False, corruption: tuple = (), reaction: str | None = None) -> dict:")
    source = source.replace(roster[0], roster[0] + "\n    if reaction:\n        queue = corrupt_roster(queue, reaction)")
    source = source.replace(clock[0], """
    changes = iter(corruption)
    change = next(changes, None)
    scale = 1.0
""" + clock[0] + """
        while change is not None and change[0] <= t + 1e-6:
            ratio = change[1] / scale
            for monster in [*active, *queue[nxt:], roster_gosma]:
                monster["hp"] *= ratio
                if "max" in monster:
                    monster["max"] *= ratio
                if "minion" in monster:
                    monster["minion"] *= ratio
            scale = change[1]
            change = next(changes, None)
""")
    namespace = vars(defense) | {"corrupt_roster": corrupt_roster}
    exec(compile(source, "<defesa corrompida>", "exec"), namespace)  # noqa: S102
    return namespace["simulate"]


def fighters(con, pet, defense, gear, fronts, sync=None):
    """As fichas da Defesa nos lugares, com a saúde e a disposição padronizadas."""
    rows = con.execute(f"""SELECT p.*, COALESCE((SELECT MAX(best) FROM pet_defense
                           WHERE user_id = p.user_id), 0) AS record
                          FROM pets p WHERE {pet.LIVE} ORDER BY record DESC, id""").fetchall()
    data = {place: {} for place, _, _ in fronts}
    ranks = []
    for row in rows:
        state = pet._open(row, WHEN)
        if state["dead"] or row["user_id"] in ranks:
            continue
        ranks.append(row["user_id"])
        state = state | {"health": 100, "joy": 100, "food": 100, "trip": None}
        items = gear.worn(con, row["id"])
        if sync is not None:
            state, items = sync(state, items)
        for place, _, _ in fronts:
            sheet = defense.fighter(row, state, items, WHEN, False, place)
            data[place][row["user_id"]] = sheet | {"awake": True}
    return ranks, data


def run_event(simulate, duration, data, fronts, lineups, sequential=False, *,
              waves=WAVES, deadline=DEADLINE, step=CORRUPTION_STEP, exposures=None, holds=None, pulse=CORRUPTION_PULSE):
    """Fecha as levas pela hora delas e aplica cada vitória às demais salas abertas."""
    progress = [0] * len(fronts)
    attempts = progress.copy()
    cleared = [float("inf")] * len(fronts)
    holds = [0] * len(fronts) if holds is None else list(holds)
    order = []
    wins = []
    pending = [(offset + duration, i) for i, (_, _, offset) in enumerate(fronts)]
    heapq.heapify(pending)
    while pending:
        end, front = heapq.heappop(pending)
        if end > deadline:
            break
        place, level, _ = fronts[front]
        start = end - duration
        if progress[front] == waves - 1 and holds[front]:
            holds[front] -= 1
        elif lineups[front] and (not sequential or all(at <= start for at in cleared[:front])):
            exposure = exposures[front] if exposures is not None else None
            pulse_at = cleared[exposure.source] if exposure else float("inf")
            stage = sum(at <= start for at in wins) + pulse * (pulse_at <= start)
            changes = [(0, health_scale(stage, step))]
            changes += [(at - start, health_scale(i + pulse * (pulse_at <= at), step))
                        for i, at in enumerate(wins, 1) if start < at < end]
            team = [data[place][account] for account in lineups[front]]
            attempts[front] += 1
            reaction = {"reaction": exposure.reaction} if exposure and stage >= exposure.threshold else {}
            result = simulate(place, level, team, seed=f"ruptura:{place}:{attempts[front]}",
                              shared=True, corruption=tuple(changes), **reaction)
            if result["passed"]:
                progress[front] += 1
                wins.append(end)
                if progress[front] == waves:
                    cleared[front] = end
                    order.append(place)
        if progress[front] < waves:
            heapq.heappush(pending, (end + duration, front))
    return Result(progress, attempts, wins[-1] if wins else 0, order)


def five_fronts(con, pet, mode, override):
    if override is not None:
        levels = override
    elif mode in FIVE_LEVELS:
        levels = FIVE_LEVELS[mode]
    else:
        levels = []
        for place in FIVE_FRONTS:
            records = con.execute(f"""SELECT d.best FROM pet_defense d
                                   WHERE d.place = ? AND d.best > 0 AND EXISTS
                                  (SELECT 1 FROM pets p WHERE p.user_id = d.user_id AND {pet.LIVE})
                                   ORDER BY d.best DESC LIMIT 3""", (place,)).fetchall()
            selected = records[:1] if mode == "recorde" else records[-1:]
            levels.append(selected[0]["best"] if selected else 1)
    return [(place, level, 20 * i) for i, (place, level) in enumerate(zip(FIVE_FRONTS, levels, strict=True))]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--codigo", type=Path, default=ROOT, help="Pasta com o motor a medir.")
    parser.add_argument("--banco", type=Path, default=ROOT / "data/cardline.db")
    scenario = parser.add_mutually_exclusive_group()
    scenario.add_argument("--cinco", choices=("fixos", "recorde", "terceiro", "nivelado"),
                          help="Régua de dificuldade do piloto de cinco frentes.")
    scenario.add_argument("--sorteio", type=int, metavar="SEMENTE", help="Sorteia cinco frentes niveladas com reações e elos.")
    parser.add_argument("--segurar", type=int, nargs=5, metavar="CICLOS",
                        help="Ciclos de 100 s para esperar antes da última leva em cada região sorteada.")
    parser.add_argument("--trocar", type=int, nargs=2, metavar="FRENTE", choices=range(1, 6),
                        help="Troca os defensores de duas frentes sorteadas, na ordem de abertura da lista.")
    parser.add_argument("--sem-pulso", action="store_true", help="Repete o plano sem o pulso entre regiões para comparação.")
    parser.add_argument("--niveis", type=int, nargs="+", metavar="NÍVEL",
                        help="Níveis na ordem das regiões da opção escolhida.")
    parser.add_argument("--corrupcao", type=float, default=CORRUPTION_STEP, help="Aumento de vida relativo à abertura por vitória.")
    args = parser.parse_args()
    drawn = args.sorteio is not None
    count = 5 if args.cinco or drawn else 3
    if args.niveis is not None and (len(args.niveis) != count or any(level < 1 for level in args.niveis)):
        parser.error(f"Informe {count} níveis da Defesa, todos a partir de 1.")
    if not math.isfinite(args.corrupcao) or args.corrupcao < 0:
        parser.error("Informe um aumento de corrupção igual ou maior que zero.")
    if (args.segurar is not None or args.trocar is not None or args.sem_pulso) and not drawn:
        parser.error("Use --sorteio para testar uma espera ou troca de defensores.")
    if args.segurar and min(args.segurar) < 0:
        parser.error("Use zero ou mais ciclos de espera.")
    sys.path.insert(0, str(args.codigo.resolve()))
    from cardline import pet, petdefense, petfighter, petgear

    with sqlite3.connect(args.banco.resolve().as_uri() + "?mode=ro", uri=True) as con:
        con.row_factory = sqlite3.Row
        exposures = None
        if drawn:
            fronts, exposures = draw_fronts(args.sorteio)
            if args.niveis:
                fronts = [(place, level, offset) for (place, _, offset), level in zip(fronts, args.niveis, strict=True)]
            waves, deadline = 15, 40 * 60
        elif args.cinco:
            fronts = five_fronts(con, pet, args.cinco, args.niveis)
            waves, deadline = 15, 40 * 60
        else:
            fronts = FRONTS if args.niveis is None else tuple(
                (place, level, offset) for (place, _, offset), level in zip(FRONTS, args.niveis, strict=True))
            waves, deadline = WAVES, DEADLINE
        sync = petfighter.leveled if drawn or args.cinco == "nivelado" else None
        ranks, data = fighters(con, pet, petdefense, petgear, fronts, sync)
    if len(ranks) < count:
        parser.error(f"A comparação precisa de pelo menos {count} contas com bichinhos vivos.")
    simulate = with_corruption(petdefense)
    total = len(fronts) * waves
    if exposures:
        for i, ((place, _, _), exposure) in enumerate(zip(fronts, exposures, strict=True), 1):
            source = fronts[exposure.source][0]
            rare = featured_rare(petdefense.BOSSES[place].get("element"), args.sorteio)
            print(f"{i}. {pet.PLACES[place]['label']} | {exposure.reaction} a partir de {exposure.threshold} | "
                  f"recebe pulso de {pet.PLACES[source]['label']} | rara do final: {pet.ITEMS[rare]['label']}")
    print(f"{len(ranks)} contas, {total} levas e {deadline / 60:g} min. Vida inicial {health_scale(0):.3f}×. "
          f"Vida no pico da corrupção global {health_scale(total - 1, args.corrupcao):.3f}×.")
    print("Vitórias solo em três sementes por bichinho, no início → no fim")
    final_scores = []
    sample = "cinco-medida" if count == 5 else "medida"
    for place, level, _ in fronts:
        totals = []
        for stage in (0, total - 1):
            scores = {account: sum(simulate(place, level, [sheet], seed=f"{sample}:{seed}", shared=True,
                                            corruption=((0, health_scale(stage, args.corrupcao)),))["passed"] for seed in range(3))
                      for account, sheet in data[place].items()}
            totals.append(sum(scores.values()))
        print(f"  {pet.PLACES[place]['label']} ({level}) | {totals[0]} → {totals[1]} de {3 * len(ranks)}")
        final_scores.append(scores)

    tribes = tuple(ranks[i::3] for i in (2, 1, 0))

    def placement(accounts):
        scores = [s[a] for s, a in zip(final_scores, accounts, strict=True)]
        return (scores.count(3) if count == 5 else min(scores)), sum(scores)

    options = sorted(ranks) if count == 5 else ranks
    # Listar tantos candidatos quanto frentes basta: as outras frentes ocupam no máximo todos menos um.
    choices = [sorted(options, key=scores.get, reverse=True)[:count] for scores in final_scores]
    fitted = max((accounts for accounts in product(*choices) if len(set(accounts)) == count), key=placement)
    if count == 5:
        print(f"Frentes com defensores distintos aprovados nas três prévias finais: {placement(fitted)[0]}/{count}")
    if args.trocar:
        i, j = [n - 1 for n in args.trocar]
        fitted = list(fitted)
        fitted[i], fitted[j] = fitted[j], fitted[i]
    scenarios = (("Cinco contas", [[a] for a in fitted], False),) if count == 5 else (
        ("Veterano solo", [ranks[:1]] * 3, True),
        ("Todos juntos", [ranks] * 3, True),
        ("Três frentes", tribes, False),
        ("Três contas distribuídas pelo recorde", [t[:1] for t in tribes], False),
        ("Três contas distribuídas pela prévia", [[a] for a in fitted], False),
    )
    print("Levas vencidas e tentadas por mapa e hora da última vitória")
    for label, lineups, sequential in scenarios:
        result = run_event(simulate, petdefense.LEVEL_TIME, data, fronts, lineups, sequential,
                           waves=waves, deadline=deadline, step=args.corrupcao, exposures=exposures,
                           holds=args.segurar, pulse=0 if args.sem_pulso else CORRUPTION_PULSE)
        wins = sum(result.progress)
        print(f"  {label} | {result.progress} de {result.attempts} | {wins}/{total} | {result.last_win / 60:.1f} min")
        if drawn:
            print("  Ordem de purificação | " + " → ".join(pet.PLACES[place]["label"] for place in result.order))
            prize = ", ".join(f"{n} {REWARD_LABELS[key][n > 1]}" for key, n in chest(wins).items())
            print(f"  Baú por participante elegível se o chefão ficar em pé | {prize}")


if __name__ == "__main__":
    main()
