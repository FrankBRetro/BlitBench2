"""BLTBNCHC: CUBEBOB for BlitBench 2 on the A500 - run first by the boot, on its own (with BLTBNCH2's frames loaded too
the chip run's 1M chip + 512K slow can't hold CUBEBOB's screens). Every screen once, unattended; its counts to the CLI
and BLTBNCHC.TXT ("CUBEBOB <shape> <pass>", the bobs on screen at each stage (1 .. 10 VBLs), each stage's timed window's frames, its VBLs, where the code ran, END), which
compare.py reads with BLTBNCH2's. (C) 2026 Francis C Bullen - MIT licence"""
import os, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(here))
import cubebob
from version import VERSION, DATE
C = cubebob.data()
NAMES = ['CUBEBOB %d %s' % (fx, k.upper()) for fx, k in C.SCREENS]

WRAP = r''';;; BLTBNCHC - CUBEBOB for BlitBench 2 (A500). (C) 2026 Francis C Bullen - MIT licence
	.68000
w_start:	movem.l	d1-d7/a0-a6,-(sp)
	move.l	4.w,a6
	lea	w_dosname,a1
	moveq	#0,d0
	jsr	-552(a6)			; OpenLibrary
	move.l	d0,w_dos
	beq	.xx
	lea	w_hello,a0
	bsr	w_say
	jsr	cb_start			; every screen once (its own memory, its own takeover)
	lea	w_out,a1			; the text: where the code ran, a line a screen, END
	lea	w_hdr,a0
	bsr	w_cat
	lea	w_start,a0
	move.l	a0,d0
	moveq	#7,d2
.xhx:	rol.l	#4,d0
	move.b	d0,d1
	and.b	#15,d1
	add.b	#'0',d1
	cmp.b	#'9',d1
	bls.s	.xhd
	addq.b	#7,d1
.xhd:	move.b	d1,(a1)+
	dbra	d2,.xhx
	lea	w_chip,a0
	cmp.l	#$200000,d0
	blo.s	.xht
	lea	w_slow,a0
	cmp.l	#$c00000,d0
	blo.s	.xhf
	cmp.l	#$dc0000,d0
	blo.s	.xht
.xhf:	lea	w_fast,a0
.xht:	bsr	w_cat
	lea	w_names,a2
	lea	cb_results,a3			; a line a screen: the counts, the timed windows' frames, their VBLs
	lea	cb_rframes,a4
	lea	cb_rvbls,a5
	moveq	#0,d7
.xl:	move.l	a2,a0
	bsr	w_cat
	lea	24(a2),a2
	moveq	#%(NST)d-1,d5
.xn:	move.b	#' ',(a1)+
	moveq	#0,d0
	move.w	(a3)+,d0
	bsr	w_num
	dbra	d5,.xn
	moveq	#%(NST)d-1,d5
.xf:	move.b	#' ',(a1)+
	moveq	#0,d0
	move.w	(a4)+,d0
	bsr	w_num
	dbra	d5,.xf
	moveq	#%(NST)d-1,d5
.xv:	move.b	#' ',(a1)+
	moveq	#0,d0
	move.w	(a5)+,d0
	bsr	w_num
	dbra	d5,.xv
	move.b	#10,(a1)+
	addq.w	#1,d7
	cmp.w	#%(N)d,d7
	blo.s	.xl
	lea	w_end,a0
	bsr	w_cat
	move.l	a1,d3
	sub.l	#w_out,d3
	move.l	d3,w_len
	move.l	w_dos,a6
	move.l	#w_resname,d1
	move.l	#1006,d2			; MODE_NEWFILE
	jsr	-30(a6)				; Open
	move.l	d0,d7
	beq.s	.xcli
	move.l	d7,d1
	move.l	#w_out,d2
	move.l	w_len,d3
	jsr	-48(a6)				; Write
	move.l	d7,d1
	jsr	-36(a6)				; Close
.xcli:	jsr	-60(a6)				; Output
	move.l	d0,d1
	beq.s	.xcl
	move.l	#w_out,d2
	move.l	w_len,d3
	jsr	-48(a6)
.xcl:	move.l	4.w,a6
	move.l	w_dos,a1
	jsr	-414(a6)			; CloseLibrary
.xx:	movem.l	(sp)+,d1-d7/a0-a6
	moveq	#0,d0
	rts
;;; a0 (0-ended) to the CLI
w_say:	movem.l	d0-d3/a0-a1/a6,-(sp)
	move.l	a0,d2
	moveq	#-1,d3
.xl:	addq.l	#1,d3
	tst.b	(a0)+
	bne.s	.xl
	move.l	w_dos,a6
	jsr	-60(a6)
	move.l	d0,d1
	beq.s	.xx
	jsr	-48(a6)
.xx:	movem.l	(sp)+,d0-d3/a0-a1/a6
	rts
;;; a0 (0-ended) onto a1
w_cat:	move.b	(a0)+,(a1)+
	bne.s	w_cat
	subq.l	#1,a1
	rts
;;; d0 (0-65535) in decimal onto a1
w_num:	movem.l	d1-d2/a2,-(sp)
	lea	w_nbuf+8,a2
	clr.b	(a2)
	and.l	#$ffff,d0
.xd:	divu	#10,d0
	swap	d0
	add.b	#'0',d0
	move.b	d0,-(a2)
	clr.w	d0
	swap	d0
	bne.s	.xd
.xc:	move.b	(a2)+,(a1)+
	bne.s	.xc
	subq.l	#1,a1
	movem.l	(sp)+,d1-d2/a2
	rts
w_dosname:	dc.b	'dos.library',0
w_hello:	dc.b	'BlitBench 2 v%(V)s: CUBEBOB first. The screen is taken over for about 10 minutes...',10,0
w_hdr:		dc.b	'BLITBENCH2 3',10,'VERSION %(V)s',10,'PROGRAM BLTBNCHC (CUBEBOB)',10,'CODE $',0
w_ver:		dc.b	'$VER: BLTBNCHC %(V)s (%(D)s)',0
w_chip:		dc.b	' CHIP',10,0
w_slow:		dc.b	' SLOW',10,0
w_fast:		dc.b	' FAST',10,0
w_end:		dc.b	'END',10,0
w_resname:	dc.b	'BLTBNCHC.TXT',0
	.even
w_names:
%(NAMES)s
	.even
w_dos:	dc.l	0
w_len:	dc.l	0
w_nbuf:	dcb.b	10,0
w_out:	dcb.b	%(OUTN)d,0
	.even
'''

def source(org):
    names = ''.join("\tdc.b\t'%s'\n\tdcb.b\t%d,0\n" % (n, 24 - len(n)) for n in NAMES)
    s = WRAP % dict(NST=C.NST, V=VERSION, D=DATE, N=len(NAMES), NAMES=names, OUTN=(24 + 3 * 6 * C.NST) * len(NAMES) + 256) + cubebob.ami_module(1, 2)
    return s.replace('\t.68000\n', '\t.68000\n\t.org\t$%x\n' % org, 1)
