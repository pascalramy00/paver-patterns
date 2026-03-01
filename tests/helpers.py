from __future__ import annotations

from pathlib import Path


TESTS_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = TESTS_ROOT.parent
FIXTURES = PROJECT_ROOT / "src" / "paver_patterns" / "catalog" / "fixtures"

MODULAR_FIXTURE = FIXTURES / "modular_demo_01.json"
COURSED_FIXTURE = FIXTURES / "coursed_demo_01.json"

MODULAR_SLUG = "modular-demo-01"
COURSED_SLUG = "coursed-demo-01"
