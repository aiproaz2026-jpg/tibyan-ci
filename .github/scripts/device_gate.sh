#!/usr/bin/env bash
# بوابة الجهاز: تركيب الـAPK على إيميوليتور بموقع الجيزة، تشغيله، والتأكد إن
# **التطبيق نفسه** هو اللي في المقدمة — مش شاشة الأندرويد الرئيسية.
#
# سبب وجود الملف: `reactivecircus/android-emulator-runner` بينفّذ `script`
# بـ`sh` مش `bash`، فسكربت فيه `set -euo pipefail` و`if` كسر الصياغة وطلع
# `Syntax error: end of file unexpected (expecting "fi")` — والرن «نجح» في
# سحب لقطة، بس اللقطة كانت شاشة الأندرويد الرئيسية. السكربت هنا بيتنادى بـbash.
set -euo pipefail

: "${APK:?APK مش متحدد}"
PKG=$(aapt dump badging "$APK" 2>/dev/null | sed -n "s/package: name='\([^']*\)'.*/\1/p" || true)
PKG=${PKG:-com.example.nibras}
echo "PKG=$PKG"

adb install -r "$APK"
adb shell pm grant "$PKG" android.permission.ACCESS_FINE_LOCATION || true
adb shell pm grant "$PKG" android.permission.ACCESS_COARSE_LOCATION || true
# **موقع الجيزة الحقيقي** — مش 0,0 ومش موقع افتراضي.
adb emu geo fix 31.2089 30.0131
adb shell settings put secure location_mode 3 || true
adb shell monkey -p "$PKG" -c android.intent.category.LAUNCHER 1 || true
sleep 25

# **التأكيد إن التطبيق في المقدمة.** لقطة شاشة الأندرويد الرئيسية مش دليل.
FOCUS=$(adb shell dumpsys window 2>/dev/null | grep -E 'mCurrentFocus|mFocusedApp' | head -4 || true)
echo "FOCUS=$FOCUS"
if ! printf '%s' "$FOCUS" | grep -q "$PKG"; then
  echo "::error::التطبيق مش في المقدمة — اللقطة هتكون شاشة الأندرويد مش التطبيق"
  adb exec-out screencap -p > shots_fail.png || true
  exit 1
fi

mkdir -p shots
adb exec-out screencap -p > shots/01_launch.png
adb logcat -d > logcat.txt || true
if grep -qE "FATAL EXCEPTION|AndroidRuntime: Process: $PKG" logcat.txt; then
  echo "::error::التطبيق كراش على الجهاز"; grep -A 15 "FATAL EXCEPTION" logcat.txt | head -40; exit 1
fi
echo "GATE_LAUNCH ok pkg=$PKG focus=app"
