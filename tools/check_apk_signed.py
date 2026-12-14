"""فحص مستقل: هل الـAPK متوقّع أصلاً؟

`apksigner` مش دايماً موجودة على الرنر، فبدلها بنقرا بايتات الملف وندوّر على
توقيع APK Signing Block (v2/v3). التوقيع v1 (META-INF/*.RSA) اختياري في
التطبيقات الحديثة، فغيابه مش دليل على إن الملف مش متوقّع.
"""
import sys


def main() -> int:
    if len(sys.argv) < 2:
        print('usage: check_apk_signed.py <apk>')
        return 2
    path = sys.argv[1]
    with open(path, 'rb') as f:
        data = f.read()
    signed = b'APK Sig Block 42' in data
    print('signing-block:', 'PRESENT' if signed else 'MISSING', '| bytes:', len(data))
    return 0 if signed else 1


if __name__ == '__main__':
    sys.exit(main())
