"""O relógio da defesa reserva a pausa, os dois bichinhos e a peça da Praça até a volta."""
import shutil
import subprocess
from pathlib import Path

import pytest


def test_square_intentions_follow_real_replay_and_complete_or_cancel_the_gesture():
    node = shutil.which("node")
    if not node:
        pytest.skip("O teste das intenções da praça usa Node.")
    js = Path(__file__).resolve().parents[1] / "cardline/web/petintent.js"
    subprocess.run([node, str(Path(__file__).with_suffix(".cjs")), str(js)], check=True)
