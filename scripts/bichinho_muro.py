"""O muro de um bichinho: o primeiro nível da defesa que ele não passa sozinho, pela simulação de verdade
(`petdefense.simulate`), e o quanto cada peça pesa nele. É a régua das mudanças de equilíbrio (docs/bichinho-mecanicas.md,
as travas: antes de mexer na experiência, nos talentos ou no item, a tabela de antes e depois).

    uv run python scripts/bichinho_muro.py                                  # o bichinho do administrador, no lugar dele
    uv run python scripts/bichinho_muro.py --lugar pico --variantes sem_itens,sem_talentos,forcas:0.9
    uv run python scripts/bichinho_muro.py --banco "$SCRATCH/copia/data/cardline.db" --bichinho 12

As variantes (separadas por vírgula; a primeira linha é sempre o bichinho como está):
- `sem_itens`: sem nenhum equipamento;
- `sem_talentos`: sem os talentos e as escolhas únicas;
- `forcas:F`: todas as forças vezes F (`forcas:1.1` é 10% a mais);
- `forca:NOME:F`: uma força vezes F (`forca:inteligencia:1.2`);
- `qualidade:Q`: todos os atributos dos lendários vestidos na qualidade Q (0, 25, 50, 75 ou 100; o 100 é a peça perfeita);
- `troca:DE:PARA`: os pontos do talento DE (os graus, os nós e a variante) passam para o talento PARA, do mesmo galho: o muro
  de quem escolhesse o outro (`troca:talho_rapido:ponta_lanca`);
- `regra:CAMPO+CAMPO`: a defesa com esses campos do perfil da arena (`petfighter.Profile`), o pacote 2 do motor único
  (14/12/2026): `regra:caps+soft` (os talentos sem teto, como na arena), `regra:rate` (o ritmo), `regra:crit+star` (o
  crítico), `regra:reach` (o alcance), `regra:item+dmg+splash+spell_scale+freq_k+hp+lives_k` (o item em logaritmo, a etapa 6;
  sem a conversão dos monstrinhos, o muro desaba). Os grupos com nome: `regra:luta` (tudo menos o item e o contexto) e
  `regra:item`.

Abre o banco só para ler (`mode=ro`): roda contra o de produção sem risco. Ele defende acordado, com a hora fixa da
primeira conta (o humor da rede muda de hora em hora), e sozinho (os amigos ficam de fora: o muro é dele). O bichinho
aparece pelo número, nunca pelo nome do dono.

Como ler: a vida dos monstrinhos cresce `petdefense.GROWTH` (7,5%) por nível, então o muro anda no logaritmo da força:
+10% de dano vale perto de 1,3 nível, e o dobro, perto de 10. Uma mudança de "+0" numa força pequena é isso, não defeito.
"""

from __future__ import annotations

import argparse
import copy
import json
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petdefense, petgear, petpower, pettalents  # noqa: E402

TOP = 20_000  # acima disto, o muro é "mais que"


# os campos do perfil da defesa que são a dívida (o que a arena faz de outro jeito), em grupos; ficam de fora os do contexto
# (a tela, o humor na ficha, a torre que dorme, a condição na vida, a lentidão em volta e a regra do crítico na ficha)
RULES = {"luta": ("caps", "soft", "rate", "crit", "star", "reach"),
         "item": ("item", "dmg", "splash", "spell_scale", "freq_k", "hp", "lives_k")}


def fighter(row, state: dict, items, now: float, place: str, rules: tuple = ()) -> dict:
    state = copy.deepcopy(state)
    state["sleep_until"] = 0.0  # acordado: o muro é o do bichinho em pé
    state.pop("trip", None)
    if not rules:
        return petdefense.fighter(row, state, items, now, True, place)
    from dataclasses import replace
    from cardline import petfighter
    plain = petfighter.profiles

    def mixed():
        out = plain()
        out["defesa"] = replace(out["defesa"], **{k: getattr(out["arena"], k) for k in rules})
        return out
    petfighter.profiles = mixed
    try:
        return petdefense.fighter(row, state, items, now, True, place)
    finally:
        petfighter.profiles = plain


def wall(place: str, f: dict) -> int:
    """O primeiro nível que ele não passa: dobra até falhar e depois corta ao meio (o muro sobe com a força)."""
    passes = lambda lv: petdefense.simulate(place, lv, [f])["passed"]  # noqa: E731
    lo, hi = 0, 1
    while hi <= TOP and passes(hi):
        lo, hi = hi, hi * 2
    if hi > TOP:
        return TOP + 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if passes(mid) else (lo, mid)
    return hi


def rules_of(spec: str) -> tuple:
    """Os campos do perfil da arena que a variante `regra:` leva para a defesa."""
    if not spec.startswith("regra:"):
        return ()
    out = []
    for key in spec.split(":", 1)[1].split("+"):
        out.extend(RULES.get(key, (key,)))
    from cardline import petfighter
    bad = [k for k in out if k not in petfighter.Profile.__dataclass_fields__]
    if bad:
        raise SystemExit(f"campo do perfil desconhecido: {', '.join(bad)}")
    return tuple(out)


def variant(spec: str, state: dict, items: list) -> tuple[dict, list]:
    state = copy.deepcopy(state)
    if spec.startswith("regra:"):
        return state, items
    if spec == "sem_itens":
        items = []
    elif spec == "sem_talentos":
        state["talents"], state["paths"] = [], {}
        if state.get("talent_tree"):
            pettalents.reset(state)
    elif spec.startswith("forcas:"):
        k = float(spec.split(":")[1])
        state["stats"] = {s: v * k for s, v in state["stats"].items()}
    elif spec.startswith("forca:"):
        _, stat, k = spec.split(":")
        if stat not in state["stats"]:
            raise SystemExit(f"força desconhecida: {stat} (as forças: {', '.join(pet.STATS)})")
        state["stats"][stat] *= float(k)
    elif spec.startswith("qualidade:"):
        q = int(spec.split(":")[1])
        if q not in petgear.QUALITY:
            raise SystemExit(f"qualidade desconhecida: {q} (as qualidades: {', '.join(map(str, petgear.QUALITY))})")
        items = [dict(i) | ({"quality": json.dumps(dict.fromkeys(petgear.STATS, q))} if petgear.has_quality(i) else {}) for i in items]
    elif spec.startswith("troca:"):
        _, old, new = spec.split(":")
        if not state.get("talent_tree") or old not in state.get("talents", ()):
            raise SystemExit(f"o bichinho não tem o talento {old} na árvore")
        if old in petpower.TALENTS and new in petpower.TALENTS and petpower.TALENTS[old]["build"] != petpower.TALENTS[new]["build"]:
            raise SystemExit(f"{old} e {new} são de galhos diferentes")
        state["talents"] = [new if k == old else k for k in state["talents"]]
        tree = state["talent_tree"]
        for part in ("gates", "variants"):
            if old in tree.get(part, {}):
                tree[part][new] = tree[part].pop(old)
    else:
        raise SystemExit(f"variante desconhecida: {spec}")
    return state, items


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--banco", default="data/cardline.db")
    p.add_argument("--bichinho", type=int, help="o número do bichinho (padrão: o ativo da conta 1)")
    p.add_argument("--lugar", help=f"o lugar da defesa (padrão: onde ele está; os lugares: {', '.join(petdefense.OF)})")
    p.add_argument("--variantes", default="sem_itens,sem_talentos")
    a = p.parse_args()

    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    where, arg = ("id = ?", a.bichinho) if a.bichinho else (f"user_id = 1 AND {pet.LIVE}", None)
    row = con.execute(f"SELECT * FROM pets WHERE {where}", (arg,) if arg else ()).fetchone()
    if not row:
        raise SystemExit("bichinho não encontrado")
    now = time.time()
    state = pet._open(row, now)
    place = a.lugar or (state["place"] if state["place"] in petdefense.OF else "praca")
    if place not in petdefense.OF:
        raise SystemExit(f"lugar sem defesa: {place}")
    items = petgear.worn(con, row["id"])
    print(f"bichinho #{row['id']}, nível {pet.level_of(state.get('xp', 0))}, {row['element'] or 'sem elemento'}, "
          f"{len(items)} item(ns), defesa {petdefense.OF[place]}")
    base = wall(place, fighter(row, state, items, now, place))
    print(f"\n{'variante':28} {'muro':>7} {'diferença':>10}")
    print(f"{'como está':28} {base:>7}")
    for spec in [s for s in a.variantes.split(",") if s]:
        st, it = variant(spec, state, items)
        w = wall(place, fighter(row, st, it, now, place, rules_of(spec)))
        print(f"{spec:28} {w:>7} {w - base:>+10}")


if __name__ == "__main__":
    main()
