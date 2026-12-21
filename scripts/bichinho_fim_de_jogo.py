"""A régua do fim de jogo do 6.000 (`cardline/petlate.py`, `docs/bichinho-fim-de-jogo-6k.md`): bichinhos de mentira
(`scripts/arena_balance.make`, a árvore de talentos e seis lendários +15, qualidade 50, conjunto inteiro do lugar),
sozinhos, contra a defesa de verdade (`petdefense.simulate`). Não toca no banco.

    uv run python scripts/bichinho_fim_de_jogo.py levas            # quantas levas juntas cada build aguenta
    uv run python scripts/bichinho_fim_de_jogo.py muro             # o muro pelo nível do item (o primeiro nível sem chefão que falha)
    uv run python scripts/bichinho_fim_de_jogo.py joia             # o muro com cada joia na vaga, grau 1 a 3

Como ler: o muro é o primeiro nível **sem chefão** que falha (a busca binária anda bem neles; os chefões com os desafios do
grau quebram a monotonia). As levas juntas param no ritmo, na área e na mordida, não no poder: mais item quase não muda.
"""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from cardline import pet, petdefense, petlate  # noqa: E402,F401  (o pet primeiro: a ordem dos imports do jogo)

PLACE = petlate.PLACES[0]
STATS_OF = {"golpe": "forte", "arcano": "sabio", "tanque": "tanque"}


def fighter(build: str, level: int, item_level: int, place: str = PLACE) -> dict:
    import arena_balance as ab
    kit = ab.tree_kit(build, level)
    row, st, items = ab.make(7, element=kit["element"], level=level, build=STATS_OF[build], paths=kit["paths"],
                             talents=kit["talents"], talent_tree=kit["talent_tree"], gear=(max(1, int(item_level)), "lendario", 50, 15))
    for it in items:
        it["source"] = f"defesa:{place}"
    return petdefense.fighter(row, st, items, ab.NOW, True, place)


def passes(level: int, f: dict, stack: int = 1, jewel: dict | None = None, place: str = PLACE) -> bool:
    return petdefense.simulate(place, level, [f], stack=stack, jewel=jewel)["passed"]


def wall(f: dict, jewel: dict | None = None, lo: int = 4000, hi: int = 8900) -> int:
    """O primeiro nível sem chefão que falha, pela busca binária nos níveis sem chefão."""
    plain = lambda d: d if d % 10 else d + 1  # noqa: E731
    if not passes(plain(lo), f, jewel=jewel):
        return lo
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if passes(plain(mid), f, jewel=jewel) else (lo, mid)
    return plain(hi)


def _levas(spec):
    build, level, item, at = spec
    f, best = fighter(build, level, item), 0
    for k in (1, 2, 3, 4, 5, 8):
        if not passes(at + 1 if at % 10 == 0 else at, f, stack=k):
            break
        best = k
    return f"{build:7} nível {level:4} itens {item:5} no {at:5}: {best} levas juntas"


def _muro(spec):
    build, level, item = spec
    return f"{build:7} nível {level:4} itens {item:5}: muro {wall(fighter(build, level, item))}"


def _joia(spec):
    build, key, tier = spec
    jewel = {"key": key, "tier": tier} if key else None
    return f"{build:7} {key or 'sem joia':12} grau {tier}: muro {wall(fighter(build, 550, 8000), jewel)}"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("parte", choices=("levas", "muro", "joia"))
    p.add_argument("--procs", type=int, default=4)
    a = p.parse_args()
    if a.parte == "levas":
        specs, fn = [(b, 550, i, d) for b in ("golpe", "arcano") for i in (6000, 8500) for d in (3000, 5000, 6500)], _levas
    elif a.parte == "muro":
        specs, fn = [(b, 550, i) for b in ("golpe", "arcano") for i in (6000, 6600, 7000, 8000)], _muro
    else:
        specs = [(b, None, 0) for b in ("golpe", "arcano")]
        specs += [(b, k, t) for b in ("golpe", "arcano") for k in petlate.JEWELS for t in range(1, petlate.TIERS + 1)]
        fn = _joia
    with ProcessPoolExecutor(a.procs) as ex:
        for line in ex.map(fn, specs):
            print(line, flush=True)


if __name__ == "__main__":
    main()
