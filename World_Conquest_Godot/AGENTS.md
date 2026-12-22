# Japan branch instructions

- This is the Godot/C++ application on Git branch `Not-main`, referred to as
  Project Sengoku / the Japan branch. Its single playable East Asia campaign
  (`japan_1400`) now includes Japan, Ryukyu, Korea and Ming China.
- Only Japan is playable here. Keep the other campaign data for the editor and
  the separate `v251-regional-baseline`; do not merge Japan-only UI/gameplay
  into that baseline. Apply applicable map graphics changes to both other maps
  on the baseline branch, with focused checks and before/after images.
- Read MEMORY.md, README.txt and matching baseline/validation before changes.
- Preserve user storage identity, existing IDs/data and save compatibility.
- Tooltips use white text. Keep Nation Management at a stable viewport-bounded
  size. v260 restores Values, culture status changes and foreign estates for
  the expanded East Asia campaign; do not reinstate the former Japan-only hides.
- Run focused native and GUI checks for changed behavior; avoid unrelated old
  suites. Distinguish isolated evidence from full-game/GT510 acceptance.
- The battle simulator must use the shared native resolver in a disposable
  world, never mutate a live campaign or duplicate combat formulas.
- Exclude Legacy and historical release ZIPs from uploads/releases.

- v256 explicit scope expansion:shared character/language/modifier and applicable
  service mechanics also belong on the multi-map baseline. Keep Not-main Japan-only;
  preserve regional feature gates, Values/culture policies and data on the baseline.
  Imperial investiture and Form Japan stay Japan-specific; Ronin and mercenary
  hiring follow capital/territorial geography through the shared pool gates.

- v261 frontier affiliation rules live in data/regions/frontier/demographics_1400.json.
  The frontier compiler reapplies them. Preserve them on rebuild and regenerate
  selector previews; validate with tools/test_frontier_demographics.py.

- Current user direction (2026-12-21): work only on the Japan branch unless explicitly requested otherwise; do not mirror changes to the multi-map baseline.
