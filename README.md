# paver-patterns

Pattern generation and analysis for modular paver systems.

## Goal

Generate buildable repeating pattern candidates for paver product families, then score them for:

- pattern quality
- repeat size
- pallet alignment / material efficiency

## Product families

V1 targets two main families:

- coursed systems (same width, varying lengths)
- modular systems (dimensions fit a clean module grid)

## Tech

- Python
- uv
- Pydantic
- Typer
- Pytest

## Development

```bash
uv sync
uv run pytest
```
