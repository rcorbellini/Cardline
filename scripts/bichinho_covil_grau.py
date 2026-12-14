"""O covil pelo grau (o pacote 3 do motor único, 14/12/2026): a beira de cada bichinho em cada chefão, antes e depois.

Até 14/12 o bichinho entrava no covil nivelado, e a força dele (o dano e a vida medidos pelo lutador da defesa, em vezes os
do nivelado: `petreunion.force`) multiplicava o dano depois da defesa do chefão. Com o pacote 3 ele entra de verdade, na
escala do muro (o perfil "covil" do lutador), e quem cresce com o grau é o chefão (`petreunion.lair_ref`). Esta régua mede
o que muda para cada bichinho, chefão a chefão, com o motor do jogo (`petlive._member`, `petreunion.fight` e
`petlive.free_points`, as funções que o jogo usa), e roda no código de qualquer pasta (`--codigo`): a de antes (a cópia
publicada) e a de agora.

    uv run python scripts/bichinho_covil_grau.py beira --salvar ANTES.json --codigo ~/cardline-releases/c56a0b7
    uv run python scripts/bichinho_covil_grau.py beira --salvar DEPOIS.json
    uv run python scripts/bichinho_covil_grau.py comparar ANTES.json DEPOIS.json

- **A beira:** o grau mais alto que o bichinho derruba sozinho dentro da hora do chamado (`petlair.STAY`), na fase 1 e na
  semente 0 (a busca), como a régua de 07/12 (`bichinho_covil_solto.py`). Na beira, a luta inteira: a vida cai de terço em
  terço, cada terço na fase dele, pela média de `--sementes` rodadas; as rodadas e as quedas por rodada.
- **O que fica de fora:** as mecânicas da semana e o Furioso, a sala com mais de um (o grupo), a chegada aos poucos, o sono
  e a fome no meio da hora.

O banco abre só para ler (`mode=ro`). O bichinho aparece pelo número, nunca pelo nome do dono.
"""

from __future__ import annotations

import argparse
import copy
import json
import math
import sqlite3
import statistics
import sys
import time
from pathlib import Path


def _code() -> None:
    """O código da pasta de `--codigo` (antes do `import cardline`): a régua mede o jogo daquela cópia."""
    if "--codigo" in sys.argv:
        sys.path.insert(0, str(Path(sys.argv[sys.argv.index("--codigo") + 1]).expanduser().resolve()))
    else:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


_code()

from cardline import pet, petgear, petlair, petlive, pettalents  # noqa: E402
from cardline import petdefense as D  # noqa: E402
from cardline import petreunion as R  # noqa: E402

DB = Path.home() / "cardline" / "data" / "cardline.db"
L = D.LEVEL_TIME
CAP = petlair.STAY / L  # as rodadas da hora do chamado
NO_AFF = {"keys": []}
TOP = 1000  # o grau mais alto que a busca experimenta


def load(con: sqlite3.Connection, now: float, level_min: int, only: list[int]) -> list[tuple]:
    """Os bichinhos vivos de nível `level_min` para cima, fora do rancho, acordados e em casa."""
    out = []
    for row in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY id").fetchall():
        if only and row["id"] not in only:
            continue
        st = pet._open(row, now)
        if st.get("dead") or (row["place"] in (None, "rancho") and not only):
            continue
        if pet.level_of(st.get("xp", 0)) < level_min:
            continue
        st = copy.deepcopy(st)
        st["sleep_until"] = 0.0
        st.pop("trip", None)
        st.pop("called", None)
        out.append((row, st))
    return out


class Covil:
    """Um bichinho no covil de um chefão: o lutador do jogo (`petlive._member`) e a rodada sozinho num grau."""

    def __init__(self, con: sqlite3.Connection, row: sqlite3.Row, state: dict, place: str, now: float):
        self.row, self.place = row, place
        F = {"kind": "chefao", "place": place, "free": True, "lair": True, "queen": False, "synced": False}
        self.m = petlive._member(con, F, row, dict(state, place=place), now)
        spec = D.BOSSES[place]
        self.bros = [{"k": 0, "slot": 0, "place": place, "key": spec["key"], "label": spec["label"], "element": spec.get("element"),
                      "role": R.ROLE_OF[place], "hp": 1.0, "hp_max": 1.0, "alive": True, "power": 1.0}]
        self._c: dict = {}

    def round(self, tier: int, phase: int, seed: int) -> tuple[float, float]:
        """Uma rodada sozinho no grau: o quanto a vida do grau cai (`petlive.free_points`) e as quedas."""
        if (tier, phase, seed) not in self._c:
            ref = R.lair_ref(petlair.level(tier)) | {"rounds": petlair.ROUNDS}
            ev = R.solo_event(self.place, NO_AFF, phase, False, ref)
            m = copy.deepcopy(self.m)
            res = R.fight([m], [0], [True], copy.deepcopy(self.bros), f"covil-grau:{self.row['id']}:{seed}", 1.0, L, event=ev)
            a = {"pets": [m], "crowd": 1, "event": ev, "hp_max": petlair.tier_hp(self.place, tier)}
            self._c[tier, phase, seed] = (sum(petlive.free_points(a, res, L).values()), float(res["pets"][0]["falls"]))
        return self._c[tier, phase, seed]

    def fells(self, tier: int) -> bool:
        pts = self.round(tier, 1, 0)[0]
        return pts > 0 and petlair.tier_hp(self.place, tier) / pts <= CAP

    def edge(self) -> int:
        """A beira: o grau mais alto que ele derruba sozinho na hora (0 se nem o I cai)."""
        if not self.fells(1):
            return 0
        lo, hi = 1, 2
        while hi <= TOP and self.fells(hi):
            lo, hi = hi, hi * 2
        hi = min(hi, TOP + 1)
        while hi - lo > 1:
            mid = (lo + hi) // 2
            lo, hi = (mid, hi) if self.fells(mid) else (lo, mid)
        return lo

    def course(self, tier: int, seeds: int) -> dict:
        """A luta inteira no grau: as rodadas (de terço em terço, cada terço na fase dele) e as quedas por rodada."""
        H = petlair.tier_hp(self.place, tier)
        rounds = falls = 0.0
        for phase in (1, 2, 3):
            got = [self.round(tier, phase, s) for s in range(seeds)]
            pts = statistics.fmean(g[0] for g in got)
            if pts <= 0:
                return {"rounds": math.inf, "falls": statistics.fmean(g[1] for g in got)}
            r = H / 3 / pts
            rounds += r
            falls += statistics.fmean(g[1] for g in got) * r
        return {"rounds": rounds, "falls": falls / rounds}


def cmd_beira(con, now, a) -> None:
    out = {"code": str(Path(R.__file__).resolve().parents[1]), "when": now, "pets": {}}
    ref = json.loads(Path(a.graus).read_text())["pets"] if a.graus else None
    t0 = time.time()
    for row, st in load(con, now, a.nivel, a.pet):
        mine = {}
        for place in petlair.bosses():
            c = Covil(con, row, st, place, now)
            e = c.edge()
            mine[place] = {"edge": e} | ({f"t{k}": c.course(e + k, a.sementes) for k in (0, 1)} if e else {})
            old = (ref or {}).get(str(row["id"]), {}).get("places", {}).get(place, {}).get("edge")
            if old:  # os graus da beira de antes, para comparar no mesmo grau
                mine[place] |= {f"a{k}": c.course(old + k, a.sementes) | {"tier": old + k} for k in (0, 1)}
        out["pets"][row["id"]] = {"level": pet.level_of(st.get("xp", 0)), "lean": pettalents.lean(st) or "-", "places": mine}
        edges = [v["edge"] for v in mine.values()]
        print(f"#{row['id']:<4} nível {out['pets'][row['id']]['level']:>4} {out['pets'][row['id']]['lean']:<7} "
              f"beira {min(edges)}–{max(edges)} (mediana {statistics.median(edges):g})  [{time.time() - t0:.0f} s]", flush=True)
    if a.salvar:
        Path(a.salvar).write_text(json.dumps(out))
        print(f"gravado em {a.salvar}")


def cmd_comparar(con, now, a) -> None:
    before, after = (json.loads(Path(x).read_text()) for x in a.arquivos)
    print(f"antes: {before['code']}\ndepois: {after['code']}\n")
    print("a beira (o grau mais alto que cai sozinho na hora) e, nela, as rodadas e as quedas por rodada; a mediana dos chefões\n")
    print(f"{'bichinho':>8} {'nível':>5} {'trilha':<7} | {'beira antes':>11} {'depois':>7} {'Δ grau':>13} | "
          f"{'rodadas na beira de antes':>25} | {'quedas':>12}")
    deltas, ratios, by_lean, by_boss, up1, rs1, falls0 = [], [], {}, {}, [], [], []
    for pid, b in before["pets"].items():
        if pid not in after["pets"]:
            continue
        aft = after["pets"][pid]
        ds, rs, fa, fb = [], [], [], []
        for place, x in b["places"].items():
            y = aft["places"][place]
            d = y["edge"] - x["edge"]
            ds.append(d)
            by_boss.setdefault(place, []).append(d)
            if x["edge"] and "t0" in x:
                # no grau que era a beira de antes (`a0`, com `--graus`; sem ele, só quando a beira não mudou)
                same = y.get("a0") or (y.get("t0") if y["edge"] == x["edge"] else None)
                if same and same["rounds"] < math.inf and x["t0"]["rounds"] < math.inf:
                    rs.append(same["rounds"] / x["t0"]["rounds"])
                    fb.append(x["t0"]["falls"])
                    fa.append(same["falls"])
                up = y.get("a1")
                if up and x.get("t1"):
                    up1.append((x["t1"]["falls"], up["falls"]))
                    if up["rounds"] < math.inf and x["t1"]["rounds"] < math.inf:
                        rs1.append(up["rounds"] / x["t1"]["rounds"])
        deltas += ds
        ratios += rs
        falls0 += list(zip(fb, fa))
        by_lean.setdefault(b["lean"], []).extend(ds)
        print(f"{'#' + pid:>8} {b['level']:>5} {b['lean']:<7} | {statistics.median([x['edge'] for x in b['places'].values()]):>11g} "
              f"{statistics.median([y['edge'] for y in aft['places'].values()]):>7g} "
              f"{statistics.median(ds):>+5g} ({min(ds):+d}…{max(ds):+d}) | "
              f"{(f'{statistics.median(rs):.2f}' if rs else '-'):>25} | "
              f"{(statistics.median(fb) if fb else 0):>5.1f} → {(statistics.median(fa) if fa else 0):<5.1f}")
    print("\npor trilha (Δ grau, a mediana e a faixa):")
    for lean, ds in sorted(by_lean.items()):
        print(f"- {lean:<7} {statistics.median(ds):+g} ({min(ds):+d}…{max(ds):+d}), {len(ds)} pares")
    print("\npor chefão (Δ grau, a mediana e a faixa):")
    for place, ds in by_boss.items():
        key = D.BOSSES[place]["key"]
        print(f"- {key:<13} {statistics.median(ds):+g} ({min(ds):+d}…{max(ds):+d})")
    n = len(deltas)
    print(f"\ntodos: {n} pares; a mesma beira em {sum(d == 0 for d in deltas)}, a um grau em {sum(abs(d) <= 1 for d in deltas)}, "
          f"a dois em {sum(abs(d) <= 2 for d in deltas)}; a mediana {statistics.median(deltas):+g} ({min(deltas):+d}…{max(deltas):+d})")
    def band(f: float) -> int:  # quase não cai, cai às vezes, só cai
        return 0 if f < 1 else 1 if f < 5 else 2

    for name, rr, ff in (("na beira de antes", ratios, falls0), ("um grau acima", rs1, up1)):
        if rr:
            inside = sum(1 for x in rr if .5 <= x <= 2) / len(rr)
            print(f"{name}: as rodadas (depois ÷ antes) na mediana {statistics.median(rr):.2f}, de {min(rr):.2f} a {max(rr):.2f}, "
                  f"entre a metade e o dobro em {inside:.0%} de {len(rr)}", end="")
        if ff:
            same = sum(band(x) == band(y) for x, y in ff) / len(ff)
            print(f"; as quedas por rodada {statistics.median([x for x, _ in ff]):.1f} → {statistics.median([y for _, y in ff]):.1f} "
                  f"(a mediana), na mesma faixa em {same:.0%}", end="")
        print()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("parte", choices=("beira", "comparar"))
    p.add_argument("arquivos", nargs="*", help="em `comparar`: o de antes e o de depois")
    p.add_argument("--codigo", help="a pasta do código a medir (a cópia publicada de antes, por exemplo)")
    p.add_argument("--salvar", help="em `beira`: grava o resultado neste arquivo")
    p.add_argument("--constantes", default="", help="em `beira`: experimenta constantes do petreunion, como LAIR_MID=100,LAIR_DPS=41")
    p.add_argument("--graus", help="em `beira`: o arquivo de antes; mede também nos graus da beira dele (e no seguinte)")
    p.add_argument("--pet", type=int, action="append", default=[], help="só estes bichinhos (o número)")
    p.add_argument("--nivel", type=int, default=30, help="o nível mínimo")
    p.add_argument("--sementes", type=int, default=2)
    a = p.parse_args()
    for kv in filter(None, a.constantes.split(",")):
        k, v = kv.split("=")
        setattr(R, k, float(v))
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    {"beira": cmd_beira, "comparar": cmd_comparar}[a.parte](con, now, a)


if __name__ == "__main__":
    main()
