#!/usr/bin/env python3
"""Cross-reference helper on top of frdis (linear sweep, so data decoded as code adds some noise).

  xref.py IMAGE ADDR [ADDR...]     who references ADDR (ldi immediates, branch/call targets)
  xref.py IMAGE --into LO HI        branches/ldi from OUTSIDE [LO,HI) that land inside it
  xref.py IMAGE --ctx ADDR          ldi refs of ADDR with 4 following instructions
"""
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(__file__))
from frdis import dis, fmt  # noqa: E402

BASE = 0x80000


def sweep(img):
    """Return list of instructions in code areas; cache next to the image."""
    cache = img_path + '.ins.pkl'
    if os.path.exists(cache) and os.path.getmtime(cache) > os.path.getmtime(img_path):
        return pickle.load(open(cache, 'rb'))
    out = []
    a = BASE
    end = BASE + len(img) - 2
    while a < end - 6:
        try:
            i = dis(img, BASE, a)
        except Exception:
            a += 2
            continue
        out.append(tuple(i))
        a += i.size
    pickle.dump(out, open(cache, 'wb'))
    return out


if __name__ == '__main__':
    img_path = sys.argv[1]
    img = open(img_path, 'rb').read()
    ins = sweep(img)
    from frdis import Ins
    ins = [Ins(*t) for t in ins]
    args = sys.argv[2:]
    if args[0] == '--into':
        lo, hi = int(args[1], 16), int(args[2], 16)
        for i in ins:
            if lo <= i.addr < hi:
                continue
            for v in (i.target, i.imm if i.mnem.startswith('ldi') else None):
                if v is not None and lo <= v < hi:
                    print(fmt(i))
    elif args[0] == '--ctx':
        want = int(args[1], 16)
        idx = {i.addr: n for n, i in enumerate(ins)}
        for n, i in enumerate(ins):
            if i.mnem.startswith('ldi') and i.imm == want:
                print(' | '.join(fmt(x)[8:].strip() for x in ins[n:n + 5]), f'  @{i.addr:x}')
    else:
        for w in (int(x, 16) for x in args):
            hits = [i for i in ins if (i.target == w) or (i.mnem.startswith('ldi') and i.imm == w)]
            print(f'{w:#x}: {len(hits)} refs')
            for i in hits:
                print('   ', fmt(i))
