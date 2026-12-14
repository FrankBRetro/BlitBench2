"""BLTBNCH2.PRG's report run in the 68000 model up to its first configuration: R pressed, CUBEBOB first (its first
SCREENS screens, their pages' waits skipped, then as Esc: the rest skipped), back into BlitBench 2, its benchmark started.
python3 emu/t_bbcb.py PRG [SCREENS]"""
import sys, os, struct
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
from m68k import Machine, BusError, AddrError, CPUException, Exit
from syms import prg_syms
import cubebob
C = cubebob.data()
data = open(sys.argv[1], 'rb').read(); S = prg_syms(data); NS = int(sys.argv[2]) if len(sys.argv) > 2 else 1
M = Machine(); M.load_prg(data); M.filedir = '/tmp'
tl, dl, bl = struct.unpack('>III', data[2:14]); top = (M.text + tl + dl + bl + 0x1000) & ~0xfff
heap = [top]; files = C.files(); fh = {}
A = lambda n: M.text + S[n]
_trap = M.trap
def trap(n):
    sp = M.A[7]; fn = M.rw(sp)
    if n == 1 and fn == 0x48:
        sz = M.rl(sp + 2); M.D[0] = heap[0]; heap[0] = (heap[0] + sz + 15) & ~15
        assert heap[0] < M.ramsize - 0x10000, 'Malloc: out of memory'
        return
    if n == 1 and fn == 0x49: M.D[0] = 0; return
    if n == 1 and fn == 0x3d:
        a = M.rl(sp + 2); nm = ''
        while M.mem[a]: nm += chr(M.mem[a]); a += 1
        if nm not in files: M.D[0] = 0xffffffde; return
        fh[7] = [nm, 0]; M.D[0] = 7; return
    if n == 1 and fn == 0x3f:
        cnt, buf = M.rl(sp + 4), M.rl(sp + 8); nm, p = fh[M.rw(sp + 2)]; d = files[nm][p:p + cnt]
        M.mem[buf:buf + len(d)] = d; fh[7][1] += len(d); M.D[0] = len(d); return
    if n == 1 and fn == 0x3e and 7 in fh: del fh[7]; M.D[0] = 0; return
    return _trap(n)
M.trap = trap
M.keys = [(0, 0x13)]                                       # R: the report
n = 0; seen = set(); back = False
try:
    while True:
        if M.pc == A('cb_intro_wait'):
            si = M.rw(A('cb_scr')); print('CUBEBOB page', si, flush=True)
            if si >= NS: M.ww(A('cb_quit'), 1)
            M.pc = M.rl(M.A[7]); M.A[7] += 4; continue
        if M.pc == A('bench_set') and not back:
            back = True; print('back in BlitBench: bench_set, bench', M.rw(A('bench')), 'counts', [M.rw(A('cb_results') + 2 * k) for k in range(C.NST)], flush=True)
        if back and M.rw(A('bcfg')) >= 1: print('configuration 1 reached: ALL OK'); break
        M.step(); n += 1
        if n % 50_000_000 == 0: print('  %dM instructions, pc +$%x' % (n // 1_000_000, M.pc - M.text), flush=True)
        if n > 1_500_000_000: print('runaway'); break
except (BusError, AddrError, CPUException, Exit) as e:
    print('STOP', type(e).__name__, e, 'pc +$%x' % (M.pc - M.text))
    inv = sorted((v, k) for k, v in S.items() if v <= M.pc - M.text)
    print('  in', inv[-1] if inv else '?')
