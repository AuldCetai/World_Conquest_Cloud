# Agent Instructions

## Scope

- The maintained application is [`world_conquest_v065/`](world_conquest_v065/).
- The workspace root also contains numbered ad hoc migration/release scripts and historical text outputs. Unless a task explicitly targets one of those scripts, do not treat it as main-product source.
- Prefer the existing release/baseline documentation over large-root code: [`README.txt`](world_conquest_v065/README.txt), [`CHANGELOG.txt`](world_conquest_v065/CHANGELOG.txt), [`MEMORY.md`](world_conquest_v065/MEMORY.md), and the matching `BASELINE_V*.json` / `VALIDATION_V*.txt` files.

## Architecture and entry points

- Run the game from `world_conquest_v065/` with `Run_World_Conquest_GL.bat` or the direct Python command documented in the README.
- Map editor: `Run_Map_Editor.bat`.
- Standalone renderer: `Run_New_Map_Renderer.bat --map <world_1400|north_america|japan_1400>`.
- Main sources: `world_conquest_v065_game.py`, `map_editor.py`, `core/`, `renderer_next/`, `data/`, `maps/`, `assets/`, `tests/`, and `tools/`.
- The product uses Tk for management/UI and a retained embedded ModernGL/Pyglet renderer for the map. Do not restore a Canvas runtime fallback or silently substitute one.
- Resolve files relative to `__file__`/product paths rather than assuming the process working directory.

## Validation

- Use the `unittest` suite, not pytest:
  - `cd world_conquest_v065 && python -m unittest discover -s tests -v`
  - Focus one test module with `python -m unittest discover -s tests -p test_<name>.py -v`
- The repository is Windows-first. Use the renderer virtual environment (`c:\Riski\.venv-renderer\`) for native Tk/GL checks; missing GUI dependencies are an environment failure, not a reason to add fallback behavior.
- For graphical changes, run the narrow relevant native/probe test and inspect the reported evidence. Report isolated/synthetic results as such; do not infer whole-game or turn-performance acceptance from smoke tests.
- Before release work, compile changed Python sources and run the relevant focused tests. In PowerShell, validate unittest failures with the process exit code and summary because native stderr may be treated as `NativeCommandError`.
- For renderer or map-workload changes, consult `PERFORMANCE_BASELINE.txt` and the current baseline/validation files. Do not raise graphics budgets or characterize a regression as improved without recorded measurements.

## Data and compatibility guards

- Preserve province/location IDs, ownership, links, coast/water data, capitals, demographics, markets, Areas/Regions, borders, caches, and save compatibility as one coordinated change.
- Structural geography, country/tag, province-count, province-ID, or save-schema changes require a new campaign and explicit migration/new-format handling. Never silently migrate old saves or copy live assets into a test-only cache.
- Check the current `save_format` in `BASELINE_V*.json` and the game source before changing serialization. Older indexed saves may be intentionally rejected.
- Custom configurations use `WC_WORLD_CONFIGURATION`; keep them isolated from maintained campaign data and saved campaigns.
- Keep `prototypes/religious_warfare/` isolated unless the task explicitly asks to integrate it.
- Treat `Legacy/`, `World_Conquest_v*.zip`, historical baselines, and root `*_diagnosis|verification|finalize|finish|package` scripts as evidence, archives, or one-off release tooling—not as active implementation guidance.

## Working safely

- Make the smallest change that preserves the subsystem boundary: game/simulation changes in `core/` and the game entry point; editor changes in `map_editor.py`/editor modules; renderer changes in `renderer_next/`; offline data geometry in `tools/`.
- Avoid broad rewrites, generated-file deletion, or bulk `Legacy/` cleanup. Existing helper code may be shared by editor, diagnostic, and native test paths.
- Update or add focused `tests/test_*.py` coverage for behavior changes. Update the relevant release/validation documentation when a change introduces new compatibility or acceptance evidence.

## Clean cloud repository

- This is a separate clean checkout; original C:/Riski installation is untouched.
- Use repository-root .venv-renderer and CLOUD_SETUP.txt instead of fixed C:/Riski paths.
- Start with scripts/validate_cloud.py for portable focused checks. Historical archive comparisons require opt-in external inputs; do not report the complete suite as passing.
- Git LFS geometry must be present before map/editor validation. Keep main (save80) and trade_type_0 (save79) campaigns separate.
- Cloud/headless results do not replace native Windows/Tk/GL validation.
