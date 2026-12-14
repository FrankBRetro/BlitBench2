"""the report's CUBEBOB page: cb_results poked (screen i, stage m: 100 + 3i + m, screen 5 left 0), write_report called
in the emulator, the PDF's page 13 checked: every count where it should be, '-' where none. python3 emu/t_report_cb.py BLTBNCH2.PRG"""
import sys, os, re, zlib; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
from m68k import Machine
from syms import prg_syms
import gen_report as G, cubebob
C = cubebob.data()
data = open(sys.argv[1], 'rb').read(); S = prg_syms(data)
M = Machine(blitter=True); M.load_prg(data); M.filedir = '/tmp'
NS = C.NST; N = NS * len(C.SCREENS)
for k in range(N):
    M.ww(M.text + S['cb_results'] + 2 * k, 0 if k // NS == 5 else 100 + k)
    M.ww(M.text + S['cb_rframes'] + 2 * k, 50 + k % 7); M.ww(M.text + S['cb_rvbls'] + 2 * k, 100 + k % 3)
rate = lambda k: (100 + k) * (50 + k % 7) * 500 // (100 + k % 3)
M.A[7] = M.text + S['mystack']; M.A[7] -= 4; M.wl(M.A[7], 0x400); M.pc = M.text + S['write_report']
while M.pc != 0x400: M.step()
print('write_report: d0 =', M.D[0] & 0xffff)
pdf = open('/tmp/BLTBNCH2.PDF', 'rb').read()
pdf_t, slots = G.build()
assert len(pdf) == len(pdf_t)
bad = 0; n = 0
for off, s in slots:
    if s.kind != G.K_CNT: continue
    got = pdf[off:off + s.width].decode().strip(); n += 1
    want = '-' if s.a // NS == 5 else str(100 + s.a)
    if got != want: bad += 1; print('slot', s.a, 'got', repr(got), 'want', want)
nr = 0
for off, s in slots:
    if s.kind != G.K_CBR: continue
    got = pdf[off:off + s.width].decode().strip(); nr += 1
    want = '-' if s.a // NS == 5 else '%d.%d' % divmod(rate(s.a), 10)
    if got != want: bad += 1; print('rate', s.a, 'got', repr(got), 'want', want)
bars = [(off, s) for off, s in slots if s.kind == G.K_BAR and s.c == G.K_CBR]
top = max(rate(s.a) for _, s in bars if s.a // NS != 5)
for off, s in bars:
    got = pdf[off:off + s.width].decode().strip(); want = 0 if s.a // NS == 5 else rate(s.a) * G.BARW / top
    if abs(float(got or 0) - want) > 1.01: bad += 1; print('bar', s.a, 'got', got, 'want %.1f' % want)
print(n, 'count slots,', nr, 'rate slots,', len(bars), 'bars,', bad, 'wrong'); sys.exit(1 if bad or n != N or nr != N + len(C.SCREENS) else 0)
