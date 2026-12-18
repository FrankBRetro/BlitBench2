"""FXLAB prototype: halftone sprites - a swarm, then bullet-hell particles, over a bitmap background.
Each sprite drawn as the STE would: its 16 rows in the halftone RAM rotated right by its pixel offset (ROR), one blit
(HOP 1 halftone, OP 7 OR) into plane 3, XC 2 with EM1 = $ffff >> s (the left word) and EM3 = ~EM1 (the right word);
XC 1 when it fits one word. Sprites sorted by (animation frame, offset). n-plane sprites (n = 1-4) sit in the top n planes over a background in
the other 4 - n: a mask first (one halftone load: two blits, the left and right words, each n planes wide by
DST_XINC 2, OP 4 D AND NOT halftone), then each plane OR'd (a halftone load a plane, a blit a sprite).
Background: planes 0-2 (8 colours); plane 3 the sprites, colours 8-15 the sprite colour over each background colour.
The count ramps until a bus-access model of the frame runs out of 20 ms. (C) 2026 Francis C Bullen - MIT licence"""
import math, os, subprocess, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 320, 200, 50
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out'); os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)

# ---------------------------------------------------------------- the background: rendered, 8 colours, dithered
def background_rgb():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    img = np.zeros((H, W, 3), np.float32)
    t = y / H
    img[:] = np.stack([20 + 90 * t, 10 + 30 * t, 60 + 60 * t], -1)               # night to dusk
    for _ in range(140):                                                         # stars
        sx, sy = rng.integers(0, W), rng.integers(0, 110)
        img[sy, sx] = (200, 200, 230)
    px, py, pr = 232, 62, 44                                                     # a planet, lit from the left
    d = np.hypot(x - px, y - py)
    m = d < pr
    nz = np.sqrt(np.clip(1 - (d / pr) ** 2, 0, 1))
    light = np.clip(((px - x) * 0.6 + (py - y) * 0.4) / pr * 0.7 + nz * 0.6, 0, 1)
    band = 0.5 + 0.5 * np.sin((y - py) / 5.0 + np.sin((x - px) / 17.0))
    col = np.stack([200 * light * (0.7 + 0.3 * band), 120 * light * (0.6 + 0.4 * band), 90 * light], -1)
    img[m] = col[m]
    ring = (np.abs(((x - px) / 78) ** 2 + ((y - py) / 13) ** 2 - 1) < 0.10) & ~((d < pr) & (y < py + 2))
    img[ring] = (170, 150, 120)
    def ridge(base, amp, f, seed, c):
        r = np.random.default_rng(seed); ph = r.uniform(0, 6, 4)
        h = base + amp * (0.5 * np.sin(x[0] * f + ph[0]) + 0.3 * np.sin(x[0] * f * 2.3 + ph[1]) + 0.2 * np.sin(x[0] * f * 5.1 + ph[2]))
        mm = y > h[None, :]
        shade = np.clip(1 - (y - h[None, :]) / 60, 0.45, 1)[..., None]
        img[mm] = (np.array(c, np.float32) * shade)[mm]
    ridge(128, 22, 0.021, 1, (70, 60, 110))
    ridge(150, 16, 0.034, 2, (45, 40, 75))
    ridge(172, 10, 0.05, 3, (22, 20, 38))
    img = cv2.GaussianBlur(img, (0, 0), 0.6)
    return img
def quant(img, k):
    # k colours by k-means, on the STE's 16 levels; Floyd-Steinberg
    Z = img.reshape(-1, 3).astype(np.float32)
    _, _, cen = cv2.kmeans(Z, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5), 4, cv2.KMEANS_PP_CENTERS)
    pal = np.clip(np.round(cen / 17), 0, 15) * 17
    pal = pal[np.argsort(pal.sum(1))]
    idx = np.zeros((H, W), np.uint8); e = img.copy()
    for yy in range(H):
        for xx in range(W):
            o = e[yy, xx]; k = int(np.argmin(((pal - o) ** 2).sum(1))); idx[yy, xx] = k
            q = o - pal[k]
            if xx + 1 < W: e[yy, xx + 1] += q * 7 / 16
            if yy + 1 < H:
                if xx: e[yy + 1, xx - 1] += q * 3 / 16
                e[yy + 1, xx] += q * 5 / 16
                if xx + 1 < W: e[yy + 1, xx + 1] += q * 1 / 16
    return idx, pal

# ---------------------------------------------------------------- the sprites: 1 bit, 4 animation frames
def bits(a): return [int(''.join('1' if v else '0' for v in r), 2) for r in a]
def wasp(f):                                                     # 16 x 16: a body, wings flapping
    y, x = np.mgrid[0:16, 0:16].astype(float)
    m = ((x - 7.5) / 2.6) ** 2 + ((y - 9) / 5.2) ** 2 < 1
    m |= np.hypot(x - 7.5, y - 3.2) < 2.3
    a = [0.15, 0.55, 0.95, 0.55][f]
    for sgn in (-1, 1):
        cx, cy = 7.5 + sgn * 4.6 * math.cos(a), 7.5 - 3.8 * math.sin(a)
        m |= ((x - cx) / 3.3) ** 2 + ((y - cy) / 2.2) ** 2 < 1
    m &= ~((np.abs(y - 9.5) < 0.6) & (np.abs(x - 7.5) < 2))      # a stripe
    m &= ~((np.abs(y - 12) < 0.6) & (np.abs(x - 7.5) < 1.6))
    return bits(m)
def bullet(f):                                                   # 8 x 8 in the word's left half: a spinning star
    y, x = np.mgrid[0:8, 0:8].astype(float) - 3.5
    r, th = np.hypot(x, y), np.arctan2(y, x) + f * math.pi / 8
    m = (r < 2.0) | ((r < 3.9) & (np.cos(4 * th) > 0.55))
    m &= ~(r < 0.8) if f & 1 else True
    return [v << 8 for v in bits(m)]
WASP = [wasp(f) for f in range(4)]
BUL = [bullet(f) for f in range(4)]

# ---------------------------------------------------------------- the blitter's way: halftone = ROR(row, s), end masks
def ror(v, s): return ((v >> s) | (v << (16 - s))) & 0xffff if s else v
def draw(p3, x, y, rows, wide):
    s, w = x & 15, x >> 4
    ht = np.array([ror(r, s) for r in rows], np.uint16)          # (the halftone RAM, loaded once a bucket)
    em1 = 0xffff >> s
    n = len(rows)
    if s + wide <= 16:                                           # XC 1: one word
        p3[y:y + n, w] |= ht & np.uint16(em1)
        return n * 2
    p3[y:y + n, w] |= ht & np.uint16(em1)                        # XC 2: EM1 the left word, EM3 the right
    p3[y:y + n, w + 1] |= ht & np.uint16(~em1 & 0xffff)
    return n * 4
def check():                                                      # the same as shifting the shape across
    for _ in range(200):
        x, y, f = rng.integers(0, 304), rng.integers(0, 184), rng.integers(0, 4)
        p = np.zeros((200, 20), np.uint16); draw(p, x, y, WASP[f], 16)
        q = np.zeros((200, 320), bool)
        for r, v in enumerate(WASP[f]):
            for b in range(16):
                if v >> (15 - b) & 1: q[y + r, x + b] = True
        assert (np.unpackbits(p.byteswap().view(np.uint8)).reshape(200, 320).astype(bool) == q).all()
check()

# ---------------------------------------------------------------- the frame's cost: bus accesses (4 cycles each)
BUDGET = 40000                      # 20 ms at 8 MHz
SLACK = 1.27                        # (Hatari ran Dull Playfield at 1.27 x the access model)
def cost(acc_blit, n, buckets):
    return 4000 + buckets * 60 + n * 12 + acc_blit + 1500          # plane 3 cleared; halftone loads; per-blit writes; the rest

# ---------------------------------------------------------------- the motion: waves
NMAX = 900
ph = np.arange(NMAX)
def swarm_pos(i, t):
    g = i * 0.618034
    x = 152 + 118 * np.sin(0.019 * t + 2 * math.pi * g) * np.cos(0.007 * t + i * 0.011) + 26 * np.sin(0.051 * t + i * 0.37)
    y = 92 + 64 * np.sin(0.023 * t + 2 * math.pi * (i * 0.414214)) + 18 * np.cos(0.043 * t + i * 0.23)
    return np.clip(x, 0, 303).astype(int), np.clip(y, 0, 183).astype(int)

def font():
    return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf', 9)
FONT = font()
def text_mask(s):
    im = Image.new('1', (W, 12)); ImageDraw.Draw(im).text((2, 0), s, 1, font=FONT)
    return np.array(im, bool)

def mixpal(pal, c, k):
    return np.vstack([pal, np.clip(np.round((pal * (1 - k) + np.array(c) * k) / 17), 0, 15) * 17])


# ---------------------------------------------------------------- n-plane sprites: shaded, quantised to 2^n - 1 colours
def render_bee(f):
    """16 x 16 RGBA, frame f: a striped body, a head, wings flapping"""
    y, x = np.mgrid[0:16, 0:16].astype(float) + 0.5
    rgb = np.zeros((16, 16, 3)); a = np.zeros((16, 16), bool)
    ang = [0.15, 0.55, 0.95, 0.55][f]
    for sgn in (-1, 1):                                          # wings: pale blue, behind
        cx, cy = 8 + sgn * 4.6 * math.cos(ang), 7.5 - 3.8 * math.sin(ang)
        m = ((x - cx) / 3.4) ** 2 + ((y - cy) / 2.3) ** 2 < 1
        rgb[m] = (170, 210, 255); a |= m
    m = ((x - 8) / 2.8) ** 2 + ((y - 9.5) / 5.3) ** 2 < 1          # body: shaded yellow, black stripes
    sh = np.clip(1.15 - (x - 6.5) / 6, 0.35, 1.1)[..., None]
    body = np.array([255, 200, 40]) * sh
    stripe = (np.abs((y - 9.5) % 3.4 - 1.7) < 0.75) & (y > 7)
    body = np.where(stripe[..., None], np.array([40, 30, 20]) * sh, body)
    rgb[m] = body[m]; a |= m
    m = np.hypot(x - 8, y - 3.6) < 2.4                           # head
    rgb[m] = (np.array([70, 50, 30]) * sh)[m]; a |= m
    m = np.hypot(x - 7.0, y - 3.0) < 0.8; rgb[m] = (240, 240, 240)  # glint
    return rgb, a
def render_orb(f):
    """8 x 8 (in a 16-wide cell's left half): a glowing orb, a ring that spins"""
    y, x = np.mgrid[0:8, 0:16].astype(float) + 0.5 - 4
    r, th = np.hypot(x, y), np.arctan2(y, x) + f * math.pi / 8
    a = (r < 2.4) | ((r < 4.0) & (np.cos(4 * th) > 0.4))
    a &= x < 4
    t = np.clip(1 - r / 4.0, 0, 1)[..., None]
    rgb = np.array([255, 60, 200]) * (0.35 + 0.65 * t) + np.array([255, 255, 255]) * (t ** 3)
    return np.clip(rgb, 0, 255), a
def sprite_set(render, nfr, n):
    """the frames as plane words, a mask, and the 2^n - 1 colours"""
    fr = [render(f) for f in range(nfr)]
    px = np.vstack([rgb[a] for rgb, a in fr]).astype(np.float32)
    k = 2 ** n - 1
    if k == 1: cen = np.array([[255, 200, 60]], np.float32) if render is render_bee else np.array([[255, 90, 210]], np.float32)
    else:
        _, _, cen = cv2.kmeans(px, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, 0.5), 6, cv2.KMEANS_PP_CENTERS)
    cen = np.clip(np.round(cen / 17), 0, 15) * 17
    out = []
    for rgb, a in fr:
        h = rgb.shape[0]
        idx = np.zeros(rgb.shape[:2], int)
        d = ((rgb[..., None, :] - cen[None, None]) ** 2).sum(-1)
        idx[a] = d.argmin(-1)[a] + 1
        planes = [bits(((idx >> p) & 1).astype(bool)) for p in range(n)]
        out.append((bits(a), planes))
    return out, cen

def draw_n(scr, x, y, spr, n, wide, B):
    """the blits for one sprite (the halftone loads are counted per bucket); B: the first sprite plane"""
    mask, planes = spr
    s, w = x & 15, x >> 4
    one = s + wide <= 16
    em1 = 0xffff >> s
    rows = len(mask)
    cols = [(w, em1)] if one else [(w, em1), (w + 1, ~em1 & 0xffff)]
    acc = blits = 0
    if n > 1:                                                    # the mask: D AND NOT halftone, n planes a blit
        ht = np.array([ror(r, s) for r in mask], np.uint16)
        for c, em in cols:
            for p in range(n): scr[B + p, y:y + rows, c] &= ~(ht & np.uint16(em))
            acc += rows * n * 2; blits += 1
    for p in range(n):                                           # each plane: OR halftone
        ht = np.array([ror(r, s) for r in planes[p]], np.uint16)
        for c, em in cols: scr[B + p, y:y + rows, c] |= ht & np.uint16(em)
        acc += rows * len(cols) * 2; blits += 1
    return acc, blits

def frame_cost(acc, blits, n, nspr, buckets, rows, ncols):
    clear = min(4000 * n, nspr * (rows * ncols * n + 12))        # the sprite planes cleared: whole, or each sprite's box
    return (clear + buckets * (60 if n == 1 else 60 * (n + 1)) + blits * 12 + acc + 1500) * SLACK

def palette(bgpal, cen, n):
    """index = background (low 4 - n bits) | sprite colour << (4 - n): any sprite colour hides the background"""
    P = np.zeros((16, 3))
    for i in range(16):
        b, sc = i & ((1 << (4 - n)) - 1), i >> (4 - n)
        P[i] = cen[sc - 1] if sc else bgpal[b]
    return P

NMAX = 900
ph = np.arange(NMAX)
def main():
    img = background_rgb()
    bgs = {}
    for n in (1, 2, 3):
        bgs[n] = quant(img, 2 ** (4 - n))
    # 4 planes: no planes left - colour 0 only, a raster a line (the sky's colours down the screen)
    rows = np.clip(np.round(img.mean(1) / 17), 0, 15) * 17
    bgs[4] = (np.zeros((H, W), np.uint8), rows)
    SEG = 420
    phases = [('SWARM', n) for n in (1, 2, 3, 4)] + [('BULLETS', n) for n in (1, 2, 3, 4)]
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W * 3, H * 3),
                           '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'veryfast',
                           os.path.join(OUT, 'halftone_planes.mp4')], stdin=subprocess.PIPE)
    results = []
    for kind, n in phases:
        B = 4 - n
        if kind == 'SWARM': sprs, cen = sprite_set(render_bee, 4, n); wide, srows, ncols = 16, 16, 2
        else: sprs, cen = sprite_set(render_orb, 4, n); wide, srows, ncols = 8, 8, 1.6
        if n < 4:
            bgi, bgpal = bgs[n]; P = palette(bgpal, cen, n); rasters = None
        else:
            bgi = bgs[4][0]; P = palette(np.zeros((1, 3)), cen, 4); rasters = bgs[4][1]
        nspr, held, bullets, best = 8, False, [], 0
        for tt in range(SEG):
            t = tt + (0 if kind == 'SWARM' else 7)
            scr = np.zeros((4, 200, 20), np.uint16)
            acc = blits = 0; keys = set()
            if kind == 'SWARM':
                xs, ys = swarm_pos(ph[:nspr], t)
                fr = (t // 3 + ph[:nspr]) & 3
                for i in range(nspr):
                    a_, b_ = draw_n(scr, int(xs[i]), int(ys[i]), sprs[fr[i]], n, wide, B); acc += a_; blits += b_
                    keys.add((int(fr[i]), int(xs[i]) & 15))
                c = frame_cost(acc, blits, n, nspr, len(keys), srows, ncols)
                if not held and tt % 3 == 0:
                    per = c / nspr
                    if c + per * 4 < BUDGET: nspr += 4
                    else: held = True
                count = nspr
            else:
                rate = min(1.0, 0.2 + tt / 300)
                if not held:
                    every = max(1, int(round(3 / rate)))
                    for e, (ex, ey, k, spd, w_) in enumerate([(160, 40, 6, 1.25, 0.047), (60, 64, 3, 1.05, -0.061), (260, 64, 3, 1.05, 0.061)]):
                        if (tt + e) % every == 0:
                            for j in range(k): bullets.append([ex, ey, tt * w_ + 2 * math.pi * j / k, spd, tt, len(bullets)])
                    if tt % 50 == 25:
                        for j in range(32): bullets.append([160, 40, 2 * math.pi * j / 32 + tt * 0.1, 0.9, tt, len(bullets)])
                live = []
                for b in bullets:
                    age = tt - b[4]; a = b[2] + 0.0012 * age * math.sin(b[5] * 0.7); r = b[3] * age
                    x = int(b[0] + r * math.cos(a) - 4); y = int(b[1] + r * math.sin(a) - 4)
                    if 0 <= x <= 312 and 0 <= y <= 192:
                        live.append(b); f = (tt // 4 + b[5]) & 3
                        a_, b_ = draw_n(scr, x, y, sprs[f], n, wide, B); acc += a_; blits += b_
                        keys.add((f, x & 15))
                bullets = live; count = len(bullets)
                c = frame_cost(acc, blits, n, count, len(keys), srows, ncols)
                if not held and c > BUDGET * 0.97: held = True
                if held and c < BUDGET * 0.85: held = False
            if c <= BUDGET: best = max(best, count)
            label = '%s %dPL %4d  %2d.%dMS' % ('16x16' if kind == 'SWARM' else '8x8', n, count, int(c / 2000), int(c / 200) % 10)
            on = np.zeros((200, 320), np.uint8)
            for p in range(4):
                on |= (np.unpackbits(scr[p].byteswap().view(np.uint8)).reshape(200, 320) << p).astype(np.uint8)
            idx = bgi + on
            tm = text_mask(label)
            idx[188:200][tm] = 15
            rgb = P[idx]
            if rasters is not None: rgb[idx == 0] = np.repeat(rasters[:, None, :], 320, 1)[idx == 0]
            rgb = rgb.astype(np.uint8)
            ff.stdin.write(cv2.resize(rgb, (W * 3, H * 3), interpolation=cv2.INTER_NEAREST).tobytes())
            if tt == SEG - 20:
                Image.fromarray(rgb).resize((W * 3, H * 3), Image.NEAREST).save(os.path.join(OUT, 'pl_%s_%d.png' % (kind.lower(), n)))
        results.append((kind, n, best))
        print(kind, n, best, flush=True)
    ff.stdin.close(); ff.wait()
if __name__ == '__main__': main()
