"""HAMLAB: the display as the chips make it from memory - a copper list run (its header's moves, then each line's
WAIT and moves), each plane fetched from its pointer (FETCH bytes a line, then its playfield's modulo), the odd and
even planes delayed by BPLCON1, decoded HAM6 / HAM8 from COLOR00 at each line's start. Used on the Amiga model's
memory: what the program would show. (C) 2026 Francis C Bullen - MIT licence"""
import numpy as np

def run(c, rw, cop):
    """-> the picture (200, 320, 3) from the copper list at cop; rw(addr) reads a word"""
    regs = {}; pal = [[0, 0, 0] for _ in range(256)]; con3 = [0x0c00]
    def move(reg, v):
        regs[reg] = v
        if reg == 0x106: con3[0] = v
        if 0x180 <= reg < 0x1c0:
            i = (reg - 0x180) // 2
            if c.aga:
                i += 32 * (con3[0] >> 13 & 7)
                for ch, sh in ((0, 8), (1, 4), (2, 0)):
                    n = v >> sh & 15
                    if con3[0] & 0x200: pal[i][ch] = (pal[i][ch] & 0xf0) | n
                    else: pal[i][ch] = n << 4 | n
            else:
                pal[i] = [(v >> 8 & 15) * 17, (v >> 4 & 15) * 17, (v & 15) * 17]
    a = cop; lines = {}; cur = None
    while True:
        w0, w1 = rw(a), rw(a + 2); a += 4
        if (w0, w1) == (0xffff, 0xfffe): break
        if w0 & 1:                                   # a WAIT: the moves after it belong to the next line
            cur = ((w0 >> 8) - 0x2b) & 0xff; lines[cur] = []
            continue
        if cur is None: move(w0 & 0x1fe, w1)
        else: lines[cur].append((w0 & 0x1fe, w1))
    ptr = [(regs.get(0xe0 + 4 * p, 0) << 16) | regs.get(0xe2 + 4 * p, 0) for p in range(c.NP)]
    S = c.SCROLL; F = c.FETCH
    out = np.zeros((200, 320, 3), np.uint8)
    for y in range(200):
        for reg, v in lines.get(y, []): move(reg, v)
        con1 = regs.get(0x102, 0)
        if c.aga:
            d1 = (con1 & 15) | (con1 >> 10 & 3) << 4; d2 = (con1 >> 4 & 15) | (con1 >> 14 & 3) << 4
        else: d1, d2 = con1 & 15, con1 >> 4 & 15
        pix = np.zeros(320, np.int32)
        for p in range(c.NP):
            raw = bytes(rw(ptr[p] + i) >> 8 for i in range(0, F, 1)) if False else bytes(
                (rw(ptr[p] + (i & ~1)) >> (0 if i & 1 else 8)) & 0xff for i in range(F))
            bits = np.unpackbits(np.frombuffer(raw, np.uint8)).astype(np.int32)
            d = d1 if p % 2 == 0 else d2
            pix |= bits[S - d:S - d + 320] << p
            mod = regs.get(0x108 if p % 2 == 0 else 0x10a, 0)
            if mod & 0x8000: mod -= 0x10000
            ptr[p] += F + mod
        curc = list(pal[0])
        for x in range(320):
            ctl, v = c.split(int(pix[x]))
            if ctl == 0: curc = list(pal[v])
            else:
                ch = {1: 2, 2: 0, 3: 1}[ctl]
                curc[ch] = (v << 4 | v) if not c.aga else (v << 2 | (curc[ch] & 3))
            out[y, x] = curc
    return out
