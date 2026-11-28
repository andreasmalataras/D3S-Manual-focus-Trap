#!/usr/bin/env python3
"""Decrypt/unpack (and re-pack/encrypt) a Nikon 'standard' XOR firmware package such as D3S_0103.bin.

Algorithm and key tables from simeonpilgrim/nikon-firmware-tools (FirmwareUtils.java); the tables are
parsed out of that Java file at run time so they are not retyped by hand.

  nikon_pkg.py unpack  FirmwareUtils.java D3S_0103.bin OUTDIR
  nikon_pkg.py pack    FirmwareUtils.java OUT.bin FILE1 [FILE2 ...]   (names = basenames, order kept)
"""
import os
import re
import struct
import sys


def load_tables(java):
    src = open(java, encoding='utf-8').read()
    def arr(name):
        m = re.search(r'\b' + name + r'\s*=\s*\{(.*?)\};', src, re.S)
        body = re.sub(r'/\*.*?\*/', '', m.group(1))
        vals = [int(x, 16) & 0xff for x in re.findall(r'0x[0-9A-Fa-f]+', body)]
        assert len(vals) in (256, 32), (name, len(vals))
        return vals
    return (arr('Xor_Ord1'), arr('Xor_Ord2'), arr('Xor_Ord3')), arr('HEADER')


def xor(data, t):
    x1, x2, x3 = t
    # key stream depends only on offset: build per-64K block quickly
    out = bytearray(data)
    for i in range(len(out)):
        out[i] ^= x1[i & 0xff] ^ x2[(i >> 8) & 0xff] ^ x3[(i >> 16) & 0xff]
    return out


def crc16(data, init=0):
    crc = init
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xffff
    return crc


def unpack(java, path, outdir):
    t, header = load_tables(java)
    d = xor(open(path, 'rb').read(), t)
    assert list(d[:0x20]) == header, 'header mismatch: not a standard-XOR package'
    count, hlen = struct.unpack('>II', d[0x20:0x28])
    print(f'{path}: {len(d)} B, {count} files, header 0x{hlen:x}')
    os.makedirs(outdir, exist_ok=True)
    end = 0
    for c in range(count):
        e = 0x30 + 0x20 * c
        name = d[e:e + 16].rstrip(b'\0 ').decode()
        off, ln = struct.unpack('>II', d[e + 16:e + 24])
        body = d[off:off + ln]
        ok = crc16(body[:-2]) == int.from_bytes(body[-2:], 'big')
        open(os.path.join(outdir, name), 'wb').write(body)   # includes its 2-byte CRC trailer
        print(f'  {name:16s} off 0x{off:06x} len 0x{ln:06x}  file CRC {"OK" if ok else "BAD"}')
        end = off + ln
    pk = crc16(d[:end], 0xcd18)
    print(f'  package CRC {"OK" if pk == int.from_bytes(d[end:end + 2], "big") else "BAD"} (0x{pk:04x})'
          f', trailer {d[end + 2:].hex()}')
    open(os.path.join(outdir, 'package_decrypted.bin'), 'wb').write(d)


def pack(java, out, files):
    t, header = load_tables(java)
    n = len(files)
    hlen = 0x30 + 0x20 * n
    buf = bytearray(header) + struct.pack('>II', n, hlen) + bytes(8)
    bodies = [bytearray(open(f, 'rb').read()) for f in files]
    off = hlen
    for f, b in zip(files, bodies):
        b[-2:] = crc16(b[:-2]).to_bytes(2, 'big')              # fix each file's own CRC
        buf += os.path.basename(f).encode().ljust(16, b'\0') + struct.pack('>II', off, len(b)) + bytes(8)
        off += len(b)
    for b in bodies:
        buf += b
    buf += crc16(buf, 0xcd18).to_bytes(2, 'big') + bytes(14)
    open(out, 'wb').write(xor(buf, t))
    print(f'{out}: {len(buf)} B')


if __name__ == '__main__':
    if len(sys.argv) >= 5 and sys.argv[1] == 'unpack':
        unpack(*sys.argv[2:5])
    elif len(sys.argv) >= 5 and sys.argv[1] == 'pack':
        pack(sys.argv[2], sys.argv[3], sys.argv[4:])
    else:
        sys.exit(__doc__)
