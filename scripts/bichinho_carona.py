"""A carona na defesa: o bichinho fraco no lugar de um amigo forte, numa noite juntos e no dia seguinte sozinho. Compara
duas regras (a ideia do dono de 02/12/2026):

- `sobe` (a de hoje): o time luta no nível de quem é a defesa; o fraco sobe um nível por rodada, puxado pelo forte, e
  fica com o recorde;
- `trava` (a proposta): o time luta no nível mais alto de quem está junto; o fraco leva o prêmio daquele nível (um nível
  sincronizado só rende uma vez), mas o nível dele não sobe;
- `mistura`: sobe como hoje, e o prêmio sai no nível mais alto de quem está junto (com o teto do item).

    uv run python scripts/bichinho_carona.py                               # o #114 (sintético) com o #12 na Praça
    uv run python scripts/bichinho_carona.py --fraco 112 --forte 12 --lugar praca --noite 8 --depois 24 --inicio 239

O modelo: rodadas de 100 s (sem o troféu), cada uma com a simulação de verdade (`petdefense.simulate`), nível a nível (o
muro não é monótono: as hordas dos níveis de chefão travam quem tem pouco ritmo); o item do chefão (de dez em dez níveis) é
o `petgear.make` com a sorte do chefão, o teto do nível do bichinho (`petgear.cap`) e o tipo puxado pelo lugar, e o fraco
sobe a peça dele daquele tipo para o nível do item novo, com o conjunto e o efeito que já tinha (a regra só muda o nível
do item; a raridade, o refino e a garantia do épico ficam de fora). Segurando o muro, o `_farm`: moedas e a chance de item a cada 30 rodadas.
O forte começa no nível dele no lugar e sobe até o muro do time. Abre o banco só para ler (`mode=ro`).
"""

from __future__ import annotations

import argparse
import random
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petdefense, petgear  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bichinho_muro import fighter, wall  # noqa: E402


class Weak:
    """O bichinho fraco: o estado, os itens vestidos e o que ganhou."""

    def __init__(self, row, state, items, place, now):
        self.row, self.state, self.items, self.place, self.now = row, dict(state), [dict(i) for i in items], place, now
        self.got = {"itens": 0, "trocas": 0, "moedas": 0, "xp": 0, "nivel_item": []}

    def f(self):
        return fighter(self.row, self.state, self.items, self.now, self.place)

    def lvl(self):
        return pet.level_of(self.state.get("xp", 0))

    def drop(self, rng, worth, luck):
        home = pet.PLACES[self.place].get("element")
        item = petgear.make(rng, worth, luck, home if rng.random() < .5 else None, petgear.cap(self.lvl(), self.now), petgear.favored(home))
        self.got["itens"] += 1
        self.got["nivel_item"].append(item["level"])
        old = next((i for i in self.items if i["kind"] == item["kind"]), None)
        if old is None:
            self.items.append(item)
        elif item["level"] > old["level"]:  # a peça dele no nível novo: o conjunto e o efeito que ele escolheu ficam (o que muda é o nível)
            old["level"] = item["level"]
        else:
            return False
        self.got["trocas"] += 1
        return True

    def reward(self, rng, level, top=0):
        worth = max(level, top) + petdefense.REGIONS.get(self.place, {}).get("start", 0)
        self.got["moedas"] += 1 + min(worth, petdefense.COIN_TOP) // 10
        self.got["xp"] += pet.XP["defesa"]
        self.state["xp"] = self.state.get("xp", 0) + pet.XP["defesa"]
        return self.drop(rng, worth, 1) if level % 10 == 0 else False

    def farm(self, rng, best, rounds):
        changed = False
        for _ in range(rounds // petdefense.FARM_EVERY):
            self.got["moedas"] += 1 + min(best, petdefense.COIN_TOP) // 20
            if rng.random() < petdefense.FARM_GEAR_CAP:
                changed |= self.drop(rng, best, 0)
        return changed


def night(rule, weak, strong_f, start, strong_start, rounds, seed):
    """A noite juntos: devolve o nível do fraco no fim e o nível do forte."""
    rng = random.Random(seed)
    place = weak.place
    team = [weak.f(), strong_f]
    level, strong, paid, held = start, strong_start, start - 1, 0
    for _ in range(rounds):
        at = max(strong if rule == "trava" else level, level)
        ok = petdefense.simulate(place, at, team)["passed"]
        if ok:
            if rule in ("sobe", "mistura"):
                changed = weak.reward(rng, level, strong if rule == "mistura" else 0)
                level += 1
            elif at > paid:
                changed = weak.reward(rng, at)
                paid = at
            else:
                held += 1
                changed = False
            if strong == at or petdefense.simulate(place, strong, [strong_f, team[0]])["passed"]:
                strong += 1
        else:
            held += 1
            changed = False
            if held % petdefense.FARM_EVERY == 0:
                changed = weak.farm(rng, max(at - 1, 0), petdefense.FARM_EVERY)
        if changed:
            team = [weak.f(), strong_f]
    return level, strong


def alone(weak, level, rounds, seed):
    """O dia seguinte sozinho: sobe até o muro e segura."""
    rng = random.Random(seed)
    f = weak.f()
    best = level - 1
    held = 0
    for _ in range(rounds):
        if petdefense.simulate(weak.place, level, [f])["passed"]:
            if weak.reward(rng, level):
                f = weak.f()
            best = level
            level += 1
        else:
            held += 1
            if held % petdefense.FARM_EVERY == 0 and weak.farm(rng, best, petdefense.FARM_EVERY):
                f = weak.f()
    return level, first_fail(weak.place, f, level)


def first_fail(place: str, f: dict, start: int, top: int = 4000) -> int:
    """O muro de verdade de quem sobe sozinho a partir de `start`: o primeiro nível que ele não passa."""
    lv = start
    while lv < top and petdefense.simulate(place, lv, [f])["passed"]:
        lv += 1
    return lv


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--banco", default="data/cardline.db")
    p.add_argument("--fraco", type=int, default=114)
    p.add_argument("--forte", type=int, default=12)
    p.add_argument("--lugar", default="praca")
    p.add_argument("--inicio", type=int, help="o nível do fraco no lugar (padrão: o muro dele sozinho)")
    p.add_argument("--forte-inicio", type=int, help="o nível do forte no lugar (padrão: o do banco)")
    p.add_argument("--noite", type=float, default=8, help="horas juntos")
    p.add_argument("--depois", type=float, default=24, help="horas sozinho depois")
    p.add_argument("--sementes", type=int, default=3)
    a = p.parse_args()

    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    rw = con.execute("SELECT * FROM pets WHERE id = ?", (a.fraco,)).fetchone()
    rs = con.execute("SELECT * FROM pets WHERE id = ?", (a.forte,)).fetchone()
    sw, ss = pet._open(rw, now), pet._open(rs, now)
    strong_f = fighter(rs, ss, petgear.worn(con, rs["id"]), now, a.lugar)
    base = Weak(rw, sw, petgear.worn(con, rw["id"]), a.lugar, now)
    solo = first_fail(a.lugar, base.f(), a.inicio or 1)
    start = a.inicio or solo
    srow = con.execute("SELECT level FROM pet_defense WHERE user_id = ? AND place = ?", (rs["user_id"], a.lugar)).fetchone()
    s_start = a.forte_inicio or (srow["level"] if srow else wall(a.lugar, strong_f))
    R = lambda h: int(h * 3600 / petdefense.LEVEL_TIME)  # noqa: E731
    print(f"fraco #{a.fraco} (nível {base.lvl()}, teto do item {petgear.cap(base.lvl(), now)}), forte #{a.forte}, {petdefense.OF[a.lugar]}")
    print(f"muro do fraco sozinho {solo}; começa no {start}; o forte no {s_start}")
    print(f"{a.noite:g} h juntos ({R(a.noite)} rodadas) e {a.depois:g} h sozinho ({R(a.depois)} rodadas); média de {a.sementes} sementes\n")
    head = f"{'regra':6} {'fim da noite: nível':>19} {'muro':>8} {'itens':>6} {'nív. item':>9} {'moedas':>7} {'xp':>5} | {'dia seguinte: nível':>19} {'muro':>8} {'itens':>6} {'moedas':>7} {'xp':>5}"
    print(head)
    for rule in ("sobe", "trava", "mistura"):
        acc = []
        for s in range(a.sementes):
            weak = Weak(rw, sw, petgear.worn(con, rw["id"]), a.lugar, now)
            lv, _ = night(rule, weak, strong_f, start, s_start, R(a.noite), seed=s)
            g1 = dict(weak.got)
            w1 = first_fail(a.lugar, weak.f(), lv)
            mean_item = sum(g1["nivel_item"]) / len(g1["nivel_item"]) if g1["nivel_item"] else 0
            snap = (lv, w1, g1["itens"], mean_item, g1["moedas"], g1["xp"])
            weak.got = {"itens": 0, "trocas": 0, "moedas": 0, "xp": 0, "nivel_item": []}
            lv2, w2 = alone(weak, lv, R(a.depois), seed=1000 + s)
            acc.append(snap + (lv2 - 1, w2, weak.got["itens"], weak.got["moedas"], weak.got["xp"]))
        m = [sum(x[i] for x in acc) / len(acc) for i in range(len(acc[0]))]
        print(f"{rule:6} {m[0]:>19.0f} {m[1]:>8.0f} {m[2]:>6.1f} {m[3]:>9.0f} {m[4]:>7.0f} {m[5]:>5.0f} | {m[6]:>19.0f} {m[7]:>8.0f} {m[8]:>6.1f} {m[9]:>7.0f} {m[10]:>5.0f}")


if __name__ == "__main__":
    main()
