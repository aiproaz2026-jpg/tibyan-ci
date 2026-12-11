# tibyan-ci — بناء تطبيق تبيان

الريبو ده **مشروع بناء فقط**. مفيش فيه كود التطبيق ولا أصوله.
الكود والأصول (والـkeystore) في الريبو الخاص: `aiproaz2026-jpg/tibyan-app`.

الـworkflow: `.github/workflows/build.yml` — يبني release APK (arm64 + x64)، يتأكد إن الأصول
داخلة الـAPK، وبعدها يشغّل محاكي أندرويد ٣٤، يثبّت نفس الـAPK، يفتحه، يسجّل الشاشة ٥٤٠×٩٦٠،
ويرفع الدليل (سكرينشوت + تسجيل + logcat) كـartifact.

التشغيل: تبويب Actions ← "Build + smoke test (public runner, private source)" ← Run workflow.
المدخلات: `assets_tag` (افتراضي `assets-v1`) و`record_seconds` (افتراضي ٣٠).

## التوكن — اقرأ ده قبل أي حاجة

البناء بيقرا من الريبو الخاص بتوكن محفوظ في **Settings → Secrets and variables → Actions** باسم
`PRIVATE_REPO_TOKEN`.

| البند | القيمة |
|---|---|
| الاسم في GitHub | `tibyan-ci-public` (fine-grained، مش classic) |
| الصلاحيات | Contents: Read-only، Metadata: Read-only |
| الوصول | ريبو واحد فقط: `aiproaz2026-jpg/tibyan-app` |
| **تاريخ الانتهاء** | **2027-03-11 (٩٠ يوم من 2026-12-11)** |

### لما التوكن ينتهي

البناء هيقف **من غير أي إشارة للتوكن**. علامة الفشل: الخطوة `Pull the private source tree` بتفشل
برسالة authentication / 401. **ده التوكن، مش الكود.**

### التجديد (٤ خطوات)

1. GitHub ← Settings ← Developer settings ← Personal access tokens ← Fine-grained tokens ← Generate new token.
2. نفس الإعدادات: Repository access = Only select repositories → `tibyan-app` فقط، وPermissions:
   Contents = Read-only (Metadata بتتضاف تلقائي)، وExpiration = ٩٠ يوم.
3. انسخ التوكن فورًا، وبعدين: Settings بتاع الريبو ده ← Secrets and variables ← Actions ←
   `PRIVATE_REPO_TOKEN` ← Update ← الصق الجديد.
4. امسح التوكن القديم من صفحة التوكنات، وحدّث التاريخ في الجدول اللي فوق.

نصيحة: حطّ تذكير قبل `2027-03-11` بأسبوع.
