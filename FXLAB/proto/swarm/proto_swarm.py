"""FXLAB prototype: halftone sprites - a swarm, then bullet-hell particles, over a bitmap background.
Each sprite drawn as the STE would: its 16 rows in the halftone RAM rotated right by its pixel offset (ROR), one blit
(HOP 1 halftone, OP 7 OR) into plane 3, XC 2 with EM1 = $ffff >> s (the left word) and EM3 = ~EM1 (the right word);
XC 1 when it fits one word. Sprites sorted by (animation frame, offset): one halftone load a bucket.
Background: planes 0-2 (8 colours); plane 3 the sprites, colours 8-15 the sprite colour over each background colour.
The count ramps until a bus-access model of the frame runs out of 20 ms. (C) 2026 Francis C Bullen - MIT licence"""
import math, os, subprocess, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 320, 200, 50
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out'); os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)

# ---------------------------------------------------------------- the background: rendered, 8 colours, dithered
def background():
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
    # 8 colours by k-means, on the STE's 16 levels; Floyd-Steinberg
    Z = img.reshape(-1, 3).astype(np.float32)
    _, _, cen = cv2.kmeans(Z, 8, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5), 4, cv2.KMEANS_PP_CENTERS)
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

def main():
    bg, pal = background()
    Image.fromarray(pal[bg].astype(np.uint8)).resize((W * 3, H * 3), Image.NEAREST).save(os.path.join(OUT, 'background.png'))
    palA = mixpal(pal, (255, 205, 70), 0.75)
    palB = mixpal(pal, (255, 90, 210), 0.80)
    T1, T2 = 750, 1600
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W * 3, H * 3),
                           '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'veryfast',
                           os.path.join(OUT, 'halftone_sprites.mp4')], stdin=subprocess.PIPE)
    n, held, bullets, nxt = 32, False, [], 0
    log = []
    for t in range(T2):
        p3 = np.zeros((200, 20), np.uint16)
        if t < T1:                                                # ---- the swarm: 16 x 16, 4 frames
            if t == 0: n, held = 32, False
            xs, ys = swarm_pos(ph[:n], t)
            fr = (t // 3 + ph[:n]) & 3
            acc = sum(draw(p3, int(xs[i]), int(ys[i]), WASP[fr[i]], 16) for i in range(n))
            nb = len(set(zip(fr.tolist(), (xs & 15).tolist())))
            c = cost(acc, n, nb) * SLACK
            if not held and t % 4 == 0:
                if c + (acc / n + 12) * SLACK * 8 < BUDGET: n += 8
                else: held = True
            label = '16x16 SWARM  %3d SPRITES  %2d.%d MS' % (n, int(c / 2000), int(c / 200) % 10)
            P = palA
        else:                                                     # ---- bullet hell: 8 x 8, spirals and rings
            tt = t - T1
            if tt == 0: bullets, held = [], False
            rate = min(1.0, 0.2 + tt / 450)                     # (the fire rate ramps up)
            if not held:
                every = max(1, int(round(3 / rate)))
                for e, (ex, ey, k, spd, w) in enumerate([(160, 40, 6, 1.25, 0.047), (60, 64, 3, 1.05, -0.061), (260, 64, 3, 1.05, 0.061)]):
                    if (tt + e) % every == 0:
                        for j in range(k):
                            bullets.append([ex, ey, tt * w + 2 * math.pi * j / k, spd, tt, len(bullets)])
                if tt % 50 == 25:                                 # a ring burst now and then
                    for j in range(32):
                        bullets.append([160, 40, 2 * math.pi * j / 32 + tt * 0.1, 0.9, tt, len(bullets)])
            live, acc, keys = [], 0, set()
            for b in bullets:
                age = tt - b[4]
                a = b[2] + 0.0012 * age * math.sin(b[5] * 0.7)           # (a slow curve: waves)
                r = b[3] * age
                x = int(b[0] + r * math.cos(a) - 4); y = int(b[1] + r * math.sin(a) - 4)
                if 0 <= x <= 312 and 0 <= y <= 192:
                    live.append(b); f = (tt // 4 + b[5]) & 3
                    acc += draw(p3, x, y, BUL[f], 8); keys.add((f, x & 15))
            bullets = live; n = len(bullets)
            c = cost(acc, n, len(keys)) * SLACK
            if not held and c > BUDGET * 0.96: held = True
            if held and c < BUDGET * 0.80: held = False
            label = '8x8 PARTICLES %3d SPRITES  %2d.%d MS' % (n, int(c / 2000), int(c / 200) % 10)
            P = palB
        log.append((t, n, c))
        on = np.unpackbits(p3.byteswap().view(np.uint8)).reshape(200, 320).astype(bool)
        on[188:200] |= text_mask(label)
        idx = bg + (on.astype(np.uint8) << 3)
        rgb = P[idx].astype(np.uint8)
        ff.stdin.write(cv2.resize(rgb, (W * 3, H * 3), interpolation=cv2.INTER_NEAREST).tobytes())
        if t in (700, 1500):
            Image.fromarray(rgb).resize((W * 3, H * 3), Image.NEAREST).save(os.path.join(OUT, 'still_%d.png' % t))
    ff.stdin.close(); ff.wait()
    for t, n, c in log[::100]: print(t, n, round(c / 2000, 1))
main()
