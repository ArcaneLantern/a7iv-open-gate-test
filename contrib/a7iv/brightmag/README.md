# Focus Magnifier during Bright Monitoring (`brightmag_a7iv_v1`, A7 IV 6.02)

**Status: OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE.**
100% volatile RAM-only (zero flash/NVRAM/EEPROM/Backup writes; a 10-second cold boot returns the camera to stock).

Port of `brightmag_zv_v1` (`ArcaneLantern/zve1-open-gate-test#52`) and `brightmag_fx3_v1` (`fx3-open-gate-test#33`) to Sony A7 IV (`ILCE-7M4`) firmware 6.02 (`appFw.so` SHA-256 `1e1b9202eaa69198f20df03dbfdab2f103b206cc4ebcd2e7bd817e6a710018a2`).

## What it does

- In A7 IV 6.02 `appFw.so`, `0x29504f8` returns `0` (`PRODUCT_MODEL_SL`) and `0x183ecc0` maps that to `PRODUCT_MODEL_SA` index `26` (`0x1a`) stored at `0x5a59788`.
- `feature_manager::exclusive_focus_mag_during_bright_monitoring` (`0x183f6c4`) reads `((uint32_t *)0x37bb378)[26]` at `0x37bb3e0`, which holds `1` in stock firmware (`PT_LOAD[0]`), blocking Focus Magnifier (`0x1ba08dc`) at `0x1ba1540` when Bright Monitoring is active.
- Clearing `0x37bb3e0` from `0x00000001` to `0x00000000` unlocks Focus Magnifier during Bright Monitoring cleanly without modifying flash/settings.

## Levels & CLI

- `level 36`: read-only check (`--brightmag-check`)
- `level 37`: apply (`--brightmag-only`, or append to open-gate with `--bright-mag`)
- `level 38`: put back (`--brightmag-putback`)
