# HAM8 (AGA) versions, the model: 8 planes; planes 1-2 (bits 0-1) the control (00 palette: 64 colours from planes 3-8,
# 01 blue, 10 red, 11 green), planes 3-8 (bits 2-7) the value: a modify sets a component's top 6 bits (its low 2 kept).
# 24-bit colours (the copper's LOCT writes). Each line starts from COLOR00.
import sys, math, numpy as np
from PIL import Image, ImageDraw
import os; _h = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, _h); sys.path.insert(0, os.path.join(_h, '..'))
sys.path.insert(0, os.path.join(_h, '..', '..', 'LINES')); sys.path.insert(0, '/home/claude/lines'); sys.path.insert(0, '/home/claude/fxlab')
import gen_cube as C
from ham_model import FACE
from hamfx import tri, save
W, H = 320, 200
CT = {2: 1, 0: 2, 1: 3}                              # the component -> control: blue 01, red 10, green 11

def pix8(ctrl, val): return (val.astype(np.uint16) << 2 | ctrl).astype(np.uint8)
def decode8(pix, pal):
    """pix (H, W) 8-bit; pal (H, 64, 3) 0-255"""
    cur = pal[:, 0, :].astype(np.int32).copy(); out = np.zeros((H, W, 3), np.uint8); rows = np.arange(H)
    for x in range(W):
        p = pix[:, x].astype(np.int32); ct = p & 3; v = p >> 2
        m = ct == 0; cur[m] = pal[rows[m], v[m]]
        for c, ch in ((1, 2), (2, 0), (3, 1)):
            k = ct == c; cur[k, ch] = (v[k] << 2) | (cur[k, ch] & 3)
        out[:, x] = cur
    return out

def xramp8(n, ft, up):
    u = np.arange(n) / max(1, n - 1) / 2 + ft / 48 + (0 if up else 0.5)
    return np.round(63 * (1 - np.abs(2 * (u % 1.0) - 1))).astype(np.uint8)
def ybase8(f, t, ft):
    v = tri(t / 2 + ft / 40)
    return [0 if ch == f['x'] else int(round(17 * (f['top'][ch] + (f['bot'][ch] - f['top'][ch]) * v))) for ch in range(3)]

_F = None
def cube8(ft, bg=False):
    """the HAM8 cube (64-level ramps, 24-bit bases); bg: over a HAM8 background (palette pixel 1, a blue ramp)"""
    global _F
    if _F is None: _F = C.frames()
    fr = _F[ft % 256]
    pix = np.zeros((H, W), np.uint8); pal = np.zeros((H, 64, 3), np.int32)
    if bg:
        xs = np.arange(W); blue = np.round(63 * tri(xs / 640 + ft / 90)).astype(np.uint8)
        pix[:] = pix8(1, blue)[None, :]; pix[:, 0] = pix8(0, np.array([1]))[0]
        for y in range(H):
            v = tri(y / 400 + ft / 70); pal[y, 1] = [int(30 + 190 * v), int(200 - 150 * v), 0]
    O = np.zeros((H, W), bool)
    for c, idx in fr['faces']:
        k = C.face_id(idx); f = FACE[k]
        m = Image.new('1', (W, H)); ImageDraw.Draw(m).polygon([fr['v'][i] for i in idx], fill=1); M = np.array(m, bool)
        M &= ~O; O |= M
        if not M.any(): continue
        L = M & ~np.roll(M, 1, axis=1)
        xs = np.nonzero(M.any(0))[0]; ys = np.nonzero(M.any(1))[0]; x0, x1, y0, y1 = xs[0], xs[-1], ys[0], ys[-1]
        ramp = np.zeros(W, np.uint8); ramp[x0:x1 + 1] = xramp8(x1 - x0 + 1, ft, f['up'])
        inside = M & ~L
        pix[inside] = pix8(CT[f['x']], np.broadcast_to(ramp, (H, W)))[inside]
        pix[L] = pix8(0, np.array([k + 2]))[0]
        for y in range(y0, y1 + 1):
            col = ybase8(f, (y - y0) / max(1, y1 - y0), ft); col[f['x']] = int(ramp[x0]) << 2
            pal[y, k + 2] = col
    if bg:
        after = np.zeros_like(O); after[:, 1:] = O[:, :-1] & ~O[:, 1:]; pix[after] = pix8(0, np.array([1]))[0]
    return pix, pal

def fx_cube(nfr=128): return [decode8(*cube8(ft)) for ft in range(0, 2 * nfr, 2)]

def fx_mirror(nfr=160, data_only=False):
    import fx_mirror as MI
    FRm, FACESm, _ = MI.FRS['cube']
    last = np.zeros((H, W), np.uint8); out = []
    for ft in range(nfr):
        r = last[MI.RY0:MI.RY1, MI.RX0:MI.RX1]; q = r[0::2, 0::2]
        Hb = np.zeros((H, W), np.uint8); Hb[MI.HY:MI.HY + q.shape[0], MI.HX:MI.HX + q.shape[1]] = q
        new = np.zeros((H, W), np.uint8); pal = np.zeros((H, 64, 3), np.int32)
        P, fc, order, fl = FRm[ft & (MI.NF - 1)]
        for j in order:
            if not fc[j][0]: continue
            poly = [P[k] for k in FACESm[j]]
            cx = sum(p[0] for p in poly) >> 2; cy = sum(p[1] for p in poly) >> 2; dx, dy = cx - 160, cy - 100
            S = {y: lr for y, lr in MI.spans(poly).items() if lr[1] >= lr[0]}
            x0 = min(l for l, r in S.values()); x1 = max(r for l, r in S.values()); y0, y1 = min(S), max(S)
            fs = FACE[j]; rampf = xramp8(x1 - x0 + 1, ft, fs['up'])
            for y, (xl, xr) in S.items():
                row = pix8(CT[fs['x']], rampf[xl - x0:xr - x0 + 1])
                s = Hb[y - dy, xl - dx:xr - dx + 1]
                row = np.where(s != 0, ((s & 0xfc) | (row & 3)) if data_only else s, row)
                row[0] = (j + 2) << 2
                new[y, xl:xr + 1] = row
                col = ybase8(fs, (y - y0) / max(1, y1 - y0), ft); col[fs['x']] = int(rampf[0]) << 2; pal[y, j + 2] = col
        out.append(decode8(new, pal)); last = new
    return out
def fx_mirrordata(): return fx_mirror(data_only=True)

def fx_shift(nfr=120):
    out = []
    for ft in range(nfr):
        pix, pal = cube8(ft, True)
        odd, even = pix & 0b01010101, pix & 0b10101010; res = np.empty_like(pix)
        amp = 7.5 * (0.5 - 0.5 * math.cos(2 * math.pi * ft / nfr))
        for y in range(H):
            d = int(round(amp + amp * math.sin(y / 9 + ft / 5)))
            o = np.roll(odd[y], d); o[:d] = 0; res[y] = o | even[y]
        out.append(decode8(res, pal))
    return out

def fx_bobs(nfr=120):
    yy, xx = np.mgrid[0:H, 0:W]
    ctrl = np.array([2, 3, 1], np.uint8)[xx % 3]; out = []
    for ft in range(nfr):
        t = 2 * math.pi * ft / nfr; val = np.zeros((H, W), np.uint8)
        for ch in range(3):
            for b in range(4):
                ph = t * (1 + 0.3 * b) + ch * 2.1 + b * 1.7
                cx = 160 + 110 * math.sin(ph); cy = 100 + 70 * math.sin(1.3 * ph + b)
                v = np.clip(np.round(63 * (1 - np.hypot(xx - cx, yy - cy) / 46)), 0, 63).astype(np.uint8)
                m = (xx % 3) == ch; val[m] = np.maximum(val[m], v[m])
        pix = pix8(ctrl, val); pix[:, 0] = 0
        out.append(decode8(pix, np.zeros((H, 64, 3), np.int32)))
    return out

def rings8(scale):
    yy, xx = np.mgrid[0:2 * H, 0:2 * W]
    return (np.hypot(xx - W, yy - H) / scale).astype(int)
RA8, RB8 = rings8(1.6), rings8(2.1)
# which distance bit each plane shows (None: held set - a row of $ffff, modulo -row). The control planes (1, 2) get a
# coarse bit (wide regions of one component), the value planes the fine ones; plane 7 (the value's 16) held set:
# no dark values
AMAP = {0: 4, 2: 0, 4: 1, 6: None}            # odd planes 1, 3, 5, 7: ring set A
BMAP = {1: 4, 3: 1, 5: 2, 7: 3}               # even planes 2, 4, 6, 8: ring set B
def fx_moire(nfr=120):
    out = []
    for ft in range(nfr):
        t = 2 * math.pi * ft / nfr
        ax, ay = int(W / 2 + 120 * math.sin(t)), int(H / 2 + 80 * math.sin(2 * t))
        bx, by = int(W / 2 + 120 * math.sin(t + 2.1)), int(H / 2 + 80 * math.cos(t + 0.7))
        A = RA8[ay:ay + H, ax:ax + W]; B = RB8[by:by + H, bx:bx + W]
        pix = np.zeros((H, W), np.int32)
        for p, b in list(AMAP.items()):
            pix |= (1 << p) if b is None else ((A >> b) & 1) << p
        for p, b in BMAP.items():
            pix |= (1 << p) if b is None else ((B >> b) & 1) << p
        pal = np.zeros((H, 64, 3), np.int32)
        for c in range(64):
            h = c / 64 + np.arange(H) / 400 + ft / nfr
            for k in range(3): pal[:, c, k] = np.round(40 + 215 * tri(h + k / 3)).astype(int)
        out.append(decode8(pix.astype(np.uint8), pal))
    return out

if __name__ == '__main__':
    for n in sys.argv[1:]:
        save('ham8_' + n, globals()['fx_' + n]()); print(n, 'ok', flush=True)
