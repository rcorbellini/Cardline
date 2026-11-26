"""Calibra o evento periódico: varre lugares, pares de afixos e composições em memória.

Uso: uv run python scripts/bichinho_evento_dificuldade.py [--banco ARQUIVO] [--hora UNIX]
A vida e os pontos são unidades de ensaio por rodada de 100 s. Sem gravação no banco.
"""
import argparse
import itertools
import sqlite3
import statistics
import sys
import time
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cardline import pet, petdefense as defense, petgear, petlair


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--banco', default='data/cardline.db')
    parser.add_argument('--hora', type=float, default=time.time())
    parser.add_argument('--regra-atual', action='store_true', help='mede as vitórias com a referência e a vida do jogo')
    args = parser.parse_args()
    pool = []
    with sqlite3.connect(Path(args.banco).resolve().as_uri() + '?mode=ro', uri=True) as con:
        con.row_factory = sqlite3.Row
        for row in con.execute(f'SELECT * FROM pets WHERE {pet.LIVE}'):
            state = pet._open(row, args.hora)
            if state.get('dead') or row['place'] in (None, 'rancho'):
                continue
            gear = petgear.worn(con, row['id'])
            state['sleep_until'] = 0
            state.pop('trip', None)
            pool.append((row, state, gear))
    places = [p for p in defense.places() if p in defense.BOSSES and p not in defense.REGIONS]
    @lru_cache(None)
    def fighter(i, place):
        row, state, gear = pool[i]
        return defense.fighter(row, state, gear, args.hora, True, place, 'evento')

    @lru_cache(None)
    def own(place, group, phase, fury):
        spec = defense.BOSSES[place]
        event = dict(skill=spec['skill'], key=spec['key'], element=spec.get('element'), phase=phase, fury=fury)
        team = [dict(fighter(i, place), owner=(j == 0)) for j, i in enumerate(group)]
        return defense.simulate(place, 30, team, event=event, siege=True)['own']

    def hit(place, group, phase, fury, aff):
        raw = own(place, group, phase, fury)
        return defense.boss_felt(defense.BOSSES[place], phase, aff, raw['combo'], raw['by'], raw['solo'])

    solo = [statistics.median(hit(p, (i,), 1, False, {'keys': []}) for p in places) for i in range(len(pool))]
    order = sorted(range(len(pool)), key=solo.__getitem__, reverse=True)
    unit = defense.EVENT_REFERENCE if args.regra_atual else statistics.median(solo)
    print('Hora, referência, lugares:', args.hora, unit, places)
    for i in order:
        row, st, gear = pool[i]
        print('Perfil', row['id'], pet.level_of(st['xp']), len(gear), len(st.get('talents', [])), round(solo[i]/unit, 4))
    if len(order) < 4:
        raise ValueError('São necessários quatro perfis ativos.')
    # Três perfis fortes/intermediários e os dois últimos com equipamento.
    armed = [i for i in order if pool[i][2]]
    high, second, mid, weak, low = armed[0], armed[1], armed[len(armed)//2], armed[-2], armed[-1]
    groups = [(tag, (i,)) for tag, i in [('forte', high), ('segundo', second), ('meio', mid), ('fraco', weak), ('menor', low)]]
    groups += [('dois fracos', (weak, low)), ('forte+menor', (high, low)), ('dois fortes', (high, second)), ('trio', (mid, weak, low))]
    # Dez pares equiprováveis; o Imune sorteia um dos seis elementos.
    affixes = []
    for keys in itertools.combinations(sorted(petlair.AFFIXES), 2):
        elements = pet.WHEEL if 'imune' in keys else [None]
        for element in elements:
            affixes.append((dict(keys=keys, element=element), 1/len(elements)))
    curves = {}
    for label, group in groups:
        events = []
        for place in places:
            for aff, weight in affixes:
                phases = []
                for fury in (False, 'furioso' in aff['keys']):
                    values = []
                    for phase in (1, 2, 3):
                        rates = []
                        for i in group:
                            own_group = (i,) + tuple(j for j in group if j != i)
                            raw = hit(place, own_group, phase, fury, aff)
                            rates.append(raw / unit)
                        values.append(rates)
                    phases.append(values)
                events.append((phases, weight))
        curves[label] = events
    def scores(label, exponent, hp, delay=0):
        wins, total, times = 0, 0, []
        for idx, (phases, weight) in enumerate(curves[label]):
            health = hp
            for tick in range(1, 108):  # o fim da janela é exclusivo
                source = curves['fraco'][idx][0] if tick <= delay else phases
                phase = 0 if health > hp*2/3 else 1 if health > hp/3 else 2
                health -= sum(x ** exponent for x in source[int(tick >= 54)][phase])
                if health <= 0:
                    wins += weight
                    times.append((tick*100/60, weight))
                    break
            total += weight
        med = None
        if wins:
            cum = 0
            for val, w in sorted(times):
                cum += w
                if cum >= wins/2:
                    med = round(val)
                    break
        return (round(100*wins/total, 1), med)

    if args.regra_atual:
        for label in curves:
            print(label, scores(label, defense.EVENT_EXPONENT, defense.BOSS_HP))
        return
    # Escolhe HP para cerca de 25% de vitórias do melhor perfil, em presença integral.
    for exponent in (1, .35, .25, .23, .2):
        left, right = 0., 107 * max(max(sum(x**exponent for x in phase) for phase in half)
                                      for event, _ in curves['forte'] for half in event) + 1
        for _ in range(15):
            hp = (left + right)/2
            if scores('forte', exponent, hp)[0] > 25:
                left = hp
            else:
                right = hp
        print('Expoente, vida:', exponent, round(right, 2))
        for label in curves:
            print(label, scores(label, exponent, right))
        print('dois fracos, segundo chega 30 min depois', scores('dois fracos', exponent, right, delay=18))
        print('dois fracos, segundo chega 90 min depois', scores('dois fracos', exponent, right, delay=54))


if __name__ == '__main__':
    main()
