# AI Maker Toolkit

Skills, prompts and small tools that let an AI assistant do useful work in a maker's shop. Everything here is plain text and standard-library Python, so it works with Claude, ChatGPT, Codex, Gemini and other assistants that read the open [Agent Skills](https://agentskills.io) format.

> [!NOTE]
> Early release (0.1.0). The laser skills have been generated and tested in software only. See the status table in each section.

## Contents

| Section | What it is |
|---|---|
| [laser-cutting/lightburn](laser-cutting/lightburn/) | Five stacked skills for LightBurn: set up a laser profile by interview, build test grids and fit tests as native `.lbrn2` projects, check what a file will really do, and keep a log of results. |

## How the skills are packaged

Each skill is a folder with a `SKILL.md` file, and sometimes `scripts/`, `references/` and `assets/`. A skill folder stands alone: zip it and upload it to a chat app, or copy it into your coding agent's skills folder. Each section's README has the install steps.

## Safety

A laser cutter can start a fire and damage eyes. These skills write files and notes. They never run a machine. You review every file in your own laser software, and you stay with the laser while it runs.

## License

MIT. See [LICENSE](LICENSE).

This project is not affiliated with, endorsed by or certified by LightBurn Software, LLC. LightBurn is a trademark of its owner.
