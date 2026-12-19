#!/usr/bin/env python3
"""يلاقي بانر «ركن الأطفال» في لقطة الرئيسية ويرجّع إحداثي الضغط.

التطبيق Flutter ومابيطلّعش semantics، فمفيش عناصر نضغط عليها بالاسم. البانر
لونه أخضر ثابت (11,106,93) وبيبان كشريط عريض حواليه خلفية كريمي — الشريط ده
بيتميز عن الهيدر العلوي إنه مش واخد عرض الشاشة كله (في هامش كريمي على الشمال).
السيناريو: ننزل في الرئيسية خطوة صغيرة كل مرة لحد ما الشريط يتلقط.
"""
import sys
from PIL import Image

GREEN = (11, 106, 93)
TOL = 14


def near(a, b, tol=TOL):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def cream(p):
    r, g, b = p
    return r > 195 and g > 190 and b > 170


def main(path):
    im = Image.open(path).convert('RGB')
    w, h = im.size
    rows = []
    for y in range(0, h, 2):
        left = im.getpixel((6, y))
        mid = im.getpixel((w // 2, y))
        if cream(left) and near(mid, GREEN):
            rows.append(y)
    if not rows:
        return 1
    # أطول مقطع متصل = البانر (مش صدفة بكسل).
    best, cur = [rows[0]], [rows[0]]
    for y in rows[1:]:
        if y - cur[-1] <= 4:
            cur.append(y)
        else:
            if len(cur) > len(best):
                best = cur
            cur = [y]
    if len(cur) > len(best):
        best = cur
    if len(best) < 20:  # أقل من ~40 بكسل ارتفاع = مش بانر
        return 1
    y = (best[0] + best[-1]) // 2
    print('%d %d %d' % (w // 2, y, best[-1] - best[0]))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
