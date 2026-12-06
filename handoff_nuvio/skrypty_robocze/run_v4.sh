cd /home/user/catchup-test/prototype
for c in "PL: TVN|16:55|65" "PL: Polsat HD|17:00|50" "PL: TVN 24|17:00|75" "PL: Polsat News HD|17:00|75" "PL: TVP Info|17:30|40" "PL: TV4 HD|17:00|60"; do
  IFS='|' read ch t d <<< "$c"
  python3 -I adprobe.py PLAYLISTA.m3u8 --channel "$ch" --epg-start "2026-12-04 $t" --tz UTC --duration $d --gt ground_truth.json --out out 2>&1 | tail -32
done > out/run_v5.log 2>&1
echo done >> out/run_v5.log
python3 -I cold_test.py PLAYLISTA.m3u8 ground_truth.json > out/cold_test_v5.log 2>&1
echo "exit=$?" >> out/cold_test_v5.log
