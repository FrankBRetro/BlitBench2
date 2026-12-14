#!/bin/sh
# Launch BLTBNCH2.PRG in Hatari: this folder is GEMDOS drive C:, BLTBNCH2.PRG autostarts.
#   ./run.sh          STE, 2MB (blitter)
#   ./run.sh megast   Mega ST, 2MB (blitter, no STE extras)
#   ./run.sh st       plain ST (2MB: the program needs more than 1MB), no blitter (CPU only: CPU*)
#   ./run.sh falcon   Falcon030, 4MB, ST low resolution through VIDEL (needs a Falcon TOS 4.0x: TOS=/path/to/tos404.img)
#   ./run.sh build    rebuild BLTBNCH2.PRG first (python3 + rmac), then as ./run.sh
#                     (FXONLY=1 ./run.sh build: only FXLAB's effects in the report - 72 runs, 3 pages)
#   FAST=0 ./run.sh report                    the report at normal speed (default: fast-forward, max frameskip)
#   ./run.sh show [ste|megast|st|falcon]     the shaded fills, each with a page of text first (Esc quits)
#   ./run.sh report [ste|megast|st|falcon]   the benchmark report straight away (BLTBNCH2.PDF, ~30 min), then Hatari quits
#   ./run.sh trace    STE, logging every blit to trace.txt (Hatari --trace blitter: big, run it briefly)
#   ./run.sh debug    STE, BLTBNCHT.PRG: the self-driving test (fast-forward, ~2 min, no keys needed). It steps
#                     through CPU / blitter / smudge at 40, 160 and 255 lines and the cube's, torus's and road's 4 fills, a screenshot of each step to
#                     dbg/shotN.png; any CPU exception (the test build catches them itself) or a hang stops it with the instruction history,
#                     registers and stack in dbg/console.txt and the screen in dbg/crash.png (or hang.png).
#                     Then Hatari quits by itself.   ./run.sh debug-st  the same on a plain ST, no blitter
# Environment: HATARI=/path/to/hatari  TOS=/path/to/tos.img (autostart needs TOS 1.04+ or EmuTOS; without TOS=,
# Hatari's configured TOS is used)  RMAC=/path/to/rmac  HATARI_OPTS="--zoom 2"
# Keys in BlitBench 2: up/down (or +/-) one line more/fewer, right/left ten, B: CPU -> blitter -> smudge,
# C: the lines / the cube / the torus / the road / the full-screen fill, F: the fill (span / XOR / stencil / pattern /
# block, CPU / blitter), Z: big, L: live, V: frame sync,
# R: the benchmark report (BLTBNCH2.PDF, ~30 min), Esc/Q quit.
set -e
cd "$(dirname "$0")"
HATARI=${HATARI:-$(command -v hatari 2>/dev/null || true)}
[ -z "$HATARI" ] && [ -x /Applications/Hatari.app/Contents/MacOS/Hatari ] && HATARI=/Applications/Hatari.app/Contents/MacOS/Hatari
[ -z "$HATARI" ] && [ -x /Applications/Hatari.app/Contents/MacOS/hatari ] && HATARI=/Applications/Hatari.app/Contents/MacOS/hatari
[ -z "$HATARI" ] && HATARI=$(find "$HOME/vibe/hatari" -path '*Hatari.app/Contents/MacOS/*' -type f -perm -u+x 2>/dev/null | head -1)
[ -z "$HATARI" ] && { echo "Hatari not found: HATARI=/path/to/hatari ./run.sh"; exit 1; }
build() {
  RMAC=${RMAC:-$(command -v rmac 2>/dev/null || true)}
  [ -z "$RMAC" ] && { echo "rmac not found: RMAC=/path/to/rmac ./run.sh build"; exit 1; }
  python3 gen.py && "$RMAC" -p -o BLTBNCH2.PRG lines.s
}
run() {   # machine memsize [extra options]
  m=$1; mem=$2; shift 2
  exec "$HATARI" --machine "$m" --memsize "$mem" --monitor rgb --fast-boot true ${TOS:+--tos "$TOS"} --natfeats yes \
       --harddrive "$PWD" --auto 'C:\BLTBNCH2.PRG' "$@" $HATARI_OPTS
}
debug() {   # the self-driving test under Hatari's debugger (hooks: move.w #$a0xx,d7 in BLTBNCHT.PRG)
  D="$PWD/dbg"; mkdir -p "$D"; [ -d "$D/old" ] || mkdir "$D/old"
  for f in "$D"/*.png "$D"/console.txt; do [ -e "$f" ] && mv "$f" "$D/old/"; done
  H='$3e3c'
  { echo 'history cpu 512'
    n=0; while [ $n -lt 22 ]; do
      echo "b (pc).l = ${H}a100 && d6 = $n :trace :quiet :file $D/shot$n.ini"
      printf 'screenshot %s\nm mode\nm nlines\nm vblper\n' "$D/shot$n.png" > "$D/shot$n.ini"
      n=$((n+1)); done
    echo "b (pc).l = ${H}a0ee :file $D/crash.ini"
    echo "b (pc).l = ${H}a0ff :file $D/end.ini"
    echo "b VBL = 40000 :file $D/hang.ini"
  } > "$D/start.ini"
  printf 'echo "=== CRASH: exception (d6 = its vector) ==="\nhistory 300\nr\nm a7\nm mode\nm nlines\nscreenshot %s\nquit 1\n' "$D/crash.png" > "$D/crash.ini"
  printf 'echo "=== HANG: VBL 40000 reached ==="\nhistory 300\nr\nscreenshot %s\nquit 2\n' "$D/hang.png" > "$D/hang.ini"
  printf 'echo "=== END: all steps done ==="\nquit 0\n' > "$D/end.ini"
  if [ "$1" = debug-st ]; then M="st"; MEM=4; X="--blitter false"; else M=ste; MEM=4; X=""; fi
  echo "BLTBNCHT.PRG on $M: about a minute (fast-forward). Output: dbg/console.txt, dbg/*.png"
  "$HATARI" --machine $M --memsize $MEM --monitor rgb --fast-boot true ${TOS:+--tos "$TOS"} $X \
       --harddrive "$PWD" --auto 'C:\BLTBNCHT.PRG' --confirm-quit false --fast-forward true --sound off \
       --parse "$D/start.ini" $HATARI_OPTS < /dev/null 2>&1 | tee "$D/console.txt"
  ls -l "$D"/*.png 2>/dev/null
}
report() {   # the benchmark report straight away, then Hatari quits (BLTBNCH2.PDF): machine as 'run'
  D="$PWD/dbg"; mkdir -p "$D"
  printf 'R\r\n' > BLTBNCHR.INF
  printf 'b (pc).l = $3e3ca0fe :file %s\n' "$D/report_end.ini" > "$D/report_start.ini"
  printf 'echo "=== the report written: BLTBNCH2.PDF ==="\nquit 0\n' > "$D/report_end.ini"
  MEM=4; case "$1" in megast) M=megast; X="";; st) M=st; X="--blitter false";; falcon) M=falcon; MEM=4; X="";; *) M=ste; X="";; esac
  if [ "${FAST:-${WARP:-1}}" = 0 ]; then SP="normal speed"; else SP="fast-forward, max frameskip"; fi   # (FAST=0 or WARP=0: normal speed)
  echo "BlitBench 2 on $M: the report ($SP: the figures are the emulated machine's either way), then Hatari quits"
  "$HATARI" --machine $M --memsize $MEM --monitor rgb --fast-boot true ${TOS:+--tos "$TOS"} --natfeats yes $X \
       --harddrive "$PWD" --auto 'C:\BLTBNCH2.PRG' --confirm-quit false --parse "$D/report_start.ini" \
       $( [ "${FAST:-${WARP:-1}}" = 0 ] || echo --fast-forward true --frameskips 8 ) $HATARI_OPTS \
       < /dev/null 2>&1 | tail -3
  rm -f BLTBNCHR.INF
  ls -l BLTBNCH2.PDF
}
show() {   # the shaded fills' show: each on the cube and the torus, a page of text first (BLTBNCHS.INF while it runs)
  MEM=4; case "$1" in megast) M=megast; X="";; st) M=st; X="--blitter false";; falcon) M=falcon; MEM=4; X="";; *) M=ste; X="";; esac
  printf 'S\r\n' > BLTBNCHS.INF
  "$HATARI" --machine $M --memsize $MEM --monitor rgb --fast-boot true ${TOS:+--tos "$TOS"} --natfeats yes $X \
       --harddrive "$PWD" --auto 'C:\BLTBNCH2.PRG' $HATARI_OPTS
  rm -f BLTBNCHS.INF
}
case "${1:-}" in
  report) report "${2:-ste}" ;;
  show)   show "${2:-ste}" ;;
  ""|ste)  run ste 4 ;;
  megast)  run megast 4 ;;
  st)      run st 4 --blitter false ;;
  falcon)  run falcon 4 ;;
  build)   build; run ste 4 ;;
  trace)   run ste 4 --trace blitter --trace-file "$PWD/trace.txt" ;;
  debug|debug-st) debug "$1" ;;
  *) sed -n '2,20p' "$0"; exit 1 ;;
esac
