# FXLAB

An Atari STE rolling demo of blitter tricks. Each effect starts with a page saying how it is done, then runs
for 12 seconds; then the next, round again. **Space**: the next effect. **Esc**: quit.

Runs on an STE (or a Mega STE) with 2 MB (it needs about 1.1 MB). `./run.sh` starts it in Hatari; `./run.sh build` rebuilds
`FXLAB.PRG` first (python3 with numpy and Pillow, and rmac).

| # | Effect | The trick |
|---|--------|-----------|
| 1 | The halftone RAM, 16 x 16 | One blit a plane: the line counter tiles 16 halftone words down the screen; CTRL's start line scrolls them, the CPU rewrites (rotates) the RAM every frame |
| 2 | Smudge spheres | Smudge: each source word's low nibble picks the halftone word. The source is a dome table read with SRC_XINC set by the row's width; ENDMASK1/3 round the edge to the pixel; 4 planes mixed like coloured light |
| 3 | Skew scroller, HOP 3 | One-plane text scrolled a pixel at a time by SKEW and FXSR; one plane ANDed with a halftone gradient (HOP 3), one plain, one a shadow |
| 4 | Skew wobble | A skew a row; the 4 planes are the 4 lines of one blit (SRC_YINC / DST_YINC step to the next plane) |
| 5 | Negative increments | A kaleidoscope: negative SRC_YINC flips it exactly; the mirror reads a mirrored copy (the blitter turns words round, not bits) |
| 6 | A 256-level dissolve | The halftone RAM a 16 x 16 Bayer matrix cut at a level: A AND mask (HOP 3, OP 3), then B AND NOT mask ORed on (OP 7) |
| 7 | End-mask wipes | A blit a row, ENDMASK1/3 cut to the pixel: a wave, a circle, a zigzag, a diamond |
| 8 | XOR moire | Windows on a ring bitmap, skewed to any pixel, copied (OP 3) then XORed (OP 6) |
| 9 | ENDMASK2 between bus turns | Experimental: a non-HOG fill; BSET #7 on CTRL restarts the blitter after each CPU turn, and each turn writes the next ENDMASK2 |
| 10 | The halftone between bus turns | Experimental: the same, each turn rewriting the next halftone word |
| 11 | Hybrid: a Gouraud cube | The CPU walks each face's edges and works out each row's start and light slope; the blitter fills the row in smudge mode stepping through a level table by SRC_XINC, all 4 planes as its 4 lines (SRC_YINC jumps to tables of 0s or 15s for the colour's planes), FXSR going left. A point light; a raster sky (Timer B) |
| 12 | Torus, a raster sea, reflection | The same fill, a smooth torus with a glint, faces far to near; the sea a blit a row reading the picture upwards with a skew a row for ripples; rasters for sky and sea, the palette swapped at the horizon |
| 13 | A ball, a glint, a shadow | A bouncing sphere; its shadow in plane 3 a blit a row (end masks, a checker halftone); the ball's colour tables clear plane 3, so it hides its shadow for nothing; rasters |
| 14 | Fake parallax | Every layer a strip of one 16 x 16 halftone pattern, its words rotated by the CPU before each blit (a speed a layer); planes as depths; below the horizon the same strips upside down - drawn downwards with the pattern's words reversed so the line counter still counts up; a darker palette and the sky mirrored for the lake |
| 15 | Y distorter, 4 pixels a column | One blit a 4-pixel column: ENDMASK1, SKEW and FXSR; HOP 3 for a gradient. Half way the rows swing in x too: the columns go into plane 1, then a blit a row copies each to plane 0 skewed by its own sum of sines (right: FXSR from the word before, ENDMASK1; left: ENDMASK3) |
| 16 | Glenz: transparent, shaded | The CPU XORs one pixel a column per edge (each edge's start and slope worked out beforehand); one blit a plane whose source is the row above its destination XORs down the screen, reading what it has just written - so it fills between the edges. Front faces' light in planes 2-3, back faces' in 0-1, the palette mixing them |
| 17 | Shade bobs that intersect | Four soft dithered discs, one a plane, each one blit with a zero margin wide enough for two frames' motion (it clears where it was); the palette adds them up; HOP 3 with a turning halftone |
| 18 | Fire: blitter arithmetic | 16 levels as 4 one-plane bitmaps; 51 blits a frame of full adders (XOR, AND, OR) and a borrow chain, the neighbours skewed sources; halving is free; the cooling where a scrolling halftone says |
| 19 | Fire from a wireframe | The same fire with no fuel at the bottom: a turning cube's smudge lines (precalculated) ORed into the top bit plane each frame, the cooling stronger: flames off every edge (in the raster pass: blue water, cooled much harder) |
| 20 | Roto-zoomer from skewed stripes | No chunky pixels: each row of each stripe family is one blit of a pre-drawn stripe row, skewed and offset; the palette XORs the families into squares; planes 2-3 the same squares moved down and right: a shadow |
| 21 | A picture scattered | 4 sets of pixels (Bayer dots, columns, rows: the halftone), each copied from along its own sine path (HOP 3) |
| 22 | Wireframe: smudge lines | LINES's smudge lines, 1-3 pixels wide by depth (wide steep lines drawn side by side: a smudge block can't reach into the next word, so a brush in the halftone thinned at word edges), then plane trails (a plane cleared and drawn a frame, the palette turned), then depth colours again with the palette fading from hue to hue |
| 23 | Wireframes: more shapes | Turned in real time (a 1024-step sine table, the matrix and vertices by the CPU): a torus knot turning about one axis and drifting, rings round a sphere and a spiked ball drawn three times side by side (rails 2 pixels apart), all turning quickly, cleared each frame and drawn in depth colours |
| 24 | Hall of mirrors | Each face shows the last frame at half size (the CPU halves it, 2 x 2 ORed, through a 64 KB look-up), centred on the face: a cube in a cube. Each face row: its colour, cleared under plane 3 (every drawn pixel's mask), the half frame ORed in - the 4 planes the 4 lines of each blit |
| 25 | Hall of mirrors, see-through | Every face, no fill: the half frame's planes 1-3 ORed into planes 0-2 (each generation's colour index halved, fading inwards) |
| 26 | Hall of mirrors, halftone | Filled, the half frame let through a 4 x 4 Bayer halftone (HOP 3) as dense as the face's light; the halftone's rows repeated 4 times for the 4 planes (and the line counter counting down when DST_YINC is negative) |
| 27 | Hall of mirrors, inside out | The back faces instead: the inside of the cube |
| 28 | Hall of mirrors, three rails | See-through, the edges drawn three times side by side, their colour stepping, the palette's hue turning |
| 29 | Hall of mirrors: a torus | See-through, 32 faces, each its own window onto the last frame, drawn far to near (sorted beforehand) |
| 30 | Hall of mirrors: a frustum | Filled: a square trapezoid prism, the big and small faces showing the same last frame |
| 31 | Hall of mirrors, XOR | Each face its colour, the half frame XORed on (OP 6) |
| 32 | Hall of mirrors, NOT source | The stencil plain (OP 3) on every other face, NOT source (OP 12) on the rest |
| 33 | Wireframe shade bobs | Each frame's lines (precalculated blit lists: 1-2 words a blit) into a work plane (plane 3), ADDED into 3 planes by blitter carry chains (plane ^= carry; carry = ~plane & carry); the frame 7 ago (per screen) SUBTRACTED from its ring slot (borrow = plane & borrow): a trail that never saturates. Objects turning in place, the flame's hue turning; then 3 shade-bob discs in plane 3 as lights |
| 34 | Finale: all together | Three smudge spheres, the skew scroller in plane 3, raster bars rebuilt every frame |

The whole list runs twice: first without rasters, then again with the palette as a scrolling
layer: every 2 lines Timer B sets colours 1-15 from a table (the effect's palette through one of 4 tint layers,
each colour its own line of the layer, built while its page shows); the background (colour 0) is left alone except
for the parallax's sky and the finale's bars. The skew wobble, the end-mask wipes and the dissolve sit the raster
pass out. Between effects the screen turns away in 32 x 32 tiles - Floyd's rotation by recursive subdivision (Pike,
Guibas and Ingalls, SIGGRAPH '84 notes), a Bayer halftone dissolve ANDed over each step so the screen is wiped by the
end; the text pages fade in and out. Timer B fires a line early: its handler halts the blitter (BUSY cleared and put back, as Blood Money's panel
split), then waits on Timer B's own count for the next line end, so the colours change in the border, steady
whatever the blitter delayed the interrupt by; no blit runs in HOG mode.

Effects 9 and 10 depend on how the blitter and the CPU share the bus: real STEs and emulators may draw them
differently. The raster effects (11-16) start their blits without HOG and restart them at once each time the
blitter gives the bus back (BSET #7 on CTRL), so Timer B gets in between; no blitter in any interrupt.
The dissolve eases in and out, the wipes accelerate.

Pictures, patterns and text are all drawn by the build scripts (`fx_data.py`), so nothing in it is copied.

## Files

- `gen_demo.py` - the framework (screens, keys, pages) and the build: writes `fxlab.s`
- `fx_list.py`, `fx_more.py`, `fx_mesh.py` (the 3D engine and its effects), `fx_para.py`, `fx_ydist.py`,
  `fx_glenz.py`, `fx_bobs.py`, `fx_fire.py`, `fx_roto.py`, `fx_scatter.py`, `fx_wire.py`, `fx_wbob.py`, `fx_fin.py` - the effects
- `proto/` - Python prototypes of effects (GIFs), before they are built
- `fx_data.py` - patterns, palettes, pictures, the text bitmap
- `emu/` - tests in LINES's 68000 + blitter model (`../LINES/emu`): `run_demo.py PRG k out frames...`
  screenshots effect k; `preview.py k out frames...` the same with its rasters applied; `chkmesh.py`, `chkglz.py`, `chkfire.py`, `chkroto.py`, `chkwire.py`,
  `chktr.py` check effects against their Python models; `smoke.py` runs every effect in both passes; `perf.py`, `perf2.py` count instructions (and blitter words) a frame. The model doesn't time the blitter or share the bus, so effects 9 and 10 can't be seen there.

## License

MIT - (C) 2026 Francis C Bullen. See LICENSE.
