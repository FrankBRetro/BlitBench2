"""BlitBench 2 for the Amiga (A500, OCS), for a head-to-head with the STE. Generated: ami.s.
The lines - the same motion as BlitBench 2 on the ST (the same presets, sine table, ring of ends, TOP, the colours
by age), every line erased and drawn each frame, by the 68000 (Bresenham into the 4 bitplanes) or by the blitter's
line mode (a blit a plane), synced to the VBL and free-running, measured the ST's way (4 frames to settle, then
5 s: 250 VBLs at 50 Hz). An AmigaDOS program: it takes the machine over while it measures, gives it back, writes
BLTBNCH2.TXT next to itself and prints the figures. (C) 2026 Francis C Bullen"""
import math, os, sys
import gen_ami3d
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gen_live

L = []
def a(s=''): L.append(s)
def words(name, vals, per=16):
    a('%s:' % name)
    for i in range(0, len(vals), per): a('\tdc.w\t' + ','.join('$%04x' % (v & 0xffff) for v in vals[i:i + per]))
def bytes_(name, vals, per=32):
    a('%s:' % name)
    for i in range(0, len(vals), per): a('\tdc.b\t' + ','.join('%d' % (v & 0xff) for v in vals[i:i + per]))
    a('\t.even')

# ---- the ST's tables (gen.py), unchanged, so both draw exactly the same lines
PRESETS = [(3, 5, 0, 64, 4, 7, 32, 96), (2, 3, 16, 0, 5, 4, 80, 40), (7, 5, 0, 32, 3, 4, 64, 0),
           (1, 2, 0, 64, 2, 1, 128, 64), (6, 4, 8, 0, 4, 6, 72, 24), (5, 7, 0, 100, 7, 3, 40, 10),
           (2, 6, 0, 0, 6, 2, 128, 64), (4, 5, 32, 48, 5, 4, 0, 80)]
def ste4(v): return ((v >> 1) | ((v & 1) << 3)) & 15
pal = []
for h in range(96):
    ang = h / 96.0 * 6.0
    sec = int(ang) % 6; fr = ang - int(ang)
    r, g, b = [(1, fr, 0), (1 - fr, 1, 0), (0, 1, fr), (0, 1 - fr, 1), (fr, 0, 1), (1, 0, 1 - fr)][sec]
    row = []
    for k in range(14):
        br = 1.0 - k / 13.0 * 0.85
        wh = max(0.0, 0.35 - k * 0.07)
        cr, cg, cb = [min(1.0, (c + (1 - c) * wh) * br) for c in (r, g, b)]
        row.append((round(cr * 15) << 8) | (round(cg * 15) << 4) | round(cb * 15))   # (the Amiga: 4 bits a gun)
    pal.append(row)
TOP = 22
MAXN = 255
PB = 40                           # interleaved bitplanes: a row is the 4 planes' 40 bytes, one after another
ROW = 160                         # (like the ST's 160 bytes a row: one blit can cover all 4 planes of a box)
SCR = 200 * ROW
COPL = 256 if os.environ.get('NOFX', '') not in ('', '0') else 6492   # a copper list's bytes (the effects' rasters: a WAIT and 15 moves every 2 lines)

# ---- what is measured: the ST's configurations (gen_report.CFG) less smudge, which the Amiga has not got
CFG = []                                                 # (scene, method: 0 CPU / 1 blitter, lines, fill)
for n in (40, 160, 255):
    for m in range(2): CFG.append((0, m, n, 0))
for f in range(7):
    for m in range(2): CFG.append((1, m, 40, f))        # the cube: each fill, its edges by each method
for f in range(4): CFG.append((2, 0, 40, f))             # the torus
for f in range(4): CFG.append((3, 0, 40, f))             # the road
for f in range(4):                                       # the big cube and torus (near full screen): the fill's high byte
    for m in range(2): CFG.append((1, m, 40, f | 0x100))
for f in range(4): CFG.append((2, 0, 40, f | 0x100))
# live (no precalculation: the 68000's maths every frame - the fill's high byte 2): the cube with the blitter's edges
for f in range(7): CFG.append((1, 1, 40, f | 0x200))
for f in range(4): CFG.append((2, 0, 40, f | 0x200))
for f in range(4): CFG.append((1, 1, 40, f | 0x300))
for f in range(4): CFG.append((2, 0, 40, f | 0x300))
for f in range(4): CFG.append((3, 0, 40, f | 0x200))     # the road
# the patterns (7 CPU, 8 blitter spans, 9 the Amiga's mask and area fill): the cube (each edge method), torus, road, big
for f in (7, 8, 9):
    for m in range(2): CFG.append((1, m, 40, f))
for f in (7, 8, 9): CFG.append((2, 0, 40, f))
for f in (7, 8, 9): CFG.append((3, 0, 40, f))
for f in (7, 8, 9):
    for m in range(2): CFG.append((1, m, 40, f | 0x100))
for f in (7, 8, 9): CFG.append((2, 0, 40, f | 0x100))
# the same with a 6-plane (extra half-brite) display: planes 5 and 6 blank, the drawing still 4 planes - what the
# extra bitplane DMA costs the CPU and the blitter (fill high byte 4)
for n in (40, 160, 255):
    for m in range(2): CFG.append((0, m, n, 0x400))
for f in range(4):
    for m in range(2): CFG.append((1, m, 40, f | 0x400))
for f in range(4): CFG.append((2, 0, 40, f | 0x400))
for f in range(4): CFG.append((3, 0, 40, f | 0x400))
for f in range(4): CFG.append((1, 1, 40, f | 0x500))
for f in range(4): CFG.append((2, 0, 40, f | 0x500))
# the blitter's fills again with the blitter nasty (BLTPRI): a waiting 68000 no longer gets every 4th cycle (fill high
# byte 8) - nice (the default, every other test) against nasty, with the code in chip / slow and in fast RAM
# flip, zoom, rotate (../gen_img.py): the CPU's (the A500's blitter has no table lookup like the STE's smudge)
for f in (0, 2, 3, 4, 5, 6, 7, 8): CFG.append((5, 0, 40, f))   # (3, 7: zoom, shrink by the blitter; 5: rotate - the HRM's RotateBits)
# the full-screen fill (../gen_fill.py): the spans, the patterns, the blocks (10, 11: a blit a plane; 12, 13: split)
for f in (0, 1, 7, 8, 10, 11, 12, 13): CFG.append((4, 0, 40, f))
for n in (40, 160, 255): CFG.append((0, 1, n, 0x800))
for f in (1, 3, 8, 9): CFG.append((1, 1, 40, f | 0x800))
for f in (1, 3, 8, 9): CFG.append((2, 0, 40, f | 0x800))
for f in (1, 3, 8, 9): CFG.append((3, 0, 40, f | 0x800))
for f in (1, 3): CFG.append((1, 1, 40, f | 0x900))
for f in (1, 3): CFG.append((2, 0, 40, f | 0x900))
# the shaded fills (the ST's 10-25, here 14-29): each look by the CPU, the a-level-a-row ones also by the blitter
import gen_shade
for sc in (1, 2):
    for k, lk in enumerate(gen_shade.LOOKS):
        CFG.append((sc, 0, 40, 14 + 2 * k))
        if lk in ('1y', 'cy', 'ry'): CFG.append((sc, 0, 40, 15 + 2 * k))
# FXLAB's effects (scene 6): each by the blitter, then the CPU (the fill: k, or NB + k); FXONLY=1: only these
import gen_amifx
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import cubebob                                      # CUBEBOB (FXLAB/cubebob): run first by BLTBNCH2
_C = cubebob.data()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); from version import VERSION, DATE
CBMAIN = False                                      # (CUBEBOB in this program: no - the A500's chip RAM can't hold both in the
                                                    # chip run; BLTBNCHC (gen_cbami.py) runs it first, on its own)
CBN = ['CUBEBOB %d %s' % (fx, k.upper()) for fx, k in _C.SCREENS]; NCB = len(CBN)
FXONLY = os.environ.get('FXONLY', '') not in ('', '0')   # the effects' program (BLTBNCHF): only FXLAB's effects
NOFX = os.environ.get('NOFX', '') not in ('', '0')       # the main program (BLTBNCH2): no effects (BLTBNCHF has them)
for r in (0, 2 * gen_amifx.NB) if not NOFX else ():                     # (without, then with the rasters: the copper)
    for k in gen_amifx.EFFECTS:
        CFG.append((6, 1, 40, k + r)); CFG.append((6, 0, 40, k + gen_amifx.NB + r))
if FXONLY: CFG = [c for c in CFG if c[0] == 6]
METHN = ['CPU', 'BLITTER']
# the fills: 0 span by the CPU, 1 span by the blitter (a blit a span, all 4 planes), 2 XOR by the CPU (the ST's:
# an edge pixel a column, each row XORed into the next), 3 the blitter's own: its line mode (one dot a row, XOR)
# for the edges, then its area fill mode; the cube's stencils (each face a window onto its own image): 4 the CPU, 5 the
# blitter by spans (the same as the STE's), 6 the blitter's own (the face's mask by its line mode and area fill)
NC = len(CFG)
WARM, MEASV = 4, 250

a(';;; BlitBench 2 - generated by gen_ami.py: edit that, not this. (C) 2026 Francis C Bullen')
a('\t.68000')
a('''
CUSTOM		equ	$dff000
DMACONR		equ	$002
VPOSR		equ	$004
INTENAR		equ	$01c
INTREQR		equ	$01e
BLTCON0		equ	$040
BLTCON1		equ	$042
BLTAFWM		equ	$044
BLTALWM		equ	$046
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
BLTCDAT		equ	$070
BLTBDAT		equ	$072
BLTADAT		equ	$074
COP1LC		equ	$080
COPJMP1		equ	$088
DIWSTRT		equ	$08e
DIWSTOP		equ	$090
DDFSTRT		equ	$092
DDFSTOP		equ	$094
DMACON		equ	$096
INTENA		equ	$09a
INTREQ		equ	$09c
BPL1PTH		equ	$0e0
BPLCON0		equ	$100
BPLCON1		equ	$102
BPLCON2		equ	$104
BPL1MOD		equ	$108
BPL2MOD		equ	$10a
COLOR00		equ	$180
; exec, dos, graphics
_LVOForbid	equ	-132
_LVOPermit	equ	-138
_LVOAllocMem	equ	-198
_LVOFreeMem	equ	-210
_LVOFindName	equ	-276
_LVOCloseLibrary	equ	-414
_LVOOpenLibrary	equ	-552
_LVOOpen	equ	-30
_LVOClose	equ	-36
_LVORead	equ	-42
_LVOWrite	equ	-48
_LVOOutput	equ	-60
_LVOLoadView	equ	-222
_LVOWaitTOF	equ	-270
MEMF_CHIP	equ	2
MEMF_CLEAR	equ	$10000
PB		equ	%d			; the next plane (interleaved)
ROW		equ	160			; the next row
SCR		equ	%d			; a screen: 4 planes, one after another
COPL		equ	%d
MAXN		equ	%d
TOP		equ	%d
NC		equ	%d
WARM		equ	%d			; frames to settle
MEASV		equ	%d			; VBLs measured (5 s at 50 Hz)
FACHIP		equ	%d			; the effects' chip memory: the half frame, the rulers
MEMSIZE		equ	(3*SCR)+(3*COPL)+8000+2560+4+40960+8000+32000+FACHIP	; + the scratch plane, the colour blocks, a spare word, the pattern blocks and plane, the 2 blank planes (EHB)	; (rmac: left to right, no precedence)
''' % (PB, SCR, COPL, MAXN, TOP, NC, WARM, MEASV, gen_amifx.CHIPSIZE))

a(''';;; ---- the start (AmigaDOS: a CLI command, from the launch script)
start:	movem.l	d1-d7/a0-a6,-(sp)
	move.l	4.w,a6
	move.l	a6,execbase
	lea	dosname,a1
	moveq	#0,d0
	jsr	_LVOOpenLibrary(a6)
	move.l	d0,dosbase
	beq	.x
	lea	t_hello,a0			; to the CLI: what it is about to do (before the machine is taken over)
	jsr	say
	lea	gfxname,a1
	moveq	#0,d0
	jsr	_LVOOpenLibrary(a6)
	move.l	d0,gfxbase
	beq	.xd
''' + ('' if not CBMAIN else '''	jsr	cb_start			; CUBEBOB first (its own memory, its own takeover; its .PK files beside the program)
	move.l	execbase,a6
''') + '''	move.l	#MEMSIZE,d0			; the screens and their copper lists: chip memory
	move.l	#MEMF_CHIP|MEMF_CLEAR,d1
	jsr	_LVOAllocMem(a6)
	move.l	d0,mem
	bne.s	.ok
	lea	t_nomem,a0			; (said, not silent)
	jsr	say
	bra	.xg
.ok:
	lea	scrs,a0			; 3 screens (triple buffered: drawn, waiting to be shown, shown), 3 copper lists
	moveq	#2,d1
.s3:	move.l	d0,(a0)+
	add.l	#SCR,d0
	dbra	d1,.s3
	lea	cops,a0
	moveq	#2,d1
.c3:	move.l	d0,(a0)+
	add.l	#COPL,d0
	dbra	d1,.c3
	move.l	d0,scratch			; one plane, 40 bytes a row (the torus and road XOR fills)
	add.l	#8000,d0
	move.l	d0,colblk			; 16 colours x 4 plane rows of 40 bytes: $ffff where the colour has the plane
	move.l	d0,a0
	moveq	#0,d1
.cb:	moveq	#0,d2
.cp:	moveq	#0,d3
	btst	d2,d1
	beq.s	.c0
	moveq	#-1,d3
.c0:	moveq	#9,d4
.cw:	move.l	d3,(a0)+
	dbra	d4,.cw
	addq.w	#1,d2
	cmp.w	#4,d2
	blo.s	.cp
	addq.w	#1,d1
	cmp.w	#16,d1
	blo.s	.cb
	move.l	#stenimg,stenchip		; the stencils' images: their own hunk, loaded into chip memory
	add.l	#2560,d0
	move.l	d0,spare			; a spare word (chip): the edges' first pixels go there
	addq.l	#4,d0
	move.l	d0,-(sp)
	bsr	pat_init			; the pattern's blocks (16 colours x 16 rows x 4 plane rows) and plane
	move.l	(sp)+,d0
	add.l	#40960+8000,d0
	move.l	d0,zplanes			; planes 5 and 6 of the 6-plane (EHB) display: blank, 160-byte rows (the modulos)
	move.l	d0,a0
	move.w	#32000/4-1,d1
.zp:	clr.l	(a0)+
	dbra	d1,.zp
	bsr	source				; what it runs on: an emulator, or a real Amiga
	bsr	takeover
	bsr	bench				; every configuration, measured
	bsr	giveback
	bsr	results				; BLTBNCH2.TXT and the CLI
	move.l	execbase,a6
	move.l	mem,a1
	move.l	#MEMSIZE,d0
	jsr	_LVOFreeMem(a6)
.xg:	move.l	gfxbase,a1
	jsr	_LVOCloseLibrary(a6)
.xd:	move.l	dosbase,a1
	jsr	_LVOCloseLibrary(a6)
.x:	movem.l	(sp)+,d1-d7/a0-a6
	moveq	#0,d0
	rts

;;; the source: EMULATOR.TXT next to the program (run_amiga.sh writes it) names the emulator; else a UAE directory
;;; drive (uaehf.device in exec's device list) says UAE; else a real Amiga
source:	move.l	dosbase,a6
	move.l	#emuname,d1
	move.l	#1005,d2			; MODE_OLDFILE
	jsr	_LVOOpen(a6)
	move.l	d0,d7
	beq.s	.nf
	move.l	d7,d1
	move.l	#srcbuf,d2
	moveq	#127,d3
	jsr	_LVORead(a6)
	move.l	d0,d6
	move.l	d7,d1
	jsr	_LVOClose(a6)
	tst.l	d6
	ble.s	.nf
	lea	srcbuf,a0			; (to the first line's end)
.e:	move.b	(a0)+,d0
	beq.s	.z
	cmp.b	#10,d0
	beq.s	.z
	cmp.b	#13,d0
	bne.s	.e
.z:	clr.b	-1(a0)
	rts
.nf:	move.l	execbase,a6
	lea	350(a6),a0			; DeviceList
	lea	uaehf,a1
	jsr	_LVOFindName(a6)
	lea	src_uae,a0
	tst.l	d0
	bne.s	.cp
	lea	src_real,a0
.cp:	lea	srcbuf,a1
.c:	move.b	(a0)+,(a1)+
	bne.s	.c
	rts

;;; ---- the machine taken over: the display, the interrupts (our VBL counter), the DMA
takeover:
	move.l	gfxbase,a6
	move.l	34(a6),oldview			; gb_ActiView
	sub.l	a1,a1
	jsr	_LVOLoadView(a6)
	jsr	_LVOWaitTOF(a6)
	jsr	_LVOWaitTOF(a6)
	move.l	execbase,a6
	jsr	_LVOForbid(a6)
	lea	CUSTOM,a5
.bw:	btst	#6,DMACONR(a5)			; (the blitter idle)
	bne.s	.bw
	move.w	INTENAR(a5),oldintena
	move.w	DMACONR(a5),olddma
	move.w	#$7fff,INTENA(a5)
	move.w	#$7fff,INTREQ(a5)
	move.w	#$7fff,INTREQ(a5)
	move.l	$6c.w,oldlev3			; (68000: the vectors at 0)
	move.l	#lev3,$6c.w
	move.w	#$7fff,DMACON(a5)
	bsr	mkcopper
	move.l	cop0,COP1LC(a5)
	move.w	d0,COPJMP1(a5)
	move.w	#$83c0,DMACON(a5)		; set: master, bitplanes, copper, blitter
	move.w	#$c020,INTENA(a5)		; the VBL only
	bsr	blt_fix
	rts

giveback:
	lea	CUSTOM,a5
.bw:	btst	#6,DMACONR(a5)
	bne.s	.bw
	move.w	#$7fff,INTENA(a5)
	move.w	#$7fff,DMACON(a5)
	move.l	oldlev3,$6c.w
	move.l	gfxbase,a6
	move.l	38(a6),COP1LC(a5)		; gb_copinit
	move.w	d0,COPJMP1(a5)
	move.w	olddma,d0
	or.w	#$8000,d0
	move.w	d0,DMACON(a5)
	move.w	oldintena,d0
	or.w	#$c000,d0
	move.w	d0,INTENA(a5)
	move.l	execbase,a6
	jsr	_LVOPermit(a6)
	move.l	gfxbase,a6
	move.l	oldview,a1
	jsr	_LVOLoadView(a6)
	jsr	_LVOWaitTOF(a6)
	jsr	_LVOWaitTOF(a6)
	rts

;;; (level 3) the VBL: counted
lev3:	move.w	pend,shown			; the list now shown: the last one set
	move.w	#$0020,CUSTOM+INTREQ
	move.w	#$0020,CUSTOM+INTREQ
	addq.l	#1,vblcnt
	rte

;;; the two copper lists: the display (4 planes, 320 x 200, low resolution), each list its screen's planes
mkcopper:
	moveq	#0,d3
.l:	move.w	d3,d0
	lsl.w	#2,d0
	lea	cops,a0
	move.l	0(a0,d0.w),a0
	lea	scrs,a1
	move.l	0(a1,d0.w),d0
	bsr.s	.one
	addq.w	#1,d3
	cmp.w	#3,d3
	blo.s	.l
	rts
.one:	lea	copfix,a1
	moveq	#COPFIXN-1,d1
.f:	move.l	(a1)+,(a0)+
	dbra	d1,.f
	move.w	#BPL1PTH,d2			; the 4 planes' pointers
	moveq	#3,d1
.p:	move.w	d2,(a0)+
	swap	d0
	move.w	d0,(a0)+
	addq.w	#2,d2
	move.w	d2,(a0)+
	swap	d0
	move.w	d0,(a0)+
	addq.w	#2,d2
	add.l	#PB,d0
	dbra	d1,.p
	move.w	#COLOR00,d2			; the palette (PALOFF: written for each frame, before it is shown)
	moveq	#15,d1
.c:	move.w	d2,(a0)+
	clr.w	(a0)+
	addq.w	#2,d2
	dbra	d1,.c
	move.l	zplanes,d0			; planes 5, 6: blank (only fetched when BPLCON0 says 6 planes)
	move.w	#BPL1PTH+16,d2
	moveq	#1,d1
.z:	move.w	d2,(a0)+
	swap	d0
	move.w	d0,(a0)+
	addq.w	#2,d2
	move.w	d2,(a0)+
	swap	d0
	move.w	d0,(a0)+
	addq.w	#2,d2
	add.l	#40,d0
	dbra	d1,.z
	move.l	#$fffffffe,(a0)
	rts
;;; the display's planes: 4, or 6 (extra half-brite: planes 5 and 6 blank, so the same picture - but their DMA taken)
set_planes:
	move.w	#$4200,d0
	tst.w	ehb
	beq.s	.4
	move.w	#$6200,d0
.4:	moveq	#2,d1
	lea	cops,a0
.l:	move.l	(a0)+,a1
	move.w	d0,18(a1)			; (copfix: BPLCON0's value)
	dbra	d1,.l
	rts
copfix:	dc.w	DIWSTRT,$2c81,DIWSTOP,$f4c1,DDFSTRT,$0038,DDFSTOP,$00d0
	dc.w	BPLCON0,$4200,BPLCON1,0,BPLCON2,0,BPL1MOD,ROW-40,BPL2MOD,ROW-40
COPFIXN		equ	9
PALOFF		equ	(COPFIXN*4)+32	; the palette's moves in a copper list: after the fixed moves and the 4 planes' pointers (8 moves)
''')

a(''';;; ---- the benchmark: every configuration, synced then free-running (the ST's order), from the same frame
bench:	clr.w	bcfg
.c:	move.w	bcfg,d0
	cmp.w	#2*NC,d0
	bhs	.x
	bsr	runcfg
	addq.w	#1,bcfg
	bra.s	.c
.x:	rts

;;; configuration bcfg (0..NC-1 synced, NC.. free): set up, settled, measured -> results
runcfg:	move.w	bcfg,d0
	moveq	#0,d1
	cmp.w	#NC,d0
	blo.s	.s
	sub.w	#NC,d0
	moveq	#1,d1
.s:	move.w	d1,nosync
	lsl.w	#3,d0
	lea	cfgtab,a0
	add.w	d0,a0
	move.w	(a0)+,scene
	move.w	(a0)+,mode
	move.w	(a0)+,nlines
	move.w	(a0)+,d0
	move.w	d0,d1
	lsr.w	#8,d1
	move.w	d1,d2
	and.w	#1,d1
	move.w	d1,big				; (the fill's high byte: big 1, live 2)
	lsr.w	#1,d2
	move.w	d2,d1
	and.w	#1,d1
	move.w	d1,live
	lsr.w	#1,d2
	move.w	d2,d1
	and.w	#1,d1
	move.w	d1,ehb				; (4: the 6-plane display)
	lsr.w	#1,d2
	move.w	d2,nasty			; (8: the blitter nasty - BLTPRI: it no longer lets a waiting 68000 in)
	and.w	#$ff,d0
	move.w	d0,fill
	add.w	d0,d0
	lea	fill_isblt,a1
	move.w	0(a1,d0.w),fblt			; (the fills that use the blitter: theirs clear with it too)
	clr.w	cubef				; the 3D views from their first frames
	clr.w	torf
	clr.w	roadf
	clr.w	fillf
	clr.w	imgf
	clr.w	tick				; the motion from its start, the history refilled
	clr.w	head
	move.w	#MAXN-1,d7
.f:	move.w	d7,-(sp)
	bsr	step_motion
	move.w	(sp)+,d7
	dbra	d7,.f
	bsr	flush_swap			; (the last configuration's last frame: its blits done, shown)
	bsr	set_planes
	lea	CUSTOM,a5
.bn:	btst	#6,DMACONR(a5)
	bne.s	.bn
	move.w	#$0400,DMACON(a5)		; BLTPRI clear: the blitter nice ...
	tst.w	nasty
	beq.s	.bc
	move.w	#$8400,DMACON(a5)		; ... or nasty
.bc:	btst	#6,DMACONR(a5)
	bne.s	.bc
	tst.w	nosync				; the synced pass: the configuration's page first (gen_amipages), untimed
	bne.s	.np
	bsr	amipage
.np:	bsr	clear_both
	cmp.w	#6,scene			; (FXLAB's effects: their set-up)
	bne.s	.n6
	bsr	fa_init
.n6:	moveq	#WARM-1,d7			; settle
.w:	move.w	d7,-(sp)
	bsr	frame
	move.w	(sp)+,d7
	dbra	d7,.w
	clr.l	frames
	clr.l	pxall
	clr.l	pyall
	move.l	vblcnt,d6			; measured: frames until MEASV VBLs have passed
	move.l	d6,v0
.m:	bsr	frame
	move.l	vblcnt,d0
	sub.l	v0,d0
	cmp.l	#MEASV,d0
	blo.s	.m
	move.w	bcfg,d1				; the result: VBLs, frames, pixels, polygons
	lsl.w	#4,d1
	lea	results_tab,a0
	add.w	d1,a0
	move.l	d0,(a0)+
	move.l	frames,(a0)+
	move.l	pxall,(a0)+
	move.l	pyall,(a0)
	rts

;;; a frame: drawn on a screen neither shown nor waiting, shown (its copper list from the next VBL), synced: the VBL waited for
frame:	bsr	step_motion
	tst.w	live				; live 3D: the maths now, while the last frame's blits finish
	beq.s	.nl
	move.l	d7,-(sp)
	move.w	cubef,d7
	cmp.w	#1,scene
	beq.s	.lc
	move.w	torf,d7
	cmp.w	#2,scene
	beq.s	.lt
	move.w	roadf,d7
	cmp.w	#3,scene
	bne.s	.ln
	bsr	live_road
	bra.s	.lr
.lt:	bsr	live_torus
	bra.s	.lr
.lc:	bsr	live_cube
.lr:	move.w	#1,lready			; (cube_frame / torus_frame take lrec as it is)
.ln:	move.l	(sp)+,d7
.nl:	bsr	flush_swap			; the last frame shown, once its blits are done
	moveq	#0,d0				; the screen: neither shown nor waiting to be shown (so never drawn while seen)
.t:	cmp.w	shown,d0
	beq.s	.n
	cmp.w	pend,d0
	bne.s	.got
.n:	addq.w	#1,d0
	bra.s	.t
.got:	move.w	d0,buf
	lsl.w	#2,d0
	lea	scrs,a0
	move.l	0(a0,d0.w),drawscr
	move.w	scene,d0
	cmp.w	#6,d0				; (FXLAB's effects)
	bne.s	.n6
	bsr	fa_frame
	bra	.shw
.n6:	tst.w	d0
	beq	.lines
	subq.w	#1,d0
	beq	.cube
	subq.w	#1,d0
	beq.s	.torus
	subq.w	#1,d0
	beq.s	.road
	subq.w	#1,d0
	beq.s	.fill
	bsr	img_frame			; flip, zoom, rotate
	bra.s	.poly
.fill:	bsr	fill_frame			; the full-screen fill
	bra.s	.poly
.road:	bsr	road_frame
	bra.s	.poly
.torus:	bsr	torus_frame
	bra.s	.poly
.cube:	bsr	cube_frame
.poly:	moveq	#0,d0
	move.w	objn,d0
	add.l	d0,pyall			; (the polygons drawn)
	bra.s	.shw
.lines:	bsr	erase_old
	bsr	draw_new
.shw:	move.w	buf,d0
	lsl.w	#2,d0
	lea	cops,a0
	move.l	0(a0,d0.w),a1
	bsr	set_palette			; into its copper list (not shown yet: safe while the blitter works)
	move.w	buf,d0
	addq.w	#1,d0
	move.w	d0,swq				; to be shown when its blits are done
	addq.l	#1,frames
	tst.w	nosync				; free-running: not waited for - the next frame's motion (and live maths)
	bne.s	.fr				; run while the blitter finishes this one
	bsr	flush_swap			; synced: shown now, then the VBL waited for
	move.l	vblcnt,d0
.wv:	cmp.l	vblcnt,d0
	beq.s	.wv
.fr:	rts

;;; the frame waiting to be shown (swq: its screen + 1), once the blitter is done with it: its copper list from the
;;; next VBL
flush_swap:
	move.w	swq,d0
	beq.s	.x
	clr.w	swq
	subq.w	#1,d0
	lea	CUSTOM,a5
.bw:	btst	#6,DMACONR(a5)			; (its last blit done)
	bne.s	.bw
	move.w	d0,d1
	lsl.w	#2,d0
	lea	cops,a0
	move.l	0(a0,d0.w),a1
	move.l	a1,COP1LC(a5)			; shown from the next VBL (the copper reloads COP1LC there)
	move.w	d1,pend				; (after: until then the VBL takes the old one as shown)
.x:	rts

clear_both:
	move.l	scr0,a0
	move.w	#(3*SCR)/16,d0			; (all 3: one after another)
	subq.w	#1,d0
	moveq	#0,d1
.c:	move.l	d1,(a0)+
	move.l	d1,(a0)+
	move.l	d1,(a0)+
	move.l	d1,(a0)+
	dbra	d0,.c
	clr.l	hcount
	clr.w	hcount+4
	clr.l	cbval				; (no boxes to clear)
	clr.w	cbval+4
	rts

;;; ---- the motion (the ST's step_motion): two ends on Lissajous paths, the preset changing every 600 frames
step_motion:
	addq.w	#1,tick
	moveq	#0,d0
	move.w	tick,d0
	divu	#600,d0
	and.w	#7,d0
	mulu	#8,d0
	lea	presets,a1
	add.w	d0,a1
	addq.w	#1,head
	and.w	#511,head
	move.w	head,d7
	lsl.w	#3,d7
	lea	ring,a2
	add.w	d7,a2
	lea	sintab,a3
	moveq	#1,d6
	move.w	tick,d5
.end:	moveq	#0,d0
	move.b	(a1),d0
	mulu	d5,d0
	moveq	#0,d1
	move.b	2(a1),d1
	add.w	d1,d0
	and.w	#255,d0
	add.w	d0,d0
	move.w	0(a3,d0.w),d0
	muls	#158,d0
	asr.l	#8,d0
	add.w	#159,d0
	move.w	d0,(a2)+
	moveq	#0,d0
	move.b	1(a1),d0
	mulu	d5,d0
	moveq	#0,d1
	move.b	3(a1),d1
	add.w	d1,d0
	and.w	#255,d0
	add.w	d0,d0
	move.w	0(a3,d0.w),d0
	muls	#(199-TOP)/2,d0
	asr.l	#8,d0
	add.w	#(199+TOP)/2,d0
	move.w	d0,(a2)+
	addq.w	#4,a1
	dbra	d6,.end
	rts

;;; ---- this screen's old lines erased (colour 0)
erase_old:
	move.w	buf,d0
	add.w	d0,d0
	lea	hcount,a0
	move.w	0(a0,d0.w),d7
	beq.s	.none
	lea	hhead,a0
	move.w	0(a0,d0.w),d6
	subq.w	#1,d7
.l:	move.w	d6,d0
	and.w	#511,d0
	lsl.w	#3,d0
	lea	ring,a0
	add.w	d0,a0
	movem.w	(a0),d0-d3
	moveq	#0,d4
	movem.w	d6-d7,-(sp)
	bsr	line
	movem.w	(sp)+,d6-d7
	subq.w	#1,d6
	dbra	d7,.l
.none:	rts

;;; ---- the newest nlines: colour 1 + age x 14 / nlines, the oldest first
draw_new:
	move.w	nlines,d7
	move.w	buf,d0
	add.w	d0,d0
	lea	hcount,a0
	move.w	d7,0(a0,d0.w)
	lea	hhead,a0
	move.w	head,0(a0,d0.w)
	move.w	d7,d5
	subq.w	#1,d5
	move.w	head,d6
	sub.w	d5,d6
.l:	move.w	d6,d0
	and.w	#511,d0
	lsl.w	#3,d0
	lea	ring,a0
	add.w	d0,a0
	movem.w	(a0),d0-d3
	move.w	d5,d4
	mulu	#14,d4
	divu	d7,d4
	addq.w	#1,d4
	movem.w	d5-d7,-(sp)
	bsr	line
	movem.w	(sp)+,d5-d7
	addq.w	#1,d6
	subq.w	#1,d5
	bpl.s	.l
	rts

;;; ---- a line, d0-d3 = x0, y0, x1, y1, d4 = colour, by the method
line:	move.w	d2,d7				; its pixels: max(|dx|, |dy|) + 1
	sub.w	d0,d7
	bpl.s	.ax
	neg.w	d7
.ax:	move.w	d3,d6
	sub.w	d1,d6
	bpl.s	.ay
	neg.w	d6
.ay:	cmp.w	d6,d7
	bhs.s	.am
	move.w	d6,d7
.am:	addq.w	#1,d7
	and.l	#$ffff,d7
	add.l	d7,pxall
	tst.w	mode
	beq	cpu_line
	bra	blt_line

;;; ---- the palette: the hue turning every 4 frames (the ST's), colour 15 white
set_palette:
	cmp.w	#6,scene			; (FXLAB's effects: theirs)
	bne.s	.n6
	tst.w	farast				; (with the rasters: the copper's colours)
	bne	fa_raspal
	move.l	fapalp,a0
	bra	.p16
.n6:	move.w	scene,d0			; the shaded fills (the cube, the torus): their own palettes
	subq.w	#1,d0
	cmp.w	#2,d0
	bhs.s	.ns
	move.w	fill,d0
	sub.w	#14,d0
	blo.s	.ns
	lea	shpal1,a0
	cmp.w	#6,d0
	blo.s	.p16
	lea	shpalc,a0
	cmp.w	#12,d0
	blo.s	.p16
	lea	shpalr,a0
	bra.s	.p16
.ns:	cmp.w	#1,scene
	bne.s	.rd
	move.w	fill,d0
	subq.w	#4,d0
	cmp.w	#3,d0
	bhs.s	.hue
.sp:	lea	stenpal,a0			; the cube's stencils: their images' 16 colours
	bra.s	.p16
.rd:	cmp.w	#5,scene
	beq.s	.sp				; (flip / zoom / rotate: the images' colours)
	cmp.w	#3,scene
	bne.s	.hue
	lea	roadpal,a0			; the road: its own 16 colours
.p16:
	move.l	a1,-(sp)
	lea	PALOFF+2(a1),a1
	moveq	#15,d0
.r:	move.w	(a0)+,(a1)
	addq.w	#4,a1
	dbra	d0,.r
	move.l	(sp)+,a1
	rts
.hue:	moveq	#0,d0
	move.w	tick,d0
	lsr.w	#2,d0
	divu	#96,d0
	swap	d0
	mulu	#28,d0
	lea	palettes,a0
	add.w	d0,a0
	move.l	a1,-(sp)
	lea	PALOFF+2(a1),a1			; COLOR00's value
	clr.w	(a1)
	addq.w	#4,a1
	moveq	#13,d0
.p:	move.w	(a0)+,(a1)
	addq.w	#4,a1
	dbra	d0,.p
	move.w	#$fff,(a1)
	move.l	(sp)+,a1
	rts
''')

# ---- the CPU lines: the ST's routines, for the Amiga's planes (one after another, 40 bytes a row)
def plot(c, reg_set, reg_clr):
    out = []
    for p in range(4):
        o = '(a0)' if p == 0 else '%d(a0)' % (p * PB)
        out.append(('\tor.w\t%s,%s' % (reg_set, o)) if (c >> p) & 1 else ('\tand.w\t%s,%s' % (reg_clr, o)))
    return out
a(''';;; ---- CPU: d0-d3 = x0, y0, x1, y1, d4 = colour. Bresenham (the ST's): steep lines a pixel a row into the 4
;;;      planes, shallow lines a word's run gathered in d7 and written once
cpu_line:
	move.w	d2,d5
	sub.w	d0,d5
	move.w	d3,d6
	sub.w	d1,d6
	move.w	d5,d7
	bpl.s	.ax
	neg.w	d7
.ax:	move.w	d6,a1
	tst.w	d6
	bpl.s	.ay
	neg.w	d6
.ay:	cmp.w	d7,d6
	blo	.shallow
	move.w	a1,d6
	tst.w	d6
	bpl.s	.sd
	exg	d0,d2
	exg	d1,d3
	neg.w	d5
	neg.w	d6
.sd:	moveq	#0,d7
	tst.w	d5
	bpl.s	.sr
	neg.w	d5
	moveq	#1,d7
.sr:	move.w	d5,a1
	move.w	d6,d2
	move.w	d6,d3
	lsr.w	#1,d3
	move.w	d6,a2
	bra.s	.go
.shallow:
	move.w	a1,d6
	tst.w	d5
	bpl.s	.hr
	exg	d0,d2
	exg	d1,d3
	neg.w	d5
	neg.w	d6
.hr:	moveq	#2,d7
	move.w	d6,d2
	bpl.s	.hd
	neg.w	d2
	moveq	#3,d7
.hd:	move.w	d5,a1
	move.w	d5,d3
	lsr.w	#1,d3
	move.w	d5,a2
.go:	lsl.w	#4,d7
	add.w	d4,d7
	lsl.w	#2,d7
	lea	cpu_kinds,a0
	move.l	0(a0,d7.w),a3
	move.l	drawscr,a0
	add.w	d1,d1
	lea	ytab,a4
	add.w	0(a4,d1.w),a0			; + y * 160
	move.w	d0,d1
	lsr.w	#4,d1
	add.w	d1,d1
	add.w	d1,a0				; + (x >> 4) * 2
	and.w	#15,d0
	add.w	d0,d0
	lea	bittab,a4
	move.w	0(a4,d0.w),d5
	move.w	d5,d6
	not.w	d6
	move.w	a1,d1
	move.w	a2,d4
	jmp	(a3)
''')
ROUT = []
for kind in range(4):
    for c in range(16):
        lab = 'cl_%d_%d' % (kind, c); ROUT.append(lab); a(lab + ':')
        if kind < 2:
            a('.l:'); L.extend(plot(c, 'd5', 'd6'))
            a('\tlea\tROW(a0),a0'); a('\tsub.w\td1,d3'); a('\tbpl.s\t.n'); a('\tadd.w\td2,d3')
            if kind == 0: a('\tror.w\t#1,d6'); a('\tror.w\t#1,d5'); a('\tbcc.s\t.n'); a('\taddq.w\t#2,a0')
            else: a('\trol.w\t#1,d6'); a('\trol.w\t#1,d5'); a('\tbcc.s\t.n'); a('\tsubq.w\t#2,a0')
            a('.n:\tdbra\td4,.l'); a('\trts')
        else:
            def flush():
                a('\tmove.w\td7,d6'); a('\tnot.w\td6'); L.extend(plot(c, 'd7', 'd6')); a('\tmoveq\t#0,d7')
            a('\tmoveq\t#0,d7')
            a('.l:\tor.w\td5,d7'); a('\tror.w\t#1,d5'); a('\tbcc.s\t.w'); flush(); a('\taddq.w\t#2,a0')
            a('.w:\tsub.w\td2,d3'); a('\tbpl.s\t.n'); a('\tadd.w\td1,d3'); a('\ttst.w\td7'); a('\tbeq.s\t.z'); flush()
            a('.z:\tlea\t%d(a0),a0' % (ROW if kind == 2 else -ROW))
            a('.n:\tdbra\td4,.l'); a('\ttst.w\td7'); a('\tbeq.s\t.e'); flush(); a('.e:\trts')

a(''';;; ---- the blitter's line mode: d0-d3 = x0, y0, x1, y1, d4 = colour. The octant, the error and the moduli worked
;;;      out once; then a blit a plane: set (D = A + C, minterm $CA) where the colour has the plane, cleared (D = C AND
;;;      NOT A, $0A) where not. a5 = the custom chips; BLTAFWM / BLTALWM / BLTBDAT / BLTCMOD / BLTDMOD fixed
blt_line:
	move.l	drawscr,a0
	lea	ytab,a1
	bsr	blt_prep
	bra	blt_planes
;;; the line's blitter values: d7 = BLTCON1, a2 = BMOD, a3 = the error, a4 = AMOD, d6 = BLTSIZE, a0 = the start
;;; (a0 = the bitmap, a1 = its row table on entry), d0 = BLTCON0's ASH and channels (keeps d4)
blt_prep:
	lea	CUSTOM,a5
	move.w	d2,d5
	sub.w	d0,d5				; dx
	move.w	d3,d6
	sub.w	d1,d6				; dy
	moveq	#0,d7				; BLTCON1: LINE, the octant
	tst.w	d5
	bpl.s	.x
	neg.w	d5
	moveq	#4,d7				; (left: AUL if x is the major axis, SUL if not: fixed below)
.x:	tst.w	d6
	bpl.s	.y
	neg.w	d6
	or.w	#8,d7				; (up)
.y:	cmp.w	d6,d5
	blo.s	.steep
	;; x major: SUD; left -> AUL (4), up -> SUL (8): as set
	or.w	#$11,d7				; SUD | LINE
	exg	d5,d6				; d6 = L (dx), d5 = S (dy)
	bra.s	.oct
.steep:	;; y major: up -> AUL (4), left -> SUL (8): the two swapped
	move.w	d7,d2
	lsr.w	#1,d2
	and.w	#4,d2				; (up -> 4)
	add.w	d7,d7
	and.w	#8,d7				; (left -> 8)
	or.w	d2,d7
	or.w	#1,d7				; LINE
.oct:	;; d6 = L, d5 = S: error 4S - 2L, AMOD 4(S - L), BMOD 4S, length L + 1
	move.w	d5,d2
	add.w	d2,d2
	add.w	d2,d2				; 4S
	move.w	d6,d3
	add.w	d3,d3				; 2L
	move.w	d2,a2				; BMOD
	sub.w	d3,d2				; 4S - 2L: the error
	bpl.s	.ps
	or.w	#$40,d7				; SIGN
.ps:	move.w	d2,a3
	move.w	d5,d2
	sub.w	d6,d2
	add.w	d2,d2
	add.w	d2,d2				; 4(S - L)
	move.w	d2,a4				; AMOD
	addq.w	#1,d6
	lsl.w	#6,d6
	addq.w	#2,d6				; BLTSIZE
	add.w	d1,d1			; the start: y * row + (x >> 4) * 2
	add.w	0(a1,d1.w),a0
	move.w	d0,d1
	lsr.w	#4,d1
	add.w	d1,d1
	add.w	d1,a0
	and.w	#15,d0
	ror.w	#4,d0				; ASH
	or.w	#$0b00,d0			; A, C, D
	rts
blt_planes:
.bw:	btst	#6,DMACONR(a5)
	bne.s	.bw
	move.w	d7,BLTCON1(a5)
	move.w	a4,BLTAMOD(a5)
	move.w	a2,BLTBMOD(a5)
	moveq	#3,d5				; the planes
.p:	move.w	d0,d1
	lsr.w	#1,d4				; this plane: the colour's bit
	bcc.s	.clr
	or.w	#$ca,d1
	bra.s	.go
.clr:	or.w	#$0a,d1
.go:
.bw2:	btst	#6,DMACONR(a5)
	bne.s	.bw2
	move.w	d1,BLTCON0(a5)			; (each plane: the blitter leaves BLTCON0's ASH and BLTCON1's SIGN
	move.w	d7,BLTCON1(a5)			;  where the last line ended)
	move.w	a3,BLTAPTL(a5)
	move.w	#$8000,BLTADAT(a5)
	move.l	a0,BLTCPT(a5)
	move.l	a0,BLTDPT(a5)
	move.w	d6,BLTSIZE(a5)			; go
	add.w	#PB,a0
	dbra	d5,.p
	rts

;;; the blitter's fixed registers for the lines
blt_fix:
	lea	CUSTOM,a5
.bw:	btst	#6,DMACONR(a5)
	bne.s	.bw
	moveq	#-1,d0
	move.w	d0,BLTAFWM(a5)
	move.w	d0,BLTALWM(a5)
	move.w	d0,BLTBDAT(a5)
	move.w	#ROW,BLTCMOD(a5)
	move.w	#ROW,BLTDMOD(a5)
	rts
''')

import gen_amipages
a(gen_amipages.ASM)
a(gen_amifx.STUB if NOFX else gen_amifx.asm())
a(gen_ami3d.asm())
a(gen_shade.layout((0, 40, 80, 120), 2, 14))
a(gen_shade.ami_blt())
a(gen_live.asm())                                   # the live 3D: no precalculated frames (the STE's code)
import gen_live_road
a(gen_live_road.asm())                              # the live road (the STE's code)

# ---- the results: text lines, BLTBNCH2.TXT and the CLI
a(''';;; ---- the results: a line a configuration ("LINES CPU 40 SYNC <VBLs> <frames> <pixels> <polygons>"), the source
results:
	lea	outbuf,a1
	lea	hdr1,a0
	bsr	cat
	lea	srcbuf,a0
	bsr	cat
	move.b	#10,(a1)+
	lea	hdr2,a0
	bsr	cat
	lea	t_code,a0			; where the code ran: chip, slow (the $C00000 RAM, on the chip bus) or fast
	bsr	cat
	lea	start,a0
	move.l	a0,d0
	moveq	#7,d2
.hx:	rol.l	#4,d0
	move.b	d0,d1
	and.b	#15,d1
	add.b	#'0',d1
	cmp.b	#'9',d1
	bls.s	.hd
	addq.b	#7,d1
.hd:	move.b	d1,(a1)+
	dbra	d2,.hx
	lea	t_chip,a0
	cmp.l	#$200000,d0
	blo.s	.ht
	lea	t_slow,a0
	cmp.l	#$c00000,d0
	blo.s	.hf
	cmp.l	#$dc0000,d0
	blo.s	.ht
.hf:	lea	t_fast,a0
.ht:	bsr	cat
	moveq	#0,d7
.c:	cmp.w	#2*NC,d7
	bhs	.done
	move.w	d7,d0
	moveq	#0,d6				; sync / free
	cmp.w	#NC,d0
	blo.s	.s
	sub.w	#NC,d0
	moveq	#1,d6
.s:	lsl.w	#3,d0
	lea	cfgtab,a2
	add.w	d0,a2
	move.w	(a2),d0				; the view
	cmp.w	#4,d0
	bne.s	.v5
	moveq	#23,d0				; (the full-screen fill)
	bra.s	.v4
.v5:	cmp.w	#6,d0
	bne.s	.v6
	moveq	#25,d0				; (FXLAB's effects)
	bra.s	.v4
.v6:	cmp.w	#5,d0
	bne.s	.v0
	moveq	#24,d0				; (flip, zoom, rotate)
	bra.s	.v4
.v0:	btst	#0,6(a2)
	beq.s	.v
	addq.w	#3,d0				; (big: the cube 4, the torus 5)
.v:	btst	#1,6(a2)
	beq.s	.v2
	addq.w	#5,d0				; (live: + 5)
.v2:	btst	#2,6(a2)
	beq.s	.v3
	add.w	#11,d0				; (6 planes: + 11)
.v3:	btst	#3,6(a2)
	beq.s	.v4
	add.w	#17,d0				; (the blitter nasty: + 17)
.v4:	lsl.w	#4,d0
	lea	t_views,a0
	add.w	d0,a0
	bsr	cat
	move.w	2(a2),d0			; the method
	lea	t_cpu,a0
	tst.w	d0
	beq.s	.m
	lea	t_blt,a0
.m:	bsr	cat
	move.b	#' ',(a1)+
	moveq	#0,d0
	move.w	4(a2),d0
	bsr	num
	move.w	6(a2),d0			; the fill
	and.w	#$ff,d0
	lsl.w	#4,d0
	lea	t_fills,a0
	cmp.w	#6,(a2)
	bne.s	.f6
	lea	t_fxn,a0			; (an effect: its name)
.f6:	add.w	d0,a0
	bsr	cat
	lea	t_sync,a0
	tst.w	d6
	beq.s	.y
	lea	t_free,a0
.y:	bsr	cat
	move.w	d7,d0
	lsl.w	#4,d0
	lea	results_tab,a3
	add.w	d0,a3
	moveq	#3,d5
.n:	move.b	#' ',(a1)+
	move.l	(a3)+,d0
	bsr	num
	dbra	d5,.n
	move.b	#10,(a1)+
	addq.w	#1,d7
	bra	.c
''' + ('' if not CBMAIN else '''.done:	lea	cb_names,a2			; CUBEBOB: "CUBEBOB <shape> <pass> <cubes at 50 Hz> <25 Hz> <16.7 Hz>"
	lea	cb_results,a3
	moveq	#0,d7
.cbl:	move.l	a2,a0
	bsr	cat
	lea	24(a2),a2
	moveq	#2,d5
.cbn:	move.b	#' ',(a1)+
	moveq	#0,d0
	move.w	(a3)+,d0
	bsr	num
	dbra	d5,.cbn
	move.b	#10,(a1)+
	addq.w	#1,d7
	cmp.w	#%d,d7
	blo.s	.cbl
	bra.s	.dn2
''' % NCB) + ('.done:\n' if not CBMAIN else '') + '''.dn2:	lea	t_end,a0
	bsr	cat
	move.l	a1,d3
	sub.l	#outbuf,d3			; the length
	move.l	d3,outlen
	move.l	dosbase,a6
	move.l	#resname,d1			; BLTBNCH2.TXT
	move.l	#1006,d2			; MODE_NEWFILE
	jsr	_LVOOpen(a6)
	move.l	d0,d7
	beq.s	.cli
	move.l	d7,d1
	move.l	#outbuf,d2
	move.l	outlen,d3
	jsr	_LVOWrite(a6)
	move.l	d7,d1
	jsr	_LVOClose(a6)
.cli:	jsr	_LVOOutput(a6)
	move.l	d0,d1
	beq.s	.x
	move.l	#outbuf,d2
	move.l	outlen,d3
	jsr	_LVOWrite(a6)
.x:	rts

;;; a0 (0-ended) to the CLI
say:	movem.l	d0-d3/a0-a1/a6,-(sp)
	move.l	a0,d2
	moveq	#-1,d3
.l:	addq.l	#1,d3
	tst.b	(a0)+
	bne.s	.l
	move.l	dosbase,a6
	jsr	_LVOOutput(a6)
	move.l	d0,d1
	beq.s	.x
	jsr	_LVOWrite(a6)
.x:	movem.l	(sp)+,d0-d3/a0-a1/a6
	rts
;;; a0 (0-ended) onto a1
cat:	move.b	(a0)+,(a1)+
	bne.s	cat
	subq.l	#1,a1
	rts
;;; d0 (unsigned long) in decimal onto a1
num:	movem.l	d1-d2/a2,-(sp)
	lea	numbuf+12,a2
	clr.b	(a2)
.d:	move.w	d0,d2				; d0 / 10 in two steps: the high word, then (its remainder, the low word)
	clr.w	d0
	swap	d0
	divu	#10,d0
	move.w	d0,d1
	move.w	d2,d0
	divu	#10,d0
	swap	d1
	move.w	d0,d1				; the quotient
	swap	d0
	add.b	#'0',d0				; the remainder: a digit
	move.b	d0,-(a2)
	move.l	d1,d0
	bne.s	.d
.c:	move.b	(a2)+,(a1)+
	bne.s	.c
	subq.l	#1,a1
	movem.l	(sp)+,d1-d2/a2
	rts

t_nomem:	dc.b	'BlitBench 2: not enough chip memory',10,0
t_hello:	dc.b	'''+("'BlitBench 2 v" + VERSION + ": the FXLAB effects. The screen is taken over for about 15 minutes...'" if FXONLY else "'BlitBench 2 v" + VERSION + ": lines, cube, torus, road. The screen is taken over for about 35 minutes...'")+''',10,0
dosname:	dc.b	'dos.library',0
gfxname:	dc.b	'graphics.library',0
uaehf:		dc.b	'uaehf.device',0
src_uae:	dc.b	'UAE (a directory or hardfile drive found)',0
src_real:	dc.b	'real Amiga (no emulator found)',0
hdr1:		dc.b	'BLITBENCH2 3',10,'VERSION '''+VERSION+'''',10,'SOURCE ',0
verstr:		dc.b	'$VER: '''+('BLTBNCHF' if FXONLY else 'BLTBNCH2')+' '+VERSION+' ('+DATE+''')',0
t_code:		dc.b	'CODE $',0
t_chip:		dc.b	' CHIP',10,0
t_slow:		dc.b	' SLOW',10,0
t_fast:		dc.b	' FAST',10,0
hdr2:		dc.b	'MACHINE A500 OCS 68000 7.09 MHz PAL',10,'MEASURED VBLS 75 WARM 4',10,0
t_views:	dc.b	'LINES ',0,0,0,0,0,0,0,0,0,0,'CUBE ',0,0,0,0,0,0,0,0,0,0,0
		dc.b	'TORUS ',0,0,0,0,0,0,0,0,0,0,'ROAD ',0,0,0,0,0,0,0,0,0,0,0
		dc.b	'BIGCUBE ',0,0,0,0,0,0,0,0,'BIGTORUS ',0,0,0,0,0,0,0
		dc.b	'CUBELIVE ',0,0,0,0,0,0,0,'TORUSLIVE ',0,0,0,0,0,0
		dc.b	'ROADLIVE ',0,0,0,0,0,0,0
		dc.b	'BIGCUBELIVE ',0,0,0,0,'BIGTORUSLIVE ',0,0,0
		dc.b	'LINESEHB ',0,0,0,0,0,0,0,'CUBEEHB ',0,0,0,0,0,0,0,0
		dc.b	'TORUSEHB ',0,0,0,0,0,0,0,'ROADEHB ',0,0,0,0,0,0,0,0
		dc.b	'BIGCUBEEHB ',0,0,0,0,0,'BIGTORUSEHB ',0,0,0,0
		dc.b	'LINESNASTY ',0,0,0,0,0,'CUBENASTY ',0,0,0,0,0,0
		dc.b	'TORUSNASTY ',0,0,0,0,0,'ROADNASTY ',0,0,0,0,0,0
		dc.b	'BIGCUBENASTY ',0,0,0,'BIGTORUSNASTY ',0,0
		dc.b	'FILL ',0,0,0,0,0,0,0,0,0,0,0
		dc.b	'IMAGE ',0,0,0,0,0,0,0,0,0,0
		dc.b	'EFFECTS ',0,0,0,0,0,0,0,0
t_fills:	dc.b	' SPANCPU',0,0,0,0,0,0,0,0
		dc.b	' SPANBLT',0,0,0,0,0,0,0,0
		dc.b	' XORCPU',0,0,0,0,0,0,0,0,0
		dc.b	' AREABLT',0,0,0,0,0,0,0,0
		dc.b	' STENCPU',0,0,0,0,0,0,0,0
		dc.b	' STENBLT',0,0,0,0,0,0,0,0
		dc.b	' STENAREA',0,0,0,0,0,0,0
		dc.b	' PATCPU',0,0,0,0,0,0,0,0,0
		dc.b	' PATBLT',0,0,0,0,0,0,0,0,0
		dc.b	' PATAREA',0,0,0,0,0,0,0,0
		dc.b	' BLOCK',0,0,0,0,0,0,0,0,0,0
		dc.b	' BLOCKPAT',0,0,0,0,0,0,0
		dc.b	' SPLIT',0,0,0,0,0,0,0,0,0,0
		dc.b	' SPLITPAT',0,0,0,0,0,0,0
		dc.b	' SHADE10',0,0,0,0,0,0,0,0
		dc.b	' SHADE11',0,0,0,0,0,0,0,0
		dc.b	' SHADE12',0,0,0,0,0,0,0,0
		dc.b	' SHADE13',0,0,0,0,0,0,0,0
		dc.b	' SHADE14',0,0,0,0,0,0,0,0
		dc.b	' SHADE15',0,0,0,0,0,0,0,0
		dc.b	' SHADE16',0,0,0,0,0,0,0,0
		dc.b	' SHADE17',0,0,0,0,0,0,0,0
		dc.b	' SHADE18',0,0,0,0,0,0,0,0
		dc.b	' SHADE19',0,0,0,0,0,0,0,0
		dc.b	' SHADE20',0,0,0,0,0,0,0,0
		dc.b	' SHADE21',0,0,0,0,0,0,0,0
		dc.b	' SHADE22',0,0,0,0,0,0,0,0
		dc.b	' SHADE23',0,0,0,0,0,0,0,0
		dc.b	' SHADE24',0,0,0,0,0,0,0,0
		dc.b	' SHADE25',0,0,0,0,0,0,0,0
t_cpu:		dc.b	'CPU',0
t_blt:		dc.b	'BLITTER',0
t_sync:		dc.b	' SYNC',0
t_free:		dc.b	' FREE',0
t_end:		dc.b	'END',10,0
''' + ('' if not CBMAIN else 'cb_names:\n' + ''.join("\tdc.b\t'%s'\n\tdcb.b\t%d,0\n" % (n, 24 - len(n)) for n in CBN)) + '''		.even
''')
a('emuname:\tdc.b\t\'EMULATOR.TXT\',0')
a('resname:\tdc.b\t\'%s\',0' % ('BLTBNCHF.TXT' if FXONLY else 'BLTBNCH2.TXT'))
a('\t.even')
v = []
for c in CFG: v += list(c)
words('cfgtab', v, 4)
words('sintab', [int(round(256 * math.sin(i * 2 * math.pi / 256))) for i in range(256)])
pr = []
for p in PRESETS: pr += list(p)
bytes_('presets', pr, 8)
words('palettes', [v for row in pal for v in row], 14)
gen_ami3d.data(a, words, bytes_)
gen_shade.ami_data(a, words)
gen_amipages.data(a, CFG)
a('t_fxn:')
for k in range(4 * gen_amifx.NB):
    nm = (' FX%02d%s%s' % (k % gen_amifx.NB, 'CPU' if (k // gen_amifx.NB) & 1 else 'BLT', 'RAS' if k >= 2 * gen_amifx.NB else ''))[:15]
    a('\tdc.b\t\'%s\'%s' % (nm, ',0' * (16 - len(nm))))
for nm, n in (gen_amifx.STUB_BSS if NOFX else gen_amifx.bss_text()): a('%s:\tdcb.b\t%d,0' % (nm, n))
a('\t.even')
gen_shade.ami_levels(a)
for nm, n in gen_shade.AMI_BSS: a('%s:\tdcb.b\t%d,0' % (nm, n))
a('\t.even')
gen_live.data(a, words)
gen_live_road.data(a, words)
a('cpu_kinds:')
for i in range(0, 64, 4): a('\tdc.l\t' + ','.join(ROUT[i:i + 4]))
words('ytab', [y * ROW for y in range(200)])
words('ytab40', [y * 40 for y in range(200)])
words('bittab', [0x8000 >> i for i in range(16)])
a('scrs:\tdc.l\t0,0,0\t\t\t; (scr0, scr1, scr2)')
a('scr0\tequ\tscrs')
a('scr1\tequ\tscrs+4')
a('cops:\tdc.l\t0,0,0')
a('cop0\tequ\tcops')
a('cop1\tequ\tcops+4')
# ---- variables (in the hunk: the code's own data, no BSS hunk)
for name, n in [('execbase', 4), ('dosbase', 4), ('gfxbase', 4), ('mem', 4), ('oldview', 4), ('oldlev3', 4),
                ('oldintena', 2), ('olddma', 2), ('vblcnt', 4), ('v0', 4), ('frames', 4), ('pxall', 4), ('outlen', 4),
                ('drawscr', 4), ('bcfg', 2), ('nosync', 2), ('scene', 2), ('mode', 2), ('nlines', 2), ('tick', 2),
                ('head', 2), ('buf', 2), ('pend', 2), ('shown', 2), ('hcount', 6), ('hhead', 6), ('pyall', 4), ('fill', 2), ('swq', 2), ('lready', 2),
                ('scratch', 4), ('colblk', 4), ('spcol', 4), ('patblk', 4), ('patpl', 4), ('zplanes', 4), ('ehb', 2), ('nasty', 2), ('fillf', 2), ('imgf', 2), ('imgcur', 2), ('bltbase', 12), ('patend', 4), ('sppat', 2), ('ptab', 256)]:
    a('%s:\tdcb.b\t%d,0' % (name, n))
a('\t.even')
a('ring:\tdcb.b\t512*8,0')
a('results_tab:\tdcb.b\t%d,0' % (2 * NC * 16))
a('srcbuf:\tdcb.b\t128,0')
a('numbuf:\tdcb.b\t14,0')
a('outbuf:\tdcb.b\t%d,0' % (2 * NC * 80 + 2048 + 48 * NCB))          # (the results' text: up to about 60 bytes a line - it overflowed at 4096)
a('\t.even')
gen_ami3d.blobs(a)                                  # (last: the frames' and images' own hunks)
if not NOFX:
    a('\t.even')
    a('hk_6_any:')                                  # (FXLAB's effects' frames and tables: a hunk of their own)
    gen_amifx.data(a, words, bytes_)
a('\t.even')
if CBMAIN:                                          # CUBEBOB (run first): its code a hunk of its own, its blitter's tables a chip one
    a(cubebob.ami_module(7, 8))
    a('\t.even')

def source(org):
    import re
    out = []
    for ln in L:                                    # (rmac: 1-2 letter local labels clash with its register names)
        for l2 in ln.split('\n'):
            l2 = re.sub(r'^\.([a-z0-9]{1,2})(:)', r'.x\1\2', l2)
            l2 = re.sub(r'([\t,])\.([a-z0-9]{1,2})(\s*(;.*)?)$', r'\1.x\2\3', l2)
            l2 = re.sub(r'^(\S*\t)bsr(\t[A-Za-z_][A-Za-z_0-9]*)', r'\1jsr\2', l2)   # (the program outgrew 32K: calls to globals absolute)
            out.append(l2)
    s = '\n'.join(out) + '\n'
    return s.replace('\t.68000\n', '\t.68000\n\t.org\t$%x\n' % org, 1)

if __name__ == '__main__':
    here = os.path.dirname(os.path.abspath(__file__))
    open(os.path.join(here, 'ami.s'), 'w').write(source(0))
    print('ami.s', len(L), 'lines')
