# Tiered <= 400 Mbps V30/V60 card-speed cap (`cardspeed400_a7iv_v1`, A7 IV 6.02)

**Status: OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE.**
100% volatile RAM-only (zero flash/NVRAM/EEPROM/Backup writes; a 10-second cold boot returns the camera to stock).

Port of the ZV-E1 `cardspeed400_zv_v1` design (`ArcaneLantern/zve1-open-gate-test#63`) to Sony A7 IV (`ILCE-7M4`) firmware 6.02 (`libmpr.so` SHA-256 `1a7a8007828810f948eb4fb95b9a269176355553a69977f6d8f2ae59516f5532`).

## What it does

- Lowers `rateClass == 3` in `RateCheck::GetMediaTransferRateInh` (`libmpr.so`, `0x105a64`, size 604) from `400 Mbps / UHS-II only` (`0x105c24: mov w0, #0x190`, `0x105c34: cset w1, eq`) to `> 120 Mbps / UHS-I or UHS-II` (`mov w0, #0x78`, `mov w1, #1`).
- Reclassifies the 8 single-slot (`dual == 0`) `<= 300 Mbps` rows in `Normal_AVC_Intra_4K` (`0x30f8a8`, file_off `0x2ff8a8`) and `Normal_AVC_Intra_FHD` (`0x30fb90`, file_off `0x2ffb90`) from `rateClass 4` (V90) to `rateClass 3` (V30/V60):
  - Unlocked on V30 and V60: XAVC HS/S up to 280M/300M, XAVC S-I HD 89M–222M, XAVC S-I 4K 24p/25p/30p (240M–300M).
  - Still blocked on V30/V60 (`0x4000` / `0x8000` untouched): XAVC S-I 4K 50p (500M) and 60p (600M), dual-slot modes (`dual == 1`), and S&Q high-rate modes (`0x4000`).
  - Missing-from-tables settings still return `0x400`.
- Disjoint from `cardspeed_a7iv_v1` (`0x105ba4`, `0x105c44`); both are protected inside the 636-byte code guard (`0x105a44..0x105cc0`), so applying `cardspeed400_a7iv_v1` refuses cleanly if `cardspeed_a7iv_v1` is already active.

## Levels & CLI

- `level 18`: read-only check (`--cardspeed400-check`)
- `level 19`: apply (`--cardspeed400-only`) — writes 2 code sites first, then 8 data sites; full read-back + rollback on error
- `level 20`: put back (`--cardspeed400-putback`) — restores 8 data sites first, then 2 code sites in reverse order
