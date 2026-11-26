"""Cenários de cerco em memória; apenas SELECT no banco. Não simula varredura real."""
import copy
import itertools
import sqlite3
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cardline import pet, petdefense, petgear

NOW = time.time()
PLACE = 'praca'
BOSS = petdefense.BOSSES[PLACE]
AFF = {'keys': []}
con = sqlite3.connect('file:data/cardline.db?mode=ro', uri=True)
con.row_factory = sqlite3.Row
pool = []
for row in con.execute(f'SELECT * FROM pets WHERE {pet.LIVE}'):
    state = pet._open(row, NOW)
    if state.get('dead') or row['place'] in (None, 'rancho'):
        continue
    level = pet.level_of(state.get('xp', 0))
    if level < 30:
        continue
    state = copy.deepcopy(state)
    state['sleep_until'] = 0
    state.pop('trip', None)
    state['stats'] = {k: max(1, round(v * 60 / level)) for k, v in state['stats'].items()}
    items = [dict(i) for i in petgear.worn(con, row['id'])]
    items = [dict(i, level=300) if i['kind'] != petgear.RELIC else i for i in items]
    fighter = petdefense.fighter(row, state, items, NOW, True, PLACE, 'pvm')
    pool.append((level, row['id'], fighter))
pool.sort(reverse=True)
if len(pool) < 6:
    raise RuntimeError(f'São necessários seis ativos; encontrados {len(pool)}')
pool = pool[:6]

def felt(result, phase, own=False):
    obj = result['own'] if own else {'combo': result['combo_dmg'], 'by': result['combo_by'], 'solo': result['solo_dmg']}
    return petdefense.boss_felt(BOSS, phase, AFF, obj['combo'], obj['by'] or None, obj['solo'])

cache = {}
def damage(group, phase):
    key = (tuple(group), phase)
    if key not in cache:
        vals = []
        for owner in group:
            order = [owner] + [i for i in group if i != owner][:petdefense.HELPERS]
            fighters = [dict(pool[i][2], owner=j == 0) for j, i in enumerate(order)]
            event = {'skill': BOSS['skill'], 'key': BOSS['key'], 'phase': phase, 'element': BOSS.get('element')}
            res = petdefense.simulate(PLACE, 1, fighters, event=event, siege=True)
            vals.append((felt(res, phase), felt(res, phase, True)))
        cache[key] = vals
    return cache[key]

solo = [damage((i,), 1)[0][1] for i in range(6)]
unit = statistics.median(solo)
hp0 = 50 * unit
print('Níveis e IDs:', [(lv, ident) for lv, ident, _ in pool])
print('solo/mediana:', [round(d/unit, 3) for d in solo])
print(f'mediana={unit:.4e}; vida de ensaio=50×mediana={hp0:.4e}')

def battle(ids, arrival, duty, mode):
    hp = hp0
    cumulative = {i: 0.0 for i in ids}
    for tick in range(1, 109):
        active = tuple(i for i in ids if tick * 100 >= arrival[i] and (duty == 1 or (tick - 1) % 2 == 0))
        if not active:
            continue
        phase = 1 if hp/hp0 > 2/3 else 2 if hp/hp0 > 1/3 else 3
        vals = damage(active, phase)
        for i, pair in zip(active, vals):
            dealt = pair[mode]
            cumulative[i] += dealt
            hp = max(0.0, hp - dealt)
        if hp <= 0:
            return tick * 100 / 60, 0.0, cumulative
    return None, hp / hp0, cumulative

for ids in ((0,), (3,), (5,), (0, 3), (3, 5), (0, 1, 2), (3, 4, 5), tuple(range(6))):
    for scenario in ('todos', 'metade', 'atraso'):
        arrival = {i: (1800 if scenario == 'atraso' and j else 0) for j, i in enumerate(ids)}
        duty = .5 if scenario == 'metade' else 1
        out = []
        for mode in (0, 1):
            end, remain, cumulative = battle(ids, arrival, duty, mode)
            out.append(f'{end:.1f}min' if end is not None else f'sobra {remain:.0%}')
        print(f'{tuple(pool[i][0] for i in ids)} {scenario:6s}: time={out[0]}, partes={out[1]}')
print('Modelo: Praça, fase dinâmica, sem afixos, intervalos regulares, visibilidade universal e ajudantes escolhidos por ordem fixa; partes de simulações por dono não conservam combos necessariamente.')
