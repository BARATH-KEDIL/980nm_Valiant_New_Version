# DWIN-Valiant-980nm

Touch screen front end for the Valiant 980 nm diode laser. Front end only: the DGUS II project, the built DWIN_SET and the screens. Firmware lives in its own repo.

## Display

| | |
|---|---|
| Model | DWIN DMG10600F070_01WTC (T5L2) |
| Resolution | 1024 × 600, landscape |
| Touch | Capacitive |
| Flash | 16 MB (to confirm), file IDs 0 to 63 |
| First background ICL | 32.icl |
| 9 mm touch target | 60 px (66 px for 10 mm) |

## Folders

| Folder | What goes in it |
|---|---|
| `DGUS_project/` | The whole DGUS II project folder: the .hmi file and the folders DGUS makes |
| `DGUS_project/DWIN_SET/` | The built files that go on the SD card (13TouchFile.bin, 14ShowFile.bin, 22_Config.bin, .icl, font files) |
| `screens/` | Approved screens exported from Figma at 1024 × 600, named by page number (00.jpg, 01.jpg ...) |
| `docs/VP_address_map.md` | Every VP the screen uses, shared with firmware |
| `docs/On_device_test_sheet.md` | What is tested on the real display before a merge |
| `tools/` | The automatic check that runs on every pull request |

DWIN_SET sits inside the DGUS project because that is where DGUS writes it on Generate. Copy the DGUS project folder into `DGUS_project/` as it is.

## Branches

| Branch | Use |
|---|---|
| `main` | Work delivered to the client. Changes only at a delivery. |
| `Development` | Reviewed and device-tested work. Pull requests go here. |
| `integration-development` | Testing the screen together with firmware. |
| `feature/<name>` | One change, for example `feature/preset-page`. |

The same branch names are used in the company firmware repos.

## How a change goes in

1. Barath makes a branch from `Development`: `feature/<name>`.
2. He builds in DGUS, Generates, and commits the DGUS project and DWIN_SET. New or changed VPs go into `docs/VP_address_map.md` in the same commit.
3. He opens a pull request into `Development` and fills in the template: what changed, which pages, and a photo or video from the real display.
4. The automatic check runs (VP clashes, VPs missing from the map, touch areas off screen, missing images, file IDs over the flash limit). Fix anything it marks as an error.
5. Claude reviews the pull request with the DWIN front-end review checklist and posts one review comment.
6. Jushwin tests on the device with `docs/On_device_test_sheet.md` and merges.

Only Jushwin merges into `Development` and `main`. On a free GitHub account a private repo can't lock branches, so this is a team rule for now.

## Rules for DWIN_SET

- Change the screen in DGUS and Generate. Edits made to the .bin files with other tools are lost on the next Generate. The only exception is `fix_text_top.py`, run after every Generate.
- No `T5L51.BIN` or other OS file in DWIN_SET.
- Add a `T5LCFG` file only when a CFG change is agreed.
- Loose JPG and PNG files in DWIN_SET are not loaded. Keep source pictures in the DGUS project folders.

## Running the check on your PC

```
python tools/dwin_check.py
```

Python 3.8 or newer, nothing to install. Settings such as the screen size and the flash limit are in `tools/dwin_check_config.json`.

The check reads the touch file (13) and display file (14) using the layouts published by DWIN for DGUS II. It has not yet been run on a real Kedil build, so on the first pull request compare the "What was read" list (control and touch counts per page) with the DGUS project.
