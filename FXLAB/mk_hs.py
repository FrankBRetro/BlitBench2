"""Makes fx_hs.npz for fx_hsprite.py (the halftone sprites): the background (320 x 192, 8 colours, dithered), its
palette, and the strip's text (labels and digits) - so every machine builds the same program without OpenCV or the
fonts. Run once where cv2 and DejaVu are installed: python3 mk_hs.py.  (C) 2026 Francis C Bullen - MIT licence"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'proto', 'swarm'))
import proto_planes as P
from PIL import Image, ImageDraw, ImageFont

img = P.background_rgb()
idx, pal = P.quant(img, 8)
idx = idx[:192]
F = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf', 9)
def strip(s, w=320):
    im = Image.new('1', (w, 8)); ImageDraw.Draw(im).text((2, -2), s, 1, font=F)
    return np.array(im, np.uint8)
LABELS = []
for ph in ('SWARM 16x16 - BLITTER, HALFTONE', 'SWARM 16x16 - CPU, 32-BIT SHIFT',
           'BULLETS 8x8 - BLITTER, HALFTONE', 'BULLETS 8x8 - CPU, 32-BIT SHIFT',
           'BIG 32x32 - BLITTER, COLUMN BY COLUMN', 'BIG 32x32 - CPU, 32-BIT SHIFT'):
    for b in ('SOLID', 'SEE-THROUGH', 'GLOW', 'SHADOW'):
        LABELS.append(strip('%s: %s' % (ph, b)))
DIG = np.stack([strip(c, 8) for c in '0123456789 *'])          # (' ' and '*': the count still rising / held)
# ---- the masked screen (fx_hsmask): its pictures, palettes, sprite colours, labels
import cv2
full = P.background_rgb()
bg4, pal4 = P.quant(full, 4); bg2, pal2 = P.quant(full, 2); bgF, palF = P.quant(full, 12)
BEE = [P.render_bee(f) for f in range(4)]
alpha = np.stack([a for _, a in BEE]).astype(np.uint8)
def sprite_cols(k):
    px = np.vstack([rgb[a] for rgb, a in BEE]).astype(np.float32)
    _, _, cen = cv2.kmeans(px, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, 0.5), 6, cv2.KMEANS_PP_CENTERS)
    cen = np.clip(np.round(cen / 17), 0, 15) * 17
    cen = cen[np.argsort(cen.sum(1))]                      # (darkest first: the last, the brightest, is the strip's)
    idx = np.zeros((4, 16, 16), np.uint8)
    for f, (rgb, a) in enumerate(BEE):
        idx[f][a] = ((rgb[..., None, :] - cen[None, None]) ** 2).sum(-1).argmin(-1)[a] + 1
    return idx, cen
m2, c2 = sprite_cols(3); m3, c3 = sprite_cols(7)
BEEC = np.array([[255, 204, 34], [51, 34, 17], [170, 204, 255], [255, 255, 255]], float)   # (colours 12-15)
mF = np.zeros((4, 16, 16), np.uint8)
for f, (rgb, a) in enumerate(BEE):
    mF[f][a] = ((rgb[..., None, :] - BEEC[None, None]) ** 2).sum(-1).argmin(-1)[a] + 12
palF = np.vstack([palF, BEEC]).astype(np.uint8)
LAB2 = []
for v in ('MASKED, 2 PLANES (3 COLOURS)', 'MASKED, 3 PLANES (7 COLOURS)', 'FULL MASK, 4 PLANES', 'ONE COLOUR, THE IMAGE ITS MASK'):
    for w in ('BLITTER', 'CPU'): LAB2.append(strip('%s - %s' % (v, w)))
np.savez_compressed(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fx_hs.npz'),
                    bg=idx.astype(np.uint8), pal=pal.astype(np.uint8), labels=np.stack(LABELS), digits=DIG,
                    bg4=bg4[:192].astype(np.uint8), pal4=pal4.astype(np.uint8), bg2=bg2[:192].astype(np.uint8), pal2=pal2.astype(np.uint8),
                    bgF=bgF[:192].astype(np.uint8), palF=palF, alpha=alpha, m2=m2, c2=c2.astype(np.uint8), m3=m3, c3=c3.astype(np.uint8),
                    mF=mF, labels2=np.stack(LAB2))
print('fx_hs.npz:', idx.shape, len(LABELS), 'labels')
