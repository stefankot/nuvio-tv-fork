#!/bin/bash
# następny program do oznaczenia: przetworzony przez detektor (log z „══”), bez etykiety; render przeglądu
cd /home/user/catchup-test/prototype
python3 -I - "$@" <<'PY'
import json,os,re,subprocess,sys
sel=json.load(open('holdout2_selection.json'))
gt=json.load(open('ground_truth_holdout2.json')) if os.path.exists('ground_truth_holdout2.json') else {}
skip=set(sys.argv[1:])
for p in sel:
    key=p['channel']+'|'+p['epg_start_utc']
    if key in gt or key in skip: continue
    tag=re.sub(r"[^\w-]+","_",p['channel']).strip("_")+"_"+p['epg_start_utc'].replace("-","").replace(" ","_").replace(":","")+"Z"
    log='out_holdout2/logs/'+tag+'.log'
    if not os.path.exists(log) or '══' not in open(log,errors='replace').read(): continue
    print(key, '|', p['title'], '|', p['local'], '|', p['minutes'],'min')
    subprocess.run([sys.executable,'-I','gt_sheet.py','overview','--channel',p['channel'],'--epg',p['epg_start_utc'],'--cols','10','--w','160'])
    break
PY
