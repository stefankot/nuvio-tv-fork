#!/bin/bash
# k.sh NAZWA [KLAWISZE...] — audyt UX aplikacji IPTV (pl.iptv.owntv) na JMGO.
# Naciska klawisze, czeka, robi zrzut 960 px do shots/NAZWA.png i wypisuje: czas, element z fokusem, teksty na ekranie.
# Klawisze: DPAD_UP DPAD_DOWN DPAD_LEFT DPAD_RIGHT ENTER BACK MENU INFO CHANNEL_UP CHANNEL_DOWN ...
#   3xDPAD_RIGHT = 3 razy;  L:ENTER = długie OK;  W:2 = czekaj 2 s;  T:tekst = wpisz tekst (bez spacji; spacja = %s)
# Zmienne: K_WAIT=s (domyślnie 1.0, czekanie przed zrzutem), K_NOSHOT=1 (bez zrzutu), K_NOTXT=1 (bez listy tekstów).
export ANDROID_SERIAL=${ANDROID_SERIAL:-192.168.31.252:5555}
H="$(cd "$(dirname "$0")" && pwd)"; D="$H/shots"; mkdir -p "$D"; N=$1; shift
t0=$(python3 -c 'import time;print(time.time())')
for k in "$@"; do
  case $k in
    L:*) adb shell input keyevent --longpress "${k#L:}" ;;
    W:*) sleep "${k#W:}" ;;
    T:*) adb shell input text "${k#T:}" ;;
    *x*) c=${k%%x*}; for i in $(seq 1 "$c"); do adb shell input keyevent "${k#*x}"; sleep 0.3; done ;;
    *) adb shell input keyevent "$k" ;;
  esac; sleep 0.35
done
sleep "${K_WAIT:-1.0}"
if [ -z "$K_NOSHOT" ]; then
  adb shell screencap -p /sdcard/k.png >/dev/null 2>&1 && adb pull /sdcard/k.png "$D/$N.png" >/dev/null 2>&1 \
    && sips -Z 960 "$D/$N.png" >/dev/null 2>&1 && echo "zrzut: $D/$N.png"
fi
adb shell uiautomator dump /sdcard/k.xml >/dev/null 2>&1 && adb pull /sdcard/k.xml "$H/.k.xml" >/dev/null 2>&1 || rm -f "$H/.k.xml"
python3 -I - "$H/.k.xml" "$t0" "${K_NOTXT:-}" <<'EOF'
import sys, time, os, xml.etree.ElementTree as ET
p, t0, notxt = sys.argv[1], float(sys.argv[2]), sys.argv[3]
print(f"czas od pierwszego klawisza: {time.time()-t0:.1f} s")
if not os.path.exists(p):
    print("fokus: brak odczytu UI (ekran w ruchu / wideo)"); sys.exit()
root = ET.parse(p).getroot()
def texts(n):
    out = []
    for e in n.iter('node'):
        for a in ('text', 'content-desc'):
            v = (e.get(a) or '').strip()
            if v and v not in out: out.append(v)
    return out
pk = {e.get('package') for e in root.iter('node')}
foc = [e for e in root.iter('node') if e.get('focused') == 'true']
print("aplikacja:", ", ".join(sorted(x for x in pk if x)))
if foc:
    f = foc[-1]
    print("FOKUS:", " | ".join(texts(f))[:160] or "(bez tekstu)", f.get('bounds'))
else:
    print("FOKUS: nie wykryto")
if not notxt:
    print("ekran:", " · ".join(texts(root))[:700])
EOF
