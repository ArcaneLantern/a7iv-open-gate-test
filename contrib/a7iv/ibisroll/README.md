# 4-Axis Anamorphic IBIS Roll Lock (`ibisroll_a7iv_v1`, A7 IV 6.02)

**Status: OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE.**
100% volatile RAM-only (zero flash/NVRAM/EEPROM/Backup writes; a 10-second cold boot returns the camera to stock).

Port of `ibisroll_zv_v1` (`ArcaneLantern/zve1-open-gate-test#58`) and `ibisroll_fx3_v1` (`fx3-open-gate-test#31`) to Sony A7 IV (`ILCE-7M4`) firmware 6.02 (`cpapp-b.bin`, load base `0x108000`, SHA-256 `7b9b137d696e5972d20db7f9119076172ed8e0730805d7f0b4c31b87689e2c2b`).

## What it does

- Disables Roll axis IBIS compensation in the coprocessor (`cpapp-b.bin`) while leaving Pitch, Yaw, X, and Y stabilization untouched (useful for anamorphic desqueeze workflows where Roll IBIS induces warping/breathing).
- All 5 sites are 4-byte aligned and reside strictly within single 64-byte DMA cache lines (`(addr & 63) <= 60`), completely disjoint from `ddxbase_a7iv_v1` (`0x7d9ea4`, `0xb10f40`):
  - `0x009b54b4`: `00285ed0 -> 002800bf` (`cmp r0,#0; beq #0x9b5576 -> nop`) inside Roll IBIS filter (`0x9b54a2`), forcing Roll accumulators (`0x014ae642`, `0x014ae646`, `0x0140b138..0x0140b160`) to reset cleanly.
  - `0x009b5fa4`: `12880280 -> 00220280` (`ldrh r2,[r2] -> movs r2,#0`) in `get_roll_xy` (`0x9b5f9c`).
  - `0x009b5fb0`: `00880880 -> 00200880` (`ldrh r0,[r0] -> movs r0,#0`) in `get_roll_xy` (`0x9b5f9c`).
  - `0x009b5fbc`: `4a10b0f9 -> 4a104ff0` (`ldrsh.w r0,[r0] -> mov.w r0,#0` at `0x9b5fbe`, aligned word `0x9b5fbc`, `cl_off=60`) in `get_roll_angle_1` (`0x9b5fb6`).
  - `0x009b5fcc`: `b0f90000 -> 4ff00000` (`ldrsh.w r0,[r0] -> mov.w r0,#0`) in `get_roll_angle_2` (`0x9b5fc4`).

## Levels & CLI

- `level 16`: apply (`--ibis-roll-lock-only`, or append to open-gate with `--ibis-roll-lock`)
- `level 17`: put back (`--ibis-roll-lock-putback`)
