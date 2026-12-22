# On-device test sheet: Valiant 980 nm

Fill one copy per pull request before merging. Test on the real 7 inch display, not the DGUS preview.

| | |
|---|---|
| Pull request | |
| Branch | |
| Date | |
| Tested by | |
| Display | DMG10600F070_01WTC |
| Firmware version | |

## Checks

| # | Check | Pass / Fail | Notes |
|---|---|---|---|
| 1 | Display starts on page 0 and moves to the start screen | | |
| 2 | Every changed page can be reached and left, and Back returns to the page it came from | | |
| 3 | Every key on the changed pages responds, and its touch area matches the drawn button | | |
| 4 | Values change in the right steps and stop at the lower and upper limits | | |
| 5 | Values sent by firmware show on the right fields, in the right format | | |
| 6 | The longest real value fits every text and number field (no dropped characters) | | |
| 7 | Every state on the changed pages shows: normal, pressed, selected, disabled, warning, alarm | | |
| 8 | Ready and Emitting pages ignore setting keys | | |
| 9 | Red and amber appear only for alarms and warnings | | |
| 10 | Pages match the approved Figma screens (position, size, spacing) | | |
| 11 | Text is sharp, with normal letter spacing | | |
| 12 | Nothing changed on pages outside this pull request | | |

## Differences from Figma

| Page | Difference | Accepted / To fix |
|---|---|---|

## Result

Merge / Do not merge:
