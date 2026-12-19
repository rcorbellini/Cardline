"""A fotografia dos números do jogo: o teste que pede a aprovação do dono quando o equilíbrio ou a economia mudam.

    uv run python scripts/ci/numeros.py              # confere a fotografia contra o código (o mesmo que o teste)
    uv run python scripts/ci/numeros.py --gravar     # grava a fotografia nova, depois de mudar um número de propósito

O pedido do dono (19/12/2026): mexer no balanceamento ou na economia de qualquer recurso desencadeia a aprovação dele.
O código fica livre; quem pede a aprovação é o teste. Três fotografias ficam em `tests/numeros/` (do dono, no CODEOWNERS):

- `balanceamento.json`: as constantes de número dos módulos da luta e da progressão (a força, os talentos, o lutador, a
  rede, a arena, a defesa, o covil, a Reunião e a Rainha, a luta ao vivo, a Noite, os únicos, o suporte, as sessões, a
  Grande Ruptura e as regras do `pet.py`);
- `economia.json`: as constantes do que entra e sai (o equipamento e o baú, a feira, os baús do lugar, o rancho, o legado,
  o berrante, as metas, a liga, o Monstrodex, o visual) e, nos outros módulos, as que têm nome de preço, custo ou prêmio;
- `fichas.json`: a ficha do lutador único (`petfighter.fighter`) das três builds da régua da arena (tanque, golpe e arcano,
  pela árvore de talentos, nas faixas de `arena_balance.TREE_LEVELS`), em cada perfil (a defesa, a arena, os chefões e o
  covil). Pega a mudança de fórmula, que não mexe em constante nenhuma.

Mudou um número ou uma fórmula: o teste `tests/numeros/test_numeros_do_jogo.py` quebra e diz o que mudou. Para passar, o
PR grava a fotografia nova, e o arquivo novo pede a aprovação do dono. Os números de ponto flutuante entram com 6
algarismos significativos, para uma conta reescrita na mesma ordem de grandeza não virar alarme.
"""

from __future__ import annotations

import argparse
import dataclasses
import importlib
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "tests" / "numeros"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

BALANCE_MODULES = ("pet", "petpower", "pettalents", "petfighter", "petbrain", "petarena", "petdefense", "petlair",
                   "petreunion", "petlive", "petnoite", "petunique", "petsupport", "petsessions", "petrupture",
                   "petrupture_live")
ECONOMY_MODULES = ("petgear", "petshop", "petchest", "petranch", "petlegacy", "petcall", "petgoals", "petleague", "petdex",
                   "petlook")
# nos módulos da luta, a constante com nome de dinheiro é da economia (o preço do remédio no `pet.py`, o prêmio do covil)
ECONOMY_NAME = re.compile(r"PRICE|COST|COIN|DUST|PRIZE|REWARD|PAY|LOOT|DROP|SELL|SHOP|CHEST|BOUNTY|FEE|GIFT|CRYSTAL|NECTAR"
                          r"|STONE|MONEY|SCRAP|POCKET|FRAGMENT|EGG")
SIG = 6


def _number(v) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, (int, float)):
        return True
    if isinstance(v, dict):
        return any(_number(x) for x in v.values()) or any(_number(k) for k in v)
    if isinstance(v, (list, tuple, set, frozenset)):
        return any(_number(x) for x in v)
    return False


def norm(v):
    """O valor num formato que o JSON guarda igual em toda máquina."""
    try:
        import numpy as np
        if isinstance(v, np.ndarray):
            v = v.tolist()
        elif isinstance(v, np.generic):
            v = v.item()
    except ImportError:  # pragma: no cover
        pass
    if dataclasses.is_dataclass(v) and not isinstance(v, type):
        v = dataclasses.asdict(v)
    if v is None or isinstance(v, (bool, str, int)):
        return v
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return str(v)
        return float(f"{v:.{SIG}g}")
    if isinstance(v, dict):
        return {str(k): norm(x) for k, x in v.items()}
    if isinstance(v, (set, frozenset)):
        return sorted((norm(x) for x in v), key=lambda x: json.dumps(x, sort_keys=True))
    if isinstance(v, (list, tuple)):
        return [norm(x) for x in v]
    raise TypeError(type(v).__name__)


def constants() -> tuple[dict, dict]:
    """As constantes de número de cada módulo: (o balanceamento, a economia), por "módulo.NOME"."""
    balance, economy = {}, {}
    for name in BALANCE_MODULES + ECONOMY_MODULES:
        module = importlib.import_module(f"cardline.{name}")
        for key, value in vars(module).items():
            if not key.isupper() or key.startswith("_") or not _number(value):
                continue
            try:
                value = norm(value)
            except TypeError:  # um objeto (uma classe, uma função num dicionário): não é número de equilíbrio
                continue
            target = economy if name in ECONOMY_MODULES or ECONOMY_NAME.search(key) else balance
            target[f"{name}.{key}"] = value
    return balance, economy


def sheets() -> dict:
    """A ficha do lutador das três builds da régua, em cada faixa de nível e em cada perfil."""
    import arena_balance as AB
    from cardline import petfighter

    out = {}
    for build in ("tanque", "golpe", "arcano"):
        for level, gear in AB.TREE_LEVELS:
            for seed, element in enumerate(("mare", "brasa", "rocha"), start=1):
                kit = AB.tree_kit(build, level, element=element)
                row, st, items = AB.make(seed, level=level, gear=gear, **kit)  # o kit traz o elemento
                for profile in sorted(petfighter.profiles()):
                    f = petfighter.fighter(row, st, items, AB.NOW, "praca", profile)
                    # só os números da ficha (o golpe, a vida, o ritmo...): o estado, a linha e o kit são a entrada, não a saída
                    numbers = {k: norm(v) for k, v in f.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
                    out[f"{build} · nível {level} · {element} · {profile}"] = numbers
    return out


def current() -> dict[str, dict]:
    balance, economy = constants()
    return {"balanceamento": balance, "economia": economy, "fichas": sheets()}


def stored(name: str) -> dict:
    path = FOLDER / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def dump(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def differences(before: dict, after: dict, limit: int = 40) -> list[str]:
    """As chaves que mudaram, entraram ou saíram, com o antes e o depois (cortados)."""
    def short(v) -> str:
        text = json.dumps(v, ensure_ascii=False, sort_keys=True)
        return text if len(text) <= 160 else text[:157] + "..."

    out = []
    for key in sorted(set(before) | set(after)):
        if key not in after:
            out.append(f"saiu {key}: {short(before[key])}")
        elif key not in before:
            out.append(f"entrou {key}: {short(after[key])}")
        elif before[key] != after[key]:
            if isinstance(before[key], dict) and isinstance(after[key], dict):
                inner = [k for k in sorted(set(before[key]) | set(after[key])) if before[key].get(k) != after[key].get(k)]
                parts = [f"{k} {short(before[key].get(k))} → {short(after[key].get(k))}" for k in inner[:6]]
                out.append(f"mudou {key}: " + "; ".join(parts) + (f" e mais {len(inner) - 6}" if len(inner) > 6 else ""))
            else:
                out.append(f"mudou {key}: {short(before[key])} → {short(after[key])}")
    return out[:limit] + ([f"e mais {len(out) - limit}"] if len(out) > limit else [])


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--gravar", action="store_true", help="grava a fotografia de agora em tests/numeros/")
    a = p.parse_args()
    now = current()
    if a.gravar:
        FOLDER.mkdir(parents=True, exist_ok=True)
        for name, data in now.items():
            (FOLDER / f"{name}.json").write_text(dump(data), encoding="utf-8")
            print(f"tests/numeros/{name}.json: {len(data)} entradas")
        return 0
    bad = 0
    for name, data in now.items():
        diff = differences(stored(name), data)
        print(f"{name}: {'igual à fotografia' if not diff else f'{len(diff)} diferenças'}")
        for line in diff:
            print(f"   {line}")
        bad += bool(diff)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
