# Laser profile

Last updated: YYYY-MM-DD

## Machine
- Machine: [make and model]
- Laser: [type, optical power, wavelength if known]
- Controller family: [G-code | DSP | Galvo]
- Uses Min Power: [no | yes]

## LightBurn
- Version: [for example 2.2.02]
- Device profile name: [exactly as shown in LightBurn]
- Work area: [width] x [height] mm
- Areas not to use: [none | description]
- Origin and job placement: [origin corner; Start From; Job Origin]
- Speed unit LightBurn shows for this device: [mm/s | mm/min | in/min]

## Limits
- Maximum speed: [value] mm/min
- Maximum power: [value] %
- Z moves in generated files: [never | allowed]

## Air, focus and extras
- Air assist: [none | always on | switched by LightBurn]
- Focus: [method]
- Extras: [rotary, camera, pass-through, or none]

## Materials on hand
| Material | Source | Nominal thickness | Measured thickness (mm) | Sheet size (mm) |
|---|---|---|---|---|
| | | | | |

## Proven settings on this machine
Speeds in mm/min. Keep the source with every row.

| Material and thickness | Operation | Mode | Speed (mm/min) | Power (%) | Passes | Air | Interval (mm) | Source and date |
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |

## Label engraving
- Settings for labels that burn: [Fill, speed mm/min, power %, interval mm | none yet: keep labels on screen only]

## Files
- Project folder: [path or description]
- Results folder: [path or description]

## Standing rules
- Record and show every speed in mm/min.
- Never invent a cut setting. Start from my own tests or a cited manufacturer table. New combinations are test points, not proven settings.
- Propose first in 60 words or fewer. Wait for my approval before building a file.
- Layer C00 (black) is the guide layer with Output off. It never burns.
- Engraving and marking run before cutting. Inner cuts run before outlines.
- Power Scale is a percentage of the layer's power (layer 60 % with scale 50 fires at 30 %). Use it only where Min Power is not used or is 0.
- New files only. No overwriting, no device profile changes, no G-code, no machine control.
- I review every file in LightBurn and play Preview before I run it.

## Unknowns to resolve
- [item]: [how to find out]
