#!/usr/bin/env python3
"""Run the Pinterest Keyword Suggestions Scraper Apify Actor and save new or changed suggestions.

Standard library only. Used by the GitHub Action and usable as a CLI.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
import urllib.error
import urllib.request

DEFAULT_ENDPOINT = (
    "https://api.apify.com/v2/acts/"
    "benthepythondev~pinterest-keyword-suggestions-scraper/run-sync-get-dataset-items"
)
ACTOR_URL = "https://apify.com/benthepythondev/pinterest-keyword-suggestions-scraper"
EXPANSION_MODES = ("seed_only", "alphabet")
SUGGESTION_TYPES = ("", "query", "user")
DEFAULT_SEEDS = "home decor, wedding ideas"


def env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise SystemExit(f"{name} must be an integer, got {raw!r}") from exc


def clean(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def to_int(value: object, default: int = 0) -> int:
    if isinstance(value, bool):
        return default
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if not number == number or number in (float("inf"), float("-inf")):
        return default
    return int(number)


def parse_bool(value: object, name: str = "include_creators") -> bool:
    if isinstance(value, bool):
        return value
    text = clean(value).lower()
    if text in ("1", "true", "yes", "on"):
        return True
    if text in ("0", "false", "no", "off", ""):
        return False
    raise ValueError(f"{name} must be true or false")


def parse_seeds(value: object) -> list[str]:
    if isinstance(value, str):
        parts = value.split(",")
    elif isinstance(value, (list, tuple)):
        parts = list(value)
    else:
        raise ValueError("seeds must be a comma-separated string or a list")
    seeds = []
    seen = set()
    for part in parts:
        seed = clean(part)
        if not seed or seed in seen:
            continue
        if len(seed) > 120:
            raise ValueError("each seed keyword must be 120 characters or fewer")
        seen.add(seed)
        seeds.append(seed)
    if not seeds:
        raise ValueError("at least one seed keyword is required")
    if len(seeds) > 20:
        raise ValueError("at most 20 seed keywords per run")
    return seeds


def build_input(
    *,
    seeds: object = DEFAULT_SEEDS,
    expansion_mode: str = "seed_only",
    include_creators: object = False,
    max_queries: object = 10,
    max_suggestions_per_query: object = 12,
    max_results: object = 50,
    suggestion_type: str = "",
) -> dict:
    seed_list = parse_seeds(seeds)
    mode = clean(expansion_mode)
    if mode not in EXPANSION_MODES:
        raise ValueError("expansion_mode must be seed_only or alphabet")
    creators = parse_bool(include_creators)
    limits = {}
    for label, value, low, high in (
        ("max_queries", max_queries, 1, 100),
        ("max_suggestions_per_query", max_suggestions_per_query, 1, 50),
        ("max_results", max_results, 1, 1000),
    ):
        if isinstance(value, bool):
            raise ValueError(f"{label} must be an integer between {low} and {high}")
        try:
            number = int(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{label} must be an integer between {low} and {high}") from exc
        if not low <= number <= high:
            raise ValueError(f"{label} must be between {low} and {high}")
        limits[label] = number
    type_filter = clean(suggestion_type)
    if type_filter not in SUGGESTION_TYPES:
        raise ValueError("suggestion_type must be empty, query or user")
    return {
        "input": {
            "seedKeywords": seed_list,
            "expansionMode": mode,
            "includeCreators": creators,
            "maxQueries": limits["max_queries"],
            "maxSuggestionsPerQuery": limits["max_suggestions_per_query"],
            "maxResults": limits["max_results"],
        },
        "filters": {"suggestion_type": type_filter},
    }


def suggestion_key(row: dict) -> str:
    return "||".join(
        (
            clean(row.get("seed_keyword")),
            clean(row.get("suggestion_type")) or "query",
            clean(row.get("suggestion")),
        )
    )


def normalize_suggestion(row: dict) -> dict:
    raw_pins = row.get("native_pin_count")
    native_pins = None
    if raw_pins not in (None, ""):
        try:
            native_pins = int(raw_pins)
        except (TypeError, ValueError):
            native_pins = None
    suggestion = clean(row.get("suggestion") or row.get("label") or row.get("username"))
    return {
        "seed_keyword": clean(row.get("seed_keyword")),
        "request_query": clean(row.get("request_query")),
        "suggestion": suggestion,
        "label": clean(row.get("label")) or suggestion,
        "suggestion_type": clean(row.get("suggestion_type")) or "query",
        "suggestion_id": clean(row.get("suggestion_id")),
        "url": clean(row.get("url")),
        "username": clean(row.get("username")),
        "full_name": clean(row.get("full_name")),
        "verified": row.get("verified") is True,
        "profile_image_url": clean(row.get("profile_image_url")),
        "native_pin_count": native_pins,
        "query_rank": to_int(row.get("query_rank")),
        "rank": to_int(row.get("rank")),
        "source_result_index": to_int(row.get("source_result_index")),
        "scraped_at": clean(row.get("scraped_at")),
    }


def parse_suggestions(response: object, *, suggestion_type: str = "") -> list[dict]:
    """Accept the dataset JSON array, a single item, or a wrapped data object."""
    rows: object = response
    if isinstance(response, dict) and isinstance(response.get("data"), list):
        rows = response["data"]
    if isinstance(response, dict) and isinstance(response.get("items"), list):
        rows = response["items"]
    if isinstance(rows, dict):
        rows = [rows]
    if not isinstance(rows, list):
        return []
    type_filter = clean(suggestion_type)
    if type_filter not in SUGGESTION_TYPES:
        raise ValueError("suggestion_type must be empty, query or user")
    out = []
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or row.get("status") == "no_results":
            continue
        item = normalize_suggestion(row)
        if not item["seed_keyword"] or not item["suggestion"]:
            continue
        if type_filter and item["suggestion_type"] != type_filter:
            continue
        key = suggestion_key(item)
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    out.sort(key=lambda row: (
        row["seed_keyword"].lower(),
        row["suggestion_type"],
        row["query_rank"],
        row["rank"],
        row["suggestion"].lower(),
    ))
    return out


def _snapshot_of(entry: dict) -> dict:
    return {
        "seed_keyword": clean(entry.get("seed_keyword")),
        "request_query": clean(entry.get("request_query")),
        "suggestion": clean(entry.get("suggestion")),
        "label": clean(entry.get("label")),
        "suggestion_type": clean(entry.get("suggestion_type")) or "query",
        "suggestion_id": clean(entry.get("suggestion_id")),
        "url": clean(entry.get("url")),
        "username": clean(entry.get("username")),
        "full_name": clean(entry.get("full_name")),
        "verified": entry.get("verified") is True,
        "profile_image_url": clean(entry.get("profile_image_url")),
        "native_pin_count": entry.get("native_pin_count"),
        "query_rank": to_int(entry.get("query_rank")),
        "rank": to_int(entry.get("rank")),
        "source_result_index": to_int(entry.get("source_result_index")),
        "scraped_at": clean(entry.get("scraped_at")),
    }


def detect_changes(
    rows: list[dict],
    state: object,
    *,
    seeds: list[str] | None = None,
    max_results: int = 50,
    suggestion_type: str = "",
) -> tuple[list[dict], dict]:
    """Compare normalized suggestions with the previous snapshot keyed by seed, type and phrase."""
    previous_state = state if isinstance(state, dict) else {}
    next_state = {
        key: dict(value) if isinstance(value, dict) else value
        for key, value in previous_state.items()
    }
    current_keys = set()
    changes = []
    for raw in rows:
        if not isinstance(raw, dict) or raw.get("status") == "no_results":
            continue
        row = normalize_suggestion(raw)
        if not row["seed_keyword"] or not row["suggestion"]:
            continue
        key = suggestion_key(row)
        current_keys.add(key)
        prev = previous_state.get(key)
        if not isinstance(prev, dict):
            change = {
                **row,
                "change_type": "new",
                "changed_fields": [],
                "previous": {},
                "first_seen": row["scraped_at"] or "",
                "last_seen": row["scraped_at"] or "",
            }
        else:
            before = _snapshot_of(prev)
            changed_fields = []
            for field in (
                "rank",
                "query_rank",
                "suggestion_id",
                "url",
                "label",
                "username",
                "full_name",
                "verified",
                "profile_image_url",
                "native_pin_count",
            ):
                if before[field] != row[field]:
                    changed_fields.append(field)
            if not changed_fields:
                next_state[key] = {
                    **prev,
                    "last_seen": row["scraped_at"] or prev.get("last_seen") or "",
                }
                continue
            previous = {field: before[field] for field in changed_fields}
            only_rank = set(changed_fields).issubset({"rank", "query_rank"})
            change = {
                **row,
                "change_type": "moved" if only_rank else "updated",
                "changed_fields": changed_fields,
                "previous": previous,
                "first_seen": clean(prev.get("first_seen")) or row["scraped_at"] or "",
                "last_seen": row["scraped_at"] or "",
            }
        changes.append(change)
        next_state[key] = {
            **_snapshot_of(row),
            "first_seen": change["first_seen"],
            "last_seen": change["last_seen"],
        }

    type_filter = clean(suggestion_type)
    monitored_seeds = [clean(seed) for seed in (seeds or []) if clean(seed)]
    if not monitored_seeds:
        monitored_seeds = sorted({row["seed_keyword"] for row in rows if row.get("seed_keyword")})
    complete_snapshot = bool(rows) and max_results > 0 and len(rows) < max_results
    if complete_snapshot:
        for key, prev in sorted(previous_state.items()):
            if key in current_keys or not isinstance(prev, dict):
                continue
            snapshot = _snapshot_of(prev)
            if snapshot["seed_keyword"] not in monitored_seeds:
                continue
            if type_filter and snapshot["suggestion_type"] != type_filter:
                continue
            changes.append({
                **snapshot,
                "change_type": "removed",
                "changed_fields": [],
                "previous": snapshot,
                "first_seen": clean(prev.get("first_seen")),
                "last_seen": clean(prev.get("last_seen")),
            })
            next_state.pop(key, None)

    changes.sort(key=lambda row: (
        row["seed_keyword"].lower(),
        row["suggestion_type"],
        row["rank"],
        row["suggestion"].lower(),
        row["change_type"],
    ))
    return changes, next_state


def format_digest(changes: list[dict]) -> str:
    if not changes:
        return "Pinterest keyword suggestions: no changes"
    counts = {"new": 0, "moved": 0, "updated": 0, "removed": 0}
    for change in changes:
        counts[change.get("change_type")] = counts.get(change.get("change_type"), 0) + 1
    parts = []
    for label, word in (("new", "new"), ("moved", "moved"), ("updated", "updated"), ("removed", "removed")):
        if counts.get(label):
            parts.append(f"{counts[label]} {word}")
    subject = "Pinterest keyword suggestions update: " + ", ".join(parts)
    lines = []
    for index, change in enumerate(changes, start=1):
        status = change.get("change_type") or "changed"
        changed_fields = change.get("changed_fields") or []
        if status == "moved" and changed_fields:
            previous = change.get("previous") or {}
            bits = [f"{field} {previous.get(field)} -> {change.get(field)}" for field in changed_fields]
            status = "moved: " + ", ".join(bits)
        elif status == "updated" and changed_fields:
            status = "updated: " + ", ".join(changed_fields)
        meta = [
            f"seed {change.get('seed_keyword') or '?'}",
            change.get("suggestion_type") or "query",
            f"rank {change.get('rank') or 0}",
            f"query rank {change.get('query_rank') or 0}",
        ]
        if change.get("username"):
            meta.append(f"creator {change['username']}")
        block = [f"{index}. {change.get('suggestion') or '?'} ({status})", " | ".join(meta)]
        if change.get("change_type") == "updated":
            previous = change.get("previous") or {}
            for field in changed_fields:
                if field in ("rank", "query_rank"):
                    continue
                block.append(f"{field}: {clean(previous.get(field)) or '(empty)'} -> {clean(change.get(field)) or '(empty)'}")
        if change.get("url"):
            block.append(str(change["url"]))
        lines.append("\n".join(block))
    return subject + "\n\n" + "\n\n".join(lines) + f"\n\nPowered by {ACTOR_URL}"


def request_suggestions(endpoint: str, payload: dict, token: str, *, probe: bool = False, timeout: int = 300) -> object:
    url = f"{endpoint}?timeout={timeout}&format=json&clean=true"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "pinterest-keyword-suggestions-scraper-n8n-workflow/1.0",
    }
    if probe:
        headers["X-IE-Probe"] = "1"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout + 30) as response:
            body = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"Apify Actor request failed with HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify Actor request failed: {exc.reason}") from exc
    try:
        return json.loads(body) if body.strip() else []
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Apify Actor returned non-JSON output: {body[:200]}") from exc


def write_github_output(path: str, outputs: dict[str, str]) -> None:
    with open(path, "a", encoding="utf-8") as handle:
        for key, value in outputs.items():
            if "\n" in value:
                handle.write(f"{key}<<PKS_EOF\n{value}\nPKS_EOF\n")
            else:
                handle.write(f"{key}={value}\n")


def load_state(path: str) -> dict:
    if not path:
        return {}
    state_path = pathlib.Path(path)
    if not state_path.is_file():
        return {}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"state file {path} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise SystemExit(f"state file {path} must contain a JSON object keyed by suggestion")
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Pinterest Keyword Suggestions Actor and save new or changed suggestions.")
    parser.add_argument("--token", default=os.environ.get("APIFY_TOKEN") or os.environ.get("PKS_APIFY_TOKEN"))
    parser.add_argument("--seeds", default=os.environ.get("PKS_SEEDS", DEFAULT_SEEDS))
    parser.add_argument("--expansion-mode", default=os.environ.get("PKS_EXPANSION_MODE", "seed_only"))
    parser.add_argument("--include-creators", nargs="?", const="true", default=os.environ.get("PKS_INCLUDE_CREATORS", "false"))
    parser.add_argument("--max-queries", type=int, default=env_int("PKS_MAX_QUERIES", 10))
    parser.add_argument("--max-suggestions-per-query", type=int, default=env_int("PKS_MAX_SUGGESTIONS_PER_QUERY", 12))
    parser.add_argument("--max-results", type=int, default=env_int("PKS_MAX_RESULTS", 50))
    parser.add_argument("--suggestion-type", default=os.environ.get("PKS_SUGGESTION_TYPE", ""))
    parser.add_argument("--state-file", default=os.environ.get("PKS_STATE_FILE", ""))
    parser.add_argument("--output", default=os.environ.get("PKS_OUTPUT_PATH", "pinterest-keyword-suggestions.json"))
    parser.add_argument("--github-output", default="")
    parser.add_argument("--endpoint", default=os.environ.get("PKS_ENDPOINT", DEFAULT_ENDPOINT))
    parser.add_argument("--probe", action="store_true", help="Add the X-IE-Probe header for live QA checks")
    parser.add_argument("--dry-run", action="store_true", help="Print the Actor input and exit without a request")
    args = parser.parse_args(argv)

    try:
        payload = build_input(
            seeds=args.seeds,
            expansion_mode=args.expansion_mode,
            include_creators=args.include_creators,
            max_queries=args.max_queries,
            max_suggestions_per_query=args.max_suggestions_per_query,
            max_results=args.max_results,
            suggestion_type=args.suggestion_type,
        )
    except ValueError as exc:
        print(f"Invalid input: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        print(json.dumps({"endpoint": args.endpoint, **payload}, indent=2))
        return 0

    if not args.token:
        print("Set APIFY_TOKEN or pass --token", file=sys.stderr)
        return 2

    try:
        response = request_suggestions(args.endpoint, payload["input"], args.token, probe=args.probe)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    rows = parse_suggestions(response, suggestion_type=payload["filters"]["suggestion_type"])
    state = load_state(args.state_file)
    changes, next_state = detect_changes(
        rows,
        state,
        seeds=payload["input"]["seedKeywords"],
        max_results=payload["input"]["maxResults"],
        suggestion_type=payload["filters"]["suggestion_type"],
    )
    digest = format_digest(changes)
    counts = {"new": 0, "moved": 0, "updated": 0, "removed": 0}
    for change in changes:
        counts[change.get("change_type")] = counts.get(change.get("change_type"), 0) + 1

    output_path = pathlib.Path(args.output)
    if output_path.parent and not output_path.parent.exists():
        output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(changes, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if args.state_file:
        state_path = pathlib.Path(args.state_file)
        if state_path.parent and not state_path.parent.exists():
            state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(next_state, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")

    print(digest)
    print(f"\nSaved {len(changes)} new or changed suggestions to {output_path}")
    if args.github_output:
        write_github_output(
            args.github_output,
            {
                "count": str(len(changes)),
                "new_count": str(counts["new"]),
                "moved_count": str(counts["moved"]),
                "updated_count": str(counts["updated"]),
                "removed_count": str(counts["removed"]),
                "digest": digest,
                "output_path": str(output_path),
            },
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
