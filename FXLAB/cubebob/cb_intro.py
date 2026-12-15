"""CUBEBOB: a text page before each screen - what it draws and how it is measured - shown about 4 seconds (untimed;
Space / the right button: on at once, Esc / the left button: the rest skipped).
(C) 2026 Francis C Bullen - MIT licence"""
import cb_data as C

SHOWV = 200                                                # (VBLs: 4 s)
NL = 22                                                    # (lines a page: 8 rows each from row 4)
SHAPE = {24: 'Cube', 30: 'Frustum', 29: 'Torus'}
SMALL = {25: 'See-through cube', 27: 'Inside-out cube', 28: 'Three rails', 29: 'Torus'}

def desc(kind, ami):
    D = {
        'sm': ['Masked bobs (cookie-cut): for every word',
               'the mask and 4 planes read, the screen',
               'read and written. 33 frames, a frame',
               'every 2 steps of the turn.'],
        'sp': ['Span rows: each row of the shape as runs',
               'of solid words, the ends cut by the',
               'endmasks - no mask and no screen read',
               'inside a run. The very same frames as',
               'the masked test that follows.'],
        'lm': ['Masked: the same frames as the span rows',
               'before it, drawn as classic cookie-cut',
               'bobs - the mask and 4 planes read, the',
               'screen read and written, every word.'],
        'gh': ['Ghost: the span rows ORed onto the',
               'screen through a screen-door halftone:',
               'the shapes show through each other.'],
        'wb': ['Wobble: each span row shifted sideways',
               'by a moving sine, wider swings.'],
        'xo': ['XOR: the span rows XORed onto the screen',
               '(glass: where shapes cross they cancel).'],
        'rf': ['Reflection: each shape drawn, then again',
               'below it upside down through a halftone.',
               'Bouncing paths.'],
        'ir': ['Iris: the span rows clipped to a circle',
               'that opens and closes as it moves.'],
        'sh': ['Shimmer: a moving halftone laid over',
               'the span rows.'],
        'sn': ['Sheen: a highlight band swept across',
               'each shape - ' + ('the A500\'s extra source' if ami else 'STE smudge mode: the'),
               ('channels combine it with the rows.' if ami else 'halftone picked by the source data.')],
        'rl': ['Relight: the shape\'s colours lifted by a',
               'moving light level - ' + ('the A500\'s extra' if ami else 'STE smudge mode'),
               ('source channels.' if ami else '(the halftone picked by the source).')],
    }
    return D[kind]

def page(i, ami):
    fx, kind = C.SCREENS[i]
    title = (SMALL[fx] + ', 64 x 70, 4 planes') if kind == 'sm' else ('%s, 128 x 140, 64 frames' % SHAPE[fx])
    L = ['CUBEBOB      test %d of %d' % (i + 1, len(C.SCREENS)), '', title, '']
    L += desc(kind, ami)
    L += ['', 'Every frame and every path is worked out',
          'before the screen starts: only the',
          'drawing is measured.', '',
          'A bob is added every frame while a frame',
          'takes 1 VBL (50 Hz); that count is held',
          '3 s, then on to 2 VBLs (25 Hz), 3 ... up',
          'to 10 VBLs (5 Hz). More bobs: faster.', '',
          'Right button: start  Left: skip CUBEBOB' if ami else 'Space: start now   Esc: skip CUBEBOB']
    assert len(L) <= NL and all(len(l) <= 40 for l in L), (i, [l for l in L if len(l) > 40])
    return [l.ljust(40) for l in L] + [' ' * 40] * (NL - len(L))

def data(ami):
    out = ['ipages:']
    for i in range(len(C.SCREENS)):
        body = ''.join(page(i, ami))
        for k in range(0, len(body), 40):
            out.append('\tdc.b\t' + ','.join(str(ord(c)) for c in body[k:k + 40]))
    out.append('\t.even\nicnt:\tdc.w\t0')
    return '\n'.join(out) + '\n'

ST = r'''
;;; ---- the page before a screen: what it is, about 4 s (untimed); Space: on now, Esc: the rest skipped
intro:	lea	BLT,a5				; the screen cleared (the blitter: HOP 0, all 0)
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
	lea	$ffff8240.w,a0			; white on black
	moveq	#15,d0
.xpc:	clr.w	(a0)+
	dbra	d0,.xpc
	move.w	#$fff,$ffff825e.w
	move.w	scr,d0
	mulu	#%(PAGE)d,d0
	lea	ipages,a4
	add.l	d0,a4
	move.l	drawscr,a5
	lea	4*160(a5),a5
	moveq	#%(NL)d-1,d5
.xl:	move.l	a4,a0
	move.l	a5,a2
	moveq	#0,d1
	moveq	#40,d6
	bsr	puts
	lea	40(a4),a4
	lea	8*160(a5),a5
	dbra	d5,.xl
	bsr	swap
	move.w	#%(SHOWV)d,icnt
intro_wait:					; (the tests: the page checked here, the wait skipped)
.xw:	move.w	#37,-(sp)			; Vsync
	trap	#14
	addq.l	#2,sp
	bsr	keys
	tst.w	quit
	bne.s	.xx
	tst.w	skip
	bne.s	.xx
	subq.w	#1,icnt
	bne.s	.xw
.xx:	clr.w	skip
	rts
'''

AMI = r'''
;;; ---- the page before a screen: what it is, about 4 s (untimed); the right button: on now, the left: the rest skipped
intro:	lea	CUSTOM,a5
.xb0:	btst	#6,DMACONR(a5)
	bne.s	.xb0
	move.l	#$01000000,BLTCON0(a5)		; the screen cleared
	move.w	#0,BLTDMOD(a5)
	move.l	drawscr,BLTDPT(a5)
	move.w	#(400<<6)|40,BLTSIZE(a5)
	lea	copc0,a0			; white on black
	lea	copc1,a1
	moveq	#15,d0
.xpc:	clr.w	2(a0)
	clr.w	2(a1)
	clr.w	copc2-copc1(a1)
	addq.l	#4,a0
	addq.l	#4,a1
	dbra	d0,.xpc
	move.w	#$fff,copc0+62
	move.w	#$fff,copc1+62
	move.w	#$fff,copc2+62
	move.w	scr,d0
	mulu	#%(PAGE)d,d0
	lea	ipages,a4
	add.l	d0,a4
	move.l	drawscr,a5
	lea	4*40(a5),a5
.xb1:	btst	#6,CUSTOM+DMACONR
	bne.s	.xb1
	moveq	#%(NL)d-1,d5
.xl:	move.l	a4,a0
	move.l	a5,a2
	moveq	#0,d1
	moveq	#40,d6
	bsr	puts
	lea	40(a4),a4
	lea	8*40(a5),a5
	dbra	d5,.xl
	bsr	flip
intro_wait:					; (the tests: the page checked here, the wait skipped)
	bsr	tod
	move.l	d0,d4
.xw:	btst	#6,$bfe001			; the left button: the rest skipped
	beq.s	.xq
	btst	#2,CUSTOM+POTGOR		; the right button: on now
	beq.s	.xr
	bsr	tod
	sub.l	d4,d0
	and.l	#$ffffff,d0
	cmp.l	#%(SHOWV)d,d0
	blo.s	.xw
	rts
.xr:	btst	#2,CUSTOM+POTGOR
	beq.s	.xr
	rts
.xq:	move.w	#1,quit
.xqr:	btst	#6,$bfe001			; (released first)
	beq.s	.xqr
	rts
'''

def asm(ami):
    return (AMI if ami else ST) % dict(PAGE=40 * NL, NL=NL, SHOWV=SHOWV)

CALL = '.xsc:\tbsr\tintro\t\t\t\t; (its page first)\n\ttst.w\tquit\n\tbne\t%s\n\tbsr\tscr_init\n'
def hook(src, out_label):
    """the main loop: each screen's page before it"""
    assert src.count('.xsc:\tbsr\tscr_init\n') == 1
    return src.replace('.xsc:\tbsr\tscr_init\n', CALL % out_label)
