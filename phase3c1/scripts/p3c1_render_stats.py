#!/usr/bin/env python3
"""Phase 3C.1 STEP 3 — statistical render validation (vision encoder down).

Same method as Phase 3C: background-subtracted content statistics per view.
Before = awakened_boss/render_*.png (original diffuses), After = phase3c1/.
Warm criterion: per-pixel (r - b) >= 15 on content pixels.
"""
from PIL import Image

BEF = '/home/archeage/AAemu/lineage/baium/awakened_boss'
AFT = '/home/archeage/AAemu/lineage/baium/awakened_boss/phase3c1'
VIEWS = ['front', 'side', 'rear', 'threequarter']

def bg_color(im):
    """Dominant border colour = background."""
    px = im.load()
    w, h = im.size
    from collections import Counter
    c = Counter()
    for x in range(0, w, 7):
        for y in (2, 3, h - 3, h - 2):
            c[px[x, y][:3]] += 1
    for y in range(0, h, 7):
        for x in (2, 3, w - 3, w - 2):
            c[px[x, y][:3]] += 1
    return c.most_common(1)[0][0]

def stats(path):
    im = Image.open(path).convert('RGB')
    px = im.load()
    w, h = im.size
    bg = bg_color(im)
    n = w * h
    content = 0
    sr = sg = sb = 0
    warm = 0
    rb_sum = 0
    bbox = [w, h, 0, 0]
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            r, g, b = px[x, y]
            d = abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2])
            if d > 40:
                content += 1
                sr += r; sg += g; sb += b
                rb = r - b
                rb_sum += rb
                if rb >= 15 and r >= g:
                    warm += 1
                if x < bbox[0]: bbox[0] = x
                if y < bbox[1]: bbox[1] = y
                if x > bbox[2]: bbox[2] = x
                if y > bbox[3]: bbox[3] = y
    tot = content * 4  # sampled every 2nd px
    if content == 0:
        return None
    return dict(bg=bg, content_pct=tot / n * 100,
                mean=(sr / content, sg / content, sb / content),
                mean_rb=rb_sum / content,
                warm_pct=warm / content * 100,
                bbox=bbox)

print(f'{"view":<14}{"when":<7}{"content%":>9}{"meanRGB":>18}{"r-b":>6}{"warm%":>7}  bbox')
for v in VIEWS:
    for tag, base in [('BEF', BEF), ('AFT', AFT)]:
        s = stats(f'{base}/render_{v}.png')
        m = s['mean']
        print(f'{v:<14}{tag:<7}{s["content_pct"]:>8.1f}%'
              f'({m[0]:6.1f},{m[1]:6.1f},{m[2]:6.1f})'
              f'{s["mean_rb"]:>6.1f}{s["warm_pct"]:>6.1f}%  {s["bbox"]}')
    print()