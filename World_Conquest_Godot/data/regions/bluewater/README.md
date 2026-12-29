# Bluewater chart

This chart extends the japan_1400 campaign east through the date line and
south to the Antarctic coast. Press M or use the compass beside the minimap.
The six bookmarks move the camera without granting intelligence. Use the
adventurer's Exploration panel (Ninja assignments for Ashikaga) to survey
adjacent destinations. Sea and basin filters narrow the list. The chart adds no land factions, ports or army crossings.

## Data

The chart preserves the v291 land setup used by v295. IDs JPN-010000 through
JPN-010153 are appended as neutral water. Keep their order in PILOTS stable
for saves. Old saves gain only the missing seas and reciprocal coastline
links on load. The migration does not rewrite files on disk.
The old Pacific umbrella cell remains JPN-008069. The 75 existing merchant
routes keep their path and timing. The selector retains its original crop.

Coordinates use the existing campaign projection. Longitudes continue east
past 180 degrees. The terrain mask is derived from the Natural Earth 1:10m
Admin 0 countries layer, distributed as natural_earth_countries_v187.zip in
the earlier scenario references. Only physical coastlines are used.
The chart boundaries and operating regions are gameplay abstractions.
The Antarctic pack ice is visual. It creates no traversable land.

## Scenery

The fully drawn islands and the fringes of larger continents remain outside
the playable country and army layer. The surface is an artistic interpretation
using regional terrain, static woodland patches and visual lakes and rivers.
The same rounded land mesh supplies the minimap outlines, the water picking
grid and the coastal surf. The campaign water graph remains authoritative for
discovery. Inland water and marine life are scenery only. Atmospheric animation
and close-up preferences also control the small details.

The builder stores terrain in sparse pages. Canopy and foam geometry load on
demand and use a bounded cache of nearby patches. The marine survey stores
safe track positions rather than simulating extra entities each game day.
The shelf in the far south shares a stationary ice texture with the islands.
The free-floating pack moves outside this band. Rebuild the island shore
cache after changing the northern or Vietnamese frontier geometry, inland
waters, island masks or relief. Float32 triangle winding, streaming margins
and neighbouring atlas texels are checked by test_island_shores.py.

## Offline build

Python dependencies are NumPy, Shapely 2.1 with GEOS 3.12 or later and
pyshp. No GIS libraries are required to play. Use a separate untouched
v295 project directory for BASE. Never use the output tree as BASE.

To rebuild from the shipped coast, run the following from the project root.

    python tools/bluewater_chart.py --base BASE
    python tools/test_bluewater_chart.py --base BASE

To replace the coastline first, regenerate both the survey and the shelf.
Keep their byte hashes together before rebuilding the chart and its manifests.

    python tools/bluewater_chart.py --base BASE --countries ARCHIVE.zip --coast-only
    python tools/wave_shelf.py
    python tools/bake_island_relief.py
    python tools/bake_island_hydro.py REFERENCES
    python tools/bake_island_shores.py
    python tools/bluewater_chart.py --base BASE
    python tools/bake_ocean_life.py
    python -c "import sys; sys.path.insert(0,'tools'); import scenery_cache_manifest as m; m.refresh(groups=('regional_scenery',))"
    python tools/test_bluewater_chart.py --base BASE
    python tools/test_island_shores.py

REFERENCES holds the Natural Earth 1:10m ne_10m_lakes.zip and
ne_10m_rivers_lake_centerlines.zip reference archives. The original survey
used for each island is already baked into the shipped files. Keep the
existing offshore files in place during the chart step, which validates
the regional scenery manifest. Rerun the ocean life step after topology
changes so that whales and flying fish avoid the new shorelines.

The standalone chart test can also run without BASE. Run the native
regression_bluewater.cpp test from the project root with the usual native
test harness. For the live navigation, expedition and shader checks, run
the following with a disposable user data directory and imported assets.

    godot --path . --script res://tools/voyage_navigation.gd -- --smoke
    godot --path . --script res://tools/regression_bluewater.gd -- --smoke
    godot --path . --script res://tools/regression_bluewater_climate.gd -- --smoke
    godot --path . --script res://tools/regression_island_relief.gd -- --smoke
    godot --path . --script res://tools/regression_ocean_life.gd -- --smoke

## Benchmarks

Run in a disposable profile. The camera test disables VSync, uses 1600 by
900 pixels, and captures 240 frames after each warmup. The optional live
segment advances the campaign at speed 5 during a moving close-up. The
headless benchmark uses actual native requests and excludes drawing. The
output directory must already exist and must be writable.

    godot --path . --audio-driver Dummy --script res://tools/benchmark_bluewater.gd -- --smoke --live --qa-output=ABSOLUTE_DIRECTORY
    godot --path . --headless --script res://tools/benchmark_ocean_sim.gd -- --smoke --days=365
    godot --path . --headless --script res://tools/benchmark_ocean_sim.gd -- --smoke --days=365 --max-speed

## Coastal rendering checks

Run the following using a disposable profile and a real graphics driver.
The short streaming check compares the exact same frame after approaching
a tile from the opposite direction. Add --full to cover all neighbouring
surf tiles, or --quick to sample just a few. The longer in-game survey
visits the island rings and northern survey seam masks. It checks residency
and samples the centre of each viewport for missing or clipped imagery.
Use an existing output directory separate from the benchmark.

    godot --path . --audio-driver Dummy --script res://tools/regression_shore_streaming.gd -- --smoke --full --qa-output=ABSOLUTE_DIRECTORY
    godot --path . --resolution 1280x720 --audio-driver Dummy --script res://tools/survey_bluewater.gd -- --smoke --qa-output=ABSOLUTE_DIRECTORY
