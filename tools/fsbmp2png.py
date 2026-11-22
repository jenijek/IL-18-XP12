#!/usr/bin/env python3
"""Convert FS9 texture BMPs (plain 8/16/24/32-bit and FS 'DXT-in-BMP') to RGBA PNG.

Usage: fsbmp2png.py in_dir out_dir
Alpha of 32-bit BMPs is preserved (PIL drops it, so those are read by hand).
"""
import sys, os, struct, io
from PIL import Image

def dds_from_dxt(fourcc, w, h, payload):
    blk = 8 if fourcc == b"DXT1" else 16
    size0 = max(1, (w + 3)//4) * max(1, (h + 3)//4) * blk
    hdr = struct.pack("<4sI", b"DDS ", 124)
    hdr += struct.pack("<IIIIII", 0x1007 | 0x80000, h, w, size0, 0, 0)
    hdr += b"\0" * 44
    hdr += struct.pack("<II4sIIIII", 32, 0x4, fourcc, 0, 0, 0, 0, 0)
    hdr += struct.pack("<IIIII", 0x1000, 0, 0, 0, 0)
    return hdr + payload[:size0]

def convert(path):
    d = open(path, "rb").read()
    off = struct.unpack_from("<I", d, 10)[0]
    w, h = struct.unpack_from("<ii", d, 18); bpp = struct.unpack_from("<H", d, 28)[0]
    comp = d[30:34]
    if comp in (b"DXT1", b"DXT3", b"DXT5"):
        im = Image.open(io.BytesIO(dds_from_dxt(comp, w, abs(h), d[off:]))).convert("RGBA")
        return im            # FS stores DXT-in-BMP blocks top-down (verified on renders)
    if bpp == 32 and comp == b"\0\0\0\0":
        rows = abs(h); stride = w * 4
        im = Image.frombytes("RGBA", (w, rows), d[off:off+stride*rows], "raw", "BGRA")
        # FS samples uncompressed BMP rows in file order (same as DXT) -> no flip
        if h < 0: im = im.transpose(Image.FLIP_TOP_BOTTOM)
        if im.getchannel("A").getextrema() == (0, 0):   # alpha unused -> opaque
            im.putalpha(255)
        return im
    return Image.open(path).convert("RGBA")

def main():
    src, dst = sys.argv[1], sys.argv[2]
    os.makedirs(dst, exist_ok=True)
    for f in sorted(os.listdir(src)):
        if not f.lower().endswith(".bmp"): continue
        try:
            im = convert(os.path.join(src, f))
            im.save(os.path.join(dst, os.path.splitext(f)[0].lower().replace(" ", "_") + ".png"))
        except Exception as e:
            print("FAIL", f, e)

if __name__ == "__main__":
    main()
