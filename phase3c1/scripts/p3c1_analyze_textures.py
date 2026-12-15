#!/usr/bin/env python3
"""Phase 3C.1 STEP 1 — texture investigation (pure python + PIL, no numpy).

Analyses the awakened diffuse/spec/normal sources (PNG) and the shipped DDS
mip0 to locate the grey edge band and determine the affected scope.
"""
from PIL import Image

SRC = '/home/archeage/AAemu/lineage/baium/awakened_static'
DDS = '/home/archeage/AAemu/lineage/baium/awakened_boss'

def chroma(p):
    return max(p[0], p[1], p[2]) - min(p[0], p[1], p[2])

def classify(rgb):
    r, g, b = rgb
    c = max(r, g, b) - min(r, g, b)
    lum = (r * 299 + g * 587 + b * 114) // 1000
    if c < 24:
        return 'grey' if lum >= 40 else 'dark-grey'
    return 'warm' if r >= b else 'cool'

def coarse_map(im, label, block=64):
    w, h = im.size
    px = im.load()
    print(f'\n== {label}: coarse {block}px block map (rows=y, cols=x) ==')
    print('   legend: G=grey  g=dark-grey  W=warm  w=cool  .=near-black  #=alpha<128 majority')
    for by in range(0, h, block):
        row = []
        for bx in range(0, w, block):
            cnt = {}
            alpha_low = 0
            n = 0
            for yy in range(by, min(by + block, h), 4):
                for xx in range(bx, min(bx + block, w), 4):
                    p = px[xx, yy]
                    n += 1
                    if len(p) == 4 and p[3] < 128:
                        alpha_low += 1
                    if p[0] + p[1] + p[2] < 30:
                        cnt['.'] = cnt.get('.', 0) + 1
                        continue
                    k = classify(p[:3])
                    cnt[k] = cnt.get(k, 0) + 1
            if alpha_low * 4 >= n:
                row.append('#')
                continue
            best = max(cnt, key=cnt.get) if cnt else '.'
            row.append(best)
        print(f'{by:4d} ' + ''.join(row))

def stats(im, label):
    w, h = im.size
    px = im.load()
    n = w * h
    sr = sg = sb = sa = 0
    chroma_sum = 0
    grey_n = 0
    alpha_low = 0
    step = 2  # sample every 2nd pixel in each axis for speed (25% of pixels)
    sn = 0
    for yy in range(0, h, step):
        for xx in range(0, w, step):
            p = px[xx, yy]
            sn += 1
            sr += p[0]; sg += p[1]; sb += p[2]
            if len(p) == 4:
                sa += p[3]
                if p[3] < 128:
                    alpha_low += 1
            chroma_sum += chroma(p)
            if chroma(p) < 24:
                grey_n += 1
    print(f'\n== {label} ==  size={w}x{h} mode={im.mode} sampled={sn}')
    print(f'  mean RGB=({sr/sn:.1f},{sg/sn:.1f},{sb/sn:.1f})  mean chroma={chroma_sum/sn:.1f}')
    if len(im.getbands()) == 4:
        print(f'  mean alpha={sa/sn:.1f}  alpha<128: {alpha_low/sn*100:.2f}%')
    print(f'  low-chroma(<24) pixels: {grey_n/sn*100:.2f}%')

def grey_regions(im, label, chroma_thr=24, lum_min=40):
    """Locate connected-ish grey bands: row/column projections + bbox of grey pixels."""
    w, h = im.size
    px = im.load()
    xs, ys = [], []
    row_hits = [0] * h
    col_hits = [0] * w
    for yy in range(h):
        for xx in range(w):
            p = px[xx, yy]
            c = max(p[0], p[1], p[2]) - min(p[0], p[1], p[2])
            lum = (p[0] * 299 + p[1] * 587 + p[2] * 114) // 1000
            if c < chroma_thr and lum >= lum_min:
                xs.append(xx); ys.append(yy)
                row_hits[yy] += 1
                col_hits[xx] += 1
    print(f'\n== {label}: grey-pixel geometry (chroma<{chroma_thr}, lum>={lum_min}) ==')
    if not xs:
        print('  NONE')
        return
    print(f'  count={len(xs)} ({len(xs)/(w*h)*100:.2f}%)')
    print(f'  bbox x[{min(xs)}..{max(xs)}] y[{min(ys)}..{max(ys)}]')
    # dominant bands: rows/cols with >25% grey coverage
    rb = [(i, c) for i, c in enumerate(row_hits) if c > w * 0.25]
    cb = [(i, c) for i, c in enumerate(col_hits) if c > h * 0.25]
    def ranges(hits):
        out = []
        for i, _ in hits:
            if out and i == out[-1][1] + 1:
                out[-1][1] = i
            else:
                out.append([i, i])
        return out
    print(f'  full-width grey row bands: {ranges(rb)}')
    print(f'  full-height grey col bands: {ranges(cb)}')

for name in ['t00_df', 't01_df', 't00_spec', 't01_spec', 'ddn']:
    im = Image.open(f'{SRC}/baium_awakened_static_{name}.png')
    if im.mode != 'RGBA':
        im = im.convert('RGBA')
    stats(im, f'PNG {name}')
    grey_regions(im, f'PNG {name}')

# DDS mip0 cross-check (what actually ships)
for name in ['baium_awake_t00_df', 'baium_awake_t01_df']:
    im = Image.open(f'{DDS}/{name}.dds').convert('RGBA')
    stats(im, f'DDS mip0 {name}')
    grey_regions(im, f'DDS mip0 {name}')

# coarse map only for the two diffuses
for name in ['t00_df', 't01_df']:
    im = Image.open(f'{SRC}/baium_awakened_static_{name}.png').convert('RGBA')
    coarse_map(im, f'PNG {name}')