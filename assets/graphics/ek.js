// EditKaro 1.7.0: helpers every graphic's page shares (copied next to it by editkaro/graphics.py).
// EK.place: where a box sits. D.ax: "left" | "right" | "centre" (x is its left edge / right edge / centre, a share of
// the width); D.ay: "bottom" | "top" | "middle" (y is its distance from the bottom / from the top / its centre, a share
// of the height). Always at least 60 px (at 1080) inside the frame.
window.EK = (function () {
  const root = document.getElementById("root");
  const W = parseFloat(root.dataset.width), H = parseFloat(root.dataset.height);
  const U = Math.min(W, H) / 1080;          // 1080ths of the short side (a vertical video: of its width)
  function place(el, D) {
    const r = el.getBoundingClientRect();
    const m = 60 * U;
    let left = D.ax === "right" ? D.x * W - r.width : D.ax === "centre" ? D.x * W - r.width / 2 : D.x * W;
    let top = D.ay === "top" ? D.y * H : D.ay === "middle" ? D.y * H - r.height / 2 : H * (1 - D.y) - r.height;
    left = Math.max(m, Math.min(W - r.width - m, left));
    top = Math.max(m, Math.min(H - r.height - m, top));
    return { left: left, top: top, width: r.width, height: r.height };
  }
  // one span per letter (Hindi: per word, its letters join), spaces kept
  function split(el, text) {
    el.textContent = "";
    const parts = /[ऀ-ॿ]/.test(text) ? text.split(/(\s+)/) : Array.from(text);
    parts.forEach(function (p) {
      if (p === "") return;
      const s = document.createElement("span");
      s.style.display = "inline-block";
      s.textContent = /^\s+$/.test(p) ? " " : p;
      el.appendChild(s);
    });
    return el.querySelectorAll("span");
  }
  // the biggest font size (in 1080ths of the short side, at most `size`) at which el's words are at most maxw (a share
  // of the width) wide: the words themselves are measured, not the box they sit in (a full-width band's is wider)
  function wide(el) {
    const r = document.createRange();
    r.selectNodeContents(el);
    return r.getBoundingClientRect().width;
  }
  function fit(el, maxw, size, min) {
    let s = size;
    el.style.fontSize = s * U + "px";
    while (wide(el) > maxw * W && s > (min || 24)) {
      s -= 2;
      el.style.fontSize = s * U + "px";
    }
    return s;
  }
  function ready(texts, build) {
    document.fonts.load('800 60px "EK"', texts).then(build, build);
  }
  function done(tl) {
    window.__timelines = window.__timelines || {};
    window.__timelines.ek = tl;
  }
  return { W: W, H: H, U: U, place: place, split: split, fit: fit, ready: ready, done: done };
})();
