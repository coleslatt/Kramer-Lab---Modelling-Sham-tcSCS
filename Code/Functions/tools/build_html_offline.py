"""
Build interactive current-slider pages OUTSIDE Sim4Life (no kernel needed), so the
kernel can go on rendering while pages encode.

python build_html_offline.py <config> [time_budget_s] [--anim NAME] [--out <path>]
                             [--polarity <reversed config>] [--title <page title>]

  <config>        e.g. "DV-I" (folder under Publication_Results_Final)
  --anim NAME     animation folder under <config>/Animations (default "master")
  --polarity CFG  build the Polarity page instead: <config> = "Normal",
                  CFG (e.g. "DV-I - Reversed") = "Reversed", same --anim
  --compact       with --polarity: small copy to send (< 30 MB): frame every 2 mA,
                  440 px panels, WebP quality 50 -> ..._polarity_interactive_compact.html
  time_budget_s   stop encoding after this many seconds (frames are cached in
                  Animations/<anim>/_interactive_cache/); rerun until it prints
                  "RESULT <path>" ("RESULT None" = not finished yet)

Default outputs:
  <config>/Animations/<anim>/<config>_<anim>_POSTtocheckcamP_vs_ANTtocheckcamPANT_interactive.html
  <config>/Animations/<anim>/<config>_<anim>_polarity_interactive.html      (--polarity)
The "Hotspot spheres" switch is added when <anim>-nospheres renders are complete.

Use Sim4Life's Python (it has PIL/numpy):
  "C:\\Program Files\\Sim4Life_9.6\\Python\\python.exe" -I build_html_offline.py DV-I --anim depol
run_visualization(..., html="offline") starts this for you in the background.
"""
import importlib, importlib.abc, importlib.machinery, os, sys
from unittest.mock import MagicMock
import numpy, PIL, PIL.Image  # load the real libraries before the stand-ins
try:
    import pandas
except ImportError:
    pass

VIEWS = ("POSTtocheckcamP", "ANTtocheckcamPANT")


def _stubbed(root):   # Sim4Life-only modules get harmless stand-ins
    if root.startswith("X") or root.startswith("s4l") or root in {"win32gui", "win32con", "win32api", "Functions"}:
        return True
    if root in sys.modules:
        return isinstance(sys.modules[root], MagicMock)
    if root in sys.builtin_module_names:
        return False
    return importlib.machinery.PathFinder.find_spec(root) is None


class _Stub(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, name, path, target=None):
        return importlib.machinery.ModuleSpec(name, self, is_package=True) if _stubbed(name.split(".")[0]) else None
    def create_module(self, spec):
        m = MagicMock(); m.__path__ = []; m.__name__ = spec.name; m.__spec__ = spec; return m
    def exec_module(self, m):
        pass


def _pop_opt(args, flag):
    if flag in args:
        i = args.index(flag)
        val = args[i + 1]
        del args[i:i + 2]
        return val
    return None


def _complete(dirs):
    return all(os.path.exists(os.path.join(d, "manifest.csv")) for d in dirs)


def main(argv):
    args = list(argv)
    out = _pop_opt(args, "--out")
    anim = _pop_opt(args, "--anim") or "master"
    polarity = _pop_opt(args, "--polarity")
    title = _pop_opt(args, "--title")
    compact = "--compact" in args
    if compact:
        args.remove("--compact")
    if not args:
        print(__doc__); return 2
    config = args[0]
    budget = float(args[1]) if len(args) > 1 else None

    funcs = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # ...\Functions
    base = os.path.dirname(funcs)                                         # ...\9.2
    sys.path.insert(0, funcs); sys.meta_path.insert(0, _Stub())
    import animation_stitch as st
    root = os.path.join(base, "Simulation_Results", "Publication_Results_Final")

    def dirs_for(cfg, name):
        folder = os.path.join(root, cfg, "Animations", name)
        return folder, [os.path.join(folder, v) for v in VIEWS]

    folder, dirs = dirs_for(config, anim)
    if not _complete(dirs):
        print(f"ERROR: no finished render in {dirs}"); return 1

    if polarity:
        _, rdirs = dirs_for(polarity, anim)
        if not _complete(rdirs):
            print(f"ERROR: no finished render in {rdirs}"); return 1
        variants = []
        for label, cfg, d in (("Normal", config, dirs), ("Reversed", polarity, rdirs)):
            _, nd = dirs_for(cfg, anim + "-nospheres")
            variants.append((label, d, nd if _complete(nd) else None))
        if out is None:
            out = os.path.join(folder, f"{config}_{anim}_polarity_interactive{'_compact' if compact else ''}.html")
        kw = dict(width=440, quality=50, step_mA=2) if compact else {}
        res = st.make_polarity_html(variants, list(VIEWS), titles=("Back", "Front"),
                                    out_path=out, time_budget_s=budget, page_title=title, **kw)
    else:
        if out is None:
            out = os.path.join(folder, f"{config}_{anim}_{'_vs_'.join(VIEWS)}_interactive.html")
        res = st.make_interactive_html(render_dirs=dirs, titles=("Back", "Front"), out_path=out,
                                       time_budget_s=budget, page_title=title)
    print("RESULT", res); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
