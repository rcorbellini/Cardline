"""O covil dos chefões (16/11/2026; o chamado, 23/11/2026): o chefão de cada lugar, em graus sem fim, com prêmio que não
cai em outro lugar.

O dono: "chefes praticamente impossíveis com loots melhores; uma vez que consegue derrotar, farmar precisa ainda ser difícil;
os itens deles precisam ser algo diferente, que não cai em outro lugar e ajuda de fato". E, na sugestão #14 (23/11/2026):
"a luta coletiva igual boss de tempo em tempo, não quero outra mecânica pra mesma coisa".

- **O chamado:** a pessoa chama o chefão do lugar onde o bichinho está, num grau (`summon`). Ele chega no campo da defesa
  como o chefão de evento (`petdefense.called_at`) e fica `STAY` segundos. Desde 07/12/2026, a luta é a luta solta do
  chefão de evento (`petlive`, `petreunion.fight` com o chefão do grau): quem estiver no lugar bate nele, cada um de verdade,
  na escala do muro (o perfil "covil" do lutador), e o chefão cresce com o grau (`petreunion.lair_ref`, desde 14/12/2026: a
  carapaça, o golpe e a vida); a vida cai a soma das partes, uma vez. A vida
  é **fixa pelo grau** (não segue a força de ninguém: a trava "sem liga nivelada").
- **Os graus:** o grau T equivale ao nível de defesa `level(T)` (o I no 600, de 10 em 10 desde 08/12/2026, sem fim; era
  de 50 em 50: um grau tinha 37 vezes a vida do anterior, e quase todo chamado caía num instante ou não saía do lugar,
  `docs/bichinho-covil-degrau.md`). A vida dele é a de
  `ROUNDS` rodadas do dano de um bichinho sozinho que segura o muro nesse nível (`SIEGE_K` vidas de monstrinho por rodada,
  medido em 23/11/2026 com os bichinhos ativos: `scripts/bichinho_covil.py`). Vencer um grau abre o seguinte.
- **A mecânica da semana** (`AFFIXES`, duas por semana, as mesmas para todo mundo no chamado:
  `petreunion.solo_event`): blindado, espelho, furioso, curandeiro, imune a um elemento.
- **Os chamados** (30/11/2026, o dono): custam comida, não energia, e não têm limite por dia (`cost`). Cada chefão come
  a comida comum do lugar dele e a rara do elemento dele (a Gosmatriz, sem elemento, come biscoito e qualquer rara); a
  rara cresce devagar com o grau. A comida rara sobrava (cada chefão da defesa dá uma), e a energia e os três chamados
  por dia faziam ninguém subir o covil. Um chefão por vez em cada lugar.
- **O que segura o farm sem o limite do dia:** o prêmio grande da semana só sai na beira (`best + 1`, o `best` e os
  `WINDOW` graus abaixo dele); abaixo, só fragmentos. A repetida do `best` paga o item, o pó, as moedas e a experiência,
  mas a pedra, a relíquia e o ovo só saem na primeira vitória da semana. Desde 20/12/2026, o grau já vencido paga a metade
  do que o grau novo paga (`REPEAT_PART` contra `NEW_PART`, as duas do prêmio inteiro de antes): subir rende mais que farmar.
  A pedra, a relíquia e o ovo não caem com a parte: o grau novo dá a chance inteira mais a parte dele (`week_odds`). Os fragmentos (de quem chamou e de quem ajudou)
  saem sempre no grau novo da semana (`fresh`) e, nos graus já vencidos, só nos `FRAG_CALLS` primeiros chamados do dia de
  cada chefão, como no tempo dos três chamados (30/11/2026, o dono: vencer um grau novo não perde a leva dele): a comida não
  adianta a Rainha das Doze.
- **O prêmio**, quando ele cai (`settle`, pago com o do evento, `petdefense.collect_boss`): a primeira vitória da semana em
  cada grau dá o prêmio grande para quem chamou (um item do nível do grau, com a sorte do chefão; pó de forja; às vezes a
  pedra de proteção; às vezes a **relíquia** do chefão, mais nos graus altos, e do VIII em diante já com três estrelas).
  Depois, na mesma semana, o mesmo grau só dá fragmentos dele, que sobem a relíquia de estrela (`petgear.RELICS`). Quem
  ajudou ganha os fragmentos pela parte do dano. Quem chamou leva metade do prêmio garantida e a outra metade pela parte do
  dano (`SHARE_FIXED`, `cut`, desde 20/12/2026). Do grau X em diante, os fragmentos param de crescer (a estrela é o ralo
  deles); o pó segue com o peso do elevar (`po`, desde 30/11/2026), e as moedas e a experiência continuam.
"""

from __future__ import annotations

import json
import math
import random
import sqlite3
import zlib
from datetime import datetime, timedelta

from . import auth, feed, pet, petchest, petdefense, petgear, petgoals, petmetrics, petreunion

TIERS = 10  # o X de antes, no grau de antes (`worth`): daqui em diante a pedra e a relíquia param de crescer e o pó segue o elevar (e vencer o X é o objetivo da vida)
# o nível de defesa do grau I e o degrau entre um grau e o seguinte (antes, do 20 ao 650 em dez graus: abaixo do muro de todo
# mundo). Com 100 níveis, um grau tinha 1.400 vezes a vida do anterior; com 50, 37 vezes: a faixa em que o chefão cai entre 3 e
# 60 minutos tem uns 45 níveis, e cada bichinho tinha menos de um grau de luta de verdade (93% dos chamados caíam em até 5
# min). Com 10 (2,1 vezes, 08/12/2026, o dono: "de um lvl pra outro você passa de derrotar o chefe rapidamente para não tirar
# nada de dano"), uns 4,5 graus de luta por bichinho (scripts/bichinho_covil_degrau.py)
FIRST, STEP = 600, 10
GEAR_PERCENT = 90  # o equipamento acompanha o grau, com menos folga sobre a força necessária para vencer
# o degrau em que os prêmios foram medidos (até 08/12/2026): o prêmio e o custo de um grau são os do grau de antes no mesmo
# nível (`worth`), e o grau novo, vencido pela primeira vez, paga a parte dele (`NEW_PART`): subir 50 níveis rende o mesmo de antes
BASE_STEP = 50
COST_PART = STEP / BASE_STEP  # a comida do grau novo: subir 50 níveis custa a de um chamado de antes
# o prêmio grande pela parte (20/12/2026, o dono: "o cheio de hoje tá muito agressivo, faz o cheio ser mais próximo do 20%
# (pode ser ligeiramente a mais, talvez uns 25%) de hoje e o não cheio ser 50% dele. Mas inverte sim"). Até então o grau
# novo pagava 20% (a parte do degrau) e repetir o melhor pagava o prêmio inteiro toda vez: farmar o melhor rendia 5 vezes
# mais que subir. Agora o grau novo paga `NEW_PART` do prêmio inteiro (`prize` com parte 1, a régua), e os graus já
# vencidos (repetir o melhor e a primeira da semana nos da beira) pagam `REPEAT_PART`, a metade: subir rende o dobro
NEW_PART = .25
REPEAT_PART = NEW_PART / 2
# o bônus da semana (a pedra, a relíquia e o ovo, só na primeira vitória da semana em cada grau da beira) soma sobre o grau
# novo em vez de competir com ele (20/12/2026, a ideia 77 do dono: "o bônus semanal deveria somar sobre o grau novo, não
# competir com ele — primeira da semana em grau novo pagando mais que os 25% da beira repetida"). As chances não seguem a
# parte: o grau já vencido as dá inteiras (`week_odds` 1), e o grau novo, inteiras mais a parte dele (1 + `NEW_PART`)
# a chance-base do bônus da semana (21/12/2026, a revisão com o dono): somar a parte do grau novo sobre a chance inteira
# multiplicava por 6,2 a pedra, a relíquia e o ovo de quem sobe (no jogo de verdade, 543 graus novos e 6 repetidos numa
# semana: as relíquias iriam de 62 para ~390). A base vezes `WEEK_BASE` mantém a ordem pedida (o novo paga mais que o
# repetido) e deixa o total perto do de antes: o grau novo, 1,25 × 0,2 = 0,25 da chance cheia (era 0,2)
WEEK_BASE = .2
# o prêmio de quem chama pela parte do dano (20/12/2026, o dono: "metade do prêmio todos ganham, a outra metade é
# proporcional"). Antes, quem chamou levava o prêmio cheio com 0% do dano: o salto no Devorador 141 pagou à Bibi, que não
# bateu, o mesmo que o Golem 141 pagou com 100%. Agora a parte fixa vale estar lá e o resto vem de bater (`cut`): as
# quantidades e todas as chances (o item e o bônus da semana) vezes ela
SHARE_FIXED = .5
X_LEVEL = FIRST + BASE_STEP * (TIERS - 1)  # o nível do X de antes (1.050): o objetivo da vida
ROUNDS = 18  # a vida do grau: tantas rodadas (meia hora) do dano de quem segura o muro no nível dele, sozinho
SIEGE_K = 16.0  # o dano de uma rodada no chefão, em vidas de monstrinho do nível do muro de quem bate (a mediana dos bichinhos ativos, 23/11/2026)
STAY = 3600.0  # quanto o chefão chamado fica no campo
FRAG_CALLS = 3  # os chamados do dia, em cada chefão, num grau já vencido que dão fragmentos (a quem chamou e a quem ajudou): o ritmo de antes
WINDOW = 2  # os graus abaixo do melhor que ainda dão o prêmio grande da semana (com o melhor e o seguinte, quatro)
# o salto (08/12/2026, a ideia do dono: "estou no 10, quero ter opção de ir pro 11 e também de ir pro 15 e 20 direto, mas pro 15
# eu pagaria 5× o custo e receberia 5× a recompensa"): o chamado pode ir até tantos graus acima do melhor; ele come a comida de
# cada grau do caminho e, se o chefão cai, paga o prêmio de cada um (`settle`), como se fossem vencidos um a um. O que muda é o
# tempo (um chamado em vez de vários) e o risco: se ele não cai na hora, a comida dos graus todos foi gasta
JUMP = 10
JUMPS = (5, 10)  # os saltos que a página oferece, além do grau seguinte
# a experiência de um grau: XP_GRADE vezes o grau de antes (`worth`), até o X (`TIERS`), e só no grau vencido pela primeira
# vez (09/12/2026, a decisão do dono, a opção B de docs/bichinho-xp-covil.md): sem teto, um chamado no grau 300 dava 1.216
# (um dia e meio de defesa) e o covil era 78% a 92% da experiência de quem chama; repetir o grau dá o item, o pó e as moedas
XP_GRADE = 20
COMMON_FOOD = 8  # a comida comum do lugar em cada chamado
# o Bolo de festa completa a rara que falta (14/12/2026, o dono: "o custo do bolo não podia ser 1:1 com a rara, ele teria
# que ser mais"): ele é curinga de qualquer elemento, então cada rara que falta custa dois bolos, sem teto de quantas
CAKE_PER_RARE = 2
EGG_CHANCE = .03  # o ovo do elemento do chefão, na primeira vitória da semana (a raridade pelo grau, `pet.odds`)
QUEEN_ENERGY = 20  # a energia do chamado avulso da Rainha, que saiu em 14/12/2026 (o dono: ela vem só pela oferenda na Reunião); fica para as réguas antigas
RELIC_CHANCE = (0, .02, .03, .04, .06, .08, .11, .14, .18, .22, .25)  # na primeira vitória da semana, por grau (do X em diante, a do X)
ANCESTRAL = 8  # do VIII de antes (`worth`, o grau 36) em diante a relíquia sai com três estrelas
STONE = .3  # a chance da pedra de proteção na primeira vitória da semana (mais 5% por grau de antes, até o X de antes)
AFFIXES = {
    "blindado": {"label": "Blindado", "text": "A casca segura 40% do golpe e do poder (o combo passa)."},
    "espelho": {"label": "Espelho", "text": "Um quinto do golpe e do poder bate no espelho e volta (o combo passa)."},
    "furioso": {"label": "Furioso", "text": "Na segunda metade da estada, ele ataca de longe duas vezes mais depressa: derrube antes."},
    "curandeiro": {"label": "Curandeiro", "text": "As curandeiras dele fecham um quarto de cada ferida."},
    "imune": {"label": "Imune", "text": "O combo com um elemento quase não machuca (um quarto do dano)."},
}
WHEEL_LABELS = {"brasa": "à Brasa", "mare": "à Maré", "folha": "à Folha", "raio": "ao Raio", "sombra": "à Sombra", "rocha": "à Rocha"}
_ROMAN = ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"),
          (5, "V"), (4, "IV"), (1, "I"))


def roman(n: int) -> str:
    """O nome do grau: em algarismos romanos até o X e, dali em diante, em arábicos (08/12/2026: com o degrau de 10 níveis os
    graus chegam às centenas, e o CCCXXXI não cabia na tela nem se lia; a página já mostrava assim o grau do mapa e da arca)."""
    if n > 10:
        return str(n)
    out = ""
    for v, s in _ROMAN:
        while n >= v:
            out, n = out + s, n - v
    return out


def week(now: float) -> str:
    """A semana (ISO) de agora: o prêmio grande e as mecânicas valem por ela."""
    y, w, _ = datetime.fromtimestamp(now).isocalendar()
    return f"{y}-{w:02d}"


def affixes(now: float) -> dict:
    """As duas mecânicas da semana (as mesmas para todo mundo) e, com a imunidade, o elemento."""
    return roll_affixes(f"covil:{week(now)}")


def roll_affixes(seed: str) -> dict:
    """Duas mecânicas e, se vier o Imune, o elemento protegido."""
    rng = random.Random(seed)
    keys = rng.sample(sorted(AFFIXES), 2)
    out = {"keys": keys, "element": rng.choice(pet.WHEEL) if "imune" in keys else None}
    out["labels"] = [AFFIXES[k]["label"] + (f" {WHEEL_LABELS[out['element']]}" if k == "imune" else "") for k in keys]
    out["texts"] = [AFFIXES[k]["text"] for k in keys]
    return out


def bosses() -> dict[str, dict]:
    """Os chefões com covil: um por lugar de defesa que tem chefão (o Forte não tem)."""
    return {place: spec for place, spec in petdefense.BOSSES.items() if place in petdefense.OF}


def level(tier: int) -> int:
    """O nível de defesa que o grau equivale."""
    return FIRST + STEP * (tier - 1)


def tier_at(lvl: int) -> int:
    """O grau que equivale a um nível de defesa (`level` ao contrário), no mínimo o I: a régua do pó e da comida da Reunião,
    pelo recorde da conta."""
    return max(1, 1 + (int(lvl) - FIRST) // STEP)


def worth(tier: int) -> float:
    """O grau de antes de 08/12/2026 (de 50 em 50) no mesmo nível, com fração: a régua do prêmio e do custo."""
    return 1 + (level(tier) - FIRST) / BASE_STEP


def part(tier: int, best: int) -> float:
    """A parte do grau no prêmio grande: `NEW_PART` no grau ainda não vencido (acima do melhor), `REPEAT_PART` nos já
    vencidos (20/12/2026, o dono: subir paga mais que repetir)."""
    return NEW_PART if tier > best else REPEAT_PART


def week_odds(new: bool) -> float:
    """O peso das chances do bônus da semana (a pedra, a relíquia e o ovo): o inteiro no grau já vencido, e o inteiro mais a
    parte do grau novo (`NEW_PART`) no grau ainda não vencido, que assim nunca dá menos que repetir a beira; as duas vezes
    a base (`WEEK_BASE`)."""
    return WEEK_BASE * (1 + NEW_PART if new else 1.0)


def cost_part(tier: int, best: int) -> float:
    """A parte do grau na comida do chamado: `COST_PART` no grau ainda não vencido, 1 nos outros."""
    return COST_PART if tier > best else 1.0


def cut(share: float) -> float:
    """A parte do prêmio de quem chamou: `SHARE_FIXED` garantida e o resto pela parte do dano (`share`, de 0 a 1)."""
    return SHARE_FIXED + (1 - SHARE_FIXED) * min(1.0, max(0.0, share))


def x_tier() -> int:
    """O grau do X de antes (o nível 1.050): vencê-lo é o objetivo da vida."""
    return 1 + (X_LEVEL - FIRST) // STEP


# o bônus da troca dos pesos dos itens (04/12/2026, o dono: o pó vem do covil, "desde que [seja] viável pra ele ir farmando e
# subindo seus itens"; "como bônus dessa mudança e não como constância"): quem já segurou a defesa num nível alto não sobe a
# escada do grau I. Uma vez só, o covil de cada chefão abre até tantos graus abaixo do que equivale ao recorde da defesa
OPEN_BELOW = 2  # em graus de antes (`BASE_STEP`): 100 níveis abaixo do recorde


def open_to_wall(con: sqlite3.Connection, now: float, step: int = STEP) -> list[dict]:
    """Abre o covil de cada conta até `OPEN_BELOW` graus de antes (100 níveis) abaixo do que equivale ao melhor recorde dela
    na defesa, nos doze chefões, sem baixar o melhor grau de ninguém. Uma linha no diário do bichinho ativo conta. Devolve o
    que abriu. `step` é o degrau dos graus guardados: a migração de 04/12/2026 roda antes da conversão de 08/12 e grava nos
    graus de 50 em 50 (`BASE_STEP`), que a conversão leva aos de agora."""
    out = []
    for user_id, wall in con.execute("SELECT user_id, MAX(best) FROM pet_defense WHERE user_id IN (SELECT id FROM users)"
                                     " GROUP BY user_id ORDER BY user_id").fetchall():
        tier = (int(wall or 0) - FIRST - OPEN_BELOW * BASE_STEP) // step + 1
        if tier < 1:
            continue
        opened = 0
        for spec in bosses().values():
            had = con.execute("SELECT best FROM pet_lairs WHERE user_id = ? AND boss = ?", (user_id, spec["key"])).fetchone()
            if had and had[0] >= tier:
                continue
            opened += 1
            con.execute("INSERT INTO pet_lairs(user_id, boss, best) VALUES (?, ?, ?)"
                        " ON CONFLICT(user_id, boss) DO UPDATE SET best = MAX(best, excluded.best)", (user_id, spec["key"], tier))
        if opened:
            row = con.execute("SELECT * FROM pets WHERE user_id = ? AND retired_at IS NULL AND stash IS NULL ORDER BY id DESC LIMIT 1",
                              (user_id,)).fetchone()
            if row:
                pet._event(con, row, "boss", f"O covil abriu até o grau {roman(tier)} em {opened} chefões, pelo recorde de"
                           f" {wall} na defesa: o pó de forja do grau alto já está ao alcance para subir todos os itens.",
                           now, ref="covil-aberto")
        out.append({"user": user_id, "wall": wall, "tier": tier, "opened": opened})
    return out


def tier_hp(place: str, tier: int) -> float:
    """A vida do chefão no grau: `ROUNDS` rodadas de quem segura o muro no nível dele (a mesma em todo lugar)."""
    return ROUNDS * SIEGE_K * petdefense.hp_at(level(tier))


def relic_chance(tier: int) -> float:
    """A chance da relíquia pelo grau de antes no mesmo nível, entre um e o seguinte em linha reta."""
    w = worth(tier)
    if w >= TIERS:
        return RELIC_CHANCE[TIERS]
    i = int(w)
    return RELIC_CHANCE[i] + (RELIC_CHANCE[i + 1] - RELIC_CHANCE[i]) * (w - i)


def _row(con: sqlite3.Connection, user_id: int, boss: str) -> dict:
    r = con.execute("SELECT * FROM pet_lairs WHERE user_id = ? AND boss = ?", (user_id, boss)).fetchone()
    return {"best": r["best"], "week": r["week"], "won": json.loads(r["won"] or "[]"), "day": r["day"], "tries": r["tries"]} if r else \
        {"best": 0, "week": None, "won": [], "day": None, "tries": 0}


def _best_defeated(con: sqlite3.Connection, user_id: int, place: str, best_paid: int, now: float) -> int:
    """A queda já libera o próximo grau. O melhor grau pago fica separado para calcular o prêmio em `settle`."""
    best = con.execute("SELECT MAX(tier) FROM pet_bosses WHERE owner = ? AND place = ? AND done <= ?",
                       (user_id, place, now)).fetchone()[0]
    return max(best_paid, best or 0)


def _save(con: sqlite3.Connection, user_id: int, boss: str, r: dict) -> None:
    con.execute("INSERT INTO pet_lairs(user_id, boss, best, week, won, day, tries) VALUES (?, ?, ?, ?, ?, ?, ?)"
                " ON CONFLICT(user_id, boss) DO UPDATE SET best = excluded.best, week = excluded.week, won = excluded.won,"
                " day = excluded.day, tries = excluded.tries",
                (user_id, boss, r["best"], r["week"], json.dumps(r["won"]), r["day"], r["tries"]))


def po(tier: int) -> int:
    """O pó do prêmio grande: 20 por grau até o X; depois, cresce com o mesmo peso do elevar (`petgear.ELEVATE_SCALE`),
    então um chamado na beira compra sempre os mesmos níveis de elevar (30/11/2026, o dono: o fim de jogo sofria com o pó
    parado em 200 e o item cada vez mais caro). No L de antes (o 246), 476; no C de antes, 821."""
    w = worth(tier)
    if w <= TIERS:
        return round(20 * w)
    k = petgear.ELEVATE_SCALE
    return round(20 * TIERS * (1 + level(tier) / k) / (1 + X_LEVEL / k))


def rare_food(tier: int) -> int:
    """A comida rara do chamado, pelo grau de antes no mesmo nível (`worth`): 1 no I, 3 no VI, 7 no 46, 12 no 246, 14
    no 496. Cresce devagar porque a renda de comida segue os níveis subidos por dia, não o grau."""
    return 1 + int(2 * math.log2(max(1.0, worth(tier))))


def cost(place: str, tier: int, part: float = 1.0) -> dict:
    """O que o chefão do lugar come no grau: a comum do lugar e a rara do elemento dele (`None`: qualquer rara). No grau novo
    (`part`, o `COST_PART`), a parte dele (08/12/2026, a pergunta do dono: "se agora ele dá menos recompensa, o custo ficou
    menor?"): subir 50 níveis custa a comida de um chamado de antes, como paga o prêmio de um."""
    element = bosses()[place]["element"]
    some = lambda n: n if part >= 1 else max(1, round(n * part))  # noqa: E731
    return {"common": pet.PLACES[place].get("item") or "biscoito", "n": some(COMMON_FOOD),
            "rare": pet.RARE_OF.get(element), "rare_n": some(rare_food(tier))}


def path_cost(place: str, best: int, tier: int) -> dict:
    """A comida do chamado no grau `tier` com o melhor `best`: a de cada grau novo do caminho (o salto), somada; num grau já
    vencido ou no seguinte, a dele só."""
    first = best + 1 if tier > best + 1 else tier
    costs = [cost(place, g, cost_part(g, best)) for g in range(first, tier + 1)]
    return costs[0] | {"n": sum(c["n"] for c in costs), "rare_n": sum(c["rare_n"] for c in costs), "grades": len(costs)}


def jump_view(place: str, best: int, tier: int) -> dict:
    """O salto para a página: do grau seguinte ao `tier`, a comida somada (`path_cost`) e o prêmio grande somado de cada grau
    novo (as quantidades; o item como o número esperado, e a pedra, a relíquia e o ovo como a chance de ao menos um; `stones`
    segue com o número esperado de pedras)."""
    grades = list(range(best + 1, tier + 1))
    pz = [prize(g, part(g, best), True) for g in grades]
    some = lambda ps: 1.0 - math.prod(1.0 - p for p in ps)  # noqa: E731
    return {"tier": tier, "roman": roman(tier), "from": best + 1, "grades": len(grades), "cost": path_cost(place, best, tier),
            "po": sum(p["po"] for p in pz), "frags": sum(p["frags"] for p in pz), "coins": sum(p["coins"] for p in pz),
            "xp": sum(p["xp"] for p in pz), "items": round(sum(p["part"] for p in pz), 2), "stones": round(sum(p["stone"] for p in pz), 2),
            "stone": round(some([p["stone"] for p in pz]), 3),
            "relic": round(some([min(1.0, relic_chance(g) * p["week"]) for g, p in zip(grades, pz)]), 3),
            "egg": round(some([min(1.0, EGG_CHANCE * p["week"]) for p in pz]), 3), "level": level(tier)}


def _pay(state: dict, c: dict, use_cake: bool = False) -> dict[str, int] | None:
    """Tira a comida da bolsa. Qualquer rara: das que ele tem mais. Com `use_cake`, o bolo completa as raras que faltarem
    (`CAKE_PER_RARE` por rara); sem o bastante, não tira nada (None)."""
    items = state["items"]
    if items.get(c["common"], 0) < c["n"]:
        return None
    have = items.get(c["rare"], 0) if c["rare"] else sum(items.get(key, 0) for key in pet.RARE_OF.values())
    missing = max(0, c["rare_n"] - have)
    spent = {c["common"]: c["n"]}
    if missing:
        if not use_cake or items.get("bolo", 0) < missing * CAKE_PER_RARE:
            return None
        spent["bolo"] = missing * CAKE_PER_RARE
    left = c["rare_n"] - missing
    if c["rare"]:
        if left:
            spent[c["rare"]] = left
    else:
        for key in sorted(pet.RARE_OF.values(), key=lambda k: -items.get(k, 0)):
            take = min(left, items.get(key, 0))
            if take:
                spent[key], left = take, left - take
    for key, n in spent.items():
        items[key] -= n
    return spent


def fresh(con: sqlite3.Connection, owner: int, place: str, tier: int, t0: float) -> bool:
    """Se o chamado em `t0` é num grau novo: não vencido nesta semana antes dele e na beira do melhor de então (`WINDOW`).
    O grau novo sempre dá fragmentos; os já vencidos entram no limite do dia (`carries_frags`)."""
    d = datetime.fromtimestamp(t0)
    monday = (d - timedelta(days=d.weekday())).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    won, best = con.execute("SELECT MAX(CASE WHEN tier = ? AND done >= ? THEN 1 ELSE 0 END), MAX(tier) FROM pet_bosses"
                            " WHERE owner = ? AND place = ? AND tier > 0 AND done IS NOT NULL AND done < ?",
                            (tier, monday, owner, place, t0)).fetchone()
    return not won and tier >= (best or 0) - WINDOW


def carries_frags(con: sqlite3.Connection, slot: int) -> bool:
    """Se o chamado dá fragmentos: sempre no grau novo (`fresh`); num grau já vencido, só nos `FRAG_CALLS` primeiros
    chamados assim do dia de quem chamou, naquele chefão."""
    b = con.execute("SELECT owner, place, tier, t0 FROM pet_bosses WHERE slot = ?", (slot,)).fetchone()
    if b is None or b["t0"] is None:
        return True
    if fresh(con, b["owner"], b["place"], b["tier"], b["t0"]):
        return True
    start = datetime.fromtimestamp(b["t0"]).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    calls = con.execute("SELECT tier, t0 FROM pet_bosses WHERE owner = ? AND place = ? AND tier > 0 AND t0 >= ? AND t0 <= ?",
                        (b["owner"], b["place"], start, b["t0"])).fetchall()
    return sum(not fresh(con, b["owner"], b["place"], c["tier"], c["t0"]) for c in calls) <= FRAG_CALLS


def prize(tier: int, part: float = 1.0, new: bool | None = None, cut: float = 1.0) -> dict:
    """O prêmio do grau, para a página desenhar (os mesmos números de `settle`): o pó, a chance da pedra, os fragmentos e as
    moedas da primeira vitória da semana, e os fragmentos da vitória repetida, pelo grau de antes no mesmo nível (`worth`).
    Os fragmentos crescem com o grau, sem teto (02/12/2026, o dono: 20 no grau 29 contra 1.200 da última estrela); o pó
    segue o elevar (`po`). Sem `part`, o prêmio inteiro: a régua. `part` é a parte do grau (`part`, a função: `NEW_PART` no
    grau novo, `REPEAT_PART` no já vencido): o pó, as moedas e a chance do item vezes ela. A pedra, a relíquia e o ovo (o
    bônus da semana) vão pelo `week` (`week_odds`): inteiros no grau já vencido, e com a parte a mais no grau novo. A experiência
    (`XP_GRADE`) só no grau novo (`new`; sem dizer, o de `part` igual a `NEW_PART`) e com o teto do X, como a pedra
    (09/12/2026, a decisão do dono). Os fragmentos ficam fora da parte do grau já vencido: o grau novo dá a parte dele
    (arredondada para cima), e o já vencido, os de sempre (o teto deles é o limite do dia, `FRAG_CALLS`). `cut` é a parte
    de quem chamou pelo dano (`cut`, a função): tudo vezes ela, as quantidades e as chances (`odds`, a do item; `week`, a do
    bônus da semana). Os fragmentos arredondam para cima, então quem chamou leva ao menos um."""
    w = worth(tier)
    t = min(w, TIERS)
    new = part == NEW_PART if new is None else new
    week = week_odds(new) * cut
    k = part * cut
    return {"po": round(po(tier) * k), "stone": round(min(1.0, (STONE + .05 * t) * week), 3), "week": week,
            "frags": math.ceil(2 * w * (part if new else 1.0) * cut - 1e-9), "coins": round(50 * w * k),
            "xp": round(XP_GRADE * t * k) if new else 0, "repeat": math.ceil(round(w) * cut - 1e-9), "part": part, "odds": k}


def star_cost(stars: int | None) -> int | None:
    """Os fragmentos da próxima estrela da relíquia (`star`); sem a relíquia ou com todas as estrelas, nenhum."""
    return petgear.STAR_FRAG * max(1, stars) if stars and stars < petgear.STARS_MAX else None


def _called(con: sqlite3.Connection, place: str, now: float, user_id: int) -> dict | None:
    """O chefão chamado de pé neste lugar agora, para a página: o grau, a vida, até quando e se foi a conta que chamou."""
    boss = petdefense.called_at(con, place, now)
    if boss is None:
        return None
    life = petdefense.boss_life(con, boss)
    return {"tier": boss["tier"], "roman": roman(boss["tier"]), "hp": life["hp"], "hp_max": life["hp_max"], "down": life["done"] is not None,
            "ends_at": petdefense._iso(boss["end"]), "mine": boss["owner"] == user_id}


def view(con: sqlite3.Connection, user_id: int, here: str, now: float) -> dict:
    """O covil para a página: a mecânica da semana e cada chefão (o grau aberto, o melhor, os vencidos na semana, os
    chamados de hoje, o chefão chamado de pé no lugar, a relíquia que a conta tem e os fragmentos). Os graus mostrados são
    os perto da beira: os cinco abaixo do aberto e ele."""
    wk, day = week(now), datetime.fromtimestamp(now).date().isoformat()
    mats = petgear.mats(con, user_id)
    have = {r["effect"]: petgear.refine_of(r) for r in con.execute("SELECT * FROM pet_gear WHERE user_id = ? AND kind = ?", (user_id, petgear.RELIC))}
    out = []
    for place, spec in bosses().items():
        r = _row(con, user_id, spec["key"])
        relic = petgear.RELICS[spec["key"]]
        best = _best_defeated(con, user_id, place, r["best"], now)
        top = best + 1
        out.append({"place": place, "key": spec["key"], "label": spec["label"], "here": place == here, "element": spec["element"],
                    "egg_element": pet.ELEMENTS[spec["element"] or "neutro"]["label"].lower(),
                    "text": spec["text"], "best": best, "best_roman": roman(best) if best else None, "open": top,
                    "won": r["won"] if r["week"] == wk else [], "calls": r["tries"] if r["day"] == day else 0,
                    "called": _called(con, place, now, user_id) if place == here else None,
                    "relic": {"label": relic["label"], "text": petgear.relic_text(spec["key"], have.get(spec["key"]) or 1), "build": relic.get("build"), "stars": have.get(spec["key"]),
                              "frags": mats.get(f"frag:{spec['key']}", 0), "need": star_cost(have.get(spec["key"]))},
                    "tiers": [{"tier": t, "roman": roman(t), "level": level(t), "relic": min(1.0, relic_chance(t) * week_odds(t > best)),
                               "cost": cost(place, t, cost_part(t, best)), "big": t >= r["best"] - WINDOW, "egg": min(1.0, EGG_CHANCE * week_odds(t > best)),
                               "egg_odds": [[pet.MON_RARITIES[k]["label"], v] for k, v in egg_odds(t).items() if v >= .001]}
                              | prize(t, part(t, best), t > best)
                              for t in range(max(1, top - 5), top + 1)],
                    "jumps": [jump_view(place, best, best + k) for k in JUMPS if k <= JUMP]})
    return {"week": wk, "affixes": affixes(now), "bosses": out, "frag_calls": FRAG_CALLS, "window": WINDOW, "jump": JUMP, "rares": sorted(pet.RARE_OF.values()),
            "foods": {k: pet.ITEMS[k]["label"] for k in {*pet.RARE_OF.values(), *(cost(pl, 1)["common"] for pl in bosses())}}, "stars_max": petgear.STARS_MAX,
            "stay": STAY, "first": FIRST, "step": STEP, "cake": {"per_rare": CAKE_PER_RARE}, "queen": queen_view(con, user_id, here, now)}


def tell_here(con: sqlite3.Connection, user: auth.User, place: str, slot: int, what: str, until: float, now: float) -> int:
    """O chamado entra no diário de quem está no lugar (04/12/2026, o dono: "quando alguém chama o covil no mapa que você
    tá, acho importante isso tá visível lá"): o bichinho ativo de cada outra conta que está lá, uma linha por chamado.
    Quem chamou aparece pelo @ só para quem pode ver a conta dele; para os outros, "Alguém". Devolve quantos souberam."""
    told = 0
    for other in con.execute("SELECT * FROM pets WHERE place = ? AND user_id != ? AND retired_at IS NULL AND stash IS NULL",  # o ativo (a reserva e os moradores têm `stash`)
                             (place, user.id)).fetchall():
        viewer = auth.get_user(con, other["user_id"])
        sees = viewer is not None and user.id in feed.visible(con, viewer)
        who = (f"@{user.handle}" if user.handle else user.name) if sees else "Alguém"
        told += pet._event(con, other, "boss", f"{who} chamou {what} {petdefense.IN[place]}, onde {other['name']} está: fica até "
                                                f"{datetime.fromtimestamp(until).strftime('%Hh%M')}, e quem estiver lá bate junto e "
                                                f"ganha pela participação.", now, ref=f"chamado:{slot}")
    return told


def _summoner(con: sqlite3.Connection, user_id: int, place: str, spec: dict, now: float) -> tuple[sqlite3.Row, dict]:
    """Confere quem pode chamar o chefão no lugar."""
    found = pet._living(con, user_id, now)
    if found is None:
        raise LookupError("Choque um ovo antes.")
    row, state = found
    if state["place"] != place:
        raise pet.Limit(f"O covil {petdefense.boss_the(spec, before='de')} fica {petdefense.IN[place]}: vá até lá.")
    if pet.asleep(state, now) or state.get("trip"):
        raise pet.Limit(f"{row['name']} precisa estar acordado e no lugar.")
    return row, state


def summon(con: sqlite3.Connection, user: auth.User, place: str, tier: int, now: float, use_cake: bool = False) -> dict:
    """Chama o chefão com a comida do grau. O bolo só é gasto se a pessoa marcou e a comida rara faltar."""
    spec = bosses().get(place)
    if spec is None:
        raise ValueError("Esse lugar não tem chefão.")
    _summoner(con, user.id, place, spec, now)
    petdefense.settle(con, (place,), now)  # o que caiu agora já libera o lugar (a rodada ao vivo fecha na queda)
    with con:
        if not con.in_transaction:
            con.execute("BEGIN IMMEDIATE")  # confere a vaga e a bolsa juntas, inclusive entre dois chamados concorrentes
        row, state = _summoner(con, user.id, place, spec, now)
        return _summon(con, user, row, state, spec, place, tier, now, use_cake)


def _summon(con: sqlite3.Connection, user: auth.User, row: sqlite3.Row, state: dict, spec: dict,
            place: str, tier: int, now: float, use_cake: bool) -> dict:
    from . import petrupture
    if petrupture.reserved(con, now, now + STAY, place):
        raise pet.Limit("A Grande Ruptura reserva este lugar. Chame o Covil depois que a frente fechar.")
    wk, day = week(now), datetime.fromtimestamp(now).date().isoformat()
    r = _row(con, user.id, spec["key"])
    if r["day"] != day:
        r.update(day=day, tries=0)
    if r["week"] != wk:
        r.update(week=wk, won=[])
    best = _best_defeated(con, user.id, place, r["best"], now)
    if tier > best + JUMP:  # o salto vai até `JUMP` graus acima do melhor
        raise pet.Limit(f"O salto vai até {JUMP} graus acima do seu melhor: até o grau {roman(best + JUMP)}.")
    if tier < 1:
        raise pet.Limit(f"Vença o grau {roman(max(1, best))} antes.")
    up = petdefense.called_at(con, place, now)
    # Outro chamado pode ter gravado primeiro usando um horário posterior ao desta requisição.
    overlapping = con.execute("SELECT 1 FROM pet_bosses WHERE place = ? AND owner IS NOT NULL AND tier > 0"
                              " AND t0 > ? AND t0 < ? AND done IS NULL LIMIT 1", (place, now, now + STAY)).fetchone()
    if overlapping or (up is not None and petdefense.boss_life(con, up)["done"] is None):
        raise pet.Limit(f"{petdefense.boss_the(spec, cap=True)} já está no campo: ajude a derrubar antes de chamar de novo.")
    if petreunion.holds(con, place, now, now + STAY):  # a Rainha da Reunião (a fase 2) vem ou está aqui
        raise pet.Limit(f"A Rainha das Doze da Reunião desce {petdefense.IN[place]} nesta hora: chame depois que ela acabar.")
    for at in (now, now + STAY):  # o de evento e a Reunião dos Filhos têm a vez deles: não se chama em cima (o que já caiu, sim)
        if (rv := petreunion.at(at)) is not None and rv["place"] == place and not petreunion.over(con, rv):
            raise pet.Limit(f"A Reunião dos Filhos vem {petdefense.IN[place]} nesta hora: chame depois que ela acabar.")
        ev = petdefense.boss_here(at, place)
        if ev is not None and not petdefense.fallen(con, ev):
            raise pet.Limit(f"{petdefense.boss_the(spec, cap=True)} de evento vem {petdefense.IN[place]} nesta hora: chame depois que ele for embora.")
    c = path_cost(place, best, tier)  # o grau novo come a parte dele; o salto, a de cada grau do caminho
    spent = _pay(state, c, use_cake)
    if spent is None:
        rare = pet.ITEMS[c["rare"]]["label"].lower() if c["rare"] else "comida rara (qualquer uma)"
        hint = (f"Para completar com Bolo de festa são {CAKE_PER_RARE} bolos por rara que falta."
                if use_cake else "A comum cai na defesa e se compra na quitanda. A rara cai nos chefões da defesa.")
        raise pet.Limit(f"{petdefense.boss_the(spec, cap=True)} pede {c['n']} de {pet.ITEMS[c['common']]['label'].lower()} e {c['rare_n']} de "
                        f"{rare} no grau {roman(tier)}. {hint}")
    hp = tier_hp(place, tier)
    slot = min(-1, (con.execute("SELECT MIN(slot) FROM pet_bosses").fetchone()[0] or 0) - 1)
    if not fresh(con, user.id, place, tier, now):
        r["tries"] += 1  # os chamados do dia num grau já vencido: os primeiros dão fragmentos (`carries_frags`)
    jump = f", um salto de {c['grades']} graus (se cair, paga o prêmio de cada um)" if c["grades"] > 1 else ""
    text = (f"{row['name']} chamou {petdefense.boss_the(spec)} no grau {roman(tier)}{jump}! {'Ela' if spec.get('art') == 'a' else 'Ele'} fica uma hora "
            f"no campo: quem estiver {petdefense.IN[place]} bate junto.")
    con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, owner, tier, t0, t1) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (slot, place, hp, hp, petdefense._iso(now), petdefense._iso(now + STAY), user.id, tier, now, now + STAY))
    con.execute("INSERT INTO pet_boss_hits(slot, user_id, pet_id, dmg, combos) VALUES (?, ?, ?, 0, 0)", (slot, user.id, row["id"]))  # quem chamou recebe, mesmo sem bater
    _save(con, user.id, spec["key"], r)
    pet._event(con, row, "boss", text, now)
    tell_here(con, user, place, slot, f"{petdefense.boss_the(spec)} no grau {roman(tier)}", now + STAY, now)
    pet._save(con, row, state, now)
    return {"text": text, "tier": tier, "roman": roman(tier), "boss": spec["label"], "key": spec["key"], "hp": hp,
            "ends_at": petdefense._iso(now + STAY), "calls": r["tries"], "spent": spent, "grades": c["grades"],
            "fight": f"chefao:{slot}"}  # a luta dele: a página pede a reprise por ela (`petdefense.view`), se ele cair antes de ela ver


def egg_odds(tier: int) -> dict[str, float]:
    """A raridade do ovo do covil: a tabela do gacha, com o grau de antes no mesmo nível no lugar das cartas de fora."""
    return pet.odds(round(worth(tier)))


def _egg(con: sqlite3.Connection, user_id: int, spec: dict, tier: int, rng: random.Random, now: float) -> tuple[str, int]:
    """O ovo do elemento do chefão (a Gosmatriz, sem elemento, dá um neutro): fica guardado para abrir na chocadeira do rancho,
    com a raridade do grau sorteada na abertura (03/12/2026, o dono: o ovo precisa ser aberto)."""
    rng.random()  # a sorte que a raridade gastava aqui: os sorteios de depois continuam os mesmos
    seed = zlib.crc32(f"covil-ovo:{user_id}:{spec['key']}:{tier}:{now}".encode())
    egg_id = pet.lay_egg(con, user_id, now, seed, "covil", f"d{'a' if spec.get('art') == 'a' else 'o'} {spec['label']}", odds_=egg_odds(tier),
                         element=spec["element"])
    return "um ovo para abrir na chocadeira do rancho", egg_id


def jump_from(con: sqlite3.Connection, slot: int | None, paid: int) -> int | None:
    """O primeiro grau de um chamado com salto (`JUMP`): o grau depois do melhor que a conta tinha derrubado antes do chamado
    (o pago, `paid`, ou o que caiu e ainda espera o prêmio). None se o chamado foi num grau só."""
    if slot is None:
        return None
    b = con.execute("SELECT owner, place, tier, t0 FROM pet_bosses WHERE slot = ?", (slot,)).fetchone()
    if b is None or b["t0"] is None or not b["tier"]:
        return None
    fallen = con.execute("SELECT MAX(tier) FROM pet_bosses WHERE owner = ? AND place = ? AND tier > 0 AND done IS NOT NULL AND done < ?",
                         (b["owner"], b["place"], b["t0"])).fetchone()[0]
    start = max(paid, fallen or 0) + 1
    return start if b["tier"] > start else None


def settle(con: sqlite3.Connection, row: sqlite3.Row, state: dict, place: str, tier: int, share: float, now: float,
           story: dict | None = None, slot: int | None = None) -> None:
    """O chefão chamado caiu: o prêmio do grau para quem chamou (dentro da transação de quem paga, `collect_boss`). O
    `slot` diz se o chamado ainda dá fragmentos (`carries_frags`) e se foi um salto (`jump_from`): o salto paga o prêmio de
    cada grau do caminho, como se tivessem sido vencidos um a um, numa arca só."""
    spec = bosses()[place]
    user_id = row["user_id"]
    wk = week(now)
    r = _row(con, user_id, spec["key"])
    if r["week"] != wk:
        r.update(week=wk, won=[])
    got: list[str] = []
    chest: dict = {"boss": spec["key"], "label": spec["label"], "grade": tier, "share": round(share, 3), **(story or {}),
                   "gear": [], "mats": {}, "relics": []}  # a arca do chamado (petchest)
    rng = random.Random(zlib.crc32(f"covil:{user_id}:{spec['key']}:{tier}:{now}".encode()))
    before = r["best"]
    k = cut(share)  # metade do prêmio garantida, a outra metade pela parte do dano
    if k < 1:
        chest["cut"] = round(k, 3)
    start = jump_from(con, slot, r["best"]) or tier
    if start < tier:
        chest["from"] = start
    for g in range(start, tier + 1):
        _grade(con, row, state, spec, place, g, r, rng, chest, got, slot, now, k)
    if "coins" in chest:
        got.append(f"{chest['coins']} moedas")
    petchest.boss(con, user_id, place, "covil", now, chest)
    _save(con, user_id, spec["key"], r)
    where = f"no grau {roman(tier)}" if start == tier else f"no grau {roman(tier)} (um salto do {roman(start)}: {tier - start + 1} graus de uma vez)"
    pet._event(con, row, "boss", f"{petdefense.boss_the(spec, cap=True)} caiu {where}, {petdefense.IN[place]}! {row['name']} "
               f"teve {round(share * 100)}% da participação e ganhou {pet._names(got)}"
               + (f" ({round(k * 100)}% do prêmio: metade garantida e a outra metade pela parte da participação)." if k < 1 else "."), now)
    from . import petmoments  # o chefão maior (a ficha v2): o primeiro grau novo vencido de cada chefão abre um Momento
    pet._moment_opened(con, row, petmoments.after_boss(state, spec["key"], petdefense.boss_the(spec), roman(tier), tier > before, now),
                       state, now)


def _grade(con: sqlite3.Connection, row: sqlite3.Row, state: dict, spec: dict, place: str, tier: int, r: dict, rng: random.Random,
           chest: dict, got: list[str], slot: int | None, now: float, k: float = 1.0) -> None:
    """O prêmio de um grau vencido (`settle`): a arca (`chest`), o que ganhou (`got`) e o covil da conta (`r`), somados. `k`
    é a parte de quem chamou pelo dano (`cut`): as quantidades e as chances vezes ela."""
    user_id = row["user_id"]
    frag = f"frag:{spec['key']}"
    mats = chest["mats"]
    best = r["best"]
    new = tier > best  # o grau vencido pela primeira vez paga `NEW_PART` do prêmio grande; o já vencido, `REPEAT_PART`
    from . import petrupture
    pz = prize(tier, part(tier, best), new, cut=k)
    if new:
        chest["part"] = NEW_PART
    first = tier not in r["won"]  # a primeira vitória da semana neste grau
    big = first and tier >= best - WINDOW  # o prêmio grande só na beira: abaixo dela, os graus fáceis não enchem a conta
    top = tier == best and not first  # repetir o melhor grau paga o item e o pó de novo (24/11/2026, o dono): não fica sem saque no muro
    frags = big or slot is None or carries_frags(con, slot)  # o grau novo sempre; o já vencido, só nos primeiros chamados do dia
    r["best"] = max(best, tier)
    if first:
        r["won"].append(tier)
        if big:  # o objetivo conta só o prêmio grande
            petgoals.tick(con, row, state, "covil", now)  # os objetivos (o grau da semana; o X conta na vida)
            if worth(tier) >= TIERS:
                petgoals.tick(con, row, state, "covil_x", now)
    if (big or top) and (pz["odds"] >= 1 or rng.random() < pz["odds"]):  # o item do grau, na chance da parte dele e do dano
        item_level = level(tier) * GEAR_PERCENT // 100
        item = petgear.make(rng, item_level, 1, pet.PLACES[place].get("element") if rng.random() < .5 else None,
                            petgear.cap(pet.level_of(state["xp"]), now), petgear.favored(pet.PLACES[place].get("element")))
        lost: list = []  # o baú cheio: o que virou pó, o novo ou o guardado que saiu para ele (a sugestão #49 da caixa)
        if (item_id := petgear.add(con, user_id, item, f"covil:{spec['key']}:{tier}", now, state, lost=lost)):
            got.append(f"{petgear.name(item)} ({petgear.RARITIES[item['rarity']]['label'].lower()})")
            chest["gear"].append(item_id)
        if lost:
            got.append(petgear.lost_text(lost).rstrip(".").replace("Com o baú cheio", "com o baú cheio"))
            chest.setdefault("dusted", []).extend(lost)
    if big or top:
        fell = con.execute("SELECT done FROM pet_bosses WHERE slot = ?", (slot,)).fetchone() if slot is not None else None
        at = fell["done"] if fell and fell["done"] is not None else now
        pz["po"] = petrupture.farm(con, user_id, place, at, pz["po"], "covil", "po")
        pz["coins"] = petrupture.farm(con, user_id, place, at, pz["coins"], "covil", "moedas")
        petgear.give(con, user_id, "po", pz["po"], "covil")
        got.append(f"{pz['po']} de pó de forja")
        mats["po"] = mats.get("po", 0) + pz["po"]
        if big:  # a pedra, a relíquia e o ovo: uma vez por semana em cada grau da beira
            if rng.random() < pz["stone"]:
                petgear.give(con, user_id, "pedra", 1)
                got.append("uma pedra de proteção")
                mats["pedra"] = mats.get("pedra", 0) + 1
            if rng.random() < relic_chance(tier) * pz["week"]:
                got.append(_relic(con, user_id, spec, tier, now))
                if " (id " in got[-1]:  # a relíquia nova entra no baú: na arca, ela aparece com o desenho dela
                    chest["gear"].append(int(got[-1].rsplit(" (id ", 1)[1].rstrip(")")))
                else:
                    chest["relics"].append(got[-1])
            if rng.random() < EGG_CHANCE * pz["week"]:
                said, egg_id = _egg(con, user_id, spec, tier, rng, now)
                got.append(said)
                chest["egg"] = said
                chest.setdefault("egg_ids", []).append(egg_id)  # o ovo de verdade, para o baú mostrar o que se sabe dele
        if frags:
            petgear.give(con, user_id, frag, pz["frags"])
            mats[frag] = mats.get(frag, 0) + pz["frags"]
            got.append(f"{pz['frags']} fragmentos")
        chest["coins"] = chest.get("coins", 0) + pz["coins"]
        chest["xp"] = chest.get("xp", 0) + pz["xp"]
        state["coins"] += pz["coins"]
        petgear.flow(con, user_id, "moedas", pz["coins"], "covil")
        state["xp"] += pz["xp"]
    else:
        chest["repeat"] = True
        if frags:
            petgear.give(con, user_id, frag, pz["repeat"])
            mats[frag] = mats.get(frag, 0) + pz["repeat"]
        why = "o prêmio grande deste grau já saiu nesta semana" if not first else "o prêmio grande fica nos graus perto do seu melhor"
        got.append(f"{pz['repeat']} fragmentos ({why})" if frags else
                   f"só a vitória: {why}, e os fragmentos de grau já vencido saem nos {FRAG_CALLS} primeiros chamados do dia")


# a Rainha das Doze (23/11/2026, ideia do dono): o chefão das doze relíquias, a mãe dos doze chefões, uma quimera com uma
# cabeça de cada filho (docs/bichinho-lore/chefoes/rainha-das-doze.md). As relíquias são os pedaços dela; devolvidas, ela
# acorda e vem até o lugar onde o bichinho está. É a luta do chefão chamado, por três horas, em três fases pela vida (de terço em terço): em cada uma ela veste a
# forma de um dos chefões (o ataque, o elemento e a fraqueza dele), é imune ao elemento dessa forma enquanto a cabeça está
# presa (até a resposta do time, no máximo 40 minutos da fase, 12 e 14/12/2026) e, sozinha, solta o poder do elemento da cabeça em quem provoca (`petdefense.queen_spec`). A vida: a de QUEEN_ROUNDS rodadas
# de um bichinho com o item no teto, lendário e o conjunto fechado (o #12 assim tem muro 3.273 e tira 5 × 10¹⁰⁴ por rodada,
# 23/11/2026). Medido nas fases, nas imunidades e no poder arcano dela, em três horas: dois desses de golpe tiram 27%; dois
# e um tanque treinado em vida e defesa, 116%; três de golpe, 86%; três e o tanque, 188%; o mais forte de hoje, nada
QUEEN_LEVEL, QUEEN_ROUNDS = 3270, 200
QUEEN_STAY = 3 * 3600.0
QUEEN_RELIC, QUEEN_HELP_RELIC = .10, .05  # a chance de uma das três relíquias lendárias: de quem chamou e de cada um que ajudou (a repetida vira fragmentos)
QUEEN_FRAGS = 750  # os fragmentos dela para quem chamou (a 5ª estrela pede 3.000: umas quatro vitórias)
QUEEN_HELP = 150  # os de quem ajudou, pela parte do dano
HELP_PO = (.1, .4)
QUEEN_CRYSTALS = 10
# o pó da Rainha e de quem ajuda (09/12/2026, o dono: "condizente com [...] os recursos totais"; a medida em
# docs/bichinho-premios-chefoes.md): o pó fixo de 200 era um terço de um chamado do covil no melhor grau. Quem chama leva o
# pó de `QUEEN_PO_CALLS` chamados no melhor grau dele (`po`), no mínimo `QUEEN_PO`; e a relíquia lendária, que saía em 10%
# (dez vitórias em média, dezenas de semanas de fragmentos), sai garantida na `QUEEN_PITY`ª vitória sem ela (a garantia do
# épico, `petgear.pity`, com o contador dela, `pity:rainha`), uma que a conta ainda não tem
QUEEN_PO, QUEEN_PO_CALLS, QUEEN_PITY = 200, 10, 3
# quem ajuda (no covil e na Rainha) ganhava só os fragmentos, e quem não tem a relíquia não os usa: o pó de um chamado do grau
# vezes `HELP_PO[0]` (estar lá, com as levas paradas) + `HELP_PO[1]` × a parte (bater), no mesmo portão dos fragmentos


# a Rainha na escala da Arena (08/12/2026, a opção A; o dono: "não gosto da ideia da rainha batendo com base em força de
# alguém, ela deve bater do jeito que ela é [...] precisa ser difícil a ponto dos times atuais precisarem batalhar até o fim
# pra ficar no limiar entre passar ou não, mas não posso ficar recalibrando ela toda hora"; e do golpe: "precisa doer até
# mesmo no tank lvl alto e quem não for tank ou não for lvl alto vai cair"). Os bichinhos lutam de verdade
# (`petreunion.brawler` sem nivelar), a vida cai pela conta côncava do evento (`QUEEN_REF`, a parte de cada conta somada,
# sem a regra da multidão) e o golpe dela tem um tamanho só (`QUEEN_MID`, a vida que o golpe dela mede): cinco vezes a vida do
# meio das três contas mais fortes de 08/12/2026, e o tanque nível alto perde 1,3 vida por rodada. A vida (`QUEEN_POINTS`)
# deixa essas três contas juntas no limiar das três horas (scripts/bichinho_chefoes_arena.py --so rainha). Um item a mais
# (10% de dano) é 3% de pontos: a régua não anda com cada item, só com o treino e os talentos de todos.
# 11/12/2026: × 1,09 (era 1.070). A garra no ritmo do centro (`petpower.GARRA_CENTRO`) solta mais poderes de quem treinou pouca
# velocidade, e na luta solta o poder soma ao golpe: as três contas mais fortes de hoje a derrubavam em 3,33 h, e não em 3,63 h
# (16 sementes; a mais forte, de 9,3 h para 9,0 h; todas, de 2,64 h para 2,46 h). Com esta vida, as três voltam às 3,63 h (o
# dono: "ok na subida da vida se for pra compensar a dificuldade e manter como tava, o mesmo vale pra todo lugar")
QUEEN_REF = 80_000.0
QUEEN_MID = 2_800_000.0
QUEEN_POINTS = 1_166.0


# a vida da Rainha da Reunião pelas três cabeças da noite (14/12/2026, o dono: "a ideia não é ser vitória garantida"; um
# inicial e um final não podem ter a mesma relevância). Os minutos de um terço da vida de antes (`QUEEN_POINTS` ÷ 3) com cada
# cabeça na frente, a sala de 08/12 dando a resposta (scripts/bichinho_rainha_cabecas.py --cabecas): a Gosmatriz, sem imunidade
# mas com a ninhada, leva quatro vezes o Grifo. A vida iguala as noites entre si, nunca a sala: a mesma sala de 08/12 leva
# `QUEEN_TARGET` em qualquer terça; uma sala mais fraca não a derruba nas três horas, e uma mais forte derruba antes.
# 15/12/2026: o pacote 1 do motor único (a regra da arena contra o chefão) muda cada cabeça de 0,968 (a Gosmatriz) a 1,037 vez (o
# Grifo; 24 sementes, a mesma sala de 08/12): os minutos de antes vezes o que ele muda. A sala de 08/12 segue levando `QUEEN_TARGET`
# com qualquer trio, e a Rainha do painel (sem cabeças, `QUEEN_POINTS`) mudou 0,4%: fica
QUEEN_HEAD_MIN = {"cidadela": 33.2, "vulcao": 35.5, "pico": 35.5, "abismo": 39.1, "pedreira": 37.8, "bosque": 41.8, "dunas": 41.5,
                  "gruta": 46.2, "geleira": 46.5, "pantano": 52.4, "praia": 59.5, "praca": 127.8}
QUEEN_TARGET = 150.0  # minutos: a sala de 08/12, com a resposta de cada cabeça, derruba em 2h30 das três horas


def queen_hp(heads: list[str] | tuple[str, ...] | None = None) -> float:
    """A vida da Rainha, em pontos da conta côncava dela. Com as três cabeças da Reunião, a vida que a sala de referência
    derruba em `QUEEN_TARGET` minutos com aquelas cabeças; sem cabeças (a sessão do painel), `QUEEN_POINTS`. O `QUEEN_LEVEL` e o
    `QUEEN_ROUNDS` ficam só para o poder arcano do cerco e as réguas antigas."""
    if not heads:
        return QUEEN_POINTS
    return float(round(QUEEN_POINTS * QUEEN_TARGET / sum(QUEEN_HEAD_MIN[p] for p in heads)))


def queen_relics(con: sqlite3.Connection, user_id: int) -> list[sqlite3.Row]:
    """As relíquias de chefão da conta com todas as estrelas (uma de cada chefão): o preço da Rainha das Doze."""
    rows = con.execute("SELECT * FROM pet_gear WHERE user_id = ? AND kind = ? ORDER BY refine DESC, id", (user_id, petgear.RELIC)).fetchall()
    out: dict[str, sqlite3.Row] = {}
    for r in rows:
        if r["effect"] in petgear.SET_BOSS and petgear.refine_of(r) >= petgear.STARS_MAX:
            out.setdefault(r["effect"], r)
    return list(out.values())


def queen_view(con: sqlite3.Connection, user_id: int, here: str, now: float) -> dict:
    """A Rainha das Doze para a página: quantas relíquias já estão prontas, se ela está no campo e o que ela dá."""
    up = petdefense.called_at(con, here, now) if here else None
    return {"ready": len(queen_relics(con, user_id)), "need": len(petgear.SET_BOSS), "stay": QUEEN_STAY, "immune": petdefense.QUEEN_IMMUNE, "down": petdefense.QUEEN_DOWN,
            "relic": QUEEN_RELIC, "frags": QUEEN_FRAGS, "crystals": QUEEN_CRYSTALS, "po": queen_po(con, user_id), "pity": QUEEN_PITY,
            "pity_left": max(1, QUEEN_PITY - petgear.mats(con, user_id).get("pity:rainha", 0)), "have_frags": petgear.mats(con, user_id).get("frag:rainha", 0),
            "legend": [{"key": k, "label": petgear.RELICS[k]["label"], "build": petgear.RELICS[k]["build"], "text": petgear.RELICS[k]["text"]}
                       for k in petgear.LEGEND_RELICS],
            "up": up is not None and up["tier"] == 0}


def help_po(tier: int, share: float) -> int:
    """O pó de quem ajudou num chamado do grau `tier` (ou na Rainha, no grau do nível dela), pela parte do dano."""
    return round(po(tier) * (HELP_PO[0] + HELP_PO[1] * share))


def queen_po(con: sqlite3.Connection, user_id: int) -> int:
    """O pó de quem derrubou a Rainha: `QUEEN_PO_CALLS` chamados do covil no melhor grau da conta, no mínimo `QUEEN_PO`."""
    best = con.execute("SELECT MAX(best) FROM pet_lairs WHERE user_id = ?", (user_id,)).fetchone()[0] or 1
    return max(QUEEN_PO, QUEEN_PO_CALLS * po(best))


def queen_relic(con: sqlite3.Connection, user_id: int, rng: random.Random, now: float, fresh: bool = False) -> str:
    """Uma das três relíquias lendárias, sorteada; a que a conta já tem vira fragmentos dela. Com `fresh` (a garantia), só
    entre as que ela ainda não tem, se houver."""
    pool = list(petgear.LEGEND_RELICS)
    if fresh:
        have = {r[0] for r in con.execute("SELECT effect FROM pet_gear WHERE user_id = ? AND kind = ?", (user_id, petgear.RELIC))}
        pool = [k for k in pool if k not in have] or pool
    key = rng.choice(pool)
    if con.execute("SELECT 1 FROM pet_gear WHERE user_id = ? AND kind = ? AND effect = ?", (user_id, petgear.RELIC, key)).fetchone():
        petgear.give(con, user_id, "frag:rainha", QUEEN_FRAGS)
        return f"a {petgear.RELICS[key]['label']} de novo (virou {QUEEN_FRAGS} fragmentos)"
    con.execute("INSERT INTO pet_gear(user_id, kind, shape, rarity, level, element, seed, found_at, source, effect, refine)"
                " VALUES (?, ?, 0, 'lendario', ?, NULL, ?, ?, 'rainha', ?, 1)",
                (user_id, petgear.RELIC, QUEEN_LEVEL, zlib.crc32(key.encode()), petgear._iso(now), key))
    return f"a relíquia lendária {petgear.RELICS[key]['label']}"


def settle_queen(con: sqlite3.Connection, row: sqlite3.Row, state: dict, place: str, share: float, now: float,
                 story: dict | None = None) -> None:
    """A Rainha das Doze caiu: o prêmio de quem a chamou (dentro da transação de quem paga, `collect_boss`)."""
    user_id = row["user_id"]
    rng = random.Random(zlib.crc32(f"rainha:{user_id}:{now}".encode()))
    got: list[str] = []
    item = petgear.make(rng, petgear.cap(pet.level_of(state["xp"]), now) or 1, 1, None, None, None)
    item.pop("effect", None)
    item["rarity"] = "lendario"
    item = petgear.uniquify(item)
    dust = queen_po(con, user_id)
    chest: dict = {"boss": "rainha", "label": "Rainha das Doze", "queen": True, "share": round(share, 3), **(story or {}), "gear": [], "relics": [],
                   "mats": {"frag:rainha": QUEEN_FRAGS, "cristal": QUEEN_CRYSTALS, "po": dust, "pedra": 1}}  # a arca dela (petchest)
    lost: list = []  # o lendário da Rainha é garantido: entra mesmo com o baú cheio (`force`), como o da Reunião
    item_id = petgear.add(con, user_id, item, "rainha", now, state, force=True, lost=lost)
    got.append(f"{petgear.name(item)} (lendário)")
    chest["gear"].append(item_id)
    if lost:
        got.append(petgear.lost_text(lost).rstrip(".").replace("Com o baú cheio", "com o baú cheio"))
        chest["dusted"] = lost
    lucky = rng.random() < QUEEN_RELIC
    owed = petgear.mats(con, user_id).get("pity:rainha", 0) + 1 >= QUEEN_PITY  # a garantia: a vitória `QUEEN_PITY` sem ela
    if lucky or owed:
        got.append(queen_relic(con, user_id, rng, now, fresh=owed and not lucky))
        chest["relics"].append(got[-1])
        con.execute("DELETE FROM pet_mats WHERE user_id = ? AND key = 'pity:rainha'", (user_id,))
    else:
        petgear.give(con, user_id, "pity:rainha", 1)
    petgear.give(con, user_id, "frag:rainha", QUEEN_FRAGS)
    got.append(f"{QUEEN_FRAGS} fragmentos da Rainha das Doze")
    petgear.give(con, user_id, "cristal", QUEEN_CRYSTALS, "rainha")
    got.append(f"{QUEEN_CRYSTALS} cristais de memória")
    petgear.give(con, user_id, "po", dust, "rainha")
    petgear.give(con, user_id, "pedra", 1)
    got += [f"{dust:,} de pó de forja".replace(",", "."), "uma pedra de proteção"]
    seed = zlib.crc32(f"ovo-rainha:{user_id}:{now}".encode())
    chest.setdefault("egg_ids", []).append(pet.lay_egg(con, user_id, now, seed, "rainha", "da Rainha das Doze", rarity="lendario"))  # sempre lendário: abre na chocadeira
    got.append("um ovo lendário, para abrir na chocadeira do rancho")
    chest["egg"] = "Um ovo lendário, para abrir na chocadeira do rancho"
    petchest.boss(con, user_id, place, "covil", now, chest)
    pet._event(con, row, "boss", f"A Rainha das Doze caiu {petdefense.IN[place]}! {row['name']} teve {round(share * 100)}% da participação e ganhou "
               f"{pet._names(got)}.", now)


def _relic(con: sqlite3.Connection, user_id: int, spec: dict, tier: int, now: float) -> str:
    """A relíquia do chefão: a primeira entra no baú (do grau VIII em diante, com três estrelas); a repetida vira fragmentos."""
    if con.execute("SELECT 1 FROM pet_gear WHERE user_id = ? AND kind = ? AND effect = ?", (user_id, petgear.RELIC, spec["key"])).fetchone():
        n = round(10 * min(worth(tier), TIERS))  # como os outros fragmentos, param no X de antes (antes, 500 no L: os fragmentos pagam a fusão)
        petgear.give(con, user_id, f"frag:{spec['key']}", n)
        return f"a relíquia de novo (virou {n} fragmentos)"
    stars = 3 if worth(tier) >= ANCESTRAL else 1
    cur = con.execute("INSERT INTO pet_gear(user_id, kind, shape, rarity, level, element, seed, found_at, source, effect, refine)"
                      " VALUES (?, ?, 0, 'lendario', ?, NULL, ?, ?, ?, ?, ?)",
                      (user_id, petgear.RELIC, level(tier), zlib.crc32(spec["key"].encode()), petgear._iso(now), f"covil:{spec['key']}:{tier}",
                       spec["key"], stars))
    return f"a relíquia {petgear.RELICS[spec['key']]['label']}{' ancestral' if stars > 1 else ''} (id {cur.lastrowid})"


def star(con: sqlite3.Connection, user_id: int, item_id: int) -> str:
    """Sobe a relíquia de estrela com os fragmentos do chefão dela (`petgear.STAR_FRAG` por estrela que ela já tem)."""
    item = petgear.own(con, user_id, item_id)
    if item["kind"] != petgear.RELIC:
        raise ValueError("Só a relíquia sobe de estrela.")
    stars = max(1, petgear.refine_of(item))
    if stars >= petgear.STARS_MAX:
        raise ValueError("Essa relíquia já tem todas as estrelas.")
    cost = star_cost(stars)
    if not petgear.take(con, user_id, petgear.relic_frag(item["effect"]), cost):
        raise ValueError(f"Faltam fragmentos: a próxima estrela pede {cost} {'da Rainha das Doze' if petgear.RELICS[item['effect']].get('legend') else 'do chefão dela'}.")
    con.execute("UPDATE pet_gear SET refine = ? WHERE id = ?", (stars + 1, item_id))
    return f"{petgear.RELICS[item['effect']]['label']} subiu para {stars + 1} estrelas."


def forget(con: sqlite3.Connection, user_id: int) -> None:
    con.execute("DELETE FROM pet_lairs WHERE user_id = ?", (user_id,))
