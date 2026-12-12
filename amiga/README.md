# AMILINES - LINES on the Amiga (A500), head to head with the STE

Everything LINES measures on the STE, less smudge (the Amiga has no halftone):

- **Lines**: the same lines as LINES - the same Lissajous presets, sine table, ring of ends, TOP and colours by age -
  erased and drawn every frame, by the 68000 (the STE's Bresenham routines) or by the blitter's line mode (a blit a
  plane: minterm $CA sets, $0A clears; the octant, error and moduli worked out once a line). 40, 160 and 255 lines.
- **Cube, torus, road**: the STE's precalculated frames (the same corners, faces, colours and drawing order), filled
  each frame four ways: span by the CPU, span by the blitter (a blit a span: A the end masks, B the colour, all 4
  planes in one), XOR by the CPU (the STE's: an edge pixel a column, each row XORed into the next), and the Amiga's
  own - the edges by the blitter's line mode (one dot a row, XOR) then its area fill mode. The cube's edges are then
  outlined by the CPU or the blitter.
- **Big cube, big torus**: the same objects near full screen (the cube as tall as the 176 rows allow, the torus
  near the full width), the same four fills: what the extra pixels cost each method.
- **Stencils** (the cube): each face a window onto its own image (the STE's six, `../stencil_art.py`, copied into
  chip memory at start): by the CPU, by the blitter's spans (as the STE), and the Amiga's own way - the face's mask
  by its line mode and area fill, then a blit a plane choosing image or screen (D = AB + ~AC).
- **Patterns** (every view): the STE's 16 x 16 pattern (`gen_cube.PAT`, fixed to the screen, colour 0 where clear):
  by the CPU (the spans, each row's 4 plane words in registers as longs), by the blitter's spans (as its colour span,
  A the end masks, B the row's pattern block - colour x row x 4 plane rows, made once at start in chip RAM - C = D
  the screen: D = AB + ~AC), and the Amiga's own way (the face's mask by line mode and area fill, then a blit a plane:
  B the pattern plane where the colour has the plane, D = AB + ~AC, else no B, D = ~AC). Against the STE's halftone
  RAM, which needs no source read at all.
- **Full-screen fill** (`../gen_fill.py`): one rectangle (x 3-316, rows 22-199, the edges inside a word: a fringe), a
  new colour every frame: the span and pattern fills on it, and blocks - one blit a plane (A the end masks, C = D the
  screen: D = A + ~AC, or AB + ~AC with the pattern plane as B: the screen read for every word), and split (the
  middle words D only, or D = B, nothing of the screen read; the two fringe columns C and D) - against the STE's
  block fill, which reads nothing but the masked end words.
- **Flip, zoom, rotate, shrink** (`../gen_img.py`): the stencils' images flipped, zoomed 2x, rotated 90 degrees and
  shrunk to half by the CPU (the STE's code in this layout) - against the STE's CPU and its blitter's smudge mode,
  which the A500's blitter has no equivalent of. The rotation also by the blitter: the Hardware Reference Manual's
  RotateBits (page 199) - line mode, a vertical line of 16 pixels whose texture (BLTBDAT, BSH 15) is a source word, so
  each blit puts a source word's 16 pixels into 16 destination words. The zoom and shrink also by the blitter: two
  copies of the source (A masked, B shifted) and a constant mask in C, the bits spread out or packed in 4, 2, 1 at a time.
- **Smudge shading** (the STE's fills 10-25, here 14-29; see ../README.md): every look by the CPU (the STE's code in
  this layout), the by-row looks by the blitter too - the row's plane words through BLTBDAT with B's DMA off, A's
  BLTADAT cut by the first / last word masks: D = AB + ~AC, a blit a plane a row. The by-word looks have no A500
  blitter version (no table lookup): its CPU against the STE's smudge.
- **Light** (smudge with span fills): a 192 x 128 pool of dithered light that moves, 16 levels, by the CPU (a level
  from a map, its dither pattern into the 4 planes, a word at a time) - against the STE's smudge: 16 blits (4 planes x the 4 row phases of a 4 x 4 ordered dither).
- **Live** (no precalculation): the cube (its 7 fills), the torus, the big cube, the big torus and the road with the
  68000 working every frame out - the STE's very code (`../gen_live.py`, `../gen_live_road.py`): the matrices from a
  sine table, the corners turned and projected, faces culled, lit and sorted; the road the complex case (the camera
  from the track, ~850 polygons culled, turned, clipped in 3D, projected and sorted). The live frame's time less the
  precalculated one's is the maths.

**4 planes against 6 (EHB).** A set of the tests (the lines, the cube, torus, road, big cube and big torus with the
4 fills) is run again with a 6-plane display: BPLCON0 $6200 (extra half-brite), planes 5 and 6 pointing at a blank
buffer in chip RAM - the same picture, the drawing still into the 4 interleaved planes - so the only difference is the
two extra planes' DMA. In both runs (chip / slow and fast RAM): what the lost memory slots cost the 68000 and the
blitter. The comparison's first page answers it, a page lists every pair, and a graph for each sets the STE, the A500
with 4 planes and with 6, in chip / slow and in fast RAM side by side.

**Blitter nice against nasty.** The blitter fills (and the blitter lines) run again with BLTPRI set: nice (every other
test) lets a 68000 that has waited for the chip bus have every 4th cycle; nasty keeps the bus for the blitter. Both runs,
so it shows whether code in fast RAM - needing the chip bus only for the screen and the registers - changes which is
better. A graph for each sets the STE (the baseline) beside the A500 nice and nasty, in chip / slow and in fast RAM.

**FASTFIRST.** Kickstart 1.3 puts the A500's slow RAM ($C00000, on the chip bus) ahead of Zorro II fast RAM in exec's
memory list, so AmigaDOS would load AMILINES into the slow RAM even with fast RAM fitted (as Workbench 1.3's
FastMemFirst fixes). The boot runs `FASTFIRST` first (`fastfirst.s`, our own few lines): any true fast RAM goes to
the front of the list. Without fast RAM it does nothing.

**Chip and fast RAM.** `run_amiga.sh` runs AMILINES twice: on the plain A500 (512K chip + 512K slow: the code shares
the bus with the display and the blitter) and with 2 MB of fast RAM added (the code, the frames and the live maths'
tables and work areas in fast RAM, so the 68000 runs at full speed while the blitter and the display use chip RAM).
The CPU and the blitter work in parallel: a blit is started and the 68000 goes on (the next frame's motion and live
maths, the next span's set-up) and only waits when it must write the blitter's registers again or show the frame; the
last frame's blits finish while the next frame's maths run. Each run's first line names its memory (`CODE $address
CHIP/SLOW/FAST`), and the comparison sets the A500 in chip, the A500 with fast RAM and the STE side by side - whether
parallel work and no DMA contention make up for the A500's lower clock.

Each synced to the VBL and free-running, measured the STE's way: 4 frames to settle, then 5 s (250 VBLs at 50 Hz).
The screens are interleaved (a row: the 4 planes' 40 bytes in turn, 160 bytes like the STE) and triple buffered (a
frame is never drawn on the screen being shown or waiting to be).

AMILINES is an AmigaDOS program: it allocates its screens (chip RAM), takes the machine over while it measures (its own
copper lists and VBL interrupt; Forbid), gives it back, prints its figures and writes `AMILINES.TXT` next to itself.
Its first line says what it ran on: `EMULATOR.TXT` next to it (written by `run_amiga.sh`) names the emulator; without
it, a UAE drive in the system says UAE; otherwise `real Amiga`.

| | |
|---|---|
| `./run_amiga.sh` | builds, runs FS-UAE as a cycle-exact A500 (68000, OCS, 512K chip + 512K slow, Kickstart 1.3) booting from `run/`, twice (`AMILINES_CHIP.TXT`, then with 2 MB fast RAM `AMILINES_FAST.TXT`), closes FS-UAE after each, writes `AMIGA_VS_STE.PDF` with `../LINES.PDF` (the STE's: `../run.sh report`) |
| `./run_amiga.sh chip` / `fast` | one run only; `serial`: both, one after the other (the default runs them at once, each in its own FS-UAE and its own copy of `run/`: `run_chip/`, `run_fast/`) |
| `./run_amiga.sh adf` | `AMILINES.ADF`: a bootable disk for a real A500 (boots straight into AMILINES; leave it write-enabled for `AMILINES.TXT`) |
| `./run_amiga.sh compare [CHIP [FAST]]` | the comparison from any `AMILINES.TXT` files (e.g. copied off the real disk; a fast-RAM one is recognised by its `CODE` line) |

`AMIGA_VS_STE.PDF`: the lines and the 3D views side by side, then each test broken down (what it draws, the figures,
like for like and each machine's best), then every test's winner and the conclusions worked out from the figures.
It needs the STE's `LINES.PDF` from the same LINES build (`../run.sh report`).

On the Amiga: the disk's `s/startup-sequence` runs it; from a Shell in its folder, `Execute RunAmiLines`.
Kickstart: `kick/kick13.rom` (yours; never shipped) or `KICK=/path`. FS-UAE: found in /Applications or `FSUAE=/path`.

AMILINES is in hunks: the code, the frames (each in a data hunk of its own, so no one piece is too big for a
512K chip + 512K slow A500) and the stencils' images (a chip hunk, for the blitter). `t_hunks.py` reads it back as
LoadSeg would and checks every relocation.

Files: `gen_ami.py` (the program, `ami.s`), `build.py` (assembled twice to find the relocations, written as an
AmigaDOS hunk executable), `adf.py` (an OFS floppy image), `compare.py` (the head-to-head PDF), `amodel.py` (an A500
model on the 68000 model `m68k.py`: the blitter's area, fill and line modes) with `t_line_model.py`, `t_ami.py` (the
line routines against references), `t_3d.py` (the 3D views' fills against the STE's Python mirrors), `t_full.py`
(the whole program with exec / dos / graphics stubbed). `gen_ami3d.py`: the 3D views.

## License
MIT (see `LICENSE` in the folder above). The 8x8 font in `amiga/font8.py` is rendered from Liberation Mono (SIL Open Font License). The
Kickstart ROM and Workbench are not included and not covered: use your own.

(C) 2026 Francis C Bullen
