# Frontier cultures and religions, v261

Reviewed all 2,005 districts added by GitHub commit `36df532`; revised 1,103.
This is a starting-data update. Geometry, ownership, population/social status,
markets, Areas, Regions, links and the earlier Japan/Korea/Ming records remain
unchanged. Existing saved campaigns retain their own affiliations; begin a new
chronicle to use these starting distributions.

| Region | Reviewed | Revised | Mixed cultures | Mixed religions |
|---|---:|---:|---:|---:|
| Northern frontier / Siberia and steppe | 1,157 | 447 | 114 | 441 |
| Philippines | 394 | 226 | 217 | 12 |
| Vietnam | 350 | 340 | 201 | 298 |
| Taiwan | 104 | 90 | 87 | 61 |

## Method and uncertainty

Existing geographically authored cultural anchors are retained. The dominant
culture stays at least 82%. At a cultural boundary, an estimated 18% minority is
shared between at most two neighboring cultures, weighted by distance. Candidates
must be on the same regional chart, directly adjacent, within 90 km and not linked
only by ferry. No minorities are inserted simply because a different owner is
nearby. Remote/single-culture districts can remain 100% of their local affiliation.

These are deliberately conservative **design estimates, not measured 1400 census
percentages**. The 18%, 90-km cutoff and religious shares are tunable modeling
choices. Modern ethnonyms and later regional sources are geographic proxies;
they do not prove fixed ethnic boundaries, modern identities or statehood in 1400.
Shared rituals and syncretism cannot literally be partitioned into mutually
exclusive percentages. The engine's affiliation model is an abstraction and its
religious-unity/unrest effects are not evidence of historical intolerance.

## Regional choices and sources

- **Northern frontier:** retain local Evenki, Sakha, Yukaghir, Jurchen, Ainu,
  Nivkh and other anchors and their local ritual traditions. Steppe religions
  remain predominantly Tengrism. Small Tibetan Buddhist shares represent Yuan-era
  connections; they do not backdate the later widespread conversion associated
  with 1578. [SOAS study of Mongolian Buddhism](https://soas-repository.worktribe.com/preview/411956/10672934.pdf).
  Uyghur/Moghul Muslim affiliations use the Sunni category with a small retained
  local-tradition component. Existing anchor sourcing remains in
  [north.md](../data/regions/frontier/north.md).
- **Philippines:** retain the dense local cultural anchors and Anito/Diwata
  traditions. Sulu/Tawi-Tawi have a mixed early Muslim presence; Simunul receives
  a stronger emphasis. The recognized 1380 arrival tradition supports an early
  presence, not a population percentage: [Philippine historical commemoration](https://elibrary.judiciary.gov.ph/thebookshelf/showdocs/6/96851),
  [NCCA mosque history](https://ncca.gov.ph/about-culture-and-arts/in-focus/a-look-at-philippine-mosques/).
  Samboangan's previously uniform Islam is reduced to a small maritime-contact
  estimate. Mainland Mindanao is not assigned later sultanate conversion levels:
  the [Indonesian National Archives study](https://sejarah-nusantara.anri.go.id/hartakarun/item/16/)
  dates the Kabungsuwan introduction around 1515. The 5% contact share is an
  explicitly uncertain modeling choice, not proof of a documented settlement.
- **Vietnam:** Viet districts combine Mahayana Buddhism, folk/ancestor practice
  and Confucian traditions. [Vietnam's official cultural overview](https://www.investvietnam.gov.vn/en/vietnam-fundamentals/culture.html)
  describes the coexistence of the Three Teachings under the Ly-Tran dynasties.
  Tai/Tay/Muong uplands retain stronger local spirit practice. Cham districts
  combine Hindu, local and Buddhist traditions; [the Metropolitan Museum](https://www.metmuseum.org/art/collection/search/38314)
  supplies the older Cham Hindu/maritime context. Khmer districts remain mainly
  Theravada. Highland communities retain distinct cultural anchors and spirit
  practice; [UNESCO's gong-culture account](https://ich.unesco.org/en/RL/space-of-gong-culture-00120)
  documents their diversity as later contextual evidence, not a 1400 census.
- **Taiwan:** preserve indigenous anchors, including neutral communities. Seediq
  and Truku use Utux traditions, with neighboring cultures only at local land
  boundaries. [Council of Indigenous Peoples, Seediq](https://www.cip.gov.tw/en/tribe/grid-list/2880927AC24CBF01D0636733C6861689/info.html?cumid=D0636733C6861689)
  describes Utux and later changes; [Paiwan profile](https://www.cip.gov.tw/en/tribe/grid-list/E8D1B17F6A81D678D0636733C6861689/info.html?cumid=D0636733C6861689)
  describes ancestral practice. These are cultural-context sources rather than
  literal 1400 location records. Penghu's existing Minnan maritime anchors remain;
  no Han colonization of mainland Taiwan is added. No later Christianity or
  Russian settlement is projected into the opening setup.

## Files and regeneration

- Live province data: `data/scenarios/japan_1400/campaign_frontier.json`.
- Moddable rules: `data/regions/frontier/demographics_1400.json`.
- `tools/frontier_demographics.py --backup <external-directory>` applies the rules
  without modifying geography. Application is deterministic and idempotent.
- `tools/frontier_campaign.py` now applies the rules before saving a rebuilt chart.
  Then regenerate selector previews with
  `tools/prepare_campaign_previews.py --scenario japan_1400`.
- Existing religion colors are retained; 36 missing affiliation colors are added
  with no exact duplicates. The religious selector preview is rebaked.

## Before and after

These are offline figures from actual retained polygons, not GUI verification.
Culture colors are weighted blends; religion colors show the largest affiliation.
The old broad Islam label uses the Sunni shade for a meaningful visual comparison.

| Region | Before/after image |
|---|---|
| North | [Comparison](frontier_demographics_v261/north_before_after.png) |
| Philippines | [Comparison](frontier_demographics_v261/philippines_before_after.png) |
| Vietnam | [Comparison](frontier_demographics_v261/vietnam_before_after.png) |
| Taiwan | [Comparison](frontier_demographics_v261/taiwan_before_after.png) |

[Per-province changes CSV](frontier_demographics_v261/changes.csv).
Validation: [VALIDATION_V261.txt](VALIDATION_V261.txt).
