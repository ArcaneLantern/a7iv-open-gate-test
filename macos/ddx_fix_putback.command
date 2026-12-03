#!/bin/bash
# Sony A7 IV (firmware 6.02): put back the open-gate dead/hot-pixel fix (ddxbase_a7iv_v1, Issue #18).
# Restores the single commit word at 0x7d9ea4 FIRST, then zeroes the cave at 0xb10f40.
VERSION="2.1"
printf '\033]0;%s\007' "A7 IV put back dead/hot-pixel fix - kit $VERSION"
echo "==== A7 IV put back dead/hot-pixel fix (ddxbase_a7iv_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --ddx-fix-putback "$@"
