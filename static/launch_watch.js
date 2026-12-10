(() => {
 const el = id => document.getElementById(id);
 const scan = el('launchScan');
 if (!scan) return;
 const esc = value => String(value ?? '').replace(/[&<>"']/g, char =>
  ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
 const snapshot = JSON.parse(el('launchSnapshot')?.textContent || '{"results":[],"warnings":[]}');
 let rows = snapshot.results, active = null, reviewed = new Set(), shortlisted = new Set();
 const checked = new Map();
 const scanKey = 'studio-launch-seen-v1';
 let seen = {};
 try { seen = JSON.parse(localStorage.getItem(scanKey) || '{}') || {}; } catch {}
 const newlySpotted = row => seen[row.brand]?.[row.id]?.new === true;
 const isGap = row => (row.signals || []).some(signal => signal.kind === 'gap');
 const badges = row => (row.signals || []).map(signal =>
  '<span class="launch-signal-badge" data-kind="' + esc(signal.kind) + '">' + esc(signal.title) + '</span>').join('') +
  (newlySpotted(row) ? '<span class="launch-signal-badge">Newly spotted</span>' : '') +
  (shortlisted.has(row.id) ? '<span class="launch-signal-badge">Shortlisted</span>' : '');

 function recordSuccessfulScan(report) {
  const liveBrands = report.live_brands || [];
  const today = new Intl.DateTimeFormat('en-GB', {
   year:'numeric', month:'short', day:'numeric', timeZone:'Europe/London'
  }).format(new Date());
  for (const brand of liveBrands) {
   const previous = seen[brand];
   const next = {...previous};
   for (const row of report.results.filter(item => item.brand === brand)) {
    if (Object.hasOwn(next, row.id)) continue;
    next[row.id] = {date:today, new:Boolean(previous)};
   }
   seen[brand] = next;
  }
  try { localStorage.setItem(scanKey, JSON.stringify(seen)); } catch {}
 }
 try {
  reviewed = new Set(JSON.parse(localStorage.getItem('studio-launch-reviewed') || '[]'));
  shortlisted = new Set(JSON.parse(localStorage.getItem('studio-launch-shortlist') || '[]'));
 } catch {}
 const link = (url, label) => String(url || '').startsWith('https://')
  ? '<a href="' + esc(url) + '" target="_blank" rel="noopener noreferrer">' + esc(label) + ' ↗</a>'
  : '';

 function render() {
  const brand = el('launchBrand').value;
  const status = el('launchStatusFilter').value;
  const flag = el('launchFlag').value;
  const query = el('launchSearch').value.trim().toLowerCase();
  const visible = rows.filter(row => (!query || [row.title, row.model, row.brand,
    ...(row.related_laser || []).flatMap(item => [item.part, item.title])].join(' ').toLowerCase().includes(query)) &&
   (!brand || row.brand === brand) &&
   (status === 'all' || reviewed.has(row.id) === (status === 'reviewed')) &&
   (!flag || (flag === 'shortlist' ? shortlisted.has(row.id) : flag === 'new' ? newlySpotted(row) :
     (row.signals || []).some(signal => flag === 'flagged' || signal.kind === flag))))
   .sort((a, b) => Number(isGap(b)) - Number(isGap(a)) ||
    Number(newlySpotted(b)) - Number(newlySpotted(a)));
  const gaps = rows.filter(row => isGap(row) && !reviewed.has(row.id)).length;
  el('launchGapSummary').textContent = gaps + ' potential range ' +
   (gaps === 1 ? 'gap' : 'gaps') + ' awaiting review · Showing ' + visible.length + ' of ' + rows.length + ' listings';
  el('launchReset').hidden = !query && !brand && !flag && status === 'all';
  if (!visible.some(row => row.id === active)) active = visible[0]?.id;
  el('launchResults').innerHTML = visible.map(row =>
   '<button type="button" class="secondary launch-row" data-launch="' + esc(row.id) +
   '" aria-pressed="' + (row.id === active) + '"><span class="launch-thumb">' +
   (String(row.image_url || '').startsWith('https://')
    ? '<img src="' + esc(row.image_url) + '" alt="" loading="lazy" decoding="async"><small hidden>Photo unavailable</small>'
    : '<small>Photo unavailable</small>') +
   '</span><span class="launch-row-copy"><small>' + esc(row.brand + ' · ' + row.model) +
   '</small><strong>' + esc(row.title) + '</strong><small>' +
   esc(row.date || 'Launch date not published') + '</small><span class="launch-badges">' + badges(row) + '</span></span></button>').join('') ||
   '<p>No listings in this view.</p>';
  const row = visible.find(entry => entry.id === active);
  const compare = row?.comparison;
  const related = row?.related_laser || [];
  const review = row && checked.get(row.id);
  const searchResults = !review ? '' : review.status === 'running'
   ? '<p role="status">Checking Laser’s public catalogue…</p>'
   : '<div class="launch-signal"><h4>Public catalogue check</h4>' +
     (review.candidates?.length ? '<ul>' + review.candidates.map(candidate =>
      '<li>' + link(candidate.source, 'Laser ' + candidate.part + ' · ' + candidate.title) +
      '<small>Shared product terms · ' + esc(candidate.shared_terms.join(', ')) +
      (candidate.price ? '<br>Listed Laser RRP · ' + esc(candidate.price) : '') +
      '</small></li>').join('') +
      '</ul><p>Check the published application and kit contents before treating a suggestion as equivalent.</p>'
      : '<p>' + esc(review.status === 'checked'
       ? 'No related product passed this search. A range gap still needs verification.'
       : review.message || 'The live catalogue check is unavailable for this listing.') + '</p>') +
      (review.status === 'partial' ? '<p>Some candidate pages could not be verified.</p>' : '') +
      link(review.search_url, 'Open public catalogue search') + '</div>';
  const laserLinks = related.length ? '<section class="launch-crossovers"><h4>Laser crossovers <span>' +
   related.length + '</span></h4><ul>' + related.map(item =>
    '<li>' + link(item.source, 'Laser ' + item.part) +
    (item.title ? '<strong>' + esc(item.title) + '</strong>' : '') +
    '<span>' + esc(item.relationship) + '</span></li>').join('') + '</ul></section>' : '';
  const spotted = row && seen[row.brand]?.[row.id];
  const evidence = (row?.signals || []).map(signal =>
   '<section class="launch-signal" data-kind="' + esc(signal.kind) + '"><h4>' +
   esc(signal.title) + '</h4><p>' + esc(signal.reason) + '</p><p><strong>Review action</strong> ' +
   esc(signal.next_step) + '</p><details><summary>Comparison sources</summary><div>' +
   signal.sources.map(source => link(source.url, source.label)).join(' ') + '</div></details></section>').join('');
  el('launchDetail').innerHTML = !row ? '' :
   '<article><header class="launch-product"><div class="launch-product-photo">' +
   (String(row.image_url || '').startsWith('https://') ?
    '<img src="' + esc(row.image_url) + '" alt="' + esc(row.title) + '" decoding="async"><small hidden>Photo unavailable</small>' :
    '<small>Photo unavailable</small>') +
   '</div><div><small class="launch-product-model">' + esc(row.brand + ' · ' + row.model) +
   '</small><h3>' + esc(row.title) + '</h3><p>' + esc(row.evidence) + '</p>' +
   (spotted ? '<p>First spotted in this browser on ' + esc(spotted.date) + '</p>' : '') +
   '<div class="launch-source-links">' + link(row.product_url, 'Product listing') +
   link(row.source, 'Launch evidence') + '</div></div></header>' +
   evidence + laserLinks + (!related.length && compare ? '<h4>Related Laser product · ' + esc(compare.part) + '</h4><p>' +
    link(compare.source, compare.title) + '</p><p>' + esc(compare.note) + '</p>'
    : (evidence || related.length ? '' : '<p>Comparison pending review.</p>')) +
   searchResults + '<div class="launch-review-actions">' +
   '<button type="button" class="secondary" id="launchLaserCheck"' +
   (review?.status === 'running' ? ' disabled' : '') + '>Check Laser catalogue</button>' +
   '<button type="button" class="secondary" id="launchShortlist">' +
   (shortlisted.has(row.id) ? 'Remove from shortlist' : 'Shortlist') + '</button>' +
   '<button type="button" class="secondary" id="launchReview">' +
   (reviewed.has(row.id) ? 'Move back to review' : 'Mark reviewed') + '</button></div></article>';
 }
 function showPhotoFallback(event) {
  const thumb = event.target.closest('.launch-thumb, .launch-product-photo');
  if (!thumb || event.target.tagName !== 'IMG') return;
  event.target.hidden = true;
  thumb.querySelector('small').hidden = false;
 }
 el('launchResults').addEventListener('error', showPhotoFallback, true);
 el('launchDetail').addEventListener('error', showPhotoFallback, true);
 el('launchResults').addEventListener('click', event => {
  const item = event.target.closest('[data-launch]');
  if (!item) return;
  active = item.dataset.launch;
  render();
  if (matchMedia('(max-width: 760px)').matches) el('launchDetail').scrollIntoView({block:'start'});
  else [...el('launchResults').querySelectorAll('[data-launch]')]
   .find(button => button.dataset.launch === active)?.focus({preventScroll:true});
 });
 el('launchDetail').addEventListener('click', async event => {
  const action = event.target.id;
  if (!active) return;
  if (action === 'launchReview' || action === 'launchShortlist') {
   const isReview = action === 'launchReview';
   const collection = isReview ? reviewed : shortlisted;
   if (collection.has(active)) collection.delete(active);
   else collection.add(active);
   try { localStorage.setItem(isReview ? 'studio-launch-reviewed' : 'studio-launch-shortlist',
                              JSON.stringify([...collection])); } catch {}
   render();
  } else if (action === 'launchLaserCheck') {
   const id = active;
   checked.set(id, {status:'running'});
   render();
   try {
    const response = await fetch('/api/launch-watch/laser-candidates?' + new URLSearchParams({id}),
                                 {cache:'no-store', credentials:'same-origin'});
    const data = await response.json();
    checked.set(id, response.ok ? data : {status:'unavailable', message:data.error});
   } catch {
    checked.set(id, {status:'unavailable'});
   }
   render();
  }
 });
 el('launchReset').addEventListener('click', () => {
  el('launchSearch').value = '';
  el('launchBrand').value = '';
  el('launchFlag').value = '';
  el('launchStatusFilter').value = 'all';
  render();
 });
 el('launchSearch').addEventListener('input', render);
 ['launchBrand', 'launchStatusFilter', 'launchFlag'].forEach(id => el(id).addEventListener('change', render));
 render();
 el('launchStatus').textContent = snapshot.warnings.join(' ');
 scan.addEventListener('click', async () => {
  scan.disabled = true;
  el('launchStatus').textContent = 'Checking public manufacturer sources…';
  try {
   const response = await fetch('/api/launch-watch', {cache:'no-store', credentials:'same-origin'});
   if (!response.ok) throw new Error('Launch scan HTTP ' + response.status);
   const report = await response.json();
   if (!Array.isArray(report.results) || !Array.isArray(report.warnings)) {
    throw new Error('Unexpected launch scan response');
   }
   recordSuccessfulScan(report);
   rows = report.results;
   el('launchStatus').textContent = rows.length + ' source-linked listings. ' + report.warnings.join(' ');
   render();
  } catch {
   el('launchStatus').textContent = 'Live scan unavailable. The previously loaded listings are still shown.';
  } finally { scan.disabled = false; }
 });
})();
