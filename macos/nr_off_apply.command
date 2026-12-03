#!/bin/bash
# Sony A7 IV (firmware 6.02): switch movie temporal 3DNR (nrvoff_v1) and spatial CamNrs (nrsoff_v1) OFF in coprocessor RAM.
# Standalone or on top of an already-applied open-gate state (pass --nrv-off, --nrs-off or --lim28-off to pick individual stages).
# Put back with nr_off_putback.command or a 10-second cold boot (battery out).
VERSION="2.1"
printf '\033]0;%s\007' "A7 IV noise reduction off (temporal + spatial) - kit $VERSION"
echo "==== A7 IV noise reduction off (temporal + spatial), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --nr-off-only "$@"
