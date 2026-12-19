"""O Vínculo: a Criação na ficha (o passo F3, `docs/bichinho-ficha.md`, seção 4). É como o jogador joga com ele, todo dia.

O dono (19/12/2026): "depois disso vem a forma como você joga com ele, como alimenta, treina, interage com ele no dia a
dia, vai formando a relação dele com o jogador". E a regra de sempre: nada de bônus; a relação muda o que ele faz.

- **As quatro barras**, de 0 a 100:
  - **Afeto** é o mimo de hoje (`state.spoil`: o carinho, o petisco, a brincadeira).
  - **Respeito** é o respeito de hoje (`state.respect`: o treino, a bronca justa).
  - **Confiança** sai da constância dos últimos `WINDOW` dias: o dia com cuidado soma, o cuidado na hora (comer com fome,
    remédio doente, dormir cansado) soma mais, o dia sem ninguém e o dia doente tiram.
  - **Autonomia** é a parte das coisas que ele fez sozinho (o que a personalidade faz sem ninguém mandar) entre as que
    o dono mandou, nos mesmos dias. É a barra de quem joga pouco, e vale por si.
- **A Lealdade** é a leitura das quatro, como o mimo e o medo do Monster Rancher (`loyalty`).
- **Os Costumes** (`habits`): o padrão que se repete ganha nome. O Paladar (a mesma comida sempre ou de tudo um pouco), o
  Carinho preferido, a hora em que é cuidado (Madrugador ou Notívago), o treino (Esforçado no mini jogo ou Autodidata) e
  a falta que o dono faz.

O que muda no jogo (`stubborn_shift`): a obediência. A Confiança alta tira teimosia e a baixa põe; a Autonomia alta põe um
pouco (ele está acostumado a decidir). O Afeto e o Respeito já pesam como antes (`pet.stubborn`). Os Costumes ainda só
aparecem na ficha.

O caderno fica em `state.vinculo`: a contagem de cada dia (só os últimos `WINDOW`), sem tabela nova.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

VERSION = 1
WINDOW = 14  # quantos dias a Confiança e a Autonomia olham
TZ = timezone(timedelta(hours=-3))  # o dia e a hora do jogo (o Brasil)
TRUST_START = 40.0
TRUST_DAY = 4.0  # cada dia com cuidado
TRUST_ON_TIME = 1.0  # cada cuidado na hora certa (até `ON_TIME_MAX` por dia)
ON_TIME_MAX = 3
TRUST_MISS = 6.0  # cada dia sem ninguém, desde que ele nasceu
TRUST_SICK = 4.0  # cada dia em que ficou doente
TRUST_STUBBORN = .25  # o quanto a Confiança mexe na teimosia (de −0,25 a +0,25)
AUTONOMY_STUBBORN = .1  # o quanto a Autonomia cheia põe de teimosia
CARE = ("comer", "carinho", "bronca", "brincar", "descansar", "acordar", "ir", "treino")
MIN_FOOD, MIN_PETS, MIN_DRILLS = 10, 6, 8  # quantas vezes, nos dias da janela, para um costume ter nome


def day_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, TZ).strftime("%Y-%m-%d")


def book(state: dict) -> dict:
    b = state.get("vinculo")
    if not b or b.get("v") != VERSION:
        b = state["vinculo"] = {"v": VERSION, "days": {}}
    return b


def _today(state: dict, now: float) -> dict:
    b = book(state)
    b["at"] = max(b.get("at", 0.0), round(now))
    key = day_of(now)
    d = b["days"].setdefault(key, {"care": 0, "on_time": 0, "alone": 0, "sick": 0, "foods": {}, "pets": {}, "hours": {},
                                   "drill": {"jogo": 0, "sozinho": 0}})
    for old in sorted(b["days"])[:-WINDOW]:
        del b["days"][old]
    return d


def note_care(state: dict, action: str, arg: str | None, now: float, on_time: bool = False, sick: bool = False) -> None:
    """Um cuidado do dono: conta no dia, com o tipo (a comida, o carinho, o treino) e a hora."""
    if action not in CARE:
        return
    d = _today(state, now)
    d["care"] += 1
    d["on_time"] = min(ON_TIME_MAX, d["on_time"] + (1 if on_time else 0))
    d["sick"] = max(d["sick"], 1 if sick else 0)
    hour = str(datetime.fromtimestamp(now, TZ).hour)
    d["hours"][hour] = d["hours"].get(hour, 0) + 1
    if action == "comer" and arg:
        d["foods"][arg] = d["foods"].get(arg, 0) + 1
    elif action == "carinho" and arg:
        d["pets"][arg] = d["pets"].get(arg, 0) + 1
    elif action == "treino" and arg in ("jogo", "sozinho"):
        d["drill"][arg] += 1


def note_alone(state: dict, now: float) -> None:
    """Uma coisa que ele fez sozinho, sem ninguém mandar."""
    _today(state, now)["alone"] += 1


def _window(state: dict, now: float) -> list[tuple[str, dict | None]]:
    """Os dias da janela, do mais velho ao de hoje, só os que ele já tinha nascido (`None`: dia sem nada contado)."""
    days = (state.get("vinculo") or {}).get("days") or {}
    first = day_of(state.get("born") or now)
    out = []
    for k in range(WINDOW - 1, -1, -1):
        key = day_of(now - k * 86400)
        if key < first:
            continue
        out.append((key, days.get(key)))
    return out


def trust(state: dict, now: float) -> float:
    """A Confiança, de 0 a 100: a constância dos últimos dias. O dia de hoje ainda não conta como falta."""
    today = day_of(now)
    value = TRUST_START
    for key, d in _window(state, now):
        if d and d["care"]:
            value += TRUST_DAY + TRUST_ON_TIME * d["on_time"]
        elif key != today:
            value -= TRUST_MISS
        if d and d["sick"]:
            value -= TRUST_SICK
    return round(max(0.0, min(100.0, value)), 1)


def autonomy(state: dict, now: float) -> float:
    """A Autonomia, de 0 a 100: o que ele fez sozinho entre tudo o que aconteceu com ele nos últimos dias. Sem nada
    contado ainda, fica no meio."""
    alone = sum(d["alone"] for _, d in _window(state, now) if d)
    care = sum(d["care"] for _, d in _window(state, now) if d)
    if alone + care == 0:
        return 50.0
    return round(100.0 * (alone + 1) / (alone + care + 2), 1)


def bars(state: dict, now: float) -> dict[str, float]:
    return {"confianca": trust(state, now), "afeto": round(float(state.get("spoil", 30.0)), 1),
            "respeito": round(float(state.get("respect", 30.0)), 1), "autonomia": autonomy(state, now)}


def loyalty(b: dict[str, float]) -> tuple[float, str]:
    """A Lealdade: a leitura das quatro barras (a Confiança pesa mais), e a palavra dela."""
    value = round(.4 * b["confianca"] + .25 * b["afeto"] + .25 * b["respeito"] + .1 * b["autonomia"], 1)
    word = ("ainda desconfiado" if value < 30 else "pegando confiança" if value < 50 else "leal" if value < 70
            else "muito leal" if value < 85 else "fiel até o fim")
    return value, word


def stubborn_shift(state: dict, now: float) -> float:
    """O que o Vínculo muda na teimosia (`pet.stubborn`): a Confiança alta tira e a baixa põe; a Autonomia alta põe um
    pouco."""
    b = bars(state, now)
    return round(TRUST_STUBBORN * (50 - b["confianca"]) / 50 + AUTONOMY_STUBBORN * max(0.0, b["autonomia"] - 50) / 50, 3)


def habits(state: dict, now: float, food_labels: dict, pet_labels: dict) -> list[dict]:
    """Os Costumes: o padrão dos últimos dias que já tem nome. Cada um com o porquê, em palavras."""
    days = [d for _, d in _window(state, now) if d]
    out = []
    foods: dict[str, int] = {}
    pets: dict[str, int] = {}
    hours: dict[int, int] = {}
    drill = {"jogo": 0, "sozinho": 0}
    for d in days:
        for k, n in d["foods"].items():
            foods[k] = foods.get(k, 0) + n
        for k, n in d["pets"].items():
            pets[k] = pets.get(k, 0) + n
        for h, n in d["hours"].items():
            hours[int(h)] = hours.get(int(h), 0) + n
        for k in drill:
            drill[k] += d["drill"][k]
    meals = sum(foods.values())
    if meals >= MIN_FOOD:
        top, n = max(foods.items(), key=lambda kv: (kv[1], kv[0]))
        if n / meals >= .7:
            out.append({"key": "enjoado", "label": "Enjoado", "text": f"Quase sempre come {food_labels.get(top, top).lower()}."})
        elif len(foods) >= 5:
            out.append({"key": "paladar_aberto", "label": "Paladar aberto", "text": f"Comeu {len(foods)} comidas diferentes."})
    touches = sum(pets.values())
    if touches >= MIN_PETS:
        top, n = max(pets.items(), key=lambda kv: (kv[1], kv[0]))
        if n / touches >= .5:
            out.append({"key": f"ama_{top}", "label": f"Ama {pet_labels.get(top, top).lower()}",
                        "text": f"É o carinho que mais recebe ({round(100 * n / touches)}%)."})
    cares = sum(hours.values())
    if cares >= MIN_FOOD:
        early = sum(n for h, n in hours.items() if 5 <= h < 10)
        late = sum(n for h, n in hours.items() if h >= 22 or h < 3)
        if early / cares >= .4:
            out.append({"key": "madrugador", "label": "Madrugador", "text": "É cuidado mais de manhã cedo."})
        elif late / cares >= .4:
            out.append({"key": "notivago", "label": "Notívago", "text": "É cuidado mais tarde da noite."})
    drills = drill["jogo"] + drill["sozinho"]
    if drills >= MIN_DRILLS:
        if drill["jogo"] / drills >= .8:
            out.append({"key": "esforcado", "label": "Esforçado", "text": "Quase sempre treina com o mini jogo."})
        elif drill["sozinho"] / drills >= .8:
            out.append({"key": "autodidata", "label": "Autodidata", "text": "Quase sempre treina sozinho."})
    today = day_of(now)
    missed = sum(1 for key, d in _window(state, now) if not (d and d["care"]) and key != today)
    if missed >= 3:
        out.append({"key": "sente_falta", "label": "Sente sua falta", "text": f"Ficou {missed} dos últimos {WINDOW} dias sem ninguém."})
    return out


def view(state: dict, now: float, food_labels: dict, pet_labels: dict) -> dict:
    b = bars(state, now)
    value, word = loyalty(b)
    labels = {"confianca": ("Confiança", "A constância: cuidar todo dia e na hora certa."),
              "afeto": ("Afeto", "O carinho, o petisco e a brincadeira."),
              "respeito": ("Respeito", "O treino e a bronca justa."),
              "autonomia": ("Autonomia", "O que ele faz sozinho, sem ninguém mandar.")}
    return {"bars": [{"key": k, "label": labels[k][0], "text": labels[k][1], "value": v} for k, v in b.items()],
            "loyalty": {"value": value, "word": word}, "habits": habits(state, now, food_labels, pet_labels),
            "stubborn_shift": stubborn_shift(state, now), "window_days": WINDOW}
