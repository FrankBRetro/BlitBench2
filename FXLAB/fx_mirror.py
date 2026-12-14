"""FXLAB: halls of mirrors. A cube whose faces show the last frame at half size, centred on each face: so the
cube holds a cube holding a cube...
Each frame the CPU halves the last frame's cube region (2 x 2 pixels ORed: lines survive) into a buffer with a
zero margin; then each face, a row at a time (the CPU walks its edges), is one or more blits from that buffer,
skewed so its centre lands on the face's, all 4 planes as the 4 lines of each blit. Every drawn pixel has
plane 3 set, so plane 3 of the buffer is its mask.
Three ways: filled - a row the face's colour, then cleared where the mask is, then the half frame ORed in;
see-through - every face, no fill, the half frame's planes 1-3 ORed into planes 0-2 (each generation's colour
index halved: fading inwards); halftone - as filled, the half frame let through a 4 x 4 Bayer halftone, its
density the face's light (the halftone's rows repeated 4 times: the 4 planes, the 4 lines, read one row).
(C) 2026 Francis C Bullen - MIT licence"""
import math, colorsys
import numpy as np
import fx_data as D
import fx_mesh as FM
import fx_wire as Wl

NF = 256
SZ, DZ, FOC = 0.62, 4.0, 200
CV = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
FACES = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
EDGES = [(a, b) for a in range(8) for b in range(a + 1, 8) if bin(a ^ b).count('1') == 1]
LIGHT = np.array([0.4, -0.5, -0.77]); LIGHT /= np.linalg.norm(LIGHT)
RX0, RX1, RY0, RY1 = 96, 224, 30, 170          # the region halved: the cube always inside
HX, HY = 128, 65                                # where the half lands in the buffer (centre on the screen's)
BAY4 = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]

def torus(n=8, m=4, R=1.0, r=0.42):
    V = []; F = []
    for i in range(n):
        for j in range(m):
            th, ph = 2 * math.pi * i / n, 2 * math.pi * j / m + math.pi / m
            V.append(((R + r * math.cos(ph)) * math.cos(th), (R + r * math.cos(ph)) * math.sin(th), r * math.sin(ph)))
    for i in range(n):
        for j in range(m):
            F.append((i * m + j, ((i + 1) % n) * m + j, ((i + 1) % n) * m + (j + 1) % m, i * m + (j + 1) % m))
    return np.array(V), F, (lambda c: c - np.array([*(c[:2] / max(1e-9, np.hypot(*c[:2])) * R), 0]))
def frustum():
    V = [(x * s_, y * s_, z) for z, s_ in ((-0.9, 1.15), (0.9, 0.55)) for x in (-1, 1) for y in (-1, 1)]
    F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return np.array(V), F, (lambda c: c)
SHAPES = {'cube': (CV, FACES, (lambda c: c)), 'torus': torus(), 'frustum': frustum()}
SCALE = {'cube': SZ, 'torus': 0.62, 'frustum': 0.6}

def frames(shape='cube'):
    """each frame: (P, faces (visible, colour, light level), the faces far to near, edge flags (1 front, 2 back))"""
    V, F, outward = SHAPES[shape]
    E = sorted({tuple(sorted((f[k], f[(k + 1) % 4]))) for f in F for k in range(4)})
    out = []
    for i in range(NF):
        t = 2 * math.pi * i / NF
        R = FM.rotm(t, 2 * t + 0.4, 0.5 * math.sin(t))
        Wc = V @ R.T * SCALE[shape] + np.array([0, 0, DZ])
        P = [(int(round(160 + FOC * w[0] / w[2])), int(round(100 + FOC * w[1] / w[2]))) for w in Wc]
        fc = []; zs = []
        for f in F:
            c = sum(V[k] for k in f) / 4
            n = np.cross(V[f[1]] - V[f[0]], V[f[3]] - V[f[0]])
            if n @ outward(c) < 0: n = -n                          # (outward)
            n = R @ n; n /= np.linalg.norm(n)
            cw = sum(Wc[k] for k in f) / 4
            vis = float(n @ cw) < 0
            lt = abs(float(n @ LIGHT))
            fc.append((vis, min(7, int(lt * 7.99)), min(15, int(lt * 16)))); zs.append(cw[2])
        order = sorted(range(len(F)), key=lambda j: -zs[j])
        fl = [(1 if any(fc[j][0] and a in F[j] and b in F[j] for j in range(len(F))) else 0) |
              (2 if any(not fc[j][0] and a in F[j] and b in F[j] for j in range(len(F))) else 0) for a, b in E]
        assert all(RX0 + 2 <= x <= RX1 - 3 and RY0 + 2 <= y <= RY1 - 3 for x, y in P), (shape, i, P)
        out.append((P, fc, order, fl))
    return out, F, E
FRS = {k: frames(k) for k in SHAPES}
FR = FRS['cube'][0]

def spans(poly):
    """{row: (xl, xr)} from the quad's edges, stepped in 16.16 as the asm does"""
    S = {}
    for k in range(4):
        (x0, y0), (x1, y1) = poly[k], poly[(k + 1) % 4]
        if y1 < y0: x0, y0, x1, y1 = x1, y1, x0, y0
        dy = y1 - y0; dx = x1 - x0
        st = 0 if dy == 0 else ((abs(dx) // dy) << 16) + (((abs(dx) % dy) << 16) // dy)
        if dx < 0: st = -st
        X = (x0 << 16) + 0x8000
        for y in range(y0, y1 + 1):
            xx = X >> 16
            l, r = S.get(y, (0x7fff, -1)); S[y] = (min(l, xx), max(r, xx))
            X += st
        if dy == 0:
            l, r = S[y0]; S[y0] = (min(l, x0, x1), max(r, x0, x1))
    return S

def half(last):
    """the last frame's region halved, 2 x 2 ORed, in the zero buffer"""
    H = np.zeros((200, 320), np.uint8)
    r = last[RY0:RY1, RX0:RX1]
    q = r[0::2, 0::2] | r[1::2, 0::2] | r[0::2, 1::2] | r[1::2, 1::2]
    H[HY:HY + q.shape[0], HX:HX + q.shape[1]] = q
    return H

def ht_rows(level):
    """the 4 x 4 Bayer cut at the level (0-16): its 4 rows, each a 16-pixel word"""
    return [sum(0x8000 >> x for x in range(16) if BAY4[y][x & 3] < level) for y in range(4)]

def model(mode, nfr, shape='cube'):
    """the screens shown after frames 0 .. nfr-1 (mode 0 filled, 1 see-through, 2 halftone, 3 inside out, 4 rails)"""
    FRm, FACESm, EDGESm = FRS[shape]
    scr = [np.zeros((200, 320), np.uint8) for _ in range(2)]; shown = []; cur = 0
    for ft in range(nfr):
        last = scr[1 - cur]; Hb = half(last)
        new = scr[cur]; new[YB:YB + NB] = 0
        P, fc, order, fl = FRm[ft & (NF - 1)]
        for j in order:
            f = FACESm[j]; vis, col, lvl = fc[j]
            if mode in (0, 2, 5, 6) and not vis: continue
            if mode == 3 and vis: continue                  # (inside out: the back faces)
            poly = [P[k] for k in f]
            cx = (sum(p[0] for p in poly)) >> 2; cy = (sum(p[1] for p in poly)) >> 2
            dx, dy = cx - 160, cy - 100
            hr = ht_rows(lvl)
            for y, (xl, xr) in spans(poly).items():
                if xr < xl: continue
                s = Hb[y - dy, xl - dx:xr - dx + 1]
                if mode in (1, 4): new[y, xl:xr + 1] |= s >> 1; continue
                c = 8 + col
                if mode == 5: new[y, xl:xr + 1] = c ^ s; continue          # (XOR: the face's colour ^ the half frame)
                if mode == 6: new[y, xl:xr + 1] = s if j & 1 == 0 else (~s) & 15; continue   # (NOT source, every other face)
                if mode in (0, 3): new[y, xl:xr + 1] = np.where(s & 8, s, c)
                else:
                    hb = np.array([(hr[y & 3] >> (15 - (x & 15))) & 1 for x in range(xl, xr + 1)], bool)
                    m = (s & 8).astype(bool) & hb
                    new[y, xl:xr + 1] = np.where(m, s, c)
        bit = 2 if mode == 3 else 1
        lc, lw = (8 + ((ft >> 1) & 7), 5) if mode == 4 else (15, 1)
        lines = [(a, b, lc, lw) for k, (a, b) in enumerate(EDGESm) if mode in (1, 4) or fl[k] & bit]
        lm = Wl.model((P, lines)) > 0
        new[lm] = lc
        shown.append(new.copy()); cur ^= 1
    return shown

YB = min(min(y for x, y in fr[0]) for k in FRS for fr in FRS[k][0]) - 2
NB = max(max(y for x, y in fr[0]) for k in FRS for fr in FRS[k][0]) + 3 - YB
CL0, CL1 = RX0 // 16, (RX1 - 1) // 16                  # (the words cleared each frame)

def _data(a, words, bytes_):
    for nm, (Fs, Fc, Ed) in FRS.items():
        nv = len(SHAPES[nm][0]); nf = len(Fc); ne = len(Ed)
        rec = []
        for P, fc, order, fl in Fs:
            rec += [v for p in P for v in p] + [(8 + c) | (l << 8) | (0x8000 if v else 0) for v, c, l in fc]
            bb = order + [0] * (nf & 1) + fl + [0] * (ne & 1)
            rec += [bb[k] << 8 | bb[k + 1] for k in range(0, len(bb), 2)]
        words('mirfr_' + nm, rec)
        words('mirfe_' + nm, [w for a_, b_ in Ed for w in (a_ * 4, b_ * 4, 0, 1)])
        words('mirf5_' + nm, [w for a_, b_ in Ed for w in (a_ * 4, b_ * 4, 0, 5)])
        words('mirfc_' + nm, [k * 4 for f in Fc for k in f])
        fo = nv * 4; oo = fo + nf * 2; eo = oo + nf + (nf & 1); rs = eo + ne + (ne & 1)
        a('mirsh_%s:\tdc.l\tmirfr_%s,mirfc_%s,mirfe_%s,mirf5_%s\n\tdc.w\t%d,%d,%d,%d,%d,%d' % (nm, nm, nm, nm, nm, rs, fo, nf, oo, eo, ne))
    ev = []
    for w in range(65536):                               # (16 pixels: their 8 pairs ORed, a byte)
        ev.append(sum(1 << (7 - k) for k in range(8) if (w >> (14 - 2 * k)) & 3))
    bytes_('mirev', ev)
    words('mircols', [0xffff if c >> p & 1 else 0 for c in range(16) for p in range(4)])
    words('mirht', [w for lv in range(17) for w in [r for r in ht_rows(lv) for _ in range(4)]])
    words('mirpal0', [0] * 8 + [D.ste(int(40 + 150 * (k / 7) ** 1.3), int(50 + 120 * (k / 7)), int(110 + 145 * (k / 7) ** 0.8)) for k in range(7)] + [D.ste(255, 230, 255)])
    pb = [0] * 16
    for i in range(1, 16):
        hb = i.bit_length()                              # (the generations: 15 the edges, 7, 3, 1 inwards)
        pb[i] = D.ste(*(int(v * (0.25 + 0.75 * (hb / 4) ** 1.5)) for v in (120, 230, 255)))
    words('mirpal1', pb)
    p4 = []
    for f in range(32):                                  # (the line effects' palettes: the hue turning)
        for i in range(16):
            g = i.bit_length() if i else 0               # (the generation: 4 the lines, 3, 2, 1 inwards)
            hue = (f / 32 + i / 16 * 0.5) % 1
            r, gg, b = colorsys.hsv_to_rgb(hue, 0.8, (g / 4) ** 1.3 if g else 0)
            p4.append(D.ste(int(255 * r), int(255 * gg), int(255 * b)))
    words('mirpal4', p4)
    words('mirpal5', [0] + [D.ste(*[int(255 * v) for v in colorsys.hsv_to_rgb(0.62 + 0.45 * i / 15, 0.75, 0.15 + 0.85 * i / 15)]) for i in range(1, 16)])
    words('mirpal3', [0] * 8 + [D.ste(int(110 + 145 * (k / 7) ** 1.1), int(50 + 140 * (k / 7) ** 1.3), int(40 + 60 * (k / 7))) for k in range(7)] + [D.ste(255, 255, 220)])
    words('mirpal2', [0] * 8 + [D.ste(int(70 + 160 * (k / 7) ** 1.2), int(40 + 90 * (k / 7)), int(60 + 80 * (k / 7))) for k in range(7)] + [D.ste(255, 240, 200)])

PAGE = {0: ['A cube whose faces show the last frame',
            'at half size, centred on each face: a',
            'cube in a cube in a cube. The CPU',
            'halves the last frame (2 x 2 ORed, so',
            'lines survive) into a zero-margined',
            'buffer; each face row is blits from it,',
            'skewed onto the face, the 4 planes as',
            'the 4 lines of each blit. Plane 3 is',
            'the mask: a row the face\'s colour,',
            'cleared under the mask, the half frame',
            'ORed in.'],
        1: ['The same, every face and no fill: the',
            'half frame\'s planes 1-3 ORed into',
            'planes 0-2 through each face - every',
            'generation\'s colour index halved, so',
            'the cubes fade as they go in. Edges:',
            'smudge lines in colour 15.',
            '', '', '', '', ''],
        2: ['The same filled, but the half frame',
            'let through a 4 x 4 Bayer halftone',
            '(HOP 3), its density the face\'s light.',
            'The halftone holds the 4 rows each 4',
            'times: the 4 planes are the 4 lines',
            'of each blit, and all read one row.',
            '', '', '', '', ''],
        3: ['The filled one inside out: the back',
            'faces instead of the front ones - the',
            'inside of the cube, its walls showing',
            'the last frame, which shows the inside',
            'of the cube...',
            '', '', '', '', '', ''],
        4: ['See-through again, the edges drawn',
            'three times side by side (rails 2',
            'pixels apart), their colour stepping',
            'every other frame, the palette\'s hue',
            'turning: each generation inwards a',
            'colour index halved, so a trail of',
            'older colours runs into the cube.',
            '', '', '', ''],
        5: ['A torus, see-through: 32 faces, each',
            'showing the last frame at half size',
            'centred on it, its planes 1-3 ORed',
            'into 0-2. The faces are drawn far to',
            'near (sorted beforehand), every one',
            'its own window onto the last frame.',
            '', '', '', '', ''],
        6: ['A frustum - a square trapezoid prism -',
            'filled: the big face and the small one',
            'show the same last frame, so the cube',
            'of mirrors becomes a tunnel narrowing',
            'one way.',
            '', '', '', '', '', ''],
        7: ['The stencil XORed: each face its colour,',
            'then the half frame XORed on (OP 6),',
            'all 4 planes the 4 lines of a blit.',
            'Each generation flips the colours of',
            'the one before.',
            '', '', '', '', '', ''],
        8: ['The stencil plain on every other face',
            '(OP 3) and NOT source on the rest',
            '(OP 12): the cube inside alternates',
            'with its own negative as it goes in.',
            '', '', '', '', '', '', '']}
NAMES = {0: 'Hall of mirrors', 1: 'Hall of mirrors, see-through', 2: 'Hall of mirrors, halftone',
         3: 'Hall of mirrors, inside out', 4: 'Hall of mirrors, three rails', 5: 'Hall of mirrors: a torus',
         6: 'Hall of mirrors: a frustum', 7: 'Hall of mirrors, XOR', 8: 'Hall of mirrors, NOT source'}
MODE = {0: (0, 'cube'), 1: (1, 'cube'), 2: (2, 'cube'), 3: (3, 'cube'), 4: (4, 'cube'), 5: (1, 'torus'), 6: (0, 'frustum'),
        7: (5, 'cube'), 8: (6, 'cube')}

ASM = r''';;; ---- the halls of mirrors (mirmode 0 filled, 1 see-through, 2 halftone)
mir_init0:	moveq	#0,d0
	lea	mirsh_cube,a0
	bra.s	mir_is
mir_init1:	moveq	#1,d0
	lea	mirsh_cube,a0
	bra.s	mir_is
mir_init2:	moveq	#2,d0
	lea	mirsh_cube,a0
	bra.s	mir_is
mir_init3:	moveq	#3,d0
	lea	mirsh_cube,a0
	bra.s	mir_is
mir_init4:	moveq	#4,d0
	lea	mirsh_cube,a0
	bra.s	mir_is
mir_init5:	moveq	#1,d0				; (the torus: see-through)
	lea	mirsh_torus,a0
	bra.s	mir_is
mir_init6:	moveq	#0,d0				; (the frustum: filled)
	lea	mirsh_frustum,a0
	bra.s	mir_is
mir_init7:	moveq	#5,d0				; (XOR)
	lea	mirsh_cube,a0
	bra.s	mir_is
mir_init8:	moveq	#6,d0				; (NOT source, every other face)
	lea	mirsh_cube,a0
mir_is:	move.w	d0,mirmode			; the shape: its frames, corners, edges; sizes and offsets
	move.l	(a0)+,mirsfr
	move.l	(a0)+,mirsfc
	move.l	(a0)+,mirsfe
	move.l	(a0)+,mirsf5
	move.w	(a0)+,mirrs
	move.w	(a0)+,mirfo
	move.w	(a0)+,mirnf
	move.w	(a0)+,miroo
	move.w	(a0)+,mireo
	move.w	(a0)+,mirne
mir_i:	lea	mirhb,a0			; the half buffer: all zero (only its middle is written)
	move.w	#7999,d0
.cl:	clr.l	(a0)+
	dbra	d0,.cl
	clr.w	wlwid
	bra	clr_both

mir_frame:	cmp.w	#4,mirmode			; (the line effects: the palette turned each frame)
	bne.s	.np
	move.w	ft,d0
	lsr.w	#1,d0
	and.w	#31,d0
	lsl.w	#5,d0
	lea	mirpal4,a1
	add.w	d0,a1
	bsr	set_pal
.np:	lea	$ffff8a00.w,a6
	bsr	mir_half
	moveq	#-1,d0				; this screen's cube rows cleared
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	move.w	#$0000,$3a(a6)
	move.w	#2,$2e(a6)
	move.w	#2,$30(a6)
	move.l	drawscr,a0
	add.l	#%(YB)d*160,a0
	move.l	a0,$32(a6)
	move.w	#80,$36(a6)
	move.w	#%(NB)d,$38(a6)
	move.w	#$8000,d0
	bsr	blit_go
	move.w	ft,d0				; this frame's record
	and.w	#%(M)d,d0
	mulu	mirrs,d0
	move.l	mirsfr,a5
	add.l	d0,a5
	move.l	a5,mirrec
	clr.w	mirk				; the faces, far to near
.fc:	move.l	mirrec,a5
	move.w	miroo,d0
	add.w	mirk,d0
	moveq	#0,d7
	move.b	0(a5,d0.w),d7			; (this one)
	move.w	d7,d0
	add.w	d0,d0
	add.w	mirfo,d0
	move.w	0(a5,d0.w),d6			; visible | light << 8 | colour
	cmp.w	#1,mirmode
	beq.s	.al
	cmp.w	#4,mirmode
	beq.s	.al
	cmp.w	#3,mirmode
	bne.s	.vi
	tst.w	d6				; (inside out: the hidden ones)
	bmi.s	.nf
	bra.s	.al
.vi:	tst.w	d6
	bpl.s	.nf
.al:	move.w	d6,mircol
	move.w	d7,mirfj
	bsr	mir_face
.nf:	addq.w	#1,mirk
	move.w	mirk,d0
	cmp.w	mirnf,d0
	blo.s	.fc
	clr.w	wlwid				; (the halftone may hold the Bayer rows: the brush reloaded)
	moveq	#-1,d0				; the edges: smudge lines, colour 15 (the masks all ones again)
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	moveq	#15,d1
	cmp.w	#4,mirmode
	bne.s	.c4
	move.w	ft,d1				; (the three rails: 8 + (ft / 2) & 7)
	lsr.w	#1,d1
	and.w	#7,d1
	addq.w	#8,d1
.c4:	lea	wlops,a0
	moveq	#3,d2
.co:	lsr.w	#1,d1
	bcc.s	.cz
	move.w	#$0107,(a0)+
	bra.s	.cy
.cz:	move.w	#$0104,(a0)+
.cy:	dbra	d2,.co
	move.l	mirsfe,a4			; the edges: those of the faces drawn (flag bit 0 front, 1 back); all
	moveq	#1,d5				; when see-through
	cmp.w	#3,mirmode
	bne.s	.e3
	moveq	#2,d5
.e3:	cmp.w	#1,mirmode
	bne.s	.e4
	moveq	#3,d5
.e4:	cmp.w	#4,mirmode
	bne.s	.ee
	moveq	#3,d5
	move.l	mirsf5,a4
.ee:	move.w	d5,mirebit
	clr.w	mirk
.ed:	move.l	mirrec,a5
	move.w	mireo,d0
	add.w	mirk,d0
	move.b	0(a5,d0.w),d0
	and.w	mirebit,d0
	beq.s	.en
	bsr	wl_brush
	bsr	wl_one
.en:	addq.l	#8,a4
	addq.w	#1,mirk
	move.w	mirk,d0
	cmp.w	mirne,d0
	blo.s	.ed
	rts

;;; the last frame (the screen shown) halved: 2 x 2 pixels ORed, rows %(RY0)d-%(RY1)d, words %(CL0)d-%(CL1)d
mir_half:	move.l	drawscr,a0			; the shown one: the other
	move.l	scr0,a1
	cmp.l	a0,a1
	bne.s	.h0
	move.l	scr1,a1
.h0:	lea	%(SRO)d(a1),a1
	lea	mirhb+%(HBO)d,a2
	lea	mirev,a3			; (a word's 8 pixel pairs ORed: a byte, one look-up)
	moveq	#0,d0
	moveq	#0,d1
	move.w	#%(HR)d-1,d7			; the half's rows
.hr:	moveq	#3,d6				; its planes
	move.l	a1,a0
	move.l	a2,a4
.hp:	moveq	#%(HW)d-1,d5			; its words
	move.l	a0,-(sp)
.hw:	move.w	(a0),d0				; 2 words of 2 rows: 1 word
	or.w	160(a0),d0
	move.b	0(a3,d0.l),d2
	lsl.w	#8,d2
	move.w	8(a0),d1
	or.w	168(a0),d1
	move.b	0(a3,d1.l),d2
	move.w	d2,(a4)
	lea	16(a0),a0
	addq.l	#8,a4
	dbra	d5,.hw
	move.l	(sp)+,a0
	addq.l	#2,a0
	lea	-%(HW)d*8+2(a4),a4
	dbra	d6,.hp
	lea	320(a1),a1
	lea	160(a2),a2
	dbra	d7,.hr
	rts

;;; face d7 (its colour, light, visibility in mircol): its spans, then its rows
mir_face:	movem.l	d6-d7,-(sp)
	move.l	mirrec,a5
	move.l	mirsfc,a0
	move.w	d7,d0
	lsl.w	#3,d0
	add.w	d0,a0				; (its 4 corners: offsets into the record)
	moveq	#0,d4				; the centre (sum / 4)
	moveq	#0,d5
	moveq	#3,d1
.cs:	move.w	(a0)+,d0
	add.w	0(a5,d0.w),d4
	add.w	2(a5,d0.w),d5
	dbra	d1,.cs
	asr.w	#2,d4
	asr.w	#2,d5
	sub.w	#160,d4
	sub.w	#100,d5
	move.w	d4,mirdx
	move.w	d5,mirdy
	subq.l	#8,a0
	move.w	#$7fff,miry0			; the spans: rows reached
	move.w	#-1,miry1
	moveq	#3,d6				; 4 edges
.eg:	move.w	(a0),d0
	move.w	0(a5,d0.w),d0			; x0 y0
	move.w	(a0),d1
	move.w	2(a5,d1.w),d1
	move.w	d6,d2				; the next corner
	beq.s	.e0
	move.w	2(a0),d2
	bra.s	.e1
.e0:	move.w	-6(a0),d2
.e1:	move.w	0(a5,d2.w),d3			; x1 y1
	move.w	2(a5,d2.w),d2
	exg	d2,d3				; (d2 x1, d3 y1)
	cmp.w	d1,d3
	bge.s	.e2
	exg	d0,d2
	exg	d1,d3
.e2:	bsr	mir_edge
	addq.l	#2,a0
	dbra	d6,.eg
	move.w	miry0,d7			; the rows
.rw:	lea	mirxl,a0
	lea	mirxr,a1
	move.w	d7,d0
	add.w	d0,d0
	move.w	0(a0,d0.w),d4			; xl, xr
	move.w	0(a1,d0.w),d5
	cmp.w	d4,d5
	blt.s	.rn
	bsr	mir_row
.rn:	addq.w	#1,d7
	cmp.w	miry1,d7
	ble.s	.rw
	movem.l	(sp)+,d6-d7
	rts

;;; an edge (d0 x0, d1 y0) - (d2 x1, d3 y1), y0 <= y1: each row's xl / xr, x stepped in 16.16
mir_edge:	movem.l	d4-d7/a0,-(sp)
	cmp.w	miry0,d1
	bge.s	.m0
	move.w	d1,d4				; (new rows: their xl / xr reset)
	move.w	miry0,d5
	cmp.w	#$7fff,d5
	bne.s	.m1
	move.w	d3,d5
	addq.w	#1,d5
.m1:	bsr	mir_rst
	move.w	d1,miry0
.m0:	cmp.w	miry1,d3
	ble.s	.m2
	move.w	miry1,d4
	addq.w	#1,d4
	cmp.w	d1,d4
	bge.s	.m3
	move.w	d1,d4
.m3:	move.w	d3,d5
	addq.w	#1,d5
	bsr	mir_rst
	move.w	d3,miry1
.m2:	move.w	d3,d6				; dy, dx: the step
	sub.w	d1,d6
	move.w	d2,d5
	sub.w	d0,d5
	moveq	#0,d4
	tst.w	d6
	beq.s	.st
	move.w	d5,d7
	bpl.s	.ab
	neg.w	d7
.ab:	ext.l	d7
	divu	d6,d7				; |dx| / dy: the whole part, the remainder
	moveq	#0,d4
	move.w	d7,d4
	swap	d4
	clr.w	d7
	divu	d6,d7				; (remainder << 16) / dy: the fraction
	move.w	d7,d4
	tst.w	d5
	bpl.s	.st
	neg.l	d4
.st:	move.w	d0,d7				; x = x0 << 16 + $8000
	swap	d7
	move.w	#$8000,d7
	lea	mirxl,a0
	add.w	d1,a0
	add.w	d1,a0
.sy:	swap	d7
	cmp.w	(a0),d7
	bge.s	.s1
	move.w	d7,(a0)
.s1:	cmp.w	mirxr-mirxl(a0),d7
	ble.s	.s2
	move.w	d7,mirxr-mirxl(a0)
.s2:	swap	d7
	add.l	d4,d7
	addq.l	#2,a0
	addq.w	#1,d1
	cmp.w	d3,d1
	ble.s	.sy
	tst.w	d6				; (a flat edge: both ends)
	bne.s	.sx
	lea	mirxl,a0
	add.w	d3,a0
	add.w	d3,a0
	cmp.w	(a0),d2
	bge.s	.f1
	move.w	d2,(a0)
.f1:	cmp.w	mirxr-mirxl(a0),d2
	ble.s	.sx
	move.w	d2,mirxr-mirxl(a0)
.sx:	movem.l	(sp)+,d4-d7/a0
	rts
;;; rows d4 .. d5-1: xl $7fff, xr -1
mir_rst:	lea	mirxl,a1
	add.w	d4,a1
	add.w	d4,a1
.rr:	cmp.w	d5,d4
	bge.s	.rx
	move.w	#$7fff,(a1)
	move.w	#-1,mirxr-mirxl(a1)
	addq.l	#2,a1
	addq.w	#1,d4
	bra.s	.rr
.rx:	rts

;;; row d7 of the face, xl d4 .. xr d5: its blits
mir_row:	movem.l	d4-d7,-(sp)
	move.w	d4,d0				; the words, the masks
	lsr.w	#4,d0
	move.w	d5,d1
	lsr.w	#4,d1
	sub.w	d0,d1
	addq.w	#1,d1				; X
	move.w	d1,mirx
	moveq	#-1,d2
	move.w	d4,d3
	and.w	#15,d3
	lsr.w	d3,d2				; ENDMASK1
	moveq	#-1,d3
	move.w	d5,d6
	and.w	#15,d6
	sub.w	#15,d6
	neg.w	d6
	lsl.w	d6,d3				; ENDMASK3
	cmp.w	#1,d1
	bne.s	.m2
	and.w	d3,d2
.m2:	move.w	d2,$28(a6)
	move.w	#-1,$2a(a6)
	move.w	d3,$2c(a6)
	move.l	drawscr,a1			; the destination
	move.w	d7,d2
	mulu	#160,d2
	add.l	d2,a1
	move.w	d0,d2
	lsl.w	#3,d2
	add.w	d2,a1
	move.w	d7,d2				; the source: row y - dy, word j - 1, j = W0 - (dx >> 4)
	sub.w	mirdy,d2
	mulu	#160,d2
	lea	mirhb,a0
	add.l	d2,a0
	move.w	mirdx,d2
	asr.w	#4,d2
	move.w	d0,d3
	sub.w	d2,d3
	subq.w	#1,d3
	lsl.w	#3,d3
	add.w	d3,a0
	move.w	mirdx,d6			; the skew, FXSR
	and.w	#15,d6
	or.w	#$8080,d6
	move.w	d1,d5				; (DST_YINC: the next plane)
	subq.w	#1,d5
	lsl.w	#3,d5
	neg.w	d5
	addq.w	#2,d5
	move.w	#8,$20(a6)
	move.w	#8,$2e(a6)
	move.w	d1,$36(a6)
	cmp.w	#1,mirmode
	beq.s	.st
	cmp.w	#4,mirmode
	bne.s	.fl
.st:
;;; see-through: planes 1-3 ORed into planes 0-2
	move.w	#$0207,$3a(a6)
	addq.l	#2,a0
	move.l	a0,$24(a6)
	move.w	d5,d3
	subq.w	#8,d3				; SRC_YINC = 2 - 8 X
	move.w	d3,$22(a6)
	move.l	a1,$32(a6)
	move.w	d5,$30(a6)
	move.w	#3,$38(a6)
	move.w	d6,d0
	bsr	blit_go
	bra	.rx
;;; NOT source on odd faces (OP 12), plain on even (OP 3): one blit
.fl:	cmp.w	#6,mirmode
	bne.s	.fx
	move.w	#$0203,d0
	btst	#0,mirfj+1
	beq.s	.f6
	move.w	#$020c,d0
.f6:	move.w	d0,$3a(a6)
	move.l	a0,$24(a6)
	move.w	d5,d3
	subq.w	#8,d3
	move.w	d3,$22(a6)
	move.l	a1,$32(a6)
	move.w	d5,$30(a6)
	move.w	#4,$38(a6)
	move.w	d6,d0
	bsr	blit_go
	bra	.rx
;;; filled / halftone / XOR: the face's colour (4 words, one a plane: SRC_XINC 0)
.fx:	move.w	mircol,d0
	and.w	#15,d0
	lsl.w	#3,d0
	lea	mircols,a2
	add.w	d0,a2
	move.w	#$0203,$3a(a6)
	move.w	#0,$20(a6)
	move.w	#2,$22(a6)
	move.l	a2,$24(a6)
	move.l	a1,$32(a6)
	move.w	d5,$30(a6)
	move.w	#4,$38(a6)
	move.w	#$8000,d0
	bsr	blit_go
	move.w	#8,$20(a6)
	cmp.w	#5,mirmode			; (XOR: the half frame XORed on, all 4 planes)
	bne.s	.nx
	move.w	#$0206,$3a(a6)
	move.l	a0,$24(a6)
	move.w	d5,d3
	subq.w	#8,d3
	move.w	d3,$22(a6)
	move.l	a1,$32(a6)
	move.w	#4,$38(a6)
	move.w	d6,d0
	bsr	blit_go
	bra	.rx
.nx:	moveq	#2,d4				; HOP: 2 (source), 3 (source AND the halftone)
	cmp.w	#2,mirmode
	bne.s	.h2
	moveq	#3,d4
	bsr	mir_ht
.h2:	move.w	d4,d0				; cleared under the mask (plane 3, read 4 times)
	lsl.w	#8,d0
	or.w	#4,d0
	move.w	d0,$3a(a6)
	lea	6(a0),a2
	move.l	a2,$24(a6)
	move.w	d1,d3
	lsl.w	#3,d3
	neg.w	d3
	move.w	d3,$22(a6)			; SRC_YINC = -8 X: the same row again
	move.l	a1,$32(a6)
	move.w	#4,$38(a6)
	bsr	mir_line			; (the halftone's line, in CTRL)
	or.w	d6,d0
	bsr	blit_go
	move.w	d4,d0				; the half frame ORed in
	lsl.w	#8,d0
	or.w	#7,d0
	move.w	d0,$3a(a6)
	move.l	a0,$24(a6)
	move.w	d5,d3
	subq.w	#8,d3
	move.w	d3,$22(a6)
	move.l	a1,$32(a6)
	move.w	#4,$38(a6)
	bsr	mir_line
	or.w	d6,d0
	bsr	blit_go
.rx:	movem.l	(sp)+,d4-d7
	rts
;;; the halftone's first line for row d7: 4 (y & 3), counting up through the 4 planes - or, when DST_YINC is
;;; negative (more than one word: the line counter counts down), 4 (y & 3) + 3
mir_line:	move.w	d7,d0
	and.w	#3,d0
	lsl.w	#2,d0
	cmp.w	#1,d1
	beq.s	.l1
	addq.w	#3,d0
.l1:	lsl.w	#8,d0
	rts
;;; the halftone: the face's light's Bayer rows (each 4 times)
mir_ht:	move.l	a0,-(sp)
	move.w	mircol,d0
	lsr.w	#8,d0
	and.w	#31,d0
	lsl.w	#5,d0
	lea	mirht,a0
	add.w	d0,a0
	movem.l	d0-d3,-(sp)
	movem.l	(a0)+,d0-d3
	movem.l	d0-d3,(a6)
	movem.l	(a0),d0-d3
	movem.l	d0-d3,16(a6)
	movem.l	(sp)+,d0-d3
	move.l	(sp)+,a0
	rts
'''

BSS = ('mirsfr:\tds.l\t1\nmirsfc:\tds.l\t1\nmirsfe:\tds.l\t1\nmirsf5:\tds.l\t1\nmirrs:\tds.w\t1\nmirfo:\tds.w\t1\n'
       'mirfj:\tds.w\t1\nmirnf:\tds.w\t1\nmiroo:\tds.w\t1\nmireo:\tds.w\t1\nmirne:\tds.w\t1\nmirk:\tds.w\t1\nmirebit:\tds.w\t1\n'
       'mirhb:\tds.b\t32000\nmirxl:\tds.w\t200\nmirxr:\tds.w\t200\nmirmode:\tds.w\t1\nmirrec:\tds.l\t1\n'
       'mircol:\tds.w\t1\nmirdx:\tds.w\t1\nmirdy:\tds.w\t1\nmiry0:\tds.w\t1\nmiry1:\tds.w\t1\nmirx:\tds.w\t1')
_asm = ASM % dict(YB=YB, NB=NB, M=NF - 1, REC=48, RY0=RY0, RY1=RY1, CL0=CL0, CL1=CL1, HY=HY, HX=HX,
                  HR=(RY1 - RY0) // 2, HW=(RX1 - RX0) // 32,
                  SRO=RY0 * 160 + CL0 * 8, HBO=HY * 160 + HX // 16 * 8)
PALS = {0: 'mirpal0', 1: 'mirpal1', 2: 'mirpal2', 3: 'mirpal3', 4: 'mirpal4', 5: 'mirpal1', 6: 'mirpal3', 7: 'mirpal5',
        8: 'mirpal5'}
FX = [dict(name=NAMES[m], init='mir_init%d' % m, frame='mir_frame', pal=PALS[m],
           data=_data if m == 0 else (lambda a, w, b: None), asm=_asm if m == 0 else '', bss=BSS if m == 0 else '',
           page=PAGE[m]) for m in range(9)]
