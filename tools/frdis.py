#!/usr/bin/env python3
"""Minimal Fujitsu FR (FR80/FR30 family, big-endian) disassembler for Nikon sub-CPU (A) firmware.

Encodings follow FrInstructionSet.java from simeonpilgrim/nikon-firmware-tools.

  frdis.py IMAGE BASE START END            linear disassembly
Library: dis(img, base, addr) -> Ins(addr, size, mnem, ops, imm, target, raw)
"""
import struct
import sys
from collections import namedtuple

Ins = namedtuple('Ins', 'addr size mnem ops imm target raw')
R = ['r%d' % i for i in range(13)] + ['ac', 'fp', 'sp']
R[13], R[14], R[15] = 'r13', 'r14', 'r15'
DED = ['tbr', 'rp', 'ssp', 'usp', 'mdh', 'mdl', 'd6', 'd7']
BR = ['bra', 'bno', 'beq', 'bne', 'bc', 'bnc', 'bn', 'bp', 'bv', 'bnv', 'blt', 'bge', 'ble', 'bgt', 'bls', 'bhi']

# op8 -> (mnemonic, kind) for the regular one-byte-opcode instructions
A_RR = {0x82: 'and', 0x92: 'or', 0x9a: 'eor', 0x8b: 'mov', 0xa2: 'addn', 0xa6: 'add', 0xa7: 'addc',
        0xaa: 'cmp', 0xab: 'mulu', 0xac: 'sub', 0xad: 'subc', 0xae: 'subn', 0xaf: 'mul', 0xb2: 'lsr',
        0xb6: 'lsl', 0xba: 'asr', 0xbb: 'muluh', 0xbf: 'mulh'}
A_MEMOP = {0x84: 'and', 0x85: 'andh', 0x86: 'andb', 0x94: 'or', 0x95: 'orh', 0x96: 'orb',
           0x9c: 'eor', 0x9d: 'eorh', 0x9e: 'eorb'}                       # rj,@ri
A_LD = {0x04: 'ld', 0x05: 'lduh', 0x06: 'ldub'}                              # @rj,ri
A_ST = {0x14: 'st', 0x15: 'sth', 0x16: 'stb'}                                # ri,@rj
A_LD13 = {0x00: 'ld', 0x01: 'lduh', 0x02: 'ldub'}                            # @(r13,rj),ri
A_ST13 = {0x10: 'st', 0x11: 'sth', 0x12: 'stb'}                              # ri,@(r13,rj)
C_BIT = {0x80: 'bandl', 0x81: 'bandh', 0x88: 'btstl', 0x89: 'btsth', 0x90: 'borl', 0x91: 'borh',
         0x98: 'beorl', 0x99: 'beorh'}                                       # #u4,@ri
C_IMM = {0xa0: ('addn', 0), 0xa1: ('addn2', -16), 0xa4: ('add', 0), 0xa5: ('add2', -16),
         0xa8: ('cmp', 0), 0xa9: ('cmp2', -16), 0xb0: ('lsr', 0), 0xb1: ('lsr2', 16),
         0xb4: ('lsl', 0), 0xb5: ('lsl2', 16), 0xb8: ('asr', 0), 0xb9: ('asr2', 16)}
E_ONE = {0x974: 'div0s', 0x975: 'div0u', 0x976: 'div1', 0x977: 'div2', 0x979: 'extub',
         0x97a: 'extsh', 0x97b: 'extuh', 0x97c: 'srch0', 0x97d: 'srch1', 0x97e: 'srchc', 0x978: 'extsb'}
Z = {0x9720: 'ret', 0x9730: 'reti', 0x9f20: 'ret:d', 0x9f30: 'inte', 0x9f60: 'div3', 0x9f70: 'div4s',
     0x9f90: 'leave', 0x9fa0: 'nop', 0x0790: 'pop ps', 0x1790: 'push ps'}
D_DMOV = {0x08: ('dmov', '@{4}', 'r13'), 0x09: ('dmovh', '@{2}', 'r13'), 0x0a: ('dmovb', '@{1}', 'r13'),
          0x0b: ('dmov', '@{4}', '@-r15'), 0x0c: ('dmov', '@{4}', '@r13+'), 0x0d: ('dmovh', '@{2}', '@r13+'),
          0x0e: ('dmovb', '@{1}', '@r13+'), 0x18: ('dmov', 'r13', '@{4}'), 0x19: ('dmovh', 'r13', '@{2}'),
          0x1a: ('dmovb', 'r13', '@{1}'), 0x1b: ('dmov', '@r15+', '@{4}'), 0x1c: ('dmov', '@r13+', '@{4}'),
          0x1d: ('dmovh', '@r13+', '@{2}'), 0x1e: ('dmovb', '@r13+', '@{1}')}


def s8(v):
    return v - 256 if v & 0x80 else v


def regmask(m, hi, rev):
    regs = [i for i in range(8) if m >> i & 1]
    if rev:
        regs = [7 - i for i in regs]
    return '(' + ','.join(R[i + (8 if hi else 0)] for i in sorted(regs)) + ')'


def dis(img, base, addr):
    o = addr - base
    w = struct.unpack_from('>H', img, o)[0]
    op, b = w >> 8, w & 0xff
    hi, lo = b >> 4, b & 0xf
    imm = target = None
    size = 2

    def mk(m, ops=''):
        return Ins(addr, size, m, ops, imm, target, img[o:o + size].hex())

    if op in A_RR:
        return mk(A_RR[op], f'{R[hi]},{R[lo]}')
    if op in A_MEMOP:
        return mk(A_MEMOP[op], f'{R[hi]},@{R[lo]}')
    if op in A_LD:
        return mk(A_LD[op], f'@{R[hi]},{R[lo]}')
    if op in A_ST:
        return mk(A_ST[op], f'{R[lo]},@{R[hi]}')
    if op in A_LD13:
        return mk(A_LD13[op], f'@(r13,{R[hi]}),{R[lo]}')
    if op in A_ST13:
        return mk(A_ST13[op], f'{R[lo]},@(r13,{R[hi]})')
    if op == 0x8a:
        return mk('xchb', f'@{R[hi]},{R[lo]}')
    if op == 0x03:
        return mk('ld', f'@(r15,{hi * 4:#x}),{R[lo]}')
    if op == 0x13:
        return mk('st', f'{R[lo]},@(r15,{hi * 4:#x})')
    if op in C_BIT:
        imm = hi
        return mk(C_BIT[op], f'#{hi:#x},@{R[lo]}')
    if op in C_IMM:
        m, adj = C_IMM[op]
        imm = hi + adj
        return mk(m, f'#{imm},{R[lo]}')
    if op == 0x9b:
        size = 4
        imm = hi << 16 | struct.unpack_from('>H', img, o + 2)[0]
        return mk('ldi:20', f'#{imm:#x},{R[lo]}')
    if 0x20 <= op < 0x80:
        k = op >> 4
        disp = s8(((w >> 4) & 0xff))
        sc = {2: 4, 3: 4, 4: 2, 5: 2, 6: 1, 7: 1}[k]
        m = {2: 'ld', 3: 'st', 4: 'lduh', 5: 'sth', 6: 'ldub', 7: 'stb'}[k]
        imm = disp * sc
        if k in (2, 4, 6):
            return mk(m, f'@(r14,{imm:#x}),{R[lo]}')
        return mk(m, f'{R[lo]},@(r14,{imm:#x})')
    if op >> 4 == 0xc:
        imm = (w >> 4) & 0xff
        return mk('ldi:8', f'#{imm:#x},{R[lo]}')
    if op >> 3 == 0x1a or op >> 3 == 0x1b:      # 0xd0..0xdf call / call:d rel11
        d = w & 0x7ff
        d = d - 0x800 if d & 0x400 else d
        target = addr + 2 + d * 2
        return mk('call:d' if op >= 0xd8 else 'call', f'{target:#x}')
    if op >> 4 in (0xe, 0xf):
        target = addr + 2 + s8(b) * 2
        return mk(BR[op & 0xf] + (':d' if op >> 4 == 0xf else ''), f'{target:#x}')
    if w in Z:
        return mk(Z[w])
    if op == 0x97 or op == 0x9f or op == 0x07 or op == 0x17 or op in (0xb3, 0xb7):
        top = w >> 4
        if top == 0x970:
            return mk('jmp', f'@{R[lo]}')
        if top == 0x971:
            return mk('call', f'@{R[lo]}')
        if top == 0x9f0:
            return mk('jmp:d', f'@{R[lo]}')
        if top == 0x9f1:
            return mk('call:d', f'@{R[lo]}')
        if top == 0x9f8:
            size = 6
            imm = struct.unpack_from('>I', img, o + 2)[0]
            return mk('ldi:32', f'#{imm:#x},{R[lo]}')
        if top in E_ONE:
            return mk(E_ONE[top], R[lo])
        if top == 0x070:
            return mk('pop', R[lo])
        if top == 0x170:
            return mk('push', R[lo])
        if top == 0x071:
            return mk('mov', f'{R[lo]},ps')
        if top == 0x171:
            return mk('mov', f'ps,{R[lo]}')
        if w & 0xfff0 == 0x0780:
            return mk('pop', DED[lo])
        if w & 0xfff0 == 0x1780:
            return mk('push', DED[lo])
        if op == 0xb3:
            return mk('mov', f'{R[lo]},{DED[hi]}')
        if op == 0xb7:
            return mk('mov', f'{DED[hi]},{R[lo]}')
        if top in (0x9fc, 0x9fd, 0x9fe, 0x9ff):
            size = 4
            return mk('cop?', '')
    if op in D_DMOV:
        m, a, bb = D_DMOV[op]
        sc = {'4': 4, '2': 2, '1': 1}[(a + bb).split('{')[1][0]]
        imm = b * sc
        f = lambda s: s.replace('{4}', f'{imm:#x}').replace('{2}', f'{imm:#x}').replace('{1}', f'{imm:#x}')
        return mk(m, f'{f(a)},{f(bb)}')
    if op == 0x0f:
        imm = b * 4
        return mk('enter', f'#{imm:#x}')
    if op == 0x1f:
        imm = b
        return mk('int', f'#{b:#x}')
    if op == 0xa3:
        imm = s8(b) * 4
        return mk('addsp', f'#{imm}')
    if op == 0x83:
        return mk('andccr', f'#{b:#x}')
    if op == 0x93:
        return mk('orccr', f'#{b:#x}')
    if op == 0x87:
        return mk('stilm', f'#{b:#x}')
    if op == 0x8c:
        return mk('ldm0', regmask(b, 0, 0))
    if op == 0x8d:
        return mk('ldm1', regmask(b, 1, 0))
    if op == 0x8e:
        return mk('stm0', regmask(b, 0, 1))
    if op == 0x8f:
        return mk('stm1', regmask(b, 1, 1))
    return mk('.word', f'{w:#06x}')


def linear(img, base, start, end):
    a = start
    while a < end:
        i = dis(img, base, a)
        yield i
        a += i.size


def fmt(i):
    return f'{i.addr:06x}: {i.raw:<12s} {i.mnem:<7s} {i.ops}'


if __name__ == '__main__':
    img = open(sys.argv[1], 'rb').read()
    base, s, e = (int(x, 16) for x in sys.argv[2:5])
    for i in linear(img, base, s, e):
        print(fmt(i))
