"""The transition's dissolve: after each of its 10 steps the screen is ANDed with a 4 x 4 Bayer halftone keeping fewer
pixels each time (16 levels; the last step keeps none), so the tile rotation wipes the screen.
(C) 2026 Francis C Bullen - MIT licence"""
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
NSTEP = 10
def thr(n): return (16 * (n + 1) + NSTEP // 2) // NSTEP          # step n: the Bayer cells below this cleared
def words():
    """10 x 16 halftone words (the rows 0-15; the 4 x 4 cell repeated)"""
    v = []
    for n in range(NSTEP):
        for r in range(16):
            w = 0
            for x in range(16):
                if BAYER[r & 3][x & 3] >= thr(n): w |= 0x8000 >> x
            v.append(w)
    return v
assert thr(NSTEP - 1) == 16
