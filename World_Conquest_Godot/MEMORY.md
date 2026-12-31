Current update: v299, 31 December 2026
- Active checkout C:/Riski/Project Sengoku, Not-main. Upstream Australia 00064db7 retained.
- Shared extraction: native/resource_supply.hpp, used by monthly supplies and Goods.
 Mine -> Iron, Nitrary -> Saltpeter, Pasture -> Horses; base * (1 + .1*staffed levels)
 + .01*staffed levels. Horses stockpile only; no new cavalry consumption was requested.
- Remove saltpeter_value outside primary Saltpeter on start/load. Coal setup revision1
 adds Taiyuan/Datong; colonies: Coal10%, Gold/Silver .625% each, neighbours88.75%.
- State office upkeep .05 * total province development, each; matching local +50%
 growth scales with actual Elite staffing. Packed census must be decoded, not rebuilt.
- Building visibility is separate from construction affordability and max levels.
 Check current research/site before retaining a built/queued tile; use current five
 research branches. Money/staff shortages remain visible disabled.
- Save envelope remains world-conquest-godot-1. Additive supply_rules_version2 and
 resource_setup_version1; stocks and existing discoveries retained. No new campaign.
- Reports/BASELINE_V299 capture focused validation and before/after Coal images.

Current update: v297, 30 December 2026
- Ironman uses one canonical .wcport per campaign; do not expose dev tools or Save As.
- Routine diplomatic AI proposals live in events.diplomatic_inbox; only explicit
 opening makes them blocking. Do not blanket-disable event/war/choice pauses.
- Weapons: native/army_supplies.hpp + data/content/army_supplies.json, monthly only.
  Use japan_units firearm/battery classification, not unit-name substring checks.
- Experimental ideas: native/national_ideas.hpp, data/content/national_ideas_experimental.json,
  ui/national_ideas_panel.gd. Set enabled=false to clear active effects on load,
  retain dormant history and restore legacy starter-origin annual effects.
- Optional models are additive to world-conquest-godot-1. No geography/schema migration.
- New campaign Saltpeter deposits only; loading an old campaign preserves main goods.
- Current expanded chart: 12,313 locations, 12,003 passable land, 2 impassable land,
  308 water, 223 Regions, 3,066 Areas, 106,448,770 residents at start.
- Before/after resource adapter evidence and all focused validation: reports/VALIDATION_V297.txt.

Current update: v296, 29 December 2026
- Upstream 98673e2b fast-forwarded, including southern/bluewater map additions.
- Stable sidebar portraits; capacity feedback stays on disabled recruit controls.
- Specific-army recruits can train from a friendly source while the army marches
 toward hostile territory. Target army ID and legal delivery access are retained.
- Historical event coverage is installed catalogue capital_regions; unsupported
 capital regions use Random. No new persisted campaign option or save schema.
- Main setup/atlas/flag tooltips derive distinctive content from installed rules.
- End each task with token usage: input, cached input, output, reasoning; mark
 counts unavailable when telemetry is inaccessible. List image generation separately.

Current update: v295, 29 December 2026
- Historical Japan catalogue: data/events/japan_timeline.json; native/japan_timeline.hpp.
- Use live actor names/roles, never force historical clan/ruler names into prose.
- 21 original paintings in Assets/backgrounds/japan_timeline; provenance report v295.
- Settings Timeline, Historical-only; Random pool unchanged. End 1603-03-24.
- Save envelope unchanged; optional japan_history v1, legacy baseline skips past.
- Setup/admin remain 291; no authored map changes. Rebellions reuse existing cells.

PROJECT SENGOKU - CURRENT WORKING MEMORY v290
28 December 2026

Scope and workflow
- Canonical checkout: Project Sengoku; branch Not-main. Work here only unless
  explicitly directed to Office Universalis. Launch Play_Project_Sengoku.cmd.
- Godot presentation + C++ simulation; the Python application is historical.
- Primary UI language English, optional Hungarian; white tooltip text.
- Stable viewport-bounded Nation Management size. Preserve sidebar persistence.
- Use focused checks. No unrelated full graphical/turn benchmarks. Report measured
  tail regressions/limits; never infer GT510/full-game acceptance from one probe.
- Map changes require before/after images. Use real rendered evidence.
- No Legacy/old release ZIPs, checkpoints, caches or unrelated license edits in uploads.

Current compatibility
- v289 scenery preflight; v288 presentation/cleanup; native DLL revision290. Do not rebuild native code
  merely to change a display version. Save envelope world-conquest-godot-1.
- 8,043 locations / 7,889 land / 154 water / population 80,970,640.
- province_setup_revision 273, administrative_setup_revision 286, expansion model1.
- v286/v287 saves remain supported. Earlier administrative data are rejected with
  an explicit new-campaign explanation. No silent geometry/ID migration.
- Keep IDs, ownership/control, cores/claims, coast/link data, demographics, markets,
  capitals and Areas/Regions coordinated. Custom configurations stay isolated.

Data pipeline
- Active campaign_frontier.json + polygons_current.json + five region modules.
- Preserve pre-v264 restored physical setup and the original relief artwork.
  Do not repeat the rejected Siberian relief randomization experiments.
- Regional workflow is REGIONAL_REBUILD_PIPELINE.txt; visual finishing now includes
  service/road/port rebinding and Chinese cart routes from actual rendered roads.
- After final geometry changes publish visual_scenery.json with --rebind-sites,
  then refresh selector atlases. Sidecar source hashes must match the geometry.
- Positional binary lookup arrays must retain repeated IDs after merges.
- Movement remains land-only; water connectors support exploration/visibility.
- Region policy: data/regions/frontier/administrative_regions.json. 117 land Regions,
  1,991 Areas, three to five provinces each, no Region crossings. Do not let an
  older compiler overwrite the administrative grouping or source demographics.
- Frontier identity policy: data/regions/frontier/demographics_1400.json.
- Keep archived survey compilers guarded. They are shared offline tools, not
  automatically dead code. Do not delete runtime/source assets based on age alone.

Rendering and settings
- map/map_modes.gd is the single UI catalogue; no duplicate selector lists.
- Decorative motion is independent of weather/close-up detail and simulation.
  Camera/mode changes must not re-enable disabled effects. Re-enable reuses batches.
- Carts use a shared GPU batch with 96 equal-distance stations per route; Ming
  additions are capped at384. Hide a route unless ALL crossed provinces are visible.
- Keep roads/buildings/harbors and gameplay indicators when motion is disabled.
- Capital markers stay in the map plane below sidebar UI.
- Country labels update on territorial ownership changes; static province/Area
  names stay cached. Preserve author IDs and English transcription policy.

Recent simulation rules (v287)
- Emperor tributaries can view Mandate. Take Mandate CB / peace term costs90,
  requires Emperor capital control and an active title war. Transfer resets reforms,
  sets Mandate75 and rebinds imperial tributaries. Native validates before staging.
- Overlords have passage through subjects. Request/purchase access is directed,
 90days; purchase50gold before inflation, paid only when accepted.
- Siege: minimum1000men; unfortified3days; forts resolve one D10 progress phase per
 7active siege days. Pause below minimum. Siege report respects fog/hidden counts.
- Daily provisioning/exposure, casualties on calendar month tick; accumulated risk
  multiplied1.25, capped.9. Homeland immunity and once-per-month settlement remain.
- Shogun: upkeep*.85; once/year +10prestige,+5rulerlegitimacy,-5infamy.
- Estates: chooser always visible; native cap4 + explicit slot bonuses; excess
 legacy privileges stay visible/revocable. Council has one random hire control.
- All AI uses shared validated commands. Registry remains98commands in v287.

Evidence / pending
- v287 gameplay/UI fixes were already local before v288; preserve them on upload.
- BASELINE_V289.json and VALIDATION_V289 carry current hashes and acceptance limits.
- Cleanup log records removed obsolete reports/probe files. Old baseline manifests
  reference historical files removed in cleanup; do not validate them as current.
- Native and GUI probes are independent of live user campaigns.
- User TODO testing: Market. Coring/claims were tested previously; retain their
  normal configured durations rather than the old three-day testing override.

Scenery dependency validation (v289)
- data/regions/scenery_cache_manifest.json records five cache groups: regional
  scenery, overland markets, merchant shipping, base Japanese roads and harbors.
- Hash content, not just timestamps. MapData reuses checked regional hashes;
  warmed-map reuse checks manifest generation and current file dependencies.
- Checks run on map load/editor actions, never daily/each frame. Do not silently
  refresh stale fingerprints: only successful relevant builders may refresh them.
- Editor gameplay-only edits remain usable. Physical/trade scenery edits show an
  explicit warning and can be saved for repair, but cannot launch against old art.
  Publish through the offline pipeline/reopen against the new authored setup or
  undo those edits. Old readiness stamps in private files are not authoritative.
- The initial preflight found old map.json provenance in the Japanese road cache.
  A fresh bake proved equivalent geometry/fields (UV difference <4e-15); shipped
  mesh bytes were retained and metadata corrected. No geographic/visual change.
- Keep all exact-hash dependency JSON paths marked -text in .gitattributes.

Mandate/impressment (v290)
- ui/mandate_court.gd + mandate_style.gd + mandate_reforms.gd render live controls
  over Assets/backgrounds/mandate_*_v290.png. No baked UI text/data. Scale the whole
  design canvas to viewport; retain all seven reforms and white tooltips.
- Tributaries only, search and Liberty Desire sort; no Vassal commands section.
- World Event heading selects separate world_event_frame_v290.png nine-slice
  painting. Keep the center undrawn and reserve margins for the frame.
- Call core peasants is retired at both UI and native command. Impress refills
  ALL own colocated surviving Peasant regiments to their original capacity during
  war, from the entire Area rural pool; no controller/ownership restriction.
- Exact population loss=troop gain. All Area provinces get -10% production/1825days
  and Area cooldown. Third-party owners lose25 opinion per province; same-war
  participants exempt; penalty directional. AI shares this action.
- Optional impress_production_until/multiplier and impress_opinions persist.
  Preserve old levy timers/provenance; legacy temporary survivors demobilize to
  their correct sources. Do not strip compatibility code for old service saves.
- No authored map/population/ID changes. New campaign not required.


v291: candidate pools, northern paintings, current-format rebuild pilot
-Advisor candidates are derived from living unemployed advisor court IDs, cap3;
 employees have separate cap3. Do not auto-employ when creating a candidate.
 Release preserves person/history. Fire returns to candidate pool and requires
 room; old larger pools remain visible and releasable rather than being purged.
-Assets/ui/armies/*_northern_armies_v291.png and army_art.json map80Regions to9
 traditions/3eras. Existing per-region filenames still override atlas tiles.
 ui/army_action_art.gd uses one cached4x3painted command sheet.
-tools/regional_rebuild.py is the current frontier-land pilot. It never invokes
 the archived v264 compiler. Constrained full cells, shared national-border nodes,
 domestic road connectivity, exact owner populations, 3-5province Areas.
 Finish with finish_regional_rebuild.py; publish with snapshot drift checks using
 publish_regional_rebuild.py. Do not silently overwrite staged/source checkpoints.
-Three Guards52->68;campaign8059locations/7905land/154water;newIDs9658..9673.
 Setup and administrative revision291: NEW campaign, no silent save migration.
 Roads/market route ledger must agree; normalize retained road endpoints to new
 settlement seats before baking bridges, life props, trade motion and previews.
-Maintain implicit neighbors for base provinces without travel_neighbors; never
 inject empty arrays while refreshing unrelated movement. Preserve unrelated
 impassable data. New mainland links remain land-only. Frozen area defaults and
 old campaign compilers must not replace the authored setup.


v292 presentation and upstream comparison (29 December2026)
-Common event geometry, transparent Window/viewport and inset reading surface;
 compact alpha world_event_frame_v292.png. Do not re-add the extra110px height
 or old80/90px World Event margins. Keep all choices accessible via scrolling.
-ui/army_action_art.gd uses clear transparent command_symbols_v292.png, not the
 crowded v291 mini-paintings. Compact style padding gives symbols actual room.
-ui/building_status_badge.gd is presentation only, retained/no mouse capture.
 Counts completed levels = explicit built or quote.level-1-queued. Cap green,
 other blockers red. Road builder shares it; actual native quotes rule actions.
-ui/governing_art.gd caches chrysanthemum and jade-dragon emblems; opener uses
 actual native access. Both icons present in the dual-access institution chooser.
-GitHub fetched origin/Not-main throughdb1087b9 (2commits/91paths/13local overlaps).
 NOT merged. Read reports/GITHUB_COMPARISON_V292.txt before integration: preserve
 local3+3advisor pools, all-army Area impressment and52->68Three Guards setup;
 upstream binary lacks these local native changes. Rebuild combined sources.


v293: explicit upstream/local integration
-User chose upstream building_button, road-builder presentation and army command
 art. Do not reapply v292 built-cap green overlays or command-symbol atlas to
 these controls. Current upstream tiles draw built levels and construction days.
-Events use upstream layout and playback controls; World Events alone retain the
 local transparent v292 painting. Bounds checks must account for canvas stretch.
-Local Mandate painting/reforms, Council 3+3 pools, impressment native rules and
 all authored map/painting files remain. No Impress/Core levy buttons in sidebar.
-Keep upstream ContactScope, ProvinceOwners, WarReview and player-land cache
 invalidation together with local mobilization AI and economy-rule argument.
-Rebuild native DLL from merged source; UI/native revision293, setup/admin291.
-Merged upstream db1087b9. This supersedes v292's not-yet-merged comparison.
-Do not omit frontier_life_sites.bin, native/mobilization.hpp or
 tools/frontier_bridges.py from source/baseline preservation records.


v294 campaign options and formable identities
-ui/campaign_options.gd is shared by setup and atlas; selectors synchronize.
 Native campaign_options.hpp validates/stores world_events and formables;
 legacy saves explicitly default random/plausible. Menu choices never override
 a loaded campaign. Keep save format and administrative setup291 unchanged.
-Only global World Events are switched: events.json global_events=Random;
 historical_world_events=[] TODO nation/region history. Do not disable regular
 local/player catalogues, chains, objectives or diplomacy in Historical mode.
-Formables require formed_tag, formed_name, formed_color, formation_category.
 Categories: historical <= plausible <= fantasy (All). Gate UI, direct native
 action and AI through the same actors::decision_geography/decision_block path.
 Japan explicitly Plausible; Ryukyu Historical; China/Philippines Plausible.
 Luggnagg and future-region-gated Shangri La Fantasy. Existing requirements stay.
-Formation preserves internal owner/country IDs; formed_nation is the identity.
 formed_color overrides baked political palette. Include identity/color in
 compact foreign-country snapshots and repaint on rename/color changes only.
-Tests must pass native raw save_json when round-tripping full saves in Godot;
 decoding then JSON.stringify converts strict integer fields into doubles.


v298 resources, staffing and shared interfaces
-Only Project Sengoku / Not-main changed. Save envelope and setup revisions stay.
 frontier_goods_version=1 is additive. Mask neutral habitable resources Unknown;
 saved province_resource_overrides carries colonization discoveries. Never reroll.
 Gold/Silver together 1.25%, evenly split; other goods weighted from nearest eight.
 Saltpeter setup revision2 replaces arbitrary v297 main deposits with six sites;
 preserve weapon stocks and restore resource_before_saltpeter for retired deposits.
-Three State offices use workforce=elite and actual exclusive social_counts.Elite,
 not invented administrative jobs. Construction still requires free workers.
 Existing buildings under demographic shortages produce proportionately less.
 Preserve Elite workforce in economy projection/cache/save validation. Goods ledger
 labels civilian value gold/month distinctly from physical military supply units.
-Technology prices use all five base branches, exclude innovations, +20% per gap
 from three onward. Save validation permits committed progress above a later lower
 price; spending max(0,cost-progress) prevents refunds. Keep AI/player paths shared.
-Static region geometry fingerprints gate shared_borders_v298.*; private editor
 configurations retain their own edge path. Offline node all polygons, publish only
 cross-generation land interfaces; keep existing coast/water/interior records.
 No geometry/adjacency changes. Refresh cache after future structural rebuilds.
-Scenery campaign fingerprints were refreshed only after full before/after data
 comparison proved that resource/Area-color fields alone changed. Visual scenery
 artifact geometry/traffic was not rebaked. Preserve this dependency proof.
-Calendar dates use ui/campaign_date.gd; update retained modifier/claim tooltips
 daily without rebuilding controls. Don't replace expiry dates with raw day IDs.

-v298 State filter's internal group is admin. Keep the three offices in admin,
 not a new state group; display caption remains State. Japan building icon loader
 reuses existing food/gold/courthouse PNGs. AI considers one office annually if
 treasury >=400g, checking usual cost, workforce, capacity and project restrictions.
