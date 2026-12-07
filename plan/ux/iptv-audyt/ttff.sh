#!/bin/bash
# ttff.sh [KLAWISZ=ENTER] [LIMIT_S=20] — naciska klawisz i mierzy czas do startu NOWEGO odtwarzacza dźwięku aplikacji
# pl.iptv.owntv (dumpsys audio, co ~0,5 s) ≈ czas do pierwszej klatki (TTFF). Przed użyciem sprawdź fokus (k.sh)!
export ANDROID_SERIAL=${ANDROID_SERIAL:-192.168.31.252:5555}
K=${1:-ENTER}; LIM=${2:-20}
uid=$(adb shell dumpsys package pl.iptv.owntv | grep -m1 -o 'userId=[0-9]*' | cut -d= -f2)
st() { adb shell dumpsys audio | grep '^  AudioPlaybackConfiguration' | grep "u/pid:$uid/" | grep 'state:started' | sed -E 's/.*piid:([0-9]+).*/\1/' | sort; }
before=$(st)
t0=$(python3 -c 'import time;print(time.time())')
adb shell input keyevent "$K"
while :; do
  now=$(st); t=$(python3 -c "import time;print(round(time.time()-$t0,1))")
  new=$(comm -13 <(echo "$before") <(echo "$now") | grep -v '^$')
  if [ -n "$new" ]; then echo "TTFF≈ $t s (nowy odtwarzacz dźwięku)"; break; fi
  if python3 -c "import sys;sys.exit(0 if $t>$LIM else 1)"; then echo "brak startu dźwięku w $LIM s"; break; fi
  sleep 0.2
done
