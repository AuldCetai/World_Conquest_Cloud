PROJECT SENGOKU - CURRENT WORKING MEMORY v289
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
- v289 scenery preflight; v288 presentation/cleanup; native DLL revision 287. Do not rebuild native code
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
