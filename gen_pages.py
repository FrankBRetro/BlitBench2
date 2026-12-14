"""The report's pages: before each configuration (the synced pass), a page of text for 5 seconds saying what it
draws and how - 10 lines of 40 characters (gen_shade.show_page writes them). (C) 2026 Francis C Bullen"""
import gen_shade

VIEW = {
    'Lines': ['Lines that move every frame: the', 'oldest erased (drawn again in colour', '0), the newest drawn, light to dark.'],
    'Cube': ['A cube turning: its corners and faces', 'worked out in advance, drawn live -', 'the box cleared, the faces filled,', 'the edges outlined.'],
    'Torus': ['A 12 x 8 torus (96 quads): about 45', 'faces visible, drawn far to near,', 'the near over the far.'],
    'Road': ['A camera after a car round a figure', 'of eight: about 110 polygons a frame,', 'the sky and grass, then far to near.'],
    'Fill': ['One rectangle, x 3-316, rows 22-199,', 'a new colour every frame: its edges', 'inside a word (a fringe), the middle', 'words whole.'],
}
VIEW['Big cube'] = ['The cube near full screen (176 rows):', 'the same drawing, more pixels.']
VIEW['Big torus'] = ['The torus near full screen: the same', 'drawing, more pixels.']
FILL = [
    ['Fill: span by the CPU - each face\'s', 'edges into left / right tables, the', 'end words masked, the middle written.'],
    ['Fill: span by the blitter - a blit a', 'row, the 4 planes as 4 rows (the', 'halftone line picks each plane\'s word).'],
    ['Fill: XOR by the CPU - the edges', 'toggled a pixel a column, each row', 'XORed into the next.'],
    ['Fill: XOR by the blitter - the edges,', 'then one blit down the box (S XOR D:', 'each row reads the one above).'],
    ['Fill: stencil by the CPU - each face', 'a window onto its own 16-colour', 'image, copied under the end masks.'],
    ['Fill: stencil by the blitter - each', 'face a window onto its own image, a', 'blit a span (HOP source).'],
    ['Fill: pattern by the CPU - the face\'s', 'colour through a 16 x 16 pattern', 'fixed to the screen.'],
    ['Fill: pattern by the blitter - the', 'row\'s 4 plane words in the halftone', 'RAM, a blit a span (nothing read).'],
    ['Fill: block - the whole rectangle in', 'one blit a plane: only the masked', 'end words read.'],
    ['Fill: block pattern - a blit a plane,', 'the halftone RAM the pattern.'],
]
METH = {'CPU': ['Lines: the CPU - Bresenham, a routine', 'for each colour and direction.'],
        'Blitter': ['Lines: the blitter - precomputed', 'column patterns, a blit a block.'],
        'Smudge': ['Lines: smudge - steep lines with one', 'source word a row (the halftone', 'index from the skewed source).']}
IMG = [['Flip by the CPU: 192 x 168 reversed', 'left to right with byte tables.'],
       ['Flip by smudge: a nibble a pass, its', '4 pixels reversed by the halftone', 'RAM as a table: 4 passes a plane.'],
       ['Zoom 2x by the CPU: 96 x 84 doubled', 'both ways with byte tables.'],
       ['Zoom 2x by smudge: 2 nibbles to each', 'byte, 8 passes a plane.'],
       ['Rotate 90 by the CPU: 128 x 128, the', 'bits shifted through registers.'],
       ['Rotate 90 by smudge: one bit a word a', 'pass, 256 passes a plane.'],
       ['Shrink 1/2 by the CPU: every other', 'pixel, byte tables.'],
       ['Shrink 1/2 by smudge: 2 pixels of a', 'nibble a pass, 8 passes a plane.'],
       ['Light by the CPU: a 192 x 128 pool of', 'dithered light, a level a word.'],
       ['Light by smudge: the level map the', 'source, the dither in the halftone', 'RAM: 16 blits.']]

def page(i, c, nc):
    v = c['view']
    title = '%d/%d %s' % (i + 1, nc, v.upper())
    if v == 'Lines': title += ', %d LINES, %s' % (c['n'], c['a'].upper())
    elif v.startswith('Shaded'):
        k = (c['fill'] - 10) // 2
        title = '%d/%d %s: %s' % (i + 1, nc, v.split()[1].upper(), c['a'].replace('Shading, ', '').replace(', by ', ' BY ').upper())
    else: title += ': ' + c['a'].upper()
    base = v.replace(' live', '')
    if v.startswith('Effects'):
        import gen_fx
        k = c['fill'] % gen_fx.NBF; ras = c['fill'] >= gen_fx.NBF
        title = '%d/%d %s' % (i + 1, nc, gen_fx.title(k, ras))
        body = gen_fx.page_body(k, ras)
    elif v.startswith('Shaded'):
        k = (c['fill'] - 10) // 2; f = c['fill']
        body = gen_shade.LOOKTXT[k][:5] + [gen_shade.METHTXT[(f & 1) and (2 if gen_shade.LOOKS[k] in ('1y', 'cy', 'ry') else 1)]]
        if c.get('tuned'):
            body = gen_shade.LOOKTXT[k][:3] + ['CPU / blitter hybrid: the CPU sets a', 'row up from tables, the blitter draws', 'it by smudge, stepping through a table', 'of levels (SRC_XINC = the slope).']
    elif v == 'Image': body = IMG[c['fill']]
    elif v == 'Lines': body = VIEW['Lines'] + METH[c['a']]
    else:
        body = list(VIEW.get(base, []))
        if c.get('live'): body = ['The %s, each frame worked out' % base.lower(), 'live by the 68000 (rotation,', 'projection, the visible faces).']
        body += FILL[c['fill']]
        if 'ube' in v: body += ['Edges: ' + {'CPU': 'the CPU', 'Blitter': 'the blitter', 'Smudge': 'smudge'}[c['b']] + '.']
    if len(title) > 40:                                    # (too long with its number: the number on the line below)
        n, _, t = title.partition(' ')
        lines = [t, n] + [l for l in body if l is not None]
    else: lines = [title, ''] + [l for l in body if l is not None]
    assert len(lines) <= 10 and all(len(l) <= 40 for l in lines), lines   # (nothing clipped: 10 lines of 40)
    return [l.ljust(40) for l in lines + [''] * (10 - len(lines))]

def pages_data(a, CFG):
    a('\t.even')
    a('benchpg:')
    for i, c in enumerate(CFG):
        for l in page(i, c, len(CFG)): a('\tdc.b\t"%s"' % l.replace('"', "'"))
