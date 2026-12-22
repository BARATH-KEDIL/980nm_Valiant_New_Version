## What changed

<!-- One or two lines. -->

**Pages changed:** <!-- for example P10 Home Standby, P50 Warning -->

**Photo or video from the real display:** <!-- drag it in here. Needed for review. -->

## Before you ask for review

Tick what you checked. Write "n/a" next to a line that does not apply.

### Files and flash
- [ ] Changed in DGUS and Generated. No .bin edited with another tool (except `fix_text_top.py`).
- [ ] Every file ID is within 0 to 63 and no two files share blocks (a file over 256 KB uses the next IDs too).
- [ ] No `T5L51.BIN` or other OS file. No `T5LCFG` file unless agreed.
- [ ] A merged `.icl` from someone else was combined, not copied over ours.

### VP addresses
- [ ] Every new or changed VP is in `docs/VP_address_map.md`, matching the firmware.
- [ ] No VP below 0x1000. Spans do not overlap (text = bytes ÷ 2 words, Long = 2 words).
- [ ] One VP per piece of information, with the same format on every page.
- [ ] The key event VP is not used for any value.

### Touch and keys
- [ ] Touch areas match the drawn buttons and do not overlap.
- [ ] The same function sends the same key code on every page.
- [ ] +/- keys have the right lower limit, upper limit and step.
- [ ] Touch targets are at least 60 px (9 mm).
- [ ] Test shortcuts are removed.

### Pages and states
- [ ] Every changed page can be reached and left. Back returns to the page it came from.
- [ ] Safety keys (Ready, Standby, laser on/off) wait for firmware before the page changes.
- [ ] Every state in the spec is built: normal, pressed, selected, disabled, warning, alarm, error.
- [ ] Icon value 0 shows nothing where "none" is needed. Icon values step 0, 1, 2.

### Text, numbers and colours
- [ ] Text box height is at least the Y lattice, and the box fits the longest real value.
- [ ] Text length in bytes fits the longest value.
- [ ] No live text drawn into a background.
- [ ] Images do not cover nearby labels.
- [ ] Red and amber are used only for alarms and warnings.

### Match to design
- [ ] Each changed page compared with the approved Figma screen at 1024 × 600.
- [ ] Differences from Figma are listed below.

## Differences from Figma

<!-- Page, difference, and whether it is intended. Write "none" if none. -->

## For firmware

<!-- Page switches firmware has to make, new VPs it has to write, new key values it has to handle. Write "none" if none. -->
