# Dull Playfield's cost a frame, counted in the model: the blitter's bus accesses (each word's reads and write) and
# the CPU's in the effect's own code (opcode and operand fetches, reads, writes; mulu and divu's extra time added).
# At 4 cycles an access, 8 MHz: 0.5 us an access. Usage: T0=380 python3 perfhp2.py [frames]
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'LINES', 'emu'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import m68k
from m68k import Machine
from syms import prg_syms
import fx_list
K = [i for i, f in enumerate(fx_list.FX) if f['init'] == 'fxp2_init'][0]
data = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'FXLAB.PRG'), 'rb').read(); S = prg_syms(data)
N = int(sys.argv[1]) if len(sys.argv) > 1 else 6
C = dict(blt=0, cpu=0, extra=0, blits=0); inblt = [False]
_run = m68k.Blitter.run
def run(b):
    r = b.r
    if r['yc']:
        hop = r['hop'] & 3; lop = r['op'] & 15; sm = r['ctrl'] & 0x20
        src = lop not in (0, 5, 10, 15) and ((hop & 2) or (hop == 1 and sm))
        dst = lop not in (0, 3, 12, 15)
        xc = r['xc'] or 65536; yc = r['yc']
        em = r['em1'] != 0xffff or r['em3'] != 0xffff
        acc = xc * yc * (1 + (1 if src else 0) + (1 if dst else 0))
        if src and r['skew'] & 0x80: acc += yc
        if em and not dst: acc += 2 * yc
        C['blt'] += acc; C['blits'] += 1
    c = b.m.count; b.m.count = False
    try: return _run(b)
    finally: b.m.count = c
m68k.Blitter.run = run
lo = S['fxp2_init']; hi = max(v for k, v in S.items() if k.startswith('fxp2') and not k[4:5].isalpha() or k in ('fxp2_layer', 'fxp2_birds'))
hi = S['fxp2sa']                                    # (the code's end: the tables after it)
code = [(S[k], S[k] + 0x400) for k in ('fxp2_birds', 'fxp2_layer')]
def ours(pc): return lo <= pc - M.text < hi or any(a <= pc - M.text < b for a, b in code) or (S['blit_go'] <= pc - M.text < S['blit_go'] + 24)
M = Machine(); M.load_prg(data)
for nm in ('rw', 'ww', 'rb', 'wb'):
    f = getattr(Machine, nm)
    def w(s, *a, _f=f):
        if s.count: C['cpu'] += 1
        return _f(s, *a)
    setattr(Machine, nm, w)
Machine.count = False
_ex = Machine.exec
def ex(s, op, pc0):
    s.count = ours(pc0)
    if s.count:
        if op & 0xf1c0 in (0xc0c0, 0xc1c0): C['extra'] += 38 // 4     # (mulu, muls: about 38 + 2n cycles)
        if op & 0xf1c0 in (0x80c0, 0x81c0): C['extra'] += 140 // 4    # (divu)
    r = _ex(s, op, pc0); s.count = False; return r
Machine.exec = ex
poked = False; ft0 = None; last = -1; rows = []
while True:
    M.step()
    if not poked and M.vbls >= 2: M.ww(M.text + S['fxi'], K); M.ww(M.text + S['skip'], 1); poked = True
    if poked and ft0 is None and M.rw(M.text + S['fxi']) == K and M.rw(M.text + S['ft']) >= 1:
        ft0 = 1; M.wl(M.text + S['fx0'], (M.rl(0x462) - int(os.environ.get('T0', '0'))) & 0xffffffff)
    ft = M.rw(M.text + S['ft'])
    if ft0 and ft != last:
        if last >= 2: rows.append((M.rw(M.text + S['fxp2tm']), dict(C)))
        for k in C: C[k] = 0
        last = ft
        if len(rows) >= N: break
for t, c in rows:
    b = c['blt'] * 0.5e-3; p = (c['cpu'] + c['extra']) * 0.5e-3
    print('t %3d: blitter %6d acc %5.1f ms, CPU %5d acc %4.1f ms, %3d blits: %5.1f ms' % (t, c['blt'], b, c['cpu'] + c['extra'], p, c['blits'], b + p))
