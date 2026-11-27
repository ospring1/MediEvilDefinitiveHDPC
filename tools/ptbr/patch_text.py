"""Port PT-BR text into USA MEDIEVIL.EXE + overlays.

usage: patch_text.py USA_DIR PT_DIR PAIRS_JSON EXE_IN OUT_DIR [--ascii]
  EXE_IN : USA MEDIEVIL.EXE to start from (e.g. the one with patched XA durations)
  OUT_DIR: receives MEDIEVIL.EXE and OVERLAYS_*.BIN (only changed overlays)
  --ascii: strip accents (map PT accent bytes to plain letters)
"""
import sys, os, re, struct, json
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import importlib.util

spec = importlib.util.spec_from_file_location("po", os.path.join(here, "patch_overlays.py"))
src = open(os.path.join(here, "patch_overlays.py")).read().replace("\nmain()\n", "\n")
po = {}
exec(compile(src, "patch_overlays", "exec"), po)

usa_dir, pt_dir, pairs_json, exe_in, out_dir = sys.argv[1:6]
ASCII = "--ascii" in sys.argv
os.makedirs(out_dir, exist_ok=True)

ACC = {0x80: "a", 0x81: "e", 0x8A: "a", 0x8B: "e", 0x8C: "i", 0x8D: "o", 0x8E: "u", 0x8F: "A", 0x90: "E",
       0x91: "I", 0x92: "O", 0x93: "U", 0x94: "a", 0x95: "e", 0x96: "i", 0x97: "o", 0x98: "u", 0x99: "A",
       0x9A: "E", 0x9E: "a", 0xA0: "o", 0xA2: "A", 0xA4: "O", 0xA6: "c", 0xA7: "C"}


def conv(b):
    if not ASCII:
        return b
    return bytes(ord(ACC[c]) if c in ACC else c for c in b)


# ---------------- EXE ----------------
raw = bytearray(open(exe_in, "rb").read())
HDR = 0x800
base = struct.unpack_from("<I", raw, 0x18)[0]
img = raw[HDR:]


def A2O(a):
    return a - base


TEXT_RANGES = [(0x800C5E20, 0x800C5E50), (0x800C6150, 0x800C6308), (0x800C6880, 0x800C68E0),
               (0x800D88DC, 0x800D98C8), (0x800ED6D0, 0x800ED784)]
SKIP_TARGETS = {0x800C6138, 0x800C6308}  # debug level names
OVERRIDE = {0x800D97E8: b"@h160@c5@b5@m\0%jcJogar de novo "}  # keep USA 'Replay <level>' structure
PINNED = {0x800ED7F4: b"Sim", 0x800ED7F8: b"N\x9eo", 0x800ED7FC: b"Des", 0x800ED800: b"Lig",
          0x800ED80C: b"Est\x8breo", 0x800ED814: b"Nenhum"}
PINNED_CAP = {0x800ED7F4: 4, 0x800ED7F8: 4, 0x800ED7FC: 4, 0x800ED800: 4, 0x800ED80C: 8, 0x800ED814: 8}

J = json.load(open(pairs_json))
units = {}  # utarget -> dict(u, p, slots[])
for pr in J["pairs"]:
    t = pr["utarget"]
    if t in SKIP_TARGETS or not any(lo <= t < hi for lo, hi in TEXT_RANGES):
        continue
    u, p = bytes.fromhex(pr["u"]), bytes.fromhex(pr["p"])
    if t in OVERRIDE:
        p = OVERRIDE[t]
    e = units.setdefault(t, dict(u=u, p=p, slots=[]))
    if e["p"] != p:
        print(f"aviso: alvo {t:08X} com traducoes diferentes; usando a primeira")
    e["slots"].append((pr["where"], pr["uslot"]))

# pool = spans of USA units (+alignment padding)
spans = []
for t, e in units.items():
    o = A2O(t)
    end = o + len(e["u"]) + 1
    if b"\0" in e["u"]:
        end += 1  # dialog double NUL
    while end < len(img) and img[end] == 0 and (base + end) % 4:
        end += 1
    spans.append([o, end])
spans.sort()
merged = []
for s in spans:
    if merged and s[0] <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], s[1])
    else:
        merged.append(list(s))
pool_total = sum(b - a for a, b in merged)
for a, b in merged:
    img[a:b] = b"\0" * (b - a)

need = []
for t, e in units.items():
    data = conv(e["p"]) + (b"\0\0" if b"\0" in e["p"] else b"\0")
    need.append((t, data))
need_total = sum(len(d) for _, d in need)
print(f"EXE: unidades={len(units)} espaco={pool_total} necessario={need_total} sobra={pool_total - need_total}")

free = [list(s) for s in merged]

# donor pool: library error/debug printf strings (code-referenced, never shown in game).
# Only '%'-free text may go here, so a stray printf would just print plain text.
DONORS = [b"unexpected interrupt(%04x)\n", b"intr timeout(%04x:%04x)\n",
          b"Access Denied. : event multiple open\n", b"Access Denied. : file already open.\n",
          b"Access Denied. : file not open.\n", b"Access Denied. : invalid data size align\n",
          b"Access Denied. : invalid offset value align\n", b"Access Denied. : system busy\n",
          b"CdInit: Init failed\n", b"CD_newmedia: Read error in cd_read(PVD)\n",
          b"CD_newmedia: Disc format error in cd_read(PVD)\n", b"CD_newmedia: Read error (PT:%08x)\n",
          b"CD_newmedia: sarching dir..\n", b"CD_newmedia: %d dir entries found\n",
          b"CD_cachefile: dir not found\n", b"CD_cachefile: searching...\n", b"CD_cachefile: %d files found\n",
          b"DMA STATUS ERROR %x\n", b"MDEC_rest:bad option(%d)\n", b"CdRead: sector error\n",
          b"CdRead: Shell open...\n", b"CdRead: retry...\n", b"DMA bus error: code=%08x\n",
          b"libmcrd: event overflow\n"]
dspans = []
for d in DONORS:
    o = img.find(d + b"\0")
    if o < 0 or img.find(d + b"\0", o + 1) >= 0 or (base + o) % 4:
        sys.exit(f"ERRO: doador nao encontrado/ambiguo: {d!r}")
    e = o + len(d) + 1
    while img[e] == 0 and (base + e) % 4:
        e += 1
    dspans.append([o, e])
dspans.sort()
dfree = []
for s in dspans:
    if dfree and s[0] == dfree[-1][1]:
        dfree[-1][1] = s[1]
    else:
        dfree.append(list(s))
for a, b in dfree:
    img[a:b] = b"\0" * (b - a)
print(f"doadores: {sum(b - a for a, b in dfree)} bytes em {len(dfree)} blocos")


def alloc_in(pool, n):
    best = None
    for k, (a, b) in enumerate(pool):
        if b - a >= n and (best is None or (b - a) < (pool[best][1] - pool[best][0])):
            best = k
    if best is None:
        return None
    a = pool[best][0]
    pool[best][0] += n
    return a


dedup = {}


def alloc_data(data):
    """place bytes, dedup identical; '%'-free data may use donor pool."""
    if data in dedup:
        return dedup[data]
    o = None
    if b"%" not in data:
        o = alloc_in(dfree, len(data))
    if o is None:
        o = alloc_in(free, len(data))
    if o is None:
        return None
    img[o:o + len(data)] = data
    dedup[data] = o
    return o


def alloc(n):  # kept for overlay spill (data written by caller)
    return None


placed = {}
# '%'-containing first (they can only use the main pool), then biggest first
for t, data in sorted(need, key=lambda x: (b"%" not in x[1], -len(x[1]))):
    o = alloc_data(data)
    if o is None:
        sys.exit(f"ERRO: sem espaco no EXE para {t:08X} ({len(data)} bytes)")
    placed[t] = base + o

ovl_cache = {}


def ovl(fn):
    if fn not in ovl_cache:
        p = os.path.join(out_dir, fn)
        src_p = p if os.path.exists(p) else os.path.join(usa_dir, fn)
        ovl_cache[fn] = bytearray(open(src_p, "rb").read())
    return ovl_cache[fn]


for t, e in units.items():
    for where, so in e["slots"]:
        if where == "EXE":
            assert struct.unpack_from("<I", img, so)[0] == t
            struct.pack_into("<I", img, so, placed[t])
        else:
            b = ovl(where)
            assert struct.unpack_from("<I", b, so)[0] == t
            struct.pack_into("<I", b, so, placed[t])

for a, s in PINNED.items():
    s = conv(s)
    assert len(s) + 1 <= PINNED_CAP[a], (hex(a), s)
    o = A2O(a)
    img[o:o + PINNED_CAP[a]] = s + b"\0" * (PINNED_CAP[a] - len(s))

# ---------------- Overlays ----------------
BASE = 0x80010000
for fn in sorted(os.listdir(usa_dir)):
    if not fn.startswith("OVERLAYS") or fn in po["SKIP"]:
        continue
    ui, usize = po["load"](os.path.join(usa_dir, fn))
    pi, _ = po["load"](os.path.join(pt_dir, fn))
    uit, umid = po["items_of"](ui)
    pit, _ = po["items_of"](pi)
    if not uit or len(uit) != len(pit) or umid:
        continue
    lo, hi, end, foreign = po["block_capacity"](ui, uit)
    if foreign:
        continue
    out = bytearray(ui)
    out[lo:end] = b"\0" * (end - lo)
    datas = [conv(b["s"]) + b"\0" for b in pit]
    # fit as many as possible in-block (smallest first keeps most in place), rest -> EXE
    order = sorted(range(len(datas)), key=lambda k: -len(datas[k]))
    pos, inblock, spill = lo, {}, []
    for k in order:
        if pos + len(datas[k]) <= end:
            inblock[k] = pos
            pos += len(datas[k])
        else:
            spill.append(k)
    for k, p in inblock.items():
        out[p:p + len(datas[k])] = datas[k]
        for slot in uit[k]["slots"]:
            struct.pack_into("<I", out, slot, BASE + p)
    for k in spill:
        o = alloc_data(datas[k])
        if o is None:
            sys.exit(f"ERRO: sem espaco no EXE para texto de {fn}")
        for slot in uit[k]["slots"]:
            struct.pack_into("<I", out, slot, base + o)
    if spill:
        print(f"{fn}: {len(spill)} texto(s) movido(s) para o EXE")
    ovl_cache[fn] = out[:usize]

# ---------------- code-referenced (pinned) overlay strings ----------------
# title menu (TL.BIN): strings used directly by code -> rewrite in place, within original slot
OVL_PINNED = {"OVERLAYS_TL.BIN": [(0x20, 12, b"%jcNew Game", b"%jcIniciar"),
                                  (0x2C, 16, b"%jcLoad Game", b"%jcCarregar"),
                                  (0x3C, 20, b"%jcMemory Card", b"%jcCart. de Mem\x8dria")]}
for fn, lst in OVL_PINNED.items():
    b = ovl(fn)
    for off, cap, old, new in lst:
        assert bytes(b[off:off + len(old) + 1]) == old + b"\0", (fn, hex(off))
        assert all(c == 0 for c in b[off + len(old):off + cap]), (fn, hex(off))
        new = conv(new)
        assert len(new) + 1 <= cap, (fn, new)
        b[off:off + cap] = new + b"\0" * (cap - len(new))
    print(f"{fn}: {len(lst)} texto(s) fixo(s) traduzido(s)")

# ---------------- verification ----------------
orig = bytearray(open(exe_in, "rb").read())[HDR:]
allowed = bytearray(len(img))
for a, b in merged + dspans:
    allowed[a:b] = b"\1" * (b - a)
for a, cap in PINNED_CAP.items():
    allowed[A2O(a):A2O(a) + cap] = b"\1" * cap
for t, e in units.items():
    for where, so in e["slots"]:
        if where == "EXE":
            allowed[so:so + 4] = b"\1\1\1\1"
bad = [i for i in range(len(img)) if img[i] != orig[i] and not allowed[i]]
print("EXE bytes alterados fora das areas permitidas:", len(bad))


def cstr(buf, o):
    return bytes(buf[o:buf.index(0, o)])


errs = 0
for t, e in units.items():
    want = conv(e["p"]).split(b"\0")[0]
    for where, so in e["slots"]:
        buf = img if where == "EXE" else ovl_cache[where]
        ptr = struct.unpack_from("<I", buf, so)[0]
        if cstr(img, ptr - base) != want:
            errs += 1
print("ponteiros do EXE conferidos, erros:", errs)
for fn, b in ovl_cache.items():
    if fn not in os.listdir(pt_dir):
        continue
    ui, _ = po["load"](os.path.join(usa_dir, fn))
    pi, _ = po["load"](os.path.join(pt_dir, fn))
    uit, _ = po["items_of"](ui)
    pit, _ = po["items_of"](pi)
    if fn in OVL_PINNED:
        ob = open(os.path.join(usa_dir, fn), "rb").read()
        ok_rng = [(off, off + cap) for off, cap, _, _ in OVL_PINNED[fn]]
        stray = [i for i in range(len(ob)) if ob[i] != b[i] and not any(x <= i < y for x, y in ok_rng)]
        if stray:
            errs += 1
            print(f"{fn}: {len(stray)} bytes alterados fora dos textos fixos!")
    if len(uit) != len(pit) or not uit:
        continue
    for a, p in zip(uit, pit):
        for slot in a["slots"]:
            ptr = struct.unpack_from("<I", b, slot)[0]
            got = cstr(b, ptr - BASE) if ptr < base else cstr(img, ptr - base)
            if got != conv(p["s"]):
                errs += 1
    ob = bytearray(open(os.path.join(usa_dir, fn), "rb").read())
    lo, hi, end, _ = po["block_capacity"](ui, uit)
    slots = {s for it in uit for s in it["slots"]}
    stray = [i for i in range(len(ob)) if ob[i] != b[i] and not (lo <= i < end) and not any(s <= i < s + 4 for s in slots)]
    if stray:
        errs += 1
        print(f"{fn}: {len(stray)} bytes alterados fora do bloco!")
print("verificacao total, erros:", errs)
if errs or bad:
    sys.exit("ERRO na verificacao")

raw[HDR:] = img
open(os.path.join(out_dir, "MEDIEVIL.EXE"), "wb").write(raw)
for fn, b in ovl_cache.items():
    open(os.path.join(out_dir, fn), "wb").write(bytes(b))
print(f"EXE espaco livre restante: principal={sum(b - a for a, b in free)} doadores={sum(b - a for a, b in dfree)} bytes; overlays gravados: {len(ovl_cache)}")
