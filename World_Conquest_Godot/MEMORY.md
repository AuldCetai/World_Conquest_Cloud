# Standing UI rules

- Tooltips always use white text on a dark background, including custom tooltip
  Labels/RichTextLabels and tooltips in parchment dialogs. Never inherit dark
  parchment Label colors into a tooltip. Test both supported themes.
- Left-drag selects own armies; Ctrl-drag adds. Right/middle drag pans.
- Retain the package location/launcher; active release is v251.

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

## Regional upgrade v251

- World/North America share the applicable Japan engines through
  native/campaign_features.hpp; keep Japanese politics/events separately gated.
- Rebuild scenery with tools/prepare_regional_scenery.py and pinned import
  requirements. Do not edit province geometry to suit decorative assets.
- Use dry farmland outside Japan; do not copy rice terraces/waterworks.
- Retain config/name for existing user storage; use config/version for releases.
- Before/after image evidence: reports/regional_v251/. No GT510 acceptance yet.

## Japan-only development policy

Development scope (2026-12-14)
- Foreseeable development focuses only on the Japan campaign.
- Preserve v251-regional-baseline as the multi-map reference; update this
  baseline only when map changes require an update.
- World 1400 and North America remain at this baseline. Do not automatically
  extend future Japan gameplay/graphics systems to them; update their map data
  only for requested map changes. Shared-code fixes must preserve their behavior.

## Map graphics sync v252

- `Not-main` is the active Japan branch. This baseline receives applicable map
  graphics changes only; do not merge Japan-only UI/gameplay systems.
- Provinces mode now uses stronger ownership tint on World/North America, with
  retained mesh IDs and unchanged Political tint. See reports/VALIDATION_MAP_GRAPHICS_V252.txt.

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
