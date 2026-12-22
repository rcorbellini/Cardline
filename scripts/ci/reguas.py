"""As réguas do jogo na esteira: as builds contra a defesa, o covil, os chefões e a Grande Ruptura, a main contra o PR.

    uv run python scripts/ci/reguas.py comparar defesa --base origin/main    # a main de antes e o PR, lado a lado
    uv run python scripts/ci/reguas.py medir chefoes --codigo PASTA --saida X.json   # só mede, no código de PASTA

O pedido do dono (19/12/2026): "precisamos de todos os números se vamos fazer inner source". Cada régua é um check do PR, e
o resumo mostra a tabela inteira, com "main → PR" onde o número mudou. Elas só informam (não travam o merge): o equilíbrio
passa pela aprovação do dono na fotografia dos números (`tests/numeros/`).

As builds são as da régua da arena (`scripts/arena_balance.py`): o tanque, o golpe e o arcano pela árvore de talentos, nas
faixas de `TREE_LEVELS` (o nível 60 com 280 épicos, o 120 com 900 épicos, o 200 com 800 lendários e o 400 com 1960
lendários), cada uma no elemento dela (`ELEMENT`). As sementes são fixas: a mesma pasta dá o mesmo número.

- `defesa`: o muro (o primeiro nível que a build não passa sozinha, `petdefense.simulate`) em cada lugar;
- `covil`: em cada chefão, a beira (o grau mais alto que a build derruba sozinha na hora do chamado, com o nível de defesa que
  o grau vale) e, nela, as rodadas até a queda e as quedas por rodada;
- `chefoes`: cada chefão no evento (nivelado: o dano de cada build sozinha numa rodada, o dano do trio, que é a força dele, e
  as quedas por hora), na Reunião com os irmãos de pé e na fúria (os dois irmãos caídos), pela régua dos chefões
  (`scripts/bichinho_chefoes_habilidades.py`, a sala de nível 60);
- `alvos`: o jeito de cada chefão (`scripts/bichinho_chefoes_alvos.py`, a régua de `scripts/bichinho_chefoes_habilidades.py
  --conferir`) com o bichinho da árvore de verdade nos níveis 60, 120 e 400: cada alvo com a medida, o limite e o sinal (passa,
  a exceção da Fúria do golpe, o ponto aberto ou não passa), e o total de cada chefão em cada nível. 8 sementes, como o teste;
  a terça, a manhã de 09/12 e as salas da semana leem o banco de produção e ficam de fora (21/12/2026, o dono: "precisa pôr
  nos checks da pipeline");
- `ruptura`: o muro de cada build em cada frente da Grande Ruptura com a reação da corrupção daquela frente
  (`petrupture.REACTIONS`) e sem ela.

A medida roda num processo com o código da pasta (`--codigo`): a régua é a do PR, e o código medido é o da pasta. Se a main
de antes não tiver o que a régua usa, o resumo mostra só o PR.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import statistics
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ELEMENT = {"tanque": "rocha", "golpe": "brasa", "arcano": "mare"}
BUILDS = tuple(ELEMENT)
TOP = 5000  # o nível mais alto que a busca do muro experimenta
TIER_TOP = 1000  # o grau mais alto que a busca da beira experimenta
WHAT = {
    "defesa": "O muro de cada build sozinha em cada lugar: o primeiro nível da defesa que ela não passa.",
    "covil": "Em cada chefão do covil, o grau mais alto que a build derruba sozinha na hora do chamado (e o nível de defesa que "
             "o grau vale), as rodadas até a queda nesse grau e as quedas por rodada.",
    "chefoes": "O dano de cada build numa rodada contra o chefão (tanque, golpe e arcano do nível 60, itens épicos), o dano do "
               "trio (quanto maior, mais rápido ele cai) e as quedas por hora do trio. No evento ele luta sozinho e nivelado; na "
               "Reunião, com os irmãos de pé; na fúria, com os dois irmãos caídos.",
    "alvos": "O jeito de cada chefão nos níveis 60, 120 e 400 (o bichinho da árvore de talentos de verdade de cada nível, o "
             "tanque, o golpe e o arcano): cada alvo da ficha (`scripts/bichinho_chefoes_alvos.py`) com a medida de agora, o limite e "
             "o sinal: ✓ passa, ≈ a exceção aceita pelo dono (a Fúria do golpe e as que ele aceitou em 21/12/2026), ○ um ponto aberto da ficha, ✗ não "
             "passa. A linha \"no total\" de cada chefão conta os quatro.",
    "ruptura": "O muro de cada build em cada frente da Grande Ruptura com a reação da corrupção daquela frente, e sem ela entre "
               "parênteses.",
    "economia": "Uma semana de uma conta de referência por faixa (o golpe na brasa, pela árvore, com os itens da faixa) no laço "
                "do jogo, num banco de teste, com as ações do jogo, jogando como quem joga: a defesa da Praça a partir do muro, a "
                "ração e o carinho de hora em hora, três moradores no rancho (o ofício e as expedições: a Trilha e as Ruínas de "
                "dia, a Ilha de noite), as barracas no nível mais alto que o bichinho deixa, a feira quando precisa (o remédio, a "
                "comida do covil e a rara da quitanda), um chamado do covil por dia, três treinos e um giro por dia (com o "
                "energético que caiu, se faltar pique), a Noite da Arena de sábado com cinco contas na sala, e a Reunião e o "
                "chefão de evento quando caem na Praça. A sorte é fixa: a main e o PR jogam a mesma semana. O que entra, sai e "
                "sobra de cada recurso por dia (a média) e na semana, de onde vem e para onde vai (a comida rara, os remédios e os "
                "energéticos com cada fonte), e o que aconteceu na semana (as regras em `scripts/ci/economia.py`).",
    "jeito": "O que a ficha faz o bichinho fazer, contra o gêmeo (o golpe do nível 60, itens épicos): a rede aprendendo nos "
             "chefões (o dano e as quedas das primeiras e das últimas rodadas, contra o gêmeo que não aprende, e o que ela "
             "escolheu), a ficha que prevê (o lado da Coragem contra o que ele fez no desafio e no chefão), o dia e a noite, os "
             "presentes e os desafios por conta própria numa semana (pela conta das regras) e as vocações (o Caseiro, o Catador, "
             "o Inquieto e o Xereta). As regras em `scripts/ci/jeito.py`.",
}
TITLES = {
    "defesa": "🛡️ Builds contra cada defesa (o muro)",
    "covil": "🕳️ Builds contra cada chefão do covil (a beira)",
    "chefoes": "👑 A força de cada chefão: evento, Reunião e fúria",
    "alvos": "🎯 O jeito de cada chefão (os alvos) nos níveis 60, 120 e 400",
    "ruptura": "🌀 Builds na Grande Ruptura (a corrupção de cada frente)",
    "economia": "💰 A economia de cada recurso: uma semana da conta de referência",
    "jeito": "🧠 O jeito: a rede nos chefões, a ficha que prevê, o dia e a noite, o sozinho e as vocações",
}


def _load(folder: Path):
    """Os módulos do jogo e a régua da arena da pasta `folder` (o `pet` primeiro: a ordem dos imports do jogo)."""
    sys.path.insert(0, str(folder / "scripts"))
    sys.path.insert(0, str(folder))
    import arena_balance as AB  # noqa: F401
    from cardline import pet  # noqa: F401
    return AB


def _pet(AB, build: str, level: int, gear: tuple, seed: int = 1):
    kit = AB.tree_kit(build, level, element=ELEMENT[build])
    row, st, items = AB.make(seed, level=level, gear=gear, **kit)
    st["sleep_until"] = 0.0
    return row, st, items


def _wall(D, place: str, f: dict, **extra) -> int:
    """O primeiro nível que ele não passa: dobra até falhar e depois corta ao meio (como o `bichinho_muro.py`)."""
    passes = lambda lv: D.simulate(place, lv, [f], **extra)["passed"]  # noqa: E731
    lo, hi = 0, 1
    while hi <= TOP and passes(hi):
        lo, hi = hi, hi * 2
    if hi > TOP:
        return TOP + 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if passes(mid) else (lo, mid)
    return hi


# --- as medidas (cada uma devolve {linha: {coluna: valor}}) ----------------------------------------------------------------
def _defesa_job(job):
    folder, place, build, level, gear = job
    AB = _load(folder)
    from cardline import petdefense as D
    row, st, items = _pet(AB, build, level, tuple(gear))
    return place, build, level, _wall(D, place, D.fighter(row, st, items, AB.NOW, True, place))


def defesa(folder: Path, pool) -> dict:
    AB = _load(folder)
    from cardline import petdefense as D
    places = [p for p in D.BOSSES if p in D.OF]
    jobs = [(folder, p, b, lv, list(g)) for p in places for b in BUILDS for lv, g in AB.TREE_LEVELS]
    out: dict = {}
    for place, build, level, wall in pool.map(_defesa_job, jobs):
        out.setdefault(f"{D.OF[place]} · {build}", {})[f"nível {level}"] = wall
    return out


def _covil_job(job):
    folder, place, build, level, gear = job
    AB = _load(folder)
    from cardline import petlair, petlive
    from cardline import petdefense as D
    from cardline import petreunion as R
    row, st, items = _pet(AB, build, level, tuple(gear))
    m = R.brawler(row, dict(st, place=place), items, AB.NOW, place, level=False, profile="covil") | {"awake": True, "auto_k": 0}
    m.setdefault("user", row["user_id"])
    spec = D.BOSSES[place]
    bros = [{"k": 0, "slot": 0, "place": place, "key": spec["key"], "label": spec["label"], "element": spec.get("element"),
             "role": R.ROLE_OF[place], "hp": 1.0, "hp_max": 1.0, "alive": True, "power": 1.0}]
    L, cap, cache = D.LEVEL_TIME, petlair.STAY / D.LEVEL_TIME, {}

    def rnd(tier: int, phase: int, seed: int) -> tuple[float, float]:
        if (tier, phase, seed) not in cache:
            ref = R.lair_ref(petlair.level(tier)) | {"rounds": petlair.ROUNDS}
            ev = R.solo_event(place, {"keys": []}, phase, False, ref)
            mm = copy.deepcopy(m)
            res = R.fight([mm], [0], [True], copy.deepcopy(bros), f"ci-covil:{build}:{level}:{seed}", 1.0, L, event=ev)
            a = {"pets": [mm], "crowd": 1, "event": ev, "hp_max": petlair.tier_hp(place, tier)}
            cache[tier, phase, seed] = (sum(petlive.free_points(a, res, L).values()), float(res["pets"][0]["falls"]))
        return cache[tier, phase, seed]

    def fells(tier: int) -> bool:
        pts = rnd(tier, 1, 0)[0]
        return pts > 0 and petlair.tier_hp(place, tier) / pts <= cap

    edge = 0
    if fells(1):
        lo, hi = 1, 2
        while hi <= TIER_TOP and fells(hi):
            lo, hi = hi, hi * 2
        hi = min(hi, TIER_TOP + 1)
        while hi - lo > 1:
            mid = (lo + hi) // 2
            lo, hi = (mid, hi) if fells(mid) else (lo, mid)
        edge = lo
    rounds = falls = 0.0
    if edge:  # a luta inteira na beira: a vida cai de terço em terço, cada terço na fase dele (três sementes)
        H = petlair.tier_hp(place, edge)
        for phase in (1, 2, 3):
            got = [rnd(edge, phase, s) for s in range(3)]
            pts = statistics.fmean(g[0] for g in got)
            r = H / 3 / pts if pts > 0 else float("inf")
            rounds += r
            falls += statistics.fmean(g[1] for g in got) * r
    return place, build, level, {"grau": edge, "nível do grau": petlair.level(edge) if edge else 0,
                                 "rodadas": round(rounds, 1), "quedas/rodada": round(falls / rounds, 2) if rounds else 0.0}


def covil(folder: Path, pool) -> dict:
    AB = _load(folder)
    from cardline import petlair
    from cardline import petdefense as D
    jobs = [(folder, p, b, lv, list(g)) for p in petlair.bosses() for b in BUILDS for lv, g in AB.TREE_LEVELS]
    out: dict = {}
    for place, build, level, r in pool.map(_covil_job, jobs):
        row = out.setdefault(f"{D.BOSSES[place]['label']} · {build}", {})
        row[f"nível {level}"] = f"grau {r['grau']} (nv {r['nível do grau']}) · {r['rodadas']} rod · {r['quedas/rodada']} q"
    return out


def _chefoes_job(job):
    folder, place = job
    _load(folder)
    import bichinho_chefoes_habilidades as CH
    pets = CH.pets_for(place)
    out = {}
    for ctx in ("evento", "reuniao", "furia"):
        r = CH.take(place, ctx, pets, 8, frozenset({"solo", "trio", "bare"}))
        solo = r["solo"]
        out[ctx] = {"tanque": round(solo[0]), "golpe": round(solo[1]), "arcano": round(solo[2]), "trio": round(r["trio"]),
                    "quedas/h": round((r["falls"][0] + r["falls"][1] + r["falls"][2]) * CH.HOUR, 1)}
    return place, out


def chefoes(folder: Path, pool) -> dict:
    _load(folder)
    from cardline import petdefense as D
    out: dict = {}
    for place, ctxs in pool.map(_chefoes_job, [(folder, p) for p in D.BOSSES]):
        for ctx, r in ctxs.items():
            out[f"{D.BOSSES[place]['label']} · {ctx}"] = {f"dano {k}" if k in BUILDS else k: v for k, v in r.items()}
    return out


def _alvos_job(job):
    folder, place, level = job
    _load(folder)
    import bichinho_chefoes_habilidades as CH
    return place, level, CH.check(place, 8, skip=("terca", "manha", "semana"), level=level)


def alvos(folder: Path, pool) -> dict:
    _load(folder)
    import bichinho_chefoes_habilidades as CH
    from cardline import petdefense as D
    jobs = [(folder, p, lv) for p in D.event_places() for lv in CH.LEVELS]
    res = {(p, lv): rows for p, lv, rows in pool.map(_alvos_job, jobs)}
    out: dict = {}
    for place in D.event_places():
        label = D.BOSSES[place]["label"]
        total = out.setdefault(f"{label} · no total", {})
        for lv in CH.LEVELS:
            rows = res[(place, lv)]
            marks = [CH.mark(r[6], r[7]) for r in rows]
            total[f"nível {lv}"] = f"{marks.count('✓')} de {len(rows)}" + "".join(
                f" · {marks.count(k)} {k}" for k in "≈○✗" if marks.count(k))
            for (text, ctx, metric, value, op, limit, ok, note), mk in zip(rows, marks):
                row = out.setdefault(f"{label} · {text} ({ctx}, `{metric}` {op})", {})
                row[f"nível {lv}"] = f"{mk} {value:.2f} ({op} {limit:.2f})"
    return out


def _ruptura_job(job):
    folder, place, reaction, build, level, gear = job
    AB = _load(folder)
    from cardline import petdefense as D
    row, st, items = _pet(AB, build, level, tuple(gear))
    f = D.fighter(row, st, items, AB.NOW, True, place)
    return place, build, level, _wall(D, place, f), _wall(D, place, f, reaction=reaction)


def ruptura(folder: Path, pool) -> dict:
    AB = _load(folder)
    from cardline import petrupture
    jobs = [(folder, p, r[1], b, lv, list(g)) for p, r in petrupture.REACTIONS.items() for b in BUILDS for lv, g in AB.TREE_LEVELS]
    out: dict = {}
    for place, build, level, plain, corrupt in pool.map(_ruptura_job, jobs):
        label = petrupture.REACTIONS[place][2]
        out.setdefault(f"{place} ({label}) · {build}", {})[f"nível {level}"] = f"{corrupt} (sem: {plain})"
    return out


def _economia_job(job):
    folder, level, gear = job
    AB = _load(folder)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import economia
    return level, economia.week(AB, level, tuple(gear))


def economia(folder: Path, pool) -> dict:
    AB = _load(folder)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import economia as E
    out: dict = {}
    for level, w in pool.map(_economia_job, [(folder, lv, list(g)) for lv, g in AB.TREE_LEVELS]):
        out |= E.rows(level, w)
    return out


def jeito(folder: Path, pool) -> dict:
    _load(folder)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import jeito as J
    return J.measure(pool)


MEASURES = {"defesa": defesa, "covil": covil, "chefoes": chefoes, "alvos": alvos, "ruptura": ruptura, "economia": economia, "jeito": jeito}


# --- a comparação --------------------------------------------------------------------------------------------------------
def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def run_measure(name: str, folder: Path, procs: int) -> dict | None:
    with tempfile.NamedTemporaryFile(suffix=".json") as tmp:
        out = subprocess.run([sys.executable, str(Path(__file__).resolve()), "medir", name, "--codigo", str(folder),
                              "--saida", tmp.name, "--procs", str(procs)], cwd=folder, capture_output=True, text=True)
        if out.returncode:
            print(f"a régua {name} não rodou em {folder}:\n{out.stdout[-1500:]}\n{out.stderr[-2500:]}", file=sys.stderr)
            return None
        return json.loads(Path(tmp.name).read_text(encoding="utf-8"))


def table(before: dict | None, after: dict) -> tuple[list[str], int]:
    cols = list(dict.fromkeys(c for row in after.values() for c in row))
    lines = ["| | " + " | ".join(cols) + " |", "|---|" + "---:|" * len(cols)]
    changed = 0
    for key, row in after.items():
        cells = []
        for c in cols:
            now = row.get(c, "—")
            was = (before or {}).get(key, {}).get(c, now)
            if before is not None and was != now:
                changed += 1
                cells.append(f"**{was} → {now}**")
            else:
                cells.append(str(now))
        lines.append(f"| {key} | " + " | ".join(cells) + " |")
    return lines, changed


def compare(name: str, base: str, procs: int) -> int:
    builds = ("" if name in ("chefoes", "alvos", "economia", "jeito") else " As builds pela árvore de talentos (tanque na rocha, golpe na brasa, arcano na "
              "maré), nos níveis 60, 120, 200 e 400 com os itens de cada faixa.")
    report = [f"### {TITLES[name]}", "", f"_{WHAT[name]}{builds} Só informa: não trava o merge._", ""]
    after = run_measure(name, ROOT, procs)
    if after is None:
        broke = ["", "❌ A régua não rodou neste PR (o código do PR quebrou o que ela usa). Veja o log do passo."]
        return write(report + broke, 1, [f"### {TITLES[name]}", *broke])
    with tempfile.TemporaryDirectory() as tmp:
        before_dir = Path(tmp) / "main"
        git("worktree", "add", "--detach", str(before_dir), git("merge-base", base, "HEAD").strip())
        try:
            before = run_measure(name, before_dir, procs)
        finally:
            git("worktree", "remove", "--force", str(before_dir))
    lines, changed = table(before, after)
    head = ("A main de antes não tem o que a régua usa: só os números do PR." if before is None else
            f"**{changed} {'número mudou' if changed == 1 else 'números mudaram'}** em relação à main (em negrito, main → PR)."
            if changed else "Nenhum número mudou em relação à main.")
    # o comentário no PR: só as linhas que mudaram (o cabeçalho da tabela e elas); sem mudança, nada
    moved = [line for line in lines[2:] if "→" in line]
    comment = [f"### {TITLES[name]}", "", head, "", *lines[:2], *moved, "",
               f"_{WHAT[name]}{builds} Só as linhas que mudaram; a tabela inteira está na rodada._"] if moved else None
    return write(report + [head, "", *lines], 0, comment)


def write(lines: list[str], code: int, comment: list[str] | None = None) -> int:
    text = "\n".join(x for x in lines if x is not None) + "\n"
    import resumo  # a pasta scripts/ci entra no caminho por ser a do próprio script
    resumo.write(text, "\n".join(comment) + "\n" if comment else None)
    return code


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("modo", choices=("comparar", "medir"))
    p.add_argument("regua", choices=sorted(MEASURES))
    p.add_argument("--base", default="HEAD^1", help="o antes: na esteira, o primeiro pai do merge do PR (a main)")
    p.add_argument("--codigo", type=Path, default=ROOT, help="medir: a pasta do código medido")
    p.add_argument("--saida", type=Path, help="medir: o JSON com os números")
    p.add_argument("--procs", type=int, default=os.cpu_count() or 2)
    a = p.parse_args()
    if a.modo == "comparar":
        return compare(a.regua, a.base, a.procs)
    folder = a.codigo.resolve()
    _load(folder)
    with ProcessPoolExecutor(a.procs) as pool:
        data = MEASURES[a.regua](folder, pool)
    text = json.dumps(data, ensure_ascii=False, indent=1)
    if a.saida:
        a.saida.write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
