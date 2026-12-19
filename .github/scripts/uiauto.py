import re
import sys


def load(path='ui.xml'):
    try:
        return open(path, encoding='utf-8', errors='ignore').read()
    except Exception:
        return ''


def _nodes(xml):
    for m in re.finditer(r'<node[^>]*>', xml):
        tag = m.group(0)
        t = re.search(r'text="([^"]*)"', tag)
        c = re.search(r'content-desc="([^"]*)"', tag)
        b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', tag)
        if not b:
            continue
        yield (t.group(1) if t else ''), (c.group(1) if c else ''), b


def find(xml, label):
    # المطابقة الحرفية الأول: نص الرسالة ممكن يحتوي الكلمة نفسها (زي «Allow … to
    # send you notifications?») وإحنا عايزين الزرار مش الرسالة.
    for text, desc, b in _nodes(xml):
        if text.strip() == label or desc.strip() == label:
            x1, y1, x2, y2 = map(int, b.groups())
            return (x1 + x2) // 2, (y1 + y2) // 2
    for text, desc, b in _nodes(xml):
        if label in text or label in desc:
            x1, y1, x2, y2 = map(int, b.groups())
            return (x1 + x2) // 2, (y1 + y2) // 2
    return None


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'texts'
    xml = load(sys.argv[2] if len(sys.argv) > 2 else 'ui.xml')
    if cmd == 'find':
        label = sys.argv[3]
        hit = find(xml, label)
        print('%d %d' % hit if hit else '')
        return 0 if hit else 1
    texts = [m.group(1) for m in re.finditer(r'text="([^"]+)"', xml)]
    descs = [m.group(1) for m in re.finditer(r'content-desc="([^"]+)"', xml)]
    print('TEXT: ' + ' | '.join(texts[:60]))
    print('DESC: ' + ' | '.join(descs[:40]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
