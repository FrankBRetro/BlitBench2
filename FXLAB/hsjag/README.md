# HSJAG - FXLAB's halftone sprite tests on the Atari Jaguar

(C) 2026 Francis C Bullen - MIT licence

The same precalculated frames as FXLAB's STE screens (`fx_hsprite.py`, `fx_hsmask.py`) and the A500's HSAMI: bullets
8x8, a swarm of 16x16 wasps, big 32x32 wasps, masked bees 16x16 and 64x64. They are run the same way: the count rises
a level at a time (past a list's end, whole lists of other frames of the loop too, up to 64 lists). Each level is
timed by the most vertical blanks of its frames 3-5, the most sprites for 1-5 VBLs are recorded, and a test ends past 5.

Each set is drawn four ways:

| Method | How |
|---|---|
| GPU | The GPU feeds the blitter: per sprite it reads the item, looks up the frame's source and the offset's steps, waits for the blitter, then writes 7 registers. |
| 68000 | The 68000 feeds the blitter the same way. |
| CPU | The 68000 draws with compiled sprites: a routine per animation frame and byte parity, runs of pixels as `move.l`/`move.w`/`move.b`. |
| OP | The Object Processor: one 8-bit object per sprite. The GPU rebuilds the list every frame in 16-line bands, with two branch objects per band. |

The screen is 320 x 240 at 8 bits a pixel (CLUT), with the STE's picture in rows 0-191 and the status line in 192-199.
The blitter and CPU tests restore the picture with one blit a frame (a 61,440-pixel row from a clean copy), then draw.
The OP tests don't restore anything: the picture is an object.

## Running

- `./run.sh build` builds `HSJAG.ABS` (DRI absolute, `$601B`, loads and runs at `$4000`) and `HSJAG.J64` (a 1 MB
  cartridge whose loader copies the same image to `$4000`). It needs python3 + numpy and rmac (the Jaguar SDK's is
  found by itself).
- `./run.sh` runs `HSJAG.ABS` in Virtual Jaguar.
- In BigPEmu, open `HSJAG.J64` (or `HSJAG.ABS`) from its menu.
- `./run.sh model` prints the theory (below).

The tests run by themselves. At the end a results page shows each test's most sprites for 1-5 VBLs (more than 9999
shows as 9999). The full counts are at `$2000` in RAM (5 words per test, in the order above); `$1FF0` reads `$D0E0`
when it's done. It is PAL or NTSC as the machine says (`CONFIG`).

## How the blitter draws (and why not bit expansion)

Every blit is phrase mode, 8-bit pixels: the 8-bit sprite as the source, colour 0 transparent (`DCOMPEN` against a zero
pattern, the destination read so the transparent pixels keep it). The blitter realigns the source itself, so nothing
is stored per pixel offset. Only the steps depend on the offset: a row is `nphr = (offset + W + 7) / 8` phrases.

For the one-colour sprites I first tried the obvious Jaguar way: the 1-bit sprite expanded by the bit comparator
(`BCOMPEN`, the pattern register the colour, one source read a row). In Virtual Jaguar 2.1.3, whose blitter is a
translation of the real netlist, the comparator in phrase mode takes the same 8 bits (`srcd[0..7]`) for every
destination phrase. The netlist comment says the same: "in phrase mode, the eight bits are used directly". So one
source read can't cover a row wider than 8 pixels, and the expansion only saves bandwidth if each phrase gets its own
read. On a chunky 8-bit screen a one-colour sprite is no cheaper than a 16-colour one, so the one-colour sets use the
same 8-bit transparent blit. The STE's and A500's "1-4 planes" variants collapse into one test per size: planes don't
exist here.

## The Object Processor's limit

The OP draws during the display, not in the frame's time, so its limit isn't a frame rate. It is whether a line's
objects fit in a line (1,702 clocks PAL). If they don't, sprites break up. Neither emulator models that. So HSJAG
models it (`hsjag.py`, `op_cost`) and ends each OP test at the first level where any line of any frame of the loop
would run over. The modelled costs:

- every band's first branch is read (3 clocks);
- a band whose lines are on reads both branches and every header in it (3 clocks each);
- each sprite on the line pays 12 clocks plus its pixels at 2 a clock;
- the picture object pays 176 clocks.

What the emulators measure in the OP tests is only the GPU's list building.

## Results

### Virtual Jaguar (measured)

Virtual Jaguar's blits take no time at all, and it doesn't model bus contention. So its blitter counts only show how
fast the feeding code is. The CPU counts are the useful ones.

| Test | 1 VBL | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Bullets, GPU (blits free) | 15661 | 32607 | 49511 | 53717+ | - |
| Bullets, 68000 blitter (blits free) | 716 | 1649 | 2497 | 3287 | 4224 |
| Bullets, CPU | 500 | 1213 | 1867 | 2603 | 3287 |
| Swarm 16, 68000 blitter (blits free) | 800 | 1664 | 2528 | 3392 | 4288 |
| Swarm 16, CPU | 352 | 736 | 1120 | 1536 | 1920 |
| Big 32, CPU | 120 | 248 | 376 | 512 | 640 |
| Masked 16, CPU | 248 | 520 | 800 | 1072 | 1344 |
| Masked 64, CPU | 24 | 50 | 76 | 102 | 128 |
| OP (modelled line limit): bullets / swarm / big / masked 16 / masked 64 | 148 / 288 / 136 / 368 / 44 | | | | |

### BigPEmu (measured)

BigPEmu (the Mac App Store build) times the blitter and the bus, though not cycle-exactly. These are the closest to a
real Jaguar here. The results page shows more than 9999 as 9999.

| Test | 1 VBL | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Bullets 8x8, GPU | 1439 | 3719 | 6873 | 8330 | 9999+ |
| Bullets, 68000 blitter | 351 | 925 | 1649 | 2345 | 3053 |
| Bullets, CPU | 251 | 816 | 1299 | 1867 | 2345 |
| Swarm 16x16, GPU | 416 | 1056 | 1728 | 2400 | 3040 |
| Swarm, 68000 blitter | 288 | 736 | 1184 | 1632 | 2080 |
| Swarm, CPU | 192 | 480 | 800 | 1088 | 1408 |
| Big 32x32, GPU | 104 | 280 | 448 | 624 | 792 |
| Big, 68000 blitter | 96 | 248 | 400 | 552 | 704 |
| Big, CPU | 64 | 168 | 272 | 376 | 488 |
| Masked 16x16, GPU | 424 | 1080 | 1736 | 2392 | 3048 |
| Masked 16, 68000 blitter | 288 | 736 | 1184 | 1632 | 2080 |
| Masked 16, CPU | 136 | 344 | 568 | 784 | 992 |
| Masked 64x64, GPU | 28 | 72 | 114 | 158 | 200 |
| Masked 64, 68000 blitter | 28 | 70 | 112 | 154 | 196 |
| Masked 64, CPU | 12 | 34 | 56 | 76 | 98 |
| OP (modelled line limit): bullets / swarm / big / masked 16 / masked 64 | 148 / 288 / 136 / 368 / 44 | | | | |

Split into a fixed cost a frame and a cost a sprite (the count's growth per extra VBL, against the 1-VBL count):

- **The fixed cost is 35-40% of a frame in every test** (the model said 27%). Restoring the picture is most of it, so
  the 1-VBL counts look weak next to the rest: each extra VBL adds about 520 bullets on the CPU, but the first only
  holds 251.
- **Big blits match the model's slowest DRAM rows (R = 7):** a 64x64 masked sprite by the GPU costs about 12,400
  clocks (the model with R = 7: 12,200); 32x32 is between R = 5 and 7.
- **Small blits are cheaper than any R:** a bullet by the GPU costs about 230 clocks, under the model's 270 at R = 3.
  BigPEmu's row changes seem to depend on the actual addresses (a bullet's 64-byte source may never cost one).
- **The 68000 is about 20% slower than its cycle counts,** steady from bullets to 64x64 (wait states or bus
  contention BigPEmu charges and Virtual Jaguar doesn't).
- **The 68000's blitter set-up partly overlaps the blit:** about 560 clocks a bullet (the model's 630), only about 300
  for 64x64 - it seems to get the bus between the blitter's cycles while it works the next sprite out.

### The theory (`model.py`)

The model works from the Technical Reference's numbers:

- **Clock and frame.** 26.59 MHz, so a PAL vertical blank is 531,800 clocks.
- **DRAM.** A page-mode transfer takes 2 clocks; a new row costs R more, between 3 and 7.
- **Blits.** The sprite and the screen are in different rows, so each phrase costs a source read and a destination
  read (each with a new row) plus a write and a turnaround: 7 + 2R clocks. Each row adds 3 more, and each blit 6 to
  start.
- **Bus ownership.** The blitter holds the bus for the whole blit, so a sprite costs its feed plus its blit, one after
  the other.
- **Feed costs.**
  - GPU: about 45 clocks.
  - 68000: 314 cycles, counted from the code, at 2 clocks each.
  - CPU: each compiled routine's cycles, counted from its moves.
  - OP list building: about 80 clocks per object.
- **Fixed costs per frame.**
  - The picture's restore: 7,680 phrases, a new row each way, about 115,000 clocks with R = 5 (a fifth of a frame).
  - The OP's fetch of the picture: about 23,000 clocks.

Most sprites per VBL count, with R = 5 (R = 3 to 7 in brackets):

| Test | 1 VBL | 5 VBL | Clocks a sprite |
|---|---|---|---|
| Bullets 8x8, GPU | 1174 (914-1549) | 7653 | 328 |
| Bullets, 68000 blitter | 423 (365-488) | 2757 | 911 |
| Bullets, CPU | 458 | 2989 | 841 |
| Swarm 16x16, GPU | 437 (333-597) | 2852 | 881 |
| Swarm, 68000 blitter | 263 | 1716 | 1464 |
| Swarm, CPU | 273 | 1782 | 1410 |
| Big 32x32, GPU | 137 (103-191) | 897 | 2800 |
| Big, 68000 blitter | 113 | 742 | 3383 |
| Big, CPU | 92 | 602 | 4167 |
| Masked 16x16, GPU | 437 (333-597) | 2854 | 880 |
| Masked 16, 68000 blitter | 263 | 1717 | 1463 |
| Masked 16, CPU | 190 | 1242 | 2022 |
| Masked 64x64, GPU | 38 (29-54) | 254 | 9893 |
| Masked 64, 68000 blitter | 36 | 239 | 10476 |
| Masked 64, CPU | 18 | 120 | 20865 |
| OP (line limit, any frame rate) | bullets 134-178, swarm 288, big 136, masked 16 368, masked 64 44 | | |

The CPU tests agree with Virtual Jaguar to within about 10-35%. The model is lower because it charges the picture's
restore and the OP's bus time, which Virtual Jaguar doesn't.

### Against the STE and the A500 (each machine's fastest)

| Test | STE (Hatari) 1 / 5 VBL | A500 (FS-UAE) 1 / 5 VBL | Jaguar (BigPEmu, GPU) 1 / 5 VBL | Jaguar (theory, R = 5) |
|---|---|---|---|---|
| Bullets 8x8 | 656 / 4121 (blitter, HOG) | 457 / 2950 (blitter, nice) | 1439 / 9999+ | 1174 / 7653 |
| Swarm 16x16 | 352 / 2112 | 256 / 1632 | 416 / 3040 | 437 / 2852 |
| Big 32x32 | 72 / 480 | 120 / 712 | 104 / 792 | 137 / 897 |
| Masked 16x16, 16 colours | 24 / 192 (4 planes) | 32 / 216 (4 planes) | 424 / 3048 (8 bits: 256 colours) | 437 / 2854 |
| Masked 64x64, 16 colours | 0 / 10 (4 planes) | 4 / 32 (4 planes) | 28 / 200 | 38 / 254 |

## What it shows

- **The Jaguar's sprite blits are bound by DRAM rows, not bus width.** The source and the screen sit in different
  rows, so every phrase pays two row changes: about 17-21 clocks a phrase, near half the bus's peak. In BigPEmu
  bullets reach about 2.2x the STE's best at 1 VBL, and at 1 VBL the A500 still beats the Jaguar on 32x32 one-colour
  wasps (120 against 104: the picture's restore). Masked multicolour sprites are where the chunky 8-bit screen and the
  64-bit bus pay: about 16-20x the STE's 4-plane counts.
- **The feeder matters as much as the blitter.** The 68000 needs about 560-630 clocks to set up a blit, more than an
  8x8 blit takes. The GPU's few dozen make it about 4x faster for bullets in BigPEmu (1439 against 351); by 64x64 the
  blit is everything and the two are level (28 each).
- **The OP is cheap to drive but runs out per line.** The GPU builds about 6,000 objects a frame, but crowded lines
  limit it: about 150 bullets where they bunch at the emitters, 288 wasps. The count doesn't fall with the frame rate:
  it either fits or breaks up. A real game would mix the two, with the OP for the picture and big sprites and the
  blitter for the swarm.
- **Restoring the picture costs about a fifth to a third of a frame** (row changes again). The OP tests don't pay it;
  restoring each sprite's box instead would help most at 1 VBL.

## Files

| File | What it is |
|---|---|
| `hsjag.py` | The generator: tests, data, the 68000 runner, the GPU's blit feeder and OP list builder; writes `hsjag.s`. It imports `../fx_hsprite.py` and `../fx_hsmask.py` (the STE's frames) and `font8.py` (BlitBench's `amiga/`, `../../LINES/amiga` here). |
| `jag.inc` | The registers and values used, from the Technical Reference (no SDK files). |
| `build.py`, `mkabs.py`, `mkrom.py` | The build, the ABS header, the cartridge. |
| `model.py` | The theory above. |
| `simchk.py` | Checks a screen dump against the drawing done in Python. |
| `tools/` | The headless Virtual Jaguar runner used for the measurements and checks (it builds against Virtual Jaguar 2.1.3's core, GPL; see `tools/build_vjhead.sh`). |

Each test's drawing was checked pixel for pixel against `simchk.py` in Virtual Jaguar, with frame 0 held at level 0.
The OP tests were checked by their screenshots.
