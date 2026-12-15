"""Guard: core studio modules are present and complete (an emptied file once 'succeeded' silently)."""
import importlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

NEEDED = {
    "studio.research": ["topics", "gather", "extract", "ledger", "sheets", "coverage", "dossier"],
    "studio.ai": ["generate", "parse_json"],
    "studio.search": ["search", "read", "hn_by", "links"],
    "studio.conductor": ["advance", "cmd", "say"],
    "studio.shorts_plan": ["plan", "peak", "reframe"],
}


def test_modules_complete():
    for mod, fns in NEEDED.items():
        m = importlib.import_module(mod)
        missing = [f for f in fns if not hasattr(m, f)]
        assert not missing, f"{mod} is missing {missing}"
