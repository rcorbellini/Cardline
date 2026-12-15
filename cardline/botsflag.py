"""O sinal "bots_pausados": o administrador pausa as contas sintéticas de teste (tanque, arcano e golpe) e o script
delas (`data/bots/laco/cuidar.py`) lê o estado em `GET /api/bots/estado` antes de jogar. Fica num arquivo pequeno em
`data/`, então sobrevive ao reinício e não pede mudança no esquema do banco. Sem o arquivo, os bots jogam."""
from __future__ import annotations

import json
import os
from pathlib import Path

NAME = "bots_pausados.json"


def _path(data_dir: Path) -> Path:
    return data_dir / NAME


def paused(data_dir: Path) -> bool:
    """Os bots estão pausados? Arquivo ausente ou ilegível conta como não pausado: o erro nunca para o jogo em silêncio."""
    try:
        return json.loads(_path(data_dir).read_text("utf-8")).get("bots_pausados") is True
    except (OSError, ValueError, AttributeError):
        return False


def set_paused(data_dir: Path, value: bool) -> bool:
    """Grava o sinal (por troca atômica, para a leitura do script nunca pegar o arquivo pela metade) e devolve o novo estado."""
    data_dir.mkdir(parents=True, exist_ok=True)
    tmp = _path(data_dir).with_suffix(".tmp")
    tmp.write_text(json.dumps({"bots_pausados": bool(value)}), "utf-8")
    os.replace(tmp, _path(data_dir))
    return bool(value)
