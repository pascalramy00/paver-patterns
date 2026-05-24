from __future__ import annotations

from dataclasses import dataclass

from ortools.sat.python import cp_model

from paver_patterns.domain.models import ProductSet
from paver_patterns.domain.modular_analysis import (
    ModularProductAnalysis,
    analyze_modular_product,
)
from paver_patterns.engines.modular.solver import (
    ModularPlacement,
    ModularSolveBatch,
    ModularSolveResult,
    _PlacementCandidate,
    _build_result,
    _enumerate_candidates,
)


class _SolutionCollector(cp_model.CpSolverSolutionCallback):
    def __init__(self, x_vars: list, max_solutions: int):
        super().__init__()
        self._x = x_vars
        self._max = max_solutions
        self.solutions: list[list[int]] = []

    def on_solution_callback(self) -> None:
        chosen = [i for i, v in enumerate(self._x) if self.Value(v)]
        self.solutions.append(chosen)
        if len(self.solutions) >= self._max:
            self.StopSearch()


def solve_modular_rectangles_cpsat(
    product: ProductSet,
    width_u: int,
    height_u: int,
    require_all_stones: bool = True,
    max_solutions: int = 8,
) -> ModularSolveBatch:
    analysis = analyze_modular_product(product)

    candidates, by_cell = _enumerate_candidates(analysis, width_u, height_u)

    if not candidates:
        raise ValueError(
            f"no valid tile placements for {width_u}x{height_u} board"
        )

    model = cp_model.CpModel()
    x = [model.NewBoolVar(f"x_{i}") for i in range(len(candidates))]  # type: ignore

    for cell_idx in range(width_u * height_u):
        candidates_for_cell = by_cell[cell_idx]
        if not candidates_for_cell:
            raise ValueError(f"cell {cell_idx} has no covering candidates")
        model.AddExactlyOne(x[i] for i in candidates_for_cell)  # type: ignore

    if require_all_stones:
        for stone in analysis.stones:
            stone_candidates = [
                i for i, c in enumerate(candidates) if c.stone_key == stone.key
            ]
            if stone_candidates:
                model.Add(sum(x[i] for i in stone_candidates) >= 1)  # type: ignore

    solver = cp_model.CpSolver()
    solver.parameters.enumerate_all_solutions = True

    collector = _SolutionCollector(x, max_solutions)
    status = solver.Solve(model, collector)

    if not collector.solutions:
        raise ValueError(f"no solution found for {width_u}x{height_u} board")

    solutions: list[ModularSolveResult] = []
    for chosen_indices in collector.solutions:
        usage_counts = {}
        for idx in chosen_indices:
            stone_key = candidates[idx].stone_key
            usage_counts[stone_key] = usage_counts.get(stone_key, 0) + 1

        result = _build_result(
            analysis=analysis,
            width_u=width_u,
            height_u=height_u,
            chosen=chosen_indices,
            placements=candidates,
            usage_counts=usage_counts,
            require_all_stones=require_all_stones,
        )
        result.notes.append("solver: cpsat exact-cover")
        solutions.append(result)

    return ModularSolveBatch(
        slug=analysis.slug,
        name=analysis.name,
        module_mm=analysis.module_mm,
        board_width_u=width_u,
        board_height_u=height_u,
        board_width_mm=width_u * analysis.module_mm,
        board_height_mm=height_u * analysis.module_mm,
        solution_count=len(solutions),
        solutions=solutions,
        notes=[],
    )


def solve_modular_rectangle_cpsat(
    product: ProductSet,
    width_u: int,
    height_u: int,
    require_all_stones: bool = True,
) -> ModularSolveResult:
    batch = solve_modular_rectangles_cpsat(
        product=product,
        width_u=width_u,
        height_u=height_u,
        require_all_stones=require_all_stones,
        max_solutions=1,
    )
    return batch.solutions[0]
