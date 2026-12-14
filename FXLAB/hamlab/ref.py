"""HAMLAB: the exact reference - the program's integer algorithm on numpy bitplanes (what the screens and the copper
values must be), and the display: the planes, the copper's per-line colours and scroll -> a picture.
(C) 2026 Francis C Bullen - MIT licence"""
import numpy as np
from hamcfg import *

def aline(x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0; sx = -1 if dx < 0 else 1; sy = -1 if dy < 0 else 1
    adx, ady = abs(dx), abs(dy)
    if adx >= ady: L, S = adx, ady; maj, mnr = (sx, 0), (0, sy)
    else: L, S = ady, adx; maj, mnr = (0, sy), (sx, 0)
    err = 4 * S - 2 * L; x, y = x0, y0; out = []
    for i in range(L + 1):
        out.append((x, y))
        if err >= 0: err += 4 * (S - L); x += mnr[0]; y += mnr[1]
        else: err += 4 * S
        x += maj[0]; y += maj[1]
    return out

XL, XR = 16 * (W0 - 1), 16 * W1 + 15          # the scratch blits' columns: words 4-13

class State:
    def __init__(s, c):
        s.c = c
        s.scr = [np.zeros((c.NP, 200, 320), bool) for _ in range(2)]
        s.SM, s.SO, s.SL, s.SK, s.SR, s.SN = (np.zeros((200, 320), bool) for _ in range(6))
        s.HB = np.zeros((c.NP, 200, 320), bool)
        s.bg = np.zeros((c.NP, 200, 320), bool)
        s.cop = [dict(con1=[0] * 200, col=[[None] * 5 for _ in range(200)]) for _ in range(2)]
        s.TRIV = [tri(i, c.VMAX) for i in range(256)]
        s.G = [gtab(c, j) for j in range(6)]
        s.BG = bgtab(c)

    def put(s, sc, mask, code):
        for p in range(s.c.NP): sc[p][mask] = bool(code >> p & 1)

    def face_mask(s, poly, r0, r1):
        SM = s.SM; SM[r0:r1 + 1, XL:XR + 1] = False
        for i in range(4):
            (xa, ya), (xb, yb) = poly[i], poly[(i + 1) % 4]
            if ya == yb: continue
            if yb < ya: xa, ya, xb, yb = xb, yb, xa, ya
            pts = aline(xa, ya, xb, yb)
            for k in range(1, len(pts)):
                if pts[k][1] != pts[k - 1][1]: SM[pts[k][1], pts[k][0]] ^= True
        for y in range(r0, r1 + 1):                   # the area fill, inclusive, right to left
            carry = False
            for x in range(XR, XL - 1, -1):
                b = SM[y, x]; SM[y, x] = b or carry
                if b: carry = not carry

    def face(s, sc, fc, slot, ft, cop, brows=False):
        c = s.c
        j, x0, x1, y0, y1, poly, dx, dy = fc
        s.face_mask(poly, y0, y1)
        rows = slice(y0, y1 + 1); cols = slice(XL, XR + 1)
        SM, SO, SL = s.SM, s.SO, s.SL
        SM[rows, cols] &= ~SO[rows, cols]
        SO[rows, cols] |= SM[rows, cols]
        sh = np.zeros_like(SM); sh[:, 1:] = SM[:, :-1]; sh[:, XL] = False
        SL[rows, cols] = SM[rows, cols] & ~sh[rows, cols]
        if brows:                                     # the row's first three pixels: its base colour, by modify
            s1 = np.zeros_like(SL); s1[:, 1:] = SL[:, :-1]; s1[:, XL] = False
            s2 = np.zeros_like(SL); s2[:, 2:] = SL[:, :-2]; s2[:, XL:XL + 2] = False
            s.SR[rows, cols] = (SL | (s1 & SM) | (s2 & SM))[rows, cols]
            SM[rows, cols] &= ~s.SR[rows, cols]
        else: SM[rows, cols] &= ~SL[rows, cols]
        f = FACE[j]
        ph = (ft * PHX + (0 if f['up'] else 128)) & 255
        kx = 16384 // max(1, x1 - x0)
        ramp = np.zeros(320, np.int32)
        for x in range(16 * W0, 16 * W1 + 16): ramp[x] = s.TRIV[(((x - x0) * kx >> 7) + ph) & 255]
        wc = slice(16 * W0, 16 * W1 + 16)
        I = np.zeros_like(SM); I[rows, wc] = SM[rows, wc]
        L = np.zeros_like(SM); L[rows, wc] = SL[rows, wc]
        ctl = CTL[f['x']]
        for k in range(c.ND):
            p = c.DPL[k]
            bits = (ramp >> k & 1).astype(bool)
            sc[p][I] = np.broadcast_to(bits, (200, 320))[I]
            sc[p][L] = bool((2 + slot) >> k & 1)
        for p, bit in ((c.C0P, ctl & 1), (c.C1P, ctl >> 1 & 1)):
            sc[p][I] = bool(bit); sc[p][L] = False
        # the copper: the slot's colour on the face's lines (brows: the CPU writes each row's three base pixels)
        ph2 = (ft * PHY) & 255; ky = 16384 // max(1, y1 - y0)
        xv = s.TRIV[ph]; shf = 4 * (2 - f['x'])
        if brows:
            GC = gcomp(c, j)
            for y in range(y0, y1 + 1):
                comp = list(GC[((((y - y0) * ky) >> 7) + ph2) & 255]); comp[f['x']] = xv
                xs = np.nonzero(SL[y, XL:XR + 1])[0]
                if not len(xs): continue
                x = XL + xs[0]
                for i, (ctl, v) in enumerate(((2, comp[0]), (3, comp[1]), (1, comp[2]))):
                    if x + i <= XR and s.SR[y, x + i]:
                        code = c.code(ctl, v)
                        for p in range(c.NP): sc[p][y, x + i] = bool(code >> p & 1)
            return rows
        for y in range(y0, y1 + 1):
            g = s.G[j][((((y - y0) * ky) >> 7) + ph2) & 255]
            if c.aga:
                v8 = xv << 2
                g = (g[0] | (v8 >> 4) << shf, g[1] | (v8 & 15) << shf)
            else: g = g | xv << shf
            cop['col'][y][2 + slot] = g
        return rows

    def nest(s, sc, fc, raw):
        c = s.c
        j, x0, x1, y0, y1, poly, dx, dy = fc
        rr0, rr1 = max(y0, HY + dy), min(y1, HY + HH - 1 + dy)
        if rr0 > rr1: return
        for y in range(rr0, rr1 + 1):
            for x in range(XL, XR + 1):
                k = s.SM[y, x] and s.SN[y - dy, x - dx]
                s.SK[y, x] = k
                if k:
                    for p in (range(c.NP) if raw else c.DPL): sc[p][y, x] = s.HB[p][y - dy, x - dx]

    def halve(s, last):
        c = s.c
        s.SN[HY:HY + HH, HX:HX + HW] = False
        for p in range(c.NP):
            q = last[p][Y0:Y0 + 2 * HH:2, 96:96 + 2 * HW:2]
            s.HB[p][HY:HY + HH, HX:HX + HW] = q
            s.SN[HY:HY + HH, HX:HX + HW] |= q

    def bob_frame(s, ft, b, dropped):
        c = s.c; sc = s.scr[b]
        if ft >= 8 and not s.frozen:
            if dropped:
                if s.nbob > 1: s.nbob -= 1
                s.frozen = True
            elif ft & 15 == 0 and s.nbob < MAXB: s.nbob += 1
        k = (ft >> 1) & 31
        for wx, y in s.rects[b]: sc[:, y:y + BH, wx * 16:wx * 16 + 96] = False
        row = np.unpackbits(np.frombuffer(mark_row(c, s.nbob), np.uint8)).reshape(c.NP, c.PW * 8)[:, c.MARG * 8:]
        for y in range(1, 4): sc[:, y, :] = row.astype(bool)
        m = s.bm[k]; px = s.bpix[k]; W = px.shape[1]
        s.rects[b] = []
        for i in range(s.nbob):
            x, y = bob_pos(ft, i); s.rects[b].append((x >> 4, y))
            for p in range(c.NP):
                bits = (px >> p & 1).astype(bool)
                region = sc[p][y:y + BH, x:x + W]
                region[m[:, :region.shape[1]]] = bits[:, :region.shape[1]][m[:, :region.shape[1]]]

    def render(s, eff, ft, b):
        c = s.c; sc = s.scr[b]; cop = s.cop[b]
        box = (slice(None), slice(Y0, Y1 + 1), slice(16 * W0, 16 * W1 + 16))
        sc[box] = False
        s.SO[Y0:Y1 + 1, XL:XR + 1] = False
        for slot, fc in enumerate(FRAMES[ft & 255]):
            s.face(sc, fc, slot, ft, cop, brows=True)
            s.nest(sc, fc, False)

    def trail_frame(s, ft, b, vbs):
        c = s.c; sc = s.scr[b]; NS = nslots(c)
        if ft < 12:
            s.nbob = 1
            if ft >= 4: s.base = max(s.base, vbs)
        elif not s.frozen:
            if vbs > s.base:
                if s.nbob > 1: s.nbob -= 1
                s.frozen = True
            elif s.nbob < NS: s.nbob += 1
        for st, w, y in s.rects[b]: sc[:, y:y + TCY1 - TCY0 + 1, st * 16:(st + w) * 16] = False
        # the last render halved (its slot: x 96-223 is slot column 16 on)
        pm, pp = s.slots[(ft - 1) % NS]
        s.SN[HY:HY + HH, HX:HX + HW] = False
        for p in range(c.NP):
            q = pp[p][0:2 * HH:2, 16:16 + 2 * HW:2]
            s.HB[p][HY:HY + HH, HX:HX + HW] = q; s.SN[HY:HY + HH, HX:HX + HW] |= q
        s.render(5, ft, b)
        m = np.zeros((TRH, 16 * TRW), bool); pl = np.zeros((c.NP, TRH, 16 * TRW), bool)
        pl[:, :, :144] = sc[:, Y0:Y1 + 1, 80:224]
        SO = s.SO[Y0:Y1 + 1]; stop = np.zeros_like(SO); stop[:, 1:] = SO[:, :-1]
        m[:, :144] = (SO | stop)[:, 80:224]
        s.slots[ft % NS] = (m, pl)
        sc[:, Y0:Y1 + 1, 80:224] = False
        row = np.unpackbits(np.frombuffer(mark_row(c, s.nbob), np.uint8)).reshape(c.NP, c.PW * 8)[:, c.MARG * 8:]
        for y in range(1, 4): sc[:, y, :] = row.astype(bool)
        s.rects[b] = []
        for k in range(s.nbob - 1, -1, -1):
            t = ft - k; m, pl = s.slots[t % NS]; x, y = trail_pos(ft - trsp(c) * k, ft, k)
            s.rects[b].append(trail_rect(x, y))
            for p in range(c.NP):
                for r_ in range(TRH):
                    for j in np.nonzero(m[r_])[0]: sc[p][y + r_, x + j] = pl[p][r_, j]

    def sprite_frame(s, ft, b, vbs):
        c = s.c; sc = s.scr[b]; P2 = sp2(c)
        if ft < P2:                                   # rendering: the live cube, every SSTR-th frame kept
            last = s.scr[1 - b]
            s.SN[HY:HY + HH, HX:HX + HW] = False
            for p in range(c.NP):
                q = last[p][Y0:Y0 + 2 * HH:2, 96:96 + 2 * HW:2]
                s.HB[p][HY:HY + HH, HX:HX + HW] = q; s.SN[HY:HY + HH, HX:HX + HW] |= q
            s.render(6, ft, b)
            i = ft - SWARM
            if i >= 0 and i % sstr(c) == 0:
                W = SWW * 16
                m = np.zeros((SRH, W), bool); pl = np.zeros((c.NP, SRH, W), bool)
                pl[:, :, :128] = sc[:, SR0:SR0 + SRH, 96:224]
                SO = s.SO[SR0:SR0 + SRH]; stop = np.zeros_like(SO); stop[:, 1:] = SO[:, :-1]
                m[:, :128] = (SO | stop)[:, 96:224]
                s.store[i // sstr(c)] = (m, pl)
            n = 0 if ft < SWARM else min(snf(c), (ft - SWARM) // sstr(c) + 1)
        else:                                         # the sprites
            t2 = ft - P2
            if t2 < 12:
                s.nbob = 1
                if t2 >= 4: s.base = max(s.base, vbs)
            elif not s.frozen:
                if vbs > s.base:
                    if s.nbob > 1: s.nbob -= 1
                    s.frozen = True
                elif s.nbob < smaxb(c): s.nbob += 1
            if t2 < 2: sc[:, Y0:Y1 + 1, 80:224] = False
            for st, w, y in s.rects[b]: sc[:, y:y + SRH, st * 16:(st + w) * 16] = False
            s.rects[b] = []
            for k in range(s.nbob - 1, -1, -1):
                m, pl = s.store[pingpong(c, t2 + k * sph(c))]; x, y = sprite_pos(c, t2, k)
                s.rects[b].append(sprite_rect(x, y))
                for p in range(c.NP):
                    for r_ in range(SRH):
                        for j in np.nonzero(m[r_])[0]: sc[p][y + r_, x + j] = pl[p][r_, j]
            n = s.nbob
        row = np.unpackbits(np.frombuffer(mark_row(c, n), np.uint8)).reshape(c.NP, c.PW * 8)[:, c.MARG * 8:]
        for y in range(1, 4): sc[:, y, :] = row.astype(bool)

    def frame(s, eff, ft, b, dropped=False, vbs=0):
        if eff == 5: return s.trail_frame(ft, b, vbs)
        if eff == 6: return s.sprite_frame(ft, b, vbs)
        """effect eff's frame ft drawn into screen b (the other: the one shown)"""
        c = s.c; sc = s.scr[b]; cop = s.cop[b]
        if eff == 5: return s.bob_frame(ft, b, dropped)
        box = (slice(None), slice(Y0, Y1 + 1), slice(16 * W0, 16 * W1 + 16))
        if eff in (1, 2): s.halve(s.scr[1 - b])
        if eff == 4: sc[box] = s.bg[box]
        else: sc[box] = False
        s.SO[Y0:Y1 + 1, XL:XR + 1] = False
        for slot, fc in enumerate(FRAMES[ft & 255]):
            s.face(sc, fc, slot, ft, cop)
            if eff in (1, 2): s.nest(sc, fc, eff == 1)
        if eff == 4:
            SO = s.SO; R = np.zeros_like(SO)
            R[Y0:Y1 + 1, XL + 1:XR + 1] = SO[Y0:Y1 + 1, XL:XR] & ~SO[Y0:Y1 + 1, XL + 1:XR + 1]
            s.SR[Y0:Y1 + 1, XL:XR + 1] = R[Y0:Y1 + 1, XL:XR + 1]
            s.put(sc, R, c.code(0, 1))
            A = AMPT[ft & 127]
            for y in range(200):
                cop['con1'][y] = (A * (128 + SINT[(y * 5 + ft * 8) & 255])) >> 7
                cop['col'][y][1] = s.BG[(((y * 164) >> 8) + ft * 4) & 255]

    def effect_init(s, eff):
        c = s.c
        for b in range(2):
            s.scr[b][:] = False
            s.cop[b]['con1'] = [0] * 200
            s.cop[b]['col'] = [[None] * 5 for _ in range(200)]
        if eff == 4:
            row = bgrow(c)
            for p in range(c.NP): s.bg[p][:, :] = np.array([bool(v >> p & 1) for v in row])[None, :]
            for b in range(2): s.scr[b][:] = s.bg
        if eff in (1, 2): s.HB[:] = False; s.SN[:] = False
        if eff == 5:
            NS = nslots(c)
            s.slots = [(np.zeros((TRH, 16 * TRW), bool), np.zeros((c.NP, TRH, 16 * TRW), bool)) for _ in range(NS)]
            s.nbob = 1; s.frozen = False; s.base = 0; s.rects = [[], []]
        if eff == 6:
            W = SWW * 16
            s.store = [(np.zeros((SRH, W), bool), np.zeros((c.NP, SRH, W), bool)) for _ in range(snf(c))]
            s.nbob = 1; s.frozen = False; s.base = 0; s.rects = [[], []]

# ---- the display
def decode(c, planes, pal_lines, con1=None):
    """planes (NP, 200, 320) bool; pal_lines[y]: the palette (NCOL entries, 8-bit RGB) at line y; con1[y]: the odd
    planes' delay (pixels). HAM6 / HAM8 as the chips do it: each line from COLOR00"""
    pix = np.zeros((200, 320), np.int32)
    for p in range(c.NP):
        pl = planes[p].astype(np.int32)
        if con1 is not None and p % 2 == 0:          # (planes 1, 3, 5, 7: index 0, 2, ...: the odd playfield)
            sh = np.zeros_like(pl)
            for y in range(200):
                d = con1[y]
                if d: sh[y, d:] = pl[y, :-d]
                else: sh[y] = pl[y]
            pl = sh
        pix |= pl << p
    out = np.zeros((200, 320, 3), np.uint8)
    for y in range(200):
        pal = pal_lines[y]; cur = list(pal[0])
        for x in range(320):
            ctl, v = c.split(int(pix[y, x]))
            if ctl == 0: cur = list(pal[v])
            else:
                ch = {1: 2, 2: 0, 3: 1}[ctl]
                cur[ch] = (v << 4 | v) if not c.aga else (v << 2 | (cur[ch] & 3))
            out[y, x] = cur
    return out

def colw(c, w):
    """a copper colour value (HAM6: 12-bit word; AGA: (hi, lo)) -> 8-bit RGB"""
    if not c.aga: return [(w >> 8 & 15) * 17, (w >> 4 & 15) * 17, (w & 15) * 17]
    hi, lo = w
    return [(hi >> 8 & 15) << 4 | lo >> 8 & 15, (hi >> 4 & 15) << 4 | lo >> 4 & 15, (hi & 15) << 4 | lo & 15]
