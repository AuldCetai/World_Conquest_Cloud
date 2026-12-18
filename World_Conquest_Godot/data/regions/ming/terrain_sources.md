# Ming terrain and settlements

## Survey and art direction

The original campaign projection maps longitude and latitude to `x = (lon - 128.5) * 3000 / 17.8` and `y = (45.8 - lat) * 2400 / 16.1`. The WGS84 data in `terrain_coast.geojson` follow the same campaign envelope as the playable districts. The shoreline comes from the [Natural Earth 1:10m countries](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-0-countries/). Inland boundaries are the campaign author's approximation of the Ming core and frontier commands. Only the coast between the Yalu and the Gulf of Tonkin and the islands has a beach and moving surf.

Heights come from [Terrain Tiles on AWS](https://registry.opendata.aws/terrain-tiles/), processed and tiled by Mapzen. Source datasets include NASA and USGS SRTM, USGS GMTED2010 and NOAA ETOPO1. See the [Tilezen dataset credits](https://github.com/tilezen/joerd/blob/master/docs/attribution.md). The offline extract stores rounded elevations in metres with submerged terrain set to zero. The modern elevation survey informs the game world. Plant communities, terrace locations, dunes, mountain shading, palace plans and satellite neighborhoods are stylized.

The shader uses terrain data and the campaign's existing sky, crops and woodland brushes. Additional procedural crown sprites represent southern bamboo, cold pine, subtropical evergreen foliage and dry scrub. Broadleaf clusters and sunlit bamboo tips respond to a common wind. A repeating microrelief provides weathered rock faces, ridge highlights and scree. Gusts cross stationary dunes on the northwestern corridor.

## Runtime

The overview, inland and littoral files share a fixed projection and a single offset index. A four-channel map encodes signed distance from the coast, elevation, slope lighting and forest cover with zero reserved for uncovered space. Each 128-unit detail cell has four halo texels. Coastal cells use four samples per map unit, inland cells two. The two resolutions share a six-unit transition band. Each 512-unit atlas sheet contains downsampled detail and a precomputed mip chain. The overview remains in place until the requested detail becomes resident.

The camera requests cells nearest its focus first. Detail decoding stops at a frame budget between cells and an LRU cache holds at most 7,340,032 base-level detail texels plus mipmaps. Moving the view fully outside the region clears the detail cache. The entire overview uses about 23 MiB if all 61 sheets have been visited. The map uses no network requests.

`roads.bin` contains individually compressed road meshes, bridge spans and town placement records grouped in 160-unit blocks. The town atlas has 86 central settlements and 35 satellite clusters. Regional command seats use a garrison square, hillside citadel, canal gardens, market street or palace. Nanjing has a separate golden-roofed complex. The renderer only unpacks visible blocks at close range. Ferries use the water layer. The world survey reserves the shoreline, bridges, fort approaches, ramparts and harbors before siting the outlying courtyards.

`paths.bin` connects the outlying hamlets with short tapered footpaths in 160-unit batches. The paths are decorative and excluded from army movement and the road upgrade picker. `clearings.bin` uses the tile order of `terrain_index.json` and stores a two-channel proximity field at two samples per map unit. Red follows the actual road meshes and local approaches. Green tracks settlement footprints. The terrain shader uses both to blend forest margins, shelter belts, worn earth and fields. These textures count against the same 28 MiB base-level detail budget, at two bytes per proximity sample and four bytes per relief sample.

## Offline build

Run these commands from the game directory using Python 3.10 or later with NumPy, SciPy, Pillow with WebP support, and Shapely 2.1 or later.

1. Rebuild the elevation textures and all terrain checksums with `python tools/ming_terrain.py`. Use `--jobs 2` to limit parallel work on smaller machines. The bundled `heights.npz` and `terrain_coast.geojson` suffice.
2. Generate the species and rock brushes with `python tools/ming_terrain_canopy.py`.
3. With the campaign geometry, fort placements, water and frontier available, run `python tools/ming_terrain_towns.py` to generate the town atlas, roads and `annexes.json`. Use `--roads-only` if the architecture has not changed. The landmark survey reads the annexes to avoid reserved courtyards.
4. After the final campaign survey and `python tools/ming_imperial_sites.py`, run `python tools/ming_paths.py` and then `python tools/ming_clearings.py`. Refresh the civic and monument artwork with `python tools/ming_heritage_atlas.py`.
5. Verify the packed files with `python tools/ming_terrain.py --check`, `python tools/ming_terrain_towns.py --check` and `python tools/ming_clearings.py --check`. Run `python tools/ming_borders_check.py` to audit geometry, triangle coverage, adjacency, screen-space seat picking, connections and hardpoints.

To refresh the upstream height data, download Terrarium tiles from `https://s3.amazonaws.com/elevation-tiles-prod/terrarium/8/{x}/{y}.png` for x 195–218 and y 92–116 inclusive. Store them as `8-{x}-{y}.png`, run `python tools/ming_terrain_dem.py <tile-directory>` and repeat the terrain bake. Additional source directories may be supplied if some tiles are already available from the Korean survey.
