"""the self-extracting programs in the 68000 model: each run, the files it writes compared with the originals"""
import os, sys, struct
here = os.path.dirname(os.path.abspath(__file__)); LINES = os.path.dirname(here); sys.path.insert(0, os.path.join(LINES, 'emu'))
from m68k import Machine, Exit
import sfx
outd = '/tmp/sfx_out'; os.makedirs(outd, exist_ok=True)
ok = True
for name, files in sfx.PARTS:
    data = open(os.path.join(LINES, 'dist', name), 'rb').read()
    M = Machine(); M.load_prg(data); written = {}; fh = {}; heap = [0x220000]; msg = []
    def trap(n, M=M):
        sp = M.A[7]; fn = M.rw(sp)
        if n == 1 and fn == 0x4a: M.D[0] = 0; return
        if n == 1 and fn == 9:
            a = M.rl(sp + 2); s = ''
            while M.mem[a]: s += chr(M.mem[a]); a += 1
            msg.append(s); return
        if n == 1 and fn == 0x48: M.D[0] = heap[0]; heap[0] += M.rl(sp + 2); return
        if n == 1 and fn == 0x3c:
            a = M.rl(sp + 2); s = ''
            while M.mem[a]: s += chr(M.mem[a]); a += 1
            h = 6 + len(fh); fh[h] = s; M.D[0] = h; return
        if n == 1 and fn == 0x40:
            h, cnt, buf = M.rw(sp + 2), M.rl(sp + 4), M.rl(sp + 8)
            written[fh[h]] = bytes(M.mem[buf:buf + cnt]); M.D[0] = cnt; return
        if n == 1 and fn == 0x3e: M.D[0] = 0; return
        if n == 13: M.D[0] = 13; return
        if n == 1 and fn == 0: raise Exit('Pterm0')
        raise Exit('trap %d $%x' % (n, fn))
    M.trap = trap
    try:
        while True: M.step()
    except Exit as e: pass
    for f in files:
        good = written.get(f) == open(os.path.join(LINES, f), 'rb').read()
        ok &= good
        print('%s: %s %s' % (name, f, 'OK' if good else 'WRONG'))
    print(''.join(msg).replace('\r', ''))
print('ALL OK' if ok else 'DIFFERENCES')
