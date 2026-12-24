#!/bin/bash
# Sony A7 IV (firmware 6.02): tiered <= 400 Mbps V30/V60 card-speed cap (cardspeed400_a7iv_v1).
# OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL HARDWARE.
# Writes TEMPORARY bytes into libmpr.so in camera RAM (2 code sites + 8 data table bytes).
# Put back with cardspeed400_putback.command or a 10-second cold boot (battery out).
VERSION="2.1"
printf '\033]0;%s\007' "A7 IV cardspeed400 (<= 400 Mbps on V30/V60) - kit $VERSION"
echo "==== A7 IV cardspeed400 (cardspeed400_a7iv_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --cardspeed400-only "$@"
