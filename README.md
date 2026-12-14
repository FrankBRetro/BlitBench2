# BlitBench 2 - an Atari ST / STE line intro and benchmark

(Its files are 8.3 for TOS: `BLTBNCH2.PRG`, the report `BLTBNCH2.PDF`; the Amiga version, in `amiga/`, is `BLTBNCH2`. It was called LINES.)

Lines of every colour, light (newest) to dark (oldest), sweeping in 8 changing Lissajous patterns while the
hue turns. Every frame each line is erased (redrawn in colour 0) and drawn again, so the frame rate measures
the line drawing: twice the line count, per frame.

Run `BLTBNCH2.PRG` in low resolution (colour monitor), or `./run.sh` to start it in Hatari (see the top of the
script for the machine options: STE, Mega ST, plain ST). Keys:

| Key | |
|---|---|
| Up / `+` / `=` | one more line (up to 255) |
| Down / `-` | one line fewer |
| Right / Left | ten more / fewer |
| `B` | CPU -> blitter -> smudge, for the lines and the cube's outlines (no blitter: `CPU*`, the key does nothing) |
| `C` | the lines -> the cube -> the torus -> the road -> the full-screen fill -> flip / zoom / rotate / shrink |
| `V` | frame sync on / off (off: each frame shown as soon as it is drawn: it tears, but shows the raw speed) |
| `R` | the benchmark report: every view in every method, synced and free-running, about 30 minutes, then `BLTBNCH2.PDF` (Esc stops it) |
| `L` | live: the cube, torus and road worked out by the 68000 every frame (no precalculated frames), or precalculated |
| `Z` | the cube and the torus big (near full screen: the cube as tall as the 176 rows allow, the torus near the full width) or normal |
| `F` | the cube's / torus's / road's fill: span CPU -> span blitter -> XOR CPU -> XOR blitter (the cube: -> stencil CPU -> stencil blitter) -> pattern CPU -> pattern blitter; the full-screen fill: span, pattern, block, block pattern; flip / zoom / rotate / shrink: each by the CPU and by smudge (no blitter: the CPU ones) |
| Esc / `Q` | quit |

Status lines, e.g. `BLITTER LINES 160 VBL 2 FPS 25 FR 01234` and `PIXELS/S 123456  PLANE-PIXELS/S 0493824`: the
method, lines, VBLs the last frame took, frames in the last second, the frame number; the pixels plotted in the last
second (every line's max(|dx|, |dy|) + 1, the erased lines as well as the drawn ones, since both are the work), and
the same in single-plane pixels (x 4: each pixel is a write to all 4 planes). The second figure is the one to set
against single-plane rates such as the Amiga blitter's line mode.

## The three methods
- **CPU**: Bresenham in 68000 assembler, a routine for each colour and direction (64), so the planes' OR / AND
  are fixed in the code. Steep lines: a pixel a row, 4 plane writes - or, where a colour's bits agree for planes
  0 + 1 or 2 + 3 (side by side in memory), one long OR / AND for the pair (the pixel mask is kept in both halves of
  its register; `ror.l` turns both alike). Shallow lines: the pixels of a word's run collected in a register and
  written once per word (word writes: doubling the run for the pairs would cost about what it saves).
- **Blitter**: precomputed column patterns, the 68000 only steps from block to block. Steep lines: blocks of up
  to 32 rows cut where the line would leave its word; the pattern (65 slopes x 8 phases, left-aligned) is shifted
  to the line's pixel by the skew, FXSR reading each row's preceding word so nothing leaks in. (64-row blocks
  would need slopes in 1/128 steps to stay within 1/4 pixel: 4 times the tables.) Shallow lines: one block per
  16-pixel word column (33 slopes x 8 phases, no skew), the end masks clipping the first and last word. Drawing:
  one blit per plane (OR or AND NOT, from the colour). Erasing: one blit for all 4 planes (X_COUNT 4, DST_XINC 2,
  SRC_XINC 0: the same source word for each plane). The registers are written through address registers (a2
  SRC_ADDR, a3 DST_ADDR, a6 Y_COUNT, a4 HOP+OP as one word, a5 CTRL+SKEW as one word, the write that starts it);
  X_COUNT, the increments and the end masks are set once a line. HOG mode.

- **Smudge**: steep lines with one source word a row instead of two. The halftone RAM holds the 16 one-pixel
  masks, ordered by a de Bruijn sequence (16 bits whose 16 four-bit windows are all different). A row's source
  word is that sequence rotated by the row's pixel offset within the block; the skew picks the 4-bit window,
  which SMUDGE uses as the halftone index, so the pixel lands at the block's start bit plus the row's offset.
  No FXSR is needed (only the low word's windows are used: starts 13-15 take a window 4 lower in a second table
  rotated 4 more), so each row costs a source read and the destination read and write: 3 bus accesses instead
  of 4. Same blocks, same pixels as the blitter mode (checked in model.py); shallow lines use the blitter mode's.

The blitter lines round some half pixels differently from the CPU's (both are within half a pixel of the true
line), so switching method clears the screens.

## The cube screen (`C`)
A rotating cube, its maths precalculated (`gen_cube.py`: 256 frames of the 8 projected corners, the bounding box,
the visible faces with their lit colours, and the visible edges, 128 bytes a frame); everything drawn is drawn
live each frame:
- the box of this buffer's previous cube cleared (CPU, or one blit with HOP 0 / OP 0 for the blitter fills);
- the faces filled (`F` picks the filler):
  - **span, CPU**: each face's 4 edges stepped (16.16) into left / right tables, then a row at a time: the end
    groups masked (`w ^= (w ^ colour) & mask`, two planes per long), the middle groups written with `move.l`;
  - **span, blitter**: the same tables, one blit per row for all 4 planes: Y_COUNT 4 with DST_YINC back to the
    next plane's first word, so the halftone line counter steps through the planes and picks each plane's colour
    word (HOP halftone, OP replace), the end masks clipping the ends;
  - **XOR, CPU**: each visible edge toggles one pixel per column (x0 <= x < x1) in the planes of the XOR of its
    faces' colours (so an edge between two faces toggles only the planes where they differ), then each row is
    XORed with the one above, down the box: every plane filled at once;
  - **XOR, blitter**: the same edges, then the whole fill in one blit: source = the row above, destination = the
    row, OP S XOR D; the blitter works through the rows in order, so each row reads the row above already filled;
  - **stencil, CPU / blitter**: each face a window onto its own 16-colour image (six original images,
    `stencil_art.py`: 192 x 168, fixed on the screen at x 64, y 28, in the screen's layout). The face's spans as the
    span fill's; each row's words copied from the image under the end masks - the CPU two planes a long, or one blit
    a span (the 4 planes as 4 rows, HOP source, OP replace). The stencils' own palette; the edges white;
  - **pattern, CPU / blitter** (every view, `PATT CPU` / `PATT BLT`): the face's colour through a 16 x 16 pattern
    fixed to the screen (diamonds; colour 0 where the pattern is clear). The spans as the span fill's; the face's 16
    rows of plane words worked out once (the pattern where the colour has the plane, else 0). The CPU writes each
    row with its words (two planes a long, the ends masked); the blitter does a blit a span with the halftone RAM as
    the source (HOP halftone, OP replace, the 4 planes as 4 rows), the row's 4 plane words written into the halftone
    RAM first - the blit runs from plane 3 back to plane 0 (DST_YINC < 0) so the line counter takes lines 0, 15, 14,
    13 for planes 3, 2, 1, 0. No source is read: each word is the screen's read (masked ends only) and write;
- the visible edges outlined in their face's colour (an edge between two faces: the lighter one's) with the current
  line method (`B`).

## The torus screen (`C` again)
A 12 x 8 torus (96 quads), 128 precalculated frames (`gen_torus.py`, 768 bytes a frame: the 96 projected corners,
the box, the visible faces - about 45 - in drawing order, far to near, with their lit colours). Unlike the cube it
hides parts of itself, so the faces overlap:
- **span** (CPU / blitter): the cube's span fill, face after face in that order, the near ones over the far ones;
- **XOR** (CPU / blitter): an XOR fill of all the faces at once would XOR the overlaps away, so a face at a time,
  through a 1-plane scratch buffer (40 bytes a row): its 4 edges toggled in (a pixel a column), its box filled down
  (row ^= the row above), then written into the 4 planes under its colour, and the scratch box cleared. The blitter
  does it in 6 blits a face: the fill (OP S XOR D), a blit per plane with the scratch box as the source (OR where
  the colour has the plane, AND NOT where not), and the clear (HOP 0, OP 0). The CPU: the fill, then each set
  word written into the 4 planes (`w ^= (w ^ colour) & mask`) and cleared.

## The road screen (`C` once more)
A camera following a red car round a figure-of-eight circuit: a viaduct where the track crosses itself (parapets,
the deck's edge, pillars), a bridge over a river, the road in alternating greys with red / white kerbs, trees along
both sides (a trunk box under a 4-sided pyramid, lit). 96 precalculated frames (`gen_road.py`, 145 KB: per frame
the polygons after 3D clipping at the near plane, projection, clipping to the screen and sorting - the flat ground
first, then everything else far to near - about 110 polygons a frame, up to 6 corners each, inline: colour,
$80 | corners, then x word, y byte). Drawn live each frame: the sky and the grass (the horizon stays on one row:
the camera only turns, its tilt is fixed) by the CPU (`movem`) or the blitter (8 blits), then the polygons by the
same four fillers as the torus (span over each other in order, or XOR a polygon at a time through the scratch
plane), generalised to any number of corners. The road screen has its own 16-colour palette.

## The full-screen fill (`C` once more)
One rectangle, x 3-316 and rows 22-199 (`gen_fill.py`), a new colour every frame. Both edges fall inside a 16-pixel
word - a fringe: those end words masked, so the screen is read and written there - and the middle words are whole.
Filled by the span and pattern fills (the rectangle as a polygon, a row at a time) and by the block fills: the whole
rectangle in one blit a plane (X_COUNT the groups, Y_COUNT the rows, the end masks the fringe), solid (HOP all ones, OP
15 or 0) or the pattern (HOP halftone, OP replace; the halftone line counter stepping with the rows). Nothing is read
but the masked end words: the STE blitter's best case. The Amiga's block fills read the screen for every word (C), or
split the rectangle: the middle D only, the two fringe columns C and D.

## Flip, zoom, rotate, shrink, light (`C` once more)
An image (the stencils' six in turn, `gen_img.py`) redrawn every frame: flipped left to right (192 x 168), a 96 x 84
part zoomed 2x both ways, a 128 x 128 part rotated 90 degrees clockwise, the whole image shrunk to half (every other
pixel). Each by the CPU (byte tables for flip, zoom and shrink; for the rotation the bits shifted out of 16 source rows
into 4 destination rows' registers with add / addx) and by the blitter in **smudge** mode: HOP halftone, the halftone
line chosen by the skewed source word's low 4 bits - a 16-word table lookup of 4 source pixels for every destination
word, the halftone RAM the table:
- flip: 4 passes a plane, a nibble each (skew 0, 4, 8, 12), its 4 pixels reversed into the mirrored place, the
  destination right to left (DST_XINC -8); the first pass replaces, the rest OR;
- zoom: 2 nibbles to each byte (each pixel doubled), the even and the odd destination words from the source word's
  halves, every other row then the rows between: 8 passes a plane;
- rotate: a source word's pixels all go to different destination rows, so each pass puts one bit into each word - a
  pass for each of the 16 source columns and 16 source rows, all 8 x 8 blocks of the part in one blit (X along the
  blocks, 16 rows down a step; Y down them): 256 passes a plane, the table (one bit, shifted to its row) built for each;
- shrink: 2 pixels of a nibble a pass into the half of a word, every other source group and row: 8 passes a plane.
- light (fills 8 and 9 here): smudge with span fills - a 192 x 128 pool of dithered light, 16 levels, that moves
  across. A map of levels (one a word: 15 at the light, one less every 6 pixels away) is the source, read from a moving
  column; the halftone RAM holds the 16 patterns of a 4 x 4 ordered (Bayer) dither for a row phase: the whole lit area
  is 16 blits, 4 planes for each of the 4 row phases (the halftone RAM reloaded for each phase). The CPU: each word's level, its pattern, written to the 4 planes. The
  same trick shades any span-filled polygon: a level for each word (by distance, or by depth), one blit a plane.
The Amiga has no table lookup in its blitter: BlitBench 2 runs the same five by its CPU, the rotation also by its blitter
(the Hardware Reference Manual's RotateBits: line mode, a source word as the line's texture), and the zoom and shrink
by its blitter too (two copies of the source, A masked and B shifted, a constant mask in C).

## Smudge shading (`F` on the cube and the torus: fills 10-25; `./run.sh show`)
A light level at each corner, stepped down the edges and along each row, dithered (a 4 x 4 ordered dither), no
outline. Eight looks, each by the CPU (even fill) and the blitter (odd):
- one plane (plane 0 only, its clear too), colour (each face a colour - planes 2-3 - of 4 shades - planes 0-1, the
  dither between neighbouring shades), and a ramp (colours 8-15, 8 shades);
- **by word** (a level each 16 pixels): the blitter's smudge - the level the source word's low nibble, the halftone
  RAM the 16 patterns of a row phase, the rows in 4 passes (colour: planes 0 and 1 a pass each; the ramp: a blit a
  plane, its 2-bit code picked by the skew);
- **by row** (a level a row, Gouraud down the face): the row's plane words in the halftone lines, a pattern span;
- **word x row**: by word, AND a light from above in the 3 end masks.
`./run.sh show` plays them all: a page of text for 2.5 seconds, then the test for 5 (the report shows the same page,
untimed, before each). The A500 (BlitBench 2) runs every look by its CPU, and the by-row ones by its blitter too (the
row's words through BLTBDAT, B's DMA off: a blit a plane a row).

## The Falcon
`./run.sh falcon` (or `./run.sh report falcon`) runs BlitBench 2 on a Falcon030 in Hatari (Falcon TOS 4.0x: `TOS=`); on a
real Falcon run BLTBNCH2.PRG from the desktop. It uses ST low resolution through VIDEL and the same blitter registers;
the report names the machine from the `_MCH` cookie, and BlitBench 2 puts the Falcon's own video mode back when it quits
(`VsetMode`). VIDEL takes bus cycles while it fetches the picture (in bursts, not the ST shifter's fixed slots), so the
Falcon's blitter speed depends on the screen mode; ST low is a light one. Not yet tested on a Falcon.

## Live (`L`): no precalculation
The same views with the maths done by the 68000 every frame, so the difference from the precalculated runs is the
maths alone (the drawing is the same code, from the same record formats; the live frames match Python mirrors byte for
byte - `t_live.py`, `t_live_road.py`):
- **cube** (`gen_live.py`): a 1024-step sine table (2.14), the rotation matrix (muls), the 8 corners from the matrix's
  columns (added / subtracted), perspective (8 divs), faces seen by the normal's z, lit by a dot product;
- **torus**: 96 corners turned (9 muls each), projected (2 divs), faces seen by the sign of the projected diagonals'
  cross product, lit, sorted far to near (insertion), the box from the corners used;
- **road** (`gen_live_road.py`), the complex case: the camera from the track table (a square root, 2 divs), the car's
  two boxes built, all ~850 world polygons culled by distance and facing, the rest turned into the camera's axes
  (9 muls a corner), clipped in 3D against the near plane and the 4 sides (a div at each crossing; a polygon wholly
  inside a plane is passed as it is), projected (2 divs a corner), duplicate corners and flat polygons dropped, and
  sorted (the ground first, then far to near). About 300,000 instructions a frame - a few frames a second.

The program now needs about 1.5 MB with FXLAB's effects (it needed about 860 KB before them) and its second screen (the first is TOS's own, at the top of memory) (the precalculated cube, torus and road frames are 32, 96 and 145 KB, the
big cube and torus 32 and 96, the live road's world and track about 25, the shaded fills' tables and levels about 40): a 2 MB machine
(`run.sh` gives Hatari's STE / ST / Mega ST 4 MB, the Falcon 4).

## FXLAB's effects (scene 6, `C` once more; `F` steps through them)
FXLAB's screens as benchmark views (`gen_fx.py`, the effects' code FXLAB's own, from `FXLAB/` in this repository - or a `FXLAB` folder beside it; FXLAB's own scripts reach BlitBench 2 as `../LINES`, the `LINES` link here), in FXLAB's palettes,
each without and then with the rasters (Timer B setting colours 1-15 every 2 lines): the smudge wireframes (depth
colours, plane trails, palette fades; the torus knot, the rings, the spiked ball), the blitter fire (fuelled at the
bottom, by a wireframe cube, and the blue water), and the halls of mirrors - in the report, complex stencil mapping:
each face of a cube, torus or frustum showing the last frame at half size, mapped onto the face a row at a time by the
blitter (filled, see-through, halftone, inside out, three rails, XOR, NOT source).

Each effect also has a CPU version: the effects' code again with the blits replaced by 68000 code written for each
job (`gen_cpufx.py`): the smudge lines a pixel a row (the brush's halftone looked up by the CPU, every plane in one
pass), the fire's full adders and borrow chain in registers in one pass over all 4 bit planes (instead of 51 blits),
each mirror face row's planes shifted through a 32-bit register in one pass, and movem clears. They draw exactly the
same pixels as the blitter versions (checked frame by frame: `emu/chk_cpu.py`), so the comparison is the time alone,
and they run on an ST without a blitter (the blitter's versions are skipped there). Anything not covered falls back
to a software blitter (`gen_sblit.py`: the same register sets in RAM, a 68000 routine for each HOP / OP / smudge /
direction); none of the 18 effects needs it now.

The rasters are steady: for the blitter's versions Timer B fires a line early, the handler halts the blitter
(BUSY cleared, put back before the end - the blitter manual allows it, as Blood Money's panel split does), loads the
16 colours into registers, waits on Timer B's own count for the next line end and writes them there - in the
border, whatever the blitter's bus turn delayed the interrupt by. That wait costs nearly half of each 2 lines, so
the CPU's versions (nothing else holding the bus: only the CPU's instruction lengths delay the interrupt) have
Timer B fire at the line end itself and write the colours at once. Either way Timer B only runs over the rows the effect's object can reach
(worked out in `gen_fx.py`): above and below it only colour 0 shows, so the palette needn't change there. The effects' blits never run in HOG mode (each
restarted at every bus turn), so Timer B always gets in. In the report, FXLAB's tile rotation with a Bayer dissolve
wipes the screen between configurations (with a blitter); it is not timed.

The report measures every test (211 configurations, 12 pages: the effects on pages 9 and 10, the conclusions on 12).
Built with `FXONLY=1` (`FXONLY=1 ./run.sh build`) it measures only these effects: 72 configurations, 3 pages. The Amiga versions are next: the Amiga's blitter for the stencil parts.

## The report (`R`)
Before each configuration of the synced pass a page of text says what it draws and how (`gen_pages.py`), 2.5 seconds,
untimed (the motion waits): about 7 minutes longer; with a blitter, FXLAB's tile rotation before each configuration
(untimed) adds about another 5.
Every configuration - the lines (CPU / blitter / smudge at 40, 160, 255), the cube (8 fills x 3 edge methods), the big cube (6 fills x 3) and big torus (6 fills), the
torus and the road (6 fills: span, XOR, pattern - CPU and blitter), live (the cube 6 fills, the torus, big cube, big torus and road 4 each), the shaded fills and FXLAB's 18 effects
without and with the rasters - is run twice, synced to the VBL and free-running: 4 frames to settle, then about 5 s
measured on the 200 Hz timer (frames, pixels, polygons). Each configuration starts from the same frame of its motion,
so every method draws exactly the same lines and polygons. Then `BLTBNCH2.PDF` (10 pages, A4) is written next to the
program: the machine (the `_MCH` cookie), TOS, the blitter, the date; tables of FPS synced / free, free / sync,
pixels and plane-pixels a second, the speed-ups (blitter vs CPU, smudge vs blitter, XOR vs span...), a plane-pixel
chart against the Amiga blitter's line mode, and charts of the 3D views. The PDF is a template built by
`gen_report.py` with a fixed-width slot for every number, so the ST only fills in the numbers and writes it (GEMDOS).

The last page is the method (how the figures are taken, the methods, the error bounds), a summary of the main
figures and ratios, and how to read them. The run is identified: an emulator with NatFeats answers with its name
(`run.sh` starts Hatari with `--natfeats yes`); on hardware the NatFeats probe is an illegal instruction, caught, and
the report says `hardware (no NatFeats)`. When the report is written BlitBench 2 ends. `./run.sh report` (or `report megast`
/ `report st`) writes `BLTBNCHR.INF`, so BlitBench 2 starts the report straight away, and quits Hatari when it is written.

## Debugging in Hatari
`./run.sh debug` runs `BLTBNCHT.PRG` (the same program built with `AUTOTEST equ 1`) under Hatari's debugger with no
keys needed: it steps through CPU / blitter / smudge at 40, 160 and 255 lines, then the cube's four fills with the three line
methods, then the torus's and the road's four fills, 100 frames each, with a screenshot of each step in `dbg/shotN.png`. A CPU exception (bus / address error, illegal instruction...) or a hang stops it with
the last 120 instructions, the registers and the stack in `dbg/console.txt` and the screen in `dbg/crash.png`.

## Testing without Hatari: `emu/`
A small 68000 + ST model in Python (`emu/m68k.py`: the CPU subset the program uses, RAM with bus errors past
1 MB, the blitter as Hatari's blitter.c does it, stubs for the TOS calls) that runs the real program:
- `emu/build.sh` regenerates and assembles everything, including `emu/LINESTE.PRG` (the test build with 20 frames a step).
- `python3 emu/linetest.py cpu_line|blt_line|sm_line [n]` calls one line routine for n random lines and compares
  every pixel with `model.py`.
- `python3 emu/run_emu.py emu/LINESTE.PRG emu/linest_emu.lst out` runs the whole self-test (about 5 minutes):
  a screenshot of each step, each checked pixel for pixel against the reference, and on a fault the instruction
  history as listing lines.

## Building
`python3 gen.py` writes `lines.s` and `linest.s` (the test build) (the 64 CPU routines, the pattern tables, the palettes); `rmac -p -o BLTBNCH2.PRG
lines.s` (`rmac -px -o BLTBNCHT.PRG linest.s`: with symbols for Hatari). `python3 model.py` checks the blitter method against Bresenham with a model of the blitter (skew,
FXSR, end masks, smudge as Hatari's blitter.c does it: the index is the skewed source's low 4 bits, and HOP 1 with
SMUDGE still reads the source): connected lines, the same pixel count, erasing leaves nothing, and the smudge
lines identical to the blitter mode's.

## License
MIT (see `LICENSE`). The 8x8 font in `amiga/font8.py` is rendered from Liberation Mono (SIL Open Font License). The
Kickstart ROM and Workbench are not included and not covered: use your own.

(C) 2026 Francis C Bullen
