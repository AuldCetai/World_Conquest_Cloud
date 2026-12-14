# Godot development instructions

The maintained application here is the Godot/C++ project. Use
Play_World_Conquest.cmd; preserve the existing user storage identity.

## Active scope

- Development focuses only on the Japan map until the user expands scope.
- Preserve v251-regional-baseline as the multi-map reference branch. Update it
  only when map changes require an update; do not routinely merge Japan-only
  gameplay or graphics work into the World/North America baseline.
- Keep World/North America map data unchanged unless a map change is requested.
  Shared simulation/rendering fixes must preserve those campaigns' behavior.
- Read MEMORY.md and the current baseline/validation before changing systems.
- Keep tooltips white. Provide before/after images for map changes.
- Run focused checks for changed behavior; do not rerun unrelated historical
  suites. Distinguish isolated measurements from full-game/GT510 acceptance.
- Exclude Legacy and historical release ZIPs from releases/uploads.
