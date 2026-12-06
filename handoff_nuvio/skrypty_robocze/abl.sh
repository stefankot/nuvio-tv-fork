cd /home/user/catchup-test/prototype
python3 run_v2.py PLAYLISTA.m3u8 --selection /home/user/catchup-test/prototype/holdout3_selection.json --frames-root /home/user/catchup-test/prototype/out_holdout3 --out /home/user/catchup-test/prototype/out_v21a_h3 --memory /home/user/catchup-test/prototype/pamiec_kanalow.json --jobs 4 --extra=--look-back-always > $SCRATCH/abl_a_h3.log 2>&1 &
python3 run_v2.py PLAYLISTA.m3u8 --selection /home/user/catchup-test/prototype/holdout2_selection.json --frames-root /home/user/catchup-test/prototype/out_holdout2 --out /home/user/catchup-test/prototype/out_v21a_h2 --memory /home/user/catchup-test/prototype/pamiec_kanalow.json --jobs 4 --extra=--look-back-always > $SCRATCH/abl_a_h2.log 2>&1 &
wait
python3 run_v2.py PLAYLISTA.m3u8 --selection /home/user/catchup-test/prototype/holdout3_selection.json --frames-root /home/user/catchup-test/prototype/out_holdout3 --out /home/user/catchup-test/prototype/out_v21b_h3 --memory /home/user/catchup-test/prototype/pamiec_kanalow.json --jobs 4 "--extra=--look-back-always --no-short-low" > $SCRATCH/abl_b_h3.log 2>&1 &
python3 run_v2.py PLAYLISTA.m3u8 --selection /home/user/catchup-test/prototype/holdout2_selection.json --frames-root /home/user/catchup-test/prototype/out_holdout2 --out /home/user/catchup-test/prototype/out_v21b_h2 --memory /home/user/catchup-test/prototype/pamiec_kanalow.json --jobs 4 "--extra=--look-back-always --no-short-low" > $SCRATCH/abl_b_h2.log 2>&1 &
wait
echo KONIEC > $SCRATCH/abl_done
