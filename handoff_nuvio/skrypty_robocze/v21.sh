cd /home/user/catchup-test/prototype
python3 run_v2.py PLAYLISTA.m3u8 --selection /home/user/catchup-test/prototype/holdout3_selection.json --frames-root /home/user/catchup-test/prototype/out_holdout3 --out /home/user/catchup-test/prototype/out_v21_h3 --memory /home/user/catchup-test/prototype/pamiec_kanalow.json --jobs 4 > $SCRATCH/v21_h3.log 2>&1 &
python3 run_v2.py PLAYLISTA.m3u8 --selection /home/user/catchup-test/prototype/holdout2_selection.json --frames-root /home/user/catchup-test/prototype/out_holdout2 --out /home/user/catchup-test/prototype/out_v21_h2 --memory /home/user/catchup-test/prototype/pamiec_kanalow.json --jobs 4 > $SCRATCH/v21_h2.log 2>&1 &
wait
echo KONIEC > $SCRATCH/v21_done
