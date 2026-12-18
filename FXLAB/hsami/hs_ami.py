"""HSAMI: FXLAB's halftone sprite tests on the A500, to compare - the same 23 tests, the same precalculated frames
(each frame's buckets by animation frame and pixel offset, the count by level), run the same way: the count rises a
level at a time (past a list's end, whole lists of other frames of the loop too), each level timed (the most vertical
blanks of 3 frames, by CIA-A's count of vertical syncs), the most sprites for 1-5 VBLs recorded; the test ends past 5.
Then a results page, and HSAMI.TXT written once the machine is given back. The right mouse button: the next test; the
left: quit (the results so far saved).
The A500's way, its fastest: the 4 planes separate bitmaps (8000 bytes each). One plane: A the sprite (ASH its shift,
the last word masked off by BLTALWM, A's modulo -2), C and D the screen, D = A OR C. Masked: a cookie-cut a plane - A
the mask, B the plane, D = A ? B : C - and one colour (12: planes 0-1 D = NOT A AND C, 2-3 D = A OR C). 64 x 64: one
blit a plane, 5 words wide. The CPU's tests: the STE's 32-bit shifter, its offsets the A500's. Blitter nasty, no
interrupts. Last frame's boxes cleared (D only) or restored from a clean copy of the picture (A to D), a blit a plane;
the one-plane tests' plane 3 cleared by the blitter (rows 0-95) and the 68000 (rows 96-191) at once, both finished
before anything is drawn.
(C) 2026 Francis C Bullen - MIT licence"""
import os, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, '..'))
sys.path.insert(0, os.path.join(here, '..', '..', 'amiga'))
for p in (os.path.join(here, '..', '..', 'amiga'), '/home/claude/blitbench2/amiga'): sys.path.insert(0, p)
import numpy as np
import fx_hsprite as HS, fx_hsmask as HM
from font8 import FONT8

EQU = dict(COP2LC=0x084, COPJMP2=0x08a, CUSTOM=0xdff000, DMACONR=0x002, VPOSR=0x004, POTGOR=0x016, INTENAR=0x01c, BLTCON0=0x040, BLTCON1=0x042,
           BLTAFWM=0x044, BLTALWM=0x046, BLTCPT=0x048, BLTBPT=0x04c, BLTAPT=0x050, BLTDPT=0x054, BLTSIZE=0x058, BLTCMOD=0x060,
           BLTBMOD=0x062, BLTAMOD=0x064, BLTDMOD=0x066, COP1LC=0x080, COPJMP1=0x088, DMACON=0x096, INTENA=0x09a, INTREQ=0x09c)
LVO = dict(_LVOOpen=-30, _LVOClose=-36, _LVOWrite=-48, _LVOForbid=-132, _LVOPermit=-138, _LVOAllocMem=-198, _LVOFreeMem=-210,
           _LVOCloseLibrary=-414, _LVOOpenLibrary=-552, _LVOLoadView=-222, _LVOWaitTOF=-270)
MAXR, RES_VBL = 24, 400
_n = [0]
def bw():
    _n[0] += 1; l = '.xw%d' % _n[0]
    return '\ttst.b\tDMACONR(a5)\n%s:\tbtst\t#6,DMACONR(a5)\n\tbne.s\t%s\n' % (l, l)
def ste2ami(w):
    f = lambda v: ((v & 7) << 1) | (v >> 3)
    return (f(w >> 8 & 15) << 8) | (f(w >> 4 & 15) << 4) | f(w & 15)
def aoff(o): return (o // 160) * 40 + ((o % 160) // 8) * 2      # (an STE offset - y * 160 + word * 8 - as the A500's)
def words(name, vals, per=16):
    out = ['%s:' % name] if name else []
    for i in range(0, len(vals), per): out.append('\tdc.w\t' + ','.join('$%04x' % (v & 0xffff) for v in vals[i:i + per]))
    return '\n'.join(out) + '\n'
def lists(name, fn, P, L):
    out = ['%st:\tdc.l\t' % name + ','.join('%s%d' % (name, t) for t in range(P))]
    for t in range(P):
        out.append('%s%d:' % (name, t))
        for hdr, offs in HS.buckets(fn(t), L):
            out.append('\tdc.b\t' + ','.join(str(x) for x in hdr))
            if offs: out.append(words('', [aoff(o) for o in offs]).rstrip('\n'))
        out.append('\tdc.b\t$ff,0')
    out.append('\t.even')
    return '\n'.join(out) + '\n'

# ---------------------------------------------------------------- the sprites' data (chip) and each bucket's blit
def sprite_words(rows, W):
    """a row of W bits as W // 16 words"""
    return [(r >> (16 * (W // 16 - 1 - k))) & 0xffff for r in rows for k in range(W // 16)]
def one_plane(nm, frames, W, wide, H):
    """the one-plane tests' sprites: each frame's rows (chip), and a bucket's blit: BLTCON0, BLTALWM, A's modulo, C/D's
    modulo, BLTSIZE; A (the frame)"""
    dw = W // 16; chip = ''
    for f, rows in enumerate(frames): chip += words('am%sd%d' % (nm, f), sprite_words(rows, W))
    tab = ['am%sb:' % nm]
    for i in range(64):
        f, s = i >> 4, i & 15
        fit = s + wide <= 16 * dw
        w = dw if fit else dw + 1
        tab.append('\tdc.w\t$%04x,$%04x,%d,%d,%d,0\n\tdc.l\tam%sd%d' % ((s << 12) | 0x0bfa, 0xffff if fit else 0, 0 if fit else -2,
                                                                   40 - 2 * w, (H << 6) | w, nm, min(f, len(frames) - 1)))
    return chip, '\n'.join(tab) + '\n'

def masked(nm, var, mrows, prows, W, H, nfr):
    """the masked tests' sprites: a frame's mask, then its planes (chip); a bucket's blit: BLTCON0, BLTCON1, BLTALWM,
    A's and B's modulo, C/D's, BLTSIZE; A (the mask), then B for each plane"""
    dw = W // 16; chip = ''; n = var['n']
    for f in range(nfr):
        chip += words('am%sm%d' % (nm, f), sprite_words(mrows(f), W))
        if not var.get('one'):
            for p in range(4 - n, 4): chip += words('am%sp%d_%d' % (nm, f, p), sprite_words(prows(f, p), W))
    tab = ['am%sb:' % nm]
    for i in range(16 * nfr):
        f, s = i >> 4, i & 15
        w = dw if s == 0 else dw + 1
        con0 = (s << 12) | (0x0b0a if var.get('one') else 0x0fca)
        tab.append('\tdc.w\t$%04x,$%04x,$%04x,%d,%d,%d\n\tdc.l\tam%sm%d' % (con0, s << 12, 0xffff if s == 0 else 0, 0 if s == 0 else -2,
                                                                         40 - 2 * w, (H << 6) | w, nm, f) +
                   ''.join(',am%sp%d_%d' % (nm, f, p) for p in range(4 - n, 4)) * (not var.get('one')))
    return chip, '\n'.join(tab) + '\n'

HEAD = r'''	moveq	#0,d5
	move.b	0(a0,d4.w),d5			; this level's
	moveq	#0,d3
	move.b	%(LAST)d(a0),d3			; (all of them: the rest passed over)
	sub.w	d5,d3
	move.w	d3,amsk
	add.w	d5,amcn
	lea	%(HDR)d(a0),a0
	subq.w	#1,d5
	bmi	.xsk
'''
TAIL = r'''.xsk:	move.w	amsk,d3
	add.w	d3,d3
	add.w	d3,a0
	bra	.xbk
.xdn:	rts
'''
def b_one(nm, L):
    """one plane, the blitter: a bucket's BLTCON0, masks, modulos, size; each sprite C, B, A, D in one MOVEM and BLTSIZE"""
    hdr = (1 + L + 1) & ~1
    return r'''am_b%(N)s:
%(W0)s	clr.w	BLTCON1(a5)
	move.w	#-1,BLTAFWM(a5)
.xbk:	tst.b	(a0)
	bmi	.xdn
''' % dict(N=nm, W0=bw()) + HEAD % dict(LAST=L, HDR=hdr) + r'''	moveq	#0,d0
	move.b	-%(HDR)d(a0),d0			; the bucket: frame * 16 + offset
	lsl.w	#4,d0
	lea	am%(N)sb,a2
	add.w	d0,a2
%(W1)s	move.w	(a2)+,BLTCON0(a5)
	move.w	(a2)+,BLTALWM(a5)
	move.w	(a2)+,BLTAMOD(a5)
	move.w	(a2),BLTCMOD(a5)
	move.w	(a2)+,BLTDMOD(a5)
	move.w	(a2)+,d6			; BLTSIZE
	addq.l	#2,a2
	move.l	(a2)+,d3			; A: the frame
.xsp:	move.w	(a0)+,d0			; C and D: the screen
	lea	0(a4,d0.w),a1
	move.l	a1,d1
%(W2)s	movem.l	d1-d3/a1,BLTCPT(a5)
	move.w	d6,BLTSIZE(a5)
	dbra	d5,.xsp
''' % dict(N=nm, HDR=hdr, W1=bw(), W2=bw()) + TAIL

def b_masked(nm, var, L, W, H):
    """masked, the blitter: a pass a plane over the bucket's sprites - a cookie-cut each (one colour: D = NOT A AND C,
    then D = A OR C)"""
    n = var['n']; B = 4 - n; hdr = (1 + L + 1) & ~1
    one = var.get('one')
    planes = [0, 1, 2, 3] if one else list(range(B, 4))
    s = r'''am_b%(N)s:
%(W0)s	moveq	#-1,d0
	move.w	d0,BLTAFWM(a5)
.xbk:	tst.b	(a0)
	bmi	.xdn
''' % dict(N=nm, W0=bw()) + HEAD % dict(LAST=L, HDR=hdr) + r'''	moveq	#0,d0
	move.b	-%(HDR)d(a0),d0
	mulu	#%(TB)d,d0
	lea	am%(N)sb,a2
	add.w	d0,a2
%(W1)s	move.w	(a2)+,d7			; BLTCON0
	move.w	(a2)+,BLTCON1(a5)
	move.w	(a2)+,BLTALWM(a5)
	move.w	(a2),BLTAMOD(a5)
	move.w	(a2)+,BLTBMOD(a5)
	move.w	(a2),BLTCMOD(a5)
	move.w	(a2)+,BLTDMOD(a5)
	move.w	(a2)+,d6			; BLTSIZE
	move.l	(a2)+,d3			; A: the mask
''' % dict(N=nm, HDR=hdr, TB=16 + 4 * (0 if one else n), W1=bw())
    for k, p in enumerate(planes):
        con = ('\tmove.w\td7,d0\n' + ('\tand.w\t#$ff00,d0\n\tor.w\t#$000a,d0\n' if p < 2 else '\tand.w\t#$ff00,d0\n\tor.w\t#$00fa,d0\n')) if one else '\tmove.w\td7,d0\n'
        s += con + bw() + '\tmove.w\td0,BLTCON0(a5)\n'
        if not one: s += '\tmove.l\t(a2)+,d2\t\t\t; B: plane %d\n' % p
        s += r'''	move.w	d5,d0
	move.l	a0,-(sp)
	lea	%(PO)d(a4),a3
.xp%(K)d:	move.w	(a0)+,d1
	lea	0(a3,d1.w),a1
	move.l	a1,d1
%(W)s	movem.l	d1-d3/a1,BLTCPT(a5)
	move.w	d6,BLTSIZE(a5)
	dbra	d0,.xp%(K)d
	move.l	(sp)+,a0
''' % dict(K=k, PO=8000 * p, W=bw())
    s += '\tmove.w\td5,d0\n\taddq.w\t#1,d0\n\tadd.w\td0,d0\n\tadd.w\td0,a0\n'
    return s + TAIL

def clear_box(nm, planes, W, H, L, restore):
    """last frame's boxes: a blit a plane - D only (zeros), or A to D from the clean picture"""
    hdr = (1 + L + 1) & ~1; w = W // 16 + 1
    s = r'''am_k%(N)s:
%(W0)s	moveq	#-1,d0
	move.l	d0,BLTAFWM(a5)
	move.w	#%(MOD)d,BLTDMOD(a5)
	move.w	#%(MOD)d,BLTAMOD(a5)
	clr.w	BLTCON1(a5)
	move.w	#$%(C0)04x,BLTCON0(a5)
	move.w	#%(SZ)d,d6
	move.l	clean,a3
.xbk:	tst.b	(a0)
	bmi	.xdn
''' % dict(N=nm, W0=bw(), MOD=40 - 2 * w, C0=0x09f0 if restore else 0x0100, SZ=(H << 6) | w) + \
        HEAD.replace('\tadd.w\td5,amcn\n', '') % dict(LAST=L, HDR=hdr) + '.xsp:\tmove.w\t(a0)+,d1\n'
    s += '\tlea\t%d(a4),a1\n\tadd.w\td1,a1\n' % (8000 * planes[0])
    if restore: s += '\tlea\t%d(a3),a2\n\tadd.w\td1,a2\n' % (8000 * planes[0])
    for k, p in enumerate(planes):
        if k: s += '\tadd.w\t#8000,a1\n' + ('\tadd.w\t#8000,a2\n' if restore else '')
        s += bw() + '\tmove.l\ta1,BLTDPT(a5)\n' + ('\tmove.l\ta2,BLTAPT(a5)\n' if restore else '') + '\tmove.w\td6,BLTSIZE(a5)\n'
    s += '\tdbra\td5,.xsp\n'
    return s + TAIL.replace('.xsk:', '.xsk:')

# ---------------------------------------------------------------- the CPU's routines (the STE's shifter, the A500's offsets)
def _o(x): return '%d(a1)' % x if x else '(a1)'
def c_one(nm, rows, W, L, frames_lab):
    """one plane, the CPU: 16 wide ROR.L / ROL.L (8 x 8: LSR.W, one word, offset 0-8); 32 wide LSR.L + LSL.W"""
    hdr = (1 + L + 1) & ~1
    def body(kind):
        out = []
        for r in range(rows):
            o = 40 * r
            if kind == 'w': out += ['\tmove.w\t(a2)+,d0', '\tlsr.w\td2,d0', '\tor.w\td0,%s' % _o(o)]
            elif kind == '32': out += ['\tmove.l\t(a2)+,d0', '\tmove.l\td0,d1', '\tlsr.l\td2,d0', '\tlsl.w\td7,d1', '\tor.w\td1,%s' % _o(o + 4),
                                       '\tor.w\td0,%s' % _o(o + 2), '\tswap\td0', '\tor.w\td0,%s' % _o(o)]
            else: out += ['\tmove.l\t(a2)+,d0', '\t%s.l\td2,d0' % kind, '\tor.w\td0,%s' % _o(o), '\tswap\td0', '\tor.w\td0,%s' % _o(o + 2)]
        return '\n'.join(out) + '\n'
    s = r'''am_c%(N)s:
.xbk:	tst.b	(a0)
	bmi	.xdn
''' % dict(N=nm) + HEAD % dict(LAST=L, HDR=hdr) + r'''	moveq	#0,d0
	move.b	-%(HDR)d(a0),d0
	moveq	#15,d2
	and.w	d0,d2				; the offset
	lsr.w	#4,d0
	mulu	#%(FB)d,d0			; the frame's rows (longs)
''' % dict(HDR=hdr, FB=rows * 4)
    if W == 32:
        s += '\tmoveq\t#16,d7\n\tsub.w\td2,d7\n\tlea\t%sl,a3\n\tadd.w\td0,a3\n.xs:\tmove.w\t(a0)+,d1\n\tlea\t0(a4,d1.w),a1\n\tmove.l\ta3,a2\n' % frames_lab + \
             body('32') + '\tdbra\td5,.xs\n'
    else:
        lo = ('\tlea\t%sw,a3\n\tlsr.w\t#1,d0\n\tadd.w\td0,a3\n' % frames_lab, body('w')) if rows == 8 else ('\tlea\t%sl,a3\n\tadd.w\td0,a3\n' % frames_lab, body('ror'))
        s += '\tcmp.w\t#8,d2\n\tbhi\t.xrl\n' + lo[0] + '.xr:\tmove.w\t(a0)+,d1\n\tlea\t0(a4,d1.w),a1\n\tmove.l\ta3,a2\n' + lo[1] + \
             '\tdbra\td5,.xr\n\tbra\t.xsk\n.xrl:\tneg.w\td2\n\tadd.w\t#16,d2\n\tlea\t%sk,a3\n\tadd.w\td0,a3\n' % frames_lab + \
             '.xk:\tmove.w\t(a0)+,d1\n\tlea\t0(a4,d1.w),a1\n\tmove.l\ta3,a2\n' + body('rol') + '\tdbra\td5,.xk\n'
    return s + TAIL

def c_masked(nm, var, W, H, L, lab):
    """masked, the CPU: 16 x 16 a row ROR.L / ROL.L; 64 x 64 a row's halves LSR.L + LSL.W - the mask NOTed and ANDed,
    then each plane ORed (one colour: ORed into planes 2-3, ANDed out of 0-1)"""
    n = var['n']; B = 4 - n; one = var.get('one'); hdr = (1 + L + 1) & ~1
    nl = 1 if one else 1 + n
    def row16(op, o):
        out = ['\tmove.l\t(a2)+,d0', '\t%s.l\td2,d0' % op]
        if one:
            return out + ['\tor.w\td0,%s' % _o(o + 16000), '\tor.w\td0,%s' % _o(o + 24000), '\tswap\td0', '\tor.w\td0,%s' % _o(o + 16002),
                          '\tor.w\td0,%s' % _o(o + 24002), '\tnot.l\td0', '\tand.w\td0,%s' % _o(o + 2), '\tand.w\td0,%s' % _o(o + 8002),
                          '\tswap\td0', '\tand.w\td0,%s' % _o(o), '\tand.w\td0,%s' % _o(o + 8000)]
        out += ['\tnot.l\td0'] + ['\tand.w\td0,%s' % _o(o + 8000 * p) for p in range(B, 4)] + ['\tswap\td0'] + \
               ['\tand.w\td0,%s' % _o(o + 2 + 8000 * p) for p in range(B, 4)]
        for p in range(B, 4): out += ['\tmove.l\t(a2)+,d0', '\t%s.l\td2,d0' % op, '\tor.w\td0,%s' % _o(o + 8000 * p), '\tswap\td0', '\tor.w\td0,%s' % _o(o + 2 + 8000 * p)]
        return out
    def half64(o):
        ld = ['\tmove.l\t(a2)+,d0', '\tmove.l\td0,d1', '\tlsr.l\td2,d0', '\tlsl.w\td7,d1']
        if one:
            return ld + ['\tor.w\td1,%s' % _o(o + 4 + 16000), '\tor.w\td1,%s' % _o(o + 4 + 24000), '\tor.w\td0,%s' % _o(o + 2 + 16000),
                         '\tor.w\td0,%s' % _o(o + 2 + 24000), '\tswap\td0', '\tor.w\td0,%s' % _o(o + 16000), '\tor.w\td0,%s' % _o(o + 24000),
                         '\tswap\td0', '\tnot.l\td0', '\tnot.w\td1', '\tand.w\td1,%s' % _o(o + 4), '\tand.w\td1,%s' % _o(o + 8004),
                         '\tand.w\td0,%s' % _o(o + 2), '\tand.w\td0,%s' % _o(o + 8002), '\tswap\td0', '\tand.w\td0,%s' % _o(o), '\tand.w\td0,%s' % _o(o + 8000)]
        out = ld + ['\tnot.l\td0', '\tnot.w\td1'] + ['\tand.w\td1,%s' % _o(o + 4 + 8000 * p) for p in range(B, 4)] + \
              ['\tand.w\td0,%s' % _o(o + 2 + 8000 * p) for p in range(B, 4)] + ['\tswap\td0'] + ['\tand.w\td0,%s' % _o(o + 8000 * p) for p in range(B, 4)]
        for p in range(B, 4):
            out += ld + ['\tor.w\td1,%s' % _o(o + 4 + 8000 * p), '\tor.w\td0,%s' % _o(o + 2 + 8000 * p), '\tswap\td0', '\tor.w\td0,%s' % _o(o + 8000 * p)]
        return out
    s = r'''am_c%(N)s:
.xbk:	tst.b	(a0)
	bmi	.xdn
''' % dict(N=nm) + HEAD % dict(LAST=L, HDR=hdr) + r'''	moveq	#0,d0
	move.b	-%(HDR)d(a0),d0
	moveq	#15,d2
	and.w	d0,d2
	lsr.w	#4,d0
	mulu	#%(FB)d,d0
''' % dict(HDR=hdr, FB=H * 4 * nl * (2 if W == 64 else 1))
    if W == 64:
        s += '\tmoveq\t#16,d7\n\tsub.w\td2,d7\n\tlea\t%sl,a3\n\tadd.l\td0,a3\n.xs:\tmove.w\t(a0)+,d1\n\tlea\t0(a4,d1.w),a1\n\tmove.l\ta3,a2\n\tmoveq\t#63,d6\n.xrw:\n' % lab + \
             '\n'.join(half64(0) + half64(4)) + '\n\tlea\t40(a1),a1\n\tdbra\td6,.xrw\n\tdbra\td5,.xs\n'
    else:
        s += '\tcmp.w\t#8,d2\n\tbhi\t.xrl\n\tlea\t%sl,a3\n\tadd.l\td0,a3\n.xr:\tmove.w\t(a0)+,d1\n\tlea\t0(a4,d1.w),a1\n\tmove.l\ta3,a2\n' % lab + \
             '\n'.join(sum((row16('ror', 40 * r) for r in range(H)), [])) + '\n\tdbra\td5,.xr\n\tbra\t.xsk\n' + \
             '.xrl:\tneg.w\td2\n\tadd.w\t#16,d2\n\tlea\t%sk,a3\n\tadd.l\td0,a3\n.xk:\tmove.w\t(a0)+,d1\n\tlea\t0(a4,d1.w),a1\n\tmove.l\ta3,a2\n' % lab + \
             '\n'.join(sum((row16('rol', 40 * r) for r in range(H)), [])) + '\n\tdbra\td5,.xk\n'
    return s + TAIL

def cpu_tables(lab, rows_of_frames, W):
    """the CPU's rows as longs: 16 wide, low (ROR) and high (ROL) forms; 8 wide words (and high longs); 32 wide longs"""
    out = ''
    if W == 8:
        out += words(lab + 'w', [r for f in rows_of_frames for r in f[0]])
        out += words(lab + 'k', [v for f in rows_of_frames for r in f[0] for v in (r, 0)])
    elif W == 32:
        out += words(lab + 'l', [v for f in rows_of_frames for r in f[0] for v in (r >> 16, r & 0xffff)])
    else:
        out += words(lab + 'l', [v for f in rows_of_frames for row in zip(*f) for r in row for v in (0, r)])
        out += words(lab + 'k', [v for f in rows_of_frames for row in zip(*f) for r in row for v in (r, 0)])
    return out

# ---------------------------------------------------------------- the tests (as the STE's, in the same order)
G1 = [('BULLETS BLT', 'B', 'b', 'nasty'), ('BULLETS BLT NIC', 'B', 'b', 'nice'), ('BULLETS COP', 'B', 'q', 'nice'),
      ('BULLETS COP NAS', 'B', 'q', 'nasty'), ('BULLETS CPU', 'B', 'c', 'nasty'), ('SWARM 16 BLT', 'S', 'b', 'nasty'),
      ('SWARM 16 COP', 'S', 'q', 'nice'), ('SWARM 16 COP NA', 'S', 'q', 'nasty'), ('SWARM 16 CPU', 'S', 'c', 'nasty'),
      ('BIG 32 BLT', 'G', 'b', 'nasty'), ('BIG 32 COP', 'G', 'q', 'nice'), ('BIG 32 CPU', 'G', 'c', 'nasty')]
LAB1 = ['BULLETS 8x8 - BLITTER, NASTY', 'BULLETS 8x8 - BLITTER, NICE', 'BULLETS 8x8 - COPPER, NICE', 'BULLETS 8x8 - COPPER, NASTY',
        'BULLETS 8x8 - CPU, 32-BIT SHIFT', 'SWARM 16x16 - BLITTER, NASTY', 'SWARM 16x16 - COPPER, NICE', 'SWARM 16x16 - COPPER, NASTY',
        'SWARM 16x16 - CPU, 32-BIT SHIFT', 'BIG 32x32 - BLITTER, NASTY', 'BIG 32x32 - COPPER, NICE', 'BIG 32x32 - CPU, 32-BIT SHIFT']
LAB2 = ['MASKED %s %s - %s' % (sz, v, w) for sz in ('16x16', '64x64') for v in ('1 PLANE (ONE COLOUR)', '2 PLANES', '3 PLANES', '4 PLANES (FULL)')
        for w in ('BLITTER', 'COPPER', 'CPU')]
G1K = dict(B=(HS.PB, HS.LB, 23, 1), S=(HS.PS, HS.LS, 11, 0), G=(HS.PG, HS.LG, 11, 2))    # (repeat, levels, stride, colours)
def tests():
    T, META = [], []
    for i, (nm, k, w, mode) in enumerate(G1):
        P, L, st, kind = G1K[k]
        T.append(('am_s%d' % i, 'am_qclr3' if w == 'q' else 'am_clr3', None, 'am_%s%s' % (w, k), 'am%st' % k, nm, P, L, st, 24000))
        META.append(dict(kind=k, method=w, nasty=mode == 'nasty', colours=kind))
    for sz in (16, 64):
        for k, vi in enumerate(HM.VORD):                    # (1 plane - one colour, 2, 3, 4)
            for w in 'bqc':
                c = 'R%d' % sz if k in (0, 3) else '%d_%d' % (k + 1, sz)
                clr = ('am_q' if w == 'q' else 'am_k') + c
                T.append(('am_s%d' % len(T), None, clr, 'am_%sM%d_%d' % (w, k, sz), 'amM%dt' % sz,
                          'M%d %dPL %s' % (sz, k + 1, dict(b='BLT', q='COP', c='CPU')[w]),
                          HM.P if sz == 16 else HM.P6, HM.L if sz == 16 else HM.L6, 11 if sz == 16 else 23, 0))
                META.append(dict(kind='M', sz=sz, k=k, vi=vi, method=w, nasty=w == 'b'))
    return T, META
TESTS, META = tests()
NT = len(TESTS)

def pic_planes(img, n):
    """a picture's first n planes, rows 0-191: plane by plane, 20 words a row"""
    return [int(''.join(str((img[y, 16 * w + i] >> p) & 1) for i in range(16)), 2) for p in range(n) for y in range(192) for w in range(20)]
VARPIC = {0: ('amp3', 3), 1: ('amp3', 3)}                   # (group 1: the 8-colour picture)

RUNNER = r'''
;;; ---- the runner: a test's set-up, then each frame: timed, the level judged, cleared, drawn, the count shown
do_frame:
	lea	CUSTOM,a5
	tst.w	st
	bne	res_frame
	move.w	ti,d0
	cmp.w	cur,d0
	beq.s	.xgo
	move.w	d0,cur				; a new test: its set-up; from the bottom
	clr.w	lv
	clr.w	fa
	clr.w	mx
	clr.w	lm
	clr.w	o0+4
	clr.w	o1+4
	clr.l	copok
	move.w	#-1,bl
	clr.l	pb
	bsr	ent
	move.l	(a4),a1
	jsr	(a1)
	bsr	tod
	move.l	d0,ck
.xgo:	move.l	pb,d0				; (a test that blends: colours 8-15, 3 s each)
	beq.s	.xnb
	move.l	d0,a2
	bsr	tod
	divu	#150,d0
	and.w	#3,d0
	cmp.w	bl,d0
	beq.s	.xnb
	move.w	d0,bl
	lsl.w	#4,d0
	add.w	d0,a2
	lea	copc0+34,a0
	lea	copc1+34,a1
	moveq	#7,d1
.xbl:	move.w	(a2),(a0)
	move.w	(a2)+,(a1)
	addq.l	#4,a0
	addq.l	#4,a1
	dbra	d1,.xbl
.xnb:	bsr	tod				; the timing: the vertical blanks the last frame took
	move.l	d0,d1
	sub.l	ck,d0
	and.l	#$ffffff,d0
	move.l	d1,ck
	move.w	d0,lm
	addq.w	#1,fa
	cmp.w	#3,fa				; (a level's first two frames: settling - a copper test's first
	blo	.xm9				;  was built before the level changed)
	cmp.w	mx,d0
	bls.s	.xm1
	move.w	d0,mx
.xm1:	cmp.w	#5,fa
	blo	.xm9
	tst.w	skipt				; (the right button: this test ends)
	bne.s	.xdn
	move.w	mx,d0
	cmp.w	#5,d0
	bhi.s	.xdn
	move.w	ti,d1
	mulu	#10,d1
	lea	rc,a0
	add.w	d1,a0
	move.w	d0,d1
	subq.w	#1,d1
	add.w	d1,d1
	add.w	d1,a0
	moveq	#5,d2
	sub.w	d0,d2
.xm2:	move.w	cl,(a0)+
	dbra	d2,.xm2
	clr.w	fa
	clr.w	mx
	addq.w	#1,lv
	bsr	ent
	moveq	#0,d0
	move.w	lv,d0
	divu	26(a4),d0
	cmp.w	#%(MAXR)d,d0
	blo.s	.xm9
.xdn:	bsr	qstop
	clr.w	skipt
	addq.w	#1,ti				; past 5 (or the lists' end): the next test - its set-up first
	cmp.w	#%(NT)d,ti			; (this frame drawn by it: its routines need it)
	blo	do_frame
	move.w	#1,st				; all done: the results
	bra	showres
.xm9:	bsr	ent
	tst.w	cop
	bne	cop_frame
	move.l	drawscr,a3
	add.w	30(a4),a3
	move.l	a3,a4b
	move.l	4(a4),d0			; cleared: all at once,
	beq.s	.xc1
	move.l	d0,a1
	move.l	a3,a4
	jsr	(a1)
	bsr	ent
.xc1:	lea	o0,a3				; or last frame's lists on this screen
	tst.w	bufi
	beq.s	.xc2
	lea	o1,a3
.xc2:	move.l	8(a4),d0
	beq.s	.xc9
	tst.w	4(a3)
	beq.s	.xc9
	move.w	(a3),d6
	move.w	2(a3),d5
	move.l	a3,-(sp)
	bsr	walk
	move.l	(sp)+,a3
	bsr	ent
.xc9:	move.w	t,(a3)				; (this frame's, for the next on this screen)
	move.w	lv,2(a3)
	move.w	#1,4(a3)
	clr.w	amcn
	move.l	12(a4),d0			; drawn
	move.w	t,d6
	move.w	lv,d5
	bsr	walk
	move.w	amcn,cl
digits:	move.w	cl,d0				; the count (4 digits), the last frame's VBLs
	ext.l	d0
	divu	#1000,d0
	moveq	#32,d1
	bsr	ch
	clr.w	d0
	swap	d0
	divu	#100,d0
	moveq	#33,d1
	bsr	ch
	clr.w	d0
	swap	d0
	divu	#10,d0
	move.l	d0,-(sp)
	moveq	#34,d1
	bsr	ch
	move.l	(sp)+,d0
	swap	d0
	moveq	#35,d1
	bsr	ch
	move.w	lm,d0
	cmp.w	#9,d0
	bls.s	.xv0
	moveq	#9,d0
.xv0:	moveq	#38,d1
	bra	ch
ent:	move.w	ti,d0				; a4: the test's entry
	lsl.w	#5,d0
	lea	tab,a4
	add.w	d0,a4
	rts
;;; the lists for frame d6 at level d5 through routine d0 (its a0 the list, d4 the count's place, a4 the screen)
walk:	move.l	d0,rt
	moveq	#0,d1
	move.w	d5,d1
	divu	26(a4),d1
	move.w	d1,rr
	swap	d1
	move.w	d1,ll
	move.w	d6,tt
.xr:	tst.w	rr
	beq.s	.xlst
	bsr	ent
	move.w	26(a4),d4
	bsr.s	.xone
	bsr	ent
	move.w	tt,d0
	add.w	28(a4),d0
	move.w	d0,tt
	subq.w	#1,rr
	bra.s	.xr
.xlst:	bsr	ent
	move.w	ll,d4
	addq.w	#1,d4
.xone:	move.w	tt,d0
	and.w	24(a4),d0
	lsl.w	#2,d0
	move.l	16(a4),a0
	move.l	0(a0,d0.w),a0
	move.l	rt,a1
	move.l	a4b,a4
	lea	CUSTOM,a5
	jmp	(a1)
;;; character d0.w at column d1, rows 192-199: planes 0-2 (the first tests) or 0-3
ch:	movem.l	d0-d2/a0-a2,-(sp)
	lea	digs,a0
	lsl.w	#3,d0
	add.w	d0,a0
	move.l	drawscr,a2
	add.w	#192*40,a2
	add.w	d1,a2
	moveq	#7,d1
.xc0:	move.b	(a0)+,d0
	move.b	d0,(a2)
	move.b	d0,8000(a2)
	move.b	d0,16000(a2)
	tst.w	grp
	beq.s	.xc3
	move.b	d0,24000(a2)
.xc3:	lea	40(a2),a2
	dbra	d1,.xc0
	movem.l	(sp)+,d0-d2/a0-a2
	rts
;;; ---- the results: a page in both screens (and the text for HSAMI.TXT); shown, then the end
showres:
	bsr	qstop
	lea	copc0+2,a0
	lea	copc1+2,a1
	clr.w	(a0)
	clr.w	(a1)
	moveq	#14,d0
.xpw:	addq.l	#4,a0
	addq.l	#4,a1
	move.w	#$fff,(a0)
	move.w	#$fff,(a1)
	dbra	d0,.xpw
	lea	txt,a5
	lea	hd,a3
	bsr	.xrow
	moveq	#0,d7
.xt:	move.w	d7,d0				; a test: its name, its 5 counts
	lsl.w	#5,d0
	lea	tab+20,a0
	move.l	0(a0,d0.w),a0
	lea	ln,a1
	moveq	#14,d0
.xn:	move.b	(a0)+,(a1)+
	dbra	d0,.xn
	move.w	d7,d0
	mulu	#10,d0
	lea	rc,a2
	add.w	d0,a2
	moveq	#4,d6
.xk:	move.b	#' ',(a1)+
	moveq	#0,d0
	move.w	(a2)+,d0
	moveq	#3,d5
	lea	4(a1),a1
	move.l	a1,a0
.xdg:	divu	#10,d0
	swap	d0
	add.b	#'0',d0
	move.b	d0,-(a0)
	clr.w	d0
	swap	d0
	dbra	d5,.xdg
	moveq	#2,d5
.xz:	cmp.b	#'0',(a0)
	bne.s	.xzz
	move.b	#' ',(a0)+
	dbra	d5,.xz
.xzz:	dbra	d6,.xk
	lea	ln,a3
	bsr	.xrow
	addq.w	#1,d7
	cmp.w	#%(NT)d,d7
	blo	.xt
	move.w	#1,resok
	clr.w	tm
	moveq	#0,d7
	bra	page
.xrow:	moveq	#39,d0				; a3: 40 characters into the text
.xfr:	move.b	(a3)+,(a5)+
	dbra	d0,.xfr
	move.b	#10,(a5)+
	rts
;;; a page of the results: the heading, then the tests from d7 (23 at most), both screens
page:	movem.l	d0-d7/a0-a6,-(sp)
	move.l	scrs,a0
	bsr	clrscr
	move.l	scrs+4,a0
	bsr	clrscr
	moveq	#0,d6				; (the row)
	lea	txt,a3
	bsr.s	.xpr
	move.w	d7,d5
.xpl:	cmp.w	#%(NT)d,d5
	bhs.s	.xpd
	move.w	d5,d0
	addq.w	#1,d0
	mulu	#41,d0
	lea	txt,a3
	add.l	d0,a3
	addq.w	#1,d6
	bsr.s	.xpr
	addq.w	#1,d5
	cmp.w	#24,d6
	blo.s	.xpl
.xpd:	movem.l	(sp)+,d0-d7/a0-a6
	rts
.xpr:	move.w	d6,d0				; row d6: in both screens
	mulu	#8*40,d0
	move.l	scrs,a2
	add.l	d0,a2
	bsr.s	.xput
	move.w	d6,d0
	mulu	#8*40,d0
	move.l	scrs+4,a2
	add.l	d0,a2
.xput:	move.l	a3,a0				; 40 characters at a2: 8 x 8, colour 15
	moveq	#39,d4
.xpc:	moveq	#0,d0
	move.b	(a0)+,d0
	sub.w	#32,d0
	lsl.w	#3,d0
	lea	font,a1
	add.w	d0,a1
	move.l	a2,a4
	moveq	#7,d1
.xpp:	move.b	(a1)+,d0
	move.b	d0,(a4)
	move.b	d0,8000(a4)
	move.b	d0,16000(a4)
	move.b	d0,24000(a4)
	lea	40(a4),a4
	dbra	d1,.xpp
	addq.l	#1,a2
	dbra	d4,.xpc
	rts
res_frame:
	addq.w	#1,tm				; shown a while (a page, then the next), then the end
	cmp.w	#%(RV)d/2,tm
	bne.s	.xr8
	moveq	#23,d7
	bsr	page
.xr8:	cmp.w	#%(RV)d,tm
	blo.s	.xr9
	move.w	#1,quit
.xr9:	rts

;;; ---- a copper test's frame: this frame's list started at the vertical blank (or now: the test's first); the next
;;; frame's built meanwhile; then this one waited for (the copper's flag)
cop_frame:
	move.w	bufi,d1
	add.w	d1,d1
	lea	copok,a0
	tst.w	0(a0,d1.w)
	bne.s	.xq1
	move.w	t,d6
	move.w	lv,d5
	move.w	bufi,d1
	bsr	qbuild
	lea	CUSTOM,a5
	move.w	#$0010,INTREQ(a5)
	move.w	bufi,d1
	lsl.w	#2,d1
	lea	copq,a0
	move.l	0(a0,d1.w),COP2LC(a5)
	move.w	d0,COPJMP2(a5)			; (the copper idle: no blit waited on)
.xq1:	move.w	t,d6
	addq.w	#1,d6
	move.w	lv,d5
	move.w	bufi,d1
	eor.w	#1,d1
	bsr	qbuild
	lea	CUSTOM,a5
.xqw:	btst	#4,$1f(a5)
	beq.s	.xqw
	move.w	bufi,d1
	add.w	d1,d1
	lea	copok,a0
	clr.w	0(a0,d1.w)
	lea	copcn,a0
	move.w	0(a0,d1.w),cl
	bra	digits
;;; the copper list for frame d6 at level d5 on screen d1: its clears, its blits, its end; its count kept
qbuild:	movem.l	d1/d5-d6,-(sp)
	move.w	d1,qbuf
	lsl.w	#2,d1
	lea	copq,a0
	move.l	0(a0,d1.w),a6
	move.l	a6,d0
	add.l	#196608-4096,d0
	move.l	d0,copend
	lea	scrs,a0
	move.l	0(a0,d1.w),a3
	bsr	ent
	add.w	30(a4),a3
	move.l	a3,a4b
	clr.w	amcn
	move.l	4(a4),d0
	beq.s	.xb1
	move.l	d0,a1
	move.l	a3,a4
	jsr	(a1)
	bsr	ent
.xb1:	lea	o0,a3
	tst.w	qbuf
	beq.s	.xb2
	lea	o1,a3
.xb2:	move.l	8(a4),d0
	beq.s	.xb3
	tst.w	4(a3)
	beq.s	.xb3
	move.w	(a3),d6
	move.w	2(a3),d5
	move.l	a3,-(sp)
	bsr	walk
	move.l	(sp)+,a3
	bsr	ent
.xb3:	movem.l	(sp),d1/d5-d6
	move.w	d6,(a3)
	move.w	d5,2(a3)
	move.w	#1,4(a3)
	move.l	12(a4),d0
	bsr	walk
	move.l	#$00010000,(a6)+		; the end: the blitter done, the flag set, COP2LC idle
	move.l	#$009c8010,(a6)+
	move.l	#idle,d0
	move.w	#$084,(a6)+
	swap	d0
	move.w	d0,(a6)+
	move.w	#$086,(a6)+
	swap	d0
	move.w	d0,(a6)+
	move.l	#$fffffffe,(a6)+
	movem.l	(sp)+,d1/d5-d6
	move.w	qbuf,d1
	add.w	d1,d1
	lea	copcn,a0
	move.w	amcn,0(a0,d1.w)
	lea	copok,a0
	move.w	#1,0(a0,d1.w)
	rts
;;; a copper test ends: its running list waited for; no list next
qstop:	tst.w	cop
	beq.s	.xs9
	lea	CUSTOM,a5
	move.w	bufi,d1
	add.w	d1,d1
	lea	copok,a0
	tst.w	0(a0,d1.w)
	beq.s	.xs8
.xsw:	btst	#4,$1f(a5)
	beq.s	.xsw
.xs8:	clr.l	copok
	move.l	#idle,COP2LC(a5)
.xs9:	rts
clrscr:	lea	CUSTOM,a5			; a0: a screen's 4 planes cleared
%(W1)s	move.l	#$01000000,BLTCON0(a5)
	clr.w	BLTDMOD(a5)
	move.l	a0,BLTDPT(a5)
	move.w	#(800<<6)|20,BLTSIZE(a5)
%(W2)s	rts
am_clr3:					; plane 3 cleared, rows 0-191 (a4: plane 3), the blitter and the 68000 at once:
%(W3)s	move.w	#$0400,DMACON(a5)		; (nice while it clears: the 68000 gets its bus cycles)
	move.l	#$01000000,BLTCON0(a5)		; the blitter rows 0-95 (D only)
	clr.w	BLTDMOD(a5)
	move.l	a4,BLTDPT(a5)
	move.w	#(96<<6)|20,BLTSIZE(a5)
	movem.l	d0-d7/a0-a3/a6,-(sp)		; meanwhile the 68000 rows 96-191: 80 movem.l of 12 registers (48 bytes),
	lea	192*40(a4),a0			; from the end backwards
	moveq	#0,d0
	moveq	#0,d1
	moveq	#0,d2
	moveq	#0,d3
	moveq	#0,d4
	moveq	#0,d5
	moveq	#0,d6
	moveq	#0,d7
	move.l	d0,a1
	move.l	d0,a2
	move.l	d0,a3
	move.l	d0,a6
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	d0-d7/a1-a3/a6,-(a0)
	movem.l	(sp)+,d0-d7/a0-a3/a6
%(W4)s	move.w	dmam,DMACON(a5)			; both done before anything is drawn; the test's blitter mode back
	rts
'''

MAIN = r''';;; HSAMI (A500): FXLAB's halftone sprite tests, the A500's way. (C) 2026 Francis C Bullen - MIT licence
	.68000
	.org	$%(ORG)x
%(EQU)s
start:	movem.l	d1-d7/a0-a6,-(sp)
	move.l	4.w,a6
	lea	gfxname,a1
	moveq	#0,d0
	jsr	_LVOOpenLibrary(a6)
	move.l	d0,gfxbase
	beq	.xno
	move.l	#3*65536,d0			; the two screens (one 64K bank) and the clean picture (the next): chip
	move.l	#$10002,d1
	jsr	_LVOAllocMem(a6)
	move.l	d0,mem
	beq	.xng
	move.l	#2*196608,d0			; the copper tests' lists, two: chip
	move.l	#$10002,d1
	jsr	_LVOAllocMem(a6)
	move.l	d0,copmem
	beq	.xnq
	bsr	hs_init
	bsr	takeover
.xfr:	bsr	do_frame
	bsr	flip
	btst	#6,$bfe001			; the left button: quit
	beq.s	.xqt
	btst	#2,CUSTOM+POTGOR		; the right button: the next test
	bne.s	.xnr
.xrw:	btst	#2,CUSTOM+POTGOR
	beq.s	.xrw
	move.w	#1,skipt
.xnr:	tst.w	quit
	beq.s	.xfr
.xqt:	bsr	giveback
	bsr	savetxt
	move.l	4.w,a6
	move.l	copmem,a1
	move.l	#2*196608,d0
	jsr	_LVOFreeMem(a6)
.xnq:	move.l	4.w,a6
	move.l	mem,a1
	move.l	#3*65536,d0
	jsr	_LVOFreeMem(a6)
.xng:	move.l	4.w,a6
	move.l	gfxbase,a1
	jsr	_LVOCloseLibrary(a6)
.xno:	movem.l	(sp)+,d1-d7/a0-a6
	moveq	#0,d0
	rts

hs_init:
	move.l	copmem,d0
	move.l	d0,copq
	add.l	#196608,d0
	move.l	d0,copq+4
	clr.l	copok
	clr.w	cop
	move.l	mem,d0				; the screens in the copper lists: a 64K bank's start
	add.l	#65535,d0
	clr.w	d0
	move.l	d0,scrs
	lea	copb0,a0
	bsr	setbpl
	add.l	#32000,d0
	move.l	d0,scrs+4
	lea	copb1,a0
	bsr	setbpl
	add.l	#65536-32000,d0
	move.l	d0,clean
	move.l	d0,a1				; the clean picture (the 16-colour one): its 4 planes
	lea	ampF,a0
	moveq	#3,d1
.xcp:	move.w	#192*20-1,d0
.xcw:	move.w	(a0)+,(a1)+
	dbra	d0,.xcw
	lea	320(a1),a1			; (the 8 rows below the picture: to the next plane)
	dbra	d1,.xcp
	clr.w	bufi
	move.l	scrs,drawscr
	move.l	#cop0,drawcop
	move.w	#-1,cur
	clr.w	ti
	clr.w	st
	clr.w	t
	lea	rc,a0
	move.w	#%(N5)d-1,d0
.xci:	clr.w	(a0)+
	dbra	d0,.xci
	rts
setbpl:	move.l	d0,d1
	moveq	#3,d2
.xsb:	swap	d1
	move.w	d1,2(a0)
	swap	d1
	move.w	d1,6(a0)
	addq.l	#8,a0
	add.l	#8000,d1
	dbra	d2,.xsb
	rts

;;; CIA-A's time of day: the vertical syncs counted by the hardware, 24 bits in d0
tod:	moveq	#0,d0
	move.b	$bfea01,d0
	lsl.l	#8,d0
	move.b	$bfe901,d0
	lsl.l	#8,d0
	move.b	$bfe801,d0
	rts

;;; the frame drawn: shown from the next vertical blank (its copper list), waited for; the other screen next
flip:	lea	CUSTOM,a5
	move.l	#idle,d0			; (a copper test: the next frame's list, started by the display list)
	tst.w	cop
	beq.s	.xf1
	move.w	bufi,d1
	eor.w	#1,d1
	add.w	d1,d1
	lea	copok,a0
	tst.w	0(a0,d1.w)
	beq.s	.xf1
	add.w	d1,d1
	lea	copq,a0
	move.l	0(a0,d1.w),d0
.xf1:	move.l	d0,COP2LC(a5)
%(W0)s	move.w	#$0030,INTREQ(a5)		; (VERTB cleared: the next vertical blank waited for - the copper
	move.l	drawcop,COP1LC(a5)		;  restarts there, on this frame's list)
.xfw:	btst	#5,$1f(a5)
	beq.s	.xfw
	move.w	#$0020,INTREQ(a5)
	move.w	bufi,d0
	eor.w	#1,d0
	move.w	d0,bufi
	lsl.w	#2,d0
	lea	scrs,a0
	move.l	0(a0,d0.w),drawscr
	lea	cops,a0
	move.l	0(a0,d0.w),drawcop
	addq.w	#1,t
	rts

takeover:
	move.l	gfxbase,a6
	move.l	34(a6),oldview
	sub.l	a1,a1
	jsr	_LVOLoadView(a6)
	jsr	_LVOWaitTOF(a6)
	jsr	_LVOWaitTOF(a6)
	move.l	4.w,a6
	jsr	_LVOForbid(a6)
	lea	CUSTOM,a5
%(W4)s	move.w	INTENAR(a5),oldint
	move.w	DMACONR(a5),olddma
	move.w	#$7fff,INTENA(a5)		; (no interrupts)
	move.w	#$7fff,INTREQ(a5)
	move.w	#$7fff,DMACON(a5)
	move.w	#2,$02e(a5)			; COPCON: the copper may write the blitter's registers
	move.l	#idle,COP2LC(a5)
	move.l	#cop0,COP1LC(a5)
	move.w	d0,COPJMP1(a5)
	move.w	#$87c0,DMACON(a5)		; master, nasty, bitplanes, copper, blitter
	rts
giveback:
	lea	CUSTOM,a5
%(W5)s	move.w	#$7fff,DMACON(a5)
	clr.w	$02e(a5)
	move.l	gfxbase,a6
	move.l	38(a6),COP1LC(a5)
	move.w	d0,COPJMP1(a5)
	move.w	olddma,d0
	or.w	#$8000,d0
	move.w	d0,DMACON(a5)
	move.w	oldint,d0
	or.w	#$c000,d0
	move.w	d0,INTENA(a5)
	move.l	4.w,a6
	jsr	_LVOPermit(a6)
	move.l	gfxbase,a6
	move.l	oldview,a1
	jsr	_LVOLoadView(a6)
	jsr	_LVOWaitTOF(a6)
	rts
savetxt:	tst.w	resok			; (the results: HSAMI.TXT)
	beq.s	.xno
	move.l	4.w,a6
	lea	dosname,a1
	moveq	#0,d0
	jsr	_LVOOpenLibrary(a6)
	tst.l	d0
	beq.s	.xno
	move.l	d0,a6
	move.l	#fname,d1
	move.l	#1006,d2
	jsr	_LVOOpen(a6)
	move.l	d0,d4
	beq.s	.xcl
	move.l	d4,d1
	move.l	#txt,d2
	move.l	#41*(%(NT)d+1),d3
	jsr	_LVOWrite(a6)
	move.l	d4,d1
	jsr	_LVOClose(a6)
.xcl:	move.l	a6,a1
	move.l	4.w,a6
	jsr	_LVOCloseLibrary(a6)
.xno:	rts
%(RUN)s
%(SETUPS)s
%(ROUT)s
gfxname:	dc.b	'graphics.library',0
dosname:	dc.b	'dos.library',0
fname:	dc.b	'HSAMI.TXT',0
	.even
gfxbase:	dc.l	0
mem:	dc.l	0
copmem:	dc.l	0
copq:	dc.l	0,0
copend:	dc.l	0
copok:	dc.w	0,0
copcn:	dc.w	0,0
cop:	dc.w	0
dmam:	dc.w	$8400				; (the test's blitter mode: DMACON's BLTPRI)
qbuf:	dc.w	0
qa:	dc.l	0
qb:	dc.l	0
qbh:	dc.l	0
qtab:	dc.l	0
clean:	dc.l	0
oldview:	dc.l	0
oldint:	dc.w	0
olddma:	dc.w	0
scrs:	dc.l	0,0
cops:	dc.l	cop0,cop1
drawscr:	dc.l	0
drawcop:	dc.l	0
bufi:	dc.w	0
t:	dc.w	0
quit:	dc.w	0
skipt:	dc.w	0
resok:	dc.w	0
grp:	dc.w	0
cur:	dc.w	0
ti:	dc.w	0
st:	dc.w	0
lv:	dc.w	0
fa:	dc.w	0
mx:	dc.w	0
cl:	dc.w	0
lm:	dc.w	0
tm:	dc.w	0
bl:	dc.w	0
amcn:	dc.w	0
amsk:	dc.w	0
rr:	dc.w	0
ll:	dc.w	0
tt:	dc.w	0
ck:	dc.l	0
pb:	dc.l	0
rt:	dc.l	0
a4b:	dc.l	0
o0:	dc.w	0,0,0
o1:	dc.w	0,0,0
rc:	dcb.w	%(N5)d,0
ln:	dcb.b	42,0
txt:	dcb.b	41*(%(NT)d+1),0
	.even
%(DATA)s
font:
%(FONT)s
hk_1_chip:
%(CHIP)s
%(COPS)s
'''

def source(org=0):
    _n[0] = 0
    T = TESTS
    data = ['tab:']
    for i, (st, ca, cl, dr, li, nm, per, lev, stride, off) in enumerate(T):
        data.append('\tdc.l\t%s,%s,%s,%s,%s,nm%d\n\tdc.w\t%d,%d,%d,%d' % (st, ca or 0, cl or 0, dr, li, i, per - 1, lev, stride, off))
    for i, t in enumerate(T): data.append("nm%d:\tdc.b\t'%s'" % (i, t[5].ljust(15)))
    data.append("hd:\tdc.b\t'%s'" % ('A500'.ljust(15) + ' 1VBL 2VBL 3VBL 4VBL 5VBL'))
    data.append('\t.even')
    data = '\n'.join(data) + '\n'
    Z = HS._Z
    data += words('digs', [(Z['digits'][g][r] if False else 0) for g in range(0)]) if False else ''
    dg = [int(''.join(str(int(b)) for b in row), 2) for g in Z['digits'] for row in g]
    data += 'digs:\n' + '\n'.join('\tdc.b\t' + ','.join(str(v) for v in dg[i:i + 16]) for i in range(0, len(dg), 16)) + '\n\t.even\n'
    # labels (rows 192-199, 20 words a row)
    lab = lambda arr: [int(''.join(str(int(b)) for b in row[16 * w:16 * w + 16]), 2) for l in arr for row in l for w in range(20)]
    data += words('lab1a', lab(Z['lab1h'])) + words('lab2a', lab(Z['lab2h']))
    # pictures: the 8-colour (group 1), each variant's (group 2), and the 16-colour (the clean copy)
    data += words('amp3', pic_planes(HS.BG, 3))
    data += words('amp2', pic_planes(HM.VAR[0]['bg'], 2)) + words('amp1', pic_planes(HM.VAR[1]['bg'], 1)) + words('ampF', pic_planes(HM.VAR[2]['bg'], 4))
    # palettes: group 1 (the picture, the blends a kind); group 2 each variant's
    data += words('pal1', [ste2ami(w) for w in [HS.D.ste(*p) for p in HS.BGPAL.astype(float)] + HS._pal(HS.COLS[0], 0)])
    data += words('blend', [ste2ami(v) for k in range(3) for b in range(4) for v in HS._pal(HS.COLS[k], b)])
    for vi in range(4): data += words('palv%d' % vi, [ste2ami(w) for w in HM.palette(HM.VAR[vi])])
    # the lists, the A500's offsets
    data += lists('amB', HS.bullets, HS.PB, HS.LB) + lists('amS', HS.swarm, HS.PS, HS.LS) + lists('amG', HS.big, HS.PG, HS.LG)
    data += lists('amM16', HM.bees, HM.P, HM.L) + lists('amM64', HM.bees64, HM.P6, HM.L6)
    # the CPU's tables
    data += cpu_tables('amcB', [[f] for f in HS.STAR], 8) + cpu_tables('amcS', [[f] for f in HS.WASP], 16) + cpu_tables('amcG', [[f] for f in HS.BIG], 32)
    rout = ''; chip = ''
    for nm, frames, W, wide, H, L in (('B', HS.STAR, 16, 8, 8, HS.LB), ('S', HS.WASP, 16, 16, 16, HS.LS), ('G', HS.BIG, 32, 32, 32, HS.LG)):
        c, tb = one_plane(nm, [f if W == 32 else f for f in frames], W, wide, H); chip += c; data += tb
        rout += b_one(nm, L)
    rout += c_one('B', 8, 8, HS.LB, 'amcB') + c_one('S', 16, 16, HS.LS, 'amcS') + c_one('G', 32, 32, HS.LG, 'amcG')
    for k, vi in enumerate(HM.VORD):
        v16 = HM.VAR[vi]; v64 = HM.VAR64[k]
        c, tb = masked('M%d_16' % k, v16, lambda f: HM.MASK[f], lambda f, p, v=v16: HM.plane_rows(v, f, p), 16, 16, 4); chip += c; data += tb
        c, tb = masked('M%d_64' % k, v64, lambda f: HM.MASK64, lambda f, p, v=v64: HM.plane_rows64(v, p), 64, 64, 1); chip += c; data += tb
        rout += b_masked('M%d_16' % k, v16, HM.L, 16, 16) + b_masked('M%d_64' % k, v64, HM.L6, 64, 64)
        # the CPU's: 16 x 16 rows (mask, planes) as longs, low and high; 64 x 64 a row's halves (mask, planes), longs
        pl16 = lambda f, v=v16: [HM.MASK[f]] + ([] if v.get('one') else [HM.plane_rows(v, f, p) for p in range(4 - v['n'], 4)])
        data += words('amcM%d_16l' % k, [x for f in range(4) for row in zip(*pl16(f)) for r in row for x in (0, r)])
        data += words('amcM%d_16k' % k, [x for f in range(4) for row in zip(*pl16(f)) for r in row for x in (r, 0)])
        pl64 = [HM.MASK64] + ([] if v64.get('one') else [HM.plane_rows64(v64, p) for p in range(4 - v64['n'], 4)])
        data += words('amcM%d_64l' % k, [x for r in range(64) for hh in (0, 1) for q in pl64 for hv in [(q[r] >> (32 * (1 - hh))) & 0xffffffff] for x in (hv >> 16, hv & 0xffff)])
        rout += c_masked('M%d_16' % k, v16, 16, 16, HM.L, 'amcM%d_16' % k) + c_masked('M%d_64' % k, v64, 64, 64, HM.L6, 'amcM%d_64' % k)
    for nm, L in (('B', HS.LB), ('S', HS.LS), ('G', HS.LG)): rout += q_one(nm, L)
    for k, vi in enumerate(HM.VORD):
        rout += q_masked('M%d_16' % k, HM.VAR[vi], HM.L, 16, 16) + q_masked('M%d_64' % k, HM.VAR64[k], HM.L6, 64, 64)
    rout += QCLR3 + q_clear('R16', [0, 1, 2, 3], 16, 16, HM.L, True) + q_clear('R64', [0, 1, 2, 3], 64, 64, HM.L6, True)
    rout += q_clear('2_16', [2, 3], 16, 16, HM.L, False) + q_clear('3_16', [1, 2, 3], 16, 16, HM.L, False)
    rout += q_clear('2_64', [2, 3], 64, 64, HM.L6, False) + q_clear('3_64', [1, 2, 3], 64, 64, HM.L6, False)
    rout += clear_box('R16', [0, 1, 2, 3], 16, 16, HM.L, True) + clear_box('R64', [0, 1, 2, 3], 64, 64, HM.L6, True)
    rout += clear_box('2_16', [2, 3], 16, 16, HM.L, False) + clear_box('3_16', [1, 2, 3], 16, 16, HM.L, False)
    rout += clear_box('2_64', [2, 3], 64, 64, HM.L6, False) + clear_box('3_64', [1, 2, 3], 64, 64, HM.L6, False)
    # set-ups: the palette into both copper lists, the picture into both screens, the label, nasty or not
    setups = r'''setpal:	lea	copc0+2,a1			; a0: 16 colours into both copper lists
	lea	copc1+2,a2
	moveq	#15,d0
.xsp:	move.w	(a0),(a1)
	move.w	(a0)+,(a2)
	addq.l	#4,a1
	addq.l	#4,a2
	dbra	d0,.xsp
	rts
;;; a0: a picture's first d1 planes (rows 0-191) into both screens, the rest of the planes and rows 192-199 cleared
setpic:	move.l	scrs,a1
	bsr.s	.xone
	move.l	scrs+4,a1
.xone:	movem.l	d1/a0-a1,-(sp)
	moveq	#3,d2
.xpl:	move.w	#192*20-1,d0
	tst.w	d1
	beq.s	.xz
.xw:	move.w	(a0)+,(a1)+
	dbra	d0,.xw
	subq.w	#1,d1
	bra.s	.xe
.xz:	clr.w	(a1)+
	dbra	d0,.xz
.xe:	move.w	#8*20-1,d0
.xs:	clr.w	(a1)+
	dbra	d0,.xs
	dbra	d2,.xpl
	movem.l	(sp)+,d1/a0-a1
	rts
;;; a0: a label (rows 192-199) into both screens: planes 0-2 (grp 0), or 0-3
setlab:	move.l	scrs,a1
	bsr.s	.xone
	move.l	scrs+4,a1
.xone:	movem.l	a0-a1,-(sp)
	add.w	#192*40,a1
	move.w	#8*20-1,d0
.xl:	move.w	(a0),(a1)+
	move.w	(a0),8000-2(a1)
	move.w	(a0),16000-2(a1)
	tst.w	grp
	beq.s	.xl2
	move.w	(a0),24000-2(a1)
.xl2:	addq.l	#2,a0
	dbra	d0,.xl
	movem.l	(sp)+,a0-a1
	rts
'''
    for i, t in enumerate(T):
        m = META[i]
        if m['kind'] != 'M':
            setups += r'''am_s%(I)d:	clr.w	grp
	move.w	#%(COP)d,cop
	lea	CUSTOM,a5
%(W)s	move.w	#$%(DMA)04x,DMACON(a5)		; (nasty: the blitter first; nice: the CPU gets a cycle)
	move.w	#$%(DMA)04x,dmam
	lea	pal1,a0
	bsr	setpal
	move.l	#blend+%(K)d,pb
	lea	amp3,a0
	moveq	#3,d1
	bsr	setpic
	lea	lab1a+%(L)d,a0
	bra	setlab
''' % dict(I=i, COP=m['method'] == 'q', W=bw(), DMA=0x8400 if m['nasty'] else 0x0400, K=16 * 4 * m['colours'], L=320 * i)
        else:
            j = i - len(G1)
            pic, np_ = {0: ('amp2', 2), 1: ('amp1', 1), 2: ('ampF', 4), 3: ('ampF', 4)}[m['vi']]
            setups += r'''am_s%(I)d:	move.w	#1,grp
	move.w	#%(COP)d,cop
	lea	CUSTOM,a5
%(W)s	move.w	#$%(DMA)04x,DMACON(a5)
	lea	palv%(V)d,a0
	bsr	setpal
	lea	%(PIC)s,a0
	moveq	#%(NP)d,d1
	bsr	setpic
	lea	lab2a+%(L)d,a0
	bra	setlab
''' % dict(I=i, COP=m['method'] == 'q', W=bw(), DMA=0x8400 if m['nasty'] else 0x0400, V=m['vi'], PIC=pic, NP=np_, L=320 * j)
    font = '\n'.join('\tdc.b\t' + ','.join(str(v) for v in g) for g in FONT8)
    cop = lambda n: ('cop%d:\tdc.w\t$008e,$2c81,$0090,$f4c1,$0092,$0038,$0094,$00d0\n'
                     '\tdc.w\t$0108,0,$010a,0,$0100,$4200,$0102,0,$0104,0,$01fc,0\n'
                     'copb%d:\tdc.w\t$00e0,0,$00e2,0,$00e4,0,$00e6,0,$00e8,0,$00ea,0,$00ec,0,$00ee,0\n'
                     'copc%d:\tdc.w\t%s\n\tdc.w\t$008a,0,$ffff,$fffe\n') % (n, n, n, ','.join('$%04x,0' % (0x180 + 2 * i) for i in range(16)))
    run = RUNNER % dict(MAXR=MAXR, NT=NT, RV=RES_VBL, W1=bw(), W2=bw(), W3=bw(), W4=bw())
    return MAIN % dict(ORG=org, EQU=''.join('%s\t\tequ\t$%x\n' % kv for kv in EQU.items()) + ''.join('%s\tequ\t%d\n' % kv for kv in LVO.items()),
                       N5=5 * NT, NT=NT, W0=bw(), W4=bw(), W5=bw(), RUN=run, SETUPS=setups, ROUT=rout, DATA=data, FONT=font, CHIP=chip,
                       COPS=cop(0) + cop(1) + 'idle:\tdc.w\t$ffff,$fffe\n')

# ================================================================ the copper-driven tests: the blits as a copper list
# Each frame's blits become a copper list (chip): per sprite a wait for the blitter (a WAIT with BFD clear and no beam
# position), C/D's and A's (and B's) low words and BLTSIZE; the high words, BLTCON0/1, the masks and the modulos only
# when they change (a bucket's, a pass's). The CPU builds the next frame's list while the copper runs this one; the
# display list ends by jumping to COP2LC, so each frame's blits start at the vertical blank. The list moves COP2LC to
# each bucket's (each pass's) start as it goes - the copper restarts its display list at every vertical blank, and so
# a frame past one goes on from there (that bucket redone: ORs and cookie-cuts the same again). Its last moves set the
# copper's interrupt flag (the CPU's sign that it's done) and point COP2LC at the idle list.
COPW = '\tmove.l\td6,(a6)+\t\t\t; (WAIT: the blitter done)\n'
def cmove(reg, src):
    return '\tmove.w\t#$%03x,(a6)+\n\tmove.w\t%s,(a6)+\n' % (reg, src)
CKPT = r'''	move.l	a6,d0				; (COP2LC: here - where a vertical blank goes on from)
	move.w	#$084,(a6)+
	swap	d0
	move.w	d0,(a6)+
	move.w	#$086,(a6)+
	swap	d0
	move.w	d0,(a6)+
'''
def q_hi(reg_h, reg_l, areg):
    """a pointer's high word if it changed (d7 the last one written: C and D's), then the low word"""
    return r'''	move.l	%(A)s,d0
	swap	d0
	cmp.w	d7,d0
	beq.s	.xh%%(K)d
	move.w	d0,d7
	move.w	#$048,(a6)+
	move.w	d0,(a6)+
	move.w	#$054,(a6)+
	move.w	d0,(a6)+
.xh%%(K)d:	swap	d0
	move.w	#$04a,(a6)+
	move.w	d0,(a6)+
	move.w	#$056,(a6)+
	move.w	d0,(a6)+
''' % dict(A=areg)

QHEAD = r'''	moveq	#0,d5
	move.b	0(a0,d4.w),d5
	moveq	#0,d3
	move.b	%(LAST)d(a0),d3
	sub.w	d5,d3
	move.w	d3,amsk
	add.w	d5,amcn
	lea	%(HDR)d(a0),a0
	subq.w	#1,d5
	bmi	.xsk
	cmp.l	copend,a6			; (the list full: no more)
	bhs	.xsk
'''
def q_one(nm, L):
    hdr = (1 + L + 1) & ~1
    s = r'''am_q%(N)s:
	move.l	#$00010000,d6
	moveq	#-1,d7				; (no high word written yet)
.xbk:	tst.b	(a0)
	bmi	.xdn
''' % dict(N=nm) + QHEAD % dict(LAST=L, HDR=hdr) + CKPT + r'''	moveq	#0,d0
	move.b	-%(HDR)d(a0),d0
	lsl.w	#4,d0
	lea	am%(N)sb,a2
	add.w	d0,a2
''' % dict(N=nm, HDR=hdr) + COPW + cmove(0x40, '(a2)+') + cmove(0x42, '#0') + cmove(0x44, '#$ffff') + cmove(0x46, '(a2)+') + \
        cmove(0x64, '(a2)+') + '\tmove.w\t(a2),d0\n' + cmove(0x60, 'd0') + cmove(0x66, '(a2)+') + r'''	move.w	#$058,d2
	swap	d2
	move.w	(a2)+,d2			; (BLTSIZE, a long to copy)
	addq.l	#2,a2
	move.l	(a2)+,d0			; A: its high and low words each sprite (a blit may cross 64K)
	move.w	#$052,d3
	swap	d3
	move.w	d0,d3
	swap	d0
	move.w	#$050,d1
	swap	d1
	move.w	d0,d1
	move.l	d1,qa
.xsp:	move.w	(a0)+,d1
	lea	0(a4,d1.w),a1
''' + COPW + q_hi(0, 0, 'a1') % dict(K=1) + r'''	move.l	qa,(a6)+
	move.l	d3,(a6)+
	move.l	d2,(a6)+
	dbra	d5,.xsp
'''
    return s + TAIL

def q_masked(nm, var, L, W, H):
    n = var['n']; B = 4 - n; hdr = (1 + L + 1) & ~1; one = var.get('one')
    planes = [0, 1, 2, 3] if one else list(range(B, 4))
    s = r'''am_q%(N)s:
	move.l	#$00010000,d6
	moveq	#-1,d7
.xbk:	tst.b	(a0)
	bmi	.xdn
''' % dict(N=nm) + QHEAD % dict(LAST=L, HDR=hdr) + r'''	moveq	#0,d0
	move.b	-%(HDR)d(a0),d0
	mulu	#%(TB)d,d0
	lea	am%(N)sb,a2
	add.w	d0,a2
	move.l	a2,qtab
''' % dict(N=nm, HDR=hdr, TB=16 + 4 * (0 if one else n))
    for k, p in enumerate(planes):
        s += CKPT + '\tmove.l\tqtab,a2\n' + COPW
        if one: s += '\tmove.w\t(a2)+,d0\n\tand.w\t#$ff00,d0\n\tor.w\t#$%04x,d0\n' % (0x000a if p < 2 else 0x00fa) + cmove(0x40, 'd0')
        else: s += cmove(0x40, '(a2)+')
        s += cmove(0x42, '(a2)+') + cmove(0x44, '#$ffff') + cmove(0x46, '(a2)+') + '\tmove.w\t(a2),d0\n' + cmove(0x64, 'd0') + cmove(0x62, '(a2)+') + \
             '\tmove.w\t(a2),d0\n' + cmove(0x60, 'd0') + cmove(0x66, '(a2)+') + r'''	move.w	#$058,d2
	swap	d2
	move.w	(a2)+,d2
	move.l	(a2)+,d0			; A: the mask (high and low each sprite)
	move.w	#$052,d3
	swap	d3
	move.w	d0,d3
	swap	d0
	move.w	#$050,d1
	swap	d1
	move.w	d0,d1
	move.l	d1,qa
'''
        if not one:
            s += '\tmove.l\t%d(a2),d0\t\t\t; B: plane %d\n' % (4 * (p - B), p) + r'''	move.w	#$04e,d1
	swap	d1
	move.w	d0,d1
	move.l	d1,qb
	swap	d0
	move.w	#$04c,d1
	swap	d1
	move.w	d0,d1
	move.l	d1,qbh
'''
        s += r'''	move.w	d5,d1			; (the count in d1: d0 the high word's scratch)
	move.l	a0,-(sp)
	lea	%(PO)d(a4),a3
	moveq	#-1,d7
.xp%(K)d:	move.w	(a0)+,a1
	add.l	a3,a1
''' % dict(K=k, PO=8000 * p) + COPW + q_hi(0, 0, 'a1') % dict(K=10 + k) + '\tmove.l\tqa,(a6)+\n\tmove.l\td3,(a6)+\n' + ('' if one else '\tmove.l\tqbh,(a6)+\n\tmove.l\tqb,(a6)+\n') + \
             '\tmove.l\td2,(a6)+\n\tdbra\td1,.xp%d\n\tmove.l\t(sp)+,a0\n' % k
    s += '\tmove.w\td5,d0\n\taddq.w\t#1,d0\n\tadd.w\td0,d0\n\tadd.w\td0,a0\n'
    return s + TAIL

def q_clear(nm, planes, W, H, L, restore):
    hdr = (1 + L + 1) & ~1; w = W // 16 + 1
    s = r'''am_q%(N)s:
	move.l	#$00010000,d6
	moveq	#-1,d7
''' % dict(N=nm) + COPW + cmove(0x44, '#$ffff') + cmove(0x46, '#$ffff') + cmove(0x66, '#%d' % (40 - 2 * w)) + cmove(0x64, '#%d' % (40 - 2 * w)) + \
        cmove(0x42, '#0') + cmove(0x40, '#$%04x' % (0x09f0 if restore else 0x0100)) + r'''	move.l	#$0058%(SZ)04x,d2
	move.l	clean,a3
.xbk:	tst.b	(a0)
	bmi	.xdn
''' % dict(SZ=(H << 6) | w) + QHEAD.replace('\tadd.w\td5,amcn\n', '') % dict(LAST=L, HDR=hdr) + CKPT + '.xsp:\tmove.w\t(a0)+,d1\n'
    for k, p in enumerate(planes):
        s += '\tlea\t%d(a4),a1\n\tadd.w\td1,a1\n' % (8000 * p)
        s += COPW + '\tmove.l\ta1,d0\n' + cmove(0x54, 'd0') if False else COPW + '\tmove.l\ta1,d0\n\tswap\td0\n' + cmove(0x54, 'd0') + '\tswap\td0\n' + cmove(0x56, 'd0')
        if restore:
            s += '\tlea\t%d(a3),a2\n\tadd.w\td1,a2\n\tmove.l\ta2,d0\n\tswap\td0\n' % (8000 * p) + cmove(0x50, 'd0') + '\tswap\td0\n' + cmove(0x52, 'd0')
        s += '\tmove.l\td2,(a6)+\n'
    s += '\tdbra\td5,.xsp\n'
    return s + TAIL

QCLR3 = r'''am_qclr3:					; plane 3 cleared, rows 0-191 (a4: plane 3): D only, a copper list's first blit
	move.l	#$00010000,d6
''' + COPW + cmove(0x40, '#$0100') + cmove(0x42, '#0') + cmove(0x66, '#0') + r'''	move.l	a4,d0
	swap	d0
''' + cmove(0x54, 'd0') + '\tswap\td0\n' + cmove(0x56, 'd0') + cmove(0x58, '#(192<<6)|20') + '\trts\n'
