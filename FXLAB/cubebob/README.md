# CUBEBOB

FXLAB's hall-of-mirrors cubes drawn as sprites, two ways, on the STE and the A500 alike (4 planes, 16 colours, 50 Hz):
a look at the blitters' raw masking and span filling before they go into BlitBench 2, head to head.

Each screen is a bench in three stages. It starts with one cube and adds one every frame while the frames take one
VBL; at the first slower frame it takes one off, records the count for 50 Hz and holds it 3 seconds (a slower frame
while holding: one more off). Then the same up to 2 VBLs a frame (25 Hz), then 3 (16.7 Hz); then the next screen.
The count is top left, the screen's recorded counts top right. At the end a page shows all six screens' three
counts, saved as `CUBEBOB.TXT` (the STE at once; the A500 when you quit, once the machine is given back). The STE
counts VBLs by the system's VBL count; the A500 by CIA-A's count of vertical syncs between flips (a long frame latches
only one VERTB; no interrupts used).

| # | Screen | Drawn as |
|---|--------|----------|
| 1-4 | See-through (FXLAB 25), inside out (27), three rails (28), torus (29): 64 x 70 | masked bobs |
| 5, 6 | The filled cube (24), 128 x 140, a full turn of 64 frames, a frame each frame | span rows; masked bobs |
| 7, 8 | The frustum (30), the same | span rows; masked bobs |
| 9, 10 | The see-through torus (29), the same (up to 13 runs a row) | span rows; masked bobs |
| 11 | Ghost (the cube) | span rows ORed on through a Bayer screen door, fading per cube |
| 12 | Wobble | span rows, a shift per row |
| 13 | XOR | span rows XORed on |
| 14 | Reflection | span rows, and each again upside down below a floor, ghosted |
| 15 | Iris | span rows clipped to a circle, its radius breathing |
| 16 | Shimmer | span rows, then plane 3 cleared through a turning halftone (palette 1-7: the cube's colours lit) |
| 17 | Sheen | the same, a light band sweeping across - STE: smudge (each source word picks the halftone word); A500: A reads pre-dithered rows |
| 18 | Relight | the same, a light moving left and right |

Each shape's span rows and masked bobs write exactly the same picture: the span rows are each row's runs of pixels
(a blit a run), so a see-through shape's holes are left alone just as the mask leaves them.

**STE**: Space skips to the next screen (on the results page: again), Esc quits. **A500**: the right mouse button
the same, the left quits. Like for like on both: the STE needs 2 MB (`./run.sh` asks Hatari for it); the A500 an
ECS Agnus with 1 MB of chip + 512K slow (`./run.sh ami`): 543 KB of chip allocated (the screens; the work area, where
a screen's frames are built), 80 KB of any memory (the path table), 350 KB (the file buffer).

Each screen's data is a file (`CB25.PK` .. `CB29.PK`, `CUBE.PK`, `FRUSTUM.PK`, `TORUS.PK`: made by `gen_files.py` from
FXLAB's own hall of mirrors, not kept in git), read before the screen (unless it is already in the buffer) - on the
A500 the machine is given back to AmigaDOS while it reads, then taken over again.

## How

Only the shapes' 4 planes are kept (the small cubes 33 frames, every 2nd of a turn, played forwards then back; the
large a full turn of 64, every 4th of 256, each shown in turn), runs of zero words packed; the large shapes' files also
hold each row's runs and each frame's box, worked out beforehand. Before each screen the CPU unpacks them and builds what the
screen draws from, and a path table holding, for every frame and every cube, its offset, its shift, its frame's
address (and x, y, its ghost level) - so a frame streams blitter registers. Positions and frames are not timed. The
small cubes move on breathing ellipses, the large on sinus paths, both at any pixel. Further cubes than the table's
width (32 small, 12 large), a block at a time, use the same paths 37 frames on.

- **Masked bobs, STE**: per plane two blits - the mask (OP 4: D AND NOT S), then the plane (OP 7: D OR S) - shifted by
  SKEW (nothing pre-shifted: each row has a clean 0 word, so every blit reads a clean word). Each blit: the source
  address, then one MOVEM of DST_ADDR, the counts and HOP / OP / CTRL / SKEW (CTRL last: it starts). HOG mode.
- **Masked bobs, A500**: the 4 planes are separate bitmaps (not interleaved: the mask stays one plane), per plane one
  blit, A the mask, B the plane, C / D the screen, D = A ? B : C, shifted by ASH / BSH; one MOVEM of C, B, A, D and
  BLTSIZE. Blitter nasty.
- **Span rows, STE**: each row one blit, a copy, its 4 planes the blit's 4 lines (DST_YINC back to the next plane).
  At the cube's shift the row works out its words (n, or n + 1 where the last pixel spills) and ENDMASK1/3, which cut
  the destination to the first and last pixel - only those two words read the screen. Where the shift pushes the
  first pixel into the next word, the blit starts there with FXSR (the word before fetched first).
- **Span rows, A500**: BLTAFWM / BLTALWM cut A *before* the shift, and only the first and last word, so they can't cut
  a shifted row to the pixel. An opaque row is therefore A, B, C, D: A a one-row mask (built with the row; a negative
  modulo reads it again for each plane), B the row, D = A ? B : C - masking, trimmed to the row. The OR and XOR rows
  (ghost, XOR, the reflection) need no mask: B, C, D, A a constant (the screen door). The iris builds its clipped mask
  row each row (the CPU). So on the A500 an opaque span row costs about what masking does.
- Cubes are cleared where they were drawn two frames ago (one blit a cube on the STE, a blit a plane on the A500).
- Everything the A500's blitter reads is in chip memory (the frames, the mask and pattern rows - the program's
  tables in its chip hunk; `t_ami.py` fails any blit that points elsewhere).
- The blitter's carried words are kept clean for the real machines: each row ends on a 0 word; the A500's BLTADAT is
  0 before opaque rows, BLTBDAT 0 each frame.

## Files

- `cb_data.py` - the small cubes recorded from `../fx_mirror.py` (drawn at half size), packed; their paths; `Ref`
- `cb_large.py` - the large cube: its frames, paths, tables and `RefL` - the specification the 68000 follows exactly
- `cb_lasm.py` - the large screens' 68000, both machines
- `cb_gen68.py` - the 68000 code both share: unpacking, building each screen's frames and its path table
- `cb_st.py`, `build_st.py` - `CUBEBOB.PRG`; `cb_ami.py`, `build_ami.py` - `runami/CUBEBOB` (hunks; chip: the copper
  lists, the large cube's packed frames; then the screens, the work area and the path table allocated)
- `t_st.py`, `t_ami.py` - every screen built by the program itself and its frames checked against `Ref` exactly, in
  LINES's 68000 + blitter models (they don't time the blitter: the counts there mean nothing)
- `../proto/proto_cubebobs.py` - the first look, all nine halls of mirrors as bobs; `../proto/proto_spanfx.py` - the
  span variants (GIFs)

## License

MIT - (C) 2026 Francis C Bullen. See ../LICENSE.
