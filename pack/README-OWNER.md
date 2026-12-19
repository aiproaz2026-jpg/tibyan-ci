# تبيان: نسخة كاملة من الشجرة

الملف ده فيه **الكود وكل الأصول اللي البناء محتاجها**، مفكوكة جاهزة، مش محتاج تنزّل حاجة تانية.

## إيه اللي جواه

- `lib/`: كود التطبيق (Dart).
- `android/`: إعدادات أندرويد والبناء.
- `packages/`: الحزم الداخلية اللي التطبيق بيعتمد عليها.
- `test/` · `integration_test/` · `test_driver/`: الاختبارات.
- `assets/`: كل الأصول مفكوكة (خطوط، صور، بيانات، تفاسير، أسماء سور، قصص، رخص). صفحات المصحف مش جوه الملف ده، التفاصيل تحت.
- `assets_override/`: ملفات بتتفضّل على الطبقات وقت البناء.
- `tool/` · `tools/`: سكربتات الفحص والبناء والتوليد.
- `docs/`: قواعد القبول وسجل الرخص.
- `.github-ci/`: سكربتات الـCI (الـworkflows و`setup-assets` والـaction بتاعها). الأصل مكانها في ريبو الـCI المنفصل.
- `pubspec.yaml` · `pubspec.lock` · `analysis_options.yaml`.

## إزاي يتبني

1. نزّل Flutter **3.50.2** (stable) وJDK 17.
2. من جذر المجلد: `flutter pub get`
3. ولّد مفتاح تجريبي واكتب `android/key.properties`. الـkeystore مش جوه الملف ده بقصد، ومن غير الخطوة دي البناء بيفشل:

   ```
   keytool -genkeypair -v -keystore android/app/release.jks -storetype JKS \
     -keyalg RSA -keysize 2048 -validity 3650 -alias nibras-local \
     -storepass tibyan-local -keypass tibyan-local \
     -dname "CN=Local, OU=Local, O=Local, L=Local, S=Local, C=EG"
   printf 'storePassword=tibyan-local\nkeyPassword=tibyan-local\nkeyAlias=nibras-local\nstoreFile=app/release.jks\n' > android/key.properties
   ```

4. `flutter build apk --release --target-platform android-arm64`

الـAPK بيطلع في `build/app/outputs/flutter-apk/app-arm64-v8a-release.apk`.

## ملاحظات

- التوقيع (الـkeystore الحقيقي) **مش موجود هنا** بقصد. بالمفتاح التجريبي اللي فوق، البناء بيطلع APK يتركّب للتجربة، ومينفعش للرفع على المتجر.
- الأصول في الشجرة الأصلية بتتبني من طبقات في release خاص. هنا **مفكوكة**، فمفيش داعي لأي تنزيل.
- أي ملف بيبدأ بـ`_` أو في `_archive/` أو `patches/` هو أرشيف شغل قديم، مش جزء من البناء.

## صفحات المصحف: مش جوه الملف ده

**صفحات المصحف (٦٠٤ صفحة) مستبعدة من الـzip بأمر المالك.** عشان تبني النسخة الكاملة:

1. نزّل `extra-assets-mushaf-pages-v2.zip` من release **`assets-v1`** في ريبو `hazzaalblushi95/tibyan-app`
   (https://github.com/hazzaalblushi95/tibyan-app/releases/tag/assets-v1).
2. فكّه في **جذر** المجلد ده: `unzip extra-assets-mushaf-pages-v2.zip`
   (بيفكّ نفسه في `assets/mushaf/pages/`).
3. اتأكد إن العدد ٦٠٤: `ls assets/mushaf/pages/*.webp | wc -l`

من غير الخطوات دي البناء بيفشل على أصول المصحف.
