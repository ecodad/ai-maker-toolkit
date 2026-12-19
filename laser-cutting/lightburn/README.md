# Laser skills for LightBurn

Five skills that take an AI assistant from "tell me about your laser" to a reviewed test on real material and a record you can find again.

A plain SVG carries shapes and colours. After you import it, you set every layer by hand. These skills write a native LightBurn project (`.lbrn2`) with each layer's mode, speed, power and passes already set, then read the file back and compare it with the plan.

> [!WARNING]
> A generated file is unverified until you open it in LightBurn. Check every layer, play Preview, and follow your machine's normal safety routine. These skills never write G-code, never send a job and never move a machine.

## The stack

Start at the top. Each skill reads `laser-profile.md`, which the first one writes.

| Level | Skill | What it does |
|---|---|---|
| 0 | [laser-setup](skills/laser-setup/) | Interviews you one question at a time and writes `laser-profile.md`: machine, controller, work area, units, limits, materials and proven settings. |
| 1 | [laser-test-grid](skills/laser-test-grid/) | Proposes a test with its source, waits for your yes, then builds the grid and a cell map. Burned labels run first. |
| 1 | [laser-file-check](skills/laser-file-check/) | Reads a `.lbrn2` or a G-code export and reports run order, speed, effective power per shape, bounds and Output switches. |
| 2 | [laser-fit-tests](skills/laser-fit-tests/) | Builds a kerf square, slot ladder, tab and finger ladder from your measured stock, then turns the measurements into kerf and fit. |
| 2 | [laser-results-log](skills/laser-results-log/) | Saves what actually ran, with photos and observations, and answers "what worked on this material?" later. |

Planned: a job builder for production files, and a G-code pass interleaver for brittle, heat-sensitive material.

## House rules the skills follow

- **Speeds are in mm/min** wherever a person reads them.
- **Layer C00 (black) is the guide layer with Output off.** Outlines, notes and screen-only labels go there. It never burns.
- **Engraving runs before cutting.** Inner cuts run before outlines. Layers are numbered in run order.
- **Power Scale is a percentage of the layer's power.** A layer at 60 % with Power Scale 50 fires at 30 %. This holds on devices with no Min Power setting, and wherever the layer's Min Power is 0. On a controller that uses Min Power, the skills use one layer per power instead.
- **No invented settings.** A test starts from your own results or a cited manufacturer table. Untested values are called test points.
- **Propose, then build.** You approve the values before a file is written.
- **New files only.** No overwriting, no device profile changes.

The format notes behind these rules are in [lib/FORMAT.md](lib/FORMAT.md).

## Try it

1. Install the skills (below), or work in a clone of this repository.
2. In an empty project folder, say: *"Set up my laser profile."*
3. Then: *"Use my profile to make a 5×5 cut test for my 3 mm plywood. Put an 8 mm square and a 4 mm circle in each cell. Show me the proposed settings before you build it."*
4. Open the `.lbrn2` in LightBurn and review it against the cell map.
5. After the run: *"Record the result. Here are my photos and what I saw."*

The [examples](examples/) folder holds a plan, the project it produces and its cell map, for a grid and for a set of fit tests.

## Install

Each skill folder under `skills/` stands alone.

| Assistant | How |
|---|---|
| Claude Code | `/plugin marketplace add ecodad/ai-maker-toolkit`, then `/plugin install lightburn-skills@ai-maker-toolkit`. Or copy the skill folders to `~/.claude/skills/`. |
| Claude (web and desktop apps) | Zip one skill folder and upload it under Customize → Skills. Code execution must be on for the skills that run Python. |
| Other agents that read Agent Skills (Codex, Gemini, Copilot, Cursor) | Copy the skill folders into the agent's skills folder. Check your agent's documentation for the path; `.agents/skills/` in the project is common. |
| ChatGPT and other chat apps | Upload a skill's zip if the app supports skills. If not, attach `SKILL.md` and the files beside it to a conversation and ask the assistant to follow it. |

Only the Claude Code route has been checked so far. The scripts need Python 3.10 or later and nothing else.

## Status

| Part | State |
|---|---|
| Library, generators and checkers | 21 automated tests pass. Checkers were run on real LightBurn 2.2 projects and G-code from a Snapmaker 2.0 A350 (40 W diode). |
| Generated test grid and fit-test projects | Written and read back. **Not yet opened in LightBurn or burned.** |
| Burned segment labels | New. Closed-path engraving on a Fill layer has run; these label shapes have not. |
| DSP (Ruida, Trocen), galvo and CO2 machines | Not tested. |
| GRBL-style G-code (power as S words) | Parsed, not checked against a real export. |
| The skills in assistants other than Claude Code | Not tested. |

## For maintainers

`lib/` holds the one true copy of `lbrn2.py` and `FORMAT.md`. Each skill that needs them carries its own copy, so that a zipped skill works alone.

```
python tools/sync_lib.py              # copy lib/ into the skills
python -m unittest discover tests     # run from this folder
```

The tests fail if a copy is out of date.

## Credits and license

Built from work on laser-cut board game storage and solar-cell jewellery, on a Snapmaker 2.0 A350 at a community makerspace. Written with AI coding assistants.

MIT. See [LICENSE](../../LICENSE). Not affiliated with, endorsed by or certified by LightBurn Software, LLC.
