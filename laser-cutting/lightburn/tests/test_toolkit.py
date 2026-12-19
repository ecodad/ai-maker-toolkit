"""Run from laser-cutting/lightburn:  python -m unittest discover tests"""
import json
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lib"))
import lbrn2  # noqa: E402

SKILLS = ROOT / "skills"


def run(script, *args):
    return subprocess.run([sys.executable, str(script), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8")


class Library(unittest.TestCase):
    def test_power_scale_is_percent_of_layer_power(self):
        self.assertEqual(lbrn2.effective_power(60, 100), 60)
        self.assertEqual(lbrn2.effective_power(60, 50), 30)
        self.assertEqual(lbrn2.effective_power(60), 60)

    def test_guide_layer_is_c00_output_off(self):
        p = lbrn2.Project()
        cut = p.layer("cut", "line", 600, 80)
        p.rect(cut, 5, 5, 10, 10)
        root = ET.fromstring(p.xml())
        first = root.find("CutSetting")
        self.assertEqual(first.find("index").get("Value"), "0")
        self.assertEqual(first.find("doOutput").get("Value"), "0")

    def test_speed_is_stored_in_mm_per_second(self):
        p = lbrn2.Project()
        cut = p.layer("cut", "line", 6000, 100)
        p.rect(cut, 0, 0, 1, 1)
        speeds = [c.find("speed").get("Value") for c in ET.fromstring(p.xml()).findall("CutSetting")]
        self.assertEqual(speeds[1], "100")

    def test_number_order_and_priority_agree(self):
        p = lbrn2.Project()
        a = p.layer("engrave", "fill", 3000, 8)
        b = p.layer("cut", "line", 600, 100)
        c = p.layer("outline", "line", 600, 100)
        self.assertEqual((a, b, c), (1, 2, 3))
        cs = ET.fromstring(p.xml()).findall("CutSetting")
        self.assertEqual([x.find("index").get("Value") for x in cs], ["0", "1", "2", "3"])
        self.assertEqual([x.find("priority").get("Value") for x in cs], ["0", "1", "2", "3"])
        self.assertEqual(cs[1].get("type"), "Scan")
        self.assertEqual(cs[1].find("interval").get("Value"), "0.1")

    def test_engraving_cannot_be_added_after_a_cut(self):
        p = lbrn2.Project()
        p.layer("cut", "line", 600, 100)
        with self.assertRaises(ValueError):
            p.layer("engrave", "fill", 3000, 8)
        with self.assertRaises(ValueError):
            p.layer("mark", "line", 3000, 8)

    def test_no_more_than_29_output_layers(self):
        p = lbrn2.Project()
        for _ in range(29):
            p.layer("cut", "line", 600, 100)
        with self.assertRaises(ValueError):
            p.layer("cut", "line", 600, 100)

    def test_negative_or_off_bed_output_is_refused(self):
        p = lbrn2.Project()
        cut = p.layer("cut", "line", 600, 100)
        p.rect(cut, -1, 5, 10, 10)
        self.assertTrue(any("negative" in m for m in p.problems()))
        q = lbrn2.Project()
        cut = q.layer("cut", "line", 600, 100)
        q.rect(cut, 295, 5, 10, 10)
        self.assertTrue(any("outside" in m for m in q.problems(bed=(300, 300))))
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                q.write(Path(d) / "x.lbrn2", bed=(300, 300))
            self.assertFalse((Path(d) / "x.lbrn2").exists())

    def test_guide_shapes_may_sit_off_the_material(self):
        p = lbrn2.Project()
        cut = p.layer("cut", "line", 600, 100)
        p.rect(cut, 5, 5, 10, 10)
        p.note("off the sheet", -20, -5)
        self.assertEqual(p.problems(bed=(300, 300)), [])

    def test_speed_limit(self):
        p = lbrn2.Project()
        cut = p.layer("cut", "line", 7000, 100)
        p.rect(cut, 5, 5, 10, 10)
        self.assertTrue(any("above the limit" in m for m in p.problems(max_speed=6000)))

    def test_label_segments_do_not_overlap(self):
        # Fill uses even-odd, so overlapping boxes would leave holes.
        for ch in lbrn2.LABEL_CHARS:
            boxes = []
            for poly in lbrn2._GLYPHS[ch](10.0):
                xs, ys = [p[0] for p in poly], [p[1] for p in poly]
                boxes.append((min(xs), min(ys), max(xs), max(ys), len(poly) == 4 and
                              len(set(xs)) == 2))
            rects = [b for b in boxes if b[4]]
            for i, a in enumerate(rects):
                for b in rects[i + 1:]:
                    overlap = min(a[2], b[2]) - max(a[0], b[0]) > 1e-9 and \
                        min(a[3], b[3]) - max(a[1], b[1]) > 1e-9
                    self.assertFalse(overlap, f"segments overlap in {ch!r}")

    def test_label_rejects_other_characters(self):
        p = lbrn2.Project()
        eng = p.layer("engrave", "fill", 3000, 8)
        with self.assertRaises(ValueError):
            p.label(eng, "mm/min", 5, 5)

    def test_round_trip(self):
        p = lbrn2.Project(device="My Laser")
        eng = p.layer("engrave", "fill", 3000, 8, interval=0.12, air=True)
        cut = p.layer("cut", "line", 480, 60, passes=3)
        p.label(eng, "60%", 10, 30)
        p.rect(cut, 10, 10, 8, 8, power_scale=50)
        p.ellipse(cut, 30, 14, 2)
        with tempfile.TemporaryDirectory() as d:
            doc = lbrn2.read(p.write(Path(d) / "t.lbrn2", bed=(300, 300)))
        self.assertEqual(doc["device"], "My Laser")
        lay = {x["index"]: x for x in doc["layers"]}
        self.assertFalse(lay[0]["output"])
        self.assertEqual(lay[1]["mode"], "fill")
        self.assertAlmostEqual(lay[1]["interval"], 0.12)
        self.assertAlmostEqual(lay[2]["speed"], 480)
        self.assertEqual(lay[2]["passes"], 3)
        rect = next(s for s in doc["shapes"] if s["type"] == "Rect")
        self.assertEqual(rect["bbox"], (10, 10, 18, 18))
        self.assertEqual(lbrn2.effective_power(lay[2]["power"], rect["power_scale"]), 30)
        circ = next(s for s in doc["shapes"] if s["type"] == "Ellipse")
        self.assertEqual(circ["bbox"], (28, 12, 32, 16))


class Scripts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def plan(self, skill, **changes):
        plan = json.loads((SKILLS / skill / "assets" / "plan-example.json").read_text("utf-8"))
        plan.update(changes)
        path = self.dir / "plan.json"
        path.write_text(json.dumps(plan), encoding="utf-8")
        return path, plan

    def test_grid_layer_per_cell(self):
        path, plan = self.plan("laser-test-grid")
        r = run(SKILLS / "laser-test-grid/scripts/make_test_grid.py", path)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        doc = lbrn2.read(self.dir / f"{plan['name']}.lbrn2")
        self.assertEqual(len(doc["layers"]), 27)            # C00 + labels + 25 cells
        self.assertEqual(doc["layers"][1]["name"], "LABELS")
        self.assertEqual(doc["layers"][1]["mode"], "fill")
        self.assertEqual(sum(s["type"] in ("Rect", "Ellipse") for s in doc["shapes"]), 50)
        speeds = {round(x["speed"]) for x in doc["layers"][2:]}
        self.assertEqual(speeds, {300, 450, 600, 750, 900})
        self.assertIn("| R1C1 | C02 | 300 | 60 | none | 60 | 1 |",
                      (self.dir / f"{plan['name']}-map.md").read_text("utf-8"))
        # the checker finds nothing wrong with it
        c = run(SKILLS / "laser-file-check/scripts/check_lbrn2.py",
                self.dir / f"{plan['name']}.lbrn2", "--bed", 300, 300, "--max-speed", 6000)
        self.assertEqual(c.returncode, 0, c.stdout + c.stderr)

    def test_grid_power_scale_layout(self):
        path, plan = self.plan("laser-test-grid", layout="power-scale")
        r = run(SKILLS / "laser-test-grid/scripts/make_test_grid.py", path)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        doc = lbrn2.read(self.dir / f"{plan['name']}.lbrn2")
        self.assertEqual(len(doc["layers"]), 7)             # C00 + labels + 5 speeds
        self.assertTrue(all(x["power"] == 100 for x in doc["layers"][2:]))
        scales = sorted({s["power_scale"] for s in doc["shapes"]
                         if s["type"] == "Rect" and s["power_scale"]})
        self.assertEqual(scales, [60, 70, 80, 90])

    def test_grid_refuses_power_scale_on_min_power_device(self):
        path, _ = self.plan("laser-test-grid", layout="power-scale", device_uses_min_power=True)
        r = run(SKILLS / "laser-test-grid/scripts/make_test_grid.py", path)
        self.assertEqual(r.returncode, 1)
        self.assertIn("Min Power", r.stdout)

    def test_grid_refuses_to_overwrite_and_to_leave_the_bed(self):
        path, plan = self.plan("laser-test-grid")
        script = SKILLS / "laser-test-grid/scripts/make_test_grid.py"
        self.assertEqual(run(script, path).returncode, 0)
        self.assertEqual(run(script, path).returncode, 1)
        path, plan = self.plan("laser-test-grid", name="tiny", bed={"width": 60, "height": 60})
        r = run(script, path)
        self.assertEqual(r.returncode, 1)
        self.assertFalse((self.dir / "tiny.lbrn2").exists())

    def test_fit_tests(self):
        path, plan = self.plan("laser-fit-tests")
        r = run(SKILLS / "laser-fit-tests/scripts/make_fit_tests.py", path)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        doc = lbrn2.read(self.dir / f"{plan['name']}.lbrn2")
        self.assertEqual([x["name"] for x in doc["layers"]],
                         ["C00", "LABELS", "INNER CUTS", "OUTLINES"])
        slots = sorted(round(s["bbox"][2] - s["bbox"][0], 2) for s in doc["shapes"]
                       if s["layer"] == 2)
        self.assertEqual(slots, [2.7, 2.75, 2.8, 2.85, 2.9, 2.95, 3.0])
        self.assertEqual(sum(s["layer"] == 3 for s in doc["shapes"]), 5)
        c = run(SKILLS / "laser-file-check/scripts/check_lbrn2.py",
                self.dir / f"{plan['name']}.lbrn2", "--bed", 300, 300)
        self.assertEqual(c.returncode, 0, c.stdout + c.stderr)

    def test_checker_flags_cut_before_engrave_and_scaled_power(self):
        bad = self.dir / "bad.lbrn2"
        bad.write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n<LightBurnProject AppVersion="2.2.01">'
            '<CutSetting type="Cut"><index Value="1"/><name Value="C01"/><maxPower Value="20"/>'
            '<speed Value="10"/><priority Value="0"/></CutSetting>'
            '<CutSetting type="Scan"><index Value="2"/><name Value="C02"/><maxPower Value="8"/>'
            '<speed Value="50"/><priority Value="1"/></CutSetting>'
            '<Shape Type="Rect" CutIndex="1" PowerScale="30" W="10" H="10" Cr="0">'
            '<XForm>1 0 0 1 20 20</XForm></Shape>'
            '<Shape Type="Rect" CutIndex="2" W="10" H="10" Cr="0"><XForm>1 0 0 1 3 20</XForm>'
            '</Shape></LightBurnProject>', encoding="utf-8")
        c = run(SKILLS / "laser-file-check/scripts/check_lbrn2.py", bad)
        self.assertEqual(c.returncode, 2)
        self.assertIn("6% on 1 shape(s)", c.stdout)            # 20 % x 30
        self.assertIn("Engraving must run first", c.stdout)
        self.assertIn("negative coordinates", c.stdout)

    def test_gcode_checker(self):
        nc = self.dir / "job.nc"
        nc.write_text("\n".join([
            "; LightBurn Core 2.2.02", "G21", "G90",
            "; Scan @ 3000 mm/min, 8% power", "M106 P0 S255", "M05", "G0 X5 Y4 F0",
            "; Layer LABELS", "G91", "G1 X1.25 F3000", "M03 P8 S20.4", "G1 X0.5", "M05",
            "G90", "; Cut @ 360 mm/min, 60% power", "M05", "G0 X10 Y10 F0",
            "; Layer C02", "M03 P30 S76.5", "G1 X20 F360", "G1 Y20", "M05", "M107", ""]),
            encoding="utf-8")
        c = run(SKILLS / "laser-file-check/scripts/check_gcode.py", nc)
        self.assertEqual(c.returncode, 2, c.stdout + c.stderr)
        self.assertIn("| 1 | LABELS | Scan 3000 mm/min, 8% | 3000 | 8% |", c.stdout)
        self.assertIn("the comment says 60% but the moves use 30%", c.stdout)
        self.assertIn("X 6.25 to 20, Y 4 to 20", c.stdout)


class Packaging(unittest.TestCase):
    def test_skill_copies_match_lib(self):
        r = run(ROOT / "tools/sync_lib.py", "--check")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_skill_frontmatter(self):
        for skill in sorted(p for p in SKILLS.iterdir() if p.is_dir()):
            text = (skill / "SKILL.md").read_text("utf-8")
            m = re.match(r"---\n(.*?)\n---\n", text, re.S)
            self.assertIsNotNone(m, skill.name)
            keys = dict(line.split(": ", 1) for line in m.group(1).splitlines())
            self.assertEqual(set(keys), {"name", "description"}, skill.name)
            self.assertEqual(keys["name"], skill.name)
            self.assertRegex(keys["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
            self.assertLessEqual(len(keys["description"]), 1024, skill.name)
            self.assertLess(len(text.splitlines()), 500, skill.name)


if __name__ == "__main__":
    unittest.main()
