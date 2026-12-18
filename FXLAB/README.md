# FXLAB

An Atari STE rolling demo of blitter tricks. Each effect starts with a page saying how it is done, then runs
for 12 seconds (the two Halftone sprites screens until their tests are done; Poorallax: Dull Playfield until Space); then the next, round again. **Space**: the next effect. **Esc**: quit.

Runs on an STE (or a Mega STE) with 2 MB (it needs about 1.6 MB). `./run.sh` starts it in Hatari; `./run.sh build` rebuilds
`FXLAB.PRG` first (python3 with numpy and Pillow, and rmac).

| # | Effect | The trick |
|---|--------|-----------|
| 1 | Halftone sprites, masked | Bees over a picture, 1 to 4 planes, 16 x 16 then 64 x 64, each the blitter then the CPU - a test each: the count rises (a strand of 8, or of 2 for 64 x 64, a level; past a list's end, whole lists of other frames of the loop too) and each level is timed (the most VBLs of 3 frames); for each of 1-5 VBLs the most sprites that fit is recorded, and the test ends past 5. Then a page of the results, written to FXHS2.TXT beside the program too, and on to the next effect. 1 plane: one colour (12, %1100), the image its own mask - planes 0-1 AND NOT it, 2-3 OR it - over a 12-colour picture; 2 planes: 3 colours over a 4-colour picture; 3 planes: 7 over 2; 4 planes: the full mask, the bee in 4 of a shared 16 colours. The blitter: a halftone load a bucket (frame, offset), the rows rotated by the offset; the mask a blit a column n planes wide (DST_XINC 2, all three end masks the column's, OP 4), then a load a plane and a blit a sprite (OP 7); 64 x 64 as 16 tiles of 16 x 16, all the masks first. The CPU: a 32-bit shifter (16 x 16: ROR.L / ROL.L a row; 64 x 64: a row's halves as longs, LSR.L and LSL.W). Last frame's boxes cleared (OP 0) or, over the 16-colour picture, restored from a clean copy (HOP 2 OP 3), by the blitter in the CPU's tests too |
| 2 | Halftone sprites: swarm, bullets | One-plane sprites (plane 3) over an 8-colour picture, colours 8-15 cycling solid, see-through, glow, shadow (the same blits: a blend costs nothing). Tests, run as in 1, results in FXHS1.TXT: 8 x 8 bullets (three spiral emitters, ring bursts) - the blitter in HOG mode, the blitter in the shared bus mode (no HOG, restarted each time it gives the bus back), the CPU; 16 x 16 wasps on Lissajous waves (32 strands of 16, repeating every 32 frames), the blitter, the CPU; 32 x 32 wasps, the blitter column by column (4 tiles of 16 x 16: the halftone RAM holds 16 lines of a word), the CPU. The blitter's way: the sprite's rows in the halftone RAM rotated right by its pixel offset, one blit (HOP 1 halftone, OP 7 OR, X COUNT 2) with EM1 = $ffff >> offset (the left word) and EM3 = NOT EM1 (the right): no source read, no skew, nothing pre-shifted; sorted by (frame, offset), a halftone load a bucket, then DST, Y COUNT and CTRL a sprite. The CPU: ROR.L (offset 0-8) or ROL.L by 16 - offset, both words ORed (a bullet at 0-8: LSR.W, one word). Plane 3 cleared each frame by one blit |
| 3 | Poorallax: Dull Playfield | Held until Space, round every 18 s. Seven layers rise into view, drawn back to front in their own colours, each covering the ones behind (no plane tricks); each layer's 16 x 16 texture loaded into the halftone RAM by one blit, turned by its scroll on the way in (SRC_XINC 0 with FXSR: each word read twice, the skew rotating it); edge rows a blit a plane through a scrolled 640-pixel silhouette, solid rows from the halftone alone. A moon rises from behind the far peaks (a 24-pixel disc with dithered craters, one skewed blit; drawn after them, cleared through their silhouette), see-through clouds drift (one blit, the dither baked in), and from 4 s two birds flap between the hills and the far forest (one fixed 16 x 8 sprite routine: skew, FXSR, a blit a plane; clipped at the borders). Then, one by one: textures varied along a layer by SMUDGE (a scrolled map's word picks the texture row for each 16 pixels); a see-through mist (plane 1 set through mask AND a checker in the halftone: a tint of what's behind); a lake below the horizon, the rows above reflected with a ripple, a blit a run of rows, every other row the dark water. Then all of it, the layers bouncing. A 288-pixel view (a 16-pixel border each side); the vertical scroller copied into the left border. 50 frames a second all through, in Hatari: only what changes is drawn - a still layer's solid rows just their textured plane; the sky's 4 planes cleared only where something drew over 2 frames ago; edge rows over the next layer back as copies or nothing in place of read-modify-write; the lake's dark rows cleared only as it comes on. Its blits run in HOG mode while the rasters are off (shared in the raster pass, where with the per-line tint it won't keep 50). In the model 11-15 ms a frame; Hatari runs it about 1.27 times slower (each blitter word nearer 5 cycles than 4, the CPU's own cycles) |
| 4 | Blend modes, blitter arithmetic | Two 16-level pictures as 4 one-plane bitmaps each (fixed rings; a plasma whose window drifts over them, copied with FXSR and SKEW), blended each frame a whole plane a blit, in five modes 2.4 s each: XOR, OR, AND (the blitter's draw modes), AVERAGE (full adders - XOR, AND, OR blits - the halving free) and ADD (the adders, the carry out ORed into every bit: saturated); 8 to 35 blits a frame, 128 x 80 shown each row twice: 25 frames a second |
| 5 | Span fills, five ways, timed | A flat-lit torus (spans of 1-2 words), then a big cube (up to 12), each filled five ways, a frame each in turn so every way draws the same poses; each way's average ms a frame for each object at the top. TAB - a blit a row, the colour read from a table (SRC_XINC 0: a read and a write a word), registers set span by span; HT - the colour in the halftone RAM once a face (no source reads; the line counter steps a plane a line, down when DST_YINC is negative); LIST - HT with each face's spans a list of register blocks fed in by MOVEM.L; CPU - no blitter, MOVE.L for the middle groups and masks at the ends; FAST - HT with the end masks, DST_YINC and X COUNT from tables and only the registers that change written |
| 6 | The halftone RAM, 16 x 16 | One blit a plane: the line counter tiles 16 halftone words down the screen; CTRL's start line scrolls them, the CPU rewrites (rotates) the RAM every frame |
| 7 | Smudge spheres | Smudge: each source word's low nibble picks the halftone word. The source is a dome table read with SRC_XINC set by the row's width; ENDMASK1/3 round the edge to the pixel; 4 planes mixed like coloured light |
| 8 | Skew scroller, HOP 3 | One-plane text scrolled a pixel at a time by SKEW and FXSR; one plane ANDed with a halftone gradient (HOP 3), one plain, one a shadow |
| 9 | Skew wobble | A skew a row; the 4 planes are the 4 lines of one blit (SRC_YINC / DST_YINC step to the next plane) |
| 10 | Negative increments | A kaleidoscope: negative SRC_YINC flips it exactly; the mirror reads a mirrored copy (the blitter turns words round, not bits) |
| 11 | A 256-level dissolve | The halftone RAM a 16 x 16 Bayer matrix cut at a level: A AND mask (HOP 3, OP 3), then B AND NOT mask ORed on (OP 7) |
| 12 | End-mask wipes | A blit a row, ENDMASK1/3 cut to the pixel: a wave, a circle, a zigzag, a diamond |
| 13 | XOR moire | Windows on a ring bitmap, skewed to any pixel, copied (OP 3) then XORed (OP 6) |
| 14 | ENDMASK2 between bus turns | Experimental: a non-HOG fill; BSET #7 on CTRL restarts the blitter after each CPU turn, and each turn writes the next ENDMASK2 |
| 15 | The halftone between bus turns | Experimental: the same, each turn rewriting the next halftone word |
| 16 | Hybrid: a Gouraud cube | The CPU walks each face's edges and works out each row's start and light slope; the blitter fills the row in smudge mode stepping through a level table by SRC_XINC, all 4 planes as its 4 lines (SRC_YINC jumps to tables of 0s or 15s for the colour's planes), FXSR going left. A point light; a raster sky (Timer B) |
| 17 | Torus, a raster sea, reflection | The same fill, a smooth torus with a glint, faces far to near; the sea a blit a row reading the picture upwards with a skew a row for ripples; rasters for sky and sea, the palette swapped at the horizon |
| 18 | A ball, a glint, a shadow | A bouncing sphere; its shadow in plane 3 a blit a row (end masks, a checker halftone); the ball's colour tables clear plane 3, so it hides its shadow for nothing; rasters |
| 19 | Fake parallax | Every layer a strip of one 16 x 16 halftone pattern, its words rotated by the CPU before each blit (a speed a layer); planes as depths; below the horizon the same strips upside down - drawn downwards with the pattern's words reversed so the line counter still counts up; a darker palette and the sky mirrored for the lake |
| 20 | Y distorter, 4 pixels a column | One blit a 4-pixel column: ENDMASK1, SKEW and FXSR; HOP 3 for a gradient. Half way the rows swing in x too: the columns go into plane 1, then a blit a row copies each to plane 0 skewed by its own sum of sines (right: FXSR from the word before, ENDMASK1; left: ENDMASK3) |
| 21 | Glenz: transparent, shaded | The CPU XORs one pixel a column per edge (each edge's start and slope worked out beforehand); one blit a plane whose source is the row above its destination XORs down the screen, reading what it has just written - so it fills between the edges. Front faces' light in planes 2-3, back faces' in 0-1, the palette mixing them |
| 22 | Shade bobs that intersect | Four soft dithered discs, one a plane, each one blit with a zero margin wide enough for two frames' motion (it clears where it was); the palette adds them up; HOP 3 with a turning halftone |
| 23 | Fire: blitter arithmetic | 16 levels as 4 one-plane bitmaps; 51 blits a frame of full adders (XOR, AND, OR) and a borrow chain, the neighbours skewed sources; halving is free; the cooling where a scrolling halftone says |
| 24 | Fire from a wireframe | The same fire with no fuel at the bottom: a turning cube's smudge lines (precalculated) ORed into the top bit plane each frame, the cooling stronger: flames off every edge |
| 25 | Roto-zoomer from skewed stripes | No chunky pixels: each row of each stripe family is one blit of a pre-drawn stripe row, skewed and offset; the palette XORs the families into squares; planes 2-3 the same squares moved down and right: a shadow |
| 26 | A picture scattered | 4 sets of pixels (Bayer dots, columns, rows: the halftone), each copied from along its own sine path (HOP 3) |
| 27 | Wireframe: smudge lines | LINES's smudge lines, 1-3 pixels wide by depth (wide steep lines drawn side by side: a smudge block can't reach into the next word, so a brush in the halftone thinned at word edges), then plane trails (a plane cleared and drawn a frame, the palette turned), then depth colours again with the palette fading from hue to hue |
| 28 | Wireframes: more shapes | Turned in real time (a 1024-step sine table, the matrix and vertices by the CPU): a torus knot turning about one axis and drifting, rings round a sphere and a spiked ball drawn three times side by side (rails 2 pixels apart), all turning quickly, cleared each frame and drawn in depth colours |
| 29 | Hall of mirrors | Each face shows the last frame at half size (the CPU halves it, 2 x 2 ORed, through a 64 KB look-up), centred on the face: a cube in a cube. Each face row: its colour, cleared under plane 3 (every drawn pixel's mask), the half frame ORed in - the 4 planes the 4 lines of each blit |
| 30 | Hall of mirrors, see-through | Every face, no fill: the half frame's planes 1-3 ORed into planes 0-2 (each generation's colour index halved, fading inwards) |
| 31 | Hall of mirrors, halftone | Filled, the half frame let through a 4 x 4 Bayer halftone (HOP 3) as dense as the face's light; the halftone's rows repeated 4 times for the 4 planes (and the line counter counting down when DST_YINC is negative) |
| 32 | Hall of mirrors, inside out | The back faces instead: the inside of the cube |
| 33 | Hall of mirrors, three rails | See-through, the edges drawn three times side by side, their colour stepping, the palette's hue turning |
| 34 | Hall of mirrors: a torus | See-through, 32 faces, each its own window onto the last frame, drawn far to near (sorted beforehand) |
| 35 | Hall of mirrors: a frustum | Filled: a square trapezoid prism, the big and small faces showing the same last frame |
| 36 | Hall of mirrors, XOR | Each face its colour, the half frame XORed on (OP 6) |
| 37 | Hall of mirrors, NOT source | The stencil plain (OP 3) on every other face, NOT source (OP 12) on the rest |
| 38 | Wireframe shade bobs | Each frame's lines (precalculated blit lists: 1-2 words a blit) into a work plane (plane 3), ADDED into 3 planes by blitter carry chains (plane ^= carry; carry = ~plane & carry); the frame 7 ago (per screen) SUBTRACTED from its ring slot (borrow = plane & borrow): a trail that never saturates. Objects turning in place, the flame's hue turning; then 3 shade-bob discs in plane 3 as lights |
| 39 | Finale: all together | Three smudge spheres, the skew scroller in plane 3, raster bars rebuilt every frame |

The whole list runs twice: first without rasters, then again with the palette as a scrolling
layer: every 2 lines Timer B sets colours 1-15 from a table (the effect's palette through one of 4 tint layers,
each colour its own line of the layer, built while its page shows); the background (colour 0) is left alone except
for the parallax's sky and the finale's bars. The skew wobble, the end-mask wipes, the dissolve and the two fires sit
the raster pass out. Between effects the screen turns away in 32 x 32 tiles - Floyd's rotation by recursive subdivision (Pike,
Guibas and Ingalls, SIGGRAPH '84 notes), a Bayer halftone dissolve ANDed over each step so the screen is wiped by the
end; the text pages fade in and out. Timer B fires a line early: its handler halts the blitter (BUSY cleared and put back, as Blood Money's panel
split), then waits on Timer B's own count for the next line end, so the colours change in the border, steady
whatever the blitter delayed the interrupt by; no blit runs in HOG mode.

Effects 12 and 13 depend on how the blitter and the CPU share the bus: real STEs and emulators may draw them
differently. The raster effects (12-17) start their blits without HOG and restart them at once each time the
blitter gives the bus back (BSET #7 on CTRL), so Timer B gets in between; no blitter in any interrupt.
While FXLAB runs, TOS's VBL and 200 Hz Timer C handlers are left out (they took a millisecond or two a frame): FXLAB's own
keep just _vbclock, _frclock and _hz_200 counting, and the frame waits on _frclock itself, not XBIOS Vsync; TOS's are
put back on the way out. The keyboard still comes through the ACIA interrupt (no key repeat meanwhile).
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
  `chktr.py`, `chkspans.py`, `chkhpara.py`, `chkhp2.py`, `chkblend.py`, `chkhs.py` check effects against their Python models; `chkrun.py` checks a halftone sprites test at a level held against its model and counts its cost a frame (`python3 chkrun.py screen test level`: screen 1 the swarm and bullets, 2 the masked; tests numbered as on their results pages, from 0); the pictures, sprites and strip text are in `fx_hs.npz`, made once by `mk_hs.py` then `mk_hs2.py` from `proto/swarm`; `smoke.py` runs every effect in both passes; `perf.py`, `perf2.py` count instructions (and blitter words) a frame; `perfhp2.py` counts Dull Playfield's bus accesses a frame, the blitter's and the CPU's (`T0=380 python3 perfhp2.py`: from VBL 380 of its cycle). The model doesn't time the blitter or share the bus, so effects 12 and 13 can't be seen there.

## License

MIT - (C) 2026 Francis C Bullen. See LICENSE.

### Halftone sprites: measured (Hatari 2.6.1, STE, TOS 2.06, 8 MHz cycle exact)

The tests' own results (FXHS1.TXT, FXHS2.TXT): the most sprites drawn while every frame of a level fit 1-5 VBLs.
Counts step a level at a time (the masked 16 x 16 by 8, the 64 x 64 by 2), so they are a level's worth low at worst.

| Test | 1 VBL | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Bullets 8 x 8, blitter, HOG | 656 | 1399 | 2325 | 3282 | 4121 |
| Bullets, blitter, shared bus | 455 | 1190 | 1860 | 2706 | 3451 |
| Bullets, CPU | 242 | 640 | 929 | 1338 | 1672 |
| Wasps 16 x 16, blitter | 352 | 800 | 1248 | 1664 | 2112 |
| Wasps 16 x 16, CPU | 96 | 256 | 416 | 544 | 672 |
| Wasps 32 x 32, blitter | 72 | 176 | 280 | 376 | 480 |
| Wasps 32 x 32, CPU | 32 | 72 | 112 | 160 | 200 |
| Masked 16 x 16, 1 plane (one colour), blitter | 48 | 112 | 168 | 232 | 296 |
| Masked 16 x 16, 1 plane, CPU | 32 | 72 | 112 | 152 | 192 |
| Masked 16 x 16, 2 planes, blitter | 64 | 152 | 224 | 320 | 392 |
| Masked 16 x 16, 2 planes, CPU | 32 | 64 | 104 | 144 | 176 |
| Masked 16 x 16, 3 planes, blitter | 40 | 104 | 168 | 224 | 280 |
| Masked 16 x 16, 3 planes, CPU | 24 | 48 | 72 | 104 | 128 |
| Masked 16 x 16, 4 planes (full), blitter | 24 | 64 | 112 | 152 | 192 |
| Masked 16 x 16, 4 planes, CPU | 16 | 32 | 56 | 72 | 96 |
| Masked 64 x 64, 1 plane, blitter | 0 | 6 | 10 | 16 | 20 |
| Masked 64 x 64, 1 plane, CPU | 0 | 6 | 8 | 12 | 16 |
| Masked 64 x 64, 2 planes, blitter | 0 | 6 | 12 | 18 | 26 |
| Masked 64 x 64, 2 planes, CPU | 0 | 4 | 8 | 10 | 12 |
| Masked 64 x 64, 3 planes, blitter | 0 | 6 | 8 | 12 | 16 |
| Masked 64 x 64, 3 planes, CPU | 0 | 2 | 4 | 6 | 8 |
| Masked 64 x 64, 4 planes, blitter | 0 | 4 | 6 | 8 | 10 |
| Masked 64 x 64, 4 planes, CPU | 0 | 2 | 4 | 4 | 6 |

The model (`chkrun.py`, the emulator's bus accesses at 4 cycles each, the shifts' extra cycles) now counts each
opcode's fetch too (before, it missed them: the CPU's cost about a third low). With them it comes within about 10%
of Hatari (a wasp: the blitter 41 us against 46, the CPU 129 against 139; a bullet, HOG: 21 against 23); the rest is
the ST's rounding of the CPU's bus cycles to 4-cycle slots, which the model doesn't do. The 1-plane (one colour) and
4-plane masked tests restore a 4-plane box from the clean picture each frame (the others clear only their sprite
planes), which is why 1 plane costs more than 2.
