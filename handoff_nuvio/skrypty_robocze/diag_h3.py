import json,re,sys,os
R='/home/user/catchup-test/results/v2_2026-12-06/'
P='/home/user/catchup-test/prototype/'
d=json.load(open(R+sys.argv[1]))
v1dir,v2dir=sys.argv[2],sys.argv[3]
def tag(ch,epg): return re.sub(r"[^\w-]+","_",ch).strip("_")+"_"+epg.replace("-","").replace(" ","_").replace(":","")+"Z"
from collections import Counter
C=Counter()
rows=[]
for p in d['programs']:
    ch,epg=p['key'].split('|')
    t=tag(ch,epg)
    a,b=p['v1_6'],p['v2_6']
    if a['strict']==b['strict'] and a['harm']==b['harm'] and abs((a['land'] or 0)-(b['land'] or 0))<0.6: continue
    w1=json.load(open(P+v1dir+'/'+t+'/wyniki.json'))['variants']['warm/ncc/mainbest']
    w2=json.load(open(P+v2dir+'/'+t+'/wyniki_v2.json'))['variants']['par6']
    sb1,sb2=w1.get('seg_b'),w2.get('seg_b')
    if sb1==sb2 and sb1 is not None: cause='to samo przejście, inne lądowanie'
    elif sb2 is None and sb1 is not None: cause='v2 bez przejścia'
    elif sb1 is None and sb2 is not None: cause='v2 nowe przejście'
    else: cause='inne przejście'
    better = (b['strict'] and not a['strict']) or (a['harm'] and not b['harm'])
    worse = (a['strict'] and not b['strict']) or (b['harm'] and not a['harm'])
    tagc='+' if better and not worse else '-' if worse and not better else '='
    C[(cause,tagc)]+=1
    bd1=w1.get('boundary') or {}; bd2=w2.get('boundary') or {}
    rows.append((tagc,cause,p['key'].replace('PL: ',''),p['g']['start'],a['land'],a['kind'],b['land'],b['kind'],b['conf'],p['profile'],
                 bd1.get('used'),bd1.get('why'),bd2.get('used'),bd2.get('why'),bd2.get('stage2_why')))
for r in sorted(rows): print(r)
print()
for k,v in sorted(C.items()): print(k,v)
