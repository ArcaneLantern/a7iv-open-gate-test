#!/bin/bash
# Sony A7 IV (firmware 6.02): Sony's HOME function on the movie custom keys, so a key opens the Big 6 Home Screen (big6_v1).
# Then MENU > Setup > Custom Key (movie), a key other than C3 > HOME. NOT RUN ON A CAMERA YET.
# Writes TEMPORARY bytes into the camera's main-processor memory (one step). A cold boot (battery out for 10 seconds) returns it to stock.
VERSION="2.2"
printf '\033]0;%s\007' "A7 IV Big 6 Home Screen - kit $VERSION"
echo "==== A7 IV Big 6 Home Screen (big6_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --big6-only "$@"
