from __future__ import annotations

import json

import typer

from paver_patterns.catalog.loader import load_product_set
from paver_patterns.domain.analysis import analyze_product

app = typer.Typer()


@app.command()
def inspect(path: str) -> None:
    product = load_product_set(path)
    analysis = analyze_product(product)

    print(
        json.dumps(
            {
                "slug": product.slug,
                "name": product.name,
                "engine": analysis.engine.value,
                "common_course_mm": analysis.common_course_mm,
                "module_mm": analysis.module_mm,
                "notes": analysis.notes,
            },
            indent=2,
        )
    )
