"""BlitBench 2: FXLAB's effects as benchmark screens (scene 6) - the smudge wireframes, the fire (and the wireframe's
fire, and the water), the halls of mirrors (complex stencil mapping) - each without and with the rasters, in
FXLAB's palettes; and FXLAB's tile rotation between the report's configurations (untimed).
The effects' code is FXLAB's own (../FXLAB, its fx_*.py), and so are the routines they share (set_pal,
clr_both, blit_go, the rasters, the transition: cut from FXLAB's generated fxlab.s).
(C) 2026 Francis C Bullen - MIT licence"""
import os, re, sys, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
FXDIR = next((d for d in (os.path.join(HERE, 'FXLAB'), os.path.join(HERE, '..', 'FXLAB')) if os.path.isdir(d)), os.path.join(HERE, '..', 'FXLAB'))
FXDIR = os.path.normpath(FXDIR)                              # (FXLAB: in this folder (the repository) or beside it)
sys.path.insert(0, FXDIR)
import fx_wire, fx_wire2, fx_fire, fx_wbob, fx_mirror, fx_list
import gen_sblit, gen_cpufx

MODS = [fx_wire, fx_wire2, fx_fire, fx_wbob, fx_mirror]

# the benchmark's effects: (report label, init, frame, palette, second palette, tint layer, force: (var, value))
BFX = [('Smudge wireframe: depth colours', 'wl_init', 'wl_frame', 'wlpal0', 'wlpal0', 0, ('wlforce', 0)),
       ('Smudge wireframe: plane trails', 'wl_init', 'wl_frame', 'wlpal0', 'wlpal0', 1, ('wlforce', 1)),
       ('Smudge wireframe: palette fades', 'wl_init', 'wl_frame', 'wlpal0', 'wlpal0', 2, ('wlforce', 2)),
       ('Smudge wireframe: torus knot', 'w2_init', 'w2_frame', 'w2pal0', 'w2pal0', 2, ('w2force', 0)),
       ('Smudge wireframe: rings', 'w2_init', 'w2_frame', 'w2pal1', 'w2pal1', 1, ('w2force', 1)),
       ('Smudge wireframe: spiked ball', 'w2_init', 'w2_frame', 'w2pal2', 'w2pal2', 0, ('w2force', 2)),
       ('Fire: blitter arithmetic', 'fire_init', 'fire_frame', 'firepal', 'firepal', 3, None),
       ('Fire from a wireframe', 'fire_init2', 'fire_frame', 'firepal', 'firepal', 3, None),
       ('Water from a wireframe', 'fire_init3', 'fire_frame', 'firepalw', 'firepalw', 3, None)]
for m in range(9):
    BFX.append(('Stencil: ' + fx_mirror.NAMES[m].replace('Hall of mirrors', 'mirrors').replace('mirrors, ', 'mirrors: ')
                .replace('mirrors: a ', ''), 'mir_init%d' % m, 'mir_frame', fx_mirror.PALS[m], fx_mirror.PALS[m], (m * 3) % 4, None))
NB = len(BFX)                                                # the blitter's 18; then the same 18 on the CPU
SHORT = ['Wire: depth colours', 'Wire: plane trails', 'Wire: palette fades', 'Wire: torus knot', 'Wire: rings',
         'Wire: spiked ball', 'Fire', 'Fire: wireframe', 'Water: wireframe', 'Stencil: filled', 'Stencil: see-through',
         'Stencil: halftone', 'Stencil: inside out', 'Stencil: rails', 'Stencil: torus', 'Stencil: frustum', 'Stencil: XOR',
         'Stencil: NOT source']
DESC = [['A cube turning, its edges smudge lines:', 'a blit a block of rows, the pixel from', 'the halftone; brushes 1-3 pixels wide', 'by depth, in depth colours.'],
        ['The cube\'s edges as plane trails: one', 'plane cleared a frame, the lines drawn', 'into the next, so each line fades out', 'through the colours over 4 frames.'],
        ['The cube on a cleared screen, the', 'palette fading between 4 hues as it', 'turns: the same lines, the colours', 'set by the VBL.'],
        ['A torus knot turned live by the 68000', '(sine table, matrix, every vertex),', 'quickly, tilted and drifting; cleared', 'each frame, wide lines side by side.'],
        ['Rings round a sphere, turned live and', 'quickly, cleared each frame, in depth', 'colours.'],
        ['A spiked ball drawn three times side by', 'side (rails), turned live and quickly,', 'cleared each frame, in depth colours.'],
        ['A 16-level fire: each pixel the', 'average of those below, cooled. The 4', 'level bits as 4 bitmaps, the sums done', 'bit by bit: full adders (XOR, AND, OR).'],
        ['The same fire fuelled by a wireframe', 'cube: its lines ORed into the top bit', 'plane each frame, the adders carry the', 'heat up and out.'],
        ['The wireframe fire in blue, cooled', 'harder (an 8-bit decay): water.'],
        ['Complex stencil mapping: a cube whose', 'faces show the last frame at half', 'size, centred on each face - a cube in', 'a cube in a cube. Plane 3 the mask.'],
        ['The mirror cube see-through: the half', 'frame\'s planes 1-3 ORed into 0-2', 'through every face, so each generation', 'fades as it goes in.'],
        ['The mirror cube filled, the half frame', 'through a 4 x 4 Bayer halftone, its', 'density the face\'s light.'],
        ['The mirror cube inside out: the back', 'faces, the walls inside the cube', 'showing the last frame.'],
        ['The see-through cube, its edges drawn', 'three times side by side, the colour', 'stepping, the hue turning.'],
        ['A torus, see-through: 32 faces drawn', 'far to near, each a window onto the', 'last frame at half size.'],
        ['A frustum (a square trapezoid prism):', 'its big and small faces show the same', 'last frame - a narrowing tunnel.'],
        ['The stencil XORed: each face its', 'colour, then the half frame XORed on:', 'each generation flips the last.'],
        ['The stencil plain on every other face', 'and NOT source on the rest: the cube', 'inside alternates with its negative.']]
METHOD = [['By the blitter: lines, fills, adders,', 'the half frame mapped row by row.'],
          ['By the CPU: the same pixels, 68000 code', 'written for it (lines, adders, rows).']]
for i in range(NB):
    lab, ini, frm, pal, pal2, ti, force = BFX[i]
    BFX.append((lab + ' (CPU)', 'c_' + ini, 'c_' + frm, pal, pal2, ti, force))
NBF = len(BFX)
def _rows():
    """each effect's rows (y0 even, y1): where its object can draw - the rasters only matter there"""
    out = []
    wl = [y for P, L in fx_wire.frames() for x, y in P]
    w2 = []
    for part in range(3):
        ys = [y for ft in range(0, 4096, 3) for x, y in fx_wire2.project(part, ft)[0]]
        w2.append((min(ys) - 4, max(ys) + 4))
    for i in range(NB):
        ini = BFX[i][1]
        if ini == 'wl_init': r = (min(wl) - 4, max(wl) + 4)
        elif ini == 'w2_init': r = w2[BFX[i][6][1]]
        elif ini.startswith('fire'): r = (200 - 2 * fx_fire.ROWS, 199)
        else: r = (fx_mirror.YB, fx_mirror.YB + fx_mirror.NB - 1)
        y0 = max(0, r[0]) & ~1; y1 = min(199, r[1])
        out.append((y0, y1))
    return out
ROWS = _rows()
def page_body(k, rasters):
    """an effect's page: its text, how, and the rasters - at most 8 lines of 40"""
    b = DESC[k % NB] + METHOD[k >= NB]
    if rasters: b = b + ['Rasters: colours 1-15 every 2 lines.']
    assert len(b) <= 8 and all(len(l) <= 40 for l in b), b
    return b
def title(k, rasters):
    return '%s, %s%s' % (SHORT[k % NB].upper(), 'CPU' if k >= NB else 'BLITTER', ' +RAS' if rasters else '')

def _fxlab_s():
    """FXLAB's generated source (built if missing or older than its generator)"""
    p = os.path.join(FXDIR, 'fxlab.s'); g = os.path.join(FXDIR, 'gen_demo.py')
    if not os.path.exists(p) or os.path.getmtime(p) < max(os.path.getmtime(os.path.join(FXDIR, f)) for f in os.listdir(FXDIR) if f.endswith('.py')):
        subprocess.run([sys.executable, g], cwd=FXDIR, check=True, stdout=subprocess.DEVNULL)
    return open(p).read()

def _cut(src, first, upto):
    """the lines from label `first` up to (not including) label `upto`"""
    a = src.index('\n' + first + ':') + 1; b = src.index('\n' + upto + ':', a) + 1
    return src[a:b]

def _hog(text):
    """FXLAB's rule: every blit started without HOG and restarted at each bus turn (Timer B gets in between)"""
    out = []; ng = 0
    for ln in text.split('\n'):
        m = re.match(r'^(\S*:)?\t(move\.w)\t(#\$([0-9a-fA-F]+)|d([0-7])),\$3c\(a6\)(.*)$', ln)
        if m and not (m.group(1) or '').startswith('blit_go'):
            lab, imm, dreg, rest = m.group(1) or '', m.group(4), m.group(5), m.group(6)
            if imm is not None:
                v = int(imm, 16)
                if not v & 0x4000: out.append(ln); continue
                out.append('%s\tmove.w\t#$%04x,$3c(a6)%s' % (lab, v & ~0x4000, rest))
            else:
                out.append('%s\tand.w\t#$bfff,d%s' % (lab, dreg)); out.append('\tmove.w\td%s,$3c(a6)%s' % (dreg, rest))
            ng += 1
            out += ['.fg%d:\tbset.b\t#7,$3c(a6)' % ng, '\tnop', '\tbne.s\t.fg%d' % ng]
        else: out.append(ln)
    return '\n'.join(out)

def fx_asm():
    src = _fxlab_s()
    fw = _cut(src, 'ras_install', 'copy_pic')                # the rasters, the tints, the transition, the palettes
    fw = re.sub(r'\tbsr\tswap\b', '\tbsr\tfx_swap', fw)
    fw = re.sub(r'\n\tbsr\tkeys\b[^\n]*', '', fw)
    fw = fw.replace('''	move.w	fxi,d0				; (the effect's palette, colour 0 from it)
	lsl.w	#5,d0
	lea	fxtab,a0
	move.l	8(a0,d0.w),trpal''', '''	move.l	#trcur,trpal			; (the palette shown: BlitBench 2's, or the effect's)''')
    fw = fw.replace('''clr_both:	move.l	scr0,a0
	bsr.s	clr1
	move.l	scr1,a0
	move.l	a0,drawscr
	bra.s	clr1''', '''clr_both:	move.l	scr0,a0			; (BlitBench 2 picks the screen to draw on itself)
	bsr.s	clr1
	move.l	scr1,a0
	bra.s	clr1''')
    assert 'trcur' in fw and 'fx_swap' in fw and 'move.l\ta0,drawscr' not in fw
    mods = '\n'.join(m.FX[0]['asm'] for m in MODS)
    return ''';;; ---- FXLAB's effects (scene 6): fill 0-%(N1)d without the rasters, %(N)d-%(N2)d with them
fx_scene:	move.w	fill,d0
	cmp.w	fx_cur,d0
	beq.s	.same
	bsr	fx_set
.same:	move.w	fxi,d0				; its frame
	lsl.w	#5,d0
	lea	fxtab,a0
	move.l	4(a0,d0.w),a0
	jsr	(a0)
	tst.w	fxras				; (the palette layer scrolled)
	beq.s	.nr
	move.w	fxi,d0
	lsl.w	#5,d0
	lea	fxtab,a0
	move.w	28(a0,d0.w),d1
	mulu	ft,d1
	lsr.l	#2,d1
	divu	#200,d1
	swap	d1
	move.w	d1,tintscr
.nr:	addq.w	#1,ft
	rts
;;; a new effect (d0: the fill): rasters off, its init, its palette, its forced part; the rasters' tables
fx_set:	move.w	d0,fx_cur
	bsr	ras_off
	moveq	#0,d1
	cmp.w	#%(N)d,d0
	blo.s	.r0
	sub.w	#%(N)d,d0
	moveq	#1,d1
.r0:	move.w	d0,fxi
	move.w	d1,fxras
	tst.b	hasblt				; (no blitter: the CPU's version)
	bne.s	.hb
	cmp.w	#%(NB)d,d0
	bhs.s	.hb
	add.w	#%(NB)d,d0
	move.w	d0,fxi
.hb:	move.w	#1,rassync			; (the rasters: the blitter's versions halt it and wait for the line end;
	cmp.w	#%(NB)d,fxi			; the CPU's write the colours at once - nothing else holds the bus)
	blo.s	.rs
	clr.w	rassync
.rs:	clr.w	pass
	clr.w	ft
	move.l	$462.w,fx0
	tst.b	hasblt
	beq.s	.cc
	bsr	clr_both
	bra.s	.cd
.cc:	bsr	c_clr_both
.cd:
	move.w	fxi,d0
	lsl.w	#5,d0
	lea	fxtab,a0
	add.w	d0,a0
	move.l	a0,-(sp)
	move.l	8(a0),a1
	bsr	set_pal
	move.l	(sp),a0
	move.l	(a0),a0
	jsr	(a0)				; init
	move.w	fxi,d0				; its part (if it has more than one)
	mulu	#6,d0
	lea	fxforce,a0
	add.w	d0,a0
	move.l	(a0)+,d0
	beq.s	.nf
	move.l	d0,a1
	move.w	(a0),(a1)
.nf:	move.l	(sp)+,a0
	tst.w	fxras
	beq.s	.x
	bsr	tint_fx				; (slow: before the measuring starts)
	tst.w	rasinst
	bne.s	.ri
	bsr	ras_install
	move.w	#1,rasinst
.ri:	sub.l	a0,a0
	moveq	#0,d0
	bsr	ras_on
	move.w	fxi,d0				; Timer B only over the object's rows (above and below: colour 0 alone)
	lsl.w	#2,d0
	lea	fxrows,a0
	move.w	0(a0,d0.w),rasy0
	move.w	2(a0,d0.w),rasnum
.x:	rts
;;; leaving scene 6: the rasters off
fx_leave:	tst.w	fx_cur
	bmi.s	.x
	bsr	ras_off
	move.w	#-1,fx_cur
	move.w	sr,-(sp)
	move.w	#$2700,sr
	move.w	(sp)+,sr
.x:	rts
;;; between the report's configurations: the screen shown turned away in tiles (untimed)
fx_transit:	tst.b	hasblt
	beq.s	.x
	bsr	fx_leave
	lea	$ffff8240.w,a0			; the colours shown, to fade from
	lea	trcur,a1
	moveq	#15,d0
.cp:	move.w	(a0)+,(a1)+
	dbra	d0,.cp
	move.l	drawscr,d0			; (the screen shown: drawscr; the transition draws on the other)
	move.l	scr0,a0
	cmp.l	a0,d0
	bne.s	.o
	move.l	scr1,a0
.o:	move.l	a0,drawscr
	bsr	transit
.x:	rts
fx_swap:	move.l	drawscr,d0
	lsr.l	#8,d0
	move.b	d0,$ffff8203.w
	lsr.w	#8,d0
	move.b	d0,$ffff8201.w
	move.b	#0,$ffff820d.w
	move.w	#37,-(sp)			; Vsync
	trap	#14
	addq.l	#2,sp
	move.l	drawscr,d0			; and the other one to draw on
	cmp.l	scr0,d0
	bne.s	.s1
	move.l	scr1,drawscr
	rts
.s1:	move.l	scr0,drawscr
	rts
''' % dict(N=NBF, N1=NBF - 1, N2=2 * NBF - 1, NB=NB) + fw + '\n' + _hog(mods) + '\n' + _cpu('\n'.join(gen_cpufx.patch(m.__name__, m.FX[0]['asm']) for m in MODS)) + C_CLR + gen_cpufx.asm() + gen_sblit.asm()

def _cpu(text):
    """the CPU's copy of the effects: its own labels (c_), the blitter's registers a shadow in RAM, each blit by sblit"""
    defs = sorted(set(re.findall(r'^([A-Za-z_]\w*):', text, re.M)), key=len, reverse=True)
    pat = re.compile(r'(?<![\w.$])(' + '|'.join(defs + ['clr_both', 'blit_go']) + r')\b')
    out = pat.sub(lambda m: 'sblit_go' if m.group(1) == 'blit_go' else 'c_' + m.group(1), text)
    out = out.replace('lea\t$ffff8a00.w,a6', 'lea\tsblt,a6')
    assert 'ffff8a' not in out and '$3c(a6)' not in out
    return ';;; ---- the CPU versions: the effects again, every blit by the software blitter\n' + out

C_CLR = '''c_clr_both:	move.l	scr0,a0			; both screens cleared by the CPU
	bsr.s	c_clr1
	move.l	scr1,a0
c_clr1:	lea	32000(a0),a0
	movem.l	d0-d7/a1-a6,-(sp)
	moveq	#0,d0
	moveq	#0,d1
	moveq	#0,d2
	moveq	#0,d3
	moveq	#0,d4
	moveq	#0,d5
	moveq	#0,d6
	moveq	#0,d7
	move.l	d0,a1
	move.l	d0,a2
	move.l	d0,a3
	move.l	d0,a4
	move.l	d0,a5
	move.l	d0,a6
	move.w	#614,d0				; (52 bytes a movem: 615 of them, then 20 bytes)
.cl:	movem.l	d1-d7/a1-a6,-(a0)
	dbra	d0,.cl
	moveq	#19,d0
.cr:	clr.b	-(a0)
	dbra	d0,.cr
	movem.l	(sp)+,d0-d7/a1-a6
	rts
'''

def fx_data(a, words, bytes_):
    a('\t.even')
    a('fxtab:')
    for lab, ini, frm, pal, pal2, ti, force in BFX:
        a('\tdc.l\t%s,%s,%s,0,%s' % (ini, frm, pal, pal2))
        a('\tdc.w\t0,0,1,%d,6,1' % ti)                     # (no split, no colour-0 table; tint layer, its speed; keep colour 0)
    a('fxrows:')                                         # each effect's rows: the first (even), the interrupts
    for i in range(NBF):
        y0, y1 = ROWS[i % NB]
        a('\tdc.w\t%d,%d' % (y0, (y1 - y0) // 2))
    a('fxforce:')
    for lab, ini, frm, pal, pal2, ti, force in BFX:
        a('\tdc.l\t%s\n\tdc.w\t%d' % ((force[0], force[1]) if force else (0, 0)))
    bytes_('tintdec', [((v & 7) << 1) | (v >> 3) for v in range(16)] + [(n >> 1) | ((n & 1) << 3) for n in range(16)])
    bytes_('tintsty', fx_list._styles())
    def _trmasks():
        out = []
        for k in range(4):
            j = 1 << k
            for qx, qy in ((1, 0), (1, 1), (0, 1), (0, 0)):
                out += [sum(0x8000 >> x for x in range(16) if (x // j) % 2 == qx and (y // j) % 2 == qy) for y in range(16)]
        return out
    words('trmask', _trmasks())
    import tr_dis
    words('trdis', tr_dis.words())
    words('rassync', [1])
    bytes_('trhold', [3, 2, 1, 1, 0, 0, 1, 1, 2, 3])
    words('trbig', [8, 0, 8 + 16 * 160, 8, 16 * 160, 16 * 160 + 8, 0, 16 * 160])
    words('ymul160', [y * 160 for y in range(200)])
    a('\t.even')
    for m in MODS: m.FX[0]['data'](a, words, bytes_)
    a('\t.even')

BSS = '''fx_cur:	ds.w	1
fxi:	ds.w	1
fxras:	ds.w	1
rasinst:	ds.w	1
pass:	ds.w	1
ft:	ds.w	1
fx0:	ds.l	1
skip:	ds.w	1
trn:	ds.w	1
trk:	ds.w	1
trj:	ds.w	1
trpal:	ds.l	1
trcur:	ds.w	16
oldvbl:	ds.l	1
oldtb:	ds.l	1
oldiera:	ds.b	1
oldimra:	ds.b	1
oldtbcr:	ds.b	1
oldtbdr:	ds.b	1
	.even
rason:	ds.w	1
rasnext:	ds.l	1
rasp:	ds.l	1
raspal1:	ds.l	1
raspal2:	ds.l	1
rassplit:	ds.w	1
rasp0:	ds.l	1
tintscr:	ds.w	1
tintbase:	ds.l	1
rasn:	ds.w	1
rasy0:	ds.w	1
rasnum:	ds.w	1
rasleft:	ds.w	1
tint1:	ds.b	410*32
tint2:	ds.b	410*32
''' + gen_sblit.BSS + gen_cpufx.BSS + '\n'.join(m.FX[0].get('bss', '') for m in MODS) + '\n\t.even'
