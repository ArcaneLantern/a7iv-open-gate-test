# Third-party battery percentage & caution bypass (`battpct_a7iv_v1`, A7 IV 6.02)

**Status: OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE.**
100% volatile RAM-only (zero flash/NVRAM/EEPROM/Backup writes; a 10-second cold boot returns the camera to stock).

Port of `battpct_zv_v1` (`ArcaneLantern/zve1-open-gate-test#55`) and `battpct_fx3_v1` (`fx3-open-gate-test#34`) to Sony A7 IV (`ILCE-7M4`) firmware 6.02 (`appFw.so` SHA-256 `1e1b9202eaa69198f20df03dbfdab2f103b206cc4ebcd2e7bd817e6a710018a2`).

## What it does

- Patches the 12 local NG-flag percentage-suppression reads across `translator_battery_using::translate` (`0x241a238`, `0x241a2c8`), `translator_battery_sub::translate` (`0x241a488`, `0x241a4f4`), and `translator_battery_total_amount::translate` (`0x241a758..0x241a950`) in `appFw.so` `PT_LOAD[0]` (`ldrb wN, [...] -> mov wN, #0`), restoring percentage display for non-InfoLITHIUM batteries.
- Patches all 4 `#0x462` caution acceptance reads after `bl #0x28f0dd8` (`0x1bae40c`, `0x1bae480`, `0x2108814`, `0x2108cd0`, `ldrb wN, [x0] -> mov wN, #1`) to skip the repeated non-InfoLITHIUM caution popup without modifying any backup/NVRAM setting.
- 13 non-overlapping 16-byte code guards (including the ELF64 header) verified before any write.

## Levels & CLI

- `level 36`: read-only check (`--battpct-check`)
- `level 37`: apply (`--battpct-only`, or append to open-gate with `--batt-pct`)
- `level 38`: put back (`--battpct-putback`)
