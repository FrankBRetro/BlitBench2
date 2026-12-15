"""CUBEBOB (STE) in LINES's 68000 + blitter model: each screen's frames checked against cb_data.Ref exactly.
t_st.py [frames a screen]  (SHOW=1: PNGs to /tmp/cbst)"""
import sys, os
here = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.join(here, '..', '..', 'LINES', 'emu'), '/home/claude/lines/emu'): sys.path.insert(0, p)
import numpy as np
from m68k import Machine
from syms import prg_syms
import cb_data as C, cb_large as L
NF = int(sys.argv[1]) if len(sys.argv) > 1 else 40
data = open(os.environ.get('PRG') or os.path.join(here, 'CUBEBOB.PRG'), 'rb').read(); S = prg_syms(data)
PRE = os.environ.get('PRE', '')
M = Machine(); M.load_prg(data)
_trap = M.trap
def _trap2(n):                                           # (GEMDOS Fopen / Fread: the screens' files, from this folder)
    sp = M.A[7]; fn = M.rw(sp)
    if n == 1 and fn == 0x3d:
        a = M.rl(sp + 2); nm = ''
        while M.mem[a]: nm += chr(M.mem[a]); a += 1
        p = os.path.join(here, nm)
        if not os.path.exists(p): M.D[0] = 0xffffffde; return
        M.fh = open(p, 'rb'); M.D[0] = 7; return
    if n == 1 and fn == 0x48:                            # (Malloc: the top 2 MB of the model's 4)
        M.D[0] = 0x200000; return
    if n == 1 and fn == 0x49: M.D[0] = 0; return         # (Mfree)
    if n == 1 and fn == 0x3f:
        cnt = M.rl(sp + 4); buf = M.rl(sp + 8); d = M.fh.read(cnt)
        M.mem[buf:buf + len(d)] = d; M.D[0] = len(d); return
    return _trap(n)
M.trap = _trap2
A = lambda n: M.text + S[PRE + n]
def planes(base):
    w = np.frombuffer(bytes(M.mem[base:base + 32000]), '>u2').reshape(200, 20, 4)
    b = np.unpackbits(w.astype('>u2').view(np.uint8).reshape(200, 20, 4, 2), axis=3).reshape(200, 20, 4, 16)
    return sum(b[:, :, p, :].reshape(200, 320).astype(np.uint8) << p for p in range(4))
import cb_intro
def intro_check():
    """at the page's wait: the page shown is the screen's text (white on black); the wait skipped (rts)"""
    global ok
    si = M.rw(A('scr')); shown = planes(M.rl(A('scr0') + 4 * ((M.rw(A('bufi')) + 2) % 3)))   # (the screen before the one being drawn)
    want = np.zeros((200, 320), np.uint8); F = C.font_bytes()
    for l, txt in enumerate(cb_intro.page(si, False)):
        for c, ch in enumerate(txt):
            g = F[8 * (ord(ch) - 32):8 * (ord(ch) - 31)]
            for r in range(8): want[4 + 8 * l + r, 8 * c:8 * c + 8] = [15 if g[r] >> (7 - b) & 1 else 0 for b in range(8)]
    if (shown != want).any(): print('page %d: %d pixels differ' % (si, int((shown != want).sum()))); ok = False
    pal = [M.rw(0xffff8240 + 2 * i) & 0xfff for i in range(16)]
    if pal != [0] * 15 + [0xfff]: print('page %d: palette' % si, pal); ok = False
    if os.environ.get('SHOW') and si in (0, 4):
        from PIL import Image; os.makedirs('/tmp/cbst', exist_ok=True)
        Image.fromarray(shown * 17).resize((640, 400), Image.NEAREST).save('/tmp/cbst/page%d.png' % si)
    M.pc = M.rl(M.A[7]); M.A[7] += 4
ok = True
ONLY = [int(x) for x in os.environ.get('ONLY', '').split(',') if x]
for si, (fx, kind) in enumerate(C.SCREENS):
    if ONLY and si not in ONLY:
        while M.rw(A('scr')) <= si:
            M.step()
            if M.pc == A('swap') and M.rw(A('scr')) == si: M.ww(A('skip'), 1)
        continue
    R = C.Ref(fx, kind) if kind == 'sm' else L.RefL(kind, fx); n = 0; maxn = 0
    while n < NF:
        M.step()
        if M.pc == A('intro_wait'): intro_check(); continue
        if M.pc != A('swap'): continue
        if A('intro') <= M.rl(M.A[7]) < A('intro_wait'): continue      # (the page's own swap)
        if M.rw(A('scr')) != si: continue
        buf, t, nb = M.rw(A('bufi')), M.rw(A('t')), M.rw(A('nbob'))
        rec = [M.rw(A('results') + 2 * (C.NST * si + i)) for i in range(C.NST)]
        want = R.frame(buf, t, nb, rec); got = planes(M.rl(A('drawscr')))
        d = int((got != want).sum()); maxn = max(maxn, nb)
        if d:
            y, x = [int(v[0]) for v in np.nonzero(got != want)]
            print('%s %d frame %d (t %d, %d cubes): %d pixels differ, first at %d,%d' % (kind, fx, n, t, nb, d, x, y)); ok = False
        if os.environ.get('SHOW') and n in (NF - 1,):
            from PIL import Image
            os.makedirs('/tmp/cbst', exist_ok=True)
            P = np.array([[(((w >> s & 7) << 1 | (w >> s + 3 & 1)) * 17) for s in (8, 4, 0)] for w in (C.palette(fx) if kind == 'sm' else L.palette(kind, fx))], np.uint8)
            Image.fromarray(P[got]).resize((640, 400), Image.NEAREST).save('/tmp/cbst/st_%d%s.png' % (fx, kind))
        n += 1
    print('%s %d: %d frames, up to %d cubes (the model: a VBL every 20000 instructions)' % (kind, fx, n, maxn), flush=True)
    M.ww(A('skip'), 1)
print('ALL OK' if ok else 'DIFFERENCES')
