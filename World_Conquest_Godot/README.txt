PROJECT SENGOKU v302
2 January 2027 | Not-main / Japan branch

Orders, diplomacy and peace update on v302
See MING_AND_FRONTIERS.md for the Mandate council, frontier defenses, roads,
settlers and trade. Existing campaigns keep their armies. Start a new game
to use the revised opening forces. The launcher and save folder are unchanged.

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
12,313 locations: 12,003 passable land, 2 impassable land and 308 water. Province setup revision 291;
administrative setup revision 291. Save envelope: world-conquest-godot-1.
v294 keeps authored geography unchanged. Compatible setup291 campaigns remain
usable with an explicit additive options upgrade. Earlier geography needs a new campaign.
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
Council has one random-candidate search control and separate employment. Estates retain a privilege chooser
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

Current evidence: BASELINE_V290.json and reports/VALIDATION_V290.txt.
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

Mandate and Area impressment (v290)
The Mandate court uses a dark jade/gold painted imperial frame and portrait,
three independent scroll columns, live 75-Mandate threshold/forecast, linked
reform cards, and searchable Liberty Desire-sorted tributaries. Vassal commands
are no longer mixed into the tributary list. Real ruler/nation/capital links and
native reform requirements remain authoritative. World Events use a separate
painted, nine-slice Renaissance border; ordinary events keep their existing trim.

The army sidebar has one Impress peasants icon; Call core peasants is retired.
During war, it replenishes all surviving understrength Peasant regiments in ALL
own armies at the selected location to their original capacity. It never creates
regiments and does not spend free manpower. A habitable wartime location may be
owned, enemy, neutral or third-party; occupation/control is not required.
Exact rural recruits are apportioned across the Area. Insufficient people reject
the entire action. All land provinces in the Area get -10% production for1825days,
and the Area cannot supply again until then. Every third-party owner loses25
opinion of the user per affected province; actual participants in the same war
are exempt. Other owners' provinces also supply population. Opinion is directional.
AI uses the same validated action. Normal reserve reinforcement is unchanged.
Legacy temporary regiments remain temporary; their survivors return to their
source provinces when peace ends service. New ordinary replacements stay in their
existing regiments. New optional source/timer/opinion fields survive save/load;
current campaigns remain supported. Native DLL revision290.


v291: northern artwork, advisor pool and Three Guards pilot
- 80 northern Regions use nine local army painting traditions in three eras.
 Army command buttons use one retained sheet of small square paintings.
- Council has three unemployed candidates PLUS three employed advisors. Find
 random advisor adds a candidate only; Release removes a candidate from court
 while preserving their character record. Employment is a separate paid action.
- Three Guards rebuilt from 52 to 68 habitable provinces (+30.77%,nearest whole province),
 retaining every old ID and adding JPN-009658 through JPN-009673. 185,630 inhabitants
 retained, with buildings/development/survey totals. Both sides of national
 borders rebuilt, with roads/bridges/settlements/caches and selector refreshed.
- NEW CAMPAIGN REQUIRED for geography/Areas revision291. Existing campaigns are
 not migrated or rewritten. Pre-v291 saves receive explicit setup refusal.
- External source checkpoint: C:/Riski/backups/regional_v291/before.
 See REGIONAL_REBUILD_PIPELINE.txt and reports/VALIDATION_V291.txt.


v292 presentation
World Events share ordinary event sizing and have transparent outer frame edges.
Army commands use clear gilt/silver symbols. Buildings and road upgrades show
completed-level counters; capped buildings are green, other blockers red.
Court openers have distinct chrysanthemum and jade-dragon emblems.
No additional campaign requirement; native simulation remains revision291.
GitHub fetched through db1087b9; source comparison is in
reports/GITHUB_COMPARISON_V292.txt for the historical comparison. Upstream through
db1087b9 was merged in v293; see that integration record below.


v293 integration (29 December 2026)
Merged origin/Not-main through db1087b9, including native AI planning scopes,
retained map/port rendering, army orders and campaign-control improvements.
Chosen presentation: upstream building tiles and army command art; upstream
events with the local transparent World Event frame. Local Mandate dashboard,
3-candidate/3-employed advisor pools, Area impressment and northern map paintings
remain. Impressment is not exposed in the army sidebar; its native command,
save data and AI behavior remain available. No geography was changed by v293.
See reports/VALIDATION_V293.txt and BASELINE_V293.json for acceptance evidence.


v294 campaign setup
Choose World Events (Historical/Random) and Formables (Historical Only/Plausible/
All) in Choose a Realm or the nation atlas. Both views share pending choices.
Defaults: Random / Plausible. Choices are saved with the campaign; loading uses
saved choices. Compatible older campaigns explicitly receive these defaults.
Historical World Events currently has an empty catalogue for future nation/
region-specific content. Random retains the current global pool. Local events,
character events, secret objectives and personal event chains continue in both.
Historical formables: Ryukyu. Plausible adds unified Japan, China and Philippines.
All adds fantasy formations, including Luggnagg (Ryukyu Islands); Shangri La is
region-gated for future Himalayan territory. Costs, title, independence and land
requirements still apply. Formation changes the display identity and map color,
not the stable country, army, person or diplomatic IDs. No province setup changes.

Historical Japan timeline (v295)
Choose Historical World Events in realm setup. Settings > Timeline shows the
21-entry sequence, current date, conditions, status and historical/design notes.
Actors resolve from current in-game nations, rulers and site owners when an event
fires. Historical place/event titles remain. Random mode retains the old pool.
Existing campaigns receive optional history model 1 and skip already-past entries.
The final date is 24 March 1603. See reports/VALIDATION_V295.txt for scope/limits.

V296 follows upstream 98673e2b (East Asia & Pacific expansion). Selected-nation
content markers list regional events, special reforms/institutions and authored
household traditions; shared content is identified separately from nation-only
content. Historical World Events automatically fall back to Random where the
current capital region has no installed historical sequence. Province and army
portraits stay the same height while controls scroll below them. Recruitment
queues retain their view at capacity and grey out further recruitment controls.

V297 additions
Nation selection offers Ironman: one canonical save slot per campaign, automatic
monthly/start/exit saves and no developer tools. Normal campaigns retain Save As
and rotating autosaves. Ironman is chosen at start and retained when loading.
Finance separates Budget, Trade Routes and Loans. Military > Army Supplies shows
weapon grades, reserves, resource inputs and production priority. Existing firearm
and artillery classifications determine ammunition use; shortages reduce effectiveness.
Country > National Ideas is an isolated experiment. Read EXPERIMENTAL_IDEAS.txt for
its disable/removal boundary. Its initial balance and the new equipment economy
need playtesting. Focused correctness evidence is reports/VALIDATION_V297.txt;
this update does not claim whole-game tick/frame or GT510 performance acceptance.


v298: resources, workforce and presentation
Uncolonized habitable land shows Unknown. The eight nearest settled producers
weight its eventual primary good (98.75%); Gold and Silver each have 0.625%.
Inspect Details for current chances. The saved RNG rolls once on completion.
Six primary Saltpeter locations use regional historical potential in Shandong
and Huguang; these are approximations, not documented town-level mines in 1400.
See reports/v298_saltpeter_sources.json. Existing campaigns receive the explicit
revision-2 resource update; no location IDs, ownership or geography change.

Agricultural, Commercial and Public Works Offices: State buildings, 200 gold,
365 days, one level, 1,500 Elite workers each. Fully staffed, each adds 50% to
its matching local development growth. Shared workforce shortages scale output,
export/army capacity, supply production and the office bonus proportionally.
Prosperous AI nations consider a State office at the annual construction review.
The Goods sidebar lists civilian gross value in gold/month, separately from
actual iron/saltpeter supply units. This retains the current value economy.

Researching a base technology three levels ahead of the least-developed other
branch costs +20%, then another +20% per further level. Innovations do not count.
Committed progress remains valid when prices fall; research cannot refund points.
Every installed non-neutral tag has an explicit starter idea. Eight Oceania
recommendations, hover details, exact expiry dates, compact Estate statistics,
Values ornaments and a 50% wider minimap complete this update.

Border drawing uses data/regions/shared_borders_v298.json and its compressed
sidecar, regenerated offline by tools/rebuild_border_cache_v298.py. Geometry
fingerprints reject stale caches. Only cross-generation land interfaces changed;
490,106 segments vs 488,726 (+0.28%). Render-only simplification is at most
0.01 map unit (0.16 px at 16x); gameplay polygons and adjacency are unchanged.
Focused correctness evidence: reports/VALIDATION_V298.txt and BASELINE_V298.json.
This is not a full-game frame/tick or GT510 performance certification.

V299 resources and buildings
Mine supplies Iron; Nitrary supplies Saltpeter; Pasture supplies Horses. Each staffed
level adds 0.01 monthly supply and +10% to matching primary-resource base supply.
Horses are stored military supply, not a province resource; consumption is unchanged.
Nitraries require industrial research and cannot be built in Tundra/Savanna. Pastures
use Wineyard cost/output/workforce/build duration, require agricultural research and
Plains terrain; they produce Livestock value as well as military Horses.
State offices boost the corresponding local development track by 50% when fully
staffed and charge .05 gold per total local development per office monthly.
Coal primary locations are Taiyuan/Datong regional approximations. Uncolonized
land remains Unknown; discovery rolls Coal10%, Gold/Silver .625% each, nearby other
goods88.75%. Two resource fields changed; no province geometry or ID changes.
See reports/VALIDATION_V299.txt and reports/V299_MAP_COMPARISON.md.

Nitrary balance follow-up: upkeep 0.50 gold per month per level; maximum level 3.

V300 building eligibility fix
All nations use the same construction checks. The extra basic-building technology
locks introduced in v299 are reverted to the earlier catalogue. Established advanced
unlocks and Nitrary/Pasture requirements remain. Research messages show names.
Fisheries require a physical sea coast or a mapped lake; exploration links do not
qualify. Dams/paddies require installed surveyed river plans, with a completed dam
for paddies. Terrain, vegetation, local capacity and staffing checks still apply.
Foreign territories show completed buildings only, with read-only controls/tooltips.
Building filters retain a fixed sidebar/portrait size. Long tile names are clipped,
with the complete name in the tooltip. Nitrary upkeep .50/level/month, cap3 retained.
Rebuild physical fishery metadata with tools/prepare_fishery_sites.py; the staged
regional finishing pipeline also refreshes it. No province geography was changed.
See reports/VALIDATION_V300.txt and v300_ming_buildings.png/v300_foreign_buildings.png.

V301 resources and tooltip precision
Merchant capacity comes from the base Agent Corps and explicit bonuses, not
population. Existing routes/tasks share this pool and follow existing capacity-loss
rules when over the limit. No persons or saved route policies are deleted.
Army Supplies now presents themed tables for resources, equipment readiness,
weapon grades and production. Hover amounts for source provinces, staffed building
contributions or recorded consumption. Monthly input is a current projection;
last use/equipment allocation refers to the previous monthly review. Older reviews
without consumption records show ? until the next monthly supply review.
Tooltip numbers have at most two decimal places. Default, custom, tree and dropdown
tooltips share display formatting; simulation precision and editable values stay
unchanged. Dates, identifiers, paths and BBCode metadata are preserved.
Technology effects list building unlocks from the actual catalogue and show the
maximum level (or 1+ where no fixed cap exists). Local site/workforce requirements
still apply. Military-resource output appears after ordinary building benefits.
Nitrary requires no technology; Tundra/Savanna exclusions, .50 upkeep and max3 remain.
See reports/VALIDATION_V301.txt and reports/v301_army_resources.png.
