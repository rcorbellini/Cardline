"""A revisão do checklist do motor único (o dono, 10/12/2026: "vamos fazer o checklist e ir atacando; sempre ao final de cada
etapa revisamos novamente o checklist"). O checklist mora em `docs/bichinho-motor-unico.md`, seção 10.

Cada item mede um número contra a meta e diz se passou. Rode ao fim de cada etapa e copie a linha do dia para o checklist:

- `motor`: o lutador único contra os três de hoje (`bichinho_motores.py paralelo`): os campos que diferem. Meta: zero até a
  etapa 4, que muda uma regra por vez de propósito;
- `triangulo`: os três lados pela árvore de talentos (`arena_balance.tree_kit`: os pontos de cada nível gastos como os
  bichinhos de verdade, as escolhas únicas de cada caminho fechado), as mesmas forças, nos níveis 60, 120, 200 e 400 com os
  itens de cada faixa (`arena_balance.TREE_LEVELS`). Meta: o tanque vence o golpe, o golpe vence o arcano e o arcano vence o
  tanque, cada lado na faixa do nível (`TRIANGLE`): de 65% a 80% no 400, o fim do jogo com os talentos fechados (o dono,
  10/12/2026: "late game precisa ter essa meta de 65 a 80"), e mais larga antes, enquanto a build se forma. Até 10/12 a
  régua usava os kits de antes da árvore (`BUILD_KITS`, nível 60): 85%, 12% e 100%, um triângulo que nenhum bichinho vivo
  tem;
- `golpe`: o dano por segundo do golpe veloz em vezes o do golpe forte, na arena, com o kit do golpe pela árvore nos níveis
  60, 200 e 400 e os itens de cada faixa, e o forte contra o veloz no nível 30. Meta: de 0,9 a 1,1 vez, e de 35% a 65%;
- `atirador`: quem treina destreza contra cada outro jeito de treinar, no nível 30. Meta: de 35% a 65% (a de todos os
  jeitos de treinar, `arena_balance.py`);
- `escolhas`: as escolhas únicas que dominavam em 10/12/2026, no nível 60, o resto igual. Meta: de 35% a 65%;
- `vida`: quanto dura uma vida na arena contínua (o ciclo de verdade, `arena_balance.py ritmo`, a vida de hoje). Meta: de 20
  a 30 s;
- `chefoes` (só pedindo; leva minutos): os alvos de cada chefão (`bichinho_chefoes_habilidades.py --conferir`);
- `talentos` (só pedindo; a revisão dos talentos em conjunto, o pedido do dono de 10/12/2026): cada talento como o primeiro a
  fechar o caminho no kit do arquétipo dele, e o quanto o arquétipo vence os outros dois em cada faixa; ao lado, quantos
  bichinhos vivos têm o talento (algum grau, e no grau V). O talento que vence muito mais que os outros do mesmo galho domina;
  o que vence menos e ninguém escolhe é a armadilha;
- `sem` (só pedindo): o galho inteiro no nível 400 sem cada talento, um por vez: o quanto cada um pesa no fim do jogo.

O bichinho de verdade aparece pelo número, nunca pelo nome do dono; o banco é só lido (`mode=ro`).

    uv run python scripts/bichinho_checklist.py                # tudo, menos os chefões
    uv run python scripts/bichinho_checklist.py triangulo golpe
    uv run python scripts/bichinho_checklist.py chefoes
    uv run python scripts/bichinho_checklist.py talentos
    uv run python scripts/bichinho_checklist.py triangulo --mexe espinhos.thorns=0.10   # o depois de uma proposta
    uv run python scripts/bichinho_checklist.py triangulo --mexe ponta_lanca.pierce=0.3 --unico golpe=oculos_grifo \
        --ordem golpe=firme,ponta_lanca,duplo,letal,certeiro,sangria,impeto,aguia,ritmo_caca,talho_rapido

Com `--mexe TALENTO.CAMPO=VALOR` (pode repetir), o efeito do talento muda só nesta rodada (`petpower.TALENTS`, o grau I; os
outros graus seguem os pesos da árvore): é o antes e o depois de cada proposta da revisão dos talentos, com a mesma régua.
Com `--ordem GALHO=t1,t2,...`, o galho gasta os pontos nessa ordem; com `--unico GALHO=CHAVE`, o arquétipo veste o lendário
único nas faixas de lendários (o nível 200 e o 400). O triângulo e os talentos medem nos seis elementos (`--elemento todos`,
o padrão: os dois lados do mesmo elemento, a média e cada um na linha de baixo; `--elemento mare` mede só a maré, a régua de
até 11/12/2026, que escondia o arcano fraco contra o tanque nos outros cinco). Com `--espinhos-faixas "12,1;16,3;20,12"`, os espinhos da arena passam pelas faixas (`petpower.band`: até cada topo, em
pontos, quanto bruto custa cada ponto), a proposta do tanque de 10/12/2026 (a seção 11 do documento).
"""

from __future__ import annotations

import argparse
import contextlib
import io
import re
import sqlite3
import statistics
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import arena_balance as AB  # noqa: E402
import bichinho_curvas as C  # noqa: E402
import bichinho_motores as MO  # noqa: E402

from cardline import pet, petgear, petpower, pettalents  # noqa: E402

DB = Path.home() / "cardline" / "data" / "cardline.db"
SIDES = (("tanque", "golpe"), ("golpe", "arcano"), ("arcano", "tanque"))  # quem deve vencer quem
BRANCHES = list(pettalents.BRANCHES)  # --galho: só um galho nas partes `talentos` e `sem`
# a meta do triângulo por nível: de 65% a 80% no fim (o dono, 10/12/2026: "a meta pode ter valores diferentes ao longo da
# jornada, mas late game precisa ter essa meta de 65 a 80; hoje o late game é por volta do 400, quando já fechou os
# talentos"). Antes, mais larga: no 60 a build tem um talento fechado, e o lado certo só precisa ganhar mais que perder.
# É a média de cada lado, não a faixa de cada combinação (o dono, 11/12/2026: "não vai ser sempre 60-80%, não tem como ser
# flat"); a regra dura, nenhuma combinação dominante, mede a `bichinho_matriz.py dominantes`
TRIANGLE = {60: (.50, .85), 120: (.55, .85), 200: (.60, .85), 400: (.65, .80)}
EVEN, PARITY, LIFE = (.35, .65), (.9, 1.1), (20.0, 30.0)
DOMINANT = (("montanha", "dragao"), ("montanha", "oraculo"), ("lua", "sol"), ("lua", "estrela"), ("ampulheta", "fenix"))
OTHERS = ("equilibrado", "forte", "veloz", "sabio", "tanque")
UNIQUE: dict[str, str] = {}  # --unico: o lendário único que o arquétipo veste (`petunique.UNIQUES`)
LEVELS: list[int] = []  # --niveis: só estas faixas no triângulo e na parte `talentos`
# --elemento: o elemento dos dois lados (o arcano gasta os pontos que sobram no talento dele). O padrão, "todos", mede nos seis
# e dá a média, com as lutas divididas entre eles: até 11/12/2026 a régua era só a maré, o melhor elemento do arcano na arena
# (no 400, o arcano vencia o tanque em 79% na maré e em 32% na rocha; a média, 50%)
ELEMENTS: list[str] = []


def row(item: str, value: str, goal: str, ok: bool | None) -> None:
    mark = "—" if ok is None else "ok" if ok else "FORA"
    print(f"{item:52} {value:>16}   meta {goal:18} {mark}")


def inside(x: float, span: tuple[float, float]) -> bool:
    return span[0] <= x <= span[1]


def part_motor(pool, n) -> None:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        MO.cmd_paralelo(con, time.time(), argparse.Namespace(pet=None))
    text = out.getvalue()
    bad = 0 if "diferença zero" in text else int(re.search(r"(\d+) campos diferem", text).group(1))
    pets = re.search(r"(\d+) bichinhos", text).group(1)
    row(f"o lutador único contra os três ({pets} bichinhos)", f"{bad} campos", "0 (até a etapa 4)", bad == 0)


def sides(pool, n, x: str, y: str, level: int, gear: tuple, first: str | None = None, skip: tuple = ()) -> list[float]:
    """Quanto `x` (com `first` fechando primeiro, sem os talentos de `skip`) vence `y`, pela árvore, no nível e com os itens da
    faixa (e o lendário único de `--unico`, nas faixas de lendários), em cada elemento de `--elemento` (os dois lados do
    mesmo; as `n` lutas divididas entre eles). "elemento" em `first` ou em `skip` é o talento do elemento de cada rodada. Cada
    elemento tem as sementes dele: com as mesmas, os seis sorteiam igual e a média tem o ruído de um só."""
    each = max(2, round(n / len(ELEMENTS) / 2) * 2)
    out = []
    for index, element in enumerate(ELEMENTS):
        own = AB.ELEMENT_TALENT.get(element)
        key = own if first == "elemento" else first
        if first == "elemento" and not key:
            continue
        drop = tuple(own if k == "elemento" else k for k in skip)
        seed = 1 + 100 * index if len(ELEMENTS) > 1 else 1
        specs = [dict(level=level, gear=gear, seed=seed, **AB.tree_kit(x, level, key, drop, element)),
                 dict(level=level, gear=gear, seed=seed, **AB.tree_kit(y, level, element=element))]
        for spec, build in zip(specs, (x, y)):
            if build in UNIQUE and gear[1] == "lendario":
                spec["unique"] = UNIQUE[build]
        out.append(AB.battery(pool, specs, each)["win"])
    return out


def side(pool, n, x: str, y: str, level: int, gear: tuple, first: str | None = None, skip: tuple = ()) -> float:
    """A média de `sides` nos elementos."""
    return statistics.mean(sides(pool, n, x, y, level, gear, first, skip))


def order(build: str) -> tuple:
    """Os talentos do galho na régua: com um elemento só, o talento dele no lugar de "elemento"."""
    return AB.tree_order(build, ELEMENTS[0]) if len(ELEMENTS) == 1 else AB.TREE_ORDER[build]


def part_triangulo(pool, n) -> None:
    for level, gear in [x for x in AB.TREE_LEVELS if not LEVELS or x[0] in LEVELS]:
        each = [sides(pool, n, x, y, level, gear) for x, y in SIDES]
        wins = [statistics.mean(w) for w in each]
        low, high = TRIANGLE[level]
        row(f"tanque>golpe · golpe>arcano · arcano>tanque (nv {level})", " · ".join(f"{w:.0%}" for w in wins),
            f"{low:.0%} a {high:.0%} cada", all(inside(w, TRIANGLE[level]) for w in wins))
        if len(ELEMENTS) > 1:
            print("   " + "; ".join(f"{el} " + "·".join(f"{w[k]:.0%}".rstrip("%") for w in each) for k, el in enumerate(ELEMENTS))
                  + f" (de {min(min(w) for w in each):.0%} a {max(max(w) for w in each):.0%})")


def part_golpe(pool, n) -> None:
    now = AB.NOW
    for lvl, gear in (AB.TREE_LEVELS[0], AB.TREE_LEVELS[2], AB.TREE_LEVELS[3]):
        dps = {}
        for name in ("golpe forte", "golpe veloz"):
            r, st, it = AB.make(7, level=lvl, build=C.KITS[name][1], gear=gear, **AB.tree_kit("golpe", lvl))
            dps[name] = C.arena(r, st, it, now)["dps"]
        k = dps["golpe veloz"] / dps["golpe forte"]
        row(f"o dano do golpe veloz ÷ o do forte (nível {lvl})", f"{k:.2f}", "0,9 a 1,1", inside(k, PARITY))
    r = AB.battery(pool, [{"build": "forte"}, {"build": "veloz"}], n)
    row("o forte contra o veloz (nível 30)", f"{r['win']:.0%}", "35% a 65%", inside(r["win"], EVEN))


def part_atirador(pool, n) -> None:
    for other in OTHERS:
        r = AB.battery(pool, [{"build": "atirador"}, {"build": other}], n)
        row(f"o atirador contra o {other} (nível 30)", f"{r['win']:.0%}", "35% a 65%", inside(r["win"], EVEN))


def part_escolhas(pool, n) -> None:
    for x, y in DOMINANT:
        r = AB.battery(pool, [dict(level=60, paths=(x,)), dict(level=60, paths=(y,))], n)
        row(f"a escolha {x} contra {y} (nível 60)", f"{r['win']:.0%}", "35% a 65%", inside(r["win"], EVEN))


def part_vida(pool, n) -> None:
    kits = (("brasa", "tanque"), ("mare", "golpe"), ("raio", "arcano"), ("folha", "golpe"))
    groups = {"4 do nível 30": dict(level=30), "4 do nível 60, itens 280 épicos": dict(level=60, gear=(280, "epico")),
              "4 do nível 120, itens 900 épicos": dict(level=120, gear=(900, "epico"))}
    for label, base in groups.items():
        specs = [dict(base, element=e, **AB.BUILD_KITS[b]) for e, b in kits]
        out = list(pool.map(AB._pace, [(specs, k, 1.0) for k in range(max(8, n // 4))]))
        lives = [x["life"] for x in out if x["life"]]
        life = statistics.median(lives) if lives else 0.0
        row(f"uma vida na arena ({label})", f"{life:.1f} s", "20 a 30 s", inside(life, LIFE))


def part_chefoes(pool, n) -> None:
    out = subprocess.run([sys.executable, str(HERE / "bichinho_chefoes_habilidades.py"), "--conferir"], capture_output=True, text=True)
    m = re.search(r"No total: (\d+) de (\d+) alvos", out.stdout)
    if not m:
        row("os alvos dos chefões", "sem resposta", "todos", False)
        print(out.stdout[-800:], out.stderr[-800:])
        return
    ok, total = int(m.group(1)), int(m.group(2))
    row("os alvos dos chefões", f"{ok} de {total}", "todos", ok == total)
    for line in out.stdout.splitlines():
        if line.startswith("## ") and not re.search(r": (\d+) de \1$", line):
            print(f"   {line[3:]}")


def picks() -> dict[str, tuple[int, int]]:
    """Quantos bichinhos vivos (os ativos e os da reserva) têm cada talento: em algum grau, e no grau V."""
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    out: dict[str, list[int]] = {}
    for r in con.execute("SELECT * FROM pets WHERE retired_at IS NULL").fetchall():
        st = pet._open(r, now)
        if st["dead"]:
            continue
        for key in set(st.get("talents") or ()):
            got = out.setdefault(key, [0, 0])
            got[0] += 1
            got[1] += (st.get("talents") or []).count(key) >= 5
    return {k: tuple(v) for k, v in out.items()}


def part_talentos(pool, n) -> None:
    have = picks()
    levels = [x for x in AB.TREE_LEVELS if x[0] in LEVELS] or (AB.TREE_LEVELS[0], AB.TREE_LEVELS[1], AB.TREE_LEVELS[3])
    print("\n== os talentos, um por vez como o primeiro a fechar o caminho (o resto do kit na ordem de `TREE_ORDER`): o quanto o")
    print("   arquétipo vence cada um dos outros dois, em cada faixa; \"quem tem\": os bichinhos vivos com o talento (no grau V)")
    for build in BRANCHES:
        foes = [b for b in pettalents.BRANCHES if b != build]
        head = " ".join(f"{'nv ' + str(lv):>13}" for lv, _ in levels)
        print(f"\n-- {build}: contra {foes[0]} / {foes[1]}")
        print(f"{'talento':16} {'quem tem':>8} {head}")
        for key in order(build):
            cells = []
            for level, gear in levels:
                a, b = (side(pool, n, build, foe, level, gear, key) for foe in foes)
                cells.append(f"{a:5.0%} / {b:4.0%}")
            got = have.get(key, (0, 0)) if key != "elemento" else tuple(map(sum, zip(*(have.get(k, (0, 0)) for k in AB.ELEMENT_TALENT.values()))))
            print(f"{key:16} {got[0]:4} ({got[1]}) " + " ".join(f"{c:>13}" for c in cells))


def part_sem(pool, n) -> None:
    """O galho inteiro (o nível 400, o fim do jogo) sem cada talento: o quanto cada um pesa contra os outros dois arquétipos."""
    level, gear = AB.TREE_LEVELS[3]
    print(f"\n== o galho inteiro no nível {level} sem cada talento (os pontos dele ficam sem gastar): o quanto o arquétipo vence")
    for build in BRANCHES:
        foes = [b for b in pettalents.BRANCHES if b != build]
        print(f"\n-- {build}: contra {foes[0]} / {foes[1]}")
        for key in (None,) + order(build):
            a, b = (side(pool, n, build, foe, level, gear, skip=(key,) if key else ()) for foe in foes)
            print(f"{'(o galho inteiro)' if key is None else 'sem ' + key:24} {a:5.0%} / {b:4.0%}")


PARTS = {"motor": part_motor, "triangulo": part_triangulo, "golpe": part_golpe, "atirador": part_atirador,
         "escolhas": part_escolhas, "vida": part_vida, "chefoes": part_chefoes,
         "talentos": part_talentos, "sem": part_sem}


def tweak(changes: list[str], thorn_bands: str | None = None, orders: list[str] = ()) -> None:
    """Aplica `--mexe` (em cada processo da bateria): `espinhos.thorns=0.10` muda o efeito do grau I do talento, e o valor
    `-` tira o efeito (`firme.disrupt=-`). `--ordem golpe=firme,duplo,...`: a ordem em que o galho gasta os pontos
    (`arena_balance.TREE_ORDER`). E `--espinhos-faixas`: os espinhos do lutador da arena pelas faixas."""
    for change in changes:
        key, _, rest = change.partition(".")
        field, _, value = rest.partition("=")
        if value == "-":
            petpower.TALENTS[key]["mod"].pop(field, None)
        else:
            petpower.TALENTS[key]["mod"][field] = float(value)
    for order in orders:
        build, _, keys = order.partition("=")
        AB.TREE_ORDER[build] = tuple(keys.split(","))
    from cardline import petfighter
    if thorn_bands and not getattr(petfighter.as_arena, "banded", False):  # uma vez só (o processo herda o do pai)
        bands = tuple(tuple(float(x) for x in b.split(",")) for b in thorn_bands.split(";"))
        plain = petfighter.as_arena  # a ficha da arena do lutador único

        def banded(*args, **kw):
            out = plain(*args, **kw)
            return out | {"thorns": petpower.band(out["thorns"], bands)}
        banded.banded = True
        petfighter.as_arena = banded


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("parts", nargs="*", default=[k for k in PARTS if k not in ("chefoes", "talentos", "sem")])
    p.add_argument("--lutas", type=int, default=40, help="as lutas de cada par (metade com os papéis trocados)")
    p.add_argument("--procs", type=int, default=8)
    p.add_argument("--mexe", action="append", default=[], help="TALENTO.CAMPO=VALOR: o efeito do talento só nesta rodada")
    p.add_argument("--galho", choices=pettalents.BRANCHES, help="só este galho nas partes `talentos` e `sem`")
    p.add_argument("--ordem", action="append", default=[], help="GALHO=t1,t2,...: a ordem em que o galho gasta os pontos, só nesta rodada")
    p.add_argument("--unico", action="append", default=[], help="GALHO=CHAVE: o arquétipo veste o lendário único (nas faixas de lendários)")
    p.add_argument("--niveis", help="só estas faixas no triângulo e na parte `talentos`, separadas por vírgula (200,400)")
    p.add_argument("--elemento", choices=sorted(AB.ELEMENT_TALENT) + ["todos"], default="todos",
                   help="o elemento dos dois lados; todos (o padrão): a média dos seis, com as lutas divididas")
    p.add_argument("--espinhos-faixas", help='os espinhos da arena pelas faixas, "topo,custo;topo,custo" (a proposta do tanque)')
    a = p.parse_args()
    if a.galho:
        BRANCHES[:] = [a.galho]
    tweak(a.mexe, a.espinhos_faixas, a.ordem)
    UNIQUE.update(x.split("=", 1) for x in a.unico)
    LEVELS.extend(int(x) for x in (a.niveis or "").split(",") if x)
    ELEMENTS[:] = list(AB.ELEMENT_TALENT) if a.elemento == "todos" else [a.elemento]
    print(f"== a revisão do checklist do motor único ({time.strftime('%d/%m/%Y %H:%M')}, {a.lutas} lutas por par)"
          + (f", com {', '.join(a.mexe)}" if a.mexe else "") + (f", espinhos pelas faixas {a.espinhos_faixas}" if a.espinhos_faixas else "")
          + (f", na ordem {'; '.join(a.ordem)}" if a.ordem else "") + (f", vestindo {'; '.join(a.unico)}" if a.unico else ""))
    with ProcessPoolExecutor(a.procs, initializer=tweak, initargs=(a.mexe, a.espinhos_faixas, a.ordem)) as pool:
        for part in a.parts:
            PARTS[part](pool, a.lutas)


if __name__ == "__main__":
    main()
