"""CD-ROM EDC/ECC for Mode2 Form1/Form2 raw sectors."""
import struct

ECC_F = [0] * 256
ECC_B = [0] * 256
EDC = [0] * 256
for i in range(256):
    j = ((i << 1) ^ (0x11D if i & 0x80 else 0)) & 0xFFFF
    ECC_F[i] = j & 0xFF
    ECC_B[i ^ (j & 0xFF)] = i
    e = i
    for _ in range(8):
        e = (e >> 1) ^ (0xD8018001 if e & 1 else 0)
    EDC[i] = e


def edc(data):
    c = 0
    for b in data:
        c = (c >> 8) ^ EDC[(c ^ b) & 0xFF]
    return c


def _block(src, major_count, minor_count, major_mult, minor_inc, dest, doff):
    size = major_count * minor_count
    for major in range(major_count):
        index = (major >> 1) * major_mult + (major & 1)
        a = b = 0
        for _ in range(minor_count):
            t = src[index]
            index += minor_inc
            if index >= size:
                index -= size
            a ^= t
            b ^= t
            a = ECC_F[a]
        a = ECC_B[ECC_F[a] ^ b]
        dest[doff + major] = a
        dest[doff + major + major_count] = a ^ b


def fix_form1(sec):
    """sec: bytearray(2352) Mode2 Form1. Recompute EDC + ECC (header zeroed for ECC)."""
    struct.pack_into("<I", sec, 0x818, edc(sec[0x10:0x818]))
    hdr = bytes(sec[12:16])
    sec[12:16] = b"\x00\x00\x00\x00"
    _block(memoryview(sec)[0xC:], 86, 24, 2, 86, sec, 0x81C)
    _block(memoryview(sec)[0xC:], 52, 43, 86, 88, sec, 0x8C8)
    sec[12:16] = hdr


def fix_form2(sec):
    struct.pack_into("<I", sec, 0x92C, edc(sec[0x10:0x92C]))
