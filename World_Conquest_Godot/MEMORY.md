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
  not newly authenticated historical heraldry. Original assets/checksums are kept.
  Shared loading uses source-hash guards, mipmaps, bounded 256x171 vector uploads and
  a 32-entry cache. No runtime tracing. A Japanese raster flag gains about 0.03 MiB
  including mipmaps; wider existing raster/SVG sources keep their former behavior.

- Future tasks must preserve provenance/cooldown and once-only annual receipts.
- Keep new layers separable: manpower.hpp, mobilization.hpp, agent_operations.hpp.
- Preserve regional feature gates. No whole-branch merge or Legacy/ZIP uploads.
