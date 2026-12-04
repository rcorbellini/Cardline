"""Uma seta que chama a si mesma estoura a pilha a cada quadro da cena, e a cena para depois do chão."""
import re
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "cardline/web/app.js"


def test_no_arrow_calls_itself():
    # 04/12/2026: o `px` dos monstrinhos fora do traço novo chamava o próprio `px` (em vez do `petPx`). Com um blindado ou
    # um furioso na leva, cada quadro estourava a pilha, e a Praça ficava só com o chão no meio da luta
    loops = re.findall(r"const (\w+) = [^\n]*=> \1\(", APP.read_text())
    assert not loops, loops
