#!/bin/bash
# Sony A7 IV (firmware 6.02): switch temporal 3DNR (nrvoff_v1), spatial CamNrs + high-ISO limiter LIM28 (nrslim28off_v1) OFF in coprocessor RAM.
# LIM28 (S_LIM28_ONOFF 0x1a3918b) is offline-emulated on 6.02 — NOT YET RUN ON PHYSICAL A7 IV HARDWARE.
# Put back with nr_off_all_putback.command or a 10-second cold boot (battery out).
VERSION="2.2"
printf '\033]0;%s\007' "A7 IV noise reduction + LIM28 off (full NR off) - kit $VERSION"
echo "==== A7 IV noise reduction + LIM28 off (full NR off), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --nr-off-only --nr-off --lim28-off "$@"
