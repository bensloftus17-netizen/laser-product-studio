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
  const detail = el('demandDetail');
  if (!row) {
   detail.innerHTML = '';
   return;
  }
  const reason = row.reason || row.evidence.find(post => post.shortfall_excerpt)?.shortfall_excerpt;
  const networks = [...new Set(row.evidence.map(post => (post.source || 'Public discussion').split(' · ')[0]))];
  const historical = row.evidence.every(post => post.reported_on);
  detail.innerHTML = '<article><small>' + esc(row.category) + ' · ' +
   esc(row.strength) + ' · ' + esc(networks.join(', ')) + (historical ? ' · Historical reports' : '') + '</small>' +
   '<section class="launch-alternative"><h4>What people are asking for</h4><h3>' +
   esc(row.request || row.title) + '</h3></section>' +
   '<section class="launch-alternative"><h4>Why they need it</h4><p>' +
   esc(reason || 'The posts don’t give a separate reason. Check the discussions for context.') +
   '</p></section><p><small>We haven’t checked whether a suitable tool is already available.</small></p>' +
   '<details><summary style="cursor:pointer"><strong>View ' + row.evidence.length +
   ' original discussions</strong></summary><ul class="demand-evidence">' + row.evidence.map(post =>
   '<li><p><strong>' + esc(post.evidence_type || 'Tool requested') + '</strong> ' +
   esc(post.request_excerpt) + '</p>' +
   (post.shortfall_excerpt ? '<p><strong>What went wrong</strong> ' + esc(post.shortfall_excerpt) + '</p>' : '') +
   '<small>' + esc(post.source) + (post.posted_on ? ' · ' + esc(post.posted_on) : '') + (post.reported_on ? ' · Historical report · ' + esc(post.reported_on) : '') +
   '</small>' + link(post.url, post.title) + '</li>').join('') + '</ul></details></article>';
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
    (Number.isInteger(source.posts_read) ? ' · ' + source.posts_read + ' public posts read' : '') +
    (source.links ? ' · ' + source.links.length + ' indexed links for review' : '') +
    (source.unavailable_reason ? ' · ' + esc(source.unavailable_reason) : '') + '</small></li>').join('');
   let review = el('demandSocialReview');
   if (!review) {
    review = document.createElement('div');
    review.id = 'demandSocialReview';
    el('demandStatus').insertAdjacentElement('afterend', review);
   }
   const links = report.sources.flatMap(source => source.links || [])
    .filter(item => /^https:\/\//i.test(item.url));
   const social = report.sources.filter(source => Number.isInteger(source.posts_read));
   const available = social.filter(source => source.queries_checked > 0);
   review.innerHTML = '<p><small>Ideas need two separate discussions from different authors. ' +
    'A public search link alone doesn’t count.</small></p>' +
    (social.length ? '<details><summary style="cursor:pointer">Social searches · ' +
     available.length + ' of ' + social.length + ' feeds responded</summary><ul>' +
     social.map(source => '<li><strong>' + esc(source.name) + '</strong> · ' +
      (source.queries_checked ? source.posts_read + ' posts read' : 'Unavailable') +
      (source.unavailable_reason ? ' · ' + esc(source.unavailable_reason) : '') + '</li>').join('') + '</ul></details>' : '') +
    (links.length ? '<details><summary style="cursor:pointer">Unverified social links (' +
     links.length + ')</summary><ul>' + links.map((item, i) => '<li>' +
     link(item.url, item.source + ' · post ' + (i + 1)) + '</li>').join('') + '</ul></details>' : '');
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
