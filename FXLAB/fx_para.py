"""FXLAB: fake parallax from the halftone RAM - strips of a 16 x 16 pattern a blit each, the pattern's words
rotated by the CPU before each blit (a speed a layer), the planes the layers' priorities, rasters behind.
(C) 2026 Francis C Bullen - MIT licence"""
import math
import fx_data as D
import fx_mesh as FM

HZ = 128                                             # the water: below here the top again, upside down (the palette swaps)

def pat(f): return D.bits16(f)
PATS = {
    'cloud1': pat(lambda x, y: (x - 6) ** 2 / 30 + (y - 9) ** 2 / 9 < 1 or (x - 11) ** 2 / 12 + (y - 7) ** 2 / 10 < 1),
    'cloud2': pat(lambda x, y: (x - 8) ** 2 / 40 + (y - 8) ** 2 / 6 < 1 and (x + y) % 3 != 0),
    'peak':   pat(lambda x, y: y >= 2 * abs(x - 7.5) - 1),
    'mbase':  pat(lambda x, y: y > 3 or (x + y) % 2 == 0),
    'hill':   pat(lambda x, y: y >= 8 + 6 * math.cos((x - 7.5) / 8 * math.pi)),
    'hbase':  pat(lambda x, y: True),
    'tree':   pat(lambda x, y: (x - 7.5) ** 2 + (y - 9) ** 2 < 40 and not (x * 3 + y * 5) % 11 == 0),
    'trunk':  pat(lambda x, y: 6 <= x <= 9 and y < 12 or (y >= 12 and y < 16 and 4 <= x <= 11)),
    'grass':  pat(lambda x, y: (x + y) % 16 < 5),
    'grass2': pat(lambda x, y: (x - y) % 16 < 3 or (x + y) % 8 == 0),
}
NAMES = list(PATS)

def strips():
    """(plane, first row, rows, pattern, speed (1/16 pixel a frame), the halftone's first line, reversed)"""
    S = [(0, 6, 16, 'cloud1', 3, 0), (0, 26, 16, 'cloud2', 5, 0),
         (1, 54, 16, 'peak', 8, 0), (1, 70, 16, 'mbase', 8, 0),
         (2, 78, 16, 'hill', 14, 0), (2, 94, 22, 'hbase', 14, 0),
         (3, 96, 16, 'tree', 26, 0), (3, 112, 16, 'trunk', 26, 0)]
    out = [s_ + (0,) for s_ in S]
    for p, y0, rows, n, sp, line in S:               # the reflection: row y at 2 HZ - 1 - y, drawn downwards with the
        top = 2 * HZ - y0 - rows                     # pattern's words reversed (so the line counter still counts up)
        if top >= 200: continue
        out.append((p, top, min(rows, 200 - top), n, sp, (16 - line - rows) & 15, 1))
    return out

def _data(a, words, bytes_):
    words('fx14pat', [w for n in NAMES for w in PATS[n]])
    st = []
    for p, y0, rows, n, sp, line, rv in strips():
        st += [p * 2, y0 * 160, rows, NAMES.index(n) * 32, sp, line, rv]
    words('fx14st', [len(st) // 7] + st)
    top = [0] * 16
    for i in range(1, 16):
        top[i] = D.ste(*((20, 70, 25) if i & 8 else (40, 130, 60) if i & 4 else (100, 85, 150) if i & 2 else (235, 235, 250)))
    def water(c):                                      # (the reflection: darker, bluer)
        n = lambda v: (((v & 7) << 1) | (v >> 3 & 1)) * 17
        r, g, b = n(c >> 8 & 15), n(c >> 4 & 15), n(c & 15)
        return D.ste(int(r * 0.55), int(g * 0.65), int(min(255, b * 0.8 + 50)))
    wat = [top[0]] + [water(c) for c in top[1:]]
    words('fx14pal', top)
    words('fx14pal2', wat)
    sky = FM.grad([(0, (30, 60, 170)), (0.7, (140, 180, 240)), (1, (240, 200, 160))], HZ)
    words('fx14ras', sky + [water(c) for c in sky[::-1]][:201 - HZ] + [water(sky[0])] * max(0, 201 - 2 * HZ))

FX = [dict(name='Fake parallax', init='fx14_init', frame='fx14_frame', pal='fx14pal', data=_data,
    page=['Every layer is a strip of one 16 x 16',
          'pattern from the halftone RAM: a blit',
          'a strip, HOP 1, the line counter',
          'walking the pattern down its rows.',
          'Before each blit the CPU rotates the 16',
          'words (ROL): each layer its own speed.',
          'The planes are the layers\' depths:',
          'clouds, mountains, hills, trees.',
          'Below: the same strips upside down, a',
          'lake: drawn down, the pattern\'s words',
          'reversed; a darker palette below.'],
    asm=r'''fx14_init:	rts
fx14_frame:
	lea	$ffff8a00.w,a6
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	move.w	#8,$2e(a6)
	move.w	#8,$30(a6)
	move.w	#$0103,$3a(a6)			; HOP halftone, OP replace
	lea	fx14st,a4
	move.w	(a4)+,d7
	subq.w	#1,d7
.st:	move.w	ft,d2				; its offset: frames * speed / 16
	mulu	8(a4),d2
	lsr.l	#4,d2
	and.w	#15,d2
	lea	fx14pat,a0			; the halftone: its pattern, every word rotated
	add.w	6(a4),a0
	moveq	#15,d1
	tst.w	12(a4)
	bne.s	.rv
	move.l	a6,a1
.ht:	move.w	(a0)+,d3
	rol.w	d2,d3
	move.w	d3,(a1)+
	dbra	d1,.ht
	bra.s	.hx
.rv:	lea	32(a6),a1			; (the reflection: the words in reverse)
.hr:	move.w	(a0)+,d3
	rol.w	d2,d3
	move.w	d3,-(a1)
	dbra	d1,.hr
.hx:
	move.l	drawscr,a0
	add.w	(a4),a0				; the plane
	add.w	2(a4),a0			; the row
	move.l	a0,$32(a6)
	move.w	#20,$36(a6)
	move.w	4(a4),$38(a6)
	move.w	10(a4),d0			; the halftone's first line; BUSY (no HOG: the rasters)
	or.w	#$80,d0
	lsl.w	#8,d0
	bsr	blit_go
	lea	14(a4),a4
	dbra	d7,.st
	rts
''' % dict(HZ=HZ))]
