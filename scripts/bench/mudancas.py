"""O que mudou de uma rodada da bancada para outra nas decisões que o OCR toca (a impressão, o idioma, a foil), carta a carta, com
o gabarito quando ele diz e o rodapé recortado de cada carta que mudou, para conferir de olho (a estrela da foil, o número).

    python scripts/bench/mudancas.py data/bench/ANTES data/bench/DEPOIS PASTA_DOS_RECORTES 88 92 105 ...
"""

import json
import sys
import unicodedata
from pathlib import Path

import cv2

GABARITOS = Path(__file__).resolve().parents[2] / "bench" / "gabaritos"


def key(name: str) -> str:
    face = name.split(" // ")[0]
    return "".join(ch for ch in unicodedata.normalize("NFKD", face).encode("ascii", "ignore").decode().lower() if ch.isalnum())


def main() -> None:
    a, b, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    for rid in sys.argv[4:]:
        x, y = (json.loads((d / rid / "scan.json").read_text()) for d in (a, b))
        gab: dict[str, list] = {}
        if (GABARITOS / f"{rid}.json").exists():
            for c in json.loads((GABARITOS / f"{rid}.json").read_text())["cards"]:
                gab.setdefault(key(c["name"]), []).append({k: c.get(k) for k in ("printing", "lang", "foil") if c.get(k) is not None})
        for k, (c, d) in enumerate(zip(x["cards"], y["cards"])):
            changed = {f: (c.get(f), d.get(f)) for f in ("set", "number", "lang", "foil") if c.get(f) != d.get(f)}
            if not changed:
                continue
            img = cv2.imread(str(b / rid / d["crop"])) if d.get("crop") else None
            name = f"{rid}-{k:02d}-{key(d['name'])[:20]}.png"
            if img is not None:
                h = img.shape[0]
                cv2.imwrite(str(out / name), cv2.resize(img[int(h * 0.88):h, :], None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC))
            print(f"#{rid} {d['name']} ({d['t']} s): {changed} · gabarito: {gab.get(key(d['name']), '—')} · {name}")


if __name__ == "__main__":
    main()
