const assert = require('node:assert/strict');
const fs = require('node:fs');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync('app.py', 'utf8').split('async function findCompetitors(force=false){')[1]
  .split('// A remote retailer')[0];
const busy = (status, code, delay) => ({
  status,
  headers: new Headers({'Retry-After': String(delay)}),
  json: async () => ({code}),
});
const ok = {status: 200, headers: new Headers()};

function harness(responses, duringWait = () => {}) {
  const fields = new Map();
  function field(id) {
    if (!fields.has(id)) fields.set(id, {value: '', textContent: ''});
    return fields.get(id);
  }
  field('competitorPart').value = '9395';
  field('competitorOfficialUrl').value = 'https://example.org/9395';
  const requests = [];
  const waits = [];
  const reports = [];
  let now = 0;
  const context = vm.createContext({
    $: field, URLSearchParams, competitorBusy: false, competitorShownPart: null,
    clearWhyLaserBrowserPack() {},
    Date: {now: () => now},
    setTimeout(resolve, delay) {
      waits.push({delay, status: field('competitorStatus').textContent});
      assert.equal(field('competitorBtn').disabled, true);
      duringWait(field);
      now += delay;
      resolve();
    },
    async fetch(url) {
      requests.push(url);
      assert.ok(responses.length, 'Unexpected request');
      return responses.shift();
    },
    async readApiJson(response) {
      if (response.status !== 200) throw Error('Search failed');
      return {results: ['Wallmek']};
    },
    renderCompetitorReport(data) {reports.push(data);},
  });
  vm.runInContext('async function findCompetitors(force=false){' + source, context);
  return {field, requests, waits, reports, run: () => context.findCompetitors(true)};
}

test('retries artwork and memory busy responses, preserving the search', async () => {
  const h = harness([busy(429, 'competitor_artwork_busy', 30), busy(503, 'memory', 25), ok]);
  await h.run();
  assert.deepEqual(h.waits.map(({delay}) => delay), [30000, 25000]);
  assert.match(h.waits[0].status, /Waiting for artwork to finish/);
  assert.equal(new Set(h.requests).size, 1);
  assert.match(h.requests[0], /9395\?refresh=1&uk_url=/);
  assert.equal(h.reports.length, 1);
  assert.equal(h.field('competitorBtn').disabled, false);
});

test('stops retrying when the part changes', async () => {
  const h = harness([busy(429, 'competitor_artwork_busy', 30), ok], field => {
    field('competitorPart').value = '8324';
  });
  await h.run();
  assert.equal(h.requests.length, 1);
  assert.equal(h.reports.length, 0);
  assert.match(h.field('competitorStatus').textContent, /inputs changed/);
});

test('stops waiting after five minutes and restores controls', async () => {
  const h = harness(Array.from({length: 10}, () => busy(429, 'competitor_artwork_busy', 30)));
  await h.run();
  assert.equal(h.requests.length, 10);
  assert.equal(h.waits.length, 9);
  assert.match(h.field('competitorStatus').textContent, /still busy/);
  assert.equal(h.field('competitorBtn').disabled, false);
});

test('ordinary failures are shown without automatic retry', async () => {
  const h = harness([{status: 503, headers: new Headers()}]);
  await h.run();
  assert.equal(h.requests.length, 1);
  assert.equal(h.waits.length, 0);
  assert.equal(h.field('competitorStatus').textContent, 'Search failed');
});
