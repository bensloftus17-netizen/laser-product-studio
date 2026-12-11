(() => {
 const el = id => document.getElementById(id);
 const scan = el('demandScan');
 if (!scan) return;
 const esc = value => String(value ?? '').replace(/[&<>"']/g, char =>
  ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
 const link = (url, label) => '<a href="' + esc(url) +
  '" target="_blank" rel="noopener noreferrer">' + esc(label) + ' ↗</a>';
 let report = null, active = null, loading = false;

 function render() {
  const category = el('demandCategory').value;
  const results = report.results.filter(row => !category || row.category === category);
  if (!results.some(row => row.id === active)) active = results[0]?.id;
  el('demandResults').innerHTML = results.map(row =>
   '<button type="button" class="secondary launch-row" data-demand="' + esc(row.id) +
   '" aria-pressed="' + (active === row.id) + '"><strong>' + esc(row.title) + '</strong><small>' +
   esc(row.category) + ' · ' + row.evidence.length + ' linked ' +
   (row.evidence.length === 1 ? 'discussion' : 'discussions') + '</small></button>').join('') ||
   '<p>No tool request came up in at least two independent discussions in the available sources.</p>';
  const row = results.find(item => item.id === active);
  el('demandDetail').innerHTML = row ? '<article><small>' + esc(row.category) + '</small><h3>' +
   esc(row.title) + '</h3><section class="launch-alternative"><h4>Workshop need</h4><p>' +
   esc(row.request) + '</p><span class="launch-signal-badge">' + esc(row.strength) +
   '</span><p>Tool availability still to verify.</p></section><h4>What technicians said</h4><ul class="demand-evidence">' + row.evidence.map(post =>
   '<li><p><strong>' + esc(post.evidence_type || 'Tool requested') + '</strong> ' +
   esc(post.request_excerpt) + '</p>' +
   (post.shortfall_excerpt ? '<p><strong>What falls short</strong> “' + esc(post.shortfall_excerpt) + '”</p>' : '') +
   '<small>' + esc(post.source) + (post.reported_on ? ' · Historical report · ' + esc(post.reported_on) : '') +
   '</small>' + link(post.url, post.title) + '</li>').join('') + '</ul></article>' : '';
 }

 async function load(refresh = false) {
  if (loading) return;
  loading = true;
  scan.disabled = true;
  el('demandStatus').textContent = 'Checking public discussion sources…';
  try {
   const response = await fetch('/api/demand-watch' + (refresh ? '?refresh=1' : ''));
   if (!response.ok) throw new Error('Scan unavailable');
   report = await response.json();
   const select = el('demandCategory');
   const current = select.value;
   const categories = [...new Set(report.results.map(row => row.category))].sort();
   select.innerHTML = '<option value="">All workshop jobs</option>' + categories.map(category =>
    '<option>' + esc(category) + '</option>').join('');
   select.value = categories.includes(current) ? current : '';
   el('demandSources').innerHTML = report.sources.map(source => '<li>' +
    link(source.url, source.name) + '<small>' + source.queries_checked + ' of ' + source.queries_total +
    ' searches completed' + (Number.isInteger(source.threads_verified) ? ' · ' + source.threads_verified + ' original threads read' : '') +
    (Number.isInteger(source.threads_found) ? ' of ' + source.threads_found + ' candidate threads' : '') +
    (source.unavailable_reason ? ' · ' + esc(source.unavailable_reason) : '') + '</small></li>').join('');
   const successful = report.sources.filter(source => source.queries_checked > 0).length;
   el('demandStatus').textContent = report.saved ? 'Live sources unavailable. Showing saved evidence.' :
    report.results.length + ' flagged ' + (report.results.length === 1 ? 'idea' : 'ideas') + ' · ' +
    successful + ' of ' + report.sources.length + ' source groups responded.';
   render();
  } catch {
   el('demandStatus').textContent = 'Scan temporarily unavailable. Try again shortly.';
  } finally {
   loading = false;
   scan.disabled = false;
  }
 }

 el('demandCategory').addEventListener('change', render);
 el('demandResults').addEventListener('click', event => {
  const button = event.target.closest('[data-demand]');
  if (!button) return;
  active = button.dataset.demand;
  render();
  [...el('demandResults').querySelectorAll('[data-demand]')]
   .find(item => item.dataset.demand === active)?.focus({preventScroll:true});
  if (matchMedia('(max-width: 760px)').matches) el('demandDetail').scrollIntoView({block:'start'});
 });
 scan.addEventListener('click', () => load(true));
 const open = () => { if (location.hash === '#demandWatch' && !report) load(); };
 window.addEventListener('hashchange', open);
 open();
})();
