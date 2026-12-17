# Listing research: Pinterest Keyword Suggestions Monitor with n8n, Slack and Google Sheets (github)

Date: 2026-12-17
Store: github

## Search terms

- `pinterest keyword n8n`: rank before: not found of 2 (GitHub repository search 2026-12-17; n8n template search returned `totalWorkflows: 18` for `pinterest`, two about keyword monitoring)
- `pinterest keyword suggestions`: rank before: not found of 2 (GitHub repository search 2026-12-17)
- `pinterest keyword`: rank before: not found of 2 (n8n template search 2026-12-17, workflows 18665 and 17127)
- `pinterest n8n`: rank before: not found of 66 (GitHub repository search 2026-12-17)
- `pinterest autocomplete`: rank before: not found of 1 (GitHub repository search 2026-12-17)
- `pinterest keyword` in Apify Store: our Actor `benthepythondev/pinterest-keyword-suggestions-scraper` rank before: #88 of 100+ (Apify Store API search 2026-12-17; `total` capped at 100)

## Rivals

- [Pinterest Autocomplete Scraper](https://apify.com/maximedupre/pinterest-keyword-scraper): "Collect Pinterest keyword or creator suggestions from seed phrases or search URLs"; from $0.10 per 1,000 saved suggestions; 103 total users and 25 monthly users, no ratings; leads with keyword and creator suggestions, alphabet expansion, ranks, locale, topic facts and search links. Its page says: "These are form prefills, not schema defaults."
- [Pinterest Keyword Autocomplete Scraper](https://apify.com/easyapi/pinterest-keyword-autocomplete-scraper): "The Pinterest Keyword Autocomplete Scraper is an essential tool for discovering keyword suggestions on Pinterest"; from $4.99 per 1,000 results plus a $0.09 run start; 131 total users and 3 monthly users, 4.73 stars from 4 ratings (0 written reviews); leads with a single `query` input returning index, label, query and URL.
- [Pinterest Trends Scraper & Keyword Research](https://apify.com/automation-lab/pinterest-trends-scraper): "Run one market such as `US`, select one trend list, and set a small limit such as 25 results"; from $0.80 per 1,000 trend results plus a $0.005 run start; 831 total users and 178 monthly users, 5.0 stars from 1 rating; leads with Pinterest Trends lists, keyword research, forecasts and audience filters. Its page says: "The actor does not scrape individual pins, boards, or profiles."
- [Pinterest Keywords Discovery Tool](https://apify.com/parsebird/pinterest-keywords-discovery-tool): "Enter one Pinterest keyword and get structured autocomplete suggestions"; from $0.40 per 1,000 suggestions; 9 total users and 6 monthly users, no ratings; leads with single-seed autocomplete discovery and JSON, CSV and Excel export.
- [Track weekly Pinterest keyword trends with Apify, Google Sheets, and Slack](https://n8n.io/workflows/18665): "Track weekly Pinterest keyword trends with Apify, Google Sheets, and Slack"; free n8n template, 11 nodes, 44 views on 2026-12-17; leads with a Monday schedule, Apify Pinterest search results ranked by saves, OpenAI note writing and Slack plus Google Sheets delivery.
- [Generate weekly Pinterest content opportunity briefs with Apify, OpenAI and Google Sheets](https://n8n.io/workflows/17127): "Generate weekly Pinterest content opportunity briefs with Apify, OpenAI and Google Sheets"; free n8n template, 110 views on 2026-12-17; leads with manual niche research through FetchCat, one OpenAI call and Google Sheets briefs.
- [thisisAhsanIqbal/Pinterest-Keyword-Suggestions-Scraper](https://github.com/thisisAhsanIqbal/Pinterest-Keyword-Suggestions-Scraper): "A minimalist desktop GUI tool that scrapes keyword suggestions from Pinterest using Selenium and Firefox"; free, MIT-style desktop tool; 0 stars; leads with a local Selenium GUI and `.txt` export.

## Applied

- Title: `Pinterest Keyword Suggestions Monitor with n8n, Slack and Google Sheets`
- Repository: `benthepythondev00/pinterest-keyword-suggestions-scraper-n8n-workflow` with tag `v1.0.0` so the GitHub Action is usable as `uses: benthepythondev00/pinterest-keyword-suggestions-scraper-n8n-workflow@v1.0.0`
- Headline: Importable n8n workflow and GitHub Action that run the Pinterest Keyword Suggestions Scraper Apify Actor, compare each seed keyword's autocomplete suggestions with the previous run, and send new, moved, updated or removed suggestions to Slack with optional Google Sheets rows.
- Description: Leads with the concrete output (seed keyword, request query, suggestion, label, suggestion type, suggestion ID, URL, creator metadata, query rank, rank, scrape timestamp, change type, changed fields and before values), the two delivery paths (n8n and GitHub Action), the snapshot diffing (new, moved, updated, removed with capped-run protection), suggestion type filtering and dated Apify cost facts. The FAQ answers cost, change detection, filters, credentials, empty runs and failure handling.
- Why: none of the Pinterest autocomplete Actors on Apify ships an importable n8n workflow or GitHub Action, and the two existing n8n Pinterest keyword templates track pins or content briefs through other Actors and need an OpenAI key. This package combines the `benthepythondev` Actor's seed list, seed-only and alphabet modes, creator rows and $0.20 per 1,000 suggestions on Free with deterministic new, moved, updated and removed suggestion detection and Slack plus Sheets delivery in one MIT repository.

## Feature baseline

- Apify Actor run over HTTP with one token: baseline (6 of 7 rivals); ours: yes, tested by `test_http_node_maps_inputs_to_actor` and `test_cli_against_mock_apify_endpoint_with_state`
- Seed keyword input returning structured suggestions: baseline (7 of 7 rivals); ours: yes, tested by `test_runner_build_and_parse` and `test_committed_real_run_and_snapshot`
- No external database required: baseline (7 of 7 rivals); ours: yes, tested by `test_code_node_harness` with n8n workflow static data and a JSON state file
- No LLM provider key required: baseline (5 of 7 rivals; both n8n templates need OpenAI); ours: yes, no LLM key or provider appears in the bundle, checked by `test_docs_and_metadata`
- Weekly scheduled run: present in 1 of 7 rivals (n8n template 18665 scheduleTrigger); ours: yes, tested by `test_workflow_shape` and the Action cron example in README
- Google Sheets delivery: present in 2 of 7 rivals (both n8n templates); ours: yes, configured in the workflow JSON and covered by `test_workflow_shape`
- Slack digest: present in 1 of 7 rivals (n8n template 18665); ours: yes, configured in the workflow JSON and digest format tested by `test_code_node_harness`
- Alphabet expansion and creator profile suggestions: differentiator (0 of 4 workflow rivals; 1 of 7 Apify rivals, maximedupre/pinterest-keyword-scraper, has it on the Actor); ours: yes, tested by `test_runner_build_and_parse` and `test_cli_dry_run`
- Suggestion type filter (`query` or `user`): differentiator (0 of 7 rivals); ours: yes, tested by `test_code_node_harness`
- New, moved, updated and removed autocomplete suggestion detection with rank before and after: differentiator (0 of 4 Apify keyword Actors; n8n template 18665 diffs pin saves in Google Sheets, not autocomplete phrases); ours: yes, tested by `test_code_node_harness` and `test_runner_detect_changes_and_digest`
- Capped-run protection against false removals: differentiator (0 of 7 rivals); ours: yes, tested by `test_code_node_harness` and `test_runner_detect_changes_and_digest`
- GitHub Action plus release in the same package: differentiator (0 of 7 rivals); ours: yes, tested by `test_docs_and_metadata` and published as tag `v1.0.0`
- CI state file for deduplication across scheduled runs: differentiator (0 of 7 workflow rivals); ours: yes, tested by `test_cli_against_mock_apify_endpoint_with_state`

## AI search (GEO/AEO)

- "How do I monitor Pinterest keyword suggestions in n8n?": answered by the README intro, the "Quick start in n8n" steps and the workflow sticky note.
- "Is there an n8n workflow for Pinterest autocomplete keyword suggestions?": answered by the README title, intro and `workflows/pinterest-keyword-suggestions-monitor.json`.
- "How much does the Pinterest Keyword Suggestions Scraper cost per run?": answered by the README "Cost" section with dated Free plan event prices and the Actor page link.
- "Can I filter Pinterest search suggestions to keywords or creator profiles?": answered by the README "Monitoring settings" table and FAQ "Can I filter to keyword suggestions or creator suggestions?".
- "Does the Pinterest Keyword Suggestions Scraper need a Pinterest login or cookie?": answered by the README FAQ "Does it need a Pinterest login or cookie?".
- "Can I run the Pinterest keyword suggestions monitor from GitHub Actions?": answered by the README "GitHub Action" section and `action.yml`.

## Rank after live

(day 7 and day 30 reads are appended here by the engine)
