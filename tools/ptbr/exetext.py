"""Dump EXE strings in given address ranges with references.
usage: exetext.py EXE lo-hi [lo-hi ...]   (hex addresses)
Each string: kind (C=code ref at start, D=data ptr at start, c/d = only mid refs, - = none)
"""
import sys, os, re, struct, bisect
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from textscan import load_exe, code_refs

img, base = load_exe(sys.argv[1])
img = bytearray(img) + b"\0" * (-len(img) % 4)
ranges = [tuple(int(x, 16) for x in r.split("-")) for r in sys.argv[2:]]
cr = code_refs(bytes(img), base)
cmap = {}
for a, lo, use in cr:
    cmap.setdefault(a, []).append(use)
words = struct.unpack_from("<%dI" % (len(img) // 4), img)
dmap = {}
for i, w in enumerate(words):
    if base <= w < base + len(img):
        dmap.setdefault(w, []).append(i * 4)


def esc(s):
    return "".join(chr(c) if 32 <= c < 127 else f"\\x{c:02x}" for c in s)


for lo, hi in ranges:
    o = lo - base
    end = hi - base
    while o < end:
        if img[o] == 0:
            o += 1
            continue
        e = img.index(0, o)
        s = bytes(img[o:e])
        a = base + o
        c = cmap.get(a, []); d = dmap.get(a, [])
        mid = [(k, cmap.get(a + k, []) + dmap.get(a + k, [])) for k in range(1, len(s) + 1) if (a + k) in cmap or (a + k) in dmap]
        kind = "C" if c else ("D" if d else ("m" if mid else "-"))
        print(f"{kind} {a:08X} n={len(s):3} C{len(c)} D{len(d)} mid={[m[0] for m in mid]} {esc(s)[:90]}")
        o = e + 1
