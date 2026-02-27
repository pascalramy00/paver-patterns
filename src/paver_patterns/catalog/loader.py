from __future__ import annotations

import json
from pathlib import Path

from paver_patterns.domain.models import ProductSet


def load_product_set(path: str | Path) -> ProductSet:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return ProductSet.model_validate(data)
