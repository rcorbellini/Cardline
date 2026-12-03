"""A arrumação do time na defesa (02/12/2026): o mesmo time em cada jeito de ocupar os postos do lugar, pela simulação de
verdade (`petdefense.simulate`, com `f["post"]`). Mede, num nível, se a rodada passa, as vidas que sobram, o tempo e os
golpes e poderes de cada um; e o muro do time (o primeiro nível que ele não passa) em cada arrumação.

    uv run python scripts/bichinho_postos.py                                   # o #12 (dono) e o #90 (ajudante) na Praça
    uv run python scripts/bichinho_postos.py --dono 12 --ajudantes 90,105 --lugar forte --nivel 66

O modelo: todos acordados (como o muro), na hora de agora (o humor da rede muda de hora em hora); o dono é o primeiro do
time (as vidas extras e os laços são dele) e os ajudantes vêm na ordem dada. O nível padrão é o da defesa da conta do dono
no lugar. O muro procura de `--nivel` para cima e para baixo, dobrando o passo, e depois corta ao meio (o muro não é
monótono nos níveis de chefão: é a régua, não a verdade de cada nível). Abre o banco só para ler (`mode=ro`). O bichinho
aparece pelo número e pelo nome dele, nunca pelo nome do dono.
"""

from __future__ import annotations

import argparse
import copy
import itertools
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petdefense, petgear  # noqa: E402


def fighter(con, pet_id: int, now: float, owner: bool, place: str) -> dict:
    row = con.execute("SELECT * FROM pets WHERE id = ?", (pet_id,)).fetchone()
    if not row:
        raise SystemExit(f"bichinho #{pet_id} não encontrado")
    state = copy.deepcopy(pet._open(row, now))
    state["sleep_until"] = 0.0
    state.pop("trip", None)
    return petdefense.fighter(row, state, petgear.worn(con, row["id"]), now, owner, place)


def placed(team: list[dict], slots: tuple[int, ...]) -> list[dict]:
    """Como o `petdefense.team` arruma: na ordem de sempre, sem posto marcado (a assinatura e os sorteios de hoje)."""
    return team if list(slots) == list(range(len(team))) else [dict(f, post=s) for f, s in zip(team, slots)]


def wall(place: str, team: list[dict], start: int) -> int:
    passes = lambda lv: petdefense.simulate(place, lv, team)["passed"]  # noqa: E731
    if passes(start):
        lo, step = start, 1
        while passes(lo + step):
            lo, step = lo + step, step * 2
        hi = lo + step
    else:
        hi, step = start, 1
        while hi - step > 0 and not passes(hi - step):
            hi, step = hi - step, step * 2
        lo = max(0, hi - step)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if passes(mid) else (lo, mid)
    return hi


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--banco", default="data/cardline.db")
    p.add_argument("--dono", type=int, default=12)
    p.add_argument("--ajudantes", default="90")
    p.add_argument("--lugar", default="praca")
    p.add_argument("--nivel", type=int)
    p.add_argument("--sem-muro", action="store_true", help="só a rodada no nível, sem procurar o muro de cada arrumação")
    a = p.parse_args()
    if not petdefense.has_posts(a.lugar):
        raise SystemExit(f"{a.lugar} não tem posto (a sobrevivência fica junto no meio)")
    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    ids = [a.dono] + [int(x) for x in a.ajudantes.split(",") if x.strip()]
    team = [fighter(con, pid, now, i == 0, a.lugar) for i, pid in enumerate(ids)]
    owner_user = con.execute("SELECT user_id FROM pets WHERE id = ?", (a.dono,)).fetchone()[0]
    level = a.nivel or petdefense.load(con, owner_user, a.lugar)["level"]
    names = [f"#{f['pet']} {f['name']}" for f in team]
    print(f"{a.lugar}, nível {level}; o time: " + ", ".join(f"{n} (alcance {f['reach']:.0f}, dano {f['dmg']:.0f}, ritmo {f['rate']:.2f})"
                                                              for n, f in zip(names, team)))
    print("posto: " + ", ".join(f"{k} = {petdefense.post_at(a.lugar, k)}" for k in range(len(petdefense.SLOTS))))
    head = f"{'postos (' + ' / '.join(n.split()[1] for n in names) + ')':32} {'passa':>5} {'vidas':>7} {'tempo':>6} " + \
        " ".join(f"{n.split()[1][:8] + ' g/p':>14}" for n in names) + ("" if a.sem_muro else f" {'muro':>6}")
    print("\n" + head)
    for slots in itertools.permutations(range(len(petdefense.SLOTS)), len(team)):
        arr = placed(team, slots)
        res = petdefense.simulate(a.lugar, level, arr, record=True)
        shots = [sum(1 for s in res["shots"] if s[1] == i and s[4] in (0, 1)) for i in range(len(team))]
        pw = [sum(1 for s in res["powers_log"] if s[1] == i) for i in range(len(team))]
        mark = " (hoje)" if slots == tuple(range(len(team))) else ""
        line = (f"{'/'.join(map(str, slots)) + mark:32} {'sim' if res['passed'] else 'não':>5} {res['lives']:>3}/{res['lives_max']:<3} {res['time']:>6} "
                + " ".join(f"{f'{g}/{q}':>14}" for g, q in zip(shots, pw)))
        if not a.sem_muro:
            line += f" {wall(a.lugar, arr, level):>6}"
        print(line, flush=True)


if __name__ == "__main__":
    main()
