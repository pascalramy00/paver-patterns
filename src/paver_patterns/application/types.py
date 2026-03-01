from __future__ import annotations

from pydantic import BaseModel, Field

from paver_patterns.engines.coursed.solver import (
    CoursedRowSolution,
    CoursedRowSolveBatch,
    CoursedSupertileSolution,
)
from paver_patterns.engines.modular.solver import (
    ModularSolveBatch,
    ModularSolveResult,
)
from paver_patterns.scoring.pattern_score import PatternScore


class InspectProductResult(BaseModel):
    slug: str
    name: str
    engine: str
    common_course_mm: int | None = None
    module_mm: int | None = None
    notes: list[str] = Field(default_factory=list)


class SolveModularOptions(BaseModel):
    product_path: str
    width_u: int = Field(gt=0)
    height_u: int = Field(gt=0)
    require_all_stones: bool = True
    svg_out: str | None = None
    tiles_x: int = Field(default=3, ge=1)
    tiles_y: int = Field(default=3, ge=1)
    scale: int = Field(default=60, ge=10)
    outline_stroke: int = Field(default=5, ge=1)
    max_solutions: int = Field(default=1, ge=1)


class SolveCoursedRowOptions(BaseModel):
    product_path: str
    row_length_mm: int = Field(gt=0)
    require_all_stones: bool = True
    max_solutions: int = Field(default=1, ge=1)


class SolveCoursedOptions(BaseModel):
    product_path: str
    row_length_mm: int = Field(gt=0)
    row_count: int = Field(gt=0)
    require_all_stones: bool = True
    max_row_solutions: int = Field(default=24, ge=1)
    svg_out: str | None = None
    tiles_x: int = Field(default=3, ge=1)
    tiles_y: int = Field(default=3, ge=1)
    scale: float = Field(default=0.2, gt=0)
    outline_stroke: int = Field(default=5, ge=1)


class ModularSolutionWithScore(BaseModel):
    solution: ModularSolveResult
    score: PatternScore


class ModularSolveResponse(BaseModel):
    result: ModularSolveResult
    score: PatternScore
    svg_out: str | None = None


class ModularSolveBatchResponse(BaseModel):
    batch: ModularSolveBatch
    ranked_solutions: list[ModularSolutionWithScore]
    svg_out: list[str] | None = None


class CoursedRowResponse(BaseModel):
    result: CoursedRowSolution


class CoursedRowBatchResponse(BaseModel):
    batch: CoursedRowSolveBatch


class CoursedSupertileResponse(BaseModel):
    result: CoursedSupertileSolution
    score: PatternScore
    svg_out: str | None = None
