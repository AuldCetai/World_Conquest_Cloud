# Ming China in East Asia 1400

## Historical scope

The playable area approximates the administered Ming heartland and frontier commands around 1400. Distant tributaries and later conquests lie outside the survey. The [frontier map for 1402–1449](https://geography.wisc.edu/cartography/projects/G370/2019SP/Spring2019_WangJunru.pdf#page=1) provides a later comparison. The exact lines, district boundaries and road alignments are game reconstructions.

Zhu Yunwen, the Jianwen Emperor, holds the Mandate of Heaven at [Nanjing](https://www.degruyterbrill.com/document/doi/10.1515/9780691191973-017/html). In 1400 he and Zhu Di, Prince of Yan, were [fighting over the succession](https://uw.manifoldapp.org/read/perpetual-happiness/section/c8345092-5fea-4075-98ae-d73d6cd832cd). The campaign deliberately starts Yan and fifteen other regional commands as military vassals of the emperor. These commands combine historical names, simulated rulers and boundaries chosen for play.

The northern defenses follow the [early Ming construction phase, 1368–1435](https://www.nature.com/articles/s40494-024-01198-1). Forts, guarded passes and beacon towers stand in separate groups, with gaps between the ramparts. The continuous masonry wall familiar from later periods would be out of place here.

## Imperial infrastructure

The court register shows eight schematic sites. Use Mandate → Imperial Works to locate a site and see its controlling country. Each has a surveyed focus point. Access paths are local scenery, separate from the interdistrict march graph. Traffic and guards disappear under occupation or limited intelligence. Tidal spray and running water continue. These vignettes add no production multipliers or new building types. The frontier forts and river crossing modifiers are separate simulation rules.

* Nanjing has [Jubao Gate](https://img.dpm.org.cn/Uploads/pdf/2203/T00044_00.pdf#page=1) and the [early Longjiang navy yard](https://www.shipwreckasia.org/wp-content/uploads/FU-South-East-Asia-Archaeology-Brochure.pdf#page=45). The slips represent river craft. The later treasure fleet yard is omitted.
* The Grand Canal is represented at [Guazhou](https://www.tandfonline.com/doi/full/10.1080/00253359.2025.2578095), [Huai'an](https://whc.unesco.org/archive/advisory_body_evaluation/1443.pdf#page=5) and Dezhou. No uninterrupted Beijing route is presumed in 1400. The Huai transfer yard changes to twin locks when the campaign reaches [1415](https://uw.manifoldapp.org/read/perpetual-happiness/section/8e1b5942-87e8-4906-840b-499d09b7e243). This visual milestone follows the calendar regardless of who rules.
* A short [Qiantang embankment](https://openarchive.icomos.org/id/eprint/2571/1/ICOMOS%20Thematic%20Study%20-%20Cultural%20Heritages%20of%20Water%20%28eastern%20south%20eastern%20Asia%29%20-%20Final%20version.pdf#page=71) represents a much longer tidal defense. The [Lingqu Canal](https://whc.unesco.org/en/tentativelists/5814/) is shown as a winding hydraulic cut, and [Dujiangyan](https://whc.unesco.org/en/list/1001/) as the headworks and a small fan of irrigated plots. Both systems predate the Ming. The upper Min near Guanxian is compressed into the nearest surveyed channel in the game river network. The artwork represents functions and local settings, with no claim of archaeological precision.

## Data credits and changes

- **Place names.** Portions of `districts.csv` and the resulting campaign use the [GeoNames](https://www.geonames.org/) [China gazetteer](https://download.geonames.org/export/dump/CN.zip), licensed under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). The survey filters populated places, selects nearby romanized names, normalizes punctuation and distinguishes duplicates. Historical seats and selected landmarks have hand-assigned names. Most gazetteer entries reflect present-day geography, so a district name alone does not establish a settlement's existence in 1400.
- **Land and boundaries.** [Natural Earth public-domain data](https://www.naturalearthdata.com/about/terms-of-use/) supply the [coastline](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_0_countries.geojson) and [modern administrative guides](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_1_states_provinces.geojson). The survey clips the coast to the campaign outline, groups modern regions into commands and adjusts frontier assignments and district connections.
- **Relief and water.** Modern [Mapzen Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) guide elevation and slope. The water survey joins river segments, adjusts narrow channels and reconstructs selected historical outlets. See [Terrain, towns and credits](terrain_sources.md) and the [water survey](water_sources.md) for source datasets, modifications and asset builds.
- **Population and development.** The generator distributes roughly 60 million residents using terrain, river access and command seats. Urban shares, development, resources and buildings are gameplay estimates. The figures have no district-level census basis.

## Rebuild from the bundled survey

Run from the Godot project root with Python 3.10 or later. Use Pillow with WebP support and Shapely 2.1 or later with GEOS 3.12 or later for [ordered Voronoi cells](https://shapely.readthedocs.io/en/stable/reference/shapely.voronoi_polygons.html).

```text
python -m pip install numpy scipy Pillow "shapely>=2.1"
python tools/ming_campaign.py
python tools/prepare_campaign_previews.py --scenario japan_1400
```

The compiler reads the existing 991-location `data/scenarios/japan_1400/campaign.json`, Korean geometry and the bundled Ming survey files. It writes `campaign_ming.json` beside the base campaign and updates the Ming geometry, frontier, precincts and coastal cutouts. Keep `districts.csv` in its shipped order. Its 5,071 rows determine IDs `JPN-000992` through `JPN-006062` and their links to saves.

If roads, water or site positions change, run the following sequence after the first campaign build. The second pass reads the refreshed courtyard placements in `annexes.json` and the crossing rules in `crossings.json`. Generate the previews last.

```text
python tools/ming_terrain_towns.py --roads-only
python tools/ming_water_traffic.py
python tools/ming_campaign.py
python tools/ming_imperial_sites.py
python tools/ming_paths.py
python tools/ming_clearings.py
python tools/prepare_campaign_previews.py --scenario japan_1400
```

## Optional survey refresh

The initial survey used `CN.zip` and the Natural Earth administrative download saved as `states.geojson`. Keep the GeoNames archive intact. The country outline reuses `countries.geojson` from the Korean survey. To revise it, run `ming_frontier.py` from a scratch directory with the path to that file as its argument. Review the resulting `land.geojson` before replacing `terrain_coast.geojson`.

For a new seat survey, put `CN.zip` and `states.geojson` in a scratch directory. Add `--survey <directory>` to the [water build](water_sources.md) to create `rivers.json` and `lakes.json` there. Run `python tools/ming_survey.py <directory>` in a working copy. It rewrites `districts.csv`. Compare seat coordinates and IDs before using a regenerated table with existing campaigns.

## Verification

Run the offline map checks from the same directory.

```text
python tools/ming_terrain.py --check
python tools/ming_terrain_towns.py --check
python tools/ming_water.py --check
python tools/ming_imperial_sites.py --check
python tools/ming_clearings.py --check
python tools/ming_borders_check.py
```

In an x64 Visual Studio Developer Command Prompt, compile and run the standalone native regression. It checks the campaign, imperial succession, vassal contracts, save restoration, wall defenses and river crossings. The test keeps its saves in memory.

```bat
cl /nologo /std:c++20 /utf-8 /EHsc /O2 /MT /bigobj /Inative /Inative\vendor tools\regression_ming.cpp /Fo:bin\regression_ming.obj /Fe:bin\regression_ming.exe
bin\regression_ming.exe
```

From the repository root, run the map and court checks with the normal launcher. The optional absolute screenshot directory should be a fresh folder. The test switches the map layer to 1415 and back to verify both designs while keeping the simulated date unchanged.

```bat
Play_Project_Sengoku.cmd --script res://tools/regression_ming.gd -- --smoke --qa-output=C:/Temp/MingQA
```
