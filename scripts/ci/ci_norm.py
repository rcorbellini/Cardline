"""O formato dos números das fotografias (`numeros.py`, `premios.py`): o mesmo JSON em toda máquina, com os de ponto
flutuante em 6 algarismos significativos."""

from __future__ import annotations

import dataclasses
import json
import math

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
