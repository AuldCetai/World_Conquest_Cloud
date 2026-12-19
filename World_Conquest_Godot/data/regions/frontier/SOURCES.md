# East Asia 1400 · regional expansion

Use the launcher in the parent directory and start a fresh East Asia 1400 campaign. Existing saves use their original charts. There is no automatic annexation of the new lands into an existing save.

## Play

- Click the region controls in the country picker to visit Siberia and the steppe, the Philippines, Vietnam or Taiwan. The 44 playable networks share the campaign rules. Borders, court titles, troop counts, population and starting treasuries are scenario choices. The northern winter is intentionally exaggerated.
- The Markets map shows selected overland connections in gold. Both land directions and the 75 maritime passages are visual guides. Moving marks and ships do not measure shipment volume. Finance and the merchant panel show actual income and destination shares. The economic network has 31 markets, 18 new. Individual trade policies survive a save and reload.
- The 817 neutral frontier districts already have residents. Open Expeditions for nearby supply routes or select a province and open Details. A land route starts from an adjacent controlled district. A sea route requires a working harbor under your control within 500 map units of a surveyed destination port. The menu shows at most 12 suggested sites. Select any other eligible site on the map.
- You may maintain two expeditions at once. The price at launch and the monthly payments include inflation. Difficulty and supply route determine the initial cost, 5–12 monthly stages and 6–16 new rural residents per paid month. Loss of supply or funds pauses the expedition. Withdrawing leaves the new residents there and does not refund expenses. A completed compact transfers control with recovering authority. A core must be established separately. Ordinary population movement and cultural changes continue. These expeditions are player actions.
- Typhoons can form from May through November along ten western Pacific tracks. Follow an active storm from the bottom bar. The Weather setting controls the visual layer. Flooding follows the storm even if the layer is off. Each hit district uses its strongest damage, 10–36% less production, a supply loss of 60% of that percentage, and a travel-time increase of half that percentage. Normal movement rounding applies. A district recovers 38–64 days after its strongest hit. No permanent structure loss.
- Personal regional stories use twelve settings with six fictional choices of scenario per setting. Each story offers two responses. One always remains affordable. Seasonal eligibility, priority for unseen stories, a minimum 12-month interval and a 48-month story cooldown apply. Japanese factions retain their original event catalog. Global notices and objectives can still appear.
- Battle motion is shown for an involved player with a complete two-sided report. Replay reuses the reported exchange. It cannot change a roll or deal more damage. Multi-party and incomplete reports remain static.

## Geographic interpretation and credits

The original 6,062 locations and all earlier chart files keep their IDs. The new game adds 1,157 northern, 394 Philippine, 350 Vietnamese and 104 Taiwanese districts. The western steppe edge is a gameplay cut near the Altai. Territory, alliance groupings and seats are approximations. The design combines named anchors and procedurally divided catchments. Coastlines are eased at close range. The white northern terrain, trees, water and local landmarks are stylized. The broad outlines of unplayable land are masked.

Read the [north](north.md), [southern mainland and islands](south.md) and [Taiwan](taiwan.md) notes for regional references and uncertainties. The [illustration notes](ART.md) identify the source of each atlas. Flags and village silhouettes are original game designs.

- [Natural Earth](https://www.naturalearthdata.com/) supplied public-domain 1:10m Admin 0 countries, rivers, lake centerlines and lakes. Administrative outlines provide geographic clipping guides. See the [river dataset](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-rivers-lake-centerlines/). Taiwan's short waterways are schematic.
- Elevation is derived from [Terrain Tiles on AWS](https://registry.opendata.aws/terrain-tiles/), Terrarium format, Mapzen. [Terrain source credits and licenses](https://github.com/tilezen/joerd/blob/master/docs/attribution.md) include NASA SRTM, USGS, GMTED2010, and ArcticDEM from the Polar Geospatial Center. Modified for game relief, slopes and shading.

## Build and verification

All runtime data is supplied. Optional survey regeneration uses Python 3, Shapely 2.1, NumPy, SciPy, Pillow and the dependencies of the existing Ming and maritime builders. The cached high-resolution inputs are unnecessary for ordinary development. To replace the survey, supply countries.geojson, rivers.geojson, lakes.geojson and dem/Z-X-Y.png in a scratch directory and run tools/frontier_survey.py with that directory. Otherwise start with the checked-in WKBZ, relief maps and water data.

From the game root run the following in order when changing the districts.

```
python tools/frontier_campaign.py
python tools/frontier_bridges.py
python tools/frontier_life_sites.py
python tools/frontier_ecology.py
python tools/frontier_seaways.py
python tools/frontier_land_trade.py
python tools/prepare_campaign_previews.py --scenario japan_1400
python tools/frontier_borders_qa.py
python tools/frontier_seaways.py --check
python tools/frontier_bridges.py --check
```

The atlas source scripts in map are frontier_stampbook.gd, frontier_fort_art.gd and frontier_life_plates.gd. Run them with Godot --headless --script after changing their designs. Compile the native library with the existing Windows toolchain. The standalone C++ tests are regression_frontier, regression_frontier_settlement and regression_frontier_storms. Full-game tests use the matching .gd files under tools with -- --smoke and an optional --qa-output path.

The geometry audit writes a separate record for every vertex, including legacy reference charts. It compares region fingerprints, polygon coverage, shared edges, legacy seams, seat picks and render triangles. Deliberate coast adjustments are limited to local patches and a maximum total footprint change per chart. Old reference geometry is reported separately so this expansion cannot rewrite old saves.
