#!/usr/bin/env python3
"""Phase 3C.1 — before/after comparison images (textures + renders + band zoom)."""
from PIL import Image, ImageDraw

LB = '/home/archeage/AAemu/lineage/baium'
BEF_DDS = f'{LB}/awakened_boss'
AFT = f'{LB}/awakened_boss/phase3c1'
SRC = f'{LB}/awakened_static'

def label(img, text, pos=(8, 6), fill=(255, 255, 255)):
    d = ImageDraw.Draw(img)
    d.rectangle([pos[0] - 4, pos[1] - 3, pos[0] + 8 * len(text) + 6, pos[1] + 16],
                fill=(0, 0, 0))
    d.text(pos, text, fill=fill)
    return img

# ---------- 1. texture comparison (2 rows x 3 cols, 512px tiles) ----------
T = 512
canvas = Image.new('RGB', (T * 3 + 40, T * 2 + 70), (18, 18, 22))
d = ImageDraw.Draw(canvas)
rows = [('t00_df', 'baium_awakened_static_t00_df.png', 'baium_awake_t00_df.dds'),
        ('t01_df', 'baium_awakened_static_t01_df.png', 'baium_awake_t01_df.dds')]
for ri, (key, src_png, dds) in enumerate(rows):
    y0 = 34 + ri * (T + 18)
    orig = Image.open(f'{SRC}/{src_png}').convert('RGB').resize((T, T), Image.LANCZOS)
    corr = Image.open(f'{AFT}/baium_awake_{key}.png').convert('RGB').resize((T, T), Image.LANCZOS)
    # render the ORIGINAL dds for a true shipped-pixel baseline
    orig_dds = Image.open(f'{BEF_DDS}/{dds}').convert('RGB').resize((T, T), Image.LANCZOS)
    mask = Image.open(f'{AFT}/mask_overlay_{key.split("_")[0]}.png').convert('RGB').resize((T, T), Image.LANCZOS)
    canvas.paste(orig_dds, (10, y0))
    canvas.paste(corr, (T + 20, y0))
    canvas.paste(mask, (T * 2 + 30, y0))
    label(canvas, f'{key}: ORIGINAL (shipped DDS)', (14, y0 - 26))
    label(canvas, f'{key}: CORRECTED', (T + 24, y0 - 26))
    label(canvas, f'{key}: corrected region (mask)', (T * 2 + 34, y0 - 26))
canvas.save(f'{AFT}/compare_textures.png')
print('wrote compare_textures.png')

# ---------- 2. render comparison (2 rows x 4 cols, 450px tiles) ----------
R = 450
views = ['front', 'side', 'rear', 'threequarter']
canvas2 = Image.new('RGB', (R * 4 + 50, R * 2 + 80), (18, 18, 22))
d2 = ImageDraw.Draw(canvas2)
for vi, v in enumerate(views):
    x0 = 10 + vi * (R + 10)
    bef = Image.open(f'{BEF_DDS}/render_{v}.png').convert('RGB').resize((R, R), Image.LANCZOS)
    aft = Image.open(f'{AFT}/render_{v}.png').convert('RGB').resize((R, R), Image.LANCZOS)
    canvas2.paste(bef, (x0, 40))
    canvas2.paste(aft, (x0, R + 62))
    label(canvas2, f'{v} — BEFORE', (x0 + 4, 20))
    label(canvas2, f'{v} — AFTER', (x0 + 4, R + 42))
label(canvas2, 'top row = original diffuses (warm-grey side/rear)   bottom row = corrected diffuses', (10, R * 2 + 66))
canvas2.save(f'{AFT}/compare_renders.png')
print('wrote compare_renders.png')

# ---------- 3. right-band zoom (the identified grey edge band, t00) ----------
# x[880..1024] full height, before / after / mask, 2x zoom
Z = 2
cw = (1024 - 880) * Z
canvas3 = Image.new('RGB', (cw * 3 + 40, 1024 * Z + 40), (18, 18, 22))
d3 = ImageDraw.Draw(canvas3)
for ci, (path, name) in enumerate([
        (f'{BEF_DDS}/baium_awake_t00_df.dds', 'ORIGINAL band (grey)'),
        (f'{AFT}/baium_awake_t00_df.dds', 'CORRECTED band (bronze)'),
        (f'{AFT}/mask_overlay_t00.png', 'mask overlay')]):
    im = Image.open(path).convert('RGB').crop((880, 0, 1024, 1024))
    im = im.resize((im.width * Z, im.height * Z), Image.NEAREST)
    canvas3.paste(im, (10 + ci * (cw + 10), 30))
    label(canvas3, name, (14 + ci * (cw + 10), 10))
canvas3.save(f'{AFT}/compare_band_zoom_t00.png')
print('wrote compare_band_zoom_t00.png')