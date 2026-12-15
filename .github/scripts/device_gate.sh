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
# اسم الحزمة: `aapt` مش على الـPATH في صورة الرانر (رن ٤٩٦٠٩٦٠٧٨٠٩ فشل بـ127).
# بندوّر عليه في build-tools، وبعدها `aapt2`، وبعدها `apkanalyzer` — ومفيش
# اسم حزمة مخترع: لو الكل غايب الرن يفشل ويقول السبب.
PKG=""
for AAPT in $(ls -1 "${ANDROID_HOME:-/usr/local/lib/android/sdk}"/build-tools/*/aapt 2>/dev/null | sort -V | tail -3) \
            $(command -v aapt aapt2 2>/dev/null); do
  PKG=$("$AAPT" dump badging "$APK" 2>/dev/null | sed -n "s/package: name='\([^']*\)'.*/\1/p" | head -1 || true)
  [ -n "$PKG" ] && { echo "AAPT=$AAPT"; break; }
done
if [ -z "$PKG" ]; then
  AN=$(ls -1 "${ANDROID_HOME:-/usr/local/lib/android/sdk}"/cmdline-tools/*/bin/apkanalyzer 2>/dev/null | tail -1 || true)
  if [ -n "$AN" ]; then
    PKG=$("$AN" manifest application-id "$APK" 2>/dev/null | tr -d '\r' | head -1 || true)
    echo "APKANALYZER=$AN"
  fi
fi
if [ -z "$PKG" ]; then
  echo "::error::معرفتش أقرا اسم الحزمة من الـAPK — مفيش aapt/aapt2/apkanalyzer"
  exit 1
fi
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
