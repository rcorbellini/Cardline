"""As listas do que existe no jogo: cada recurso e cada evento, tiradas do próprio código.

O pedido do dono (20/12/2026): "nenhum recurso novo pode ser criado sem autorização; nenhum evento novo pode ser criado sem
autorização". A trava é a mesma das outras fotografias: as listas ficam em `tests/numeros/recursos.json` e
`tests/numeros/eventos.json` (do dono, no CODEOWNERS). Recurso ou evento que entra, sai ou muda de nome muda a lista, o
teste quebra, e o PR que grava a lista nova espera a aprovação do dono.

**Os recursos** vêm de dois lugares:

- os catálogos: a sacola (`pet.ITEMS`), a conta (`petgear.MATS`), o fluxo (`petgear.FLOW`, `FLOW_MATS`), a mochila
  (`pet.RESOURCES`), o rancho (`petranch.ITEMS`), o visual (`petlook.LOOKS`), os únicos (`petunique.UNIQUES`), as poções
  e os berrantes da feira (`petshop.POTIONS`, `HORNS`) e os tipos de equipamento (`petgear.KINDS`);
- o código que dá e tira: toda chamada a `petgear.give`, `take` e `flow`, em qualquer módulo do `cardline`, com a chave
  lida da própria chamada (o texto, a constante que ela usa, ou o começo de um f-string, como `frag:*`), e todo item
  posto na sacola com a chave escrita (`state["items"]["acai"]`). Assim, o recurso que nasce fora dos catálogos também
  aparece.

**Os eventos** vêm de:

- os tipos que a agenda mostra (`petagenda.KINDS`), as sessões do painel (`petsessions.LABELS`), os tipos de baú
  (`petchest.KINDS`), as lutas ao vivo (os `"kind"` do `petlive` e o `petrupture_live.KINDS`) e os chefões de cada lugar
  (`petdefense.BOSSES`);
- os módulos que põem um chefão no campo (gravam em `pet_bosses`) e o que a varredura e a agenda do servidor rodam
  sozinhas (`pet._sweep` e o laço `agenda` do `server.py`, só as chamadas que recebem o banco);
- uma semana fixa do calendário (segunda, 07/12/2026, 00 h, sem sessões do painel): cada evento que o relógio marca, com
  o dia, a hora, o lugar e o chefão. Pega o evento novo de calendário e a mudança de dia, de hora ou de rodízio.
"""

from __future__ import annotations

import ast
import importlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CODE = ROOT / "cardline"
TZ = timezone(timedelta(hours=-3))
WEEK = 1_796_612_400.0  # segunda, 07/12/2026, 00 h no fuso do jogo (o mesmo ponto do `premios.py`)
DAYS = ("seg", "ter", "qua", "qui", "sex", "sáb", "dom")
MOVE = {"give": "dá", "take": "tira", "flow": "conta no fluxo"}


def _label(v) -> str:
    """O nome de um item de catálogo: o `label`, o primeiro texto de uma tupla, o próprio texto ou "sim"."""
    if isinstance(v, str):
        return v
    if isinstance(v, dict) and isinstance(v.get("label"), str):
        return v["label"]
    if isinstance(v, (tuple, list)) and v and isinstance(v[0], str):
        return v[0]
    return "sim"


def _modules() -> list[Path]:
    """Os módulos do `cardline` que falam do bichinho ou dos recursos (o `__main__` roda a linha de comando ao importar)."""
    return sorted(p for p in CODE.glob("*.py") if not p.stem.startswith("_")
                  and any(w in p.read_text(encoding="utf-8") for w in ("petgear", '"items"', "pet_bosses")))


def _resolve(node: ast.AST, mod) -> str | None:
    """A chave escrita numa chamada: o texto, a constante do módulo (`HORN_KEY`, `petshop.MOLDE`) ou o começo de um f-string."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        head = "".join(v.value for v in node.values[:1] if isinstance(v, ast.Constant) and isinstance(v.value, str))
        return f"{head}*" if head else None
    if isinstance(node, ast.Name):
        v = getattr(mod, node.id, None)
        return v if isinstance(v, str) else None
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        owner = getattr(mod, node.value.id, None)
        v = getattr(owner, node.attr, None) if owner is not None else None
        return v if isinstance(v, str) else None
    return None


def _scan() -> tuple[dict[str, set], set[str]]:
    """O código que mexe nos recursos: {chave: {"dá", "tira", ...}} das chamadas ao `petgear`, e as chaves da sacola."""
    moves: dict[str, set] = {}
    bag: set[str] = set()
    for path in _modules():
        mod = importlib.import_module(f"cardline.{path.stem}")
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                f = node.func
                name = (f.attr if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "petgear"
                        else f.id if isinstance(f, ast.Name) and path.stem == "petgear" else None)
                if name in MOVE and len(node.args) > 2:
                    key = _resolve(node.args[2], mod)
                    moves.setdefault(key or "(chave calculada)", set()).add(MOVE[name])
            elif (isinstance(node, ast.Subscript) and isinstance(node.value, ast.Subscript)
                  and isinstance(node.value.slice, ast.Constant) and node.value.slice.value == "items"):
                key = _resolve(node.slice, mod)
                if key:
                    bag.add(key)
    return moves, bag


def resources() -> dict[str, str]:
    """Cada recurso do jogo, por "onde · chave": o nome (nos catálogos) ou o que o código faz com ele."""
    from cardline import pet, petgear, petlook, petranch, petshop, petunique

    catalogs = {
        "sacola": pet.ITEMS, "conta": petgear.MATS, "fluxo": {**petgear.FLOW, **dict.fromkeys(petgear.FLOW_MATS, "sim")},
        "mochila": {k: label for k, label, *_ in pet.RESOURCES}, "rancho": petranch.ITEMS, "visual": petlook.LOOKS,
        "únicos": petunique.UNIQUES, "feira: poções": petshop.POTIONS, "feira: berrantes": petshop.HORNS,
        "equipamento": petgear.KINDS,
    }
    out = {f"{where} · {key}": _label(v) for where, cat in catalogs.items() for key, v in cat.items()}
    moves, bag = _scan()
    out |= {f"código: conta · {key}": " e ".join(sorted(how)) for key, how in moves.items()}
    out |= {f"código: sacola · {key}": "posto ou tirado na sacola" for key in bag}
    return dict(sorted(out.items()))


def _calls(fn: ast.FunctionDef, mod) -> set[str]:
    """As chamadas de uma função que recebem o banco (o primeiro parâmetro `con`): o que ela faz acontecer."""
    out = set()
    for node in ast.walk(fn):
        if not isinstance(node, ast.Call):
            continue
        f = node.func
        if isinstance(f, ast.Name):
            name, target = f.id, getattr(mod, f.id, None)
        elif isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name):
            owner = getattr(mod, f.value.id, None)
            name, target = f"{f.value.id}.{f.attr}", getattr(owner, f.attr, None) if owner is not None else None
        else:
            continue
        code = getattr(target, "__code__", None)
        if code is not None and code.co_varnames[:1] == ("con",) and (getattr(target, "__module__", "") or "").startswith("cardline"):
            out.add(name)
    return out


def _function(path: Path, name: str) -> ast.FunctionDef:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name)


def _when(ts: float) -> str:
    d = datetime.fromtimestamp(ts, TZ)
    return f"{d:%d/%m} {DAYS[d.weekday()]} {d:%H:%M}"  # a data primeiro: a lista fica na ordem do calendário


def week() -> dict[str, str]:
    """Uma semana fixa do calendário, sem sessões do painel: cada evento que o relógio marca, por "quando · tipo"."""
    from cardline import petagenda, petrupture, petsessions

    cache = list(petsessions._CACHE)
    petsessions._CACHE[:] = []  # só o calendário de sempre: as sessões do painel são da equipe, não do jogo
    try:
        items = petagenda.next_items(WEEK, petagenda.HORIZON, con=None)
    finally:
        petsessions._CACHE[:] = cache
    out = {}
    for it in items:
        start = datetime.fromisoformat(it["starts_at"]).timestamp()
        end = datetime.fromisoformat(it["ends_at"]).timestamp()
        bosses = ", ".join(b["label"] + (f" ({b['role']})" if b.get("role") else "") for b in it.get("bosses", []))
        out[f"semana · {_when(start)} · {it['kind_label']}"] = (f"até {_when(end)} · {it['place_label']}"
                                                                 + (f" · {bosses}" if bosses else ""))
    start = petrupture._weekly(WEEK)
    while start < WEEK + petagenda.HORIZON:
        out[f"semana · {_when(start)} · {petrupture.LABEL}"] = f"até {_when(start + petrupture.STAY)} · cinco regiões"
        start = petrupture._weekly(start + petrupture.STAY)
    return out


def events() -> dict[str, str]:
    """Cada evento do jogo, por "onde · chave": os tipos, os chefões, quem põe chefão no campo, o que roda sozinho e a semana."""
    from cardline import (
        pet,
        petagenda,
        petchest,
        petdefense,
        petrupture_live,
        petsessions,
    )

    out = {f"agenda · {k}": v for k, v in petagenda.KINDS.items()}
    out |= {f"sessão do painel · {k}": v for k, v in petsessions.LABELS.items()}
    out |= {f"baú · {k}": "sim" for k in petchest.KINDS}
    live = {n.values[i].value for n in ast.walk(ast.parse((CODE / "petlive.py").read_text(encoding="utf-8")))
            if isinstance(n, ast.Dict) for i, k in enumerate(n.keys)
            if isinstance(k, ast.Constant) and k.value == "kind" and isinstance(n.values[i], ast.Constant)}
    out |= {f"luta ao vivo · {k}": "sim" for k in sorted(live | set(petrupture_live.KINDS))}
    out |= {f"chefão do lugar · {place}": f"{b['label']} ({b['key']})" for place, b in petdefense.BOSSES.items()}
    out["chefão do lugar · rainha"] = petdefense.QUEEN_LABEL
    for path in _modules():
        text = path.read_text(encoding="utf-8")
        if "INTO pet_bosses" in text:
            out[f"põe chefão no campo · {path.stem}"] = "grava em pet_bosses"
    for name in sorted(_calls(_function(CODE / "pet.py", "_sweep"), pet)):
        out[f"a varredura roda · {name}"] = "sim"
    server = importlib.import_module("cardline.server")
    for name in sorted(_calls(_function(CODE / "server.py", "agenda"), server)):
        out[f"a agenda do servidor roda · {name}"] = "sim"
    return dict(sorted((out | week()).items()))
