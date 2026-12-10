"""SRS9 navigation shim for the unchanged baseline driver (lib/browser.py).

From build 20261210-srs9-pilot-01 the student home page shows one main unit at a
time and opens on Unit 2, so the Unit 1 lessons the baseline studies have no
lesson circle on the page until the learner chooses Unit 1.  The baseline's
complete_lesson() then logs "no lesson circle" and studies nothing.

Loaded through PYTHONPATH (scripts run with python3 -I ignore it and do not use
the browser), this wraps complete_lesson() only: when the circle is missing it
clicks each main unit in turn, as a learner would, until the circle appears,
and then calls the original function unchanged.  No check, ledger entry,
reconciliation rule or assertion is altered.
"""
import importlib.abc, importlib.machinery, sys

def _patch(mod):
    orig = mod.complete_lesson

    def complete_lesson(pg, lid, ledger=None, max_s=240, log=print):
        sel = f'button.circle[data-lesson-id="{lid}"]'
        if not pg.locator(sel).count():
            units = pg.locator(".unit-item")
            for i in range(units.count()):
                units.nth(i).evaluate("e=>e.click()")
                pg.wait_for_timeout(800)
                if pg.locator(sel).count():
                    log("srs9 shim: chose main unit", i + 1, "for", lid)
                    break
        return orig(pg, lid, ledger, max_s, log)

    mod.complete_lesson = complete_lesson

class _Finder(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path, target=None):
        if name != "browser":
            return None
        sys.meta_path.remove(self)
        try:
            spec = importlib.machinery.PathFinder.find_spec(name, path)
        finally:
            sys.meta_path.insert(0, self)
        if spec is None:
            return None
        loader = spec.loader
        class _Loader(importlib.abc.Loader):
            def create_module(self, s):
                return loader.create_module(s)
            def exec_module(self, module):
                loader.exec_module(module)
                _patch(module)
        spec.loader = _Loader()
        return spec

sys.meta_path.insert(0, _Finder())
