"""Quem cada habilidade de cada chefão prejudica (08/12/2026, o pedido do dono: "precisa ser algo alinhado às suas
habilidades [...] o número é válido e deve existir, mas precisa ser alinhado com o poder de cada um").

Para cada chefão de evento, na luta solta de hoje (`petreunion.fight` com `event`, a fase 1, sem as mecânicas da semana), as
três builds do `arena_balance` (tanque, golpe e arcano, nível 60, itens épicos, cada uma com um elemento neutro ao chefão)
lutam com tudo ligado e, depois, com uma habilidade desligada por vez. O que a build perde com a habilidade ligada é o
quanto ela é "contra" aquela build:

- `lore`: o golpe da lore (`SKILLS`, a tinta, o sopro, o pisão…);
- `momento`: o momento (`petdefense.MOMENTS`);
- `ajuste`: o que só ele tem (`petdefense.BOSS_TUNE`, `QUICK`);
- `defesa`: a defesa e a guarda (`DEFENSE`);
- `golpe`: o golpe de sempre do papel (`KITS[...]["atk"]`);
- `papel`: o que o papel faz além de bater (o Escudo chama, o Curandeiro cura, o Golpe arranca).

Três medidas por habilidade: o dano que cada build sozinha deixa de tirar (em %), as quedas de cada build no trio (as três
juntas, a sala do evento) a mais com ela ligada, por hora, e as mesmas quedas do golpe e do arcano sem o tanque (o quanto a
habilidade pede o tanque: a queda que some quando ele está junto).

    uv run python scripts/bichinho_chefoes_habilidades.py                 # os doze
    uv run python scripts/bichinho_chefoes_habilidades.py --so praia      # um lugar
    uv run python scripts/bichinho_chefoes_habilidades.py --sementes 5
"""

from __future__ import annotations

import argparse
import contextlib
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cardline import pet  # noqa: E402,F401  (o pet primeiro: a ordem dos imports do jogo)
from cardline import petdefense as D  # noqa: E402
from cardline import petreunion as R  # noqa: E402
from scripts.arena_balance import BUILD_KITS, NOW, make  # noqa: E402
from scripts.bichinho_chefao_golpe import BUILDS, TRAINING, neutral  # noqa: E402

PARTS = ("lore", "momento", "ajuste", "defesa", "golpe", "papel")
HOUR = 3600.0 / D.LEVEL_TIME  # rodadas por hora


@contextlib.contextmanager
def without(part: str, place: str):
    """Desliga uma habilidade do chefão de `place` enquanto dura o bloco (e devolve tudo como estava)."""
    spec = D.BOSSES[place]
    key, role = spec["key"], R.ROLE_OF[place]
    saved = []

    def put(obj, name, value):
        if isinstance(obj, dict):
            saved.append((obj, name, obj.get(name, KeyError)))
            if value is KeyError:
                obj.pop(name, None)
            else:
                obj[name] = value
        else:
            saved.append((obj, name, getattr(obj, name)))
            setattr(obj, name, value)

    if part == "lore":
        put(R.SKILLS, spec["skill"], dict(R.SKILLS[spec["skill"]], every=1e9))
    elif part == "momento":
        put(D.MOMENTS, key, KeyError)
    elif part == "ajuste":
        put(D.BOSS_TUNE, key, KeyError)
        put(R.QUICK, key, KeyError)
    elif part == "defesa":
        put(R.DEFENSE, key, (0.0, 0.0))
    elif part == "golpe":
        put(R.KITS, role, dict(R.KITS[role], atk=(1e9,) + tuple(R.KITS[role]["atk"][1:])))
    elif part == "papel":
        put(R, {"escudo": "TAUNT_EVERY", "cura": "HEAL_EVERY", "golpe": "DASH"}[role],
            {"escudo": 1e9, "cura": 1e9, "golpe": (1e9, R.DASH[1])}[role])
    try:
        yield
    finally:
        for obj, name, value in reversed(saved):
            if isinstance(obj, dict):
                if value is KeyError:
                    obj.pop(name, None)
                else:
                    obj[name] = value
            else:
                setattr(obj, name, value)


def pets_for(place: str) -> list[dict]:
    el = D.BOSSES[place].get("element")
    out = []
    for n, b in enumerate(BUILDS):
        row, st, gear = make(11 + n, element=neutral(el, n), level=60, build=TRAINING[b], gear=(30, "epico"), **BUILD_KITS[b])
        out.append(R.brawler(row, st, gear, NOW, place) | {"awake": True, "auto_k": 0})
    return out


def run(place: str, pets: list[dict], room: tuple[int, ...], seeds: int) -> tuple[list[float], list[float]]:
    """O dano no chefão (menos a cura dele) e as quedas de cada bichinho da sala, na média das sementes."""
    spec = D.BOSSES[place]
    bros = [{"k": 0, "place": place, "key": spec["key"], "label": spec["label"], "element": spec.get("element"),
             "role": R.ROLE_OF[place], "hp": 1.0, "hp_max": 1.0, "alive": True}]
    dealt, falls = [[] for _ in room], [[] for _ in room]
    for s in range(seeds):
        sala = [pets[i] for i in room]
        res = R.fight(sala, [0] * len(sala), [True] * len(sala), bros, f"habilidades:{place}:{room}:{s}", 1.0,
                      event=R.solo_event(place, {"keys": []}, 1, False))
        net = res["net"][0]
        for j, p in enumerate(res["pets"]):
            dealt[j].append(sum(p["dealt"]) * net)
            falls[j].append(p["falls"])
    return [statistics.mean(x) for x in dealt], [statistics.mean(x) for x in falls]


def measure(place: str, seeds: int) -> dict:
    pets = pets_for(place)

    def take() -> dict:
        solo = [run(place, pets, (i,), seeds)[0][0] for i in range(3)]
        _, falls = run(place, pets, (0, 1, 2), seeds)
        _, bare = run(place, pets, (1, 2), seeds)  # o golpe e o arcano sem o tanque: o quanto ele faz falta
        return {"solo": solo, "falls": falls, "bare": bare}

    out = {"base": take()}
    for part in PARTS:
        with without(part, place):
            out[part] = take()
    return out


def fmt_loss(on: list[float], off: list[float]) -> str:
    return " / ".join(f"{(1 - a / b) * 100:+.0f}%" if b else "—" for a, b in zip(on, off))


def fmt_falls(on: list[float], off: list[float]) -> str:
    return " / ".join(f"{(a - b) * HOUR:+.0f}" for a, b in zip(on, off))


def who(on: list[float], off: list[float]) -> str:
    """Contra quem: a build que mais perde, se a diferença para a que menos perde passa de 5 pontos."""
    loss = [1 - a / b if b else 0.0 for a, b in zip(on, off)]
    if max(loss) - min(loss) < .05:
        return "todos" if max(loss) > .05 else "ninguém"
    return BUILDS[loss.index(max(loss))]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--so", help="só estes lugares, separados por vírgula")
    ap.add_argument("--sementes", type=int, default=3)
    a = ap.parse_args()
    places = a.so.split(",") if a.so else list(D.event_places())
    print("Quem cada habilidade prejudica: com ela ligada, o dano que cada build sozinha deixa de tirar (tanque / golpe /"
          " arcano) e as quedas a mais por hora no trio. Fase 1, sem a semana.\n")
    for place in places:
        spec = D.BOSSES[place]
        m = measure(place, a.sementes)
        base = m["base"]
        mean = statistics.mean(base["solo"]) or 1.0
        print(f"## {spec['label']} ({R.ROLE_OF[place]}, {R.defense_kind(spec['key'])})\n")
        print(f"- tudo ligado: o dano sozinha {' / '.join(f'{x / mean:.2f}' for x in base['solo'])} (em vezes a média);"
              f" as quedas no trio, por hora, {' / '.join(f'{x * HOUR:.0f}' for x in base['falls'])};"
              f" sem o tanque (golpe / arcano), {' / '.join(f'{x * HOUR:.0f}' for x in base['bare'])}\n")
        print("| habilidade | o dano perdido (tanque / golpe / arcano) | golpe − arcano | contra quem (dano) | quedas a mais no trio, por hora | sem o tanque (golpe / arcano) |")
        print("|---|---|---|---|---|---|")
        for part in PARTS:
            off = m[part]
            if off == base:
                continue
            gap = [(1 - a / b if b else 0.0) for a, b in zip(base["solo"], off["solo"])]
            print(f"| {part} | {fmt_loss(base['solo'], off['solo'])} | {(gap[1] - gap[2]) * 100:+.0f} | {who(base['solo'], off['solo'])} |"
                  f" {fmt_falls(base['falls'], off['falls'])} | {fmt_falls(base['bare'], off['bare'])} |")
        print()


if __name__ == "__main__":
    main()
