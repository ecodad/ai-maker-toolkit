---
name: laser-fit-tests
description: Build a sheet of fit-test coupons as an editable LightBurn .lbrn2 project - kerf square, slot ladder, tab, and finger-joint ladder - sized from the user's measured stock, then turn the measurements into kerf, slot width and joint allowance. Use when the user designs tab-and-slot or finger-joint parts for a laser cutter, asks about kerf, press fit, slot width or joint clearance, or wants to test a fit before cutting a full job. Needs laser-profile.md from the laser-setup skill and a proven cut setting.
---

# Laser fit tests

A cut setting that gets through the material does not tell you whether a tab will hold in a slot. This skill makes a small sheet of coupons to cut from the **same stock at the same settings** as the real job, and reads the result.

This skill writes files. It never writes or sends G-code, never moves the machine and never changes the device profile.

## 1. Read the profile and check the prerequisites

Read `laser-profile.md`. If it is missing, stop and run `laser-setup` first.

You need a **proven cut-through setting** for this material and thickness. Kerf changes with speed, power, focus and passes, so a fit test at an unproven setting measures nothing useful. If the profile has none, offer `laser-test-grid` first and stop here.

Ask for anything missing, one question at a time:

- **Measured thickness** of the actual sheet, in mm, taken with calipers. Plywood varies across one sheet, so ask for the thinnest and thickest reading. Nominal thickness is not enough.
- The joint the user is designing: tab in slot, finger joint, or both, and the tab or finger width they plan to use.
- Whether the fit should hold by friction or leave room for glue.

## 2. Propose, then wait

Choose the coupons the job needs:

| Coupon | What it answers | Default |
|---|---|---|
| `kerf_square` | How much material the beam removes | 20 × 20 mm |
| `slot_ladder` | Which drawn slot width grips this stock | 7 slots in 0.05 mm steps, centred on the measured thickness minus the expected kerf, or on the thickness if kerf is unknown |
| `tab` | A real tab to push into the slots | Tongue as wide as the slots are long, as deep as the stock is thick |
| `finger_ladder` | Which allowance makes a finger joint close with no gap | Allowances 0, 0.05, 0.10, 0.15 mm on a 10 mm finger, with a notch piece |

Centre the ladder on what the user has measured or designed. If they have a kerf figure from an earlier test on this stock and setting, use it and say where it came from. Do not assume a kerf.

First reply: 60 words or fewer. List the coupons, the slot widths, the cut setting with its source, the label settings and the footprint. End with "Build it?" Wait for a yes.

## 3. Build

1. Write the plan as JSON. Copy `assets/plan-example.json` and change it. Take `bed` and `max_speed` from the profile. Choose a new `name`.
2. Run:
   ```
   python scripts/make_fit_tests.py <plan>.json
   ```
   It writes `<name>.lbrn2` and `<name>-sheet.md` (what each coupon is and a table for the measurements), then reads the project back and compares it with the plan.
3. If you cannot run Python, say so. Do not write the XML by hand from memory.

What the script guarantees: C00 is the guide layer with Output off; labels engrave first, then slots, then outlines; every coupon is its own shape so it can be moved in LightBurn; nothing that burns is outside the work area.

Tell the user to review the file in LightBurn and play Preview before running it, and that it has not been opened in LightBurn yet. Tell them to cut it from the same sheet as the job, at the same focus.

## 4. Read the result

Ask for the measurements. Record them in the sheet's table. Then work it out with the user:

- **Kerf** = drawn size of the square − measured side. Take both directions. They can differ.
- A slot measures about its drawn width **plus** the kerf. A tab measures about its drawn size **minus** the kerf.
- **Friction fit:** the slot where the tab seats by hand and holds. **Glue fit:** one step wider.
- **Slot width to draw** = the drawn width on that slot's label. For other stock of a different thickness, keep the difference: slot to draw = tab thickness − (measured thickness − chosen drawn width).
- **Finger allowance:** the loosest finger that shows no gap in the notch. The label is the allowance per side.

State each result with the numbers it came from. Separate what was measured from what you calculated. If two readings disagree, say so and suggest which to repeat. Do not average away a disagreement.

Then offer the `laser-results-log` skill to save the result, and to add the kerf and fit to the profile's proven settings.

## Rules

- The results hold for this material, this thickness, this cut setting and this focus. Say so whenever you hand over a number.
- Thickness varies. Remind the user to measure the tab where it enters the slot.
- Burned labels can draw only `0-9 . - % /` and the letters `A C E F H L P U`. Coupon labels are numbers: slot widths and allowances in mm.
- Power Scale is not used here. Every cut shape uses its layer's full setting.
- For the format and the layer rules, read `references/FORMAT.md`.
