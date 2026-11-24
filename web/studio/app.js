// EditKaro's review studio: plain JavaScript, nothing loaded from the internet.
'use strict';
const KEY = document.body.dataset.key;
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const COLORS = { red: '--red', yellow: '--yellow', blue: '--blue', purple: '--purple', green: '--green', cyan: '--cyan',
  orange: '--orange', pink: '--pink', white: '--white', grey: '--grey' };
const KIND = { removal: 'removal', take: 'take', broll: 'B-roll', gif_slot: 'GIF slot', sfx: 'sound', zoom: 'punch-in',
  text: 'text', music: 'music', transition: 'transition' };
const S = { project: null, decisions: [], base: null, pending: new Map(), filter: 'first', sel: null, strip: null,
  fmt: 'mp4', stopAt: null, markA: null, markB: null, n: 0 };

const color = c => `var(${COLORS[c] || '--grey'})`;
function fmt(t) {
  t = Math.max(0, t || 0);
  const m = Math.floor(t / 60), s = (t - m * 60).toFixed(1).padStart(4, '0');
  return `${m}:${s}`;
}
function esc(s) { return String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])); }

async function api(path, method = 'GET', body) {
  const r = await fetch(path, { method, headers: method === 'GET' ? {} : { 'content-type': 'application/json', 'x-editkaro': KEY },
    body: body === undefined ? undefined : JSON.stringify(body), credentials: 'same-origin' });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || `${r.status}`);
  return j;
}

function modal(html, buttons) {
  $('#modaltext').innerHTML = html;
  const box = $('#modalbtns');
  box.innerHTML = '';
  return new Promise(res => {
    for (const [label, value, primary] of buttons) {
      const b = document.createElement('button');
      b.textContent = label;
      if (primary) b.className = 'primary';
      b.onclick = () => { $('#modal').classList.add('hidden'); res(value); };
      box.appendChild(b);
    }
    $('#modal').classList.remove('hidden');
  });
}

// ---------------------------------------------------------------- loading
async function load() {
  S.project = await api('/api/project');
  const p = S.project;
  $('#lengths').textContent = `raw ${fmt(p.raw)} → clean ${fmt(p.clean)} · ${p.corrections} correction(s) so far, ${p.per_10_min} per 10 min`;
  const d = await api('/api/decisions');
  S.decisions = d.decisions;
  S.base = d.base;
  renderList();
  renderMarks();
  if (S.sel) select(S.sel, false);
}

async function loadVideo(bust) {
  const v = document.createElement('video');
  S.fmt = v.canPlayType('video/mp4; codecs="avc1.42E01E, mp4a.40.2"') ? 'mp4' : 'webm';
  let r = await api('/api/proxy', 'POST', { format: S.fmt });
  if (!r.ready) {
    showJob({ running: true, steps: ['making a small copy of the preview for the browser, and the thumbnails'], log: [] });
    await waitJob();
    r = await api('/api/proxy', 'POST', { format: S.fmt });
  }
  $('#video').src = `/media/proxy.${S.fmt}?v=${bust || Date.now()}`;
  S.strip = r.strip;
  renderStrip();
}

// ---------------------------------------------------------------- the list
function visible() {
  const f = S.filter;
  if (f === 'first') return S.decisions;
  return S.decisions.filter(d => d.kind === f);
}

function stateText(d) {
  const ch = S.pending.get(d.id);
  if (ch) return `<span class="st-queued">${ch.action}${ch.to ? ' → ' + esc(ch.to) : ''}</span>`;
  const t = { unsure: 'unsure: check', missing: 'still needed', weak: 'a likely match waits', approved: 'approved ✓',
    restored: 'restored', done: '' }[d.state] ?? d.state;
  return `<span class="st-${d.state}">${t}</span>`;
}

function renderList() {
  const rows = visible().map(d => `<tr data-id="${esc(d.id)}" class="${S.sel === d.id ? 'sel' : ''}">
    <td class="t">${fmt(d.t)}</td><td><span class="dot" style="background:${color(d.color)}"></span>${esc(d.label)}
    <div class="dim">${esc((d.detail || '').slice(0, 110))}</div></td><td class="state">${stateText(d)}</td></tr>`);
  $('#list tbody').innerHTML = rows.join('') || '<tr><td class="dim">nothing here</td></tr>';
  $('#count').textContent = `${visible().length} decision(s)`;
  $$('#list tr[data-id]').forEach(tr => tr.onclick = () => select(tr.dataset.id));
  const n = S.pending.size;
  $('#pending').textContent = n ? `${n} change(s) waiting` : 'no changes waiting';
  $('#apply').disabled = !n;
}

// ---------------------------------------------------------------- the strip
const PX = () => (S.strip && S.strip.w ? S.strip.w / S.strip.every : 80);   // pixels per second

function renderStrip() {
  const st = S.strip;
  if (!st || !st.files) return;
  $('#thumbs').innerHTML = st.files.map(f => `<img src="/media/${f}?v=${st.source_mtime}" alt="">`).join('');
  renderMarks();
}

function renderMarks() {
  const px = PX();
  const total = (S.project && S.project.clean) || 0;
  $('#stripmarks').style.width = `${total * px}px`;
  $('#stripmarks').innerHTML = S.decisions.map(d => {
    const thin = ['removal', 'take', 'sfx', 'transition', 'music'].includes(d.kind);
    const w = thin ? 3 : Math.max(6, d.len * px);
    return `<div class="mark ${thin ? 'thin' : ''} ${S.sel === d.id ? 'sel' : ''}" data-id="${esc(d.id)}" title="${esc(fmt(d.t) + ' ' + d.label)}"
      style="left:${d.t * px}px;width:${w}px;background:${color(d.color)}"></div>`;
  }).join('');
  $$('#stripmarks .mark').forEach(m => m.onclick = e => { e.stopPropagation(); select(m.dataset.id); });
}

$('#strip').addEventListener('click', e => {
  const r = $('#strip').getBoundingClientRect();
  const t = (e.clientX - r.left + $('#strip').scrollLeft) / PX();
  $('#video').currentTime = t;
});

// ---------------------------------------------------------------- the card
function select(id, play = true) {
  const d = S.decisions.find(x => x.id === id);
  if (!d) return;
  S.sel = id;
  renderList();
  renderMarks();
  const ch = S.pending.get(id);
  const acts = d.actions;
  const btn = (a, label) => acts.includes(a) ? `<button data-act="${a}">${label}</button>` : '';
  $('#card').className = 'card';
  $('#card').innerHTML = `
    <h3><span class="dot" style="background:${color(d.color)}"></span>${esc(d.label)}</h3>
    <div class="meta">${KIND[d.kind] || d.kind} · ${fmt(d.t)}${d.len ? ` · ${d.len.toFixed(1)} s` : ''}</div>
    <div class="detail">${esc(d.detail)}</div>
    ${d.why ? `<div class="why">why: ${esc(d.why)}</div>` : ''}
    <div class="btns"><button data-act="play">▶ Play</button>${btn('approve', 'Approve')}${btn('swap', 'Swap…')}
      ${btn('restore', 'Restore (bring back)')}${btn('remove', d.kind === 'removal' ? 'Remove again' : 'Remove')}
      ${btn('edit', 'Edit text')}${btn('trim', 'Trim…')}</div>
    <div id="extra"></div>
    <div class="row"><input type="text" id="note" placeholder="a note (why), optional: it helps the rules" value="${esc(ch ? ch.note : '')}"></div>
    ${ch ? `<div class="queued">Waiting: ${esc(ch.action)}${ch.to ? ' → ' + esc(ch.to) : ''}${ch.text ? ' → "' + esc(ch.text) + '"' : ''}
      <button data-act="drop">forget this change</button></div>` : ''}`;
  $$('#card [data-act]').forEach(b => b.onclick = () => act(d, b.dataset.act));
  if (play) playDecision(d);
}

function playDecision(d) {
  const v = $('#video');
  const pad = d.kind === 'removal' || d.kind === 'take' ? 2 : 1;
  const a = Math.max(0, d.t - pad), b = d.t + (d.len || 0) + pad;
  v.currentTime = a;
  S.stopAt = d.kind === 'removal' ? d.t + pad : b;
  v.play().catch(() => {});
}

function queue(d, action, extra = {}) {
  const note = ($('#note') || {}).value || '';
  S.pending.set(d.id, { id: `c${++S.n}`, kind: d.kind, target: d.target, target_id: d.id, action, note, ...extra });
  select(d.id, false);
}

async function act(d, a) {
  if (a === 'play') return playDecision(d);
  if (a === 'drop') { S.pending.delete(d.id); return select(d.id, false); }
  if (a === 'approve' || a === 'restore' || a === 'remove') return queue(d, a);
  if (a === 'edit') {
    $('#extra').innerHTML = `<div class="row"><input type="text" id="newtext" maxlength="48" value="${esc(d.detail)}"><button id="ok">OK</button></div>`;
    $('#ok').onclick = () => queue(d, 'edit', { text: $('#newtext').value });
    return;
  }
  if (a === 'trim') {
    $('#extra').innerHTML = `<div class="row">source seconds: in <input type="text" id="tin" size="6"> out <input type="text" id="tout" size="6">
      <button id="ok">OK</button></div><div class="dim">The stretch of the clip to use (its candidate's times; see the sheet).</div>`;
    $('#ok').onclick = () => queue(d, 'trim', { in: parseFloat($('#tin').value), out: parseFloat($('#tout').value) });
    return;
  }
  if (a === 'swap') {
    const c = await api(`/api/candidates/${encodeURIComponent(d.id)}`);
    if (!c.candidates.length) { $('#extra').innerHTML = '<div class="dim">Nothing else to swap to.</div>'; return; }
    $('#extra').innerHTML = `<div class="row"><select id="to">${c.candidates.map(x =>
      `<option value="${esc(x.value)}">${esc(x.label)}${x.detail ? ' · ' + esc(x.detail) : ''}</option>`).join('')}</select>
      <button id="ok">OK</button></div>`;
    $('#ok').onclick = () => queue(d, 'swap', { to: $('#to').value });
  }
}

// ---------------------------------------------------------------- adding: a stretch to remove, a B-roll wish
$('#mark-a').onclick = () => { S.markA = $('#video').currentTime; markText(); };
$('#mark-b').onclick = () => { S.markB = $('#video').currentTime; markText(); };
function markText() {
  const ok = S.markA != null && S.markB != null && S.markB > S.markA;
  $('#marked').textContent = `${S.markA != null ? fmt(S.markA) : '?'} – ${S.markB != null ? fmt(S.markB) : '?'}`;
  $('#cut-it').disabled = !ok;
}
$('#cut-it').onclick = () => {
  const id = `new-${++S.n}`;
  const d = { id, kind: 'removal', target: 'new', t: S.markA, len: S.markB - S.markA, label: `remove ${fmt(S.markA)}–${fmt(S.markB)} (yours)`,
    detail: 'a stretch you marked', why: '', state: 'queued', color: 'red', actions: ['remove'] };
  S.decisions.push(d);
  S.pending.set(id, { id: `c${++S.n}`, kind: 'removal', target: 'new', action: 'remove', range: [S.markA, S.markB], note: '' });
  S.markA = S.markB = null; markText();
  select(id, false);
};
$('#wish-it').onclick = async () => {
  const t = $('#video').currentTime;
  const l = await api(`/api/line?t=${t}`);
  if (!l.line) return modal('No line is said here: pick a moment where you talk.', [['OK', 0, true]]);
  const what = prompt(`Line ${l.line}: "${l.text}"\n\nWhat should the viewer see here? (a few words)`);
  if (!what) return;
  const id = `wish-${++S.n}`;
  S.decisions.push({ id, kind: 'broll', target: 'new', t, len: 3, label: `B-roll wish at ${l.line}`, detail: what, why: '',
    state: 'queued', color: 'purple', actions: [] });
  S.pending.set(id, { id: `c${++S.n}`, kind: 'wish', target: 'new', action: 'wish', at_line: l.line, what, note: '' });
  select(id, false);
};

// ---------------------------------------------------------------- apply, undo, the job
async function applyChanges(confirmed = []) {
  const changes = [...S.pending.values()].map(c => (confirmed.includes(c.id) ? { ...c, confirmed: true } : c));
  let r;
  try { r = await api('/api/apply', 'POST', { base: S.base, changes }); }
  catch (e) { return modal(esc(e.message), [['OK', 0, true]]); }
  if (r.warnings) {
    const go = await modal(`<h3>Words said only once</h3>${r.warnings.map(w => `<p>${esc(w.text)}</p>`).join('')}`,
      [['Keep them', false], ['Remove anyway', true, true]]);
    if (go) return applyChanges(r.warnings.map(w => w.id));
    return;
  }
  S.pending.clear();
  renderList();
  await waitJob();
  await load();
  await loadVideo();
}

function showJob(j) {
  const box = $('#job');
  box.classList.remove('hidden', 'ok', 'failed');
  if (j.done) box.classList.add(j.done === 'ok' ? 'ok' : 'failed');
  const steps = (j.steps || []).map((s, k) => {
    const lg = (j.log || [])[k];
    return `${lg ? (lg.ok ? '✓' : '✗') : (j.running && k === j.at ? '…' : '·')} ${s}`;
  });
  const fail = (j.log || []).filter(l => !l.ok).map(l => `\n${l.step}:\n${l.out.slice(-600)}`).join('');
  const undo = (j.log || []).find(l => l.step === 'undo');
  box.textContent = (j.running ? 'Building …\n' : j.done === 'ok' ? 'Done.\n' : j.done ? 'Stopped.\n' : '') + steps.join('\n') + fail +
    (undo ? `\n${undo.out}` : '');
}

async function waitJob() {
  for (;;) {
    const j = await api('/api/job');
    showJob(j);
    if (!j.running) return j;
    await new Promise(r => setTimeout(r, 1500));
  }
}

$('#apply').onclick = () => applyChanges();
$('#undo').onclick = async () => {
  if (!await modal('Put the files back as they were before the last apply, and build the video again?', [['Cancel', false], ['Undo', true, true]])) return;
  try { await api('/api/undo', 'POST', {}); } catch (e) { return modal(esc(e.message), [['OK', 0, true]]); }
  await waitJob(); await load(); await loadVideo();
};
$('#full').onclick = async () => {
  try { await api('/api/full-render', 'POST', {}); } catch (e) { return modal(esc(e.message), [['OK', 0, true]]); }
  await waitJob(); await loadVideo();
};
$('#shorts').onclick = async () => {
  const r = await api('/api/shorts', 'POST', {});
  modal(`<h3>Shorts with ClipKaro</h3><p>The strongest moments are in <code>${esc(r.hints)}</code>.</p>
    <p>In your ClipKaro folder, run:</p><pre>${esc(r.command)}</pre><p class="dim">Use your final render from Resolve if you
    have one (python run.py studio &lt;project&gt; --shorts --final "…").</p>`, [['OK', 0, true]]);
};

// ---------------------------------------------------------------- the player and the keys
$('#video').addEventListener('timeupdate', () => {
  const v = $('#video');
  if (S.stopAt != null && v.currentTime >= S.stopAt) { v.pause(); S.stopAt = null; }
  $('#playhead').style.left = `${v.currentTime * PX()}px`;
});
document.addEventListener('keydown', e => {
  if (['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement.tagName) || !$('#review').offsetParent) return;
  const v = $('#video');
  const list = visible();
  const k = list.findIndex(d => d.id === S.sel);
  const d = list[k];
  if (e.key === ' ') { e.preventDefault(); v.paused ? v.play() : v.pause(); }
  else if (e.key === 'j' && k > 0) select(list[k - 1].id);
  else if (e.key === 'k' && k < list.length - 1) select(list[k + 1].id);
  else if (d && e.key === 'a' && d.actions.includes('approve')) act(d, 'approve');
  else if (d && e.key === 's' && d.actions.includes('swap')) act(d, 'swap');
  else if (d && e.key === 'r') act(d, d.actions.includes('restore') ? 'restore' : 'remove');
});
$$('.f').forEach(b => b.onclick = () => { $$('.f').forEach(x => x.classList.remove('on')); b.classList.add('on'); S.filter = b.dataset.f; renderList(); });

// ---------------------------------------------------------------- tabs: A/B tests, rules
$$('.tab').forEach(b => b.onclick = () => {
  $$('.tab').forEach(x => x.classList.remove('on')); b.classList.add('on');
  $$('.tabpage').forEach(p => p.classList.add('hidden')); $(`#${b.dataset.tab}`).classList.remove('hidden');
  if (b.dataset.tab === 'ab') loadAB();
  if (b.dataset.tab === 'rules') loadRules();
});

async function loadAB() {
  const { tests } = await api('/api/abtests');
  if (!tests.length) {
    $('#abbox').innerHTML = `<p class="dim">No A/B test yet. In a terminal:<br><code>python run.py studio ${esc(S.project.name)} --abtest punch-ins --a jump_zoom=true --b jump_zoom=false</code></p>`;
    return;
  }
  $('#abbox').innerHTML = tests.map(t => `<h3>${esc(t.name)} <span class="dim">(${esc(t.made)})</span></h3>
    ${t.revealed ? `<p><strong>Result:</strong> A (${esc(t.a.label)}) ${t.result.a} · B (${esc(t.b.label)}) ${t.result.b} · same ${t.result.same}.
      <span class="dim">A small test: a hint, not proof. Repeat on another video before changing a default.</span></p>` :
      '<p class="dim">Watch both versions of each excerpt, then choose. Which is which stays hidden until the last one.</p>'}
    ${t.excerpts.map(e => `<div class="ab-ex" data-name="${esc(t.name)}" data-n="${e.n}" data-a="${e.clean[0]}" data-b="${e.clean[1]}">
      <strong>Excerpt ${e.n}</strong> <span class="dim">${fmt(e.clean[0])}–${fmt(e.clean[1])}</span>
      ${t.revealed ? ` · 1 was ${esc(e.shown_as['1'].toUpperCase())}, 2 was ${esc(e.shown_as['2'].toUpperCase())}` : ''}
      <video controls preload="none"></video>
      <div class="row"><button data-v="1">▶ Version 1</button><button data-v="2">▶ Version 2</button>
      <span class="dim">Better:</span>${['1', '2', 'same'].map(c => `<button data-c="${c}" class="${e.choice === c ? 'on' : ''}">${c}</button>`).join('')}
      <input type="text" placeholder="note (optional)" value="${esc(e.note || '')}"></div></div>`).join('')}`).join('');
  $$('.ab-ex').forEach(box => {
    const v = $('video', box);
    const a = +box.dataset.a, b = +box.dataset.b;
    $$('[data-v]', box).forEach(btn => btn.onclick = () => {
      v.src = `/media/ab/${encodeURIComponent(box.dataset.name)}/${box.dataset.n}/${btn.dataset.v}`;
      v.onloadedmetadata = () => { v.currentTime = a; v.play().catch(() => {}); };
      v.ontimeupdate = () => { if (v.currentTime >= b) v.pause(); };
    });
    $$('[data-c]', box).forEach(btn => btn.onclick = async () => {
      await api(`/api/abtest/${encodeURIComponent(box.dataset.name)}/judge`, 'POST',
        { n: +box.dataset.n, choice: btn.dataset.c, note: $('input', box).value });
      loadAB();
    });
  });
}

async function loadRules() {
  const r = await api('/api/rules');
  const active = r.rules.filter(x => !x.retired), old = r.rules.filter(x => x.retired);
  const wishes = (r.for_claude.wishes || []);
  $('#rulesbox').innerHTML = `<div class="rules"><h3>Rules EditKaro learned from you</h3>
    ${active.length ? `<ul>${active.map(x => `<li><strong>R${x.num}</strong> ${esc(x.text)} <span class="dim">(${esc(x.section)}; ${esc(x.origin)})</span></li>`).join('')}</ul>`
      : '<p class="dim">None yet.</p>'}
    ${old.length ? `<p class="dim">Retired: ${old.map(x => `R${x.num} ${esc(x.text)}`).join('; ')}</p>` : ''}
    <p>To turn your corrections into rules, tell Claude: <em>"I made changes in the studio"</em>. Claude proposes rules with
    their evidence; you approve each one. (${S.project.corrections} correction(s) recorded.)</p>
    ${wishes.length ? `<h3>Waiting for Claude</h3><ul>${wishes.map(w => `<li>B-roll at ${esc(w.line)}: ${esc(w.what)}</li>`).join('')}</ul>` : ''}</div>`;
}

// ---------------------------------------------------------------- start
(async () => {
  try {
    await load();
    await loadVideo();
  } catch (e) {
    modal(esc(e.message), [['OK', 0, true]]);
  }
})();
