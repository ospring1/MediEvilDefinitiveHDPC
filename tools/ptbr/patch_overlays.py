"""Port PT-BR text into USA overlays.

usage: patch_overlays.py USA_DIR PT_DIR OUT_DIR [--report]
Text items = strings whose start is the target of a data pointer inside the overlay.
USA/PT items are matched by the order of their (first) pointer slot; @dNN tags are cross-checked.
The PT strings are packed into the USA text block (same file size); pointers are rewritten.
"""
import sys, os, re, struct

BASE = 0x80010000
SKIP = {"OVERLAYS_CREDITS.BIN"}
TAG = re.compile(rb"@d(\d+)")


def load(path):
    img = bytearray(open(path, "rb").read())
    size = len(img)
    img += b"\0" * (-len(img) % 4)
    return img, size


def items_of(img):
    n = len(img) // 4
    words = struct.unpack_from("<%dI" % n, img)
    slots = {}
    for i, w in enumerate(words):
        if BASE <= w < BASE + len(img):
            slots.setdefault(w - BASE, []).append(i * 4)
    items = []
    for m in re.finditer(rb"[\x09\x0a\x20-\x7e\x80-\xfe]{3,}\x00", img):
        s = bytes(m.group()[:-1])
        st = m.start()
        if st in slots and (b" " in s or s.startswith((b"@", b"%"))):
            items.append(dict(off=st, s=s, slots=slots[st]))
    items.sort(key=lambda it: min(it["slots"]))
    # mid-string pointers (report)
    mids = []
    for it in items:
        for k in range(1, len(it["s"]) + 1):
            if it["off"] + k in slots:
                mids.append((it["off"], k))
    return items, mids


def block_capacity(img, items):
    lo = min(it["off"] for it in items)
    hi = max(it["off"] + len(it["s"]) + 1 for it in items)
    # any non-item bytes inside [lo,hi)? (would be clobbered) -> report
    covered = bytearray(hi - lo)
    for it in items:
        for k in range(it["off"] - lo, it["off"] - lo + len(it["s"]) + 1):
            covered[k] = 1
    foreign = [lo + i for i in range(hi - lo) if not covered[i] and img[lo + i] != 0]
    # extend over trailing zero padding
    end = hi
    while end < len(img) and img[end] == 0:
        end += 1
    # keep alignment of whatever follows: do not touch bytes from first non-zero onward,
    # and leave the last 4-aligned boundary intact
    end = end & ~3 if end < len(img) else end
    return lo, hi, end, foreign


def main():
    usa_dir, pt_dir, out_dir = sys.argv[1:4]
    os.makedirs(out_dir, exist_ok=True)
    total_over = 0
    for fn in sorted(os.listdir(usa_dir)):
        if not fn.startswith("OVERLAYS") or fn in SKIP:
            continue
        ui, usize = load(os.path.join(usa_dir, fn))
        pi, _ = load(os.path.join(pt_dir, fn))
        uit, umid = items_of(ui)
        pit, _ = items_of(pi)
        if not uit:
            continue
        if len(uit) != len(pit):
            print(f"{fn}: contagem diferente U={len(uit)} P={len(pit)} -> pulado")
            continue
        bad = 0
        for a, b in zip(uit, pit):
            ta, tb = TAG.search(a["s"]), TAG.search(b["s"])
            if (ta and tb and ta.group(1) != tb.group(1)) or (bool(ta) != bool(tb)):
                bad += 1
        lo, hi, end, foreign = block_capacity(ui, uit)
        cap = end - lo
        # pack: 4-byte aligned if it fits, else tight
        def pack(align):
            pos, out = lo, []
            for b in pit:
                pos = (pos + align - 1) & ~(align - 1)
                out.append(pos)
                pos += len(b["s"]) + 1
            return out, pos
        places, endpos = pack(4)
        if endpos > end:
            places, endpos = pack(1)
        if endpos > end:
            # visually-neutral whitespace compaction
            for b in pit:
                s = b["s"]
                while b"  " in s:
                    s = s.replace(b"  ", b" ")
                s = s.replace(b" @>", b"@>").replace(b"@> ", b"@>").rstrip(b" ")
                b["s"] = s
            places, endpos = pack(1)
        status = "OK" if endpos <= end else f"FALTA {endpos - end} bytes"
        print(f"{fn:22} itens={len(uit):3} tags_divergentes={bad} mid_ptrs={len(umid)} foreign={len(foreign)} "
              f"bloco=0x{lo:X}-0x{end:X} cap={cap} usado={endpos - lo} {status}")
        if bad or foreign or umid or endpos > end:
            if endpos > end:
                total_over += endpos - end
            continue
        out = bytearray(ui)
        out[lo:end] = b"\0" * (end - lo)
        for a, b, p in zip(uit, pit, places):
            out[p:p + len(b["s"])] = b["s"]
            for slot in a["slots"]:
                struct.pack_into("<I", out, slot, BASE + p)
        open(os.path.join(out_dir, fn), "wb").write(bytes(out[:usize]))
    print("bytes faltando no total:", total_over)


main()
