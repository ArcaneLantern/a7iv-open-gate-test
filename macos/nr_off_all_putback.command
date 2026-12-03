#!/bin/bash
# Sony A7 IV (firmware 6.02): put back spatial CamNrs + high-ISO limiter LIM28 (nrslim28off_v1) and temporal 3DNR (nrvoff_v1) to stock 0x00 bytes.
# Restores all three NR switches (temporal, spatial, LIM28) via level-17 helpers.
# A 10-second cold boot (battery out) also restores stock.
VERSION="2.1"
printf '\033]0;%s\007' "A7 IV put back noise reduction + LIM28 - kit $VERSION"
echo "==== A7 IV put back noise reduction + LIM28, kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --nr-putback --nr-off --lim28-off "$@"
