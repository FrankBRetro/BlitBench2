# BlitBench 2 in the Amiga model: the line routines against references (the CPU's: the ST's Bresenham; the blitter's:
# the line mode's 4S - 2L rule), every colour and octant; then whole frames of the motion, both methods
import sys, os, random, subprocess, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_ami
from amodel import AMachine
from syms import prg_syms
ORG = 0xc00000                                     # (slow RAM: the program, as AmigaDOS would load it)
src = gen_ami.source(ORG); open('/tmp/ami_t.s', 'w').write(src)
r = subprocess.run(['/tmp/rmacb/rmac/rmac', '-fr', '-o', '/tmp/ami_t.bin', '-l*/tmp/ami_t.lst', '/tmp/ami_t.s'], capture_output=True, text=True)
assert not r.returncode, r.stdout
binr = open('/tmp/ami_t.bin', 'rb').read()
# symbols from the listing's symbol table
import re
S = {}
for ln in open('/tmp/ami_t.lst'):
    for nm, v, t in re.findall(r'(\S+) ([0-9A-F]{16})  ([tadb])', ln):
        S[nm] = int(v, 16) + (ORG if t == 't' else 0)
M = AMachine()
M.mem[0x80000:0x80000 + len(binr)] = binr
HALT = 0x1e00
def call(name, **regs):
    M.A[7] = 0x1f000; M.push(HALT); M.pc = S[name]
    for k, v in regs.items(): (M.A if k[0] == 'a' else M.D)[int(k[1])] = v
    n = 0
    while M.pc != HALT:
        M.step(); n += 1
        if n > 5_000_000: raise RuntimeError('runaway in ' + name)
    return n
SCR0 = 0x40000
M.wl(S['scrs'], SCR0); M.wl(S['scrs'] + 4, SCR0 + 32000); M.wl(S['drawscr'], SCR0)
call('blt_fix')
def ref_cpu(x0, y0, x1, y1):           # the ST's: err = L/2, minus S each step, step the minor axis when < 0
    dx, dy = x1 - x0, y1 - y0
    pts = []
    if abs(dy) >= abs(dx):
        if dy < 0: x0, y0, x1, y1 = x1, y1, x0, y0; dx, dy = -dx, -dy
        sx_ = 1 if dx >= 0 else -1; adx = abs(dx); err = dy >> 1; x = x0
        for i in range(dy + 1):
            pts.append((x, y0 + i)); err -= adx
            if err < 0: err += dy; x += sx_
    else:
        if dx < 0: x0, y0, x1, y1 = x1, y1, x0, y0; dx, dy = -dx, -dy
        sy_ = 1 if dy >= 0 else -1; ady = abs(dy); err = dx >> 1; y = y0
        for i in range(dx + 1):
            pts.append((x0 + i, y)); err -= ady
            if err < 0: err += dx; y += sy_
    return pts
def ref_blt(x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0; sx_, sy_ = (1 if dx >= 0 else -1), (1 if dy >= 0 else -1)
    adx, ady = abs(dx), abs(dy); pts = []
    if adx >= ady:
        e = 4 * ady - 2 * adx; y = y0
        for i in range(adx + 1):
            pts.append((x0 + i * sx_, y))
            if e >= 0: y += sy_; e += 4 * (ady - adx)
            else: e += 4 * ady
    else:
        e = 4 * adx - 2 * ady; x = x0
        for i in range(ady + 1):
            pts.append((x, y0 + i * sy_))
            if e >= 0: x += sx_; e += 4 * (adx - ady)
            else: e += 4 * adx
    return pts
random.seed(5); bad = {0: 0, 1: 0}
for k in range(160):
    x0, y0, x1, y1 = random.randint(0, 319), random.randint(0, 199), random.randint(0, 319), random.randint(0, 199)
    c = random.randint(0, 15)
    for mode, fn, ref in ((0, 'cpu_line', ref_cpu), (1, 'blt_line', ref_blt)):
        M.mem[SCR0:SCR0 + 32000] = bytes([0x5a]) * 32000
        before = M.screen(SCR0).copy()
        call(fn, d0=x0, d1=y0, d2=x1, d3=y1, d4=c)
        img = M.screen(SCR0)
        want = before.copy()
        for x, y in ref(x0, y0, x1, y1): want[y, x] = c
        if (img != want).any(): bad[mode] += 1
print('lines 160 each, every colour: CPU wrong', bad[0], ' blitter wrong', bad[1])
# whole frames: the motion, 40 lines, both methods; the frame's pixels the same apart from half-pixel rounding
for mode in (0, 1):
    M.ww(S['mode'], mode); M.ww(S['nlines'], 160); M.ww(S['tick'], 0); M.ww(S['head'], 0); M.ww(S['buf'], 0)
    M.mem[SCR0:SCR0 + 64000] = bytes(64000); M.wl(S['hcount'], 0)
    for i in range(255): call('step_motion')
    for f in range(4):
        M.ww(S['buf'], f & 1); M.wl(S['drawscr'], SCR0 + 32000 * (f & 1))
        call('step_motion'); call('erase_old'); call('draw_new')
    img = M.screen(SCR0 + 32000 * 1)
    np.save('/tmp/ami_frame_%d.npy' % mode, img)
    print('mode', mode, 'pixels set', int((img > 0).sum()), 'pixels counted', M.rl(S['pxall']))
a0, a1 = np.load('/tmp/ami_frame_0.npy'), np.load('/tmp/ami_frame_1.npy')
print('CPU vs blitter frames: pixels differing', int((a0 != a1).sum()))
