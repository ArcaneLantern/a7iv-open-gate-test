#!/bin/bash
# Sony A7 IV (firmware 6.02): put back temporal 3DNR (nrvoff_v1) and spatial CamNrs (nrsoff_v1) to stock 0x00 bytes via level-17 helpers.
# Restores the temporal and spatial NR developer override bytes without needing a cold boot.
# A 10-second cold boot (battery out) also restores stock.
VERSION="2.2"
printf '\033]0;%s\007' "A7 IV put back noise reduction (temporal + spatial) - kit $VERSION"
echo "==== A7 IV put back noise reduction (temporal + spatial), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --nr-putback "$@"
