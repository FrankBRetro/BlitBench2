"""The benchmark report for gen.py: R runs every view in every mode, synced to the VBL and free-running, and
writes BLTBNCH2.PDF. The PDF is built here as a template - text, tables, bar charts, the xref - with fixed-width slots
for every number; the 68000 fills the slots from its measurements and writes the file (GEMDOS).
(C) 2026 Francis C Bullen"""

# ---------------------------------------------------------------- what is measured
METH = ['CPU', 'Blitter', 'Smudge']
FILLS = ['Span, CPU', 'Span, blitter', 'XOR, CPU', 'XOR, blitter', 'Stencil, CPU', 'Stencil, blitter', 'Pattern, CPU', 'Pattern, blitter',
         'Block, blitter', 'Block pattern, blitter']
PF = (0, 1, 2, 3, 6, 7)                                    # the fills of the views without stencils (6, 7: the patterns)
CFG = []                                                   # (scene, method, lines, fill, labels)
for n in (40, 160, 255):
    for m in range(3): CFG.append(dict(scene=0, mode=m, n=n, fill=0, view='Lines', a=METH[m], b=str(n)))
for f in range(8):                                         # (4, 5: the stencils - the cube's faces windows onto images; 6, 7: the patterns)
    for m in range(3): CFG.append(dict(scene=1, mode=m, n=40, fill=f, view='Cube', a=FILLS[f], b=METH[m]))
for f in PF: CFG.append(dict(scene=2, mode=0, n=40, fill=f, view='Torus', a=FILLS[f], b=''))
for f in PF: CFG.append(dict(scene=3, mode=0, n=40, fill=f, view='Road', a=FILLS[f], b=''))
for f in PF:                                               # the same cube and torus near full screen (the 176 rows)
    for m in range(3): CFG.append(dict(scene=1, mode=m, n=40, fill=f, big=1, view='Big cube', a=FILLS[f], b=METH[m]))
for f in PF: CFG.append(dict(scene=2, mode=0, n=40, fill=f, big=1, view='Big torus', a=FILLS[f], b=''))
FF = (0, 1, 6, 7, 8, 9)                                     # the full-screen fill: spans, patterns, blocks (a blit a plane)
for f in FF: CFG.append(dict(scene=4, mode=0, n=40, fill=f, view='Fill', a=FILLS[f], b=''))
import gen_img                                              # flip, zoom, rotate: the CPU and the blitter's smudge
for f in range(10): CFG.append(dict(scene=5, mode=0, n=40, fill=f, view='Image', a=gen_img.NAMES[f], b=''))
import gen_shade                                            # the shaded fills: a light level a corner, dithered (smudge shading)
SH_METH = lambda f: 'CPU' if f % 2 == 0 else ('blitter' if gen_shade.LOOKS[(f - 10) // 2] in ('1y', 'cy', 'ry') else 'hybrid')
SH_HYB = (11, 15, 17, 21, 23)                               # (the by-word looks' blitter fills: the CPU / blitter hybrid - tuned smudge)
for v, sc in (('Shaded cube', 1), ('Shaded torus', 2)):
    for f in range(10, 26): CFG.append(dict(scene=sc, mode=0, n=40, fill=f, view=v, a=gen_shade.NAMES[(f - 10) // 2] + ', ' + SH_METH(f), b='',
                                            tuned=int(f in SH_HYB)))
LIVE = ('Cube live', 'Torus live', 'Big cube live', 'Big torus live', 'Road live')    # no precalculation: the 68000's maths every frame
for f in range(6): CFG.append(dict(scene=1, mode=1, n=40, fill=f, live=1, view='Cube live', a=FILLS[f], b=METH[1]))
for f in range(4): CFG.append(dict(scene=2, mode=0, n=40, fill=f, live=1, view='Torus live', a=FILLS[f], b=''))
for f in range(4): CFG.append(dict(scene=1, mode=1, n=40, fill=f, big=1, live=1, view='Big cube live', a=FILLS[f], b=METH[1]))
for f in range(4): CFG.append(dict(scene=2, mode=0, n=40, fill=f, big=1, live=1, view='Big torus live', a=FILLS[f], b=''))
for f in range(4): CFG.append(dict(scene=3, mode=0, n=40, fill=f, live=1, view='Road live', a=FILLS[f], b=''))
import gen_fx                                               # FXLAB's effects (scene 6): smudge wireframes, fire, complex stencil mapping;
for r in (0, 1):                                            # each effect by the blitter, then by the CPU (side by side, as the rest)
    for k in [j + c * gen_fx.NB for j in range(gen_fx.NB) for c in (0, 1)]: CFG.append(dict(scene=6, mode=int(k < gen_fx.NB), n=40, fill=k + r * gen_fx.NBF,
                                                 view='Effects, rasters' if r else 'Effects', a=gen_fx.BFX[k][0],
                                                 b='CPU' if k >= gen_fx.NB else 'Blitter'))
import os
FXONLY = os.environ.get('FXONLY', '') not in ('', '0')    # (FXONLY=1 at build: only FXLAB's effects measured, 3 pages)
if FXONLY: CFG = [c for c in CFG if c['scene'] == 6]
SUBSET = False                                              # (for now: only the by-word shading - CPU, smudge, tuned smudge)
TUNED_F = (10, 14, 16, 20, 22)                              # (the by-word looks' CPU fills: 1x, 1xy, cx, cxy, rx)
if SUBSET:
    CFG = []
    for v, sc in (('Shaded cube', 1), ('Shaded torus', 2)):
        for f in TUNED_F:
            nm = gen_shade.NAMES[(f - 10) // 2]
            CFG.append(dict(scene=sc, mode=0, n=40, fill=f, view=v, a=nm + ', CPU', b=''))
            CFG.append(dict(scene=sc, mode=0, n=40, fill=f + 1, view=v, a=nm + ', smudge', b=''))
            CFG.append(dict(scene=sc, mode=0, n=40, fill=f + 1, view=v, a=nm + ', smudge tuned', b='', tuned=1))
NC = len(CFG)
def R(sync, c): return (0 if sync else 1) * NC + c        # sync first, then free
def cidx(view, **k):
    for i, c in enumerate(CFG):
        if c['view'] == view and all(c[x] == v for x, v in k.items()): return i
    raise KeyError((view, k))

# ---------------------------------------------------------------- the slots
K_FPS, K_PXS, K_PPXS, K_POLY, K_RATIO, K_BAR, K_TEXT, K_BARC = 1, 2, 3, 4, 5, 6, 7, 8
K_CNT = 9                                                  # (a CUBEBOB count: cb_results word a; 0: not run)
K_CBR = 10                                                 # (CUBEBOB bobs a second, 1 decimal: count a x frames / VBLs of its timed window x 50)
T_MACH, T_TOS, T_BLT, T_DATE, T_TIME, T_EMU, T_CB = 1, 2, 3, 4, 5, 6, 7
NPAGES = 1 if SUBSET else (3 if FXONLY else 15)
M_FPS, M_PPXS = 1, 3                                       # the metric a bar shows (the kind's number)
class Slot:
    def __init__(s, width, kind, a=0, b=0, c=0): s.width, s.kind, s.a, s.b, s.c = width, kind, a, b, c

# ---------------------------------------------------------------- the PDF
W, H = 595, 842
CW = 0.6                                                   # Courier: a character is 0.6 of the size
def esc(t): return t.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')
def col(c): return '%.3f %.3f %.3f' % c
INK, GREY, LIGHT = (0.1, 0.1, 0.12), (0.45, 0.45, 0.5), (0.93, 0.94, 0.96)
CCPU, CBLT, CSMU, CAMI = (0.55, 0.55, 0.6), (0.2, 0.42, 0.8), (0.95, 0.55, 0.12), (0.8, 0.2, 0.2)
CSYNC, CFREE = (0.62, 0.75, 0.92), (0.16, 0.36, 0.7)

class Page:
    def __init__(s): s.seg = []
    def raw(s, t): s.seg.append(t)
    def text(s, x, y, t, f='F1', size=9, c=INK):
        s.raw('BT /%s %g Tf %s rg %g %g Td (%s) Tj ET\n' % (f, size, col(c), x, y, esc(t)))
    def slot(s, x, y, sl, size=9, c=INK, right=True):
        """a slot in Courier; x = its right edge (right=True) or its left"""
        if right: x = x - sl.width * size * CW
        s.raw('BT /F3 %g Tf %s rg %.1f %g Td (' % (size, col(c), x, y)); s.seg.append(sl); s.raw(') Tj ET\n')
    def rect(s, x, y, w, h, c):
        s.raw('%s rg %g %g %g %g re f\n' % (col(c), x, y, w, h))
    def bar(s, x, y, h, c, sl):
        s.raw('%s rg %g %g ' % (col(c), x, y)); s.seg.append(sl); s.raw(' %g re f\n' % h)
    def line(s, x0, y0, x1, y1, c=GREY, w=0.5):
        s.raw('%s RG %g w %g %g m %g %g l S\n' % (col(c), w, x0, y0, x1, y1))

PAGEN = [0]
from version import VERSION
def header(p, title, sub, page):
    p.rect(0, H - 64, W, 64, (0.12, 0.16, 0.24))
    p.text(40, H - 38, 'BlitBench 2', 'F2', 24, (1, 1, 1))
    p.text(186, H - 38, title, 'F1', 16, (0.85, 0.9, 1))
    p.text(W - 40 - 5 * 4.6, H - 30, 'v' + VERSION, 'F1', 8, (0.7, 0.76, 0.86))
    p.text(40, H - 54, sub, 'F1', 8.5, (0.7, 0.76, 0.86))
    PAGEN[0] += 1; page = PAGEN[0]                          # (numbered as built: build()'s order)
    p.text(W - 40 - 6 * 8, H - 54, 'page %d of %d' % (page, NPAGES), 'F1', 8, (0.7, 0.76, 0.86))
    p.text(40, 24, '(C) 2026 Francis C Bullen  -  written by BLTBNCH2.PRG v%s on the machine itself' % VERSION, 'F1', 7.5, GREY)

def table(p, x0, y, cols, rows, size=8.5, rowh=13.5):
    """cols: (title, x, kind 'l' text left at x / 'r' slot right edge at x); rows: lists of str or Slot"""
    p.rect(x0 - 6, y - 4, W - 2 * x0 + 12, rowh + 2, (0.86, 0.89, 0.95))
    for t, x, k in cols:
        if k == 'l': p.text(x, y, t, 'F2', size)
        else: p.text(x - len(t) * size * 0.52, y, t, 'F2', size)
    y -= rowh + 2
    for i, r in enumerate(rows):
        if i % 2: p.rect(x0 - 6, y - 4, W - 2 * x0 + 12, rowh, LIGHT)
        for (t, x, k), v in zip(cols, r):
            if isinstance(v, Slot): p.slot(x, y, v, size)
            elif k == 'l': p.text(x, y, v, 'F1', size)
            else: p.text(x - len(v) * size * 0.5, y, v, 'F1', size)
        y -= rowh
    return y

BARW = 330
def page1():
    p = Page()
    header(p, 'benchmark report', 'every view, every method: synced to the VBL and free-running', 1)
    y = H - 92
    p.text(40, y, 'Machine', 'F2', 9); p.slot(85, y, Slot(9, K_TEXT, T_MACH), 9, right=False)
    p.text(160, y, 'TOS', 'F2', 9); p.slot(183, y, Slot(4, K_TEXT, T_TOS), 9, right=False)
    p.text(225, y, 'Blitter', 'F2', 9); p.slot(260, y, Slot(3, K_TEXT, T_BLT), 9, right=False)
    p.text(300, y, 'Run', 'F2', 9); p.slot(322, y, Slot(10, K_TEXT, T_DATE), 9, right=False)
    p.slot(385, y, Slot(5, K_TEXT, T_TIME), 9, right=False)
    p.text(425, y, 'On', 'F2', 9); p.slot(442, y, Slot(22, K_TEXT, T_EMU), 8, right=False)
    y -= 20
    for t in ['Each configuration runs for 4 frames to settle, then about 5 seconds is measured (the 200 Hz timer).',
              'Sync: each frame waits for the VBL before the next is drawn, as a demo would (at most 50 fps).',
              'Free: each frame is shown as soon as it is drawn and the next started straight away (it tears; it measures',
              'the drawing itself). A pixel: each line counts max(|dx|, |dy|) + 1, the erased lines as well as the drawn ones.',
              'A plane-pixel: a pixel in one bitplane; each pixel here is a write to all 4 planes, so plane-pixels = 4 x pixels -',
              'the measure of a single-plane line drawer such as the Amiga blitter\'s line mode.']:
        p.text(40, y, t, 'F1', 8.5, (0.25, 0.25, 0.3)); y -= 11.5
    y -= 14
    p.text(40, y, 'Lines: Bresenham on the CPU, blitter column patterns, smudge (de Bruijn halftone)', 'F2', 11); y -= 20
    cols = [('Method', 46, 'l'), ('Lines', 122, 'r'), ('FPS sync', 182, 'r'), ('FPS free', 236, 'r'), ('free/sync', 292, 'r'),
            ('Pixels/s', 360, 'r'), ('Plane-px/s', 440, 'r'), ('vs CPU', 500, 'r'), ('vs blitter', 556, 'r')]
    rows = []
    for n in (40, 160, 255):
        for m in range(3):
            c = cidx('Lines', mode=m, n=n); cc = cidx('Lines', mode=0, n=n); cb = cidx('Lines', mode=1, n=n)
            rows.append([METH[m], str(n), Slot(6, K_FPS, R(1, c)), Slot(6, K_FPS, R(0, c)), Slot(5, K_RATIO, R(0, c), R(1, c)),
                         Slot(7, K_PXS, R(0, c)), Slot(8, K_PPXS, R(0, c)),
                         Slot(5, K_RATIO, R(0, c), R(0, cc)) if m else '-', Slot(5, K_RATIO, R(0, c), R(0, cb)) if m == 2 else '-'])
    y = table(p, 46, y, cols, rows)
    y -= 22
    p.text(40, y, 'Plane-pixels a second, free-running', 'F2', 11)
    y -= 18
    X0 = 150
    for n in (40, 160, 255):
        p.text(40, y - 1, '%d lines' % n, 'F2', 8.5)
        for m in range(3):
            c = cidx('Lines', mode=m, n=n)
            p.text(95, y, METH[m], 'F1', 8)
            p.rect(X0, y - 1, BARW, 9, (0.95, 0.95, 0.97))
            p.bar(X0, y - 1, 9, (CCPU, CBLT, CSMU)[m], Slot(5, K_BAR, R(0, c), 1, M_PPXS))
            p.slot(W - 40, y, Slot(8, K_PPXS, R(0, c)), 8)
            y -= 12
        y -= 5
    y -= 18
    p.text(40, y, 'Compared (free-running)', 'F2', 11); y -= 16
    for n in (40, 160, 255):
        c0, c1, c2 = (cidx('Lines', mode=m, n=n) for m in range(3))
        p.text(40, y, '%d lines:' % n, 'F2', 8.5)
        p.text(95, y, 'blitter vs CPU', 'F1', 8.5); p.slot(195, y, Slot(5, K_RATIO, R(0, c1), R(0, c0)), 8.5); p.text(197, y, 'x', 'F1', 8.5)
        p.text(225, y, 'smudge vs CPU', 'F1', 8.5); p.slot(320, y, Slot(5, K_RATIO, R(0, c2), R(0, c0)), 8.5); p.text(322, y, 'x', 'F1', 8.5)
        p.text(350, y, 'smudge vs blitter', 'F1', 8.5); p.slot(458, y, Slot(5, K_RATIO, R(0, c2), R(0, c1)), 8.5); p.text(460, y, 'x', 'F1', 8.5)
        y -= 13
    return p

def page2():
    p = Page()
    header(p, 'benchmark report: 3D', 'the cube (convex: one XOR fill for all its faces), the torus and the road (faces overlap: one at a time)', 2)
    y = H - 96
    p.text(40, y, '3D: precalculated, drawn live: span, XOR or stencil fill, by the CPU or the blitter', 'F2', 11); y -= 20
    cols = [('View', 46, 'l'), ('Fill', 92, 'l'), ('Edges', 172, 'l'), ('Polygons', 268, 'r'), ('FPS sync', 330, 'r'),
            ('FPS free', 386, 'r'), ('free/sync', 446, 'r'), ('vs span CPU', 520, 'r')]
    rows = []
    for i, c in enumerate(CFG):
        if c['view'] not in ('Cube', 'Torus', 'Road') or c['fill'] >= 6: continue
        base = cidx(c['view'], fill=0, mode=c['mode']) if c['view'] == 'Cube' else cidx(c['view'], fill=0)
        rows.append([c['view'], c['a'], c['b'] if c['view'] == 'Cube' else '-', Slot(4, K_POLY, R(0, i)),
                     Slot(6, K_FPS, R(1, i)), Slot(6, K_FPS, R(0, i)), Slot(5, K_RATIO, R(0, i), R(1, i)),
                     Slot(5, K_RATIO, R(0, i), R(0, base)) if c['fill'] else '-'])
    y = table(p, 46, y, cols, rows)
    y -= 24
    p.text(40, y, 'Compared (free-running)', 'F2', 11); y -= 16
    def cmp_line(y, label, pairs):
        p.text(40, y, label, 'F2', 8.5); x = 82
        for t, a, b in pairs:
            p.text(x, y, t, 'F1', 8.5); x2 = x + 138
            p.slot(x2, y, Slot(5, K_RATIO, R(0, a), R(0, b)), 8.5); p.text(x2 + 2, y, 'x', 'F1', 8.5); x += 168
        return y - 13
    for v in ('Cube', 'Torus', 'Road'):
        k = dict(mode=0) if v == 'Cube' else {}
        f = [cidx(v, fill=i, **k) for i in range(4)]
        y = cmp_line(y, v + ':', [('span: blitter vs CPU', f[1], f[0]), ('XOR: blitter vs CPU', f[3], f[2]),
                                  ('blitter: XOR vs span', f[3], f[1])])
    y = cmp_line(y, 'Stencil:', [('cube, blitter vs CPU', cidx('Cube', fill=5, mode=0), cidx('Cube', fill=4, mode=0)),
                                 ('vs span, CPU', cidx('Cube', fill=4, mode=0), cidx('Cube', fill=0, mode=0)),
                                 ('vs span, blitter', cidx('Cube', fill=5, mode=0), cidx('Cube', fill=1, mode=0))])
    cb = [cidx('Cube', fill=1, mode=m) for m in range(3)]
    y = cmp_line(y, 'Edges:', [('cube, blitter vs CPU', cb[1], cb[0]), ('smudge vs CPU', cb[2], cb[0]), ('smudge vs blitter', cb[2], cb[1])])
    y -= 12
    for t in ['The cube is convex, so its XOR fill toggles every visible edge once (with the XOR of its two faces\' colours)',
              'and fills all 4 planes down its box in one pass. The torus and the road hide parts of themselves, so XOR has to',
              'go a polygon at a time through a 1-plane scratch buffer (fill, 4 plane blits, clear: 6 blits a polygon), while',
              'the span fill just draws far to near. Edges are the cube\'s outlines, drawn with the line method named.',
              'Stencil: each cube face a window onto its own fixed 16-colour image - the face\'s spans (as the span fill\'s)',
              'copied from the image under the end masks: the CPU two planes a long, or a blit a span with the image as source.']:
        p.text(40, y, t, 'F1', 8.5, (0.25, 0.25, 0.3)); y -= 11.5
    return p

def page3():
    p = Page()
    header(p, 'benchmark report: 3D charts', 'frames a second: synced (light) and free-running (dark); the bars scaled per view', 3)
    y = H - 96
    X0 = 175; BW = 290
    p.rect(40, y - 2, 8, 8, CSYNC); p.text(52, y - 1, 'sync', 'F1', 8.5)
    p.rect(90, y - 2, 8, 8, CFREE); p.text(102, y - 1, 'free', 'F1', 8.5)
    y -= 22
    group = {'Cube': 2, 'Torus': 3, 'Road': 4}
    for v in ('Cube', 'Torus', 'Road'):
        p.text(40, y, v, 'F2', 11); y -= 16
        for i, c in enumerate(CFG):
            if c['view'] != v or c['fill'] >= 6: continue
            p.text(40, y - 5, c['a'] + ((', ' + c['b'] + ' edges') if v == 'Cube' else ''), 'F1', 8)
            p.bar(X0, y - 1, 7, CSYNC, Slot(5, K_BAR, R(1, i), group[v], M_FPS))
            p.slot(W - 40, y - 1, Slot(6, K_FPS, R(1, i)), 7.5, (0.3, 0.4, 0.6))
            p.bar(X0, y - 9, 7, CFREE, Slot(5, K_BAR, R(0, i), group[v], M_FPS))
            p.slot(W - 40, y - 9, Slot(6, K_FPS, R(0, i)), 7.5, CFREE)
            y -= 21
        y -= 10
    return p

def page_big():
    p = Page()
    header(p, 'benchmark report: big cube, big torus', 'the same objects near full screen: the cube as tall as the 176 rows allow, the torus near the full width', 4)
    y = H - 96
    p.text(40, y, 'The same faces and fills, about 1.6 x the cube\'s pixels and 2.5 x the torus\'s', 'F2', 11); y -= 20
    cols = [('View', 46, 'l'), ('Fill', 100, 'l'), ('Edges', 180, 'l'), ('Polygons', 268, 'r'), ('FPS sync', 330, 'r'),
            ('FPS free', 386, 'r'), ('free/sync', 446, 'r'), ('vs small', 520, 'r')]
    rows = []
    for i, c in enumerate(CFG):
        if c['view'] not in ('Big cube', 'Big torus') or c['fill'] >= 6: continue
        small = cidx('Cube', fill=c['fill'], mode=c['mode']) if c['view'] == 'Big cube' else cidx('Torus', fill=c['fill'])
        rows.append([c['view'], c['a'], c['b'] if c['view'] == 'Big cube' else '-', Slot(4, K_POLY, R(0, i)),
                     Slot(6, K_FPS, R(1, i)), Slot(6, K_FPS, R(0, i)), Slot(5, K_RATIO, R(0, i), R(1, i)),
                     Slot(5, K_RATIO, R(0, i), R(0, small))])
    y = table(p, 46, y, cols, rows)
    y -= 20
    X0 = 175; BW = 290
    p.rect(40, y - 2, 8, 8, CSYNC); p.text(52, y - 1, 'sync', 'F1', 8.5)
    p.rect(90, y - 2, 8, 8, CFREE); p.text(102, y - 1, 'free', 'F1', 8.5)
    y -= 20
    group = {'Big cube': 5, 'Big torus': 6}
    for v in ('Big cube', 'Big torus'):
        p.text(40, y, v, 'F2', 11); y -= 16
        for i, c in enumerate(CFG):
            if c['view'] != v or c['fill'] >= 6: continue
            p.text(40, y - 5, c['a'] + ((', ' + c['b'] + ' edges') if v == 'Big cube' else ''), 'F1', 8)
            p.bar(X0, y - 1, 7, CSYNC, Slot(5, K_BAR, R(1, i), group[v], M_FPS))
            p.slot(W - 40, y - 1, Slot(6, K_FPS, R(1, i)), 7.5, (0.3, 0.4, 0.6))
            p.bar(X0, y - 9, 7, CFREE, Slot(5, K_BAR, R(0, i), group[v], M_FPS))
            p.slot(W - 40, y - 9, Slot(6, K_FPS, R(0, i)), 7.5, CFREE)
            y -= 21
        y -= 8
    p.text(40, y, '"vs small": the big view\'s rate over the small one\'s, the same fill and edges: what the extra pixels cost.', 'F1', 8.5, (0.25, 0.25, 0.3))
    return p

def page_live():
    p = Page()
    header(p, 'benchmark report: live 3D', 'no precalculation: the 68000 turns, projects, culls, lights and sorts every frame', 5)
    y = H - 96
    p.text(40, y, 'The same views and fills, the frames worked out live: the difference is the maths', 'F2', 11); y -= 20
    cols = [('View', 46, 'l'), ('Fill', 120, 'l'), ('Polygons', 250, 'r'), ('FPS sync', 312, 'r'),
            ('FPS free', 372, 'r'), ('precalc free', 440, 'r'), ('live / precalc', 520, 'r')]
    rows = []
    for i, c in enumerate(CFG):
        if c['view'] not in LIVE: continue
        base = c['view'][:-5]
        k = dict(fill=c['fill'], mode=c['mode']) if 'ube' in base else dict(fill=c['fill'])
        pre = cidx(base, **k)
        rows.append([c['view'], c['a'], Slot(4, K_POLY, R(0, i)), Slot(6, K_FPS, R(1, i)), Slot(6, K_FPS, R(0, i)),
                     Slot(6, K_FPS, R(0, pre)), Slot(5, K_RATIO, R(0, i), R(0, pre))])
    y = table(p, 46, y, cols, rows, size=8, rowh=11)
    y -= 16
    p.rect(40, y - 2, 8, 8, CFREE); p.text(52, y - 1, 'free-running, live (the cube\'s edges by the blitter)', 'F1', 8.5)
    y -= 16
    X0 = 175
    group = {'Cube live': 7, 'Torus live': 8, 'Big cube live': 9, 'Big torus live': 10, 'Road live': 11}
    for v in LIVE:
        p.text(40, y, v, 'F2', 9); y -= 11
        for i, c in enumerate(CFG):
            if c['view'] != v: continue
            p.text(52, y - 5, c['a'], 'F1', 7.5)
            p.bar(X0, y - 6, 7, CFREE, Slot(5, K_BAR, R(0, i), group[v], M_FPS))
            p.slot(W - 40, y - 6, Slot(6, K_FPS, R(0, i)), 7.5, CFREE)
            y -= 9.5
        y -= 8
    for t in ['Live: a sine table (1024 steps), the rotation matrix (muls), the corners turned (the cube: the matrix\'s columns',
              '+/-; the torus: 9 muls each), perspective (muls, divs), the faces seen (the cube: the normal\'s z; the torus: the',
              'sign of the projected diagonals\' cross product), lit (a dot product), the torus\'s faces sorted far to near. The road:',
              'the camera from the track (a square root, divs), the car built, 850 polygons culled by distance and facing, turned,',
              'clipped in 3D to the near plane and the 4 sides, projected, the duplicates and flat ones dropped, sorted (insertion).']:
        p.text(40, y, t, 'F1', 8, (0.25, 0.25, 0.3)); y -= 10.5
    return p

def page_pattern():
    p = Page()
    header(p, 'benchmark report: pattern fills', 'the face\'s colour through a 16 x 16 pattern fixed to the screen: the CPU, or the blitter\'s halftone RAM', 6)
    y = H - 96
    p.text(40, y, 'Pattern fills: the spans as the span fill\'s, each row\'s plane words from the pattern', 'F2', 11); y -= 20
    cols = [('View', 46, 'l'), ('Fill', 104, 'l'), ('Edges', 184, 'l'), ('Polygons', 268, 'r'), ('FPS sync', 330, 'r'),
            ('FPS free', 386, 'r'), ('free/sync', 446, 'r'), ('vs plain span', 520, 'r')]
    rows = []; views = []
    for i, c in enumerate(CFG):
        if c['fill'] < 6 or c.get('live') or c['view'] in ('Fill', 'Image', 'Shaded cube', 'Shaded torus') or c['scene'] == 6: continue
        if c['view'] not in views: views.append(c['view'])
        k = dict(mode=c['mode']) if 'ube' in c['view'] else {}
        span = cidx(c['view'], fill=c['fill'] - 6, **k)
        rows.append([c['view'], c['a'], c['b'] if 'ube' in c['view'] else '-', Slot(4, K_POLY, R(0, i)),
                     Slot(6, K_FPS, R(1, i)), Slot(6, K_FPS, R(0, i)), Slot(5, K_RATIO, R(0, i), R(1, i)),
                     Slot(5, K_RATIO, R(0, i), R(0, span))])
    y = table(p, 46, y, cols, rows, size=8, rowh=11.5)
    y -= 14
    p.rect(40, y - 2, 8, 8, CFREE); p.text(52, y - 1, 'free-running', 'F1', 8.5)
    y -= 16
    X0 = 175
    for g, v in enumerate(views):
        p.text(40, y, v, 'F2', 9); y -= 11
        for i, c in enumerate(CFG):
            if c['view'] != v or c['fill'] < 6 or c.get('live') or c['view'] in ('Image', 'Shaded cube', 'Shaded torus'): continue
            p.text(52, y - 5, c['a'] + ((', ' + c['b'] + ' edges') if 'ube' in v else ''), 'F1', 7.5)
            p.bar(X0, y - 6, 7, CFREE, Slot(5, K_BAR, R(0, i), 12 + g, M_FPS))
            p.slot(W - 40, y - 6, Slot(6, K_FPS, R(0, i)), 7.5, CFREE)
            y -= 9.5
        y -= 8
    for t in ['Pattern, CPU: each face\'s 16 rows of plane words worked out once (the pattern where the colour has the plane, else 0),',
              'then the span fill\'s code with the row\'s words: two planes a long, the ends masked. Pattern, blitter: a blit a span as',
              'the span blitter\'s (the 4 planes as 4 rows, HOP halftone, OP replace), the row\'s 4 plane words written into the halftone',
              'RAM first (3 moves); the blit runs from plane 3 back to plane 0 so the halftone line counter picks them in turn.',
              '"vs plain span": the pattern\'s rate over the plain span fill\'s, the same view, edges and CPU or blitter.']:
        p.text(40, y, t, 'F1', 8, (0.25, 0.25, 0.3)); y -= 10.5
    return p

def page_fill():
    p = Page()
    header(p, 'benchmark report: fill, flip, zoom, rotate', 'the full-screen fill with its fringe; an image flipped, zoomed and rotated', 7)
    y = H - 96
    p.text(40, y, 'The full-screen fill: a new colour every frame', 'F2', 11); y -= 20
    cols = [('Fill', 46, 'l'), ('FPS sync', 250, 'r'), ('FPS free', 320, 'r'), ('free/sync', 390, 'r'), ('vs span CPU', 470, 'r')]
    rows = []
    base = cidx('Fill', fill=0)
    for i, c in enumerate(CFG):
        if c['view'] != 'Fill': continue
        rows.append([c['a'], Slot(6, K_FPS, R(1, i)), Slot(6, K_FPS, R(0, i)), Slot(5, K_RATIO, R(0, i), R(1, i)),
                     Slot(5, K_RATIO, R(0, i), R(0, base)) if c['fill'] else '-'])
    y = table(p, 46, y, cols, rows)
    y -= 16
    p.rect(40, y - 2, 8, 8, CSYNC); p.text(52, y - 1, 'sync', 'F1', 8.5)
    p.rect(90, y - 2, 8, 8, CFREE); p.text(102, y - 1, 'free', 'F1', 8.5)
    y -= 20
    X0 = 175
    for i, c in enumerate(CFG):
        if c['view'] != 'Fill': continue
        p.text(40, y - 5, c['a'], 'F1', 8)
        p.bar(X0, y - 1, 7, CSYNC, Slot(5, K_BAR, R(1, i), 17, M_FPS))
        p.slot(W - 40, y - 1, Slot(6, K_FPS, R(1, i)), 7.5, (0.3, 0.4, 0.6))
        p.bar(X0, y - 9, 7, CFREE, Slot(5, K_BAR, R(0, i), 17, M_FPS))
        p.slot(W - 40, y - 9, Slot(6, K_FPS, R(0, i)), 7.5, CFREE)
        y -= 21
    y -= 10
    for t in ['Span: the rectangle as a polygon, a row at a time (the CPU, or a blit a row for the 4 planes). Pattern: the',
              'pattern fills\' (the colour through the 16 x 16 pattern). Block: the whole rectangle in one blit a plane - X_COUNT',
              'the groups, Y_COUNT the rows, the end masks the fringe: solid (HOP all ones, OP 15 or 0) or the pattern (HOP',
              'halftone, OP replace; the halftone line counter steps with the rows). No source is read; the screen only in the',
              'masked end words: the middle of each row is written and nothing else - the STE blitter\'s best case.']:
        p.text(40, y, t, 'F1', 8.5, (0.25, 0.25, 0.3)); y -= 11.5
    y -= 14
    p.text(40, y, 'Flip, zoom 2x, rotate 90, shrink 1/2, light: the CPU against the blitter\'s smudge', 'F2', 11); y -= 18
    for i, c in enumerate(CFG):
        if c['view'] != 'Image': continue
        p.text(40, y - 5, c['a'], 'F1', 8)
        p.bar(X0, y - 1, 7, CSYNC, Slot(5, K_BAR, R(1, i), 18, M_FPS))
        p.slot(W - 40, y - 1, Slot(6, K_FPS, R(1, i)), 7.5, (0.3, 0.4, 0.6))
        p.bar(X0, y - 9, 7, CFREE, Slot(5, K_BAR, R(0, i), 18, M_FPS))
        p.slot(W - 40, y - 9, Slot(6, K_FPS, R(0, i)), 7.5, CFREE)
        y -= 21
    y -= 6
    for t in ['Smudge: HOP halftone, the halftone line the skewed source word\'s low 4 bits - a 16-word table lookup of 4 source',
              'pixels for every destination word. Flip (192 x 168): 4 passes a plane, a nibble each, right to left. Zoom (96 x 84',
              'to 192 x 168): 2 nibbles to each byte, the even and odd words, every row twice. Rotate (128 x 128): one bit a word a',
              'pass - 256 passes a plane. Shrink (192 x 168 to 96 x 84, every other pixel): 2 pixels of a nibble a pass, 8 passes.',
              'Light (192 x 128, dithered, 16 levels): the level map\'s words the source, the 16 dither patterns the halftone RAM:',
              '16 blits (4 planes, 4 row phases of the 4x4 dither). The CPU: byte tables (flip, zoom, shrink), bits shifted (rotate), a level',
              'and its pattern a word (light).']:
        p.text(40, y, t, 'F1', 8.5, (0.25, 0.25, 0.3)); y -= 11.5
    return p

def page_tuned():
    p = Page()
    header(p, 'benchmark report: smudge shading, tuned', 'the by-word looks: the CPU, the smudge, the tuned smudge (no level words: the source steps through a table)', 1)
    y = H - 96
    p.text(40, y, 'Machine', 'F2', 8.5); p.slot(90, y, Slot(20, K_TEXT, T_MACH), 8.5, right=False)
    p.text(230, y, 'On', 'F2', 8.5); p.slot(250, y, Slot(22, K_TEXT, T_EMU), 8.5, right=False); y -= 18
    def ix(v, f, t=0):
        for i, c in enumerate(CFG):
            if c['view'] == v and c['fill'] == f and c.get('tuned', 0) == t: return i
    cols = [('Look (free-running fps)', 46, 'l'), ('CPU', 220, 'r'), ('smudge', 270, 'r'), ('tuned', 320, 'r'), ('smu/CPU', 380, 'r'),
            ('tuned/CPU', 440, 'r'), ('tuned/smu', 500, 'r'), ('sync tuned', 556, 'r')]
    for v in ('Shaded cube', 'Shaded torus'):
        p.text(40, y, v, 'F2', 10); y -= 14
        rows = []
        for f in TUNED_F:
            a, b, t = ix(v, f), ix(v, f + 1), ix(v, f + 1, 1)
            rows.append([gen_shade.NAMES[(f - 10) // 2].replace('Shading, ', ''), Slot(6, K_FPS, R(0, a)), Slot(6, K_FPS, R(0, b)),
                         Slot(6, K_FPS, R(0, t)), Slot(5, K_RATIO, R(0, b), R(0, a)), Slot(5, K_RATIO, R(0, t), R(0, a)),
                         Slot(5, K_RATIO, R(0, t), R(0, b)), Slot(6, K_FPS, R(1, t))])
        y = table(p, 46, y, cols, rows, size=8, rowh=12)
        y -= 16
    for t in ['Smudge: each row\'s level words worked out (a word each 16 pixels), then a blit a row (a plane, a row phase - the',
              'colour look: planes 0 and 1 each, the level words worked out again for plane 1). Tuned: no level words at all - the',
              'level is linear along a row, so the source steps through a table of levels (a word each) with SRC_XINC twice the',
              'step a group (stepping back: FXSR). One tight pass over the rows (the slope by a reciprocal table, no calls) leaves a',
              'descriptor a row (SRC, DST, 3 end masks, X_COUNT, SRC_XINC, CTRL+SKEW) by row phase; then 9 moves a blit. Rows under',
              '16 pixels: their middle\'s level, flat.']:
        p.text(40, y, t, 'F1', 8, (0.25, 0.25, 0.3)); y -= 10.5
    return p

def page_shade():
    p = Page()
    header(p, 'benchmark report: smudge shading', 'a light level at each corner, dithered: a level a word (smudge on the STE) or a row (a pattern)', 8)
    y = H - 88
    def ix(v, f, t=0):
        for i, c in enumerate(CFG):
            if c['view'] == v and c['fill'] == f and c.get('tuned', 0) == t: return i
    order = [(f, int(f in SH_HYB)) for f in range(10, 26)]
    cols = [('Fill', 46, 'l'), ('Cube sync', 300, 'r'), ('Cube free', 350, 'r'), ('Torus sync', 420, 'r'), ('Torus free', 470, 'r'),
            ('vs CPU', 548, 'r')]
    rows = []
    for f, t in order:
        i, j = ix('Shaded cube', f, t), ix('Shaded torus', f, t)
        rows.append([CFG[i]['a'], Slot(6, K_FPS, R(1, i)), Slot(6, K_FPS, R(0, i)), Slot(6, K_FPS, R(1, j)), Slot(6, K_FPS, R(0, j)),
                     Slot(5, K_RATIO, R(0, i), R(0, ix('Shaded cube', f - 1))) if f % 2 else '-'])
    y = table(p, 46, y, cols, rows, size=7.5, rowh=10.5)
    y -= 8
    p.rect(40, y - 2, 8, 8, CFREE); p.text(52, y - 1, 'free-running', 'F1', 8); y -= 12
    X0 = 200
    for g, v in enumerate(('Shaded cube', 'Shaded torus')):
        p.text(40, y, v, 'F2', 8.5); y -= 9
        for f, t in order:
            i = ix(v, f, t)
            p.text(52, y - 4, CFG[i]['a'], 'F1', 6.5)
            p.bar(X0, y - 5, 5, CFREE, Slot(5, K_BAR, R(0, i), 19 + g, M_FPS))
            p.slot(W - 40, y - 5, Slot(6, K_FPS, R(0, i)), 6.5, CFREE)
            y -= 7
        y -= 5
    for t in ['A corner\'s light level stepped down the edges and along the rows. By word, the CPU / blitter hybrid: the CPU sets each',
              'row up from tables (a muls or two, no level words), the blitter draws it in smudge mode - the source stepping through a',
              'table of levels by SRC_XINC (the slope), the level the source word\'s low nibble, the halftone RAM the dither\'s patterns;',
              'the blits from descriptors, 9 moves each. By row: the row\'s words as a pattern span (the halftone lines). Word x row: AND a',
              'light from above in the end masks. vs CPU: the cube\'s free-running rate over the same look\'s CPU fill.']:
        p.text(40, y, t, 'F1', 7, (0.25, 0.25, 0.3)); y -= 8.5
    return p

def page_fx(r, pg):
    """the effects, without (r 0) or with the rasters: the blitter against the CPU (the same steps, a software blitter)"""
    p = Page()
    header(p, 'benchmark report: effects' + (', with rasters' if r else ''),
           'smudge wireframes, blitter fire, complex stencil mapping: the blitter and the CPU' + (' - colours 1-15 every 2 lines' if r else ''), pg)
    y = H - 88
    NB = gen_fx.NB
    def ix(k, cpu): return cidx('Effects, rasters' if r else 'Effects', fill=k + cpu * NB + r * gen_fx.NBF)
    cols = [('Effect', 46, 'l'), ('Blitter sync', 262, 'r'), ('Blitter free', 316, 'r'), ('CPU sync', 364, 'r'), ('CPU free', 410, 'r'),
            ('blitter/CPU', 464, 'r')] + ([('blt ras', 510, 'r'), ('CPU ras', 556, 'r')] if r else [])
    rows = []
    for k in range(NB):
        b, c = ix(k, 0), ix(k, 1)
        row = [gen_fx.SHORT[k], Slot(6, K_FPS, R(1, b)), Slot(6, K_FPS, R(0, b)), Slot(6, K_FPS, R(1, c)), Slot(6, K_FPS, R(0, c)),
               Slot(5, K_RATIO, R(0, b), R(0, c))]
        if r:                                               # the rasters' cost: each one's free rate with them over without
            row.append(Slot(5, K_RATIO, R(0, b), R(0, cidx('Effects', fill=k))))
            row.append(Slot(5, K_RATIO, R(0, c), R(0, cidx('Effects', fill=k + NB))))
        rows.append(row)
    y = table(p, 46, y, cols, rows, size=7.5, rowh=10.5)
    y -= 8
    p.rect(40, y - 2, 8, 8, CFREE); p.text(52, y - 1, 'blitter, free-running', 'F1', 8)
    p.rect(160, y - 2, 8, 8, CSYNC); p.text(172, y - 1, 'CPU, free-running', 'F1', 8); y -= 14
    X0 = 160
    for k in range(NB):
        b, c = ix(k, 0), ix(k, 1)
        p.text(40, y - 5, gen_fx.SHORT[k], 'F1', 6.5)
        p.bar(X0, y - 1, 5, CFREE, Slot(5, K_BAR, R(0, b), 21 + r, M_FPS))
        p.slot(W - 40, y - 1, Slot(6, K_FPS, R(0, b)), 6.5, CFREE)
        p.bar(X0, y - 7, 5, CSYNC, Slot(5, K_BAR, R(0, c), 21 + r, M_FPS))
        p.slot(W - 40, y - 7, Slot(6, K_FPS, R(0, c)), 6.5, (0.3, 0.4, 0.6))
        y -= 15
    y -= 4
    t = ['Wire: BlitBench 2\'s smudge lines with brushes 1-3 pixels wide, plane trails, palette fades; the knot, rings and spiked ball',
         'turned live by the 68000. Fire: 16 levels as 4 bitmaps, averaged by full adders (XOR, AND, OR over the whole fire);',
         'fuelled at the bottom or by a wireframe cube (and in blue: water). Stencil: complex stencil mapping - each face of a',
         'cube, torus or frustum shows the last frame at half size, mapped onto it a row at a time (filled, see-through, halftone,',
         'inside out, rails, XOR, NOT source). CPU: 68000 code written for each - the lines a pixel a row (the brush looked up,',
         'all planes in one pass), the fire\'s adders in registers in one pass, each face row\'s planes shifted through a register,',
         'movem clears: the same pixels as the blitter\'s (checked frame by frame), so the comparison is the time.']
    if r: t += ['Rasters: Timer B sets colours 1-15 every 2 lines, only over the rows the effect\'s object can reach. Blitter versions: fired a line early, the blitter halted (BUSY',
                'cleared, put back after), a wait on Timer B\'s own count for the line end - steady, at a cost. CPU versions: nothing',
                'else holds the bus, so fired at the line end, the colours written at once. blt ras / CPU ras: the free rate with the',
                'rasters over without - what they cost each (1.00: nothing).']
    t += ['Between configurations FXLAB\'s tile rotation with a Bayer dissolve wipes the screen (with a blitter): not timed.']
    for l in t: p.text(40, y, l, 'F1', 7, (0.25, 0.25, 0.3)); y -= 8.5
    assert y > 30, y
    return p

def page_fxm(pg, full=False):
    p = Page()
    if full:                                                # (the full report: page 11 has the method; this, the conclusions)
        header(p, 'benchmark report: conclusions', 'what the figures show', pg)
        y = H - 82
        return _concl(p, y)
    header(p, 'benchmark report: method', 'how the figures were taken', pg)
    y = H - 92
    p.text(40, y, 'Run on:', 'F2', 8.5); p.slot(80, y, Slot(22, K_TEXT, T_EMU), 8.5, right=False)
    p.text(230, y, '(an emulator says so through NatFeats; "hardware" means none answered)', 'F1', 8, GREY); y -= 18
    for l in ['Every figure comes from BLTBNCH2.PRG itself, timed by the VBLs (a long HOG blit loses 200 Hz ticks, never a VBL). Each of the',
              '%d configurations (18 effects x blitter / CPU x without / with the rasters) is run twice - synced to the VBL, then' % NC,
              'free-running: each effect started from its first frame, 4 frames to settle, then 1000 ticks (5 s) measured.',
              'Sync waits for the VBL after each frame (at most 50 fps); free starts the next frame at once, so it measures the work.',
              'A frame more or less in 5 s moves a figure by 1/250; at low rates that step is coarser (at 5 fps, 1 frame in 25).',
              'The page before each configuration and the transition between them are not timed. The blitter never runs in HOG',
              'mode here (each blit restarted at every bus turn), so Timer B gets in; the CPU versions run on an ST without a blitter.',
              'A ratio is the first figure\'s free-running rate over the second\'s: above 1.00 the first is faster.',
              'This report measures only FXLAB\'s effects (built with FXONLY=1); the full report (lines, fills, 3D, images,',
              'shading and these effects) is the same program built without it.']:
        p.text(40, y, l, 'F1', 8.5, (0.2, 0.2, 0.26)); y -= 11.5
    return _concl(p, y - 10)

def _concl(p, y):
    p.text(40, y, 'Conclusions', 'F2', 11); y -= 16
    for l in ['Rasters cost the blitter more than the CPU on the ST (the effects with rasters: blt ras against CPU ras). To keep the colours in the',
              'border while the blitter runs, Timer B must halt it and wait for the line end, every 2 lines; the CPU versions only',
              'take the interrupt. The Amiga\'s copper changes the colours from its own list by DMA - no interrupt, no blitter halted,',
              'no wait: a few bus cycles taken from the blitter, so rasters there cost almost nothing.',
              '',
              'How many tests each machine wins is only part of the story. A program uses its machine\'s fastest method for each',
              'job - the Amiga would never use a slower method where its blitter fill or line draw is faster, nor the STE - so',
              'the real measure is the fastest Amiga method against the fastest STE method, test by test (compare.py: best',
              'against best).']:
        p.text(40, y, l, 'F1', 8.5, (0.2, 0.2, 0.26)); y -= 11.5
    assert y > 40, y
    return p

def page4():
    p = Page()
    header(p, 'benchmark report: method and summary', 'how the figures were taken, what they show, and how far to trust them', 11)
    y = H - 92
    def para(lines, y, size=8.5, c=(0.2, 0.2, 0.26)):
        for t in lines: p.text(40, y, t, 'F1', size, c); y -= 11.5
        return y - 6
    p.text(40, y, 'Method', 'F2', 11); y -= 16
    p.text(40, y, 'Run on:', 'F2', 8.5); p.slot(80, y, Slot(22, K_TEXT, T_EMU), 8.5, right=False)
    p.text(230, y, '(an emulator says so through NatFeats; "hardware" means none answered)', 'F1', 8, GREY); y -= 15
    y = para([
        'Every figure comes from BLTBNCH2.PRG itself, timed by the VBLs (a long HOG blit loses 200 Hz ticks, never a VBL). Each of the',
        '%d configurations (method x lines, fill x edges, view) is run twice - synced to the VBL, then free-running - in a fixed order:' % NC,
        'the motion and the 3D frames restarted from the same point each time, so every method draws exactly the same lines and',
        'polygons; 4 frames to settle, then 1000 ticks (5 s) measured. Frames, pixels and polygons are counted over those ticks.',
        'Pixels: each line counts max(|dx|, |dy|) + 1, the lines erased (redrawn in colour 0) as well as those drawn, since both are',
        'the work. Plane-pixels = 4 x pixels: every pixel is written to all 4 bitplanes - the unit of a 1-plane line drawer.',
        'Sync waits for the VBL after each frame (at most 50 fps); free starts the next frame at once, so it measures the drawing.',
        'The status text is not drawn while measuring: only the drawing is timed (as BlitBench 2 on the Amiga, for the comparison).',
        'The VBL and timer interrupts run throughout, as in any program. A frame more or less in 5 s moves a figure by 1/250',
        '(about 0.4%); at low frame rates that step is coarser (at 5 fps, 1 frame in 7). The blitter runs in HOG mode for line',
        'blocks (at most 32 rows), so the CPU waits on it there; Hatari models the blitter\'s bus timing, a real STE confirms it.'], y)
    p.text(40, y, 'The three line methods', 'F2', 11); y -= 16
    y = para([
        'CPU: Bresenham in 68000 code, a routine per colour and octant; steep lines write a pixel a row to 4 planes, shallow',
        'lines gather a word\'s run in a register and write it once. Blitter: precomputed column patterns blitted in blocks of up',
        'to 32 rows (steep) or one 16-pixel word column (shallow), one blit per plane, the 68000 only stepping block to block.',
        'Smudge: steep lines with the halftone RAM holding the 16 one-pixel masks (a de Bruijn order); in smudge mode the low',
        '4 bits of each source word pick the mask, so one source word a row places the pixel: 3 bus accesses a row instead of 4.'], y)
    p.text(40, y, 'Summary (free-running unless stated)', 'F2', 11); y -= 16
    for n in (40, 160, 255):
        c0, c1, c2 = (cidx('Lines', mode=m, n=n) for m in range(3))
        p.text(40, y, '%d lines:' % n, 'F2', 8.5)
        p.text(92, y, 'fps CPU', 'F1', 8.5); p.slot(160, y, Slot(6, K_FPS, R(0, c0)), 8.5)
        p.text(172, y, 'blitter', 'F1', 8.5); p.slot(232, y, Slot(6, K_FPS, R(0, c1)), 8.5)
        p.text(244, y, 'smudge', 'F1', 8.5); p.slot(302, y, Slot(6, K_FPS, R(0, c2)), 8.5)
        p.text(318, y, 'blitter/CPU', 'F1', 8.5); p.slot(400, y, Slot(5, K_RATIO, R(0, c1), R(0, c0)), 8.5)
        p.text(412, y, 'smudge/CPU', 'F1', 8.5); p.slot(492, y, Slot(5, K_RATIO, R(0, c2), R(0, c0)), 8.5)
        y -= 13
    c0, c1, c2 = (cidx('Lines', mode=m, n=255) for m in range(3))
    p.text(40, y, 'Synced, 255 lines: fps CPU', 'F1', 8.5); p.slot(190, y, Slot(6, K_FPS, R(1, c0)), 8.5)
    p.text(200, y, 'blitter', 'F1', 8.5); p.slot(258, y, Slot(6, K_FPS, R(1, c1)), 8.5)
    p.text(268, y, 'smudge', 'F1', 8.5); p.slot(324, y, Slot(6, K_FPS, R(1, c2)), 8.5)
    p.text(334, y, '(of 50)', 'F1', 8.5, GREY); y -= 13
    for v in ('Cube', 'Torus', 'Road'):
        k = dict(mode=0) if v == 'Cube' else {}
        f = [cidx(v, fill=i, **k) for i in range(4)]
        p.text(40, y, v + ':', 'F2', 8.5)
        p.text(92, y, 'best blitter fill vs span CPU: span', 'F1', 8.5); p.slot(282, y, Slot(5, K_RATIO, R(0, f[1]), R(0, f[0])), 8.5)
        p.text(296, y, 'XOR', 'F1', 8.5); p.slot(350, y, Slot(5, K_RATIO, R(0, f[3]), R(0, f[0])), 8.5)
        p.text(362, y, 'XOR CPU vs span CPU', 'F1', 8.5); p.slot(492, y, Slot(5, K_RATIO, R(0, f[2]), R(0, f[0])), 8.5)
        y -= 13
    y -= 8
    p.text(40, y, 'Reading the figures', 'F2', 11); y -= 16
    y = para([
        'A ratio is the first method\'s free-running frame rate over the second\'s: above 1.00 the first is faster.',
        'Few lines: each line\'s fixed cost dominates - for the blitter its register set-up, for the CPU the routine\'s entry -',
        'so the ratios there show the set-up cost; many lines: the per-pixel cost, where the blitter\'s and smudge\'s savings show.',
        'Smudge only changes steep lines (shallow ones use the blitter mode\'s), so its gain over the blitter is bounded by their share.',
        'Synced figures cap at 50 fps: a method that reaches it is not slower than one that is cut off there - compare free-running.',
        'The 3D views add the CPU\'s per-polygon work (edges, tables) that no filler removes, so their ratios are smaller than the',
        'fills\' own. Plane-pixels make the line rates comparable with 1-plane drawers such as the Amiga blitter\'s line mode.'], y)
    return p

# ---------------------------------------------------------------- CUBEBOB (FXLAB/cubebob, run first): its counts
import cubebob
def _cb_machine(p, y):
    p.text(40, y, 'Machine', 'F2', 9); p.slot(85, y, Slot(9, K_TEXT, T_MACH), 9, right=False)
    p.text(160, y, 'TOS', 'F2', 9); p.slot(183, y, Slot(4, K_TEXT, T_TOS), 9, right=False)
    p.text(225, y, 'Blitter', 'F2', 9); p.slot(260, y, Slot(3, K_TEXT, T_BLT), 9, right=False)
    p.text(300, y, 'Run', 'F2', 9); p.slot(322, y, Slot(10, K_TEXT, T_DATE), 9, right=False)
    p.slot(385, y, Slot(5, K_TEXT, T_TIME), 9, right=False)
    p.text(425, y, 'On', 'F2', 9); p.slot(442, y, Slot(22, K_TEXT, T_EMU), 8, right=False)
    return y - 20

def _cb_name(fx, k):
    return (cubebob.SMALL[fx] + ', 64 x 70 masked') if k == 'sm' else '%s: %s' % ({24: 'Cube', 30: 'Frustum', 29: 'Torus'}[fx], cubebob.PASS[k].split(' (')[0])

def page_cubebob(pg, rate=True):
    """CUBEBOB, every screen, a stage each (1 .. 10 VBLs): its bobs a second (rate), or the bobs on screen (the counts)"""
    C = cubebob.data(); N = C.NST
    p = Page()
    if rate:
        header(p, 'benchmark report: CUBEBOB', 'bobs drawn a second, timed over 2 s at each stage: a frame in 1 .. %d VBLs' % N, pg)
        y = _cb_machine(p, H - 92)
        intro = ['The first tests run. Each screen adds a bob every frame while a frame takes at most 1 VBL (50 Hz), then holds that',
                 'count for 100 VBLs (2 s), counting the frames drawn; then on to 2 VBLs, 3 ... up to %d (5 Hz). The figures: bobs drawn a' % N,
                 'second in each 2 s window (bobs on screen x frames / VBLs x 50) - the more, the faster. Only the drawing is measured.']
    else:
        header(p, 'benchmark report: CUBEBOB counts', 'the bobs on screen at each stage: a frame in 1 .. %d VBLs' % N, pg)
        y = H - 92
        intro = ['The whole bobs on screen as each stage was held (its timed window): the rates on page 1 come from these and the',
                 'frames each window counted. Every frame and path is precalculated; the A500 draws the same frames (BLTBNCHC).']
    for t in intro: p.text(40, y, t, 'F1', 8.5, (0.2, 0.2, 0.26)); y -= 11.5
    y -= 22
    x0 = 232; dx = 30
    p.rect(34, y - 4, W - 68, 26, (0.86, 0.89, 0.95))
    p.text(40, y + 8, 'Screen', 'F2', 8.5)
    p.text(x0 - 20, y + 8, ('Bobs a second' if rate else 'Bobs on screen') + ' while a frame takes this many VBLs (Hz)', 'F2', 8.5)
    for m in range(N):
        p.text(x0 + dx * m + 4, y - 2, '%d' % (m + 1), 'F2', 8); p.text(x0 + dx * m + 12, y - 2, '(%s)' % C.HZ[m], 'F1', 6, GREY)
    y -= 15
    for i, (fx, k) in enumerate(C.SCREENS):
        if i % 2: p.rect(34, y - 3, W - 68, 11.5, LIGHT)
        if i == 4: p.line(34, y + 9, W - 34, y + 9, GREY, 0.6)
        p.text(40, y, _cb_name(fx, k), 'F1', 8)
        for m in range(N):
            p.slot(x0 + dx * m + 24, y, Slot(7, K_CBR, N * i + m) if rate else Slot(3, K_CNT, N * i + m), 7 if rate else 8)
        y -= 11.5
    y -= 8
    for t in ['Spans: each row as runs of solid words, the ends cut by the endmasks - no mask read, no screen read inside a run.',
              'Masked: the classic cookie-cut (mask and 4 planes read, the screen read and written, every word) - the same frames.',
              'Ghost: ORed through a halftone. Wobble: rows shifted by a sine. XOR: glass. Reflection: upside down below, halftoned.',
              'Iris: clipped to a moving circle. Shimmer: a moving halftone. Sheen, relight: STE smudge mode (A500: its extra channels).',
              "-: not run (no blitter, or skipped). The A500's figures: BLTBNCHC.TXT; compare.py sets them side by side."]:
        p.text(40, y, t, 'F1', 7.5, (0.2, 0.2, 0.26)); y -= 10
    if rate: p.slot(40, y - 2, Slot(CBW, K_TEXT, T_CB), 8, right=False)       # (why CUBEBOB did not run, if it did not)
    assert y > 36, y
    return p

CBMSG = ['', 'CUBEBOB was not run: no blitter.',
         'CUBEBOB was not run: its files (CUBE.PK and the others, from BB2DATA.TOS) were not beside BLTBNCH2.PRG.',
         'CUBEBOB was not run: not enough memory.']
CBW = max(len(m) for m in CBMSG)

def page_cubebob_bars(pg):
    """CUBEBOB as bars: every screen's bobs a second at 1 VBL (light) and at 10 VBLs (dark), one scale"""
    C = cubebob.data(); N = C.NST
    p = Page()
    header(p, 'benchmark report: CUBEBOB charts', 'bobs drawn a second: a frame in 1 VBL (light) and in %d VBLs (dark), all screens on one scale' % N, pg)
    y = H - 92
    X0 = 210
    for i, (fx, k) in enumerate(C.SCREENS):
        if i == 4: y -= 6
        p.text(40, y, _cb_name(fx, k), 'F1', 7.5)
        p.bar(X0, y + 3, 5, CSYNC, Slot(5, K_BAR, N * i, 23, K_CBR))
        p.bar(X0, y - 2, 5, CFREE, Slot(5, K_BAR, N * i + N - 1, 23, K_CBR))
        p.slot(W - 34, y - 2, Slot(7, K_CBR, N * i + N - 1), 7.5, CFREE)
        y -= 19.5
    assert y > 36, y
    return p

def build():
    PAGEN[0] = 0
    pages = [page_tuned()] if SUBSET else [page_fx(0, 1), page_fx(1, 2), page_fxm(3)] if FXONLY else [page_cubebob(1), page_cubebob_bars(2), page_cubebob(3, rate=False), page1(), page2(), page3(), page_big(), page_live(), page_pattern(), page_fill(), page_shade(), page_fx(0, 10), page_fx(1, 11), page4(), page_fxm(13, full=True)]
    N = len(pages)
    out = bytearray(); slots = []; offs = {}
    def emit(t): out.extend(t.encode('latin-1') if isinstance(t, str) else t)
    emit('%PDF-1.4\n%\xe2\xe3\xcf\xd3\n')
    def obj(n, body):
        offs[n] = len(out); emit('%d 0 obj\n' % n); emit(body); emit('\nendobj\n')
    F0, C0 = 3 + N, 6 + N                                  # (the fonts' objects, the contents')
    obj(1, '<< /Type /Catalog /Pages 2 0 R >>')
    obj(2, '<< /Type /Pages /Kids [%s] /Count %d >>' % (' '.join('%d 0 R' % (3 + k) for k in range(N)), N))
    for k in range(N):
        obj(3 + k, '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Resources << /Font << /F1 %d 0 R /F2 %d 0 R '
                   '/F3 %d 0 R >> >> /Contents %d 0 R >>' % (W, H, F0, F0 + 1, F0 + 2, C0 + k))
    for n, f in ((F0, 'Helvetica'), (F0 + 1, 'Helvetica-Bold'), (F0 + 2, 'Courier')):
        obj(n, '<< /Type /Font /Subtype /Type1 /BaseFont /%s /Encoding /WinAnsiEncoding >>' % f)
    for k, p in enumerate(pages):
        body = bytearray(); here = []
        for sg in p.seg:
            if isinstance(sg, Slot): here.append((len(body), sg)); body.extend(b' ' * sg.width)
            else: body.extend(sg.encode('latin-1'))
        offs[C0 + k] = len(out)
        emit('%d 0 obj\n<< /Length %d >>\nstream\n' % (C0 + k, len(body)))
        start = len(out); emit(bytes(body)); emit('\nendstream\nendobj\n')
        for o, sg in here: slots.append((start + o, sg))
    x = len(out)
    NO = C0 + N
    emit('xref\n0 %d\n0000000000 65535 f \n' % NO)
    for n in range(1, NO): emit('%010d 00000 n \n' % offs[n])
    emit('trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n' % (NO, x))
    return bytes(out), slots

# ---------------------------------------------------------------- the 68000 side
BTICKS, BWARM = 1000, 4
PROG = 'REPORT: RUN 00 OF 00, SYNC ON   ESC STOPS'[:40]
PROG = 'REPORT RUN 000 OF %03d SYNC ON  ESC STOPS' % (2 * NC)
assert len(PROG) == 40
P_RUN, P_SYNC = PROG.index('RUN ') + 7, PROG.index('SYNC ') + 5

def report_asm():
    return ''';;; ---- R: the benchmark. Every configuration (benchtab: screen, method, lines, fill, sync), synced to the VBL
;;;      then free-running; after %d frames to settle, %d ticks (200 Hz) measured: ticks, frames, pixels, polygons
bench_start:
	tst.w	bench
	bne	.r
	move.w	scene,bsave			; (put back afterwards)
	move.w	mode,bsave+2
	move.w	nlines,bsave+4
	move.w	fill,bsave+6
	move.w	nosync,bsave+8
	move.w	#1,bench
	clr.w	bcfg
	move.l	_frclock.w,d0			; the VBL in 200 Hz ticks: 100 VBLs timed now, nothing else running
.c0:	cmp.l	_frclock.w,d0
	beq.s	.c0
	move.l	_hz_200.w,d1
	move.l	_frclock.w,d0
	add.l	#100,d0
.c1:	cmp.l	_frclock.w,d0
	bhi.s	.c1
	move.l	_hz_200.w,d2
	sub.l	d1,d2
	move.w	d2,tpv				; (ticks a 100 VBLs: 400 at 50 Hz)
	lea	results,a0			; no results yet
	move.w	#%d*4-1,d0
.c:	clr.l	(a0)+
	dbra	d0,.c
	tst.b	hasblt			; CUBEBOB first (its .PK files beside the program; a blitter needed)
	beq.s	.nb
	jsr	fx_leave			; (no FXLAB rasters meanwhile)
	jsr	cb_start
	bsr	clear_both
.nb:	bsr	bench_set
.r:	rts

;;; the configuration bcfg: set it up (skipped without a blitter if it needs one)
bench_set:
.again:	move.w	bcfg,d0
	cmp.w	#%d,d0
	bhs	bench_done
	mulu	#10,d0
	lea	benchtab,a0
	add.w	d0,a0
	move.w	(a0)+,d1			; screen
	move.w	(a0)+,d2			; method
	move.w	(a0)+,d3			; lines
	move.w	(a0)+,d4			; fill
	move.w	(a0)+,d5			; free-running
	tst.b	hasblt
	bne.s	.ok
	tst.w	d2
	bne.s	.skip
	cmp.w	#6,d1				; (FXLAB's effects: the CPU's versions run)
	beq.s	.ok
	btst	#0,d4
	bne.s	.skip
	move.w	d4,d6
	and.w	#$ff,d6
	cmp.w	#10,d6				; (the block fills, 8 / 9: the blitter's)
	bhs.s	.ok
	cmp.w	#8,d6
	blo.s	.ok
.skip:	addq.w	#1,bcfg
	bra.s	.again
.ok:	move.w	d1,scene
	move.w	d2,mode
	move.w	d3,nlines
	move.w	d4,d6
	lsr.w	#8,d6
	move.w	d6,d7
	and.w	#1,d6
	move.w	d6,big				; (the fill's high byte: big 1, live 2)
	lsr.w	#1,d7
	move.w	d7,d6
	lsr.w	#1,d6
	move.w	d6,tuned			; (4: the tuned smudge)
	and.w	#1,d7
	move.w	d7,live
	and.w	#$ff,d4
	move.w	d4,fill
	move.w	d5,nosync
	clr.w	cubef				; every configuration: the same frames
	clr.w	torf
	clr.w	roadf
	clr.w	tick				; and the same lines: the motion from its start, the history refilled
	move.w	#MAXN-1,d7
.fill:	move.w	d7,-(sp)
	bsr	step_motion
	move.w	(sp)+,d7
	dbra	d7,.fill
	jsr	fx_transit			; FXLAB's tile rotation (untimed; with a blitter)
	jsr	fx_leave			; (the effect set up again after the page)
	bsr	blt_init
	bsr	clear_both
	move.w	#BWARM,bwarm
	tst.w	nosync				; the synced pass: each configuration's page first (gen_pages), untimed
	bne.s	.ni
	move.w	bcfg,showi
	move.l	#benchpg,showtb
	move.w	#400,showst
	bsr	show_page
.ni:	rts

;;; after each frame
bench_step:
	tst.w	showin				; (a page up: no measuring until it is done)
	beq.s	.go
	move.l	_frclock.w,d0
	sub.l	showt0,d0
	cmp.l	#%d,d0
	blo.s	.r0
	clr.w	showin
	bsr	clear_both
.r0:	rts
.go:	tst.w	bwarm
	beq.s	.meas
	subq.w	#1,bwarm
	bne.s	.r
	move.l	_frclock.w,bt0			; settled: measure from here (by the VBLs: see bench_start)
	move.l	frames,bf0
	move.l	pxall,bp0
	clr.l	bpol
.r:	rts
.meas:	moveq	#0,d0
	move.w	objn,d0
	add.l	d0,bpol				; (the polygons drawn: the 3D views)
	move.l	_frclock.w,d0			; the VBLs so far, in 200 Hz ticks
	sub.l	bt0,d0
	mulu	tpv,d0
	divu	#100,d0
	and.l	#$ffff,d0
	cmp.l	#BTICKS,d0
	blo.s	.r
	move.w	bcfg,d1				; the result: ticks, frames, pixels, polygons
	lsl.w	#4,d1
	lea	results,a0
	add.w	d1,a0
	move.l	d0,(a0)+
	move.l	frames,d0
	sub.l	bf0,d0
	move.l	d0,(a0)+
	move.l	pxall,d0
	sub.l	bp0,d0
	move.l	d0,(a0)+
	move.l	bpol,(a0)
	addq.w	#1,bcfg
	bra	bench_set

;;; all measured: the report written, the settings put back
bench_done:
	bsr	write_report
	move.w	d0,bmsg				; (0: written, else the GEMDOS error)
	move.w	#$a0fe,d7			; HOOK: the report written (run.sh report quits Hatari here)
	move.w	#1,quit				; and BlitBench 2 ends
	move.w	#150,bmsgt
bench_stop:
	clr.w	bench
	move.w	bsave,scene
	move.w	bsave+2,mode
	move.w	bsave+4,nlines
	move.w	bsave+6,fill
	move.w	bsave+8,nosync
	clr.w	big
	clr.w	live
	jsr	fx_leave
	bsr	blt_init
	bra	clear_both

;;; the progress (or the outcome) over the status's second row
bench_show:
	tst.w	bench
	beq.s	.msg
	move.w	bcfg,d0
	addq.w	#1,d0
	lea	btxt+%d,a0
	moveq	#3,d1
	bsr	putnum
	lea	btxt+%d,a0
	move.b	#'O',(a0)+
	move.b	#'N',(a0)+
	move.b	#' ',(a0)
	tst.w	nosync
	beq.s	.s
	lea	btxt+%d,a0
	move.b	#'O',(a0)+
	move.b	#'F',(a0)+
	move.b	#'F',(a0)
.s:	lea	btxt,a3
	bra.s	.draw
.msg:	tst.w	bmsgt
	beq.s	.r
	subq.w	#1,bmsgt
	lea	btxt_ok,a3
	tst.w	bmsg
	beq.s	.draw
	lea	btxt_err,a3
.draw:	move.l	drawscr,a2
	lea	12*160(a2),a2
	bra	draw_row
.r:	rts

;;; ---- the report: the template's slots filled, BLTBNCH2.PDF written. d0 = 0, or the GEMDOS error
write_report:
	lea	gmax,a0				; the bar groups' longest
	moveq	#23,d0
.gc:	clr.l	(a0)+
	dbra	d0,.gc
	lea	slots,a5
	move.w	#NSLOTS-1,d7
.g:	move.b	5(a5),d0
	cmp.b	#%d,d0
	beq.s	.gb
	cmp.b	#%d,d0
	bne.s	.gn
.gb:	bsr	slot_value
	move.w	8(a5),d1			; its group
	lsl.w	#2,d1
	lea	gmax,a0
	cmp.l	0(a0,d1.w),d0
	bls.s	.gn
	move.l	d0,0(a0,d1.w)
.gn:	lea	12(a5),a5
	dbra	d7,.g
	lea	slots,a5			; each slot
	move.w	#NSLOTS-1,d7
.s:	move.l	(a5),a0
	add.l	#reptpl,a0			; the field
	moveq	#0,d6
	move.b	4(a5),d6			; its width
	move.b	5(a5),d0
	cmp.b	#%d,d0
	beq.s	.txt
	cmp.b	#%d,d0
	beq.s	.bar
	cmp.b	#%d,d0
	beq.s	.bar
	bsr	slot_value			; a number: FPS and ratios with 2 decimals
	moveq	#0,d2
	move.b	5(a5),d1
	cmp.b	#10,d1				; (CUBEBOB's bobs a second: 1 decimal)
	bne.s	.f9
	moveq	#1,d2
	bra.s	.f0
.f9:
	cmp.b	#%d,d1
	beq.s	.f2
	cmp.b	#%d,d1
	bne.s	.f0
.f2:	moveq	#2,d2
.f0:	bsr	fmt
	bra.s	.nx
.bar:	bsr	slot_value			; a bar: the width, from its group's longest
	move.w	8(a5),d1
	lsl.w	#2,d1
	lea	gmax,a0
	move.l	0(a0,d1.w),d1
	bsr	barw
	move.l	(a5),a0
	add.l	#reptpl,a0
	moveq	#0,d2
	moveq	#0,d3
	bsr	fmt
	bra.s	.nx
.txt:	bsr	slot_text
.nx:	lea	12(a5),a5
	dbra	d7,.s
	clr.w	-(sp)				; Fcreate
	pea	rep_name
	move.w	#$3c,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	bmi.s	.err
	move.w	d0,d7
	pea	reptpl				; Fwrite
	move.l	#REPLEN,-(sp)
	move.w	d7,-(sp)
	move.w	#$40,-(sp)
	trap	#1
	lea	12(sp),sp
	move.l	d0,d6
	move.w	d7,-(sp)			; Fclose
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
	cmp.l	#REPLEN,d6
	bne.s	.err
	moveq	#0,d0
	rts
.err:	moveq	#1,d0
	rts

;;; the slot at a5: its number in d0.l, d3 = 1 if it has none (a configuration not run)
slot_value:
	moveq	#0,d3
	move.b	5(a5),d0
	move.w	6(a5),d1			; a
	cmp.b	#10,d0				; CUBEBOB's bobs a second (x 10): count x frames x 500 / VBLs
	bne.s	.n10
.cbr:	add.w	d1,d1
	lea	cb_results,a1
	moveq	#0,d0
	move.w	0(a1,d1.w),d0
	beq	.none
	lea	cb_rframes,a1
	mulu	0(a1,d1.w),d0
	lea	cb_rvbls,a1
	move.w	0(a1,d1.w),d1
	beq	.none
	mulu	#500,d0
	bra	div32
.n10:
	cmp.b	#9,d0				; a CUBEBOB count
	bne.s	.n9
.cnt:	add.w	d1,d1
	lea	cb_results,a1
	moveq	#0,d0
	move.w	0(a1,d1.w),d0
	beq	.none
	rts
.n9:
	cmp.b	#%d,d0				; a constant (thousands)
	bne.s	.n8
	moveq	#0,d0
	move.w	d1,d0
	mulu	#1000,d0
	rts
.n8:	cmp.b	#%d,d0				; a bar: the metric in c
	bne.s	.n6
	move.b	11(a5),d0
	cmp.b	#9,d0				; (a CUBEBOB count's bar)
	beq.s	.cnt
	cmp.b	#10,d0				; (a CUBEBOB rate's bar)
	beq	.cbr
.n6:	cmp.b	#%d,d0				; a ratio: FPS(a) * 100 / FPS(b)
	bne.s	.n5
	move.w	8(a5),d1
	bsr	m_fps
	tst.w	d3
	bne.s	.none
	move.l	d0,-(sp)
	move.w	6(a5),d1
	bsr	m_fps
	move.l	(sp)+,d1
	tst.w	d3
	bne.s	.none
	tst.l	d1
	beq.s	.none
	cmp.l	#$ffff,d1
	bhi.s	.none
	mulu	#100,d0
	bra	div32
.n5:	cmp.b	#%d,d0
	beq	m_fps
	cmp.b	#%d,d0
	beq	m_pxs
	cmp.b	#%d,d0
	beq	m_ppxs
	cmp.b	#%d,d0
	beq	m_poly
.none:	moveq	#1,d3
	moveq	#0,d0
	rts

;;; the result d1: a1 = it, d3 = 1 if not run
m_res:	lsl.w	#4,d1
	lea	results,a1
	add.w	d1,a1
	moveq	#0,d3
	tst.l	4(a1)
	bne.s	.r
	moveq	#1,d3
.r:	tst.w	d3				; (ne: not run)
	rts
m_fps:	bsr	m_res				; frames * 20000 / ticks: FPS x 100
	bne.s	m_no
	move.l	4(a1),d0
	mulu	#20000,d0
	move.w	2(a1),d1
	bra	div32
m_pxs:	bsr	m_res				; pixels * 200 / ticks
	bne.s	m_no
	move.l	8(a1),d0
	move.w	2(a1),d1
	bsr	div32
	move.w	d1,-(sp)
	mulu	#200,d0
	move.l	d0,-(sp)
	moveq	#0,d0
	move.w	4(sp),d0
	mulu	#200,d0
	move.w	2(a1),d1
	bsr	div32
	add.l	(sp)+,d0
	addq.l	#2,sp
	rts
m_ppxs:	bsr	m_pxs
	add.l	d0,d0
	add.l	d0,d0
	rts
m_poly:	bsr	m_res				; polygons / frames
	bne.s	m_no
	move.l	12(a1),d0
	move.w	6(a1),d1
	bra	div32
m_no:	moveq	#0,d0
	rts

;;; d0.l / d1.w -> d0.l, the remainder in d1.w
div32:	movem.l	d2-d3,-(sp)
	moveq	#0,d2
	swap	d0
	move.w	d0,d2
	divu	d1,d2
	move.w	d2,d3
	swap	d0
	move.w	d0,d2
	divu	d1,d2
	swap	d3
	move.w	d2,d3
	swap	d2
	move.w	d2,d1
	move.l	d3,d0
	movem.l	(sp)+,d2-d3
	rts

;;; d0 = the value, d1.l = its group's longest: d0 = the bar's width (%d at the longest)
barw:	tst.l	d1
	beq.s	.z
.s:	cmp.l	#$7fff,d1
	bls.s	.ok
	lsr.l	#1,d1
	lsr.l	#1,d0
	bra.s	.s
.ok:	mulu	#%d,d0
	bra	div32
.z:	moveq	#0,d0
	rts

;;; a0 = the field, d6 = its width, d0.l = the value, d2 = decimals, d3 = 1: none ('-'); right aligned
fmt:	move.l	a0,a1
	move.w	d6,d4
	subq.w	#1,d4
.sp:	move.b	#' ',(a1)+
	dbra	d4,.sp
	tst.w	d3
	beq.s	.num
	move.b	#'-',-1(a1)
	rts
.num:	moveq	#0,d5				; the digits so far
.dl:	cmp.l	a0,a1
	bls.s	.r
	cmp.w	d2,d5				; the decimal point
	bne.s	.nd
	tst.w	d2
	beq.s	.nd
	move.b	#'.',-(a1)
	cmp.l	a0,a1
	bls.s	.r
.nd:	moveq	#10,d1
	bsr	div32
	add.b	#'0',d1
	move.b	d1,-(a1)
	addq.w	#1,d5
	tst.l	d0
	bne.s	.dl
	cmp.w	d2,d5				; (0.05: a 0 before the point)
	bls.s	.dl
.r:	rts

;;; a text slot (a5): the machine, TOS, the blitter, the date, the time
slot_text:
	move.l	(a5),a0
	add.l	#reptpl,a0
	move.w	6(a5),d0
	cmp.w	#7,d0				; (T_CB: why CUBEBOB did not run)
	beq	.tcb
	cmp.w	#6,d0				; (T_EMU: the emulator's name, or 'hardware')
	bne.s	.t1
	lea	emu_name,a1
	moveq	#21,d0
.e:	move.b	(a1)+,d1
	beq.s	.ep
	move.b	d1,(a0)+
	dbra	d0,.e
	rts
.ep:	move.b	#' ',(a0)+
	dbra	d0,.ep
	rts
.t1:
	cmp.w	#%d,d0
	bne.s	.t2
	lea	mach_st,a1			; the machine: the _MCH cookie
	move.l	$5a0.w,d1
	beq.s	.cp
	move.l	d1,a2
.ck:	move.l	(a2)+,d1
	beq.s	.cp
	move.l	(a2)+,d2
	cmp.l	#'_MCH',d1
	bne.s	.ck
	swap	d2
	lea	mach_ste,a1
	cmp.w	#1,d2
	bne.s	.m2
	swap	d2
	cmp.w	#$10,d2
	bne.s	.cp
	lea	mach_mste,a1
	bra.s	.cp
.m2:	lea	mach_tt,a1
	cmp.w	#2,d2
	beq.s	.cp
	lea	mach_f030,a1
	cmp.w	#3,d2
	beq.s	.cp
	lea	mach_st,a1
.cp:	moveq	#8,d0
.c1:	move.b	(a1)+,(a0)+
	dbra	d0,.c1
	rts
.t2:	cmp.w	#%d,d0
	bne.s	.t3
	move.l	$4f2.w,a1			; TOS: the version in the OS header
	move.w	2(a1),d1
	move.w	d1,d0
	lsr.w	#8,d0
	and.w	#15,d0
	add.b	#'0',d0
	move.b	d0,(a0)+
	move.b	#'.',(a0)+
	move.w	d1,d0
	lsr.w	#4,d0
	and.w	#15,d0
	add.b	#'0',d0
	move.b	d0,(a0)+
	and.w	#15,d1
	add.b	#'0',d1
	move.b	d1,(a0)
	rts
.t3:	cmp.w	#%d,d0
	bne.s	.t4
	move.b	#'y',(a0)+
	move.b	#'e',(a0)+
	move.b	#'s',(a0)
	tst.b	hasblt
	bne.s	.r
	move.b	#'n',-2(a0)
	move.b	#'o',-1(a0)
	move.b	#' ',(a0)
.r:	rts
.t4:	cmp.w	#%d,d0
	bne	.t5
	move.l	a0,-(sp)			; the date: Tgetdate
	move.w	#$2a,-(sp)
	trap	#1
	addq.l	#2,sp
	move.l	(sp)+,a0
	move.w	d0,d4
	move.w	d4,d1				; (a date that cannot be - the clock not set, or the call failed: 'unknown')
	lsr.w	#5,d1
	and.w	#15,d1
	beq	.tbad
	cmp.w	#12,d1
	bhi	.tbad
	move.w	d4,d1
	and.w	#31,d1
	beq	.tbad
	and.w	#31,d0				; day
	bsr	two
	move.b	#'/',(a0)+
	move.w	d4,d0
	lsr.w	#5,d0
	and.w	#15,d0				; month
	bsr	two
	move.b	#'/',(a0)+
	move.w	d4,d0
	lsr.w	#8,d0
	lsr.w	#1,d0
	add.w	#1980,d0			; year
	lea	4(a0),a0
	moveq	#3,d2
.y:	moveq	#0,d1
	move.w	d0,d1
	divu	#10,d1
	move.w	d1,d0
	swap	d1
	add.b	#'0',d1
	move.b	d1,-(a0)
	dbra	d2,.y
	rts
.tbad:	lea	.tunk,a1
	moveq	#9,d0
.tb:	move.b	(a1)+,(a0)+
	dbra	d0,.tb
	rts
.tunk:	dc.b	'unknown   '
	.even
.tcb:	move.l	a0,a2				; (blank first)
	moveq	#103-1,d1			; (CBW)
.tsp:	move.b	#' ',(a2)+
	dbra	d1,.tsp
	tst.b	hasblt				; why CUBEBOB did not run: no blitter, its files, memory (cb_cbstat)
	bne.s	.tc1
	moveq	#1,d0
	bra.s	.tc2
.tc1:	move.w	cb_cbstat,d0
	beq.s	.tcr
	addq.w	#1,d0
.tc2:	lsl.w	#2,d0
	lea	cbmsgs,a1
	move.l	0(a1,d0.w),a1
.tc3:	move.b	(a1)+,d1
	beq.s	.tcr
	move.b	d1,(a0)+
	bra.s	.tc3
.tcr:	rts
.t5:	move.l	a0,-(sp)			; the time: Tgettime
	move.w	#$2c,-(sp)
	trap	#1
	addq.l	#2,sp
	move.l	(sp)+,a0
	move.w	d0,d4
	lsr.w	#8,d0
	lsr.w	#3,d0				; hours
	bsr	two
	move.b	#':',(a0)+
	move.w	d4,d0
	lsr.w	#5,d0
	and.w	#63,d0				; minutes
;;; d0 (0-99) as 2 digits at (a0)+
two:	and.l	#$ffff,d0
	divu	#10,d0
	add.b	#'0',d0
	move.b	d0,(a0)+
	swap	d0
	add.b	#'0',d0
	move.b	d0,(a0)+
	rts
''' % (BWARM, BTICKS, 2 * NC, 2 * NC, gen_shade.SHOW_INTRO,
       P_RUN, P_SYNC, P_SYNC,
       K_BAR, K_BARC, K_TEXT, K_BAR, K_BARC, K_FPS, K_RATIO,
       K_BARC, K_BAR, K_RATIO, K_FPS, K_PXS, K_PPXS, K_POLY,
       BARW, BARW, T_MACH, T_TOS, T_BLT, T_DATE)

def report_data(a, words, bytes_):
    pdf, slots = build()
    a('\t.even')
    v = []
    for sync in (True, False):
        for c in CFG: v += [c['scene'], c['mode'], c['n'], c['fill'] | (c.get('big', 0) << 8) | (c.get('live', 0) << 9) | (c.get('tuned', 0) << 10),
                            0 if sync else 1]   # (the fill's high byte: big 1, live 2)
    words('benchtab', v, 10)
    a('NSLOTS\tequ\t%d' % len(slots))
    assert CBW == 103    # (the blank's width in slot_text)
    a('cbmsgs:\tdc.l\t' + ','.join('cbmsg%d' % i for i in range(len(CBMSG))))
    for i, m in enumerate(CBMSG): a("cbmsg%d:\tdc.b\t%s0" % (i, ("'%s'," % m) if m else ''))
    a('\t.even')
    a('BTICKS\tequ\t%d\t\t\t; (the measuring: 200 Hz ticks)' % BTICKS)
    a('BWARM\tequ\t%d\t\t\t; (frames to settle first)' % BWARM)
    a('REPLEN\tequ\t%d' % len(pdf))
    a('slots:')
    for off, s in slots:
        a('\tdc.l\t%d\n\tdc.b\t%d,%d\n\tdc.w\t%d,%d\n\tdc.b\t0,%d' % (off, s.width, s.kind, s.a, s.b, s.c))
    a("btxt:\tdc.b\t'%s'" % PROG)
    a("btxt_ok:\tdc.b\t'%s'" % 'REPORT WRITTEN: BLTBNCH2.PDF'.ljust(40))
    a("btxt_err:\tdc.b\t'%s'" % 'REPORT: BLTBNCH2.PDF COULD NOT BE WRITTEN'.ljust(40))
    a("rep_name:\tdc.b\t'BLTBNCH2.PDF',0")
    a("autor_name:\tdc.b\t'BLTBNCHR.INF',0")
    a("nf_nm:\tdc.b\t'NF_NAME',0")
    a("emu_hw:\tdc.b\t'hardware (no NatFeats)',0")
    a("mach_st:\tdc.b\t'ST       '\nmach_ste:\tdc.b\t'STE      '\nmach_mste:\tdc.b\t'Mega STE '\nmach_tt:\tdc.b\t'TT       '\nmach_f030:\tdc.b\t'Falcon   '")
    a('\t.even')
    a('reptpl:')
    for i in range(0, len(pdf), 48):
        a('\tdc.b\t' + ','.join(str(b) for b in pdf[i:i + 48]))
    a('\t.even')
    return pdf, slots

BSS = '''bench:	ds.w	1
bcfg:	ds.w	1
bwarm:	ds.w	1
bsave:	ds.w	5
bt0:	ds.l	1
tpv:	ds.w	1
bf0:	ds.l	1
bp0:	ds.l	1
bpol:	ds.l	1
bmsg:	ds.w	1
bmsgt:	ds.w	1
nosync:	ds.w	1
pxall:	ds.l	1
gmax:	ds.l	24
results:	ds.l	%d
''' % (2 * NC * 4)
