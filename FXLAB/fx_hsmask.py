"""FXLAB: halftone sprites, masked - bees over a picture, 1 to 4 planes, 16 x 16 then 64 x 64, each the blitter then
the CPU: a test each, run by fx_hsrun (the count rises until a frame takes over 5 VBLs; the most for 1-5 VBLs shown
at the end and written to FXHS2.TXT; then on to the next effect):
 1 plane: one colour (12, %1100), the image its own mask - planes 0-1 AND NOT it, 2-3 OR it - over a 12-colour picture;
 2 planes: 3 colours in planes 2-3 over a 4-colour picture (planes 0-1);
 3 planes: 7 colours in planes 1-3 over a 2-colour picture (plane 0);
 4 planes: the full mask, the bee in 4 of a shared 16 colours over the 12-colour picture.
The blitter's way, as in Halftone sprites: a halftone load a bucket (frame, offset), the rows rotated by the offset;
EM1 = $ffff >> offset the left word, EM3 = NOT EM1 the right. Masked: the mask's rows first - one blit a column, n
planes wide (DST_XINC 2, the end masks all the column's), OP 4: D AND NOT halftone - then a halftone load a plane,
OP 7 OR, one blit a sprite. One colour: one halftone load, a blit a column a plane pair (OP 4, then OP 7). 64 x 64:
16 tiles of 16 x 16 (the halftone RAM holds 16 lines of a word), the masks of all of them first, then each plane.
The CPU's: a 32-bit shifter - 16 x 16: each row ROR.L (offset 0-8) or ROL.L (9-15); 64 x 64: a row's two halves as
longs, LSR.L by the offset and LSL.W by 16 - offset - the mask NOTed and ANDed into each plane's words, then each
plane's row ORed.
Before drawing, last frame's boxes on this screen (its lists, its level) are cleared (the sprite planes, OP 0, no
reads) or, over the 16-colour picture, restored from a clean copy (HOP 2 OP 3) - by the blitter in the CPU's tests
too, so only the drawing differs. 16 x 16: 20 strands of 8 bees on closed Lissajous paths (every 32 frames the same),
a level a strand; 64 x 64: 32 strands of 2 (every 64 frames), a level a strand.
(C) 2026 Francis C Bullen - MIT licence"""
import math, os
import numpy as np
import fx_data as D
import fx_hsprite as HS

_Z = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fx_hs.npz'))
PH, RAMP, NPART = 450, 25, 8
CYC = NPART * PH
K, T, P, NSTR, L = 8, 256, 32, 20, 20
HDR = (1 + L + 1) & ~1

def _strands():
    r = np.random.default_rng(31)
    return [dict(a=int(r.integers(1, 3)), b=int(r.integers(1, 4)), c=int(r.integers(0, 2)), d=int(r.integers(2, 5)),
                 e=int(r.integers(2, 4)), p=r.uniform(0, 2 * math.pi, 5)) for k in range(NSTR)]
STR = _strands()
def bees(t):
    out = []
    for k, s in enumerate(STR):
        for j in range(K):
            u = 2 * math.pi * (t + P * j) / T
            x = 152 + 118 * math.sin(s['a'] * u + s['p'][0]) * math.cos(s['c'] * u + s['p'][1]) + 24 * math.sin(s['d'] * u + s['p'][2])
            y = 88 + 62 * math.sin(s['b'] * u + s['p'][3]) + 18 * math.sin(s['e'] * u + s['p'][4])
            out.append((min(303, max(0, int(x))), min(175, max(0, int(y))), (t // 2 + 2 * (k & 1)) & 3, k))
    return out

ALPHA = _Z['alpha']
def rows_of(m): return [int(''.join('1' if v else '0' for v in r), 2) for r in m]
MASK = [rows_of(ALPHA[f]) for f in range(4)]
# the variants: n sprite planes (the top n), the sprite's colour indices (0 none), the background, its palette
VAR = [dict(n=2, m=_Z['m2'], bg=_Z['bg4'], nb=2, pal=list(_Z['pal4']), cols=list(_Z['c2'])),
       dict(n=3, m=_Z['m3'], bg=_Z['bg2'], nb=1, pal=list(_Z['pal2']), cols=list(_Z['c3'])),
       dict(n=4, m=_Z['mF'], bg=_Z['bgF'], nb=4, full=1),
       dict(n=4, m=np.where(ALPHA > 0, 12, 0).astype(np.uint8), bg=_Z['bgF'], nb=4, full=1, one=12)]
def palette(v):
    if v.get('full'): return [D.ste(*c) for c in _Z['palF'].astype(float)]
    B = 4 - v['n']; out = []
    for i in range(16):
        sc = i >> B
        out.append(D.ste(*(v['cols'][sc - 1] if sc else v['pal'][i & ((1 << B) - 1)]).astype(float)))
    return out
def plane_rows(v, f, p):
    """plane p's rows of frame f: the sprite's colour bits shifted to its planes (the top n)"""
    B = 4 - v['n']
    m = v['m'][f].astype(int)
    return rows_of(((m << B) >> p) & 1 if not v.get('full') else (m >> p) & 1)

def _data(a, words, bytes_):
    for i, v in enumerate(VAR):
        words('fxhmp%d' % i, palette(v))
    # the pictures: rows 0-191, the planes the picture has (16 pixels: nb words); the 16-colour one as a screen (the copy)
    for nm, k in (('2', 0), ('3', 1), ('F', 2)):
        v = VAR[k]; out = []
        for y in range(192):
            for w in range(20):
                for p in range(v['nb']): out.append(int(''.join(str((v['bg'][y, 16 * w + i] >> p) & 1) for i in range(16)), 2))
        words('fxhmg%s' % nm, out)
    # the halftone rows a bucket (frame * 16 + offset): the mask's, then each sprite plane's (bottom up), rotated
    for i, v in enumerate(VAR):
        n, ht = v['n'], []
        for b in range(64):
            f, s = b >> 4, b & 15
            ht += [HS.ror(r, s) for r in MASK[f]]
            if not v.get('one'):
                for p in range(4 - n, 4): ht += [HS.ror(r, s) for r in plane_rows(v, f, p)]
        words('fxhmh%d' % i, ht)
        lo, hi = [], []                               # the CPU's: a row's mask, then its planes, as longs (low, high)
        for f in range(4):
            pl = [plane_rows(v, f, p) for p in range(4 - n, 4)] if not v.get('one') else []
            for r in range(16):
                for x in [MASK[f][r]] + [q[r] for q in pl]: lo += [0, x]; hi += [x, 0]
        words('fxhml%d' % i, lo); words('fxhmk%d' % i, hi)
    a('fxhmt:\tdc.l\t' + ','.join('fxhm%d' % t for t in range(P)))
    for t in range(P):
        a('fxhm%d:' % t)
        for hdr, offs in HS.buckets(bees(t), L):
            a('\tdc.b\t' + ','.join(str(x) for x in hdr))
            for i in range(0, len(offs), 16): a('\tdc.w\t' + ','.join('$%04x' % o for o in offs[i:i + 16]))
        a('\tdc.b\t$ff,0')
    words('fxhmlab', [int(''.join(str(int(b)) for b in row[16 * w:16 * w + 16]), 2) for lab in _Z['lab2'] for row in lab for w in range(20)])
    _data64(a, words)
    a(RDATA)
    a('\t.even')

def _counts(lab):
    return r'''	moveq	#0,d5
	move.b	0(a0,d4.w),d5			; this level's
	moveq	#0,d3
	move.b	%d(a0),d3			; (all of them: the rest passed over)
	sub.w	d5,d3
''' % L

HT_LOAD = '''	movem.l	(a3)+,d0-d2/a1			; the halftone RAM: 16 rows
	movem.l	d0-d2/a1,(a6)
	movem.l	(a3)+,d0-d2/a1
	movem.l	d0-d2/a1,16(a6)
'''
LOOP = '''	move.w	d5,d2
.%(L)s:	move.w	(a0)+,d1
	lea	%(D)d(a4,d1.w),a1
	move.l	a1,$32(a6)
	move.w	d7,$38(a6)
	move.b	d6,$3c(a6)
	dbra	d2,.%(L)s
'''
REWIND = '''	move.w	d5,d0				; (back to the bucket's first)
	addq.w	#1,d0
	add.w	d0,d0
	sub.w	d0,a0
'''
def _clear(k):
    """last frame's boxes: k 0 the 2-plane bees (planes 2-3), 1 the 3-plane (planes 1-3) - a blit a column, OP 0;
    2 the 16-colour picture's: one blit, 8 words, from the clean copy"""
    if k < 2:
        n = 2 + k; B = 4 - n
        set_ = '''	clr.w	$3a(a6)				; HOP 0, OP 0: zeros, no reads
	move.w	#2,$2e(a6)
	move.w	#%d,$30(a6)
	move.w	#%d,$36(a6)
	lea	%d(a5),a4
''' % (160 - 2 * (n - 1), n, 2 * B)
        body = '''.sp:	move.w	(a0)+,d1
	lea	0(a4,d1.w),a1
	move.l	a1,$32(a6)
	move.w	d7,$38(a6)
	move.b	d6,$3c(a6)
	addq.l	#8,a1				; (the next column)
	move.l	a1,$32(a6)
	move.w	d7,$38(a6)
	move.b	d6,$3c(a6)
	dbra	d5,.sp
'''
    else:
        set_ = '''	move.w	#$0203,$3a(a6)			; HOP 2 source, OP 3 copy: no reads of the screen
	move.w	#2,$20(a6)
	move.w	#146,$22(a6)
	move.w	#2,$2e(a6)
	move.w	#146,$30(a6)
	move.w	#8,$36(a6)
	move.l	a5,a4
	lea	fxhmgF,a3			; (the clean copy: 4 planes, 160 bytes a row)
'''
        body = '''.sp:	move.w	(a0)+,d1
	lea	0(a4,d1.w),a1
	move.l	a1,$32(a6)
	lea	0(a3,d1.w),a1
	move.l	a1,$24(a6)
	move.w	d7,$38(a6)
	move.b	d6,$3c(a6)
	dbra	d5,.sp
'''
    return r'''fxhm_k%d:	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
%s	moveq	#16,d7
	moveq	#-64,d6
	clr.b	$3d(a6)
.bk:	tst.b	(a0)
	bmi.s	.dn
%s	lea	%d(a0),a0
	subq.w	#1,d5
	bmi.s	.sk
%s.sk:	add.w	d3,d3
	add.w	d3,a0
	bra.s	.bk
.dn:	rts
''' % (k, set_, _counts(0), HDR, body)

def _blit(i):
    v = VAR[i]; n = v['n']; B = 4 - n; nl = 1 if v.get('one') else 1 + n
    head = r'''fxhm_b%d:	moveq	#16,d7
	moveq	#-64,d6
.bk:	tst.b	(a0)
	bmi	.dn
%s	add.w	d5,fxhscn
	subq.w	#1,d5
	bmi	.sk
	moveq	#0,d0
	move.b	(a0),d0
	move.w	d0,d1
	mulu	#%d,d1
	lea	fxhmh%d,a3			; the bucket's halftone rows
	add.l	d1,a3
	lsl.w	#3,d0
	lea	fxhsSm,a2			; EM1, EM3, X COUNT, DST_YINC (Halftone sprites' table)
	add.w	d0,a2
	lea	%d(a0),a0
''' % (i, _counts(0), 32 * nl, i, HDR)
    body = HT_LOAD
    if v.get('one'):                                  # one colour (%%1100): planes 0-1 AND NOT, 2-3 OR; a plane pair a blit
        body += '''	move.w	#2,$2e(a6)
	move.w	#158,$30(a6)
	move.w	#2,$36(a6)
'''
        passes = [('$0104', 0, 0), ('$0104', 8, 1), ('$0107', 4, 0), ('$0107', 12, 1)]
        for j, (op, off, col) in enumerate(passes):
            body += '''	move.w	#%s,$3a(a6)
	move.w	%d(a2),d0
	move.w	d0,$28(a6)
	move.w	d0,$2a(a6)
	move.w	d0,$2c(a6)
	move.l	a5,a4
''' % (op, 2 * col)
            if col: body += '\tcmp.w\t#1,4(a2)\t\t\t; (X COUNT 1: no right column)\n\tbeq.s\t.n%d\n' % j
            body += LOOP % dict(L='o%d' % j, D=off) + REWIND + ('.n%d:\n' % j if col else '')
    else:                                             # the mask: n planes a blit, a column at a time; then each plane
        body += '''	move.w	#$0104,$3a(a6)			; OP 4: D AND NOT halftone
	move.w	#2,$2e(a6)
	move.w	#%d,$30(a6)
	move.w	#%d,$36(a6)
	lea	%d(a5),a4
	move.w	(a2),d0
	move.w	d0,$28(a6)
	move.w	d0,$2a(a6)
	move.w	d0,$2c(a6)
''' % (160 - 2 * (n - 1), n, 2 * B)
        body += LOOP % dict(L='m0', D=0) + REWIND
        body += '''	cmp.w	#1,4(a2)
	beq.s	.m2
	move.w	2(a2),d0
	move.w	d0,$28(a6)
	move.w	d0,$2a(a6)
	move.w	d0,$2c(a6)
''' + LOOP % dict(L='m1', D=8) + REWIND + '''.m2:	move.w	#$0107,$3a(a6)			; OP 7 OR, a plane a blit
	move.w	#8,$2e(a6)
	move.w	(a2)+,$28(a6)
	move.w	(a2)+,$2c(a6)
	move.w	(a2)+,$36(a6)
	move.w	(a2)+,$30(a6)
	move.l	a5,a4
'''
        for p in range(B, 4):
            body += HT_LOAD + LOOP % dict(L='p%d' % p, D=2 * p) + REWIND
    return head + body + '''	move.w	d5,d0				; past this level's
	addq.w	#1,d0
	add.w	d0,d0
	add.w	d0,a0
	bra.s	.s2
.sk:	lea	%d(a0),a0
.s2:	add.w	d3,d3
	add.w	d3,a0
	bra	.bk
.dn:	rts
''' % HDR

def _o(x): return '%d(a1)' % x if x else '(a1)'
def _crows(v, op):
    n = v['n']; B = 4 - n; out = []
    for r in range(16):
        o = 160 * r
        out += ['\tmove.l\t(a2)+,d0', '\t%s.l\td2,d0' % op]
        if v.get('one'):
            out += ['\tor.w\td0,%s' % _o(o + 4), '\tor.w\td0,%s' % _o(o + 6), '\tswap\td0', '\tor.w\td0,%s' % _o(o + 12),
                    '\tor.w\td0,%s' % _o(o + 14), '\tnot.l\td0', '\tand.w\td0,%s' % _o(o + 8), '\tand.w\td0,%s' % _o(o + 10),
                    '\tswap\td0', '\tand.w\td0,%s' % _o(o), '\tand.w\td0,%s' % _o(o + 2)]
            continue
        out += ['\tnot.l\td0'] + ['\tand.w\td0,%s' % _o(o + 2 * p) for p in range(B, 4)] + ['\tswap\td0'] + \
               ['\tand.w\td0,%s' % _o(o + 8 + 2 * p) for p in range(B, 4)]
        for p in range(B, 4):
            out += ['\tmove.l\t(a2)+,d0', '\t%s.l\td2,d0' % op, '\tor.w\td0,%s' % _o(o + 2 * p), '\tswap\td0', '\tor.w\td0,%s' % _o(o + 8 + 2 * p)]
    return '\n'.join(out) + '\n'
def _cpu(i):
    v = VAR[i]; nl = 1 if v.get('one') else 1 + v['n']
    return r'''fxhm_c%(I)d:
.bk:	tst.b	(a0)
	bmi	.dn
	moveq	#0,d0
	move.b	(a0),d0
%(C)s	add.w	d5,fxhscn
	lea	%(H)d(a0),a0
	subq.w	#1,d5
	bmi	.nx
	moveq	#15,d2
	and.w	d0,d2				; the offset
	lsr.w	#4,d0
	mulu	#%(FR)d,d0			; the frame's rows: a mask and the planes, longs
	cmp.w	#8,d2
	bhi	.rl
	lea	fxhml%(I)d,a3
	add.l	d0,a3
.rr:	move.w	(a0)+,d1			; (offset 0-8: ROR.L)
	lea	0(a5,d1.w),a1
	move.l	a3,a2
%(ROR)s	dbra	d5,.rr
	bra	.nx
.rl:	neg.w	d2				; (offset 9-15: ROL.L by 16 - offset, the rows in the high word)
	add.w	#16,d2
	lea	fxhmk%(I)d,a3
	add.l	d0,a3
.rk:	move.w	(a0)+,d1
	lea	0(a5,d1.w),a1
	move.l	a3,a2
%(ROL)s	dbra	d5,.rk
.nx:	add.w	d3,d3
	add.w	d3,a0
	bra	.bk
.dn:	rts
''' % dict(I=i, C=_counts(0), H=HDR, FR=16 * 4 * nl, ROR=_crows(v, 'ror'), ROL=_crows(v, 'rol'))

def _copy(i):
    """part i's picture into both screens (rows 0-191; the sprite planes cleared); its palette"""
    v = VAR[min(i, 2)]; nb = v['nb']
    mv = {2: '\tmove.l\t(a0)+,(a1)+\n\tclr.l\t(a1)+\n', 1: '\tmove.w\t(a0)+,(a1)+\n\tclr.w\t(a1)+\n\tclr.l\t(a1)+\n',
          4: '\tmove.l\t(a0)+,(a1)+\n\tmove.l\t(a0)+,(a1)+\n'}[nb]
    return r'''fxhm_g%d:	lea	fxhmp%d,a1
	lea	$ffff8240.w,a2
	moveq	#7,d0
.pp:	move.l	(a1)+,(a2)+
	dbra	d0,.pp
	move.l	scr0,a1
	bsr.s	.cp
	move.l	scr1,a1
.cp:	lea	fxhmg%s,a0
	move.w	#192*20-1,d0
.c1:
%s	dbra	d0,.c1
	rts
''' % (i, i, '23F'[min(i, 2)], mv)

# ---------------------------------------------------------------- 64 x 64: one frame, 32 strands of 2 (every 64 frames)
K6, T6, P6, N6, L6 = 2, 128, 64, 32, 32
HDR6 = (1 + L6 + 1) & ~1
def _strands6():
    r = np.random.default_rng(41)
    return [dict(a=int(r.integers(1, 3)), b=int(r.integers(1, 3)), c=int(r.integers(0, 2)), p=r.uniform(0, 2 * math.pi, 4)) for k in range(N6)]
STR6 = _strands6()
def bees64(t):
    out = []
    for k, s in enumerate(STR6):
        for j in range(K6):
            u = 2 * math.pi * (t + P6 * j) / T6
            x = 128 + 118 * math.sin(s['a'] * u + s['p'][0]) * math.cos(s['c'] * u + s['p'][1])
            y = 64 + 60 * math.sin(s['b'] * u + s['p'][2]) + 4 * math.sin(3 * u + s['p'][3])
            out.append((min(255, max(0, int(x))), min(127, max(0, int(y))), 0, k))
    return out
A64 = _Z['a64']
VAR64 = [dict(VAR[3], m=np.where(A64 > 0, 12, 0).astype(np.uint8)), dict(VAR[0], m=_Z['g2']), dict(VAR[1], m=_Z['g3']),
         dict(VAR[2], m=_Z['gF'])]
VORD = [3, 0, 1, 2]                                    # (the tests' order: 1 plane (one colour), 2, 3, 4)
def rows64(m): return [int(''.join('1' if v else '0' for v in r), 2) for r in m]
MASK64 = rows64(A64)
def plane_rows64(v, p):
    B = 4 - v['n']; m = v['m'].astype(int)
    return rows64(((m << B) >> p) & 1 if not v.get('full') else (m >> p) & 1)
def tile(rows, h, c, s): return [HS.ror((r >> (16 * (3 - c))) & 0xffff, s) for r in rows[16 * h:16 * h + 16]]
TILES = [(h, c) for h in range(4) for c in range(4)]
def _data64(a, words):
    words('fxhno', [16 * 160 * h + 8 * c for h, c in TILES])
    words('fxhnm', [w for s in range(16) for h, c in TILES for w in tile(MASK64, h, c, s)])
    for i, v in enumerate(VAR64):
        if v.get('one'): continue
        pr = [plane_rows64(v, p) for p in range(4 - v['n'], 4)]
        words('fxhnp%d' % i, [w for s in range(16) for q in pr for h, c in TILES for w in tile(q, h, c, s)])
    for i, v in enumerate(VAR64):                      # the CPU's: a row, two halves (32 pixels each): the mask, the planes
        pr = [plane_rows64(v, p) for p in range(4 - v['n'], 4)] if not v.get('one') else []
        out = []
        for r in range(64):
            for hh in (0, 1):
                for x in [MASK64[r]] + [q[r] for q in pr]:
                    hv = (x >> (32 * (1 - hh))) & 0xffffffff; out += [hv >> 16, hv & 0xffff]
        words('fxhnl%d' % i, out)
    a('fxhnt:\tdc.l\t' + ','.join('fxhn%d' % t for t in range(P6)))
    for t in range(P6):
        a('fxhn%d:' % t)
        for hdr, offs in HS.buckets(bees64(t), L6):
            a('\tdc.b\t' + ','.join(str(x) for x in hdr))
            for i in range(0, len(offs), 16): a('\tdc.w\t' + ','.join('$%04x' % o for o in offs[i:i + 16]))
        a('\tdc.b\t$ff,0')
    a('\t.even')

def _counts6():
    return '''	moveq	#0,d5
	move.b	0(a0,d4.w),d5
	moveq	#0,d3
	move.b	%d(a0),d3
	sub.w	d5,d3
	move.w	d3,fxhnsk
''' % L6
def _clear6(k):
    """last frame's 64 x 64 boxes (5 words, 64 rows): k 0/1 the 2/3-plane variants' sprite planes, a blit a plane
    (OP 0, DST_XINC 8); k 2 the 16-colour picture's: one blit, 20 words, from the clean copy"""
    if k < 2:
        n = 2 + k; B = 4 - n
        body = ''.join('''	lea	%d(a4,d1.w),a1
	move.l	a1,$32(a6)
	move.w	d7,$38(a6)
	move.b	d6,$3c(a6)
''' % (2 * p) for p in range(B, 4))
        set_ = '\tclr.w\t$3a(a6)\n\tmove.w\t#8,$2e(a6)\n\tmove.w\t#128,$30(a6)\n\tmove.w\t#5,$36(a6)\n\tmove.l\ta5,a4\n'
        body = '.sp:\tmove.w\t(a0)+,d1\n' + body + '\tdbra\td5,.sp\n'
    else:
        set_ = '''	move.w	#$0203,$3a(a6)
	move.w	#2,$20(a6)
	move.w	#122,$22(a6)
	move.w	#2,$2e(a6)
	move.w	#122,$30(a6)
	move.w	#20,$36(a6)
	move.l	a5,a4
	lea	fxhmgF,a3
'''
        body = '''.sp:	move.w	(a0)+,d1
	lea	0(a4,d1.w),a1
	move.l	a1,$32(a6)
	lea	0(a3,d1.w),a1
	move.l	a1,$24(a6)
	move.w	d7,$38(a6)
	move.b	d6,$3c(a6)
	dbra	d5,.sp
'''
    return r'''fxhn_k%d:	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
%s	moveq	#64,d7
	moveq	#-64,d6
	clr.b	$3d(a6)
.bk:	tst.b	(a0)
	bmi.s	.dn
%s	lea	%d(a0),a0
	subq.w	#1,d5
	bmi.s	.sk
%s.sk:	move.w	fxhnsk,d3
	add.w	d3,d3
	add.w	d3,a0
	bra.s	.bk
.dn:	rts
''' % (k, set_, _counts6(), HDR6, body)

LOOP6 = '''	move.w	d5,d2
.%(L)s:	move.w	(a0)+,d1
	lea	%(D)d(a4,d1.w),a1
	move.l	a1,$32(a6)
	move.w	d7,$38(a6)
	move.b	d6,$3c(a6)
	dbra	d2,.%(L)s
	move.w	d5,d0
	addq.w	#1,d0
	add.w	d0,d0
	sub.w	d0,a0
'''
def _tiles(lbl, inner):
    """a loop over the 16 tiles: a4 the tile's corner (a5 + its offset); d3 the tile's index * 2"""
    return '''	moveq	#0,d3
.%(L)s:	lea	fxhno,a1
	move.w	0(a1,d3.w),d0
	lea	0(a5,d0.w),a4
%(I)s	addq.w	#2,d3
	cmp.w	#32,d3
	blo	.%(L)s
''' % dict(L=lbl, I=inner)
def _blit6(i):
    """64 x 64, the blitter: 16 tiles of 16 x 16; the masks of all of them first (a halftone load a tile, a blit a
    column n planes wide), then each plane (a load a tile, a blit a sprite) - the tiles' shared words: masked once
    all are masked, then ORed"""
    v = VAR64[i]; n = v['n']; B = 4 - n
    head = r'''fxhn_b%d:	moveq	#16,d7
	moveq	#-64,d6
.bk:	tst.b	(a0)
	bmi	.dn
%s	add.w	d5,fxhscn
	lea	%d(a0),a0
	subq.w	#1,d5
	bmi	.sk
	moveq	#0,d0
	move.b	-%d(a0),d0			; the offset (one frame: the id)
	move.w	d0,d1
	lsl.w	#3,d0
	lea	fxhsSm,a2
	add.w	d0,a2
	lsl.w	#4,d1
	lsl.w	#5,d1				; (16 tiles x 32 bytes)
	lea	fxhnm,a3
	add.w	d1,a3
	move.w	d1,fxhnid
''' % (i, _counts6(), HDR6, HDR6)
    if v.get('one'):
        body = '''	move.w	#2,$2e(a6)
	move.w	#158,$30(a6)
	move.w	#2,$36(a6)
''' + _tiles('t', HT_LOAD + ''.join('''	move.w	#%s,$3a(a6)
	move.w	%d(a2),d0
	move.w	d0,$28(a6)
	move.w	d0,$2a(a6)
	move.w	d0,$2c(a6)
%s''' % (op, 2 * col, ('\tcmp.w\t#1,4(a2)\n\tbeq.s\t.n%d\n' % j if col else '') + LOOP6 % dict(L='o%d' % j, D=off) + ('.n%d:\n' % j if col else ''))
            for j, (op, off, col) in enumerate([('$0104', 0, 0), ('$0104', 8, 1), ('$0107', 4, 0), ('$0107', 12, 1)])))
    else:
        mask = HT_LOAD + '''	move.w	(a2),d0
	move.w	d0,$28(a6)
	move.w	d0,$2a(a6)
	move.w	d0,$2c(a6)
''' + LOOP6 % dict(L='m0', D=2 * B) + '''	cmp.w	#1,4(a2)
	beq.s	.m2
	move.w	2(a2),d0
	move.w	d0,$28(a6)
	move.w	d0,$2a(a6)
	move.w	d0,$2c(a6)
''' + LOOP6 % dict(L='m1', D=8 + 2 * B) + '.m2:\n'
        body = '''	move.w	#$0104,$3a(a6)
	move.w	#2,$2e(a6)
	move.w	#%d,$30(a6)
	move.w	#%d,$36(a6)
''' % (160 - 2 * (n - 1), n) + _tiles('t', mask) + '''	move.w	#$0107,$3a(a6)			; each plane: OR, X COUNT 2
	move.w	#8,$2e(a6)
	move.w	(a2),$28(a6)
	move.w	2(a2),$2c(a6)
	move.w	4(a2),$36(a6)
	move.w	6(a2),$30(a6)
	move.w	fxhnid,d1			; (the planes' tiles: n x 512 bytes an offset)
	lsr.w	#8,d1
	lsr.w	#1,d1
	mulu	#%d,d1
	lea	fxhnp%d,a3
	add.l	d1,a3
''' % (n * 512, i)
        for p in range(B, 4): body += _tiles('p%d' % p, HT_LOAD + LOOP6 % dict(L='q%d' % p, D=2 * p))
    return head + body + '''	move.w	d5,d0
	addq.w	#1,d0
	add.w	d0,d0
	add.w	d0,a0
	bra.s	.s2
.sk:
.s2:	move.w	fxhnsk,d3
	add.w	d3,d3
	add.w	d3,a0
	bra	.bk
.dn:	rts
'''
def _cpu6(i):
    """64 x 64, the CPU: a row's two halves, 32 pixels each, as longs - LSR.L by the offset (the half's left and
    middle words), LSL.W by 16 - offset (its right word); the mask NOTed and ANDed, then each plane ORed"""
    v = VAR64[i]; n = v['n']; B = 4 - n; rows = []
    for hh in (0, 1):
        o = 16 * hh
        ld = ['\tmove.l\t(a2)+,d0', '\tmove.l\td0,d1', '\tlsr.l\td2,d0', '\tlsl.w\td7,d1']
        if v.get('one'):
            rows += ld + ['\tor.w\td1,%s' % _o(o + 20), '\tor.w\td1,%s' % _o(o + 22), '\tor.w\td0,%s' % _o(o + 12), '\tor.w\td0,%s' % _o(o + 14),
                          '\tswap\td0', '\tor.w\td0,%s' % _o(o + 4), '\tor.w\td0,%s' % _o(o + 6), '\tswap\td0', '\tnot.l\td0', '\tnot.w\td1',
                          '\tand.w\td1,%s' % _o(o + 16), '\tand.w\td1,%s' % _o(o + 18), '\tand.w\td0,%s' % _o(o + 8), '\tand.w\td0,%s' % _o(o + 10),
                          '\tswap\td0', '\tand.w\td0,%s' % _o(o), '\tand.w\td0,%s' % _o(o + 2)]
            continue
        rows += ld + ['\tnot.l\td0', '\tnot.w\td1'] + ['\tand.w\td1,%s' % _o(o + 16 + 2 * p) for p in range(B, 4)] + \
                ['\tand.w\td0,%s' % _o(o + 8 + 2 * p) for p in range(B, 4)] + ['\tswap\td0'] + ['\tand.w\td0,%s' % _o(o + 2 * p) for p in range(B, 4)]
        for p in range(B, 4):
            rows += ld + ['\tor.w\td1,%s' % _o(o + 16 + 2 * p), '\tor.w\td0,%s' % _o(o + 8 + 2 * p), '\tswap\td0', '\tor.w\td0,%s' % _o(o + 2 * p)]
    return r'''fxhn_c%d:
.bk:	tst.b	(a0)
	bmi	.dn
	moveq	#0,d0
	move.b	(a0),d0
%s	add.w	d5,fxhscn
	lea	%d(a0),a0
	subq.w	#1,d5
	bmi	.nx
	moveq	#15,d2
	and.w	d0,d2				; the offset; 16 - it
	moveq	#16,d7
	sub.w	d2,d7
	lea	fxhnl%d,a3
.sp:	move.w	(a0)+,d1
	lea	0(a5,d1.w),a1
	move.l	a3,a2
	moveq	#63,d6
.rw:
%s
	lea	160(a1),a1
	dbra	d6,.rw
	dbra	d5,.sp
.nx:	move.w	fxhnsk,d3
	add.w	d3,d3
	add.w	d3,a0
	bra	.bk
.dn:	rts
''' % (i, _counts6(), HDR6, i, '\n'.join(rows))

import fx_hsrun
TESTS = []
for nm, sz in (('16', 16), ('64', 64)):
    for k, vi in enumerate(VORD):
        for w in ('BLT', 'CPU'):
            if sz == 16:
                cl = 'fxhm_k%d' % min(vi, 2) if vi < 3 else 'fxhm_k2'
                dr = 'fxhm_%s%d' % ('b' if w == 'BLT' else 'c', vi)
                TESTS.append(('fxhm_s%d' % len(TESTS), None, cl, dr, 'fxhmt', 'M16 %dPL %s' % (k + 1, w), P, L, 11, 0))
            else:
                cl = 'fxhn_k%d' % (2 if k in (0, 3) else k - 1)
                dr = 'fxhn_%s%d' % ('b' if w == 'BLT' else 'c', k)
                TESTS.append(('fxhm_s%d' % len(TESTS), None, cl, dr, 'fxhnt', 'M64 %dPL %s' % (k + 1, w), P6, L6, 23, 0))
RASM, RDATA, RBSS = fx_hsrun.runner('fxr2', TESTS, 'FXHS2.TXT', 4)
SETUPS = ''.join(r'''fxhm_s%(T)d:	bsr	fxhm_g%(G)d
	lea	fxhmlab+%(L)d,a2
	bra	fxhm_lab
''' % dict(T=t, G=VORD[(t // 2) % 4], L=320 * t) for t in range(len(TESTS))) + r'''fxhm_lab:	move.l	scr0,a1			; a2: the strip's label, both screens, all 4 planes (colour 15)
	bsr.s	.l1
	move.l	scr1,a1
.l1:	move.l	a2,a0
	lea	192*160(a1),a1
	move.w	#159,d1
.l2:	move.w	(a0)+,d0
	move.w	d0,(a1)+
	move.w	d0,(a1)+
	move.w	d0,(a1)+
	move.w	d0,(a1)+
	dbra	d1,.l2
	rts
'''
ASM = 'fxhm_init:\tbra\tfxr2_init\n' + RASM + SETUPS + ''.join(_clear(k) for k in range(3)) + \
    ''.join(_blit(i) + _cpu(i) for i in range(4)) + ''.join(_copy(i) for i in range(4)) + \
    ''.join(_clear6(k) for k in range(3)) + ''.join(_blit6(i) + _cpu6(i) for i in range(4))

FX = [dict(name='Halftone sprites, masked', init='fxhm_init', frame='fxr2_frame', pal='fxhmp0', data=_data,
    bss='fxhnsk:\tds.w\t1\nfxhnid:\tds.w\t1\n' + RBSS, hold=True, late=True, asm=ASM,
    page=['Masked sprites, the halftone way: the',
          'mask\'s rows, rotated, in the halftone',
          'RAM; a blit a column, n planes wide,',
          'D AND NOT it; then a plane at a time,',
          'its rows loaded, ORed. 1 to 4 planes,',
          '16 x 16 then 64 x 64 (16 tiles), each',
          'the blitter, then the CPU (32-bit',
          'shifts). Each test: more sprites till',
          'a frame takes 5 VBLs; the most for 1-5',
          'VBLs shown at the end, and written to',
          'FXHS2.TXT. Then the next effect.'])]
