"""Build a LightBurn test grid (.lbrn2) and its cell map from a plan file.

    python make_test_grid.py plan.json

The plan is JSON. See ../assets/plan-example.json. Speeds are in mm/min.
Writes <name>.lbrn2 and <name>-map.md next to the plan, reads the project back and
compares every cell with the plan. Exit code 1 means nothing usable was written.

Layer C00 is the guide layer (Output off). Burned labels are layer C01 and run first.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lbrn2  # noqa: E402

PARAMS = {"speed": "Speed (mm/min)", "power": "Power (%)", "passes": "Passes",
          "interval": "Interval (mm)"}


def value_label(param, v):
    if param == "power":
        return f"{lbrn2.fmt(v)}%"
    if param == "passes":
        return f"P{int(v)}"
    if param == "interval":
        return f"{v:.2f}"
    return lbrn2.fmt(v)


def shape_size(s):
    if s["type"] == "circle":
        return s["diameter"], s["diameter"]
    if s["type"] == "square":
        return s["size"], s["size"]
    if s["type"] == "rect":
        return s["width"], s["height"]
    raise ValueError(f"shape type must be square, circle or rect, not {s['type']!r}")


def build(plan):
    rows, cols = plan["rows"], plan["cols"]
    mode = plan.get("mode", "line")
    layout = plan.get("layout", "layer-per-cell")
    fixed = dict(plan.get("fixed", {}))
    for axis in (rows, cols):
        if axis["param"] not in PARAMS:
            raise ValueError(f"param must be one of {sorted(PARAMS)}")
        if not axis["values"]:
            raise ValueError("each axis needs at least one value")
    if rows["param"] == cols["param"]:
        raise ValueError("rows and cols must vary different settings")
    varied = {rows["param"], cols["param"]}
    if "interval" in varied and mode != "fill":
        raise ValueError("interval can only be varied in a Fill test (mode: fill)")
    needed = {"speed", "power", "passes"} | ({"interval"} if mode == "fill" else set())
    missing = needed - varied - set(fixed)
    if missing:
        raise ValueError(f"the plan's 'fixed' block must give: {sorted(missing)}")
    if layout not in ("layer-per-cell", "power-scale"):
        raise ValueError("layout must be layer-per-cell or power-scale")
    if layout == "power-scale":
        if "power" not in varied:
            raise ValueError("the power-scale layout needs power on one axis")
        if plan.get("device_uses_min_power"):
            raise ValueError("this device uses Min Power, so Power Scale is not a simple "
                             "percentage of the layer power; use layer-per-cell")

    shapes = plan.get("shapes") or [{"type": "square", "size": 8}]
    gap = plan.get("gap", 4)
    sizes = [shape_size(s) for s in shapes]
    cell_w = sum(w for w, _ in sizes) + gap * (len(sizes) - 1)
    cell_h = max(h for _, h in sizes)
    lab = plan.get("labels", {})
    burn = bool(lab.get("burn", True))
    lab_h = lab.get("height", 3.0)
    row_text = [value_label(rows["param"], v) for v in rows["values"]]
    col_text = [value_label(cols["param"], v) for v in cols["values"]]
    row_lab_w = max(lbrn2.label_width(t, lab_h) for t in row_text)
    widest_col = max(lbrn2.label_width(t, lab_h) for t in col_text)
    pitch_x = max(cell_w, widest_col) + gap
    pitch_y = cell_h + gap
    ox, oy = plan.get("origin", [10, 10])
    grid_x = ox + row_lab_w + gap                 # left edge of the first cell
    n_r, n_c = len(rows["values"]), len(cols["values"])
    top = oy + n_r * pitch_y - gap                # top edge of the first row

    p = lbrn2.Project(device=plan.get("device", ""), notes=plan.get("title", ""))
    label_layer = None
    if burn:
        for k in ("speed", "power"):
            if k not in lab:
                raise ValueError(f"burned labels need labels.{k} (or set labels.burn false)")
        label_layer = p.layer("engrave", "fill", lab["speed"], lab["power"],
                              air=lab.get("air", False), interval=lab.get("interval", 0.1),
                              name="LABELS")

    def put_label(text, x, y, align):
        if burn:
            p.label(label_layer, text, x, y, lab_h, align)
        else:
            p.note(text, x, y + lab_h / 2, lab_h, align)

    for r, text in enumerate(row_text):
        cy = top - r * pitch_y - cell_h / 2
        put_label(text, grid_x - gap, cy - lab_h / 2, 2)
    for c, text in enumerate(col_text):
        put_label(text, grid_x + c * pitch_x + cell_w / 2, top + gap, 1)

    role = "engrave" if mode == "fill" else "cut"
    cells, layer_for = [], {}
    for r, rv in enumerate(rows["values"]):
        for c, cv in enumerate(cols["values"]):
            s = dict(fixed)
            s[rows["param"]], s[cols["param"]] = rv, cv
            scale = None
            if layout == "power-scale":
                top_power = max(rows["values"] if rows["param"] == "power" else cols["values"])
                scale = None if s["power"] == top_power else 100.0 * s["power"] / top_power
                key = tuple(sorted((k, v) for k, v in s.items() if k != "power"))
                layer_power = top_power
            else:
                key, layer_power = (r, c), s["power"]
            if key not in layer_for:
                name = (f"{lbrn2.fmt(s['speed'])} mm/min {lbrn2.fmt(layer_power)}%"
                        + (f" x{int(s['passes'])}" if s["passes"] != 1 else ""))
                layer_for[key] = p.layer(
                    role, mode, s["speed"], layer_power, passes=s["passes"],
                    air=fixed.get("air", False), interval=s.get("interval", 0.1),
                    min_power=0 if layout == "power-scale" else None, name=name)
            layer = layer_for[key]
            x = grid_x + c * pitch_x
            cy = top - r * pitch_y - cell_h / 2
            centres = []
            for shape, (w, h) in zip(shapes, sizes):
                if shape["type"] == "circle":
                    p.ellipse(layer, x + w / 2, cy, w / 2, power_scale=scale)
                else:
                    p.rect(layer, x, cy - h / 2, w, h, power_scale=scale)
                centres.append((x + w / 2, cy))
                x += w + gap
            cells.append(dict(cell=f"R{r + 1}C{c + 1}", layer=layer, scale=scale,
                              layer_power=layer_power, centres=centres, **s))

    b = p.bounds() or (ox, oy, ox, oy)
    if burn is False:
        b = (min(b[0], ox), b[1], b[2], max(b[3], top + gap + lab_h))
    p.note(f"{plan.get('title', 'Test grid')}: rows {PARAMS[rows['param']]}, "
           f"cols {PARAMS[cols['param']]}", ox, b[3] + 3)
    return p, cells, shapes, b


def read_back(path, cells, shapes):
    """Compare the written file with the plan. Returns a list of differences."""
    doc = lbrn2.read(path)
    by_index = {lay["index"]: lay for lay in doc["layers"]}
    diffs = []
    guide = by_index.get(lbrn2.GUIDE)
    if guide is None or guide["output"]:
        diffs.append("layer C00 is not an Output-off guide layer")
    order = [lay["index"] for lay in doc["layers"]]
    if order != sorted(order) or [lay["priority"] for lay in doc["layers"]] != list(
            range(len(order))):
        diffs.append("layer numbers, file order and priority do not agree")
    found = [s for s in doc["shapes"] if s["type"] in ("Rect", "Ellipse")]
    for cell in cells:
        lay = by_index.get(cell["layer"])
        mine = [s for s in found if s["layer"] == cell["layer"] and any(
            abs((s["bbox"][0] + s["bbox"][2]) / 2 - cx) < 1e-3
            and abs((s["bbox"][1] + s["bbox"][3]) / 2 - cy) < 1e-3
            for cx, cy in cell["centres"])]
        if lay is None or len(mine) != len(shapes):
            diffs.append(f"{cell['cell']}: expected {len(shapes)} shapes on its layer, "
                         f"found {len(mine)}")
            continue
        if abs(lay["speed"] - cell["speed"]) > 0.01:
            diffs.append(f"{cell['cell']}: speed {lay['speed']:.2f}, plan {cell['speed']}")
        if lay["passes"] != int(cell["passes"]):
            diffs.append(f"{cell['cell']}: passes {lay['passes']}, plan {cell['passes']}")
        for s in mine:
            eff = lbrn2.effective_power(lay["power"], s["power_scale"])
            if abs(eff - cell["power"]) > 0.01:
                diffs.append(f"{cell['cell']}: power {eff:.2f} %, plan {cell['power']} %")
        if "interval" in cell and lay["mode"] == "fill" and abs(
                (lay["interval"] or 0) - cell["interval"]) > 1e-6:
            diffs.append(f"{cell['cell']}: interval {lay['interval']}, plan {cell['interval']}")
    return diffs


def cell_map(plan, cells, shapes, bounds, out_name):
    rows, cols = plan["rows"], plan["cols"]
    lab = plan.get("labels", {})
    f = lbrn2.fmt
    lines = [f"# {plan.get('title', 'Test grid')}: cell map", "",
             f"Project: `{out_name}`. R1 is the top row and C1 the left column. "
             "Positions are in mm with Y up, as generated. If you move the grid in "
             "LightBurn, identify cells by their settings, not by these positions.", "",
             f"Footprint of everything that burns: X {f(bounds[0])} to {f(bounds[2])}, "
             f"Y {f(bounds[1])} to {f(bounds[3])} "
             f"({f(bounds[2] - bounds[0])} x {f(bounds[3] - bounds[1])} mm).", ""]
    if lab.get("burn", True):
        lines += [f"Labels: layer C01, Fill, {f(lab['speed'])} mm/min, {f(lab['power'])}%, "
                  f"{f(lab.get('interval', 0.1))} mm interval. They run first.", ""]
    else:
        lines += ["Labels: on layer C00, Output off. They do not burn.", ""]
    lines += [f"Each cell: " + ", ".join(
        f"{s['type']} {f(max(shape_size(s)))} mm" for s in shapes) + ".", "",
        "| Cell | Layer | Speed (mm/min) | Layer power (%) | Power Scale | Power (%) | "
        "Passes | Shape centres |", "|---|---|---|---|---|---|---|---|"]
    for c in cells:
        centres = " ".join(f"({f(x)}, {f(y)})" for x, y in c["centres"])
        scale = "none" if c["scale"] is None else f(c["scale"])
        lines.append(f"| {c['cell']} | C{c['layer']:02d} | {f(c['speed'])} | "
                     f"{f(c['layer_power'])} | {scale} | {f(c['power'])} | "
                     f"{int(c['passes'])} | {centres} |")
    lines += ["", "Status: generated and read back. Not yet opened in LightBurn.", ""]
    return "\n".join(lines)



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
        project, cells, shapes, bounds = build(plan)
        bed = plan.get("bed")
        project.write(out, bed=(bed["width"], bed["height"]) if bed else None,
                      max_speed=plan.get("max_speed"),
                      device_uses_min_power=plan.get("device_uses_min_power", False))
    except (ValueError, KeyError) as e:
        print(f"STOP: {e}")
        if "output layers" in str(e):
            print("Use fewer cells, or the power-scale layout if the device has no Min Power.")
        return 1
    diffs = read_back(out, cells, shapes)
    if diffs:
        out.unlink()
        print("STOP: the file did not match the plan and was removed:")
        print("\n".join(f"  - {d}" for d in diffs))
        return 1
    map_path = plan_path.with_name(f"{name}-map.md")
    map_path.write_text(cell_map(plan, cells, shapes, bounds, out.name), encoding="utf-8",
                        newline="\n")
    f = lbrn2.fmt
    print(f"Wrote {out.name} and {map_path.name}")
    print(f"Layers: {len(project.layers) - 1} output + C00 guide (Output off)")
    print(f"Read back: {len(cells)} cells, {len(cells) * len(shapes)} test shapes, all match")
    print(f"Burn footprint: X {f(bounds[0])}-{f(bounds[2])}, Y {f(bounds[1])}-{f(bounds[3])} mm")
    if not plan.get("bed"):
        print("NOTE: no bed size in the plan, so the work-area check was skipped")
    print("Not opened in LightBurn yet. Review it there before use.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
