"""BlitBench 2's (Amiga) pages: before each configuration (the synced pass) a page of text for 2.5 seconds - what it draws and
how - 10 lines of 40 characters, as BlitBench 2's on the STE (gen_pages.py). (C) 2026 Francis C Bullen"""
import os, sys
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(here))
import gen_pages as GP, gen_shade as GS

FILL = {0: GP.FILL[0], 1: ['Fill: span by the blitter - a blit a', 'span, the 4 planes as 4 rows (A the', 'mask, B the colour: AB + ~AC).'],
        2: GP.FILL[2],
        3: ['Fill: the blitter\'s own - its line', 'mode draws the edges (a dot a row),', 'its area fill mode fills them.'],
        4: GP.FILL[4], 5: GP.FILL[5],
        6: ['Fill: stencil, the A500\'s way - the', 'face\'s mask by line and area fill,', 'then the image through it.'],
        7: GP.FILL[6], 8: ['Fill: pattern by the blitter - a blit', 'a span, B the pattern\'s rows (DMA),', 'C the screen.'],
        9: ['Fill: pattern, the A500\'s way - the', 'mask by line and area fill, then the', 'pattern through it.'],
        10: ['Fill: block - the rectangle in one', 'blit a plane (C read for each word).'],
        11: ['Fill: block pattern - a blit a plane,', 'B the pattern.'],
        12: ['Fill: block split - the middle words', 'D only, the two fringe columns C+D.'],
        13: ['Fill: block split pattern - as split,', 'the pattern through B.']}
IMG = {0: GP.IMG[0], 2: GP.IMG[2], 3: ['Zoom 2x by the blitter: two copies of', 'the source (A masked, B shifted), the', 'bits spread out 4, 2, 1 at a time.'],
       4: GP.IMG[4], 5: ['Rotate 90 by the blitter: line mode,', 'a source word as the texture (the', 'HRM\'s RotateBits).'],
       6: GP.IMG[6], 7: ['Shrink 1/2 by the blitter: two copies', 'of the source, the bits packed in 4,', '2, 1 at a time.'], 8: GP.IMG[8]}
VNAME = {0: 'LINES', 1: 'CUBE', 2: 'TORUS', 3: 'ROAD', 4: 'FILL', 5: 'IMAGE'}

AMETH = {'mir': [['By the CPU: the same pixels, 68000', 'code written for it (rows, lines).'],
                 ['By the blitter: each row a blit (A the', 'mask, B the half frame shifted), lines', 'by its line mode.']],
         'wire': [['By the CPU: the same pixels as the line', 'mode, every plane in one pass.'],
                  ['By the blitter: its line mode, a blit', 'a plane (set where the colour has it).']],
         'fire': [['By the CPU: the adders in registers,', 'one pass, all 4 bit planes at once.'],
                  ['By the blitter: 16 blits a frame - a', 'minterm the sum, another the carry.']]}
ADESC = {0: ['A cube turning, its edges in depth', 'colours, brushes 1-3 pixels wide by', 'depth.'],
         1: ['The cube\'s edges as plane trails: one', 'plane cleared a frame, the lines drawn', 'into it, the palette turned.'],
         2: ['The cube on a cleared screen, the', 'palette fading between 4 hues.'],
         6: ['A 16-level fire: each pixel the', 'average of those below, cooled. The 4', 'level bits as 4 bitmaps, the sums done', 'bit by bit: full adders.']}
def page(i, cfg, nc):
    scene, meth, n, f = cfg
    if scene == 6:                                  # FXLAB's effects
        import gen_fx
        k = f % gen_fx.NB; ras = f >= 2 * gen_fx.NB
        title = '%d/%d %s, %s%s' % (i + 1, nc, gen_fx.SHORT[k].upper(), 'BLITTER' if meth else 'CPU', ' +RAS' if ras else '')
        grp = 'wire' if k < 6 else 'fire' if k < 9 else 'mir'
        body = ADESC.get(k, gen_fx.DESC[k]) + AMETH[grp][meth] + (['Rasters: the copper, every 2 lines.'] if ras else [])
        if len(title) > 40:
            n_, _, t_ = title.partition(' '); lines = [t_, n_] + body
        else: lines = [title, ''] + body
        assert len(lines) <= 10 and all(len(l) <= 40 for l in lines), lines
        return [l.ljust(40) for l in lines + [''] * (10 - len(lines))]
    fl, hi = f & 0xff, f >> 8
    big, live, ehb, nasty = hi & 1, hi >> 1 & 1, hi >> 2 & 1, hi >> 3 & 1
    v = ('BIG ' if big else '') + VNAME[scene] + (' LIVE' if live else '') + (' EHB' if ehb else '') + (' NASTY' if nasty else '')
    if scene == 0:
        title = '%d/%d %s, %d LINES, %s' % (i + 1, nc, v, n, 'CPU' if meth == 0 else 'BLITTER')
        body = GP.VIEW['Lines'] + (['Lines: the CPU - Bresenham (the STE\'s', 'code, the A500\'s planes).'] if meth == 0 else
                                   ['Lines: the blitter\'s line mode, a', 'blit a plane.'])
    elif scene in (1, 2) and fl >= 14:
        k = (fl - 14) // 2
        title = '%d/%d %s: %s' % (i + 1, nc, 'SHADED ' + v, GS.NAMES[k].replace('Shading, ', '').upper() + (', BLITTER' if fl & 1 else ', CPU'))
        body = GS.LOOKTXT[k][:5] + (['By the blitter: the row\'s words through', 'BLTBDAT (B\'s DMA off), a blit a plane.'] if fl & 1 else
                                    ['By the CPU (the STE\'s code).'])
    elif scene == 5:
        title = '%d/%d %s' % (i + 1, nc, v); body = IMG.get(fl, [])
    else:
        base = {1: 'Cube', 2: 'Torus', 3: 'Road', 4: 'Fill'}[scene]
        if big: base = 'Big ' + base.lower()
        body = list(GP.VIEW.get(base, []))
        if live: body = ['The %s, each frame worked out' % base.lower(), 'live by the 68000.']
        body += FILL.get(fl, [])
        if scene == 1: body += ['Edges: ' + ('the CPU.' if meth == 0 else 'the blitter\'s line mode.')]
        title = '%d/%d %s, FILL %d' % (i + 1, nc, v, fl)
    if ehb: body = body[:7] + ['6 planes shown (5, 6 blank), drawn 4.']
    if nasty: body = body[:7] + ['The blitter nasty (BLTPRI): the CPU', 'kept off the bus while it runs.']
    lines = ([title, ''] + body + [''] * 10)[:10]
    return [l[:40].ljust(40) for l in lines]

def data(a, CFG):
    from font8 import FONT8
    a('\t.even')
    a('amifont:')
    for r in FONT8: a('\tdc.b\t' + ','.join(str(x) for x in r))
    lines, idx = [], {}
    pages = [page(i, c, len(CFG)) for i, c in enumerate(CFG)]
    for pg in pages:
        for l in pg:
            if l not in idx: idx[l] = len(lines); lines.append(l)
    a('amipages:')                                       # (a page: its 10 lines' numbers; the lines once each)
    for pg in pages: a('\tdc.w\t' + ','.join(str(idx[l]) for l in pg))
    a('amilines:')
    for l in lines: a('\tdc.b\t"%s"' % l.replace('"', "'"))
    a('\t.even')

ASM = r''';;; ---- a page before each configuration (the synced pass): its 10 lines into all 3 screens (colour 15), the
;;;      palette black and white, 2.5 seconds (125 VBLs), then the screens cleared again
amipage:
	bsr	flush_swap
	lea	CUSTOM,a5
.bw:	btst	#6,DMACONR(a5)
	bne.s	.bw
	bsr	clear_both
	moveq	#2,d5				; the 3 screens
.sc:	move.w	bcfg,d0
	mulu	#20,d0
	lea	amipages,a5
	add.l	d0,a5				; (the page's line numbers)
	move.l	scr0,a2
	move.w	d5,d0
	mulu	#SCR/2,d0
	add.l	d0,a2
	add.l	d0,a2
	lea	40*ROW(a2),a2
	moveq	#9,d4
.l:	move.w	(a5)+,d0
	mulu	#40,d0
	lea	amilines,a3
	add.l	d0,a3
	move.l	a2,a4
	moveq	#39,d7
.ch:	moveq	#0,d0
	move.b	(a3)+,d0
	sub.w	#32,d0
	bcc.s	.ok
	moveq	#0,d0
.ok:	lsl.w	#3,d0
	lea	amifont,a1
	add.w	d0,a1
	move.l	a4,a0
	moveq	#7,d6
.r:	move.b	(a1)+,d1
	move.b	d1,(a0)
	move.b	d1,40(a0)
	move.b	d1,80(a0)
	move.b	d1,120(a0)
	lea	ROW(a0),a0
	dbra	d6,.r
	addq.w	#1,a4
	dbra	d7,.ch
	lea	12*ROW(a2),a2
	dbra	d4,.l
	move.w	d5,d0				; this screen's copper list: black and white
	lsl.w	#2,d0
	lea	cops,a0
	move.l	0(a0,d0.w),a1
	lea	PALOFF+2(a1),a1
	clr.w	(a1)
	moveq	#14,d0
.p:	addq.w	#4,a1
	move.w	#$fff,(a1)
	dbra	d0,.p
	dbra	d5,.sc
	move.l	vblcnt,d0
	add.l	#125,d0
.w:	cmp.l	vblcnt,d0
	bhi.s	.w
	bra	clear_both
'''
