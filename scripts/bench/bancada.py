"""A bancada de vídeos-chave: roda o "Identificar cartas" do código DESTE worktree nos vídeos da produção que têm gabarito
(`bench/gabaritos/<id>.json`) e dá a nota de cada um contra o gabarito: as cartas achadas, as que faltam e as que sobram,
a impressão, o idioma, os itens para conferir, o tempo e o pico de memória.

    scripts/perf/isolado.sh env PYTHONPATH=$PWD ~/cardline/.venv/bin/python scripts/bench/bancada.py [ID ...] [--contra DIR]

Cada caso roda num processo próprio (o tempo e a memória são dele, e o reconhecimento parte sempre do mesmo estado), com os
sets que a produção detectou (`sets.json`) e as opções da pipeline, como o replay. A saída fica em data/bench/<data-hora>/:
o scan.json de cada caso e o resultado.md com a tabela. `--contra` compara com uma rodada anterior. `--nota DIR` só refaz a
nota de uma rodada (sem rodar o scan de novo). `--de ETAPA --origem DIR` recomeça cada caso no ponto guardado de uma rodada
anterior (`scan.RECIPE`, as etapas com `resume`: `events`, logo depois de ler o vídeo, ou `assemble`, depois da pilha): o
experimento no título, no rodapé ou nos buracos roda em minutos. Ele mede só o que vem depois do ponto: a validação de uma
mudança continua sendo a rodada inteira. Só vídeos do dono: os de contas grátis ficam fora de testes e textos.
"""

from __future__ import annotations

import collections
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GABARITOS = ROOT / "bench" / "gabaritos"
MEMORY_GB = 24.0  # a memória livre que o scan enxerga (o orçamento de pontos por carta sai dela): fixa, para a bancada repetir


def key(name: str) -> str:
    """O nome para comparar: sem acento, sem pontuação, sem caixa (a face da frente das cartas de duas faces)."""
    face = name.split(" // ")[0]
    return "".join(ch for ch in unicodedata.normalize("NFKD", face).encode("ascii", "ignore").decode().lower() if ch.isalnum())


def card_name(c: dict) -> str:
    return c["name"] + (f" - {c['version']}" if c.get("version") and c.get("game", "") == "lorcana" else "")


def printing(code: str, number: str) -> str:
    c = code.split("-", 1)[-1].upper()
    if c == "PLST" and "-" in number:  # a reimpressão da The List mostra o rodapé da original
        c, number = number.split("-", 1)
    return f"{c.upper()} {number}"


def run_case(rid: int, out: Path, begin: str | None = None, origin: Path | None = None) -> None:
    """Roda o scan de um caso (no processo de agora) e grava o scan.json e o tempo em `out`. Com `begin`, recomeça no estado que
    a rodada `origin` guardou antes daquela etapa."""
    import sqlite3

    from cardline import resume, scan
    from cardline.config import load_settings

    gb = float(os.environ.get("BANCADA_MEMORIA_GB", MEMORY_GB))
    scan._mem_available = lambda: int(gb * 2**30)
    settings = load_settings()
    db = sqlite3.connect(f"file:{settings.db_path}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    run = db.execute("SELECT user_id, kind, game, video, set_hint, options FROM runs WHERE id = ?", (rid,)).fetchone()
    options = json.loads(run["options"] or "{}")
    prod = settings.root / "prod-runs" / f"u{run['user_id']}" / str(rid)
    saved = resume.meta(origin / str(rid), begin) if begin else None
    if saved is not None:  # os sets do estado guardado: a pipeline reprocessada na produção reescreve o sets.json (a #88 em 22/10)
        detected = saved["fingerprint"]["detected"]
    elif (prod / "sets.json").exists():
        detected = json.loads((prod / "sets.json").read_text())
    else:  # pipeline de antes do passo "Detectar coleções": os sets que o scan dela usou
        old = json.loads((prod / "scan.json").read_text())
        detected = {"sets": old["sets"], "weak_sets": old.get("weak_sets", []), "seen_cards": [], "auto": False}
    hint = [s.strip() for s in run["set_hint"].split(",")] if run["set_hint"] else None
    video = settings.root / "prod-runs" / Path(run["video"]).relative_to("runs")
    t0 = time.time()
    last = [0.0]
    stages: list[list] = []  # [etapa, início em s]: onde o tempo vai

    def progress(fraction, message):
        stage = re.sub(r"\s*\([^)]*\)\s*$", "", message).strip()
        if not stages or stages[-1][0] != stage:
            stages.append([stage, round(time.time() - t0, 1)])
        if time.time() - last[0] >= 30:
            last[0] = time.time()
            print(f"  [#{rid} {time.time() - t0:5.0f}s] {message}", flush=True)

    if begin:  # o estado guardado da rodada de origem vem para a pasta deste caso
        import shutil

        shutil.copytree(resume.state_dir(origin / str(rid)), resume.state_dir(out), dirs_exist_ok=True)
    scan.scan_video(settings, video, out, hint, progress, run["kind"], run["game"], extra_sets=options.get("more_sets"),
                    skip_sets=options.get("skip_sets"), detected=detected, mode=options.get("video_mode"), resume=begin)
    total = round(time.time() - t0, 1)
    spans: dict[str, float] = {}
    for k, (stage, start) in enumerate(stages):  # a mesma etapa pode voltar (a reconferência e os buracos se alternam)
        end = stages[k + 1][1] if k + 1 < len(stages) else total
        spans[stage] = round(spans.get(stage, 0) + end - start, 1)
    (out / "tempo.json").write_text(json.dumps({"seconds": total, "stages": spans}, ensure_ascii=False))


def score(gt: dict, result: dict, name_of=None) -> dict:
    """A nota de um scan contra o gabarito. `name_of` (card_id → nome) conta as cartas que faltam mas estão para conferir com a
    sugestão certa (a pessoa confirma num toque)."""
    want = collections.Counter()
    shown: dict[str, str] = {}
    for c in gt["cards"]:
        want[key(c["name"])] += c["count"]
        shown[key(c["name"])] = c["name"]
    outside = {key(n) for n in gt.get("outside_catalog", [])}
    got = collections.Counter()
    for c in result["cards"]:
        k = key(card_name({**c, "game": gt["game"]}))
        got[k] += 1
        shown.setdefault(k, card_name({**c, "game": gt["game"]}))
    found = sum(min(n, got[k]) for k, n in want.items())
    missing = {shown[k]: n - got[k] for k, n in want.items() if n > got[k]}
    extra = {shown[k]: n - want[k] for k, n in got.items() if n > want[k]}
    reachable = sum(n for k, n in want.items() if k not in outside)
    out = {"total": sum(want.values()), "reachable": reachable, "found": found,
           "missing": {n: k for n, k in missing.items() if key(n) not in outside}, "outside": {n: k for n, k in missing.items() if key(n) in outside},
           "extra": extra, "unsure": len(result.get("unsure", []))}
    if name_of is not None:
        lacking = {key(n): k for n, k in out["missing"].items()}
        hinted = 0
        for u in result.get("unsure", []):
            top = (u.get("candidates") or [{}])[0].get("card_id")
            k = key(name_of(top)) if top else None
            if k and lacking.get(k, 0) > 0:
                lacking[k] -= 1
                hinted += 1
        out["hinted"] = hinted
    for field in ("printing", "lang"):
        lines = [c for c in gt["cards"] if c.get(field)]
        if not lines:
            continue
        want_f = collections.Counter()
        for c in lines:
            want_f[(key(c["name"]), c[field])] += c["count"]
        got_f = collections.Counter()
        for c in result["cards"]:
            value = printing(c["set"], c["number"]) if field == "printing" else (c.get("lang") or "en")
            got_f[(key(card_name({**c, "game": gt["game"]})), value)] += 1
        names = {k for k, _ in want_f}
        checked = sum(min(want[k], got[k]) for k in names)  # as cartas achadas que têm o campo no gabarito
        right = sum(min(n, got_f[kv]) for kv, n in want_f.items())
        wrong = collections.Counter()
        for (k, v), n in got_f.items():
            if k in names and n > want_f[(k, v)]:
                wrong[f"{shown.get(k, k)} {v}"] += n - want_f[(k, v)]
        out[field] = {"right": right, "checked": checked, "wrong": dict(wrong)}
    return out


def table(rows: list[dict], before: dict[int, dict] | None = None) -> str:
    def delta(rid, field, value):
        if not before or rid not in before:
            return ""
        old = before[rid]
        prev = old.get(field) if not isinstance(old.get(field), dict) else old[field].get("right")
        return "" if prev is None or prev == value else f" ({value - prev:+d})"

    lines = ["| Caso | Cartas achadas | Faltam | Sobram | Impressão | Idioma | Conferir | Tempo | Memória |",
             "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        s = r["score"]
        miss = ", ".join(f"{n}×{k}" if k > 1 else n for n, k in s["missing"].items()) or "—"
        extra = ", ".join(f"{n}×{k}" if k > 1 else n for n, k in s["extra"].items()) or "—"
        pr = f"{s['printing']['right']} de {s['printing']['checked']}{delta(r['run'], 'printing', s['printing']['right'])}" if "printing" in s else "—"
        lg = f"{s['lang']['right']} de {s['lang']['checked']}{delta(r['run'], 'lang', s['lang']['right'])}" if "lang" in s else "—"
        outside = f" (+{sum(s['outside'].values())} fora do catálogo)" if s["outside"] else ""
        hint = f" ({s['hinted']} com a sugestão certa)" if s.get("hinted") else ""
        lines.append(f"| #{r['run']} {r['label']} | {s['found']} de {s['reachable']}{outside}{delta(r['run'], 'found', s['found'])} | {miss} | {extra} | "
                     f"{pr} | {lg} | {s['unsure']}{hint} | {r.get('seconds', 0) / 60:.1f} min | {r.get('peak_gb', 0):.1f} GB |")
    return "\n".join(lines)


def main() -> None:
    args = sys.argv[1:]
    start = args[args.index("--de") + 1] if "--de" in args else None
    origin = Path(args[args.index("--origem") + 1]).resolve() if "--origem" in args else None
    if start and origin is None:
        raise SystemExit("--de pede a rodada de onde vem o estado guardado: --origem data/bench/<data-hora>")
    if "--um" in args:  # o processo de um caso
        run_case(int(args[args.index("--um") + 1]), Path(args[args.index("--saida") + 1]), start, origin)
        return
    against = Path(args[args.index("--contra") + 1]) if "--contra" in args else None
    only_score = Path(args[args.index("--nota") + 1]) if "--nota" in args else None
    ids = [int(a) for k, a in enumerate(args) if a.isdigit() and (k == 0 or args[k - 1] not in ("--de", "--origem"))]
    cases = sorted((json.loads(p.read_text()) for p in GABARITOS.glob("*.json")), key=lambda g: g["run"])
    cases = [g for g in cases if not ids or g["run"] in ids]
    out = only_score or ROOT / "data" / "bench" / datetime.now().strftime("%Y%m%d-%H%M")
    out.mkdir(parents=True, exist_ok=True)
    import sqlite3

    from cardline.config import load_settings

    db = sqlite3.connect(f"file:{load_settings().db_path}?mode=ro", uri=True)
    name_of = lambda cid: (db.execute("SELECT name FROM cards WHERE id = ?", (cid,)).fetchone() or ("",))[0]  # noqa: E731
    rows = []
    for gt in cases:
        rid = gt["run"]
        case_dir = out / str(rid)
        if not only_score:
            print(f"#{rid}: {gt['game']} {gt['kind']} {gt.get('mode') or ''}", flush=True)
            extra = ["--de", start, "--origem", str(origin)] if start else []
            proc = subprocess.Popen([sys.executable, __file__, "--um", str(rid), "--saida", str(case_dir), *extra], env=os.environ.copy())
            _, status, usage = os.wait4(proc.pid, 0)
            if status != 0:
                print(f"#{rid}: o scan falhou (saída {status})", flush=True)
                continue
            (case_dir / "memoria.json").write_text(json.dumps({"peak_gb": round(usage.ru_maxrss / 2**20, 2)}))
        result = json.loads((case_dir / "scan.json").read_text())
        seconds = json.loads((case_dir / "tempo.json").read_text())["seconds"] if (case_dir / "tempo.json").exists() else 0
        peak = json.loads((case_dir / "memoria.json").read_text())["peak_gb"] if (case_dir / "memoria.json").exists() else 0
        label = f"{gt['game']} {gt.get('mode') or gt['kind']}"
        rows.append({"run": rid, "label": label, "score": score(gt, result, name_of), "seconds": seconds, "peak_gb": peak})
        print(table(rows[-1:]), flush=True)
    before = None
    if against and (against / "resultado.json").exists():
        before = {r["run"]: {"found": r["score"]["found"], **{f: r["score"][f] for f in ("printing", "lang") if f in r["score"]}}
                  for r in json.loads((against / "resultado.json").read_text())}
    (out / "resultado.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    text = f"# Bancada {out.name}\n\n" + table(rows, before) + "\n"
    (out / "resultado.md").write_text(text)
    print("\n" + text + f"\n-> {out}")


if __name__ == "__main__":
    main()
