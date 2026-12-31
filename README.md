# Daily Reel Prep

Prepare a portrait product reel each morning and see which posts bring people to your sites. One brief gives you a storyboard, narration, captions and six tracked links for your company and personal accounts on Instagram, Facebook and LinkedIn.

Start with a single brief in Codex. You can later schedule it for **9 a.m. Eastern every day** or choose your own time. Production mode adds a reviewed MP4. Downloading the project schedules nothing, connects no accounts and spends no credits. You decide what to publish.

**Making a video?** [Install MockSlicer MCP in Codex](MOCKSLICER.md) for the default animation workflow. You can try the dashboard and prepare briefs without it.

## Try the dashboard without setup

1. On GitHub, choose **Code → Download ZIP** and extract the folder. You can also clone the repository.
2. Open **Preview.html** in your browser from the extracted folder. The sample runs offline with fictional data.
3. Pick a property, switch between 7, 30 and 90 days, then expand a morning campaign to compare placements.

![Sample morning report comparing traffic, registrations and campaign results for three fictional properties](docs/morning-report.png)

Your own report starts empty. Each morning brief adds a campaign, even before its first visit. Run `python dashboard.py serve` after setup to copy links and mark the placements you published. Use the [dashboard guide](DASHBOARD.md) to connect your own Google Analytics 4 properties or import totals from CSV files. The local report and draft checks require Python 3.9 or later. Analytics is optional.

## Try it with one product

1. Open the project folder in Codex. Use a local workspace that will have access to your files at run time.
2. Paste the setup request below, or create a `local` folder and copy [settings.example.json](settings.example.json) to `local/settings.json`. Replace the fictional product, set `enabled` to `true` and keep `mode` set to `brief`.
3. In that project, ask **“Run PROMPT.md once in brief mode. Show me the evidence, opening shot and caption. Don't use paid tools or schedule anything.”** Compare the result with the [worked example](EXAMPLE.md).
4. When happy, paste the scheduling request below in the same project chat. Check the time zone, daily frequency and local folder in the resulting task. Keep one schedule per workspace.

### Setup request

```text
Help me set up Daily Reel Prep in this folder. Read README.md and WORKFLOW.md.
Ask me for my brand, products, public URLs, evidence sources, audiences and
time zone. Create local/settings.json from settings.example.json without
overwriting existing work. Start in brief mode. Show me the private dashboard and its data sources. Keep
Google imports off until I choose which properties to connect. Do not ask for secrets,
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
| `ga4PropertyId`, `ga4StreamId` | Optional numeric IDs as strings. See [the reporting guide](DASHBOARD.md). |
| `lastPromoted` | Optional date in YYYY-MM-DD format to seed rotation, or null if unknown. |
| `narrator` | In production, use your own authorized ElevenLabs voice ID and available model. Verify both with your provider. |

Keep credentials in your providers' sign-in tools. Keep settings, assets and run records private. The `local/` and `runs/` folders are ignored by Git. Review any changes before sharing a fork.

## See which posts bring visitors

Use Python 3.9 or later for the included offline link generator. Each brief includes six URLs, one for each company or personal placement on LinkedIn, Facebook and Instagram. All six share a campaign ID. Your site needs to record UTM parameters for results to appear in your own analytics. The generator works offline. An optional read-only GA4 refresh after the caption check is off by default.

Use a clean public HTTPS page that you control. Remove credentials, invite links, customer identifiers and prior campaign tags. Choose a short public product ID such as `shelf-slip`. Your ID, date and post number will be visible in the URL. Keep any required public query parameters and anchors.

```sh
python campaign_links.py shelf-slip 2027-01-03
python campaign_links.py shelf-slip 2027-01-03 --check
```

Run the first command before drafting and the second after saving the captions. See [the workflow](WORKFLOW.md) for filenames and revision rules. For an existing scheduled copy, refresh its prompt from [PROMPT.md](PROMPT.md) once. Leave the schedule unchanged.

Filter your analytics by `utm_campaign`, then compare `utm_source` for the platform and `utm_content` for the company or personal placement. Check that redirects preserve the parameters. A reshare that only shows the original URL still credits the original. A caption can show a URL as plain text. Use the assigned URL in a clickable placement where available. Tracked sessions depend on consent and the site's instrumentation. They cannot establish a purchase or signup without a corresponding event.

## Produce a finished reel

**Brief mode** needs an agent with access to your evidence. It stops before media generation. **Production mode** adds these dependencies. Connect your own accounts and confirm what each operation costs.

- For designed pages, use ChatGPT Imagegen, [connect MockSlicer MCP and check your Asset Library](MOCKSLICER.md), then render the animation with Playwright WebKit. Artlist is an optional alternative for cinematic footage.
- For the soundtrack, use authorized ElevenLabs narration and an original SUNO instrumental. Reuse approved material where suitable. Keep both stems.
- Install Python 3.9+, FFmpeg and ffprobe on your PATH. For HTML rendering, install Node.js 20+ and run `npm ci` followed by `npx playwright install webkit` in this folder.

Set `mode` to `produce` and try a supervised run before relying on the schedule. See the [production steps and commands](WORKFLOW.md). The included utilities render a local animated page and check the final file. The agent coordinates the provider tools, editing and playback review. If tools or approvals are missing, you get the saved draft and the exact next step.

## What you get

Open `runs/YYYY-MM-DD/<product-id>/` for the plan, evidence, storyboard, verbatim script, campaign-links.json and checked captions. Production adds source files, clips, separate audio, review evidence and, when ready, `final.mp4`. A completed reel is ready for **your review**. You decide what to publish.
