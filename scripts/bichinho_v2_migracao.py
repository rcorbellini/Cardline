"""A troca da árvore para a v2 nas fichas de verdade (o checklist dos talentos v2, M3, M4 e X3; o resultado em
`docs/bichinho-talentos-v2-rodada6-migracao.md`).

Lê o banco só para ler (`mode=ro`) e, em cópias na memória, converte a árvore de cada bichinho vivo (o ativo, a reserva e o
rancho) como a chave ligada converteria (`pettalents.migrate`): quantos pontos voltam, quantos graus fundem, quantas escolhas
únicas deixam de valer, se a árvore sai válida e se rodar de novo muda alguma coisa. Depois desliga (as pedras voltam) e liga
de novo, e confere que nada se perdeu. Do salão, mostra o que a lembrança e a fusão passariam adiante com a v2.

    uv run python scripts/bichinho_v2_migracao.py [--banco data/cardline.db]

O bichinho aparece pelo número, nunca pelo nome do dono.
"""

from __future__ import annotations

import argparse
import copy
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cardline import pet, petbrain, petlegacy, petpower, petskills, pettalents  # noqa: E402

DB = Path.home() / "cardline" / "data" / "cardline.db"


def problems(state: dict) -> list[str]:
    """O que deixa a árvore inválida para a regra de agora (vazio: válida)."""
    bad, tree = [], state["talent_tree"]
    ranks = Counter(state.get("talents") or [])
    for key, n in ranks.items():
        if not pettalents.offered(key):
            bad.append(f"{key} fora da árvore")
        if n > (1 if key in petskills.STONES else 5):
            bad.append(f"{key} acima do V")
        gates = tree["gates"].get(key, {})
        if n >= 3 and "1" not in gates or n >= 4 and "2" not in gates:
            bad.append(f"{key} {n} sem nó")
    for key, gates in tree["gates"].items():
        for stage in gates:
            if ranks[key] < pettalents.GATES[stage][0] or stage == "4" and "3" not in gates:
                bad.append(f"nó {stage} de {key} sem grau")
    own = pettalents.lean(state)
    for key, n in ranks.items():
        build = (petpower.TALENTS.get(key) or {}).get("build")
        if "trava" in petskills.LIVE and build and build != own and n >= 3 and pettalents.branch_spent(state, build) < petskills.LOCK_NEED:
            bad.append(f"{key} {n} sem a trava")
    if tree["version"] != pettalents.version():
        bad.append("versão")
    return bad


class Chave:
    """Liga e desliga a v2 neste processo, como a régua (`petskills.enable`), com a volta ao que era."""

    def __init__(self):
        self.talents = copy.deepcopy(petpower.TALENTS)
        self.brain = {k: copy.copy(getattr(petbrain, k)) for k in ("SENSES", "POPS", "SIZE", "START", "N", "WIRING", "PLASTIC", "LABELS")}
        self.v2 = dict(petpower.V2)

    def liga(self):
        petskills.enable()

    def desliga(self):
        petpower.TALENTS.clear()
        petpower.TALENTS.update(copy.deepcopy(self.talents))
        for k, v in self.brain.items():
            setattr(petbrain, k, copy.copy(v))
        petbrain._weights.cache_clear()
        petpower.V2.clear()
        petpower.V2.update(self.v2)
        petskills.ON = False
        petskills.LIVE.clear()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--banco", type=Path, default=DB)
    a = p.parse_args()
    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    chave = Chave()
    rows = con.execute("SELECT id, user_id, stash, state FROM pets WHERE retired_at IS NULL ORDER BY id").fetchall()
    states = {}
    for r in rows:
        st = json.loads(r["state"])
        if st.get("talent_tree"):
            pettalents.migrate(st)  # a 5 de hoje (nada muda com a chave desligada)
            states[r["id"]] = (r, st)
    chave.liga()
    print("## A conversão das fichas vivas (a chave ligada)\n")
    print("| bichinho | onde | nível | pontos gastos | voltam | graus que fundem | o que saiu | a trava do grau III corta | escolhas únicas ativas (antes → depois) | refazer grátis | válida | de novo igual |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    total = Counter()
    converted = {}
    for pid, (r, st0) in states.items():
        st = copy.deepcopy(st0)
        before, paths0 = pettalents.spent(st), len(pettalents.active_paths(st))
        old = Counter(st.get("talents") or [])
        pettalents.migrate(st)
        again = copy.deepcopy(st)
        pettalents.migrate(again)
        new = Counter(st["talents"])
        fused = sum(n for k, n in (new - old).items())
        gone = {k: n for k, n in old.items() if k in petskills.RETIRED}
        refunded = st["talent_tree"]["v2"]["refunded"]
        locked = st["talent_tree"]["v2"].get("locked") or {}
        lock_pts = sum(locked.values())
        paths1 = len(pettalents.active_paths(st))
        bad = problems(st)
        total.update(pets=1, touched=bool(gone), refunded=refunded, fused=fused, lost_paths=paths0 - paths1, bad=bool(bad),
                     rerun=again != st, free=bool(st["talent_tree"].get("free_v2")), points=before, locked=bool(locked), lock_ranks=lock_pts)
        assert pettalents.spent(st) + refunded == before
        converted[pid] = st
        if gone or locked:
            level = pet.level_of(st.get("xp", 0))
            where = "rancho" if r["stash"] else "ativo"
            print(f"| #{pid} | {where} | {level} | {before} | {refunded} | {fused} | " + (", ".join(f"{k} {n}" for k, n in sorted(gone.items())) or "—")
                  + " | " + (", ".join(f"{k} −{n}" for k, n in sorted(locked.items())) or "—") + f" | {paths0} → {paths1} | {'sim' if st['talent_tree'].get('free_v2') else 'não'} | {'sim' if not bad else bad} | {'sim' if again == st else 'NÃO'} |")
    print(f"\n{total['pets']} fichas vivas com árvore; {total['touched']} com algum talento que sai; {total['refunded']} pontos voltam livres"
          f" de {total['points']} gastos; {total['fused']} graus fundem; {total['lost_paths']} escolhas únicas deixam de valer até completar"
          f" outro talento; a trava do grau III corta {total['lock_ranks']} graus em {total['locked']} fichas; {total['free']} ganham o refazer grátis; {total['bad']} inválidas; {total['rerun']} mudam na segunda rodada.")
    # a volta atrás: desliga (as pedras devolvem os pontos) e liga de novo
    print("\n## A volta atrás (X3): liga, converte, desliga, liga de novo\n")
    stones = Counter()
    off_states = {}
    for pid, st in converted.items():  # cada um compra a pedra de 20 do galho dele, se o galho deixa (o pior caso da volta)
        lean = pettalents.lean(st)
        stone = next((k for k, s in petskills.STONES.items() if s["build"] == lean and s["need"] == 20), None)
        if stone and pettalents.branch_spent(st, lean) >= 20:
            st["talents"].append(stone)
            stones[pid] = 1
    spent_on = {pid: pettalents.spent(st) for pid, st in converted.items()}
    chave.desliga()
    off_bad = 0
    for pid, st in converted.items():
        off = copy.deepcopy(st)
        pettalents.migrate(off)
        off_bad += bool(problems(off))
        assert pettalents.spent(off) == spent_on[pid] - petskills.STONE_COST * stones[pid]
        assert Counter(off["talents"]) == Counter(st["talents"]) - Counter(list(petskills.STONES))
        off_states[pid] = off
    chave.liga()
    on_bad = again_free = 0
    for pid, off in off_states.items():
        on = copy.deepcopy(off)
        pettalents.migrate(on)
        on_bad += bool(problems(on))
        again_free += bool(on["talent_tree"].get("free_v2")) != bool(converted[pid]["talent_tree"].get("free_v2"))
        assert Counter(on["talents"]) == Counter(off["talents"])
    print(f"{sum(stones.values())} fichas com uma pedra de teste. Desligada: {off_bad} inválidas, as pedras devolvem"
          f" {petskills.STONE_COST} pontos cada e o resto fica igual. Ligada de novo: {on_bad} inválidas e {again_free} refazeres grátis a mais.")
    # o salão: a lembrança e a fusão
    print("\n## O salão com a v2 (M4): a lembrança do próximo e o talento da fusão\n")
    print("| conta | o último que se foi | a lembrança hoje | a lembrança na v2 |")
    print("|---|---|---|---|")
    users = [r[0] for r in con.execute("SELECT DISTINCT user_id FROM pets WHERE retired_at IS NOT NULL ORDER BY user_id")]
    chave.desliga()
    today = {u: petlegacy.memory_of(con, u) for u in users}
    hall = con.execute("SELECT id, user_id, state FROM pets WHERE (retired_at IS NOT NULL OR stash IS NOT NULL)"
                       " AND json_extract(state, '$.fused_into') IS NULL").fetchall()
    tops_off = {r["id"]: petlegacy._top_talent(json.loads(r["state"])) for r in hall}
    chave.liga()
    changed = 0
    for u in users:
        m0, m1 = today[u], petlegacy.memory_of(con, u)
        if m0 != m1:
            changed += 1
            gone = petlegacy.last_gone(con, u)
            print(f"| {u} | #{gone[0]['id']} | {', '.join((m0 or {}).get('options') or ['—'])} | {', '.join((m1 or {}).get('options') or ['—'])} |")
    tops_on = {r["id"]: petlegacy._top_talent(json.loads(r["state"])) for r in hall}
    moved = {pid: (tops_off[pid], tops_on[pid]) for pid in tops_on if tops_off[pid] != tops_on[pid]}
    print(f"\n{changed} de {len(users)} contas com a lembrança traduzida. Na fusão, {len(moved)} de {len(hall)} candidatos (salão e"
          " reserva) passam outro talento: " + ("; ".join(f"#{pid}: {a} → {b}" for pid, (a, b) in sorted(moved.items())) or "nenhum") + ".")
    chave.desliga()


if __name__ == "__main__":
    main()
