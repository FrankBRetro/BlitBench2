#!/bin/sh
# FXLAB - an Atari STE rolling demo of blitter tricks. (C) 2026 Francis C Bullen - MIT licence
#   ./run.sh          STE, 2MB: this folder is GEMDOS drive C:, FXLAB.PRG autostarts
#   ./run.sh build    rebuild FXLAB.PRG first (python3 + numpy + Pillow, rmac), then as ./run.sh
#   ./run.sh fire     FXFIRE.PRG: only the fire effects, round and round (./run.sh fire build: rebuild it first)
# In FXLAB: Space the next effect, Esc quits.
# Environment: HATARI=/path/to/hatari  TOS=/path/to/tos.img  RMAC=/path/to/rmac  HATARI_OPTS="--zoom 2"
set -e
cd "$(dirname "$0")"
HATARI=${HATARI:-$(command -v hatari 2>/dev/null || true)}
[ -z "$HATARI" ] && [ -x /Applications/Hatari.app/Contents/MacOS/Hatari ] && HATARI=/Applications/Hatari.app/Contents/MacOS/Hatari
[ -z "$HATARI" ] && [ -x /Applications/Hatari.app/Contents/MacOS/hatari ] && HATARI=/Applications/Hatari.app/Contents/MacOS/hatari
[ -z "$HATARI" ] && HATARI=$(find "$HOME/vibe/hatari" -path '*Hatari.app/Contents/MacOS/*' -type f -perm -u+x 2>/dev/null | head -1)
PRG=FXLAB.PRG
if [ "$1" = fire ]; then PRG=FXFIRE.PRG; shift; fi
if [ "$1" = build ]; then
  RMAC=${RMAC:-$(command -v rmac 2>/dev/null || true)}
  [ -z "$RMAC" ] && { echo "rmac not found: RMAC=/path/to/rmac ./run.sh build"; exit 1; }
  if [ $PRG = FXFIRE.PRG ]; then ONLY="Fire,Water" FXS=fxfire.s python3 gen_demo.py && "$RMAC" -px -o FXFIRE.PRG fxfire.s
  else python3 gen_demo.py && "$RMAC" -px -o FXLAB.PRG fxlab.s; fi
  shift
fi
[ -z "$HATARI" ] && { echo "Hatari not found: HATARI=/path/to/hatari ./run.sh"; exit 1; }
exec "$HATARI" --machine ste --memsize 2 --monitor rgb --fast-boot true ${TOS:+--tos "$TOS"} \
     --harddrive "$PWD" --auto "C:\\$PRG" "$@" $HATARI_OPTS
