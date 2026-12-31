# NTSC 29.97p Open Gate & Real-Time Throughput Ceiling (A7 IV FW 6.02)

Unlock **full-sensor 7K-readout Open Gate at NTSC 29.97p (30fps)** on the Sony A7 IV (FW 6.02), with four smooth presets up to **`5376 × 3520`**.

Drive mode `0x880` reads the full 3:2 sensor (4688 rows, 31.68 ms) cleanly inside the 33.37 ms 29.97p frame window. Field testing across resolutions, frame rates, and codecs pinpoints the camera's real-time output ceiling at **567.1 – 573.8 MP/s** — every preset below that ceiling records smooth, zero-hold footage.

All presets are memory-only; `--undo` or a battery pull returns the camera to stock.

## Smooth NTSC 29.97p presets

| Size | Pixel aspect | Pixel rate | Sensor / Scaler / Encoder | Verified live (XAVC S 4K 30p 140M 4:2:2 10-bit) |
|---|---:|---:|---|---|
| `3840x2560` | 1.000 (3:2) | 294.6 MP/s | `ogsq880ntsc_v1` / `outsz2560_v1` / `ogfile2560_hs_s_30_v1` | Smooth, 0% holds (14 min / 25,320 frames) |
| `4992x3328` | 1.000 (3:2) | 497.9 MP/s | `og4992n880ntsc_v1` / `og4992cp_v1` / `ogfile4992_30_v1` | Smooth, 0% holds (matches stock 4K60 rate) |
| `5248x3456` | 1.012 | 543.6 MP/s | `og5248n880ntsc_v1` / `og5248cp_v1` / `ogfile5248_30_v1` | Smooth |
| `5376x3520` | 1.018 | **567.1 MP/s** | `og5376x3520n880ntsc_v1` / `og5376x3520cp_v1` / `ogfile5376x3520_30_v1` | **Smooth (highest rate below ceiling)** |

## Real-time throughput ceiling (`567.1 – 573.8 MP/s`)

| Mode | Resolution | Pixel rate | Codec / setting | Continuous motion |
|---|---|---:|---|---|
| NTSC 29.97p | `3840 × 2560` | 294.6 MP/s | XAVC S 4K 4:2:2 10-bit | Smooth (0% holds) |
| NTSC 29.97p | `4992 × 3328` | 497.9 MP/s | XAVC S 4K 4:2:2 10-bit | Smooth (0% holds) |
| NTSC 29.97p | `5248 × 3456` | 543.6 MP/s | XAVC S 4K 4:2:2 10-bit | Smooth |
| PAL 25.00p | `5760 × 3840` | 553.0 MP/s | XAVC S 4K 4:2:2 10-bit | Smooth |
| NTSC 29.97p | `5376 × 3520` | **567.1 MP/s** | XAVC S 4K 4:2:2 10-bit | **Smooth** |
| NTSC 29.97p | `5248 × 3648` | **573.8 MP/s** | XAVC S 4K 4:2:2 10-bit | **Stutters** |
| NTSC 29.97p | `5376 × 3584` | 577.5 MP/s | XAVC S 4K 4:2:2 10-bit | Stutters |
| PAL 25.00p | `6144 × 3968` | 609.5 MP/s | XAVC S 4K 4:2:2 10-bit | Severe stutter (39.7% holds) |
| NTSC 29.97p | `5760 × 3840` | 662.9 MP/s | XAVC S 4K 4:2:2 10-bit | Severe stutter (50.4% holds) |
| NTSC 29.97p | `5760 × 3840` | 662.9 MP/s | Forced HEVC (`hevc25_v1`) | Severe stutter |
| NTSC 29.97p | `5760 × 3840` | 662.9 MP/s | XAVC S-I 4K (All-Intra) | Severe stutter |

- **7K readout is not the bottleneck:** 31.68 ms readout fits cleanly inside 29.97p (33.37 ms); the limit is the downstream **567.1 – 573.8 MP/s** output pixel-rate ceiling.
- **Codec- and frame-rate-independent:** the same ceiling holds across PAL 25p, NTSC 29.97p, H.264 Long-GOP, HEVC, and All-Intra.
- **Motion-aware verification:** standard `ffmpeg` decode, frame hashes, PTS intervals, and RTMD `e518` all pass even during heavy frame holds; `verify_motion.py` catches holds directly via adjacent-frame luma MAD.

## Usage

Run from `windows/tools/camera_tests/CT6_memory_read_check/` with the kit's Python environment:

```bash
# Offline self-test (all 6 steps on the simulated camera)
python og_ntsc30p/apply_ntsc30p.py --size 4992x3328 --selftest

# Apply in one USB session (camera: NTSC, XAVC S 4K 30p 140M 4:2:2 10-bit, STILL mode, MSC)
python og_ntsc30p/apply_ntsc30p.py --size 4992x3328 --go

# Soft undo in one USB session (or pull the battery)
python og_ntsc30p/apply_ntsc30p.py --size 4992x3328 --undo --go

# Verify continuous-motion cadence on a recorded clip
python og_ntsc30p/verify_motion.py clip.MP4
```
