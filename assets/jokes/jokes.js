// EK-043 (his review of 27 Dec 2026: "it simply just pop up with some text with some random font, some black border ... we could do really better"):
// every written joke as a real moving graphic. EKJ.build(joke) puts it on the page and makes its timeline; EKJ.at(seconds) shows one moment of it.
// A joke is either letters (line, block, dry, slam, title) or the thing it talks about (a lab report, a driver's rating, a news line, a bill ...).
// editkaro/jokes.py has the same names with their words, sizes and where the sound lands ("hit").
window.EKJ = (function () {
  const el = (id) => document.getElementById(id);
  const make = (html) => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };
  const esc = (s) => String(s === undefined || s === null ? "" : s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  let tl, J, D, W, H, REM, hit, small;
  const push = () => el("push");
  const all = (q) => Array.from(push().querySelectorAll(q));
  const one = (q) => push().querySelector(q);
  const put = (html) => { const e = make(html); push().appendChild(e); return e; };

  // ---- words
  function sentence(text) {                                 // a small line and a big one: "Blood group: Chai positive", "Signal: green. Dimaag: biryani."
    const s = String(text).trim();
    if (D.small !== undefined || D.big) return [D.small || "", D.big || s];
    const sent = s.match(/[^.!?]+[.!?]+(?:\s|$)|[^.!?]+$/g) || [s];
    if (sent.length > 1 && sent[sent.length - 1].trim().length > 2) return [sent.slice(0, -1).join("").trim(), sent[sent.length - 1].trim()];
    const c = s.match(/^(.{2,30}?):\s+(.+)$/);
    if (c) return [c[1], c[2]];
    const w = s.split(/\s+/);
    if (w.length < 4) return ["", s];
    const cut = w.length - (w.length > 5 ? 3 : 2);
    return [w.slice(0, cut).join(" "), w.slice(cut).join(" ")];
  }
  function pieces(e, text, by) {                            // word by word (each behind its own edge), or letter by letter; Hindi letters stay together
    e.textContent = "";
    const out = [];
    String(text).split(/\s+/).forEach((w, k) => {
      if (k) e.appendChild(document.createTextNode(" "));
      const hold = make('<span class="mask"></span>');
      const parts = by === "letter" && !/[ऀ-ॿ]/.test(w) ? Array.from(w) : [w];
      if (by) { hold.style.overflow = by === "mask" ? "hidden" : "visible"; }
      parts.forEach((p) => { const i = document.createElement("i"); i.textContent = p; hold.appendChild(i); out.push(i); });
      e.appendChild(hold);
    });
    return out;
  }
  function fit(e, share, least) {                           // smaller until it is at most this wide (a share of the picture)
    const css = getComputedStyle(e), was = e.style.width;
    if (css.whiteSpace === "nowrap" && css.display !== "inline") e.style.width = "max-content";   // the letters' width, not the card's: else every line on a card shrank to its least size
    let s = parseFloat(css.fontSize);
    for (let k = 0; k < 60 && e.scrollWidth > share * W + 1 && s > least * REM / 10; k++) { s *= 0.96; e.style.fontSize = s + "px"; }
    e.style.width = was;
  }
  const nowrap = (e) => { e.style.whiteSpace = "nowrap"; return e; };

  // ---- movements
  const MOVE = { spring: "bounce", open: "rise", slide: "rise", float: "float", zoom: "slam", wave: "bounce", corners: "slam", cross: "rise", sides: "swing", swing: "swing", letters: "type", cinema: "type", pop: "slam" };
  const moveOf = (d) => { const m = J.motion || d; return MOVE[m] || m; };
  const byOf = (m) => (m === "rise" ? "mask" : m === "bounce" || m === "type" ? "letter" : "word");
  function shake(at, much) {
    const m = (much || 1) * REM * 0.9;
    tl.to("#out", { keyframes: [{ x: m, y: -m * 0.7 }, { x: -m * 0.8, y: m * 0.6 }, { x: m * 0.5, y: m * 0.3 }, { x: 0, y: 0 }], duration: 0.2, ease: "none" }, at);
  }
  function enter(parts, m, at) {                            // -> the second the last piece stands
    const n = parts.length;
    if (m === "rise") { tl.fromTo(parts, { yPercent: 118 }, { yPercent: 0, duration: 0.42, ease: "expo.out", stagger: 0.06 }, at); return at + 0.06 * (n - 1) + 0.2; }
    if (m === "bounce") { const g = Math.min(0.03, 0.5 / n); tl.fromTo(parts, { scale: 0, y: 3 * REM, rotation: (k) => (k % 2 ? 14 : -14) }, { scale: 1, y: 0, rotation: 0, duration: 0.45, ease: "back.out(2.6)", stagger: g }, at); return at + g * (n - 1) + 0.16; }
    if (m === "type") { const g = Math.min(0.055, 0.9 / n); tl.fromTo(parts, { opacity: 0 }, { opacity: 1, duration: 0.01, ease: "none", stagger: g }, at); return at + g * (n - 1); }
    if (m === "float") { tl.fromTo(parts, { y: 5 * REM, opacity: 0, filter: "blur(10px)", rotation: 5 }, { y: 0, opacity: 1, filter: "blur(0px)", rotation: 0, duration: 0.6, ease: "power3.out", stagger: 0.09 }, at); return at + 0.09 * (n - 1) + 0.25; }
    if (m === "swing") { tl.fromTo(parts, { rotation: -80, opacity: 0, transformOrigin: "0% 100%" }, { rotation: 0, opacity: 1, duration: 0.75, ease: "elastic.out(1,.55)", stagger: 0.1 }, at); return at + 0.1 * (n - 1) + 0.16; }
    tl.fromTo(parts, { scale: 2.3, opacity: 0, filter: "blur(14px)" }, { scale: 1, opacity: 1, filter: "blur(0px)", duration: 0.2, ease: "power4.in", stagger: 0.11 }, at);      // slam
    const done = at + 0.11 * (n - 1) + 0.19;
    shake(done, 0.8);
    return done;
  }
  const pop = (q, at, ease) => tl.fromTo(q, { scale: 0.5, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.42, ease: ease || "back.out(1.9)" }, at);
  const slow = (q, from, to, at) => tl.fromTo(q, from, { ...to, duration: J.dur - (at || 0), ease: "none", data: "slow", immediateRender: false }, at || 0);
  const dim = (much) => { el("dim").style.background = `radial-gradient(circle at 50% 45%, rgba(0,0,0,${much * 0.75}), rgba(0,0,0,${Math.min(1, much * 1.15)}))`; tl.fromTo("#dim", { opacity: 0 }, { opacity: 1, duration: 0.22 }, 0); tl.to("#dim", { opacity: 0, duration: 0.2 }, J.dur - 0.2); };
  const count = (e, from, to, at, len, show, ease) => { const o = { v: from }; tl.to(o, { v: to, duration: len, ease: ease || "power2.out", onUpdate: () => { e.textContent = show(o.v); } }, at); e.textContent = show(from); };
  const picture = (alt) => (D.picture ? `<img src="${D.picture}">` : `<span>${esc(alt || "")}</span>`);
  const star = (id, full) => `<svg viewBox="0 0 24 24"><defs><clipPath id="${id}"><rect x="0" y="0" width="${24 * full}" height="24"/></clipPath></defs><path fill="#393c48" d="M12 1.8l3.1 6.5 7.1.9-5.2 4.9 1.3 7L12 17.7 5.7 21.100l1.300-7L1.800 9.200l7.100-.9z"/><path clip-path="url(#${id})" fill="#ffc531" d="M12 1.8l3.1 6.5 7.1.9-5.2 4.9 1.3 7L12 17.7 5.7 21.100l1.300-7L1.800 9.200l7.100-.9z"/></svg>`;
  const KULHAD = `<svg viewBox="0 0 120 130" style="width:100%;height:100%;overflow:visible"><g fill="none" stroke="#9b9486" stroke-width="5" stroke-linecap="round" opacity=".75"><path class="steam" d="M42 34c-9-11 9-16 0-29"/><path class="steam" d="M62 32c-9-11 9-17 0-31"/><path class="steam" d="M82 34c-9-11 9-16 0-29"/></g><path d="M20 46h84l-12 74q-1 8-10 8H42q-9 0-10-8z" fill="#b9622f"/><path d="M20 46h84l-3 17H23z" fill="#a04f22"/><ellipse cx="62" cy="46" rx="42" ry="9.500" fill="#8a4119"/><ellipse cx="62" cy="47" rx="36" ry="7" fill="#c98a4b"/><path d="M33 80h58M35 92h54" stroke="#d9854e" stroke-width="3" opacity=".7"/></svg>`;

  // how much larger than their numbers in jokes.html: most viewers watch on a phone
  const LARGER = { line: 1.3, block: 1.35, dry: 1.15, slam: 1.25, title: 1.25, place: 1.2, news: 1.15, tribute: 1.12, mission: 1.15, wanted: 1.1, award: 1.12, bill: 1.25, search: 1.15, stamp: 1.25 };

  // ---- the designs
  const X = {
    line() {
      const [s, b] = sentence(J.text), m = moveOf("slam");
      put(`<div class="line"><div class="haze"></div>${s ? `<div class="small">${esc(s)}</div>` : ""}<div class="big"></div>${D.rule === false ? "" : '<div class="rule"></div>'}</div>`);
      const big = nowrap(one(".big")), sm = one(".small");
      big.textContent = b; fit(big, J.max_w, 52);
      const parts = pieces(big, b, byOf(m));
      const hot = D.hot ? String(D.hot).toLowerCase().split(/\s+/) : null, masks = Array.from(big.querySelectorAll(".mask"));
      masks.forEach((w, k) => { if (hot ? hot.includes(w.textContent.toLowerCase().replace(/[.,!?:]+$/, "")) : (s ? true : k === masks.length - 1)) w.classList.add("hot"); });
      tl.fromTo(".haze", { opacity: 0 }, { opacity: 1, duration: 0.25 }, 0);
      if (sm) { nowrap(sm); fit(sm, J.max_w, 28); tl.fromTo(sm, { opacity: 0, y: 2.4 * REM, letterSpacing: ".3em" }, { opacity: 1, y: 0, letterSpacing: ".05em", duration: 0.4, ease: "expo.out" }, 0); }
      hit = enter(parts, m, sm ? 0.3 : 0);
      if (one(".rule")) tl.fromTo(".rule", { scaleX: 0 }, { scaleX: 1, duration: 0.35, ease: "expo.out" }, hit + 0.02);
      if (m === "float") slow("#push", { rotation: -1 }, { rotation: 1 });
    },
    block() {
      const [s, b] = sentence(J.text);
      const e = put(`<div class="block" style="transform:rotate(-2.2deg)">${s ? `<div class="b b1">${esc(s)}</div>` : ""}<div class="b b2">${esc(b)}</div></div>`);
      fit(one(".b2"), J.max_w * 0.96, 42);
      all(".b").forEach((x, k) => {
        const at = k * 0.24;
        x.innerHTML = `<span class="ch">${x.innerHTML}</span>`;
        tl.fromTo(x, { clipPath: "inset(-40% 100% -60% 0%)" }, { clipPath: "inset(-40% -10% -60% 0%)", duration: 0.34, ease: "expo.out" }, at);
        tl.fromTo(x.firstChild, { x: -5 * REM, opacity: 0 }, { x: 0, opacity: 1, duration: 0.34, ease: "expo.out" }, at + 0.08);
      });
      hit = s ? 0.36 : 0.12;
      tl.fromTo(e, { rotation: -2.200 }, { keyframes: [{ rotation: -4 }, { rotation: -1.400 }, { rotation: -2.200 }], duration: 0.3 }, hit);
    },
    dry() {                                                 // "Kanoon se upar": the picture speaks, the words stay quiet
      const e = nowrap(put(`<div class="dry"></div>`));
      e.textContent = J.text; fit(e, J.max_w, 46);
      const parts = pieces(e, J.text, "word");
      tl.fromTo(parts, { opacity: 0, y: 1.6 * REM, filter: "blur(9px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: 0.6, ease: "power2.out", stagger: 0.13 }, 0.05);
      hit = 0.2;
    },
    slam() {
      const e = put(`<div class="slam"></div>`), lines = String(J.text).split("|").map((x) => x.trim());
      lines.forEach((x) => { const d = nowrap(make("<div></div>")); d.textContent = x; e.appendChild(d); fit(d, Math.min(0.92, J.max_w * 1.1), 70); });
      dim(D.dim === undefined ? 0.55 : D.dim);
      Array.from(e.children).forEach((x, k) => {
        const at = 0.04 + k * 0.26;
        tl.fromTo(x, { scale: 3.2, opacity: 0, filter: "blur(22px)" }, { scale: 1, opacity: 1, filter: "blur(0px)", duration: 0.24, ease: "power4.in" }, at);
        tl.fromTo(x, { textShadow: "-1.4rem 0 0 rgba(255,0,60,.85), 1.4rem 0 0 rgba(0,220,255,.85)" }, { textShadow: "0rem 0 0 rgba(255,0,60,0), 0rem 0 0 rgba(0,220,255,0)", duration: 0.32, ease: "power2.out", immediateRender: false }, at + 0.24);
        shake(at + 0.24, 2.2); hit = at + 0.23;
      });
    },
    title() {                                               // a new chapter: two slabs of colour cross the picture, the name stands on them, they leave
      el("slab").innerHTML = `<div class="s1" style="position:absolute;inset:-6% -30%;background:${J.colour};transform:skewX(-14deg)"></div><div class="s2" style="position:absolute;inset:-6% -30%;background:#101117;transform:skewX(-14deg)"></div>`;
      el("slab").style.opacity = 1;
      const s1 = el("slab").querySelector(".s1"), s2 = el("slab").querySelector(".s2");
      put(`<div class="title">${J.kicker ? `<div class="k up" style="color:${J.colour}">${esc(J.kicker)}</div>` : ""}<div class="t"></div></div>`);
      const t = nowrap(one(".t")); t.textContent = J.text; fit(t, 0.86, 80);
      const parts = pieces(t, J.text, "mask"), out = J.dur - 0.5;
      tl.fromTo(s1, { xPercent: -100, skewX: -14 }, { xPercent: 0, skewX: -14, duration: 0.42, ease: "power3.inOut" }, 0);
      tl.fromTo(s2, { xPercent: -100, skewX: -14 }, { xPercent: 0, skewX: -14, duration: 0.42, ease: "power3.inOut" }, 0.09);
      if (J.kicker) tl.fromTo(".k", { opacity: 0, letterSpacing: ".6em" }, { opacity: 1, letterSpacing: ".22em", duration: 0.5, ease: "expo.out" }, 0.38);
      tl.fromTo(parts, { yPercent: 118, rotation: 5 }, { yPercent: 0, rotation: 0, duration: 0.5, ease: "expo.out", stagger: 0.07 }, 0.34);
      tl.to(parts, { yPercent: -118, duration: 0.26, ease: "power3.in", stagger: 0.03 }, out - 0.12);
      if (J.kicker) tl.to(".k", { opacity: 0, duration: 0.16 }, out - 0.1);
      tl.to(s2, { xPercent: 100, duration: 0.42, ease: "power3.inOut" }, out);
      tl.to(s1, { xPercent: 100, duration: 0.42, ease: "power3.inOut" }, out + 0.08);
      hit = 0.45; return "own";
    },
    report() {
      const [s, b] = sentence(J.text), rows = D.rows || [["NAAM", "Aap"], ["UMAR", "Jitni lagti hai"]];
      const p = put(`<div class="paper report card"><div class="row lab">${/lab|path|hosp|clinic|klinik|doct|medic|dawa/i.test(D.lab || "lab") ? `<span class="plus"></span>` : ""}<span>${esc(D.lab || "JANTA PATH LAB")}</span><span class="no">No. 0420</span></div>${rows.slice(0, 3).map((r) => `<div class="r"><span>${esc(r[0])}</span><b>${esc(r[1])}</b></div>`).join("")}<div class="label up">${esc(s || "RESULT")}</div><div class="value"${D.failed === false ? ' style="color:#1c7a3f"' : ""}>${esc(b)}</div><div class="pic">${D.emoji ? esc(D.emoji) : KULHAD}</div><div class="stamp" style="position:absolute;right:3rem;bottom:2.4rem;--c:${D.failed ? "#c81e1e" : "#1c7a3f"};font-size:5rem">${esc(D.stamp || "Confirmed")}</div></div>`);
      fit(one(".value"), Math.min(J.max_w, 0.255), 44);
      all(".r").forEach((r) => {                              // a long answer gets smaller instead of running into its label
        nowrap(r);
        for (let k = 0, f = parseFloat(getComputedStyle(r).fontSize); k < 20 && [...r.children].reduce((w, x) => w + x.offsetWidth, 0) > r.clientWidth - 1.2 * REM; k++) { f *= 0.96; r.style.fontSize = f + "px"; }
      });
      tl.fromTo(p, { y: 70 * REM, rotation: 9 }, { y: 0, rotation: -2, duration: 0.6, ease: "back.out(1.15)" }, 0);
      tl.fromTo(all(".r, .label"), { opacity: 0, x: -2 * REM }, { opacity: 1, x: 0, duration: 0.22, stagger: 0.07 }, 0.34);
      tl.fromTo(".value", { clipPath: "inset(0 100% 0 0)" }, { clipPath: "inset(0 -5% 0 0)", duration: 0.36, ease: "power2.inOut" }, 0.6);
      hit = 1.12;
      tl.fromTo(".stamp", { scale: 3, opacity: 0, rotation: 8 }, { scale: 1, opacity: 1, rotation: -11, duration: 0.17, ease: "power4.in" }, hit - 0.17);
      shake(hit, 1);
      if (!D.emoji) all(".steam").forEach((x, k) => slow(x, { y: 4, opacity: 0.35 + 0.2 * k }, { y: -9, opacity: 0.9 - 0.2 * k }));
    },
    rating() {
      const n = Math.max(0, Math.min(5, Number(D.stars === undefined ? (String(J.text).match(/\d(\.\d)?/) || [3])[0] : D.stars)));
      const e = put(`<div class="app rating card" style="--c:${J.colour}"><div class="row who"><div class="av">${picture(D.emoji || "😎")}</div><div><div class="n">${esc(D.name || "Aapka driver")}</div><div class="s">${esc(D.sub || "Trip poori hui")}</div></div><div class="num">0.0</div></div><div class="stars">${[0, 1, 2, 3, 4].map((k) => star("st" + k, Math.max(0, Math.min(1, n - k)))).join("")}</div>${D.say ? `<div class="say">${esc(D.say)}</div>` : ""}</div>`);
      tl.fromTo(e, { y: 60 * REM, scale: 0.9 }, { y: 0, scale: 1, duration: 0.5, ease: "back.out(1.3)" }, 0);
      all(".stars svg").forEach((x, k) => tl.fromTo(x, { scale: 0, rotation: -70 }, { scale: 1, rotation: 0, duration: 0.36, ease: "back.out(2.4)" }, 0.36 + k * 0.1));
      count(one(".num"), 0, n, 0.4, 0.55, (v) => v.toFixed(1));
      hit = 0.4 + 0.1 * Math.max(0, Math.ceil(n) - 1);
      if (D.say) pop(".say", 0.72);
    },
    news() {
      const tick = String(D.ticker || J.text).trim();
      el("at").style.width = "100%";
      push().style.width = "100%";
      const e = put(`<div class="news"><div class="tag"><u></u><span>${esc(D.tag || "BREAKING NEWS")}</span></div><div class="hl"></div><div class="tk"><span>${Array(14).fill(esc(tick)).join(" &nbsp;•&nbsp; ")}</span></div></div>`);
      const h = nowrap(one(".hl")); h.textContent = J.text;
      let s = 6.4 * REM * 1.25; h.style.fontSize = s + "px";
      const r = document.createRange(); r.selectNodeContents(h);
      while (r.getBoundingClientRect().width > 0.94 * W && s > 3.2 * REM) { s *= 0.96; h.style.fontSize = s + "px"; }
      h.innerHTML = `<span class="ch">${esc(J.text)}</span>`;
      tl.fromTo(".tag", { xPercent: -110 }, { xPercent: 0, duration: 0.34, ease: "expo.out" }, 0);
      tl.fromTo(".hl", { clipPath: "inset(0 100% 0 0)" }, { clipPath: "inset(0 0% 0 0)", duration: 0.42, ease: "expo.inOut" }, 0.1);
      tl.fromTo(".hl .ch", { y: 7 * REM }, { y: 0, duration: 0.4, ease: "expo.out" }, 0.36);
      tl.fromTo(".tk", { yPercent: 105 }, { yPercent: 0, duration: 0.3, ease: "expo.out" }, 0.3);
      slow(".tk span", { x: 0 }, { x: -34 * REM * J.dur });
      for (let t = 0.5; t < J.dur - 0.3; t += 0.6) tl.fromTo(".tag u", { opacity: 1 }, { opacity: 0.15, duration: 0.3, yoyo: true, repeat: 1, data: "slow", immediateRender: false }, t);
      tl.to(e, { yPercent: 120, duration: 0.28, ease: "power3.in" }, J.dur - 0.28);
      hit = 0.42; return "own still";
    },
    tribute() {
      dim(D.dim === undefined ? 0.72 : D.dim);
      // the garland: a hanging curve, its flowers the same step apart
      const way = Array.from({ length: 401 }, (_, k) => { const a = k / 400; return [20 + 398 * a, 34 + 270 * Math.pow(1 - Math.pow(2 * a - 1, 4), 0.62)]; }), step = 25, spots = [way[0]];
      for (const p of way) if (Math.hypot(p[0] - spots[spots.length - 1][0], p[1] - spots[spots.length - 1][1]) >= step) spots.push(p);
      const beads = spots.map(([x, y], k) => `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${k % 2 ? 19 : 21}" fill="${k % 2 ? "#ffb400" : "#f36c0a"}"/><circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="9" fill="${k % 2 ? "#f28a00" : "#d94b00"}" opacity=".6"/>`).join("");
      const diya = (side) => `<svg class="diya" style="${side}:3.400rem" viewBox="0 0 80 90"><path class="fl" d="M40 6c13 17 11 34 0 38-11-4-13-21 0-38z" fill="#ff9d1c"/><path class="fl" d="M40 20c6 9 5 18 0 21-5-3-6-12 0-21z" fill="#fff0a8"/><path d="M6 48h68q-4 32-34 32T6 48z" fill="#b4491d"/><ellipse cx="40" cy="48" rx="34" ry="7" fill="#7c2f10"/></svg>`;
      const e = put(`<div class="tribute card"><h1>${esc(D.head || "भावपूर्ण श्रद्धांजलि")}</h1><div class="frame">${D.picture ? `<img src="${D.picture}">` : ""}<svg class="mala" viewBox="0 0 438 330">${beads}</svg></div><div class="n">${esc(J.text)}</div>${D.sub ? `<div class="s">${esc(D.sub)}</div>` : ""}${diya("left")}${diya("right")}</div>`);
      fit(nowrap(one(".n")), 0.36, 34);
      tl.fromTo(e, { scale: 0.72, opacity: 0, y: 12 * REM }, { scale: 1, opacity: 1, y: 0, duration: 0.5, ease: "power3.out" }, 0.05);
      tl.fromTo(all(".mala circle"), { scale: 0, transformOrigin: "50% 50%" }, { scale: 1, duration: 0.16, stagger: 0.006, ease: "back.out(2)" }, 0.3);
      tl.fromTo(all(".n, .s"), { opacity: 0, y: 2 * REM }, { opacity: 1, y: 0, duration: 0.35, stagger: 0.28 }, 0.55);
      all(".fl").forEach((x, k) => tl.fromTo(x, { scaleY: 0.86, scaleX: 1.06, transformOrigin: "50% 100%" }, { scaleY: 1.12, scaleX: 0.92, duration: 0.17 + 0.03 * k, yoyo: true, repeat: Math.floor(J.dur / 0.2), ease: "sine.inOut", data: "slow" }, 0));
      hit = 0.3;
    },
    phone() {
      const m = D.messages || [{ name: D.name || sentence(J.text)[0] || "Mummy", text: D.name ? J.text : sentence(J.text)[1] }];
      put(`<div class="phone">${m.slice(0, 3).map((x) => `<div class="m card"><div class="ic" style="--k:${x.colour || "#25c063"}">${esc(x.emoji || "💬")}</div><div><div class="n">${esc(x.name)}</div><div class="x">${esc(x.text)}</div></div><div class="t">${esc(x.time || "abhi")}</div></div>`).join("")}</div>`);
      all(".m").forEach((x, k) => { const at = k * 0.55; tl.fromTo(x, { y: -26 * REM, scale: 0.86, opacity: 0 }, { y: 0, scale: 1, opacity: 1, duration: 0.5, ease: "back.out(1.5)" }, at); tl.to(x, { keyframes: [{ x: 0.7 * REM }, { x: -0.7 * REM }, { x: 0.5 * REM }, { x: 0 }], duration: 0.2 }, at + 0.34); });
      hit = 0.16;
    },
    search() {
      const q = String(J.text), more = D.list || [];
      put(`<div class="search"><div class="bar row card"><svg viewBox="0 0 24 24" fill="none" stroke="#6a6d78" stroke-width="2.600" stroke-linecap="round"><circle cx="10.500" cy="10.500" r="7"/><path d="M16 16l5.500 5.500"/></svg><span class="q"></span><span class="caret"></span></div>${more.length ? `<div class="list card">${more.slice(0, 4).map((x, k) => `<div class="${k === (D.pick === undefined ? -1 : D.pick) ? "hot" : ""}">${esc(x)}</div>`).join("")}</div>` : ""}</div>`);
      const s = one(".q"); s.textContent = q; fit(s, 0.4, 26);
      const len = Math.min(1.1, 0.05 * q.length), o = { k: 0 };
      pop(".bar", 0, "back.out(1.4)");
      s.textContent = "";
      tl.to(o, { k: q.length, duration: len, ease: "none", onUpdate: () => { s.textContent = q.slice(0, Math.round(o.k)); } }, 0.28);
      if (more.length) { tl.fromTo(".list", { clipPath: "inset(0 0 100% 0)", opacity: 0 }, { clipPath: "inset(-10% -10% -20% -10%)", opacity: 1, duration: 0.3, ease: "expo.out" }, 0.28 + len); tl.fromTo(all(".list div"), { opacity: 0, x: -2 * REM }, { opacity: 1, x: 0, duration: 0.2, stagger: 0.07 }, 0.34 + len); }
      hit = 0.28 + len;
    },
    trophy() {
      const room = put(`<div><div class="toast card" style="--c:${J.colour}"><div class="ic">${esc(D.emoji || "🏆")}</div><div class="in"><div class="k">${esc(D.small || "Trophy mil gayi")}</div><div class="n">${esc(D.big || J.text)}</div></div></div></div>`), e = room.firstElementChild;
      const full = e.getBoundingClientRect().width, ball = 14 * REM;
      room.style.width = full + "px";                       // (its place is measured with it open)
      pop(".ic", 0, "back.out(2.4)");
      tl.fromTo(e, { width: ball, x: (full - ball) / 2 }, { width: full, x: 0, duration: 0.55, ease: "expo.inOut" }, 0.24);        // (it opens to both sides: its place stays free)
      tl.fromTo(".ic", { rotation: -200 }, { rotation: 0, duration: 0.75, ease: "expo.out" }, 0.1);
      tl.fromTo(all(".k, .n"), { x: -5 * REM, opacity: 0 }, { x: 0, opacity: 1, duration: 0.35, stagger: 0.08, ease: "expo.out" }, 0.52);
      tl.to(e, { width: ball, x: (full - ball) / 2, duration: 0.3, ease: "expo.in" }, J.dur - 0.5);
      hit = 0.14;
    },
    place() {                                               // the name of a place or a chapter on the game itself, which goes on behind it: a line opens, the name rises out of it
      dim(D.dim === undefined ? 0.45 : D.dim);
      put(`<div class="title place">${J.kicker ? `<div class="k up" style="color:${J.colour}">${esc(J.kicker)}</div>` : ""}<div class="t"></div><div class="rule" style="background:${J.colour}"></div></div>`);
      const t = nowrap(one(".t")); t.textContent = J.text; fit(t, 0.8, 80);
      const parts = pieces(t, J.text, "mask"), out = J.dur - 0.42;
      tl.fromTo(".rule", { scaleX: 0 }, { scaleX: 1, duration: 0.5, ease: "expo.inOut" }, 0);
      if (J.kicker) tl.fromTo(".k", { opacity: 0, letterSpacing: ".6em" }, { opacity: 1, letterSpacing: ".22em", duration: 0.5, ease: "expo.out" }, 0.3);
      tl.fromTo(parts, { yPercent: 118 }, { yPercent: 0, duration: 0.55, ease: "expo.out", stagger: 0.07 }, 0.24);
      tl.to(parts, { yPercent: 118, duration: 0.26, ease: "power3.in", stagger: 0.03 }, out);
      if (J.kicker) tl.to(".k", { opacity: 0, duration: 0.16 }, out);
      tl.to(".rule", { scaleX: 0, duration: 0.24, ease: "power3.in" }, out + 0.12);
      hit = 0.42; return "own";
    },
    mission() {
      dim(D.dim === undefined ? 0.35 : D.dim);
      put(`<div class="mission" style="--c:${D.failed ? "#ff3b30" : J.colour}"><div class="t"></div>${D.sub ? `<div class="s">${esc(D.sub)}</div>` : ""}</div>`);
      const t = nowrap(one(".t")); t.textContent = J.text; fit(t, 0.84, 70);
      tl.fromTo(t, { scale: 1.7, opacity: 0, filter: "blur(16px) drop-shadow(0 .5rem 1.6rem rgba(0,0,0,.7))" }, { scale: 1, opacity: 1, filter: "blur(0px) drop-shadow(0 .5rem 1.6rem rgba(0,0,0,.7))", duration: 0.5, ease: "expo.out" }, 0.05);
      if (D.sub) tl.fromTo(".s", { opacity: 0, y: 3 * REM }, { opacity: 1, y: 0, duration: 0.4, ease: "expo.out" }, 0.6);
      hit = 0.2;
    },
    bill() {
      const rows = D.rows || [], teeth = [];
      for (let k = 0; k <= 26; k++) teeth.push(`${(100 - k * 100 / 26).toFixed(2)}% calc(100% - ${k % 2 ? "1.600rem" : "0rem"})`);
      const e = put(`<div><div class="roll" style="overflow:hidden;clip-path:polygon(0% 0%, 100% 0%, ${teeth.join(", ")})"><div class="paper bill"><h1>${esc(D.head || "BILL")}</h1><h2${D.sub ? ' class="own"' : ""}>${esc(D.sub || "Table No. 5 · Cash only")}</h2>${rows.slice(0, 6).map((r) => `<div class="r"><span>${esc(r[0])}</span><span>${esc(r[1])}</span></div>`).join("")}<div class="r sum"><span>${esc((D.sum || ["TOTAL", ""])[0])}</span><span>${esc((D.sum || ["", J.text])[1])}</span></div></div></div></div>`);
      e.style.filter = "drop-shadow(0 1rem 2rem rgba(0,0,0,.45))";
      // it is printed from its head to its last line, line by line: the total comes at the end
      const roll = one(".roll"), box = one(".bill").getBoundingClientRect(), h = box.height, lines = [...one(".bill").querySelectorAll(".r:not(.sum)")].map((r) => r.getBoundingClientRect().bottom - box.top + 1.6 * REM);
      const stops = [...lines, h], n = stops.length, step = Math.min(0.26, 1.2 / n);
      e.style.height = h + "px";
      let from = Math.min(h, (lines.length ? one(".bill .r").getBoundingClientRect().top - box.top : h) + 0.6 * REM);
      tl.fromTo(roll, { height: 0 }, { height: from, duration: 0.22, ease: "power1.out" }, 0);
      stops.forEach((to, k) => { tl.fromTo(roll, { height: from }, { height: to, duration: step * 0.7, ease: "power1.inOut", immediateRender: false }, 0.24 + k * step); from = to; });
      hit = 0.24 + n * step;
      tl.fromTo(".sum", { scale: 1 }, { scale: 1.09, color: "#c1121f", duration: 0.14, yoyo: true, repeat: 1, ease: "power2.out" }, hit);
      tl.set(".sum", { color: "#c1121f" }, hit + 0.28);
      tl.fromTo(e, { rotation: 0 }, { rotation: -2, duration: 0.3 }, hit);
    },
    note() {
      const e = put(`<div class="paper note card">${esc(J.text)}</div>`);
      e.style.transformOrigin = "50% 0%";
      tl.fromTo(e, { rotation: 16, scale: 1.25, opacity: 0 }, { rotation: -3, scale: 1, opacity: 1, duration: 0.24, ease: "power3.in" }, 0);
      tl.to(e, { keyframes: [{ rotation: -6 }, { rotation: -1.500 }, { rotation: -3 }], duration: 0.6, ease: "sine.inOut" }, 0.24);
      hit = 0.23;
    },
    wanted() {
      const e = put(`<div class="paper poster card"><h1>${esc(D.head || "WANTED")}</h1>${D.picture ? `<img class="face" src="${D.picture}">` : ""}<div class="n">${esc(J.text)}</div>${D.sub ? `<div class="s">${esc(D.sub)}</div>` : ""}</div>`);
      fit(nowrap(one(".n")), 0.24, 26);
      tl.fromTo(e, { scale: 2.200, rotation: 24, opacity: 0, filter: "blur(10px)" }, { scale: 1, rotation: -3, opacity: 1, filter: "blur(0px)", duration: 0.26, ease: "power4.in" }, 0);
      hit = 0.25; shake(hit, 1.4);
    },
    award() {
      const e = put(`<div class="award"><h1>${esc(D.head || "Employee of the month")}</h1>${D.picture ? `<img src="${D.picture}">` : ""}<div class="n">${esc(J.text)}</div>${D.sub ? `<div class="s">${esc(D.sub)}</div>` : ""}<svg class="shine" viewBox="0 0 100 100" preserveAspectRatio="none" style="position:absolute;inset:0;width:100%;height:100%"><polygon class="ray" points="-40,0 -18,0 -38,100 -60,100" fill="rgba(255,255,255,.28)"/></svg></div>`);
      e.style.position = "relative"; e.style.overflow = "hidden"; e.style.transformOrigin = "50% -10%";
      fit(nowrap(one("h1")), 0.32, 30); fit(nowrap(one(".n")), 0.28, 24);
      tl.fromTo(e, { y: -110 * REM, rotation: 7 }, { y: 0, rotation: 0, duration: 0.55, ease: "power3.out" }, 0);
      tl.fromTo(e, { rotation: 7 }, { rotation: 0, duration: 1.3, ease: "elastic.out(1,.35)", immediateRender: false }, 0.3);
      tl.fromTo(".ray", { attr: { points: "-40,0 -18,0 -38,100 -60,100" } }, { attr: { points: "150,0 172,0 152,100 130,100" }, duration: 0.8, ease: "power2.inOut" }, 0.75);
      hit = 0.3;
    },
    sign() {
      const e = put(`<div class="sign" style="${D.colour2 ? `background:${D.colour2}` : ""}"><i></i><i></i><div class="n">${esc(J.text)}</div>${D.sub ? `<div class="s">${esc(D.sub)}</div>` : ""}</div>`);
      fit(one(".n"), Math.min(J.max_w, 0.5), 44);
      e.style.transformOrigin = "50% -50rem";
      tl.fromTo(e, { y: -90 * REM }, { y: 0, duration: 0.42, ease: "power3.in" }, 0);
      tl.to(e, { keyframes: [{ y: 2.4 * REM, duration: 0.07 }, { y: 0, duration: 0.16 }] }, 0.42);
      tl.fromTo(e, { rotation: 0 }, { keyframes: [{ rotation: 3.2 }, { rotation: -2.4 }, { rotation: 1.500 }, { rotation: -0.8 }, { rotation: 0 }], duration: Math.max(0.8, J.dur - 0.8), ease: "sine.inOut", data: "slow" }, 0.42);
      tl.to(e, { y: -90 * REM, duration: 0.26, ease: "power3.in" }, J.dur - 0.26);
      hit = 0.42; return "own";
    },
    board() {
      const curve = D.curve ? `<svg viewBox="0 0 400 130" style="width:44rem;display:block;margin:.6rem auto -1rem;overflow:visible" fill="none" stroke="#ffe08a" stroke-width="5" stroke-linecap="round"><path class="arc" d="M10 124Q190-88 384 118" stroke-dasharray="12 13"/><path class="tip" d="M362 104l22 15 4-27"/><path d="M0 128h396" stroke="#f4f3ea" stroke-width="3" opacity=".6"/></svg>` : "";
      const e = put(`<div class="board">${curve}<div class="t"></div>${D.sub ? `<div class="s">${esc(D.sub)}</div>` : ""}</div>`);
      const t = one(".t"); t.textContent = J.text; fit(t, Math.min(J.max_w, 0.5), 40);
      t.innerHTML = Array.from(J.text).map((c) => `<span class="ch">${c === " " ? "&nbsp;" : esc(c)}</span>`).join("");
      const ch = all(".t .ch"), g = Math.min(0.06, 0.9 / ch.length);
      tl.fromTo(e, { y: -80 * REM, rotation: -5 }, { y: 0, rotation: -1.200, duration: 0.45, ease: "back.out(1.200)" }, 0);
      if (D.curve) { tl.fromTo(".arc", { clipPath: "inset(-20% 100% -20% -5%)" }, { clipPath: "inset(-20% -5% -20% -5%)", duration: 0.55, ease: "power1.inOut" }, 0.4); tl.fromTo(".tip", { opacity: 0 }, { opacity: 1, duration: 0.05 }, 0.92); }
      tl.fromTo(ch, { opacity: 0, y: -0.8 * REM }, { opacity: 1, y: 0, duration: 0.06, stagger: g }, D.curve ? 0.75 : 0.42);
      if (D.sub) tl.fromTo(".s", { opacity: 0 }, { opacity: 1, duration: 0.25 }, (D.curve ? 0.8 : 0.5) + g * ch.length);
      hit = 0.42;
    },
    stamp() {
      const e = put(`<div class="stamp" style="--c:${D.failed === false ? "#1c9a4d" : J.colour2 || "#e02424"};font-size:12rem">${esc(J.text)}</div>`);
      fit(nowrap(e), J.max_w, 60);
      tl.fromTo(e, { scale: 3.4, opacity: 0, rotation: 7 }, { scale: 1, opacity: 1, rotation: -9, duration: 0.2, ease: "power4.in" }, 0.02);
      hit = 0.21; shake(hit, 2);
    },
    choice() {
      const o = D.options || [], pick = D.pick === undefined ? o.length - 1 : D.pick;
      put(`<div class="choice"><div class="q">${esc(J.text)}</div>${o.slice(0, 4).map((x, k) => `<div class="o" style="--c:${J.colour};isolation:isolate"><em></em><b>${"ABCD"[k]}</b>${esc(x)}</div>`).join("")}</div>`);
      tl.fromTo(".q", { opacity: 0, y: 2 * REM }, { opacity: 1, y: 0, duration: 0.3, ease: "expo.out" }, 0);
      tl.fromTo(all(".o"), { x: 14 * REM, opacity: 0 }, { x: 0, opacity: 1, duration: 0.36, ease: "expo.out", stagger: 0.09 }, 0.14);
      const row = all(".o"), look = 0.14 + 0.09 * row.length + 0.3;
      hit = Math.max(look + 0.36, Math.min(J.dur - 1.2, 0.6 + 0.5 * row.length));       // (first they are read, then one is taken)
      const seen = row.filter((x, k) => k !== pick), step = Math.max(0.15, (hit - look) / Math.max(1, seen.length));
      seen.forEach((x, k) => { tl.to(x, { borderLeftColor: "#fff", duration: 0.05 }, look + k * step); tl.to(x, { borderLeftColor: "rgba(255,255,255,.25)", duration: 0.05 }, Math.min(hit, look + (k + 1) * step) - 0.02); });
      const p = row[pick];
      if (p) { tl.fromTo(p.querySelector("em"), { scaleX: 0 }, { scaleX: 1, duration: 0.24, ease: "expo.out" }, hit); tl.to(p, { color: "#101116", borderLeftColor: J.colour, duration: 0.08 }, hit + 0.03); tl.to(p.querySelector("b"), { borderColor: "#101116", duration: 0.08 }, hit + 0.03); tl.to(p, { keyframes: [{ scale: 1.05 }, { scale: 1 }], duration: 0.24 }, hit); tl.to(row.filter((x) => x !== p), { opacity: 0.55, duration: 0.2 }, hit + 0.05); }
    },
    meter() {
      const [s, b] = sentence(J.text), n = String(b).match(/-?\d+([.,]\d+)?/), v = D.value === undefined ? (n ? Number(n[0].replace(",", ".")) : 50) : Number(D.value), most = D.of || 100, from = D.from === undefined ? 0 : D.from, unit = D.unit === undefined ? "%" : D.unit;
      put(`<div class="meter card" style="--c:${J.colour}"><div class="row"><div class="l">${esc(D.label || String(J.text).replace(/[:\s]*-?\d+([.,]\d+)?\s*%?\s*$/, "") || s)}</div><div class="p"></div></div><div class="tr"><div class="fi"></div></div></div>`);
      fit(nowrap(one(".l")), 0.27, 24);
      const at = 0.3, len = 0.95, dec = v % 1 ? 1 : 0;
      tl.fromTo(".meter", { y: 9 * REM, opacity: 0, scale: 0.9 }, { y: 0, opacity: 1, scale: 1, duration: 0.4, ease: "back.out(1.6)" }, 0);
      count(one(".p"), from, v, at, len, (x) => x.toFixed(dec) + unit, D.stuck ? "expo.out" : "power2.inOut");
      tl.fromTo(".fi", { width: `${100 * from / most}%` }, { width: `${Math.max(0, Math.min(100, 100 * v / most))}%`, duration: len, ease: D.stuck ? "expo.out" : "power2.inOut" }, at);
      hit = at + len * 0.9;
      tl.to(".p", { keyframes: [{ scale: 1.25 }, { scale: 1 }], duration: 0.25 }, hit);
    },
    clock() {
      const [s, b] = sentence(J.text), sec = D.seconds === undefined ? 300 : Number(D.seconds), show = (x) => { const v = Math.max(0, x), m = Math.floor(v / 60), r = v - 60 * m; return sec < 60 ? `${Math.floor(r)}.${String(Math.floor((r % 1) * 100)).padStart(2, "0")}` : `${String(m).padStart(2, "0")}:${String(Math.floor(r)).padStart(2, "0")}`; };
      put(`<div class="clock card"><div class="l">${esc(D.label || (s ? s + " " + b : b))}</div><div class="d">${show(sec)}</div></div>`);
      fit(nowrap(one(".l")), Math.min(J.max_w, 0.4), 22);
      pop(".clock", 0);
      count(one(".d"), sec, sec - (D.fast || J.dur), 0.3, J.dur - 0.3, show, "none");
      for (let t = 0.3; t < J.dur - 0.4; t += 0.5) tl.fromTo(".d", { scale: 1.07 }, { scale: 1, duration: 0.3, ease: "power2.out", immediateRender: false }, t);
      hit = 0.3;
    },
    call() {
      const [s, b] = sentence(J.text), missed = !!D.missed;
      const e = put(`<div class="app call card row"><div class="av">${picture(D.emoji || "👤")}</div><div><div class="n">${esc(D.name || b)}</div><div class="s${missed ? " miss" : ""}">${esc(D.sub || (missed ? "1 missed call" : D.in ? "Incoming call" : s || "Calling"))}${missed || D.sub ? "" : '<span class="dots">...</span>'}</div></div>${missed ? "" : `<div style="margin-left:auto" class="row"><div class="bt" style="background:#e5383b"><svg viewBox="0 0 24 24" fill="#fff"><path d="M12 9c-3 0-6 .600-8.500 2-.8.5-1 1.500-.8 2.500l.4 1.800c.2.8 1 1.200 1.800 1l3-.8c.7-.2 1.100-.8 1.100-1.500v-1.600c2-.6 4-.6 6 0V14c0 .7.400 1.300 1.100 1.500l3 .8c.8.2 1.600-.2 1.800-1l.4-1.800c.2-1 0-2-.8-2.500C18 9.600 15 9 12 9z"/></svg></div>${D.in ? `<div class="bt" style="background:#25b35b"><svg viewBox="0 0 24 24" fill="#fff"><path d="M6.600 3.500l2.300 4.300c.3.600.2 1.300-.3 1.800L7.300 10.900c1.300 2.600 3.200 4.500 5.800 5.800l1.300-1.300c.5-.5 1.200-.6 1.800-.3l4.300 2.300c.7.400 1 1.200.7 1.900-.7 1.700-2.300 2.500-4 2.200C9.800 20.400 3.600 14.200 2.500 6.800c-.3-1.700.5-3.300 2.200-4 .7-.3 1.500 0 1.900.7z"/></svg></div>` : ""}</div>`}</div>`);
      tl.fromTo(e, { y: -40 * REM }, { y: 0, duration: 0.5, ease: "back.out(1.300)" }, 0);
      if (!missed) { for (let t = 0.55; t < J.dur - 0.7; t += 1.1) tl.to(e, { keyframes: [{ rotation: 1.6 }, { rotation: -1.6 }, { rotation: 1.4 }, { rotation: -1.4 }, { rotation: 1 }, { rotation: 0 }], duration: 0.5, ease: "none" }, t); }
      hit = 0.2;
    },
    score() {
      const m = String(J.text).match(/^(.*?)\s*(\d+)\s*[:\-–\/]\s*(\d+)\s*(.*)$/) || [0, J.text, "1", "0", ""];
      put(`<div class="score card" style="--c:${J.colour}"><div class="n">${esc(D.left || m[1])}</div><div class="d"><span class="ch">${esc(m[2])}</span></div><div class="d o"><span class="ch">${esc(m[3])}</span></div>${D.right || m[4] ? `<div class="n">${esc(D.right || m[4])}</div>` : ""}</div>`);
      tl.fromTo(".score", { scaleX: 0.02, opacity: 0 }, { scaleX: 1, opacity: 1, duration: 0.45, ease: "expo.inOut" }, 0);
      tl.fromTo(all(".n"), { opacity: 0 }, { opacity: 1, duration: 0.2 }, 0.34);
      tl.fromTo(all(".d .ch"), { yPercent: -130 }, { yPercent: 0, duration: 0.4, ease: "bounce.out", stagger: 0.12 }, 0.4);
      all(".d").forEach((x) => { x.style.overflow = "hidden"; });
      hit = 0.55; tl.to(all(".d")[0], { keyframes: [{ filter: "brightness(1.7)" }, { filter: "brightness(1)" }], duration: 0.3 }, 0.8);
    },
    error() {
      const bt = D.buttons || ["Theek hai"];
      const box = `<div class="error card"><div class="bar row"><span>${esc(D.window || "Error")}</span><b>×</b></div><div class="bd row"><div class="ic">${esc(D.emoji || "×")}</div><div><div class="n">${esc(D.big || J.text)}</div>${D.sub ? `<div class="s">${esc(D.sub)}</div>` : ""}</div></div><div class="bts">${bt.slice(0, 3).map((x, k) => `<span class="${k === bt.length - 1 ? "hot" : ""}">${esc(x)}</span>`).join("")}</div></div>`;
      const e = put(box);
      if (D.many) for (let k = 1; k <= 3; k++) { const c = make(box); c.style.cssText = `position:absolute;left:${2.8 * k}rem;top:${2.8 * k}rem`; push().appendChild(c); tl.fromTo(c, { opacity: 0 }, { opacity: 1, duration: 0.02 }, 0.6 + 0.13 * k); }
      tl.fromTo(e, { scale: 0.6, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.26, ease: "back.out(2.200)" }, 0);
      tl.to(e, { keyframes: [{ x: 1.200 * REM }, { x: -1.200 * REM }, { x: 0.8 * REM }, { x: 0 }], duration: 0.24 }, 0.3);
      hit = 0.1;
    },
    navi() {
      const [s, b] = sentence(J.text), way = { left: "M70 100V56q0-16-16-16H26M44 20L24 40l20 20", right: "M30 100V56q0-16 16-16h28M56 20l20 20-20 20", back: "M34 100V44q0-20 21-20t21 20v40M58 68l18 18 18-18", on: "M50 100V22M28 44l22-22 22 22" }[D.way || "on"];
      const e = put(`<div class="navi row card"><svg viewBox="0 0 110 110" fill="none" stroke="#fff" stroke-width="12" stroke-linecap="round" stroke-linejoin="round"><path class="w" pathLength="100" stroke-dasharray="100" d="${way}"/></svg><div><div class="d">${esc(D.big || s || "50 m")}</div><div class="n">${esc(D.big ? J.text : b)}</div></div></div>`);
      fit(one(".n"), Math.min(J.max_w, 0.5), 28);
      tl.fromTo(e, { y: -36 * REM }, { y: 0, duration: 0.48, ease: "back.out(1.200)" }, 0);
      tl.fromTo(".w", { strokeDashoffset: 100 }, { strokeDashoffset: 0, duration: 0.45, ease: "power2.inOut" }, 0.3);
      hit = 0.25;
    },
    thought() {
      put(`<div class="bubble card" style="--tail:${D.tail || "22%"}"></div>`);
      const e = one(".bubble"); e.textContent = J.text;
      e.style.transformOrigin = `${D.tail || "22%"} 115%`;
      tl.fromTo(e, { scale: 0 }, { scale: 1, duration: 0.5, ease: "back.out(2)" }, 0);
      hit = 0.14;
    },
  };

  function region(own) {                                    // the piece of the picture the joke is ever seen in, with room for its shadows
    let x0 = W, y0 = H, x1 = 0, y1 = 0;
    const look = Array.from(document.querySelectorAll("#at *, #slab *")), whole = el("dim").style.background || el("slab").innerHTML;
    if (whole) return [0, 0, W, H];
    for (let k = 0; k <= 36; k++) {
      tl.time(J.dur * k / 36);
      look.forEach((e) => { const r = e.getBoundingClientRect(); if (r.width && r.height) { x0 = Math.min(x0, r.left); y0 = Math.min(y0, r.top); x1 = Math.max(x1, r.right); y1 = Math.max(y1, r.bottom); } });
    }
    const m = 5 * REM;
    x0 = Math.max(0, Math.floor(x0 - m)); y0 = Math.max(0, Math.floor(y0 - m));
    return [x0, y0, Math.max(2, Math.min(W, Math.ceil(x1 + m)) - x0), Math.max(2, Math.min(H, Math.ceil(y1 + m)) - y0)];
  }

  async function build(joke) {
    J = { max_w: 0.8, motion: "", colour: "#FFD60A", ...joke }; D = J.data || {}; W = J.W; H = J.H;
    REM = Math.min(W, H) / 108 * (LARGER[J.design] || 1.3) * (J.large || 1) / (J.alone && W < H ? 1.4 : 1); hit = 0; small = null;
    if (tl) tl.kill();
    document.documentElement.style.fontSize = REM + "px";
    document.documentElement.style.setProperty("--c", J.colour);
    ["at", "out", "push", "dim", "slab"].forEach((k) => { gsap.set("#" + k, { clearProps: "all" }); el(k).removeAttribute("style"); });
    push().innerHTML = ""; el("slab").innerHTML = "";
    await Promise.all(["900 60px Archivo", "750 60px Archivo", "500 60px Archivo", "60px Anton", "italic 60px EKSerif", "60px EKSerif", "60px Hand", "60px Chalk", "60px Paint", "60px Mono", "700 60px Teko"].map((f) => document.fonts.load(f, "Aआ")));
    tl = gsap.timeline({ paused: true });
    const kind = (X[J.design] || X.line)() || "";
    await Promise.all(Array.from(document.images).map((i) => i.decode().catch(() => 0)));
    const a = el("at"), r = a.getBoundingClientRect(), most = Math.min(1, (J.box_w || 0.94) * W / r.width, (J.box_h || 0.92) * H / r.height);
    let cx = J.cx * W, cy = J.cy * H;
    const w = r.width * most, h = r.height * most, edge = 2.4 * REM;
    if (J.design === "news") { a.style.left = 0; a.style.top = Math.min(H - r.height, (J.cy > 0.4 ? H - r.height : J.cy * H)) + "px"; }
    else {
      cx = Math.max(w / 2 + edge, Math.min(W - w / 2 - edge, cx)); cy = Math.max(h / 2 + edge, Math.min(H - h / 2 - edge, cy));
      if (J.design === "title") { cx = W / 2; cy = H / 2; }
      a.style.left = cx - r.width / 2 + "px"; a.style.top = cy - r.height / 2 + "px";
      if (most < 1) { a.style.transform = `scale(${most})`; small = most; }
    }
    if (!kind.includes("still")) slow("#push", { scale: 1 }, { scale: 1.035 });
    if (!kind.includes("own")) tl.to("#out", { opacity: 0, scale: 0.92, y: -1.6 * REM, duration: 0.2, ease: "power2.in" }, J.dur - 0.2);
    tl.set({}, {}, J.dur);
    const box = region(), moving = [];
    tl.getChildren(true, true, false).forEach((t) => { if (t.data !== "slow" && t.duration() > 0) moving.push([t.startTime(), t.startTime() + t.totalDuration()]); });
    tl.time(0);
    return { region: box, moving: moving, hit: Math.round(hit * 1000) / 1000, small: small };
  }
  return { build: build, at: (t) => { tl.time(Math.min(t, J.dur - 0.0005)); }, designs: Object.keys(X) };
})();
