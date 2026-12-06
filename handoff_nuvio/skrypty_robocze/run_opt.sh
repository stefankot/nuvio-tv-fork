cd /home/user/catchup-test/prototype
{
python3 -I - <<'PY'
import json
for s in json.load(open("holdout_selection.json")):
    print("%s|%s|%s|ground_truth_holdout.json" % (s["channel"], s["epg_start_utc"], s["minutes"]))
for c in ["PL: TVN|2026-12-04 16:55|65", "PL: Polsat HD|2026-12-04 17:00|50", "PL: TVN 24|2026-12-04 17:00|75",
          "PL: Polsat News HD|2026-12-04 17:00|75", "PL: TVP Info|2026-12-04 17:30|40", "PL: TV4 HD|2026-12-04 17:00|60"]:
    print(c + "|ground_truth.json")
PY
} > $SCRATCH/fix_list.txt
while IFS='|' read ch t d gt; do
  echo "### $ch $t"
  python3 -I adprobe.py PLAYLISTA.m3u8 --channel "$ch" --epg-start "$t" --tz UTC --duration $d --out out_opt --quick --extra-par 6,8 --gt $gt < /dev/null 2>&1 | grep -E "mainbest|Traceback|Error"
done < $SCRATCH/fix_list.txt > out_opt_run.log 2>&1
echo done >> out_opt_run.log
