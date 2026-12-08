Current main release: v235, trade_type_1, save80.
User population CSV imported as dormant population_1444 in World location JSON.
Read data/reference/README_population.txt; do not activate or split population
until requested. 3082 exact land matches, total412840000, source year1444.
No trade_type_0 data change for this request.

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

Current release: v233, trade_type_1, save80 (compatible with v232).
Fix AI treaty gold from fractional treasuries; integer installment receipts.
Use two decimal monetary results/display, retain ratios. See VALIDATION_V233.txt.

Current release: v232 / trade_type_1, save format80 (2026-12-08).
User approved integration of population/ducat trade from the p001 analysis.
Old complete game: C:/Riski/trade_type_0/ and World_Conquest_trade_type_0.zip,
save79. Current implementation: core/trade_type1/, rules data/content/trade_type_1.json.
Read TRADE_TYPES.txt for mechanics, bridge points and rollback. New campaign
required; do not hot-switch or silently migrate old campaigns. Maps/renderer unchanged.
Use Run_World_Conquest_trade_type_1.bat or the usual GL launcher. Right-click
building buttons to demolish one level/free workforce. Population seeds/route
coefficients are experimental; no historical population or balance acceptance.

Separate economy experiment: prototypes/trade_population/ p001, launched with
Run_Trade_Population_Prototype.bat. Read ANALYSIS.txt for the user's urban/rural,
building-workforce and ducat-value trade proposal. Keep the reference prototype separate; user approved main integration in v232. It uses no main-game runtime/map/goods imports; .wctrade saves only.
The p001 reference stays isolated; main integration now uses v232 / save80. Religious warfare prototype remains separate.

Future regional rebuild workflow (user requested consolidation): use
Run_Regional_Rebuild.bat / tools/regional_pipeline.py and JSON jobs. Read
REGIONAL_REBUILD_PIPELINE.txt first. Do not copy old release scripts into new
manual sequences. World/NA supported; standalone Japan needs its own adapter.
Keep national borders eligible, standardized IDs and paired before/after previews.
Resume verified checkpoints; GPU last; coordinate campaign/save-format release
and installed LOD/native checks before promotion. Old v231 installer is historical.
Tooling revision 1 changes no live geography or game/save version.

Previous preserved release: v231 (2026-12-07), save format 79; new campaign required.
Regional rebuild: Siberia 303->197, World Canada177->142, NA Canada171->137;
Alaska13 and Persia35 preserved. National fronts included, standard IDs retained.
Performance warning: detailed geometry raises isolated draw time/memory; consult
VALIDATION_V231.txt / PERFORMANCE_BASELINE.txt before further renderer changes.
Keep previous v230.9 complete snapshot. User Market test remains outstanding.

# World Conquest project memory

## Current renderer
The production map uses the retained embedded ModernGL/Pyglet renderer, with Tk
management UI. The Canvas runtime renderer was retired by user direction in v148.
Do not restore a runtime fallback. RENDERER_STEPS.txt and versioned notes below
are historical evidence, not instructions to re-enable the old renderer.

## TODO test list (user requested)
- Coring/Claims: user confirmed tested 2026-11-18; normal90/180-day durations restored in v145.
- Market

Market remains an outstanding manual/extended test priority. Coring/Claims is
complete by explicit user confirmation; narrow tests alone do not close TODOs.

## Accepted graphics baseline and future warnings
User accepts current GL zoom/pan responsiveness (2026-11-18, v144). Warn before
future work that is expected to exceed the current map/data/rendering workload,
or when comparable measurements regress beyond recorded data. Explain evidence
and uncertainty; do not promise unchanged speed on larger maps/more armies.
See PERFORMANCE_BASELINE.txt and raw v144 live_auto_probe records. Do not rerun
graphics performance probes for tasks unrelated to graphical performance.
England/Iceland alignment is now confirmed fixed by the user. Other sampled
coastline overlays were checked in v145; this is not every-edge visual acceptance.

## V144 testing controls (historical)
At that release GL was experimental; Tk/fallback was still kept. Game menu has key bindings
and session-only AI acceptance of valid player peace deals. Default diplomacy
Shift-right-click at all times; S/sidebar stops movement through half a leg.
Army plaques restored, foreign army details inline; zoom1.5-10x. Native probes
pass on World/Japan; full acceptance still pending. England/Iceland coastline
audit is documented in ISLAND_ALIGNMENT_V144.txt, residual visual review open.

## Turn diagnosis v145
Recall TURN_DIAGNOSTIC_V145.txt. World30 unprofiled daily samples median6.40s;
lightweight World3/Japan8-day passes attribute about87% to repeated whole-map
economy/military repair. Best next work: split load validation from hot paths,
empty-queue fast path, replace legacy army aggregate reconciliation, batch history.
No50% CPU reduction achieved yet; combat/market rewrite not supported by peaceful
profile. Uncapped speed added; paced intervals now include processing/UI flush.
Use simulation-only comparisons for this work, not camera benchmarks.

## Turn sequence v146 implemented
Recall TURN_ENGINE_V146.txt. Load-boundary repair/local normalization, empty-queue
fast path, journaled army compatibility views, once/day history, post-change
profiling and cooperative GUI slices implemented. Paired CPU samples beat50%
target (World clean about7.30s->0.16s); excludes painting, not whole-GUI guarantee.
Japan35/war8 daily states and World35 final state match. Pause commits current day;
partial-day orders/saves blocked; failed day requires load/new game. No speculative
market/manpower caches. Market sync is now a remaining profiling candidate; large
late-war save testing remains useful. No camera benchmark needed for CPU changes.

## V147 user direction and scaling result (historical)
The user accepted graphical/calculation speeds and initially kept the old renderer.
The later v148 retirement instruction superseded that restriction.
4000 means LAND provinces (4880 total with existing880 water), not4000 total.
Disposable density fixture only; playable maps/assets unchanged. Recall
PROVINCE_SCALING_V147.txt. Pan/zoom medians about16.6ms; CPU turn median116->212ms,
snapshot12->28ms. Fixed coast complexity/countries/armies; more geometry/detail/
labels/units require fresh warning/testing. Tail variation documented. Future
warnings apply before expanding accepted data; these results do not approve
automatically increasing playable province counts or retiring fallback.
Elimination notices now once per event, persisted/seeded on load, reset on setup.


## V148 explicit user authorization supersedes v147 renderer retention
Retire old renderer; save GL as baseline. Runtime startup/toolbar now GL-only on
World1401,Japan,North America,newWorld1400testing; close pauses/reopen, no fallback.
Recall BASELINE_V148.json, BASELINE_AND_CAMPAIGNS_V148.txt, VALIDATION_V148.txt.
Both worlds maintained: sourceWorld1401 -> tools/build_world_1400_testing.py;
moddable density/provenance + stale-source/profile regression check. World1400
is4000 LAND/4880total, testing only; sourceWorld1401 remains1320/2200.69 sparse
merges; Australia stays absent unless user opts to restore. NA maintained891land,
147seas,151oceans. Europe removed from registry, archived underLegacy/retired_v148.
23 focusedchecks +4nativewindows/3days/10zooms +actualGLpixels pass. No manual
campaign/balance claim. Preserve warning policy; v147+82%turnCPU is synthetic
scope, not certification of current4000 map. Coring/Claims user-tested; MarketTODO.


## V149 Australia choice (supersedes v148 omission)
User explicitly chose restoring Australia with few large provinces ONLY to new
World1400 testing. Eight neutral districts (7mainland+Tasmania),4000land remains,
900water/4900total.21 new coastal seas; one old ocean fully replaced. TI initially.
World1401 stays without Australia; Japan/NA unchanged. Keep both worlds maintained.
Recall AUSTRALIA_TESTING_V149.txt, BASELINE_V149.json, VALIDATION_V149.txt.
Regenerate geometry/profiles/registry via build_world_1400_testing.py; separate
background/tiles via tools/australia_testing.py after source background/coast edits.
Source/coast hashes detect stale backgrounds. Native testing-world/3days/10zooms,
10 focused checks and actual inspected GL Australia frame pass; no new speed/balance
certification. v148 complete ZIP stays the original GPU baseline checkpoint.

## V150 developer sight and boundaries
Developer toolbar/Game toggle is session-only; save real intelligence, restore normal sight. Conservative shared curves land/water; subdued AA divisions, strong national land. All4 maps maintained,IDs/counts/assets retained; new World1400 testing campaign recommended.17 focused checks +4native maps +GPU pixels pass. Possible39ms first-pan hitch; no new speed certification. Recall VISIBILITY_AND_BOUNDARIES_V150.txt,VALIDATION_V150.txt,BASELINE_V150.json. Coring/Claims user-tested; Market remains TODO.

## V151 embedded map and editor
GL is a native Windows child in the main map panel, still isolated process; old Canvas game renderer stays retired. Four-template world configuration editor opens from Game/setup/Run_Map_Editor.bat. Basic13 fields, Ctrl/rectangle/list multi-selection, batch impassable, border-connected compatible merges, Undo10; source-protected empty-folder exports with supporting catalogs. Play saved config uses WC_WORLD_CONFIGURATION, installed assets; structural changes require new campaign. No freehand geometry editor yet. All32 authored religions unique, Sunni green/Shia teal.10 focused checks +native Tk editor +World1401/World1400/mergedJapan native pass. Normal-submission six frames~16.7ms; serialized GPUfinish/DWM~33ms, distinct measurements. Builtin geography/data/assets unchanged; warn before more workload. Recall WORLD_EDITOR_V151.txt, VALIDATION_V151.txt, BASELINE_V151.json. Coring/Claims user-tested; Market TODO.

## V152 editor modes
Editor Political/Religious/Connections/Trade modes use working configuration data. Six primary-good pictograms, fixed18px, nearest-center clicks, hidden outside Trade and on water/empty land. Retain polygon IDs/camera/selection, cache fills; updates on edits.9 focused checks +actual800-icon/four-mode Japan Tk check and compilation pass. Editor switch samples176-482ms, not larger-map certification. Game Markets/GL/simulation unchanged; no camera/turn rerun. Recall VALIDATION_V152.txt. Coring/Claims tested; Market TODO.


## V153 edited World1400 baseline
Original europe_1400_m authoritative unchanged;3931land/785water/4716total, manual land exact. Importer and builder manual override prevent losing edits. New campaign required. Water overlaps clipped and safe shared water curves; other3maps safe land/water curves, fragile old edges retained. Editor percentages validated total100 per group, Undo/export; Properties impassable neutralizes owner/titles/links, capital protection; merged exterior highlight; Fit height/map, no dataset resizing.21focused checks +native Tk +4native GL pass, assets unchanged. Recall MANUAL_WORLD_AND_BORDERS_V153.txt,VALIDATION_V153.txt. Coring/Claims user-tested; Market TODO.


## V154 southern trim and moving frames
World1400 southernmost District1688 removed,3930land/777water/4707total; logical3000x1314,native13500x5913 cropped background.8outsidewaterremoved, crossingwaterclipped, links/profiles/regions cleaned. Original europe_1400_m untouched; retained uncropped background authoring master prevents repeated cropping. New game. Moving circles replaced by red hostile/green friendly/gray neutral flag frames; selected moving frame rectangular. Offline dissolved precision outlines compacted to compressed border rows, tiny-cap strokes suppressed; fill/picking exact.10focused checks +native editor +4native GL +GPU exact fill/ID and marker pixels pass. No speed certification. Recall VALIDATION_V154.txt. Coring/Claims user-tested; Market TODO.


## V155 original/subdivision junction repair
V154per-province cleanup missed near-coincident original long edges at new-district T junctions. Offline global noded land network/planar faces now yields shared identical border nodes/edges; lakes/larger gaps preserved, compact border rows retained. No fill/picking/location/asset or simulation change; samev154save IDs, restartmap.2targeted tests +synthetic and actualWorld1400 node1401-0547/District1359/2386 GPU frames at10x +4native maps pass. Recall JUNCTION_TOPOLOGY_V155.txt,VALIDATION_V155.txt. Coring/Claims user-tested; Market TODO.


## V156 coast-guided boundary flow
All4maintained maps use a shared offline triangular flow field (coast-tangent/open-water arcs, smaller land variation), with coastal/strait/frame/near-edge-centre anchors. Stylized, not measured currents. IDs/rows/links/owners/assets unchanged; polygons and picking change together, globally noded border caches rebuilt. No runtime geometry dependency. Config boundary_flow.json; dry-run/commit natural_flow_boundaries.py; source/result hashes prevent repeated stacking. Manual import integrates after trim/borders, original europe_1400_m untouched.7focused checks,4native GL maps and4GPU coast-mask comparisons pass. Mesh +2.6-3.5MB/map (world+5-6%,Japan+34.7%,NA+24.3%); short samples~16.7ms, no certification. Restart game, no newcampaign needed. Recall COASTAL_FLOW_V156.txt,VALIDATION_V156.txt. Coring/Claims user-tested; Market TODO.


## V157 commodities, estates and refined curves
16raw/8created goods;6newworkshops;Trade goods mode/iconlegend;24Finance icons/createdoffer support;AI estate demands/reserves and grouped board reads. Nonconsuming monthly goods shortage max-3loyalty, requirementceil(nationaldev*.02). Nomadic:true opt-in Clansmenonly, historicaltagassignmentsTODO;othersinclforeignsuspended. ResourceJSON proxies;World1400Gold12/Gems6. Fourmapsrefinedfromverified155source, maxgradient.36/coastsfixed, not stacked156; originalmanualsource/assetsunchanged.18focused+native4maps/editor/directGPU pass, compileall;~16.7ms shortcameraprobes, no certification. Currentformat39 catalogs migrate. RecallTRADE_AND_BORDERS_V157.txt,VALIDATION_V157.txt. Coring/Claims user-tested; Market TODO gameplay.


## V158 consolidated borders and fermentable goods
694land/418water absorbed across4maps;10%land reduction,water<=25%pertype. World1400=3537land+433sea+245ocean=4215;World1401=1188+410+336=1934;Japan=720+196+423=1339;NA=802+145+114=1061. Same-country/terrain/region,capitals/rare/corridors/chartsprotected;quotientlinks/profiles/titles/regionscleaned. Freshfieldno broadcentrefreeze,361safe shared-corner rounds. Editorusesnodedcacheforborders/highlight. Source/background/assetsunchanged;4newicons. Horses->Livestock,Fruit/Wine/Wineyard;17raw9created26goods9workshops. Format40,newcampaignrequired;oldfilesuntouched,v157archivekept.26focused+compile+native4maps/editor+GPU12views pass;buffers+7-26%,warmmedians~16.7ms,no statisticalcertification.3preexistingWorld0off-polymicrocentresretained. RecallBORDER_CONSOLIDATION_V158.txt,VALIDATION_V158.txt. Coring/Claims user-tested;MarketTODOgameplay.


## V159 European density / island waters / neutral editor
World1400=3580land+433sea+192ocean=4205;World1401=1352+410+282=2044. Combined Europe focus241/206.224new districts,17dense districts absorbed,38curved island routes,107oceans absorbed. Preserve capitals/coasts/manual source/assets and Japan/NA map files. Neutral batch button clears political titles, preserves goods/geography/links/properties; no special uninhabited flag. Format41,new campaign.12focused tests,314sources,native editor+2maps,12GPUviews/212new picks.2new float32 boundary sample differences documented,no interior coverage changes in views. Warm medians~16.7ms,mesharrays~1%lower. Recall GEOGRAPHY_AND_EDITOR_V159.txt / VALIDATION_V159.txt. Coring/Claims user-tested;Market gameplay TODO.


## V160 small physical-island water / Guinea coast
All4maps:physical component detection including detached pieces sharing mainland IDs;rounded coastal sectors,remaining boxed routes rebuilt,ocean dissolution,slivers absorbed,compact hole cuts with cached borders retained. Counts:World0=3583land+510sea+60ocean=4153;World1=1355+481+146=1982;Japan=720+217+349=1286;NA=802+208+111=1121. NewIslandSeaIDs151/146/36/31;components945/921/62/50 per map (not unique global islands).3neutral passable Food/Plains/Forest Guinea Coast provinces per world:SONG->Lagos Coast->Western Niger Delta->Cross River Coast->KONG;Sahara gates2. Culture defaults approximate. Region cleanup/marine chart rules preserve unknown oceans;old offshore gap1.1links. Format42,newcampaign,v159archivekept.17focused+320compile+4native+18GPUviews/22picks pass,2coastalprecisionpixels documented. GEOS false overlap regression fixed via1e-6audit grid.2World0/44NA old disconnected mainland coastal rows unchanged.1NA zeroarea component1.4e-13excluded frommaterialconnectivity. Warm16.5-16.8ms;World1mesh+6.1%,otherslower. Assets/manualsourceunchanged. Recall ISLANDS_AND_GUINEA_V160.txt / VALIDATION_V160.txt. Coring/Claims user-tested;Market gameplay TODO.


## v161 (2026-11-22) ownership/editor/markers
230 new v159/v160 land districts reviewed,136 changed,22 added tags. Explicit historical/capital scale limits and placeholder banners in OWNERSHIP_AND_EDITOR_V161.txt. Old assets/geometries/countries unchanged. Editor Provinces menu automatic/click-polyline cuts,Enter/Escape,Undo/export. Tags menu four-character country/capital,Japan scenario-only. Shapely editor dependency. Army height -25%,flag glyph96x64,shared hit dimensions. Format43/new game.11 focused/325 compile/native editor/GPU/two worlds pass. WARNING matched short World1400 turn median +32.7%; graphics ~16.7ms steady. One pair,not statistical/new accepted ceiling. Coring/Claims user-tested;Market gameplay TODO.


## v162 cleanup / water borders
Remove142dead Canvas function lines/siximports/two obsolete integration tests.143small sea zones merged (68/60/12/3),200retained for safety. Counts:4085/1922/1274/1118. Noded water display network,499bounded precision faces healed, tiny chains joined before filtering, .001display tolerance; old land/coast border rows and all fill rings unchanged. Water draw segments13-49%lower; assets/manual/country data unchanged. Exact charts/edges; no new Ocean sight edges.14focused tests/330compile/56GPUviews/32picks/native World1400 graphics pass. Raw endpoints can lie on long strokes;2280new flags all pixel-covered,zero unresolved. Warm16.6ms,no statistical/turn claim; v161turn warning retained. Format44/new game. Read CLEANUP_AND_WATER_BORDERS_V162.txt/VALIDATION_V162.txt. Coring/Claims user-tested;Market gameplay TODO.


## v163 (2026-11-23) calendar/clans/event deadlines
End1603-12-31. World1400 all34Japan tags with owned seats/starting armies;
13local subdivisions (53clan provinces),3596land/4098total. Parent land/graph
conserved;cached water/nonlocal borders unchanged. Source clans are approximate
Muromachi authority proxies, not sovereign-state survey;JSOU mainland proxy.
Other maps/manualsource unchanged. Inclusive min_date/past_date eligibility,
not guaranteed firing. Format45/newgame.14focused/334compile/27GPUviews/34picks/
nativeJASH startup pass;no manual acceptance/turnbenchmark. +2912preparedbytes;
34newactive tags => unmeasured turnwork;v161warning retained. Ideas only in
CONFLICT_DESIGN_V163.txt. Coring/Claims user-tested;Market gameplay TODO.


## v164 (2026-11-23) coast-only water / peacetime warfare direction
All4maps:old water IDs replaced. Sea/Ocean counts464/29,417/26,150/10,290/24;
land unchanged3596/1355/720/802. No uncentred/decorative island zone seeds or
connections, no offshore sea corridors. Raw land/edges/assets/manual source
unchanged. Cache land borders retained;new water network and coast-region charts.
Render-only epsilon.002 water cache (maxcorner.004) removes sampled raster
cracks;source geometry/picking/bounds/graph exact. Fingerprint invalidates on
water edits;no extra draw pass/runtimeGIS. Format46/newcampaign.15focusedcases/
337compile/16GPUviews/16picks/5cutprobes/nativeJASH pass,no manual acceptance.
Geometryarrays-6.76/-15.84/-40.73/-14.50%. WARNINGnativezoommedian16.7->33.3ms,
RAM+20MB;warm/panssimilar,framepaced/nonstatistical,no raised acceptance/no turns.
User wants active layered warfare DURINGpeace, not more demands leading to war:
PEACETIME_WARFARE_V164.txt supersedesv163direction. Envoy preaching/debate/
defence;merchant houses/subsidies/contracts/marketshare attacks and counters.
Proposals only. Coring/Claims user-tested;Market gameplay TODO.

2026-11-24 v165: Japan redesign. Regional648land/808locations,34clans.
World3591land/4084locations,29Japanclans;remove world-only JSIB/JSOU/JTOK/JROK/
JCHI, retain regional definitions and flags. Cartographic simplification, not
historical annexations.72regional+5world merges;shared bounded field, shores
fixed;water/assets/manual source unchanged.11focused/344compile/12GPUviews/
12capitalpicks/nativebothstartup pass. Format47/newcampaign. WARNING prepared
arraybytes Japan9246368->10714328(+15.88%),World56240880->56327456(+0.15%).
No raised performance ceiling,no speedup/turn claim,no manual playthrough.
Religious Warfare p001 remains a removable isolated sandbox under prototypes;
main game does not import it. Coring/Claims tested;Market remains gameplay TODO.

2026-11-24 v166:41geographic shared borders(38river/3coarse mountain axes),
all4maps,IDs/locationrecords/waterfills/coasts/assets/manualsource unchanged.
NaturalEarth guides in data/scenarios/geographic_border_guides.json;mountain
axes use coarse0.5deg elevation,not surveyed ridges/historical political lines.
Fix v165 generic bake losing shared water topology:tools/build_render_outlines
now always uses globalwaterpartition;no shortwaterjunction deletion by builder,
GLfallback or editorcache.8focused/349compile/28GPUviews/62791transitions/
nativegame+editor pass;World2448->0/Japan3783->0missing sampled waterstrokes.
PreparedbytesWorld+0.051%,other3slightlydown;priorwarnings/ceilingsremain.
No speedup/turn/manualacceptance claim. Format48/newcampaign. Religioussandbox
staysseparate. Coring/Claims tested;Market gameplay TODO remains.

2026-11-24 v167:51more shared geographic borders across4maps(13lake shores,
31rivers,6coarse mountainaxes,1saltflatmargin). Exclude v166changedprovinces;
shortestarc handles closed lake guide seam. Filter explicit reservoirs/dam/date
metadata;keep source dates,not 1400shorelineclaims. No new lakewaterlocations,
impassability/movementrules or locationrecord changes. Coast/water/assets/manual
bundle unchanged.11focused/351compile/46GPUviews(18land+28water)/70608water
transitions/nativegame+editor pass;no manualacceptance/turn/speedupclaim.
PreparedWorld+0.073%,World1401+0.009%,Japan/NA down;priorwarningsremain,no raised
ceilings. Format49/newcampaign. Religiousprototype remains isolated;Market TODO.

2026-11-24 v168:worldwide naturalization247additional shared paths(193modern
admin1,41modern country,13river),preserve previous geographic guides. Germany
modern-footprint centres40->46/45->52(+15%/15.56%);historical owners retained,
river/admin/local district lines explicitly approximate,not 1400duchy claims.
58physical island connectors replace Ocean only,all passable land belongs to
one combinedland/sea component permap. World1400 includesAtlanticislandchain
andAustralia/NZ;World1401 retainsAustraliaomission. Physical inland basins remain
separate. No virtualOceanjumps/backgroundonlyisland seeds/no landcuts. Existing
armyseaentryprohibition preserved;map/exploration connectivity only. Format50
newcampaign. Religiousprototype isolated,Market gameplayTODO remains.
Validationv168:14focused/356compile/104GPUchecks/58picks/153529watertransitions/
nativegame+editor pass;no manualacceptance/turnbenchmark. PreparedWorld+0.272%,
World1401+0.040%,Japan-2.321%,NA-0.447%;shortGPUtimingsunstable,no raisedceilings
or speedupclaim. World1401old1pixelgaphealed(2samples),independentlysourcechecked.
Japanpre-existing0.09463sourceareaoverlapunchanged. Assets2890/manual39unchanged.

2026-11-24 v169: selected western-European approximate1400frontiers, GRND,
Genoese capital/Corsica correction, nine shared geographic paths, 32 neutral
impassable crests with19namedpassgaps perworldmap. World1400 3719/4238,
World1401 1459/1911; Japan/NA unchanged. Water/exploration connectors preserved,
army sea entry still forbidden. 219newlandlocations/220ownerassignments total.
New fractional-pan ID seams fixed by .001unit offline guard restricted to changed
land+neighbours;sourcepick/geometry unchanged,cacheinvalidatesafteredits.
18focused/361compile/92GPUchecks/88picks/38passprobes/217196watertransitions/
nativegame+editorpassed;no manualGUI/turnbenchmark. ArraysWorld+3.0513%,
World1401+5.0265%;warnincreaseddata,priorceilingsunchanged,no speedupclaim.
JAPA/RYUK World1400 stale capital references and Japan tiny source overlap already
existinv168,separatelyreported. Assets2890/manual39unchanged;add2GRNDassets.
Format51/newcampaign. Religiousprototype remains separate;Market gameplayTODO.

2026-11-24 v170: userretiredWorld1401toLegacy/archived_v170;activeWorld1400,
Japan,NorthAmerica only;defaultgame/editorWorld1400.2288movedfilesmanifestSHA
(3map/background,2285oldinfo/auditthroughv140). Requiredresearch/vendors retained.
World1400 coarseGermanreview53ownerchanges,11newtags WURZ/MAGD/MEIS/THUR/
BING/BLAN/BSTR/BERG/BREM/LUBE/HAMB;BAVA=Munich. No geometry/location growth.
Literalcoreschecked;sharedsmalljurisdictionsstillaggregated. Newflags are
explicitplaceholders. Nice=Savoy,NaplesmauvetodistinguishFrance. WiderEurope
stillneedsincrementalreview.7focused/363compile/nativegame+editorpassed;
no manualGUI/no speedbenchmark.2892assets preserved(1backgroundarchived),
39manualfilesunchanged. NewtagsaddAIload,nospeedupclaim,priorceilingsremain.
Format52/newcampaign. Religiousprototypeisolated;MarketgameplayTODOretained.

2026-11-24 v171: World1400 historical-envelope geometry pass.28 explicit
moddable guides;155 added land locations ->3874land/4393total;304 edited records,
186 resulting owner assignments,14 new tags MAIN/BAMB/ANHA/CLEV/HOLR/OTTO/MOLD/
RAGU/ZETA/PSKO/TVER/RYAZ/MZPL/MZWA. Source coasts/water/crests unchanged,
parent areas conserved,no overlaps,graph connected. Danube/Dniester actual
retained vector sections used;boundaries elsewhere generalized,not exact GIS.
Belgrade pre1403 corrected;Serbia named Moravian Serbia. Population profiles
inherited,not converted. World1401 stays archived;Japan/NA/manual source unchanged.
13focused/367compile;74GPUcoverage+picks,14eachTI/FoW/highlights,191676water
transitions;nativegame+editor passed. No manualGUI acceptance. Prepared arrays
+1.3439%,sourceJSON+1.5205%,landcount+4.17%;warn increased data and simulation
load. Short sequential timings warmup/order sensitive,no speedup/native/turn
certification,no raised ceilings.2902priorassets/manual39unchanged,14newflag
placeholders. JAPA/RYUK old stale capital findings retained. Format53/newcampaign.
Remaining European work:Greece,Albania,Italian minor states,Scandinavian frontiers,
farther Russian regions and feudal enclaves;do not claim all Europe completed.
Religious warfare prototype remains separate;Market gameplay TODO retained.


v172: World1400 NorthAfrica/MiddleEast pass;13 authored generalized historical
control envelopes,78newland (3952land/4471total),188edited/124ownerassignments.
TRIP,TREB,GEOR,SHIR,JALA with owned capital sites;MAML territory unified EGYP,
World1400 MAML cap null;Faraj at Cairo,QARA early Van seat,Timurid Iranian plateau.
Start1400,not post1401/1402/1408 control. No exact GIS/full-world claim. Othermaps,
source coasts/sea/crests/passes,manual39/prior2916assets/Legacy2288unchanged.
Five new placeholder flags. Runtime changes version literals only;shared offline
partition helper takes namespace/seats instead of copying the algorithm.
13focused/371compile;34GPUviews+picks,14eachTI/FoW/highlight,71141water samples;
nativegame+World1400editor passed,notmanualGUI. Arrays+0.80375%;72warmed interleaved
GPU-only median18.23->18.74ms(+2.78%),p9524.23->24.63;initialshortpair noisierand
slower retained. No raised ceilings,no turn acceptance. Format54/newcampaign.
India/EastAsia/Africa southSahara/Americas next;European minor regions not all
finished. Old JAPA/RYUK stale capitals retained,notnewfailures. Market gameplay
TODO retained;religious warfare prototype remains separate.


v173:MapEditor Zoom in/out buttons reuse wheel zoom_by and retained Canvas IDs;
initial fit deferred until layout,bounds0.05..12inclusive. SingleGame-menuFoW/TI
toggle;toolbar duplicate removed. Game-menu Developer:neighbours declare war uses
unique current-owned adjacent land nation pairs,includesplayer,excludesneutral/
water/inactive. Existing declaration/stability/subject/truce rules and popups
apply;reverse initiation ifrefused;already-war/propagated pairs skipped. Busyturn
refuses;UIrefreshonce. Masswarscanincreaseturncost;noautomaticturnworkadded.
11focused/373compiled;nativeTkeditorbuttons+menupassed;noGPUbenchmark/manualplay/
full-worldstressrun.2980trackeddata/assets/mapspathsunchanged;format54retained.
No geography or historical-finding fixes inthisrelease.


v174:World1400 Greece/Aegean/Anatolian smaller-states pass followed by selected
India cores.32moddable guides,77newland (4029land/4548total),151edited/93owner
assignments.16tags ACHA IOAN ARTA THEB CEPH NAXO RHOD CYPR GATL CAND ERZN DULK RAMA
JAUN GUJR MLWA. AthensVenetian;ThebesAntonio;ByzantineMorea;separateEpirus/Tocco;
VenetianCrete/Euboea/Corfu/ports,KnightsRhodes,GattilusioLesbos,GenoeseChios/
Famagusta,LusignanCyprus;Sinop/Erzincan/Dulkadir/Ramazan local cores;no backdated
post1402beyliks. Jaunpur,autonomousGujarat/Malwa governor names;formal1401/1407not
backdated;Delhi/Bahmani/Vijayanagara cores;Gulbarga/Hampi capital sites. Bounded
Venice/Treviso capital correction;excludePadua. Eleven source-island masks;
mainland guides exclude islands to prevent Chalkis fragment ownership error.
Sourcecoasts/water/crests/passes,othermaps/manual39/prior2921assets/Legacy2288
unchanged;16newplaceholderflags. Inherited demographics/environments,notconverted.
13focused/377compile;50GPUviews+picks,16eachTI/FoW/select,136564water samples;
nativegame16newstates600men atcap and Worldeditor7cap selections passed. Native
probe's obsolete v173toolbar-toggle selector fixed to actualmenu;initial failure
report retained/classified. NotmanualGUI/completeatlas/turnacceptance. Arrays
+0.4433%;land+1.9484%,16states add simulation/startingbalancework. Short24sample
GPU timings secondrunlower:order/warmup sensitive,nospeedup or raisedceilings.
Format55/newcampaign. Next remainingIndia/EastAsia/SEAsia/AfricasouthSahara/
Americas;Greek/Anatolianminor fiefs still generalized. Market gameplay TODO and
separate religious-warfare prototype retained;old JAPA/RYUK findings unchanged.

2026-11-25 v175:Nordic/Eastern World1400 historical frontiers;32newland,4061land/4580total;Norwegian landscapes,Danish easternlands,Swedish Finland/Smaland,NovgorodianKarelia,TeutonicGotland. Eight authoredguides+2lakepairs. No newtags/coasts/water/crests/assets/othermaps. Format56newcampaign.12focused/381compiled;GPU/nativegame/editor passed. Preparedarrays+0.5400%;no raised ceilings or speedup claim. Fullsource/limitations:HISTORICAL_NORDIC_EASTERN_V175.txt.

2026-11-25 v176:User requires historical border work reshape EXISTING provinces,never add IDs for fitting. Policy persisted. Fixed4061land/4580total;50geometryrecords/21historical+4riverpairs;58ownerchanges. AddDAVI/CHAM/LANN/LANS using existinglocations. Selected mainlandSEAsia/Yunnan cores only;restworld remains. Preservecoasts/water/crests/profiles/goods/othermaps/assets. 12focused/385compiled,106GPUviews/nativeDAVI/editorpassed. Four new600men-capital armies. Arrays+0.6012%;no speedup/turnacceptance or raised ceilings. Format57newcampaign. HISTORICAL_ASIA_V176.txt sources/limits.

2026-11-25 v177: User requests observed spike reduction >=25%, then existing-ID
naturalization in exact order: MiddleEast/Arabia,Persia,Mongolia,China,Korea,
Indochina/Indonesia,Burma,India,Egypt,Aden,Ethiopia,EastAfrica/Madagascar,
WestAfrica,Kongo,SouthAfrica,SouthAmerica,LatinAmerica,NorthAmerica. Follow modern
internal borders where applicable, no microprovinces, keep sea zones, unsupported
political control Neutral (not uninhabited). Restrict broad Native ownership to
supported local cores. Presentation repair transaction gives alternating median
-56.43%, max-62.49%; no whole-turn CPU guarantee. Old-map35dailyhashesequal.
World324existing shapes/1370ownerchanges/19newtags/4barriers; NA36/352/3newtags.
Counts unchanged4061/4580 and802/1132. Newformat58campaign. Sources,approximation,
placeholderflags,representativecamps and Kano/Sahara-layout limit in
ORDERED_WORLD_REVIEW_V177.txt. Market gameplay TODO; religious prototype separate.

2026-11-25 v178:User confirmed land-only20%each requested geographicregion,
mainlandSouthernAfrica southZambezi;Americas on bothmaintainedmaps. World332IDs
merged=>3729land/4248total;NA161=>641/971;Japanunchanged. Sameowner/controller,
region/good/titles/passability,realsharededge,nocap/impassable/water merges.
Seven localNative tagsACOM/HOPI/ZUNI/SPIR/ETOW/CHAC/TAIN;12dormantformer tags,
26historicalcores14tags,1390-1399window inclByza/Delhi. No broadNativeblocks.
Ownerplausibilityscreen allsource land;unknownNeutral!=uninhabited. Mamlukmain
coastalchain connected;2documentedCiliciannaiblikenclaves legitimatelydetached.
CorrectAUSTVienna/NAVAPamplona/Pisa1399MILN. Sources/uncertainty/placeholderflags
DENSITY_AND_CORES_V178.txt. Newformat59campaign;province-basedbalancechanges.
Worldfillunion reusesoldguards;NAretainsoldfillparts due independent1pixeltest.
No raisedperformanceceilings/claimedturnspeedup. Market gameplay remains TODO;
religiouswarfareprototype separate. Keep newborderwork frominventingmicroprovs.

Current release v179: live ownership-aware capitals; highest total development on capital loss, no marker after elimination; Austria default white. Optional live_capitals save field, format59 unchanged.

Current release v180:240microprovince IDs merged(236World/3NA/1Japan);new counts3493/4012,638/968,647/814. Save60:new campaign. Exact source fill/coasts and sea geometry retained;no runtime renderer changes or raised performance limits.

Current release v181: 39 naturalized pairs (31 World, 1 Mexico/NA, 7 Japan); 19 physical and 20 modern same-owner internal guides. IDs/data/countries/sea/coasts retained; save60 unchanged. World arrays +0.21%, paired short GPU median about +6%; no raised performance limits.


## v182 density and T junctions
Europe land records/geometry/guard fills are preserved. Reduce the densest half
of >=40-province non-European regions by 20 percent, plus Africa/South America.
Safe shared T junctions are curved offline; protected cases are explicitly listed.
Save 61/new campaign; all maintained maps updated. Renderer remains retained GL.
See BORDER_AND_DENSITY_V182.txt, VALIDATION_V182.txt and BASELINE_V182.json.
Market remains on the user TODO test list.


Current release v183: six southern South America provinces reshaped, two modern Argentina admin-1 fits plus one artificial shared curve. IDs/records/other maps/coasts retained; save61. See SOUTHERN_SOUTH_AMERICA_V183.txt. WARNING: alternating GPU median +10.03%, arrays +0.034%; manual performance acceptance pending, no ceilings raised. Market remains TODO.

Current release v184: southern South America, two L bends/eight T-like junctions across15 provinces; prior admin fits/IDs/coasts/records retained, save61. Offline shared patches only. Four focused regressions/56GPU views; map-only alternating8.507->8.562ms, arrays+0.097%; no changed performance ceilings/manual acceptance. Market remains TODO.

Current release v185: isolated configurations/southern_organic_experiment, southern30->45organic provinces/full3051land3570total; built-in maps/data/assets unchanged. Open Run_Southern_Organic_Editor.bat or game launcher. Fresh experimental saves; save61normal retained. Four focused tests/407compiled/90GPUviews/native editor+game pass;3proven subpixel coast differences, no interior gaps; map-only GPU+1.86%,arrays+0.324%, no main adoption/raised limits. See ORGANIC_MAP_PROTOTYPE_V185.txt. Market remains TODO.


Current release v186: user-approved southern185layout promoted unchanged; US modern state guides/organic internal cells on World and NA; historical owner/controller fronts,all prior IDs,coasts/sea/assets preserved. World3057/3576,NA631/961,Japan583/750. Save62/fresh campaign. No new runtime renderer/simulation logic. See US_STATES_AND_ORGANIC_V186.txt. Market remains TODO.
world_1400: alternating median 8.741->9.231 ms (+5.61%); arrays 66,675,000->69,084,984 bytes (+3.61%).
north_america: alternating median 2.605->2.758 ms (+5.88%); arrays 14,852,280->17,390,672 bytes (+17.09%).

V187:China285->228/India133->107/coastal Brazil20->16 organic rebuild on mainWorld;authorized20% reduction,surviving IDs and historical fronts fixed. Othermaps/water unchanged. Save63. World alternating GPU median 8.116->8.367ms (+3.09%); prepared arrays 69,084,984->68,608,872bytes (-0.69%). Market remains TODO.

V188:Indochina55->59,Tibet61->65,Persia34->36,Mongolia56->60,India107->152 whole-region organic remesh. World3029/3548;all old IDs/water/protected terrain retained. Save64. World alternating GPU median 10.181->10.467ms (+2.81%); prepared arrays 68,608,872->68,602,888bytes (-0.01%). Market remains TODO.

Packaging policy (user request): Future release ZIPs must exclude every Legacy directory. After the remaining Asia rebuild, remove obsolete audits and redundant files through v180; retain runtime dependencies, assets, and active authoring dependencies.

V189:remainingAsia624->671;World3076land/3595total;save65. World map-only alternating GPU median 20.129->20.258ms (+0.64%); arrays 68,602,888->68,392,304bytes (-0.31%). Legacy must never be included in future ZIPs. Obsolete audit/info through180 removed except source-referenced inputs. Market remains TODO.

V190: both Japan campaigns/northern Africa rebuilt, Asian barriers and global land fragments repaired. Save66. Details: REGIONAL_REBUILD_V190.txt. Market remains TODO. Legacy excluded from ZIP.
world_1400: alternating GPU median 7.672->7.822ms (+1.95%); arrays 68,392,304->68,188,168bytes (-0.30%).
japan_1400: alternating GPU median 2.824->1.944ms (-31.14%); arrays 11,407,272->8,397,096bytes (-26.39%).
north_america: alternating GPU median 2.301->2.218ms (-3.64%); arrays 17,390,672->16,525,832bytes (-4.97%).

V191:remainingAfrica145->153, all IDs retained; World3112/3631; save67. Integer-safe seeds are opt-in authoring only. Legacy continent labels can include Arabia/Sardinia: use independent geographic masks and prior regional memberships for scope. World alternating map-only GPU median 8.805->8.974ms (+1.92%); arrays 68,188,168->68,103,104bytes (-0.12%). Legacy excluded from ZIP; Market remains TODO.

V192: Canada/Australia rebuilt on World, Canada on North America; preserve US state members and physical coasts. world_1400 3124 land/3643 total; north_america 643 land/973 total; japan_1400 619 land/786 total. Fresh save68. world_1400: alternating map-only GPU median 7.709->8.073ms (+4.73%); arrays 68,103,104->68,149,112bytes (+0.07%). north_america: alternating map-only GPU median 2.129->1.998ms (-6.16%); arrays 16,525,832->15,094,376bytes (-8.66%). Legacy excluded; Market remains TODO.

V193:Australia: 20 coastal provinces + arid interior with modern state guides; Canada: 30% fewer playable cells both maps; both Japan shared political graphs curved and remeshed; Latin America/Mexico rebuilt with high-crest obstacles. world_1400: 3071 land/3590 total; north_america: 576 land/906 total; japan_1400: 496 land/663 total. Fresh save 69. world_1400: alternating map-only GPU median 7.867->7.790ms (-0.97%); arrays 68,149,112->68,449,864bytes (+0.44%). north_america: alternating map-only GPU median 3.509->3.334ms (-5.00%); arrays 15,094,376->14,299,944bytes (-5.26%). japan_1400: alternating map-only GPU median 2.313->2.840ms (+22.76%); arrays 8,397,096->11,491,104bytes (+36.85%). Legacy excluded; Market remains TODO.

V194: Europe 783->798 with geographic fits and fixed historical fronts; Australia 20coastal+interior curved with fixed state lines; Greenland six total each map (five coastal + one neutral isolated ice interior); World north cut canonical73 and shifted, height 1241. Original assets/Japan retained. Fresh save 70. world_1400: map-only draw median 8.960->8.990 ms (+0.33%); arrays 68,452,024->70,275,152 bytes (+2.66%). north_america: map-only draw median 4.076->3.883 ms (-4.75%); arrays 14,299,944->14,278,504 bytes (-0.15%). No accepted performance ceiling increase. Legacy/candidates excluded.

V195 Europe: Germany/Balkans first, then rest; fresh cell partition covers 782 provinces, including 62 unsupported German seat jurisdictions rebuilt jointly. Other multi-province historical owner masks retiled internally. Smaller .35-unit nominal curves and 62 final geographic fits. 798 playable Europe cells retained; +/-15% allowed. Keep impassable areas and all other campaigns/assets. World map-only draw median 9.348->10.488 ms (+12.20%); arrays 70,275,152->74,717,480 bytes (+6.32%). Warn positive costs; no ceiling increase. Fresh save71.
