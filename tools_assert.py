"""يتأكد إن نص معيّن ظاهر في `uiautomator dump`.

الاستخدام: python3 tools_assert.py ui.xml "فهرس الأبواب"
كود الخروج 0 لو النص موجود، و1 لو مش موجود.
"""
import sys
import xml.etree.ElementTree as ET


def main() -> int:
    if len(sys.argv) < 3:
        print('usage: tools_assert.py <ui.xml> <needle>')
        return 2
    path, needle = sys.argv[1], sys.argv[2]
    try:
        tree = ET.parse(path)
    except Exception as exc:  # noqa: BLE001
        print('parse error: %s' % exc)
        return 1
    for node in tree.iter('node'):
        text = (node.get('text') or '') + ' ' + (node.get('content-desc') or '')
        if needle in text:
            print('found: %s' % needle)
            return 0
    print('missing: %s' % needle)
    return 1


if __name__ == '__main__':
    sys.exit(main())
