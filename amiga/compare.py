# The head-to-head: the STE's figures (read from the BLTBNCH2.PDF its BlitBench 2 wrote: the same template as gen_report.py
# makes, so every number is at a known place) and the Amiga's (BLTBNCH2.TXT), into AMIGA_VS_STE.PDF (A4) and a text
# summary. compare.py [BLTBNCH2.PDF] [BLTBNCH2.TXT] [OUT.PDF]
import os, sys, struct
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(here))
import gen_report as G
from version import VERSION
import gen_fx as GFX                                       # (FXLAB's effects: scene 6)
NB = GFX.NB

VIEWS = ['Lines', 'Cube', 'Torus', 'Road', 'Big cube', 'Big torus']
FILLN = ['Span, CPU', 'Span, blitter', 'XOR, CPU', 'XOR / area, blitter', 'Stencil, CPU', 'Stencil, blitter',
         'Stencil, area (A500)', 'Pattern, CPU', 'Pattern, blitter', 'Pattern, area (A500)',
         'Block, blitter', 'Block pattern, blitter', 'Block split (A500)', 'Block split pattern (A500)']
STF = {6: 7, 7: 8, 8: 10, 9: 11}                           # (the STE's fill numbers 6-9: the A500's)
STF.update({f: f + 4 for f in range(10, 26)})              # (the shaded fills: the STE's 10-25, the A500's 14-29)
CB_ST = {}                                                 # CUBEBOB: the STE's counts, by cb_results index (3 a screen)
CB_AM = {}                                                 # the A500's: {code: {index: count}}
CB_STR = {}                                                # bobs a second (the timed windows): the STE's
CB_AMR = {}                                                # and the A500's
def st_figures(path):
    """the STE's figures: {(view, method, lines, fill): dict(sync, free, pxs, poly)}"""
    pdf, slots = G.build()
    got = open(path, 'rb').read()
    if len(got) != len(pdf): raise SystemExit('%s is not from this BlitBench 2 build: run ./run.sh report again' % path)
    vals = {}
    for off, s in slots:
        t = got[off:off + s.width].decode('latin-1').strip()
        if s.kind in (G.K_FPS, G.K_PXS, G.K_PPXS, G.K_POLY) and t:
            try: vals[(s.kind, s.a)] = float(t)
            except ValueError: pass
        if s.kind == G.K_TEXT: vals[('text', s.a)] = t
        if s.kind == getattr(G, 'K_CNT', -1):            # (CUBEBOB's counts: '-' not run)
            CB_ST[s.a] = int(t) if t.isdigit() else None
        if s.kind == getattr(G, 'K_CBR', -1):
            try: CB_STR[s.a] = float(t)
            except ValueError: CB_STR[s.a] = None
    st = {}
    for i, c in enumerate(G.CFG):
        st[(c['view'], G.METH[c['mode']], c['n'], (c['fill'] if c['view'] == 'Image' or c['view'].startswith('Effects') else STF.get(c['fill'], c['fill'])) + 100 * c.get('tuned', 0))] = dict(
            sync=vals.get((G.K_FPS, G.R(1, i))), free=vals.get((G.K_FPS, G.R(0, i))),
            pxs=vals.get((G.K_PXS, G.R(0, i))), poly=vals.get((G.K_POLY, G.R(0, i))))
    return st, vals.get(('text', G.T_EMU), ''), vals.get(('text', G.T_MACH), '')

def ami_figures(path):
    """the Amiga's: the same keys (its methods CPU / Blitter; its fill 3 the area fill)"""
    src = ''; am = {}; code = ''; cbl = []
    FN = {'SPANCPU': 0, 'SPANBLT': 1, 'XORCPU': 2, 'AREABLT': 3, 'STENCPU': 4, 'STENBLT': 5, 'STENAREA': 6,
          'PATCPU': 7, 'PATBLT': 8, 'PATAREA': 9, 'BLOCK': 10, 'BLOCKPAT': 11, 'SPLIT': 12, 'SPLITPAT': 13}
    FN.update({'SHADE%d' % f: f + 4 for f in range(10, 26)})
    for ln in open(path, encoding='latin-1'):
        p = ln.split()
        if not p: continue
        if p[0] == 'SOURCE': src = ln[7:].strip()
        if p[0] == 'CODE' and len(p) >= 3: code = p[2]
        if p[0] == 'CUBEBOB' and len(p) >= 6:
            cbl.append((int(p[1]), p[2].lower(), [int(x) for x in p[3:]])); continue   # (counts; then frames, VBLs)
        VN = {'BIGCUBE': 'Big cube', 'BIGTORUS': 'Big torus', 'CUBELIVE': 'Cube live', 'TORUSLIVE': 'Torus live',
              'BIGCUBELIVE': 'Big cube live', 'BIGTORUSLIVE': 'Big torus live', 'ROADLIVE': 'Road live',
              'LINESEHB': 'Lines EHB', 'CUBEEHB': 'Cube EHB', 'TORUSEHB': 'Torus EHB', 'ROADEHB': 'Road EHB',
              'BIGCUBEEHB': 'Big cube EHB', 'BIGTORUSEHB': 'Big torus EHB',
              'LINESNASTY': 'Lines nasty', 'CUBENASTY': 'Cube nasty', 'TORUSNASTY': 'Torus nasty', 'ROADNASTY': 'Road nasty',
              'BIGCUBENASTY': 'Big cube nasty', 'BIGTORUSNASTY': 'Big torus nasty'}
        if p[0] == 'EFFECTS' and len(p) >= 9 and p[3].startswith('FX'):   # FXkk BLT / CPU [RAS]: the STE's numbering
            k = int(p[3][2:4]); cpu = p[3][4:7] == 'CPU'; ras = p[3].endswith('RAS')
            key = ('Effects, rasters' if ras else 'Effects', 'CPU' if cpu else 'Blitter', int(p[2]), k + NB * (cpu + 2 * ras))
            vbl, fr = int(p[5]), int(p[6]); d = am.setdefault(key, {})
            d['sync' if p[4] == 'SYNC' else 'free'] = fr * 50.0 / vbl if vbl else None
            continue
        if (p[0] in ('LINES', 'CUBE', 'TORUS', 'ROAD', 'FILL', 'IMAGE') or p[0] in VN) and len(p) >= 9:
            view = VN.get(p[0], p[0].capitalize())
            meth, n = 'CPU' if p[1] == 'CPU' else 'Blitter', int(p[2])
            fill = FN.get(p[3], 0) if not view.startswith('Lines') else 0
            if fill >= 14 and view in ('Cube', 'Torus'): view = 'Shaded ' + view.lower()
            sync = p[4] == 'SYNC'; vbl, fr, px, poly = (int(x) for x in p[5:9])
            d = am.setdefault((view, meth, n, fill), {})
            d['sync' if sync else 'free'] = fr * 50.0 / vbl if vbl else None
            if not sync:
                d['pxs'] = px * 50.0 / vbl if vbl else None
                d['poly'] = poly / fr if fr else None
    if cbl:                                                # (CUBEBOB: by its screens' order)
        import cubebob; C = cubebob.data(); d = CB_AM.setdefault(code or 'CHIP', {})
        for fx, k, v in cbl:
            if (fx, k) in C.SCREENS:
                i = C.SCREENS.index((fx, k))
                for m in range(min(len(v), C.NST)): d[C.NST * i + m] = v[m] or None
                if len(v) >= 3 * C.NST:                    # (the timed windows: bobs a second)
                    r = CB_AMR.setdefault(code or 'CHIP', {})
                    for m in range(C.NST):
                        n, f, vb = v[m], v[C.NST + m], v[2 * C.NST + m]
                        r[C.NST * i + m] = n * f * 50.0 / vb if n and vb else None
    return am, src, code

# ---- a small PDF: text, rectangles
class P:
    def __init__(s): s.ops = []
    def t(s, x, y, txt, size=9, bold=False, c=(0.1, 0.1, 0.12)):
        txt = txt.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')
        s.ops.append('BT /%s %g Tf %.3f %.3f %.3f rg %g %g Td (%s) Tj ET' % ('F2' if bold else 'F1', size, *c, x, y, txt))
    def r(s, x, y, w, h, c): s.ops.append('%.3f %.3f %.3f rg %g %g %g %g re f' % (*c, x, y, w, h))
    def l(s, pts, c, w=0.8, dash=False):
        if len(pts) < 2: return
        s.ops.append('%s%.3f %.3f %.3f RG %g w %s S%s' % ('[2 1.5] 0 d ' if dash else '', *c, w, ' '.join('%.1f %.1f %s' % (x, y, 'm' if k == 0 else 'l') for k, (x, y) in enumerate(pts)), ' [] 0 d' if dash else ''))
def write_pdf(pages, out):
    objs = ['<< /Type /Catalog /Pages 2 0 R >>', None]
    kids = []
    for pg in pages:
        body = '\n'.join(pg.ops).encode('latin-1')
        objs.append('<< /Length %d >>\nstream\n' % len(body) + body.decode('latin-1') + '\nendstream')
        objs.append(None); kids.append(len(objs))
    fonts = len(objs) + 1
    objs.append('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>')
    objs.append('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>')
    for k, n in enumerate(kids):
        objs[n - 1] = ('<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 %d 0 R '
                       '/F2 %d 0 R >> >> /Contents %d 0 R >>' % (fonts, fonts + 1, n - 1))
    objs[1] = '<< /Type /Pages /Kids [%s] /Count %d >>' % (' '.join('%d 0 R' % n for n in kids), len(kids))
    b = bytearray(b'%PDF-1.4\n'); offs = []
    for i, o in enumerate(objs):
        offs.append(len(b)); b += ('%d 0 obj\n%s\nendobj\n' % (i + 1, o)).encode('latin-1')
    x = len(b)
    b += ('xref\n0 %d\n0000000000 65535 f \n' % (len(objs) + 1)).encode()
    for o in offs: b += ('%010d 00000 n \n' % o).encode()
    b += ('trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n' % (len(objs) + 1, x)).encode()
    open(out, 'wb').write(b)

# ---- the breakdown: each test, what it measures, what the figures say; then the summary and conclusions
# Three machines where there are figures: the STE; the A500 with its code in chip / slow RAM (on the chip bus, sharing
# it with the display and the blitter); the A500 with its code in fast RAM (off the chip bus: the 68000 runs at its
# full 7.09 MHz while the blitter works, as far as it isn't waiting for it)
import math, textwrap
def _free(d): return (d or {}).get('free')
def _best(ds):
    v = [x for x in (_free(d) for d in ds) if x]
    return max(v) if v else None
def _verdict(a, s, what, who='the A500'):
    if not a or not s: return ''
    r = a / s
    if r >= 1.05: return '%s: %s is faster, %.2f times the STE\'s rate.' % (what, who, r)
    if r <= 0.95: return '%s: the STE is faster, %.2f times %s\'s rate.' % (what, 1 / r, who)
    return '%s: %s level with the STE (%.2f, within 5%%).' % (what, who, r)
def _gain(b, c, who):
    if not b or not c: return ''
    return '%s blitter %.2f x its CPU' % (who, b / c)
def _fps(v): return '-' if v is None else '%.1f' % v
def _ms(live, pre):
    """the maths a frame: the live frame's time less the precalculated one's (ms)"""
    if not live or not pre: return None
    return 1000.0 / live - 1000.0 / pre

LIVE_BASE = {'Cube live': 'Cube', 'Torus live': 'Torus', 'Big cube live': 'Big cube', 'Big torus live': 'Big torus',
             'Road live': 'Road'}

def tests(st, am, af):
    """[dict(name, kind, S, A, F[, pre: (S, A, F)])]: the configurations of a test on each machine"""
    T = []
    def add(name, kind, sk, ak, pre=None):
        T.append(dict(name=name, kind=kind, S={k: st.get(v) for k, v in sk.items()}, A={k: am.get(v) for k, v in ak.items()},
                      F={k: af.get(v) for k, v in ak.items()}, pre=pre, AK=dict(ak)))
    for n in (40, 160, 255):
        add('Lines, %d' % n, 'lines', {m: ('Lines', m, n, 0) for m in ('CPU', 'Blitter', 'Smudge')},
            {m: ('Lines', m, n, 0) for m in ('CPU', 'Blitter')})
    for k in range(7):
        add('Cube, ' + FILLN[k], 'cube%d' % k, {m + ' edges': ('Cube', m, 40, k) for m in ('CPU', 'Blitter', 'Smudge')} if k < 6 else {},
            {m + ' edges': ('Cube', m, 40, k) for m in ('CPU', 'Blitter')})
    for v in ('Torus', 'Road'):
        for k in range(4):
            add('%s, %s' % (v, FILLN[k]), '%s%d' % (v.lower(), k), {'': (v, 'CPU', 40, k)}, {'': (v, 'CPU', 40, k)})
    for k in range(4):
        add('Big cube, ' + FILLN[k], 'bigcube%d' % k, {m + ' edges': ('Big cube', m, 40, k) for m in ('CPU', 'Blitter', 'Smudge')},
            {m + ' edges': ('Big cube', m, 40, k) for m in ('CPU', 'Blitter')})
    for k in range(4):
        add('Big torus, ' + FILLN[k], 'bigtorus%d' % k, {'': ('Big torus', 'CPU', 40, k)}, {'': ('Big torus', 'CPU', 40, k)})
    for k in (7, 8, 9):                                    # the patterns: a fill at a time, every view
        S3 = k < 9
        add('Cube, ' + FILLN[k], 'cube%d' % k, {m + ' edges': ('Cube', m, 40, k) for m in ('CPU', 'Blitter', 'Smudge')} if S3 else {},
            {m + ' edges': ('Cube', m, 40, k) for m in ('CPU', 'Blitter')})
        for v in ('Torus', 'Road'):
            add('%s, %s' % (v, FILLN[k]), '%s%d' % (v.lower(), k), {'': (v, 'CPU', 40, k)} if S3 else {}, {'': (v, 'CPU', 40, k)})
        add('Big cube, ' + FILLN[k], 'bigcube%d' % k, {m + ' edges': ('Big cube', m, 40, k) for m in ('CPU', 'Blitter', 'Smudge')} if S3 else {},
            {m + ' edges': ('Big cube', m, 40, k) for m in ('CPU', 'Blitter')})
        add('Big torus, ' + FILLN[k], 'bigtorus%d' % k, {'': ('Big torus', 'CPU', 40, k)} if S3 else {}, {'': ('Big torus', 'CPU', 40, k)})
    for k, nm in ((0, 'Flip'), (2, 'Zoom 2x'), (4, 'Rotate 90'), (6, 'Shrink 1/2'), (8, 'Light')):   # the CPU's, the STE's smudge
        add('Image, ' + nm, 'img%d' % k, {'CPU': ('Image', 'CPU', 40, k), 'smudge': ('Image', 'CPU', 40, k + 1)},
            dict([('CPU', ('Image', 'CPU', 40, k))] + ([('blitter', ('Image', 'CPU', 40, k + 1))] if k in (2, 4, 6) else [])))
    for k in (0, 1, 7, 8, 10, 11, 12, 13):                 # the full-screen fill
        add('Fill, ' + FILLN[k], 'fl%d' % k, {'': ('Fill', 'CPU', 40, k)} if k < 12 else {}, {'': ('Fill', 'CPU', 40, k)})
    import gen_shade as GSH                                # the shaded fills: the CPU's on both, the STE's smudge / pattern
    for v, kd in (('Shaded cube', 'shc'), ('Shaded torus', 'sht')):
        for k, lk in enumerate(GSH.LOOKS):
            f = 14 + 2 * k; yb = lk in ('1y', 'cy', 'ry')
            add('%s, %s' % (v, GSH.NAMES[k]), kd, dict([('CPU', (v, 'CPU', 40, f))] +
                                                     ([('blitter', (v, 'CPU', 40, f + 1))] if yb else [('hybrid', (v, 'CPU', 40, f + 101))])),
                dict([('CPU', (v, 'CPU', 40, f))] + ([('blitter', (v, 'CPU', 40, f + 1))] if yb else [])))
    for view, nf in (('Cube live', 7), ('Torus live', 4), ('Big cube live', 4), ('Big torus live', 4), ('Road live', 4)):
        base = LIVE_BASE[view]; m = 'Blitter' if 'cube' in view.lower() else 'CPU'
        for k in range(nf):
            key = (view, m, 40, k); pk = (base, m, 40, k)
            pre = (st.get(pk), am.get(pk), af.get(pk))
            add('%s, %s' % (view, FILLN[k]), 'live_' + base.lower().replace(' ', ''),
                {'': key} if not (view == 'Cube live' and k == 6) else {}, {'': key}, pre)
    for k in range(NB):                                     # FXLAB's effects: the blitter's, the CPU's; without, then with rasters
        for ras, vw, kd in ((0, 'Effects', 'fx'), (1, 'Effects, rasters', 'fxr')):
            K = {'blitter': (vw, 'Blitter', 40, k + 2 * NB * ras), 'CPU': (vw, 'CPU', 40, k + NB + 2 * NB * ras)}
            add('%s%s' % (GFX.SHORT[k], ' + rasters' if ras else ''), kd, K, K)
    return T

def group(kind):
    """a test's group, for the count of wins (each machine's fastest against the other's)"""
    if kind == 'fx': return 'FXLAB effects'
    if kind == 'fxr': return 'FXLAB effects + rasters'
    if kind.startswith('live_'): return '3D, live maths'
    if kind == 'lines': return 'Lines'
    if kind.startswith('img'): return 'Images'
    if kind.startswith('fl'): return 'Full-screen fill'
    if kind in ('shc', 'sht'): return 'Shaded fills'
    if kind[-1] in '789': return 'Pattern fills'
    return '3D fills'
GROUPS = ['Lines', '3D fills', 'Pattern fills', '3D, live maths', 'Images', 'Full-screen fill', 'Shaded fills',
          'FXLAB effects', 'FXLAB effects + rasters']

def ehb_rows():
    """the 6-plane display's configurations: (name, 4-plane key, 6-plane key, 'cpu' | 'blt')"""
    out = []
    for n in (40, 160, 255):
        for m in ('CPU', 'Blitter'): out.append(('Lines %d, %s' % (n, m), ('Lines', m, n, 0), ('Lines EHB', m, n, 0), 'cpu' if m == 'CPU' else 'blt'))
    for k in range(4):
        for m in ('CPU', 'Blitter'):
            out.append(('Cube, %s, %s edges' % (FILLN[k], m), ('Cube', m, 40, k), ('Cube EHB', m, 40, k),
                        'cpu' if k in (0, 2) and m == 'CPU' else 'blt' if k in (1, 3) and m == 'Blitter' else 'mix'))
    for v in ('Torus', 'Road'):
        for k in range(4): out.append(('%s, %s' % (v, FILLN[k]), (v, 'CPU', 40, k), (v + ' EHB', 'CPU', 40, k), 'cpu' if k in (0, 2) else 'blt'))
    for k in range(4): out.append(('Big cube, %s, Blitter edges' % FILLN[k], ('Big cube', 'Blitter', 40, k), ('Big cube EHB', 'Blitter', 40, k), 'blt' if k in (1, 3) else 'mix'))
    for k in range(4): out.append(('Big torus, %s' % FILLN[k], ('Big torus', 'CPU', 40, k), ('Big torus EHB', 'CPU', 40, k), 'cpu' if k in (0, 2) else 'blt'))
    return out

def nasty_rows():
    """the blitter nasty's configurations: (name, nice key, nasty key)"""
    out = [('Lines %d, Blitter' % n, ('Lines', 'Blitter', n, 0), ('Lines nasty', 'Blitter', n, 0)) for n in (40, 160, 255)]
    for v, m, ks in (('Cube', 'Blitter', (1, 3, 8, 9)), ('Torus', 'CPU', (1, 3, 8, 9)), ('Road', 'CPU', (1, 3, 8, 9)),
                     ('Big cube', 'Blitter', (1, 3)), ('Big torus', 'CPU', (1, 3))):
        for k in ks: out.append(('%s, %s' % (v, FILLN[k]), (v, m, 40, k), (v + ' nasty', m, 40, k)))
    return out

WHY = {
    'fx': 'FXLAB\'s effects (BLTBNCHF on the A500, scene 6 of BLTBNCH2.PRG on the STE): the smudge wireframes, the fire, '
          'the water and the stencil mapping, the same frames on both. Each by the blitter (the STE\'s smudge lines and '
          'halftone; the A500\'s line mode, its A / B / C sources and the copper) and by the CPU alone (dedicated 68000 code, '
          'the same picture). Best against best: each machine\'s faster of its two.',
    'fxr': 'The same effects with rasters: colours 1-15 changed every 2 lines over the effect\'s rows. The STE: Timer B, '
           'the blitter halted while the colours change at the line end (the CPU versions: no halt); the A500: the copper, '
           'by DMA, no interrupt.',
    'lines': 'Every line erased and drawn each frame, 4 planes a pixel. The CPU code is the same on both machines, so the '
             'CPU figures compare the two 68000s and their buses (the clocks alone, 7.09 against 8 MHz, would put the A500 '
             'about 11% behind). The blitters work differently: the STE\'s has no line mode, so BlitBench 2 blits precomputed '
             'column patterns, a block of rows or a word column at a time (or, with smudge, one halftone-chosen word a '
             'row); the A500\'s line mode steps a pixel a word cycle, one blit a plane, the octant and error set up once '
             'a line. Few lines show the set-up costs; many lines the per-pixel ones.',
    'cube0': 'The cube\'s faces stepped into left / right tables and filled a row at a time by the CPU (the STE two planes a '
             'long; the A500 two words of a plane a long); the box cleared first, the edges outlined after. Mostly 68000 work.',
    'cube1': 'The same spans, a blit each. STE: the CPU puts the face\'s colour (a word a plane) into the halftone RAM '
             'once a face, then each span is a blit of halftone only (no source read), the 4 planes as 4 rows. A500: A the '
             'end masks, B a block of the colour\'s plane words, height 4. A short span hardly repays a blit\'s set-up.',
    'cube2': 'The STE\'s XOR fill by the CPU on both: an edge pixel a column, each row XORed into the next down the box.',
    'cube3': 'Each machine\'s blitter fill. STE: the CPU\'s XOR edges, then one blit XORs each row into the next. A500: the '
             'edges by its line mode (one dot a row, XOR, the first pixel left out through a spare BLTDPT), then one '
             'area-fill blit for the 4 planes - the hardware built for this.',
    'cube4': 'The stencil by the CPU: each face a window onto its own image, the face\'s spans copied from the image '
             'under the end masks (the STE two planes a long, the A500 two words of a plane a long).',
    'cube5': 'The stencil by the blitter, the same spans: a blit a span reading the image straight from memory - the '
             'halftone RAM not used. STE: a plain copy (source only, D = S), the screen read only for the masked end '
             'words. A500: D = AB + ~AC, A the end masks, B the image.',
    'cube6': 'The A500\'s own stencil: the face\'s mask by its line mode and area fill in a scratch plane, then a blit a '
             'plane with the mask choosing image or screen. The STE has no equivalent (no third source, no fill).',
    'torus': 'The torus: about 46 small faces a frame, drawn far to near, each needing its own set-up - the per-face cost '
             'dominates, and the XOR fills go a face at a time through a 1-plane scratch (edges, fill, 4 plane blits, clear).',
    'bigcube': 'The same cube near full screen: as tall as the 176 rows allow (about 1.6 times the pixels), turning about '
               'the upright. The same faces and fills: what the extra pixels cost each method - the per-row and per-word work '
               'grows, the per-face and per-edge set-up does not.',
    'bigtorus': 'The same torus near the full width (about 2.5 times the pixels): turning about its own axis, tilted back. '
                'Bigger faces: more fill per set-up, so the fast fills have more room to show.',
    'road': 'The road: sky and grass redrawn, then about 136 polygons a frame far to near, some large (the road, the '
            'fields), many small (trees, stones).',
    'pattern7': 'Pattern, CPU: the face\'s colour through a 16 x 16 pattern fixed to the screen (colour 0 where it is clear), '
                'every view. The spans as the span fill\'s; the face\'s 16 rows of plane words worked out once, then each row '
                'written with its words (the STE two planes a long; the A500 a long a plane, its 4 words in registers).',
    'pattern8': 'Pattern, blitter - the STE\'s halftone against the A500. STE: a blit a span, HOP halftone, OP replace, the 4 '
                'planes as 4 rows; the row\'s 4 plane words written into the halftone RAM first (3 moves), the blit going '
                'from plane 3 back to plane 0 so the line counter picks them - no source read at all. A500: the same blit as '
                'its colour span (A the end masks, B, C = D the screen: D = AB + ~AC) with B the row\'s pattern block (colour '
                'x row, 4 plane rows, made once at start in chip RAM): B is read by DMA, the screen read as C.',
    'pattern9': 'Pattern, the A500\'s own: the face\'s mask by its line mode and area fill in the scratch plane, then a blit a '
                'plane: A the mask, B the pattern plane (where the colour has the plane: D = AB + ~AC; where not, no B: D = '
                '~AC). The STE has no equivalent.',
    'image': 'Flip, zoom, rotate, shrink, light: an image (the stencils\' six in turn) redrawn every frame - flipped left to right (192 x '
             '168), a 96 x 84 part doubled both ways, a 128 x 128 part turned 90 degrees, the whole image halved both ways (every other pixel). The CPU, the same code on both: '
             'byte tables (flip: each byte reversed; zoom: each byte doubled to a word), and for the rotation the bits '
             'shifted out of the source rows into 4 destination rows\' registers (add, addx). The STE\'s blitter in smudge '
             'mode: the halftone line chosen by the skewed source word\'s low 4 bits, so each destination word is a table '
             'lookup of 4 source pixels - flip 4 passes a plane, zoom 8, rotate 256 (one bit a pass: a source word\'s pixels '
             'all go to different destination rows), shrink 8 (2 pixels of a nibble a pass). The A500\'s blitter has no lookup: these are its CPU\'s - '
             'except the rotation, which the A500\'s blitter also does: the Hardware Reference Manual\'s RotateBits (page 199), '
             'line mode, a vertical line of 16 pixels with a source word as its texture - a source word\'s 16 pixels into 16 '
             'destination words in one blit; and the zoom and shrink: column blits (one word wide, so the first / last '
             'word masks mask A every row), D = AC + B~C with A the source masked, B the source shifted and C a constant '
             '- the pixels spread 4, 2, 1 apart then each doubled (zoom), or packed in 1, 2, 4 (shrink).',
    'fill': 'The full-screen fill: one rectangle, x 3-316 and rows 22-199, a new colour every frame; its left and right edges '
            'inside a 16-pixel word (the fringe: those words masked, the screen read and written) and the middle words '
            'whole. Span and pattern: the 3D fills on it as a polygon, a row at a time. Block: the whole rectangle in one '
            'blit a plane. STE: X_COUNT the groups, Y_COUNT the rows, HOP all ones with OP 15 / 0 (solid) or HOP halftone '
            '(the pattern) - nothing read but the masked end words. A500: A the end masks, C = D the screen (D = A + ~AC, '
            'or AB + ~AC with B the pattern plane) - the screen read for every word; split: the middle words D only (or D = '
            'B), only the two fringe columns reading the screen. The STE blitter\'s best case.',
    'live_cube': 'Live: no precalculated frames - each frame the 68000 builds the rotation matrix from a sine table '
                 '(muls), the corners (the matrix\'s columns, added and subtracted), perspective (muls, divs: 8), the '
                 'faces seen and lit; then the same drawing (the edges by the blitter). The maths: the live frame\'s time '
                 'less the precalculated one\'s.',
    'live_torus': 'Live: each frame 96 corners turned (9 muls each), projected (2 divs each), 96 faces tested (the '
                  'projected diagonals\' cross product: 2 muls), the seen ones lit (3 muls) and sorted far to near. On the '
                  'A500 the maths runs while the last frame\'s blits finish.',
    'live_bigcube': 'The big cube, live: the same maths as the cube, the same drawing as the big cube.',
    'live_bigtorus': 'The big torus, live: the same maths as the torus, the same drawing as the big torus.',
    'live_road': 'The road, live - the complex case: the camera from the track (a square root, 2 divs), the car\'s boxes '
                 'built, all 850 polygons culled by distance and facing, the rest turned (9 muls a corner), clipped in 3D '
                 'against the near plane and the 4 sides (a div at each crossing), projected (2 divs a corner), the '
                 'duplicate corners and flat polygons dropped, and about 140 sorted far to near (insertion). Several times the '
                 'torus\'s maths a frame, so here the clock and the bus count most.',
}

def analysis_pages(st, am, af, st_src, am_src, af_src, lines, notes=()):
    W, H = 595, 842
    GREYT = (0.45, 0.45, 0.5)
    pages = []; state = {}
    has_f = bool(af)
    def new_page(title):
        pg = P(); pages.append(pg)
        pg.r(0, H - 64, W, 64, (0.12, 0.16, 0.24))
        pg.t(40, H - 38, 'BlitBench 2', 22, True, (1, 1, 1)); pg.t(W - 63, H - 30, 'v' + VERSION, 8, False, (0.7, 0.76, 0.86)); pg.t(178, H - 38, title, 16, False, (0.85, 0.9, 1))
        pg.t(40, H - 54, ('STE: %s    A500: %s' % (st_src or '-', am_src or '-'))[:150], 8, False, (0.7, 0.76, 0.86))
        pg.t(40, 24, '(C) 2026 Francis C Bullen - compare.py: the figures from BLTBNCH2.PDF (the STE) and BLTBNCH2.TXT (the A500)', 7.5, False, (0.45, 0.45, 0.5))
        state['pg'] = pg; state['y'] = H - 90
    def need(h, title):
        if not state.get('dry') and state['y'] - h < 50: new_page(title)
    def measure(fn):
        """the height fn would take (drawn nowhere), so a block can move whole to the next page: no orphans"""
        save = dict(state); state['dry'] = True; state['pg'] = P(); y0 = state['y']
        fn(); h = y0 - state['y']
        state.clear(); state.update(save)
        return h
    def keep(fn, title):
        need(measure(fn) + 8, title); fn()                  # (+ 8: a block's own checks inside ask a little more)
    def head(t, title, size=11):
        need(130, title); state['pg'].t(40, state['y'], t, size, True); state['y'] -= size + 5   # (a heading: with some of what follows)
    def para(t, title, size=8.5, c=(0.2, 0.2, 0.26), indent=0, wrap=118):
        if not t: return
        L = textwrap.wrap(t, wrap - indent // 4)
        need(len(L) * (size + 3), title)                    # (a paragraph kept together)
        for ln in L:
            need(12, title); state['pg'].t(40 + indent, state['y'], ln, size, False, c); state['y'] -= size + 3
        state['y'] -= 3
    STE_C, A500_C, FAST_C = (0.2, 0.42, 0.8), (0.8, 0.2, 0.2), (0.95, 0.6, 0.1)
    EHB_C, FASTEHB_C = (0.5, 0.08, 0.08), (0.62, 0.36, 0.0)
    STER_C, A500R_C, FASTR_C = (0.08, 0.2, 0.45), (0.45, 0.06, 0.06), (0.6, 0.32, 0.0)   # with rasters: darker          # the A500 with 6 planes: darker
    NAS_C, FASTNAS_C = (0.55, 0.2, 0.6), (0.78, 0.5, 0.8)            # the blitter nasty: purple
    def bars(items, title):
        """a test's bars: each configuration's free-running rate (solid) and synced (light, under it), scaled to the
        test's fastest"""
        items = [(k, d, c) for k, d, c in items if d and (d.get('free') or d.get('sync'))]
        if not items:
            para('(No figures for this test in these results: run both machines with this build for its graph.)', title, 8, GREYT)
            return
        top = max(max(d.get('free') or 0, d.get('sync') or 0) for _, d, _ in items) or 1
        need(len(items) * 13 + 26, title)
        pg = state['pg']; y = state['y'] + 2; X, BW = 160, 290
        key = (0.45, 0.45, 0.5)                                # the key: what the two bars are
        pg.r(X, y - 6, 14, 7, key); pg.t(X + 18, y - 5, 'free-running (drawing speed)', 7, False, key)
        pg.r(X + 140, y - 4, 14, 3, tuple(1 - (1 - v) * 0.35 for v in key))
        pg.t(X + 158, y - 5, 'synced (waits for the VBL, at most 50 fps)', 7, False, key)
        y -= 12
        for k, d, c in items:
            fr, sy = d.get('free') or 0, d.get('sync') or 0
            pg.t(52, y - 6, k, 7.5, False, (0.25, 0.25, 0.3))
            pg.r(X, y - 7, BW, 7, (0.95, 0.95, 0.97))
            if fr: pg.r(X, y - 7, BW * fr / top, 7, c)
            light = tuple(1 - (1 - v) * 0.35 for v in c)
            if sy: pg.r(X, y - 11, BW * sy / top, 3, light)
            pg.t(X + BW + 6, y - 6, '%s fps' % _fps(fr) + ('  (synced %s)' % _fps(sy) if sy else ''), 7.5, False, (0.25, 0.25, 0.3))
            y -= 13
        state['y'] = y - 8
    # ---- the questions, answered from the figures (first)
    T0 = 'the questions'
    new_page(T0)
    TT = tests(st, am, af)
    CPUF, BLTF = {0, 2, 4, 7}, {1, 3, 5, 6, 8, 9}
    SHORTF = ['span CPU', 'span blitter', 'XOR CPU', 'XOR/area blitter', 'stencil CPU', 'stencil blitter', 'stencil area',
              'pattern CPU', 'pattern blitter', 'pattern area']
    V3 = ['Cube', 'Torus', 'Road', 'Big cube', 'Big torus']
    def gm(v):
        v = [x for x in v if x]
        return math.exp(sum(math.log(x) for x in v) / len(v)) if v else None
    def fillk(t):
        d = ''.join(ch for ch in t['kind'] if ch.isdigit()); return int(d) if d else None
    def best(view, M, which):
        bv, bl = None, ''
        for t in TT:
            if t['pre'] or t['name'].split(',')[0] != view: continue
            k = fillk(t)
            if k is None: continue
            for e, d in t[M].items():
                v = _free(d)
                if not v: continue
                cpu = k in CPUF and e in ('', 'CPU edges'); blt = k in BLTF
                if (which == 'cpu' and cpu) or (which == 'blt' and blt) or which == 'any':
                    if bv is None or v > bv: bv, bl = v, SHORTF[k] + ((', ' + e.split()[0].lower().replace('blitter', 'blt') + ' edges') if e else '')
        return bv, bl
    def rt(a, b): return (a / b) if a and b else None
    def fx(v, n=2): return '-' if v is None else '%.*f' % (n, v)
    def qtable(cols, rows):
        need(14 + 12 * len(rows), T0)
        pg = state['pg']; y = state['y']
        pg.r(34, y - 4, W - 68, 14, (0.86, 0.89, 0.95))
        for t, x in cols: pg.t(x, y, t, 7.5, True)
        y -= 13
        for i, r in enumerate(rows):
            if i % 2: pg.r(34, y - 3, W - 68, 12, (0.93, 0.94, 0.96))
            for (t, x), v in zip(cols, r): pg.t(x, y, v, 7.5)
            y -= 12
        state['y'] = y - 8
    para('The questions, answered from the figures that follow (free-running frames a second; each machine\'s best '
         'configuration where it says so). The test-by-test pages and the summary give every figure behind them.', T0, 9)
    for nt in notes: para(nt, T0, 8.5, (0.7, 0.15, 0.1))
    # 1. the blitter and 3D
    head('1. Can the blitter accelerate 3D on the STE and the Amiga?', T0)
    rows = []; rs, ra, rf = [], [], []
    for v in V3:
        sc, sb = best(v, 'S', 'cpu')[0], best(v, 'S', 'blt')[0]; ac, ab = best(v, 'A', 'cpu')[0], best(v, 'A', 'blt')[0]
        fc, fb = (best(v, 'F', 'cpu')[0], best(v, 'F', 'blt')[0]) if has_f else (None, None)
        rs.append(rt(sb, sc)); ra.append(rt(ab, ac)); rf.append(rt(fb, fc))
        rows.append([v, fx(sc, 1), fx(sb, 1), fx(rt(sb, sc)), fx(ac, 1), fx(ab, 1), fx(rt(ab, ac))] + ([fx(rt(fb, fc))] if has_f else []))
    qtable([('View', 40), ('STE CPU', 120), ('STE blitter', 175), ('x', 238), ('A500 CPU', 278), ('A500 blitter', 340), ('x', 405)]
           + ([('fast x', 450)] if has_f else []), rows)
    gs, ga, gf = gm(rs), gm(ra), gm(rf)
    para('Each view\'s best all-CPU drawing (a CPU fill, the cube\'s edges by the CPU) against its best with a blitter '
         'fill (the cube\'s edges by whichever method was fastest with it). %s' % (
         ('Yes on both: the blitter makes the STE %s times and the A500 %s times faster on average%s. ' % (fx(gs), fx(ga),
          (' (the A500 with fast RAM %s times)' % fx(gf)) if gf else '')) if gs and ga and gs > 1.05 and ga > 1.05 else
         ('On average the STE\'s blitter gives %s times its CPU, the A500\'s %s times. ' % (fx(gs), fx(ga))) if gs or ga else
         'There are not yet figures from both machines. ') +
         'The blitter wins where the spans are long (the big views, the cube\'s faces); with many small polygons (the torus, '
         'the road) each blit\'s set-up eats into it - on the A500 its line mode and area fill avoid the per-span set-up.', T0)
    # 2. the clock
    head('2. Does the STE\'s higher clock (8.0 against 7.09 MHz) help at all?', T0)
    cr = []
    for n in (40, 160, 255): cr.append(rt(_free(am.get(('Lines', 'CPU', n, 0))), _free(st.get(('Lines', 'CPU', n, 0)))))
    for v in V3: cr.append(rt(best(v, 'A', 'cpu')[0], best(v, 'S', 'cpu')[0]))
    gc = gm(cr)
    live = [t for t in TT if t['pre']]
    def mms(M, i):
        v = [_ms(_free(next(iter(t[M].values()), None)), _free(t['pre'][i])) for t in live if t[M]]
        v = [x for x in v if x is not None]
        return sum(v) / len(v) if v else None
    ms_s, ms_a, ms_f = mms('S', 0), mms('A', 1), mms('F', 2) if has_f else None
    para('The same CPU code on both (the lines, and each 3D view\'s best all-CPU drawing): the A500 runs at %s of the '
         'STE\'s speed on average - the clocks alone would give 0.89 (7.09 / 8.0). %sThe maths without precalculation (the '
         'live views: the live frame\'s time less the precalculated one\'s): the STE %s ms a frame, the A500 %s ms%s. %s'
         % (fx(gc), ('So yes: the STE\'s clock shows wherever the CPU does the work. ' if gc and gc < 0.97 else
                     'The STE\'s clock advantage is not showing: the A500 keeps up. ' if gc else ''),
            fx(ms_s, 1), fx(ms_a, 1), (', the A500 in fast RAM %s ms' % fx(ms_f, 1)) if ms_f is not None else '',
            'Where the blitter does the drawing the clock matters less: what decides it is how much the blitter does per '
            'bus cycle, and whether the CPU can work while it runs.'), T0)
    # 3. the best fill
    head('3. How much faster is the optimal fill on each machine - against each other, and against the CPU?', T0)
    rows = []; ab_s = []
    for v in V3:
        (sv, sl), (av, al) = best(v, 'S', 'any'), best(v, 'A', 'any')
        sc, ac = best(v, 'S', 'cpu')[0], best(v, 'A', 'cpu')[0]
        ab_s.append(rt(av, sv))
        rows.append([v, sl[:32], fx(sv, 1), fx(rt(sv, sc)), al[:32], fx(av, 1), fx(rt(av, ac)), fx(rt(av, sv))])
    qtable([('View', 40), ('STE best', 100), ('fps', 222), ('x CPU', 250), ('A500 best', 290), ('fps', 412), ('x CPU', 440),
            ('A/S', 490)], rows)
    gb = gm(ab_s)
    para('"x CPU": the best over the same machine\'s best all-CPU drawing; A/S: the A500\'s best over the STE\'s best. '
         'On average the A500\'s best is %s times the STE\'s best.' % fx(gb), T0)
    # 4. fast RAM and the buses
    head('4. Do fast RAM and the A500\'s concurrent buses close the clock gap?', T0)
    if has_f:
        fc = []
        for n in (40, 160, 255): fc.append(rt(_free(af.get(('Lines', 'CPU', n, 0))), _free(st.get(('Lines', 'CPU', n, 0)))))
        for v in V3: fc.append(rt(best(v, 'F', 'cpu')[0], best(v, 'S', 'cpu')[0]))
        gfc = gm(fc)
        fb = [rt(best(v, 'F', 'any')[0], best(v, 'S', 'any')[0]) for v in V3]
        fa = [rt(best(v, 'F', 'any')[0], best(v, 'A', 'any')[0]) for v in V3]
        gfb, gfa = gm(fb), gm(fa)
        para('With its code, tables and frames in fast RAM the 68000 no longer waits for the display and the blitter on the '
             'chip bus, and the blitter works on while the CPU does the next frame\'s maths. All-CPU drawing: the A500 in fast '
             'RAM %s times the STE (in chip / slow RAM %s; the clocks alone 0.89). Each machine\'s best drawing: the A500 in fast RAM '
             '%s times the STE, %s times itself without fast RAM. The live maths: %s ms a frame against the STE\'s %s ms. %s'
             % (fx(gfc), fx(gc), fx(gfb), fx(gfa), fx(ms_f, 1), fx(ms_s, 1),
                ('So yes: fast RAM and the parallel buses more than make up the 13%% clock gap.' if gfc and gfc >= 1.0 else
                 'They narrow the gap but do not close it: the STE\'s faster clock still tells on CPU work.' if gfc and gfc > gc else
                 'They do not close it.' if gfc else '')), T0)
    else:
        para('No fast-RAM figures in these results: run ./run_amiga.sh (both runs) or ./run_amiga.sh fast. The fast run '
             'boots with FASTFIRST, which puts the fast RAM first in exec\'s list (Kickstart 1.3 lists the slow RAM first, '
             'so without it AmigaDOS loads the code into the slow RAM - still on the chip bus).', T0)
    # the full-screen fill
    FT = {fillk(t): t for t in TT if t['kind'].startswith('fl')}
    if FT:
        sv, sl, av, al = None, '', None, ''
        for k, t in FT.items():
            v = _free(t['S'].get('')); a = _free(t['A'].get(''))
            if v and (sv is None or v > sv): sv, sl = v, SHORTF[k] if k < 10 else FILLN[k]
            if a and (av is None or a > av): av, al = a, SHORTF[k] if k < 10 else FILLN[k]
        lk = [(FILLN[k], rt(_free(FT[k]['A'].get('')), _free(FT[k]['S'].get('')))) for k in (0, 1, 7, 8, 10, 11) if k in FT]
        head('5. A full-screen fill with ragged edges - the STE blitter\'s best case: does it win?', T0)
        para('One rectangle nearly the size of the screen, its edges inside a word: the STE\'s blitter writes the middle words '
             'without reading anything. Best: the STE %s fps (%s), the A500 %s fps (%s): the A500 %s times the STE. Like for like '
             '(A500 over STE): %s.%s'
             % (fx(sv, 1), sl, fx(av, 1), al, fx(rt(av, sv)), ', '.join('%s %s' % (n, fx(r)) for n, r in lk),
                (' The A500 in fast RAM: best %s fps.' % fx(max([_free(t['F'].get('')) or 0 for t in FT.values()]) or None, 1)) if has_f else ''), T0)
    # flip, zoom, rotate
    IT = [t for t in TT if t['kind'].startswith('img')]
    if IT:
        head('6. Flip, zoom, rotate, shrink and light - the STE\'s smudge against the A500', T0)
        parts = []
        for t in IT:
            sc, ss, ac = _free(t['S'].get('CPU')), _free(t['S'].get('smudge')), _free(t['A'].get('CPU'))
            ab = _free(t['A'].get('blitter'))
            fc = _free(t['F'].get('CPU')) if has_f else None
            parts.append('%s: the STE %s fps by smudge (%s by its CPU), the A500 %s by its CPU%s%s - smudge %s times the A500\'s best'
                         % (t['name'].split(', ')[1], fx(ss, 1), fx(sc, 1), fx(ac, 1), (' (%s in fast RAM)' % fx(fc, 1)) if fc else '',
                            (', %s by its blitter' % fx(ab, 1)) if ab else '', fx(rt(ss, max(ac or 0, ab or 0) or None))))
        para('The halftone RAM as a lookup table, chosen by 4 source pixels for every word: something the A500\'s blitter '
             'cannot do. The A500 answers with its CPU, and with its blitter: the rotation by line mode (the HRM\'s RotateBits), the '
             'zoom and shrink by column blits - two copies of the source, A masked and B shifted, a constant mask in C - '
             'spreading the bits out or packing them in 4, 2, 1 at a time. The light is smudge with span fills: a 192 x 128 pool '
             'of dithered light (16 levels, one a word, from a moving map of levels), the STE\'s 16 blits (4 planes, the 4 '
             'row phases of a 4 x 4 ordered dither) against a CPU loop on both. ' + '; '.join(parts) + '.', T0)
    # 5. the 6-plane display
    ER = ehb_rows()
    def ehb_mean(D, kind):
        v = [rt(_free(D.get(k6)), _free(D.get(k4))) for _, k4, k6, kk in ER if kk == kind]
        return gm(v)
    ec, eb = ehb_mean(am, 'cpu'), ehb_mean(am, 'blt')
    if ec or eb:
        efc, efb = (ehb_mean(af, 'cpu'), ehb_mean(af, 'blt')) if has_f else (None, None)
        head('7. What does a 6-plane (extra half-brite) display cost the A500, drawing still into 4 planes?', T0)
        para('Planes 5 and 6 switched on but blank (the same picture). In low resolution a 4-plane display\'s fetches fall '
             'in the memory slots the 68000 leaves free; planes 5 and 6 take 2 more of each 8 during the fetch of the 200 '
             'displayed lines - slots the 68000 (on the chip bus) and the blitter were using. '
             'The 6-plane rate over the 4-plane one, on average: drawing by the CPU %s, by the blitter %s with the code in '
             'chip / slow RAM%s. %s'
             % (fx(ec), fx(eb), ('; with the code in fast RAM: the CPU %s, the blitter %s' % (fx(efc), fx(efb))) if efc or efb else '',
                'Fast RAM shields the 68000\'s own work (only its screen writes still go to chip RAM); the blitter has no '
                'such escape - every blit runs in chip RAM.'), T0)
    # 5b. the blitter nasty
    NR = nasty_rows()
    nc = gm([rt(_free(am.get(k1)), _free(am.get(k0))) for _, k0, k1 in NR])
    nf = gm([rt(_free(af.get(k1)), _free(af.get(k0))) for _, k0, k1 in NR]) if has_f else None
    if nc or nf:
        head('8. Blitter nice or nasty - and does fast RAM change which is better?', T0)
        para('Nice (the default, and every other test) against nasty (BLTPRI). The Hardware Reference Manual: nice lets a '
             '68000 that has waited for the chip bus have a cycle, nasty keeps the bus for the blitter. The WinUAE developer\'s '
             'findings (on EAB) say it is less simple: the blitter\'s idle cycles (in fills, line mode, and '
             'between channels) go to the 68000 whether nasty is set or not, so how much the bit matters depends on the blit. '
             'These figures come from the emulator named above - FS-UAE\'s core is WinUAE 3.3 (2016), before later '
             'refinements of this timing - so check them in a current WinUAE or on a real A500. The blitter fills run both '
             'ways; the nasty rate over the nice one, on average: %s with the code in chip / slow RAM%s. %s'
             % (fx(nc), (', %s with it in fast RAM' % fx(nf)) if nf else '',
                'With the code in chip RAM the 68000 needs the bus for every instruction fetch; in fast RAM only for the '
                'screen and the blitter\'s registers (the busy-wait\'s DMACONR reads among them) - so how often it competes '
                'with the blitter changes, and so may which mode is better.'), T0)
    # 5. the pattern
    P8 = {t['name'].split(',')[0]: t for t in TT if t['kind'][-1] == '8' and not t['pre']}
    P9 = {t['name'].split(',')[0]: t for t in TT if t['kind'][-1] == '9' and not t['pre']}
    def bb(D): return _best(list(D.values())) if D else None
    pr = [rt(max(bb(P8[v]['A']) or 0, bb(P9[v]['A']) if v in P9 else 0) or None, bb(P8[v]['S'])) for v in P8]
    if any(pr):
        head('9. Does the STE\'s halftone win the pattern fill?', T0)
        won = sum(1 for x in pr if x and x < 0.95)
        para('The STE\'s blitter fills a pattern from its halftone RAM with no source read; the A500 reads the pattern by DMA '
             '(B) as well as the screen (C). The A500\'s best pattern fill is %s times the STE\'s halftone on average: the STE '
             'faster in %d of %d views.' % (fx(gm(pr)), won, len([x for x in pr if x])), T0)
    SH = [t for t in TT if t['kind'] in ('shc', 'sht')]
    if SH:
        head('10. Smudge shading: does the STE win at last?', T0)
        parts = []
        for t in SH:
            ss, sc = _free(t['S'].get('blitter')), _free(t['S'].get('CPU'))
            ab = _best([t['A'].get('CPU'), t['A'].get('blitter')])
            parts.append('%s %s' % (t['name'].replace('Shaded ', '').replace('Shading, ', ''), fx(rt(_best([t['S'].get('CPU'), t['S'].get('blitter'), t['S'].get('hybrid')]), ab))))
        para('A light level at each corner, stepped along the edges and the rows, dithered. By word: the STE\'s CPU / blitter hybrid '
             '(the CPU sets each row up from tables, the blitter draws it by smudge: the source stepping through a table of levels by '
             'SRC_XINC, the level the source word\'s nibble, the halftone RAM the dither) against the A500\'s CPU; by row: both '
             'blitters, the row\'s words as a pattern (the STE\'s halftone lines, the A500\'s BLTBDAT). STE best over A500 best: '
             + '; '.join(parts) + '.', T0)
    # 11. the smudge mode: every STE test that uses it, against the A500's best
    SM = []
    for t in TT:
        k = 'Smudge' if t['kind'] == 'lines' else 'smudge' if t['kind'].startswith('img') else 'hybrid' if t['kind'] in ('shc', 'sht') else None
        if not k or not t['S'].get(k): continue
        sv = _free(t['S'][k]); a_ = _best([t['A'].get(x) for x in t['A']]); f_ = _best([t['F'].get(x) for x in t['F']]) if has_f else None
        if sv and a_: SM.append((rt(sv, a_), t['name'], sv, a_, f_))
    if SM:
        SM.sort(key=lambda r: -r[0])
        head('11. The smudge mode: where it wins, where it loses', T0)
        won = [r for r in SM if r[0] > 1.05]; lost = [r for r in SM if r[0] < 0.95]
        para('Every STE test drawn with the blitter\'s smudge mode (the halftone line chosen by the skewed source word\'s low 4 '
             'bits: a 16-entry lookup for every word), against the A500\'s best at the same test. It wins %d of %d, loses %d. The '
             'biggest wins: %s. Where it wins there is a lookup to do, which the A500\'s blitter cannot: its CPU does it. %s'
             % (len(won), len(SM), len(lost), ', '.join('%s %s' % (r[1], fx(r[0])) for r in SM[:3]),
                ('The losses: %s - where the A500\'s blitter has an answer of its own (its line mode, RotateBits).'
                 % ', '.join('%s %s' % (r[1], fx(r[0])) for r in lost)) if lost else 'It loses none.'), T0)
        cols = [('Test (free-running fps)', 40), ('STE smudge', 290), ('A500 best', 360)] + ([('A500 fast', 425)] if has_f else []) + [('STE/A500', 495)]
        need(14, T0); pg = state['pg']; y = state['y']
        pg.r(34, y - 4, W - 68, 14, (0.86, 0.89, 0.95))
        for t_, x in cols: pg.t(x, y, t_, 7.5, True)
        state['y'] = y - 13
        for i, (r, nm, sv, a_, f_) in enumerate(SM):
            need(12, T0); pg = state['pg']; y = state['y']
            if i % 2: pg.r(34, y - 3, W - 68, 12, (0.93, 0.94, 0.96))
            row = [nm, fx(sv, 1), fx(a_, 1)] + ([fx(f_, 1)] if has_f else []) + [fx(r)]
            for (t_, x), v_ in zip(cols, row): pg.t(x, y, v_, 7.5, x == 495, (0.1, 0.45, 0.15) if x == 495 and r > 1.05 else (0.6, 0.15, 0.1) if x == 495 and r < 0.95 else (0.1, 0.1, 0.12))
            state['y'] = y - 12
    if ec or eb:
        TE = 'the A500: 4 planes against 6 (EHB)'
        new_page(TE)
        para('The A500 alone (the STE has no 6-plane mode): each configuration with the display\'s planes 5 and 6 switched '
             'on (blank: the same picture, the drawing still into 4 planes), against the same with 4 planes. Free-running '
             'frames a second; 6/4 the 6-plane rate over the 4-plane one.', TE, 8.5)
        cols = [('Test', 40), ('chip 4', 250), ('chip 6', 290), ('6/4', 330)] + ([('fast 4', 380), ('fast 6', 420), ('6/4', 460)] if has_f else [])
        need(14, TE); pg = state['pg']; y = state['y']
        pg.r(34, y - 4, W - 68, 14, (0.86, 0.89, 0.95))
        for t, x in cols: pg.t(x, y, t, 7.5, True)
        state['y'] = y - 13
        for i, (nm, k4, k6, kk) in enumerate(ER):
            need(12, TE); pg = state['pg']; y = state['y']
            a4, a6 = _free(am.get(k4)), _free(am.get(k6)); f4, f6 = _free(af.get(k4)), _free(af.get(k6))
            row = [nm, fx(a4, 1), fx(a6, 1), fx(rt(a6, a4))] + ([fx(f4, 1), fx(f6, 1), fx(rt(f6, f4))] if has_f else [])
            if i % 2: pg.r(34, y - 3, W - 68, 12, (0.93, 0.94, 0.96))
            for (t, x), v in zip(cols, row): pg.t(x, y, v, 7.5)
            state['y'] = y - 12
            lines.append('EHB %-40s chip %s -> %s  fast %s -> %s' % (nm, fx(a4, 1), fx(a6, 1), fx(f4, 1), fx(f6, 1)))
        state['y'] -= 8
        # graphs: each configuration - the STE (4 planes, its only mode), the A500 with 4 planes and with 6, in chip /
        # slow RAM and in fast RAM
        head('Graphs: 4 planes against 6, chip / slow and fast RAM, the STE alongside', TE)
        para('Each configuration: the STE (blue), the A500 with 4 planes (red) and 6 (dark red) with its code in chip / slow '
             'RAM, and in fast RAM with 4 (orange) and 6 (dark orange). Where the STE runs the same test it is drawn too (its '
             'fill 3 is its own XOR blitter fill, the A500\'s its area fill).', TE, 8, GREYT)
        for nm, k4, k6, kk in ER:
            sd = st.get(k4)
            items = ([('STE', sd, STE_C)] if sd else []) + [('A500 4 planes', am.get(k4), A500_C), ('A500 6 planes', am.get(k6), EHB_C)]
            if has_f: items += [('A500 fast 4 planes', af.get(k4), FAST_C), ('A500 fast 6 planes', af.get(k6), FASTEHB_C)]
            def blk(nm=nm, items=items):
                state['pg'].t(40, state['y'], nm, 9, True); state['y'] -= 13
                bars(items, TE)
            keep(blk, TE)
    if nc or nf:
        TN = 'the A500: the blitter nice against nasty'
        if not (ec or eb): new_page(TN)
        head('The blitter nice against nasty (BLTPRI)', TN)
        cols = [('Test', 40), ('chip nice', 250), ('nasty', 298), ('n/n', 340)] + ([('fast nice', 380), ('nasty', 428), ('n/n', 470)] if has_f else [])
        need(14, TN); pg = state['pg']; y = state['y']
        pg.r(34, y - 4, W - 68, 14, (0.86, 0.89, 0.95))
        for t, x in cols: pg.t(x, y, t, 7.5, True)
        state['y'] = y - 13
        for i, (nm, k0, k1) in enumerate(NR):
            need(12, TN); pg = state['pg']; y = state['y']
            a0, a1 = _free(am.get(k0)), _free(am.get(k1)); f0, f1 = _free(af.get(k0)), _free(af.get(k1))
            row = [nm, fx(a0, 1), fx(a1, 1), fx(rt(a1, a0))] + ([fx(f0, 1), fx(f1, 1), fx(rt(f1, f0))] if has_f else [])
            if i % 2: pg.r(34, y - 3, W - 68, 12, (0.93, 0.94, 0.96))
            for (t, x), v in zip(cols, row): pg.t(x, y, v, 7.5)
            state['y'] = y - 12
            lines.append('NASTY %-40s chip %s -> %s  fast %s -> %s' % (nm, fx(a0, 1), fx(a1, 1), fx(f0, 1), fx(f1, 1)))
        state['y'] -= 8
        # graphs: each configuration - the STE as the baseline, the A500's blitter nice and nasty, chip / slow and fast RAM
        head('Graphs: the blitter nice against nasty, chip / slow and fast RAM, the STE as the baseline', TN)
        para('Each configuration: the STE (blue: the baseline - the same test where it has one; for fill 3 its own XOR '
             'blitter fill, the A500\'s area fill), the A500 nice (red) and nasty (purple) with its code in chip / slow '
             'RAM, and in fast RAM nice (orange) and nasty (light purple).', TN, 8, GREYT)
        for nm, k0, k1 in NR:
            sd = st.get(k0)
            items = ([('STE', sd, STE_C)] if sd else []) + [('A500 nice', am.get(k0), A500_C), ('A500 nasty', am.get(k1), NAS_C)]
            if has_f: items += [('A500 fast nice', af.get(k0), FAST_C), ('A500 fast nasty', af.get(k1), FASTNAS_C)]
            def blk(nm=nm, items=items):
                state['pg'].t(40, state['y'], nm, 9, True); state['y'] -= 13
                bars(items, TN)
            keep(blk, TN)
    # FXLAB's effects: each machine's blitter and CPU versions, best against best, without and with rasters
    FXT = [t for t in TT if t['kind'] in ('fx', 'fxr')]
    if any(_best(t['S'].values()) or _best(t['A'].values()) for t in FXT):
        TF_ = 'FXLAB\'s effects, A500 vs STE'
        new_page(TF_)
        para('FXLAB\'s effects, the same frames on both machines: each by its blitter and by its CPU alone (free-running '
             'frames a second). Best: each machine\'s faster method; A/S its A500 best over the STE best (green: the A500 '
             '5% or more faster, red: the STE). The rasters: colours 1-15 changed every 2 lines over the effect - the STE by '
             'Timer B, halting its blitter; the A500 by its copper.', TF_, 8.5)
        for ras in (0, 1):
            head('With rasters' if ras else 'Without rasters', TF_, 10)
            cols = [('Effect', 40), ('STE blt', 168), ('STE CPU', 210), ('A500 blt', 254), ('A500 CPU', 298)] + \
                   ([('fast best', 344)] if has_f else []) + [('A/S', 392)] + ([('F/S', 425)] if has_f else []) + [('best', 458)]
            need(14, TF_); pg = state['pg']; y = state['y']
            pg.r(34, y - 4, W - 68, 14, (0.86, 0.89, 0.95))
            for t_, x in cols: pg.t(x, y, t_, 7.5, True)
            state['y'] = y - 13
            for i, t in enumerate(t for t in FXT if (t['kind'] == 'fxr') == bool(ras)):
                S_, A_, F_ = t['S'], t['A'], t['F']
                bs, ba, bf = _best(S_.values()), _best(A_.values()), _best(F_.values())
                r = rt(ba, bs); rf = rt(bf, bs)
                win = '-' if r is None else 'A500' if r >= 1.05 else 'STE' if r <= 0.95 else 'level'
                row = [t['name'].replace(' + rasters', ''), fx(_free(S_.get('blitter')), 1), fx(_free(S_.get('CPU')), 1),
                       fx(_free(A_.get('blitter')), 1), fx(_free(A_.get('CPU')), 1)] + ([fx(bf, 1)] if has_f else []) + \
                      [fx(r)] + ([fx(rf)] if has_f else []) + [win]
                need(12, TF_); pg = state['pg']; y = state['y']
                if i % 2: pg.r(34, y - 3, W - 68, 12, (0.93, 0.94, 0.96))
                for (t_, x), v_ in zip(cols, row):
                    c = (0.1, 0.45, 0.15) if (t_ == 'A/S' and r and r >= 1.05) else (0.6, 0.15, 0.1) if (t_ == 'A/S' and r and r <= 0.95) else (0.1, 0.1, 0.12)
                    pg.t(x, y, v_, 7.5, t_ == 'A/S', c)
                state['y'] = y - 12
                lines.append('FX%s %-28s STE blt %s CPU %s | A500 blt %s CPU %s%s | A/S %s'
                             % ('+R' if ras else '  ', row[0], row[1], row[2], row[3], row[4], (' fast best %s' % fx(bf, 1)) if has_f else '', fx(r)))
            state['y'] -= 6
        def wins(sel):
            w = [0, 0, 0]
            for t in FXT:
                if t['kind'] != sel: continue
                bs, ba = _best(t['S'].values()), _best(t['A'].values())
                if bs and ba: w[0 if ba / bs >= 1.05 else 1 if ba / bs <= 0.95 else 2] += 1
            return w
        w0, w1 = wins('fx'), wins('fxr')
        para('Fastest against fastest: without rasters the A500 wins %d, the STE %d, %d level; with rasters the A500 %d, the '
             'STE %d, %d level.' % (*w0, *w1), TF_, 9)
        lines.append('FX fastest against fastest: plain A500 %d / STE %d / level %d; rasters A500 %d / STE %d / level %d' % (*w0, *w1))
    T1 = 'test by test, A500 vs STE'
    nq = len(pages)
    new_page(T1)
    para('The bars: free-running frames a second (solid; the STE blue, the A500 red%s) and synced (the thin light bar '
         'under it), each test scaled to its own fastest. Each test below: what it draws, the frame rates (free-running, '
         'synced in brackets), and the comparison - like for like (CPU with CPU, blitter with blitter) and each '
         'machine\'s best. A ratio is frames a second over frames a second; "level" means within 5%%. A frame more or '
         'less in the 5 s measured moves a figure by about 0.4%%, so small differences are noise.'
         ' Where the A500 also ran the test with a 6-plane (EHB) display or with the blitter nasty, those bars follow its '
         'own: 6 planes dark red (in fast RAM dark orange), nasty purple (in fast RAM light purple). FXLAB\'s effects: '
         'each method without rasters, then with them (the darker bar under it), on the same graph.'
         % (', the A500 with its code in fast RAM orange' if has_f else ''), T1)
    rows = []; rkind = []
    lines.append(''); lines.append('Test by test')
    TTL = tests(st, am, af)
    RAS = {t['name'][:-10]: t for t in TTL if t['kind'] == 'fxr'}     # (an effect's rasters: on its own graph)
    for t in TTL:
        name, kind, S_, A_, F_ = t['name'], t['kind'], t['S'], t['A'], t['F']
        res = {}
        if kind == 'fxr':                                   # (drawn with the effect without rasters, above)
            bs, ba, bf = _best(S_.values()), _best(A_.values()), _best(F_.values())
            rows.append((name, bs, ba, bf)); rkind.append(kind)
            lines.append('%-40s STE best %6s  A500 best %6s  fast %6s' % (name, _fps(bs), _fps(ba), _fps(bf)))
            continue
        tr = RAS.get(name) if kind == 'fx' else None
        def block():
            head(name + (', without and with rasters' if tr else ''), T1, 10)
            grp = 'image' if kind.startswith('img') else 'fill' if kind.startswith('fl') else ('pattern' + kind[-1]) if kind[-1] in '789' else kind if kind.startswith('cube') else kind.rstrip('0123456')
            if grp != state.get('grp'):                         # (what the test draws: once for its group)
                para(WHY.get(grp) if grp.startswith('pattern') else (WHY.get(kind) or WHY.get(grp)), T1, 8, (0.35, 0.35, 0.42)); state['grp'] = grp
            fig = lambda who, D: '; '.join(('%s %s %s (%s)' % (who, k, _fps(_free(d)), _fps((d or {}).get('sync')))).replace('  ', ' ')
                                           for k, d in D.items())
            figs = (fig('STE', S_) if S_ else 'STE: no equivalent') + '. ' + fig('A500', A_)
            if has_f: figs += '. ' + fig('A500 fast', F_)
            if tr:
                figs += '. With rasters: ' + fig('STE', tr['S']) + '. ' + fig('A500', tr['A']) + (('. ' + fig('A500 fast', tr['F'])) if has_f else '')
            para(figs, T1)
            def extra(D, who, c, cx, cn):            # the A500's figures with the display's 6 planes and the blitter nasty
                out = []
                for k, key in t['AK'].items():
                    lab = (who + ' ' + k) if k else who
                    out.append((lab, D.get(key), c))
                    ke, kn = (key[0] + ' EHB',) + tuple(key[1:]), (key[0] + ' nasty',) + tuple(key[1:])
                    if D.get(ke): out.append((lab + ', 6 planes', D[ke], cx))
                    if D.get(kn): out.append((lab + ', nasty', D[kn], cn))
                return out
            if tr:                                      # each method without rasters, then with (darker)
                its = []
                for who, D0, D1, c, cr in (('STE', S_, tr['S'], STE_C, STER_C), ('A500', A_, tr['A'], A500_C, A500R_C)) + \
                        ((('A500 fast', F_, tr['F'], FAST_C, FASTR_C),) if has_f else ()):
                    for m in ('blitter', 'CPU'):
                        its += [('%s %s' % (who, m), D0.get(m), c), ('%s %s + rasters' % (who, m), D1.get(m), cr)]
                bars(its, T1)
            else:
                bars([('STE ' + k if k else 'STE', d, STE_C) for k, d in S_.items()] + extra(am, 'A500', A500_C, EHB_C, NAS_C) +
                     (extra(af, 'A500 fast', FAST_C, FASTEHB_C, FASTNAS_C) if has_f else []), T1)
            out = []
            def vs(D, who):
                if kind == 'lines':
                    out.append(_verdict(_free(D['CPU']), _free(S_['CPU']), 'CPU against CPU', who))
                    out.append(_verdict(_free(D['Blitter']), _best([S_['Blitter'], S_['Smudge']]), 'Blitter against the STE\'s best', who))
                elif kind.startswith('cube') or kind.startswith('bigcube'):
                    if S_:
                        out.append(_verdict(_free(D['CPU edges']), _free(S_['CPU edges']), 'With CPU edges', who))
                        out.append(_verdict(_free(D['Blitter edges']), _best([S_['Blitter edges'], S_['Smudge edges']]),
                                            'With blitter edges (the STE\'s best of blitter and smudge)', who))
                elif kind in ('shc', 'sht'):
                    out.append(_verdict(_free(D.get('CPU')), _free(S_.get('CPU')), 'CPU against CPU', who))
                    out.append(_verdict(_best([D.get('CPU'), D.get('blitter')]), _best([S_.get('CPU'), S_.get('blitter'), S_.get('hybrid')]),
                                        'Best against best (the STE: the CPU / blitter hybrid by word, a pattern by row)', who))
                elif kind.startswith('img'):
                    out.append(_verdict(_free(D.get('CPU')), _free(S_.get('CPU')), 'CPU against CPU', who))
                    out.append(_verdict(_best([D.get('CPU'), D.get('blitter')]), _free(S_.get('smudge')),
                                        'Its best against the STE\'s smudge', who))
                elif kind in ('fx', 'fxr'):
                    out.append(_verdict(_free(D.get('blitter')), _free(S_.get('blitter')), 'Blitter against blitter', who))
                    out.append(_verdict(_free(D.get('CPU')), _free(S_.get('CPU')), 'CPU against CPU', who))
                    out.append(_verdict(_best(D.values()), _best(S_.values()), 'Best against best', who))
                elif S_:
                    out.append(_verdict(_free(D['']), _free(S_['']), 'The fill', who))
            vs(A_, 'the A500')
            if has_f: vs(F_, 'the A500 in fast RAM')
            if tr:                                      # the same with rasters, and what they cost each
                out.append('With rasters:')
                vs(tr['A'], 'the A500')
                if has_f: vs(tr['F'], 'the A500 in fast RAM')
                cost = []
                for who, D0, D1 in (('the STE', S_, tr['S']), ('the A500', A_, tr['A'])):
                    for m in ('blitter', 'CPU'):
                        a0, a1 = _free(D0.get(m)), _free(D1.get(m))
                        if a0 and a1: cost.append('%s %s %.2f' % (who, m, a1 / a0))
                if cost: out.append('With rasters over without: %s.' % ', '.join(cost))
            if kind == 'lines':
                g = ', '.join(x for x in (_gain(_free(A_['Blitter']), _free(A_['CPU']), 'the A500\'s'),
                                          _gain(_best([S_['Blitter'], S_['Smudge']]), _free(S_['CPU']), 'the STE\'s')) if x)
                if g: out.append('Blitter over CPU: %s.' % g)
            if has_f:
                fa = [(_free(F_[k]) / _free(A_[k])) for k in A_ if _free(F_.get(k)) and _free(A_.get(k))]
                if fa: out.append('Fast RAM over chip / slow: %s.' % ', '.join('%.2f' % x for x in fa))
            if t['pre']:
                ps, pa, pf = t['pre']
                ms = [(w, _ms(_free(d), _free(p))) for w, d, p in (('the STE', next(iter(S_.values()), None), ps),
                                                                   ('the A500', A_[''], pa), ('the A500 in fast RAM', F_[''], pf))]
                ms = ['%s %.1f ms' % (w, m) for w, m in ms if m is not None]
                if ms: out.append('The maths a frame (the live frame\'s time less the precalculated one\'s): %s.' % ', '.join(ms))
            para(' '.join(x for x in out if x), T1)
            res['b'] = (_best(S_.values()), _best(A_.values()), _best(F_.values()))
        keep(block, T1)
        bs, ba, bf = res['b']
        rows.append((name, bs, ba, bf)); rkind.append(kind)
        lines.append('%-40s STE best %6s  A500 best %6s  fast %6s' % (name, _fps(bs), _fps(ba), _fps(bf)))
    # ---- the summary
    T2 = 'summary and conclusions'
    new_page(T2)
    head('Every test: each machine\'s best (free-running frames a second)', T2)
    pg = state['pg']; y = state['y']
    cols = [('Test', 40), ('STE', 222), ('A500', 254), ('fast', 288), ('A/S', 320), ('F/S', 350), ('linear: STE, A500, fast', 382)]
    def thead(y):
        pg.r(34, y - 4, W - 68, 15, (0.86, 0.89, 0.95))
        for tt, x in cols: pg.t(x, y, tt, 8, True)
        return y - 14
    y = thead(y)
    for k, (name, bs, ba, bf) in enumerate(rows):
        rh = 12 if has_f else 10
        if y < 60:                                           # (on over the page: the head again)
            pg.t(382, y - 1, 'each row scaled to its fastest machine', 6.5, False, GREYT)
            new_page(T2); pg = state['pg']; y = thead(state['y'])
        r = (ba / bs) if bs and ba else None; rf = (bf / bs) if bs and bf else None
        if k % 2: pg.r(34, y - rh + 7, W - 68, rh, (0.93, 0.94, 0.96))
        for (tt, x), v in zip(cols, [name, _fps(bs), _fps(ba), _fps(bf), '-' if r is None else '%.2f' % r,
                                     '-' if rf is None else '%.2f' % rf]): pg.t(x, y, v, 7)
        top, BW = max(bs or 0, ba or 0, bf or 0), 170
        if top:
            hb = 2.6 if has_f else 3.2
            for j, (v, c) in enumerate(((bs, STE_C), (ba, A500_C), (bf, FAST_C))):
                if v: pg.r(382, y + 4.5 - j * (hb + 0.4), BW * v / top, hb, c)
        y -= rh
    pg.t(382, y - 1, 'each row scaled to its fastest machine', 6.5, False, GREYT)
    y -= 8
    state['y'] = y - 10
    # the jobs: what a program needs drawn, whatever the method - a view filled solid, with a stencil or a pattern, a
    # number of lines, an image operation, a shading look, an effect. Each machine's fastest configuration for the job
    # against the other's: the A500 would fill the cube by its area fill where that beats its CPU XOR, the STE by its
    # blitter's, so a test like "Cube, XOR, CPU" is a method, not a job.
    def job(name, kd):
        if kd in ('lines', 'shc', 'sht', 'fx', 'fxr') or kd.startswith('img'): return name
        view = name.split(',')[0]; fn = name[len(view) + 2:]
        k = FILLN.index(fn) if fn in FILLN else -1
        return '%s, %s' % (view, 'stencil' if k in (4, 5, 6) else 'pattern' if k in (7, 8, 9, 11, 13) else 'solid fill')
    JB = {}
    for (name, bs, ba, bf), kd in zip(rows, rkind):
        j = JB.setdefault(job(name, kd), [group(kd), None, None, None])
        for i, v in enumerate((bs, ba, bf)):
            if v and (j[i + 1] is None or v > j[i + 1]): j[i + 1] = v
    jrows = [(nm, bs, ba, bf) for nm, (g, bs, ba, bf) in JB.items()]; jkind = [g for g, *_ in JB.values()]
    def tally(col, R=None, K=None):
        out = {}
        for (name, bs, ba, bf), g in zip(R or jrows, K or jkind):
            if K is None and R is not None: g = group(g)
            v = (ba, bf)[col]
            if not bs or not v: continue
            r = v / bs; g = out.setdefault(g, [0, 0, 0])
            g[0 if r >= 1.05 else 1 if r <= 0.95 else 2] += 1
        return out
    TA, TF = tally(0), tally(1)
    CA, CF = tally(0, rows, rkind), tally(1, rows, rkind)          # (each configuration on its own: methods, not jobs)
    def cnt(g): return '-' if not g else '%d / %d / %d' % tuple(g)
    def tot(D): return [sum(D[g][i] for g in D) for i in range(3)] if D else None
    def blk_count():
        head('Fastest against fastest: the jobs each machine wins', T2)
        para('Each job (a view filled solid, with a stencil or a pattern; a number of lines; an image operation; a shading '
             'look; an effect): the A500\'s fastest configuration for it against the STE\'s fastest (free-running), a win '
             'is 5%% or more faster, the rest level. A500 / STE / level. The last row counts every configuration on its own '
             '(a method against the same method, such as the cube by the CPU\'s XOR fill) - not the real measure: a program '
             'uses its fastest.' % (), T2, 8, GREYT)
        cols = [('Group', 40), ('A500 chip / slow', 230)] + ([('A500 fast RAM', 360)] if has_f else [])
        need(14, T2); pg = state['pg']; y = state['y']
        pg.r(34, y - 4, W - 68, 14, (0.86, 0.89, 0.95))
        for t_, x in cols: pg.t(x, y, t_, 8, True)
        y -= 13
        rws = [(g, TA.get(g), TF.get(g)) for g in GROUPS if g in TA or g in TF] + [('All jobs', tot(TA), tot(TF)),
               ('Every configuration (methods)', tot(CA), tot(CF))]
        for i, (g, a_, f_) in enumerate(rws):
            if i % 2: pg.r(34, y - 3, W - 68, 12, (0.93, 0.94, 0.96))
            bold = g == 'All jobs'
            pg.t(40, y, g, 8, bold); pg.t(230, y, cnt(a_), 8, bold)
            if has_f: pg.t(360, y, cnt(f_), 8, bold)
            y -= 12
        state['y'] = y - 8
    head('Every job: each machine\'s fastest (free-running frames a second)', T2)
    jcols = [('Job', 40), ('STE', 250), ('A500', 290), ('fast', 330), ('A/S', 372), ('F/S', 410), ('faster', 450)]
    def jhead():
        pg = state['pg']; y = state['y']; pg.r(34, y - 4, W - 68, 15, (0.86, 0.89, 0.95))
        for t_, x in jcols: pg.t(x, y, t_, 8, True)
        state['y'] = y - 14
    jhead()
    for i, (nm, bs, ba, bf) in enumerate(jrows):
        if state['y'] < 60: new_page(T2); jhead()
        pg = state['pg']; y = state['y']
        r = (ba / bs) if bs and ba else None; rf = (bf / bs) if bs and bf else None
        win = '-' if r is None else 'A500' if r >= 1.05 else 'STE' if r <= 0.95 else 'level'
        if i % 2: pg.r(34, y - 3, W - 68, 11, (0.93, 0.94, 0.96))
        for (t_, x), v in zip(jcols, [nm, _fps(bs), _fps(ba), _fps(bf) if has_f else '-', '-' if r is None else '%.2f' % r,
                                      '-' if rf is None else '%.2f' % rf, win]):
            c = (0.1, 0.45, 0.15) if v == 'A500' else (0.6, 0.15, 0.1) if v == 'STE' else (0.1, 0.1, 0.12)
            pg.t(x, y, v, 7, False, c)
        state['y'] = y - 11
        lines.append('JOB %-44s STE %6s  A500 %6s  fast %6s  %s' % (nm, _fps(bs), _fps(ba), _fps(bf), win))
    state['y'] -= 8
    keep(blk_count, T2)
    lines.append(''); lines.append('Fastest against fastest (A500 / STE / level)')
    for g in GROUPS + ['All jobs', 'Every configuration']:
        a_ = tot(TA) if g == 'All jobs' else tot(CA) if g == 'Every configuration' else TA.get(g)
        f_ = tot(TF) if g == 'All jobs' else tot(CF) if g == 'Every configuration' else TF.get(g)
        if a_ or f_: lines.append('%-26s chip / slow %-12s fast RAM %s' % (g, cnt(a_), cnt(f_)))
    # the conclusions, from the figures
    def gmean(v):
        v = [x for x in v if x]
        return math.exp(sum(math.log(x) for x in v) / len(v)) if v else None
    T = tests(st, am, af)
    def cpu_ratios(D_of):
        r = []
        for t in T:
            S_, D = t['S'], D_of(t)
            for kk, key in (('lines', 'CPU'), ('cube0', 'CPU edges'), ('cube2', 'CPU edges'), ('cube4', 'CPU edges'),
                            ('torus0', ''), ('torus2', ''), ('road0', ''), ('road2', '')):
                if t['kind'] == kk and _free(D.get(key)) and _free(S_.get(key)): r.append(_free(D[key]) / _free(S_[key]))
        return r
    best_r = [ba / bs for _, bs, ba, _ in jrows if bs and ba]          # (the jobs: each machine's fastest)
    best_f = [bf / bs for _, bs, _, bf in jrows if bs and bf]
    wins = sum(1 for r in best_r if r >= 1.05); losses = sum(1 for r in best_r if r <= 0.95); level = len(best_r) - wins - losses
    head('Conclusions', T2)
    if not best_r:
        para('There are not yet figures from both machines: run ../run.sh report on the STE side and run_amiga.sh (or the '
             'A500 disk) on the Amiga side, then compare.py.', T2)
    else:
        gc, gb = gmean(cpu_ratios(lambda t: t['A'])), gmean(best_r)
        n = 1
        para('%d. Overall, the real measure: each machine\'s fastest method against the other\'s, test by test - a program uses '
             'its machine\'s best for each job, so the A500 would never draw with a slower method where its blitter fill or '
             'line draw is faster (nor the STE). Averaged (geometric mean), the A500\'s best runs at %.2f times the STE\'s best. '
             'The count of tests each wins is only part of the story: of %d jobs with figures from both, the A500\'s best is '
             'faster in %d, the STE\'s in %d, and %d are level - a narrow win counts as much as a wide one, and a test where one '
             'machine has no good method counts as much as one at the heart of a game.' % (n, gb, len(best_r), wins, losses, level), T2); n += 1
        def rcost(D_of, m):                                 # the effects' rate with rasters over without (geometric mean)
            pl = {t['name']: t for t in T if t['kind'] == 'fx'}
            v = [_free(D_of(t).get(m)) / _free(D_of(pl[t['name'][:-10]]).get(m)) for t in T if t['kind'] == 'fxr'
                 and t['name'][:-10] in pl and _free(D_of(t).get(m)) and _free(D_of(pl[t['name'][:-10]]).get(m))]
            return gmean(v)
        rc = [(w, rcost(D_of, m)) for w, D_of, m in (('the STE\'s blitter versions', lambda t: t['S'], 'blitter'),
              ('its CPU versions', lambda t: t['S'], 'CPU'), ('the A500\'s blitter versions', lambda t: t['A'], 'blitter'),
              ('its CPU versions', lambda t: t['A'], 'CPU'))]
        rc = [(w, v) for w, v in rc if v]
        rmeas = (' Measured (the effects with rasters over without, on average): %s.' % ', '.join('%s %.2f' % (w, v) for w, v in rc)) if rc else ''
        para('%d. Rasters (colours changed down the screen): on the STE, Timer B interrupts the program every few lines, and to '
             'keep the change in the border while the blitter runs it has to halt the blitter and wait for the line end - so '
             'rasters cost the blitter\'s methods more than the CPU\'s (a colour change every 2 lines). The A500\'s copper makes the same changes from its own list by DMA - no '
             'interrupt, nothing halted, no wait - taking only a few bus cycles from the blitter: rasters cost it almost nothing.%s' % (n, rmeas), T2); n += 1
        if gc:
            para('%d. The 68000s alone, the code in chip / slow RAM (the same code on both: the CPU lines, span, XOR and stencil '
                 'fills): the A500 at %.2f of the STE on average. Against the clocks\' 0.89 (7.09 / 8 MHz), %s.' % (n, gc,
                 'the A500 loses more than its clock: its program shares the chip bus with the display and the blitter' if gc < 0.86
                 else ('the gap is the clock, near enough' if gc <= 0.92 else 'the A500 does better than its clock alone would give')), T2); n += 1
        if has_f and best_f:
            gfc = gmean(cpu_ratios(lambda t: t['F'])); gfb = gmean(best_f)
            fw = sum(1 for r in best_f if r >= 1.05); fl = sum(1 for r in best_f if r <= 0.95)
            gff = gmean([bf / ba for _, bs, ba, bf in jrows if ba and bf])
            verdict = ('yes: with its code off the chip bus the A500\'s 68000 more than makes up its slower clock' if gfc and gfc >= 1.05 else
                       'about: the A500\'s 68000 draws level with the STE\'s once its code is off the chip bus' if gfc and gfc > 0.95 else
                       'no: even off the chip bus the A500\'s 68000 stays behind the STE\'s')
            para('%d. Does fast RAM - no contention for the 68000, and the CPU working while the blitter does - make up for the '
                 'A500\'s lower clock? The CPU-only tests with the code in fast RAM: the A500 at %.2f of the STE (%s). Each '
                 'machine\'s best (blitter work included): the A500 in fast RAM at %.2f of the STE, faster in %d jobs and '
                 'slower in %d of %d. Fast RAM over the chip / slow RAM A500: %.2f times on average.'
                 % (n, gfc or 0, verdict, gfb, fw, fl, len(best_f), gff or 0), T2); n += 1
        hi = max(jrows, key=lambda r: (r[2] / r[1]) if r[1] and r[2] else 0); lo = min(jrows, key=lambda r: (r[2] / r[1]) if r[1] and r[2] else 9)
        if hi[1] and hi[2]: para('%d. The A500\'s biggest lead: %s, %.2f times the STE. The STE\'s biggest: %s, the A500 at %.2f.'
                                 % (n, hi[0], hi[2] / hi[1], lo[0], lo[2] / lo[1]), T2); n += 1
        ga = gmean([(_best([t['A'].get('Blitter'), t['A'].get('Blitter edges')]) or 0) / _free(t['A'].get('CPU') or t['A'].get('CPU edges'))
                    for t in T if (t['kind'] == 'lines' or t['kind'].startswith('cube')) and _free(t['A'].get('CPU') or t['A'].get('CPU edges'))])
        gs = gmean([(_best([t['S'].get('Blitter'), t['S'].get('Smudge'), t['S'].get('Blitter edges'), t['S'].get('Smudge edges')]) or 0) /
                    _free(t['S'].get('CPU') or t['S'].get('CPU edges')) for t in T if (t['kind'] == 'lines' or t['kind'].startswith('cube'))
                    and t['S'] and _free(t['S'].get('CPU') or t['S'].get('CPU edges'))])
        if ga and gs:
            para('%d. What each blitter buys its own machine (the lines, and the cube\'s edges): the A500\'s %.2f times its CPU, '
                 'the STE\'s %.2f times its CPU, on average.' % (n, ga, gs), T2); n += 1
        # the patterns: the STE's halftone (8) against the A500's B-source span (8) and its own mask + area (9)
        def pt(k):
            return {t['name'].split(',')[0]: t for t in T if t['kind'][-1] == str(k) and not t['pre']}
        P7, P8, P9 = pt(7), pt(8), pt(9)
        def best(D): return _best(list(D.values())) if D else None
        r8 = [best(P8[v]['A']) / best(P8[v]['S']) for v in P8 if best(P8[v]['A']) and best(P8[v]['S'])]
        rb = [max(best(P8[v]['A']) or 0, best(P9[v]['A']) if v in P9 else 0) / best(P8[v]['S']) for v in P8 if best(P8[v]['S']) and best(P8[v]['A'])]
        r7 = [best(P7[v]['A']) / best(P7[v]['S']) for v in P7 if best(P7[v]['A']) and best(P7[v]['S'])]
        rf = [max(best(P8[v]['F']) or 0, (best(P9[v]['F']) or 0) if v in P9 else 0) / best(P8[v]['S']) for v in P8 if best(P8[v]['S']) and best(P8[v].get('F', {}))]
        if r8:
            g8, gb, g7 = gmean(r8), gmean(rb), gmean(r7) if r7 else None
            won = sum(1 for x in rb if x < 0.95)
            para('%d. Pattern fills (does the STE\'s halftone win?): the blitters\' pattern spans like for like, the A500 %.2f times '
                 'the STE; the A500\'s best pattern fill (spans or its mask and area fill) %.2f times the STE\'s halftone; the STE '
                 'faster in %d of %d views%s%s. The halftone needs no source read - each span is a read and write of the screen '
                 'only - where the A500 reads B (the pattern) and C (the screen) by DMA for every word.'
                 % (n, g8, gb, won, len(rb), ('; by the CPU %.2f times' % g7) if g7 else '',
                    ('; the A500 in fast RAM, best %.2f times' % gmean(rf)) if rf else ''), T2); n += 1
        live = [(t['name'], t['S'], t['A'], t['F'], t['pre']) for t in T if t['pre']]
        def mean_ms(sel):
            v = [m for m in (sel(x) for x in live) if m is not None]
            return sum(v) / len(v) if v else None
        mst = mean_ms(lambda x: _ms(_free(next(iter(x[1].values()), None)), _free(x[4][0])))
        msa = mean_ms(lambda x: _ms(_free(x[2]['']), _free(x[4][1])))
        msf = mean_ms(lambda x: _ms(_free(x[3]['']), _free(x[4][2])))
        if mst or msa:
            para('%d. The maths without precalculation (the live views - the cube and torus, normal and big, and the road: the live frame\'s '
                 'time less the precalculated one\'s, on average): the STE %s, the A500 %s%s a frame. The muls and divs '
                 'are the same instructions on both: the difference is the clock, the bus and how much of it overlaps the '
                 'blitter.' % (n, '-' if mst is None else '%.1f ms' % mst, '-' if msa is None else '%.1f ms' % msa,
                               (', the A500 in fast RAM %.1f ms' % msf) if msf is not None else ''), T2); n += 1
        sync_a = sum(1 for t in T for d in t['A'].values() if d and (d.get('sync') or 0) >= 49.5)
        sync_s = sum(1 for t in T for d in t['S'].values() if d and (d.get('sync') or 0) >= 49.5)
        para('%d. Synced to the VBL (what a game or demo sees): %d A500 and %d STE configurations hold the full 50 fps.' % (n, sync_a, sync_s), T2); n += 1
        para('%d. How far to trust it: %s. Each figure is 5 s of drawing after 4 frames to settle, the same work on both '
             'machines, timed by each machine\'s own clock (the STE\'s 200 Hz timer, the A500\'s VBL). A real machine\'s '
             'figures can differ from an emulator\'s where the bus timing is modelled less than exactly; run the A500 disk on '
             'a real A500 to check.' % (n, 'Both from emulators' if 'real' not in (am_src or '').lower() and 'hardware' not in (st_src or '').lower()
                                        else 'At least one machine is real hardware (named at the top)'), T2)
    return pages[:nq], pages[nq:]

def page_3d(st, am, f, ratio, lines):
    pg = P(); W, H = 595, 842
    pg.r(0, H - 64, W, 64, (0.12, 0.16, 0.24))
    pg.t(40, H - 38, 'BlitBench 2', 22, True, (1, 1, 1)); pg.t(W - 63, H - 30, 'v' + VERSION, 8, False, (0.7, 0.76, 0.86)); pg.t(178, H - 38, 'the 3D views, A500 vs STE', 16, False, (0.85, 0.9, 1))
    pg.t(40, H - 54, 'the same precalculated frames (corners, faces, colours, order), drawn and filled each frame', 8.5, False, (0.7, 0.76, 0.86))
    y = H - 92
    pg.t(40, y, 'Frames a second, free-running (synced in brackets); A/S: the A500 over the STE', 9, False, (0.3, 0.3, 0.36)); y -= 22
    pair = lambda d: '%s (%s)' % (f(d.get('free')), f(d.get('sync')))
    # the cube: each fill, the edges by each method
    pg.t(40, y, 'Cube (outlined: the edges by the line method)', 11, True); y -= 16
    cols = [('Fill', 40), ('STE CPU', 140), ('STE blitter', 205), ('STE smudge', 275), ('A500 CPU', 345),
            ('A500 blitter', 410), ('A/S best', 490)]
    pg.r(34, y - 4, W - 68, 15, (0.86, 0.89, 0.95))
    for t, x in cols: pg.t(x, y, t, 8.5, True)
    y -= 17
    lines.append('')
    for k in range(10):
        s3 = [st.get(('Cube', m, 40, k), {}) for m in ('CPU', 'Blitter', 'Smudge')]
        a2 = [am.get(('Cube', m, 40, k), {}) for m in ('CPU', 'Blitter')]
        bs = max([d.get('free') or 0 for d in s3]) or None; ba = max([d.get('free') or 0 for d in a2]) or None
        row = [FILLN[k]] + [pair(d) for d in s3] + [pair(d) for d in a2] + [ratio(ba, bs)]
        if k % 2: pg.r(34, y - 4, W - 68, 13, (0.93, 0.94, 0.96))
        for (t, x), v in zip(cols, row): pg.t(x, y, v, 8.5)
        lines.append('Cube %-20s STE %s | A500 %s | A/S %s' % (FILLN[k], ' '.join(pair(d) for d in s3), ' '.join(pair(d) for d in a2), row[-1]))
        y -= 13
    for view in ('Torus', 'Road'):
        y -= 14
        pg.t(40, y, view + ' (a face at a time, far first)', 11, True); y -= 16
        cols = [('Fill', 40), ('STE', 160), ('A500', 260), ('A/S', 360), ('polygons a frame', 420)]
        pg.r(34, y - 4, W - 68, 15, (0.86, 0.89, 0.95))
        for t, x in cols: pg.t(x, y, t, 8.5, True)
        y -= 17
        for k in (0, 1, 2, 3, 7, 8, 9):
            sd = st.get((view, 'CPU', 40, k), {}); ad = am.get((view, 'CPU', 40, k), {})
            pol = ad.get('poly') or sd.get('poly')
            row = [FILLN[k], pair(sd), pair(ad), ratio(ad.get('free'), sd.get('free')), f(pol, 0)]
            if k % 2: pg.r(34, y - 4, W - 68, 13, (0.93, 0.94, 0.96))
            for (t, x), v in zip(cols, row): pg.t(x, y, v, 8.5)
            lines.append('%-5s %-20s STE %s | A500 %s | A/S %s' % (view, FILLN[k], row[1], row[2], row[3]))
            y -= 13
    y -= 14
    pg.t(40, y, 'The fills', 10, True); y -= 14
    for t in ['Span, CPU: each face\'s edges stepped into left / right tables (16.16), then a row at a time: the ends masked,',
              'the words between written whole (the STE two planes a long; the A500 a plane a word, its planes 40 bytes apart).',
              'Span, blitter: the same spans, a blit each. STE: the CPU puts the colour\'s plane words into the halftone RAM',
              'once a face; each span a blit of halftone only, the 4 planes as 4 rows. A500: A = the end masks, B = a 4-row',
              'block of the colour\'s plane words, D = AB + ~AC; height 4.',
              'XOR, CPU (both): an edge pixel a column in the planes of its faces\' colours XOR, then each row XORed into the',
              'next down the box (the torus and road: a face at a time through a 1-plane scratch, then under the colour).',
              'XOR / area, blitter. STE: the CPU\'s edges, then the blitter XORs each row into the next (one blit). A500: its own',
              'way - the edges by its line mode (one dot a row, XOR; the top row left out so meeting edges pair up), then its',
              'area fill mode (descending, inclusive) over the box: one blit for the 4 planes (the A500\'s planes interleave',
              'a row at a time, 160 bytes a row like the STE, so a box is one blit of 4 x its rows).',
              'Stencil (the cube): each face a window onto its own fixed image (6 images, 192 x 168, 16 colours). CPU: the face\'s',
              'spans, the image\'s words under the end masks. Blitter: the same spans, a blit a span reading the image straight',
              'from memory, no halftone RAM (the STE: a plain copy, D = S, the screen read only for the masked ends; the A500:',
              'A the masks, B the image). Area (A500 only): the face\'s mask by its line mode and',
              'area fill in a 1-plane scratch, then a blit a plane, the mask choosing image or screen (D = AB + ~AC).',
              'The cube\'s edges are then outlined by the line method: the CPU, the blitter (the STE: also smudge).',
              'The previous frame\'s box is cleared first (the CPU, or one blit with the blitter fills); the road redraws its',
              'sky and grass (the CPU\'s movems, or a blit a plane).']:
        pg.t(40, y, t, 8.5, False, (0.2, 0.2, 0.26)); y -= 11.5
    pg.t(40, 24, '(C) 2026 Francis C Bullen - compare.py, from BLTBNCH2.PDF (the STE) and the BLTBNCH*.TXTs (the Amiga)', 7.5, False, (0.45, 0.45, 0.5))
    return pg

# ---- CUBEBOB: an introduction, charts, the figures, the conclusions - first in the report, as its tests run first
CSTE, CAMI, CFAST = (0.2, 0.42, 0.8), (0.8, 0.2, 0.2), (0.95, 0.55, 0.12)
def _cb_head(pg, title, sub):
    W, H = 595, 842
    pg.r(0, H - 64, W, 64, (0.12, 0.16, 0.24))
    pg.t(40, H - 38, 'BlitBench 2', 22, True, (1, 1, 1)); pg.t(W - 63, H - 30, 'v' + VERSION, 8, False, (0.7, 0.76, 0.86))
    pg.t(178, H - 38, title, 16, False, (0.85, 0.9, 1)); pg.t(40, H - 54, sub, 8.5, False, (0.7, 0.76, 0.86))
    pg.t(40, 24, '(C) 2026 Francis C Bullen - compare.py, from BLTBNCH2.PDF (the STE) and BLTBNCHC.TXT (the A500)', 7.5, False, (0.45, 0.45, 0.5))
def _wrap(t, n=112):
    out = []
    for para in t.split('\n'):
        l = ''
        for w in para.split(' '):
            if len(l) + len(w) + 1 > n: out.append(l); l = w
            else: l = (l + ' ' + w).strip()
        out.append(l)
    return out
def _paras(pg, y, items, size=8.5):
    for it in items:
        if isinstance(it, tuple): pg.t(40, y, it[0], 11, True); y -= 16; continue
        for l in _wrap(it): pg.t(40, y, l, size, False, (0.2, 0.2, 0.26)); y -= 11.5
        y -= 5
    return y
def _legend(pg, y):
    x = 40
    for nm, c, d in (('STE', CSTE, False), ('A500 (code in slow RAM)', CAMI, False), ('A500, code in fast RAM', CFAST, True)):
        pg.l([(x, y + 3), (x + 18, y + 3)], c, 1.6, d); pg.t(x + 22, y, nm, 8); x += 150

def _cbdata():
    """C, N, the screens' names and, for each machine, each screen's points: (VBLs a frame, bobs on screen) at each stage -
    the VBLs a frame from the stage's timed window (its VBLs / its frames), or the stage itself where none was timed"""
    import cubebob; C = cubebob.data(); N = C.NST
    cnt = {'STE': CB_ST, 'A500': CB_AM.get('CHIP') or CB_AM.get('SLOW') or {}, 'A500 fast': CB_AM.get('FAST', {})}
    rat = {'STE': CB_STR, 'A500': CB_AMR.get('CHIP') or CB_AMR.get('SLOW') or {}, 'A500 fast': CB_AMR.get('FAST', {})}
    ser = {}
    for m in cnt:
        ser[m] = []
        for i in range(len(C.SCREENS)):
            pts = []
            for k in range(N):
                n = cnt[m].get(N * i + k); r = rat[m].get(N * i + k)
                if n: pts.append((n * 50.0 / r if r else k + 1.0, n))
            ser[m].append(pts)
    names = [(cubebob.SMALL[fx] + ', 64x70 masked') if k == 'sm' else '%s: %s' % ({24: 'Cube', 30: 'Frustum', 29: 'Torus'}[fx],
             cubebob.PASS[k].split(' (')[0]) for fx, k in C.SCREENS]
    return C, N, names, ser

def _slope(pts):
    """bobs a second: the least-squares slope of the bobs against the VBLs a frame took (x 50) - the drawing's own speed,
    the frame's fixed cost (the clear, the swap) left in the line's intercept"""
    if len(pts) < 3: return None
    n = len(pts); sx = sum(x for x, _ in pts); sy = sum(y for _, y in pts)
    sxx = sum(x * x for x, _ in pts); sxy = sum(x * y for x, y in pts)
    d = n * sxx - sx * sx
    return 50.0 * (n * sxy - sx * sy) / d if d else None

def _rate(pts, k):
    """bobs a second measured at the point k (0: the first stage, -1: the last)"""
    if not pts: return None
    t, n = pts[k]; return n * 50.0 / t

def _gm(v):
    import math
    v = [x for x in v if x]
    return math.exp(sum(math.log(x) for x in v) / len(v)) if v else None

def cb_present():
    C, N, names, ser = _cbdata()
    return any(p for m in ser.values() for p in m)

def page_cb_intro():
    C, N, names, ser = _cbdata()
    pg = P(); _cb_head(pg, 'CUBEBOB: introduction', 'the first tests run: masked bobs and span-filled shapes, the same frames on both machines')
    y = _paras(pg, 842 - 92, [
        ('What CUBEBOB measures',),
        'CUBEBOB asks one question of each blitter: how many bobs can it draw and still keep up? Each test screen adds one bob '
        'a frame while a frame takes no more than 1 VBL (50 Hz), holds that count, then carries on to 2 VBLs, 3, '
        'and so on up to %d VBLs (5 Hz). The count at each stage is the number of bobs on screen just before a frame first took '
        'longer. Both machines use 4 bitplanes and draw exactly the same frames.' % N,
        'Nothing but the drawing is measured. Every frame of every shape, every bob\'s path and every table is worked out '
        'before a screen starts (the STE and the A500 load the same packed frames from the same .PK files and unpack them in '
        'memory), so neither 68000 spends a cycle on coordinates or rotation while it is being timed.',
        ('Bobs a second',),
        'Each stage\'s count is then held for 100 VBLs (2 s) and the frames drawn in that window are counted: the VBLs a '
        'frame really took, to a fraction, and the bobs drawn a second (bobs on screen x frames / VBLs x 50) - far finer than '
        'the whole-bob counts. Ten stages give each screen a line of bobs on screen against the VBLs a frame took; its slope '
        'is the drawing speed itself (bobs a second), and where it meets 0 the fixed cost of a frame (the clear, the swap). '
        'The comparisons use the fitted bobs a second.',
        ('The screens (%d)' % len(C.SCREENS),),
        'Small bobs (4 screens): 64 x 70 hall-of-mirrors cubes and a torus, 33 frames each, drawn as classic masked bobs '
        '(cookie-cut): for every word the mask and the 4 planes are read and the screen is read and written. On the STE the '
        '4 planes are one interleaved blit; on the A500 the planes are kept separate (non-interleaved), so the mask is read '
        'once a plane - the standard A500 way, and the cheaper one for masks.',
        'Large shapes (30 screens): a cube, a frustum and a torus, 128 x 140, 64 frames (a full turn), each drawn 10 ways. '
        'Spans: each row of the shape as runs of solid words, the ends cut by the blitter\'s end masks - no mask and no screen '
        'read inside a run. Masked: the very same frames as cookie-cut bobs - does span filling pay on each machine? Then 8 '
        'effects that span rows make cheap: ghost (ORed through a halftone), wobble (rows shifted by a sine), XOR (glass), '
        'reflection (the shape again upside down, halftoned), iris (clipped to a moving circle), shimmer (a moving halftone), '
        'and sheen and relight (a highlight band, a light level) - on the STE by smudge mode, on the A500 by its extra source '
        'channels.',
        ('The machines',),
        'STE: BLTBNCH2.PRG, 8 MHz 68000 and the STE blitter (HOG mode). A500: BLTBNCHC, 7.09 MHz 68000, the OCS blitter (with '
        'blitter-nasty) and an ECS Agnus with 1 MB of chip RAM - one screen\'s frames need more than 512K. Chip run: the A500\'s '
        'code in its slow ($C00000) RAM, on the chip bus; fast run: its code in fast RAM, off the chip bus. The blitter\'s data '
        'is in chip RAM in both.'])
    assert y > 36, y
    return pg

def _cb_best(C, S):
    """the normal case, drawing bobs: each machine's best plain method for each shape (small: masked; large: span rows
    or masked, whichever is faster on that machine; the A500 at its best, slow or fast RAM). [(name, (STE v, how),
    (A500 v, how), ratio)]"""
    idx = lambda fx, k: C.SCREENS.index((fx, k))
    out = []
    shapes = [('Small bobs (4 shapes)', [(i, 'masked') for i, (fx, k) in enumerate(C.SCREENS) if k == 'sm'])] + \
             [('%s, large' % {24: 'Cube', 30: 'Frustum', 29: 'Torus'}[fx], [(idx(fx, 'sp'), 'spans'), (idx(fx, 'lm'), 'masked')]) for fx in C.LSHAPES]
    for nm, cand in shapes:
        def best(ms):
            vs = [(S[m][i], how + (' fast RAM' if m == 'A500 fast' else '')) for m in ms for i, how in cand if S[m][i]]
            if not vs: return None
            if nm.startswith('Small'):                          # (the 4 small shapes: their mean, the same method)
                import math
                g = {}
                for m in ms:
                    v = [S[m][i] for i, _ in cand if S[m][i]]
                    if v: g[m] = math.exp(sum(math.log(x) for x in v) / len(v))
                m = max(g, key=g.get); return (g[m], 'masked' + (' fast RAM' if m == 'A500 fast' else ''))
            return max(vs)
        a, b = best(['STE']), best(['A500', 'A500 fast'])
        out.append((nm, a, b, (b[0] / a[0]) if a and b else None))
    return out

def page_cb_bars():
    """bobs a second (fitted), a bar each for the STE, the A500 and the A500 with fast RAM, every screen: one scale for the
    small bobs, one for the large shapes - the longer bar draws faster"""
    C, N, names, ser = _cbdata()
    pg = P(); W, H = 595, 842
    _cb_head(pg, 'CUBEBOB: bobs a second', 'the longer the bar, the faster: STE blue, A500 red, A500 with its code in fast RAM orange')
    _legend(pg, H - 88)
    X0, BW = 180, 230
    S = {m: [_slope(p) for p in ser[m]] for m in ser}
    y = H - 110
    best = _cb_best(C, S)
    pg.r(34, y - 6 - 12 * len(best), W - 68, 22 + 12 * len(best), (0.96, 0.95, 0.88))
    pg.t(40, y, 'Normal bob drawing, best against best: each machine\'s fastest plain method for the shape', 9, True); y -= 13
    for nm, a_, b_, r in best:
        if not r: continue
        win = ('A500 +%.0f%%' % ((r - 1) * 100), CAMI) if r >= 1.03 else (('STE +%.0f%%' % ((1 / r - 1) * 100), CSTE) if r <= 1 / 1.03 else ('same', (0.45, 0.45, 0.5)))
        pg.t(48, y, nm, 8); pg.t(170, y, 'STE %.0f (%s)' % a_, 8, False, CSTE); pg.t(310, y, 'A500 %.0f (%s)' % b_, 8, False, CAMI)
        pg.t(W - 92, y, win[0], 8, True, win[1]); y -= 12
    y -= 14
    for sec, idx in (('Small bobs, 64 x 70, masked', [i for i, (fx, k) in enumerate(C.SCREENS) if k == 'sm']),
                     ('Large shapes, 128 x 140: span rows and masked', [i for i, (fx, k) in enumerate(C.SCREENS) if k in ('sp', 'lm')]),
                     ('Effects on the span rows (special cases, not normal bob drawing)', [i for i, (fx, k) in enumerate(C.SCREENS) if k not in ('sm', 'sp', 'lm')])):
        top = max([v for m in S for i in idx for v in [S[m][i]] if v] or [1])
        pg.t(40, y, sec, 9.5, True); [pg.t(X0 + BW + 12 + 26 * k, y, t_, 7, True, c_) for k, (t_, c_) in enumerate((('STE', CSTE), ('A500', CAMI), ('fast', CFAST)))]; pg.t(W - 92, y, 'Fastest, by', 7, True, (0.25, 0.25, 0.3)); y -= 13
        for i in idx:
            pg.t(40, y - 6, names[i].split(', 64x70')[0] if C.SCREENS[i][1] == 'sm' else names[i], 7.5)
            for k, (m, c) in enumerate((('STE', CSTE), ('A500', CAMI), ('A500 fast', CFAST))):
                v = S[m][i]; yy = y - 3.6 * k
                if v: pg.r(X0, yy - 3, BW * v / top, 3, c)
                pg.t(X0 + BW + 12 + 26 * k, y - 6, '-' if not v else '%.0f' % v, 7.5, False, c)
            a = S['STE'][i]; am = [(v, nm_, c_) for v, nm_, c_ in ((S['A500'][i], 'A500', CAMI), (S['A500 fast'][i], 'A500 fast', CFAST)) if v]
            if a and am:
                b, bn, bc = max(am)                         # (the A500's best: its code in slow RAM or in fast)
                r = b / a
                if abs(r - 1) < 0.03: t, c = 'same', (0.45, 0.45, 0.5)
                elif r > 1: t, c = '%s +%.0f%%' % (bn, (r - 1) * 100), bc
                else: t, c = 'STE +%.0f%%' % ((1 / r - 1) * 100), CSTE
                pg.t(W - 92, y - 6, t, 7.5, True, c)
            y -= 13.2
        y -= 6
    for t in _wrap('Bobs a second: fitted through all %d timed stages (see the next page). Fastest, by: the fastest of the three '
                   'and its lead over the other machine - "A500 fast +20%%": the A500 with its code in fast RAM draws 20%% more bobs a second '
                   'than the STE; "STE +20%%": the STE draws 20%% more than the A500 at its best (slow or fast RAM); "same": within 3%%.' % N, 130):
        pg.t(40, y, t, 7, False, (0.35, 0.35, 0.4)); y -= 9
    assert y > 36, y
    return pg

def _cnt(pts, k):
    """the bobs on screen at the point k (0: the first stage, a frame in 1 VBL; -1: the last, in 10)"""
    return pts[k][1] if pts else None

def _in100(pts):
    """the most bobs drawn in 100 VBLs: the best of the timed windows (the bobs x the frames it drew, over its VBLs)"""
    return max(n * 100.0 / t for t, n in pts) if pts else None

def page_cb_table(lines):
    C, N, names, ser = _cbdata()
    pg = P(); W, H = 595, 842
    _cb_head(pg, 'CUBEBOB: A500 vs STE', 'bobs drawn in 1 VBL, in %d VBLs (a frame each) and in 100 VBLs (the best timed window) - more is faster' % N)
    y = H - 88
    xs = [228, 262, 296, 340, 374, 408, 452, 486, 520]
    pg.r(34, y - 4, W - 68, 26, (0.86, 0.89, 0.95))
    pg.t(40, y + 8, 'Screen', 8.5, True)
    for x, t in ((xs[0] - 18, 'In 1 VBL'), (xs[3] - 18, 'In %d VBLs' % N), (xs[6] - 18, 'In 100 VBLs')): pg.t(x, y + 8, t, 8.5, True)
    pg.t(546, y + 8, 'A/S', 8.5, True)
    for j in range(3):
        for m, t in enumerate(('STE', 'A500', 'fast')): pg.t(xs[3 * j + m] - 12, y - 2, t, 6.5, False, (0.45, 0.45, 0.5))
    y -= 16
    lines += ['', 'CUBEBOB: bobs drawn in 1 VBL, in %d VBLs, in 100 VBLs (STE | A500 | A500 fast)' % N]
    f1 = lambda v: '-' if v is None else '%.0f' % v
    for i in range(len(C.SCREENS)):
        M = ('STE', 'A500', 'A500 fast')
        c1 = [_cnt(ser[m][i], 0) for m in M]; cN = [_cnt(ser[m][i], -1) for m in M]; ch = [_in100(ser[m][i]) for m in M]
        if i % 2: pg.r(34, y - 3, W - 68, 11.5, (0.93, 0.94, 0.96))
        if i == 4: pg.l([(34, y + 9), (W - 34, y + 9)], (0.45, 0.45, 0.5), 0.6)
        pg.t(40, y, names[i], 8)
        for j, v in enumerate([f1(x) for x in c1 + cN + ch]): pg.t(xs[j] - 4.2 * len(v), y, v, 8)
        r = (ch[1] / ch[0]) if ch[0] and ch[1] else None
        if r: pg.t(549, y, '%.2f' % r, 8, True, CAMI if r > 1.02 else CSTE if r < 0.98 else (0.45, 0.45, 0.5))
        lines.append('  %-34s in 1: %s   in %d: %s   in 100: %s' % (names[i], '/'.join(f1(x) for x in c1), N, '/'.join(f1(x) for x in cN), '/'.join(f1(x) for x in ch)))
        y -= 11.5
    y -= 10
    for t in _wrap('In 1 VBL, in %d VBLs: the bobs on screen while a frame took at most that many VBLs (50 Hz, 5 Hz) - what a game '
                   'running at that rate could show. In 100 VBLs: the most bobs drawn in 2 seconds - the best of the %d timed windows '
                   '(the bobs on screen x the frames drawn, over the window\'s VBLs). A/S: the A500\'s 100-VBL figure over the STE\'s '
                   '(the A500 with its code in slow RAM): above 1.00 the A500 draws faster (red), below the STE (blue). The '
                   'next page says what they show.' % (N, N), 118):
        pg.t(40, y, t, 8, False, (0.2, 0.2, 0.26)); y -= 10.5
    assert y > 36, y
    return pg

def page_cb_concl():
    C, N, names, ser = _cbdata()
    S = {m: [_slope(v) for v in ser[m]] for m in ser}
    has_st = any(S['STE']); has_a = any(S['A500']); has_f = any(S['A500 fast'])
    f2 = lambda v: '-' if v is None else '%.2f' % v
    idx = lambda fx, k: C.SCREENS.index((fx, k))
    SH = {24: 'cube', 30: 'frustum', 29: 'torus'}
    out = []
    if not has_st:
        out.append('The STE\'s figures are not in BLTBNCH2.PDF: run ./run.sh report (the STE) with this build, then the comparison again. '
                   'What follows is the A500\'s alone.')
    out.append(('Best against best: normal bob drawing',))
    bb = [(nm, a_, b_, r) for nm, a_, b_, r in _cb_best(C, S) if r]
    if bb:
        for nm, a_, b_, r in bb:
            out.append('%s: STE %.0f bobs a second (%s), A500 %.0f (%s) - %s.' % (nm, a_[0], a_[1], b_[0], b_[1],
                       'the A500 %.0f%% faster' % ((r - 1) * 100) if r >= 1.03 else 'the STE %.0f%% faster' % ((1 / r - 1) * 100) if r <= 1 / 1.03 else 'level'))
        aw = sum(1 for *_, r in bb if r >= 1.03); sw = sum(1 for *_, r in bb if r <= 1 / 1.03)
        out.append('Drawing bobs the normal way - each machine with its fastest plain method for the shape, masking or span rows - '
                   '%s. The effects screens that follow are special cases (halftones, smudge, XOR, clipping): they show what each '
                   'blitter does with an extra trick, not how fast it draws bobs, so a count of the screens each machine wins is '
                   'misleading - %d of the %d screens are effects.' % (
                   'the A500 is faster for every shape' if aw == len(bb) else 'the STE is faster for every shape' if sw == len(bb)
                   else 'the A500 is faster for %d shapes, the STE for %d' % (aw, sw), len([1 for fx, k in C.SCREENS if k not in ('sm', 'sp', 'lm')]), len(C.SCREENS)))
        out.append('Why: the A500\'s blitter reads the mask, the bob and the screen in one pass (its A, B and C channels) and writes '
                   'the result; the STE\'s has one source, so a masked bob takes two passes a plane - the mask cut into the screen, '
                   'then the bob ORed in. Span rows need one source a plane, so there the STE closes the gap, and its halftone and '
                   'smudge make some effects cheap.')
    out.append(('Small masked bobs',))
    sm = [i for i, (fx, k) in enumerate(C.SCREENS) if k == 'sm']
    out.append('Bobs a second (fitted), the 4 small shapes: STE %s, A500 %s, A500 with fast RAM %s (geometric means).' % tuple(
        ('-' if _gm([S[m][i] for i in sm]) is None else '%.0f' % _gm([S[m][i] for i in sm])) for m in ('STE', 'A500', 'A500 fast')))
    if has_st and has_a:
        r = _gm([S['A500'][i] / S['STE'][i] for i in sm if S['A500'][i] and S['STE'][i]])
        if r: out.append('A500 / STE: %s - %s.' % (f2(r), 'the A500 draws masked bobs faster' if r > 1.03 else 'the STE draws masked bobs faster' if r < 0.97 else 'level'))
    out.append(('Span rows against masking (the large shapes)',))
    for m, lab in (('STE', 'STE'), ('A500', 'A500'), ('A500 fast', 'A500, fast RAM')):
        rs = []; parts = []
        for fx in C.LSHAPES:
            sp, lm = S[m][idx(fx, 'sp')], S[m][idx(fx, 'lm')]
            if sp and lm: rs.append(sp / lm); parts.append('%s %s' % (SH[fx], f2(sp / lm)))
        if not rs: continue
        g = _gm(rs)
        out.append('%s, spans / masked: %s - %s.' % (lab, ', '.join(parts), 'span filling pays (%.2fx the bobs a second)' % g if g > 1.03 else
                                                  'masking is as fast or faster' if g < 0.97 else 'about the same'))
    out.append('Span rows skip the mask and the screen read inside each run, so they gain most on solid shapes (the cube, the '
               'frustum) and least on shapes full of holes and short runs (the torus), where each run\'s set-up costs more than '
               'the words it saves.')
    out.append(('The effects on the span rows (bobs a second against plain spans)',))
    nm = {'gh': 'ghost', 'wb': 'wobble', 'xo': 'XOR', 'rf': 'reflection', 'ir': 'iris', 'sh': 'shimmer', 'sn': 'sheen', 'rl': 'relight'}
    for m, lab in (('STE', 'STE'), ('A500', 'A500')):
        if not any(S[m]): continue
        parts = []
        for k in ('gh', 'wb', 'xo', 'rf', 'ir', 'sh', 'sn', 'rl'):
            parts.append('%s %s' % (nm[k], f2(_gm([S[m][idx(fx, k)] / S[m][idx(fx, 'sp')] for fx in C.LSHAPES if S[m][idx(fx, k)] and S[m][idx(fx, 'sp')]]))))
        out.append('%s: %s (1.00: as fast as plain spans; 0.50: half the bobs).' % (lab, ', '.join(parts)))
    if has_st and has_a:
        for k, what in (('sn', 'Sheen'), ('rl', 'Relight')):
            g = _gm([S['A500'][idx(fx, k)] / S['STE'][idx(fx, k)] for fx in C.LSHAPES if S['A500'][idx(fx, k)] and S['STE'][idx(fx, k)]])
            if g: out.append('%s, the A500\'s extra channels against STE smudge mode: A500 / STE %s.' % (what, f2(g)))
    out.append(('Every screen (effects included)',))
    if has_st and has_a:
        w = [0, 0, 0]; rs = []
        for i in range(len(C.SCREENS)):
            a, b = S['STE'][i], S['A500'][i]
            if a and b:
                r = b / a; rs.append(r); w[0 if r < 0.97 else 1 if r > 1.03 else 2] += 1
        out.append('In bobs a second the STE is faster on %d screens, the A500 on %d, and %d are within 3%%; over all %d screens the '
                   'A500 / STE geometric mean is %s - effects included, so not a measure of drawing bobs (see the first section).' % (w[0], w[1], w[2], len(rs), f2(_gm(rs))))
    if has_a and has_f:
        r = _gm([S['A500 fast'][i] / S['A500'][i] for i in range(len(C.SCREENS)) if S['A500 fast'][i] and S['A500'][i]])
        out.append('Fast RAM: with its code off the chip bus the A500 draws %s the bobs a second (geometric mean) - the 68000\'s work '
                   'between blits (each blit\'s set-up, stepping through the rows) no longer waits for the bus.' % f2(r))
    out.append(('Caveats',))
    out.append('Each stage is timed over at least 100 VBLs (2 s), from the end of one frame to the end of a later one, on '
               'a VBL count: so each window\'s bobs a second are good to about 1%% (one VBL in 100), whatever the frame rate, and '
               'the fit through all %d stages evens that out further - differences under 3%% are shown as level. The emulators '
               'are deterministic (a run repeats exactly); real machines may vary a little more. Both machines are emulated '
               'here (Hatari; FS-UAE cycle-exact) unless the report says otherwise.' % N)
    pg = P(); _cb_head(pg, 'CUBEBOB: conclusions', 'what the counts show: masking, span filling and their effects, STE against A500')
    y = _paras(pg, 842 - 92, out)
    assert y > 36, y
    return pg

def cb_pages(lines):
    if not cb_present(): return []
    return [page_cb_intro(), page_cb_bars(), page_cb_table(lines), page_cb_concl()]

def main():
    # compare.py [BLTBNCH2.PDF] [the A500's .TXTs: BLTBNCH2's and BLTBNCHF's, chip / slow and fast] [OUT.PDF]: each A500 file goes where
    # its CODE line says it ran (a missing file: no figures from it)
    args = sys.argv[1:]
    out = args.pop() if args and args[-1].lower().endswith('.pdf') and len(args) > 1 else os.path.join(here, 'AMIGA_VS_STE.PDF')
    stp = args[0] if args else os.path.join(here, '..', 'BLTBNCH2.PDF')
    txts = args[1:] or [os.path.join(here, 'run', '%s_%s.TXT' % (p, m)) for p in ('BLTBNCH2', 'BLTBNCHF', 'BLTBNCHC') for m in ('CHIP', 'FAST')]
    st, st_src, st_mach = st_figures(stp)
    am, am_src, af, af_src = {}, '', {}, ''
    notes = []
    for pth in txts:
        if not os.path.exists(pth): continue
        d, src, code = ami_figures(pth)
        if code == 'FAST': af.update(d); af_src = af_src or src + ' (code in fast RAM)'   # (BLTBNCH2's and BLTBNCHF's: one set)
        elif 'fast' in src.lower() or 'FAST' in os.path.basename(pth):
            notes.append('%s ran with fast RAM fitted, but its code was not in fast RAM (CODE %s): left out. Kickstart '
                         '1.3 puts the slow RAM first; this build boots through FASTFIRST to fix that - run '
                         './run_amiga.sh fast again.' % (os.path.basename(pth), code or '?'))
        else: am.update(d); am_src = am_src or src + ((' (code in %s RAM)' % code.lower()) if code else '')
    f = lambda v, n=1: '-' if v is None else ('%.*f' % (n, v))
    ratio = lambda a, b: '-' if not a or not b else '%.2f' % (a / b)
    lines = ['Head-to-head: lines, free-running frames a second (synced in brackets)',
             'STE: %s %s   Amiga: %s' % (st_mach, st_src, am_src), '']
    pg = P(); W, H = 595, 842
    pg.r(0, H - 64, W, 64, (0.12, 0.16, 0.24))
    pg.t(40, H - 38, 'BlitBench 2', 22, True, (1, 1, 1)); pg.t(W - 63, H - 30, 'v' + VERSION, 8, False, (0.7, 0.76, 0.86)); pg.t(178, H - 38, 'Amiga A500 vs Atari STE', 16, False, (0.85, 0.9, 1))
    pg.t(40, H - 54, 'the same lines, the same motion: each machine\'s 68000 and each machine\'s blitter', 8.5, False, (0.7, 0.76, 0.86))
    y = H - 92
    pg.t(40, y, 'STE:', 9, True); pg.t(70, y, '%s, %s (BLTBNCH2.PDF)' % (st_mach or 'STE', st_src or 'source not given'), 9); y -= 13
    pg.t(40, y, 'Amiga:', 9, True); pg.t(80, y, '%s (BLTBNCH2.TXT)' % (am_src or 'source not given'), 9); y -= 22
    cols = [('Lines', 40), ('STE CPU', 90), ('STE blitter', 150), ('STE smudge', 220), ('A500 CPU', 290),
            ('A500 blitter', 355), ('CPU A/S', 430), ('blitter A/S', 490)]
    pg.r(34, y - 4, W - 68, 15, (0.86, 0.89, 0.95))
    for t, x in cols: pg.t(x, y, t, 8.5, True)
    y -= 17
    for k, n in enumerate((40, 160, 255)):
        sc, sb, ss = (st.get(('Lines', m, n, 0), {}) for m in ('CPU', 'Blitter', 'Smudge'))
        ac, ab = am.get(('Lines', 'CPU', n, 0), {}), am.get(('Lines', 'Blitter', n, 0), {})
        best_st = max([v for v in (sb.get('free'), ss.get('free')) if v] or [None]) if (sb.get('free') or ss.get('free')) else None
        row = [str(n), '%s (%s)' % (f(sc.get('free')), f(sc.get('sync'))), '%s (%s)' % (f(sb.get('free')), f(sb.get('sync'))),
               '%s (%s)' % (f(ss.get('free')), f(ss.get('sync'))), '%s (%s)' % (f(ac.get('free')), f(ac.get('sync'))),
               '%s (%s)' % (f(ab.get('free')), f(ab.get('sync'))), ratio(ac.get('free'), sc.get('free')),
               ratio(ab.get('free'), best_st)]
        if k % 2: pg.r(34, y - 4, W - 68, 13, (0.93, 0.94, 0.96))
        for (t, x), v in zip(cols, row): pg.t(x, y, v, 8.5)
        lines.append('%3d lines: STE CPU %s  blitter %s  smudge %s | A500 CPU %s  blitter %s | CPU A/S %s, blitter A/S (vs the STE\'s best) %s'
                     % (n, f(sc.get('free')), f(sb.get('free')), f(ss.get('free')), f(ac.get('free')), f(ab.get('free')),
                        row[6], row[7]))
        y -= 13
    y -= 12
    pg.t(40, y, 'Plane-pixels a second, free-running (each pixel is written to 4 bitplanes on both)', 10, True); y -= 15
    for n in (40, 160, 255):
        sc, sb, ss = (st.get(('Lines', m, n, 0), {}) for m in ('CPU', 'Blitter', 'Smudge'))
        ac, ab = am.get(('Lines', 'CPU', n, 0), {}), am.get(('Lines', 'Blitter', n, 0), {})
        vals = [('STE CPU', sc.get('pxs')), ('STE blitter', sb.get('pxs')), ('STE smudge', ss.get('pxs')),
                ('A500 CPU', ac.get('pxs')), ('A500 blitter', ab.get('pxs'))]
        top = max([v for _, v in vals if v] or [1]) * 4
        pg.t(40, y, '%d lines' % n, 8.5, True); y -= 11
        for name, v in vals:
            pg.t(52, y, name, 8)
            pg.r(130, y - 1, 330, 8, (0.95, 0.95, 0.97))
            if v: pg.r(130, y - 1, 330 * v * 4 / top, 8, (0.8, 0.2, 0.2) if 'A500' in name else (0.2, 0.42, 0.8))
            pg.t(470, y, '-' if v is None else '{:,}'.format(int(v * 4)), 8); y -= 10
        y -= 6
    y -= 6
    pg.t(40, y, 'How it was measured', 10, True); y -= 14
    for t in ['Both programs draw the same lines: the same Lissajous presets, sine table, ring of line ends and colours by',
              'age, restarted for each configuration, each frame erasing (colour 0) and drawing every line. Each runs 4 frames',
              'to settle, then 5 s is measured: the STE on TOS\'s 200 Hz timer (1000 ticks), the Amiga on its VBL (250 at',
              '50 Hz, its own interrupt while it has the machine). FPS = frames / time; pixels = the lines\' max(|dx|,|dy|) + 1.',
              'Free-running: each frame shown as soon as it is drawn; synced: the next VBL waited for (at most 50 fps).',
              'Neither draws any text while measuring (the STE\'s status lines are off during its benchmark): the drawing alone.',
              'STE: CPU Bresenham, the blitter\'s column patterns, smudge (de Bruijn halftone); 4 planes interleaved.',
              'A500: the same 68000 Bresenham (the STE\'s routines, for the Amiga\'s separate planes), and the blitter\'s',
              'line mode: a blit a plane (minterm $CA to set, $0A to clear), the octant and error worked out once a line.',
              'Both 68000s run at 8 MHz (STE 8.0, A500 7.09 PAL); the Amiga\'s 4-plane display takes chip-bus slots from the',
              'CPU and the blitter, the STE\'s from the CPU. A ratio A/S: the A500\'s figure over the STE\'s; above 1.00 the',
              'Amiga is faster. Emulators: Hatari (STE) and FS-UAE (A500, cycle-exact) model the bus timing; a real',
              'machine\'s figures, where given, are marked as such above.']:
        pg.t(40, y, t, 8.5, False, (0.2, 0.2, 0.26)); y -= 11.5
    pg.t(40, 24, '(C) 2026 Francis C Bullen - compare.py, from BLTBNCH2.PDF (the STE) and the BLTBNCH*.TXTs (the Amiga)', 7.5, False, (0.45, 0.45, 0.5))
    pg2 = page_3d(st, am, f, ratio, lines)
    qp, more = analysis_pages(st, am, af, st_src, am_src, af_src, lines, notes)
    cbp = cb_pages(lines)
    write_pdf(cbp + qp + [pg, pg2] + more, out)          # (CUBEBOB first: its tests run first)
    print('\n'.join(lines)); print(out, 'written')

if __name__ == '__main__': main()
