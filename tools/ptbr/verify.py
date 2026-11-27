import sys, os, hashlib
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
from isotool import Disc, RAW
from eccedc import fix_form1
o = Disc(sys.argv[1]); p = Disc(sys.argv[2])
fo, fp = o.files(), p.files()

def body(d, e):
    d.f.seek(e["lba"] * RAW)
    return hashlib.md5(b"".join(d.f.read(RAW)[16:] for _ in range((e["size"] + 2047) // 2048))).hexdigest()

for k in range(1, 10):
    print(f"E{k}==F{k}", body(o, fo[f"XA\\E{k}.STR"]) == body(p, fp[f"XA\\F{k}.STR"]))
print("INTROAV == PT", body(o, fo["INTROAV.STR"]) == body(p, fp["INTROAV.STR"]))
for name, path in (a.split("=", 1) for a in sys.argv[3:]):
    print(name, "== patch", o.read_file(fo[name]["lba"], fo[name]["size"]) == open(path, "rb").read())
bad = 0
lbas = {16, 22} | {e["dir_lba"] for e in o.walk()}
for name in [a.split("=", 1)[0] for a in sys.argv[3:]]:
    lbas |= {fo[name]["lba"] + i for i in range((fo[name]["size"] + 2047) // 2048)}
for lba in lbas:
    o.f.seek(lba * RAW); s = o.f.read(RAW); t = bytearray(s); fix_form1(t); bad += bytes(t) != s
print("setores Form1 verificados:", len(lbas), " com ECC invalido:", bad)
