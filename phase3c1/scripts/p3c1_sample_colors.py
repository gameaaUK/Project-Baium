#!/usr/bin/env python3
"""Phase 3C.1 — sample actual colours of the grey regions vs warm palette,
in the awakened diffuses AND the L2 _sp sources, to fix the correction scope
and palette. Pure python + PIL."""
from PIL import Image

SRC = '/home/archeage/AAemu/lineage/baium/awakened_static'
L2 = '/home/archeage/AAemu/lineage/baium'

def region_stats(im, box, label):
    px = im.load()
    x0, y0, x1, y1 = box
    n = 0; sr = sg = sb = 0
    chromas = []
    lums = []
    for y in range(y0, y1):
        for x in range(x0, x1):
            r, g, b = px[x, y][:3]
            n += 1
            sr += r; sg += g; sb += b
            chromas.append(max(r, g, b) - min(r, g, b))
            lums.append((r * 299 + g * 587 + b * 114) // 1000)
    chromas.sort(); lums.sort()
    print(f'  {label}: n={n} mean=({sr/n:.1f},{sg/n:.1f},{sb/n:.1f}) '
          f'chroma p50={chromas[n//2]} p90={chromas[int(n*0.9)]} '
          f'lum p10={lums[n//10]} p50={lums[n//2]} p90={lums[int(n*0.9)]}')

def warm_palette(im, label):
    px = im.load()
    w, h = im.size
    sr = sg = sb = n = 0
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            r, g, b = px[x, y][:3]
            c = max(r, g, b) - min(r, g, b)
            if c >= 40 and r >= b and r > 60:
                sr += r; sg += g; sb += b; n += 1
    if n:
        print(f'  {label} warm palette (chroma>=40,r>b,r>60): mean=({sr/n:.1f},{sg/n:.1f},{sb/n:.1f}) n={n}')
    else:
        print(f'  {label} warm palette: NONE')

for name in ['baium_awakened_static_t00_df', 'baium_awakened_static_t01_df']:
    im = Image.open(f'{SRC}/{name}.png').convert('RGBA')
    print(f'\n== {name} ==')
    region_stats(im, (936, 0, 1024, 1024), 'right edge band x936-1023')
    region_stats(im, (951, 0, 1024, 1024), 'right band x951-1023 (u>=0.928)')
    region_stats(im, (0, 43, 1024, 239), 'row band y43-238')
    region_stats(im, (0, 268, 1024, 387), 'row band y268-386')
    region_stats(im, (124, 0, 204, 1024), 'col band x124-203')
    region_stats(im, (589, 0, 607, 1024), 'col band x589-606')
    region_stats(im, (644, 0, 661, 1024), 'col band x644-660')
    region_stats(im, (0, 0, 256, 256), 'top-left quadrant')
    region_stats(im, (525, 132, 691, 477), 'centre band u.513-.674 v.129-.465')
    region_stats(im, (300, 500, 700, 900), 'centre-lower (warm ref)')
    warm_palette(im, name)
    # grey-mask pixel mean (chroma<24, lum>=40)
    px = im.load()
    sr = sg = sb = n = 0
    for y in range(0, 1024, 2):
        for x in range(0, 1024, 2):
            r, g, b = px[x, y][:3]
            c = max(r, g, b) - min(r, g, b)
            lum = (r * 299 + g * 587 + b * 114) // 1000
            if c < 24 and lum >= 40:
                sr += r; sg += g; sb += b; n += 1
    if n:
        print(f'  grey-mask mean (chroma<24,lum>=40): ({sr/n:.1f},{sg/n:.1f},{sb/n:.1f}) n={n}')

# L2 _sp sources — do the bands exist at source?
for name in ['baium_t00_sp', 'baium_t01_sp']:
    im = Image.open(f'{L2}/{name}.png').convert('RGBA')
    print(f'\n== L2 source {name} ==  size={im.size}')
    region_stats(im, (936, 0, 1024, 1024), 'right edge band x936-1023')
    region_stats(im, (0, 43, 1024, 239), 'row band y43-238')
    # alpha distribution
    px = im.load()
    lo = hi = 0
    for y in range(0, 1024, 4):
        for x in range(0, 1024, 4):
            if px[x, y][3] < 128: lo += 1
            else: hi += 1
    print(f'  alpha<128: {lo/(lo+hi)*100:.1f}%  >=128: {hi/(lo+hi)*100:.1f}%')
    # RGB mean of high-alpha pixels
    sr = sg = sb = n = 0
    for y in range(0, 1024, 2):
        for x in range(0, 1024, 2):
            r, g, b, a = px[x, y]
            if a >= 128:
                sr += r; sg += g; sb += b; n += 1
    if n:
        print(f'  high-alpha RGB mean: ({sr/n:.1f},{sg/n:.1f},{sb/n:.1f}) n={n}')