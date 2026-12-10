(() => {
 const el = id => document.getElementById(id);
 const scan = el('launchScan');
 if (!scan) return;
 const esc = value => String(value ?? '').replace(/[&<>"']/g, char =>
  ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
 const snapshot = JSON.parse(el('launchSnapshot')?.textContent || '{"results":[],"warnings":[]}');
 let rows = snapshot.results, active = null, reviewed = new Set();
 const scanKey = 'studio-launch-seen-v1';
 let seen = {};
 try { seen = JSON.parse(localStorage.getItem(scanKey) || '{}') || {}; } catch {}
 const newlySpotted = row => seen[row.brand]?.[row.id]?.new === true;
 const isGap = row => (row.signals || []).some(signal => signal.kind === 'gap');
 const badges = row => (row.signals || []).map(signal =>
  '<span class="launch-signal-badge" data-kind="' + esc(signal.kind) + '">' + esc(signal.title) + '</span>').join('') +
  (newlySpotted(row) ? '<span class="launch-signal-badge">Newly spotted</span>' : '');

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
 } catch {}
 const link = (url, label) => String(url || '').startsWith('https://')
  ? '<a href="' + esc(url) + '" target="_blank" rel="noopener noreferrer">' + esc(label) + ' ↗</a>'
  : '';

 function render() {
  const brand = el('launchBrand').value;
  const status = el('launchStatusFilter').value;
  const flag = el('launchFlag').value;
  const visible = rows.filter(row => (!brand || row.brand === brand) &&
   (status === 'all' || reviewed.has(row.id) === (status === 'reviewed')) &&
   (!flag || (flag === 'new' ? newlySpotted(row) :
     (row.signals || []).some(signal => flag === 'flagged' || signal.kind === flag))))
   .sort((a, b) => Number(isGap(b)) - Number(isGap(a)) ||
    Number(newlySpotted(b)) - Number(newlySpotted(a)));
  const gaps = rows.filter(row => isGap(row) && !reviewed.has(row.id)).length;
  el('launchGapSummary').textContent = gaps + ' potential range ' +
   (gaps === 1 ? 'gap' : 'gaps') + ' awaiting review';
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
  const laserLinks = related.length ? '<h4>Related Laser parts</h4><ul>' + related.map(item =>
   '<li>' + link(item.source, 'Laser ' + item.part) + ' <small>' +
   esc(item.relationship) + '</small></li>').join('') + '</ul>' : '';
  const spotted = row && seen[row.brand]?.[row.id];
  const evidence = (row?.signals || []).map(signal =>
   '<section class="launch-signal" data-kind="' + esc(signal.kind) + '"><h4>' +
   esc(signal.title) + '</h4><p>' + esc(signal.reason) + '</p><p><strong>Review action</strong> ' +
   esc(signal.next_step) + '</p><p>' + signal.sources.map(source =>
    link(source.url, source.label)).join(' ') + '</p></section>').join('');
  el('launchDetail').innerHTML = !row ? '' :
   '<article><h3>' + esc(row.title) + '</h3><p>' + esc(row.evidence) + '</p>' +
   (spotted ? '<p>First spotted in this browser on ' + esc(spotted.date) + '</p>' : '') +
   (String(row.image_url || '').startsWith('https://') ?
    '<img src="' + esc(row.image_url) + '" alt="' + esc(row.title) + '" loading="lazy">' : '') +
   '<p>' + link(row.source, 'Launch evidence') + ' ' + link(row.product_url, 'Product listing') + '</p>' +
   evidence + laserLinks + (!related.length && compare ? '<h4>Related Laser product · ' + esc(compare.part) + '</h4><p>' +
    link(compare.source, compare.title) + '</p><p>' + esc(compare.note) + '</p>'
    : (evidence || related.length ? '' : '<p>Comparison pending review.</p>')) +
   '<button type="button" class="secondary" id="launchReview">' +
   (reviewed.has(row.id) ? 'Move back to review' : 'Mark reviewed') + '</button></article>';
 }
 el('launchResults').addEventListener('error', event => {
  const thumb = event.target.closest('.launch-thumb');
  if (!thumb || event.target.tagName !== 'IMG') return;
  event.target.hidden = true;
  thumb.querySelector('small').hidden = false;
 }, true);
 el('launchResults').addEventListener('click', event => {
  const item = event.target.closest('[data-launch]');
  if (item) { active = item.dataset.launch; render(); }
 });
 el('launchDetail').addEventListener('click', event => {
  if (event.target.id !== 'launchReview' || !active) return;
  if (reviewed.has(active)) reviewed.delete(active);
  else reviewed.add(active);
  try { localStorage.setItem('studio-launch-reviewed', JSON.stringify([...reviewed])); } catch {}
  render();
 });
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
