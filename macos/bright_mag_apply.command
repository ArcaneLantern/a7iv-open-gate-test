#!/bin/bash
# Sony A7 IV (firmware 6.02): unlock Focus Magnifier during Bright Monitoring (brightmag_a7iv_v1).
# OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL HARDWARE.
# Writes TEMPORARY bytes into appFw.so in camera RAM (0x37bb3e0).
# Put back with bright_mag_putback.command or a 10-second cold boot (battery out).
VERSION="2.1"
printf '\033]0;%s\007' "A7 IV Bright Monitoring Focus Magnifier - kit $VERSION"
echo "==== A7 IV Focus Magnifier during Bright Monitoring (brightmag_a7iv_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --brightmag-only "$@"
