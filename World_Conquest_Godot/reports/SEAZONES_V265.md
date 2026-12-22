# Project Sengoku v265: coastal consolidation

22 December 2026. `Not-main` / Japan branch only.

Ordinary coastal zones were merged from **1,531 to 153**, retaining about 10%.
The Arctic Sea remains one separate location with identical geometry, ID and
name. The outer ocean is also retained, named Northwest Pacific Ocean.
Total water locations: **1,533 to 155**. Total locations: **6,686 to 5,308**.
All 5,153 land provinces, their inhabitants, ownership and land geometry remain.

Merges follow contiguous cells within approximate named basins. Coastal bands
and island connectors retain their physical footprints; no land or water is
created or removed. The exploration network remains connected, and land armies
still cannot traverse water. Arctic and land adjacency lists reference the
surviving sea IDs. No new province IDs were allocated.

Names use local bodies of water and coastal qualifiers: Sea of Japan, Yellow
Sea, Bohai Sea, East China Sea, Gulf of Tonkin, Seto Inland Sea, Tsugaru Strait,
Sea of Okhotsk, Bering Sea and the Philippine island seas. English ASCII display
names are editable in `data/content/sea_localization.json`. Its approximate guide
polygons classify names and constrain merges; they are not maritime claims or
an exact reproduction of formal sea limits. Naming reference:
[IHO, Limits of Oceans and Seas](https://iho.int/uploads/user/pubs/standards/s-23/S-23_Ed3_1953_EN.pdf).

All 75 shipping routes retain geometry and sailing clocks. Rebound visibility
uses 61 sea cells instead of 401; its status texture shrinks from 1,024 to 512
bytes. Fishing sites keep their positions and reference the merged sea IDs.
The shared border ledger drops internal sea boundaries and retains land borders.
Selector previews and hashes were refreshed.

**New campaign required.** Saves from the pre-merge province setup are explicitly
refused; the save container and user-storage identity are unchanged. The source
snapshot is `C:/Riski/backups/province_setup_before_v265` (76 files, 103 MiB).
The reusable tool refuses repeated application to the published setup.

## Before/after

Offline geometry views, same land and frame:

- [Japan comparison](seazones_v265/japan_comparison.png)
- [Expanded coast comparison](seazones_v265/expanded_coast_comparison.png)

Actual Windows/OpenGL UI, same Kyoto camera:

- [Before](seazones_v265/before_japan.png)
- [After](seazones_v265/after_japan.png)

Current names/IDs: [Sea location list](seazones_v265/sea_locations.csv).
Removed references: [Retired sea IDs](seazones_v265/retired_seazones.csv).

## Validation and measured scope

Five focused data tests pass: counts/IDs/names; unchanged Arctic and exact water
footprint; preserved land records, geometry and coastal adjacency; valid links
and connected exploration; water mesh area and fleet references. Three actual
GUI checks pass before and after: campaign start, water picking and all 75 ship
routes. Five production-native headless checks pass: start, one daily calculation,
save/load, isolated pre-merge start and explicit rejection of its save on v265.
Changed Python helpers compile. Native DLL and engine sources are unchanged;
native revision stays 264. No unrelated historical suite or native rebuild.

Same-view actual UI sample: 1600x900, Kyoto 1.25x, revealed Political map, weather
off, paused, 60 warmup frames and 300 presented intervals, vsync off, Intel Iris
Xe GL3.3. Median **35.4585 to 35.5450 ms** (+0.24%); p95 **38.395 to 38.113 ms**.
Draw calls remain **1,171**. Texture memory **386,823,193 to 386,817,169 bytes**.
This shows essentially unchanged sampled frame cost; it does not establish a
panning, turn-time or GT510 improvement. No graphics budgets were increased.
Animation phases and opening event outcomes can differ between captures.

The first data assertion incorrectly required byte-identical land-pack metadata;
inspection confirmed the only changes were required sea IDs in fishing-site
references. It now checks the exact expected sea-only remap of every field.
An initial capture left an opening notice over the map; the probe now answers
notices through the normal event path, and both captures/measurements were
repeated. The existing Windows certificate-store warning remains non-blocking.
Final focused runs have no new failures. See [validation](VALIDATION_V265.txt).
