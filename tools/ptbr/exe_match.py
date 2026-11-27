"""Match EXE text units USA <-> PT via pointer-slot order.

Writes exe_pairs.json and prints a review listing.
usage: exe_match.py USA_DIR PT_DIR OUT_JSON
"""
import sys, os, re, struct, json, difflib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from textscan import load_exe, code_refs

OVL_BASE = 0x80010000
PRINT = set(range(0x20, 0x7F)) | set(range(0x80, 0xFF)) | {1, 2, 3, 9, 10}


def esc(s):
    return "".join(chr(c) if 32 <= c < 127 else f"\\x{c:02x}" for c in s)


def is_text(img, o):
    if o >= len(img) or img[o] == 0:
        return False
    e = img.find(b"\0", o)
    if e < 0 or e - o > 1200:
        return False
    s = img[o:e]
    if any(c not in PRINT for c in s):
        return False
    letters = sum(1 for c in s if c >= 0x40 or c == 0x20 or 0x30 <= c <= 0x39)
    return letters >= max(1, int(len(s) * 0.6)) and (len(s) >= 2)


class Exe:
    def __init__(self, d):
        self.img, self.base = load_exe(os.path.join(d, "MEDIEVIL.EXE"))
        self.img = bytes(self.img) + b"\0" * (-len(self.img) % 4)
        self.end = self.base + len(self.img)
        n = len(self.img) // 4
        self.words = struct.unpack_from("<%dI" % n, self.img)
        # data slots in EXE
        self.slots = []  # (where, slot_off, target)
        for i, w in enumerate(self.words):
            if self.base <= w < self.end:
                self.slots.append(("EXE", i * 4, w))
        # data slots in overlays pointing into EXE
        for fn in sorted(os.listdir(d)):
            if fn.startswith("OVERLAYS"):
                b = open(os.path.join(d, fn), "rb").read()
                b += b"\0" * (-len(b) % 4)
                for i, w in enumerate(struct.unpack_from("<%dI" % (len(b) // 4), b)):
                    if self.base <= w < self.end:
                        self.slots.append((fn, i * 4, w))
        self.code = {}
        for a, _, use in code_refs(self.img, self.base):
            self.code.setdefault(a, []).append(use)

    def text_slots(self):
        out = []
        for where, so, t in self.slots:
            if is_text(self.img, t - self.base):
                out.append((where, so, t))
        return out

    def unit(self, t, starts):
        """Unit bytes from t: consecutive NUL-terminated strings until double NUL or next referenced start."""
        o = t - self.base
        parts = []
        while True:
            e = self.img.index(b"\0", o)
            parts.append(self.img[o:e])
            o = e + 1
            if o >= len(self.img) or self.img[o] == 0 or (self.base + o) in starts:
                break
            if not is_text(self.img, o):
                break
        return b"\0".join(parts)


def skel(s):
    toks = re.findall(rb"@[a-z]\d*|%[a-z#<>]+|\^|[\x01\x02\x03]|\x00", s)
    plain = b"P" if re.search(rb"[A-Za-z]{2}", re.sub(rb"@[a-z]\d*|%[a-z#<>]+", b"", s)) else b""
    return b"".join(toks) + plain


def main():
    U, P = Exe(sys.argv[1]), Exe(sys.argv[2])
    us, ps = U.text_slots(), P.text_slots()
    ustarts = {t for _, _, t in us} | set(U.code)
    pstarts = {t for _, _, t in ps} | set(P.code)
    # order: EXE slots first by offset, then overlays by name/offset
    key = lambda x: (x[0] != "EXE", x[0], x[1])
    us.sort(key=key); ps.sort(key=key)
    uu = [U.unit(t, ustarts) for _, _, t in us]
    pu = [P.unit(t, pstarts) for _, _, t in ps]
    uk = [(w, skel(s)) for (w, _, _), s in zip(us, uu)]
    pk = [(w, skel(s)) for (w, _, _), s in zip(ps, pu)]
    sm = difflib.SequenceMatcher(None, uk, pk, autojunk=False)
    pairs = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal" or (tag == "replace" and i2 - i1 == j2 - j1):
            for k in range(i2 - i1):
                pairs.append((i1 + k, j1 + k, tag))
        else:
            print(f"### {tag} U[{i1}:{i2}] P[{j1}:{j2}]")
            for k in range(i1, i2):
                print(f"   U {us[k][0]}+{us[k][1]:X} -> {us[k][2]:08X} {esc(uu[k])[:80]}")
            for k in range(j1, j2):
                print(f"   P {ps[k][0]}+{ps[k][1]:X} -> {ps[k][2]:08X} {esc(pu[k])[:80]}")
    # consistency pass: a pair whose slot delta differs from both neighbours (which agree) is re-paired by delta
    pairs.sort()
    fixed = []
    for k, (i, j, tag) in enumerate(pairs):
        d = ps[j][1] - us[i][1]
        if 0 < k < len(pairs) - 1:
            (ia, ja, _), (ib, jb, _) = pairs[k - 1], pairs[k + 1]
            da, db = ps[ja][1] - us[ia][1], ps[jb][1] - us[ib][1]
            if da == db and d != da and us[ia][0] == us[i][0] == us[ib][0] and ps[j][0] == us[i][0]:
                print(f"### delta inconsistente U {us[i][1]:X}: {d:X} vs vizinhos {da:X} -> re-pareando")
                continue
        fixed.append((i, j, tag))
    pairs = fixed
    # second pass: unmatched USA slots -> infer PT slot by the delta of the nearest matched neighbour
    matched_u = {i for i, _, _ in pairs}
    pslot_index = {(w, so): j for j, (w, so, _) in enumerate(ps)}
    used_p = {j for _, j, _ in pairs}
    for i in range(len(us)):
        if i in matched_u:
            continue
        best = None
        for i2, j2, _ in pairs:
            if us[i2][0] == us[i][0]:
                d = abs(us[i2][1] - us[i][1])
                if best is None or d < best[0]:
                    best = (d, ps[j2][1] - us[i2][1])
        if best and best[0] <= 0x40:
            j = pslot_index.get((us[i][0], us[i][1] + best[1]))
            if j is not None:
                pairs.append((i, j, "delta"))
                print(f"### delta-pair U {us[i][1]:X} -> P {ps[j][1]:X}")
    pairs.sort()
    res = []
    for i, j, tag in pairs:
        res.append(dict(where=us[i][0], uslot=us[i][1], utarget=us[i][2], u=uu[i].hex(),
                        p=pu[j].hex(), ptarget=ps[j][2], tag=tag))
        mark = "" if tag == "equal" else " [skel!=]"
        print(f"{us[i][0][:12]:12} +{us[i][1]:05X} {us[i][2]:08X}->{ps[j][2]:08X}{mark} | {esc(uu[i])[:55]:55} | {esc(pu[j])[:60]}")
    json.dump(dict(base=U.base, pairs=res,
                   code={f"{a:08X}": v for a, v in U.code.items()}),
              open(sys.argv[3], "w"), indent=0)
    print(f"slots U={len(us)} P={len(ps)} pareados={len(pairs)}")


main()
