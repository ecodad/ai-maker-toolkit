---
name: laser-setup
description: Interview the user about their laser cutter, LightBurn setup, units, limits and materials, then write a reusable laser-profile.md file that the other laser skills read. Use this first, when the user is new to these laser skills, has no laser-profile.md, changes machine, laser module or controller, or asks to set up or update their laser profile.
---

# Laser setup

Write `laser-profile.md`: one short file that tells any assistant about this user's laser, so the user never answers the same questions twice. The other laser skills (`laser-test-grid`, `laser-file-check`, `laser-fit-tests`, `laser-results-log`) read it before they do anything.

This skill writes a text file. It does not control a machine, change LightBurn settings or create cut files.

## Before you ask anything

1. Look for `laser-profile.md` in the working folder. If it exists, read it, tell the user what it holds in three lines or fewer, and ask what changed. Update only those parts.
2. Read anything the user already supplied: a pasted spec, an old setup note, a LightBurn file, a photo of the machine label. Do not ask for a fact you already have. Confirm it instead.
3. If you have no file access (a chat app), run the same interview and give the finished profile as a file to download, or as one code block to save as `laser-profile.md`.

## How to interview

- Ask **one question at a time**. Wait for the answer.
- Offer the likely answers when there are only a few ("G-code or DSP?").
- Accept "I don't know". Write `unknown` in the profile and say how to find out later. Never fill a gap with a guess, a typical value or a number from memory.
- Stop early if the user wants to. A partial profile with honest `unknown` entries is useful.
- Keep each question to one or two lines. No preamble.

Ask in this order. Skip what you already know.

### 1. Machine
1. Machine make and model.
2. Laser type and optical power (for example: 40 W blue diode, 60 W CO2 tube, 30 W fiber). Optical power, not the electrical power on the box. If they only know the box number, record it and mark it as unconfirmed.
3. Controller family. Explain in one line why you ask: it decides how Power Scale and Min Power behave.
   - **G-code** (GRBL, Marlin, Snapmaker, most diode lasers): no Min Power setting.
   - **DSP** (Ruida, Trocen, TopWisdom, most CO2 cabinets): uses Min Power.
   - **Galvo** (fiber and UV markers).
   If they don't know: in LightBurn, look at the device type in the Devices window, or check whether the Cut Settings Editor shows a Min Power field.

### 2. LightBurn
4. LightBurn version (Help → About) and edition if known.
5. The name of the working device profile, exactly as LightBurn shows it. The user must already have a profile that runs the machine. This skill does not create one. If they have none, point them to LightBurn's own device setup guide and stop here.
6. Work area width and height in mm, as set in the device profile. Ask whether any part of that area must not be used (clamps, a camera blind spot, travel past the bed).
7. Origin corner and how they place a job (Absolute Coords, User Origin or Current Position, and the Job Origin dot). Record it. Do not advise changing it.

### 3. Units and limits
8. The speed unit LightBurn shows for this device (mm/s, mm/min or in/min). Find it in Edit → Device Settings → Dimensions / Units, or read the unit beside Speed in the Cut Settings Editor. Do not infer it from design dimensions.
9. The fastest speed they are willing to run, and any power ceiling (some users never exceed 80 % to spare the tube or diode).

Record every speed in the profile in **mm/min**, whatever LightBurn shows. Convert mm/s × 60 and in/min × 25.4. Write the unit LightBurn shows as a separate line, so files are checked against the right field.

### 4. Air, focus and extras
10. Air assist: none, always on, or switched by LightBurn.
11. How they focus (fixed block, autofocus, manual Z). Record whether generated files may ever move Z. The default is no.
12. Rotary, camera, pass-through or other extras. One line each. Details can wait until a job needs them.

### 5. Materials and known settings
13. The material they want to work on first: type, source if known, nominal and **measured** thickness, sheet size.
14. Settings they have already **proven on this machine**, each with its source: their own test (date if known), the manufacturer's table (link), or a forum post. Keep the source with the number. A setting with no source is recorded as `unverified`.
15. Engraving settings they trust for labels on that material, if any. If none, the test skills put labels on screen only until an engraving test is done.

### 6. Working rules
16. Where project files and results go (a folder for each material or job is a good default).
17. Read back the standing rules below and ask whether to change any.

## Standing rules to write into every profile

These are defaults. Change them only if the user says so.

- Record and show every speed in mm/min.
- Never invent a cut setting. Start from the user's own tests or a cited manufacturer table, and call new combinations test points, not proven settings.
- Propose first, in 60 words or fewer, then wait for approval before building a file.
- Layer C00 (black) is the guide layer with Output off: outlines, notes and screen-only labels. It never burns.
- Engraving and marking run before cutting. Inner cuts run before outlines.
- Power Scale on a shape is a percentage of its layer's power: layer 60 % with scale 50 fires at 30 %. Use it only when the controller has no Min Power setting or the layer's Min Power is 0.
- New files only. Never overwrite a project, never edit the device profile, never write or send G-code, never move the machine.
- The user reviews every file in LightBurn, plays Preview, and stays with the laser while it runs.

## Write the profile

Use `assets/laser-profile-template.md`. Keep its headings so the other skills can find things. Fill every line with a value, `unknown` or `not used`. Add today's date.

Then:
1. Show the user the finished profile, or a summary of 10 lines or fewer with the file attached.
2. List the `unknown` entries and how to resolve each one.
3. Say what to do next: "Ask for a test grid on your material" (`laser-test-grid`) is the usual next step.

## Safety limits of this skill

- Say plainly when a material may be unsafe to laser (PVC and other chlorinated plastics, unknown plastics, some foams and coated metals) and tell the user to check the material's safety data and the machine maker's guidance. Do not rule on safety yourself beyond that.
- Do not give eye-safety, enclosure or ventilation advice beyond telling the user to follow the machine maker's instructions. Record what protection they use if they mention it.
