#!/usr/bin/env python3
"""Usage: python3 add_card.py [/path/Card.html ...]  -> copies cards (byte-identical), adds Download card + Copy link buttons to cards/*.html (idempotent), rebuilds thumbs + index.html.
Then: git add -A && git commit -m 'add card' && git push"""
import sys,os,re,base64,shutil,io,html
from PIL import Image
D=os.path.dirname(os.path.abspath(__file__))
for p in sys.argv[1:]:
    shutil.copyfile(p,os.path.join(D,'cards',os.path.basename(p)))
    src=os.path.dirname(os.path.dirname(os.path.abspath(p)))  # new-style card: also copy its portrait + shared back + thumb
    for rel in re.findall(r'src="\.\./((?:portraits|assets)/[^"]+)"',open(p).read())+['thumbs/'+os.path.basename(p)[:-5]+'.jpg']:
        if os.path.exists(os.path.join(src,rel)) and not os.path.exists(os.path.join(D,rel)):
            os.makedirs(os.path.dirname(os.path.join(D,rel)),exist_ok=True);shutil.copyfile(os.path.join(src,rel),os.path.join(D,rel))
# --- Download card + Copy link buttons (2026-12-11) -------------------------------------------
# Adds a small action bar under the hint line of every cards/*.html, regular and special alike.
# Idempotent (marker id="pp-actions"); never raises, so a problem here can never block publishing.
PP_MARK='id="pp-actions"'
PP_SNIPPET=r'''
<style id="pp-actions-css">
  .pp-actions{display:flex;flex-wrap:wrap;justify-content:center;gap:8px;margin:0;padding:0}
  @media (max-height:820px){body:has(.stage) .pp-actions{margin-top:-8px;margin-bottom:-10px}
    body:has(.stage) .pp-actions button{height:28px}}
  .pp-actions button{appearance:none;-webkit-appearance:none;cursor:pointer;border:1px solid rgba(232,197,106,.7);
    background:linear-gradient(180deg,rgba(48,36,18,.92),rgba(20,14,10,.92));color:#e8c56a;
    font:600 11.5px/1 "Avenir Next","Segoe UI",system-ui,sans-serif;letter-spacing:.08em;text-transform:uppercase;
    padding:0 14px;height:32px;border-radius:999px;box-shadow:0 4px 14px rgba(0,0,0,.35);white-space:nowrap}
  .pp-actions button:active{transform:translateY(1px)}
  .pp-actions button[disabled]{opacity:.6;cursor:default}
</style>
<div class="pp-actions" id="pp-actions">
  <button type="button" id="pp-download">Download card</button>
  <button type="button" id="pp-copy">Copy link</button>
</div>
<script id="pp-actions-js">
(function () {
  var dl = document.getElementById("pp-download");
  var cp = document.getElementById("pp-copy");
  if (!dl || !cp) return;

  function flash(btn, text, ms) {
    var old = btn.getAttribute("data-pp-label") || btn.textContent;
    btn.setAttribute("data-pp-label", old);
    btn.textContent = text;
    clearTimeout(btn._ppT);
    btn._ppT = setTimeout(function () { btn.textContent = old; btn.disabled = false; }, ms || 1800);
  }

  function blobToDataURL(blob) {
    return new Promise(function (resolve, reject) {
      var fr = new FileReader();
      fr.onload = function () { resolve(fr.result); };
      fr.onerror = function () { reject(fr.error); };
      fr.readAsDataURL(blob);
    });
  }

  var cache = {};
  function toDataURL(url) {
    if (!url || /^data:/i.test(url) || /^blob:/i.test(url)) return Promise.resolve(url);
    var abs = new URL(url, document.baseURI).href;
    if (!cache[abs]) {
      cache[abs] = fetch(abs).then(function (r) {
        if (!r.ok) throw new Error("HTTP " + r.status + " for " + abs);
        return r.blob();
      }).then(blobToDataURL);
    }
    return cache[abs];
  }

  function inlineCssUrls(css) {
    var re = /url\(\s*(['"]?)([^'")]+)\1\s*\)/g, jobs = [], m;
    while ((m = re.exec(css))) {
      (function (whole, raw) {
        var u = raw.trim();
        if (!u || u.charAt(0) === "#" || u.slice(0, 3).toLowerCase() === "%23" || /^data:/i.test(u)) return;
        jobs.push(toDataURL(u).then(function (d) { return [whole, 'url("' + d + '")']; }, function () { return null; }));
      })(m[0], m[2]);
    }
    return Promise.all(jobs).then(function (pairs) {
      pairs.forEach(function (p) { if (p) css = css.split(p[0]).join(p[1]); });
      return css;
    });
  }

  function fileName() {
    var n = "";
    try { n = decodeURIComponent((location.pathname.split("/").pop() || "")); } catch (e) { n = location.pathname.split("/").pop() || ""; }
    n = n.replace(/\.html?$/i, "");
    if (!n) n = (document.title || "card").trim();
    return n.replace(/[\\/:*?"<>|]+/g, "-") + ".html";
  }

  function buildOfflineHTML() {
    var root = document.documentElement.cloneNode(true);
    var liveImgs = Array.prototype.slice.call(document.querySelectorAll("img"));
    var cloneImgs = Array.prototype.slice.call(root.querySelectorAll("img"));
    var jobs = [];
    liveImgs.forEach(function (img, i) {
      var src = img.getAttribute("src") || img.currentSrc || "";
      var c = cloneImgs[i];
      if (!c) return;
      c.removeAttribute("srcset");
      jobs.push(toDataURL(src).then(function (d) { c.setAttribute("src", d); }));
    });
    Array.prototype.forEach.call(root.querySelectorAll("source[srcset]"), function (s) { s.removeAttribute("srcset"); });
    Array.prototype.forEach.call(root.querySelectorAll("style"), function (st) {
      jobs.push(inlineCssUrls(st.textContent).then(function (css) { st.textContent = css; }));
    });
    Array.prototype.forEach.call(root.querySelectorAll("[style]"), function (el) {
      jobs.push(inlineCssUrls(el.getAttribute("style")).then(function (css) { el.setAttribute("style", css); }));
    });
    return Promise.all(jobs).then(function () {
      Array.prototype.forEach.call(root.querySelectorAll("#pp-actions, #pp-actions-css, #pp-actions-js"), function (el) {
        if (el.parentNode) el.parentNode.removeChild(el);
      });
      var cards = root.querySelectorAll(".card");
      Array.prototype.forEach.call(cards, function (c) {
        c.classList.remove("flipped");
        c.removeAttribute("style");
      });
      // drop the marker comment
      var walker = document.createTreeWalker(root, NodeFilter.SHOW_COMMENT, null, false), drop = [], node;
      while ((node = walker.nextNode())) { if (/pp-actions/.test(node.nodeValue || "")) drop.push(node); }
      drop.forEach(function (n) { n.parentNode.removeChild(n); });
      var dt = document.doctype;
      var pre = dt ? "<!DOCTYPE " + dt.name + (dt.publicId ? ' PUBLIC "' + dt.publicId + '"' : "") + (!dt.publicId && dt.systemId ? " SYSTEM" : "") + (dt.systemId ? ' "' + dt.systemId + '"' : "") + ">\n" : "<!DOCTYPE html>\n";
      return pre + root.outerHTML;
    });
  }

  dl.addEventListener("click", function () {
    dl.disabled = true;
    buildOfflineHTML().then(function (htmlText) {
      var blob = new Blob([htmlText], { type: "text/html;charset=utf-8" });
      var url = URL.createObjectURL(blob);
      var a = document.createElement("a");
      a.href = url;
      a.download = fileName();
      a.style.display = "none";
      document.body.appendChild(a);
      a.click();
      setTimeout(function () { document.body.removeChild(a); URL.revokeObjectURL(url); }, 4000);
      flash(dl, "Saved!", 1800);
    }).catch(function (err) {
      if (window.console) console.warn("Download card failed:", err);
      flash(dl, "Try again", 2200);
    });
  });

  function fallbackCopy(text) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.top = "0";
    ta.style.left = "0";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    ta.setSelectionRange(0, text.length);
    var ok = false;
    try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
    document.body.removeChild(ta);
    return ok;
  }

  cp.addEventListener("click", function () {
    var link = window.location.href;
    var done = function (ok) { flash(cp, ok ? "Copied!" : "Copy failed", 1800); };
    if (navigator.clipboard && navigator.clipboard.writeText && window.isSecureContext) {
      navigator.clipboard.writeText(link).then(function () { done(true); }, function () { done(fallbackCopy(link)); });
    } else {
      done(fallbackCopy(link));
    }
  });
})();
</script>
'''
def pp_inject_actions():
    cdir=os.path.join(D,'cards')
    if not os.path.isdir(cdir): return
    for f in sorted(os.listdir(cdir)):
        if not f.endswith('.html'): continue
        fp=os.path.join(cdir,f)
        try:
            s=open(fp,encoding='utf-8').read()
            if PP_MARK in s: continue
            i=s.rfind('</body>')
            if i<0: i=s.rfind('</BODY>')
            if i<0:
                print('pp-actions: no </body> in',f,'- skipped',file=sys.stderr); continue
            new=s[:i]+PP_SNIPPET+'\n'+s[i:]
            tmp=fp+'.bak-pp'
            with open(tmp,'w',encoding='utf-8') as fh: fh.write(new)
            shutil.copymode(fp,tmp); os.replace(tmp,fp)
        except Exception as e:
            print('pp-actions: could not add buttons to',f,':',e,file=sys.stderr)
            try:
                if os.path.exists(fp+'.bak-pp'): os.remove(fp+'.bak-pp')
            except Exception: pass
try: pp_inject_actions()
except Exception as e: print('pp-actions: skipped:',e,file=sys.stderr)
# --- Prev/Next gallery navigation (POK-35, 2026-12-12) ------------------------------------------
# Elizabeth asked for forward/back arrows between cards. Every cards/*.html loads ../nav.js, which
# draws the Prev/Next/Gallery controls in the gallery order of index.html. Idempotent (marker 'nav.js'):
# re-adds the tag if a card is re-copied from a source without it (e.g. a held special). Never raises.
NAV_TAG='<script src="../nav.js?v=20261212" defer></script>'
def pp_inject_nav():
    cdir=os.path.join(D,'cards')
    if not os.path.isdir(cdir): return
    for f in sorted(os.listdir(cdir)):
        if not f.endswith('.html'): continue
        fp=os.path.join(cdir,f)
        try:
            s=open(fp,encoding='utf-8').read()
            if 'nav.js' in s: continue
            i=s.rfind('</body>')
            if i<0: i=s.rfind('</BODY>')
            if i<0: continue
            tmp=fp+'.bak-nav'
            with open(tmp,'w',encoding='utf-8') as fh: fh.write(s[:i]+NAV_TAG+'\n'+s[i:])
            shutil.copymode(fp,tmp); os.replace(tmp,fp)
        except Exception as e:
            print('nav: could not wire',f,':',e,file=sys.stderr)
try: pp_inject_nav()
except Exception as e: print('nav: skipped:',e,file=sys.stderr)
# ---------------------------------------------------------------------------------------------
# --- 480x480 center-cropped square thumbnails + cache-buster (2026-12-12) -------------------------
THUMB_V='20261212f'  # bump when thumbnails change so phones/CDN refetch
def _card_art_path(s):
    """Displayed art for a card: composites/ artbg if it exists on disk, else the main portrait."""
    for pat in (r'<img class="artbg" src="\.\./(composites/[^"]+)"', r'<img src="\.\./(portraits/[^"]+)"'):
        mm=re.search(pat,s)
        if mm and os.path.exists(os.path.join(D,mm.group(1))): return os.path.join(D,mm.group(1))
    return None
def make_thumb(n,s,t,m):
    """Ensure thumbs/<n>.jpg exists and is exactly 480x480 (center-crop square, LANCZOS, q88)."""
    try:
        if os.path.exists(t) and Image.open(t).size==(480,480): return
    except Exception: pass
    im=None
    a=_card_art_path(s)
    if a: im=Image.open(a).convert('RGB')
    elif m: im=Image.open(io.BytesIO(base64.b64decode(m.group(1)))).convert('RGB')
    if im is None: print('thumb: no art for',n,file=sys.stderr); return
    w,h=im.size; k=min(w,h); l,tp=(w-k)//2,(h-k)//2
    im.crop((l,tp,l+k,tp+k)).resize((480,480),Image.LANCZOS).save(t,'JPEG',quality=88)
items=[]
# --- Employee-number gallery order + thumbnail labels (2026-12-12) --------------------------------
# Elizabeth (2026-12-12): ALL cards, regulars and specials alike, sort by employee number ascending and
# are inserted where they belong as new cards arrive. Each thumbnail is labeled with just "No. 0XX".
# Numbered cards: (0, number, slug). Cards with no "No. 0XX" badge: (1, 0, slug), i.e. at the end, A-Z.
# Bonus cards (Rule B, same employee number) sit next to each other, tie-broken by slug.
# The old opener/finale pinning (_ORD: Professor first, finale last) is removed.
_DEX_RE=re.compile(r'<span[^>]*\bclass="[^"]*\bdexnum\b[^"]*"[^>]*>\s*No\.\s*(\d+)\s*</span>',re.I)
def dex_number(f):
    """(int, label) from the card's gold 'No. 0XX' pill in cards/<f>, or (None, None) if absent/unreadable."""
    try:
        s=open(os.path.join(D,'cards',f),encoding='utf-8',errors='ignore').read()
        m=_DEX_RE.search(s)
        if not m: return None,None
        num=int(m.group(1))
        return num,f'No. {num:03d}'
    except Exception as e:
        print('dexnum-sort: could not read number from',f,':',e,file=sys.stderr); return None,None
def _sort_key(f):
    num,_=dex_number(f)
    return (1,0,f) if num is None else (0,num,f)
for f in sorted(os.listdir(os.path.join(D,'cards')),key=_sort_key):
    if not f.endswith('.html'): continue
    n=f[:-5]; s=open(os.path.join(D,'cards',f),encoding='utf-8',errors='ignore').read()
    m=re.search(r'class="art">\s*<img src="data:image/\w+;base64,([^"]+)"',s) or re.search(r'data:image/\w+;base64,([^"\')]+)',s)
    t=os.path.join(D,'thumbs',n+'.jpg')
    make_thumb(n,s,t,m)
    items.append((n,dex_number(f)[1]))
cards=''.join(f'<a class="c" href="cards/{html.escape(n)}.html"><img src="thumbs/{html.escape(n)}.jpg?v={THUMB_V}" alt="{html.escape((lab+" — " if lab else "")+n.replace("-"," "))}" loading="lazy"><span>{html.escape(lab or n.replace("-"," "))}</span></a>' for n,lab in items) or '<p style="grid-column:1/-1;text-align:center;opacity:.8;font-size:1rem;padding:40px 0">Cards are being caught… check back soon!</p>'
open(os.path.join(D,'index.html'),'w').write(f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>TEC Company Pokedex - Circa 2026</title>
<style>body{{margin:0;font-family:system-ui,sans-serif;background:#12101c;color:#f3eefc}}header{{padding:20px 16px 8px;text-align:center}}h1{{font-size:1.4rem;margin:0 0 6px}}p{{margin:0;opacity:.7;font-size:.85rem}}
.g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:14px;padding:16px;max-width:1000px;margin:auto}}
.c{{display:block;background:linear-gradient(160deg,#2b2347,#1a1530);border-radius:14px;overflow:hidden;text-decoration:none;color:inherit;box-shadow:0 4px 14px #0008}}.c img{{width:100%;aspect-ratio:1;object-fit:cover;display:block}}.c span{{display:block;padding:8px;text-align:center;font-weight:700}}</style></head>
<body><header><h1>TEC Company Pokedex - Circa 2026</h1><p>A private trainer gift. Not official Pokémon. Tap a card to open it.</p></header><main class="g">{cards}</main></body></html>''')
print('cards:',[(lab or n.replace('-',' '),n+'.html') for n,lab in items])
