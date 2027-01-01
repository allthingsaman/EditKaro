// EK-044 the watch page: the player with its keys, the notes (the main box and one a storyboard card), and their way to Claude.
const KEY = document.querySelector('meta[name=ek]').content, OPEN = JSON.parse(document.getElementById('open').textContent), STAMP = document.body.dataset.stamp;
const $ = (s, e = document) => e.querySelector(s), $$ = (s, e = document) => [...e.querySelectorAll(s)];
const sections = $$('section'), sec = el => el.closest('section');
const clock = t => { t = Math.floor(t); const h = Math.floor(t / 3600), m = Math.floor(t / 60) % 60, s = String(t % 60).padStart(2, '0');
  return h ? h + ':' + String(m).padStart(2, '0') + ':' + s : m + ':' + s; };
let act = sections[0];

// ---- one video at a time
function show() {
  const id = decodeURIComponent(location.hash.slice(1)), next = sections.find(s => s.id === id) || act;
  if (!next) return;
  if (next !== act) { $('video', act).pause(); scrollTo({top: 0, behavior: 'instant'}); }
  act = next;
  sections.forEach(s => { s.hidden = s !== act; });
  $$('nav a').forEach(a => a.dataset.p === act.id ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
}
addEventListener('hashchange', show);
const room = () => document.documentElement.style.setProperty('--nav', ($('nav')?.offsetHeight || 0) + 'px');
room(); addEventListener('resize', room);

// ---- the player
const total = v => v.duration || +sec(v).dataset.s || 1;
function ready(v, then) {
  if (v.readyState > 0) return then();
  v.addEventListener('loadedmetadata', then, {once: true});
  if (v.preload !== 'metadata') { v.preload = 'metadata'; v.load(); }
}
function draw(v) {
  const s = sec(v), x = 100 * v.currentTime / total(v) + '%';
  $('.at', s).style.width = x; $('.knob', s).style.left = x;
  $('.clock b', s).textContent = $('.now b', s).textContent = clock(v.currentTime);
  if (v.buffered.length) $('.buf', s).style.width = 100 * v.buffered.end(v.buffered.length - 1) / total(v) + '%';
}
const to = (v, t) => ready(v, () => { v.currentTime = Math.min(Math.max(0, t), Math.max(0, total(v) - .05)); draw(v); });
const step = (v, d) => to(v, v.currentTime + d), toggle = v => { v.paused ? v.play() : v.pause(); };
const jump = (v, t, early) => ready(v, () => { v.currentTime = Math.max(0, t - early); v.play(); });
const wide = s => { document.fullscreenElement ? document.exitFullscreen() : $('.player', s).requestFullscreen(); };
function corner(s, on) {
  const stage = $('.stage', s), p = $('.player', s);
  if (on === p.classList.contains('mini')) return;
  if (on) stage.style.height = stage.offsetHeight + 'px';
  p.classList.toggle('mini', on);
  if (!on) stage.style.height = '';
}
function sound(v) { const s = sec(v), off = v.muted || !v.volume; $('.mute', s).classList.toggle('off', off); $('.mute', s).setAttribute('aria-label', off ? 'Sound on' : 'Sound off'); $('.keys input', s).value = off ? 0 : v.volume; }
function plays(s, on) { $('.play', s).classList.toggle('on', on); $('.play', s).setAttribute('aria-label', on ? 'Pause' : 'Play'); }

sections.forEach(s => {
  const v = $('video', s), line = $('.line', s), tip = $('.tip', s), cards = $$('.card', s), stage = $('.stage', s);
  v.controls = false; $('.controls', s).hidden = false;
  v.addEventListener('pause', () => plays(s, false));
  for (const n of ['timeupdate', 'seeked', 'progress', 'loadedmetadata']) v.addEventListener(n, () => draw(v));
  let raf = 0;
  const run = () => { draw(v); if (!v.paused) raf = requestAnimationFrame(run); };
  v.addEventListener('play', () => { plays(s, true); cancelAnimationFrame(raf); run(); });
  v.addEventListener('timeupdate', () => {                          // the card of the moment that plays
    let on = null;
    for (const c of cards) if (+c.dataset.t <= v.currentTime + .05) on = c;
    if (on !== s.on) { s.on?.classList.remove('on'); on?.classList.add('on'); s.on = on; }
  });
  let one = 0;                                                       // a click plays or pauses, a double click is full screen
  v.addEventListener('click', () => { clearTimeout(one); one = setTimeout(() => toggle(v), 220); });
  v.addEventListener('dblclick', () => { clearTimeout(one); wide(s); });
  v.addEventListener('volumechange', () => sound(v));
  $('select', s).onchange = e => { v.playbackRate = +e.target.value; e.target.blur(); };
  $('.keys input', s).oninput = e => { v.volume = +e.target.value; v.muted = false; };
  $('.keys input', s).onchange = e => e.target.blur();               // (the arrow keys belong to the video again)
  const at = e => { const b = line.getBoundingClientRect(); return Math.min(1, Math.max(0, (e.clientX - b.left) / b.width)); };
  let hold = false;
  line.addEventListener('pointerdown', e => { if (e.target.dataset.t) return; hold = true; line.setPointerCapture(e.pointerId); to(v, at(e) * total(v)); });
  line.addEventListener('pointermove', e => {
    const x = at(e);
    tip.hidden = false; tip.style.left = Math.min(88, Math.max(12, 100 * x)) + '%'; tip.textContent = (!hold && e.target.dataset.say) || clock(x * total(v));
    if (hold) to(v, x * total(v));
  });
  for (const n of ['pointerup', 'pointercancel']) line.addEventListener(n, () => { hold = false; });
  line.addEventListener('pointerleave', () => { tip.hidden = true; });
  new IntersectionObserver(([x]) => {                                // below the video: it follows in the corner
    s.away = !x.isIntersecting && x.boundingClientRect.top < 0 && !s.hidden;
    if (!s.away) s.closed = false;
    corner(s, s.away && !s.closed && (v.readyState > 0 || innerWidth >= 1160));
  }, {rootMargin: '-90px 0px 0px 0px'}).observe(stage);
  $('.small', s).onclick = () => { s.closed = true; v.pause(); corner(s, false); };
});

const KEYS = {' ': v => toggle(v), k: v => toggle(v), arrowleft: v => step(v, -10), j: v => step(v, -10), arrowright: v => step(v, 10), l: v => step(v, 10),
  ',': v => { v.pause(); step(v, -1 / +sec(v).dataset.fps); }, '.': v => { v.pause(); step(v, 1 / +sec(v).dataset.fps); }, m: v => { v.muted = !v.muted; }, f: v => wide(sec(v)),
  n: v => { if (document.fullscreenElement) document.exitFullscreen(); v.pause(); const s = sec(v);
    add(s, clock(v.currentTime) + ': ', s.away && s.on ? $('textarea', s.on) : main(s)); }};     // (among the cards: the box of the one that plays)
addEventListener('keydown', e => {
  const k = e.key.toLowerCase(), el = e.target;
  if (!act || e.ctrlKey || e.metaKey || e.altKey || !KEYS[k] || el.matches?.('textarea, select, input')) return;
  if (k === ' ' && el.matches?.('button, summary, a')) return;       // (reached with Tab: the space bar presses it, as everywhere)
  e.preventDefault(); KEYS[k]($('video', act));
});

// ---- his notes: the main box and one a card, kept as he types
const boxes = s => $$('textarea', s), main = s => $('.say textarea', s);
const notes = s => ({text: main(s).value.trim(), cards: Object.fromEntries($$('.card textarea', s).filter(t => t.value.trim()).map(t => [t.dataset.n, t.value.trim()]))});
const many = n => (n.text ? 1 : 0) + Object.keys(n.cards).length;
function count(s) {
  const n = many(notes(s));
  $('.n', s).textContent = n ? n + (n === 1 ? ' note' : ' notes') + ' written' : 'Nothing written yet';
  $$('.card textarea', s).forEach(t => t.closest('.card').classList.toggle('noted', !!t.value.trim()));
}
const post = (url, body) => fetch(url, {method: 'POST', headers: {'content-type': 'application/json', 'x-editkaro': KEY}, body: JSON.stringify(body)});
const store = s => 'ekwatch-' + s.id, timers = {};
function keep(s) {
  const n = notes(s); count(s);
  try { localStorage.setItem(store(s), JSON.stringify(n)); } catch (e) {}
  if (!KEY) return;
  clearTimeout(timers[s.id]); timers[s.id] = setTimeout(() => post('/draft', {project: s.id, ...n}).catch(() => {}), 700);
}
function add(s, text, b = main(s)) {
  b.value = b.value.replace(/\s+$/, ''); b.value += (b.value ? '\n' : '') + text;
  b.focus(); b.setSelectionRange(b.value.length, b.value.length); b.scrollTop = b.scrollHeight; b.scrollIntoView({block: 'nearest'}); keep(s);
}
function clear(s) { clearTimeout(timers[s.id]); $$('.pickline', s).forEach(x => x.setAttribute('aria-pressed', 'false')); boxes(s).forEach(t => { t.value = ''; }); try { localStorage.removeItem(store(s)); } catch (e) {} count(s); }
sections.forEach(s => {
  if (!many(notes(s))) try {
    const n = JSON.parse(localStorage.getItem(store(s)) || 'null');
    if (n) { main(s).value = n.text || ''; $$('.card textarea', s).forEach(t => { t.value = (n.cards || {})[t.dataset.n] || ''; }); }
  } catch (e) {}
  boxes(s).forEach(t => t.addEventListener('input', () => keep(s))); count(s);
  $$('.pickline', s).forEach(x => x.setAttribute('aria-pressed', main(s).value.split('\n').includes(x.dataset.note)));
});

// ---- to Claude
async function copy(text) {
  try { await navigator.clipboard.writeText(text); return true; } catch (e) {
    const a = document.createElement('textarea'); a.value = text; document.body.append(a); a.select();
    let ok = false; try { ok = document.execCommand('copy'); } catch (e) {}
    a.remove(); return ok;
  }
}
const link = (k, text) => OPEN.links[k][1] + encodeURIComponent(text);
function claude(s, head, prompt, full) {                              // nobody waits: Claude opens with it in its box
  const m = $('.msg', s), but = (name, f) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = name; b.onclick = () => f(b); m.append(b); };
  m.textContent = head + ' Claude opens with it: press Enter there. It did not open? Choose where you use Claude: ';
  for (const k of Object.keys(OPEN.links)) but(OPEN.links[k][0], () => { location.href = link(k, prompt); });
  but('Copy it, I paste it myself', async b => { b.textContent = await copy(full) ? 'Copied' : 'Could not copy'; });
  location.href = link(OPEN.first, prompt);
}
async function send(s, good) {
  const n = notes(s), m = $('.msg', s), title = s.dataset.title;
  if (!good && !many(n)) { m.textContent = 'Write something first: in the box below the video, or under a picture.'; main(s).focus(); return; }
  if (good && many(n) && !confirm('You wrote notes too. Say "looks good" and leave them out?')) return;
  if (KEY) try {
    const r = await post('/send', {project: s.id, good, ...(good ? {} : n)});
    if (r.ok) {
      const a = await r.json();
      clear(s);
      if (good) { if (!$('h2 .ok', s)) $('h2', s).insertAdjacentHTML('beforeend', ' <small class="ok">looks good to you</small>'); m.textContent = 'Kept: this one is good.'; return; }
      if (a.listening) { m.textContent = 'Sent. Claude has it and starts. This page tells you when the new video is there.'; return; }
      return claude(s, 'Your feedback is saved.', a.prompt, a.prompt);
    }
    if (r.status < 500) { m.textContent = 'Not sent: ' + await r.text(); return; }
  } catch (e) {}                                                      // (the program behind the page is gone: as from the file)
  const name = '"' + title + '" (EditKaro project ' + s.id + ')';
  const cards = Object.entries(n.cards).map(([k, t]) => { const c = $('.card[data-n="' + k + '"]', s); return 'Storyboard card ' + k + ', ' + clock(+c.dataset.t) + ': ' + t; });
  const say = good ? name + ' looks good to me.' : ['My feedback on ' + name + '. Make these changes; the times are those of the finished video:', n.text, ...cards].filter(Boolean).join('\n');
  if (link(OPEN.first, say).length <= OPEN.max) return claude(s, '', say, say);
  const ok = await copy(say);
  claude(s, ok ? 'Your feedback is long, so it is on the clipboard: paste it into Claude (Ctrl+V).' : 'Your feedback is too long for a link: press "Copy it".', 'My feedback on ' + name + ' follows here:\n', say);
}

document.addEventListener('click', e => {
  const b = e.target.closest('button'), s = b && sec(b);
  if (!s) return;
  if (e.detail) b.blur();                                            // (after the mouse the space bar plays and pauses again)
  const v = $('video', s), c = b.classList;
  if (b.dataset.t) {
    jump(v, +b.dataset.t, +(b.dataset.early ?? OPEN.early)); s.closed = false;
    if (c.contains('pic')) corner(s, !!s.away);
    else if (s.away && !b.closest('.player')) $('.stage', s).scrollIntoView({block: 'center'});
  }
  else if (b.dataset.add) add(s, b.dataset.add);
  else if (c.contains('pickline')) {                                 // which film line: one word a clip, and one "this one" a scene, as lines of his feedback
    const on = b.getAttribute('aria-pressed') !== 'true', first = x => x.dataset.note.includes(', this one:'), box = main(s);
    for (const x of $$('.pickline', s)) if (x === b || x.dataset.line === b.dataset.line && (x.dataset.clip === b.dataset.clip || first(x) && first(b))) {
      box.value = box.value.split('\n').filter(l => l !== x.dataset.note).join('\n'); x.setAttribute('aria-pressed', 'false');
    }
    if (on) { box.value = box.value.replace(/\s+$/, ''); box.value += (box.value ? '\n' : '') + b.dataset.note; b.setAttribute('aria-pressed', 'true'); }
    keep(s);
  }
  else if (c.contains('play')) toggle(v);
  else if (c.contains('mute')) v.muted = !v.muted;
  else if (c.contains('wide')) wide(s);
  else if (c.contains('now')) { v.pause(); add(s, clock(v.currentTime) + ': '); }
  else if (c.contains('send')) send(s, false);
  else if (c.contains('good')) send(s, true);
});

if (KEY) setInterval(async () => {
  if (document.hidden) return;
  try { const r = await fetch('/state'); if (r.ok && (await r.json()).stamp !== STAMP) $('.new').hidden = false; } catch (e) {}
}, 15000);
$('.new').onclick = () => location.reload();
show();
