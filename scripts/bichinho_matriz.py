"""A matriz completa da arena: cada build em cada elemento contra cada build em cada elemento, e a personalidade (o dono,
11/12/2026: "antes você precisa garantir que a régua seja uma matriz completa, todos elementos de todos os tipos de build vs
todos elementos de todos tipos de builds e se a personalidade/rede neural influenciar em algo de forma relevante com todas as
personalidades que afetam também").

Até 11/12/2026 o triângulo era medido com os dois lados na maré, depois com os dois lados do mesmo elemento. Aqui entram
todas as combinações: as três builds (pela árvore, `arena_balance.tree_kit`: o arcano gasta os pontos que sobram no talento
do elemento) nos seis elementos e no sem elemento (a Estrela), contra todas, nos níveis da régua (`TREE_LEVELS`, com os itens
de cada faixa). Cada par de células tem as suas sementes.

As partes:
- `personalidade`: o que cada traço e a rede pesam na luta, cada um sozinho contra um gêmeo neutro (a mesma build, o mesmo
  elemento, o temperamento no meio e a rede sem nada aprendido). Na arena, a personalidade entra por três caminhos: o
  Valente bate mais forte e o Dorminhoco bate mais devagar (`petarena._fighter`, vezes a fase, `pet.will`); o temperamento
  (os seis traços, de 0,6 a 1,5) multiplica o que a rede sente; e o que a rede aprendeu (as ligações que levam a atacar, a
  guardar, a cercar e a recuar) muda o jeito que ela escolhe a cada jogada. As marcas da criação (o disciplinado, o mimado,
  o arisco, o sereno) e o teimoso não entram na luta da arena. Um traço "pesa" quando muda a vitória em mais de `RELEVANT`;
- `matriz`: as 21 células (3 builds × 7 elementos) contra as 21, em cada nível. Mostra o triângulo pela média de todas as
  combinações de elemento (e só os pares do mesmo elemento), a força de cada célula (a vitória média contra todas) e as
  células fora do lugar. Com `--persona TRAÇO`, os dois lados do par levam o traço no máximo de um lado de cada vez: a
  matriz das builds para cada personalidade que pesa;
- `jeitos`: cada jeito de personalidade (os mesmos da parte `personalidade`) em cada build, contra o neutro de cada build, nos
  sete elementos: o quanto cada personalidade muda cada lado do triângulo, ao lado do neutro;
- `reais` (com `--pets 72,163,12,...`): os bichinhos de verdade (o banco só para ler, com os itens vestidos), cada par em
  duelo (o desafio da arena, metade com os papéis trocados) e todos juntos na arena contínua (a rodada da Noite, com volta,
  `--ciclos`): os pontos por ciclo, a parte de cada um, os abates e o último em pé. É a régua de "quem perde com a mudança";
- `chefoes` (com `--pets`): os mesmos bichinhos de verdade contra os doze chefões (`petreunion.fight`, pela régua dos
  chefões, `bichinho_chefoes_habilidades.run`): no evento (nivelado, cada um sozinho) e na Reunião (as forças de verdade, a
  sala junta, com os irmãos de pé); o dano de cada um no chefão, na média das `--sementes`;
- `dominantes` (com `--ler ARQ`): o critério do dono sobre os números de uma rodada gravada, sem lutar de novo. A régua não
  pede que cada combinação fique de 60% a 80%: com o elemento a favor, uma build pende mais sobre a outra. O que não pode é a
  combinação que não perde de ninguém (ninguém a vence com mais de 55%) ou que vence por 75% ou mais a maioria das outras. A
  matriz também mostra isso a cada nível;
- `--grades`: as grades de elemento contra elemento de cada par de builds.

O resultado fica em JSON (`--saida`), para comparar o antes e o depois de uma mudança (a garra, um talento).

    uv run python scripts/bichinho_matriz.py personalidade --lutas 160
    uv run python scripts/bichinho_matriz.py matriz --lutas 40 --niveis 120,400 --saida /tmp/matriz.json
    uv run python scripts/bichinho_matriz.py matriz --lutas 40 --niveis 400 --mexe fresta_arcana.spell_pierce=0.2
"""

from __future__ import annotations

import argparse
import itertools
import json
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import arena_balance as AB  # noqa: E402

from cardline import pet, petbrain, petpower, pettalents  # noqa: E402

BUILDS = pettalents.BRANCHES
# `--treino natural`: cada arquétipo com o jeito de treinar dele (`arena_balance.BUILDS`): o tanque na vida e na defesa, o golpe
# na força, na velocidade ou na destreza, o arcano na inteligência. Com `igual` (o padrão), as seis forças iguais, e a régua
# compara só os talentos. A garra pelo relógio só aparece com `natural`: com as forças iguais, a velocidade já é a média
TRAININGS = {"igual": {b: ("equilibrado",) for b in BUILDS},
             "natural": {"tanque": ("tanque",), "golpe": ("forte", "veloz", "atirador"), "arcano": ("sabio",)}}
TRAINING = ["igual"]
ELEMENTS = tuple(pet.WHEEL) + ("neutro",)
SIDES = (("tanque", "golpe"), ("golpe", "arcano"), ("arcano", "tanque"))  # quem deve vencer quem
NEUTRAL = dict.fromkeys(petbrain.TRAITS, 1.0)  # o temperamento do meio (a personalidade zero em todos os traços)
RELEVANT = .06  # o quanto a vitória contra o gêmeo neutro precisa mudar para o traço pesar
# a combinação dominante (o dono, 11/12/2026: "não tem problema em ser um pouco mais pendente pra uma build em cima de outra,
# ainda mais quando o elemento é forte quanto a ele; não vai ser sempre 60-80%, não tem como ser flat porque temos muitas
# variáveis; o que não pode ter é uma combinação dominante que não perde de ninguém ou que massivamente ganha da maioria"):
# a que não perde de nenhuma (nenhuma a vence: a vitória dela fica acima de `LOSS` contra todas) ou a que vence por `BIG` ou
# mais de mais da metade das outras
LOSS, BIG = .45, .75
SPREAD = 2 * 100_000  # a distância entre as sementes de dois pares
# --garra: a de hoje (por golpe), `relogio` (a garra A, enchendo no tempo) ou `centro` (no golpe, cada golpe valendo o ritmo
# do centro ÷ o próprio); o experimento em `petarena.CLOCK` e `petdefense.CLOCK`
GARRAS = {"hoje": False, "golpe": False, "relogio": True, "centro": "golpe", "piso": "piso"}  # piso: o centro, e quem já solta um
# poder por golpe transforma a sobra inteira em força do poder (e não só `GARRA_OVER`)
CLOCK: list = [False]


def setup(changes: list[str], clock) -> None:
    """Em cada processo da bateria: o `--mexe` e a garra."""
    import bichinho_checklist as CL
    from cardline import petarena, petdefense
    CL.tweak(changes)
    petarena.CLOCK = petdefense.CLOCK = clock


def cell(build: str, element: str, level: int, gear: tuple, training: str | None = None) -> dict:
    """A spec de uma célula: o arquétipo pela árvore, o elemento e o jeito de treinar (o primeiro do arquétipo em `TRAINING`)."""
    training = training or TRAININGS[TRAINING[0]][build][0]
    return dict(level=level, gear=gear, build=training, **AB.tree_kit(build, level, element=element))


def kinds() -> list[tuple[str, str]]:
    """Os arquétipos com os jeitos de treinar de `--treino`: (o arquétipo, o treino)."""
    return [(b, t) for b in BUILDS for t in TRAININGS[TRAINING[0]][b]]


def label(build: str, training: str) -> str:
    return build if training == "equilibrado" or training == build else f"{build} {training}"


def probes() -> dict[str, dict]:
    """Os jeitos de personalidade, cada um sozinho: o traço no máximo e no mínimo, e a rede que aprendeu a puxar cada jogada
    (todas as ligações que levam a ela no máximo, `petbrain.LEARN_MAX`), e a rede que aprendeu ao acaso (como a régua)."""
    out = {}
    for trait in petbrain.TRAITS:
        out[f"{trait} alto"] = {"temper": NEUTRAL | {trait: 1.5}, "learned": {}}
        out[f"{trait} baixo"] = {"temper": NEUTRAL | {trait: .6}, "learned": {}}
    for move in petbrain.FIGHT:
        links = {f"{a}>{b}": petbrain.LEARN_MAX for a, b in petbrain.PLASTIC if b == move}
        out[f"rede: {move}"] = {"temper": NEUTRAL, "learned": links}
    out["rede ao acaso"] = {"temper": NEUTRAL, "learned": None, "mood": 1.0}
    return out


def _job(args):
    """Uma luta, com o temperamento de cada lado posto à mão (`temper`, pela semente) quando a spec pede."""
    specs, k = args
    table = {s["seed"]: s["temper"] for s in specs if s.get("temper")}
    real = petbrain.temperament
    petbrain.temperament = lambda seed: table.get(seed) or real(seed)
    try:
        clean = [{x: v for x, v in s.items() if x != "temper"} for s in specs]
        r = AB.fight(clean, k)
    finally:
        petbrain.temperament = real
    return r["winners"], r["closed"]


def duels(pool, games: list[tuple[dict, dict, int]], n: int) -> list[tuple[float, float]]:
    """Cada jogo (`a`, `b`, a semente de partida): `n` lutas de `a` contra `b`, metade com os papéis trocados, todas numa leva
    só (a bateria inteira de um nível nos processos ao mesmo tempo). Devolve a vitória de cada um em cada jogo (o que falta é
    a luta que fechou sem vencedor)."""
    jobs = []
    for a, b, base in games:
        for k in range(n):
            s = [dict(a, seed=base + 7 * k), dict(b, seed=base + 7 * k + 1)]
            jobs.append(((s[::-1] if k % 2 else s), k))
    results = list(pool.map(_job, jobs, chunksize=4))
    out = []
    for g in range(len(games)):
        wins = [0, 0]
        for k in range(n):
            winners, _ = results[g * n + k]
            first = 1 if k % 2 else 0
            wins[0] += first in winners
            wins[1] += (1 - first) in winners
        out.append((wins[0] / n, wins[1] / n))
    return out


def part_personalidade(pool, n: int, levels, out: dict) -> None:
    print("== a personalidade na arena: cada jeito sozinho contra um gêmeo neutro (a mesma build e o mesmo elemento, o maré;")
    print(f"   o temperamento no meio e a rede sem nada aprendido). A vitória do jeito; pesa (*) se passa de {RELEVANT:.0%} do empate")
    table = probes()
    for level, gear in levels:
        print(f"\n-- nível {level} ({n} lutas por par)")
        print(f"{'jeito':22} " + " ".join(f"{b:>8}" for b in BUILDS))
        games, keys = [], []
        for p, (name, probe) in enumerate(table.items()):
            for b, build in enumerate(BUILDS):
                me = cell(build, "mare", level, gear) | {"temper": probe["temper"]}
                if probe.get("learned") is not None:
                    me["learned"] = probe["learned"]
                if "mood" in probe:
                    me["mood"] = probe["mood"]
                twin = cell(build, "mare", level, gear) | {"temper": NEUTRAL, "learned": {}}
                games.append((me, twin, SPREAD * (1 + p * 10 + b) + level))
                keys.append((name, build))
        scores = {}
        for (name, build), (win, lose) in zip(keys, duels(pool, games, n)):
            scores[name, build] = win / (win + lose) if win + lose else .5
            out.setdefault("personalidade", {}).setdefault(str(level), {}).setdefault(name, {})[build] = round(scores[name, build], 3)
        for name in table:
            print(f"{name:22} " + " ".join(f"{scores[name, b]:7.0%}" + ("*" if abs(scores[name, b] - .5) > RELEVANT else " ") for b in BUILDS))


def dressed(spec: dict, probe: dict) -> dict:
    """A spec com o jeito: o temperamento, a rede aprendida (ou o acaso dela, `mood`)."""
    spec = spec | {"temper": probe["temper"]}
    if probe.get("learned") is not None:
        spec["learned"] = probe["learned"]
    if "mood" in probe:
        spec["mood"] = probe["mood"]
    return spec


def part_jeitos(pool, n: int, levels, out: dict) -> None:
    """Cada jeito de personalidade contra as três builds, nos sete elementos (os dois lados do mesmo): a vitória dele contra o
    neutro de cada build, ao lado da do neutro da mesma build. A diferença é o quanto o jeito muda cada lado do triângulo."""
    table = {"neutro": {"temper": NEUTRAL, "learned": {}}} | probes()
    print("== a personalidade contra as builds: cada jeito (linhas) na build da coluna, contra o neutro de cada build, nos sete")
    print(f"   elementos ({n} lutas em cada, os dois lados do mesmo elemento); entre parênteses, o quanto muda do neutro")
    for level, gear in levels:
        games, keys = [], []
        for p, (name, probe) in enumerate(table.items()):
            for x in BUILDS:
                for y in BUILDS:
                    for e, element in enumerate(ELEMENTS):
                        me = dressed(cell(x, element, level, gear), probe)
                        foe = dressed(cell(y, element, level, gear), table["neutro"])
                        games.append((me, foe, SPREAD * (1 + p * 100 + BUILDS.index(x) * 10 + BUILDS.index(y)) + e * 10_000 + level))
                        keys.append((name, x, y))
        acc: dict[tuple, list[float]] = {}
        for key, (w, l) in zip(keys, duels(pool, games, n)):
            acc.setdefault(key, []).append(w / (w + l) if w + l else .5)
        score = {k: statistics.mean(v) for k, v in acc.items()}
        out.setdefault("jeitos", {})[str(level)] = {f"{a}|{x}>{y}": round(v, 3) for (a, x, y), v in score.items()}
        print(f"\n-- nível {level}: " + "  ".join(f"{x[:3]}>{y[:3]}" for x in BUILDS for y in BUILDS))
        for name in table:
            cells = []
            for x in BUILDS:
                for y in BUILDS:
                    v, base = score[name, x, y], score["neutro", x, y]
                    cells.append(f"{v:4.0%}" + (f"({100 * (v - base):+3.0f})" if name != "neutro" else "     "))
            print(f"{name:20} " + " ".join(cells))


def dominant(win: dict[str, dict[str, float]]) -> list[str]:
    """As combinações dominantes de uma matriz (`win[a][b]`: quanto `a` vence `b`, sem o espelho): as que não perdem de
    ninguém e as que vencem por muito a maioria."""
    out = []
    for a, row in win.items():
        losses = [b for b, v in row.items() if v < LOSS]
        big = [b for b, v in row.items() if v >= BIG]
        if not losses:
            out.append(f"{a} não perde de ninguém (a pior: {min(row.values()):.0%})")
        elif len(big) > len(row) / 2:
            out.append(f"{a} vence por {BIG:.0%} ou mais {len(big)} das {len(row)}")
    return out


def real_pets(ids: list[int]) -> tuple[list[tuple], float]:
    """Os bichinhos de verdade de `ids` (vivos, acordados, com os itens vestidos), em dicionários (para os processos)."""
    import sqlite3
    con = sqlite3.connect(f"file:{Path.home() / 'cardline' / 'data' / 'cardline.db'}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    from cardline import petgear
    found = {}
    for r in con.execute(f"SELECT * FROM pets WHERE retired_at IS NULL AND id IN ({','.join('?' * len(ids))})", ids).fetchall():
        st = pet._open(r, now)  # também os da reserva: o golpe do 400 (#12) está lá
        if not st["dead"]:
            found[r["id"]] = (dict(r), dict(st, sleep_until=0.0, trip=None), [dict(i) for i in petgear.worn(con, r["id"])])
    return [found[i] for i in ids if i in found], now


def _real_duel(args):
    """Um desafio entre dois bichinhos de verdade (o primeiro desafia), como `arena_balance.fight`."""
    from cardline import petarena
    pair, k, now = args
    at = now + k * 3 * 3600
    fighters = [petarena.fighter(*x, at) for x in pair]
    side = petarena.pacts(fighters, k, (0, 1))
    winners, _ = petarena.brawl(fighters, side, at, k, petarena.TIME, last=True, hunt=True)
    return winners


def _real_round(args):
    """Uma rodada da arena contínua com todos (com volta), como `pet._round`: os pontos de cada um."""
    from cardline import petarena
    rows, c, now = args
    at = now + c * 3 * 3600
    fighters = [petarena.fighter(*x, at) for x in rows]
    salt = 900_000 + c
    side = petarena.pacts(fighters, salt, None)
    winners, replay = petarena.brawl(fighters, side, at, salt, limit=pet.ROUND_FIGHT, last=True, hunt=False, respawn=pet.RESPAWN)
    return petarena.score(replay, side, winners[0] if winners else None)


def part_reais(pool, n: int, ids: list[int], cycles: int, out: dict) -> None:
    rows, now = real_pets(ids)
    names = [f"#{r['id']}" for r, _, _ in rows]
    garra = {True: "o relógio", "golpe": "o ritmo do centro", "piso": "o ritmo do centro, a sobra do piso em força"}.get(CLOCK[0], "a de hoje")
    print(f"== os bichinhos de verdade ({', '.join(names)}), a garra: {garra}")
    pairs = list(itertools.combinations(range(len(rows)), 2))
    jobs = []
    for i, j in pairs:
        for k in range(n):
            jobs.append((((rows[j], rows[i]) if k % 2 else (rows[i], rows[j])), 7_000 + k, now))
    results = list(pool.map(_real_duel, jobs, chunksize=2))
    win = {}
    for p, (i, j) in enumerate(pairs):
        a = b = 0
        for k in range(n):
            winners = results[p * n + k]
            first = 1 if k % 2 else 0
            a += first in winners
            b += (1 - first) in winners
        win[i, j], win[j, i] = (a / (a + b), b / (a + b)) if a + b else (.5, .5)
    print(f"\n-- os duelos ({n} por par): a vitória da linha contra a coluna")
    print(" " * 8 + "".join(f"{x:>7}" for x in names) + "   a média")
    for i, x in enumerate(names):
        cells = [f"{win[i, j]:7.0%}" if i != j else "      —" for j in range(len(rows))]
        print(f"{x:8}" + "".join(cells) + f"   {statistics.mean(win[i, j] for j in range(len(rows)) if j != i):5.0%}")
    out.setdefault("reais", {})["duelos"] = {f"{names[i]}>{names[j]}": round(v, 3) for (i, j), v in win.items()}
    if cycles:
        acts = list(pool.map(_real_round, [(rows, c, now) for c in range(cycles)]))
        print(f"\n-- a arena contínua com todos ({cycles} ciclos, a rodada com volta)")
        print(f"{'bichinho':10} {'pontos/ciclo':>13} {'parte':>7} {'abates/ciclo':>13} {'último em pé':>13}")
        noite = {}
        for i, x in enumerate(names):
            pts = sum(a[i]["pontos"] for a in acts) / cycles
            part = statistics.mean(a[i]["pontos"] / (sum(y["pontos"] for y in a) or 1) for a in acts)
            kills = sum(a[i]["abate"] for a in acts) / cycles
            last = sum(a[i]["ultimo"] for a in acts)
            noite[x] = {"pontos": round(pts, 1), "parte": round(part, 3), "abates": round(kills, 2), "ultimo": last}
            print(f"{x:10} {pts:13.1f} {part:7.0%} {kills:13.1f} {last:13}")
        out["reais"]["arena"] = noite


def _boss_job(args):
    """Um chefão: o dano de cada bichinho de verdade, sozinho no evento (nivelado) e junto na Reunião (de verdade)."""
    import bichinho_chefoes_habilidades as H
    from cardline import petreunion as R
    place, rows, now, seeds = args
    out = {}
    for ctx, level in (("evento", True), ("reuniao", False)):
        pets = [R.brawler(r, st, it, now, place, level) | {"awake": True, "auto_k": 0} for r, st, it in rows]
        if ctx == "evento":
            out[ctx] = [H.run(place, ctx, pets, (i,), seeds)[0][0] for i in range(len(pets))]
        else:
            out[ctx] = H.run(place, ctx, pets, tuple(range(len(pets))), seeds)[0]
    return place, out


def part_chefoes(pool, ids: list[int], seeds: int, out: dict) -> None:
    from cardline import petdefense as D
    from cardline import petreunion as R
    rows, now = real_pets(ids)
    names = [f"#{r['id']}" for r, _, _ in rows]
    places = [x for x in D.BOSSES if x in R.ROLE_OF]
    garra = {True: "o relógio", "golpe": "o ritmo do centro", "piso": "o ritmo do centro, a sobra do piso em força"}.get(CLOCK[0], "a de hoje")
    print(f"== os bichinhos de verdade contra os {len(places)} chefões ({seeds} sementes), a garra: {garra}")
    res = dict(pool.map(_boss_job, [(x, rows, now, seeds) for x in places]))
    out["chefoes"] = {ctx: {x: {n: round(v, 1) for n, v in zip(names, res[x][ctx])} for x in places} for ctx in ("evento", "reuniao")}
    for ctx, title in (("evento", "o evento (nivelado, cada um sozinho)"), ("reuniao", "a Reunião (de verdade, a sala junta)")):
        print(f"\n-- {title}: o dano no chefão")
        print(f"{'chefão':12}" + "".join(f"{x:>10}" for x in names))
        for x in places:
            print(f"{x:12}" + "".join(f"{v:10.0f}" for v in res[x][ctx]))


def part_dominantes(path: str) -> None:
    """O critério do dono sobre os números já gravados (`--saida` de uma rodada anterior): as combinações da matriz e os
    jeitos de personalidade que não perdem de nenhuma build."""
    data = json.loads(Path(path).read_text())
    print(f"== as combinações dominantes em {path} ({data.get('quando')}, {data.get('balance')})")
    for level, cells in data.get("matriz", {}).items():
        win: dict[str, dict[str, float]] = {}
        for key, v in cells.items():
            a, b = key.split(">")
            if a != b:
                win.setdefault(a, {})[b] = v
        found = dominant(win)
        print(f"   nível {level}: " + ("; ".join(found) if found else "nenhuma"))
    for level, cells in data.get("jeitos", {}).items():
        win = {}
        for key, v in cells.items():
            name, pair = key.split("|")
            x, y = pair.split(">")
            win.setdefault(f"{x} {name}", {})[y] = v
        found = [f for f in dominant(win) if "não perde" in f]
        builds = sorted({f.split()[0] for f in found})
        print(f"   os jeitos no nível {level}: " + (f"não perdem de nenhuma build: {', '.join(builds)} "
                                                  f"({len(found)} de {len(win)} jeitos)" if found else "nenhum sem derrota"))


def part_matriz(pool, n: int, levels, out: dict, persona: str | None, grids: bool) -> None:
    groups = [label(b, t) for b, t in kinds()]
    spec_of = {label(b, t): (b, t) for b, t in kinds()}
    cells = [(g, e) for g in groups for e in ELEMENTS]
    pairs = list(itertools.combinations_with_replacement(range(len(cells)), 2))
    title = f", com o {persona} no máximo no primeiro de cada par (e o gêmeo neutro do outro lado)" if persona else ""
    print(f"== a matriz da arena: {len(cells)} células ({len(groups)} builds × {len(ELEMENTS)} elementos; o treino {TRAINING[0]}), "
          f"{len(pairs)} pares, {n} lutas cada{title}" + {True: " — a garra pelo relógio", "golpe": " — a garra no ritmo do centro", "piso": " — o ritmo do centro, a sobra do piso em força"}.get(CLOCK[0], ""))
    hot = NEUTRAL | {persona: 1.5} if persona else None
    for level, gear in levels:
        t0 = time.time()
        win: dict[tuple[int, int], float] = {}
        games = []
        for p, (i, j) in enumerate(pairs):
            (ga, ea), (gb, eb) = cells[i], cells[j]
            a = cell(spec_of[ga][0], ea, level, gear, spec_of[ga][1])
            b = cell(spec_of[gb][0], eb, level, gear, spec_of[gb][1])
            if persona:
                a |= {"temper": hot, "learned": {}}
                b |= {"temper": NEUTRAL, "learned": {}}
            games.append((a, b, SPREAD * (p + 1) + level))
        for (i, j), (x, y) in zip(pairs, duels(pool, games, n)):
            done = x + y or 1.0
            win[i, j], win[j, i] = x / done, y / done
            if i == j and not persona:
                win[i, j] = .5
        key = f"{level}" + (f":{persona}" if persona else "")
        out.setdefault("matriz", {})[key] = {f"{cells[i][0]}/{cells[i][1]}>{cells[j][0]}/{cells[j][1]}": round(v, 3) for (i, j), v in win.items()}
        print(f"\n-- nível {level} (itens {gear[0]} {gear[1]}; {time.time() - t0:.0f} s)")
        idx = {c: k for k, c in enumerate(cells)}
        for bx, by in SIDES:
            for x in [g for g in groups if spec_of[g][0] == bx]:
                for y in [g for g in groups if spec_of[g][0] == by]:
                    every = [win[idx[x, ex], idx[y, ey]] for ex in ELEMENTS for ey in ELEMENTS]
                    same = [win[idx[x, e], idx[y, e]] for e in ELEMENTS]
                    print(f"   {x} > {y}: {statistics.mean(every):4.0%} em todas as {len(every)} combinações de elemento "
                          f"(de {min(every):.0%} a {max(every):.0%}); {statistics.mean(same):4.0%} com o mesmo elemento")
        print(f"   a força de cada célula (a vitória média contra as {len(cells)}):")
        force = {c: statistics.mean(win[idx[c], j] for j in range(len(cells))) for c in cells}
        for g in groups:
            print(f"     {g:16} " + "  ".join(f"{e} {force[g, e]:.0%}" for e in ELEMENTS))
        found = dominant({f"{a}/{ea}": {f"{b}/{eb}": win[idx[a, ea], idx[b, eb]] for b, eb in cells if (b, eb) != (a, ea)}
                          for a, ea in cells})
        print("   as combinações dominantes (não perdem de ninguém, ou vencem por muito a maioria): " + ("; ".join(found) or "nenhuma"))
        flips = [(x, ex, y, ey, win[idx[x, ex], idx[y, ey]]) for bx, by in SIDES for x in groups if spec_of[x][0] == bx
                 for y in groups if spec_of[y][0] == by for ex in ELEMENTS for ey in ELEMENTS if win[idx[x, ex], idx[y, ey]] < .35]
        if flips:
            flips.sort(key=lambda f: f[4])
            print(f"   o triângulo virado (quem devia vencer vence menos de 35%): {len(flips)}")
            print("     " + "; ".join(f"{x}/{ex} > {y}/{ey} {w:.0%}" for x, ex, y, ey, w in flips[:12]) + (" ..." if len(flips) > 12 else ""))
        if grids:
            for x in groups:
                for y in groups:
                    print(f"   {x} (linhas) contra {y} (colunas): " + " ".join(f"{e[:4]:>5}" for e in ELEMENTS))
                    for ex in ELEMENTS:
                        print(f"   {ex:>26} " + " ".join(f"{win[idx[x, ex], idx[y, ey]]:5.0%}" for ey in ELEMENTS))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("parts", nargs="*", default=["personalidade", "matriz"])
    p.add_argument("--lutas", type=int, default=40, help="as lutas de cada par (metade com os papéis trocados)")
    p.add_argument("--procs", type=int, default=14)
    p.add_argument("--niveis", default="60,120,200,400", help="as faixas, separadas por vírgula")
    p.add_argument("--mexe", action="append", default=[], help="TALENTO.CAMPO=VALOR: o efeito do talento só nesta rodada")
    p.add_argument("--persona", choices=list(petbrain.TRAITS), help="na matriz: o traço no máximo no primeiro de cada par")
    p.add_argument("--grades", action="store_true", help="as grades de elemento contra elemento de cada par de builds")
    p.add_argument("--saida", help="o JSON com todos os números")
    p.add_argument("--ler", help="na parte `dominantes`: o JSON de uma rodada anterior")
    p.add_argument("--pets", default="72,163,105,12,178,114", help="na parte `reais`: os bichinhos de verdade, pelo número")
    p.add_argument("--ciclos", type=int, default=30, help="na parte `reais`: as rodadas da arena contínua com todos")
    p.add_argument("--sementes", type=int, default=4, help="na parte `chefoes`: as lutas de cada bichinho com cada chefão")
    p.add_argument("--treino", choices=list(TRAININGS), default="igual", help="as forças: iguais (só os talentos) ou o treino de cada arquétipo")
    p.add_argument("--garra", choices=list(GARRAS), default="hoje", help="a garra: a de hoje, o relógio (no tempo) ou o centro (no golpe, no ritmo do centro)")
    a = p.parse_args()
    wanted = {int(x) for x in a.niveis.split(",") if x}
    levels = [x for x in AB.TREE_LEVELS if x[0] in wanted]
    TRAINING[0], CLOCK[0] = a.treino, GARRAS[a.garra]
    out: dict = {"quando": time.strftime("%Y-%m-%d %H:%M"), "lutas": a.lutas, "mexe": a.mexe, "balance": None,
                 "treino": a.treino, "garra": a.garra}
    from cardline import petmetrics
    out["balance"] = petmetrics.BALANCE
    setup(a.mexe, CLOCK[0])
    with ProcessPoolExecutor(a.procs, initializer=setup, initargs=(a.mexe, CLOCK[0])) as pool:
        if "personalidade" in a.parts:
            part_personalidade(pool, a.lutas, levels, out)
        if "reais" in a.parts:
            part_reais(pool, a.lutas, [int(x) for x in a.pets.split(",")], a.ciclos, out)
        if "chefoes" in a.parts:
            part_chefoes(pool, [int(x) for x in a.pets.split(",")], a.sementes, out)
        if "dominantes" in a.parts:
            part_dominantes(a.ler)
        if "jeitos" in a.parts:
            part_jeitos(pool, a.lutas, levels, out)
        if "matriz" in a.parts:
            part_matriz(pool, a.lutas, levels, out, a.persona, a.grades)
    if a.saida:
        Path(a.saida).write_text(json.dumps(out, ensure_ascii=False))
        print(f"\nos números: {a.saida}")


if __name__ == "__main__":
    main()
