PROJECT SENGOKU v286 - Siberian regions, compact Areas and Tundra
27 December 2026 | Not-main / Japan branch only

The expanded East Asia campaign replaces Siberia & Steppe with 80 geographic
Regions. Their map footprints target 800,000 square map units, within the
rough size range of the Chinese Regions; population/province density is lower.
The full playable land map now has 1,991 Areas, each containing 3-5 provinces
inside one Region. Existing Regions outside Siberia/steppe are preserved.
Muted pastel/earth Area colours use the Japanese hue family. The Areas layer
reads the authoritative catalog. All land, including impassable locations, is
covered once. Offshore administrative groupings do not add movement links.

143 northern Siberian locations use Tundra vegetation and Polar climate.
Physical terrain, IDs, province geometry, ownership, demographics, markets,
travel/exploration links and all 154 water locations remain unchanged.
The approximate biome boundary is 69 N, extending south to 66 N in Chukotka.
This is a coarse map-scale approximation, not a reconstruction of 1400 treeline.

New campaigns are required for this Regions/Areas setup. Save envelope
world-conquest-godot-1 is unchanged; administrative_setup_revision=286 is
checked explicitly on load. Earlier administrative setups are rejected with
an explanation; saved campaigns are never silently regrouped or overwritten.
The selector atlas was rebaked against the current source, keeping its pixels,
dimensions and picking IDs unchanged. Office Universalis was not modified.

Policy: data/regions/frontier/administrative_regions.json
Offline tool: tools/rebuild_administrative_areas.py (requires a reviewed backup).
Evidence and before/after maps: reports/VALIDATION_V286.txt / BASELINE_V286.json.

PROJECT SENGOKU v285 - Atlas, battle log and event layout
27 December 2026 | Not-main / Japan branch only

The Japan nation-selector atlas is rebaked against the current campaign source;
its stale source hash had disabled it. Geometry, pick IDs, preview dimensions
and all preview image pixels are unchanged. Region-focus buttons share one
atlas dropdown; all four selection mapmodes remain available.

Battle history uses aligned province / inclusive duration / attacker flag /
attacker losses / separator / defender losses / defender flag / warscore
columns. Both sides retain participant loss tooltips and victory colours.
New reports record their tactical founding nations; older reports use casualty
participants to choose a representative flag without rewriting their history.

Event artwork fills the window width with equal side insets. The objective,
narrative and choices follow below in a scrollable body. The separate close
button and event speed bar are removed; Esc still postpones unanswered events.
A resolution-independent gilt border frames events, with white tooltips.

Save format world-conquest-godot-1 retained; no new campaign required. Reporting
metadata is additive; no combat calculations or campaign geography changed.
See reports/VALIDATION_V285.txt and BASELINE_V285.json for focused evidence.

PROJECT SENGOKU v284 - Mandate and Imperial Court safeguards
27 December 2026 | Not-main / Japan branch only

Hover Mandate for the current signed monthly breakdown: ruler legitimacy,
effective Authority, loyal/growing tributaries and uncontrolled Great Wall keys.
The read-only court query shares the settlement formula and does not consume
tributary growth. Ordinary campaign snapshots do not add a province scan.

Region-specific decisions follow the actual capital; unavailable regions are
hidden and capital relocation refreshes even during the same paused day.
Form Japan requires a Japanese-region capital. Other unmet requirements remain
visible with their explanations. AI and direct commands use the same rules.

Japanese Clans is a monarchy-only, unchangeable tier-one reform. It cannot be
replaced within that government, but changing government form removes it and
its bonuses. Returning to monarchy allows selecting it again under the normal
culture/capital requirements. Obsolete clan reforms on saved non-monarchies
are removed explicitly on load. The separate government-form Values and costs
still apply. This supersedes the earlier request to block government changes.

The reform enables Imperial Court participation, grants 5 support once each
year and discounts recruitment of the Peasant Levy unit by 5%. Its discount
uses the shared human/AI recruitment price; temporary wartime peasant service
still has no monetary charge. Nonmembers cannot gain court support or act.
The court has compact actions with costs in tooltips, a right-clickable title
holder flag banner, and the current shogun's linked character name. The leading
claimant section is removed. Monthly support hover lists only active sources,
with green gains, red losses and a white heading.

Save format world-conquest-godot-1 retained; no new campaign required. Map
geometry, ownership, demographics, IDs and the separate baseline are unchanged.
Focused evidence: reports/VALIDATION_V284.txt and BASELINE_V284.json.

PROJECT SENGOKU v283 - Daily battles, war history and subject loyalty
26 December 2026 | Not-main / Japan branch only

Battles alternate one Fire/Shock exchange per day and draw Dawn/Noon/Dusk
(30/40/30) from saved simulation RNG. The existing battlefield painting resolver
uses the actual day's time. Military technologies JP_MIL_04 and JP_MIL_06 each
add one centre slot; side frontages are 9/10/11 with two slots on each flank.
The battle board and visual replay align differing widths against the widest
frontage. War summaries retain completed battle results independently of later
battles at the same province: location, per-side losses, per-tag tooltips, actual
battle-score change and victory colour.

Light Infantry (Light Ashigaru / regional equivalents) is retired. Existing
regiments, garrisons, snapshots and queued training convert to Infantry with
men, regiment IDs, morale and progress retained. Training Grounds now grant
0.01 monthly Army tradition per completed controlled level instead of force
capacity; the existing 0.5 monthly tradition decay still applies.

Province Society uses the exclusive social census for both pie shares and
adjacent headcounts; the duplicated settlement Urban/Rural headings are gone.
Mandate reforms use unnumbered names, connected markers and completed styling,
with a centred title banner. Subjects strictly above 50% liberty desire withhold
tribute and defend their legal homeland only; war membership remains unchanged.
Armies already abroad return home and outbound orders are cancelled.

Save format remains world-conquest-godot-1. No new campaign is required.
Existing three-day battle records remain loadable and switch to daily phases
on the next exchange. No geography, province IDs or demographics were changed.
Validation: 46 focused native checks, 25 actual GUI checks and 32 campaign days.
reports/VALIDATION_V283.txt.

PROJECT SENGOKU v282 - Cultural policy, compact Estates, map purchases and battle scenery
26 December 2026 | Not-main / Japan branch only

Culture acceptance is editable again, using the existing six levels and cooldown.
Accepted/Integrated foreign cultures can create or restore up to four foreign
estate cards. Primary-culture promotion transfers matching foreign privileges to
the basic estates as before. Changing Primary culture or national religion now
requires strictly more than 50% of national population, including native/AI actions.
No change to the demographic data or the composition of existing countries.

Local identity: at least 50% Primary culture removes cultural unrest and economic
penalties; at least 50% national faith removes religious penalties. Below either
threshold the deficit scales continuously from zero to one. Each identity can
reduce production/tax basis by up to 20% and Authority target by up to 20 points;
the two production multipliers combine multiplicatively. Acceptance still modifies
cultural unrest, and tolerance still modifies religious unrest. Religion no longer
imposes a national disunity spillover on locally compliant provinces. Neutral
provinces remain exempt. Existing distance, occupation, corruption and core rules
still apply; this does not guarantee full Authority in a compliant province.

Estates use compact single-line rows: name, stat icons/values, privilege icons and
one Interactions selector. Foreign estates can be accepted from the same page.
The second estate tab is Objectives, including the existing Secret Objective.
There is one Call Diet button. The compact Diet offers exactly one deterministic
request per active estate; choose one objective, retaining the existing cost,
cooldown, deadline, reward and failure rules. Hover a request for exact targets.
Council is the sole advisor recruitment location; the duplicate Court button is
removed. Recruitment names are global; unit IDs, stats and prerequisites stay.
Army paintings fill their preview with preserved proportions and centre cropping.

Purchase Maps in Diplomacy quotes fully charted regions with unknown locations.
All provinces assigned to the region must be known to the seller. Premium prices
start at 250 gold plus unknown locations/development. Selling requires peace,
at least +50 seller opinion and a strategic acceptance score of 65; an alliance
helps, and owning territory in the sold region makes a sale harder. No charge on
refusal/stale quote/duplicate purchase. Only permanent map knowledge transfers,
not live sight or enemy units. Monthly AI buyers use the same validated action,
only buy from AI allies, start with over 600 gold and retain at least 300 gold.
AI never forces a human seller to accept a sale.

Fetched upstream ad21909, containing 90 supplied battlefield PNGs rather than a
single Battle_screen_backgrounds_90.png atlas. They now live in Assets/battlefields
with their directory layout and original HTML catalogue. A battlefield scene is
selected from terrain/vegetation/Dawn-Noon-Dusk (Dawn uses morning). Missing
combinations retain terrain/time where possible, with authored fallbacks. Two
variants are selected stably. The current phased resolver has no mechanical
time of day: its scenery time is presentation-only and consumes no campaign RNG;
legacy battles use their reported time. No combat formulas or pacing were changed.
All images are 1254x410; only up to four scene textures are retained (about 7.85 MiB
raw RGBA before driver overhead). No graphics budget increase or GT510 claim.

Province IDs, geometry, borders, population, ownership and save format are unchanged.
Optional derived identity fields are recalculated through existing policy refreshes.
Validation: reports/VALIDATION_V282.txt; BASELINE_V282.json.

PROJECT SENGOKU v281 - Central Assets, global research art and Mandate effects
24 December 2026 | Not-main / Japan branch only

All runtime art is under World_Conquest_Godot/Assets with exact uppercase A.
The former assets tree and ten images from data/tools were relocated, including
source elevation and regional texture inputs. Renderers, content, preview loaders
and offline art producers use the new paths. Historical report screenshots and
baseline manifests remain evidence outside the runtime asset directory. Existing
saved flag URLs resolve through ui/asset_paths.gd without mutating saved state.
The case-only move is recorded in Git for Linux/cloud checkouts. New checkouts or
older local caches can require an asset import; the existing launcher does it.

Army paintings fit completely inside their preview with preserved proportions.
Capital provinces show a gold star beside the four environment icons. The badge
follows legal capital ownership, is hidden by current FOW, and updates even when
the rest of the selected province view remains cached.

Technology names, descriptions, sponsorship and unlock captions use global terms.
Two original High Renaissance-style atlases replace the Japanese-themed research
paintings: Assets/backgrounds/global_research_1_v281.png and global_research_2_v281.png.
They contain 40 paintings used by all 120 research entries. Both retain 1536x1024
source dimensions and shared AtlasTextures. Research IDs, costs, dates, effects,
prerequisites, sponsor IDs and companion border data remain unchanged. The star
is a separate 96x96 antialiased geometric PNG. Built-in image_gen prompts and
paths: reports/v281_art_provenance.json. No generated music or audio was added.

Mandate: Great Wall, Landmarks and Imperial Works are at the bottom of the left
column. Tributary flag buttons include liberty desire as a percentage; values
below 50 are red, as requested. Reform buttons omit repeated costs; a line below
the score states that every reform costs 75 Mandate. Current effects are in the
score tooltip and the Emperor's national modifier list.

The Emperor's effects interpolate continuously with Mandate, through shared
native/mandate_effects.hpp. At 0: unrest +20, hired company and recruitment prices
+50%, no annual prestige bonus. At 100: unrest -5, no hiring/recruitment penalty,
yearly prestige +5. At 50: unrest +7.5, hiring/recruitment +25%, yearly prestige
+2.5. Other nations are unaffected. Shared prices apply to player and AI; yearly
prestige uses the existing once-per-year settlement receipt. Transfer of the
imperial title redirects the effects immediately. Unrest remains clamped at zero.

No geometry, province IDs, population, ownership or save-format change. Active
research atlas GPU dimensions are unchanged; the new badge adds 36 KiB raw RGBA
before mipmaps. Old unused research sources remain in Assets for provenance;
only the two new sheets are used by the current research screen. No graphics
budget was raised and no full-game speed improvement is claimed.
Validation: reports/VALIDATION_V281.txt; BASELINE_V281.json.

PROJECT SENGOKU v280 - Estate quests and unified Nation Management
24 December 2026 | Not-main / Japan branch only

The country selector combines North and South America under Americas. Character
trait names and icons receive hover input and explain talents, personalities and
agent training; numerical talent bonuses are already included in general skills.
Tooltips retain white text.

Nation Management and its nested tabs share the Finance gold/navy theme. All
seven sections, their subtabs and data remain accessible in the stable window.
Finance has fixed-width monthly gold amounts beside all five budget sliders,
with detailed tooltips. These are native ledger line items, refreshed after a
funding change commits. Development has no direct gold charge; taxation shows
revenue after national modifiers and estate diversion, excluding incoming
Shogunal tariffs. Other expenses remain in total upkeep; individual displayed
lines round to cents. Descriptive breakdowns are produced only for Finance queries.

Estates / Quests contains the existing Secret Objective plus active and recent
Estate requests. Call Diet opens a bounded, scrollable picker. Opening/cancelling
is free and does not reroll RNG. Acceptance pays 25 gold / 5 prestige, modified
by inflation/corruption, starts the 365-day Diet cooldown, and permits one active
quest per nation. Fresh native eligibility rejects obsolete or forged choices.
The old unconditional Diet loyalty/power/embellishment boost is removed.

Requests: grant a missing privilege (365 days); raise a named province's total
development by one (730 days); convert 20 percentage points of an owned province
(730 days); acquire legal ownership of a known neighbouring foreign province
(1,095 days). Occupation alone does not count as conquest. Active basic and
accepted foreign estates can issue requests. The requesting estate earns +15
loyalty on success plus the listed gold/prestige/ruler-legitimacy reward. Failure
loses 15 estate loyalty and 10 ruler legitimacy. Rewards/penalties settle once;
completion on the deadline succeeds, expiration is the next day. Keep the last
20 resolved requests per nation. Costs, times, rewards and penalties are editable
in data/content/world_systems.json under estate_quests.

Implementation: native/estate_quests.hpp and ui/estate_quests.gd. Native query:
estate_quests. Acceptance: estate_action, action=diet, quest=<current offer id>.
Secret Objectives retain their original event-system completion/reward handler;
the Quests page only displays that existing state. AI uses the shared acceptance
and privilege/conversion commands, preferring feasible domestic requests without
starting wars solely for quests. Daily checking visits active quests, not every
province; read-only quest queries preserve the visibility input cache. Estate
controls remain retained while day changes update statistics and quest content.

No map, province ID, population, asset-budget or save-format changes. Pre-quest
saves remain valid; quests and deadlines persist in an optional version-1 model
under the existing save format. Malformed quest saves are rejected explicitly.
Validation: reports/VALIDATION_V280.txt and BASELINE_V280.json.

PROJECT SENGOKU v279 - Cultural estates, capital emblems and regional paintings
24 December 2026 | Not-main / Japan branch only

Estate display names follow the player's current primary culture, with default
names for historically unsupported culture/estate pairs. Foreign cards retain
their culture heading. Estate IDs, privileges and simulation effects are intact.
The moddable names and historical references are in data/content/estate_names.json.

CapitalMarkers is a separate retained overlay above settlements. It registers
all active legal capitals, including mainland modules; occupation does not move
or remove a capital. Emblems follow current FOW, camera and the Capitals toggle.
Country captions now search all supported fitting candidates, recognize Joseon
through its capital's region pack, and retain territorial scale rather than a
fixed mainland screen-size cap. Ownership-driven layout caching remains intact.

Diplomatic actions require discovery of at least one currently owned province
of the target nation. Shared native checks cover player/AI treaties, declarations,
subject offers, foreign marriages and agent missions; unknown nations are omitted
from the diplomatic roster. A war declaration gives its participants charted
contact with opposing capitals, without revealing armies or live FOW.

New campaigns share the starting charts of Imperial Court and Mandate members
and reveal all eight Korean Regions to them. This is initial exploration, not
an ongoing sight-sharing pact. Existing campaigns keep their saved exploration;
load and daily updates do not replay the starting grant.

Artwork: three square 3x3 sheets contain 27 paintings (nine local military
traditions, early/middle/late), covering all 38 land Regions and 114 Region/era
combinations. Mixed Siberia & Steppe uses the army owner's culture for the
steppe/forest distinction. Exact Assets/ui/armies/<period>_<region>_army.png files
still override a shared painting. data/content/army_art.json controls the mapping.
Era bounds remain early before 1480, middle 1480-1560, late after 1560.

Province previews use Assets/ui/terrain/<terrain>-<vegetation>.png everywhere.
Four new square paintings complete all 17 combinations in the current campaign:
plains-jungle, plains-sparse, sea-zone-none and ocean-none. The frontier sheet
remains used by nation selection. All new paintings were made with the built-in
image_gen tool. Exact prompts and destinations: reports/v279_art_provenance.json.

No geography, IDs, demographics, save-format or graphics-budget changes.
Validation and limitations: reports/VALIDATION_V279.txt; BASELINE_V279.json.

PROJECT SENGOKU v278 - Starting knowledge, agents and Japanese clan reforms
23 December 2026 | Not-main / Japan branch only

Terra Incognita is enabled for new campaigns. The starting capital's Region
and its configured visibility links establish initial knowledge, alongside
normal owned/allied sight. Existing saves preserve their explored map; they
are not silently reset. Geography and province IDs are unchanged.

Diplomatic action captions are left aligned, the roster uses Nations, and
spy-network strength is displayed on the Build spy network / Recall button.
The nation selector has six continent tabs above recommended nations. Asia
is selected by default and contains all current recommendations; others await
future content. Existing flag selection and Other nations remain available.

Ryukyu and Philippines are formable through Decisions. Requirements: an
independent country with its capital in the corresponding Region and at least
75% of that Region's habitable land provinces; 100 base gold and 20 base
prestige. Formation updates the name/formed identity while preserving country,
province and character IDs. AI uses the same validated decisions.

Japanese clans is a tier-one reform, preselected for eligible starting nations.
Selection requires Japanese primary culture and a capital in a Japanese Region;
the reform is available in all four government families. Imperial Court
membership requires that reform, culture and capital location. The governing
entity button updates after relevant country changes. Existing deliberate
reform choices survive the one-time additive model initialization; eligible
older countries with no tier-one reform receive the default clan reform.

Agent menus now show selectable province, nation and exploration targets and
all public tasks from the registry, with native requirements, costs and recall.
Merchant assignment opens its task menu, which also links to trade routes.
Agent and claim-advisor dialogs are explicitly shown (previously created but
not displayed). Internal frontier-expedition reservation records remain valid
for legacy saves but are not advertised as public task buttons. Ordinary
colonization uses the existing settler/Adventurer population mechanism.

Reviewed the latest five local runtime logs: latest had no script errors;
two older logs contained a bounded-tooltip anchor/size warning. Removed the
conflicting explicit height assignment; container sizing remains bounded.
Includes v277's workforce-accounting fix for repeated calculation pauses.

Native/presentation version 278; map revision 273; save envelope unchanged.
Validation: 21 native checks, 46 actual GUI checks, 200 consecutive Three Guards
days and strict save/load. See reports/VALIDATION_V278.txt. No new geometry,
graphics-budget increase or GT510/performance claim. Earlier notes follow.

PROJECT SENGOKU v277 - Repeated calculation-pause fix
23 December 2026 | Not-main / Japan branch only

Fixed stale rural workforce vacancy records after monthly population growth
is diverted into national manpower. The census recorded shortages before the
manpower transfer, so a one-person discrepancy could make later economy
calculations throw Insufficient province workforce and pause the clock again.
The reserve transfer now updates the existing vacancy receipt using the live
building configuration, including construction reservations. Population,
manpower, buildings, costs, and strict workforce validation remain unchanged.
Normal event/diplomatic pauses remain intentional.

Native/presentation version 277; map setup remains 273. No save-format or
geography changes. Existing valid campaigns remain compatible; no new campaign
required. Restart the application to load the updated native library.
See reports/VALIDATION_V277.txt. Earlier release notes follow.

PROJECT SENGOKU v276 - Demand Maps peace term
23 December 2026 | Not-main / Japan branch only

Demand Maps is available in both peace-builder columns for 10 warscore.
The conceding party shares every explored land and water location, permanently
lifting Terra Incognita for the recipient. Existing recipient knowledge is
retained. Remembered ownership/control travels with the maps; live visibility,
hidden armies, unexplored territory and ongoing reconnaissance do not.
Charts are captured before territorial transfers, on the atomic staged treaty.
Both sides may exchange maps. Previews never reveal maps or mutate campaigns.
AI can include useful maps within the normal peace-acceptance budget.

Native/presentation version 276; map setup remains 273. Save envelope remains
world-conquest-godot-1. No new campaign needed; old offers without the term are
valid and default to no map exchange. Existing campaigns remain compatible.
See reports/VALIDATION_V276.txt. Earlier release notes follow.

PROJECT SENGOKU v275 - Ming tributaries and imperial identity
23 December 2026 | Not-main / Japan branch only

All Chinese regional tags (region_pack ming, excluding Ming itself) now start
as tributaries of the Ming Emperor, using the existing shared subject system.
They retain the existing tributary rules: defensive participation only, no
calls into offensive wars, 12.5% income tribute and +20 Liberty Desire.
This setup runs only when starting a campaign. Existing saved relationships
are preserved; start a new campaign to receive the new opening arrangement.

Mandate of Heaven now identifies the emperor's country with its short name
and flag, using the shared clickable flag button. Emperor's personal name,
dynasty, imperial seat, reforms and tributary information remain in place.

Native and presentation version 275. Map setup remains 273; no geometry,
province ID, demographic or save-format changes. Saves from v273/v274 remain
compatible. See reports/VALIDATION_V275.txt. Earlier release notes follow.

PROJECT SENGOKU v274 - Basic government decisions and Finance explanations
23 December 2026 | Not-main / Japan branch only

Only four government-change decisions remain: Monarchy, Republic, Theocracy
and Tribal Government. Their internal IDs and existing 100 gold / 20 prestige
base costs are retained; inflation/corruption pricing still applies. Existing
historical and saved government variants remain valid, with their reforms.
Each decision requires all three listed Values at tier 4 or higher:
  Monarchy: Traditionalism, Isolationism, Serfdom.
  Republic: Modernization, Individualism, Free subjects.
  Theocracy: Traditionalism, Communalism, Isolationism.
  Tribal Government: Traditionalism, Communalism, Free subjects.
Requirements appear in decision tooltips and are enforced by the existing
native decision validator. No alternate government decision path was added.

Every Finance slider now explains its cost/revenue components. Army funding
includes its upkeep multiplier and battle morale resistance. Cultural and
Diplomatic funding use owned province count / 250, before inflation.
Development currently has no direct treasury charge. Taxation explains revenue
and loyalty/unrest effects. Tooltips update while dragging, wrap to short lines,
and inherit white text. No budget formulas or refresh behavior were changed.

Presentation/content version 274; unchanged production native revision 273,
map revision 273 and world-conquest-godot-1 save format. Compatible with v273
campaigns; geography saves predating v273 remain subject to the existing guard.
Focused validation: 45 C++ checks, 44 headless Godot checks, 15 actual isolated
Finance GUI checks. See reports/VALIDATION_V274.txt. No map changes or new
renderer performance claims. Earlier release notes follow for reference.

PROJECT SENGOKU v273 - Coastal topology, subject treaties and Values
23 December 2026 | Not-main / Japan branch only

Restores coastal seas under the v264/v265 rules, with a 78-unit coastal band
(previously 65, +20%), nearest-shore island connectors, 152 locally named sea
zones, one Arctic zone and one outer Ocean. Water remains exploration-only for
land armies. Excludes uncharted land, inland cadastral seams and enclosed holes.
All 7,889 land provinces, their IDs, ownership and demographics are preserved;
154 water locations bring the total to 8,043. Population remains 80,970,640.
NEW CAMPAIGN REQUIRED: old geography saves are rejected, never silently migrated.
Native revision 273; map revision 273; save envelope world-conquest-godot-1.

One globally noded, packed edge table replaces regional border caches. Inland
national borders include cross-generation interfaces; coasts are excluded.
Agent purposes come from the task registry, with white tooltips.
Mandate uses the generated full background and Imperial Court viewport fit:
Emperor left, tributaries right, retained reforms/works/navigation. Each unique
Great Wall key province outside Emperor/subject control costs 0.05 Mandate/month;
occupation counts. Keys are editable in country_governance.json.

Bankruptcy clears loans/inflation and dismisses all hired forces (including
ronin), returning surviving companies to their pool; regular troops remain.
Stability -100, ruler legitimacy -40, owned provincial Authority -10. Existing
prestige/credit penalties and five-year recovery remain. Stability, legitimacy
and provincial Authority stop at zero.
Authority recovers monthly at 0.3125 points per eligible elapsed day (+25% versus
old daily rate), after coring and while controlled. Nearest controlled capital
or Courthouse limits maximum Authority exponentially. No backdated cap recovery.

Tributaries follow subject rules but join defensive wars only, cannot be called
into offensive wars and pay 12.5% income versus vassals' 10% (25% extra).
Liberty Desire is 0-100, using relative development/income/army and relations;
tributaries add 20 points. Diplomacy shows its breakdown. Peace now offers
tributary status for 90 warscore and selected subject release for 2 per development
(minimum 10, maximum 90). Shared transaction validation and AI planners use both.

Values has a four-quarter Renaissance painting and eight framed labels outside
the octagon. Editable signed effects per tier, opposite direction reverses both:
Modernization: income +2%, army upkeep +2%.
Communalism: manpower +3%, income -1%.
Isolationism: national Authority +1 point, income -2%.
Serfdom: army upkeep -2%, manpower -3%.
Existing exploration/colonization value bonuses remain. No direct value-change
buttons: laws/reforms still move the axes. All NPCs use these shared modifiers.

Focused evidence: reports/VALIDATION_V273.txt and reports/seaways_v273/.
Offline before/after geometry plots are labelled separately from actual GUI
captures. The fuller coastal geometry increases edge data; no graphics budget
was raised and no GT510 or comparable whole-game speed acceptance is claimed.

PROJECT SENGOKU v272 - before_v264 map restored
23 December 2026 | Not-main / Japan branch only

Geography restored from C:/Riski/backups/province_setup_before_v264:
7,889 land + 178 water locations = 8,067 total. Exact checkpoint province IDs,
ownership, links, geometry, population, markets, Areas/Regions and regional data
restored. The 80,970,640 population total is unchanged. Later merged geography
and the seaways pack are retired; current gameplay, UI, English transcription,
PNG assets and flags are retained. The original v268 relief shader is restored
byte-for-byte; v269-v271 noise experiments are removed from the live renderer.

NEW CAMPAIGN REQUIRED. Reduced-map saves are explicitly refused, not migrated.
Current save envelope and expansion model remain world-conquest-godot-1 / 1.
Native DLL revision remains 268; map and presentation revision are now 272.
The current government/settler/claim/coring/manpower/Mandate systems remain.
Harbor plans and the selector atlas were rebound to the restored province set.

Main menu shows v272 in white at bottom-right, responsive to window size.
Chinese-owner Political tints are stronger (natural opacity .38 -> .62);
other owners, other modes, country RGB identities and all mechanics unchanged.
4 focused data tests, 9 real native integration checks (32 days/save handling),
and 11 actual Windows/OpenGL GUI checks pass. No unrelated historical suite.
WARNING: restored location workload is +51.98% versus v271. A UI sample records
884 draw calls / 407,778,382 texture bytes in a revealed Ming view. This is a
functional sample, not a comparable speed benchmark or GT510 acceptance.
See reports/VALIDATION_V272.txt and reports/map_restore_v272/ for images.

PROJECT SENGOKU v271 - Continuous full-view Siberian surface variation
23 December 2026 | Not-main / Japan branch only

Removed the v269/v270 small-patch experiments. Stronger broad shading variation
now covers the entire northern-frontier surface, including its steppe. The field
is smooth in world coordinates, shared by neighbouring meshes and stable on pan.
Surveyed road/settlement/river clearing masks protect their original surfaces.
Fine texture coordinates, actual road geometry, elevation, biome/snow masks,
mechanics and simulation data are unchanged. Existing v268 saves stay compatible.
Set siberian_macro_variation=0 in map/frontier_relief.gdshader to disable the test.
Native revision 268; map setup 265. No new campaign relative to v268.
Six focused actual-GPU pixel/resource tests pass; before/after captures inspected.
Full-frame Siberian pixel changes 82.7-90.1%, excluding protected/unchanged samples.
Panning overlap is pixel-identical; neighbours have no visible seam. Roads pass.
PERFORMANCE WARNING: isolated Vitim January median 2.1265 -> 3.7105 ms (+74.5%).
Unchanged control +15.8% shows noise; no speedup, whole-game or GT510 acceptance.
Texture memory/draw inventory unchanged; no graphics budget increased.
Evidence: reports/VALIDATION_V271.txt and reports/continuous_variation_v271/.

PROJECT SENGOKU v270 - Siberian broad-pattern variation test
23 December 2026 | Not-main / Japan branch only

Replaces v269 fine-texture shifts with sparse variation in the larger woodland
and ground-shading noise. Selected patches use different rotations/scales/offsets,
with feathered, warped edges. About 10% coverage; stable when panning or waiting.
Original fine-texture UVs restored. Elevation, biome boundaries, snow masks,
clearing assets, tree-density setting and all mechanics remain unchanged.
Set siberian_macro_variation=0 in map/frontier_relief.gdshader to disable the test.
Existing v268 saves remain compatible. Native revision 268; map setup 265.
Five focused pixel/resource tests pass; actual isolated GPU captures inspected.
Changed pixels 8.9-12.1%; visible colour differences exceed the earlier test.
See reports/VALIDATION_V270.txt and reports/macro_variation_v270/ for evidence.
Timings are noisy: unchanged southern control measured +58.5%; no performance
acceptance or speed improvement claimed. Graphics budgets were not increased.

PROJECT SENGOKU v269 - Small Siberian surface variation test
23 December 2026 | Not-main / Japan branch only

About 10% of stable 96-world-unit patches in Siberia's boreal belt shift their
forest/ground-detail texture samples. Edges fade; the same location stays stable.
No elevation, province data, biome/snow rules, tree-density setting or mechanics
changed. Setting siberian_surface_variation=0 restores previous surface sampling.
Existing v268 saves remain compatible; native revision 268 and map setup 265.
Four actual-GPU pixel/resource tests pass. Sampled Siberian pixels changed 9-13%;
southern and steppe controls remain identical. No extra textures/draw calls.
Worst measured median +11.2% (2.021 -> 2.248 ms); isolated noisy samples only,
not whole-game/GT510 acceptance. Details: reports/VALIDATION_V269.txt.
Before/after images: reports/surface_variation_v269/.

PROJECT SENGOKU v268 - Ports, government, settlement and manpower
22 December 2026 | Not-main / Japan branch only

NEW CAMPAIGN REQUIRED. Population reserves/settlement state use expansion model 1.
v267 and earlier saves are explicitly refused and remain unmodified on disk.
Province IDs, geometry, links and ownership data remain at map revision 265.

All 1204 physical coastal provinces receive a Harbor and an animated port plan:
976 plans retained, 228 added. Quay access stays local; no new long roads.
Government families/reforms and six form-changing decisions are available.
Historical/approximate assignments live in data/content/country_governance.json.
Colonization moves real settlers with Adventurers; it supports competition and
Harbor-based overseas access. Claims reserve an Adventurer for 90 days.
Coring: 730 base days, claim time discounts 10/25/50%, permanent claims also
reduce legitimacy cost by 33%. Authority growth waits until a core is complete.
Manpower: lowest law 1.5%, full initial reserve, Authority-weighted population,
growth diversion and gradual mobilization. Peasant refills are monthly on cores.
Three random unemployed advisors start each active court (six specialties).
Kamchatkan fishing reform and a seven-reform Mandate of Heaven are implemented.

Full rules and controlled before/after images: reports/EXPANSION_V268.md.
Validation: reports/VALIDATION_V268.txt. Baseline: BASELINE_V268.json.
Port-plan count exceeds v267 by 23.4%; no GT510/performance acceptance claimed.

PROJECT SENGOKU v267 - English display transcription
22 December 2026 | Not-main / Japan branch only

English UI and map labels now use ASCII letters: accents are removed and
non-Latin letters in the supported table are transcribed (Dai Viet, Ouchi).
Typography, stars and arrows remain. Hungarian retains authored spelling.
Presentation only: source names, IDs, action links, demographics and saves stay
unchanged. Label metrics refresh only when the language actually changes.
No new campaign required; province setup 265 and native revision 264 retained.

Focused validation: 2 Python tests, 12 text checks and 13 actual Windows/OpenGL
UI checks passed. All current non-ASCII content letters have transcriptions.
See reports/VALIDATION_V267.txt and BASELINE_V267.json.

PROJECT SENGOKU v266 - Single mine/port visuals and denser Siberian foliage
22 December 2026 | Not-main / Japan branch only

Port surveys: 1168 records -> 976 unique province visuals. Fixed 151 provinces
with duplicate records (192 redundant emissions; up to 5 records per province).
All 674 mine survey keys were already unique. Generic and Korean overflow plots
now also keep one visual Mine/Harbor per province at higher building levels.
A province can contain both. Building levels and economic effects are preserved.

Siberian boreal scenery gains 25% nominal crown density and woodland coverage
weight, respecting existing clearing, biome, rock, snow and tundra masks. Original
palette/seasons retained. Southern and steppe controls are pixel-identical.
No extra textures or draw calls. Isolated timings varied up to +25%; no whole-map
speedup or GT510 acceptance claimed and no graphics budget increased.

Existing v265 saves remain compatible; no new campaign required. Province setup
stays 265 (5308 locations). Native DLL/revision 264 and all campaign data unchanged.
Source copies: C:/Riski/backups/visuals_before_v266. No baseline branch changes.

Before/after images, audit and scopes: reports/BUILDINGS_AND_FOLIAGE_V266.md.
Validation: reports/VALIDATION_V266.txt. Baseline: BASELINE_V266.json.
11 actual Windows/OpenGL GUI assertions and 3 focused GPU pixel tests passed.
Only relevant checks run; no native rebuild or unrelated historical suite.

----- Previous release notes -----

PROJECT SENGOKU v265 - Coastal sea consolidation
22 December 2026 | Not-main / Japan branch only

Ordinary coastal sea zones: 1531 -> 153 (about 10% retained).
Arctic Sea geometry/ID/name unchanged. One outer ocean retained separately.
Total water locations 1533 -> 155; total locations 6686 -> 5308.
All 5153 land provinces, ownership, population and land geometry preserved.
Local English sea/strait names with coastal qualifiers replace numbered waters.
Coasts, island connectors, exploration continuity and all 75 sailing routes kept.
Marine naming guides: data/content/sea_localization.json.

NEW CAMPAIGN REQUIRED. Pre-merge saves are explicitly refused; no silent
migration. Save container and user storage identity unchanged. Snapshot:
C:/Riski/backups/province_setup_before_v265. Native DLL unchanged (revision 264);
project and province-setup version 265. Office Universalis was not modified.

Before/after images, names and measurements: reports/SEAZONES_V265.md.
Validation: reports/VALIDATION_V265.txt. Baseline: BASELINE_V265.json.
Current sea list: reports/seazones_v265/sea_locations.csv.
5 focused data tests, 3 actual GUI checks per setup and 5 native campaign checks
passed. No unrelated old suite. Sampled frame cost essentially unchanged; no
panning/turn-speed or GT510 improvement claimed. No graphics budgets increased.

----- Previous release notes -----

PROJECT SENGOKU v264 - Restored Values, army actions and regional seaways
22 December 2026 | Not-main / Japan branch only

Launch: ../Play_Project_Sengoku.cmd or Play_World_Conquest.cmd here.
The old OneDrive World_Conquest_Cloud checkout is not this maintained directory.

The rejected v262 Siberian recolouring is reverted. Original colours/seasons
remain; canopy detail is now varied without changing the palette. Inland tag
borders render across regional packs. Army sidebar actions are icons in a bounded
grid. Values labels, law/reform shifts and requirements are restored through the
native API. Exploration/colonization reserve Adventurers and run at 10% normal
speed without an enabling policy. Fog is on by default. SVG assets are now PNGs.

Province setup: China 5071 -> 2536; Korea 295 -> 221; Vietnam 350 -> 262;
Philippines 394 -> 355. Current map: 5153 land + 1533 water = 6686 locations.
All 80,970,640 inhabitants and each owner's total are preserved. Coastal seas,
island connectors and one Arctic zone replace the original Japan-only sea setup.
Water remains impassable to land armies. Standard JPN-###### survivor IDs remain.

NEW CAMPAIGN REQUIRED. Old province-set saves are explicitly refused; no silent
migration. Save container and user storage identity are unchanged. Input snapshot:
C:/Riski/backups/province_setup_before_v264. Current province list and ID mapping:
reports/regional_density_v264/current_provinces.csv / province_id_map.csv.

Details and before/after links: reports/JAPAN_BRANCH_V264.md.
Validation: reports/VALIDATION_V264.txt. Baseline: BASELINE_V264.json.
Reusable offline method: REGIONAL_REBUILD_PIPELINE.txt.
Actual Windows/OpenGL UI: 64 checks passed. Native behavior: 26. Campaign: 7.
Data: 8 unittest tests. Paired GPU pixels: 4. No unrelated historical suite run.
Isolated shader timings are mixed, including slower Lena summer; no speedup or
GT510 acceptance claimed. No graphics budgets raised. Office Universalis unchanged.
Rejected v262 evidence is retained outside the active repo in
C:/Riski/backups/rejected_v262; it does not describe this release.

----- Previous release notes -----

WORLD CONQUEST v261 - Frontier affiliations (2026-12-20)

Reviewed 2,005 new frontier districts and updated 1,103 with local cultural/religious
shares: north 447, Philippines 226, Vietnam 340, Taiwan 90. Existing local cultural
anchors stay dominant; nearby non-ferry land boundaries gain conservative
minority estimates. Religion profiles distinguish early Sulu Islam from later
Mindanao conversion, Vietnamese/Cham/Khmer and upland traditions, Taiwanese Utux
and ancestral practice, and steppe Tengrism with small Yuan-era Buddhist remnants.
All exact shares are design estimates, not a 1400 census.

Moddable rules: data/regions/frontier/demographics_1400.json.
Live data: data/scenarios/japan_1400/campaign_frontier.json.
The frontier compiler reapplies these rules; selector previews are rebaked.
No population, ownership, geometry, IDs, links, markets or older-region data
changed. Start a new chronicle for this starting setup; existing saves retain
their affiliations. Data-only release: native simulation DLL remains revision 260.
Sources, before/after figures and CSV: reports/FRONTIER_DEMOGRAPHICS_V261.md.
Focused evidence: reports/VALIDATION_V261.txt. No new GUI/performance claim.

----- Previous release notes -----

WORLD CONQUEST v260 - East Asia integration and court/services (2026-12-20)

Japan branch / Project Sengoku, based on GitHub Not-main commit 36df532.
The active East Asia chart contains 8,067 locations (7,889 land). The upstream
frontier expansion, assets, expeditions, storms and compatibility paths are kept.
Previous unfinished work was backed up before reconciling overlapping files.

- Imperial Court: Japan-capital monarchies, ruler-bound support, monthly sources,
  claimant, succession, deposition and decaying diplomatic repercussions.
- Restored Values, Cultures and foreign estates; laws use Values requirements
  and shifts. Sea zones can be selected. Nation tooltips fit viewport height.
- Army sidebar: asset icons, temporary Peasant service, Current units/Army details,
  expected texture filenames; General hire picker refreshes immediately.
- Hostile Actions: persistent spy networks, state-secret theft and assassination
  gates/consequences. Adventurer is localized to Ninja for Japanese capitals.
- Shared Ronin/Mercenary pools with territorial access; 15 mercenary companies,
  two supporting restoration promises. Company commanders remain locked.
- Starting advisors unemployed; employment costs gold; six specialties with
  diminishing same-type contributions of 100%, 50%, 33%.
- Japan population stays 11,197,000, redistributed in hundreds. Mainland China
  culture shares are estimates. China/Korea have 1,337 connected Areas of 2-5
  provinces under 25 former administrative Areas now used as Regions.

Start a new chronicle for the updated population/cultures/administrative setup.
Existing saves keep their saved demographics/Areas. Save format and Godot storage
identity remain unchanged. This pass does not alter province IDs, geometry, links,
ownership or the other worktree. No GitHub push has been made.

Details and comparison: reports/GITHUB_RECONCILIATION_V260.md.
Historical/data basis and before/after figures: reports/EAST_ASIA_V260.md.
Validation and performance limits: reports/VALIDATION_V260.txt.
The expanded chart exceeds earlier measured graphics data; old GT510/whole-game
performance acceptance must not be inferred. Upstream expeditions remain
player-only; AI registry classification does not claim an expedition planner.

----- Previous release notes -----

# Standing UI rules

- Tooltips always use white text on a dark background, including custom tooltip
  Labels/RichTextLabels and tooltips in parchment dialogs. Never inherit dark
  parchment Label colors into a tooltip. Test both supported themes.
- Left-drag selects own armies; Ctrl-drag adds. Right/middle drag pans.
- Retain the package location/launcher; active Japan release is v258 on `Not-main`.

- Preserve historical person provenance internally; do not show approximate-age markers or age uncertainty notes in the UI.
- Person death chances are hidden unless show_person_chances is enabled. Revealing
  information must not independently remove FoW/TI or grant army-order authority.

- Value prerequisites use the shared meets_values check in the native action and effect path.
- Personal unions are military subjects, with vassal access/sight/tribute/war rules.

- Government form changes belong in gated, one-time Decisions, never Technology
  or direct type-changer buttons. Council employs at most3 actual advisors.
- Agents are saved persons and task reservations; never use one twice. Death,
  cancellation and invalid targets release assignments. AI uses shared actions.
- Authority ownership receipts distinguish conquest from control changes; do not
  recompute current Authority to full target on inspection or same-day refresh.
- Infamy is a nonnegative flat value, not a percent and not capped at100.
- New actor population exceeds the earlier person workload; quote isolated
  timings honestly and flag that whole-turn/GT510 acceptance is not established.

- Actual province unrest cannot be negative; reducing modifiers may remain
  negative. Normalize old negative values on load; retain Neutral unrest0.
- Battle/diplomacy/peace share a single context. Close live battle views on
  resolution; successful peace closes diplomacy for that opponent. Preserve
  clock state when replacing/dismissing the paused peace builder.
- Sidebar art missing: display exact expected path. Army filenames use early
  before1480, middle1480..1560 inclusive, late1561+, then capital Region token.
- Impassable locations: Details only, no province interaction buttons.
- Crown has no private accounts. Accounts model2 refunds old Crown wealth once;
  never recreate Crown wealth/embellishment from diets, gifts or settlements.
- Loyalty colours: red below33, green above66, normal33..66 inclusive.
  Current loyalty stays visible; equilibrium/monthly drift belong in tooltip.

## Japan branch policy and UI v252

- `Not-main` means Japan branch. Only Japan is playable. Future work focuses
  here. Keep World/North America on v251-regional-baseline; synchronize only
  applicable map graphics with before/after images and narrow native checks.
- Hide Values/Cultures in Nation Management. Native Japan culture status is
  fixed for AI/player alike. Keep other save content intact.
- Nation Management has one viewport-bounded size; do not resize/recenter for tabs.
- Province artwork/environment icons remain visible on Buildings. Use typed
  availability categories; preserve built/queued levels and white tooltips.
- Road builder belongs in Buildings. Never offer road removal; keep the old
  click popup entry commented for possible future reuse.
- Battle simulator is standalone and uses native combat in a disposable world.

## Japan UI v253

- Hide foreign-estate cards/acceptance and sidebar cultures, preserve save data.
- Estate stats form one icon/value row; Crown has Power/Loyalty only.
- Country: Household facts/actions, Court, Dynasties, Council directly under
  Country. Advisor appointments/effects share Council; no Overview references.
- Road upgrade is one State building tile; current-grade icon, current/next
  tooltip, resource-shortage tint, no removal, native authority unchanged.
- Retain province art/environment icons on Recruitment as well as Buildings.
- Environment SVG sources192px, display30px; editable per category/value.

## Shared UI and character fields v254

- Explicit user request applies this release's common presentation/legitimacy
  changes to Japan, World and North America. Preserve each branch's gameplay
  and map-choice policy; keep Japan-only UI/features out of the multi-map branch.
- Sidebar close controls belong on frame corners. Fixed infobar cells must not
  resize with values. Show the ruling realm's short name beside its flag.
- Province/Area names: Sekuya, gentle curves, retained geometry/metrics. Country
  label position invalidates only on existing ownership/geography causes.
- Visible country IDs become short names through realm_text; never change
  metadata, save IDs, action payloads, BBCode link targets or editor input.
- Normal presentation uses historical chronicle terminology. Preserve storage
  identity/internal source provenance; hide missing-image filenames in normal UI.
- People: optional saved legitimacy0..100, default100 for old/new persons. No
  invented balance effects. Preserve nondefault values through save/load.
- Flag mipmaps must not change text filtering. On popup close repaint cached
  visible text once to handle font-atlas changes; retain widgets/layout.

## Japan service systems v255

- Maintain ronin logic separately in native/japan_ronin_court.hpp. Preserve origin
  and regiment provenance through hire,detachments,annexation and contract failure.
- Civilian levy is at most10% * ruler legitimacy%,rounded down to200-man regiments;
  deduct actual provincial population. Preserve surviving wounds/morale/IDs.
- Mutual -100 diplomatic ties on defeat/broken promise are one saved bilateral
  value; do not stack a daily penalty. Other opinion circumstances still apply.
- Hire price modifiers are additive:4%/negative opinion point +5%/Infamy. Promises
  need nonnegative opinion;12 calendar months from first held origin core.
- Imperial appointment requires support,prestige AND ownership of Kyoto,per the
  latest user answer. Occupation alone cannot satisfy it. AI uses shared rules.
- No new starting troops on old-save load. Opening dormant origins are a new-
  campaign data addition. Keep model versioning/validation and retained save IDs.
- Events:annual floor for ordinary choices,existing saved multi-stage chains,
  white full-effect tooltips,no extra consequence-only popup. Results in chronicle.
- Right-click character identity must use stable person IDs,not localized captions.
  Personal ambition is descriptive. Agents have names/no dynasty;Japan general
  appointments cost ruler legitimacy and select a non-ruling family.
- Modifier medallions project authoritative active stores; never reapply balance
  effects during UI refresh. Keep tooltip text white and panels viewport-bounded.

- Decisions on Japan:Form Japan at75% habitable land plus shogunate,one-time,
  stable clan ID. No Russia/government-form decisions. No Household actions
  inner tab; clan/quick-bar navigation targets direct Country tabs.

## Shared characters/language v256 - 2026-12-17

- Explicit user expansion:port non-Japanese-specific mechanics/presentation to
  World and North America on v251-regional-baseline; Not-main stays Japan-only.
  Preserve the baseline's regional engines and cultural/Values/decision policies;
  do not replace its feature gates with Japan-only tests or merge entire branches.
- English is primary; language preference en/hu belongs to desktop preferences.
  Keep English source text for reversible translations; never translate IDs,
  metadata, editor input, action URLs, filenames or map-mode command keys.
  hu.json covers interface phrases; uncatalogued authored narrative falls back to
  English. Preserve white tooltips and stable Nation Management dimensions.
- Names are personal names only. Preserve historical commentary internally;
  replace anonymous representatives with seeded, saved personal names once.
  Use whole-word placeholder matching so Gerard/Gerald do not count as an era.
- Card columns:Character / Retainers / Traits / Modifiers. Border and label the
  Modifiers panels at each actual entity scope. Traits have a separate projection.
  Do not use Japanese portraits for other regions without appropriate assets.
- Shared general appointments cost10 ruler legitimacy, no money/treasury gate.
  Keep actor IDs, families, wound/morale records and saved nondefault legitimacy.
- Keep ronins/imperial investiture/Japan formation isolated to the Japan branch.
  Shared baseline defeat ties are a single bilateral -100 value, not daily stacks.
- Focused evidence:reports/VALIDATION_V256.txt. No map/performance-budget change.

## Shared ambient overlays v257 - 2026-12-17

- User explicitly requested every mapmode, plus World and North America on the
  multi-map branch. Keep Not-main Japan-only; preserve regional gameplay gates.
- SeaPassage/whales/cart routes use local ambient.json on regional maps. Do not
  transplant Japanese blossoms or surveyed coordinates. Nature is beneath fog;
  live harbors/traffic still require current sight. Army intelligence is unchanged.
- Bake regional masks/routes offline with tools/prepare_ambient_scenery.py. Source
  hashes plus live scenario identity reject stale/custom geometry; no runtime bake.
- Water materials, river/province meshes and waypoint uploads survive mode switches.
  Land-pattern draw gating is independent of river children. Do not restore parent
  visibility gates that also hide animated children in analytical mapmodes.
- Godot JSON arrays hold float values: compare extents numerically, convert bird
  flock counts to int before looping/modulo. Keep white tooltips/storage identity.
- Focused native GL evidence and limits:reports/VALIDATION_V257.txt. Effects add
  draw calls; no GT510 or whole-campaign performance certification, no budget rise.

## Japan nation selector v258 - 2026-12-17

- User confirmed current Japan launcher; do not patch archived PreJapan copies.
- Full map hashes intentionally invalidate baked previews even for landless tags
  or cores. Rebuild the affected campaign's preview after any map.json edit; never
  bypass the digest check or hand-stamp a stale manifest. Do not rebake other maps
  unless requested. The Japan baker's colour ranking includes landless countries.
- Run tools/test_nation_picker_preview.py via unittest after map metadata edits;
  checks current ready assets, source hashes, image sizes, pick rows and owners.
- PreviewStatus is independent of the selected-country caption. It stays visible
  for missing/outdated images while the country list remains usable.
- Preserve existing palette colours when unchanged; no runtime atlas generation,
  Python dependency at launch, geometry/save/native changes for this fix.

## Personnel and command v259 - 2026-12-17

Japan branch only:
- Estate names: Ichimon (ruling house), Buke (warrior houses), Machishu (townspeople),
  Jisha (temples/shrines), Hyakusho (peasants). Internal estate/privilege IDs unchanged.
  These are functional equivalents for this model, not a formal caste code for 1400.
- Imperial Court moves from Country to the bottom bar, with one viewport-bounded
  reusable window. Existing support/prestige/Kyoto ownership requirements stay.
- Own hired ronin display origin flags on the army sidebar. Right-click a promise
  flag opens current origin-core targets; buttons inspect/centre those provinces.
  Public contract views reject other owners and paid contracts cannot expose a pledge.

Shared personnel and services:
- Visible army badges show 0-3 gold stars above their centre. Personal Military
  0 gives none; 1-2 gives 1; 3-4 gives 2; 5-6 gives 3. No commander/retired/dead gives 0.
  Foreign strength and commander identity remain hidden; unseen armies stay hidden.
- Replacing a commander imposes 45 days of unavailability on the dismissed leader.
  Assigned leaders cannot transfer around that gate. Merges clean assignments and
  apply the same dismissal rest. Ronin commanders are locked against manual changes;
  different ronin commanders cannot merge. Death replacement/cadet detachments remain.
- Reserve maximum = owned, controlled population x conscription fraction x current
  Authority. Default 2%; editable laws offer 1/2/5/10/20/25%. Reserve recovery takes
  two years at base rate, with saved fractional credit and integer-person delivery.
  Existing recruitment continues to spend manpower. This is a reserve eligibility
  model, not an additional daily population simulation or a new army force limit.
- Only Peasant infantry/militia receive replacements, on an owned, controlled core.
  Regional daily supply/replacement behavior is preserved. New regiments have an
  explicit marker; old basic regiments are recognized without rewriting their IDs.
- During war: call 200 peasants on an owned core, or impress one 100-person temporary
  regiment per occupied Area. Deduct rural residents; apply 1825-day local production
  -15%/Authority-15 and shared local levy/impressment cooldown. Area impressment also
  has an 1825-day cooldown. At peace survivors return home, casualties stay lost;
  shortages preserve buildings and their reservations. Penalties do not disappear
  on demobilization. Peace staging returns survivors before annexation cleanup.
- Ninja is the displayed Adventurer role; saved keys/person identity stay intact.
  New assassination/research-theft missions reserve tracked agents, have skill-based
  saved-RNG outcomes, hostile diplomatic consequences and yearly per-target cooldowns.
  An assassination ends if the targeted ruler changes. Research theft requires
  knowledge the target has and pays research points. Existing merchant/priest tasks
  remain. General personalities are descriptive; saved talents give +1 to one combat
  specialty, capped 6, applied once. Family-command replacements also gain details.
- Laws have continuing benefits/downside and cost prestige plus ruler legitimacy,
  without gold. Reforms pay configured annual grants instead of passive effects;
  five tiers unlock 1400/1450/1500/1550/1600. Receipts prevent reload/repeat gifts.
  Existing selected higher-tier reforms are retained; missing receipts start at the
  current year. Japan ignores/hides Values; regional Values/type gates stay active.
- Monthly AI uses shared validated commands. Mobilization reuses the ownership
  scope plus adjacent/army front provinces; temporary daily work tracks sources and
  returns, without adding a full-map pass when no service exists. Annual grants
  have a year guard. New commands are covered by the AI integration registry.
- 106 flat flags have vector masters, including 34 cleaned Japanese mon. Remove
  printed clan IDs, centre crests and improve contrast; preserve the original motifs.
  Detailed supplied heraldry and existing SVGs remain. These are stylized artwork,
  not newly authenticated historical heraldry. Original Assets/checksums are kept.
  Shared loading uses source-hash guards, mipmaps, bounded 256x171 vector uploads and
  a 32-entry cache. No runtime tracing. A Japanese raster flag gains about 0.03 MiB
  including mipmaps; wider existing raster/SVG sources keep their former behavior.

- Future tasks must preserve provenance/cooldown and once-only annual receipts.
- Keep new layers separable: manpower.hpp, mobilization.hpp, agent_operations.hpp.
- Preserve regional feature gates. No whole-branch merge or Legacy/ZIP uploads.
