import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const workflow = JSON.parse(
  fs.readFileSync(path.join(root, 'workflows', 'pinterest-keyword-suggestions-monitor.json'), 'utf8')
);
const node = workflow.nodes.find((item) => item.name === 'Detect suggestion changes');
assert.ok(node, 'workflow must contain the Code node');
const code = node.parameters.jsCode;
const sampleRows = JSON.parse(
  fs.readFileSync(path.join(root, 'examples', 'real-run.json'), 'utf8')
);

const settings = {
  seedKeywords: 'home decor, wedding ideas',
  expansionMode: 'seed_only',
  includeCreators: false,
  maxQueries: 10,
  maxSuggestionsPerQuery: 12,
  maxResults: 50,
  suggestionType: '',
  slackWebhookUrl: 'https://hooks.slack.com/services/REPLACE/WITH/YOUR/WEBHOOK',
};

function runCode(input, staticData, config = settings) {
  const $input = { all: () => input.map((json) => ({ json })) };
  const $getWorkflowStaticData = (scope) => {
    assert.equal(scope, 'global');
    return staticData;
  };
  const $ = (name) => {
    assert.equal(name, 'Set monitoring settings');
    return { first: () => ({ json: config }) };
  };
  const fn = new Function('$input', '$getWorkflowStaticData', '$', code);
  return fn($input, $getWorkflowStaticData, $);
}

// First run: every returned suggestion is new, with real facts from the live run.
const state = {};
let out = runCode(sampleRows, state);
assert.equal(out.length, 1);
assert.equal(out[0].json.count, 3);
assert.equal(out[0].json.new_count, 3);
assert.equal(out[0].json.moved_count, 0);
assert.equal(out[0].json.updated_count, 0);
assert.equal(out[0].json.removed_count, 0);
assert.equal(out[0].json.subject, 'Pinterest keyword suggestions update: 3 new');
assert.equal(out[0].json.slackWebhookUrl, settings.slackWebhookUrl);
assert.equal(out[0].json.changes[0].suggestion, 'home decor ideas');
assert.equal(out[0].json.changes[0].seed_keyword, 'home decor');
assert.equal(out[0].json.changes[0].rank, 1);
assert.equal(out[0].json.changes[0].change_type, 'new');
assert.equal(out[0].json.changes[0].url, 'https://www.pinterest.com/search/pins/?q=home+decor+ideas&rs=ac&len=10&source_id=ac_lD8GiVyx');
assert.ok(out[0].json.digest.includes('1. home decor ideas (new)'));
assert.ok(out[0].json.digest.includes('seed home decor | query | rank 1 | query rank 1'));
assert.ok(out[0].json.digest.includes('Powered by https://apify.com/benthepythondev/pinterest-keyword-suggestions-scraper'));
assert.ok(Object.keys(state.pinterestKeywordSuggestions).length === 3);
const firstKey = 'home decor||query||home decor ideas';
assert.equal(state.pinterestKeywordSuggestions[firstKey].first_seen, '2026-12-17T05:38:59.609752+00:00');

// Second run with the same rows returns no items, so Slack and Sheets are skipped.
assert.deepEqual(runCode(sampleRows, state), []);

// A rank change on an existing suggestion is reported as moved with the old rank.
const moved = sampleRows.map((row) => (
  row.suggestion === 'home decor ideas' ? { ...row, rank: 9, query_rank: 2, source_result_index: 8 } : row
));
out = runCode(moved, state);
assert.equal(out.length, 1);
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.moved_count, 1);
assert.equal(out[0].json.subject, 'Pinterest keyword suggestions update: 1 moved');
assert.equal(out[0].json.changes[0].change_type, 'moved');
assert.deepEqual(out[0].json.changes[0].changed_fields, ['rank', 'query_rank']);
assert.equal(out[0].json.changes[0].previous.rank, 1);
assert.ok(out[0].json.digest.includes('home decor ideas (moved: rank 1 -> 9, query_rank 1 -> 2)'));
assert.deepEqual(runCode(moved, state), []);

// A metadata change is reported as updated, not moved.
const updated = moved.map((row) => (
  row.suggestion === 'home decor ideas' ? { ...row, suggestion_id: 'ac_NEWID', url: 'https://www.pinterest.com/search/pins/?q=home+decor+ideas&rs=ac&source_id=ac_NEWID' } : row
));
out = runCode(updated, state);
assert.equal(out.length, 1);
assert.equal(out[0].json.updated_count, 1);
assert.equal(out[0].json.changes[0].change_type, 'updated');
assert.deepEqual(out[0].json.changes[0].changed_fields, ['suggestion_id', 'url']);
assert.ok(out[0].json.digest.includes('updated: suggestion_id, url'));
assert.ok(out[0].json.digest.includes('suggestion_id: ac_lD8GiVyx -> ac_NEWID'));
assert.deepEqual(runCode(updated, state), []);

// A complete snapshot that drops a phrase reports it as removed.
const shorter = updated.filter((row) => row.suggestion !== 'home decor ideas');
out = runCode(shorter, state);
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.removed_count, 1);
assert.equal(out[0].json.changes[0].suggestion, 'home decor ideas');
assert.equal(out[0].json.changes[0].change_type, 'removed');
assert.ok(out[0].json.digest.includes('1. home decor ideas (removed)'));
assert.deepEqual(runCode(shorter, state), []);

// A capped run (row count equals maxResults) does not report removals.
let cappedState = {};
runCode(sampleRows, cappedState);
const capped = runCode(sampleRows.slice(0, 2), cappedState, { ...settings, maxResults: 2 });
assert.deepEqual(capped, []);

// The suggestionType filter keeps only matching row types.
const creatorRow = {
  seed_keyword: 'home decor',
  request_query: 'home decor',
  suggestion: 'Inspired by Charm',
  label: 'Inspired by Charm',
  suggestion_type: 'user',
  suggestion_id: null,
  url: 'https://www.pinterest.com/inspiredbycharm/',
  username: 'inspiredbycharm',
  full_name: 'Inspired by Charm',
  verified: true,
  profile_image_url: 'https://i.pinimg.com/75x75_RS/example.jpg',
  native_pin_count: 120,
  query_rank: 1,
  rank: 11,
  source_result_index: 10,
  scraped_at: '2026-12-17T05:38:59.900000+00:00',
};
const mixed = runCode([creatorRow], {});
assert.equal(mixed.length, 1);
assert.equal(mixed[0].json.changes[0].suggestion_type, 'user');
assert.equal(mixed[0].json.changes[0].username, 'inspiredbycharm');
assert.ok(mixed[0].json.digest.includes('creator inspiredbycharm'));
assert.deepEqual(runCode(sampleRows, {}, { ...settings, suggestionType: 'user' }), []);
out = runCode([creatorRow], {}, { ...settings, suggestionType: 'user' });
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.changes[0].suggestion, 'Inspired by Charm');

// The Actor's empty-result marker and malformed rows are ignored.
assert.deepEqual(runCode([{ status: 'no_results' }], {}), []);
assert.deepEqual(runCode([], {}), []);
assert.deepEqual(runCode([{ seed_keyword: 'home decor', suggestion: '' }], {}), []);

// A single JSON array item from the HTTP Request node is unwrapped.
out = rungCodeUnwrap();
function rungCodeUnwrap() {
  return runCode([sampleRows], {});
}
assert.equal(out[0].json.count, 3);

console.log('workflow code harness: all checks passed');
