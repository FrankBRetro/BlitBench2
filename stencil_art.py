"""The stencil fill's six images (one a cube face), original, made here: 192 x 168 in one shared 16-colour palette
(4 bits a gun: the STE and the Amiga both). Screen-space stencils: each image fixed on the screen over the area the
cube turns in (x 64-255, y 28-195), each face a window cut through to its own image.
  stencil_art.py [outdir]   -> the six images and a contact sheet (PNG, for review), and a cube frame preview
(C) 2026 The Blitter Syndicate"""
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 192, 168
X0, Y0 = 64, 28                      # where the images sit on the screen (x a multiple of 16)
PAL = [0x000, 0xfff, 0x999, 0x444, 0xd23, 0x712, 0xf82, 0xfd3,
       0x3b4, 0x153, 0x39f, 0x126, 0x3ee, 0xa4d, 0x953, 0xdcb]
RGB = np.array([[(c >> 8) * 17, (c >> 4 & 15) * 17, (c & 15) * 17] for c in PAL], float)
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0 - 0.47

def ramp(t, idx):
    """t (0..1, an array) along the palette entries idx, ordered-dithered between neighbours"""
    n = len(idx) - 1
    y, x = np.indices(t.shape)
    v = np.clip(t, 0, 1) * n + BAYER[y % 4, x % 4]
    k = np.clip(np.floor(v + 0.5), 0, n).astype(int)
    return np.array(idx)[k]

def font(size, bold=True):
    for f in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'):
        if os.path.exists(f): return ImageFont.truetype(f, size)
    return ImageFont.load_default()

def text_mask(lines, size, spacing=4):
    im = Image.new('L', (W, H)); d = ImageDraw.Draw(im); f = font(size)
    hs = [d.textbbox((0, 0), t, font=f) for t in lines]
    tot = sum(b[3] - b[1] for b in hs) + spacing * (len(lines) - 1); y = (H - tot) // 2
    for t, b in zip(lines, hs):
        d.text(((W - (b[2] - b[0])) // 2 - b[0], y - b[1]), t, font=f, fill=255); y += b[3] - b[1] + spacing
    return np.array(im) > 127

def logo():
    y, x = np.indices((H, W))
    img = ramp((y / H) * 0.9 + 0.05 * np.sin(x / 9.0), [11, 10, 12, 1])            # navy to cyan, a copper sky
    for k in range(5): img[(y + 3 * k) % 24 == 0] = 11                              # raster lines
    m = text_mask(['THE', 'BLITTER', 'SYNDICATE'], 30, 6)
    sh = np.roll(np.roll(m, 3, 0), 3, 1)
    img[sh & ~m] = 0
    img[m] = ramp((y / H * 1.6) % 1.0, [7, 6, 4, 5])[m]                            # yellow to dark red
    edge = m & ~np.roll(m, 1, 0)
    img[edge] = 1
    return img

def checker():
    y, x = np.indices((H, W))
    cx, cy = W / 2, H / 2
    a = np.arctan2(y - cy, x - cx); r = np.hypot(x - cx, y - cy)
    tw = (np.floor(a / (2 * math.pi) * 12 + r / 14.0).astype(int) + np.floor(r / 14.0).astype(int)) & 1   # a twisted board
    img = np.where(tw, 13, 1)
    img[(r < 18)] = 7
    img[(r >= 18) & (r < 21)] = 0
    return img

def bricks():
    y, x = np.indices((H, W))
    row = y // 14; off = (row & 1) * 16
    bx = (x + off) % 32; by = y % 14
    mortar = (bx < 2) | (by < 2)
    rng = np.random.default_rng(7)
    shade = rng.random((H // 14 + 1, W // 32 + 2))
    t = shade[row, (x + off) // 32] * 0.6 + 0.2 + (by / 14.0) * 0.2 - (bx / 32.0) * 0.1
    img = ramp(t, [6, 4, 5])
    img[mortar] = np.where(rng.random(mortar.sum()) < 0.15, 3, 2)
    return img

def plasma():
    y, x = np.indices((H, W)).astype(float)
    v = (np.sin(x / 13.0) + np.sin(y / 9.0) + np.sin((x + y) / 17.0) + np.sin(np.hypot(x - 120, y - 60) / 8.0)) / 4
    t = (v + 1) / 2
    return ramp((t * 2) % 1.0, [11, 10, 13, 4, 6, 7])

def space():
    y, x = np.indices((H, W))
    img = ramp(0.15 + 0.25 * (y / H), [0, 11, 10])
    rng = np.random.default_rng(3)
    for _ in range(90):
        sx, sy = rng.integers(0, W), rng.integers(0, H); img[sy, sx] = rng.choice([1, 2, 12, 7])
    cx, cy, R = 120, 100, 46
    r = np.hypot(x - cx, y - cy); inside = r < R
    lx, ly = (x - cx + 18) / R, (y - cy + 22) / R                                       # lit from the top left
    light = np.clip(1 - np.hypot(lx, ly) * 0.8, 0, 1)
    bands = (np.sin((y - cy) / 5.0 + np.sin((x - cx) / 17.0)) + 1) / 2
    img[inside] = ramp(light * 0.75 + bands * 0.25, [5, 14, 6, 15])[inside]
    ring = (np.abs(np.hypot((x - cx) / 76.0, (y - cy) / 17.0) - 1) < 0.07) & ~(inside & (y < cy))
    img[ring] = 15
    return img

def circuit():
    img = np.full((H, W), 9)
    y, x = np.indices((H, W))
    img[((x + y) % 6 == 0)] = 9
    rng = np.random.default_rng(11)
    im = Image.fromarray(img.astype(np.uint8)); d = ImageDraw.Draw(im)
    for _ in range(40):                                                                # traces: right angles, 45s
        px, py = int(rng.integers(0, W)), int(rng.integers(0, H)); pts = [(px, py)]
        for _ in range(3):
            if rng.random() < 0.5: px += int(rng.integers(-60, 60))
            else: py += int(rng.integers(-50, 50))
            pts.append((px, py))
        d.line(pts, fill=8, width=2)
        for q in (pts[0], pts[-1]): d.ellipse([q[0] - 3, q[1] - 3, q[0] + 3, q[1] + 3], fill=7)
    for cx, cy, w, h in ((40, 50, 50, 26), (130, 40, 36, 36), (110, 120, 60, 22), (30, 130, 30, 18)):   # the chips
        d.rectangle([cx, cy, cx + w, cy + h], fill=0)
        for k in range(cx + 4, cx + w - 2, 6):
            d.rectangle([k, cy - 4, k + 2, cy - 1], fill=2); d.rectangle([k, cy + h + 1, k + 2, cy + h + 4], fill=2)
        d.rectangle([cx + 2, cy + 2, cx + 6, cy + 6], fill=3)
    return np.array(im).astype(int)

IMAGES = [('logo', logo), ('checker', checker), ('bricks', bricks), ('plasma', plasma), ('space', space), ('circuit', circuit)]

def images():
    return [f() for _, f in IMAGES]

def planes(img):
    """an image as 4 bitplanes: [plane][row][word]"""
    out = np.zeros((4, H, W // 16), np.uint16)
    for p in range(4):
        bits = ((img >> p) & 1).astype(np.uint8)
        out[p] = np.packbits(bits, axis=1).view('>u2')
    return out

def face_id(idx):
    """the cube face (gen_cube.FACES' order) with these corners"""
    import gen_cube
    for k, (_, _, fidx) in enumerate(gen_cube.FACES):
        if set(fidx) == set(idx): return k
    raise ValueError(idx)

def preview_cube(f, imgs):
    """a cube frame as the stencil fill draws it (each face its image), for review"""
    import gen_cube
    from PIL import ImageDraw
    fr = gen_cube.frames()[f]
    scr = np.zeros((200, 320), int)
    for c, idx in fr['faces']:
        m = Image.new('L', (320, 200)); ImageDraw.Draw(m).polygon([tuple(fr['v'][i]) for i in idx], fill=1)
        m = np.array(m).astype(bool)
        full = np.zeros((200, 320), int); full[Y0:Y0 + H, X0:X0 + W] = imgs[face_id(idx)]
        scr[m] = full[m]
    return scr

def to_rgb(a): return RGB[a].astype(np.uint8)

if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/stencil'
    os.makedirs(out, exist_ok=True)
    imgs = images()
    for (name, _), im in zip(IMAGES, imgs):
        Image.fromarray(to_rgb(im)).resize((W * 3, H * 3), Image.NEAREST).save(os.path.join(out, 'face_%s.png' % name))
    sheet = np.zeros((H * 2 + 12, W * 3 + 16), int)
    for k, im in enumerate(imgs):
        r, c = divmod(k, 3); sheet[r * (H + 12):r * (H + 12) + H, c * (W + 8):c * (W + 8) + W] = im
    Image.fromarray(to_rgb(sheet)).resize((sheet.shape[1] * 3, sheet.shape[0] * 3), Image.NEAREST).save(os.path.join(out, 'stencil_faces.png'))
    frames = [preview_cube(f, imgs) for f in (10, 40, 75, 120)]
    strip = np.hstack([fr[20:200, 56:264] for fr in frames])
    Image.fromarray(to_rgb(strip)).resize((strip.shape[1] * 2, strip.shape[0] * 2), Image.NEAREST).save(os.path.join(out, 'stencil_cube.png'))
    print('written to', out)
