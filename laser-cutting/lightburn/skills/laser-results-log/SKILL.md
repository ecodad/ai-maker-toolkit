---
name: laser-results-log
description: Record what a laser test or job actually did in a dated Markdown note with settings, photos and observations, keep the laser profile's proven settings up to date, and answer later questions such as "which settings cut 3 mm birch cleanly?" from those notes. Use after the user runs a laser test grid, fit test or job, when they describe or photograph a result, or when they ask what worked before on a material.
---

# Laser results log

Two months from now the user will remember making the grid, not which pieces fell out. This skill saves the result while it is fresh, and finds it again later.

This skill writes Markdown notes. It never edits a project file, writes G-code or moves a machine.

## Record a result

### 1. Gather

- `laser-profile.md`, for the machine and the results folder. If it is missing, record the machine details the user gives and offer `laser-setup` afterwards.
- What ran: the final project the user ran, its cell map or record sheet, and the G-code if they have it.
- Photos. Ask for **both faces**, in the same orientation, and one taken right after the first lift if they have it. Later photos can show pieces gone that were still seated at first.
- The user's own observations. A photo cannot tell a piece that dropped out from one that needed a push.

### 2. Establish what actually ran

The plan is not the record. Ask: "Did you change anything in LightBurn before running it?" Position, a layer's speed or power, passes, air, focus, a skipped layer.

If you have the final project or the G-code, check it (the `laser-file-check` skill does this) and record those values, not the planned ones. If the file and the user's account disagree, write down both and say so.

### 3. Ask about what is unclear

One question at a time, only where the record would otherwise be wrong:

- Which pieces released on the first lift, which needed a push, which stayed?
- Edge quality where it matters: char, taper, flare-ups, incomplete lines on the back.
- For fit tests: the caliper readings and how each fit felt.
- Anything unexpected.

### 4. Write the note

Use `assets/results-template.md`. Save it in the results folder as `YYYY-MM-DD_<material>_<test>.md`. Never overwrite an earlier note: results from different days stay separate, and a correction is added with its date.

Rules for the note:

- **Speeds in mm/min.** Power in percent.
- **Observations and causes stay apart.** "The 70 % square was gone in the later photo" is an observation. "It was cut through" is a claim: write it only if the user confirmed it. Put possible causes under their own heading and label them as possible.
- **Unknown is a valid entry.** Write `unknown`, not a guess.
- **Name the evidence.** Each finding points at a photo, a measurement or the user's statement.
- **Link, don't copy.** Link the project, the map and the photos by relative path. In a chat app with no file access, list the file names the user should keep together.
- Suggest **one** follow-up test, and say what question it would answer.

### 5. Update the profile, with permission

If the result gives a setting the user now trusts, propose the exact row for the profile's "Proven settings on this machine" table, with this note as its source and today's date. Ask before you change the profile. A setting that worked once on one sheet is recorded as that, not as a rule for the material.

## Find a result again

When the user asks what worked before:

1. Search the results folder and the profile's proven-settings table for the material, thickness and operation.
2. Answer from the notes only. Give the setting in mm/min and percent, the date, the machine, the measured thickness, and the note and photo it comes from.
3. Point out differences from today's job: another thickness, another supplier, a different laser module, air assist on or off, a setting that was tried once.
4. If the records do not answer the question, say what is missing. Do not fill the gap from general knowledge. Offer a test instead (`laser-test-grid` or `laser-fit-tests`).

Example question: "Which settings cut both shapes cleanly on this thickness of birch with this laser? Show me the dated note, the cell and the photo."

## Rules

- Never present a value as proven unless a note records it running on this machine.
- Keep every earlier result intact, including the ones that failed. A failed test is a result.
- Do not infer why something happened from a photo alone.
