// EK-025: one web page as pictures, for editkaro/capture.py:   node page.mjs <job.json>   (writes job.out)
// A browser without a window and with an empty profile opens the address like any new visitor: nothing of the owner's (no
// login, no cookies). It scrolls the page once (pictures load), hides the small bars that float over the text, finds the
// quoted words, and takes pictures of the page exactly as it is. Never drawn, completed or changed: a page that is blocked,
// asks for money, a login, a robot check or a yes to its cookies before it can be read is NOT captured; the answer says why.
// EK-031: for a vertical video (job.phone) the site lays its page out as for a phone, and as narrow as the marked words need
// to be as large as the captions (job.fit); a line outside the picture (a wide table) gets the width it needs.
import fs from 'node:fs';
import dns from 'node:dns/promises';
import net from 'node:net';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const job = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const answer = (o) => fs.writeFileSync(job.out, JSON.stringify(o));
const puppeteer = (await import(pathToFileURL(job.puppeteer).href)).default;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

// ---- only the internet: an address on this computer or in the owner's own network is never opened (also not by a redirect)
function inside(ip) {
  const v = (ip || '').replace(/^\[|\]$/g, '').replace(/^::ffff:/i, '');
  if (net.isIPv4(v)) {
    const [a, b] = v.split('.').map(Number);
    return a === 0 || a === 10 || a === 127 || a >= 224 || (a === 100 && b >= 64 && b < 128) || (a === 169 && b === 254) ||
      (a === 172 && b >= 16 && b < 32) || (a === 192 && b === 168);
  }
  return net.isIPv6(v) && (v === '::' || v === '::1' || /^f[cde]/i.test(v));
}
const known = new Map();
async function allowed(url) {
  let u;
  try { u = new URL(url); } catch { return false; }
  if (['data:', 'blob:', 'about:'].includes(u.protocol)) return true;
  if (!['http:', 'https:', 'ws:', 'wss:'].includes(u.protocol)) return false;
  if (job.local_ok) return true;
  const host = u.hostname.replace(/^\[|\]$/g, '');
  if (!known.has(host)) {
    known.set(host, (async () => {
      if (net.isIP(host)) return !inside(host);
      try { return !(await dns.lookup(host, { all: true })).some((x) => inside(x.address)); } catch { return true; }
    })());
  }
  return known.get(host);
}

// ---- what runs inside the page
function lookAtPage(quote) {
  const vw = innerWidth, vh = innerHeight;
  const seen = (el) => el.checkVisibility({ opacityProperty: true, visibilityProperty: true, contentVisibilityAuto: true });
  const says = (el) => (el.innerText || '').replace(/\s+/g, ' ').trim();
  const text = says(document.body);
  const attr = (q, a) => { const e = document.querySelector(q); return e ? (e.getAttribute(a) || '').trim() : ''; };
  const out = { url: location.href, text_len: text.length, doc_h: Math.max(document.documentElement.scrollHeight, document.body.scrollHeight), doc_w: vw };

  // the page's own data
  const data = [];
  const walk = (x) => { if (Array.isArray(x)) x.forEach(walk); else if (x && typeof x === 'object') { data.push(x); for (const k of ['@graph', 'mainEntity', 'mainEntityOfPage']) if (x[k]) walk(x[k]); } };
  for (const s of document.querySelectorAll('script[type="application/ld+json"]')) { try { walk(JSON.parse(s.textContent)); } catch { /* a broken block says nothing */ } }
  const kind = (x) => [].concat(x['@type'] || []).join(' ');
  const main = data.find((x) => /Article|Posting|Report/i.test(kind(x))) || data.find((x) => /WebPage|Dataset|GovernmentService/i.test(kind(x))) || {};
  const first = (v) => { const x = [].concat(v || [])[0]; return typeof x === 'string' ? x : (x && x.name) || ''; };
  const heads = [...document.querySelectorAll('h1')].filter((e) => seen(e) && says(e));
  const h1 = heads.sort((a, b) => b.getBoundingClientRect().height - a.getBoundingClientRect().height)[0] || null;
  out.title = attr('meta[property="og:title"]', 'content') || first(main.headline) || (h1 && says(h1)) || document.title || '';
  // the site's name: as it calls itself; else the end of the window's title when that is in its address ("Ramayana - Wikipedia")
  const tail = (document.title || '').split(/\s[-–—|:]\s/).pop().trim();
  const own = tail && tail !== document.title && location.hostname.replace(/[^a-z0-9]/gi, '').includes(tail.toLowerCase().replace(/[^a-z0-9]/g, '') || '?') ? tail : '';
  out.site = attr('meta[property="og:site_name"]', 'content') || own || attr('meta[name="application-name"]', 'content') || first(main.publisher) || '';
  if (out.site && out.title.endsWith(out.site)) out.title = out.title.slice(0, -out.site.length).replace(/\s*[-–—|:]\s*$/, '') || out.title;
  const two = (n) => String(n).padStart(2, '0');
  const day = (s) => { const d = new Date(s); return !s || isNaN(d) || d.getFullYear() < 1981 ? '' : /^\d{4}-\d\d-\d\d/.test(s) ? s.slice(0, 10) : `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`; };
  const t = [...document.querySelectorAll('article time[datetime], main time[datetime], header time[datetime]')].find((e) => seen(e));
  out.published = [first(main.datePublished), attr('meta[property="article:published_time"]', 'content'), attr('meta[itemprop="datePublished"]', 'content'),
    attr('meta[name="pubdate"]', 'content'), attr('meta[name="date"]', 'content'), attr('meta[name="DC.date.issued"]', 'content'), attr('meta[name="dcterms.issued"]', 'content'),
    t ? t.getAttribute('datetime') : ''].map(day).find(Boolean) || '';
  out.updated = [first(main.dateModified), attr('meta[property="article:modified_time"]', 'content'), attr('meta[property="og:updated_time"]', 'content'),
    attr('meta[name="dcterms.modified"]', 'content')].map(day).find(Boolean) || '';

  // may it be shown?
  const no = (v) => v === false || /^false$/i.test(String(v));
  const title = document.title || '';
  const pass = [...document.querySelectorAll('input[type="password"]')].some(seen);
  const frames = [...document.querySelectorAll('iframe')].filter((f) => { const r = f.getBoundingClientRect(); return seen(f) && r.width > 200 && r.height > 60; }).map((f) => f.src || '');
  const robot = /just a moment|attention required|are you a robot|verify (that )?you are (a )?human|access denied|robot check|captcha|pardon our interruption|security check|checking your browser/i;
  const pay = /(subscribe|sign ?in|log ?in|register|create (an? )?(free )?account|start (your|a) (free )?trial)[^.!?]{0,60}\bto (continue|keep|finish) reading|(this|the) (article|story|content|page) is (only )?(for|available to|exclusive to|reserved for)[^.!?]{0,30}(subscribers|members)|(to|and) (read|unlock) (the|this) (full|entire|complete|rest of the) (article|story)[^.!?]{0,40}(subscri|sign|log|regist)|you('ve| have) (reached|used|read)[^.!?]{0,40}(free|complimentary) (articles?|stor)/i;
  const isWall = (e) => /pay-?wall|reg-?wall|subscriber-only|subscription-wall|meter-?wall/i.test(`${e.id} ${typeof e.className === 'string' ? e.className : ''}`);
  const wallEl = [...document.querySelectorAll('[class*="wall" i],[id*="wall" i],[class*="subscriber-only" i]')].find((e) => { const r = e.getBoundingClientRect(); return isWall(e) && seen(e) && r.width > 200 && r.height > 80 && says(e).length > 20; });
  if (frames.some((s) => /challenges\.cloudflare|hcaptcha\.com|recaptcha\/(api2|enterprise)\/bframe|captcha-delivery|arkoselabs/i.test(s)) || robot.test(title) || (text.length < 1500 && robot.test(text))) out.problem = 'robot';
  else if (data.some((x) => no(x.isAccessibleForFree) && /Article|Posting|Report|WebPage|Creative/i.test(kind(x)))) out.problem = 'paid';
  else if (wallEl || pay.test(text)) out.problem = 'paid';
  else if (pass && text.length < 2500) out.problem = 'login';
  if (out.problem) return out;

  return out;
}

// At one place of the page, before its picture: what floats over the text. A big one is a wall (never taken away: the answer is
// "no"), a small bar is hidden for that picture; a bar that only stops at the edge while scrolling goes back to its own place.
function settle() {
  const vw = innerWidth, vh = innerHeight;
  if (!document.getElementById('ek-style')) {
    const st = document.createElement('style'); st.id = 'ek-style';
    st.textContent = '[data-ek-off],[data-ek-off] *{visibility:hidden!important}[data-ek-loose]{position:relative!important;top:auto!important;bottom:auto!important}' +
      'html,body{scroll-behavior:auto!important}::highlight(ek){background-color:#ff00ff}';
    document.documentElement.append(st);
  }
  for (const e of document.querySelectorAll('[data-ek-off]')) e.removeAttribute('data-ek-off');
  const seen = (el) => el.checkVisibility({ opacityProperty: true, visibilityProperty: true });
  const says = (el) => (el.innerText || '').replace(/\s+/g, ' ').trim();
  const all = document.body.innerText.length, high = document.documentElement.scrollHeight;
  const over = (el) => { const r = el.getBoundingClientRect(); const w = Math.min(vw, r.right) - Math.max(0, r.left), h = Math.min(vh, r.bottom) - Math.max(0, r.top); return w > 0 && h > 0 ? (w * h) / (vw * vh) : 0; };
  const deep = (el) => Math.max(over(el), ...[...el.querySelectorAll('*')].slice(0, 60).map(over), 0);
  const locked = [document.documentElement, document.body].some((e) => /hidden|clip/.test(getComputedStyle(e).overflowY)) && high > vh * 1.3;
  for (const el of document.querySelectorAll('body *')) {
    const st = getComputedStyle(el);
    if (st.position === 'sticky') { el.setAttribute('data-ek-loose', ''); continue; }
    if (st.position !== 'fixed' || !seen(el)) continue;
    const share = deep(el);
    if (!share) continue;
    const body = says(el);
    const glass = !body && !el.querySelector('iframe,img,svg,video,canvas') && [el, ...el.querySelectorAll('*')].every((e) => { const c = getComputedStyle(e); return /rgba\(\d+, \d+, \d+, 0\)|transparent/.test(c.backgroundColor) && c.backgroundImage === 'none' && (c.backdropFilter || 'none') === 'none'; });
    if (glass || (st.pointerEvents === 'none' && !body) || (body.length > 0.6 * all && all > 400)) continue;     // nothing in it, or it is the page itself
    if (share >= 0.35 || (locked && share >= 0.12 && body)) {
      const named = [el, ...el.querySelectorAll('iframe')].map((e) => `${e.id} ${e.className} ${e.title || ''} ${e.src || ''}`).join(' ');
      return { problem: /cookie|consent|gdpr|your privacy|privacy (choices|preferences|settings)/i.test(body) || /consent|cookie|gdpr|sp_message/i.test(named) ? 'cookies' :
        /subscri|sign ?in|log ?in|register|sign ?up|account|member/i.test(body) ? 'paid' : 'covered', over: body.slice(0, 160), what: `${el.tagName} ${el.id} ${el.className} ${st.backgroundColor}`.slice(0, 160) };
    }
    el.setAttribute('data-ek-off', '');
  }
  return {};
}

function findQuote(quote) {
  // The words as the page has them, letter by letter with where each one is; compared without capitals, punctuation and
  // the kind of quotes, dashes and spaces. The same words in the same order, or nothing.
  const LETTER = /[\p{L}\p{M}\p{N}]/u, MONEY = /[%₹$€£+]/;
  const seen = (el) => el.checkVisibility({ opacityProperty: true, visibilityProperty: true });
  const flat = (chars) => {           // chars: [{c, ...}] -> the same list, folded
    const s = [], put = (c, from) => { if (c === ' ') { if (s.length && s[s.length - 1].c !== ' ') s.push({ c, from }); } else s.push({ c, from }); };
    for (let i = 0; i < chars.length; i++) {
      const raw = chars[i].c, one = raw.normalize('NFKC').toLowerCase();
      if (/[\u00ad\u200b-\u200f\ufeff\u2060]/.test(raw)) continue;
      const prev = chars[i - 1] && chars[i - 1].c, next = chars[i + 1] && chars[i + 1].c;
      const digits = /\d/.test(prev || '') && /\d/.test(next || '');
      if (one === ',' && digits) continue;                                    // 24,000 = 24000
      if (one === '.' && digits) { put('.', chars[i]); continue; }
      for (const c of one) {
        if (MONEY.test(c)) { put(' ', chars[i]); put(c, chars[i]); put(' ', chars[i]); } else if (LETTER.test(c)) put(c, chars[i]); else if (!/['’‘`]/.test(c)) put(' ', chars[i]);
      }
    }
    return s;
  };
  const NOTE = /^\s*\[?\s*(\d{1,3}|[a-z]|note \d+|citation needed)\s*\]?\s*$/i;
  const block = (el) => { while (el && /^(inline|contents)/.test(getComputedStyle(el).display) && el !== document.body) el = el.parentElement; return el; };
  const chars = [], blocks = []; let last = null;
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = tw.nextNode(); n; n = tw.nextNode()) {
    const el = n.parentElement;
    if (!el || !n.data.trim() || /^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE|TEXTAREA|OPTION|TITLE)$/.test(el.tagName) || !seen(el)) {
      if (n.data && !n.data.trim() && chars.length) chars.push({ c: ' ' });
      continue;
    }
    if (el.closest('sup') && NOTE.test(el.closest('sup').innerText || '')) continue;       // "[12]" in the middle of a sentence
    const b = block(el);
    if (b !== last) { chars.push({ c: '\n' }); blocks.push([]); last = b; }
    if (n.previousSibling && n.previousSibling.nodeName === 'BR') chars.push({ c: ' ' });
    for (let i = 0; i < n.data.length; i++) { const cp = n.data.codePointAt(i), c = String.fromCodePoint(cp); chars.push({ c, n, i, l: c.length }); if (c.length > 1) i++; }
    blocks[blocks.length - 1].push(n.data);
  }
  const paragraphs = blocks.map((b) => b.join('').replace(/\s+/g, ' ').trim()).filter((b) => b.length > 12);
  const head = [...document.querySelectorAll('h1')].filter((e) => seen(e) && e.innerText.trim()).sort((a, b) => b.getBoundingClientRect().height - a.getBoundingClientRect().height)[0];
  const box = (r) => [r.left + scrollX, r.top + scrollY, r.width, r.height];
  const out = { found: false, paragraphs, headline: head ? box(head.getBoundingClientRect()) : null };
  const words = (s) => ' ' + flat([...s.replace(/\[\s*(\d{1,3}|[a-z])\s*\]/gi, ' ')].map((c) => ({ c }))).map((x) => x.c).join('').trim() + ' ';
  if (!quote || !words(quote).trim()) return out;
  const page = flat(chars), hay = ' ' + page.map((x) => x.c).join('') + ' ', want = words(quote);
  const hits = [];
  for (let k = hay.indexOf(want); k >= 0; k = hay.indexOf(want, k + 1)) hits.push(k);
  const units = []; for (const x of page) for (let j = 0; j < x.c.length; j++) units.push(x);      // (hay counts UTF-16 units)
  // one box per line of text, wherever the page is scrolled to now
  const linesOf = (ranges) => {
    const rects = [], lines = [];
    for (const r of ranges) for (const q of r.getClientRects()) if (q.width > 1 && q.height > 4) rects.push([q.left + scrollX, q.top + scrollY, q.width, q.height]);
    for (const q of rects.sort((a, b) => a[1] - b[1] || a[0] - b[0])) {
      const l = lines.find((m) => Math.min(m[1] + m[3], q[1] + q[3]) - Math.max(m[1], q[1]) > 0.5 * Math.min(m[3], q[3]) && q[0] - (m[0] + m[2]) < 60 && m[0] - (q[0] + q[2]) < 60);
      if (l) { const x1 = Math.max(l[0] + l[2], q[0] + q[2]), y1 = Math.max(l[1] + l[3], q[1] + q[3]); l[0] = Math.min(l[0], q[0]); l[1] = Math.min(l[1], q[1]); l[2] = x1 - l[0]; l[3] = y1 - l[1]; } else lines.push([...q]);
    }
    return lines;
  };
  let best = null;
  for (const k of hits) {
    const part = units.slice(k, k + want.length - 2).map((x) => x.from).filter((x) => x && x.n);
    const spans = new Map();
    for (const x of part) { const s = spans.get(x.n); if (!s) spans.set(x.n, [x.i, x.i + x.l]); else { s[0] = Math.min(s[0], x.i); s[1] = Math.max(s[1], x.i + x.l); } }
    const ranges = []; let el = null, said = '';
    for (const [n, [a, b]] of spans) { const r = document.createRange(); r.setStart(n, a); r.setEnd(n, b); ranges.push(r); el = el || n.parentElement; said += n.data.slice(a, b); }
    const lines = linesOf(ranges);
    if (!lines.length) continue;
    const score = (el.closest('article, main, [role="main"], #content') ? 2 : 0) - (el.closest('nav, aside, footer') ? 3 : 0);
    if (!best || score > best.score) best = { score, ranges, lines, el, said: said.replace(/\s+/g, ' ').trim() };
  }
  if (!best) return out;
  window.__ek = { lines: () => linesOf(best.ranges), el: best.el, ranges: best.ranges };
  let faded = false; for (let e = best.el; e; e = e.parentElement) if (/blur\(/.test(getComputedStyle(e).filter)) faded = true;
  return { ...out, found: true, lines: best.lines, said: best.said, font: parseFloat(getComputedStyle(best.el).fontSize) || 16, column: box(block(best.el).getBoundingClientRect()), faded };
}

function under() {                                       // does something lie over the quoted words, here and now?
  const l = window.__ek.lines()[0], el = window.__ek.el;
  const top = document.elementFromPoint(l[0] + l[2] / 2 - scrollX, l[1] + l[3] / 2 - scrollY);
  return top && !(top.contains(el) || el.contains(top)) ? { covered: true, over: (top.innerText || '').slice(0, 120) } : { covered: false };
}

// ---- the visit
const browser = await puppeteer.launch({
  executablePath: job.browser, headless: 'shell', timeout: 60000,
  args: ['--no-first-run', '--disable-extensions', '--hide-scrollbars', '--mute-audio', '--disable-background-networking', '--force-color-profile=srgb', '--disable-lcd-text'],
});
try {
  const page = await browser.newPage();
  if (job.phone) {                                          // the same visitor, on a phone: many sites have their own page for it
    const ua = (await browser.userAgent()).replace(/\([^)]*\)/, '(Linux; Android 10; K)').replace(/ Safari\//, ' Mobile Safari/');
    await page.setUserAgent({ userAgent: ua });
  }
  await page.setViewport({ width: job.width, height: job.height, deviceScaleFactor: 1 });
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: 'light' }, { name: 'prefers-reduced-motion', value: 'reduce' }]);
  page.on('dialog', (d) => d.dismiss().catch(() => {}));
  const cdp = await page.createCDPSession();
  await cdp.send('Browser.setDownloadBehavior', { behavior: 'deny' }).catch(() => {});
  let main = null, refused = null;
  await page.setRequestInterception(true);
  page.on('request', async (r) => {
    const ok = await allowed(r.url());
    if (!ok && r.isNavigationRequest() && r.frame() === page.mainFrame()) refused = r.url();
    (ok ? r.continue() : r.abort('blockedbyclient')).catch(() => {});
  });
  page.on('response', (r) => { if (r.request().isNavigationRequest() && r.frame() === page.mainFrame() && !(r.status() >= 300 && r.status() < 400)) main = { status: r.status(), type: (r.headers()['content-type'] || '').toLowerCase(), url: r.url(), ip: r.remoteAddress().ip || '' }; });
  let failed = '';
  try { await page.goto(job.url, { waitUntil: 'domcontentloaded', timeout: job.timeout || 45000 }); } catch (e) { failed = String(e.message || e).split('\n')[0]; }
  const go = async () => {
    if (refused || (main && !job.local_ok && inside(main.ip))) return { problem: 'inside' };
    if (main && main.status < 400 && /application\/pdf|^image\//.test(main.type)) return { file: main.type.startsWith('image/') ? 'picture' : 'pdf', url: main.url };
    if (main && main.status >= 400) return { problem: 'status', status: main.status, url: main.url };
    if (failed) return { problem: /timeout/i.test(failed) ? 'slow' : 'unreachable', detail: failed.replace(/ at http.*$/, '') };
    await page.waitForNetworkIdle({ idleTime: 700, timeout: 8000 }).catch(() => {});
    const early = { ...(await page.evaluate(lookAtPage)), ...(await page.evaluate(settle)) };
    if (early.problem) return early;
    // once down the page, so that its pictures load, and back up
    const t0 = Date.now(); let y = 0;
    for (;;) {
      const h = await page.evaluate((to) => { scrollTo(0, to); return document.documentElement.scrollHeight; }, y);
      if (y >= h || y > 30000 || Date.now() - t0 > 14000) break;
      y += job.height * 0.8; await wait(110);
    }
    await page.waitForNetworkIdle({ idleTime: 500, timeout: 4000 }).catch(() => {});
    const wall = await page.evaluate(settle);                     // (a wall can come only after the scroll)
    if (wall.problem) return { ...early, ...wall };
    await page.evaluate(() => scrollTo(0, 0)); await wait(250);
    const facts = { ...(await page.evaluate(lookAtPage)), ...(await page.evaluate(settle)) };
    if (facts.problem) return facts;
    if (/log-?in|sign-?in|\/auth\b/i.test(new URL(facts.url).pathname) && !/log-?in|sign-?in|\/auth\b/i.test(new URL(job.url).pathname)) return { ...facts, problem: 'login' };
    let got = null;
    for (let turn = 0; turn < 3; turn++) {
      let q = await page.evaluate(findQuote, job.quote || '');
      if (q.faded) return { ...facts, ...q, problem: 'covered' };
      if (q.found && !turn) { q = await fitted(q); facts.doc_h = await page.evaluate(() => Math.max(document.documentElement.scrollHeight, document.body.scrollHeight)); }
      facts.width = job.width;
      got = await shoot(facts, q);
      if (!got.moved) return { ...facts, ...q, ...got };
      if (got.problem) return { ...facts, ...q, ...got };         // else the page moved while its pictures were taken: once more
      await wait(600);
    }
    return { ...facts, problem: 'moved' };
  };
  // The page as narrow as the marked words need (job.fit: {min, share: their letters' height in widths of the picture}), then as
  // wide as they need: all of them must be inside the picture. The scales follow, so the pictures stay as sharp.
  const fitted = async (q) => {
    const inside = (g, w) => g.found && g.lines.every((l) => l[0] >= -1 && l[0] + l[2] <= w + 1);
    const width = async (w) => {
      const old = job.width, high = Math.round((w * job.height) / old);
      await page.setViewport({ width: w, height: high, deviceScaleFactor: 1 });
      await wait(350); await page.evaluate(settle);
      const g = await page.evaluate(findQuote, job.quote);
      job.scale = Math.round(Math.min(job.fit.most[0], (job.scale * old) / w) * 25) / 25; job.close = Math.round(Math.min(job.fit.most[1], (job.close * old) / w) * 25) / 25;
      job.width = w; job.height = high;
      return g;
    };
    const first = job.width, want = Math.round(Math.min(first, Math.max(job.fit.min, q.font / job.fit.share)));
    if (inside(q, first) && want < first - 6) {
      const g = await width(want);
      if (inside(g, want)) return g;
      q = await width(first);
    }
    for (let k = 0; k < 3 && q.found && !inside(q, job.width) && job.width < job.fit.wide; k++) q = await width(k === 2 ? job.fit.wide : Math.min(job.fit.wide, Math.ceil(Math.max(...q.lines.map((l) => l[0] + l[2])) + 14)));      // (a table in the middle moves right with the page's edge)
    return q;
  };
  // Scrolled to a height, settled, and where the quoted words are now. A page can move them while it scrolls (a header that
  // starts to float leaves its place empty), so they are measured again at every picture.
  const goTo = async (y) => {
    let here = null;
    for (let k = 0; k < 8; k++) {
      const now = await page.evaluate((v) => new Promise((r) => { if (v !== null) scrollTo(0, v); requestAnimationFrame(() => requestAnimationFrame(() => r(1))); }), k ? null : y) &&
        { ...(await page.evaluate(settle)), ...(await page.evaluate(() => { const l = window.__ek ? window.__ek.lines() : []; return { y: scrollY, lines: l }; })) };
      if (now.problem) return now;
      const same = here && here.y === now.y && JSON.stringify(here.lines) === JSON.stringify(now.lines);
      here = now;
      if (same) break;
    }
    return here;
  };
  const picture = async (name, y, scale) => {
    const r = await cdp.send('Page.captureScreenshot', { format: 'png', optimizeForSpeed: true, captureBeyondViewport: false, clip: { x: 0, y, width: job.width, height: job.height, scale } });
    fs.writeFileSync(path.join(job.folder, name), Buffer.from(r.data, 'base64'));
  };
  // One screen at a time, as a visitor sees it (one picture of the whole page took 20 s each on a long page). Every picture's
  // place (y) is the one it has when the page stands at its top. 25 x a scale in steps of 0.04 = whole pixels: no seams.
  const shoot = async (facts, q) => {
    const step = Math.floor(job.height * 0.85 / 25) * 25;
    if (!q.found) await page.evaluate(() => { delete window.__ek; });
    const top = await goTo(0);
    if (top.problem) return { ...top, moved: true };
    if (q.found && !top.lines.length) return { moved: true };
    const first = q.found ? top.lines[0][1] : 0, list = []; let bad = null;
    const screens = async (name, from, to, scale, close) => {
      for (let y = Math.max(0, Math.floor(from / 25) * 25), k = 0; y < to && !bad; y += step, k++) {
        const here = await goTo(y);
        if (here.problem || (q.found && !here.lines.length)) { bad = { ...here, moved: true }; return; }
        const file = `${name}-${String(k).padStart(2, '0')}.png`, p = { file, x: 0, y: here.y + (q.found ? first - here.lines[0][1] : 0), w: job.width, h: job.height, scale };
        await picture(file, here.y, scale);
        if (close) {
          p.close = true;
          const mine = here.lines.filter((l) => l[1] >= here.y && l[1] + l[3] <= here.y + job.height).map((l) => [l[0], l[1] - here.y, l[2], l[3]]);
          if (mine.length) {                                      // the same picture with the browser's own mark on the words: code
            const u = await page.evaluate(under);                  // compares both, so the marker can't be at a wrong place
            if (u.covered && mine.length === here.lines.length) { bad = { ...u, problem: 'covered', moved: true }; return; }
            await page.evaluate(() => { CSS.highlights.set('ek', new Highlight(...window.__ek.ranges)); });
            await picture(`check-${String(k).padStart(2, '0')}.png`, here.y, scale);
            await page.evaluate(() => { CSS.highlights.delete('ek'); });
            p.check = `check-${String(k).padStart(2, '0')}.png`; p.words = mine;
            q.lines = here.lines.map((l) => [l[0], l[1] + first - here.lines[0][1], l[2], l[3]]);
          }
        }
        list.push(p);
        if (here.y < y - 0.5 || y + job.height >= to) break;       // (the end of the page, or all of it is there)
      }
    };
    const last = q.found ? Math.max(...top.lines.map((l) => l[1] + l[3])) : (q.headline ? q.headline[1] + q.headline[3] : 0);
    const end = Math.min(facts.doc_h, Math.max(job.height * 2, last + job.height * 1.6));
    // a line far down: the first screens and the ones before the line; the clip jumps the middle while it runs past
    const a = Math.min(q.headline ? q.headline[1] : 0, job.height * 2) + job.height * 4.2, b = q.found ? first - job.height * 4.2 : 0;
    const far = b - a > job.height;
    await screens('page', 0, far ? a : end, job.scale);
    if (far) await screens('last', b, end, job.scale);
    if (q.found) await screens('close', first - job.height * 0.5, Math.min(end, last + job.height * 0.6), job.close, true);
    if (bad) return bad;
    if (q.found && !list.some((p) => p.check)) return { moved: true };
    return { pictures: list, shown_h: end, gap: far ? [a, b] : null, lines: q.lines, moved: false };
  };
  answer(await go());
} catch (e) {
  answer({ problem: 'broke', detail: String((e && e.message) || e).split('\n')[0] });
} finally {
  await browser.close().catch(() => {});
}
