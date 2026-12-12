# The live road (gen_live_road.py) in the 68000 model against its Python mirror: every frame's record byte for byte;
# the instructions it takes; how close it comes to the precalculated road.
import os, re, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here); sys.path.insert(0, os.path.join(here, 'amiga'))
import gen_live_road as LR, gen_road as R
from m68k import Machine
L = []; a = L.append
def words(name, v, per=16):
    a(name + ':')
    for i in range(0, len(v), per): a('\tdc.w\t' + ','.join(str(x) for x in v[i:i + per]))
a('\t.68000\n\t.org\t$10000')
a(LR.asm())
LR.data(a, words)
open('/tmp/lroad_t.s', 'w').write('\n'.join(L) + '\n')
r = subprocess.run(['/tmp/rmacb/rmac/rmac', '-fr', '-o', '/tmp/lroad_t.bin', '-l*/tmp/lroad_t.lst', '/tmp/lroad_t.s'], capture_output=True, text=True)
assert not r.returncode and 'rror' not in r.stdout + r.stderr, r.stdout + r.stderr
S = {}
for ln in open('/tmp/lroad_t.lst'):
    for nm, v, t in re.findall(r'(\S+) ([0-9A-F]{16})  ([tadb])', ln): S[nm] = int(v, 16) + (0x10000 if t == 't' else 0)
M = Machine(ramsize=0x80000); b = open('/tmp/lroad_t.bin', 'rb').read(); M.mem[0x10000:0x10000 + len(b)] = b
def call(name, d7):
    M.A[7] = 0x7f000; M.push(0x1e00); M.pc = S[name]; M.D[7] = d7; n = 0
    while M.pc != 0x1e00:
        M.step(); n += 1
    return n
offs, rec = LR.records_live()
ends = offs[1:] + [len(rec)]
bad = 0; ns = []
frames = [int(x) for x in sys.argv[1:]] or range(R.NFR)
for f in frames:
    n = call('live_road', f); ns.append(n)
    want = rec[offs[f]:ends[f]]
    n, i = want[0] << 8 | want[1], 2
    for _ in range(n): i += 2 + 3 * (want[i + 1] & 0x7f)
    want = want[:i]                     # (not the even padding byte after it)
    got = bytes(M.mem[S['lroad']:S['lroad'] + len(want)])
    if got != want:
        bad += 1
        if bad < 4:
            k = next(i for i in range(len(want)) if got[i] != want[i])
            print('DIFF frame', f, 'at byte', k, 'got', got[max(0, k - 6):k + 10].hex(), 'want', want[max(0, k - 6):k + 10].hex())
print('%d frames: records as the mirror %s; %d-%d instructions a frame (mean %d)'
      % (len(ns), 'all' if not bad else 'NOT ALL (%d differ)' % bad, min(ns), max(ns), sum(ns) // len(ns)))
print('OK' if not bad else 'DIFFERENCES')
if bad and len(frames) == 1:
    def dec(b):
        n = b[0] << 8 | b[1]; i = 2; out = []
        for _ in range(n):
            c = b[i]; k = b[i + 1] & 0x7f; i += 2; pts = []
            for _ in range(k): pts.append((b[i] << 8 | b[i + 1], b[i + 2])); i += 3
            out.append((c, pts))
        return out
    f = frames[0]; want = rec[offs[f]:ends[f]]; got = bytes(M.mem[S['lroad']:S['lroad'] + 4000])
    W, G = dec(want), dec(got)
    print(len(W), len(G))
    for i, (w, g) in enumerate(zip(W, G)):
        if w != g: print(i, 'want', w, '\n   got ', g); break
