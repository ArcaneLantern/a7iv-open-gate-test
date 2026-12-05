#!/bin/bash
# Sony A7 IV (firmware 6.02): put back cardspeed400_a7iv_v1 (tiered <= 400 Mbps V30/V60 cap).
# OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL HARDWARE.
VERSION="2.1"
printf '\033]0;%s\007' "A7 IV put back cardspeed400 - kit $VERSION"
echo "==== A7 IV put back cardspeed400 (cardspeed400_a7iv_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --cardspeed400-putback "$@"
