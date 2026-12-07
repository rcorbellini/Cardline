"""O rodízio dos bichinhos (a sugestão #44 da caixa, docs/bichinho-sugestoes/44-rodizio.md): quantas vezes cada conta
trocou o ativo, pôs e tirou morador, mandou e trouxe da Arena, e quantas dessas trocas foram o vai e vem (um morador vira
o ativo e volta para o rancho em poucos minutos). Conta também os toques de hoje e os da regra "trocar de lugar" (quem sai
do ativo fica no lugar de quem entrou). Lê o banco só para ler; as contas aparecem por letra.

    uv run python scripts/bichinho_rodizio.py [--dias 14] [--banco data/cardline.db]
"""
import argparse
import collections
import sqlite3
from datetime import datetime

KINDS = {  # o texto do diário (`pet_events`, kind 'stash') de cada movimento
    "trazer": ("saiu da reserva e voltou", "virou o ativo"),  # o texto mudou com a troca de lugar (07/12/2026)
    "reserva": ("foi para a reserva.",),
    "morar": ("foi morar no rancho",),
    "tirar": ("voltou a só esperar",),
    "arena_ir": ("foi para a Arena",),
    "arena_voltar": ("voltou da Arena",),
}
WINDOW = 15 * 60  # o vai e vem: a volta em até 15 minutos


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dias", type=int, default=14)
    ap.add_argument("--banco", default="data/cardline.db")
    a = ap.parse_args()
    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = con.execute("SELECT e.at, e.text, e.pet_id, p.user_id FROM pet_events e JOIN pets p ON p.id = e.pet_id "
                       "WHERE e.kind = 'stash' AND e.at >= datetime('now', ?) ORDER BY e.at", (f"-{a.dias} days",)).fetchall()
    letters: dict[int, str] = {}
    ev: dict[str, list] = collections.defaultdict(list)
    for r in rows:
        kind = next((k for k, ts in KINDS.items() if any(t in r["text"] for t in ts)), None)
        if kind:
            ev[letters.setdefault(r["user_id"], chr(65 + len(letters)))].append((datetime.fromisoformat(r["at"]), r["pet_id"], kind))
    print(f"Os últimos {a.dias} dias, {len(rows)} movimentos no diário.\n")
    print("conta | trazer | morar | tirar | Arena ir/voltar | dias | máx. num dia | vai e vem | toques hoje → trocando de lugar")
    for L in sorted(ev):
        e = ev[L]
        c = collections.Counter(k for _, _, k in e)
        days = collections.Counter(t.date() for t, _, _ in e)
        trips = 0
        saved = 0
        for i, (t, p, k) in enumerate(e):
            if k != "trazer":
                continue
            nxt = e[i + 1:i + 8]
            # o ativo que saiu e voltou a morar logo depois: a troca de lugar faz os dois num toque só
            if any(k2 == "morar" and p2 != p and (t2 - t).total_seconds() < WINDOW for t2, p2, k2 in nxt):
                saved += 1
            if any(p2 == p and k2 == "reserva" and (t2 - t).total_seconds() < WINDOW for t2, p2, k2 in nxt):
                trips += 1
        touches = c["trazer"] + c["morar"] + c["tirar"] + c["arena_ir"] + c["arena_voltar"]
        print(f"{L:>5} | {c['trazer']:>6} | {c['morar']:>5} | {c['tirar']:>5} | {c['arena_ir']:>7}/{c['arena_voltar']:<7} | "
              f"{len(days):>4} | {max(days.values()):>12} | {trips:>9} | {touches} → {touches - saved}")


if __name__ == "__main__":
    main()
