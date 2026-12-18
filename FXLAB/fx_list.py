"""FXLAB's effects: each a dict - name, page (its text), init / frame labels and their asm, palette, data, bss.
(C) 2026 Francis C Bullen - MIT licence"""
import fx_data as D
FX = []

# ---------------------------------------------------------------- 1. the halftone RAM as a 16 x 16 pattern
def _d1(a, words, bytes_):
    words('fx1pat', [w for p in D.patterns() for w in p])
    words('fx1pal', D.blend_pal([(240, 130, 20), (30, 110, 240), (0, 0, 0), (0, 0, 0)]))
FX.append(dict(name='The halftone RAM, 16 x 16', init='fx1_init', frame='fx1_frame', pal='fx1pal', data=_d1,
    page=['One blit a plane fills all 200 rows: the',
          'halftone line counter steps a line a',
          'row and wraps at 16, so the 16 words of',
          'the halftone RAM tile the screen.',
          'CTRL\'s start line scrolls it down; the',
          'CPU rewrites the RAM every frame, each',
          'word rotated (ROL) - it scrolls across.',
          'Two planes, two patterns: their moire.'],
    asm=r'''fx1_init:	rts
fx1_frame:
	lea	$ffff8a00.w,a6
	moveq	#-1,d0
	move.w	d0,$28(a6)			; no end masks
	move.l	d0,$2a(a6)
	move.w	#8,$2e(a6)			; DST_XINC: the plane's next word
	move.w	#8,$30(a6)			; DST_YINC: the next row's first
	move.w	#$0103,$3a(a6)			; HOP halftone, OP replace
	moveq	#0,d7				; the plane
.pl:	move.w	ft,d0				; its pattern: a new one each 1.3 s, each plane its own
	lsr.w	#7,d0
	add.w	d7,d0
	add.w	d7,d0
	add.w	d7,d0
	add.w	d7,d0
	add.w	d7,d0
	and.w	#15,d0
	lsl.w	#5,d0
	lea	fx1pat,a0
	add.w	d0,a0
	move.w	ft,d2				; rotated across: plane 0 slow ... plane 3 fast, 1 and 3 the other way
	move.w	d7,d1
	addq.w	#1,d1
	mulu	d1,d2
	lsr.w	#2,d2
	btst	#0,d7
	beq.s	.r0
	neg.w	d2
.r0:	and.w	#15,d2
	move.l	a6,a1				; the halftone RAM rewritten: the pattern, each word rotated
	moveq	#15,d1
.hh:	move.w	(a0)+,d3
	rol.w	d2,d3
	move.w	d3,(a1)+
	dbra	d1,.hh
	move.l	drawscr,a1
	add.w	d7,a1
	add.w	d7,a1
	move.l	a1,$32(a6)
	move.w	#20,$36(a6)
	move.w	#200,$38(a6)
	move.w	ft,d0				; the start line: scrolled down, each plane its speed
	move.w	d7,d1
	addq.w	#1,d1
	mulu	d1,d0
	lsr.w	#1,d0
	and.w	#15,d0
	or.w	#$c0,d0				; BUSY | HOG
	lsl.w	#8,d0				; (SKEW 0)
	move.w	d0,$3c(a6)			; go
	addq.w	#1,d7
	cmp.w	#2,d7
	blo	.pl
	rts
'''))

# ---------------------------------------------------------------- 2. smudge spheres: a dome table stretched by SRC_XINC
import math
R2, L2 = 56, 256                                         # the sphere's radius; a dome's length in table words
def _rows2():
    rows = []
    for dy in range(-R2 + 1, R2):
        w = int(math.sqrt(R2 * R2 - dy * dy))
        if w < 8: continue
        peak = max(1, min(15, int(round(15 * w / R2))))
        k = L2 / (2 * w); d = int(round(16 * k))
        ent = [dy, w, 2 * d, 0]
        for f in range(16):
            idx0 = int(round((8 - f) * k))
            n = (f + 2 * w) // 16 + 1
            x1 = f + 2 * w                                  # the last pixel, from the first word's left
            em1 = 0xffff >> f
            em3 = (0xffff << (15 - (x1 & 15))) & 0xffff
            if n == 1: em1 &= em3
            ent += [(peak * 3 * L2 + L2 + idx0) * 2, n, em1, em3]
        rows.append(ent)
    return sorted(rows, key=lambda e: e[0] & 3)
def _dome():
    t = []
    for p in range(16):
        t += [0] * L2 + [int(p * math.sqrt(max(0, 1 - ((i + 0.5) / L2 * 2 - 1) ** 2)) + 0.5) for i in range(L2)] + [0] * L2
    return t
def _path2():
    out = []
    for i in range(512):
        a = 2 * math.pi * i / 512
        for p in range(4):
            fx, fy = ((1, 2), (2, 1), (1, 3), (3, 2))[p]          # (phases picked so they mostly keep apart)
            px, py = ((0.29, 0.69), (0.08, 4.39), (4.13, 6.0), (3.27, 4.85))[p]
            cx = 160 + (160 - R2 - 2) * math.sin(a * fx + px)
            cy = 100 + (100 - R2 - 1) * math.sin(a * fy + py)
            out += [int(cx), int(cy)]
    return out
def _d2(a, words, bytes_):
    rows = _rows2()
    a('fx2rows:')
    for e in rows:
        a('\tdc.w\t%d,%d,%d,%d' % tuple(e[:4]))
        a('\t' + '\n\t'.join('dc.l\t%d\n\tdc.w\t%d,$%04x,$%04x,0' % tuple(e[4 + 4 * f:8 + 4 * f]) for f in range(16)))
    g = [sum(1 for e in rows if e[0] & 3 < k) for k in range(5)]
    words('fx2grp', [v for k in range(4) for v in (g[k] * 200, g[k + 1] - g[k] - 1)])
    words('fx2ht', [w for ph in range(4) for w in D.bayer_ht(ph)])
    words('fx2path', _path2())
    words('fx2pal', D.blend_pal([(255, 40, 30), (30, 220, 50), (40, 90, 255), (150, 120, 60)]))
    words('fx2dome', _dome())
FX.append(dict(name='Smudge spheres', init='fx2_init', frame='fx2_frame', pal='fx2pal', data=_d2,
    bss='fx2box:\tds.l\t8',
    page=['Four lit spheres, one a plane, mixed',
          'like coloured light by the palette.',
          'Smudge mode: each source word\'s low',
          'nibble picks the halftone line, so a',
          'row of source words is a row of levels.',
          'The source is one curve, a dome, read',
          'with SRC_XINC set by the row\'s width:',
          'one blit a row, the CPU only picks the',
          'start. The halftone RAM: 16 dither',
          'levels, reloaded for each row phase.'],
    asm=r'''fx2_init:	lea	fx2box,a0			; no old boxes to clear
	moveq	#7,d0
.cl:	clr.l	(a0)+
	dbra	d0,.cl
	rts
fx2_frame:
	lea	$ffff8a00.w,a6
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	move.w	#8,$2e(a6)			; DST_XINC: the plane's next word
	clr.w	$22(a6)
	lea	fx2box,a4			; this screen's boxes
	move.l	drawscr,d0
	cmp.l	scr0,d0
	beq.s	.b0
	lea	16(a4),a4
.b0:	moveq	#0,d7				; the plane (and its sphere)
.pl:	move.l	(a4),d0				; its old box cleared: 8 words x %(H)d rows
	beq.s	.nc
	moveq	#-1,d1
	move.w	d1,$28(a6)
	move.l	d1,$2a(a6)
	move.l	d0,$32(a6)
	move.w	#104,$30(a6)			; (160 - 7 * 8: rmac has no precedence)
	move.w	#8,$36(a6)
	move.w	#%(H)d,$38(a6)
	move.w	#$0000,$3a(a6)			; HOP ones, OP 0: clear
	move.w	#$c000,$3c(a6)
.nc:	move.w	ft,d0				; where it is: its path
	add.w	d0,d0
	and.w	#511,d0
	lsl.w	#4,d0
	move.w	d7,d1
	lsl.w	#2,d1
	add.w	d1,d0
	lea	fx2path,a0
	move.w	0(a0,d0.w),d5			; cx
	move.w	2(a0,d0.w),d4			; cy
	move.l	drawscr,a5
	add.w	d7,a5
	add.w	d7,a5				; the plane
	move.w	d4,d0				; the new box: from (cx-R, cy-R)
	sub.w	#%(R)d,d0
	mulu	#160,d0
	move.w	d5,d1
	sub.w	#%(R)d,d1
	asr.w	#4,d1
	lsl.w	#3,d1
	add.w	d1,d0
	lea	0(a5,d0.l),a0
	move.l	a0,(a4)+
	move.w	#$0103,$3a(a6)			; HOP halftone, OP replace
	moveq	#0,d6				; the row phase
.ph:	move.w	d6,d0				; the halftone RAM: its 16 levels
	lsl.w	#5,d0
	lea	fx2ht,a0
	add.w	d0,a0
	move.l	a6,a1
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.w	d6,d0			; this phase's rows: dy = ph - cy (mod 4)
	sub.w	d4,d0
	and.w	#3,d0
	lsl.w	#2,d0
	lea	fx2grp,a0
	lea	fx2rows,a3
	add.w	0(a0,d0.w),a3
	move.w	2(a0,d0.w),d3
	lea	fx2dome,a2
.row:	move.w	d4,d1				; y = cy + dy
	add.w	(a3),d1
	move.w	d5,d2				; x0 = cx - w
	sub.w	2(a3),d2
	move.w	d2,d0
	and.w	#15,d0
	mulu	#160,d1
	lsl.w	#2,d0				; (its entry: 12 bytes each)
	move.w	d0,a1
	add.w	d0,d0
	add.w	a1,d0
	asr.w	#4,d2
	lsl.w	#3,d2
	add.w	d2,d1
	lea	0(a5,d1.l),a0
	move.w	14(a3,d0.w),$28(a6)		; ENDMASK1, 3: the circle's edges to the pixel
	move.w	16(a3,d0.w),$2c(a6)
	move.l	8(a3,d0.w),d1			; the dome, from the word's centre
	add.l	a2,d1
	move.l	d1,$24(a6)
	move.w	12(a3,d0.w),$36(a6)
	move.w	4(a3),$20(a6)			; SRC_XINC: its width
	move.l	a0,$32(a6)
	move.w	#1,$38(a6)
	move.w	#$e000,$3c(a6)			; BUSY HOG SMUDGE, skew 0
.nx:	lea	200(a3),a3
	dbra	d3,.row
	addq.w	#1,d6
	cmp.w	#4,d6
	blo	.ph
	addq.w	#1,d7
	cmp.w	#4,d7
	blo	.pl
	rts
''' % dict(R=R2, H=2 * R2 + 1)))

import fx_more
FX += fx_more.FX
import fx_mesh
FX += fx_mesh.FX
import fx_para, fx_fin
FX += fx_para.FX + fx_fin.FX
import fx_ydist
FX[-1:-1] = fx_ydist.FX                                 # (before the finale)

# ---------------------------------------------------------------- the second pass: every effect with rasters
import fx_data as _D, fx_mesh as _M
def _rainbow(n=256, extra=201, val=0.6):
    out = []
    for i in range(n + extra):
        h = (i % n) / n
        r, g, b = [max(0, min(1, abs(((h * 6 + o) % 6) - 3) - 1)) for o in (0, 4, 2)]
        k = 0.35 + 0.65 * abs(math.sin(math.pi * (i % 32) / 32))      # (bars: 32 lines each)
        out.append(_D.ste(255 * r * val * k, 255 * g * val * k, 255 * b * val * k))
    return out
def _styles():
    """the palette layers: 200 lines each of (r, g, b multipliers / 16, an add)"""
    out = []
    for st in range(4):
        for y in range(200):
            t = 2 * math.pi * y / 200
            if st == 0:                                  # rainbow: a hue tint rolling down
                m = [int(16 + 9 * math.sin(t * 2 + o)) for o in (0, 2.1, 4.2)]; ad = 0
            elif st == 1:                                # a sweep: a bright band
                k = max(0.0, math.cos(t)) ** 6
                m = [int(10 + 8 * k)] * 3; ad = int(4 * k)
            elif st == 2:                                # sunset: warm, then cool, bands
                w = 0.5 + 0.5 * math.sin(t * 3)
                m = [int(10 + 10 * w), int(12 + 2 * w), int(20 - 10 * w)]; ad = 0
            else:                                        # pulse: brightness waves
                v = int(11 + 7 * math.sin(t * 4)); m = [v, v, v]; ad = 1 if v > 15 else 0
            out += [max(0, min(31, x)) for x in m] + [ad]
    return out
def _rasdata(a, words, bytes_):
    bytes_('tintsty', _styles())
    words('rasrainbow', _rainbow())
    words('rasdusk', _M.grad([(0, (0, 0, 20)), (0.5, (30, 10, 60)), (1, (70, 20, 40))], 201))
    words('rassunset', _M.grad([(0, (10, 0, 40)), (0.55, (90, 20, 90)), (1, (200, 90, 50))], 201))
    words('rassky', _M.grad([(0, (0, 0, 15)), (0.3, (25, 10, 70)), (0.6, (10, 8, 40)), (1, (0, 20, 40))], 201))
_RAS = {
    'The halftone RAM, 16 x 16': (dict(tab='rasrainbow', speed=1, period=256), 'Rasters: rolling colour bars behind it.'),
    'Smudge spheres': (dict(tab='rasdusk'), 'Rasters: a dusk sky behind the light.'),
    'Skew scroller, HOP 3': (dict(tab='rassunset'), 'Rasters: a sunset behind the text.'),
    'Skew wobble': (dict(tab='rassky'), 'Rasters: the darkest colour, a sky.'),
    'Negative increments': (dict(tab='rasrainbow', speed=2, period=256), 'Rasters: rolling bars in the dark parts.'),
    'A 256-level dissolve': (dict(tab='rassky'), 'Rasters: the darkest colour, a sky.'),
    'End-mask wipes': (dict(tab='rassky'), 'Rasters: the darkest colour, a sky.'),
    'XOR moire': (dict(tab='rasrainbow', speed=1, period=256), 'Rasters: rolling bars in the gaps.'),
    'ENDMASK2 between bus turns': (dict(tab='rasrainbow', speed=3, period=256), 'Rasters: rolling bars in the gaps.'),
    'The halftone between bus turns': (dict(tab='rasrainbow', speed=3, period=256), 'Rasters: rolling bars in the gaps.'),
    'Hybrid: a Gouraud cube': (dict(tab='fx11sky'), 'Rasters: a sky a colour a line.'),
    'Torus, a raster sea, reflection': (dict(tab='fx12ras', pal2='fx12pal2', split=120), 'Rasters: sky, sea, a palette swap.'),
    'A ball, a glint, a shadow': (dict(tab='fx13ras'), 'Rasters: sky and grass.'),
    'Fake parallax': (dict(tab='fx14ras', pal2='fx14pal2', split=128), 'Rasters: sky, its reflection, a swap.'),
    'Y distorter, 4 pixels a column': (dict(tab='fx16ras'), 'Rasters: a colour a line behind.'),
    'Finale: all together': (dict(tab='fx15t0'), 'Rasters: bars, rebuilt every frame.'),
}
import fx_glenz, fx_bobs, fx_fire, fx_roto, fx_scatter, fx_wire, fx_wire2, fx_mirror, fx_wbob
FX[-1:-1] = fx_glenz.FX + fx_bobs.FX + fx_fire.FX + fx_roto.FX + fx_scatter.FX + fx_wire.FX + fx_wire2.FX + fx_mirror.FX + fx_wbob.FX
import fx_blend                                           # (blend modes by blitter arithmetic: the newest, first - below)
FX[0:0] = fx_blend.FX
_RAS['Blend modes, blitter arithmetic'] = (dict(), '')
import fx_hpara2                                          # (Poorallax: Dull Playfield - the newest, first: below)
FX[0:0] = fx_hpara2.FX
_RAS['Poorallax: Dull Playfield'] = (dict(), '')
import fx_hsprite                                         # (halftone sprites: the newest, first - below)
FX[0:0] = fx_hsprite.FX
_RAS['Halftone sprites: swarm, bullets'] = (dict(), '')
import fx_hsmask                                          # (halftone sprites, masked: the newest, first - below)
FX[0:0] = fx_hsmask.FX
_RAS['Halftone sprites, masked'] = (dict(), '')
_RAS['Wireframe shade bobs'] = (dict(pal2='wbpalb'), '')
_RAS['Fire from a wireframe'] = (dict(pal2='firepalw'), '')
_RAS['Wireframes: more shapes'] = (dict(), '')
for _n in fx_mirror.NAMES.values(): _RAS[_n] = (dict(), '')
_RAS['Wireframe: smudge lines'] = (dict(tab='rasdusk'), 'Rasters: a dusk sky behind the lines.')
_RAS['A picture scattered'] = (dict(tab='rassky'), 'Rasters: the darkest colour, a sky.')
_RAS['Roto-zoomer from skewed stripes'] = (dict(tab='rasrainbow', speed=2, period=256), 'Rasters: none show - every pixel is set.')
_RAS['Fire: blitter arithmetic'] = (dict(tab='rasdusk'), 'Rasters: a night sky above it.')
_RAS['Shade bobs that intersect'] = (dict(tab='rasdusk'), 'Rasters: a dusk sky behind them.')
_RAS['Glenz: transparent, shaded'] = (dict(tab='rasrainbow', speed=1, period=256), 'Rasters: bars behind the glass.')
_TINT = {'The halftone RAM, 16 x 16': 0, 'Smudge spheres': 1, 'Skew scroller, HOP 3': 2, 'Skew wobble': 1,
         'Negative increments': 0, 'A 256-level dissolve': 3, 'End-mask wipes': 2, 'XOR moire': 0,
         'ENDMASK2 between bus turns': 3, 'The halftone between bus turns': 0, 'Hybrid: a Gouraud cube': 1,
         'Torus, a raster sea, reflection': 2, 'A ball, a glint, a shadow': 1, 'Fake parallax': 3, 'Poorallax: halftone parallax': 1, 'Blend modes, blitter arithmetic': 0, 'Poorallax: Dull Playfield': 2, 'Halftone sprites: swarm, bullets': 1, 'Halftone sprites, masked': 2,
         'Y distorter, 4 pixels a column': 0, 'Glenz: transparent, shaded': 0, 'Shade bobs that intersect': 2,
         'Fire: blitter arithmetic': 3, 'Roto-zoomer from skewed stripes': 0, 'A picture scattered': 1,
         'Wireframe: smudge lines': 0, 'Wireframe shade bobs': 1, 'Fire from a wireframe': 3, 'Wireframes: more shapes': 2, 'Hall of mirrors': 0, 'Hall of mirrors, see-through': 1, 'Hall of mirrors, halftone': 3, 'Hall of mirrors, inside out': 2, 'Hall of mirrors, three rails': 0, 'Hall of mirrors: a torus': 1, 'Hall of mirrors: a frustum': 2, 'Hall of mirrors, XOR': 0, 'Hall of mirrors, NOT source': 3, 'Finale: all together': 1}
_KEEP0 = {'Hybrid: a Gouraud cube', 'Torus, a raster sea, reflection', 'A ball, a glint, a shadow', 'Fake parallax',
          'Y distorter, 4 pixels a column', 'Finale: all together'}      # (their own skies / bars for colour 0)
_TXT = ['a hue tint rolling', 'a bright band sweeping', 'warm and cool bands', 'brightness waves']
for _f in FX:
    _r, _p = _RAS[_f['name']]
    _r = dict(_r); _r['tint'] = _TINT[_f['name']]; _r['tspeed'] = 6
    if _f['name'] not in ('Fake parallax', 'Finale: all together'):          # (the background left alone: the layer
        _r['keep0'] = 1; _r.pop('tab', None); _r.pop('speed', None)    # only on the objects; the bus can't delay colour 0)
        _r.pop('split', None)
    if _f['name'] in ('Skew wobble', 'End-mask wipes', 'A 256-level dissolve', 'Fire: blitter arithmetic',
                      'Fire from a wireframe', 'Halftone sprites: swarm, bullets', 'Halftone sprites, masked'): _r['keep0'] = _r.get('keep0', 0) | 2   # (not in the raster set)
    if _f['name'] not in _KEEP0: _r.pop('tab', None); _r.pop('speed', None)
    _f['ras'] = _r
    _f['raspage'] = (('Colours 1-15: ' if _r.get('keep0', 0) & 1 else 'All 16 colours: ') + _TXT[_r['tint']] + '.')[:40]
_d0 = FX[0]['data']
def _d0r(a, words, bytes_): _d0(a, words, bytes_); _rasdata(a, words, bytes_)
FX[0]['data'] = _d0r
import fx_spans
FX[0:0] = fx_spans.FX                                    # (first: the span fills, timed)
_i = [f['name'] for f in FX].index('Blend modes, blitter arithmetic')   # (and the one after it before it)
FX[0:0] = [FX.pop(_i)]
_i = [f['name'] for f in FX].index('Poorallax: Dull Playfield')   # (the newest of all: first)
FX[0:0] = [FX.pop(_i)]
_i = [f['name'] for f in FX].index('Halftone sprites: swarm, bullets')   # (newer still: first)
FX[0:0] = [FX.pop(_i)]
_i = [f['name'] for f in FX].index('Halftone sprites, masked')   # (newer still: first)
FX[0:0] = [FX.pop(_i)]
