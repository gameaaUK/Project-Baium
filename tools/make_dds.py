#!/usr/bin/env python3
"""make_dds.py — convert an L2 PNG skin into an ArcheAge DXT5 DDS.

Uses the ORIGINAL juggernaut_warrior_df.dds as the header template so the
output is byte-size-identical to the original -> safe for in-place game_pak
replacement (pak_inplace_patch.py requires identical size).

File layout of the 1.2 DXT5 textures (verified against the extracted original):
  [128-byte DDS header][mip chain per dwMipMapCount][8-byte trailer "CExtCEnd"]

usage: make_dds.py <in.png> <template.dds> <out.dds>

DXT5 = per 4x4 tile: 8-byte alpha block (2 endpoints + sixteen 3-bit indices)
+ 8-byte DXT1 color block (two RGB565 endpoints + sixteen 2-bit indices).
Mip chain via PIL BOX downsample. Endpoint heuristic: max/min channel-sum
pixels (fine for testing; upgrade to clustering/PCA if banding shows up).
"""
import struct
import sys


def quant565(r, g, b):
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def dec565(c):
    return (((c >> 11) & 0x1F) << 3, (((c >> 5) & 0x3F) << 2), ((c & 0x1F) << 3))


def dist2(a, b):
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2


def encode_dxt5_block(pixels):
    """pixels: 16 (r,g,b,a) 0..255 raster order -> 16 bytes (alpha block first)."""
    alphas = [p[3] for p in pixels]
    amin, amax = min(alphas), max(alphas)
    a0, a1 = amin, amax
    if amin == amax:
        atable = [amin] * 8
    else:
        # a0 < a1: idx0=a0, idx1=a1, idx2..7 = ((7-i)*a0 + i*a1)/7
        atable = [a0, a1] + [((7 - i) * a0 + i * a1 + 3) // 7 for i in range(1, 7)]
    idx_bits = bytearray(6)

    def put3(bitpos, val):
        bi, sh = bitpos // 8, bitpos % 8
        idx_bits[bi] |= (val << sh) & 0xFF
        if sh > 5:
            idx_bits[bi + 1] |= val >> (8 - sh)

    for i, a in enumerate(alphas):
        put3(i * 3, min(range(8), key=lambda j: abs(atable[j] - a)))

    q = [quant565(p[0], p[1], p[2]) for p in pixels]
    rgb = [(p[0], p[1], p[2]) for p in pixels]
    sums = [sum(c) for c in rgb]
    c_hi = q[max(range(16), key=lambda i: sums[i])]
    c_lo = q[min(range(16), key=lambda i: sums[i])]
    transparent = any(p[3] < 128 for p in pixels)
    if not transparent and c_hi > c_lo:
        c0, c1 = c_hi, c_lo  # 4-color mode
        d0, d1 = dec565(c0), dec565(c1)
        pal = [
            d0,
            d1,
            tuple((2 * x + y) // 3 for x, y in zip(d0, d1)),
            tuple((x + 2 * y) // 3 for x, y in zip(d0, d1)),
        ]
        transparent_mode = False
    else:
        c0, c1 = min(c_hi, c_lo), max(c_hi, c_lo)  # 3-color + transparent
        d0, d1 = dec565(c0), dec565(c1)
        pal = [d0, d1, tuple((x + y) // 2 for x, y in zip(d0, d1)), (0, 0, 0)]
        transparent_mode = True
    idx_bytes = bytearray(4)

    def put2(bitpos, val):
        bi, sh = bitpos // 8, bitpos % 8
        idx_bytes[bi] |= (val << sh) & 0xFF
        if sh > 6:
            idx_bytes[bi + 1] |= val >> (8 - sh)

    for i in range(16):
        if transparent_mode and pixels[i][3] < 128:
            v = 3
        else:
            v = min(range(3), key=lambda j: dist2(rgb[i], pal[j]))
        put2(i * 2, v)
    color = struct.pack("<HH", c0, c1) + bytes(idx_bytes)
    return bytes([a0, a1]) + bytes(idx_bits) + color


def encode_level(im):
    w, h = im.size
    px = im.load()
    out = bytearray()
    for by in range(0, h, 4):
        for bx in range(0, w, 4):
            block = []
            for yy in range(by, min(by + 4, h)):
                for xx in range(bx, min(bx + 4, w)):
                    block.append(px[xx, yy])
            while len(block) < 16:
                block.append(block[-1])
            out += encode_dxt5_block(block)
    return bytes(out)


def main():
    png_path, tpl_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
    from PIL import Image

    tpl = open(tpl_path, "rb").read()
    assert tpl[:4] == b"DDS ", "template is not a DDS"
    header = tpl[:128]
    u = lambda o: struct.unpack_from("<I", tpl, o)[0]
    mip_count, w0, h0 = u(28), u(16), u(12)
    chain = sum(
        ((max(1, w0 >> l) + 3) // 4) * ((max(1, h0 >> l) + 3) // 4) * 16
        for l in range(mip_count)
    )
    trailer = tpl[128 + chain :]
    print(
        f"template: {w0}x{h0} mipCount={mip_count} chain={chain} "
        f"trailer={len(trailer)}B {trailer!r} file={len(tpl)}"
    )
    assert len(tpl) == 128 + chain + len(trailer)

    im = Image.open(png_path)
    if im.mode != "RGBA":
        im = im.convert("RGBA")
    if im.size != (w0, h0):
        im = im.resize((w0, h0), Image.LANCZOS)
        print(f"resized source to {w0}x{h0}")

    data = bytearray()
    cur = im
    for lvl in range(mip_count):
        lw, lh = cur.size
        if lw % 4 or lh % 4:
            cur = cur.resize(((lw + 3) // 4 * 4, (lh + 3) // 4 * 4), Image.NEAREST)
            lw, lh = cur.size
        data += encode_level(cur)
        print(f"  mip {lvl}: {lw}x{lh} encoded ({len(data)} bytes total)")
        if lvl + 1 < mip_count:
            cur = cur.resize((max(1, lw // 2), max(1, lh // 2)), Image.BOX)

    assert len(data) == chain, f"chain size mismatch {len(data)} != {chain}"
    out = header + bytes(data) + trailer
    assert len(out) == len(tpl), f"total size mismatch {len(out)} != {len(tpl)}"
    open(out_path, "wb").write(out)
    print(f"wrote {out_path} ({len(out)} bytes) — size-identical to template")


if __name__ == "__main__":
    main()