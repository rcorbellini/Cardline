"""O lugar é que se ajusta (o I11 dos talentos v2; o dono, 16/12/2026: "Não é pra ficar colocando regras diferentes pra lugares
diferentes, o motor único foi construído pra isso, a forma de balancear é alterando o lugar e não o talento").

Aplica uma proposta de lugar (os jeitos das levas, a casca, a esquiva e a regeneração dos monstrinhos, o protegido) só neste
processo e roda uma régua por cima: a régua C (`bichinho_geracoes.py`, o farm do sucessor) ou o muro da identidade
(`bichinho_identidade.py muro`). Nada muda no jogo.

    PYTHONPATH=. python scripts/bichinho_lugar.py PROPOSTA geracoes casos --sem-beira --saida /tmp/c.json
    PYTHONPATH=. python scripts/bichinho_lugar.py PROPOSTA talentos muro --v2 --niveis 400  # o muro de cada build em cada lugar

As propostas (`PROPOSALS`): `hoje` (nada), `jeitos` (cada lugar com o jeito do contra que ele ensina em toda leva, desde o nível 1),
`casca` (a casca e a esquiva dos monstrinhos 1,5 vez), `protegido` (o protegido a partir do nível 300, um a cada três).
"""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

from cardline import pet  # noqa: E402,F401
from cardline import petdefense  # noqa: E402

PROPOSALS = {
    "hoje": {},
    # o jeito de cada lugar desde o nível 1, em toda leva que pode ter jeito: o blindado (o contra do golpe), o esquivo (o contra
    # do golpe), o regenerando (o contra do tanque)
    "jeitos": {"mods": {"blindado": {"label": "blindado", "from": 1, "armor": .3}, "esquivo": {"label": "esquivo", "from": 1, "dodge": .2}}},
    "casca": {"monstros": 1.5},
    "protegido": {"protected": ((300, 3),)},
    # a mistura de cada lugar da v2 (`petskills.PLACE_MIX`: as Dunas para o golpe, o Abismo para o tanque, a Cidadela para o arcano)
    "mistura": {"lugar": True},
}


def install(name: str) -> None:
    spec = PROPOSALS[name]
    if "mods" in spec:
        petdefense.MODS.update(spec["mods"])
    if "monstros" in spec:
        k = spec["monstros"]
        for m in petdefense.MONSTERS.values():
            for field, top in (("armor", .7), ("dodge", .5)):
                if m.get(field):
                    m[field] = min(top, m[field] * k)
    if "protected" in spec:
        petdefense.PROTECTED = spec["protected"]
    if spec.get("lugar"):
        from cardline import petskills
        petskills.LIVE.add("lugar")


def main() -> None:
    name, script, *rest = sys.argv[1:]
    install(name)
    target = {"geracoes": "bichinho_geracoes.py", "identidade": "bichinho_identidade.py", "talentos": "bichinho_talentos_v2.py"}[script]
    sys.argv = [target] + rest
    runpy.run_path(str(HERE / target), run_name="__main__")


if __name__ == "__main__":
    main()
