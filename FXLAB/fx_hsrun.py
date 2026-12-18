"""FXLAB: the halftone sprite screens' test runner. Each test: a draw routine and its lists (each frame's buckets, the
count by level within each); the count rises a level at a time - past a list's last level, whole lists of other
frames of the loop are drawn too (each a stride on: other places) - and each level is timed: the most VBLs any of
its 3 frames took (after one to settle). For each of 1-5 VBLs the most sprites whose frames all fit is recorded; the
test ends at the first level past 5 (or at the lists' end). Then the next test; after the last, the results: a page
(the test, then the counts for 1, 2, 3, 4 and 5 VBLs) and a text file beside the program (its name per screen), and
on to the next effect (no Space needed).
A test's entry (32 bytes): set-up, clear all (or 0), clear a list (or 0), draw a list, the lists; the name (15
characters); the lists' repeat - 1, their levels, the stride, the screen offset the routines take (a5).
(C) 2026 Francis C Bullen - MIT licence"""

MAXR = 24                                              # (at most 24 whole lists more)
RES_VBL = 400                                          # the results shown 8 s

def runner(P, tests, fname, planes):
    """P: the labels' prefix; tests: (setup, clearall, clearlist, draw, lists, name, period, levels, stride, a5 offset);
    fname: the results file; planes: the strip's count drawn in planes 0..planes-1"""
    nt = len(tests)
    data = []
    data.append('%s_tab:' % P)
    for i, (st, ca, cl, dr, li, nm, per, lev, stride, off) in enumerate(tests):
        data.append('\tdc.l\t%s,%s,%s,%s,%s,%s_n%d' % (st, ca or 0, cl or 0, dr, li, P, i))
        data.append('\tdc.w\t%d,%d,%d,%d' % (per - 1, lev, stride, off))
    for i, t in enumerate(tests):
        assert len(t[5]) <= 15
        data.append('%s_n%d:\tdc.b\t\'%s\'' % (P, i, t[5].ljust(15)))
    data.append('%s_hd:\tdc.b\t\'%s\'' % (P, 'TEST'.ljust(15) + ' 1VBL 2VBL 3VBL 4VBL 5VBL'))
    data.append('%s_fn:\tdc.b\t\'%s\',0' % (P, fname))
    data.append('\t.even')
    data.append('%s_rp:\tdc.w\t$000,$777,$777,$777,$777,$777,$777,$777,$777,$777,$777,$777,$777,$777,$777,$777' % P)
    bss = ('%(P)s_cur:\tds.w\t1\n%(P)s_ti:\tds.w\t1\n%(P)s_st:\tds.w\t1\n%(P)s_lv:\tds.w\t1\n%(P)s_fa:\tds.w\t1\n'
           '%(P)s_mx:\tds.w\t1\n%(P)s_cl:\tds.w\t1\n%(P)s_lm:\tds.w\t1\n%(P)s_ck:\tds.l\t1\n%(P)s_bl:\tds.w\t1\n%(P)s_pb:\tds.l\t1\n'
           '%(P)s_o0:\tds.w\t3\n%(P)s_o1:\tds.w\t3\n%(P)s_rt:\tds.l\t1\n%(P)s_rr:\tds.w\t1\n%(P)s_ll:\tds.w\t1\n%(P)s_tt:\tds.w\t1\n'
           '%(P)s_rc:\tds.w\t%(N5)d\n%(P)s_tm:\tds.w\t1\n%(P)s_ln:\tds.b\t42\n%(P)s_fb:\tds.b\t%(FB)d' %
           dict(P=P, N5=5 * nt, FB=42 * (nt + 1)))
    ch = ''.join('\tmove.b\td0,%d(a2)\n' % (2 * p) for p in range(planes))
    asm = r'''%(P)s_init:	move.w	#-1,%(P)s_cur
	clr.w	%(P)s_ti
	clr.w	%(P)s_st
	lea	%(P)s_rc,a0
	move.w	#%(N5)d-1,d0
.ci:	clr.w	(a0)+
	dbra	d0,.ci
	rts
%(P)s_ent:	move.w	%(P)s_ti,d0			; a4: the test's entry
	lsl.w	#5,d0
	lea	%(P)s_tab,a4
	add.w	d0,a4
	rts
%(P)s_frame:
	lea	$ffff8a00.w,a6
	tst.w	%(P)s_st
	bne	%(P)s_res
	move.w	%(P)s_ti,d0
	cmp.w	%(P)s_cur,d0
	beq.s	.go
	move.w	d0,%(P)s_cur			; a new test: its set-up; from the bottom
	clr.w	%(P)s_lv
	clr.w	%(P)s_fa
	clr.w	%(P)s_mx
	clr.w	%(P)s_lm
	clr.w	%(P)s_o0+4
	clr.w	%(P)s_o1+4
	move.w	#-1,%(P)s_bl
	clr.l	%(P)s_pb
	bsr	%(P)s_ent
	move.l	(a4),a1
	jsr	(a1)
	move.l	$466.w,%(P)s_ck
.go:	move.l	%(P)s_pb,d0			; (a test that blends: colours 8-15, 3 s each)
	beq.s	.nb
	move.l	$462.w,d1
	divu	#150,d1
	and.w	#3,d1
	cmp.w	%(P)s_bl,d1
	beq.s	.nb
	move.w	d1,%(P)s_bl
	move.l	d0,a0
	lsl.w	#4,d1
	add.w	d1,a0
	lea	$ffff8250.w,a1
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
.nb:	move.l	$466.w,d0			; the timing: the VBLs the last frame took
	move.l	%(P)s_ck,d1
	move.l	d0,%(P)s_ck
	sub.l	d1,d0
	move.w	d0,%(P)s_lm
	addq.w	#1,%(P)s_fa
	cmp.w	#2,%(P)s_fa			; (the level's first frame: the last level's time)
	blo	.m9
	cmp.w	%(P)s_mx,d0
	bls.s	.m1
	move.w	d0,%(P)s_mx
.m1:	cmp.w	#4,%(P)s_fa
	blo	.m9
	move.w	%(P)s_mx,d0			; 3 frames timed: recorded for this many VBLs and more
	cmp.w	#5,d0
	bhi.s	.dn
	move.w	%(P)s_ti,d1
	mulu	#10,d1
	lea	%(P)s_rc,a0
	add.w	d1,a0
	move.w	d0,d1
	subq.w	#1,d1
	add.w	d1,d1
	add.w	d1,a0
	moveq	#5,d2
	sub.w	d0,d2
.m2:	move.w	%(P)s_cl,(a0)+
	dbra	d2,.m2
	clr.w	%(P)s_fa
	clr.w	%(P)s_mx
	addq.w	#1,%(P)s_lv			; the next level
	bsr	%(P)s_ent
	moveq	#0,d0
	move.w	%(P)s_lv,d0
	divu	26(a4),d0
	cmp.w	#%(MAXR)d,d0
	blo.s	.m9
.dn:	addq.w	#1,%(P)s_ti			; past 5 VBLs (or the lists' end): the next test
	cmp.w	#%(NT)d,%(P)s_ti
	blo.s	.m9
	move.w	#1,%(P)s_st			; all done: the results
	bra	%(P)s_show
.m9:	bsr	%(P)s_ent
	move.l	drawscr,a5
	add.w	30(a4),a5
	move.l	4(a4),d0			; cleared: all at once,
	beq.s	.c1
	move.l	d0,a1
	move.l	a4,-(sp)
	jsr	(a1)
	move.l	(sp)+,a4
.c1:	lea	%(P)s_o0,a3			; or last frame's lists on this screen
	btst	#0,ft+1
	beq.s	.c2
	lea	%(P)s_o1,a3
.c2:	move.l	8(a4),d0
	beq.s	.c9
	tst.w	4(a3)
	beq.s	.c9
	move.w	(a3),d6
	move.w	2(a3),d5
	move.l	a3,-(sp)
	bsr	%(P)s_walk
	move.l	(sp)+,a3
	bsr	%(P)s_ent
.c9:	move.w	ft,(a3)				; (this frame's, for the next on this screen)
	move.w	%(P)s_lv,2(a3)
	move.w	#1,4(a3)
	clr.w	fxhscn
	move.l	12(a4),d0			; drawn
	move.w	ft,d6
	move.w	%(P)s_lv,d5
	bsr	%(P)s_walk
	move.w	fxhscn,%(P)s_cl
	move.w	fxhscn,d0			; the count (4 digits) and the last frame's VBLs
	ext.l	d0
	divu	#1000,d0
	move.l	drawscr,a1
	moveq	#32,d1
	bsr	%(P)s_ch
	clr.w	d0
	swap	d0
	divu	#100,d0
	moveq	#33,d1
	bsr	%(P)s_ch
	clr.w	d0
	swap	d0
	divu	#10,d0
	move.l	d0,-(sp)
	moveq	#34,d1
	bsr	%(P)s_ch
	move.l	(sp)+,d0
	swap	d0
	moveq	#35,d1
	bsr	%(P)s_ch
	move.w	%(P)s_lm,d0
	cmp.w	#9,d0
	bls.s	.v0
	moveq	#9,d0
.v0:	moveq	#38,d1
	bra	%(P)s_ch
;;; the lists for frame d6 at level d5 through routine d0 (the routine's a0 the list, d4 the count's place)
%(P)s_walk:	move.l	d0,%(P)s_rt
	moveq	#0,d1
	move.w	d5,d1
	divu	26(a4),d1
	move.w	d1,%(P)s_rr
	swap	d1
	move.w	d1,%(P)s_ll
	move.w	d6,%(P)s_tt
.r:	tst.w	%(P)s_rr
	beq.s	.lst
	move.w	26(a4),d4			; a whole list
	bsr.s	.one
	bsr	%(P)s_ent
	move.w	%(P)s_tt,d0
	add.w	28(a4),d0
	move.w	d0,%(P)s_tt
	subq.w	#1,%(P)s_rr
	bra.s	.r
.lst:	move.w	%(P)s_ll,d4			; then this level's part of the next
	addq.w	#1,d4
.one:	move.w	%(P)s_tt,d0
	and.w	24(a4),d0
	lsl.w	#2,d0
	move.l	16(a4),a0
	move.l	0(a0,d0.w),a0
	move.l	a4,-(sp)
	move.l	%(P)s_rt,a1
	jsr	(a1)
	move.l	(sp)+,a4
	rts
%(P)s_ch:	movem.l	d0-d1/a0/a2,-(sp)		; character d0.w at column d1, rows 192-199
	lea	fxhsdg,a0
	lsl.w	#3,d0
	add.w	d0,a0
	move.w	d1,d0
	lsr.w	#1,d0
	lsl.w	#3,d0
	and.w	#1,d1
	add.w	d1,d0
	lea	192*160(a1),a2
	add.w	d0,a2
	moveq	#7,d1
.c0:	move.b	(a0)+,d0
%(CH)s	lea	160(a2),a2
	dbra	d1,.c0
	movem.l	(sp)+,d0-d1/a0/a2
	rts
;;; the results: a page in both screens, a file; on after 8 s
%(P)s_show:	jsr	clr_both
	lea	%(P)s_rp,a1
	jsr	set_pal
	lea	%(P)s_fb,a5			; (the file's text)
	lea	%(P)s_hd,a3
	moveq	#0,d7
	bsr	.row
	moveq	#0,d7
.t:	move.w	d7,d0				; a test: its name, its 5 counts
	lsl.w	#5,d0
	lea	%(P)s_tab+20,a0
	move.l	0(a0,d0.w),a0
	lea	%(P)s_ln,a1
	moveq	#14,d0
.n:	move.b	(a0)+,(a1)+
	dbra	d0,.n
	move.w	d7,d0
	mulu	#10,d0
	lea	%(P)s_rc,a2
	add.w	d0,a2
	moveq	#4,d6
.k:	move.b	#' ',(a1)+
	moveq	#0,d0
	move.w	(a2)+,d0
	moveq	#3,d5				; 4 digits, leading spaces
	lea	4(a1),a1
	move.l	a1,a0
.dg:	divu	#10,d0
	swap	d0
	add.b	#'0',d0
	move.b	d0,-(a0)
	clr.w	d0
	swap	d0
	dbra	d5,.dg
	moveq	#2,d5
.z:	cmp.b	#'0',(a0)
	bne.s	.zz
	move.b	#' ',(a0)+
	dbra	d5,.z
.zz:	dbra	d6,.k
	lea	%(P)s_ln,a3
	move.w	d7,-(sp)
	addq.w	#1,d7
	bsr	.row
	move.w	(sp)+,d7
	addq.w	#1,d7
	cmp.w	#%(NT)d,d7
	blo.s	.t
	clr.w	-(sp)				; the file: Fcreate, Fwrite, Fclose
	pea	%(P)s_fn
	move.w	#$3c,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.w	d0
	bmi.s	.f9
	move.w	d0,d7
	pea	%(P)s_fb
	move.l	#42*(%(NT)d+1),-(sp)
	move.w	d7,-(sp)
	move.w	#$40,-(sp)
	trap	#1
	lea	12(sp),sp
	move.w	d7,-(sp)
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
.f9:	clr.w	%(P)s_tm
	rts
.row:	movem.l	d0-d7/a0-a6,-(sp)		; a3: 40 characters - row d7 of the page (both screens), and the file
	move.l	a3,a0
	moveq	#39,d0
.fr:	move.b	(a0)+,(a5)+
	dbra	d0,.fr
	move.b	#13,(a5)+
	move.b	#10,(a5)+
	move.l	a5,%(P)s_rt
	mulu	#11*160,d7
	move.l	scr0,a2
	add.l	d7,a2
	lea	4*160(a2),a2
	move.l	a3,-(sp)
	move.l	d7,-(sp)
	jsr	draw_row
	move.l	(sp)+,d7
	move.l	(sp)+,a3
	move.l	scr1,a2
	add.l	d7,a2
	lea	4*160(a2),a2
	jsr	draw_row
	movem.l	(sp)+,d0-d7/a0-a6
	move.l	%(P)s_rt,a5
	rts
%(P)s_res:	addq.w	#1,%(P)s_tm			; shown a while, then the next effect
	cmp.w	#%(RV)d,%(P)s_tm
	blo.s	.r9
	move.w	#1,skip
.r9:	rts
''' % dict(P=P, N5=5 * nt, NT=nt, MAXR=MAXR, CH=ch, RV=RES_VBL)
    return asm, '\n'.join(data), bss
