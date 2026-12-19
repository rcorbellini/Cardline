"""A régua D, a comportamental (a etapa 2 da Rede Neural v2, `docs/bichinho-rede-v2.md`): o baseline de hoje, antes de mexer
no aprendizado. Mede decisões, não vitórias: a rede de cada bichinho diante das mesmas situações de luta (a sonda,
`petbehavior.profile`), com várias sementes e repetições, e o que as lutas fazem com ela.

As partes (os casos da proposta, seção 9):
- `d1`, mesma build, personalidades diferentes: a sonda de `--bichinhos` sementes, só a natureza (o temperamento e o
  elemento, nada aprendido). Quanto cada tendência varia entre eles, quantos se afastam do próprio gêmeo neutro além do
  ruído, e se a medida se repete com outras sementes de sorteio (a correlação do teste e do reteste);
- `d2`, mesma predisposição, histórias diferentes: cada semente em três gêmeos que lutam `--lutas` desafios contra rivais do
  mesmo nível, com a regra de aprender de hoje (`pet.battle`: ±0,3 no rastro da luta inteira): um que vence sempre, um que
  perde sempre e um com o resultado de verdade. A sonda no fim diz se a especialização vem da ação ou só do placar;
- `d7`, o sucessor contra o adulto superior: o jovem do nível `--jovem` desafia `--lutas` vezes o adulto do nível `--adulto`
  (quase sempre perde) e um gêmeo dele desafia rivais do próprio nível. A sonda a cada `--marcas` lutas mostra o que as
  derrotas pelo gap de poder ensinam, mesmo quando a jogada era boa.

Os casos D3, D4 e D10 dependem dos Momentos Formadores, e o D5, o D6 e o D8 da etapa 3 (o crédito por ação, a plasticidade
e o ensino assíncrono): entram quando essas peças existirem. O D1 em vitórias (o traço contra o gêmeo neutro) já é a parte
`personalidade` do `bichinho_matriz.py`.

    uv run python scripts/bichinho_regua_d.py d1 --bichinhos 200
    uv run python scripts/bichinho_regua_d.py d2 d7 --bichinhos 24 --lutas 60 --saida /tmp/regua_d.json
"""

from __future__ import annotations

import argparse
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

from cardline import pet, petarena, petbehavior, petbrain, petmind  # noqa: E402

ELEMENT = "mare"
TUNE = pet.ELEMENTS[ELEMENT]["tune"]
BUILD = "golpe"
REWARD = .3  # o que o desafio ensina hoje (`pet.battle`)
HABITS = True  # o crédito pela vantagem sobre o Hábito da situação (`--sem-habitos` volta ao crédito cru)
MIND = "nova"  # a lição: "nova" (a Mente, `petmind`: o crédito por jogada e os Instintos) ou "velha" (o resultado da luta inteira)
GEAR = dict(AB.TREE_LEVELS)  # os itens de cada faixa
KEYS = [t[0] for t in petbehavior.TENDENCIES]


def gear_of(level: int) -> tuple:
    return GEAR.get(level) or GEAR[min(GEAR, key=lambda lv: abs(lv - level))]


def spec(seed: int, level: int, learned: dict) -> dict:
    return dict(seed=seed, level=level, gear=gear_of(level), build="equilibrado", learned=learned,
                **AB.tree_kit(BUILD, level, element=ELEMENT))


def shares(seed: int, learned: dict | None, base: int = 0x5EED00, temper: dict | None = None) -> dict[str, float]:
    """A sonda com outra semente de sorteio (`base`), para o reteste: a fração de cada tendência."""
    temper = petbrain.temperament(seed) if temper is None else temper
    counts = {}
    for key, (_, felt) in petbehavior.SITUATIONS.items():
        c = dict.fromkeys(petbehavior.STANCES + ("quieta",), 0)
        for salt in range(petbehavior.SALTS):
            act = petbrain.run(seed, temper, learned or {}, felt, ms=petbehavior.SPOT, salt=base + salt, tune=TUNE)
            c[act.winner(petbrain.FIGHT) or "quieta"] += 1
        counts[key] = c
    return {k: round(petbehavior._share(counts, stance, only)[0], 3) for k, _, stance, only in petbehavior.TENDENCIES}


def _d1(seed: int) -> dict:
    prof = petbehavior.profile(seed, TUNE, {})
    return {"seed": seed, "share": {t["key"]: t["share"] for t in prof["tendencies"]},
            "clear": {t["key"]: t["nature_clear"] for t in prof["tendencies"]},
            "retest": shares(seed, {}, base=0xD1D1D1), "variety": prof["variety"]["natureza"]}


def _pearson(a: list[float], b: list[float]) -> float | None:
    if len(a) < 3 or statistics.pstdev(a) == 0 or statistics.pstdev(b) == 0:
        return None
    return round(statistics.correlation(a, b), 2)


def part_d1(pool, n: int, out: dict) -> None:
    rows = list(pool.map(_d1, range(1, n + 1)))
    print(f"== D1: a natureza de {n} bichinhos de mesma build (o maré; a sonda, {petbehavior.SALTS} vezes cada uma das "
          f"{len(petbehavior.SITUATIONS)} situações)")
    print(f"{'tendência':48} {'média':>6} {'p10':>5} {'p90':>5} {'≠ gêmeo':>8} {'reteste':>8}")
    res = {}
    for key, label, _, _ in petbehavior.TENDENCIES:
        v = sorted(r["share"][key] for r in rows)
        clear = sum(r["clear"][key] for r in rows) / len(rows)
        corr = _pearson([r["share"][key] for r in rows], [r["retest"][key] for r in rows])
        res[key] = {"mean": round(statistics.fmean(v), 3), "p10": v[len(v) // 10], "p90": v[(9 * len(v)) // 10],
                    "clear": round(clear, 3), "retest": corr}
        print(f"{label[:48]:48} {res[key]['mean']:6.0%} {res[key]['p10']:5.0%} {res[key]['p90']:5.0%} {clear:8.0%} "
              f"{corr if corr is not None else '—':>8}")
    some = sum(any(r["clear"].values()) for r in rows) / len(rows)
    print(f"\n{some:.0%} dos bichinhos se afastam do gêmeo neutro em pelo menos uma tendência; a variedade média é "
          f"{statistics.fmean(r['variety'] for r in rows):.2f} (0: sempre o mesmo jeito; 1: os quatro por igual)")
    out["d1"] = {"tendencias": res, "algum_claro": round(some, 3), "bichinhos": n}


def phase(level: int) -> str:
    """A fase do nível (`pet.STAGE_LEVELS`)."""
    return [key for (key, *_), lv in zip(pet.STAGES, pet.STAGE_LEVELS) if level >= lv][-1]


def _career(args) -> dict:
    """Uma carreira: `n` desafios de `seed` (nível `level`) contra rivais do nível `foe`, aprendendo pela regra de hoje com
    o resultado `mode` (`real`, `vence`, `perde`). A sonda nas `marks` lutas."""
    seed, level, foe, n, mode, marks, *rest = args
    rest_after = rest[0] if rest else 0  # depois das lutas, tantas lições vazias: só o esquecimento (a retenção do D5)
    stage = phase(level)
    learned: dict = {}
    habits: dict = {}  # os Hábitos (o valor esperado de cada situação, `petmind.habits`), de luta em luta
    wins, points = 0, {}
    seen: dict[str, int] = {}
    for k in range(n + 1):
        if k in marks:
            points[k] = {"share": shares(seed, learned), "links": round(sum(learned.values()), 3),
                         "fight_links": len(learned)}
        if k == n:
            break
        if k >= n - rest_after and rest_after:  # o descanso: a lição vazia, só o esquecimento da fase
            learned = petmind.apply(learned, {}, petmind.forget(stage))
            continue
        now = AB.NOW + k * 3 * 3600
        rival = 900_000 + seed * 1000 + k
        fs = [petarena.fighter(*AB.make(**spec(seed, level, learned)), now),
              petarena.fighter(*AB.make(**spec(rival, foe, {})), now)]
        if HABITS:
            fs[0]["state"].setdefault("mind", {})["habits"] = habits
        side = petarena.pacts(fs, k, (0, 1))
        winners, _ = petarena.brawl(fs, side, now, k, petarena.TIME, last=True, hunt=True)
        won = 0 in winners[:1]
        wins += won
        for key, v in fs[0]["seen"].items():
            seen[key] = seen.get(key, 0) + v
        good = won if mode == "real" else mode == "vence"
        if MIND == "velha":
            learned = petbrain.learn(learned, fs[0]["trace"], REWARD if good else -REWARD)
        else:
            learned = petmind.apply(learned, petmind.lesson(fs[0], good, REWARD * petmind.rate(stage)), petmind.forget(stage))
            if HABITS:
                habits = petmind.habits_after(habits, fs[0], good)
    return {"seed": seed, "mode": mode, "wins": wins, "n": n, "points": points, "learned": learned, "seen": seen}


def _summary(runs: list[dict], mark: int) -> dict[str, float]:
    return {k: round(statistics.fmean(r["points"][mark]["share"][k] for r in runs), 3) for k in KEYS}


def _print_shift(title: str, rows: dict[str, dict[str, float]], base: dict[str, float]) -> None:
    print(f"{title:22} " + " ".join(f"{k:>9}" for k in KEYS))
    print(f"{'(antes das lutas)':22} " + " ".join(f"{base[k]:9.0%}" for k in KEYS))
    for name, v in rows.items():
        print(f"{name:22} " + " ".join(f"{v[k]:6.0%}{v[k] - base[k]:+4.0%}"[:9].rjust(9) for k in KEYS))


def part_d2(pool, n_pets: int, fights: int, level: int, out: dict) -> None:
    jobs = [(seed, level, level, fights, mode, (0, fights)) for seed in range(1, n_pets + 1) for mode in ("vence", "perde", "real")]
    runs = list(pool.map(_career, jobs))
    by = {m: [r for r in runs if r["mode"] == m] for m in ("vence", "perde", "real")}
    base = _summary(by["real"], 0)
    print(f"\n== D2: a mesma natureza, {fights} desafios contra rivais do nível {level}, aprendendo pela regra de hoje "
          f"(±{REWARD} no rastro da luta inteira); {n_pets} sementes em cada história. A fração de cada tendência na sonda")
    rows = {"sempre vence": _summary(by["vence"], fights), "sempre perde": _summary(by["perde"], fights),
            f"de verdade ({statistics.fmean(r['wins'] / r['n'] for r in by['real']):.0%} vit.)": _summary(by["real"], fights)}
    _print_shift("história", rows, base)
    spread0 = {k: statistics.pstdev(r["points"][0]["share"][k] for r in by["real"]) for k in KEYS}
    spread1 = {k: statistics.pstdev(r["points"][fights]["share"][k] for r in by["real"]) for k in KEYS}
    print("\no quanto eles diferem entre si (o desvio entre as sementes, de verdade), antes e depois: "
          + ", ".join(f"{k} {spread0[k]:.0%}→{spread1[k]:.0%}" for k in KEYS))
    out.setdefault("d2_spread", {"antes": spread0, "depois": spread1})
    links = {m: round(statistics.fmean(r["points"][fights]["links"] for r in by[m]), 2) for m in by}
    print(f"\na soma das ligações aprendidas no fim: vence {links['vence']:+.2f}, perde {links['perde']:+.2f}, de verdade "
          f"{links['real']:+.2f}. A direção sai do placar: a mesma jogada é reforçada numa história e enfraquecida na outra.")
    out["d2"] = {"nivel": level, "lutas": fights, "antes": base, "depois": rows, "ligacoes": links}


def part_d7(pool, n_pets: int, fights: int, young: int, adult: int, step: int, out: dict) -> None:
    marks = tuple(range(0, fights + 1, step))
    jobs = [(seed, young, foe, fights, "real", marks) for seed in range(1, n_pets + 1) for foe in (adult, young)]
    runs = list(pool.map(_career, jobs))
    gap = [r for j, r in zip(jobs, runs) if j[2] == adult]
    even = [r for j, r in zip(jobs, runs) if j[2] == young]
    print(f"\n== D7: o sucessor do nível {young} desafia {fights} vezes o adulto do nível {adult}; o gêmeo, rivais do nível "
          f"{young}. {n_pets} sementes. A sonda a cada {step} lutas")
    for name, group in ((f"contra o {adult}", gap), (f"contra o {young}", even)):
        rate = statistics.fmean(r["wins"] / r["n"] for r in group)
        rows = {f"depois de {m}": _summary(group, m) for m in marks[1:]}
        _print_shift(f"{name} ({rate:.0%} vit.)", rows, _summary(group, 0))
        print()
    lost = statistics.fmean(r["points"][fights]["links"] for r in gap)
    print(f"a soma das ligações de luta do sucessor contra o adulto: {lost:+.2f} (as derrotas pelo gap enfraquecem todas as "
          "jogadas que ele usou, boas ou não: é o crédito global da seção 6.1)")
    out["d7"] = {"jovem": young, "adulto": adult, "lutas": fights,
                 "gap": {"vitoria": round(statistics.fmean(r["wins"] / r["n"] for r in gap), 3),
                         "sonda": {m: _summary(gap, m) for m in marks}, "ligacoes": round(lost, 3)},
                 "igual": {"vitoria": round(statistics.fmean(r["wins"] / r["n"] for r in even), 3),
                           "sonda": {m: _summary(even, m) for m in marks},
                           "ligacoes": round(statistics.fmean(r["points"][fights]["links"] for r in even), 3)}}


def part_d5(pool, n_pets: int, fights: int, out: dict) -> None:
    """D5, as fases: o mesmo bichinho em cada fase luta `fights` desafios contra iguais (o quanto muda: a plasticidade) e
    depois passa `fights` lições sem luta (o quanto guarda: a retenção)."""
    levels = {"filhote": 10, "jovem": 60, "adulto": 140, "veterano": 220}
    total = 2 * fights
    jobs = [(seed, lv, lv, total, "real", (0, fights, total), fights) for seed in range(1, n_pets + 1) for lv in levels.values()]
    runs = list(pool.map(_career, jobs))
    print(f"\n== D5: as fases. {n_pets} sementes; {fights} desafios contra iguais, depois {fights} lições sem luta. O quanto a "
          "sonda andou (a média das seis tendências, em pontos) e quanto disso fica")
    res = {}
    for name, lv in levels.items():
        group = [r for j, r in zip(jobs, runs) if j[1] == lv]
        moved = statistics.fmean(statistics.fmean(abs(r["points"][fights]["share"][k] - r["points"][0]["share"][k]) for k in KEYS) for r in group)
        kept = statistics.fmean(statistics.fmean(abs(r["points"][total]["share"][k] - r["points"][0]["share"][k]) for k in KEYS) for r in group)
        res[name] = {"nivel": lv, "mudou": round(moved, 3), "ficou": round(kept, 3), "retencao": round(kept / moved, 2) if moved else None}
        print(f"{name:10} (nível {lv:3}): mudou {moved:5.1%}, depois do descanso ficou {kept:5.1%} "
              f"({res[name]['retencao'] if res[name]['retencao'] is not None else '—'} do que mudou)")
    out["d5"] = res


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("parts", nargs="*", default=["d1", "d2", "d5", "d7"])
    p.add_argument("--bichinhos", type=int, default=24, help="as sementes (no d1, o padrão é 200)")
    p.add_argument("--lutas", type=int, default=60, help="os desafios de cada carreira (d2, d7)")
    p.add_argument("--nivel", type=int, default=120, help="o nível do d2")
    p.add_argument("--jovem", type=int, default=60, help="o nível do sucessor no d7")
    p.add_argument("--adulto", type=int, default=200, help="o nível do adulto no d7")
    p.add_argument("--marcas", type=int, default=20, help="de quantas em quantas lutas a sonda roda no d7")
    p.add_argument("--procs", type=int, default=4)
    p.add_argument("--saida", help="o JSON com todos os números")
    p.add_argument("--mente", choices=("nova", "velha"), default="nova", help="a lição: a Mente (nova) ou o resultado inteiro (velha)")
    p.add_argument("--sem-habitos", action="store_true", help="o crédito cru, sem a vantagem sobre o Hábito da situação")
    a = p.parse_args()
    global MIND, HABITS
    MIND = a.mente
    HABITS = not a.sem_habitos
    print(f"a lição: {'a Mente (o crédito por jogada e os Instintos)' if MIND == 'nova' else 'o resultado da luta inteira (a de antes)'}")
    out: dict = {"quando": time.strftime("%Y-%m-%d %H:%M"), "build": BUILD, "elemento": ELEMENT}
    with ProcessPoolExecutor(a.procs) as pool:
        if "d1" in a.parts:
            part_d1(pool, a.bichinhos if a.bichinhos != 24 else 200, out)
        if "d2" in a.parts:
            part_d2(pool, a.bichinhos, a.lutas, a.nivel, out)
        if "d5" in a.parts:
            part_d5(pool, a.bichinhos, a.lutas // 2, out)
        if "d7" in a.parts:
            part_d7(pool, a.bichinhos, a.lutas, a.jovem, a.adulto, a.marcas, out)
    if a.saida:
        Path(a.saida).write_text(json.dumps(out, ensure_ascii=False))
        print(f"\nos números: {a.saida}")


if __name__ == "__main__":
    main()
