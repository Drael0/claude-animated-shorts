# Claude Animated Shorts

The free Claude skill from the video **"How to Make Viral Animated Shorts Using Claude (Full Workflow)"**.

It makes 55-70 s vertical animated story shorts: 2D characters in a colourful 3D world, with ink outlines, a painted town, lens blur, gliding cameras, a march score and sound effects. Everything is rendered with three.js inside Remotion on your own PC, with no AI video generator.

Proven on **The Bridge That Fell for a Song**, a 67 s short about the 1831 Broughton bridge.

## What's inside
| Path | What it is |
|---|---|
| `SKILL.md` | The skill: the full pipeline, every rule, every fix, and the final look values |
| `templates/bridge/` | The full source of the bridge short: world, characters, ink, lens blur, grade, story/camera |
| `templates/audio/` | The synthesized sound: SFX, march music, the mix with ducking and loudness |
| `templates/scripts/` | Stills, side-by-side sheets, shot merge and frame-by-frame QA helpers |
| `references/STYLE_BIBLE.md` | The script and visual formula measured from 20 reference shorts |
| `references/reports/` | Seven measured reports: motion, depth, textures, characters, lighting, outlines, grade |
| `references/frames/` | 38 full-size reference frames (540x960) to compare your frames against |
| `references/sheets/` | 20 contact sheets, one per reference short, 60 frames each (1,200 frames) |

## Install

### Antigravity
- **Global (all projects):** Copy or clone this folder to `~/.gemini/config/skills/cartoon-3d-short/`.
- **Workspace (single project):** Copy or clone it to `.agents/skills/cartoon-3d-short/` inside your Remotion project.

### Claude Code
- Copy or clone this folder to `~/.claude/skills/cartoon-3d-short/`.

### Prerequisites
- [Remotion](https://www.remotion.dev/) project with `@remotion/three`, `@react-three/fiber`, `@react-three/postprocessing`, `three`, and `postprocessing`
- Node.js, Python 3 (`numpy`, `scipy`, `Pillow`), and `ffmpeg`
- Chrome/Chromium (auto-detected on Linux, macOS, and Windows; override with `CHROME_PATH`)
- Optional: Kenney CC0 `.glb` models placed under `public/bridge/kenney/` if you want the props loaded by `templates/bridge/world.ts`

### Usage
Say: *"Use the cartoon short skill and make a short about …"*.

The agent follows `SKILL.md`: topic and facts, script, voice, shot plan in `story.ts`, stills, and renders. Verifier subagents check your frames against the reports and reference frames, and you get the final 2K render and sound mix.

## Notes
- `REMOTION_TMP`: Set to a folder on a big drive. Every Remotion bundle copies `public/` (~1.3 GB) into the temp folder (`TEMP` / `TMP` / `TMPDIR`).
- `CHROME_PATH`: Optional path to Chrome/Chromium if auto-detection doesn't find it.
- `REMOTION_GL`: Optional WebGL renderer override for `bridge-stills.mjs` (default `angle`; use `swiftshader` or `swangle` on headless Linux without a GPU).
- `REMOTION_PROJECT`: Optional root path for `bridge_merge.py` (defaults to current working directory).
- Story, characters and voice should always be your own. Use the references for the look, not the content.

## License
The code and docs are MIT (see `LICENSE`). The reference frames are included for style study only.
