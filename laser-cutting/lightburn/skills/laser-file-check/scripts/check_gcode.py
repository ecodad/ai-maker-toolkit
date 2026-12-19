"""Report what a LightBurn G-code export will do. Python standard library only.

    python check_gcode.py job.nc [--bed WIDTH HEIGHT] [--max-speed MM_MIN] [--s-max N]

Reads the layer comments LightBurn writes ("; Cut @ 360 mm/min, 60% power",
"; Layer NAME") and compares them with the feed rates and power words that follow.

Tested on exports from a Snapmaker device profile (M03 P<percent> S<0-255>, M05).
GRBL-style exports (M3/M4 with S words on the moves) are parsed but have not been
checked against a real file: pass --s-max (the controller's $30 value, often 1000) to
turn S values into percent, and treat that part of the report as unproven.

Exit code 0 = no warnings, 2 = warnings, 1 = the file could not be read.
"""
import argparse
import re
import sys
from pathlib import Path

WORD = re.compile(r"([A-Z])(-?\d*\.?\d+)")
DECLARED = re.compile(r";\s*(\w+)\s*@\s*([\d.]+)\s*mm/min,\s*([\d.]+)%\s*power", re.I)
LAYER = re.compile(r";\s*Layer\s+(.+?)(?:\s+Pass\s+(\d+)\s+of\s+(\d+))?\s*$", re.I)


def fmt(v):
    return f"{v:.3f}".rstrip("0").rstrip(".")


def check(path, bed=None, max_speed=None, s_max=None):
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    sections, cur, declared = [], None, None
    x = y = 0.0
    absolute, laser_on, feed, s_word, p_word = True, False, None, None, None
    motion = 0
    box = None
    units_mm = None

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith(";"):
            m = DECLARED.match(line)
            if m:
                declared = dict(mode=m.group(1), speed=float(m.group(2)),
                                power=float(m.group(3)))
                continue
            m = LAYER.match(line)
            if m:
                name = m.group(1).strip()
                if cur is None or cur["name"] != name:
                    cur = dict(name=name, declared=declared, feeds=set(), powers=set(),
                               passes=int(m.group(3) or 1), burn_moves=0)
                    sections.append(cur)
                    declared = None
            continue
        code = line.split(";")[0]
        words = WORD.findall(code.upper())
        if not words:
            continue
        cmds = [(k, float(v)) for k, v in words]
        g = [v for k, v in cmds if k == "G"]
        mcode = [v for k, v in cmds if k == "M"]
        vals = {k: v for k, v in cmds if k not in "GM"}
        if 21 in g:
            units_mm = True
        if 20 in g:
            units_mm = False
        if 90 in g:
            absolute = True
        if 91 in g:
            absolute = False
        if any(v in (3, 4) for v in mcode):
            laser_on = True
            if "P" in vals:
                p_word = vals["P"]
            if "S" in vals:
                s_word = vals["S"]
        if 5 in mcode:
            laser_on = False
        for v in g:
            if v in (0, 1, 2, 3):
                motion = int(v)
        if mcode and not g:
            continue                                   # M106 P0 S255 and similar: not a move
        if "S" in vals:
            s_word = vals["S"]
        if "F" in vals and vals["F"] > 0:
            feed = vals["F"]
        if "X" in vals or "Y" in vals:
            nx = vals.get("X", x if absolute else 0.0)
            ny = vals.get("Y", y if absolute else 0.0)
            nx, ny = (nx, ny) if absolute else (x + nx, y + ny)
            burning = laser_on and motion != 0 and (s_word is None or s_word > 0)
            if burning:
                for px, py in ((x, y), (nx, ny)):
                    box = (px, py, px, py) if box is None else (
                        min(box[0], px), min(box[1], py), max(box[2], px), max(box[3], py))
                if cur is not None:
                    cur["burn_moves"] += 1
                    if feed:
                        cur["feeds"].add(feed)
                    if p_word is not None:
                        cur["powers"].add(("P", p_word))
                    elif s_word is not None:
                        cur["powers"].add(("S", s_word))
            x, y = nx, ny

    warn = []
    out = [f"# {Path(path).name}", ""]
    if units_mm is False:
        warn.append("The file uses G20 (inches). This report assumes millimetres.")
    out += ["## Layers, in the order they run", "",
            "| # | Layer | Declared | Feed found (mm/min) | Power found | Passes | Burn moves |",
            "|---|---|---|---|---|---|---|"]
    cut_seen = None
    for i, s in enumerate(sections, 1):
        d = s["declared"]
        dtxt = f"{d['mode']} {fmt(d['speed'])} mm/min, {fmt(d['power'])}%" if d else "no comment"
        feeds = ", ".join(fmt(v) for v in sorted(s["feeds"])) or "none"
        powers = []
        for kind, v in sorted(s["powers"]):
            if kind == "P":
                powers.append(f"{fmt(v)}%")
            elif s_max:
                powers.append(f"S{fmt(v)} = {fmt(100 * v / s_max)}%")
            else:
                powers.append(f"S{fmt(v)}")
        out.append(f"| {i} | {s['name']} | {dtxt} | {feeds} | {', '.join(powers) or 'none'} | "
                   f"{s['passes']} | {s['burn_moves']} |")
        if d:
            if s["feeds"] and any(abs(v - d["speed"]) > 0.5 for v in s["feeds"]):
                warn.append(f"Layer {s['name']}: the comment says {fmt(d['speed'])} mm/min "
                            f"but the moves use {feeds}.")
            found = {v for k, v in s["powers"] if k == "P"} | (
                {100 * v / s_max for k, v in s["powers"] if k == "S"} if s_max else set())
            if found and any(abs(v - d["power"]) > 0.5 for v in found):
                warn.append(f"Layer {s['name']}: the comment says {fmt(d['power'])}% but the "
                            f"moves use {', '.join(powers)}. That is expected when shapes "
                            "on the layer have Power Scale. Otherwise it is a fault.")
            if max_speed and d["speed"] > max_speed:
                warn.append(f"Layer {s['name']} runs at {fmt(d['speed'])} mm/min, above the "
                            f"limit of {fmt(max_speed)} mm/min.")
            mode = d["mode"].lower()
            if mode == "cut":
                cut_seen = cut_seen or s["name"]
            elif mode == "scan" and cut_seen:
                warn.append(f"Fill layer {s['name']} runs after Line layer {cut_seen}. "
                            "Engraving must finish before any cut frees a part.")
        if s["burn_moves"] == 0:
            warn.append(f"Layer {s['name']} has no move with the laser on.")
    if not sections:
        warn.append("No LightBurn layer comments were found. Is this a LightBurn export?")

    out += ["", "## Bounds of the moves with the laser on", ""]
    if box:
        out.append(f"X {fmt(box[0])} to {fmt(box[2])}, Y {fmt(box[1])} to {fmt(box[3])} mm "
                   f"({fmt(box[2] - box[0])} x {fmt(box[3] - box[1])} mm).")
        out.append("With Start From set to Current Position or User Origin, these are "
                   "offsets from the start point, not bed positions.")
        if bed and (box[0] < 0 or box[1] < 0 or box[2] > bed[0] or box[3] > bed[1]):
            warn.append(f"Laser-on moves leave the {fmt(bed[0])} x {fmt(bed[1])} mm work area. "
                        "This matters when the job uses absolute coordinates.")
    else:
        out.append("No move with the laser on was found.")
        warn.append("Nothing in this file would burn.")
    out += ["", "## Warnings", ""]
    out += [f"- {w}" for w in warn] or ["None from these checks."]
    return out, warn


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("file")
    ap.add_argument("--bed", nargs=2, type=float, metavar=("WIDTH", "HEIGHT"))
    ap.add_argument("--max-speed", type=float)
    ap.add_argument("--s-max", type=float, help="S value that means 100 %% power")
    a = ap.parse_args(argv)
    try:
        lines, warn = check(a.file, a.bed, a.max_speed, a.s_max)
    except OSError as e:
        print(f"Could not read {a.file}: {e}")
        return 1
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(lines))
    return 2 if warn else 0


if __name__ == "__main__":
    sys.exit(main())
