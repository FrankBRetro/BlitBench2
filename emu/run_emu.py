# Run BLTBNCHT.PRG in the m68k.py model: stops at the first fault with the instruction history (as listing lines),
# saves the displayed screen at each test step (the 'move.w #$a100,d7' hook) as PNG.
import sys, re, os, time
from PIL import Image
sys.path.insert(0, os.path.dirname(__file__))
from m68k import Machine, BusError, AddrError, CPUException, Exit
from syms import prg_syms
import random
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import model
T = model.tables(); ST = model.smudge_tables(); T2 = model.tables2()
import gen_cube, gen_torus, gen_road
CF = gen_cube.frames(); TF = gen_torus.frames(); RF = gen_road.frames()
CFB = gen_cube.frames(big=True); TFB = gen_torus.frames(big=True)
import gen_live, gen_live_road, gen_fill, gen_img, gen_shade
SHL = {}
def shlev(kind, big):
    k = (kind, big)
    if k not in SHL: SHL[k] = {'c': gen_shade.cube_levels, 't': gen_shade.torus_levels}[kind](big)
    return SHL[k]
import stencil_art; IMGS = stencil_art.images()

prg, lst = sys.argv[1], sys.argv[2]
out = sys.argv[3] if len(sys.argv) > 3 else 'emu_out'
maxinstr = int(sys.argv[4]) if len(sys.argv) > 4 else 200_000_000
blitter = os.environ.get('NOBLT') is None
os.makedirs(out, exist_ok=True)
# listing: TEXT offset -> source line
L = {}; syms = {}
for ln in open(lst, errors='replace'):
    m = re.match(r'^\s*\d+\s+\d+\s+([0-9A-F]{8})\s+[0-9A-Fx]+\s+(.*)$', ln.rstrip('\n'))
    if m: L.setdefault(int(m.group(1), 16), m.group(2).strip())
    m2 = re.match(r'^\s*\d+\s+\d+\s+([0-9A-F]{8})\s+(\S+?):', ln)
cur = None
M = Machine(blitter=blitter)
M.load_prg(open(prg, 'rb').read())
S = prg_syms(open(prg, 'rb').read())
import struct as _st
_tl, _dl = _st.unpack('>II', open(prg, 'rb').read()[2:10])
def _end(a, b):     # a protected range [a, b), cut short at the live 3D's work areas (gen_live, gen_live_road) inside it
    for n in ('lsintab', 'lr_world', 'ffilltab', 'imgtab'):
        if n in S and a < S[n] < b: b = S[n]
    return M.text + b
M.protect = ((M.text + S['cpu_kinds'], _end(S['cpu_kinds'], S['cbline'])), (M.text + S['cubedat'], _end(S['cubedat'], S['tline'])),
             (M.text + S['torusdat'], _end(S['torusdat'], S['rline'])), (M.text + S['roaddat'], _end(S['roaddat'], _tl + _dl)))   # (the live 3D's work areas after it)
_s0 = None
if os.environ.get('START'): M.wl(M.text + S['frames'], int(os.environ['START']) * 20)   # (START=n: from step n; the emulator's build: STEPF 20)
def var(n, i=0): return M.rw(M.text + S[n] + 2 * i)
def check_cube():
    b = var('buf') ^ 1
    f = var('cbfr', b); fill = var('fill'); mode = var('mode')
    fr = gen_live.cube(f, bool(var('big')))[1] if var('live') else (CFB if var('big') else CF)[f]
    R = model.Screen()
    if fill >= 10: gen_shade.shade_fill(R, fr, shlev('c', bool(var('big')))[f], (fill - 10) // 2, [gen_shade.cube_hue(idx) for c, idx in fr['faces']], bool(var('tuned')))
    elif fill >= 6: gen_cube.pattern_fill(R, fr)
    elif fill >= 4: gen_cube.stencil_fill(R, fr, IMGS)
    else: (gen_cube.span_fill if fill < 2 else gen_cube.xor_fill)(R, fr)
    for (a, bb), m in (fr['edges'] if fill < 10 else []):
        (x0, y0), (x1, y1) = fr['v'][a], fr['v'][bb]
        col = fr['ecol'][(a, bb)] if fill not in (4, 5) else 1

        if mode == 0: model.cpu_line(R, x0, y0, x1, y1, col)
        else: model.blt_line2(R, T, T2, x0, y0, x1, y1, col)
    raw = np.frombuffer(bytes(M.mem[M.vbase:M.vbase + 32000]), dtype='>u2').reshape(200, 20, 4)
    E = model.Screen()
    for p in range(4): E.p[p] = raw[:, :, p]
    d = (R.pix()[22:] != E.pix()[22:])
    if d.any():
        ys, xs = np.nonzero(d); Image.fromarray((d * 255).astype(np.uint8)).save('%s/diff_cube_%d_%d.png' % (out, fill, mode))
    return 'CUBE fill %d, lines %d, frame %d: %s' % (fill, mode, f, 'screen = reference' if not d.any() else '%d PIXELS DIFFER (first at x %d y %d)' % (d.sum(), xs[0], ys[0] + 22))
def check_torus():
    b = var('buf') ^ 1
    f = var('cbfr', b); fill = var('fill')
    fr = gen_live.torus(f, bool(var('big')))[1] if var('live') else (TFB if var('big') else TF)[f]
    R = model.Screen()
    if fill >= 10: gen_shade.shade_fill(R, fr, shlev('t', bool(var('big')))[f], (fill - 10) // 2, [gen_shade.torus_hue(idx) for c, idx in fr['faces']], bool(var('tuned')))
    else: (gen_cube.pattern_fill if fill >= 6 else gen_cube.span_fill if fill < 2 else gen_torus.xor_faces)(R, fr)
    raw = np.frombuffer(bytes(M.mem[M.vbase:M.vbase + 32000]), dtype='>u2').reshape(200, 20, 4)
    E = model.Screen()
    for p in range(4): E.p[p] = raw[:, :, p]
    d = (R.pix()[22:] != E.pix()[22:])
    if d.any():
        ys, xs = np.nonzero(d); np.save('%s/diff_torus_%d.npy' % (out, fill), np.stack([R.pix(), E.pix()]))
    sc = M.mem[M.text + S['scratch']:M.text + S['scratch'] + 8000]
    return 'TORUS fill %d, frame %d, %d faces: %s%s' % (fill, f, len(fr['faces']), 'screen = reference' if not d.any() else '%d PIXELS DIFFER (first at x %d y %d)' % (d.sum(), xs[0], ys[0] + 22),
                                                     '' if not any(sc) else ', SCRATCH NOT CLEAR')
def check_road():
    b = var('buf') ^ 1
    f = var('cbfr', b); fill = var('fill'); fr = gen_road.as_vfaces(gen_live_road.frame(f) if var('live') else RF[f])
    R = model.Screen()
    for y in range(22, 200):
        c = gen_road.SKY if y < gen_road.HZ else gen_road.GRASS
        for p in range(4): R.p[p, y, :] = 0xffff if c >> p & 1 else 0
    (gen_cube.pattern_fill if fill >= 6 else gen_cube.span_fill if fill < 2 else gen_torus.xor_faces)(R, fr)
    raw = np.frombuffer(bytes(M.mem[M.vbase:M.vbase + 32000]), dtype='>u2').reshape(200, 20, 4)
    E = model.Screen()
    for p in range(4): E.p[p] = raw[:, :, p]
    d = (R.pix()[22:] != E.pix()[22:])
    if d.any():
        ys, xs = np.nonzero(d); np.save('%s/diff_road_%d.npy' % (out, fill), np.stack([R.pix(), E.pix()]))
    sc = M.mem[M.text + S['scratch']:M.text + S['scratch'] + 8000]
    return 'ROAD fill %d, frame %d, %d polygons: %s%s' % (fill, f, len(fr['faces']), 'screen = reference' if not d.any() else '%d PIXELS DIFFER (first at x %d y %d)' % (d.sum(), xs[0], ys[0] + 22),
                                                       '' if not any(sc) else ', SCRATCH NOT CLEAR')
def check_fill():
    b = var('buf') ^ 1
    f = var('cbfr', b); fill = var('fill'); fr = gen_fill.frame(f)
    R = model.Screen()
    (gen_cube.pattern_fill if fill in (6, 7, 9) else gen_cube.span_fill)(R, fr)
    raw = np.frombuffer(bytes(M.mem[M.vbase:M.vbase + 32000]), dtype='>u2').reshape(200, 20, 4)
    E = model.Screen()
    for p in range(4): E.p[p] = raw[:, :, p]
    d = (R.pix()[22:] != E.pix()[22:])
    if d.any(): ys, xs = np.nonzero(d)
    return 'FILL fill %d, frame %d, colour %d: %s' % (fill, f, gen_fill.colour(f), 'screen = reference' if not d.any() else '%d PIXELS DIFFER (first at x %d y %d)' % (d.sum(), xs[0], ys[0] + 22))
def check_img():
    b = var('buf') ^ 1
    f = var('cbfr', b); fill = var('fill')
    ref = gen_img.screen(fill, f)
    raw = np.frombuffer(bytes(M.mem[M.vbase:M.vbase + 32000]), dtype='>u2').reshape(200, 20, 4)
    E = model.Screen()
    for p in range(4): E.p[p] = raw[:, :, p]
    d = (ref[22:] != E.pix()[22:])
    if d.any(): ys, xs = np.nonzero(d); Image.fromarray(np.hstack([ref, E.pix()]) * 16).save('%s/diff_img_%d.png' % (out, fill))
    return 'IMAGE %s, image %d: %s' % (gen_img.NAMES[fill], f, 'screen = reference' if not d.any() else '%d PIXELS DIFFER (first at x %d y %d)' % (d.sum(), xs[0], ys[0] + 22))
def check():
    if var('scene') == 5: return check_img()
    if var('scene') == 4: return check_fill()
    if var('scene') == 3: return check_road()
    if var('scene') == 2: return check_torus()
    if var('scene'): return check_cube()
    b = var('buf') ^ 1                                   # the buffer on screen: drawn this frame
    n = var('hcount', b); head = var('hhead', b); mode = var('mode')
    R = model.Screen()
    for age in range(n - 1, -1, -1):
        a = M.text + S['ring'] + ((head - age) & 511) * 8
        x0, y0, x1, y1 = (M.rw(a + k * 2) for k in range(4))
        c = 1 + age * 14 // n
        if mode == 0: model.cpu_line(R, x0, y0, x1, y1, c)
        else: model.blt_line2(R, T, T2, x0, y0, x1, y1, c)
    raw = np.frombuffer(bytes(M.mem[M.vbase:M.vbase + 32000]), dtype='>u2').reshape(200, 20, 4)
    E = model.Screen()
    for p in range(4): E.p[p] = raw[:, :, p]
    dd = (R.pix()[22:] != E.pix()[22:]); d = dd.sum()
    if d:
        ys, xs = np.nonzero(dd)
        print('   first diffs (x, y, ref, emu):', [(int(x), int(y) + 22, int(R.pix()[y + 22, x]), int(E.pix()[y + 22, x])) for x, y in zip(xs[:8], ys[:8])])
        np.save('%s/diff_%d.npy' % (out, M.D[6] & 0xffff), np.stack([R.pix(), E.pix()]))
        global DUMP; DUMP = (b, n, head)
    return 'mode %d, %d lines: %s' % (mode, n, 'screen = reference' if d == 0 else '%d PIXELS DIFFER' % d)
def where(pc):
    o = pc - M.text
    return '$%06x +%05x  %s' % (pc, o, L.get(o, '?'))
shots = 0; t0 = time.time()
try:
    while M.icount < maxinstr:
        pc = M.pc
        if M.mem[pc] == 0x3e and M.mem[pc + 1] == 0x3c:
            w = (M.mem[pc + 2] << 8) | M.mem[pc + 3]
            if w == 0xa100:
                pix, rgb = M.screen_rgb()
                Image.fromarray(rgb).resize((640, 400), Image.NEAREST).save('%s/shot%d.png' % (out, M.D[6] & 0xffff))
                print('shot %d at %d instr, %d VBL, %.0fs: %s' % (M.D[6] & 0xffff, M.icount, M.vbls, time.time() - t0, check()), flush=True)
                shots += 1
            elif w == 0xa0ff: print('END hook'); break
            elif w == 0xa0ee:
                print('CRASH hook: vector $%x, frame on the stack:' % (M.D[6] & 0xff), ' '.join('%04x' % M.rw(M.A[7] + i * 2) for i in range(7)))
                for pc in M.hist[-40:]: print('  ', where(pc))
                break
        if _s0 is None and pc == M.text + S['main']:
            _s0 = M.rl(M.text + S['scr0']); _s1 = M.rl(M.text + S['scr1']); M.blt.guard = ((_s0, _s0 + 32000), (_s1, _s1 + 32000), (M.text + S['scratch'], M.text + S['scratch'] + 8000))
        M.step()
    else:
        print('instruction limit')
except (BusError, AddrError, CPUException, Exit, IndexError) as e:
    print('STOP:', type(e).__name__, e)
    print('at', where(M.hist[-1]))
    print('history:')
    for pc in M.hist[-40:]: print('  ', where(pc))
    print('D', ' '.join('%08x' % d for d in M.D))
    print('A', ' '.join('%08x' % a for a in M.A))
pix, rgb = M.screen_rgb()
Image.fromarray(rgb).resize((640, 400), Image.NEAREST).save('%s/last.png' % out)
print('instr %d, VBLs %d, blits %d, blit words %d' % (M.icount, M.vbls, M.blt.blits if M.blt else 0, M.blt.words if M.blt else 0))
