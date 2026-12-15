"""CUBEBOB for the STE: the screens in turn (Space: the next, Esc: quit). Before each screen the CPU builds its data
(cb_gen68); then the bench: one more cube every frame while the frames take one VBL; at the first
slower one, one off, that count recorded and held 3 seconds; the same for 2 VBLs, 3 ... up to 10 (50, 25, 16.7 ... 5 Hz); then the
next screen, and at the end the results (shown, and saved as CUBEBOB.TXT).
Masked bobs: per plane two blits, the mask (D AND NOT S) then the plane (D OR S), shifted by SKEW (no pre-shifted
copies: the small bobs' rows 5 words, the 5th 0); each blit the source written, then DST_ADDR, the counts and
HOP/OP/CTRL/SKEW in one MOVEM (CTRL last: it starts the blit). Span rows: each row one blit, a copy, its 4 planes the
blit's 4 lines (DST_YINC back to the next plane), ENDMASK1/3 cutting it to the pixel. The cubes are cleared where
they were drawn two frames ago (one blit a cube). All blits in HOG mode; no interrupts used.
(C) 2026 Francis C Bullen - MIT licence"""
import os
import cb_data as C, cb_gen68 as G

def source(bdir):
    os.makedirs(bdir, exist_ok=True)
    BENCH, BDATA, _ = G.bench(False)
    K = C.KIND; tabs = []; data = []
    import cb_large as L, cb_lasm as A
    labs = set()
    for i, (fx, kind) in enumerate(C.SCREENS):
        pal = C.palette(fx) if kind == 'sm' else L.palette(kind, fx)
        data.append('spal%d:\tdc.w\t%s\n' % (i, ','.join('$%03x' % w for w in pal)))
        nm = C.file_of(fx, kind); lab = 'fn_' + nm.replace('.', '_')
        if lab not in labs: labs.add(lab); data.append('%s:\tdc.b\t"%s",0\n\t.even\n' % (lab, nm))
        ent = G.entry(False) if kind == 'sm' else 14
        tabs.append('\tdc.w\t%d,%d,%d,%d\n\tdc.l\tspal%d,%s' % (C.KINDIDX.index(kind), K[kind]['maxn'],
                    C.NFR['small' if kind == 'sm' else 'large'], K[kind]['maxn'] * ent, i, lab))
    data.append(A.statics(False) + A.frame_tables(False) + '\t.even\n' + A.spantab())
    open(os.path.join(bdir, 'font.bin'), 'wb').write(C.font_bytes())
    draws = MASKED % masked_consts('sm') + ''.join(A.st_draw(k) for k in C.LK if k != 'lm') + A.st_lm()
    import cb_intro as I
    return I.hook(ASM % dict(NSCR=len(C.SCREENS), SCRT='\n'.join(tabs), DATA='\n'.join(data) + G.data() + I.data(False), FONT=os.path.join(bdir, 'font.bin'),
                      GEN=G.code(False) + BENCH + I.asm(False), DRAWS=draws, BDATA=BDATA, WORK=C.work_size(False), MAXPK=max(len(v) for v in C.files().values()) + 16, PTAB=C.PTAB, WD='', MAXC=C.MAXC, TXTLEN=G.text_data(False)[1]['TXTLEN'], NRES=C.NST * len(C.SCREENS)), '.xout')

def masked_consts(kind):
    k = C.KIND[kind]; BWD, H = k['BWD'], k['H']; clrx = 4 * BWD
    return dict(K=kind, H=H, PLB=k['PLB'], CLRX=clrx, CLRYI=160 - 2 * (clrx - 1), DYI=160 - 8 * (BWD - 1), XY=BWD << 16 | H)

ASM = r''';;; CUBEBOB (STE): FXLAB's hall-of-mirrors cubes as masked bobs and as span rows. (C) 2026 Francis C Bullen - MIT
BLT	equ	$ffff8a00
	.text
start:	move.l	4(sp),a5			; the basepage: keep the program, give the rest back
	move.l	12(a5),d0
	add.l	20(a5),d0
	add.l	28(a5),d0
	add.l	#$1100,d0
	move.l	d0,-(sp)
	move.l	a5,-(sp)
	clr.w	-(sp)
	move.w	#$4a,-(sp)			; Mshrink
	trap	#1
	lea	12(sp),sp
	clr.l	-(sp)
	move.w	#$20,-(sp)			; Super
	trap	#1
	addq.l	#6,sp
	move.l	d0,oldsp
	move.w	#4,-(sp)			; Getrez
	trap	#14
	addq.l	#2,sp
	move.w	d0,oldrez
	move.w	#2,-(sp)			; Physbase
	trap	#14
	addq.l	#2,sp
	move.l	d0,oldphys
	lea	$ffff8240.w,a0
	lea	oldpal,a1
	moveq	#15,d0
.xsp:	move.w	(a0)+,(a1)+
	dbra	d0,.xsp
	dc.w	$a000
	dc.w	$a00a				; the mouse hidden
	pea	ikbd_off			; the keyboard processor: no mouse packets (HOG blits hold off its interrupt:
	move.w	#0,-(sp)			;  a packet's bytes lost, the rest read as keys)
	move.w	#25,-(sp)			; Ikbdws
	trap	#14
	addq.l	#8,sp
	move.l	#screens+255,d0			; three screens, 256-byte aligned (one shown, one to be shown, one drawn)
	clr.b	d0
	move.l	d0,scr0
	move.l	d0,drawscr
	add.l	#32000,d0
	move.l	d0,scr1
	add.l	#32000,d0
	move.l	d0,scr2
	move.l	#workmem,work
	move.l	#ptabmem,ptab
	move.l	#pkmem,pkbuf
	clr.w	-(sp)				; low resolution
	move.l	scr0,-(sp)
	move.l	scr0,-(sp)
	move.w	#5,-(sp)			; Setscreen
	trap	#14
	lea	12(sp),sp
	clr.w	scr
.xsc:	bsr	scr_init
	tst.w	quit
	bne	.xout
.xfr:	bsr	do_frame
	bsr	swap
	bsr	adapt
	bsr	keys
	tst.w	quit
	bne.s	.xout
	tst.w	done				; (the stages done: the next screen)
	bne.s	.xnx
	tst.w	skip
	beq.s	.xfr
.xnx:	clr.w	skip
	clr.w	done
	addq.w	#1,scr
	cmp.w	#%(NSCR)d,scr
	blo.s	.xsc
	bsr	showres				; the counts shown and saved; Space again, Esc quit
	tst.w	quit
	bne.s	.xout
	clr.w	scr
	bra.s	.xsc
.xout:	move.w	oldrez,-(sp)			; back: the resolution, the screen, the palette
	move.l	oldphys,-(sp)
	move.l	oldphys,-(sp)
	move.w	#5,-(sp)
	trap	#14
	lea	12(sp),sp
	move.w	#37,-(sp)
	trap	#14
	addq.l	#2,sp
	lea	oldpal,a0
	lea	$ffff8240.w,a1
	moveq	#15,d0
.xrp:	move.w	(a0)+,(a1)+
	dbra	d0,.xrp
	pea	ikbd_on				; the mouse's packets back
	move.w	#0,-(sp)
	move.w	#25,-(sp)
	trap	#14
	addq.l	#8,sp
	dc.w	$a009				; the mouse back
	move.l	oldsp,-(sp)
	move.w	#$20,-(sp)
	trap	#1
	addq.l	#6,sp
	clr.w	-(sp)
	trap	#1

;;; ---- a screen: both screens cleared, its palette, its data built, one cube to start
scr_init:
	lea	BLT,a5
	moveq	#-1,d0
	move.w	d0,$28(a5)			; the end masks: all
	move.l	d0,$2a(a5)
	move.w	#$0000,$3a(a5)			; HOP 0 OP 0: clear
	move.w	#2,$2e(a5)
	move.w	#2,$30(a5)
	move.w	#16000,$36(a5)
	move.l	scr0,$32(a5)
	move.w	#1,$38(a5)
	move.w	#$c000,$3c(a5)
	move.l	scr1,$32(a5)
	move.w	#1,$38(a5)
	move.w	#$c000,$3c(a5)
	move.l	scr2,$32(a5)
	move.w	#1,$38(a5)
	move.w	#$c000,$3c(a5)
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
	lea	$ffff8240.w,a2
	moveq	#15,d0
.xpl:	move.w	(a1)+,(a2)+
	dbra	d0,.xpl
	bsr	gen_screen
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
	move.w	#37,-(sp)			; Vsync
	trap	#14
	addq.l	#2,sp
	move.l	$462.w,lastvb
.xsq:	rts

;;; ---- a screen's file into the buffer (unless it is the one there): GEMDOS
loadpk:	move.l	sname,d0
	cmp.l	lname,d0
	beq.s	.xok
	clr.w	-(sp)
	move.l	d0,-(sp)
	move.w	#$3d,-(sp)			; Fopen
	trap	#1
	addq.l	#8,sp
	tst.w	d0
	bmi.s	.xer
	move.w	d0,fh
	move.l	pkbuf,-(sp)
	move.l	#%(MAXPK)d,-(sp)
	move.w	fh,-(sp)
	move.w	#$3f,-(sp)			; Fread
	trap	#1
	lea	12(sp),sp
	move.w	fh,-(sp)
	move.w	#$3e,-(sp)			; Fclose
	trap	#1
	addq.l	#4,sp
	move.l	sname,lname
.xok:	rts
.xer:	move.w	#1,quit				; (no file: the end)
	move.w	#1,cbstat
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
digits:	lea	4*160(a6),a2			; the count, the recorded counts: row 4
	bra	header

;;; d6 characters from (a0)+ at column d1 of the row at a2: 8 x 8, colour 15 on 0, the 4 planes
puts:	subq.w	#1,d6
.xc:	moveq	#0,d0
	move.b	(a0)+,d0
	sub.w	#32,d0
	lsl.w	#3,d0
	lea	font,a1
	add.w	d0,a1
	move.w	d1,d2
	lsr.w	#1,d2
	lsl.w	#3,d2
	move.w	d1,d3
	and.w	#1,d3
	add.w	d3,d2
	lea	0(a2,d2.w),a3
	moveq	#7,d7
.xr:	move.b	(a1)+,d0
	move.b	d0,(a3)
	move.b	d0,2(a3)
	move.b	d0,4(a3)
	move.b	d0,6(a3)
	lea	160(a3),a3
	dbra	d7,.xr
	addq.w	#1,d1
	dbra	d6,.xc
	rts

now:	move.l	$462.w,d0			; the time: the system's VBL count
	rts

;;; ---- the results: drawn, shown, saved (CUBEBOB.TXT); Space: again, Esc: quit
showres:
	bsr	filltxt
	lea	BLT,a5
	moveq	#-1,d0
	move.w	d0,$28(a5)
	move.l	d0,$2a(a5)
	move.w	#$0000,$3a(a5)
	move.w	#2,$2e(a5)
	move.w	#2,$30(a5)
	move.w	#16000,$36(a5)
	move.l	drawscr,$32(a5)
	move.w	#1,$38(a5)
	move.w	#$c000,$3c(a5)
	lea	$ffff8240.w,a0
	move.w	#$000,(a0)
	move.w	#$fff,30(a0)
	move.l	drawscr,a6
	bsr	drawtxt
	bsr	swap
	clr.w	-(sp)				; Fcreate
	pea	fname
	move.w	#$3c,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.w	d0
	bmi.s	.xnf
	move.w	d0,fh
	pea	txt				; Fwrite
	move.l	#%(TXTLEN)d,-(sp)
	move.w	fh,-(sp)
	move.w	#$40,-(sp)
	trap	#1
	lea	12(sp),sp
	move.w	fh,-(sp)			; Fclose
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
.xnf:	move.w	#37,-(sp)			; Vsync
	trap	#14
	addq.l	#2,sp
	bsr	keys
	tst.w	quit
	bne.s	.xrr
	tst.w	skip
	beq.s	.xnf
	clr.w	skip
	lea	results,a0			; (again: the counts cleared)
	move.w	#%(NRES)d-1,d0
.xcr:	clr.w	(a0)+
	dbra	d0,.xcr
.xrr:	rts

;;; ---- the frame shown from the next VBL (the low byte last), then waited for; vbs: the VBLs it took. Three screens: the
;;;      timed windows do not wait, so the next frame is drawn into the screen shown before the last one - off screen
;;;      once a VBL has passed since that flip (waited for only if two frames came inside one VBL)
swap:	move.l	drawscr,d0
	lsr.l	#8,d0
	move.b	d0,$ffff8203.w
	lsr.w	#8,d0
	move.b	d0,$ffff8201.w			; (the low byte: 0 - the screens 256-byte aligned; writing the high and
					; mid bytes clears it on an STE; an ST, a Mega ST have none)
	move.l	$462.w,d2			; (this flip's VBL)
	tst.w	phase				; (the timed window: free-running - the next frame at once, the frames counted)
	bne.s	.xfre
	move.w	#37,-(sp)			; Vsync
	trap	#14
	addq.l	#2,sp
	moveq	#-1,d2				; (taken)
	bra.s	.xfl
.xfre:	cmp.l	pflip,d2			; the last flip taken? (a VBL since it)
	bne.s	.xfl
.xfw:	cmp.l	$462.w,d2
	beq.s	.xfw
.xfl:	move.l	d2,pflip
	move.l	$462.w,d0
	move.l	d0,d1
	sub.l	lastvb,d0
	move.l	d1,lastvb
	move.w	d0,vbs
	move.w	bufi,d0				; the next screen: 0, 1, 2, 0 ...
	addq.w	#1,d0
	cmp.w	#3,d0
	blo.s	.xs1
	moveq	#0,d0
.xs1:	move.w	d0,bufi
	lsl.w	#2,d0
	lea	scr0,a0
	move.l	0(a0,d0.w),drawscr
	addq.w	#1,t
	and.w	#255,t
	addq.w	#1,fc
	rts


;;; ---- keys: Space the next screen, Esc quit
keys:	move.w	#2,-(sp)			; Bconstat(console)
	move.w	#1,-(sp)
	trap	#13
	addq.l	#4,sp
	tst.w	d0
	beq.s	.xkk
	move.w	#2,-(sp)			; Bconin
	move.w	#2,-(sp)
	trap	#13
	addq.l	#4,sp
	swap	d0
	cmp.b	#$01,d0
	bne.s	.xk1
	move.w	#1,quit
.xk1:	cmp.b	#$39,d0
	bne.s	.xkk
	move.w	#1,skip
.xkk:	rts
%(GEN)s
	.data
scrtab:
%(SCRT)s
fname:	dc.b	'CUBEBOB.TXT',0
ikbd_off:	dc.b	$12
ikbd_on:	dc.b	$08
	.even
	.even
%(BDATA)sfont:	.incbin	"%(FONT)s"
	.even
%(DATA)s
	.bss
oldsp:	ds.l	1
oldphys:	ds.l	1
oldrez:	ds.w	1
oldpal:	ds.w	16
scr0:	ds.l	1
scr1:	ds.l	1
scr2:	ds.l	1
pflip:	ds.l	1
drawscr:	ds.l	1
lastvb:	ds.l	1
holdst:	ds.l	1
stage:	ds.w	1
phase:	ds.w	1
done:	ds.w	1
fh:	ds.w	1
work:	ds.l	1
ptab:	ds.l	1
pkbuf:	ds.l	1
sname:	ds.l	1
lname:	ds.l	1
srcp:	ds.l	1
frp:	ds.l	64
rcnt:	ds.w	1
cx:	ds.w	1
cy:	ds.w	1
clev:	ds.w	1
cs:	ds.w	1
ycon:	ds.w	1
rlim:	ds.w	1
hcc:	ds.w	1
hlc:	ds.w	1
irr:	ds.w	1
lax:	ds.w	1
lbounce:	ds.w	1
lwob:	ds.w	1
br0:	ds.w	1
br1:	ds.w	1
bg0:	ds.w	1
bg1:	ds.w	1
irp:	ds.l	1
ghp:	ds.l	1
shp:	ds.l	1
cons:	ds.l	1
mrow:	ds.l	1
rrow:	ds.l	1
bmodv:	ds.w	1
mbuf:	ds.w	16
scr:	ds.w	1
kind:	ds.w	1
maxn:	ds.w	1
nfr:	ds.w	1
posstr:	ds.w	1
nbob:	ds.w	1
frozen:	ds.w	1
fc:	ds.w	1
t:	ds.w	1
vbs:	ds.w	1
bufi:	ds.w	1
quit:	ds.w	1
cbstat:	ds.w	1
skip:	ds.w	1
pcnt:	ds.w	3
plist:	ds.b	3*256*8
rem:	ds.w	1
blk:	ds.w	1
orbuf:	ds.w	8
rawbuf:	ds.w	140*32
screens:	ds.b	96256
workmem:	ds.b	%(WORK)d
ptabmem:	ds.b	%(PTAB)d
pkmem:	ds.b	%(MAXPK)d
'''

MASKED = r'''
;;; ---- masked bobs (%(K)s): per plane the mask blit and the plane blit, streamed
draw_%(K)s:
	lea	BLT,a5
	move.l	drawscr,a6
	bsr	cubes
	bsr	bclear
	move.w	nbob,(a0)
	move.w	#2,$20(a5)			; the source: a row after a row, plane after plane
	move.w	#2,$22(a5)
	move.w	#8,$2e(a5)			; the screen: every 4th word, the next row
	move.w	#%(DYI)d,$30(a5)
	move.l	#%(XY)d,d4			; X_COUNT, Y_COUNT
	move.l	#$02040000,d5			; HOP 2, OP 4: D AND NOT S (the mask)
	move.l	#$02070000,d6			; HOP 2, OP 7: D OR S (the plane)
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
	move.l	2(a2),(a1)+			; (the record: the frame)
	addq.l	#2,a1
	lea	0(a6,d0.w),a3
	move.l	a3,d2				; DST_ADDR
	move.w	(a2)+,d5			; CTRL (BUSY, HOG), SKEW
	move.w	d5,d6
	move.l	(a2)+,a0			; the mask; then the planes
	lea	%(PLB)d(a0),a3
	move.l	a0,$24(a5)
	movem.l	d2/d4/d5,$32(a5)
	move.l	a3,$24(a5)
	movem.l	d2/d4/d6,$32(a5)
	lea	%(PLB)d(a3),a3
	addq.l	#2,d2
	move.l	a0,$24(a5)
	movem.l	d2/d4/d5,$32(a5)
	move.l	a3,$24(a5)
	movem.l	d2/d4/d6,$32(a5)
	lea	%(PLB)d(a3),a3
	addq.l	#2,d2
	move.l	a0,$24(a5)
	movem.l	d2/d4/d5,$32(a5)
	move.l	a3,$24(a5)
	movem.l	d2/d4/d6,$32(a5)
	lea	%(PLB)d(a3),a3
	addq.l	#2,d2
	move.l	a0,$24(a5)
	movem.l	d2/d4/d5,$32(a5)
	move.l	a3,$24(a5)
	movem.l	d2/d4/d6,$32(a5)
	dbra	d7,.xbb
	addq.w	#1,blk
	tst.w	rem
	bne	.xbk
	bra	digits
'''
