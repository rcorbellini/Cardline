"""Os monstrinhos protegidos: quanto do dano de cada bichinho vem de cada canal (o golpe, o poder, o combo, o fogo) e o
quanto o muro cai se uma parte das levas ficar protegida contra um deles. É a régua da proposta dos monstrinhos imunes
do nível 1000 em diante (docs/bichinho-imunes.md).

    uv run python scripts/bichinho_imunes.py                         # os bichinhos vivos com muro alto
    uv run python scripts/bichinho_imunes.py --bichinho 12 --parte 0.34 --fator 0.25
    uv run python scripts/bichinho_imunes.py --bichinho 12 --lugar pico --de 1000 --fator 0 --parte 1 --cada 0 --vida 600

Desde 19/11/2026 o jogo tem o protegido de verdade (`petdefense.PROTECTED`: o próprio elemento, do 1000, na rampa). O
script mede sem ele (como era antes) e, com `--com-regra`, com ele; o gancho daqui soma por cima. A proteção é medida
sem mexer no jogo: o script carrega uma cópia de `petdefense` com um gancho no `hurt` (o dano que
passa por ele vezes `--fator` quando o monstrinho tem a proteção) e marca os monstrinhos de uma leva em cada `1/--parte`
a partir de `--de`. As proteções:
- `golpe`: o golpe comum, o crítico, o salto do golpe, os espinhos e a ferida da Sangria;
- `poder`: o estouro do poder, o raio que salta, o combo e a queimadura (a queimadura do golpe da brasa também cai aqui:
  a conta é aproximada para o golpe da brasa);
- `elemento`: tudo o que vem de quem tem o elemento do monstrinho (como o "Imune" do covil, mas pelo elemento dele),
  menos o combo, que atravessa (o dono, 19/11: a imunidade existe para pedir ajuda; `--combo-bloqueia` mede sem isso);
- `natureza`: o golpe e o poder de quem tem o elemento do lugar (o lugar protege os seus).

Abre o banco só para ler (`mode=ro`). Sozinho e acordado, com a hora de agora (o humor
da rede muda de hora em hora: duas rodadas podem diferir em um ou dois níveis, como no `bichinho_muro.py`).

Como ler: o muro anda no logaritmo da força, então proteção que só divide o dano (o fator 0,25) vale no máximo
log(4)/log(1,075), uns 19 níveis. Só a imunidade de verdade (o fator 0) muda o muro: o monstrinho passa e tira uma vida.
"""

from __future__ import annotations

import argparse
import copy
import importlib.util
import sqlite3
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cardline import pet, petgear  # noqa: E402

HOOK_AT = '    def hurt(m: dict, dmg: float, i: int, kind: int, through: bool = False) -> None:\n'
HOOK = HOOK_AT + '''        _w = m.get("ward")
        if _w and _WARD_HIT(_w, kind, posts[i][1] if 0 <= i < len(posts) else None, m):
            dmg *= _WARD_K[0]
'''
# a queimadura (do poder ou do golpe do elemento) e a sangria (do golpe) não passam pelo `hurt`: ganham o mesmo gancho
BURN_AT, BURN = '                m["hp"] -= burn\n', '                m["hp"] -= burn * _ward_dot(m, 4, fire_[2])\n'
BLEED_AT, BLEED = '                m["hp"] -= blood[1] * DT\n', '                m["hp"] -= blood[1] * DT * _ward_dot(m, 0, blood[2])\n'
DOT = """    def _ward_dot(m, kind, src):
        _w = m.get("ward")
        return _WARD_K[0] if _w and _WARD_HIT(_w, kind, posts[src][1] if 0 <= src < len(posts) else None, m) else 1.0

"""
GOLPE, PODER = {0, 1, 6, 9}, {2, 4, 5}


def _load():
    """Uma cópia de `petdefense` com o gancho da proteção (o jogo de verdade não muda)."""
    src = (ROOT / "cardline" / "petdefense.py").read_text()
    if src.count(HOOK_AT) != 1 or src.count(BURN_AT) != 1 or src.count(BLEED_AT) != 1:
        raise SystemExit("o `hurt` de petdefense mudou: ajuste o gancho deste script")
    src = src.replace(BURN_AT, BURN).replace(BLEED_AT, BLEED)
    spec = importlib.util.spec_from_loader("cardline._defesa_imunes", loader=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = "cardline"
    sys.modules[spec.name] = mod
    exec(compile(src.replace(HOOK_AT, DOT + HOOK), "petdefense(imunes)", "exec"), mod.__dict__)
    mod._WARD_K = [.25]
    mod._COMBO_PASSES = [True]

    def hit(ward: str, kind: int, f: dict | None, m: dict) -> bool:
        if ward == "golpe":
            return kind in GOLPE
        if ward == "poder":
            return kind in PODER
        if f is None:
            return False
        if kind == 5 and mod._COMBO_PASSES[0]:  # o combo (o golpe combinado com um amigo) atravessa a proteção
            return False
        return f["element"] == ward  # elemento e natureza guardam o elemento já resolvido
    mod._WARD_HIT = hit
    return mod


D = _load()
_roster = D.roster
TOP = 20_000


def warded(kind: str, part: float, start: int, every: int = 1):
    """O `roster` com uma leva protegida a cada `1/part` (a leva escolhida pelo mesmo nível, sempre a mesma)."""
    def roster(place: str, level: int) -> list[dict]:
        out = _roster(place, level)
        if level < start or not kind:
            return out
        home = pet.PLACES.get(place, {}).get("element")
        waves, t0 = [], None
        for m in out:  # as levas se separam pela pausa de 3 s entre elas
            if t0 is None or m["t"] - t0 > 2.9:
                waves.append([])
            waves[-1].append(m)
            t0 = m["t"]
        if every == 0:  # a rampa: um em quatro no começo, um em três 500 níveis depois, um em dois mil depois
            every_ = 4 if level < start + 500 else 3 if level < start + 1000 else 2
        else:
            every_ = every
        step = max(1, round(1 / part))
        for w, ms in enumerate(waves):
            if (w + level) % step:
                continue
            for n, m in enumerate(ms):
                if m.get("boss") or n % every_ != every_ - 1:
                    continue
                if kind == "elemento":
                    m["ward"] = m["element"]
                elif kind == "natureza":
                    m["ward"] = home or m["element"]
                else:
                    m["ward"] = kind
        return out
    return roster


def wall(place: str, f: dict, friends: list[dict] = ()) -> int:
    passes = lambda lv: D.simulate(place, lv, [f, *friends])["passed"]  # noqa: E731
    lo, hi = 0, 1
    while hi <= TOP and passes(hi):
        lo, hi = hi, hi * 2
    if hi > TOP:
        return TOP + 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if passes(mid) else (lo, mid)
    return hi


def mix(place: str, level: int, f: dict, friends: list[dict] = ()) -> Counter:
    """O dano de cada canal do primeiro posto numa rodada do nível (a queimadura e a sangria entram como `fogo`)."""
    r = D.simulate(place, level, [f, *friends], record=True)
    names = {0: "golpe", 1: "golpe", 6: "golpe", 9: "golpe", 2: "poder", 5: "combo", 4: "fogo"}
    out = Counter()
    for s in r.get("shots") or []:
        if len(s) >= 5 and s[3] > 0 and s[1] == 0:
            out[names.get(s[4], str(s[4]))] += s[3]
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--banco", default="data/cardline.db")
    p.add_argument("--bichinho", type=int, action="append", help="o número do bichinho (pode repetir)")
    p.add_argument("--minimo", type=int, default=40, help="sem --bichinho: os vivos deste nível para cima")
    p.add_argument("--parte", type=float, default=1 / 3, help="a parte das levas protegidas (1/3: uma em três)")
    p.add_argument("--fator", type=float, default=.25, help="o que passa da proteção (0,25: um quarto do dano)")
    p.add_argument("--lugar", help="o lugar da defesa (padrão: onde cada um está)")
    p.add_argument("--cada", type=int, default=1, help="na leva protegida, um monstrinho a cada N (1: a leva inteira; 0: a rampa, 4, 3 e 2 de 500 em 500 níveis)")
    p.add_argument("--vida", type=float, help="a força vida trocada por esta (as vidas da casa: 10 + vida/60, até 30)")
    p.add_argument("--de", type=int, default=0, help="o nível a partir do qual as levas vêm protegidas (0: todos, para medir)")
    p.add_argument("--amigo", type=int, action="append", default=[], help="um bichinho que ajuda nos outros postos (pode repetir)")
    p.add_argument("--gemeo", action="store_true", help="uma cópia do próprio bichinho ajuda (o amigo do mesmo elemento)")
    p.add_argument("--combo-bloqueia", action="store_true", help="o combo também para na proteção do elemento (padrão: atravessa)")
    p.add_argument("--com-regra", action="store_true",
                   help="mantém o protegido de verdade (petdefense.PROTECTED); sem isto, mede como era antes dele")
    p.add_argument("--protecoes", default="golpe,poder,elemento,natureza")
    a = p.parse_args()
    D._WARD_K[0] = a.fator
    D._COMBO_PASSES[0] = not a.combo_bloqueia
    if not a.com_regra:
        D.PROTECTED = ()

    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    rows = ([con.execute("SELECT * FROM pets WHERE id = ?", (n,)).fetchone() for n in a.bichinho] if a.bichinho
            else con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY id").fetchall())
    kinds = [k for k in a.protecoes.split(",") if k]
    print(f"proteção: {a.parte:.0%} das levas (um em {a.cada} de cada uma), o dano protegido vezes {a.fator:g}, do nível {a.de} em diante\n")
    print(f"{'bichinho':>8} {'elem':6} {'lugar':9} {'muro':>6}  {'golpe':>6} {'poder':>6} {'combo':>6} {'fogo':>6}  "
          + " ".join(f"{k:>9}" for k in kinds))
    for row in rows:
        if not row:
            continue
        state = pet._open(row, now)
        if pet.level_of(state.get("xp", 0)) < a.minimo and not a.bichinho:
            continue
        place = a.lugar or (state["place"] if state["place"] in D.OF else "pico")
        st = copy.deepcopy(state)
        st["sleep_until"] = 0.0
        if a.vida is not None:
            st["stats"]["vida"] = a.vida
        st.pop("trip", None)
        f = D.fighter(row, st, petgear.worn(con, row["id"]), now, True, place)
        friends = []
        for n in a.amigo:
            r2 = con.execute("SELECT * FROM pets WHERE id = ?", (n,)).fetchone()
            s2 = copy.deepcopy(pet._open(r2, now))
            s2["sleep_until"] = 0.0
            s2.pop("trip", None)
            friends.append(D.fighter(r2, s2, petgear.worn(con, n), now, False, place))
        if a.gemeo:
            friends.append(D.fighter(row, st, petgear.worn(con, row["id"]), now, False, place) | {"pet": -row["id"]})
        D.roster = _roster
        base = wall(place, f, friends)
        share = mix(place, max(1, base - 1), f, friends)
        tot = sum(share.values()) or 1
        cells = []
        for k in kinds:
            D.roster = warded(k, a.parte, a.de, a.cada)
            w = wall(place, f, friends)
            cells.append(f"{w:>5} {w - base:+4}")
        D.roster = _roster
        print(f"{row['id']:>8} {row['element'] or '-':6} {place:9} {base:>6}  "
              + " ".join(f"{share[c] / tot:>6.0%}" for c in ("golpe", "poder", "combo", "fogo")) + "  " + " ".join(cells))


if __name__ == "__main__":
    main()
