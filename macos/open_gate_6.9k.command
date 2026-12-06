#!/bin/bash
# 6.9K open gate for the Sony A7 IV (firmware 6.02): 6912x2880 (2.4:1), the whole 3:2 sensor area squeezed vertically (rows reduced 1.6 times), for 1.6x anamorphic lenses; 300 Mbps, no B pictures, file headers 6912x2880, rear screen 3:2, C3 cycle. The 300 Mbps encoder step has not run on a camera (--no-meta: the classic step that recorded, F908).
# Writes TEMPORARY settings into the camera's memory. A cold boot (battery out for 10 seconds) returns it to stock.
# Asks whether the camera is set to NTSC (24p) or PAL (25p, XAVC S 4K only), whether to switch noise reduction off (OFF/ALL), and whether to include the dead/hot-pixel fix (FIX).
# Extra options are passed on, e.g.  --ntsc  --pal  --nr-off  --nr-on  --nrv-off  --nrs-off  --lim28-off  --ddx-fix  --no-ddx-fix  --dsq-menu  --big6  --si  --si-hevc  --hevc25  --size  --replug  --dry-run  --selftest  --no-cycle  --no-lcd32  --old-lcd  --no-meta  --rate100
# Cold boot with the battery out before running, and set Proxy Recording to Off.
VERSION="2.2"
printf '\033]0;%s\007' "A7 IV open gate 6.9K - kit $VERSION"
echo "==== A7 IV open gate 6.9K, kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --size 6912x2880 "$@"
