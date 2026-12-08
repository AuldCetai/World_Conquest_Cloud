v235 - dormant World population reference (2026-12-08)
Imported user-supplied world_1444_population.csv into the existing province JSON
properties in maps/world_1400/wc_world_map.txt as population_1444. All3082 land IDs
match exactly, with no supplied name/owner/environment/coordinate differences.
Total412840000 people. Source retained in data/reference/world_1444_population.csv.
Reference year1444 is retained explicitly; estimates are not independently verified.
For later use only: no urban/rural split, economy, manpower or development changes.
Existing map fields and all516 water locations unchanged; trade_type_0 untouched.
Save format80 retained, existing campaigns supported, no new campaign required.
Four focused tests passed; compilation passed. No graphics/turn-speed claim or
GUI verification. Evidence: VALIDATION_V235.txt / validation_current/population_v235.json.
Complete current release: World_Conquest_v235.zip; Legacy excluded.

Current release: v234 / trade_type_1, save format 80. Naming-only patch.
v234 - unique English-character geographic names (2026-12-08)
Updated both trade_type versions. Province/sea/ocean names and Area names are now
ASCII and unique within each map, including case/spacing/transliteration collisions.
Duplicate names use local GeoNames/Natural Earth settlements or geographic sector
qualifiers; modern references describe geography, not historical ownership.
Country/short/capital names also use ASCII. Fixed the corrupted Honshu label.
World:550 province +12 Area names; Japan:200 +6; North America:317 +2;
10 country/capital fields transliterated. See NAMING_V234.txt for scope/evidence.
No IDs, borders, ownership, links, Areas membership, markets or gameplay changed.
Existing campaigns remain compatible within their own trade_type version.

v233 - trade_type_1 peace crash and two-decimal money (2026-12-08)
Fixed the logged day214 AI peace crash: fractional treasury balances now produce
integer treaty gold. Partial reparations also keep integer paid/arrears receipts,
leaving fractional balances untouched, so the existing save validator accepts them.
Monetary production/upkeep/results, route reports, national income and payments
round to two decimals. Percentages, capacity and population retain their precision.
Treasury/Finance tooltips and route amounts display two decimals. Standard rounding
is used; amounts are not always rounded upward. Existing format80 campaigns load;
no new campaign required from v232. Older trade_type_0 stays isolated and unchanged.
34 focused tests passed plus a native World campaign accounting/save/load probe.
See VALIDATION_V233.txt and BASELINE_V233.json. Full release: World_Conquest_v233.zip.

v232 - trade_type_1 main-game integration (2026-12-08)
The complete previous game is preserved as C:/Riski/trade_type_0/ and the verified
World_Conquest_trade_type_0.zip. Current main game now runs trade_type_1: monthly
ducat production/trade, urban/rural workforce, level construction, household upkeep,
market demand/capacity, and armory support limits. Finance has the new controls;
Location Details shows population/jobs. Right-click buildings to remove a level.
Launch Run_World_Conquest_trade_type_1.bat or Run_World_Conquest_GL.bat.
NEW CAMPAIGN REQUIRED: save format 80; format-79 campaigns stay with trade_type_0.
Implementation is isolated in core/trade_type1/ plus explicit adapter/save bridges.
Rules: data/content/trade_type_1.json. Read TRADE_TYPES.txt before editing/removing.
Maps, assets and renderer modules are unchanged. Prototype p001 remains separate.
Full release: World_Conquest_trade_type_1.zip (Legacy/candidate jobs excluded).
Validation/evidence: VALIDATION_V232.txt, BASELINE_V232.json.

Population & Trade prototype p001 (2026-12-08) - separate test version
Launch Run_Trade_Population_Prototype.bat. Population-limited rural/urban buildings,
abstract household upkeep, supported army capacity, regional centres and ducat
trade with craft competition, risk, transport capacity and population demand.
Includes manual/AI route allocation, monthly ledger, editable scenario and separate
.wctrade saves. Read prototypes/trade_population/ANALYSIS.txt for design decisions.
Main game remains v231 / format 79; its goods, economy and maps are unchanged.
Compilation, 15 focused model tests and native Tk interaction checks passed.
Snapshot: World_Conquest_Trade_Prototype_p001.zip (prototype only; main game omitted).

Regional rebuild pipeline - tooling revision 1 (2026-12-08)
Future World/North America rebuilds use Run_Regional_Rebuild.bat or
python tools/regional_pipeline.py with a JSON job definition. One ordered workflow
handles authoring, repair, metadata, conserved baking, previews and validation.
Completed stages resume with matching source/code/checkpoint hashes. GPU checks
are explicit and last; failed read-only checks can retry without redoing geometry.
Compilation, 20 focused tests and an isolated four-province end-to-end job passed.
No live map, renderer or simulation changes; gameplay remains v231 / format 79.
See REGIONAL_REBUILD_PIPELINE.txt for commands, failure recovery and release gates.

v231 - Regional rebuild and conservative cleanup
Siberia: 303 -> 197 land provinces; World Canada: 177 -> 142;
North America Canada: 171 -> 137. Alaska remains 13 and Persia 35.
Organic shared geometry includes national fronts; modern boundaries are retained
where applicable. Retired IDs/catalogue entries are removed together; whole
eligible neutral mountain provinces become impassable. Japan and water unchanged.
Removed unused sidebar calculations and obsolete editor version labels; fixed
shared offline import/link/cache grouping guards. Standard WLD-/NAM- IDs retained.
NEW CAMPAIGN REQUIRED: save format 79 rejects format 78 and older before loading.
Complete previous snapshot: World_Conquest_v230_9.zip. Current: World_Conquest_v231.zip.
Validation: 19 Python files compiled, 13 focused unit tests, 12 geography checks,
24 GPU views and four native editor/embedded-game probes passed. One Alaska coast
pixel has independently verified raster rounding; no changed support/interior gap.
WARNING: isolated warm draw median +4.3% World / +8.7% North America; geometry
arrays +1.8% / +8.5%. More detailed curves cost more despite fewer provinces.
No graphics budgets raised; no manual gameplay, turn-speed or whole-game claim.
See REGIONAL_REBUILD_V231.txt, VALIDATION_V231.txt and PERFORMANCE_BASELINE.txt.
Before/after previews: validation_current/v231_world_comparison.png and
validation_current/v231_north_america_comparison.png (offline geometry previews).

v230.9 - Expanded environment icon tooltips
Removed the duplicate Terrain / Vegetation line from Location Details. Hover the
province image icons for these values and expandable descriptions. Continent,
Region, Area, development and other unrelated details remain in the text panel.
Edit data/content/location_icon_tooltips.json to change each role's description
or add value-specific flavor under values (keys match data names, e.g. Plains).
Paragraphs are separated with blank lines; the existing tooltip wraps long text.
Definitions load once per panel; restart after editing. Weather and Climate stay
TODO, with explanatory flavor rather than invented province values or mechanics.
No daily file reads, new image uploads, map or save-schema changes introduced.
Validation: compilation, five focused native Tk/unit integration tests and the
simulation source-preservation check passed. No manual GUI/performance claim.
Snapshot: World_Conquest_v230_9.zip, complete maintained application and assets;
Legacy, candidate work directories, interpreter/test caches and logs excluded.

v230.8 - Province image environment badges
Added a retained top-left row of four 24px icons: Terrain, Vegetation, Weather,
and Climate. Terrain/Vegetation tooltips show current province data; Weather and
Climate explicitly show TODO. No weather/climate mechanics or values introduced.
Replace independently in assets/ui/location_icons/{terrain,vegetation,weather,climate}.png.
Files are loaded once per panel and resized to 24px; restart after replacing art.
Icons remain above missing-image blank space and reuse IDs/photos across days.
Compilation, four focused native Tk tests and simulation source-preservation
check passed. Native screen capture failed (screen grab unavailable); the preview
in validation_current/location_icons_v230_8.png is a synthetic asset composition,
not an in-game screenshot. No manual/full-game GUI or performance acceptance.

v230.7 - Terrain/vegetation location illustrations
Location Details selects assets/ui/terrain/<terrain>-<vegetation>.png using
lowercase data names (e.g. desert-sparse.png). Missing combinations, unexplored
locations and empty selection show a blank space; no substitute terrain image.
Images fit panel width with their source aspect ratio; blank space uses 700:400.
Daily refreshes of an unchanged combination perform no file reads or uploads.
Decoded images/missing results use an eight-entry cache; restart after adding art.
Map renderer, simulation, geography and save format are unchanged.
Validation: compilation, three focused illustration/integration tests and scoped
source-preservation check passed. No full-game speed or manual GUI claim.
Higher-speed responsiveness was reported by user; not diagnosed in this patch.

v230.6 - Retained sidebar presentation
Daily location flags retain widgets while ownership/core/claim structure is unchanged;
tooltip durations update in place. Unchanged Text contents and demographic pies
are not replayed; changed Text preserves scroll position. Regiment rows reconcile
by ID instead of clearing the table. Sidebar labels/buttons avoid unchanged options.
Location development now stays in Location Details, avoiding a temporary overwrite
of the national summary. Economy and fog intelligence text are written once.
Hidden history/statistics views defer display work until Game > Logs opens them.
Existing day coalescing, terrain image width cache and immediate selection remain.
Map renderer, simulation, geography and save format are unchanged.
Validation: three focused native Tk retention tests and native startup/log checks
passed; compilation passed. The source-preservation test had an existing KeyError
for removed make_button; comparison now uses shared function names, with removed
functions still checked separately. No manual visual acceptance or speed claim.

v230.5 - Menu log viewer
Removed the Logs control/notebook from the sidebar. Game > Logs... opens a
separate retained log viewer with Battle Log, Turn History and Statistics.
Closing hides it; records continue updating and reopening retains widgets/data.
Day refresh behavior unchanged: realtime day completion invokes update_ui;
paint requests are coalesced and unchanged map state uses retained graphics.
Validation: compilation and native startup/menu-log retention checks passed.
No rendering benchmark or manual gameplay acceptance claimed.

v230.4 - Army plaque relationship backgrounds
Friendly (own/allied/subject) strength fields are light green; hostile fields
light red; neutral fields white. Stationary and moving plaques use the same
background. Selection outlines, national flags, text visibility, morale bars,
marker dimensions and hit bounds remain unchanged. Background is separate from
morale/selector colors and included in retained sprite cache identity.
Compilation and three focused pixel/serialization/cache tests passed. No manual
GUI acceptance or performance speedup claimed. No new map layers or larger atlases.

v230.3 - Location Details illustration
The supplied assets/ui/terrain/desert-none.png is used for every location as a
placeholder. It appears above the Location Details text, fills the available
width and preserves its aspect ratio. Source image is decoded once; the current
Tk image is retained, and resized/uploaded only when panel width changes.
No terrain selection logic or map rendering/simulation changes introduced.
Validation: compilation, native width/aspect/cache check and setup UI construction
check passed. No map performance benchmark or manual gameplay acceptance claimed.

v230.2 - Startup presentation and sidebar cleanup (2026-12-04)
Secret objectives are assigned silently during setup. Their notice and initial
turn events run from one idle callback after setup is destroyed and the main
window is visible. Popup Toplevels have a clean 2px themed border.
Removed Actions and Turn Status from the sidebar, including their obsolete
widget updates. Advance One Day and Retreat are available in the Game menu.
Logs toggle collapses the existing notebook without destroying records/widgets;
logs continue recording while hidden and start expanded.

v230.1 - New Game setup layout
Removed Game Rules and Starting Military State information boxes. Country color
and selected flag sit beside the country selector; flag/color update on country
or map change. Color swatch preserves its semantic color across theme changes.
Start, editor, developer-start and cancel actions form a right-hand column.
No mechanics, map data, starting armies or renderer changes.
Validation: compilation and native Tk setup-only regression passed; flag/color
updates, theme changes, removed sections and action positions checked. No
rendering benchmark needed; no manual gameplay acceptance claimed.

WORLD CONQUEST - v230 (2026-12-03); promoted retained-map graphics

The accepted Japan graphics work is now in the main game on World1400,
North America and Japan1400. Run Run_World_Conquest_GL.bat as before.
The isolated Japan laboratory remains separate; its latest fix is v229.5.
The pre-promotion v228 snapshot is retained in World_Conquest_v228_PreGraphics.zip.

Game > Interface theme selects Brown-Silver or Dark and remembers the choice.
Game > Graphics settings selects Office, Detail or Flat. Office targets 30 FPS
presentation with a 32 MiB tile limit; simulation pacing is unchanged.
Internal Tcl widget path strings are ignored by the theme handler, fixing the
reported dropdown/menu callback recursion. Normal widgets remain themed.

Promoted: Sekuya tag/province/Area labels, static marker artwork, stable glyph
atlases, zoom-based label fading, shared-border LOD, stronger selection feedback,
custom event panels, collapsible Legendarium (closed initially), war banners and
vertical summaries. Own exhaustion/manpower/army figures are known; foreign
figures remain ?? pending espionage. Left-click war banner for summary;
right-click for the existing enemy-bound peace builder. Casualties use exact
recorded combat losses, not warscore-derived estimates.

Natural water/terrain artwork is baked for all maintained maps. No roads or
new human-made scenery. Natural Earth rivers and natural lakes are filtered
from public-domain physical datasets; canals and reservoirs excluded. Existing
elevation and environment data drive relief, forest marks, desert/savanna,
tundra/wetland/jungle tint and subtle land grain. Modern generalized natural
features are approximate, not a reconstruction of every 1400 watercourse.
These are visual features only; movement and provinces are unchanged.

Art uses 2 source texels per logical map unit and four tiled mip levels.
It is not a new high-detail DEM; labels/borders retain vector precision.
LOD adds GPU buffers: World 9.46 MiB, North America 1.53 MiB, Japan 0.68 MiB.
Office/Detail limits stay bounded; GT510 compatibility/performance still needs
measurement on that actual machine. See VALIDATION_V230.txt and
validation_current/graphics_resources_v230.json for measured limits/data.
Before/after images are in validation_current/*_before_after_v230.png.
See NATURAL_FEATURE_SOURCES_V230.txt for sources and reproducible build commands.
All map geometry, IDs, ownership and connections match the pre-promotion files.

WORLD CONQUEST - v228 (2026-12-03); retained GPU renderer

The retained GPU map renderer is now the game baseline, explicitly authorized by
the user. The old Canvas renderer is retired from runtime selection and fallback.
Management, turns, diplomacy, logs and saves still use Tk. Old rendering helper
source is retained where shared/editor/diagnostic code depends on it; it is not
an alternate game renderer. No automatic bulk deletion of shared assets/caches.

v228 Kazakhstan, Mongolia, Korea and Far East Siberia rebuild
Jointly rebuild regional interiors and tag outer fronts; preserve modern
country boundaries, original physical coasts, all 516 water locations, capitals,
and prior standardized IDs. Add 28 IDs: WLD-003738 through WLD-003765.
Regional land totals: Kazakhstan92->101 (100 passable plus one new barrier),
Mongolia49->53 (52 passable plus one new barrier), Korea11->12,
Far East Siberia149->163. Every normal-province increase stays below 15%.
World totals:3223 land,3739 locations. Neighbour context 93->93.
Add dormant Goryeo (GORY) with 8 Korean heartland cores; no starting ownership.
Add neutral, unproductive, disconnected Dzungarian Alatau and Khangai high
massifs; alternate land routes remain. Retain prior impassable terrain.
Update local Areas, names, demographics, market memberships and connections.
Standalone Japan and North America map/geometry files remain byte-identical.
New campaign required for geography/core-tag changes. Placeholder Goryeo banner.
Graphics data warning: buffers +2.94%; isolated paired frame median
9.422->9.762ms (+3.60%). No limits increased.
See EASTERN_REBUILD_V228.txt, VALIDATION_V228.txt and regional before/after PNGs.

v227 Monthly war-goal score and core peace terms
War goals now tick once per calendar month: +2 score, capped at25; no daily
objective gain/decay. Values are moddable in casus_belli.json. Defender control
can reverse the ticking score after the existing30-day grace period.
Peace builder adds Liberate nations (80 total for all eligible dormant tags)
and Return cores (50 per selected living recipient). All eligible defeated-party
core provinces transfer, with third-party occupations preserved. Shared dormant
cores use maximum matching; preview explicitly identifies blocked releases.
Revived nations receive a live capital, independence and a730-day truce with
the releasing party. Existing peace/military safeguards remain in effect.
42 focused tests, compilation and actual native Tk/embedded-game Finland
liberation/core-return verification passed. No manual gameplay claim.
Geometry and graphics caches unchanged. See CORE_PEACE_V227.txt.

v226 Castile pie repair, smaller armies and Russian princely cores
Reproduce the supplied Castile failure: the tiny Berber arc paints a full circle
on native Windows Tk. Replace pie arcs with polygon fans over a dominant disc;
skip subpixel sectors without drawing radial scars. The actual corrected chart
matches table proportions; single/empty/large-weight charts remain supported.
Army marker dimensions, flags, selection outlines and pick bounds are 25% smaller
than v225. Group offsets scale with them. Routes retain their existing thickness.
Add six dormant World 1400 core tags: Yaroslavl, Rostov, Suzdal-Nizhny Novgorod,
Belozero, Uglich and Galich (Kostroma). One seat core each; Yaroslavl and Rostov
share an existing coarse province. Preserve all owners and prior titles.
No province geometry changes. New campaign required for new scenario cores;
older country-indexed saves remain unsupported. Banners are placeholders.
Ten focused tests, compilation and native Castile Tk/GPU verification passed.
See CHART_AND_RUSSIAN_CORES_V226.txt and VALIDATION_V226.txt, with screenshots.

v225 Culture charts, acceptance mapmode and revival cores
World 1400 adds Finland (FINL, 29 cores) and Bulgaria (BULG, 19 cores) as dormant
revival tags. Starting ownership is unchanged; existing cores remain. Their
geographic core footprints approximate modern country areas, not sovereignty
in 1400. Banners are explicit gameplay placeholders. New campaign required for
scenario cores; country-index changes are not compatible with older saves.
Primary Culture now colors only your provinces by dominant local culture's
acceptance: Primary green, Integrated lime, Accepted light green, Neutral yellow,
Discriminated orange, Hostile red. Foreign land is muted, with foreign location
labels and capitals omitted in this mode. Military visibility rules stay intact.
Culture chart slices use the table's percentage data, with a solid disc fallback
for native near-full-circle arc rounding. Single/empty charts remain supported.
All geometry/background assets and other maps unchanged. No mesh workload growth.
Ten focused tests, compilation and automated native Tk/GPU integration passed.
See CULTURE_AND_CORES_V225.txt, VALIDATION_V225.txt and comparison images.

v224 Northern regional rebuild and oversized province repairs
Six oversized provinces become 23, with jagged organic shared borders.
Baltics 13 -> 14; Greater Finland 61 -> 70; Ruthenia 37 -> 42 (after repairs);
northern Russia 35 -> 40. Regional growth stays within +15%.
Add 37 standardized IDs: WLD-003701..WLD-003737; retain every existing ID.
World: 3,195 land / 3,711 locations. Shared tag borders included on both sides;
modern country edges, original coasts, capital anchors and water preserved.
Update local Areas, names, demographics, markets and connections.
Graphics warning: arrays +0.84%; paired median frame time +2.0% versus v223.
No runtime algorithm changes. Other maps unchanged. New campaign required.
Automated geometry, GPU, embedded-game and editor checks passed; no manual play.
Before/after images and validation: NORTHERN_REBUILD_V224.txt, VALIDATION_V224.txt.

v223 Poland, Balkans and Italy modern-border regional rebuild
Poland40 ->40; Balkans81 ->98; Italy37 ->43; adjoining66 retain count.
Joint organic rebuilding includes historical tag outlines and modern country
edge constraints. Retain all existing IDs; add23 standardized WLD IDs.
World3158 land /3674 locations. Preserve capitals, coasts, water and impassable
terrain. Update local names, Areas, Regions, markets, demographics and links.
Modern borders guide geometry, not1400 ownership. Below-resolution Vatican,
San Marino and Malta stay grouped with Italy; Monaco with France.
No runtime engine changes. Other maps unchanged. New campaign required.
Before/after images and focused validation:EUROPE_REBUILD_V223.txt,
VALIDATION_V223.txt.

v222 Germany regional rebuild and Low Countries national borders
Rebuild Germany from68 to89 provinces (+21,30.9%) using joint organic cells,
with national outlines rebuilt on both sides. Low Countries count stays11.
Modern masks define selection, not ownership; current historical tags retained.
All68 German IDs survive;21 new standardized WLD IDs. World3135 land /3651
locations. Preserve capitals, coasts, islands, water and impassable terrain.
Update local Areas, geography names, markets, demographics and connections.
No runtime simulation or rendering algorithm changes. Other maps unchanged.
New campaign required. Matching before/after diagrams and focused GPU/native
validation: see GERMAN_FRONTS_V222.txt and VALIDATION_V222.txt.

v221 Map cleanup and French/Breton/Burgundian national borders
Audit all maintained maps for overlaps and disconnected mainland pieces.
Transfer15 World and9 North American secondary mainland pieces to same-owner
neighbours; preserve true islands and intentionally grouped impassable terrain.
Merge26 World microprovinces without removing capitals or adding provinces:
World3114 land /3630 locations. Japan and North America counts unchanged.
Rebuild23 shared national fronts involving France, Brittany and Burgundy.
Retain ownership, standardized surviving IDs, coasts, water, gameplay and assets.
Update affected links and data references, preserving authored Area names/IDs.
New campaign required. See MAP_CLEANUP_V221.txt and VALIDATION_V221.txt.

v220 National borders only
Reconstruct shared borders between different owners on World and Japan without
remeshing province interiors. Internal same-owner borders, IDs, province records,
connections, coastlines, water and all gameplay systems remain unchanged.
Bake affected retained geometry offline for the current GPU renderer. Matching
before/after images are supplied. Some unsafe/short/inexact contacts are retained;
this is not a claim that every angular national segment has been eliminated.
New campaign required. See NATIONAL_FRONTS_V220.txt and VALIDATION_V220.txt.

v219 Russia, Mongolia and Japan regional rebuilding
Rebuild existing provinces across national boundaries while preserving IDs,
counts, owners, capitals, coasts and water. Update Japan on both World and the
standalone campaign. Retain protected terrain and inherited island pieces.
Bake affected geometry offline for the current GPU renderer; runtime simulation
and rendering algorithms are unchanged. Matching before/after images accompany
each regional change. New campaign required. See REGIONAL_REBUILD_V219.txt and
VALIDATION_V219.txt for results, limitations and graphics workload measurements.

v218 Regional rebuilding: East Africa, India and Persia
Rebuild326 existing provinces and jointly adjust eight neighbouring national
fronts. Preserve every province ID, owner, capital, coast and water zone; World
remains3,140 land /3,656 locations. Geographic guides and smaller organic curves
apply across national borders. Six protected impassable/uninhabited locations
remain intact. Bake retained geometry offline for the current GPU renderer.
No old renderer restored, per-pan remeshing or simulation algorithm change.
New campaign required. See REGIONAL_REBUILD_V218.txt and VALIDATION_V218.txt.

v217 National outline rebuilding
Remove the national-owner boundary exemption from offline regional authoring.
Revisit the World map, including earlier rebuilt areas:456 paired shared-front
edits change623 province shapes. Province counts, standardized IDs, owners,
centres, capitals, connections, coastlines and water remain unchanged. Some
angular sections remain protected by topology/anchor guards, not ownership.
No per-pan or per-turn remeshing. New campaign required for the revised map.
See NATIONAL_FRONTS_V217.txt and VALIDATION_V217.txt for scope and measured cost.

v216 Coastal edges and southward regional rebuilding
Continue through Anatolia/Caucasus, the Levant, Arabia and the Horn of Africa.
Bound the organic edge construction so coastal province stems get proper curves;
add geographic/front fits, five narrow crest barriers and two interior desert
impassable locations. Every regional increase stays below 15%. Keep all original
IDs; add21 standardized WLD IDs. World now has3,140 land /3,656 total locations.
All water and other campaigns retain their geometry. No runtime remeshing added.
New campaign required for this setup. See SOUTHWARD_REBUILD_V216.txt and
VALIDATION_V216.txt for scope, geographic evidence, limitations and measurements.

v215 Anatolian organic regional rebuild
Rebuild44 Asian mainland Anatolian provinces into50: six additional provinces,
with relaxed organic cells and finer shared irregular borders. Existing coast,
owner/controller fronts, impassable terrain, Thrace and islands remain fixed.
All existing province IDs survive; new World total3,119 land /3,635 locations.
Local Areas, geographic names, demographics and affected market centres follow
this layout. Sea zones and both other campaigns remain unchanged. Start a new
campaign for the new setup. Details: ANATOLIA_REBUILD_V215.txt / VALIDATION_V215.txt.

v214 Diplomacy shortcuts and compact header
Restore embedded-map Shift+right-click diplomacy by preserving Windows mouse
modifier flags and press-time Shift state. Menu flags now support Shift+right-click
for that nation's Diplomacy tab; ordinary flag actions remain. Remove the four-card
Turn/Phase/Territories/Armies dashboard row. National indicators remain.
Details and native verification: DIPLOMACY_INPUT_V214.txt / VALIDATION_V214.txt.

v213 Army markers and European starting ownership
Army plaques/flags/selection frames are20% smaller, routes20% thicker, with one
arrow at the final curved destination. Camera changes do not rebuild the route.
Seven neutral World1400 provinces receive supported regional owners; new tags:
Albania, Croatian coastal lordships, Aquileia, Cammin and Livonia. Existing owned
provinces and all geometry stay unchanged. Albanian/Croatian provinces aggregate
several1400 jurisdictions; see MARKERS_AND_EUROPE_V213.txt for exact limitations,
source references and banner attribution. New starting setup needs a new campaign.

v212 Geographic province and Area names
All 5,152 locations and 1,094 Areas across the three supplied campaigns now have
geographic display names from GeoNames/Natural Earth towns and physical features.
IDs and map geometry stay unchanged. Select Provinces for fitted curved province
names; Areas now includes fitted Area names. Explored fogged geography is labelled,
TI is hidden. The editor includes both name modes. Layout runs in bounded background
batches and remains cached during panning/zooming. Full World first-use names take
noticeable background time; the extra retained atlas uses 16 MiB. Details, source
attribution and reproducible assignments: GEOGRAPHIC_NAMES_V212.txt.

v211 Army controls and timed buildings
Country-name checkbox joins the other overlays; Neutral receives no country label.
Armies keep centered flag/strength plaques while moving; foreign non-allied counts
and details are unknown. One thicker curved route replaces arrows at every leg.
New orders before halfway replace the current leg with a fresh full duration;
province inspection clears army selection. Normal recruit buttons queue units,
with five pending units maximum and no redundant queue row. Buildings now take
30/60/90/120 days by type, configured in construction.json. Pay at start; effects
begin on completion. Occupation pauses construction; ownership loss cancels it.
Pending projects save/load in format78. See CONTROLS_AND_CONSTRUCTION_V211.txt
and VALIDATION_V211.txt for exact rules, native checks and rendering-cost limits.

v210 Calculation efficiency and smaller spikes
Retain market layout across unchanged days; track relevant nested inputs and
preserve existing capacity-update timing. Batch AI offers, reuse local army/
diplomacy calculations, slice national/market work, and index arrival deadlines.
Preset seconds/day and mechanics remain unchanged. World35days: mean scheduled
calculation622.81->462.41ms (25.75% less); longest callback214.93->92.28ms (57.07%
less). Japan14wartime days:19.82% lower mean. All49 daily canonical states match
v209. These exclude painting/startup/waits and are not a universal50% speedup.
See ENGINE_DIAGNOSTIC_V210.txt and VALIDATION_V210.txt for tests and limitations.

v209 Province identities and war declarations
Separate geographic display names from standardized WLD/JPN/NAM IDs. Editor
rename/search and configuration export keep them separate; old-ID saves migrate
in memory. All5152 locations, geometry, cached raster arrays and assets retained.
Declare War now opens a paused CB/objective/coalition preview with optional ally
calls. AI weighs coalition strength, active fronts, stability and exhaustion.
War-score work uses one province aggregate per update. Isolated synthetic median
346.1->18.0ms (94.8% less); not a full-day or graphics speed claim. Preset pacing
unchanged. See WAR_DECLARATION_V209.txt, PROVINCE_IDENTITIES_V209.txt and
VALIDATION_V209.txt. Focused59tests and native Windows World smoke test passed.

v208 Engine and history cleanup
Remove the unused pre-real-time end-turn dispatcher and AI compatibility wrapper;
keep live daily stages and startup. Market rebuilds reuse the read-only previous
ledger and skip redistribution of zero stocks. No new cache or rule changes.
Seven-day World v207/current comparison: mean scheduled calculations2202->1916ms,
13.01% less; all7 daily game states match. Isolated sparse-stock rebuild median
575->183ms (68.15% less); synthetic component result, not a whole-game speedup.
One serial seven-day pair, painting/preset waits excluded. Not directly comparable
to the v20735-day window. Preset pacing, save78, maps/data/assets stay unchanged.
709 history entries through v190 moved to Legacy/retired_through_v190, preserving
original paths (workspace files in workspace_history). Shared geometry helpers
needed by the editor/newer tools remain active; see the retirement manifest.
Earlier README/CHANGELOG references to those audits now resolve under that Legacy
folder. Legacy is excluded from release ZIPs. v207 ZIP and preserved v203 retained.
See ENGINE_DIAGNOSTIC_V208.txt and VALIDATION_V208.txt for checks and limitations.

v207 Real-time calculation efficiency
Keep all preset seconds/day. Controlled v206 comparison: World35 days mean
scheduled calculation3291.53->1609.49ms (51.10% less); callback work50.41% less.
Japan14 wartime days478.18->386.78ms (19.11% less). All49 daily canonical game
states match. One serial pair per map; map/sidebar paint and preset waits excluded,
so this is not a universal50% or graphical performance claim. Worst World callback
still569ms. See ENGINE_DIAGNOSTIC_V207.txt for method, scope and remaining work.
Reduce repeated market, manpower, army-presence and estate work; let cheap stages
share the existing8ms scheduler budget. No new retained simulation caches or
mechanics changes. All content/geometry/assets and save78 retained. Focused and
native validation details: VALIDATION_V207.txt. v206 ZIP remains available.

v206 Europe and Middle East neutral ownership (new campaigns)
Fill9 existing neutral World1400 provinces. Add Nellenburg, Doger Urfa and Jarwanid
local polities; fill gaps for Austria, Burgundy/Flanders, France, Hungary and Bosnia.
Province geometry, existing owners, Siberia and other maps remain unchanged.
Three extra active nations add unmeasured AI work. No graphics or speed-budget
increase; no GUI verification. Starting ownership is approximate at map resolution.
Sources, deferred cases and caveats: HISTORICAL_OWNERSHIP_V206.txt and
 data/scenarios/neutral_ownership_1400_v206.json. New flag banners are placeholders.
Nine focused content/indexing checks and compilation; see VALIDATION_V206.txt.
Save78 retained; start a new campaign. Expanded tag lists can reject older saves.

v205 Historical neutral ownership (new campaigns)
Fill20 existing neutral World1400 land provinces: central Tibet, Garha-Mandla,
Sadiya, Kali Kumaon, Tanah Datar, Ming Yunnan/Hainan/Hexi and southern Gampola.
Add5 World-only tags: TIBT, GOND, CHUT, KUMA, PAGA, with flags and capital metadata.
Every assignment has sources/caveats in data/scenarios/neutral_ownership_1400_v205.json.
Siberia, all existing owners, impassable/uninhabited land, borders/connections,
other maps and the v204 real-time simulation are unchanged. This is an incremental
historical pass, not a complete worldwide certification. Banners are gameplay
placeholders. Nedong uses an explicitly documented nearby capital proxy.
More active AI tags add work; no speed-budget increase or GUI verification claim.
Save format remains78. Start a new campaign for the changed starting setup;
older saves retain their starting state and can reject changed country lists.
See HISTORICAL_OWNERSHIP_V205.txt and VALIDATION_V205.txt.

v204 Pausable real-time simulation (testing)
Keep v203 separately in C:\Riski\World_Conquest_v203_preserved and its original ZIP.
Working launchers run v204: pausable daily clock, safe queued player commands,
national maintenance/planning stages followed by shared movement/combat resolution.
Moving flags stay at their current-leg source until arrival, with route arrows;
no interpolation or animation-only redraws. Combat has Morning/Noon/Dusk exchanges
only, with simultaneous losses and existing unit-specific damage modifiers.
Save78/combat schema2; start a new campaign. Loading pauses and restores clock
progress. Preserved v203 can open its own older saves.89 focused tests, compilation
and automated World/Japan native checks pass; Japan save/load roundtrip passes.
No total speedup or manual gameplay claim. Heavy atomic callbacks still limit
clock speed. See REALTIME_SIMULATION_V204.txt and VALIDATION_V204.txt.

v203 Moving overlays and zoom
Maximum zoom12x. Separate moving flags/frames/routes/arrows from static overlay
batches, sharing existing atlas/assets. Thicker movement lines/arrows/frames.
Retain FoW filtering, picking and numeric layer order. Save77, mechanics unchanged.
See MOVING_OVERLAYS_V203.txt for scoped native checks and benchmark measurements.
12x exceeds the previous measured range; no increased graphics budget accepted.

v202 France/Germany density
World: France75->90 provinces (+20%); Germany61->74 (+21.3%, rounded upward).
Map-guided local remeshing adds28 net provinces. River/administrative cuts and
shared organic curves replace interiors without changing historical ownership.
Two old sliver provinces merge into same-owner neighbours; add roomier replacement
subdivisions. Existing offshore island stays part of an enlarged Saxon province.
World3113 land/3629 total. Other maps, coastlines, sea zones and assets unchanged.
Four focused tests, compilation and native GPU/editor/game checks pass.
Paired draw median/p95 -3.8%/-3.0%; prepared arrays slightly smaller. These are
scoped draw measurements, not end-to-end latency or turn-speed guarantees.
No new runtime renderer behavior. Start a new campaign (save77).
See FRANCE_GERMANY_V202.txt for scope/guards and VALIDATION_V202.txt for measured
workload/performance warnings. The accepted graphics budget is not raised.
Complete ZIP excludes Legacy and candidate authoring folders.

v201 Stable country names, Austrian subdivisions and historical tags
Country names are enabled by default after user acceptance. Once laid out, fog,
capital visibility, occupation, panning, zooming and discovery do not recenter
names. Observed ownership transfers / colonization invalidate affected owners.
Explicit size/name edits retain previous anchors where text still fits; omit
unsafe text instead of relocating it. New map/renderer sessions build fresh paths.
Capital text removed; capital markers retain their visibility and layering rules.
World: two largest Austrian provinces become eight, adding six net provinces.
Natural Earth Austrian state boundaries and the Inn guide internal subdivisions;
existing Austrian external footprint, other land and every sea zone retained.
World3085 land/3601 total; North America530/860; Japan496/663 unchanged.
Add20 starting regional polities and20 additional core-only medieval revival tags
on World only. Historical seat assignments are approximate; sources, dates and
contested/dependency cases are documented, not a global historical certification.
New flags are explicit gameplay placeholders. Existing cores remain intact.
Editor: Culture/Religion tab now has a culture selector and bulk100% culture
button; mixed-percentage editor remains. Religion retained; Undo/export supported.
Performance warning: Austrian paired GPU median10.14->11.14ms (+9.9%),
p95 16.34->15.79ms (-3.3%); neither a speedup nor an end-to-end latency claim.
Twenty additional starting AI polities increase simulation load; no turn-time
benchmark or accepted performance-ceiling increase is claimed.
26 focused tests, compilation and native game/editor/GPU checks pass.
Start a new campaign (save76). Complete ZIP excludes Legacy/candidate folders.
See CHANGES_V201.txt, HISTORICAL_TAGS_V201.txt and VALIDATION_V201.txt.

v199 Alaska, topology repairs and Inner Austria
Alaska now has ten provinces on World and North America, retaining its modern
Canadian frontier. Repair disconnected mainland fragments and thin administrative
slivers globally; keep real offshore islands. Extend Austria through Carniola to
Trieste. Preserve every sea polygon, impassable footprint and background asset.
World3075 land /3591 total; North America526 /856; Japan496 /663.
COUNTRY_LABELS_STEPS.txt saves the requested curved short-country-name design;
labels are not implemented yet. Start a new campaign (save74).
Performance warning vs v198: World p95 draw +3.3%, NA +0.6%; World border
instances +0.7%. Medians improve3.1-3.4%; no accepted ceiling is raised.
Draw probes are not end-to-end pan/zoom or turn benchmarks. Testing status retained.
Notes: REGIONAL_REBUILD_V199.txt; validation/limits: VALIDATION_V199.txt.
Complete release ZIP excludes Legacy and candidate working directories.

v198 editor memberships and regional rebuild
Editor Area / Market tab sets memberships and moves the sole Market centre.
Undo, export/reload, merge/divide preserve settings; invalid centre edits reject.
Rebuild Alaska interior, Germany/Balkans, Eastern Europe and Central America;
World Iceland now four provinces. Fix Austrian core and Straubing placement.
Modern country guides intersect existing historical fronts; no rectangular splits.
World3124 land /3640 total; North America568 /898; Japan496 /663 unchanged.
Coasts, water, impassable footprints, dimensions and background assets retained.
Performance warning vs v197: paired regional GPU median +7.0% World, +2.5% NA;
p95 +9.6% World, +3.1% NA. Array memory +1.7%/+3.4%. Testing status retained.
These are draw-only probes, not full input latency or turn-time benchmarks.
Start a new campaign (save73). Complete release ZIP excludes Legacy.
Notes: REGIONAL_REBUILD_V198.txt; checks/limits: VALIDATION_V198.txt.

v197 environments, Areas and shared historical markets
Add Marshland/Savanna terrain and Farmlands vegetation; update208 provinces.
Areas subdivide Regions in both game and editor, with area names in details.
Markets grow across borders from historical centres, rather than national capitals.
Participants share market prices/boards while retaining separate national goods.
55 World hubs,5 North America hubs,3 Japan hubs; market buildings improve throughput.
Province counts, geometries and assets retained. Start a new campaign (save72).
Data/modding notes: ENVIRONMENT_AREAS_MARKETS_V197.txt; validation: VALIDATION_V197.txt.

v196 editor environment and markets views
Map Editor now includes Terrain, Vegetation and starting Markets mapmodes.
Mode switches retain existing province Canvas IDs. Market grouping uses the
runtime rebuild rules on the working configuration, including unsaved edits.
Removed28 redundant non-touching Ocean links (World4, Japan24), preserving
exploration connectivity. Province counts/geometry/assets unchanged; save71.
Regional counts and environment inventory: EDITOR_MODES_V196.txt.
Validation: VALIDATION_V196.txt (3 focused tests and native editor checks).

v195 European shared border rebuild
Germany/Central Europe, Balkans, then remaining Europe; smaller curves,
Fresh partition pass covers 782 provinces, including 62 German seat jurisdictions;
62 final geographic fits. All 798 European provinces retained, within +/-15%.
Impassable areas and all other maps preserved.
Fresh save 71. See EUROPE_REBUILD_V195.txt and VALIDATION_V195.txt.

v194 Europe/Greenland and Arctic boundary
Europe 783->798; geographic fits: 64; Australia 20 coastal cells naturalized further.
Greenland: six total per map (five coastal + one impassable ice interior); European crests.
World north cropped to Cape Fligely latitude (pixel-rounded); height 1241.
world_1400: 3082 land/3598 total; north_america: 536 land/866 total; japan_1400: 496 land/663 total
Fresh campaign: save 70. See REGIONAL_REBUILD_V194.txt and VALIDATION_V194.txt.

v193 Coastal Australia, curved Japan and American rebuilds
Australia: 20 coastal provinces + 1 impassable interior; Canada: 30% fewer playable cells on both maps.
Both Japanese campaigns reworked, including old straight clan fronts.
Latin America/Mexico rebuilt; supported high crests added; water/assets retained.
world_1400: 3071 land/3590 total; north_america: 576 land/906 total; japan_1400: 496 land/663 total
Fresh campaign: save  69. See REGIONAL_REBUILD_V193.txt and VALIDATION_V193.txt.

v192 Canada/Australia regional rebuild
world_1400 / Canada: 205->217
world_1400 / Australia: 8->8
north_america / Canada: 212->224
US state layouts, political fronts, coasts, protected terrain and all water retained.
Fresh campaign:save68. See REGIONAL_REBUILD_V192.txt and VALIDATION_V192.txt.

v191 Remaining Africa regional rebuild
145->153 cells across Central/East Africa, Southern Africa and Madagascar.
Completed northern pass, protected terrain, political fronts and water retained.
World 3112 land/3631 total; other maps unchanged. Fresh campaign:save67.
See REGIONAL_REBUILD_V191.txt and VALIDATION_V191.txt for scope and measured costs.

v190 Japan/northern Africa and connected terrain
Both Japan maps and northern Africa rebuilt; conservative high-crest barriers
and global disconnected land-fragment repair. Sea zones/backgrounds preserved.
Fresh campaign: save66. See REGIONAL_REBUILD_V190.txt and VALIDATION_V190.txt,
including measured rendering costs. Legacy excluded from release archives.

v189 Remaining Asia regional rebuild
624->671 land cells across six remaining Asian regions, within10% per region.
World3076 land/3595 total; other maps/water unchanged. Fresh campaign:save65.
Old audit/info artifacts through v180 removed; source-referenced inputs retained.
Future ZIPs exclude Legacy directories. See REGIONAL_REBUILD_V189.txt and
VALIDATION_V189.txt for scope, checks and measured costs.

v189 Asian regional rebuilds and denser India
Indochina55->59,Tibet61->65,Persia34->36,Mongolia56->60:all increase below10%.
India107->152 through a complete organic remesh,not45 local province splits.
All original IDs,historical fronts,protected terrain and sea zones retained.
World3029 land/3548 total. Start a fresh campaign:save64.
See REGIONAL_REBUILD_V189.txt and VALIDATION_V189.txt for scope and measured costs.

v187 regional organic rebuild
China285->228,India133->107,coastal Brazil20->16 provinces rebuilt with irregular shared edges.
Surviving IDs,historical fronts,sea zones and other maps retained.
World2970land/3489total. Fresh campaign:save63. See REGIONAL_REBUILD_V187.txt and
VALIDATION_V187.txt for scope, data provenance and measured graphical costs.

v186 main-map southern promotion and modern US state layout

Approved southern organic45-province layout is integrated. US provinces on World
and NorthAmerica follow modern state guides,with organic internal subdivisions
and preserved historical ownership fronts. Existing IDs/sea zones/assets remain.
World3057land/3576total;NorthAmerica631/961;Japanunchanged. Fresh campaign:save62.
See US_STATES_AND_ORGANIC_V186.txt and VALIDATION_V186.txt for scope/measurements.
The separate southern experiment remains an approved comparison/control snapshot.

v185 isolated organic-map experiment

Open Run_Southern_Organic_Editor.bat, or choose the Experiment entry in the editor.
Run_Southern_Organic_Game.bat playtests it with a fresh campaign/separate saves.
Southern passable provinces30->45, using an irregular shared curved partition.
The complete world configuration is in configurations/southern_organic_experiment.
At v185 built-in maps were unchanged. The approved southern layout is adopted in v186.
See ORGANIC_MAP_PROTOTYPE_V185.txt and VALIDATION_V185.txt, including the three
bounded subpixel coast differences and scoped+1.86%GPU median/+0.324%array cost.

v184 southern South America L/T continuation

Soften two L bends and eight uneven three-way joins across15 existing provinces.
Retain historical fronts, the v183 administrative fits, coasts, IDs and records.
Shared local patches and cached outlines are authored offline. Save61 unchanged.
See SOUTHERN_BORDERS_V184.txt and VALIDATION_V184.txt.
Scoped alternating GPU median8.51->8.56ms; arrays+0.097%. No raised limits or
manual acceptance; earlier performance warnings remain recorded below.

v183 southern South America first pass

Six existing provinces reshaped: two modern Argentine administrative-guide fits
and one restrained curve on an artificial internal line. Historical ownership,
coasts, sea zones, IDs, other maps and assets are retained. Save61 unchanged.
See SOUTHERN_SOUTH_AMERICA_V183.txt and VALIDATION_V183.txt.
WARNING: map-only alternating GPU probe median +10.03%; arrays +0.034%.
No performance ceilings raised; manual performance acceptance still pending.

v182 non-European density and artificial T junctions

The densest half of non-European regions with at least 40 land provinces have
20% fewer provinces, rounded to whole merges. Africa and South America are
explicitly included. Europe land records, geometry and guard fills are unchanged.
Safe artificial T junctions become curved shared junctions; protected coastal,
European and unsafe cases remain itemized in BORDER_AND_DENSITY_V182.txt.
Merges preserve owner/controller borders, capitals, cores/claims and weighted
culture/religion shares. Source background/flag assets and renderer stay intact.
Save 61: start a new campaign; old province IDs have been removed.
See VALIDATION_V182.txt for focused checks and scoped GPU costs; no performance
ceilings were raised and no manual playthrough is claimed.
Draw-array changes versus v181: world_1400 +7.74%, north_america +5.05%, japan_1400 +9.17%.
These new geography sets await manual performance acceptance; the renderer
implementation and previous acceptance limits are unchanged.

v181 physical and modern-map border naturalization

Reshaped 39 existing province pairs (78 provinces): 31 on World, one in Mexico
on North America, and seven on Japan. Nineteen pairs follow retained river/lake
references; 20 use modern country or administrative boundary paths within the
same historical owner/controller. Modern ownership is not imposed on 1400.
IDs, province counts, location records, capitals, neighbours, cores/claims, sea
zones and coasts are unchanged. Fits that worsen guide distance, create small
fragments or change third-neighbour contacts are rejected. No new microprovinces.
Only offline geometry and border/raster caches change; runtime rendering remains
unchanged. Save format 60 is retained. Restart the game/editor to load new meshes.
See BORDER_NATURALIZATION_V181.txt and VALIDATION_V181.txt. World draw arrays grew
about 0.21%; a short paired draw sample was about 6% slower. Performance limits
were not raised. This pass improves fidelity and does not claim a speedup.

v180 worldwide microprovince cleanup

Merged 240 tiny/sliver land provinces into adjoining provinces:
- World 1400: 3,729 -> 3,493 land / 4,012 total locations.
- North America: 641 -> 638 land / 968 total locations.
- Japan: 648 -> 647 land / 814 total locations.

Targets use nearest representative-point distance, with matching ownership as a
tie-break. Retained province details prevail; cores and claims are combined.
Capital IDs and owners, isolated islands and mountain barriers are preserved.
World retains 27 micro-sized locations: 14 isolated locations, 10 barriers and
three protected capital seats. No eligible microprovinces remain under the rules.
Exact source coverage, coasts, sea zones, backgrounds and assets are retained.
Connections, regions, demographics, names and offline raster/border caches agree
with the merged IDs. No runtime GIS work was added.
Save format 60: start a new campaign. Manual world configurations remain intact.
See MICROPROVINCES_V180.txt and VALIDATION_V180.txt. No speedup is claimed and no
performance limits were raised. Only relevant focused checks were run.

v179 live capitals / Austria colour
Capitals follow legal ownership. Losing the capital relocates it to the owned,
inhabited passable land province with highest total development (ties by ID).
Owned capitals remain in place; occupation alone does not relocate them.
Eliminated tags have no capital marker or country label. Revival selects an owned
seat, and recapturing the old capital does not reset a relocated seat. Live seats
are saved by tag; format59 saves without this optional field resolve on load.
Austria's default country map colour is white; saved custom palettes are retained.
Focused verification is recorded in VALIDATION_V179.txt. No geography, geometry,
assets, renderer pipeline, simulation timing or accepted performance limits changed.

v178 regional density reduction / Native tags / historical cores
Reduce land count by at least20% in each requested region, densest eligible pairs
first. World4061->3729land, NorthAmerica802->641;sea zones retained. Geography,
connections/catalogs and percentage profiles reconciled;no newmicroprovinces.
7localNative tags;12dormant former-owner tags and26dated1390-1399core entries.
Global ownership plausibility screen,connected Egypt-Levant chain,legitimate
Cilician Mamluk enclaves retained;Vienna/Pamplona and Pisa corrections.
No full-atlas historical certainty claimed;19newflags are placeholders.
Format59:newcampaign. Province-based starting balances change with fewer nodes.
See DENSITY_AND_CORES_V178.txt and VALIDATION_V178.txt. No raised performance
ceilings;shortWorldGPU sample slightlyslower despite lower prepared-array bytes.

v177 calculation spikes and ordered fixed-ID world review
Repeated economy/military repair during an inspected UI refresh now runs once
per presentation transaction: controlled median blocking refresh -56.4%, worst
-62.5% (not a whole-turn CPU guarantee). 35 pre-geography daily state hashes match.
Explicit turn work/slice/presentation timing added. See ENGINE_SPIKES_V177.txt.
All 18 requested regions reviewed in order using approximate supported cores;
unknown state control Neutral, with demographics retained. World 4061land/4580total,
NorthAmerica 802/1132 unchanged; 324/36 existing shapes revised, 19 new tags,
4 whole-province mountain barriers. No new IDs/microprovinces; sea zones retained.
Modern lines guide same-owner internal edges. Native ownership is concentrated
in supported cores; colonization is still TODO. Placeholder banners/uncertain
seats are explicit. Format58: start a new campaign. See ORDERED_WORLD_REVIEW_V177.txt
and VALIDATION_V177.txt. More active tags add simulation work; no raised performance
ceilings. Japan, manual configuration, existing assets and Legacy are retained.

v176 fixed-count historical borders: East/mainland Southeast Asian cores
World1400 remains4,061land/4,580total. No new province IDs or subdivisions.
Reshape50existing provinces:21historical pairs and4river-guided pairs. Correct
Yunnan and mainland Southeast Asian cores;addDaiViet,Champa,LanNa,LanXang tags
using existing provinces. Correct Ayutthaya/Angkor capital placement. Coasts,
water,crests,other maps and existing assets retained. Historical lines remain
approximate;further regions await review. Four additional states add simulation
work despite fixed province count. Format57:newcampaign. See HISTORICAL_ASIA_V176.txt
and VALIDATION_V176.txt. Keep reshaping existing provinces in future border work.

v175 Nordics and Eastern Europe
World1400:4,061 land/4,580 total (+32). Correct Norwegian historic landscapes,
Danish eastern lands,Swedish Finland,Novgorodian Karelia and Teutonic Gotland;
retain1400Lithuanian Smolensk. Eight authored guides plus two physical lake-border
edits. Kalmar crowns remain distinct;coasts,water,crests and other maps retained.
Approximate historical outlines,not surveyed1400GIS;no new tags. Format56:new
campaign. More provinces add simulation work;no raised performance ceilings.
See HISTORICAL_NORDIC_EASTERN_V175.txt and VALIDATION_V175.txt.

v174 Greece/Anatolia and the next Indian historical cores
World1400:4,029 land/4,548 total locations (+77). Thirty-two moddable guides
separate Greek/Aegean holdings and smaller Anatolian states,then review selected
Indian cores. Add16tags;restore Venetian Athens/Crete/Euboea/Corfu,Hospitaller
Rhodes,Lusignan Cyprus,Genoese Chios/Famagusta,Thebes,Ioannina/Arta and Tocco.
Add Sinop,Erzincan,Dulkadir/Ramazan;retain the pre-Ankara Ottoman core. Continue
with Jaunpur and autonomous Gujarat/Malwa governorships,Delhi/Bahmani/Vijayanagara
cores. Fix representative Gulbarga/Hampi and bounded Venice/Treviso capital data.
Coasts,water,impassable crests/links and prior editor/developer controls retained.
These are approximate local-control envelopes,not a completed historical atlas.
New state banners are placeholders. More states/provinces add simulation work.
Prepared drawing data+0.44%;performance acceptance limits are unchanged. Format55:
start a new campaign. See HISTORICAL_AEGEAN_INDIA_V174.txt,VALIDATION_V174.txt.

v173 editor and developer controls
The map editor has Zoom in/out buttons beside Fit map/height. Buttons and mouse
wheel reuse retained Canvas items. The initial view fits after layout settles.
Game menu keeps the single Developer:FoW/TI off toggle;the toolbar duplicate is
removed. Developer:neighbours declare war starts wars for unique neighbouring
owned land pairs,including the player. Existing truces/subject rules,war campaigns,
stability penalties and player war notifications apply. Already active wars are
skipped. Alliances/pacts may be broken by this deliberate developer action.
Many simultaneous wars can increase simulation cost;no new drawing data was added.
Province setup/assets/save format54 unchanged. See VALIDATION_V173.txt.

v172 historical geometry: North Africa and the Middle East
World1400 now has 3,952 land locations / 4,471 total (+78 land). Thirteen explicit
moddable historical envelopes revise Maghrib, Tripoli, Egypt/Levant, Anatolia,
Caucasus, Iraq and Iranian plateau. Add Tripoli, Trebizond, Georgia, Shirvan and
Jalayirids. Unify Syria with Cairo;correct Qara Qoyunlu's early seat to Van.
Source coasts/sea zones/impassable crests preserved;population profiles inherited.
This is an incremental, approximate reconstruction;the remaining world needs
further passes. Format54:start a new campaign. Five new placeholder banners.
Prepared drawing data +0.80%;land count +2.01%,with additional simulation work.
Warmed interleaved map-only samples show +2.78% median GPU-finish time;short
native probes are functional checks,not a raised performance acceptance limit.
See HISTORICAL_AFRO_ASIA_V172.txt and VALIDATION_V172.txt for scope and evidence.

v171 historical geometry: central and eastern Europe
World1400 now has 3,874 land locations / 4,393 total (+155 land). Explicit
historical frontier envelopes cut the source polygons; this replaces coarse
shared cells with separately addressable territory. Includes Bohemian/Polish/
Lithuanian and Order frontiers, Mazovian duchies, selected Hungarian/Balkan
frontiers, Moldavia, western Russian principalities, and shared German cells.
The Danube and Dniester use retained river polylines. Add 14 tags, including the
previously missing Ottoman state. Keep source coasts, sea zones, impassable crests
and existing passes. Provincial demographics are inherited, not converted with
ownership. These are documented generalized historical frontiers, not exact GIS
reconstructions. Greece/Albania and other smaller jurisdictions need further work.
Prepared arrays +1.34% over v170; more provinces/states also add simulation work.
World1401 stays archived; Japan/North America and manual configuration unchanged.
Format53: start a new campaign. See HISTORICAL_EUROPE_V171.txt and
VALIDATION_V171.txt for scope, sources, checks and performance limits.

v170 active campaigns and European ownership
Active campaigns: World1400, Japan1400 and North America. World1401 is retired
from selection and moved, with its background/reference catalogs, to
Legacy/archived_v170. Default game/editor map is World1400. Older audit/info
files through v140 are archived there with a SHA256 manifest; runtime assets,
modding sources and required research/vendor dependencies remain available.
World1400: 53 ownership corrections; 11 new German states, distinct Naples color,
Nice assigned to Savoy. Bavaria now represents its four contemporary branches;
Meissen and Thuringia are separate from Saxony-Wittenberg. Restore several older
German tags on World1400 and correct their representative capital provinces.
This pass uses existing coarse province shapes and approximate political cores;
small shared-cell jurisdictions remain aggregated. No polygons/locations added.
New flags are clearly labelled gameplay placeholders. Format52: new campaign.
See EUROPE_AND_ARCHIVE_V170.txt and VALIDATION_V170.txt.

v169 historical frontiers and impassable crests
Continue naturalization with nine shared geographic paths and approximate 1400
western European frontiers. Add Granada; correct selected English, French,
Iberian, Burgundian, Swiss and north Italian ownership and the Genoese capital.
Separate Corsica from an old merged mainland/island province without a land bridge.
Add 32 neutral, uninhabited, disconnected high-crest locations across both world
maps: Alps, Caucasus, Carpathians and Pyrenees. Named passes remain open.
World1400: 3719 land / 4238 total; World1401: 1459 land / 1911 total.
Japan and North America retain their v168 geometry. Water zones/connectors and
source land coverage are preserved. A source-validated offline land raster guard
closes new float32 fill seams; source picking/movement polygons are unchanged.
Additional geometry exceeds previous data: see the workload warning and measured
checks in VALIDATION_V169.txt. Historical borders are approximations, not an
exhaustive historical GIS reconstruction. Format51: start a new campaign.
See HISTORICAL_FRONTIERS_V169.txt for sources, scope and limitations.

v168 worldwide borders and island connectors
247additional shared land paths across4maps using river and modern administrative
references;previous lake/river/high-ground edits retained. Germany modern-footprint
province centres:World1400 40->46(+15%);World1401 45->52(+15.56%,rounded up).
Splits preserve historical owners;district lines are approximations,not claimed
1400duchy reconstructions.58physical island connector sea zones;all passable land
belongs to one land/Sea Zone graph per map,excluding Ocean/impassable locations.
Landlocked basins remain separate;World1400 includes the NorthAtlantic island
chain and Australia/NewZealand. World1401 retains its Australia omission.
Existing prohibition on army sea entry remains;these are map/exploration links.
Land/totalwater coverage conserved;shared border/fill caches rebuilt offline.
Assets/manual source preserved. Format50:start a new campaign.
See WORLD_GEOGRAPHY_V168.txt and VALIDATION_V168.txt for results and limits.

v167 lake shores and other geographic barriers
51additional shared land paths:13lake-shore sections,31rivers,6coarse mountain
axes and1salt-flat margin. Includes Lake Superior,Balkhash,Biwa,Titicaca and
Great Bear;prior v166 edited provinces are preserved. All location data,IDs,
ownership,coastlines,water fills and movement rules remain unchanged.
Closed shore rings use the shortest arc across the closing-coordinate seam.
Explicit reservoirs/modern dam metadata are excluded;reference dates are kept.
These are generalized geographic guides,not reconstructed1400shorelines or
surveyed mountain ridges. No new lake water locations or blocked connections.
11focused/351compile/46GPUviews/nativegame+editor pass;no manual acceptance.
Prepared geometryWorld+0.073%/World1401+0.009%,Japan/NA slightly smaller;
previous performance warnings/ceilings remain,no speedup claim.
Versionv167/saveformat49:new campaign. See GEOGRAPHIC_BARRIERS_V167.txt and
VALIDATION_V167.txt. Moddable source:data/scenarios/geographic_border_guides.json.

v166 geographic land borders and sea strokes
Adjust41shared land paths using geographic references:38river sections and
3coarse mountain axes. Province IDs,owners,centres,location data,water geometry,
assets and manual source are unchanged. Broad mountain guides are not surveyed
ridgelines. Read GEOGRAPHIC_BORDERS_V166.txt for sources and limits.
Restore globally noded sea borders after the v165 bake regression;preserve short
water junction edges in the builder,editor and uncached renderer.
8focused tests/349compile/28GPUviews/62791water transitions/nativegame+editor
pass;no manual acceptance or speedup claim. Slight World prepared-array increase
+0.051%;others slightly smaller. Prior performance warnings remain.
Versionv166/saveformat48:new campaign. See VALIDATION_V166.txt.

v165 Japan redesign
Japan1400 consolidates72small same-clan districts:648land+150seas+10oceans=808.
World1400 consolidates5Japan districts:3591land+464seas+29oceans=4084.
World scale omits Shiba, So, Toki, Rokkaku and Chiba; their local territory goes
respectively to Togashi, Shoni, Isshiki, Ashikaga and Kamakura Ashikaga. These
are cartographic authority proxies, not claimed historical annexations.
All34clans remain playable on the standalone Japan map, which has enough space.
A bounded shared field naturalizes Japanese inland borders. Shores, all water
geometry, unrelated land, assets and manual europe_1400_m source are preserved.
Prepared arrays:World+0.15%,Japan+15.89%vs v164; WARNING:Japan exceeds previous
geometry workload. No accepted performance ceiling raised, no speedup claim.
Format47,new campaign required. Read JAPAN_REDESIGN_V165.txt / VALIDATION_V165.txt.

v164 coast-only water rebuild
All previous water IDs are replaced on four maintained maps. Coastal sea zones
come only from playable province-location components; no background-only island
zones, fragment connections or offshore sea corridors. Land data and assets
remain unchanged. Remaining water is Ocean/TI. New campaign required:format46.
A derived subpixel water fill cache prevents sampled raster cracks; authoritative
polygons, graph and land borders stay exact. No additional render pass.
15 focused cases/337 sources compile;16GPU views,16sea picks,5cut probes and
native World1400 startup pass. No manual visual/gameplay acceptance.
Prepared geometry uses less memory on all maps. WARNING:short native zoom median
16.7->33.3ms and process RAM about20MB higher; warm frames/pans similar. No raised
accepted speed ceiling, no turn benchmark. See VALIDATION_V164.txt.
Read COASTAL_WATER_V164.txt. Religious/trade warfare ideas are in
PEACETIME_WARFARE_V164.txt; proposals only, not enabled gameplay mechanics.
Campaign end1603; World1400 has29active Japan tags, regional Japan has34.
Editor retains Provinces automatic/manual division and Tags creation menus.
Army markers retain v161's shorter plaques and higher-resolution flags.

Run
Run Setup_New_Renderer.bat once. Both Run_World_Conquest_v065.bat and
Run_World_Conquest_GL.bat launch the same GPU-backed game. Direct Python startup
also opens GL by default for every maintained campaign. On Windows, the retained
GL surface is embedded in the main map panel; rendering still uses its isolated
process with no screenshot uploads through Tk. Resizing follows the panel.
Renderer failure pauses play and keeps management/saves available. Open map /
Restart map recreates the embedded surface;
there is no silent Canvas fallback. Missing dependencies show a setup error.
Old Canvas preloading is skipped on both new games and loads.

Campaigns
- World1401: accepted map baseline, 1355 land + 443 water = 1798 locations.
- Japan1400: 648 land + 160 water = 808 locations; scenario-only clans retained.
- North America: maintained again, 802 land + 290 seas + 24 oceans = 1116.
  Regional geography and country setup retained through same-country merges; thirteen-field location data,
  dated titles, goods (legacy trade normalized to spices), environments, cultures/religions, regions, TI/FoW, complete
  ocean complement and baked GPU background tiles are available.
- World1400 TESTING: edited baseline from europe_1400_m, 3591 land + 493 water
  = 4084 locations. The edited setup is consolidated within country/terrain/region boundaries.
  The southernmost district and8out-of-bounds water locations are removed;
  dimensions are3000x1314 and the background is cropped without stretching. The historical "4000 provinces" target is superseded by this edited
  configuration. Australia remains restored; World1401 excludes Australia.
  Begin a NEW campaign: structural edits remove IDs used by earlier saves.
The retired Europe1400 campaign/background is archived in Legacy/retired_v148
and removed from the scenario selector. There was no second active Europe map.
The former frozen World1400 scenario is replaced by the testing map; begin a NEW
campaign there. Current save format 44 requires a new campaign; retain v161 for old saves.

Maintaining both world maps
World1400 now uses europe_1400_m/world_configuration.json as its authoritative
authored baseline; that original directory is preserved unchanged. Run
python tools/promote_manual_world.py to import it; this restores that original
layout. To recreate consolidation, use the v158authoring sequence documented in
BORDER_CONSOLIDATION_V158.txt, then the v159authoring sequence in
GEOGRAPHY_AND_EDITOR_V159.txt, then ISLANDS_AND_GUINEA_V160.txt,
then python tools/ownership_v161.py (OWNERSHIP_AND_EDITOR_V161.txt),
then the v162 consolidation/network steps in CLEANUP_AND_WATER_BORDERS_V162.txt.
The previous builder also
delegates to this importer via data/scenarios/world_1400_density.json.
Import preserves land arrays, copies map-specific regions/demographics/capitals,
clips water against land and previously assigned water, and curves safe shared
water chains. The policy also applies the southern trim, coast-guided boundary flow and
rebuilds compact display borders. The original manual configuration stays3000x1620 and unchanged. It does not regenerate 4000 provinces from World1401. Keep both
campaigns maintained independently. Runtime needs no Shapely; offline authoring
does. Background images and cached background assets remain unchanged.
Do not run the old Australia generator over this manual baseline.

Controls and current rendering
Left-click inspect/select; Ctrl-click add; right-click move;
Shift-right-click diplomacy in every diplomatic state. S/Stop movement works
through halfway of a travel leg. Middle/right-drag pans; wheel zooms; R resets
to3x at the player capital; Escape clears selection. Game > Key bindings edits
supported bindings. Zoom steps:1.5/2/2.5/3/3.75/4.5/6/7.5/9/10x.
Above4.5x existing background tiles upscale; geometry stays precise.
Own/allied selected-army borders are green, hostile red and neutral grey.
Inspected foreign armies receive the same relationship border without command
authority. Stationary plaques have a rectangular border, moving bubbles a rim;
the yellow army-selection ring is gone. Yellow PROVINCE highlights are separate.
War transitions involving the player open a paused in-game declaration window,
including AI attacks and subject participation. Repeated relation checks do not
repeat notifications. Cooperative resolution finishes the day before opening it.

Immutable triangles/shared borders, retained appearance buffers, fog/TI and the
glyph atlas remain in GL. Panning/zooming does not recapture the simulation scene.
The adapter sends only observed political state and permitted tactical details.
Unknown areas remain opaque; hidden armies still simulate normally everywhere.
Game > Testing: AI accepts player peace deals remains session-only/off by default.

Baseline and performance limits
BASELINE_V162.json records source/data hashes and the retained campaign inventory.
PERFORMANCE_BASELINE.txt preserves accepted v144/v147 observations and the warning
policy. The v147 synthetic4000-land trial measured CPU turns116->212ms (+82%)
and display snapshots12->28ms, with typical camera frames about16.6ms. The new
weighted testing map is different; those numbers are not its performance promise.
v148 native probes cover four scenarios, ten zooms, short warm pans, three turns,
selection/declarations and close/reopen. They are functional smoke checks, not
long-campaign or statistically controlled scaling benchmarks. Warn before further
data/detail expansion or measured regressions beyond accepted baseline workload.
No camera performance suite is required for unrelated non-graphical tasks.

Developer visibility and boundary presentation (v150)
The toolbar button and Game menu checkbutton "Developer: FoW / TI off" reveal
all land/water and armies. Toggle off to restore normal sight. This is a session
presentation override: ordinary intelligence keeps updating; saves contain only
real exploration/observations. It does not grant control of foreign armies.
Shared land and sea boundaries receive conservative authored curves where safe;
coasts/junctions stay fixed and fragile polygons retain their original shapes.
Already detailed short edges are retained. No runtime curve generation or new
background assets. The Borders control shows subdued land/water divisions, with
stronger national land borders and antialiased strokes. Water construction cuts
and outside-map edges are omitted; water never receives national borders.
All four campaigns retain their location IDs/counts. World1400 was regenerated
from the updated source; use a new testing campaign for its revised geometry.
Offline authoring: tools/naturalize_boundaries.py --map <id> [--commit]. Apply
once to an authored source, not repeatedly to an already naturalized output.
Then rebuild World1400; its density rules enable naturalization automatically.

World configuration editor (v151)
Open Game > World configuration editor, the setup-screen GUI Map Editor button,
or Run_Map_Editor.bat. All four maintained campaigns are templates. Open an
exported world_configuration.json to resume editing; raw map files also load.
Click inspects, Ctrl-click adds/removes, Shift-drag selects an area. The list
supports multiple selection. Fields edit the inspected province; the clearly
labelled batch actions affect the selection. Wheel zooms and right-drag pans.
Make selected impassable clears titles, ownership, production and reciprocal
connections. National capitals are protected. Making passable leaves connections
empty for deliberate manual reconnection. Merge requires touching, compatible
provinces with the same owner/controller/land-water/impassable state. Retain a
capital's ID if selected; other removed IDs vanish from geometry, connections,
region membership, sea charts and demographics. Retained ID supplies coordinate,
goods, environment and custom properties; cores/claims combine with retained
records taking priority; cultures/religions use polygon-area weights. Undo10steps.
Save configuration as exports to a new empty folder; source campaigns and the
current match stay untouched. The bundle includes location/geometry and supporting
data catalogs. It references installed background/flag assets, not a standalone
game. Play saved configuration launches a separate game using its catalogs and
edited geography. Start a NEW campaign after structural edits; use that same
configuration to load its saves. Configurations are independent variants of a
base campaign, not automatic edits to either maintained world map.
Custom launch also accepts environment variable WC_WORLD_CONFIGURATION pointing
to the manifest. Asset paths currently refer to this installation. Opening the
editor from a match pauses it; closing restores setup focus where applicable.
Details/impassable changes retain editor Canvas geometry; topology changes
rebuild editor outlines. Undo reuses unchanged vertex arrays.

Religion colors (v151)
Religion map mode now uses explicit colors in data/content/religion_colors.json.
All32 authored religions have unique colors; Sunni Islam is green(#169b62),
Shia Islam teal(#58c6b5). The small map legend identifies these and Catholic
Christianity. Modded unknown religions have deterministic fallback colors;
fallback colors are not guaranteed collision-free with an arbitrary mod catalog.

Editor map modes (v152)
Use the Map mode selector in the editor: Political, Religious, Connections, Trade.
Political uses working owner tags/country colors. Religious uses dominant local
faith from the loaded configuration's profiles and the shared religion palette.
Connections shows each actual undirected link once: gold land, dashed blue water.
Trade colors provinces by primary produced good and adds small wheat/food,
anvil/iron, tree/wood, pepper/spices, fleece/wool and crystal/salt pictograms.
Icons stay18screen pixels across on zoom, are clickable and disappear outside
Trade. Overlapping icons pick the nearest center. Water, impassable/uninhabited
land and locations producing none have no primary-good icon. Modest icon overlap
at distant zoom is possible; zoom in to separate crowded provinces.
Modes retain polygon Canvas IDs, pan, zoom, selection and unsaved changes.
Working owner/good/link edits refresh the active mode. Unchanged fill colors and
geometry are retained; connection items rebuild only for graph/coordinate changes.
This is an EDITOR feature; the game Markets mode and GPU workload are unchanged.

Editor demographic percentages and geometry (v153)
Culture / Religion tab edits the inspected land province's percentage rows.
Add/update/remove rows; each group must total100%, with finite positive values.
Apply validates both groups atomically. Undo and exported configurations preserve
profiles; Religious mode updates from the working percentages.
Making land impassable through Properties or the batch button clears ownership,
controller, cores, claims, production and all connections. Capitals are protected.
Merged selections show exterior boundaries, not old internal fill-part seams.
Fit map and Fit height use the actual editor Canvas; fitting retains items.
Fit controls change the view. The edited World1400 dataset is now3000x1314;
other maps keep their dimensions.
Safe shared land chains are naturalized on World1401/Japan/North America; the
manual World's land polygons stay exact. Shared water chains gain broader curves
on all four maps, with subdued divisions and strong national borders unchanged.
Coasts/junctions are fixed; fragile curves are rejected. Some straight water
edges remain, and existing disconnected water parts are not joined artificially.

Southern trim and border presentation (v154)
World1400 District1689 is removed. New bottom isceil(1313.2665)=1314,
the next southern land pixel. Remove8fully out-of-frame water locations, clip
crossing water, and clean links/regions/profiles. Remaining land arrays unchanged.
The13500x7290master becomes13500x5913; its removed island relief/coast is erased.
Only the World1400 background/pyramid changes. Keep its uncropped authoring
master under assets/backgrounds/source so reimport cannot crop twice.
Moving armies show national flags with green friendly/allied, red hostile,
gray neutral frames. No circle. Selected movers gain a rectangular outer frame;
flag colors and picking remain intact. Stationary plaques are unchanged.
Precision slivers could become full-width rounded stroke dots and false internal
coasts. Offline display outlines dissolve filled parts on a0.001map-unit grid;
compact compressed float border rows avoid retaining duplicate coordinates.
At10x the precision grid is0.01screen pixels. Filter strokes below0.01map units.
Fills, province IDs and picking retain authored geometry. No new runtime Shapely
dependency. Merges invalidate precomputed border data; unprepared custom maps
use the existing topology fallback. Rebuild changed geometry with
python tools/build_render_outlines.py <map_id> before checking final appearance.
This repairs precision artifacts; it does not redesign coarse authored coastlines.

Shared junction topology (v155)
The previous per-province outline cleanup missed original long edges meeting
several subdivision edges. Small offsets at those T junctions were classified as
coastline, producing thick broken inland strokes. All land boundaries now enter
one globally noded0.001-unit planar network before province faces are assigned.
Original and new provinces share the same atomic edges/junction nodes. Real lakes
and larger gaps stay unassigned; only enclosed precision-scale gaps may be healed.
Water outline preparation and compact border storage remain. No new runtime
geometry dependency or expanded outline coordinates. Fills, picking, locations,
owners, connections and background assets are unchanged. Editor merge continues
to invalidate derived borders. Rebuild after custom geometry changes using
python tools/build_render_outlines.py <map_id>.
Restart the game/map to load the refreshed borders. This release changes no
province IDs or counts relative tov154; another new campaign is not required.

Coast-guided naturalization (v156)
All four maintained maps receive a conservative coherent deformation of land,
sea and ocean boundaries. Broad water curves blend coast-parallel shelf flow
with long open-water arcs; land receives smaller smooth irregularities. These
are stylized geographic flows, not measured ocean currents or a currents mechanic.
Coasts, narrow straits, map frame and at-risk location centres are anchored.
Filled polygons and picking change together; province IDs, ownership, centres,
links, goods, regions, simulation and all background/raster assets stay unchanged.
This continues naturalization; it does not repartition basins or remove every
straight/square edge. Existing disconnected source water regions remain.
One fixed triangular field mesh maps both sides of shared edges identically,
including original long edges facing subdivisions. Bounded displacement gradient
prevents folds. Validate before writing, repair only microscopic precision defects,
then rebuild the v155 globally noded shared-border cache. No runtime Shapely or
per-frame curve generation. Retained GPU meshes/backgrounds remain in use.
Offline settings:data/scenarios/boundary_flow.json. Dry run:
python tools/natural_flow_boundaries.py --map world_1400
Add --commit to write validated geometry and rebuild borders. Already-applied
output is skipped. To change style, regenerate from an unwarped authoring source;
do not stack repeated deformations. Manual-world import applies the pass after
its trim/border preparation and preserves the original europe_1400_m directory.
Restart the game to load the changed shapes. IDs/counts stay compatible withv155.

Focused validation
v156:7targeted regressions, all-source compilation and four native GL maps pass.
Independent old/new GPU views cover Atlantic water, a maximally changed open-sea
edge, inland borders and Japan straits. All land/coast pixel masks are exact;
diagnostic sea colors are for comparison only. Native source revisions match
the final geometry. No full manual campaign or statistical speed certification.
Retained mesh arrays grow5.2%/5.9% on the world maps,34.7% Japan and24.3%
North America:about2.6-3.5MB/map. These exceed the old detail workload; short
camera samples remain near16.6-16.9ms but do not certify future expansions.
Details and raw evidence:VALIDATION_V156.txt,COASTAL_FLOW_V156.txt.
Historical reports describe their own releases and older map counts.

Campaign and army controls
- Recruitment trains one queued regiment at a time: infantry10, cavalry60,
  artillery120 daily ticks. Occupation or insufficient resources pauses training;
  completion charges recruitment resources/manpower and joins locally stationed armies.
- Hostile unfortified provinces require three daily siege ticks; fortified
  provinces retain progress/garrison rules and the minimum1,000 besieging men.
- Armies on legally owned provinces take no attrition for now, but still eat.
  Province supply capacity depends on food in its assigned market. Armies consume
  their local own market, falling back to home-market reserves abroad.
- Full infantry/cavalry/artillery regiments cost1/3/6 gold monthly and
  0.1/0.2/0.3 food daily, scaled by personnel. Fractional food carries persist.
  Maintenance budget modifiers still apply. Income remains monthly; AI collection
  stays staggered. Configure values in data/content/military_logistics.json.
- Recruited units join your first locally stationed army, retaining that ArmyID
  and existing wounded regiments. An empty recruiting location creates an army.
  Select all here selects your stationed armies at the inspected province.
- New campaigns place3 infantry regiments (600 men) in each mapped national
  capital. Each regiment has up to200 men, persistent morale and fortitude.
- Left-click a province to inspect it, or an owned army to select it. Ctrl-click
  adds/removes armies; Escape clears selection. Left-click an enemy movement or
  army marker to inspect its units without gaining command authority.
- Details shows regiment personnel/readiness, formation, location and route.
  All armies opens a roster including currently visible foreign armies. Shared plaques expand into
  a picker; every army in a stack retains its own identity and details.
- Right-click a destination to queue a legal multi-province route for one owned
  stationary army. Arrows show the whole route; inspector and marker show ETA.
  Each leg takes the slowest unit's time: cavalry5, infantry10, artillery15 days.
  Access is rechecked on every edge. Hostile territory can be the destination,
  but cannot be crossed as an intermediate waypoint. Stop after leg cancels queued
  waypoints without teleporting the army. Battle participants must use Retreat.
- Pending departures remain physically at the starting province until their leg
  completes. Enemy arrivals can catch them there on a different day and cancel
  ordinary departures into battle. After-Dusk retreats keep their countdown and
  may still take combat damage while present. The moving flag is visual progress,
  not a province-presence change. Arrival boundaries process simultaneously.
- Shift-right-click opens diplomacy. Right-drag pans. Neutral land is open to transit, not occupation;
  exploration and colonisation remain TODO. Province-level
  diplomacy binds actions to the clicked owner even before management is opened.
- Top-left country flag opens management; right-click it centres the capital.
  Top-right Game menu contains New Game, Save Game, Load Game and End Game.

Exploration, Fog of War and regions
World1401, testing World1400 and North America use Terra Incognita; oceans start unknown on all campaigns.
Initial land/coastal geography follows your capital's
region and moddable initial_visibility rules in data/scenarios/regions.json.
West Europe starts knowing North Africa, not Central Africa. Own/allied/subject
controlled provinces and physically present armies reveal their province and one
adjacency step, including occupations. Exploration is permanent; movement reveals
new neighbours after arrival. Japan starts with land/coastal geography explored; its oceans stay unknown.
Fog of War applies to ALL maps. Friendly/subject units remain available; other
units appear only in current sight. Losing sight hides their markers, arrows,
pickers/details and unseen battle reports. Known land dims under fog; unexplored
land is opaque. Location dots, rings, labels, capitals, forts and market glyphs
are hidden outside current sight, including explored fogged locations. Hidden armies still move/fight
normally in the full simulation. Moving armies remain at origin until arrival.
Regions mode displays the separate moddable geographic memberships; Japan has
8 land gameplay regions plus an Uncharted Ocean region. Optional subject-to-overlord tag mappings are in
 data/scenarios/subjects.json (empty by default; no historical vassalships invented).
Tag, primary culture, ruler and capital information moved from Location Details
to Nation Management > Government, with a country selector.

Map overlays
Relations mode shades entire land provinces: bright blue for your country, green
for allies, red for enemies, light grey for neutral countries and dark grey for
unclaimed land. The legend uses the same colours. Sea zones remain unshaded;
existing country borders and tactical overlays remain visible.
Army strengths use actual men:6400 displays6,4k. Plaques and moving markers grow
at close zoom; crowded positions are displaced and co-located armies collapse
into an expandable stack. Capital diamonds are small, with unboxed country names.
Moving armies show the owner flag inside a relationship bubble, with no map text.
Your/allied bubbles and routes are green, hostile ones red, other neutral ones grey.
Route and regiment details remain available through inspection. X marks actual hostile army contact; ! warns of
potential contact at an incoming army's next destination. Predictions use current
army locations/orders and may change as armies move or diplomacy changes.
F marks an explored built Fort, including in Infrastructure. Clicking a
tactical glyph inspects its associated province. Strong country borders join
land provinces only, excluding coastlines and sea zones. Immutable GL map geometry and shared background assets are retained across camera movement.

AI planning and combat
AI merges co-located recruits and rallies forces before unsupported attacks.
It gathers at least1000 actual men for a fort siege, considers defender strength,
prioritizes siege reinforcement and uses the same routes and combat as the player.
Automated battle rounds each day: Morning, Noon, Dusk. Each has Shooting
(artillery), Charge (cavalry), Melee (infantry). D10*10 casualties are modified by
strength, morale, fortitude, terrain and formation. Phase attacks are simultaneous;
unfinished battles continue next day. Reports are written to the in-game log.
Retreat is permitted after Dusk and takes travel time. Ordinary movement cannot
bypass retreat restrictions. Occupation changes control, never legal ownership.
War score is bounded to-100..100 per bilateral war with battle, occupied
development, capital, siege and objective-ticking components. Exhaustion grows
in war/from losses and recovers in peace; high exhaustion lowers monthly stability.
A separate peace closes that pair only. Contributions and losses persist per pair.
Sieges require1000 actual men for daily progress. Garrison assignments transfer
real infantry; supply, land blockade, bombardment, attrition and surrender persist.
Further rules: COMBAT_MODEL.txt.

Trade and production
Nation Management > Finance is one scrollable page: summary above open market
and production information. Select your local market, raw or manufactured good,
quantity and unit asking price
and Post sell offer. Posting reserves that stock against duplicate listings; it
transfers no goods or gold. Buy selected offer fills actual posted quantities at
the seller's price. Cancel my offer removes your listing without charging gold.
Only foreign markets sharing a province adjacency with the selected local market
are visible. Distant offers and wartime offers cannot be purchased. This adjacency
includes explicit crossings in the map data; it is not a shipping/access model.
Each connected region of owned AND controlled land has one centre and separate
stocks. M marks centres ONLY in Markets mode, which combines catchment colours and the
former Trade network route/disruption overlay. Trade goods is a separate primary
commodity mapmode with provincial icons and a tooltipped legend.
An inspected controlled Market building can be designated as a centre. National
resources remain the sum of regional stocks. Treasury, goods and both centres'
monthly throughput are checked at purchase; no infinite AI stock or minted gold.
Throughput is20 +5*Infrastructure +10 for a Market building. Suggested asking prices
reflect local scarcity; player prices are explicit. AI posts half its surplus,
keeps food/input/estate reserves and purchases needed supplies from the same board with
price limits. Monthly building production consumes finite local inputs. Offers survive saves; lost centres,
ownership changes or national spending can shrink/cancel unfunded offers.
Domestic destination / Ship selected goods moves goods between your own centres,
instantaneously with no gold cost, charging both capacities. Military/event/peace
national spending still reconciles against conserved regional stocks.
Location field7 stores one of17primary raw goods from trade_goods.json, including
Livestock, Gold, Silver, Gems, Silk, Clay, Incense, Copper, Cotton, Dyes and Fruit.
Each productive land province produces its normal primary yield (at least1/month)
and a small amount of every other raw good/month:Gold/Gems0.002,
Silver/Silk/Incense0.01, others0.10. National fractional remainders persist between months
and saves; whole units enter the producing regional markets. Sea zones produce
none. Manufactured goods never grow passively. Tools costs1 iron +1 wood +2 gold;
Cloth costs2 wool +1 gold. Smithy (80 gold) and Weavery (65 gold) remain;
Paper Mill, Porcelain Kiln, Luxury Weavery, Glassworks, Jeweler and Armory add
Paper, Porcelain, Fine cloth, Glass, Jewelry and Weapons. Wineyard adds Wine
from2Fruit+1Wood+1gold per month. Each workshop at a
controlled location produces one respective recipe batch per calendar month.
Inputs and gold must be available in that location's domestic market. There are
no manual crafting buttons. Frozen map files retain their old trade token, read
as spices; Trade is no longer a good. See TRADE_AND_BORDERS_V157.txt for recipes,
resource distribution, estate demand and modding settings.

Infobar forecasts
Hover Stability, Treasury or Manpower for projected monthly change. Treasury uses
current income/upkeep; stability includes deterministic war-exhaustion effects;
manpower uses the current calendar month's day count and reserve capacity. Daily
manpower recovery moved from the bar into its tooltip. Projections exclude random
events, player spending and future changes to holdings or budgets.

Daily attrition
Outside legally owned provinces, armies and garrisons share per-regiment losses based on supply
capacity, accessible capital supply routes, hostile territory, terrain, northern
winter, food shortages, siege exposure and retreat. Out-of-supply/hostile penalties
have a2-day grace period; fractional losses carry between turns. Food is consumed
daily at type/personnel rates, including in home territory. Duplicate processing
of a day cannot repeat losses or consumption.
Inspect a province with an army selected for an arrival-risk/supply estimate.
Attrition losses are separate from combat in the log and statistics. Replenish
refills surviving wounded regiments in a controlled homeland province, charging
actual reserve men,1 gold/100 men and1 food/200 men (rounded up); it cannot resurrect
destroyed regiments or replenish during battle. AI replenishes on economy days.

Manpower (people)
The national info bar shows current / maximum manpower beside treasury/stability.
Each owned AND controlled land province supplies600 capacity and5 people/turn.
Each Infrastructure level adds200 capacity and5 people/turn. Government manpower
bonus adds5 daily people per configured bonus point. All nations recover daily;
economy remains monthly and recruitment training progresses daily. New reserves
start full. Every infantry, cavalry or artillery regiment costs200 manpower plus
its gold/resource costs. Occupied provinces supply no capacity/regeneration until
restored. Event/objective manpower values now use people, rather than abstract
recruitment points. Existing standing armies and reserves are separate pools.

Location environments and travel
Canonical location files store Produced good | Terrain | Vegetation in fields7-9.
Terrain is a landform; Forest/Jungle/etc are now vegetation. The map editor can
edit both. Runtime uses those fields, replacing the old province-ID terrain cycle.
Geographic sources, per-province diagnosis and limitations are documented in
TERRAIN_AND_VEGETATION_V104.txt and data/location_environment_audit.json.
Modern potential vegetation is an ecological approximation, not exact1400 cover.
Travel time averages both endpoints' terrain*vegetation factors, multiplies the
slowest living unit's base days, rounds up and takes at least1 day. Plains factor
0.8 gives20% faster travel on flat grassland; mountains/forest/jungle slow armies.
Dispatch, route legs/ETA, returns and retreats share the rule. In-flight deadlines
stay fixed; later legs re-evaluate conditions. Routes choose fewest legal links.

Japan scenario
Choose Japan1400 - Muromachi clans (720 districts) in New Game:720 consolidated
gameplay districts derived from82 parent catchments,34 scenario-only clans/branches/communities,
owned representative seats,
34 starting armies, flags, background, coast-clipped polygons, strait connections,
produced goods and environment data. The base world catalogs/maps are unchanged;
these clans are unavailable in normal setup on other maps. Explicit event-tag
activation is supported by the scenario catalog helper; no automatic spawn event
is added. See MAPS_AND_INTELLIGENCE_V109.txt for current map/region rules and
JAPAN_SCENARIO_V105.txt for historical roster sources and limitations.
This is an early Muromachi regional-control abstraction, not a1560 Sengoku roster
or exact historical estate/province borders. Ainu communities are represented
separately. Banner motifs and uncertain leadership/seats are labelled approximations.

Saves and cleanup
Current saves use format42, army schema4 and combat schema1. Older save formats
are intentionally rejected; no save migration is supported. Current saves also store permanent explored provinces; current sight is rebuilt
after loading. All four maintained maps require new v158 campaigns because their
location sets changed. Keep the v157 release to continue older saves. Current saves preserve
regiment identities, wounds, battles, garrisons, manpower, routes and selections,
plus war-score contributions/exhaustion, attrition clocks/fractions and regional
market centres/stocks/usage, posted offers, fractional production and AI surrender
clocks, title/occupation histories, subject contracts, project clocks, estates,
generals and rebellion state. Regional ledgers validate against national totals.
Obsolete save fixtures/migration data, old manual-combat/AI entry points, unused
reinforcement settings, release-specific reports and superseded tests were removed.
Current country/capital source data, maps, flags and backgrounds remain bundled.
Older ZIP archives outside this game folder remain historical release checkpoints.

Bilateral peace uses two concession columns with itemized values, score/acceptance
preview, a white-peace preset and confirmation. Choose occupied provinces, gold,
goods and monthly reparations. Every peace grants a730-day truce. Only selected
provinces transfer;
other bilateral occupations return. Troops/garrisons retain their men and IDs,
third-party wars continue, and traveling armies finish their current edge.
Negotiation stays paused while editing/reviewing; closing leaves it paused.
Truces block player/AI war declarations. Monthly installments pay available funds;
unpaid amounts become recorded arrears. Current saves retain payments/truces.
AI countries negotiate peace with each other after30 war days on staggered weekly
checks when score/exhaustion warrants it. Province demand weights favour richer,
more developed, adjacent and strategically useful holdings; valuable provinces
also cost more in peace terms. After an AI has no surviving field/garrison men
and an enemy holds its capital for3 elapsed days, it surrenders unconditionally.
A player victor gets a paused builder to dictate valid terms; an AI victor settles
automatically without pausing unrelated player play. Third-party occupations cannot
be demanded. Cancel leaves the player negotiation paused; reopen via diplomacy.
Development buttons in the Buildings tab show exact3/12-month projections on hover,
using current progress, focus and the owner's spending. Battle log summaries show
armies/formations, each round/phase's dice and actual losses, opening/remaining men
and morale, cumulative casualties and results. Statistics distinguish army entities
lost from regiments lost, inflicted men, wins/losses/draws and retreats.
Further trade/peace options: DEVELOPMENT_OPTIONS.txt.

Nation systems (v115)
War exhaustion is0-100%, shown directly in the infobar. War, casualties and
occupation increase it; peace reduces it. It lowers monthly stability and raises
local unrest. Nation Management > Diplomacy offers Vassalization and Tributary
agreements: opinion50 and1.5x developed power are required. Both pay monthly
income shares (vassals10%, tributaries5%), capped to available treasury. Vassals
join overlord wars, receive military access and cannot declare/negotiate alone;
tributaries remain outside those wars. Expanded truce checks precede declarations.

Location details show Owner / Controller / Core / Claims flags with tag/date
tooltips. Maintained location files store cores, initial controller and claims in
columns10-12 as JSON. Espionage costs30 gold and90 active days to fabricate a
5-year claim on explored foreign non-subject land. Claims/cores justify wars;
otherwise the usual declaration stability penalty increases by20. Owned,
controlled non-core land can be cored for40 gold over180 active days. Occupation
pauses coring; loss cancels it. Core completion reduces unrest by20 immediately.
The Claims map shows actual cores/claims; Unrest shows actual local unrest.

Uncored land, exhaustion, low stability, taxes, occupation and disloyal estates
raise unrest; garrisons and cores reduce it. Sustained unrest above55 advances
rebellion. At100 progress real rebel infantry rise and fight existing garrisons
through shared combat; legal ownership is preserved until360 days of rebel
occupation. Defeated rebellions reduce unrest. Breakaway land becomes Neutral
and retains former cores for reconquest.

Nation Management > Military lists armies/composition, generals and tradition.
Hire a general for50 gold, with2 gold monthly upkeep and20-year service; assign
through the two rosters. Tradition improves skill rolls. Fire/shock improve phase
damage, maneuver reduces travel time, siege improves siege progress. Estates
contains Crown first, then Nobility, Burghers, Clergy and Commoners, with Power/Loyalty
and privilege controls/slots. Crown loyalty represents household loyalty to the
ruler; household relationships are reserved for later expansion. High taxes
lower commoner/burgher loyalty; disloyal estates raise unrest. Accepted/Integrated
foreign cultures may create their own named social estates with the same privilege
catalog as the corresponding native estate. Monthly goods availability modifies
loyalty:Salt/Commoners, Incense/Clergy, Gold+Silver+Gems/Nobility,
Fine cloth+Paper/Burghers. Requirements and shortages appear as tooltipped icons.
Nomadic opt-in replaces all other active estates with Clansmen (Livestock+Iron);
historical tag assignments remain TODO. See TRADE_AND_BORDERS_V157.txt.


Historical culture/religion profiles replace random fantasy assignments at every
land province. Data: data/scenarios/historical_demographics_1400.json; ordered
moddable geographic rules: demographic_rules_1400.json. These are broad1400
ethnolinguistic/religious approximations; minority weights are authored gameplay
values, not historical census percentages. Frozen campaigns use a separate data
overlay; their original map/background files remain unchanged.
Nation Management > Society & Cultures has Cultures and Religions pages, pie
charts and development-weighted rows. Culture share sums province development
times the local culture fraction; occupation keeps the legal owner's identity.
Uninhabited/absence-of-religion labels do not contribute to culture/faith shares
and cannot be promoted into a primary culture or foreign estate.
Select a culture row to increase/decrease its status or accept a foreign estate.
Levels: Primary, Integrated, Accepted, Neutral, Discriminated, Hostile. There is
exactly one Primary. Promote an Integrated culture to replace it; the previous
Primary becomes Integrated. Each country can change a status only once every3
days during testing. The rule is moddable; the planned later duration is3650 days.
Acceptance contributes-10/-6/-3/0/+10/+20 to local unrest targets respectively,
weighted by local culture proportions. Daily unrest still changes gradually.
Foreign estates require a present Accepted/Integrated culture and a social type;
the Crown cannot be duplicated as a foreign social estate. Their power transfers
from the matching native estate, conserving total political power. Lowering
acceptance below Accepted or making that culture Primary suspends its foreign
estates. Privileges persist but cannot be newly granted while suspended. Shared
privileges give reversible effective loyalty bonuses, without grant/revoke
farming. The Crown's household loyalty has no new household simulation yet.
Current format42 saves persist policies, cooldowns, foreign estates and privileges.
Start a new campaign; earlier save formats are intentionally rejected.



Interface and packaging
Buildings use a4x5 grid. Crown/basic estates and foreign estates stay separate;
privilege icon slots open the catalog with effects and loyalty/power previews.
Culture changes keep their three-day testing cooldown. Claims take90 days and
coring180 active days; owned provinces cannot be claimed, occupation pauses
coring and ownership transfer cancels it. Coring/Claims are user-tested; Market
remains on the TODO test list in MEMORY.md.
Complete release archives include current source, maps, assets, data, tests and
documentation. Logs/bytecode are excluded. ZIP CRC and every archived file hash
are verified, and a SHA256 sidecar is written.

Separate experiment: Run_Religious_Warfare_Prototype.bat launches the isolated
religious warfare p001 sandbox. See prototypes/religious_warfare/README.txt.
The main v164 game and saves are unchanged; this is not campaign integration.
