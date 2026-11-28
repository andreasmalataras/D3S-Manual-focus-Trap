#!/usr/bin/env python3
"""Build a patched Nikon D3S firmware package from Nikon's stock D3S_0103.bin (A 1.03 / B 1.02).

  python3 tools/patch_d3s.py --tables FirmwareUtils.java --stock D3SUpdate/D3S_0103.bin \
          --out build --mode trap --version 1.06

  --mode trap     trap focus (manual focus + a2 = Focus + S/CL/CH: fire only when the focus dot lights)
  --mode probe    test build: refuse every S/CL/CH release while a2 = Focus (a2 = Release escapes)
  --mode version  test build: change only the reported A version

Output: OUT/D3SUpdate/D3S_0103.bin (encrypted, ready for the card) and OUT/ad3s010300.bin (plain A image).
Only the A (sub-CPU) firmware is patched; B is copied unchanged. See NOTES.md for every address used.
FirmwareUtils.java (Nikon XOR key tables) comes from github.com/simeonpilgrim/nikon-firmware-tools.
"""
import argparse
import hashlib
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(__file__))
from nikon_pkg import crc16, load_tables, xor  # noqa: E402

STOCK_PKG_SHA = 'fb8d538043628c95bbcca18fc73ff1fb841879ebd8b02f981425fe9ea034cd30'
STOCK_A_SHA = 'd4cd02087f15347e8f5ad6e01f3b82c98f5fa4336594501111a651bfd9da24e0'
STOCK_B_SHA = '01212a17752cc65eb704bd96bea64777251a3b5625d4ff94dee7113056ad1819'

BASE = 0x80000                                   # A image: file offset 0 = address 0x80000
HOOK, HOOK_ORIG, HOOK_CONT = 0x9d6f6, bytes.fromhex('9b3cf6c606c0'), 0x9d6fc
HOLD_EXIT = 0x9d872                              # Nikon's focus-priority "hold" exit (reason 0x3e)
CAVE, CAVE_END = 0xf3da0, 0xf3ff8                # 0xff gap; boot validity marker at 0xf3ff8: never touch
RELEASE_MODE = 0x3f6cc                           # 0 S, 1 CL, 2 CH (confirmed on camera)
FOCUS_MODE = 0x3f6cf                             # bits 1:0 effective focus mode, 0 = manual
AF_PRIO = 0x3f889                                # bit 5 = a2: 0 Focus, 1 Release
VF_FOCUS = 0x3fa47                               # viewfinder focus indicator, 1 = in-focus dot

BHI, BNE, BEQ = 0xef, 0xe3, 0xe2


def ldi20(v, r):
    assert 0 <= v < 1 << 20
    return bytes([0x9b, (v >> 16) << 4 | r]) + (v & 0xffff).to_bytes(2, 'big')


def br(op, pc, target):
    d = (target - (pc + 2)) // 2
    assert -128 <= d < 128
    return bytes([op, d & 0xff])


def cave(mode, stock):
    """Code for 0xf3da0. Uses only r0/r12 (both overwritten by the displaced instructions)."""
    c = bytearray()
    pc = lambda: CAVE + len(c)  # noqa: E731
    c += ldi20(RELEASE_MODE, 12) + b'\x06\xc0\xa8\x20'; c += br(BHI, pc(), stock)  # ldub; cmp #2: not S/CL/CH
    if mode == 'trap':
        c += ldi20(FOCUS_MODE, 12) + b'\x88\x3c'; c += br(BNE, pc(), stock)        # btstl #3: not manual
    c += ldi20(AF_PRIO, 12) + b'\x89\x2c'; c += br(BNE, pc(), stock)               # btsth #2: a2 = Release
    if mode == 'trap':
        c += ldi20(VF_FOCUS, 12) + b'\x06\xc0\xa8\x10'; c += br(BEQ, pc(), stock)  # dot lit: fire
    c += ldi20(HOLD_EXIT, 12) + b'\x97\x0c'                                         # jmp: hold this tick
    s = pc()
    c += ldi20(0x3f6c6, 12) + b'\x06\xc0' + ldi20(HOOK_CONT, 12) + b'\x97\x0c'     # displaced code, back
    return bytes(c), s


def put(img, addr, data, expect):
    o = addr - BASE
    if bytes(img[o:o + len(data)]) != expect:
        sys.exit(f'unexpected bytes at {addr:#x}: {img[o:o + len(data)].hex()}')
    img[o:o + len(data)] = data


def unpack(pkg):
    """Return [(name, bytes)] from a decrypted package."""
    count = struct.unpack('>I', pkg[0x20:0x24])[0]
    out = []
    for c in range(count):
        e = 0x30 + 0x20 * c
        name = pkg[e:e + 16].rstrip(b'\0 ').decode()
        off, ln = struct.unpack('>II', pkg[e + 16:e + 24])
        out.append((name, bytearray(pkg[off:off + ln])))
    return out


def pack(header, files):
    hlen = 0x30 + 0x20 * len(files)
    pkg = bytearray(header) + struct.pack('>II', len(files), hlen) + bytes(8)
    off = hlen
    for name, body in files:
        pkg += name.encode().ljust(16, b'\0') + struct.pack('>II', off, len(body)) + bytes(8)
        off += len(body)
    for _, body in files:
        pkg += body
    return pkg + crc16(pkg, 0xcd18).to_bytes(2, 'big') + bytes(14)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--tables', required=True, help='FirmwareUtils.java from simeonpilgrim/nikon-firmware-tools')
    ap.add_argument('--stock', required=True, help="Nikon's D3S_0103.bin (from F-D3S-V103W.exe / .dmg)")
    ap.add_argument('--out', required=True, help='output directory')
    ap.add_argument('--mode', choices=('trap', 'probe', 'version'), default='trap')
    ap.add_argument('--version', default='1.06', metavar='X.YY', help='A version to report (default 1.06)')
    a = ap.parse_args()

    raw = open(a.stock, 'rb').read()
    if hashlib.sha256(raw).hexdigest() != STOCK_PKG_SHA:
        sys.exit("--stock is not Nikon's D3S_0103.bin (A 1.03 / B 1.02)")
    t, header = load_tables(a.tables)
    pkg = xor(raw, t)
    if list(pkg[:0x20]) != header:
        sys.exit('decryption failed: wrong FirmwareUtils.java?')
    files = unpack(pkg)
    (na, img), (nb, b) = files
    assert (na, nb) == ('ad3s010300.bin', 'bd3s102a.bin'), (na, nb)
    assert hashlib.sha256(img).hexdigest() == STOCK_A_SHA and hashlib.sha256(b).hexdigest() == STOCK_B_SHA

    major, minor = (int(x) for x in a.version.split('.'))
    put(img, BASE, bytes([major, minor]), b'\x01\x03')
    if a.mode != 'version':
        _, s = cave(a.mode, CAVE)
        code, s2 = cave(a.mode, s)
        assert s == s2 and CAVE + len(code) <= CAVE_END
        put(img, CAVE, code, b'\xff' * len(code))
        put(img, HOOK, ldi20(CAVE, 12) + b'\x97\x0c', HOOK_ORIG)
    img[-2:] = crc16(img[:-2]).to_bytes(2, 'big')

    os.makedirs(os.path.join(a.out, 'D3SUpdate'), exist_ok=True)
    open(os.path.join(a.out, 'ad3s010300.bin'), 'wb').write(img)
    out = os.path.join(a.out, 'D3SUpdate', 'D3S_0103.bin')
    open(out, 'wb').write(xor(pack(header, [(na, img), (nb, b)]), t))
    print(f'{out}: mode {a.mode}, A {a.version}, A CRC {int.from_bytes(img[-2:], "big"):#06x}\n'
          f'SHA-256 {hashlib.sha256(open(out, "rb").read()).hexdigest()}')


if __name__ == '__main__':
    main()
