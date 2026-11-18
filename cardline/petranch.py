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

import random
import secrets
import sqlite3
from datetime import datetime

from . import petbrain

RARITIES = {"comum": "Comum", "incomum": "Incomum", "raro": "Raro", "epico": "Épico", "lendario": "Lendário"}
ODDS = {"comum": .5, "incomum": .3, "raro": .14, "epico": .05, "lendario": .01}  # a chance de cada raridade na cápsula
PRICE = 80  # as moedas de uma cápsula
SLOTS, SLOTS_MORE = 4, (6, 12)  # os lugares do rancho, e com quantos itens diferentes abre cada um a mais
LEVELS = (1, 2, 4)  # as cópias que levam a cada nível (★, ★★, ★★★)
REFUND = {"comum": 10, "incomum": 20, "raro": 40, "epico": 80, "lendario": 160}  # o repetido depois do máximo vira moedas
MOLD_EVERY = 6 * 3600.0  # o costume: a cada tanto em casa, a ligação que o item molda muda um pouco
MAKE_CAP = 6  # o que se colhe de uma vez, no máximo (quem volta depois de muito tempo não acha o rancho entupido)
EL = {"brasa": "Brasa", "mare": "Maré", "folha": "Folha", "raio": "Raio", "sombra": "Sombra", "rocha": "Rocha"}

# o catálogo: o nome, a raridade, o tipo (o que ele faz) e os números de cada nível (★, ★★, ★★★). `rest`, `food`, `joy`,
# `heal`, `age` e `fresh` são frações (o descanso e a saúde sobem; a fome, a alegria, o envelhecer e o enjoo da
# brincadeira caem); `make` é o que se colhe e de quantas em quantas horas; `aff`, `skill` e `xp`, as horas entre um ponto e
# outro; `mold`, a ligação da rede que o costume muda (sentido>humor). `use` é o que ele faz com o item à toa (a página)
ITEMS = {
    "cama": {"label": "Cama de palha", "rarity": "comum", "kind": "descanso", "rest": (.12, .18, .24), "use": "cochilar",
             "text": "A energia volta {rest} mais depressa quando ele dorme no rancho."},
    "comedouro": {"label": "Comedouro", "rarity": "comum", "kind": "comida", "food": (.1, .15, .2), "use": "forragear",
                  "text": "A fome cai {food} mais devagar no rancho."},
    "bola": {"label": "Bola de pano", "rarity": "comum", "kind": "alegria", "joy": (.1, .15, .2), "use": "brincar",
             "mold": {"tedio>brincalhao": .01}, "text": "A alegria cai {joy} mais devagar no rancho. Entediado, ele fica mais brincalhão."},
    "forno": {"label": "Forninho", "rarity": "comum", "kind": "colheita", "make": ("biscoito", (12, 9, 6)), "use": "cheirar",
              "text": "Assa um biscoito a cada {make} horas, com ele em casa."},
    "rede": {"label": "Rede", "rarity": "incomum", "kind": "descanso", "rest": (.2, .28, .36), "use": "cochilar",
             "mold": {"vinculo>calmo": .01}, "text": "A energia volta {rest} mais depressa no rancho. Balançando, ele fica mais calmo com você."},
    "brinquedos": {"label": "Caixa de brinquedos", "rarity": "incomum", "kind": "alegria", "joy": (.15, .22, .3), "fresh": (.3, .4, .5),
                   "use": "brincar", "text": "A alegria cai {joy} mais devagar no rancho, e o carinho e a brincadeira enjoam {fresh} menos."},
    "ervas": {"label": "Canteiro de ervas", "rarity": "incomum", "kind": "colheita", "make": ("remedio", (48, 36, 24)), "use": "cheirar",
              "text": "Dá um remédio a cada {make} horas, com ele em casa."},
    "braseiro": {"label": "Braseiro", "rarity": "incomum", "kind": "elemento", "element": "brasa", "aff": (4, 3, 2), "use": "aquecer",
                 "text": "Um ponto de afinidade com a Brasa a cada {aff} horas no rancho; o da Brasa fica mais alegre perto dele."},
    "aquario": {"label": "Aquário", "rarity": "incomum", "kind": "elemento", "element": "mare", "aff": (4, 3, 2), "use": "agua",
                "text": "Um ponto de afinidade com a Maré a cada {aff} horas no rancho; o da Maré fica mais alegre perto dele."},
    "bonsai": {"label": "Bonsai", "rarity": "incomum", "kind": "elemento", "element": "folha", "aff": (4, 3, 2), "use": "cheirar",
               "text": "Um ponto de afinidade com a Folha a cada {aff} horas no rancho; o da Folha fica mais alegre perto dele."},
    "pararaios": {"label": "Para-raios", "rarity": "incomum", "kind": "elemento", "element": "raio", "aff": (4, 3, 2), "use": "explorar",
                  "text": "Um ponto de afinidade com o Raio a cada {aff} horas no rancho; o do Raio fica mais alegre perto dele."},
    "lanterna": {"label": "Lanterna roxa", "rarity": "incomum", "kind": "elemento", "element": "sombra", "aff": (4, 3, 2), "use": "explorar",
                 "text": "Um ponto de afinidade com a Sombra a cada {aff} horas no rancho; o da Sombra fica mais alegre perto dela."},
    "pedras": {"label": "Jardim de pedras", "rarity": "incomum", "kind": "elemento", "element": "rocha", "aff": (4, 3, 2), "use": "sentar",
               "text": "Um ponto de afinidade com a Rocha a cada {aff} horas no rancho; o da Rocha fica mais alegre perto dele."},
    "fonte": {"label": "Fonte", "rarity": "raro", "kind": "saude", "heal": (.3, .45, .6), "use": "agua",
              "text": "Ele sara {heal} mais depressa no rancho."},
    "horta": {"label": "Horta", "rarity": "raro", "kind": "colheita", "make": ("elemento", (8, 6, 4)), "use": "forragear",
              "text": "Dá a comida do elemento dele a cada {make} horas, com ele em casa."},
    "balanco": {"label": "Balanço", "rarity": "raro", "kind": "alegria", "joy": (.25, .32, .4), "use": "sentar",
                "mold": {"carinho>brincalhao": .01}, "text": "A alegria cai {joy} mais devagar no rancho. Com carinho, ele fica mais brincalhão."},
    "boneco": {"label": "Boneco de treino", "rarity": "raro", "kind": "treino", "skill": (6, 4.5, 3), "use": "treinar",
               "mold": {"tedio>foco": .01}, "text": "Ele pratica sozinho a força que menos praticou, a cada {skill} horas no rancho. Entediado, fica mais focado."},
    "nuvem": {"label": "Cama de nuvem", "rarity": "epico", "kind": "descanso", "rest": (.35, .45, .55), "heal": (.2, .25, .3), "use": "cochilar",
              "text": "A energia volta {rest} mais depressa e ele sara {heal} mais depressa no rancho."},
    "musica": {"label": "Caixa de música", "rarity": "epico", "kind": "alegria", "joy": (.3, .38, .45), "use": "sentar",
               "mold": {"carinho>calmo": .015, "bronca>triste": -.01},
               "text": "A alegria cai {joy} mais devagar no rancho. A música o acalma com o carinho e amacia a bronca."},
    "pomar": {"label": "Árvore encantada", "rarity": "epico", "kind": "colheita", "make": ("rara", (48, 36, 24)), "use": "forragear",
              "text": "Dá a comida rara do elemento dele a cada {make} horas, com ele em casa."},
    "juventude": {"label": "Fonte da juventude", "rarity": "lendario", "kind": "vida", "age": (.25, .35, .45), "use": "agua",
                  "text": "No rancho, ele envelhece {age} mais devagar."},
    "observatorio": {"label": "Observatório", "rarity": "lendario", "kind": "experiencia", "xp": (3, 2, 1.5), "use": "explorar",
                     "mold": {"novidade>curioso": .01}, "text": "Olhando as estrelas, ele ganha 1 de experiência a cada {xp} horas no rancho e fica mais curioso."},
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
    """O que o item faz neste nível, em palavras (os números do nível no texto)."""
    spec, i = ITEMS[key], max(1, min(3, level)) - 1
    return spec["text"].format(**{k: (_pct(spec[k][i]) if k in ("rest", "food", "joy", "heal", "age", "fresh") else
                                      _hours(spec[k][1][i]) if k == "make" else _hours(spec[k][i]))
                                  for k in ("rest", "food", "joy", "heal", "age", "fresh", "make", "aff", "skill", "xp") if k in spec})


NONE = {"rest": 1.0, "food": 1.0, "joy": 1.0, "heal": 1.0, "age": 0.0, "fresh": 1.0, "timed": [], "mold": {}}
REST_MAX = 1.6  # o descanso do rancho, somando tudo, no máximo 60% mais depressa (a cama, a rede e a nuvem juntas passavam de 2,5×)


def effects(placed: list, element: str | None) -> dict:
    """O que os itens postos (`[[chave, nível], ...]`) fazem juntos com ele em casa. `timed` são os que acontecem de
    tempos em tempos: (a chave do item, o que faz, as horas entre um e outro, o argumento)."""
    out = dict(NONE, timed=[], mold={})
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
    for link, d in sorted(fx["mold"].items(), key=lambda kv: -abs(kv[1])):  # o costume: o que muda na cabeça dele, aos poucos
        a, b = link.split(">")
        lines.append(f"Na cabeça, aos poucos: {petbrain.LABELS[a].lower()} → {petbrain.LABELS[b].lower()} {'mais forte' if d > 0 else 'mais fraco'}.")
    return lines


# --- a conta ----------------------------------------------------------------------------------------

def owned(con: sqlite3.Connection, user_id: int) -> dict[str, sqlite3.Row]:
    return {r["key"]: r for r in con.execute("SELECT * FROM pet_decor WHERE user_id = ? ORDER BY at, key", (user_id,))}


def slots(found: int) -> int:
    """Quantos lugares o rancho tem com tantos itens diferentes."""
    return SLOTS + sum(found >= n for n in SLOTS_MORE)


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
    key = roll(secrets.SystemRandom(), set(owned(con, user_id)))
    got = give(con, user_id, key, now)
    state["coins"] += got["refund"]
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
    room = slots(len(mine))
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
    room = slots(len(mine))
    by_slot = {r["slot"]: k for k, r in mine.items() if r["slot"]}
    now_placed = placed(con, user_id)
    more = next((n for n in SLOTS_MORE if len(mine) < n), None)
    return {"slots": [{"n": n, "item": item(by_slot[n], level_of(mine[by_slot[n]]["copies"]), mine[by_slot[n]]) if n in by_slot else None}
                      for n in range(1, room + 1)],
            "room": room, "room_max": SLOTS + len(SLOTS_MORE), "more_at": more,
            "stored": [item(k, level_of(r["copies"]), r) for k, r in mine.items() if not r["slot"] and k in ITEMS],
            "effects": summary(now_placed, element), "price": PRICE, "capsules": state.get("capsules", 0), "coins": state["coins"],
            "found": len(mine), "total": len(ITEMS), "levels": list(LEVELS),
            "odds": [{"rarity": k, "label": RARITIES[k], "chance": v} for k, v in ODDS.items()]}


def forget(con: sqlite3.Connection, user_id: int) -> None:
    con.execute("DELETE FROM pet_decor WHERE user_id = ?", (user_id,))


def sample(seed: int, have: set[str]) -> str:
    """O item de uma cápsula com a sorte fixa (os testes)."""
    return roll(random.Random(seed), have)
