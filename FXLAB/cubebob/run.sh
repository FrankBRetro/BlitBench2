#!/bin/sh
# CUBEBOB - FXLAB's hall-of-mirrors cubes as masked bobs and as span rows, STE and A500. (C) 2026 Francis C Bullen - MIT
#   ./run.sh          STE in Hatari (this folder is GEMDOS drive C:, CUBEBOB.PRG autostarts): Space the next screen, Esc quit
#   ./run.sh ami      A500 in FS-UAE (ECS Agnus, Kickstart 1.3, 1 MB chip + 512K slow, cycle-exact): right button the next
#                     screen, left button quit
#   ./run.sh build    build CUBEBOB.PRG and runami/CUBEBOB (python3 + numpy, rmac: RMAC=/path/to/rmac)
# Environment: HATARI=  TOS=  FSUAE=  KICK=/path/to/kick13.rom (default ../../LINES/amiga/kick/kick13.rom: your own
# copy, never in the repository)
set -e
cd "$(dirname "$0")"
build() {
  RMAC=${RMAC:-$(command -v rmac 2>/dev/null || true)}
  [ -z "$RMAC" ] && [ -x "$HOME/vibe/jaguar/jaguar-sdk/tools/bin/rmac" ] && RMAC=$HOME/vibe/jaguar/jaguar-sdk/tools/bin/rmac
  if [ -z "$RMAC" ]; then
    if [ -f CUBEBOB.PRG ] && [ -f runami/CUBEBOB ]; then echo "rmac not found (RMAC=/path/to/rmac to rebuild): the programs already built"; return 0; fi
    echo "rmac not found: RMAC=/path/to/rmac ./run.sh build"; exit 1
  fi
  export RMAC
  python3 build_st.py && python3 build_ami.py
}
[ -f CUBE.PK ] && [ -f runami/CUBE.PK ] || python3 gen_files.py      # (the screens' files: rendered here, not in git)
case "${1:-}" in
  build) build; exit 0 ;;
  ami)
    [ -f runami/CUBEBOB ] || build
    [ -z "$FSUAE" ] && for f in "$(command -v fs-uae 2>/dev/null)" /Applications/FS-UAE.app/Contents/MacOS/fs-uae \
        "$HOME/Applications/FS-UAE.app/Contents/MacOS/fs-uae" \
        "/Applications/FS-UAE Launcher.app/Contents/FS-UAE.app/Contents/MacOS/fs-uae"; do
      [ -n "$f" ] && [ -x "$f" ] && { FSUAE="$f"; break; }
    done
    [ -z "$FSUAE" ] && { echo "FS-UAE not found: FSUAE=/path/to/fs-uae ./run.sh ami"; exit 1; }
    KICK=${KICK:-$PWD/../../LINES/amiga/kick/kick13.rom}
    [ -f "$KICK" ] || { echo "Kickstart 1.3 not found at $KICK (KICK=/path/to/kick13.rom)"; exit 1; }
    D=$(date '+%Y-%m-%d %H:%M:%S.00')
    chmod 755 runami/CUBEBOB; printf -- '----rwed %s\n' "$D" > runami/CUBEBOB.uaem
    printf -- '----rwed %s\n' "$D" > runami/s/startup-sequence.uaem
    { echo '[fs-uae]'; echo 'amiga_model = A500'; echo "kickstart_file = $KICK"
      echo 'chipset = ecs_agnus'; echo 'chip_memory = 1024'; echo 'slow_memory = 512'; echo 'accuracy = 1'
      echo 'uae_cpu_cycle_exact = true'; echo 'uae_blitter_cycle_exact = true'
      echo "hard_drive_0 = $PWD/runami"; echo 'hard_drive_0_label = CUBEBOB'; echo 'floppy_drive_0 ='
      echo 'automatic_input_grab = 0'; } > runami/cubebob.fs-uae
    echo "FS-UAE: CUBEBOB (right button: the next screen; left button: quit, then close the window)"
    exec "$FSUAE" runami/cubebob.fs-uae ;;
esac
[ -f CUBEBOB.PRG ] || build
HATARI=${HATARI:-$(command -v hatari 2>/dev/null || true)}
[ -z "$HATARI" ] && [ -x /Applications/Hatari.app/Contents/MacOS/Hatari ] && HATARI=/Applications/Hatari.app/Contents/MacOS/Hatari
[ -z "$HATARI" ] && [ -x /Applications/Hatari.app/Contents/MacOS/hatari ] && HATARI=/Applications/Hatari.app/Contents/MacOS/hatari
[ -z "$HATARI" ] && HATARI=$(find "$HOME/vibe/hatari" -path '*Hatari.app/Contents/MacOS/*' -type f -perm -u+x 2>/dev/null | head -1)
[ -z "$HATARI" ] && { echo "Hatari not found: HATARI=/path/to/hatari ./run.sh"; exit 1; }
exec "$HATARI" --machine ste --memsize 2 --monitor rgb --fast-boot true ${TOS:+--tos "$TOS"} \
     --harddrive "$PWD" --auto 'C:\CUBEBOB.PRG' "$@" $HATARI_OPTS
