# HAMLAB

HAM effects on the Amiga, prototyped for FXLAB: one source, two builds.

- **HAM6** (`run6/HAM6`): OCS, 6 planes, an A500 (68000, Kickstart 1.3).
- **HAM8** (`run8/HAM8`): AGA, 8 planes, FMODE 3 (64-bit fetches), an A1200.

The effects, about 8 seconds each (the trail 16, the sprites their rendering + 16), in turn (right mouse button: the next one now; left button: quit):

1. **The HAM cube**: each face filled by the blitter (its edges by the line mode, one dot a row, then the area fill).
   The face's first pixel on each row is a palette pixel - its base colour, which the copper changes line by line
   (the gradient down the face); the rest are modify pixels, one component set from a ramp across the face. Both
   gradients move every frame. A shared edge goes to the first face drawn, so no face loses its base pixel.
2. **The hall of mirrors, raw**: the shown frame halved (the CPU: each 2 x 2's top-left pixel) and copied into each
   face at its centre - all planes, so the nested cubes' modify pixels change whatever colour runs across the face.
3. **The hall of mirrors, value planes only**: the same, but only the value planes are copied; the control planes
   stay the face's, so there is no fringing.
4. **The moire**: two ring images (640 x 400), one on the odd planes and one on the even, each moved by its plane
   pointers and the scroll (BPLCON1) alone - no drawing. One value plane points at a row of ones (no dark values).
   The palette turns.
5. **The plane shift**: the cube on a HAM background; the copper changes BPLCON1 on every line, delaying the odd planes
   against the even - the picture's control and value bits recombine into a wavy melt. The pixel after each of the
   cube's spans is set back to the background's palette colour, or the cube's colour would run on to the right.
6. **The trail**: the mirror cube (value planes only) rendered live, but each face row starts with three modify pixels
   - red, green, blue: its base colour - instead of a palette pixel set by the copper, so a copy is right anywhere
   (the CPU writes them: the first pixel of each row from the left-pixel plane, a long a plane). Each frame's render
   is kept (a slot: the mask - the cube and a black pixel after each row, which stops its colour - then the planes)
   and the kept frames are redrawn, oldest first, each 4 frames further back along its path: one more each frame until a frame
   takes longer than the first frames did (vertical blanks counted from INTREQ's latch), then one fewer for good. The
   count is the row of white squares at the top. HAM6 keeps up to 8 frames, HAM8 24. The slots share chip memory
   with the moire's rings (copied in from any memory when the moire starts). Where copies overlap, the top one's
   black stop pixel cuts the colour of the one under it for the rest of that row - a shadow, kept. The copies sit on
   an ellipse whose size breathes, each copy on its own phase, so they keep meeting and parting.
7. **The sprites**: the same cube rendered for a while (the count shows the frames kept), every 4th frame (HAM8: 2nd)
   kept as a sprite in chip memory - rows 45-155, words 6-13 and a zero word: the mask, then the planes; HAM6 12
   frames, HAM8 48. Then no more rendering: the kept frames are bobbed - a cookie a plane - bouncing back and forth
   through them (so no jump where the loop would wrap), each copy at its own point, on the trail's breathing ellipse;
   one more each frame until a frame takes longer than the first did (HAM6 up to 32, HAM8 64). The blending
   (the shadows) comes for free from HAM, with no cube rendered.

## AGA notes (HAM8)

- FMODE 3 (64-bit bitplane fetches): every plane pointer and modulo is a multiple of 8 bytes. The screens' plane rows
  are 48 bytes (an 8-byte blank margin, then the 40 visible), interleaved: modulo 7 x 48 = 336. The ring images' rows
  are 80 bytes: modulo 80 - 48 = 32. The ring hunk loads 8-aligned (LoadSeg's hunks are), each plane 32000 bytes.
- DDFSTRT $18, DDFSTOP $A0: six 64-pixel blocks a line, one before the window, so the scroll (up to 63 pixels, the
  AGA's extra BPLCON1 bits) has data to bring in. Most sprites are lost at $18; HAMLAB uses none.
- 24-bit colours: each copper colour write twice (BPLCON3 LOCT clear: the high nibbles, set: the low); the moire's 64
  colours in two banks.
- On the way out FMODE, BPLCON3 and BPLCON4 are set back to their defaults before the system's copper list returns.

## Running

    ./run.sh          HAM6 on an A500 (FS-UAE, cycle-exact; Kickstart 1.3 from ../../LINES/amiga/kick, or KICK=)
    ./run.sh aga      HAM8 on an A1200 (KICK3=/path/to/kick31.rom; without it FS-UAE's AROS ROM)
    ./run.sh build    rebuild both (python3 and rmac: RMAC=/path/to/rmac)

## Files

- `hamcfg.py`: the two builds' constants and the integer tables.
- `gen_ham.py`: the program's source (`ham6.s`, `ham8.s`).
- `ref.py`: the exact reference (the same integer algorithm on numpy bitplanes).
- `t_ham.py`: the program in the Amiga model (68000 + blitter), every frame's planes and copper values checked against
  `ref.py`; `SHOW=1` also renders what it would show (`display.py`: the copper list run, the fetch, the scroll, HAM).
- `build.py`: the AmigaDOS executables in hunks (the rings in chip memory) and the boot folders.

(C) 2026 Francis C Bullen - MIT licence
