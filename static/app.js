// =====================================================================
//  Agent HQ — interfeys logikasi
// =====================================================================
import { createScene } from './scene.js';

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const md = (s) => (window.marked ? marked.parse(s || '') : `<pre>${esc(s || '')}</pre>`);
const K = (d, a) => `${d}:${a}`;
const ago = (ts) => { const s = Date.now() / 1000 - ts; return s < 60 ? 'hozir' : s < 3600 ? `${Math.floor(s / 60)} daq oldin` : s < 86400 ? `${Math.floor(s / 3600)} soat oldin` : `${Math.floor(s / 86400)} kun oldin`; };
const initials = (n) => n.split(/\s+/).map((w) => w[0]).join('').slice(0, 2).toUpperCase();

const S = {
  cfg: null, view: 'office', focus: null, viewing: {}, current: {},
  status: {}, outputs: {}, times: {}, running: new Set(), drafts: {}, paths: {},
  brain: { notes: [], sel: null, q: '' }, history: [],
};
let scene;

// ------------------------------------------------------------------ boot
(async function boot() {
  S.cfg = await (await fetch('/api/config')).json();
  scene = createScene($('stage'), S.cfg);
  scene.onPick((p) => { if (p === 'brain') setView('brain'); else if (p) focus(p); else if (S.focus) focus(null); });
  scene.setBrainCount(S.cfg.brain.notes);
  const m = $('model'); m.textContent = S.cfg.demo ? 'DEMO' : S.cfg.model; m.classList.toggle('demo', S.cfg.demo);
  document.querySelectorAll('.tabs button').forEach((b) => (b.onclick = () => setView(b.dataset.v)));
  $('ask').addEventListener('keydown', (e) => { if (e.key === 'Enter') { S.brain.q = e.target.value; setView('brain'); loadBrain(); } });
  window.addEventListener('keydown', (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); $('ask').focus(); }
    if (e.key === 'Escape' && !e.target.closest('textarea,input')) { if ($('modal').style.display === 'flex') closeModal(); else if (S.view === 'brain') setView('office'); else focus(null); }
  });
  updateCounts(); renderLeft(); loadHistory();
})();

// ------------------------------------------------------------------ view
function setView(v) {
  S.view = v;
  document.querySelectorAll('.tabs button').forEach((b) => b.classList.toggle('on', b.dataset.v === v));
  document.body.classList.toggle('show-right', v === 'brain' || (!!S.focus && S.focus !== 'lounge') || S.running.size > 0);
  if (v === 'brain') { loadBrain(); scene.pulseBrain(); } else renderRight(true);
}
function focus(id) {
  S.focus = id; scene.focusRoom(id);
  if (S.view === 'brain' && id) setView('office');
  renderLeft(); renderRight();
}
function dep(id) { return S.cfg.departments[id]; }

function updateCounts() {
  const total = Object.values(S.cfg.departments).reduce((s, d) => s + d.agents.length, 0);
  const working = Object.values(S.status).filter((s) => s === 'working').length;
  $('pillTxt').textContent = `${total} agents · ${working} running`;
  $('tabCnt').textContent = S.cfg.brain.notes;
}

// ------------------------------------------------------------------ chap panel
function renderLeft() {
  const body = $('leftBody'), comp = $('composer');
  if (S.focus === 'lounge') {
    comp.innerHTML = ''; delete comp.dataset.dept;
    const idle = Object.entries(S.cfg.departments).reduce((n, [k, d]) => n + d.agents.filter((a) => !['working', 'queued'].includes(S.status[K(k, a.id)])).length, 0);
    body.innerHTML = `<div class="thead" style="--c:#e86fb3"><span class="ic"></span><div><h2>Lounge</h2><p>Dam olish xonasi</p></div><span class="sp"></span><button class="x" id="closeRoom">✕</button></div>
      <div class="tiles"><div class="tile"><span>Stol tennisi</span><b>🏓 2</b></div><div class="tile"><span>PlayStation</span><b>🎮 2</b></div><div class="tile"><span>Bo'sh agentlar</span><b>${idle}</b></div></div>
      <p class="empty" style="margin-top:16px">Agentlar ish orasida shu yerda dam oladi: stol tennisi, PlayStation 5, avtomatdan ichimlik va yumshoq bean-bag'lar.</p>`;
    $('closeRoom').onclick = () => focus(null);
    return;
  }
  if (!S.focus) {
    comp.innerHTML = ''; delete comp.dataset.dept;
    const cards = S.cfg.order.map((id) => {
      const d = dep(id), on = S.running.has(id), runs = S.cfg.stats.by_dept?.[id] || 0;
      return `<div class="teamcard" data-id="${id}" style="--c:${d.color}"><i>${d.short}</i><div><b>${esc(d.name)}</b><span>${d.agents.length} agents · ${runs} ish bajarilgan</span></div><span class="st ${on ? 'on' : ''}">${on ? '● running' : 'idle'}</span></div>`;
    }).join('');
    const hist = S.history.slice(0, 8).map((h) => `<div class="hist" data-d="${h.dept}" data-r="${h.run_id}"><span class="tag" style="background:${dep(h.dept)?.color || '#888'}">${dep(h.dept)?.short || h.dept}</span>${h.run_id}</div>`).join('') || '<div class="empty">Hali ishlar yo\'q</div>';
    body.innerHTML = `<div class="eyebrow"><span class="dot"></span>The whole office · live</div>
      <div style="margin-top:12px">${cards}<div class="teamcard" data-id="lounge" style="--c:#e86fb3"><i>🎮</i><div><b>Lounge</b><span>stol tennisi · PlayStation</span></div><span class="st">chill</span></div></div>
      <div class="eyebrow sec">So'nggi ishlar</div>${hist}`;
    body.querySelectorAll('.teamcard').forEach((c) => (c.onclick = () => focus(c.dataset.id)));
    body.querySelectorAll('.hist').forEach((c) => (c.onclick = () => openReport(c.dataset.d, c.dataset.r)));
    return;
  }
  const id = S.focus, d = dep(id), st = S.cfg.stats;
  const runs = st.by_dept?.[id] || 0, secs = st.secs_by_dept?.[id] || 0;
  const busy = d.agents.filter((a) => S.status[K(id, a.id)] === 'working').length;
  const done = d.agents.filter((a) => S.status[K(id, a.id)] === 'done').length;
  const avg = runs ? (secs / runs < 90 ? `${Math.round(secs / runs)}s` : `${Math.round(secs / runs / 60)}m`) : '—';
  const spark = (seed, col) => { let p = ''; for (let i = 0; i <= 10; i++) p += `${i * 9},${14 - (Math.sin(i * 0.9 + seed) * 5 + Math.cos(i * 1.7 + seed) * 3 + 7)} `; return `<svg viewBox="0 0 90 16" preserveAspectRatio="none"><polyline points="${p}" fill="none" stroke="${col}" stroke-width="1.6"/></svg>`; };
  const steps = d.agents.map((a, i) => {
    const s = S.status[K(id, a.id)] || 'idle', t = S.times[K(id, a.id)];
    const lbl = { working: 'working', done: t ? `done · ${t}s` : 'done', error: 'xato', queued: 'navbatda', idle: 'idle' }[s];
    return `<div class="step ${S.viewing[id] === a.id ? 'sel' : ''}" data-a="${a.id}"><span class="av" style="background:${d.color}">${initials(a.name)}</span>
      <div class="n"><b>${esc(a.name)}${i === 0 ? '<span class="lead">LEAD</span>' : ''}</b><small>${esc(a.role)}${a.tool ? ' · tool' : ''}</small></div><span class="badge ${s}">${lbl}</span></div>`;
  }).join('');
  body.innerHTML = `<div class="thead" style="--c:${d.color}"><span class="ic"></span><div><h2>${esc(d.name)}</h2><p>${d.agents.length} agents · lead: ${esc(d.agents[0].name)}</p></div><span class="sp"></span><button class="x" id="closeRoom" title="Orqaga (Esc)">✕</button></div>
    <div class="tiles"><div class="tile"><span>Bajarilgan ishlar</span><b>${runs}</b>${spark(1, d.color)}</div>
    <div class="tile"><span>Running</span><b>${busy}</b>${spark(3, '#57d39b')}</div>
    <div class="tile"><span>O'rtacha vaqt</span><b>${avg}</b>${spark(5, '#55c8ff')}</div></div>
    <div class="eyebrow sec">Pipeline · ${done}/${d.agents.length}</div><div>${steps}</div>`;
  $('closeRoom').onclick = () => focus(null);
  body.querySelectorAll('.step').forEach((s) => (s.onclick = () => { S.viewing[id] = s.dataset.a; renderLeft(); renderRight(); }));

  // composer (qayta chizilganda yozilgan matn yo'qolmasin)
  if (comp.dataset.dept !== id) {
    comp.dataset.dept = id;
    comp.innerHTML = `<textarea id="task" rows="3" placeholder="${esc(d.input_hint)}"></textarea>
      ${d.path_input ? '<input class="f" id="path" placeholder="Fayl yoki papka yo\'li (ixtiyoriy), masalan ~/data/sales.csv">' : ''}
      ${d.note ? `<div class="note">${esc(d.note)}</div>` : ''}
      <button class="run" id="runBtn" style="--c:${d.color}">▶ Run ${esc(d.name)}</button>`;
    const ta = $('task'); ta.value = S.drafts[id] || ''; ta.oninput = () => (S.drafts[id] = ta.value);
    if ($('path')) { $('path').value = S.paths[id] || ''; $('path').oninput = (e) => (S.paths[id] = e.target.value); }
    ta.addEventListener('keydown', (e) => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) start(id); });
    $('runBtn').onclick = () => start(id);
  }
  const rb = $('runBtn'); rb.disabled = S.running.has(id); rb.textContent = S.running.has(id) ? '● Ishlayapti…' : `▶ Run ${d.name}`;
}

// ------------------------------------------------------------------ o'ng panel
let raf = 0;
function renderRight(force) {
  document.body.classList.toggle('show-right', !!((S.focus && S.focus !== 'lounge') || S.view === 'brain' || S.running.size));
  if (S.view === 'brain') return;
  if (raf && !force) return;
  raf = requestAnimationFrame(() => {
    raf = 0;
    const id = (S.focus !== 'lounge' && S.focus) || [...S.running][0];
    const out = $('out');
    if (!id) { $('rTitle').innerHTML = 'Live output'; return; }
    const d = dep(id), aid = S.viewing[id] || S.current[id];
    const a = d.agents.find((x) => x.id === aid);
    $('rTitle').innerHTML = `<span class="dot" style="background:${d.color};box-shadow:0 0 8px ${d.color}"></span>${esc(d.name)} · ${a ? esc(a.name) : 'output'}<span class="sp"></span>${S.lastRun?.[id] ? `<button class="linkbtn" id="rep">TO'LIQ HISOBOT ↗</button>` : ''}`;
    if ($('rep')) $('rep').onclick = () => openReport(id, S.lastRun[id]);
    const txt = aid ? S.outputs[K(id, aid)] : '';
    const atBottom = out.scrollHeight - out.scrollTop - out.clientHeight < 40;
    out.innerHTML = txt ? md(txt) : `<div class="empty">${aid ? 'Bu agent hali ishlamagan.' : `<b>${esc(d.name)}</b> jamoasiga vazifa bering — chapdagi maydonga yozing.`}</div>`;
    if (aid && S.status[K(id, aid)] === 'working') (out.lastElementChild || out).classList.add('caret');
    if (atBottom || force) out.scrollTop = out.scrollHeight;
  });
}

// ------------------------------------------------------------------ Brain
async function loadBrain() {
  const j = await (await fetch('/api/brain?q=' + encodeURIComponent(S.brain.q || ''))).json();
  S.brain.notes = j.notes; S.cfg.brain = j.stats; updateCounts(); scene.setBrainCount(j.stats.notes);
  renderBrain();
}
function renderBrain() {
  if (S.view !== 'brain') return;
  const b = S.cfg.brain;
  $('rTitle').innerHTML = `<span class="dot" style="background:var(--cyan);box-shadow:0 0 8px var(--cyan)"></span>The Brain · shared memory<span class="sp"></span><button class="x" id="bClose">✕</button>`;
  $('bClose').onclick = () => setView('office');
  const list = S.brain.notes.map((n) => `<div class="nt ${S.brain.sel === n.id ? 'sel' : ''}" data-id="${n.id}"><div class="nmeta"><span class="tag" style="background:${dep(n.dept)?.color || '#888'}">${dep(n.dept)?.short || n.dept}</span>#${n.id} · ${esc(n.agent)} · ${ago(n.created)}</div><b>${esc(n.title)}</b><small>${esc(n.preview)}</small></div>`).join('')
    || `<div class="empty">${S.brain.q ? 'Hech narsa topilmadi.' : 'Xotira hali bo\'sh. Biror jamoaga vazifa bering — natijalar shu yerga yoziladi.'}</div>`;
  $('out').innerHTML = `<input class="f" id="bq" placeholder="Xotiradan qidirish… (Enter)" value="${esc(S.brain.q || '')}">
    <div class="bstats"><div><b>${b.notes}</b><span>jami eslatma</span></div><div><b>${b.today}</b><span>oxirgi 24 soat</span></div><div><b>${Object.keys(b.by_dept || {}).length}</b><span>jamoa yozgan</span></div></div>
    <div class="notes">${list}</div>`;
  $('bq').addEventListener('keydown', (e) => { if (e.key === 'Enter') { S.brain.q = e.target.value; loadBrain(); } });
  $('out').querySelectorAll('.nt').forEach((n) => (n.onclick = () => openNote(+n.dataset.id)));
}
async function openNote(id) {
  const n = await (await fetch('/api/brain/' + id)).json();
  $('mTitle').innerHTML = `🧠 Brain #${n.id} · ${esc(dep(n.dept)?.name || n.dept)} · ${esc(n.agent)} · ${ago(n.created)}`;
  $('mBody').innerHTML = `<h2>${esc(n.title)}</h2>${md(n.content)}<p><button class="linkbtn" id="delNote" style="color:var(--err)">ESLATMANI O'CHIRISH</button></p>`;
  $('delNote').onclick = async () => { await fetch('/api/brain/' + id, { method: 'DELETE' }); closeModal(); loadBrain(); toast('Eslatma o\'chirildi'); };
  $('modal').style.display = 'flex';
}

// ------------------------------------------------------------------ run
async function start(id) {
  const task = (S.drafts[id] || '').trim();
  if (!task) { $('task')?.focus(); return toast('Avval vazifa yozing'); }
  if (S.running.has(id)) return;
  const d = dep(id);
  S.running.add(id); S.lastRun = S.lastRun || {}; delete S.lastRun[id];
  d.agents.forEach((a) => { S.status[K(id, a.id)] = 'queued'; S.outputs[K(id, a.id)] = ''; delete S.times[K(id, a.id)]; scene.setAgentStatus(id, a.id, 'idle'); });
  S.viewing[id] = null; S.current[id] = null;
  scene.setRoomRunning(id, true); renderLeft(); renderRight(true); updateCounts();
  try {
    const res = await fetch('/api/run', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ dept: id, task, target_path: (S.paths[id] || '').trim() || null }) });
    if (!res.ok) throw new Error((await res.json()).detail || res.status);
    const rd = res.body.getReader(), dec = new TextDecoder(); let buf = '';
    for (;;) {
      const { done, value } = await rd.read(); if (done) break;
      buf += dec.decode(value, { stream: true });
      let i; while ((i = buf.indexOf('\n\n')) >= 0) { const c = buf.slice(0, i); buf = buf.slice(i + 2); if (c.startsWith('data: ')) handle(JSON.parse(c.slice(6))); }
    }
  } catch (e) { toast('Xato: ' + e.message, '#ff6b6b'); }
  S.running.delete(id); S.viewing[id] = S.viewing[id] || S.current[id]; S.current[id] = null;
  d.agents.forEach((a) => { const k = K(id, a.id); if (S.status[k] === 'working' || S.status[k] === 'queued') { S.status[k] = 'idle'; scene.setAgentStatus(id, a.id, 'idle'); } });
  scene.setRoomRunning(id, false); renderLeft(); renderRight(true); updateCounts();
}

function handle(ev) {
  const id = ev.dept, d = dep(id), k = ev.agent ? K(id, ev.agent) : null;
  switch (ev.type) {
    case 'brain_read':
      if (ev.notes.length) {
        ev.notes.forEach((n, i) => setTimeout(() => scene.packet('brain', id, '#9be3ff'), i * 180));
        toast(`🧠 Brain → ${d.name}: ${ev.notes.length} ta tegishli eslatma`, '#55c8ff');
      }
      break;
    case 'agent_start':
      S.status[k] = 'working'; S.current[id] = ev.agent; scene.setAgentStatus(id, ev.agent, 'working');
      renderLeft(); renderRight(true); updateCounts();
      break;
    case 'delta':
      S.outputs[k] = (S.outputs[k] || '') + ev.text;
      if ((S.focus === id || (!S.focus && [...S.running][0] === id)) && (S.viewing[id] || S.current[id]) === ev.agent) renderRight();
      break;
    case 'agent_error':
      S.status[k] = 'error'; scene.setAgentStatus(id, ev.agent, 'error');
      break;
    case 'agent_done':
      if (S.status[k] !== 'error') { S.status[k] = 'done'; scene.setAgentStatus(id, ev.agent, 'done'); }
      S.times[k] = ev.seconds;
      if (ev.files?.length) S.outputs[k] += `\n\n> 💾 Saqlandi: ${ev.files.map((f) => '`' + f + '`').join(', ')}`;
      renderLeft(); renderRight(true); updateCounts();
      break;
    case 'brain_write':
      scene.packet(id, 'brain');
      S.cfg.brain.notes++; S.cfg.brain.today++; scene.setBrainCount(S.cfg.brain.notes); updateCounts();
      if (S.view === 'brain') loadBrain();
      break;
    case 'run_done':
      S.cfg.stats.runs++; S.cfg.stats.tokens += ev.tokens;
      S.cfg.stats.by_dept[id] = (S.cfg.stats.by_dept[id] || 0) + 1;
      S.cfg.stats.secs_by_dept = S.cfg.stats.secs_by_dept || {};
      S.cfg.stats.secs_by_dept[id] = (S.cfg.stats.secs_by_dept[id] || 0) + ev.seconds;
      S.lastRun[id] = ev.run_id; loadHistory();
      toast(`✓ ${d.name} tugatdi · ${ev.seconds}s`, d.color);
      break;
  }
}

// ------------------------------------------------------------------ yordamchilar
async function loadHistory() { S.history = await (await fetch('/api/history')).json(); if (!S.focus) renderLeft(); }
async function openReport(d, r) {
  const j = await (await fetch(`/api/report/${d}/${r}`)).json();
  $('mTitle').textContent = `${dep(d)?.name || d} · ${r}`; $('mBody').innerHTML = md(j.markdown); $('modal').style.display = 'flex';
}
function closeModal() { $('modal').style.display = 'none'; }
window.closeModal = closeModal;
$('modal').addEventListener('click', (e) => { if (e.target.id === 'modal') closeModal(); });
function toast(msg, color) {
  const t = document.createElement('div'); t.className = 'toast'; if (color) t.style.setProperty('--c', color);
  t.innerHTML = `<i></i>${esc(msg)}`; $('toasts').appendChild(t);
  setTimeout(() => { t.style.transition = 'opacity .4s'; t.style.opacity = 0; setTimeout(() => t.remove(), 400); }, 3200);
}
