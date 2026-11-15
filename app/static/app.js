/* MineGuard AI — the interface. Plain JavaScript, no libraries, works offline. */
'use strict';

const API = '/api/v1';
const C = window.CONTENT;
const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

// ── Icons (simple line drawings) ─────────────────────────────────────────────
const ICON = {
  dashboard: '<path d="M3 13h8V3H3zM13 21h8V11h-8zM3 21h8v-6H3zM13 3v6h8V3z"/>',
  alerts: '<path d="M12 3 2 20h20L12 3z"/><path d="M12 10v4M12 17h.01"/>',
  headcount: '<circle cx="9" cy="8" r="3"/><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6"/><path d="M16 4a3 3 0 0 1 0 6M21 20c0-2.6-1.7-4.9-4-5.7"/>',
  cameras: '<rect x="2" y="6" width="14" height="12" rx="2"/><path d="m16 10 6-3v10l-6-3z"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M2 12h3M19 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1"/>',
  telegram: '<path d="M21 4 3 11l6 2 2 6 3-4 5 4z"/><path d="m9 13 8-6"/>',
  features: '<path d="M12 2 15 8.5 22 9.3l-5 4.9 1.2 7L12 18l-6.2 3.2L7 14.2 2 9.3l7-.8z"/>',
  usecases: '<path d="M3 21h18M5 21V8l7-5 7 5v13M9 21v-6h6v6"/>',
  setup: '<path d="M4 19.5V5a2 2 0 0 1 2-2h14v18H6a2 2 0 0 1-2-1.5zM4 19.5A2 2 0 0 1 6 18h14"/>',
  about: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5h.01"/>',
  helmet: '<path d="M4 16a8 8 0 0 1 16 0"/><path d="M2 16h20v3H2zM12 4v5"/>',
  vest: '<path d="M8 3 5 6v15h5v-7h4v7h5V6l-3-3-4 4z"/><path d="M5 12h14"/>',
  truck: '<path d="M2 16V8h11v8M13 11h5l3 3v2h-8"/><circle cx="6" cy="17" r="2"/><circle cx="17" cy="17" r="2"/>',
  down: '<circle cx="5" cy="15" r="2"/><path d="M7 16h11l3-2M9 16l3-4h4"/><path d="M2 20h20"/>',
  fire: '<path d="M12 22c4 0 7-3 7-7 0-4-3-6-4-10-2 2-3 4-3 6-1-1-2-2-2-4-3 2-5 5-5 8 0 4 3 7 7 7z"/>',
  count: '<path d="M3 12h18" stroke-dasharray="3 3"/><circle cx="8" cy="7" r="2"/><path d="M8 9v5M16 15v4"/><circle cx="16" cy="13" r="2"/>',
  sound: '<path d="M4 9v6h4l5 4V5L8 9z"/><path d="M16 9a4 4 0 0 1 0 6M19 6a8 8 0 0 1 0 12"/>',
  log: '<path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 13h7M9 17h7"/>',
  camera: '<rect x="2" y="6" width="14" height="12" rx="2"/><path d="m16 10 6-3v10l-6-3z"/>',
};
const icon = (name) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${ICON[name] || ''}</svg>`;

// ── Pages and the sidebar ────────────────────────────────────────────────────
const PAGES = [
  ['dashboard', 'Dashboard', 'Monitor'], ['alerts', 'Alerts'], ['headcount', 'Head count'],
  ['cameras', 'Cameras', 'Set up'], ['settings', 'Settings'], ['telegram', 'Telegram setup'],
  ['features', 'Features', 'Learn'], ['usecases', 'Use cases'], ['setup', 'Setup guide'], ['about', 'About the project'],
];
$('#nav').innerHTML = PAGES.map(([id, label, group]) =>
  (group ? `<div class="group">${group}</div>` : '') + `<a href="#${id}" data-link="${id}">${icon(id)}<span>${label}</span></a>`).join('');
$('#menu-toggle').addEventListener('click', () => $('#sidebar').classList.toggle('open'));

const KIND = {
  'NO-Hardhat': ['No helmet', 'bad'], 'NO-Safety Vest': ['No jacket', 'bad'], 'NEAR-Machine': ['Near machine', 'warn'],
  'MAN-Down': ['Man down', 'bad'], 'FIRE': ['Fire', 'bad'], 'SMOKE': ['Smoke', 'warn'],
};
const kindBadge = (t) => { const [label, tone] = KIND[t] || [t, 'info']; return `<span class="badge ${tone}">${esc(label)}</span>`; };
// Alert times come from the database in UTC without a zone mark; show them in local time
const fmtTime = (iso) => new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : iso + 'Z')
  .toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit' });

const state = { settings: null, cameras: [], dashCamera: null, ws: null, alertPage: 1, inside: null, lastCounts: null };

async function get(path) {
  const r = await fetch(API + path);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Something went wrong. Try again.');
  return data;
}
async function send(method, path, body) {
  const r = await fetch(API + path, { method, headers: { 'content-type': 'application/json' }, body: body ? JSON.stringify(body) : undefined });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Something went wrong. Try again.');
  return data;
}

function show(page) {
  if (!PAGES.some(([id]) => id === page)) page = 'dashboard';
  document.querySelectorAll('[data-page]').forEach((s) => { s.hidden = s.dataset.page !== page; });
  document.querySelectorAll('[data-link]').forEach((a) => a.classList.toggle('active', a.dataset.link === page));
  $('#sidebar').classList.remove('open');
  window.scrollTo(0, 0);
  if (page !== 'dashboard') closeStream();
  const loaders = { dashboard: loadDashboard, alerts: loadAlerts, headcount: loadHeadcount, cameras: loadCameras,
    settings: loadSettings, features: renderFeatures, about: renderAbout };
  (loaders[page] || (() => {}))();
}
window.addEventListener('hashchange', () => show(location.hash.slice(1)));

// ── Settings shared by several pages ─────────────────────────────────────────
async function refreshSettings() { state.settings = await get('/settings'); return state.settings; }
function fill(text) {
  const s = state.settings?.settings || {}, f = state.settings?.fixed || {};
  const map = {
    persist: s.VIOLATION_PERSIST_SECONDS, cooldown: s.ALERT_COOLDOWN_SECONDS, near: f.NEAR_MACHINE_PERSIST_SECONDS,
    down: f.MAN_DOWN_PERSIST_SECONDS, fire: f.FIRE_PERSIST_SECONDS, every: f.FIRE_EVERY_N_FRAMES,
    margin: f.NEAR_MACHINE_MARGIN != null ? `${Math.round(f.NEAR_MACHINE_MARGIN * 100)}%` : null, siren: f.SIREN_SECONDS, voice: f.VOICE_NAME,
  };
  return text.replace(/\{(\w+)\}/g, (m, k) => (map[k] ?? m));
}

// ── Dashboard ────────────────────────────────────────────────────────────────
const STATS = [
  ['person_count', 'People in view', ''], ['non_compliant_count', 'Without helmet', 'bad'],
  ['no_vest_count', 'Without jacket', 'bad'], ['near_machine_count', 'Near a machine', 'bad'],
  ['man_down_count', 'Man down', 'bad'], ['inside', 'Inside now', 'info'],
];
function renderStats() {
  const counts = state.lastCounts || {};
  $('#dash-stats').innerHTML = STATS.map(([key, label, tone]) => {
    const v = key === 'inside' ? state.inside : counts[key];
    return `<div class="stat ${v ? tone : ''}"><span class="label">${label}</span><span class="num">${v ?? '—'}</span></div>`;
  }).join('');
}
async function loadDashboard() {
  renderStats();
  const [cams] = await Promise.all([get('/cameras').catch(() => []), refreshSettings().catch(() => null)]);
  state.cameras = cams;
  const running = cams.filter((c) => c.is_running);
  const sel = $('#dash-camera');
  sel.innerHTML = running.length ? running.map((c) => `<option value="${c.id}">${esc(c.name)}</option>`).join('') : '<option>No camera running</option>';
  sel.disabled = !running.length;
  $('#dash-photo').disabled = !running.length;
  if (running.length) {
    if (!running.some((c) => c.id === state.dashCamera)) state.dashCamera = running[0].id;
    sel.value = String(state.dashCamera);
    openStream(state.dashCamera);
  } else {
    state.lastCounts = null; closeStream();
  }
  renderChecks(); loadDashAlerts(); loadInside(); loadDashCounts();
}
$('#dash-camera').addEventListener('change', (e) => { state.dashCamera = Number(e.target.value); openStream(state.dashCamera); });
// Take photo: a 3 second countdown, then the newest full-size picture is saved on this computer
$('#dash-photo').addEventListener('click', async () => {
  if (state.dashCamera == null) return;
  const btn = $('#dash-photo'), box = $('#dash-count');
  btn.disabled = true; box.hidden = false;
  for (const n of [3, 2, 1]) { box.textContent = n; await new Promise((r) => setTimeout(r, 1000)); }
  box.hidden = true;
  try {
    const r = await send('POST', `/cameras/${state.dashCamera}/snapshot`);
    state.photos = (state.photos || 0) + 1;
    $('#modal-img').src = `${r.detected_url}?t=${Date.now()}`;
    $('#modal-cap').textContent = `Photo ${state.photos} saved. Close this and press Take photo again for another.`;
  } catch (err) {
    $('#modal-img').removeAttribute('src');
    $('#modal-cap').textContent = err.message;
  }
  $('#modal').hidden = false; btn.disabled = false;
});
function openStream(id) {
  $('#dash-stream').src = `${API}/stream/${id}?t=${Date.now()}`;
  $('#dash-stream').hidden = false; $('#dash-empty').hidden = true;
  if (state.ws) state.ws.close();
  const ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}${API}/ws/${id}`);
  ws.onmessage = (e) => { try { const d = JSON.parse(e.data); if (!d.ping) { state.lastCounts = d; renderStats(); } } catch { /* ignore */ } };
  state.ws = ws;
}
function closeStream() {
  if (state.ws) { state.ws.close(); state.ws = null; }
  const img = $('#dash-stream'); img.removeAttribute('src'); img.hidden = true; $('#dash-empty').hidden = false;
}
function renderChecks() {
  const v = state.settings; if (!v) return;
  const s = v.settings;
  const items = [['Helmet', true], ['Jacket', s.REQUIRE_VEST], ['Near machine', s.NEAR_MACHINE_ENABLED], ['Man down', s.MAN_DOWN_ENABLED],
    ['Fire and smoke', s.FIRE_ENABLED], ['Siren', s.SIREN_ENABLED], ['Hindi voice', s.VOICE_ENABLED], ['Telegram', v.telegram_token_set && !!s.TELEGRAM_CHAT_ID]];
  $('#dash-checks').innerHTML = items.map(([n, on]) => `<span class="chip ${on ? 'ok' : ''}">${n}${on ? '' : ' · off'}</span>`).join('');
}
const cameraName = (id) => (state.cameras.find((c) => c.id === id) || {}).name || `Camera ${id}`;
const alertCaption = (v) => `${(KIND[v.violation_type] || [v.violation_type])[0]} · ${cameraName(v.camera_id)}${v.track_id != null ? ` · worker #${v.track_id}` : ''} · ${fmtTime(v.timestamp)}`;
async function loadDashAlerts() {
  const data = await get('/violations?page_size=8').catch(() => ({ items: [] }));
  $('#dash-alerts').innerHTML = data.items.length ? data.items.map((v) => `
    <li class="alert-item" data-photo="${esc(v.frame_url || '')}" data-cap="${esc(alertCaption(v))}">
      ${v.frame_url ? `<img src="${esc(v.frame_url)}" alt="" loading="lazy">` : '<span class="thumb"></span>'}
      <div><b>${kindBadge(v.violation_type)}</b><span>${fmtTime(v.timestamp)} · ${esc(cameraName(v.camera_id))}${v.track_id != null ? ` · #${v.track_id}` : ''}</span></div>
    </li>`).join('') : '<li class="muted">No alerts yet.</li>';
}
async function loadInside() {
  try { const h = await get('/headcount'); state.inside = h.inside; renderStats(); } catch { /* ignore */ }
}
async function loadHealth() {
  try {
    const h = await get('/health');
    $('#health').className = 'chip ok';
    $('#health').textContent = `Online · ${h.cameras_active} camera${h.cameras_active === 1 ? '' : 's'} running`;
  } catch { $('#health').className = 'chip bad'; $('#health').textContent = 'Not connected'; }
}

// ── Alerts page ──────────────────────────────────────────────────────────────
$('#alert-filter').innerHTML = '<option value="">All alerts</option>' + Object.entries(KIND).map(([k, [label]]) => `<option value="${k}">${label}</option>`).join('');
$('#alert-filter').addEventListener('change', () => { state.alertPage = 1; loadAlerts(); });
$('#alert-prev').addEventListener('click', () => { if (state.alertPage > 1) { state.alertPage--; loadAlerts(); } });
$('#alert-next').addEventListener('click', () => { state.alertPage++; loadAlerts(); });
async function loadAlerts() {
  if (!state.cameras.length) state.cameras = await get('/cameras').catch(() => []);
  const kind = $('#alert-filter').value;
  const q = `?page=${state.alertPage}&page_size=25${kind ? `&violation_type=${encodeURIComponent(kind)}` : ''}`;
  $('#alert-export').href = `${API}/violations/export${kind ? `?violation_type=${encodeURIComponent(kind)}` : ''}`;
  const data = await get('/violations' + q).catch(() => ({ items: [], total: 0 }));
  $('#alert-rows').innerHTML = data.items.length ? data.items.map((v) => `
    <tr data-photo="${esc(v.frame_url || '')}" data-cap="${esc(alertCaption(v))}" style="cursor:pointer">
      <td>${v.frame_url ? `<img class="thumb" src="${esc(v.frame_url)}" alt="" loading="lazy">` : ''}</td>
      <td>${fmtTime(v.timestamp)}</td><td>${esc(cameraName(v.camera_id))}</td>
      <td>${v.track_id != null ? '#' + v.track_id : '—'}</td><td>${kindBadge(v.violation_type)}</td>
      <td>${Math.round(v.confidence * 100)}%</td></tr>`).join('') : '<tr><td colspan="6" class="muted">No alerts yet.</td></tr>';
  const pages = Math.max(1, Math.ceil(data.total / 25));
  $('#alert-total').textContent = `${data.total} alert${data.total === 1 ? '' : 's'} · page ${state.alertPage} of ${pages}`;
  $('#alert-prev').disabled = state.alertPage <= 1; $('#alert-next').disabled = state.alertPage >= pages;
}

// Photo viewer for any alert on the page
document.addEventListener('click', (e) => {
  const el = e.target.closest('[data-photo]');
  if (el && el.dataset.photo) { $('#modal-img').src = el.dataset.photo; $('#modal-cap').textContent = el.dataset.cap; $('#modal').hidden = false; }
});
$('#modal-close').addEventListener('click', () => { $('#modal').hidden = true; });
$('#modal').addEventListener('click', (e) => { if (e.target.id === 'modal') $('#modal').hidden = true; });
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') $('#modal').hidden = true; });

// ── Head count ───────────────────────────────────────────────────────────────
async function loadHeadcount() {
  try { const h = await get('/headcount'); $('#hc-inside').textContent = h.inside; $('#hc-in').textContent = h.in; $('#hc-out').textContent = h.out; }
  catch { /* keep dashes */ }
  $('#hc-help').innerHTML = `<h2>How the count works</h2>
    <p>A yellow line is drawn across the entry camera's picture. A person whose feet stay on the other side of the line for three frames in a row is counted once: in or out. Standing on the line does not count again. "Inside now" is today's in minus out, and never goes below zero.</p>
    <p>The count is a camera estimate: people walking very close together can hide each other. It supports the lamp room register; it does not replace it.</p>
    <p>To set the line for a camera, see <a href="#setup">Setup guide, step 5</a>.</p>`;
}

// ── Cameras ──────────────────────────────────────────────────────────────────
const CAM_HELP = {
  webcam: ['Camera number', '0', "0 is the laptop's own camera. A USB camera is usually 1."],
  rtsp: ['Camera address', 'rtsp://admin:password@192.168.1.64:554/Streaming/Channels/101', 'Ask the CCTV installer for the RTSP address, user and password.'],
  file: ['Video file path', '/Users/you/Movies/gate.mp4', 'The full path of a video on this computer. It plays in a loop.'],
};
$('#cam-type').addEventListener('change', (e) => {
  const [label, example, hint] = CAM_HELP[e.target.value];
  $('#cam-uri-label').textContent = label; $('#cam-uri').value = e.target.value === 'webcam' ? '0' : '';
  $('#cam-uri').placeholder = example; $('#cam-hint').textContent = hint;
});
async function loadCameras() {
  state.cameras = await get('/cameras').catch(() => []);
  const typeName = { webcam: 'Laptop or USB camera', rtsp: 'CCTV camera', file: 'Video file' };
  $('#cam-list').innerHTML = state.cameras.length ? state.cameras.map((c) => `
    <li><div><b>${esc(c.name)}</b> <span class="chip ${c.is_running ? 'ok' : ''}">${c.is_running ? 'Running' : 'Stopped'}</span>
      <small>${typeName[c.source_type] || esc(c.source_type)} · ${esc(c.source_type === 'rtsp' ? c.source_uri.replace(/\/\/[^@/]*@/, '//•••@') : c.source_uri)}</small></div>
      <button class="btn ${c.is_running ? 'danger' : 'primary'}" data-cam="${c.id}" data-action="${c.is_running ? 'stop' : 'start'}">${c.is_running ? 'Stop' : 'Start'}</button></li>`).join('')
    : '<li class="muted">No cameras yet. Add one on the right.</li>';
}
$('#cam-list').addEventListener('click', async (e) => {
  const b = e.target.closest('[data-cam]'); if (!b) return;
  const action = b.dataset.action;
  b.disabled = true; b.textContent = action === 'start' ? 'Starting…' : 'Stopping…';
  try { await send('POST', `/cameras/${b.dataset.cam}/${action}`); $('#cam-msg').className = 'form-msg'; $('#cam-msg').textContent = ''; }
  catch (err) { $('#cam-msg').className = 'form-msg bad'; $('#cam-msg').textContent = `The camera did not ${action}: ${err.message} Check that it is connected and that camera access is allowed.`; }
  loadCameras();
});
$('#cam-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  try {
    await send('POST', '/cameras', { name: $('#cam-name').value.trim(), source_type: $('#cam-type').value, source_uri: $('#cam-uri').value.trim() });
    $('#cam-msg').className = 'form-msg ok'; $('#cam-msg').textContent = 'Camera added. Press Start to turn it on.';
    $('#cam-name').value = ''; loadCameras();
  } catch (err) { $('#cam-msg').className = 'form-msg bad'; $('#cam-msg').textContent = err.message; }
});

// ── Settings ─────────────────────────────────────────────────────────────────
const TOGGLES = [
  ['REQUIRE_VEST', 'Jacket check', 'Alarm when a worker has no reflective jacket.'],
  ['NEAR_MACHINE_ENABLED', 'Near a machine', 'Alarm when a worker stands within reach of a machine.'],
  ['MAN_DOWN_ENABLED', 'Man down', 'Alarm when a worker lies flat on the ground.'],
  ['FIRE_ENABLED', 'Fire and smoke', 'Alarm when the camera sees fire or smoke.'],
  ['SIREN_ENABLED', 'Siren', 'Play a siren on this computer for every alarm.'],
  ['VOICE_ENABLED', 'Hindi voice', 'Speak a Hindi sentence after the siren.'],
];
async function loadSettings() {
  let v;
  try { v = await refreshSettings(); } catch (err) { $('#set-msg').className = 'form-msg bad'; $('#set-msg').textContent = err.message; return; }
  const s = v.settings;
  $('#set-toggles').innerHTML = TOGGLES.map(([key, label, help]) => `
    <div class="toggle"><span><b>${label}</b><small>${help}</small></span>
      <label class="switch"><input type="checkbox" data-key="${key}" ${s[key] ? 'checked' : ''} aria-label="${label}"><i></i></label></div>`).join('');
  $('#set-persist').value = s.VIOLATION_PERSIST_SECONDS; $('#set-cooldown').value = s.ALERT_COOLDOWN_SECONDS;
  $('#set-token').value = ''; $('#set-chat').value = s.TELEGRAM_CHAT_ID || '';
  $('#set-token-hint').textContent = v.telegram_token_set ? `Token saved (ends in ${v.telegram_token_hint}). Leave the box empty to keep it.` : 'No token yet';
}
async function saveSettings() {
  const body = {
    VIOLATION_PERSIST_SECONDS: Number($('#set-persist').value), ALERT_COOLDOWN_SECONDS: Number($('#set-cooldown').value),
    TELEGRAM_CHAT_ID: $('#set-chat').value.trim(), TELEGRAM_BOT_TOKEN: $('#set-token').value.trim(),
  };
  document.querySelectorAll('#set-toggles input[data-key]').forEach((i) => { body[i.dataset.key] = i.checked; });
  try {
    await send('PUT', '/settings', body); await loadSettings();
    $('#set-msg').className = 'form-msg ok'; $('#set-msg').textContent = 'Saved. The new settings are working now.'; return true;
  } catch (err) { $('#set-msg').className = 'form-msg bad'; $('#set-msg').textContent = err.message; return false; }
}
$('#set-save').addEventListener('click', saveSettings);
$('#tg-find').addEventListener('click', async () => {
  $('#tg-msg').className = 'form-msg'; $('#tg-msg').textContent = 'Asking Telegram…'; $('#tg-chats').innerHTML = '';
  if ($('#set-token').value.trim() && !(await saveSettings())) { $('#tg-msg').textContent = ''; return; }
  try {
    const { chats } = await get('/telegram/chats');
    $('#tg-msg').textContent = 'Choose your group:';
    $('#tg-chats').innerHTML = chats.map((c) => `<li><span><b>${esc(c.title || 'Group')}</b> <small class="muted">${esc(c.id)}</small></span><button class="btn" type="button" data-chat="${esc(c.id)}">Use this group</button></li>`).join('');
  } catch (err) { $('#tg-msg').className = 'form-msg bad'; $('#tg-msg').textContent = err.message; }
});
$('#tg-chats').addEventListener('click', (e) => {
  const b = e.target.closest('[data-chat]'); if (!b) return;
  $('#set-chat').value = b.dataset.chat;
  $('#tg-msg').className = 'form-msg ok'; $('#tg-msg').textContent = 'Group chosen. Press Save settings, then Send test message.';
});
$('#tg-test').addEventListener('click', async () => {
  $('#tg-msg').className = 'form-msg'; $('#tg-msg').textContent = 'Sending…';
  try { const r = await send('POST', '/telegram/test'); $('#tg-msg').className = 'form-msg ok'; $('#tg-msg').textContent = r.message; }
  catch (err) { $('#tg-msg').className = 'form-msg bad'; $('#tg-msg').textContent = err.message; }
});

// ── Guides and explanations ──────────────────────────────────────────────────
$('#tg-steps').innerHTML = C.telegramSteps.map((s) => `<li><div><h3>${s.title}</h3><p>${s.body}</p>${s.phone ? `<div class="phone">${s.phone}</div>` : ''}</div></li>`).join('');
$('#tg-tips').innerHTML = `<h2>Good to know</h2><ul>${C.telegramTips.map((t) => `<li>${esc(t)}</li>`).join('')}</ul>`;
$('#usecases').innerHTML = C.useCases.map((u) => `<article class="card usecase"><div class="where">${esc(u.where)}</div><h3>${esc(u.title)}</h3>
  <p><b>The problem.</b> ${esc(u.problem)}</p><p><b>How MineGuard helps.</b> ${esc(u.helps)}</p>
  <div class="uses">${u.uses.map((x) => `<span class="chip">${esc(x)}</span>`).join('')}</div></article>`).join('');
$('#setup').innerHTML = C.setup.map((s) => `<div class="card prose"><h2>${s.title}</h2><ul>${s.items.map((i) => `<li>${i}</li>`).join('')}</ul></div>`).join('');

async function renderFeatures() {
  if (!state.settings) await refreshSettings().catch(() => null);
  $('#features').innerHTML = C.features.map((f) => `<article class="card feature">
    <div class="top"><span class="icon">${icon(f.icon)}</span><h3>${esc(f.title)}</h3></div>
    <p>${esc(fill(f.what))}</p>
    <dl class="facts"><dt>Alarm when</dt><dd>${esc(fill(f.when))}</dd><dt>How</dt><dd>${esc(fill(f.how))}</dd><dt>On or off</dt><dd>${esc(f.switch)}</dd>
    ${f.telegram !== '—' ? `<dt>Telegram</dt><dd>${esc(f.telegram)}</dd>` : ''}</dl>
    ${f.says !== '—' ? `<div class="say">🔊 ${esc(f.says)}</div>` : ''}</article>`).join('');
}

async function renderAbout() {
  const a = C.about;
  let info = null; try { info = await get('/about'); } catch { /* offline */ }
  const ev = info?.fire_eval;
  const pct = (x) => `${(x * 100).toFixed(1)}%`;
  const fireRow = ev
    ? `Measured on the D-Fire test split (${ev.images ?? 'all'} photos it never saw): precision ${pct(ev.precision)}, recall ${pct(ev.recall)}, mAP50 ${pct(ev.mAP50)}.`
    : (info?.fire_model_present ? 'Model present; its measurement is not saved yet.' : 'Training in progress; fire checking turns on when the model file is in place.');
  $('#about').innerHTML = `
    <div class="about-hero">
      <h1>MineGuard AI</h1>
      <p>Smart Safety Monitoring for Mines. A camera system that checks helmets and jackets, warns about people near machines, counts people at the entry, and raises the alarm for a collapse, fire or smoke, with a Hindi voice and Telegram photos.</p>
      <div class="people"><div>Mini project by<b>Naman Jaiswal</b></div><div>Guided by<b>Prof. Dr. Falguni Sarkar</b></div></div>
      <div class="stripe"></div>
    </div>
    <h2 class="section-title">The problem</h2><div class="card"><p style="margin:0">${esc(a.problem)}</p></div>
    <h2 class="section-title">Objectives</h2><div class="card"><ul class="list-check">${a.objectives.map((o) => `<li>${esc(o)}</li>`).join('')}</ul></div>
    <h2 class="section-title">How it works</h2><div class="card">${archSvg()}</div>
    <h2 class="section-title">What this project adds</h2><div class="card"><ul class="list-check">${a.contributions.map((o) => `<li>${esc(o)}</li>`).join('')}</ul></div>
    <h2 class="section-title">Models and tools used</h2>
    <div class="card"><table class="kv">${a.reused.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${esc(v)}</td></tr>`).join('')}
      <tr><td>Fire model accuracy</td><td>${esc(fireRow)}</td></tr>
      ${info ? `<tr><td>Running on</td><td>Python ${esc(info.versions.python)} · Ultralytics ${esc(info.versions.ultralytics)} · PyTorch ${esc(info.versions.torch)} · FastAPI ${esc(info.versions.fastapi)}</td></tr>` : ''}</table></div>
    <h2 class="section-title">Limitations</h2><div class="card prose" style="margin:0"><ul>${a.limitations.map((o) => `<li>${esc(o)}</li>`).join('')}</ul></div>
    <h2 class="section-title">Future work</h2><div class="card prose" style="margin:0"><ul>${a.future.map((o) => `<li>${esc(o)}</li>`).join('')}</ul></div>
    <h2 class="section-title">Licences</h2><div class="card"><p style="margin:0" class="muted">Original code: Construction-PPE-Detection, MIT. Ultralytics library and models: AGPL-3.0, so the source must be shared if the software is given to others. D-Fire dataset: CC0 (some images keep their providers' terms).</p></div>`;
}
function archSvg() {
  const box = (x, y, w, t, s, hi) => `<rect x="${x}" y="${y}" width="${w}" height="56" rx="10" class="${hi ? 'hi' : ''}"/><text x="${x + 12}" y="${y + 24}">${t}</text><text x="${x + 12}" y="${y + 42}" class="small">${s}</text>`;
  const arrow = (x1, y1, x2, y2) => `<path d="M${x1} ${y1} L${x2} ${y2}"/>`;
  return `<svg class="arch" viewBox="0 0 900 230" role="img" aria-label="Camera, AI models and the fire model feed the rule engine, which sends the siren and voice, the Telegram photo and the saved alert">
    ${box(6, 87, 168, 'Camera', 'laptop, USB, CCTV, video')}
    ${box(200, 30, 200, 'AI models', 'people, PPE, machines, pose')}
    ${box(200, 144, 200, 'Fire model', 'trained by us, every 5th frame', true)}
    ${box(440, 87, 200, 'Rule engine', 'timer per worker + quiet time', true)}
    ${box(680, 10, 210, 'Siren + Hindi voice', 'this computer', true)}
    ${box(680, 87, 210, 'Telegram photo', 'supervisors’ group', true)}
    ${box(680, 164, 210, 'Saved alert + dashboard', 'photo, time, CSV')}
    ${arrow(174, 108, 200, 58)}${arrow(174, 122, 200, 172)}${arrow(400, 58, 440, 108)}${arrow(400, 172, 440, 122)}
    ${arrow(640, 108, 680, 38)}${arrow(640, 115, 680, 115)}${arrow(640, 122, 680, 192)}
  </svg>`;
}

// ── Start ────────────────────────────────────────────────────────────────────
loadHealth(); setInterval(loadHealth, 10000);
// Counters also come from /metrics, so they show even when the live socket is blocked
async function loadDashCounts() {
  if (state.dashCamera == null) return;
  try { const m = await get('/metrics'); const c = (m.cameras || {})[String(state.dashCamera)]; if (c && Object.keys(c).length) { state.lastCounts = c; renderStats(); } } catch { /* ignore */ }
}
setInterval(() => { if (!$('[data-page="dashboard"]').hidden) { loadDashAlerts(); loadInside(); loadDashCounts(); } }, 5000);
setInterval(() => { if (!$('[data-page="alerts"]').hidden) loadAlerts(); }, 10000);
setInterval(() => { if (!$('[data-page="headcount"]').hidden) loadHeadcount(); }, 5000);
show(location.hash.slice(1) || 'dashboard');
