(() => {
 const el = id => document.getElementById(id);
 const scan = el('launchScan');
 if (!scan) return;
 const esc = value => String(value ?? '').replace(/[&<>"']/g, char =>
  ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
 const snapshot = JSON.parse(el('launchSnapshot')?.textContent || '{"results":[],"warnings":[]}');
 let rows = snapshot.results, active = null, reviewed = new Set();
 try {
  reviewed = new Set(JSON.parse(localStorage.getItem('studio-launch-reviewed') || '[]'));
 } catch {}
 const link = (url, label) => String(url || '').startsWith('https://')
  ? '<a href="' + esc(url) + '" target="_blank" rel="noopener noreferrer">' + esc(label) + ' ↗</a>'
  : '';

 function render() {
  const brand = el('launchBrand').value;
  const status = el('launchStatusFilter').value;
  const visible = rows.filter(row => (!brand || row.brand === brand) &&
   (status === 'all' || reviewed.has(row.id) === (status === 'reviewed')));
  if (!visible.some(row => row.id === active)) active = visible[0]?.id;
  el('launchResults').innerHTML = visible.map(row =>
   '<button type="button" class="secondary launch-row" data-launch="' + esc(row.id) +
   '" aria-pressed="' + (row.id === active) + '"><span class="launch-thumb">' +
   (String(row.image_url || '').startsWith('https://')
    ? '<img src="' + esc(row.image_url) + '" alt="" loading="lazy" decoding="async"><small hidden>Photo unavailable</small>'
    : '<small>Photo unavailable</small>') +
   '</span><span class="launch-row-copy"><small>' + esc(row.brand + ' · ' + row.model) +
   '</small><strong>' + esc(row.title) + '</strong><small>' +
   esc(row.date || 'Launch date not published') + '</small></span></button>').join('') ||
   '<p>No listings in this view.</p>';
  const row = visible.find(entry => entry.id === active);
  const compare = row?.comparison;
  el('launchDetail').innerHTML = !row ? '' :
   '<article><h3>' + esc(row.title) + '</h3><p>' + esc(row.evidence) + '</p>' +
   (String(row.image_url || '').startsWith('https://') ?
    '<img src="' + esc(row.image_url) + '" alt="' + esc(row.title) + '" loading="lazy">' : '') +
   '<p>' + link(row.source, 'Launch evidence') + ' ' + link(row.product_url, 'Product listing') + '</p>' +
   (compare ? '<h4>Related Laser product · ' + esc(compare.part) + '</h4><p>' +
    link(compare.source, compare.title) + '</p><p>' + esc(compare.note) + '</p>'
    : '<p>No verified Laser comparison has been added.</p>') +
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
 ['launchBrand', 'launchStatusFilter'].forEach(id => el(id).addEventListener('change', render));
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
   rows = report.results;
   el('launchStatus').textContent = rows.length + ' source-linked listings. ' + report.warnings.join(' ');
   render();
  } catch {
   el('launchStatus').textContent = 'Live scan unavailable. The previously loaded listings are still shown.';
  } finally { scan.disabled = false; }
 });
})();
