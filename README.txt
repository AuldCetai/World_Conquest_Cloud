WORLD CONQUEST - CLEAN CLOUD DEVELOPMENT REPOSITORY

main: current trade_type_1 / v235 / save80.
trade_type_0: preserved earlier economy / v234 naming data / save79.
Both branches contain the game and complete required assets. Never mix campaigns
between these branches. Use separate Git worktrees for simultaneous local play.

The maintained application remains under world_conquest_v065/ to preserve source
paths. Read AGENTS.md and CLOUD_SETUP.txt before working. Detailed game/release
documentation remains in world_conquest_v065/README.txt and CHANGELOG.txt.

Clone with Git LFS installed, then run git lfs pull. Geometry is required, not an
optional download. On Windows run world_conquest_v065/Setup_New_Renderer.bat,
then Run_World_Conquest_GL.bat or Run_Map_Editor.bat in that directory.

Cloud/headless setup: bash scripts/setup_cloud.sh
Portable checks: .venv-renderer/bin/python scripts/validate_cloud.py

Release ZIPs, Legacy, logs, Python environments, rebuild candidates, redundant
comparison copies and bulk historical validation outputs are excluded. Reference
ZIPs under data/scenarios/references are source datasets and ARE retained.
Current code, all map/data/assets, isolated prototypes, custom configurations and
small baseline metadata used by retained tools/tests are preserved.

Some historical comparison tests/tools intentionally require old release ZIPs or
external research datasets. These are not part of portable cloud acceptance. The
focused runner reports its actual test scope; do not claim the full suite passes.

This repository is prepared locally; no GitHub remote or upload is configured.
Create an empty private GitHub repository, add its URL as origin, then push main,
trade_type_0 and the LFS objects. See CLOUD_SETUP.txt for exact commands.
