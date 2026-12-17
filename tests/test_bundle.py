#!/usr/bin/env python3
"""Offline tests for the n8n workflow, GitHub Action runner and published bundle."""
from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKFLOW_PATH = ROOT / "workflows" / "pinterest-keyword-suggestions-monitor.json"
ACTOR_URL = "https://apify.com/benthepythondev/pinterest-keyword-suggestions-scraper"
RUNNER_PATH = ROOT / "scripts" / "run_pinterest_keyword_suggestions.py"


def load_runner():
    spec = importlib.util.spec_from_file_location("run_pinterest_keyword_suggestions", RUNNER_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


class WorkflowBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = json.loads(WORKFLOW_PATH.read_text(encoding="utf-8"))
        cls.nodes = {node["name"]: node for node in cls.workflow["nodes"]}
        cls.runner = load_runner()

    def test_workflow_shape(self):
        self.assertEqual(
            self.workflow["name"],
            "Monitor Pinterest keyword suggestions with Slack and Sheets",
        )
        self.assertFalse(self.workflow["active"])
        self.assertEqual(self.workflow["settings"]["executionOrder"], "v1")
        expected = {
            "Weekly schedule",
            "Set monitoring settings",
            "Run Pinterest Keyword Suggestions Scraper",
            "Detect suggestion changes",
            "Send Slack digest",
            "Split suggestion rows",
            "Append to Google Sheets",
        }
        self.assertTrue(expected.issubset(self.nodes))
        self.assertEqual(
            self.workflow["connections"]["Weekly schedule"]["main"][0][0]["node"],
            "Set monitoring settings",
        )
        self.assertEqual(
            self.workflow["connections"]["Set monitoring settings"]["main"][0][0]["node"],
            "Run Pinterest Keyword Suggestions Scraper",
        )
        self.assertEqual(
            self.workflow["connections"]["Run Pinterest Keyword Suggestions Scraper"]["main"][0][0]["node"],
            "Detect suggestion changes",
        )
        targets = [
            row["node"]
            for row in self.workflow["connections"]["Detect suggestion changes"]["main"][0]
        ]
        self.assertEqual(targets, ["Send Slack digest", "Split suggestion rows"])
        self.assertEqual(
            self.workflow["connections"]["Split suggestion rows"]["main"][0][0]["node"],
            "Append to Google Sheets",
        )

    def test_notes_and_no_embedded_credentials(self):
        notes = [node for node in self.workflow["nodes"] if node["type"] == "n8n-nodes-base.stickyNote"]
        self.assertGreaterEqual(len(notes), 4)
        all_text = json.dumps(self.workflow)
        self.assertIn(ACTOR_URL, all_text)
        self.assertNotIn('"credentials"', all_text)
        self.assertNotIn("apify_api_", all_text)
        self.assertIn("Authorization: Bearer YOUR_APIFY_TOKEN", all_text)
        for node in self.workflow["nodes"]:
            self.assertIn("position", node)
            self.assertIn("typeVersion", node)

    def test_set_node_matches_actor_inputs(self):
        assignments = {
            row["name"]: row
            for row in self.nodes["Set monitoring settings"]["parameters"]["assignments"]["assignments"]
        }
        expected = {
            "seedKeywords": "string",
            "expansionMode": "string",
            "includeCreators": "boolean",
            "maxQueries": "number",
            "maxSuggestionsPerQuery": "number",
            "maxResults": "number",
            "suggestionType": "string",
            "slackWebhookUrl": "string",
        }
        for name, value_type in expected.items():
            self.assertIn(name, assignments)
            self.assertEqual(assignments[name]["type"], value_type)

    def test_http_node_maps_inputs_to_actor(self):
        params = self.nodes["Run Pinterest Keyword Suggestions Scraper"]["parameters"]
        self.assertEqual(
            params["url"],
            "https://api.apify.com/v2/actors/benthepythondev~pinterest-keyword-suggestions-scraper/run-sync-get-dataset-items",
        )
        self.assertEqual(params["method"], "POST")
        self.assertEqual(params["authentication"], "genericCredentialType")
        self.assertEqual(params["genericAuthType"], "httpHeaderAuth")
        body = params["body"]
        self.assertTrue(body.startswith("={{ JSON.stringify("))
        for field in (
            "seedKeywords",
            "expansionMode",
            "includeCreators",
            "maxQueries",
            "maxSuggestionsPerQuery",
            "maxResults",
        ):
            self.assertIn(field, body)

    def test_code_node_harness(self):
        proc = subprocess.run(
            ["node", str(ROOT / "tests" / "workflow_code_harness.mjs")],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("all checks passed", proc.stdout)

    def test_runner_build_and_parse(self):
        payload = self.runner.build_input(
            seeds="home decor, wedding ideas",
            expansion_mode="alphabet",
            include_creators=True,
            max_queries=20,
            max_suggestions_per_query=8,
            max_results=75,
            suggestion_type="query",
        )
        self.assertEqual(
            payload["input"],
            {
                "seedKeywords": ["home decor", "wedding ideas"],
                "expansionMode": "alphabet",
                "includeCreators": True,
                "maxQueries": 20,
                "maxSuggestionsPerQuery": 8,
                "maxResults": 75,
            },
        )
        self.assertEqual(payload["filters"], {"suggestion_type": "query"})
        self.assertEqual(
            self.runner.build_input(seeds=["home decor", "home decor", "  wedding ideas  "])["input"]["seedKeywords"],
            ["home decor", "wedding ideas"],
        )
        for bad in (
            {"seeds": ""},
            {"seeds": ","},
            {"seeds": ",".join(f"seed {i}" for i in range(21))},
            {"seeds": "x" * 121},
            {"expansion_mode": "letters"},
            {"include_creators": "maybe"},
            {"max_queries": 0},
            {"max_queries": 101},
            {"max_suggestions_per_query": 0},
            {"max_suggestions_per_query": 51},
            {"max_results": 0},
            {"max_results": 1001},
            {"max_results": "many"},
            {"max_results": True},
            {"suggestion_type": "creator"},
        ):
            with self.assertRaises(ValueError):
                self.runner.build_input(**bad)
        rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        parsed = self.runner.parse_suggestions(rows)
        self.assertEqual(
            [row["suggestion"] for row in parsed],
            ["home decor ideas", "home decoration ideas", "home decoration"],
        )
        self.assertEqual(parsed[0]["seed_keyword"], "home decor")
        self.assertEqual(parsed[0]["suggestion_type"], "query")
        self.assertEqual(parsed[0]["rank"], 1)
        self.assertEqual(parsed[0]["query_rank"], 1)
        self.assertEqual(
            parsed[0]["url"],
            "https://www.pinterest.com/search/pins/?q=home+decor+ideas&rs=ac&len=10&source_id=ac_lD8GiVyx",
        )
        self.assertEqual(parsed[0]["suggestion_id"], "ac_lD8GiVyx")
        self.assertFalse(parsed[0]["verified"])
        self.assertIsNone(parsed[0]["native_pin_count"])
        self.assertEqual(self.runner.parse_suggestions(rows, suggestion_type="user"), [])
        self.assertEqual(self.runner.parse_suggestions(rows, suggestion_type="query"), parsed)
        self.assertEqual(
            [row["suggestion"] for row in self.runner.parse_suggestions([{"status": "no_results"}, rows[0]])],
            ["home decor ideas"],
        )
        self.assertEqual(
            [row["suggestion"] for row in self.runner.parse_suggestions({"items": [rows[0], rows[0]]})],
            ["home decor ideas"],
        )
        self.assertEqual(
            [row["suggestion"] for row in self.runner.parse_suggestions({"data": [rows[1]]})],
            ["home decoration ideas"],
        )
        creator = {
            "seed_keyword": "home decor",
            "request_query": "home decor",
            "suggestion": "Inspired by Charm",
            "label": "Inspired by Charm",
            "suggestion_type": "user",
            "username": "inspiredbycharm",
            "full_name": "Inspired by Charm",
            "verified": True,
            "profile_image_url": "https://i.pinimg.com/75x75_RS/example.jpg",
            "native_pin_count": "120",
            "query_rank": 1,
            "rank": 11,
            "source_result_index": 10,
            "scraped_at": "2026-12-17T05:38:59.900000+00:00",
        }
        creator_rows = self.runner.parse_suggestions([creator], suggestion_type="user")
        self.assertEqual(len(creator_rows), 1)
        self.assertEqual(creator_rows[0]["username"], "inspiredbycharm")
        self.assertEqual(creator_rows[0]["native_pin_count"], 120)
        self.assertTrue(creator_rows[0]["verified"])

    def test_runner_detect_changes_and_digest(self):
        rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        seeds = ["home decor", "wedding ideas"]
        changes, state = self.runner.detect_changes(rows, {}, seeds=seeds)
        self.assertEqual(len(changes), 3)
        self.assertEqual([change["change_type"] for change in changes], ["new", "new", "new"])
        self.assertEqual(set(state), {
            "home decor||query||home decor ideas",
            "home decor||query||home decoration ideas",
            "home decor||query||home decoration",
        })
        self.assertEqual(state["home decor||query||home decor ideas"]["rank"], 1)
        again, state = self.runner.detect_changes(rows, state, seeds=seeds)
        self.assertEqual(again, [])

        moved_rows = [dict(row) for row in rows]
        moved_rows[0]["rank"] = 9
        moved_rows[0]["query_rank"] = 2
        moved, state = self.runner.detect_changes(moved_rows, state, seeds=seeds)
        self.assertEqual(len(moved), 1)
        self.assertEqual(moved[0]["change_type"], "moved")
        self.assertEqual(moved[0]["changed_fields"], ["rank", "query_rank"])
        self.assertEqual(moved[0]["previous"], {"rank": 1, "query_rank": 1})
        digest = self.runner.format_digest(moved)
        self.assertIn("Pinterest keyword suggestions update: 1 moved", digest)
        self.assertIn("home decor ideas (moved: rank 1 -> 9, query_rank 1 -> 2)", digest)
        self.assertIn(ACTOR_URL, digest)

        updated_rows = [dict(row) for row in moved_rows]
        updated_rows[0]["suggestion_id"] = "ac_NEWID"
        updated, state = self.runner.detect_changes(updated_rows, state, seeds=seeds)
        self.assertEqual(updated[0]["change_type"], "updated")
        self.assertEqual(updated[0]["changed_fields"], ["suggestion_id"])
        self.assertEqual(updated[0]["previous"], {"suggestion_id": "ac_lD8GiVyx"})
        self.assertIn("suggestion_id: ac_lD8GiVyx -> ac_NEWID", self.runner.format_digest(updated))

        removed, state = self.runner.detect_changes(updated_rows[1:], state, seeds=seeds)
        self.assertEqual(len(removed), 1)
        self.assertEqual(removed[0]["change_type"], "removed")
        self.assertEqual(removed[0]["suggestion"], "home decor ideas")
        self.assertNotIn("home decor||query||home decor ideas", state)
        self.assertIn("home decor ideas (removed)", self.runner.format_digest(removed))

        truncated, _ = self.runner.detect_changes(updated_rows[1:3], state, seeds=seeds, max_results=2)
        self.assertEqual(truncated, [])

        filtered, _ = self.runner.detect_changes(rows, {}, seeds=seeds, suggestion_type="query")
        self.assertEqual(len(filtered), 3)
        self.assertEqual(len(self.runner.detect_changes(self.runner.parse_suggestions(rows, suggestion_type="query"), {}, seeds=seeds, suggestion_type="user")[0]), 3)

        self.assertEqual(
            self.runner.format_digest([]),
            "Pinterest keyword suggestions: no changes",
        )

    def test_cli_dry_run(self):
        proc = subprocess.run(
            [
                sys.executable, str(RUNNER_PATH), "--dry-run",
                "--seeds", "home decor, wedding ideas",
                "--expansion-mode", "alphabet",
                "--include-creators",
                "--max-queries", "15",
                "--max-suggestions-per-query", "8",
                "--max-results", "25",
                "--suggestion-type", "query",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(
            data["input"],
            {
                "seedKeywords": ["home decor", "wedding ideas"],
                "expansionMode": "alphabet",
                "includeCreators": True,
                "maxQueries": 15,
                "maxSuggestionsPerQuery": 8,
                "maxResults": 25,
            },
        )
        self.assertEqual(data["filters"], {"suggestion_type": "query"})

    def test_cli_rejects_invalid_input(self):
        proc = subprocess.run(
            [sys.executable, str(RUNNER_PATH), "--dry-run", "--expansion-mode", "slow"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("expansion_mode must be seed_only or alphabet", proc.stderr)

    def _serve(self, handler_cls):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server

    def test_cli_against_mock_apify_endpoint_with_state(self):
        captured = []
        rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                captured.append({
                    "path": self.path,
                    "auth": self.headers.get("Authorization"),
                    "probe": self.headers.get("X-IE-Probe"),
                    "body": json.loads(self.rfile.read(length).decode("utf-8")),
                })
                payload = json.dumps(rows).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = self._serve(Handler)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                out_path = pathlib.Path(tmp) / "suggestions.json"
                state_path = pathlib.Path(tmp) / "state.json"
                gh_path = pathlib.Path(tmp) / "github-output.txt"
                env = {k: v for k, v in os.environ.items() if k not in ("APIFY_TOKEN", "PKS_APIFY_TOKEN")}
                base_args = [
                    sys.executable, str(RUNNER_PATH),
                    "--token", "test-token",
                    "--endpoint", f"http://127.0.0.1:{server.server_port}/run-sync-get-dataset-items",
                    "--seeds", "home decor",
                    "--max-results", "10",
                    "--state-file", str(state_path),
                    "--output", str(out_path),
                    "--probe",
                ]
                first = subprocess.run(
                    base_args + ["--github-output", str(gh_path)],
                    cwd=ROOT, text=True, capture_output=True, timeout=60, env=env,
                )
                self.assertEqual(first.returncode, 0, first.stderr)
                self.assertEqual(captured[0]["auth"], "Bearer test-token")
                self.assertEqual(captured[0]["probe"], "1")
                self.assertIn("timeout=300", captured[0]["path"])
                self.assertEqual(
                    captured[0]["body"],
                    {
                        "seedKeywords": ["home decor"],
                        "expansionMode": "seed_only",
                        "includeCreators": False,
                        "maxQueries": 10,
                        "maxSuggestionsPerQuery": 12,
                        "maxResults": 10,
                    },
                )
                written = json.loads(out_path.read_text(encoding="utf-8"))
                self.assertEqual(len(written), 3)
                self.assertEqual(written[0]["suggestion"], "home decor ideas")
                self.assertTrue(state_path.is_file())
                gh_text = gh_path.read_text(encoding="utf-8")
                self.assertIn("count=3", gh_text)
                self.assertIn("new_count=3", gh_text)
                self.assertIn("moved_count=0", gh_text)
                self.assertIn("updated_count=0", gh_text)
                self.assertIn("removed_count=0", gh_text)
                self.assertIn("PKS_EOF", gh_text)
                second = subprocess.run(
                    base_args,
                    cwd=ROOT, text=True, capture_output=True, timeout=60, env=env,
                )
                self.assertEqual(second.returncode, 0, second.stderr)
                self.assertEqual(json.loads(out_path.read_text(encoding="utf-8")), [])
                self.assertIn("Pinterest keyword suggestions: no changes", second.stdout)
        finally:
            server.shutdown()
            server.server_close()

    def test_cli_reports_http_failure(self):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                payload = b'{"error":{"message":"actor failed"}}'
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = self._serve(Handler)
        try:
            proc = subprocess.run(
                [
                    sys.executable, str(RUNNER_PATH),
                    "--token", "test-token",
                    "--endpoint", f"http://127.0.0.1:{server.server_port}/run-sync-get-dataset-items",
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                timeout=60,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn("HTTP 500", proc.stderr)
        finally:
            server.shutdown()
            server.server_close()

    def test_committed_real_run_and_snapshot(self):
        rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rows), 3)
        required = {
            "seed_keyword", "request_query", "suggestion", "label", "suggestion_type",
            "suggestion_id", "url", "query_rank", "rank", "source_result_index", "scraped_at",
        }
        for row in rows:
            self.assertTrue(required.issubset(row), required - set(row))
            self.assertNotEqual(row.get("status"), "no_results")
            self.assertEqual(row["seed_keyword"], "home decor")
            self.assertEqual(row["suggestion_type"], "query")
        self.assertEqual(rows[0]["suggestion"], "home decor ideas")
        self.assertEqual(rows[0]["rank"], 1)
        self.assertEqual(rows[1]["suggestion"], "home decoration ideas")
        self.assertEqual(rows[2]["suggestion"], "home decoration")
        snapshot = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(snapshot["actor"], "benthepythondev/pinterest-keyword-suggestions-scraper")
        self.assertEqual(snapshot["actor_id"], "Rd6LVyIN4jayxqwuR")
        self.assertEqual(snapshot["store_url"], ACTOR_URL)
        prices = {event["event"]: event["price_usd"] for event in snapshot["pricing_events"]}
        self.assertIn("apify-default-dataset-item", prices)
        self.assertIn("apify-actor-start", prices)
        self.assertEqual(prices["apify-default-dataset-item"], 0.0002)
        self.assertEqual(prices["apify-actor-start"], 0.00005)

    def test_docs_and_metadata(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("n8n", readme)
        self.assertIn(ACTOR_URL, readme)
        self.assertIn("Import from File", readme)
        self.assertIn("Authorization: Bearer", readme)
        self.assertIn("GitHub Action", readme)
        self.assertIn("FAQ", readme)
        self.assertIn("Cost", readme)
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("n8n", llms)
        self.assertIn(ACTOR_URL, llms)
        action = (ROOT / "action.yml").read_text(encoding="utf-8")
        self.assertIn("using: composite", action)
        self.assertIn("apify_token", action)
        self.assertIn("github.action_path", action)
        self.assertIn("state_file", action)
        listing = (ROOT / "docs" / "listing-research.md").read_text(encoding="utf-8")
        for heading in ("# Listing research:", "## Search terms", "## Rivals", "## Applied", "## Feature baseline", "## AI search"):
            self.assertIn(heading, listing)
        launch = (ROOT / "docs" / "launch-plan.md").read_text(encoding="utf-8")
        for heading in ("# Launch week:", "## Day 1", "## Day 2-3", "## Day 4-7", "## Measure"):
            self.assertIn(heading, launch)
        for path in ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts or "tests" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for bad in ("github.io", "stripe.com", "gumroad.com", "rapidapi.com", "paypal.com", "lemonsqueezy", "apify_api_"):
                self.assertNotIn(bad, text.lower(), f"{bad} in {path.relative_to(ROOT)}")
            if path.suffix != ".json":
                self.assertNotIn("\u2014", text, f"em dash in {path.relative_to(ROOT)}")
                self.assertNotIn("\u2013", text, f"en dash in {path.relative_to(ROOT)}")


if __name__ == "__main__":
    unittest.main()
