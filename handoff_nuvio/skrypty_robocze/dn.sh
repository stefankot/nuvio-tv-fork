#!/bin/bash
# dn.sh "PL: TVN" "2026-12-02 12:40" 17:27 [step]
cd /home/user/catchup-test/prototype
python3 gt_sheet.py dense PLAYLISTA.m3u8 --channel "$1" --epg "$2" --out out_holdout3 --range="$3" --step ${4:-0.5} --cols 8 --w 160 2>&1 | grep -v "^\[" | tail -3
