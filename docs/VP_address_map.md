# VP address map: Valiant 980 nm

Every VP the screen uses. The firmware reads and writes these addresses, so this file and the firmware header must agree. Update it in the same pull request that adds or changes a VP.

The automatic check reads the `VP` column and the `Words` column. Write VPs in hex (`0x1000`). For a block, write a range in the VP column (`0x1000-0x100F`).

## Blocks

| Block | Use |
|---|---|
| 0x0000 to 0x0FFF | DWIN system area. Not used for screen variables. |
| 0x1000 to 0x1FFF | Key events: one event VP, a key value per button |
| 0x2000 to 0x2FFF | Numbers |
| 0x3000 to 0x3FFF | Icons and states |
| 0x4000 to 0x4FFF | Text |

## Map

Type: Int (2 bytes), Long (4 bytes), Text, Icon, Key event. Words: how many 2-byte words the VP takes (text: bytes ÷ 2).

| VP | Name | Type | Words | Range | Page | Written by | Notes |
|---|---|---|---|---|---|---|---|
| 0x1000-0x1022 | Key events and control states | Key event / Int | 1 | 0x1000-0x1022 | Multiple | Touch and display firmware | Addresses used by 13TouchFile.bin and 14ShowFile.bin |
| 0x1100-0x1361 | Icon and state variables | Icon | 1 | 0x1100-0x1361 | Multiple | Firmware | Addresses used by icon controls in 14ShowFile.bin |
| 0x2000-0x2920 | Text and numeric display variables | Text / Int | 1 | 0x2000-0x2920 | Multiple | Firmware | Addresses used by text controls in 14ShowFile.bin |

## Key values

For key event VPs: which button sends which value.

| Event VP | Key value | Button | Page | Notes |
|---|---|---|---|---|
