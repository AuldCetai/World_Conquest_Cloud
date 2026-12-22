# Project Sengoku v264

22 December 2026. Japan branch (`Not-main`) only; Office Universalis is unchanged.
The rejected v262 Siberian recolouring has been reverted. The original palette
and seasons remain, with small canopy-coordinate/clearing variations instead.

## Runtime and UI

- Inland country strokes no longer use the original Japan-only land mask.
  Cross-pack borders resolve after all region packs load. Legacy rectangular
  Japan sea-sector fading is disabled for the rebuilt seaways dataset.
- Merge selected, Merge all, Call core peasants and Impress peasants are icons
  in the army sidebar. The six-column action grid stays inside the viewport.
- The native Country API no longer strips Values axes, law shifts and reform
  requirements for Japan. All eight labels and the actual effects are restored.
  Reforms and conscription laws now have authored Value shifts.
- Exploration and frontier compacts reserve Adventurers from the shared agent
  pool. Unenabled expansion runs at 10% normal speed. Commissioned expeditions,
  enabling reforms or idea effects restore normal speed. Duration is quoted at
  assignment/commission; cancellation/completion releases the agent.
- Fog starts enabled, with Terra Incognita and an Explore action for adjacent
  unknown land/water. Clicking hidden land cannot select the ocean behind it.
- 185 SVG assets were rasterized to PNG masters and runtime loaders updated.
  Flags retain bounded 256x171 runtime thumbnails/mipmaps; procedural SVG strings
  used internally to generate art are not external SVG files.

## Province setup

| Region | Before land | After land | Change |
|---|---:|---:|---:|
| China | 5,071 | 2,536 | -50.0% |
| Korea | 295 | 221 | -25.1% |
| Vietnam | 350 | 262 | -25.1% |
| Philippines | 394 | 355 | -9.9% |

The current map has 5,153 land and 1,533 water locations: 6,686 total, compared
with 8,067 before. Total population stays exactly 80,970,640; each owner's total
is also unchanged. Merges stay within owner/Region and protect capitals and
market centres. Identity shares are population-weighted. Survivor IDs retain
the `JPN-######` standard. The retired-ID table records 2,914 replaced references.

Coastal bands cover the expanded chart, with nearest-shore island connectors,
one Arctic zone and an outer ocean. Uncharted physical land is excluded from
water. Tiny precision scraps are absorbed into the ocean. All water locations
belong to one connected exploration network. Land armies still cannot use seas.
Road lookup slots are preserved, and all 75 shipping routes retain their geometry
and clocks; only their sea visibility lookup is rebound. Its status texture grows
from 512 to 1,024 bytes to address 401 used sea cells.

**Start a new campaign.** The save container remains `world-conquest-godot-1`,
but saves with the old province set are explicitly refused. No silent migration.
User storage identity is unchanged. The full input snapshot is outside the repo:
`C:/Riski/backups/province_setup_before_v264`.

## Before/after evidence

These are offline geometry views using the same regional frame, not screenshots:

- [China](regional_density_v264/china_comparison.png)
- [Korea](regional_density_v264/korea_comparison.png)
- [Vietnam](regional_density_v264/vietnam_comparison.png)
- [Philippines](regional_density_v264/philippines_comparison.png)
- [Coastal waters](regional_density_v264/seaways_comparison.png)

Actual isolated GPU captures:
[Lena summer](siberian_terrain_v264/lena_july_comparison.png),
[Baikal winter](siberian_terrain_v264/baikal_january_comparison.png).
Actual in-game captures: [Army sidebar](v264_ui/army_actions.png),
[Values](v264_ui/values.png), [Siberian terrain](v264_ui/siberia_varied.png).

Current records: [Province list](regional_density_v264/current_provinces.csv),
[retired IDs](regional_density_v264/province_id_map.csv),
[data audit](regional_density_v264/summary.json).

## Measured limits

The actual 1600x900 paused/revealed Siberian UI view reports 279 draw calls and
424,179,777 texture bytes (404.5 MiB). This is an unpaired sample, not a graphics
speedup claim or GT510 acceptance. No graphics budgets were raised.

The isolated terrain probe captures nine original/current cases with 45 warmup
frames and 600 presented-frame intervals each, vsync off, Intel Iris Xe GL3.3.
Draw counts and texture bytes match; the southern control is pixel-identical.
Timing is mixed. Lena summer median rose 1.075 to 1.581 ms (+47%), p95 1.333 to
2.266 ms; other medians range from -30% to +6%. This is a recorded performance
warning, not proof of a whole-map regression or improvement. Raw timings and
captures are retained. The shader adds no samplers or simulation work.

The 32-day native smoke reports median 125.64 ms, p95 205.18 ms, max 257.01 ms
including full snapshot responses, with events answered between days. This is
unpaired/headless and is not a turn-time speedup claim. See
[validation](VALIDATION_V264.txt) for exact checks and failure accounting.
