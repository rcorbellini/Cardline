"""As curvas das forças (a sugestão #53 da caixa, 09/12/2026: docs/bichinho-sugestoes/53-curvas.md).

O crítico tem rendimento decrescente (as faixas, `petpower.CRIT_BANDS`): cada ponto efetivo custa mais bruto. A sugestão
pergunta onde mais isso faz falta (o ritmo, o alcance, a defesa). Esta régua mede, sem mexer no jogo, com o banco só
lendo (`mode=ro`), os bichinhos vivos de nível 30 para cima, com os itens vestidos e os talentos:

- `uso`: o que cada força vira na arena (`petarena.fighter`, que é também o lutador dos chefões, `petreunion.brawler`) e
  na defesa (`petdefense.fighter`): o ritmo, o alcance, os passos, o crítico, o acerto e a esquiva contra o treinador, o
  quanto a defesa segura, e o que os talentos somam (a guarda, os espinhos, o roubo de vida, o eco...), com o teto da
  defesa (`petpower.CAPS`) ao lado. O bichinho aparece pelo número, nunca pelo nome do dono;
- `dobra`: o quanto cada força rende ao dobrar e ao dobrar de novo (×1, ×2, ×4 na força treinada), no dano por segundo e
  na vida que aguenta, na arena e na defesa. Com a força linear, a segunda dobra rende parecido com a primeira; com a
  curva (o crítico), bem menos. É a pergunta da sugestão: onde o número cresce sem que cada ponto valha menos.

    uv run python scripts/bichinho_curvas.py uso dobra
    uv run python scripts/bichinho_curvas.py dobra --pet 163

Fica de fora: a rede aprendida (o humor muda o ritmo e o crítico no meio da luta), o tempo do lugar (a régua usa a
Praça para os dois) e o jeito de cada contexto usar o número (a areia da arena cabe o maior alcance, `ZOOM`).
"""

from __future__ import annotations

import argparse
import sqlite3
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petarena, petdefense, petgear, petpower, pettalents  # noqa: E402

DB = Path.home() / "cardline" / "data" / "cardline.db"
PLACE = "praca"
MIN_LEVEL = 30
LABEL = {"forca": "força", "velocidade": "velocidade", "destreza": "destreza", "inteligencia": "inteligência",
         "defesa": "defesa", "vida": "vida"}


def pets(con: sqlite3.Connection, now: float, only: int | None = None) -> list[tuple]:
    """Os bichinhos vivos de nível `MIN_LEVEL` para cima (ou só `only`), com o estado acordado e os itens vestidos."""
    out = []
    for r in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY id").fetchall():
        if only and r["id"] != only:
            continue
        st = pet._open(r, now)
        if st["dead"] or (st.get("level", 0) < MIN_LEVEL and not only):
            continue
        st = dict(st, sleep=None, trip=None)  # acordado e no lugar: a régua quer o lutador, não a hora
        out.append((r, st, petgear.worn(con, r["id"])))
    return out


def arena(r, st, items, now, coach: dict | None = None) -> dict:
    """O lutador da arena e o que ele vira contra o treinador (o Professor Apito): o dano por segundo do golpe e do poder,
    a vida que aguenta (a vida pela parte do golpe dele que passa) e os números de relance. Na `dobra`, o treinador é o do
    bichinho de hoje (`coach`): o do jogo é a média das forças dele, e cresceria junto com a força dobrada."""
    f = petarena.fighter(r, st, items, now, PLACE, "pvp")
    c = coach or petarena.coach(st, now, PLACE)
    crit = petpower.crit(f["crit"])
    hit = petarena.hit_chance(f["dex"], c["vel"])
    golpe = f["dmg"] * (1 + crit * (petarena.CRIT_K + f["critdmg"] - 1)) * petarena.through(c["armor"], False, f["dmg"])
    size = f["splash"] * petpower.POWER_K
    poder = size * petarena.through(c["armor"], True, size) / max(1, f["every"])
    passes = petarena.through(f["armor"], False, c["dmg"]) * (1 - f["guard"]) * petarena.hit_chance(c["dex"], f["vel"])
    return {"dps": f["rate"] * (hit * golpe + poder), "ehp": f["hp_max"] / max(passes, 1e-9), "rate": f["rate"],
            "reach": f["reach"], "speed": f["speed"], "crit": crit, "hit": hit, "dodge": 1 - petarena.hit_chance(c["dex"], f["vel"]),
            "hold": 1 - petarena.through(f["armor"], False, c["dmg"]), "every": f["every"], "f": f}


def defense(r, st, items, now, coach: dict | None = None) -> dict:
    """O lutador da defesa (o dono no posto dele): o dano por segundo do golpe e do poder nos monstrinhos sem casca, e a vida
    que aguenta a mordida da sobrevivência (a guarda e a defesa, `petdefense.simulate`, `bite`)."""
    f = petdefense.fighter(r, st, items, now, True, PLACE)
    golpe = f["dmg"] * (1 + f["crit"] * (1 + f["critdmg"]))
    poder = f["splash"] * petpower.POWER_K / max(1, f["every"])
    passes = (1 - f["guard"] + .5 * f.get("spell_guard", 0.0)) * 100 / (100 + .5 * f["defense"])
    return {"dps": f["rate"] * (golpe + poder), "ehp": f["hp"] / max(passes, 1e-9), "rate": f["rate"], "reach": f["reach"],
            "crit": f["crit"], "slow": f["slow"], "every": f["every"], "f": f}


def _q(xs: list[float]) -> str:
    xs = sorted(xs)
    return f"{xs[0]:9.3g} {statistics.median(xs):9.3g} {xs[-1]:9.3g}"


def cmd_uso(con, now, a) -> None:
    rows = pets(con, now, a.pet)
    A = [arena(*x, now) for x in rows]
    D = [defense(*x, now) for x in rows]
    print(f"== o que as forças viram ({len(rows)} bichinhos vivos de nível {MIN_LEVEL}+; menor, mediana e maior)")
    print(f"{'':30} {'menor':>9} {'mediana':>9} {'maior':>9}")
    for label, xs in (("arena: ritmo (golpes/s)", [x["rate"] for x in A]), ("defesa: ritmo (golpes/s)", [x["rate"] for x in D]),
                      ("arena: alcance", [x["reach"] for x in A]), ("defesa: alcance (o caminho tem 100)", [x["reach"] for x in D]),
                      ("arena: passos/s", [x["speed"] for x in A]),
                      ("arena: crítico efetivo", [x["crit"] for x in A]), ("defesa: crítico efetivo", [x["crit"] for x in D]),
                      ("arena: acerto no treinador", [x["hit"] for x in A]), ("arena: esquiva do treinador", [x["dodge"] for x in A]),
                      ("arena: a defesa segura", [x["hold"] for x in A]), ("defesa: lentidão em volta", [x["slow"] for x in D]),
                      ("arena: poder a cada", [x["every"] for x in A]), ("defesa: poder a cada", [x["every"] for x in D])):
        print(f"{label:30} {_q(xs)}")
    print("\n== o que os talentos e os itens somam (na arena, sem teto; na defesa, com o teto de petpower.CAPS)")
    print(f"{'':12} {'arena: maior':>13} {'quantos > teto':>15} {'teto da defesa':>15}")
    for key in ("guard", "thorns", "lifesteal", "echo", "chill", "disrupt", "taunt", "double", "bleed", "critdmg"):
        xs = [x["f"].get(key, 0.0) for x in A]
        cap = petpower.CAPS.get(key)
        over = sum(v > cap for v in xs) if cap else 0
        print(f"{key:12} {max(xs):13.3f} {over if cap else '—':>15} {cap if cap else '—':>15}")


def _scaled(st: dict, stat: str, k: float) -> dict:
    return dict(st, stats=dict(st["stats"], **{stat: st["stats"][stat] * k}))


def cmd_dobra(con, now, a) -> None:
    rows = pets(con, now, a.pet)
    print(f"== dobrar cada força (×2) e dobrar de novo (×4), em {len(rows)} bichinhos: o dano por segundo (dps) e a vida que aguenta\n"
          f"   (vida). O ganho do ×2 é o menor e o maior entre eles (depende da build: o arcano não usa a força). A curva é o ganho do\n"
          f"   ×4 sobre o do ×2, a mediana dos bichinhos em que a força pesa: 3 é linear (cada ponto vale o mesmo); abaixo de 3, cada\n"
          f"   ponto vale menos (o crítico, nas faixas); acima de 3, cada ponto vale MAIS que o anterior")
    coaches = [petarena.coach(st, now, PLACE) for _, st, _ in rows]
    what = {"forca": "golpe", "velocidade": "ritmo, passos, esquiva", "destreza": "alcance, crítico, acerto",
            "inteligencia": "poder", "defesa": "defesa, lentidão", "vida": "vida"}
    for name, fn in (("arena (e os chefões)", arena), ("defesa", defense)):
        base = [fn(*x, now, c) for x, c in zip(rows, coaches)]
        keep = [i for i, b in enumerate(base) if b["dps"] > 0]  # quem está fora da luta (dormindo de verdade) não entra
        print(f"\n-- {name}")
        print(f"{'força':14} {'dps ×2':>11} {'curva':>6} {'vida ×2':>11} {'curva':>6}   o que ela move")
        for stat in pet.STATS:
            got = {k: [fn(r, _scaled(st, stat, k), it, now, c) for (r, st, it), c in zip(rows, coaches)] for k in (2.0, 4.0)}
            cols = []
            for key in ("dps", "ehp"):
                g2 = [got[2.0][i][key] / base[i][key] for i in keep]
                g4 = [got[4.0][i][key] / base[i][key] for i in keep]
                curves = [(b4 - 1) / (b2 - 1) for b2, b4 in zip(g2, g4) if b2 - 1 > .05]
                cols += [f"{min(g2):5.2f}–{max(g2):<5.2f}", f"{statistics.median(curves):6.2f}" if curves else f"{'—':>6}"]
            print(f"{LABEL[stat]:14} {cols[0]:>11} {cols[1]} {cols[2]:>11} {cols[3]}   {what[stat]}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("parts", nargs="*", default=["uso", "dobra"])
    p.add_argument("--pet", type=int, help="só este bichinho (o número)")
    a = p.parse_args()
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    for part in a.parts:
        {"uso": cmd_uso, "dobra": cmd_dobra}[part](con, now, a)
        print()


if __name__ == "__main__":
    main()
