"""CUBEBOB (A500) in LINES's Amiga model (amodel: the 68000 and the blitter): each screen's data built by the program,
then its frames checked against cb_data.Ref exactly; the bench's stages run on a simulated cost (one VBL more every 7 cubes): each screen should record 6, 13, 20 ... 55 and finish.
t_ami.py [frames] [screens...]  (SHOW=1: PNGs to /tmp/cbst)"""
import sys, os, re, subprocess
import numpy as np
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
for p in (os.path.join(here, '..', '..', 'LINES', 'amiga'), '/home/claude/lines/amiga'): sys.path.insert(0, p)
import amodel
amodel.CHIP = 0x200000
amodel.ABlitter.ptr = lambda s, off: ((s.r(off) << 16) | s.r(off + 2)) & 0x1ffffe
from amodel import AMachine
import cb_ami, cb_data as C, cb_large as L
from build_ami import RMAC
SLOW1 = os.environ.get('SLOW1')
NF = int(sys.argv[1]) if len(sys.argv) > 1 else 30
SCRS = [int(x) for x in sys.argv[2:]] or list(range(len(C.SCREENS)))
ORG, MEM, WORK, PTAB, PKB = 0x120000, 0x10000, 0x28000, 0xa8000, 0xc0000
bdir = os.path.join(here, 'build')
src = os.path.join(bdir, 't_ami.s'); out = src[:-2] + '.bin'
MOD = os.environ.get('MOD')                              # (MOD=1: the BlitBench module form, its labels cb_...)
PRE = 'cb_' if MOD else ''
if MOD:
    import cb_module
    open(src, 'w').write('\t.68000\n\t.org\t$%x\n' % ORG + cb_module.ami_module(bdir, 0, 1))
else: open(src, 'w').write(cb_ami.source(bdir, ORG))
r = subprocess.run([RMAC, '-fr', '-o', out, '-l*' + out + '.lst', src], capture_output=True, text=True)
assert not r.returncode and 'rror' not in r.stdout + r.stderr, r.stdout + r.stderr
S = {}
for ln in open(out + '.lst', errors='replace'):
    for nm, v, t in re.findall(r'(\S+) ([0-9A-F]{16})  ([tadb])', ln): S[nm] = int(v, 16) + (ORG if t == 't' else 0)
if S[PRE + 'start'] < ORG: S = {k: v + ORG for k, v in S.items()}
if MOD: S.update({k[3:]: v for k, v in list(S.items()) if k.startswith('cb_')}); S['start'] = S['hk_0_any']
M = AMachine(); b = open(out, 'rb').read()
# the real A500's blitter reaches chip memory only: a blit pointing into the program's other hunks (slow / fast on the
# real machine) is an error here
_run = amodel.ABlitter.run
NONCHIP = (S['start'], S['hk_1_chip'])
def _checked(bl):
    con0 = bl.r(0x40)
    if not bl.r(0x42) & 1:
        for use, off, nm in ((0x800, 0x50, 'A'), (0x400, 0x4c, 'B'), (0x200, 0x48, 'C'), (0x100, 0x54, 'D')):
            p = bl.ptr(off)
            if con0 & use and NONCHIP[0] <= p < NONCHIP[1]:
                raise RuntimeError('the blitter reads %s from $%x: not chip memory on an A500' % (nm, p))
    return _run(bl)
amodel.ABlitter.run = _checked
FILES = C.files()
assert MEM + 96000 <= WORK and WORK + C.work_size(True) <= PTAB and PTAB + C.PTAB <= PKB and PKB + max(len(v) for v in FILES.values()) <= ORG
M.mem[M.tr(ORG):M.tr(ORG) + len(b)] = b
def call(label, limit=500_000_000):
    M.A[7] = MEM - 0x100; M.push(0x1e00); M.pc = S[label]; n = 0
    while M.pc != 0x1e00:
        M.step(); n += 1
        if n > limit: raise RuntimeError('runaway in %s at %x' % (label, M.pc))
    return n
M.wl(S['mem'], MEM); M.wl(S['work'], WORK); M.wl(S['ptab'], PTAB); M.wl(S['pkbuf'], PKB); call('cb_init')
def planes(base):
    raw = np.frombuffer(bytes(M.mem[M.tr(base):M.tr(base) + 32000]), np.uint8).reshape(4, 200, 40)
    bb = np.unpackbits(raw, axis=2)
    return sum(bb[p].astype(np.uint8) << p for p in range(4))
ok = True
import cb_intro                                          # each screen's page: drawn as it should be (flip stubbed, the wait not run)
_fl = M.rw(S['flip']); M.ww(S['flip'], 0x4e75)
for si in SCRS:
    M.ww(S['scr'], si); M.A[7] = MEM - 0x100; M.push(0x1e00); M.pc = S['intro']; n = 0
    while M.pc != S['intro_wait']:
        M.step(); n += 1
        if n > 5_000_000: raise RuntimeError('intro: runaway at %x' % M.pc)
    if M.rl(S['drawscr']) not in (M.rl(S['scrs']), M.rl(S['scrs'] + 4), M.rl(S['scrs'] + 8)) or M.rl(S['drawcop']) not in (S['cop0'], S['cop1'], S['cop2']):
        print('page %d: drawn at $%x, copper list $%x - not a screen / list of its own' % (si, M.rl(S['drawscr']), M.rl(S['drawcop']))); ok = False
    got = planes(M.rl(S['drawscr'])); want = np.zeros((200, 320), np.uint8); F = C.font_bytes()
    for l, txt in enumerate(cb_intro.page(si, True)):
        for c, ch in enumerate(txt):
            g = F[8 * (ord(ch) - 32):8 * (ord(ch) - 31)]
            for r in range(8): want[4 + 8 * l + r, 8 * c:8 * c + 8] = [15 if g[r] >> (7 - b) & 1 else 0 for b in range(8)]
    pal = [M.rw(S['copc%d' % k] + 4 * i + 2) for k in (0, 1, 2) for i in range(16)]
    d = int((got != want).sum())
    if d or pal != ([0] * 15 + [0xfff]) * 3: print('page %d: %d pixels differ, palette %s' % (si, d, pal[:16])); ok = False
    if os.environ.get('SHOW') and si in (0, 4):
        from PIL import Image; os.makedirs('/tmp/cbst', exist_ok=True)
        Image.fromarray(got * 17).resize((640, 400), Image.NEAREST).save('/tmp/cbst/ami_page%d.png' % si)
M.ww(S['flip'], _fl)
print('pages: %s' % ('OK' if ok else 'DIFFERENCES'), flush=True)
for si in SCRS:
    fx, kind = C.SCREENS[si]
    for a in (0xbfe801, 0xbfe901, 0xbfea01): M.custom[('cia', a)] = 0
    nm = C.file_of(fx, kind); data = FILES[nm]            # (the file: read by the test - AmigaDOS isn't modelled)
    M.mem[M.tr(PKB):M.tr(PKB) + len(data)] = data
    M.wl(S['lname'], S['fn_' + nm.replace('.', '_')])
    M.ww(S['scr'], si); n = call('scr_init')
    print('%s %d: built in %d instructions' % (kind, fx, n))
    R = C.Ref(fx, kind) if kind == 'sm' else L.RefL(kind, fx)
    tod = 0
    for f in range(NF):
        buf, t, nb = M.rw(S['bufi']), M.rw(S['t']), M.rw(S['nbob'])
        rec = [M.rw(S['results'] + 2 * (C.NST * si + i)) for i in range(C.NST)]
        n = call('do_frame')
        want = R.frame(buf, t, nb, rec); got = planes(M.rl(S['drawscr']))
        d = int((got != want).sum()); msg = 'OK'
        if d:
            y, x = [int(v[0]) for v in np.nonzero(got != want)]
            msg = '%d pixels differ, first at %d,%d' % (d, x, y); ok = False
        cl = M.rl(S['cops'] + 4 * buf)
        bp = [(M.rw(cl + 40 + 8 * p + 2) << 16) | M.rw(cl + 40 + 8 * p + 6) for p in range(4)]
        if bp != [M.rl(S['scrs'] + 4 * buf) + 8000 * p for p in range(4)]: msg += ' (plane pointers wrong)'; ok = False
        pal = [M.rw(cl + 72 + 4 * i + 2) for i in range(16)]
        if pal != [cb_ami.ste2ami(w) for w in (C.palette(fx) if kind == 'sm' else L.palette(kind, fx))]: msg += ' (palette wrong)'; ok = False
        tod += 40                                          # (CIA-A: 40 vertical syncs a frame: a 3-second hold, 4 frames)
        for a_, sh in ((0xbfe801, 0), (0xbfe901, 8), (0xbfea01, 16)): M.custom[('cia', a_)] = (tod >> sh) & 0xff
        M.ww(S['vbs'], (2 if SLOW1 else 1) + nb // 7)    # (a frame's cost: one VBL more every 7 cubes; SLOW1=1: one bob already over 1 VBL)
        call('swapbuf'); call('adapt')
        if f % 10 == 0 or msg != 'OK': print('  frame %d: %d cubes, %d instructions, recorded %s: %s' % (f, nb, n, rec, msg), flush=True)
        if os.environ.get('SHOW') and f == 12:
            from PIL import Image
            os.makedirs('/tmp/cbst', exist_ok=True)
            P = np.array([[(w >> s_ & 15) * 17 for s_ in (8, 4, 0)] for w in pal], np.uint8)
            Image.fromarray(P[got]).resize((640, 400), Image.NEAREST).save('/tmp/cbst/ami_%d%s.png' % (fx, kind))
        if M.rw(S['done']): break
    rec = [M.rw(S['results'] + 2 * (C.NST * si + i)) for i in range(C.NST)]
    want = [1] + [7 * k - 1 for k in range(1, C.NST)] if SLOW1 else [7 * k - 1 for k in range(1, C.NST + 1)]
    print('%s %d: done %d after %d frames, recorded %s%s' % (kind, fx, M.rw(S['done']), f + 1, rec, '' if rec == want and M.rw(S['done']) else '  (want %s)' % want), flush=True)
    if rec != want or not M.rw(S['done']): ok = False
    rf = [M.rw(S['rframes'] + 2 * (C.NST * si + i)) for i in range(C.NST)]; rv = [M.rw(S['rvbls'] + 2 * (C.NST * si + i)) for i in range(C.NST)]
    print('   timed windows: frames %s, VBLs %s' % (rf, rv), flush=True)
    if rf != [3] * C.NST or rv != [120] * C.NST: print('   (want 3 frames in 120 VBLs each: the model\'s 40 VBLs a frame)'); ok = False
    M.ww(S['done'], 0)
# the results page
call('filltxt')
txt = bytes(M.mem[M.tr(S['txt']):M.tr(S['txt']) + 41 * 23]).decode('latin1')
print(txt)
print('ALL OK' if ok else 'DIFFERENCES')
