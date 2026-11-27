"""Scan a PS-X EXE / overlay for strings and their references (code lui/addiu pairs, data pointers).

Image model: bytes `img` loaded at virtual address `base`.
"""
import struct, re

TEXT_RE = re.compile(rb"[\x09\x0a\x20-\x7e\x80-\xfe]{2,}\x00")


def load_exe(path):
    b = open(path, "rb").read()
    if b[:8] == b"PS-X EXE":
        base = struct.unpack_from("<I", b, 0x18)[0]
        return b[0x800:], base
    return b, None


def find_strings(img, base, lo=0, hi=None):
    """Return dict addr -> (offset, bytes w/o NUL). Only plausible text."""
    hi = hi or len(img)
    out = {}
    for m in TEXT_RE.finditer(img, lo, hi):
        s = m.group()[:-1]
        # plausibility: mostly letters/spaces
        letters = sum(1 for c in s if (65 <= c <= 90) or (97 <= c <= 122) or c == 32 or c >= 0x80)
        if letters < max(2, len(s) * 0.5):
            continue
        st = m.start()
        out[base + st] = (st, s)
    return out


def code_refs(img, base):
    """Find addresses formed by lui rX + (addiu/ori/load/store with base rX) within a window.
    Returns list of (addr, lui_off, use_off)."""
    n = len(img) // 4
    words = struct.unpack_from("<%dI" % n, img, 0)
    refs = []
    for i, w in enumerate(words):
        if (w >> 26) != 0x0F:  # lui
            continue
        rt = (w >> 16) & 31
        hiv = (w & 0xFFFF) << 16
        if not (0x8000_0000 <= hiv < 0x8020_0000 + 0x10000):
            continue
        for j in range(i + 1, min(n, i + 24)):
            x = words[j]
            op = x >> 26
            rs = (x >> 21) & 31
            rtx = (x >> 16) & 31
            imm = x & 0xFFFF
            simm = imm - 0x10000 if imm & 0x8000 else imm
            if rs == rt and op in (0x09, 0x08, 0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2B, 0x22, 0x26, 0x2A, 0x2E):
                refs.append(((hiv + simm) & 0xFFFFFFFF, i * 4, j * 4))
                if op in (0x09, 0x08) and rtx == rt:
                    break
            elif rs == rt and op == 0x0D:  # ori
                refs.append(((hiv | imm), i * 4, j * 4))
                if rtx == rt:
                    break
            # register overwritten?
            if op in (0x09, 0x08, 0x0D, 0x0F, 0x0C, 0x0A, 0x0B, 0x20, 0x21, 0x23, 0x24, 0x25) and rtx == rt and rs != rt:
                break
            if op == 0 and ((x >> 11) & 31) == rt and (x & 0x3F) in (0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x2A, 0x2B, 0x00, 0x02, 0x03, 0x04, 0x06, 0x07, 0x10, 0x12):
                break
            if op == 2 or op == 3 or (op == 0 and (x & 0x3F) in (8, 9)):
                # jump: allow delay slot then stop
                if j + 1 < n:
                    y = words[j + 1]
                    if ((y >> 21) & 31) == rt and (y >> 26) in (0x09, 0x0D):
                        imm2 = y & 0xFFFF
                        s2 = imm2 - 0x10000 if (imm2 & 0x8000 and (y >> 26) == 0x09) else imm2
                        refs.append((((hiv + s2) if (y >> 26) == 0x09 else (hiv | imm2)) & 0xFFFFFFFF, i * 4, (j + 1) * 4))
                break
    return refs


def data_refs(img, base, lo_addr, hi_addr):
    n = len(img) // 4
    words = struct.unpack_from("<%dI" % n, img, 0)
    return [(w, i * 4) for i, w in enumerate(words) if lo_addr <= w < hi_addr]
