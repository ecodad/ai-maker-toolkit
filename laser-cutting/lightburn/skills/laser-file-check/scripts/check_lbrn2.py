"""Report what a LightBurn project (.lbrn2) will do, and warn about known faults.

    python check_lbrn2.py job.lbrn2 [--bed WIDTH HEIGHT] [--max-speed MM_MIN]
                                    [--min-power-device]

Speeds are reported in mm/min. Works on generated files and on files LightBurn saved.
Exit code 0 = no warnings, 2 = warnings, 1 = the file could not be read.
"""
import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lbrn2  # noqa: E402


def check(path, bed=None, max_speed=None, min_power_device=False):
    """Return (report lines, warnings)."""
    doc = lbrn2.read(path)
    f = lbrn2.fmt
    layers, shapes = doc["layers"], doc["shapes"]
    by_index = {lay["index"]: lay for lay in layers}
    count = Counter(s["layer"] for s in shapes)
    warn = []

    out = [f"# {Path(path).name}", "",
           f"Saved by LightBurn version: {doc['app_version'] or 'not stated'}. "
           f"Device name in the file: {doc['device'] or 'none'}.", "",
           "## Layers, in run order", "",
           "| # | Layer | Mode | Speed (mm/min) | Power (%) | Min Power (%) | Passes | Air | "
           "Output | Shapes |", "|---|---|---|---|---|---|---|---|---|---|"]
    for lay in layers:
        air = "?" if lay["air"] is None else ("on" if lay["air"] else "off")
        minp = "not stored" if lay["min_power"] is None else f(lay["min_power"])
        mode = lay["mode"] + (f" {f(lay['interval'])} mm" if lay["mode"] == "fill"
                              and lay["interval"] else "")
        code = f"C{lay['index']:02d}"
        label = code if lay["name"] == code else f"{code} {lay['name']}"
        out.append(f"| {lay['position'] + 1} | {label} | {mode} | "
                   f"{f(lay['speed'])} | {f(lay['power'])} | {minp} | {lay['passes']} | {air} | "
                   f"{'ON' if lay['output'] else 'off'} | {count.get(lay['index'], 0)} |")

    # order
    idx = [lay["index"] for lay in layers]
    if idx != sorted(idx):
        warn.append("Layer numbers are not in file order. LightBurn may not run the layers "
                    "in the order you expect. Check the order in Cuts / Layers.")
    pri = [lay["priority"] for lay in layers]
    if None not in pri and pri != sorted(pri):
        warn.append("Layer `priority` values disagree with the file order. Check the run "
                    "order in Cuts / Layers and in Preview.")
    burning = [lay for lay in layers if lay["output"] and count.get(lay["index"])]
    seen_line = None
    for lay in burning:
        if lay["mode"] == "line":
            seen_line = seen_line or lay
        elif lay["mode"] == "fill" and seen_line:
            warn.append(f"Fill layer C{lay['index']:02d} runs after Line layer "
                        f"C{seen_line['index']:02d}. If that Line layer cuts through, the "
                        "part can move before it is engraved. Engraving must run first.")
            break

    # guide layer
    guide = by_index.get(lbrn2.GUIDE)
    if guide and guide["output"] and count.get(lbrn2.GUIDE):
        warn.append("C00 has Output ON and holds shapes. In this toolkit C00 is the guide "
                    "layer and never burns. Confirm that these shapes are meant to burn.")

    # per-shape power
    out += ["", "## Power on each shape", ""]
    scaled = False
    for lay in burning:
        mine = [s for s in shapes if s["layer"] == lay["index"]]
        eff = Counter(round(lbrn2.effective_power(lay["power"], s["power_scale"]), 3)
                      for s in mine)
        if any(s["power_scale"] is not None for s in mine):
            scaled = True
            parts = ", ".join(f"{f(p)}% on {n} shape(s)" for p, n in sorted(eff.items()))
            out.append(f"- C{lay['index']:02d}: layer {f(lay['power'])}% with Power Scale: "
                       f"{parts}")
            if lay["min_power"] and (min_power_device or lay["min_power"] > 0):
                note = ("This device uses Min Power, so" if min_power_device else
                        "If this device uses Min Power,")
                warn.append(f"C{lay['index']:02d} has Power Scale shapes and Min Power "
                            f"{f(lay['min_power'])}%. {note} the result is not layer power x "
                            "scale. Devices with no Min Power setting are not affected.")
        else:
            out.append(f"- C{lay['index']:02d}: {f(lay['power'])}% on all {len(mine)} shape(s)")
    if scaled:
        out += ["", "Power Scale is a percentage of the layer power: layer 60% with scale 50 "
                "fires at 30%."]

    # faults on shapes
    for s in shapes:
        if s["layer"] not in by_index:
            warn.append(f"A {s['type']} shape uses layer {s['layer']}, which has no settings.")
            break
    live = [s for s in shapes if by_index.get(s["layer"], {}).get("output")]
    if any(s["type"] == "Text" for s in live):
        warn.append("Text shapes are on an output layer. They burn, and LightBurn draws them "
                    "from the font on this computer. Check them on screen.")
    dup = [k for k, n in Counter((s["type"], s["layer"], tuple(round(v, 3) for v in s["bbox"]))
                                 for s in live if s["type"] != "Text").items() if n > 1]
    if dup:
        warn.append(f"{len(dup)} shape(s) appear more than once at the same place on the same "
                    "layer. A doubled line burns twice.")
    for lay in burning:
        if max_speed and lay["speed"] > max_speed:
            warn.append(f"C{lay['index']:02d} runs at {f(lay['speed'])} mm/min, above the "
                        f"limit of {f(max_speed)} mm/min.")
    for lay in layers:
        if lay["output"] and not count.get(lay["index"]) and lay["index"] != lbrn2.GUIDE:
            out.append(f"- C{lay['index']:02d} has Output on but no shapes.")

    # bounds
    out += ["", "## Bounds of the shapes that burn", ""]
    if live:
        b = (min(s["bbox"][0] for s in live), min(s["bbox"][1] for s in live),
             max(s["bbox"][2] for s in live), max(s["bbox"][3] for s in live))
        exact = all(s["exact"] for s in live)
        out.append(f"X {f(b[0])} to {f(b[2])}, Y {f(b[1])} to {f(b[3])} mm "
                   f"({f(b[2] - b[0])} x {f(b[3] - b[1])} mm)"
                   + ("." if exact else ". This is an estimate: the file has text, curves or "
                      "moved groups. Read the exported G-code for the final positions."))
        if b[0] < 0 or b[1] < 0:
            warn.append("Shapes that burn reach negative coordinates. LightBurn will not "
                        "send shapes outside the work area.")
        if bed and (b[2] > bed[0] or b[3] > bed[1]):
            warn.append(f"Shapes that burn reach X {f(b[2])}, Y {f(b[3])}, outside the "
                        f"{f(bed[0])} x {f(bed[1])} mm work area.")
    else:
        out.append("No shape is on a layer with Output on. Nothing would burn.")
        warn.append("Nothing in this file would burn.")
    if not bed:
        out.append("No bed size was given, so the work-area check was skipped.")

    out += ["", "## Warnings", ""]
    out += [f"- {w}" for w in warn] or ["None from these checks."]
    out += ["", "This report reads the file only. It does not replace LightBurn's Preview "
            "or a check of the exported G-code."]
    return out, warn


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("file")
    ap.add_argument("--bed", nargs=2, type=float, metavar=("WIDTH", "HEIGHT"))
    ap.add_argument("--max-speed", type=float)
    ap.add_argument("--min-power-device", action="store_true",
                    help="the controller uses Min Power (most DSP controllers)")
    a = ap.parse_args(argv)
    try:
        lines, warn = check(a.file, a.bed, a.max_speed, a.min_power_device)
    except Exception as e:                              # unreadable file
        print(f"Could not read {a.file}: {e}")
        return 1
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(lines))
    return 2 if warn else 0


if __name__ == "__main__":
    sys.exit(main())
