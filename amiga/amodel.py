# A small Amiga (A500, OCS) model on the 68000 model of m68k.py, for testing BlitBench 2 without an emulator: chip RAM
# (512 KB at 0), slow RAM (512 KB at $C00000), the custom chips' blitter (area mode with shifts, masks, minterms,
# descending mode and the fill; line mode with the octants, SING and the texture), DMACONR (never busy: a blit
# runs when BLTSIZE is written), and the rest of the custom registers kept as plain storage.
#   The line mode as the Hardware Reference Manual describes it: BLTCON1 bit 0 LINE, bit 1 SING (one dot a row),
#   bits 2-4 AUL / SUL / SUD, bit 6 SIGN; BLTAPTL the error (4 Sdelta - 2 Ldelta), BLTAMOD 4 (Sdelta - Ldelta),
#   BLTBMOD 4 Sdelta, BLTCMOD / BLTDMOD the row's bytes, BLTCON0 bits 12-15 the start pixel (ASH), BLTADAT $8000,
#   BLTSIZE (Ldelta + 1) << 6 | 2. SUD: the minor ('sometimes') step is up / down (so the major is left / right);
#   SUL: the minor step goes up / left; AUL: the major step goes up / left.
from m68k import Machine, BusError, AddrError, sx

CHIP, SLOW = 0x80000, 0x100000                 # (slow: more than an A500 has, so the tests can hold the program in one piece -
                                                 #  AmigaDOS loads it in hunks)
SLOWBASE = 0xc00000

def minterm(lf, a, b, c):
    r = 0
    if lf & 0x80: r |= a & b & c
    if lf & 0x40: r |= a & b & ~c
    if lf & 0x20: r |= a & ~b & c
    if lf & 0x10: r |= a & ~b & ~c
    if lf & 0x08: r |= ~a & b & c
    if lf & 0x04: r |= ~a & b & ~c
    if lf & 0x02: r |= ~a & ~b & c
    if lf & 0x01: r |= ~a & ~b & ~c
    return r & 0xffff

class ABlitter:
    def __init__(s, m): s.m = m; s.blits = 0; s.words = 0
    def r(s, off): return s.m.custom.get(off, 0)
    def ptr(s, off): return ((s.r(off) << 16) | s.r(off + 2)) & 0x7fffe
    def run(s):
        s.blits += 1
        con0, con1 = s.r(0x40), s.r(0x42)
        if con1 & 1: return s.line(con0, con1)
        size = s.r(0x58); h = size >> 6 or 1024; w = size & 63 or 64
        useA, useB, useC, useD = con0 & 0x800, con0 & 0x400, con0 & 0x200, con0 & 0x100
        ash, bsh, lf = con0 >> 12, con1 >> 12, con0 & 0xff
        desc = con1 & 2; fci = (con1 >> 2) & 1; ife = con1 & 8; efe = con1 & 16
        inc = -2 if desc else 2
        apt, bpt, cpt, dpt = s.ptr(0x50), s.ptr(0x4c), s.ptr(0x48), s.ptr(0x54)
        amod, bmod, cmod, dmod = (sx(s.r(o), 2) & ~1 for o in (0x64, 0x62, 0x60, 0x66))
        afwm, alwm = s.r(0x44), s.r(0x46)
        adat, bdat, cdat = s.r(0x74), s.r(0x72), s.r(0x70)
        m = s.m
        for y in range(h):
            aold = bold = 0; fc = fci
            for x in range(w):
                a = m.rw(apt) if useA else adat
                if useA: adat = a; apt += inc
                if x == 0: a &= afwm
                if x == w - 1: a &= alwm
                b = m.rw(bpt) if useB else bdat
                if useB: bdat = b; bpt += inc
                if desc:
                    ash_v = ((a << ash) | (aold >> (16 - ash))) & 0xffff if ash else a
                    bsh_v = ((b << bsh) | (bold >> (16 - bsh))) & 0xffff if bsh else b
                else:
                    ash_v = ((aold << 16 | a) >> ash) & 0xffff
                    bsh_v = ((bold << 16 | b) >> bsh) & 0xffff
                aold, bold = a, b
                c = m.rw(cpt) if useC else cdat
                if useC: cdat = c; cpt += inc
                d = minterm(lf, ash_v, bsh_v, c)
                if ife or efe:                     # the fill: right to left, the carry toggled at each set bit
                    out = 0
                    for i in range(16):
                        bit = (d >> i) & 1
                        if efe:
                            fc ^= bit; o = fc
                        else:
                            o = bit | fc; fc ^= bit
                        out |= o << i
                    d = out
                if useD: m.ww(dpt, d); dpt += inc; s.words += 1
            if desc: apt -= amod; bpt -= bmod; cpt -= cmod; dpt -= dmod
            else: apt += amod; bpt += bmod; cpt += cmod; dpt += dmod
        m.custom[0x50], m.custom[0x52] = (apt >> 16) & 0xffff, apt & 0xffff
        m.custom[0x54], m.custom[0x56] = (dpt >> 16) & 0xffff, dpt & 0xffff
        m.custom[0x4c], m.custom[0x4e] = (bpt >> 16) & 0xffff, bpt & 0xffff
        m.custom[0x48], m.custom[0x4a] = (cpt >> 16) & 0xffff, cpt & 0xffff
        # the holding registers keep the last words fetched (as the real blitter): a line blit after a blit that used
        # B DMA takes its texture from BLTBDAT, so whatever the B channel last read
        m.custom[0x74], m.custom[0x72], m.custom[0x70] = adat, bdat, cdat
    def line(s, con0, con1):
        m = s.m
        size = s.r(0x58); length = size >> 6 or 1024
        x = con0 >> 12; lf = con0 & 0xff
        sing, aul, sul, sud = con1 & 2, con1 & 4, con1 & 8, con1 & 16
        tex = s.r(0x72); tsh = con1 >> 12
        err = sx(s.r(0x52), 2)
        amod, bmod = sx(s.r(0x64), 2), sx(s.r(0x62), 2)
        row = sx(s.r(0x60), 2)
        addr = s.ptr(0x48); daddr = s.ptr(0x54)
        # the real blitter writes the line's first pixel through BLTDPT and every later one where C read (BLTDPT
        # takes BLTCPT's value after the first): with BLTDPT at a spare word the first pixel is left out - the
        # filled-vector trick, no CPU toggle needed
        dotted = False
        sign = con1 & 0x40                        # (the first step: BLTCON1's SIGN, as set - not the error's)
        for i in range(length):
            a = 0x8000 >> x
            if sing and dotted: a = 0
            tb = (tex >> ((tsh - i) & 15)) & 1        # (BSH: the texture's start bit, 0 the least significant - the HRM)
            c = m.rw(addr)
            d = minterm(lf, a, 0xffff if tb else 0, c)
            m.ww(daddr if i == 0 else addr, d); s.words += 1
            dotted = True
            def stepx(neg):
                nonlocal x, addr
                if neg:
                    x -= 1
                    if x < 0: x = 15; addr -= 2
                else:
                    x += 1
                    if x > 15: x = 0; addr += 2
            def stepy(neg):
                nonlocal addr, dotted
                addr += -row if neg else row; dotted = False
            if not sign:                          # (SIGN clear) the minor step too
                err += amod
                if sud: stepy(sul)
                else: stepx(sul)
            else:
                err += bmod
            if sud: stepx(aul)                    # the major step
            else: stepy(aul)
            err = sx(err, 2); sign = err < 0
        # as the real blitter (and WinUAE) leaves them: BLTCON0's ASH the next pixel, BLTCON1's SIGN the error's sign,
        # BLTAPTL the error, the C / D pointers moved on - a blit that reuses them without writing them starts wrong
        m.custom[0x40] = (con0 & 0x0fff) | (x << 12)
        m.custom[0x42] = (con1 & ~0x40) | (0x40 if err < 0 else 0)
        m.custom[0x52] = err & 0xffff
        m.custom[0x48], m.custom[0x4a] = (addr >> 16) & 0xffff, addr & 0xffff
        m.custom[0x54], m.custom[0x56] = (addr >> 16) & 0xffff, addr & 0xffff

class AMachine(Machine):
    def __init__(s):
        super().__init__(ramsize=CHIP + SLOW, blitter=False)
        s.custom = {}; s.ablt = ABlitter(s); s.in_irq = None
    def vbl_tick(s):
        """the vertical blank: a level 3 interrupt if INTENA has the master and VERTB on (and not already in one)"""
        s.vbls += 1
        ie = s.custom.get(0x9a, 0)
        if (ie & 0x4020) == 0x4020 and s.in_irq is None:
            s.in_irq = s.pc; s.push(s.pc, 4); s.push(s.sr_word(), 2); s.pc = s.rl(0x6c)   # (the flags kept for the rte)
    def step(s):
        if s.in_irq is not None and s.pc == s.in_irq and s.icount: s.in_irq = None
        return super().step()
    def tr(s, a):
        a &= 0xffffff
        if a < CHIP: return a
        if SLOWBASE <= a < SLOWBASE + SLOW: return a - SLOWBASE + CHIP
        return None
    def rb(s, a):
        a = s.chk(a, 1, False); t = s.tr(a)
        if t is not None: return s.mem[t]
        return s.io_rb(a)
    def rw(s, a):
        a = s.chk(a, 2, False); t = s.tr(a)
        if t is not None: return (s.mem[t] << 8) | s.mem[t + 1]
        if 0xdff000 <= a < 0xdff200:
            off = a - 0xdff000
            if off == 0x02: return s.custom.get(0x96, 0) & 0x3ff       # DMACONR: never busy
            if off == 0x1c: return s.custom.get(0x9a, 0)               # INTENAR
            return s.custom.get(off, 0)
        return (s.io_rb(a) << 8) | s.io_rb(a + 1)
    def io_rb(s, a):
        if 0xbfd000 <= a < 0xbff000: return s.custom.get(('cia', a), 0)
        if 0xdff000 <= a < 0xdff200:
            w = s.rw(a & ~1); return (w >> 8) & 0xff if not a & 1 else w & 0xff
        raise BusError('read $%06x' % a)
    def wb(s, a, v):
        a = s.chk(a, 1, True); t = s.tr(a)
        if t is not None: s.mem[t] = v & 0xff; return
        if 0xbfd000 <= a < 0xbff000: s.custom[('cia', a)] = v & 0xff; return
        raise BusError('write $%06x' % a)
    def ww(s, a, v):
        a = s.chk(a, 2, True); t = s.tr(a)
        if t is not None: s.mem[t] = (v >> 8) & 0xff; s.mem[t + 1] = v & 0xff; return
        if 0xdff000 <= a < 0xdff200:
            off = a - 0xdff000; v &= 0xffff
            if off in (0x96, 0x9a):                                 # DMACON, INTENA: set / clear
                cur = s.custom.get(off, 0)
                s.custom[off] = (cur | (v & 0x7fff)) if v & 0x8000 else (cur & ~v)
                return
            s.custom[off] = v
            if off == 0x58: s.ablt.run()
            return
        s.wb(a, v >> 8); s.wb(a + 1, v)
    def screen(s, base, rows=200):
        """the interleaved bitplanes at base (a row: plane 0's 40 bytes, then 1, 2, 3) as colour indices, rows x 320"""
        import numpy as np
        a = s.tr(base)
        raw = np.frombuffer(bytes(s.mem[a:a + rows * 160]), np.uint8).reshape(rows, 4, 40)
        out = np.zeros((rows, 320), np.uint8)
        for p in range(4): out |= (np.unpackbits(raw[:, p, :], axis=1) << p).astype(np.uint8)
        return out
