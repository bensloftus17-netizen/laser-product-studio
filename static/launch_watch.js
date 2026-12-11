(() => {
 const el = id => document.getElementById(id);
 const scan = el('launchScan');
 if (!scan) return;
 const esc = value => String(value ?? '').replace(/[&<>"']/g, char =>
  ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
 const snapshot = JSON.parse(el('launchSnapshot')?.textContent || '{"results":[],"warnings":[]}');
 let rows = snapshot.results, sources = snapshot.sources || [], active = null, reviewed = new Set(), shortlisted = new Set();
 const checked = new Map();
 const scanKey = 'studio-launch-seen-v1';
 let seen = {};
 try { seen = JSON.parse(localStorage.getItem(scanKey) || '{}') || {}; } catch {}
 const newlySpotted = row => Boolean(row.first_detected) || seen[row.brand]?.[row.id]?.new === true;
 const isGap = row => (row.signals || []).some(signal => signal.kind === 'gap');
 const badges = row => (row.signals || []).map(signal =>
  '<span class="launch-signal-badge" data-kind="' + esc(signal.kind) + '">' + esc(signal.title) + '</span>').join('') +
  (row.bundle ? '<span class="launch-signal-badge" data-kind="gap">Build from Laser parts</span>' : '') +
  (newlySpotted(row) ? '<span class="launch-signal-badge">Newly spotted</span>' : '') +
  (shortlisted.has(row.id) ? '<span class="launch-signal-badge">Shortlisted</span>' : '');

 function recordSuccessfulScan(report) {
  const liveBrands = report.live_brands || [];
  const today = new Intl.DateTimeFormat('en-GB', {
   year:'numeric', month:'short', day:'numeric', timeZone:'Europe/London'
  }).format(new Date());
  const ids = new Set(report.live_ids || []);
  for (const brand of liveBrands) {
   const previous = seen[brand];
   const next = {...previous};
   for (const row of report.results.filter(item => item.brand === brand && ids.has(item.id))) {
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

 function laserPartLink(item, label) {
  const part = String(item.part || '');
  if (!/^\d{3,6}$/.test(part)) return esc(label);
  const productPage = new RegExp(
   '^https://(?:www\\.)?(?:toolconnection\\.co\\.uk/(?:laser/)?products/(?:[^/?#]+/)*' + part +
   '(?:-[^/?#]+)?/?|lasertools\\.co\\.uk/product/' + part + '(?:/[^/?#]+)?/?)$', 'i');
  const url = [item.source, item.product_url].find(value => productPage.test(value || '')) ||
   'https://www.lasertools.co.uk/product/' + part;
  return link(url, label);
 }

 function laserAssessment(row) {
  const related = row.related_laser || [];
  if (related.length || row.comparison) {
   const overlap = related.length
    ? related.map(item => 'Laser ' + item.part + ' — ' + item.relationship).join('. ') + '.'
    : row.comparison.note;
   return {
    label: related.length > 1 ? 'Multiple Laser crossovers' : 'Related Laser product',
    note: overlap + ' ' + (isGap(row)
     ? 'The competitor’s full configuration still needs checking.'
     : 'Check the application and specifications before substituting.')
   };
  }
  const review = checked.get(row.id) || row.catalogue_review;
  if (review?.candidates?.length) return {
   label: 'Possible Laser alternatives',
   note: 'The public catalogue search found related products. Compare their application and specifications using the links below.'
  };
  if (row.indexed_review?.candidates?.length) return {
   label: 'Related catalogue listings',
   note: 'The saved Laser catalogue found products with similar applications. Use the part links below to check the specifications.'
  };
  switch (review?.status) {
   case 'running': return {label:'Checking Laser catalogue', note:'Searching public Laser listings for related products.'};
   case 'checked': return {label:'No alternative found in search', note:'The public Laser catalogue search returned no verified candidates. The range needs further review before calling this a gap.'};
   case 'partial': return {label:'Catalogue check incomplete', note:'Some product pages could not be verified. A Laser alternative may still exist.'};
   case 'unavailable': return {label:'No verified Laser crossover yet', note:'The saved catalogue returned no close candidate and the live check could not finish. Range coverage remains open.'};
   case 'insufficient': return {label:'More product detail needed', note:'The listing title has too little detail to compare. Open the manufacturer listing to check the application and specifications.'};
   default: return {label:'Laser alternative unverified', note:'A confirmed Laser crossover has yet to be linked. Check the public Laser catalogue for this application.'};
  }
 }

 const priorities = {green:'Green · Investigate', amber:'Amber · Validate', red:'Red · Low priority'};
 const priorityRank = Object.keys(priorities);
 function priorityBadge(row) {
  const priority = row.idea?.priority || 'amber';
  return '<span class="launch-priority" data-priority="' + esc(priority) + '">' +
   esc(priorities[priority]) + '</span>';
 }
 function updateFilters() {
  for (const [id, field, label] of [
   ['launchBrand', 'brand', 'All brands'],
   ['launchCategory', 'category', 'All workshop jobs']
  ]) {
   const select = el(id);
   const current = select.value;
   const values = [...new Set(rows.map(row => row[field]).filter(Boolean))].sort();
   select.innerHTML = '<option value="">' + label + '</option>' +
    values.map(value => '<option>' + esc(value) + '</option>').join('');
   select.value = values.includes(current) ? current : '';
  }
 }

 function renderCoverage() {
  const box = el('launchCoverage');
  if (!box) return;
  const names = {live:'Checked live',saved:'Saved listings',curated:'Curated only',
                 unavailable:'Unavailable',not_checked:'Not checked yet'};
  const live = sources.filter(source => source.status === 'live').length;
  const configured = sources.filter(source => source.status !== 'curated').length;
  el('launchCoverageSummary').textContent = live
   ? '· ' + live + ' of ' + configured + ' sources checked live'
   : '· ' + configured + ' configured for live scans';
  const stamp = new Intl.DateTimeFormat('en-GB', {dateStyle:'medium',timeStyle:'short',timeZone:'Europe/London'});
  box.innerHTML = sources.map(source => {
   const when = source.checked_at ? new Date(source.checked_at) : null;
   return '<li><strong>' + esc(source.brand) + '</strong><span>' +
    esc(names[source.status] || 'Not checked') + (source.scan_failed && source.status === 'saved' ? ' · live check failed' : '') +
    '</span><small>' + esc(source.listing_count) + ' shown' +
    (when && !Number.isNaN(when.valueOf()) ? ' · ' + (source.status === 'live' ? 'Checked ' : 'Last saved check ') + esc(stamp.format(when)) : '') +
    '</small>' + link(source.source, 'Official source') + '</li>';
  }).join('');
 }

 const queues = {
  green: {label:'Green ideas', priority:'green', flag:'', status:'open',
   matches: row => row.idea?.priority === 'green' && !reviewed.has(row.id)},
  gap: {label:'Potential gaps', priority:'', flag:'gap', status:'open',
   matches: row => isGap(row) && !reviewed.has(row.id)},
  shortlist: {label:'Shortlist', priority:'', flag:'shortlist', status:'all',
   matches: row => shortlisted.has(row.id)}
 };
 const queue = el('launchQueue');
 queue?.addEventListener('click', event => {
  const button = event.target.closest('[data-queue]');
  if (!button) return;
  if (button.getAttribute('aria-pressed') === 'true') {
   el('launchReset').click();
   return;
  }
  const selected = queues[button.dataset.queue];
  el('launchSearch').value = '';
  el('launchBrand').value = '';
  el('launchCategory').value = '';
  el('launchPriority').value = selected.priority;
  el('launchFlag').value = selected.flag;
  el('launchStatusFilter').value = selected.status;
  render();
 });

 function visibleLaserParts(row) {
  const candidates = [
   ...(row.related_laser || []), row.comparison,
   ...(checked.get(row.id)?.candidates || row.catalogue_review?.candidates || []),
   ...(row.indexed_review?.candidates || [])
  ];
  return [...new Set(candidates.map(candidate => candidate?.part).filter(Boolean))].slice(0, 3);
 }

 function render() {
  const brand = el('launchBrand').value;
  const category = el('launchCategory').value;
  const priority = el('launchPriority').value;
  const status = el('launchStatusFilter').value;
  const flag = el('launchFlag').value;
  const query = el('launchSearch').value.trim().toLowerCase();
  const visible = rows.filter(row => (!query || [row.title, row.model, row.brand, row.description, row.category, row.comparison?.part,
    ...(row.variants || []).map(item => item.title),
    ...[...(row.related_laser || []), ...(row.indexed_review?.candidates || []), ...(row.catalogue_review?.candidates || [])].flatMap(item => [item.part, item.title])].join(' ').toLowerCase().includes(query)) &&
   (!brand || row.brand === brand) && (!category || row.category === category) && (!priority || (row.idea?.priority || 'amber') === priority) &&
   (status === 'all' || reviewed.has(row.id) === (status === 'reviewed')) &&
   (!flag || (flag === 'shortlist' ? shortlisted.has(row.id) : flag === 'new' ? newlySpotted(row) :
     (row.signals || []).some(signal => flag === 'flagged' || signal.kind === flag))))
   .sort((a, b) => priorityRank.indexOf(a.idea?.priority || 'amber') -
    priorityRank.indexOf(b.idea?.priority || 'amber') || Number(isGap(b)) - Number(isGap(a)) ||
    Number(newlySpotted(b)) - Number(newlySpotted(a)));
  for (const button of queue?.querySelectorAll('[data-queue]') || []) {
   const view = queues[button.dataset.queue];
   button.textContent = view.label + ' (' + rows.filter(view.matches).length + ')';
   button.setAttribute('aria-pressed', String(!query && !brand && !category &&
    priority === view.priority && flag === view.flag && status === view.status));
  }
  el('launchGapSummary').textContent = 'Showing ' + visible.length + ' of ' + rows.length + ' listings';
  el('launchReset').hidden = !query && !brand && !category && !priority && !flag && status === 'all';
  if (!visible.some(row => row.id === active)) {
   active = visible[0]?.id;
   el('launchGrid').classList.remove('show-launch-detail');
  }
  el('launchResults').innerHTML = visible.map(row => {
   const parts = visibleLaserParts(row);
   return '<button type="button" class="secondary launch-row" data-launch="' + esc(row.id) +
   '" aria-pressed="' + (row.id === active) + '"><span class="launch-thumb">' +
   (String(row.image_url || '').startsWith('https://')
    ? '<img src="' + esc(row.image_url) + '" alt="" loading="lazy" decoding="async"><small hidden>Photo unavailable</small>'
    : '<small>Photo unavailable</small>') +
   '</span><span class="launch-row-copy"><small>' + esc(row.brand + (row.model ? ' · ' + row.model : '') + (row.variants?.length > 1 ? ' · ' + row.variants.length + ' variants' : '')) +
   '</small><strong>' + esc(row.title) + '</strong><span class="launch-badges">' + priorityBadge(row) + badges(row) +
   '</span><small class="launch-alternative-label">' + esc(row.category || '') +
   (row.date ? ' · ' + esc(row.date) : '') + '</small>' +
   (parts.length ? '<small class="launch-part-line">Laser ' + esc(parts.join(' · ')) + '</small>' : '') +
   '</span></button>';
  }).join('') ||
   '<p>No listings in this view.</p>';
  const row = visible.find(entry => entry.id === active);
  const compare = row?.comparison;
  const assessment = row && laserAssessment(row);
  const related = row?.related_laser || [];
  const review = row && (checked.get(row.id) || row.catalogue_review);
  const searchResults = !review || review.status === 'running' ||
   (review.status === 'unavailable' && (related.length || compare)) ? '' :
   '<div class="launch-signal"><h4>Public catalogue check</h4>' +
   (review.candidates?.length ? '<ul>' + review.candidates.map(candidate =>
    '<li>' + laserPartLink(candidate, 'Laser ' + candidate.part + ' · ' + candidate.title) +
    '<small>Shared product terms · ' + esc(candidate.shared_terms.join(', ')) +
    (candidate.price ? '<br>Listed Laser RRP · ' + esc(candidate.price) : '') +
    '</small></li>').join('') + '</ul>' : '') +
   (review.status === 'partial' ? '<p>Some candidate pages could not be verified.</p>' : '') +
   (!review.candidates?.length && (related.length || compare)
    ? '<p>No additional candidates were verified in this search.</p>' : '') +
   (review.message ? '<p>' + esc(review.message) + '</p>' : '') +
   link(review.search_url, 'Open public catalogue search') + '</div>';
  const liveParts = new Set((review?.candidates || []).map(candidate => candidate.part));
  const indexed = (row?.indexed_review?.candidates || []).filter(candidate => !liveParts.has(candidate.part));
  const indexedLinks = indexed.length ? '<section class="launch-crossovers"><h4>Related Laser catalogue listings</h4><ul>' +
   indexed.map(candidate => '<li>' + laserPartLink(candidate, 'Laser ' + candidate.part) +
    '<strong>' + esc(candidate.title) + '</strong><span>' +
    (candidate.component ? 'Kit component · ' + esc(candidate.component) + '<br>' : '') +
    'Compare specifications · ' + esc(candidate.shared_terms.join(', ')) + '</span></li>').join('') +
   '</ul></section>' : '';
  const productPhoto = !row ? '' : (String(row.image_url || '').startsWith('https://') ?
   '<img src="' + esc(row.image_url) + '" alt="' + esc(row.title) + '" decoding="async"><small hidden>Photo unavailable</small>' :
   '<small>Photo unavailable</small>');
  const bundle = row?.bundle ? '<section class="launch-desk-bundle"><h4>Build a similar kit</h4>' +
   '<div class="launch-kit-comparison"><figure class="launch-kit-card launch-kit-competitor">' +
   '<div class="launch-product-photo">' + productPhoto + '</div><figcaption><strong>Competitor kit</strong><span>' +
   esc([row.brand, row.model].filter(Boolean).join(' · ')) + '</span></figcaption></figure>' +
   '<div class="launch-kit-parts" aria-label="Suggested Laser components">' + row.bundle.parts.map(item =>
    '<figure class="launch-kit-card"><div class="launch-kit-image">' +
    '<img data-laser-packshot="true" src="/api/photo/' + encodeURIComponent(item.part) + '" alt="" loading="lazy">' +
    '<small hidden>Photo unavailable</small></div><figcaption>' + laserPartLink(item, 'Laser ' + item.part) +
    '<strong>' + esc(item.title) + '</strong><span>' + esc(item.relationship || ('Component · ' + item.component)) +
    '</span></figcaption></figure>').join('') + '</div></div><p class="launch-kit-note"><strong>Check before bundling</strong> ' +
   esc(row.bundle.check) + '</p></section>' : '';
  const laserLinks = related.length && !row?.bundle ? '<section class="launch-crossovers"><h4>Laser crossovers <span>' +
   related.length + '</span></h4><ul>' + related.map(item =>
    '<li>' + laserPartLink(item, 'Laser ' + item.part) +
    (item.title ? '<strong>' + esc(item.title) + '</strong>' : '') +
    '<span>' + esc(item.relationship) + '</span></li>').join('') + '</ul></section>' : '';
  const spotted = row && seen[row.brand]?.[row.id];
  const evidence = (row?.signals || []).map(signal =>
   '<section class="launch-signal" data-kind="' + esc(signal.kind) + '"><h4>' +
   esc(signal.title) + '</h4><p>' + esc(signal.reason) + '</p><p><strong>Review action</strong> ' +
   esc(signal.next_step) + '</p><details><summary>Comparison sources</summary><div>' +
   signal.sources.map(source => link(source.url, source.label)).join(' ') + '</div></details></section>').join('');
  el('launchDetail').innerHTML = !row ? '' :
   '<article><button type="button" class="secondary launch-back" id="launchBack">← Back to launches</button>' +
   '<header class="launch-product' + (row.bundle ? ' launch-product-bundle' : '') + '">' +
   (row.bundle ? '' : '<div class="launch-product-photo">' + productPhoto + '</div>') +
   '<div><small class="launch-product-model">' + esc(row.brand + (row.model ? ' · ' + row.model : '') + (row.variants?.length > 1 ? ' · ' + row.variants.length + ' variants' : '')) +
   '</small><h3 tabindex="-1" id="launchSelectedTitle">' + esc(row.title) + '</h3><div class="launch-badges">' +
   priorityBadge(row) + (row.category ? '<span class="launch-signal-badge">' + esc(row.category) + '</span>' : '') +
   '</div></div></header>' + bundle +
   (row.bundle ? '' : (laserLinks || indexedLinks || '<section class="launch-alternative"><h4>Laser catalogue</h4><p>' +
    esc(assessment.note) + '</p>' +
    (compare ? laserPartLink(compare, 'Laser ' + compare.part + ' · ' + compare.title) : '') + '</section>')) +
   '<details class="launch-desk-evidence"><summary>Rating and source evidence</summary><p>' + esc(row.evidence) + '</p>' +
   (row.variants?.length > 1 ? '<details><summary>View ' + row.variants.length + ' official variants</summary><ul>' +
    row.variants.map(variant => '<li>' + link(variant.url, variant.title) + '</li>').join('') + '</ul></details>' : '') +
   (row.first_detected ? '<p>First found by the scheduled scan on ' + esc(row.first_detected) + '</p>' :
    spotted ? '<p>First spotted in this browser on ' + esc(spotted.date) + '</p>' : '') +
   '<div class="launch-source-links">' + link(row.product_url, 'Product listing') +
   link(row.source, 'Launch evidence') + '</div>' +
   (row.idea ? '<p><strong>Why this rating</strong> ' + esc(row.idea.rationale) + '</p>' +
    (row.idea.next_step && !row.bundle ? '<p><strong>Next step</strong> ' + esc(row.idea.next_step) + '</p>' : '') : '') +
   (row.description && row.description !== row.title ? '<p>' + esc(row.description) + '</p>' : '') +
   evidence + '</details>' +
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
  if (event.target.dataset.laserPackshot) {
   event.target.hidden = true;
   const fallback = event.target.nextElementSibling;
   if (fallback) fallback.hidden = false;
   return;
  }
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
  const row = rows.find(entry => entry.id === active);
  if (row && !row.comparison && !row.related_laser?.length && !row.catalogue_review && !checked.has(active)) {
   checkLaser(active);
  } else {
   render();
  }
  if (matchMedia('(max-width: 760px)').matches) {
   el('launchGrid').classList.add('show-launch-detail');
   el('launchSelectedTitle')?.focus({preventScroll:true});
   el('launchDetail').scrollIntoView({block:'start'});
  } else [...el('launchResults').querySelectorAll('[data-launch]')]
   .find(button => button.dataset.launch === active)?.focus({preventScroll:true});
 });
 el('launchDetail').addEventListener('click', async event => {
  const action = event.target.id;
  if (action === 'launchBack') {
   el('launchGrid').classList.remove('show-launch-detail');
   [...el('launchResults').querySelectorAll('[data-launch]')]
    .find(button => button.dataset.launch === active)?.focus();
   return;
  }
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
   checkLaser(active);
  }
 });
 async function checkLaser(id) {
  if (checked.get(id)?.status === 'running') return;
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
 el('launchReset').addEventListener('click', () => {
  el('launchSearch').value = '';
  el('launchBrand').value = '';
  el('launchCategory').value = '';
  el('launchPriority').value = '';
  el('launchFlag').value = '';
  el('launchStatusFilter').value = 'all';
  render();
 });
 el('launchSearch').addEventListener('input', render);
 ['launchBrand', 'launchCategory', 'launchPriority', 'launchStatusFilter', 'launchFlag'].forEach(id => el(id).addEventListener('change', render));
 updateFilters();
 renderCoverage();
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
   sources = report.sources || sources;
   updateFilters();
   renderCoverage();
   el('launchStatus').textContent = rows.length + ' source-linked listings. ' + report.warnings.join(' ');
   render();
  } catch {
   sources = sources.map(source => source.status === 'curated' ? source : {
    ...source, status: source.listing_count ? 'saved' : 'unavailable', scan_failed:true
   });
   renderCoverage();
   el('launchStatus').textContent = 'Live scan unavailable. The previously loaded listings are still shown.';
  } finally { scan.disabled = false; }
 });
})();
