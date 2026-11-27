"""Minimal PSX MODE2/2352 ISO9660 reader/patcher."""
import struct, hashlib

RAW = 2352
DATA_OFF = 24  # Mode2 Form1 user data offset in raw sector


class Disc:
    def __init__(self, path, mode="rb"):
        self.path = path
        self.f = open(path, mode)

    def raw(self, lba, n=1):
        self.f.seek(lba * RAW)
        return self.f.read(RAW * n)

    def sector(self, lba):
        return self.raw(lba)[DATA_OFF:DATA_OFF + 2048]

    def read_file(self, lba, size):
        n = (size + 2047) // 2048
        out = bytearray()
        for i in range(n):
            out += self.sector(lba + i)
        return bytes(out[:size])

    def pvd(self):
        return self.sector(16)

    def walk(self):
        """Yield dict(name, lba, size, isdir, dir_lba, rec_off) for every entry."""
        p = self.pvd()
        root = p[156:156 + 34]
        rlba, rsize = struct.unpack_from("<I", root, 2)[0], struct.unpack_from("<I", root, 10)[0]
        stack = [("", rlba, rsize)]
        while stack:
            prefix, dlba, dsize = stack.pop()
            for s in range((dsize + 2047) // 2048):
                d = self.sector(dlba + s)
                i = 0
                while i < 2048:
                    ln = d[i]
                    if ln == 0:
                        break
                    nl = d[i + 32]
                    name = d[i + 33:i + 33 + nl]
                    lba = struct.unpack_from("<I", d, i + 2)[0]
                    size = struct.unpack_from("<I", d, i + 10)[0]
                    isdir = bool(d[i + 25] & 2)
                    if name not in (b"\x00", b"\x01"):
                        n = name.decode("ascii").split(";")[0]
                        full = prefix + n
                        yield dict(name=full, lba=lba, size=size, isdir=isdir,
                                   dir_lba=dlba + s, rec_off=i)
                        if isdir:
                            stack.append((full + "\\", lba, size))
                    i += ln

    def files(self):
        return {e["name"]: e for e in self.walk() if not e["isdir"]}


def msf(lba):
    lba += 150
    m, r = divmod(lba, 75 * 60)
    s, f = divmod(r, 75)
    bcd = lambda v: ((v // 10) << 4) | (v % 10)
    return bytes([bcd(m), bcd(s), bcd(f)])


def md5(b):
    return hashlib.md5(b).hexdigest()[:10]
