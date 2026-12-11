# Standing UI rules

- Tooltips always use white text on a dark background, including custom tooltip
  Labels/RichTextLabels and tooltips in parchment dialogs. Never inherit dark
  parchment Label colors into a tooltip. Test both supported themes.
- Left-drag selects own armies; Ctrl-drag adds. Right/middle drag pans.
- Retain the package location/launcher; active release is v250.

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
