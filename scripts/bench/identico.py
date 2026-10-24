"""Duas rodadas da bancada que têm de sair idênticas (a classe A), campo a campo: cada carta e cada item para conferir, fora o que é
só caminho de arquivo ou vem depois do scan (o preço). Mais estrito que `comparar.py --identico`, que olha a carta, a impressão,
o idioma, a foil, o início e o fim.

    python scripts/bench/identico.py data/bench/ANTES data/bench/DEPOIS 88 92 105 ...

Sai com erro se algum caso mudar, listando os campos que mudaram.
"""

import json
import sys
from pathlib import Path

SKIP = {"crop", "price_usd", "price_key", "view", "clip"}  # caminhos e o que vem depois do scan


def norm(x):
    if isinstance(x, dict):
        return {k: norm(v) for k, v in sorted(x.items()) if k not in SKIP}
    if isinstance(x, list):
        return [norm(v) for v in x]
    if isinstance(x, float):
        return round(x, 4)
    return x


def main() -> None:
    a, b = Path(sys.argv[1]), Path(sys.argv[2])
    bad = 0
    for rid in sys.argv[3:]:
        x, y = (json.loads((d / rid / "scan.json").read_text()) for d in (a, b))
        diffs = []
        for field in ("cards", "unsure", "sets", "weak_sets", "album"):
            p, q = norm(x.get(field)), norm(y.get(field))
            if p == q:
                continue
            if isinstance(p, list) and isinstance(q, list) and len(p) == len(q):
                for k, (u, v) in enumerate(zip(p, q)):
                    if u != v:
                        keys = sorted(k2 for k2 in set(u) | set(v) if u.get(k2) != v.get(k2)) if isinstance(u, dict) else ["valor"]
                        diffs.append(f"{field}[{k}] {u.get('name', '') if isinstance(u, dict) else ''}: {', '.join(keys)}")
            else:
                diffs.append(f"{field}: {len(p or [])} -> {len(q or [])}")
        bad += bool(diffs)
        print(f"#{rid}: {'idêntico' if not diffs else 'DIFERENTE'} ({len(x['cards'])} cartas, {len(x.get('unsure', []))} para conferir)")
        for d in diffs[:15]:
            print("   ", d)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
