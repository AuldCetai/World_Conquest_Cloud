# Japan campaign regions

## Korea

Start `Play_World_Conquest.cmd` and choose **Begin Chronicle → Other Nations → Korea**. Select the peninsula, then **Play as Joseon**. In the terrain viewer, **8** visits Hanyang, **7** visits Ryukyu and **6** fits the chart. The viewer also accepts `Play_Japan_Atlas.cmd -- --korea`.

The Joseon crown starts at Kaesong in 1400. The peninsula, Jeju and its outlying islands add 295 playable districts, IDs 697–991. The Yalu and Tumen mark the northern limit of play. The regional design uses game-scale approximations for district boundaries, dates, religious shares and population. See the [historical notes](data/regions/korea/SOURCES.md) and [DEM, rivers and terrain credits](data/regions/korea/terrain_sources.md).

The campaign, nation picker and minimap show uncharted land in black. This includes China and the land beyond the northern frontier. Turning off fog of war still leaves those shores intact. They have no province IDs and cannot be selected as sea zones. The open water between them and the peninsula remains visible.

Kaesong and Dongnae are the two regional markets. Overland trade uses the length of the actual road in each district. The route to Hakata adds the two quays and separates maritime mileage. The eight surveyed crossings include the connection between the two Tsushima districts. Trade, military supply and construction use the same campaign rules as Japan. Joseon has its own Yi household and pays no shogunal levy. The existing Japan campaign still supplies the units, technology tree and event pool.

Korea has 743 shared land borders. The 393 roads in `highways.json` cover 49.33% of the former road length. Each of the 350 other neighboring pairs connects through a single intermediate county by land. This is a property of the map. War and access restrictions can still block a route. Ordinary borders govern visibility and diplomacy. The simulation uses `travel_neighbors` for marches and supply, including the eight ferry crossings. Old Korean saves adopt the new network on load. A march already under way keeps its arrival day.

The map includes 63 bridge spans, 107 harbor sites, 196 quarry sites and 295 fort sites. The Han and seven other inland rivers have 42 surveyed dam sites with 498 possible irrigated plots. The 4,858 smaller field decorations are part of the landscape. The cart shader runs only at close zoom and uses the same visibility rules as the two counties on each route.

The eight historic centers retain their landmarks. The remaining 287 towns use ten plans, each with four development stages. Markets, temples, relay stations, garden pavilions, workshops and other landmarks follow local geography and avoid repeating across a shared border. The main gate faces an approach road. Each county also has one of twelve working districts with a fixed layout of streets and lots. New construction fills reserved plots, keeping existing homes in place.

Each of the 107 harbor sites has three fishing routes. Boats appear at harbor levels 1, 3 and 9 when both the port and its sea area are visible. A boat from a narrow inlet may work just offshore in the nearest open water.

### Merchant shipping and Korean scenery

In the landscape viewer, press **9** repeatedly to visit the Korea Strait, Tsushima, the Hwasun caravans, Kaesong, Okinawa and the outer passages. **Tab** switches between classic and detailed scenery. The normal game shows the same ships. Select **Markets** or **Trade goods** for gold-edged lanes. The ordinary map uses a softer band of water.

The 31 sea passages run in both directions. Each local terminal requires a visible, operating harbor. Outbound ships disappear into the uncharted approaches to China and the western horizon. Traffic disappears in unseen waters. An east-northeasterly prevailing wind, coastal direction changes and short gusts affect speed and sail trim. Fishing craft retain their own routes. These ships illustrate regional shipping and do not consume merchants or change income, military movement or save data. They travel between offshore anchorages.

The four overhead ship designs are period-inspired miniatures. The [Joseon transport vessel Mado No. 4](https://www.korea.net/NewsFocus/Culture/view?articleId=129544) and [Okinawa's account of Ryukyuan maritime exchanges](https://www.pref.okinawa.jp/_res/projects/default_project/_page_/001/009/665/web_rekidaihoan_english_1.pdf) informed the cargo and connections. The rigging, colours, route locations and traffic volumes are artistic choices.

Korean roads carry pack animals, ox carts and porters with carrying frames. Their loads vary by origin. At close zoom 60 blocks of additional vegetation stream in, including ginkgo, pine, azalea and reeds. The foliage combines spring blossoms and autumn yellows for contrast.

New games read `campaign.json`. The loader chooses `campaign_ryukyu.json` for saves containing only the Ryukyu module, even when they recorded the previous `campaign.json` path. Original Japan saves still use `map.json`. All three charts retain their original province IDs. Start a new game to explore Korea.

### Rebuild or check Korea

The bundled source data works offline. Run these steps from the game directory using the dependencies below. Keep the 696-location chart intact when rebuilding Korea. Run the [terrain instructions](data/regions/korea/terrain_sources.md) first if changing elevation or rivers.

```powershell
python tools/korea_geography.py --check
python tools/korea_unknown_lands.py --check
python tools/korea_network.py
python tools/korea_architecture.py --check
python tools/korea_campaign.py
python tools/korea_terrain.py --check
python tools/korea_groves.py
python tools/merchant_seaways.py
python tools/merchant_fleet.py
python tools/merchant_fleet.py --check
python tools/prepare_campaign_previews.py --scenario japan_1400
engine\Godot.exe --path . --script res://tools/regression_korea.gd -- --smoke "--qa-output=$env:TEMP/korea-test"
engine\Godot.exe --path . --script res://tools/regression_merchant_seas.gd -- --smoke "--qa-output=$env:TEMP/merchant-test"
```

Omit `--check` from the geography or architecture step to regenerate the respective inputs. The game reads the compiled files directly. The full regional compiler below can also build the two modules in order.

Run `python tools/korea_network.py --solve` to evaluate the road selection, or `--rebuild` to regenerate the road list from the terrain before compiling the campaign. The solver limits relative detour length to six times the old segment and requires at most one intervening county. The campaign compiler preserves and validates the irrigation survey. Changing the available reservoirs affects existing saves, so retain `irrigation.json` for ordinary road and town changes.

After rebuilding either region or changing harbor sites, rerun the grove, sea passage and fleet builders in that order. The fleet file records both region hashes. The passage builder checks the hand-shaped curves against coastlines, unknown land, future quays and fishing loops. The fleet check repeats clearance checks on the actual two-way tracks used by the GPU, including the offset of each stream of ships. The grove and passage tools also support `--check` for offline verification.

## Ryukyu

Choose **Begin Chronicle → Other Nations → Ryukyu**. The button frames the island chain. Select a country on the chart, by its label or from the list. Chuzan starts in Urasoe with the Naha market. The original Japanese countries can also reach the islands via Nakanoshima.

To inspect the terrain without starting a campaign, launch `Play_Japan_Atlas.cmd` and press **7** for Okinawa. **P** toggles the political overlay. **6** fits the entire chart. The command `Play_Japan_Atlas.cmd -- --ryukyu` opens directly at Okinawa.

In the island viewer, press **R** repeatedly to visit Nakijin, Urasoe, Ozato, Katsuren, Kerama, Iriomote and Amami-Oshima. **Tab** switches between the detailed and classic views. The castles, footpaths, groves, reefs and wildlife are scenery only. They do not occupy construction slots or change movement.

## What ships

The launcher uses prepared files and the native Windows DLL. Python and the source tiles are only needed to rebuild the map. `data/regions/japan.json` lists the enabled modules in build order. The first is [Ryukyu](data/regions/ryukyu/region.json). Its [historical notes](data/regions/ryukyu/SOURCES.md) and [geography credits](data/regions/ryukyu/coast_sources.md) accompany the data.

- Ryukyu remains available on both the 696-location and 991-location charts.
- Original IDs, coordinates, terrain imagery, roads and the mainland geometry cache stay stable. The camera, picker and minimap use the enlarged `world_rect`. The Japanese projection uses x = (longitude − 128.5) × 3000 / 17.8 and y = (45.8 − latitude) × 2400 / 16.1.
- IDs 664–685 are land and 686–696 are water. Towns, roads, 22 harbor sites and 10 quarry sites are surveyed offline. Shoreline distance, height, lighting and vegetation share sparse tiles. Tree instances are uploaded in visible chunks. The fishing boats, gulls and whales use existing Japanese animation batches.
- Terrain and island area limit arable land. Agriculture development can add five farm slots. A quarry requires a surveyed site. Workers, costs and other building requirements still apply.
- The 17 ferry links are passable without a built harbor. Longer crossings slow marches and deliveries. Upgraded harbors at either end help, up to six percentage points per side. Road upgrades apply on land. The Naha market connects to Hakata and the existing onward trade network. Maritime mileage is estimated separately from the paved approaches. These links do not add an independent shipbuilding or naval combat system.

## Rebuild from the included inputs

Run in this directory with Python 3.12, NumPy, SciPy, Pillow, Shapely 2.1.2 and mapbox-earcut 2.1.0. The optional geography step is needed when changing the district definitions or the coastline extract.

```powershell
python tools/ryukyu_geography.py
python tools/prepare_region_campaign.py
python tools/ryukyu_scenery.py
python tools/ryukyu_gusuku.py
python tools/ryukyu_flora.py
python tools/prepare_campaign_previews.py --scenario japan_1400
```

Rebuild the DLL with `tools\build_native.cmd` after native changes. Keep the generated campaign, geometry, binary terrain, canopy and preview assets together. The game checks content hashes. Rebuilding the previews alone cannot update the simulation.

The island road generator shares the first stretch of closely spaced approaches and reuses it for marches. It writes the clipped surfaces and shoulders to `data/regions/ryukyu/roads.bin`. The rendering layer reads these into the two existing road meshes. Run `python tools/test_ryukyu_roads.py` after rebuilding the campaign and scenery. The in-game junction and quay checks are in `tools/regression_ryukyu_junctions.gd` and `tools/regression_ryukyu_quays.gd`.

Run the three scenery steps when Ryukyu is enabled. The layout builder reserves space for the coast, settlements, port approaches, roads and mines. Rebuild `scenery.json` after any change to these inputs or the canopy record order. The castle artwork uses the new gate orientations to place shadows. Ship `scenery.json`, `gusuku.png` and `flora.png` together in the region folder. Check the result with `engine\Godot.exe --path . --script res://tools/regression_ryukyu_scenery.gd -- --smoke --ryukyu`.

## Add another island group

1. Allocate a new identifier and unused IDs above the existing range. Preserve the order of released districts, seats and sea zones. Group the new inputs in `data/regions/<id>/`. Define realms, products, neighbors, starting harbors, a market gateway, bird paths and whale circuits. Use `coasts.json` for closed district outlines stored without the repeated last vertex. Shared edges need identical coordinates.
2. Assign a disjoint area and sea cells. The compiler subtracts the region's land from its own water mesh. If a new region occupies a previous module's ocean, first repartition that ocean. Use reciprocal ferry endpoints to attach to existing islands. Verify that every town has a dry approach and every ferry can clear the coast.
3. Supply the three build functions in `tools/<id>_ports.py`, `tools/<id>_roads.py` and `tools/<id>_terrain.py`. The Ryukyu builders show the contracts. Each group needs local survey inputs and its own landing geometry. Register the identifier in `japan.json` and rebuild. The renderer reads the resulting schema without region-specific branches.
4. Keep a versioned chart and its geometry before changing a released province set. New combinations require explicit save compatibility handling. Test old and new games and check that switching between them restores the correct campaign.

## Regression tests

```powershell
engine\Godot.exe --path . --script res://tools/regression_ryukyu.gd -- --smoke
engine\Godot.exe --headless --path . --script res://tools/regression_ryukyu_roads.gd -- --smoke
engine\Godot.exe --path . --script res://tools/regression_region_compatibility.gd -- --smoke "--qa-output=$env:TEMP/region-test"
engine\Godot.exe --path . --script res://tools/regression_japan_fog_toggle.gd -- --smoke
```

The compatibility test also accepts `--v258-save=<absolute file>` for an original v258 fixture. Build `tools/regression_ryukyu_ferries.cpp` as a standalone C++20 program with `native/vendor` on the include path. Run it from the project directory.

## East Asia 1400

The active Japan campaign now uses campaign_frontier.json with four additional survey sheets. See [regional design, geography credits and bake order](data/regions/frontier/SOURCES.md) for the new build steps, compatibility rules and focused tests. Earlier maps remain available to their own save files.
