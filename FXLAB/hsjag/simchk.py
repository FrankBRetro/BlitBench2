"""compare a screen dump with the expected drawing (Python): sprites of frame t at level lv"""
import sys, numpy as np
import hsjag as H
def expect(kind, lst, t, lv, bgimg):
    fn, P, L, stride, grp = H.LST[lst]; s = H.SPR[kind]; W, Hh = s['W'], s['H']
    scr = np.zeros((240, 320), np.uint8); scr[:192] = bgimg
    rr, ll = divmod(lv, L); tt = t; items = []
    for _ in range(rr): items += fn(tt % P); tt += stride
    items += [e for e in fn(tt % P) if e[3] <= ll]
    for x, y, f, lev in items:
        im = s['img'][f]
        reg = scr[y:y + Hh, x:x + W]
        scr[y:y + Hh, x:x + W] = np.where(im > 0, im, reg)
    return scr, len(items)
if __name__ == '__main__':
    dump, kind, lst, t, lv = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
    base = int(sys.argv[6], 0) if len(sys.argv) > 6 else 0
    a = np.fromfile(dump, np.uint8)[base:base + 76800].reshape(240, 320)
    bg = H._Z['bg'] if H.LST[lst][4] == 1 else H._Z['bgF']
    e, n = expect(kind, lst, t, lv, bg)
    d = a[:192] != e[:192]
    print('items', n, 'differing pixels', d.sum())
    if d.sum():
        ys, xs = np.nonzero(d); y, x = ys[0], xs[0]
        for r in range(max(0, y - 2), y + 10): print(''.join('#' if v >= 16 else '.' for v in a[r, max(0, x - 8):x + 24]), '  ', ''.join('#' if v >= 16 else '.' for v in e[r, max(0, x - 8):x + 24]))
