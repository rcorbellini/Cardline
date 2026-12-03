"""Quem cada chefão pune: o quanto cada build (tanque, golpe, arcano) perde do dano, sozinha, contra o chefão inteiro (o
ataque, o momento e o golpe que tira vida) em vez do mesmo chefão parado. É a régua da identidade de cada um (o Kraken é
o anti-golpe: o dono, 02/12/2026).

    uv run python scripts/bichinho_chefao_builds.py                       # os doze chefões
    uv run python scripts/bichinho_chefao_builds.py --chefao praia --ajuste 'kraken={"ink": [.75, 4]}'

O modelo: o evento (as forças igualadas, `EVENT_STATS`; itens no nível 30), as builds de `scripts/arena_balance.py`
(`BUILD_KITS`, nível `--nivel`), cada uma com um elemento que nem vence nem perde para o do chefão, a fase `--fase`, sem
as mecânicas da semana, a média de `--rodadas` sementes (o nível da rodada muda o sorteio). A coluna "pune" é a build que mais perde.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import petdefense as D  # noqa: E402
from scripts.bichinho_chefao_golpe import BUILDS, felt, fighter  # noqa: E402


def dmg(place: str, f: dict, live: bool, phase: int, seed: int) -> tuple[float, int]:
    spec = D.BOSSES[place]
    ev = {"skill": spec["skill"] if live else "nada", "key": spec["key"] if live else None, "phase": phase, "element": spec.get("element")}
    if live:
        ev |= D.boss_strike(spec["key"])
    res = D.simulate(place, D.EVENT_LEVEL + seed, [f], event=ev, siege=True)  # o nível muda a semente (a vida do chefão de evento não)
    return felt(place, res["combo_by"], res["combo_dmg"], res["solo_dmg"]), res.get("falls", 0)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nivel", type=int, default=75)
    ap.add_argument("--fase", type=int, default=1, choices=(1, 2, 3))
    ap.add_argument("--rodadas", type=int, default=3)
    ap.add_argument("--chefao", help="só estes lugares, separados por vírgula (praia,vulcao)")
    ap.add_argument("--ajuste", action="append", default=[], metavar="CHAVE=JSON", help="troca o BOSS_TUNE de um chefão ({} tira)")
    ap.add_argument("--garra", choices=("hoje", "tinta", "nenhum"), default="hoje",
                    help="o golpe que erra dá garra: hoje (sempre), tinta (o erro na tinta não dá) ou nenhum (erro nenhum dá)")
    a = ap.parse_args()
    D.INK_GARRA, D.MISS_GARRA = a.garra == "hoje", a.garra != "nenhum"
    for aj in a.ajuste:
        key, _, val = aj.partition("=")
        D.BOSS_TUNE[key] = json.loads(val)
    places = a.chefao.split(",") if a.chefao else list(D.BOSSES)
    print(f"O evento, fase {a.fase}, o erro com garra: {a.garra}: o quanto cada build perde contra o chefão inteiro (as quedas na rodada)")
    head = f"{'chefão':<22} {'resposta':<9} " + " ".join(f"{b:>12}" for b in BUILDS) + "  pune"
    print(head + "\n" + "-" * len(head))
    for place in places:
        spec = D.BOSSES[place]
        cells, lost = [], {}
        for b in BUILDS:
            f = fighter(b, place, "evento", a.nivel, 30)
            base = live = falls = 0.0
            for s in range(a.rodadas):
                base += dmg(place, f, False, a.fase, s)[0]
                d, n = dmg(place, f, True, a.fase, s)
                live += d
                falls += n
            lost[b] = 1 - live / base if base else 0.0
            cells.append(f"{lost[b]:>8.0%} {falls / a.rodadas:>2.0f}x")
        worst = max(lost, key=lost.get)
        print(f"{spec['label']:<22} {D.MOMENTS.get(spec['key'], {}).get('answer', '-'):<9} " + " ".join(cells) + f"  {worst}")


if __name__ == "__main__":
    main()
