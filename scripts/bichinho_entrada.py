"""A entrada dos monstrinhos na defesa: quantos caem antes de aparecer na tela e quantos caem logo que aparecem.

    uv run python scripts/bichinho_entrada.py                      # os bichinhos vivos, no lugar e no nível de agora
    uv run python scripts/bichinho_entrada.py --largura 300         # a cena do computador (o celular é ~179)
    uv run python scripts/bichinho_entrada.py --folego 3:2:.3       # outro fôlego: SEGUNDOS:VEZES O GOLPE:VELOCIDADE (0:0:1 tira)

O caminho da página começa fora da cena (`PET_PATHS` em app.js entra em x = -0,05 da largura; no Forte, as tocas também
ficam na beira): aqui a geometria é a mesma da página (a curva de Catmull-Rom com 14 pontos por trecho), e `visivel(lugar)`
diz o `u` (de 0 a 100) em que o centro do monstrinho entra na cena. A Praça (o portão) e a sobrevivência (o meio da cena)
começam visíveis. `petdefense.ENTER` precisa ficar acima desses números: antes dele, nada pega no monstrinho.

Abre o banco só para ler (`mode=ro`). Cada bichinho defende acordado e sozinho, no nível em que a defesa dele está (a
rodada que a página reprisa, sem o chefão de evento). O modelo deixa de fora o time (os amigos batem junto) e o troféu.
"""

from __future__ import annotations

import argparse
import copy
import math
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petdefense, petgear  # noqa: E402

H = 108
PATHS = {  # PET_PATHS do app.js (curve: Catmull-Rom); a Praça e a sobrevivência começam na cena
    "vulcao": ([(-.05, .5), (.16, .5), (.3, .8), (.5, .8), (.62, .52), (.8, .52), (.9, .76), (1.05, .76)], True),
    "praia": ([(-.05, .74), (.18, .58), (.38, .8), (.58, .6), (.78, .8), (1.05, .62)], True),
    "pico": ([(-.05, .48), (.76, .48), (.76, .66), (.24, .66), (.24, .82), (1.05, .82)], False),
    "gruta": ([(-.05, .82), (.3, .82), (.36, .5), (.64, .5), (.7, .82), (1.05, .82)], True),
    "pedreira": ([(-.05, .48), (.32, .48), (.32, .64), (.62, .64), (.62, .8), (1.05, .8)], False),
    "pantano": ([(-.05, .7), (.2, .5), (.42, .78), (.64, .52), (.84, .76), (1.05, .58)], True),
    "geleira": ([(-.05, .8), (.4, .8), (.4, .5), (1.05, .5)], False),
    "dunas": ([(-.05, .6), (.25, .78), (.5, .52), (.75, .78), (1.05, .58)], True),
    "cidadela": ([(-.05, .8), (.18, .8), (.18, .5), (.5, .5), (.5, .8), (.82, .8), (.82, .5), (1.05, .5)], False),
    "forte": ([(1.05, .58), (.5, .58)], False),  # a toca do lado (a de cima entra antes: 5 de 63 px)
}


def _line(pts: list[tuple[float, float]], curve: bool, W: int) -> list[tuple[float, float]]:
    p = [(x * W, y * H) for x, y in pts]
    if not curve:
        return p
    out = []
    for i in range(len(p) - 1):
        p0, p1, p2, p3 = p[max(0, i - 1)], p[i], p[i + 1], p[min(len(p) - 1, i + 2)]
        for k in range(14):
            t = k / 14
            t2, t3 = t * t, t * t * t
            out.append(tuple(.5 * (2 * p1[j] + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                                   + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in (0, 1)))
    out.append(p[-1])
    return out


def visivel(place: str, W: int) -> float:
    """O `u` em que o centro do monstrinho entra na cena (0 onde o caminho já começa dentro)."""
    if place not in PATHS:
        return 0.0
    pts = _line(*PATHS[place], W)
    acc = [0.0]
    for a, b in zip(pts, pts[1:]):
        acc.append(acc[-1] + math.dist(a, b))
    for (a, b), d0, d1 in zip(zip(pts, pts[1:]), acc, acc[1:]):
        if 0 <= b[0] <= W and 0 <= b[1] <= H:
            ax = a[0]
            k = 0.0 if 0 <= ax <= W else (0 - ax) / (b[0] - ax) if ax < 0 else (ax - W) / (ax - b[0])
            return (d0 + k * (d1 - d0)) / acc[-1] * 100
    return 0.0


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--banco", default="data/cardline.db")
    p.add_argument("--largura", type=int, default=179, help="a largura da cena em pixels do desenho (celular ~179, computador ~300)")
    p.add_argument("--folego", help="SEGUNDOS:VEZES:VELOCIDADE do fôlego da entrada (petdefense.ENTRY_*), para comparar")
    a = p.parse_args()
    if a.folego:
        petdefense.ENTRY_SECS, petdefense.ENTRY_K, petdefense.ENTRY_SLOW = (float(v) for v in a.folego.split(":"))

    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    print(f"largura {a.largura}; o u em que o caminho entra na cena: "
          + ", ".join(f"{k} {visivel(k, a.largura):.1f}" for k in PATHS))
    print(f"\n{'bichinho':>8} {'lugar':9} {'nível':>6} {'caem':>5} {'fora':>5} {'≤1 s':>5} {'≤2 s':>5} {'≤3 s':>5} {'mediana':>8} {'passa':>5}")
    tot = [0, 0, 0, 0, 0]
    for row in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE}").fetchall():
        state = copy.deepcopy(pet._open(row, now))
        place = state.get("place")
        if place not in petdefense.OF:
            continue
        state["sleep_until"] = 0.0
        state.pop("trip", None)
        d = con.execute("SELECT level FROM pet_defense WHERE user_id = ? AND place = ?", (row["user_id"], place)).fetchone()
        level = d["level"] if d else 1
        f = petdefense.fighter(row, state, petgear.worn(con, row["id"]), now, True, place)
        res = petdefense.simulate(place, level, [f], record=True)
        u0 = visivel(place, a.largura)
        dead, out, after = 0, 0, []
        for m in res["tracks"]:
            if m["fate"] != "caiu" or m["boss"]:
                continue
            dead += 1
            keys = m["keys"]
            if keys[-1][1] < u0:
                out += 1
                continue
            # quando ele cruzou u0 (o caminho guarda os pontos de mudança de ritmo: interpola)
            seen = keys[0][0]
            for (t0, x0), (t1, x1) in zip(keys, keys[1:]):
                if x1 >= u0:
                    seen = t0 + (t1 - t0) * ((u0 - x0) / (x1 - x0) if x1 > x0 else 0)
                    break
            after.append(m["end"] - seen)
        after.sort()
        n1, n2, n3 = (sum(s <= k for s in after) for k in (1, 2, 3))
        med = after[len(after) // 2] if after else 0
        pc = lambda n: f"{100 * n / dead:4.0f}%" if dead else "   -"  # noqa: E731
        print(f"{row['id']:>8} {place:9} {level:>6} {dead:>5} {pc(out)} {pc(n1)} {pc(n2)} {pc(n3)} {med:>7.1f}s {'sim' if res['passed'] else 'não':>5}")
        for k, v in enumerate((dead, out, n1, n2, n3)):
            tot[k] += v
    if tot[0]:
        print(f"\n{'todos':>8} {'':9} {'':>6} {tot[0]:>5} " + " ".join(f"{100 * v / tot[0]:4.0f}%" for v in tot[1:]))


if __name__ == "__main__":
    main()
