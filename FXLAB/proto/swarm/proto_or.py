"""FXLAB prototype, part 2: halftone sprites - the mask as a plane, full masking, blends.
 MASK PLANE n: the top sprite plane is the mask itself (2^(n-1) colours): the mask's halftone clears the n-1 lower
   sprite planes (two blits, n-1 planes wide) and ORs the top plane (one blit, the same halftone); then n-1 planes OR.
 FULL MASK: 15-colour 4-plane sprites over a 16-colour bitmap: each sprite's box restored from a clean copy (two blits,
   4 planes wide, HOP 2 OP 3), the mask (two blits, OP 4, 4 planes), 4 planes OR.
 BLENDS (1 plane, the same blits): colours 8-15 set to the background seen through, lit up, or darkened.
 ADD: 2-plane saturating counters (planes 2-3, the background in 0-1): W = p2 AND halftone (HOP 3, source p2);
   p2 ^= halftone; p3 |= W; p2 |= p3 AND halftone - overlaps glow brighter.
8-row bullets: two 8-row patterns a halftone load (CTRL's start line 0 or 8 picks one).
(C) 2026 Francis C Bullen - MIT licence"""
import math, os, subprocess
import numpy as np, cv2
from PIL import Image
from proto_planes import *

def cols_of(x, wide):
    s, w = x & 15, x >> 4
    em1 = 0xffff >> s
    return s, ([(w, em1)] if s + wide <= 16 else [(w, em1), (w + 1, ~em1 & 0xffff)])
def HT(rows, s): return np.array([ror(r, s) for r in rows], np.uint16)

def d_mplane(scr, x, y, spr, n, wide, B, bg=None):
    mask, planes = spr
    s, cols = cols_of(x, wide); rows = len(mask); acc = bl = 0
    m = HT(mask, s)
    for c, em in cols:
        for p in range(n - 1): scr[B + p, y:y + rows, c] &= ~(m & np.uint16(em))
        if n > 1: acc += rows * (n - 1) * 2; bl += 1
        scr[B + n - 1, y:y + rows, c] |= m & np.uint16(em); acc += rows * 2; bl += 1
    for p in range(n - 1):
        h = HT(planes[p], s)
        for c, em in cols: scr[B + p, y:y + rows, c] |= h & np.uint16(em); acc += rows * 2; bl += 1
    return acc, bl, n                                         # (halftone patterns a bucket)
def d_full(scr, x, y, spr, n, wide, B, bg=None):
    mask, planes = spr
    s, cols = cols_of(x, wide); rows = len(mask); acc = bl = 0
    acc += rows * 4 * 2 * len(cols); bl += len(cols)           # (the box restored: the screen is rebuilt here anyway)
    m = HT(mask, s)
    for c, em in cols:
        for p in range(4): scr[p, y:y + rows, c] &= ~(m & np.uint16(em))
        acc += rows * 4 * 2; bl += 1
    for p in range(4):
        h = HT(planes[p], s)
        for c, em in cols: scr[p, y:y + rows, c] |= h & np.uint16(em); acc += rows * 2; bl += 1
    return acc, bl, 5
def d_one(scr, x, y, spr, n, wide, B, bg=None):
    mask, planes = spr
    s, cols = cols_of(x, wide); rows = len(mask); acc = bl = 0
    m = HT(mask, s)
    for c, em in cols: scr[3, y:y + rows, c] |= m & np.uint16(em); acc += rows * 2; bl += 1
    return acc, bl, 1
def d_add(scr, x, y, spr, n, wide, B, bg=None):
    mask, planes = spr
    s, cols = cols_of(x, wide); rows = len(mask); acc = bl = 0
    m = HT(mask, s)
    for c, em in cols:
        h = m & np.uint16(em)
        p2, p3 = scr[2, y:y + rows, c], scr[3, y:y + rows, c]
        w = p2 & h; p2 ^= h; p3 |= w; p2 |= p3 & h
        acc += rows * (2 + 2 + 3 + 3); bl += 4
    return acc, bl, 1

def d_or(scr, x, y, spr, n, wide, B, bg=None):
    mask, planes = spr
    s, cols = cols_of(x, wide); rows = len(mask); acc = bl = 0
    for p in range(n):
        h = HT(planes[p], s)
        for c, em in cols: scr[B + p, y:y + rows, c] |= h & np.uint16(em); acc += rows * 2; bl += 1
    return acc, bl, n
def spr_one(render, nfr):
    fr = [render(f) for f in range(nfr)]; return [(bits(a), []) for _, a in fr]
def spr_colours(render, nfr, k, top):
    fr = [render(f) for f in range(nfr)]
    px = np.vstack([rgb[a] for rgb, a in fr]).astype(np.float32)
    _, _, cen = cv2.kmeans(px, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, 0.5), 6, cv2.KMEANS_PP_CENTERS)
    cen = np.clip(np.round(cen / 17), 0, 15) * 17
    out = []
    for rgb, a in fr:
        idx = np.zeros(rgb.shape[:2], int)
        idx[a] = ((rgb[..., None, :] - cen[None, None]) ** 2).sum(-1).argmin(-1)[a] + top
        np_ = int(math.log2(top)) if top > 1 else 4
        out.append((bits(a), [bits(((idx >> p) & 1).astype(bool)) for p in range(np_)]))
    return out, cen

def cost(acc, bl, nspr, buckets, pats, rows, clear_planes, box):
    loads = math.ceil(pats * rows / 16)
    clear = min(4000 * clear_planes, nspr * (box + 12)) if clear_planes else 0
    return (clear + buckets * loads * 60 + bl * 12 + acc + 1500) * SLACK

def run():
    img = background_rgb()
    q = {k: quant(img, k) for k in (2, 4, 8, 16)}
    q[1] = (np.zeros((H, W), np.uint8), np.zeros((1, 3)))
    rasters = np.clip(np.round(img.mean(1) / 17), 0, 15) * 17
    phases = []
    for kind in ('SWARM', 'BULLETS'):
        for n in (2, 3, 4): phases.append((kind, 'OR %d' % n, n))
    SEG = 330
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W * 3, H * 3),
                           '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'veryfast',
                           os.path.join(OUT, 'halftone_or.mp4')], stdin=subprocess.PIPE)
    res = []
    for kind, mode, n in phases:
        rend = render_bee if kind == 'SWARM' else render_orb
        wide, srows = (16, 16) if kind == 'SWARM' else (8, 8)
        base = np.zeros((4, 200, 20), np.uint16); P = np.zeros((16, 3))
        if mode.startswith('OR '):
            B = 4 - n; sprs, cen = sprite_set(rend, 4, n)
            if B: bi, bp = q[2 ** B]
            for i in range(16):
                b_, sc = i & ((1 << B) - 1), i >> B
                P[i] = cen[sc - 1] if sc else (bp[b_] if B else (0, 0, 0))
            draw, clr, box = d_or, n, srows * 2 * n
        elif mode.startswith('MASK PLANE'):
            B = 4 - n; top = 2 ** (n - 1)
            sprs, cen = spr_colours(rend, 4, top, top); bi, bp = q[2 ** B]
            for i in range(16):
                b_, sc = i & ((1 << B) - 1), i >> B
                P[i] = cen[sc - top] if sc >= top else (bp[b_] if sc == 0 else (255, 0, 255))
            draw, clr, box = d_mplane, n, srows * 2 * n
        elif mode == 'FULL MASK':
            B = 0; bi, bp = q[16]; P = bp.astype(float); draw, clr, box = d_full, 0, 0
            sprs = []
            for f in range(4):                                  # (the sprite in the picture's own 16 colours)
                rgb_, a_ = rend(f)
                ix = ((rgb_[..., None, :] - bp[None, None]) ** 2).sum(-1).argmin(-1)
                sprs.append((bits(a_), [bits(((ix >> p) & 1).astype(bool) & a_) for p in range(4)]))
        elif mode == 'ADD':
            B = 2; sprs = spr_one(rend, 4); bi, bp = q[4]
            glow = np.array([255, 190, 80]) if kind == 'SWARM' else np.array([255, 80, 210])
            for i in range(16): P[i] = np.clip(bp[i & 3] + glow * [0, 0.38, 0.7, 1.0][i >> 2], 0, 255)
            P = np.round(P / 17) * 17; draw, clr, box = d_add, 2, srows * 2 * 2
        else:
            B = 3; sprs = spr_one(rend, 4); bi, bp = q[8]
            glow = np.array([255, 200, 70]) if kind == 'SWARM' else np.array([255, 90, 210])
            for i in range(16):
                b_ = bp[i & 7]
                if i < 8: P[i] = b_
                elif mode == 'SEE-THROUGH': P[i] = b_ * 0.5 + glow * 0.5
                elif mode == 'GLOW': P[i] = np.clip(b_ + glow * 0.55, 0, 255)
                else: P[i] = b_ * 0.35
            P = np.round(P / 17) * 17; draw, clr, box = d_one, 1, srows * 2
        # background bits into the planes
        for p in range(4):
            base[p] = np.packbits(((bi >> p) & 1).astype(np.uint8), axis=1).view('>u2').astype(np.uint16)
        nspr, held, bullets, best = 8, False, [], 0
        for tt in range(SEG):
            t = tt + 300
            scr = base.copy() if mode == 'FULL MASK' else base.copy()
            if mode != 'FULL MASK':
                for p in range(B, 4): scr[p] = 0
            acc = bl = 0; keys = set(); pats = 1
            pos = []
            if kind == 'SWARM':
                xs, ys = swarm_pos(ph[:nspr], t); fr = (t // 3 + ph[:nspr]) & 3
                pos = [(int(xs[i]), int(ys[i]), int(fr[i])) for i in range(nspr)]
            else:
                rate = min(1.0, 0.2 + tt / 220)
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
                    if 0 <= x <= 312 and 0 <= y <= 192: live.append(b); pos.append((x, y, (tt // 4 + b[5]) & 3))
                bullets = live
            for x, y, f in pos:
                a_, b_, pats = draw(scr, x, y, sprs[f], n, wide, B); acc += a_; bl += b_; keys.add((f, x & 15))
            count = len(pos)
            c = cost(acc, bl, count, len(keys), pats, srows, clr, box)
            if kind == 'SWARM':
                if not held and tt % 3 == 0:
                    if c + c / max(1, count) * 4 < BUDGET: nspr += 4
                    else: held = True
            else:
                if not held and c > BUDGET * 0.97: held = True
                if held and c < BUDGET * 0.85: held = False
            if c <= BUDGET: best = max(best, count)
            idx = np.zeros((200, 320), np.uint8)
            for p in range(4): idx |= (np.unpackbits(scr[p].byteswap().view(np.uint8)).reshape(200, 320) << p).astype(np.uint8)
            rgb = P[idx]
            if mode in ('MASK PLANE 4', 'OR 4'): rgb[idx == 0] = np.repeat(rasters[:, None, :], 320, 1)[idx == 0]
            label = '%s %s %d %dMS' % ('16x16' if kind == 'SWARM' else '8x8', mode, count, int(c / 2000))
            tm = text_mask(label); rgb[188:200][tm] = (255, 255, 255)
            rgb = rgb.astype(np.uint8)
            ff.stdin.write(cv2.resize(rgb, (W * 3, H * 3), interpolation=cv2.INTER_NEAREST).tobytes())
            if tt == SEG - 20:
                Image.fromarray(rgb).save(os.path.join(OUT, 'o_%s_%s.png' % (kind.lower(), mode.replace(' ', '').lower())))
        res.append((kind, mode, best)); print(kind, mode, best, flush=True)
    ff.stdin.close(); ff.wait()
if __name__ == '__main__': run()
