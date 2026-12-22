"""Os itens do rancho: o que a máquina de cápsulas dá (o gacha das moedas) e o dono põe no rancho. Cada item faz alguma
coisa enquanto o bichinho está em casa, além de enfeitar: o descanso, a fome, a alegria, a saúde, o elemento, o que se
colhe, a prática, a experiência ou o envelhecer. Muitos mexem também na cabeça dele: o costume de viver perto do item
molda, aos poucos, uma ligação da rede (`petbrain.mold`), e isso aparece no que ele faz.

- **A máquina:** uma cápsula custa `PRICE` moedas, ou vem de graça (o chefão de evento, os chefões da defesa, as
  expedições de longe, e a primeira de presente). A raridade é sorteio de verdade (`ODDS`); dentro dela, o item que a
  conta ainda não tem vale o dobro. O repetido sobe o item de nível (★★ com duas cópias, ★★★ com quatro); depois do
  máximo, vira moedas.
- **Os lugares:** o rancho tem `SLOTS` lugares; abre mais um com 6 itens diferentes e outro com 12. Só o que está posto
  funciona, então escolher o que pôr é a estratégia (descansar mais para treinar mais, cuidar menos, puxar um elemento,
  colher comida).
- **O efeito** (`effects`): junta os itens postos, cada um no nível dele. Os multiplicadores se multiplicam (dois itens de
  alegria não zeram a queda), e o que acontece de tempos em tempos (colher, a afinidade, a prática, a experiência, o
  costume) conta o tempo que ele passa em casa (`pet.advance`).

O que a conta ganhou fica com ela (`pet_decor`), como o baú: os itens ficam quando o bichinho se vai. O que está posto
fica também no estado do bichinho ativo (`state.home`), para a conta do tempo não precisar do banco.
"""

from __future__ import annotations

import json
import time
import random
import secrets
import sqlite3
from datetime import datetime

from . import petbrain, petgear, petgoals

RARITIES = {"comum": "Comum", "incomum": "Incomum", "raro": "Raro", "epico": "Épico", "lendario": "Lendário"}
ODDS = {"comum": .5, "incomum": .3, "raro": .14, "epico": .05, "lendario": .01}  # a chance de cada raridade na cápsula
PRICE = 2_000  # as moedas de uma cápsula (eram 80 até 19/11/2026: as contas compravam a coleção inteira com o que sobrava)
SLOTS, SLOTS_MORE = 4, (6, 12)  # os lugares do rancho, e com quantos itens diferentes abre cada um a mais
LEVELS = (1, 2, 4)  # as cópias que levam a cada nível (★, ★★, ★★★)
REFUND = {"comum": 250, "incomum": 500, "raro": 1_000, "epico": 2_000, "lendario": 4_000}  # o repetido depois do máximo vira moedas
MOLD_EVERY = 6 * 3600.0  # o costume: a cada tanto em casa, a ligação que o item molda muda um pouco
MAKE_CAP = 6  # o que se colhe de uma vez, no máximo (quem volta depois de muito tempo não acha o rancho entupido)
EL = {"brasa": "Brasa", "mare": "Maré", "folha": "Folha", "raio": "Raio", "sombra": "Sombra", "rocha": "Rocha"}

# o catálogo: o nome, a raridade, o tipo (o que ele faz) e os números de cada nível (★, ★★, ★★★). `rest`, `food`, `joy`,
# `heal`, `age` e `fresh` são frações (o descanso e a saúde sobem; a fome, a alegria, o envelhecer e o enjoo da
# brincadeira caem); `make` é o que se colhe e de quantas em quantas horas; `aff`, `skill` e `xp`, as horas entre um ponto e
# outro; `mold`, a ligação da rede que o costume muda (sentido>humor). `use` é o que ele faz com o item à toa (a página)
ITEMS = {
    "cama": {"label": "Cama de palha", "rarity": "comum", "kind": "descanso", "rest": (.12, .18, .24), "use": "cochilar",
             "res": ("work", (0.1, 0.15, 0.2), "Os moradores trabalham {v} mais depressa."), "text": "A energia volta {rest} mais depressa quando ele dorme no rancho."},
    "comedouro": {"label": "Comedouro", "rarity": "comum", "kind": "comida", "food": (.1, .15, .2), "use": "forragear",
                  "res": ("meal", (0.25, 0.4, 0.5), "Os moradores comem {v} menos."), "text": "A fome cai {food} mais devagar no rancho."},
    "bola": {"label": "Bola de pano", "rarity": "comum", "kind": "alegria", "joy": (.1, .15, .2), "use": "brincar",
             "mold": {"tedio>brincalhao": .01}, "res": ("xp", (0.15, 0.2, 0.25), "Os moradores ganham {v} mais experiência."), "text": "A alegria cai {joy} mais devagar no rancho. Entediado, ele fica mais brincalhão."},
    "forno": {"label": "Forninho", "rarity": "comum", "kind": "colheita", "make": ("biscoito", (12, 9, 6)), "use": "cheirar",
              "res": ("meal", (0.1, 0.15, 0.2), "Com o cheiro de biscoito, os moradores comem {v} menos."), "text": "Assa um biscoito a cada {make} horas, com ele em casa."},
    "rede": {"label": "Rede", "rarity": "incomum", "kind": "descanso", "rest": (.2, .28, .36), "use": "cochilar",
             "mold": {"vinculo>calmo": .01}, "res": ("work", (0.12, 0.18, 0.24), "Os moradores trabalham {v} mais depressa."), "text": "A energia volta {rest} mais depressa no rancho. Balançando, ele fica mais calmo com você."},
    "brinquedos": {"label": "Caixa de brinquedos", "rarity": "incomum", "kind": "alegria", "joy": (.15, .22, .3), "fresh": (.3, .4, .5),
                   "use": "brincar", "res": ("xp", (0.2, 0.28, 0.36), "Os moradores ganham {v} mais experiência."), "text": "A alegria cai {joy} mais devagar no rancho, e o carinho e a brincadeira enjoam {fresh} menos."},
    "ervas": {"label": "Canteiro de ervas", "rarity": "incomum", "kind": "colheita", "make": ("remedio", (48, 36, 24)), "use": "cheirar",
              "res": ("work", (0.05, 0.08, 0.1), "Os moradores trabalham {v} mais depressa."), "text": "Dá um remédio a cada {make} horas, com ele em casa."},
    "braseiro": {"label": "Braseiro", "rarity": "incomum", "kind": "elemento", "element": "brasa", "aff": (4, 3, 2), "use": "aquecer",
                 "res": ("el", (0.5, 0.75, 1.0), "Os moradores da Brasa rendem {v} mais."), "text": "Um ponto de afinidade com a Brasa a cada {aff} horas no rancho; o da Brasa fica mais alegre perto dele."},
    "aquario": {"label": "Aquário", "rarity": "incomum", "kind": "elemento", "element": "mare", "aff": (4, 3, 2), "use": "agua",
                "res": ("el", (0.5, 0.75, 1.0), "Os moradores da Maré rendem {v} mais."), "text": "Um ponto de afinidade com a Maré a cada {aff} horas no rancho; o da Maré fica mais alegre perto dele."},
    "bonsai": {"label": "Bonsai", "rarity": "incomum", "kind": "elemento", "element": "folha", "aff": (4, 3, 2), "use": "cheirar",
               "res": ("el", (0.5, 0.75, 1.0), "Os moradores da Folha rendem {v} mais."), "text": "Um ponto de afinidade com a Folha a cada {aff} horas no rancho; o da Folha fica mais alegre perto dele."},
    "pararaios": {"label": "Para-raios", "rarity": "incomum", "kind": "elemento", "element": "raio", "aff": (4, 3, 2), "use": "explorar",
                  "res": ("el", (0.5, 0.75, 1.0), "Os moradores do Raio rendem {v} mais."), "text": "Um ponto de afinidade com o Raio a cada {aff} horas no rancho; o do Raio fica mais alegre perto dele."},
    "lanterna": {"label": "Lanterna roxa", "rarity": "incomum", "kind": "elemento", "element": "sombra", "aff": (4, 3, 2), "use": "explorar",
                 "res": ("el", (0.5, 0.75, 1.0), "Os moradores da Sombra rendem {v} mais."), "text": "Um ponto de afinidade com a Sombra a cada {aff} horas no rancho; o da Sombra fica mais alegre perto dela."},
    "pedras": {"label": "Jardim de pedras", "rarity": "incomum", "kind": "elemento", "element": "rocha", "aff": (4, 3, 2), "use": "sentar",
               "res": ("el", (0.5, 0.75, 1.0), "Os moradores da Rocha rendem {v} mais."), "text": "Um ponto de afinidade com a Rocha a cada {aff} horas no rancho; o da Rocha fica mais alegre perto dele."},
    "fonte": {"label": "Fonte", "rarity": "raro", "kind": "saude", "heal": (.3, .45, .6), "use": "agua",
              "res": ("xp", (0.2, 0.3, 0.4), "Os moradores ganham {v} mais experiência."), "text": "Ele sara {heal} mais depressa no rancho."},
    "horta": {"label": "Horta", "rarity": "raro", "kind": "colheita", "make": ("elemento", (8, 6, 4)), "use": "forragear",
              "res": ("work", (0.1, 0.15, 0.2), "Os moradores trabalham {v} mais depressa."), "text": "Dá a comida do elemento dele a cada {make} horas, com ele em casa."},
    "balanco": {"label": "Balanço", "rarity": "raro", "kind": "alegria", "joy": (.25, .32, .4), "use": "sentar",
                "mold": {"carinho>brincalhao": .01}, "res": ("xp", (0.25, 0.32, 0.4), "Os moradores ganham {v} mais experiência."), "text": "A alegria cai {joy} mais devagar no rancho. Com carinho, ele fica mais brincalhão."},
    "boneco": {"label": "Boneco de treino", "rarity": "raro", "kind": "treino", "skill": (6, 4.5, 3), "use": "treinar",
               "mold": {"tedio>foco": .01}, "res": ("xp", (0.4, 0.6, 0.8), "Os moradores treinam junto: {v} mais experiência."), "text": "Ele pratica sozinho a força que menos praticou, a cada {skill} horas no rancho. Entediado, fica mais focado."},
    "nuvem": {"label": "Cama de nuvem", "rarity": "epico", "kind": "descanso", "rest": (.35, .45, .55), "heal": (.2, .25, .3), "use": "cochilar",
              "res": ("work", (0.2, 0.26, 0.32), "Os moradores trabalham {v} mais depressa."), "text": "A energia volta {rest} mais depressa e ele sara {heal} mais depressa no rancho."},
    "musica": {"label": "Caixa de música", "rarity": "epico", "kind": "alegria", "joy": (.3, .38, .45), "use": "sentar",
               "mold": {"carinho>calmo": .015, "bronca>triste": -.01},
               "res": ("xp", (0.3, 0.38, 0.45), "Os moradores ganham {v} mais experiência."), "text": "A alegria cai {joy} mais devagar no rancho. A música o acalma com o carinho e amacia a bronca."},
    "pomar": {"label": "Árvore encantada", "rarity": "epico", "kind": "colheita", "make": ("rara", (48, 36, 24)), "use": "forragear",
              "res": ("work", (0.15, 0.2, 0.25), "Os moradores trabalham {v} mais depressa."), "text": "Dá a comida rara do elemento dele a cada {make} horas, com ele em casa."},
    "juventude": {"label": "Fonte da juventude", "rarity": "lendario", "kind": "vida", "age": (.25, .35, .45), "use": "agua",
                  "res": ("xp", (0.1, 0.15, 0.2), "Os moradores ganham {v} mais experiência."), "text": "No rancho, ele envelhece {age} mais devagar."},
    "observatorio": {"label": "Observatório", "rarity": "lendario", "kind": "experiencia", "xp": (3, 2, 1.5), "use": "explorar",
                     "mold": {"novidade>curioso": .01}, "res": ("xp", (0.3, 0.45, 0.6), "Os moradores também olham as estrelas: {v} mais experiência."), "text": "Olhando as estrelas, ele ganha 1 de experiência a cada {xp} horas no rancho e fica mais curioso."},
}
KINDS = {"descanso": "Descanso", "comida": "Comida", "alegria": "Alegria", "colheita": "Colheita", "elemento": "Elemento", "saude": "Saúde",
         "treino": "Treino", "vida": "Vida", "experiencia": "Experiência"}


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def level_of(copies: int) -> int:
    """O nível do item pelas cópias que saíram: 1 (★) a 3 (★★★)."""
    return sum(copies >= n for n in LEVELS)


def _pct(v: float) -> str:
    return f"{round(v * 100)}%"


def _hours(v: float) -> str:
    return f"{v:g}".replace(".", ",")


def describe(key: str, level: int) -> str:
    """O que o item faz neste nível, em palavras (os números do nível no texto), com o que ele faz pelos moradores."""
    spec, i = ITEMS[key], max(1, min(3, level)) - 1
    res = f" {spec['res'][2].format(v=_pct(spec['res'][1][i]))}" if spec.get("res") else ""
    return spec["text"].format(**{k: (_pct(spec[k][i]) if k in ("rest", "food", "joy", "heal", "age", "fresh") else
                                      _hours(spec[k][1][i]) if k == "make" else _hours(spec[k][i]))
                                  for k in ("rest", "food", "joy", "heal", "age", "fresh", "make", "aff", "skill", "xp") if k in spec}) + res


NONE = {"rest": 1.0, "food": 1.0, "joy": 1.0, "heal": 1.0, "age": 0.0, "fresh": 1.0, "timed": [], "mold": {},
        "res": {"work": 1.0, "xp": 1.0, "meal": 1.0, "el": {}}}
REST_MAX = 1.6  # o descanso do rancho, somando tudo, no máximo 60% mais depressa (a cama, a rede e a nuvem juntas passavam de 2,5×)


def effects(placed: list, element: str | None) -> dict:
    """O que os itens postos (`[[chave, nível], ...]`) fazem juntos com ele em casa. `timed` são os que acontecem de
    tempos em tempos: (a chave do item, o que faz, as horas entre um e outro, o argumento)."""
    out = dict(NONE, timed=[], mold={}, res={"work": 1.0, "xp": 1.0, "meal": 1.0, "el": {}})
    for key, level in placed or []:
        spec = ITEMS.get(key)
        if spec is None:
            continue
        i = max(1, min(3, int(level))) - 1
        out["rest"] = min(REST_MAX, out["rest"] * (1 + spec.get("rest", (0, 0, 0))[i]))
        out["heal"] *= 1 + spec.get("heal", (0, 0, 0))[i]
        out["food"] *= 1 - spec.get("food", (0, 0, 0))[i]
        out["joy"] *= 1 - spec.get("joy", (0, 0, 0))[i]
        out["fresh"] *= 1 - spec.get("fresh", (0, 0, 0))[i]
        out["age"] = 1 - (1 - out["age"]) * (1 - spec.get("age", (0, 0, 0))[i])
        if spec.get("element") and spec["element"] == element:  # o do mesmo elemento gosta do item: fica mais alegre em casa
            out["joy"] *= .9
        for what in ("aff", "skill", "xp"):
            if what in spec:
                out["timed"].append((key, what, spec[what][i], spec.get("element")))
        if "make" in spec:
            out["timed"].append((key, "make", spec["make"][1][i], spec["make"][0]))
        for link, d in spec.get("mold", {}).items():
            out["mold"][link] = out["mold"].get(link, 0.0) + d * (1 + .25 * i)
        if spec.get("res"):  # o que o item faz pelos moradores
            what, vals, _ = spec["res"]
            v = vals[i]
            if what == "el":
                out["res"]["el"][spec["element"]] = out["res"]["el"].get(spec["element"], 1.0) + v
            elif what == "meal":
                out["res"]["meal"] *= 1 - v
            else:
                out["res"][what] *= 1 + v
    return out


def summary(placed: list, element: str | None) -> list[str]:
    """O que o rancho faz por ele agora, em frases curtas (o total dos itens postos)."""
    fx, lines = effects(placed, element), []
    if fx["rest"] > 1.001:
        lines.append(f"A energia volta {_pct(fx['rest'] - 1)} mais depressa.")
    if fx["food"] < .999:
        lines.append(f"A fome cai {_pct(1 - fx['food'])} mais devagar.")
    if fx["joy"] < .999:
        lines.append(f"A alegria cai {_pct(1 - fx['joy'])} mais devagar.")
    if fx["heal"] > 1.001:
        lines.append(f"Ele sara {_pct(fx['heal'] - 1)} mais depressa.")
    if fx["age"] > .001:
        lines.append(f"Ele envelhece {_pct(fx['age'])} mais devagar.")
    for key, what, hours, arg in fx["timed"]:
        label = ITEMS[key]["label"]
        if what == "make":
            thing = {"biscoito": "um biscoito", "remedio": "um remédio", "elemento": "a comida do elemento dele",
                     "rara": "a comida rara do elemento dele"}[arg]
            lines.append(f"{label}: {thing} a cada {_hours(hours)} h.")
        elif what == "aff":
            lines.append(f"{label}: afinidade com {'o' if arg == 'raio' else 'a'} {EL[arg]} a cada {_hours(hours)} h.")
        elif what == "skill":
            lines.append(f"{label}: um pouco de prática a cada {_hours(hours)} h.")
        else:
            lines.append(f"{label}: 1 de experiência a cada {_hours(hours)} h.")
    res = fx["res"]  # o que os itens fazem pelos moradores, somado (24/11/2026, o dono: o texto não contava as melhorias)
    if res["work"] > 1.001:
        lines.append(f"Os moradores trabalham {_pct(res['work'] - 1)} mais depressa.")
    for el, k in sorted(res["el"].items()):
        job = JOBS[el][0]
        lines.append(f"{'O' if job in ('Garimpo', 'Faz-tudo') else 'A'} {job} (os moradores de {EL[el]}) rende {_pct(k - 1)} a mais.")
    if res["xp"] > 1.001:
        lines.append(f"Os moradores ganham {_pct(res['xp'] - 1)} mais experiência.")
    if res["meal"] < .999:
        lines.append(f"Os moradores comem {_pct(1 - res['meal'])} menos.")
    for link, d in sorted(fx["mold"].items(), key=lambda kv: -abs(kv[1])):  # o costume: o que muda na cabeça dele, aos poucos
        a, b = link.split(">")
        lines.append(f"Na cabeça, aos poucos: {petbrain.LABELS[a].lower()} → {petbrain.LABELS[b].lower()} {'mais forte' if d > 0 else 'mais fraco'}.")
    return lines


# --- a conta ----------------------------------------------------------------------------------------

def owned(con: sqlite3.Connection, user_id: int) -> dict[str, sqlite3.Row]:
    return {r["key"]: r for r in con.execute("SELECT * FROM pet_decor WHERE user_id = ? ORDER BY at, key", (user_id,))}


def slots(found: int, bonus: int = 0) -> int:
    """Quantos lugares o rancho tem com tantos itens diferentes (mais o `bonus`: o Monstrodex em 75% e o ferreiro no 10)."""
    return SLOTS + sum(found >= n for n in SLOTS_MORE) + bonus


def placed(con: sqlite3.Connection, user_id: int) -> list[list]:
    """Os itens postos no rancho, em ordem de lugar: `[[chave, nível], ...]` (o que vai para o estado do bichinho)."""
    return [[r["key"], level_of(r["copies"])] for r in con.execute(
        "SELECT key, copies FROM pet_decor WHERE user_id = ? AND slot IS NOT NULL ORDER BY slot", (user_id,)) if r["key"] in ITEMS]


def roll(rng, have: set[str]) -> str:
    """O item da cápsula: a raridade pelas chances de `ODDS` e, dentro dela, o que a conta ainda não tem vale o dobro."""
    r, rarity = rng.random(), "comum"
    for key, chance in ODDS.items():
        if r < chance:
            rarity = key
            break
        r -= chance
    pool = [k for k, v in ITEMS.items() if v["rarity"] == rarity]
    return rng.choices(pool, [1 if k in have else 2 for k in pool])[0]


def give(con: sqlite3.Connection, user_id: int, key: str, now: float) -> dict:
    """Põe na conta o item que saiu: novo, ele entra guardado; repetido, sobe de nível; no máximo, vira moedas (devolve
    quantas em `refund`, e quem chama dá ao bichinho)."""
    row = con.execute("SELECT copies FROM pet_decor WHERE user_id = ? AND key = ?", (user_id, key)).fetchone()
    spec = ITEMS[key]
    if row is None:
        con.execute("INSERT INTO pet_decor(user_id, key, copies, slot, at) VALUES (?, ?, 1, NULL, ?)", (user_id, key, _iso(now)))
        return {"key": key, "new": True, "level": 1, "refund": 0}
    if level_of(row["copies"]) >= len(LEVELS):
        return {"key": key, "new": False, "level": len(LEVELS), "refund": REFUND[spec["rarity"]], "max": True}
    con.execute("UPDATE pet_decor SET copies = copies + 1 WHERE user_id = ? AND key = ?", (user_id, key))
    before, after = level_of(row["copies"]), level_of(row["copies"] + 1)
    return {"key": key, "new": False, "level": after, "up": after > before, "refund": 0, "copies": row["copies"] + 1}


def spin(con: sqlite3.Connection, user_id: int, state: dict, free: bool, now: float) -> dict:
    """Uma volta na máquina: gasta a cápsula grátis ou as moedas, sorteia e dá o item. Devolve o que saiu."""
    if free:
        if state.get("capsules", 0) < 1:
            raise ValueError("Você não tem cápsula grátis agora. Elas vêm dos chefões e das expedições de longe.")
        state["capsules"] -= 1
    else:
        if state["coins"] < PRICE:
            raise ValueError(f"Faltam moedas: a cápsula custa {PRICE}.")
        state["coins"] -= PRICE
        petgear.flow(con, user_id, "moedas", -PRICE, "maquina")
    key = roll(secrets.SystemRandom(), set(owned(con, user_id)))
    got = give(con, user_id, key, now)
    state["coins"] += got["refund"]
    petgear.flow(con, user_id, "moedas", got["refund"], "maquina")
    return got | item(key, got["level"])


def item(key: str, level: int, row: sqlite3.Row | None = None) -> dict:
    """O item para a página: o nome, a raridade, o nível, o que faz agora e o que muda no próximo nível."""
    spec = ITEMS[key]
    out = {"key": key, "label": spec["label"], "rarity": spec["rarity"], "rarity_label": RARITIES[spec["rarity"]], "kind": spec["kind"],
           "kind_label": KINDS[spec["kind"]], "level": level, "text": describe(key, level), "use": spec.get("use"),
           "element": spec.get("element")}
    if row is not None:
        out.update(copies=row["copies"], slot=row["slot"], next=next((n for n in LEVELS if n > row["copies"]), None))
    return out


def arrange(con: sqlite3.Connection, user_id: int, arg: str) -> str:
    """Pôr um item num lugar do rancho (`por:lugar:chave`; o que estava lá volta a ser guardado) ou guardar o de um lugar
    (`guardar:lugar`). Devolve a frase."""
    verb, _, rest = (arg or "").partition(":")
    mine = owned(con, user_id)
    room = slots(len(mine), _slot_bonus(con, user_id))
    try:
        slot = int(rest.split(":")[0])
    except ValueError:
        raise ValueError("Escolha um lugar do rancho.") from None
    if not 1 <= slot <= room:
        raise ValueError(f"O rancho tem {room} lugares agora: mais um com {SLOTS_MORE[0]} e com {SLOTS_MORE[1]} itens diferentes.")
    there = next((k for k, r in mine.items() if r["slot"] == slot), None)
    if verb == "guardar":
        if there is None:
            raise ValueError("Esse lugar do rancho está vazio.")
        con.execute("UPDATE pet_decor SET slot = NULL WHERE user_id = ? AND key = ?", (user_id, there))
        return f"{ITEMS[there]['label']} voltou a ser guardado."
    if verb != "por":
        raise ValueError("Escolha pôr ou guardar.")
    key = rest.partition(":")[2]
    if key not in mine:
        raise ValueError("Esse item não é seu ainda: ele sai da máquina de cápsulas.")
    if there and there != key:
        con.execute("UPDATE pet_decor SET slot = NULL WHERE user_id = ? AND key = ?", (user_id, there))
    con.execute("UPDATE pet_decor SET slot = ? WHERE user_id = ? AND key = ?", (slot, user_id, key))
    return f"{ITEMS[key]['label']} está no rancho." + (f" {ITEMS[there]['label']} foi guardado." if there and there != key else "")


def view(con: sqlite3.Connection, user_id: int, state: dict, element: str | None) -> dict:
    """O rancho para a página: os lugares (com o item de cada um), os guardados, o que tudo junto faz por ele, a máquina e
    a coleção (quantos já saíram de quantos)."""
    mine = owned(con, user_id)
    bonus = _slot_bonus(con, user_id)
    room = slots(len(mine), bonus)
    by_slot = {r["slot"]: k for k, r in mine.items() if r["slot"]}
    now_placed = placed(con, user_id)
    more = next((n for n in SLOTS_MORE if len(mine) < n), None)
    return {"slots": [{"n": n, "item": item(by_slot[n], level_of(mine[by_slot[n]]["copies"]), mine[by_slot[n]]) if n in by_slot else None}
                      for n in range(1, room + 1)],
            "room": room, "room_max": SLOTS + len(SLOTS_MORE) + bonus, "more_at": more,
            "stored": [item(k, level_of(r["copies"]), r) for k, r in mine.items() if not r["slot"] and k in ITEMS],
            "effects": summary(now_placed, element), "price": PRICE, "capsules": state.get("capsules", 0), "coins": state["coins"],
            "found": len(mine), "total": len(ITEMS), "levels": list(LEVELS),
            "odds": [{"rarity": k, "label": RARITIES[k], "chance": v} for k, v in ODDS.items()]}


def forget(con: sqlite3.Connection, user_id: int) -> None:
    con.execute("DELETE FROM pet_decor WHERE user_id = ?", (user_id,))


def sample(seed: int, have: set[str]) -> str:
    """O item de uma cápsula com a sorte fixa (os testes)."""
    return roll(random.Random(seed), have)


# --- os moradores (17/11/2026) --------------------------------------------------------------------------
# O dono: "e se os monstrinhos da reserva ficassem no rancho? Lá os dias não contam, e ao menos eles iam ganhando algo
# enquanto o jogador joga com o principal". Como os Pals que trabalham na base do Palworld: até `RESIDENTS` monstrinhos
# da reserva (mais um por lugar a mais do rancho, até `RESIDENTS_MAX`) moram no rancho, continuam sem envelhecer e
# trabalham no ofício do elemento. Cada um come uma comida da sacola por dia; sem comida, para. E ganha experiência
# devagar (`RES_XP`), até 10 níveis abaixo do bichinho ativo. Os itens do rancho ajudam (`res` de cada item). O Raio não
# faz guaraná: a energia é o que mais rende, e o dono quer ela escassa
RESIDENTS, RESIDENTS_MAX = 3, 5
RES_XP = 30  # a experiência por dia de cada morador, antes dos itens
RES_GAP = 10  # o morador sobe até tantos níveis abaixo do ativo
# o descanso do morador (a sugestão #42 da caixa, 07/12/2026, o dono: "8 h e 4 h"): a energia enche de 0 a 100 em
# `RES_REST` horas, e os itens de descanso (a cama, a rede, a nuvem) encurtam até `RES_REST_FAST` no teto (`REST_MAX`).
# Antes ela ficava parada no rancho, e o rodízio de treino travava. A reserva continua parada no tempo.
RES_REST, RES_REST_FAST = 8.0, 4.0
JOBS = {  # o ofício pelo elemento: o nome, o que rende por dia (a chave e quanto) e o raro de vez em quando (a chave e a chance por dia)
    "brasa": ("Forja", ("po", 6), None),
    "rocha": ("Pedreira", ("po", 4), ("pedra", .01)),
    "mare": ("Pesca", ("alga", 2), ("rara", .1)),
    "folha": ("Horta", ("fruta", 2), ("rara", .1)),
    "raio": ("Usina", ("moedas", 400), None),
    "sombra": ("Garimpo", ("frag", 1), None),
    "neutro": ("Faz-tudo", ("biscoito", 2), None),
}
MEAL_FOODS = ("biscoito", "pimenta", "alga", "fruta", "mel", "amora", "castanha")  # o que o morador come (nunca o raro, o remédio ou o pique)


def resident_slots(found: int, bonus: int = 0) -> int:
    """As vagas de morador: 3, mais uma por lugar a mais do rancho (o dos itens diferentes, não o dos prêmios), até 5; o
    Leito de Ervas do boticário no nível 10 dá mais uma (`bonus`)."""
    return min(RESIDENTS_MAX + bonus, RESIDENTS + slots(found) - SLOTS + bonus)


def _slot_bonus(con: sqlite3.Connection, user_id: int) -> int:
    """Os lugares de item a mais do rancho: o Monstrodex em 75% e a Prateleira de Mestre do ferreiro no nível 10."""
    from . import petdex, petshop
    return int(petdex.has(con, user_id, "vaga")) + int(petshop.has_prize(con, user_id, "ferreiro"))


def _resident_bonus(con: sqlite3.Connection, user_id: int) -> int:
    """A vaga de morador a mais: o Leito de Ervas do boticário no nível 10."""
    from . import petshop
    return int(petshop.has_prize(con, user_id, "boticario"))


def residents(con: sqlite3.Connection, user_id: int) -> list[sqlite3.Row]:
    return con.execute("SELECT * FROM pets WHERE user_id = ? AND retired_at IS NULL AND stash IS NOT NULL"
                       " AND json_extract(state, '$.job') IS NOT NULL ORDER BY id", (user_id,)).fetchall()


def job_rate(element: str, rarity: str, fx: dict | None, state: dict | None = None) -> float:
    """O que o ofício rende por dia: a base, as estrelas do morador, os itens postos no rancho (`effects(...)["res"]`) e
    o jeito dele (`petlean.ranch`: o Caseiro rende mais), a mesma conta de `work`."""
    from . import pet, petlean
    el = element if element in JOBS else "neutro"
    stars = pet.MON_RARITIES.get(rarity, pet.MON_RARITIES["comum"])["stars"]
    fx = fx or {"work": 1.0, "el": {}}
    return JOBS[el][1][1] * (1 + .25 * (stars - 1)) * fx["work"] * fx["el"].get(el, 1.0) * petlean.ranch(state or {})


def rest_hours(rest: float) -> float:
    """As horas que a energia de um morador leva de 0 a 100, pelo descanso dos itens postos (`effects(...)["rest"]`, de 1
    ao `REST_MAX`): de `RES_REST` sem item nenhum a `RES_REST_FAST` no teto."""
    k = max(0.0, min(1.0, (rest - 1) / (REST_MAX - 1)))
    return RES_REST / (1 + k * (RES_REST / RES_REST_FAST - 1))


def _num(v: float) -> str:
    return f"{v:.1f}".replace(".", ",") if v < 10 and abs(v - round(v)) >= .05 else f"{round(v):,}".replace(",", ".")


def job_text(element: str, per_day: float | None = None) -> str:
    """O ofício em palavras. Com `per_day` (`job_rate`, 24/11/2026, o dono: o texto não contava as melhorias da máquina),
    o que ele rende de verdade, com a base entre parênteses quando ela é outra."""
    label, (key, n), rare = JOBS.get(element, JOBS["neutro"])
    v = n if per_day is None else per_day
    one = abs(v - 1) < .05
    what = {"po": f"{_num(v)} de pó de forja", "alga": f"{_num(v)} algas", "fruta": f"{_num(v)} frutas", "moedas": f"{_num(v)} moedas",
            "frag": f"{_num(v)} fragmento{'' if one else 's'} de relíquia", "biscoito": f"{_num(v)} biscoitos"}[key]
    base = f" ({_num(n)} na base; o resto vem da raridade, dos itens do rancho e do jeito dele)" if per_day is not None and abs(per_day - n) >= .05 else ""
    extra = {"pedra": ", às vezes uma pedra de proteção", "rara": ", às vezes a comida rara"}.get(rare[0], "") if rare else ""
    return f"{label}: {what} por dia{extra}{base}"


def resident_job(con: sqlite3.Connection, user_id: int, row: sqlite3.Row, state: dict | None = None, fx: dict | None = None) -> str:
    """O ofício de um morador (ou de quem pode morar) com o que ele renderia hoje no rancho da conta."""
    st = state if state is not None else json.loads(row["state"])
    if fx is None:
        fx = ranch_fx(con, user_id)
    return job_text(row["element"], job_rate(row["element"], st.get("rarity", "comum"), fx, st))


def ranch_fx(con: sqlite3.Connection, user_id: int) -> dict:
    """O que os itens postos no rancho fazem pelos moradores (o mesmo que `work` usa)."""
    act = con.execute("SELECT element, state FROM pets WHERE user_id = ? AND retired_at IS NULL AND stash IS NULL", (user_id,)).fetchone()
    home = (json.loads(act["state"]).get("home") if act else None) or placed(con, user_id)
    return effects(home, act["element"] if act else None)["res"]


def place(con: sqlite3.Connection, user_id: int, pet_id: int, on: bool, now: float) -> str:
    """Pôr um monstrinho da reserva para morar no rancho, ou tirá-lo de lá (volta a só esperar na reserva)."""
    from . import pet
    row = con.execute("SELECT * FROM pets WHERE id = ? AND user_id = ? AND retired_at IS NULL AND stash IS NOT NULL", (pet_id, user_id)).fetchone()
    if row is None:
        raise LookupError("Esse monstrinho não está na reserva.")
    state = json.loads(row["state"])
    if on:
        room = resident_slots(len(owned(con, user_id)), _resident_bonus(con, user_id))
        if len(residents(con, user_id)) >= room:
            raise ValueError(f"O rancho tem {room} vagas de morador agora: o rancho com mais lugares abre mais.")
        state["job"] = {"at": now, "acc": 0.0, "xp": 0.0}
        text = f"{row['name']} foi morar no rancho. {resident_job(con, user_id, row, state)}."
    else:
        if state.get("trip"):
            raise ValueError(f"{pet.away_text(row['name'], state['trip'])} Ele sai do rancho quando voltar.")
        from . import petcall, petnoite
        if petcall.ranch_busy(state, now):
            raise ValueError(petcall.ranch_busy_text(row["name"]))
        if petnoite.holding(state, now):
            raise ValueError(petnoite.held_text(row["name"], state))
        state.pop("job", None)
        was_arena = bool(state.pop("arena_post", None))
        state.pop("arena_intended", None)
        if was_arena:
            pet.arena_leave(con, row, now)  # sai do ciclo ao vivo na hora (a sugestão #44: antes ele seguia lutando até a areia fechar)
        text = f"{row['name']} voltou a só esperar na reserva." + (
            " Ele era o lutador da Arena: os ciclos da conta param até outro morador ser escalado." if was_arena else "")
    con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state), row["id"]))
    pet._event(con, row, "stash", text, now)
    return text


def work(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """O trabalho dos moradores desde a última conta: cada um come da sacola do ativo, rende pelo ofício e ganha
    experiência. O que rende vai para a sacola, para as moedas do ativo e para a conta. Devolve se algo mudou."""
    from . import pet, petcall, petgear, petlean
    found = residents(con, row["user_id"])
    if not found:
        return False
    every = effects(state.get("home") or placed(con, row["user_id"]), row["element"])
    fx, rest_h = every["res"], rest_hours(every["rest"])
    cap_xp = pet.xp_for(max(1, pet.level_of(state["xp"]) - RES_GAP))
    got: dict[str, int] = {}
    hungry = []
    for r in found:
        st = json.loads(r["state"])
        if petcall.ranch_home(con, row, r, st, now):  # a volta do chefão (o Berrante do rancho): o ofício conta dali em diante
            con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), r["id"]))
        if st.get("trip") or st.get("arena_post") or (st.get("called") or {}).get("ranch"):  # na expedição, na Arena e no chefão, o ofício para
            continue
        job = st["job"]
        days = max(0.0, now - job["at"]) / pet.DAY
        if days < 1 / 24:
            continue
        if st.get("energy", 100.0) < 100:  # ele descansa em casa, com comida ou sem (a sugestão #42)
            st["energy"] = min(100.0, st.get("energy", 100.0) + 100 * days * 24 / rest_h)
        need = days * fx["meal"]  # as refeições que esse tempo pede
        job["meals"] = job.get("meals", 0.0) + need
        fed = days
        while job["meals"] >= 1:
            food = next((k for k in MEAL_FOODS if state["items"].get(k, 0) > 0), None)
            if food is None:
                fed = max(0.0, days - job["meals"] / max(fx["meal"], 1e-6))  # sem comida, para no que faltou
                job["meals"] = 0.0
                hungry.append(r["name"])
                break
            state["items"][food] -= 1
            job["meals"] -= 1
        el = r["element"] if r["element"] in JOBS else "neutro"
        _, (key, n), rare = JOBS[el]
        stars = pet.MON_RARITIES[st.get("rarity", "comum")]["stars"]
        job["acc"] += fed * n * (1 + .25 * (stars - 1)) * fx["work"] * fx["el"].get(el, 1.0) * petlean.ranch(st)
        whole = int(job["acc"])
        if whole:
            job["acc"] -= whole
            got[key] = got.get(key, 0) + whole
        if rare and random.Random(f"{r['id']}:{job['at']}:{now}").random() < rare[1] * fed:
            k = pet.RARE_OF.get(el, "bolo") if rare[0] == "rara" else rare[0]
            got[k] = got.get(k, 0) + 1
        if st.get("xp", 0) < cap_xp:
            st["xp"] = min(cap_xp, st.get("xp", 0) + round(RES_XP * fed * fx["xp"]))
        petgoals.check(con, r, st, now)  # subindo no rancho, ele também alcança os marcos da vida (o dono, 23/11/2026)
        job["at"] = now
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), r["id"]))
    for key, n in got.items():  # o que rendeu: a conta (o pó, a pedra, os fragmentos), as moedas e a sacola do ativo
        if key in ("po", "pedra"):
            petgear.give(con, row["user_id"], key, n, "oficio")
        elif key == "frag":
            for _ in range(n):
                boss = random.Random(f"garimpo:{row['user_id']}:{now}:{_}").choice(sorted(k for k in petgear.RELICS if k not in petgear.LEGEND_RELICS))
                petgear.give(con, row["user_id"], f"frag:{boss}", 1)
        elif key == "moedas":
            state["coins"] += n
            petgear.flow(con, row["user_id"], "moedas", n, "oficio")
        else:
            state["items"][key] = state["items"].get(key, 0) + n
    if got and now - state.get("jobs_log", 0) >= 6 * 3600:  # o diário conta o trabalho de vez em quando, não a cada leitura
        state["jobs_log"] = now
        names = {"po": "de pó", "pedra": "pedra de proteção", "frag": "fragmentos", "moedas": "moedas"}
        parts = [f"{n} {names.get(k) or pet.ITEMS.get(k, {}).get('label', k).lower()}" for k, n in got.items()]
        pet._event(con, row, "decor", f"Os moradores do rancho trabalharam: {pet._names(parts)}."
                   + (f" {pet._names(hungry)} ficou sem comida e parou." if hungry else ""), now)
    return bool(got or hungry)


def _boss_call(st: dict) -> dict | None:
    """O chefão onde o morador luta (o Berrante do rancho), para a página: o lugar e até quando."""
    from . import pet, petdefense
    c = st.get("called") or {}
    if not c.get("ranch") or (c.get("until") or 0) <= time.time():
        return None
    return {"place": c["place"], "where": petdefense.IN.get(c["place"], c["place"]), "until": pet._iso(c["until"])}


def residents_view(con: sqlite3.Connection, user_id: int, state: dict) -> dict:
    """Os moradores para a página: quem mora, o ofício, o nível e quem da reserva ainda pode ir."""
    from . import pet
    people: dict = {}
    found = residents(con, user_id)
    fx = ranch_fx(con, user_id)
    rows = []
    for r in found:
        st = pet._stored(r, 0)
        trip = st.get("trip")
        rows.append({"id": r["id"], "name": r["name"], "element": r["element"], "job": resident_job(con, user_id, r, st, fx), "level": pet.level_of(st.get("xp", 0)),
                     "energy": round(st.get("energy", 100)),
                     "sprite": pet._card(con, r, st, 0, people)["sprite"],
                     "trip": {"to": trip["to"], "label": pet.TRIPS[trip["to"]]["label"], "end": pet._iso(trip["end"])} if trip else None,
                     "arena": bool(st.get("arena_post")),
                     "arena_since": pet._iso(st["arena_post"]["since"]) if st.get("arena_post") else None,
                     "arena_intended": bool(st.get("arena_intended")), "boss": _boss_call(st)} | pet.swap_info(json.loads(r["state"]), time.time()))
    free = [{"id": r["id"], "name": r["name"], "job": resident_job(con, user_id, r, None, fx)} for r in con.execute(
        "SELECT * FROM pets WHERE user_id = ? AND retired_at IS NULL AND stash IS NOT NULL AND json_extract(state, '$.job') IS NULL ORDER BY id DESC",
        (user_id,))]
    rest_h = rest_hours(effects(state.get("home") or placed(con, user_id), None)["rest"])
    return {"list": rows, "room": resident_slots(len(owned(con, user_id)), _resident_bonus(con, user_id)), "max": RESIDENTS_MAX + _resident_bonus(con, user_id), "free": free,
            "rest_h": round(rest_h, 1),
            "cap": max(1, pet.level_of(state["xp"]) - RES_GAP), "xp_day": RES_XP}
