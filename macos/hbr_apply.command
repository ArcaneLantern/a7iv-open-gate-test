#!/bin/bash
# Sony A7 IV (firmware 6.02): apply higher bitrates (200/300 Mbps for 40 4K Long-GOP profiles, hbr_a7iv_v1; offline-emulated only, NOT yet run on physical A7 IV hardware).
# Works standalone or with 3840x2560 open gate; refuses cleanly if 5.7K/6.9K/beyond-5.7K is applied. Use a fast SD card (V60/V90) or CFexpress Type A.
# WRITES TEMPORARY bytes into camera memory only (not firmware, not settings). Put back with hbr_putback.command or a 10-second cold boot.
VERSION="2.1"
printf '\033]0;%s\007' "A7 IV higher bitrates 200/300 Mbps - kit $VERSION"
echo "==== A7 IV higher bitrates 200/300 Mbps (hbr_a7iv_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --hbr-only "$@"
