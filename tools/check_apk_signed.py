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
    # **ممنوع f.read() على الملف كله**: الـAPK بقى ٧٣٦ ميجا، والقراءة الكاملة
    # كانت بتقتل العملية (MemoryError) قبل ما تطبع أي سطر — والفشل كان بيتقرأ
    # غلط كإن الـAPK مش متوقّع. بنقرا شرائح وبنوصّل آخر ١٥ بايت بالسطر اللي بعده
    # عشان العلامة تقدر تقع على حدود الشريحة.
    magic = b'APK Sig Block 42'
    total = 0
    signed = False
    with open(path, 'rb') as f:
        tail = b''
        while True:
            chunk = f.read(8 << 20)
            if not chunk:
                break
            total += len(chunk)
            if magic in tail + chunk:
                signed = True
                break
            tail = chunk[-(len(magic) - 1):]
    print('signing-block:', 'PRESENT' if signed else 'MISSING', '| bytes:', total)
    return 0 if signed else 1


if __name__ == '__main__':
    sys.exit(main())
