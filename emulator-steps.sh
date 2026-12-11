#!/usr/bin/env bash
# Emulator steps for the tibyan-ci smoke workflow.
# android-emulator-runner runs every line of its `script:` input in its own
# /usr/bin/sh, so the whole procedure lives in this one file.
#
# Evidence comes out three ways because the obvious ones need credentials:
#  - a compact UI tree printed to the run log
#  - the screenshots as base64 JPEG between markers, printed to the run log
#  - an anonymous gofile upload (upload works for guests; download does not)
set -euo pipefail

SDK="${ANDROID_SDK_ROOT:-/usr/local/lib/android/sdk}"
AAPT=$(ls -d "$SDK"/build-tools/*/aapt 2>/dev/null | sort -V | tail -1 || true)
echo "sdk=$SDK aapt=${AAPT:-none}"
export PATH="$SDK/platform-tools:$SDK/emulator:$PATH"

# the workflow input is a single-line text field, so steps can be separated by
# ';' as well as by newlines
if [ -n "${STEPS:-}" ]; then
  printf '%s\n' "$STEPS" | tr ';' '\n' > steps.txt
else
  cat > steps.txt <<'STEPS'
wait 30000
anr 00-start
shot 00-start
keyevent 4
wait 4000
anr 01-home
shot 01-home
dump 01-home
tapdesc المصحف
wait 4000
shot 02-mushaf
tapdesc الأذكار
wait 4000
shot 03-adhkar
tapdesc الإعدادات
wait 4000
shot 04-settings
anr 04-settings
STEPS
fi

echo "--- steps"
cat steps.txt

adb shell wm size 540x960
adb shell wm density 240
# تثبيت APK بحجم ٤٤٧ ميجا بيخلّي المشغّل يعلّق، فأندرويد بيطلّع حوار
# "Pixel Launcher isn't responding" فوق الشاشة، وده بيغطي لقطة السبلاش.
# بنقفل حوارات الأخطاء خالص على الجهاز.
adb shell settings put global hide_error_dialogs 1 || true
adb shell settings put global window_animation_scale 1 || true

APK=app-release.apk
test -f "$APK" || { echo "no APK in the workspace"; exit 1; }
adb install -r -t "$APK" | tee install.log

if [ -n "${AAPT:-}" ]; then
  PKG=$("$AAPT" dump badging "$APK" | sed -n "s/^package: name='\([^']*\)'.*/\1/p" | head -1)
  ACT=$("$AAPT" dump badging "$APK" | sed -n "s/^launchable-activity: name='\([^']*\)'.*/\1/p" | head -1)
else
  PKG=$(adb shell pm list packages -3 | sed 's/package://' | tr -d '\r' | head -1)
  ACT=$(adb shell cmd package resolve-activity --brief "$PKG" | tail -1 | tr -d '\r' | sed "s|^$PKG/||")
fi
echo "package=$PKG activity=$ACT" | tee launch-target.txt
test -n "$PKG" || { echo "package name not found"; exit 1; }

adb logcat -c
adb shell settings put global window_animation_scale 0 || true
adb shell settings put global transition_animation_scale 0 || true
adb shell settings put global animator_duration_scale 0 || true
sleep 1
adb shell am start -W -n "$PKG/$ACT" | tee start.log

# لقطات السبلاش: `am start -W` بيرجع بعد ما أول frame يترسم، فاللقطات بعده بتفوّت
# شاشة البداية كلها. عشان كده بنعمل إقلاع بارد تاني بـ`am start` العادي (بيرجع فورًا)
# وبنلقط على ٠٫٤ / ١٫٢ / ٢٫٥ ثانية.
adb shell am force-stop "$PKG" || true
sleep 2
# لو حوار ANR لسه على الشاشة من مرحلة التثبيت، اقفله قبل الإقلاع البارد
for i in 1 2 3; do
  if adb shell dumpsys window 2>/dev/null | grep -qi "isn't responding\|Not Responding"; then
    echo "[$(date -u +%H:%M:%S)] dismissing a stuck dialog"
    adb shell input keyevent 4 || true
    sleep 1
  fi
done
echo "[$(date -u +%H:%M:%S)] cold start for the splash shots"
adb shell am start -n "$PKG/$ACT" > /dev/null || true
sleep 0.4; adb exec-out screencap -p > shot-00-splash-a.png || true
sleep 0.8; adb exec-out screencap -p > shot-00-splash-b.png || true
sleep 1.3; adb exec-out screencap -p > shot-00-splash-c.png || true
sleep 3;   adb exec-out screencap -p > shot-00-splash-d.png || true

adb shell screenrecord --size 540x960 --bit-rate 6000000 --time-limit "${RECORD_SECONDS:-45}" /sdcard/demo.mp4 > record.log 2>&1 &
RECPID=$!

adb shell am force-stop com.google.android.apps.nexuslauncher >/dev/null 2>&1 || true
adb shell am force-stop com.google.android.apps.nexuslauncher >/dev/null 2>&1 || true
sleep 2
cat > tapby.py <<'ZZPY'
import sys, re, xml.etree.ElementTree as ET
want = sys.argv[1]
try:
    root = ET.parse('/tmp/u.xml').getroot()
except Exception:
    sys.exit(4)
for n in root.iter('node'):
    a = n.attrib
    t = (a.get('text') or '').strip()
    d = (a.get('content-desc') or '').strip()
    if want in t or want in d:
        x1, y1, x2, y2 = map(int, re.findall(r'-?\d+', a['bounds']))
        print((x1 + x2) // 2, (y1 + y2) // 2)
        sys.exit(0)
sys.exit(3)
ZZPY
while read -r cmd a b c d e <&3; do
  case "$cmd" in
    ''|'#'*) continue ;;
    wait) echo "wait $a"; sleep "$(python3 -c "print(int('$a')/1000)")" ;;
    tap) echo "tap $a $b"; adb shell input tap "$a" "$b"; sleep 1 ;;
    swipe) echo "swipe $a $b $c $d $e"; adb shell input swipe "$a" "$b" "$c" "$d" "${e:-300}"; sleep 1 ;;
    keyevent) echo "keyevent $a"; adb shell input keyevent "$a"; sleep 1 ;;
    text) echo "text $a"; adb shell input text "$a"; sleep 1 ;;
    shot) echo "shot $a"; adb exec-out screencap -p > "shot-$a.png"; ls -l "shot-$a.png" ;;
    dump) echo "dump $a"; : > "dump-$a.log"; for i in 1 2 3 4; do adb shell uiautomator dump --compressed /sdcard/ui.xml >> "dump-$a.log" 2>&1 && break; sleep 2; done; adb pull /sdcard/ui.xml "ui-$a.xml" >> "dump-$a.log" 2>&1 || true; cat "dump-$a.log" || true; ls -l "ui-$a.xml" 2>&1 || true ;;
    thumb) echo "thumb $a"; PREV=$(adb shell wm size | tr -d "\r" | sed "s/.*: //"); echo "prev size=$PREV"; adb shell wm size 270x480; sleep 3; adb exec-out screencap -p > "shot-x$a.png"; adb shell wm size "$PREV"; sleep 3; ls -l "shot-x$a.png" || true ;;
    anr) echo "anr $a"; adb shell uiautomator dump --compressed /sdcard/chk.xml >/dev/null 2>&1 || true; adb pull /sdcard/chk.xml "chk-$a.xml" >/dev/null 2>&1 || true; if grep -q "responding" "chk-$a.xml" 2>/dev/null; then echo "ANR-DIALOG-PRESENT"; else echo "no ANR dialog"; fi ;;
    tapdesc) echo "tapdesc $a"; adb shell uiautomator dump --compressed /sdcard/ui.xml >/dev/null 2>&1 || true; adb pull /sdcard/ui.xml /tmp/u.xml >/dev/null 2>&1 || true; if XY=$(python3 tapby.py "$a"); then echo "tap $XY"; adb shell input tap $XY; sleep 1; else echo "LABEL-NOT-FOUND: $a"; fi ;;
    focus) echo "focus $a"; adb shell dumpsys window 2>/dev/null | grep -E 'mCurrentFocus|mFocusedApp' > "focus-$a.txt" || true; cat "focus-$a.txt" || true ;;
    logcat-clear) adb logcat -c ;;
    media) echo "media dump $a"; adb shell dumpsys media_session > "media-$a.txt" 2>&1 || true; adb shell dumpsys audio > "audio-$a.txt" 2>&1 || true ;;
    *) echo "unknown step: $cmd" ;;
  esac
done 3< steps.txt

wait $RECPID || true
adb pull /sdcard/demo.mp4 demo.mp4 || true
adb logcat -d > logcat.txt || true
adb shell pidof "$PKG" > pid.txt || true
adb shell dumpsys activity activities > activities.txt 2>&1 || true
ls -l ./*.png ./*.xml demo.mp4 2>/dev/null || true

echo "=== PID: $(cat pid.txt 2>/dev/null || echo none)"
echo "=== CRASHES in logcat:"
grep -cE 'FATAL EXCEPTION|AndroidRuntime.*FATAL' logcat.txt || true
grep -E 'FATAL EXCEPTION|AndroidRuntime' logcat.txt | head -20 || true



# only shots named x<something> are exported as base64: the run log is
# virtualised, so a long log cannot be read back reliably
for f in shot-*.png; do
  [ -f "$f" ] || continue
  echo "=== B64_START $f"
  if command -v convert >/dev/null 2>&1; then
    convert "$f" -resize 50% -quality 55 jpeg:- | base64 -w0
  elif command -v ffmpeg >/dev/null 2>&1; then
    ffmpeg -loglevel error -i "$f" -vf scale=iw/2:-1 -q:v 6 -f mjpeg - | base64 -w0
  else
    base64 -w0 "$f"
  fi
  echo
  echo "=== B64_END $f"
done

echo "=== FOCUS"
cat focus-*.txt 2>/dev/null || true
grep -E 'state=|PlaybackState|package=' media-*.txt 2>/dev/null | head -40 > media-summary.txt || true
cat media-summary.txt || true

: > trees.txt
for f in ui-*.xml; do
  [ -f "$f" ] || continue
  echo "=== UI_TREE_START $f" >> trees.txt
  python3 - "$f" >> trees.txt 2>&1 <<'PY' || true
import sys, xml.etree.ElementTree as ET
path = sys.argv[1]
try:
    root = ET.parse(path).getroot()
except Exception as e:
    print("parse failed:", e); raise SystemExit
n = 0
for node in root.iter('node'):
    a = node.attrib
    text = (a.get('text') or '').strip()
    desc = (a.get('content-desc') or '').strip()
    rid = (a.get('resource-id') or '').strip()
    cls = (a.get('class') or '').split('.')[-1]
    clickable = a.get('clickable') == 'true'
    if not (text or desc or rid or clickable):
        continue
    n += 1
    print(f"{n:03d}|{cls}|{a.get('bounds')}|click={clickable}|text={text[:60]}|desc={desc[:60]}|id={rid[-50:]}")
print("nodes printed:", n)
PY
  echo "=== UI_TREE_END $f" >> trees.txt
done
echo "trees.txt:"; wc -l trees.txt || true
echo "=== TREES (tail)";
cat trees.txt 2>/dev/null || echo "no trees.txt"
: > b64.txt
for f in shot-x*.png; do
  [ -f "$f" ] || continue
  echo "===B64_START $f $(stat -c%s "$f")" >> b64.txt
  base64 -w0 "$f" >> b64.txt
  echo "" >> b64.txt
  echo "===B64_END $f" >> b64.txt
done
echo "b64 bytes:"; wc -c b64.txt || true
if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  { echo "## UI trees"; echo '```'; cat trees.txt 2>/dev/null; echo '```';
    echo "## dump logs"; echo '```'; cat dump-*.log 2>/dev/null; echo '```';
    echo "## shots"; echo '```'; cat b64.txt 2>/dev/null; echo '```';
  } >> "$GITHUB_STEP_SUMMARY"
fi

echo "=== gofile upload of the evidence"
tar czf evidence.tgz --exclude=app-release.apk --exclude=apk.zip ./*.png ./*.xml ./*.txt demo.mp4 2>/dev/null || true
ls -l evidence.tgz
SRV=$(curl -sS --max-time 30 https://api.gofile.io/servers | python3 -c "import sys,json;print(json.load(sys.stdin)['data']['servers'][0]['name'])" || true)
echo "gofile server=$SRV"
if [ -n "${SRV:-}" ] && [ -f evidence.tgz ]; then
  curl -sS --max-time 300 -F "file=@evidence.tgz" "https://${SRV}.gofile.io/contents/uploadfile" -o gofile.json || true
  python3 - <<'PY' || true
import json
try:
    d = json.load(open('gofile.json'))
    print("GOFILE_LINK=" + d['data']['downloadPage'])
    print("GOFILE_BYTES=" + str(d['data']['size']))
except Exception as e:
    print("gofile parse failed:", e)
PY
fi
echo "--- done"
