# HAM6 polygon fill, the Amiga model (a prototype for review): each face area-filled; its left edge pixels palette
# pixels (control 00: the face's base colour, which the copper changes line by line - the y gradient), the rest of
# its span "modify" pixels (control 01 blue / 10 red / 11 green) setting one component from a ramp across the face's
# width (the x gradient). Each line of HAM starts from COLOR00; the background is palette pixels (colour 0).
import sys, numpy as np
import os; _h = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, _h); sys.path.insert(0, os.path.join(_h, '..')); sys.path.insert(0, os.path.join(_h, '..', '..', 'LINES')); sys.path.insert(0, '/home/claude/lines')
import gen_cube as C
from PIL import Image, ImageDraw
W, H = 320, 200
# per face (6): the component the x ramp sets (0 R, 1 G, 2 B), the ramp's direction, the base colour's other two
# components at the face's top and bottom (0-15)
FACE = [
    dict(x=0, up=1, top=(None, 3, 14), bot=(None, 13, 4)),     # red across; green up / blue down the face
    dict(x=2, up=0, top=(14, 4, None), bot=(5, 14, None)),     # blue across
    dict(x=1, up=1, top=(15, None, 3), bot=(4, None, 15)),     # green across
    dict(x=0, up=0, top=(None, 15, 6), bot=(None, 4, 15)),
    dict(x=2, up=1, top=(4, 15, None), bot=(15, 3, None)),
    dict(x=1, up=0, top=(6, None, 15), bot=(15, None, 4)),
]
CTRL = {2: 1, 0: 2, 1: 3}
SPX, SPY = 1 / 48, 1 / 40                     # the colours moving: the x ramp's and the y gradient's phase a frame
def tri(u): u = u % 1.0; return 1 - abs(2 * u - 1)   # (0 -> 1 -> 0: a ramp that wraps without a jump)
def xramp(n, ft, up):
    """the x ramp across a face n pixels wide at frame ft: half a triangle wave across it, moving"""
    u = np.arange(n) / max(1, n - 1) / 2 + ft * SPX + (0 if up else 0.5)
    return np.round(15 * (1 - np.abs(2 * (u % 1.0) - 1))).astype(np.uint8)
def ybase(f, t, ft):
    """the face's base colour at t (0 top - 1 bottom of the face), frame ft"""
    v = tri(t / 2 + ft * SPY)
    return [0 if ch == f['x'] else int(round(f['top'][ch] + (f['bot'][ch] - f['top'][ch]) * v)) for ch in range(3)]                    # HAM6 control (planes 6, 5): 01 blue, 10 red, 11 green

def frame_planes(fr, ft=0):
    """the 6 planes (a 6-bit pixel each) and the copper's per-line base colours for the faces"""
    pix = np.zeros((H, W), np.uint8)
    cop = np.zeros((H, 16, 3), np.int32)          # the palette at each line (COLOR00 black)
    O = np.zeros((H, W), bool)                    # the pixels taken (a scratch plane): a shared edge's pixels go to
    for c, idx in fr['faces']:                    # the first face only, so no face loses its base-colour pixel
        k = C.face_id(idx)
        pts = [fr['v'][i] for i in idx]
        m = Image.new('1', (W, H)); ImageDraw.Draw(m).polygon(pts, fill=1); M = np.array(m, bool)
        M &= ~O; O |= M
        if not M.any(): continue
        L = M & ~np.roll(M, 1, axis=1)            # the first pixel of each span: the blitter's A shifted one right, ~A & B
        xs = np.nonzero(M.any(0))[0]; ys = np.nonzero(M.any(1))[0]
        x0, x1, y0, y1 = xs[0], xs[-1], ys[0], ys[-1]
        f = FACE[k]
        ramp = np.zeros(W, np.uint8); ramp[x0:x1 + 1] = xramp(x1 - x0 + 1, ft, f['up'])
        inside = M & ~L
        pix[inside] = (CTRL[f['x']] << 4) | np.broadcast_to(ramp, (H, W))[inside]
        pix[L] = k + 1                              # palette pixel: the face's base colour
        for y in range(y0, y1 + 1):                 # the copper: the base colour line by line
            t = (y - y0) / max(1, y1 - y0)
            col = ybase(f, t, ft); col[f['x']] = int(xramp(x1 - x0 + 1, ft, f['up'])[0])   # (the ramp's start: no seam)
            cop[y, k + 1] = col
    return pix, cop

def ham_decode(pix, cop):
    out = np.zeros((H, W, 3), np.uint8)
    for y in range(H):
        cur = cop[y, 0].copy()
        for x in range(W):
            p = pix[y, x]; ct, v = p >> 4, p & 15
            if ct == 0: cur = cop[y, v].copy()
            elif ct == 1: cur[2] = v
            elif ct == 2: cur[0] = v
            else: cur[1] = v
            out[y, x] = cur * 17
    return out

if __name__ == '__main__':
    F = C.frames()
    frames = []
    for f in range(0, 256, 2):
        rgb = ham_decode(*frame_planes(F[f], f))
        frames.append(Image.fromarray(rgb).resize((640, 400), Image.NEAREST))
    frames[0].save('/tmp/ham_cube_mv.gif', save_all=True, append_images=frames[1:], duration=40, loop=0)
    sheet = Image.new('RGB', (1280, 800))
    for i, f in enumerate((0, 20, 40, 60)): sheet.paste(frames[f], ((i % 2) * 640, (i // 2) * 400))
    sheet.save('/tmp/ham_cube_mv.png')
    print('ok')
