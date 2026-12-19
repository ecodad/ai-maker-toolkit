"""Build a sheet of fit-test coupons (.lbrn2) and its record sheet from a plan file.

    python make_fit_tests.py plan.json

The plan is JSON. See ../assets/plan-example.json. Speeds are in mm/min, sizes in mm.
Coupons: kerf_square, slot_ladder, tab, finger_ladder (with its notch piece).
Writes <name>.lbrn2 and <name>-sheet.md next to the plan and reads the project back.

Layers: C00 guide (Output off), C01 labels (Fill, runs first), then inner cuts, then
outlines. Each coupon is its own shape, so it can be moved in LightBurn.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lbrn2  # noqa: E402

MARGIN = 5.0     # material round a slot or under a finger


def build(plan):
    t = plan["thickness"]
    cut = plan["cut"]
    lab = plan.get("labels", {})
    burn = bool(lab.get("burn", True))
    lab_h = lab.get("height", 3.0)
    gap = plan.get("gap", 4.0)
    ox, oy = plan.get("origin", [10, 10])

    p = lbrn2.Project(device=plan.get("device", ""), notes=plan.get("title", ""))
    label_layer = None
    if burn:
        for k in ("speed", "power"):
            if k not in lab:
                raise ValueError(f"burned labels need labels.{k} (or set labels.burn false)")
        label_layer = p.layer("engrave", "fill", lab["speed"], lab["power"],
                              air=lab.get("air", False), interval=lab.get("interval", 0.1),
                              name="LABELS")
    kinds = [c["type"] for c in plan["coupons"]]
    inner = None
    if "slot_ladder" in kinds:
        inner = p.layer("cut", "line", cut["speed"], cut["power"], passes=cut.get("passes", 1),
                        air=cut.get("air", False), name="INNER CUTS")
    outline = p.layer("outline", "line", cut["speed"], cut["power"],
                      passes=cut.get("passes", 1), air=cut.get("air", False), name="OUTLINES")

    def label(text, x, y, align=1):
        if burn:
            p.label(label_layer, text, x, y, lab_h, align)
        else:
            p.note(text, x, y + lab_h / 2, lab_h, align)

    f2 = lambda v: f"{v:.2f}"                                   # noqa: E731
    x = ox
    expect = {"slots": [], "outlines": 0}
    sheet = []
    for c in plan["coupons"]:
        kind = c["type"]
        if kind == "kerf_square":
            s = c.get("size", 20.0)
            p.rect(outline, x, oy, s, s)
            if s >= 3 * lab_h:
                label(lbrn2.fmt(s), x + s / 2, oy + s / 2 - lab_h / 2)
            expect["outlines"] += 1
            sheet.append(f"- **Kerf square**, drawn {f2(s)} x {f2(s)} mm. Measure both "
                         f"directions with calipers. Kerf = {f2(s)} - measured side.")
            x += s + gap
        elif kind == "slot_ladder":
            widths, length = c["widths"], c.get("length", 20.0)
            pitch = max(max(lbrn2.label_width(f2(w), lab_h) for w in widths),
                        max(widths)) + 3.0
            plate_w = 2 * MARGIN + pitch * len(widths)
            plate_h = MARGIN + lab_h + 2.0 + length + MARGIN
            p.rect(outline, x, oy, plate_w, plate_h)
            for i, w in enumerate(widths):
                cx = x + MARGIN + pitch * (i + 0.5)
                p.rect(inner, cx - w / 2, oy + MARGIN + lab_h + 2.0, w, length)
                label(f2(w), cx, oy + MARGIN)
                expect["slots"].append(w)
            expect["outlines"] += 1
            sheet.append(f"- **Slot ladder**, {len(widths)} slots {f2(length)} mm long, drawn "
                         f"{f2(min(widths))} to {f2(max(widths))} mm wide. Push the tab into "
                         "each slot. Record which slot slides and which grips.")
            x += plate_w + gap
        elif kind == "tab":
            w, d = c.get("width", 20.0), c.get("depth", t)
            hw, hh = w + 10.0, 14.0
            p.polygon(outline, [(x, oy), (x + hw, oy), (x + hw, oy + hh),
                                (x + 5 + w, oy + hh), (x + 5 + w, oy + hh + d),
                                (x + 5, oy + hh + d), (x + 5, oy + hh), (x, oy + hh)])
            label(f2(t), x + hw / 2, oy + (hh - lab_h) / 2)
            expect["outlines"] += 1
            sheet.append(f"- **Tab**, tongue {f2(w)} mm wide and {f2(d)} mm deep. The label "
                         f"is the stock thickness you gave ({f2(t)} mm). Measure the tongue's "
                         "thickness where it enters the slot.")
            x += hw + gap
        elif kind == "finger_ladder":
            finger, allow = c.get("finger", 10.0), c["allowances"]
            depth = c.get("depth", t)
            pitch = max(max(lbrn2.label_width(f2(a), lab_h) for a in allow),
                        finger + 2 * max(allow)) + 4.0
            base_h = MARGIN + lab_h + MARGIN
            strip_w = 2 * MARGIN + pitch * len(allow)
            pts = [(x, oy), (x + strip_w, oy), (x + strip_w, oy + base_h)]
            for i in reversed(range(len(allow))):
                cx = x + MARGIN + pitch * (i + 0.5)
                w = finger + 2 * allow[i]
                pts += [(cx + w / 2, oy + base_h), (cx + w / 2, oy + base_h + depth),
                        (cx - w / 2, oy + base_h + depth), (cx - w / 2, oy + base_h)]
                label(f2(allow[i]), cx, oy + MARGIN)
            pts.append((x, oy + base_h))
            p.polygon(outline, pts)
            x += strip_w + gap
            nw, nh = finger + 20.0, depth + 12.0
            p.polygon(outline, [(x, oy), (x + nw, oy), (x + nw, oy + nh),
                                (x + 10 + finger, oy + nh), (x + 10 + finger, oy + nh - depth),
                                (x + 10, oy + nh - depth), (x + 10, oy + nh), (x, oy + nh)])
            expect["outlines"] += 2
            sheet.append(f"- **Finger ladder**, {len(allow)} fingers {f2(depth)} mm deep. Each "
                         f"is drawn {f2(finger)} mm plus twice its label. Try each in the "
                         f"**notch piece** ({f2(finger)} mm notch). Record the loosest finger "
                         "that shows no gap.")
            x += nw + gap
        else:
            raise ValueError(f"unknown coupon type {kind!r}")
    b = p.bounds()
    p.note(plan.get("title", "Fit tests"), ox, b[3] + 3)
    return p, expect, sheet, b


def read_back(path, expect):
    doc = lbrn2.read(path)
    diffs = []
    names = {lay["name"]: lay for lay in doc["layers"]}
    guide = next((lay for lay in doc["layers"] if lay["index"] == lbrn2.GUIDE), None)
    if guide is None or guide["output"]:
        diffs.append("layer C00 is not an Output-off guide layer")
    order = [lay["index"] for lay in doc["layers"]]
    if order != sorted(order) or [lay["priority"] for lay in doc["layers"]] != list(
            range(len(order))):
        diffs.append("layer numbers, file order and priority do not agree")
    if "INNER CUTS" in names:
        idx = names["INNER CUTS"]["index"]
        got = sorted(round(s["bbox"][2] - s["bbox"][0], 4) for s in doc["shapes"]
                     if s["layer"] == idx)
        if got != sorted(round(w, 4) for w in expect["slots"]):
            diffs.append(f"slot widths in the file {got} differ from the plan")
    idx = names["OUTLINES"]["index"]
    n = sum(1 for s in doc["shapes"] if s["layer"] == idx)
    if n != expect["outlines"]:
        diffs.append(f"{n} outlines in the file, {expect['outlines']} planned")
    return diffs


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 1
    plan_path = Path(argv[1])
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    name = plan.get("name", plan_path.stem)
    out = plan_path.with_name(f"{name}.lbrn2")
    if out.exists() and not plan.get("overwrite"):
        print(f"STOP: {out.name} exists. Choose another name or set overwrite to true.")
        return 1
    try:
        project, expect, sheet, b = build(plan)
        bed = plan.get("bed")
        project.write(out, bed=(bed["width"], bed["height"]) if bed else None,
                      max_speed=plan.get("max_speed"))
    except (ValueError, KeyError) as e:
        print(f"STOP: {e}")
        return 1
    diffs = read_back(out, expect)
    if diffs:
        out.unlink()
        print("STOP: the file did not match the plan and was removed:")
        print("\n".join(f"  - {d}" for d in diffs))
        return 1
    f = lbrn2.fmt
    cut, lab = plan["cut"], plan.get("labels", {})
    lines = [f"# {plan.get('title', 'Fit tests')}: record sheet", "",
             f"Project: `{out.name}`. Stock thickness given: {plan['thickness']:.2f} mm.",
             f"Cuts: Line, {f(cut['speed'])} mm/min, {f(cut['power'])}%, "
             f"{cut.get('passes', 1)} pass(es), air assist {'on' if cut.get('air') else 'off'}. "
             "Inner cuts run before outlines.",
             (f"Labels: Fill, {f(lab['speed'])} mm/min, {f(lab['power'])}%. They run first."
              if lab.get("burn", True) else "Labels: on C00, Output off. They do not burn."),
             f"Burn footprint: {f(b[2] - b[0])} x {f(b[3] - b[1])} mm, from "
             f"X {f(b[0])}, Y {f(b[1])}.", "",
             "Cut these at the same settings as the real job. Kerf changes with speed, "
             "power and focus, so a fit found at other settings does not carry over.", "",
             "## Coupons", "", *sheet, "", "## Measurements", "",
             "| Coupon | Drawn | Measured | Reading |", "|---|---|---|---|",
             "| | | | |", "",
             "Status: generated and read back. Not yet opened in LightBurn.", ""]
    sheet_path = plan_path.with_name(f"{name}-sheet.md")
    sheet_path.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"Wrote {out.name} and {sheet_path.name}")
    print(f"Read back: {len(expect['slots'])} slots, {expect['outlines']} outlines, all match")
    print(f"Burn footprint: X {f(b[0])}-{f(b[2])}, Y {f(b[1])}-{f(b[3])} mm")
    if not plan.get("bed"):
        print("NOTE: no bed size in the plan, so the work-area check was skipped")
    print("Not opened in LightBurn yet. Review it there before use.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
