# HAM6 effects, the Amiga model (prototypes for review): 1 odd / even plane shift (BPLCON1 by the copper),
# 2 control planes swapped for patterns, 3 colour spilling right (comets), 4 channel-separated bobs, 5 control-only
# wipes. A pixel: 6 bits, planes 1-6 = bits 0-5; bits 5,4 the control (00 palette, 01 blue, 10 red, 11 green).
import sys, math, numpy as np
from PIL import Image
import os; _h = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, _h); sys.path.insert(0, os.path.join(_h, '..', '..', 'LINES')); sys.path.insert(0, '/home/claude/lines')
W, H = 320, 200

def decode(pix, pal):
    """pix (H, W) 6-bit; pal (H, 16, 3) 0-15 a line (the copper's); each line starts from COLOR00"""
    cur = pal[:, 0, :].astype(np.int32).copy(); out = np.zeros((H, W, 3), np.uint8)
    rows = np.arange(H)
    for x in range(W):
        p = pix[:, x]; ct = p >> 4; v = (p & 15).astype(np.int32)
        m = ct == 0; cur[m] = pal[rows[m], v[m]]
        cur[ct == 1, 2] = v[ct == 1]; cur[ct == 2, 0] = v[ct == 2]; cur[ct == 3, 1] = v[ct == 3]
        out[:, x] = cur * 17
    return out

def save(name, frames, dur=40):
    ims = [Image.fromarray(f).resize((640, 400), Image.NEAREST) for f in frames]
    ims[0].save('/tmp/%s.gif' % name, save_all=True, append_images=ims[1:], duration=dur, loop=0)
    sheet = Image.new('RGB', (1280, 800))
    for i, k in enumerate(np.linspace(0, len(ims) - 1, 4).astype(int)): sheet.paste(ims[k], ((i % 2) * 640, (i // 2) * 400))
    sheet.save('/tmp/%s.png' % name)

def tri(u): u = np.mod(u, 1.0); return 1 - np.abs(2 * u - 1)

def background(ft):
    """a full-screen HAM picture: each line a palette pixel (colour 1, the copper's y gradient), then modify-blue
    pixels: a moving ramp across x"""
    pix = np.zeros((H, W), np.uint8); pal = np.zeros((H, 16, 3), np.int32)
    xs = np.arange(W)
    blue = np.round(15 * tri(xs / 640 + ft / 90)).astype(np.uint8)
    pix[:, :] = 0x10 | blue; pix[:, 0] = 1
    for y in range(H):
        v = tri(y / 400 + ft / 70)
        pal[y, 1] = [int(round(2 + 11 * v)), int(round(12 - 9 * v)), 0]
    return pix, pal

def cube_on_bg(ft):
    """the HAM cube (ham_model's, moving colours) over the background picture"""
    import ham_model as HM, gen_cube as C
    global _F
    try: _F
    except NameError: _F = C.frames()
    cp, cc = HM.frame_planes(_F[ft % 256], ft)
    bp, bc = background(ft)
    m = cp != 0
    pix = np.where(m, cp, bp)
    pal = cc.copy(); pal[:, 1:7] = np.where(cc[:, 1:7].any(2, keepdims=True), cc[:, 1:7], pal[:, 1:7])
    # colour 1 is the background's: the cube's face 0 moved to colour 7
    f0 = (cp & 0x3f) == 1; pix[f0] = 7; pal[:, 7] = cc[:, 1]; pal[:, 1] = bc[:, 1]
    # the pixel after the cube's span on each line: the background's palette pixel again (else the cube's colour
    # spills right): a blit, the cube's mask shifted one right AND NOT the mask
    after = np.zeros_like(m); after[:, 1:] = m[:, :-1] & ~m[:, 1:]
    pix[after] = 1
    return pix, pal

# ---- 1. odd / even planes shifted apart (BPLCON1: PF1 = planes 1, 3, 5 delayed 0-15 pixels), a value a line
def fx_shift(nfr=120):
    out = []
    for ft in range(nfr):
        pix, pal = cube_on_bg(ft)
        odd, even = pix & 0b010101, pix & 0b101010
        res = np.empty_like(pix)
        amp = 7.5 * (0.5 - 0.5 * math.cos(2 * math.pi * ft / nfr))          # (in and out: 0 at the ends)
        for y in range(H):
            d = int(round(amp + amp * math.sin(y / 9 + ft / 5)))
            o = np.roll(odd[y], d); o[:d] = 0                                # (the delay: the line's start empty)
            res[y] = o | even[y]
        out.append(decode(res, pal))
    return out

# ---- 2. the control planes (5, 6) swapped for patterns, the data planes (1-4) kept: stripes, checks, rings
def fx_ctrl(nfr=120):
    out = []
    yy, xx = np.mgrid[0:H, 0:W]
    pats = [lambda t: ((yy + (8 * np.sin(xx / 20 + t / 6)).astype(int)) // 6) % 3 + 1,   # wavy bands of one component
            lambda t: (((xx + yy + 2 * t) // 8) % 3) + 1,                     # diagonal bands of one component
            lambda t: ((np.hypot(xx - 160, yy - 100) / 6 - t / 3).astype(int) % 4)]   # rings, palette pixels between
    for ft in range(nfr):
        pix, pal = cube_on_bg(ft)
        k = ft * len(pats) // nfr
        ctrl = pats[k](ft).astype(np.uint8)
        res = (pix & 15) | (ctrl << 4)
        res[:, 0] = pix[:, 0]
        out.append(decode(res, pal))
    return out

# ---- 3. colour spilling right: a blue plasma of modify-blue pixels, stars as palette pixels; each star's red and green
#      run right until a "gate" (a modify-red 0 or modify-green 0 pixel, scattered) - comet tails changing colour
def fx_comets(nfr=120):
    rng = np.random.default_rng(3)
    yy, xx = np.mgrid[0:H, 0:W]
    gr = np.zeros((H, W), bool); gg = np.zeros((H, W), bool)                 # the gates: fixed, a few a line
    for y in range(H):
        for x in rng.choice(W, 10, replace=False): gr[y, x] = True
        for x in rng.choice(W, 10, replace=False): gg[y, x] = True
    N = 140; sx = rng.uniform(0, W, N); sy = rng.integers(0, H, N); sv = rng.uniform(1.5, 5, N); sc = rng.integers(1, 16, N)
    pal1 = np.zeros((16, 3), int)
    for c in range(1, 16):
        h = (c - 1) / 15; pal1[c] = [int(round(15 * tri(h + 0.5 + 0.17))), int(round(15 * tri(h + 0.5 - 0.17))), 15]
    out = []
    for ft in range(nfr):
        plasma = np.round(5 + 4 * np.sin(xx / 23 + ft / 9) * np.cos(yy / 17 - ft / 13)).astype(np.uint8)
        pix = (0x10 | plasma).astype(np.uint8)
        gsh = (ft * 2) % W                                                    # (the gates drift too)
        pix[np.roll(gr, gsh, 1)] = 0x20; pix[np.roll(gg, -gsh, 1)] = 0x30
        x = ((sx - ft * sv) % W).astype(int)
        pix[sy, x] = sc
        pix[:, 0] = 0
        pal = np.broadcast_to(pal1, (H, 16, 3)).copy()
        out.append(decode(pix, pal))
    return out

# ---- 4. channel-separated bobs: the control planes a fixed R G B column pattern (x % 3); red, green and blue bobs
#      drawn into the data planes in their own columns (the max of the bobs there): overlaps mix like light
def fx_bobs(nfr=120):
    yy, xx = np.mgrid[0:H, 0:W]
    ctrl = (np.array([2, 3, 1], np.uint8)[xx % 3])                           # red, green, blue columns
    out = []
    for ft in range(nfr):
        t = 2 * math.pi * ft / nfr
        val = np.zeros((H, W), np.uint8)
        for ch in range(3):
            for b in range(4):
                ph = t * (1 + 0.3 * b) + ch * 2.1 + b * 1.7
                cx = 160 + 110 * math.sin(ph); cy = 100 + 70 * math.sin(1.3 * ph + b)
                d = np.hypot(xx - cx, yy - cy)
                v = np.clip(np.round(15 * (1 - d / 46)), 0, 15).astype(np.uint8)
                m = (xx % 3) == ch
                val[m] = np.maximum(val[m], v[m])
        pix = (ctrl << 4) | val; pix[:, 0] = 0
        out.append(decode(pix, np.zeros((H, 16, 3), np.int32)))
    return out

# ---- 5. control-only wipes: the cube picture; a circle wipe clears the control planes (palette pixels: the image
#      posterised to the 16 colours the data planes index), a diagonal one sets them all to modify-blue
def fx_wipe(nfr=120):
    yy, xx = np.mgrid[0:H, 0:W]
    out = []
    for ft in range(nfr):
        pix, pal = cube_on_bg(ft)
        pal = pal.copy()
        for c in range(8, 16): pal[:, c] = [c, 15 - c, (c * 5) % 16]          # (posterised: the spare colours)
        r = 200 * tri(ft / nfr)
        circ = np.hypot(xx - 160, yy - 100) < r
        diag = (xx + yy) < (ft * 6) % 640 - 100
        res = pix.copy()
        res[circ] &= 15
        res[diag & ~circ] = 0x10 | (pix[diag & ~circ] & 15)
        res[:, 0] = pix[:, 0]
        out.append(decode(res, pal))
    return out


# ---- 6. moire: two big ring images drawn once (640 x 400); the odd planes (1, 3, 5) show one, the even planes (2, 4, 6)
#      the other, each group moved by its plane pointers (lines, words) and BPLCON1 (its own fine scroll): no drawing
#      at all a frame. Each pixel's 6 bits mix the two ring sets - which component it changes and to what - so the
#      interference comes out in colour; the 16 palette colours a copper gradient down the screen
def rings(scale, seed):
    yy, xx = np.mgrid[0:2 * H, 0:2 * W]
    d = np.hypot(xx - W, yy - H) / scale
    return (d.astype(int) & 63).astype(np.uint8)                 # the distance's bits: a plane each
RA, RB = rings(2.2, 0), rings(2.9, 1)
def fx_moire(nfr=120, mix=None, force=0b001000, lo=6):
    out = []
    for ft in range(nfr):
        t = 2 * math.pi * ft / nfr
        ax, ay = int(W / 2 + 120 * math.sin(t)), int(H / 2 + 80 * math.sin(2 * t))
        bx, by = int(W / 2 + 120 * math.sin(t + 2.1)), int(H / 2 + 80 * math.cos(t + 0.7))
        A = RA[ay:ay + H, ax:ax + W]; B = RB[by:by + H, bx:bx + W]
        pix = (A & (0b010101 & ~force & 63)) | (B & (0b101010 & ~force & 63)) | force   # a plane always set: no dark values
        # (plane 4 points at one row of $ffff words, modulo -40: the same 40 bytes every line)
        pal = np.zeros((H, 16, 3), np.int32)
        for y in range(H):
            for c in range(16):
                h = c / 16 + y / 400 + ft / nfr                 # (the palette pixels: 8-15 only, kept bright too)
                pal[y, c] = [int(round(lo + (15 - lo) * tri(h + k / 3))) for k in range(3)]
        out.append(decode(pix, pal))
    return out


def fx_moire2(): return fx_moire(force=0b000100, lo=3)     # plane 3 always set: values 4-7 and 12-15, more contrast

if __name__ == '__main__':
    for n in sys.argv[1:]:
        save('hamfx_' + n, globals()['fx_' + n]()); print(n, 'ok', flush=True)
