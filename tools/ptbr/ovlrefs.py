"""List text blocks in an overlay (base 0x80010000) and every reference to them."""
import sys, os, re, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from textscan import code_refs

path = sys.argv[1]
base = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0x80010000
minlen = int(sys.argv[3]) if len(sys.argv) > 3 else 4
img = open(path, "rb").read()
img += b"\0" * (-len(img) % 4)
strs = []
for m in re.finditer(rb"[\x09\x0a\x20-\x7e\x80-\xfe]{%d,}\x00" % minlen, img):
    s = m.group()[:-1]
    if sum(c == 32 for c in s) >= 1 or s.startswith(b"@") or s.startswith(b"%"):
        strs.append((m.start(), s))
cr = code_refs(img, base)
words = struct.unpack_from("<%dI" % (len(img) // 4), img)
for off, s in strs:
    a0, a1 = base + off, base + off + len(s) + 1
    c = [(a - a0, u) for a, _, u in cr if a0 <= a < a1]
    d = [(w - a0, i * 4) for i, w in enumerate(words) if a0 <= w < a1]
    print(f"0x{off:05X} len={len(s):4} code={[(hex(x), hex(y)) for x, y in c]} data={[(hex(x), hex(y)) for x, y in d]}")
    print("     ", s[:110].decode("latin-1"))
