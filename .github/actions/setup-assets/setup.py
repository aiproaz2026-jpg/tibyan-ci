#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
setup-assets — تركيب شجرة المصدر مع طبقات الأصول، مرة واحدة، لكل الـworkflows.

الترتيب (نفس اللي البناء بيعمله، ومفيش نسخة تانية منه):
  1. tarball المصدر  →  <dest>
  2. الأصول الأساسية (tibyan-assets.tar.gz [+ signing.tar.gz]) بعد التحقق من البصمة
  3. الطبقات layer1..layer3 بالترتيب، كل واحدة ببصمتها وتحقّقاتها
  4. بوابة تنظيف نصوص الحديث (قراءة فقط)
  5. assets_override فوق الطبقات + تحقّق الخط والرمضان
  6. «الشجرة تكسب»: أصول الريبو بتتنسخ فوق الطبقات
  7. الطبقة layer4 (درجات الحديث v11b) — **بعد** «الشجرة تكسب»
  8. جرد: لكل طبقة، عدد الملفات/المختلف/غير المتتبَّع/الاتجاه — بأرقام من نفس الكوميت

كل البصمات من جدول واحد: asset-layers.json. مفيش بصمة مكتوبة هنا.
التوكين بييجي من متغير بيئة GH_TOKEN — مش من سطر أوامر.
"""
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile

TOKEN = os.environ['GH_TOKEN']
REPO = os.environ['IN_REPO']
SOURCE_REF = os.environ['IN_SOURCE_REF']
DEST = os.environ.get('IN_DEST') or 'src'
HIST = DEST + '-hist'
ASSETS_TAG = os.environ.get('IN_ASSETS_TAG') or 'assets-v1'
TABLE = os.environ.get('IN_TABLE') or '.github/asset-layers.json'
LAYERS = [x.strip() for x in (os.environ.get('IN_LAYERS') or '').split(',') if x.strip()]
WANT_SIGNING = (os.environ.get('IN_SIGNING') or 'false').lower() == 'true'
HADITH_GATE = (os.environ.get('IN_HADITH_GATE') or 'true').lower() == 'true'
EXPECTED_DIFF = {}
for pair in (os.environ.get('IN_EXPECTED_DIFF') or '').split(','):
    if ':' in pair:
        k, v = pair.split(':', 1)
        EXPECTED_DIFF[k.strip()] = int(v)
STRICT = {x.strip() for x in (os.environ.get('IN_STRICT') or '').split(',') if x.strip()}
# مسارات مصرَّح لها إن تاريخ الطبقة أحدث من الريبو (مراجَعة بالاسم، مش صامتة).
ALLOW_NEWER = {x.strip() for x in (os.environ.get('IN_ALLOW_NEWER') or '').split(',') if x.strip()}
WORKSPACE = os.environ.get('GITHUB_WORKSPACE') or os.getcwd()
REPORT_PATH = os.path.join(WORKSPACE, 'setup-assets-report.txt')

_report = []


def say(line=''):
    print(line, flush=True)
    _report.append(line)


def fail(msg):
    print('::error::' + msg, flush=True)
    say('SETUP-ASSETS FAILED: ' + msg)
    write_report()
    sys.exit(1)


def write_report():
    with open(REPORT_PATH, 'w', encoding='utf-8') as f:
        f.write('\n'.join(_report) + '\n')
    print('report: ' + REPORT_PATH, flush=True)


def api_get(url, accept='application/vnd.github+json'):
    req = urllib.request.Request(url, headers={
        'Authorization': 'Bearer ' + TOKEN,
        'Accept': accept,
    })
    return urllib.request.urlopen(req)


def download(url, out, accept='application/octet-stream'):
    """نزّل ملف. الـtarball بيرفض `application/octet-stream` (415)، فبياخد JSON."""
    try:
        resp = api_get(url, accept)
    except urllib.error.HTTPError as e:
        fail('التحميل فشل (%s %s): %s' % (e.code, e.reason, url))
        return
    with resp, open(out, 'wb') as f:
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def run(cmd, cwd=None):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if p.returncode != 0:
        print(p.stdout[-3000:])
        print(p.stderr[-3000:])
        fail('command failed: %s' % ' '.join(cmd))
    return p.stdout


def count_files(root):
    n = 0
    for _, _, files in os.walk(root):
        n += len(files)
    return n


# ─────────────────────────── الجدول والبصمات ───────────────────────────
if not os.path.exists(TABLE):
    fail('جدول البصمات مش موجود: ' + TABLE)
table = json.load(open(TABLE, encoding='utf-8'))
by_name = {a['name']: a for a in table.get('assets', [])}
by_role = {a['role']: a for a in table.get('assets', []) if a.get('role', '').startswith('layer')}

for role in LAYERS:
    if role not in by_role:
        fail('الدور %s مش موجود في %s' % (role, TABLE))

say('SETUP-ASSETS report')
say('table=%s release=%s@%s' % (TABLE, table['release']['repo'], table['release']['tag']))
say('layers requested: ' + ', '.join(LAYERS))

# ─────────────────────────── ١) شجرة المصدر ───────────────────────────
tarball = 'src.tar.gz'
say('--- 1) source tree: %s@%s' % (REPO, SOURCE_REF))
download('https://api.github.com/repos/%s/tarball/%s' % (REPO, SOURCE_REF), tarball,
         accept='application/vnd.github+json')
say('source_tarball_sha256=' + sha256_of(tarball))
if os.path.isdir(DEST):
    shutil.rmtree(DEST)
os.makedirs(DEST, exist_ok=True)
run(['tar', 'xzf', os.path.abspath(tarball), '-C', DEST, '--strip-components=1'])
if not os.path.exists(os.path.join(DEST, 'pubspec.yaml')):
    fail('الشجرة مفيهاش pubspec.yaml — التحميل فشل')
say('source tree files: %d' % count_files(DEST))
# لقطة أصول الريبو **قبل أي طبقة**: بناء الـAPK بيقارن بيها عشان يقول بالأرقام
# إيه اللي جاي من برّه الريبو.
repo_assets = []
for base, _, files in os.walk(os.path.join(DEST, 'assets')):
    for f in files:
        repo_assets.append(os.path.relpath(os.path.join(base, f), DEST))
repo_assets.sort()
with open(os.path.join(WORKSPACE, 'assets-from-repo.txt'), 'w', encoding='utf-8') as f:
    f.write('\n'.join(repo_assets) + '\n')
say('asset files carried by the source tree: %d' % len(repo_assets))

sha = run(['git', '-C', HIST, 'rev-parse', 'HEAD']).strip()
say('source_sha=' + sha)

# ─────────────────────────── release ───────────────────────────
release = 'release.json'
download('https://api.github.com/repos/%s/releases/tags/%s' % (REPO, ASSETS_TAG), release,
         accept='application/vnd.github+json')
rel = json.load(open(release, encoding='utf-8'))
ids = {a['name']: a['id'] for a in rel.get('assets', [])}
say('release %s: %d assets' % (rel.get('tag_name'), len(ids)))


def fetch_asset(name, out):
    """نزّل أصل وتحقق من sha256 بتاعه قبل أي فك ضغط."""
    spec = by_name.get(name)
    if spec is None:
        fail('الأصل %s مش في %s — كل أصل لازم يكون في الجدول' % (name, TABLE))
    aid = ids.get(name)
    if not aid:
        fail('الأصل %s مش موجود على tag %s' % (name, ASSETS_TAG))
    download('https://api.github.com/repos/%s/releases/assets/%d' % (REPO, aid), out)
    got = sha256_of(out)
    size = os.path.getsize(out)
    if size != spec['bytes']:
        fail('%s: الحجم %d بايت، والجدول بيقول %d' % (name, size, spec['bytes']))
    if got != spec['sha256']:
        fail('%s: sha256 %s، والجدول بيقول %s — الحزمة اتغيّرت' % (name, got, spec['sha256']))
    say('asset %s: %d bytes sha256=%s OK (مطابق للجدول)' % (name, size, got[:12]))
    return out


def extract(name, path):
    if name.endswith('.zip'):
        run(['unzip', '-o', '-q', path, '-d', DEST])
    else:
        run(['tar', 'xzf', os.path.abspath(path), '-C', DEST])


# ─────────────────────────── ٢) الأصول الأساسية ───────────────────────────
say('--- 2) base assets')
for name in (['tibyan-assets.tar.gz'] + (['signing.tar.gz'] if WANT_SIGNING else [])):
    path = fetch_asset(name, name)
    extract(name, path)
say('asset files after the base: %d' % count_files(os.path.join(DEST, 'assets')))

# ─────────────────────────── ٣) الطبقات قبل «الشجرة تكسب» ───────────────────────────
pre_layers = [r for r in LAYERS if r != 'layer4']
zip_paths = {}
for role in pre_layers:
    spec = by_role[role]
    name = spec['name']
    idx = int(role.replace('layer', ''))
    say('--- 3.%d) layer %s (%s)' % (idx, role, name))
    path = fetch_asset(name, 'layer-%d.zip' % idx)
    zip_paths[idx] = path
    extract(name, path)
    n = count_files(os.path.join(DEST, 'assets'))
    say('after layer %d (%s): %d asset files' % (idx, name, n))
    if idx == 1:
        for f in ('assets/stories-kids/kids_stories.json',
                  'assets/stories-kids/01/1.webp',
                  'assets/data/daily_ayah_366.json',
                  'assets/data/daily_hadith_366.json',
                  'assets/fonts/SubsetCJK-DroidSansFallback.ttf'):
            p = os.path.join(DEST, f)
            if not os.path.exists(p):
                fail('مفقود بعد الطبقة ١: ' + f)
            say('present: %s (%d bytes)' % (f, os.path.getsize(p)))
    if idx == 3:
        pages = 0
        base = os.path.join(DEST, 'assets/mushaf/pages')
        if os.path.isdir(base):
            pages = sum(1 for f in os.listdir(base) if f.startswith('p') and f.endswith('.webp'))
        say('mushaf pages after layer 3: %d' % pages)
        if pages != 604:
            fail('الطبقة ٣ خلّت %d صفحة مطبوعة بدل 604' % pages)

# ─────────────────────────── ٤) بوابة نصوص الحديث ───────────────────────────
if HADITH_GATE:
    say('--- 4) hadith text gate (read-only)')
    AR = '٠١٢٣٤٥٦٧٨٩'
    D = '0-9' + AR
    MARK = re.compile(r'\[\s*([%s]{1,4})\s*/\s*([%s]{1,4})\s*\]' % (D, D))
    WS = re.compile(r'[ \t\r\n\u00a0]{2,}')
    TAT = re.compile('\u0640')
    STARBOOKS = {'bukhari', 'tirmidhi'}
    root = os.path.join(DEST, 'assets/hadith')
    if not os.path.isdir(root):
        fail('assets/hadith مش موجود بعد الطبقات')
    man = json.load(open(os.path.join(root, 'manifest.json'), encoding='utf-8'))
    books = man.get('books', [])
    say('HADITH_PKG books=%d total_records=%s' % (len(books), man.get('total_records')))
    bad = 0
    for f in sorted(os.listdir(root)):
        if not f.endswith('.json.gz'):
            continue
        b = f[:-8]
        d = json.load(gzip.open(os.path.join(root, f), 'rt', encoding='utf-8'))
        tat = dbl = mk = 0
        for x in d:
            for k, v in x.items():
                if isinstance(v, str):
                    vals = [v]
                elif isinstance(v, dict):
                    vals = [vv for vv in v.values() if isinstance(vv, str)]
                else:
                    continue
                for v in vals:
                    tat += len(TAT.findall(v))
                    dbl += len(WS.findall(v))
                    mk += len(MARK.findall(v))
        so = 0
        if b in STARBOOKS:
            for x in d:
                t = x.get('text') or ''
                spans = [(m.start(), m.end()) for m in re.finditer(r'\{[^{}]*\}', t)]
                for m in re.finditer(r'\*', t):
                    if not any(st <= m.start() < en for st, en in spans):
                        so += 1
        ok = (tat == 0 and dbl == 0 and mk == 0 and so == 0)
        say('NORMALIZE %s spaces=%d tatweel=%d markers=%d stars_out=%d clean=%s'
            % (b, dbl, tat, mk, so, 'yes' if ok else 'NO'))
        if not ok:
            bad += 1
    say('NORMALIZE_RESULT: ' + ('PASS' if bad == 0 else 'FAIL (%d books)' % bad))
    if bad:
        fail('%d كتاب فيهم نص مش نظيف' % bad)

# ─────────────────────────── ٥) assets_override ───────────────────────────
say('--- 5) assets_override')
ovr = os.path.join(DEST, 'assets_override')
if not os.path.isdir(ovr):
    fail('assets_override مش موجود في الشجرة')
copied = 0
new_paths = []
replaced = 0
for base, _, files in os.walk(ovr):
    for f in sorted(files):
        src = os.path.join(base, f)
        rel = os.path.relpath(src, ovr)
        dst = os.path.join(DEST, 'assets', rel)
        existed = os.path.exists(dst)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
        copied += 1
        if existed:
            replaced += 1
        else:
            new_paths.append('assets/' + rel.replace(os.sep, '/'))
# **الأرقام بالاسم مش بالمجموع**: كل مسار جديد بيتطبع، عشان أي فرق في العدّ
# يبقى له اسم، مش رقم في الآخر محدش يعرف مصدره.
say('overrides copied: %d (new paths=%d, replaced existing=%d)'
    % (copied, len(new_paths), replaced))
for p_ in sorted(new_paths):
    say('   override NEW path: ' + p_)
amiri = os.path.join(DEST, 'assets/fonts/AmiriQuran-Regular.ttf')
if not os.path.exists(amiri):
    fail('assets/fonts/AmiriQuran-Regular.ttf مش موجود بعد الـoverrides')
asz = os.path.getsize(amiri)
say('assets/fonts/AmiriQuran-Regular.ttf: %d bytes' % asz)
if asz != 136920:
    fail('AmiriQuran-Regular.ttf %d بايت، والمتوقّع 136920' % asz)

ramadan = os.path.join(DEST, 'assets/ramadan/ramadan_content.json')
if os.path.exists(ramadan):
    rsz = os.path.getsize(ramadan)
    say('assets/ramadan/ramadan_content.json: %d bytes' % rsz)
    if rsz != 50126:
        fail('ramadan_content.json %d بايت، والمتوقّع 50126' % rsz)
    d = json.load(open(ramadan, encoding='utf-8'))
    secs = d['sections']
    items = [it for s in secs for it in (s.get('items') or s.get('entries') or [])]
    kinds = {}
    for it in items:
        kinds[it.get('kind')] = kinds.get(it.get('kind'), 0) + 1
    say('RAMADAN items=%d size=%d sections=%d kinds=%s' % (len(items), rsz, len(secs), kinds))
    bad = []
    ISNAD = re.compile(r'(حدثنا|أخبرنا|أنبأنا|حدثني)')
    for i, it in enumerate(items):
        if not (it.get('number') or it.get('quran_key')):
            bad.append('item %d has no hadith number and no ayah key' % i)
        if not (it.get('ref') or '').strip():
            bad.append('item %d has no source' % i)
        if ISNAD.search(it.get('text') or ''):
            bad.append('item %d has an isnad inside the matn' % i)
    if len(items) != 88:
        bad.append('items %d != 88' % len(items))
    if len(secs) != 10:
        bad.append('sections %d != 10' % len(secs))
    for b in bad[:10]:
        print('::error::' + b)
    if bad:
        fail('%d مشكلة في ramadan_content.json' % len(bad))

# ─────────────────────────── ٦) الشجرة تكسب ───────────────────────────
say('--- 6) the code tree wins over the layers')
tmp = os.path.join(WORKSPACE, '.src-assets')
if os.path.isdir(tmp):
    shutil.rmtree(tmp)
os.makedirs(tmp, exist_ok=True)
run(['tar', 'xzf', os.path.abspath(tarball), '-C', tmp, '--strip-components=1'])
src_assets = os.path.join(tmp, 'assets')
if not os.path.isdir(src_assets):
    fail('الشجرة مفيهاش assets/ — مفيش حاجة تكسب')
dst_assets = os.path.join(DEST, 'assets')
for base, _, files in os.walk(src_assets):
    rel_dir = os.path.relpath(base, src_assets)
    target = os.path.join(dst_assets, rel_dir) if rel_dir != '.' else dst_assets
    os.makedirs(target, exist_ok=True)
    for f in files:
        shutil.copyfile(os.path.join(base, f), os.path.join(target, f))
say('assets files after overrides and the re-apply: %d' % count_files(dst_assets))
shutil.rmtree(tmp, ignore_errors=True)

# ─────────────────────────── ٧) الطبقة الرابعة ───────────────────────────
if 'layer4' in LAYERS:
    spec = by_role['layer4']
    name = spec['name']
    say('--- 7) layer 4 (%s) AFTER the code tree wins' % name)
    path = fetch_asset(name, 'layer-4.zip')
    zip_paths[4] = path
    entry = 'assets/hadith/grades_final.jsonl'
    with zipfile.ZipFile(path) as z:
        zs = hashlib.sha256(z.read(entry)).hexdigest()
    tree_path = os.path.join(DEST, entry)
    ts = sha256_of(tree_path) if os.path.exists(tree_path) else '(missing)'
    say('layer4_before: tree=%s zip=%s differs=%s' % (ts, zs, 'yes' if zs != ts else 'NO'))
    if zs == ts:
        fail('الطبقة الرابعة مطابقة للشجرة — مابتغيّرش حاجة')
    extract(name, path)
    got = sha256_of(tree_path)
    rows = sum(1 for _ in open(tree_path, 'rb'))
    nbytes = os.path.getsize(tree_path)
    say('grades_final.jsonl: bytes=%d sha=%s rows=%d' % (nbytes, got, rows))
    # **المحتوى المفروض من الجدول** (بصمة الملف جوه الحزمة، مش بصمة الحزمة نفسها).
    want = spec.get('content')
    if not want:
        fail('%s معرّفة layer4 من غير content في %s — البصمة المفروضة ناقصة' % (name, TABLE))
    if nbytes != want['bytes']:
        fail('grades_final.jsonl %d بايت، والجدول بيقول %d' % (nbytes, want['bytes']))
    if got != want['sha256']:
        fail('grades_final.jsonl sha256=%s، والجدول بيقول %s' % (got, want['sha256']))
    if 'rows' in want and rows != want['rows']:
        fail('grades_final.jsonl %d صف، والجدول بيقول %d' % (rows, want['rows']))
    say('layer 4 applied: bytes+sha+rows مطابقة للجدول')

say('assets files after everything: %d' % count_files(dst_assets))

# ─────────────────────────── ٨) الجرد والأرقام ───────────────────────────
say('--- 8) layer audit against the final tree (git log from the same commit)')
import datetime

git_dates = {}


def git_date(rel):
    """تاريخ آخر كوميت لمس المسار ده في الكوميت اللي بيتبني. '' يعني مش متتبَّع."""
    if rel not in git_dates:
        git_dates[rel] = subprocess.run(
            ['git', '-C', HIST, 'log', '-1', '--format=%cI', sha, '--', rel],
            capture_output=True, text=True).stdout.strip()
    return git_dates[rel]


ok_all = True
for idx in sorted(zip_paths):
    path = zip_paths[idx]
    files = over = diff = diff_untracked = 0
    tracked = untracked = layer_newer = 0
    newer_sample = []
    diff_newer = []
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            files += 1
            rel = info.filename
            zd = datetime.datetime(*info.date_time).isoformat()
            rd = git_date(rel)
            if rd:
                tracked += 1
                if zd > rd:
                    layer_newer += 1
                    if len(newer_sample) < 5:
                        newer_sample.append('%s (layer %s > repo %s)' % (rel, zd, rd))
            else:
                untracked += 1
            fp = os.path.join(DEST, rel)
            if not os.path.exists(fp):
                continue
            over += 1
            if hashlib.sha256(z.read(info)).hexdigest() != sha256_of(fp):
                diff += 1
                if not rd:
                    diff_untracked += 1
                # **الحارس:** الملف ده الطبقة مختلفة فيه عن الشجرة النهائية،
                # ولو الطبقة أحدث من الريبو يبقى تحديثها اتلغى بصمت. ده اللي
                # بيمنع البناء (مش إشارة). التاريخ على كل الملفات بيتطبع بس.
                if rd and zd > rd:
                    diff_newer.append((rel, zd, rd))
    name = by_role['layer%d' % idx]['name']
    say('layer %d (%s): files=%d overridden=%d different=%d diff_untracked=%d '
        'tracked=%d untracked=%d repoNewer=%d layerNewer=%d'
        % (idx, name, files, over, diff, diff_untracked, tracked, untracked, tracked - layer_newer, layer_newer))
    for s in newer_sample:
        say('   layer newer than the repo (informational): ' + s)
    blocked = [(r, zd, rd) for (r, zd, rd) in diff_newer if r not in ALLOW_NEWER]
    allowed = [(r, zd, rd) for (r, zd, rd) in diff_newer if r in ALLOW_NEWER]
    say('layer %d guard: different=%d newer_in_layer=%d allowlisted=%d blocked=%d'
        % (idx, diff, len(diff_newer), len(allowed), len(blocked)))
    for (r, zd, rd) in allowed:
        say('   allowlisted (reviewed): %s (layer %s > repo %s)' % (r, zd, rd))
    for (r, zd, rd) in blocked:
        print('::error::الطبقة %d فيها %s أحدث من الريبو (%s > %s) ومحتواه مختلف — تحديثها اتلغى' % (idx, r, zd, rd))
    if blocked:
        fail('الطبقة %d: %d ملف أحدث في الطبقة ومحتواه مختلف (أول واحد: %s)' % (idx, len(blocked), blocked[0][0]))
    exp = EXPECTED_DIFF.get(str(idx))
    if exp is not None:
        mark = 'ok' if diff == exp else 'MISMATCH'
        say('baseline for layer %d: expected %d, got %d (%s)' % (idx, exp, diff, mark))
        if diff != exp and str(idx) in STRICT:
            ok_all = False

if not ok_all:
    fail('عدد الملفات المختلفة مختلف عن الـbaseline في طبقة مقيَّدة (strict=%s)' % ','.join(sorted(STRICT)))

say('SETUP-ASSETS OK')
write_report()
if os.environ.get('GITHUB_OUTPUT'):
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as f:
        f.write('source_sha=%s\n' % sha)
        f.write('report=%s\n' % REPORT_PATH)
