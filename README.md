# Pinterest Keyword Suggestions Monitor with n8n, Slack and Google Sheets

This repository contains an importable **n8n workflow** and a matching **GitHub Action** that run the [Pinterest Keyword Suggestions Scraper](https://apify.com/benthepythondev/pinterest-keyword-suggestions-scraper) Apify Actor, compare each seed keyword's autocomplete suggestions with the previous run, and send new, moved, updated or removed suggestions to Slack with optional Google Sheets rows. It is built for Pinterest managers, SEO and content strategists, ecommerce and Etsy sellers, social media agencies and creators who track autocomplete phrases for content calendars, pin copy and keyword backlogs.

The workflow runs with an Apify API token and n8n workflow static data. It needs no Pinterest login, database, LLM key or separate scraping code. The Actor reads public Pinterest autocomplete suggestions, so no Pinterest account or cookie is required.

## What is in this repository

- `workflows/pinterest-keyword-suggestions-monitor.json`: importable n8n workflow with sticky notes, a Set node for every monitoring setting, a weekly schedule, the seed and cap inputs, suggestion type filtering, change detection against the stored snapshot, a Slack digest and Google Sheets append.
- `action.yml` and `scripts/run_pinterest_keyword_suggestions.py`: composite GitHub Action and standard-library Python CLI that run the same Actor, keep a JSON state snapshot, write new, moved, updated or removed rows and a plain-text digest.
- `examples/real-run.json`: three real suggestion rows from the live Actor run on 17 December 2026 (seed `home decor`, seed-only mode, maxResults 10).
- `examples/input-real-run.json`: the input used for that live run.
- `data/actor.json`: snapshot of the public Apify Store metadata and pricing events.
- `tests/`: offline tests for the workflow JSON, the Code node logic, the runner CLI, change detection and the published bundle.
- `docs/listing-research.md` and `docs/launch-plan.md`: listing research and launch notes.

## Quick start in n8n

1. Create an n8n **HTTP Request** credential of type **Header Auth** with header `Authorization: Bearer YOUR_APIFY_TOKEN` (header name `Authorization`, value `Bearer YOUR_APIFY_TOKEN`). Never put a token in the workflow JSON.
2. In n8n, create a new workflow, choose **Import from File** and select `workflows/pinterest-keyword-suggestions-monitor.json`.
3. Open **Set monitoring settings** and edit the monitoring values. The defaults track `home decor, wedding ideas` in seed-only mode with 50 suggestions maximum.
4. Select your Header Auth credential on **Run Pinterest Keyword Suggestions Scraper**.
5. Replace the Slack webhook URL in **Set monitoring settings** and the Google Sheet ID on **Append to Google Sheets**. Disable either destination node if you only need one.
6. Click **Execute workflow** once to seed the snapshot with the current suggestions, then activate **Weekly schedule**.

If no suggestions are returned, or nothing changed since the previous run, the Code node returns no items and the Slack and Sheets nodes are skipped.

## Monitoring settings

| Setting | Default | What it does |
|---|---|---|
| `seedKeywords` | `home decor, wedding ideas` | Comma-separated Pinterest seed phrases, maximum 20 per run. Each term is sent to the Actor as a separate `seedKeywords` array entry. |
| `expansionMode` | `seed_only` | `seed_only` requests each seed once. `alphabet` also appends letters to each seed to discover more long-tail phrases. |
| `includeCreators` | `false` | When true, keeps public Pinterest creator suggestions returned beside keyword suggestions. |
| `maxQueries` | `10` | Maximum expanded queries per seed from 1 to 100. Seed-only mode uses one query per seed. |
| `maxSuggestionsPerQuery` | `12` | Maximum unique suggestions saved from one autocomplete query from 1 to 50. |
| `maxResults` | `50` | Maximum unique suggestions requested across the whole run from 1 to 1000. Keep it small for a weekly monitor. |
| `suggestionType` | empty | Local filter after the Actor returns: empty keeps all rows, `query` keeps keyword suggestions, `user` keeps creator profile suggestions. |
| `slackWebhookUrl` | placeholder | Slack incoming webhook used by **Send Slack digest**. |

The workflow sends `seedKeywords`, `expansionMode`, `includeCreators`, `maxQueries`, `maxSuggestionsPerQuery` and `maxResults` as the Actor input, exactly matching the Actor input schema. `suggestionType` filters the returned rows in the Code node.

## Output fields

Each new, moved, updated or removed suggestion becomes one row with these fields:

| Field | Example |
|---|---|
| `seed_keyword` | `home decor` |
| `request_query` | `home decor` |
| `suggestion` | `home decor ideas` |
| `label` | `home decor ideas` |
| `suggestion_type` | `query` (or `user` for a creator profile) |
| `suggestion_id` | `ac_lD8GiVyx` |
| `url` | `https://www.pinterest.com/search/pins/?q=home+decor+ideas&rs=ac&len=10&source_id=ac_lD8GiVyx` |
| `username` | `inspiredbycharm` (creator rows only) |
| `full_name` | `Inspired by Charm` (creator rows only) |
| `verified` | `true` or `false` |
| `profile_image_url` | profile image URL (creator rows only) |
| `native_pin_count` | `120` (creator rows only, when Pinterest supplies it) |
| `query_rank` | `1` |
| `rank` | `1` |
| `source_result_index` | `0` |
| `scraped_at` | `2026-12-17T05:38:59.609752+00:00` |
| `change_type` | `new`, `moved`, `updated` or `removed` |
| `changed_fields` | `[]` for new and removed, or fields such as `["rank", "query_rank"]` |
| `previous` | Before values for changed fields |
| `first_seen` | First timestamp the suggestion was stored |
| `last_seen` | Latest timestamp the suggestion was returned |

The first run returns every fetched suggestion as `new`. Later runs report a suggestion only when it appears for the first time, when its rank or query rank changes (`moved`), when another field such as its ID, URL, label or creator metadata changes (`updated`), or when it disappears from a complete snapshot (`removed`). Removed rows are only reported when the run returned fewer suggestions than `maxResults`; a run capped at `maxResults` is treated as truncated and never marks unseen phrases as removed. If nothing changed, the Code node returns no items.

The Slack digest lists changes sorted by seed, type and rank, with the old and new rank on moved rows and before and after values on updated metadata. Google Sheets receives the same rows.

## GitHub Action

The same repository ships a composite GitHub Action for scheduled or CI runs without n8n:

```yaml
name: Pinterest keyword suggestions monitor

on:
  schedule:
    - cron: "0 8 * * 1"
  workflow_dispatch:

jobs:
  pinterest-keywords:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: benthepythondev00/pinterest-keyword-suggestions-scraper-n8n-workflow@v1.0.0
        with:
          apify_token: ${{ secrets.APIFY_TOKEN }}
          seed_keywords: "home decor, wedding ideas"
          expansion_mode: "seed_only"
          include_creators: "false"
          max_queries: "10"
          max_suggestions_per_query: "12"
          max_results: "50"
          suggestion_type: ""
          state_file: pinterest-keyword-suggestions-state.json
          output_path: pinterest-keyword-suggestions.json
      - name: Save the suggestion snapshot
        run: |
          git config user.name github-actions
          git config user.email github-actions@users.noreply.github.com
          git add pinterest-keyword-suggestions-state.json
          git commit -m "chore: update Pinterest keyword suggestions snapshot" || true
          git push
```

The Action writes the JSON array of new, moved, updated or removed rows to `output_path`, updates `state_file` with the latest snapshot and exposes seven outputs: `count`, `new_count`, `moved_count`, `updated_count`, `removed_count`, `digest` and `output_path`. Use the digest in a Slack or email step.

Run the same runner locally with Python 3.9 or newer:

```bash
APIFY_TOKEN=your_token python3 scripts/run_pinterest_keyword_suggestions.py \
  --seeds "home decor, wedding ideas" \
  --expansion-mode seed_only \
  --max-results 50 \
  --state-file pinterest-keyword-suggestions-state.json \
  --output pinterest-keyword-suggestions.json
```

Add `--dry-run` to print the Actor input and filters without making a request. Add `--expansion-mode alphabet --include-creators` to expand query letters and keep creator profile suggestions.

## Cost

The workflow and runner code are MIT licensed and free. Apify bills the Actor separately under pay-per-event pricing. Every run charges a start event plus the per-result event for each unique suggestion the Actor saves to its dataset.

On 17 December 2026 the Apify Store page listed the Actor from $0.16 per 1,000 results, and the active Free plan event prices were $0.00005 per run start and $0.0002 per saved suggestion (about $0.20 per 1,000 suggestions plus the start event). A 25-suggestion run costs about $0.005 and a 100-suggestion run costs about $0.02 on the Free plan. Higher Apify plans carry lower per-result event prices. Check the [Actor page](https://apify.com/benthepythondev/pinterest-keyword-suggestions-scraper) for current rates before your first paid run.

Change detection runs after the Actor returns rows, so a scheduled run still pays for every suggestion row the Actor saves, including rows that did not change. Keep `seedKeywords`, `maxQueries` and `maxResults` small to keep each run cheap.

## Compared with other n8n and Apify options

| Option | What it offers | How this repository differs |
|---|---|---|
| [Pinterest Autocomplete Scraper](https://apify.com/maximedupre/pinterest-keyword-scraper) | Apify Actor for Pinterest autocomplete keyword and creator suggestions, from $0.10 per 1,000 saved suggestions; 103 total users and 25 monthly users; no ratings; no n8n workflow. | Its own README says the form limits are prefills, not schema defaults, and it ships no automation package. Ours wraps the benthepythondev Actor at $0.20 per 1,000 suggestions on Free and adds an importable n8n workflow, change detection and a GitHub Action. |
| [Pinterest Keyword Autocomplete Scraper](https://apify.com/easyapi/pinterest-keyword-autocomplete-scraper) | Apify Actor for autocomplete suggestions from `$4.99` per 1,000 results plus a $0.09 run start; 131 total users and 3 monthly users; 4.73 stars from 4 ratings, 0 written reviews. | Returns index, label, query and URL for one query input, with no seed list, alphabet expansion, creator rows, change detection or workflow package. Ours adds the n8n import, snapshot diffing and lower per-result pricing. |
| [Pinterest Trends Scraper & Keyword Research](https://apify.com/automation-lab/pinterest-trends-scraper) | Apify Actor for Pinterest Trends keyword rows and forecasts, from $0.80 per 1,000 trend results plus a $0.005 run start; 831 total users and 178 monthly users; 5.0 stars from 1 rating. | Covers Trends data, not autocomplete suggestions; its README says it does not scrape pins, boards or profiles and does not ship an n8n workflow. Ours monitors autocomplete phrases with alphabet expansion and change alerts. |
| [Track weekly Pinterest keyword trends with Apify, Google Sheets, and Slack](https://n8n.io/workflows/18665) | Free n8n template (11 nodes, 44 views) that tracks a Pinterest search keyword's top pins weekly and uses OpenAI to write the Slack note. | Tracks pin saves for one query through another Actor and requires an OpenAI credential. Ours needs one Apify token, no LLM key, monitors autocomplete suggestions across multiple seeds and reports new, moved, removed and updated phrases. |
| [Generate weekly Pinterest content opportunity briefs with Apify, OpenAI and Google Sheets](https://n8n.io/workflows/17127) | Free n8n template (110 views) that collects Pinterest search pins through FetchCat and asks OpenAI for content briefs. | Built for pin research and LLM brief writing, not suggestion change detection. Ours focuses on autocomplete phrase monitoring with deterministic diffs and a GitHub Action. |
| [Pinterest Keywords Discovery Tool](https://apify.com/parsebird/pinterest-keywords-discovery-tool) | Apify Actor for autocomplete keyword suggestions from $0.40 per 1,000 suggestions; 9 total users and 6 monthly users; no ratings. | Single-seed discovery tool with no n8n workflow, Action or cross-run snapshot comparison. Ours adds the automation package and change tracking. |

## FAQ

### What does the workflow return?

One row per new, moved, updated or removed Pinterest suggestion with the seed keyword, request query, suggestion, label, suggestion type, suggestion ID, search URL, optional creator metadata, query rank, rank, scrape timestamp, change type, changed fields and before values. On a clean run it reports nothing.

### Does it send only new or changed suggestions?

Yes. The Code node stores the latest suggestions in n8n workflow static data and compares every returned suggestion by seed keyword, suggestion type and phrase. First runs report all fetched suggestions as new; later runs report unseen phrases, rank moves, metadata changes and phrases removed from a complete snapshot. If nothing changed, no Slack message or Sheets row is sent.

### Does it need a database or LLM key?

No. The only external credential is an Apify API token. Slack and Google Sheets are optional destinations. There is no database, AI provider key or token cost beyond Apify pay-per-event pricing.

### How much does a run cost?

Apify pay-per-event pricing applies: a start event plus one per-result event for every unique suggestion saved to the dataset. On 17 December 2026 the active Free plan rate was $0.00005 per run start and $0.0002 per saved suggestion, about $0.20 per 1,000 suggestions. A 25-suggestion run costs about $0.005. The exact rates are on the [Pinterest Keyword Suggestions Scraper Actor page](https://apify.com/benthepythondev/pinterest-keyword-suggestions-scraper).

### Can I filter to keyword suggestions or creator suggestions?

Yes. Set `suggestionType` to `query` to keep only keyword suggestions, `user` to keep only creator profile suggestions, or leave it empty for all rows. Creator rows only appear when `includeCreators` is true.

### Does it need a Pinterest login or cookie?

No. The Actor reads public Pinterest autocomplete suggestions without a login, cookie or Pinterest API key. You only need an Apify API token to run it.

### Can I search multiple seeds or expand alphabet letters?

Yes. Put a comma-separated list in `seedKeywords` such as `home decor, wedding ideas`. Set `expansionMode` to `alphabet` to also request each seed with letters appended, capped by `maxQueries` and `maxResults`.

### What happens when the Actor returns no rows?

The Actor returns a single `{"status": "no_results"}` marker or fails with an explicit error when no suggestion matches. The Code node removes the marker and returns no items, so Slack and Sheets are skipped. If the Actor run fails, the Apify endpoint returns an error and the HTTP Request node stops the workflow, so no partial or stale alert is sent.

### Can I run it from GitHub Actions without n8n?

Yes. The composite Action in `action.yml` runs the same Actor, updates the JSON state file and writes the output rows and digest. Pass `state_file` and persist it between workflow runs to compare against the previous snapshot.

## Development

```bash
python3 -m unittest discover -s tests -v
node tests/workflow_code_harness.mjs
python3 scripts/generate_snapshot.py --check
```

The test suite validates the workflow structure, input mapping, empty-result and failure handling, suggestion type filtering, new, moved, updated and removed detection, truncation handling, digest format, mock HTTP requests, the committed real run and the live Actor snapshot.

## Attribution

Built on the **Pinterest Keyword Suggestions Scraper** Actor by benthepythondev on Apify: [https://apify.com/benthepythondev/pinterest-keyword-suggestions-scraper](https://apify.com/benthepythondev/pinterest-keyword-suggestions-scraper). Suggestions come from public Pinterest autocomplete responses. Pinterest is a trademark of Pinterest, Inc.; this repository is an independent automation package and is not affiliated with or endorsed by Pinterest. Use the Actor page for the live input schema, output schema and pricing, and check [Pinterest's Terms of Service](https://policy.pinterest.com/en/terms-of-service) for your own use of Pinterest data.
