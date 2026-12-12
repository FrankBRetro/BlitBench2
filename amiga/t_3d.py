# The 3D views in the Amiga model: the program started with exec / dos / graphics stubbed (one short configuration,
# for the set-up), then cube_frame / torus_frame / road_frame called on a cleared screen for frames of each view in
# each fill. Checked against the ST's Python mirrors (gen_cube / gen_torus span and XOR fills, drawn into the same
# planes): the span fills must match exactly, the XOR / area fills nearly (the area fill's edges are the blitter's
# one-dot-a-row lines, not the CPU's dot-a-column). Pictures: /tmp/t3d.png.
#   t_3d.py [frames]
import sys, os, re, subprocess
import numpy as np
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here); sys.path.insert(0, os.path.dirname(here))
import gen_ami, gen_cube, gen_torus, gen_road
from amodel import AMachine
from m68k import Exit
ORG = 0xc00000                                       # (slow RAM: the program, as AmigaDOS would load it)
src = gen_ami.source(ORG).replace('MEASV\t\tequ\t75', 'MEASV\t\tequ\t1').replace('WARM\t\tequ\t4', 'WARM\t\tequ\t1')
src = re.sub(r'\nNC\t\tequ\t\d+', '\nNC\t\tequ\t1', src)
open('/tmp/ami_3.s', 'w').write(src)
r = subprocess.run(['/tmp/rmacb/rmac/rmac', '-fr', '-o', '/tmp/ami_3.bin', '-l*/tmp/ami_3.lst', '/tmp/ami_3.s'], capture_output=True, text=True)
assert not r.returncode and 'rror' not in r.stdout + r.stderr, r.stdout + r.stderr
S = {}
for ln in open('/tmp/ami_3.lst'):
    for nm, v, t in re.findall(r'(\S+) ([0-9A-F]{16})  ([tadb])', ln): S[nm] = int(v, 16) + (ORG if t == 't' else 0)
M = AMachine(); b = open('/tmp/ami_3.bin', 'rb').read()
assert len(b) < 0x100000
M.mem[0x80000:0x80000 + len(b)] = b
EXEC, DOS, GFX = 0x8000, 0x9000, 0xa000
for base in (EXEC, DOS, GFX):
    for off in range(6, 600, 6): M.ww(base - off, 0x4e4d); M.ww(base - off + 2, 0x4e75)
M.wl(4, EXEC)
def trap(n):
    pc = M.pc - 2; lib = min((b for b in (EXEC, DOS, GFX) if b > pc), key=lambda b: b - pc); lvo = pc - lib
    if lib == EXEC:
        if lvo == -552: M.D[0] = DOS if cstr(M.A[1]) == 'dos.library' else GFX
        elif lvo == -198: M.D[0] = 0x48000 if M.D[0] <= 0x37000 else 0   # the chip block: the top of chip RAM
        elif lvo == -276: M.D[0] = 0
    elif lib == DOS:
        if lvo == -30: M.D[0] = 0
        elif lvo == -48: M.D[0] = M.D[3]
        elif lvo == -60: M.D[0] = 0x888
def cstr(a):
    s = ''
    while M.rb(a): s += chr(M.rb(a)); a += 1
    return s
M.trap = trap
def call(label, limit=60_000_000):
    M.A[7] = 0x7f000 if False else 0x1f000; M.push(0x1e00); M.pc = S[label]; n = 0
    while M.pc != 0x1e00:
        M.step(); n += 1
        if n > limit: raise RuntimeError('runaway in %s' % label)
    return n
print('start:', call('start'), 'instructions')
# the stencils' images: their own chip hunk on the Amiga - here put into chip RAM by hand (the blitter's DMA reaches
# chip only: the model, like the A500, wraps an address beyond it)
IMGCHIP = 0x22000
M.mem[IMGCHIP:IMGCHIP + 96768] = bytes(M.rb(S['stenimg'] + i) for i in range(96768)); M.wl(S['stenchip'], IMGCHIP)
assert M.rl(S['mem']), 'no chip block'
scr0 = M.rl(S['scrs'])

class P:                                              # the ST mirrors' planes: p[plane, row, group]
    def __init__(s): s.p = np.zeros((4, 200, 20), np.uint16)
    def img(s):
        out = np.zeros((200, 320), np.uint8)
        for k in range(4):
            bits = np.unpackbits(s.p[k].byteswap().view(np.uint8).reshape(200, 40), axis=1)
            out |= (bits << k).astype(np.uint8)
        return out

def run(scene, fill, frame, mode=0, big=0, live=0):
    M.ww(S['live'], live); M.ww(S['lready'], 0); M.ww(S['big'], big); M.ww(S['scene'], scene); M.ww(S['fill'], fill); M.ww(S['mode'], mode); M.ww(S['buf'], 0)
    import gen_shade as _GS
    FB = [0, 1, 0, 1, 0, 1, 1, 0, 1, 1, 1, 1, 1, 1] + [int(k & 1 and _GS.LOOKS[k // 2] in ('1y', 'cy', 'ry')) for k in range(16)]
    M.ww(S['fblt'], (FB if scene != 5 else [0, 0, 0, 1, 0, 1, 0, 1, 0, 0])[fill])
    M.wl(S['drawscr'], scr0); M.mem[scr0:scr0 + 32000] = bytes(32000)
    sc = M.rl(S['scratch']); M.mem[sc:sc + 8000] = bytes(8000)
    for k in range(3): M.ww(S['cbval'] + 2 * k, 0)
    lab = {1: 'cubef', 2: 'torf', 3: 'roadf', 4: 'fillf', 5: 'imgf'}[scene]; M.ww(S[lab], frame)
    n = call({1: 'cube_frame', 2: 'torus_frame', 3: 'road_frame', 4: 'fill_frame', 5: 'img_frame'}[scene])
    left = sum(1 for x in M.mem[sc:sc + 8000] if x)
    return M.screen(scr0), n, left

CF, TF, RF = gen_cube.frames(), gen_torus.frames(), gen_road.frames()
frames = [int(x) for x in sys.argv[1:]] or [5]
pics = []; ok = True
FN = ['span CPU', 'span blitter', 'XOR CPU', 'area blitter']
for f in frames:
    for scene, F in ((1, CF), (2, TF), (3, RF)):
        fr = F[f % len(F)] if scene != 3 else gen_road.as_vfaces(F[f % len(F)])
        ref_span = P(); gen_cube.span_fill(ref_span, fr); ref_span = ref_span.img()
        if scene == 1: ref_x = P(); gen_cube.xor_fill(ref_x, fr); ref_x = ref_x.img()
        else: ref_x = P(); gen_torus.xor_faces(ref_x, fr); ref_x = ref_x.img()
        row = []
        for fill in range(4):
            img, n, left = run(scene, fill, f % len(F))
            if scene == 3: mask = np.zeros_like(img, bool); mask[gen_road.HZ:] = True
            ref = ref_span if fill < 2 else ref_x
            if scene == 1:                               # (the cube's edges drawn over: compare off them)
                edge = np.zeros((200, 320), bool)
                for (a_, b_), _ in fr['edges']:
                    (x0, y0), (x1, y1) = fr['v'][a_], fr['v'][b_]
                    for t in np.linspace(0, 1, 400):
                        x, y = int(round(x0 + (x1 - x0) * t)), int(round(y0 + (y1 - y0) * t))
                        edge[max(0, y - 1):y + 2, max(0, x - 1):x + 2] = True
                diff = int(((img != ref) & ~edge).sum())
            elif scene == 3:
                body = img.copy(); body[(img == gen_road.SKY) | (img == gen_road.GRASS)] = 0
                rb = ref.copy()
                diff = int(((img != ref) & (ref != 0)).sum())
            else: diff = int((img != ref).sum())
            print('%-5s frame %3d  %-12s %8d instructions  pixels off the reference %5d  scratch left %d'
                  % (['', 'cube', 'torus', 'road'][scene], f, FN[fill], n, diff, left))
            if fill < 2 and scene != 3 and diff: ok = False
            if left: ok = False
            row.append(img)
        pics.append(np.hstack(row))
try:
    import cv2
    pal = np.array([[0, 0, 0]] + [[40 + 15 * k, 60 + 12 * k, 230 - 14 * k] for k in range(1, 15)] + [[255, 255, 255]], np.uint8)
    cv2.imwrite('/tmp/t3d.png', cv2.resize(pal[np.vstack(pics)], None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST))
except ImportError: pass
print('OK' if ok else 'DIFFERENCES')
# the road's sky and grass: the CPU's movems and the blitter's planes the same
a_, _, _ = run(3, 0, 7); b_, _, _ = run(3, 1, 7)
print('road frame 7: span CPU vs span blitter (sky, grass and all) pixels differing:', int((a_ != b_).sum()))
# a run of frames through the 3 screens (each screen's last box cleared, not the whole screen): the last frame
# must be just as if drawn on a clear screen
for scene in (1, 2):
    for fill in range(4):
        for k in range(3): M.ww(S['cbval'] + 2 * k, 0)
        scrs = [M.rl(S['scrs'] + 4 * k) for k in range(3)]
        for k in range(3): M.mem[scrs[k]:scrs[k] + 32000] = bytes(32000)
        lab = {1: 'cubef', 2: 'torf'}[scene]; M.ww(S[lab], 10)
        M.ww(S['scene'], scene); M.ww(S['fill'], fill); M.ww(S['mode'], fill & 1); M.ww(S['fblt'], fill & 1)
        for f in range(7):
            M.ww(S['buf'], f % 3); M.wl(S['drawscr'], scrs[f % 3])
            call({1: 'cube_frame', 2: 'torus_frame'}[scene])
        got = M.screen(scrs[6 % 3])
        fresh, _, _ = run(scene, fill, 16, fill & 1)
        print(['', 'cube', 'torus'][scene], FN[fill], 'after 7 frames, against a fresh frame: pixels differing', int((got != fresh).sum()))

# the cube's stencils: each face its own image (the CPU, the blitter's spans, the blitter's area fill) against the
# STE's Python mirror (off the white edges)
import stencil_art
IMGS = stencil_art.images()
for f in frames + [33, 140]:
    fr = CF[f % len(CF)]
    ref = P(); gen_cube.stencil_fill(ref, fr, IMGS); ref = ref.img()
    edge = np.zeros((200, 320), bool)
    for (a_, b_), _ in fr['edges']:
        (x0, y0), (x1, y1) = fr['v'][a_], fr['v'][b_]
        for t in np.linspace(0, 1, 400):
            x, y = int(round(x0 + (x1 - x0) * t)), int(round(y0 + (y1 - y0) * t))
            edge[max(0, y - 1):y + 2, max(0, x - 1):x + 2] = True
    row = []
    for fill in (4, 5, 6):
        img, n, left = run(1, fill, f % len(CF))
        diff = int(((img != ref) & ~edge).sum())
        print('cube  frame %3d  %-14s %8d instructions  pixels off the reference %5d  scratch left %d'
              % (f, ['stencil CPU', 'stencil blitter', 'stencil area'][fill - 4], n, diff, left))
        if diff or left: ok = False
        row.append(img)
    pics.append(np.hstack(row + [ref]))
try:
    import cv2
    pal = np.array([[(c & 15) * 17, (c >> 4 & 15) * 17, (c >> 8) * 17] for c in stencil_art.PAL], np.uint8)
    cv2.imwrite('/tmp/t3d_sten.png', cv2.resize(pal[np.vstack(pics[-len(frames) - 2:])], None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST))
except ImportError: pass
print('stencils', 'OK' if ok else 'DIFFERENCES')

# the big cube and torus (near full screen): each fill against the mirrors, as the small ones
CFB, TFB = gen_cube.frames(big=True), gen_torus.frames(big=True)
okb = True
for f in frames + [77]:
    for scene, F in ((1, CFB), (2, TFB)):
        fr = F[f % len(F)]
        rs = P(); gen_cube.span_fill(rs, fr); rs = rs.img()
        rx = P(); (gen_cube.xor_fill if scene == 1 else gen_torus.xor_faces)(rx, fr); rx = rx.img()
        edge = np.zeros((200, 320), bool)
        for (a_, b_), _ in fr.get('edges', []):
            (x0, y0), (x1, y1) = fr['v'][a_], fr['v'][b_]
            for t in np.linspace(0, 1, 600):
                x, y = int(round(x0 + (x1 - x0) * t)), int(round(y0 + (y1 - y0) * t))
                edge[max(0, y - 1):y + 2, max(0, x - 1):x + 2] = True
        for fill in range(4):
            img, n, left = run(scene, fill, f % len(F), big=1)
            ref = rs if fill < 2 else rx
            diff = int(((img != ref) & ~edge).sum())
            print('big %-5s frame %3d  %-12s %8d instructions  pixels off the reference %5d  scratch left %d'
                  % (['', 'cube', 'torus'][scene], f, FN[fill], n, diff, left))
            if (fill < 2 or scene == 1) and diff: okb = False
            if left: okb = False
M.ww(S['big'], 0)
print('big views', 'OK' if okb else 'DIFFERENCES')

# live (no precalculation): the 68000 works each frame out - against the mirrors drawn from gen_live's frames
import gen_live as LV
okl = True
for f in frames + [123]:
    for scene, big in ((1, 0), (2, 0), (1, 1), (2, 1)):
        fr = (LV.cube if scene == 1 else LV.torus)(f % (256 if scene == 1 else 128), bool(big))[1]
        rs = P(); gen_cube.span_fill(rs, fr); rs = rs.img()
        rx = P(); (gen_cube.xor_fill if scene == 1 else gen_torus.xor_faces)(rx, fr); rx = rx.img()
        edge = np.zeros((200, 320), bool)
        for (a_, b_), _ in fr.get('edges', []):
            (x0, y0), (x1, y1) = fr['v'][a_], fr['v'][b_]
            for t in np.linspace(0, 1, 600):
                x, y = int(round(x0 + (x1 - x0) * t)), int(round(y0 + (y1 - y0) * t))
                edge[max(0, y - 1):y + 2, max(0, x - 1):x + 2] = True
        for fill in range(4):
            img, n, left = run(scene, fill, f % (256 if scene == 1 else 128), mode=1, big=big, live=1)
            ref = rs if fill < 2 else rx
            diff = int(((img != ref) & ~edge).sum())
            print('live %s%-5s frame %3d  %-12s %8d instructions  pixels off the reference %5d  scratch left %d'
                  % ('big ' if big else '', ['', 'cube', 'torus'][scene], f, FN[fill], n, diff, left))
            if (fill < 2 or scene == 1) and diff: okl = False
            if left: okl = False
M.ww(S['live'], 0); M.ww(S['big'], 0)
print('live views', 'OK' if okl else 'DIFFERENCES')

# the live road: the screen against the mirror's frame (gen_live_road), drawn as the precalculated road's are
import gen_live_road as LRD
okr = True
for f in frames + [61]:
    fr = gen_road.as_vfaces(LRD.frame(f % gen_road.NFR))
    rs = P(); gen_cube.span_fill(rs, fr); rs = rs.img()
    for fill in range(4):
        img, n, left = run(3, fill, f % gen_road.NFR, live=1)
        ref = rs
        diff = int(((img != ref) & (ref != 0)).sum())
        print('live road  frame %3d  %-12s %8d instructions  pixels off the reference %5d  scratch left %d' % (f, FN[fill], n, diff, left))
        if fill < 2 and diff: okr = False
        if left: okr = False
M.ww(S['live'], 0)
print('live road', 'OK' if okr else 'DIFFERENCES')

# the patterns: 7 CPU, 8 blitter spans (exact against gen_cube.pattern_fill), 9 the mask by the line mode and area fill
okp = True
for f in frames:
    for scene, F, big in ((1, CF, 0), (2, TF, 0), (3, RF, 0), (1, CFB, 1), (2, TFB, 1)):
        fr = F[f % len(F)] if scene != 3 else gen_road.as_vfaces(F[f % len(F)])
        rp = P(); gen_cube.pattern_fill(rp, fr); rp = rp.img()
        edge = np.zeros((200, 320), bool)
        for (a_, b_), _ in fr.get('edges', []):
            (x0, y0), (x1, y1) = fr['v'][a_], fr['v'][b_]
            for t in np.linspace(0, 1, 600):
                x, y = int(round(x0 + (x1 - x0) * t)), int(round(y0 + (y1 - y0) * t))
                edge[max(0, y - 1):y + 2, max(0, x - 1):x + 2] = True
        for fill in (7, 8, 9):
            img, n, left = run(scene, fill, f % len(F), big=big)
            if scene == 3: diff = int(((img != rp) & (rp != 0)).sum())
            else: diff = int(((img != rp) & ~edge).sum())
            print('pattern %s%-5s frame %3d  fill %d %8d instructions  pixels off the reference %5d  scratch left %d'
                  % ('big ' if big else '', ['', 'cube', 'torus', 'road'][scene], f, fill, n, diff, left))
            if fill < 9 and diff: okp = False
            if left: okp = False
            pics.append(img)
M.ww(S['big'], 0)
try:
    cv2.imwrite('/tmp/t3d_pat.png', cv2.resize(pal[np.vstack([np.hstack(pics[-15:][k:k + 3]) for k in range(0, 15, 3)])], None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST))
except Exception as e: print(e)
print('patterns', 'OK' if okp else 'DIFFERENCES')

# the full-screen fill: every fill exact against the mirrors (span: solid; the patterns: pattern_fill)
import gen_fill as GF
okf = True
for f in (0, 7):
    for fill in (0, 1, 7, 8, 10, 11, 12, 13):
        img, n, left = run(4, fill, f)
        rp = P(); (gen_cube.pattern_fill if fill in (7, 8, 11, 13) else gen_cube.span_fill)(rp, GF.frame(f)); rp = rp.img()
        diff = int((img != rp).sum())
        print('fill frame %d (colour %2d) fill %2d %8d instructions  pixels off the reference %5d' % (f, GF.colour(f), fill, n, diff))
        if diff: okf = False
print('full-screen fill', 'OK' if okf else 'DIFFERENCES')

# flip, zoom, rotate (the CPU's): exact against gen_img's mirror
import gen_img as GI
oki = True
for f in (0, 3):
    for fill in (0, 2, 3, 4, 5, 6, 7, 8):
        img, n, left = run(5, fill, f)
        ref = GI.screen(fill, f)
        diff = int((img != ref).sum())
        print('image %d %-16s %9d instructions  pixels off the reference %5d' % (f, GI.NAMES[fill], n, diff))
        if diff: oki = False
print('flip zoom rotate', 'OK' if oki else 'DIFFERENCES')

# the shaded fills (14-29: the ST's 10-25): the CPU's every look, the blitter's a-level-a-row ones - exact against
# gen_shade's mirror
import gen_shade as GSH
oks = True
CL, TL = GSH.cube_levels(), GSH.torus_levels()
for f in frames:
    for scene, F, L, hue in ((1, CF, CL, GSH.cube_hue), (2, TF, TL, GSH.torus_hue)):
        fr = F[f % len(F)]
        for k, lk in enumerate(GSH.LOOKS):
            for fill in [14 + 2 * k] + ([15 + 2 * k] if lk in ('1y', 'cy', 'ry') else []):
                ref = P(); GSH.shade_fill(ref, fr, L[f % len(F)], k, [hue(idx) for c, idx in fr['faces']])
                img, n, left = run(scene, fill, f % len(F))
                diff = int((img != ref.img()).sum())
                print('shade %-5s frame %3d  fill %2d %-28s %8d instructions  pixels off the reference %5d'
                      % (['', 'cube', 'torus'][scene], f, fill, GSH.NAMES[k] + (' blt' if fill & 1 else ' cpu'), n, diff))
                if diff: oks = False
print('shaded', 'OK' if oks else 'DIFFERENCES')
