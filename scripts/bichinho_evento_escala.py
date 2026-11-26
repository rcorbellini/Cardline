"""Medição somente leitura: evento na Praça, itens reais e nível comum 300 hipotético."""
import copy
import sqlite3
import sys
import time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cardline import pet, petdefense, petgear

con = sqlite3.connect('file:data/cardline.db?mode=ro', uri=True)
con.row_factory = sqlite3.Row
now = time.time()
pool = []
for row in con.execute(f'SELECT * FROM pets WHERE {pet.LIVE}'):
    state = pet._open(row, now)
    if state.get('dead') or row['place'] in (None, 'rancho'):
        continue
    lv = pet.level_of(state.get('xp', 0))
    if lv < 30:
        continue
    state = copy.deepcopy(state)
    state['sleep_until'] = 0
    state.pop('trip', None)
    items = [dict(i) for i in petgear.worn(con, row['id'])]
    pool.append((row, state, lv, items))
pool.sort(key=lambda x: -x[2])
spec = petdefense.BOSSES['praca']
ev = dict(skill=spec['skill'], key=spec['key'], phase=1, element=spec.get('element'))
def run(team):
    res = petdefense.simulate('praca', 1, team, event=ev, siege=True)
    return petdefense.boss_felt(spec, 1, {'keys': []}, res['combo_dmg'], res['combo_by'], res['solo_dmg'])
print('pet nível itens reais: dano/rodada | itens todos no nível 300: dano/rodada')
sets = [[], [], []]
for row, state, lv, items in pool:
    current = petdefense.fighter(row, state, items, now, True, 'praca', 'pvm')
    normitems = [dict(i, level=300) if i['kind'] != petgear.RELIC else i for i in items]
    norm = petdefense.fighter(row, state, normitems, now, True, 'praca', 'pvm')
    sets[0].append(current); sets[1].append(norm)
    scaled = copy.deepcopy(state)
    scaled["stats"] = {k: max(1, round(v * 60 / lv)) for k, v in state["stats"].items()}
    both = petdefense.fighter(row, scaled, normitems, now, True, "praca", "pvm")
    sets[2].append(both)
    print(f"   stats ×60/{lv}, itens 300: {run([both]):.3e}")
    print(f"#{row['id']} {lv} {len(items)}: {run([current]):.3e} | {run([norm]):.3e}")
for n in (1,2,3):
    for label, fighters in zip(('real','itens 300','itens 300 + stats proporcionais 60'), sets):
        if len(fighters) < n: continue
        group = [dict(f, owner=(i==0)) for i, f in enumerate(fighters[:n])]
        d = run(group)
        print(f'{n} jogadores {label}: time {d:.3e}; vida=40 rodadas; contas debitando time: {40/n:.1f} rodadas ({40/n*100/60:.1f} min)')
print('Observação: cenários de vida supõem pico histórico igual ao dano deste time, sem fases/afixos e contas simultâneas.')
