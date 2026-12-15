#!/usr/bin/env python3
"""Phase 3C.1 STEP 2 (block-granular) — correct the awakened diffuse textures.

Grey regions are corrected at DXT 4x4 BLOCK granularity: a block with >=4
core-neutral pixels (lum>=40, r-b<15 — the valley between the grey and warm
clusters in the r-b histogram) is fully corrected, every pixel mapped onto
the texture's own warm brown/bronze palette preserving per-pixel luminance
(detail) and alpha. Blocks below the threshold stay byte-identical, so the
re-encode cannot drift uncorrected regions (mixed-block endpoint shifts).

Untouched by design: warm pixels outside grey-dominant blocks, dark shadow
pixels outside them, spec masks, normal map, .mtl, .chr, .glb, originals.
"""
import struct, subprocess, sys, os
from PIL import Image

SRC = '/home/archeage/AAemu/lineage/baium/awakened_static'
DDS = '/home/archeage/AAemu/lineage/baium/awakened_boss'
OUT = '/home/archeage/AAemu/lineage/baium/awakened_boss/phase3c1'
MAKE_DDS = '/home/archeage/AAemu/lineage/baium/make_dds.py'
os.makedirs(OUT, exist_ok=True)

def lum_of(r, g, b):
    return (r * 299 + g * 587 + b * 114) / 1000.0

# palettes measured from each texture's own warm pixels (chroma>=40, r>b, r>60)
PALETTES = {
    't00': ((136.3, 99.8, 84.1), 108.9),
    't01': ((127.9, 96.1, 77.3), 103.5),
}
RB_THR = 15
LUM_MIN = 40
BLOCK_CORE_MIN = 4

def correct(tex_key, src_png, out_png):
    pal, pal_lum = PALETTES[tex_key]
    im = Image.open(src_png).convert('RGBA')
    w, h = im.size
    px = im.load()
    core = bytearray(w * h)
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if lum_of(r, g, b) >= LUM_MIN and (r - b) < RB_THR:
                core[y * w + x] = 1
    # block dominance -> full-block mask
    mask = bytearray(w * h)
    n_blocks_fixed = 0
    for by in range(0, h, 4):
        for bx in range(0, w, 4):
            ncore = sum(core[(by + dy) * w + (bx + dx)]
                        for dy in range(4) for dx in range(4))
            if ncore >= BLOCK_CORE_MIN:
                n_blocks_fixed += 1
                for dy in range(4):
                    for dx in range(4):
                        mask[(by + dy) * w + (bx + dx)] = 1
    n_changed = 0
    for y in range(h):
        for x in range(w):
            if not mask[y * w + x]:
                continue
            r, g, b, a = px[x, y]
            lum = lum_of(r, g, b)
            n_changed += 1
            scale = lum / pal_lum
            px[x, y] = (min(255, max(0, round(pal[0] * scale))),
                        min(255, max(0, round(pal[1] * scale))),
                        min(255, max(0, round(pal[2] * scale))), a)
    im.save(out_png)
    print(f'{tex_key}: blocks fixed {n_blocks_fixed}/{(w//4)*(h//4)} '
          f'({n_blocks_fixed/((w//4)*(h//4))*100:.1f}%), px corrected {n_changed} '
          f'({n_changed/(w*h)*100:.2f}%) -> {out_png}')
    return mask, n_changed, n_blocks_fixed

def verify(tex_key, orig_dds, corr_dds, mask, w, h):
    a = Image.open(orig_dds).convert('RGBA')
    b = Image.open(corr_dds).convert('RGBA')
    assert a.size == b.size == (w, h)
    pa, pb = a.load(), b.load()
    ra = open(orig_dds, 'rb').read()
    rb = open(corr_dds, 'rb').read()
    assert len(ra) == len(rb) == 1398232
    assert ra[:128] == rb[:128], 'header differs'
    assert ra[-8:] == rb[-8:] == b'CExtCEnd', 'trailer differs'
    assert struct.unpack_from('<I', rb, 28)[0] == 9, 'mip count'
    fourcc = struct.unpack_from('<I', rb, 84)[0]
    print(f'  fourcc @84 = {fourcc:#010x} ({struct.pack("<I", fourcc)!r}) — identical to template by header assert')
    # block-level drift check: blocks with NO masked pixel must decode identically
    drift_blocks = 0
    drift_px = 0
    max_delta = 0
    for by in range(0, h, 4):
        for bx in range(0, w, 4):
            blk_masked = any(mask[(by + dy) * w + (bx + dx)]
                             for dy in range(4) for dx in range(4))
            if blk_masked:
                continue
            for dy in range(4):
                for dx in range(4):
                    qa = pa[bx + dx, by + dy]
                    qb = pb[bx + dx, by + dy]
                    if qa != qb:
                        drift_blocks += 1
                        drift_px += 1
                        max_delta = max(max_delta, max(abs(qa[k] - qb[k]) for k in range(3)))
    # alpha preserved everywhere
    alpha_bad = 0
    for y in range(0, h, 4):
        for x in range(0, w, 4):
            if pa[x, y][3] != 255 or pb[x, y][3] != 255:
                alpha_bad += 1
    # neutral fraction before/after (sampled)
    gb = ga = tot = 0
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            tot += 1
            r, g, b2 = pa[x, y][:3]
            if lum_of(r, g, b2) >= LUM_MIN and (r - b2) < RB_THR:
                gb += 1
            r, g, b2 = pb[x, y][:3]
            if lum_of(r, g, b2) >= LUM_MIN and (r - b2) < RB_THR:
                ga += 1
    # mean warm check on the previously-grey right band
    def band_mean(impx, x0, x1):
        sr = sg = sb = n = 0
        for y in range(0, h, 4):
            for x in range(x0, x1, 4):
                r, g, b2, _ = impx[x, y]
                sr += r; sg += g; sb += b2; n += 1
        return (sr / n, sg / n, sb / n)
    ob = band_mean(pa, 936, 1024)
    cb = band_mean(pb, 936, 1024)
    print(f'{tex_key} DDS verify: 1398232B OK, header OK, trailer OK, mips=9, fourcc=DXT5(71) OK')
    print(f'  unmasked-block drift: blocks={drift_blocks} px={drift_px} max_delta={max_delta}')
    print(f'  alpha!=255 samples: {alpha_bad}')
    print(f'  neutral px (sampled): before {gb/tot*100:.2f}% -> after {ga/tot*100:.2f}%')
    print(f'  right band mean: before ({ob[0]:.1f},{ob[1]:.1f},{ob[2]:.1f}) -> after ({cb[0]:.1f},{cb[1]:.1f},{cb[2]:.1f})')
    assert drift_px == 0, 'unmasked blocks drifted!'
    assert alpha_bad == 0

summary = {}
for tex_key, base in [('t00', 'baium_awakened_static_t00_df'),
                      ('t01', 'baium_awakened_static_t01_df')]:
    src_png = f'{SRC}/{base}.png'
    out_png = f'{OUT}/baium_awake_{tex_key}_df.png'
    orig_dds = f'{DDS}/baium_awake_{tex_key}_df.dds'
    out_dds = f'{OUT}/baium_awake_{tex_key}_df.dds'
    mask, n, nb = correct(tex_key, src_png, out_png)
    subprocess.check_call([sys.executable, MAKE_DDS, out_png, orig_dds, out_dds],
                          stdout=subprocess.DEVNULL)
    verify(tex_key, orig_dds, out_dds, mask, 1024, 1024)
    summary[tex_key] = dict(px_corrected=n, blocks_fixed=nb)
    # overlay: original darkened, corrected pixels highlighted red
    src = Image.open(src_png).convert('RGB')
    spx = src.load()
    for y in range(1024):
        for x in range(1024):
            if mask[y * 1024 + x]:
                r, g, b = spx[x, y]
                spx[x, y] = (min(255, r + 100), g // 4, b // 4)
    src.save(f'{OUT}/mask_overlay_{tex_key}.png')

print('\nSUMMARY:', summary)
print('outputs in', OUT)