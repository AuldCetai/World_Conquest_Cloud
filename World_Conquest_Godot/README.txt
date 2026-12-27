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

WORLD CONQUEST v259 - Personnel, Japanese estates and army command (2026-12-17)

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

Compatibility: world-conquest-godot-1 and user storage identity retained. Optional
fields are additive; existing reserves are clamped to the new population maximum.
No location/Area/Region IDs, ownership, demographics source files, links, geometry,
backgrounds or map caches changed. Current campaign data files remain byte-identical.
Validation and exact limits: reports/VALIDATION_V259.txt. Event proposals, not new
runtime events: reports/JAPAN_EVENT_IDEAS_V259.md (Japan branch).

WORLD CONQUEST v258 - Restore the Japan nation selector (2026-12-17)

Other nations now displays Japan's atlas again. The preview metadata was stale
after Nitta/Kusunoki and core additions, so the existing integrity guard rejected
it. Japan's baked atlas has been refreshed against current data; all image bytes
and existing country colours are unchanged. Strict source checks remain enabled.

If an atlas is missing/outdated later, a separate notice remains visible while
the country list still works; choosing a country no longer hides that warning.
Only the current Japan branch changed. The multi-map baseline and PreJapan archive
remain untouched. Focused evidence:reports/VALIDATION_V258.txt.

Water/clouds, gulls, whales, local road traffic, river water, developed fishing
harbors and workshop smoke no longer disappear when switching to analytical
mapmodes. Existing fog, sight, detail preference and zoom thresholds still apply;
no province or simulation data is rebuilt for animation. Land pattern textures
retain their analytical-mode restrictions so category colours remain readable.

World and North America receive their own coverage masks, coastal wildlife,
fishing anchors and road routes on the multi-map baseline. They use ordinary
farmland; Japanese blossom groves, waterworks and bespoke shore meshes remain
Japan-specific. Edited/custom charts reject placements baked for other geometry.
Not-main remains Japan-only. Existing saves and the v256 native library are kept.

Evidence, before/after images, measured scope and limitations:
reports/VALIDATION_V257.txt and reports/AMBIENT_OVERLAYS_V257.md.
Additional effects have a GPU cost; these probes do not certify GT510 performance.

English remains primary. Options / Display / Language offers English and Magyar;
Apply saves this desktop preference separately from campaigns. Existing controls,
tabs, trees and tooltips update without restarting; switching back restores their
English sources. The editable data/localization/hu.json catalogue translates the
interface and recognized phrases. Uncatalogued authored narrative remains English;
this is an interface translation pass, not a fully translated event/story archive.
Names, IDs, metadata, BBCode action URLs and asset paths remain independent of it.
The map-mode selector and battle-simulator choices submit stable English keys.

Character names omit parenthetical historical commentary; existing notes remain
available internally in name_notes/source fields. Unknown/collective rulers receive
saved personal names, with campaign-seeded name pools editable under people in
country_governance.json. Known individual historical names and regnal numbers,
person IDs, family links, skills and nondefault legitimacy are retained. The name
normalizer also handles older anonymous representatives once; repeat loading does
not reroll them. Dormant realms acquire a household when they become active.

Right-click cards have separate Character, Retainers, Traits and Modifiers columns.
Country/Household, Province/Details and character modifier icons have labelled,
bordered Modifiers panels. Traits are no longer duplicated as character modifiers.
Views project authoritative stores without applying effects during rendering.
Outside Japan, missing portrait art stays blank instead of reusing Japanese art.

The multi-map reference now also has shared person/card/modifier services, named
agents/courtiers, legitimacy-funded non-ruling-family general appointments (10 ruler
legitimacy, no gold), mutual -100 defeat ties in peace, and generic event effects in
tooltips with outcomes logged instead of a second result-only popup. Existing
research, population, local recruitment, road supply, maritime services, phased
combat, cultural acceptance, Values and regional decisions are preserved there.
Ronins, the Japanese imperial court and Form Japan remain Japan-branch content.
Ordinary generic national events already have a two-year interval, so their
cadence is retained. No Japanese event chains are injected into other settings.

Compatibility: save envelope world-conquest-godot-1 retained. Names/notes/trait
defaults are additive, not a geography migration. Existing saved people stay the
same actors. General appointment pricing changes apply only to future appointments.
All province/scenario data, geometry, IDs, ownership, demographics and caches are
unchanged. No full map layer is rebuilt for language changes. No graphics budget
or whole-turn/GT510 performance claim is made. Focused evidence:
reports/VALIDATION_V256.txt and reports/ui_v256/.

WORLD CONQUEST JAPAN v255 - Ronin and imperial service (2026-12-16)
Branch: Not-main. Multi-map baseline is unchanged.

Military / Ronins lists displaced companies and your hired companies. Defeated
peace parties receive mutual -100 diplomatic ties (other opinion circumstances
still apply). A fully annexed clan supplies floor(population * 10% * ruler
legitimacy% / 200) whole infantry regiments, plus surviving field/fort regiments.
The levy is deducted from the former provinces' actual residents. Surviving hired
ronin retain their own origin instead of becoming troops of the defeated employer.
Companies retain regiment IDs, wounds, morale, origin and a family commander.
Paid and promise contracts muster at the hirer's owned, controlled capital.

Base hire:10 gold per 200 men. Add +4% per negative opinion point (+400% at -100)
and +5% per Infamy to the base price; these modifiers add, rather than multiply.
No price discount for positive opinion. Promises require nonnegative opinion.
Holding an origin core starts a12-calendar-month restoration pledge; its calendar
anniversary clamps to the last day of a shorter month. Restore the pledged core
to the origin clan to fulfill it. Breach recalls surviving company regiments,
including detachments, to market with mutual -100 ties; it never heals/refills.
Family command survives detachments; incompatible family companies stay separate.
New campaigns include simulated Nitta600/Kusunoki400 bands and dormant origin
cores. These troop counts and cadet leaders are design values,not historical facts.

Country / Imperial Court shows the tracked Emperor and each landed clan's support.
Audience:25 base gold and5 prestige, once/3 months; support gain10+DIP-0.1*Infamy,
minimum2. Support fades0.5/month. Petition:60 support,10 above incumbent,25 prestige
available,cost20. At least12 months between appointments. Ownership of Kyoto is also required (temporary occupation is insufficient).
Configured via country_governance.json / ronin_court.require_kyoto=true. The opening
Ashikaga title is retained. Appointment governs shogunal bonuses/tariffs; military
occupation never transfers the office. Later imperial succession is simulated.
AI uses the same validated actions: paid companies with a treasury reserve,
promises only with an already negotiable occupied core, priority liberation in
AI peace,and imperial audiences/investiture when affordable/eligible.

Right-click people in Household,Court,Council,family cards,general/army details,
Ronins and Imperial Court for one character window. Family,consort,children,
traits and personal ambition are in one column; retainers in the other. Personal
ambitions are descriptive for now. Modifiers have replaceable medallion icons
on Province Details,Household,and character cards; views use actual existing
weather,Authority,religious,event,council and trait stores without reapplying them.
Agents have given names and no dynasty. New generals cost10 ruler legitimacy
in Japan,with a named member of a dynasty that rules no active clan. Non-Japan
rules remain in the shared code but are not changed on the multi-map branch.

Ordinary Japanese choices are separated by at least12 months; existing12 branched
five-stage chains remain supported and retain their saved due choices/contexts.
Choices show full effects and probabilities in white-text tooltips. Result-only
windows are removed; the chronicle keeps results. Historical/succession/diplomatic
notices remain distinct and can still occur between ordinary random choices.

Compatibility: optional ronin_court schema1 in the existing save envelope. Older
saves explicitly initialize an empty market,no free opening troops. New dormant
origins/cores require a new campaign; existing provinces,ownership,geometry,IDs,
terrain,links and caches are preserved. Person ambitions/retainer lists are
additive defaults; authored names and nondefault legitimacy remain intact.
Decisions:remove Russia/government-form decisions. Form Japan requires the
shogunate and75% of Japanese habitable land provinces (sea/impassable excluded).
Formation is one-time,changes the display name to Japan,preserves clan IDs and
all existing diplomatic/person references. AI uses the same requirement checks.
Remove the duplicate Household actions subtab; Court/Council/Dynasties remain
direct Country tabs,with clan/quick-bar links retargeted to them.
Validation and limitations:reports/VALIDATION_V255.txt.

WORLD CONQUEST v254 - Historical simulation UI (2026-12-16)
Branch: Not-main

Japan remains the only playable setting on Not-main. The same shared UI and
character changes are maintained on v251-regional-baseline for all three maps.

Province and army close controls are mounted on their sidebar frame corners.
The province owner-diplomacy row belongs inside Details, keeping the image/frame
at the top for owned and foreign locations. Existing diplomacy actions remain.
Infobar statistics/date have fixed, clipped cells independent of numeric text.
The ruling realm's short name appears beside its flag; full values are available
in hover text. Large treasury/manpower values cannot move the remaining controls.

Province/Area map labels use the bundled Sekuya font with gentle per-letter
curvature, interior containment and overlap checks. Geometry/glyph metrics are
built once per map and retained across camera/mode/day changes. Country label
ownership invalidation remains unchanged. Before/after images:reports/ui_v254/.

ui/realm_text.gd translates visible country IDs to short names and replaces
scenario/game/campaign terminology with historical-setting/chronicle wording.
Actions, save keys, IDs, OptionButton/Tree metadata, BBCode URL targets, paths and
editor inputs remain unchanged. Internal person provenance is retained; court
views omit technical source/fictional-character notes. Missing artwork keeps
its blank area instead of showing an asset filename. Tooltips remain white.
Chosen realm and starting ruler are shown beside the selected setup flag.

All tracked people have saved legitimacy (0..100), initially100. Existing saves
without the optional field initialize it to100 on load; explicit values persist
and invalid saved ranges/types are rejected. Household, Court and family/council
tooltips show it. It has no new succession, AI or economic effect in this release.
Newly born/hired/generated people use the same person factory/default.

Flags retain their existing original artwork/resolution and gain lossless cached
mipmaps, with a64-entry shared cache and selective UI/map filtering. This improves
small-scale presentation; it does not invent detail or replace historical designs.
Text uses normal filtering. Closing a popup refreshes cached visible text drawing
once to handle shared system-font atlas growth, preserving widgets and layout.

Native DLL rebuilt with static Windows x64 C++20/O2 (LLVM MinGW). User storage
identity, province IDs, all geography/scenario data and save envelope are retained.
See reports/VALIDATION_V254.txt. GT510/whole-turn acceptance was not established.

JAPAN BRANCH v253 - Estate icons and sidebar/Country layout (2026-12-14)
Continue on Not-main (Japan branch), using Play_World_Conquest.cmd.

Foreign estates and their acceptance controls are hidden; records remain saved.
Basic estates show Power/Loyalty/Embellishment/Wealth as one row of replaceable
icons with numeric values and descriptive tooltips. Crown retains Power/Loyalty
only. Loyalty colours and equilibrium/monthly-change tooltips are preserved.
Country directly contains Household, Court, Dynasties and Council. Household
shows the former Overview facts and a Household actions subtab with dynasty,
court/ports and national-modifier shortcuts. Advisor appointments and their
effects are together in Council. Nation Management retains its fixed size.

State buildings contain one Upgrade Road tile matching other building icons.
Its artwork shows the current Dirt/Stone/Post/Highway grade; tooltip compares
current/next effects, upkeep and cost. Native ordering/ownership/control/funds
checks remain authoritative. Insufficient funds tint the disabled tile red;
maximum-level roads remain inspectable and cannot be removed.
Recruitment retains the province image and four environment icons. Sidebar
Society hides Cultures while retaining Religion/Social status and their charts.
Environment icons are detailed192px SVG sources, displayed at the existing
30px size. Replace Assets/ui/location_icons/<category>/<value>.svg directly.
Estate and road artwork: Assets/ui/estate_stats/ and Assets/ui/roads/.
Offline reproducible vector generator: tools/generate_sidebar_icons.py.

Validation: reports/VALIDATION_V253.txt; native GUI screenshots:japan_v253/.
No map geometry/data/native DLL changes. Native revision remains252; UI253.

JAPAN BRANCH v252 - Japan-only UI, roads and battle simulator (2026-12-14)
Git `Not-main` is the Japan branch. Continue using Play_World_Conquest.cmd.
Only Japan appears in campaign setup and can be started/loaded for play.
World/North America remain available in the map editor; their multi-map build
is preserved on v251-regional-baseline. Applicable map graphics changes alone
are synchronized there; Japan UI/gameplay changes are not.

Nation Management hides Values and Cultures, uses a fixed1120x740 size bounded
by the current viewport, and preserves its position when changing pages.
Culture acceptance/primary-culture changes are also blocked by the native API.
Buildings retain the province image/environment icons. Invalid sites/locked
technologies hide build buttons; resource/workforce shortages tint disabled
buttons light red. Existing/queued levels stay inspectable/removable normally.
Road purchases are in Buildings, using the same icon style, native quotes and
sequential validation. Hover for cost/upkeep/movement/supply/trade effects.
Roads cannot be removed. The old road popup entry is commented out for reuse.
Roads mapmode: brown Dirt,cyan Stone,gold Post Road,violet Imperial Highway.
Provinces mapmode has stronger ownership colors; Political keeps its old tint.

Editor: urban/rural counters and population total; Elite/Nomad profile shares;
climate/starting-weather overrides (`Automatic` removes an override); road grade;
expanded mapmodes. Private configurations, validation and undo/redo remain.
Unchanged default population is not silently authored when editing other facts.

Separate combat laboratory: Run_Battle_Simulator.cmd. Uses the current native
Japan resolver (three days Fire/three days Shock), not a new combat system.
Choose troops/counts,strength,morale,fortitude,professionalism,tradition,funding,
general skills,terrain,vegetation,weather,defender/fort,seed and day cap.
All21 native troop types may be tested regardless of research. Max60 regiments
per side and180 days. Export JSON for rolls,casualties,formations and survivors.
It runs in another process and builds only disposable combat state.

Focused evidence:reports/VALIDATION_V252.txt and reports/japan_v252/.
No province geometry/IDs or save envelope changes; user storage identity retained.

Previous consolidated documentation follows.

GODOT PORT v250 - unrest floor, contextual windows and sidebar/estate refinements (2026-12-11)
Applied in place to the v241 Windows x64 package. Use the same launcher.

v250 changes
- Province unrest is never negative. Load floors old negative values at0 with
  a log receipt; ordinary daily/action floors remain, and reducing modifiers
  still work. Neutral provinces keep their existing zero-unrest exemption.
- Battle windows close when combat resolves or becomes unavailable. Battle,
  diplomacy and peace builders share one visible context: repeated selections
  reuse their window; opening another replaces the previous context. Peace
  completion closes diplomacy for that opponent, including white/AI peace.
  Peace negotiation pauses time and restores its previous state on dismissal.
- Missing province/army images show the exact expected relative PNG filename.
  Army naming: early_<capital_region>_army.png before1480;
  middle_<capital_region>_army.png from1480 through1560 inclusive;
  late_<capital_region>_army.png from1561. Lower-case, spaces/hyphens become
  underscores, case-insensitive lookup. Old century names are not a fallback.
- Impassable provinces show Details only, with all province interaction buttons
  hidden. Normal provinces restore their tabs and actions when selected again.
- Crown has no embellishment, private wealth, income diversion, private rebellion
  funding, audit or levy. Gifts and diets still affect its loyalty/power.
  Old Crown wealth returns to the country treasury once during a logged accounts
  model2 upgrade. Other estate accounts remain intact.
- Estate loyalty shows current value only: red below33%, green above66%, normal
  between33% and66% inclusive. Hover to see equilibrium and projected monthly
  change (15% of current gap). Tooltips stay white on dark backgrounds.

Focused evidence: reports/VALIDATION_V250.txt; baseline BASELINE_V250.json.
Same launcher/package and save envelope. No scenario geometry or budget changes.


Campaign map
- A marching army's counter shows the remaining game days. The bright centre
  of the route fills as the army completes its current leg. A tilde marks an
  estimate, and a pause symbol marks an interrupted march. Crossed swords mark
  the first expected encounter that the observer can see along the route.
- The Japan 1400 map shows the roofs, plots and footpaths of its farmsteads,
  towns and palatial compounds from directly overhead. The campaign seed varies
  the layout and orientation by province. They persist as the settlement grows
  and when a save is loaded. Each point of
  Agriculture, Commerce or Infrastructure increases the settlement's size.
  At combined development 3, 6 and 10 the settlement gains a new layout.
  Locations and Capitals can be toggled independently in the map options.
- In the Japan nation selector, Fit shows all 34 playable names. Click a name
  or its territory to select it. At 6× zoom, province borders and local names
  appear on the land.
- Japan's wooded areas and rice paddies follow the scenario's land cover.
  The continuous ground and sea relief uses Mapzen Terrain Tiles, including
  USGS SRTM and GMTED2010 elevations and NOAA ETOPO1 bathymetry. Tile hashes
  and credits are in data/scenarios/japan_1400/source_geography/japan_dem_source.json.
  The Tone, Mogami and Ishikari use Natural Earth river records. The other
  channels follow a drainage model based on elevation and terrain.
- Finished construction adds map objects beside settlements. Each of the 14
  building types has reserved plots. Levels 1, 4, 10 and 20 occupy successive
  plots, up to 56 objects per province. Removing levels releases those plots.
  The Locations option controls their visibility.
- Hover over any of the six upper-bar statistics to see the last closed month
  and the change so far this month. Older saves start recording at load time.

v249 controls and systems
- Both sidebars close with a circle-X at top right. Recruitment no longer lists
  armies. Army cards have borders, a destination and next-leg ETA. Routes have
  slightly curved single legs and rounded intermediate corners; entities remain
  at the starting province until arrival. Hidden routes/strengths stay protected.
- Authority mapmode: green80+, lime60+, yellow40+, orange20+, red below20.
  Details shows Unrest/Authority; the Authority tooltip includes the target and
  breakdown. Conquest/colonization starts at0, recovers0.25 points/day to its
  computed target, and occupation provides zero effective Authority. Distance
  loss from capital/Courthouse grows exponentially (configurable in governance).
- Country/Reforms has reform choices only. One-time government changes, agent
  capacity expansion and the first formation decision (Russia) are in Decisions,
  with requirements enforced natively for player and AI. Russia formation changes
  display identity and keeps the existing internal country ID/ownership links.
- Technology has three connected trees for the existing five technologies.
  Cross-tree requirements are listed in tooltips; prerequisites remain mandatory.
- Country/Council employs up to3 existing or newly hired advisor people. Fire or
  re-employ them there. Steward: +1% income per ADM+1; Negotiator: extra0.05 monthly
  Infamy decay per DIP+1; Quartermaster: -1% army upkeep per MIL+1. Traits persist.
  Busy advisors retain passive effects. Firing/death cancels their claim project.
- Fabricate Claim opens advisor selection. No advisor produces a Weak claim
  lasting365 days. DIP2..3 gives Standard/5years, DIP4..6 Strong/10years; DIP0..1
  remains Weak. Advisor duration = base days/(1+0.15*DIP), rounded up, minimum10.
- The new agent row shows available/max Adventurers, Merchants and Priests with
  editable pictograms. Select a province, then click a role to assign a task;
  Improve relations targets that province's owner. Initial capacity is1 each.
  Expand agent corps adds1 each once. Every agent is a saved court person with
  skills, role trait, age and mortality. Vacancies are automatically replaced.
  Tasks reserve agents, complete once, cancel on invalid targets/death, and can
  be manually cancelled without refund. Skill reduces task duration.
- Adventurers improve live claims, undermine enemy forts, or colonize adjacent
  explored Neutral land. Merchants improve market attraction, bilateral opinion
  or local supply. Priests convert20 population percentage points toward national
  faith, remove15 unrest or add1 Infrastructure. See actor rules for costs/times.
  Market attraction raises population-weighted market demand and incoming trade
  profitability; it does not change market membership or create currency/goods.
- Infamy is flat, has no100 cap, and retains monthly decay/diplomatic penalties.
  Environment badges are96px editable SVGs, displayed30px. Tooltips stay white.

Data/design: data/content/country_governance.json (actors, decisions),
data/content/world_systems.json (Authority); AUTHORITY_AND_ACTORS_V249.txt.
Validation: reports/VALIDATION_V249.txt; BASELINE_V249.json. Existing .wcport
saves receive a logged additive actor model; person IDs/progress stay intact.
No map/scenario geometry, budgets, campaign IDs or save envelope were changed.


Province and selected-army details use separate, equally sized sidebars.
The army panel lists only selected armies, their commanders and actions. Its
136px artwork frame uses Assets/ui/armies/<period>_<capital_region>_army.png,
for example early_western_europe_army.png. Period cutoffs are listed above.
Filename matching ignores case. Missing artwork displays its expected filename.

The original plain Terrain/Army strength/Ownership(polygons)/Infrastructure
selectors are removed. Former Terrain type is now Terrain; Vegetation is new.
Terrain, vegetation, monthly weather and climate each have replaceable per-type
SVG badges under Assets/ui/location_icons/<category>/. Society/Religions keeps
faith statistics and conversion, without the direct tolerance-policy buttons.
Person ages display as integers without approximation markers or age caveats.

Country/Reforms: Monarchy, Republic, Theocracy and Tribal families each have
three tiers, two choices per tier. Reforms use gold/prestige and a365-day per-tier
replacement cooldown. Some choices require minimum signed Values. Laws move the
saved Value position along its axis, offsetting the opposing pole; Values persist
when a law is replaced. Opposite to Free subjects is now labeled Serfdom. Existing
positions migrate without reset. Lost requirements suspend law/reform benefits;
reforms also need their preceding tiers active. Native actions enforce all gates.

Royal Marriage in diplomacy is available to adult, unconsorted rulers of active,
independent Christian monarchies at peace with one another. It costs5 base
prestige, requires nonnegative relations and uses a suitable dynastic courtier or
an explicitly simulated distant dynastic spouse. Heirless death can transfer a
Christian crown to a separate, living same-dynasty branch in another independent
Christian monarchy. Eligible senior partners rank by prestige+army strength.
Personal unions share one tracked ruler and otherwise use vassal tribute, access,
sight and war participation rules. No annexation or succession-war system added.
AI uses the same validated reforms and marriage actions; player consent is never
assumed for AI-proposed marriages. See GOVERNMENT_AND_SELECTION_V248.txt and
reports/VALIDATION_V248.txt. Same launcher, no ZIP.


Country contains Household, Values, Laws, Court, Dynasties, Reforms, Decisions and Council. Court tracks
rulers, heirs, consorts, generals, admirals and advisors by persistent person ID,
with current age, dynasty, family links and Administrative/Diplomatic/Military
skills (0..6). Double-click a court person, or select Open dynasty, for a separate
family window. Sourced initial households cover 38 people across 19 courts;
other scenario rulers retain provenance records. Skills and future births/deaths are simulated, not historical facts.

Developer Options: Reveal hidden information shows visible foreign army strengths
and observed battle/war statistics; it does not reveal the map or grant commands.
Show hidden monthly person death chances is independent. Monthly age-based death
rolls, succession, generated marriages and simplified birth rolls persist in saves.
New hires receive person records; AI replaces missing advisors. Admirals are
tracked without naval commands. Employed advisors now grant skill-based passive effects.
Existing general combat skills remain separate and keep their current effects.
See PERSONS_DYNASTIES_V247.txt and reports/VALIDATION_V247.txt for scope/evidence.


Standing UI rule: all tooltips have white text on a dark background, including
custom controls in parchment dialogs. Recorded in MEMORY.md. Left-drag selects
own visible armies, Ctrl-drag adds; right/middle drag pans. Click/Shift-right-click
behavior remains. The selection rectangle is drawn above map layers.

Battles resolve once per day. Morning / Noon / Dusk are randomly selected times
(30% / 40% / 30%) with unit attack modifiers, not three phases. The battle window
has editable time icons and tooltips listing modifiers. Saved formation slots,
reserves, morale, founding commanders, stratagems and existing history remain.
Old active battles continue with one resolution on the next unprocessed day.

Estate current loyalty starts at 50% in new games and moves 15% of the gap toward
its equilibrium each monthly settlement. The base equilibrium is 50%; privileges,
budgets and provisioning modify the target. Interactions/diets change current
loyalty temporarily. Cards show current -> equilibrium; old saves keep current
loyalty and initialize the new equilibrium base, rather than resetting progress.

Province Authority (0..100%) = fixed base + distance, corruption, occupation,
religious, local and dated temporary modifiers. It reduces actual production and
therefore Crown tax income. Capitals and owned/controlled Courthouses are sources.
A Courthouse requires 5 total development, 100 urban workers, costs 100 base gold,
takes 120 days and is limited to one level; it provides authority and +5 capacity.
Administrative Capacity = 50 + 0.5 * owned land development + 5 * Courthouses
plus authored national modifiers. Excess owned land grows corruption monthly.
Corruption (0..100%) appears on the infobar and increases Prestige/power costs,
not gold or manpower requirements. Inflation increases purchase/upkeep prices.

Finance now includes Administration and credit below the existing market/budget
sections (scroll downward). Loans provide 100 nominal gold for 365 days; maximum
five, base annual rate 15%, paid monthly from daily accrual. Early repayment also
pays unbilled interest. Credit earned at yearly reviews after timely repayments
lowers new-loan rates to a 5% floor; existing contracts keep their quoted rate.
Overdue loans get 30 days to repay before bankruptcy. Bankruptcy clears debt and
cash, costs stability/prestige/credit, increases inflation, and closes credit for
5 years with income -25% and power costs +25%. AI uses the same validated costs,
repays surplus debt, services maturities and handles insolvency; it prioritizes
Courthouses when over capacity or corrupt. Defaults are moddable under
world_systems.json/governance. Contract transfers/principal are nominal amounts.

Additive governance/finance model 1 and daily battle model 1 initialize explicitly
when loading earlier .wcport saves. Geography, IDs, campaigns and renderer budgets
are unchanged. Details: GOVERNANCE_FINANCE_V246.txt. Acceptance, measurements and
limits: reports/VALIDATION_V246.txt. New economy/battle balance needs campaign play. Final isolated native samples:
World 223.26 ms/day mean (max 495.00), Japan 22.19 (max 82.96). Compared with the
recorded v245 samples, Japan is higher; these are unpaired runs, not proof of a
general speedup. No GT510 or manual long-campaign acceptance is claimed.

Earlier retained release notes follow.

GODOT PORT v245 - setup, Country/Estates and formation combat (2026-12-10)
Applied in place to the v241 Windows x64 package. Use the same launcher.

Recommended nations are clickable flags, with 1400 situation tooltips and a reserved
unique-content panel. Supported historical notes/sources are recorded in
data/content/recommended_nations.json; other notes explicitly describe the
approximate authored scenario rather than inventing specific political facts.
The baked nation picker starts at 2x, focuses the selected capital, and supports
wheel zoom, dragging and +/-/Fit controls (1x..6x preview only). Game zoom remains
1x..16x. Existing preview texture sizes and source-hash guards are retained.

Sidebar Society has individual bordered Cultures, Religions and Social status
sections, each retaining its own 111px pie. National culture names and acceptance
statuses occupy separate columns; the six statuses have editable vector icons.

A promoted Primary culture inherits any of its accepted foreign estates as the
matching basic estates, preserving privileges, loyalty, power and wealth. The
former basic estates become old-culture foreign estates. At most four foreign
estate cards are accepted in total. Legacy excess is retained dormant, never
silently deleted. Suspend estate frees a slot while preserving its account and
privileges; acceptance can restore it later if culture status and space allow.
Nomadic restrictions and Crown-first ordering remain.

Country is restored under Nation Management, with Household, Values and Laws.
Ruler/heir/consort are stored in the campaign. Supported initial rulers are in
country_governance.json; unknown entries explicitly say Not recorded (TODO).
There is no invented family history or new succession simulation. Values use
an eight-pole, five-tier board with four opposing axes. Laws shift those axes and
modify actual income, army upkeep, manpower regeneration, religious tolerance or
Authority. One law/category; 50 gold and 5 prestige, 365-day category cooldown by
default. Values recompute from active laws, so switching cannot farm tier shifts.
AI uses the same law action and costs, and can suspend inactive foreign estates.

Combat now uses persistent regiment slots: front widths 2/5/2, artillery back row,
overflow reserves, nearest hostile targets, casualty-driven morale retreat,
reserve replacement, back-row promotion after front-unit destruction, conditional
25% current-morale flank shock and army routs. A routed army loses 10% of its own
entry strength (capped by survivors) and returns toward its capital. If it has no
remaining home, survivors disband. Homeland attrition rules remain. Only a side's
founding army general supplies command skills; reinforcements retain no extra
commander bonuses. Five initial counterable stratagems are randomly chosen before
Morning/Noon/Dusk. Leveling/abilities/favorites/general death effects remain TODO.
AI waits for at least 50% average morale before launching another offensive order.

Click the battle flag plaque on the map for the dedicated battle window. It shows
front/back sections, paged reserves/retreated boxes, unit tooltips, founding command
bonuses, stratagems and recent phase losses/rolls. Recently resolved plaques remain
through the following day, so one-day battles are discoverable. Flags/deployments
respect visibility; nonparticipants can see observed sides, with dispositions and
stats Unknown. Participants receive combat snapshots, not live off-field enemy
army data. The window updates on day changes without rebuilding its unit widgets.

Formation widths are fixed to 2/5/2 in this release; the rule-file width annotation
is not a dynamic technology-width mod hook. Other damage, morale and stratagem
parameters are in battle_rules.json. Detailed design: BATTLE_FORMATIONS_V245.txt.

Existing .wcport saves explicitly initialize country model 1/combat model 2. Legacy
active battles redeploy surviving regiments at their next contact; existing phase
history/war casualty totals remain. New slots, RNG, snapshots, Values, laws, family
fields and dormant estate records persist. Maps/province IDs/data are unchanged.

Validation: reports/VALIDATION_V245.txt. New mechanics add work; short native World
run averaged 254.65 ms/day (p95 455.76, max 591.46); the recorded v244 average
was 206.43 ms. These are unpaired samples, not a causal comparison. No graphics
budgets were increased and no
GT510, manual long-campaign or unchanged-turn-cost acceptance is claimed.

Earlier retained release notes follow.

GODOT PORT v244 world systems / AI update (2026-12-10)
Applied in place to the v241 Windows x64 package. Launch paths are unchanged.
The canonical Godot/Python checkouts and all campaign geometry/data are unchanged.

Date now sits beside speed; the empty top row is removed. Prestige (-100..100)
and Infamy (nonnegative flat value, without a100-point cap) appear in the HUD. Prestige is earned in-game, starts at10,
and is spent on specified diplomacy, diets, audits and religious policies.
Monthly prestige gain is0.5; infamy decays1/month. Claims, hostile declarations,
conquest and broken alliances generate infamy. It reduces diplomatic acceptance
and other countries' opinion of the target; conquest prestige rewards victories.
There is no payment/store mechanism.

Setup recommends playable nations. Other nations opens offline-baked Political,
Terrain, Religious and Trade maps; clicking land picks its nation. Only confirming
Play loads the actual renderer/campaign. Rebuild previews after scenario changes:
  python tools/prepare_campaign_previews.py
This offline authoring tool requires Python/Pillow; game runtime does not.
Preview source hashes are checked at runtime. Missing/stale previews give an
instruction instead of silently selecting against different geometry. All three
maintained scenarios include previews, each <=1280x720; the CPU picking image is
separate from the one visible GPU texture.

Estates now share two columns scrolling downward, including accepted foreign
estates. Crown remains first; nomadic restrictions remain. Flavor is a tooltip on
each caption. Non-Crown embellishment (0..100%, initially10) diverts a power-weighted share
of monthly income into saved estate wealth. Disloyal wealth finances extra rebel
regiments and is actually spent. Call diet and Gift/Audit/Levy show their costs,
changes and cooldowns. Privilege icons and selection remain. Income's Finance
value has a tooltip reporting estate diversion. Sidebar pies are111px, formerly130.

Climate is inferred from approximate latitude plus existing terrain/vegetation;
authored province latitude/climate overrides take precedence. Seasons reverse in
the southern hemisphere. Monthly average weather stays within climate categories;
small changes are much more likely than large changes, with a0.001 exceptional
furthest-category branch. Hot deserts cannot receive snow/frost. Weather affects
both endpoints' travel time, combat damage, field attrition, supply and production.
Simulation is still calculated for every province; no daily weather loop was added.
Owned-province attrition immunity remains. Province icons show actual weather and
season/effects in tooltips. These are coarse gameplay approximations, not a
historical climate reconstruction. Tune data/content/world_systems.json.

National faith preserves authored national_religion/primary_religion, otherwise
uses the owned population's majority. Religious unity is population-weighted.
Disunity/wrong-faith population adds unrest and reduces supply; unity scales base
Authority (initial100) to50..100. Heretic/Heathen tolerance starts at-5; each point
removes10% of baseline religious unrest, so+5 removes it. Religion-family rules are
moddable. Society/Religions offers law, national-idea, values and temporary-amnesty
policies. Event effects can add timed tolerance; expiry is processed on its exact
day. Authority is stored/displayed; no extra authority-spending system is invented.

AI uses the new estate/religious/economic/diplomatic choices alongside existing
war, combat, siege and peace planners. New strategic reviews are once per month
on stable tag-hashed days1..28, independently of unchanged income paydays. AI
proposals to the player require Accept/Decline. The future development requirement
is AI_MECHANICS_CONTRACT.txt; both native builds check ai_capabilities.json for
unclassified commands. Registry coverage is not evidence of optimal strategy.

Existing .wcport saves receive an explicit additive world-system-v1 upgrade,
logged at load. Existing population, provinces, ownership, economy settlements,
clock pacing and wars are preserved. New saves retain RNG, weather, cooldowns,
modifiers, estate wealth and planning receipts. Malformed new fields/version are
rejected. Python .wcgame import and Linux native builds remain unsupported.

See reports/VALIDATION_V244.txt for focused test scope and costs. New systems add
monthly CPU work; World day spikes remain. No graphics budgets were increased,
no whole-game speed improvement or GT510 acceptance is claimed.

Earlier retained release notes follow.

GODOT PORT v243 UI/gameplay update (2026-12-10)
This update applies in place to the v241 Windows x64 package. Its folder and
launcher paths are retained; the separate development-source copy was not edited.
Fullscreen/maximized windows expand to their display aspect ratio. The map uses
the entire central stage, including the space behind the right-hand overlay.
The selection sidebar sits above a bottom-right minimap and hides when selection
is cleared (Close selection, the configured deselect key, or an empty-map click).
Click or drag the minimap with the left mouse button to reposition the camera.
It preserves zoom/selection, masks unknown territory, and darkens fogged territory.
The minimap caches geometry and a <=384x192 political raster; panning moves only
its camera rectangle. Observed ownership/visibility changes refresh its colours.
The day-step button is removed from the HUD; Menu occupies its former position.
The manual step action remains available inside Menu. Province images have themed
borders; Society charts form a right-hand column beside their retained text rows.
Both launchers check source assets and imported artifacts before starting. Only
new/changed assets or missing imports trigger Godot's import pass. Filename
aliases such as mountains_forest.png and highlands-grasslands.png are supported;
combinations without artwork show the expected filename in the preview space.
Peace terms use simultaneous Demands/Concessions columns, with Max buttons for
gold and gold/month. Caps use actual treasury and positive monthly net income,
less existing payments, tribute and leader upkeep. The first monthly payment is
reserved from available treasury. Monthly payments use a fixed 24-month duration;
existing saved treaty durations remain supported. A successful Send Terms applies
the transaction and closes the window, restoring the prior clock state.
Neutral-owned provinces have no unrest/rebellion calculation. Daily processing,
secession and load cleanup clear stale neutral unrest/rebellion records without
removing neutral rebel armies operating in still-owned provinces.
See reports/VALIDATION_V243.txt for focused checks, timing costs and limitations.
Earlier fullscreen/minimap evidence remains in reports/VALIDATION_V242.txt.

Current development targets this Godot/C++ project. Python v235 remains the source
reference. Launch with Play_World_Conquest.cmd. Existing .wcport saves remain
supported; Python .wcgame import and Linux native builds are not implemented.
Zoom range is 1x to 16x. Country labels use the Python principal-axis/chord and
curved-glyph fitting method, ported to Godot without a Python runtime dependency.
Provinces mapmode shows fixed province names; Areas mode shows fixed Area names.
Their text, fit, position and spatial indexes are built once per map load, with
no reload or layout work on mode, camera, ownership or day changes. Areas begin
at 2x and Provinces at 4x, appearing later when needed to fit readable text.
Unknown territory stays unlabeled; screen text is capped at 24px. Country layouts change on observed ownership transfers, not camera,
control, fog or mapmode changes. The mapmode selector sits at the
left corner of the bottom status bar.
The setup Theme selector offers Navy/Gold and Parchment or Light Brown/Silver;
the campaign Menu also offers theme switching. Popups use styled visible borders.
War declaration previews include allies, sides, strength and stability cost.
Enemy-flag war banners open a vertical summary (left-click) or paused peace
builder (right-click). Your strength is known; foreign military details stay
unknown. Combat casualty counters cover recorded land-battle losses; older saves
without these counters show unknown totals rather than invented history.
Press the player flag to open Nation Management: Society, Finance, Military,
Technology (Economy, Military and Governance trees), Diplomacy and Estates tabs. These pages share one
window; Finance retains its established controls and Trade Routes editor.
Shift-right-click a province or a menu flag to open its owner's Diplomacy page.
Ordinary right-click remains movement; it does not open diplomacy.
Military, Society and Estates include rosters, charts, acceptance controls and
privilege icons. The province panel contains five retained, scrollable tabs:
Details (titles, army/project information), Buildings (infrastructure, built levels,
construction and the 4x5 build grid), Society (population, unrest, cultures and
religions), and Goods (market, trade good, Agriculture/Commerce, production,
upkeep, net and development focus controls), plus a Recruitment-only tab. Army selection belongs to the map/Details.
There is no separate Location Details header button; Logs opens from Menu.
Shared artwork and environmental
icons stay above the tabs; missing terrain-vegetation art shows the expected filename in its image space.
The campaign Menu includes Keybindings and Developer Options. Keyboard shortcuts
are editable/persistent with conflict checks and reset defaults; Shift-right-click
diplomacy and other mouse gestures remain fixed. AI difficulty is selectable in
setup. Developer options reveal the map without changing actual exploration,
force acceptance of valid player peace terms, and declare neighbour wars through
normal treaty/subject rules and costs. Campaign saves retain testing options;
new campaigns start with them off. These controls are for testing, not balance.
Details offers Select all local armies. Ctrl-click own markers to
adjust the group; right-click gives a group movement order. Stop Movement/the
configured shortcut stops the group before its movement lock. Group move/stop is
atomic: an invalid/locked member rejects the whole order. Army Commands can merge
the selected group when normal merge rules allow; detailed stats show its lead army.
Fort/battle/siege/contact markers obey visibility. Goods/market-centre icons are
restricted to their mapmodes. The existing domestic AI restoration remains active.
See CHANGELOG.txt and reports/VALIDATION_V239.txt for scope and validation evidence.
v241 scope and evidence: reports/VALIDATION_V241.txt and BASELINE_V241.json.
Pies have borders and no text inside them; numeric breakdowns remain outside.
Province Society has culture, religion and exclusive social-status pies. Tooltip
text is white in all themes. Elite status represents Nobility, Burghers, Clergy
and Crown households; it is capped at 1.5% of owned inhabited population. Neutral
inhabited population is 100% Nomads by gameplay rule, not a historical claim.
Owned Nomad shares are approximate setup values derived from local cultures and
terrain, documented in data/content/social_status_1400.json. Edit that file and
run tools/prepare_social_profiles.py to rebuild authored scenario profiles.
Total people and urban/rural settlement/workforce inputs are preserved; social
status is a separate exclusive classification, not extra people or extra labor.
Social shares/counts refresh with growth and legal ownership changes. The
Uninhabited culture placeholder has been removed from all maintained scenarios.
Existing .wcport saves receive a logged social-model-v1 upgrade, preserving their
population and saved policy. Missing profiles default to 1.5% Elite and zero
owned Nomads; current scenario profiles are never injected into old saves.
Start a new campaign to use all newly authored regional Nomad shares.
Performance caution: exact glyph fitting adds ownership-change/startup work.
The current World layout sample is slower than v240. Paired labels-on/off pans
show essentially equal frame medians; cross-release p95 samples are noisier and
some exceed v240. See the validation report; no GT510 acceptance is claimed.
Province geometry editing/rebuild tooling was excluded from this gameplay/UI pass.
Portable C++ build option: tools/build_native_portable.ps1 -Compiler <clang++.exe>
-RunRegression. The existing tools/build_native.cmd uses MSVC when installed.

WORLD CONQUEST v235 — GODOT ÉS C++ PORT

INDÍTÁS

Bontsd ki a World_Conquest_Windows_x64.zip csomagot, majd indítsd a
World Conquest.exe fájlt. A game mappa maradjon mellette. A játékhoz
szükséges motor és előkészített assetek a ZIP-ben vannak.

A Not-main ág klónozása után futtasd a git lfs pull parancsot a repó
gyökerében. Windows x64-en a Play_World_Conquest.cmd indítja a játékot
a csomagolt engine/Godot.exe (Godot 4.7.2) és bin/world_conquest.dll
segítségével. Másik Godot-példány a GODOT_EXE változóval adható meg.
Az első indítás előkészíti az asseteket, ami hosszabb ideig tarthat.

A kampányválasztóban válaszd a World 1400, a North America vagy a Japan 1400
pályát, majd az országot. Az eredeti határok, háttérképek, zászlók és jelölők
a csomag részei. Bal kattintás a kijelölés, jobb kattintás a mozgás,
Shift + jobb kattintás a diplomácia. A kijelölt sereg menetét a jelenlegi
tartományára jobbklikkelve vagy Shift+S-sel állíthatod le, a szakasz első felében.
Egérgörgővel lehet nagyítani. A kamerát WASD-vel, illetve jobb vagy középső
egérgombbal húzva lehet mozgatni.
Jobb felül négy idősebesség választható. A Space és a lejátszásgomb a
kiválasztott fokozaton vált a szünet és a futás között.
F1 nyitja a kampányparancsokat, F2 a térképnézeteket.

A Finance ablakban válassz saját piacközpontot, majd az Edit Trade Routes
gombot, vagy kattints duplán a piacközpont egyik útvonalára. Az Export %
mezők összege legfeljebb 100% lehet. Az Apply Manual Shares menti az
elosztást, a Use Automatic Routes visszakapcsolja az automatikus útvonalakat.

A kampányparancsok között elérhető a mentés, betöltés és a Map Editor. A szerkesztőben
új ország, tartományi adatok, demográfia, Area-tagság és Market-hozzárendelés
szerkeszthető. A később újranyitható konfiguráció a saját map.json fájlra és
az eredeti pálya geometriájára hivatkozik. A kampányhoz tartsd meg mindkettőt.

FUTTATÁS ÉS TESZT

A fejlesztéshez nyisd meg a project.godot fájlt a csomagolt Godot
szerkesztőjében. A tools/build_native.cmd újrafordítja az x64 DLL-t.
A fordításhoz Visual Studio vagy Build Tools kell a Desktop development
with C++ munkacsomaggal és Windows SDK-val. Újrafordítás előtt zárd be a
játékot és a szerkesztőt. Az integrált tesztek naplója reports/godot-smoke.log.

  Play_World_Conquest.cmd --test
  Play_World_Conquest.cmd --test world_1400
  Play_World_Conquest.cmd --test north_america

A játékosoknak szánt Windows x64 ZIP újracsomagolása a Godot-projekt
mappájából, a fent megadott C++ buildeszközökkel és egy friss DLL-lel.

  powershell -NoProfile -File tools\package_windows.ps1 -OutputPath ..\World_Conquest_Windows_x64.zip

Az előkészített pályaadatok a csomag részei. Újraimportáláshoz a teljes
v235 kiadási ZIP vagy a main ág külön, Git LFS-sel letöltött klónja
használható. A következő parancsokat a Godot-projekt mappájában futtasd,
az utolsó sorban a saját forrásod útvonalát add meg.

  py -3.12 -m venv .venv-import
  .venv-import\Scripts\python.exe -m pip install -r tools\requirements-import.txt
  .venv-import\Scripts\python.exe tools\import_scenarios.py "C:\Projects\World_Conquest_Cloud_main\world_conquest_v065" --bake-triangles

Ha a japán pályát az eredeti adatokból újraépíted, az alábbi parancsokkal
készítheted el a simított határokat, a parton is elférő települések helyét
és az országválasztó előnézeteit.
Az EREDETI_JAPAN helyére a simítás előtti v250-es japan_1400 mappa útvonala kerül.

  .venv-import\Scripts\python.exe tools\refine_japan_shared_boundaries.py --source-dir "EREDETI_JAPAN" --output-dir data\scenarios\japan_1400 --report reports\japan_refinement.json --write
  .venv-import\Scripts\python.exe tools\prepare_japan_settlement_sites.py
  .venv-import\Scripts\python.exe tools\prepare_japan_rivers.py
  .venv-import\Scripts\python.exe tools\generate_japan_ground.py
  .venv-import\Scripts\python.exe tools\prepare_japan_landscape.py
  .venv-import\Scripts\python.exe tools\prepare_building_districts.py
  .venv-import\Scripts\python.exe tools\generate_building_objects.py
  .venv-import\Scripts\python.exe tools\prepare_campaign_previews.py

A japán településgrafika újragenerálásához a játék mappájában futtasd:

  .venv-import\Scripts\python.exe tools\generate_japanese_settlements.py

A kampányokban a C++ szimuláció számolja a népességet, a
munkaerőt, az építkezést, a dukátos kereskedelmet, az időt, a hadsereget, a
toborzást, a foglalást, a békét és a felderítést. Az eredeti esemény- és
technológiaadatokat az új felület olvassa. A port mentése .wcport formátumú.

ELLENŐRZÖTT HATÁROK

A World 1400 és North America eredeti geometriája a v235 forrásából
került a portba. Mindkét fájl SHA-256 azonosítója egyezik a v235 Git LFS
hivatkozásában tárolt értékkel. A Godot a két nagy pályán az eredeti pontokból készített
bináris geometriát használja a betöltéshez.

A v235 teljes egyezéséhez még hátravan a Python-kampánymentések betöltése,
a határrajzoló és tartományosztó/egyesítő szerkesztő, valamint több eredeti
kezelőfelületi részlet és hosszú kampányszintű viselkedés összehasonlítása.
Az ellenőrzések köre és a mért eredmények a reports/ellenorzes.txt fájlban
olvashatók. A projekt Git ága a Not-main.
