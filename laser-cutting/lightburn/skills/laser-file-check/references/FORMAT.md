# The .lbrn2 format and the rules for generated files

LightBurn does not document its project format. This page comes from files that LightBurn 2.2 saved, and from generated files that LightBurn opened and ran on a G-code diode laser. Treat anything not listed under "Proven" as unproven on your machine.

## Elements

A `.lbrn2` file is plain XML.

| Element | What it holds |
|---|---|
| `<LightBurnProject ...>` | Root element. `DeviceName` is optional: a file without it opened and ran. |
| `<CutSetting type="Cut">` | One Line layer. |
| `<CutSetting type="Scan">` | One Fill layer. It has an `interval` child (line interval in mm). |
| Children of `CutSetting` | `index` (0–29, the layer colour), `name`, `minPower`, `maxPower`, `speed` (mm/s), `numPasses`, `runBlower` (air assist, `1` = on), `priority` (position in the layer list), `doOutput` (`0` = Output off). |
| `<Shape Type="Rect" W= H= Cr=>` | Rectangle, centred on its `XForm` position. `Cr` is the corner radius. |
| `<Shape Type="Ellipse" Rx= Ry=>` | Circle or ellipse, centred on its `XForm` position. |
| `<Shape Type="Path">` | Lines and curves. `<VertList>` holds the points (`V20 -14c0x1c1x1`). `<PrimList>` joins them: `L0 1` is a line from vertex 0 to vertex 1, `B` is a Bézier. |
| `<Shape Type="Text" Str= Font= H= Ah=>` | Text that LightBurn draws from a font. `Ah`: 0 = left, 1 = centre, 2 = right. |
| `<XForm>a b c d tx ty</XForm>` | Position, scale and rotation of a shape, in mm. `1 0 0 1 0 0` means the shape's own coordinates are absolute. |
| `CutIndex` on a shape | The `index` of its layer. |
| `PowerScale` on a shape | Power Scale for that shape, in percent. |

`maxPower2` in saved files is not Min Power. LightBurn keeps it at its own default whatever the layer's power is. Min Power is `minPower`.

## Rules

1. **Layer C00 is the guide layer, with Output off.** It holds the material outline, notes and screen-only labels. It never burns. Labels that must burn go on their own engraving layer.
2. **Engraving runs before cutting.** The run order is: Fill engraving, then marking and scoring lines, then inner cuts (slots, holes), then outlines. A part that has been cut free can shift or drop, so nothing is engraved after a cut.
3. **One order everywhere.** Number the output layers in run order (C01 runs first), write the `<CutSetting>` elements in that order, and set `priority` to the position in the list (0, 1, 2, … with no gaps). A file whose `priority` said "engrave first" but whose engraving layers had higher numbers than the cut layers did not engrave first. `priority` alone is not proven to set the order.
4. **Speed is in mm/min everywhere a person reads it.** The file stores mm/s. Divide mm/min by 60 once when writing: 6000 mm/min is `100`. Convert a source in mm/s (× 60) or in/min (× 25.4) first. If a source gives no unit, ask.
5. **Y points up.** The origin is the lower-left corner. SVG has Y pointing down.
6. **Power Scale is a percentage of the layer's power.** Layer at 60 % with Power Scale 100 fires at 60 %. With Power Scale 50 it fires at 30 %. LightBurn's Shape Properties page says the scale works between Min Power and Max Power, and from 0 on devices that have no Min Power setting. So the simple product holds on G-code devices, and on other controllers only when the layer's Min Power is 0. On a controller that uses Min Power above 0, use one layer per power instead.
7. **Passes belong to the layer.** To give each shape its own pass count, put each shape on its own layer. There are 29 output layers.
8. **LightBurn runs all passes of one shape before the next shape.** Combining shapes into one path does not change this.
9. **One `Path` per part.** A single path that holds every outline on the sheet cannot be split into parts in LightBurn, so the parts cannot be moved or nested.
10. **No output shape at a negative coordinate or outside the work area.** LightBurn refuses to send it. Only guide-layer shapes may sit off the material.
11. **To read a layout that was moved in LightBurn, read the exported G-code.** After a save, LightBurn keeps a moved shape's old points and puts the move in its `XForm`, and identical shapes share one point list.

## Proven

- Line layers, Fill layers with closed-path engraving, rectangles, ellipses, paths, Output-off layers, `numPasses`, `runBlower`, `PowerScale`: opened in LightBurn 2.2 and burned on a Snapmaker 2.0 A350 with the 40 W diode module.
- Guide-layer `Text` shapes written without stored outlines: LightBurn drew them and added the outlines when it saved.

## Not proven

- Anything on a DSP controller (Ruida, Trocen), a galvo, or a CO2 machine.
- `Text` shapes on a Fill layer. This toolkit burns labels as closed segment shapes instead, which need no font.
- The segment labels this module draws. Files with engraved closed paths have run; these exact shapes have not.

## Check a generated file

1. Open it in LightBurn. Check each layer's mode, speed, power and passes in the Cuts / Layers window.
2. Check that C00 shows Output off.
3. Play Preview. All engraving must finish before the first cut.
4. Export the G-code and check its bounds, feed rates and power values.
