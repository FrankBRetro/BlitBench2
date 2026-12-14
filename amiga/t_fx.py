# FXLAB's effects on the A500 (scene 6) in the Amiga model: the program started with exec / dos / graphics stubbed,
# then fa_init / fa_frame called for frames of each effect (the blitter's and the CPU's), the screens checked against
# the STE's Python model with the A500's lines (gen_amifx.model). t_fx.py [frames] [effects...]
import sys, os, re, subprocess
import numpy as np
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here); sys.path.insert(0, os.path.dirname(here))
import gen_ami, gen_amifx
from amodel import AMachine
ORG = 0xc00000
src = gen_ami.source(ORG).replace('MEASV\t\tequ\t75', 'MEASV\t\tequ\t1').replace('WARM\t\tequ\t4', 'WARM\t\tequ\t1')
src = re.sub(r'\nNC\t\tequ\t\d+', '\nNC\t\tequ\t1', src)
open('/tmp/ami_fx.s', 'w').write(src)
r = subprocess.run(['/tmp/rmacb/rmac/rmac', '-fr', '-o', '/tmp/ami_fx.bin', '-l*/tmp/ami_fx.lst', '/tmp/ami_fx.s'], capture_output=True, text=True)
assert not r.returncode and 'rror' not in r.stdout + r.stderr, r.stdout + r.stderr
S = {}
for ln in open('/tmp/ami_fx.lst'):
    for nm, v, t in re.findall(r'(\S+) ([0-9A-F]{16})  ([tadb])', ln): S[nm] = int(v, 16) + (ORG if t == 't' else 0)
M = AMachine(); b = open('/tmp/ami_fx.bin', 'rb').read()
M.mem[0x80000:0x80000 + len(b)] = b
EXEC, DOS, GFX = 0x8000, 0x9000, 0xa000
for base in (EXEC, DOS, GFX):
    for off in range(6, 600, 6): M.ww(base - off, 0x4e4d); M.ww(base - off + 2, 0x4e75)
M.wl(4, EXEC)
def cstr(a):
    s = ''
    while M.rb(a): s += chr(M.rb(a)); a += 1
    return s
def trap(n):
    pc = M.pc - 2; lib = min((b for b in (EXEC, DOS, GFX) if b > pc), key=lambda b: b - pc); lvo = pc - lib
    if lib == EXEC:
        if lvo == -552: M.D[0] = DOS if cstr(M.A[1]) == 'dos.library' else GFX
        elif lvo == -198: M.D[0] = 0x20000 if M.D[0] <= 0x60000 else 0
        elif lvo == -276: M.D[0] = 0
    elif lib == DOS:
        if lvo == -30: M.D[0] = 0
        elif lvo == -48: M.D[0] = M.D[3]
        elif lvo == -60: M.D[0] = 0x888
M.trap = trap
def call(label, limit=200_000_000):
    M.A[7] = 0x1f000; M.push(0x1e00); M.pc = S[label]; n = 0
    while M.pc != 0x1e00:
        M.step(); n += 1
        if n > limit: raise RuntimeError('runaway in %s' % label)
    return n
print('start:', call('start'), 'instructions')
scrs = [M.rl(S['scrs'] + 4 * i) for i in range(3)]
NFR = int(sys.argv[1]) if len(sys.argv) > 1 else 6
KS = [int(x) for x in sys.argv[2:]] or gen_amifx.EFFECTS
from PIL import Image
for k in KS:
    ref = gen_amifx.model(k, NFR)
    for meth, fill in ((1, k), (0, k + gen_amifx.NB)):
        M.ww(S['scene'], 6); M.ww(S['fill'], fill); M.wl(S['drawscr'], scrs[0])
        call('clear_both'); call('fa_init')
        bad = 0; ins = []
        for f in range(NFR):
            M.wl(S['drawscr'], scrs[f % 3]); M.ww(S['buf'], f % 3)
            ins.append(call('fa_frame'))
            got = M.screen(scrs[f % 3])
            d = (got != ref[f]).sum()
            if d:
                bad += 1
                if bad == 1:
                    ys, xs = np.nonzero(got != ref[f]); print('   frame %d: %d pixels differ, first at (%d, %d)' % (f, d, xs[0], ys[0]))
                    Image.fromarray(np.hstack([got, ref[f]]) * 16).save('/tmp/tfx_%d_%d.png' % (k, meth))
        print('%2d %-22s %-7s frames %d, bad %d, instructions a frame %d' % (k, gen_amifx.gen_fx.SHORT[k], 'blitter' if meth else 'CPU', NFR, bad, sum(ins[1:]) // max(1, len(ins) - 1)))
# the rasters: the copper list after a frame against the tint table (the model's), for each effect asked
for k in KS:
    M.ww(S['scene'], 6); M.ww(S['fill'], k + 2 * gen_amifx.NB); M.wl(S['drawscr'], scrs[0]); call('clear_both'); call('fa_init')
    for f in range(3):
        M.wl(S['drawscr'], scrs[f % 3]); M.ww(S['buf'], f % 3); call('fa_frame')
    cop = M.rl(S['cops']); M.A[1] = cop
    call('set_palette')
    pal = [M.rw(M.rl(S['fapals'] + 4 * k) + 2 * i) for i in range(16)]
    tab = gen_amifx.tint_table(pal, gen_amifx.gen_fx.BFX[k][5])
    y0, y1 = gen_amifx.gen_fx.ROWS[k]; n = (y1 - y0) // 2; ts = ((2 * 6) >> 2) % 200       # (ft was 2 for the last frame)
    po = 9 * 4 + 32
    bad = sum(1 for c in range(16) if M.rw(cop + po + 4 * c + 2) != tab[ts + y0][c])
    o = gen_amifx.RASOFF
    for i in range(1, n + 1):
        L = y0 + 2 * i
        if M.rw(cop + o) != ((0x2c + L - 1) << 8 | 0xdf) or M.rw(cop + o + 2) != 0xfffe: bad += 1
        for c in range(1, 16):
            if M.rw(cop + o + 4 * c) != 0x180 + 2 * c or M.rw(cop + o + 4 * c + 2) != tab[ts + L][c]: bad += 1
        o += 64
    if M.rl(cop + o) != 0xfffffffe: bad += 1
    print('%2d rasters: %d changes (rows %d-%d), copper list bad %d' % (k, n, y0, y1, bad))
