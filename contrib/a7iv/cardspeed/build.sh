#!/bin/bash
# Build the three card-speed helper libraries (levels 18 check, 19 apply, 20 put back) for A7 IV 6.02 (design cardspeed_a7iv_v1).
# usage: build.sh PYTHON_WITH_ZIGLANG
# Run gen_cardspeed_a7iv.py first to generate expected_cardspeed_a7iv_v1.h.
set -e
PY="$1"; H="$(cd "$(dirname "$0")" && pwd)"
build_one() {
  local L="$1" OUT="$2"
  "$PY" -m ziglang cc -target aarch64-linux-gnu -std=gnu11 -O1 -Wall -Wextra -Werror -fPIC -shared -nostdlib -ffreestanding -fno-stack-protector -fno-builtin \
    -fno-asynchronous-unwind-tables -Wl,-soname,libJit.so -Wl,--no-undefined -Wl,-z,now -g0 -s -Wl,-z,max-page-size=4096 -DLEVEL=$L -I"$H" "$H/a7ivcardspeed.c" -o "$H/$OUT"
  echo "$(shasum -a 256 "$H/$OUT" | cut -c1-64) $(stat -f %z "$H/$OUT" 2>/dev/null || stat -c %s "$H/$OUT") $OUT"
}
build_one 18 "libJit_level18_cardspeed_a7iv_v1.so"
build_one 19 "libJit_level19_cardspeed_a7iv_v1.so"
build_one 20 "libJit_level20_cardspeed_a7iv_v1.so"
