import io, re, sys

p = '/downloads/cirepo/.github/workflows/build.yml'
s = io.open(p, encoding='utf-8').read()

old = '''          BT=$(ls -d "${ANDROID_SDK_ROOT:-/usr/local/lib/android/sdk}"/build-tools/* 2>/dev/null | sort -V | tail -1 || true)
          [ -n "$BT" ] || BT=$(ls -d /usr/local/lib/android/sdk/build-tools/* 2>/dev/null | sort -V | tail -1 || true)
          echo "build-tools: ${BT:-none}"
          for APK in build/app/outputs/flutter-apk/app-arm64-v8a-release.apk build/app/outputs/flutter-apk/app-x86_64-release.apk; do
            echo "=== $APK"
            ls -l "$APK" || continue
            "${BT}/apksigner" verify --print-certs "$APK" 2>&1 | grep -E 'Signer #1 certificate' || echo "WARN: no signer line"
          done | tee "$GITHUB_WORKSPACE/apk-signer.txt" || true
          exit 0'''

new = '''          # مسار build-tools: ANDROID_HOME أولًا (الرنر بيضبطه)، وبعده SDK_ROOT
          BT=$(ls -d "${ANDROID_HOME:-${ANDROID_SDK_ROOT:-/usr/local/lib/android/sdk}}"/build-tools/* 2>/dev/null | sort -V | tail -1 || true)
          [ -n "$BT" ] || BT=$(ls -d /usr/local/lib/android/sdk/build-tools/* 2>/dev/null | sort -V | tail -1 || true)
          echo "build-tools: ${BT:-none}"
          APKSIGNER=""
          if [ -n "$BT" ] && [ -x "$BT/apksigner" ]; then APKSIGNER="$BT/apksigner"; fi
          if [ -z "$APKSIGNER" ]; then APKSIGNER=$(command -v apksigner || true); fi
          echo "apksigner: ${APKSIGNER:-none}"
          for APK in build/app/outputs/flutter-apk/app-arm64-v8a-release.apk build/app/outputs/flutter-apk/app-x86_64-release.apk; do
            echo "=== $APK"
            ls -l "$APK" || continue
            if [ -n "$APKSIGNER" ]; then
              "$APKSIGNER" verify --print-certs "$APK" 2>&1 | grep -E 'Signer #1 certificate' || echo "WARN: no signer line"
            else
              echo "WARN: apksigner not found"
            fi
            # فحص مستقل مش معتمد على apksigner: وجود APK Signing Block (v2/v3).
            python3 "$GITHUB_WORKSPACE/tools/check_apk_signed.py" "$APK" || {
              echo "::error::$APK has no APK Signing Block — the delivery APK is not signed"; exit 1; }
          done | tee "$GITHUB_WORKSPACE/apk-signer.txt"
          exit 0'''

assert old in s, 'anchor not found'
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('patched build.yml')
