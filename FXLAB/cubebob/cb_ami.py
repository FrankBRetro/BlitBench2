"""CUBEBOB for the A500: the screens in turn (the right mouse button: the next; the left: quit). Before each screen
the CPU builds its data (cb_gen68); then the bench: one more cube every frame while the frames take one vertical blank; at the
first slower one, one off, that count recorded and held 3 seconds; the same for 2, 3 ... up to 10 (50, 25, 16.7 ... 5 Hz); then the
next screen, and at the end the results (shown; saved as CUBEBOB.TXT on quitting). Time and the frames' vertical
blanks by CIA-A's count of vertical syncs (no interrupts). The screen's 4 planes are separate bitmaps (8000 bytes each, not interleaved: a mask
is one plane, not four). Masked bobs: per plane one blit, A the mask, B the plane, C and D the screen (D = A ? B : C,
minterm $CA), shifted by ASH / BSH (the small bobs' rows 5 words, the 5th 0, as the STE's); BLTCON0/1 once a cube,
then each blit C, B, A, D in one MOVEM and BLTSIZE. Span rows: each row one blit, B the row, C and D the screen, A
a constant $FFFF cut by the first and last word masks (the pixels outside kept: C is read), its 4 planes the blit's
4 lines (the modulo 8000 - 2n: the next plane). Cleared where they were drawn two frames ago (a blit a plane).
Blitter nasty on, as the STE's HOG mode; no interrupts. (C) 2026 Francis C Bullen - MIT licence"""
import os
import cb_data as C, cb_gen68 as G

EQU = dict(CUSTOM=0xdff000, DMACONR=0x002, VPOSR=0x004, POTGOR=0x016, INTENAR=0x01c, BLTCON0=0x040, BLTCON1=0x042,
           BLTAFWM=0x044, BLTCPT=0x048, BLTBPT=0x04c, BLTAPT=0x050, BLTDPT=0x054, BLTSIZE=0x058, BLTCMOD=0x060,
           BLTBMOD=0x062, BLTAMOD=0x064, BLTDMOD=0x066, BLTADAT=0x074, BLTBDAT=0x072, COP1LC=0x080, COPJMP1=0x088, DMACON=0x096,
           INTENA=0x09a, INTREQ=0x09c)
LVO = dict(_LVOOpen=-30, _LVOClose=-36, _LVORead=-42, _LVOWrite=-48, _LVOForbid=-132, _LVOPermit=-138, _LVOAllocMem=-198, _LVOFreeMem=-210, _LVOCloseLibrary=-414,
           _LVOOpenLibrary=-552, _LVOLoadView=-222, _LVOWaitTOF=-270)
_n = [0]
def bw():
    _n[0] += 1; l = '.xw%d' % _n[0]
    return '\tbtst\t#6,DMACONR(a5)\n%s:\tbtst\t#6,DMACONR(a5)\n\tbne.s\t%s\n' % (l, l)
def ste2ami(w):
    f = lambda v: ((v & 7) << 1) | (v >> 3)            # (the STE's nibble: the low bit on top - undone)
    return (f(w >> 8 & 15) << 8) | (f(w >> 4 & 15) << 4) | f(w & 15)

def source(bdir, org=0):
    os.makedirs(bdir, exist_ok=True)
    BENCH, BDATA, BK = G.bench(True)
    K = C.KIND; tabs = []; data = []
    import cb_large as L, cb_lasm as A
    labs = set()
    for i, (fx, kind) in enumerate(C.SCREENS):
        pal = C.palette(fx) if kind == 'sm' else L.palette(kind, fx)
        data.append('spal%d:\tdc.w\t%s\n' % (i, ','.join('$%03x' % ste2ami(w) for w in pal)))
        nm = C.file_of(fx, kind); lab = 'fn_' + nm.replace('.', '_')
        if lab not in labs: labs.add(lab); data.append('%s:\tdc.b\t"%s",0\n\t.even\n' % (lab, nm))
        ent = G.entry(True) if kind == 'sm' else 14
        tabs.append('\tdc.w\t%d,%d,%d,%d\n\tdc.l\tspal%d,%s' % (C.KINDIDX.index(kind), K[kind]['maxn'],
                    C.NFR['small' if kind == 'sm' else 'large'], K[kind]['maxn'] * ent, i, lab))
    chipdata = A.statics(True) + A.frame_tables(True) + 'mbuf:\tdcb.w\t16,0\n'   # (the blitter reads these: chip)
    open(os.path.join(bdir, 'font.bin'), 'wb').write(C.font_bytes())
    draws = ''
    for kind in ('sm',):
        k = K[kind]; BWD, H = k['BWD'], k['H']
        d = dict(K=kind, PLB=k['PLB'], DMOD=40 - 2 * BWD, SIZE=H << 6 | BWD)
        draws += MASKED % dict(d, CLR=clear(BWD, H), W1=bw(), W2=bw(), W3=bw(), W4=bw(), W5=bw(), W6=bw())
    import cb_lasm as A
    draws += ''.join(A.ami_draw(k) for k in C.LK if k != 'lm') + A.ami_lm()
    cop = lambda n: ('cop%d:\tdc.w\t$008e,$2c81,$0090,$f4c1,$0092,$0038,$0094,$00d0\n'
                     '\tdc.w\t$0108,0,$010a,0,$0100,$4200,$0102,0,$0104,0,$01fc,0\n'
                     'copb%d:\tdc.w\t$00e0,0,$00e2,0,$00e4,0,$00e6,0,$00e8,0,$00ea,0,$00ec,0,$00ee,0\n'
                     'copc%d:\tdc.w\t%s\n\tdc.w\t$ffff,$fffe\n') % (n, n, n, ','.join('$%04x,0' % (0x180 + 2 * i) for i in range(16)))
    import cb_intro as I
    return I.hook(ASM % dict(ORG=org, TAIL=chipdata, HDR=''.join('%s\t\tequ\t$%x\n' % kv for kv in EQU.items()) + ''.join('%s\tequ\t%d\n' % kv for kv in LVO.items()),
                      NSCR=len(C.SCREENS), SCRT='\n'.join(tabs), DATA='\n'.join(data) + G.data() + I.data(True), FONT=os.path.join(bdir, 'font.bin'),
                      GEN=G.code(True) + BENCH + I.asm(True), DRAWS=draws, BDATA=BDATA, TXTLEN=BK['TXTLEN'], NRES=C.NST * len(C.SCREENS), WORK=C.work_size(True), MAXPK=max(len(v) for v in C.files().values()) + 16, PTAB=C.PTAB, COPS=cop(0) + cop(1) + cop(2),
                      SPCLR=clear(8, 140), WD=bw(), MAXC=C.MAXC, W9=bw(), W10=bw(), W1=bw(), W2=bw(), W3=bw(), W4=bw(), W5=bw(), W6=bw(), W7=bw(), W8=bw(), W11=bw()), '.xqt')

def clear(BWD, H):
    return '\tbsr\tbclear\t\t\t\t; where they were: each box cleared\n'

ASM = r''';;; CUBEBOB (A500): FXLAB's hall-of-mirrors cubes as masked bobs and as span rows. (C) 2026 Francis C Bullen - MIT
	.68000
	.org	$%(ORG)x
%(HDR)s
start:	movem.l	d1-d7/a0-a6,-(sp)
	move.l	4.w,a6
	lea	gfxname,a1
	moveq	#0,d0
	jsr	_LVOOpenLibrary(a6)
	move.l	d0,gfxbase
	beq	.xno
	move.l	#96000,d0			; the three screens: chip, cleared
	move.l	#$10002,d1
	jsr	_LVOAllocMem(a6)
	move.l	d0,mem
	beq	.xng
	move.l	#%(WORK)d,d0			; the work area (a screen's frames, built): chip
	move.l	#$10002,d1
	jsr	_LVOAllocMem(a6)
	move.l	d0,work
	beq	.xnw
	move.l	#%(PTAB)d,d0			; the path table: any memory (the CPU reads it)
	move.l	#$10001,d1
	jsr	_LVOAllocMem(a6)
	move.l	d0,ptab
	beq	.xnp
	move.l	#%(MAXPK)d,d0			; the screens' files: read into any memory
	move.l	#$10001,d1
	jsr	_LVOAllocMem(a6)
	move.l	d0,pkbuf
	beq	.xnk
	lea	dosname,a1
	moveq	#0,d0
	jsr	_LVOOpenLibrary(a6)
	move.l	d0,dosbase
	beq	.xnd
	bsr	cb_init
	bsr	takeover
	clr.w	scr
.xsc:	bsr	scr_init
	tst.w	quit
	bne	.xqt
.xfr:	bsr	do_frame
	bsr	flip
	bsr	adapt
	btst	#6,$bfe001			; the left button: quit
	beq.s	.xqt
	tst.w	done				; (the stages done: the next screen)
	bne.s	.xnx
	btst	#2,CUSTOM+POTGOR		; the right button: the next screen
	bne.s	.xfr
.xrw:	btst	#2,CUSTOM+POTGOR
	beq.s	.xrw
.xnx:	clr.w	done
	addq.w	#1,scr
	cmp.w	#%(NSCR)d,scr
	blo.s	.xsc
	bsr	showres				; the counts shown; the right button again, the left quit
	tst.w	quit
	bne.s	.xqt
	clr.w	scr
	bra.s	.xsc
.xqt:	bsr	giveback
	bsr	savetxt				; (the results saved: CUBEBOB.TXT)
	move.l	4.w,a6
	move.l	dosbase,a1
	jsr	_LVOCloseLibrary(a6)
.xnd:	move.l	4.w,a6
	move.l	pkbuf,a1
	move.l	#%(MAXPK)d,d0
	jsr	_LVOFreeMem(a6)
.xnk:	move.l	4.w,a6
	move.l	ptab,a1
	move.l	#%(PTAB)d,d0
	jsr	_LVOFreeMem(a6)
.xnp:	move.l	4.w,a6
	move.l	work,a1
	move.l	#%(WORK)d,d0
	jsr	_LVOFreeMem(a6)
.xnw:	move.l	4.w,a6
	move.l	mem,a1
	move.l	#96000,d0
	jsr	_LVOFreeMem(a6)
.xng:	move.l	4.w,a6
	move.l	gfxbase,a1
	jsr	_LVOCloseLibrary(a6)
.xno:	movem.l	(sp)+,d1-d7/a0-a6
	moveq	#0,d0
	rts

;;; ---- the screens (4 planes, 8000 bytes each) in the copper lists; the work area after them
cb_init:
	move.l	mem,d0
	move.l	d0,scrs
	lea	copb0,a0
	bsr	setbpl
	add.l	#32000,d0
	move.l	d0,scrs+4
	lea	copb1,a0
	bsr	setbpl
	add.l	#32000,d0
	move.l	d0,scrs+8
	lea	copb2,a0
	bsr	setbpl
	clr.w	bufi				; (drawn first: the first screen - the page before
	move.l	scrs,drawscr			;  the first test draws there)
	move.l	#cop0,drawcop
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

;;; ---- a screen: both screens cleared, its palette in both copper lists, its data built, one cube to start
scr_init:
	lea	CUSTOM,a5
%(W1)s	move.l	#$01000000,BLTCON0(a5)
	move.w	#0,BLTDMOD(a5)
	move.l	scrs,BLTDPT(a5)
	move.w	#(400<<6)|40,BLTSIZE(a5)
%(W2)s	move.l	scrs+4,BLTDPT(a5)
	move.w	#(400<<6)|40,BLTSIZE(a5)
%(W11)s	move.l	scrs+8,BLTDPT(a5)
	move.w	#(400<<6)|40,BLTSIZE(a5)
	move.w	scr,d0
	lsl.w	#4,d0
	lea	scrtab,a0
	add.w	d0,a0
	move.w	(a0)+,kind
	move.w	(a0)+,maxn
	move.w	(a0)+,nfr
	move.w	(a0)+,posstr
	move.l	(a0)+,a1
	move.l	(a0)+,sname
	move.l	a1,-(sp)
	bsr	loadpk				; (its file: read, unless already)
	move.l	(sp)+,a1
	move.l	pkbuf,srcp
	tst.w	quit
	bne	.xsq
	lea	copc0,a2
	lea	copc1,a3
	lea	copc2,a4
	moveq	#15,d0
.xpl:	move.w	(a1),2(a2)
	move.w	(a1),2(a3)
	move.w	(a1)+,2(a4)
	addq.l	#4,a2
	addq.l	#4,a3
	addq.l	#4,a4
	dbra	d0,.xpl
%(W3)s	bsr	gen_screen
	move.w	scr,d0				; (this screen's counts: none yet)
	mulu	#20,d0
	lea	results,a0
	add.w	d0,a0
	moveq	#10-1,d0
.xrc:	clr.w	(a0)+
	dbra	d0,.xrc
	move.w	#1,stage
	clr.w	phase
	clr.w	done
	move.w	#1,nbob
	clr.w	frozen
	clr.w	fc
	clr.w	t
	clr.l	pcnt
	clr.w	pcnt+4
	clr.w	bufi
	move.l	scrs,drawscr
	move.l	#cop0,drawcop
	bsr	tod
	move.l	d0,lasttod
.xsq:	rts
now:	bra.s	tod

;;; ---- a screen's file into the buffer (unless it is the one there): the machine given back to AmigaDOS meanwhile
loadpk:	move.l	sname,d0
	cmp.l	lname,d0
	beq.s	.xok
	movem.l	d2-d7/a2-a6,-(sp)
	bsr	giveback
	move.l	dosbase,a6
	move.l	sname,d1
	move.l	#1005,d2			; MODE_OLDFILE
	jsr	_LVOOpen(a6)
	move.l	d0,d4
	beq.s	.xer
	move.l	d4,d1
	move.l	pkbuf,d2
	move.l	#%(MAXPK)d,d3
	jsr	_LVORead(a6)
	move.l	d4,d1
	jsr	_LVOClose(a6)
	move.l	sname,lname
	bra.s	.xtk
.xer:	move.w	#1,quit				; (no file: the end)
.xtk:	bsr	takeover
	movem.l	(sp)+,d2-d7/a2-a6
.xok:	rts

;;; CIA-A's time of day: the vertical syncs counted by the hardware (no interrupts needed), 24 bits in d0
tod:	moveq	#0,d0
	move.b	$bfea01,d0			; (the high byte read first: the count latched till the low byte is read)
	lsl.l	#8,d0
	move.b	$bfe901,d0
	lsl.l	#8,d0
	move.b	$bfe801,d0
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
%(W4)s	move.w	INTENAR(a5),oldint
	move.w	DMACONR(a5),olddma
	move.w	#$7fff,INTENA(a5)		; (no interrupts: the frame waits on the beam)
	move.w	#$7fff,INTREQ(a5)
	move.w	#$7fff,DMACON(a5)
	move.l	#cop0,COP1LC(a5)
	move.w	d0,COPJMP1(a5)
	move.w	#$87c0,DMACON(a5)		; master, nasty, bitplanes, copper, blitter (no sprites)
	rts

giveback:
	lea	CUSTOM,a5
%(W5)s	move.w	#$7fff,DMACON(a5)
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

do_frame:
	move.w	kind,d0
	lsl.w	#2,d0
	lea	dtab,a0
	move.l	0(a0,d0.w),a0
	jmp	(a0)
dtab:
	dc.l	draw_sm
	dc.l	draw_sp
	dc.l	draw_lm
	dc.l	draw_gh
	dc.l	draw_wb
	dc.l	draw_xo
	dc.l	draw_rf
	dc.l	draw_ir
	dc.l	draw_sh
	dc.l	draw_sn
	dc.l	draw_rl

;;; the counts and offsets of this buffer's cubes (two frames ago): a0, a1
cubes:	move.w	bufi,d0
	add.w	d0,d0
	lea	pcnt,a0
	add.w	d0,a0
	lsl.w	#8,d0
	lsl.w	#2,d0
	lea	plist,a1
	add.w	d0,a1
	rts
%(DRAWS)s
digits:
%(WD)s	lea	4*40(a6),a2			; the count, the recorded counts: row 4
	bra	header

;;; d6 characters from (a0)+ at column d1 of the row at a2: 8 x 8, colour 15 on 0, the 4 planes
puts:	subq.w	#1,d6
.xc:	moveq	#0,d0
	move.b	(a0)+,d0
	sub.w	#32,d0
	lsl.w	#3,d0
	lea	font,a1
	add.w	d0,a1
	lea	0(a2,d1.w),a3
	moveq	#7,d7
.xr:	move.b	(a1)+,d0
	move.b	d0,(a3)
	move.b	d0,8000(a3)
	move.b	d0,16000(a3)
	move.b	d0,24000(a3)
	lea	40(a3),a3
	dbra	d7,.xr
	addq.w	#1,d1
	dbra	d6,.xc
	rts

;;; ---- the results: drawn and shown; the right button again (the counts cleared), the left quit
showres:
	bsr	filltxt
	lea	CUSTOM,a5
%(W9)s	move.l	#$01000000,BLTCON0(a5)
	move.w	#0,BLTDMOD(a5)
	move.l	drawscr,BLTDPT(a5)
	move.w	#(400<<6)|40,BLTSIZE(a5)
	lea	copc0,a0
	lea	copc1,a1
	move.w	#$000,2(a0)
	move.w	#$000,2(a1)
	move.w	#$fff,62(a0)
	move.w	#$fff,62(a1)
	move.w	#$000,copc2+2
	move.w	#$fff,copc2+62
	move.l	drawscr,a6
%(W10)s	bsr	drawtxt
	bsr	flip
	move.w	#1,resok
.xwt:	btst	#6,$bfe001
	beq.s	.xq
	btst	#2,CUSTOM+POTGOR
	bne.s	.xwt
.xwr:	btst	#2,CUSTOM+POTGOR
	beq.s	.xwr
	lea	results,a0
	move.w	#%(NRES)d-1,d0
.xcr:	clr.w	(a0)+
	dbra	d0,.xcr
	rts
.xq:	move.w	#1,quit
	rts

;;; ---- the results saved (after the machine is given back): CUBEBOB.TXT
savetxt:
	tst.w	resok
	beq.s	.xno
	move.l	4.w,a6
	lea	dosname,a1
	moveq	#0,d0
	jsr	_LVOOpenLibrary(a6)
	tst.l	d0
	beq.s	.xno
	move.l	d0,a6
	move.l	#fname,d1
	move.l	#1006,d2			; MODE_NEWFILE
	jsr	_LVOOpen(a6)
	move.l	d0,d4
	beq.s	.xcl
	move.l	d4,d1
	move.l	#txt,d2
	move.l	#%(TXTLEN)d,d3
	jsr	_LVOWrite(a6)
	move.l	d4,d1
	jsr	_LVOClose(a6)
.xcl:	move.l	a6,a1
	move.l	4.w,a6
	jsr	_LVOCloseLibrary(a6)
.xno:	rts

;;; ---- the frame drawn: shown from the next vertical blank (its copper list), then the beam waited for (line 250)
flip:	lea	CUSTOM,a5
.xbw:	btst	#6,DMACONR(a5)
	bne.s	.xbw
	move.l	drawcop,COP1LC(a5)
	tst.w	phase				; (the timed window: free-running - the next frame at once, the frames counted)
	bne.s	.xfre
	moveq	#0,d2				; the vertical blanks since the frame began: 1 - less than a frame
.xvw:	btst	#5,$1f(a5)
	beq.s	.xnv
	addq.w	#1,d2
	move.w	#$0020,INTREQ(a5)
.xnv:	move.l	VPOSR(a5),d0
	lsr.l	#8,d0
	and.w	#$1ff,d0
	cmp.w	#250,d0
	bne.s	.xvw
	tst.w	d2
	beq.s	.xvw
	moveq	#-1,d0				; (taken)
	move.l	d0,pflip
	bra.s	.xfv
.xfre:	bsr	tod				; three screens: the next frame drawn into the one shown before the last flip -
	cmp.l	pflip,d0			;  off screen once a vertical blank has passed since that flip (waited for only
	bne.s	.xfo				;  if two frames came inside one)
.xfw:	move.l	d0,-(sp)
	bsr	tod
	cmp.l	(sp)+,d0
	beq.s	.xfw
	subq.l	#1,d0				; (the flip's: before it)
.xfo:	move.l	d0,pflip
.xfv:	bsr	tod				; the frame's vertical blanks: CIA-A's count since the last flip (a long
	move.l	d0,d1				; frame latches only one VERTB)
	sub.l	lasttod,d0
	and.l	#$ffffff,d0
	move.l	d1,lasttod
	bne.s	.xv1
	moveq	#1,d0
.xv1:	move.w	d0,vbs
swapbuf:
	move.w	bufi,d0				; the next screen: 0, 1, 2, 0 ...
	addq.w	#1,d0
	cmp.w	#3,d0
	blo.s	.xs1
	moveq	#0,d0
.xs1:	move.w	d0,bufi
	lsl.w	#2,d0
	lea	scrs,a0
	move.l	0(a0,d0.w),drawscr
	lea	cops,a0
	move.l	0(a0,d0.w),drawcop
	addq.w	#1,t
	and.w	#255,t
	addq.w	#1,fc
	rts

%(GEN)s
gfxname:	dc.b	'graphics.library',0
dosname:	dc.b	'dos.library',0
fname:	dc.b	'CUBEBOB.TXT',0
	.even
gfxbase:	dc.l	0
mem:	dc.l	0
oldview:	dc.l	0
oldint:	dc.w	0
olddma:	dc.w	0
scrs:	dc.l	0,0,0
cops:	dc.l	cop0,cop1,cop2
pflip:	dc.l	0
drawscr:	dc.l	0
drawcop:	dc.l	0
work:	dc.l	0
ptab:	dc.l	0
pkbuf:	dc.l	0
sname:	dc.l	0
lname:	dc.l	0
dosbase:	dc.l	0
srcp:	dc.l	0
lasttod:	dc.l	0
holdst:	dc.l	0
stage:	dc.w	0
phase:	dc.w	0
done:	dc.w	0
quit:	dc.w	0
resok:	dc.w	0
frp:	dcb.l	64,0
rcnt:	dc.w	0
cx:	dc.w	0
cy:	dc.w	0
clev:	dc.w	0
cs:	dc.w	0
ycon:	dc.w	0
rlim:	dc.w	0
hcc:	dc.w	0
hlc:	dc.w	0
irr:	dc.w	0
lax:	dc.w	0
lbounce:	dc.w	0
lwob:	dc.w	0
br0:	dc.w	0
br1:	dc.w	0
bg0:	dc.w	0
bg1:	dc.w	0
irp:	dc.l	0
ghp:	dc.l	0
shp:	dc.l	0
cons:	dc.l	0
mrow:	dc.l	0
rrow:	dc.l	0
bmodv:	dc.w	0
scr:	dc.w	0
kind:	dc.w	0
maxn:	dc.w	0
nfr:	dc.w	0
posstr:	dc.w	0
nbob:	dc.w	0
frozen:	dc.w	0
fc:	dc.w	0
t:	dc.w	0
vbs:	dc.w	0
bufi:	dc.w	0
pcnt:	dc.w	0,0,0
plist:	dcb.w	3072,0
rem:	dc.w	0
blk:	dc.w	0
orbuf:	dcb.w	8,0
scrtab:
%(SCRT)s
%(BDATA)sfont:	.incbin	"%(FONT)s"
	.even
%(DATA)s
rawbuf:	dcb.w	140*32,0
hk_1_chip:
%(COPS)s
%(TAIL)s'''

MASKED = r'''
;;; ---- masked bobs (%(K)s): per plane A the mask, B the plane, C / D the screen - streamed
draw_%(K)s:
	lea	CUSTOM,a5
	move.l	drawscr,a6
	bsr	cubes
%(CLR)s	move.w	nbob,(a0)
%(W1)s	move.l	#-1,BLTAFWM(a5)
	move.l	#%(DMOD)d<<16,BLTCMOD(a5)	; C: the screen's modulo, B: 0
	move.l	#%(DMOD)d,BLTAMOD(a5)		; A: 0, D: the screen's
	move.w	#%(SIZE)d,d6
	move.w	nbob,rem			; the cubes, a block at a time (a block: the path table's width)
	clr.w	blk
.xbk:	move.w	blk,d0				; this block's paths: BLKPH frames on per block
	mulu	#37,d0
	add.w	t,d0
	and.w	#255,d0
	mulu	posstr,d0
	move.l	ptab,a2
	add.l	d0,a2
	move.w	rem,d7
	cmp.w	maxn,d7
	bls.s	.xbn
	move.w	maxn,d7
.xbn:	sub.w	d7,rem
	subq.w	#1,d7
.xbb:	move.w	(a2)+,d0			; the offset
	move.w	d0,(a1)+
	move.l	4(a2),(a1)+			; (the record: the frame)
	addq.l	#2,a1
	lea	0(a6,d0.w),a3
	move.l	a3,d2				; C (and D)
	move.l	(a2)+,d1			; BLTCON0, BLTCON1
	move.l	(a2)+,d4			; A: the mask
	move.l	d4,d3
	add.l	#%(PLB)d,d3			; B: plane 0
	move.l	d2,d5
%(W2)s	move.l	d1,BLTCON0(a5)
	movem.l	d2-d5,BLTCPT(a5)
	move.w	d6,BLTSIZE(a5)
	add.l	#8000,d2
	add.l	#%(PLB)d,d3
	move.l	d2,d5
%(W3)s	movem.l	d2-d5,BLTCPT(a5)
	move.w	d6,BLTSIZE(a5)
	add.l	#8000,d2
	add.l	#%(PLB)d,d3
	move.l	d2,d5
%(W4)s	movem.l	d2-d5,BLTCPT(a5)
	move.w	d6,BLTSIZE(a5)
	add.l	#8000,d2
	add.l	#%(PLB)d,d3
	move.l	d2,d5
%(W5)s	movem.l	d2-d5,BLTCPT(a5)
	move.w	d6,BLTSIZE(a5)
	dbra	d7,.xbb
	addq.w	#1,blk
	tst.w	rem
	bne	.xbk
	bra	digits
'''
