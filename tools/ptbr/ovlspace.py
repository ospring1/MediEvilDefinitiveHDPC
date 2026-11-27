"""Per overlay: text block extents (strings referenced by data pointers), sizes USA vs PT, BSS usage."""
import sys, os, re, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from textscan import code_refs

BASE = 0x80010000
usa_dir, pt_dir = sys.argv[1], sys.argv[2]


def analyze(path):
    img = open(path, "rb").read()
    img += b"\0" * (-len(img) % 4)
    words = struct.unpack_from("<%dI" % (len(img) // 4), img)
    ptr_targets = {}
    for i, w in enumerate(words):
        if BASE <= w < BASE + len(img):
            ptr_targets.setdefault(w - BASE, []).append(i * 4)
    items = []
    for m in re.finditer(rb"[\x09\x0a\x20-\x7e\x80-\xfe]{3,}\x00", img):
        s = m.group()[:-1]
        if m.start() in ptr_targets and (b" " in s or s.startswith((b"@", b"%"))):
            items.append((m.start(), s))
    cr = code_refs(img, BASE)
    maxref = max([a - BASE for a, _, _ in cr if BASE <= a < BASE + 0x20000] or [0])
    return img, items, maxref, cr


for fn in sorted(os.listdir(usa_dir)):
    if not fn.startswith("OVERLAYS"):
        continue
    ui, uit, umax, ucr = analyze(os.path.join(usa_dir, fn))
    pi, pit, pmax, _ = analyze(os.path.join(pt_dir, fn))
    us = sum(len(s) + 1 for _, s in uit); ps = sum(len(s) + 1 for _, s in pit)
    ulo = min([o for o, _ in uit] or [0]); uhi = max([o + len(s) + 1 for o, s in uit] or [0])
    # code refs into text items?
    tset = {BASE + o for o, _ in uit}
    ctext = sum(1 for a, _, _ in ucr if a in tset)
    print(f"{fn:22} size U={len(ui):6} P={len(pi):6} | itens U={len(uit):3} P={len(pit):3} | bytes U={us:6} P={ps:6} (+{ps-us:5}) | bloco U=0x{ulo:X}-0x{uhi:X} | maxref U=0x{umax:X} (BSS={'sim' if umax >= len(ui) else 'nao'}) | refs de codigo a texto={ctext}")
