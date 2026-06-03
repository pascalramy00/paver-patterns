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
from paver_patterns.engines.modular.solver_wrapped import WrappedModularSolveResult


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
    pallet_waste_tolerance: float | None = Field(default=None, ge=0, le=100)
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
    pallet_waste_tolerance: float | None = Field(default=None, ge=0, le=100)
    max_solutions: int = Field(default=1, ge=1)


class SolveCoursedOptions(BaseModel):
    product_path: str
    row_length_mm: int = Field(gt=0)
    row_count: int = Field(gt=0)
    require_all_stones: bool = True
    max_row_solutions: int = Field(default=24, ge=1)
    pallet_waste_tolerance: float | None = Field(default=None, ge=0, le=100)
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


class SuggestModularDimensionsOptions(BaseModel):
    product_path: str
    max_suggestions: int = Field(default=12, ge=1)
    require_all_stones: bool = True
    min_width_u: int | None = Field(default=None, ge=1)
    min_height_u: int | None = Field(default=None, ge=1)
    prioritize_pallet_ratio: bool = False


class SuggestCoursedDimensionsOptions(BaseModel):
    product_path: str
    max_suggestions: int = Field(default=12, ge=1)
    require_all_stones: bool = True
    min_row_count: int = Field(default=1, ge=1)
    max_row_count: int | None = Field(default=None, ge=1)


class ModularDimensionSuggestion(BaseModel):
    width_u: int
    height_u: int
    board_width_mm: int
    board_height_mm: int
    area_u2: int
    score: float
    notes: list[str] = Field(default_factory=list)


class SuggestModularDimensionsResponse(BaseModel):
    slug: str
    name: str
    module_mm: int
    suggestions: list[ModularDimensionSuggestion]
    notes: list[str] = Field(default_factory=list)


class CoursedDimensionSuggestion(BaseModel):
    row_length_mm: int
    row_count: int
    total_height_mm: int
    area_mm2: int
    score: float
    notes: list[str] = Field(default_factory=list)


class SuggestCoursedDimensionsResponse(BaseModel):
    slug: str
    name: str
    course_height_mm: int
    suggestions: list[CoursedDimensionSuggestion]
    notes: list[str] = Field(default_factory=list)


class SearchModularPatternsOptions(BaseModel):
    product_path: str
    max_suggestions: int = Field(default=12, ge=1)
    max_results: int = Field(default=6, ge=1)
    require_all_stones: bool = True
    min_width_u: int | None = Field(default=None, ge=1)
    min_height_u: int | None = Field(default=None, ge=1)
    max_solutions_per_suggestion: int = Field(default=4, ge=1)
    pallet_waste_tolerance: float | None = Field(default=None, ge=0, le=100)
    svg_out_dir: str | None = None
    tiles_x: int = Field(default=3, ge=1)
    tiles_y: int = Field(default=3, ge=1)
    scale: int = Field(default=60, ge=10)
    outline_stroke: int = Field(default=5, ge=1)
    prioritize_pallet_ratio: bool = False


class SearchCoursedPatternsOptions(BaseModel):
    product_path: str
    max_suggestions: int = Field(default=12, ge=1)
    max_results: int = Field(default=6, ge=1)
    require_all_stones: bool = True
    min_row_count: int = Field(default=1, ge=1)
    max_row_count: int | None = Field(default=None, ge=1)
    max_row_solutions: int = Field(default=24, ge=1)
    pallet_waste_tolerance: float | None = Field(default=None, ge=0, le=100)
    svg_out_dir: str | None = None
    tiles_x: int = Field(default=3, ge=1)
    tiles_y: int = Field(default=3, ge=1)
    scale: float = Field(default=0.2, gt=0)
    outline_stroke: int = Field(default=5, ge=1)


class ModularSearchHit(BaseModel):
    suggestion: ModularDimensionSuggestion
    result: ModularSolveResult
    score: PatternScore
    svg_out: str | None = None


class CoursedSearchHit(BaseModel):
    suggestion: CoursedDimensionSuggestion
    result: CoursedSupertileSolution
    score: PatternScore
    svg_out: str | None = None


class SearchModularPatternsResponse(BaseModel):
    slug: str
    name: str
    module_mm: int
    suggestions_considered: int
    solved_count: int
    results: list[ModularSearchHit]
    gallery_out: str | None = None
    notes: list[str] = Field(default_factory=list)


class SearchCoursedPatternsResponse(BaseModel):
    slug: str
    name: str
    course_height_mm: int
    suggestions_considered: int
    solved_count: int
    results: list[CoursedSearchHit]
    gallery_out: str | None = None
    notes: list[str] = Field(default_factory=list)


class SolveModularWrappedOptions(BaseModel):
    product_path: str
    width_u: int = Field(gt=0)
    height_u: int = Field(gt=0)
    require_all_stones: bool = True
    pallet_waste_tolerance: float | None = Field(default=None, ge=0, le=100)
    svg_out: str | None = None
    tiles_x: int = Field(default=3, ge=1)
    tiles_y: int = Field(default=3, ge=1)
    scale: int = Field(default=60, ge=10)
    outline_stroke: int = Field(default=5, ge=1)
    max_solutions: int = Field(default=1, ge=1)


class ModularWrappedSolveResponse(BaseModel):
    result: WrappedModularSolveResult
    score: PatternScore
    svg_out: str | None = None


class SearchWrappedModularPatternsOptions(BaseModel):
    product_path: str
    max_suggestions: int = Field(default=12, ge=1)
    max_results: int = Field(default=6, ge=1)
    require_all_stones: bool = True
    min_width_u: int | None = Field(default=None, ge=1)
    min_height_u: int | None = Field(default=None, ge=1)
    max_solutions_per_suggestion: int = Field(default=4, ge=1)
    pallet_waste_tolerance: float | None = Field(default=None, ge=0, le=100)
    svg_out_dir: str | None = None
    tiles_x: int = Field(default=3, ge=1)
    tiles_y: int = Field(default=3, ge=1)
    scale: int = Field(default=60, ge=10)
    outline_stroke: int = Field(default=5, ge=1)
    prioritize_pallet_ratio: bool = False


class WrappedModularSearchHit(BaseModel):
    suggestion: ModularDimensionSuggestion
    result: WrappedModularSolveResult
    score: PatternScore
    svg_out: str | None = None


class SearchWrappedModularPatternsResponse(BaseModel):
    slug: str
    name: str
    module_mm: int
    suggestions_considered: int
    solved_count: int
    results: list[WrappedModularSearchHit]
    gallery_out: str | None = None
    notes: list[str] = Field(default_factory=list)


class SearchShearedPatternsOptions(BaseModel):
    product_path: str
    max_results: int = Field(default=4, ge=1)
    k_max: int = Field(default=12, ge=1)
    max_repeat_width_mm: int | None = None
    max_repeat_height_mm: int | None = None
    time_limit_sec: float = Field(default=30.0, gt=0)
    per_lattice_sec: float = Field(default=2.0, gt=0)
    require_shear: bool = True
    pallet_waste_tolerance: float | None = Field(default=None, ge=0, le=100)
    svg_out_dir: str | None = None
    tiles_x: int = Field(default=4, ge=1)
    tiles_y: int = Field(default=4, ge=1)
    scale: int = Field(default=60, ge=10)
    outline_stroke: int = Field(default=6, ge=0)


class SearchShearedPatternsResponse(BaseModel):
    slug: str
    name: str
    module_mm: int
    solved_count: int
    results: list  # list[ShearedSolveResult] — imported at runtime to avoid circular
    notes: list[str] = Field(default_factory=list)


class SearchPatternsOptions(BaseModel):
    product_path: str
    max_suggestions: int = Field(default=12, ge=1)
    max_results: int = Field(default=6, ge=1)
    require_all_stones: bool = True
    max_solutions_per_suggestion: int = Field(default=4, ge=1)
    max_row_solutions: int = Field(default=24, ge=1)
    svg_out_dir: str | None = None
    tiles_x: int = Field(default=3, ge=1)
    tiles_y: int = Field(default=3, ge=1)
    scale: int = Field(default=60, ge=10)
    outline_stroke: int = Field(default=5, ge=1)


class SearchPatternsResponse(BaseModel):
    slug: str
    name: str
    engine: str
    modular_wrapped: SearchWrappedModularPatternsResponse | None = None
    coursed: SearchCoursedPatternsResponse | None = None
    notes: list[str] = Field(default_factory=list)
