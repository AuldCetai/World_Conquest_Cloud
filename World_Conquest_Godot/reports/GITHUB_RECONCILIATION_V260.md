# GitHub reconciliation and v260 continuation

Fetched and fast-forwarded `Not-main` from `8dca1fa` to `36df532` on 2026-12-20.
The incoming commit changes 245 files. It overlaps 19 files in the unfinished
local work. Original work is preserved in Git stash and external backup
`C:/Riski/GitHub_Update_Backups/20261220_before_36df532`.
No remote push, baseline-branch merge or storage-identity change was made.

## Incoming work retained

- Active campaign expands from 6,062 to 8,067 locations (7,889 land): north/steppe,
  Taiwan, Vietnam and Philippines, 44 additional playable countries.
- Frontier terrain, ecology, forts, shipping, trade and weather layers, regional
  flags/art, picker navigation, expeditions and cyclone damage.
- Frontier events/household names, fixed authored development, opening officers,
  regional court exclusions, battle animation and old-chart compatibility routes.
- All new map geometry, IDs, links, ownership, frontier population and assets remain.

## Previous request compared with incoming commit

| Requested change | GitHub status | Reconciled result |
|---|---|---|
| Dynamic recommended-nation tooltip | Partial: fixed width and frontier artwork; no height bound | Keep artwork; content-sized scroll container capped at 65% viewport |
| Remove territorial disclaimer | Missing | Removed from recommended-nation data |
| Court membership/support/deposition/succession | Missing; fixed regional exclusions | Capital-in-Japan monarchies; ruler-bound support, claimant and deposition |
| Windowed Court and governing-entity icon | Existing bottom-bar opener, incomplete requested presentation | Bounded window, icon beside mapmode; native membership takes precedence |
| Sea selection | Missing | Water-aware picker, existing visibility and land priority retained |
| Restore Values/cultures/foreign estates | Missing | Restored UI and native law Values gates/shifts |
| Japan population/China culture shares/China-Korea Areas | Missing | Applied to five chart variants, including new frontier chart |
| Missing-texture notices and army actions | Missing | Expected filenames, icon actions, Peasant service and current-units toggle |
| Immediate General picker refresh | Missing | Refresh after completed hire |
| Hostile Actions / spy networks | Missing; frontier used Scout label | Network task and covert gates; Adventurer generally, Ninja for Japan |
| Shared mercenary pool / regional tabs / Promise tooltip | Missing; frontier hid Ronins entirely | One saved pool, 15 mercenaries, two restoration contracts; territorial gates |
| Paid unemployed advisors / specialties / diminishing returns | Missing | New starts unemployed, six specialties; repeat weights 1, 1/2, 1/3 |

## Integration details

Regional exclusions now follow geography where the user explicitly requested it:
a Ming/frontier monarchy relocated to Japan can join the Court. Independent
mainland realms remain outside it. Monthly AI court and company reviews run
through those shared eligibility checks rather than excluding every frontier ID.

The new upstream expedition system remains explicitly player-only; registry
entries state this limitation. Classification is not a claim of autonomous AI
coverage. Newly added court, companies, advisors and intelligence actions have
AI planners using the same validation as the player.

Balance choices not numerically specified by the request: deposition costs
80 prestige and 40 ruler legitimacy, with a 12-month cooldown; offended former
sponsor/allies start at -100 directional opinion, decaying one point/month.
Favor/Ire event options last 24 months and contribute +/-0.25 monthly support.

## Compatibility and performance

Save format `world-conquest-godot-1` and Godot storage identity are retained.
Optional service fields initialize once. Existing advisor employment, population,
Areas and geometry remain saved; start a new chronicle for the new authored setup.
The 8,067-location expansion and its compatibility paths come from GitHub.

The rebaked selector is 5,120 x 3,318 (one RGBA texture is 67,952,640 bytes).
This exceeds the earlier 6,062-location chart's measured data. Prior graphics and
one-hour tick figures do not establish acceptance for this larger campaign.
See `VALIDATION_V260.txt` for current evidence and limits.
