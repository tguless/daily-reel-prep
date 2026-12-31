# Daily Reel Prep

Prepare one portrait product reel every morning at **9:00 a.m. Eastern, including weekends**. A scheduled agent picks a product, verifies what it can do, and turns one customer problem into a storyboard, narration and platform captions. In production mode it also prepares a reviewed MP4.

This is a reusable Codex task. Cloning it schedules nothing. It has no social account access, posting, outreach or automatic spending. The drafts stay on your computer.

## Try it with one product

1. Download or clone this repo and open the folder in Codex. Use a local workspace that will have access to your files at run time.
2. Copy [settings.example.json](settings.example.json) to `local/settings.json`. Replace the fictional product, set `enabled` to `true` and keep `mode` set to `brief`. Use the prompt below if you prefer help with setup.
3. In that project, ask **“Run PROMPT.md once in brief mode. Show me the evidence, opening shot and caption. Don't use paid tools or schedule anything.”** Compare the result with the [worked example](EXAMPLE.md).
4. When happy, paste the scheduling request below in the same project chat. Check the time zone, daily frequency and local folder in the resulting task. Keep one schedule per workspace.

### Setup request

```text
Help me set up Daily Reel Prep in this folder. Read README.md and WORKFLOW.md.
Ask me for my brand, products, public URLs, evidence sources, audiences and
time zone. Create local/settings.json from settings.example.json without
overwriting existing work. Start in brief mode. Do not ask for secrets,
contact anyone, generate paid media or create a schedule yet.
```

### Scheduling request

```text
Create one recurring local task in this project chat called Daily Reel Prep.
Run it at 9:00 a.m. America/New_York every day, including Saturday and Sunday.
Use the full text of PROMPT.md as the task instructions. Keep this project
folder as the working directory. Check for an existing schedule first and
report the saved schedule and next run. Do not run it now.
```

For a different time zone, change both the request and the settings before scheduling. The scheduler controls when the task fires. If you edit the saved prompt later, update the existing task too. You can also give [PROMPT.md](PROMPT.md) to another scheduler with an agent that can read this folder and use your tools.

## Product settings

| Field | What to supply |
| --- | --- |
| `id`, `name`, `enabled` | A stable short slug, public name and true/false eligibility. Add an object per product. Keep unreleased products disabled. |
| `publicUrl`, `source` | Public product page and a repository URL, approved specification, manual or other primary evidence. Use a local path for private files. |
| `audience`, `creativeNotes`, `disclosures` | Intended user, brand or character constraints and required wording. Use an empty list when no disclosures apply. |
| `brandAssets` | List of paths to approved artwork under `local/`, e.g. `["local/logos/brand.png"]`. |
| `lastPromoted` | Optional date in YYYY-MM-DD format to seed rotation, or null if unknown. |
| `narrator` | In production, use your own authorized ElevenLabs voice ID and available model. Verify both with your provider. |

Keep credentials in your providers' sign-in tools. Keep settings, assets and run records private. The `local/` and `runs/` folders are ignored by Git. Review any changes before sharing a fork.

## Produce a finished reel

**Brief mode** needs an agent with access to your evidence. It stops before media generation. **Production mode** adds these dependencies. Connect your own accounts and confirm what each operation costs.

- For designed pages, use ChatGPT Imagegen, MockSlicer with its Asset Library, and Playwright WebKit. Artlist is an optional alternative for cinematic footage.
- For the soundtrack, use authorized ElevenLabs narration and an original SUNO instrumental. Reuse approved material where suitable. Keep both stems.
- Install Python 3.9+, FFmpeg and ffprobe on your PATH. For HTML rendering, install Node.js 20+ and run `npm ci` followed by `npx playwright install webkit` in this folder.

Set `mode` to `produce` and try a supervised run before relying on the schedule. See the [production steps and commands](WORKFLOW.md). The included utilities render a local animated page and check the final file. The agent coordinates the provider tools, editing and playback review. If tools or approvals are missing, you get the saved draft and the exact next step.

## What you get

Open `runs/YYYY-MM-DD/<product-id>/` for the plan, evidence, storyboard, verbatim script and captions. Production adds source files, clips, separate audio, review evidence and, when ready, `final.mp4`. A completed reel is ready for **your review**. You decide what to publish.
