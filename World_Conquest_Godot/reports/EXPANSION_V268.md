# Project Sengoku v268

Japan branch (`Not-main`) only. Start a **new campaign**: v267 and earlier saves are refused with an explicit explanation and are never rewritten. Province setup stays at 265; the campaign JSON SHA256, IDs, geography, ownership, demographics and links are unchanged. The public save envelope remains `world-conquest-godot-1`, with required `expansion_model_version: 1`.

## Ports and map evidence

All **1,204 physical coastal provinces** have one Harbor plan: **976 retained**, **228 added**, zero unplaced. New campaigns seed at least level 1 Harbor there. Upgrades remain levels of the same building/visual compound. Existing assets are retained.

Port eligibility uses the repaired land outline, not broad sea-zone links. This excludes internal polygon seams and inland holes. The offline baker indexes shoreline chunks and reuses valid plans. Run `tools/prepare_coastal_ports.py` with the renderer Python environment after a coastal geography rebuild. It does not allocate IDs, move borders or rewrite campaign ownership. New quays have only short local access inside their yards, not roads to province centroids.

The following are **controlled actual Godot overlay comparisons**, not full historical-release comparisons: only newly added animated plans are disabled/enabled, with the same campaign/camera. Water/boat animation can differ between frames. The new economic state is used in both images.

[Before new animated plans](v268_ui/ports_before.png) | [After](v268_ui/ports_after.png)

![Before](v268_ui/ports_before.png)
![After](v268_ui/ports_after.png)

The plan inventory rises 23.4%. This exceeds the previous port workload; no graphics budget was raised, no whole-game speedup claimed, and no GT510 acceptance inferred from Iris Xe checks. Geometry is retained and uploaded on changes. Local crop vertex counts and request timings are recorded in the validation logs and are not whole-map performance benchmarks.

## Government, advisors and fishing

Every non-neutral tag has an explicit supported government family. Dynastic kingdoms and warrior houses use Monarchy; decentralized clan/village groups use Tribal. These are mechanical approximations, not claims that each represented commandery was sovereign. Existing supported Republic and Theocracy families remain selectable through decisions and retain their distinct reform trees. No anachronistic republic/theocracy was invented solely to fill a category.

Assignment references: [Metropolitan Museum, Ming imperial rule](https://www.metmuseum.org/exhibitions/listings/2005/yongle-imperial-art), [Korea.net, Joseon royal records](https://www.korea.net/K-InfoHub/SubMainDetail/view?articleId=4018&headwordCd=50&headwordGroupCd=23&pageIndex=2), [DH-North, Itelmen society and fishing](https://www.dh-north.org/ethnie/itelmenen?lang=en). Tribal assignments elsewhere are explicitly approximate, based on the existing regional data. The editable tag mapping and notes are in `data/content/country_governance.json`.

Six government-form decisions are restored: Tribal Council, Feudal Monarchy, Council Republic, Theocracy, Merchant Republic and Military Dictatorship. They use the shared requirement/cost path and clear incompatible reforms. Government-family reforms, signed Values requirements, annual awards and 50-year tier unlocks are retained. Reform passive effects now apply consistently. AI does not adopt a republic just because it is at peace; it makes condition-based government choices.

Courts start with three random **unemployed** advisors drawn from six specialties: Steward, Quartermaster, Negotiator, Factor, Chancellor, Logistician. Their distinct income, trade, upkeep and infamy effects remain shared with the existing council system; repeated specialties give 100%, 50%, then 33% bonuses. Employment costs 25 gold before inflation.

Itelmen, Koryak and Chukchi tags can take the tier-one Tribal **Fishing mechanism** reform. A Details button on an explored neighbouring sea commissions one expedition per country for **5 gold**, with **90 days** travel/work. It returns 20-40 gold, 5 prestige, or 3 stability. The shared AI selects the fishing reform and commissions eligible expeditions. Normal typhoon/repair reports are preserved; the former compact controls are hidden.

## Settlement, claims and coring

Adventurers perform colonization. Rural settlers leave controlled owned provinces, preserving at least 100 rural residents at each source. Their numbers and cultural/religious contribution enter the destination; people are not generated. Different countries can contribute and higher colonizing power can overtake an earlier settlement. The leading country needs **twice the initial native population** in its own settlers (minimum threshold 100), then gains ownership, control and a core. Other settlers remain residents; all losing assignments release their agents when the target ceases to be neutral.

Access is by adjacent controlled land, or from a controlled Harbor to a physical coastal target within the former **500-map-unit overseas range** (editable `sea_range`). Cancel via Adventurer assignments. It is an ongoing assignment, not a fixed-duration instant annexation. Free Market adds 8%, Modernization 6%, and Free Subjects 4% colonizing power per tier, on top of existing law/idea/reform expansion speed. The baseline 90% slowdown without enabling effects remains.

Claims require one free Adventurer for **90 days**, with a sidebar progress bar. Reservation is shared with all other agent assignments. An optional employed advisor affects claim quality, not the fixed time. Claim tiers: weak (one year), standard (five years), permanent (no expiry). Own and neutral land cannot be claimed.

Coring costs **max(1, development / 2) ruler legitimacy**, not gold. Permanent claims reduce that cost by **33%**. Base time **730 days**; weak/standard/permanent claims reduce time by **10/25/50%**: 657 / 548 / 365 days, rounded upward. Occupation pauses progress; ownership change cancels it. Uncored provinces cannot recover Authority, and uncored elapsed days are not banked for a later instant jump.

Sea zones and neutral land show only Details, without coring/claim buttons. Historical title flags are retained. Conditional colonization/fishing actions remain in Details; impassable provinces keep their previous interaction restrictions.

## Population reserves

The lowest law, Voluntary Service, is enacted at start: **1.5%** of population, scaled by local Authority and applicable manpower bonuses. All active countries start with a full free reserve. Higher laws retain their configured production/upkeep penalties, and raising mobilization spends substantial stability and ruler legitimacy. The newly raised reserve difference fills over **180 days**. Lowering a law gives no reserve refund; reserves remain capped.

Positive monthly population growth contributes the same law share, Authority-weighted, to free manpower. Whole people are diverted out of population, with fractional carry. The new census supplies the new capacity; integer/cap limits leave untransferred people in population rather than losing them. Zero/negative growth does not generate recruits. The obsolete capacity/730 automatic refill is removed.

Requested replacements arrive **monthly**, consume free manpower (and the existing monetary delivery cost), and refill only surviving Peasant regiments on owned, controlled core land with supply. The sidebar reports a monthly rate; morale still recovers daily. Existing recruitment times, battle rules and temporary peasant service remain.

## Mandate of Heaven

The existing governing-institutions button opens the Chinese Emperor's Mandate window for Ming-region countries. It shows the current person and dynasty, a new Chinese-themed painting, Mandate and monthly breakdown, and **seven reforms in one column**. Only the Emperor buys the next reform, for **75 Mandate**; values are capped 0-100, starting at 50.

Monthly factors: ruler legitimacy 75+; high average provincial Authority; tributaries with at least 50 opinion; and tributaries gaining provinces. The current formulas and seven reform effects are editable in the governance rules. The last, **Unify the Middle Kingdom**, peacefully incorporates Chinese subject provinces and armies, grants imperial cores, removes their subject contracts, and reconciles capitals. IDs are retained. AI emperors use the same reform resolver.

![Mandate window](v268_ui/mandate.png)

## Asset provenance

`assets/backgrounds/mandate_of_heaven_v268.png` was generated using the **imagegen skill / built-in image_gen tool** and copied into the project. Original prompt:

> Use case: historical-scene. Asset type: background illustration for a Mandate of Heaven governing council window in an early Ming China historical strategy simulation, year 1400. Wide landscape 3:2 composition, restrained museum-quality Chinese ink and mineral pigment painting on warm aged silk. An empty imperial dragon throne with carved gold dragon motifs, distant palace courtyard, layered misty mountains and celestial clouds. No people required. Dark warm brown, antique silver and muted imperial gold palette. Low contrast quiet middle and right two thirds reserved for readable UI panels; finest detail along left edge and upper border. No text, numbers, UI, logos or modern objects. A tasteful period-inspired painted background, not a screenshot. Save as a bitmap asset.

Native modules: `settler_colonization.hpp`, `expansion_governance.hpp`, and existing country/actor/manpower modules. Validation evidence: [VALIDATION_V268.txt](VALIDATION_V268.txt).

Initial family counts in the maintained campaign: monarchy: 69, tribal: 35.
