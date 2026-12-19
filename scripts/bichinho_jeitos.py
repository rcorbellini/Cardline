"""A régua do jeito (o motor das inclinações, `petlean`): cada traço de nascença e cada Marca, sozinho, num bichinho igual ao
gêmeo sem nada, no desafio (um contra um) e na arena (seis na areia). Mede o que ele faz (a fração de cada jogada que valeu,
`ataca`, `defende`, `especial`, `hesita`), quantas vezes o jeito trocou a jogada e quanto ele vence, contra o gêmeo.

O que se espera: cada traço muda o que ele faz de um jeito que dá para ver, e nenhum vira o melhor em tudo (o dono, em
19/12/2026: bom num contexto, ruim noutro, nunca "+25% de dano").

    uv run python scripts/bichinho_jeitos.py              # 200 lutas por jeito e lugar
    uv run python scripts/bichinho_jeitos.py --lutas 400
"""

from __future__ import annotations

import argparse
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import arena_balance as AB  # noqa: E402

from cardline import petarena, petbirth, petlean, petmoments  # noqa: E402

LEVEL = 60
MOVES = ("ataca", "defende", "especial", "hesita")


def _spec(seed: int) -> dict:
    return dict(seed=seed, level=LEVEL, gear=dict(AB.TREE_LEVELS)[LEVEL],
                build="equilibrado", learned={}, **AB.tree_kit("golpe", LEVEL, element="mare"))


def _one(seed: int, lean: str | None, now: float):
    row, st, items = AB.make(**_spec(seed))
    st["birth"] = {"traits": [lean] if lean in petbirth.TRAITS else []}
    st["moments"] = {"marks": {lean: {"at": 0}}} if lean in petmoments.MARKS else {}
    return petarena.fighter(row, st, items, now)


def _fights(args) -> dict:
    lean, n, arena = args
    out = {"moves": dict.fromkeys(MOVES, 0), "jeito": 0, "wins": 0, "n": n, "abate": 0, "ajuda": 0}
    for k in range(n):
        now = AB.NOW + k * 600
        seed = 7000 + k
        if arena:  # seis na areia: ele e cinco gêmeos de outras sementes, todos do mesmo nível
            fs = [_one(seed, lean, now)] + [_one(90_000 + 10 * k + j, None, now) for j in range(5)]
            side = petarena.pacts(fs, k)
            winners, replay = petarena.brawl(fs, side, now, k, petarena.TIME, last=True)
            acts = petarena.score(replay, side, winners[0] if winners else None)[0]
            out["abate"] += acts["abate"]
            out["ajuda"] += acts["ajuda"]
        else:
            fs = [_one(seed, lean, now), _one(90_000 + k, None, now)]
            side = petarena.pacts(fs, k, (0, 1))
            winners, _ = petarena.brawl(fs, side, now, k, petarena.TIME, last=True, hunt=True)
        out["wins"] += 0 in winners[:1]
        for key, v in fs[0]["seen"].items():
            _, _, did, why, _ = key.split("|")
            out["moves"][did] += v
            out["jeito"] += v if why == "jeito" else 0
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lutas", type=int, default=200)
    a = p.parse_args()
    leans = [None] + list(petlean.LEANS)
    with ProcessPoolExecutor() as pool:
        for arena in (False, True):
            rows = dict(zip(leans, pool.map(_fights, [(x, a.lutas, arena) for x in leans])))
            base = rows[None]
            tot = sum(base["moves"].values()) or 1
            print(f"\n== {'Arena (seis na areia)' if arena else 'Desafio (um contra um)'}: {a.lutas} lutas cada")
            print(f"{'jeito':16} " + " ".join(f"{m:>9}" for m in MOVES) + f" {'trocou':>7} {'vence':>6}" + (f" {'abates':>7} {'ajudas':>7}" if arena else ""))
            for lean, r in rows.items():
                t = sum(r["moves"].values()) or 1
                cells = []
                for m in MOVES:
                    share = r["moves"][m] / t
                    cells.append(f"{share:5.0%}" + (f"{share - base['moves'][m] / tot:+4.0%}"[:4] if lean else "    "))
                line = f"{(lean or 'gêmeo sem nada'):16} " + " ".join(f"{c:>9}" for c in cells)
                line += f" {r['jeito'] / t:7.0%} {r['wins'] / r['n']:6.0%}"
                if arena:
                    line += f" {r['abate'] / r['n']:7.2f} {r['ajuda'] / r['n']:7.2f}"
                print(line)


if __name__ == "__main__":
    main()
