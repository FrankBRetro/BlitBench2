# The live 3D maths (gen_live.py) in the 68000 model against its Python mirror: every frame of the cube, big cube,
# torus and big torus - the records byte for byte (the parts the record uses). Also how close it comes to the
# precalculated frames (the same turn, floats there), and the instructions it takes.
import os, re, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here); sys.path.insert(0, os.path.join(here, 'amiga'))
import gen_live as LV, gen_cube as G, gen_torus as T
from m68k import Machine
L = []; a = L.append
def words(name, v, per=16):
    a(name + ':')
    for i in range(0, len(v), per): a('\tdc.w\t' + ','.join(str(x) for x in v[i:i + per]))
a('\t.68000\n\t.org\t$10000')
a('big:\tdc.w\t0')
a(LV.asm())
LV.data(a, words)
open('/tmp/live_t.s', 'w').write('\n'.join(L) + '\n')
r = subprocess.run(['/tmp/rmacb/rmac/rmac', '-fr', '-o', '/tmp/live_t.bin', '-l*/tmp/live_t.lst', '/tmp/live_t.s'], capture_output=True, text=True)
assert not r.returncode and 'rror' not in r.stdout + r.stderr, r.stdout + r.stderr
S = {}
for ln in open('/tmp/live_t.lst'):
    for nm, v, t in re.findall(r'(\S+) ([0-9A-F]{16})  ([tadb])', ln): S[nm] = int(v, 16) + (0x10000 if t == 't' else 0)
M = Machine(ramsize=0x80000); b = open('/tmp/live_t.bin', 'rb').read(); M.mem[0x10000:0x10000 + len(b)] = b
def call(name, d7):
    M.A[7] = 0x7f000; M.push(0x1e00); M.pc = S[name]; M.D[7] = d7; n = 0
    while M.pc != 0x1e00:
        M.step(); n += 1
    return n
def used(rec, kind):
    if kind == 'cube':
        nf = int.from_bytes(rec[40:42], 'big'); ne = int.from_bytes(rec[60:62], 'big')
        return rec[:42 + 6 * nf] + rec[60:62 + 4 * ne]
    nf = int.from_bytes(rec[T.OFF_N:T.OFF_N + 2], 'big')
    return rec[:T.OFF_F + 6 * nf]
bad = 0
for kind, fn, label, N in (('cube', LV.cube, 'live_cube', G.NFR), ('torus', LV.torus, 'live_torus', T.NFR)):
    for big in (0, 1):
        M.ww(S['big'], big); worst = 0; ns = []; close = 0
        PF = (G.frames(bool(big)) if kind == 'cube' else T.frames(bool(big)))
        for f in range(N):
            n = call(label, f); ns.append(n)
            got = bytes(M.mem[S['lrec']:S['lrec'] + (128 if kind == 'cube' else T.REC)])
            want, fr = fn(f, bool(big))
            if used(got, kind) != used(want, kind):
                bad += 1
                if bad < 4: print('DIFF', kind, big, f, got[:48].hex(), want[:48].hex())
            pv = PF[f]['v']; worst = max(worst, max(max(abs(x - X), abs(y - Y)) for (x, y), (X, Y) in zip(fr['v'], pv)))
            close += set(map(tuple, (i for _, i in fr['faces']))) == set(map(tuple, (i for _, i in PF[f]['faces'])))
        print('%-5s big %d: %d frames, records as the mirror %s; the corners within %d pixel(s) of the precalculated; '
              'the same faces seen in %d of %d; %d-%d instructions a frame (mean %d)'
              % (kind, big, N, 'all' if not bad else 'NOT ALL', worst, close, N, min(ns), max(ns), sum(ns) // N))
print('OK' if not bad else 'DIFFERENCES')
