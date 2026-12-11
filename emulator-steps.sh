#!/usr/bin/env bash
# Emulator steps for the tibyan-ci smoke workflow.
# android-emulator-runner runs every line of its `script:` input in its own
# /usr/bin/sh, so the whole procedure has to live in one file like this.
set -euo pipefail

SDK="${ANDROID_SDK_ROOT:-/usr/local/lib/android/sdk}"
AAPT=$(ls -d "$SDK"/build-tools/*/aapt 2>/dev/null | sort -V | tail -1 || true)
echo "sdk=$SDK aapt=${AAPT:-none}"
export PATH="$SDK/platform-tools:$SDK/emulator:$PATH"

cat > steps.txt <<'STEPS'
wait 25000
shot 01-launch
dump 01-launch
wait 5000
shot 02-launch-5s
dump 02-launch-5s
media 02-launch-5s
STEPS

echo "--- steps"
cat steps.txt

adb shell wm size 540x960
adb shell wm density 240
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
adb shell am start -W -n "$PKG/$ACT" | tee start.log

adb shell screenrecord --size 540x960 --bit-rate 6000000 --time-limit "${RECORD_SECONDS:-45}" /sdcard/demo.mp4 > record.log 2>&1 &
RECPID=$!

while read -r cmd a b c d e; do
  case "$cmd" in
    ''|'#'*) continue ;;
    wait) echo "wait $a"; sleep "$(python3 -c "print(int('$a')/1000)")" ;;
    tap) echo "tap $a $b"; adb shell input tap "$a" "$b"; sleep 1 ;;
    swipe) echo "swipe $a $b $c $d $e"; adb shell input swipe "$a" "$b" "$c" "$d" "${e:-300}"; sleep 1 ;;
    keyevent) echo "keyevent $a"; adb shell input keyevent "$a"; sleep 1 ;;
    shot) echo "shot $a"; adb exec-out screencap -p > "shot-$a.png"; ls -l "shot-$a.png" ;;
    dump) echo "dump $a"; adb shell uiautomator dump /sdcard/ui.xml >/dev/null 2>&1 || true; adb pull /sdcard/ui.xml "ui-$a.xml" >/dev/null 2>&1 || true; ls -l "ui-$a.xml" || true ;;
    logcat-clear) adb logcat -c ;;
    media) echo "media dump $a"; adb shell dumpsys media_session > "media-$a.txt" 2>&1 || true; adb shell dumpsys audio > "audio-$a.txt" 2>&1 || true ;;
    *) echo "unknown step: $cmd" ;;
  esac
done < steps.txt

wait $RECPID || true
adb pull /sdcard/demo.mp4 demo.mp4 || true
adb logcat -d > logcat.txt || true
adb shell pidof "$PKG" > pid.txt || true
ls -l ./*.png ./*.xml demo.mp4 2>/dev/null || true
echo "--- done"
