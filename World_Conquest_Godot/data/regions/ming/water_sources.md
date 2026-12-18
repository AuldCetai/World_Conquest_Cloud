# Ming waterways and crossing survey

The campaign depicts the early Ming heartland at the start of 1400. River bends, lake outlines and sailing times are approximations for this map scale. The province geography remains authoritative for movement.

## Historical and geographic sources

* The river trunk south of Kaifeng follows the 1391 breach through the Chenzhou area into the Ying and Huai. The Guo remains a smaller branch. [Ge Jianxiong's history of Yellow River diversions](https://m.thepaper.cn/baijiahao_9894014) describes this southern course. The lower Huai runs to the Yellow Sea. Its short bends, the details of the confluence and the outlet position are artistic reconstructions.
* Present impoundments, the later outlines of Hongze, Weishan and Luoma, and modern artificial reservoirs are omitted. See the [history of the Hongze outlet](https://jlakes.alljournals.cn/hpkx/article/html/19990308) and the [study of the Weishan lake system](https://link.springer.com/article/10.1007/s10201-011-0361-5). Small early wetlands are not mapped individually.
* Public-domain [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) 1:10m [rivers](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_rivers_lake_centerlines.geojson), [lakes](https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_lakes.zip) and [country coastlines](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_0_countries.geojson) supply the reference shapes. The generator verifies each file's SHA-256 before using its feature order. It clips them to the campaign and adds smaller plateau lakes, Hainan channels, estuary outlets and a few connections by hand. The country input supplies coastline outside playable land. The Korean northern border uses the existing Korean frontier without moving it.
* The projection matches Korea. With longitude and latitude in degrees, x = (longitude − 128.5) × 3000 / 17.8 and y = (45.8 − latitude) × 2400 / 16.1.

## Offline build

Use Python with NumPy and Shapely 2.1 or later. The reference build uses NumPy 2.3.5, Shapely 2.1.2 and GEOS 3.13.1. Run from the project root after preparing the Ming outline. Existing districts keep their assigned IDs.

```text
python tools/ming_water.py --countries countries.geojson --rivers rivers.geojson --lakes ne_10m_lakes.zip
python tools/ming_water.py --check
```

The optional `--survey folder` exports separate river and lake arrays when preparing new district seats. The check command works without the upstream downloads. It validates channel joins, seat clearance and the uncompressed mesh payload against the committed water survey.

`ming_campaign.py` invokes `ming_sites.add_sites` after roads and trade routes are finalized. It reserves full-sized port footprints in open water and a dry driveway or a short timber span on the land side. Districts without room lose their sea link. Each fort has an approach to a nearby surveyed road. The largest footprint must fit entirely inside the occupied part of its district and clear the roads, town, harbor and water.

After rebuilding `geometry.json`, regenerate both the visual road bridges and the traffic survey.

```text
python tools/ming_terrain_towns.py --roads-only
python tools/ming_water_traffic.py
```

`crossings.json` lists the exact route keys with military crossing rules. A major bridge requires a visible deck and a crossing of a channel centreline at least 1.8 map units wide. Small streams and roads grazing a bank still receive visible planks. A ferry across islands may use several local shuttles, joined by short stretches of dry road. Their approaches curve around reserved dockyards and fort foundations. Animated boats follow sampled channels on the GPU and carry no simulation state.

`water.bin` contains paired indexed strips for water and wet banks and a triangulated lake shelf. `water_traffic.bin` contains the landings, vessel geometry and sampled motion table. `unknown_lands.json` provides unplayable mainland triangles for the Ming campaign only.
