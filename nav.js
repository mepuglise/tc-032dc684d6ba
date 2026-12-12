/* PokePress gallery navigation (POK-35, 2026-12-12)
   Adds Prev / Next / Gallery controls to every cards/*.html page, in the exact
   gallery order of index.html. Order source: ../index.html (fetched fresh, so new
   cards slotted in by add_card.py are picked up immediately); fallback:
   ../cards-order.json. Injects only its own elements; never touches card art,
   CSS, flip, shine or tilt. */
(function () {
  "use strict";
  if (window.__ppNavLoaded) return;
  window.__ppNavLoaded = true;

  var me;
  try { me = decodeURIComponent((location.pathname.split("/").pop() || "")); }
  catch (e) { me = location.pathname.split("/").pop() || ""; }
  if (!/\.html?$/i.test(me)) return;

  function normList(list) {
    var out = [], seen = {};
    (list || []).forEach(function (it) {
      var f = typeof it === "string" ? it : (it && it.file);
      if (!f) return;
      f = String(f).replace(/^cards\//, "");
      try { f = decodeURIComponent(f); } catch (e) {}
      if (seen[f]) return;
      seen[f] = 1;
      out.push({ file: f, label: (it && it.label) || f.replace(/\.html?$/i, "").replace(/-/g, " ") });
    });
    return out;
  }
  function parseIndex(htmlText) {
    var doc = new DOMParser().parseFromString(htmlText, "text/html");
    var as = doc.querySelectorAll('a.c[href^="cards/"]'), out = [];
    Array.prototype.forEach.call(as, function (a) {
      var href = (a.getAttribute("href") || "").split(/[?#]/)[0];
      var f = href.replace(/^cards\//, "");
      if (!f) return;
      var sp = a.querySelector("span");
      var lab = sp ? (sp.textContent || "").trim() : "";
      if (!lab) { var im = a.querySelector("img"); lab = im ? ((im.getAttribute("alt") || "").split(" — ")[0]) : ""; }
      out.push({ file: f, label: lab });
    });
    return normList(out);
  }
  function idxOf(list) {
    for (var i = 0; i < list.length; i++) if (list[i].file === me) return i;
    return -1;
  }
  function getJSON(url) {
    return fetch(url, { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); });
  }
  function getText(url) {
    return fetch(url, { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.text(); });
  }

  // Prefer the live gallery so the sequence always matches what Elizabeth sees.
  var fromIndex = getText("../index.html").then(function (t) { return parseIndex(t); }, function () { return []; });
  var fromJson = getJSON("../cards-order.json").then(function (j) { return normList(Array.isArray(j) ? j : (j && j.cards)); }, function () { return []; });

  Promise.all([fromIndex, fromJson]).then(function (res) {
    var list = res[0], i = idxOf(list);
    if (i < 0) { list = res[1]; i = idxOf(list); }
    if (i < 0 || list.length < 2) return;
    build(list, i);
  }).catch(function () {});

  function build(list, i) {
    var n = list.length;
    var prev = list[(i - 1 + n) % n], next = list[(i + 1) % n];
    var prevHref = encodeURIComponent(prev.file).replace(/%2F/g, "/");
    var nextHref = encodeURIComponent(next.file).replace(/%2F/g, "/");

    var css = document.createElement("style");
    css.id = "pp-nav-css";
    css.textContent = [
      ".pp-nav{font-family:'Avenir Next','Segoe UI',system-ui,sans-serif;-webkit-tap-highlight-color:transparent}",
      ".pp-nav a{color:#e8c56a;text-decoration:none}",
      ".pp-nav-side{position:fixed;top:50%;transform:translateY(-50%);z-index:9999;width:52px;height:52px;border-radius:50%;display:flex;align-items:center;justify-content:center;",
      "  background:rgba(18,14,26,.62);border:1px solid rgba(232,197,106,.55);box-shadow:0 6px 20px rgba(0,0,0,.45);backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);",
      "  color:#e8c56a;font:300 38px/1 'Avenir Next','Segoe UI',system-ui,sans-serif;transition:background .15s,transform .15s,border-color .15s;user-select:none;-webkit-user-select:none}",
      ".pp-nav-side span{display:block;margin-top:-4px}",
      ".pp-nav-prev{left:max(14px,env(safe-area-inset-left))}",
      ".pp-nav-next{right:max(14px,env(safe-area-inset-right))}",
      ".pp-nav-side:hover,.pp-nav-side:focus-visible{background:rgba(48,36,18,.88);border-color:#e8c56a;outline:none}",
      ".pp-nav-side:hover{transform:translateY(-50%) scale(1.06)}",
      ".pp-nav-tip{position:absolute;top:calc(100% + 8px);left:50%;transform:translateX(-50%);white-space:nowrap;pointer-events:none;opacity:0;transition:opacity .15s;",
      "  font:600 11px/1 'Avenir Next','Segoe UI',system-ui,sans-serif;letter-spacing:.06em;color:#f4ead6;background:rgba(12,10,16,.9);border:1px solid rgba(232,197,106,.4);border-radius:999px;padding:5px 9px}",
      ".pp-nav-side:hover .pp-nav-tip,.pp-nav-side:focus-visible .pp-nav-tip{opacity:1}",
      ".pp-nav-top{position:fixed;top:max(12px,env(safe-area-inset-top));left:max(14px,env(safe-area-inset-left));z-index:9999;display:flex;align-items:center;gap:10px;",
      "  padding:6px 14px;border-radius:999px;background:rgba(18,14,26,.66);border:1px solid rgba(232,197,106,.4);box-shadow:0 4px 16px rgba(0,0,0,.4);backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);",
      "  font:600 12px/1 'Avenir Next','Segoe UI',system-ui,sans-serif;letter-spacing:.06em;white-space:nowrap}",
      ".pp-nav-top a:hover{text-decoration:underline}",
      ".pp-nav-count{color:rgba(244,234,214,.85);font-variant-numeric:tabular-nums}",
      ".pp-nav-sep{color:rgba(232,197,106,.5)}",
      ".pp-nav-bar{display:none}",
      /* Compact mode: phones, and any viewport where the side arrows would crowd the card. */
      "html.pp-nav-compact .pp-nav-side,html.pp-nav-compact .pp-nav-top{display:none}",
      "html.pp-nav-compact .pp-nav-bar{position:fixed;left:0;right:0;top:0;z-index:9999;display:flex;align-items:center;justify-content:center;gap:8px;",
      "  padding:calc(6px + env(safe-area-inset-top)) 10px 6px;background:linear-gradient(180deg,rgba(7,6,11,.94),rgba(7,6,11,.78));border-bottom:1px solid rgba(232,197,106,.25)}",
      "html.pp-nav-compact .pp-nav-bar a{display:inline-flex;align-items:center;justify-content:center;min-height:38px;padding:0 14px;border-radius:999px;",
      "  background:rgba(18,14,26,.75);border:1px solid rgba(232,197,106,.55);font:600 13px/1 'Avenir Next','Segoe UI',system-ui,sans-serif;letter-spacing:.05em;white-space:nowrap}",
      "html.pp-nav-compact .pp-nav-bar a:active{background:rgba(48,36,18,.95)}",
      "html.pp-nav-compact .pp-nav-bar .pp-nav-count{font:600 13px/1 'Avenir Next','Segoe UI',system-ui,sans-serif;letter-spacing:.05em;padding:0 4px;font-variant-numeric:tabular-nums}",
      "html.pp-nav-compact .pp-nav-bar .pp-nav-gal{border-color:rgba(232,197,106,.35)}",
      /* Make room for the top bar without shrinking the card: bars below the card move up instead. */
      "html.pp-nav-compact body{padding-top:calc(56px + env(safe-area-inset-top)) !important}",
      "html.pp-nav-compact .pp-actions{margin-top:-4px}"
    ].join("\n");
    document.head.appendChild(css);

    function stop(e) { e.stopPropagation(); }
    function wire(el) {
      ["click", "pointerdown", "pointerup", "touchstart", "touchend", "mousedown", "mouseup"].forEach(function (t) {
        el.addEventListener(t, stop, { passive: true });
      });
      return el;
    }
    function mk(tag, cls, text) {
      var el = document.createElement(tag);
      el.className = cls;
      if (text != null) el.textContent = text;
      return el;
    }

    // Desktop side arrows
    function side(cls, glyph, href, label, aria) {
      var a = mk("a", "pp-nav pp-nav-side " + cls);
      a.href = href;
      a.setAttribute("aria-label", aria + ": " + label);
      a.title = aria + ": " + label;
      a.appendChild(mk("span", "", glyph));
      a.appendChild(mk("span", "pp-nav-tip", label));
      return wire(a);
    }
    var pBtn = side("pp-nav-prev", "\u2039", prevHref, prev.label, "Previous card");
    var nBtn = side("pp-nav-next", "\u203A", nextHref, next.label, "Next card");

    // Desktop top pill: ← Gallery · 45 / 100
    var top = mk("nav", "pp-nav pp-nav-top");
    top.setAttribute("aria-label", "Gallery navigation");
    var g1 = mk("a", "", "\u2190 Gallery"); g1.href = "../index.html";
    top.appendChild(wire(g1));
    top.appendChild(mk("span", "pp-nav-sep", "\u00B7"));
    top.appendChild(mk("span", "pp-nav-count", (i + 1) + " / " + n));
    wire(top);

    // Compact top bar: ‹ Prev · 45 / 100 · Gallery · Next ›
    var bar = mk("nav", "pp-nav pp-nav-bar");
    bar.setAttribute("aria-label", "Gallery navigation");
    var bp = mk("a", "pp-nav-bp", "\u2039 Prev"); bp.href = prevHref; bp.setAttribute("aria-label", "Previous card: " + prev.label);
    var bn = mk("a", "pp-nav-bn", "Next \u203A"); bn.href = nextHref; bn.setAttribute("aria-label", "Next card: " + next.label);
    var bg = mk("a", "pp-nav-gal", "Gallery"); bg.href = "../index.html";
    bar.appendChild(wire(bp));
    bar.appendChild(mk("span", "pp-nav-count", (i + 1) + " / " + n));
    bar.appendChild(wire(bg));
    bar.appendChild(wire(bn));
    wire(bar);

    document.body.appendChild(pBtn);
    document.body.appendChild(nBtn);
    document.body.appendChild(top);
    document.body.appendChild(bar);

    // Decide compact vs side layout: compact when narrow, or when a side arrow
    // would overlap the card (e.g. tablets / small laptops).
    var stage = document.querySelector(".stage") || document.getElementById("card");
    function layout() {
      var root = document.documentElement;
      var compact = window.innerWidth <= 640;
      if (!compact && stage) {
        var was = root.classList.contains("pp-nav-compact");
        if (was) root.classList.remove("pp-nav-compact");
        var r = stage.getBoundingClientRect();
        var need = 52 + 14 + 12; // arrow + edge gap + breathing room
        if (r.width && (r.left < need || (window.innerWidth - r.right) < need)) compact = true;
        // Short, wide windows: if the card reaches the very top, keep the Gallery pill off it.
        if (!compact && r.width && r.top < 44 && r.left < 190) compact = true;
      }
      root.classList.toggle("pp-nav-compact", compact);
    }
    layout();
    window.addEventListener("resize", layout);
    window.addEventListener("orientationchange", layout);
    if (window.ResizeObserver && stage) { try { new ResizeObserver(layout).observe(stage); } catch (e) {} }

    // Keyboard: ← prev, → next, Esc gallery
    document.addEventListener("keydown", function (e) {
      if (e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey) return;
      var t = e.target;
      if (t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName || ""))) return;
      if (e.key === "ArrowLeft") { e.preventDefault(); location.href = prevHref; }
      else if (e.key === "ArrowRight") { e.preventDefault(); location.href = nextHref; }
      else if (e.key === "Escape") { e.preventDefault(); location.href = "../index.html"; }
    });

    // Warm the neighbouring pages for snappy navigation.
    try {
      [prevHref, nextHref].forEach(function (h) { var l = document.createElement("link"); l.rel = "prefetch"; l.href = h; document.head.appendChild(l); });
    } catch (e) {}
  }
})();
