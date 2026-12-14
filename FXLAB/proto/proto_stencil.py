"""Prototype: a cube whose faces are stencils onto the last frame. Each visible face's mask (an XOR-filled
polygon, as the glenz does it) lets through the previous screen, shifted so its centre sits on the face's
centre, its planes moved down one (planes 1-3 to 0-2: each generation's colour index halved) and plane 3 set:
nested cubes, the deeper the brighter (or darker). (C) 2026 Francis C Bullen - MIT licence"""
import sys, math
sys.path.insert(0, '..')
import numpy as np
from PIL import Image, ImageDraw
import fx_mesh as M
W, H = 320, 200
CV = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
FACES = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
def frame_faces(i, nf=200, back=False):
    t = 2 * math.pi * i / nf
    R = M.rotm(t, 2 * t + 0.4, 0.5 * math.sin(t))
    Wc = CV @ R.T * 0.8 + np.array([0, 0, 4.0])
    P = [(160 + 260 * w[0] / w[2], 100 + 260 * w[1] / w[2]) for w in Wc]
    out = []
    for f in FACES:
        a, b, c = (np.array(P[k]) for k in f[:3])
        if back or (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) < 0:
            n = np.cross(Wc[f[1]] - Wc[f[0]], Wc[f[3]] - Wc[f[0]]); n /= np.linalg.norm(n)
            lt = abs(n @ np.array([0.4, -0.5, -0.77]))
            out.append(([P[k] for k in f], lt))
    return out
def mask(poly):
    im = Image.new('1', (W, H)); ImageDraw.Draw(im).polygon(poly, fill=1); return np.array(im)
def shift(a, dx, dy):
    o = np.zeros_like(a)
    ys, xs = slice(max(0, dy), H + min(0, dy)), slice(max(0, dx), W + min(0, dx))
    ys2, xs2 = slice(max(0, -dy), H + min(0, -dy)), slice(max(0, -dx), W + min(0, -dx))
    o[ys, xs] = a[ys2, xs2]; return o
import fx_data as D
PIC = D.picture_a().astype(np.uint8)
def run2(nf=160):
    """the see-through one: every face (back ones too), no fill - only the last frame's lit pixels, at half
    size, ORed through each face; the edges on top"""
    pal = np.array([(0, 0, 0)] + [(int(30 + 225 * (k / 15) ** 1.4), int(60 + 160 * (k / 15)), int(110 + 145 * (k / 15) ** 0.7)) for k in range(1, 16)], np.uint8)
    last = np.zeros((H, W), np.uint8); frames = []
    for i in range(nf * 2):
        new = np.zeros((H, W), np.uint8)
        polys = frame_faces(i, back=True)
        for poly, lt in polys:
            m = mask(poly); cx = int(round(sum(p[0] for p in poly) / 4)); cy = int(round(sum(p[1] for p in poly) / 4))
            q = np.maximum(np.maximum(last[0::2, 0::2], last[1::2, 0::2]), np.maximum(last[0::2, 1::2], last[1::2, 1::2]))
            half = np.zeros((H, W), np.uint8); half[50:150, 80:240] = q            # (2 x 2 ORed: lines survive)
            src = shift(half, cx - 160, cy - 100)
            new = np.where(m & (src > 0), np.maximum(new, np.maximum(1, src.astype(int) - 1)), new)   # (fainter each generation)
        im = Image.fromarray(new.astype(np.uint8)); d = ImageDraw.Draw(im)
        for poly, lt in polys: d.line(poly + [poly[0]], fill=15)
        new = np.array(im); last = new
        if i >= nf: frames.append(Image.fromarray(pal[new]).resize((640, 400), Image.NEAREST))
    frames[0].save('stencil2.gif', save_all=True, append_images=frames[1:], duration=40, loop=0)
    return frames[40]
def run(variant, nf=160):
    """0: the faces windows onto a picture (its centre on the face's), the light a palette half; 1: a hall of
    mirrors - each face the last frame at half size (every other pixel and row) centred on it"""
    if variant == 0:
        base = [(0, 0, 0)] + [(int(255 * min(1, t * 1.4)), int(200 * t ** 1.2), int(120 + 100 * (1 - t))) for t in [k / 7 for k in range(1, 8)]]
        pal = np.array([tuple(int(c * 0.45) for c in rgb) for rgb in base] + base, np.uint8)
    else:
        pal = np.array([(0, 0, 0)] + [(int(30 + 225 * (k / 15) ** 1.4), int(40 + 140 * (k / 15)), int(90 + 165 * (k / 15) ** 0.7)) for k in range(1, 16)], np.uint8)
    last = np.zeros((H, W), np.uint8); frames = []
    L = np.array([0.3, -0.5, -0.8]); L /= np.linalg.norm(L)
    for i in range(nf * 2):
        new = np.zeros((H, W), np.uint8)
        polys = frame_faces(i)
        for poly, lt in polys:
            m = mask(poly); cx = int(round(sum(p[0] for p in poly) / 4)); cy = int(round(sum(p[1] for p in poly) / 4))
            if variant == 0:
                src = shift(PIC >> 1, cx - 160, cy - 100)                 # (8 colours) and the face's light: plane 3
                (ax, ay), (bx, by), (qx, qy) = poly[0], poly[1], poly[3]
                lit = ((bx - ax) * 0.3 - (by - ay) * 0.2 + (qy - ay) * 0.4) > 0
                v = (src & 7) | (8 if lit else 0)
                v = np.where(src == 0, 1 if not lit else 9, v)
            else:
                half = np.zeros((H, W), np.uint8)
                small = last[0::2, 0::2]                                    # (160 x 100)
                half[50:150, 80:240] = small
                src = shift(half, cx - 160, cy - 100)
                v = np.where(src > 0, np.minimum(15, src + 1), 1 + int(round(5 * lt)))   # (the face lit; each
                                                                            # generation a shade brighter)
            new = np.where(m, v, new)
        im = Image.fromarray(new.astype(np.uint8)); d = ImageDraw.Draw(im)
        for poly, lt in polys: d.line(poly + [poly[0]], fill=15)
        new = np.array(im); last = new
        if i >= nf: frames.append(Image.fromarray(pal[new]).resize((640, 400), Image.NEAREST))
    frames[0].save('stencil%d.gif' % variant, save_all=True, append_images=frames[1:], duration=40, loop=0)
    return frames[40]
a = run(1); b = run2()
S = Image.new('RGB', (1290, 400)); S.paste(a, (0, 0)); S.paste(b, (650, 0)); S.save('stencil_sheet.png')
