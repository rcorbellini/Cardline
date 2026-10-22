"""Compara duas rodadas da bancada: a nota de cada caso lado a lado e, carta a carta, o que mudou nos scan.json.

    python scripts/bench/comparar.py data/bench/ANTES data/bench/DEPOIS [--identico]

Com `--identico`, sai com erro se alguma carta mudar (carta, impressão, idioma, foil, início e fim): a prova de um refactor.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

FIELDS = ("card_id", "lang", "foil", "t", "t_end")


def cards(path: Path) -> list[tuple]:
    data = json.loads(path.read_text())
    return [tuple(c.get(f) for f in FIELDS) for c in data["cards"]] + [("unsure", u.get("reason"), u.get("t")) for u in data.get("unsure", [])]


def main() -> None:
    a, b = Path(sys.argv[1]), Path(sys.argv[2])
    same = True
    ra = {r["run"]: r for r in json.loads((a / "resultado.json").read_text())} if (a / "resultado.json").exists() else {}
    rb = {r["run"]: r for r in json.loads((b / "resultado.json").read_text())} if (b / "resultado.json").exists() else {}
    for rid in sorted(set(ra) | set(rb)):
        x, y = ra.get(rid), rb.get(rid)
        def line(r):
            if not r:
                return "—"
            s = r["score"]
            parts = [f"{s['found']}/{s['reachable']}", f"sobram {sum(s['extra'].values())}"]
            for f in ("printing", "lang"):
                if f in s:
                    parts.append(f"{f[:4]} {s[f]['right']}/{s[f]['checked']}")
            parts.append(f"{r.get('seconds', 0) / 60:.1f}min {r.get('peak_gb', 0):.1f}GB")
            return " ".join(parts)
        print(f"#{rid}: {line(x)}  ->  {line(y)}")
        if x and y:
            gone = set(x["score"]["missing"]) - set(y["score"]["missing"])
            new_missing = set(y["score"]["missing"]) - set(x["score"]["missing"])
            if gone: print(f"     achou agora: {sorted(gone)}")
            if new_missing: print(f"     PERDEU: {sorted(new_missing)}")
            ex_a, ex_b = x["score"]["extra"], y["score"]["extra"]
            if ex_a != ex_b: print(f"     sobrando: {ex_a} -> {ex_b}")
        ta, tb = a / str(rid) / "tempo.json", b / str(rid) / "tempo.json"
        if ta.exists() and tb.exists():
            sa = json.loads(ta.read_text()).get("stages", {})
            sb = json.loads(tb.read_text()).get("stages", {})
            top = sorted(set(sa) | set(sb), key=lambda k: -max(sa.get(k, 0), sb.get(k, 0)))[:5]
            if top:
                print("     etapas: " + "; ".join(f"{k} {sa.get(k, 0) / 60:.1f}->{sb.get(k, 0) / 60:.1f}min" for k in top))
        pa, pb = a / str(rid) / "scan.json", b / str(rid) / "scan.json"
        if pa.exists() and pb.exists():
            ca, cb = cards(pa), cards(pb)
            if ca != cb:
                same = False
                diff = [(i, u, v) for i, (u, v) in enumerate(zip(ca, cb)) if u != v][:5]
                print(f"     scan.json difere: {len(ca)} contra {len(cb)} itens; primeiras diferenças: {diff}")
    if "--identico" in sys.argv and not same:
        sys.exit("as rodadas não são idênticas")


if __name__ == "__main__":
    main()
