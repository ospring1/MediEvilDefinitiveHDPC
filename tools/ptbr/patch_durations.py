"""Copy PT-BR XA durations (file idx 5..13) into USA MEDIEVIL.EXE table."""
import os, struct, json, sys
here = os.path.dirname(os.path.abspath(__file__))
pos = json.load(open(os.path.join(here, "tabpos.json")))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "usa", "MEDIEVIL.EXE")
dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, "work", "MEDIEVIL.EXE")
u = bytearray(open(src, "rb").read())
pt_exe = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(src), "..", "ptbr", "MEDIEVIL.EXE")
p = open(pt_exe, "rb").read()
us, ps = pos["usa_start"], pos["pt_start"]
n = 0
for i in range(159):
    fu, cu, du = struct.unpack_from("<BBH", u, us + 4 * i)
    fp, cp, dp = struct.unpack_from("<BBH", p, ps + 4 * i)
    assert (fu, cu) == (fp, cp), (i, fu, cu, fp, cp)
    if 5 <= fu <= 13 and du != dp:
        struct.pack_into("<H", u, us + 4 * i + 2, dp)
        n += 1
os.makedirs(os.path.dirname(dst), exist_ok=True)
open(dst, "wb").write(u)
print(f"{n} duracoes atualizadas -> {dst}")
