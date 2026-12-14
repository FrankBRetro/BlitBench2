"""HAMLAB: HAM effects on the Amiga - the HAM cube (a blitter polygon fill: each face's left pixel its base colour,
the copper's gradient down the face; the rest modify pixels, a ramp across), the hall of mirrors (raw and data
planes only), a moire (two ring images, odd and even planes, moved by pointers and scroll alone) and the odd / even
plane shift (BPLCON1 a line). Two builds from one source: HAM6 (OCS, 6 planes) and HAM8 (AGA, 8 planes, FMODE 3:
64-bit fetches - every plane pointer and modulo a multiple of 8 bytes, DDFSTRT $18 / DDFSTOP $A0: one 64-pixel
block before the window for the scroll).
  gen_ham.py [aga] -> ham6.s / ham8.s.  (C) 2026 Francis C Bullen - MIT licence"""
import sys, os
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
from hamcfg import *

def lf(fn):
    """the minterm of D = fn(a, b, c) (bit index a*4 + b*2 + c)"""
    return sum(1 << (a * 4 + b * 2 + c) for a in (0, 1) for b in (0, 1) for c in (0, 1) if fn(a, b, c))
USEA, USEB, USEC, USED = 0x800, 0x400, 0x200, 0x100

def copper_layout(c):
    """the copper lists: the header's moves (register, value) and where their values sit; the line list's entries; the
    moire list's palette"""
    H = []
    if c.aga: H += [(0x1fc, 3), (0x106, 0x0c00), (0x10c, 0x0011)]        # FMODE 3, BPLCON3, BPLCON4
    H += [(0x100, c.BPLCON0), (0x102, 0), (0x104, 0), (0x08e, 0x2c81), (0x090, 0xf4c1), (0x092, c.DDFSTRT),
          (0x094, c.DDFSTOP), (0x108, 0), (0x10a, 0), (0x180, 0)]
    for p in range(c.NP): H += [(0x0e0 + 4 * p, 0), (0x0e2 + 4 * p, 0)]
    off = {reg: 4 * i + 2 for i, (reg, v) in enumerate(H)}
    lay = dict(head=H, hdrl=4 * len(H), con1=off[0x102], mod1=off[0x108], mod2=off[0x10a], ptr=off[0x0e0])
    # the line entries (each line: WAIT the end of the line before, then BPLCON1, colours 1-4)
    lay['lines'] = lay['hdrl']
    lay['copl'] = lay['hdrl'] + 200 * c.LE + 4
    # the moire list: the header, the palette, the end
    P = []; pal = {}
    if c.aga:
        for bank in (0, 1):
            for lo in (0, 1):
                P.append((0x106, 0x0c00 | bank << 13 | lo << 9))
                for i in range(32):
                    pal[(32 * bank + i, lo)] = lay['hdrl'] + 4 * len(P) + 2; P.append((0x180 + 2 * i, 0))
        P.append((0x106, 0x0c00))
    else:
        for i in range(16): pal[(i, 0)] = lay['hdrl'] + 4 * len(P) + 2; P.append((0x180 + 2 * i, 0))
    lay['palm'] = P; lay['pal'] = pal; lay['copm'] = lay['hdrl'] + 4 * len(P) + 4
    return lay

def entry(c, y):
    """a line's copper entry (the words)"""
    wait = [((0x2b + y) & 0xff) << 8 | 0xdf, 0xfffe]
    if c.aga:
        return wait + [0x102, 0, 0x106, 0x0c00, 0x182, 0, 0x184, 0, 0x186, 0, 0x188, 0, 0x106, 0x0e00, 0x182, 0, 0x184, 0, 0x186, 0, 0x188, 0]
    return wait + [0x102, 0, 0x182, 0, 0x184, 0, 0x186, 0, 0x188, 0]
def colpos(c, k):
    """colour k's value word(s) in a line entry: [hi(, lo)]"""
    return [10 + 4 * k, 30 + 4 * k] if c.aga else [6 + 4 * k]

def source(c, org=0):
    L = []
    a = L.append
    lay = copper_layout(c)
    def words(nm, vals, per=16):
        a('%s:' % nm) if nm else None
        for i in range(0, len(vals), per): a('\tdc.w\t' + ','.join('$%04x' % (v & 0xffff) for v in vals[i:i + per]))
    def bytes_(nm, vals, per=32):
        a('%s:' % nm) if nm else None
        for i in range(0, len(vals), per): a('\tdc.b\t' + ','.join('$%02x' % (v & 0xff) for v in vals[i:i + per]))
    # ---- the memory (one chip allocation)
    MEM = {}; o = 0
    def alloc(nm, n):
        nonlocal o
        MEM[nm] = o; o += (n + 7) & ~7
    alloc('scr0', c.SCRB); alloc('scr1', c.SCRB); alloc('hb', c.SCRB)        # (hb: the half picture, or the background)
    for nm in ('sm', 'so', 'sl', 'sk', 'sr', 'sn'): alloc(nm, (Y1 - Y0 + 1) * 40)   # (the box's rows only)
    alloc('ramp', 8 * 40)
    alloc('cop0', lay['copl']); alloc('cop1', lay['copl']); alloc('copm0', lay['copm']); alloc('copm1', lay['copm'])
    alloc('spare', 8)
    RINGS = sum(1 for p, d in ring_planes(c) if d is not None) * c.RINGB
    alloc('pool', max(RINGS, nslots(c) * slot_bytes(c), snf(c) * sprite_bytes(c)))   # (the moire's rings, copied in;
                                                                                          #  the trail's slots; the sprites)
    tpal = [rgbw(c, [0, 0, 0])] * (c.NCOL - 1) + [rgbw(c, [15, 15, 15] if not c.aga else [255, 255, 255])]
    MEMSIZE = o
    RP = ring_planes(c)
    eq = dict(NP=c.NP, ND=c.ND, PW=c.PW, MARG=c.MARG, ROWB=c.ROWB, SCRB=c.SCRB, LE=c.LE, HDRL=lay['hdrl'],
              COPL=lay['copl'], COPM=lay['copm'], MEMSIZE=MEMSIZE, Y0=Y0, Y1=Y1, HX=HX, HY=HY, HH=HH, EFR=EFR,
              RINGB=c.RINGB, FETCH=c.FETCH, SCROLL=c.SCROLL, NCOL=c.NCOL, BH=BH, MAXB=MAXB,
              NS=nslots(c), SLOT=slot_bytes(c), TRH=TRH, RINGS=RINGS, TRSP=trsp(c), TCX0=TCX0, TCY0=TCY0,
              TCY1=TCY1, SP2=sp2(c), SWARM=SWARM, SSTR=sstr(c), SNF=snf(c), SFB=sprite_bytes(c), SRH=SRH, SWW=SWW,
              SR0=SR0, SWB=2 * SWW, SMAXB=smaxb(c), SPACE=SSP, SPH=sph(c), SCX0=SCX0)
    a('\t.68000\n\t.org\t$%x' % org)
    for k, v in eq.items(): a('%s\t\tequ\t%d' % (k, v))
    for k, v in MEM.items(): a('M_%s\t\tequ\t%d' % (k, v))
    a('''CUSTOM		equ	$dff000
USEA		equ	$800
USEB		equ	$400
USEC		equ	$200
USED		equ	$100
DMACONR		equ	$002
VPOSR		equ	$004
INTENAR		equ	$01c
POTGOR		equ	$016
BLTCON0		equ	$040
BLTCON1		equ	$042
BLTAFWM		equ	$044
BLTCPT		equ	$048
BLTBPT		equ	$04c
BLTAPT		equ	$050
BLTAPTL		equ	$052
BLTDPT		equ	$054
BLTSIZE		equ	$058
BLTCMOD		equ	$060
BLTBMOD		equ	$062
BLTAMOD		equ	$064
BLTDMOD		equ	$066
BLTBDAT		equ	$072
BLTADAT		equ	$074
COP1LC		equ	$080
COPJMP1		equ	$088
DMACON		equ	$096
INTENA		equ	$09a
INTREQ		equ	$09c
_LVOForbid	equ	-132
_LVOPermit	equ	-138
_LVOAllocMem	equ	-198
_LVOFreeMem	equ	-210
_LVOCloseLibrary	equ	-414
_LVOOpenLibrary	equ	-552
_LVOLoadView	equ	-222
_LVOWaitTOF	equ	-270

;;; ---- the program: the machine taken over, the effects in turn (the right mouse button: the next one now), the left
;;;      button: back to the system
start:	movem.l	d1-d7/a0-a6,-(sp)
	move.l	4.w,a6
	lea	gfxname,a1
	moveq	#0,d0
	jsr	_LVOOpenLibrary(a6)
	move.l	d0,gfxbase
	beq	.xno
	move.l	#MEMSIZE,d0
	move.l	#$10002,d1			; MEMF_CHIP | MEMF_CLEAR
	jsr	_LVOAllocMem(a6)
	move.l	d0,mem
	beq	.xng
	bsr	hl_init
	bsr	takeover
	clr.w	eff
.xef:	move.w	eff,d0
	bsr	eff_init
.xfr:	bsr	do_frame
	bsr	flip
	btst	#6,$bfe001			; the left button: quit
	beq.s	.xqt
	btst	#2,CUSTOM+POTGOR		; the right button (bit 10: the high byte's bit 2): the next effect
	bne.s	.xnr
.xrw:	btst	#2,CUSTOM+POTGOR
	beq.s	.xrw
	bra.s	.xnx
.xnr:	move.w	#EFR,d0
	cmp.w	#5,eff
	blo.s	.xdu
	add.w	d0,d0				; (the trail, the sprites: twice as long, to find how many)
	cmp.w	#6,eff
	bne.s	.xdu
	add.w	#SP2,d0				; (the sprites: their rendering first)
.xdu:	cmp.w	ft,d0
	bhi.s	.xfr
.xnx:	addq.w	#1,eff
	cmp.w	#7,eff
	blo.s	.xef
	clr.w	eff
	bra.s	.xef
.xqt:	bsr	giveback
	move.l	4.w,a6
	move.l	mem,a1
	move.l	#MEMSIZE,d0
	jsr	_LVOFreeMem(a6)
.xng:	move.l	4.w,a6
	move.l	gfxbase,a1
	jsr	_LVOCloseLibrary(a6)
.xno:	movem.l	(sp)+,d1-d7/a0-a6
	moveq	#0,d0
	rts

takeover:
	move.l	gfxbase,a6
	move.l	34(a6),oldview			; gb_ActiView
	sub.l	a1,a1
	jsr	_LVOLoadView(a6)
	jsr	_LVOWaitTOF(a6)
	jsr	_LVOWaitTOF(a6)
	move.l	4.w,a6
	jsr	_LVOForbid(a6)
	lea	CUSTOM,a5
.xbw:	btst	#6,DMACONR(a5)
	bne.s	.xbw
	move.w	INTENAR(a5),oldint
	move.w	DMACONR(a5),olddma
	move.w	#$7fff,INTENA(a5)		; (no interrupts: the frame waits on the beam)
	move.w	#$7fff,INTREQ(a5)
	move.w	#$7fff,DMACON(a5)
	move.l	copa,COP1LC(a5)
	move.w	d0,COPJMP1(a5)
	move.w	#$83c0,DMACON(a5)		; master, bitplanes, copper, blitter (no sprites)
	rts

giveback:
	lea	CUSTOM,a5
.xbw:	btst	#6,DMACONR(a5)
	bne.s	.xbw
	move.w	#$7fff,DMACON(a5)
''' + ('''	move.w	#0,$1fc(a5)			; FMODE, BPLCON3, BPLCON4: the defaults again
	move.w	#$0c00,$106(a5)
	move.w	#$0011,$10c(a5)
''' if c.aga else '') + '''	move.w	#0,$102(a5)
	move.l	gfxbase,a6
	move.l	38(a6),COP1LC(a5)		; gb_copinit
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
	jsr	_LVOWaitTOF(a6)
	rts

;;; the frame drawn: shown from the next vertical blank (its copper list), then the beam waited for (line 250: past
;;; the window, so the buffer that was shown can be drawn into)
flip:	lea	CUSTOM,a5
.xbw:	btst	#6,DMACONR(a5)
	bne.s	.xbw
	move.l	drawcop,COP1LC(a5)
	moveq	#0,d2				; the vertical blanks since the frame began (at line 250): one - the frame
.xvw:	btst	#5,$1f(a5)			; took less than a frame; two or more - it dropped one
	beq.s	.xnv
	addq.w	#1,d2
	move.w	#$0020,INTREQ(a5)
.xnv:	move.l	VPOSR(a5),d0
	lsr.l	#8,d0
	and.w	#$1ff,d0
	cmp.w	#250,d0			; (past the window's last line, 244: PAL and NTSC)
	bne.s	.xvw
	tst.w	d2
	beq.s	.xvw
	move.w	d2,vbs				; (the frame's vertical blanks: 1 if it took less than a frame)
swapbuf:
	move.w	buf,d0
	eor.w	#1,d0
	move.w	d0,buf
	bsr	setbuf
	addq.w	#1,ft
	rts
;;; the buffer to draw (buf): its screen, its copper list; the other: the one shown
setbuf:	move.w	buf,d0
	lsl.w	#2,d0
	lea	scrs,a0
	move.l	0(a0,d0.w),drawscr
	eor.w	#4,d0
	move.l	0(a0,d0.w),frontscr
	eor.w	#4,d0
	lea	copls,a0
	tst.w	moire
	beq.s	.xln
	lea	copms,a0
.xln:	move.l	0(a0,d0.w),drawcop
	rts

;;; ---- the set-up: the memory carved, the copper lists built (both kinds, both buffers), the forced plane's ones
hl_init:
	move.l	mem,d0
	move.l	d0,a0
	add.l	#M_scr0,a0
	move.l	a0,scrs
	move.l	d0,a0
	add.l	#M_scr1,a0
	move.l	a0,scrs+4
''' + ''.join('''	move.l	d0,a0
	add.l	#M_%s,a0
	move.l	a0,%s
''' % (nm, v) for nm, v in (('hb', 'hbp'), ('ramp', 'rampp'), ('cop0', 'copls'), ('cop1', 'copls+4'), ('copm0', 'copms'),
                             ('copm1', 'copms+4'), ('spare', 'sparep'), ('pool', 'poolp'))) + ''.join('''	move.l	d0,a0
	add.l	#%d,a0
	move.l	a0,%s
''' % (MEM[nm] - Y0 * 40, v) for nm, v in (('sm', 'smp'), ('so', 'sop'), ('sl', 'slp'), ('sk', 'skp'), ('sr', 'srptr'), ('sn', 'snp'))) + '''	move.l	hbp,onesp			; (the moire's held plane: hb, filled with ones then)
	move.l	copls,copa
	move.l	poolp,ringp			; (the rings: copied into the pool when the moire starts)
	moveq	#0,d6				; the copper lists: each buffer's line list and moire list
.xcl:	move.w	d6,d0
	lsl.w	#2,d0
	lea	copls,a0
	move.l	0(a0,d0.w),a0
	bsr	cop_head
	lea	cop_lines,a1			; the line entries (as built: every value 0)
	move.w	#200*LE/2-1,d1
.xle:	move.w	(a1)+,(a0)+
	dbra	d1,.xle
	move.l	#$fffffffe,(a0)
	move.w	d6,d0
	lsl.w	#2,d0
	lea	copms,a0
	move.l	0(a0,d0.w),a0
	bsr	cop_head
	lea	cop_palm,a1
	move.w	#(COPM-HDRL-4)/2-1,d1
.xpm:	move.w	(a1)+,(a0)+
	dbra	d1,.xpm
	move.l	#$fffffffe,(a0)
	addq.w	#1,d6
	cmp.w	#2,d6
	blo.s	.xcl
	clr.w	buf
	clr.w	moire
	bsr	setbuf
	rts
;;; a0 = a list: its header (the display's registers; the plane pointers and modulos set by eff_init); a0 moved on
cop_head:
	lea	cop_hdr,a1
	move.w	#HDRL/2-1,d1
.xch:	move.w	(a1)+,(a0)+
	dbra	d1,.xch
	rts
''')
    # ---- the effects' set-up
    a(r'''
;;; ---- d0 = the effect: 0 the HAM cube, 1 the mirrors (raw), 2 the mirrors (value planes only), 3 the moire,
;;;      4 the plane shift (the cube on a background)
eff_init:
	move.w	d0,eff
	clr.w	ft
	lea	CUSTOM,a5
.xbw:	btst	#6,DMACONR(a5)
	bne.s	.xbw
	cmp.w	#5,d0
	seq	d1
	cmp.w	#6,d0
	seq	d2
	or.b	d2,d1
	ext.w	d1
	move.w	d1,brows			; (the trail, the sprites: each face row's base by modify)
	cmp.w	#3,d0				; (the moire and the trail: the lists with the palette)
	seq	d1
	cmp.w	#5,d0
	seq	d2
	or.b	d2,d1
	cmp.w	#6,d0
	seq	d2
	or.b	d2,d1
	ext.w	d1
	move.w	d1,moire
	bsr	setbuf
	cmp.w	#3,eff
	beq	.xmo
	;; the screens cleared (the CPU: once an effect)
	moveq	#1,d6
.xsc:	move.w	d6,d0
	lsl.w	#2,d0
	lea	scrs,a0
	move.l	0(a0,d0.w),a0
	move.l	#SCRB/16-1,d1
.xcs:	clr.l	(a0)+
	clr.l	(a0)+
	clr.l	(a0)+
	clr.l	(a0)+
	subq.l	#1,d1
	bpl.s	.xcs
	dbra	d6,.xsc
	move.l	hbp,a0				; the half picture / the background, the half's mask
	move.l	#SCRB/16-1,d1
.xch:	clr.l	(a0)+
	clr.l	(a0)+
	clr.l	(a0)+
	clr.l	(a0)+
	subq.l	#1,d1
	bpl.s	.xch
	move.l	snp,a0
	add.l	#Y0*40,a0
	move.w	#(Y1-Y0+1)*40/4-1,d1
.xcn:	clr.l	(a0)+
	dbra	d1,.xcn
	;; both line lists: the plane pointers (the screen's planes, PW apart: the margin fetched), the modulos, every
	;; line's BPLCON1 and colours 0
	moveq	#1,d6
.xlp:	move.w	d6,d0
	lsl.w	#2,d0
	lea	copls,a0
	move.l	0(a0,d0.w),a0
	lea	scrs,a1
	move.l	0(a1,d0.w),d2
	lea	@PTR@(a0),a1
	moveq	#NP-1,d1
.xpp:	swap	d2
	move.w	d2,(a1)
	swap	d2
	move.w	d2,4(a1)
	addq.w	#8,a1
	add.l	#PW,d2
	dbra	d1,.xpp
	move.w	#ROWB-PW,@MOD1@(a0)		; (each playfield: the other planes' rows skipped)
	move.w	#ROWB-PW,@MOD2@(a0)
	move.w	#0,@CON1@(a0)
	lea	HDRL(a0),a1
	move.w	#199,d1
.xll:	move.w	#0,6(a1)
@CLRCOL@	lea	LE(a1),a1
	dbra	d1,.xll
	dbra	d6,.xlp
	cmp.w	#5,eff
	beq	.xbo
	cmp.w	#6,eff
	beq	.xbo
	cmp.w	#4,eff
	bne.s	.xnb
	;; the background: its row (made by gen_ham) into every row of hb, and of both screens
	move.l	hbp,a0
	move.w	#199,d1
.xbr:	lea	bgrowdat,a1
	move.w	#ROWB/2-1,d2
.xbc:	move.w	(a1)+,(a0)+
	dbra	d2,.xbc
	dbra	d1,.xbr
	moveq	#1,d6
.xbs:	move.w	d6,d0
	lsl.w	#2,d0
	lea	scrs,a0
	move.l	0(a0,d0.w),a0
	move.l	hbp,a1
	move.l	#SCRB/4-1,d1
.xbx:	move.l	(a1)+,(a0)+
	subq.l	#1,d1
	bpl.s	.xbx
	dbra	d6,.xbs
.xnb:	rts
	;; the trail: both palette lists - the screens' planes, the modulos, BPLCON1 0, black and white; the slots
	;; cleared; one copy, adding
.xbo:	moveq	#1,d6
.xbl:	move.w	d6,d0
	lsl.w	#2,d0
	lea	copms,a0
	move.l	0(a0,d0.w),a0
	lea	scrs,a1
	move.l	0(a1,d0.w),d2
	lea	@PTR@(a0),a1
	moveq	#NP-1,d1
.xbp:	swap	d2
	move.w	d2,(a1)
	swap	d2
	move.w	d2,4(a1)
	addq.w	#8,a1
	add.l	#PW,d2
	dbra	d1,.xbp
	move.w	#ROWB-PW,@MOD1@(a0)
	move.w	#ROWB-PW,@MOD2@(a0)
	move.w	#0,@CON1@(a0)
@PALS@	dbra	d6,.xbl
	move.l	poolp,a0
	move.l	#NS*SLOT/4-1,d1
.xpc:	clr.l	(a0)+
	subq.l	#1,d1
	bpl.s	.xpc
	move.w	#1,nbob
	clr.w	frozen
	clr.w	tbase
	clr.l	bcnts
	rts
	;; the moire: both moire lists' modulos (the ring images' rows: 80 bytes); the pointers and scroll each frame.
	;; The held plane: hb all ones (200 rows of 80 bytes)
.xmo:	move.l	onesp,a0
	move.w	#200*80/4-1,d1
.xon:	move.l	#-1,(a0)+
	dbra	d1,.xon
	lea	ringdat,a0			; the rings into the pool (chip)
	move.l	ringp,a1
	move.l	#RINGS/4-1,d1
.xrc:	move.l	(a0)+,(a1)+
	subq.l	#1,d1
	bpl.s	.xrc
	moveq	#1,d6
.xml:	move.w	d6,d0
	lsl.w	#2,d0
	lea	copms,a0
	move.l	0(a0,d0.w),a0
	move.w	#80-FETCH,@MOD1@(a0)
	move.w	#80-FETCH,@MOD2@(a0)
	dbra	d6,.xml
	rts
'''.replace('@PTR@', str(lay['ptr'])).replace('@MOD1@', str(lay['mod1'])).replace('@MOD2@', str(lay['mod2']))
   .replace('@PALS@', ''.join(('\tmove.w\t#$%04x,%d(a0)\n\tmove.w\t#$%04x,%d(a0)\n' % (w[0], lay['pal'][(i, 0)], w[1], lay['pal'][(i, 1)]))
                               if c.aga else ('\tmove.w\t#$%04x,%d(a0)\n' % (w, lay['pal'][(i, 0)])) for i, w in enumerate(tpal)))
   .replace('@CON1@', str(lay['con1'])).replace('@CLRCOL@', ''.join('\tmove.w\t#0,%d(a1)\n' % p for k in range(1, 5) for p in colpos(c, k))))
    # ---- a frame
    a(r'''
;;; ---- a frame of the effect: drawn into the back buffer, its copper list's values written
do_frame:
	cmp.w	#3,eff
	beq	moire_frame
	cmp.w	#5,eff
	beq	trail_frame
	cmp.w	#6,eff
	beq	sprite_frame
	cmp.w	#1,eff
	blo.s	render
	cmp.w	#2,eff
	bhi.s	render
	bsr	halve				; the mirrors: the shown frame halved
;;; the cube (the mirrors: with the half picture in its faces) drawn in the box
render:	bsr	boxclr
	bra	render2
boxclr:	lea	CUSTOM,a5
	;; the box (rows Y0-Y1, words 5-13, every plane): cleared, or the background put back
	move.l	drawscr,a3
	add.l	#Y0*ROWB+MARG+10,a3
	move.l	hbp,a0
	add.l	#Y0*ROWB+MARG+10,a0
	moveq	#1,d7				; (two blits of 70 rows: the AGA's 8 planes x 140 rows pass the 1024 a blit)
.xbx:	move.w	#USED,d0
	cmp.w	#4,eff
	bne.s	.xcl
	move.w	#USEA+USED+$f0,d0		; D = A
.xcl:	moveq	#0,d1
	move.w	#PW-18,d2
	move.w	#PW-18,d5
	move.w	#(70*NP)<<6|9,d6
	bsr	blit
	add.l	#70*ROWB,a0
	add.l	#70*ROWB,a3
	dbra	d7,.xbx
	rts
render2:
	;; the taken plane cleared (rows Y0-Y1, words 4-13)
	move.l	sop,a3
	add.l	#Y0*40+8,a3
	move.w	#USED,d0
	moveq	#0,d1
	move.w	#20,d5
	move.w	#140<<6|10,d6
	bsr	blit
	;; the faces
	move.w	ft,d0
	and.w	#255,d0
	lsl.w	#7,d0
	lea	framedat,a4
	add.w	d0,a4
	move.w	(a4)+,d7			; (the faces)
	beq.s	.xnf
	clr.w	slot
.xfc:	move.l	a4,frec
	move.w	d7,-(sp)
	bsr	face
	cmp.w	#1,eff
	blo.s	.xnn
	cmp.w	#3,eff
	beq.s	.xnn
	cmp.w	#4,eff
	beq.s	.xnn
	bsr	nest				; (the mirrors, the trail)
.xnn:	move.w	(sp)+,d7
	move.l	frec,a4
	lea	32(a4),a4
	addq.w	#1,slot
	subq.w	#1,d7
	bne.s	.xfc
.xnf:	cmp.w	#4,eff
	bne.s	.xdn
	bsr	after
	bsr	shift_cop
.xdn:	rts

;;; the blitter, every register: d0 BLTCON0, d1 BLTCON1, a0-a3 A B C D, d2-d5 their modulos, d6 BLTSIZE (a5 CUSTOM)
blit:
.xbw:	btst	#6,DMACONR(a5)
	bne.s	.xbw
	move.w	d0,BLTCON0(a5)
	move.w	d1,BLTCON1(a5)
	move.l	#-1,BLTAFWM(a5)
	move.l	a0,BLTAPT(a5)
	move.l	a1,BLTBPT(a5)
	move.l	a2,BLTCPT(a5)
	move.l	a3,BLTDPT(a5)
	move.w	d2,BLTAMOD(a5)
	move.w	d3,BLTBMOD(a5)
	move.w	d4,BLTCMOD(a5)
	move.w	d5,BLTDMOD(a5)
	move.w	d6,BLTSIZE(a5)
	rts
''')
    # ---- a face
    SCRW = '\tmove.l\tdrawscr,a3\n'
    def blitrows(y_var):
        return ''
    a(r'''
;;; ---- a face (frec: j, x0, x1, y0, y1, the 4 corners, dx, dy; slot: its place, its colour 2 + slot)
;;;   1 its mask in sm: the edges by the line mode (a dot a row, XOR; each edge's top pixel left out), the area fill
;;;   2 the pixels another face took left out (so, the taken plane); 3 its left pixels (sl = sm AND NOT sm one right);
;;;   sm = the rest: the inside. 4 the ramp's rows (the CPU) 5 the planes: the inside the ramp's value and the face's
;;;   control; the left pixels palette pixels, colour 2 + slot. 6 the copper: colour 2 + slot down its lines
face:
	lea	CUSTOM,a5
	move.l	frec,a4
	movem.w	6(a4),d0-d1			; y0, y1
	move.w	d0,fy0
	move.w	d1,fy1
	sub.w	d0,d1
	addq.w	#1,d1
	move.w	d1,frows
	lsl.w	#6,d1
	move.w	d1,fsz				; (rows << 6)
	;; 1 the mask: cleared, the edges, the fill
	move.w	fy0,d0
	mulu	#40,d0
	move.l	smp,a3
	add.l	d0,a3
	addq.l	#8,a3
	move.w	#USED,d0
	moveq	#0,d1
	move.w	#20,d5
	move.w	fsz,d6
	or.w	#10,d6
	bsr	blit
.xbw:	btst	#6,DMACONR(a5)
	bne.s	.xbw
	move.l	#-1,BLTAFWM(a5)
	move.w	#40,BLTCMOD(a5)
	move.w	#40,BLTDMOD(a5)
	move.w	#$ffff,BLTBDAT(a5)
	moveq	#0,d7
.xed:	move.l	frec,a4
	move.w	d7,d4
	lsl.w	#2,d4
	movem.w	10(a4,d4.w),d0-d1
	addq.w	#4,d4
	and.w	#15,d4
	movem.w	10(a4,d4.w),d2-d3
	move.w	d7,-(sp)
	move.l	smp,a0
	lea	ytab40,a1
	bsr	edge
	move.w	(sp)+,d7
	addq.w	#1,d7
	cmp.w	#4,d7
	blo.s	.xed
	move.w	fy1,d0				; the fill: from the last row's last word back (descending, inclusive)
	mulu	#40,d0
	move.l	smp,a0
	add.l	d0,a0
	lea	8+18(a0),a0
	move.l	a0,a3
	move.w	#USEA+USED+$f0,d0
	moveq	#$0a,d1
	moveq	#20,d2
	moveq	#20,d5
	move.w	fsz,d6
	or.w	#10,d6
	bsr	blit
	;; 2 sm = sm AND NOT so; so = so OR sm
	move.w	fy0,d0
	mulu	#40,d0
	addq.l	#8,d0
	move.l	d0,frow40			; (y0 * 40 + 8: words 4-13)
	move.l	sop,a0
	add.l	d0,a0
	move.l	smp,a1
	add.l	d0,a1
	move.l	a1,a3
	move.w	#USEA+USEB+USED+@BNA@,d0	; D = B AND NOT A
	moveq	#0,d1
	moveq	#20,d2
	moveq	#20,d3
	moveq	#20,d5
	move.w	fsz,d6
	or.w	#10,d6
	bsr	blit
	move.l	frow40,d0
	move.l	smp,a0
	add.l	d0,a0
	move.l	sop,a2
	add.l	d0,a2
	move.l	a2,a3
	move.w	#USEA+USEC+USED+@AOC@,d0	; D = A OR C
	moveq	#20,d4
	bsr	blit
	;; 3 sl = sm AND NOT (sm one pixel right): A shifted 1 (ascending), B; then sm = sm AND NOT sl
	move.l	frow40,d0
	move.l	smp,a0
	add.l	d0,a0
	move.l	a0,a1
	move.l	slp,a3
	add.l	d0,a3
	move.w	#$1000+USEA+USEB+USED+@BNA@,d0
	bsr	blit
	tst.w	brows
	beq.s	.xb1
	;; (brows: sr = sl OR (sl one right AND sm) OR (sl two right AND sm): the row's three base pixels)
	move.l	frow40,d0
	move.l	slp,a0
	add.l	d0,a0
	move.l	smp,a1
	add.l	d0,a1
	move.l	a0,a2
	move.l	srptr,a3
	add.l	d0,a3
	move.w	#$1000+USEA+USEB+USEC+USED+@COAB@,d0
	moveq	#20,d4
	bsr	blit
	move.l	frow40,d0
	move.l	slp,a0
	add.l	d0,a0
	move.l	smp,a1
	add.l	d0,a1
	move.l	srptr,a2
	add.l	d0,a2
	move.l	a2,a3
	move.w	#$2000+USEA+USEB+USEC+USED+@COAB@,d0
	bsr	blit
	move.l	frow40,d0
	move.l	srptr,a0
	bra.s	.xb2
.xb1:	move.l	frow40,d0
	move.l	slp,a0
.xb2:	add.l	d0,a0
	move.l	smp,a1
	add.l	d0,a1
	move.l	a1,a3
	move.w	#USEA+USEB+USED+@BNA@,d0
	bsr	blit
	;; 4 the ramp: a row a value bit, words 5-13, the face's ramp across x0-x1 (its phase moving)
	bsr	ramp_rows
	;; 5 the planes: rows y0-y1, words 5-13
	move.w	fy0,d0
	mulu	#40,d0
	add.l	#10,d0
	move.l	d0,frow40
	move.w	fy0,d0
	mulu	#ROWB,d0
	add.l	#MARG+10,d0
	add.l	drawscr,d0
	move.l	d0,fscr
	move.w	slot,d0
	addq.w	#2,d0
	move.w	d0,fcol				; the palette pixels' colour
	moveq	#0,d7				; the value bits
.xvb:	lea	dplane,a0
	move.w	d7,d1
	add.w	d1,d1
	move.w	0(a0,d1.w),d1			; (its plane)
	mulu	#PW,d1
	move.l	fscr,a2
	add.l	d1,a2
	move.l	a2,-(sp)
	move.l	smp,a0
	add.l	frow40,a0
	move.l	rampp,a1
	move.w	d7,d1
	mulu	#40,d1
	add.l	d1,a1
	lea	10(a1),a1
	move.l	a2,a3
	move.w	#USEA+USEB+USEC+USED+@SEL@,d0	; D = A ? B : C (the inside: the ramp's bit)
	moveq	#0,d1
	moveq	#22,d2
	move.w	#-18,d3
	move.w	#ROWB-18,d4
	move.w	#ROWB-18,d5
	move.w	fsz,d6
	or.w	#9,d6
	bsr	blit
	move.l	(sp)+,a2
	move.l	slp,a0
	add.l	frow40,a0
	move.l	a2,a3
	move.w	#USEA+USEC+USED+@ANC@,d0	; D = C AND NOT A (the left pixels: the bit clear)
	btst	d7,fcol+1
	beq.s	.xb0
	move.w	#USEA+USEC+USED+@AOC@,d0	; D = A OR C (set)
.xb0:	bsr	blit
	addq.w	#1,d7
	cmp.w	#ND,d7
	blo	.xvb
	;; the control planes: the inside the face's code, the left pixels 00
	move.l	frec,a4
	move.w	(a4),d0
	lea	fctl,a0
	move.w	d0,d1
	add.w	d1,d1
	move.w	0(a0,d1.w),fcode
	moveq	#0,d7
.xcb:	move.l	fscr,a2
	move.w	#@C0P@*PW,d1
	tst.w	d7
	beq.s	.xc0
	move.w	#@C1P@*PW,d1
.xc0:	add.w	d1,a2
	move.l	smp,a0
	add.l	frow40,a0
	move.l	slp,a1
	add.l	frow40,a1
	move.l	a2,a3
	move.w	#USEA+USEB+USEC+USED+@CCLR@,d0	; D = C AND NOT A AND NOT B
	btst	d7,fcode+1
	beq.s	.xc1
	move.w	#USEA+USEB+USEC+USED+@CSET@,d0	; D = A OR (C AND NOT B)
.xc1:	moveq	#0,d1
	moveq	#22,d2
	moveq	#22,d3
	move.w	#ROWB-18,d4
	move.w	#ROWB-18,d5
	move.w	fsz,d6
	or.w	#9,d6
	bsr	blit
	addq.w	#1,d7
	cmp.w	#2,d7
	blo.s	.xcb
	;; 6 the copper: colour 2 + slot on the face's lines - its base for the gradient index (its phase moving), the
	;; ramped component the ramp's start (no seam at the left pixel). brows: the rows' three base pixels instead
	tst.w	brows
	bne	face_rows
	bra	face_cop
'''.replace('@BNA@', '$%02x' % lf(lambda a_, b, c_: b & ~a_ & 1))
   .replace('@AOC@', '$%02x' % lf(lambda a_, b, c_: a_ | c_))
   .replace('@ANC@', '$%02x' % lf(lambda a_, b, c_: c_ & ~a_ & 1))
   .replace('@SEL@', '$%02x' % lf(lambda a_, b, c_: (a_ & b) | (~a_ & 1 & c_)))
   .replace('@CCLR@', '$%02x' % lf(lambda a_, b, c_: c_ & ~a_ & ~b & 1))
   .replace('@CSET@', '$%02x' % lf(lambda a_, b, c_: a_ | (c_ & ~b & 1)))
   .replace('@COAB@', '$%02x' % lf(lambda a_, b, c_: c_ | (a_ & b)))
   .replace('@C0P@', str(c.C0P)).replace('@C1P@', str(c.C1P)))
    # ---- the ramp's rows (the CPU)
    regs = ['d%d' % (2 + k) for k in range(c.ND)]
    px = ''.join('''	move.l	a2,d0
	asr.l	#7,d0
	add.w	a4,d0
	and.w	#255,d0
	move.b	0(a1,d0.w),d1
''' + ''.join('\tlsr.b\t#1,d1\n\taddx.w\t%s,%s\n' % (r, r) for r in regs) + '\tadd.l\ta3,a2\n' for _ in range(16))
    store = ''.join('\tmove.w\t%s,%d(a0)\n' % (r, 40 * k) for k, r in enumerate(regs))
    a((r'''
;;; the ramp's rows: rampp + k * 40, words 5-13 (x 80-223): x's value TRIV[((x - x0) * kx >> 7) + ph], kx = 16384 /
;;; (x1 - x0), ph the face's phase (ft * PHX, + 128 ramped down). Value bit k into row k
ramp_rows:
	move.l	frec,a4
	move.w	(a4),d0				; j
	add.w	d0,d0
	lea	fup,a0
	move.w	0(a0,d0.w),d1			; (0 or 128)
	move.w	ft,d0
	mulu	#@PHX@,d0
	add.w	d1,d0
	and.w	#255,d0
	move.w	d0,fph
	move.w	4(a4),d1
	sub.w	2(a4),d1			; x1 - x0
	bne.s	.xnz
	moveq	#1,d1
.xnz:	move.l	#16384,d0
	divu	d1,d0
	and.l	#$ffff,d0
	move.l	d0,a3				; kx
	moveq	#80,d1
	sub.w	2(a4),d1			; 80 - x0
	muls	d0,d1
	move.l	d1,a2				; the position * kx
	move.w	fph,a4
	lea	triv,a1
	move.l	rampp,a0
	lea	10(a0),a0
	move.w	#9,rcnt
.xrw:
''' + px + store + '''	addq.w	#2,a0
	subq.w	#1,rcnt
	bne	.xrw
	rts
''').replace('@PHX@', str(PHX)))
    # ---- the face's copper
    if c.aga:
        cw = '''	move.l	0(a1,d0.w),d0			; (hi, lo)
	or.l	fxcol,d0
	swap	d0
	move.w	d0,@HI@(a0)
	swap	d0
	move.w	d0,@LO@(a0)
'''
    else:
        cw = '''	move.w	0(a1,d0.w),d0
	or.w	fxcol+2,d0
	move.w	d0,@HI@(a0)
'''
    a((r'''
face_cop:
	move.l	frec,a4
	move.w	(a4),d0				; j: its table
	move.w	d0,d1
	lsl.w	#@GSH@,d1
	ext.l	d1
	lsl.l	#8,d1
	lea	gtabs,a1
	add.l	d1,a1
	add.w	d0,d0
	lea	fxsh,a0
	move.w	0(a0,d0.w),d2			; the ramped component's place (8, 4, 0)
	move.w	fph,d0
	lea	triv,a0
	moveq	#0,d1
	move.b	0(a0,d0.w),d1			; the ramp's start value
@XCOL@	move.w	8(a4),d1
	sub.w	6(a4),d1			; y1 - y0
	bne.s	.xnz
	moveq	#1,d1
.xnz:	move.l	#16384,d0
	divu	d1,d0
	and.l	#$ffff,d0
	move.l	d0,a3				; ky
	move.w	ft,d0
	mulu	#@PHY@,d0
	move.w	d0,a2				; ph2
	move.w	slot,d0				; the entry's colour word: by the slot
	add.w	d0,d0
	lea	slotoff,a0
	move.w	0(a0,d0.w),d4
	move.w	fy0,d0
	mulu	#LE,d0
	add.w	d4,d0
	move.l	drawcop,a0
	add.l	d0,a0
	add.l	#HDRL,a0
	moveq	#0,d3				; (y - y0) * ky
	move.w	frows,d7
	subq.w	#1,d7
.xln:	move.l	d3,d0
	asr.l	#7,d0
	add.w	a2,d0
	and.w	#255,d0
	lsl.w	#@GSH@,d0
''' + cw + '''	add.l	a3,d3
	lea	LE(a0),a0
	dbra	d7,.xln
	rts
''').replace('@GSH@', '2' if c.aga else '1').replace('@PHY@', str(PHY))
   .replace('@HI@', '0').replace('@LO@', '20')
   .replace('@XCOL@', ('''	lsl.w	#2,d1				; (AGA: the 6-bit value, 8-bit)
	move.w	d1,d0
	lsr.w	#4,d0
	lsl.w	d2,d0				; hi
	and.w	#15,d1
	lsl.w	d2,d1				; lo
	swap	d0
	move.w	d1,d0
	move.l	d0,fxcol
''' if c.aga else '''	lsl.w	d2,d1
	move.w	d1,fxcol+2
''')))
    # ---- the line drawer (from BlitBench 2's blt_prep / blt_edge, one plane)
    a(r'''
;;; an edge for the area fill: d0-d3 = xa, ya, xb, yb; a0 the plane (rows of 40), a1 its row table. From the top end,
;;; a dot a row (SING), XOR; the line's first pixel goes to the spare word (BLTDPT), every later one where C read: so
;;; each edge covers the rows below its top to its bottom, and where two edges meet a row gets one dot or none
edge:	cmp.w	d1,d3
	beq	.xno				; (horizontal: no rows)
	bgt.s	.xok
	exg	d0,d2
	exg	d1,d3
.xok:	move.w	d2,d5
	sub.w	d0,d5				; dx
	move.w	d3,d6
	sub.w	d1,d6				; dy
	moveq	#0,d7
	tst.w	d5
	bpl.s	.xxx
	neg.w	d5
	moveq	#4,d7
.xxx:	cmp.w	d6,d5
	blo.s	.xst
	or.w	#$11,d7				; x major: SUD | LINE (down: SUL clear; left: AUL)
	exg	d5,d6
	bra.s	.xoc
.xst:	add.w	d7,d7
	and.w	#8,d7				; y major: left -> SUL
	or.w	#1,d7
.xoc:	move.w	d5,d2
	add.w	d2,d2
	add.w	d2,d2				; 4S
	move.w	d6,d3
	add.w	d3,d3				; 2L
	move.w	d2,a2				; BMOD
	sub.w	d3,d2
	bpl.s	.xps
	or.w	#$40,d7				; SIGN
.xps:	move.w	d2,a3				; the error
	move.w	d5,d2
	sub.w	d6,d2
	add.w	d2,d2
	add.w	d2,d2
	move.w	d2,a4				; AMOD 4(S - L)
	addq.w	#1,d6
	lsl.w	#6,d6
	addq.w	#2,d6				; BLTSIZE
	add.w	d1,d1
	add.w	0(a1,d1.w),a0
	move.w	d0,d1
	lsr.w	#4,d1
	add.w	d1,d1
	add.w	d1,a0
	and.w	#15,d0
	ror.w	#4,d0
	or.w	#$0b4a,d0			; A, C, D; D = A XOR C
	or.w	#2,d7				; SING
	lea	CUSTOM,a5
.xbw:	btst	#6,DMACONR(a5)
	bne.s	.xbw
	move.w	a4,BLTAMOD(a5)
	move.w	a2,BLTBMOD(a5)
	move.w	#40,BLTCMOD(a5)
	move.w	#40,BLTDMOD(a5)
	move.l	#-1,BLTAFWM(a5)
	move.w	#$ffff,BLTBDAT(a5)
	move.w	d0,BLTCON0(a5)
	move.w	d7,BLTCON1(a5)
	move.w	a3,BLTAPTL(a5)
	move.w	#$8000,BLTADAT(a5)
	move.l	a0,BLTCPT(a5)
	move.l	sparep,BLTDPT(a5)
	move.w	d6,BLTSIZE(a5)
.xno:	rts
''')
    # ---- the mirrors: the halving, the nesting
    a(r'''
;;; ---- the mirrors: the shown frame's box (x 96-223, rows 30-168, every 2nd pixel and row: each 2 x 2's top left)
;;;      into hb (x 128-191, rows HY-HY+69), and its mask (any plane set) into sn. The CPU: a byte -> its 4 even
;;;      pixels by a table (evh: in the high nibble, evl: the low)
halve:
	move.l	frontscr,a0
	add.l	#Y0*ROWB+MARG+12,a0
	move.l	#PW,d4
	move.l	#2*ROWB,d5
halve_go:
	move.l	hbp,a1
	add.l	#HY*ROWB+MARG+16,a1
	move.l	snp,a4
	add.l	#HY*40+16,a4
	lea	evh,a2
	lea	evl,a3
	moveq	#0,d0
	move.w	#HH-1,d7
.xrw:	clr.l	(a4)
	clr.l	4(a4)
	move.l	a0,-(sp)
	move.l	a1,-(sp)
	moveq	#NP-1,d6
.xpl:	move.l	a0,a5
	move.l	a1,a6
''' + ''.join('''	move.b	(a5)+,d0
	move.b	0(a2,d0.w),d1
	move.b	(a5)+,d0
	or.b	0(a3,d0.w),d1
	move.b	d1,(a6)+
	or.b	d1,%d(a4)
''' % i for i in range(8)) + '''	add.l	d4,a0
	lea	PW(a1),a1
	dbra	d6,.xpl
	move.l	(sp)+,a1
	move.l	(sp)+,a0
	add.l	d5,a0
	add.l	#ROWB,a1
	lea	40(a4),a4
	dbra	d7,.xrw
	rts

;;; the half picture into the face (rows where it reaches, words 4-13), shifted to the face's centre (dx, dy): sk =
;;; the inside (sm) AND the half's mask; then each plane (the raw mirrors: all; else the value planes) D = sk ? hb : C
nest:	lea	CUSTOM,a5
	move.l	frec,a4
	move.w	28(a4),d1			; dy
	move.w	#HY,d0
	add.w	d1,d0
	cmp.w	fy0,d0
	bge.s	.xr0
	move.w	fy0,d0
.xr0:	move.w	#HY+HH-1,d2
	add.w	d1,d2
	cmp.w	fy1,d2
	ble.s	.xr1
	move.w	fy1,d2
.xr1:	sub.w	d0,d2
	bmi	.xno
	addq.w	#1,d2
	lsl.w	#6,d2
	or.w	#10,d2
	move.w	d2,nsz				; the rows << 6 | 10 words
	move.w	d0,nr0
	sub.w	d1,d0
	move.w	d0,nsr0				; the half's first row
	move.w	26(a4),d0			; dx: the shift, the words back
	move.w	d0,d1
	and.w	#15,d1
	ror.w	#4,d1
	move.w	d1,nsh				; (<< 12)
	asr.w	#4,d0
	moveq	#4,d1
	sub.w	d0,d1
	add.w	d1,d1
	move.w	d1,nsw				; (4 - dx >> 4) * 2: the half's first byte
	;; sk = sm AND (sn shifted)
	move.w	nsr0,d0
	mulu	#40,d0
	add.w	nsw,d0
	move.l	snp,a0
	add.l	d0,a0
	move.w	nr0,d0
	mulu	#40,d0
	addq.l	#8,d0
	move.l	smp,a1
	add.l	d0,a1
	move.l	skp,a3
	add.l	d0,a3
	move.w	nsh,d0
	or.w	#USEA+USEB+USED+@AB@,d0
	moveq	#0,d1
	moveq	#20,d2
	moveq	#20,d3
	moveq	#20,d5
	move.w	nsz,d6
	bsr	blit
	;; the planes
	move.w	nr0,d0
	mulu	#ROWB,d0
	add.l	#MARG+8,d0
	add.l	drawscr,d0
	move.l	d0,nscr
	move.w	nsr0,d0
	mulu	#ROWB,d0
	add.w	nsw,d0
	add.l	#MARG,d0
	add.l	hbp,d0
	move.l	d0,nhb
	lea	nplanes_raw,a4
	cmp.w	#1,eff
	beq.s	.xpr
	lea	nplanes_val,a4
.xpr:	move.w	(a4)+,d7
.xpl:	move.w	(a4)+,d0
	mulu	#PW,d0
	move.l	nhb,a1
	add.l	d0,a1
	move.l	nscr,a2
	add.l	d0,a2
	move.l	a2,a3
	move.w	nr0,d0
	mulu	#40,d0
	addq.l	#8,d0
	move.l	skp,a0
	add.l	d0,a0
	move.w	#USEA+USEB+USEC+USED+@SEL@,d0
	move.w	nsh,d1				; BSH
	moveq	#20,d2
	move.w	#ROWB-20,d3
	move.w	#ROWB-20,d4
	move.w	#ROWB-20,d5
	move.w	nsz,d6
	movem.l	d7/a4,-(sp)
	bsr	blit
	movem.l	(sp)+,d7/a4
	subq.w	#1,d7
	bne.s	.xpl
.xno:	rts
'''.replace('@AB@', '$%02x' % lf(lambda a_, b, c_: a_ & b))
   .replace('@SEL@', '$%02x' % lf(lambda a_, b, c_: (a_ & b) | (~a_ & 1 & c_))))
    # ---- the background effect's extras
    code1 = c.code(0, 1)
    a(r'''
;;; ---- the shift: the pixel after each of the cube's spans a palette pixel again (the background's colour 1 - else
;;;      the cube's colour runs on to the right): sr = (so one right) AND NOT so; then every plane, colour 1's bits
after:	lea	CUSTOM,a5
	move.l	sop,a0
	add.l	#Y0*40+8,a0
	move.l	a0,a1
	move.l	srptr,a3
	add.l	#Y0*40+8,a3
	move.w	#$1000+USEA+USEB+USED+@ANB@,d0	; D = A AND NOT B (A one right)
	moveq	#0,d1
	moveq	#20,d2
	moveq	#20,d3
	moveq	#20,d5
	move.w	#140<<6|10,d6
	bsr	blit
	moveq	#0,d7
.xpl:	move.l	drawscr,a2
	add.l	#Y0*ROWB+MARG+8,a2
	move.w	d7,d0
	mulu	#PW,d0
	add.l	d0,a2
	move.l	a2,a3
	move.l	srptr,a0
	add.l	#Y0*40+8,a0
	move.w	#USEA+USEC+USED+@ANC@,d0
	move.w	#@CODE1@,d1
	btst	d7,d1
	beq.s	.xcl
	move.w	#USEA+USEC+USED+@AOC@,d0
.xcl:	moveq	#0,d1
	moveq	#20,d2
	move.w	#ROWB-20,d4
	move.w	#ROWB-20,d5
	move.w	#140<<6|10,d6
	bsr	blit
	addq.w	#1,d7
	cmp.w	#NP,d7
	blo.s	.xpl
	rts

;;; the shift's copper: each line's BPLCON1 (the odd planes delayed: A * (128 + sin) >> 7, A building up and dying
;;; away) and colour 1 (the background's base, moving down)
shift_cop:
	move.w	ft,d0
	and.w	#127,d0
	lea	ampt,a0
	move.b	0(a0,d0.w),d5
	ext.w	d5				; A
	move.w	ft,d6
	lsl.w	#3,d6				; ft * 8
	move.w	ft,d4
	lsl.w	#2,d4				; ft * 4
	move.l	drawcop,a0
	add.l	#HDRL,a0
	lea	sint,a1
	lea	bgtab,a2
	moveq	#0,d3				; y * 5
	moveq	#0,d2				; y * 164
	move.w	#199,d7
.xln:	move.w	d3,d0
	add.w	d6,d0
	and.w	#255,d0
	move.b	0(a1,d0.w),d0
	ext.w	d0
	add.w	#128,d0
	muls	d5,d0
	asr.l	#7,d0
	move.w	d0,6(a0)			; BPLCON1: PF1H (the odd planes)
	move.w	d2,d0
	lsr.w	#8,d0
	add.w	d4,d0
	and.w	#255,d0
	lsl.w	#@GSH@,d0
@BGW@	addq.w	#5,d3
	add.w	#164,d2
	lea	LE(a0),a0
	dbra	d7,.xln
	rts
'''.replace('@ANB@', '$%02x' % lf(lambda a_, b, c_: a_ & ~b & 1))
   .replace('@ANC@', '$%02x' % lf(lambda a_, b, c_: c_ & ~a_ & 1))
   .replace('@AOC@', '$%02x' % lf(lambda a_, b, c_: a_ | c_))
   .replace('@CODE1@', str(code1)).replace('@GSH@', '2' if c.aga else '1')
   .replace('@BGW@', ('''	move.l	0(a2,d0.w),d0
	move.w	d0,%d(a0)
	swap	d0
	move.w	d0,%d(a0)
''' % (colpos(c, 1)[1], colpos(c, 1)[0])) if c.aga else ('''	move.w	0(a2,d0.w),%d(a0)
''' % colpos(c, 1)[0])))
    # ---- the moire
    S = c.SCROLL; SB = S // 8
    LG = 6 if c.aga else 4
    ptrcode = []
    idx = 0
    for grp, M in (('a', c.AMAP), ('b', c.BMAP)):
        for p, b in sorted(M.items()):
            if b is None:
                ptrcode.append('\tmove.l\tonesp,d0\n')
            else:
                ptrcode.append('\tmove.l\tringp,d0\n\tadd.l\t#%d,d0\n\tadd.l\tm_off%s,d0\n' % (idx * c.RINGB, grp)); idx += 1
            ptrcode.append('\tmove.w\td0,%d(a0)\n\tswap\td0\n\tmove.w\td0,%d(a0)\n' % (lay['ptr'] + 8 * p + 4, lay['ptr'] + 8 * p))
    if c.aga:
        con1 = '''	move.w	m_sa,d0
	move.w	d0,d1
	and.w	#15,d0				; PF1H2-5
	lsr.w	#4,d1
	moveq	#10,d2
	lsl.w	d2,d1				; PF1H6-7: bits 10-11
	or.w	d1,d0
	move.w	m_sb,d1
	move.w	d1,d2
	and.w	#15,d1
	lsl.w	#4,d1				; PF2H2-5: bits 4-7
	or.w	d1,d0
	lsr.w	#4,d2
	moveq	#14,d1
	lsl.w	d1,d2				; PF2H6-7: bits 14-15
	or.w	d2,d0
'''
    else:
        con1 = '''	move.w	m_sb,d0
	lsl.w	#4,d0
	or.w	m_sa,d0
'''
    pals = []
    for i in range(c.NCOL):
        if c.aga: pals.append('\tmove.l\t0(a1,d1.w),d0\n\tmove.w\td0,%d(a0)\n\tswap\td0\n\tmove.w\td0,%d(a0)\n\tadd.w\t#%d,d1\n\tand.w\t#$3fc,d1\n' % (lay['pal'][(i, 1)], lay['pal'][(i, 0)], 4 * (256 // c.NCOL)))
        else: pals.append('\tmove.w\t0(a1,d1.w),%d(a0)\n\tadd.w\t#%d,d1\n\tand.w\t#$1fe,d1\n' % (lay['pal'][(i, 0)], 2 * (256 // c.NCOL)))
    a((r'''
;;; ---- the moire: no drawing - each frame its list's plane pointers (ring set A on the odd planes, B the even, each
;;;      at its window's origin: the block before it and the fine scroll that brings it right), BPLCON1 and the
;;;      palette (its colours turning). Origin x: b = (x + S - 1) / S - 1 the block fetched first, s = (b + 1) * S - x
moire_frame:
	move.w	ft,d0
	mulu	#256,d0
	divu	#120,d0
	and.w	#255,d0				; t
	move.w	d0,d4
	lea	sint,a1
	move.b	0(a1,d4.w),d0			; ax = 160 + (120 * sin t >> 7)
	ext.w	d0
	muls	#120,d0
	asr.l	#7,d0
	add.w	#160,d0
	move.w	d0,d6
	move.w	d4,d1				; ay = 100 + (80 * sin 2t >> 7)
	add.w	d1,d1
	and.w	#255,d1
	move.b	0(a1,d1.w),d0
	ext.w	d0
	muls	#80,d0
	asr.l	#7,d0
	add.w	#100,d0
	move.w	d0,d5
	bsr	m_win
	move.l	d0,m_offa
	move.w	d1,m_sa
	move.w	d4,d1				; bx = 160 + (120 * sin (t + 86) >> 7)
	add.w	#86,d1
	and.w	#255,d1
	move.b	0(a1,d1.w),d0
	ext.w	d0
	muls	#120,d0
	asr.l	#7,d0
	add.w	#160,d0
	move.w	d0,d6
	move.w	d4,d1				; by = 100 + (80 * sin (t + 93) >> 7)
	add.w	#93,d1
	and.w	#255,d1
	move.b	0(a1,d1.w),d0
	ext.w	d0
	muls	#80,d0
	asr.l	#7,d0
	add.w	#100,d0
	move.w	d0,d5
	bsr	m_win
	move.l	d0,m_offb
	move.w	d1,m_sb
	move.l	drawcop,a0
''' + ''.join(ptrcode) + con1 + '''	move.w	d0,@CON1@(a0)
	move.w	ft,d1				; the palette: colour i = PAL[i * 256 / NCOL + ft * 2]
	add.w	d1,d1
	and.w	#255,d1
	lsl.w	#@PSH@,d1
	lea	paltab,a1
''' + ''.join(pals) + '''	rts
;;; d6 = x, d5 = y: d0 = the window's byte offset (y * 80 + b * S / 8), d1 = the scroll s
m_win:	move.w	d6,d0
	add.w	#@S1@,d0
	lsr.w	#@LG@,d0
	subq.w	#1,d0				; b
	move.w	d0,d1
	addq.w	#1,d1
	lsl.w	#@LG@,d1
	sub.w	d6,d1				; s
	mulu	#@SB@,d0
	move.w	d5,d2
	mulu	#80,d2
	add.l	d2,d0
	rts
''').replace('@CON1@', str(lay['con1'])).replace('@PSH@', '2' if c.aga else '1')
   .replace('@S1@', str(S - 1)).replace('@LG@', str(LG)).replace('@SB@', str(SB)))
    planes = ''.join('''	moveq	#0,d0
	lsr.b	#1,d5
	addx.l	d0,d0
	lsr.b	#1,d6
	addx.l	d0,d0
	lsr.b	#1,d7
	addx.l	d0,d0
	ror.l	#3,d0				; (red bit 31, green 30, blue 29)
	lsr.l	d2,d0
	and.l	d4,d0
	move.l	(a1),d1
	or.l	d4,d1
	eor.l	d4,d1
	or.l	d0,d1
	move.l	d1,(a1)
	lea	PW(a1),a1
''' for p in range(c.NP))
    a(SPRASM.replace('@AOB@', '$%02x' % lf(lambda a_, b, c_: a_ | b)))
    a(TRAILASM.replace('@PLANES@', planes).replace('@PHY@', str(PHY)).replace('@AOB@', '$%02x' % lf(lambda a_, b, c_: a_ | b)))
    # ---- the data
    a('\n;;; ---- the tables (gen_ham.py, the same integers as ref.py)\n\t.even')
    a("gfxname:\tdc.b\t'graphics.library',0\n\t.even")
    words('cop_hdr', [w for reg, v in lay['head'] for w in (reg, v)])
    words('cop_lines', [w for y in range(200) for w in entry(c, y)])
    words('cop_palm', [w for reg, v in lay['palm'] for w in (reg, v)])
    words('ytab40', [40 * y for y in range(256)])
    bytes_('triv', [tri(i, c.VMAX) for i in range(256)])
    bytes_('sint', SINT)
    bytes_('ampt', AMPT)
    ev = [sum(((b >> (7 - 2 * i)) & 1) << (3 - i) for i in range(4)) for b in range(256)]
    bytes_('evh', [v << 4 for v in ev]); bytes_('evl', ev)
    a('\t.even')
    words('dplane', c.DPL)
    words('fctl', [CTL[f['x']] for f in FACE])
    words('fup', [0 if f['up'] else 128 for f in FACE])
    words('fxsh', [4 * (2 - f['x']) for f in FACE])
    if c.aga:
        words('slotoff', [colpos(c, 2 + s)[0] for s in range(3)])
        a('gtabs:'); [words(None, [w for hi, lo in gtab(c, j) for w in (hi, lo)]) for j in range(6)]
        words('bgtab', [w for hi, lo in bgtab(c) for w in (hi, lo)])
        words('paltab', [w for hi, lo in paltab(c) for w in (hi, lo)])
    else:
        words('slotoff', [colpos(c, 2 + s)[0] for s in range(3)])
        a('gtabs:'); [words(None, gtab(c, j)) for j in range(6)]
        words('bgtab', bgtab(c)); words('paltab', paltab(c))
    words('nplanes_raw', [c.NP] + list(range(c.NP)))
    words('nplanes_val', [c.ND] + c.DPL)
    row = bgrow(c); rowb = bytearray(c.ROWB)
    for p in range(c.NP):
        for x in range(320):
            if row[x] >> p & 1: rowb[p * c.PW + c.MARG + x // 8] |= 0x80 >> (x & 7)
    bytes_('bgrowdat', list(rowb))
    a('gcompt:')
    for j in range(6): bytes_(None, [v for comp in gcomp(c, j) for v in comp + [0]])
    bytes_('codr', [c.code(2, v) for v in range(1 << c.ND)])
    bytes_('codg', [c.code(3, v) for v in range(1 << c.ND)])
    bytes_('codb', [c.code(1, v) for v in range(1 << c.ND)])
    bytes_('lz8', [8] + [8 - v.bit_length() for v in range(1, 256)])
    a('\t.even')
    words('fxi', [f['x'] for f in FACE])
    a('marks:')
    for n in range(max(MAXB, smaxb(c)) + 1): bytes_(None, list(mark_row(c, n)))
    a('\t.even\nframedat:')
    for fr in FRAMES:
        rec = [len(fr)]
        for (j, x0, x1, y0, y1, poly, dx, dy) in fr: rec += [j, x0, x1, y0, y1] + [v for p in poly for v in p] + [dx, dy, 0]
        rec += [0] * (64 - len(rec))
        words(None, rec)
    # (the variables)
    for nm, n in (('gfxbase', 4), ('mem', 4), ('oldview', 4), ('oldint', 2), ('olddma', 2), ('eff', 2), ('ft', 2),
                  ('buf', 2), ('moire', 2), ('drawscr', 4), ('frontscr', 4), ('drawcop', 4), ('copa', 4), ('scrs', 8),
                  ('copls', 8), ('copms', 8), ('hbp', 4), ('smp', 4), ('sop', 4), ('slp', 4), ('skp', 4), ('srptr', 4),
                  ('snp', 4), ('rampp', 4), ('onesp', 4), ('sparep', 4), ('ringp', 4), ('slot', 2), ('frec', 4),
                  ('fy0', 2), ('fy1', 2), ('frows', 2), ('fsz', 2), ('frow40', 4), ('fscr', 4), ('fcol', 2),
                  ('fcode', 2), ('fph', 2), ('fxcol', 4), ('rcnt', 2), ('nsz', 2), ('nr0', 2), ('nsr0', 2),
                  ('nsh', 2), ('nsw', 2), ('nscr', 4), ('nhb', 4), ('m_offa', 4), ('m_offb', 4), ('m_sa', 2),
                  ('m_sb', 2), ('poolp', 4), ('nbob', 2), ('frozen', 2), ('vbs', 2), ('tbase', 2), ('bcnts', 4),
                  ('brects', 2 * nslots(c) * 8), ('brows', 2), ('tslot', 4), ('gcp', 4), ('fxc', 2), ('fxv', 2),
                  ('rgb3', 4), ('rsl', 4), ('rsr', 4), ('rscr', 4), ('t2', 2),
                  ('srectl', 2 * smaxb(c) * 8)):
        a('\t.even\n%s:\tdcb.b\t%d,0' % (nm, n))
    # the rings: a hunk of their own, chip memory (8-byte aligned: a hunk's data starts so)
    a('\t.even\nhk_1_any:\nringdat:')                # (the rings: any memory - copied into the chip pool for the moire)
    for p, data in RP:
        if data is None: continue
        bytes_(None, list(data), 64)
    return '\n'.join(L) + '\n', MEMSIZE, lay



TRAILASM = r'''
;;; ---- the trail: the mirror cube rendered (each face row's first three pixels its base colour, by modify - so a copy
;;;      is right anywhere), kept (a slot: the box's rows and words 5-13, the mask - the cube and the pixel after each
;;;      row, black - then the planes), and the kept ones redrawn, oldest first, each where it was on the path. One more
;;;      each frame until the frame takes longer than the first frames did, then one fewer for good
trail_frame:
	cmp.w	#12,ft
	bhs.s	.xa1
	move.w	#1,nbob
	cmp.w	#4,ft
	blo.s	.xa2
	move.w	vbs,d0
	cmp.w	tbase,d0
	bls.s	.xa2
	move.w	d0,tbase
	bra.s	.xa2
.xa1:	tst.w	frozen
	bne.s	.xa2
	move.w	vbs,d0
	cmp.w	tbase,d0
	bls.s	.xup
	cmp.w	#1,nbob
	bls.s	.xfz
	subq.w	#1,nbob
.xfz:	move.w	#1,frozen
	bra.s	.xa2
.xup:	cmp.w	#NS,nbob
	bhs.s	.xa2
	addq.w	#1,nbob
.xa2:	lea	CUSTOM,a5			; last time's copies in this buffer: cleared
	bsr	trects
	move.w	buf,d0
	add.w	d0,d0
	lea	bcnts,a0
	move.w	0(a0,d0.w),d7
	beq.s	.xnc
.xcl:	move.l	(a4)+,a3			; (its first word, its words: the cube's rows only)
	move.w	(a4)+,d6
	addq.l	#2,a4
	move.w	#PW,d5
	sub.w	d6,d5
	sub.w	d6,d5
	or.w	#((TCY1-TCY0+1)*NP)<<6,d6
	move.w	#USED,d0
	moveq	#0,d1
	bsr	blit
	subq.w	#1,d7
	bne.s	.xcl
.xnc:	move.w	ft,d0				; the last render halved, from its slot
	subq.w	#1,d0
	bsr	slotof
	add.l	#TRH*20+2,a0			; (its planes, from x 96)
	moveq	#20,d4
	move.l	#2*NP*20,d5
	bsr	halve_go
	bsr	render
	move.w	ft,d0				; kept: the planes (words 5-13 into the slot's 10), then the mask
	bsr	slotof
	move.l	a0,tslot
	lea	CUSTOM,a5
	move.l	a0,a3
	add.l	#TRH*20,a3
	move.l	drawscr,a0
	add.l	#Y0*ROWB+MARG+10,a0
	moveq	#1,d7
.xkp:	move.w	#USEA+USED+$f0,d0
	moveq	#0,d1
	move.w	#PW-18,d2
	moveq	#2,d5
	move.w	#(70*NP)<<6|9,d6
	bsr	blit
	add.l	#70*ROWB,a0
	add.l	#70*NP*20,a3
	dbra	d7,.xkp
	move.l	sop,a0				; the mask: the cube and the pixel after each row (so OR so one right)
	add.l	#Y0*40+10,a0
	move.l	a0,a1
	move.l	tslot,a3
	move.w	#$1000+USEA+USEB+USED+@AOB@,d0
	moveq	#0,d1
	moveq	#22,d2
	moveq	#22,d3
	moveq	#2,d5
	move.w	#TRH<<6|9,d6
	bsr	blit
	bsr	boxclr				; the render's box cleared
	move.w	nbob,d0				; the count: rows 1-3
	mulu	#ROWB,d0
	lea	marks,a0
	add.l	d0,a0
	move.l	drawscr,a1
	lea	ROWB(a1),a1
	moveq	#2,d2
.xmr:	move.l	a0,a2
	move.w	#ROWB/2-1,d1
.xmw:	move.w	(a2)+,(a1)+
	dbra	d1,.xmw
	dbra	d2,.xmr
	bsr	trects				; the copies, oldest first: a cookie a plane
	move.w	nbob,d7
	subq.w	#1,d7
.xbb:	move.w	ft,d0
	sub.w	d7,d0				; t = ft - k
	move.w	d0,-(sp)
	bsr	slotof
	move.l	a0,tslot
	addq.l	#2,sp
	move.w	d7,d0				; its place: the path (an ellipse) at p = ft - TRSP k
	mulu	#TRSP,d0
	neg.w	d0
	add.w	ft,d0
	lsl.w	#2,d0
	and.w	#255,d0
	move.w	d0,d1
	lea	sint,a0
	move.w	ft,d2				; the ellipse's size for this copy: r = 160 + (96 * sin(ft * 3 + k * 32) >> 7)
	mulu	#3,d2
	move.w	d7,d3
	lsl.w	#5,d3
	add.w	d3,d2
	and.w	#255,d2
	move.b	0(a0,d2.w),d2
	ext.w	d2
	muls	#96,d2
	asr.l	#7,d2
	add.w	#160,d2
	move.b	0(a0,d0.w),d0			; x = 79 + ((103 * sin(p * 4) >> 7) * r >> 8)
	ext.w	d0
	muls	#103,d0
	asr.l	#7,d0
	muls	d2,d0
	asr.l	#8,d0
	add.w	#79,d0
	move.w	d0,d4
	add.w	#64,d1				; y = 37 + ((37 * sin(p * 4 + 64) >> 7) * r >> 8)
	and.w	#255,d1
	move.b	0(a0,d1.w),d0
	ext.w	d0
	muls	#37,d0
	asr.l	#7,d0
	muls	d2,d0
	asr.l	#8,d0
	add.w	#37,d0
	move.w	d0,d5				; (y)
	move.w	d4,d1				; the clear: (x + 24) >> 4, its words, from row y + 15
	add.w	#TCX0,d1
	asr.w	#4,d1
	moveq	#20,d2
	sub.w	d1,d2
	cmp.w	#9,d2
	bls.s	.xw9
	moveq	#9,d2
.xw9:	add.w	d1,d1
	move.w	d5,d0
	add.w	#TCY0,d0
	mulu	#ROWB,d0
	add.w	d1,d0
	add.l	#MARG,d0
	add.l	drawscr,d0
	move.l	d0,(a4)+
	move.w	d2,(a4)+
	addq.l	#2,a4
	move.w	d5,d0				; the copy: its word 0 at (x >> 4) * 2 (x may be below 0: a cookie writes
	mulu	#ROWB,d0			; back what it read where the mask is clear)
	move.w	d4,d1
	asr.w	#4,d1
	add.w	d1,d1
	ext.l	d1
	add.l	d1,d0
	add.l	#MARG,d0
	add.l	drawscr,d0
	move.l	d0,a3
	and.w	#15,d4
	ror.w	#4,d4
	moveq	#0,d3
.xpl:	move.l	tslot,a0			; A: the mask
	move.l	a0,a1
	add.l	#TRH*20,a1
	move.w	d3,d0
	mulu	#20,d0
	add.l	d0,a1				; B: this plane's rows
	move.w	d3,d0
	mulu	#PW,d0
	move.l	a3,a2
	add.l	d0,a2
	movem.l	d3-d4/d7/a2-a4,-(sp)
	move.l	a2,a3
	move.w	d4,d0
	or.w	#USEA+USEB+USEC+USED+$ca,d0	; D = A ? B : C
	move.w	d4,d1
	moveq	#0,d2
	move.w	#NP*20-20,d3
	move.w	#ROWB-20,d4
	move.w	#ROWB-20,d5
	move.w	#TRH<<6|10,d6
	bsr	blit
	movem.l	(sp)+,d3-d4/d7/a2-a4
	addq.w	#1,d3
	cmp.w	#NP,d3
	blo.s	.xpl
	dbra	d7,.xbb
	move.w	buf,d0
	add.w	d0,d0
	lea	bcnts,a0
	move.w	nbob,0(a0,d0.w)
	rts
;;; a4 = this buffer's list of copies (their screen addresses)
trects:	move.w	buf,d0
	mulu	#NS*8,d0
	lea	brects,a4
	add.l	d0,a4
	rts
;;; d0 = a frame (may be -1): a0 = its slot
slotof:	ext.l	d0
	add.l	#NS*1000,d0
	divu	#NS,d0
	swap	d0
	mulu	#SLOT,d0
	add.l	poolp,d0
	move.l	d0,a0
	rts

;;; ---- brows: each row's first three pixels (sl the first, sr all three) its base colour - modify red, green, blue
;;;      (the face's gradient index, its ramped component the ramp's start). The CPU: the first set bit of sl's row,
;;;      then a long a plane (the three pixels' bits, shifted to x, under sr's)
face_rows:
	move.l	frec,a4
	move.w	(a4),d0				; j
	move.w	d0,d1
	ext.l	d1
	moveq	#10,d2
	lsl.l	d2,d1				; j * 1024
	lea	gcompt,a1
	add.l	d1,a1
	move.l	a1,gcp
	add.w	d0,d0
	lea	fxi,a0
	move.w	0(a0,d0.w),fxc			; the ramped component
	move.w	fph,d0
	lea	triv,a0
	move.b	0(a0,d0.w),fxv			; its value at the left
	move.w	8(a4),d1
	sub.w	6(a4),d1
	bne.s	.xnz
	moveq	#1,d1
.xnz:	move.l	#16384,d0
	divu	d1,d0
	and.l	#$ffff,d0
	move.l	d0,a3				; ky
	move.w	ft,d0
	mulu	#@PHY@,d0
	move.w	d0,a2				; ph2
	move.w	fy0,d0
	mulu	#40,d0
	move.l	slp,a0
	add.l	d0,a0
	move.l	a0,rsl				; sl's row
	move.l	srptr,a0
	add.l	d0,a0
	move.l	a0,rsr				; sr's row
	move.w	fy0,d0
	mulu	#ROWB,d0
	add.l	#MARG,d0
	add.l	drawscr,d0
	move.l	d0,rscr				; the screen's row (plane 0)
	move.w	frows,rcnt
	moveq	#0,d3				; (y - y0) * ky
.xrw:	move.l	d3,d0				; the row's three codes
	asr.l	#7,d0
	add.w	a2,d0
	and.w	#255,d0
	lsl.w	#2,d0
	move.l	gcp,a1
	add.w	d0,a1
	lea	rgb3,a0
	move.b	(a1)+,(a0)
	move.b	(a1)+,1(a0)
	move.b	(a1)+,2(a0)
	move.w	fxc,d0
	move.b	fxv,0(a0,d0.w)
	moveq	#0,d0
	move.b	(a0),d0
	lea	codr,a1
	move.b	0(a1,d0.w),d5
	move.b	1(a0),d0
	lea	codg,a1
	move.b	0(a1,d0.w),d6
	move.b	2(a0),d0
	lea	codb,a1
	move.b	0(a1,d0.w),d7
	move.l	rsl,a1				; the first pixel: words 4-13
	addq.l	#8,a1
	moveq	#9,d1
	moveq	#4,d4
.xsc:	move.w	(a1)+,d0
	bne.s	.xfd
	addq.w	#1,d4
	dbra	d1,.xsc
	bra	.xnx
.xfd:	lea	lz8,a1
	move.w	d0,d1
	lsr.w	#8,d1
	beq.s	.xlo
	moveq	#0,d2
	move.b	0(a1,d1.w),d2
	bra.s	.xlz
.xlo:	and.w	#255,d0
	moveq	#8,d2
	add.b	0(a1,d0.w),d2			; d2: the shift (x AND 15)
.xlz:	move.w	d4,d1
	add.w	d1,d1				; the byte (x >> 4) * 2
	move.l	rsr,a1
	move.l	0(a1,d1.w),d4
	move.l	#$e0000000,d0
	lsr.l	d2,d0
	and.l	d0,d4				; the three pixels where sr has them
	beq	.xnx
	move.l	rscr,a1
	add.w	d1,a1
@PLANES@.xnx:	add.l	a3,d3
	add.l	#40,rsl
	add.l	#40,rsr
	add.l	#ROWB,rscr
	subq.w	#1,rcnt
	bne	.xrw
	rts
'''

SPRASM = r'''
;;; ---- the sprites: first the mirror cube rendered (as the trail's, each face row's base by modify) and every
;;;      SSTR-th frame kept in the pool as a sprite (rows 45-155, words 6-13 + a zero word: the mask - the cube and
;;;      the pixel after each row - then the planes); then those frames, bouncing back and forth, bobbed on the
;;;      trail's breathing ellipse: one more each frame until a frame takes longer than the first did
sprite_frame:
	cmp.w	#SP2,ft
	bhs	.xsp
	bsr	halve				; rendering: the shown frame halved, the cube rendered
	bsr	render
	move.w	ft,d0				; kept? (from SWARM, every SSTR-th)
	sub.w	#SWARM,d0
	bmi	.xmk
	ext.l	d0
	divu	#SSTR,d0
	swap	d0
	tst.w	d0
	bne	.xmk
	swap	d0
	mulu	#SFB,d0
	add.l	poolp,d0
	move.l	d0,tslot
	lea	CUSTOM,a5
	move.l	d0,a3				; the planes: rows 45-155, words 6-13
	add.l	#SRH*SWW*2,a3
	move.l	drawscr,a0
	add.l	#SR0*ROWB+MARG+12,a0
	move.w	#USEA+USED+$f0,d0
	moveq	#0,d1
	move.w	#PW-16,d2
	moveq	#2,d5
	move.w	#(SRH*NP)<<6|8,d6
	bsr	blit
	move.l	sop,a0				; the mask: so OR so one right
	add.l	#SR0*40+12,a0
	move.l	a0,a1
	move.l	tslot,a3
	move.w	#$1000+USEA+USEB+USED+@AOB@,d0
	moveq	#0,d1
	moveq	#24,d2
	moveq	#24,d3
	moveq	#2,d5
	move.w	#SRH<<6|8,d6
	bsr	blit
.xmk:	move.w	ft,d0				; the count: the frames kept
	sub.w	#SWARM,d0
	bpl.s	.xm1
	moveq	#0,d0
	bra.s	.xm2
.xm1:	ext.l	d0
	divu	#SSTR,d0
	addq.w	#1,d0
	cmp.w	#SNF,d0
	bls.s	.xm2
	move.w	#SNF,d0
.xm2:	bra	smarks
	;; the sprites
.xsp:	move.w	ft,d6
	sub.w	#SP2,d6				; t2
	cmp.w	#12,d6
	bhs.s	.xa1
	move.w	#1,nbob
	cmp.w	#4,d6
	blo.s	.xa2
	move.w	vbs,d0
	cmp.w	tbase,d0
	bls.s	.xa2
	move.w	d0,tbase
	bra.s	.xa2
.xa1:	tst.w	frozen
	bne.s	.xa2
	move.w	vbs,d0
	cmp.w	tbase,d0
	bls.s	.xup
	cmp.w	#1,nbob
	bls.s	.xfz
	subq.w	#1,nbob
.xfz:	move.w	#1,frozen
	bra.s	.xa2
.xup:	cmp.w	#SMAXB,nbob
	bhs.s	.xa2
	addq.w	#1,nbob
.xa2:	move.w	d6,t2
	cmp.w	#2,d6				; (the first two: the render's box cleared in both buffers)
	bhs.s	.xnb
	bsr	boxclr
.xnb:	lea	CUSTOM,a5			; last time's in this buffer: cleared
	bsr	srects
	move.w	buf,d0
	add.w	d0,d0
	lea	bcnts,a0
	move.w	0(a0,d0.w),d7
	beq.s	.xnc
.xcl:	move.l	(a4)+,a3
	move.w	(a4)+,d6
	addq.l	#2,a4
	move.w	#PW,d5
	sub.w	d6,d5
	sub.w	d6,d5
	or.w	#(SRH*NP)<<6,d6
	move.w	#USED,d0
	moveq	#0,d1
	bsr	blit
	subq.w	#1,d7
	bne.s	.xcl
.xnc:	bsr	srects				; the sprites, last first: a cookie a plane
	move.w	nbob,d7
	subq.w	#1,d7
.xbb:	move.w	d7,d0				; its frame: bouncing, at t2 + k * SPH
	mulu	#SPH,d0
	add.w	t2,d0
	ext.l	d0
	divu	#2*SNF-2,d0
	swap	d0
	cmp.w	#SNF,d0
	blo.s	.xpp
	neg.w	d0
	add.w	#2*SNF-2,d0
.xpp:	mulu	#SFB,d0
	add.l	poolp,d0
	move.l	d0,tslot
	move.w	d7,d0				; its place: the trail's path at p = t2 - SPACE k, its own breath
	mulu	#SPACE,d0
	neg.w	d0
	add.w	t2,d0
	lsl.w	#2,d0
	and.w	#255,d0
	move.w	d0,d1
	lea	sint,a0
	move.w	t2,d2
	mulu	#3,d2
	move.w	d7,d3
	lsl.w	#5,d3
	add.w	d3,d2
	and.w	#255,d2
	move.b	0(a0,d2.w),d2
	ext.w	d2
	muls	#96,d2
	asr.l	#7,d2
	add.w	#160,d2
	move.b	0(a0,d0.w),d0
	ext.w	d0
	muls	#103,d0
	asr.l	#7,d0
	muls	d2,d0
	asr.l	#8,d0
	add.w	#79+16,d0
	move.w	d0,d4				; x
	add.w	#64,d1
	and.w	#255,d1
	move.b	0(a0,d1.w),d0
	ext.w	d0
	muls	#37,d0
	asr.l	#7,d0
	muls	d2,d0
	asr.l	#8,d0
	add.w	#37+15,d0
	move.w	d0,d5				; y
	move.w	d4,d1				; the clear: (x + 8) >> 4, its words
	add.w	#SCX0,d1
	asr.w	#4,d1
	moveq	#20,d2
	sub.w	d1,d2
	cmp.w	#SWW,d2
	bls.s	.xw9
	moveq	#SWW,d2
.xw9:	add.w	d1,d1
	move.w	d5,d0
	mulu	#ROWB,d0
	ext.l	d1
	add.l	d1,d0
	add.l	#MARG,d0
	add.l	drawscr,d0
	move.l	d0,(a4)+
	move.w	d2,(a4)+
	addq.l	#2,a4
	move.w	d5,d0
	mulu	#ROWB,d0
	move.w	d4,d1
	asr.w	#4,d1
	add.w	d1,d1
	ext.l	d1
	add.l	d1,d0
	add.l	#MARG,d0
	add.l	drawscr,d0
	move.l	d0,a3
	and.w	#15,d4
	ror.w	#4,d4
	moveq	#0,d3
.xpl:	move.l	tslot,a0
	move.l	a0,a1
	add.l	#SRH*SWW*2,a1
	move.w	d3,d0
	mulu	#SWW*2,d0
	add.l	d0,a1
	move.w	d3,d0
	mulu	#PW,d0
	move.l	a3,a2
	add.l	d0,a2
	movem.l	d3-d4/d7/a2-a4,-(sp)
	move.l	a2,a3
	move.w	d4,d0
	or.w	#USEA+USEB+USEC+USED+$ca,d0
	move.w	d4,d1
	moveq	#0,d2
	move.w	#NP*SWB-SWB,d3
	move.w	#ROWB-SWB,d4
	move.w	#ROWB-SWB,d5
	move.w	#SRH<<6|SWW,d6
	bsr	blit
	movem.l	(sp)+,d3-d4/d7/a2-a4
	addq.w	#1,d3
	cmp.w	#NP,d3
	blo.s	.xpl
	dbra	d7,.xbb
	move.w	buf,d0
	add.w	d0,d0
	lea	bcnts,a0
	move.w	nbob,0(a0,d0.w)
	move.w	nbob,d0
;;; d0 = the count: the white squares, rows 1-3
smarks:	mulu	#ROWB,d0
	lea	marks,a0
	add.l	d0,a0
	move.l	drawscr,a1
	lea	ROWB(a1),a1
	moveq	#2,d2
.xmr:	move.l	a0,a2
	move.w	#ROWB/2-1,d1
.xmw:	move.w	(a2)+,(a1)+
	dbra	d1,.xmw
	dbra	d2,.xmr
	rts
srects:	move.w	buf,d0
	mulu	#SMAXB*8,d0
	lea	srectl,a4
	add.l	d0,a4
	rts
'''

if __name__ == '__main__':
    aga = len(sys.argv) > 1 and sys.argv[1] == 'aga'
    src, ms, lay = source(Cfg(aga))
    open(os.path.join(here, 'ham8.s' if aga else 'ham6.s'), 'w').write(src)
    print('memory', ms)
