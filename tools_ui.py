"""يطبع نصوص وعناصر `uiautomator dump` عشان نعرف الشاشة فيها إيه.

الاستخدام: python3 tools_ui.py ui.xml
"""
import sys
import xml.etree.ElementTree as ET


def main() -> int:
    try:
        tree = ET.parse(sys.argv[1])
    except Exception as exc:  # noqa: BLE001
        print('no dump: %s' % exc)
        return 1
    for node in tree.iter('node'):
        text = (node.get('text') or '').strip()
        desc = (node.get('content-desc') or '').strip()
        label = text or desc
        if not label:
            continue
        print('  NODE %r %s clk=%s' % (label[:70], node.get('bounds'), node.get('clickable')))
    return 0


if __name__ == '__main__':
    sys.exit(main())
