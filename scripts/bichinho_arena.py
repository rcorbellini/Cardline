"""A arena como lugar de deixar o bichinho (a sugestão #11 da caixa: docs/bichinho-sugestoes/11-arena.md).

Lê o banco só para ler (`mode=ro`) e mede, sem mexer no jogo:
- **o uso:** onde estão os ativos agora, as rodadas sozinhas guardadas (as sem título pago somem depois de um dia), os
  desafios por dia e por conta, e os pontos de cada semana na liga, pela regra de hoje (`petleague`);
- **a hora na arena contra a hora na defesa e no ofício:** o que uma hora de cada uma rende para cada conta (a subida da
  defesa no ritmo dos últimos dias, como em `bichinho_expedicoes.py`; o ofício do morador por `petranch.JOBS`; a arena,
  pela regra de hoje: nada além do título, da alegria e de 1 ponto na liga por dia);
- **quem venceria as rodadas:** as rodadas de verdade (`petarena.brawl`, sem alvo, até sobrar um, com as alianças) entre
  os bichinhos das contas, em cada cenário (`SCENES`): só os ativos, com o equipamento; os ativos e o melhor morador de
  cada conta; e só os moradores (sem equipamento, como na expedição). Mostra a parte dos títulos de cada um e quantos
  títulos isso dá num dia inteiro de rodadas (uma a cada `pet.ROUND_EVERY`).
- **a liga em cada regra (`RULES`):** quantos pontos da liga a rodada daria por semana, e a divisão de quem só deixa o
  bichinho na arena.

O modelo: a rodada sai com todos acordados o tempo todo (o sono tira umas 8 horas por dia de quem é ativo); a semente da
rodada é sorteada; a personalidade e os laços são os de hoje. A rede não aprende entre as rodadas simuladas.

    uv run python scripts/bichinho_arena.py              # data/cardline.db, 120 rodadas por cenário
    uv run python scripts/bichinho_arena.py --rodadas 300
    uv run python scripts/bichinho_arena.py caminho/do.db
    uv run python scripts/bichinho_arena.py --itens       # o morador vestido: o guardião e as rodadas (a segunda rodada)
    uv run python scripts/bichinho_arena.py --pontos      # a arena contínua: os pontos por abate, ajuda, time e último vivo
"""

from __future__ import annotations

import json
import sqlite3
import statistics
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from cardline import pet, petarena, petgear, petleague, petranch  # noqa: E402
import bichinho_expedicoes as be  # noqa: E402  (a subida da defesa: o mesmo modelo da sugestão #1)

DAY_ROUNDS = 24 * 3600 / pet.ROUND_EVERY  # rodadas por dia, com alguém para lutar o tempo todo
AWAKE = 16 / 24  # a parte do dia acordado (dormindo, ele não entra na rodada)
# as regras da liga para a rodada: os títulos do dia que valem ponto (hoje, só o primeiro)
RULES = {
    "hoje (o 1º título do dia)": (1,),
    "a escada (1º, 10º e 30º títulos)": (1, 10, 30),
}


def usage(con: sqlite3.Connection) -> None:
    print("Onde estão os ativos agora:")
    for r in con.execute(f"SELECT user_id, name, place, state FROM pets WHERE {pet.LIVE} ORDER BY user_id"):
        st = json.loads(r["state"])
        print(f"  conta {r['user_id']:>3}: nível {pet.level_of(st.get('xp', 0)):>3}, em {r['place']}")
    n_res = con.execute("SELECT COUNT(*) FROM pets WHERE retired_at IS NULL AND stash IS NOT NULL"
                        " AND json_extract(state, '$.job') IS NOT NULL").fetchone()[0]
    print(f"  moradores no rancho: {n_res}")
    rounds = con.execute("SELECT substr(at, 1, 10) d, COUNT(*) n, SUM(json_extract(log, '$.paid')) p,"
                         " GROUP_CONCAT(DISTINCT json_extract(log, '$.users')) u FROM pet_battles WHERE winner = 'r' GROUP BY d").fetchall()
    print("\nAs rodadas sozinhas guardadas (as sem título pago somem depois de um dia, na rodada seguinte):")
    for r in rounds:
        print(f"  {r['d']}: {r['n']} rodadas, {r['p']} pagas, contas {r['u']}")
    print("\nOs desafios por dia (quem desafia):")
    for r in con.execute("SELECT substr(at, 1, 10) d, COUNT(*) n, COUNT(DISTINCT a_user) u FROM pet_battles WHERE winner != 'r'"
                         " GROUP BY d ORDER BY d DESC LIMIT 8"):
        print(f"  {r['d']}: {r['n']} desafios, {r['u']} contas")
    weeks: dict[str, Counter] = defaultdict(Counter)
    first = con.execute("SELECT MIN(at) FROM pet_battles").fetchone()[0]
    if first:
        t = datetime.fromisoformat(first).timestamp()
        end = time.time()
        while t < end + 7 * 86400:
            s, e = petleague.bounds(t)
            pts = petleague.points(con, s, e)
            if pts:
                weeks[petleague.week(s)] = Counter({u: v["points"] for u, v in pts.items()})
            t = e + 1
    print("\nOs pontos da liga por semana (a regra de hoje; a liga paga desde a semana de 23/11):")
    for w, pts in sorted(weeks.items()):
        line = ", ".join(f"conta {u}: {p} ({(petleague.division(p) or ('', 'nenhuma'))[1]})" for u, p in pts.most_common())
        print(f"  {w}: {line}")


def per_hour(con: sqlite3.Connection) -> None:
    print("\nO que uma hora rende (a defesa no ritmo dos últimos dias; o ofício de um morador; a arena pela regra de hoje):")
    print(f"  {'':<10} {'defesa: níveis':>14} {'pó':>5} {'cápsulas':>8} {'pedra':>6}   {'arena':<44}")
    for r in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY user_id"):
        st = json.loads(r["state"])
        level = pet.level_of(st.get("xp", 0))
        rate = be.climb_rate(con, r["user_id"])
        c = be.climb(1.0, rate, level)
        print(f"  conta {r['user_id']:>3} {c['levels']:>14.3f} {c['po']:>5.1f} {c['capsules']:>8.2f} {c['stone']:>6.3f}"
              f"   0 de experiência, 0 de pó; o título (+3 de alegria), 1 ponto por dia")
    print("  o ofício de um morador, por hora: " + "; ".join(
        f"{name} {amount / 24:.2f} {key}" for name, (key, amount), _ in petranch.JOBS.values()))


def _fighters(con: sqlite3.Connection, now: float) -> tuple[dict, dict]:
    """Os ativos (com o equipamento) e o morador mais forte de cada conta (sem equipamento, como na expedição)."""
    actives, residents = {}, {}
    for r in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY user_id"):
        st = pet._open(r, now)
        if pet.level_of(st["xp"]) >= 5:
            actives[r["user_id"]] = (r, st, petgear.worn(con, r["id"]))
    for r in con.execute("SELECT * FROM pets WHERE retired_at IS NULL AND stash IS NOT NULL AND json_extract(state, '$.job') IS NOT NULL"
                         " ORDER BY user_id, id"):
        st = json.loads(r["state"])
        st.setdefault("element2", None)
        f = petarena.fighter(r, st, [], now)
        power = f["hp_max"] * f["dmg"] * f["rate"]
        if r["user_id"] not in residents or power > residents[r["user_id"]][3]:
            residents[r["user_id"]] = (r, st, [], power)
    return actives, {u: v[:3] for u, v in residents.items()}


def simulate(people: list[tuple], n: int, now: float) -> tuple[Counter, list[float]]:
    wins: Counter = Counter()
    secs = []
    for k in range(n):
        fs = [petarena.fighter(r, json.loads(json.dumps(st)), items, now) for r, st, items in people]
        side = petarena.pacts(fs, 10_000 + k, None)
        winners, replay = petarena.brawl(fs, side, now, 10_000 + k, last=True, hunt=False)
        wins[winners[0]] += 1
        secs.append(max((d[0] for d in replay["downs"]), default=0.0))
    return wins, secs


def rounds_report(con: sqlite3.Connection, n: int) -> None:
    now = time.time()
    actives, residents = _fighters(con, now)
    scenes = {
        "só os ativos (com o equipamento)": [(u, "ativo", actives[u]) for u in sorted(actives)],
        "os ativos e o melhor morador de cada conta": [(u, "ativo", actives[u]) for u in sorted(actives)]
        + [(u, "morador", residents[u]) for u in sorted(residents)],
        "só os moradores (sem equipamento)": [(u, "morador", residents[u]) for u in sorted(residents)],
    }
    pairs = sorted(actives)
    for i, a in enumerate(pairs):  # os ativos dois a dois: o que acontece quando só duas contas deixam o bichinho lá
        for b in pairs[i + 1:]:
            scenes[f"ativos, conta {a} contra conta {b}"] = [(a, "ativo", actives[a]), (b, "ativo", actives[b])]
    print(f"\nQuem venceria as rodadas ({n} por cenário; os títulos por dia contam {DAY_ROUNDS * AWAKE:.0f} rodadas acordado):")
    for label, group in scenes.items():
        if len(group) < 2:
            continue
        wins, secs = simulate([p for _, _, p in group], n, now)
        print(f"  {label} (a rodada leva {statistics.median(secs):.0f} s na mediana):")
        for i, (u, kind, (r, st, _)) in enumerate(group):
            share = wins[i] / n
            day = share * DAY_ROUNDS * AWAKE
            print(f"    conta {u:>3} {kind:<8} {r['name']:<12} nível {pet.level_of(st['xp']):>3} {r['element']:<7}"
                  f" títulos {share:>6.1%}  por dia {day:>6.1f}")
        print("    os pontos por semana em cada regra: " + "; ".join(
            f"{name}: " + ", ".join(f"conta {u} {7 * sum(1 for t in rule if wins[i] / n * DAY_ROUNDS * AWAKE >= t * .999)}"
                                    for i, (u, _, _) in enumerate(group))
            for name, rule in RULES.items()))


def dress(con: sqlite3.Connection, user_id: int, residents: list) -> dict[int, list]:
    """Os itens que cada morador vestiria (a decisão do dono, 23/11/2026: "com itens você é obrigado a farmar item pra
    todos"): do baú, só os que ninguém veste, um de cada tipo por morador, o melhor primeiro para o morador mais alto."""
    free = con.execute("SELECT * FROM pet_gear WHERE user_id = ? AND pet_id IS NULL", (user_id,)).fetchall()
    out: dict[int, list] = {}
    for r, st in sorted(residents, key=lambda p: -p[1].get("xp", 0)):
        mine = []
        for kind in list(petgear.KINDS) + [petgear.RELIC]:
            pick = max((g for g in free if g["kind"] == kind), key=lambda g: petgear._one_power(g, r["element"]), default=None)
            if pick is not None:
                mine.append(pick)
                free.remove(pick)
        out[r["id"]] = mine
    return out


def gear_report(con: sqlite3.Connection, n: int) -> None:
    """O morador com os itens: o dano por segundo (o que o guardião da expedição mede), as salas que o guardião de hoje
    seguraria, e as rodadas da Arena entre os moradores vestidos (e com os ativos)."""
    import math
    now = time.time()
    by_user: dict[int, list] = defaultdict(list)
    for r in con.execute("SELECT * FROM pets WHERE retired_at IS NULL AND stash IS NOT NULL AND json_extract(state, '$.job') IS NOT NULL"
                         " ORDER BY user_id, id"):
        st = json.loads(r["state"])
        st.setdefault("element2", None)
        by_user[r["user_id"]].append((r, st))
    print("\nO morador com os itens do baú (os que ninguém veste, um de cada tipo; o guardião de hoje: Ruínas 14, Ilha 28):")
    print(f"  {'':<26} {'nível':>5} {'itens':>5} {'nível médio':>11} {'dano/s nu':>9} {'vestido':>8} {'salas nu':>8} {'vestido':>8}")
    dressed: dict[int, list] = {}
    for uid, people in by_user.items():
        items = dress(con, uid, people)
        for r, st in people:
            gear = items.get(r["id"], [])
            f0 = petarena.fighter(r, st, [], now)
            f1 = petarena.fighter(r, st, gear, now)
            rooms = []
            for f in (f0, f1):
                hit = f["dmg"] * f["rate"]
                rooms.append(", ".join(str(max(1, min(pet.GUARD_MAX, math.ceil(g["hold"] / max(1e-6, hit * pet.GUARD_EDGE[pet.edge(r["element"], g["element"])])))))
                                       for g in pet.TRIP_GUARD.values()))
            lv = statistics.mean(g["level"] for g in gear) if gear else 0
            print(f"  conta {uid:>3} {r['name']:<16} {pet.level_of(st['xp']):>5} {len(gear):>5} {lv:>11.0f}"
                  f" {f0['dmg'] * f0['rate']:>9.1f} {f1['dmg'] * f1['rate']:>8.0f} {rooms[0]:>8} {rooms[1]:>8}")
            dressed[r["id"]] = gear
    actives, _ = _fighters(con, now)
    best = {}
    for uid, people in by_user.items():
        r, st = max(people, key=lambda p: petarena.fighter(p[0], p[1], dressed[p[0]["id"]], now)["dmg"])
        best[uid] = (r, st, dressed[r["id"]])
    scenes = {"só os moradores vestidos (o melhor de cada conta)": [(u, "morador", best[u]) for u in sorted(best)],
              "os ativos e os moradores vestidos": [(u, "ativo", actives[u]) for u in sorted(actives)]
              + [(u, "morador", best[u]) for u in sorted(best)]}
    for label, group in scenes.items():
        wins, secs = simulate([p for _, _, p in group], n, now)
        print(f"  {label} (a rodada leva {statistics.median(secs):.0f} s na mediana):")
        for i, (u, kind, (r, st, _)) in enumerate(group):
            print(f"    conta {u:>3} {kind:<8} {r['name']:<12} nível {pet.level_of(st['xp']):>3} títulos {wins[i] / n:>6.1%}")


# a arena contínua (a ideia do dono, 23/11/2026: "matou um é ponto, ajudou é ponto, tava no time de quem matou é ponto,
# foi o último a ficar vivo mais ponto"): os pesos de cada ação, medidos nas rodadas de hoje (sem a volta de quem cai)
POINTS = {"abate": 3, "ajuda": 2, "time": 1, "ultimo": 3}
HELP_WINDOW = 10.0  # quem bateu no que caiu nos últimos tantos segundos ajudou


def score(replay: dict, side: list[int], champ: int) -> list[Counter]:
    """As ações de cada um numa luta: quem derrubou (o último golpe antes da queda), quem ajudou (bateu nele na janela), quem
    estava na aliança de quem derrubou, e o último em pé."""
    out = [Counter() for _ in side]
    for t, down in replay["downs"]:
        hits = [s for s in replay["shots"] if s[2] == down and s[1] >= 0 and s[1] != down and s[3] > 0 and s[0] <= t]
        if not hits:
            continue
        killer = hits[-1][1]
        out[killer]["abate"] += 1
        for who in {s[1] for s in hits if s[0] >= t - HELP_WINDOW and s[1] != killer}:
            out[who]["ajuda"] += 1
        for j, sd in enumerate(side):
            if j not in (killer, down) and sd == side[killer] and side.count(sd) > 1:
                out[j]["time"] += 1
    out[champ]["ultimo"] += 1
    return out


def points_report(con: sqlite3.Connection, n: int) -> None:
    now = time.time()
    actives, residents = _fighters(con, now)
    by_user: dict[int, list] = defaultdict(list)
    for r in con.execute("SELECT * FROM pets WHERE retired_at IS NULL AND stash IS NOT NULL AND json_extract(state, '$.job') IS NOT NULL"
                         " ORDER BY user_id, id"):
        st = json.loads(r["state"])
        st.setdefault("element2", None)
        by_user[r["user_id"]].append((r, st))
    dressed = {}
    for uid, people in by_user.items():
        items = dress(con, uid, people)
        r, st = max(people, key=lambda p: petarena.fighter(p[0], p[1], items[p[0]["id"]], now)["dmg"])
        dressed[uid] = (r, st, items[r["id"]])
    scenes = {"os 4 ativos": [(u, "ativo", actives[u]) for u in sorted(actives)],
              "os moradores vestidos (um por conta)": [(u, "morador", dressed[u]) for u in sorted(dressed)],
              "um por conta: os ativos 37 e 20, os moradores vestidos 1 e 5": [(37, "ativo", actives[37]), (20, "ativo", actives[20]),
                                                                              (1, "morador", dressed[1]), (5, "morador", dressed[5])]}
    print(f"\nOs pontos da arena contínua por ação ({n} lutas por cenário; pesos {POINTS}; a ajuda: {HELP_WINDOW:.0f} s):")
    for label, group in scenes.items():
        if any(p is None for _, _, p in group):
            continue
        total = [Counter() for _ in group]
        for k in range(n):
            fs = [petarena.fighter(r, json.loads(json.dumps(st)), items, now) for _, _, (r, st, items) in group]
            side = petarena.pacts(fs, 20_000 + k, None)
            winners, replay = petarena.brawl(fs, side, now, 20_000 + k, last=True, hunt=False)
            for i, c in enumerate(score(replay, side, winners[0])):
                total[i] += c
        pts = [sum(POINTS[a] * v for a, v in c.items()) for c in total]
        print(f"  {label}:")
        for i, (u, kind, (r, st, _)) in enumerate(group):
            c = total[i]
            print(f"    conta {u:>3} {kind:<8} {r['name']:<10} nível {pet.level_of(st['xp']):>3}  abates {c['abate'] / n:>4.2f}"
                  f"  ajudas {c['ajuda'] / n:>4.2f}  time {c['time'] / n:>4.2f}  último {c['ultimo'] / n:>4.2f}"
                  f"  pontos por luta {pts[i] / n:>5.2f}  ({pts[i] / max(1, sum(pts)):.0%})")


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    n = 120
    if "--rodadas" in sys.argv:
        n = int(sys.argv[sys.argv.index("--rodadas") + 1])
        args = [a for a in args if a != str(n)]
    path = args[0] if args else "data/cardline.db"
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    if "--itens" in sys.argv:
        gear_report(con, n)
        return
    if "--pontos" in sys.argv:
        points_report(con, n)
        return
    usage(con)
    per_hour(con)
    rounds_report(con, n)


if __name__ == "__main__":
    main()
