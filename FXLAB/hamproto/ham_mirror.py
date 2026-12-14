# the hall of mirrors in HAM6: each visible face a HAM gradient (its left pixel a palette pixel: the face's base,
# the copper's y gradient; then modify pixels: the x ramp), and the last frame's HAM pixels, halved, copied into the
# face as they are - so the nested cubes' modify pixels change whatever colour is running at that point (trippy)
import sys, numpy as np
import os; _h = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, _h); sys.path.insert(0, os.path.join(_h, '..'))
import fx_mirror as MI
from ham_model import FACE, CTRL, ham_decode, W, H, xramp, ybase
from PIL import Image

def run(nfr, nest=True, sample='tl', trick=None):
    FRm, FACESm, _ = MI.FRS['cube']
    last = np.zeros((H, W), np.uint8); out = []
    for ft in range(nfr):
        r = last[MI.RY0:MI.RY1, MI.RX0:MI.RX1]
        q = r[0::2, 0::2] if sample == 'tl' else (r[0::2, 0::2] | r[1::2, 0::2] | r[0::2, 1::2] | r[1::2, 1::2])
        if trick == 'keep':                       # the halving keeps a palette pixel (control 00) from each 2 x 2 if it has one
            for a in (r[0::2, 1::2], r[1::2, 0::2], r[1::2, 1::2]):
                pal = (a != 0) & (a >> 4 == 0)
                q = np.where(pal & ~((q != 0) & (q >> 4 == 0)), a, q)
        Hb = np.zeros((H, W), np.uint8); Hb[MI.HY:MI.HY + q.shape[0], MI.HX:MI.HX + q.shape[1]] = q
        new = np.zeros((H, W), np.uint8); cop = np.zeros((H, 16, 3), np.int32)
        P, fc, order, fl = FRm[ft & (MI.NF - 1)]
        for j in order:
            f = FACESm[j]; vis = fc[j][0]
            if not vis: continue
            poly = [P[k] for k in f]
            cx = sum(p[0] for p in poly) >> 2; cy = sum(p[1] for p in poly) >> 2
            dx, dy = cx - 160, cy - 100
            S = {y: lr for y, lr in MI.spans(poly).items() if lr[1] >= lr[0]}
            x0 = min(l for l, r in S.values()); x1 = max(r for l, r in S.values()); y0, y1 = min(S), max(S)
            fs = FACE[j]
            for y, (xl, xr) in S.items():
                xs = np.arange(xl, xr + 1)
                ramp = xramp(x1 - x0 + 1, ft, fs['up'])[xl - x0:xr - x0 + 1]
                row = (CTRL[fs['x']] << 4) | ramp
                if nest:
                    s = Hb[y - dy, xl - dx:xr - dx + 1]
                    if trick == 'data':               # only the data planes: the face's own control (its component)
                        row = np.where(s != 0, (row & 0x30) | (s & 15), row)
                    else: row = np.where(s != 0, s, row)
                row[0] = j + 1                              # the span's first pixel: the face's base colour
                new[y, xl:xr + 1] = row
                t = (y - y0) / max(1, y1 - y0)
                col = ybase(fs, t, ft); col[fs['x']] = int(xramp(x1 - x0 + 1, ft, fs['up'])[0]); cop[y, j + 1] = col
        out.append(ham_decode(new, cop)); last = new
    return out

if __name__ == '__main__':
    for name, kw in ((('ham_mirror_' + a), {'trick': a}) for a in sys.argv[1:]):
        fr = run(160, **kw)
        ims = [Image.fromarray(x).resize((640, 400), Image.NEAREST) for x in fr]
        ims[0].save('/tmp/%s.gif' % name, save_all=True, append_images=ims[1:], duration=40, loop=0)
        sheet = Image.new('RGB', (1280, 800))
        for i, f in enumerate((40, 80, 120, 159)): sheet.paste(ims[f], ((i % 2) * 640, (i // 2) * 400))
        sheet.save('/tmp/%s.png' % name)
    print('ok')
