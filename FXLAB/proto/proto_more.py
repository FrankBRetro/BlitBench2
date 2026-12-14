"""More prototypes (pixel-level models of what the blits do): an XOR-filled roto-zoomer, shade bobs (a blitter
adder through the planes, the bob ANDed with a turning halftone), a 16-level fire (bit-sliced averaging with
XOR/AND/OR blits) and an image scattered along sine paths by halftone slices. (C) 2026 Francis C Bullen - MIT"""
import sys, math
sys.path.insert(0, '..')
import numpy as np
from PIL import Image
import fx_data as D
W, H = 320, 200
def rgbw(w):
    n = lambda v: (((v & 7) << 1) | (v >> 3 & 1)) * 17
    return (n(w >> 8 & 15), n(w >> 4 & 15), n(w & 15))
def save(frames, name, d=50): frames[0].save(name, save_all=True, append_images=frames[1:], duration=d, loop=0)
def im(idx, pal): return Image.fromarray(np.array([rgbw(w) for w in pal], np.uint8)[idx]).resize((640, 400), Image.NEAREST)
BAY4 = np.array(D.BAY4); yy, xx = np.mgrid[0:H, 0:W]

# ---- 1. XOR-filled roto-zoomer: two families of parallel lines, each XOR-plotted one pixel a column and filled by
# the one cascading XOR blit; plane 0 = u stripes, plane 1 = v stripes: the palette XORs them into a checker.
# A second, bigger one in planes 2-3 turning the other way, seen through the first's light squares.
def stripes(a, period, phase):
    """one pixel a column a line (the CPU), then the cascade (one blit): stripes at angle a"""
    bm = np.zeros((H, W), np.uint8); plots = 0
    c, s = math.cos(a), math.sin(a)
    if abs(s) < 0.05: s = 0.05 * (1 if s >= 0 else -1)
    # lines: x c + y s = k period + phase  ->  y = (k period + phase - x c) / s
    ks = range(int(math.floor((min(0, W * c, H * s, W * c + H * s) - phase) / period)) - 1,
               int(math.ceil((max(0, W * c, H * s, W * c + H * s) - phase) / period)) + 2)
    for k in ks:
        for x in range(W):
            y = (k * period + phase - (x + 0.5) * c) / s
            yi = int(math.ceil(y - 0.5))
            if yi < 0: bm[0, x] ^= 1; plots += 1                 # (above the screen: starts the column set)
            elif yi < H: bm[yi, x] ^= 1; plots += 1
    for y in range(1, H): bm[y] ^= bm[y - 1]
    return bm, plots
pal = [0] * 16
for i in range(16):
    a = (i & 1) ^ (i >> 1 & 1); b = (i >> 2 & 1) ^ (i >> 3 & 1)
    pal[i] = D.ste(*((250, 200, 60) if a else ((40, 90, 200) if b else (10, 20, 70))))
frames = []; worst = 0
for f in range(60):
    t = 2 * math.pi * f / 60
    z = 18 + 10 * math.sin(t); a = t / 2
    u, n1 = stripes(a, z, 160 * math.cos(a) + 100 * math.sin(a) + f * 2)
    v, n2 = stripes(a + math.pi / 2, z, f * 1.3)
    z2 = 40 + 12 * math.cos(t); b = -t / 3
    u2, n3 = stripes(b, z2, f); v2, n4 = stripes(b + math.pi / 2, z2, -f)
    worst = max(worst, n1 + n2 + n3 + n4)
    frames.append(im(u | (v << 1) | (u2 << 2) | (v2 << 3), pal))
save(frames, 'rotozoom_xor.gif')
print('roto-zoomer: up to %d pixels plotted by the CPU a frame, then 4 cascade blits' % worst)

# ---- 2. shade bobs: each bob adds 1 to the 4-plane pixel value under it: a carry through the planes,
# c = bob; for each plane: carry' = plane AND c (a blit into a work bitmap), plane ^= c (a blit), c = carry'.
# 8 blits a bob (on its box only). The bob is a disc AND a halftone that turns every frame (HOP 3).
pal = []
for i in range(16):                                               # (a loop of colours: the count wraps round)
    h = i / 16
    pal.append(D.ste(*[255 * (0.5 + 0.5 * math.cos(2 * math.pi * (h - o))) ** 1.5 for o in (0, 0.33, 0.66)]))
pal[0] = D.ste(10, 0, 30)
planes = np.zeros((4, H, W), np.uint8)
R = 30
disc = ((np.mgrid[0:2 * R, 0:2 * R][0] - R + 0.5) ** 2 + (np.mgrid[0:2 * R, 0:2 * R][1] - R + 0.5) ** 2) < R * R
spiral = np.array([[D.BAY16[y][x] < 128 for x in range(16)] for y in range(16)])     # (half the pixels, Bayer)
frames = []
for f in range(160):
    t = f * 0.05
    ht = np.roll(np.roll(spiral, f % 16, axis=1), (f // 3) % 16, axis=0)   # rotated (ROL) and its start line moved
    for b in range(3):
        cx = int(160 + 110 * math.sin(t * (1 + b * 0.3) + b * 2)); cy = int(100 + 60 * math.sin(t * 1.7 + b))
        y0, x0 = cy - R, cx - R
        hy = (np.arange(y0, y0 + 2 * R) % 16)[:, None]; hx = (np.arange(x0, x0 + 2 * R) % 16)[None, :]
        c = (disc & ht[hy, hx]).astype(np.uint8)
        for p in range(4):
            box = planes[p, y0:y0 + 2 * R, x0:x0 + 2 * R]
            carry = box & c; box ^= c; c = carry
    if f % 2 == 0: frames.append(im(planes[0] | planes[1] << 1 | planes[2] << 2 | planes[3] << 3, pal))
save(frames, 'shadebobs_ht.gif', 60)
print('shade bobs: 8 blits a bob, 3 bobs a frame')

# ---- 3. a 16-level fire: the level's 4 bits in the 4 planes. new = (left + right + below + below2) / 4 - 1,
# all as whole-bitmap XOR / AND / OR blits (full adders, bit by bit); /4 is just taking bits 2-5: free.
FW, FH = 160, 64
def add(a, b):
    """bit-sliced add of two lists of bit-planes (LSB first): each op one blit"""
    out = []; c = None; ops = 0
    for i in range(max(len(a), len(b))):
        x = a[i] if i < len(a) else np.zeros_like(a[0]); y = b[i] if i < len(b) else np.zeros_like(a[0])
        if c is None: s = x ^ y; c = x & y; ops += 3
        else: t = x ^ y; s = t ^ c; c = (x & y) | (t & c); ops += 7
        out.append(s)
    out.append(c); return out, ops
def sub1(a):
    """a - 1, stopping at 0 (saturate): borrow chain"""
    out = []; br = np.ones_like(a[0]); ops = 0
    zero = ~(a[0] | a[1] | a[2] | a[3]) & 1; ops += 4
    for x in a:
        out.append(x ^ br); br = (~x & 1) & br; ops += 3
    return [o | zero & o for o in out] if False else [np.where(zero, x, o) for x, o in zip(a, out)], ops + 4
rng = np.random.default_rng(1)
fire = [np.zeros((FH, FW), np.uint8) for _ in range(4)]
pal = []
for i in range(16):
    tt = i / 15
    pal.append(D.ste(255 * min(1, tt * 1.6), 255 * max(0, min(1, tt * 2 - 0.6)), 255 * max(0, tt * 3 - 2)))
frames = []; nops = 0
for f in range(120):
    seed = (rng.random(FW) < 0.7).astype(np.uint8)                # the bottom two rows: hot, random (the CPU)
    for p in range(4): fire[p][-2:] = seed
    def sh(b, dx, dy):
        o = np.zeros_like(b)
        o[:FH - dy if dy else FH, max(0, dx):FW + min(0, dx)] = b[dy:, max(0, -dx):FW - max(0, dx)]
        return o
    L = [sh(b, 1, 1) for b in fire]; Rr = [sh(b, -1, 1) for b in fire]; Bl = [sh(b, 0, 1) for b in fire]; B2 = [sh(b, 0, 2) for b in fire]
    s1, o1 = add(L, Rr); s2, o2 = add(Bl, B2); s, o3 = add(s1, s2)
    avg = s[2:6]                                                    # / 4
    dec, o4 = sub1(avg)                                             # - 1, but only where a scrolling 1-in-4 halftone says
    m = (np.array(D.BAY4)[(np.arange(FH)[:, None] + f) & 3, np.arange(FW)[None, :] & 3] < 1)
    fire = [np.where(m, d, a).astype(np.uint8) & 1 for d, a in zip(dec, avg)]
    o4 += 8
    nops = o1 + o2 + o3 + o4 + 4 * 4
    big = np.zeros((H, W), int)
    idx = fire[0] | fire[1] << 1 | fire[2] << 2 | fire[3] << 3
    big[136:200, 80:240] = idx
    frames.append(im(big, pal))
save(frames, 'fire16.gif', 40)
print('fire: about %d blits a frame on %d x %d (%d words each)' % (nops, FW, FH, FW // 16 * FH))

# ---- 4. a picture scattered: 8 slices of a 4 x 4 Bayer (the halftone: the repeating 16-line pattern), each
# copied with HOP 3 (picture AND slice) shifted along its own sine path; the paths grow and shrink, so the
# picture bursts into moving dots and comes back together. 8 blits a plane.
pic = D.picture_a()
pal = D.sunset_pal()
frames = []
for f in range(90):
    t = f / 90; amp = 40 * math.sin(math.pi * t) ** 2
    out = np.zeros((H, W), int)
    for k in range(8):
        dx = int(round(amp * math.sin(2 * math.pi * t * 2 + k * 0.8)))
        dy = int(round(amp * 0.6 * math.cos(2 * math.pi * t * 1.5 + k * 1.3)))
        mask = (BAY4[yy & 3, xx & 3] // 2) == k                    # the slice, in screen coordinates
        src = np.roll(np.roll(pic, dy, 0), dx, 1)
        out = np.where(mask, src, out)
    frames.append(im(out, pal))
save(frames, 'scatter.gif', 50)
print('scatter: 8 blits a plane (32 full-screen blits) a frame')
