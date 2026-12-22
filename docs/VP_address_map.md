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

## Key values

For key event VPs: which button sends which value.

| Event VP | Key value | Button | Page | Notes |
|---|---|---|---|---|
