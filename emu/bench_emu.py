# run the report in the emulator: press R (Bconin), let it run, keep BLTBNCH2.PDF
import sys, os, time; sys.path.insert(0, '.'); sys.path.insert(0, '..')
from m68k import Machine, BusError, AddrError, CPUException, Exit
from syms import prg_syms
prg, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
data = open(prg, 'rb').read(); S = prg_syms(data)
M = Machine(); M.load_prg(data); M.filedir = out
M.keys = [(0, 0x13)]                                   # R
M.frames = lambda: 0
t0 = time.time(); last = -1
s0 = None
try:
    while M.icount < 900_000_000:
        if s0 is None and M.pc == M.text + S['main']:
            s0 = M.rl(M.text + S['scr0']); s1 = M.rl(M.text + S['scr1']); M.blt.guard = ((s0, s0 + 32000), (s1, s1 + 32000), (M.text + S['scratch'], M.text + S['scratch'] + 8000))
        M.step()
        if M.icount % 2_000_000 == 0:
            b = M.rw(M.text + S['bcfg']); on = M.rw(M.text + S['bench'])
            if b != last: print('config', b, 'bench', on, '%.0fs' % (time.time() - t0), flush=True); last = b
            if not on and M.rw(M.text + S['bmsgt']): print('done: message', M.rw(M.text + S['bmsg'])); break
except (BusError, AddrError, CPUException, Exit) as e:
    print('STOP', e, hex(M.pc - M.text))
print('instructions', M.icount, os.listdir(out))
import gen_report as G
for r in range(2 * G.NC):
    a = M.text + S['results'] + r * 16
    t, f, p, q = (M.rl(a + 4 * k) for k in range(4))
    c = G.CFG[r % G.NC]
    if r % G.NC < 9 or r % G.NC in (9, 21, 25): print('sync' if r < G.NC else 'free', c['view'], c['a'], c['b'], 'ticks', t, 'frames', f, 'pixels', p, 'polys', q)
