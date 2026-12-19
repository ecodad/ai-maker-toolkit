---
name: laser-test-grid
description: Build a custom LightBurn material test grid as an editable .lbrn2 project with every layer's speed, power and passes already set, burned or on-screen labels, and a cell map. Use when the user wants a test grid, material test, power and speed test, pass ladder or engraving test for a laser cutter that runs LightBurn. Needs laser-profile.md from the laser-setup skill.
---

# Laser test grid

Build a test grid as a native LightBurn project. The user opens it, reviews it and runs it. Nothing is set by hand after import, which is the gain over an SVG.

This skill writes files. It never writes or sends G-code, never moves the machine and never changes the device profile.

## 1. Read the profile

Read `laser-profile.md` in the working folder. If it is missing, stop and run the `laser-setup` skill first (or ask the user for the profile). Do not rebuild the profile by asking questions here.

From the profile you need: controller family and whether it uses Min Power, work area, maximum speed, air assist, the material and its measured thickness, proven settings with their sources, and the label engraving settings.

## 2. Propose, then wait

Decide the test with the user's request and the profile:

- **What varies.** Two of: speed, power, passes, and (for Fill tests) line interval. Rows are one, columns the other.
- **Where the values come from.** In this order: the user's own proven settings, then the machine maker's published table for this laser module and material, then values the user gives you. Cite the source. If the source lists settings for other thicknesses or another material, say so: those values are test points here, not known settings. If there is no credible starting point, ask the user for one known setting. **Never invent one.**
- **What is in each cell.** For a cut test, a small square and a small circle side by side show more than one shape: a circle can drop out while a square stays. Defaults: 8 mm square, 4 mm circle, 4 mm between paths.
- **Labels.** If the profile has label engraving settings, burn the labels on the surrounding material so they stay readable when pieces fall out. If not, keep labels on screen only and say so.
- **Layout.** `layer-per-cell` is the default: one layer per cell, easy to review. Use `power-scale` only when the grid needs more than 28 layers or the user asks, and only when the profile says the controller does **not** use Min Power.

Convert every speed to **mm/min** before you show it. mm/s × 60, in/min × 25.4. If a source gives no unit, ask.

First reply: 60 words or fewer. Show the two value lists, the fixed settings, the label settings, the approximate footprint and the source. End with "Build it?" No questionnaire and no full cell list. If you are blocked, ask one short question instead. Wait for a yes.

## 3. Build

1. Write the plan as JSON next to where the project will go. Copy `assets/plan-example.json` and change it. Take `bed`, `max_speed` and `device_uses_min_power` from the profile. Choose a new `name`: the script refuses to overwrite a project.
2. Run:
   ```
   python scripts/make_test_grid.py <plan>.json
   ```
   It writes `<name>.lbrn2` and `<name>-map.md`, reads the project back, and compares every cell with the plan. If anything differs it deletes the project and says why.
3. If you cannot run Python, say so. Do not write the XML by hand from memory.

What the script guarantees:

- C00 is the guide layer with Output off. It holds the on-screen title and any screen-only labels.
- Burned labels are a Fill layer that runs first. Test layers follow in order. Layer number, file order and `priority` agree.
- Labels are made from the same values as the layers.
- Nothing that burns sits at a negative coordinate or outside the work area.
- Speeds are stored as LightBurn expects (mm/s in the file, from your mm/min).

For the format and the rules behind these, read `references/FORMAT.md`.

## 4. Report

Keep the chat summary short: the two files, the number of cells and layers, the footprint, and anything unverified. The cell list stays in the map file, not in the chat.

Always end with the review the user must do in LightBurn before running:

- Device, origin, position on the stock, and clearance round the grid.
- Cuts / Layers against the plan: mode, speed (check the unit LightBurn shows), power, passes, air assist, and that C00 shows Output off.
- Click a shape and confirm its layer matches the label beside it.
- Play Preview. All labels finish before the first cut.
- The machine's normal framing and safety routine. Stay with the laser.

Say plainly that the file was generated and read back but has not been opened in LightBurn.

## Rules

- A value that was not burned on this machine is a test point. Never call it a setting that works.
- Burned labels can draw only `0-9 . - % /` and the letters `A C E F H L P U`. Speeds show as numbers in mm/min, power as `60%`, passes as `P3`. Units and the title are in the on-screen note and the map.
- Power Scale is a percentage of the layer's power: layer 100 % with scale 60 fires at 60 %; layer 60 % with scale 50 fires at 30 %.
- LightBurn runs all passes of one shape before it moves to the next shape. On heat-sensitive material, tell the user this before a many-pass test.
- After the test, offer the `laser-results-log` skill to record what happened.
