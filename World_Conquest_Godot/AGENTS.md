# Japan branch instructions

- This is the Godot/C++ application on Git branch `Not-main`, referred to as
  the Japan branch. Foreseeable gameplay/UI development is Japan-only.
- Only Japan is playable here. Keep the other campaign data for the editor and
  the separate `v251-regional-baseline`; do not merge Japan-only UI/gameplay
  into that baseline. Apply applicable map graphics changes to both other maps
  on the baseline branch, with focused checks and before/after images.
- Read MEMORY.md, README.txt and matching baseline/validation before changes.
- Preserve user storage identity, existing IDs/data and save compatibility.
- Tooltips use white text. Keep Nation Management at a stable viewport-bounded
  size. Culture status changes and the Values UI are disabled on Japan.
- Run focused native and GUI checks for changed behavior; avoid unrelated old
  suites. Distinguish isolated evidence from full-game/GT510 acceptance.
- The battle simulator must use the shared native resolver in a disposable
  world, never mutate a live campaign or duplicate combat formulas.
- Exclude Legacy and historical release ZIPs from uploads/releases.

- v256 explicit scope expansion:shared character/language/modifier and applicable
  service mechanics also belong on the multi-map baseline. Keep Not-main Japan-only;
  preserve regional feature gates, Values/culture policies and data on the baseline.
  Ronins, imperial investiture and Form Japan stay Japan-specific.
