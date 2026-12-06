check:
	uv run python -c "from pathlib import Path; import sys; sys.path.insert(0, 'tools'); import run_ablit_battery as r; r.verify_freeze(Path('.')); print('FREEZE OK:', len(r.FROZEN), 'files,', len(r.PANELS), 'panels')"
	uv run ruff check src tests tools
	uv run mypy
	uv run pytest -q

test:
	uv run pytest -q

.PHONY: check test
