#!/bin/bash
# ov.sh "PL: TVN" "2026-12-02 12:40" [lo] [hi]
cd /home/user/catchup-test/prototype
python3 gt_sheet.py overview --channel "$1" --epg "$2" --out out_holdout3 --lo ${3:--150} --hi ${4:-400} --cols 17 --w 104 2>&1 | tail -1
