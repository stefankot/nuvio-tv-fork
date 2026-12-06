#!/usr/bin/env python3
"""Pamięć przesunięcia M per kanał (sekcja 4.4 PROMPT.md), holdout 2: dla każdego programu M = mediana
prawdziwych startów POZOSTAŁYCH programów tego kanału (z reklamami, start w oknie), planer odtworzony bez
sieci z M = 0 i z tym M (6 naraz, cięcie TS). Porównuje rundy, próbki i czas. Użycie: m_channel_loo.py"""
import json,os,collections,statistics as st,sys
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); sys.argv=['x']
import eval_holdout2 as e
os.chdir(HERE)
gt=json.load(open('ground_truth_holdout2.json'))
by=collections.defaultdict(dict)
for k,g in gt.items():
    if g.get('expect')!='samo P' and -120<=g['start']<=480: by[k.split('|')[0]][k]=g['start']
res=[]
for k,g in gt.items():
    ch,epg=k.split('|')
    f=os.path.join('out_holdout2',e.tag(ch,epg),'wyniki.json')
    if not os.path.exists(f): continue
    w=json.load(open(f)); v=w['variants']['warm/ncc/mainbest']
    others=[s for kk,s in by[ch].items() if kk!=k]
    if not others: continue
    M=st.median(others)
    s0,t0,pl0,_=e.replay_time(w,v,6,1.11,M=0.0)
    s1,t1,pl1,_=e.replay_time(w,v,6,1.11,M=M)
    b0,b1=pl0.result[0],pl1.result[0]
    res.append((k,M,pl0.rounds,pl1.rounds,b0==b1,pl0.result[1],pl1.result[1],t0,t1,len(pl0.asked),len(pl1.asked)))
same=[r for r in res if r[4] and r[5]==r[6]]
print('programów z M (LOO, z innych programów kanału w holdout 2):',len(res),'| ta sama granica i stan:',len(same))
print('rundy śr. M=0: %.2f  M=LOO: %.2f | próbki %.1f → %.1f'%(st.mean(r[2] for r in same),st.mean(r[3] for r in same),st.mean(r[9] for r in same),st.mean(r[10] for r in same)))
print('czas śr. M=0: %.2f s  M=LOO: %.2f s'%(st.mean(r[7] for r in same),st.mean(r[8] for r in same)))
print('zmienione wyniki:'); [print('  ',r[0],'M=%.0f'%r[1],r[5],'→',r[6],'granica ta sama' if r[4] else 'granica inna') for r in res if not (r[4] and r[5]==r[6])]
