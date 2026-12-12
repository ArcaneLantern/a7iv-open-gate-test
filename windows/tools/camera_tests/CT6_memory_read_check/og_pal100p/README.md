# PAL 1080p 100p HQ Readout & 4:2:2 10-bit (A7 IV FW 6.02)

Unlock **12-bit HQ sensor readout** and **4:2:2 10-bit internal recording** for PAL 1080p 100p on the Sony A7 IV (FW 6.02).

Stock 1080p 100p records 4:2:0 8-bit from a 10-bit sensor readout. Combining `ae0c8pal_v1` (12-bit HQ readout) and `hd100pal422_v2` (AVC High 4:2:2 10-bit at 100 Mb/s) delivers:

- **35–37% lower shadow noise** on a grayscale chart (and **20% lower dark-frame noise** with **64% lower column FPN**).
- **4× finer shadow tonal resolution** — all 128 luma codes in Y64–Y191 are active, eliminating 8-bit banding.
- **Native 100p cadence** — 100.00 fps, exact 10 ms PTS intervals, zero duplicate frames, and exact A/V sync.

All presets are memory-only; applying `stock` or pulling the battery returns the camera to stock.

## Presets

Each preset applies both sensor and encoder steps in one USB session, so you can switch directly between any two presets.

| Preset | Sensor readout | Recording format | Steps |
|---|---|---|---|
| `hq10` | **12-bit HQ** (8.93 ms) | **4:2:2 10-bit** 100M | `ae0c8pal_v1` L5, `hd100pal422_v2` L19 |
| `10bit` | Stock (6.50 ms) | **4:2:2 10-bit** 100M | `ae0c8pal_v1` L6, `hd100pal422_v2` L19 |
| `hq8` | **12-bit HQ** (8.93 ms) | 4:2:0 8-bit 100M | `ae0c8pal_v1` L5, `hd100pal422_v2` L20 |
| `stock` | Stock (6.50 ms) | 4:2:0 8-bit 100M | `ae0c8pal_v1` L6, `hd100pal422_v2` L20 |

## Designs

| Design | Levels | What it does |
|---|---|---|
| `ae0c8pal_v1` | 5 apply, 6 undo, 8 read | Switches drive mode `0xae0` (1080p 100p) to the 12-bit column 8 of `0xb20` with the PAL timing row of `0xae1` (HMAX 489, VMAX 1472, 100.03p). Writes 6 table sites plus the stored record. RTMD `e518` readout time moves from 6503 µs to 8925 µs. |
| `hd100pal422_v2` | 18 read, 19 apply, 20 undo | Upgrades AVC descriptor #11 (XAVC S HD 100p 100M) from High 4:2:0 8-bit to High 4:2:2 10-bit (`profile_idc=122`, `chroma_format_idc=2`, `bit_depth_minus8=2`). Writes 6 sites with 14 guards; Level 5.1, GOP, 100 Mb/s HRD, and timing (1200/240000) stay untouched. |

Both designs build on `helper/readcheck.c` unchanged. Site tables live in `build/` and `windows/tools/modding/designs/`.

## Measured results (A7 IV FW 6.02)

Every preset was applied, read back, and recorded on an A7 IV (FW 6.02, PAL, Movie mode, XAVC S HD 100p 100M, Proxy OFF). All `10bit` and `hq10` clips verify as AVC High 4:2:2 10-bit L5.1 (`profile_idc=122`, `chroma_format_idc=2`, 10-bit luma/chroma) with clean full-frame decode, exact 10 ms PTS steps, zero repeated frames, and matching audio/video duration.

### Dark frames (ISO 100, lens cap on)

| Readout | Black mean | Temporal noise | Column FPN |
|---|---:|---:|---:|
| Stock (6.50 ms) | 64.86 | 2.891 | 0.092 |
| **12-bit HQ (8.93 ms)** | **65.24** | **2.313 (−20%)** | **0.033 (−64%)** |

Values are in 10-bit limited-range codes, measured with `analyze_2x2.py`. Black level and chroma balance remain unchanged.

### Grayscale chart (matched ISO, shutter, and iris)

Per-pixel temporal noise from frame differences, in 10-bit codes (lower is cleaner):

| Chart region | `stock` | `10bit` | `hq8` | `hq10` | `hq10` vs `stock` |
|---|---:|---:|---:|---:|---:|
| 90–100% shadow strip | 3.20 | 2.44 | 2.88 | **2.07** | **−35%** |
| Wedge steps 80–100% (shadows) | 3.25 | 2.46 | 2.88 | **2.05** | **−37%** |
| Wedge steps 50–70% (midtones) | 4.12 | 3.67 | 4.01 | **3.44** | **−17%** |
| 1–10% highlight strip | 4.20 | 3.97 | 4.22 | **3.74** | **−11%** |

Single-pixel step separation (luminance step divided by temporal noise, higher is better):

| Adjacent steps | `stock` | `10bit` | `hq8` | `hq10` |
|---|---:|---:|---:|---:|
| 80% → 85% | 4.23 | 5.23 | 4.69 | **6.26** |
| 97% → 98% | 2.28 | 2.68 | 2.39 | **3.13** |
| 99% → 100% | 5.51 | 6.52 | 5.66 | **8.28** |

Both upgrades stack cleanly: 12-bit HQ readout drives the largest gains in the shadows, while 4:2:2 10-bit encoding removes 8-bit quantization steps across the entire tonal range.

## Usage

Run from `windows/tools/camera_tests/CT6_memory_read_check/` with the kit's Python environment:

```bash
# Offline self-test (simulated one-session checks)
python og_pal100p/apply_pal100p.py hq10 --selftest

# Apply HQ 12-bit readout + 4:2:2 10-bit in one USB session
# Camera: PAL, Movie mode, XAVC S HD 100p 100M, Proxy OFF, USB MSC
python og_pal100p/apply_pal100p.py hq10 --go

# Apply 4:2:2 10-bit with stock readout
python og_pal100p/apply_pal100p.py 10bit --go

# Restore stock in one USB session (or pull the battery)
python og_pal100p/apply_pal100p.py stock --go

# Measure noise, FPN, and SNR across recorded clips
python og_pal100p/analyze_2x2.py clip1.MP4 clip2.MP4 ...
```

## What about 120p?

- **12-bit HQ readout** is specific to PAL 100p: the 8.93 ms readout fits comfortably inside a 10.00 ms 100p frame, whereas NTSC 119.88p allows only 8.34 ms per frame.
- **4:2:2 10-bit encoding** only changes 6 fields of a single AVC descriptor, so the exact same patch pattern can bring 4:2:2 10-bit to NTSC 120p once its AVC descriptor is mapped.
