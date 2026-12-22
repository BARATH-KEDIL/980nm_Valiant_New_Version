#!/usr/bin/env python3
"""Automatic check for a DWIN T5L (DGUS II) DWIN_SET folder.

Runs on every pull request and on a PC:  python tools/dwin_check.py

Standard library only. It reads:
  13*.bin  touch configuration
  14*.bin  display variable configuration
  *.icl    image libraries (icon count only)
  docs/VP_address_map.md

and reports errors (the check fails) and warnings (the check passes, but look).

File formats used here:
  13*.bin  Each touch is 16 bytes, plus 16-byte blocks that start with 0xFE when
           the touch has a function. Offsets from the DWIN T5L DGUS II
           Application Development Guide, chapter 6:
           0x00 page, 0x02 Xs Ys Xe Ye, 0x0A switch page, 0x0C pressed page,
           0x0E touch code (0xFE00 data input, 0xFE02 +/- adjust, 0xFE05 return key ...),
           0x11 VP.
  14*.bin  32 bytes per control, 64 controls (2048 bytes) per page.
           0x00 = 0x5A when the control is used, 0x01 type, 0x02 SP, 0x04 length,
           0x06 VP, then type fields. Type field offsets follow the published
           DGUS variable command tables; they have not yet been compared with a
           Kedil build. The summary prints what was read so it can be compared
           with DGUS.
  *.icl    Starts with "DGUS_3". Icons are JPEG images; the count is the number
           of JPEG start markers, so it is an estimate.
"""

import json
import os
import re
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT, "tools", "dwin_check_config.json")

BLOCK_DEFAULT = 256 * 1024

DISPLAY_TYPES = {
    0x00: "Icon variable",
    0x01: "Animation icon",
    0x02: "Slider display",
    0x03: "Artistic variable",
    0x04: "Image animation",
    0x05: "Icon rotation",
    0x06: "Bit variable icon",
    0x10: "Data variable",
    0x11: "Text display",
    0x12: "RTC display",
    0x13: "HEX variable",
    0x20: "Real-time curve",
    0x21: "Basic graphics",
}

TOUCH_TYPES = {
    0x00: "Data input",
    0x01: "Popup menu",
    0x02: "Incremental adjustment",
    0x03: "Drag adjustment",
    0x05: "Return key code",
    0x06: "Text input",
    0x08: "Synchronous data return",
    0x09: "Rotation adjustment",
    0x0A: "Sliding adjustment",
    0x0B: "Page sliding",
    0x0C: "Slide icon select",
}

# Data variable / data input variable type -> (words, value kind)
DATA_MODE = {
    0x00: (1, "int16"),
    0x01: (2, "int32"),
    0x02: (1, "high byte"),
    0x03: (1, "low byte"),
    0x04: (4, "int64"),
    0x05: (1, "int16"),
    0x06: (2, "int32"),
}

LOADED_EXT = {".bin", ".icl", ".hzk", ".dzk", ".wae", ".lib", ".ico"}
IGNORED_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".txt", ".md", ".pdf", ".xlsx", ".xls", ".doc", ".docx"}


def u16(b, off):
    if off + 2 > len(b):
        return None
    return (b[off] << 8) | b[off + 1]


def u32(b, off):
    if off + 4 > len(b):
        return None
    return (u16(b, off) << 16) | u16(b, off + 2)


def hx(v):
    return "0x%04X" % v


def plural(n, word):
    return "%d %s" % (n, word if n == 1 else word + "s")


class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []
        self.read = []
        self.not_read = []

    def error(self, where, text):
        self.errors.append((where, text))

    def warn(self, where, text):
        self.warnings.append((where, text))


def load_config():
    cfg = {
        "dwin_set": "DGUS_project/DWIN_SET",
        "vp_map": "docs/VP_address_map.md",
        "screen_width": 1024,
        "screen_height": 600,
        "max_file_id": 63,
        "block_size": BLOCK_DEFAULT,
        "background_icl": 32,
        "display_page_bytes": 2048,
        "first_user_vp": 0x1000,
        "allowed_system_vps": [],
        "allow_os_bin": False,
        "min_touch_px": 60,
    }
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, encoding="utf-8") as f:
            user = json.load(f)
        for k, v in user.items():
            if not k.startswith("_"):
                cfg[k] = v
    for k in ("first_user_vp",):
        if isinstance(cfg[k], str):
            cfg[k] = int(cfg[k], 0)
    cfg["allowed_system_vps"] = [int(v, 0) if isinstance(v, str) else v for v in cfg["allowed_system_vps"]]
    return cfg


def find_dwin_set(cfg):
    path = os.path.join(ROOT, cfg["dwin_set"])
    if os.path.isdir(path):
        return path
    for dirpath, dirnames, _ in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        for d in dirnames:
            if d.upper() == "DWIN_SET":
                return os.path.join(dirpath, d)
    return None


def leading_id(name):
    m = re.match(r"^(\d+)", name)
    return int(m.group(1)) if m else None


# ---------------------------------------------------------------- VP map

def read_vp_map(path, rep):
    """Return set of word addresses covered by the VP map, or None if no map."""
    if not os.path.exists(path):
        rep.not_read.append("VP map not found at %s" % os.path.relpath(path, ROOT))
        return None
    covered = set()
    rows = 0
    vp_col = None
    words_col = None
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line.startswith("|"):
                vp_col = None
                continue
            cells = [c.strip() for c in line.strip("|").split("|")]
            low = [c.lower() for c in cells]
            if "vp" in low:
                vp_col = low.index("vp")
                words_col = low.index("words") if "words" in low else None
                continue
            if vp_col is None or vp_col >= len(cells):
                continue
            cell = cells[vp_col].replace("`", "")
            m = re.match(r"^(0x[0-9a-fA-F]{1,4})\s*(?:-|to|–)\s*(0x[0-9a-fA-F]{1,4})$", cell)
            if m:
                a, b = int(m.group(1), 16), int(m.group(2), 16)
                covered.update(range(a, b + 1))
                rows += 1
                continue
            m = re.match(r"^(0x[0-9a-fA-F]{1,4})$", cell)
            if m:
                a = int(m.group(1), 16)
                n = 1
                if words_col is not None and words_col < len(cells):
                    try:
                        n = max(1, int(cells[words_col]))
                    except ValueError:
                        n = 1
                covered.update(range(a, a + n))
                rows += 1
    rep.read.append("VP map: %d rows" % rows)
    return covered


# ---------------------------------------------------------------- ICL

def icl_count(path):
    with open(path, "rb") as f:
        data = f.read()
    if not data.startswith(b"DGUS_3"):
        return None, len(data)
    return data.count(b"\xFF\xD8\xFF"), len(data)


# ---------------------------------------------------------------- parsing

class Use:
    def __init__(self, vp, words, part, kind, where, role, ctrl):
        self.vp = vp
        self.words = words
        self.part = part      # "word", "high byte", "low byte", "bit"
        self.kind = kind      # value format, for format clashes
        self.where = where
        self.role = role      # "display" or "touch"
        self.ctrl = ctrl      # control type name


def parse_display(data, cfg, rep, fname):
    uses = []
    controls = []
    W, H = cfg["screen_width"], cfg["screen_height"]
    page_bytes = cfg["display_page_bytes"]
    per_page = page_bytes // 32
    undecoded = set()
    for off in range(0, len(data) - 31, 32):
        rec = data[off:off + 32]
        if rec[0] != 0x5A:
            continue
        page = off // page_bytes
        idx = (off % page_bytes) // 32
        t = rec[1]
        name = DISPLAY_TYPES.get(t, "Type 0x%02X" % t)
        vp = u16(rec, 6)
        where = "%s page %d, control %d (%s)" % (fname, page, idx, name)
        c = {"page": page, "type": t, "name": name, "vp": vp, "where": where, "icons": [], "fonts": []}
        controls.append(c)

        def add(vp_, words, part="word", kind="int16"):
            if vp_ is None or vp_ == 0xFFFF:
                return
            uses.append(Use(vp_, words, part, kind, where, "display", name))

        def pos_check(x, y):
            if x is None:
                return
            if x >= W or y >= H:
                rep.error(where, "position X %d, Y %d is off the %d × %d screen" % (x, y, W, H))

        if t == 0x00:  # icon variable
            x, y = u16(rec, 8), u16(rec, 10)
            pos_check(x, y)
            vmin, vmax = u16(rec, 0x0C), u16(rec, 0x0E)
            imin, imax = u16(rec, 0x10), u16(rec, 0x12)
            c["icons"].append((rec[0x14], max(imin, imax)))
            if vmin > vmax:
                rep.warn(where, "V_Min %d is above V_Max %d" % (vmin, vmax))
            add(vp, 1)
        elif t == 0x01:  # animation icon
            pos_check(u16(rec, 8), u16(rec, 10))
            top = max(u16(rec, 0x12), u16(rec, 0x14), u16(rec, 0x16))
            c["icons"].append((rec[0x18], top))
            add(vp, 1)
        elif t == 0x02:  # slider display
            c["icons"].append((rec[0x16], u16(rec, 0x10)))
            mode = rec[0x18]
            part = {1: "high byte", 2: "low byte"}.get(mode, "word")
            add(vp, 1, part, part if part != "word" else "int16")
        elif t == 0x03:  # artistic variable
            pos_check(u16(rec, 8), u16(rec, 10))
            c["icons"].append((rec[0x0E], u16(rec, 0x0C) + 11))
            mode = rec[0x12]
            if mode == 1:
                add(vp, 2, "word", "int32")
            elif mode in (2, 3):
                p = "high byte" if mode == 2 else "low byte"
                add(vp, 1, p, p)
            else:
                add(vp, 1)
        elif t == 0x06:  # bit variable icon
            pos_check(u16(rec, 0x18), u16(rec, 0x1A))
            top = max(u16(rec, 0x10), u16(rec, 0x12), u16(rec, 0x14), u16(rec, 0x16))
            c["icons"].append((rec[0x0F], top))
            add(vp, 1, "word", "bits")
        elif t == 0x10:  # data variable
            pos_check(u16(rec, 8), u16(rec, 10))
            c["fonts"].append(rec[0x0E])
            mode = rec[0x13]
            if mode in DATA_MODE:
                words, kind = DATA_MODE[mode]
                part = kind if kind in ("high byte", "low byte") else "word"
                add(vp, words, part, kind)
            else:
                undecoded.add("data variable type 0x%02X" % mode)
                add(vp, 1, "word", "type 0x%02X" % mode)
        elif t == 0x11:  # text display
            pos_check(u16(rec, 8), u16(rec, 10))
            xs, ys, xe, ye = u16(rec, 0x0E), u16(rec, 0x10), u16(rec, 0x12), u16(rec, 0x14)
            length = u16(rec, 0x16)
            f0, f1, xd, yd, enc = rec[0x18], rec[0x19], rec[0x1A], rec[0x1B], rec[0x1C]
            c["fonts"].extend([f0, f1])
            if xe >= W or ye >= H:
                rep.error(where, "text box (%d,%d)-(%d,%d) goes off the %d × %d screen" % (xs, ys, xe, ye, W, H))
            if xe < xs or ye < ys:
                rep.error(where, "text box (%d,%d)-(%d,%d) has its end before its start" % (xs, ys, xe, ye))
            elif yd and (ye - ys + 1) < yd:
                rep.warn(where, "text box height %d px is less than the Y lattice %d, so nothing will show" % (ye - ys + 1, yd))
            if length == 0:
                rep.warn(where, "text length is 0 bytes")
            words = max(1, (length + 1) // 2)
            add(vp, words, "word", "text %d bytes" % length)
        elif t == 0x13:  # hex variable
            pos_check(u16(rec, 8), u16(rec, 10))
            n = rec[0x0E]
            c["fonts"].append(rec[0x0F])
            add(vp, max(1, (n + 1) // 2), "word", "hex %d bytes" % n)
        elif t in (0x04, 0x12, 0x20):
            pass  # no VP of its own
        else:
            undecoded.add("%s (only the VP was read)" % name)
            add(vp, 1, "word", name)

    pages = sorted({c["page"] for c in controls})
    rep.read.append("%s: %s on %s, read as %d bytes (%d controls) per page"
                    % (fname, plural(len(controls), "display control"), plural(len(pages), "page"), page_bytes, per_page))
    for u in sorted(undecoded):
        rep.not_read.append("%s: %s" % (fname, u))
    return uses, controls


def parse_touch(data, cfg, rep, fname):
    uses = []
    touches = []
    n = len(data)
    i = 0
    stray = 0
    undecoded = set()
    while i + 16 <= n:
        head = data[i:i + 16]
        if head == b"\xFF" * 16:
            i += 16
            continue
        if head == b"\x00" * 16:
            i += 16
            continue
        if head[0] == 0xFE:
            stray += 1
            i += 16
            continue
        j = i + 16
        while j + 16 <= n and data[j] == 0xFE:
            j += 16
        e = data[i:j]
        page = u16(e, 0)
        xs, ys, xe, ye = u16(e, 2), u16(e, 4), u16(e, 6), u16(e, 8)
        nxt, on, code = u16(e, 0x0A), u16(e, 0x0C), u16(e, 0x0E)
        hi, lo = code >> 8, code & 0xFF
        if hi == 0xFE:
            name = TOUCH_TYPES.get(lo, "Touch code 0x%04X" % code)
        elif hi == 0xFF:
            name = "Touch, no function"
        else:
            name = "Touch code 0x%04X" % code
        where = "%s page %d, touch %d-%d %d-%d (%s)" % (fname, page, xs, xe, ys, ye, name)
        t = {"page": page, "xs": xs, "ys": ys, "xe": xe, "ye": ye, "next": nxt, "on": on,
             "code": code, "name": name, "where": where, "key": None}
        touches.append(t)

        def add(vp, words, part="word", kind="int16"):
            if vp is None or vp == 0xFFFF:
                return
            uses.append(Use(vp, words, part, kind, where, "touch", name))

        def vp_mode_part(m):
            if m == 0x01:
                return "high byte", "high byte"
            if m == 0x02:
                return "low byte", "low byte"
            if 0x10 <= m <= 0x1F:
                return "bit", "bits"
            return "word", "int16"

        if hi == 0xFE and len(e) >= 0x14:
            vp = u16(e, 0x11)
            if lo == 0x00:  # data input
                vt = e[0x13]
                if vt in DATA_MODE:
                    words, kind = DATA_MODE[vt]
                    part = kind if kind in ("high byte", "low byte") else "word"
                    add(vp, words, part, kind)
                else:
                    undecoded.add("data input type 0x%02X" % vt)
                    add(vp, 1, "word", "type 0x%02X" % vt)
                if len(e) >= 0x3A and e[0x31] == 0x5A:
                    vmin, vmax = u32(e, 0x32), u32(e, 0x36)
                    if vmin is not None and vmax is not None and vmin > vmax and vmin < 0x80000000 and vmax < 0x80000000:
                        rep.warn(where, "lower limit %d is above upper limit %d" % (vmin, vmax))
            elif lo in (0x01, 0x02, 0x05):
                part, kind = vp_mode_part(e[0x13])
                add(vp, 1, part, kind)
                if lo == 0x02 and len(e) >= 0x1C:
                    step, vmin, vmax = u16(e, 0x16), u16(e, 0x18), u16(e, 0x1A)
                    if step == 0:
                        rep.warn(where, "+/- step is 0")
                    if vmin > vmax:
                        rep.warn(where, "lower limit %d is above upper limit %d" % (vmin, vmax))
                if lo == 0x05 and len(e) >= 0x16:
                    t["key"] = (vp, u16(e, 0x14))
            elif lo == 0x03:
                part = {1: "high byte", 2: "low byte"}.get(e[0x13] >> 4, "word")
                add(vp, 1, part, part if part != "word" else "int16")
            elif lo == 0x06:  # text input
                words = e[0x13]
                add(vp, max(1, words), "word", "text %d bytes" % (words * 2))
                if len(e) >= 0x20 and e[0x1F] == 0x55 and vp > 0:
                    add(vp - 1, 1, "word", "text length")
            elif lo == 0x0B:
                pass  # page sliding, no VP
            else:
                undecoded.add("%s (only the VP was read)" % name)
                add(vp, 1)
        elif hi not in (0xFE, 0xFF):
            undecoded.add("touch code 0x%04X" % code)
        i = j
    rep.read.append("%s: %s on %s" % (fname, plural(len(touches), "touch area"), plural(len({t["page"] for t in touches}), "page")))
    if stray:
        rep.warn(fname, "%d blocks could not be matched to a touch area; the file may use a layout this check does not know" % stray)
    for u in sorted(undecoded):
        rep.not_read.append("%s: %s" % (fname, u))
    return uses, touches


# ---------------------------------------------------------------- checks

def check_files(dwin_set, files, cfg, rep):
    block = cfg["block_size"]
    max_id = cfg["max_file_id"]
    ranges = []
    for name in files:
        path = os.path.join(dwin_set, name)
        ext = os.path.splitext(name)[1].lower()
        up = name.upper()
        if re.match(r"^T5L.*\.BIN$", up) and leading_id(name) is None:
            if not cfg["allow_os_bin"]:
                rep.error(name, "OS or firmware file in DWIN_SET. Remove it; a wrong OS file can stop the display.")
            continue
        if up.startswith("T5LCFG"):
            rep.warn(name, "CFG file present. Keep it only if the CFG change is agreed (it sets orientation, baud and the first background ICL).")
            continue
        fid = leading_id(name)
        if ext in IGNORED_EXT:
            continue
        if fid is None:
            if ext in LOADED_EXT:
                rep.warn(name, "file name does not start with a file ID, so the display will not load it")
            continue
        size = os.path.getsize(path)
        n_blocks = max(1, -(-size // block))
        last = fid + n_blocks - 1
        ranges.append((fid, last, name, size))
        if last > max_id:
            rep.error(name, "uses file IDs %d to %d, past the flash limit of %d. IDs over the limit are not loaded."
                      % (fid, last, max_id))
    ranges.sort()
    for a in range(len(ranges)):
        for b in range(a + 1, len(ranges)):
            fa, la, na, _ = ranges[a]
            fb, lb, nb, _ = ranges[b]
            if fb <= la:
                rep.error("%s, %s" % (na, nb), "share file IDs: %s uses %d to %d, %s uses %d to %d"
                          % (na, fa, la, nb, fb, lb))
    return ranges


def check_vps(uses, vp_map, cfg, rep):
    first_user = cfg["first_user_vp"]
    allowed = set(cfg["allowed_system_vps"])

    seen_sys = set()
    for u in uses:
        if u.vp < first_user and u.vp not in allowed:
            key = (u.vp, u.where)
            if key in seen_sys:
                continue
            seen_sys.add(key)
            extra = " Never write to VP 0x0000." if u.vp == 0 else ""
            rep.error(u.where, "VP %s is in the DWIN system area (below %s).%s" % (hx(u.vp), hx(first_user), extra))

    # map
    if vp_map is not None:
        missing = defaultdict(list)
        for u in uses:
            if u.vp >= first_user and u.vp not in vp_map:
                missing[u.vp].append(u.where)
        for vp in sorted(missing):
            places = missing[vp]
            more = "" if len(places) == 1 else " and %d more" % (len(places) - 1)
            rep.error(places[0] + more, "VP %s is not in docs/VP_address_map.md" % hx(vp))

    # overlaps between different start addresses
    reported = set()
    by_vp = defaultdict(list)
    for u in uses:
        by_vp[u.vp].append(u)
    starts = sorted(by_vp)
    for a in starts:
        span_a = max(u.words for u in by_vp[a])
        for b in starts:
            if b <= a:
                continue
            if b > a + span_a - 1:
                break
            ua = max(by_vp[a], key=lambda u: u.words)
            ub = by_vp[b][0]
            key = (a, b)
            if key in reported:
                continue
            reported.add(key)
            rep.error(ua.where, "VP %s takes %d words (%s to %s), which overlaps VP %s used by %s"
                      % (hx(a), ua.words, hx(a), hx(a + ua.words - 1), hx(b), ub.where))

    # format clashes on the same VP
    for vp, us in sorted(by_vp.items()):
        full = [u for u in us if u.part == "word" and u.kind not in ("bits",)]
        kinds = defaultdict(list)
        for u in full:
            kinds[u.kind].append(u)
        if len(kinds) > 1:
            text_only = all(k.startswith("text") for k in kinds)
            desc = "; ".join("%s by %s" % (k, v[0].where) for k, v in kinds.items())
            if text_only:
                rep.warn("VP %s" % hx(vp), "text lengths differ on the same VP: %s" % desc)
            else:
                rep.error("VP %s" % hx(vp), "the same VP is used in different formats: %s" % desc)
        partial = [u for u in us if u.part != "word"]
        if partial and full:
            ints = [u for u in full if u.kind == "int16"]
            if len(ints) != len(full):
                rep.warn("VP %s" % hx(vp), "used as a byte or bit by %s and as %s by %s"
                         % (partial[0].where, full[0].kind, full[0].where))

    # key event VP shared with a shown number or text
    key_vps = {u.vp: u for u in uses if u.ctrl == "Return key code"}
    for vp, ku in key_vps.items():
        for u in by_vp[vp]:
            if u.role == "display" and u.ctrl in ("Data variable", "Text display", "HEX variable", "Artistic variable"):
                rep.warn(u.where, "VP %s is also the key event VP of %s. Keep key events apart from values."
                         % (hx(vp), ku.where))
                break


def check_touches(touches, cfg, rep, bg_count):
    W, H = cfg["screen_width"], cfg["screen_height"]
    min_px = cfg.get("min_touch_px") or 0
    by_page = defaultdict(list)
    for t in touches:
        by_page[t["page"]].append(t)
        if t["xe"] > W or t["ye"] > H:
            rep.error(t["where"], "touch area goes off the %d × %d screen" % (W, H))
        if t["xe"] < t["xs"] or t["ye"] < t["ys"]:
            rep.error(t["where"], "touch area has its end before its start")
        w, h = t["xe"] - t["xs"] + 1, t["ye"] - t["ys"] + 1
        if min_px and t["name"] not in ("Drag adjustment", "Sliding adjustment", "Page sliding") and (w < min_px or h < min_px) and w > 0 and h > 0:
            rep.warn(t["where"], "touch area is %d × %d px, under the %d px (9 mm) minimum" % (w, h, min_px))
        if bg_count:
            for label, p in (("switch page", t["next"]), ("pressed page", t["on"])):
                if p is not None and (p >> 8) != 0xFF and p >= bg_count:
                    rep.warn(t["where"], "%s %d has no background image (background ICL holds %d images)" % (label, p, bg_count))
    for page, ts in by_page.items():
        for a in range(len(ts)):
            for b in range(a + 1, len(ts)):
                ta, tb = ts[a], ts[b]
                if ta["xs"] <= tb["xe"] and tb["xs"] <= ta["xe"] and ta["ys"] <= tb["ye"] and tb["ys"] <= ta["ye"]:
                    rep.warn(ta["where"], "overlaps another touch area on the same page: %s" % tb["where"])
    # same key value used with two different VPs is fine; same button meaning cannot be checked here


def check_images(controls, touches, icl, font_ids, cfg, rep):
    reported = set()
    for c in controls:
        for lib, top in c["icons"]:
            if lib not in icl:
                key = ("lib", lib, c["where"])
                if key not in reported:
                    reported.add(key)
                    rep.error(c["where"], "uses image library %d, but no %d*.icl file is in DWIN_SET" % (lib, lib))
                continue
            name, count = icl[lib]
            if count and top is not None and top >= count:
                rep.warn(c["where"], "uses image %d of %s, which seems to hold %d images (0 to %d)"
                         % (top, name, count, count - 1))
        for f in c["fonts"]:
            if f not in font_ids and ("font", f) not in reported:
                reported.add(("font", f))
                rep.warn(c["where"], "uses font file %d, which is not in DWIN_SET. Fine only if it is already in the display's flash." % f)
    bg = cfg["background_icl"]
    pages = {c["page"] for c in controls} | {t["page"] for t in touches}
    if bg in icl:
        name, count = icl[bg]
        if count:
            for p in sorted(pages):
                if p >= count:
                    rep.warn("page %d" % p, "has controls but no background image in %s (%d images)" % (name, count))
    elif pages:
        rep.warn("DWIN_SET", "background library %d.icl not found (set in tools/dwin_check_config.json)" % bg)


# ---------------------------------------------------------------- output

def table(rows):
    out = ["| # | Where | What |", "|---|---|---|"]
    for i, (w, t) in enumerate(rows, 1):
        out.append("| %d | %s | %s |" % (i, w.replace("|", "/"), t.replace("|", "/")))
    return "\n".join(out)


def write_report(rep, dwin_set_rel, summary_path):
    lines = ["## DWIN check", ""]
    if rep.errors:
        lines.append("**%s, %s.** Fix the errors before review." % (plural(len(rep.errors), "error"), plural(len(rep.warnings), "warning")))
    elif rep.warnings:
        lines.append("**No errors, %s.** Look at the warnings before review." % plural(len(rep.warnings), "warning"))
    else:
        lines.append("**No errors or warnings.**")
    lines.append("")
    lines.append("DWIN_SET: `%s`" % dwin_set_rel)
    lines.append("")
    if rep.errors:
        lines += ["### Errors", "", table(rep.errors), ""]
    if rep.warnings:
        lines += ["### Warnings", "", table(rep.warnings), ""]
    if rep.read:
        lines += ["### What was read", ""] + ["- %s" % r for r in rep.read] + [""]
    if rep.not_read:
        lines += ["### Not read", ""] + ["- %s" % r for r in rep.not_read] + [""]
    lines += ["### Not checked here", "",
              "Key codes against firmware, page flow, states, colours, text fit on the real font, and match to Figma. "
              "These are covered by the review and the on-device test.", ""]
    text = "\n".join(lines)
    print(text)
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as f:
            f.write(text + "\n")


def run(root=None, summary_path=None):
    global ROOT, CONFIG_PATH
    if root:
        ROOT = os.path.abspath(root)
        CONFIG_PATH = os.path.join(ROOT, "tools", "dwin_check_config.json")
    cfg = load_config()
    rep = Report()
    dwin_set = find_dwin_set(cfg)
    if dwin_set is None:
        rep.read.append("No DWIN_SET folder found. Nothing to check.")
        write_report(rep, "(none)", summary_path)
        return 0
    rel = os.path.relpath(dwin_set, ROOT)
    files = sorted(f for f in os.listdir(dwin_set)
                   if os.path.isfile(os.path.join(dwin_set, f)) and not f.startswith("."))
    if not files:
        rep.read.append("DWIN_SET is empty. Nothing to check.")
        write_report(rep, rel, summary_path)
        return 0

    ranges = check_files(dwin_set, files, cfg, rep)
    rep.read.append("%d files in DWIN_SET, %d with file IDs" % (len(files), len(ranges)))

    icl = {}
    font_ids = set()
    for fid, last, name, size in ranges:
        ext = os.path.splitext(name)[1].lower()
        if ext == ".icl":
            count, _ = icl_count(os.path.join(dwin_set, name))
            if count is None:
                rep.not_read.append("%s: header is not DGUS_3, image count not read" % name)
            else:
                rep.read.append("%s: about %d images" % (name, count))
            icl[fid] = (name, count)
        elif fid not in (13, 14, 22):
            font_ids.add(fid)

    vp_map = read_vp_map(os.path.join(ROOT, cfg["vp_map"]), rep)

    uses, controls, touches = [], [], []
    touch_files = [n for n in files if leading_id(n) == 13 and n.lower().endswith(".bin")]
    show_files = [n for n in files if leading_id(n) == 14 and n.lower().endswith(".bin")]
    if not touch_files:
        rep.warn("DWIN_SET", "no 13*.bin touch file")
    if not show_files:
        rep.warn("DWIN_SET", "no 14*.bin display file")
    for n in touch_files:
        with open(os.path.join(dwin_set, n), "rb") as f:
            u, t = parse_touch(f.read(), cfg, rep, n)
        uses += u
        touches += t
    for n in show_files:
        with open(os.path.join(dwin_set, n), "rb") as f:
            u, c = parse_display(f.read(), cfg, rep, n)
        uses += u
        controls += c

    bg = icl.get(cfg["background_icl"], (None, None))[1]
    check_vps(uses, vp_map, cfg, rep)
    check_touches(touches, cfg, rep, bg)
    check_images(controls, touches, icl, font_ids, cfg, rep)

    write_report(rep, rel, summary_path)
    return 1 if rep.errors else 0


if __name__ == "__main__":
    root_arg = sys.argv[1] if len(sys.argv) > 1 else None
    sys.exit(run(root_arg, os.environ.get("GITHUB_STEP_SUMMARY")))
