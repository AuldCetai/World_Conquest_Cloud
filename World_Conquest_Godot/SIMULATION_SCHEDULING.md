# Simulation scheduling

The Windows extension counts available physical cores in the current processor group at startup. It uses the highest available tier of 2, 4, 6 or 8 simulation threads. A single available core runs serially. If Windows cannot provide topology information, the extension uses available logical processors. A worker creation failure retries a lower tier. Godot logs the CPU model, physical and logical counts, and the selected thread count at startup.

The thread advancing the campaign handles one queue. The remaining threads wait between batches and steal remaining tiles from one another as they become free. Neither CPU affinity nor OS priority is changed. The Godot interface and the renderer are outside this budget. Only independent work runs in parallel. Shared treasury transactions, simulation days, random draws, combat outcomes, migration capacity and diplomatic offers have stable ordering. All helpers stop before the extension unloads.

## Campaign behavior

- Market receipts are frozen at the month boundary. The player still settles on day 1. AI paydays are distributed over days 2–28, assigning the largest realms first. National payments, domestic projects and monthly societal updates follow that schedule. A saved schedule is fixed for its month. Existing mid-month saves finish the old payment cycle first.
- Quiet AI provinces reuse the unrest target for up to a week. Unrest, garrisons, revolt thresholds and occupations are checked every day. Domestic migration searches rotate quarterly in quiet AI provinces. Population growth, fractional people, staffing and special arrivals remain monthly. War, siege, occupation and high unrest switch affected settlements back to full monthly migration.
- Large peaceful AI countries use the reported military capacity and a rotating set of up to 64 ordinary construction candidates plus the capital. National constraints, current price, workforce and actual purchases remain authoritative. Quiet AI construction outside player-run markets can wait until the next market close for merchant usage updates. Player work, wars, changes to trading rights and shared market settlement retain their direct checks.
- Full AI planning remains monthly. Additional embassy reviews run at seven-day intervals in peace and three-day intervals at war after the opening round, respecting treaties, cooldowns and human consent. Wartime military funding is reviewed weekly. No extra money, food, manpower or movement is granted.

The optional fields in the existing save format include economy.paydays, economy.payday_month, provincial ai_unrest and migration_wait / migration_owner in the population report. Worker count and derived visibility caches are never saved.

## Map transport

The client opts into small dictionary patches on an acknowledged frame. A patch replaces complete rows, with null meaning deletion. The native side always compares observer-filtered output. Layers with more than 64 changes are replaced in full. A stale base or missing client layer forces a complete refresh. Changes to development or visibility can still trigger a full scenery rebuild.

## Focused validation

Build the Windows DLL with `tools/build_native.cmd`. Compile native fixtures with the same C++20 toolchain, include paths `native` and `native/vendor`, and run from the project directory.

- `tools/regression_sim_pool.cpp` checks CPU tiers, work distribution, nested jobs, error recovery, staggered receipts and old saves.
- `tools/regression_ai_unrest.cpp` checks daily risk and weekly targets.
- `tools/regression_population_jobs.cpp` checks migration, JSON reload and conservation over multiple thread counts.
- `tools/regression_finance_jobs.cpp` takes a campaign save path and compares all thread counts through occupations, conquest and a month change.
- `tools/regression_map_delta.cpp` checks incremental reconstruction, deletions, old consumers and missing frames.
- `tools/regression_ming.cpp` and `tools/regression_ming.gd` check the campaign and the map client.

## Keeping the camera responsive

The UI requests `prime_map` when it needs a full campaign snapshot, including when a campaign opens. In play, event decisions can reuse the same compact data as a timed advance. The native side always sends a complete map for that request and assigns a frame number. The first advance can then reuse it. Visibility, development and tactical pins from numbered frames are immutable. Changes to a dictionary produce a new instance and changed markers replace the whole list.

A small acknowledged transfer with unchanged visibility and country metadata revises the incident country edges and the affected labels. The minimap repaints only a padded raster rectangle in the original paint order. Large updates, visibility changes and editor replacements still trigger a full overview refresh.

The army overlay resolves its layout at draw or pick time. A pan reuses the original card positions only within the distance to the nearest screen constraint. This accounts for rejected placements, forecasts and battle cards. The screen-space hit list moves with the drawing. A change to zoom, visibility, movement or troop data invalidates the retained layout. When a new layout is necessary, horizontal strips limit the number of obstacle checks.

Large live Japanese districts are grouped in 320-unit blocks. A small building change rebuilds only the affected blocks, retaining the shared academy and smoke layers. The editor can still request a contiguous mesh. The visual weather grid is filled in stages and published only when complete. The initial texture is available synchronously and the simulation receives no changes.

- `tools/regression_camera_pan.gd` compares a moving camera with fresh army layouts and checks the weather texture against a synchronous build.
- `tools/regression_district_pages.gd` compares streamed and full geometry after construction, demolition, fog and seed changes.
- `tools/regression_camera_transfers.gd` compares border segments, labels and minimap pixels after transfers across all four regions.
- Use the regular Godot renderer for both tests with `--script res://tools/<script>.gd -- --smoke`.
