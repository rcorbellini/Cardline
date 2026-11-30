"""A garra do poder na defesa: o quanto cada bichinho solta o poder hoje (a cada `7 − inteligência ÷ 150` golpes, com o piso
de 2) e com a garra pela razão (a inteligência sobre a média das seis forças, sem piso), com e sem a contrapartida da
velocidade (a garra por golpe cai com o ritmo acima do médio do nível). Mostra o muro de cada um (`bichinho_muro.wall`).
Lê o banco só para ler; a regra nova vive só aqui, em memória.

    uv run python scripts/bichinho_garra.py
"""
import sqlite3
import sys
import time
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from pathlib import Path
from cardline import pet, petdefense, petgear, petpower
src=Path(petdefense.__file__).read_text()
def swap(o,n):
    global src
    assert src.count(o)==1, o
    src=src.replace(o,n)
swap('            hits[i] += 1\n            if hits[i] % f["every"] == 0:  # o poder; quem está pela metade e alcança, solta junto\n                group = [i]\n',
     '            hits[i] += min(1.0, (f["garra_ref"] / f["rate"]) ** GARRA_D) if GARRA_D is not None else 1\n'
     '            if (hits[i] >= f["every"]) if GARRA_D is not None else (hits[i] % f["every"] == 0):\n'
     '                group = [i]\n'
     '                if GARRA_D is not None:\n'
     '                    hits[i] = 0\n')
exec(compile(src, petdefense.__file__, "exec"), petdefense.__dict__)
petdefense.GARRA_D=None
import bichinho_muro as M
import arena_tetos as T
orig=petdefense.fighter
def ratio(row, state, items, now, owner, place, ctx=None):
    f=orig(row,state,items,now,owner,place,ctx)
    k=petdefense.kit(row,state,items,now,place,ctx); s,m=k["stats"],k["m"]
    sig=sum(s.values())/6
    mind=pet.mind(row,state,now) if f["awake"] else {"mods":{}}
    steps=max(0,-m["every"]+round(mind["mods"].get("power",0.0)))
    f["every"]=7*((sig+50)/(s["inteligencia"]+50))*.85**steps
    f["garra_ref"]=.8*(1+sig/300)
    return f
def runs(label,row,st,it,now,place):
    out=[]
    for mode,g in (("hoje",None),("razão",0.0),("razão+vel",.7)):
        petdefense.fighter = orig if mode=="hoje" else ratio
        petdefense.GARRA_D=g
        f=M.fighter(row,st,it,now,place)
        gain=1.0 if g is None else min(1.0,(f["garra_ref"]/f["rate"])**g)
        hits=min(f["rate"],5.0)
        out.append(f"{mode}: poder a cada {f['every']:.1f} garra, {hits*gain/f['every']*60:4.0f}/min, muro {M.wall(place,f)}")
    petdefense.fighter=orig; petdefense.GARRA_D=None
    print(f"{label:24} "+" | ".join(out))
con = sqlite3.connect("file:data/cardline.db?mode=ro", uri=True); con.row_factory = sqlite3.Row
now=time.time()
for uid in (1,68,69,70):
    row=con.execute(f"SELECT * FROM pets WHERE user_id=? AND {pet.LIVE}",(uid,)).fetchone()
    st=pet._open(row,now); place=st["place"] if st["place"] in petdefense.OF else "praca"
    runs(f"conta {uid} ({pet.level_of(st['xp'])})",row,st,petgear.worn(con,row["id"]),now,place)
for b in ("golpe","tanque","arcano","alcance","veloz"):
    row,st,it=T.build(b,300,2000.0)
    runs(f"{b} sintético (300)",row,st,it,T.AB.NOW,"praca")
