#!/bin/bash
cd /home/user/catchup-test/prototype
python3 - <<'PY' | while IFS='|' read ch epg; do
import json
sel=json.load(open('holdout3_selection.json')); gt=json.load(open('ground_truth_holdout3.json'))
for p in sel:
    k=p['channel']+'|'+p['epg_start_utc']
    if k not in gt: print(k)
PY
  $SCRATCH/ov.sh "$ch" "$epg" >/dev/null 2>&1; echo "ok $ch $epg"
done
echo KONIEC
