# Project Sengoku v266: building visuals and Siberian foliage

22 December 2026, Japan branch (`Not-main`).

## Mine and port audit

The building survey contains **1,168 port records for 976 provinces**. There
were **151 duplicated provinces**, with up to five records each: 192 redundant
port emissions. These survived earlier province merges. The retained port layer
now selects one record per province at configuration time. It keeps the last
survey, matching the selection already used by regional architecture/frontages.
The renderer continues to reuse its plans and batches on subsequent updates.

All **674 surveyed mine sites** already have unique province keys. Generic
building plots and Korean fallback plots could nevertheless emit additional
mine structures at higher levels. Those paths now cap Mine/Harbor visuals to
one compound each. Other building expansion remains available. A province can
still have both a mine and a port. Upgrades continue to affect the compound's
appearance and existing economic effects; no gameplay building levels were cut.
Warehouses and individual berths inside a port are parts of its one compound.

Actual GUI regression covers all 976 port records and a province with both
facilities, forced to level 20 in a disposable rendering snapshot. It verifies
one mine node, one port plan and exactly one copy of the port mesh. Generic
overflow is also tested with four requested Mine/Harbor/Farm plots, and Korea's
fallback with a level-20 Mine. No native campaign buildings were changed by the
fixture. The final eleven assertions pass.

[Port-site before/after](visuals_v266/port_sites_comparison.png) is an offline
plot of inherited survey alternatives and the single retained site.
[Actual mine-and-port rendering](visuals_v266/mine_and_port.png) shows the forced
high-level fixture. [Affected provinces](visuals_v266/duplicate_port_provinces.csv).

## Siberian vegetation

Siberian boreal foliage uses a **1.25 nominal density multiplier**. Crown texture
frequency grows by sqrt(1.25) on both axes, giving 25% more nominal crown samples
per map area. Woodland and taiga coverage weights also gain 25%, capped at full
coverage. This is procedural scenery, not a counted set of new simulation trees.
The effect fades at the southern boreal transition and into Arctic tundra.
Existing biome, rock, snow and settlement/infrastructure clearing masks remain.
Province vegetation types, production and movement statistics are unchanged.
The original palette and monthly seasons are retained.

[Lena summer before/after](visuals_v266/lena_july_comparison.png),
[Vitim winter before/after](visuals_v266/vitim_january_comparison.png).
These are actual isolated GPU terrain captures. Nine original/current cases
were captured; three pixel tests confirm changes in Lena/Vitim/Baikal, retained
palette and seasons, and pixel-identical southern/steppe controls.

No additional textures, samplers, draw calls, mesh instances or simulation work
were introduced for the foliage. Paired isolated texture/draw counters match.
Presented-frame median changes range from -19% to +25%; the slowest relative
case is the pixel-identical steppe July control, 0.840 to 1.050 ms. These small
isolated timings are variable, not evidence of a whole-map speedup or GT510
acceptance. The measured slower sample is retained as a performance warning.
No graphics budget was increased. Raw timings/captures are in `visuals_v266/terrain`.

## Compatibility and validation

No new campaign is needed for existing **v265** saves. Province setup stays at
revision 265, with 5,308 locations. Campaign, geometry, population, ownership,
clearance assets, simulation sources and native DLL are unchanged; native revision
remains 264. Only the presentation release advances to v266. Full input source
copies are in `C:/Riski/backups/visuals_before_v266`.

Eleven actual Windows/OpenGL GUI checks and three focused pixel unittests pass.
Changed GDScript paths/shader are exercised by the native GUI/probes; the new
Python test compiles. No unrelated historical suite, native rebuild or save tests
were run for these presentation-only changes. Existing Windows certificate-store
warning remains non-blocking. [Validation](VALIDATION_V266.txt).
