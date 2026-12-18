"""Adds to fx_hs.npz (made by mk_hs.py) what the test runner's screens need, leaving the pictures as they are: the
strips' labels a test, and the 64 x 64 bee (its mask, its colours for each variant). Run after mk_hs.py.
(C) 2026 Francis C Bullen - MIT licence"""
import os, sys, math
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'proto', 'swarm'))
import proto_planes as P
from PIL import Image, ImageDraw, ImageFont
NPZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fx_hs.npz')
Z = dict(np.load(NPZ))
F = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf', 9)
def strip(s, w=320):
    im = Image.new('1', (w, 8)); ImageDraw.Draw(im).text((2, -2), s, 1, font=F)
    return np.array(im, np.uint8)
L1 = ['BULLETS 8x8 - BLITTER, HOG', 'BULLETS 8x8 - BLITTER, SHARED BUS', 'BULLETS 8x8 - CPU, 32-BIT SHIFT',
      'SWARM 16x16 - BLITTER, HOG', 'SWARM 16x16 - CPU, 32-BIT SHIFT', 'BIG 32x32 - BLITTER, COLUMNS', 'BIG 32x32 - CPU, 32-BIT SHIFT']
L2 = []
for sz in ('16x16', '64x64'):
    for v in ('1 PLANE (ONE COLOUR)', '2 PLANES', '3 PLANES', '4 PLANES (FULL)'):
        for w in ('BLITTER', 'CPU'): L2.append('MASKED %s %s - %s' % (sz, v, w))
Z['lab1'] = np.stack([strip(s) for s in L1]); Z['lab2'] = np.stack([strip(s) for s in L2])
L1A = ['BULLETS 8x8 - BLITTER, NASTY', 'BULLETS 8x8 - BLITTER, NICE (CPU SHARES)', 'BULLETS 8x8 - CPU, 32-BIT SHIFT',
       'SWARM 16x16 - BLITTER (A+C+D)', 'SWARM 16x16 - CPU, 32-BIT SHIFT', 'BIG 32x32 - BLITTER (A+C+D)', 'BIG 32x32 - CPU, 32-BIT SHIFT']
Z['lab1a'] = np.stack([strip(s) for s in L1A])                # (the A500's: HSAMI)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hsami'))
import hs_ami as HA                                            # (its tests' labels, the copper-driven ones too)
Z['lab1h'] = np.stack([strip(s) for s in HA.LAB1]); Z['lab2h'] = np.stack([strip(s) for s in HA.LAB2])
def bee64():
    y, x = np.mgrid[0:64, 0:64].astype(float) / 4 + 0.125
    rgb = np.zeros((64, 64, 3)); a = np.zeros((64, 64), bool)
    ang = 0.6
    for sgn in (-1, 1):
        cx, cy = 8 + sgn * 4.6 * math.cos(ang), 7.5 - 3.8 * math.sin(ang)
        w = ((x - cx) / 3.4) ** 2 + ((y - cy) / 2.3) ** 2
        m = w < 1
        rgb[m] = (170, 210, 255); rgb[m & (np.abs(w - 0.5) < 0.06)] = (255, 255, 255); a |= m
    m = ((x - 8) / 2.8) ** 2 + ((y - 9.5) / 5.3) ** 2 < 1
    sh = np.clip(1.15 - (x - 6.5) / 6, 0.35, 1.1)[..., None]
    body = np.array([255, 200, 40]) * sh
    stripe = (np.abs((y - 9.5) % 3.4 - 1.7) < 0.75) & (y > 7)
    body = np.where(stripe[..., None], np.array([40, 30, 20]) * sh, body)
    rgb[m] = body[m]; a |= m
    m = np.hypot(x - 8, y - 3.6) < 2.4
    rgb[m] = (np.array([70, 50, 30]) * sh)[m]; a |= m
    m = np.hypot(x - 7.0, y - 3.0) < 0.6; rgb[m] = (240, 240, 240)
    return rgb, a
rgb, a = bee64()
def nearest(cols, base):
    idx = np.zeros((64, 64), np.uint8)
    idx[a] = ((rgb[..., None, :] - np.array(cols, float)[None, None]) ** 2).sum(-1).argmin(-1)[a] + base
    return idx
Z['a64'] = a.astype(np.uint8)
Z['g2'] = nearest(Z['c2'], 1); Z['g3'] = nearest(Z['c3'], 1); Z['gF'] = nearest(Z['palF'][12:16], 12)
np.savez_compressed(NPZ, **Z)
Image.fromarray((Z['palF'][Z['gF']] * a[..., None]).astype(np.uint8)).resize((256, 256), Image.NEAREST).save('/tmp/bee64.png')
print('fx_hs.npz: + lab1 %d, lab2 %d, the 64 x 64 bee' % (len(L1), len(L2)))
