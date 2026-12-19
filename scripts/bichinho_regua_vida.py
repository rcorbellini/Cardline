"""A régua D da vida (a proposta, seção 9): os casos que dependem dos Momentos, da frequência de jogo, dos lugares e da build.
Completa `bichinho_regua_d.py` (o D1, o D2, o D5 e o D7). Mede decisões, não vitórias.

- `d3`, o mesmo começo, escolhas diferentes num Momento: gêmeos (a mesma semente) passam pelas derrotas seguidas e cada um
  recebe uma resposta; depois todos lutam os mesmos desafios. As jogadas (avançar, guardar, cercar, recuar) diferem de um
  jeito que se repete entre as sementes?
- `d4`, a mesma escolha, históricos diferentes: a mesma resposta ("Vamos de novo") em sementes diferentes. O quanto os eixos
  andam muda com a plasticidade e a Emoção de cada um, e o efeito nas jogadas, contra o próprio gêmeo sem o Momento, também.
- `d6`, a frequência de jogo (2, 6, 24 e 96 interações por dia): quantas lições cabem por dia em cada perfil, pelos limites
  do jogo (os desafios do dia, os ensinos do dia e a arena, que roda sozinha). É conta, não simulação.
- `d8`, a transferência entre lugares: o que a luta ensina mexe só nas ligações de luta; o humor da defesa e o jeito nos
  chefões não leem essas ligações. É conta sobre as carreiras do D2.
- `d9`, a mudança de build: 30 desafios de golpe e depois 30 de tanque, contra o gêmeo que foi tanque desde o começo. Fica
  alguma jogada abaixo de 5%? A biografia não muda com a build (ela é do estado, não da árvore).

O D10 (a resposta única) e o D11 (o que passa ao próximo) são testes (`tests/test_pet_moments.py`); o D12 (o custo de
descartar e sortear de novo) depende da economia dos ovos e ficou de fora.

    uv run python scripts/bichinho_regua_vida.py d3 d4 d6 d8 d9 --bichinhos 12 --lutas 30
"""

from __future__ import annotations

import argparse
import copy
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import arena_balance as AB  # noqa: E402
import bichinho_regua_d as RD  # noqa: E402

from cardline import pet, petarena, petbrain, petidentity, petlean, petmind, petmoments  # noqa: E402

LEVEL = 120
MOVES = ("ataca", "defende", "especial", "hesita")
LABEL = {"ataca": "avançar", "defende": "guardar", "especial": "cercar", "hesita": "recuar"}


def spec(seed: int, level: int, learned: dict, build: str) -> dict:
    return dict(seed=seed, level=level, gear=RD.gear_of(level), build="equilibrado", learned=learned,
                **AB.tree_kit(build, level, element=RD.ELEMENT))


def moment_state(seed: int, choice: str | None, stage: str = "adulto") -> dict:
    """A ficha depois das derrotas seguidas e da resposta `choice` (sem resposta: o gêmeo sem o Momento)."""
    st = {"rarity": "comum", "style": None}
    petidentity.ensure(st, seed)
    if choice:
        for i in range(petmoments.STREAK):
            petmoments.after_duel(st, 30, 30, False, "Breu", AB.NOW + i * 60)
        petmoments.answer(st, seed, stage, choice, AB.NOW + 600)
    return {"identity": st["identity"], "moments": st.get("moments")}


def _story(args) -> dict:
    """Uma carreira com a ficha `inject` por cima do estado: `plan` é a lista de (quantas lutas, build). Aprende como no jogo
    (a fase, as Marcas, os Hábitos). Devolve a fração de cada jogada da rede e a sonda no fim."""
    seed, level, plan, inject = args
    stage = RD.phase(level)
    learned: dict = {}
    habits: dict = {}
    seen = dict.fromkeys(MOVES, 0)
    wins = k = 0
    for count, build in plan:
        for _ in range(count):
            now = AB.NOW + k * 3 * 3600
            row, st, items = AB.make(**spec(seed, level, learned, build))
            st.update(copy.deepcopy({k2: v for k2, v in inject.items() if v is not None}))
            st.setdefault("mind", {})["habits"] = habits
            rival = 900_000 + seed * 1000 + k
            fs = [petarena.fighter(row, st, items, now), petarena.fighter(*AB.make(**spec(rival, level, {}, build)), now)]
            side = petarena.pacts(fs, k, (0, 1))
            winners, _ = petarena.brawl(fs, side, now, k, petarena.TIME, last=True, hunt=True)
            won = 0 in winners[:1]
            wins += won
            for key, v in fs[0]["seen"].items():
                parts = key.split("|")
                if parts[3] in ("rede", "jeito") and parts[2] in seen:
                    seen[parts[2]] += v
            neg = petlean.learn_scale(st, -1.0) / petlean.learn_scale(st, 1.0)
            delta = petmind.lesson(fs[0], won, RD.REWARD * petlean.learn_scale(st, 1.0) * petmind.rate(stage), neg)
            learned = petmind.apply(learned, delta, petmind.forget(stage))
            habits = petmind.habits_after(habits, fs[0], won)
            k += 1
    total = sum(seen.values()) or 1
    temper = petidentity.temper(inject, seed) if inject.get("identity") else None
    return {"seed": seed, "moves": {m: seen[m] / total for m in MOVES}, "wins": wins / max(1, k), "learned": learned,
            "probe": RD.shares(seed, learned, temper=temper)}


def _row(name: str, group: list[dict]) -> dict[str, float]:
    mean = {m: statistics.fmean(r["moves"][m] for r in group) for m in MOVES}
    print(f"{name:34} " + " ".join(f"{mean[m]:8.0%}" for m in MOVES) + f"   {statistics.fmean(r['wins'] for r in group):5.0%}")
    return mean


def part_d3(pool, n: int, fights: int) -> None:
    choices = [None] + list(petmoments.MOMENTS["derrotas"]["choices"])
    jobs = [(seed, LEVEL, [(fights, RD.BUILD)], moment_state(seed, c)) for c in choices for seed in range(1, n + 1)]
    runs = list(pool.map(_story, jobs))
    print(f"\n== D3: o mesmo começo (as derrotas seguidas), respostas diferentes; {n} sementes, {fights} desafios depois. "
          "A fração das jogadas da rede")
    print(f"{'resposta':34} " + " ".join(f"{LABEL[m]:>8}" for m in MOVES) + "   vitória")
    base = None
    for i, c in enumerate(choices):
        group = runs[i * n:(i + 1) * n]
        name = "sem o Momento" if c is None else f"{petmoments.MOMENTS['derrotas']['choices'][c][0]} ({petmoments.MOMENTS['derrotas']['choices'][c][3]})"
        mean = _row(name, group)
        if c is None:
            base = group
            continue
        # a mesma direção nas sementes: em quantas o recuar (o jeito mais mexido pelas Marcas) andou para o mesmo lado da média
        diff = [r["moves"]["hesita"] - b["moves"]["hesita"] for r, b in zip(group, base)]
        mean_d = statistics.fmean(diff)
        same = sum((d > 0) == (mean_d > 0) for d in diff if abs(d) > .005) / max(1, sum(abs(d) > .005 for d in diff))
        print(f"{'':34} recuar {mean_d:+.1%} contra o gêmeo, na mesma direção em {same:.0%} das sementes")


def part_d4(pool, n: int, fights: int) -> None:
    moved = []
    for seed in range(1, n + 1):
        st = {"rarity": "comum", "style": None}
        petidentity.ensure(st, seed)
        for i in range(petmoments.STREAK):
            petmoments.after_duel(st, 30, 30, False, "Breu", AB.NOW + i * 60)
        entry = petmoments.answer(st, seed, "jovem", "persistir", AB.NOW + 600)
        moved.append(entry["moved"])
    print(f"\n== D4: a mesma resposta (\"Vamos de novo\") em {n} sementes jovens: o quanto cada eixo andou")
    for axis in moved[0]:
        v = sorted(m[axis] for m in moved)
        print(f"  {axis:10} de {v[0]:+.3f} a {v[-1]:+.3f} (média {statistics.fmean(v):+.3f})")
    jobs = [(seed, LEVEL, [(fights, RD.BUILD)], moment_state(seed, c, "jovem")) for c in (None, "persistir") for seed in range(1, n + 1)]
    runs = list(pool.map(_story, jobs))
    diff = [runs[n + i]["moves"]["ataca"] - runs[i]["moves"]["ataca"] for i in range(n)]
    print(f"  o efeito no avançar contra o próprio gêmeo: de {min(diff):+.1%} a {max(diff):+.1%} (média {statistics.fmean(diff):+.1%}): "
          "a mesma escolha pesa diferente em cada um")


def part_d6() -> None:
    caps = {"desafios": pet.BATTLES_DAY, "ensinos": petmind.TEACH_DAY}
    per_round = pet.ROUND_LEARN
    arena_day = 86400 / pet.ROUND_EVERY * per_round
    print(f"\n== D6: a frequência de jogo. Por dia cabem {caps['desafios']} desafios (cada um ensina {RD.REWARD}) e "
          f"{caps['ensinos']} ensinos pela reprise ({petmind.TEACH_K} cada); parado na arena, ele luta sozinho "
          f"{86400 / pet.ROUND_EVERY:.0f} rodadas ({per_round} cada, {arena_day:.1f} por dia)")
    print(f"{'interações/dia':>15} {'lições ativas':>14} {'com a arena':>12}")
    base = None
    for n in (2, 6, 24, 96):
        active = min(n, caps["desafios"]) * RD.REWARD + min(max(0, n - caps["desafios"]), caps["ensinos"]) * petmind.TEACH_K
        total = active + arena_day
        base = base or (active, total)
        print(f"{n:15} {active:14.2f} {total:12.2f}   (×{active / base[0]:.1f} e ×{total / base[1]:.2f} do casual)")
    print("o jogador de 96 interações aprende o mesmo que o de 24: os limites do dia seguram a repetição mecânica; parado na "
          "arena, o casual aprende quase o mesmo que o intenso, e o sono firma uma vez por noite para todos")


def part_d8(pool, n: int, fights: int) -> None:
    jobs = [(seed, LEVEL, [(fights, RD.BUILD)], moment_state(seed, None)) for seed in range(1, n + 1)]
    runs = list(pool.map(_story, jobs))
    fight = sum(1 for r in runs for k in r["learned"] if k.split(">")[-1] in petbrain.FIGHT)
    other = sum(1 for r in runs for k in r["learned"] if k.split(">")[-1] not in petbrain.FIGHT)
    print(f"\n== D8: a transferência. Depois de {fights} desafios, {fight} ligações aprendidas vão para as jogadas de luta e "
          f"{other} para outros lugares. O humor da defesa (`pet.mind`) lê as ligações de sentido para humor, e o jeito nos "
          "chefões e na expedição sai dos traços e das Marcas (`petlean`): a luta não contamina a defesa. A arena e o desafio "
          "usam as mesmas jogadas, então o que um ensina vale no outro (a transferência que se quer)")


def part_d9(pool, n: int, fights: int) -> None:
    half = fights
    jobs = [(seed, LEVEL, plan, moment_state(seed, "persistir")) for plan in ([(half, "golpe"), (half, "tanque")], [(2 * half, "tanque")])
            for seed in range(1, n + 1)]
    runs = list(pool.map(_story, jobs))
    print(f"\n== D9: a mudança de build. {half} desafios de golpe e depois {half} de tanque, contra o gêmeo tanque desde o começo "
          f"({n} sementes, com a mesma Marca). A sonda no fim")
    for name, group in (("golpe, depois tanque", runs[:n]), ("tanque sempre", runs[n:])):
        probe = {k: statistics.fmean(r["probe"][k] for r in group) for k in RD.KEYS}
        low = [k for k, v in probe.items() if v < .05]
        print(f"  {name:22} " + " ".join(f"{k} {v:.0%}" for k, v in probe.items()) + (f"   abaixo de 5%: {', '.join(low)}" if low else ""))
    print("  a Marca e a biografia ficam iguais nos dois: elas são do estado, não da árvore de talentos")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("parts", nargs="*", default=["d3", "d4", "d6", "d8", "d9"])
    p.add_argument("--bichinhos", type=int, default=12)
    p.add_argument("--lutas", type=int, default=30)
    p.add_argument("--procs", type=int, default=4)
    a = p.parse_args()
    with ProcessPoolExecutor(a.procs) as pool:
        if "d3" in a.parts:
            part_d3(pool, a.bichinhos, a.lutas)
        if "d4" in a.parts:
            part_d4(pool, a.bichinhos, a.lutas)
        if "d6" in a.parts:
            part_d6()
        if "d8" in a.parts:
            part_d8(pool, a.bichinhos, a.lutas)
        if "d9" in a.parts:
            part_d9(pool, a.bichinhos, a.lutas)


if __name__ == "__main__":
    main()
