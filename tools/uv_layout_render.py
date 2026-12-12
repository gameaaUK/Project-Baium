#!/usr/bin/env python3
"""uv_layout_render.py — rasterize the dumped UV triangles into baium_statue_uv.png.
usage: python3 uv_layout_render.py <uv_data.json> <out.png> [size]
"""
import json, sys
from PIL import Image, ImageDraw

src = sys.argv[1] if len(sys.argv) > 1 else "/home/archeage/AAemu/lineage/baium/statue/baium_statue_uv_data.json"
out = sys.argv[2] if len(sys.argv) > 2 else "/home/archeage/AAemu/lineage/baium/statue/baium_statue_uv.png"
S = int(sys.argv[3]) if len(sys.argv) > 3 else 1024

d = json.load(open(src))
tris = d["tris"]
# UV space bounds (glTF UVs may exceed [0,1]; fit to content with 4% margin)
xs = [p[0] for t in tris for p in t]; ys = [p[1] for t in tris for p in t]
umin, umax, vmin, vmax = min(xs), max(xs), min(ys), max(ys)
pad = 0.04 * max(umax - umin, vmax - vmin, 1e-6)
umin -= pad; umax += pad; vmin -= pad; vmax += pad

img = Image.new("RGB", (S, S), (24, 24, 28))
dr = ImageDraw.Draw(img)


def tx(u, v):
    x = (u - umin) / (umax - umin) * (S - 1)
    y = (1 - (v - vmin) / (vmax - vmin)) * (S - 1)
    return x, y


# unit square grid for reference
for i in range(11):
    f = i / 10.0
    u = umin + f * (umax - umin); v = vmin + f * (vmax - vmin)
    dr.line([tx(u, vmin), tx(u, vmax)], fill=(48, 48, 54), width=1)
    dr.line([tx(umin, v), tx(umax, v)], fill=(48, 48, 54), width=1)

for t in tris:
    pts = [tx(p[0], p[1]) for p in t]
    dr.polygon(pts, outline=(120, 200, 120))

img.save(out)
print(f"UV_LAYOUT_DONE tris={len(tris)} bounds=({umin:.3f},{vmin:.3f})-({umax:.3f},{vmax:.3f}) -> {out}")