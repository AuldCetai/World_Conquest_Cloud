# Terrain and drainage of Korea

## Source data

- The height fields derive from [Terrain Tiles on AWS](https://registry.opendata.aws/terrain-tiles/), processed and tiled by Mapzen. Elevation data include NASA and USGS SRTM, USGS GMTED2010, and NOAA ETOPO1. See the [Tilezen dataset credits](https://github.com/tilezen/joerd/blob/master/docs/attribution.md). The Terrarium inputs use the URL pattern `https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png`. The offline extracts store rounded elevations in metres and omit ocean depth. The background survey uses zoom 8, x 215–221, y 93–103. The extra surveys of Paektu and Hallasan use zoom 10, x 875–876 with y 379–380, and x 871–872 with y 410–411.
- The [Natural Earth 1:10m rivers](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-rivers-lake-centerlines/) provide the public-domain Tumen, Yalu, Namhan, Han and Nakdong polylines. The [GeoJSON source](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_rivers_lake_centerlines.geojson) has SHA-256 `bb854a900ecbd3b408df46d5e16e3e0f974ba55993f9d8b5c26e855273c0905a`. The [National Atlas of Korea](https://nationalatlas.ngii.go.kr/pages/page_4064.php) provided regional drainage context. See [the geographic survey](SOURCES.md) for the shoreline, administrative source and map projection.
- These inputs are modern geographic references. River widths, terrace locations, woodlands, crater shorelines and the snowy northern margin are artistic interpretations for the campaign. Surveyed relief continues beyond the frontier for shading. A permanent black layer covers uncharted land and keeps the adjacent sea visible.
- `tools/korea_unknown_lands.py` extracts the surrounding coast from the same Natural Earth dataset as the [geographic survey](SOURCES.md). The mask follows all 526 vertices of the playable northern frontier. To verify the stored rings and triangles offline run `python tools/korea_unknown_lands.py --check`. Use `--source path/to/ne_10m_admin_0_countries.geojson` when revising the border or projection, then rebuild the campaign and its previews.

## How the map is built

`rivers_input.json` holds the five source features in longitude and latitude. The Han joins the upstream Namhan channel. The Tumen and Yalu follow the northern border survey from their projected headwaters, keeping their banks aligned with the playable area. For the Geum, Seomjin, Yeongsan, Taedong, Chongchon and Ryesong the generator calculates a low-elevation path through a set of guide valleys. The result is a gameplay approximation. Each river is smoothed before bridges, settlements and irrigation sites are surveyed. Its points run from source to estuary in world coordinates. Animated water follows that same line.

`terrain.bin` contains individually compressed 64-unit tiles, each with a one-texel halo. The four channels encode shoreline distance, elevation, slope lighting and forest cover or northern fog. `terrain_mask.bin` holds a DEFLATE-compressed R8 wave mask covering (0, 0) to (448, 1920) at four texels per unit. `canopy.bin` and `relief_fields.bin` hold close-up tree and terrace instances grouped by map tile. Their clearings are reserved for towns, districts, harbours, roads, forts, mines, water and irrigation sites.

## Reproduction

The bundled `heights.npz`, `heights_peaks.npz`, `rivers_input.json` and `coast_input.json` permit an offline rebuild. Run these commands from the game directory with NumPy, SciPy and Shapely 2 installed.

1. To rebuild the river tracks and terrain only, run `python tools/korea_terrain.py --water --relief`. Skip this step when editing only towns or roads.
2. If the water or coastline changed, run `python tools/korea_geography.py` before rebuilding the campaign.
3. Run `python tools/korea_campaign.py` to survey the roads, buildings and reserved sites and generate the trees, terraces and updated campaign metadata.
4. Run `python tools/korea_terrain.py --check` to verify tile seams and checksums, river outlets and decoration clearances.

To refresh the upstream datasets, install Pillow, save Terrarium tiles as `{z}-{x}-{y}.png`, then use `python tools/korea_terrain.py --dem-source <tiles> --rivers-source <geojson>` before step 1. An optional `--japan-cache <directory>` supplies shared tiles. The game makes no network requests for terrain.
