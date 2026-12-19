---
name: laser-file-check
description: Read a LightBurn project (.lbrn2) or a LightBurn G-code export (.nc, .gcode, .gc) and report what it will actually do - run order, speed, effective power per shape, passes, bounds and Output switches - with warnings for known faults. Use before running a laser job, when a test did nothing or burned wrong, to compare a file against its plan, or when the user asks what a laser file will do.
---

# Laser file check

Read a laser file and say what it will do, in plain terms, before material is burned. This catches the faults that look fine on screen: a shape that fires at a fraction of its label, a cut that runs before the engraving, a label layer left with Output on.

This skill only reads. It never edits the file, writes G-code or moves a machine.

## 1. Gather

- The file or files to check. A project (`.lbrn2`) and its G-code export together give the best check.
- `laser-profile.md` if it exists: work area, maximum speed, and whether the controller uses Min Power. If it is missing, run the check without those limits and say which checks were skipped. Offer the `laser-setup` skill afterwards.
- What the user expected, if they said: a plan file, a cell map, or "it should cut at 80 %".

## 2. Run the checker

Project file:
```
python scripts/check_lbrn2.py <file>.lbrn2 --bed <width> <height> --max-speed <mm/min>
```
Add `--min-power-device` when the profile says the controller uses Min Power.

G-code export:
```
python scripts/check_gcode.py <file>.nc --bed <width> <height> --max-speed <mm/min>
```
For a GRBL-style export, add `--s-max` with the controller's maximum S value (often 1000) so power shows in percent.

Exit code 0 means no warnings, 2 means warnings, 1 means the file could not be read.

If you cannot run Python, read the file yourself with `references/FORMAT.md` beside you, and say that the check was done by reading, not by the script.

## 3. Report

Lead with the answer to what the user asked. Then, in this order:

1. **Warnings**, each with what to do about it.
2. **Run order**: the layers in order, with mode, speed in mm/min, power and passes. State whether all engraving finishes before the first cut.
3. **Effective power** wherever a shape has Power Scale. Show the sum: "layer 60 %, scale 50, fires at 30 %".
4. **Bounds** of everything that burns, against the work area.
5. **What you could not check.**

Compare against the plan or cell map when there is one, cell by cell, and list only the differences.

Keep it short. Do not paste the whole layer table unless the user asks for it.

## What the checks mean

| Finding | Why it matters | What to do |
|---|---|---|
| A shape's power is lower than its label | Power Scale is a percentage of the layer's power. Layer 20 % with scale 30 fires at 6 %. | Set the layer to the highest power needed and let the scale carry the rest, or use one layer per power. |
| Power Scale with Min Power above 0 on a DSP controller | There the scale works between Min Power and Max Power, so it is not a simple percentage. | Set Min Power to 0 for that layer, or use one layer per power. |
| Fill layer runs after a Line layer | A cut-through frees the part before it is engraved. | In Cuts / Layers, drag the engraving layers above the cut layers. In a generated file, number the layers in run order. |
| C00 has Output on | By this toolkit's convention C00 is the guide layer and never burns. In a hand-made file it may be intended. | Ask the user. Do not assume. |
| Burning shapes at negative coordinates or past the bed | LightBurn refuses to send them. | Move the job, or shorten lines that overrun the material edge. |
| Duplicate shapes | A doubled line burns twice. | Delete the copy (LightBurn: Edit → Delete Duplicates). |
| G-code feed or power differs from the layer comment | The export does not match the layer's stated settings. Power Scale is the usual cause for power. | Check Shape Properties for the shapes on that layer. |
| G-code bounds look wrong | With Start From set to Current Position or User Origin, coordinates are offsets from the start point. | Compare the size, not the position. |

## Limits

- Bounds from a project file are an estimate when it contains text, curves or groups that were moved in LightBurn. LightBurn keeps the old points and stores the move separately. **The exported G-code has the final positions.** Use it when position matters.
- The checker reads LightBurn's layer comments in the G-code. A file from other software, or one that was post-processed, may not have them.
- GRBL-style power words (S on the moves) are parsed but not yet proven against a real export. Treat percent values there as unconfirmed.
- This check does not replace LightBurn's Preview or the user's own review. Say so at the end of every report.
