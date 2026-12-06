cd /home/user/catchup-test/prototype
python3 -I - <<'PY' > $SCRATCH/holdout_list.txt
import json
for s in json.load(open("holdout_selection.json")):
    print("%s|%s|%s" % (s["channel"], s["epg_start_utc"], s["minutes"]))
PY
while IFS='|' read ch t d; do
  echo "### $ch $t"
  python3 -I adprobe.py PLAYLISTA.m3u8 --channel "$ch" --epg-start "$t" --tz UTC --duration $d --out out_holdout --quick < /dev/null 2>&1 | tail -8
done < $SCRATCH/holdout_list.txt > out_holdout_run.log 2>&1
echo done >> out_holdout_run.log
