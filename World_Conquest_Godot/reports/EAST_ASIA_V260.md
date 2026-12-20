# East Asia v260: population, cultures and administration

This changes authored starting data, not province shapes, IDs, ownership, cores,
water geometry or travel links. Existing campaigns retain their saved population
and administrative records. Start a new chronicle for this setup.

## Population reconstruction

The former 20261219 opening census contained **11,197,000 residents** in Japan's
494 habitable provinces. This exact total is retained in all five bundled Japan
campaign variants. Each urban and rural amount is rounded to 100. Impassable
provinces remain outside that census. Neutral/elite/nomad social rules are retained
and existing native initialization regenerates the derived social counts.

| Region | Before | After |
|---|---:|---:|
| Hokkaido | 1,790,000 | 56,000 |
| Tohoku | 1,765,000 | 895,800 |
| Kanto | 1,176,000 | 1,455,600 |
| Chubu | 2,016,000 | 2,015,500 |
| Kansai | 1,198,000 | 2,799,200 |
| Chugoku | 1,157,000 | 1,343,600 |
| Shikoku | 616,000 | 839,800 |
| Kyushu and islands | 1,479,000 | 1,791,500 |

These are **model estimates, not a census of 1400**. Farris discusses the medieval
central/western agricultural lead and the later spread eastward in
[Japan's Medieval Population, chapters 3–4](https://religion-in-japan.univie.ac.at/k/img_auth.php/4/47/Farris_2006.pdf).
Saito and Takashima explain that reasonably firm national surveys begin in 1721
and that even 1600 totals are disputed; their later regional series therefore
cannot directly supply province counts for 1400.
[Research paper](https://risk.ier.hit-u.ac.jp/English/pdf/dp15-3_rcesr.pdf).
The [Library of Congress Ainu collection](https://www.loc.gov/collections/ainu-and-ezochi-rare-collection/about-this-collection/)
supports treating Hokkaido as a distinct Ainu settlement setting, rather than a
densely settled extension of mainland farming Japan.

The regional shares, lowland/upland multipliers and local urban fractions are
explicit estimates in `tools/update_east_asia_demography.py`. Kyoto receives an
urban allocation of 150,000 where its provincial total permits it. The Kamakura
seat and commercial towns receive separate urban weights. Neither these weights
nor the local urban fractions are presented as measured district statistics.
Fresh campaigns still receive the existing workforce-based building setup.
Existing saves never have their workforce or buildings redistributed.

## Mainland cultures

The previous Ming survey assigned Han 100% everywhere. It now distinguishes
regional Han identities and frontier populations, using province geography and
uplands as broad guides. Wu, Gan, Xiang, Yue, Min and Hakka are linguistic-cultural
proxies; their exact boundaries and percentages in 1400 are uncertain.
[Linguistic research](https://pmc.ncbi.nlm.nih.gov/articles/PMC1599877/).
The southwestern frontier also includes Yi, Bai, Dai, Miao, Bouyei, Zhuang and
other populations, rather than assuming uniform Han settlement. The historical
tusi setting is discussed in the
[University of Washington study of Guizhou](https://uw.manifoldapp.org/read/untitled-6d03afbd-20bb-41b4-95ab-9041ee897030/section/43a0991f-5718-449d-9345-4ec494a1f0b5).

Every district's percentages sum to 100. They are **approximate design values**,
not modern census percentages copied into 1400. Command primary cultures follow
their population-weighted dominant group. Korean and Japanese culture shares
are preserved by this update.

## Regions and Areas

The 17 Ming command-level Areas and eight Korean provincial Areas become Regions.
Their provinces are grouped into 1,337 connected Areas of **2–5 provinces**, each with
a stable administrative ID and a readable district name. The single old outlier
Okgu (`JPN-000856`) has only Chungcheong land neighbors; it is assigned to that
adjoining Region so its Area is connected. No travel connection was invented.
That is an administrative approximation necessitated by the existing mesh.

The before/after figures below are **offline data views using actual retained
polygons**, not screenshots or AI-generated artwork:

| Data | Before | After |
|---|---|---|
| Areas | [Before](east_asia_v260/areas_before.png) | [After](east_asia_v260/areas_after.png) |
| Cultures | [Before](east_asia_v260/cultures_before.png) | [After](east_asia_v260/cultures_after.png) |

## Updating the data later

After a regional campaign regeneration, run the demographic/administrative step
and then `tools/prepare_campaign_previews.py --scenario japan_1400`. The update
tool requires an external backup directory and leaves geometry alone. The fixed
v260 total is deliberate; change that policy explicitly before a future census
revision. Focused validation: `python -m unittest discover -s tools -p test_east_asia_v260.py -v`.

The active chart is now `campaign_frontier.json` (8,067 locations) from upstream
`36df532`; the same update is applied to its Japanese/Ming/Korean records. The
new frontier provinces, demographics, roads, geometry and ownership are preserved.
