"""As expedições contra o que elas custam (a sugestão #1 da caixa: docs/bichinho-sugestoes/1-expedicoes.md).

Lê o banco só para ler (`mode=ro`) e mede, sem mexer no jogo:
- **o uso:** quantas expedições voltaram, por dia e por destino, e quantas contas foram;
- **a Ilha contra as outras 8 horas:** o que ela traz em média (a experiência em níveis, os itens, o nível em que eles
  nascem, os épicos que servem, a cápsula, a energia que sobra) contra subir a defesa (no ritmo que a conta subiu nos
  últimos dias), segurar o muro do recorde e dormir;
- **o dia inteiro:** 16 horas subindo a defesa e a noite (8 horas) dormindo ou na Ilha, em cada regra;
- **os prêmios da segunda rodada:** o que a conta guarda de cada prêmio que o dono citou (o energético, a amora, o
  cristal, o ovo), quanto a subida já dá por dia, e o que a viagem de um morador daria por mês (`RANCH`).

A defesa espera enquanto ele dorme (`petdefense.kit`, "awake"): à noite, a expedição só disputa com o sono. De dia, ela
disputa com a subida, que é o motor do jogo.

As regras (`RULES`): `hoje` é o código de agora; `A`, `B` e `C` são as opções da análise. O modelo: o bichinho sem
personalidade forte (o curioso acha mais, o sensível volta mais cedo e traz menos); o item da subida nasce no nível do
lugar que ele sobe, abaixo do recorde (vira pó); o sono fora do rancho (sem o descanso de casa).

    uv run python scripts/bichinho_expedicoes.py              # data/cardline.db
    uv run python scripts/bichinho_expedicoes.py caminho/do.db
    uv run python scripts/bichinho_expedicoes.py --moradores  # as sugestões #7 e #8 (docs/bichinho-sugestoes/7-8-expedicoes.md)

Com `--moradores`, mede a viagem dos moradores (desde 20/11/2026): o destino e quem foi em cada volta; a força de cada
morador (a luta da arena sem equipamento, `petarena.fighter`) e quantas salas o guardião de cada destino seguraria cada
um (`GUARD`, a dose da proposta, não o jogo de hoje); e o dia de cada conta com uma vaga por conta (hoje) ou uma vaga
por destino (`DAY_PLAN`).
"""

from __future__ import annotations

import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petdefense, petgear, petranch  # noqa: E402

# as regras: onde o item nasce ("dobro": 2 × o nível; "muro": o nível do item do muro da conta, com o teto), a chance
# da sorte do chefão no item (sem o comum, o resto em dobro), se ele dorme na viagem (a energia volta no ritmo do sono)
# e se a defesa continua sem ele (a viagem vira só ganho)
RULES = {
    "hoje": {"level": "dobro", "luck": .3, "sleeps": False, "defends": False},
    "A": {"level": "muro", "luck": 1.0, "sleeps": False, "defends": False},
    "B": {"level": "muro", "luck": 1.0, "sleeps": True, "defends": False},
    "C": {"level": "muro", "luck": 1.0, "sleeps": False, "defends": True},
}
NIGHT, DAY = 8.0, 16.0  # a noite (o sono ou a Ilha) e o dia acordado (a subida)
AWAKE_H, ASLEEP_H = 100 / (pet.ENERGY_AWAKE / 3600), 100 / (pet.ENERGY_ASLEEP / 3600)  # a energia por hora


def _rarity(luck: int) -> dict:
    keys = list(petgear.ORDER[luck:]) if luck else list(petgear.ORDER)
    w = {k: petgear.RARITIES[k]["weight"] * (2 if luck and k != keys[0] else 1) for k in keys}
    total = sum(w.values())
    return {k: v / total for k, v in w.items()}


def _epic(luck: int) -> float:
    """A chance de um item sair épico ou lendário, com ou sem a sorte do chefão (`petgear.roll_rarity`)."""
    r = _rarity(luck)
    return r["epico"] + r["lendario"]


def _po(luck: int) -> float:
    """O pó de forja que o item dá ao ser desmontado, em média."""
    return sum(petgear.PO[k] * v for k, v in _rarity(luck).items())


def _pity_rate() -> float:
    """Os épicos por item do muro, com a garantia (`petgear.PITY`): o natural mais o forçado no fim da série."""
    p = _epic(0)
    return p / (1 - (1 - p) ** petgear.PITY)


# a Ilha antes de 20/11/2026 (quando a viagem era do bichinho ativo): a energia da saída e a chance de equipamento. A
# primeira rodada da análise mede contra ela; desde então, quem viaja é um morador, sem energia e sem equipamento
OLD_ILHA = {"energy": 55, "gear": .7}
PAYS_H = 3600 / petdefense.LEVEL_TIME / petdefense.FARM_EVERY  # o muro: as vezes por hora que segurar paga
TRAIN_XP = pet.XP["treino"] / pet.TRAIN_ENERGY  # a experiência do treino bem feito, por ponto de energia


def wall_level(con: sqlite3.Connection, user_id: int, level: int) -> int:
    """O nível do item do muro mais alto da conta: o recorde de cada lugar (na fronteira, mais o começo dela), com o teto."""
    rows = con.execute("SELECT place, best FROM pet_defense WHERE user_id = ?", (user_id,)).fetchall()
    top = max((r["best"] + petdefense.REGIONS.get(r["place"], {}).get("start", 0) for r in rows), default=0)
    return min(petgear.CAP_K * level, top)


def climb_rate(con: sqlite3.Connection, user_id: int) -> float:
    """Os níveis da defesa que a conta passou por hora nos três últimos dias inteiros (os chefões de dez em dez)."""
    days = [d for (d,) in con.execute("SELECT DISTINCT substr(at, 1, 10) FROM pet_events ORDER BY 1 DESC LIMIT 4")][1:]
    if not days:
        return 0.0
    n = con.execute(f"SELECT COUNT(*) FROM pet_events WHERE user_id = ? AND kind = 'defense' AND substr(at, 1, 10) IN ({','.join('?' * len(days))})",
                    (user_id, *days)).fetchone()[0]
    return n * 10 / (24 * len(days))


def ilha(rule: dict, level: int, top: int) -> dict:
    """O que uma Ilha traz em média, e a energia que ele tem na volta a mais ou a menos que antes de sair."""
    t = pet.TRIPS["ilha"] | OLD_ILHA  # a Ilha do bichinho ativo, como era antes de 20/11/2026
    cap = petgear.CAP_K * level
    item_level = min(cap, 2 * level) if rule["level"] == "dobro" else max(min(cap, 2 * level), top)
    useful = item_level >= top - 10  # o item dez níveis abaixo do muro vale a metade: vira pó
    epic = rule["luck"] * _epic(1) + (1 - rule["luck"]) * _epic(0)
    po = rule["luck"] * _po(1) + (1 - rule["luck"]) * _po(0)
    per_level = pet.xp_for(level + 1) - pet.xp_for(level)
    return {"levels": t["xp"] / per_level, "items": t["gear"] if useful else 0.0, "item_level": item_level,
            "epics": t["gear"] * epic if useful else 0.0, "po": 0.0 if useful else t["gear"] * po,
            "capsules": t.get("capsule", 0.0), "energy": t["hours"] * (ASLEEP_H if rule["sleeps"] else AWAKE_H) - t["energy"]}


def climb(hours: float, rate: float, level: int) -> dict:
    """Subir a defesa: um de experiência por nível; no chefão (de dez em dez), um item com sorte no nível do lugar (abaixo
    do recorde: vira pó), a cápsula, a pedra e o açaí."""
    bosses = rate * hours / 10
    per_level = pet.xp_for(level + 1) - pet.xp_for(level)
    return {"levels": rate * hours * pet.XP["defesa"] / per_level, "items": 0.0, "epics": 0.0, "po": bosses * _po(1),
            "capsules": bosses * petdefense.CAPSULE_BOSS, "stone": bosses * petdefense.STONE_BOSS, "acai": bosses * petdefense.ACAI_BOSS,
            "energy": hours * AWAKE_H}


def wall(hours: float) -> dict:
    """Segurar o muro do recorde: os itens dele, com a garantia do épico."""
    items = PAYS_H * petdefense.FARM_GEAR_CAP * hours
    return {"levels": 0.0, "items": items, "epics": items * _pity_rate(), "po": 0.0, "capsules": 0.0, "energy": hours * AWAKE_H}


def usage(con: sqlite3.Connection) -> None:
    rows = con.execute("SELECT user_id, substr(at, 1, 10) AS day, text FROM pet_events WHERE kind = 'trip' ORDER BY at").fetchall()
    where = Counter(next((t["label"] for t in pet.TRIPS.values() if t["label"].lower() in r["text"].lower()), "?") for r in rows)
    pets = con.execute(f"SELECT COUNT(DISTINCT user_id) FROM pets WHERE {pet.LIVE}").fetchone()[0]
    print(f"O uso: {len(rows)} expedições voltaram, de {len({r['user_id'] for r in rows})} contas (com bichinho vivo: {pets}).")
    print("  por dia:", ", ".join(f"{d[8:10]}/{d[5:7]}: {n}" for d, n in sorted(Counter(r["day"] for r in rows).items())) or "nenhuma")
    print("  por destino:", ", ".join(f"{k}: {n}" for k, n in where.most_common()) or "nenhuma")


# a segunda rodada (20/11/2026, o dono: mandar um morador do rancho, com prêmios que não se acham em outro lugar): a
# chance de cada prêmio raro por Ilha, para medir o mês. São as doses da proposta, não o jogo de hoje
RANCH = {"cristal": pet.TRIPS["ilha"].get("crystal", .05), "ovo": pet.TRIPS["ilha"].get("egg", .01)}


def prizes(con: sqlite3.Connection, user_id: int, st: dict, rate: float) -> None:
    """O que a conta já tem de cada prêmio que o dono citou, quanto a subida da defesa já dá por dia e o que a viagem do
    morador daria por mês (1, 2 ou 3 Ilhas por dia), com o que ele deixa de fazer no ofício."""
    mats = dict(con.execute("SELECT key, n FROM pet_mats WHERE user_id = ?", (user_id,)).fetchall())
    items = st.get("items", {})
    cards = con.execute("SELECT COUNT(*) FROM collection WHERE run_id IN (SELECT id FROM runs WHERE user_id = ?)", (user_id,)).fetchone()[0]
    used = con.execute("SELECT COUNT(*) FROM pet_cards WHERE user_id = ?", (user_id,)).fetchone()[0]
    homes = [r[0] for r in con.execute("SELECT element FROM pets WHERE user_id = ? AND retired_at IS NULL AND stash IS NOT NULL"
                                       " AND json_extract(state, '$.job') IS NOT NULL", (user_id,))]
    print(f"  Os prêmios citados: guaraná {items.get('guarana', 0)} (a subida dá {rate * 24 * petdefense.BOOST_DROP:.1f} por dia),"
          f" açaí {items.get('acai', 0)} ({rate * 2.4 * petdefense.ACAI_BOSS:.1f} por dia), amora {items.get('amora', 0)},"
          f" amora-da-noite {items.get('amora_noite', 0)}, comida rara {sum(items.get(k, 0) for k in pet.RARE_OF.values())},"
          f" cristal {mats.get('cristal', 0)}, cartas que ainda podem virar ovo {cards - used}")
    print(f"  Os moradores ({len(homes)}): {', '.join(petranch.JOBS.get(e, petranch.JOBS['neutro'])[0] for e in homes) or 'nenhum'}")
    for n in (1, 2, 3):
        print(f"    {n} Ilha(s) por dia, num mês: {30 * n * RANCH['cristal']:.1f} cristais, {30 * n * RANCH['ovo']:.1f} ovos,"
              f" {30 * n * pet.TRIPS['ilha'].get('capsule', 0):.0f} cápsulas; o ofício para {n * pet.TRIPS['ilha']['hours']:.0f} h por dia")


# as sugestões #7 e #8 (23/11/2026): as doses da proposta, não o jogo de hoje. O guardião de cada destino tem um
# elemento (a pedra das Ruínas, a maré da Ilha) e "aguenta" tanto, na unidade do dano por segundo de um morador
# (`petarena.fighter`: o golpe vezes a cadência) numa sala de meia hora; a Trilha não tem guardião (a lore: sem perigo).
# A luta dura de 1 a `GUARD_MAX` salas; as salas que ela come saem do fim da viagem, onde ficam os achados raros
GUARD = {"ruinas": ("rocha", 14.0), "ilha": ("mare", 28.0)}
GUARD_MAX = 4
TAIL = {"ruinas": 3, "ilha": 4}  # as salas depois do guardião para quem vence numa sala a menos que a mediana (a calibragem)
RUINS_PO = 30  # o pó das Ruínas na proposta da #8 (a defesa dá de 100 a 130 por 8 horas, em qualquer nível)
# o dia de quem joga muito e de quem joga pouco: as viagens de cada destino por dia, com uma vaga por conta e com uma por
# destino. O "hoje" é o medido (todas na Ilha)
DAY_PLAN = {"ativo": {"hoje": {"ilha": 2}, "vagas": {"ilha": 2, "ruinas": 2, "trilha": 3}},
            "casual": {"hoje": {"ilha": 1}, "vagas": {"ilha": 1, "ruinas": 1}}}


def guard_rooms(f: dict, key: str) -> int:
    """As salas que o guardião de `key` segura o morador `f` (o lutador da arena)."""
    import math
    element, hold = GUARD[key]
    k = {1: 1.3, -1: .75, 0: 1.0}[pet.edge(f["element"], element)]
    return max(1, min(GUARD_MAX, math.ceil(hold / (f["dmg"] * f["rate"] * k))))


def residents_report(con: sqlite3.Connection) -> None:
    import math
    import time
    from cardline import petarena
    rows = con.execute("SELECT user_id, substr(at, 1, 16) AS at, text FROM pet_events WHERE kind = 'trip' AND at >= '2026-11-20T12'"
                       " AND text LIKE '%voltou de%' ORDER BY at").fetchall()
    where = Counter(next((t["label"] for t in pet.TRIPS.values() if t["label"].lower() in r["text"].lower()), "?") for r in rows)
    rare = sum(("cristal" in r["text"]) + ("ovo selvagem" in r["text"]) for r in rows)
    shy = sum("sensível" in r["text"] for r in rows)
    print(f"Os moradores viajando (desde 20/11): {len(rows)} voltas, de {len({r['user_id'] for r in rows})} contas;"
          f" por destino: {', '.join(f'{k}: {n}' for k, n in where.most_common()) or 'nenhuma'}; com o sensível: {shy};"
          f" cristais e ovos: {rare}")
    now = time.time()
    print("\nA força de cada morador (sem equipamento) e as salas que o guardião seguraria (Ruínas, Ilha):")
    for r in con.execute("SELECT * FROM pets WHERE retired_at IS NULL AND stash IS NOT NULL AND json_extract(state, '$.job') IS NOT NULL"
                         " ORDER BY user_id, id"):
        st = json.loads(r["state"])
        st.setdefault("element2", None)
        f = petarena.fighter(r, st, [], now)
        rooms = {k: guard_rooms(f, k) for k in GUARD}
        print(f"  conta {r['user_id']:>3} {r['name']:<12} {r['element']:<7} {st.get('rarity', 'comum'):<9} nível {pet.level_of(st.get('xp', 0)):>3}"
              f"  dano/s {f['dmg'] * f['rate']:>5.1f}  força 10^{math.log10(f['hp_max'] * f['dmg'] * f['rate']):.2f}"
              f"  salas: {rooms['ruinas']}, {rooms['ilha']}  (o achado raro: Ruínas x{(TAIL['ruinas'] + 1 - rooms['ruinas']) / (TAIL['ruinas'] - 1):.2f},"
              f" Ilha x{(TAIL['ilha'] + 1 - rooms['ilha']) / (TAIL['ilha'] - 1):.2f})")
    print("\nO dia com uma vaga por conta (hoje) e uma por destino (a #8):")
    for who, plans in DAY_PLAN.items():
        for name, plan in plans.items():
            t = pet.TRIPS
            caps = sum(n * t[k].get("capsule", 0) for k, n in plan.items())
            crys = sum(n * t[k].get("crystal", 0) for k, n in plan.items())
            xp = sum(n * t[k]["xp"] for k, n in plan.items())
            po = plan.get("ruinas", 0) * RUINS_PO
            print(f"  {who:<6} {name:<5} {sum(plan.values())} viagens: {caps:.1f} cápsulas, {30 * crys:.1f} cristais por mês,"
                  f" {xp} de experiência para os moradores, {po} de pó")


def _row(label: str, d: dict) -> str:
    return (f"  {label:<26} {d['levels']:>6.2f} {d['items']:>5.2f} {d['epics']:>6.3f} {d['po']:>5.0f} {d['capsules']:>8.2f}"
            f" {d['energy']:>7.0f}")


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else "data/cardline.db"
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    if "--moradores" in sys.argv:
        residents_report(con)
        return
    usage(con)
    print(f"\nO item com a sorte do chefão: {_epic(1):.2%} épico ou melhor e {_po(1):.1f} de pó; sem ela: {_epic(0):.2%} e"
          f" {_po(0):.1f}. O muro: {_pity_rate():.1%} épico por item, com a garantia. A energia por hora: acordado"
          f" {AWAKE_H:.2f}, dormindo {ASLEEP_H:.2f}. O treino: {TRAIN_XP:.2f} de experiência por energia.")
    head = f"  {'':<26} {'níveis':>6} {'itens':>5} {'épicos':>6} {'pó':>5} {'cápsulas':>8} {'energia':>7}"
    for row in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY user_id"):
        st = json.loads(row["state"])
        level = pet.level_of(st.get("xp", 0))
        top, rate = wall_level(con, row["user_id"], level), climb_rate(con, row["user_id"])
        print(f"\nConta {row['user_id']}: nível {level}, item do muro no {top} (teto {petgear.CAP_K * level}), sobe {rate:.0f} níveis"
              f" por hora, {st.get('capsules', 0)} cápsulas fechadas")
        print("  As 8 horas (itens e épicos: só os do nível do muro; energia: a que sobra no fim)")
        print(head)
        print(_row("subir a defesa", climb(NIGHT, rate, level)))
        print(_row("segurar o muro", wall(NIGHT)))
        print(_row("dormir", {"levels": 0, "items": 0, "epics": 0, "po": 0, "capsules": 0, "energy": NIGHT * ASLEEP_H}))
        for name, rule in RULES.items():
            if name == "C":
                continue  # o C é a Ilha do A com a defesa andando junto: aparece no dia
            r = ilha(rule, level, top)
            print(_row(f"Ilha, regra {name} (item {r['item_level']})", r))
        print("  O dia: 16 h subindo e a noite (8 h)")
        print(head)
        day = climb(DAY, rate, level)
        for label, night in (("dormindo", {"levels": 0, "items": 0, "epics": 0, "po": 0, "capsules": 0, "energy": NIGHT * ASLEEP_H}),
                             *((f"na Ilha, regra {n}", ilha(r, level, top) if not r["defends"] else
                                {k: v + climb(NIGHT, rate, level).get(k, 0) - (NIGHT * AWAKE_H if k == "energy" else 0)
                                 for k, v in ilha(r, level, top).items() if k != "item_level"} | {"energy": ilha(r, level, top)["energy"]})
                               for n, r in RULES.items())):
            print(_row(label, {k: day[k] + night[k] for k in ("levels", "items", "epics", "po", "capsules", "energy")}))
        prizes(con, row["user_id"], st, rate)


if __name__ == "__main__":
    main()
