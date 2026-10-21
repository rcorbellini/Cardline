"""Os trechos sem carta firme de uma pilha já identificada, olhados com o código deste worktree (o título lido e a reconferência,
`pile.inspect_holes`), sem refazer o scan: mostra o que entraria na lista e o que viraria carta não identificada.

    PYTHONPATH=$PWD ~/cardline/.venv/bin/python scripts/perf/diag_buracos.py prod-runs/u1/88/scan.json prod-runs/u1/88/track.json VIDEO

Os trechos são aproximados: as cartas saem do scan.json (o início) e do track.json (o último quadro em que a carta aparece no
lugar da pilha). Um trecho pode cair dentro de uma carta que a reconferência achou; o scan de verdade não tem esse trecho."""
import json, sqlite3, sys, time
from pathlib import Path
import numpy as np
from cardline import pile
from cardline.config import load_settings
from cardline.video import probe

scan_p, track_p, video_p = map(Path, sys.argv[1:4])
s = load_settings()
con = sqlite3.connect(f"file:{s.db_path}?mode=ro", uri=True)
scan = json.loads(scan_p.read_text()); track = json.loads(track_p.read_text())
fps = scan["analysis_fps"]
quad = np.median(np.float32([c["quad"] for c in scan["cards"] if c.get("quad")]), axis=0).tolist()
cards = sorted(scan["cards"], key=lambda c: c["t"])
names_of = {r[0]: r[1] for r in con.execute("select id, name from cards where game='magic'")}
by_frame = {round(fr["t"] * fps): fr for fr in track}
events = []
for k, c in enumerate(cards):
    start = round(c["t"] * fps)
    stop = round(cards[k + 1]["t"] * fps) if k + 1 < len(cards) else max(by_frame) + 1
    seen = [i for i in range(start, stop) if any(names_of.get(m["card"]) == c["name"] and pile.iou(m["quad"], quad) >= pile.ON_PILE
                                                 for m in by_frame.get(i, {}).get("matches", []))]
    events.append({"card": c["card_id"], "frames": [{"i": start}, {"i": max(seen) if seen else start}]})
entries = {}
def card_of(cid):
    if cid not in entries:
        row = con.execute("select set_code from cards where id = ?", (cid,)).fetchone()
        entries[cid] = (cid, row[0] if row else None)
    return entries[cid]
records = [{"i": i, "grid": by_frame[i]["matches"]} for i in sorted(by_frame)]
info = probe(video_p)
t0 = time.time()
spans = pile.holes(events, fps)
print(f"{len(spans)} buracos: {[(round(a / fps, 1), round(b / fps, 1)) for a, b in spans]}", flush=True)
out = pile.inspect_holes(s, info, con, "magic", records, events, quad, card_of, scan["sets"], fps, 1620, 12000,
                         lambda f, m: None)
for h in out:
    t = f"{h['start'] / fps:5.1f}-{h['end'] / fps:5.1f}s"
    if "card_id" in h:
        r = con.execute("select name, set_code, number from cards where id = ?", (h["card_id"],)).fetchone()
        print(f"  {t} CARTA {r[0]} ({r[1][4:]} {r[2]}) pelo {h['by']}, {h['points']} pontos", flush=True)
    else:
        sug = [con.execute("select name, set_code from cards where id = ?", (x["card_id"],)).fetchone() for x in h["suggestions"]]
        print(f"  {t} NÃO IDENTIFICADA, sugestões: {[(n, c[4:], x['by']) for (n, c), x in zip(sug, h['suggestions'])]}", flush=True)
print(f"{time.time() - t0:.0f}s", flush=True)
