"""A prova da decodificação na GPU: os quadros que o cardline lê saem iguais byte a byte com e sem o NVDEC?

    scripts/perf/isolado.sh .venv/bin/python scripts/bench/nvdec.py SAIDA [IDS...]

Para cada vídeo da bancada (os runs do banco do ~/cardline-bench), lê os quadros com as próprias funções de `video` em três
configurações — o ffmpeg de hoje (imageio), o ffmpeg novo na CPU e o ffmpeg novo com `CARDLINE_HWACCEL=cuda` — e grava o md5
de cada quadro em SAIDA/<config>/<id>.json, um vídeo por vez (uma comparação longa que morre não perde o que já leu). No fim,
compara as três. As leituras cobrem os padrões do código: o vídeo inteiro por taxa (720, 1080 e 1620 px), os quadros-chave, a
taxa do próprio vídeo, trechos com busca por instante (`-ss`, como os recortes, os buracos e o título ao longo) e
`read_frame_at`.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

from cardline import video

BENCH = Path(os.environ.get("CARDLINE_BENCH", Path.home() / "cardline-bench"))
NEW_FFMPEG = os.environ.get("NVDEC_FFMPEG", str(Path.home() / "opt/ffmpeg-8.1.3/bin/ffmpeg"))
IDS = [16, 33, 51, 88, 91, 92, 105, 106, 107, 108, 112]
CONFIGS = {"imageio": {}, "novo-cpu": {"CARDLINE_FFMPEG": NEW_FFMPEG},
           "novo-cuda": {"CARDLINE_FFMPEG": NEW_FFMPEG, "CARDLINE_HWACCEL": "cuda"}}


def video_of(rid: int) -> Path:
    db = sqlite3.connect(f"file:{BENCH / 'data/cardline.db'}?mode=ro", uri=True)
    rel = db.execute("SELECT video FROM runs WHERE id = ?", (rid,)).fetchone()[0]
    return BENCH / "prod-runs" / Path(rel).relative_to("runs")


def md5s(frames) -> list[str]:
    return [hashlib.md5(f.tobytes()).hexdigest() for f in frames]


def reads(info: video.VideoInfo) -> dict[str, list[str]]:
    native = min(info.width, info.height)
    d = info.duration
    out: dict[str, list[str]] = {}
    for side, fps in ((720, 4.0), (1080, 10.0), (1620, 10.0)):
        out[f"inteiro {side}px {fps}fps"] = md5s(video.read_frames(info, min(side, native), fps=fps))
    keys = video.read_keyframes(info, min(1080, native))  # como a detecção chama: None num vídeo longo
    out["chave 1080px"] = md5s(keys) if keys is not None else ["longo"]
    out["taxa do vídeo 1080px, 8 s"] = md5s(video.read_frames(info, min(1080, native), start=d * 0.3, duration=8.0))
    for k in range(5):
        t = d * (0.1 + 0.18 * k)
        out[f"trecho {t:.3f}s 30fps 1080px"] = md5s(video.read_frames(info, min(1080, native), fps=30.0, start=t, duration=1.5))
    for k in range(12):
        t = d * (0.04 + 0.08 * k)
        out[f"quadro em {t:.3f}s nativo"] = md5s([video.read_frame_at(info, t, native)])
    return out


def gpu_decoder_used(path: Path) -> bool:
    """O ffmpeg cai para a CPU em silêncio (é um aviso) se o NVDEC falhar: confere no log detalhado."""
    err = subprocess.run([NEW_FFMPEG, "-v", "verbose", "-hwaccel", "cuda", "-t", "2", "-i", str(path), "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    return "Failed setup" not in err and "hwaccel initialisation returned error" not in err and "cuda" in err.lower()


def main() -> None:
    out = Path(sys.argv[1])
    ids = [int(a) for a in sys.argv[2:]] or IDS
    for rid in ids:
        path = video_of(rid)
        for name, env in CONFIGS.items():
            dest = out / name / f"{rid}.json"
            if dest.exists():
                continue
            for k in ("CARDLINE_FFMPEG", "CARDLINE_HWACCEL"):
                os.environ.pop(k, None)
            os.environ.update(env)
            t0 = time.time()
            info = video.probe(path)
            res = {"video": path.name, "hdr": info.hdr, "size": [info.width, info.height], "reads": reads(info)}
            res["s"] = round(time.time() - t0, 1)
            if name == "novo-cuda":
                res["nvdec"] = gpu_decoder_used(path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(json.dumps(res))
            print(f"#{rid} {name}: {sum(map(len, res['reads'].values()))} quadros em {res['s']} s", flush=True)
    report(out, ids)


def report(out: Path, ids: list[int]) -> None:
    for rid in ids:
        runs = {n: json.loads((out / n / f"{rid}.json").read_text()) for n in CONFIGS}
        base = runs["imageio"]
        line = [f"#{rid} {base['video']} ({'HDR ' if base['hdr'] else ''}{base['size'][0]}x{base['size'][1]})"]
        for n in ("novo-cpu", "novo-cuda"):
            diff = [k for k in base["reads"] if base["reads"][k] != runs[n]["reads"][k]]
            line.append(f"{n}: {'idêntico' if not diff else str(len(diff)) + ' leituras diferentes: ' + '; '.join(diff[:4])}"
                        f" ({runs[n]['s']} s)")
        line.append(f"imageio {base['s']} s; NVDEC usado: {runs['novo-cuda'].get('nvdec')}")
        print("\n  ".join(line), flush=True)


if __name__ == "__main__":
    main()
