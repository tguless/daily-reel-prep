# Your morning report

This folder is self-contained. Use your own public product links, analytics properties and account. The report lives on your computer. It has no central service and no publisher.

## Try it in two minutes

1. Open `Preview.html` in the downloaded project folder for an offline sample. To generate new fictional data for today's date, run `python dashboard.py demo` and open `local/demo.html`. Sample data stay separate from your own report.
2. Create a `local` folder and copy `settings.example.json` to `local/settings.json`. Give each product a unique public ID, name and public HTTPS URL. Set `enabled` to true on each one you want to promote. Fill in your evidence sources for the creative workflow. Use your time zone. Start with both dashboard switches off.
3. Run `python dashboard.py serve` here. Bookmark [the local dashboard](http://127.0.0.1:8791/). It is available while this command runs. Stop with Ctrl+C. You can also run `python dashboard.py build` and open the saved `local/dashboard.html` without a server.
4. Follow [the morning workflow](WORKFLOW.md) once in brief mode. The first link-generation step registers the new campaign immediately, even at zero traffic. A good caption check labels it **Links checked**. The open dashboard picks up local changes within a minute. Reopen a saved report after a new run.

### Setup request for your agent

```text
Read DASHBOARD.md, README.md and WORKFLOW.md here. Help me use this report
for my own products. Start with a local preview. Ask for my property names,
IDs, public URLs, time zone and which data sources I already have. Use no
shared account. Keep secrets out of chat. Do not post or create a schedule.
Set up local/settings.json without overwriting existing settings. Run the
offline tests, build the report and show me my products. Ask before making
an external connection. If I choose GA4, use my read-only identity and check
that each host matches its property. Show me one link set and test the six
caption placements. Tell me what will update each morning.
```

## Track one morning post

Run the commands in the project folder. Substitute your actual product ID and local publication date. Do not use a private product name as the ID.

```sh
python campaign_links.py shelf-slip 2027-01-03
python campaign_links.py shelf-slip 2027-01-03 --check
```

The second command requires the six drafts named in [WORKFLOW.md](WORKFLOW.md). If a schedule already exists, update its instructions from [PROMPT.md](PROMPT.md) once. Keep its existing time and single workspace.

- Expand a campaign and use **Copy link** for the exact platform and account. Use a clickable destination such as a profile link or a story link sticker when a caption is plain text. A reshare using only the original link continues to credit its original placement.
- After you publish and check the post, select **Mark posted** for the corresponding placement. Adjust the date if needed. Use **Undo** to clear a mistaken entry. These buttons only record your confirmation. They never publish content or modify social accounts.
- A measured session can appear without a confirmation. The link may have been forwarded or tested. Confirmation never creates traffic. A previously generated, correctly tagged campaign can also appear from analytics as **Traffic detected** if no matching brief is present.
- Use the property and date controls for the full page. Platform and publication filters affect the campaign list and CSV export. The 7, 30 and 90 day ranges include today. A campaign appears if it was planned, confirmed or measured during that range. Session counts use activity dates.

You can record the same confirmation offline. Use the actual campaign ID and placement from your saved link set. Substitute `clear` for the last argument to undo a confirmation.

```sh
python dashboard.py record shelf-slip reel-shelf-slip-20270103-01 instagram_company 2027-01-03
```

## Connect your own GA4 account

This optional path assumes a consent-aware GA4 web tag already works on the public landing page. The package never changes a site or installs tags. Use a clean public URL without secrets, contact details or earlier campaign codes. Confirm the final destination preserves all five [campaign parameters](https://support.google.com/analytics/answer/10917952?hl=en). Do not put private information in them.

1. In each product entry, set `ga4PropertyId` to the **numeric property ID**, as a string. You can also supply the numeric `ga4StreamId`. The web tag's G-prefixed measurement ID is a different value. Use the final public hostname after redirects. If products share a hostname and a property, supply distinct stream IDs.
2. Use a Google Cloud project you control with the Analytics Data API enabled. Use an identity with Analytics Viewer access only to your properties. Install the optional packages in a private Python environment with `python -m pip install -r requirements-analytics.txt`. Use that same environment for the morning check and interactive dashboard.
3. Provide [Application Default Credentials](https://cloud.google.com/docs/authentication/set-up-adc-local-dev-environment) to that environment. Prefer a keyless identity or an approved OAuth desktop client you control. With a desktop client, Google documents using your own client file for non-Cloud scopes. For example, run the following command on your own computer, with an approved client file outside this folder. Review the access shown in the sign-in window. If authorization is unavailable, use the CSV option below.
4. Run `python dashboard.py sync` once. The report shows the source, latest read time and property time zone. An empty result may mean the tag has not yet received any consented traffic. Reports are subject to GA processing delays and privacy thresholds.

```sh
gcloud auth application-default login --client-id-file=/path/outside/this/project/client.json --scopes=https://www.googleapis.com/auth/analytics.readonly
```

Set `dashboard.syncOnMorningCheck` to true to refresh after the successful morning caption check. Set `dashboard.syncWhileOpen` to true to refresh when opening the interactive report and about every 30 minutes while that tab is visible. **Refresh GA4** requests a read immediately. No separate scheduled task is installed. Identical repeat reads replace aggregate snapshots. A failed sync preserves the last valid readings for that exact host, stream and property and shows a warning. Switching sources hides the old cache.

Each read uses the [Analytics Data API](https://developers.google.com/analytics/devguides/reporting/data/v1/rest/v1beta/properties/batchRunReports). It requests daily sessions, engagement, views and `sign_up` event counts, tagged placement activity and period user counts. Attribution uses the [manual session dimensions](https://developers.google.com/analytics/devguides/reporting/data/v1/api-schema) for the platform, medium, campaign ID, campaign name and placement. An unrecognized combination is excluded from campaign results. User counts come from each period directly. The same person can count on two properties. Sessions, first-time users, signup events and application registrations measure different things. A signup event requires your site to record that event. Its count is not proof of a unique account.

## Import your own aggregates

Use UTF-8 CSV with exact headers, integer counts and one row per key. Blank cells are unknown. Include explicit zeroes for measured days with no activity. Missing dates are not filled in for CSV sources. Do not put names, emails, visitor identifiers, URLs or raw logs in these files.

For application data, use `local/usage.csv`. Use one row per product and date. Define activations consistently, for example the first completed task per account. Use the same calendar convention every day.

```csv
date,product,requests,registrations,activations
2027-01-03,shelf-slip,1200,8,5
```

If a property has no GA4 connection, you can add `sessions,engaged,views,signups` to those headers. For that property's campaign activity use `local/placements.csv`, with one row per date, product, campaign and placement. The example below is an illustration for a property without GA4. Use the six placement keys in your generated `campaign-links.json`.

```csv
date,product,campaign,placement,sessions,engaged,signups
2027-01-03,shelf-slip,reel-shelf-slip-20270103-01,instagram_company,14,9,1
```

Traffic from two sources for a single product is rejected. Remove its CSV traffic rows or leave those fields empty before enabling GA4. Application totals can remain alongside GA4. Requests can include crawlers, previews and multiple files for a visit. Use `usage.csv` for property totals. The dashboard never assigns those totals to individual promotions.

### Track actual registrations and first uses by link

If your app measures results after consent, add aggregate counts to `local/placements.csv`. You can use the two columns below on their own, with GA4, or alongside CSV traffic. Keep one row per date, product, campaign and placement, using the property's day and the exact codes from its saved morning links. Use a blank for an unknown reading and zero for a measured day with no results.

```csv
date,product,campaign,placement,registrations,activations
2027-01-03,shelf-slip,reel-shelf-slip-20270103-01,instagram_company,3,2
```

Count a registration only after the app confirms account creation. Choose one successful action to represent first use for each product. Count this once per consented visit. For example, a reading app might count the first book added to a shelf. A visitor can be a returning user. Keep the definition and measurement window consistent. Use only your own aggregate data. Never include identifiers, email addresses, private paths, answers or account records. The kit does not add tracking code to your properties.

Open a campaign to compare signup events with app-confirmed results by placement. The campaign CSV includes both readings. A GA signup event alone does not confirm that an account was created.

## Troubleshooting and privacy

- Run `python -B -m unittest discover` offline. The tests use temporary data. A simulated refresh failure is expected during the cache test.
- If the configured time zone is unavailable on your system, install `tzdata` or correct its name. The report will flag use of the computer's local date.
- For a 401 or 403, check the active read-only identity, client authorization, API status and Viewer grant. For a 400, check the IDs, source filters and [supported dimensions](https://developers.google.com/analytics/devguides/reporting/data/v1/api-schema). A 429 indicates throttling. Keep the last report and retry later.
- Keep `local/`, `runs/`, credentials, caches, exports, screenshots and real reports private. Use a personal computer account. Other processes on the same machine can reach a loopback port. Do not forward that port or upload the report. Share the repository link and keep your working folder private.
- The saved HTML contains only the report, public links and local controls. It omits the settings file, source evidence, captions, account IDs and authorization material. The optional server binds to loopback only. A saved snapshot is read-only. Access to cloud accounts, posting and a publishing schedule remain separate decisions.
