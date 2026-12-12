# `xml3x2_v1` — A7 IV 6.02 Scoped 3:2 XML Sidecar & Long-GOP AVC Level Fix

> **Status: 4K NTSC (`3840x2560`) apply + read-only check hardware-confirmed on A7 IV 6.02 (`@garethnunns`, PR #21); put-back (level 38), 5.7K/6.9K, and PAL modes are offline-emulated only (not yet run on physical A7 IV hardware).**
> The full mechanism is also hardware-proven on Sony ZV-E1 2.02 (`ArcaneLantern/zve1-open-gate-test#35`).

RAM-only `libmpr.so` polish step for open-gate recordings on the Sony A7 IV (ILCE-7M4, firmware 6.02).

## What It Fixes

With standard open-gate steps (`ogfile2560_hs_s_v2`, `ogfile57r300m1_v4`, `ogfile69r300m1_v4`, beyond-5.7K), the MP4 container headers (`tkhd`, `stsd`, `PROF`) already report the true open-gate size, but two metadata outputs in `libmpr.so` still assumed stock 16:9:

1. **Sony NRT XML sidecar (`M01.XML` and embedded NRT metadata):** still wrote `pixel="3840" numOfVerticalLine="2160" aspectRatio="16:9"`, which causes Sony Catalyst Browse / Catalyst Prepare and gyro-stabilization tools to read a wrong aspect ratio.
2. **Long-GOP XAVC S `avcC` level (`0x222750`):** checked `height == 2160` (`b.eq`) instead of `height >= 2160` (`b.hs`), causing heights above `2160` (`2560`, `2880`, `3840`, `4096`, `4224`, `4288`) to fall back to H.264 Level `4.0` instead of `5.1` (`51`) / `5.2` / `6.0`.

## How `xml3x2_v1` Works (All 33MP Open-Gate Modes)

All writes live in `libmpr.so` RAM only (zero overlap with any `ogfile*` or `hevc25` patch):

- **Scoped 84-byte AArch64 cave at `0x6e1c0..0x6e214`** (inside 4 whole 24-byte `R_AARCH64_ABS64` records `0x6e1c0..0x6e220` in `.rela.dyn`), hooked by a single branch at `0x252fdc` in `NrtMetaWrapper::Init`:
  - Triggers **only** when stock `[x20,#0x5c..0x5e]` is `3840x2160` **and** live `g_videoParamComb[0]` (`0x2d32bc`) has `height > 2160`.
  - Dynamically reads live `(width, height)` from `g_videoParamComb[0]`, so it accurately reports `3840x2560` (4K open gate), `5760x3840` (5.7K open gate), `6912x2880` (6.9K), and beyond-5.7K (`5760x4224`..`6528x4288`) — and clears `b_aspectValid = 0` so no bogus `aspectRatio="16:9"` attribute is written.
  - Leaves `1280x720`, `1920x1080`, `4096x2160`, `7680x4320`, and stock `3840x2160` 100% untouched.
  - Codec key validator (`0x2504fc`) runs before the hook on stock `videoInfo` and succeeds; Gyroflow `<Device>` XML metadata is untouched.
- **Long-GOP AVC level fix at `0x222750`:** `b.eq` -> `b.hs` (`0x20040054` -> `0x22040054`) so heights `> 2160` select the proper 4K+ level (`L5.1` at 24/25/30p; `L5.2` / `L6.0` at higher rates/sizes), leaving `<= 2160` (`1080p` L4.1/4.2, `720p` L4.0) untouched.
- **Scope & codec level notes:**
  - `VideoFrame videoCodec` in `M01.XML` (e.g. `AVC100_3840_2160_H422P@L51`) intentionally stays `..._3840_2160_...`: only `VideoLayout` (`pixel`, `numOfVerticalLine`, `b_aspectValid`) is in scope.
  - `CalcCodecLevel` outputs `avcC` **L5.1** at 24/25/30p (matching Sony ZV-E1 and playing cleanly on A7 IV hardware). Note that `3840x2560` is `38,400` macroblocks per frame, which exceeds H.264 Level 5.1/5.2's strict `36,864` `MaxFS` limit (strict spec would be SPS `6.0`).
- **Safe commit / rollback order:** `level37` writes the cave first, AVC level second, and hook `0x252fdc` **last**. `level38` restores hook `0x252fdc` **first**, then AVC level and cave. `level36` is read-only.

## Usage

Apply standalone or combine with any open-gate state (`--xml3x2`):

```bash
python windows/tools/camera_tests/CT6_memory_read_check/open_gate_apply.py --xml3x2-check
python windows/tools/camera_tests/CT6_memory_read_check/open_gate_apply.py --xml3x2-only
python windows/tools/camera_tests/CT6_memory_read_check/open_gate_apply.py --xml3x2-putback
python windows/tools/camera_tests/CT6_memory_read_check/open_gate_apply.py --ntsc --xml3x2
```

Or use `macos/xml3x2_apply.command` / `macos/xml3x2_putback.command` (macOS) or `windows/xml3x2_apply.cmd` / `windows/xml3x2_putback.cmd` (Windows).

## Verification Status

### Offline Unicorn Emulation (7/7 suites PASS)
Recorded in `emulation_result_xml3x2.txt` (`build_xml3x2.py` against A7 IV 6.02 `libmpr.so` `1a7a8007...`):
- `NrtMetaWrapper::Init` across 25 modes (`stock`, `3840x2560`, `5760x3840`, `6912x2880`, `6528x4288` x `720p`/`1080p`/`3840x2160`/`4096x2160`/`7680x4320`)
- `CalcCodecLevel` across 38 cases (`720p` L4.0, `1080p` L4.1/L4.2, `2160`/`2560`/`2880`/`3840`/`4288` x 7 frame rates)
- Compiled helper ELFs (`level36` check, `level37` apply cave-first/hook-last, idempotency, `level38` putback hook-first bit-exact stock, 58/58 1-bit guard/site refusals with 0 writes, 16/16 write-failure rollbacks)

### Physical A7 IV 6.02 Confirmation (`@garethnunns`, NTSC, macOS)
Confirmed on a physical Sony A7 IV (`6.02`, NTSC, macOS, one USB session):
- **Read-only check (`level 36`):** verdict `READY` (all 7 guards matched, all 8 sites stock).
- **Apply (`--xml3x2` with 4K open gate `3840x2560`, step 9 of 10):**
  - XAVC HS 4K 23.98p (`3840x2560` HEVC): `M01.XML` `VideoLayout` updated to `pixel="3840" numOfVerticalLine="2560"` (no bogus `aspectRatio="16:9"`).
  - XAVC S 4K 23.98p 100M 4:2:2 10-bit (`3840x2560` H.264): `M01.XML` `VideoLayout` updated to `3840x2560` and MP4 stream reported `H.264 High 4:2:2@L5.1` (instead of L4.0).
  - Standalone `--xml3x2-only` with no open gate applied (XAVC S 4K 140M 23.98p): stock `3840x2160` `16:9` `M01.XML` and MP4 stream left untouched.

### Still Untested on Physical A7 IV Hardware
- **Put-back (`level 38`, `--xml3x2-putback`):** not yet run on a physical A7 IV (a cold boot was used to return to stock; `level 38` is offline-emulated and hardware-proven on ZV-E1 2.02).
- **5.7K (`5760x3840`), 6.9K (`6912x2880`), beyond-5.7K, and PAL modes:** offline-emulated only on A7 IV.
- The identical mechanism (including put-back) was also hardware-proven on a PAL ZV-E1 2.02 (`ArcaneLantern/zve1-open-gate-test#35`): open-gate `3840x2560` wrote `<VideoLayout pixel="3840" numOfVerticalLine="2560"/>` (no bogus `16:9`, `<Device>` intact) + `avcC` L5.1, while stock `1080p` stayed `1920x1080 16:9` L4.1 untouched.
