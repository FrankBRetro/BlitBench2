#!/bin/sh
# HSAMI - FXLAB's halftone sprite tests on the A500, to compare with the STE's (FXHS1.TXT, FXHS2.TXT).
# (C) 2026 Francis C Bullen - MIT licence
#   ./run.sh          the A500 in FS-UAE (ECS Agnus, Kickstart 1.3, 1 MB chip + 512K slow, cycle-exact): the tests run
#                     (each blitter test also copper-driven: the blits a copper list, no CPU waits)
#                     by themselves (right button: the next test; left: quit); at the end the results, written to
#                     runami/HSAMI.TXT - then close the window
#   ./run.sh build    build runami/HSAMI (python3 + numpy, rmac: RMAC=/path/to/rmac)
# Environment: FSUAE=/path/to/fs-uae  KICK=/path/to/kick13.rom (default ../../LINES/amiga/kick/kick13.rom: your own
# copy, never in the repository)
set -e
cd "$(dirname "$0")"
build() {
  RMAC=${RMAC:-$(command -v rmac 2>/dev/null || true)}
  [ -z "$RMAC" ] && [ -x "$HOME/vibe/jaguar/jaguar-sdk/tools/bin/rmac" ] && RMAC=$HOME/vibe/jaguar/jaguar-sdk/tools/bin/rmac
  if [ -z "$RMAC" ]; then
    [ -f runami/HSAMI ] && { echo "rmac not found (RMAC=/path/to/rmac to rebuild): the program already built"; return 0; }
    echo "rmac not found: RMAC=/path/to/rmac ./run.sh build"; exit 1
  fi
  export RMAC
  python3 build.py
}
case "${1:-}" in
  build) build; exit 0 ;;
esac
[ -f runami/HSAMI ] || build
[ -z "$FSUAE" ] && for f in "$(command -v fs-uae 2>/dev/null)" /Applications/FS-UAE.app/Contents/MacOS/fs-uae \
    "$HOME/Applications/FS-UAE.app/Contents/MacOS/fs-uae" \
    "/Applications/FS-UAE Launcher.app/Contents/FS-UAE.app/Contents/MacOS/fs-uae"; do
  [ -n "$f" ] && [ -x "$f" ] && { FSUAE="$f"; break; }
done
[ -z "$FSUAE" ] && { echo "FS-UAE not found: FSUAE=/path/to/fs-uae ./run.sh"; exit 1; }
KICK=${KICK:-$PWD/../../LINES/amiga/kick/kick13.rom}
[ -f "$KICK" ] || { echo "Kickstart 1.3 not found at $KICK (KICK=/path/to/kick13.rom)"; exit 1; }
D=$(date '+%Y-%m-%d %H:%M:%S.00')
chmod 755 runami/HSAMI; printf -- '----rwed %s\n' "$D" > runami/HSAMI.uaem
printf -- '----rwed %s\n' "$D" > runami/s/startup-sequence.uaem
{ echo '[fs-uae]'; echo 'amiga_model = A500'; echo "kickstart_file = $KICK"
  echo 'chipset = ecs_agnus'; echo 'chip_memory = 1024'; echo 'slow_memory = 512'; echo 'accuracy = 1'
  echo 'uae_cpu_cycle_exact = true'; echo 'uae_blitter_cycle_exact = true'
  echo "hard_drive_0 = $PWD/runami"; echo 'hard_drive_0_label = HSAMI'; echo 'floppy_drive_0 ='
  echo 'automatic_input_grab = 0'; } > runami/hsami.fs-uae
echo "FS-UAE: HSAMI (the tests run by themselves; at the end the results, saved as runami/HSAMI.TXT: then close the window)"
exec "$FSUAE" runami/hsami.fs-uae
