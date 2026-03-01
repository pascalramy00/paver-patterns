from __future__ import annotations

from paver_patterns.application.inspect_product import inspect_product
from tests.helpers import (
    MODULAR_FIXTURE,
    COURSED_FIXTURE,
    MODULAR_SLUG,
    COURSED_SLUG,
)


def test_inspect_product_modular_demo() -> None:
    result = inspect_product(str(MODULAR_FIXTURE))

    assert result.slug == MODULAR_SLUG
    assert result.name
    assert result.engine == "modular"
    assert result.module_mm is not None
    assert result.module_mm > 0
    assert isinstance(result.notes, list)


def test_inspect_product_coursed_demo() -> None:
    result = inspect_product(str(COURSED_FIXTURE))

    assert result.slug == COURSED_SLUG
    assert result.name
    assert result.engine == "coursed"
    assert result.common_course_mm is not None
    assert result.common_course_mm > 0
    assert isinstance(result.notes, list)
