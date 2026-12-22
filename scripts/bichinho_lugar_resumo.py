"""O resumo da régua C com cada proposta de lugar (`bichinho_lugar.py PROPOSTA geracoes casos --saida C_PROPOSTA.json`): por
proposta, a média nas contas e nos casos da chance de passar (média nos lugares e no principal), dos níveis por dia sozinho e das
moedas do farm; e, por lugar, a chance de passar. O farm do sucessor não pode estacionar (a régua C, o I11).

    python scripts/bichinho_lugar_resumo.py hoje=/tmp/c_hoje.json jeitos=/tmp/c_jeitos.json ...
"""

from __future__ import annotations

import json
import statistics
import sys
from collections import defaultdict


def main() -> None:
    rows = {}
    for arg in sys.argv[1:]:
        name, _, path = arg.partition("=")
        data = json.load(open(path))
        acc = defaultdict(list)
        places = defaultdict(list)
        for conta in data["contas"].values():
            for case, c in conta["casos"].items():
                acc["passa"].append(c["passa"])
                acc["principal"].append(c["principal"])
                acc["sozinho"].append(c["sozinho_dia"])
                acc["moedas"].append(c["farm"]["moedas"][0])
                if case in ("G1", "G2", "G3a"):
                    acc["passa_cedo"].append(c["passa"])
                for p, v in c["ritmo"].items():
                    places[p].append(v)
        rows[name] = ({k: statistics.mean(v) for k, v in acc.items()}, {p: statistics.mean(v) for p, v in places.items()})
    base = next(iter(rows.values()))
    print(f"{'proposta':10} {'passa':>6} {'G1-G3':>6} {'principal':>9} {'níveis/dia':>10} {'moedas':>9}")
    for name, (m, _) in rows.items():
        print(f"{name:10} {m['passa']:6.0%} {m['passa_cedo']:6.0%} {m['principal']:9.0%} {m['sozinho']:10.0f} {m['moedas'] / base[0]['moedas']:9.0%}")
    print("a chance de passar por lugar: " + " | ".join(
        f"{p}: " + " ".join(f"{name} {pl[p]:.0%}" for name, (_, pl) in rows.items()) for p in base[1]))


if __name__ == "__main__":
    main()
