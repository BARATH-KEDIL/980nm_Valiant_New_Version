#!/usr/bin/env python3
"""Tests for dwin_check.py on small made-up DWIN_SET folders. Run: python tools/test_dwin_check.py"""

import io
import os
import shutil
import struct
import sys
import tempfile
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dwin_check  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def be16(v):
    return struct.pack(">H", v)


def pad(b, n, fill=b"\x00"):
    return b + fill * (n - len(b))


# 14*.bin controls (32 bytes each)
def data_var(vp, x, y, mode=0, font=0):
    b = b"\x5A\x10" + be16(0xFFFF) + be16(0x000D) + be16(vp) + be16(x) + be16(y) + be16(0xFFFF)
    b += bytes([font, 24, 0, 3, 0, mode, 0])
    return pad(b, 32)


def text(vp, x, y, box, length, ydots=24, font=0):
    xs, ys, xe, ye = box
    b = b"\x5A\x11" + be16(0xFFFF) + be16(0x000D) + be16(vp) + be16(x) + be16(y) + be16(0xFFFF)
    b += be16(xs) + be16(ys) + be16(xe) + be16(ye) + be16(length)
    b += bytes([font, font, ydots, ydots, 1, 1, 0, 0])
    return pad(b, 32)


def icon_var(vp, x, y, lib, imin, imax):
    b = b"\x5A\x00" + be16(0xFFFF) + be16(0x0008) + be16(vp) + be16(x) + be16(y)
    b += be16(0) + be16(imax - imin) + be16(imin) + be16(imax) + bytes([lib, 1])
    return pad(b, 32)


def show_file(pages):
    """pages: {page: [control bytes]} -> 2048 bytes per page"""
    out = bytearray()
    for p in range(max(pages) + 1):
        block = b"".join(pages.get(p, []))
        out += pad(block, 2048)
    return bytes(out)


# 13*.bin touches
def touch_head(page, area, code, nxt=0xFF00, on=0xFF00):
    xs, ys, xe, ye = area
    return be16(page) + be16(xs) + be16(ys) + be16(xe) + be16(ye) + be16(nxt) + be16(on) + be16(code)


def return_key(page, area, vp, key, nxt=0xFF00):
    f = b"\xFE" + be16(vp) + b"\x00" + be16(key)
    return touch_head(page, area, 0xFE05, nxt) + pad(f, 16)


def incremental(page, area, vp, step, vmin, vmax):
    f = b"\xFE" + be16(vp) + b"\x00\x01\x00" + be16(step) + be16(vmin) + be16(vmax)
    return touch_head(page, area, 0xFE02) + pad(f, 16)


def touch_file(entries):
    return b"".join(entries) + b"\xFF" * 16


def icl(n_images):
    jpeg = b"\xFF\xD8\xFF\xE0" + b"\x00" * 60 + b"\xFF\xD9"
    return pad(b"DGUS_3", 0x100) + jpeg * n_images


VP_MAP = """| VP | Name | Type | Words |
|---|---|---|---|
| 0x1000 | Key event | Key event | 1 |
| 0x2000 | Power | Int | 1 |
| 0x2002 | Energy | Long | 2 |
| 0x3000 | Mode icon | Icon | 1 |
| 0x4000-0x4009 | Message | Text | 10 |
"""


def make_repo(files, vp_map=VP_MAP):
    root = tempfile.mkdtemp()
    os.makedirs(os.path.join(root, "tools"))
    shutil.copy(os.path.join(HERE, "dwin_check_config.json"), os.path.join(root, "tools"))
    os.makedirs(os.path.join(root, "docs"))
    with open(os.path.join(root, "docs", "VP_address_map.md"), "w") as f:
        f.write(vp_map)
    ds = os.path.join(root, "DGUS_project", "DWIN_SET")
    os.makedirs(ds)
    for name, data in files.items():
        with open(os.path.join(ds, name), "wb") as f:
            f.write(data)
    return root


def run(root):
    dwin_check.ROOT = root
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = dwin_check.run(root)
    return code, buf.getvalue()


def good_files():
    return {
        "0_Inter600.HZK": b"\x00" * 1000,
        "13TouchFile.bin": touch_file([
            return_key(10, (100, 500, 199, 579), 0x1000, 1, nxt=11),
            incremental(10, (300, 500, 379, 579), 0x2000, 1, 5, 150),
        ]),
        "14ShowFile.bin": show_file({10: [
            data_var(0x2000, 400, 300),
            data_var(0x2002, 400, 350, mode=1),
            text(0x4000, 100, 100, (100, 100, 499, 139), 20),
            icon_var(0x3000, 50, 50, 32, 0, 3),
        ]}),
        "22_Config.bin": b"\x00" * 100,
        "32.icl": icl(20),
    }


def test_empty():
    root = make_repo({})
    code, out = run(root)
    assert code == 0, out
    assert "empty" in out


def test_good():
    root = make_repo(good_files())
    code, out = run(root)
    assert code == 0, out
    assert "No errors" in out, out


def test_bad():
    files = good_files()
    files["13TouchFile.bin"] = touch_file([
        return_key(10, (900, 500, 1100, 579), 0x0050, 1),        # off screen, system VP
        incremental(10, (300, 500, 379, 579), 0x2002, 1, 5, 150),  # 2-byte write into Long VP
    ])
    files["14ShowFile.bin"] = show_file({10: [
        data_var(0x2002, 400, 350, mode=1),
        text(0x4000, 100, 100, (100, 100, 499, 110), 20),   # box shorter than lattice
        data_var(0x4004, 400, 300),                          # inside the text span
        icon_var(0x3000, 50, 50, 40, 0, 3),                  # 40.icl missing
        data_var(0x2100, 400, 400),                          # not in map
    ]})
    files["63_extra.icl"] = icl(1) + b"\x00" * (300 * 1024)   # runs past ID 63
    files["T5L51.BIN"] = b"\x00" * 10
    root = make_repo(files)
    code, out = run(root)
    assert code == 1, out
    for expected in ["off the 1024", "system area", "different formats", "overlaps VP 0x4004",
                     "no 40*.icl", "past the flash limit", "OS or firmware", "VP 0x2100 is not in",
                     "less than the Y lattice"]:
        assert expected in out, "missing: %s\n%s" % (expected, out)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
