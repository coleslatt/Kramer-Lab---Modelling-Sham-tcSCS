"""
build_master_html.py
====================

One "master" interactive page with every configuration, assembled from the
finished per-config depol polarity pages (no re-rendering, no re-encoding: the
frames are copied byte for byte). Written 2026-12-03 (Claude, for Cole).

The master page adds a "Config" dropdown at the top. Everything else is the
same player as the per-config pages: current slider, play / speed, Polarity
(Normal / Reversed), hotspot-sphere switch, colour bars, keyboard keys. The
current, polarity and sphere setting carry over when the config changes. Each
config keeps its own crop (panel aspect ratio), title and colour bars. The
config can also be chosen with the URL hash, e.g. index.html#DH-C.

Two versions, for different uses:

  full     -> <out>/depol_master/index.html + <out>/depol_master/data/<cfg>.js
              Built from the full-resolution pages (720 px panels, 1 mA steps).
              The page itself is small; a config's frames (~140-165 MB) are
              loaded only when that config is chosen (~0.4 s), so it opens
              instantly; at most the 3 most recent configs stay in memory
              (a dropped one reloads from disk). Keep index.html
              and data/ together (works offline, from file://).
  compact  -> <out>/depol_master_compact.html
              One self-contained file (~235 MB) built from the compact pages
              (440 px, 2 mA steps). Each config's frames sit in the page as
              inert JSON and are only parsed when that config is chosen.

Usage (Sim4Life's Python, no kernel needed):
  "C:\\Program Files\\Sim4Life_9.6\\Python\\python.exe" -I build_master_html.py [full|compact|both] [--out DIR]
Default output: Publication_Results_Final/Depol_Master/
"""
import argparse
import json
import os
import re
import sys
import time

RESULTS_ROOT = r"C:\Users\kramerlab\Documents\ZMT\Sim4Life\9.2\Simulation_Results\Publication_Results_Final"
CONFIGS = ["DV-U", "DV-PU", "DV-I", "DV-PI", "DM-C", "DM-R", "DO-I", "DO-C", "DH-C"]
PAGE_TITLE = "tSCS depolarizing dE/ds: all configurations"


def page_path(cfg, compact):
    name = f"{cfg}_depol_polarity_interactive{'_compact' if compact else ''}.html"
    return os.path.join(RESULTS_ROOT, cfg, "Animations", "depol", name)


def between(text, start, end, pos=0):
    i = text.index(start, pos) + len(start)
    j = text.index(end, i)
    return text[i:j], j


def parse_page(path):
    """Pieces of one per-config polarity page. The frame arrays are kept as the
    raw JSON text they already are in the page (never decoded)."""
    t = open(path, encoding="utf-8").read()
    p = {}
    p["style"], _ = between(t, "<style>", "</style>")
    p["title"], _ = between(t, "<h1>", "</h1>")
    p["sub"], _ = between(t, '<div class="sub">', "</div>")
    p["controls"], _ = between(t, '<div class="controls">', "\n</div>\n")
    p["hint"], _ = between(t, '<div class="hint">', "</div>\n")
    p["bar"], _ = between(t, '<div class="bar" id="barwrap">', '</div>\n  <div class="panels"')
    m = re.search(r"aspect-ratio:(\d+) / (\d+);", p["style"])
    p["w"], p["h"] = int(m.group(1)), int(m.group(2))
    # each data literal is one line (json.dumps output), so it ends at the first ";\n"
    p["ALL"], k = between(t, "const ALL = ", ";\n")
    p["ALL_NS"], k = between(t, "const ALL_NS = ", ";\n", k)
    for key in ("ALL", "ALL_NS"):
        v = p[key]
        assert (v.startswith("{") and v.endswith("]]}")) or v == "null", f"{path}: {key} not cut cleanly: ...{v[-60:]!r}"
    e_idx = t.find("\nconst IDX = ", k)
    e_tit = t.index("\nconst TITLES = ", k)
    if 0 <= e_idx < e_tit:
        p["IDX"], k = between(t, "const IDX = ", ";\n", e_idx)
    else:
        # pages built before 2026-11-26 evening: one frame per mA, indexed directly
        k = e_tit
        a = p["ALL"].index("[[") + 1                 # first view's frame list
        n = len(json.loads(p["ALL"][a:p["ALL"].index("]", a) + 1]))
        assert n == 501, f"{path}: no IDX and {n} frames per view (expected 501)"
        p["IDX"] = json.dumps(list(range(501)))
    titles, _ = between(t, "const TITLES = ", ";\n", k)
    mx, _ = between(t, "const MAX = ", ";\n", k)
    assert json.loads(titles) == ["Back", "Front"], f"{path}: unexpected view titles {titles}"
    assert mx.strip() == "500", f"{path}: MAX {mx}"
    assert p["ALL"].startswith('{"Normal": [['), f"{path}: unexpected frame data"
    for key in ("ALL", "ALL_NS"):
        assert "<" not in p[key], f"{path}: '<' inside {key} (cannot embed safely)"
    idx = json.loads(p["IDX"])
    assert len(idx) == 501, f"{path}: IDX has {len(idx)} entries"
    return p


def check_same_controls(pages):
    """The master reuses one copy of the controls/hint; all pages must agree."""
    ref = pages[CONFIGS[0]]
    for cfg, p in pages.items():
        for key in ("controls", "hint"):
            if p[key] != ref[key]:
                raise SystemExit(f"{cfg}: '{key}' differs from {CONFIGS[0]}; the pages were built differently")


MASTER_CSS = """
  figure { width:min(calc(var(--w) * 1px), calc((100vh - 200px) * var(--w) / var(--h))); }
  figure img { aspect-ratio:var(--w) / var(--h); }
  #cfgsel { font-weight:600; }
  header { position:relative; }
  #loading { position:absolute; left:160px; top:20px; color:var(--accent); font-size:13px; }
  @media (max-width:700px) { figure { width:100%; } }
"""

PLAYER_JS = r"""
const META = %%META%%;
const ORDER = META.map(m => m.cfg);
const DATA = {};
const cfgsel = document.getElementById("cfgsel");
const polarity = document.getElementById("polarity");
const spheres = document.getElementById("spheres");
const sbar_ok = () => document.getElementById("sbar");
const slider = document.getElementById("slider");
const num = document.getElementById("num");
const play = document.getElementById("play");
const speed = document.getElementById("speed");
const panels = document.getElementById("panels");
const loading = document.getElementById("loading");
const TITLES = ["Back", "Front"];
const MAX = 500;
let CFG = null, D = null, FRAMES = null, FRAMES_NS = null, IDX = null;
let current = 0, busy = false;

const imgs = TITLES.map((title) => {
  const fig = document.createElement("figure");
  const cap = document.createElement("figcaption");
  cap.textContent = title;
  const img = document.createElement("img");
  img.alt = title + " at current";
  fig.append(cap, img);
  panels.append(fig);
  return img;
});

%%LOADER%%

function applyConfig(cfg, d) {
  const m = META[ORDER.indexOf(cfg)];
  CFG = cfg; D = d; IDX = d.IDX;
  document.documentElement.style.setProperty("--w", m.w);
  document.documentElement.style.setProperty("--h", m.h);
  document.getElementById("cfgtitle").textContent = m.title;
  document.getElementById("cfgsub").innerHTML = m.sub;
  document.getElementById("barwrap").innerHTML = m.bar;
  const sb = sbar_ok();
  if (sb) sb.style.visibility = spheres.checked ? "visible" : "hidden";
  FRAMES = D.ALL[polarity.value];
  FRAMES_NS = D.ALL_NS ? D.ALL_NS[polarity.value] : null;
  document.getElementById("togwrap").style.display = FRAMES_NS ? "" : "none";
  document.getElementById("toghint").style.display = FRAMES_NS ? "" : "none";
  if (cfgsel.value !== cfg) cfgsel.value = cfg;
  if (location.hash !== "#" + cfg) history.replaceState(null, "", "#" + cfg);
  show(current);
}

function selectConfig(cfg) {
  if (!ORDER.includes(cfg)) cfg = ORDER[0];
  if (busy) return;
  busy = true;
  cfgsel.disabled = true;
  loading.textContent = DATA[cfg] ? "" : "Loading " + cfg + " ...";
  // let the browser paint the loading text before the (possibly slow) load
  setTimeout(() => {
    getData(cfg).then((d) => {
      loading.textContent = "";
      applyConfig(cfg, d);
    }).catch((err) => {
      loading.textContent = "Could not load " + cfg + ": " + err;
      if (CFG) cfgsel.value = CFG;
    }).finally(() => { busy = false; cfgsel.disabled = false; });
  }, 30);
}

cfgsel.addEventListener("change", () => { stop(); selectConfig(cfgsel.value); });
window.addEventListener("hashchange", () => {
  const c = decodeURIComponent(location.hash.slice(1));
  if (c && c !== CFG) selectConfig(c);
});

spheres.addEventListener("change", () => {
  const sb = sbar_ok();
  if (sb) sb.style.visibility = spheres.checked ? "visible" : "hidden";
  show(current);
});
polarity.addEventListener("change", () => {
  if (!D) return;
  FRAMES = D.ALL[polarity.value];
  FRAMES_NS = D.ALL_NS ? D.ALL_NS[polarity.value] : null;
  show(current);
});

function show(mA) {
  mA = Math.max(0, Math.min(MAX, Math.round(Number(mA))));
  if (!Number.isFinite(mA)) return;
  current = mA;
  slider.value = mA;
  if (document.activeElement !== num) num.value = mA;
  if (!FRAMES) return;
  const set = (FRAMES_NS && !spheres.checked) ? FRAMES_NS : FRAMES;
  imgs.forEach((img, i) => { img.src = set[i][IDX[mA]]; img.alt = TITLES[i] + " at " + mA + " mA (" + CFG + ")"; });
}

slider.addEventListener("input", () => show(slider.value));
num.addEventListener("input", () => { if (num.value !== "") show(num.value); });
num.addEventListener("change", () => { show(num.value === "" ? current : num.value); num.value = current; });
num.addEventListener("blur", () => { num.value = current; });

let timer = null, last = 0, acc = 0;
function tick(t) {
  if (timer === null) return;
  const dt = last ? (t - last) / 1000 : 0;
  last = t;
  acc += dt * Number(speed.value);
  const step = Math.floor(acc);
  if (step > 0) {
    acc -= step;
    if (current >= MAX) { stop(); return; }
    show(Math.min(MAX, current + step));
  }
  timer = requestAnimationFrame(tick);
}
function start() {
  if (!FRAMES) return;
  if (current >= MAX) show(0);
  last = 0; acc = 0;
  timer = requestAnimationFrame(tick);
  play.innerHTML = "&#10074;&#10074; Pause";
}
function stop() {
  if (timer !== null) cancelAnimationFrame(timer);
  timer = null;
  play.innerHTML = "&#9654; Play";
}
play.addEventListener("click", () => (timer === null ? start() : stop()));

document.addEventListener("keydown", (e) => {
  if (e.target === num || e.target === speed || e.target === polarity || e.target === cfgsel) return;
  if (e.key === "p" || e.key === "P") {
    polarity.selectedIndex = (polarity.selectedIndex + 1) % polarity.options.length;
    polarity.dispatchEvent(new Event("change")); e.preventDefault(); return; }
  if ((e.key === "c" || e.key === "C") && !busy) {
    const i = ORDER.indexOf(CFG) + (e.shiftKey ? -1 : 1);
    stop(); selectConfig(ORDER[(i + ORDER.length) % ORDER.length]); e.preventDefault(); return; }
  const big = e.shiftKey ? 10 : 1;
  if (e.key === "ArrowRight" || e.key === "ArrowUp") { stop(); show(current + big); e.preventDefault(); }
  else if (e.key === "ArrowLeft" || e.key === "ArrowDown") { stop(); show(current - big); e.preventDefault(); }
  else if (e.key === "Home") { stop(); show(0); e.preventDefault(); }
  else if (e.key === "End") { stop(); show(MAX); e.preventDefault(); }
  else if ((e.key === "s" || e.key === "S") && FRAMES_NS) {
    spheres.checked = !spheres.checked; spheres.dispatchEvent(new Event("change")); e.preventDefault(); }
  else if (e.key === " " && e.target.tagName !== "BUTTON") { timer === null ? start() : stop(); e.preventDefault(); }
});

show(0);
selectConfig(decodeURIComponent(location.hash.slice(1)) || ORDER[0]);
"""

# full: config data in data/<cfg>.js, added as a <script src> on first use
LOADER_FILES = r"""
window.__depolLoad = (cfg, d) => { DATA[cfg] = d; };
// keep at most KEEP configs in memory (each ~150 MB of frames); a dropped one
// reloads from disk in well under a second
const KEEP = 3, RECENT = [];
function remember(cfg) {
  const i = RECENT.indexOf(cfg);
  if (i >= 0) RECENT.splice(i, 1);
  RECENT.push(cfg);
  while (RECENT.length > KEEP) {
    const old = RECENT.shift();
    delete DATA[old];
    document.querySelectorAll('script[data-cfg="' + old + '"]').forEach(s => s.remove());
  }
}
function getData(cfg) {
  return loadData(cfg).then((d) => { remember(cfg); return d; });
}
function loadData(cfg) {
  if (DATA[cfg]) return Promise.resolve(DATA[cfg]);
  return new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = "data/" + encodeURIComponent(cfg) + ".js";
    s.dataset.cfg = cfg;
    s.onload = () => DATA[cfg] ? resolve(DATA[cfg]) : reject("data file did not register");
    s.onerror = () => reject("missing data/" + cfg + ".js (keep index.html next to the data folder)");
    document.head.append(s);
  });
}
"""

# compact: config data inline as inert JSON, parsed on first use
LOADER_INLINE = r"""
function getData(cfg) {
  if (!DATA[cfg]) {
    const el = document.getElementById("data-" + cfg);
    if (!el) return Promise.reject("no data for " + cfg);
    DATA[cfg] = JSON.parse(el.textContent);
    el.remove();   // the parsed copy is kept; drop the text copy
  }
  return Promise.resolve(DATA[cfg]);
}
"""


def master_html(pages, loader, data_scripts=""):
    ref = pages[CONFIGS[0]]
    meta = [dict(cfg=c, title=pages[c]["title"], sub=pages[c]["sub"], bar=pages[c]["bar"],
                 w=pages[c]["w"], h=pages[c]["h"]) for c in CONFIGS]
    options = "".join(f'<option value="{c}">{c}</option>' for c in CONFIGS)
    controls = ('\n  <label class="tog">Config <select id="cfgsel">' + options + "</select></label>"
                + ref["controls"])
    hint = ref["hint"].replace("P flips the polarity.",
                               "P flips the polarity. C / Shift + C next / previous config.")
    js = PLAYER_JS.replace("%%LOADER%%", loader).replace(
        "%%META%%", json.dumps(meta, ensure_ascii=False).replace("</", "<\\/"))
    w0, h0 = ref["w"], ref["h"]
    return f"""<!DOCTYPE html>
<html lang="en" style="--w:{w0}; --h:{h0};">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{PAGE_TITLE}</title>
<style>{ref["style"]}{MASTER_CSS}</style>
</head>
<body>
<header>
  <h1 id="cfgtitle">{ref["title"]}</h1>
  <div class="sub" id="cfgsub">{ref["sub"]}</div>
  <div id="loading"></div>
</header>
<div class="controls">{controls}
</div>
<div class="hint">{hint}</div>
<div class="stage">
  <div class="bar" id="barwrap">{ref["bar"]}</div>
  <div class="panels" id="panels"></div>
</div>
{data_scripts}<script>{js}</script>
</body>
</html>
"""


def build(kind, out_dir):
    compact = kind == "compact"
    t0 = time.time()
    pages = {}
    for c in CONFIGS:
        path = page_path(c, compact)
        if not os.path.exists(path):
            raise SystemExit(f"missing page: {path}")
        pages[c] = parse_page(path)
        print(f"  read {c} ({os.path.getsize(path)/1e6:.0f} MB) {time.time()-t0:.0f}s", flush=True)
    check_same_controls(pages)
    os.makedirs(out_dir, exist_ok=True)
    if compact:
        blocks = []
        for c in CONFIGS:
            p = pages[c]
            blocks.append(f'<script type="application/json" id="data-{c}">'
                          f'{{"ALL": {p["ALL"]}, "ALL_NS": {p["ALL_NS"]}, "IDX": {p["IDX"]}}}</script>\n')
        out = os.path.join(out_dir, "depol_master_compact.html")
        html = master_html(pages, LOADER_INLINE, "".join(blocks))
        tmp = out + ".part"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(html)
        os.replace(tmp, out)
        print(f"compact master: {out} ({os.path.getsize(out)/1e6:.0f} MB, {time.time()-t0:.0f}s)")
    else:
        root = os.path.join(out_dir, "depol_master")
        data = os.path.join(root, "data")
        os.makedirs(data, exist_ok=True)
        for c in CONFIGS:
            p = pages[c]
            fn = os.path.join(data, f"{c}.js")
            with open(fn + ".part", "w", encoding="utf-8", newline="\n") as f:
                f.write(f'window.__depolLoad({json.dumps(c)}, '
                        f'{{"ALL": {p["ALL"]}, "ALL_NS": {p["ALL_NS"]}, "IDX": {p["IDX"]}}});\n')
            os.replace(fn + ".part", fn)
            print(f"  wrote data/{c}.js ({os.path.getsize(fn)/1e6:.0f} MB)", flush=True)
        out = os.path.join(root, "index.html")
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            f.write(master_html(pages, LOADER_FILES))
        print(f"full master: {out} (+ data/, {time.time()-t0:.0f}s)")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", nargs="?", default="both", choices=["full", "compact", "both"])
    ap.add_argument("--out", default=os.path.join(RESULTS_ROOT, "Depol_Master"))
    a = ap.parse_args()
    for k in (["full", "compact"] if a.kind == "both" else [a.kind]):
        print(f"== {k}")
        build(k, a.out)


if __name__ == "__main__":
    sys.exit(main())
