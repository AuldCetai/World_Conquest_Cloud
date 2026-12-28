PROJECT SENGOKU v289
28 December 2026 | Not-main / Japan branch

Run
Use Play_Project_Sengoku.cmd in the checkout root, or
World_Conquest_Godot/Play_World_Conquest.cmd. Open project.godot with the
bundled Godot engine for development. The active application is this Godot/C++
project. Office Universalis is a separate baseline; do not edit or mirror to it
unless explicitly requested.

The playable japan_1400 campaign includes Japan and the expanded East Asian
frontier. World/America data remain available to offline tools and the editor;
they are not additional playable selections on this branch.

Current presentation
Options > Display > Decorative motion turns carts, birds, whales, wildlife,
decorative shipping, fishing craft, surf and workshop smoke off. Static roads,
ports, buildings and military markers remain. Weather has an independent setting.
Preferences persist locally and never alter campaign mechanics or saved RNG.

Chinese overland carts and pack trains follow the rendered road curves. The
384-route atlas is baked offline, shares the existing cart draw batch, and hides
each train unless every crossed province is visible. No per-cart CPU actor exists.

Game, editor and nation atlas use map/map_modes.gd for display names and ordering.
The editor offers only authored-data modes; the atlas retains its four baked
palettes. Retired display names normalize at the map entry point.

Data and saves
Current chart: data/scenarios/japan_1400/campaign_frontier.json and
polygons_current.json plus the region_modules listed in the campaign.
8,043 locations: 7,889 land and 154 water. Province setup revision 273;
administrative setup revision 286. Save envelope: world-conquest-godot-1.
v289 does not change geography, population, ownership or save schema. v286/v287
campaigns remain usable. Pre-v286 administrative saves require a new campaign.
Do not silently migrate indexed/older setups. Keep WC_WORLD_CONFIGURATION and
private editor configurations separate from authored campaigns.

Implementation
ui/: management, menus, sidebars and dialogs.
map/: retained Godot map layers, public snapshot presentation and picking.
native/: C++ simulation and validated player/AI commands.
data/: campaign rules, regions and authored source data.
Assets/: artwork and prepared selector atlases.
tools/: offline builders and focused probes.

Capital emblems stay below sidebars. Current gameplay includes monthly attrition,
fort sieges with a dedicated view, military-access treaties and Mandate contests.
Council has one random-advisor hire control. Estates retain a privilege chooser
and a four-slot cap plus explicit bonuses. See reports/VALIDATION_V287.txt for
exact rules, compatibility and focused native/UI evidence.

Scenery cache preflight
Map loading and warmed-map reuse validate the scenery dependency manifest. Missing
or changed sources/outputs report the affected group, file and builder command.
Inputs are hashed by content once per check; equal file sizes or timestamps cannot
hide an edit. Region hashes are reused by the geometry loader. No checks run on
simulation days, mapmode changes or camera frames. Players do not need Python.

The editor shows cache readiness after apply/undo/redo, save and before play.
Ownership, population, names and other gameplay-only edits reuse scenery. Terrain,
coast/travel/market edits remain saveable but cannot launch against unrelated
original scenery. Publish visual changes through the offline regional pipeline,
then reopen/rebase the private configuration against that authored setup, or undo
the visual edits. Editor repair previews remain available. No original file is
silently changed, and saved readiness labels are never trusted instead of rechecking.

Offline verification: python tools/scenery_cache_manifest.py
Builders update only their own successful cache groups. Failed or unrelated builds
cannot mark another stale group current. Exact-hash JSON dependencies are pinned
with -text in .gitattributes so checkout line endings do not invalidate them.

Regional rebuilds
Follow REGIONAL_REBUILD_PIPELINE.txt. The visual finishing stage is
 tools/rebuild_visual_scenery.py --apply --rebind-sites --snapshot <outside-folder>
Run it after geometry/reference publication and before preparing selector previews.
It binds retained settlements, forts, road strips and harbors to current cells,
keeps one functional harbor per province, preserves road normals, and rebakes
cart membership against the final boundaries. Geometry hashes guard its output.
The finishing stage also refreshes regional_scenery/overland_markets dependency
records; road, harbor and fleet builders refresh their respective groups.
A scenery-only refresh omits --rebind-sites to preserve all existing placements.
Do not run the old pre-v264 survey/density compiler against the current setup.

Validation
Use the narrow tests for the changed subsystem, not every historical probe.
Python tools use unittest. Example:
 python -m unittest discover -s tools -p test_visual_scenery_v288.py -v
Use the renderer Python environment for NumPy/Shapely/Pillow tools.
Native sources can be built with tools/build_native.cmd or
 tools/build_native_portable.ps1 -Compiler <clang++.exe>
Close the running engine before replacing its DLL. Run GUI probes with the
bundled engine, e.g. engine/Godot.exe --path . --script res://tools/regression_ui_v288.gd.
Use an isolated writable APPDATA/LOCALAPPDATA for automated desktop probes.

Current evidence: BASELINE_V289.json and reports/VALIDATION_V289.txt.
Recent v281-v287 reports remain for comparison. Superseded pre-v281 diagnostic
pictures/text, report import metadata, temporary binaries/raw captures and the
unused event clock component were removed; reports/v288_cleanup.json records
paths, hashes and reasons. Historical releases remain in Git history. Reports
are excluded from Godot asset importing with reports/.gdignore.

Packaging / uploads
Use tools/package_windows.ps1 for releases. Exclude Legacy, old ZIPs, local
checkpoints and generated editor caches. Stage an explicit current file list.
No Linux build, full-campaign balance or GT510 performance acceptance is implied
by the current focused Windows/Intel Iris Xe evidence.
