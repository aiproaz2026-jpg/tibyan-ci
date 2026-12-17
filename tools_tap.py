"""يطبع مركز حدود أول عنصر في `uiautomator dump` نصه فيه الكلمة المطلوبة.

الاستخدام:
  python3 tools_tap.py ui.xml "المزيد"          # يطبع "x y"
  python3 tools_tap.py ui.xml --first-row       # أول صف قابل للضغط تحت الهيدر

بيرجّع كود 1 لو مالقاش حاجة، عشان السكربت يعرف إن اللمسة مش هتحصل.
"""
import re
import sys
import xml.etree.ElementTree as ET

BOUNDS = re.compile(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]')


def center(node):
    m = BOUNDS.search(node.get('bounds', ''))
    if not m:
        return None
    x1, y1, x2, y2 = (int(v) for v in m.groups())
    return ((x1 + x2) // 2, (y1 + y2) // 2, x1, y1, x2, y2)


def main() -> int:
    if len(sys.argv) < 3:
        print('usage: tools_tap.py <ui.xml> <needle|--first-row>')
        return 2
    path, needle = sys.argv[1], sys.argv[2]
    try:
        tree = ET.parse(path)
    except Exception as exc:  # noqa: BLE001 - الملف ممكن يكون ناقص
        print('parse error: %s' % exc, file=sys.stderr)
        return 1
    nodes = list(tree.iter('node'))

    if needle == '--first-row':
        # أول عنصر قابل للضغط وتحت الشريط العلوي وفيه مساحة كافية للّمس.
        rows = []
        for n in nodes:
            if n.get('clickable') != 'true':
                continue
            c = center(n)
            if not c:
                continue
            x, y, x1, y1, x2, y2 = c
            if y < 200 or (y2 - y1) < 60 or (x2 - x1) < 200:
                continue
            rows.append((y, x))
        if not rows:
            return 1
        rows.sort()
        print('%d %d' % (rows[0][1], rows[0][0]))
        return 0

    hits = []
    for n in nodes:
        text = (n.get('text') or '') + ' ' + (n.get('content-desc') or '')
        if needle in text:
            c = center(n)
            if c:
                hits.append(c)
    if not hits:
        return 1
    # --last: آخر تطابق (الحوارات بتترسم آخر الشجرة، فده بيختار زرار الحوار)
    if '--y-lt' in sys.argv:
        lim = int(sys.argv[sys.argv.index('--y-lt') + 1])
        hits = [h for h in hits if h[1] < lim] or hits
    if '--y-gt' in sys.argv:
        lim = int(sys.argv[sys.argv.index('--y-gt') + 1])
        hits = [h for h in hits if h[1] > lim] or hits
    c = hits[-1] if '--last' in sys.argv else hits[0]
    print('%d %d' % (c[0], c[1]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
