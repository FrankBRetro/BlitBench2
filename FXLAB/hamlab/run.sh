#!/bin/sh
# HAMLAB in FS-UAE, at the machine's own speed: the HAM cube, the hall of mirrors (raw, then the value planes only),
# the moire, the odd / even plane shift - each about 8 seconds, in turn. Right mouse button: the next effect now;
# left button: quit.
#   ./run.sh         HAM6: an A500 (68000, OCS, Kickstart 1.3, 512K chip + 512K slow), cycle-exact
#   ./run.sh aga     HAM8: an A1200 (68020, AGA, FMODE 3), Kickstart 3.1 (KICK3=, default ../../LINES/amiga/kick/
#                    kick31.rom: your own copy, never in the repository); without one, FS-UAE's AROS replacement ROM
#   ./run.sh build   build run6/HAM6 and run8/HAM8 (python3, rmac: RMAC=/path/to/rmac)
# Environment: FSUAE=/path/to/fs-uae  KICK=/path/to/kick13.rom (default: ../../LINES/amiga/kick/kick13.rom)
set -e
cd "$(dirname "$0")"
KICK=${KICK:-$PWD/../../LINES/amiga/kick/kick13.rom}
[ -z "$KICK3" ] && [ -f "$PWD/../../LINES/amiga/kick/kick31.rom" ] && KICK3=$PWD/../../LINES/amiga/kick/kick31.rom
build() {
  if [ -z "$RMAC" ] && ! command -v rmac >/dev/null 2>&1; then
    if [ -f run6/HAM6 ] && [ -f run8/HAM8 ]; then echo "rmac not found (RMAC=/path/to/rmac to rebuild): the programs already built"; return 0; fi
    echo "rmac not found: RMAC=/path/to/rmac ./run.sh build"; exit 1
  fi
  python3 build.py
}
findfs() {
  [ -n "$FSUAE" ] && return
  for f in "$(command -v fs-uae 2>/dev/null)" /Applications/FS-UAE.app/Contents/MacOS/fs-uae \
           "$HOME/Applications/FS-UAE.app/Contents/MacOS/fs-uae" \
           "/Applications/FS-UAE Launcher.app/Contents/FS-UAE.app/Contents/MacOS/fs-uae"; do
    [ -n "$f" ] && [ -x "$f" ] && { FSUAE="$f"; return; }
  done
  echo "FS-UAE not found: FSUAE=/path/to/fs-uae ./run.sh"; exit 1
}
case "${1:-}" in
  build) build; exit 0 ;;
  aga) N=8 ;;
  *) N=6 ;;
esac
[ -f run$N/HAM$N ] || build
findfs
D=$(date '+%Y-%m-%d %H:%M:%S.00')
chmod 755 run$N/HAM$N; printf -- '----rwed %s\n' "$D" > run$N/HAM$N.uaem
printf -- '----rwed %s\n' "$D" > run$N/s/startup-sequence.uaem
{
  echo '[fs-uae]'
  if [ $N = 8 ]; then
    echo 'amiga_model = A1200'
    [ -n "$KICK3" ] && echo "kickstart_file = $KICK3"
    echo 'chip_memory = 2048'
  else
    [ -f "$KICK" ] || { echo "Kickstart 1.3 not found at $KICK (KICK=/path/to/kick13.rom)" >&2; exit 1; }
    echo 'amiga_model = A500'
    echo "kickstart_file = $KICK"
    echo 'chip_memory = 512'
    echo 'slow_memory = 512'
    echo 'accuracy = 1'
    echo 'uae_cpu_cycle_exact = true'
    echo 'uae_blitter_cycle_exact = true'
  fi
  echo "hard_drive_0 = $PWD/run$N"
  echo 'hard_drive_0_label = HAMLAB'
  echo 'floppy_drive_0 ='
  echo 'automatic_input_grab = 0'
} > run$N/hamlab.fs-uae
echo "FS-UAE: HAM$N (right button: the next effect; left button: quit, then close the window)"
exec "$FSUAE" run$N/hamlab.fs-uae
