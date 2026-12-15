"""BLTBNCHC (gen_cbami.py) end to end in the Amiga model: AmigaDOS / exec / graphics stubbed (a trap each), its memory
from AllocMem (chip below 2 MB, the rest above), its .PK files read through dos Read; the beam and CIA-A's count driven
from here (a frame: one VBL more every 7 cubes, as t_ami's). Its first SCREENS screens run (the pages, the drawing,
the three stages), then the left button: the rest skipped; BLTBNCHC.TXT checked.  t_cbprog.py [SCREENS]"""
import sys, os, re, subprocess
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
import amodel
amodel.CHIP = 0x200000
from amodel import AMachine
import gen_cbami, cubebob
from m68k import Exit
C = cubebob.data()
NS = int(sys.argv[1]) if len(sys.argv) > 1 else 2
ORG = 0x1a0000
src = '/tmp/cbprog.s'; out = '/tmp/cbprog.bin'
open(src, 'w').write(gen_cbami.source(ORG))
r = subprocess.run([os.environ.get('RMAC', '/tmp/rmacb/rmac/rmac'), '-fr', '-o', out, '-l*' + out + '.lst', src], capture_output=True, text=True)
assert not r.returncode and 'rror' not in r.stdout + r.stderr, r.stdout + r.stderr
S = {}
for ln in open(out + '.lst', errors='replace'):
    for nm, v, t in re.findall(r'(\S+) ([0-9A-F]{16})  ([tadb])', ln): S[nm] = int(v, 16) + (ORG if t == 't' else 0)
if S['w_start'] < ORG: S = {k: v + ORG for k, v in S.items()}
M = AMachine(); b = open(out, 'rb').read(); M.mem[ORG:ORG + len(b)] = b
assert ORG + len(b) < 0x200000
EXEC, DOS, GFX = 0x8000, 0x9000, 0xa000
for base in (EXEC, DOS, GFX):
    for off in range(6, 600, 6): M.ww(base - off, 0x4e4d); M.ww(base - off + 2, 0x4e75)
M.wl(4, EXEC); M.wl(GFX + 34, 0x1234); M.wl(GFX + 38, 0x5678)
FILES = C.files(); heap = {'chip': 0x20000, 'any': 0xc00000}; fh = {}; out_txt = []; allocs = []
def cstr(a):
    s = ''
    while M.rb(a): s += chr(M.rb(a)); a += 1
    return s
def trap(n):
    if n != 13: raise Exit('trap %d' % n)
    pc = M.pc - 2; lib = min((b for b in (EXEC, DOS, GFX) if b > pc), key=lambda b: b - pc); lvo = pc - lib
    if lib == EXEC:
        if lvo == -552: M.D[0] = {'dos.library': DOS, 'graphics.library': GFX}[cstr(M.A[1])]
        elif lvo == -198:                                   # AllocMem: chip (bit 1) below 2 MB
            k = 'chip' if M.D[1] & 2 else 'any'; a = heap[k]; heap[k] = (a + M.D[0] + 7) & ~7
            assert k == 'any' or heap[k] <= ORG, 'chip full'
            allocs.append((k, a, M.D[0])); M.D[0] = a
            M.mem[M.tr(a):M.tr(a) + allocs[-1][2]] = bytes(allocs[-1][2])
        elif lvo in (-414, -210, -132, -138): pass
        else: raise Exit('exec LVO %d' % lvo)
    elif lib == DOS:
        if lvo == -30:
            nm = cstr(M.D[1]); h = 0x700 + len(fh); fh[h] = [nm, 0]; M.D[0] = h
            if nm not in FILES and nm != 'BLTBNCHC.TXT': M.D[0] = 0
        elif lvo == -42:
            nm, p = fh[M.D[1]]; d = FILES[nm][p:p + M.D[3]]; M.mem[M.tr(M.D[2]):M.tr(M.D[2]) + len(d)] = d; fh[M.D[1]][1] += len(d); M.D[0] = len(d)
        elif lvo == -48:
            t = bytes(M.rb(M.D[2] + i) for i in range(M.D[3])).decode('latin-1')
            if M.D[1] in fh and fh[M.D[1]][0] == 'BLTBNCHC.TXT': out_txt.append(t)
            else: print('CLI:', t.strip())
            M.D[0] = M.D[3]
        elif lvo == -36: M.D[0] = 1
        elif lvo == -60: M.D[0] = 0x888
        else: raise Exit('dos LVO %d' % lvo)
    else:
        if lvo not in (-222, -270): raise Exit('gfx LVO %d' % lvo)
M.trap = trap
M.custom[0x04] = 0; M.custom[0x06] = 250 << 8; M.custom[0x1e] = 0x20     # (the beam at line 250, a VERTB pending)
M.custom[('cia', 0xbfe001)] = 0xff; M.custom[0x16] = 0xffff              # (no button pressed)
tod = [0]
def settod():
    for a_, sh in ((0xbfe801, 0), (0xbfe901, 8), (0xbfea01, 16)): M.custom[('cia', a_)] = (tod[0] >> sh) & 0xff
def scrs(): return (M.rl(S['cb_scrs']), M.rl(S['cb_scrs'] + 4), M.rl(S['cb_scrs'] + 8))
M.A[7] = 0x1f000; M.push(0x1e00); M.pc = S['w_start']; n = 0; pages = 0; frames = 0; bad = 0; quit_at = None
while M.pc != 0x1e00:
    if M.pc == S['cb_intro_wait']:
        si = M.rw(S['cb_scr']); pages += 1
        if M.rl(S['cb_drawscr']) not in scrs() or M.rl(S['cb_drawcop']) not in (S['cb_cop0'], S['cb_cop1'], S['cb_cop2']):
            print('page %d: drawn at $%x, copper list $%x' % (si, M.rl(S['cb_drawscr']), M.rl(S['cb_drawcop']))); bad += 1
        print('page', si, flush=True)
        if si >= NS:                                       # (as the left button: the rest skipped)
            M.ww(S['cb_quit'], 1); M.pc = M.rl(M.A[7]); M.A[7] += 4; continue
        M.pc = M.rl(M.A[7]); M.A[7] += 4; continue          # (the page's 4 s: skipped)
    if M.pc == S['cb_flip']:
        frames += 1; tod[0] += 1 + M.rw(S['cb_nbob']) // 7; settod()
        for k, a, sz in allocs:                                # (the screen shown: one of its own, in chip)
            pass
        if M.rl(S['cb_drawscr']) not in scrs(): print('frame: drawscr $%x' % M.rl(S['cb_drawscr'])); bad += 1
    M.step(); n += 1
    if n % 20_000_000 == 0: print('  %d M instructions, pc $%x, screen %d' % (n // 1_000_000, M.pc, M.rw(S['cb_scr'])), flush=True)
    if n > 400_000_000: raise RuntimeError('runaway at %x' % M.pc)
txt = ''.join(out_txt); print(txt)
L = [l.split() for l in txt.splitlines() if l.startswith('CUBEBOB ') and len(l.split()) == 3 + 3 * C.NST]
print('allocs', [(k, hex(a), sz) for k, a, sz in allocs])
want = [[7 * k - 1 for k in range(1, C.NST + 1)]] * NS
got = [[int(x) for x in l[3:3 + C.NST]] for l in L[:NS]]
ok = not bad and len(L) == len(C.SCREENS) and got == want and txt.rstrip().endswith('END') and all(int(x) == 0 for l in L[NS:] for x in l[3:3 + C.NST])
print('pages', pages, 'frames', frames, 'counts', got, 'ALL OK' if ok else 'DIFFERENCES')
