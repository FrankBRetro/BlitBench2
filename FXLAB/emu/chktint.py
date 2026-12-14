# the second pass's palette tables against Python, and screens with the rasters applied (every 2 lines: all 16)
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'LINES', 'emu'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import numpy as np
from PIL import Image
from m68k import Machine
from syms import prg_syms
import fx_list
data = open('../FXLAB.PRG', 'rb').read(); S = prg_syms(data)
sty = fx_list._styles()
TPH = 23                                   # (gen_demo's)
def dec(v): return ((v & 7) << 1) | (v >> 3)
def enc(n): return (n >> 1) | ((n & 1) << 3)
def build(pal, st, k0=0):
    out = []
    for ln in range(410):
        for ci, c in enumerate(pal):
            L = ((ln + ci * TPH) % 200) * 4 + st * 800
            w = 0
            for g, sh in enumerate((8, 4, 0)):
                v = dec((c >> sh) & 15); v = min(15, ((v * sty[L + g]) >> 4) + sty[L + 3]); w = (w << 4) | enc(v)
            out.append(c if (k0 and ci == 0) else w)
    return out
def rgb(w):
    n = lambda v: (((v & 7) << 1) | (v >> 3 & 1)) * 17
    return (n(w >> 8 & 15), n(w >> 4 & 15), n(w & 15))
names = [f['name'] for f in fx_list.FX]
for nm in sys.argv[1:]:
    k = names.index(nm) if not nm.isdigit() else int(nm)
    M = Machine(); M.load_prg(data); poked = False
    while True:
        M.step()
        if M.icount % 1000: continue
        if not poked and M.vbls >= 2: M.ww(M.text + S['fxi'], k); M.ww(M.text + S['pass'], 1); M.ww(M.text + S['skip'], 1); poked = True
        if poked and M.rw(M.text + S['fxi']) == k and M.rw(M.text + S['pass']) == 1 and M.rw(M.text + S['ft']) >= 20: break
    f = fx_list.FX[k]; e = M.text + S['fxtab'] + 32 * k
    pal = [M.rw(M.rl(e + 8) + 2 * i) for i in range(16)]
    st = M.rw(e + 26)
    ref = build(pal, st, M.rw(e + 30))
    got = [M.rw(M.text + S['tint1'] + 2 * i) for i in range(410 * 16)]
    print(k, f['name'], 'style', st, 'table differs', sum(a != b for a, b in zip(ref, got)))
    pix = M.screen_rgb()[0]; img = np.zeros((200, 320, 3), np.uint8)
    ts = M.rw(M.text + S['tintscr']); split = M.rw(M.text + S['rassplit']) * 2; r0 = M.rl(M.text + S['rasnext'])
    for y in range(200):
        y2 = y & ~1
        base = S['tint2'] if split and split < 0x7fff * 2 and y2 >= split else S['tint1']
        P = [M.rw(M.text + base + 2 * ((ts + y2) * 16 + i)) for i in range(16)]
        if r0: P[0] = M.rw(r0 + 2 * y2)
        img[y] = np.array([rgb(w) for w in P], np.uint8)[pix[y]]
    Image.fromarray(img).resize((640, 400), Image.NEAREST).save('out/t%02d.png' % k)
