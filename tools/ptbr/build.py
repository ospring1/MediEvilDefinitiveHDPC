"""Build hybrid MediEvil disc: USA base + PT-BR audio (+ optional patched files).

usage: build.py USA_TRACK1 USA_TRACK2 PTBR_BIN OUT_DIR [--file NAME=PATH ...]
  --file replaces a USA disc file (same or smaller sector count) with local file contents (Form1).
"""
import sys, os, shutil, struct, json
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from isotool import Disc, RAW, msf
from eccedc import fix_form1

usa1, usa2, ptbin, outdir = sys.argv[1:5]
extra = {}
args = sys.argv[5:]
for i, a in enumerate(args):
    if a == "--file":
        k, v = args[i + 1].split("=", 1)
        extra[k] = v

os.makedirs(outdir, exist_ok=True)
o1 = os.path.join(outdir, "MediEvil PT-BR (Track 1).bin")
o2 = os.path.join(outdir, "MediEvil PT-BR (Track 2).bin")
print("copiando base USA...")
shutil.copyfile(usa1, o1)
shutil.copyfile(usa2, o2)
with open(os.path.join(outdir, "MediEvil PT-BR.cue"), "w", newline="\r\n") as f:
    f.write('FILE "MediEvil PT-BR (Track 1).bin" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n'
            'FILE "MediEvil PT-BR (Track 2).bin" BINARY\n  TRACK 02 AUDIO\n    INDEX 00 00:00:00\n    INDEX 01 00:02:00\n')

out = Disc(o1, "r+b")
pt = Disc(ptbin)
fu, fp = out.files(), pt.files()
n1 = os.path.getsize(o1) // RAW
next_free = n1


def copy_raw(src_lba, nsec, dst_lba):
    for i in range(nsec):
        pt.f.seek((src_lba + i) * RAW)
        s = bytearray(pt.f.read(RAW))
        s[12:15] = msf(dst_lba + i)
        out.f.seek((dst_lba + i) * RAW)
        out.f.write(s)


def write_sector_data(lba, data2048):
    out.f.seek(lba * RAW)
    s = bytearray(out.f.read(RAW))
    s[24:24 + 2048] = data2048
    fix_form1(s)
    out.f.seek(lba * RAW)
    out.f.write(s)


def set_dir_entry(entry, lba, size):
    out.f.seek(entry["dir_lba"] * RAW + 24)
    d = bytearray(out.f.read(2048))
    o = entry["rec_off"]
    struct.pack_into("<I", d, o + 2, lba); struct.pack_into(">I", d, o + 6, lba)
    struct.pack_into("<I", d, o + 10, size); struct.pack_into(">I", d, o + 14, size)
    write_sector_data(entry["dir_lba"], d)


# 1) same-size streams in place
same = [n for n in fu if n.endswith("AV.STR") or n.startswith("XA\\MIG")]
for n in sorted(same):
    a, b = fu[n], fp[n]
    assert a["size"] == b["size"], n
    copy_raw(b["lba"], b["size"] // 2048, a["lba"])
    print("substituido no lugar:", n)

# 2) voices F* -> E* appended at end of track 1
for k in range(1, 10):
    a, b = fu[f"XA\\E{k}.STR"], fp[f"XA\\F{k}.STR"]
    nsec = (b["size"] + 2047) // 2048
    copy_raw(b["lba"], nsec, next_free)
    set_dir_entry(a, next_free, b["size"])
    print(f"XA\\E{k}.STR <- F{k}: lba {next_free} ({nsec} setores)")
    next_free += nsec

# 3) extra Form1 files (patched EXE/overlays)
fu = out.files()
for name, path in extra.items():
    e = fu[name]
    data = open(path, "rb").read()
    old = (e["size"] + 2047) // 2048
    new = (len(data) + 2047) // 2048
    if new <= old:
        lba = e["lba"]
    else:
        lba = next_free
        next_free += new
    for i in range(new):
        chunk = data[i * 2048:(i + 1) * 2048].ljust(2048, b"\0")
        if lba != e["lba"]:
            # build fresh form1 sector from a template sector of the original file
            out.f.seek(e["lba"] * RAW); tmpl = bytearray(out.f.read(RAW))
            tmpl[12:15] = msf(lba + i)
            tmpl[18] = 0x08 | (0x81 if i == new - 1 else 0)  # data (+EOR/EOF at end)
            tmpl[22] = tmpl[18]
            tmpl[24:24 + 2048] = chunk
            fix_form1(tmpl)
            out.f.seek((lba + i) * RAW); out.f.write(tmpl)
        else:
            write_sector_data(lba + i, chunk)
    set_dir_entry(e, lba, len(data))
    print(f"arquivo {name} <- {os.path.basename(path)} ({len(data)} bytes, lba {lba})")

# 4) relocate track 2 references: pad, fix DUMMY.CDA + volume size
added = next_free - n1
fu = out.files()
cda = fu["DUMMY.CDA"]
set_dir_entry(cda, cda["lba"] + added, cda["size"])
out.f.seek(16 * RAW + 24)
pvd = bytearray(out.f.read(2048))
vs = struct.unpack_from("<I", pvd, 80)[0] + added
struct.pack_into("<I", pvd, 80, vs); struct.pack_into(">I", pvd, 84, vs)
write_sector_data(16, pvd)
out.f.flush()
print(f"faixa 1: {n1} -> {next_free} setores (+{added}); volume={vs}")
