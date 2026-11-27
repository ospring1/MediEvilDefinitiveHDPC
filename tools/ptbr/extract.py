"""Extract code/data files from both discs to work dirs."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from isotool import Disc

src, out = sys.argv[1], sys.argv[2]
d = Disc(src)
os.makedirs(out, exist_ok=True)
for n, e in d.files().items():
    if n.endswith((".BIN", ".EXE", ".MWD", ".CNF")) or n.startswith(("SCUS", "SCES")):
        p = os.path.join(out, n.replace("\\", "_"))
        with open(p, "wb") as f:
            f.write(d.read_file(e["lba"], e["size"]))
print("ok")
