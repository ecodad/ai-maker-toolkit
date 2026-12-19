"""Write and read LightBurn .lbrn2 project files. Python standard library only.

A .lbrn2 file is plain XML: one <CutSetting> per layer, then the shapes. LightBurn does
not document the format. Everything here comes from files that LightBurn saved and from
generated files that LightBurn opened and ran. See FORMAT.md for the rules.

Conventions this module enforces:
  * Layer C00 (black) is the guide layer. Output is off. It holds outlines, notes and
    screen-only labels and never burns.
  * Output layers are added in run order and numbered C01, C02, ... in that order.
    The layer number, the order in the file and `priority` always agree.
  * Run order by role: engrave, then mark, then cut (inner cuts), then outline.
  * Speeds are given in mm/min. The file stores mm/s.
  * Y points up. The origin is the lower-left corner.
  * Power Scale on a shape is a percentage of its layer's power:
    layer 60 % with Power Scale 50 fires at 30 %. This holds for devices that have no
    Min Power setting, and for layers whose Min Power is 0.

MIT License. See LICENSE.
"""
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import quoteattr

GUIDE = 0                       # layer C00: Output off
MAX_LAYER = 29                  # LightBurn has layers 00-29
ROLES = ("engrave", "mark", "cut", "outline")
MODES = {"line": "Cut", "fill": "Scan"}
FONT = "Arial,-1,4096,5,400,0,0,0,0,0"


def fmt(v):
    """Number for the XML: up to 4 decimals, no trailing zeros."""
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def effective_power(layer_power, power_scale=None):
    """Power a shape fires at: the layer power times Power Scale / 100."""
    return layer_power if power_scale is None else layer_power * power_scale / 100.0


# ----------------------------------------------------------------------------- writing

class Project:
    """Build a project, check it, write it."""

    def __init__(self, device="", notes=""):
        self.device = device          # optional: the name of the LightBurn device profile
        self.notes = notes
        self.layers = [dict(index=GUIDE, role="guide", mode="line", name="C00", speed=6000,
                            power=0, min_power=0, passes=1, air=False, interval=None,
                            output=False)]
        self.shapes = []              # (layer, xml, bbox)

    def layer(self, role, mode, speed_mm_min, power, passes=1, air=False, interval=0.1,
              min_power=None, name=None):
        """Add an output layer and return its index. Call in run order.

        role: 'engrave', 'mark', 'cut' or 'outline'. mode: 'line' or 'fill'.
        min_power: only for controllers that use Min Power. Default: equal to power.
        """
        if role not in ROLES:
            raise ValueError(f"role must be one of {ROLES}, not {role!r}")
        if mode not in MODES:
            raise ValueError(f"mode must be 'line' or 'fill', not {mode!r}")
        if mode == "fill" and role != "engrave":
            raise ValueError("a Fill layer must have the role 'engrave'")
        last = self.layers[-1]
        if last["role"] != "guide" and ROLES.index(role) < ROLES.index(last["role"]):
            raise ValueError(f"add layers in run order (engrave, mark, cut, outline): "
                             f"{role!r} cannot come after {last['role']!r}")
        if not speed_mm_min > 0:
            raise ValueError("speed must be more than 0 mm/min")
        if not 0 < power <= 100:
            raise ValueError("power must be more than 0 and at most 100 %")
        if int(passes) != passes or passes < 1:
            raise ValueError("passes must be a whole number, 1 or more")
        if mode == "fill" and not interval > 0:
            raise ValueError("a Fill layer needs a line interval above 0 mm")
        index = len(self.layers)
        if index > MAX_LAYER:
            raise ValueError(f"LightBurn has {MAX_LAYER} output layers; this needs more")
        self.layers.append(dict(
            index=index, role=role, mode=mode, name=name or f"C{index:02d}",
            speed=speed_mm_min, power=power,
            min_power=power if min_power is None else min_power,
            passes=int(passes), air=bool(air),
            interval=interval if mode == "fill" else None, output=True))
        return index

    # -- shapes ---------------------------------------------------------------

    def _add(self, layer, xml, bbox):
        if not 0 <= layer < len(self.layers):
            raise ValueError(f"layer {layer} does not exist")
        self.shapes.append((layer, xml, bbox))

    @staticmethod
    def _scale_attr(power_scale):
        if power_scale is None:
            return ""
        if not 0 < power_scale <= 100:
            raise ValueError("Power Scale must be more than 0 and at most 100")
        return f' PowerScale="{fmt(power_scale)}"'

    def rect(self, layer, x0, y0, w, h, corner_r=0, power_scale=None):
        """Rectangle with its lower-left corner at (x0, y0)."""
        self._add(layer,
                  f'    <Shape Type="Rect" CutIndex="{layer}"{self._scale_attr(power_scale)} '
                  f'W="{fmt(w)}" H="{fmt(h)}" Cr="{fmt(corner_r)}">\n'
                  f'        <XForm>1 0 0 1 {fmt(x0 + w / 2)} {fmt(y0 + h / 2)}</XForm>\n'
                  f'    </Shape>', (x0, y0, x0 + w, y0 + h))

    def ellipse(self, layer, cx, cy, rx, ry=None, power_scale=None):
        """Circle (ry omitted) or ellipse centred on (cx, cy)."""
        ry = rx if ry is None else ry
        self._add(layer,
                  f'    <Shape Type="Ellipse" CutIndex="{layer}"{self._scale_attr(power_scale)} '
                  f'Rx="{fmt(rx)}" Ry="{fmt(ry)}">\n'
                  f'        <XForm>1 0 0 1 {fmt(cx)} {fmt(cy)}</XForm>\n'
                  f'    </Shape>', (cx - rx, cy - ry, cx + rx, cy + ry))

    def path(self, layer, subpaths, power_scale=None):
        """One Path shape in absolute coordinates.

        subpaths: list of (points, closed). Each is a chain of straight lines. Write one
        Path per part, so that parts can be moved and nested in LightBurn.
        """
        verts, prims = [], []
        for pts, closed in subpaths:
            base, n = len(verts), len(pts)
            if n < 2:
                raise ValueError("a sub-path needs at least 2 points")
            verts += pts
            prims += [f"L{base + k} {base + k + 1}" for k in range(n - 1)]
            if closed:
                prims.append(f"L{base + n - 1} {base}")
        vl = "".join(f"V{fmt(x)} {fmt(y)}c0x1c1x1" for x, y in verts)
        xs, ys = [p[0] for p in verts], [p[1] for p in verts]
        self._add(layer,
                  f'    <Shape Type="Path" CutIndex="{layer}"{self._scale_attr(power_scale)}>\n'
                  f'        <XForm>1 0 0 1 0 0</XForm>\n'
                  f'        <VertList>{vl}</VertList>\n'
                  f'        <PrimList>{"".join(prims)}</PrimList>\n'
                  f'    </Shape>', (min(xs), min(ys), max(xs), max(ys)))

    def polygon(self, layer, points, power_scale=None):
        """One closed outline."""
        self.path(layer, [(list(points), True)], power_scale)

    def note(self, s, x, y, h=2.6, align=0):
        """Screen-only text on the guide layer. align: 0 left, 1 centre, 2 right.

        LightBurn draws it from the font, so it needs the font on the computer. It never
        burns. For labels that burn, use label().
        """
        self._add(GUIDE,
                  f'    <Shape Type="Text" CutIndex="{GUIDE}" Font="{FONT}" Str={quoteattr(s)} '
                  f'H="{fmt(h)}" LS="0" LnS="0" Ah="{align}" Av="2" Weld="0" HasBackupPath="0">\n'
                  f'        <XForm>1 0 0 1 {fmt(x)} {fmt(y)}</XForm>\n'
                  f'    </Shape>', (x, y, x, y))

    def label(self, layer, s, x, y, h=3.0, align=0):
        """Label that burns: closed segment shapes, one Path, for a Fill or Line layer.

        (x, y) is the lower-left corner of the text (align 0), its bottom centre (1) or
        its lower-right corner (2). Characters: 0-9 . - % / space and A C E F H L P U.
        Needs no font. Returns the width in mm.
        """
        width = label_width(s, h)
        x0 = x - (width / 2 if align == 1 else width if align == 2 else 0)
        subpaths = []
        for ch in s:
            if ch not in _GLYPHS:
                raise ValueError(f"label() cannot draw {ch!r}; use one of {LABEL_CHARS!r}")
            for poly in _GLYPHS[ch](h):
                subpaths.append(([(x0 + px, y + py) for px, py in poly], True))
            x0 += _advance(ch, h)
        if subpaths:
            self.path(layer, subpaths)
        return width

    # -- checks and output ----------------------------------------------------

    def bounds(self, output_only=True):
        """(xmin, ymin, xmax, ymax) of the shapes; None when there are none."""
        boxes = [b for layer, _, b in self.shapes
                 if not output_only or self.layers[layer]["output"]]
        if not boxes:
            return None
        return (min(b[0] for b in boxes), min(b[1] for b in boxes),
                max(b[2] for b in boxes), max(b[3] for b in boxes))

    def problems(self, bed=None, max_speed=None, device_uses_min_power=False):
        """List of faults that must be fixed before the file is used."""
        out = []
        used = {layer for layer, _, _ in self.shapes}
        for lay in self.layers[1:]:
            if lay["index"] not in used:
                out.append(f"layer {lay['name']} has no shapes")
            if max_speed and lay["speed"] > max_speed:
                out.append(f"layer {lay['name']}: {fmt(lay['speed'])} mm/min is above the "
                           f"limit of {fmt(max_speed)} mm/min")
            if device_uses_min_power and lay["min_power"] > 0 and any(
                    layer == lay["index"] and "PowerScale=" in xml
                    for layer, xml, _ in self.shapes):
                out.append(f"layer {lay['name']}: Power Scale with Min Power "
                           f"{fmt(lay['min_power'])} % on a Min Power device does not give "
                           f"layer power x scale. Set Min Power to 0 or use one layer per power")
        b = self.bounds()
        if b:
            if b[0] < 0 or b[1] < 0:
                out.append(f"output shapes reach negative coordinates (X {fmt(b[0])}, "
                           f"Y {fmt(b[1])}); LightBurn will not send them")
            if bed and (b[2] > bed[0] or b[3] > bed[1]):
                out.append(f"output shapes reach X {fmt(b[2])}, Y {fmt(b[3])}, outside the "
                           f"{fmt(bed[0])} x {fmt(bed[1])} mm work area")
        return out

    def xml(self):
        head = '<LightBurnProject AppVersion="2.2.01"'
        if self.device:
            head += f" DeviceName={quoteattr(self.device)}"
        head += (' FormatVersion="1" MaterialHeight="0" MirrorX="False" MirrorY="False">')
        lines = ['<?xml version="1.0" encoding="UTF-8"?>', head]
        for pos, lay in enumerate(self.layers):
            lines += [
                f'    <CutSetting type="{MODES[lay["mode"]]}">',
                f'        <index Value="{lay["index"]}"/>',
                f'        <name Value={quoteattr(lay["name"])}/>',
                f'        <minPower Value="{fmt(lay["min_power"])}"/>',
                f'        <maxPower Value="{fmt(lay["power"])}"/>',
                f'        <speed Value="{fmt(lay["speed"] / 60)}"/>',
                '        <kerf Value="0"/>',
                f'        <numPasses Value="{lay["passes"]}"/>',
                '        <zOffset Value="0"/>',
                '        <zPerPass Value="0"/>',
                f'        <runBlower Value="{1 if lay["air"] else 0}"/>',
            ]
            if lay["mode"] == "fill":
                lines += ['        <scanOpt Value="mergeAll"/>',
                          f'        <interval Value="{fmt(lay["interval"])}"/>',
                          '        <angle Value="0"/>',
                          '        <crossHatch Value="0"/>']
            lines += [f'        <priority Value="{pos}"/>',
                      '        <hide Value="0"/>',
                      f'        <doOutput Value="{1 if lay["output"] else 0}"/>',
                      '    </CutSetting>']
        lines += [xml for _, xml, _ in self.shapes]
        lines += [f'    <Notes ShowOnLoad="0" Notes={quoteattr(self.notes)}/>',
                  '</LightBurnProject>', '']
        return "\n".join(lines)

    def write(self, out, bed=None, max_speed=None, device_uses_min_power=False):
        """Check the project, write it, and parse it back. Faults raise ValueError."""
        faults = self.problems(bed, max_speed, device_uses_min_power)
        if faults:
            raise ValueError("not written:\n  - " + "\n  - ".join(faults))
        out = Path(out)
        out.write_text(self.xml(), encoding="utf-8", newline="\n")
        ET.parse(out)
        return out


# ------------------------------------------------------------------ segment label font

LABEL_CHARS = "0123456789.-%/ ACEFHLPU"
_SEGMENTS = {  # a top, b upper right, c lower right, d bottom, e lower left, f upper left, g middle
    "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd",
    "6": "afgedc", "7": "abcf", "8": "abcdefg", "9": "abcdfg", "-": "g",   # 7 has a hook: not a 1
    "A": "abcefg", "C": "adef", "E": "adefg", "F": "aefg", "H": "bcefg", "L": "def",
    "P": "abefg", "U": "bcdef",
}


def _box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _seven(code):
    def draw(h):
        w, t, g = 0.55 * h, 0.14 * h, 0.03 * h
        seg = {
            "a": _box(t + g, h - t, w - t - g, h),
            "g": _box(t + g, h / 2 - t / 2, w - t - g, h / 2 + t / 2),
            "d": _box(t + g, 0, w - t - g, t),
            "f": _box(0, h / 2 + g, t, h),
            "e": _box(0, 0, t, h / 2 - g),
            "b": _box(w - t, h / 2 + g, w, h),
            "c": _box(w - t, 0, w, h / 2 - g),
        }
        return [seg[s] for s in code]
    return draw


def _slash(h):
    w, t = 0.55 * h, 0.14 * h
    return [(0, 0), (t, 0), (w, h), (w - t, h)]


_GLYPHS = {ch: _seven(code) for ch, code in _SEGMENTS.items()}
_GLYPHS["."] = lambda h: [_box(0, 0, 0.14 * h, 0.14 * h)]
_GLYPHS["/"] = lambda h: [_slash(h)]
_GLYPHS["%"] = lambda h: [_slash(h), _box(0, 0.78 * h, 0.22 * h, h),
                          _box(0.33 * h, 0, 0.55 * h, 0.22 * h)]
_GLYPHS[" "] = lambda h: []


def _advance(ch, h):
    return (0.14 * h if ch == "." else 0.35 * h if ch == " " else 0.55 * h) + 0.22 * h


def label_width(s, h=3.0):
    """Width in mm of a label() string."""
    return sum(_advance(ch, h) for ch in s) - (0.22 * h if s else 0)


# ----------------------------------------------------------------------------- reading

_VERT = re.compile(r"V(-?[0-9.]+(?:e-?[0-9]+)?) (-?[0-9.]+(?:e-?[0-9]+)?)")


def _val(cs, tag, default):
    el = cs.find(tag)
    return float(el.get("Value")) if el is not None and el.get("Value") not in (None, "") else default


def _xform(text):
    try:
        m = [float(v) for v in (text or "").split()]
    except ValueError:
        m = []
    return m if len(m) == 6 else [1, 0, 0, 1, 0, 0]


def _compose(p, c):
    """Matrix for 'apply c, then p'. A matrix is a b c d tx ty: x' = a x + c y + tx."""
    return [p[0] * c[0] + p[2] * c[1], p[1] * c[0] + p[3] * c[1],
            p[0] * c[2] + p[2] * c[3], p[1] * c[2] + p[3] * c[3],
            p[0] * c[4] + p[2] * c[5] + p[4], p[1] * c[4] + p[3] * c[5] + p[5]]


def _apply(m, x, y):
    return m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]


def read(path):
    """Read a .lbrn2 file, also one that LightBurn saved.

    Returns {'app_version', 'device', 'layers': [...], 'shapes': [...]}.
    Layers are in file order with speed in mm/min. Each shape has type, layer, power_scale,
    bbox (xmin, ymin, xmax, ymax) and exact (False when the box is an estimate: text,
    curves, and shapes inside a group that was moved or turned).
    """
    root = ET.parse(path).getroot()
    layers = []
    for pos, cs in enumerate(root.findall("CutSetting")):
        name = cs.find("name")
        index = int(_val(cs, "index", 0))
        layers.append(dict(
            position=pos, index=index,
            name=name.get("Value") if name is not None else f"C{index:02d}",
            mode={"Cut": "line", "Scan": "fill"}.get(cs.get("type"), cs.get("type")),
            speed=_val(cs, "speed", 0) * 60,
            power=_val(cs, "maxPower", 0), min_power=_val(cs, "minPower", None),
            passes=int(_val(cs, "numPasses", 1)), air=_val(cs, "runBlower", None),
            interval=_val(cs, "interval", None), priority=_val(cs, "priority", None),
            output=_val(cs, "doOutput", 1) != 0))
    shared, shapes = {}, []

    def walk(el, parent, exact):
        m = _compose(parent, _xform(el.findtext("XForm")))
        kind = el.get("Type")
        if kind == "Group":
            still = exact and _xform(el.findtext("XForm")) == [1, 0, 0, 1, 0, 0]
            for child in el.findall("Children/Shape"):
                walk(child, m, still)
            return
        pts, ok = [], exact
        if kind == "Rect":
            w, h = float(el.get("W", 0)) / 2, float(el.get("H", 0)) / 2
            pts = [_apply(m, sx * w, sy * h) for sx in (-1, 1) for sy in (-1, 1)]
        elif kind == "Ellipse":
            rx, ry = float(el.get("Rx", 0)), float(el.get("Ry", 0))
            ex = math.hypot(m[0] * rx, m[2] * ry)
            ey = math.hypot(m[1] * rx, m[3] * ry)
            pts = [(m[4] - ex, m[5] - ey), (m[4] + ex, m[5] + ey)]
        elif kind == "Path":
            vl = el.findtext("VertList")
            if vl is None:
                vl = shared.get(el.get("VertID"), "")
            elif el.get("VertID") is not None:
                shared[el.get("VertID")] = vl
            pts = [_apply(m, float(x), float(y)) for x, y in _VERT.findall(vl)]
            ok = ok and vl.count("c0x1c1x1") == len(pts)      # straight lines only
        if not pts:
            pts, ok = [(m[4], m[5])], False
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        scale = el.get("PowerScale")
        shapes.append(dict(type=kind, layer=int(el.get("CutIndex", 0)),
                           power_scale=float(scale) if scale else None,
                           bbox=(min(xs), min(ys), max(xs), max(ys)), exact=ok,
                           text=el.get("Str")))

    for el in root.findall("Shape"):
        walk(el, [1, 0, 0, 1, 0, 0], True)
    return dict(app_version=root.get("AppVersion"), device=root.get("DeviceName") or "",
                layers=layers, shapes=shapes)
